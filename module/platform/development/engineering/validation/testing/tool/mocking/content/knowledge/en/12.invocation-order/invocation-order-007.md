# Avoiding Order Constraints on Independent Operations

In Java unit tests with Mockito, `InOrder` lets you verify that calls occurred in a specific sequence. This tool is very useful when **order is part of the business contract**: stock must be reserved before charging, transaction success must be recorded before publishing a confirmation event, or a resource must be opened before it is closed.

However, not every pair of calls appearing one after another in source code **needs** to preserve that exact order. If after payment succeeds, a service records an audit entry, sends a receipt, and increments a metric, the relative order among those activities may not matter to the requirement under test. Writing an `InOrder` covering all three will cause tests to fail when a developer simply rearranges code, even though all interactions and business results remain right.

This lesson belongs to the **Invocation Order** chapter in the Mockito module. Its goal is to distinguish **mandatory order** from **independent operations**, use individual `verify(...)` calls when appropriate, and apply `InOrder` only to before–after relationships with a clear reason.

> Practical rule: **Do not verify order merely because the code currently executes in that order. Verify order when reversing it would violate the contract the test must protect.**

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish *observed execution order* from *business-mandatory order*.
2. Identify **independent** calls that should not be forced into the same `InOrder` chain.
3. Write `verify(mock).method(...)` across multiple collaborators without implicitly constraining order.
4. Use `InOrder` for a **partial order** that genuinely matters.
5. Understand how `verifyNoInteractions`, `never`, and `verifyNoMoreInteractions` differ from order verification.
6. Design success/failure tests with JUnit 5 and Mockito without stubbing unreached operations.
7. Recognize brittle tests when the order of logging, auditing, notifications, or metrics changes.
8. Evaluate risks around I/O errors, transactions, and asynchronous processing before concluding two operations are independent.

## 2. Observed order does not automatically become a contract

Suppose a method has three lines:

```java
audit.record("ORDER-7", "PAID");
notifications.sendReceipt("buyer@example.test", "ORDER-7", "TX-99");
metrics.increment("checkout.paid");
```

The JVM executes these statements in written order on a single thread. Yet a unit test does not necessarily need to assert that:

1. Audit always runs before notification.
2. Notification always runs before metric.
3. The sequence of those three activities may never change.

If the requirement is simply "after checkout succeeds, all three side effects are requested," each interaction can be verified **independently** without checking a before–after relationship.

Changing the code to:

```java
metrics.increment("checkout.paid");
notifications.sendReceipt("buyer@example.test", "ORDER-7", "TX-99");
audit.record("ORDER-7", "PAID");
```

can be a **contract-preserving** refactor in the success scenario if the application defines the three operations as independent, data-independent, and governed by an appropriate error-handling policy. A test enforcing the old order will turn red without catching any business deviation.

**Important condition:** Do not declare two operations independent if their relative order affects transactions, error handling, externally observable outcomes, idempotency, or event emission timing. Independence must come from a **defined contract**, not merely from two methods having different names.

## 3. How to identify genuinely necessary before–after relationships

Ask: **If the order of two actions is swapped, does the system violate anything important?**

| Two actions | Is order usually required? | Reason |
| --- | --- | --- |
| Reserve stock → charge payment | **Yes** in workflows requiring stock reservation before charging | Avoid charging when the order cannot be fulfilled |
| Payment succeeds → send success receipt | **Yes** | Do not confirm payment before knowing the outcome |
| Begin transaction → commit | **Yes** | Resource/transaction protocol rule |
| Send notification A → record metric B | **Not necessarily** | If both merely record the same success event and no order is specified |
| Write audit → increment tracking counter | **Not necessarily** | If the counter does not read audit data and there are no error constraints |
| Two independent reads from two repositories | **Not necessarily** | Provided results do not depend on order and have no side effects |
| Write data → emit "write succeeded" event | **Usually yes** | Depends on transaction/outbox strategy and observable contract |
| Send two ordered commands in a stateful protocol | **Possibly yes** | Must preserve sequence if the receiver requires it |

One helpful mental model is a **dependency graph** rather than a fixed linear list of operations:

```mermaid
flowchart TD
    A["Stock reservation succeeds"] --> B["Payment capture succeeds"]
    B --> C["Send receipt"]
    B --> D["Write audit"]
    B --> E["Increment metric"]
```

The diagram states that C, D, and E must only run **after B**, yet **imposes no relative order** among C, D, and E. They can still execute sequentially in code; tests do not need to force a specific sequential order if it is not part of the contract.

## 4. Mockito syntax recap: verify and InOrder

### 4.1. Independent verification

```java
verify(notifications).sendReceipt("buyer@example.test", "ORDER-7", "TX-99");
verify(audit).record("ORDER-7", "PAID");
verify(metrics).increment("checkout.paid");
```

Each line checks that a call with matching arguments occurred **exactly once** by default. They **do not require any order** among calls on the three mocks.

### 4.2. Ordered verification

```java
InOrder flow = inOrder(stock, payments);
flow.verify(stock).reserve("ORDER-7", "BOOK-1", 2);
flow.verify(payments).charge("ORDER-7", 250_000L);
```

Here the test requires `reserve(...)` to occur **before** `charge(...)`. `InOrder` accepts the relevant mocks and checks against recorded interaction order, **without relying on mock parameter order in the factory call**.

Mockito does not require the two verified calls to be **adjacent**. Other interactions may appear in between; `InOrder` by default only protects the relative order of the specified calls.

### 4.3. Distinguishing the tools

| Tool | Checks |
| --- | --- |
| `verify(mock).call(args)` | Exactly one matching call, **ignoring relative position** |
| `verify(mock, times(2)).call(args)` | Exactly two matching calls |
| `verify(mock, never()).call(args)` | Zero calls **matching that condition** |
| `verifyNoInteractions(mock)` | Mock has zero interactions whatsoever |
| `InOrder.verify(mock).call(args)` | Matching call appears in the right position relative to steps verified in `InOrder` |
| `verifyNoMoreInteractions(mock)` | No unverified interactions remain on the mock |
| `InOrder.verifyNoMoreInteractions()` | No unverified interactions remain **after the last verified position** in `InOrder`'s scope; not a substitute for business assertions |

"No more interactions" checks tighten tests; do not add them automatically just to feel thorough.

## 5. End-to-end example: checkout with three post-payment activities

### 5.1. Ports and Java 17 types

We have a service that receives a checkout request, reserves stock, charges payment, and then requests sending a receipt, writing an audit log, and incrementing a metric. External dependencies are extracted behind interfaces so unit tests can use Mockito.

```java
record CheckoutRequest(
        String orderId,
        String sku,
        int quantity,
        long totalVnd,
        String email) {}

record PaymentReceipt(String transactionId) {}

enum CheckoutStatus {
    PAID,
    OUT_OF_STOCK
}

record CheckoutResult(CheckoutStatus status, String transactionId) {}

interface StockPort {
    boolean reserve(String orderId, String sku, int quantity);
}

interface PaymentPort {
    PaymentReceipt charge(String orderId, long amountVnd);
}

interface ReceiptPort {
    void sendReceipt(String email, String orderId, String transactionId);
}

interface AuditPort {
    void record(String orderId, String action);
}

interface MetricsPort {
    void increment(String metricName);
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String message) {
        super(message);
    }
}
```

### 5.2. Real service

```java
final class CheckoutCoordinator {
    private final StockPort stock;
    private final PaymentPort payments;
    private final ReceiptPort receipts;
    private final AuditPort audit;
    private final MetricsPort metrics;

    CheckoutCoordinator(
            StockPort stock,
            PaymentPort payments,
            ReceiptPort receipts,
            AuditPort audit,
            MetricsPort metrics) {
        this.stock = java.util.Objects.requireNonNull(stock);
        this.payments = java.util.Objects.requireNonNull(payments);
        this.receipts = java.util.Objects.requireNonNull(receipts);
        this.audit = java.util.Objects.requireNonNull(audit);
        this.metrics = java.util.Objects.requireNonNull(metrics);
    }

    CheckoutResult checkout(CheckoutRequest request) {
        if (request == null
                || request.orderId() == null || request.orderId().isBlank()
                || request.sku() == null || request.sku().isBlank()
                || request.quantity() <= 0
                || request.totalVnd() <= 0
                || request.email() == null || request.email().isBlank()) {
            throw new IllegalArgumentException("Invalid order");
        }

        if (!stock.reserve(
                request.orderId(), request.sku(), request.quantity())) {
            return new CheckoutResult(CheckoutStatus.OUT_OF_STOCK, null);
        }

        PaymentReceipt payment =
                payments.charge(request.orderId(), request.totalVnd());

        // Three operations requested only after payment succeeds.
        // In this example problem, their relative order is unspecified.
        audit.record(request.orderId(), "PAID");
        receipts.sendReceipt(
                request.email(), request.orderId(), payment.transactionId());
        metrics.increment("checkout.paid");

        return new CheckoutResult(
                CheckoutStatus.PAID, payment.transactionId());
    }
}
```

**Contract assumed in this lesson:** `charge` may only be called if `reserve` succeeds; only when `charge` returns a valid receipt are the three success side effects requested. Specifically, **audit, receipt, and metric have no relative order constraint** in the success scenario. The example assumes these observation ports follow a policy of not interrupting the success flow or handle their own failures in adapters. If real production needs a different failure policy per port, that must be designed and tested separately; see section 11.

Note: Java still executes the three post-payment lines **in code order**. Our point is not "code runs concurrently," but **"tests should not freeze an unrequested order."**

## 6. Writing the success test: verify each independent interaction

Use JUnit Jupiter and `MockitoExtension`. In `@BeforeEach`, create only the real `CheckoutCoordinator`; each test stubs the branch it needs.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutCoordinatorTest {
    @Mock StockPort stock;
    @Mock PaymentPort payments;
    @Mock ReceiptPort receipts;
    @Mock AuditPort audit;
    @Mock MetricsPort metrics;

    CheckoutCoordinator service;

    @BeforeEach
    void setUp() {
        service = new CheckoutCoordinator(
                stock, payments, receipts, audit, metrics);
    }

    private CheckoutRequest validRequest() {
        return new CheckoutRequest(
                "ORDER-7", "BOOK-1", 2, 250_000L, "buyer@example.test");
    }

    @Test
    void emitsAllThreeSuccessSideEffectsWithoutRequiringOrder() {
        when(stock.reserve("ORDER-7", "BOOK-1", 2)).thenReturn(true);
        when(payments.charge("ORDER-7", 250_000L))
                .thenReturn(new PaymentReceipt("TX-99"));

        CheckoutResult actual = service.checkout(validRequest());

        assertEquals(
                new CheckoutResult(CheckoutStatus.PAID, "TX-99"),
                actual);
        verify(receipts).sendReceipt(
                "buyer@example.test", "ORDER-7", "TX-99");
        verify(audit).record("ORDER-7", "PAID");
        verify(metrics).increment("checkout.paid");
    }

    @Test
    void doesNotChargeOrEmitSuccessEventsWhenOutOfStock() {
        when(stock.reserve("ORDER-7", "BOOK-1", 2)).thenReturn(false);

        CheckoutResult actual = service.checkout(validRequest());

        assertEquals(
                new CheckoutResult(CheckoutStatus.OUT_OF_STOCK, null),
                actual);
        verifyNoInteractions(payments, receipts, audit, metrics);
    }

    @Test
    void stopsBeforeAllPortsWhenOrderIsInvalid() {
        CheckoutRequest invalid = new CheckoutRequest(
                "ORDER-7", "BOOK-1", 0, 250_000L, "buyer@example.test");

        assertThrows(IllegalArgumentException.class,
                () -> service.checkout(invalid));

        verifyNoInteractions(stock, payments, receipts, audit, metrics);
    }

    @Test
    void doesNotEmitReceiptOrSuccessMetricWhenChargeFails() {
        when(stock.reserve("ORDER-7", "BOOK-1", 2)).thenReturn(true);
        when(payments.charge("ORDER-7", 250_000L))
                .thenThrow(new PaymentDeclinedException("Declined"));

        assertThrows(PaymentDeclinedException.class,
                () -> service.checkout(validRequest()));

        verifyNoInteractions(receipts, audit, metrics);
    }
}
```

All four tests **execute the real service**. `StockPort` and `PaymentPort` are stubbed to steer the service into the branch under test. The `void` methods `record`, `sendReceipt`, and `increment` on mocks do not need `doNothing()`; verifying them suffices to confirm the service **requested** those operations.

The first test protects all three side effects, yet **does not require audit before receipt**, or metric as the final step. Therefore, the test needs no changes when a developer reorders the three post-payment lines within the stated contract.

## 7. Counterexample: InOrder breaks tests even when behavior is unchanged

Consider writing the following **after running the successful checkout scenario**:

```java
import org.mockito.InOrder;
import static org.mockito.Mockito.inOrder;

InOrder fragile = inOrder(audit, receipts, metrics);
fragile.verify(audit).record("ORDER-7", "PAID");
fragile.verify(receipts).sendReceipt(
        "buyer@example.test", "ORDER-7", "TX-99");
fragile.verify(metrics).increment("checkout.paid");
```

This sequence matches the **current code order**. Suppose a developer changes the service to:

```java
metrics.increment("checkout.paid");
receipts.sendReceipt(
        request.email(), request.orderId(), payment.transactionId());
audit.record(request.orderId(), "PAID");
```

Assuming the three side effects are independent and the error policy is unchanged, `CheckoutResult` is still `PAID`, the arguments passed to each port are identical, and all three actions are still requested. However, the `InOrder` test above will **fail** because the order is no longer the same.

This is a **brittle test caused by coupling to implementation details**. Replace it with:

```java
verify(audit).record("ORDER-7", "PAID");
verify(receipts).sendReceipt(
        "buyer@example.test", "ORDER-7", "TX-99");
verify(metrics).increment("checkout.paid");
```

There is no need to drop important assertions. Simply **remove before–after constraints that do not belong to the contract**, while continuing to verify the right method, arguments, and invocation count.

## 8. When does InOrder genuinely add value?

We do not eliminate `InOrder` completely. For a workflow like:

1. **Reserve stock successfully**.
2. **Capture payment**.
3. **Only after payment capture succeeds**, send the receipt.

swapping steps 1 and 2 could charge a customer when there is no stock. Sending the receipt before step 2 could report a false status.

We can write a test **verifying only the order of the three genuinely critical steps**, without dragging audit and metric into the sequence:

```java
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.when;

@Test
void reservesBeforeChargingAndSendsReceiptOnlyAfterSuccess() {
    when(stock.reserve("ORDER-7", "BOOK-1", 2)).thenReturn(true);
    when(payments.charge("ORDER-7", 250_000L))
            .thenReturn(new PaymentReceipt("TX-99"));

    service.checkout(validRequest());

    InOrder critical = inOrder(stock, payments, receipts);
    critical.verify(stock).reserve("ORDER-7", "BOOK-1", 2);
    critical.verify(payments).charge("ORDER-7", 250_000L);
    critical.verify(receipts).sendReceipt(
            "buyer@example.test", "ORDER-7", "TX-99");
}
```

This test method belongs **inside `CheckoutCoordinatorTest`** defined in section 6, so the `@Mock` fields, `service`, `setUp()`, and `validRequest()` are already available. The imports at the top of the snippet list only the core APIs for this example; do not repeat them in a real file if already imported.

`InOrder(stock, payments, receipts)` restricts the checked ordering relationship to **those three mocks**. Whether `audit.record(...)` or `metrics.increment(...)` runs before or after `receipts.sendReceipt(...)` will not fail this test as long as the order among the three critical steps holds.

Note: in this implementation, the return values from `reserve` and `charge` already make valid order natural. A dedicated `InOrder` test should be kept when order is an important requirement to express explicitly; it does not need to be repeated in **every** checkout test.

## 9. Thinking in partial order instead of total order

**Total order** requires all operations to follow one single chain, for example:

```text
reserve -> charge -> audit -> receipt -> metric
```

**Partial order** requires only certain dependency relationships:

```text
reserve -> charge -> receipt
                  -> audit
                  -> metric
```

In a partial order, after the `charge` step, the three operations may occur in different relative orders without violating the described constraints.

| Verification type | Goal | Implementation |
| --- | --- | --- |
| Presence of each side effect | Each right operation must be called | Independent `verify(...)` |
| Happens-before relation between a few steps | Protect critical business order | `InOrder` on relevant mocks only |
| Forbid an operation on an error branch | Do not notify/charge when preconditions are unmet | `verifyNoInteractions` or `never` |
| Exact count to prevent duplicate side effects | Do not charge or send SMS twice | `times(1)` or default `verify(...)` |
| No interactions outside an allowed set | Protect strict protocol when genuinely needed | Deliberate `verifyNoMoreInteractions` |

Do not confuse **the right set of operations** with **the right order of operations**. These two properties are independent from a testing perspective: having all calls does not prove necessary order, and having the right order for a few calls does not prove business results are correct.

## 10. Do not use verifyNoMoreInteractions as a default "full stop"

A test might write:

```java
verify(audit).record("ORDER-7", "PAID");
verify(receipts).sendReceipt(
        "buyer@example.test", "ORDER-7", "TX-99");
verify(metrics).increment("checkout.paid");
verifyNoMoreInteractions(audit, receipts, metrics);
```

`verifyNoMoreInteractions(...)` **does not constrain order**, yet it enforces that **no other unverified interactions occurred** on the specified mocks. This can make sense if an extra audit entry, an unlisted notification, or a second metric increment would all be bugs to block.

Conversely, if requirements do not forbid adding a harmless extra metric, `verifyNoMoreInteractions(metrics)` will turn the test red whenever code adds a new measurement. That is **another form of brittleness**, even though not directly tied to ordering.

**Distinguish from `verifyNoInteractions(...)`:**

```java
// Out-of-stock branch: must not charge or send any notifications.
verifyNoInteractions(payments, receipts, audit, metrics);
```

`verifyNoInteractions` forbids **every interaction** on the listed mocks. On error branches, this is often a meaningful requirement. On the success branch, do not use it on a mock where you expect calls.

## 11. When are two side effects actually NOT independent?

This is a design limit to consider before dropping ordering from tests. In real production code, auditing, metrics, and email are not always interchangeable.

### 11.1. One task failing stops subsequent tasks

Suppose `audit.record(...)` throws `RuntimeException`. With this code:

```java
audit.record(orderId, "PAID");
receipts.sendReceipt(email, orderId, transactionId);
```

the email will not be sent. If the two lines are swapped, the email may already be sent before hitting the audit error. That **is an observable difference**; in that case, the two operations cannot be considered independent in every scenario.

The application must decide clearly: is auditing mandatory or *best effort*? Is an audit failure allowed to block email? Is there a retry, queue, or separate failure handler? Only after defining the error policy can you conclude that swapping their order preserves the contract.

### 11.2. Data commit and event emission

If a "write succeeded" event is emitted before data commits, consumers may receive the event before being able to read the corresponding data. In systems with transactions, outbox, or message brokers, **ordering and atomicity** must be designed at a level broader than a Mockito unit test.

`InOrder.verify(...)` only proves the service **called the ports in order during the test run**. It does not prove the database committed or the broker delivered the event at the right time. Add integration/contract tests as required.

### 11.3. Two calls sharing state

If step B reads or mutates state produced by A, swapping them can alter the outcome. For instance, `cache.invalidate(id)` before versus after `repository.update(id)` can affect what another thread observes. Do not discard order solely based on method names.

### 11.4. Asynchronous execution

With `CompletableFuture`, executors, or event handlers, task completion order can differ from invocation order. `InOrder` on mocks observes only **recorded call order**, without proving asynchronous work **completed** in order or external-process outcomes.

Do not use `Thread.sleep(...)` expecting a scheduler to run a fixed sequence. When testing asynchrony, wait via a synchronization mechanism/time-bounded completion point, assert observable outcomes, and verify only ordering relationships actually defined by the protocol.

## 12. Tests resilient to refactoring and harmless changes

Let us analyze several changes:

| Change in service | Should the test fail? | Reason |
| --- | --- | --- |
| Swap `audit.record` and `metrics.increment` when contract specifies no order and error handling is equivalent | **No** | Observable obligations remain preserved |
| Change `reserve -> charge` to `charge -> reserve` | **Yes** | Violates business order |
| Send receipt before confirming payment succeeded | **Yes** | Could send a false confirmation |
| Omit `audit.record(...)` entirely when audit is mandatory | **Yes** | Missing a contracted side effect |
| Send the receipt twice | **Yes** if only once is allowed | Causes duplicate notifications |
| Add a debug metric not under a strict contract | **Not necessarily** | Do not lock internal operation counts unnecessarily |
| Change the amount-calculation formula while returning the right result | **No** | Tests should protect outcomes, not calculation details |

A good habit is naming tests after **behavior**:

- `requestsReceiptAndWritesAuditOnSuccess`
- `doesNotChargeWhenOutOfStock`
- `reservesStockBeforeCharging`

Avoid names like `mustCallAuditBeforeMetricsThenSendEmail` unless that order is genuinely specified. Test names can expose whether we are testing a contract or merely copying code line order.

## 13. Choosing matchers, times, and ArgumentCaptor without forcing order

Not using `InOrder` **does not mean** matchers or invocation counts become loose. You can still verify exact content:

```java
verify(receipts).sendReceipt(
        eq("buyer@example.test"),
        eq("ORDER-7"),
        startsWith("TX-")
);
verify(audit).record("ORDER-7", "PAID");
verify(metrics, times(1)).increment("checkout.paid");
```

Required static imports:

```java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.startsWith;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
```

Because `sendReceipt(...)` uses the `startsWith(...)` matcher on its third parameter, the first two parameters must use `eq(...)`. If the transaction ID must be literally `TX-99`, prefer the literal `"TX-99"` for all three parameters or `eq("TX-99")` when combined with matchers.

When inspecting multiple properties of an outgoing DTO, `ArgumentCaptor` lets you retrieve the object and assert its fields:

```java
// Illustrating on another port that accepts a DTO.
ArgumentCaptor<AuditEvent> captor =
        ArgumentCaptor.forClass(AuditEvent.class);
verify(auditEvents).append(captor.capture());
assertEquals("ORDER-7", captor.getValue().orderId());
assertEquals("PAID", captor.getValue().action());
```

`AuditEvent` and `auditEvents` are hypothetical APIs in this standalone illustration; this snippet does not replace `AuditPort` in `CheckoutCoordinator`. When checking a simple value, `verify(audit).record("ORDER-7", "PAID")` is clearer. A captor helps inspect **data**, without imposing an ordering constraint across ports.

## 14. Common mistakes

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Test turns red after swapping audit and metric | `InOrder` constrained two independent operations | Drop non-contract ordering; keep separate `verify` per side effect |
| Test passes even when charging before reserving stock | Only verified calls individually without checking mandatory relation | Use `InOrder` for `reserve -> charge` if that is a business commitment |
| Test fails when adding a new metric | `verifyNoMoreInteractions(metrics)` constrained too broadly | Forbid only interactions disallowed by the contract |
| Error-branch test still sends receipt without detection | Only asserted the exception; missed forbidding side effects | Add `verifyNoInteractions(receipts)` or appropriate `never()` |
| `InOrder` fails even though all calls exist | Actual order differs from expectation | Determine whether the wrong order causes a business bug before changing the test |
| Test depends on `HashMap` iteration order | Iteration order is not guaranteed | Verify unordered contents, or choose a structure/sort with a clear contract |
| Async test fails sporadically | Relied on scheduler or `Thread.sleep` | Synchronize at completion points; do not impose uncontracted order |
| Every interaction uses `any()` | Test is too loose and may miss wrong arguments | Choose literals/`eq` or appropriate matchers |
| Refactoring forces mass edits to verifications | Tests describe internal implementation details | Narrow verification to required outcomes and side effects |

**Key trap:** `InOrder` is not the solution for every test with multiple mocks. The first question must be *"Is there a mandatory before–after requirement?"*, not *"Can I verify order with Mockito?"*.

## 15. Workflow for deciding whether to use InOrder

Before writing `InOrder`, apply seven steps:

1. **List the side effects** the service must execute in the scenario.
2. **Classify data dependencies:** does B need A's result to work properly?
3. **Classify business dependencies:** could swapping A and B charge wrongly, report invalid state, or violate a protocol?
4. **Examine errors and transactions:** if A fails, should B run, and does swapping change behavior?
5. **Pick minimal verification:** use individual `verify` calls if only the presence of each interaction is required.
6. **Add `InOrder` only for mandatory edges:** e.g., stock reservation before payment capture; do not drag every logger/metric into the chain.
7. **Imagine a refactor:** if swapping two lines preserves the contract, should the test stay green?

A good test helps readers understand **what cannot be reordered** and **what can change freely**. That is the benefit of selective order verification.

## 16. Practice exercise

Given a user registration workflow with these interfaces:

```java
interface AccountRepository {
    String save(String email); // Returns new accountId.
}

interface WelcomeEmailPort {
    void send(String email, String accountId);
}

interface RegistrationAuditPort {
    void record(String accountId, String event);
}

interface RegistrationMetricsPort {
    void increment(String metricName);
}
```

Requirements for `RegistrationService.register(email)`:

- The email must be valid before accessing any port.
- `AccountRepository.save(...)` must complete successfully before sending the welcome email containing the newly created `accountId`.
- After saving succeeds, the system must send the email, record audit `REGISTERED`, and increment metric `registration.success`.
- In this exercise, **there is no relative order requirement** among sending the email, recording audit, and incrementing the metric; assume their error handling is defined so that changing their sequence does not affect the contract under test.

Write four tests:

1. **Successful registration:** stub `save("a@example.test")` to return `"U-8"`, assert registration result; verify email, audit, and metrics **independently**.
2. **Invalid email:** do not stub, assert the exception, and call `verifyNoInteractions(...)` on all four ports.
3. **Account save failure:** stub `save(...)` to throw an exception; verify no email is sent, no audit is recorded, and no metric is incremented.
4. **Mandatory order:** use `InOrder` only for `AccountRepository` and `WelcomeEmailPort`, verifying `save(...)` before `send(...)`.

Next, reorder the three email/audit/metric lines in production code. All four tests **should remain green** if the contract holds. Finally, try swapping saving the account and sending the email, or sending the email before having a valid `accountId`; the ordering or result test must catch the issue.

### Self-check questions

1. Why are `verify(audit)...` and `verify(metrics)...` enough to confirm two side effects without `InOrder`?
2. How do `verifyNoInteractions(audit)` and `verify(audit, never()).record("U-8", "REGISTERED")` differ?
3. Why can `verifyNoMoreInteractions` turn tests red when unimportant logging/metrics are added?
4. If sending email fails and prevents audit from running, are the two operations still truly independent? What error policy must be clarified?
5. If two events must be processed by a consumer in order, is `InOrder` on the producer mock enough to prove that?

## 17. Summary

**`InOrder` is a tool for verifying the order of calls recorded on mocks, not a mandatory default for every unit test with multiple collaborators.** For independent operations, use individual `verify(...)` calls to confirm the right method, arguments, and invocation counts without locking relative order. For steps with causal relationships or critical before–after contracts, use `InOrder` selectively to protect those exact relationships.

Before treating two operations as independent, evaluate **data dependencies, side effects, error policies, transactions, and asynchrony**. Finally, combine verification with business-result assertions and meaningful negative branches. The goal is catching real bugs—such as charging out of order, emitting receipts under invalid conditions, or missing audits—while keeping tests resilient when refactoring non-contract ordering.

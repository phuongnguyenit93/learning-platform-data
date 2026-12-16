# Verifying a Partial Interaction Sequence with `InOrder`

> **Invocation Order — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> In Java unit tests, Mockito helps use *test doubles* to isolate dependencies, prepare data via stubbing, inspect arguments with argument matchers or `ArgumentCaptor`, and verify interactions with `verify`. For some behaviors, **the order in which effects execute** matters just as much as whether they occur: reserving stock before charging, charging before publishing paid status, or writing data before sending notifications. Mockito's `InOrder` lets you verify **selected milestones that must follow a specific order**, without necessarily locking down every auxiliary call. This lesson focuses on choosing a *subsequence of interactions* worth verifying so tests do not become brittle during refactoring.

## 1. Checking "was called" vs. checking "was called in the right order"

Consider a payment processing flow:

```text
1. Write start log              (audit)
2. Reserve stock in warehouse   (stock.reserve)
3. Publish stock-reserved event (events.publish RESERVED)
4. Request payment capture      (payment.charge)
5. Write charged log            (audit)
6. Publish payment-paid event   (events.publish PAID)
```

A typical test can confirm that the important calls all occurred:

```java
verify(stock).reserve("ORD-41", "BOOK", 2);
verify(payment).charge("ORD-41", new BigDecimal("250.00"));
verify(events).publish("ORD-41", "PAID");
```

These verifications state that **each call happened**, but **do not prove the order between them**. The code could accidentally invoke `payment.charge(...)` before `stock.reserve(...)` and those independent `verify` lines would still pass.

If the business contract requires:

> Only charge after reserving stock, and only publish `PAID` status after calling the payment port.

then the sequence **reserve → charge → publish PAID** is part of the behavior that needs testing.

Mockito's `InOrder` helps express that:

```java
InOrder order = inOrder(stock, payment, events);

order.verify(stock).reserve("ORD-41", "BOOK", 2);
order.verify(payment).charge("ORD-41", new BigDecimal("250.00"));
order.verify(events).publish("ORD-41", "PAID");
```

This is a **subsequence**, not necessarily the entire history. Having `events.publish("RESERVED")` or audit logs **in between** verified milestones does not cause the test to fail.

## 2. What does `InOrder` record and how far does it check?

An `org.mockito.InOrder` object is created via `Mockito.inOrder(mock1, mock2, ...)`. Then we call `order.verify(mock).method(...)` **in the required order**.

```mermaid
flowchart LR
    A[Audit: started] --> B[Stock: reserve]
    B --> C[Event: RESERVED]
    C --> D[Payment: charge]
    D --> E[Audit: charged]
    E --> F[Event: PAID]
```

The three contract milestones are **B → D → F**. Milestones A, C, and E may exist without being conditions of the verification in question.

| Component | In actual history | Verified by `InOrder` in the example? |
| --- | --- | --- |
| `audit.record("started")` | Before stock reservation | No |
| `stock.reserve(...)` | After start log | **Yes — milestone 1** |
| `events.publish(..., "RESERVED")` | Between stock reservation and payment capture | No |
| `payment.charge(...)` | After stock reservation | **Yes — milestone 2** |
| `audit.record("charged")` | Between payment capture and emitting `PAID` | No |
| `events.publish(..., "PAID")` | After payment capture | **Yes — milestone 3** |

When a test calls `inOrder(stock, payment, events)`, Mockito can observe invocations recorded on **the mocks passed to the `InOrder` object**. Calls to `audit` are not in this `InOrder` object's tracked mock set; meanwhile, the `RESERVED` event sent through `events` is in the tracked history, yet we deliberately **skip it during verification**.

**Skipping does not mean permitting business bugs.** If `RESERVED` also has a mandatory rule requiring it to occur before another milestone, include it in the corresponding `verify` calls. Only omit calls whose ordering is not part of the contract under test.

### Three characteristics to remember

1. **Relativity:** verified calls must appear in the specified order, not necessarily consecutively right next to each other.
2. **Selectivity:** there is no need to verify every invocation that occurred.
3. **Specific mock scope:** `InOrder` works only with the specified mocks/spies; it does not automatically observe every Java call in the application.

Therefore, `InOrder` does not prove "every step of the algorithm ran in exact order"; it proves **the selected invocations** appeared in the ordering relationship required by the test.

## 3. Complete JUnit 5 + Mockito example

The following example uses **JUnit Jupiter**, **MockitoExtension**, and Java 17+ (due to using `record`). Outer boundary ports are interfaces so they can be mocked independently; `CheckoutService` is the real object.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.verifyNoInteractions;

import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {

    interface StockPort {
        void reserve(String orderId, String sku, int quantity);
    }

    interface PaymentPort {
        void charge(String orderId, BigDecimal amount);
    }

    interface EventPort {
        void publish(String orderId, String eventType);
    }

    interface AuditPort {
        void record(String message);
    }

    record Receipt(String orderId, BigDecimal total) { }

    static final class CheckoutService {
        private final StockPort stock;
        private final PaymentPort payment;
        private final EventPort events;
        private final AuditPort audit;

        CheckoutService(StockPort stock, PaymentPort payment,
                        EventPort events, AuditPort audit) {
            this.stock = stock;
            this.payment = payment;
            this.events = events;
            this.audit = audit;
        }

        Receipt checkout(String orderId, String sku,
                         int quantity, BigDecimal unitPrice) {
            if (quantity <= 0 || unitPrice == null
                    || unitPrice.signum() <= 0) {
                throw new IllegalArgumentException("invalid item");
            }

            BigDecimal total =
                    unitPrice.multiply(BigDecimal.valueOf(quantity));

            audit.record("checkout-started");
            stock.reserve(orderId, sku, quantity);
            events.publish(orderId, "RESERVED");
            payment.charge(orderId, total);
            audit.record("charged");
            events.publish(orderId, "PAID");

            return new Receipt(orderId, total);
        }
    }

    @Mock StockPort stock;
    @Mock PaymentPort payment;
    @Mock EventPort events;
    @Mock AuditPort audit;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        sut = new CheckoutService(stock, payment, events, audit);
    }

    @Test
    void reservesBeforeChargingAndChargesBeforePublishingPaid() {
        // Act: run the real business object.
        Receipt actual = sut.checkout(
                "ORD-41", "BOOK", 2, new BigDecimal("125.00"));

        // Assert first: total amount and receipt must be correct.
        assertEquals("ORD-41", actual.orderId());
        assertEquals(new BigDecimal("250.00"), actual.total());

        // Verify afterward: check only the three milestones with mandatory order.
        InOrder sequence = inOrder(stock, payment, events);

        sequence.verify(stock).reserve("ORD-41", "BOOK", 2);
        sequence.verify(payment).charge(
                "ORD-41", new BigDecimal("250.00"));
        sequence.verify(events).publish("ORD-41", "PAID");

        // No need to verify audit.record(...) or the RESERVED event
        // because their exact positions do not belong to this contract.
    }

    @Test
    void reservedEventMustAppearBeforePaid() {
        sut.checkout(
                "ORD-42", "PEN", 3, new BigDecimal("20.00"));

        // Calls on the same mock can also be verified in order.
        InOrder eventOrder = inOrder(events);
        eventOrder.verify(events).publish("ORD-42", "RESERVED");
        eventOrder.verify(events).publish("ORD-42", "PAID");
    }

    @Test
    void invalidInputMustNotCallExternalPorts() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout(
                        "ORD-43", "BOOK", 0, new BigDecimal("10.00"))
        );

        assertEquals("invalid item", error.getMessage());
        verifyNoInteractions(stock, payment, events, audit);
    }
}
```

### What the tests just proved

- **Test 1:** the SUT returns the right result, and the three relevant ports are invoked in the order **reserve stock → charge payment → publish paid**. The `RESERVED` event and audit logs may occur in between.
- **Test 2:** verifies the order of **two calls on the same mock** `events`; multiple mocks are not required to use `InOrder`.
- **Test 3:** verifies the error branch causes no side effects via `verifyNoInteractions`; `InOrder` is not used when there are no valid calls to order.

In the example, `@Mock` and `MockitoExtension` create the test doubles; unstubbed `void` methods on a mock **produce no real effects yet still record invocations**. `doNothing()` is unnecessary for them. Mockito can verify the order of recorded invocations without configuring `when(...)`.

One limitation of the example is that the mock ports do not throw errors on their own. In real business logic, separate tests are needed for cases where `stock.reserve` or `payment.charge` fails if error handling is important. Verifying success-path order does not replace those scenarios.

## 4. What does "partial verification" mean?

Verifying the **entire** interaction history of the SUT can turn tests into rigid copies of the code. Suppose an earlier version had only:

```text
reserve → charge → publish PAID
```

Later a developer adds logging or observability events:

```text
audit START → reserve → publish RESERVED
→ charge → audit CHARGED → publish PAID
```

If the test had locked down **every** call in an adjacent sequence, adding valid interactions could break the test even though the core business logic remains correct. `InOrder` lets you pick **stable milestones**:

```text
Mandatory milestones: reserve ----------------> charge ----------> publish PAID
Other interactions:           publish RESERVED         audit CHARGED
```

Ignored interactions may happen between milestones. They do not have to be "out of system" or "unimportant"; they simply **do not belong to the ordering requirement of the current test**.

### Not synonymous with verifying "adjacency"

If you write:

```java
InOrder sequence = inOrder(stock, payment, events);
sequence.verify(stock).reserve("ORD-41", "BOOK", 2);
sequence.verify(payment).charge("ORD-41", new BigDecimal("250.00"));
```

you are **not** asserting that `charge` happened immediately after `reserve`. One or more other calls on the tracked mocks may occur in between.

This is a key distinction between "**A before B**" and "**B is the immediate next step after A**." Only when the system has stricter rules about what actions are allowed to intervene should you add separate verifications for disallowed calls or corresponding states.

## 5. Independent `verify(...)` vs. `InOrder.verify(...)`

| Syntax | What does it verify? | What does it NOT verify? |
| --- | --- | --- |
| `verify(payment).charge(...)` | The matching call occurred the expected number of times. | Does not determine temporal relation to `reserve`. |
| `verify(stock).reserve(...)` and `verify(payment).charge(...)` | Both calls occurred. | Does not guarantee `reserve` preceded `charge`. |
| `sequence.verify(stock).reserve(...)` then `sequence.verify(payment).charge(...)` | The two matching calls appeared in the required order. | Does not guarantee they are consecutive or free of other interactions. |
| `sequence.verify(events).publish(..., "RESERVED")` then `sequence.verify(events).publish(..., "PAID")` | Order of the two events on the same mock. | Does not check other mocks unless included. |

`Mockito.verify(mock).method(...)` defaults to checking that the matching call happened **exactly once**. `InOrder.verify(mock).method(...)` uses the same default verification mode, while adding the condition of **relative position in the invocation sequence**.

There is no need to write `times(1)` on every statement just to "be clearer"; once is already the default. If the invocation count carries business significance, specify the count explicitly.

### Regular verification can be combined with `InOrder`

A test can use:

```java
verify(audit).record("charged");

InOrder order = inOrder(stock, payment, events);
order.verify(stock).reserve("ORD-41", "BOOK", 2);
order.verify(payment).charge(
        "ORD-41", new BigDecimal("250.00"));
order.verify(events).publish("ORD-41", "PAID");
```

This means the test cares **that audit recorded "charged"**, yet **does not place audit under the ordering constraint**. Only keep `verify(audit)` if audit recording is part of the contract that must be guaranteed; if it is purely internal logging, omitting that verification leaves fewer constraints.

## 6. `InOrder.verifyNoMoreInteractions()` does not mean "no interactions at all"

`InOrder` exposes `verifyNoMoreInteractions()`, but you must understand its **order-relative scope**. For an `InOrder` object, it checks that **no unverified interactions occurred *after* the last verified interaction in the sequence**. Unverified calls **before or between** verified milestones may still exist.

Example:

```java
events.publish("ORD-50", "RESERVED");
payment.charge("ORD-50", new BigDecimal("50.00"));
events.publish("ORD-50", "PAID");

InOrder order = inOrder(payment, events);
order.verify(payment).charge(
        "ORD-50", new BigDecimal("50.00"));
order.verify(events).publish("ORD-50", "PAID");

// No more new interactions after the last verified PAID milestone:
order.verifyNoMoreInteractions(); // PASS.

// However, the RESERVED interaction has not been verified:
// verifyNoMoreInteractions(payment, events); // FAIL.
```

This snippet is a direct illustration across two mocks with suitable interfaces, not a complete business test. `Mockito.verifyNoMoreInteractions(...)` checks for unverified invocations **across the entire history of the listed mocks**, so it detects the remaining `RESERVED` call. In contrast, `order.verifyNoMoreInteractions()` does not require all invocations prior to the final milestone to be verified.

**Do not add `order.verifyNoMoreInteractions()` mechanically** just because you used `InOrder`. It can lock down the tail of the flow and block valid changes, such as emitting a `CHECKOUT_COMPLETED` event after `PAID`. Only check "no further calls after milestone X" when that is a genuine business rule.

### Further distinction from `verifyNoInteractions(...)`

- `verifyNoInteractions(mock)`: the mock **has zero recorded calls**.
- `verifyNoMoreInteractions(mock)`: no **unverified calls** remain anywhere in the mock's history.
- `order.verifyNoMoreInteractions()`: no **unverified calls remain after the last milestone** of the ordered verification.

They answer different questions and should not be interchanged.

## 7. Matchers and `ArgumentCaptor` when checking order

Using `InOrder` does not change Mockito's argument matcher rules. If one parameter in a call uses a matcher, **every other parameter in that same call must also use a matcher**.

```java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.argThat;

InOrder order = inOrder(stock, payment, events);

order.verify(stock).reserve(eq("ORD-41"), eq("BOOK"), eq(2));
order.verify(payment).charge(
        eq("ORD-41"),
        argThat(amount ->
                amount != null
                && amount.compareTo(new BigDecimal("250.00")) == 0)
);
order.verify(events).publish(eq("ORD-41"), eq("PAID"));
```

Here `argThat` compares `BigDecimal` values using `compareTo` to accept numerically equal amounts with different scales. If exact scale must also match, using the literal `new BigDecimal("250.00")` or `eq(...)` is more appropriate.

### When the request is a DTO created by the SUT

Suppose another version of `PaymentPort` has the signature `void charge(PaymentRequest request)`. To capture the actual request at the exact ordered milestone:

```java
ArgumentCaptor<PaymentRequest> captor =
        ArgumentCaptor.forClass(PaymentRequest.class);

InOrder order = inOrder(stock, payment, events);
order.verify(stock).reserve("ORD-41", "BOOK", 2);
order.verify(payment).charge(captor.capture());
order.verify(events).publish("ORD-41", "PAID");

PaymentRequest sent = captor.getValue();
assertEquals("ORD-41", sent.orderId());
assertEquals(new BigDecimal("250.00"), sent.amount());
```

This is a different **interface variant** from `charge(String, BigDecimal)` in section 3; `PaymentRequest` is a hypothetical application DTO with corresponding accessors, requiring `import org.mockito.ArgumentCaptor`. The captor does not itself prove "correct order"; **the position of `order.verify(...)`** does that, while the captor lets you assert the data passing through that milestone.

There is no need to use a captor for every simple call. If literal values express the contract sufficiently, `order.verify(payment).charge("ORD-41", expectedTotal)` is shorter and easier to read.

## 8. Do not turn tests into implementation sequence diagrams

A brittle test might list every call:

```java
InOrder order = inOrder(audit, stock, events, payment);

order.verify(audit).record("checkout-started");
order.verify(stock).reserve("ORD-41", "BOOK", 2);
order.verify(events).publish("ORD-41", "RESERVED");
order.verify(payment).charge(
        "ORD-41", new BigDecimal("250.00"));
order.verify(audit).record("charged");
order.verify(events).publish("ORD-41", "PAID");
order.verifyNoMoreInteractions();
```

If **every line above is a business constraint**, strict checking may be appropriate. However, in most unit tests, the exact placement of `audit.record` or telemetry events does not belong to the core payment contract.

A selective verification version is usually more durable:

```java
InOrder order = inOrder(stock, payment, events);
order.verify(stock).reserve("ORD-41", "BOOK", 2);
order.verify(payment).charge(
        "ORD-41", new BigDecimal("250.00"));
order.verify(events).publish("ORD-41", "PAID");
```

The second version still catches ordering errors among the three key actions while **allowing valid auxiliary steps to be added**. That is the benefit of **partial sequence** verification.

### A way to choose which milestones to verify

Before writing `InOrder`, ask:

1. If A and B are swapped, can the system break business rules or cause dangerous side effects?
2. Is this order specified in the service's requirements, protocol, or contract?
3. If a log or helper is added in between while preserving the outcome, should the test continue to pass?
4. Could order be verified more clearly through state or a fake?

If A and B are internal calls with no ordering requirement, **`InOrder` is not needed**. If you only need to know both effects occurred, `verify` is usually enough.

## 9. Limitations of ordering checks

### `InOrder` does not replace result checking

A test that only verifies `reserve → charge → publish` can still pass if the SUT miscalculates the amount while you use an overly broad matcher, or if it returns an incorrect receipt. In unit tests, **assert observable results first**, then verify required effects and ordering.

### It does not verify all intermediate state

`InOrder` checks the order of invocations recorded on mocks; it does not automatically prove the warehouse successfully reserved stock or that the transaction was actually paid. For those requirements, exception-handling tests, stateful fakes, or appropriate integration tests are needed. For instance, simply calling `stock.reserve(...)` before `payment.charge(...)` is not enough if `reserve` reports failure yet the SUT still charges.

### Multithreading and asynchrony

Invocations across multiple threads can have non-deterministic observed order without synchronization. `InOrder` does not create *happens-before* guarantees in the Java Memory Model and does not replace designing synchronization rules.

If the SUT returns a `CompletableFuture`, wait for the work to finish using `join()` or a deterministic signal **before verifying**:

```java
CompletableFuture<Receipt> future = sut.checkoutAsync(...);

// Wait according to the application's protocol, do not guess with Thread.sleep(...).
Receipt result = future.join();

assertEquals(expectedTotal, result.total());

InOrder order = inOrder(stock, payment, events);
// Verify ordered milestones here.
```

This snippet is a conceptual skeleton: `checkoutAsync`, `expectedTotal`, and `CompletableFuture` assume application code has an async API returning `Receipt`, unlike the synchronous `checkout` API in section 3. If order across multiple threads is unspecified, do not couple tests to an arbitrary execution schedule.

### Mocks must be the real dependencies used by the SUT

If the SUT secretly instantiates a different payment gateway instead of using the injected `payment` mock, `InOrder` on that mock cannot observe real activity. Constructor injection lets tests control boundaries accurately. Good tests do not infer application-wide order from an unused set of mocks.

## 10. When `InOrder` reports failure: how to investigate

| Symptom | Possibilities to check | Remediation steps |
| --- | --- | --- |
| `Wanted but not invoked` or expected call missing | SUT did not take that branch, wrong mock, or mismatched arguments. | Check inputs, injected mocks, and parameter matching. |
| Invocation exists but out of order | SUT executed the later milestone before the earlier one, or the test picked the wrong order. | Cross-check business requirements and actual control flow. |
| Existing test fails after adding a log/event | Test verified too many details or used `verifyNoMoreInteractions` unnecessarily. | Keep only mandatory business milestones. |
| Repeated call count differs from expectation | Retry, callback, or branch executed multiple times. | Check count requirements; use `times(n)` if needed. |
| Test passes sometimes and fails sometimes in CI | Shared mocks, global state, or unfinished async work. | Isolate tests, await completion, clarify cross-thread order. |

### Repeated calls and `times(n)`

If an API requires retries, the order between attempts may matter. Mockito supports:

```java
InOrder order = inOrder(gateway, audit);
order.verify(gateway, times(2)).attempt("ORD-52");
order.verify(audit).record("retried");
```

This is a conceptual example of a retry protocol: it assumes mock `gateway` has `attempt(String)` and `audit` has `record(String)`, requiring `import static org.mockito.Mockito.times`. Only constrain **exactly two attempts** when that is genuinely the contract, not an incidental detail of the current retry algorithm. For complex repeated interactions, separating phases or tests makes invocation history easier to follow.

### Re-reading tests during refactoring

When changing how `CheckoutService` is implemented, check whether the `InOrder` lines still express **business milestones** or merely reflect yesterday's Java code. If changing helpers or adding logging while keeping the three milestones—reserve, charge, emit `PAID`—still satisfies the contract, a selective test should continue to pass.

## 11. Practice checklist

1. **State the ordering contract explicitly:** e.g., "reserve stock before charging," not just "call in the current code order."
2. **Identify external ports:** mocks/fakes for stock, payment, event; keep the SUT as real code.
3. **Create fresh mocks per test:** avoid leftover invocation state from other tests.
4. **Stub minimally:** prepare scenario responses if methods return values or throw errors.
5. **Act first:** invoke the SUT, then assert results/exceptions observable by users or external systems.
6. **Choose necessary milestones:** identify the ordered *subsequence* that must be guaranteed.
7. **Use `InOrder` on the right mock set:** can verify across one or multiple mocks.
8. **Do not lock intervening calls:** skip logs, helpers, and telemetry if they are not part of the ordering contract.
9. **Do not add `verifyNoMoreInteractions` automatically:** understand its scope and use only when required.
10. **For async code, wait for completion:** do not infer order from a test that runs before work finishes.

## 12. Self-check

**1. Do two lines `verify(stock).reserve(...)` and `verify(payment).charge(...)` prove that stock was called before payment?**  
No. Two independent verifications only prove the calls occurred. Use `InOrder` if order is required.

**2. Can you verify only `reserve → charge → PAID` even when logs and a `RESERVED` event appear between them?**  
Yes. `InOrder` allows checking a subsequence; other invocations can interleave.

**3. If an omitted call occurs on a mock included in `inOrder(...)`, will the test automatically fail?**  
No. `InOrder` does not by default require verifying every invocation; it checks only the milestones verified via `order.verify(...)` and any additional conditions the test explicitly adds.

**4. Does `order.verifyNoMoreInteractions()` guarantee no unverified calls remain anywhere?**  
No. It focuses on unverified calls **after the last verified interaction**. To inspect the entire mock history, use `Mockito.verifyNoMoreInteractions(...)` when the contract genuinely requires it.

**5. Can order be verified on a single mock?**  
Yes. For example, `order.verify(events).publish(..., "RESERVED")` followed by `order.verify(events).publish(..., "PAID")`.

**6. Why should you avoid verifying the order of every log, helper, and telemetry call?**  
Because those are usually implementation details that can change without breaking business rules; tests will become brittle during refactoring.

**7. If the SUT processes asynchronously, should you call `InOrder.verify` immediately upon creating the future?**  
No. Wait for the work to finish according to a deterministic protocol; `InOrder` does not synchronize the application.

**8. If you must verify the amount passing through `payment.charge(PaymentRequest)` specifically at the second milestone, what should you use?**  
You can use `ArgumentCaptor` inside `order.verify(payment).charge(captor.capture())`, then assert the request's fields. `InOrder` checks order; assertions check the data.

**Key takeaway:** `InOrder` is used to confirm that **meaningful interactions occur in the right order**, not to transcribe the SUT's entire function-call history. Choose a stable *subsequence* aligned with the contract, assert business outcomes first, and then verify necessary milestones; allow valid auxiliary interactions in between so tests both catch dangerous order inversions and stay resilient during refactoring.

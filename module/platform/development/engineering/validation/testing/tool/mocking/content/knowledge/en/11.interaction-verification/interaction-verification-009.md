# Verifying Meaningful Behavior Instead of Every Implementation Detail

In the **Interaction Verification** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module, we practice using test doubles and Mockito to isolate dependencies in Java unit tests. After learning `when(...).thenReturn(...)`, argument matchers, `verify`, and `ArgumentCaptor`, a more important question arises: **Which interactions are actually worth verifying?**

A test can verify every call between classes and still miss a business bug. For example, a test checks that `PriceCalculator.calculate()` is called once yet does not check whether the charged amount is correct. When the implementation is refactored to calculate price differently, the test fails even though the customer still receives the right result. Conversely, when the system charges the wrong amount yet still calls `calculate()` once, the test can stay green.

The goal of this lesson is writing **just-enough interaction verification**: protecting the business contract at object boundaries—especially critical side effects—while allowing internal implementation improvements without having to rewrite dozens of tests.

## 1. Distinguishing Observable Behavior from Implementation Details

**SUT (System Under Test)** is the real object or behavior being tested. A **Collaborator** is an object the SUT uses to do its work, such as a price calculator, repository, payment gateway, or notification service. Test doubles can replace collaborators so tests run reliably, isolate I/O, and control scenarios that are hard to trigger in a real environment.

Here, **meaningful behavior** is what callers of the SUT or connected systems have the right to expect. It can be observed through:

- **Return values:** transaction ID, total amount, processing status.
- **Exceptions or state:** out-of-stock orders are rejected, accounts are not created when data is invalid.
- **Side effects at boundaries:** requesting a charge for the exact amount, sending a receipt after payment, not publishing a success event when a transaction fails.
- **Invocation counts or ordering genuinely in the contract:** no duplicate charges, publishing an event only after payment succeeds.

Meanwhile, details such as "called helper A before helper B," "mapper ran twice," or "logger wrote one debug line" usually only reflect how the source code happens to be organized today.

| Question the test needs to answer | Usually reasonable check level | Example |
| --- | --- | --- |
| Is the returned value right? | Assertion on real result | `assertEquals(expected, actual)` |
| Did an important side effect happen properly? | `verify` with meaningful arguments | `verify(payment).charge("C-01", 300_000L)` |
| Was a dangerous operation blocked? | `never()` or `verifyNoInteractions` | Out of stock means do not charge |
| Does the outgoing data object have the right content? | Value comparison or `ArgumentCaptor` | Receipt has the right transaction ID |
| Is operation order a business commitment? | `InOrder` when genuinely needed | Charge before publishing receipt |
| How many times was an internal helper called? | Usually no need to verify | Changing cache lookup count during refactoring |

### Why Calling `verify` Does Not Automatically Make Tests Better

Mockito checks **calls to a mock**, not business meaning automatically. A call with the right method name can still carry wrong data. Conversely, an internal method can be replaced entirely while results and side effects remain correct. Therefore, before every `verify(...)`, ask: **If this interaction were wrong or disappeared, would the SUT's contract be violated?**

## 2. Drawing the Boundaries of a Checkout Scenario

Suppose a checkout feature must validate quantities, calculate totals, check inventory, call a payment gateway, and publish a receipt. The diagram below separates real logic from isolated I/O ports:

```mermaid
flowchart LR
    T["JUnit test"] --> S["CheckoutService<br/>real SUT"]
    S --> C["PriceCalculator<br/>real pure logic"]
    S --> I["StockGateway<br/>stub inventory data"]
    S --> P["PaymentGateway<br/>stub response + verify charge"]
    S --> R["ReceiptPublisher<br/>verify receipt"]
    P -.-> A["Real payment service"]
    I -.-> D[("Real inventory store")]
    R -.-> E["Real event system"]
```

Keep `PriceCalculator` real because its calculation is pure, fast, and deterministic. Replace `StockGateway`, `PaymentGateway`, and `ReceiptPublisher` with test doubles because they represent external boundaries. In tests, do not hit real networks or databases.

### Java Code for the SUT

The example uses Java 17. Types can be placed in separate files in the same package; for learning convenience, they are shown together:

```java
interface StockGateway {
    boolean hasStock(String sku, int quantity);
}

interface PaymentGateway {
    String charge(String customerId, long amountVnd);
}

interface ReceiptPublisher {
    void publish(Receipt receipt);
}

record Receipt(String customerId, String transactionId, long amountVnd) {}
record CheckoutResult(String transactionId, long totalVnd) {}

final class OutOfStockException extends RuntimeException {
    OutOfStockException() {
        super("Out of stock");
    }
}

final class PriceCalculator {
    long total(int quantity, long unitPriceVnd) {
        return Math.multiplyExact((long) quantity, unitPriceVnd);
    }
}

final class CheckoutService {
    private final StockGateway stock;
    private final PaymentGateway payment;
    private final ReceiptPublisher receipts;
    private final PriceCalculator prices;

    CheckoutService(
            StockGateway stock,
            PaymentGateway payment,
            ReceiptPublisher receipts,
            PriceCalculator prices) {
        this.stock = stock;
        this.payment = payment;
        this.receipts = receipts;
        this.prices = prices;
    }

    CheckoutResult checkout(
            String customerId, String sku, int quantity, long unitPriceVnd) {
        if (customerId == null || customerId.isBlank()
                || sku == null || sku.isBlank()
                || quantity <= 0 || unitPriceVnd <= 0) {
            throw new IllegalArgumentException("Invalid checkout request");
        }

        long totalVnd = prices.total(quantity, unitPriceVnd);
        if (!stock.hasStock(sku, quantity)) {
            throw new OutOfStockException();
        }

        String transactionId = payment.charge(customerId, totalVnd);
        receipts.publish(new Receipt(customerId, transactionId, totalVnd));
        return new CheckoutResult(transactionId, totalVnd);
    }
}
```

In this example, unit prices are assumed to come from a trusted source, and the payment gateway returns a transaction ID on success and throws an exception on failure. A real application may need idempotency controls, transactions, an outbox, and error policies. This lesson focuses on the right level of interaction verification in **`CheckoutService` unit tests**.

## 3. Testing Success: Asserting Output and the Right Side Effects

Assume the project already has JUnit Jupiter, `mockito-core`, and `mockito-junit-jupiter`. The file `CheckoutServiceTest.java` below resides in the same package as the production types:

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
class CheckoutServiceTest {
    @Mock StockGateway stock;
    @Mock PaymentGateway payment;
    @Mock ReceiptPublisher receipts;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        // Real SUT and PriceCalculator; external ports are mocked.
        sut = new CheckoutService(
                stock, payment, receipts, new PriceCalculator());
    }

    @Test
    void chargesCorrectAmountAndPublishesReceipt() {
        // Arrange / Given: control collaborator responses.
        when(stock.hasStock("SKU-7", 2)).thenReturn(true);
        when(payment.charge("C-01", 300_000L)).thenReturn("TX-31");

        // Act / When: run the real SUT logic.
        CheckoutResult result =
                sut.checkout("C-01", "SKU-7", 2, 150_000L);

        // Assert / Then: output and side effects per contract.
        assertEquals(new CheckoutResult("TX-31", 300_000L), result);
        verify(payment).charge("C-01", 300_000L);
        verify(receipts).publish(new Receipt("C-01", "TX-31", 300_000L));
    }

    @Test
    void outOfStockDoesNotChargeOrPublishReceipt() {
        // Arrange
        when(stock.hasStock("SKU-7", 2)).thenReturn(false);

        // Act + Assert: failure outcome of the right type.
        assertThrows(OutOfStockException.class,
                () -> sut.checkout("C-01", "SKU-7", 2, 150_000L));

        // Assert: forbid both side effects when out of stock.
        verifyNoInteractions(payment, receipts);
    }

    @Test
    void failedPaymentDoesNotPublishReceipt() {
        // Arrange
        when(stock.hasStock("SKU-7", 2)).thenReturn(true);
        when(payment.charge("C-01", 300_000L))
                .thenThrow(new IllegalStateException("Payment unavailable"));

        // Act + Assert
        assertThrows(IllegalStateException.class,
                () -> sut.checkout("C-01", "SKU-7", 2, 150_000L));

        // Do not publish a success receipt when payment gateway errors.
        verifyNoInteractions(receipts);
    }

    @Test
    void invalidQuantityIsRejectedBeforeCallingGateways() {
        // Arrange: stub nothing because validation must stop early.

        // Act + Assert
        assertThrows(IllegalArgumentException.class,
                () -> sut.checkout("C-01", "SKU-7", 0, 150_000L));
        verifyNoInteractions(stock, payment, receipts);
    }
}
```

**Points to notice:**

1. `when(...)` in **Arrange** makes external ports respond per the scenario; the SUT still runs real logic. The Mockito object `payment` acts as a **stub** when returning the transaction ID and as a **mock/test spy** when verified with `verify`.
2. `assertEquals` checks the returned data. `verify(payment).charge("C-01", 300_000L)` protects **charging the right customer the right amount**; `verify(receipts).publish(...)` protects the receipt contents. Because `Receipt` is a Java `record`, field-value comparison works with `verify`.
3. The **out-of-stock** case verifies neither charging nor receipt publishing occurred. That is a meaningful forbidden behavior; there is no need to count how many times the service queried stock.
4. The **failed-payment** case accepts that `payment.charge(...)` was called and threw an exception, yet forbids publishing a receipt. Do not use `verifyNoInteractions(payment)` here because the charge request was genuinely attempted.
5. The **invalid-input** case needs no stubbing. `verifyNoInteractions(stock, payment, receipts)` proves validation blocks external ports right at the start.

In the success case, we **do not verify `PriceCalculator.total(...)`**. The real calculation is observed indirectly through `CheckoutResult`, the amount passed to the payment gateway, and the receipt. If price calculation is later optimized or extracted into sub-functions, the tests above should stay green as long as behavior stays the same.

## 4. Choosing `verify` Modes Based on Business Requirements

Mockito lets you check interactions at several levels:

| API | What it asserts | When it makes sense |
| --- | --- | --- |
| `verify(mock).method(args)` | Call matching arguments occurred **exactly once** (default). | One charge request or one receipt send in a successful checkout. |
| `verify(mock, times(n)).method(args)` | Exactly `n` matching calls. | Business requires a specific count; no duplicate calls during retry. |
| `verify(mock, never()).method(args)` | Zero calls matching **this method and arguments**. | Read interactions may occur, yet `reserve(...)` must not be called on error. |
| `verifyNoInteractions(mock)` | Mock received **no calls at all** in the test case. | Validation blocks before calling any gateway. |
| `verifyNoMoreInteractions(mock)` | No remaining **unverified** calls on the mock. | Only when the entire call scope is the contract, usually requiring careful thought. |
| `InOrder` | Verifies related calls happened in the stated order. | Only publish receipt after payment request succeeds. |
| `ArgumentCaptor` | Captures arguments sent by SUT to collaborator to inspect contents. | SUT builds event/receipt objects with fields to cross-check. |

`verify(...)` by default checks **strictly once for a call matching the condition**. It **does not forbid** calls to the same method with different arguments. For example, `verify(payment).charge("C-01", 300_000L)` can pass even if another `charge("C-01", 100_000L)` call occurred. If the contract requires **no extra charges**, design the check to cover all charge calls while still verifying exact data:

```java
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.times;

// After a successful checkout, require only one charge for C-01.
verify(payment, times(1)).charge(eq("C-01"), anyLong());

// Check the exact amount as well (the same call observed).
verify(payment).charge("C-01", 300_000L);
```

This snippet is an **alternative option** for the payment verification part inside a test that already ran the SUT and has matching mocks; it is not a standalone program. If you need to ensure **no other charges at all**, even for other customers, inspect all interactions on the gateway or use a spy/fake recording every charge. Avoid generalizing from `times(1)` on one argument set to "the entire system only charged once."

### `never()` vs. `verifyNoInteractions(...)`

Suppose `UserRepository` was called via `existsByEmail(email)` to check duplicates. If the email already exists, the business requirement is **do not save**:

```java
// May have called existsByEmail; only save is forbidden.
verify(repository, never()).save("an@example.test");
```

`verifyNoInteractions(repository)` would be wrong if the SUT already queried `existsByEmail`. Pick matchers of the right scope: forbid only the forbidden operation, not permitted reads. Conversely, when no gateway may be touched due to bad input, `verifyNoInteractions(...)` is concise and clear.

## 5. Checking Sent Data with `ArgumentCaptor`

When an object is newly created by the SUT and has multiple fields, we can capture the argument passed to a collaborator. For the successful checkout case, **replace** `verify(receipts).publish(new Receipt(...))` with:

```java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<Receipt> captor =
        ArgumentCaptor.forClass(Receipt.class);
verify(receipts).publish(captor.capture());

Receipt published = captor.getValue();
assertEquals("C-01", published.customerId());
assertEquals("TX-31", published.transactionId());
assertEquals(300_000L, published.amountVnd());
```

This code belongs in the body of a test that already has `receipts` and ran `sut.checkout(...)`; imports go at the top of the test file.

**When to use a captor?** When you need to check a few meaningful fields or relationships across multiple pieces of data that `equals` does not express easily. If you know the entire `Receipt` up front and it has value-based `equals`, `verify(receipts).publish(new Receipt(...))` is shorter. Do not use `ArgumentCaptor` just because the API exists.

`argThat(...)` can also be used for compact conditions, such as checking `receipt.amountVnd() > 0`. Yet if **300,000 VND** is required, an overly broad matcher will miss bugs. Tie the condition to the real contract:

```java
import static org.mockito.ArgumentMatchers.argThat;

verify(receipts).publish(argThat(r ->
        r != null
        && "C-01".equals(r.customerId())
        && "TX-31".equals(r.transactionId())
        && r.amountVnd() == 300_000L));
```

This example is also an **alternative** to one interaction verification line in the success case.

## 6. Check Order Only When Order Is Part of the Contract

`InOrder` can verify that charging was requested before publishing the receipt:

```java
import org.mockito.InOrder;
import static org.mockito.Mockito.inOrder;

// Placed after calling sut.checkout(...) successfully.
InOrder order = inOrder(payment, receipts);
order.verify(payment).charge("C-01", 300_000L);
order.verify(receipts).publish(new Receipt("C-01", "TX-31", 300_000L));
```

The "charge then publish" interaction in the example has business significance because publishing a success receipt before the payment gateway accepts the transaction is wrong. `InOrder` only checks **the listed calls** in order; it does not by itself prove no other calls happened in between. If stronger constraints are needed, establish a clear contract and corresponding assertions.

Conversely, forcing order among string normalization, price calculation, and config reading usually couples tests too closely to the implementation. A refactor can remain valid even if helper order changes.

## 7. Why Verifying Every Interaction Creates Brittle Tests

Consider an overly detailed test:

```java
// Illustrating brittle verification — assuming corresponding mocks exist.
verify(customerNormalizer).normalize(" C-01 ");
verify(priceCalculator, times(1)).total(2, 150_000L);
verify(stock, times(1)).hasStock("SKU-7", 2);
verify(payment, times(1)).charge("C-01", 300_000L);
verify(receipts, times(1)).publish(expectedReceipt);
verifyNoMoreInteractions(
        customerNormalizer, priceCalculator, stock, payment, receipts);
```

This is a **counter-example pattern** for a different design, not code to run directly against the defined `CheckoutService` (where `PriceCalculator` runs for real). It imposes many things outside the customer-facing contract: whether a normalizer must be called, how many times the price calculator runs, or whether it may be optimized with caching or a different calculation method.

A single code change might:

- Replace `priceCalculator.total(...)` with an equivalent pure calculation, causing the test to fail because the call vanished.
- Replace one stock query with two queries needed for a new reservation policy, causing the test to fail on `times(1)`.
- Reorder internal helpers while amounts and receipts remain unchanged, turning unnecessary order checks red.

Meanwhile, the tests in section 3 only protect **the amount to charge, receipt details, exceptions, and blocking side effects on error**. Those are rules that still must hold after refactoring.

### Comparing Two Testing Styles

| Implementation-coupled test | Contract-protecting test |
| --- | --- |
| `verify(calculator).total(2, 150_000L)` | `assertEquals(300_000L, result.totalVnd())` |
| `verify(stock, times(1)).hasStock(...)` in every case | When out of stock, `assertThrows` and `verifyNoInteractions(payment, receipts)` |
| `verify(logger).debug("checkout started")` | Check outputs and side effects used by external systems |
| `verifyNoMoreInteractions(...)` on all mocks | Block only interactions that are genuinely forbidden |
| `verify(payment).charge(anyString(), anyLong())` | `verify(payment).charge("C-01", 300_000L)` |
| Mocking even a pure price calculator | Use real `PriceCalculator` and check the amount |

This does not mean `verify` on calls to a repository or service is always wrong. For example, if the **business contract** is "upon completing registration, save the account once," verifying the save can be entirely appropriate. The point is verifying important events **for why** they happen, rather than rebuilding a copy of the source code as expectations.

## 8. When Should You Use Fake, Stub, Mock, or Spy?

**Test double** is the umbrella term. The object's role in the test determines what to call it:

| Kind | Suited for which goal? | Example |
| --- | --- | --- |
| **Stub** | Give the SUT deterministic response data. | `when(stock.hasStock(...)).thenReturn(false)` |
| **Fake** | Use simple logic with real state to observe outcomes. | In-memory repository for read/write business tests. |
| **Mock** | Verify contract-level interactions. | `verify(payment).charge("C-01", 300_000L)` |
| **Test spy** | Record data/calls to inspect later. | Capture `Receipt` with `ArgumentCaptor`; a fake publisher storing a list of receipts. |
| **Dummy** | Only needed to pass an object in; the test case does not use it. | A dependency not called in the branch under test. |

The same `@Mock PaymentGateway` can act both as a **stub** returning a transaction ID from `charge(...)` and as a **mock/test spy** when the test verifies the charged amount. Class names or annotations do not fix the role.

In addition, **`Mockito.spy(realObject)`** is an API that wraps a real object and can call real methods by default. It is not mandatory for writing a "test spy." When you only need to verify interactions on a mock, `verify` or `ArgumentCaptor` usually suffices; spies on objects doing I/O require extra care regarding side effects.

## 9. What Are the Limitations of Interaction Verification?

A `verify` test on a mock is an **observation at a simulated boundary**. It does not prove the real system completed the external effect:

- `verify(payment).charge(...)` proves the SUT **requested** the payment gateway to charge that data; it does not prove a bank processed a transaction properly.
- `verify(receipts).publish(...)` proves the SUT called the publisher; it does not prove the broker delivered successfully or a consumer received the event.
- `verify(repository).save(...)` proves the save call; it does not prove the DB transaction committed with the right constraints.

To verify external contracts, add appropriate integration tests, contract tests, or end-to-end tests. In unit tests, test doubles help deliberately construct scenarios and verify **how the SUT decides what should or should not happen**.

### Asynchronous Systems

If the SUT dispatches work through a queue, callback, or executor, calling `verifyNoInteractions(...)` immediately after a call **does not guarantee** no side effect will happen later. When testing async behavior, synchronize the observation point via a deterministic mechanism: a controllable test executor, future/completion signal, or suitable time-testing tool. Do not add random `Thread.sleep(...)` calls to make tests "look stable."

### Retry and Idempotency Cases

If the business rule is "the same payment request may be resent yet only create one transaction," a test that calls `checkout(...)` once and runs `verify(payment, times(1))` **does not prove idempotency**. You must design request identifiers, state persistence, or deduplication mechanisms and then test at least two calls with the same identifier, same state, and allowed effects. Usually both unit tests and integration tests at storage/payment boundaries are needed.

## 10. Process for Choosing Assertions Before Writing `verify`

For each test requirement, proceed in order:

1. **State the contract in one sentence:** "If out of stock, reject checkout and do not charge."
2. **Choose the real SUT:** keep pure business logic running for real; mock/stub external ports that are hard to control.
3. **Identify observable outputs:** return value, exception, state. Assert these results first.
4. **List meaningful side effects:** charging, sending emails, publishing events, writing data. Verify only interactions needing protection.
5. **Choose assertion strictness:** concrete arguments, matchers, `ArgumentCaptor`, `never()`, `times(n)`, or `InOrder` matching the exact contract.
6. **Ask about refactoring:** If the implementation changes while preserving user-observable behavior, will the test stay green?

Quick rule: **assert outputs first, verify interaction contracts second; do not check every call simply because mocks record them**.

## 11. Self-Check

**Question 1.** A checkout test already asserted the returned transaction ID is right, yet has not verified the amount sent to the payment gateway. Should `verify` be added?

**Suggested answer:** Yes, if "charging the right amount" is part of the contract. `verify(payment).charge("C-01", 300_000L)` catches bugs that asserting only the transaction ID misses.

**Question 2.** The SUT calls `stock.hasStock(...)` twice after refactoring instead of once; outcomes remain correct and no wrong charge occurs. The test turns red because of `verify(stock, times(1))`. Should the test be updated?

**Suggested answer:** Check whether the number of stock queries is a business requirement. If not, remove the `times(1)` constraint and keep assertions on outcomes, exceptions, and charges. If query count is an important performance constraint, write a separate test with explicit criteria.

**Question 3.** A payment failure occurs **after** `payment.charge(...)` is called yet before `receipts.publish(...)`. Can `verifyNoInteractions(payment, receipts)` be used?

**Suggested answer:** No. `payment` received a call even though that call threw an exception. Only prove `receipts` received no interactions and the appropriate exception was propagated to the caller.

**Question 4.** Does `verify(payment).charge("C-01", 300_000L)` automatically guarantee there was no other `100_000L` charge?

**Suggested answer:** No. That verification only speaks about calls with matching arguments. If all extra charges must be forbidden, widen the check scope and consider testing idempotency mechanisms.

**Question 5.** When should `InOrder` be used: verifying receipt sending after charging, or verifying logger ran before mapper?

**Suggested answer:** "Charge then publish receipt" can be a business contract. Logger and mapper order is normally an implementation detail, only worth verifying if there is a genuine special requirement.

**Question 6.** A receipt is a `record` with value-based `equals`. When should `ArgumentCaptor` be chosen?

**Suggested answer:** When inspecting fields individually, checking data relationships, or when the SUT builds a complex object that is hard to match via `equals`. If you already know the whole receipt to send, `verify(receipts).publish(new Receipt(...))` is clearer and shorter.

## Takeaways

**Good interaction verification checks what the business requires, not the entire current implementation.** With Mockito, use `verify` for important side effects, `never` or `verifyNoInteractions` to block wrong behavior, `ArgumentCaptor` when inspecting outgoing data, and `InOrder` only when ordering is part of the contract. Combining these with assertions on real outcomes and choosing suitable test doubles produces unit tests that both catch business bugs and hold up well during refactoring.

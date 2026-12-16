# Verifying Outcomes with Assertions Before Verifying Interactions

> **First Test — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> When using Mockito to isolate dependencies in Java unit tests, beginners often want to start with `verify(...)`: "Was this method called?". The more important question is **"Does the observed outcome match the business requirement?"**. This lesson walks through writing JUnit 5 assertions first, using stubbing to control input data, and adding verification only when interacting with a dependency is an essential guarantee of the behavior. This approach also clarifies the roles of mock, stub, fake, and spy, while reducing test brittleness during refactoring.

## 1. Two Questions of a Unit Test

Suppose a service calculates a total amount, returns a receipt, and calls a payment gateway. There are two things we can observe:

1. **Outcome or state:** Does the receipt have the right order, amount, and status? Did the user-visible object or storage change correctly?
2. **Meaningful interaction:** Was the payment gateway asked to charge the right amount, and was it skipped when the order was invalid?

These two questions usually call for different tools:

| Tool | What Does It Assert? | Example |
| --- | --- | --- |
| **Assertion** (`assertEquals`, `assertTrue`, `assertThrows`...) | Return value, state, or error matches expectations. | Total amount on receipt is `250.00`. |
| **Stubbing** (`when(...).thenReturn(...)`) | When the SUT calls a dependency under a condition, a response is prepared. | Price catalog returns `125.00` for code `BOOK`. |
| **Verification** (`verify(...)`) | An expected interaction with a mock took place. | Call `gateway.charge(...)` once with the amount to charge. |
| **Argument matcher** (`eq`, `any`, `argThat`) | Specifies which arguments match during stubbing/verification. | `eq("ORD-17")` matches the expected order ID. |
| **`ArgumentCaptor`** | Captures arguments sent to a mock to inspect specific properties. | Capture the payment request and assert its total amount. |

**Priority rule:** express requirements as **input → observable behavior**. If a return value or state is enough to prove the requirement, start with an assertion. Add `verify` only when calling across an external boundary is **itself part of the requirement**.

This does not mean verification is always redundant. For payments, sending emails, or publishing events, the call itself may be the business effect: even if the method returns the right value, the system is wrong if that effect is not executed.

## 2. Starting with Arrange – Act – Assert, Without Mockito Yet

For pure logic with predictable inputs and outputs, use real objects and assert the output. For example, a free-shipping policy starting at `500.00`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ShippingPolicyTest {
    static final class ShippingPolicy {
        BigDecimal feeFor(BigDecimal subtotal) {
            if (subtotal.compareTo(new BigDecimal("500.00")) >= 0) {
                return BigDecimal.ZERO;
            }
            return new BigDecimal("30.00");
        }
    }

    @Test
    void mien_phi_van_chuyen_tu_500() {
        // Arrange: create the SUT and input.
        ShippingPolicy sut = new ShippingPolicy();
        BigDecimal subtotal = new BigDecimal("500.00");

        // Act: invoke the behavior under test.
        BigDecimal fee = sut.feeFor(subtotal);

        // Assert: check the business outcome.
        assertEquals(BigDecimal.ZERO, fee);
    }

    @Test
    void tinh_phi_khi_duoi_nguong() {
        ShippingPolicy sut = new ShippingPolicy();

        assertEquals(new BigDecimal("30.00"),
                sut.feeFor(new BigDecimal("499.99")));
    }
}
```

These two tests cover both sides of the boundary. There is no need to create a mock, no need for a spy, and no need for `verify(sut).feeFor(...)`. What needs to be proven is **the resulting shipping fee**, not calling a helper or entering a specific internal branch.

### Reading an Assertion Properly

In JUnit 5, `assertEquals(expected, actual)` puts **the expected value first, and the actual value second**. When an assertion fails, the failure message helps compare the two values. Storing the result in a clearly named variable is worthwhile when it improves readability:

```java
BigDecimal expectedFee = new BigDecimal("30.00");
BigDecimal actualFee = sut.feeFor(new BigDecimal("499.99"));

assertEquals(expectedFee, actualFee);
```

Do not write `assertTrue(actualFee.equals(expectedFee))` when `assertEquals` expresses intent clearly and produces better failure diagnostics.

For `BigDecimal`, `assertEquals` compares both **value and scale** (`250.0` differs from `250.00` under `equals`). If the business rules dictate the number of decimal places, that may be a behavior worth testing. If only numerical equality is required, you can check `compareTo(...) == 0` with a clear message; do not let scale details fail tests unexpectedly.

## 3. When There Are Dependencies, Stub to Supply Test Data

A `CheckoutService` needs a price source and a payment gateway:

```mermaid
flowchart LR
    T[JUnit Test] -->|test data| S[CheckoutService - SUT]
    S -->|look up price| C[PriceCatalog]
    S -->|request charge| P[PaymentGateway]
    S -->|return result| R[Receipt]
    T -->|assert data| R
    T -->|verify if needed| P
```

In a unit test, we can replace `PriceCatalog` with a mock playing the **stub role**: it returns a preset price. At the same time, we can replace `PaymentGateway` with a mock to prevent real charges. **The object under test (`CheckoutService`) must be a real instance** so that business logic still runs.

A test double is not always a "mock" in the sense of interaction verification. In standard classification:

| Test Double | Role in the Test | Example |
| --- | --- | --- |
| **Dummy** | Only fills a parameter; its behavior is never used. | Context object untouched by the branch under test. |
| **Stub** | Supplies pre-configured response data. | `PriceCatalog` returns a price for `BOOK`. |
| **Fake** | Has a simple yet working implementation, often in-memory. | `InMemoryOrderRepository` backed by a `Map`. |
| **Mock** | Records calls so important interactions can be verified. | Verifying the payment gateway was called once. |
| **Spy** | Uses some real behavior and can track/stub calls. | Observing a legacy object in special situations. |

Mockito's `mock(...)` creates an object that can be both stubbed and verified. Simply calling `mock(PriceCatalog.class)` does not mean the test needs `verify(catalog).priceOf(...)`: if its purpose is solely to supply an input price, it is fulfilling a stub role.

## 4. Complete Example: Assert the Receipt First, Verify Payment Afterward

This example uses **JUnit Jupiter (JUnit 5)** and **Mockito**. All application types are declared inside the test class so learners clearly see which part is the SUT and which parts are dependencies:

```java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class CheckoutServiceTest {

    interface PriceCatalog {
        BigDecimal priceOf(String sku);
    }

    interface PaymentGateway {
        void charge(String orderId, BigDecimal amount);
    }

    static final class Receipt {
        private final String orderId;
        private final BigDecimal total;

        Receipt(String orderId, BigDecimal total) {
            this.orderId = orderId;
            this.total = total;
        }

        String orderId() { return orderId; }
        BigDecimal total() { return total; }
    }

    static class CheckoutService {
        private final PriceCatalog catalog;
        private final PaymentGateway gateway;

        CheckoutService(PriceCatalog catalog, PaymentGateway gateway) {
            this.catalog = catalog;
            this.gateway = gateway;
        }

        Receipt checkout(String orderId, String sku, int quantity) {
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity must be positive");
            }

            BigDecimal unitPrice = catalog.priceOf(sku);
            BigDecimal total = unitPrice.multiply(BigDecimal.valueOf(quantity));

            gateway.charge(orderId, total);
            return new Receipt(orderId, total);
        }
    }

    @Test
    void tra_bien_nhan_dung_va_yeu_cau_thu_dung_tien() {
        // Arrange: stub price, isolate payment gateway.
        PriceCatalog catalog = mock(PriceCatalog.class);
        PaymentGateway gateway = mock(PaymentGateway.class);
        when(catalog.priceOf("BOOK"))
                .thenReturn(new BigDecimal("125.00"));
        CheckoutService sut = new CheckoutService(catalog, gateway);

        // Act: invoke public method on the SUT.
        Receipt actual = sut.checkout("ORD-17", "BOOK", 2);

        // Assert first: confirm the outcome contract.
        assertAll(
                () -> assertEquals("ORD-17", actual.orderId()),
                () -> assertEquals(new BigDecimal("250.00"), actual.total())
        );

        // Verify afterward: payment is a business effect that must occur.
        verify(gateway).charge("ORD-17", new BigDecimal("250.00"));
    }

    @Test
    void so_luong_khong_hop_le_thi_bao_loi_va_khong_thanh_toan() {
        PriceCatalog catalog = mock(PriceCatalog.class);
        PaymentGateway gateway = mock(PaymentGateway.class);
        CheckoutService sut = new CheckoutService(catalog, gateway);

        // Assert error is the expected outcome for the invalid branch.
        assertThrows(IllegalArgumentException.class,
                () -> sut.checkout("ORD-18", "BOOK", 0));

        // Business rule: must not contact the payment gateway.
        verifyNoInteractions(gateway);
    }
}
```

The parts play distinct roles:

1. `when(catalog.priceOf("BOOK")).thenReturn(...)` is **stubbing**. It sets up an input; it does not assert that the SUT called `priceOf`.
2. `Receipt actual = sut.checkout(...)` is **Act**. `sut` is the real class, because we want the actual unit-price-times-quantity logic to run.
3. `assertAll(...)` holds the **assertions** on the receipt. If multiplication breaks, the test catches it via `total`.
4. `verify(gateway).charge(...)` is **verification at the payment boundary**. It ensures real code requested a charge for the right order and right amount.
5. `assertThrows(...)` first checks the outcome of the error branch. Then `verifyNoInteractions(gateway)` ensures **no payment action** occurred on invalid input.

Important property: `verify(gateway).charge(...)` defaults to expecting **exactly one** matching call. For a payment gateway, call count is a rule worth checking because charging twice is a business defect. You do not need to write `times(1)` since once is already the default.

### Why Should Assertions Be Written Before Verification?

If you only check `verify(gateway).charge(anyString(), any(BigDecimal.class))`, the test might pass even when the service builds a wrong receipt or passes the wrong amount. If you only assert the receipt, the test might pass even if a developer accidentally deletes `gateway.charge(...)`. Combining them in the order **outcome first, important effect second** clarifies both success conditions.

This order is a **thinking and presentation convention**, not a framework requirement. When an assertion fails, subsequent `verify` lines usually do not run; that is a signal to fix the outcome first. If multiple independent failures need to be reported together, consider `assertAll` and splitting behaviors into separate focused tests.

## 5. Distinguishing Business Contracts from Implementation Details

Suppose the code has:

```java
BigDecimal unitPrice = catalog.priceOf(sku);
BigDecimal total = unitPrice.multiply(BigDecimal.valueOf(quantity));
gateway.charge(orderId, total);
```

A brittle test might try to verify every internal operation:

```java
// Overly detailed verification, usually unnecessary:
verify(catalog).priceOf("BOOK");
verify(gateway).charge("ORD-17", new BigDecimal("250.00"));
```

If `CheckoutService` later receives a cached price table or uses a different pricing policy while still returning the right receipt and charging the right amount, the outcome assertion remains valid. Checking `catalog.priceOf(...)` can fail tests merely because the algorithm changed how it fetches prices. Meanwhile, requesting payment **exactly once** remains a meaningful contract.

Ask yourself before every `verify`:

- If this call disappeared while the return value and every required effect remained right, should the test fail?
- Does the call count or ordering need to be constrained for business reasons, or only because today's code happens to call it that way?
- Can `verify` be replaced by asserting on an outcome or state closer to the user?

| Situation | Priority | When Should You Verify? |
| --- | --- | --- |
| Function calculating totals, taxes, data transformations | Assert the return value. | Usually unnecessary. |
| Service creating a receipt and requesting payment | Assert the receipt. | Verify the payment call; prevents wrong or duplicate charges. |
| Service updating a record in a fake repository | Assert final state in the fake. | Only when calling a specific API is part of the contract. |
| Sending email / publishing events without a useful return value | Assert outgoing data or inspect effect via a fake. | Verify `send`/`publish` with key payload. |
| Validating input and rejecting payment | `assertThrows` or assert error result. | Verify payment gateway is not called if that is a business safety rule. |

`verifyNoMoreInteractions(...)` and `InOrder` are occasionally helpful, yet using them on every mock couples tests to intermediate steps. Check **no more interactions** or **call ordering** only when it is a genuine requirement—for example, not sending an email before payment succeeds.

## 6. Matchers and ArgumentCaptor: Checking Content Instead of Just "Was Called"

Not every `verify` guarantees the right data. The call below only says the gateway was called with **a non-null string and a non-null `BigDecimal`**:

```java
verify(gateway).charge(anyString(), any(BigDecimal.class));
```

It does not prove the right order or amount was charged. When arguments are part of the business contract, use concrete values or appropriate matchers:

```java
verify(gateway).charge(
        eq("ORD-17"),
        eq(new BigDecimal("250.00"))
);
```

`eq(...)`, `anyString()`, and `any(...)` are Mockito **argument matchers**, imported from `org.mockito.ArgumentMatchers`. In a call with multiple parameters, if one argument uses a matcher, **every argument in that same call must use a matcher**: `charge(eq("ORD-17"), any(BigDecimal.class))` is valid; `charge("ORD-17", any(BigDecimal.class))` is invalid.

If the SUT constructs a multi-field request object, `ArgumentCaptor` lets you inspect that object after verification. For instance, suppose the payment gateway method is designed as `charge(PaymentRequest request)`:

```java
ArgumentCaptor<PaymentRequest> captor =
        ArgumentCaptor.forClass(PaymentRequest.class);

verify(gateway).charge(captor.capture());

PaymentRequest sentRequest = captor.getValue();
assertEquals("ORD-17", sentRequest.orderId());
assertEquals(new BigDecimal("250.00"), sentRequest.amount());
```

This is a **single-parameter API variant** distinct from `PaymentGateway` in the complete example; `PaymentRequest` is an application-defined type. You need `import org.mockito.ArgumentCaptor`. Do not create captors for simple inputs: with two parameters in the main example, `verify(gateway).charge("ORD-17", expectedTotal)` is already clear enough.

Use captors primarily in the **verification phase**. Using a captor inside stubbing can make tests hard to read and diagnose if the SUT never calls the stub; for return data, prepare with `when(...).thenReturn(...)` and assert outcomes after Act.

## 7. Assertions for Errors, Multi-Field Results, and State

JUnit 5 offers several assertions; pick based on what you actually want to prove:

| Assertion | Question It Answers | Note |
| --- | --- | --- |
| `assertEquals(expected, actual)` | Is the value right? | Preferred for data and objects with proper `equals`. |
| `assertTrue(condition)` / `assertFalse(condition)` | Does the boolean condition hold? | Use when there is no clearer value expectation. |
| `assertNull(value)` / `assertNotNull(value)` | Is data absent/present? | Does not replace checking data content. |
| `assertThrows(Type.class, executable)` | Does the call throw the expected exception type? | Can capture the thrown exception to assert message/business code. |
| `assertAll(...)` | Do multiple independent conditions on one result hold? | Aggregates failures across grouped assertions. |

Example checking an error with a business message, rather than just verifying a helper call:

```java
IllegalArgumentException exception = assertThrows(
        IllegalArgumentException.class,
        () -> sut.checkout("ORD-18", "BOOK", -1)
);

assertEquals("quantity must be positive", exception.getMessage());
```

Exact error messages should be asserted only if they form an important contract; if they are internal descriptions subject to change, asserting exception type or a stable error code is more resilient.

State is also an observable outcome. For example, when `OrderService` saves an order into `InMemoryOrderRepository` (a readable **fake**), the test can assert that the repository holds the right order. This is closer to the business outcome than verifying every `save` and `findById` call of the persistence algorithm. Conversely, for a real payment gateway with external side effects, mocking and verifying is the safe way to isolate unit tests.

## 8. Three Common Mistakes When Writing the First Mockito Unit Tests

**Mistake 1 — Test uses verification only:**

```java
// Knows the dependency was called, yet never checks the return value.
sut.checkout("ORD-17", "BOOK", 2);
verify(catalog).priceOf("BOOK");
```

The test can still pass when the total calculation is wrong or the returned object is wrong. Capture the result and assert business properties first; keep verification only if the interaction must be guaranteed.

**Mistake 2 — Mocking the SUT itself:**

```java
CheckoutService sut = mock(CheckoutService.class);
when(sut.checkout("ORD-17", "BOOK", 2))
        .thenReturn(new Receipt("ORD-17", new BigDecimal("250.00")));

assertEquals(new BigDecimal("250.00"),
        sut.checkout("ORD-17", "BOOK", 2).total());
```

This snippet only checks that Mockito returns data the test itself supplied; **it does not test the calculation inside `CheckoutService`**. Instantiate the real SUT and mock only its appropriate collaborators.

**Mistake 3 — Stubbing and verifying everything:**

```java
when(catalog.priceOf("BOOK")).thenReturn(new BigDecimal("125.00"));
// Bad if adding unused stubs and verifying every internal SUT helper.
```

Stubbing should set up only responses needed by the scenario. Under strict stubbing mode, Mockito can flag unused stubs; that is usually a sign of redundant test setup. Avoid sprinkling `lenient()` to silence warnings without understanding the cause.

In addition, a spy invokes real methods by default and can trigger side effects; do not use `spy(sut)` merely to watch every internal method. If a dependency is hard to isolate, consider constructor injection or an adapter behind a small interface.

## 9. Practice Sequence for a New Scenario

When starting a new test, you can follow this sequence:

1. **Name the test by its outcome:** e.g., `tra_bien_nhan_dung_va_yeu_cau_thu_dung_tien` instead of `goi_priceOf_mot_lan`.
2. **Identify inputs and expected outputs:** standard case, boundaries, invalid inputs.
3. **Create the real SUT**, passing mocks/stubs/fakes only for external dependencies that need isolation.
4. **Stub minimally** so the scenario runs with the intended data.
5. **Act once** through a public SUT behavior whenever possible.
6. **Assert outcomes first:** return value, state, or exception; consider key DTO fields.
7. **Verify business interactions afterward:** payments, notifications, event publishing; assert exact count and payload where needed.
8. **Review through a refactoring lens:** if you change the algorithm while preserving the contract, will the test still pass?

You do not have to adhere strictly line-for-line in every test: tests can use helpers or fixtures for conciseness. What matters is that each assertion or verification answers **a meaningful question** about the requirement.

## 10. Self-Check Exercises

**1. Should a test for a pure discount calculation function use mocks and `verify`?**  
Usually no. Supply representative inputs and use `assertEquals` on the discounted price.

**2. Does `when(catalog.priceOf("BOOK")).thenReturn(...)` prove `priceOf` was called?**  
No. Stubbing only prepares the response. If you genuinely need to prove an interaction occurred, you need verification; however, for total-calculation problems, output assertions are usually more valuable.

**3. The returned receipt has the right total, yet the service did not call `PaymentGateway`. Should the test fail?**  
Yes, if business requirements mandate executing payment. Add `verify(gateway).charge(...)` with exact data.

**4. Why is `verify(gateway).charge(anyString(), any(BigDecimal.class))` insufficient for payment?**  
Because it does not guarantee the right order ID or amount. Use expected arguments, `eq(...)`, `argThat(...)`, or `ArgumentCaptor` when inspecting a request structure.

**5. Refactoring switches from calling `catalog.priceOf(...)` to using a cache, while totals and payments stay correct. What should happen to the tests?**  
Tests covering the outcome and effect contracts should keep passing. If a test fails solely because of an unnecessary `verify(catalog).priceOf(...)`, consider removing that implementation constraint.

**6. Quantity equals 0: what to assert first, and what to verify afterward?**  
`assertThrows(IllegalArgumentException.class, ...)` to prove the validation rule; next, verify no charge request occurred, e.g., `verifyNoInteractions(gateway)` if the gateway is only used for that effect.

**Key takeaway:** Mockito isolates dependencies; JUnit assertions prove outcomes. Write tests around **return values, state, and errors** first, then use `verify` for **outbound interactions with business meaning**. When you verify only what must hold true for users or connected systems, tests stay clear in intent and resilient to implementation changes.

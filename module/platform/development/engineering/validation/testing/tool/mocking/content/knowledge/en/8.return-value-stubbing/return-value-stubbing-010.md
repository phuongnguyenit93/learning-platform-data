# Keeping Behavior Declarations Minimal and Tied to Each Scenario

In Java unit tests with Mockito, `stubbing` is the act of specifying what value a fake dependency will return or what exception it will throw when called. Syntax such as `when(gateway.find(id)).thenReturn(value)` lets the real service traverse the business branch under test without connecting to a database, HTTP service, or external system.

However, **more stubbing does not mean a better test**. When every test sets up a long list of responses, readers struggle to see which data actually drives the outcome. Unused stubs can mask bugs, create unnecessary constraints, and break tests during refactoring.

The principle of this lesson is: **each test declares only the dependency behaviors that its scenario genuinely needs**. Do not stub "just in case"; do not create shared default responses for every branch when only some branches use them; and verify only interactions that are meaningful to the business contract.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **stubbing** (configuring responses) from **assertion/verification** (checking outcomes and interactions).
2. Identify which dependencies are actually called and which responses decide the business branch in a scenario.
3. Write per-test stubbing using `when(...).thenReturn(...)` and `thenThrow(...)` without setting up redundant responses.
4. Avoid putting shared stubbing into `@BeforeEach` that hurts readability or triggers strict stubbing errors.
5. Understand why mock default values can make a test **pass by coincidence**, especially with `false`, `0`, `Optional.empty()`, and empty collections.
6. Use strict stubbing to catch unused stubs and fix the root cause instead of applying `lenient()` everywhere.
7. Keep unit tests stable across implementation-detail changes while still protecting business behavior.

## 2. "Minimal" Means Minimal by Behavior, Not Fewest Lines

A good unit test sets up the **exact input conditions** needed to execute the branch under test. For instance, suppose a checkout service has this flow:

```mermaid
flowchart TD
    A["Receive checkout request"] --> B{"Valid data?"}
    B -- "No" --> C["Throw error; no dependency calls yet"]
    B -- "Yes" --> D["Query StockGateway"]
    D --> E{"In stock?"}
    E -- "No" --> F["Return OUT_OF_STOCK"]
    E -- "Yes" --> G["Call PaymentGateway.charge"]
    G --> H{"Payment succeeded?"}
    H -- "No" --> I["Throw exception; do not save receipt"]
    H -- "Yes" --> J["Save receipt, return PAID"]
```

On each branch, the responses that must be configured differ:

| Scenario | Minimal Stubbing | No Stub Needed |
| --- | --- | --- |
| Invalid order | None | Stock, payment, receipt repository |
| Valid order, out of stock | `stock.hasStock(...) → false` (explicit intent) | Payment, receipt repository |
| In stock, payment succeeds | `stock.hasStock(...) → true`; `payment.charge(...) → receipt` | `receipts.save(...)` since it is a `void` method |
| In stock, payment declined | `stock.hasStock(...) → true`; `payment.charge(...)` throws error | Receipt repository |

"Minimal" **does not mean omitting a stub because Mockito happens to return the same default value**. For example, an unstubbed boolean normally returns `false`, yet you should still write `thenReturn(false)` when "out of stock" is an intentional condition of the test. Conversely, if the service validates inputs before calling the stock gateway, there is no reason to stub stock in an invalid-data test.

## 3. Running Example: A Real Checkout Service and Three Dependencies

### 3.1. Java 17 Code

The example uses interfaces as infrastructure boundaries. In unit tests, only the dependencies are replaced with mocks; `CheckoutService` is the real object.

```java
record CheckoutOrder(
        String id, String sku, int quantity, long totalVnd) {}

record PaymentReceipt(String reference) {}
record SavedReceipt(String orderId, String paymentReference) {}

enum CheckoutStatus {
    PAID,
    OUT_OF_STOCK
}

record CheckoutResult(CheckoutStatus status, String paymentReference) {}

interface StockGateway {
    boolean hasStock(String sku, int quantity);
}

interface PaymentGateway {
    PaymentReceipt charge(String orderId, long amountVnd);
}

interface ReceiptRepository {
    void save(SavedReceipt receipt);
}

final class PaymentRejectedException extends RuntimeException {
    PaymentRejectedException(String message) {
        super(message);
    }
}

final class CheckoutService {
    private final StockGateway stock;
    private final PaymentGateway payments;
    private final ReceiptRepository receipts;

    CheckoutService(
            StockGateway stock,
            PaymentGateway payments,
            ReceiptRepository receipts) {
        this.stock = java.util.Objects.requireNonNull(stock);
        this.payments = java.util.Objects.requireNonNull(payments);
        this.receipts = java.util.Objects.requireNonNull(receipts);
    }

    CheckoutResult checkout(CheckoutOrder order) {
        if (order == null
                || order.id() == null || order.id().isBlank()
                || order.sku() == null || order.sku().isBlank()
                || order.quantity() <= 0 || order.totalVnd() <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        if (!stock.hasStock(order.sku(), order.quantity())) {
            return new CheckoutResult(CheckoutStatus.OUT_OF_STOCK, null);
        }

        PaymentReceipt payment =
                payments.charge(order.id(), order.totalVnd());
        receipts.save(new SavedReceipt(order.id(), payment.reference()));

        return new CheckoutResult(
                CheckoutStatus.PAID, payment.reference());
    }
}
```

This service's responsibility is choosing the checkout branch and sending the appropriate collaborator requests. Tests **do not need** to spin up a database, open HTTP connections, or test the real execution logic of `StockGateway` and `PaymentGateway`; those belong in separate unit or integration tests at the proper layer.

### 3.2. Complete JUnit 5 and Mockito Test Class

Assume the project has JUnit Jupiter along with compatible versions of `mockito-core` and `mockito-junit-jupiter`. `MockitoExtension` automatically initializes `@Mock` fields. In `@BeforeEach`, we **only wire the real service**, without stubbing any responses yet.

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
    @Mock PaymentGateway payments;
    @Mock ReceiptRepository receipts;

    CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(stock, payments, receipts);
    }

    @Test
    void duLieuSaiDuocTuChoiTruocKhiGoiPhuThuoc() {
        CheckoutOrder order = new CheckoutOrder("O-1", "BOOK-1", 0, 250_000L);

        assertThrows(IllegalArgumentException.class,
                () -> service.checkout(order));

        verifyNoInteractions(stock, payments, receipts);
    }

    @Test
    void hetHangThiKhongThuTien() {
        CheckoutOrder order = new CheckoutOrder("O-2", "BOOK-1", 2, 250_000L);
        when(stock.hasStock("BOOK-1", 2)).thenReturn(false);

        CheckoutResult actual = service.checkout(order);

        assertEquals(
                new CheckoutResult(CheckoutStatus.OUT_OF_STOCK, null), actual);
        verifyNoInteractions(payments, receipts);
    }

    @Test
    void thanhToanThanhCongThiLuuBienNhan() {
        CheckoutOrder order = new CheckoutOrder("O-3", "BOOK-1", 2, 250_000L);
        when(stock.hasStock("BOOK-1", 2)).thenReturn(true);
        when(payments.charge("O-3", 250_000L))
                .thenReturn(new PaymentReceipt("PAY-99"));

        CheckoutResult actual = service.checkout(order);

        assertEquals(
                new CheckoutResult(CheckoutStatus.PAID, "PAY-99"), actual);
        verify(receipts).save(new SavedReceipt("O-3", "PAY-99"));
    }

    @Test
    void thanhToanBiTuChoiThiKhongLuuBienNhan() {
        CheckoutOrder order = new CheckoutOrder("O-4", "BOOK-1", 1, 250_000L);
        when(stock.hasStock("BOOK-1", 1)).thenReturn(true);
        when(payments.charge("O-4", 250_000L))
                .thenThrow(new PaymentRejectedException("Declined"));

        assertThrows(PaymentRejectedException.class,
                () -> service.checkout(order));

        verifyNoInteractions(receipts);
    }
}
```

Each test covers **Arrange – Act – Assert – Verify** when needed; it is not mandatory to split them into four commented blocks.

Notable points:

- The **invalid data** test stubs nothing: the service must stop before touching any dependency.
- The **out of stock** test only stubs `hasStock(false)`; it does not fabricate a "successful payment" because the service must not call payment.
- The **success** test needs two dependency outcomes to reach receipt persistence; `save(...)` is a `void` method so Mockito does nothing by default without needing `doNothing()`.
- The **payment failure** test simulates the exception at the exact step; it does not stub saving the receipt since that is never called.
- `verifyNoInteractions(...)` appears only on branches where **not executing side effects** is an important guarantee.

Java `record`s compare by value, so `assertEquals(new CheckoutResult(...), actual)` and `verify(receipts).save(new SavedReceipt(...))` check their contents without needing an `ArgumentCaptor` unless required.

## 4. Why Should You Not Stub Everything in `@BeforeEach`?

A common pattern is putting "nice default" responses in setup for **all** tests:

```java
@BeforeEach
void setUp() {
    service = new CheckoutService(stock, payments, receipts);

    // Do not put defaults in setup unless every test uses them.
    when(stock.hasStock("BOOK-1", 2)).thenReturn(true);
    when(payments.charge("O-3", 250_000L))
            .thenReturn(new PaymentReceipt("PAY-99"));
}
```

This creates two problems:

1. In the **invalid data** test, the service calls neither stock nor payment, so both stubs are unused.
2. In the **out of stock** test, `hasStock(...)` needs to return `false`; a shared `true` response contradicts the scenario and can send the test down the wrong branch.

With `MockitoExtension` and its default **strict stubbing**, unused stubs fail the test with `UnnecessaryStubbingException`. That is normally a signal that setup is detached from the scenario, **not** a reason to turn off strictness across the whole test suite.

### What Should Go Into Shared Setup?

Put **structural** wiring there, not business assumptions:

```java
@BeforeEach
void setUp() {
    service = new CheckoutService(stock, payments, receipts);
}
```

If tests share repetitive input data, create a small factory:

```java
private CheckoutOrder validOrder(String id) {
    return new CheckoutOrder(id, "BOOK-1", 2, 250_000L);
}
```

This helper only **constructs real data**, does not stub, and does not silently decide branches. Readers can see immediately inside each `@Test` which responses are configured.

Consider shared stubbing only if every test in a group genuinely requires **the exact same response with the exact same meaning**, and splitting into a dedicated test class makes that setup clear. Do not optimize line count by hiding all `when(...)` calls inside a helper that introduces hidden behavior.

## 5. Default Values Can Make Tests Pass Unintentionally

Mockito has default answers for unstubbed calls: `boolean` is usually `false`, numeric types are 0, `Optional` is empty, many `Collection`s are empty, and objects are usually `null`.

Consider this test:

```java
@Test
void hetHangNhungKhongKhaiBaoDuLieu() {
    CheckoutOrder order = new CheckoutOrder("O-2", "BOOK-1", 2, 250_000L);

    CheckoutResult actual = service.checkout(order);

    assertEquals(CheckoutStatus.OUT_OF_STOCK, actual.status());
}
```

If `stock` is a default mock, `stock.hasStock(...)` returns `false` even though the test never described the inventory state. The test can still pass. That does not prove the service actually used inventory data properly or handled the in-stock case correctly.

The out-of-stock test should include:

```java
when(stock.hasStock("BOOK-1", 2)).thenReturn(false);
```

and there must be a test for the **in-stock** branch with `thenReturn(true)` plus assertions on the payment outcome. When scenarios cover opposite values, bugs such as accidentally flipping `if (!stock.hasStock(...))` to `if (stock.hasStock(...))` are caught readily.

Another example is a repository returning `Optional.empty()` when unstubbed:

```java
interface CustomerRepository {
    java.util.Optional<String> findEmail(String customerId);
}

CustomerRepository customers = org.mockito.Mockito.mock(CustomerRepository.class);
// Default is normally Optional.empty():
boolean absent = customers.findEmail("C-1").isEmpty();
```

Stub `Optional.empty()` in the "not found" test and `Optional.of("...")` in the "found" test. Minimal does not mean **leaving critical data to default answers**.

## 6. Staying Minimal with `thenReturn`, `thenThrow`, and `void` Methods

Each kind of response should use the right API:

| Test Need | Suitable Stubbing | Note |
| --- | --- | --- |
| Dependency returns a fixed result | `when(mock.call(args)).thenReturn(value)` | Keep arguments aligned with scenario |
| Dependency signals error with a runtime exception | `when(mock.call(args)).thenThrow(exception)` | Assert both error outcome and absence of side effects |
| `void` method succeeds, no fake side effect needed | **Do not stub** | Mockito skips real `void` logic on mocks by default |
| `void` method must throw an error | `doThrow(exception).when(mock).call(args)` | Needed to simulate failure on a `void` collaborator |
| Result varies by arguments as part of the fixture | `thenAnswer(invocation -> ...)` | Only when `thenReturn` is not clear enough |
| Response changes across multiple calls | `thenReturn(first, second)` | Only when retry/sequence of responses is the scenario contract |

Example with `void`:

```java
interface NotificationGateway {
    void send(String address, String text);
}

NotificationGateway notifications =
        org.mockito.Mockito.mock(NotificationGateway.class);

// Success: doNothing() is not needed.
notifications.send("buyer@example.test", "Paid");
org.mockito.Mockito.verify(notifications)
        .send("buyer@example.test", "Paid");
```

When testing a send error:

```java
doThrow(new IllegalStateException("SMTP unavailable"))
        .when(notifications)
        .send("buyer@example.test", "Paid");
```

This illustrates syntax for a separate test; `doThrow` requires `import static org.mockito.Mockito.doThrow;`. Do not add SMTP error stubs to tests that do not perform a send operation.

## 7. Match Precisely What Matters to Business Logic

Minimal does not mean using a broad `any()` matcher just to type less. If the goal is charging the right order, the arguments sent to `PaymentGateway` are part of the contract to protect.

Overly broad example:

```java
when(payments.charge(anyString(), anyLong()))
        .thenReturn(new PaymentReceipt("PAY-99"));
```

If the service sends the wrong order ID or total amount, the stubbing still matches; the test can miss the bug. In the checkout example, write:

```java
when(payments.charge("O-3", 250_000L))
        .thenReturn(new PaymentReceipt("PAY-99"));
```

When part of the arguments truly does not matter, a matcher is the right choice. For example, with a gateway signature `find(String region, String sku)` where the test focuses only on SKU:

```java
when(catalog.find(anyString(), eq("BOOK-1")))
        .thenReturn(java.util.Optional.of(book));
```

`catalog` and `book` here are hypothetical fixtures of a standalone example. If mixing matchers with other arguments in one call, **every** argument must use a matcher (such as `anyString()` and `eq("BOOK-1")`). Remember this rule to avoid `InvalidUseOfMatchersException`.

Do not add `verify(...)` for every call already covered by a stub. Stubbing sets up the **response**; add `verify` only when protecting an **interaction or side effect**. For a value-returning method, asserting the service's output is often enough.

## 8. Strict Stubbing: A Signal to Clean Up Fixtures

In JUnit 5, `@ExtendWith(MockitoExtension.class)` normally enables `STRICT_STUBS` strictness by default. Two important signals:

- **Unused stubbing:** declaring `when(...)` that is never actually used in the test. Mockito can report `UnnecessaryStubbingException`.
- **Stubbing argument mismatch:** code invokes a method with arguments differing from the stubbed case. In matching contexts, Mockito can report `PotentialStubbingProblem`.

Example:

```java
@Test
void testDungDuLieuKhongHopLe() {
    when(stock.hasStock("BOOK-1", 2)).thenReturn(true); // Unused stub.

    assertThrows(IllegalArgumentException.class,
            () -> service.checkout(
                    new CheckoutOrder("O-9", "BOOK-1", 0, 250_000L)));
}
```

**Best fix:** delete the `when(...)` line. There is no need to change service logic, add fake behavior, or apply `lenient()` to hide this stub, because the invalid-data branch is not allowed to touch stock.

Mismatch case:

```java
when(stock.hasStock("BOOK-1", 2)).thenReturn(true);
// Yet the test's order has quantity = 3.
```

Before loosening the matcher, check whether the right quantity is 2 or 3. Either the fixture is wrong, or the service miscalculated quantity. Using `anyInt()` just to silence the warning can mask the very bug the test should catch.

**Strict stubbing is not a mode that "forbids all unstubbed calls".** An unstubbed call can still receive a default value depending on context. Reliable tests still require proper scenarios and assertions.

### When Should `lenient()` Be Considered?

`lenient()` can be useful for a shared fixture that is genuinely hard to split, or specialized test structures that intentionally tolerate unused stubs. However:

```java
lenient().when(stock.hasStock("BOOK-1", 2)).thenReturn(true);
```

is not the default cure for `UnnecessaryStubbingException`. It tells Mockito to skip certain strictness checks on that stubbing, giving the test less signal when setup is wrong. Whenever possible, **move the stub into the specific test**, split classes by context, or remove the extra stub.

## 9. Signs a Test Is Over-Declaring Behavior

| Sign | Consequence | Adjustment |
| --- | --- | --- |
| Every test has 10–15 `when(...)` lines even for one branch | Hard to tell which condition drives the outcome | Keep only calls that are actually executed |
| Shared setup stubs payment even for invalid-data tests | Redundant, may fail strict stubbing | Shared setup only constructs objects |
| Every test calls `doNothing()` on every `void` method | Noise that adds no reliability | Omit stubbing successful `void` calls without a reason |
| Stubs a default value without testing the opposite branch | Test passes via default mock | Keep explicit stubs and add tests for other data/branches |
| Uses `any()` for business-critical arguments | Masks wrong data | Use concrete values or `eq(...)` |
| Simulates complex state with lots of `thenAnswer` | Fixture turns into hard-to-test logic | Consider a fake/in-memory implementation |
| `verifyNoMoreInteractions(...)` in every test | Breaks easily when harmless interactions are added | Verify meaningful side effects |

If adding an auxiliary field to a service forces dozens of tests to update their setup even though business behavior did not change, that is a sign mocks are describing too many implementation details.

## 10. Using Helpers Properly Without Hiding the Scenario

Helpers should reduce technical noise while keeping **branch-deciding conditions** visible.

A low-risk helper builds input data:

```java
private CheckoutOrder order(String id, int quantity) {
    return new CheckoutOrder(id, "BOOK-1", quantity, 250_000L);
}
```

By contrast, a helper like:

```java
private void stubEverythingForSuccessfulCheckout() {
    when(stock.hasStock("BOOK-1", 2)).thenReturn(true);
    when(payments.charge("O-3", 250_000L))
            .thenReturn(new PaymentReceipt("PAY-99"));
    // More and more stubs tend to get added here over time.
}
```

should only be used when the helper's name and test context make clear that **both responses are needed**. Never call this helper from out-of-stock, invalid-data, or pre-payment failure tests.

In many cases, two `when(...)` lines right inside `@Test` are clearer than a hidden helper. The goal is test comprehensibility, **not minimizing line count at all costs**.

## 11. Designing Tests Resilient to Refactoring

Minimal stubbing shields tests against internal changes:

- **Do not stub intermediate getters** if you can pass real value objects or design an API returning what the service needs.
- **Do not mock the unit under test itself:** the logic being verified must run for real.
- **Do not verify getter call counts** if that count is not part of the contract.
- **Do not mock static methods/constructors just to bypass internally constructed dependencies** when constructor injection can improve the design.
- **Do not mock internal sub-results of the algorithm itself;** stub only responses from dependencies outside the unit boundary.

Suppose `CheckoutService` changes from saving receipts directly to calling an event-recording adapter. Tests that only assert "the customer receives status PAID" can keep their output assertions; tests whose contract genuinely requires saving receipts will evolve with that contract. A test should not turn red merely because the service reads stock twice instead of once, unless **never reading stock twice** is a defined business or performance requirement.

If a service relies on an API requiring chained stubs like `getClient().getRepository().find(...)`, do not rush to `RETURNS_DEEP_STUBS` as a permanent fix. Consider a dedicated port like `StockGateway.hasStock(...)`. That makes both the design and the tests meaningfully shorter.

## 12. Practical Workflow Before Writing `when(...)`

When starting a test, answer these questions in order:

1. **Which rule does this scenario protect?** For example, "do not charge if out of stock".
2. **Which input triggers the branch?** Valid order, quantity = 2.
3. **Which dependency will be called before the outcome is observable?** `StockGateway`.
4. **Which response is needed to enter the branch?** `hasStock(...) == false`.
5. **Do we need to fake dependencies on unreached branches?** No; do not stub payment or receipt repository.
6. **What is the key assertion?** `OUT_OF_STOCK` status and no charge or receipt save.
7. **Are all stubbings actually used?** If not, remove them or check the fixture.

Once the test passes, read it without looking at the service code. If a reader understands the condition, action, and outcome from the test alone, the setup is clear enough. If they must trace through multiple helpers to see why payment succeeded, move the stubs closer to the scenario.

## 13. Practice Exercises

Given a verification-code sender with three ports:

```java
interface UserDirectory {
    java.util.Optional<String> phoneOf(String userId);
}

interface SmsGateway {
    void send(String phone, String code);
}

interface CodeGenerator {
    String nextCode();
}
```

`VerificationService.sendCode(userId)` must:

1. Reject a blank `userId` before calling any dependency.
2. Not send SMS if `phoneOf(userId)` returns `Optional.empty()`.
3. If a phone number exists, fetch a code from `CodeGenerator` and send it via `SmsGateway` with the right phone and code.
4. If code generation fails, do not send SMS.

Write **four separate tests**, using `MockitoExtension` and the real service. Stub `phoneOf(...)` only in tests that look up the phone number, stub `nextCode()` only on scenarios reaching code generation, and use `doThrow(...)` only if a `void` method needs to simulate failure.

Compare your results:

| Test | Required Stubs for Scenario | Core Assertion / Verification |
| --- | --- | --- |
| Blank user ID | None | Exception thrown, no port interactions |
| No phone number | `phoneOf(id) → Optional.empty()` | Generator and SMS not called |
| Successful send | `phoneOf(id) → Optional.of(phone)`; `nextCode() → code` | `verify(sms).send(phone, code)` |
| Code generation error | `phoneOf(id) → Optional.of(phone)`; `nextCode()` throws | Exception thrown and no SMS sent |

Try moving all three stubs into `@BeforeEach`. If strict stubbing reports an error or the tests become harder to read, move them back into each `@Test`. Then change the internal implementation of `VerificationService` without changing its contract to evaluate how resilient your tests are.

## 14. Summary

**Stubbing is the input data of a single scenario, not an inventory of everything a mock could ever do.** In Mockito tests:

- Build the SUT and mocks in shared setup, while **declaring responses per concrete test**.
- Stub only the calls needed for the tested branch to run; remove extra stubs and avoid unnecessary `void` success configuration.
- Intentionally stub even values matching Mockito's defaults when they represent an important condition, and test the opposite branch as well.
- Use strict stubbing as feedback to improve fixtures; do not disable it globally just to get green builds.
- Assert observable outputs and verify business-meaningful interactions, avoiding prescribing internal details.

When **Arrange is short, accurate, and close to Act/Assert**, the test becomes a clear specification of business behavior. That is the real payoff of keeping behavior declarations minimal: easy to read, easy to debug, and resilient to refactors that preserve the contract.

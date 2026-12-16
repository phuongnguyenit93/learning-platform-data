# Terminology Map: Test Double, Stubbing, Verification, and Spy

> **Overview — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> In Java unit testing, *test doubles* replace dependencies so a unit of code can be tested under controlled conditions. This article distinguishes **dummy, stub, fake, mock, and spy**, and places **stubbing, argument matchers, verification, and `ArgumentCaptor`** in their proper roles within Mockito. The goal is to verify important outcomes and interactions without making tests brittle during refactoring.

## 1. Reading the Map Along Two Axes

A **test double** is an object used in place of a real *collaborator* of the **SUT** (*system under test* — the code being tested). For instance, when testing `CheckoutService`, we can replace the price-lookup service or receipt-sending gateway so the test does not touch a database, network, or external system.

Two groups of terms are often conflated:

| Question | Term | Meaning |
| --- | --- | --- |
| **What kind of substitute object are we using?** | Dummy, stub, fake, mock, spy | Classification by how the substitute object participates in the test. |
| **What do we do with that object?** | Stubbing | Defining the response or behavior when a call occurs. |
| | Verification | Checking that an interaction occurred (or did not occur). |
| | Argument matcher | Expressing matching conditions for parameters in stubbing/verification. |
| | `ArgumentCaptor` | Capturing an argument from a call to assert details afterward. |

**Key point:** `mock()` in the **Mockito** library creates an object that can *both be stubbed and verified*. In classic test double taxonomy, the word *mock* usually emphasizes interaction verification. Therefore, "mock" can refer to **a testing role** or **an object created by Mockito's API**; check the context.

## 2. Five Common Types of Test Doubles

| Type | Characteristic | Illustrative scenario |
| --- | --- | --- |
| **Dummy** | Passed merely to fill parameter lists; the test does not use its behavior. | Passing an `AuditContext` object that the tested branch never reads. |
| **Stub** | Returns preset data or throws preset errors so the SUT follows a specific branch. | `catalog.priceOf("BOOK")` returns `125.00`. |
| **Fake** | Has a working implementation simpler than the real one, usually storing state in memory. | `InMemoryUserRepository` using a `Map` instead of a database. |
| **Mock** | Allows observing/verifying interactions with a collaborator, usually against test expectations. | Confirming the receipt-sending gateway was called exactly once. |
| **Spy** | Wraps or copies a real object's state so real methods run by default while selected calls can be stubbed/verified. | Tracking `add()` on a real list or intercepting one expensive method on a legacy object. |

These types describe **intended usage**, not five mandatory Java classes. A Mockito object created via `mock(PriceCatalog.class)` can play the role of a *stub* if the test only needs it to return a price. When the test calls `verify(...)` to confirm a call happened, that same object is being used for interaction verification.

**Choose by need:** need fixed response data → use a stub; need a simple stateful implementation → consider a fake; need to prove an effect through a dependency port → use verification on a mock. Only use a spy when you truly need most of the object's real behavior and understand its side effects.

## 3. Stubbing: Setting Up Before Running the SUT

*Stubbing* answers the question: **"If the dependency is called like this, how should it respond?"** With Mockito, two familiar forms are:

```java
PriceCatalog catalog = mock(PriceCatalog.class);

when(catalog.priceOf("BOOK"))
    .thenReturn(new BigDecimal("125.00"));

when(catalog.priceOf("UNKNOWN"))
    .thenThrow(new IllegalArgumentException("Unknown SKU"));
```

Here `PriceCatalog` is a dependency interface defined by the application; `when(...).thenReturn(...)` and `thenThrow(...)` are Mockito APIs. This setup **does not prove** the SUT called `priceOf`: it only prepares a response *if* a matching call occurs. Avoid setting up too many unused stubs; under *strict stubbing* configuration, Mockito can raise `UnnecessaryStubbingException` when the test finishes.

Standard unstubbed mocks return default values matching the return type (such as `false`, `0`, `null`, or an empty value for certain collection types). Do not treat default values as intentional business data.

## 4. Verification: Confirming Meaningful Interactions

*Verification* answers a different question: **"Did the SUT call the collaborator in the promised way?"**

```java
verify(receiptSender).send(any(Receipt.class));              // Default: exactly 1 time
verify(receiptSender, times(2)).send(any(Receipt.class));   // Exactly 2 times
verify(receiptSender, never()).send(any(Receipt.class));    // Zero times
```

These three lines illustrate **three expectations across different test scenarios**; do not apply all three to the same SUT execution.

Verification is only appropriate when **the interaction itself is part of observable behavior**, such as sending a receipt after payment, not sending notifications on invalid input, or recording an audit event. For pure calculations, prefer `assertEquals` on the return value instead of confirming every internal method call.

Distinguish three statements:

1. **Stubbing:** "If price of `BOOK` is queried, return `125.00`."
2. **Assertion:** "The total amount returned by the SUT is `250.00`."
3. **Verification:** "The SUT sent a receipt containing that total amount."

The three statements serve different purposes. `when(...)` does not replace `verify(...)`; likewise, `verify(...)` does not automatically verify business results unless the test asserts the relevant data.

## 5. Complete Java Example: Stub Inputs, Assert Output, Verify Effects

The example uses **JUnit 5** and **Mockito**. `CheckoutService` simply performs a calculation and sends a receipt; prices come from `PriceCatalog`, and delivery goes through `ReceiptSender`. Both are dependency boundaries that unit tests can replace.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

class CheckoutServiceTest {
    interface PriceCatalog {
        BigDecimal priceOf(String sku);
    }

    interface ReceiptSender {
        void send(Receipt receipt);
    }

    static final class Receipt {
        final String email;
        final BigDecimal total;

        Receipt(String email, BigDecimal total) {
            this.email = email;
            this.total = total;
        }
    }

    static final class CheckoutService {
        private final PriceCatalog catalog;
        private final ReceiptSender sender;

        CheckoutService(PriceCatalog catalog, ReceiptSender sender) {
            this.catalog = catalog;
            this.sender = sender;
        }

        BigDecimal checkout(String sku, int quantity, String email) {
            if (quantity <= 0) {
                throw new IllegalArgumentException("Quantity must be positive");
            }

            BigDecimal total = catalog.priceOf(sku)
                    .multiply(BigDecimal.valueOf(quantity));
            sender.send(new Receipt(email, total));
            return total;
        }
    }

    @Test
    void tinh_tong_tien_va_gui_bien_nhan() {
        // Arrange: replace both dependencies and stub the price.
        PriceCatalog catalog = mock(PriceCatalog.class);
        ReceiptSender sender = mock(ReceiptSender.class);
        when(catalog.priceOf("BOOK"))
                .thenReturn(new BigDecimal("125.00"));
        CheckoutService sut = new CheckoutService(catalog, sender);

        // Act: call the exact public behavior under test.
        BigDecimal total = sut.checkout("BOOK", 2, "a@example.com");

        // Assert: verify business output.
        assertEquals(new BigDecimal("250.00"), total);

        // Verify + capture: check that the receipt was actually sent.
        ArgumentCaptor<Receipt> captor = ArgumentCaptor.forClass(Receipt.class);
        verify(sender).send(captor.capture());
        assertEquals("a@example.com", captor.getValue().email);
        assertEquals(new BigDecimal("250.00"), captor.getValue().total);
    }
}
```

The test above does not access real services. It isolates the calculation from the data source and the receipt delivery system; it verifies only **one meaningful interaction**, the send-receipt call. `ArgumentCaptor` is useful here because `Receipt` is data constructed internally by the SUT. The test verifies its contents without depending on how the SUT builds the object across intermediate steps.

## 6. How Do Argument Matchers and `ArgumentCaptor` Differ?

**Argument matchers** specify matching conditions *directly inside the stubbing/verification declaration*:

```java
when(catalog.priceOf(anyString()))
    .thenReturn(new BigDecimal("125.00"));

verify(sender).send(argThat(receipt ->
    "a@example.com".equals(receipt.email)
        && receipt.total.compareTo(new BigDecimal("250.00")) == 0
));
```

**`ArgumentCaptor`** fits when you need to extract the argument to perform multiple clear assertions after calling `verify`:

```java
ArgumentCaptor<Receipt> captor = ArgumentCaptor.forClass(Receipt.class);
verify(sender).send(captor.capture());
assertEquals("a@example.com", captor.getValue().email);
```

Important Mockito rule: **if you use a matcher for one parameter in a call, every parameter in that call must be expressed using a matcher**. For instance, `verify(port).send(eq("a@example.com"), anyString())` is valid for a method taking two `String` parameters; `verify(port).send("a@example.com", anyString())` is invalid. `anyString()` only matches non-`null` strings; if `null` is a case under test, state that condition explicitly with `isNull()` or an appropriate matcher.

You do not need `ArgumentCaptor` for every argument. When you only need to assert a simple value, `verify(port).send(eq(expected))` or `argThat(...)` is often more readable.

## 7. Spy: Real Behavior by Default, with Optional Interception

Unlike `mock(...)`, a **Mockito spy** calls the real method by default if that method has not been stubbed. This is useful when you want to observe a real object or replace part of a hard-to-control behavior.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

import java.util.ArrayList;
import java.util.List;

List<String> spyList = spy(new ArrayList<String>());

// Safe when stubbing get(0) on an empty list:
doReturn("demo").when(spyList).get(0);
assertEquals("demo", spyList.get(0));

spyList.add("real");                  // Real add(): mutates the list
assertEquals(1, spyList.size());      // Real size()
verify(spyList).add("real");         // Spy also tracks interactions
```

With a spy, writing `when(spyList.get(0)).thenReturn("demo")` will **call the real `get(0)` while setting up the stub**, throwing `IndexOutOfBoundsException` when the list is empty. `doReturn(...).when(spy)...` avoids the real call at setup time. This is an important practical difference between stubbing a regular mock and stubbing a spy.

Spies can make tests unpredictable if real methods write files, send requests, mutate state, or depend on time. Mockito also typically creates spies based on the object's state at creation time; do not assume every change on the original reference automatically reflects on the spy. Prefer testing real objects directly when no interception is needed; if a dependency is hard to isolate, consider improving the design so an interface can be injected.

## 8. Choosing Wisely and Avoiding Brittle Tests

| Practical need | Appropriate approach | What to avoid |
| --- | --- | --- |
| Supplying input data to the SUT | Stub dependency behavior with `when(...).thenReturn(...)`. | Stubbing every method "just in case". |
| Needing a simple readable/writable data store | In-memory fake, e.g., a `Map`-backed repository. | Confusing a fake with real database integration testing. |
| Knowing whether a notification was sent | `verify(sender)` on the important send call. | Verifying every lookup, transformation, or internal helper call. |
| Inspecting the contents of a sent object | `ArgumentCaptor` or `argThat`. | Comparing entire object graphs irrelevant to the business requirement. |
| Keeping part of a real object's behavior | Controlled spy; consider `doReturn` when stubbing. | Spying on the SUT just to intercept internal methods, coupling the test to implementation. |

Several guidelines help tests survive refactoring:

- Follow **Arrange – Act – Assert**: set up inputs, invoke one behavior, verify outputs and required effects. `verify` can go in the Assert section.
- Prefer **state/output assertions** for calculation logic; verify **boundary interactions** when they are part of the business contract (sending emails, charging payments, logging events, etc.).
- By default, `verify(mock).call(...)` already means **exactly once**; only use `times(...)` or `never()` when the count or non-invocation is meaningful.
- Avoid scattering `verifyNoMoreInteractions(...)` everywhere: a valid refactor adding an internal call can break tests even though user-facing behavior hasn't changed.
- Mock the **SUT's dependencies**, keeping the SUT a real object; avoid tests depending on call order unless call order is a business requirement.

### Self-Check for Understanding

1. If a test creates `mock(PriceCatalog.class)`, configures `when(...).thenReturn(...)`, and does not call `verify`, what role is that object serving? **Stub**.
2. If a test needs to ensure a receipt is *not sent* when quantity is negative, which operation should be used? **Verification**, such as `verify(sender, never()).send(any(Receipt.class))`, after executing the corresponding branch.
3. Why can `when(spy.get(0)).thenReturn(...)` fail before the SUT even runs? **Because the real call executes during stub setup**; consider `doReturn(...).when(spy)...`.
4. If you change the total-calculation algorithm while keeping the total and receipt right, should a good test fail? **No**: tests should anchor on outcomes and meaningful interactions rather than implementation details.

**Remember:** a *test double* is a substitute object; *stubbing* decides what it returns; *verification* confirms how the SUT interacted; *argument matchers* describe matching conditions; *ArgumentCaptor* captures call arguments; *spy* enables partial observation/interception over real behavior. Understanding each tool's role is the first step toward using Mockito effectively and writing less brittle unit tests.

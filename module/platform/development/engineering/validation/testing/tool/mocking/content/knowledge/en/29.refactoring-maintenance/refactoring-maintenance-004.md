# Removing Unused Behavior Declarations with Strict Stubbing

In the **Refactoring and Maintenance** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module, we continue practicing test doubles and Mockito to isolate dependencies in Java unit tests: from stubbing and argument matchers to `verify` and `ArgumentCaptor`. Alongside fast mock creation, Mockito also helps detect **unused behavior declarations** (*unused stubbings*) that make tests harder to read, confuse business branches, and add maintenance churn during refactoring.

A common error is `UnnecessaryStubbingException`. For example, a test checks invalid input, yet `@BeforeEach` already stubbed the repository, gateway, and publisher for the success branch. The SUT rejects the input immediately during validation and **never calls** those collaborators. With **strict stubbing**, Mockito can report that configured stubs were never used in the current test run. That is a signal to **remove or move stubs to the appropriate scenarios**, not a default reason to turn on `lenient()`.

> **Core message:** declare collaborator responses only when the test **genuinely needs** those responses. Strict stubbing is a quality check on mock configuration; it does not replace assertions on business outcomes and does not require `verify` on every call.

This lesson focuses on a safe refactoring path: moving from an "all-behaviors preconfigured" fixture to a minimal fixture where each test declares only the responses along its own execution path. The SUT runs for real; records/value objects are real data; mocks, stubs, fakes, and spies are chosen by purpose.

## 1. Learning Objectives

After this lesson, you can:

1. Explain what **stubbing** is, when a stub counts as used, and why unused configuration makes tests brittle.
2. Understand the roles of `Strictness.STRICT_STUBS`, `Strictness.WARN`, and `Strictness.LENIENT` in context and how `MockitoExtension` applies strictness.
3. Distinguish `UnnecessaryStubbingException` from `PotentialStubbingProblem`, `WantedButNotInvoked`, `TooManyActualInvocations`, and matcher errors.
4. Spot shared stubs placed in `@BeforeEach` that are only useful to a few tests.
5. Refactor by **moving stubbing into individual tests**, using clearly named `given...` helpers and calling them only when needed.
6. Write Java 17, JUnit 5, and Mockito unit tests for success, validation failure, out-of-stock, declined payment, storage failure, and event publishing failure branches.
7. Know when to use local `lenient().when(...)`, the risks of `@MockitoSettings(strictness = Strictness.LENIENT)`, and why warnings should not be silenced with an overly broad mode.
8. Avoid confusing strict stubbing with **verifying every interaction**; prioritize output assertions and meaningful side effects.
9. Clean up unused stubbing in legacy test suites in a controlled manner without losing regression-detection power.

## 2. Stubbing, Invocation, and Verification Are Three Distinct Concepts

A Mockito mock is a **test double** capable of returning preconfigured values and recording calls made by the SUT.

- **Stubbing:** in Arrange, we declare `when(stock.hasStock("SKU-A", 2)).thenReturn(true)` so the collaborator returns a scripted response.
- **Invocation:** in Act, the real SUT calls `stock.hasStock("SKU-A", 2)`; this is the interaction Mockito receives.
- **Verification:** after Act, the test may check `verify(stock).hasStock("SKU-A", 2)` when checking inventory is a contract requirement worth protecting.

A stub counts as **used** when a matching call passes through it during the test. Whether the test writes `verify(...)` **does not determine** whether the stub was used.

Example:

```java
StockGateway stock = mock(StockGateway.class);

// Stubbing
when(stock.hasStock("SKU-A", 2)).thenReturn(true);

// Invocation using the stub:
boolean available = stock.hasStock("SKU-A", 2);

// Assertion/verification:
assertTrue(available);
verify(stock).hasStock("SKU-A", 2);
```

The snippet above only illustrates the API and lacks an SUT; in complete business unit tests, **Act must call the real SUT**, not merely query the mock itself to confirm what you just stubbed.

Conversely:

```java
StockGateway stock = mock(StockGateway.class);

when(stock.hasStock("SKU-A", 2)).thenReturn(true);

// No SUT or code calls stock.hasStock("SKU-A", 2).
// In a test managed with STRICT_STUBS,
// this stubbing may be reported as unnecessary at the end of the test.
```

When seeing the error, the first question is not "how do I make Mockito ignore it?", but **"why did the test declare this response if nothing needs it?"**.

### Diagram of a Test Run with Strict Stubbing

```mermaid
flowchart TD
    A["JUnit prepares mocks"] --> B["Arrange: declare needed stubs"]
    B --> C["Act: call real SUT"]
    C --> D["Mockito records invocations and used stubs"]
    D --> E["Assert outcomes + verify key interactions"]
    E --> F["MockitoExtension finishes test run"]
    F --> G{"Any unused stubs?"}
    G -->|"No"| H["No unused stubbing warning"]
    G -->|"Yes"| I["UnnecessaryStubbingException<br/>under strict stubbing"]
```

The error typically surfaces during the **test-teardown phase managed by `MockitoExtension`**, even after assertions inside the `@Test` body have finished. That explains the feeling of "the test looked like it passed, then turned red afterward".

## 3. What Does Strict Stubbing Actually Control?

In modern Mockito configurations, JUnit Jupiter's `MockitoExtension` usually uses **strict stubbing** by default. Depending on the version and how Mockito is initialized, you can also set strictness explicitly.

Three common modes:

| Mode | General Behavior | When to Consider? |
| --- | --- | --- |
| `Strictness.STRICT_STUBS` | Detects unused stubs; can catch stub argument mismatches early; supports less repetitive interaction verification in some APIs. | **Recommended choice** for Mockito unit tests with proper lifecycle management. |
| `Strictness.WARN` | Can surface hints about unused stubs or argument mismatches as warnings instead of failures in supported contexts. | Legacy test transition phase, though warnings still need cleanup. |
| `Strictness.LENIENT` | Relaxes strict stubbing checks. | Justified exceptions; avoid applying across the entire suite. |

**More precisely:** strict stubbing does not mean "every mock method must be called once", nor does it mean `verifyNoMoreInteractions(...)`. It only evaluates how a test **declares and uses stubbings** within the Mockito-managed lifecycle.

### Two Notable Benefits

**1. Catching unnecessary stubbing.** A test may produce the right outcome yet still contain leftover `when(...)` lines. Strict mode helps clean them up so Arrange closely matches the real path.

**2. Catching certain stubbing argument mismatches.** For instance, stubbing `gateway.fetch("A")` while the SUT calls `gateway.fetch("B")`. Mockito may report `PotentialStubbingProblem` in specific strict-mode contexts instead of silently returning a default value. Triggering depends on the scenario/heuristics and stubbing style, so **you should not claim every argument mismatch always throws the exact same exception**.

### Strictness Is Not Business Coverage

A test without unused stubbing can still be wrong:

```java
when(stock.hasStock("SKU-A", 2)).thenReturn(true);

// The SUT could miscalculate the total even though the stub was used.
CheckoutReceipt receipt = sut.checkout(command);

// Without assertEquals(expectedTotal, receipt.totalVnd()),
// strict stubbing will not automatically catch the wrong calculation.
```

A "used" stub only means an invocation went through that configuration; it does not prove **the SUT's output** is right or that persisted/published data is right. Always keep assertions and verifications tied to the contract.

## 4. Recognizing `UnnecessaryStubbingException` in Error Reports

A condensed message typically includes details like:

```text
org.mockito.exceptions.misusing.UnnecessaryStubbingException:
Unnecessary stubbings detected.
Clean & maintainable test code requires zero unnecessary code.
Following stubbings are unnecessary:
  1. -> at CheckoutServiceTest.setUp(...:line)
  2. -> at CheckoutServiceTest.setUp(...:line)
```

This is a **structural illustration of the message**, not verbatim output captured from a specific version.

Look at:

1. **File and line where the stub was created:** often `@BeforeEach` or a fixture setup helper.
2. **Which test was running:** validation, out-of-stock, or failure cases may not touch happy-path stubs.
3. **Actual SUT path:** did it stop at a `throw` or `return` before the collaborator?
4. **Method + argument pair:** a call to the same method with different arguments might not match that stub.
5. **Lifecycle:** `MockitoExtension` checks at the end of the test; an error after Act does not mean Mockito "called extra methods".

**Do not fix this by adding `verify(...)`** for a method the SUT never called. `verify` does not create an invocation or mark an unused stub as used; it only demands a non-existent interaction and makes the test fail differently.

**Do not fix this by calling the mock directly at the end of the test** just to "consume" the stub:

```java
// COUNTER-EXAMPLE: zero business testing value.
stock.hasStock("SKU-A", 2); // Extra call just to make the stub look used.
```

That behavior hides leftover setup and makes the test verify the mock instead of the SUT.

## 5. Java 17 SUT: Checkout with Multiple Early-Exit Branches

We use `CheckoutService` with small boundaries to clearly see when a Mockito response is genuinely needed.

**Business contract of the example:**

1. `orderId` and `sku` must not be null/blank; `quantity` and `unitPriceVnd` must be positive.
2. Compute `totalVnd` using `Math.multiplyExact`; overflow errors must stop before calling collaborators.
3. Check inventory with `StockGateway.hasStock(sku, quantity)`. If out of stock, reject **before payment/save/event publishing**.
4. If in stock, call `PaymentGateway.authorize(orderId, totalVnd)`; accept only an authorization with `approved = true` and a non-blank ID.
5. Create a `CheckoutReceipt` containing order ID, SKU, quantity, total amount, and authorization ID.
6. Call `OrderStore.save(receipt)` then `OrderEventPublisher.publish(receipt)`; return the receipt on normal completion.
7. If `save` throws synchronously, **do not publish**; if the publisher fails, the service propagates the error and the test does not infer payment or saved data was rolled back.

Data types are real records; dependencies are interfaces for test mocking. Each top-level type can be placed in its own Java file within the same package.

```java
record CheckoutCommand(
        String orderId,
        String sku,
        int quantity,
        long unitPriceVnd) {}

record PaymentAuthorization(
        String authorizationId,
        boolean approved) {}

record CheckoutReceipt(
        String orderId,
        String sku,
        int quantity,
        long totalVnd,
        String authorizationId) {}

interface StockGateway {
    boolean hasStock(String sku, int quantity);
}

interface PaymentGateway {
    PaymentAuthorization authorize(String orderId, long totalVnd);
}

interface OrderStore {
    void save(CheckoutReceipt receipt);
}

interface OrderEventPublisher {
    void publish(CheckoutReceipt receipt);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException() {
        super("Payment declined");
    }
}

final class CheckoutService {
    private final StockGateway stock;
    private final PaymentGateway payments;
    private final OrderStore store;
    private final OrderEventPublisher publisher;

    CheckoutService(
            StockGateway stock,
            PaymentGateway payments,
            OrderStore store,
            OrderEventPublisher publisher) {
        this.stock = stock;
        this.payments = payments;
        this.store = store;
        this.publisher = publisher;
    }

    CheckoutReceipt checkout(CheckoutCommand command) {
        validate(command);

        // Compute and check overflow before any I/O.
        long totalVnd = Math.multiplyExact(
                (long) command.quantity(), command.unitPriceVnd());

        if (!stock.hasStock(command.sku(), command.quantity())) {
            throw new OutOfStockException(command.sku());
        }

        PaymentAuthorization auth =
                payments.authorize(command.orderId(), totalVnd);

        if (auth == null
                || !auth.approved()
                || auth.authorizationId() == null
                || auth.authorizationId().isBlank()) {
            throw new PaymentDeclinedException();
        }

        CheckoutReceipt receipt = new CheckoutReceipt(
                command.orderId(),
                command.sku(),
                command.quantity(),
                totalVnd,
                auth.authorizationId());

        store.save(receipt);
        publisher.publish(receipt);
        return receipt;
    }

    private static void validate(CheckoutCommand command) {
        if (command == null
                || command.orderId() == null
                || command.orderId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0
                || command.unitPriceVnd() <= 0) {
            throw new IllegalArgumentException("Invalid checkout");
        }
    }
}
```

This example targets **synchronous unit tests**. `PaymentGateway`, `OrderStore`, and `OrderEventPublisher` are mocked boundaries; a mock `save`/`publish` call does not prove DB commits or that a broker/consumer actually received the message. Infrastructure contracts must be verified separately at the adapter/integration level.

### Flow Across Collaborators

```mermaid
flowchart TD
    A["checkout(command)"] --> B{"Valid data?"}
    B -->|"No"| V["IllegalArgumentException<br/>No mocks called"]
    B -->|"Yes"| C["Math.multiplyExact"]
    C --> D{"Overflow?"}
    D -->|"Yes"| O["ArithmeticException<br/>No mocks called"]
    D -->|"No"| S["stock.hasStock"]
    S -->|"false"| F["OutOfStockException<br/>No payment/store/publish"]
    S -->|"true"| P["payments.authorize"]
    P -->|"declined/error"| R["PaymentDeclinedException / gateway error<br/>No store/publish"]
    P -->|"approved"| ST["store.save"]
    ST -->|"error"| SE["Propagates error<br/>No publish"]
    ST -->|"success"| PUB["publisher.publish"]
    PUB --> E["Returns CheckoutReceipt"]
```

**This is the key to understanding strict stubbing:** a stub for `payments.authorize(...)` goes unused if execution stops at `validate`, `Math.multiplyExact`, or `stock.hasStock(...) == false`. A publisher stub is usually unnecessary because Mockito's `void` methods do nothing by default, unless you specifically want to simulate an error.

## 6. Counter-Example: Stubbing Everything in `@BeforeEach` "For Convenience"

A legacy test might start like this:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceWithBloatedSetupTest {
    @Mock StockGateway stock;
    @Mock PaymentGateway payments;
    @Mock OrderStore store;
    @Mock OrderEventPublisher publisher;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        sut = new CheckoutService(stock, payments, store, publisher);

        // Two happy-path stubs installed for EVERY test.
        when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
        when(payments.authorize("ORD-1", 300_000L))
                .thenReturn(new PaymentAuthorization(
                        "AUTH-1", true));
    }

    @Test
    void invalidInputFailsBeforeCallingCollaborators() {
        assertThrows(IllegalArgumentException.class,
                () -> sut.checkout(
                        new CheckoutCommand(
                                " ", "SKU-BAG", 2, 150_000L)));
    }
}
```

**What happens:**

- `@BeforeEach` declares two stubs.
- `checkout(...)` receives a blank `orderId` and throws `IllegalArgumentException` before calling stock/payment.
- The `assertThrows` assertion can **pass**.
- At strict stubbing validation at the end of the test run, two stubs went unused → Mockito may throw `UnnecessaryStubbingException`.

This is not a reason to force the SUT to call stock or payment **on the invalid-input branch**. In fact, doing so would **violate the validation contract**.

### The Fault Is Not `@BeforeEach` Itself

`@BeforeEach` remains well suited for constructing the SUT and configuring **non-stubbing fixture objects**, such as `Clock.fixed`, test-data builders, or injected mocks. The problem is using it to declare **responses that not every test needs**.

A helpful review question: "If I delete this `when(...)` line from `@BeforeEach`, which tests actually turn red due to missing data?" If only one or two tests use it, moving the stub into those tests is usually the better choice.

## 7. First Refactor: Keep `@BeforeEach` Free of Stubbing

A minimal fixture:

```java
@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock StockGateway stock;
    @Mock PaymentGateway payments;
    @Mock OrderStore store;
    @Mock OrderEventPublisher publisher;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        // Instantiate only the real SUT; no default stubbing for all branches.
        sut = new CheckoutService(stock, payments, store, publisher);
    }

    // Each @Test declares its own responses.
}
```

After fixing, each test reads like an independent story:

```java
// Success test:
when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
when(payments.authorize("ORD-1", 300_000L))
        .thenReturn(new PaymentAuthorization("AUTH-1", true));

// Out-of-stock test:
when(stock.hasStock("SKU-BAG", 2)).thenReturn(false);

// Invalid input test:
// Needs no collaborator stubs at all.
```

These are **three mutually exclusive Arrange setups in three different tests**, not three groups of stubbings to merge together. This separation brings three benefits:

1. **Readability:** looking at Arrange alone tells you which branch is under test.
2. **Diagnosability:** failures in validation tests do not depend on payment stubs.
3. **Maintainability:** adding or removing a collaborator does not force edits across all tests if it only affects one branch.

## 8. Complete Test Class: Clean Strict Stubbing per Scenario

Below is a JUnit 5 class with eight independent tests using `MockitoExtension` and Java 17. Every stub sits inside the test case that needs it. The SUT, records, and interfaces from section 5 must reside in the same package as the test class.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock StockGateway stock;
    @Mock PaymentGateway payments;
    @Mock OrderStore store;
    @Mock OrderEventPublisher publisher;

    @Captor ArgumentCaptor<CheckoutReceipt> savedReceiptCaptor;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        // No unused stubbing applied to every test.
        sut = new CheckoutService(stock, payments, store, publisher);
    }

    private static CheckoutCommand validCommand() {
        return new CheckoutCommand(
                "ORD-1", "SKU-BAG", 2, 150_000L);
    }

    private static CheckoutReceipt expectedReceipt() {
        return new CheckoutReceipt(
                "ORD-1", "SKU-BAG", 2, 300_000L, "AUTH-1");
    }

    @Test
    void validCheckoutUsesOnlyStubsItNeeds() {
        // Arrange: both responses are genuinely read by the SUT.
        when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
        when(payments.authorize("ORD-1", 300_000L))
                .thenReturn(new PaymentAuthorization(
                        "AUTH-1", true));

        // Act
        CheckoutReceipt receipt = sut.checkout(validCommand());

        // Assert result independently of the stubs used.
        assertEquals(expectedReceipt(), receipt);

        verify(store).save(savedReceiptCaptor.capture());
        assertEquals(
                expectedReceipt(), savedReceiptCaptor.getValue());
        verify(publisher).publish(expectedReceipt());
    }

    @Test
    void invalidInputNeedsNoStubbing() {
        CheckoutCommand invalid = new CheckoutCommand(
                " ", "SKU-BAG", 2, 150_000L);

        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout(invalid));

        assertEquals("Invalid checkout", error.getMessage());
        verifyNoInteractions(stock, payments, store, publisher);
    }

    @Test
    void outOfStockNeedsOnlyStockResponse() {
        when(stock.hasStock("SKU-BAG", 2)).thenReturn(false);

        OutOfStockException error = assertThrows(
                OutOfStockException.class,
                () -> sut.checkout(validCommand()));

        assertEquals("Out of stock: SKU-BAG", error.getMessage());
        verify(stock).hasStock("SKU-BAG", 2);
        verifyNoInteractions(payments, store, publisher);
    }

    @Test
    void paymentDeclinedDoesNotNeedStoreOrPublisherStub() {
        when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
        when(payments.authorize("ORD-1", 300_000L))
                .thenReturn(new PaymentAuthorization(
                        "DECLINED", false));

        PaymentDeclinedException error = assertThrows(
                PaymentDeclinedException.class,
                () -> sut.checkout(validCommand()));

        assertEquals("Payment declined", error.getMessage());
        verify(payments).authorize("ORD-1", 300_000L);
        verifyNoInteractions(store, publisher);
    }

    @Test
    void paymentFailurePropagatesWithoutSaving() {
        IllegalStateException failure =
                new IllegalStateException("Gateway unavailable");

        when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
        when(payments.authorize("ORD-1", 300_000L))
                .thenThrow(failure);

        IllegalStateException actual = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(validCommand()));

        assertSame(failure, actual);
        verifyNoInteractions(store, publisher);
    }

    @Test
    void storeFailureDoesNotNeedPublisherStubbing() {
        IllegalStateException failure =
                new IllegalStateException("Storage unavailable");

        when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
        when(payments.authorize("ORD-1", 300_000L))
                .thenReturn(new PaymentAuthorization(
                        "AUTH-1", true));

        // Only this test needs the void store to throw.
        doThrow(failure)
                .when(store).save(expectedReceipt());

        IllegalStateException actual = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(validCommand()));

        assertSame(failure, actual);
        verify(store).save(expectedReceipt());
        verifyNoInteractions(publisher);
    }

    @Test
    void publisherFailureDoesNotNeedExtraStubs() {
        IllegalStateException failure =
                new IllegalStateException("Publisher unavailable");

        when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
        when(payments.authorize("ORD-1", 300_000L))
                .thenReturn(new PaymentAuthorization(
                        "AUTH-1", true));
        doThrow(failure)
                .when(publisher).publish(expectedReceipt());

        IllegalStateException actual = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(validCommand()));

        assertSame(failure, actual);
        verify(store).save(expectedReceipt());
        verify(publisher).publish(expectedReceipt());
    }

    @Test
    void arithmeticOverflowStopsBeforeAnyCollaborator() {
        CheckoutCommand oversized = new CheckoutCommand(
                "ORD-OVERFLOW",
                "SKU-BIG",
                2,
                Long.MAX_VALUE);

        assertThrows(ArithmeticException.class,
                () -> sut.checkout(oversized));

        verifyNoInteractions(stock, payments, store, publisher);
    }
}
```

### Reading the Tests by How Much Stubbing Is Actually Needed

| Scenario | Stub stock | Stub payment | Stub store | Stub publisher |
| --- | --- | --- | --- | --- |
| Successful checkout | `true` | Valid authorization | No | No |
| Invalid input | No | No | No | No |
| Out of stock | `false` | No | No | No |
| Payment declined | `true` | Declined authorization | No | No |
| Gateway failure | `true` | `thenThrow(failure)` | No | No |
| Storage failure | `true` | Valid authorization | `doThrow(failure)` | No |
| Publisher failure | `true` | Valid authorization | No | `doThrow(failure)` |
| Overflow | No | No | No | No |

**Important note on Mockito defaults:** for an unstubbed `boolean` method, an ordinary mock returns `false`. The "out of stock" test could run without `when(stock...).thenReturn(false)`, yet doing so prevents Arrange from clearly expressing the fact that "the gateway reports out of stock". Keeping a **used stub** to express the scenario is valid; strict stubbing does not force you to minimize to the point of losing test meaning.

Similarly, there is no need for `doNothing().when(store).save(...)` in the success case: `void` methods on normal mocks already perform no real I/O. Adding `doNothing` does not make the test "safer" and can become unused configuration on branches that never call `save`.

## 9. How `UnnecessaryStubbingException` Differs from `WantedButNotInvoked`

Both errors can occur in a test suite, yet they check **different things**:

| Question | Strict Stubbing | Verification |
| --- | --- | --- |
| Focus | Was a declared response **used**? | Did an expected call **occur the right number of times / with the right arguments**? |
| Code site | `when(...).thenReturn(...)`, `doReturn(...)`, `doThrow(...)`. | `verify(mock).call(...)`, `times(n)`, `never()`. |
| Example errors | `UnnecessaryStubbingException`. | `WantedButNotInvoked`, `TooManyActualInvocations`, `TooFewActualInvocations`. |
| Situation | Payment stubbed, yet validation stops before payment. | Test requires publishing, yet SUT fails to publish. |
| Remedy | Remove/move unused stub or align setup with scenario. | Check contract, arguments, branch, and verification timing. |

A stub can be **used** while verification still fails:

```java
when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);

sut.checkout(validCommand());

// Example: test demands the wrong count even though the stock stub was used.
verify(stock, times(2)).hasStock("SKU-BAG", 2);
```

This is an excerpt: for the SUT to finish checkout successfully, payment also needs to be stubbed as in the complete test class. The point is to show that **using a stub** does not mean a `times(2)` expectation is right.

Conversely, a test might **omit verifying stock**, yet the stub is still used because the SUT called `hasStock(...)`. Do not add superfluous verifications just to avoid strictness warnings.

## 10. Not Every Missing Invocation Is `UnnecessaryStubbingException`

Three cases easily confused:

**A — Stub is never reached:**

```java
when(payments.authorize("ORD-1", 300_000L))
        .thenReturn(new PaymentAuthorization("AUTH-1", true));

assertThrows(IllegalArgumentException.class,
        () -> sut.checkout(
                new CheckoutCommand(" ", "SKU-BAG", 2, 150_000L)));
```

Payment is not called because input is invalid → this is the classic case of **unused stubbing**.

**B — Same method is called, but with different arguments:**

```java
when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);

// Yet the SUT calls stock.hasStock("SKU-OTHER", 2).
```

There can be an **argument mismatch** in strict mode; depending on the stubbing style and path, Mockito may detect `PotentialStubbingProblem` or report the original stub as unused. Inspect the **actual arguments** and root cause. Do not delete the stub to hide an SKU mapping bug if the SKU should have been preserved.

**C — Method was called, yet the test verifies with wrong arguments:**

```java
verify(stock).hasStock("SKU-OTHER", 2);
```

If the SUT only called `hasStock("SKU-BAG", 2)`, this is a **verification mismatch**. Do not fix it with `lenient()`, because the issue lies in the `verify` expectation or the data passed by the SUT.

### Quick Diagnostic Table

| Signal | Question to Ask | Usually Right Remedy |
| --- | --- | --- |
| `UnnecessaryStubbingException` | Who actually uses the pointed-out stub line? | Remove unused stub or move it into the test that needs it. |
| `PotentialStubbingProblem` | Do arguments passed by SUT match the declared stub? | Fix mapping/test data, or choose context-appropriate stubbing. |
| `WantedButNotInvoked` | Did the SUT reach the verified interaction? | Check branch, arguments, mock instance, or callbacks. |
| `TooManyActualInvocations` | Is there a retry, loop, or duplicate side effect? | Fix logic or match expected count to contract. |
| `UnfinishedStubbingException` | Did `when(...)` finish with `thenReturn/thenThrow`? | Complete the stubbing syntax. |
| `InvalidUseOfMatchersException` | Were matchers mixed with raw values? | Use `eq(...)` for arguments needing exact values. |
| `NotAMockException` | Are you stubbing/verifying a real object instead of a mock? | Check fixture and APIs. |

## 11. Right-Sized Refactor: Remove Unused Stubs While Keeping Business Assertions

When cleaning a legacy test, distinguish **removing unused configuration** from **removing meaningful checks**.

Counter-example:

```java
@Test
void outOfStock() {
    when(stock.hasStock("SKU-BAG", 2)).thenReturn(false);

    // Unnecessary line because payment is not called when out of stock:
    when(payments.authorize("ORD-1", 300_000L))
            .thenReturn(new PaymentAuthorization("AUTH-1", true));

    assertThrows(OutOfStockException.class,
            () -> sut.checkout(validCommand()));
}
```

Fix:

```java
@Test
void outOfStock() {
    when(stock.hasStock("SKU-BAG", 2)).thenReturn(false);

    assertThrows(OutOfStockException.class,
            () -> sut.checkout(validCommand()));

    verify(stock).hasStock("SKU-BAG", 2);
    verifyNoInteractions(payments, store, publisher);
}
```

**The benefit is not just a green test:** the updated test also makes clear that **no payment/save/publish may happen when out of stock**. Yet `verifyNoInteractions(...)` was added because that is the business contract, **not a requirement of strict stubbing**.

Keep assertions on outcomes, exceptions, and important side effects. Strictness does not demand deleting verifications or dropping negative-path tests.

## 12. Using `given...` Helpers Without Bringing Unused Stubs Along

A large test suite has many success tests needing the same gateway responses. You do not necessarily repeat a five-line block in every test; you can define **purposeful helpers**:

```java
private void givenStockAvailable(String sku, int quantity) {
    when(stock.hasStock(sku, quantity)).thenReturn(true);
}

private void givenPaymentApproved(
        String orderId,
        long totalVnd,
        String authorizationId) {
    when(payments.authorize(orderId, totalVnd))
            .thenReturn(new PaymentAuthorization(
                    authorizationId, true));
}
```

In a success test:

```java
givenStockAvailable("SKU-BAG", 2);
givenPaymentApproved("ORD-1", 300_000L, "AUTH-1");

CheckoutReceipt actual = sut.checkout(validCommand());

assertEquals(expectedReceipt(), actual);
```

In a validation test:

```java
// Call no given... helpers at all.
assertThrows(IllegalArgumentException.class,
        () -> sut.checkout(
                new CheckoutCommand(" ", "SKU-BAG", 2, 150_000L)));
```

**Principle:** a `given...` helper should describe **one specific response** that the test actively opts into. Avoid a `setUpEverythingForCheckout()` helper that always stubs stock, payment, store, and publisher and forces tests to clean up leftovers.

### Helpers Do Not Automatically Fix Excessive Coupling

If every test still has to call ten helpers before Act, check whether you are mocking **data objects** such as DTOs, records, getters, mappers, or collections. Those components should usually use **real data / test-data builders**, requiring no stubbing. Helpers only tidy syntax; they do not replace choosing the right test double.

## 13. Stubs in `@BeforeEach`: When Is It Still Acceptable?

There is no rule saying **every `when(...)` in `@BeforeEach` is wrong**. If **all** tests in a class genuinely pass through the same collaborator and the same response, a shared stub can be used on every test run.

For example, a class testing **only** successful variants when stock is always available might consider:

```java
@BeforeEach
void setUp() {
    sut = new CheckoutService(stock, payments, store, publisher);
    when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
}
```

Yet that promise must hold: once a validation or out-of-stock test is added to the same class, the shared stub becomes unused or wrong for the situation. Therefore, the **less surprising** pattern in most suites is instantiating the SUT in `@BeforeEach` and declaring stubs directly in the test.

### When Using `@Nested`

JUnit Jupiter's `@Nested` can group tests sharing a **business context**. However, do not create deeply nested structures merely to dodge strictness. An outer class's `@BeforeEach` still runs for nested tests, so a stub placed there can remain unused for another nested branch.

If choosing `@Nested`, place helpers/stubs at the **smallest scope** where every child test genuinely uses them. Double-check lifecycle ordering to avoid setup running in unintended contexts.

## 14. `lenient()`: An Intentional Exception, Not the First Fix

Mockito allows configuring **lenient stubbing at the individual stub level**:

```java
import static org.mockito.Mockito.lenient;

lenient()
        .when(featureFlags.enabled("EXPERIMENTAL"))
        .thenReturn(true);
```

This is an illustrative snippet with a `featureFlags` interface/variable from a different example. A lenient stub can bypass strictness checks for unused stubbing/argument mismatches. This is **rarely** useful when a fixture truly must declare **optional** behavior across multiple paths and separating setup is impractical.

Yet leniency can also hide:

- Code that stopped checking the feature flag even though the contract requires it.
- A branch that stopped executing due to a regression.
- An argument key that changed while the test kept running with a default answer.
- Old setup no longer needed after refactoring.

**Priority order of fixes:**

1. **Delete unused stubs** if no scenario needs them anymore.
2. **Move stubs to the tests that use them**.
3. **Split helpers/fixtures** by business context if reuse is needed.
4. **Use `lenient` locally only** when there is an explicitly documented reason and identified risk.

Do not apply `lenient` to all stubs merely because a legacy test suite has many warnings. That silences signals rather than cleaning up configuration clutter.

### Relaxing Strictness at the Test Class Level: Why Be Cautious?

Mockito JUnit Jupiter supports class-level strictness via `@MockitoSettings`:

```java
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

// Example of a less strict configuration:
@MockitoSettings(strictness = Strictness.LENIENT)
class LegacyCheckoutTest {
    // ...
}
```

This snippet **only illustrates the annotation**, not a recommendation for `CheckoutServiceTest` in section 8. It relaxes checks broadly for many stubs in the class, reducing the ability to spot leftover setup in future tests.

If a test truly must use a fixture reachable through multiple paths, **document the exact reason right next to the `lenient()` line** and consider removing it once the fixture is refactored. Adding a class-wide lenient annotation to fix a single unused stub line is disproportionate.

## 15. When Strict Stubbing Catches an Argument Mismatch

Suppose a test declares:

```java
when(stock.hasStock("SKU-BAG", 2))
        .thenReturn(true);
```

Yet the SUT actually calls:

```java
stock.hasStock("SKU-BAG", 3);
```

If the quantity is supposed to stay unchanged, this is a business bug **that needs to be caught**. Strict mode may emit `PotentialStubbingProblem` in the appropriate context, or the default response sends the SUT down another branch and flags the old stub as unused.

How to diagnose:

1. Check the actual `CheckoutCommand.quantity()` passed into the SUT.
2. Compare the method and arguments in the Mockito message.
3. Do not blindly switch to `anyInt()` if quantity is a business requirement.
4. If you want to allow a defined set of arguments, use a **conditional** matcher aligned with the contract and accompanying assertions.
5. If one test needs multiple calls to the same method with different arguments, stub each required case explicitly.

Example of a purposeful matcher:

```java
import static org.mockito.ArgumentMatchers.eq;

when(stock.hasStock(eq("SKU-BAG"), eq(2)))
        .thenReturn(true);
```

In an invocation containing a matcher, the remaining parameters should also use corresponding matchers. However, using concrete values `hasStock("SKU-BAG", 2)` when matchers are not needed is already **clear and exact**.

### Multiple Stubbings on the Same Method

A test might accidentally declare:

```java
when(stock.hasStock("SKU-BAG", 2)).thenReturn(false);
when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
```

This is a form of **overlapping declarations**: the first line is superseded by the second in the scenario, making it hard for readers to see which assumption is active. Depending on how Mockito records repeated stubbings, strictness symptoms can vary; do not use "whether `UnnecessaryStubbingException` is thrown" as the sole criterion for keeping both.

If you need two responses for **two consecutive invocations** due to a retry policy:

```java
when(stock.hasStock("SKU-BAG", 2))
        .thenReturn(false, true);
```

Do this only when **the SUT actually has a contract to retry** that method; `CheckoutService` in our example checks inventory only once, so do not fabricate a fake retry scenario.

With a spy, `when(spy.method())` can invoke the real method during Arrange. When avoiding side effects, `doReturn(value).when(spy).method()` is usually more appropriate. That is a **spy-invocation-during-stubbing** issue, distinct from unused stubbing.

## 16. A Test May Need a "Default-Returning" Stub to Keep Intent Clear

Mockito has default answers for basic types:

| Return Type | Typical Default Response on Unstubbed Mock |
| --- | --- |
| `boolean` | `false` |
| `int`/`long` | `0` |
| Ordinary objects | `null`, except certain types handled specially by Mockito |
| Collection/Optional/Stream in modern default config | May return empty objects depending on type and version; do not assume every library always returns `null` |
| `void` | Runs no real I/O implementation; returns normally unless configured otherwise |

**Do not rely on a default answer if it hides the data driving behavior**:

```java
@Test
void outOfStockNeedsOnlyStockResponse() {
    when(stock.hasStock("SKU-BAG", 2)).thenReturn(false);

    assertThrows(OutOfStockException.class,
            () -> sut.checkout(validCommand()));
}
```

This `false` stub **is used** and serves as clear documentation: when stock reports unavailable, the SUT must stop. It is not "unused" just because the `boolean` default also happens to be `false`.

Conversely, `doNothing().when(publisher).publish(...)` in most happy-path tests is unnecessary unless the test aims to simulate a special publisher behavior; use `verify(publisher).publish(expected)` after Act instead of declaring redundant void behavior.

### Do Not Mock Data Just to Give Strict Stubbing Something to Check

`CheckoutCommand`, `PaymentAuthorization`, and `CheckoutReceipt` are real records. Mocking records or getters increases useless stubbing and couples tests to object structure. Use constructors, factories, or test-data builders for data; mock **behavior-bearing collaborators**.

## 17. Strict Stubbing and "Just Enough" Interactions

A common misconception is "strict means you must verify every method on the mock". Not true. Mockito strict stubbing does not turn every unverified interaction into an error the way strict mocks do in some other libraries.

In the success test from section 8, these statements are already quite sufficient:

```java
assertEquals(expectedReceipt(), actual);
verify(store).save(expectedReceipt());
verify(publisher).publish(expectedReceipt());
```

You **can** add `verify(stock).hasStock("SKU-BAG", 2)` if policy mandates checking inventory and you need to guard that rule. Yet there is no need to add:

```java
verifyNoMoreInteractions(stock, payments, store, publisher);
```

just to "be strict". A valid refactor might add an auxiliary read without changing checkout correctness. If forbidding all extra interactions is **the contract**, use appropriate negative verification; otherwise, oververification makes tests fragile.

### High-Value Negative Interactions

- Invalid input → `verifyNoInteractions(stock, payments, store, publisher)`.
- Out of stock → `verifyNoInteractions(payments, store, publisher)`.
- Payment declined → `verifyNoInteractions(store, publisher)`.
- Store error → `verifyNoInteractions(publisher)`.

These are concrete business constraints protecting against unwanted I/O—not byproducts of strictness.

## 18. Limitations of `verifyNoMoreInteractions` Under `STRICT_STUBS`

Mockito has special support regarding **verifying already-stubbed invocations** in strict mode, particularly when tests call `verifyNoMoreInteractions(...)`. Exact handling depends on version/lifecycle, yet the idea is to avoid forcing tests to repeat verification for read-only data calls that already have stubbing.

From a maintenance perspective, two rules remain important:

1. **Do not use `verifyNoMoreInteractions` by default** on every mock. It can lock down non-contract calls and break tests during refactoring.
2. **Do not treat strict stubbing as a tool to catch every extra interaction.** It governs stubbings and certain invocation rules; it does not replace stating "must not charge twice" or "must not publish when payment fails".

If you must verify that no other calls occurred for a business reason, write a clearly explained test and check with appropriate verification APIs, rather than relying on strictness as a vague "automatic wall".

## 19. `@ParameterizedTest`: Each Invocation Needs Its Exact Stubbing

Parameterized tests can expose leftover setup. Each data set is a distinct scenario; not all of them traverse the same collaborators.

A success-only case can use `@CsvSource` without creating unused stubs:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutAmountParameterizedTest {
    @Mock StockGateway stock;
    @Mock PaymentGateway payments;
    @Mock OrderStore store;
    @Mock OrderEventPublisher publisher;

    @ParameterizedTest(name = "{0} x {1} = {3}")
    @CsvSource({
            "SKU-BAG, 2, 150000, 300000",
            "SKU-MUG, 3, 40000, 120000",
            "SKU-BOOK, 1, 99000, 99000"
    })
    void computesAmountsWithOnlyUsedStubs(
            String sku,
            int quantity,
            long unitPriceVnd,
            long expectedTotalVnd) {

        CheckoutCommand command = new CheckoutCommand(
                "ORD-PARAM", sku, quantity, unitPriceVnd);

        when(stock.hasStock(sku, quantity))
                .thenReturn(true);
        when(payments.authorize("ORD-PARAM", expectedTotalVnd))
                .thenReturn(new PaymentAuthorization(
                        "AUTH-PARAM", true));

        CheckoutService sut = new CheckoutService(
                stock, payments, store, publisher);

        CheckoutReceipt actual = sut.checkout(command);

        assertEquals(expectedTotalVnd, actual.totalVnd());
        assertEquals("AUTH-PARAM", actual.authorizationId());
    }
}
```

Here each invocation **passes through both stubs**, so strict stubbing does not treat them as unused. Invalid-input or out-of-stock tests need completely different assertions/stubbing; separate them into distinct `@Test` methods or parameterized groups instead of cramming everything into one source and turning on `lenient()`.

**Do not compute expected values from a production helper** when authoring the data table: the expected total in `@CsvSource` is a number established from the business example, not self-computed by an SUT method.

## 20. Strict Stubbing with `@BeforeEach`, `@TestInstance`, and Parallel Tests

JUnit Jupiter typically creates a new test instance per test method; `MockitoExtension` manages mocks along that lifecycle. A few notes when refactoring fixtures:

- **`@BeforeEach` runs for every test invocation**, including validation/out-of-stock cases; that is why happy-path stubs in setup easily become unused.
- **`@TestInstance(PER_CLASS)`** changes the test instance lifecycle, yet is not a fix for unused stubbing. It can also place mutable state in a shared scope.
- **Parameterized test invocations** have their own fixtures/lifecycle; verify stubbing per data set.
- **Static/shared mutable mocks** across tests make interaction history and setup unreliable, especially in parallel runs; prefer fresh mocks per test.
- **Never `reset(mock)` while async callbacks are still running** to mask verification or "clean" stubbing; reset wipes both configuration and history.
- **`clearInvocations(mock)`** preserves stubbing while clearing invocation history; it also does not replace deleting stubs that are no longer needed.

If a test passes only in isolation and fails across the full suite, do not change strictness right away. Check for shared fixtures, duplicate listener registrations, unfinished workers, or real dependencies leaking state.

## 21. Asynchronous Tests: A Used Stub Differs from an Executed Callback

For APIs returning `CompletableFuture`, distinguish two moments in time:

1. The SUT calls a mock method returning a future, e.g. `gateway.fetch()` → **the stub has been used**.
2. The future completes, the SUT's callback runs, and calls another mock → **side effects may occur later**.

Separate example of an asynchronous gateway:

```java
import java.util.concurrent.CompletableFuture;

interface AsyncStockGateway {
    CompletableFuture<Boolean> hasStock(String sku);
}

// Inside a test that already created the mock gateway and SUT:
CompletableFuture<Boolean> pending = new CompletableFuture<>();
when(asyncStock.hasStock("SKU-BAG")).thenReturn(pending);

// Once the SUT calls asyncStock.hasStock(...), the stub is used.
// Even if pending has not completed yet, it does not mean the stub is unused.
```

If a test calls `verify(publisher)` too early, Mockito may report missing interactions even though the `asyncStock` stub was used. That is **wrong verification timing**, not `UnnecessaryStubbingException`.

Conversely, if invalid input stops the SUT from calling `asyncStock.hasStock(...)`, the stub may genuinely be unused. Always **trace the SUT path**, rather than blaming the word "async" for every warning.

Avoid arbitrary `Thread.sleep(...)`. In unit tests, use `new CompletableFuture<>()` and `complete(...)`/`completeExceptionally(...)` to control timing explicitly; if callbacks use an executor, await the resulting stage or control the executor. Verify only after reaching the contract's completion point.

## 22. `MockitoSession` When Not Using `MockitoExtension`

In JUnit 5, the simplest approach is `@ExtendWith(MockitoExtension.class)`. However, in a test harness without the extension or while migrating legacy code, Mockito can manage strict stubbing via `MockitoSession`.

Example of an alternative lifecycle skeleton:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.mockito.Mock;
import org.mockito.Mockito;
import org.mockito.MockitoSession;
import org.mockito.quality.Strictness;

class SessionManagedTest {
    @Mock StockGateway stock;

    private MockitoSession session;

    @BeforeEach
    void before() {
        session = Mockito.mockitoSession()
                .initMocks(this)
                .strictness(Strictness.STRICT_STUBS)
                .startMocking();
    }

    @AfterEach
    void after() {
        session.finishMocking();
    }

    // @Test methods can invoke the SUT with this stock mock.
}
```

This is a **Mockito management skeleton**, not a complete test class with Act/assertions. `finishMocking()` is where session lifecycle checks run. Do not combine `MockitoSession` and `MockitoExtension` arbitrarily, as they can initialize/close the same mocks along overlapping lifecycles.

**Do not remove `finishMocking()`** merely to make unused stubbing warnings disappear. If you want quality controls intact, finish the mock session properly and fix the unused stubs.

## 23. Mockito Strict Stubbing Differs from EasyMock Strict Mocks

Test double libraries use "strict" concepts that are not synonymous:

| Toolset | Typical Strictness Idea | Equivalent to Mockito `STRICT_STUBS`? |
| --- | --- | --- |
| **Mockito `STRICT_STUBS`** | Finds unused stubs, can check mismatches contextually. | The main topic of this lesson. |
| **EasyMock strict mock** | Enforces invocation order according to recorded expectations on mock/control. | **No.** Checking ordering is a different goal. |
| **jMock Expectations + Sequence** | Describes required expectations and interaction sequences. | **No.** Sets contracts before Act and verifies context. |
| **JUnit assertions** | Checks outcomes/exceptions. | Complementary; does not replace strictness. |

A Mockito test with `STRICT_STUBS` yet missing `verify(publisher)` can miss the SUT failing to emit a receipt if the test does not assert that side effect. An EasyMock/jMock test with wrong expectations can also over-constrain implementation even while detecting extra calls.

**Test quality does not come from the label "strict"**, but from accurately describing the contract, placing test doubles at the right boundaries, and declaring no redundant behavior.

## 24. Handling a Legacy Test Suite Full of Warnings

Suppose a module has hundreds of tests, and `@BeforeEach` pre-populates many stubbings:

```java
@BeforeEach
void setUp() {
    // Shared configuration for all scenarios.
    when(config.enabled()).thenReturn(true);
    when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
    when(payments.authorize("ORD-1", 300_000L))
            .thenReturn(new PaymentAuthorization(
                    "AUTH-1", true));
}
```

If two-thirds of the tests never reach payment, a safe refactoring approach is:

1. **Classify tests by path:** validation, success, out-of-stock, payment-failed, store-failed, publisher-failed.
2. **Move each stub** out of shared setup into the tests that actually use it.
3. **Keep outcome assertions and key interaction checks intact** during the initial step so contracts do not shift alongside setup.
4. **Run each test group under the strict lifecycle** and inspect the locations of stubs still unused.
5. **Reassess helpers**: if 10 tests share the same pattern, create `givenStockAvailable(...)`/`givenPaymentApproved(...)` and call them explicitly.
6. **Delete dead stubs** that no test case uses anymore.
7. **Inspect data**: are DTOs or call chains being mocked just to walk the SUT through getters?
8. **Split SUT/adapters only** if the mock graph is overly complex due to production design—do not refactor broadly when a small fix suffices.
9. **Avoid loosening matchers/`times` simultaneously**: preserve regression-catching strength.
10. **Document in the PR**: "moved two stubs from `@BeforeEach` to three success tests, removed unused stubbing from validation".

This lesson does not require running Gradle or modifying a project: the process is a practical guide for learners to apply in their own codebases.

### A Good Diff to Read

**Before:**

```java
@BeforeEach
void setUp() {
    sut = new CheckoutService(stock, payments, store, publisher);
    when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
    when(payments.authorize("ORD-1", 300_000L))
            .thenReturn(new PaymentAuthorization("AUTH-1", true));
}
```

**After:**

```java
@BeforeEach
void setUp() {
    sut = new CheckoutService(stock, payments, store, publisher);
}

@Test
void successfulCheckout() {
    when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
    when(payments.authorize("ORD-1", 300_000L))
            .thenReturn(new PaymentAuthorization("AUTH-1", true));

    // Business Act + assert.
}
```

**Do not:** drop validation/out-of-stock tests just to make the suite warning-free. The goal is **clearer tests that still verify full behavior**, not fewer tests.

## 25. Wrong Reflexes When Hitting `UnnecessaryStubbingException`

| Reflex | Why It Is Harmful | Better Approach |
| --- | --- | --- |
| "Switch the whole class to `LENIENT`." | Loses detection of future unused setup/argument mismatches. | Delete or move the reported stub. |
| "Add `verify(mock).method(...)`." | Does not generate an invocation if the SUT never called it. | Check whether the test even needs that method. |
| "Call the mock directly at the end to use the stub." | Test checks the mock, not the SUT. | Remove the stub or move it to the branch that needs it. |
| "Change `when(stock(...))` to `any()` matchers." | Can hide bugs passing wrong SKU/quantity. | Keep exact conditions; fix data or code. |
| "Mock data and getters too." | Increases stubbing and structural coupling. | Use records/value objects/test-data builders. |
| "Stub `doNothing` on voids to be safe." | Usually redundant; default void mocks run no real I/O. | Use `doThrow` only when testing errors, `verify` when interaction matters. |
| "Reset mocks so Mockito forgets." | Clears stubbing/history, hides symptoms; makes tests hard to understand. | Fresh mocks per test, proper lifecycle. |
| "Remove `assertThrows` so the branch reaches the stub." | Destroys validation/exception tests that need protection. | Keep negative tests and remove unused stubbing. |
| "Enable WARN and ignore the logs." | Warnings linger with no one fixing them. | Clean up incrementally by group, aiming back toward strict. |
| "Every unused stub is a production bug." | Test setup can also over-declare responses. | Check against the contract before changing the SUT. |

## 26. Distinguishing Stub Cleanup from Verification Cleanup

A lesson about **removing unused behavior declarations** does not mean removing all `verify(...)` calls.

Example:

```java
// Stubbing so the SUT traverses the success branch:
when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
when(payments.authorize("ORD-1", 300_000L))
        .thenReturn(new PaymentAuthorization("AUTH-1", true));

CheckoutReceipt actual = sut.checkout(validCommand());

assertEquals(expectedReceipt(), actual);
verify(store).save(expectedReceipt());
verify(publisher).publish(expectedReceipt());
```

This is a balanced combination:

- Two stubs provide responses that **are genuinely used**.
- One assertion protects **the business outcome**.
- Two verifications protect **saving and publishing the receipt**.

There is no need for `verify(stock)` and `verify(payments)` merely to prove stubs were used, though you can add them if those interactions themselves are part of the contract under test. There is no need for `verifyNoMoreInteractions` if a valid refactor might add an auxiliary call.

If a test only checks `verify(store).save(any())`, it could miss saving the wrong `totalVnd`. For small records, `verify(store).save(expectedReceipt())` checks value equality completely; for large objects, `ArgumentCaptor` helps assert key fields.

## 27. Practice Exercises and Answers

### Exercise 1. Find the Unused Stubs in Validation

```java
when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
when(payments.authorize("ORD-1", 300_000L))
        .thenReturn(new PaymentAuthorization("AUTH-1", true));

assertThrows(IllegalArgumentException.class,
        () -> sut.checkout(
                new CheckoutCommand(" ", "SKU-BAG", 2, 150_000L)));
```

**Question:** Are the two `when(...)` lines used? What should be changed?

**Answer:** No. The SUT stops at `validate` before stock/payment. Remove both stubs, keep `assertThrows`, and consider adding `verifyNoInteractions(stock, payments, store, publisher)` to guard against I/O on the invalid-input branch.

### Exercise 2. Payment Stub in Out-of-Stock Branch

```java
when(stock.hasStock("SKU-BAG", 2)).thenReturn(false);
when(payments.authorize("ORD-1", 300_000L))
        .thenReturn(new PaymentAuthorization("AUTH-1", true));

assertThrows(OutOfStockException.class,
        () -> sut.checkout(validCommand()));
```

**Answer:** The stock stub is used to trigger the out-of-stock branch. The payment stub **is not used** because checkout throws before calling payment. Remove the payment stubbing; keep checking that store/publisher/payment are not called if that is part of the contract.

### Exercise 3. Why Can't `verify` Fix It?

**Question:** When payment has not been called, does adding `verify(payments).authorize(...)` mark the stub as used?

**Answer:** No. `verify` only checks whether an invocation occurred; it does not invoke the SUT's collaborator and does not consume declared responses. The new verification would also report `WantedButNotInvoked`.

### Exercise 4. Is a `false` Stub Really "Unnecessary"?

**Question:** `when(stock.hasStock("SKU-BAG", 2)).thenReturn(false)` is called by the SUT in the out-of-stock test. Mockito also returns `false` by default. Must this stub be removed?

**Answer:** No. The stub was **used** and expresses the business fact explicitly. Strict stubbing targets unused setup; returning a value matching the default does not make it unused.

### Exercise 5. Payment Stub Is Used, Yet Total Check Fails

**Question:** Does strict stubbing automatically catch if the SUT computes a receipt total differing from the contract even though the payment stub was used?

**Answer:** Not reliably. You must assert `CheckoutReceipt.totalVnd`, verify saving/publishing with exact data, and keep appropriate matchers. Strictness does not replace assertions.

### Exercise 6. Two Tests with Different Paths Sharing `@BeforeEach`

**Question:** The happy-path test needs stock and payment; the validation test needs neither. Where should the stubs live?

**Answer:** Inside the happy-path test or `givenStockAvailable`/`givenPaymentApproved` helpers called only from the happy path. `@BeforeEach` stays dedicated to creating the shared SUT/fixture without unused behavior.

### Exercise 7. What Are the Consequences of Class-Wide `LENIENT`?

**Answer:** `@MockitoSettings(strictness = Strictness.LENIENT)` can suppress useful signals about unused stubbing and mismatches across a broad scope, letting leftover setup continue to accumulate. Prefer cleaning individual stubs; use local lenient only when truly needed.

### Exercise 8. Does `PotentialStubbingProblem` Mean the Same as `UnnecessaryStubbingException`?

**Answer:** No. `PotentialStubbingProblem` usually involves an invocation whose arguments differ from a stubbing in a strict context; `UnnecessaryStubbingException` involves a stub never used. The two situations can be related, so read the stack trace and actual data.

### Exercise 9. Spy and `when(...)`

**Question:** Why can `when(spy.someMethod())` cause unexpected behavior in Arrange?

**Answer:** A spy can execute the real method when called inside `when(...)`. Use `doReturn(...).when(spy).someMethod()` when you need to avoid the real method, or better yet, mock the appropriate collaborator instead of spying on an SUT with I/O.

### Exercise 10. Void Publisher Test

**Question:** In a success test, do you need `doNothing().when(publisher).publish(receipt)`?

**Answer:** Normally no. Mockito mock `void` methods perform no real I/O under default behavior; use `verify(publisher).publish(expected)` to verify the interaction. `doThrow` is only needed when simulating a publisher failure.

### Exercise 11. Parameterized Test Mixing Validation and Success Branches

**Question:** Why can a shared stubbing block cause some invocations to fail with `UnnecessaryStubbingException`?

**Answer:** Each data set follows a different execution path. Validation invocations never call collaborators, making shared stock/payment stubs unused. Split the case groups or create stubbing after identifying the scenario, avoiding suite-wide `lenient`.

### Exercise 12. Has the Async Callback Finished Yet?

**Question:** An async gateway is stubbed to return a pending future; the SUT calls the gateway, though completion has not occurred yet. Has the gateway stub been used?

**Answer:** Yes, if the SUT actually called the matching mock method. An unexecuted callback can leave publisher verification missing, yet it does not make the gateway stubbing unused. You need to drive completion or await the stage properly.

### Exercise 13. Does Removing Stubs Lose Business Rules?

**Question:** After removing an unused payment stub from the out-of-stock test, which assertions must be kept?

**Answer:** Keep `assertThrows(OutOfStockException.class, ...)` and verify payment/store/publisher are not called when required by the contract. Removing **unused setup** does not mean removing **valid assertions**.

### Exercise 14. When Can Strict Stubbing Signal a Real SUT Bug?

**Answer:** If a test expects the SUT to call a collaborator to enforce a business rule, yet the call was skipped due to a regression, the stub for that collaborator can become unused. Still, verify the expectation: old test setup may simply be outdated. Never conclude production is buggy from the exception name alone.

### Exercise 15. Priority Order for Cleaning Legacy Fixtures

**Answer:** Locate reported stubs, trace each test's path, preserve SUT/behavior assertions, move stubs into tests that use them, delete dead stubs, re-verify under strict lifecycle, and only consider documented `lenient` for unavoidable stubs.

### Exercise 16. Do You Have to Call `verify` for a Stub That Was Already Used?

**Answer:** Not for strictness. A stub is marked used whenever a matching invocation occurs, independent of whether the test writes `verify`. Use verification when **the interaction itself** is a contract needing protection.

### Exercise 17. Should You Always Append `verifyNoMoreInteractions` at the End?

**Answer:** No. It can make tests fragile when legitimate auxiliary calls exist. Use it only when **forbidding any unverified interactions** is a necessary rule; strict stubbing does not require this check.

### Exercise 18. How Do Mocks and Fakes Differ in the Context of Strict Stubbing?

**Answer:** Mockito mocks can hold stubs and undergo strictness checks under proper lifecycle management; fakes are simple implementations running real in-memory logic/state without `when(...).thenReturn(...)`, so they have no Mockito unused-stubbing issues. Choose a fake when simple stateful collaboration is more clearly expressed with real data.

## 28. Review Checklist Before Accepting a Refactor

1. **Cleaned only what needed cleaning:** were unused stubs removed or moved to the right tests?
2. **Does the SUT still run for real?** Never mock the exact logic under test.
3. **Does `@BeforeEach` still hold unused stubbing?** Check shared fixtures against validation/failure tests.
4. **Does each test have a self-explanatory Arrange?** Readers can clearly see which scenario uses stock/payment.
5. **Are remaining stubs genuinely used?** Verify matching methods/arguments without "consuming" stubs via dummy calls.
6. **No masking issues with broad `lenient`?** If local lenient exists, are its reason and scope documented?
7. **No unwarranted matcher relaxation?** Business-significant arguments must be checked accurately.
8. **Are output assertions intact?** Totals, exceptions, and records remain verified.
9. **Are important side effects still checked?** No save/publish on rejected branches; exact data saved/published on success.
10. **Did you reduce mocking DTOs/getters?** Use value objects/test-data builders where appropriate.
11. **Are helpers context-specific?** Avoid a `givenEverything()` hiding multiple stubs.
12. **No confusing strictness with verification?** Never add `verify` just to "use" a stub.
13. **Any duplicate/overlapping stubs?** Consolidate expected responses into one clear declaration.
14. **Is the JUnit lifecycle right?** Avoid overlapping sessions/extensions or sharing static mocks across tests.
15. **Do async tests have a clear completion point?** Never verify side effects prematurely.
16. **No confusing mocks with real infrastructure?** `verify(save/publish)` does not prove commit/delivery.
17. **No overclaiming unexecuted checks?** Distinguish structural readback from running actual tests/QA.
18. **Do refactored tests still protect the same business contract?** Refactoring may delete unused setup, never regression-catching value.

## Takeaway

**Strict stubbing helps clean up unnecessary behavior declarations, not force tests to verify every method.** When Mockito reports `UnnecessaryStubbingException`, inspect the `when(...)`/`doReturn(...)`/`doThrow(...)` site, check whether the SUT reaches that stub, and **delete dead stubs or move them to the right test**. Keep `@BeforeEach` focused on constructing fixtures, use `given...` helpers only when called intentionally, prefer real data for DTOs, and mock collaborators only at boundaries. Do not silence errors with class-wide `lenient()`, overly broad matchers, direct mock calls, or history resets; those mask symptoms without raising test quality. Continue asserting outcomes, exceptions, and business side effects, especially on validation, out-of-stock, payment-declined, and storage/publishing-failure branches. The goal is a Java/Mockito unit test suite with **minimal redundant setup, high readability, reliability, and resilience under refactoring**.

# Structuring Arrange–Act–Assert or Given–When–Then

In the **First Test** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module, we begin writing Java unit tests using **test doubles** and **Mockito** to isolate dependencies. Before exploring many APIs such as stubbing, argument matchers, `verify`, or `ArgumentCaptor`, we need a way to **organize a test** so readers immediately recognize: what context was prepared, what action was performed, and what outcome proves the behavior is correct.

Two common structures are:

- **Arrange–Act–Assert (AAA)**: prepare data and dependencies → execute the action → verify the outcome.
- **Given–When–Then (GWT)**: given an initial context → when an action occurs → then the system must exhibit the expected behavior.

They describe the **same test flow** with slightly different emphasis: AAA is convenient for developers reading test code; GWT is convenient when expressing behavioral requirements with product owners, QA, or domain experts. You can use either one; consistency and clarity matter more than the label.

## 1. What Do the Three Parts of a Test Say?

| AAA | GWT | Question to Answer | Typically Includes |
| --- | --- | --- | --- |
| **Arrange** | **Given** | Before the action, what state is the system in? | Input data, creating the **real SUT**, creating mocks/fakes, configuring `when(...).thenReturn(...)`. |
| **Act** | **When** | What specific action is being tested? | A single method call on the SUT, or one request sent into the system. |
| **Assert** | **Then** | What observation proves the behavior is right? | Return value, exception, state, side effects, and meaningful interactions verified with `verify(...)`. |

The **SUT (System Under Test)** is the real object or behavior being tested. **Collaborators** are the objects the SUT uses, such as a repository, inventory gateway, or payment gateway. A collaborator can be used as a real instance or replaced by a **test double**. With Mockito, we can configure collaborator responses in the Arrange phase and verify interactions in the Assert phase.

Visualizing the execution flow:

```mermaid
flowchart LR
    A["Arrange / Given<br/>Set up SUT, data, stubbing"] --> B["Act / When<br/>Invoke real SUT behavior"]
    B --> C["Assert / Then<br/>Verify outcomes and side effects"]
```

Example of a requirement in business language:

> **Given** the product has exactly two units in stock and the payment gateway returns transaction ID `TX-101`.  
> **When** the customer checks out two units at a unit price of 150,000 VND.  
> **Then** the system returns transaction ID `TX-101`, requests a charge of 300,000 VND, and publishes the matching receipt.

Translating into AAA: create mocks for inventory and payment and stub them (**Arrange**); call `CheckoutService.checkout(...)` (**Act**); verify the transaction ID, charged amount, and receipt (**Assert**).

## 2. Running Example: System Under Test and Collaborators

Suppose `CheckoutService` is responsible for validating quantity, checking inventory, requesting payment, and publishing a receipt. Three interfaces connect to external boundaries, so they can be replaced with Mockito in unit tests.

```mermaid
flowchart TB
    T["JUnit 5 test"] --> S["CheckoutService<br/>SUT running real logic"]
    S --> I["InventoryGateway<br/>stub stock response"]
    S --> P["PaymentGateway<br/>stub transaction ID,<br/>verify amount"]
    S --> R["ReceiptPublisher<br/>verify receipt"]
```

Here is minimal Java 17 code for the example; the types can live in separate files within the same package:

```java
interface InventoryGateway {
    boolean hasStock(String sku, int quantity);
}

interface PaymentGateway {
    String charge(String orderId, long amountVnd);
}

interface ReceiptPublisher {
    void publish(Receipt receipt);
}

record Receipt(String orderId, String transactionId, long amountVnd) {}

final class CheckoutService {
    private final InventoryGateway inventory;
    private final PaymentGateway payment;
    private final ReceiptPublisher publisher;

    CheckoutService(
            InventoryGateway inventory,
            PaymentGateway payment,
            ReceiptPublisher publisher) {
        this.inventory = inventory;
        this.payment = payment;
        this.publisher = publisher;
    }

    String checkout(
            String orderId, String sku, int quantity, long unitPriceVnd) {
        if (quantity <= 0 || unitPriceVnd <= 0) {
            throw new IllegalArgumentException("Invalid quantity or price");
        }

        if (!inventory.hasStock(sku, quantity)) {
            throw new IllegalStateException("Out of stock");
        }

        long amountVnd = Math.multiplyExact((long) quantity, unitPriceVnd);
        String transactionId = payment.charge(orderId, amountVnd);
        publisher.publish(new Receipt(orderId, transactionId, amountVnd));
        return transactionId;
    }
}
```

Assumptions in this example: `unitPriceVnd` has already been validated at the caller layer, and receipt publishing is synchronous. Real production code would also need to handle payment gateway failures, transactions, idempotency, a trusted pricing source, and reliable event delivery. Those details are outside the scope of this **test organization** lesson.

## 3. The First Unit Test Following Arrange–Act–Assert

Assume the project already includes JUnit Jupiter, `mockito-core`, and `mockito-junit-jupiter`. Create `CheckoutServiceTest.java` in the same package as the types above:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock InventoryGateway inventory;
    @Mock PaymentGateway payment;
    @Mock ReceiptPublisher publisher;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        // Each test receives a real SUT and fresh mocks.
        sut = new CheckoutService(inventory, payment, publisher);
    }

    @Test
    void chargesCorrectAmountAndPublishesReceiptWhenStockExists() {
        // Arrange: specify data and collaborator responses.
        when(inventory.hasStock("BOOK-01", 2)).thenReturn(true);
        when(payment.charge("ORD-07", 300_000L)).thenReturn("TX-101");

        // Act: a single call to the behavior under test.
        String transactionId =
                sut.checkout("ORD-07", "BOOK-01", 2, 150_000L);

        // Assert: observable checks required by the contract.
        assertEquals("TX-101", transactionId);
        verify(payment).charge("ORD-07", 300_000L);
        verify(publisher).publish(
                new Receipt("ORD-07", "TX-101", 300_000L));
    }
}
```

Reading this test through its three phases:

1. **Arrange**: `@Mock` creates substitute objects for collaborators. `when(inventory.hasStock(...)).thenReturn(true)` simulates sufficient stock; `when(payment.charge(...)).thenReturn("TX-101")` defines the payment response. `@BeforeEach` creates the real SUT for each test without repeating the constructor call.
2. **Act**: calls `sut.checkout(...)` once. This is the action the test name declares it is testing; **do not mock the SUT's `checkout` method**.
3. **Assert**: `assertEquals` checks the return value. `verify(payment)...` verifies the exact amount requested to charge, and `verify(publisher)...` verifies the published receipt. Because `Receipt` is a `record`, Mockito uses value-based `equals` across its components.

**Why does stubbing belong in Arrange while verify belongs in Assert?** Stubbing defines how the environment responds **so the SUT's behavior can run**. Verify asks **after the SUT runs** whether a meaningful interaction occurred. Mixing the two goals makes tests hard to read, especially when there are multiple dependencies.

**Why don't we need `verify(inventory).hasStock("BOOK-01", 2)`?** In this example, the business rule to protect is charging the right amount and publishing the right receipt. Checking every internal call as well is redundant unless there is an explicit constraint on how many times inventory is queried.

## 4. Writing the Equivalent in Given–When–Then

GWT puts the **behavior story** up front. It can be expressed with `// Given`, `// When`, `// Then` comments without adding any library. Mockito also provides a BDD-style API via `BDDMockito.given(...)` and `BDDMockito.then(...)`.

The method below can be added directly to the `CheckoutServiceTest` class from the previous example; it reuses the three `@Mock` fields and `sut`. To use the new APIs, add these imports:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;
```

Then write the test:

```java
@Test
void givenOutOfStock_whenCheckingOut_thenDoesNotChargeOrPublish() {
    // Given: stock is insufficient.
    given(inventory.hasStock("BOOK-01", 2)).willReturn(false);

    // When + Then: assert that the call throws an exception.
    assertThrows(
            IllegalStateException.class,
            () -> sut.checkout("ORD-07", "BOOK-01", 2, 150_000L));

    // Then: the two risky side effects must not occur.
    then(payment).shouldHaveNoInteractions();
    then(publisher).shouldHaveNoInteractions();
}
```

This still has the same three parts as AAA:

- **Given** corresponds to Arrange: we set the initial condition to "out of stock."
- **When** corresponds to Act: we perform `checkout`. Because an exception is expected, **JUnit executes the lambda only when `assertThrows` runs**, so the Act invocation and the Then assertion appear in the same expression.
- **Then** corresponds to Assert: we check the exception type and verify that neither the payment gateway nor the receipt publisher was called.

`BDDMockito.given(mock.method(...)).willReturn(value)` is equivalent to `Mockito.when(mock.method(...)).thenReturn(value)` in standard scenarios; `then(mock).should()` is equivalent to `verify(mock)`. Switching APIs does not automatically make a test BDD; the core point remains expressing **conditions, action, and expected behavior**.

### When You Want to Separate When and Then for an Exception Case

You can create a deferred action using JUnit's `Executable`:

```java
import org.junit.jupiter.api.function.Executable;

// Given
given(inventory.hasStock("BOOK-01", 2)).willReturn(false);

// When: describe the action without executing it yet.
Executable checkout = () ->
        sut.checkout("ORD-07", "BOOK-01", 2, 150_000L);

// Then: assertThrows executes the action above.
assertThrows(IllegalStateException.class, checkout);
then(payment).shouldHaveNoInteractions();
then(publisher).shouldHaveNoInteractions();
```

This snippet is an **alternative way to write the body of the out-of-stock test**, not a standalone test to run outside a class. It shows the three labels clearly, at the cost of extra lines. Choose whichever lets the reader understand fastest without forcing every case into three rigid syntactic blocks.

## 5. Matching the Assert Phase to the Type of Outcome

In Java unit tests, not every outcome is a return value. `Then` / `Assert` can check several kinds of observations:

| What You Want to Prove | Appropriate Check | Example |
| --- | --- | --- |
| Return value is correct | `assertEquals`, `assertTrue`, `assertFalse` | Transaction ID is `TX-101`. |
| Exception on the right branch | `assertThrows` and, if needed, check message/type | Out of stock causes checkout to fail. |
| Object state changed properly | Read public state and assert | Account balance after transfer. |
| Important side effect occurred | `verify(...)` or `then(mock).should(...)` | Charged exactly 300,000 VND. |
| Risky side effect did not occur | `verifyNoInteractions(...)`, `never()` | Out of stock does not charge payment. |
| SUT builds new data and sends it out | `ArgumentCaptor` or conditional matcher | Receipt contains the right order ID, transaction ID, and amount. |

For simple results, prefer asserting on returned data. For side-effecting boundaries such as payment, email, or event publishing, verifying an important call is useful. Avoid turning `Assert` into an audit of every internal execution step.

### When Do You Need ArgumentCaptor?

In the happy-path test, `Receipt` is already a `record` with value equality, so `verify(publisher).publish(new Receipt(...))` is very concise. If the SUT sends a complex object where only a few fields matter, `ArgumentCaptor` can make the expectation clearer. For example, **replace** the publisher verify line in the happy-path test with:

```java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<Receipt> receiptCaptor =
        ArgumentCaptor.forClass(Receipt.class);

verify(publisher).publish(receiptCaptor.capture());
Receipt sent = receiptCaptor.getValue();
assertEquals("ORD-07", sent.orderId());
assertEquals("TX-101", sent.transactionId());
assertEquals(300_000L, sent.amountVnd());
```

This snippet is meant to go **inside the body of the test method**, with `publisher` already created as before and `ArgumentCaptor` imported at the top of the file. A captor is used to **inspect data sent out by the SUT**, and should not be used merely to echo input parameters that are already known.

## 6. One Behavior per Test: How to Add Other Cases?

After the "happy path" case, we need error cases. Each case still has a clear Arrange–Act–Assert structure.

### Invalid Input Case

Add imports for `verifyNoInteractions` and `assertThrows` to the test class:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

@Test
void rejectsInvalidQuantityBeforeContactingGateways() {
    // Arrange: no stub needed because validation rejects immediately.

    // Act + Assert: assertThrows triggers the call under test.
    assertThrows(
            IllegalArgumentException.class,
            () -> sut.checkout("ORD-07", "BOOK-01", 0, 150_000L));

    // Assert: no I/O when input is rejected.
    verifyNoInteractions(inventory, payment, publisher);
}
```

Here there is no need to create stubs "just to fill out the Arrange section." Having no stubbing is completely valid when the goal is to prove that the SUT rejects input before touching dependencies.

### Payment Gateway Failure Case

With the production code in the example, when `charge(...)` throws an exception, `publish(...)` is not called. Add:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@Test
void doesNotPublishReceiptWhenPaymentFails() {
    // Arrange
    when(inventory.hasStock("BOOK-01", 2)).thenReturn(true);
    when(payment.charge("ORD-07", 300_000L))
            .thenThrow(new IllegalStateException("Payment unavailable"));

    // Act + Assert: the error propagates to the caller.
    assertThrows(
            IllegalStateException.class,
            () -> sut.checkout("ORD-07", "BOOK-01", 2, 150_000L));

    // Assert: do not publish a receipt for a failed transaction.
    verifyNoInteractions(publisher);
}
```

This illustrates the contract of the current implementation; it **does not claim to be a complete payment error-handling design**. The test deliberately avoids verifying internal calculation calls. Its focus is the observable rule: a payment failure must not publish a successful receipt.

## 7. Naming Tests to Express Given–When–Then

Test names should express behavior in business language. Common styles include:

| Naming Style | Example | Strength |
| --- | --- | --- |
| `method_condition_expectedResult` | `checkout_outOfStock_throwsAndDoesNotCharge` | Easy to scan by method and branch. |
| `givenCondition_whenAction_thenOutcome` | `givenOutOfStock_whenCheckingOut_thenDoesNotChargeOrPublish` | Clear condition, action, and outcome. |
| Natural descriptive sentence | `doesNotPublishReceiptWhenPaymentFails` | Concise, focused on intent. |

Avoid vague names such as `testCheckout`, `shouldWork`, or `testCase2`. On failure, the test name should carry enough information to guess which requirement broke without opening the code right away.

You do not have to put all three `// Arrange`, `// Act`, `// Assert` comments in every short test. Blank lines and block grouping can be clear enough. Once a test grows longer, three-part comments are a helpful organizing tool.

## 8. Common Pitfalls When Writing the First Test

### 8.1. Mocking the SUT Itself

An example that **does not test real logic**:

```java
CheckoutService sut = org.mockito.Mockito.mock(CheckoutService.class);
when(sut.checkout("ORD-07", "BOOK-01", 2, 150_000L))
        .thenReturn("TX-101");

assertEquals(
        "TX-101", sut.checkout("ORD-07", "BOOK-01", 2, 150_000L));
```

This test only proves Mockito returns the stubbed value; it does not run stock validation, total calculation, or receipt publishing. Use the **real SUT** and mock only the collaborators that need isolation.

### 8.2. Putting Multiple Unrelated Actions in One Test

A test that calls `checkout` three times for three different scenarios and checks a pile of results makes it hard to tell which branch failed and which stubbing serves which case. Split them into independent tests such as "in stock," "out of stock," "invalid quantity," and "payment failure." A single test can have multiple assertions if they all confirm **one behavior**.

### 8.3. Checking Every Internal Step Instead of the Contract

For instance, forcing `verify(inventory, times(1)).hasStock(...)` in every test, checking the order of every call, or requiring `verifyNoMoreInteractions(...)` on every mock will cause small refactors to turn tests red even when business behavior is unchanged. Use `times(1)` or `InOrder` only when count/ordering **genuinely belongs to the contract**—for example, forbidding double charging or requiring payment to succeed before publishing a receipt.

### 8.4. Using Overly Broad Matchers That Weaken Assert

`verify(payment).charge(anyString(), anyLong())` only proves a charge request was made; it misses the wrong order ID or wrong amount. When the contract requires exact values, use concrete values or `eq(...)`:

```java
verify(payment).charge("ORD-07", 300_000L);
```

When using a matcher for one argument in a Mockito call, all remaining arguments in that same call must also use matchers. For example, `charge(eq("ORD-07"), anyLong())` is valid; `charge("ORD-07", anyLong())` is invalid. `anyString` and `anyLong` are methods from `org.mockito.ArgumentMatchers`; so is `eq`. A matcher is an argument-matching tool, not a kind of test double.

### 8.5. Mixing Arrange and Assert

Do not hide `when(...).thenReturn(...)` in the second half of a test just to make some `verify` succeed. Every response needed for the SUT to follow the branch under test should be prepared before Act. Assert must verify the outcome of **the behavior just executed**, not the outcome of a new action triggered during verification.

### 8.6. Creating Unnecessary Stubbing

If a test checks that quantity `0` is rejected up front, do not stub inventory or payment. Extra stubbing both obscures intent and can trigger Mockito strict stubbing warnings for unused stubs. Only configure the responses the test actually needs.

## 9. A Short Process for Writing a New Test Yourself

Before typing `when(...)` or `verify(...)`, proceed step by step:

1. **Write one expected-outcome sentence**: "When out of stock, do not charge payment and do not publish a receipt."
2. **Pick the real SUT** and list its collaborators. Pure, fast, deterministic dependencies can be used directly; network/DB/I/O ports usually need test doubles in unit tests.
3. **Set up Given/Arrange**: specify input data and stub just enough to take the branch. No need to stub every collaborator.
4. **Pick When/Act**: one focal action on the SUT. Store the result in a variable if it needs inspection.
5. **Write Then/Assert**: prefer return value/exception/state first; add verification when the interaction has business meaning.
6. **Re-read it as a story**: if the internal implementation changes while the business outcome stays the same, will the test still pass?

Skeleton outline:

```java
@Test
void behaviorUnderCondition() {
    // Arrange / Given
    // Data, real SUT, required stubbing.

    // Act / When
    // Invoke one SUT behavior.

    // Assert / Then
    // Check outcomes and important business interactions.
}
```

This template is a **conceptual frame** where comments should be replaced by real test code; it is not the end goal of testing itself.

## 10. Self-Check

**Question 1.** For the scenario "Product is out of stock; when checking out, do not charge payment," write Given, When, Then in words.

**Hint:** Given `inventory.hasStock(...)` returns `false`; When calling `sut.checkout(...)`; Then `IllegalStateException` is thrown and `payment` and `publisher` receive no interactions.

**Question 2.** In `when(payment.charge(...)).thenReturn("TX-101")`, which part is Arrange? Where does `verify(payment).charge(...)` belong?

**Hint:** `when(...).thenReturn(...)` belongs to **Arrange/Given** because it defines how the environment responds; `verify(...)` belongs to **Assert/Then** because it checks an interaction that occurred.

**Question 3.** A test calls `sut.checkout(...)` twice—first in stock, then out of stock—and checks both results. How would you restructure it?

**Hint:** Split it into two independent test methods with separate names and setups. When one fails, it is immediately clear which contract broke.

**Question 4.** A test checks the exact returned transaction ID, but does not check the charged amount. Is that enough to protect the rule "the customer pays the right total"?

**Hint:** **Not yet.** You must check the `amountVnd` argument passed to the payment gateway, e.g., `verify(payment).charge("ORD-07", 300_000L)`. That is a business interaction worth verifying, unlike verifying every internal call.

**Question 5.** Is it mandatory to use `BDDMockito.given(...)` to write tests in Given–When–Then style?

**Hint:** **No.** GWT is a way of expressing behavior and structuring tests. You can use Mockito's `when(...).thenReturn(...)` with `Given/When/Then` comments, or use `BDDMockito` if you want uniform syntax.

## Key Takeaways

**Arrange–Act–Assert** and **Given–When–Then** both aim for a readable test: **prepare context → execute one real behavior → check what matters**. Mockito helps set up collaborators in Arrange and verify side effects in Assert; JUnit provides assertions such as `assertEquals` and `assertThrows`. Keep tests focused on behavioral contracts, minimal stubbing, and purposeful verification so tests remain valuable after refactoring.

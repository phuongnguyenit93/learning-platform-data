# Verifying Related Call Sequences Across Multiple Dependencies

## 1. Why is invocation order sometimes part of the business logic?

A unit test can confirm that a service called the right dependencies and still miss a critical bug: **the actions happened in the wrong order**.

For example, an ordering service needs to perform:

1. Reserve the requested item quantity.
2. Charge payment for the order.
3. Save the paid order.
4. Send a confirmation notification.

If the service **charges payment before reserving stock**, the buyer may be charged for an out-of-stock item. If the service **sends confirmation before saving the order**, the customer may receive a notification about an order that has not been recorded. These interactions have a **sequencing** constraint, not just a question of whether they occurred.

Mockito provides **`InOrder`** to verify interaction order, including when calls span **multiple different mocks**:

~~~java
InOrder sequence = inOrder(inventory, payments, repository, notifications);

sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge("CUS-9", new BigDecimal("30.00"));
sequence.verify(repository).save(expectedOrder);
sequence.verify(notifications).send("ORD-42", "CUS-9");
~~~

This lesson belongs to the **Invocation Order** chapter of module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**. The entire module practices using test doubles and Mockito to isolate dependencies in Java unit tests: stubbing, argument matchers, `verify`, `ArgumentCaptor`, distinguishing mock/stub/fake/spy, and especially **testing interactions just enough so tests do not become brittle during refactoring**.

After this lesson, you will be able to:

- Point out when interaction order is a business contract versus merely an implementation detail.
- Use `Mockito.inOrder(mockA, mockB, ...)` to verify order across multiple dependencies.
- Distinguish `InOrder.verify(...)` from multiple independent `verify(...)` calls.
- Verify the success branch, payment-failed branch, and compensating action.
- Understand that `InOrder` does not by default require two calls to be **adjacent** and does not automatically check all interactions.
- Combine `InOrder` with argument matchers, `ArgumentCaptor`, `times`, and `verifyNoInteractions` deliberately.

## 2. Regular verify does not check sequence

Suppose after calling a service, the test writes:

~~~java
verify(inventory).reserve("BOOK-1", 2);
verify(payments).charge("CUS-9", new BigDecimal("30.00"));
~~~

These two verifications assert that:

- `inventory.reserve(...)` was called exactly once with matching arguments.
- `payments.charge(...)` was called exactly once with matching arguments.

**They do not assert which call came first.** Both implementations below satisfy the two individual verifications:

~~~java
// Sequence A: adheres to contract.
inventory.reserve(sku, quantity);
payments.charge(customerId, total);

// Sequence B: violates contract, yet still has both calls.
payments.charge(customerId, total);
inventory.reserve(sku, quantity);
~~~

If correct ordering is a condition needed to protect business rules, the test needs a different check.

### 2.1. InOrder fills that gap

~~~java
InOrder sequence = inOrder(inventory, payments);

sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge("CUS-9", new BigDecimal("30.00"));
~~~

Here, Mockito verifies that the matching `reserve` call **occurred before** the matching `charge` call. If `charge` actually happened followed by `reserve`, the order check fails even though both calls exist.

Remember: **the order of the `sequence.verify(...)` lines expresses the expected sequence**. Calling `verify(...)` top-to-bottom in test code **without** `InOrder` does not create an order check.

## 3. Which kinds of sequences are worth protecting?

Not every order has business value. A test becomes brittle when it forces the implementation to keep every small step identical across every refactor.

| Interaction sequence | Should order be verified? | Reason |
| --- | --- | --- |
| Reserve stock **before** charging payment | **Yes** | Avoid charging when stock availability is uncertain |
| Save order **before** sending confirmation | **Yes** | Do not notify about an unrecorded order |
| Payment fails, then **release reserved stock** | **Yes** | Compensating action must occur after failure |
| Read one field from a DTO before reading another | Usually **no** | Implementation detail that does not affect outcome |
| Call `logger.debug` before or after a pure calculation | Usually **no** | Log order is rarely part of the unit's contract |
| Construct a `BigDecimal` before or after reading a constant | **No** | Not a meaningful interaction |
| Emit an "order saved" event after the save operation | **Yes**, if it is the contract | Order relates to event consistency |

A sensible rule of thumb: if swapping two calls could cause the system to **charge the wrong amount, persist invalid state, or trigger invalid side effects**, order is well worth verifying. If swapping two operations preserves the external outcome and contract, do not couple the test to them.

## 4. End-to-end problem: OrderService with four dependencies

We build a small `OrderService` with four collaborators:

- `InventoryPort`: reserves stock and releases reserved stock.
- `PaymentGateway`: captures payment; may throw an exception when payment is declined.
- `OrderRepository`: saves the order after payment.
- `ConfirmationSender`: sends confirmation after the order has been saved.

All dependencies are **boundaries** suitable for replacement with Mockito mocks in unit tests; no database needs to be started, no payment processor connected, and no real emails sent.

~~~mermaid
flowchart TD
    A["OrderService.place(request)"] --> B{"Valid request?"}
    B -- "No" --> X["IllegalArgumentException; no dependency calls"]
    B -- "Yes" --> C["1. InventoryPort.reserve"]
    C --> D{"Reservation succeeded?"}
    D -- "No" --> Y["OutOfStockException; no payment"]
    D -- "Yes" --> E["2. PaymentGateway.charge"]
    E --> F{"Payment succeeded?"}
    F -- "No" --> G["InventoryPort.release"]
    G --> H["Throw PaymentDeclinedException"]
    F -- "Yes" --> I["3. OrderRepository.save"]
    I --> J["4. ConfirmationSender.send"]
    J --> K["Return OrderReceipt"]
~~~

For the success scenario, the business sequence to protect is:

**reserve → charge → save → send**

For the payment-declined scenario, the critical sequence is:

**reserve → charge (throws error) → release**

And in that failure branch, the service **must not** save the order or send confirmation.

### 4.1. Complete Java code of the SUT

The example uses Java 17 for `record`. Save the following to `src/main/java/com/example/orders/OrderService.java`:

~~~java
package com.example.orders;

import java.math.BigDecimal;
import java.util.Objects;

public final class OrderService {
    private final InventoryPort inventory;
    private final PaymentGateway payments;
    private final OrderRepository repository;
    private final ConfirmationSender confirmations;

    public OrderService(
            InventoryPort inventory,
            PaymentGateway payments,
            OrderRepository repository,
            ConfirmationSender confirmations) {
        this.inventory = Objects.requireNonNull(inventory);
        this.payments = Objects.requireNonNull(payments);
        this.repository = Objects.requireNonNull(repository);
        this.confirmations = Objects.requireNonNull(confirmations);
    }

    public OrderReceipt place(OrderRequest request) {
        Objects.requireNonNull(request, "request");

        if (request.orderId() == null
                || request.orderId().isBlank()
                || request.customerId() == null
                || request.customerId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0
                || request.unitPrice() == null
                || request.unitPrice().signum() <= 0) {
            throw new IllegalArgumentException("Invalid order request");
        }

        BigDecimal total = request.unitPrice().multiply(
                BigDecimal.valueOf(request.quantity()));

        // 1. Must reserve stock before requesting payment.
        inventory.reserve(request.sku(), request.quantity());

        String paymentId;
        try {
            // 2. Only charge once stock reservation succeeds.
            paymentId = payments.charge(request.customerId(), total);
        } catch (PaymentDeclinedException ex) {
            // Release reserved stock after payment is declined.
            inventory.release(request.sku(), request.quantity());
            throw ex;
        }

        Order order = new Order(
                request.orderId(),
                request.customerId(),
                request.sku(),
                request.quantity(),
                total,
                paymentId);

        // 3. Only save order after payment succeeds.
        repository.save(order);

        // 4. Only confirm after requesting order save.
        confirmations.send(
                request.orderId(), request.customerId());

        return new OrderReceipt(
                request.orderId(), total, paymentId);
    }
}

record OrderRequest(
        String orderId,
        String customerId,
        String sku,
        int quantity,
        BigDecimal unitPrice) {}

record Order(
        String orderId,
        String customerId,
        String sku,
        int quantity,
        BigDecimal total,
        String paymentId) {}

record OrderReceipt(
        String orderId,
        BigDecimal total,
        String paymentId) {}

interface InventoryPort {
    void reserve(String sku, int quantity);
    void release(String sku, int quantity);
}

interface PaymentGateway {
    String charge(String customerId, BigDecimal amount);
}

interface OrderRepository {
    void save(Order order);
}

interface ConfirmationSender {
    void send(String orderId, String customerId);
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String message) {
        super(message);
    }
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String message) {
        super(message);
    }
}
~~~

Note on scope: the example handles only one specific compensating case (**payment declined**). Production systems need additional policies for failures when saving the order or sending notifications, idempotency, transactions, outbox, and indeterminate payment states. Calling `repository.save(...)` on a mock does not prove data was persisted durably.

**The goal of this example is testing orchestration order**, not building a full production payment pipeline.

## 5. Setting up JUnit Jupiter, Mockito, and Gradle

The example uses Java 17 or newer, JUnit Jupiter, and Mockito integration for Jupiter. For `build.gradle` (Groovy DSL):

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

These are concrete example versions for practice, without claiming they are the latest library releases.

Directory layout:

~~~text
src/
├── main/java/com/example/orders/
│   └── OrderService.java
└── test/java/com/example/orders/
    └── OrderServiceTest.java
~~~

Run the test class using the Gradle Wrapper:

~~~powershell
# Windows PowerShell, from the project root directory
.\gradlew.bat test --tests "com.example.orders.OrderServiceTest"
~~~

~~~bash
# macOS/Linux, from the project root directory
./gradlew test --tests 'com.example.orders.OrderServiceTest'
~~~

There is no need to run real payment, inventory, or SMTP systems: Mockito replaces those ports in unit tests.

## 6. Unit tests verifying order across four mocks

Save the following to `src/test/java/com/example/orders/OrderServiceTest.java`:

~~~java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderServiceTest {
    @Mock InventoryPort inventory;
    @Mock PaymentGateway payments;
    @Mock OrderRepository repository;
    @Mock ConfirmationSender confirmations;

    private OrderService service;

    @BeforeEach
    void setUp() {
        service = new OrderService(
                inventory, payments, repository, confirmations);
    }

    private OrderRequest validRequest() {
        return new OrderRequest(
                "ORD-42",
                "CUS-9",
                "BOOK-1",
                2,
                new BigDecimal("15.00"));
    }

    @Test
    void reservesThenChargesThenSavesThenConfirms() {
        when(payments.charge(
                "CUS-9", new BigDecimal("30.00")))
                .thenReturn("PAY-17");

        OrderReceipt actual = service.place(validRequest());

        assertEquals(
                new OrderReceipt(
                        "ORD-42",
                        new BigDecimal("30.00"),
                        "PAY-17"),
                actual);

        Order expectedSaved = new Order(
                "ORD-42",
                "CUS-9",
                "BOOK-1",
                2,
                new BigDecimal("30.00"),
                "PAY-17");

        InOrder sequence = inOrder(
                inventory, payments, repository, confirmations);

        sequence.verify(inventory).reserve("BOOK-1", 2);
        sequence.verify(payments).charge(
                "CUS-9", new BigDecimal("30.00"));
        sequence.verify(repository).save(expectedSaved);
        sequence.verify(confirmations).send("ORD-42", "CUS-9");
    }

    @Test
    void releasesStockAfterDeclinedPayment() {
        PaymentDeclinedException declined =
                new PaymentDeclinedException("Card declined");

        when(payments.charge(
                "CUS-9", new BigDecimal("30.00")))
                .thenThrow(declined);

        PaymentDeclinedException actualError = assertThrows(
                PaymentDeclinedException.class,
                () -> service.place(validRequest()));

        assertSame(declined, actualError);

        InOrder sequence = inOrder(inventory, payments);

        sequence.verify(inventory).reserve("BOOK-1", 2);
        sequence.verify(payments).charge(
                "CUS-9", new BigDecimal("30.00"));
        sequence.verify(inventory).release("BOOK-1", 2);

        verifyNoInteractions(repository, confirmations);
    }

    @Test
    void doesNotChargeWhenReservationFails() {
        doThrow(new OutOfStockException("No stock"))
                .when(inventory)
                .reserve("BOOK-1", 2);

        assertThrows(
                OutOfStockException.class,
                () -> service.place(validRequest()));

        verify(inventory).reserve("BOOK-1", 2);
        verify(inventory, never()).release("BOOK-1", 2);
        verifyNoInteractions(payments, repository, confirmations);
    }

    @Test
    void rejectsInvalidRequestBeforeExternalCalls() {
        OrderRequest invalid = new OrderRequest(
                "ORD-42", "CUS-9", "BOOK-1",
                0, new BigDecimal("15.00"));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.place(invalid));

        verifyNoInteractions(
                inventory, payments, repository, confirmations);
    }
}
~~~

### 6.1. What the success test actually protects

The `reservesThenChargesThenSavesThenConfirms` test has two verification layers:

**Result assertion:**

~~~java
assertEquals(
        new OrderReceipt(
                "ORD-42", new BigDecimal("30.00"), "PAY-17"),
        actual);
~~~

The assertion verifies the business result that `OrderService` returns to the caller.

**Ordered verification:**

~~~java
InOrder sequence = inOrder(
        inventory, payments, repository, confirmations);

sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge(
        "CUS-9", new BigDecimal("30.00"));
sequence.verify(repository).save(expectedSaved);
sequence.verify(confirmations).send("ORD-42", "CUS-9");
~~~

Verification checks the required external effects in a meaningful order. If someone refactors the code to "send confirmation before saving the order", the `OrderReceipt` assertion might still pass, but `InOrder` will catch the contract-breaking change.

### 6.2. What the failed payment test actually protects

In `releasesStockAfterDeclinedPayment`, Mockito simulates the payment gateway throwing `PaymentDeclinedException`. The test checks:

1. The exception is propagated as specified by the example's policy.
2. `reserve` happens before `charge`.
3. `release` happens after `charge` fails.
4. `repository` and `confirmations` have no interactions.

Notable point: `inventory` appears **twice** in one `InOrder` sequence: first `reserve`, then `release`. `InOrder` can track multiple methods on the same mock **and** methods on other mocks interleaved in between.

### 6.3. Why does the invalid-input branch not need InOrder?

When the request is invalid, the contract requires **no dependencies to be called**. `verifyNoInteractions(...)` expresses that directly. There is no call sequence to order.

Similarly, on the failed-reservation branch, the test only needs to verify that `reserve` was requested and that payment, saving, notification, and erroneous release were **not called**. Using `InOrder` in every test is redundant.

## 7. Creating InOrder with multiple mocks properly

Standard usage:

~~~java
InOrder sequence = inOrder(mockA, mockB, mockC);
sequence.verify(mockA).operationA();
sequence.verify(mockC).operationC();
~~~

Key principles:

- `inOrder(mockA, mockB, mockC)` registers **the mocks to be tracked**.
- `sequence.verify(...)` performs ordered verification. Use the exact mock objects passed into the SUT.
- Calls to mocks **not passed into `inOrder`** fall outside that sequence's scope.
- The order of parameters in `inOrder(mockA, mockB, mockC)` is **not** the expected order; the expected order is expressed by the `sequence.verify(...)` lines.
- `InOrder` can be used with a **single mock** when multiple methods on that mock must be checked. However, this lesson focuses on sequences **across multiple dependencies**.

### 7.1. Include only relevant mocks in the sequence

If a test only wants to protect "reserve stock before charging", it can write:

~~~java
InOrder sequence = inOrder(inventory, payments);
sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge(
        "CUS-9", new BigDecimal("30.00"));
~~~

It is not mandatory to add `repository` and `confirmations`. Conversely, if the contract is "save before sending confirmation", you can track only those two mocks:

~~~java
InOrder sequence = inOrder(repository, confirmations);
sequence.verify(repository).save(expectedSaved);
sequence.verify(confirmations).send("ORD-42", "CUS-9");
~~~

This reduces coupling to unnecessary details: the test describes only the **ordering relationship that needs protection**.

### 7.2. The parameter order passed to inOrder does not enforce execution order

The two initializations below register the exact same set of tracked mocks:

~~~java
InOrder first = inOrder(inventory, payments);
InOrder second = inOrder(payments, inventory);
~~~

You cannot change the business rule merely by changing the parameter order. What matters are the `verify` statements that follow. Given the same history of `reserve` then `charge`, both `InOrder` objects can verify the reserve → charge sequence when invoked with the corresponding `verify` lines.

## 8. InOrder verifies relative order, without requiring adjacency

A common misconception is thinking that:

~~~java
sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge(
        "CUS-9", new BigDecimal("30.00"));
~~~

means "`charge` must happen **immediately** after `reserve`." In reality, **`InOrder` checks the relative order of selected interactions**, without by default forcing two interactions to be adjacent.

For instance, the SUT might execute:

~~~text
inventory.reserve("BOOK-1", 2)
metrics.increment("stock_reserved")
payments.charge("CUS-9", 30.00)
repository.save(order)
confirmations.send("ORD-42", "CUS-9")
~~~

When the test tracks only `inventory` and `payments`, recording the metric between the two calls **does not break** the reserve → charge order. If the metric is a technical detail that may be added or removed without affecting the contract, it is best not to include it in the required sequence.

### 8.1. Not every call needs to be verified

You can verify a **meaningful subsequence** rather than the entire history of all mocks:

~~~java
InOrder sequence = inOrder(inventory, payments, repository, confirmations);

sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge(
        "CUS-9", new BigDecimal("30.00"));
sequence.verify(confirmations).send("ORD-42", "CUS-9");
~~~

This snippet **does not verify** `repository.save(...)` and **does not protect the relationship** "save before confirming". Therefore, in a test where that relationship matters, add `sequence.verify(repository).save(...)` at the appropriate position.

**Be careful:** omitting a `verify` call does not mean the action did not happen. It only means the test placed no constraint on that action.

## 9. InOrder.verifyNoMoreInteractions and its limits

Mockito supports:

~~~java
InOrder sequence = inOrder(inventory, payments);
sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge(
        "CUS-9", new BigDecimal("30.00"));

sequence.verifyNoMoreInteractions();
~~~

The final statement checks that there are no **further unverified interactions in the sequence** across the mocks tracked by `sequence`.

Crucially, **`sequence.verifyNoMoreInteractions()` is not identical to `Mockito.verifyNoMoreInteractions(mock...)`**. The `InOrder` variant can ignore unverified interactions **that occurred before the last verified interaction**. Therefore, it should not be treated as a default way to prove "there were no extra interactions at all."

Standalone example to clarify:

~~~java
interface EventPort {
    void first();
    void second();
}

EventPort events = mock(EventPort.class);

events.first();
events.second();

InOrder order = inOrder(events);
order.verify(events).second();

// May succeed: first() occurred before the verified second().
order.verifyNoMoreInteractions();

// If the global check below is used,
// it detects first() as an unverified interaction:
// verifyNoMoreInteractions(events);
~~~

This snippet illustrates Mockito's verification behavior, **not** how business tests are normally written. Before using any form of `verifyNoMoreInteractions`, ask whether "no extra calls" is truly part of the contract.

### 9.1. Do not overuse full-history verification requirements

Adding `verifyNoMoreInteractions` to every unit test can break tests when refactoring adds a metric, a log, or a valid auxiliary call. Better:

- Verify critical sequences such as reserve → charge → save → send.
- Verify forbidden behavior such as "do not send confirmation if payment fails."
- Leave out-of-contract calls free to change.

If you genuinely need to ensure a mock had **zero calls**, use `verifyNoInteractions(mock)`. If you need to forbid a specific method, use `verify(mock, never()).method(...)` with an appropriate matcher.

## 10. Combining InOrder with argument matchers

Matchers work in `InOrder.verify` just like in regular `Mockito.verify`.

For example, if you only want to protect the **correct SKU**, while quantity is outside that test's condition:

~~~java
InOrder sequence = inOrder(inventory, payments);

sequence.verify(inventory).reserve(
        org.mockito.ArgumentMatchers.eq("BOOK-1"),
        org.mockito.ArgumentMatchers.anyInt());

sequence.verify(payments).charge(
        org.mockito.ArgumentMatchers.eq("CUS-9"),
        org.mockito.ArgumentMatchers.any(BigDecimal.class));
~~~

When one parameter of a call uses a matcher, the remaining parameters of that same call must also use matchers such as `eq(...)`. Mixing matchers and raw values in the same call causes Mockito to throw `InvalidUseOfMatchersException`.

**Do not choose `any()` just to make a test pass easily.** For a rule like "charge the exact total," a broad matcher can mask bugs where the wrong amount is passed. When the result must be exact, use a concrete value:

~~~java
sequence.verify(payments).charge(
        "CUS-9", new BigDecimal("30.00"));
~~~

### 10.1. BigDecimal and equality conditions

`BigDecimal.equals` considers scale: `new BigDecimal("30.0")` does not `equals` `new BigDecimal("30.00")`. In our example, `15.00 × 2` produces `30.00`, so verifying with `new BigDecimal("30.00")` matches appropriately.

If the contract only requires **numeric value equal to 30** and allows different scales, you can use `argThat`:

~~~java
sequence.verify(payments).charge(
        org.mockito.ArgumentMatchers.eq("CUS-9"),
        org.mockito.ArgumentMatchers.argThat(amount ->
                amount != null
                && amount.compareTo(new BigDecimal("30.00")) == 0));
~~~

This matcher still verifies a meaningful business condition; it does not accept every `BigDecimal` like `any(BigDecimal.class)` does.

## 11. Using ArgumentCaptor in ordered verification

If the SUT constructs an `Order` object internally, you can use **`ArgumentCaptor<Order>`** to inspect the object passed to the repository while also verifying it was saved **before** sending confirmation.

The snippet below is an alternative to the `InOrder` section of the success test:

~~~java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<Order> savedCaptor =
        ArgumentCaptor.forClass(Order.class);

InOrder sequence = inOrder(
        inventory, payments, repository, confirmations);

sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge(
        "CUS-9", new BigDecimal("30.00"));
sequence.verify(repository).save(savedCaptor.capture());
sequence.verify(confirmations).send("ORD-42", "CUS-9");

Order saved = savedCaptor.getValue();

assertEquals("ORD-42", saved.orderId());
assertEquals("BOOK-1", saved.sku());
assertEquals(2, saved.quantity());
assertEquals(0, saved.total().compareTo(new BigDecimal("30.00")));
assertEquals("PAY-17", saved.paymentId());
~~~

Here:

- `sequence.verify(repository).save(savedCaptor.capture())` verifies the **position** of the `save` call in the sequence and captures the actual object.
- `sequence.verify(confirmations).send(...)` verifies the notification call came after saving the order.
- The `assertEquals` calls check the **contents of `Order`**, not just ordering.

In the example using `record`, if you already have a clear `expectedSaved`, `sequence.verify(repository).save(expectedSaved)` is shorter. A captor is worthwhile when the object built by the SUT has many fields or when some fields can only be checked after invocation.

### 11.1. Captor and InOrder answer two different questions

| Tool | Question |
| --- | --- |
| `InOrder` | Which action occurred before which action? |
| `ArgumentCaptor` | What actual object was passed in? |
| `times(n)` | How many times did the matching call occur? |
| `assertEquals(...)` | Is the actual result or data correct? |

You can combine these tools when a test genuinely needs each answer. Do not use all four by default in every scenario.

## 12. When one mock is called multiple times, interleaved with other mocks

In the failed-payment branch, `inventory` is called twice:

~~~text
inventory.reserve("BOOK-1", 2)
payments.charge("CUS-9", 30.00)    // Throws PaymentDeclinedException
inventory.release("BOOK-1", 2)
~~~

The clearest expression is verifying **each business event in order**:

~~~java
InOrder sequence = inOrder(inventory, payments);
sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge(
        "CUS-9", new BigDecimal("30.00"));
sequence.verify(inventory).release("BOOK-1", 2);
~~~

If a specific method on the same mock is invoked repeatedly, Mockito also supports verification modes:

~~~java
sequence.verify(gateway, times(2)).someMethod();
~~~

However, in ordered verification, grouping multiple calls can impose a stricter constraint on **a contiguous block of matching calls**. When important events are interleaved with other operations, it is usually clearest to verify **each event at its exact position** instead of aggregating counts and obscuring the sequence.

For call-count limits where the order of individual calls does not matter, a separate verification such as `verify(gateway, times(2)).someMethod()` is usually enough. Add `InOrder` only when order carries distinct meaning.

## 13. Tests with InOrder must still verify forbidden branches

Checking sequence does not automatically ensure that **actions that should not occur** did not occur.

For example, on the payment-declined branch:

~~~java
InOrder sequence = inOrder(inventory, payments);
sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge(
        "CUS-9", new BigDecimal("30.00"));
sequence.verify(inventory).release("BOOK-1", 2);
~~~

This sequence says nothing about `repository` and `confirmations`. If the contract requires **not saving the order and not sending notification**, add:

~~~java
verifyNoInteractions(repository, confirmations);
~~~

If the application has other valid interactions with the repository or sender, replace the broad check with `never()` for the specifically forbidden methods:

~~~java
verify(repository, never()).save(any());
verify(confirmations, never()).send(anyString(), anyString());
~~~

In the snippet above, `anyString()` **does not match null**. If you need to forbid calls with **any** argument, including null, use the general `any()` matcher or `verifyNoInteractions` when the contract allows. Choose matchers based on what needs protection, not just concise syntax.

## 14. Distinguishing mock, stub, fake, and spy when verifying order

Different types of test doubles serve different roles even when created with the same library:

| Type / role | Example in this lesson | Usually appropriate verification |
| --- | --- | --- |
| **Stub** | `when(payments.charge(...)).thenReturn("PAY-17")` | Produce fixed responses so the SUT enters the target branch |
| **Mock** | `inventory`, `payments`, `repository`, `confirmations` | `verify` or `InOrder` if interaction is part of the contract |
| **Fake** | In-memory repository holding saved `Order`s | Assert state after running the SUT |
| **Spy** | Wraps a real/fake repository to observe some calls while still running real code | Be cautious of side effects; use only when needed |

A mock can be stubbed for responses and verified in the same test. However, **stubbing does not prove order**; only after the SUT executes and `InOrder.verify` runs does the test verify interaction history.

If the relationship to protect is the final state of an order, a fake repository holding real in-memory data can make the test easier to understand. If the mandatory relationship is "send event **after** saving," `InOrder` is suitable because interaction order itself is what must be checked.

Do not spy on a real payment client or a real DB-accessing repository just to observe order: unit tests could trigger unintended I/O. Constructor injection with mocks at external boundaries is a much more controllable choice.

## 15. Common mistakes with InOrder

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Two separate `verify` calls pass yet order is wrong | Regular `verify` does not check sequence | Use `InOrder` across the relevant mocks |
| `InOrder` fails to find a call | Mock omitted from `inOrder(...)`, wrong instance verified, or argument mismatch | Check the mock set and constructor injection |
| Test fails even though business logic remains correct after refactoring | Constraining order of helpers/logs/metrics | Keep only ordering relationships that are truly part of the contract |
| Assuming `inOrder(a, b)` means `a` must be called before `b` | Factory parameter order does not set expectations | Write `sequence.verify` lines in the desired order |
| Assuming two calls must be adjacent | `InOrder` allows verifying an ordered subsequence | Add extra constraints only if adjacency is genuinely required |
| `verifyNoMoreInteractions` is overly sensitive to new calls | Checking the entire history outside the contract | Remove excess checks; use `never` for forbidden behavior |
| `never()` passes despite interaction with different arguments | Matcher matches only certain arguments | Use `any()` or `verifyNoInteractions` if broad coverage is intended |
| `InvalidUseOfMatchersException` | Mixing matchers and raw arguments in the same method call | Use `eq(...)` for fixed arguments |
| `BigDecimal` failure despite seemingly equal amounts | `equals` checks scale | Use consistent scale or `argThat(compareTo(...) == 0)` |
| `UnnecessaryStubbingException` | Stub is never called in that test branch | Remove excess stubbing or move it to the right test |
| Verifying a mock while the SUT uses a different object | Mock created in test differs from the mock passed into the SUT | Construct the SUT using the exact mocks owned by the test |

### 15.1. Failure from reversed order is a business signal

In the success test, try swapping two lines in the implementation:

~~~java
// Design bug illustration only; do not keep this change.
confirmations.send(request.orderId(), request.customerId());
repository.save(order);
~~~

Even though `OrderReceipt` and the data inside `Order` may remain unchanged, `InOrder` will detect sending before saving. After observing this, restore the correct sequence.

### 15.2. Do not use InOrder as a full execution trace

If a test records and verifies every technical step in the exact current order, you are turning the unit test into a mirror of the implementation. A refactor that reorders unimportant helpers will force test edits even though the contract remains intact.

Describe the business relationship in a single sentence before writing code, for example:

> The order must be saved after payment capture succeeds and before the customer receives confirmation.

Then verify only the calls needed to prove that sentence.

## 16. Practical workflow for verifying sequences across multiple dependencies

When `InOrder` is needed, follow this short workflow:

1. **Map the business sequence** including external side effects and meaningful error branches.
2. **Mark truly mandatory "before/after" relationships**, such as reserving stock before charging payment.
3. **Select relevant mocks** rather than passing every collaborator to `inOrder(...)` out of habit.
4. **Stub minimally** to guide the SUT into the branch under test; e.g., successful payment returns an ID, failed payment throws an exception.
5. **Invoke the real SUT**, rather than just configuring mocks and verifying immediately.
6. **Assert public outcomes or exceptions** per the contract.
7. **Verify the critical sequence with `InOrder`** and add checks for forbidden behaviors if needed.
8. **Review test resilience**: would a contract-preserving refactor break the test? If yes, consider removing overly specific verifications.

In many systems, just one or two ordered pairs are enough to protect critical rules. The number of `InOrder.verify` lines is not a measure of test quality.

## 17. Practice exercises

### Exercise 1 — Prove individual verify is insufficient

Create a SUT that intentionally calls `payments.charge` before `inventory.reserve`. Write two independent `verify` calls and observe that they can still pass. Then add `InOrder` to catch the ordering bug.

### Exercise 2 — Verify the success sequence

Use `OrderServiceTest` from section 6. Assert the receipt, check the **reserve → charge → save → send** sequence, and verify the `Order` data passed to the repository.

### Exercise 3 — Failed payment and stock release

Stub the payment gateway to throw `PaymentDeclinedException`. Verify the **reserve → charge → release** sequence; use `verifyNoInteractions(repository, confirmations)` to guard the no-save/no-send branch.

### Exercise 4 — Failed stock reservation

Stub `inventory.reserve` to throw `OutOfStockException`. Verify that payment, repository, and confirmation are not called. Explain why `InOrder` is not needed for this scenario.

### Exercise 5 — Limit the mock set

Pass only `inventory` and `payments` to `inOrder(...)`; check reserve before charge. Then create a new `InOrder` tracking `repository` and `confirmations`; check save before send. Compare clarity against the four-mock sequence.

### Exercise 6 — Intentionally reverse order

Swap `repository.save(order)` and `confirmations.send(...)` in a copy of the SUT. Predict the results of the receipt assertion and `InOrder`. Restore the proper order.

### Exercise 7 — Captor inside InOrder

Replace `sequence.verify(repository).save(expectedSaved)` with `ArgumentCaptor<Order>`, then assert `orderId`, `sku`, `quantity`, `total`, and `paymentId`. Explain why the test still needs `sequence.verify(confirmations)` to prove save-before-send order.

### Exercise 8 — Avoid redundant verification

Suppose the service adds `metrics.increment("order_saved")` after saving and before sending. State which tests **should** continue to pass, and when verifying metric order would make sense. Do not add the metric to the sequence just because it appears in code.

### Exercise 9 — Compare "no more" checks

Create a mock with two calls: `first()` then `second()`. Verify `second()` using `InOrder` and compare `InOrder.verifyNoMoreInteractions()` with `Mockito.verifyNoMoreInteractions(mock)`. Explain why the two APIs should not be treated as equivalent.

## 18. Lesson completion checklist

- [ ] Understand that separate `verify(mockA)` and `verify(mockB)` do not verify order.
- [ ] Know how to create `InOrder sequence = inOrder(mockA, mockB, ...)`.
- [ ] Know how to place `sequence.verify(...)` calls in the expected business order.
- [ ] Understand that parameter order in `inOrder(...)` does not determine the required order.
- [ ] Know that `InOrder` checks relative order and does not by default require adjacency.
- [ ] Can verify a success sequence across multiple mocks.
- [ ] Can verify compensating actions after failure and disallowed actions.
- [ ] Know how to select a mock set containing only dependencies relevant to critical ordering.
- [ ] Distinguish `InOrder.verifyNoMoreInteractions` from `Mockito.verifyNoMoreInteractions`.
- [ ] Know how to combine matchers, `ArgumentCaptor`, and invocation counts without over-verifying.
- [ ] Keep the SUT real and isolate infrastructure dependencies with appropriate mocks or doubles.
- [ ] Avoid coupling tests to the detailed order of logs, metrics, or internal helpers.

**Key takeaway:** verifying a call sequence across multiple dependencies is valuable when **order itself is part of the contract**. `InOrder` helps express "must do A before B" relationships, but test quality depends on choosing the right relationships to protect. Combining result assertions with a few key verifications enables unit tests to catch orchestration bugs while staying resilient to valid refactorings.

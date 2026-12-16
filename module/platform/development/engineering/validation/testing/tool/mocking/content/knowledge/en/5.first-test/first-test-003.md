# Creating a Manual Mock and Passing It into the Object Under Test

## 1. Goal: Taking Control of Dependencies in the First Unit Test

In Java unit tests, the class under test (*system under test*, **SUT**) often collaborates with another component to send emails, write to a database, or call an API. If the SUT instantiates the real component itself, tests can end up depending on the network, external data, and execution timing. A **test double** lets us replace that component with an object controlled by the test.

A **manual mock** (*hand-written mock*) is a class you write yourself that implements the dependency's contract and lets the test **set call expectations**, record actual calls, and compare them. You can verify that the SUT sent the right data the right number of times, or sent nothing on a skipped branch. This provides a direct understanding of interaction testing before using `Mockito.mock(...)`, `verify(...)`, and `ArgumentCaptor`.

In this lesson, we will:

1. Separate the order-confirmation sending behavior from business rules using a small interface.
2. Pass the manual mock into the SUT via its constructor (*constructor injection*).
3. Write JUnit Jupiter tests verifying the send branch, the no-send branch, and invalid inputs.
4. Understand when interaction testing is useful and when stubs, fakes, or direct outcome assertions are better.

The core example requires only **Java 17 and JUnit Jupiter 5**, with no Mockito library needed to build the mock. Mockito will appear in the comparison at the end of the lesson.

## 2. Problem: Send Confirmation Only for Paid Orders

Suppose the business rules are:

- For an order with an `orderId` and an email meeting the minimal *non-blank* requirement, if `paid == true`, send **exactly one** confirmation message with the exact `orderId` and email provided.
- If `paid == false`, send no message.
- If `orderId` or email is missing, throw `IllegalArgumentException` and do not call the sender component.

Checking whether an email is validly formatted or actually exists is outside the scope of this example. In practice, a registration or ordering service may include a dedicated validation layer.

```mermaid
flowchart LR
    T[JUnit test] -->|orderId, email, paid| S[OrderConfirmationService]
    S -->|sendConfirmation when paid| I[ConfirmationSender]
    I -.-> M[Manual mock in test]
    I -.-> P[Email adapter in real app]
    M -->|Records calls and arguments| V[Test verifies expectations]
```

The `ConfirmationSender` boundary represents the **confirmation-sending capability** needed by the SUT. In the real application, an implementation might call SMTP or HTTP. In unit tests, we pass a mock that only records calls, so no real email is ever sent.

### 2.1. Dependency Contract: `ConfirmationSender.java`

Assume the following project directory layout:

```text
src/
  main/java/com/example/orders/
    ConfirmationSender.java
    OrderConfirmationService.java
  test/java/com/example/orders/
    OrderConfirmationServiceTest.java
```

Place the interface in `src/main/java/com/example/orders/ConfirmationSender.java`:

```java
package com.example.orders;

public interface ConfirmationSender {
    void sendConfirmation(String orderId, String recipientEmail);
}
```

The method returns `void` because in this example the behavior of interest is **sending the right notification**, not a return value from the sender. Modeling the dependency with an interface also allows changing the delivery mechanism without editing the order-confirmation logic.

### 2.2. Object Under Test: `OrderConfirmationService.java`

```java
package com.example.orders;

import java.util.Objects;

public final class OrderConfirmationService {
    private final ConfirmationSender sender;

    public OrderConfirmationService(ConfirmationSender sender) {
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    public void confirmPaidOrder(String orderId,
                                 String recipientEmail,
                                 boolean paid) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        if (recipientEmail == null || recipientEmail.isBlank()) {
            throw new IllegalArgumentException("recipientEmail is required");
        }

        if (!paid) {
            return;
        }

        sender.sendConfirmation(orderId, recipientEmail);
    }
}
```

The key lies in the constructor `OrderConfirmationService(ConfirmationSender sender)`: **the caller chooses the implementation**. Production code can construct `OrderConfirmationService(new SmtpConfirmationSender(...))` at the wiring root; tests can substitute `ManualConfirmationSenderMock`. The example does not need to implement `SmtpConfirmationSender` because unit tests only verify the behavior of `OrderConfirmationService`.

## 3. Writing a Manual Mock: Storing Expected and Actual Calls

A simple manual mock needs three parts:

1. **Expectations** configured by the test before executing the SUT, such as `expectSend("ORD-42", "buyer@example.com")`.
2. **Actual calls** recorded when the SUT invokes `sendConfirmation(...)`.
3. **Verification** comparing the two collections of calls to check payload and invocation count.

To make the test easy to copy into a project, we place the mock as a nested class inside the test file itself. The mock uses two lists and a Java `record` to store arguments; `record` provides value-based equality, so two calls with identical data are considered equal.

```java
private static final class ManualConfirmationSenderMock
        implements ConfirmationSender {

    private record SendCall(String orderId, String recipientEmail) {}

    private final List<SendCall> expectedCalls = new ArrayList<>();
    private final List<SendCall> actualCalls = new ArrayList<>();

    void expectSend(String orderId, String recipientEmail) {
        expectedCalls.add(new SendCall(orderId, recipientEmail));
    }

    @Override
    public void sendConfirmation(String orderId, String recipientEmail) {
        actualCalls.add(new SendCall(orderId, recipientEmail));
    }

    void verify() {
        assertEquals(expectedCalls, actualCalls,
                "Confirmation calls differ from expectations");
    }
}
```

The snippet above is a **member of the test class** in the next section; there is no need to create a separate Java file. Notice no mocking library is involved: `ManualConfirmationSenderMock` is simply a Java class implementing `ConfirmationSender`.

Comparing the entire `List` makes sense here because the contract requires **exactly one confirmation**. With multiple notifications, list comparison also enforces ordering; if order is not a business requirement, design a different assertion to avoid false failures when processing order changes.

## 4. Writing the Complete JUnit Test

Place the following in `src/test/java/com/example/orders/OrderConfirmationServiceTest.java`. This is the full version, including the manual mock just introduced:

```java
package com.example.orders;

import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class OrderConfirmationServiceTest {
    @Test
    void paidOrderSendsExactlyOneConfirmation() {
        // Arrange: expect one call with exact arguments.
        ManualConfirmationSenderMock sender = new ManualConfirmationSenderMock();
        sender.expectSend("ORD-42", "buyer@example.com");
        OrderConfirmationService service = new OrderConfirmationService(sender);

        // Act: run the SUT without sending a real email.
        service.confirmPaidOrder("ORD-42", "buyer@example.com", true);

        // Assert: check actual calls against expectations.
        sender.verify();
    }

    @Test
    void unpaidOrderDoesNotSendConfirmation() {
        ManualConfirmationSenderMock sender = new ManualConfirmationSenderMock();
        OrderConfirmationService service = new OrderConfirmationService(sender);

        service.confirmPaidOrder("ORD-43", "buyer@example.com", false);

        // No expectSend call: the expected list must be empty.
        sender.verify();
    }

    @Test
    void missingOrderIdFailsWithoutSendingConfirmation() {
        ManualConfirmationSenderMock sender = new ManualConfirmationSenderMock();
        OrderConfirmationService service = new OrderConfirmationService(sender);

        assertThrows(IllegalArgumentException.class,
                () -> service.confirmPaidOrder("", "buyer@example.com", true));
        sender.verify();
    }

    private static final class ManualConfirmationSenderMock
            implements ConfirmationSender {

        private record SendCall(String orderId, String recipientEmail) {}

        private final List<SendCall> expectedCalls = new ArrayList<>();
        private final List<SendCall> actualCalls = new ArrayList<>();

        void expectSend(String orderId, String recipientEmail) {
            expectedCalls.add(new SendCall(orderId, recipientEmail));
        }

        @Override
        public void sendConfirmation(String orderId, String recipientEmail) {
            actualCalls.add(new SendCall(orderId, recipientEmail));
        }

        void verify() {
            assertEquals(expectedCalls, actualCalls,
                    "Confirmation calls differ from expectations");
        }
    }
}
```

In a project with JUnit Jupiter installed and JUnit Platform enabled, you can run it via `./gradlew test` (Gradle), `.\gradlew.bat test` (Windows), `mvn test` (Maven), or your IDE's test runner. In this example, **neither `mockito-core` nor `mockito-junit-jupiter` is needed** to run the tests because every test double is hand-written.

### 4.1. Reading a Test Using Arrange – Act – Assert

In `paidOrderSendsExactlyOneConfirmation`:

| Phase | Key Statement | Meaning |
| --- | --- | --- |
| **Arrange** | `new ManualConfirmationSenderMock()` | Creates the substitute dependency, without contacting SMTP/API |
| **Arrange** | `sender.expectSend("ORD-42", "buyer@example.com")` | Declares the expected interaction contract |
| **Arrange** | `new OrderConfirmationService(sender)` | **Injects the mock into the SUT** via constructor |
| **Act** | `service.confirmPaidOrder(..., true)` | Executes real business logic |
| **Assert** | `sender.verify()` | Compares invocation count, order ID, and recipient |

Try intentionally changing `sender.sendConfirmation(orderId, recipientEmail)` in the SUT to call it twice: the first test will fail because `actualCalls` has two elements while `expectedCalls` has only one. Changing the sent email to another address also causes `SendCall` not to match. If the SUT fails to call `sendConfirmation(...)`, the actual list is empty and the test still catches the discrepancy.

### 4.2. Why Create a Fresh Mock for Every Test?

Each test method instantiates its own mock and SUT. As a result, `expectedCalls` and `actualCalls` start empty; one test never leaves behind state that affects another. Avoid sharing a mutable `static` instance and having to call `reset()` manually, especially when tests may run in parallel.

## 5. Distinguishing a Manual Mock from Stub, Fake, and Spy

The name `ManualConfirmationSenderMock` describes its **role in the test**: the mock stores interaction expectations and exposes a `verify()` method. If you removed `expectedCalls` and only recorded `actualCalls` for the test to inspect afterward, that object would resemble a **recording spy**. Test double types can overlap technically, but their testing purpose differs:

| Test Double Type | Primary Purpose | Picture in the Order Scenario |
| --- | --- | --- |
| **Stub** | Returns pre-configured data | `StockLookup.availableUnits("SKU")` always returns `5` |
| **Fake** | Simple yet working implementation | Repository storing orders in a `Map` instead of a database |
| **Spy** | Records interactions for later inspection | Stores calls to `sendConfirmation(...)` |
| **Mock** | Expects and verifies interactions per contract | Expects one confirmation send for `ORD-42` |

Because `ConfirmationSender.sendConfirmation(...)` returns `void`, we do not need to stub a return value. **The observable output is the call to the collaborator**, so interaction testing has a clear rationale. If the requirement is merely a pure calculation, verify the return value with `assertEquals(...)` instead of mocking internal calculation steps.

## 6. The Same Scenario with Mockito

Once you understand how a manual mock stores and compares calls, you can replace that mechanism with Mockito. In a project that already has `mockito-core` and JUnit Jupiter, the equivalent test is:

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoMoreInteractions;

@Test
void paidOrderSendsExactlyOneConfirmationWithMockito() {
    ConfirmationSender sender = mock(ConfirmationSender.class);
    OrderConfirmationService service = new OrderConfirmationService(sender);

    service.confirmPaidOrder("ORD-42", "buyer@example.com", true);

    verify(sender).sendConfirmation("ORD-42", "buyer@example.com");
    verifyNoMoreInteractions(sender);
}
```

The snippet above should be placed **inside the JUnit test class** (with `import org.junit.jupiter.api.Test;`), alongside the production classes already written. `verify(sender)` by default verifies that a call with those arguments happened **exactly once**; `verifyNoMoreInteractions(sender)` adds the condition that no other calls occurred. In this problem, that condition comes from the requirement to **send exactly one message**. In problems without a requirement forbidding auxiliary calls, do not add `verifyNoMoreInteractions(...)` out of habit, as it can make tests brittle under refactoring.

Mockito also provides `ArgumentCaptor` to capture arguments for deeper inspection and `when(...).thenReturn(...)` to stub methods with return values. These APIs are convenient when many tests coordinate multiple dependencies, but they do not change the principle: define the **behavior to prove** first, then choose how to simulate dependencies.

## 7. Common Mistakes When Writing Your Own Mock

**1. The SUT instantiates the real dependency itself.** If `OrderConfirmationService` calls `new SmtpSender()` directly inside `confirmPaidOrder(...)`, tests cannot inject a mock via constructor as shown in the example. Extract dependencies behind a clearly scoped interface and use constructor injection.

**2. Only recording calls without verifying.** `actualCalls.add(...)` by itself will never fail a test. You need an assertion or `verify()` after executing the SUT; do not rely on reading logs or `System.out.println(...)`.

**3. Setting expectations without running the SUT.** A mock does not produce business behavior. The test must invoke the real method on `OrderConfirmationService`, and then verify that the interaction occurred.

**4. Calling the mock method directly instead of calling the SUT.** Calling `sender.sendConfirmation(...)` in the Act phase only proves the mock records calls; it does not prove `OrderConfirmationService` works.

**5. Verifying implementation details outside the contract.** Do not bind tests to the call order of multiple helper methods when the requirement only cares about one final outcome. Verify send count, arguments, and non-sending state only when they are genuine behavioral guarantees.

**6. Mocking too many simple objects.** Value objects like `OrderId` and `Money` or pure calculation classes should be used directly whenever possible. Creating interfaces or mocks just to replace every class makes tests longer and harder to read.

**7. Writing an overly complex shared mock.** If a helper grows flags, branches, and rules simulating an entire email system, the test double itself becomes code that needs testing. Keep it limited to the data and interactions needed for the current scenario; switch to Mockito or a simple fake when appropriate.

## 8. Practice Exercises

1. **Input validation check:** Add test `missingEmailFailsWithoutSendingConfirmation()`. Pass email `" "`, assert `IllegalArgumentException`, and verify the mock recorded no calls.
2. **Seeing a red test:** In `paidOrderSendsExactlyOneConfirmation`, change the expectation to `"other@example.com"` while keeping the arguments passed to the SUT unchanged. Read the mismatch message between `expectedCalls` and `actualCalls`, then fix it back.
3. **Policy check:** Given that an order only sends confirmation after payment, pass `paid = false` and deliberately configure the mock to expect a send. The test must fail, showing the expectation contradicts the rule. Restore the empty expectation and rerun.
4. **Switching to Mockito:** Replace `ManualConfirmationSenderMock` with `mock(ConfirmationSender.class)`, using `verify(...)` for the paid branch and `verifyNoInteractions(...)` for the unpaid branch. Compare the line count against the manual approach.

### Pre-Completion Checklist

- Does the SUT receive `ConfirmationSender` from outside, or is it creating a real sender internally?
- Does each test create a fresh mock and set expectations matching its scenario?
- Does the test execute the **real business method** before calling `verify()`?
- Do assertions check the contract (once / right data / not sent) rather than internal details?
- Does the mock avoid any real SMTP, database, or HTTP connections?

**Key takeaway:** A manual mock is a Java object that replaces a dependency and can store **expectations** and **actual calls** so unit tests can verify interactions. When dependencies are passed into the SUT via constructor, we can verify business behavior without real infrastructure. Grasping this mechanism helps you use Mockito purposefully and avoid tests that break when internal structure changes.

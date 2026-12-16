# `doNothing` and When to Declare It Explicitly

> **Exceptions and `void` Methods — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> When writing Java unit tests with Mockito, we often use `when(...).thenReturn(...)` to stub methods with a return value. For `void` methods, that syntax does not apply. Mockito provides the `doNothing`, `doThrow`, and `doAnswer` API family to control calls that return no data. This lesson focuses on **when `doNothing()` is genuinely needed**, how to avoid spy side effects, and how to combine assertions, argument matchers, `verify`, and `ArgumentCaptor` without making tests overly dependent on implementation details.

## 1. Understand the Default Before Writing `doNothing`

Suppose the application's notification port has the contract:

```java
interface NotificationPort {
    void send(String recipient, String subject);
}
```

When we create a **regular Mockito mock**:

```java
NotificationPort notifications = mock(NotificationPort.class);

notifications.send("lan@example.com", "Order confirmed");

verify(notifications).send("lan@example.com", "Order confirmed");
```

Calling `send(...)` **does not send a real notification**, and the test can still `verify(...)` the call. The reason: for an unstubbed `void` method on a regular mock, Mockito's default answer is **to do nothing and complete normally**. Mockito still records the interaction for verification.

Therefore, in this situation:

```java
doNothing().when(notifications)
        .send("lan@example.com", "Order confirmed");
```

is **explicitly declaring behavior that is already the default**. It is valid, but usually unnecessary and makes setup longer. Beginners should distinguish three things:

| Action | API | Nature |
| --- | --- | --- |
| Create a test replacement | `mock(NotificationPort.class)` | Isolates the real dependency; by default `void` has no side effects. |
| Set up behavior | `doNothing().when(mock).send(...)` | Tells matching `void` calls to finish without executing behavior. |
| Check that it was called | `verify(mock).send(...)` | Confirms the interaction occurred; **not** stubbing. |

**Key point:** `doNothing()` does not confirm that the SUT called the method. If the business contract requires sending a notification, the test still needs to observe the outcome or `verify` the meaningful interaction. Conversely, not every `void` call is worth verifying: prioritize boundary effects such as sending emails, recording events, or charging payments.

## 2. Why `when(...).thenReturn(...)` Does Not Work for `void`

The following syntax **does not compile in Java**:

```java
// WRONG: cannot pass a void expression into when(...).
// when(notifications.send("lan@example.com", "Hello"))
//         .thenReturn(...);
```

`send(...)` has return type `void`: it produces no value to pass to `Mockito.when(T methodCall)`. Therefore, Mockito provides the `doX(...).when(mock).voidMethod(...)` syntax family:

```java
doNothing().when(notifications).send("lan@example.com", "Hello");

doThrow(new IllegalStateException("mail service unavailable"))
        .when(notifications).send("lan@example.com", "Hello");

doAnswer(invocation -> {
    String recipient = invocation.getArgument(0, String.class);
    // Handle test response, then finish like a void method.
    return null;
}).when(notifications).send(anyString(), anyString());
```

In the illustration, `doNothing`, `doThrow`, and `doAnswer` belong to `org.mockito.Mockito`, while `anyString` belongs to `org.mockito.ArgumentMatchers`. With `doAnswer`, the lambda must return a value for `Answer<?>`; for `void` methods, it normally returns `null`. Do not confuse `doReturn(value)` as a solution for `void`: a `void` method has no valid return value to stub with `doReturn`.

## 3. When Does `doNothing()` Have Practical Value?

| Scenario | Is `doNothing` needed? | Reason |
| --- | --- | --- |
| Unstubbed `void` interface mock | **No** | Default behavior already does nothing. |
| Want to ensure a `void` call does not run for real on a **spy** | **May be needed** | Spies call the real method by default; `doNothing` suppresses side effects of matching calls. |
| Want first call to do nothing, second call to throw | **Yes**, in a stub chain | `doNothing().doThrow(...).when(mock)...` describes consecutive responses. |
| Trying to model a protocol where `void` calls change behavior | **Maybe** | A `doNothing`/`doThrow`/`doAnswer` chain clarifies per-call scenarios. |
| Want to ensure `send(...)` was called | **Does not replace `verify`** | `doNothing` only configures the response; `verify` asserts the interaction. |
| Want to ensure no send call happens on invalid input | **No** | Use `verify(..., never())` or `verifyNoInteractions(...)` after calling the SUT. |

Writing explicit `doNothing` on a mock can highlight a step in a lesson or a response sequence, but in real code do not sprinkle it on every `void` method. With `MockitoExtension` and strict stubbing, an explicit stub that is **never used** can even be flagged as redundant setup.

## 4. Complete JUnit 5 + Mockito Example: Outcome First, Interactions Second

We test `OrderDispatchService`: the service validates the recipient email, asks the notification port to send a notification, records an audit event, and returns a receipt. Both dependencies have `void` methods, while **the SUT is the real object**.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderDispatchServiceTest {

    interface NotificationPort {
        void send(String recipient, String subject);
    }

    interface DispatchAudit {
        void record(String orderId);
    }

    static final class DispatchReceipt {
        private final String orderId;
        private final boolean sent;

        DispatchReceipt(String orderId, boolean sent) {
            this.orderId = orderId;
            this.sent = sent;
        }

        String orderId() { return orderId; }
        boolean sent() { return sent; }
    }

    static final class OrderDispatchService {
        private final NotificationPort notifications;
        private final DispatchAudit audit;

        OrderDispatchService(NotificationPort notifications,
                             DispatchAudit audit) {
            this.notifications = notifications;
            this.audit = audit;
        }

        DispatchReceipt dispatch(String orderId, String recipient) {
            if (recipient == null || recipient.isBlank()) {
                throw new IllegalArgumentException("recipient required");
            }

            notifications.send(recipient, "Order " + orderId);
            audit.record(orderId);
            return new DispatchReceipt(orderId, true);
        }
    }

    @Mock NotificationPort notifications;
    @Mock DispatchAudit audit;

    private OrderDispatchService sut;

    @BeforeEach
    void setUp() {
        sut = new OrderDispatchService(notifications, audit);
    }

    @Test
    void sendsNotificationAndRecordsEvent() {
        // Arrange: NO doNothing needed for the two void methods on mocks.

        // Act: run real SUT logic.
        DispatchReceipt receipt =
                sut.dispatch("ORD-42", "lan@example.com");

        // Assert: check observable outcome first.
        assertEquals("ORD-42", receipt.orderId());
        assertEquals(true, receipt.sent());

        // Verify: both effects across dependency boundaries are business requirements.
        verify(notifications).send("lan@example.com", "Order ORD-42");
        verify(audit).record("ORD-42");
    }

    @Test
    void rejectsBlankEmailWithoutSendingNotification() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.dispatch("ORD-43", " ")
        );

        assertEquals("recipient required", error.getMessage());
        verifyNoInteractions(notifications, audit);
    }

    @Test
    void notificationFailureDoesNotRecordSentAudit() {
        // A void call can be stubbed to throw an exception.
        doThrow(new IllegalStateException("mail service unavailable"))
                .when(notifications)
                .send("lan@example.com", "Order ORD-44");

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.dispatch("ORD-44", "lan@example.com")
        );

        assertEquals("mail service unavailable", error.getMessage());
        verify(notifications).send("lan@example.com", "Order ORD-44");
        verifyNoInteractions(audit);
    }
}
```

The example uses `String.isBlank()`, so it requires **Java 11+**; older Java projects can check blank strings another way. `@ExtendWith(MockitoExtension.class)` requires a `mockito-junit-jupiter` integration library compatible with Mockito and JUnit Jupiter; mocks are initialized fresh for each test run.

The three scenarios clearly show:

1. **Success:** `doNothing` is not declared, because `void` on a mock does not execute side effects anyway. The service still builds the right receipt and calls are recorded for verification.
2. **Invalid input:** `assertThrows` checks the error outcome first; `verifyNoInteractions` ensures no sending or recording occurs when the email is blank.
3. **Dependency failure:** `doThrow` causes the mock to throw an exception when called. The test checks that the exception propagates out and the audit is **not** recorded after sending fails.

What needs to be proved is **business outcomes and effects**. If the service later changes how it formats the subject while still honoring the contract, consider checking only the subject content that the business guarantees; do not verify every internal helper.

## 5. The Most Important Case: `doNothing` on a Spy

**A spy differs from a regular mock:** for an unstubbed method, a spy normally executes the **real method**. That can mutate state, send requests, write files, or trigger unwanted side effects in tests.

Example of an audit store with real state:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.doNothing;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;

import java.util.ArrayList;
import java.util.List;

class InMemoryAudit {
    private final List<String> ids = new ArrayList<>();

    void record(String id) {
        ids.add(id);
    }

    List<String> entries() {
        return List.copyOf(ids);
    }
}

InMemoryAudit auditSpy = spy(new InMemoryAudit());

doNothing().when(auditSpy).record("ORD-42");

auditSpy.record("ORD-42");

assertTrue(auditSpy.entries().isEmpty()); // Real record does NOT run.
verify(auditSpy).record("ORD-42");       // Mockito STILL records the call.
```

This is a snippet demonstrating spy usage, placed inside a test method or an appropriate fixture; import `org.mockito.Mockito` accordingly if using qualified names. If you remove `doNothing()`, the real `record` method adds `"ORD-42"` to the list. **For a spy, `doNothing` actually changes behavior**, whereas on a regular mock it usually just restates what is already the default.

You should not use `spy` on the SUT just to prevent an internal method from running. If a real method performs I/O or mutates global state, a more sustainable approach is to **extract that dependency behind an interface**, then inject a mock/fake into the SUT. Use `doNothing` on a spy when you genuinely need to control part of a legacy object's behavior whose dependencies cannot yet be separated.

### Why is `doNothing().when(spy)` safer than `when(spy.voidMethod())`?

`when(spy.voidMethod())` is **syntactically invalid in Java** because the method returns no value. `doNothing().when(spy).voidMethod()` is the form needed to stub `void` and prevent the real call. For methods with a return value on a spy, when you want to avoid calling the real method during stubbing, `doReturn(value).when(spy).method()` is normally used.

## 6. Explicit Consecutive Calls: `doNothing().doThrow(...)`

Suppose a `void` client accepts the first send, but fails on the second call. Here `doNothing` represents **the first call's response in a sequence**:

```java
NotificationPort notifications = mock(NotificationPort.class);

doNothing()
        .doThrow(new IllegalStateException("second send failed"))
        .when(notifications)
        .send("lan@example.com", "Reminder");

notifications.send("lan@example.com", "Reminder"); // Call 1: normal.

IllegalStateException error = assertThrows(
        IllegalStateException.class,
        () -> notifications.send("lan@example.com", "Reminder")
);

assertEquals("second send failed", error.getMessage());
verify(notifications, times(2)).send("lan@example.com", "Reminder");
```

The snippet above illustrates the **consecutive stubbing mechanism**; it needs imports for `Mockito.mock`, `Mockito.doNothing`, `Mockito.verify`, `Mockito.times`, `Assertions.assertThrows`, and `Assertions.assertEquals`. `NotificationPort` is the interface declared in the earlier example. With a response chain, Mockito uses responses per matching call; after exhausting the chain, **the last response continues to be used** (here, throwing the exception).

In real business unit tests, execute the **SUT** calling the port multiple times and then assert the SUT's state or exception. Do not stop at calling the mock directly and proving Mockito works. A reliable retry test needs an explicit retry requirement; do not model call counts just because current code happens to call twice.

Another sequence can allow the first attempt to fail and the next to succeed:

```java
doThrow(new IllegalStateException("temporary error"))
        .doNothing()
        .when(notifications)
        .send("lan@example.com", "Reminder");
```

This fits if the SUT is designed to catch temporary errors and retry. When testing, check the outcome of the retry mechanism and the number of dependency contacts **according to the contract**, rather than checking every implementation helper.

## 7. `doAnswer` vs. `doNothing`: When Must You Process the Call?

`doNothing` produces no data or side effects. When you need to create a **test response based on arguments**, Mockito has `doAnswer(...)`:

```java
List<String> recordedRecipients = new ArrayList<>();

doAnswer(invocation -> {
    String recipient = invocation.getArgument(0, String.class);
    recordedRecipients.add(recipient);
    return null; // The stubbed method is void.
}).when(notifications).send(anyString(), anyString());
```

`recordedRecipients` is a local test structure; the snippet needs `java.util.List`, `java.util.ArrayList`, `Mockito.doAnswer`, and `ArgumentMatchers.anyString`. After the **SUT** executes, the test can assert the recipients recorded in the list. However, if you only want to inspect **the arguments passed by the SUT**, `verify` with `ArgumentCaptor` is usually more concise:

```java
ArgumentCaptor<String> recipientCaptor =
        ArgumentCaptor.forClass(String.class);
ArgumentCaptor<String> subjectCaptor =
        ArgumentCaptor.forClass(String.class);

verify(notifications).send(
        recipientCaptor.capture(),
        subjectCaptor.capture()
);

assertEquals("lan@example.com", recipientCaptor.getValue());
assertEquals("Order ORD-42", subjectCaptor.getValue());
```

In the snippet, import `org.mockito.ArgumentCaptor`. When verification has multiple parameters and uses matchers like `eq(...)`, `anyString()`, or `argThat(...)`, remember to use matchers for **all parameters in the same call**. A captor is helpful when a complex DTO is constructed by the SUT itself, whereas two simple `String` parameters may only need `verify(notifications).send(expectedRecipient, expectedSubject)`.

Do not use `doAnswer` to simulate too much real logic inside a mock. If a fake becomes complex, review the dependency boundary and use an independent fake with clear data; do not duplicate the SUT's algorithm inside a test double.

## 8. `doThrow` with `void`: Checked and Unchecked Exceptions

When testing a failure branch, `doThrow` is generally more appropriate than `doNothing`:

```java
doThrow(new IllegalStateException("service unavailable"))
        .when(notifications)
        .send("lan@example.com", "Order ORD-44");
```

`IllegalStateException` is an **unchecked exception**, so the method does not need to declare `throws`. For **checked exceptions**, Java and Mockito rules still apply: the stubbed method must declare the corresponding checked exception type (or a valid supertype). For example:

```java
interface FileSink {
    void write(String content) throws IOException;
}

@Test
void rejectsWhenFileWriteFails() throws IOException {
    FileSink sink = mock(FileSink.class);

    doThrow(new IOException("disk unavailable"))
            .when(sink).write("payload");

    IOException error = assertThrows(IOException.class,
            () -> sink.write("payload"));

    assertEquals("disk unavailable", error.getMessage());
}
```

The example needs imports for `java.io.IOException`, `org.junit.jupiter.api.Test`, `Assertions.assertThrows`, `Assertions.assertEquals`, `Mockito.mock`, and `Mockito.doThrow`. The test method signature has `throws IOException` because the `sink.write(...)` expression during stub setup is still checked by Java for checked exceptions at **compile time**, even though Mockito does not run the real implementation.

You cannot legitimately force a method **not declaring** a checked exception to throw an arbitrary checked error via Mockito alone. If a test is blocked by signature limits, choose an exception fitting the contract or test through an adapter with a clear error contract.

## 9. Common Misconceptions That Cause Wrong or Brittle Tests

| Misconception | Why it is wrong | Better practice |
| --- | --- | --- |
| "Every `void` mock needs `doNothing` so it won't run for real." | Regular mocks already skip unstubbed `void` methods by default. | Declare only with a purpose, such as on a spy or in a response chain. |
| "`doNothing` proves `send` was called." | Stubbing is not verification. | Call the SUT, assert results, and verify effects if the business requires it. |
| "Use `when(voidMethod()).thenReturn(...)`." | Java has no `void` value to pass to `when`. | Use `doNothing`, `doThrow`, or `doAnswer` with `when(mock).voidMethod(...)`. |
| "Spies also skip `void` calls automatically." | Spies usually call the real method if unstubbed. | Stub deliberately or inject a mock across an interface boundary. |
| "`doNothing` on a mock lets you skip testing the error branch." | A call might be missing or have wrong arguments while the stub still exists. | Use `assertThrows`/state assertions and `verify` boundaries when needed. |
| "You can use `doNothing()` for value-returning methods." | `doNothing()` only applies to `void` methods; Mockito errors if misused. | For value-returning methods, use `when(...).thenReturn(...)` or `doReturn(...)`. |
| "`verifyNoMoreInteractions(...)` is needed on all mocks." | Locking down all internal calls makes tests break on valid refactoring. | Only verify meaningful boundaries/interactions, counts, and order when truly needed. |

### Note on strict stubbing

With `MockitoExtension`, strict stubbing can detect `UnnecessaryStubbingException` if you declare `doNothing` and the test **never calls** the matching method. For example, an input validation test rejects a blank email before using `NotificationPort`: putting `doNothing` in `@BeforeEach` for all tests creates redundant setup. **Let each test declare only the stubs it needs**, and do not use `lenient()` broadly to mask setup issues.

Mocks should also be created fresh per test; avoid shared static mocks that leak stubbing and invocation history. With `MockedStatic` or `MockedConstruction`, use `try-with-resources` to close the scope properly. These tools address cases where code is hard to decouple, not as a substitute for dependency injection design.

## 10. Practical Workflow When Facing `void` Methods

1. **Determine whether the object is a mock or a spy.** A regular mock already does not run real `void`; a spy can.
2. **Identify the SUT's contract.** Does it need to return data, mutate state, or call an external-effect port?
3. **Instantiate the real SUT and isolate dependencies.** Inject mocks or fakes through interfaces; do not mock the logic under test itself.
4. **Stub only when needed to create a scenario.** Normally `doNothing` is unnecessary for a `void` mock; use `doThrow` to simulate errors and `doNothing` on a spy when side effects must be blocked.
5. **Act through the public method of the SUT.** Do not call the mock yourself and treat that as a business test.
6. **Assert results, state, or exceptions first.** Use `assertEquals`, `assertThrows`, or read fake state if appropriate.
7. **Verify important interactions afterward.** Check whether sent or not sent, count if needed, and business arguments; use `ArgumentCaptor` for complex DTOs.
8. **Review from a refactoring perspective.** If the implementation changes while preserving the contract, the test should still pass.

## 11. Self-Check Knowledge Questions

**1. A `NotificationPort` created with `mock(...)` has `void send(...)`. With no stub set, what will calling `send(...)` do?**  
On a regular mock, the call finishes normally without sending for real. Mockito still records the invocation for `verify`.

**2. Why is `doNothing().when(mock).send(...)` usually redundant while `doNothing().when(spy).send(...)` may be needed?**  
An unstubbed `void` mock already does nothing; a spy by default can run the real method, causing side effects that need blocking.

**3. Using `doNothing()` without calling the SUT — does the test prove a notification was sent?**  
No. `doNothing` only sets up the response. You must execute the SUT and confirm the outcome or the call via `verify`.

**4. To make the first `void` call succeed and the second call throw an error, what do you use?**  
Use `doNothing().doThrow(exception).when(mock).voidMethod(...)`, then test the SUT's behavior across two calls.

**5. What should a test passing an invalid email assert?**  
Assert the validation error or rejection result; if the contract requires not sending, verify the sending port was never called, e.g., `verifyNoInteractions(notifications)`.

**6. Can you use `doThrow(new IOException(...))` with a `void send(...)` that does not declare `throws IOException`?**  
No, under the method's checked exception contract; Mockito checks exception validity. Use an appropriate exception type or update the abstraction if the business genuinely has checked errors.

**7. If you only need to inspect the `subject` argument of a `send` call, should you use `doAnswer` or `ArgumentCaptor`?**  
Usually use `verify` with `ArgumentCaptor` or direct expected arguments. `doAnswer` fits when you need to execute custom answer logic at the moment the mock receives the call.

**Key takeaway:** A `void` method on a **regular mock already does nothing by default**; `doNothing` is most useful for **blocking the real method of a spy** or creating an **intentional response sequence**. Use `doThrow` to simulate errors, `doAnswer` when a call needs custom processing, and always distinguish **stubbing** from **verification**. A good test asserts business outcomes first, then checks the cross-boundary interactions that truly matter.

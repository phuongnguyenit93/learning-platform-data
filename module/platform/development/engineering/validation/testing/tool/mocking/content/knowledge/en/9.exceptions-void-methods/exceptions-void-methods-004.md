# `doThrow` for `void` Methods

## 1. When a Method Returns No Value Yet Can Still Fail

In Java applications, many actions only produce **external effects** rather than returning data: sending an email, writing an audit log, pushing a message to a queue, deleting a file, or updating a record. They are typically declared with a `void` return type:

~~~java
interface MailSender {
    void send(String recipient, String body);
}
~~~

When unit testing a service that depends on `MailSender`, we need to simulate both scenarios: sending succeeds and sending fails. A regular Mockito mock **does nothing** when an unstubbed `void` method is called. To simulate a failure, use:

~~~java
doThrow(new IllegalStateException("SMTP unavailable"))
        .when(mailSender)
        .send("user@example.com", "Order confirmed");
~~~

Thus, when the class under test calls `mailSender.send(...)` with the exact matching arguments, the mock **throws an exception** instead of performing a real email send.

This lesson belongs to the **Exceptions and `void` Methods** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, focusing on using test doubles and Mockito in Java unit tests. After this lesson, you will:

- Write the `doThrow(...).when(mock).voidMethod(...)` syntax properly.
- Understand why `when(...).thenThrow(...)` cannot be used directly for `void` methods.
- Create failure conditions to test **how the real class reacts**: catching errors, falling back, or propagating exceptions.
- Distinguish `doThrow`, `doNothing`, `thenThrow`, `assertThrows`, and `verify`.
- Handle checked/unchecked exceptions and matchers when declaring stubbing.
- Verify important interactions while avoiding over-testing details that make tests brittle during refactoring.

## 2. Syntax and Meaning of Each Part

Common form:

~~~java
doThrow(exception)
        .when(mock)
        .voidMethod(arguments);
~~~

Where:

| Part | Responsibility |
| --- | --- |
| `doThrow(exception)` | Specifies the behavior of throwing an exception when a matching call occurs |
| `.when(mock)` | Selects the mock or spy managed by Mockito to configure |
| `.voidMethod(arguments)` | Specifies the method and argument set used to match the stubbing |
| Exception | Represents the dependency failure to produce in order to exercise a branch of the SUT |

Concrete example:

~~~java
MailSender sender = mock(MailSender.class);

doThrow(new MailTemporarilyUnavailableException("SMTP timeout"))
        .when(sender)
        .send("buyer@example.com", "Your order is ready");
~~~

**Declaring stubbing is not executing business behavior.** Mockito records the rule on the mock; only when a matching call to `sender.send(...)` occurs afterward is the exception thrown. The real service is responsible for deciding how to handle that exception.

### 2.1. Why can't `when(...).thenThrow(...)` be used for `void`?

The following does not compile:

~~~java
// WRONG: send(...) returns void, so it cannot be used as an expression.
when(sender.send("buyer@example.com", "Hello"))
        .thenThrow(new IllegalStateException("Unavailable"));
~~~

`when(...)` requires a method expression that has a value; a `void` call provides no value to pass into `when`. The **`doThrow(...).when(mock).method(...)`** API family solves this situation.

For methods **with a return value**, `thenThrow` remains appropriate:

~~~java
interface PaymentGateway {
    String charge(String customerId);
}

// payments is a mock of PaymentGateway.
when(payments.charge("CUS-01"))
        .thenThrow(new IllegalStateException("Payment unavailable"));
~~~

Mockito can also use `doThrow` with value-returning methods, especially when configuring a spy, but for regular mocks, `when(...).thenThrow(...)` expresses the intent more clearly.

### 2.2. Default behavior of `void` on a mock

~~~java
MailSender sender = mock(MailSender.class);

sender.send("buyer@example.com", "Hello");
// Performs no real send, and throws no error if unstubbed.
~~~

This is the default behavior of a **pure mock**. Therefore, you do not need to write `doNothing()` to represent a simple successful call. `doNothing()` is useful when you want to describe a **sequence of different outcomes across calls** or override behavior on a **spy**.

You must distinguish a mock from a spy: an unstubbed method on a **spy** can execute the real implementation and cause side effects.

## 3. Practical Context: Sending Confirmations and a Fallback Queue

Suppose a service sends confirmations to customers. If SMTP temporarily fails, the system forwards the request to a queue for later processing. If another error occurs, the service does not treat it as a temporary failure.

Business rules:

1. Recipient and body must not be blank.
2. On successful send, return status `SENT`; do not push to the queue.
3. If `MailSender.send(...)` throws `MailTemporarilyUnavailableException`, the service calls `RetryQueue.enqueue(request)` and returns `QUEUED`.
4. If `MailSender` throws an exception **not eligible for retry**, the service propagates the exception out and does not enqueue.
5. If enqueueing also fails, that error must be reported out; the service must not report a false success.

~~~mermaid
flowchart TD
    A["NotificationService.dispatch(request)"] --> B{"Valid request?"}
    B -- "No" --> C["IllegalArgumentException"]
    B -- "Yes" --> D["MailSender.send(...) — void"]
    D --> E{"Send result"}
    E -- "Success" --> F["Return SENT"]
    E -- "Temporary failure" --> G["RetryQueue.enqueue(request) — void"]
    G --> H{"Enqueued successfully?"}
    H -- "Yes" --> I["Return QUEUED"]
    H -- "No" --> J["Propagate queue error"]
    E -- "Other error" --> K["Propagate error, do not enqueue"]
~~~

In unit tests, both `MailSender` and `RetryQueue` are mocked because they represent external effects. We **do not mock** `NotificationService`: that is the logic that needs to run for real.

### 3.1. The Java class to test

Save to `src/main/java/com/example/notification/NotificationService.java`:

~~~java
package com.example.notification;

import java.util.Objects;

public final class NotificationService {
    private final MailSender mailSender;
    private final RetryQueue retryQueue;

    public NotificationService(
            MailSender mailSender,
            RetryQueue retryQueue) {
        this.mailSender = Objects.requireNonNull(mailSender);
        this.retryQueue = Objects.requireNonNull(retryQueue);
    }

    public DispatchResult dispatch(NotificationRequest request) {
        Objects.requireNonNull(request, "request");

        if (request.recipient() == null
                || request.recipient().isBlank()
                || request.body() == null
                || request.body().isBlank()) {
            throw new IllegalArgumentException(
                    "Recipient and body are required");
        }

        try {
            mailSender.send(request.recipient(), request.body());
            return DispatchResult.SENT;
        } catch (MailTemporarilyUnavailableException ex) {
            retryQueue.enqueue(request);
            return DispatchResult.QUEUED;
        }
    }
}

record NotificationRequest(String recipient, String body) {}

enum DispatchResult {
    SENT, QUEUED
}

interface MailSender {
    void send(String recipient, String body);
}

interface RetryQueue {
    void enqueue(NotificationRequest request);
}

final class MailTemporarilyUnavailableException
        extends RuntimeException {

    MailTemporarilyUnavailableException(String message) {
        super(message);
    }
}
~~~

**Key point:** a `void` method can signal success by **returning normally** or failure by **throwing an exception**. In `NotificationService`, the `catch` branch only catches `MailTemporarilyUnavailableException`, so other error types propagate outward automatically.

This is an example illustrating a unit test boundary. A real system needs to address queue reliability, idempotency, duplicate messages, and delivery receipts; a mock does not prove that real email or a real queue works.

## 4. JUnit Jupiter and Mockito Project Configuration

The example uses Java 17 or higher, JUnit Jupiter, and the `mockito-junit-jupiter` module. With Gradle Groovy DSL:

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

The versions are **pinned configuration examples**, not information about the latest releases. `MockitoExtension` creates mocks according to the JUnit lifecycle and helps manage stubbing; `useJUnitPlatform()` lets Gradle discover JUnit Jupiter.

File layout:

~~~text
src/
├── main/java/com/example/notification/
│   └── NotificationService.java
└── test/java/com/example/notification/
    └── NotificationServiceTest.java
~~~

Run the test class using Gradle Wrapper:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.notification.NotificationServiceTest"
~~~

~~~bash
# macOS/Linux
./gradlew test --tests 'com.example.notification.NotificationServiceTest'
~~~

## 5. Complete Test Suite with doThrow

Create `src/test/java/com/example/notification/NotificationServiceTest.java`:

~~~java
package com.example.notification;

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
class NotificationServiceTest {
    @Mock MailSender mailSender;
    @Mock RetryQueue retryQueue;

    private NotificationService service;

    @BeforeEach
    void setUp() {
        service = new NotificationService(mailSender, retryQueue);
    }

    @Test
    void sendsMessageWithoutQueueingWhenMailWorks() {
        NotificationRequest request = new NotificationRequest(
                "buyer@example.com", "Order confirmed");

        // No stub needed: void on a mock does nothing by default.
        DispatchResult result = service.dispatch(request);

        assertEquals(DispatchResult.SENT, result);
        verify(mailSender).send(
                "buyer@example.com", "Order confirmed");
        verifyNoInteractions(retryQueue);
    }

    @Test
    void queuesMessageWhenMailFailsTemporarily() {
        NotificationRequest request = new NotificationRequest(
                "buyer@example.com", "Order confirmed");

        doThrow(new MailTemporarilyUnavailableException("SMTP timeout"))
                .when(mailSender)
                .send("buyer@example.com", "Order confirmed");

        DispatchResult result = service.dispatch(request);

        assertEquals(DispatchResult.QUEUED, result);
        verify(mailSender).send(
                "buyer@example.com", "Order confirmed");
        verify(retryQueue).enqueue(request);
    }

    @Test
    void propagatesUnexpectedMailFailureWithoutQueueing() {
        NotificationRequest request = new NotificationRequest(
                "buyer@example.com", "Order confirmed");

        doThrow(new IllegalStateException("Invalid SMTP configuration"))
                .when(mailSender)
                .send("buyer@example.com", "Order confirmed");

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.dispatch(request));

        assertEquals("Invalid SMTP configuration", error.getMessage());
        verify(mailSender).send(
                "buyer@example.com", "Order confirmed");
        verifyNoInteractions(retryQueue);
    }

    @Test
    void propagatesQueueFailureAfterTemporaryMailFailure() {
        NotificationRequest request = new NotificationRequest(
                "buyer@example.com", "Order confirmed");

        doThrow(new MailTemporarilyUnavailableException("SMTP timeout"))
                .when(mailSender)
                .send("buyer@example.com", "Order confirmed");

        doThrow(new IllegalStateException("Retry queue unavailable"))
                .when(retryQueue)
                .enqueue(request);

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.dispatch(request));

        assertEquals("Retry queue unavailable", error.getMessage());
        verify(mailSender).send(
                "buyer@example.com", "Order confirmed");
        verify(retryQueue).enqueue(request);
    }

    @Test
    void rejectsInvalidInputBeforeCallingDependencies() {
        NotificationRequest request = new NotificationRequest(
                "  ", "Order confirmed");

        assertThrows(
                IllegalArgumentException.class,
                () -> service.dispatch(request));

        verifyNoInteractions(mailSender, retryQueue);
    }
}
~~~

The tests above do not need `when(...)` because both dependencies have `void` methods. The mock's default success response is used automatically; only error scenarios need `doThrow` declared.

### 5.1. Reading the temporary-failure test in Arrange – Act – Assert

**Arrange:**

~~~java
doThrow(new MailTemporarilyUnavailableException("SMTP timeout"))
        .when(mailSender)
        .send("buyer@example.com", "Order confirmed");
~~~

This line declares: "If the real service calls that exact email-sending method with the two specified arguments, the mock throws a temporary failure."

**Act:**

~~~java
DispatchResult result = service.dispatch(request);
~~~

At this point the real `NotificationService` executes: calls the mail sender, catches the temporary failure, calls the retry queue, and returns `QUEUED`.

**Assert:**

~~~java
assertEquals(DispatchResult.QUEUED, result);
verify(retryQueue).enqueue(request);
~~~

The assertion checks the **business status**; `verify` checks the **boundary effect** that the service is responsible for requesting. If you only write `doThrow(...)` without calling the SUT, no business behavior is tested.

### 5.2. Why do unhandled errors need assertThrows?

When `MailSender` throws `IllegalStateException` instead of `MailTemporarilyUnavailableException`, the SUT does not catch that error type. `assertThrows` confirms the SUT's real error propagation path:

~~~java
IllegalStateException ex = assertThrows(
        IllegalStateException.class,
        () -> service.dispatch(request));
assertEquals("Invalid SMTP configuration", ex.getMessage());
~~~

`assertThrows` must **wrap the call to the SUT**, not just call the mock directly. Calling the mock directly only proves that the stubbing threw an error; it does not test how the service handles it.

### 5.3. Why doesn't a successful send need doNothing?

With the `MailSender` mock, `send(...)` is `void` so it has no action by default. The success test only needs to call the service, assert `SENT`, and verify the send request. Writing `doNothing().when(mailSender).send(...)` in this case usually adds no value.

## 6. `doThrow` Syntax with an Exception Instance vs. Class

Mockito has two common declaration forms:

~~~java
// Create an instance with an explicit message.
doThrow(new IllegalStateException("SMTP unavailable"))
        .when(mailSender)
        .send("buyer@example.com", "Order confirmed");
~~~

~~~java
// Mockito creates the exception from the specified class.
doThrow(IllegalStateException.class)
        .when(mailSender)
        .send("buyer@example.com", "Order confirmed");
~~~

When the test needs to check the error's message or specific properties, passing an **instance** is the clearer choice. With the **class** form, do not write assertions depending on the identity or message of the Mockito-created instance.

Do not assume that `doThrow` "only throws once". If the same matching call occurs multiple times, a stubbing consisting only of `doThrow(exception)` continues throwing that exception on subsequent calls, unless another configuration replaces it.

## 7. Combining doNothing and doThrow for Consecutive Calls

There are cases where a test wants to simulate a system sending successfully the first time but failing on the second attempt. For `void` methods, use:

~~~java
import static org.mockito.Mockito.doNothing;
import static org.mockito.Mockito.doThrow;

doNothing()
        .doThrow(new MailTemporarilyUnavailableException("Next send failed"))
        .when(mailSender)
        .send("buyer@example.com", "Order confirmed");
~~~

When the same matching call occurs:

| Call # | Behavior from Mockito |
| --- | --- |
| 1 | `doNothing()`: returns normally |
| 2 | `doThrow(...)`: throws `MailTemporarilyUnavailableException` |
| 3 and subsequent calls | Continues throwing the **last exception** |

A complete test added to `NotificationServiceTest`:

~~~java
@Test
void queuesOnlyTheSecondDispatchWhenMailFailsOnSecondCall() {
    NotificationRequest request = new NotificationRequest(
            "buyer@example.com", "Order confirmed");

    doNothing()
            .doThrow(new MailTemporarilyUnavailableException(
                    "Second attempt failed"))
            .when(mailSender)
            .send(request.recipient(), request.body());

    assertEquals(DispatchResult.SENT, service.dispatch(request));
    assertEquals(DispatchResult.QUEUED, service.dispatch(request));

    verify(mailSender, org.mockito.Mockito.times(2))
            .send(request.recipient(), request.body());
    verify(retryQueue).enqueue(request);
}
~~~

**Note:** this test intentionally calls `dispatch` twice to demonstrate sequential stubbing. In real business logic, if "resending" a message risks causing duplicate deliveries, idempotency rules must be added. Do not use a `doNothing().doThrow(...)` chain just to match the current internal call count when that count is not part of the contract.

### 7.1. Reversing the order: fail then recover

~~~java
doThrow(new MailTemporarilyUnavailableException("First send failed"))
        .doNothing()
        .when(mailSender)
        .send("buyer@example.com", "Order confirmed");
~~~

The first call throws an error, and from the second call onward it returns normally. If the service is called twice in the same test, the results can be `QUEUED` then `SENT`; responses are consumed only when **the exact stubbed argument set** matches the real call.

### 7.2. Multiple consecutive errors

~~~java
doThrow(
        new MailTemporarilyUnavailableException("Timeout 1"),
        new MailTemporarilyUnavailableException("Timeout 2"))
        .when(mailSender)
        .send("buyer@example.com", "Order confirmed");
~~~

The first call throws the first error, the second call throws the second error, and from the third call onward it continues throwing the second error. Mockito **repeats the last behavior**; it does not loop back to the beginning of the chain and does not automatically return normally after "running out" of exceptions.

## 8. doThrow and Checked Exceptions in Java

Java distinguishes **unchecked exceptions** (typically `RuntimeException`) from **checked exceptions** (such as `IOException`). In `MailSender.send(...)` above, the interface does not declare `throws IOException`. Therefore you must not simulate a checked exception arbitrarily:

~~~java
// MailSender.send(...) does NOT declare throws IOException.
// Stubbing this checked exception is invalid under Mockito's contract.
doThrow(new java.io.IOException("Disk full"))
        .when(mailSender)
        .send("buyer@example.com", "Order confirmed");
~~~

Mockito validates the checked exception against the method signature and may report `MockitoException` during configuration. Do not think that because `doThrow` accepts an exception, Java/Mockito ignore the `throws` contract.

When the real interface **does** declare a checked exception, you can stub that type:

~~~java
interface FileAuditWriter {
    void append(String line) throws java.io.IOException;
}
~~~

Valid test example:

~~~java
@Test
void simulatesCheckedException(@Mock FileAuditWriter writer)
        throws java.io.IOException {

    doThrow(new java.io.IOException("Disk full"))
            .when(writer)
            .append("Order created");

    java.io.IOException error = assertThrows(
            java.io.IOException.class,
            () -> writer.append("Order created"));

    assertEquals("Disk full", error.getMessage());
}
~~~

This is a **syntax illustration**: it verifies that the mock was configured properly. To write a valuable business unit test, pass `writer` into a real service, call the service, and assert how the service reacts to `IOException`. The test method declares `throws IOException` because the call to `writer.append(...)` in the configuration expression is still subject to the Java compiler's exception-checking rules.

## 9. Argument Matchers with doThrow

In `doThrow(...).when(mock).method(args)`, Mockito also applies argument-matching rules just like `when(...).thenReturn(...)`.

**Exact arguments** fit when recipient and message body are part of the contract you want to test:

~~~java
doThrow(new MailTemporarilyUnavailableException("SMTP timeout"))
        .when(mailSender)
        .send("buyer@example.com", "Order confirmed");
~~~

If the check focuses on failing when sending to a recipient without caring about the exact body, you can use a matcher:

~~~java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;

doThrow(new MailTemporarilyUnavailableException("SMTP timeout"))
        .when(mailSender)
        .send(eq("buyer@example.com"), anyString());
~~~

A `send` call with the specified recipient address and a non-null string body will match. **Once a matcher is used for one parameter of a call, the remaining parameters must also use matchers**, so use `eq(...)` instead of a raw string for the address.

Avoid overly broad configurations like:

~~~java
doThrow(new MailTemporarilyUnavailableException("SMTP timeout"))
        .when(mailSender)
        .send(anyString(), anyString());
~~~

when the **recipient address and message body** themselves are what the test must protect. Broad matchers can hide bugs that send to the wrong recipient, making a test pass despite wrong business data.

## 10. doThrow on a Spy: Configuring Without Calling the Real Method

A **spy** differs from a pure mock in that unstubbed methods usually execute the real implementation. This deserves special attention with `void` methods that have side effects.

Suppose a fake mail sender simply records messages in memory:

~~~java
import java.util.ArrayList;
import java.util.List;

final class InMemoryMailSender implements MailSender {
    final List<String> sent = new ArrayList<>();

    @Override
    public void send(String recipient, String body) {
        sent.add(recipient + ":" + body);
    }
}
~~~

If you truly need to observe part of the real behavior and simulate a failure on a spy:

~~~java
InMemoryMailSender senderSpy =
        org.mockito.Mockito.spy(new InMemoryMailSender());

doThrow(new MailTemporarilyUnavailableException("Simulated failure"))
        .when(senderSpy)
        .send("buyer@example.com", "Order confirmed");

// The doThrow configuration above does NOT add an item to senderSpy.sent.
assertEquals(0, senderSpy.sent.size());

assertThrows(
        MailTemporarilyUnavailableException.class,
        () -> senderSpy.send(
                "buyer@example.com", "Order confirmed"));

assertEquals(0, senderSpy.sent.size());
~~~

The `doThrow(...).when(spy).voidMethod(...)` syntax configures the method without performing the real call during stubbing; when a matching call occurs, it throws the exception and also does not run the real method body. An **unmatched** call on the spy can still execute the real method.

You should not spy on a real SMTP client just to simulate errors: that carries the risk of unintended I/O. In unit tests for `NotificationService`, mocking `MailSender` is usually simpler.

## 11. verify, assertThrows, and ArgumentCaptor: Testing Just Enough

Stubbing only **creates the condition** for the SUT to enter the desired branch. A test is meaningful when it runs the real SUT and checks the outcome.

| Question to verify | How to do it | Business meaning |
| --- | --- | --- |
| Did the service forward the message to the queue when SMTP failed temporarily? | `verify(retryQueue).enqueue(request)` | Fallback effect must occur |
| Which status did the service return? | `assertEquals(QUEUED, result)` | Public outcome of the service |
| Did non-retryable errors propagate out? | `assertThrows(..., () -> service.dispatch(request))` | Error-handling policy |
| When data is invalid, did it avoid calling dependencies? | `verifyNoInteractions(...)` | Early exit avoiding side effects |
| What actual data was sent to the queue? | `ArgumentCaptor<NotificationRequest>` | Inspect payload constructed inside the SUT |

If the service constructs the request itself before enqueueing, a captor is useful:

~~~java
org.mockito.ArgumentCaptor<NotificationRequest> requestCaptor =
        org.mockito.ArgumentCaptor.forClass(NotificationRequest.class);

verify(retryQueue).enqueue(requestCaptor.capture());

NotificationRequest enqueued = requestCaptor.getValue();
assertEquals("buyer@example.com", enqueued.recipient());
assertEquals("Order confirmed", enqueued.body());
~~~

In the `NotificationService` example, the SUT passes the input `request` directly into the queue, so `verify(retryQueue).enqueue(request)` is sufficient; a captor can make the test longer without adding value.

Only check the **call count** when the count is part of the contract. For example, if the business requirement is "each failed event must be enqueued exactly once", `verify(retryQueue).enqueue(request)` verifies once by default. There is no need to add `verifyNoMoreInteractions(...)` on every mock: that easily ties the test to unimportant implementation details.

If ensuring order is truly critical, Mockito has `InOrder`, but many business tests only need to verify the outcome and effects without reconstructing the entire internal call order.

## 12. Common Mistakes and How to Fix Them

| Symptom | Cause | How to fix |
| --- | --- | --- |
| `when(sender.send(...))` fails to compile | `send` returns `void` | Use `doThrow(...).when(sender).send(...)` |
| Test passes even without stubbing an error | `void` mock does nothing by default; test only checks success branch | Add `doThrow` with exact arguments, run SUT, and assert the error branch |
| `doThrow` does not trigger | Actual call has different arguments or stubbed mock is not used by SUT | Compare arguments, instances, and constructor injection |
| Test fails because it gets `SENT` instead of `QUEUED` | Stub did not match; mail sender succeeded by default | Stub the right recipient/body; do not widen matchers to mask errors |
| `MockitoException` when stubbing `IOException` | Method does not permit that checked exception | Use an appropriate exception type or update the real contract if needed |
| `UnnecessaryStubbingException` | Stubbed an error, but test branch did not call the mock | Only stub behavior the test uses; avoid blanket `lenient()` |
| `InvalidUseOfMatchersException` | Mixed matchers and raw arguments in one call | Use `eq(...)` for fixed arguments |
| Test only asserts error directly from the mock | Has not tested how the SUT handles the exception | Wrap the service call with `assertThrows` |
| Spy causes unintended side effects | Unstubbed method executes real code | Prefer a mock or fake; use `doThrow`/`doNothing` deliberately on a spy |
| `doNothing` appears in every test | Repeats default behavior of a `void` mock | Remove redundant stubbing; keep only for sequences or spies |
| Test breaks on refactoring | Verifies every call, order, and count not in the contract | Assert state and a few truly important interactions |

### 12.1. Avoid confusing "dependency exception" with "SUT exception"

When the `MailSender` mock throws `MailTemporarilyUnavailableException`, the SUT **may catch the error** and return `QUEUED`. Any test expecting `assertThrows(MailTemporarilyUnavailableException.class, () -> service.dispatch(request))` in that situation has the **wrong contract** because the error has already been handled.

Conversely, when the mock throws `IllegalStateException`, the SUT does not catch that type; `assertThrows` is the right expectation.

The error-handling policy lives in the **real SUT code**. `doThrow` merely sets up the input condition for that policy.

### 12.2. Do not use doThrow to "prove" integration works

A mock does not open a real SMTP connection or message queue. A test with `doThrow` proves the service handled the simulated situation according to the written rules. Separate integration or contract tests are needed to verify that the client actually throws the right exception type when the server fails, the serializer works, the queue receives messages, and disconnection scenarios behave properly.

## 13. Practice Exercises

### Exercise 1 — Temporary failure branch

In `NotificationServiceTest`, change the message body to `"Shipping confirmed"`. Declare `doThrow` for that exact address and body, run the SUT, and assert `QUEUED`. Prove that `RetryQueue.enqueue` receives the right request.

### Exercise 2 — Non-retryable branch

Make `MailSender.send` throw `SecurityException("Blocked recipient")`. Write `assertThrows` on `service.dispatch(request)` and verify that `RetryQueue` is not called. Explain why the service should not blindly treat all exceptions as temporary network errors.

### Exercise 3 — Queue failure

Stub a temporary failure on the mail sender and `IllegalStateException` on `RetryQueue.enqueue`. Write a test confirming the queue error propagates outward; explain why returning `QUEUED` when `enqueue` fails would be wrong.

### Exercise 4 — Two consecutive calls

Use `doNothing().doThrow(...)` on `MailSender.send`, then call `dispatch` twice in **the same test**. Predict `SENT` then `QUEUED`, and verify the send and enqueue counts. Try calling a third time to observe the last response repeating.

### Exercise 5 — doThrow and matchers

Replace the exact-argument stubbing with `send(eq("buyer@example.com"), anyString())`. Explain the benefit and the risk if the SUT accidentally sends the wrong body. Fix the matcher or use exact verification when the body is part of the contract.

### Exercise 6 — Checked exception

Design `AuditWriter.append(String) throws IOException` and an `AuditService` responsible for handling file-write errors. Write a test mocking the writer with `doThrow(new IOException("Disk full"))`; verify the SUT handles it according to a clear policy. Explain why you cannot arbitrarily stub a checked exception on a method that does not declare `throws`.

### Exercise 7 — Spy and side effects

Create `InMemoryMailSender` holding a list of sent messages. Use a spy and `doThrow` for a specific call; verify that the stubbing operation does not add a message to the list. Compare with the behavior when calling an argument set that **does not match** the stub.

## 14. End-of-Lesson Checklist

- [ ] Use the exact syntax `doThrow(exception).when(mock).voidMethod(args)`.
- [ ] Explain why `when(voidCall()).thenThrow(...)` does not compile.
- [ ] Understand that `void` methods on a mock do nothing by default.
- [ ] Write a test where the SUT catches a temporary error and calls the fallback queue.
- [ ] Write a test where the SUT propagates other exceptions outward using `assertThrows`.
- [ ] Understand `doNothing().doThrow(...)` and that Mockito repeats the last response.
- [ ] Distinguish checked/unchecked exceptions matching the method signature.
- [ ] Know how to use `eq` and matchers consistently when a method has multiple parameters.
- [ ] Know how to use `verify` for meaningful interactions while avoiding coupling to internal details.
- [ ] Do not mistake a passing mock test for verified integration with real email/queues.

**Key takeaway:** `doThrow` helps you produce a controlled error at a **`void` dependency boundary**, so you can run and test the SUT's real exception-handling logic. The quality of a test lies in deliberately chosen assertions and business interactions, not in the number of mocks or `verify` calls.

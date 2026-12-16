# Sequences of Success, Failure, and Recovery Behaviors

## Learning Objectives

In practice, a dependency does not always return the same outcome: the first attempt to send a notification may fail due to a dropped connection, while the next succeeds; a monitoring service may be up, temporarily down, and then recover. When writing Java unit tests, we need to control **sequences of outcomes across consecutive calls** without relying on a real network, wait times, or luck.

In the **Exceptions and `void` Methods** chapter of the test double and Mockito practice module, you will learn how to:

- Stub **multiple consecutive behaviors** of a mock using `thenReturn`, `thenThrow`, `doThrow`, and `doNothing`.
- Simulate success -> failure -> recovery and failure -> retry -> success.
- Write JUnit 5 tests checking the number of attempts, successful outcome, and exception when retries are exhausted.
- Distinguish **value-returning calls** from **`void` calls**, especially when throwing checked exceptions.
- Use `verify(times(...))`, argument matchers, and `ArgumentCaptor` appropriately, avoiding tying tests to details outside the contract.

## 1. What Does a "Behavior Sequence" Mean in Mockito?

For **a single method call** on a mock, Mockito can return a value or throw an exception as configured. For **multiple consecutive calls to the same method with arguments matching the stubbing**, Mockito can provide answers one after another in order:

```text
Call #1   → returns "UP"          (success)
Call #2   → throws IOException    (temporary failure)
Call #3   → returns "UP"          (recovery)
```

This technique is called **consecutive stubbing**. Answers are consumed according to the **actual order of calls matching the stub**, not based on time or any separate SUT lifecycle.

An important note: **Mockito does not implement retry or recovery itself**. It only makes the fake dependency respond according to a script. The real code under test (SUT) must decide whether to retry, stop, propagate the error, or report success.

| Need | Common API | Suitable target |
|---|---|---|
| Return multiple values | `when(mock.read()).thenReturn(a, b, c)` | Value-returning method |
| Value then exception then value | `when(mock.read()).thenReturn(a).thenThrow(error).thenReturn(c)` | Value-returning method |
| First `void` call throws, next succeeds | `doThrow(error).doNothing().when(mock).send(...)` | `void` method |
| Two failures then one `void` success | `doThrow(e1).doThrow(e2).doNothing().when(mock).send(...)` | `void` method |
| Verify bounded retries | `verify(mock, times(n)).send(...)` | Mock/spy, when attempt count is part of the contract |

**Default behavior at the end of the sequence:** after exhausting the configured answers, Mockito continues using the **last answer** for subsequent calls. Therefore, `thenReturn("A", "B")` does not mean the third call automatically wraps back to `"A"`; it continues returning `"B"`. Likewise, a sequence ending with `thenThrow(error)` continues throwing that error on later matching calls. Tests should verify the retry limit so they do not accidentally depend on this behavior.

## 2. Value-Returning Example: Healthy -> Failure -> Recovery

Suppose `HealthProbe` reads the status of a system and can throw `IOException`. The `HealthStatusService` class returns `"DEGRADED"` if the current read fails.

**Application code (Java 17+):**

```java
import java.io.IOException;
import java.util.Objects;

interface HealthProbe {
    String readStatus() throws IOException;
}

final class HealthStatusService {
    private final HealthProbe probe;

    HealthStatusService(HealthProbe probe) {
        this.probe = Objects.requireNonNull(probe);
    }

    String currentStatus() {
        try {
            return probe.readStatus();
        } catch (IOException error) {
            return "DEGRADED";
        }
    }
}
```

Here, **recovery** simply means a *subsequent* read returns normal healthy status. The SUT does not store previous error state and does not automatically re-probe; the test must call `currentStatus()` again.

**JUnit 5 + Mockito:**

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.io.IOException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class HealthStatusServiceTest {
    @Mock HealthProbe probe;

    @Test
    void reportsRecoveryAfterTemporaryFailure() throws IOException {
        when(probe.readStatus())
            .thenReturn("UP")
            .thenThrow(new IOException("temporary disconnect"))
            .thenReturn("UP");

        HealthStatusService service = new HealthStatusService(probe);

        assertEquals("UP", service.currentStatus());
        assertEquals("DEGRADED", service.currentStatus());
        assertEquals("UP", service.currentStatus());
        verify(probe, times(3)).readStatus();
    }
}
```

Each assertion checks the **output of the SUT**, not merely confirming that the mock was called. `verify(..., times(3))` provides additional evidence that the SUT actually called `probe` three times.

### Why does the test declare `throws IOException`?

On the line `when(probe.readStatus())`, Java still sees the `readStatus() throws IOException` signature and requires the test method to catch or declare the checked exception, even though `probe` is only a mock. Similarly, `verify(probe, times(3)).readStatus()` is also a call under the Java signature.

Mockito allows `thenThrow(new IOException(...))` here because `readStatus()` **declares `throws IOException`**. If the method did not declare a compatible checked exception, Mockito would reject stubbing that exception type. With unchecked exceptions such as `IllegalStateException`, the checked exception rule does not apply; however, the chosen error type must still make sense for the application contract.

### Common pitfalls

Do not write three separate tests, each calling `currentStatus()` once and expecting the call in the second test to "continue" the sequence from the first test. Each test should have an independent fixture and mock so that test execution order does not affect results. **The entire state sequence being observed must live inside the same test**, or be verified by separate tests with explicit setup for each state.

## 3. `void` Methods: Temporary Failure Then Success

For methods returning `void`, Java does not accept `when(mock.send(...)).thenThrow(...)` because the expression `send(...)` has no return value. Mockito provides the `doThrow(...)`, `doNothing()` API family to simulate behavior sequences for `void`.

Let's use a message-sending port:

```java
import java.io.IOException;

interface MessageSender {
    void send(String recipient, String body) throws IOException;
}
```

The `throws IOException` contract indicates that sending can fail due to I/O. The mock will **not send real messages**; the test only controls when it throws an error or completes normally.

Example of stubbing a two-call sequence, without an SUT yet:

```java
import static org.mockito.Mockito.doNothing;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;

import java.io.IOException;

MessageSender sender = mock(MessageSender.class);
doThrow(new IOException("network offline"))
    .doNothing()
    .when(sender).send("an@example.com", "READY");
```

The **first** call with those exact two arguments throws `IOException`. The **second** call with the same arguments completes normally. `doNothing()` is the default behavior of a `void` method on a **pure mock**, yet writing it in the **stubbing chain** is necessary to explicitly express that the second attempt must transition from failure to success.

There is no need for `Thread.sleep(...)`, repeated trial runs, or a network connection to produce a reproducible temporary failure.

## 4. Real SUT: Retrying Up to Three Times

Build a `NotificationService` with a simple contract:

1. Email and body must not be blank.
2. If sending succeeds, return the **number of attempts made**.
3. If sending throws `IOException`, retry up to `maxAttempts` times.
4. When attempts are exhausted, throw `DeliveryFailedException` and keep the last I/O exception as `cause`.

**Application code:**

```java
import java.io.IOException;
import java.util.Objects;

final class DeliveryFailedException extends RuntimeException {
    DeliveryFailedException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class NotificationService {
    private final MessageSender sender;
    private final int maxAttempts;

    NotificationService(MessageSender sender, int maxAttempts) {
        this.sender = Objects.requireNonNull(sender);
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be positive");
        }
        this.maxAttempts = maxAttempts;
    }

    int sendWithRetry(String recipient, String body) {
        if (recipient == null || recipient.isBlank()
                || body == null || body.isBlank()) {
            throw new IllegalArgumentException("recipient and body are required");
        }

        IOException lastFailure = null;
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                sender.send(recipient, body);
                return attempt;
            } catch (IOException failure) {
                lastFailure = failure;
            }
        }
        throw new DeliveryFailedException(
            "Delivery failed after " + maxAttempts + " attempts",
            lastFailure
        );
    }
}
```

The example focuses on **attempt count**, so it intentionally omits backoff, schedulers, or delays. In a real application, retry also requires determining which errors are retryable, time limits, and whether the operation is **idempotent**: a request that reached the other side before its response was lost could cause a retry to create a duplicate operation. That must be designed at the appropriate layer; the unit tests here only prove the attempt-limit logic when receiving `IOException`.

## 5. Testing the First-Attempt Success Path

On a `MessageSender` mock, an unstubbed `void` method **does nothing**. That is convenient for simulating a successful send:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import java.io.IOException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class NotificationSuccessTest {
    @Mock MessageSender sender;

    @Test
    void returnsOneWhenFirstAttemptSucceeds() throws IOException {
        NotificationService service = new NotificationService(sender, 3);

        int attempts = service.sendWithRetry("an@example.com", "READY");

        assertEquals(1, attempts);
        verify(sender).send("an@example.com", "READY");
    }
}
```

There is no `doNothing()` in this test because a `void` mock already completes normally. `assertEquals(1, attempts)` confirms the business decision; `verify(sender).send(...)` indicates there was exactly one matching call (`verify` checks `times(1)` by default).

Pitfall to avoid: a test that only runs `verify(sender).send(...)` without checking the attempt count returned by the service can miss bugs in the result counting/recording logic.

## 6. Testing First-Attempt Failure and Second-Attempt Recovery

This is the most important test for retry: the first send fails, and the second send succeeds.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doNothing;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import java.io.IOException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class NotificationRecoveryTest {
    @Mock MessageSender sender;

    @Test
    void retriesOnceAfterIoFailure() throws IOException {
        doThrow(new IOException("temporary network issue"))
            .doNothing()
            .when(sender).send("an@example.com", "READY");
        NotificationService service = new NotificationService(sender, 3);

        int attempts = service.sendWithRetry("an@example.com", "READY");

        assertEquals(2, attempts);
        verify(sender, times(2)).send("an@example.com", "READY");
    }

    @Test
    void succeedsOnThirdAttempt() throws IOException {
        doThrow(new IOException("first failure"))
            .doThrow(new IOException("second failure"))
            .doNothing()
            .when(sender).send("an@example.com", "READY");
        NotificationService service = new NotificationService(sender, 3);

        assertEquals(3, service.sendWithRetry("an@example.com", "READY"));
        verify(sender, times(3)).send("an@example.com", "READY");
    }
}
```

The tests use **the exact same single mock instance** within each test and three scripted method calls. Consecutive stubbing does not create three different mocks. `times(2)` and `times(3)` are meaningful here because **the retry count limit** is `NotificationService`'s contract.

## 7. Testing Final Failure: No Infinite Retries

If all three send attempts fail, the service must stop at the third attempt and wrap the last `IOException`:

```java
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import java.io.IOException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class NotificationFailureTest {
    @Mock MessageSender sender;

    @Test
    void stopsAfterThreeFailuresAndKeepsLastCause() throws IOException {
        IOException first = new IOException("failure #1");
        IOException second = new IOException("failure #2");
        IOException last = new IOException("failure #3");
        doThrow(first)
            .doThrow(second)
            .doThrow(last)
            .when(sender).send("an@example.com", "READY");
        NotificationService service = new NotificationService(sender, 3);

        DeliveryFailedException error = assertThrows(
            DeliveryFailedException.class,
            () -> service.sendWithRetry("an@example.com", "READY")
        );

        assertSame(last, error.getCause());
        verify(sender, times(3)).send("an@example.com", "READY");
    }
}
```

`assertThrows` shows that the SUT chose the right error type after exhausting attempts. `assertSame(last, error.getCause())` confirms **preserving the last cause**; `times(3)` guards the limit to prevent accidentally introducing an infinite retry loop.

If you only stub once with `doThrow(new IOException(...)).when(sender).send(...)`, that error repeats on subsequent attempts: the test can still prove the retry limit, but it **cannot** distinguish the causes of individual attempts. Use a chain of distinct exceptions when you want to verify the last cause clearly.

## 8. Non-Retryable Path: Validate Before Calling the Dependency

Not every error should be retried. With invalid input data, the service must reject immediately and **not call** the sender:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;

class NotificationValidationTest {
    @Test
    void rejectsBlankRecipientWithoutCallingSender() {
        MessageSender sender = mock(MessageSender.class);
        NotificationService service = new NotificationService(sender, 3);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.sendWithRetry(" ", "READY")
        );
        verifyNoInteractions(sender);
    }
}
```

Here `verifyNoInteractions(sender)` protects a **business boundary**: do not send notifications for an invalid email. Avoid stubbing I/O errors in validation tests because the SUT must stop before calling the dependency; Mockito's strict stubbing can warn about unused redundant stubs.

## 9. `doThrow` or `thenThrow`: Choosing by Method Signature

| Scenario | How to write | Points to remember |
|---|---|---|
| Value-returning method, success first then failure | `when(probe.readStatus()).thenReturn("UP").thenThrow(new IOException())` | Used for non-`void` methods |
| `void` method, failure first then success | `doThrow(new IOException()).doNothing().when(sender).send(...)` | Cannot place `void` inside `when(...)` |
| `void` method, always fails | `doThrow(new IOException()).when(sender).send(...)` | After the last answer, the error continues to be thrown |
| `void` method on mock, succeeds immediately | No stub | `void` mocks perform no action by default |
| Method on a **spy** where real call must be avoided in arrange | `doReturn`, `doThrow`, `doNothing` family as appropriate | `when(spy.method())` may run real code during stubbing |

If `MessageSender.send(...)` **does not declare** `throws IOException`, configuring `doThrow(new IOException(...))` is an **invalid checked exception** and Mockito rejects it, even if the Java syntax of `doThrow` looks valid. When you want to test errors under a contract without checked exceptions, choose a meaningful unchecked exception type or revise the API design if I/O errors truly need to be exposed.

In the `verify(sender).send(...)` examples, tests often declare `throws IOException` because **the Java compiler still enforces the `send` signature**, even though `sender` is a mock. When calling the SUT inside `assertThrows(..., () -> ...)`, JUnit's lambda can throw exceptions without forcing the test method to add `throws` solely because of the call inside the lambda.

## 10. When Can a Long Sequence Make Tests Hard to Read?

Consecutive stubbing is suitable when **the sequence of multiple calls genuinely affects business behavior**. However, if a test chains a dozen reads, writes, and retries just to check one small detail, it becomes hard to understand and brittle during refactoring.

Principles that keep tests stable:

1. **Each test states one clear scenario:** immediate success, failure then recovery, or failure exhausting attempts. Use test names that describe the outcome.
2. **Keep retry counts small and explicit:** e.g., `maxAttempts = 3`; do not use `Thread.sleep` to produce failures or orchestrate results.
3. **Verify order only when order is the contract:** for the same method and same arguments, `times(n)` is usually enough. `InOrder` is useful when a payment charge must precede a notification, not for every helper.
4. **Do not use `reset(mock)` to simulate recovery:** resetting erases both stubbing and interaction history, unlike a dependency failing and then working again. Use an answer sequence or create a fresh fixture in another test.
5. **Be careful with argument matchers:** a stub for `send("an@example.com", "READY")` does not apply when the SUT passes different arguments. When business-significant, use `eq(...)` to enforce the exact ID/body; do not use `anyString()` so broadly that it masks passing wrong data.
6. **Check output/state first:** `assertEquals(2, attempts)` protects retry behavior; only `verify` necessary counts and arguments. Avoid `verifyNoMoreInteractions` in every test if requirements do not forbid additional interactions.

If the SUT constructs arguments dynamically and all retry attempts must use the exact same body, `ArgumentCaptor` can inspect **all** arguments across attempts:

```java
// Place inside a test that performed two send() calls, with throws IOException.
ArgumentCaptor<String> bodies = ArgumentCaptor.forClass(String.class);
verify(sender, times(2))
    .send(eq("an@example.com"), bodies.capture());
assertEquals(List.of("READY", "READY"), bodies.getAllValues());
```

With the code fragment above, import `org.mockito.ArgumentCaptor`, `java.util.List`, `org.mockito.ArgumentMatchers.eq`, and the corresponding assertion/verify methods. Use `ArgumentCaptor` when arguments are complex or constructed inside the SUT; in this simple example, `verify(sender, times(2)).send("an@example.com", "READY")` already expresses the requirement with less code.

### Note on retries in real systems

Not every `IOException` is safely retryable. Permanent errors such as invalid data or permission violations must be handled under a separate contract. For operations with side effects (sending email, charging money, creating orders), design an **idempotency key** or deduplication mechanism because an attempt might succeed on the remote side while the response is lost. If there is backoff/jitter, inject a clock, scheduler, or delay policy so unit tests control time; never make tests sleep for real.

## 11. Self-Check Knowledge Questions

**Scenario A:** `when(probe.readStatus()).thenReturn("UP").thenThrow(new IOException()).thenReturn("UP")` is called four times with the same matching call. What is the fourth result?

**Answer:** `"UP"`, because after exhausting the sequence, Mockito continues using the last answer.

**Scenario B:** You want `void send(...)` to fail once and then succeed, so you write `when(sender.send(...)).thenThrow(...)`. What is the problem?

**Answer:** A `void` method returns no value, so it cannot be used as the argument to `when`. Write `doThrow(error).doNothing().when(sender).send(...)`.

**Scenario C:** A test already asserts sending succeeded after two attempts, without bounding the call count. What bug could slip through?

**Answer:** The SUT could call the sender additional unnecessary times; if the retry limit belongs to the contract, add `verify(sender, times(2)).send(...)`.

**Scenario D:** A test mocks three I/O errors and observes `DeliveryFailedException`. How do you prove the SUT preserved the last error?

**Answer:** Keep a reference to the third exception and run `assertSame(last, error.getCause())`; also verify `times(3)`.

**Scenario E:** Should you slow down a retry test with `Thread.sleep` to simulate dropping a connection and recovering?

**Answer:** No. Configure a sequence of answers on the mock to test deterministic logic. If backoff needs testing, extract the wait policy or scheduler into a controllable dependency.

### Key Takeaways

- **Consecutive stubbing** gives a mock different responses in the **order of matching calls**, while **the real SUT** decides whether to retry and recover.
- For value-returning methods, use `thenReturn` / `thenThrow` chains; for `void` methods, use `doThrow` / `doNothing`.
- Checked exceptions when stubbing must **match the method's `throws` contract**.
- Retry tests should prove the **outcome**, **attempt count**, and **last cause** when exhausted; do not verify every internal step unnecessarily.
- Only use `ArgumentCaptor`, `InOrder`, or strict matchers when they protect the contract. Avoid `reset(mock)`, real-time waiting, and order-dependent tests.
- In production, consider idempotency, retryable error types, and backoff; unit tests can isolate all of these factors with appropriate test doubles.

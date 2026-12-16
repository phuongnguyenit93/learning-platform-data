# times, never, atLeast, and atMost

## 1. What Does Interaction Verification Check?

When writing Java unit tests with Mockito, there are two common kinds of questions:

- **Is the result correct?** For instance, does the method return `SENT` after successfully sending a notification?
- **What did the class under test ask its dependency to do?** For instance, was the notification gateway called once, or was the fallback queue not called when delivery succeeded?

The second question belongs to **interaction verification**. With Mockito, we use `verify(...)` and invocation-count verification modes, typically:

~~~java
verify(gateway, times(2)).send(notice);
verify(queue, never()).enqueue(notice);
verify(gateway, atLeast(2)).send(notice);
verify(gateway, atMost(3)).send(notice);
~~~

These statements **do not trigger calls** to dependencies. They inspect the calls that the mock **received earlier**, after the real method of the class under test (*system under test*, **SUT**) ran.

This lesson belongs to the **Interaction Verification** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, where we practice using test doubles and Mockito to isolate dependencies in Java unit tests, from stubbing and argument matchers to `verify` and `ArgumentCaptor`. The focus is on verifying invocation counts **just enough** to protect the business contract while avoiding tests that break easily during refactoring.

After this lesson, you will be able to:

1. Explain accurately the difference between `times(n)`, `never()`, `atLeast(n)`, and `atMost(n)`.
2. Distinguish `verify(mock).method(...)` from `verify(mock, times(1)).method(...)`.
3. Know when to verify **not called**, when an upper bound is needed, and when an exact count is needed.
4. Combine verification with `when`, `doThrow`, matchers, and `ArgumentCaptor` in the same scenario.
5. Recognize overly detailed interaction assertions and replace them with appropriate business-outcome checks.

## 2. General Syntax of verify and Counting Modes

A verification statement has the form:

~~~java
verify(mock, verificationMode).method(arguments);
~~~

Where:

- `mock`: a test double created by Mockito and used by the SUT.
- `verificationMode`: a rule on the count, such as `times(2)` or `atMost(3)`.
- `method(arguments)`: the **method and arguments to match**, which can use concrete values or argument matchers.

For example, with an interface:

~~~java
interface NotificationGateway {
    void send(DeliveryNotice notice);
}
~~~

After the SUT runs, the test can write:

~~~java
verify(gateway, times(2)).send(notice);
~~~

This command says: "The mock `gateway` must have received **exactly two calls** to `send` with arguments matching `notice`."

### 2.1. Basic Modes

| Mode | Condition for verification to succeed | Example |
| --- | --- | --- |
| `times(n)` | **Exactly n** matching calls | `verify(gateway, times(2)).send(notice)` |
| `never()` | **0** matching calls | `verify(queue, never()).enqueue(notice)` |
| `atLeast(n)` | **n or more** matching calls | `verify(gateway, atLeast(2)).send(notice)` |
| `atMost(n)` | **No more than n** matching calls | `verify(gateway, atMost(3)).send(notice)` |

There are shorthand forms:

~~~java
verify(gateway).send(notice);                  // Default times(1)
verify(gateway, times(1)).send(notice);        // Equivalent
verify(gateway, times(0)).send(notice);        // Equivalent to never()
verify(gateway, atLeastOnce()).send(notice);   // Equivalent to atLeast(1)
verify(gateway, atMostOnce()).send(notice);    // Equivalent to atMost(1)
~~~

These forms may differ in nuance of expression, but their counting rules are equivalent. In real tests, choose the statement that clearly expresses intent: `never()` is usually easier to read than `times(0)` when guarding a forbidden action.

### 2.2. Comparing Outcomes by Actual Count

Suppose the mock received `send(notice)` the exact number of times in the first column:

| Matching call count | `times(2)` | `never()` | `atLeast(2)` | `atMost(3)` |
| ---: | :---: | :---: | :---: | :---: |
| 0 | Fail | Pass | Fail | Pass |
| 1 | Fail | Fail | Fail | Pass |
| 2 | Pass | Fail | Pass | Pass |
| 3 | Fail | Fail | Pass | Pass |
| 4 | Fail | Fail | Pass | Fail |

**Common point of confusion:** `atMost(3)` still **passes when there are 0 calls**. It is only an upper bound; if the business requires performing the action at least once, an additional check is needed. Conversely, `atLeast(2)` still passes if the mock is called 100 times; it does not enforce an upper limit.

## 3. Choosing a Mode Based on the Business Contract

A counting mode should not be chosen merely because you observe how many times the current implementation happens to call a method. Start from the rule that needs to be protected:

| Business requirement | Appropriate check | Reason |
| --- | --- | --- |
| Send a notification once when everything succeeds | `verify(gateway).send(notice)` | Exactly once is part of the contract |
| When sending succeeds, do not enqueue the notification | `verify(queue, never()).enqueue(notice)` | Unnecessary queueing could cause duplicate sends |
| After a temporary error, at least one more attempt must occur | `verify(gateway, atLeast(2)).send(notice)` | Must prove the service retries |
| Must not exceed three attempts in a single send | `verify(gateway, atMost(3)).send(notice)` | Caps load and external side effects |
| Must use all three attempts before moving to dead-letter | `verify(gateway, times(3)).send(notice)` | Both lower and upper bounds matter |
| Invalid request must not call any dependency | `verifyNoInteractions(gateway, queue, audit)` | No interactions are permitted |

When **exactly n times** is required, `times(n)` is usually clearer than combining `atLeast(n)` and `atMost(n)`. Separate bounds fit when only one side is meaningful, or when a test is teaching how they behave.

## 4. End-to-End Example: Notification Delivery Service with Retry

Suppose a service sends order notifications through an external gateway. When the gateway temporarily fails, the service retries within a configured limit. If all attempts fail, the service moves the notification to a fallback queue.

**Business rules:**

1. Recipient and message must not be blank, and `maxAttempts` must be greater than 0.
2. If the gateway sends the notification successfully, stop immediately and return `SENT`.
3. Each time the gateway throws `TemporaryDeliveryException`, the service records a failure with the attempt number.
4. If attempt budget remains, the service calls the gateway again.
5. After **exhausting** `maxAttempts` calls that all fail with temporary errors, the notification is pushed to the dead-letter queue and `QUEUED` is returned.
6. Errors other than `TemporaryDeliveryException` are not automatically retried; the exception is propagated.

~~~mermaid
flowchart TD
    A["sendWithRetry(request, maxAttempts)"] --> B{"Valid data?"}
    B -- "No" --> C["IllegalArgumentException"]
    B -- "Yes" --> D["NotificationGateway.send(request)"]
    D --> E{"Call returns normally?"}
    E -- "Yes" --> F["Return SENT, stop"]
    E -- "Throws TemporaryDeliveryException" --> G["FailureAudit.recordFailure"]
    G --> H{"Attempts remaining?"}
    H -- "Yes" --> D
    H -- "No" --> I["DeadLetterQueue.enqueue"]
    I --> J["Return QUEUED"]
    E -- "Other error" --> K["Propagate error"]
~~~

The unit test will use **mocks** of `NotificationGateway`, `FailureAudit`, and `DeadLetterQueue`. These dependencies represent I/O or effects outside the test's scope. We keep the **real DeliveryService** to test the retry logic.

### 4.1. Java Implementation

Create the file `src/main/java/com/example/delivery/DeliveryService.java`:

~~~java
package com.example.delivery;

import java.util.Objects;

public final class DeliveryService {
    private final NotificationGateway gateway;
    private final FailureAudit audit;
    private final DeadLetterQueue deadLetters;

    public DeliveryService(
            NotificationGateway gateway,
            FailureAudit audit,
            DeadLetterQueue deadLetters) {
        this.gateway = Objects.requireNonNull(gateway);
        this.audit = Objects.requireNonNull(audit);
        this.deadLetters = Objects.requireNonNull(deadLetters);
    }

    public DeliveryStatus sendWithRetry(
            DeliveryNotice notice, int maxAttempts) {

        Objects.requireNonNull(notice, "notice");
        if (notice.recipient() == null
                || notice.recipient().isBlank()
                || notice.message() == null
                || notice.message().isBlank()
                || maxAttempts <= 0) {
            throw new IllegalArgumentException("Invalid delivery request");
        }

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                gateway.send(notice);
                return DeliveryStatus.SENT;
            } catch (TemporaryDeliveryException ex) {
                audit.recordFailure(notice, attempt);
            }
        }

        deadLetters.enqueue(notice);
        return DeliveryStatus.QUEUED;
    }
}

record DeliveryNotice(String recipient, String message) {}

enum DeliveryStatus {
    SENT, QUEUED
}

interface NotificationGateway {
    void send(DeliveryNotice notice);
}

interface FailureAudit {
    void recordFailure(DeliveryNotice notice, int attempt);
}

interface DeadLetterQueue {
    void enqueue(DeliveryNotice notice);
}

final class TemporaryDeliveryException extends RuntimeException {
    TemporaryDeliveryException(String message) {
        super(message);
    }
}
~~~

In this example, `maxAttempts = 3` means **at most three total calls**, including the first attempt. There are no waits, backoff, or real networking, so unit tests can run fast and deterministically.

**Limitations of the example:** production may need timeouts, jitter, idempotency, handling of audit and dead-letter queue errors, and deduplication mechanisms. Mock-based tests do not replace integration testing with real gateways and queues.

## 5. Testing with JUnit Jupiter and MockitoExtension

The following examples use Java 17 or later, JUnit Jupiter, and Mockito. Minimal Gradle Groovy DSL configuration:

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

The versions are a fixed example set for practice, not intended as a claim of being the latest releases.

Create the file `src/test/java/com/example/delivery/DeliveryServiceTest.java`:

~~~java
package com.example.delivery;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.atMost;
import static org.mockito.Mockito.doNothing;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class DeliveryServiceTest {
    @Mock NotificationGateway gateway;
    @Mock FailureAudit audit;
    @Mock DeadLetterQueue deadLetters;

    private DeliveryService service;

    private final DeliveryNotice notice =
            new DeliveryNotice("buyer@example.com", "Order confirmed");

    @BeforeEach
    void setUp() {
        service = new DeliveryService(gateway, audit, deadLetters);
    }

    @Test
    void sendsOnceAndDoesNotQueueWhenGatewaySucceeds() {
        // void on a mock does nothing by default: this is the success path.
        DeliveryStatus result = service.sendWithRetry(notice, 3);

        assertEquals(DeliveryStatus.SENT, result);
        verify(gateway).send(notice);             // Exactly once.
        verify(audit, never()).recordFailure(eq(notice), anyInt());
        verify(deadLetters, never()).enqueue(notice);
    }

    @Test
    void retriesOnceAfterTemporaryErrorThenSucceeds() {
        doThrow(new TemporaryDeliveryException("Connection reset"))
                .doNothing()
                .when(gateway)
                .send(notice);

        DeliveryStatus result = service.sendWithRetry(notice, 3);

        assertEquals(DeliveryStatus.SENT, result);
        verify(gateway, times(2)).send(notice);
        verify(audit).recordFailure(notice, 1);
        verify(deadLetters, never()).enqueue(notice);
    }

    @Test
    void queuesAfterEveryAttemptFails() {
        doThrow(new TemporaryDeliveryException("Gateway busy"))
                .when(gateway)
                .send(notice);

        DeliveryStatus result = service.sendWithRetry(notice, 3);

        assertEquals(DeliveryStatus.QUEUED, result);
        verify(gateway, times(3)).send(notice);
        verify(audit, times(3))
                .recordFailure(eq(notice), anyInt());
        verify(deadLetters).enqueue(notice);
    }

    @Test
    void respectsMaximumAttemptBudget() {
        doThrow(new TemporaryDeliveryException("Gateway busy"))
                .when(gateway)
                .send(notice);

        assertEquals(
                DeliveryStatus.QUEUED,
                service.sendWithRetry(notice, 3));

        // Protects only the upper bound: no more than three times.
        verify(gateway, atMost(3)).send(notice);
        verify(deadLetters).enqueue(notice);
    }

    @Test
    void rejectsInvalidInputWithoutAnyInteraction() {
        DeliveryNotice invalid = new DeliveryNotice("", "Order confirmed");

        assertThrows(
                IllegalArgumentException.class,
                () -> service.sendWithRetry(invalid, 3));

        verifyNoInteractions(gateway, audit, deadLetters);
    }

    @Test
    void propagatesUnexpectedFailureWithoutQueueing() {
        doThrow(new IllegalStateException("Invalid credentials"))
                .when(gateway)
                .send(notice);

        IllegalStateException ex = assertThrows(
                IllegalStateException.class,
                () -> service.sendWithRetry(notice, 3));

        assertEquals("Invalid credentials", ex.getMessage());
        verify(gateway).send(notice);
        verifyNoInteractions(audit, deadLetters);
    }
}
~~~

**How to read these tests:** each test method has a distinct business goal. Mocks only supply scenarios (for instance, the gateway temporarily errors), while the real SUT decides whether to retry or enqueue; assertions and verifications prove the outcome.

The statement `verify(gateway, atMost(3)).send(notice)` in the attempt-limit test protects only **not exceeding three calls**. It does not protect the requirement to try all three times. The test `queuesAfterEveryAttemptFails` uses `times(3)` because in that scenario the full budget must be used before queueing.

## 6. times(n): Exact Count

`times(n)` requires **exactly n matching calls**:

~~~java
verify(gateway, times(2)).send(notice);
~~~

If there is only one call, verification fails; if there are three calls, it also fails.

With the retry service, the exact count can be part of the contract: "One temporary error occurs, the second attempt succeeds" means the mock must be called **exactly twice**. In the example:

~~~java
doThrow(new TemporaryDeliveryException("Connection reset"))
        .doNothing()
        .when(gateway)
        .send(notice);

DeliveryStatus result = service.sendWithRetry(notice, 3);

assertEquals(DeliveryStatus.SENT, result);
verify(gateway, times(2)).send(notice);
~~~

Both the `SENT` result and `times(2)` matter. If the implementation keeps calling again after succeeding, `times(2)` catches the duplicate-send bug.

### 6.1. times(1) Is the Default

~~~java
verify(gateway).send(notice);
verify(gateway, times(1)).send(notice);
~~~

Both statements carry the same meaning. Use the short form when "once" is natural; the explicit form can be helpful when comparing against `times(2)` in documentation.

### 6.2. times(0) and never()

~~~java
verify(deadLetters, times(0)).enqueue(notice);
verify(deadLetters, never()).enqueue(notice);
~~~

Both statements require **no matching calls**. Use `never()` when you want to express a forbidden action.

## 7. never(): What Must Not Happen

`never()` is very useful for guarding an error branch or avoiding side effects. For example:

~~~java
verify(deadLetters, never()).enqueue(notice);
~~~

When sending succeeds, the notification must not be placed into the dead-letter queue. If this is violated, there is a risk of duplicate sending later.

However, `never()` **does not mean** the mock was never called with any method. It only checks calls matching the stated **method and arguments**:

~~~java
verify(deadLetters, never()).enqueue(notice);
~~~

The statement above can still pass if the SUT calls `deadLetters.enqueue(otherNotice)`. If the requirement is **never call `enqueue` with any argument**, you can write:

~~~java
verify(deadLetters, never()).enqueue(
        org.mockito.ArgumentMatchers.any());
~~~

With `any()`, Mockito matches `null` as well, so this covers all Java-valid arguments of the method. If the requirement is that the mock **is not interacted with via any method**, use `verifyNoInteractions(deadLetters)`.

### 7.1. Completely No Interactions vs. Not Calling a Specific Method

| Intent | Appropriate tool |
| --- | --- |
| Do not call `enqueue` with exact `notice` | `verify(queue, never()).enqueue(notice)` |
| Do not call `enqueue` with any argument | `verify(queue, never()).enqueue(any())` |
| No calls at all to mock `queue` | `verifyNoInteractions(queue)` |
| No remaining unverified calls | `verifyNoMoreInteractions(queue)` |

`verifyNoMoreInteractions` differs from `verifyNoInteractions`: it checks the part **not yet handled by verification**, and is usually unnecessary in every test. Overusing it can cause tests to break when refactoring adds a valid call that does not affect business behavior.

### 7.2. Why Checking "Did Nothing" Matters

A unit test that only asserts `DeliveryStatus.SENT` could miss a bug where the service sends and also enqueues the notification. `never()` guards a **business invariant**: only move to the queue when delivery attempts have failed.

Conversely, avoid adding `never()` for numerous internal helpers unrelated to public state or external effects. Every assertion must have a reason.

## 8. atLeast(n): Lower Bound

`atLeast(n)` succeeds if the number of matching calls is **equal to or greater than n**:

~~~java
verify(gateway, atLeast(2)).send(notice);
~~~

This statement expresses "there must be at least two attempts," suitable when the contract requires **retrying after a temporary failure** without specifying an exact count in the scenario under test.

This can be illustrated with an additional test:

~~~java
@Test
void retriesAtLeastOnceAfterTemporaryFailure() {
    doThrow(new TemporaryDeliveryException("Busy"))
            .doNothing()
            .when(gateway)
            .send(notice);

    DeliveryStatus result = service.sendWithRetry(notice, 3);

    assertEquals(DeliveryStatus.SENT, result);
    verify(gateway, org.mockito.Mockito.atLeast(2)).send(notice);
    verify(deadLetters, never()).enqueue(notice);
}
~~~

This is a valid test, but `atLeast(2)` alone will not detect if the service calls four times. If the true requirement is to stop immediately upon succeeding on the second attempt, `times(2)` is more accurate. Therefore, **use the mode that reflects the contract**, rather than picking a condition just because it passes easily.

### 8.1. atLeastOnce() and atLeast(1)

~~~java
verify(gateway, atLeastOnce()).send(notice);
verify(gateway, atLeast(1)).send(notice);
~~~

These two statements are equivalent. They are useful when you only need to prove the action was performed **at least once**. They do not guarantee the action is not repeated too many times.

## 9. atMost(n): Upper Bound

`atMost(n)` succeeds if the number of matching calls **does not exceed n**:

~~~java
verify(gateway, atMost(3)).send(notice);
~~~

For example, capping attempts at three can protect an external system from receiving too many requests during continuous failures.

However, read it accurately: `atMost(3)` allows **0, 1, 2, or 3 calls**. It does not prove the service retried and does not prove it used its full budget before giving up.

### 9.1. When an Upper Bound Is Enough

If the contract is "Never call a system more than three times in a single processing run," then:

~~~java
verify(gateway, atMost(3)).send(notice);
~~~

is an appropriate check. You can add a result assertion to ensure the service actually completed the branch under test.

### 9.2. When Both Lower and Upper Bounds Are Needed

If the contract is "With three consecutive failures, must try **exactly three times** before pushing to the queue," use:

~~~java
verify(gateway, times(3)).send(notice);
~~~

In terms of counting logic, the two verifications:

~~~java
verify(gateway, atLeast(3)).send(notice);
verify(gateway, atMost(3)).send(notice);
~~~

together force the call count to be three. However, `times(3)` is shorter and states the intent more clearly in production tests.

### 9.3. atMostOnce()

~~~java
verify(gateway, atMostOnce()).send(notice);
~~~

Equivalent to `atMost(1)`: allows **0 or 1** call. If the business requires ensuring it was called strictly once, use `verify(gateway).send(notice)` instead of `atMostOnce()`.

## 10. Matchers Decide Which Calls Are Counted

Mockito counts calls **matching the verification method and arguments**. This matters when the same mock receives different requests.

Suppose the SUT called:

~~~java
gateway.send(noticeA);
gateway.send(noticeA);
gateway.send(noticeB);
~~~

Then:

~~~java
verify(gateway, times(2)).send(noticeA);  // Two calls match noticeA.
verify(gateway, times(1)).send(noticeB);  // One call matches noticeB.
verify(gateway, times(3)).send(any());    // All three calls are counted.
~~~

These snippets only illustrate how Mockito counts interactions after an SUT call; they are not commands to insert into production code.

**Note:** using `verify(gateway, atMost(3)).send(noticeA)` **does not automatically limit** the number of times `noticeB` is sent. If the contract is to limit all calls to the gateway, check all calls with an appropriate matcher:

~~~java
verify(gateway, atMost(3)).send(any());
~~~

Only use a broad matcher when that is what the test wants to state. When you need to ensure the right recipient, SKU, or notification content, verifying with exact arguments is usually stronger.

### 10.1. eq and anyInt in the Same Call

`FailureAudit` takes a notice and an attempt number:

~~~java
void recordFailure(DeliveryNotice notice, int attempt);
~~~

To check exactly three failure records for `notice` without caring about the specific attempt numbers:

~~~java
verify(audit, times(3))
        .recordFailure(eq(notice), anyInt());
~~~

When one argument uses a matcher (`anyInt()`), the remaining arguments of the **same call** must also use matchers, hence `eq(notice)`.

If the attempt numbers matter, check them explicitly:

~~~java
verify(audit).recordFailure(notice, 1);
verify(audit).recordFailure(notice, 2);
verify(audit).recordFailure(notice, 3);
~~~

This is a reasonable check if the audit **must** record exact sequence numbers 1, 2, and 3. Otherwise, do not bake loop details into tests if they are not business rules.

## 11. Combining ArgumentCaptor to Inspect Multiple Received Arguments

Sometimes the SUT creates a new request on each call and only the expected structure is known, without holding a pre-built reference. Then `ArgumentCaptor` helps inspect all arguments received by the mock:

~~~java
org.mockito.ArgumentCaptor<DeliveryNotice> captor =
        org.mockito.ArgumentCaptor.forClass(DeliveryNotice.class);

verify(gateway, times(2)).send(captor.capture());

assertEquals(
        java.util.List.of(notice, notice),
        captor.getAllValues());
~~~

`getAllValues()` returns the list of arguments captured across the two matching `send` calls. With the `DeliveryNotice` record, `equals` is based on the record components, so comparing with `List.of(notice, notice)` expresses the expected content.

In the current example, `verify(gateway, times(2)).send(notice)` is already concise enough. A captor is more useful when you need to inspect fields of a request constructed by the SUT itself, such as timestamps, retry metadata, or idempotency keys.

**There is no need to use a captor, exact verification, and verify every helper** if all of them only prove the same thing. Choose the assertion that clearly expresses the contract with the fewest implementation details.

## 12. Distinguishing Mock, Stub, Fake, and Spy During Verification

Test-double terms are related, but their roles differ:

| Test double | Role in the example | Must invocation count be verified? |
| --- | --- | --- |
| **Stub** | Gateway configured with `doThrow(...).doNothing()` to simulate error then recovery | No; stubbing creates the scenario, verification is a separate step |
| **Mock** | Gateway, audit, or queue created by Mockito and verified at the boundary | Only when the count or interaction is meaningful |
| **Fake** | An in-memory queue holding notices for the test to read back state | Can assert data in the queue instead of verifying calls |
| **Spy** | Wraps a fake or real implementation, still able to run real methods | Be cautious because a spy can produce real side effects |

A fake queue backed by `List<DeliveryNotice>` can let a test assert that after failed delivery, the list contains exactly one notice. Checking **state** is often less coupled to method-call details than `verify`.

`verify` is especially valuable at boundaries where you need to ensure an action **was requested** or **was not requested**, such as avoiding duplicate notifications or limiting gateway access attempts.

## 13. verifyNoInteractions and verifyNoMoreInteractions

These two APIs are frequently confused with `never()`:

### 13.1. verifyNoInteractions

~~~java
verifyNoInteractions(gateway, audit, deadLetters);
~~~

Asserts **there were no interactions at all** with the listed mocks. It fits invalid-input tests, because the SUT must reject before accessing dependencies.

### 13.2. verifyNoMoreInteractions

~~~java
verify(gateway).send(notice);
verifyNoMoreInteractions(gateway);
~~~

The second line requires that no interactions remain with `gateway` **that have not been verified**. Calling an additional method or calling `send` again with different arguments can cause the test to fail.

Use this API selectively when **having no further interactions** is a genuine requirement. Putting `verifyNoMoreInteractions` in every test can make them brittle when refactoring adds logging, metrics, or calls that do not change public behavior.

**Quick comparison:**

- `never().send(notice)`: forbids only `send` calls matching `notice`.
- `verifyNoInteractions(gateway)`: forbids all calls to `gateway`.
- `verifyNoMoreInteractions(gateway)`: after the `verify` calls performed, no unverified interactions may remain.

## 14. Common Mistakes When Verifying Invocation Counts

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| `Wanted 2 times but was 1 time` | SUT called fewer times than required or a stub caused an early stop | Check the scenario and the invocation-count contract |
| `Wanted 1 time but was 2 times` | SUT called repeatedly, possibly retrying or sending duplicates | Inspect retry behavior and stopping conditions |
| `never()` passes even though the same method was called | Verification only counts matching arguments | Use `any()` to cover the method or `verifyNoInteractions` when needed |
| `atMost(3)` passes even with zero calls | Upper bound allows zero calls | Add an assertion or `atLeast(1)` if the action must be performed |
| `atLeast(2)` passes despite too many calls | No upper bound | Add `atMost` or use `times` if the count must be exact |
| `InvalidUseOfMatchersException` | Mixing matchers with raw arguments | Use `eq(...)` for fixed arguments |
| `Wanted but not invoked` | Verified the wrong mock or SUT did not receive that mock | Check constructor injection and mock scope |
| `UnnecessaryStubbingException` | Stub was not used in the test branch | Stub inside the exact test method that needs it; remove unused stubs |
| Test breaks on refactor despite correct functionality | Verifying internal implementation counts or order | Switch to asserting outputs and verify only external effects |
| Test only verifies without asserting results | Interactions match, yet the return value may still be wrong | Combine assertions with `verify` where needed |

### 14.1. atLeast and atMost Are Not "Waiting Ranges"

`atLeast(2)` does not tell Mockito to wait until two calls happen. `atMost(3)` does not stop the SUT from making a fourth call. They **inspect the interaction history** at the moment `verify` is called.

For asynchronous flows, the test needs a proper synchronization mechanism to know work has finished before verifying; do not use counting modes in place of waiting or verifying completion state.

### 14.2. Interaction Does Not Prove Real Integration Works

`verify(gateway).send(notice)` proves the SUT called the **mock**. It does not prove a real HTTP, SMTP, or message broker client received the request. Those require separate integration tests or contract tests.

## 15. Process for Designing Just-Enough Interaction Tests

Before writing a `verify`, ask yourself:

1. **Is this a business effect worth protecting?** For example, "no duplicate sends" or "no more than three retries."
2. **Is the assertion about called, not called, at least, at most, or exact?** Choose the corresponding mode.
3. **Which arguments matter?** Use concrete values or purposeful matchers; avoid overly broad `any()` if it could mask bugs.
4. **Can it be checked via public state or result?** If so, prefer result assertions and only add verification when the interaction carries separate meaning.
5. **If refactoring changes internal call counts while preserving the contract, should the test fail?** If not, drop that verification.
6. **Has the test run the real SUT?** Stubbing only supplies responses; `verify` checks afterward that the calls occurred.

For example, the test `sendsOnceAndDoesNotQueueWhenGatewaySucceeds` only needs to confirm `SENT`, that the gateway was called once, and that the queue was not called. It does not need to verify every step in the implementation.

## 16. Practice Exercises

### Exercise 1 — Verify Outcomes Table

Suppose the gateway is called 0, 1, 2, 3, or 4 times. Fill in the pass/fail results for `times(2)`, `never()`, `atLeast(2)`, and `atMost(3)` before checking back against the table in section 2.

### Exercise 2 — Retry Once Then Succeed

Configure `doThrow(...).doNothing()` on the gateway. Call `sendWithRetry(notice, 3)`; assert `SENT`, verify `times(2)` on the gateway and `never()` on the queue. Try changing the implementation to call the gateway a third time after succeeding and observe the test fail.

### Exercise 3 — Only Upper Bound Needed

Write a test with `atMost(3)`. Try modifying the SUT to return `QUEUED` immediately after one failure; check whether verification catches the bug. Add `times(3)` when the rule requires exhausting three attempts before queueing.

### Exercise 4 — Not Sending the Wrong Request

Create two different `DeliveryNotice` instances. Have the SUT send `noticeB` while the test checks `never().send(noticeA)`. Explain why that verification can still pass. Switch to `never().send(any())` when the contract is not to send any notice.

### Exercise 5 — atLeast and atMost

Write two assertions `verify(gateway, atLeast(2)).send(notice)` and `verify(gateway, atMost(3)).send(notice)`. Test sequentially with one, two, three, and four calls to see how the two combined conditions form the range from 2 to 3.

### Exercise 6 — Checking Audit Data

In the three-failures scenario, replace the general verification with three specific verifications for `recordFailure(notice, 1)`, `recordFailure(notice, 2)`, and `recordFailure(notice, 3)`. Explain when the attempt sequence number is part of the audit contract.

### Exercise 7 — Using ArgumentCaptor

Capture the `DeliveryNotice` arguments passing through `gateway.send` in the single-retry scenario, then assert `getAllValues()` contains the exact two notices. Compare with the shorter `verify(gateway, times(2)).send(notice)`.

### Exercise 8 — Distinguishing Zero Interactions

Write three tests using `never()`, `verifyNoInteractions`, and `verifyNoMoreInteractions` respectively. Make a mock call with different arguments to observe how the APIs produce different results.

## 17. Completion Checklist

- [ ] Distinguish `times(n)`, `never()`, `atLeast(n)`, and `atMost(n)`.
- [ ] Know that `verify(mock).method(args)` is equivalent to `times(1)`.
- [ ] Know that `never()` is equivalent to `times(0)`.
- [ ] Know that `atMost(n)` allows **0** calls, and `atLeast(n)` sets no upper bound.
- [ ] Use `times(n)` when exactly n times is a business requirement.
- [ ] Understand that verification counts calls **matching arguments**, not necessarily every call on the mock.
- [ ] Choose `any()`, `eq(...)`, and `anyInt()` intentionally and follow matcher rules.
- [ ] Distinguish `never()`, `verifyNoInteractions`, and `verifyNoMoreInteractions`.
- [ ] Include business-outcome assertions alongside verification when needed.
- [ ] Do not verify call counts or ordering of internal helpers when not part of the contract.
- [ ] Understand that mocks isolate dependencies but do not verify connectivity with real systems.

**Remember:** `times`, `never`, `atLeast`, and `atMost` are tools to express rules about **interaction counts with dependencies**. Define the business rule first, then pick a verification mode just narrow enough. That helps tests catch bugs like duplicate sends, missing retries, or exceeding budgets without becoming fragile under valid refactoring.

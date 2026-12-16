# BDD Style with `willThrow` and `willDoNothing`

In Java unit tests, a collaborator often has `void` methods such as `sendEmail(...)`, `publish(...)`, or `saveAudit(...)`. That method returns no value, yet it can still produce external effects or throw exceptions. When you need to test how a service reacts to these situations, Mockito provides **Behavior-Driven Development (BDD)** style APIs: `BDDMockito.willThrow(...)` to simulate errors and `BDDMockito.willDoNothing()` to specify that a `void` call does not execute real behavior.

BDD syntax helps structure tests in **Given – When – Then** order: *given* a state of a collaborator, *when* running the real behavior of the unit under test (SUT), *then* assert the necessary outcome and interactions. This is a way of expressing test intent, not a completely different mock type from regular Mockito.

This lesson belongs to the **Exceptions and `void` Methods** chapter of the Java mocking module. The focus is on using `willThrow` and `willDoNothing` properly, distinguishing mocks from spies, testing error handling, and avoiding unnecessary interaction verifications that make tests brittle during refactoring.

## 1. Why Does `void` Need Its Own Syntax?

For methods with a return value, Mockito commonly uses:

~~~java
import static org.mockito.BDDMockito.given;

given(priceGateway.priceOf("SKU-7")).willReturn(120_000L);
~~~

`given(mock.method()).willReturn(value)` is the BDD equivalent of `when(mock.method()).thenReturn(value)`. However, if a method returns `void`, Java cannot pass that call into `given(...)` or `when(...)` because a `void` expression has no value:

~~~java
interface ReceiptChannel {
    void send(String receiptId);
}

// DOES NOT compile:
// given(channel.send("R-100")).willReturn(...);
// when(channel.send("R-100")).thenThrow(...);
~~~

To simulate behavior for `void`, we place the desired behavior **first** and specify the target object/method afterward:

~~~java
import static org.mockito.BDDMockito.willThrow;
import static org.mockito.BDDMockito.willDoNothing;

// Matching call will throw an exception.
willThrow(new IllegalStateException("Unable to send"))
    .given(channel)
    .send("R-100");

// Matching call will not run real implementation.
willDoNothing()
    .given(channel)
    .send("R-101");
~~~

The two snippets above are **two independent configuration examples**; `channel` must be an appropriate Mockito mock or spy. `willThrow(...)` only causes the exception to occur **when the matching call takes place**, rather than throwing immediately when declaring the stub. With a spy, stubbing in this form also avoids invoking the real method during setup.

### Same meaning, two Mockito styles

| Purpose | Regular Mockito API | BDDMockito API |
| --- | --- | --- |
| Return result from non-`void` method | `when(mock.find(id)).thenReturn(value)` | `given(mock.find(id)).willReturn(value)` |
| Throw exception from `void` method | `doThrow(error).when(mock).send(id)` | `willThrow(error).given(mock).send(id)` |
| Do not run `void` method | `doNothing().when(mock).send(id)` | `willDoNothing().given(mock).send(id)` |
| Verify method was called | `verify(mock).send(id)` | `then(mock).should().send(id)` |
| Verify method was not called | `verify(mock, never()).send(id)` | `then(mock).should(never()).send(id)` |

`BDDMockito` is part of Mockito. It uses the exact same mock, stubbing, and verification engine; the main benefit is telling the test story in Given – When – Then form.

## 2. Practical Scenario: Sending Receipts and Scheduling Retries

Suppose `ReceiptDispatchService` sends a receipt through a port that may call an email service. If the sending service encounters a **temporary error**, the service records the receipt for retry and returns `RETRY_REQUIRED`. If sending succeeds, the service returns `SENT` and does not need to schedule a retry.

~~~mermaid
flowchart TD
    T["JUnit 5 test"] --> S["ReceiptDispatchService<br/>real SUT"]
    S --> C["ReceiptChannel<br/>mock / spy"]
    S --> Q["RetryQueue<br/>mock"]
    C -. "production adapter" .-> M["SMTP / email API"]
    Q -. "production adapter" .-> D["Queue / database"]
~~~

Both ports are direct dependencies. Mocking them allows testing the logic of `ReceiptDispatchService` without sending real emails or writing to a real queue.

~~~java
import java.util.Objects;

interface ReceiptChannel {
    void send(String receiptId);
}

interface RetryQueue {
    void schedule(String receiptId);
}

final class TemporaryDeliveryException extends RuntimeException {
    TemporaryDeliveryException(String message) {
        super(message);
    }
}

enum DispatchResult {
    SENT,
    RETRY_REQUIRED
}

final class ReceiptDispatchService {
    private final ReceiptChannel channel;
    private final RetryQueue retryQueue;

    ReceiptDispatchService(ReceiptChannel channel, RetryQueue retryQueue) {
        this.channel = Objects.requireNonNull(channel);
        this.retryQueue = Objects.requireNonNull(retryQueue);
    }

    DispatchResult dispatch(String receiptId) {
        if (receiptId == null || receiptId.isBlank()) {
            throw new IllegalArgumentException(
                "Invalid receipt ID"
            );
        }

        try {
            channel.send(receiptId);
            return DispatchResult.SENT;
        } catch (TemporaryDeliveryException error) {
            retryQueue.schedule(receiptId);
            return DispatchResult.RETRY_REQUIRED;
        }
    }
}
~~~

The example intentionally catches only `TemporaryDeliveryException`. Other exceptions will continue propagating outward; this is the business policy designed for the example, not a rule that every service must catch all `RuntimeException`s.

## 3. `willThrow(...)`: Given the Collaborator Fails

The test structures the story into three parts:

- **Given:** when calling the sending port with ID `"R-101"`, the collaborator throws a temporary error.
- **When:** run `dispatch("R-101")` on the real service.
- **Then:** the result is `RETRY_REQUIRED` and a retry schedule request is sent.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.BDDMockito.then;
import static org.mockito.BDDMockito.willThrow;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReceiptDispatchServiceFailureTest {
    @Mock ReceiptChannel channel;
    @Mock RetryQueue retryQueue;

    @Test
    void schedulesRetryOnTemporaryFailure() {
        // Given
        ReceiptDispatchService service =
            new ReceiptDispatchService(channel, retryQueue);

        willThrow(new TemporaryDeliveryException("SMTP unavailable"))
            .given(channel)
            .send("R-101");

        // When
        DispatchResult result = service.dispatch("R-101");

        // Then
        assertEquals(DispatchResult.RETRY_REQUIRED, result);
        then(channel).should().send("R-101");
        then(retryQueue).should().schedule("R-101");
    }
}
~~~

`willThrow(exception).given(channel).send("R-101")` is **behavior stubbing** syntax, not a real receipt-sending call. When `dispatch(...)` runs, Mockito intercepts `channel.send("R-101")` and throws the configured exception. The service catches the exact exception type, calls `retryQueue.schedule(...)`, and returns the result.

In the Then section, `assertEquals(...)` confirms the **public output**; `then(retryQueue).should().schedule(...)` verifies the **business effect**. `then(channel).should().send(...)` is included to illustrate BDD verification; in a real test, if you only need to protect the retry-scheduling policy and return value, you can omit this redundant verification.

### Creating the exception via instance or class?

You can use an instance to control the message:

~~~java
willThrow(new TemporaryDeliveryException("Mailbox unavailable"))
    .given(channel)
    .send("R-102");
~~~

For appropriate exception types supported by Mockito, there is also an overload accepting a class:

~~~java
willThrow(IllegalStateException.class)
    .given(channel)
    .send("R-103");
~~~

When passing `Class`, Mockito creates an exception of the requested type. If you need to verify the exception's message or custom data, create an **instance** yourself rather than depending on constructor characteristics or messages of a framework-created exception.

Do not use an overly broad exception just for convenience. Tests should configure the exact error that the service's contract can actually encounter and handle.

## 4. `willDoNothing()`: Given a `void` Call Causes No Side Effect

A `void` method on a **regular Mockito mock** does not run a real implementation anyway and causes no side effects by default. Therefore, in many unit tests, **you do not need to write `willDoNothing()`** for the success branch.

However, we can write it explicitly to introduce or clearly read a scenario, or when overriding a spy's behavior:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.BDDMockito.then;
import static org.mockito.BDDMockito.willDoNothing;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReceiptDispatchServiceSuccessTest {
    @Mock ReceiptChannel channel;
    @Mock RetryQueue retryQueue;

    @Test
    void doesNotScheduleRetryWhenSendSucceeds() {
        // Given
        ReceiptDispatchService service =
            new ReceiptDispatchService(channel, retryQueue);

        willDoNothing()
            .given(channel)
            .send("R-100");

        // When
        DispatchResult result = service.dispatch("R-100");

        // Then
        assertEquals(DispatchResult.SENT, result);
        then(channel).should().send("R-100");
        then(retryQueue).shouldHaveNoInteractions();
    }
}
~~~

`then(retryQueue).shouldHaveNoInteractions()` verifies that the service does not schedule a retry. That is a meaningful business requirement in the example. Meanwhile, `willDoNothing()` on a mock with no other `void` stub is **functionally redundant**; removing it leaves the test running with the mock's default `void` response.

**Distinguish two ideas:**

- `willDoNothing()` describes **the collaborator's execution behavior** when called: doing nothing.
- `then(mock).should(never()).method(...)` or `shouldHaveNoInteractions()` describes **whether the collaborator was called at all**.

A method can be called **once** yet stubbed to perform no action. Therefore `willDoNothing()` is not synonymous with `never()`.

## 5. When Is `willDoNothing()` Truly Useful? The Spy Case

A spy can run real methods. If a real method writes files, mutates state, or calls external systems, running it in tests may be undesirable. `willDoNothing()` lets you block the exact selected `void` call.

Example using a simple real object **without I/O** to demonstrate the difference:

~~~java
final class CountingReceiptChannel implements ReceiptChannel {
    private int sendCount;

    @Override
    public void send(String receiptId) {
        sendCount++;
    }

    int sendCount() {
        return sendCount;
    }
}
~~~

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.BDDMockito.then;
import static org.mockito.BDDMockito.willDoNothing;
import static org.mockito.Mockito.spy;

import org.junit.jupiter.api.Test;

class ReceiptChannelSpyTest {
    @Test
    void suppressesRealBehaviorOfVoidMethodOnSpy() {
        // Given
        CountingReceiptChannel channel =
            spy(new CountingReceiptChannel());

        willDoNothing()
            .given(channel)
            .send("R-200");

        // When
        channel.send("R-200");

        // Then
        assertEquals(0, channel.sendCount());
        then(channel).should().send("R-200");
    }
}
~~~

If you remove the `willDoNothing()` stubbing, calling `channel.send("R-200")` on the spy runs the real implementation and increments the counter. With stubbing, Mockito still **records the interaction** so `then(channel).should()` can verify it, without executing the method body for the matching call.

With a spy, calls **not matching** the stub can still run the real method. Therefore you should not treat a spy as absolute isolation from HTTP, SMTP, databases, or the filesystem. If you only need to test the service and do not need real collaborator behavior, a **mock interface** or simple fake is usually easier to control.

## 6. Comparing `willThrow` with `given(...).willThrow(...)`

For methods **with a return value**, BDDMockito can be written as `given(...).willThrow(...)`:

~~~java
interface BalanceReader {
    long available(String accountId);
}

BalanceReader balances =
    org.mockito.Mockito.mock(BalanceReader.class);

org.mockito.BDDMockito.given(
    balances.available("A-7")
).willThrow(new IllegalStateException("Database down"));
~~~

But with `void`, you cannot place the call inside `given(...)` as above. We use:

~~~java
willThrow(new IllegalStateException("Database down"))
    .given(channel)
    .send("R-300");
~~~

Quick-choice table:

| Need | BDD syntax to use | Explanation |
| --- | --- | --- |
| Method returning `T` needs a result | `given(mock.fetch(id)).willReturn(value)` | Result stubbing for non-`void` methods. |
| Method returning `T` needs to throw an error | `given(mock.fetch(id)).willThrow(error)` | Simulates an error when the call is made. |
| `void` method needs to throw an error | `willThrow(error).given(mock).send(id)` | `BDDStubber` syntax for `void`. |
| `void` method needs to block real behavior | `willDoNothing().given(spy).send(id)` | Especially useful for spies; usually removable on regular mocks. |
| Want to prove it was never called | `then(mock).should(never()).send(id)` | Verification, not stubbing. |

The `willThrow(...).given(mock).method(...)` form can also be applied to certain non-`void` calls, especially when needing to avoid invoking real code while configuring a spy. However, for regular mocks and value-returning methods, `given(...).willThrow(...)` usually expresses BDD more clearly.

## 7. Checked and Unchecked Exceptions: Respecting the Java Contract

In the example, `TemporaryDeliveryException` extends `RuntimeException`, so it is an **unchecked exception**. Mockito allows stubbing this exception type onto `ReceiptChannel.send(...)` without requiring `throws` in the signature.

For **checked exceptions** such as `IOException`, the stubbed method must declare a compatible exception type (or match Mockito's rules for that method). For example:

~~~java
import java.io.IOException;

interface FileExporter {
    void export(String fileName) throws IOException;
}
~~~

It can be configured inside a method declaring `throws IOException` (this snippet only illustrates the Given step, not a full SUT test):

~~~java
import static org.mockito.BDDMockito.willThrow;
import static org.mockito.Mockito.mock;

void configureExportFailure() throws IOException {
    FileExporter exporter = mock(FileExporter.class);

    willThrow(new IOException("Disk full"))
        .given(exporter)
        .export("report.csv");
}
~~~

If you pass `new IOException(...)` to `ReceiptChannel.send(...)`, which **does not declare** checked exceptions, Mockito can report a stubbing error because the exception is invalid for the method. Do not "fix" this by relaxing production's `throws` contract just so the test runs; instead, simulate the exact error type that the adapter actually passes to the service.

Application errors such as timeouts, retries, and business errors can be wrapped in custom exceptions. Unit tests should verify the corresponding **handling policy**: propagate, translate, schedule retry, or reject the operation.

## 8. Consecutive Stubbing: Succeed Then Fail

Sometimes the primary goal of a test is to verify behavior across multiple calls, such as the first send succeeding and the next failing. Mockito supports stubbing chains on the same `void` call:

~~~java
import static org.mockito.BDDMockito.willDoNothing;
import static org.mockito.Mockito.mock;

ReceiptChannel channel = mock(ReceiptChannel.class);

willDoNothing()
    .willThrow(new TemporaryDeliveryException("Retry later"))
    .given(channel)
    .send("R-400");

channel.send("R-400"); // First call: no exception.

// Second call: throws TemporaryDeliveryException.
// assertThrows(TemporaryDeliveryException.class,
//     () -> channel.send("R-400"));
~~~

The snippet illustrates **syntax and response order**; when putting it into a complete test, use `assertThrows(...)` for the second call rather than letting the error escape. Subsequent matching calls usually continue using the last behavior in the stubbing chain.

Be careful: testing a long sequence of behaviors based on **internal call counts** can make tests brittle during refactoring. Only use this when the business explicitly specifies behavior across a first attempt, second attempt, or equivalent retry mechanism. If the test double requires complex state, an in-memory fake may be clearer.

## 9. Structuring Given – When – Then for Maintainable Tests

The following test demonstrates BDD ordering without forcing the test to inspect every execution detail:

~~~java
@Test
void givenDeliveryUnavailable_whenDispatch_thenScheduleRetry() {
    // Given: stub only the error relevant to this branch.
    willThrow(new TemporaryDeliveryException("temporary"))
        .given(channel)
        .send("R-501");

    ReceiptDispatchService service =
        new ReceiptDispatchService(channel, retryQueue);

    // When: real SUT processes the request.
    DispatchResult actual = service.dispatch("R-501");

    // Then: business outcome and effect.
    assertEquals(DispatchResult.RETRY_REQUIRED, actual);
    then(retryQueue).should().schedule("R-501");
}
~~~

The snippet above is **an illustrative test method placed in a class with `@Mock` fields and MockitoExtension as in Section 3**. In BDD style, the When section should only execute the SUT's behavior; do not place stubbing after When or call the mock directly as the test's main action.

Rules that help avoid brittle tests:

1. **Only stub calls the test actually uses.** With `MockitoExtension`, unused stubs can cause `UnnecessaryStubbingException`. Do not configure a shared `willThrow` in `@BeforeEach` if other tests do not take that branch.
2. **Choose meaningful exceptions.** Do not use a generic `RuntimeException` if the service only handles `TemporaryDeliveryException`.
3. **Assert public outcomes first.** `then(...).should()` adds evidence of important effects, rather than replacing assertions completely.
4. **Do not verify order/counts arbitrarily.** If adding logging or changing internal retry wiring keeps the contract intact, the test should continue passing.
5. **Keep value objects and pure logic running for real.** Mock I/O ports or controlled boundaries; `BDDMockito` does not need to appear in every class.
6. **Do not use spies for disguised integration testing.** Mocks and spies do not prove real SMTP or queues work; separate adapter/contract tests are needed.

## 10. Common Pitfalls

| Symptom | Cause | How to handle |
| --- | --- | --- |
| Java reports `void` cannot be used inside `given(...)` | Method has no return value | Use `willThrow(...).given(mock).method(...)` or `willDoNothing().given(mock).method(...)`. |
| Stubbed `willThrow`, yet test sees no error | SUT did not call the method, passed different arguments, or stubbed the wrong mock instance | Check the actual call path, exact arguments, and the mock injected into the SUT. |
| `UnnecessaryStubbingException` | Test did not use the declared stub | Remove redundant stubs and place configuration inside the test that needs it. |
| `willDoNothing` on a mock makes no difference | `void` methods on a mock do nothing by default | Can be omitted; keep only when it clarifies intent or overrides prior behavior. |
| Spy still performs I/O | Call did not match the stub or another method ran for real | Limit spy usage; use an interface mock or fake when full isolation is needed. |
| Mockito reports invalid exception | Checked exception is incompatible with the method signature | Choose an error type allowed by the contract, or use an adapter that translates exceptions meaningfully. |
| Test verifies "not sent" using `willDoNothing` | Confuses stubbing with verification | Use `then(channel).should(never()).send(...)` or `shouldHaveNoInteractions()`. |
| Unit tests pass but SMTP adapter fails | Mock does not run the real adapter | Write integration/contract tests for the adapter and related infrastructure. |

Note on reasoning: if `ReceiptDispatchService` catches `TemporaryDeliveryException` properly and returns `RETRY_REQUIRED`, the mock call **actually threw an error**, yet the test **does not need** `assertThrows` at the service level because the SUT handled the exception. `assertThrows` fits when **the SUT contract requires the error to propagate out to the caller**.

## 11. Self-Check Practice

An `InventoryReservationService` has the port:

~~~java
interface ReservationGateway {
    void reserve(String orderId, int quantity);
}
~~~

The service is expected to record a retry request when `reserve(...)` throws `ReservationTemporarilyUnavailableException`, and confirm the reservation if no error occurs.

**Questions:**

1. Write the BDD syntax so `reserve("O-7", 2)` throws an instance of the temporary failure exception.
2. Write the BDD syntax so `reserve("O-8", 1)` does not run real behavior when `ReservationGateway` is a spy.
3. After the SUT succeeds, which statement verifies that `reserve("O-8", 1)` was called once?
4. If you need to prove `reserve(...)` was not called at all when quantity is 0, do you use stubbing or verification?
5. What might happen if the service calls `reserve("O-9", 2)` while the stub was only set for `"O-7"`?

**Hints:**

~~~java
import static org.mockito.BDDMockito.then;
import static org.mockito.BDDMockito.willDoNothing;
import static org.mockito.BDDMockito.willThrow;
import static org.mockito.Mockito.never;

// Assume gateway is a Mockito mock or spy already created.
willThrow(new ReservationTemporarilyUnavailableException("down"))
    .given(gateway)
    .reserve("O-7", 2);

willDoNothing()
    .given(gateway)
    .reserve("O-8", 1);

// Check one call with exact arguments:
then(gateway).should().reserve("O-8", 1);

// Check forbidden call in the invalid-quantity scenario:
then(gateway).should(never()).reserve("O-8", 0);
~~~

`ReservationTemporarilyUnavailableException` is a **hypothetical exception type** in the prompt, such as an application class extending `RuntimeException`. To prove *no calls at all* occurred when quantity is invalid, you can use `then(gateway).shouldHaveNoInteractions()` after running the SUT, if that matches the requirement. A call with `"O-9"` does not match the stub for `"O-7"`; on a regular `void` mock it will do nothing, while on a spy it may run the real method. Therefore, checking arguments and double types is an important part of the scenario.

## 12. Checklist Before Using `willThrow` or `willDoNothing`

- Is the real SUT being called, or is the test just calling the mock and verifying the mock itself?
- Is the object passed to `given(mock)` the exact mock/spy used by the SUT?
- Does the method being configured return `void`? If not, would `given(...).willReturn/willThrow` be clearer?
- Does the thrown exception match the error policy and method contract (especially checked exceptions)?
- Is `willDoNothing` genuinely needed to block spy behavior or clarify the scenario?
- Does the stubbing match the exact arguments in the SUT call path?
- Does the Then step assert the **business outcome** and only necessary interactions?
- If you want to forbid calling a method, did you use `never()`/`shouldHaveNoInteractions()` instead of confusing it with `willDoNothing`?
- Are stubs placed only in tests that use them and managed within the proper JUnit/Mockito lifecycle?
- Are there separate integration tests for the real email/queue adapters if external contracts must be verified?

**Key takeaway:** In BDD-style Mockito, `willThrow(...).given(mock).voidMethod(...)` expresses the scenario where a collaborator throws an error; `willDoNothing().given(mock).voidMethod(...)` expresses a call not running real behavior, especially useful for spies. Both belong in **Given**. Run the SUT's real logic in **When**, then use assertions and selective `then(...).should(...)` in **Then** to protect business behavior while keeping tests easy to refactor.

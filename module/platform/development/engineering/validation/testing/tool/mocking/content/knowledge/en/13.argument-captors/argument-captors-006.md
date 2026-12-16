# Capturing Callbacks to Manually Trigger Execution Branches

## 1. Why capture callbacks in unit tests?

In Java applications, some dependencies do not return a result immediately from a method call. Instead, the class under test passes a **callback** to an asynchronous HTTP client, shipping gateway, scheduler, or library API; the dependency invokes the callback when the work succeeds or fails.

For example:

~~~java
carrier.schedule(orderId, new DispatchCallback() {
    @Override
    public void onAccepted(String trackingNumber) {
        status.markScheduled(orderId, trackingNumber);
    }

    @Override
    public void onRejected(String reason) {
        status.markRejected(orderId, reason);
    }
});
~~~

If `carrier` is a **Mockito mock**, calling `schedule(...)` by default only records the invocation and **does not automatically invoke the callback**. Thus the test cannot simply stub a return value and expect the `onAccepted` or `onRejected` branch to run. We need to retrieve the exact callback registered by the **real object under test**, then **manually trigger** the branch we want to observe.

`ArgumentCaptor<T>` solves this: after the service passes the callback into a mock, the test uses `verify(mock).method(captor.capture())` to obtain the passed argument; it then calls `captor.getValue().onAccepted(...)` or `onRejected(...)`.

In the **Argument Captors** chapter, this lesson focuses on **capturing a callback and controlling when the callback is invoked**. This technique lets Java unit tests verify success logic, failure logic, and the rule against updating status prematurely—without needing network calls, real threads, or real-time waiting.

## 2. The Arrange – Act – Capture – Trigger – Assert pattern

With callbacks passed to mocks, the testing sequence has five steps:

| Step | Action | Purpose |
| --- | --- | --- |
| **Arrange** | Create the real service with gateway and status port as mocks. | Isolate external dependencies. |
| **Act** | Call `service.requestDispatch(...)`. | Let the real service create and register the callback. |
| **Capture** | `verify(gateway).schedule(eq(id), captor.capture())`. | Confirm the call and obtain the registered callback. |
| **Trigger** | `captor.getValue().onAccepted(...)` or `onRejected(...)`. | Simulate the dependency reporting an outcome at a moment chosen by the test. |
| **Assert/Verify** | Check expected status updates or exceptions. | Confirm the service's behavior after the callback fires. |

~~~text
                  service.requestDispatch("ORD-17")
                               |
                               v
Real service ----> CarrierGateway mock: schedule(id, callback)
                               |
                  ArgumentCaptor.capture()
                               |
                   Test retrieves callback
                         /         \
                        v           v
                 onAccepted()   onRejected()
                        |           |
                        v           v
                  markScheduled  markRejected
                        \           /
                         assert/verify
~~~

**Distinguish three things:** `capture()` does not execute the callback; `verify(...)` does not execute the callback either; only an explicit `callback.onAccepted(...)` or `callback.onRejected(...)` call runs the corresponding logic inside the callback created by the service.

## 3. Complete example: manually invoking success and failure callbacks

Suppose there is a feature requesting a shipping carrier to accept an order:

- `DispatchService` is the **real object under test** (*system under test*).
- `CarrierGateway` is the dependency port receiving the order ID and callback.
- `DispatchStatusPort` records the scheduled or rejected status.
- `DispatchCallback` is the contract for the two outcomes: accepted or rejected.

The example uses **Java 17**, **JUnit Jupiter 5**, and **Mockito 5**. With Maven, illustrative test dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.mockito</groupId>
        <artifactId>mockito-junit-jupiter</artifactId>
        <version>5.15.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

These versions are pinned examples, not an implication of being the latest releases. The project needs a test runner supporting JUnit Jupiter (such as a compatible Maven Surefire version). No Spring, message broker, or real shipping carrier is required.

Create `src/test/java/demo/CallbackCaptorTest.java`:

~~~java
package demo;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class CallbackCaptorTest {

    interface DispatchCallback {
        void onAccepted(String trackingNumber);
        void onRejected(String reason);
    }

    interface CarrierGateway {
        void schedule(String orderId, DispatchCallback callback);
    }

    interface DispatchStatusPort {
        void markScheduled(String orderId, String trackingNumber);
        void markRejected(String orderId, String reason);
    }

    // Real service; the two ports below will be mocked in tests.
    static final class DispatchService {
        private final CarrierGateway carrier;
        private final DispatchStatusPort status;

        DispatchService(CarrierGateway carrier,
                        DispatchStatusPort status) {
            this.carrier = carrier;
            this.status = status;
        }

        void requestDispatch(String orderId) {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException(
                    "Invalid order ID");
            }

            carrier.schedule(orderId, new DispatchCallback() {
                @Override
                public void onAccepted(String trackingNumber) {
                    status.markScheduled(orderId, trackingNumber);
                }

                @Override
                public void onRejected(String reason) {
                    status.markRejected(orderId, reason);
                }
            });
        }
    }

    @Mock
    CarrierGateway carrier;

    @Mock
    DispatchStatusPort status;

    @Captor
    ArgumentCaptor<DispatchCallback> callbackCaptor;

    @Test
    void acceptedCallbackMarksOrderAsScheduled() {
        DispatchService service = new DispatchService(carrier, status);

        // Act: service registers callback with the mock gateway.
        service.requestDispatch("ORD-17");

        // Capture: retrieve the exact callback created by the service.
        verify(carrier).schedule(
            eq("ORD-17"), callbackCaptor.capture());

        // No response yet; must not update status prematurely.
        verifyNoInteractions(status);

        DispatchCallback callback = callbackCaptor.getValue();
        assertNotNull(callback);

        // Trigger: simulate gateway accepting the request.
        callback.onAccepted("TRACK-9");

        // Assert: only the success branch was triggered.
        verify(status).markScheduled("ORD-17", "TRACK-9");
        verify(status, never())
            .markRejected(anyString(), anyString());
    }

    @Test
    void rejectedCallbackMarksOrderAsRejected() {
        DispatchService service = new DispatchService(carrier, status);
        service.requestDispatch("ORD-18");

        verify(carrier).schedule(
            eq("ORD-18"), callbackCaptor.capture());
        verifyNoInteractions(status);

        // Manually pick the failure branch on the same callback contract.
        callbackCaptor.getValue().onRejected("CARRIER_UNAVAILABLE");

        verify(status).markRejected(
            "ORD-18", "CARRIER_UNAVAILABLE");
        verify(status, never())
            .markScheduled(anyString(), anyString());
    }

    @Test
    void invalidOrderDoesNotRegisterCallback() {
        DispatchService service = new DispatchService(carrier, status);

        assertThrows(IllegalArgumentException.class,
            () -> service.requestDispatch(" "));

        verifyNoInteractions(carrier, status);
    }
}
~~~

Read the example according to each component's role:

1. `@ExtendWith(MockitoExtension.class)` initializes the `@Mock` and `@Captor` fields before each test runs.
2. `DispatchService` is instantiated with its real constructor; do not place `@Mock` on the service itself.
3. `CarrierGateway.schedule(...)` returns `void`; you **do not need stubbing** just to hold onto the callback, because Mockito already records the call's arguments.
4. `verify(carrier).schedule(eq("ORD-17"), callbackCaptor.capture())` both confirms the service registered the right order ID and captures the callback object.
5. `verifyNoInteractions(status)` **before triggering** proves the service did not write a status prematurely.
6. Calling `callback.onAccepted("TRACK-9")` runs the real callback method created by the service; from there, the service invokes `status.markScheduled(...)` on the mock.
7. The remaining test exercises the `onRejected(...)` path and checks that the success branch did not run.

In each `@Test` method, `MockitoExtension` provides a separate test session. A callback captured in the success test is not reused in the failure test; this keeps each scenario independent and readable.

In a Maven directory configured with JUnit Jupiter-compatible Surefire, run:

~~~powershell
mvn -Dtest=CallbackCaptorTest test
~~~

The expected result for the sample code is **3 tests, 0 failures, 0 errors**. This is an expected result, not a report of a build run on the current environment.

## 4. Why is `ArgumentCaptor` better than mocking the callback itself?

A common mistake is creating `@Mock DispatchCallback callback` and calling:

~~~java
DispatchCallback callback = mock(DispatchCallback.class);
callback.onAccepted("TRACK-9");
~~~

This snippet only records a call on the **mock of the callback**. It **does not execute the `onAccepted(...)` body created by `DispatchService`**, so it fails to test the `DispatchStatusPort` update flow.

What is needed is **capturing the real callback passed by the service**:

~~~java
service.requestDispatch("ORD-17");

verify(carrier).schedule(
    eq("ORD-17"), callbackCaptor.capture());

DispatchCallback realCallback = callbackCaptor.getValue();
realCallback.onAccepted("TRACK-9");
~~~

Here `realCallback` is a variable name emphasizing that this is **not a Mockito mock** of the callback; it is the object created by the system under test. Meanwhile, `carrier` remains a mock: the test never calls a real shipping carrier.

### If you prefer not to use the `@Captor` annotation

You can create the captor locally:

~~~java
ArgumentCaptor<DispatchCallback> captor =
    ArgumentCaptor.forClass(DispatchCallback.class);

verify(carrier).schedule(eq("ORD-17"), captor.capture());
DispatchCallback callback = captor.getValue();
callback.onAccepted("TRACK-9");
~~~

This is an **alternative** to a `@Captor` field, not a required extra step. Use a local captor when only one test needs capturing; use `@Captor` when multiple tests capture the same argument type.

## 5. How do `capture()`, `getValue()`, and `getAllValues()` differ?

| API | Meaning |
| --- | --- |
| `captor.capture()` | Registers capturing the argument of the mock call being verified with `verify(...)`. It does not invoke the callback itself. |
| `captor.getValue()` | Retrieves the last captured value; suitable when expecting a single callback registration. |
| `captor.getAllValues()` | Returns the list of captured values, useful when the same method is called multiple times. |

When a service registers callbacks for two consecutive requests, you can verify:

~~~java
service.requestDispatch("ORD-21");
service.requestDispatch("ORD-22");

verify(carrier, times(2)).schedule(
    anyString(), callbackCaptor.capture());

java.util.List<DispatchCallback> callbacks =
    callbackCaptor.getAllValues();

assertEquals(2, callbacks.size());
callbacks.get(0).onAccepted("TRACK-21");
callbacks.get(1).onRejected("INVALID_ADDRESS");

verify(status).markScheduled("ORD-21", "TRACK-21");
verify(status).markRejected("ORD-22", "INVALID_ADDRESS");
~~~

This snippet is **an additional test** placed inside `CallbackCaptorTest` using the declared fields; it is not a mandatory continuation of the previous test. `getAllValues()` collects callbacks in the order the calls were captured. In this example, the two registration calls happen sequentially and their order is clear.

With multi-threaded processing or events arriving in nondeterministic order, **do not assume the first callback in the list belongs to a specific task** without matching by request ID. When needed, capture both the ID and the callback across the corresponding calls, or design tests around identifiers rather than positions.

**Note:** calling `getValue()` before a valid capture can throw an error because the captor holds no value. Always run the service, succeed with `verify(... capture())`, and only then read the callback. When no call happened, let `verify(...)` report the missing interaction instead of trying to read the captor.

## 6. Argument matcher rules still apply when capturing callbacks

`capture()` participates in Mockito's matcher mechanism. Therefore, when a mock method has multiple parameters, **if one parameter uses a matcher, every other parameter in that same call must also use a matcher**.

Right:

~~~java
verify(carrier).schedule(
    eq("ORD-17"), callbackCaptor.capture());
~~~

Wrong:

~~~java
// WRONG: literal mixed with callbackCaptor.capture().
// verify(carrier).schedule(
//     "ORD-17", callbackCaptor.capture());
~~~

The wrong snippet can throw `InvalidUseOfMatchersException` at runtime. `eq("ORD-17")` enforces the exact order ID while giving Mockito matchers for both parameters.

If the ID is irrelevant to the scenario, `anyString()` can be used. However, if the service passes the wrong order ID, an overly broad matcher may hide the bug. For values important to the contract, prefer checking exact values.

Do not use `capture()` as input data for the service or call it directly outside a Mockito-supported stubbing/verification context. Captors should normally sit **inside `verify(...)`**, since the goal is checking the actual value passed by the service to the mock.

## 7. Comparison with `doAnswer(...)`: triggering the callback immediately when the mock is called

Another way to simulate an asynchronous gateway is `doAnswer(...)`. Mockito executes the `Answer` as soon as the service invokes the mock method:

~~~java
doAnswer(invocation -> {
    DispatchCallback callback =
        invocation.getArgument(1, DispatchCallback.class);
    callback.onAccepted("TRACK-44");
    return null; // Gateway.schedule(...) returns void.
}).when(carrier).schedule(
    eq("ORD-44"), any(DispatchCallback.class));

DispatchService service = new DispatchService(carrier, status);
service.requestDispatch("ORD-44");

verify(status).markScheduled("ORD-44", "TRACK-44");
~~~

This snippet goes inside a new test in the example class; `DispatchCallback`, `DispatchService`, and the `carrier`/`status` mocks were declared in section 3. `doAnswer(...)` does not need a captor to trigger the callback automatically. For `void` methods, returning `null` from the `Answer` is appropriate.

Comparing the two approaches:

| Technique | When is the callback triggered? | When to use |
| --- | --- | --- |
| `ArgumentCaptor` + manual call | **After the service has registered it**, at a point chosen by the test. | Need to verify "no status change before response" or exercise branches afterward. |
| `doAnswer(...)` | **Immediately when the service calls the mock method**. | Want to simulate an instant response without observing intermediate state. |

When using `doAnswer` for callbacks, keep **simulated synchronicity** in mind: the callback runs immediately inside the `schedule(...)` call, unlike production where it might fire seconds later or on another thread. Neither technique **proves by itself** that the program handles concurrency, timeouts, or thread scheduling properly.

Avoid configuring `doAnswer` to invoke the callback and also capturing and manually calling the callback again **within the same scenario**, unless you genuinely intend to test duplicate callback invocations. Doing so can create spurious state updates and cause the test to exercise an invalid flow.

## 8. `Consumer<T>` callbacks and generic captors

Beyond custom interfaces with `onAccepted`/`onRejected`, many Java libraries accept callbacks like `Consumer<Result>` or `BiConsumer<Result, Throwable>`. The capture idea stays the same.

For example, suppose a port has the contract:

~~~java
record DispatchResult(boolean accepted, String trackingNumber) {}

interface AsyncDispatchPort {
    void schedule(String orderId,
                  java.util.function.Consumer<DispatchResult> callback);
}
~~~

In a JUnit 5 test class using `MockitoExtension`, you can declare:

~~~java
@Mock
AsyncDispatchPort asyncPort;

@Captor
ArgumentCaptor<java.util.function.Consumer<DispatchResult>> resultCaptor;
~~~

After the **real object** calls `asyncPort.schedule("ORD-17", callback)`, the test captures and triggers it:

~~~java
verify(asyncPort).schedule(eq("ORD-17"), resultCaptor.capture());

java.util.function.Consumer<DispatchResult> callback =
    resultCaptor.getValue();
callback.accept(new DispatchResult(true, "TRACK-9"));
~~~

This is a **technique illustration**, not a complete test because it omits a service taking `AsyncDispatchPort` and logic handling `DispatchResult`. When writing a real test, assert the **service's** outcome after `accept(...)`, not merely that the `Consumer` can be invoked.

`@Captor` is also convenient for nested generics: it keeps `ArgumentCaptor<Consumer<DispatchResult>>` readable without casting from `Consumer.class`. However, Java **type erasure** still exists at runtime; the captor's generic type does not automatically validate every data structure inside the callback.

## 9. Pitfalls when testing callbacks with captors

| Symptom or practice | Problem | Solution |
| --- | --- | --- |
| `Wanted but not invoked` at `verify(...capture())` | Service never registered callback, wrong mock instance, or argument mismatch. | Check Act step, constructor injection, branch conditions, and passed ID. |
| Calling `getValue()` before verification | Captor has no data yet. | Capture in a successful verification before reading. |
| Capturing callback without invoking it | Service's success/failure branch never ran. | Explicitly call the appropriate callback method for the scenario. |
| Creating a separate mock callback and calling it | Does not execute the real callback code created by the service. | Capture **the callback passed by the service** to the mock gateway. |
| `verifyNoInteractions(status)` after calling callback | After triggering, the service **must** update status in success/failure scenarios. | Verify no interactions **before** triggering; verify expected effects after triggering. |
| Overly broad `any()` or `anyString()` for ID | Test may miss requests attached to the wrong order. | Use `eq(orderId)` for IDs belonging to the contract. |
| Triggering both `onAccepted` and `onRejected` on one callback in the same test | Creates a state that may be invalid under a single-response contract. | Split into two independent tests, unless intentionally testing duplicate responses. |
| Test passes even though real gateway never fires callback | Mock cannot verify external adapter logic, timing, or protocol. | Add integration/contract tests for the real port and async handling. |

### Do not over-extrapolate from synchronous unit tests

When a test calls `callback.onAccepted(...)` directly, the callback executes **synchronously on the test thread**. The test proves the service will call `markScheduled(...)` **if the callback is triggered with that data**. It **does not prove** the real carrier will invoke the callback, invoke it only once, invoke it on the right thread, handle timeouts, or ensure cross-thread visibility.

If the callback contract allows multiple invocations or concurrent arrivals, design additional tests for **idempotency**, synchronization, or real infrastructure. Do not add a "called at most once" expectation when the contract does not guarantee it.

## 10. Use captors selectively to avoid brittle tests under refactoring

Capturing callbacks is reasonable because **registering and reacting to responses** is external service behavior. Still, do not turn every internal callback, helper, or line-by-line order into assertions.

Practical principles:

1. **Run the real object:** inject mocks into the service's constructor; never mock the method under test itself.
2. **Capture at the dependency boundary:** retrieve the callback the service registered rather than fabricating a callback on its behalf.
3. **Pick one outcome per test:** one test triggers acceptance, one test triggers rejection; clearly describe the expected outcome.
4. **Verify before and after triggering when meaningful:** e.g., no status update before the response, and the right update after the response.
5. **Only verify contractual effects:** verify `markScheduled` or `markRejected`, not details of closures/lambdas or anonymous classes created by the service.
6. **Separate unit and integration tests:** captors verify callback branch logic; real adapters, timeouts, threads, and callback delivery belong at the appropriate test level.

An `ArgumentMatcher` like `argThat(...)` fits when you only want to assert that an argument **satisfies a condition**. `ArgumentCaptor` is better when the test needs to **grab the callback object itself and invoke it**. That is a difference in purpose, not "stronger" versus "weaker."

## 11. Practice exercises

With `CallbackCaptorTest`, perform the following experiments:

1. In the success test, remove `callback.onAccepted("TRACK-9")` and observe `verify(status).markScheduled(...)` failing. Then restore it to see that capturing does not auto-trigger.
2. Change the triggered tracking number to `"TRACK-10"` while keeping the old verification. Mockito should report no matching invocation; update expectations to match the data so the test passes.
3. In the failure test, change the reason to `"ADDRESS_INVALID"` and verify the exact data sent to `markRejected(...)`.
4. Add a test registering callbacks for two orders, using `times(2)` with `getAllValues()` and triggering each callback in turn; confirm each order updates accordingly.
5. Write a new test using `doAnswer(...)` to trigger `onAccepted` immediately when the service calls `schedule(...)`. Compare the ability to assert state **before the response** between this approach and a captor.

**Completion criteria:** learners can explain that `capture()` only collects the argument, `getValue()` returns the callback registered by the service, and **manually invoking the callback** is what triggers the execution branch under test. Learners must also distinguish verifying callback logic in unit tests from verifying real asynchronous mechanics.

**Takeaway:** when a service registers a callback on a mock, use `ArgumentCaptor<Callback>` to grab **the exact callback passed**, invoke `onAccepted(...)` or `onRejected(...)` yourself, and verify meaningful effects. This yields fast, deterministic, network-free unit tests; at the same time, avoid over-verifying implementation details and add integration tests for the real dependency's callback contract.

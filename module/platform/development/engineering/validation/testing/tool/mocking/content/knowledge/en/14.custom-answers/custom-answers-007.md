# Triggering Success or Failure Callbacks with `Answer`

## 1. The Problem: A Mock Receives a Callback but Does Not Respond on Its Own

In Java unit tests, a service may pass a **callback** to an HTTP client, payment gateway, or task-processing service to receive a result later. For example:

~~~java
paymentClient.charge(request, new PaymentCallback() {
    @Override
    public void onSuccess(Receipt receipt) {
        orderStatus.markPaid(request.orderId(), receipt.transactionId());
    }

    @Override
    public void onFailure(String reason) {
        orderStatus.markFailed(request.orderId(), reason);
    }
});
~~~

When `paymentClient` is a **Mockito mock**, an unconfigured `charge(...)` method by default **neither executes the real client body nor invokes the callback**. Mockito only records the call. Therefore, if the test wants to exercise the `onSuccess` or `onFailure` branch, it must simulate the dependency responding.

One option is a **custom `Answer`**: instead of simply returning a fixed value with `thenReturn(...)`, we specify a block of code to run when a call matching the stub occurs. That code retrieves the callback from the argument list and explicitly invokes the desired branch.

In the **Custom Answers** chapter, we focus on:

- Writing `doAnswer(...)` for `void` methods with a callback parameter.
- Using `InvocationOnMock.getArgument(...)` to extract the exact callback passed into the mock by **the system under test**.
- Setting up independent **success** and **failure** scenarios across tests.
- Distinguishing an `Answer` that triggers the callback immediately upon the mock call from an `ArgumentCaptor` that triggers it at a test-chosen moment.
- Verifying just enough interactions, avoiding tests coupled too tightly to internal ordering during refactoring.

**Goal of the unit test:** verify how the service behaves *if* the callback signals success or failure. This test does not prove that the real payment gateway communicates over the network, executes transactions, or delivers callbacks accurately.

## 2. When Does an `Answer` Execute?

`org.mockito.stubbing.Answer<T>` is a functional interface with the method `T answer(InvocationOnMock invocation) throws Throwable`. Mockito invokes the Answer **when a call matching the stub is executed**.

For a `void` method:

~~~java
doAnswer(invocation -> {
    PaymentCallback callback =
        invocation.getArgument(1, PaymentCallback.class);

    callback.onSuccess(new Receipt("TX-17"));
    return null; // charge(...) returns void.
}).when(paymentClient).charge(
    any(PaymentRequest.class),
    any(PaymentCallback.class));
~~~

The snippet above assumes interfaces/records and mock fields are declared as in the complete example below. Here is the sequence of events:

~~~text
1. Test configures doAnswer(...) on mock paymentClient
                         |
2. Test calls CheckoutService.pay("ORD-17", ...)
                         |
3. Real service calls paymentClient.charge(request, callback)
                         |
4. Mockito runs Answer directly inside the charge(...) call
                         |
5. Answer retrieves callback at second parameter (index 1)
                         |
6. Answer calls callback.onSuccess(new Receipt(...))
                         |
7. Real callback calls orderStatus.markPaid(...)
                         |
8. Answer returns null; charge(...) finishes; service.pay(...) returns
~~~

In this case, the callback is triggered **synchronously, directly on the test thread**, even if the real API might fire the callback asynchronously. This is an intentional simulation to test **logic branches** without creating threads or waiting on wall-clock time.

### Why Use `doAnswer` Instead of `when(...).thenReturn(...)`?

For a `void` method such as `charge(...)`, you cannot pass the call into `when(...)` to use `thenReturn(...)`:

~~~java
// Does not compile: charge(...) returns void.
// when(paymentClient.charge(request, callback)).thenReturn(...);
~~~

Mockito supports the `do...when(...)` API family for this case. `doAnswer(...).when(mock).method(...)` is the way to configure **behavior when a `void` method is called**. The `return null` at the end of the Answer satisfies the `Void` reference return type; it is **not** a result received by production code from `charge(...)`.

## 3. Complete JUnit 5/Mockito Example

Suppose the order rules are as follows:

1. The service rejects blank order IDs or non-positive amounts.
2. For valid requests, the service passes `PaymentRequest` and `PaymentCallback` to `PaymentClient`.
3. When the callback signals success, the service saves the transaction ID and paid status.
4. When the callback signals failure, the service records the rejection reason and **does not** record a paid status.

**`CheckoutService` is the real object**. `PaymentClient` and `OrderStatusPort` are mocked dependencies so the test avoids network and database calls.

### Test Dependencies

The example uses **Java 17**, JUnit Jupiter, and Mockito. With Maven, the following dependencies can be placed inside `<dependencies>` in `pom.xml`:

~~~xml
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
~~~

The versions above are **pinned examples**, not an implication of the latest releases. The project needs a test runner supporting JUnit Jupiter, such as a compatible Maven Surefire version or Gradle `useJUnitPlatform()`.

### Self-Contained Test Code

Create `src/test/java/demo/CallbackAnswerTest.java`:

~~~java
package demo;

import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class CallbackAnswerTest {

    record PaymentRequest(String orderId, long amountCents) {}
    record Receipt(String transactionId) {}

    interface PaymentCallback {
        void onSuccess(Receipt receipt);
        void onFailure(String reason);
    }

    interface PaymentClient {
        void charge(PaymentRequest request, PaymentCallback callback);
    }

    interface OrderStatusPort {
        void markPaid(String orderId, String transactionId);
        void markFailed(String orderId, String reason);
    }

    static final class CheckoutService {
        private final PaymentClient paymentClient;
        private final OrderStatusPort orderStatus;

        CheckoutService(PaymentClient paymentClient,
                        OrderStatusPort orderStatus) {
            this.paymentClient = paymentClient;
            this.orderStatus = orderStatus;
        }

        void pay(String orderId, long amountCents) {
            if (orderId == null || orderId.isBlank()
                    || amountCents <= 0L) {
                throw new IllegalArgumentException(
                    "Invalid payment information");
            }

            PaymentRequest request =
                new PaymentRequest(orderId, amountCents);

            paymentClient.charge(request, new PaymentCallback() {
                @Override
                public void onSuccess(Receipt receipt) {
                    orderStatus.markPaid(
                        request.orderId(), receipt.transactionId());
                }

                @Override
                public void onFailure(String reason) {
                    orderStatus.markFailed(request.orderId(), reason);
                }
            });
        }
    }

    @Mock
    PaymentClient paymentClient;

    @Mock
    OrderStatusPort orderStatus;

    @Test
    void successAnswerTriggersPaidBranch() {
        doAnswer(invocation -> {
            PaymentCallback callback =
                invocation.getArgument(1, PaymentCallback.class);
            callback.onSuccess(new Receipt("TX-101"));
            return null;
        }).when(paymentClient).charge(
            any(PaymentRequest.class),
            any(PaymentCallback.class));

        CheckoutService service =
            new CheckoutService(paymentClient, orderStatus);

        service.pay("ORD-101", 125_000L);

        verify(paymentClient).charge(
            eq(new PaymentRequest("ORD-101", 125_000L)),
            any(PaymentCallback.class));
        verify(orderStatus).markPaid("ORD-101", "TX-101");
        verify(orderStatus, never())
            .markFailed(anyString(), anyString());
    }

    @Test
    void failureAnswerTriggersRejectedBranch() {
        doAnswer(invocation -> {
            PaymentCallback callback =
                invocation.getArgument(1, PaymentCallback.class);
            callback.onFailure("INSUFFICIENT_FUNDS");
            return null;
        }).when(paymentClient).charge(
            any(PaymentRequest.class),
            any(PaymentCallback.class));

        CheckoutService service =
            new CheckoutService(paymentClient, orderStatus);

        service.pay("ORD-102", 300_000L);

        verify(paymentClient).charge(
            eq(new PaymentRequest("ORD-102", 300_000L)),
            any(PaymentCallback.class));
        verify(orderStatus).markFailed(
            "ORD-102", "INSUFFICIENT_FUNDS");
        verify(orderStatus, never())
            .markPaid(anyString(), anyString());
    }

    @Test
    void unstubbedMockDoesNotTriggerAnyCallback() {
        // No doAnswer configured: void mock does not respond by default.
        CheckoutService service =
            new CheckoutService(paymentClient, orderStatus);

        service.pay("ORD-103", 45_000L);

        verify(paymentClient).charge(
            eq(new PaymentRequest("ORD-103", 45_000L)),
            any(PaymentCallback.class));
        verifyNoInteractions(orderStatus);
    }

    @Test
    void invalidRequestDoesNotCallTheClient() {
        CheckoutService service =
            new CheckoutService(paymentClient, orderStatus);

        assertThrows(IllegalArgumentException.class,
            () -> service.pay(" ", 10_000L));

        verifyNoInteractions(paymentClient, orderStatus);
    }

    @Test
    void answerCanStoreCallbackForLaterTrigger() {
        AtomicReference<PaymentCallback> pending =
            new AtomicReference<>();

        doAnswer(invocation -> {
            pending.set(
                invocation.getArgument(1, PaymentCallback.class));
            return null;
        }).when(paymentClient).charge(
            any(PaymentRequest.class),
            any(PaymentCallback.class));

        CheckoutService service =
            new CheckoutService(paymentClient, orderStatus);

        service.pay("ORD-104", 42_000L);

        // Callback not called yet: service has not recorded status.
        assertNotNull(pending.get());
        verifyNoInteractions(orderStatus);

        // Test explicitly chooses when the result arrives.
        pending.get().onSuccess(new Receipt("TX-104"));

        verify(orderStatus).markPaid("ORD-104", "TX-104");
    }
}
~~~

The tests in the example are **five independent scenarios**, not a sequence of operations that must run in order. `MockitoExtension` creates fresh mocks for each test method under JUnit Jupiter's default lifecycle.

Running in a Maven project with Surefire properly configured:

~~~powershell
mvn -Dtest=CallbackAnswerTest test
~~~

The expected result is **5 tests, 0 failures, 0 errors**. This lesson does not require running the build of a real repository.

## 4. Analyzing the Two `Answer`s: Success and Failure

### When the Callback Signals Success

Core snippet:

~~~java
doAnswer(invocation -> {
    PaymentCallback callback =
        invocation.getArgument(1, PaymentCallback.class);
    callback.onSuccess(new Receipt("TX-101"));
    return null;
}).when(paymentClient).charge(
    any(PaymentRequest.class),
    any(PaymentCallback.class));
~~~

`invocation` is the `InvocationOnMock` object representing **the current call to the mock**. The signature `charge(PaymentRequest, PaymentCallback)` has two parameters, indexed **0** and **1**:

| Index | Type and value retrieved from call | What is it used for? |
| --- | --- | --- |
| `0` | `PaymentRequest` | Inspect the payment request data passed by the service. |
| `1` | `PaymentCallback` | Call `onSuccess(...)` or `onFailure(...)` to simulate a response. |

`getArgument(1, PaymentCallback.class)` retrieves the exact callback object created by the service; **not** a separate mocked callback created by the test. When calling `onSuccess(...)`, the service's callback body runs and calls `orderStatus.markPaid(...)`.

In the success test, `verify(paymentClient).charge(...)` confirms the service sent **the right payment request**; `verify(orderStatus).markPaid(...)` confirms **the business effect**; `never().markFailed(...)` ensures it did not take the failure branch.

### When the Callback Signals Failure

The only difference in triggering:

~~~java
doAnswer(invocation -> {
    PaymentCallback callback =
        invocation.getArgument(1, PaymentCallback.class);
    callback.onFailure("INSUFFICIENT_FUNDS");
    return null;
}).when(paymentClient).charge(
    any(PaymentRequest.class),
    any(PaymentCallback.class));
~~~

No production code modification is needed to produce the failure. The test only changes **the dependency's behavior** upon receiving the callback. Calling `onFailure(...)` means "the client accepted the request and reported a declined result," **which differs from** the `charge(...)` call itself throwing an exception. Those two situations can lead to different handling branches.

If the callback contract guarantees it responds only once, each test should trigger **a single branch**. Calling both `onSuccess` and `onFailure` in one test is not a way to verify two independent branches, unless you are deliberately testing how the system handles duplicate callback invocations.

## 5. Writing `Answer<Void>` as a Reusable Variable

The lambda passed to `doAnswer(...)` is an implementation of `Answer`. When the setup logic is slightly long or intended for reuse, it can be placed in a typed variable:

~~~java
import org.mockito.stubbing.Answer;

Answer<Void> successAnswer = invocation -> {
    PaymentCallback callback =
        invocation.getArgument(1, PaymentCallback.class);
    callback.onSuccess(new Receipt("TX-SAMPLE"));
    return null;
};

doAnswer(successAnswer).when(paymentClient).charge(
    any(PaymentRequest.class),
    any(PaymentCallback.class));
~~~

This snippet can be placed in a test method using the types from `CallbackAnswerTest` in Section 3. `Answer<Void>` clearly expresses that the mock method has no return value, yet the Answer can still produce controlled side effects.

There is no need to create a separate `Answer` class for every small callback. Use an inline lambda when it is only a few lines and clearly expresses a scenario. When common data creation appears across many tests, extract a helper **named after the behavior**, such as `answerWithSuccessfulPayment("TX-101")`, while avoiding building a custom simulation framework just to replace a few Mockito calls.

## 6. `doAnswer` Immediate Invocation vs. Holding the Callback for Later

Both use `Answer`, yet they verify different scenarios:

| Technique | When the callback runs | Suitable when |
| --- | --- | --- |
| `doAnswer` calling `onSuccess` inside the lambda | While the service calls `paymentClient.charge(...)`. | You want the service to receive an immediate response to go through the success/failure branch in one Act step. |
| `doAnswer` saving the callback into `AtomicReference` | After `service.pay(...)` returns, when the test explicitly calls it. | You need to check that no state changes occurred before the response or simulate a delayed response. |
| `ArgumentCaptor<PaymentCallback>` and `verify(...capture())` | After capturing succeeds, when the test explicitly calls it. | You need to extract the callback from a call that already happened without configuring stubbing. |

With `AtomicReference` in the fifth test, the Answer **only stores** the callback:

~~~java
AtomicReference<PaymentCallback> pending =
    new AtomicReference<>();

doAnswer(invocation -> {
    pending.set(invocation.getArgument(1, PaymentCallback.class));
    return null;
}).when(paymentClient).charge(
    any(PaymentRequest.class),
    any(PaymentCallback.class));
~~~

When the service calls the client, the Answer does not execute the callback. After `service.pay(...)`, the test checks `verifyNoInteractions(orderStatus)` and only then calls `pending.get().onSuccess(...)`. This proves the service does not update status **before the response arrives**.

In a single-threaded test, `AtomicReference` is primarily a mutable holder for capturing the callback from a lambda; it **does not automatically create asynchronous execution**. Do not infer thread safety or memory visibility of the real service solely from using `AtomicReference` in the test.

### Comparison with `ArgumentCaptor`

With the same `paymentClient` mock, instead of configuring an Answer, you can do:

~~~java
ArgumentCaptor<PaymentCallback> captor =
    ArgumentCaptor.forClass(PaymentCallback.class);

service.pay("ORD-104", 42_000L);

verify(paymentClient).charge(
    eq(new PaymentRequest("ORD-104", 42_000L)),
    captor.capture());

verifyNoInteractions(orderStatus);
captor.getValue().onSuccess(new Receipt("TX-104"));
verify(orderStatus).markPaid("ORD-104", "TX-104");
~~~

This is an **alternative in a separate test**, with `service` constructed from the two mocks as in Section 3; requires importing `org.mockito.ArgumentCaptor`. `capture()` only retrieves the argument **after the call**, without running the callback itself. Meanwhile, `doAnswer` can trigger the callback right when the mock is called. Choose based on **when the simulation needs to happen**, rather than combining both techniques unnecessarily.

## 7. For Methods with a Return Value: Use `thenAnswer(...)`

When an API returns a value immediately **and** takes a callback to notify later, `when(...).thenAnswer(...)` is usually appropriate:

~~~java
interface AsyncSubmitPort {
    String submit(
        String orderId,
        java.util.function.Consumer<Boolean> callback);
}

AsyncSubmitPort port = mock(AsyncSubmitPort.class);

when(port.submit(eq("ORD-20"), any()))
    .thenAnswer(invocation -> {
        java.util.function.Consumer<Boolean> callback =
            invocation.getArgument(1);
        callback.accept(true);
        return "REQUEST-20";
    });
~~~

The snippet above is a standalone illustrative example. When calling `port.submit("ORD-20", callback)`:

- `callback.accept(true)` executes when the mock receives the call;
- the `submit(...)` method then returns the string `"REQUEST-20"` to the caller.

Unlike `doAnswer` on a `void` method, here **the final value of the lambda** must match the return type of `submit`. If you only need a fixed return value and do not need to invoke the callback, `thenReturn("REQUEST-20")` is the simpler choice.

In Java, `thenAnswer(...)` is also useful when the result depends on input parameters. However, do not put overly complex business logic into an Answer to the point where the mock starts simulating the whole system. When persistent state and substantial rules are needed, a purposeful **fake** can be easier to test and maintain.

## 8. Matcher Principles When Configuring an `Answer`

In the main example:

~~~java
doAnswer(invocation -> {
    PaymentCallback callback =
        invocation.getArgument(1, PaymentCallback.class);
    callback.onSuccess(new Receipt("TX-101"));
    return null;
}).when(paymentClient).charge(
    any(PaymentRequest.class),
    any(PaymentCallback.class));
~~~

Both parameters use matchers. If one argument uses a matcher, **every argument in the same mock call must be a matcher**. The following example is **invalid**:

~~~java
// WRONG: literal PaymentRequest mixed with any(...).
// doAnswer(answer).when(paymentClient).charge(
//     new PaymentRequest("ORD-101", 125_000L),
//     any(PaymentCallback.class));
~~~

To respond only to a specific request, use `eq(...)`:

~~~java
doAnswer(invocation -> {
    PaymentCallback callback =
        invocation.getArgument(1, PaymentCallback.class);
    callback.onSuccess(new Receipt("TX-101"));
    return null;
}).when(paymentClient).charge(
    eq(new PaymentRequest("ORD-101", 125_000L)),
    any(PaymentCallback.class));
~~~

`any(PaymentCallback.class)` typically matches a **non-`null`** callback object. If the API allows `null`, choose a different matcher matching the contract rather than assuming null is accepted. An overly broad stub can hide a wrong request; conversely, an overly narrow stub may fail to run the Answer and cause the test to fail in another branch. The solution is **stubbing just broadly enough to open the execution path**, then using `verify(...)` or `ArgumentCaptor` to confirm the request matches the contract.

In the success test, `verify(paymentClient).charge(eq(expectedRequest), any(PaymentCallback.class))` uses the Java `record`'s `equals(...)` to compare two `PaymentRequest` instances by value. If a complex payload needs inspection, capture the request and assert individual fields. There is no need to verify every getter or internal helper call.

## 9. Distinguishing Failure Responses via Callback vs. Direct Exceptions

The following two simulation styles carry **different semantics**:

~~~java
// Approach A: client accepts the call and then notifies of a failure result.
doAnswer(invocation -> {
    PaymentCallback callback =
        invocation.getArgument(1, PaymentCallback.class);
    callback.onFailure("DECLINED");
    return null;
}).when(paymentClient).charge(
    any(PaymentRequest.class),
    any(PaymentCallback.class));
~~~

~~~java
// Approach B: the charge(...) method itself throws an error immediately.
doThrow(new IllegalStateException("Gateway disconnected"))
    .when(paymentClient)
    .charge(any(PaymentRequest.class), any(PaymentCallback.class));
~~~

In **Approach A**, the real callback runs and calls `orderStatus.markFailed(...)`. In **Approach B**, the `paymentClient.charge(...)` call throws an exception **before any callback exists**, unless the service has error-catching logic that converts it into a failed status itself. `CheckoutService` in the example does not catch the exception, so the exception propagates outward.

Do not use `doThrow(...)` as a substitute for testing the `onFailure(...)` branch. If the application distinguishes connection errors from declined payments, you need **two independent scenarios** with different expected outcomes.

If the callback itself throws an exception while running inside `doAnswer`, that exception can also unwind back through `charge(...)` and `service.pay(...)` in a synchronous test. That **differs** from an error occurring on a real client's callback thread; this simulation does not verify asynchronous exception handling.

## 10. Common Errors When Triggering Callbacks via `Answer`

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| `verify(orderStatus)` reports not invoked | `doAnswer` stub did not match, service not called, or Answer did not trigger callback. | Check Arrange–Act–Assert order, matcher arguments, and `onSuccess/onFailure` branch. |
| `ClassCastException` when retrieving callback | Wrong index or type in `getArgument(...)`. | Check signature `charge(request, callback)`: callback is at index `1`. |
| `InvalidUseOfMatchersException` | Mixed raw value with matcher in the same `charge` call. | Use `eq(...)` for concrete arguments and matchers for the rest. |
| `verifyNoInteractions(orderStatus)` fails right after `service.pay(...)` | `doAnswer` invoked the callback **synchronously** before the service returned. | If you need to check pre-response state, store the callback to call later or use a captor. |
| Both success and failure updates occurred | Test triggered both callbacks, or service lacks mutual-exclusion rules. | Split into two tests; add idempotency checks if the contract permits repeated responses. |
| `NullPointerException` inside callback | Test passed `null` response data or omitted required fields. | Create a `Receipt` with valid data or write a dedicated null test when the contract requires it. |
| Used `when(mock.voidMethod(...))` | `void` methods cannot be used with `thenReturn/thenAnswer` in that syntax. | Use `doAnswer(...).when(mock).voidMethod(...)`. |
| Tests pass only when run in a specific order | Shared mock, Answer, or callback across tests; leftover state. | Use per-test mocks per JUnit lifecycle and configure each test independently. |
| Unit tests pass, production hits races/timeouts | Answer callbacks run synchronously without real networking/threads. | Add integration tests or dedicated tests for asynchrony, timeouts, and contention. |

### Practices That Keep Tests Resilient

1. **Keep Answers short and readable:** get the callback, trigger one response, return `null` for `void` methods. Do not place complex business logic in mocks.
2. **Run the real object, mock only dependencies:** do not `@Mock` `CheckoutService` itself if the goal is to test its rules.
3. **Check the right boundaries:** the outgoing `PaymentRequest` and the updated status; avoid verifying every internal call.
4. **Do not overuse ordering:** only use `InOrder` when callback/effect order is an actual contract guarantee. Do not couple tests to sequences with no business meaning.
5. **Do not infer integration capability:** mocks respond with simulated data. Contract/integration tests verify whether the real client triggers callbacks, retries properly, and upholds protocol and timing guarantees.

## 11. Practice Exercises

Starting from `CallbackAnswerTest` in Section 3:

1. In the success test, change `"TX-101"` inside `onSuccess(...)` to `"TX-NEW"` while keeping the old verification. Observe Mockito reporting that `markPaid(...)` was not called with the expected transaction ID; update the assertion accordingly.
2. In the failure test, change the reason to `"PAYMENT_DECLINED"` and verify the service records the exact reason and does not call `markPaid`.
3. Remove the `doAnswer` configuration from the success test and rerun. Explain why `paymentClient.charge(...)` was called yet `orderStatus.markPaid(...)` never happened.
4. Use `AtomicReference` in the fifth test to trigger `onFailure("TIMEOUT")` **after** verifying that no status update occurred yet; compare this with `doAnswer` invoking the callback immediately inside the method.
5. Try using `eq(new PaymentRequest("ORD-101", 125_000L))` instead of the broad request matcher in stubbing. Change the actual order ID and observe what happens when the call does not match. Note that strict stubbing may report an unused stub.
6. Write an additional test using `doThrow(...)` simulating the client throwing an exception before responding; confirm this is a distinct branch from `onFailure(...)`.

**Completion criteria:** learners can distinguish `Answer` from `thenReturn`, retrieve the callback using `getArgument(1, PaymentCallback.class)`, trigger `onSuccess` or `onFailure`, and choose between `doAnswer` invoking immediately, an `Answer` holding the callback to invoke later, or `ArgumentCaptor`.

**Key takeaway:** `doAnswer(...).when(mock).method(...)` turns **a call to a mock** into the trigger point for a callback supplied by **the real service**. Use `onSuccess` and `onFailure` to test each business branch separately, keep Answers minimal, and verify meaningful effects. Because the callbacks in these examples run synchronously, use integration tests and dedicated tests when proving the asynchronous behavior of real components.
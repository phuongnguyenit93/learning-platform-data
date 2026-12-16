# Actively Controlling Completion to Test Branch Ordering

## 1. The Problem: "Waiting a Bit" Is Not a Reliable Way to Test Async Code

In asynchronous Java code, a service often sends a request to an API, queue, or risk assessment system and **only processes the result upon task completion**. Depending on the outcome, the service may execute a success branch, a rejection branch, or an error-handling branch.

For example, when assessing an order:

~~~text
                 Real CheckoutService
                        |
                        v
              RiskGateway.assess(order)
                        |
             INCOMPLETE CompletableFuture
                        |
                   completion
                 /      |      \
             APPROVE   REJECT   EXCEPTION
                |        |         |
                v        v         v
            Save       Save      Mark for
            approved   rejected  review
            status     status
                |        |
                v        v
             Send      Send
             approved  rejected
             message   message
~~~

A test written with `Thread.sleep(100)` followed by `verify(...)` can pass or fail depending on machine load, thread pool speed, and scheduling. Increasing the sleep duration usually just slows down the test suite; it does not guarantee that the callback actually ran or which branch was executed.

**The right solution for unit tests:** pass an **incomplete** `CompletableFuture` into the service, decide **when** to call `complete(value)` or `completeExceptionally(error)`, and then assert state **before and after completion**. That way, the test controls the activation order of branches without relying on a real clock.

In the **Asynchronous and Multithreaded** chapter, this lesson focuses on three skills:

- **Controlling the completion point:** the service waits for a simulated result without knowing in advance whether it will succeed or fail.
- **Observing before/after state:** before completion there must be no final business side effects; after completion the right branch must run.
- **Verifying required ordering:** for example, saving status before sending a notification, or letting request B complete before A and confirming the corresponding order of effects.

This is a technique for **deterministically testing asynchronous paths**. It **does not by itself prove** thread safety, does not replace real concurrency tests, and does not mean `CompletableFuture` always executes callbacks on a specific thread.

## 2. Distinguishing Four Moments in an Async Flow

A good unit test needs to distinguish:

| Moment | Event | What the test can prove |
| --- | --- | --- |
| **1. Registration** | The service calls `gateway.assess(order)` and receives a future. | The request was sent to the right port and a future object was received. |
| **2. Pending** | Source future still has `isDone() == false`. | If the service is designed properly, branches depending on the result have not run yet. |
| **3. Source completion** | The test calls `pending.complete(APPROVE)` or `pending.completeExceptionally(error)`. | The test controls the type of outcome delivered to the pipeline. |
| **4. Pipeline completion** | The future returned from the service completes normally or fails. | The result and post-processing interactions can be asserted. |

A common point of confusion: the **source future** returned by the gateway and the **result future** returned by the service are usually **two different objects**:

~~~java
CompletableFuture<Decision> pending = new CompletableFuture<>();
when(gateway.assess(order)).thenReturn(pending);

CompletableFuture<Outcome> result = service.checkout(order);

assertFalse(pending.isDone());
assertFalse(result.isDone());

pending.complete(Decision.APPROVE);
assertEquals(Outcome.APPROVED, result.join());
~~~

In this example, `pending` represents gateway completion; `result` represents completion of **the entire business operation**. Tests must assert on `result`, not conclude that the service finished solely from `pending.isDone()`.

**Note on scheduling:** methods like `handle` or `thenApply` without the `Async` suffix may run the continuation immediately on the thread completing the future or on the registering thread if the future is already complete. With `thenApplyAsync`, the callback may be scheduled on another executor. Therefore, **controlling completion does not mean controlling which thread executes every continuation**.

## 3. Choosing Test Doubles: Mock the Gateway, Keep the Service Real

Lesson scenario:

- `RiskGateway` is an interface returning `CompletableFuture<Decision>`; Mockito **mocks** this interface.
- `OrderStatusStore` persists order status; Mockito **mocks** it to verify orchestration.
- `CustomerNotifier` sends notifications; Mockito **mocks** it so real emails/SMS are not sent.
- `CheckoutService` is the **real object** under test.

Some principles:

1. **Do not mock `CheckoutService.checkout(...)`.** Doing so only tests that Mockito returns what the test stubbed, not the service's branches.
2. **No need to spy on the future.** Use a real `new CompletableFuture<>()` as a stateful "deferred result"; it is a real, cheap, controllable object.
3. **Do not share one future across all tests.** Once completed, a future does not revert to incomplete; each scenario needs a fresh `pending`.
4. **Stub the gateway call properly.** When a method returns a future and the mock is unstubbed, the default return value can be `null`, causing the service to fail before registering any callback.
5. **Each test only verifies contract-relevant effects.** Counting every helper call or enforcing order on unimportant steps makes tests brittle under refactoring.

## 4. Self-Contained JUnit Jupiter and Mockito Example

The example uses **Java 17**, **JUnit Jupiter 5**, and **Mockito 5**. A Maven project with compatible JUnit Platform/Surefire can use the following illustrative dependencies:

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

These are reference versions, not a claim about the latest releases. The test below makes no network calls, runs no database, and needs no extra threads because the goal is **controlling completion order**.

### 4.1. Service Design and Tests

Create `src/test/java/demo/ControlledCompletionTest.java`:

~~~java
package demo;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class ControlledCompletionTest {

    record Order(String id, long amountCents) {}

    enum Decision {
        APPROVE, REJECT
    }

    enum Outcome {
        APPROVED, REJECTED, REVIEW
    }

    interface RiskGateway {
        CompletableFuture<Decision> assess(Order order);
    }

    interface OrderStatusStore {
        void markApproved(String orderId);
        void markRejected(String orderId);
        void markForReview(String orderId);
    }

    interface CustomerNotifier {
        void sendApproved(String orderId);
        void sendRejected(String orderId);
    }

    static final class CheckoutService {
        private final RiskGateway riskGateway;
        private final OrderStatusStore statuses;
        private final CustomerNotifier notifications;

        CheckoutService(
                RiskGateway riskGateway,
                OrderStatusStore statuses,
                CustomerNotifier notifications) {
            this.riskGateway = riskGateway;
            this.statuses = statuses;
            this.notifications = notifications;
        }

        CompletableFuture<Outcome> checkout(Order order) {
            if (order == null
                    || order.id() == null
                    || order.id().isBlank()
                    || order.amountCents() <= 0L) {
                return CompletableFuture.failedFuture(
                    new IllegalArgumentException(
                        "Invalid order"));
            }

            // CompletableFuture provided by the gateway, not necessarily done yet.
            CompletableFuture<Decision> pending =
                riskGateway.assess(order);

            // handle processes completion; does not block the thread waiting.
            return pending.handle((decision, failure) -> {
                if (failure != null) {
                    statuses.markForReview(order.id());
                    return Outcome.REVIEW;
                }

                if (decision == Decision.APPROVE) {
                    statuses.markApproved(order.id());
                    notifications.sendApproved(order.id());
                    return Outcome.APPROVED;
                }

                if (decision == Decision.REJECT) {
                    statuses.markRejected(order.id());
                    notifications.sendRejected(order.id());
                    return Outcome.REJECTED;
                }

                // Completing with null is not a valid decision.
                throw new IllegalStateException(
                    "RiskGateway returned invalid decision");
            });
        }
    }

    @Mock
    RiskGateway riskGateway;

    @Mock
    OrderStatusStore statuses;

    @Mock
    CustomerNotifier notifications;

    CheckoutService service;

    @BeforeEach
    void setUp() {
        // Do not stub in @BeforeEach: each test builds its own future.
        service = new CheckoutService(
            riskGateway, statuses, notifications);
    }

    @Test
    void approvedBranchWaitsAndStoresBeforeNotifying() {
        Order order = new Order("O-1", 150_000L);
        CompletableFuture<Decision> pending =
            new CompletableFuture<>();

        when(riskGateway.assess(order)).thenReturn(pending);

        CompletableFuture<Outcome> result =
            service.checkout(order);

        verify(riskGateway).assess(order);
        assertFalse(pending.isDone());
        assertFalse(result.isDone());
        verifyNoInteractions(statuses, notifications);

        // Test actively triggers the APPROVE branch.
        assertTrue(pending.complete(Decision.APPROVE));

        assertEquals(Outcome.APPROVED, result.join());

        InOrder orderOfEffects = inOrder(statuses, notifications);
        orderOfEffects.verify(statuses).markApproved("O-1");
        orderOfEffects.verify(notifications).sendApproved("O-1");
    }

    @Test
    void rejectedBranchDoesNotRunApprovedBranch() {
        Order order = new Order("O-2", 20_000L);
        CompletableFuture<Decision> pending =
            new CompletableFuture<>();
        when(riskGateway.assess(order)).thenReturn(pending);

        CompletableFuture<Outcome> result =
            service.checkout(order);

        verifyNoInteractions(statuses, notifications);
        assertTrue(pending.complete(Decision.REJECT));
        assertEquals(Outcome.REJECTED, result.join());

        InOrder orderOfEffects = inOrder(statuses, notifications);
        orderOfEffects.verify(statuses).markRejected("O-2");
        orderOfEffects.verify(notifications).sendRejected("O-2");
        verify(statuses, never()).markApproved(anyString());
        verify(notifications, never()).sendApproved(anyString());
    }

    @Test
    void exceptionalGatewayCompletionUsesReviewBranch() {
        Order order = new Order("O-3", 55_000L);
        CompletableFuture<Decision> pending =
            new CompletableFuture<>();
        when(riskGateway.assess(order)).thenReturn(pending);

        CompletableFuture<Outcome> result =
            service.checkout(order);

        assertFalse(result.isDone());
        verifyNoInteractions(statuses, notifications);

        assertTrue(pending.completeExceptionally(
            new IllegalStateException("risk service offline")));

        assertEquals(Outcome.REVIEW, result.join());
        verify(statuses).markForReview("O-3");
        verifyNoInteractions(notifications);
    }

    @Test
    void laterRequestMayFinishBeforeEarlierRequest() {
        Order first = new Order("O-A", 100_000L);
        Order second = new Order("O-B", 200_000L);

        CompletableFuture<Decision> firstPending =
            new CompletableFuture<>();
        CompletableFuture<Decision> secondPending =
            new CompletableFuture<>();
        when(riskGateway.assess(first)).thenReturn(firstPending);
        when(riskGateway.assess(second)).thenReturn(secondPending);

        CompletableFuture<Outcome> firstResult =
            service.checkout(first);
        CompletableFuture<Outcome> secondResult =
            service.checkout(second);

        verifyNoInteractions(statuses, notifications);

        // B is submitted later but completes first.
        assertTrue(secondPending.complete(Decision.REJECT));
        assertEquals(Outcome.REJECTED, secondResult.join());
        assertFalse(firstResult.isDone());

        // Only afterward does A complete.
        assertTrue(firstPending.complete(Decision.APPROVE));
        assertEquals(Outcome.APPROVED, firstResult.join());

        InOrder orderOfWrites = inOrder(statuses);
        orderOfWrites.verify(statuses).markRejected("O-B");
        orderOfWrites.verify(statuses).markApproved("O-A");
    }

    @Test
    void completingSourceTwiceDoesNotTriggerSecondBranch() {
        Order order = new Order("O-5", 75_000L);
        CompletableFuture<Decision> pending =
            new CompletableFuture<>();
        when(riskGateway.assess(order)).thenReturn(pending);

        CompletableFuture<Outcome> result =
            service.checkout(order);

        assertTrue(pending.complete(Decision.APPROVE));
        assertFalse(pending.complete(Decision.REJECT));
        assertEquals(Outcome.APPROVED, result.join());

        verify(statuses, times(1)).markApproved("O-5");
        verify(notifications, times(1)).sendApproved("O-5");
        verify(statuses, never()).markRejected("O-5");
        verify(notifications, never()).sendRejected("O-5");
    }

    @Test
    void statusFailureDoesNotSendApprovalNotification() {
        Order order = new Order("O-6", 90_000L);
        CompletableFuture<Decision> pending =
            new CompletableFuture<>();
        when(riskGateway.assess(order)).thenReturn(pending);

        IllegalStateException persistenceFailure =
            new IllegalStateException("status store unavailable");
        doThrow(persistenceFailure)
            .when(statuses).markApproved("O-6");

        CompletableFuture<Outcome> result =
            service.checkout(order);

        assertTrue(pending.complete(Decision.APPROVE));

        CompletionException wrapped = assertThrows(
            CompletionException.class, result::join);
        assertSame(persistenceFailure, wrapped.getCause());

        verify(statuses).markApproved("O-6");
        verifyNoInteractions(notifications);
    }

    @Test
    void invalidOrderReturnsFailedFutureWithoutGatewayCall() {
        CompletableFuture<Outcome> result =
            service.checkout(new Order(" ", 100L));

        CompletionException wrapped = assertThrows(
            CompletionException.class, result::join);
        assertInstanceOf(
            IllegalArgumentException.class, wrapped.getCause());
        verifyNoInteractions(
            riskGateway, statuses, notifications);
    }

    @Test
    void alreadyCompletedGatewayMayRunContinuationImmediately() {
        Order order = new Order("O-8", 12_000L);
        when(riskGateway.assess(order)).thenReturn(
            CompletableFuture.completedFuture(Decision.APPROVE));

        // Here completion already existed before the service registered handle.
        CompletableFuture<Outcome> result =
            service.checkout(order);

        assertTrue(result.isDone());
        assertEquals(Outcome.APPROVED, result.join());
        verify(statuses).markApproved("O-8");
        verify(notifications).sendApproved("O-8");
    }
}
~~~

The example has **eight independent tests**, covering: approval, rejection, gateway error, two requests completing out of order, duplicate completion, status persistence failure, invalid input, and an already-completed source future. Each test creates an appropriate `CompletableFuture`; `MockitoExtension` manages `@Mock` fields, while `@BeforeEach` only constructs the real service.

With Maven Surefire supporting JUnit Jupiter:

~~~powershell
mvn -Dtest=ControlledCompletionTest test
~~~

The **expected** result is `8 tests, 0 failures, 0 errors` in a compatible environment. This is expected based on the illustrative code, not a claim that a build was executed in the workspace.

## 5. Pre-Completion Checks: An Important Assertion Often Overlooked

In `approvedBranchWaitsAndStoresBeforeNotifying`:

~~~java
CompletableFuture<Decision> pending =
    new CompletableFuture<>();
when(riskGateway.assess(order)).thenReturn(pending);

CompletableFuture<Outcome> result =
    service.checkout(order);

assertFalse(result.isDone());
verifyNoInteractions(statuses, notifications);
~~~

These assertions confirm:

1. The service received the future but does **not yet** have a risk decision.
2. The result pipeline has not completed yet.
3. The service has not saved the final status and has not sent any notification.

If a bug causes the service to send `sendApproved` **right after calling the gateway**, before receiving the result, `verifyNoInteractions(notifications)` will catch it.

This is a meaningful check because those side effects **are not allowed to occur before the decision**.

**Caution when real code runs on an executor:** in the example, calling `service.checkout(order)` registers the continuation synchronously on the test thread, so right after the method returns we know registration is complete. If `checkout(...)` itself is submitted to another worker, do not call `verifyNoInteractions(...)` too early and assume the worker has already finished the pre-completion steps. Use `Future.get(...)`, a `CountDownLatch` signal, or an explicit synchronization mechanism to confirm **the checkpoint has been reached**.

## 6. Post-Completion Checks: Result and Ordering of Effects

When the test calls:

~~~java
assertTrue(pending.complete(Decision.APPROVE));
assertEquals(Outcome.APPROVED, result.join());
~~~

`complete(...)` changes the state of the source future. `result.join()` waits for **the pipeline returned by the service** to finish, ensuring synchronous steps within the pipeline have completed before the next assertion. Afterward, you can use:

~~~java
InOrder orderOfEffects = inOrder(statuses, notifications);
orderOfEffects.verify(statuses).markApproved("O-1");
orderOfEffects.verify(notifications).sendApproved("O-1");
~~~

In the example contract, saving status before notifying is a reasonable requirement: do not notify that an order is approved if saving status throws an error.

**Do not assert order just because `InOrder` exists.** If business logic allows metrics or auditing to run in any order, requiring them to run before/after an internal getter makes the test brittle without improving reliability.

### `join()` Differs from `get()` When a Future Fails

- `join()` waits for completion and typically throws `CompletionException` when the future completes exceptionally.
- `get()` is an API with checked exceptions such as `InterruptedException` and `ExecutionException`; it can support timeouts via `get(timeout, unit)`.
- Do not assert `IllegalStateException` directly from `result.join()` if the future holds that error; usually you need to inspect `wrapped.getCause()`.

For example:

~~~java
CompletionException wrapped = assertThrows(
    CompletionException.class, result::join);
assertInstanceOf(IllegalStateException.class, wrapped.getCause());
~~~

When the gateway source completes exceptionally, the **contract of `CheckoutService` in the example** intentionally transitions to `Outcome.REVIEW`, so `result.join()` returns normally. By contrast, an exception thrown by `statuses.markApproved(...)` itself **inside the continuation** causes the result future to complete exceptionally; the service does not automatically turn status-saving failures into `REVIEW`. These are two distinct failure modes and must be tested separately.

## 7. Letting B Complete Before A: Testing Independent Branches Regardless of Request Order

Suppose two orders are submitted in sequence:

~~~text
T0: checkout(A) -> future A pending
T1: checkout(B) -> future B pending
T2: complete(B, REJECT)
    -> markRejected(B)
T3: complete(A, APPROVE)
    -> markApproved(A)
~~~

In `laterRequestMayFinishBeforeEarlierRequest`, two distinct source futures allow precise control over completion order:

~~~java
CompletableFuture<Decision> firstPending =
    new CompletableFuture<>();
CompletableFuture<Decision> secondPending =
    new CompletableFuture<>();

when(riskGateway.assess(first)).thenReturn(firstPending);
when(riskGateway.assess(second)).thenReturn(secondPending);

CompletableFuture<Outcome> firstResult =
    service.checkout(first);
CompletableFuture<Outcome> secondResult =
    service.checkout(second);

secondPending.complete(Decision.REJECT);
assertEquals(Outcome.REJECTED, secondResult.join());
assertFalse(firstResult.isDone());

firstPending.complete(Decision.APPROVE);
assertEquals(Outcome.APPROVED, firstResult.join());
~~~

Key insight: this test **does not spawn two threads**. It simulates independent tasks completing in an arbitrary order, thereby verifying that the service does not assume "the earlier request is processed first."

If production has a mechanism enforcing per-key ordering, serial execution, an ordered queue, or transactions, test that with the appropriate execution model/adapter. Two manual futures only prove how the service **reacts to the completion order supplied to it**.

## 8. Exceptional Completion, Duplicate Completion, and Cancellation

### `completeExceptionally(error)`: Deliberately Triggering the Error Branch

~~~java
CompletableFuture<Decision> pending =
    new CompletableFuture<>();
when(riskGateway.assess(order)).thenReturn(pending);

CompletableFuture<Outcome> result =
    service.checkout(order);

pending.completeExceptionally(
    new IllegalStateException("gateway offline"));

assertEquals(Outcome.REVIEW, result.join());
verify(statuses).markForReview(order.id());
~~~

There is no need to make a real executor throw an exception or wait for a gateway timeout to test the error path. The test can decide the exact exception type and the moment it arrives.

### A Second `complete(...)` Does Not Change an Already-Finalized Result

A `CompletableFuture` only completes into one terminal state: value, error, or cancelled. After `pending.complete(APPROVE)` returns `true`, a subsequent `pending.complete(REJECT)` returns `false` and **does not change the result to REJECT**.

This protects the future technically from certain test errors, but **does not by itself prove the business logic is immune to duplicate processing**: a gateway might return **two different futures**, a message broker might deliver **two different events**, or the service might be called twice. Proving real idempotency requires an explicit contract, business keys, and appropriate tests.

### `cancel(...)` Is Not Equivalent to a Gateway Timeout or Rollback

`CompletableFuture.cancel(true)` usually transitions the target future to a cancelled state, and dependent continuations may observe cancellation as exceptional completion. However:

- For a plain `CompletableFuture`, the `mayInterruptIfRunning` parameter does not guarantee stopping an active I/O call or running thread.
- Cancelling the future **returned by the service** does not guarantee cancelling the source future provided by the gateway.
- Late completion after cancellation does not automatically undo side effects that already happened.
- Production policy on timeout/cancel—ignore, retry, manual review, or compensate—must be defined separately.

Do not treat a `completeExceptionally(new TimeoutException(...))` test as a claim that you tested a real HTTP client timeout. It only tests how the service reacts **when given a timeout-style error**.

## 9. Traditional Callbacks: Retaining the Callback and Triggering It via Mockito `Answer`

Not every API returns a `CompletableFuture`. A legacy client may accept a callback:

~~~java
interface DecisionCallback {
    void onApproved();
    void onRejected();
    void onError(Throwable cause);
}

interface LegacyRiskClient {
    void assess(Order order, DecisionCallback callback);
}
~~~

For this style, you can use `doAnswer(...)` or `ArgumentCaptor` to **retain the callback without invoking it immediately**, then choose when to invoke success/failure.

Short snippet in a test that already has `LegacyRiskClient client` and `Order order`:

~~~java
AtomicReference<DecisionCallback> captured =
    new AtomicReference<>();

doAnswer(invocation -> {
    captured.set(invocation.getArgument(
        1, DecisionCallback.class));
    return null;
}).when(client).assess(eq(order), any(DecisionCallback.class));

// Act: service registers callback with the client.
serviceUsingLegacyClient.checkout(order);

assertNotNull(captured.get());
// If required by the contract, verify no side effects yet here.

// Test actively triggers the approved branch when ready.
captured.get().onApproved();
~~~

This is an **illustrative technique snippet**, not something that can be pasted directly into `ControlledCompletionTest` because the complete example's service uses `CompletableFuture`, not `LegacyRiskClient`. When applying it, import `AtomicReference`, the `eq`/`any` matchers, and construct the corresponding service.

Comparison:

| Dependency API | Tool to control completion | What is verified |
| --- | --- | --- |
| Returns `CompletableFuture<Decision>` | `new CompletableFuture<>()` then `complete/completeExceptionally`. | Branch reaction to value, error, or future completion timing. |
| Accepts callback `DecisionCallback` | `ArgumentCaptor` or `doAnswer` to save the callback, then call `onApproved/onError`. | Callback branch is triggered at the right moment. |
| Returns `CompletionStage<T>` | Can return a `CompletableFuture<T>` since it implements `CompletionStage`. | Control completion only through a completable reference owned by the test. |
| Publishes events via broker | Fake broker/consumer or appropriate integration test. | Delivery, duplicate events, and real ordering need separate tests. |

**Do not invoke the callback immediately inside stubbing if the test needs to check the "incomplete" state.** For the callback to be retained, the service must have a chance to register its processing steps before the test triggers it.

## 10. When Using a Real Executor: Add Synchronization, Not Sleeps

The complete example in section 4 intentionally **uses no extra threads**. This removes non-determinism when the goal is only to test branching logic. However, when the requirement is "verify the task runs on an executor," distinguish:

- **Task was submitted** to the executor.
- **Task started** running.
- **Task received the future/callback and registered the continuation**.
- **Pipeline completed**, including side effects belonging to the result future.

If `service.checkout(...)` itself is invoked on a worker thread, the test needs to know when the service call finished registering:

~~~java
ExecutorService executor =
    Executors.newSingleThreadExecutor();

try {
    Future<CompletableFuture<Outcome>> submitted =
        executor.submit(() -> service.checkout(order));

    // Outer future completes: the checkout call has returned.
    CompletableFuture<Outcome> result =
        submitted.get(5, TimeUnit.SECONDS);

    // If the mock gateway returned an incomplete pending future,
    // we can now check pre-completion conditions.
    assertFalse(result.isDone());
    verifyNoInteractions(statuses, notifications);

    pending.complete(Decision.APPROVE);
    assertEquals(Outcome.APPROVED,
        result.get(5, TimeUnit.SECONDS));
} finally {
    executor.shutdownNow();
}
~~~

This is an **add-on snippet** requiring imports `ExecutorService`, `Executors`, `Future`, `TimeUnit`, and variables `service/order/pending/statuses/notifications` from a test with matching context. It demonstrates waiting for **the `checkout` call to return** before asserting; it is not a standalone runnable file.

In complex systems, `CountDownLatch` or `CyclicBarrier` helps pause a task at a known point to force specific interleavings under test. A latch does not by itself turn a unit test into a concurrency proof; the test must **make clear which step it is blocking at** and must have a timeout, cleanup, and deterministic exit condition.

**Avoid these patterns:**

~~~java
// Unreliable: merely hoping the task ran after 100 ms.
// Thread.sleep(100);
// verify(notifications).sendApproved("O-1");

// Not recommended as a pipeline completion check:
// verify(notifications, timeout(1000)).sendApproved("O-1");
~~~

Mockito's `verify(timeout(...))` can be useful in certain eventual-interaction checks, but it does not completely replace **the completion signal returned by the service**, does not clarify branch ordering, and can be environment-dependent. When the service provides a result future, **awaiting that future with a reasonable timeout** is usually both clearer and more stable.

## 11. Common Mistakes

| Mistake | Why it is wrong or brittle | How to fix |
| --- | --- | --- |
| Stubbing the gateway with `completedFuture(APPROVE)` for all tests | Success branch runs immediately; pre-completion state cannot be observed. | Use an incomplete `new CompletableFuture<>()` when timing control is needed. |
| Calling `Thread.sleep` to "wait for the callback" | No guarantee the task reached the expected step. | Have the test call `complete(...)`, or wait on `Future.get`/latch with timeout. |
| Verifying before the worker actually registered the callback | May see "no interactions" simply because the worker hasn't run yet. | Synchronize at a known point before asserting pending state. |
| Sharing one future across multiple tests | Completed futures do not reset; tests depend on run order. | Create a fresh future per test. |
| Checking only `pending.isDone()` after `complete` | Source future is done, not necessarily all dependent steps in an async pipeline. | Assert/await **the service's result future**. |
| Assuming `join` throws the raw source exception | The error may be wrapped in `CompletionException`. | Inspect `getCause()` or the service's error-handling contract. |
| Conflating gateway errors with status-persistence errors | Test fails to distinguish the review branch from a failed pipeline. | Use `completeExceptionally` and `doThrow` on the status mock separately. |
| Using `InOrder` on every helper/getter | Tests break on valid refactors. | Only verify ordering that is part of the contract, e.g., save before notify. |
| Treating completing the source twice as proof of idempotency | Independent requests/events can still cause duplicate processing. | Test idempotency keys and side effects at the appropriate level. |
| Thinking `complete(...)` always runs callbacks on the same thread | Scheduler depends on stage type and registration state. | Keep branch logic tests independent of scheduling; test threading separately if needed. |
| Calling `cancel(true)` and claiming I/O was interrupted | `CompletableFuture` does not guarantee stopping background tasks. | Test the adapter's actual cancel/timeout contract. |
| Using a mock callback but firing it immediately inside `doAnswer` | Leaves no chance to assert the incomplete state. | Capture the callback and invoke it after pre-checks. |

## 12. Practice Exercises and Checklist

Run these independent experiments on `ControlledCompletionTest`:

1. **Incomplete state:** add an assertion before `pending.complete(...)` confirming `sendApproved` has not been called yet. Explain why that moment is under control.
2. **Branch flip:** in `approvedBranchWaitsAndStoresBeforeNotifying`, change `complete(APPROVE)` to `complete(REJECT)` while keeping the success assertions; observe the test fail and adjust expectations to match the contract.
3. **Important order:** temporarily swap `notifications.sendApproved` and `statuses.markApproved` in the service. Watch the `InOrder` test catch the violation; restore the correct code.
4. **Two requests:** submit A and B in order A→B but complete them B→A; add an assertion that B is done while A is still pending.
5. **Gateway error:** use `completeExceptionally(new TimeoutException("risk timeout"))`, confirm the illustrative review branch and no notification. Do not claim this test proves a real network timeout.
6. **Status-saving error:** make `markRejected` throw an exception, then verify the result future fails and `sendRejected` did not run.
7. **Duplicate completion:** call `complete(APPROVE)` twice, then call `completeExceptionally(...)`. Confirm only the first call changes state; explain why idempotency tests for independent requests are still needed.
8. **Already-completed future:** use `completedFuture(REJECT)` and observe that the handler branch may run immediately upon registering `handle`; do not assume every future-returning call defers execution.
9. **Legacy callback:** write a service taking a callback; use `ArgumentCaptor` or `doAnswer` to capture it, assert pre-callback state, then invoke `onApproved`, `onRejected`, and `onError` in separate tests.
10. **Real executor:** run `service.checkout(...)` on a test-managed executor, use `Future.get(timeout)` to confirm registration finished, actively complete the source future, and await the result future. Add executor cleanup in `finally`.

When designing an async test, ask yourself:

- **Who owns the completion point?** Does the test hold an incomplete future or callback to trigger later?
- **Are there pre-completion assertions?** Which side effects are strictly forbidden from occurring yet?
- **Which branch executes after completion?** Value, exceptional completion, or cancellation?
- **Are you awaiting the source future or the result future?** Which step guarantees side effects have finished?
- **What ordering is contractual?** Saving status before sending notification, or only the final outcome?
- **Are there multiple independent requests?** Can they complete out of registration order and still behave correctly?
- **Are real threads involved?** If so, did the test synchronize at a known point and clean up the executor?
- **Are the assertions over-promising?** Simulated completion tests do not prove thread safety, delivery, or real transactions.

**Completion criteria:** learners can independently write tests using an incomplete `CompletableFuture`, assert no side effects prior to completion, actively trigger `complete` and `completeExceptionally`, verify the right branch and important interaction ordering via Mockito, and avoid confusing controlled completion with real concurrency testing.

**Key takeaway:** instead of waiting with `Thread.sleep`, **retain control over when futures/callbacks complete**. Check state beforehand, complete with deliberate values or errors, and assert on **the service's result future** and key interactions. This makes asynchronous unit tests fast, deterministic, readable, and resilient to refactoring.

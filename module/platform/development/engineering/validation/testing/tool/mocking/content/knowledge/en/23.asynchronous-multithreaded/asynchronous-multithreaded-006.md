# `timeout` and `after` in Verification: Scope and Limitations

When a service processes work asynchronously, calls to dependencies may occur after the initial method has already returned. A test writing `verify(publisher).publish("O-42")` immediately after invoking the service can run ahead of the worker thread and fail even when the logic is ultimately right. Mockito provides two timed verification modes, **`timeout(...)`** and **`after(...)`**, to check interactions occurring within a time window.

These two APIs look similar but answer different questions:

- `timeout(500)` waits **at most** 500 milliseconds and stops as soon as the verification condition is met.
- `after(500)` waits the **full** 500 milliseconds and only evaluates the condition at the end.

This difference is especially important when checking **exact invocation counts**, **no invocations**, or **at most a permitted number of invocations**. Using the wrong mode can make a test pass prematurely, miss duplicate calls, or create a race condition.

This lesson belongs to the **Asynchronous and Multithreaded** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module. We will practice with Java, JUnit 5, and Mockito; compare `timeout` and `after`; combine them with `times`, `never`, `atLeast`, and `atMost`; test callbacks running on an executor; use `Future`/`CompletableFuture`/`CountDownLatch`; and understand the limits of time-based testing. The goal is to test **observable behavior** without making tests slow, flaky, or brittle under refactoring.

## 1. Why Standard Verification Can Fail with Async Code

Suppose a service offloads event publishing to an executor:

```java
import java.util.concurrent.Executor;

interface EventPublisher {
    void publish(String eventId);
}

final class AsyncOrderNotifier {
    private final Executor executor;
    private final EventPublisher publisher;

    AsyncOrderNotifier(Executor executor, EventPublisher publisher) {
        this.executor = executor;
        this.publisher = publisher;
    }

    void notifyPaid(String orderId) {
        executor.execute(() -> publisher.publish(orderId));
    }
}
```

Calling `notifyPaid("O-42")` only schedules the work onto the executor. The worker may not have reached `publisher.publish(...)` yet when the test checks:

```java
notifier.notifyPaid("O-42");
verify(publisher).publish("O-42"); // May check too early.
```

This is a race between the JUnit thread and the worker. Mockito does not automatically wait for threads to finish work before `verify(...)` runs. One way to observe an asynchronous call is to use a timed verification mode:

```java
import static org.mockito.Mockito.timeout;
import static org.mockito.Mockito.verify;

notifier.notifyPaid("O-42");
verify(publisher, timeout(500)).publish("O-42");
```

Mockito will wait up to 500 ms for the verification condition to become true. However, before reaching for `timeout`, ask whether the SUT provides a `Future`, `CompletionStage`, callback, or latch that the test can await deterministically. **Waiting for work completion is usually more reliable than waiting for an invocation to appear.**

## 2. Core Difference Between `timeout` and `after`

| Verification mode | How it works | When condition is met early | Appropriate question |
| --- | --- | --- | --- |
| `timeout(500)` | Checks repeatedly for up to 500 ms | Stops immediately once verification passes | "Did this call appear in time?" |
| `after(500)` | Waits the full 500 ms, then runs verification | Does not stop early; always waits the full duration | "At the end of the observation window, what is the invocation count?" |

### `timeout`: Wait Until Met or Expired

```java
verify(publisher, timeout(500)).publish("O-42");
```

If the call happens after 20 ms, verification can pass and return immediately without waiting the full 500 ms. If no matching call occurs, verification waits until the limit and then fails.

### `after`: Wait the Full Period, Then Check

```java
verify(publisher, after(500)).publish("O-42");
```

Verification waits the full 500 ms before evaluating. If the call occurred once during that window, the default `times(1)` condition succeeds; if there was no call, verification fails.

**Remember:** `timeout` is a *deadline for the condition to become true*; `after` is a *delay before evaluating the condition*. Both modes take milliseconds. They do not set HTTP request timeouts, do not cancel tasks, do not bound SUT runtime, and do not replace application-level timeouts.

## 3. Using `timeout` with Async Invocations

When an API simply dispatches a command and returns, a test may need to wait for the event to reach the mock:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.timeout;
import static org.mockito.Mockito.verify;

class AsyncOrderNotifierTimeoutTest {
    @Test
    void observesPublishedEventBeforeDeadline() throws InterruptedException {
        EventPublisher publisher = mock(EventPublisher.class);
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            AsyncOrderNotifier notifier =
                new AsyncOrderNotifier(executor, publisher);

            notifier.notifyPaid("O-42");

            verify(publisher, timeout(500)).publish("O-42");
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(1, TimeUnit.SECONDS);
        }
    }
}
```

The test uses a dedicated executor so it can clean up the thread afterward. `timeout(500)` verifies that `publish("O-42")` is recorded before the deadline expires. If the worker does not run or passes the wrong ID, verification fails.

This example intentionally tests a fire-and-forget call. If `notifyPaid(...)` throws an exception inside the worker, verification usually sees no invocation and eventually fails; in real systems there should be an error handler or completion channel to observe async errors more clearly.

### Avoid Overly Short Timeouts

`timeout(5)` or `timeout(10)` easily fails on CI, busy machines, or under parallel test execution even when the code has no bugs. The deadline should be wide enough to cover scheduling overhead in supported environments. Do not raise it to tens of seconds just to mask a hung task; check the executor, deadlocks, completion conditions, and errors inside the worker.

Mockito timing uses wall-clock time, subject to the JVM and OS scheduler. There is no guarantee that verification will wake up at the exact final millisecond.

## 4. Using `after` to Check Invocation Count at the End of an Observation Window

Suppose the system is required to emit exactly one event within 300 ms. If you only write:

```java
verify(publisher, timeout(300).times(1)).publish("O-42");
```

verification can pass right after the first call. If the worker emits a duplicate event shortly afterward, the test has already exited verification and may miss the bug.

When you need to check **the exact invocation count at the end of an observation window**, use:

```java
verify(publisher, after(300).times(1)).publish("O-42");
```

Mockito waits the full 300 ms and then verifies the total matching invocation count at check time. If there were zero calls or two calls, `times(1)` fails.

| Goal | Example | Condition verified |
| --- | --- | --- |
| At least one call within deadline | `timeout(500).atLeast(1)` | Stops as soon as at least one is seen |
| Reach two calls as soon as possible | `timeout(500).times(2)` | Stops when the count equals two on a check |
| Exactly one call at end of window | `after(500).times(1)` | Waits 500 ms, then counts exactly |
| At most two calls at end of window | `after(500).atMost(2)` | Waits 500 ms, then checks it does not exceed two |
| No matching calls at end of window | `after(500).never()` | Waits 500 ms, then verifies count is 0 |

**Note on "exactly once":** `after(500).times(1)` only checks the invocation history recorded by the mock when time expires. It does not guarantee there will be no second call in the future after verification completes. To test a longer lifecycle, you must clearly define when work finishes or which observation window needs protection.

## 5. `never()` and a Common Mistake with `timeout`

`never()` is equivalent to `times(0)`: the verification condition is satisfied when no matching calls have occurred yet. Because that condition is true right at the start if the mock has received no calls, the following expression **does not wait to observe a period with no calls**:

```java
// Do not use this to prove no event occurred during 500 ms:
verify(publisher, timeout(500).never()).publish(any());
```

`timeout(500).never()` can pass immediately because the call count is currently 0. An event arriving 100 ms later will not retroactively fail an already-passed verification.

To wait the full observation window and then verify no calls occurred:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.after;
import static org.mockito.Mockito.verify;

verify(publisher, after(500).never()).publish(any());
```

In this example, the general `any()` also matches `null`; if you use `anyString()`, the matcher only matches non-null strings per Mockito's matcher behavior. Pick the matcher matching the exact scope you want to forbid.

### Forbidding One Method or All Interactions?

`after(500).never()` is attached to **one specific invocation**:

```java
verify(publisher, after(500).never()).publish(any());
```

It forbids `publish(...)` calls matching the matcher in the inspected history. If the mock also has `flush()` or `close()` methods, those methods are outside this assertion.

`verifyNoInteractions(mock)` is a different API and does not accept a `VerificationMode` like `after(...)`. If the requirement is "no interactions at all with the object during the observation window," design the test with a fresh mock, control the worker via a latch/future, and verify the relevant methods per contract; do not assume `after(...).never()` automatically covers every method on the mock.

## 6. Scope of `after`: Invocation History Does Not Automatically Reset

A common misconception: `after(300)` **does not create a fresh counter solely for invocations appearing after `verify` was called**. Mockito inspects the mock's invocation history when verification runs. Calls that happened earlier may also be counted.

For example, if the mock already received `publish("O-42")` once before verification started, then:

```java
verify(publisher, after(300).times(1)).publish("O-42");
```

can still pass after waiting 300 ms even if no new call occurred during those 300 ms. It verifies the total matching invocations in the history at check time, not "counting only new events inside the window."

To give an observation-window test a clear meaning:

- Create a fresh mock per test whenever possible.
- Start the worker after the test has finished setup.
- Use `CountDownLatch`/`Future` to confirm the worker is in the expected state.
- Do not call `reset(mock)` mid-test just to zero the counter; `reset` clears both stubbing and history, potentially hiding prior interactions.
- If you genuinely need to discard history before a measurement phase, understand that `clearInvocations(mock)` clears only invocation history and not stubbing; use it only when the measurement boundary is explicitly stated.

In the examples below, the mock is freshly created in the test and has no prior invocations before the observation window.

## 7. Deterministic Example for `after(...).never()` Using `CountDownLatch`

Suppose we want to prove the worker **does not emit an event before being released**. Instead of just starting the worker and hoping it hasn't run yet, use a latch to control timing:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.after;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.timeout;
import static org.mockito.Mockito.verify;

class DelayedEventTest {
    @Test
    void eventIsAbsentUntilWorkerIsReleased() throws Exception {
        EventPublisher publisher = mock(EventPublisher.class);
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch workerReady = new CountDownLatch(1);
        CountDownLatch releaseWorker = new CountDownLatch(1);

        try {
            Future<?> task = executor.submit(() -> {
                workerReady.countDown();
                releaseWorker.await();
                publisher.publish("O-42");
                return null;
            });

            assertTrue(workerReady.await(1, TimeUnit.SECONDS));

            // Worker is ready but still blocked; within 100 ms
            // there must be no publish calls.
            verify(publisher, after(100).never()).publish(any());

            releaseWorker.countDown();
            task.get(1, TimeUnit.SECONDS);

            verify(publisher).publish("O-42");
        } finally {
            releaseWorker.countDown();
            executor.shutdownNow();
            executor.awaitTermination(1, TimeUnit.SECONDS);
        }
    }
}
```

Why this example is more reliable than placing `after(100).never()` directly after `executor.execute(...)`:

1. `workerReady` indicates the worker has started and reached the wait point.
2. `releaseWorker` holds the worker back, so we do not depend on scheduler speed hoping it hasn't called the mock yet.
3. `after(100).never()` observes a period with no invocations while the worker remains blocked.
4. The test releases the worker, awaits the `Future` to finish, and then verifies the event was published.
5. `finally` always releases the latch and stops the executor even if an assertion fails.

The 100 ms duration here is an **observation window chosen for the example**, not a real-time guarantee. If you only need to prove the worker is blocked before the latch, the latch assertion itself is already strong synchronization evidence; `after` is used to illustrate checking invocation history over a time interval.

## 8. `timeout(...).times(1)` Can Miss Duplicate Invocations

Suppose a consumer has a bug that emits the same event twice, with the second occurring shortly after the first. With:

```java
verify(publisher, timeout(500).times(1)).publish("O-42");
```

Mockito can observe the first call, see `times(1)` satisfied, and exit verification immediately. The second call can occur **after verification has returned**; the test still passes.

If the contract is "by the end of the 500 ms window there must be exactly one event," use:

```java
verify(publisher, after(500).times(1)).publish("O-42");
```

This waits the full duration and checks the exact count. Make sure as well that:

- The expected event has enough time to appear before the window closes.
- There are no stale invocations from setup or a previous test.
- The worker can no longer emit events after the window closes if the goal is to verify the whole lifecycle.

**Do not use `timeout(...).times(1)` as an anti-duplicate check.** It is suitable for confirming at least one matching call within a deadline; verifying end-of-window counts requires `after(...)` or synchronizing with completion and then running a normal verify.

## 9. `atLeast`, `atMost`, and Combining with Time

Mockito allows combining verification modes:

```java
verify(listener, timeout(500).atLeast(2)).onMessage(any());
verify(listener, after(500).atMost(3)).onMessage(any());
verify(listener, after(500).times(2)).onMessage(any());
```

Meaning:

- `timeout(500).atLeast(2)`: waits until at least two invocations are seen or the deadline expires. Once two exist, verification can pass immediately; a third call afterward is not checked by this verify call.
- `after(500).atMost(3)`: waits the full 500 ms, then confirms total matching invocations do not exceed three. Having 0, 1, 2, or 3 passes `atMost(3)`.
- `after(500).times(2)`: waits the full 500 ms, then confirms exactly two invocations.

### Trap with "At Most" Combined with `timeout`

Avoid writing:

```java
// Does not wait 500 ms to see if calls exceed the limit:
verify(listener, timeout(500).atMost(3)).onMessage(any());
```

When zero invocations have occurred yet, "at most three" is already true immediately. `timeout` can finish before any message arrives, thus failing to guard the observation window.

Likewise, `timeout(500).never()` is unsuitable for confirming absence. For negative conditions or upper bounds that need evaluation after a period of time, use `after(...)` or synchronize with lifecycle completion and run normal verification.

| Condition | Better mode | Reason |
| --- | --- | --- |
| At least one event within deadline | `timeout(...).atLeast(1)` | Wants to stop early once an event arrives |
| Wait for a minimum number of events to continue | `timeout(...).times(n)`/`atLeast(n)` | No need to wait out the deadline once reached |
| No events during the window | `after(...).never()` | Zero-call condition is true at the start so `timeout` shouldn't be used |
| Exactly N events at the end of the window | `after(...).times(n)` | Catches both too few and too many |
| At most N events at the end of the window | `after(...).atMost(n)` | Only needs to guard the upper bound |

## 10. When the Window Starts and Ends

The timer in `timeout(...)` or `after(...)` starts when the verification mode is executed, not automatically when the application initializes or when a message is enqueued.

For example:

```java
notifier.notifyPaid("O-42");
// The work may already be queued here.

verify(publisher, timeout(500)).publish("O-42");
```

The deadline begins when Mockito executes verification. If you want to measure from enqueue time, record that timestamp in the test or control the lifecycle with a latch/future. Do not treat the start time of the test method as an implicit reference point.

With `after(500)`, the evaluation interval also begins when verification is called. Invocations that occurred before that point are still in the mock's history and can be counted. If a test needs to observe a specific phase after a condition has been met, create a dedicated mock for that phase or manage the invocation milestone explicitly.

## 11. Prefer `Future`/`CompletableFuture` When a Completion Signal Exists

If the API returns a `Future` or `CompletionStage`, Mockito's `timeout` is usually unnecessary for awaiting the call. You can await task completion with a timeout synchronously and then verify normally.

Example service returning `CompletableFuture`:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

final class FutureOrderNotifier {
    private final Executor executor;
    private final EventPublisher publisher;

    FutureOrderNotifier(Executor executor, EventPublisher publisher) {
        this.executor = executor;
        this.publisher = publisher;
    }

    CompletableFuture<Void> notifyPaid(String orderId) {
        return CompletableFuture.runAsync(
            () -> publisher.publish(orderId),
            executor
        );
    }
}
```

Test:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class FutureOrderNotifierTest {
    @Test
    void waitsForCompletionThenVerifies() throws Exception {
        EventPublisher publisher = mock(EventPublisher.class);
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            FutureOrderNotifier notifier =
                new FutureOrderNotifier(executor, publisher);

            notifier.notifyPaid("O-42").get(1, TimeUnit.SECONDS);

            // Future has completed, so no polling verification is needed.
            verify(publisher).publish("O-42");
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(1, TimeUnit.SECONDS);
        }
    }
}
```

`get(1, TimeUnit.SECONDS)` waits for completion for up to one second; if the task throws an exception, the error is surfaced to the test via `ExecutionException`. This is usually a stronger signal than just observing a mock invocation, because it also indicates the async task finished.

### Completion of a Stage Does Not Always Mean Final Delivery

If a `CompletableFuture` only represents **putting a notification into a queue**, the future completes when enqueuing succeeds rather than when the email/SMS has been delivered. Tests must understand the stage's contract:

- `submitted`/`accepted`: request accepted.
- `queued`: work entered the queue.
- `delivered`: delivery confirmation received as defined by the provider.
- `read/opened`: user-level event, if supported by the provider.

Await the future matching the lifecycle promised by the API, without over-interpreting the result.

## 12. Use `CountDownLatch` to Control Timing, Not `sleep`

`Thread.sleep(100)` in tests often creates races: the worker might finish before the sleep, or not yet be scheduled by the time the test wakes up. A latch expresses a concrete synchronization condition.

For example:

```java
CountDownLatch published = new CountDownLatch(1);

executor.execute(() -> {
    publisher.publish("O-42");
    published.countDown();
});

assertTrue(published.await(1, TimeUnit.SECONDS));
verify(publisher).publish("O-42");
```

This snippet assumes `publisher` and `executor` are already created and the test imported `assertTrue`. The latch is decremented after the invocation; when `await` returns true, the test knows the worker has passed the synchronization point. If the worker can throw before `countDown`, put `countDown` in `finally` and propagate errors via a `Future` or error channel so the test does not confuse "task stopped" with "task succeeded."

### `CountDownLatch` and `timeout` Answer Two Different Questions

- Latch: **has a specific synchronization event occurred?**
- `timeout`: **has Mockito observed a matching invocation within the deadline?**

Both can be used if each protects a different contract. But if a latch already guarantees the task finished after publishing, verification can usually use plain `verify(...)`; there is no need to add `timeout` just to repeat the wait.

## 13. Do Not Rely on `timeout` to Verify Order Across Multiple Threads

Suppose a service emits two events:

```java
publisher.publish("STARTED");
publisher.publish("COMPLETED");
```

If both calls occur synchronously on the same thread, order can be checked with `InOrder`. But if they are emitted from different workers, execution scheduling can vary. Two statements:

```java
verify(publisher, timeout(500)).publish("STARTED");
verify(publisher, timeout(500)).publish("COMPLETED");
```

only verify that each invocation appeared before its respective verification's deadline. They **do not by themselves prove** the actual execution order between the two events.

If ordering is a contract, then:

1. Design the SUT to serialize steps that require ordering, such as a partitioned queue or a single-threaded executor.
2. Wait on completion/latches at boundary points.
3. After the threads finish, use `InOrder` to verify invocation order on the mock.

Do not use short intervals between two `timeout`s as a way to infer ordering. That is reasoning based on scheduler timing, not a guaranteed happens-before relationship.

## 14. Thread Safety and Mock State

Mockito can record mock calls from worker threads in standard scenarios. Still, tests should follow these rules:

- **Stub before starting workers.** Do not modify stubbing while another thread is calling the same mock.
- **Wait for workers to stop or reach a sync point before teardown.** If a task continues running after the test ends, it can affect shared mocks or resources of subsequent tests.
- **Do not share mocks across parallel tests** unless synchronization is explicitly designed. Creating separate mocks per test is usually simpler.
- **Do not share one `ArgumentCaptor` across multiple threads capturing concurrently** and then assume stable ordering if that ordering is not synchronized.
- **Do not call `reset(mock)` while workers are still active.** Reset clears stubbing and invocation history, which can produce timing-dependent results.
- **Do not verify before stubbing is complete** or while another thread is configuring the mock.

Mockito verification can observe recorded invocations, but it is not a general-purpose synchronization tool for all application state variables. If a worker updates a shared `ArrayList` and then calls a mock, passing verification **should not be used as a substitute** for synchronizing memory visibility of that list. Use `Future`, latches, queues, or proper concurrent structures to establish happens-before relationships.

## 15. `timeout` Is Not a Task Timeout

The snippet:

```java
verify(publisher, timeout(500)).publish("O-42");
```

does not:

- Cancel the task if the worker does not call the mock after 500 ms.
- Interrupt the running thread.
- Set timeouts on HTTP/SMTP/database calls.
- Guarantee the queue has drained.
- Guarantee all processing after `publish(...)` has finished.
- Guarantee no later invocation occurs after verification passes.

If the timeout expires, Mockito reports a verification failure; **the background task may still keep running**. Tests must manage executors, futures, cancellation, or shutdown per lifecycle. Do not treat a failed assertion as a thread cleanup mechanism.

Bad example:

```java
// Easy to leak workers if verify fails and the test doesn't clean up the executor:
executor.execute(() -> notifier.notifyPaid("O-42"));
verify(publisher, timeout(100)).publish("O-42");
```

Better example:

```java
try {
    executor.execute(() -> notifier.notifyPaid("O-42"));
    verify(publisher, timeout(500)).publish("O-42");
} finally {
    executor.shutdownNow();
    executor.awaitTermination(1, TimeUnit.SECONDS);
}
```

Even the better example must choose an appropriate shutdown policy. `shutdownNow()` sends interrupts to tasks; if tasks must finish normally, call `shutdown()` followed by `awaitTermination(...)`, then consider `shutdownNow()` upon expiration. What matters is that **every passing and failing test path has explicit cleanup**.

## 16. When to Use `timeout`, `after`, a Latch, or a Future?

| Tool | Use when | Limitations |
| --- | --- | --- |
| `verify(mock, timeout(ms))` | Fire-and-forget API; need to wait for an invocation on the mock within a deadline | Can pass early; does not protect against late duplicates |
| `verify(mock, after(ms))` | Need to evaluate invocation count after an observation window | Waits the full duration; depends on wall clock and mock history |
| `Future.get(timeout, unit)` | Executor returns a `Future`; need to know task succeeded or failed | Only applicable when you have a handle to the task |
| `CompletableFuture`/`CompletionStage` | Async API with a completion signal | Must understand whether stage represents accepted, queued, or completed |
| `CountDownLatch` | Need to synchronize at a specific event or hold a worker in a deterministic state | Must manage count and release to avoid deadlocks |
| `CyclicBarrier`/`Phaser` | Multiple threads need to meet at a synchronization point | More complex if only a single signal is needed |
| `Thread.sleep` | Almost never suitable as a waiting mechanism in unit tests | Slow, racy, creates no synchronization relationship |

### Quick Selection Rules

1. **Have a completion handle?** Await `Future`/`CompletionStage` with a deadline, then verify normally.
2. **Only need to know if an invocation arrived?** Use `timeout(...)`.
3. **Need to confirm absence or an upper bound over a window?** Use `after(...)`, with a fresh mock and clear observation start.
4. **Need to control ordering/threads?** Use a latch, barrier, or controllable executor.
5. **Need to test time-based logic (retry after 5 seconds, scheduler)?** Inject `Clock`/scheduler or use virtual time if supported, avoiding real-time waits in every unit test.

## 17. Common Mistakes When Using `timeout` and `after`

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `timeout(500).never()` to assert no calls | Zero-call condition can hold immediately and pass early | Use `after(500).never()` |
| Using `timeout(500).atMost(1)` to check against duplicate sends | "At most one" is true when count is 0; can pass early | Use `after(...).atMost(1)` or synchronize then verify |
| Using `timeout(...).times(1)` to guarantee once across the entire lifecycle | Can pass after the first call and miss late calls | Use `after(...).times(1)` for a defined window or await completion then verify |
| Thinking `after(500)` only counts new calls after verify starts | Old invocations may also be counted | Use a fresh mock, clear invocation milestone, or intentional `clearInvocations` |
| Using deadlines of a few milliseconds | Flaky on CI/busy machines | Use a generous deadline, prefer latches/futures |
| Using `Thread.sleep` instead of synchronization | Unknown how far the worker actually got | Use latches/futures/barriers |
| Assuming timeout cancels the task | Worker may still run after test fails | Manage executor/cancellation separately |
| Verifying multiple methods on a mock before workers stop | Results vary with races | Synchronize or await completion before final verification |
| Using `after` to check "no interactions with the whole mock" | Only one method/argument is verified | Identify and verify each contract method explicitly |
| Using `InOrder` with multiple timeouts to infer ordering | Deadlines on individual verifies do not create happens-before | Synchronize threads then verify order |
| Skipping executor cleanup when assertions fail | Threads survive and pollute subsequent tests | `try/finally`, shutdown, and await termination |
| Treating an occurred invocation as completed work | Processing after the invocation may still be running | Wait on a separate completion signal |

## 18. Side-by-Side Comparison on the Same Scenario

Suppose a fresh `EventPublisher` mock has received no calls yet; a worker will emit exactly one event within 200 ms. The following verifications are not equivalent:

```java
// A. Wait until one event arrives; can pass right when the first event arrives.
verify(publisher, timeout(200).times(1)).publish("O-42");

// B. Wait the full 200 ms; at the end of the window there must be exactly one event.
verify(publisher, after(200).times(1)).publish("O-42");

// C. Wait the full 200 ms; there must be no events in mock history.
verify(publisher, after(200).never()).publish(any());

// D. Unsuitable for checking a period without events:
verify(publisher, timeout(200).never()).publish(any());
```

Do not run all four verifications sequentially on **the same mock** as an actual test: they are alternative examples for comparing semantics. After A, B, or C, invocation history persists and affects subsequent verifications.

| Example | Waits full 200 ms? | Can pass before an event arrives? | Catches a second event arriving late in the window? |
| --- | --- | --- | --- |
| A `timeout(200).times(1)` | Not necessarily | No, because it demands exactly one | Uncertain; may have stopped after the first event |
| B `after(200).times(1)` | Yes | No if no event arrives | Yes, if the second event is recorded before the final check |
| C `after(200).never()` | Yes | Yes if no event arrives in the window | Not applicable; any matching event fails |
| D `timeout(200).never()` | Not necessarily | Immediately while no event exists | No; may pass before the event arrives |

## 19. Self-Check Questions

**Question 1.** What is the most important difference between `timeout(500)` and `after(500)`?

**Answer:** `timeout` stops as soon as the verification condition is met, whereas `after` waits the full 500 ms before checking. One waits until met; the other waits until evaluation time.

**Question 2.** Why is `timeout(500).never()` unsuitable for proving there are no calls within 500 ms?

**Answer:** When there are no invocations yet, `never()` is already satisfied immediately. `timeout` can pass before an event arrives. Use `after(500).never()` to evaluate after the entire wait period.

**Question 3.** When can `timeout(500).times(1)` miss a duplicate?

**Answer:** When the first invocation arrives, verification passes and returns immediately; a second invocation occurring afterward is no longer observed by this verify call. Use `after(...).times(1)` for a defined window or wait for task completion then verify.

**Question 4.** Does `after(500).times(1)` count only invocations that occur after verification begins?

**Answer:** No. Mockito inspects the mock's invocation history; calls that occurred before `verify` started can still be counted.

**Question 5.** If a service returns `CompletableFuture`, is `verify(timeout(...))` always necessary?

**Answer:** Usually not. Wait for the future to complete with `get(timeout, unit)` or `join()` per contract, then use normal `verify(...)`. Use timed verification only if what needs testing is that an invocation arrives before a deadline and a completion handle is insufficient to express that.

**Question 6.** Does Mockito `timeout(500)` cancel the worker if no invocation is seen?

**Answer:** No. It only fails verification after the wait period. Executor, task cancellation, and cleanup remain the responsibility of the test/application.

**Question 7.** Does `after(300).never()` prove that no method on the mock was called?

**Answer:** No. It verifies one specific method with specific matchers. Other methods are not covered by that assertion; `verifyNoInteractions` does not accept a timed verification mode.

**Question 8.** Why should you avoid `Thread.sleep(100)` followed by verify?

**Answer:** Sleep does not tell you whether the worker finished or was delayed by the scheduler; it produces slow and flaky tests. Use `Future`, a latch, or an explicit synchronization mechanism.

**Key takeaway:** `timeout(ms)` waits **at most** until verification passes and can stop early; `after(ms)` waits the **full duration** before evaluating invocation history. Therefore, use `timeout` to wait for an event to appear, and `after` when checking counts or absence at the end of a window. Both rely on wall-clock time and do not cancel tasks, synchronize the whole application, or replace `Future`/`CompletableFuture`/`CountDownLatch`. Choose the tool matching the contract under test, manage executor lifecycles properly, and verify only necessary interactions so async Java tests remain reliable under parallel runs and refactoring.

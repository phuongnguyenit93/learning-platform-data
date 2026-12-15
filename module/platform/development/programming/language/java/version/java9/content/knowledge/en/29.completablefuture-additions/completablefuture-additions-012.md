# Testing Races Between Normal Completion and Expiration

## 1. Two Ways of Finishing Competing on One CompletableFuture

A CompletableFuture<T> can receive only one final outcome: completing normally with a value, completing exceptionally with an error, or being cancelled. When a task has a deadline, two events can occur nearly simultaneously:

- The task finishes normally and calls complete(value).
- The timer expires and requests completing the future via timeout.

This is a race. Whichever side successfully completes the future first determines the final state. Subsequent completions cannot overwrite the finalized outcome.

Java 9 adds two methods on CompletableFuture to attach timeout behavior directly to the future:

- orTimeout(timeout, unit): if the future has not completed when time expires, completes it exceptionally with TimeoutException.
- completeOnTimeout(value, timeout, unit): if the future has not completed when time expires, completes it normally with a fallback value.

Both methods return the very CompletableFuture object they were called on. They mutate that future's state, so everywhere sharing the future observes the same race winner.

## 2. orTimeout: When Timeout Wins, the Future Completes Exceptionally

Example:

~~~java
CompletableFuture<String> result = new CompletableFuture<>();

result.orTimeout(2, TimeUnit.SECONDS);
~~~

If a task calls result.complete("done") before the timer wins, the future completes normally. If the deadline wins first, the future completes exceptionally with TimeoutException.

Once the timeout has won:

- result.isDone() returns true.
- result.isCompletedExceptionally() returns true.
- result.isCancelled() returns false; a timeout is not cancellation.
- result.join() throws CompletionException, with TimeoutException as its cause.
- result.complete("late") returns false, because the future already has a final outcome.

With get(), an exceptional error is wrapped in ExecutionException; inspect the cause via getCause().

orTimeout does not return a new future representing the timeout. It attaches the timeout to the current future itself and returns that future. This is something to watch out for when multiple components share one CompletableFuture.

## 3. completeOnTimeout: When Timeout Wins, a Fallback Value Is Used

If the application wants to use a default value when time expires, use:

~~~java
CompletableFuture<String> result = new CompletableFuture<>();

result.completeOnTimeout("fallback", 2, TimeUnit.SECONDS);
~~~

If the future has not completed when the timeout occurs, it completes normally with "fallback". In that case:

- join() returns the fallback value.
- isDone() is true.
- isCompletedExceptionally() is false.
- A subsequent complete("late") returns false.

The fallback value may be null because CompletableFuture allows normal completion with null. Only use null if your application's API contract treats null as a valid result.

completeOnTimeout also mutates the future it is called on. If multiple components share the future, all of them will observe the fallback value when the timeout wins.

## 4. The Race: Whichever Completes First Wins

Completion calls on CompletableFuture are coordinated atomically. When multiple parties try to complete a future at the same time, only one can transition the future's state from incomplete to completed.

Example of manual completion:

~~~java
CompletableFuture<String> future = new CompletableFuture<>();

boolean first = future.complete("normal");
boolean second = future.complete("late");

System.out.println(first);  // true
System.out.println(second); // false
System.out.println(future.join()); // normal
~~~

In a real race between complete and timeout:

- If complete(value) wins, it returns true; the later timeout does not change the result.
- If timeout wins, the future is already completed according to the timeout policy; complete(value) returns false.
- If a party calls completeExceptionally or cancel first, other completions likewise cannot alter the finalized state.

Do not assume a winner solely from scheduled timings. Two tasks with the same deadline can be executed by the scheduler in different orders depending on system load, thread latency, and actual timing.

## 5. Timeout Does Not Automatically Stop Background Work

Suppose a future is created from a task:

~~~java
CompletableFuture<Result> request =
        CompletableFuture.supplyAsync(this::callRemoteService);

request.orTimeout(2, TimeUnit.SECONDS);
~~~

If the timeout occurs after 2 seconds, the `request` future completes exceptionally. However, the callRemoteService invocation does not automatically stop merely because the future timed out. The background task may still be running, continuing to use CPU, hold sockets, or produce side effects.

Similarly, completeOnTimeout can return a fallback value to the caller while the background task continues. When the background task finishes late, its result cannot overwrite the future already completed with the fallback.

If you need to genuinely stop the work, design cancellation separately: keep a handle to the task/executor, use a timeout or cancellation token that the work can check, close appropriate resources, and handle the stopping state. CompletableFuture's timeout only decides the future's result; it is not a universal cancellation mechanism for all tasks.

## 6. get(timeout, unit) Differs from orTimeout

The following two snippets behave differently:

~~~java
value = future.get(2, TimeUnit.SECONDS);
~~~

and:

~~~java
future.orTimeout(2, TimeUnit.SECONDS);
value = future.get();
~~~

get(timeout, unit) only bounds how long the calling thread waits for the result. If the wait expires, the `get` call itself throws TimeoutException; the future itself may remain pending and complete later.

By contrast, orTimeout places a timeout on the future. When the timeout wins, the future transitions to the exceptional state with TimeoutException. All consumers observing the same future see that state.

| API | What times out? | Is the original future completed by the timeout? |
|---|---|---|
| get(timeout, unit) | The calling thread's wait | No |
| orTimeout(timeout, unit) | The future's own result | Yes, exceptionally |
| completeOnTimeout(value, timeout, unit) | The future's own result | Yes, normally with fallback |

If only one caller needs its own deadline while other callers still want to wait for the original task, do not apply a timeout directly to the shared future.

## 7. Using copy() to Isolate Timeouts per Caller

Java 9 adds CompletableFuture.copy(). This method creates another future reflecting the source future's result. You can apply a timeout to the copy to bound one caller's wait time without causing the source future to complete due to that timeout:

~~~java
CompletableFuture<Result> source = callRemoteService();

CompletableFuture<Result> callerView =
        source.copy().orTimeout(2, TimeUnit.SECONDS);
~~~

If callerView times out, `source` can remain pending and complete later. The copy continues holding its own timeout state; a late result from the source cannot overwrite the already completed copy.

copy() neither duplicates background work nor cancels the source. It creates a separate future to observe the result. If the source completes first, the source's result or error is propagated to the copy.

Use this approach when the deadline belongs to a single caller or one processing branch. If the timeout is the policy for the entire task and every consumer must receive the same timeout, you can apply orTimeout directly to the original future.

## 8. Testing Races Without Depending on Which Side Wins

A good test should verify both controlled scenarios:

1. Normal completion before timeout: the normal result is preserved.
2. Timeout before result: the timeout is preserved and late completion is rejected.

You can then create a real race with two tasks scheduled near the same time. Do not assert that one specific side always wins; instead, verify consistency: if `complete` returns true then the outcome is the normal value, whereas if timeout wins then the outcome is timeout. There is only one final state.

Avoid using Thread.sleep as the primary synchronization mechanism in tests. Use CountDownLatch, CyclicBarrier, ScheduledExecutorService, or appropriate synchronization primitives to coordinate start times. Timeouts are scheduler-based mechanisms, not hard real-time clocks; tests should allow adequate margins and not depend on single-millisecond precision.

## 9. Runnable Java Example: Both Winners and 20 Races

The following program tests normal completion, exceptional timeout, normal fallback, timeout isolation with copy(), and 20 races between manual completion and timeout.

The race-checking part does not require either timeout or manual completion to win at a fixed ratio. It only verifies that the final value always matches whichever side successfully completed the future.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public class CompletableFutureTimeoutRaceDemo {
    public static void main(String[] args) throws Exception {
        normalCompletionWins();
        timeoutWins();
        fallbackWins();
        timeoutOnCopyDoesNotCompleteSource();
        checkCompletionRace();
    }

    private static void normalCompletionWins() {
        CompletableFuture<String> future = new CompletableFuture<>();
        future.orTimeout(1, TimeUnit.MINUTES);
        boolean accepted = future.complete("normal");
        System.out.println("normal completion accepted = " + accepted);
        System.out.println("normal result = " + future.join());
    }

    private static void timeoutWins() {
        CompletableFuture<String> future = new CompletableFuture<>();
        future.orTimeout(1, TimeUnit.MILLISECONDS);
        try {
            future.join();
        } catch (CompletionException ex) {
            System.out.println("timeout cause = "
                    + ex.getCause().getClass().getSimpleName());
        }
        System.out.println("late completion accepted = "
                + future.complete("late"));
        System.out.println("timeout is cancelled = " + future.isCancelled());
    }

    private static void fallbackWins() {
        CompletableFuture<String> future = new CompletableFuture<>();
        future.completeOnTimeout("fallback", 1, TimeUnit.MILLISECONDS);
        System.out.println("fallback result = " + future.join());
        System.out.println("late completion accepted after fallback = "
                + future.complete("late"));
    }

    private static void timeoutOnCopyDoesNotCompleteSource() {
        CompletableFuture<String> source = new CompletableFuture<>();
        CompletableFuture<String> timedCopy =
                source.copy().orTimeout(1, TimeUnit.MILLISECONDS);
        try {
            timedCopy.join();
        } catch (CompletionException ex) {
            System.out.println("copy timeout cause = "
                    + ex.getCause().getClass().getSimpleName());
        }
        System.out.println("source done after copy timeout = " + source.isDone());
        source.complete("source result");
        System.out.println("source result = " + source.join());
    }

    private static void checkCompletionRace() throws Exception {
        ScheduledExecutorService scheduler = Executors.newScheduledThreadPool(2);
        int attempts = 20;
        try {
            for (int i = 0; i < attempts; i++) {
                CompletableFuture<String> future = new CompletableFuture<>();
                future.orTimeout(2, TimeUnit.MILLISECONDS);
                AtomicBoolean manualAccepted = new AtomicBoolean();
                java.util.concurrent.ScheduledFuture<?> contender = scheduler.schedule(
                        () -> manualAccepted.set(future.complete("manual")),
                        2, TimeUnit.MILLISECONDS);

                String outcome;
                try {
                    outcome = future.join();
                } catch (CompletionException ex) {
                    if (!(ex.getCause() instanceof TimeoutException)) {
                        throw ex;
                    }
                    outcome = "timeout";
                }
                contender.get(1, TimeUnit.SECONDS);
                if (manualAccepted.get() != "manual".equals(outcome)) {
                    throw new AssertionError("Completion winner was inconsistent");
                }
            }
        } finally {
            scheduler.shutdownNow();
        }
        System.out.println("races checked = " + attempts);
        System.out.println("single winner invariant = true");
    }
}
~~~

Save the source code in CompletableFutureTimeoutRaceDemo.java, compile and run with Java 9 or later:

~~~bash
javac --release 9 -Xlint:all CompletableFutureTimeoutRaceDemo.java
java CompletableFutureTimeoutRaceDemo
~~~

Output:

~~~text
normal completion accepted = true
normal result = normal
timeout cause = TimeoutException
late completion accepted = false
timeout is cancelled = false
fallback result = fallback
late completion accepted after fallback = false
copy timeout cause = TimeoutException
source done after copy timeout = false
source result = source result
races checked = 20
single winner invariant = true
~~~

The first two cases are controlled to verify normal completion and timeout winning respectively. The final loop creates 20 near-simultaneous races; the winner may vary with execution scheduling, yet the check guarantees the outcome is always consistent with the successful completion. The program was compiled with javac --release 9 -Xlint:all and stdout was verified.

## 10. Common Mistakes

- Assuming timeout cancels the background task: orTimeout and completeOnTimeout only complete the future; they do not automatically stop running work.
- Applying a timeout to a shared future: every consumer of that future sees the timeout state. Use copy() if the deadline belongs to only one caller.
- Confusing get(timeout, unit) with orTimeout: one bounds the wait call, the other mutates the future's state.
- Assuming late completion overwrites the fallback: once timeout has won, complete returns false and the finalized outcome does not change.
- Treating timeout as cancellation: a timed-out future is exceptional, yet isCancelled() remains false.
- Asserting a fixed winner in a race test: execution order depends on the scheduler. Assert the single-winner invariant and matching outcome instead.
- Using sleep for synchronization: sleep does not guarantee ordering between threads and timers. Use a latch/barrier or scheduler to coordinate.
- Forgetting to unwrap wrapped errors: join() wraps errors in CompletionException; check getCause() to identify TimeoutException.
- Not closing test-created executors: call shutdown or shutdownNow in finally to avoid keeping threads alive after the test finishes.

## 11. Review Checklist

1. Does the deadline apply to the entire task or only one caller?
2. Do you need an exceptional timeout with orTimeout or a normal fallback with completeOnTimeout?
3. Is the future shared among multiple consumers?
4. If the timeout wins, does the background work need to be stopped separately?
5. Does the code handle late completion and the false return value from complete?
6. Did you distinguish get(timeout, unit) from timeouts attached to the future?
7. Do race tests allow either winner and verify the single-completion invariant?
8. Are executors and test resources closed along all execution paths?

orTimeout and completeOnTimeout address two different policies when the deadline wins. Regardless of which policy is chosen, the future's outcome is finalized only once: normal completion, timeout, or another error compete to become the final state.
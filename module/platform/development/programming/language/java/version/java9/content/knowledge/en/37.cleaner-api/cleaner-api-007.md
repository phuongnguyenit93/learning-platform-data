# Avoiding Blocking the Cleanup Thread or Losing Critical Errors

`Cleaner` uses a thread associated with the cleaner to process objects that have become phantom reachable and run cleaning actions. The API allows multiple registrations to share a single Cleaner; therefore, a blocked action can delay other actions in the same Cleaner. Java documentation also specifies that any exception escaping from a cleaning action is ignored by Cleaner.

This creates two design requirements: actions must be short and non-blocking; any critical cleanup error must be recorded immediately inside the action. For the explicit close path, `close()` needs to perform cleanup in the caller's context and propagate errors back to the caller. Do not use exceptions escaping from `Runnable.run()` or `UncaughtExceptionHandler` as an error-reporting channel for Cleaner.

## Objectives

- Understand the thread executing cleaning actions and the impact of blocked actions.
- Keep actions short without waiting on I/O, network, locks, or other tasks.
- Separate fast cleanup from shutdown work that can block.
- Understand why exceptions from cleaning actions are not propagated to the caller.
- Record fallback errors using a thread-safe, non-blocking channel.
- Design `close()` so explicit cleanup errors are returned to the caller.
- Preserve both the primary exception and cleanup exceptions via try-with-resources suppressed exceptions.
- Synchronize state when explicit close and the Cleaner action race.

## 1. Cleaner Executes Actions on Its Own Thread

`Cleaner.create()` creates a Cleaner along with a daemon thread to process phantom reachable objects and invoke cleaning actions. A `ThreadFactory` can be supplied via `Cleaner.create(threadFactory)` if thread configuration is needed, but that does not turn cleaning actions into tasks running on an executor with separate queues.

One Cleaner manages many registrations. If one action waits on the network, waits on a lock, sleeps, or waits on an incomplete future, Cleaner's thread can be held up and other actions of the same Cleaner are delayed.

~~~text
Cleaner thread
     |
     +---- action A: fast release --------> completes
     |
     +---- action B: waits on network ----> BLOCKED
     |
     +---- action C: short cleanup -------> must wait for B
~~~

The API note recommends that cleaning actions execute very quickly and not block. Actions must also be compatible with being invoked concurrently with other actions. Do not rely on a fixed execution order among registrations.

## 2. Things to Avoid in a Cleaning Action

Avoid operations that can wait unboundedly or depend on external systems:

- Calling the network, HTTP, database, or RPC.
- Flushing/closing an I/O pipeline that may wait for data or a peer.
- Calling `Thread.sleep()`, `join()`, `Future.get()`, or `CompletableFuture.join()` to wait.
- Waiting on a `CountDownLatch`, semaphore, or condition that another thread might not release.
- Acquiring locks with unbounded wait times.
- Running shutdown hooks, business callbacks, or long cleanup chains.
- Synchronous logging to disk, console, or a remote collector if the logger can block.

A cleanup action should do the minimum necessary to release the resource and return. If a resource requires a close procedure that may block, let the caller perform it via `close()` on an application-managed thread; Cleaner is only suitable as a best-effort fallback for short, safe cleanup.

## 3. Distinguishing Fast Cleanup from Shutdown Work

Not every operation named `close()` has the same cost. For example:

| Task | Appropriate Place | Reason |
| --- | --- | --- |
| Marking state closed with an atomic flag | Cleaning action | Fast, non-waiting |
| Releasing a native handle via a short-running API | Cleaning action if the API contract permits | Can complete quickly |
| Flushing buffers to the network | Explicit `close()` | May block and raise I/O errors |
| Sending notifications to another service | Application-managed thread/executor | Depends on external systems |
| Waiting for workers to terminate | Explicit shutdown path | Needs timeouts, cancellation, and lifecycle management |

If cleanup must complete before the application proceeds, that responsibility cannot be handed off to the GC. Close explicitly and wait for the result in the application's control flow.

### 3.1. Conditional Offloading to a Worker

In some systems, a cleaning action may only enqueue a cleanup request onto a queue for a dedicated worker to process. This approach is appropriate only when:

- Enqueuing is genuinely non-blocking.
- The queue has a clear full-queue policy.
- The worker has a managed lifecycle and is still active when processing is needed.
- Worker errors are recorded and monitored.
- The application does not assume enqueuing means the resource has already been released.

Do not enqueue and forget a future. The Cleaner daemon may terminate when the JVM exits; an enqueued task has no guarantee of completion. If release is mandatory, explicit close must wait for the worker and return errors to the caller.

## 4. Exceptions from Cleaning Actions Are Ignored by Cleaner

`Cleaner` specifies that exceptions escaping from a cleaning action are ignored. Cleaner and other actions are unaffected by an exception from one action. Consequently, the following code loses error information:

~~~java
private static final class State implements Runnable {
    @Override
    public void run() {
        releaseNativeResource(); // May throw an exception
    }
}
~~~

If `releaseNativeResource()` throws an error, the original caller may no longer exist; Cleaner does not transfer this exception to a business thread. You cannot rely on a `try/catch` outside `cleaner.register()` to catch errors occurring later.

Do not rely on `Thread.UncaughtExceptionHandler` to observe exceptions from actions. Cleaner handles exceptions per its contract; the action must catch and forward error details to an observability channel itself.

### 4.1. Catching and Recording Errors Inside the Action

A cleaning action should catch predictable cleanup failures, store them in a thread-safe channel, and return quickly:

~~~java
@Override
public void run() {
    try {
        releaseNativeResource();
    } catch (IOException failure) {
        FAILURE_QUEUE.offer(describe(failure));
    }
}
~~~

The example uses `ConcurrentLinkedQueue` because enqueuing does not wait for a consumer to free a slot. In production systems, the queue must be drained and memory must be bounded; an unbounded queue with no consumer will grow forever. You can use metrics, a non-blocking error reporter, or a bounded queue with counters/alerts when full.

Do not call a synchronous logger that might block inside the action. Do not merely increment a generic counter if you need to know which resource failed; store an identifier and error type sufficient for tracing, while avoiding retaining the owner object or sensitive data.

### 4.2. Do Not Swallow Fatal Errors

Do not use `catch (Throwable ignored) {}`. If you must catch `Throwable` at the Cleaner boundary to record all failures, record it first and preserve the policy for severe `Error`s, such as rethrowing after recording. Do not turn out-of-memory or VM errors into a successful cleanup status.

For explicit close, let errors propagate to the caller. For Cleaner fallback, record errors into an error sink because there is no synchronous caller to receive the exception.

## 5. Explicit Close Must Report Errors to the Caller

The explicit close path has an advantage the Cleaner fallback lacks: the caller is waiting for the result and can handle exceptions.

~~~java
@Override
public void close() throws IOException {
    try {
        state.releaseExplicitly();
    } finally {
        cleanable.clean();
    }
}
~~~

In this pattern, `state.releaseExplicitly()` performs the cleanup and can throw `IOException`. `finally` calls `cleanable.clean()` to unregister the Cleaner. `State` must have an atomic guard so the action invoked by `cleanable.clean()` does not release a second time.

Do not simply call `cleanable.clean()` and expect an action exception to propagate out of `close()`. Cleaner's contract ignores exceptions from cleaning actions; therefore, the explicit close path needs to invoke error-reporting release logic directly.

## 6. Preserving the Primary Exception and Cleanup Errors

Try-with-resources has an important exception rule: if the body throws an exception and `close()` also throws an exception, the exception from the body is preserved as the primary exception; the exception from `close()` is attached to the suppressed list.

~~~java
try (Resource resource = openResource()) {
    performWork(); // Throws WorkException
} catch (WorkException primary) {
    for (Throwable cleanupFailure : primary.getSuppressed()) {
        reportCleanupFailure(cleanupFailure);
    }
    throw primary;
}
~~~

Do not ignore `getSuppressed()` if cleanup errors have operational significance. When logging, log the primary exception along with suppressed exceptions to retain the full root cause.

Do not catch exceptions inside `close()` only to log a generic line or replace the primary exception with the cleanup exception. Let try-with-resources preserve the primary/suppressed relationship and let the calling layer decide how to handle it.

## 7. Preventing Double Cleanup When Close and Cleaner Race

Explicit close may occur near the moment Cleaner detects the object is phantom reachable. You must ensure only one side begins releasing the resource. `AtomicBoolean.compareAndSet()` is a simple guard; if explicit close needs to receive the result of cleanup already started by Cleaner, the completion result can be stored in a `CompletableFuture`.

In the example:

- `started` allows only one thread to begin releasing.
- `result` stores the cleanup result so explicit close can wait if Cleaner has already started.
- `run()` does not call `join()`; if another thread has already started, the action returns immediately.
- `closeExplicitly()` can wait for the result on the caller thread and rethrow the error.
- `cleanable.clean()` in `finally` unregisters; the action does not release a second time.

The key point is never to let the Cleaner thread wait on a future produced by another action. Waiting for the result only happens on the close path proactively called by the caller.

## 8. Complete Example Running on Java 17+

The example below tests four scenarios:

1. Explicit close succeeds.
2. Explicit close fails and throws `IOException` to the caller.
3. Body exception remains primary, while cleanup exception is stored in suppressed.
4. Fallback cleaning action catches the error and records it in a queue instead of letting the exception be ignored by Cleaner.

To avoid depending on GC timing, the example calls `cleanable.clean()` directly for the fallback case. This call triggers the same registered `Runnable`; it verifies the error-recording logic without assuming when the object will become phantom reachable.

**File:** `CleanerFailureHandlingDemo.java`

~~~java
import java.io.IOException;
import java.lang.ref.Cleaner;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.atomic.AtomicBoolean;

public final class CleanerFailureHandlingDemo implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();
    private static final ConcurrentLinkedQueue<String> CLEANUP_EVENTS =
        new ConcurrentLinkedQueue<>();
    private static final ConcurrentLinkedQueue<String> CLEANUP_FAILURES =
        new ConcurrentLinkedQueue<>();

    private static final class State implements Runnable {
        private final String id;
        private final boolean fail;
        private final AtomicBoolean started = new AtomicBoolean();
        private final CompletableFuture<Throwable> result = new CompletableFuture<>();

        State(String id, boolean fail) {
            this.id = id;
            this.fail = fail;
        }

        private Throwable releaseResource() {
            try {
                if (fail) {
                    throw new IOException("simulated cleanup failure: " + id);
                }
                CLEANUP_EVENTS.add("released " + id);
                return null;
            } catch (Throwable failure) {
                return failure;
            }
        }

        void closeExplicitly() throws IOException {
            if (started.compareAndSet(false, true)) {
                result.complete(releaseResource());
            }

            Throwable failure = result.join();
            if (failure instanceof IOException) {
                throw (IOException) failure;
            }
            if (failure instanceof RuntimeException) {
                throw (RuntimeException) failure;
            }
            if (failure instanceof Error) {
                throw (Error) failure;
            }
            if (failure != null) {
                throw new IOException("cleanup failed", failure);
            }
        }

        @Override
        public void run() {
            if (!started.compareAndSet(false, true)) {
                return;
            }
            Throwable failure = releaseResource();
            result.complete(failure);
            if (failure != null) {
                CLEANUP_FAILURES.add(id + ": " + failure.getClass().getSimpleName()
                    + ": " + failure.getMessage());
                if (failure instanceof Error) {
                    throw (Error) failure;
                }
            }
        }
    }

    private final State state;
    private final Cleaner.Cleanable cleanable;

    CleanerFailureHandlingDemo(String id, boolean fail) {
        state = new State(id, fail);
        cleanable = CLEANER.register(this, state);
    }

    void use() {
        System.out.println("using " + state.id);
    }

    @Override
    public void close() throws IOException {
        try {
            state.closeExplicitly();
        } finally {
            cleanable.clean();
        }
    }

    public static void main(String[] args) throws Exception {
        try (CleanerFailureHandlingDemo resource =
                new CleanerFailureHandlingDemo("normal", false)) {
            resource.use();
        }
        System.out.println(CLEANUP_EVENTS.poll());

        try (CleanerFailureHandlingDemo resource =
                new CleanerFailureHandlingDemo("explicit", true)) {
            resource.use();
        } catch (IOException failure) {
            System.out.println("explicit close reported: " + failure.getMessage());
        }

        try (CleanerFailureHandlingDemo resource =
                new CleanerFailureHandlingDemo("suppressed", true)) {
            throw new IllegalStateException("body failed");
        } catch (IllegalStateException primary) {
            System.out.println("primary: " + primary.getMessage());
            for (Throwable suppressed : primary.getSuppressed()) {
                System.out.println("suppressed: " + suppressed.getMessage());
            }
        }

        CleanerFailureHandlingDemo fallback =
            new CleanerFailureHandlingDemo("fallback", true);
        fallback.cleanable.clean();
        System.out.println("cleaner action failure recorded: "
            + CLEANUP_FAILURES.poll());
    }
}
~~~

Compile and run:

~~~text
javac --release 17 CleanerFailureHandlingDemo.java
java CleanerFailureHandlingDemo
~~~

Output:

~~~text
using normal
released normal
using explicit
explicit close reported: simulated cleanup failure: explicit
primary: body failed
suppressed: simulated cleanup failure: suppressed
cleaner action failure recorded: fallback: IOException: simulated cleanup failure: fallback
~~~

### 8.1. Design Explanation

`State` is a static nested class and holds no reference to `CleanerFailureHandlingDemo`. Cleaner holds only `State` and `Runnable`, so the owner can become phantom reachable.

`releaseResource()` simulates a short operation. In a real application, do not put network calls, sleeps, waits, or synchronous logging here. Successes and failures are stored via queues so the demo can print them on the main thread.

`run()` begins only if `started.compareAndSet(false, true)` succeeds. If release fails, the action records the identifier and error into `CLEANUP_FAILURES`. Exceptions do not escape from the action; for `Error`, the example records it and then rethrows so fatal errors are not hidden.

`closeExplicitly()` uses the same guard. If close is the side that starts, it performs the release and stores the result; if Cleaner has already started, close waits for the result on the caller thread. It rethrows `IOException`, `RuntimeException`, or `Error` according to type. `close()` calls `cleanable.clean()` in `finally` to unregister the registration whether release succeeded or failed.

The queues in the example are unbounded and drained immediately to keep the output easy to verify. In production, you must set a capacity policy, drain, and alert on overflow; do not let an error queue grow without bound.

## 9. Limitations to Remember

- Cleaner does not guarantee the action runs immediately when an object is no longer used.
- There is no guarantee the action completes before `System.exit()`.
- Cleaner uses a daemon thread by default; do not use it as a mandatory shutdown mechanism.
- A blocked action can delay other actions sharing the same Cleaner.
- Exceptions escaping an action are ignored by Cleaner.
- Actions must be thread-safe and must not hold a reference to the referent.
- Explicit close can report errors; fallback actions need a separate error sink.
- `cleanable.clean()` executes the action at most once per registration.

## 10. Common Pitfalls

| Pitfall | Consequence | How to Handle |
| --- | --- | --- |
| Calling the network or waiting on I/O in an action | The Cleaner thread gets blocked; other actions are delayed | Move blocking work to explicit close or a worker with a clear lifecycle |
| Calling `Future.get()`/`join()` in an action | The Cleaner thread waits indefinitely | Do not wait in the action; enqueue fast work if a managed worker exists |
| Synchronous logging from an action | Logger may block on disk or a remote sink | Write to a non-blocking queue/metrics and drain on another thread |
| Letting exceptions escape `run()` | Cleaner ignores the exception; errors may go unnoticed | Catch cleanup errors, record them, and apply policy for `Error` |
| Only calling `cleanable.clean()` in `close()` | Action errors are not a reliable exception-propagation channel | Call state cleanup directly so explicit close propagates errors to the caller, then unregister |
| Catching and discarding `IOException` in close | Caller thinks the resource closed successfully | Rethrow the error or wrap it with an appropriate cause |
| Ignoring suppressed exceptions | Cleanup failure info is lost when the body also fails | Inspect `Throwable.getSuppressed()` |
| Not synchronizing close and fallback | May release twice or close may miss the error result | Use an atomic guard and store the cleanup result |
| Using an error queue that is never drained | Memory grows over time | Use a sink with capacity/overflow policies and monitoring |
| Assuming Cleaner actions run before JVM exit | Resources may not be released | Explicit close and explicit shutdown management |

## 11. Practical Rules

1. Keep cleaning actions short, non-blocking, and independent of external systems.
2. Do not wait on futures, latches, locks, or the network on the Cleaner thread.
3. If cleanup takes time or can fail, provide `AutoCloseable.close()` to the caller.
4. Have explicit close perform release directly and propagate exceptions to the caller.
5. Call `cleanable.clean()` in `finally` to unregister after explicit close.
6. Use thread-safe state to prevent double release when close and Cleaner race.
7. Catch and record errors in the fallback action because Cleaner ignores escaping exceptions.
8. Use a non-blocking error sink; drain and monitor the queue.
9. Inspect suppressed exceptions when both body and close fail.
10. Do not rely on `UncaughtExceptionHandler` or `System.gc()` to guarantee error reporting/cleanup.
11. Do not catch and discard `Throwable`; preserve policy for severe `Error`s.
12. Test explicit close and error reporting independently of GC timing.

## 12. Self-Check

- What kind of thread does Cleaner use to run actions? A thread associated with Cleaner; `create()` creates a daemon thread by default.
- What is the impact of a blocked action? It can delay other actions registered with the same Cleaner.
- Does Cleaner propagate exceptions from `Runnable.run()` back to the caller? No; exceptions escaping an action are ignored.
- Can `UncaughtExceptionHandler` be used as an error sink? You should not; Cleaner handles exceptions according to its own contract.
- Where should fallback errors be recorded? Directly inside the action, via a non-blocking thread-safe queue/metrics/error sink.
- Why should `close()` call release directly? So the caller receives cleanup exceptions.
- Why still call `cleanable.clean()` in `finally`? To unregister the registration and prevent fallback from running again.
- If both the body and `close()` throw errors, which is primary? The error from the body; the close error is in suppressed.
- How do you prevent double release? An atomic guard and shared cleanup state.
- Should you wait on the network or a `Future` inside a Cleaner action? No.
- Does Cleaner guarantee the action runs before `System.exit`? No.

## Java SE 17 API Documentation

- [Cleaner — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ref/Cleaner.html)
- [Cleaner.Cleanable — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ref/Cleaner.Cleanable.html)

Key takeaway: **Cleaner actions must be short and non-blocking; exceptions escaping an action are ignored by Cleaner.** Record errors immediately in the fallback action, while explicit `close()` must propagate errors to the caller and preserve suppressed exceptions.

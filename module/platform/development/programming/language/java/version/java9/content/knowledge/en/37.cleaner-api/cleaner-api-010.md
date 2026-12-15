# Testing Proactive Closing Without Depending on GC Timing

Cleaner was added in Java 9 to register a cleaning action that runs when an object becomes phantom reachable. However, when the Garbage Collector detects and processes an object is not guaranteed. Therefore, resource management tests should not wait for GC to prove that cleanup occurred.

A stable way to test is to trigger cleanup via the proactive close path: calling \`AutoCloseable.close()\`, using try-with-resources, or calling \`Cleaner.Cleanable.clean()\`. After that call, verify the state or release count directly inside the test. Cleaner can still act as a fallback if an object is forgotten, while normal resource lifecycles must be closed explicitly.

## 1. Distinguishing Proactive Closing from Fallback Cleanup

There are two paths by which a cleaning action can be invoked:

| Path | Condition | Who Triggers It |
|---|---|---|
| Proactive closing | Application calls \`close()\` or \`Cleanable.clean()\` | The thread performing the call |
| Fallback cleanup | Registered object becomes phantom reachable | Thread managed by Cleaner after GC processes reachability |

Proactive closing is the path that can be tested deterministically. When \`Cleanable.clean()\` is called, it unregisters the cleanable and invokes the cleaning action. The action is invoked at most once, even when \`clean()\` is called multiple times.

Fallback cleanup depends on GC and the Cleaner thread schedule. There is no fixed deadline for the action to be invoked after the object is no longer used. Do not write unit tests that require GC to run within a specific time interval.

## 2. Cleaner Does Not Replace AutoCloseable

For resources with a deterministic lifecycle, prioritize:

- \`AutoCloseable\` to represent a resource with a close operation.
- try-with-resources to automatically call \`close()\` when exiting scope.
- \`Cleaner\` as a fallback layer for cases where callers forget to close the resource.

Example:

~~~java
try (TrackedResource resource = new TrackedResource()) {
    resource.use();
}
~~~

When the block ends normally or due to an exception, Java still calls \`close()\`. This mechanism does not need GC and does not depend on when the object is collected.

If an API requires users to call \`close()\`, document that contract clearly. Cleaner cannot guarantee timely resource release to meet deadlines, file locks, transactions, or handle count limits.

## 3. Roles of Cleaner and Cleanable

Registering an object along with a cleaning action:

~~~java
Cleaner cleaner = Cleaner.create();
Cleaner.Cleanable cleanable = cleaner.register(
        resource,
        cleaningAction
);
~~~

- \`Cleaner.create()\` creates a Cleaner and a daemon thread to process objects that have become phantom reachable.
- \`register(obj, action)\` registers the object with a `Runnable`.
- \`Cleanable\` represents that registration.
- \`Cleanable.clean()\` unregisters and invokes the action.
- The action is invoked at most once. After proactive cleaning, GC will not invoke the action a second time.

You should use a shared Cleaner in a library or resource-managing class, rather than creating a new Cleaner for each resource. Each Cleaner manages its own thread and cleaning action queue.

## 4. Designing a Cleaning Action That Does Not Retain the Object

Most important rule: the cleaning action must not hold a direct or indirect reference to the registered object. If the action retains the object, the object cannot become phantom reachable and fallback cleanup will never be triggered.

Do not write:

~~~java
cleaner.register(this, () -> this.releaseNativeResource());
~~~

This lambda captures \`this\`. Cleaner holds the action, and the action holds the object, so the object remains reachable.

Place the release state in a static nested class:

~~~java
private static final class State implements Runnable {
    private final long nativeHandle;

    State(long nativeHandle) {
        this.nativeHandle = nativeHandle;
    }

    @Override
    public void run() {
        releaseNativeHandle(nativeHandle);
    }
}
~~~

Resource holds `State` and `Cleanable`:

~~~java
private static final Cleaner CLEANER = Cleaner.create();

private final State state;
private final Cleaner.Cleanable cleanable;

TrackedResource(long nativeHandle) {
    state = new State(nativeHandle);
    cleanable = CLEANER.register(this, state);
}

@Override
public void close() {
    cleanable.clean();
}
~~~

In real code, \`releaseNativeHandle\` is the operation that releases the handle or external resource. `State` does not hold `Resource`, does not hold callbacks capturing `Resource`, and does not hold another object with a reference path back to `Resource`.

A static nested class avoids an implicit reference to the enclosing instance. A non-static inner class, including an anonymous class, typically holds a reference to the outer instance and can prevent fallback cleanup.

## 5. Making the Cleaning Action Idempotent

Cleanup may be requested from multiple paths: a caller calls `close`, another thread calls `close`, or Cleaner processes an object that has become phantom reachable. Ensure the resource is released only once.

Use `AtomicBoolean` to guard the state:

~~~java
private static final class State implements Runnable {
    private final AtomicBoolean closed = new AtomicBoolean();

    @Override
    public void run() {
        if (closed.compareAndSet(false, true)) {
            releaseNativeResource();
        }
    }
}
~~~

\`compareAndSet(false, true)\` allows only one call to transition the state from open to closed. Subsequent calls do not perform release again.

Cleanable already guarantees that the cleaning action is invoked at most once on repeated \`clean()\` calls. Idempotent state is still useful to protect release logic, especially when code has multiple close paths or shared state.

If the release operation can fail, clearly decide on the error policy. Exceptions thrown from Cleaner's cleaning action are ignored per the API contract. Therefore, do not rely on exceptions in `Runnable` to report close errors to callers. If \`close()\` must return errors to the caller, design the proactive close path with an explicit error-reporting mechanism and a best-effort fallback Cleaner path sharing safe state.

## 6. Testing via Explicit Close Actions

A unit test can use a counter in place of a real native handle:

1. Create the resource and register `State`.
2. Call \`close()\` or exit `try-with-resources`.
3. Verify the release counter incremented by exactly one.
4. Call `close` again.
5. Confirm the counter does not increase further.

The test does not need to call \`System.gc()\`, wait with \`Thread.sleep()\`, poll `WeakReference`, or rely on the Cleaner thread schedule.

For `try-with-resources` tests, test both the normal exit path and the exception exit path. Both must call `close`. If you need to test safety when multiple threads call `close`, have threads call it concurrently and verify the action runs only once.

## 7. Runnable Example with Java 9+

Create the file **CleanerExplicitCloseDemo.java**:

~~~java
import java.lang.ref.Cleaner;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public class CleanerExplicitCloseDemo {
    private static final Cleaner CLEANER = Cleaner.create();

    private static final class State implements Runnable {
        private final AtomicInteger releasedCount;
        private final AtomicBoolean closed = new AtomicBoolean();

        State(AtomicInteger releasedCount) {
            this.releasedCount = releasedCount;
        }

        @Override
        public void run() {
            if (closed.compareAndSet(false, true)) {
                releasedCount.incrementAndGet();
            }
        }

        boolean isClosed() {
            return closed.get();
        }
    }

    static final class TrackedResource implements AutoCloseable {
        private final State state;
        private final Cleaner.Cleanable cleanable;

        TrackedResource(AtomicInteger releasedCount) {
            state = new State(releasedCount);
            cleanable = CLEANER.register(this, state);
        }

        void use() {
            if (state.isClosed()) {
                throw new IllegalStateException("resource is closed");
            }
        }

        @Override
        public void close() {
            cleanable.clean();
        }
    }

    public static void main(String[] args) {
        AtomicInteger released = new AtomicInteger();

        try (TrackedResource resource = new TrackedResource(released)) {
            resource.use();
        }
        System.out.println("after try-with-resources: " + released.get());

        TrackedResource repeated = new TrackedResource(released);
        repeated.close();
        repeated.close();
        System.out.println("after repeated close: " + released.get());

        try {
            try (TrackedResource resource = new TrackedResource(released)) {
                resource.use();
                throw new IllegalStateException("simulated work failure");
            }
        } catch (IllegalStateException expected) {
            System.out.println("after exceptional exit: " + released.get());
        }

        if (released.get() != 3) {
            throw new AssertionError(
                    "Each resource must be released exactly once"
            );
        }
        System.out.println("explicit cleanup passed without GC");
    }
}
~~~

Compile and run:

~~~bash
javac CleanerExplicitCloseDemo.java
java CleanerExplicitCloseDemo
~~~

Exact stdout output:

~~~text
after try-with-resources: 1
after repeated close: 2
after exceptional exit: 3
explicit cleanup passed without GC
~~~

Explanation:

- The first resource is closed when `try-with-resources` finishes normally.
- The second resource is closed twice, but the action increments the counter only once.
- The third resource is closed when the block terminates due to an exception.
- The assertion confirms all three resources were released exactly once.
- The program does not call `System.gc`, does not sleep, and does not wait on the Cleaner thread.

The example uses `AtomicInteger` to observe the cleanup count. In real applications, `State` can hold a native handle or data needed to release the resource, but must not retain the registered `Resource`.

## 8. Testing Multiple Close Scenarios

A practical test suite should include:

| Scenario | Action | What to Verify |
|---|---|---|
| Explicit close | Call `close()` | Action runs exactly once |
| Normal try-with-resources | Exit block | `close()` is called |
| Try-with-resources with exception | Throw exception in block | `close()` is still called |
| Repeated close | Call `close()` multiple times | Not released twice |
| Concurrent close | Multiple threads call `close()` | State remains idempotent |
| Use after close | Call `use()` after `close` | API rejects the operation |
| Cleaning action retains referent | Inspect `State` design | No reference path back to `Resource` |

All of the above tests can proactively trigger cleanup. They do not need GC to decide when the action runs.

## 9. Do Not Test by Forcing GC

Avoid the following test patterns:

~~~java
System.gc();
Thread.sleep(1000);
assertTrue(cleanupHappened);
~~~

A \`System.gc()\` call is only a request for GC to consider running; it does not guarantee objects are collected immediately. Sleeping also does not turn a non-deterministic schedule into a deadline. Polling `WeakReference` can make tests slow and still depends on collector, heap pressure, JIT, and thread scheduling.

Do not test Cleaner by waiting an arbitrary duration and asserting the action must have run. That produces flaky tests across machines and runs.

If you need to observe fallback cleanup in an integration test, treat it as a separate best-effort test and do not use its timing results as a deciding condition for resource management unit tests. The proactive close path is the contract the application can control.

## 10. Notes on Threads and Errors in Cleaning Actions

Cleaner creates a daemon thread by default to process phantom reachable objects. The cleaning action runs on the thread associated with Cleaner in the fallback cleanup path; actions may race with other actions.

Therefore, an action should:

- Be short and non-blocking.
- Be safe when running concurrently with other actions.
- Not wait on application threads or hold locks for long periods.
- Not perform unbounded I/O.
- Not throw exceptions expecting them to be propagated to the caller.
- Hold only the minimal state needed to release the resource.

Exceptions from cleaning actions are ignored by Cleaner; other actions are unaffected. If a cleanup failure needs to be recorded, the action must log or forward the error state via an appropriate mechanism itself. For proactive close that needs to report errors to the caller, provide a separate explicit error contract.

Cleaner does not guarantee cleaning actions run before the JVM exits. Do not use Cleaner as the sole mechanism for data that needs flushing, transactions needing commit/rollback, or resources that must be closed before a deterministic point in time.

## 11. Reachability in Methods Actively Using the Resource

When a resource wraps a native handle, note that the object can cease to be strongly reachable before a method using the native handle finishes, if the runtime determines references to that object are no longer needed.

In low-level code, \`Reference.reachabilityFence(this)\` can be used at the end of the operation to ensure the object remains strongly reachable up to that point:

~~~java
void useNativeResource() {
    try {
        nativeOperation(state.nativeHandle);
    } finally {
        Reference.reachabilityFence(this);
    }
}
~~~

This is a specialized technique for resources with side effects upon reclamation, not something to add to every method. It helps prevent Cleaner from running prematurely in certain native-resource interaction patterns.

## 12. Checklist

- Implement AutoCloseable for resources with an explicit close operation.
- Use try-with-resources at the caller when the resource lifetime has a clear scope.
- Register Cleaner as a fallback mechanism.
- Call Cleanable.clean() in close().
- Verify the action runs only once after multiple close() calls.
- Test both normal exit and exceptional exit.
- Use a static nested State that does not retain the referent.
- Keep cleaning actions short, thread-safe, and non-blocking.
- Do not rely on Runnable exceptions to report close errors.
- Do not call System.gc(), sleep, or polling in cleanup unit tests.
- Do not require Cleaner to run before JVM exit.
- Use reachabilityFence only when native-resource lifetime requires it.

Cleaner is a fallback mechanism based on phantom reachability, not a resource-release timer. To test proactive closing reliably, call `close` or `Cleanable.clean` directly and verify the action completes exactly once. This properly verifies the resource management contract without depending on GC timing.

## References

- [Cleaner — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ref/Cleaner.html)
- [Cleaner.Cleanable — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ref/Cleaner.Cleanable.html)
- [AutoCloseable — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/AutoCloseable.html)
- [Reference.reachabilityFence — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ref/Reference.html#reachabilityFence(java.lang.Object))

# Calling `clean()` Proactively from `close()`

`Cleaner` is an API added in Java 9 to provide a fallback cleanup mechanism when an object is no longer in use and becomes phantom reachable. However, waiting for the garbage collector to detect an object is not suitable for the lifecycle of resources that need to be released on time. For a wrapper that manages a resource, the clean design is to implement `AutoCloseable` and call `Cleanable.clean()` directly from `close()`.

When `close()` is called, the cleaning action is executed immediately by the `clean()` call and the `Cleanable` is disassociated from the `Cleaner`. If the caller forgets to close the object, Cleaner can still run the same action as a fallback when the object becomes eligible for collection. Both paths share a single action, so the cleanup state must be safe to run only once.

## 1. What Problem Does Cleaner Solve?

A Java object sometimes owns an off-heap resource, such as native memory, a native handle, an OS resource, or an allocation from a native library. The garbage collector manages heap memory but does not know the exact business timing at which the external resource should be released.

`Cleaner` lets you register a cleaning action tied to an object's reachability lifecycle. When the registered object is no longer strongly referenced and becomes phantom reachable, Cleaner can execute the action on its cleanup thread.

Cleaner is a fallback mechanism. When the automatic action runs depends on garbage collection and is not guaranteed to happen immediately when the object is no longer used. Applications should not rely on Cleaner to close files, sockets, locks, or bounded resources on time.

For resources with a deterministic lifecycle, provide `close()` and encourage callers to use try-with-resources. Cleaner only adds a layer of protection when callers forget to close.

## 2. Components of Cleaner

The main API is in `java.lang.ref`:

- `Cleaner.create()` creates a Cleaner used to manage cleaning actions.
- `Cleaner.register(object, action)` registers an object and an action, returning a `Cleaner.Cleanable`.
- `Cleanable.clean()` requests immediate execution of the action if it has not yet run; the action runs at most once.
- `Cleaner` can be shared across multiple objects; there is usually no need to create a separate Cleaner for each resource.

A wrapper typically holds the `Cleanable`, while the cleaning action holds the state needed to release the resource:

```text
ManagedResource
    |
    +---- Cleanable
              |
              v
        Cleanup State ----> native handle

Cleanup State must not hold a strong reference to ManagedResource.
```

This last condition is crucial. If the action directly or indirectly retains the registered object, that object will never become phantom reachable; Cleaner cannot automatically run the action and the resource may be held forever.

## 3. Why Should `close()` Call `cleanable.clean()`?

A wrapper can implement `AutoCloseable` and define:

```java
@Override
public void close() {
    cleanable.clean();
}
```

This approach uses the same cleaning action for both cases:

1. The caller proactively closes the resource via `close()` or try-with-resources.
2. The caller forgets to close; Cleaner runs the action after the wrapper is no longer strongly referenced.

When `cleanable.clean()` is called explicitly, the action runs on the thread calling `clean()`. When Cleaner triggers the action automatically, the action runs on Cleaner's cleanup thread. Therefore, the cleaning action needs to be short, safe to run on another thread, and independent of the caller's thread-local state.

`Cleanable.clean()` guarantees that the action executes at most once, even if multiple threads call `close()` simultaneously or Cleaner simultaneously detects the object is eligible. Even so, the resource-managing state should still have an explicit one-time release mechanism, such as `AtomicBoolean.compareAndSet(false, true)` or `AtomicLong.getAndSet(0)`.

## 4. Cleanup State Must Be Separated from the Registered Object

Do not write a cleaning action using a lambda or inner class that accidentally captures `this`:

```java
// Unsafe: the lambda may hold a reference to the wrapper.
cleaner.register(this, () -> this.releaseResource());
```

The action above keeps the wrapper alive because it needs to call an instance method. Cleaner holds the action; the action holds the wrapper; the wrapper therefore cannot become phantom reachable.

Use a static nested class holding only the handle or minimal state:

```java
private static final class State implements Runnable {
    private final NativeHandle handle;

    State(NativeHandle handle) {
        this.handle = handle;
    }

    @Override
    public void run() {
        handle.release();
    }
}
```

`State` has no reference to the wrapper. It owns only enough information to release the resource. Avoid non-static inner classes, method references to the wrapper instance, or lambdas referencing fields/methods of `this`.

## 5. Cleanup Must Be Idempotent and Contention-Safe

Cleanup can be triggered by `close()` or by Cleaner. Callers may also call `close()` multiple times, or multiple threads may call `close()` concurrently. Therefore, releasing the resource must be protected so it occurs only once.

For a numeric native handle, a common pattern is:

```java
private static final class State implements Runnable {
    private final AtomicLong handle;

    State(long value) {
        handle = new AtomicLong(value);
    }

    @Override
    public void run() {
        long value = handle.getAndSet(0L);
        if (value != 0L) {
            releaseNativeHandle(value);
        }
    }
}
```

Only the thread that obtains a non-`0` handle performs the release. Subsequent calls see `0` and do not release again. This approach assumes `0` is an invalid value and the release function does not throw exceptions; if the handle has a different value domain, choose an appropriate sentinel.

Do not rely on Cleaner to synchronize all resource usage operations. If `use()` can run concurrently with `close()`, the wrapper must clearly define its contract: block new operations after closing, synchronize in-flight operations, and avoid accessing the handle after release. `Cleanable` only coordinates running the action once; it does not automatically make the entire wrapper API thread-safe.

## 6. Complete Example: `AutoCloseable.close()` Calling `cleanable.clean()`

The following example simulates a native handle using state with a `released` flag. `ManagedResource` holds the handle for usage and registers a static cleanup state with Cleaner. `close()` calls `cleanable.clean()`; try-with-resources triggers the proactive close path. Calling `close()` again does not release a second time.

In a real application, `NativeHandle.release()` would invoke the native handle release function or corresponding resource release API. The simulation allows observing the lifecycle without depending on native libraries.

Create the file `CleanerCloseDemo.java`:

```java
import java.lang.ref.Cleaner;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public class CleanerCloseDemo {
    private static final Cleaner CLEANER = Cleaner.create();

    private static final class NativeHandle {
        private final String name;
        private final AtomicBoolean released = new AtomicBoolean();
        private final AtomicInteger releaseCount = new AtomicInteger();

        NativeHandle(String name) {
            this.name = name;
        }

        void use() {
            if (released.get()) {
                throw new IllegalStateException("Resource is already released");
            }
            System.out.println("Using resource: " + name);
        }

        void release() {
            if (released.compareAndSet(false, true)) {
                releaseCount.incrementAndGet();
                System.out.println("Released resource: " + name);
            }
        }

        boolean isReleased() {
            return released.get();
        }

        int releaseCount() {
            return releaseCount.get();
        }
    }

    private static final class State implements Runnable {
        private final NativeHandle handle;

        State(NativeHandle handle) {
            this.handle = handle;
        }

        @Override
        public void run() {
            handle.release();
        }
    }

    private static final class ManagedResource implements AutoCloseable {
        private final NativeHandle handle;
        private final Cleaner.Cleanable cleanable;

        ManagedResource(String name) {
            handle = new NativeHandle(name);
            cleanable = CLEANER.register(this, new State(handle));
        }

        void use() {
            handle.use();
        }

        boolean isReleased() {
            return handle.isReleased();
        }

        int releaseCount() {
            return handle.releaseCount();
        }

        @Override
        public void close() {
            cleanable.clean();
        }
    }

    public static void main(String[] args) {
        ManagedResource resource = new ManagedResource("demo");

        try (resource) {
            resource.use();
        }

        System.out.println("Released after close: " + resource.isReleased());

        resource.close();
        System.out.println("Release count after second close: "
                + resource.releaseCount());
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 -Xlint:all CleanerCloseDemo.java
java CleanerCloseDemo
```

Stdout output:

```text
Using resource: demo
Released resource: demo
Released after close: true
Release count after second close: 1
```

In the example, `try (resource)` calls `close()` upon exiting the block. `close()` calls `cleanable.clean()`, so the action runs before the line printing the released status. The subsequent `resource.close()` call does not increment `releaseCount`; the cleaning action has already been executed and disassociated.

The example does not call `System.gc()` to try to trigger Cleaner. GC is not a mechanism for controlling cleanup timing, and a test relying on `System.gc()` cannot guarantee the action runs immediately.

## 7. Using Cleaner as a Safety Net, Not a Replacement for try-with-resources

For resources with an explicit close API, let the caller own the lifecycle with try-with-resources:

```java
try (ManagedResource resource = new ManagedResource("connection")) {
    resource.use();
}
```

The proactive close path has deterministic timing, and errors can be reported to the caller according to the `close()` contract. Cleaner only handles the case where the caller misses the close step. If Cleaner runs on its own, cleanup timing is non-deterministic and may be too late relative to resource limits.

Do not use Cleaner to replace `AutoCloseable`, `Closeable`, or existing resource management APIs. For files, sockets, streams, channels, database connections, or locks, use official closing mechanisms and try-with-resources. Cleaner should only supplement off-heap state that the wrapper genuinely owns.

## 8. Errors and Exceptions in Cleaning Actions

A cleaning action may be invoked automatically on the Cleaner thread. If the action throws an exception, there is no business caller waiting to receive and handle the error as in a normal `close()` call. Therefore, the action should handle errors itself, record appropriate metrics/logs, and not let exceptions escape.

If explicit close must report errors to the caller, design the explicit close path so errors are returned via `close()` according to the resource's contract. At the same time, a shared state is needed so Cleaner does not perform a second release. Do not hide critical errors simply by moving all closing logic into a `Runnable` that has no error-reporting channel.

With `AutoCloseable`, `close()` can declare appropriate exceptions, such as `IOException`. Try-with-resources preserves the exception from the block body as the primary exception and records exceptions thrown in `close()` as suppressed exceptions when needed. Maintain these semantics if the wrapper manages a Java resource whose close operation can fail.

## 9. Threading and Performance of Cleanup Actions

Automatic cleaning actions run on a thread managed by Cleaner; actions called from `Cleanable.clean()` run on the thread calling the method. Therefore:

- Do not assume the action always runs on a fixed thread.
- Do not depend on thread-local, transaction context, or request context of the thread that created the resource.
- Do not block for long periods, wait indefinitely, or perform unrelated work inside the action.
- Do not hold global locks for extended durations; slow cleanup can delay other actions sharing the same Cleaner.
- If release needs to coordinate with an executor or event loop, design bounded handoff and ensure the resource remains valid until release actually completes.

`Cleaner.create(ThreadFactory)` allows providing a way to create the cleanup thread when there are special requirements for thread naming or configuration. Keep the cleanup thread a daemon according to the application's appropriate contract, and do not turn Cleaner into a general-purpose executor.

## 10. Cleaner and Finalization

Do not build new resource management on `finalize()`. Finalization is a legacy mechanism with non-deterministic, unpredictable execution timing, and it has been deprecated for removal in modern Java versions.

`Cleaner` is the current API for reachability-based fallback cleanup, though it also does not guarantee execution timing. The key difference is that Cleaner uses a cleaning action separated from the registered object and allows calling `Cleanable.clean()` proactively from `close()`.

Do not use `System.gc()` as a substitute for `close()`, and do not write tests requiring Cleaner to run within a short interval after dropping references.

## 11. Common Pitfalls

- **Relying solely on Cleaner to run automatically:** cleanup may arrive too late; call `cleanable.clean()` from `close()` and use try-with-resources.
- **Action retains `this`:** the object can never become phantom reachable; move cleanup data into static nested state.
- **Creating a separate Cleaner per resource:** causes excessive threads/overhead; typically use one shared Cleaner for many instances.
- **Non-idempotent cleanup:** repeated or concurrent close calls could release the handle multiple times; use one-time state.
- **Assuming the action always runs on the Cleaner thread:** explicit `clean()` runs on the calling thread; write actions safe in both contexts.
- **Blocking inside the action:** can delay other cleanups; keep actions short and use timeouts on operations that might wait.
- **Using Cleaner instead of the official close API:** loses deterministic cleanup timing and cannot report errors to the caller.
- **Forcing GC in tests:** `System.gc()` does not guarantee the action runs; test the proactive path via `close()` and `Cleanable.clean()`.
- **Not coordinating `use()` with `close()`:** operations might access the resource after release; define the wrapper's thread-safety contract.

## 12. Implementation Workflow

1. Identify the off-heap resource owned by the wrapper and its corresponding release API.
2. Provide `close()` and implement `AutoCloseable` so callers can use try-with-resources.
3. Create or share a `Cleaner` suited to the application lifecycle.
4. Separate cleanup state into a static nested class; hold only the handle and necessary data, without holding the wrapper.
5. Register via `cleaner.register(this, state)` and store the `Cleanable` in the wrapper.
6. In `close()`, call `cleanable.clean()` to execute the same action immediately when requested by the caller.
7. Protect release with one-time state; define exception handling and concurrent use/close behavior.
8. Keep the action short, independent of thread-locals, and non-blocking indefinitely.
9. Test explicit close, repeated close, concurrent close, and behavior after the resource is closed.
10. Do not rely on GC to determine release timing; treat Cleaner as a safety net when callers forget to close.

Calling `cleanable.clean()` from `close()` combines proactive, deterministic cleanup with Cleaner's fallback mechanism. A proper design requires cleanup state independent of the wrapper, an idempotent action, and a clear `AutoCloseable` contract. Cleaner protects against callers forgetting to close; try-with-resources remains the primary path for releasing resources on time.

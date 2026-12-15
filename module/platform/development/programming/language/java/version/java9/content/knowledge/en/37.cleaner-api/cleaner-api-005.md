# At-Most-Once Execution and Concurrency Safety with Cleaner

## Objectives

`java.lang.ref.Cleaner` was introduced in Java 9 to register a cleaning action when an object becomes phantom-reachable—that is, no longer used by the program and having reached the final level of reference in the reachability lifecycle.

Cleaner also allows explicit cleanup via `Cleaner.Cleanable.clean()`. The API guarantees that a registration's cleaning action is executed **at most once**, even when multiple threads call `clean()` concurrently or when an explicit call races with cleanup performed by the Cleaner thread.

Key points:

- A registration has one cleaning action; the action runs at most once.
- Multiple calls to `Cleanable.clean()` are safe and idempotent for that registration.
- If the GC detects that the referent is phantom-reachable, the Cleaner thread may execute the action.
- If the application calls `clean()` first, the action is executed immediately on the calling thread.
- The action must not hold a strong reference to the registered object.
- Cleaner is a fallback mechanism for resource reclamation; `AutoCloseable` and try-with-resources remain the primary way to release resources on time.

## 1. Cleaner and Cleanable

Cleaner manages registered objects and the actions to run when they are no longer in use.

Create a Cleaner:

~~~java
Cleaner cleaner = Cleaner.create();
~~~

Register an object with a Runnable:

~~~java
Cleaner.Cleanable cleanable =
        cleaner.register(resource, cleanupAction);
~~~

There are two components to distinguish:

| Component | Role |
|---|---|
| `Cleaner` | Manages registrations and the thread executing actions when referents become eligible for cleanup |
| `Cleaner.Cleanable` | Handle representing a specific registration; allows the application to request explicit cleanup via `clean()` |

The object passed to `register` is the referent. The Runnable is the cleaning action. When the referent becomes phantom-reachable, Cleaner may run the action. If the application calls `cleanable.clean()` first, the action runs immediately and the registration is removed from waiting on GC.

Cleaner uses a phantom reference mechanism to detect reachability. Applications do not need to manually create or manage `PhantomReference` for typical cases.

## 2. At-Most-Once Execution Guarantee

For a given `Cleanable`, the action is executed at most once. This applies to the following scenarios:

- One thread calls `clean()` multiple times.
- Multiple threads call `clean()` concurrently.
- The Cleaner thread begins executing the action at the same time the application calls `clean()`.
- The application calls `clean()` before the referent becomes phantom-reachable.

Once the action has been executed, subsequent calls to `clean()` do not run the action again.

The registration state can be visualized as follows:

~~~text
                 register(referent, action)
                            |
                            v
                     Pending cleanup
                       /          \
                      /            \
       GC detects referent      Application calls clean()
        phantom-reachable            explicitly
                    \                 /
                     \               /
                      v             v
                   One action is executed
                             |
                             v
                         Completed
                             |
                             v
              All subsequent clean() calls do not re-run
~~~

This guarantee is *at-most-once*, not *exactly-once*. If the action is never triggered because the referent remains reachable and the application never calls `clean()`, the action may never run. Cleaner does not guarantee a specific time by which the GC must collect the object.

## 3. Why Is clean() Safe When Called Concurrently by Multiple Threads?

`Cleaner.Cleanable.clean()` is designed to be safe for concurrent invocation. The internal mechanism guarantees that only one execution of the action wins; remaining calls observe that the registration has already been handled and do not execute the action again.

Example:

~~~java
Cleaner.Cleanable cleanable = cleaner.register(
        referent,
        () -> releaseNativeResource()
);

Thread first = new Thread(cleanable::clean);
Thread second = new Thread(cleanable::clean);

first.start();
second.start();

first.join();
second.join();
~~~

Even if two threads call it nearly simultaneously, the registration's action runs at most once.

If another thread is currently executing the cleaning action, a `clean()` call from the current thread may have to wait for that action to finish. Therefore, `clean()` should not be assumed to always be a non-blocking operation.

Cleanable's concurrency safety only guarantees triggering the action once. It does not automatically protect all other application data, nor does it make resource usage operations and resource closing operations thread-safe with respect to each other. If an object can both be used and closed from another thread, the resource-using API still needs synchronization or a separate state protocol.

## 4. Which Thread Runs the Action?

A cleaning action can run on two types of threads:

- **Cleaner thread:** when the referent becomes phantom-reachable and Cleaner processes the registration.
- **Thread calling clean():** when the application calls `Cleanable.clean()` explicitly.

Therefore, do not assume the action always runs on a separate background thread. When `clean()` is called, the action may run synchronously right in the caller's thread and make the caller wait.

When cleanup is triggered by GC, the action runs on Cleaner's management thread. If the action blocks for a long time, throws errors, or performs heavy work, it can delay other cleanups managed by the same Cleaner.

A good cleaning action should:

- Be short, with predictable execution time.
- Not wait indefinitely or perform prolonged blocking I/O.
- Not depend on thread-locals or the context of the thread that created the object.
- Not let exceptions escape; handle and record necessary errors internally.
- Release only the resource owned by the action's state.

If closing the resource can block, provide an explicit `close()` method so the application controls the timing and execution thread. Cleaner should only be a fallback path.

## 5. Do Not Let the Cleaning Action Retain the Referent

This is the most important rule when using Cleaner.

Cleaner can run the action only after the registered object becomes phantom-reachable. If the action holds a strong reference to that object itself, the object will never become phantom-reachable and the action will not be triggered by GC.

Example to avoid:

~~~java
class Resource {
    private final Cleaner.Cleanable cleanable;

    Resource(Cleaner cleaner) {
        // Lambda captures this: the action keeps Resource alive.
        cleanable = cleaner.register(this, () -> release(this));
    }
}
~~~

The lambda above captures `this`. Cleaner retains the action; the action retains `Resource`; `Resource` therefore remains reachable and cannot be collected by GC.

The right approach is to separate the state to release into a static nested class:

~~~java
private static final class State implements Runnable {
    private final AtomicBoolean released = new AtomicBoolean();

    @Override
    public void run() {
        if (released.compareAndSet(false, true)) {
            releaseNativeResource();
        }
    }
}
~~~

Registration:

~~~java
private final State state = new State();
private final Cleaner.Cleanable cleanable =
        CLEANER.register(this, state);
~~~

`State` has no back-reference to `Resource`. Do not use a non-static inner class for the action if it implicitly retains the outer object. Also inspect fields, lambdas, callbacks, and objects referenced by `State` to ensure there is no strong reference path back to the referent.

## 6. Combining Cleaner with AutoCloseable

For resources that need timely release such as files, sockets, native handles, or locks, implement `AutoCloseable` and provide `close()`.

The `close()` method calls `cleanable.clean()` to reuse the same cleaning action. Thanks to the at-most-once guarantee, if GC already ran the action earlier or another thread already called close, subsequent calls will not release the resource again.

Design pattern:

~~~java
public final class NativeResource implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    private static final class State implements Runnable {
        private final AtomicBoolean released = new AtomicBoolean();

        @Override
        public void run() {
            if (released.compareAndSet(false, true)) {
                releaseNativeResource();
            }
        }
    }

    private final State state = new State();
    private final Cleaner.Cleanable cleanable =
            CLEANER.register(this, state);

    @Override
    public void close() {
        cleanable.clean();
    }

    private static void releaseNativeResource() {
        // Close the native handle or release the actual resource.
    }
}
~~~

Using try-with-resources:

~~~java
try (NativeResource resource = new NativeResource()) {
    resource.use();
}
~~~

Upon exiting the try block, Java calls `close()` deterministically. If the caller forgets to close, Cleaner can execute the action when the object becomes eligible for GC, though that timing is not guaranteed.

Do not use Cleaner to replace try-with-resources for resources that need to be closed by a specific deadline or business boundary.

## 7. State Must Be Idempotent and Safe with Resource State

The at-most-once action guarantee helps prevent re-invoking the same action through Cleanable. However, State should still manage resource release idempotently, especially when the resource also has another close path or multiple wrapper layers.

You can use `AtomicBoolean.compareAndSet`:

~~~java
if (released.compareAndSet(false, true)) {
    nativeHandle.close();
}
~~~

Only the thread transitioning the state from `false` to `true` performs the release operation.

If cleanup consists of multiple steps, clearly define the state when a step fails. Do not set the `released` flag after releasing if doing so would allow two threads to begin releasing simultaneously. Conversely, if you set the flag first and then the close operation fails, decide whether to retry or record an error state; Cleaner does not decide this recovery policy automatically.

If `use()` can run concurrently with `close()`, synchronize handle access and handle closing. `AtomicBoolean` only guards the state transition; it does not automatically make all operations on the native handle thread-safe.

## 8. Cleaner Thread and reachabilityFence

Java 9 provides `Reference.reachabilityFence(Object)` to ensure an object is still considered strongly reachable up to the fence call site.

This API is useful when a wrapper is using a resource tied to another object, but the JIT may determine that the reference variable is no longer used and treat the object as unreachable earlier than the programmer intuitively expects.

Conceptual example:

~~~java
try {
    useNativeResource(resource);
} finally {
    Reference.reachabilityFence(resource);
}
~~~

The fence does not lock threads, does not keep the object alive forever, and does not replace lifecycle management. It only guarantees reachability up to the fence point during that execution.

If a native operation depends on the wrapper staying alive throughout its execution, place the fence after the last operation requiring the wrapper. Do not use the fence as a way to arbitrarily delay cleanup.

## 9. Complete Example: Explicit Close and Concurrent clean()

File `CleanerConcurrencyDemo.java`:

~~~java
import java.lang.ref.Cleaner;
import java.lang.ref.Reference;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public class CleanerConcurrencyDemo {
    private static final Cleaner CLEANER = Cleaner.create();

    private static final class State implements Runnable {
        private final AtomicBoolean released = new AtomicBoolean();

        @Override
        public void run() {
            if (released.compareAndSet(false, true)) {
                System.out.println("release resource");
            }
        }

        boolean isReleased() {
            return released.get();
        }
    }

    private static final class Resource implements AutoCloseable {
        private final State state = new State();
        private final Cleaner.Cleanable cleanable =
                CLEANER.register(this, state);

        void use() {
            if (state.isReleased()) {
                throw new IllegalStateException("Resource is closed");
            }
            System.out.println("use resource");
        }

        @Override
        public void close() {
            cleanable.clean();
        }
    }

    public static void main(String[] args) throws Exception {
        try (Resource resource = new Resource()) {
            resource.use();
        }

        Object referent = new Object();
        AtomicInteger actionRuns = new AtomicInteger();
        Cleaner.Cleanable cleanable =
                CLEANER.register(referent, actionRuns::incrementAndGet);

        int threadCount = 4;
        ExecutorService executor =
                Executors.newFixedThreadPool(threadCount);
        CountDownLatch ready = new CountDownLatch(threadCount);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<?>> futures = new ArrayList<>();

        try {
            for (int i = 0; i < threadCount; i++) {
                futures.add(executor.submit(() -> {
                    ready.countDown();
                    start.await();
                    cleanable.clean();
                    return null;
                }));
            }

            if (!ready.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Workers did not become ready");
            }

            start.countDown();

            for (Future<?> future : futures) {
                future.get();
            }
        } finally {
            start.countDown();
            executor.shutdown();
            try {
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    executor.shutdownNow();
                }
            } finally {
                Reference.reachabilityFence(referent);
            }
        }

        System.out.println("concurrent cleanup count: " + actionRuns.get());
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac --release 17 -Xlint:all CleanerConcurrencyDemo.java
java CleanerConcurrencyDemo
~~~

Exact stdout:

~~~text
use resource
release resource
concurrent cleanup count: 1
~~~

The first part shows try-with-resources invoking explicit close and the cleaning action releasing the resource only once. The second part has four threads concurrently calling `clean()` on a single Cleanable; the action increments the counter only once.

The example keeps the referent alive using `Reference.reachabilityFence` until the explicit calls finish. As a result, the test output does not depend on when GC runs.

## 10. Common Pitfalls

| Pitfall | Cause | How to Handle |
|---|---|---|
| Thinking the action is guaranteed to run right when the object is no longer used | Cleaner depends on GC and has no deadline | Use close/try-with-resources for deterministic release |
| Calling clean() multiple times and worrying the resource is closed repeatedly | Cleanable guarantees the action runs at most once | Use the same Cleanable for close and fallback cleanup |
| Using a lambda that captures `this` as the action | The action keeps the referent reachable | Separate State into a static nested class |
| Using a non-static inner class as State | Inner class implicitly holds a reference to the outer object | Use a static nested class or independent state object |
| Assuming clean() always runs on the Cleaner thread | Explicit calls run the action on the caller thread | Design the action to be safe in both contexts |
| Blocking for a long time in the cleaning action | Can keep the Cleaner thread busy and delay other cleanups | Keep the action short and avoid blocking |
| Thinking at-most-once means exactly-once | The action may never be triggered if the object remains reachable | Close proactively; Cleaner is only a fallback |
| Assuming Cleanable protects all resource operations | The API only guarantees single execution of the action | Synchronize use/close and resource state separately |
| Forgetting to keep the Cleaner alive | A Cleaner that is no longer referenced may not perform expected cleanup | Manage the Cleaner in a static field or application-level lifecycle |
| Not handling errors in the action | Cleanup errors can lose information or affect the executing thread | Catch/record errors appropriately inside the action |
| Using Cleaner instead of AutoCloseable | Cannot control GC timing | Provide close and try-with-resources |

## 11. Implementation Checklist

- Create a Cleaner with a sufficiently long lifetime, typically at the class or service level.
- Register the referent with an independent action.
- Ensure the action and all objects it holds do not strongly reference back to the referent.
- Prefer a static nested State to avoid implicit outer references.
- Use `Cleanable.clean()` in close for explicit release.
- Rely on at-most-once when multiple threads call clean concurrently.
- Use `AtomicBoolean` or appropriate synchronized state for handle release.
- Do not assume the action always runs on the Cleaner thread.
- Do not let the action block or perform prolonged heavy work.
- Do not rely on Cleaner for deadlines or business correctness.
- Separately synchronize resource usage operations with closing operations if they can contend.
- Use `Reference.reachabilityFence` when reachability must be guaranteed up to a specific point.

## 12. References

- [Cleaner — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ref/Cleaner.html)
- [Cleaner.Cleanable — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ref/Cleaner.Cleanable.html)
- [Reference.reachabilityFence — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ref/Reference.html#reachabilityFence(java.lang.Object))
- [JEP 421 — Deprecate Finalization for Removal](https://openjdk.org/jeps/421)

Cleaner supports running cleanup at most once even when GC and multiple threads race to call clean. For timely resource management, combine Cleaner with AutoCloseable: close releases explicitly, while Cleaner acts as a fallback layer when callers forget to close.

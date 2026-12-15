# Cleaner, Cleanable, and Cleaning Actions

`Cleaner` was added in Java 9 to register a cleaning action to be performed when an object becomes *phantom reachable*. This API is useful as a fallback mechanism for resources that reside outside the Java heap, such as native memory or system resources managed directly by the application.

`Cleaner` does not replace `try-with-resources` or `AutoCloseable`. Garbage collection and cleaner execution do not have deterministic timing; applications that need to release files, sockets, locks, or resources with clear lifecycles must close them proactively. The safe pattern is to provide `close()` for immediate release while registering `Cleaner` as a last line of defense if the caller forgets to close.

## Objectives

- Understand the roles of `Cleaner`, `Cleaner.Cleanable`, and the cleaning action.
- Register an action using `Cleaner.register()`.
- Understand phantom reachability and when an action may run.
- Ensure the action does not hold a strong reference to the object being cleaned.
- Combine `Cleaner` with `AutoCloseable` and try-with-resources.
- Use `Reference.reachabilityFence()` when working with native resources.
- Write short actions that are safe to run on the cleaner thread and execute at most once.
- Recognize the limitations of Cleaner and common pitfalls.

## 1. Key Components

`Cleaner` is located in the `java.lang.ref` package. A cleaner manages registrations and executes cleaning actions when a registered object is no longer reachable according to phantom reachability rules.

| Component | Role |
| --- | --- |
| `Cleaner` | Manages registrations and runs cleaning actions |
| `Cleaner.Cleanable` | Handle representing a registration; call `clean()` to request immediate cleanup |
| Cleaning action (`Runnable`) | Code that releases the resource, running at most once |
| Referent | Object passed to `register()` and tracked for reachability |

Basic registration:

~~~java
Cleaner cleaner = Cleaner.create();
Cleaner.Cleanable cleanable = cleaner.register(referent, cleanupAction);
~~~

`register()` returns a `Cleaner.Cleanable`. When the referent becomes phantom reachable, the cleaner may run the action. If the application calls `cleanable.clean()` first, the action runs upon explicit request and the registration is handled; a second cleanup call does not re-run the action.

## 2. When Does Cleaner Run?

Cleaner relies on phantom reachability. When no strong references or appropriate weak/soft references keep the object alive, the object can reach the phantom reachable state. Cleaner detects the corresponding registration and schedules execution of the action.

~~~text
Object is still strongly referenced
          |
          v
No strong references to the object remain
          |
          v
Object becomes phantom reachable
          |
          v
Cleaner detects the registration
          |
          v
Cleaning action is executed
~~~

It is impossible to predict exactly when the GC will run or when the cleaner thread will execute the action. `System.gc()` is only a request/hint to the runtime, not a command guaranteeing immediate cleanup. Programs also must not assume that all actions will complete before the JVM exits.

By default, Cleaner uses a daemon thread to process actions. A daemon thread does not keep the JVM alive just to wait for resource cleanup; if the application exits, pending actions may not be executed. Therefore, Cleaner is only a fallback mechanism, not a guarantee of timely release.

## 3. Registering an Action with register()

API:

~~~java
Cleaner.Cleanable register(Object obj, Runnable action)
~~~

`obj` is the object to track. `action` is the `Runnable` executed when the object becomes phantom reachable or when `Cleanable.clean()` is called.

~~~java
private static final Cleaner CLEANER = Cleaner.create();

private final Cleaner.Cleanable cleanable;

ResourceOwner() {
    State state = new State(nativeHandle);
    cleanable = CLEANER.register(this, state);
}
~~~

Typically, you should use a shared Cleaner for multiple objects within the same management scope, rather than creating a new Cleaner for each resource. Each Cleaner has its own action execution mechanism; creating too many cleaners increases thread count and unnecessary management overhead.

## 4. Most Important Rule: The Action Must Not Retain the Referent

The cleaning action must not hold a direct or indirect strong reference to the registered object. If the action keeps the referent alive, the referent will never become phantom reachable and the action will not be triggered by GC as expected.

Dangerous example:

~~~java
// Avoid: the lambda may capture this.
cleanable = CLEANER.register(this, () -> releaseResource(this.handle));
~~~

The lambda above holds a reference to `this` in order to read `handle`. Cleaner holds the action; the action holds the object; the object therefore cannot become phantom reachable.

### 4.1. Separating Resource State into a Static Class

The safe pattern is to place the data needed for release into an independent state object. The state object does not hold the owner, and the cleaning action holds only that state.

~~~java
private static final class State implements Runnable {
    private final long nativeHandle;

    State(long nativeHandle) {
        this.nativeHandle = nativeHandle;
    }

    @Override
    public void run() {
        releaseNativeResource(nativeHandle);
    }
}

private final Cleaner.Cleanable cleanable;

ResourceOwner(long handle) {
    State state = new State(handle);
    cleanable = CLEANER.register(this, state);
}
~~~

`State` is a `static` nested class, so it has no implicit reference to the outer instance. The action holds only the state and the resource handle to release.

Avoid using a non-static inner class for the action: every instance of a non-static inner class holds an implicit reference to the enclosing object. Lambdas created inside instance methods can also capture `this`; inspect closures carefully.

### 4.2. The Action Holds Only Data Needed for Release

State can hold a native pointer, a file descriptor, or an independent resource management object. It should not hold:

- A reference to the owner/referent.
- A callback or lambda that captures the owner.
- Another object that has a reference path back to the owner.
- A collection or context that inadvertently retains the owner.

Separating state also allows the action to run without needing to call instance methods on an object that has already been collected.

## 5. Cleanable.clean(): Explicit Cleanup

`Cleaner.Cleanable.clean()` requests that the cleaning action be performed immediately. If the action is invoked due to `clean()`, it runs synchronously on the thread calling `clean()`. The action is executed at most once; calling `clean()` again does not repeat the release.

~~~java
public final class ResourceOwner implements AutoCloseable {
    private final Cleaner.Cleanable cleanable;

    @Override
    public void close() {
        cleanable.clean();
    }
}
~~~

This is how Cleaner is integrated with an explicit resource lifecycle. `close()` calls `cleanable.clean()` to share a single cleanup path for both cases where the caller closes proactively and where Cleaner performs fallback cleanup.

Because the action runs synchronously when `clean()` is called, `close()` can take as long as the action takes to execute. Do not put long-blocking operations inside the action.

## 6. Combining AutoCloseable and try-with-resources

For resources that can be closed explicitly, the managing class should implement `AutoCloseable`. Callers use try-with-resources to ensure `close()` is invoked even if the block throws an exception.

~~~java
try (ResourceOwner resource = new ResourceOwner()) {
    resource.use();
}
~~~

Upon leaving the block, Java calls `resource.close()`. If `close()` calls `cleanable.clean()`, the action runs immediately on the current thread. If the caller fails to close the object, Cleaner can still run the action after the referent becomes phantom reachable.

### 6.1. Preventing Double Release

Because `Cleanable.clean()` triggers the action at most once, the same action can be used for both explicit close and fallback cleanup. If the action can be invoked via a path other than Cleanable, the state should protect the release operation itself using an atomic flag or appropriate synchronization mechanism.

Example:

~~~java
private static final class State implements Runnable {
    private final AtomicBoolean cleaned = new AtomicBoolean();

    @Override
    public void run() {
        if (cleaned.compareAndSet(false, true)) {
            releaseNativeResource();
        }
    }
}
~~~

An atomic guard ensures the release section executes only once if multiple call paths can request cleanup simultaneously. Choose synchronization appropriate for the actual resource; do not assume `AtomicBoolean` automatically makes all other operations using the resource safe under concurrent closing.

## 7. Reference.reachabilityFence()

`Reference.reachabilityFence(obj)` was added in Java 9. It ensures that `obj` remains strongly reachable at least until after the fence call.

This is important when a method uses a native resource managed by Cleaner. The JIT may consider the object no longer in use after the last access to its fields, even while the method is still executing a native operation. If the owner becomes phantom reachable too early, Cleaner could release the native resource while the operation is still using it.

Place the fence in a `finally` block after using the resource:

~~~java
void useNativeResource() {
    try {
        performNativeOperation(state.nativeHandle);
    } finally {
        Reference.reachabilityFence(this);
    }
}
~~~

The fence keeps the owner reachable until the operation finishes, thereby preventing GC-triggered cleanup from running prematurely. It does not replace synchronization and does not prevent another thread from calling `close()` explicitly. If `use()` and `close()` can run concurrently, the managing class must define and synchronize that lifecycle itself.

## 8. Designing Safe Cleaning Actions

Actions typically run on the cleaner thread when triggered by GC. Therefore, an action should:

- Complete quickly and avoid blocking for long periods.
- Not wait on another task that needs the cleaner thread to make progress.
- Not call back into code that might register with or wait on the same cleaner in a way that causes deadlock.
- Not depend on the state of an owner object that is no longer reachable.
- Handle errors internally and avoid letting exceptions escape from the action.
- Not access UI, thread-locals, or contexts tied to the thread that created the resource.

If one action blocks, other actions managed by the same Cleaner can be delayed. Release resources with short operations; if a complex shutdown procedure is needed, perform it via an explicit close API beforehand.

Cleaner is not the right place to run business logic, send user notifications, or perform work that must be guaranteed to complete. Keep actions to minimal resource release.

## 9. Cleaner and Other Resource Management Mechanisms

| Mechanism | Execution Timing | When to Use |
| --- | --- | --- |
| try-with-resources / `AutoCloseable` | At the end of the block or when exiting the block due to an exception | Resources that need to be released at a clear point in time |
| `Cleanable.clean()` | Immediately on the thread calling `clean()` | Caller proactively requests cleanup |
| Cleaner after phantom reachability | Non-deterministic; depends on GC and the cleaner thread | Fallback mechanism when the caller forgets cleanup |
| `finally` | When control flow leaves the try block | Releasing or reverting synchronous operations within a method |

For files, sockets, streams, JDBC connections, and APIs that already implement `AutoCloseable`, prefer try-with-resources. Do not create a Cleaner just to replace closing Java resources that already have an explicit lifecycle.

Cleaner is more useful when a wrapper owns native resources or resources not directly managed by the GC, and needs a fallback to reduce leak risk if callers forget to close.

## 10. Complete Example Running on Java 9

The following example uses a shared Cleaner. `State` is a static nested class and holds no reference to `CleanerResourceDemo`. `close()` calls `cleanable.clean()`; the action runs immediately and prints the release message only once. The example uses a simulated resource to demonstrate the lifecycle without allocating native memory.

**File:** `CleanerResourceDemo.java`

~~~java
import java.lang.ref.Cleaner;
import java.lang.ref.Reference;
import java.util.concurrent.atomic.AtomicBoolean;

public final class CleanerResourceDemo implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    private static final class State implements Runnable {
        private final int id;
        private final AtomicBoolean cleaned = new AtomicBoolean();

        State(int id) {
            this.id = id;
        }

        void use() {
            if (cleaned.get()) {
                throw new IllegalStateException("resource is already cleaned");
            }
            System.out.println("using resource #" + id);
        }

        @Override
        public void run() {
            if (cleaned.compareAndSet(false, true)) {
                System.out.println("released resource #" + id);
            }
        }
    }

    private final State state;
    private final Cleaner.Cleanable cleanable;

    CleanerResourceDemo(int id) {
        state = new State(id);
        cleanable = CLEANER.register(this, state);
    }

    void use() {
        try {
            state.use();
        } finally {
            Reference.reachabilityFence(this);
        }
    }

    @Override
    public void close() {
        cleanable.clean();
    }

    public static void main(String[] args) {
        try (CleanerResourceDemo resource = new CleanerResourceDemo(7)) {
            resource.use();
        }
        System.out.println("scope exited");
    }
}
~~~

Compile and run with JDK 9 or later:

~~~text
javac --release 9 CleanerResourceDemo.java
java CleanerResourceDemo
~~~

Output:

~~~text
using resource #7
released resource #7
scope exited
~~~

Explanation:

1. `Cleaner.create()` creates a shared Cleaner.
2. The constructor creates an independent `State` and registers `this` with that state.
3. `use()` checks the state and simulates using the resource.
4. `Reference.reachabilityFence(this)` keeps the owner reachable until the `use` operation finishes.
5. Try-with-resources calls `close()` upon exiting the block.
6. `close()` calls `cleanable.clean()`; the `State.run()` action runs synchronously and prints `released resource #7`.
7. Cleaner guarantees the action does not run repeatedly if GC later detects that the referent is no longer reachable.

The example proactively calls `close()`, so the output is deterministic. Do not add `System.gc()` to expect fallback cleanup in tests, because GC and cleaner thread timing are not guaranteed.

## 11. Common Pitfalls

| Pitfall | Cause | How to Handle |
| --- | --- | --- |
| Using Cleaner instead of try-with-resources | Cleaner has no deterministic execution timing | Use `AutoCloseable` and explicit close; use Cleaner only as a fallback |
| Action captures `this` | Cleaner holds the action, and the action keeps the referent alive | Place the handle in an independent state, usually a static nested class |
| Using a non-static inner class as the action | Inner class holds an implicit reference to the owner | Use a static nested class |
| Creating one Cleaner per resource | Increases cleaner thread count and management overhead | Use a shared Cleaner within an appropriate scope |
| Calling `System.gc()` and assuming the action runs immediately | GC and the cleaner thread have no deterministic schedule | Do not rely on GC to close resources that have deadlines |
| Action performs I/O or waits for a long time | Can delay other cleanups belonging to the same Cleaner | Keep the action short and non-blocking |
| Action throws an exception | Cleanup is hard to observe and handle reliably | Catch/record errors appropriately inside the action; do not let exceptions escape |
| Forgetting `cleanable.clean()` in close | Explicit close does not release on demand | Have `close()` invoke the same action via Cleanable |
| Using a native handle after the object may be collected | The owner may become phantom reachable too early | Use `Reference.reachabilityFence(this)` after native operations |
| Thinking reachabilityFence prevents explicit close | The fence only protects reachability with respect to GC | Synchronize `use()` and `close()` if they can run concurrently |
| Thinking Cleaner guarantees execution before JVM exit | The cleaner thread is a daemon | Do not use Cleaner for cleanup that must complete before shutdown |

## 12. Practical Rules

1. Use try-with-resources and `AutoCloseable` as the primary release path.
2. Use Cleaner as a fallback for native resources or resources managed directly by the class.
3. Use a shared Cleaner rather than creating a separate Cleaner for each object.
4. Register the action via `register(referent, state)` after the cleanup state is ready.
5. Do not let the action retain the referent directly or through an intermediate object.
6. Use a static nested state class to avoid implicit capture of the owner.
7. Have `close()` call `cleanable.clean()` so explicit cleanup and fallback share a single action.
8. Keep the action short, no-throw, and non-blocking.
9. Use `Reference.reachabilityFence(this)` after operations using native resources.
10. Synchronize manually if `close()` can race with operations using the resource.
11. Do not rely on `System.gc()` or Cleaner to complete work with deadlines.
12. Test the explicit close path; do not write tests that depend on GC timing.

## 13. Self-Check

- Which Java version added Cleaner? Java 9.
- What does `Cleaner.register()` take? A referent and a cleaning action (`Runnable`).
- What type does `register()` return? `Cleaner.Cleanable`.
- When does Cleaner trigger the action automatically? When the referent becomes phantom reachable and the cleaner thread processes the registration.
- Can you accurately predict when a GC-triggered action runs? No.
- What does `Cleanable.clean()` do? Requests immediate execution of the action; when called explicitly, the action runs synchronously and executes at most once.
- Why must the action not retain `this`? Because the action keeps the referent alive, preventing phantom reachability.
- Why should a static nested State be used? To avoid an implicit reference to the owner.
- Does Cleaner replace try-with-resources? No; deterministic cleanup must use explicit close.
- What does `Reference.reachabilityFence()` do? Keeps the object strongly reachable until after the fence call.
- Does reachabilityFence block another thread from calling close? No.
- Does Cleaner guarantee the action runs before the JVM exits? No; the cleaner thread is a daemon by default.

Key takeaway: **Cleaner is a fallback cleanup mechanism based on phantom reachability.** Use `AutoCloseable` for explicit release, `Cleanable.clean()` to invoke the action immediately, decouple the action from the referent, and use `reachabilityFence()` when working with native resources.

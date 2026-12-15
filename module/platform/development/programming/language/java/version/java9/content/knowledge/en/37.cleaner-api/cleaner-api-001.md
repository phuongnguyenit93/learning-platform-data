# Distinguishing Object Lifetime from Off-Heap Resource Lifetime

A Java object and the resource that object represents can have two different lifetimes. The wrapper object resides on the Java heap and is managed by the Garbage Collector (GC). Off-heap resources such as native memory, file descriptors, socket handles, or handles allocated by a native library need to be released according to their own contract. When the wrapper is no longer referenced, that does not mean the external resource has been released immediately.

`java.lang.ref.Cleaner` (available since Java 9) provides a fallback mechanism to run a cleanup action when an object has become phantom-reachable. Cleaner helps reduce the consequences when code forgets to close a resource, but it does not replace explicit closing. For resources that need to be released in a timely manner, design `AutoCloseable` and use `try-with-resources`; Cleaner is only the last line of defense.

## 1. Two Different Lifetimes

| Java Object | Off-Heap Resource |
|---|---|
| Allocated on the heap and tracked by the GC | May reside in native memory or be managed by the OS/native library |
| Can be collected when no suitable strong/soft/weak references remain | Not automatically released just because the Java wrapper is no longer used |
| GC collection timing is non-deterministic | Requires a release/close API corresponding to the resource |
| GC reclaims the object's heap memory | Native allocator or OS reclaims the resource upon an appropriate release operation |

For example, a Java class may hold a `long nativeHandle` pointing to a memory region allocated by a C library. The GC understands the Java object and the `nativeHandle` field as data on the heap; the GC does not understand the memory region that number represents. If the wrapper disappears without calling the native release function, the off-heap memory can leak even though the heap is collected normally.

Conversely, a Java object may still be alive on the heap after the resource it represents has been closed. Therefore, the API needs to track the closed state and reject subsequent operations.

## 2. How Does Cleaner Work?

Cleaner tracks a referent using a phantom reference-based mechanism. When a registered object becomes phantom-reachable, Cleaner schedules the registered action to run on Cleaner's background thread.

Main components:

- `Cleaner.create()` creates a shared Cleaner for a group of resources.
- `cleaner.register(referent, action)` registers the object to track and returns a `Cleaner.Cleanable`.
- `Cleanable.clean()` triggers the action explicitly. The action is performed at most once; calling `clean()` again does not release the resource a second time.
- If the program does not call `clean()`, Cleaner may run the action after the referent becomes phantom-reachable.

The GC does not guarantee when an object becomes phantom-reachable or when Cleaner runs the action. The action may run late; the process may also terminate before the action is executed. Do not use Cleaner as a mechanism to guarantee closing files, returning pool connections, releasing locks, or completing transactions on time.

When `Cleanable.clean()` is called explicitly, the action is executed immediately in the calling thread. When Cleaner detects that the referent is phantom-reachable, the action is executed on a background thread. Write actions that are short, safe for concurrent execution, and do not depend on a specific thread.

## 3. Explicit Closing Remains the Primary Path

Design the resource wrapper to implement `AutoCloseable` so callers can use `try-with-resources`:

```java
try (NativeResource resource = new NativeResource(handle)) {
    resource.use();
}
// close() has already run before exiting the block.
```

In `close()`, you can call `cleanable.clean()` to trigger the same action and unregister from Cleaner. This allows both paths to share the same release logic:

1. Application calls `close()` → action runs immediately → handle is released.
2. Application forgets to call `close()` → wrapper becomes phantom-reachable → Cleaner runs the fallback action.
3. If both paths occur close together, `Cleanable` ensures the action runs only once.

This is a defensive pattern: `close()` provides determinism; Cleaner helps limit leaks when the caller fails to follow the contract.

## 4. The Cleanup Action Must Not Retain the Wrapper

This is the most important rule when using Cleaner. The action is retained by Cleaner until the referent is collected. If the action holds a strong reference to the referent itself, the referent can never become phantom-reachable and the action will never be triggered.

Avoid the following patterns:

```java
class NativeResource {
    private final Cleaner.Cleanable cleanable;

    NativeResource() {
        // Wrong: the lambda references this and thus retains the wrapper.
        cleanable = CLEANER.register(this, () -> release(this));
    }
}
```

A non-static inner class also holds an implicit reference to the outer instance. A lambda that accesses fields or methods of `this` may also capture the wrapper.

Instead, use an independent state object, typically a static nested class, holding only the data needed to release the resource:

- The native handle or address to release.
- Status flags or small data needed for cleanup.
- Do not retain the wrapper, and do not retain an object graph with a reference path back to the wrapper.
- Do not retain collections, callbacks, or lambdas that could capture the wrapper.

## 5. Make Cleanup Idempotent and Contention-Safe

Cleanup can be invoked from `close()` or from the Cleaner thread. Design the action to release at most once:

```java
private static final class State implements Runnable {
    private final AtomicLong handle;

    State(long handle) {
        this.handle = new AtomicLong(handle);
    }

    @Override
    public void run() {
        long value = handle.getAndSet(0);
        if (value != 0) {
            NativeApi.release(value);
        }
    }
}
```

`getAndSet(0)` retrieves the old handle and sets the state to a sentinel value in a single atomic operation. Only one thread receives a non-zero handle; subsequent calls do not release again. This example assumes `0` means the handle is closed. If the native library allows `0` as a valid handle, use a separate state flag instead of this sentinel.

Atomic state helps prevent double-free, but it does not automatically protect a native operation running concurrently with `close()`. If `use()` and `close()` can run from multiple threads, the wrapper must coordinate the lifecycle using locks, state, or an appropriate ownership mechanism so the handle is not released while an operation is still using it.

## 6. Complete Example with Cleaner and try-with-resources

The example below simulates a wrapper that owns a native handle. `NativeApi` is a stub so the program runs standalone; in a real application, `release()` would call the corresponding JNI API or native library. The example focuses on ownership and lifecycle, without pretending to allocate native memory using a Java variable.

**Main.java**

```java
import java.lang.ref.Cleaner;
import java.lang.ref.Reference;
import java.util.concurrent.atomic.AtomicLong;

public class Main {
    private static final Cleaner CLEANER = Cleaner.create();

    private static final class NativeState implements Runnable {
        private final AtomicLong handle;

        NativeState(long handle) {
            this.handle = new AtomicLong(handle);
        }

        long currentHandle() {
            return handle.get();
        }

        @Override
        public void run() {
            long value = handle.getAndSet(0);
            if (value != 0) {
                NativeApi.release(value);
            }
        }
    }

    private static final class NativeResource implements AutoCloseable {
        private final NativeState state;
        private final Cleaner.Cleanable cleanable;

        NativeResource(long handle) {
            state = new NativeState(handle);
            cleanable = CLEANER.register(this, state);
        }

        void use() {
            synchronized (this) {
                long value = state.currentHandle();
                if (value == 0) {
                    throw new IllegalStateException("Resource is closed");
                }

                try {
                    NativeApi.use(value);
                } finally {
                    Reference.reachabilityFence(this);
                }
            }
        }

        @Override
        public void close() {
            synchronized (this) {
                cleanable.clean();
            }
        }
    }

    private static final class NativeApi {
        static void use(long handle) {
            System.out.println("using native handle: " + handle);
        }

        static void release(long handle) {
            // Stand-in for the native library release function.
            System.out.println("released native handle: " + handle);
        }
    }

    public static void main(String[] args) {
        try (NativeResource resource = new NativeResource(42)) {
            resource.use();
        }
        System.out.println("after try-with-resources");

        NativeResource resource = new NativeResource(99);
        resource.close();
        resource.close();
        System.out.println("close called twice safely");
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 -Xlint:all Main.java
java Main
```

Stdout output:

```text
using native handle: 42
released native handle: 42
after try-with-resources
released native handle: 99
close called twice safely
```

Explanation:

1. `NativeResource` creates a separate state holding the handle and registers the state as the cleanup action. The state has no back-reference to the wrapper.
2. `resource.use()` checks that the handle is still open, performs the simulated native operation, and uses `Reference.reachabilityFence(this)` so the wrapper is not considered unreachable before the operation finishes.
3. When the `try-with-resources` block finishes, `close()` calls `cleanable.clean()` and releases handle `42` immediately on the current thread.
4. The second resource is closed twice, but handle `99` is released only once.
5. If the caller forgets to close the resource, Cleaner may run the same action after the wrapper becomes phantom-reachable. The timing of this fallback path is non-deterministic, so the example does not use `System.gc()` to assert its stdout.

`Reference.reachabilityFence()` has been available since Java 9. It ensures the referent remains strongly reachable up to the fence point, which is useful when a wrapper owns a native resource and native code is actively using the handle. The fence does not replace synchronization between `use()` and `close()`; the example uses the same monitor so two explicit operations do not release the handle while it is in use.

## 7. DirectByteBuffer and Native Memory

`ByteBuffer.allocateDirect(capacity)` creates a direct buffer whose contents reside outside the Java heap. The `ByteBuffer` object itself is still a Java object on the heap; the backing data resides in native memory.

This creates two lifetimes:

- The GC manages the `ByteBuffer` wrapper.
- The backing native memory needs to be reclaimed via the implementation's internal management mechanism when the buffer is no longer used.

The `ByteBuffer` API does not provide a public `close()` method to release direct memory on demand. Do not rely on GC timing to regulate native memory usage, and do not call internal APIs or reflection to force-free the buffer. If an application needs deterministic control over native memory lifetime, choose an API with clear ownership and scope.

## 8. MemorySegment and Arena on JDK 22 and Later

For new applications running on JDK 22+, the Foreign Function & Memory API has been finalized. `Arena` provides a lifetime/scope for native memory; closing an Arena releases the segments managed by that Arena and makes those segments no longer accessible.

Example:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(1024);
    segment.set(ValueLayout.JAVA_INT, 0, 42);

    int value = segment.get(ValueLayout.JAVA_INT, 0);
    System.out.println(value);
}
// Arena is closed; segment can no longer be used.
```

`Arena.ofConfined()` is suitable when a single thread owns and uses the segment; `Arena.ofShared()` is for cases requiring access from multiple threads according to the API contract. Both have an explicit lifecycle via `close()`. This is a better choice when an application needs to manage native memory with a clear scope, rather than waiting for the GC and Cleaner to decide when to reclaim it.

Cleaner remains useful for custom native resource wrappers or as a fallback when callers forget to close. If using FFM Arena, prefer closing the Arena by scope and do not use Cleaner to replace timely closing of the Arena.

## 9. Common Pitfalls

| Pitfall | Consequence | How to Handle |
|---|---|---|
| Assuming GC of the wrapper immediately releases native memory | Native memory or file descriptor leak for an indeterminate duration | Close explicitly; use Cleaner only as a fallback |
| Action captures `this` | Cleaner keeps the referent alive; action never runs | Use an independent static state object |
| Creating a Cleaner per resource | Creates many threads and unnecessary overhead | Use a shared Cleaner for a group of resources |
| Non-idempotent cleanup | Double-free when multiple close paths occur together | Use atomic state or a one-shot mechanism |
| Using Cleaner for transactions or locks | Non-deterministic cleanup timing, potentially causing business logic errors | Commit/rollback and unlock explicitly in `finally` |
| Calling `System.gc()` to wait for cleanup | GC is only a request/hint and does not guarantee timely action execution | Test explicit cleanup; treat GC-based testing as best-effort only |
| Cleanup performs I/O or waits a long time | Can delay other cleanup actions | Keep actions short; offload heavy work to a dedicated management mechanism |
| Allowing `use` and `close` to race | May use a handle after it has been released | Coordinate ownership and synchronize the two operations |
| Treating a direct buffer as a resource with `close()` | The API has no public close contract | Consider FFM Arena on JDK 22+ or a native wrapper implementing `AutoCloseable` |

Do not use finalization to manage resources. Finalization has been deprecated for removal and does not provide deterministic release timing. For new code, use `AutoCloseable`, try-with-resources, Cleaner as a fallback, or FFM Arena when appropriate.

## 10. Resource Wrapper Design Checklist

- Does the wrapper implement `AutoCloseable` and have an explicit `close()`?
- Can callers use try-with-resources?
- Is the Cleaner action independent, without capturing `this` or holding an object graph leading back to the referent?
- Is the action idempotent, thread-safe, short, and non-blocking?
- Is the native handle transitioned to a closed state before release to prevent double-free?
- Are `use()` and `close()` coordinated to prevent use-after-free?
- Is `Reference.reachabilityFence(this)` needed after native call sections?
- If release fails, does the explicit close path have a way to report errors to the caller? Does the Cleaner fallback have its own error-recording policy?
- Are you relying on GC or `System.gc()` to meet resource deadlines?
- If allocating new native memory on JDK 22+, would `Arena` represent the scope more appropriately?

The lifetime of a Java object and the lifetime of an off-heap resource must be designed separately. The GC only manages objects on the heap; `Cleaner` can run an action when the wrapper becomes phantom-reachable, but the timing is non-deterministic. Close resources explicitly with `AutoCloseable` and try-with-resources, keep cleanup state independent of the wrapper, protect native operations with appropriate ownership/synchronization, and use Arena/MemorySegment on JDK 22+ when you need native memory lifetimes with explicit scopes.

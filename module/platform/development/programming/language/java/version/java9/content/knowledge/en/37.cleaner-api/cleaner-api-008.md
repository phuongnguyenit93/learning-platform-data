# Prioritizing Explicit Resource Closing in the Main Processing Flow

## 1. What Is Cleaner Used For?

`Cleaner` was added in Java 9 in the `java.lang.ref` package. It manages registered objects along with their corresponding cleaning actions. When a registered object becomes *phantom reachable*, Cleaner receives notification via the `PhantomReference` and `ReferenceQueue` mechanism, and can then run the action to release remaining resources.

Cleaner is useful for classes that manage off-heap resources such as:

- File descriptors, file channels, or operating system handles.
- Native memory or resources allocated via JNI.
- Handles to a native object that the Java GC does not automatically release according to the desired lifecycle.
- Resources that need a fallback plan if the caller forgets to call `close()`.

Cleaner is a fallback cleanup mechanism when an object is no longer in use. It does not replace explicit resource closing. If the application knows when work is done, close the resource immediately at that point.

## 2. Always Prefer AutoCloseable and try-with-resources

For resources with a deterministic lifecycle, the class should implement `AutoCloseable` or `Closeable` and provide `close()`:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    // read data
}
~~~

Upon exiting the `try` block, Java automatically calls `close()`, even if the block body terminates due to an exception. This releases the resource promptly and allows close errors to be reported back to the caller per try-with-resources exception rules.

Design priority order:

1. **Explicit closing:** call `close()` when the resource is no longer needed.
2. **Try-with-resources:** let the language automatically call `close()` at the end of the usage scope.
3. **Cleaner:** act as a fallback if an object is forgotten and becomes phantom reachable.

Do not wait for the GC to release files, sockets, locks, or native memory in the main processing flow. The GC has no deadline and makes no commitment to run at a specific time.

## 3. How Cleaner Works

Create a Cleaner:

~~~java
private static final Cleaner CLEANER = Cleaner.create();
~~~

Register an object and cleaning action:

~~~java
Cleaner.Cleanable cleanable = CLEANER.register(object, action);
~~~

Where:

- `object` is the referent being tracked.
- `action` is a `Runnable` containing the information needed to release the resource.
- `register` returns a `Cleaner.Cleanable`, representing that registration and action.

Cleaner uses phantom reachability. When the object is no longer strongly reachable, Cleaner can process the corresponding registration and run the action. The application cannot retrieve the referent from a phantom reference to call methods on the lost object; the action itself must hold the state/resource to be cleaned up.

The cleaning action is invoked at most once:

- When Cleaner detects the object is phantom reachable.
- Or earlier if code calls `cleanable.clean()` explicitly.

After `clean()` is called, the registration is cancelled and the action is executed. Calling `clean()` multiple times does not run the action repeatedly.

## 4. Why Must the Cleaning Action Not Hold a Reference to the Registered Object?

This is the most important condition when using Cleaner.

Suppose object `ManagedResource` registers an action. If the action holds a strong reference to `ManagedResource` itself, the reference graph forms a path:

~~~text
Cleaner
  └── Cleaning action
        └── ManagedResource
~~~

The object remains strongly reachable through the action, so it can never become phantom reachable. Cleaner will never receive the signal to run the action automatically.

Common mistakes:

- Using a non-static inner class as `Runnable`; the inner class holds an implicit reference to the outer instance.
- Using an anonymous class and accessing fields of the object to be cleaned up.
- Using a lambda that references `this`, calls an instance method, or reads a field of the registered object.
- Placing the registered object itself into a state object held by Cleaner.

The solution is to separate the cleanup state into a static nested class. `State` holds only the resource handle and data needed to release the resource, never holding the owner object.

~~~java
private static final class State implements Runnable {
    private final FileChannel channel;

    State(FileChannel channel) {
        this.channel = channel;
    }

    @Override
    public void run() {
        // Use only channel and internal state.
        // Do not access ManagedResource.this.
    }
}
~~~

A lambda can still be used if you are certain it does not capture the owner or a local variable holding the owner. For critical cleanup code, a static nested class is usually easier to verify.

## 5. Designing a Resource-Managing Class Properly

A class managing resources with Cleaner typically has three components:

| Component | Responsibility |
|---|---|
| Shared static Cleaner | Tracks objects and coordinates cleanup |
| State implements Runnable | Holds resource handle, closed status, and cleanup logic |
| Per-object Cleanable | Unregisters and runs the action on close or when the object is phantom reachable |

Initialization flow:

1. Open the actual resource, such as a `FileChannel`.
2. Create the state holding that resource.
3. Register `this` with the state in Cleaner.
4. Store the `Cleanable` so it can proactively unregister on close.

Explicit closing flow:

1. Close the resource in state.
2. Mark state as closed so the cleanup operation is idempotent.
3. Call `cleanable.clean()` to unregister.
4. If Cleaner calls the action later, the action sees the state is already closed and does nothing further.

State must be designed safely when cleanup can be invoked from multiple paths. Use `synchronized`, `AtomicBoolean`, or an equivalent state mechanism to ensure the resource is closed only once.

## 6. Exception Handling in Explicit Close and Cleaning Actions

There is an important difference between the two cleanup paths:

- **Explicit close:** the caller proactively calls `close()`; if closing the resource fails, an appropriate error should be reported to the caller.
- **Cleaner fallback:** the action is run by the Cleaner mechanism; exceptions thrown from a cleaning action are ignored and not propagated back to the original caller.

Therefore, `State` can provide a close method that declares checked exceptions. `close()` calls that method directly to preserve error reporting, then calls `cleanable.clean()` in `finally` to unregister. `Runnable.run()` calls the close method as well, but catches and records errors without letting exceptions escape the cleaning action.

Example:

~~~java
@Override
public void close() throws IOException {
    try {
        state.closeExplicitly();
    } finally {
        cleanable.clean();
        Reference.reachabilityFence(this);
    }
}

@Override
public void run() {
    try {
        closeExplicitly();
    } catch (IOException ex) {
        // Record fallback cleanup error.
    }
}
~~~

Do not rely on exceptions from Cleaner to report errors to code using the resource. If the caller needs to know whether closing succeeded, the caller must call `close()` explicitly.

## 7. Cleaner Thread and Requirements for Cleaning Actions

`Cleaner.create()` creates a Cleaner with a daemon thread to process phantom reachable objects and invoke cleaning actions. A Cleaner can be created with a custom `ThreadFactory` if the use case requires controlling thread creation.

Cleaning actions should follow these rules:

- **Fast:** only release the resource and update necessary state.
- **Non-blocking for long periods:** a blocking action can delay other actions sharing the same Cleaner.
- **Thread-safe:** an action may run concurrently with other actions; each resource's state must protect itself.
- **Independent:** do not call back into the registered object or rely on an application context with an incompatible lifecycle.
- **Do not throw exceptions outward:** Cleaner ignores exceptions from actions; handle or log them inside the action.

If cleanup requires waiting on the network, waiting on another thread, or performing lengthy business work, do not put that entire workflow inside a Cleaner action. Design an explicit close flow so the caller has control and receives the result.

## 8. Keeping the Object Alive While Using the Resource

A JVM optimization can cause an object to no longer be considered needed even while an instance method is still running. If Cleaner closes a native resource while the method is still using that resource, a race can occur: cleanup closes the resource first, and the method continues accessing an already-closed resource.

`Reference.reachabilityFence(object)` ensures the object remains strongly reachable up to the fence position in the execution flow.

Example:

~~~java
int read(ByteBuffer target) throws IOException {
    try {
        return state.channel.read(target);
    } finally {
        Reference.reachabilityFence(this);
    }
}
~~~

The fence should be placed after the last operation requiring the resource. It does not trigger GC, does not perform cleanup itself, and does not replace synchronization. It only guarantees that the object is not treated as unreachable before the fence position.

When a class uses Cleaner to manage a native resource, consider a reachability fence in methods using the resource held via state, especially when JIT optimizations might end the owner's lifetime before the native operation finishes.

## 9. Runnable Java Example: AutoCloseable Combined with Cleaner

The example below wraps a `FileChannel`. The caller uses `try-with-resources` to close the resource on time. Cleaner acts as a fallback if an instance is forgotten. `State` is a static nested class and holds no reference to `ManagedFile`.

~~~java
import java.io.IOException;
import java.lang.ref.Cleaner;
import java.lang.ref.Reference;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class CleanerResourceDemo {
    private static final class ManagedFile implements AutoCloseable {
        private static final Cleaner CLEANER = Cleaner.create();

        private final State state;
        private final Cleaner.Cleanable cleanable;

        ManagedFile(Path path) throws IOException {
            state = new State(FileChannel.open(path, StandardOpenOption.READ));
            cleanable = CLEANER.register(this, state);
        }

        int read(ByteBuffer target) throws IOException {
            try {
                return state.channel.read(target);
            } finally {
                Reference.reachabilityFence(this);
            }
        }

        @Override
        public void close() throws IOException {
            try {
                state.closeExplicitly();
            } finally {
                cleanable.clean();
                Reference.reachabilityFence(this);
            }
        }

        private static final class State implements Runnable {
            private final FileChannel channel;
            private boolean closed;

            State(FileChannel channel) {
                this.channel = channel;
            }

            synchronized void closeExplicitly() throws IOException {
                if (!closed) {
                    channel.close();
                    closed = true;
                    System.out.println("resource closed");
                }
            }

            @Override
            public void run() {
                try {
                    closeExplicitly();
                } catch (IOException ex) {
                    System.err.println("Cleaner cleanup failed: " + ex);
                }
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Path path = Files.createTempFile("cleaner-demo", ".txt");
        try {
            Files.write(path, "hello".getBytes(StandardCharsets.UTF_8));
            try (ManagedFile file = new ManagedFile(path)) {
                ByteBuffer buffer = ByteBuffer.allocate(5);
                file.read(buffer);
                buffer.flip();
                System.out.println("read = "
                        + StandardCharsets.UTF_8.decode(buffer));
            }
        } finally {
            Files.deleteIfExists(path);
        }
    }
}
~~~

Save the source code in `CleanerResourceDemo.java`, then compile and run with Java 17 or later:

~~~bash
javac --release 17 -Xlint:all CleanerResourceDemo.java
java CleanerResourceDemo
~~~

Output:

~~~text
read = hello
resource closed
~~~

The example also compiles and runs on Java 9:

~~~bash
javac --release 9 -Xlint:all CleanerResourceDemo.java
java CleanerResourceDemo
~~~

In the normal execution path, `try-with-resources` calls `close()` before exiting the block. `close()` closes the channel and calls `cleanable.clean()` to unregister. The action is invoked at most once; if the action runs, the state is already closed so it does not close the channel a second time.

The example tests the explicit close path. It does not attempt to prove that Cleaner runs automatically after GC, because GC timing and phantom reference processing have no deterministic guarantees. In real applications, do not use `System.gc()` to synchronize or test cleanup timing.

## 10. Choosing a Separate Cleaner vs. Sharing a Cleaner

A single Cleaner can manage multiple registrations. The API does not require each resource to create its own Cleaner.

Typically, a library can use a shared static Cleaner for instances of the same kind. This avoids creating many unnecessary daemon threads. Create a separate Cleaner only when the use case genuinely needs an independent lifecycle or thread policy.

If the Cleaner object itself becomes phantom reachable, Cleaner can terminate after pending cleaning actions complete. Therefore, a shared Cleaner should be held by a static field or an owner with a sufficiently long lifetime.

The `Cleaner.create(ThreadFactory)` overload allows customizing how the thread is created. The `ThreadFactory` must supply a new thread suitable for running cleanup. Do not use this overload just to change the thread name without a clear operational need.

## 11. Cleaner, try-with-resources, and Finalization

| Mechanism | When Cleanup Happens | Characteristics |
|---|---|---|
| `AutoCloseable.close()` | When the caller closes | Explicit, can report errors |
| `try-with-resources` | When leaving the block | Automatically closes and handles exceptions |
| `Cleaner` | When the object is phantom reachable or cleanable is called | Fallback, non-deterministic GC timing |
| `finalize()` | Legacy finalization mechanism | Deprecated for removal, do not use for new designs |

`Object.finalize()` has been deprecated for removal since Java 9. Finalization has performance, security, predictability, and reliability issues. Use `AutoCloseable`/try-with-resources for explicit cleanup and Cleaner when a fallback is needed after an object is no longer reachable.

Cleaner is the current API, but its role remains post-mortem cleanup. Do not port code from finalizers to Cleaner and then continue relying on GC to close resources in the main processing flow.

## 12. Common Pitfalls

- **Relying solely on Cleaner to close files or sockets:** cleanup can be delayed indefinitely while GC has not processed the object.
- **Cleaning action captures owner:** the object cannot become phantom reachable, and automatic action does not run.
- **Using a non-static inner class as State:** inner class holds an implicit reference to the outer object.
- **Not calling `cleanable.clean()` on explicit close:** registration persists until Cleaner processes the object, even though the resource is already closed.
- **Not making cleanup idempotent:** multiple cleanup paths can race; the resource may be closed twice or state may become inconsistent.
- **Letting exceptions escape the action:** Cleaner ignores exceptions; callers do not receive cleanup errors.
- **Blocking inside the action:** can delay other actions on the same Cleaner.
- **Creating a Cleaner per object:** increases thread count and unnecessary overhead.
- **Forgetting `reachabilityFence`:** Cleaner may clean up the resource while a method is still using the object's state.
- **Calling `System.gc()` to wait for cleanup:** no guarantee on GC timing or action completion.
- **Using `finalize()`:** finalization is deprecated for removal; do not introduce it in new code.
- **Assuming cleanup always runs when the JVM exits:** Cleaner does not guarantee actions complete during `System.exit`.

## 13. Checklist When Reviewing a Resource-Managing Class

1. Is the resource closed explicitly via `AutoCloseable` or `Closeable`?
2. Can callers use `try-with-resources`?
3. Is Cleaner strictly a fallback when the object becomes phantom reachable?
4. Is `State` a static nested class that does not retain the referent?
5. Is the cleaning action short, non-blocking, and thread-safe?
6. Does `close()` report errors to the caller while the Cleaner action handles exceptions itself?
7. Does `State` guarantee idempotence across explicit close and fallback cleanup?
8. Do methods using native resources need `Reference.reachabilityFence(this)`?
9. Is the shared Cleaner kept alive throughout the library's lifetime?
10. Are dependencies on `System.gc()`, `System.exit`, or finalization avoided?

## 14. References

- [Cleaner — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/lang/ref/Cleaner.html)
- [Cleaner — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ref/Cleaner.html)
- [Cleaner.Cleanable — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ref/Cleaner.Cleanable.html)
- [AutoCloseable — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/AutoCloseable.html)
- [Reference.reachabilityFence — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ref/Reference.html)
- [Object.finalize — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html)

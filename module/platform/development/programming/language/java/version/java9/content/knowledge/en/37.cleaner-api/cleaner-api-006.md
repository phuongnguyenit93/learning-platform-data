# Cleaner's Execution Timing Limits and Behavior at JVM Exit

**Cleaner** in the `java.lang.ref` package is a fallback cleanup mechanism based on phantom reachability. Available since Java 9, this API allows registering a `Runnable` to release resources when the tracked object is no longer reachable. However, Cleaner does not provide a fixed execution deadline and does not guarantee that actions complete when the JVM exits.

It is important to distinguish two things: Cleaner can invoke an action at most once, but that does not mean the action is guaranteed to be called at a specific time or always finish running before the process exits. For resources that must be released on time, the application must proactively close the resource via `close()` or `try-with-resources`; Cleaner is only the last line of defense when code forgets to close.

## 1. When Does Cleaner Run?

Cleaner manages registered objects along with their cleaning actions. Internally, Cleaner uses `PhantomReference` and `ReferenceQueue` to receive notifications from the garbage collector when a tracked object becomes phantom reachable.

General processing flow:

1. The application creates a Cleaner.
2. The application calls `register(object, action)` and receives a `Cleaner.Cleanable`.
3. The object is used normally while still strongly reachable.
4. When no strong, soft, or weak references hold the object, the garbage collector can determine that the object is phantom reachable.
5. Cleaner receives notification via the reference queue and executes the action on Cleaner's thread.
6. After the action runs, the `Cleanable` is handled and the action is not called a second time.

Cleaner begins automatic processing only after the object reaches phantom reachability. The fact that a variable is no longer used in source code is not enough to infer that the action will run on the very next line. When an object becomes phantom reachable is decided by the JVM and the garbage collector.

## 2. No Guarantee on Execution Timing

Cleaner sets no deadline for cleaning actions. Java does not specify that an action must run within a certain number of milliseconds or seconds after an object is no longer used.

Actual timing depends on many factors:

- The garbage collector has not run yet or has not determined the object is phantom reachable.
- The object still has a strong reference elsewhere.
- A soft or weak reference still affects reachability progression.
- Cleaner's thread has not yet processed the pending reference.
- A previous cleaning action is taking a long time or is blocked.
- The JVM is busy with GC, scheduling, or other work.

Therefore, do not use Cleaner to perform an operation that must complete before a deadline. For example, do not wait for Cleaner to close a socket before sending the final response to a client, or wait for Cleaner to flush data before reporting that a transaction is complete.

An accurate way to view this is: Cleaner provides an opportunity to clean up once an object is phantom reachable, not a predictable cleanup time.

## 3. At-Most-Once Does Not Mean Guaranteed Execution

The Javadoc specifies that a cleaning action is invoked at most once when the object becomes phantom reachable, unless it has already been invoked explicitly beforehand.

Two properties must be distinguished:

| Property | Meaning |
|---|---|
| At-most-once | A cleaning action is not invoked repeatedly multiple times by the same Cleanable |
| Guaranteed execution | The action is definitely called and completes in all situations |

Cleaner guarantees the at-most-once property per the API contract. It does not guarantee execution in all situations, especially when the JVM is terminating.

`Cleanable.clean()` unregisters and invokes the cleaning action. Calling `clean()` multiple times still causes the action to be invoked at most once. This is the way to proactively trigger cleanup when the application closes a resource.

~~~java
Cleaner cleaner = Cleaner.create();

Cleaner.Cleanable cleanable = cleaner.register(
        resourceOwner,
        () -> releaseResource()
);

// Proactively request cleanup
cleanable.clean();

// Calling again does not run the action a second time
cleanable.clean();
~~~

The snippet above only illustrates the API. In real code, the action must not capture or hold a reference to `resourceOwner`; if it holds that reference, the object will not become phantom reachable for Cleaner to process automatically.

## 4. The Cleaner Thread Is a Daemon Thread

`Cleaner.create()` creates a daemon thread to process phantom reachable objects and invoke cleaning actions. If `Cleaner.create(threadFactory)` is used, the thread supplied by the factory is also configured as a daemon thread.

A daemon thread does not keep the JVM alive merely because the thread is still active. When all non-daemon threads finish, the JVM may begin the shutdown sequence even if the Cleaner thread is still waiting or executing an action.

This explains why Cleaner is not a mechanism that guarantees resource release before the application exits:

- The Cleaner thread may still have pending work when the JVM starts shutting down.
- The JVM does not wait for all cleaning actions to finish just because the Cleaner thread exists.
- When the JVM terminates, all threads are prevented from executing further Java code, including daemon threads.
- If an action is partway through running, it may not finish.

The Cleaner thread runs until the Cleaner itself becomes phantom reachable and registered cleaning actions finish. Therefore, if the application still needs to register or process cleanups, keep the Cleaner in a location with a sufficiently long lifetime, such as a shared static field in a library.

## 5. What Happens When System.exit() Is Called?

`System.exit(status)` calls `Runtime.exit(status)` and begins the JVM's shutdown sequence. According to the Cleaner Javadoc, the behavior of Cleaner during `System.exit()` is implementation-specific. There is no guarantee whether cleaning actions will be invoked or not.

This means:

- A pending action may never be started.
- An already-started action may not finish in time.
- Behavior may differ across JVMs or implementation versions.
- You must not rely on Cleaner to flush data, commit transactions, or close resources before `System.exit()` returns control to the OS.

Shutdown hooks registered with `Runtime.addShutdownHook()` are a different mechanism. During the shutdown sequence, hooks are started in an unspecified order and run concurrently with live threads, including daemon threads. Cleaner is not turned into a shutdown hook merely because it has pending actions.

If you need to close a known set of resources before the application exits, call `close()` directly in the shutdown orchestration flow. Shutdown hooks can be used as a fallback layer for application-level resource closing during normal shutdown, though hooks also are not guaranteed to run when the JVM is forcibly terminated.

## 6. Runtime.halt() and Forcibly Terminated Processes

`Runtime.getRuntime().halt(status)` terminates the JVM immediately without initiating the shutdown sequence. It does not wait for shutdown hooks, the Cleaner thread, or running actions.

In addition, the JVM can be terminated by the operating system—for example, a `SIGKILL` signal on Unix or `TerminateProcess` on Windows. In such a process abort scenario, there is no guarantee that shutdown hooks will run.

The scenarios can be distinguished as follows:

| Scenario | Shutdown hook | Cleaner action |
|---|---|---|
| Non-daemon threads finish normally | JVM begins the shutdown sequence | No guarantee actions complete before the JVM stops |
| Calling System.exit() | Hooks are launched in an unspecified order | Implementation-specific behavior; no guarantee actions are invoked |
| Calling Runtime.halt() | Does not initiate the shutdown sequence | Does not wait for actions to run |
| OS forces process termination or JVM abort | No guarantee hooks run | No guarantee cleanup actions run or complete |

Cleaner cannot be turned into a mechanism for saving final data or guaranteeing resource closing under every kind of process termination.

## 7. System.gc() and Thread.sleep() Create No Guarantees

`System.gc()` only suggests that the JVM expend effort toward garbage collection. The Javadoc describes this as a best-effort request, not a command forcing the garbage collector to run immediately or forcing a specific object to become phantom reachable.

Therefore, the following code pattern is not a valid way to test when Cleaner runs:

~~~java
resource = null;
System.gc();
Thread.sleep(1000);
System.out.println("resource must be cleaned");
~~~

This code can run without the action having been invoked yet. Sleep duration creates no guarantee relationship with the garbage collector or the Cleaner thread.

Do not write unit tests requiring Cleaner to run after a fixed sleep interval. Test explicit cleanup via `Cleanable.clean()` or `close()`, and treat automatic cleanup as a fallback with non-deterministic timing.

## 8. The Cleaning Action Must Not Hold a Reference to the Object to Clean

This is an essential condition for automatic cleanup to be able to occur.

The action must not directly or indirectly reference the registered object. If the action retains a reference to the owner, the owner remains reachable and Cleaner cannot automatically trigger the action.

A non-static inner class or anonymous class can hold an implicit reference to the enclosing object. A lambda can also capture `this` if the code accesses fields or methods of the owner.

Do not write:

~~~java
class ResourceOwner {
    private final Cleaner.Cleanable cleanable;

    ResourceOwner() {
        cleanable = CLEANER.register(this, () -> closeInternal());
    }

    private void closeInternal() {
        // Release resource
    }
}
~~~

The lambda calls the instance's `closeInternal()`, so it can capture `ResourceOwner`. The reference held by the cleaning action prevents the owner from becoming phantom reachable.

Separate the resource state into a static nested class holding only the data needed to release the resource:

~~~java
static final class State implements Runnable {
    private final FileChannel channel;

    State(FileChannel channel) {
        this.channel = channel;
    }

    @Override
    public void run() {
        try {
            channel.close();
        } catch (IOException ignored) {
            // Best-effort fallback cleanup
        }
    }
}
~~~

Then register `State` as the action:

~~~java
private static final Cleaner CLEANER = Cleaner.create();

private final State state;
private final Cleaner.Cleanable cleanable;

ResourceOwner(FileChannel channel) {
    state = new State(channel);
    cleanable = CLEANER.register(this, state);
}
~~~

`State` is a static nested class and contains no reference to `ResourceOwner`. This is the standard structure used to avoid unintentionally keeping the owner alive.

## 9. Actions Should Be Short, Non-Blocking, and Contention-Tolerant

Cleaning actions run on Cleaner's thread. Actions may execute concurrently with other actions of the same Cleaner or with application activity.

If an action blocks for a long time, it can delay processing of other actions registered with the same Cleaner. The Javadoc recommends that actions should generally execute very quickly and not block.

Design actions according to these principles:

- Can be called at most once and remain safe if `close()` has already run earlier.
- Use atomic state or appropriate synchronization to avoid releasing the same resource twice.
- Do not wait indefinitely on threads, locks, or network operations.
- Do not perform long-running work such as network retries, large file uploads, or waiting on external responses.
- Handle errors inside the action because exceptions thrown by the action are ignored by Cleaner.
- Do not depend on a UI thread, executor, or other service that may have already stopped.

Cleaner does not propagate exceptions from an action back to where the object was created. If you need to report errors to the caller when close fails, perform the explicit close operation in `close()` and let that method return or throw the appropriate error.

## 10. Using AutoCloseable as the Primary Path, Cleaner as Fallback

The right design pattern is a class that both implements `AutoCloseable` and registers a Cleaner:

1. The class owns the resource state.
2. Static nested `State` holds just enough data to release the resource, without holding the owner.
3. Cleaner registers the owner with `State`.
4. `close()` releases the resource explicitly.
5. `close()` calls `Cleanable.clean()` to unregister and ensure the action is not invoked repeatedly.
6. If the user forgets `close()`, Cleaner can call `State.run()` after the owner becomes phantom reachable.

The example below manages a `FileChannel`. `AtomicBoolean` ensures the explicit close path and the Cleaner path do not close the channel twice. `Reference.reachabilityFence(this)` keeps the wrapper reachable until the write operation completes, preventing Cleaner from closing the resource while the method is still using it.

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
import java.util.concurrent.atomic.AtomicBoolean;

public class CleanerLifetimeDemo {
    private static final Cleaner CLEANER = Cleaner.create();

    private static final class State implements Runnable {
        private final FileChannel channel;
        private final AtomicBoolean closed = new AtomicBoolean();

        State(FileChannel channel) {
            this.channel = channel;
        }

        void closeExplicitly() throws IOException {
            if (!closed.compareAndSet(false, true)) {
                return;
            }
            try {
                channel.close();
            } catch (IOException exception) {
                closed.set(false);
                throw exception;
            }
        }

        boolean isClosed() {
            return closed.get();
        }

        @Override
        public void run() {
            try {
                closeExplicitly();
            } catch (IOException ignored) {
                // Cleaner actions are best-effort fallback cleanup.
            }
        }
    }

    private static final class ManagedFile implements AutoCloseable {
        private final State state;
        private final Cleaner.Cleanable cleanable;

        ManagedFile(Path path) throws IOException {
            FileChannel channel = FileChannel.open(
                    path,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING);
            state = new State(channel);
            cleanable = CLEANER.register(this, state);
        }

        void write(String value) throws IOException {
            try {
                ByteBuffer buffer = StandardCharsets.UTF_8.encode(value);
                while (buffer.hasRemaining()) {
                    state.channel.write(buffer);
                }
            } finally {
                Reference.reachabilityFence(this);
            }
        }

        boolean isClosed() {
            return state.isClosed();
        }

        @Override
        public void close() throws IOException {
            try {
                state.closeExplicitly();
            } finally {
                try {
                    cleanable.clean();
                } finally {
                    Reference.reachabilityFence(this);
                }
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Path path = Files.createTempFile("cleaner-lifetime-", ".txt");
        try {
            ManagedFile resource = new ManagedFile(path);
            try (resource) {
                resource.write("hello");
                System.out.println("write completed");
            }
            System.out.println("explicit close completed");
            System.out.println("resource closed: " + resource.isClosed());
            System.out.println("file size: " + Files.size(path));
        } finally {
            Files.deleteIfExists(path);
        }
    }
}
~~~

Compile and run with JDK 9 or later:

~~~bash
javac --release 9 CleanerLifetimeDemo.java
java CleanerLifetimeDemo
~~~

Stdout output:

~~~text
write completed
explicit close completed
resource closed: true
file size: 5
~~~

The example uses try-with-resources to test the explicit close path. It does not attempt to force the garbage collector to run and does not assert that the automatic Cleaner fallback was triggered; testing fallback against fixed timing would be unreliable.

## 11. Reference.reachabilityFence() and the Risk of Premature Cleanup

In some classes managing native resources, a method may read `State` or a native handle from a field and continue using the handle. The JIT may determine that the wrapper is no longer used after the field has been read, even though the method is still working with that handle.

If the wrapper becomes phantom reachable too early, Cleaner may run the action and release the native resource before the method finishes.

`Reference.reachabilityFence(object)` ensures that `object` remains strongly reachable until after the fence call. Therefore, it can be placed in a `finally` block at the end of the method to protect:

~~~java
void performNativeOperation() {
    try {
        // Use native resource stored in this object
    } finally {
        Reference.reachabilityFence(this);
    }
}
~~~

This API has been available since Java 9. It only controls object reachability; it does not lock resources, synchronize threads, or replace `close()`.

There is no need to place `reachabilityFence()` arbitrarily in every method. Use it only when correctness depends on the object not being processed by Cleaner before operations on the resource complete.

## 12. Common Pitfalls

| Pitfall | Consequence | How to Handle |
|---|---|---|
| Expecting Cleaner to run right after setting owner = null | GC may not have run or detected phantom reachability yet | Use `close()` when timely release is required |
| Calling System.gc() and waiting a fixed duration | `System.gc()` is best-effort only; sleep does not guarantee Cleaner ran | Do not use wait durations to control cleanup |
| Using Cleaner to ensure cleanup on System.exit() | Cleaner behavior during `System.exit` is implementation-specific | Close resources before calling exit |
| Thinking the daemon Cleaner thread keeps the JVM alive | Daemon threads do not prevent JVM termination when non-daemon threads finish | Proactively close before shutdown |
| Calling Runtime.halt() and expecting cleanup to run | `halt()` skips the shutdown sequence and stops threads immediately | Do not rely on Cleaner or shutdown hooks in this case |
| Cleaning action captures owner | Owner never becomes phantom reachable | Use a static nested `State` that does not hold the owner |
| Cleaning action blocks for a long time | Other actions sharing the same Cleaner can be delayed | Keep actions short and non-blocking |
| Cleaning action throws an exception to report an error | Cleaner ignores exceptions from actions | Report errors inside the action using an appropriate logger; explicit `close()` must return errors |
| Not guarding concurrent close and Cleaner execution | Resource may be closed twice | Use atomic/idempotent state |
| Creating a new Cleaner per resource | Creates many unnecessary daemon threads | Typically use a shared Cleaner for a library or group of resources |
| Omitting reachabilityFence when needed | Cleaner may run while a method is still using the native resource | Place `Reference.reachabilityFence(this)` in `finally` when needed |

## 13. Key Takeaways

- Cleaner was added in Java 9 and uses phantom reachability to trigger cleaning actions.
- Cleaner does not guarantee when an action runs; GC and the Cleaner thread may delay cleanup.
- An action is invoked at most once, but there is no guarantee it is invoked or completes when the JVM terminates.
- `Cleaner.create()` uses a daemon thread, so Cleaner does not keep the JVM alive.
- The Javadoc specifies that Cleaner behavior during `System.exit()` is implementation-specific and does not guarantee actions are invoked.
- `Runtime.halt()` skips the shutdown sequence; the JVM can stop all threads immediately.
- `System.gc()` is best-effort, not a way to force Cleaner to run on time.
- `Cleanable.clean()` is the proactive way to request the action and invokes the action at most once.
- The action must not hold a reference to the owner; use a static nested `State`.
- Actions should be short, non-blocking, thread-safe, and handle errors internally.
- Use `AutoCloseable` and try-with-resources for deterministic resource release; Cleaner is only a fallback.
- Use `Reference.reachabilityFence()` when you need to keep the wrapper reachable while a method is still using the resource.
- Do not rely on finalization; finalization has been deprecated for removal in current JDKs.

## References

- [Cleaner — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/lang/ref/Cleaner.html)
- [Cleaner.Cleanable — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/lang/ref/Cleaner.Cleanable.html)
- [Reference.reachabilityFence() — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/lang/ref/Reference.html)
- [Runtime — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/lang/Runtime.html)
- [System.gc() and System.exit() — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/lang/System.html)
- [Cleaner — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ref/Cleaner.html)
- [Runtime shutdown and JVM termination — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.html)

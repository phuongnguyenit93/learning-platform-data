# Reference.reachabilityFence to Keep an Object Alive Long Enough

**Reference.reachabilityFence(Object)** is a Java 9 API used to ensure an object remains **strongly reachable** until after the method call point. It addresses a subtle situation: the JVM may determine that an object is no longer needed before a running method finishes, so Cleaner could begin cleanup while the method is still using the resource attached to the object.

A typical case is a Java wrapper managing an off-heap resource such as a native handle, off-heap memory region, or system resource. Code using the resource may still be running after the last time it reads a field of the wrapper. Calling **Reference.reachabilityFence(this)** at the end of the usage region helps prevent Cleaner from treating the wrapper as phantom reachable too early.

This API controls when an object can be reclaimed. It does not replace `close()`, `try-with-resources`, locks, or resource lifecycle synchronization mechanisms.

## 1. Reachability and Object Lifetime

An object is not necessarily still alive merely because a method invoked on it has not yet returned. The JVM is allowed to optimize based on actual uses: when no further operations require a reference to the object, the object can become unreachable even while the method's stack frame still exists.

Example of the shape of the problem:

~~~java
int read() {
    long address = state.nativeAddress();
    return nativeRead(address);
}
~~~

After obtaining `address`, the native call may still be using the resource without reading any fields of `this` anymore. If no other strong references to the wrapper remain, Cleaner can run cleanup and release the native resource before `nativeRead` finishes.

The key point is that **lexical scope does not equal object lifetime**. Local variables or receivers are only kept alive until the last use the JVM needs, not necessarily until the closing brace of the method.

### Relevant Reachability Levels

Java distinguishes object reachability levels:

- **Strongly reachable:** can be reached from an ongoing computation without traversing a `Reference`'s referent.
- **Softly reachable:** no longer strongly reachable, but still held by a soft reference; GC may reclaim depending on memory pressure.
- **Weakly reachable:** no longer strong/soft reachable and has a weak reference pointing to it; GC may clear the weak reference.
- **Phantom reachable:** no longer strong, soft, or weak reachable and eligible for phantom reference/Cleaner processing.

Cleaner relies on phantom reachability. `reachabilityFence(x)` guarantees `x` remains strongly reachable until after the fence call, so reference processing based on `x` no longer being reachable cannot occur before that point.

## 2. Syntax and Contract of reachabilityFence

Syntax:

~~~java
Reference.reachabilityFence(object);
~~~

The method has return type `void`, takes one `Object`, and was introduced in Java 9.

Main contract:

1. The passed object remains strongly reachable at least until after the `reachabilityFence` call completes.
2. The GC cannot reclaim the object or clear/enqueue references to it before that fence point.
3. Actions in the thread prior to the fence call happen-before the GC clears references to the object.
4. If the argument is `null`, the method has no effect.
5. The method does not trigger GC, does not process references, and does not invoke cleaning actions.

You can think of the fence as a final marker at which the program tells the JVM: "this object still needs to stay alive up to here."

~~~text
read state / get native handle
             |
             v
       call native code
             |
             v
Reference.reachabilityFence(this)
             |
             v
method finishes; object can now become unreachable
if no other strong references remain
~~~

The fence only guarantees reachability up to the call point. It does not keep the object alive indefinitely and does not prevent the object from being reclaimed after the method finishes.

## 3. Why Can the JVM Reclaim an Object Before a Method Finishes?

The JVM can optimize code by eagerly loading fields, storing needed values in local variables, or eliminating reference uses that are no longer required. Consequently, the point at which an object becomes unreachable can be earlier than what a reader infers from variable scope in source code.

A common scenario:

~~~java
final class NativeBuffer {
    private final long address;

    NativeBuffer(long address) {
        this.address = address;
    }

    int readByte(int index) {
        long handle = address;
        return nativeRead(handle, index);
    }

    private static native int nativeRead(long handle, int index);
}
~~~

After reading `address`, `nativeRead` receives only a `long` value. If `NativeBuffer` is the sole wrapper holding ownership of the resource and no other strong references exist, the object can become unreachable while the native call is still executing.

If the wrapper's Cleaner frees the native handle, cleanup could run prematurely. The fix is to keep the receiver alive across the entire resource-using operation:

~~~java
int readByte(int index) {
    try {
        long handle = address;
        return nativeRead(handle, index);
    } finally {
        Reference.reachabilityFence(this);
    }
}
~~~

`finally` ensures the fence is still called whether the native method returns normally or throws an exception. The fence is placed after the resource-using operation; placing it before the native call will not protect the interval during which the native call is running.

## 4. Combining reachabilityFence with Cleaner

Cleaner is the current fallback cleanup API for objects managing resources that need release when the wrapper is no longer used. Cleaner tracks registered objects with phantom references and runs a `Runnable` when an object becomes phantom reachable.

A design typically has three parts:

- **Owner object:** the public API used by the application.
- **Cleanup state:** independent state containing the native handle or information needed to release the resource.
- **Cleanable:** token returned by `Cleaner.register(owner, state)`, enabling explicit cleanup.

The cleanup state must not hold a back-reference to the owner. If the action or lambda retains the owner, the owner never becomes phantom reachable and automatic cleanup will not occur.

Structural example:

~~~java
private static final Cleaner CLEANER = Cleaner.create();

private static final class State implements Runnable {
    // Hold only the native handle and necessary cleanup data.
}

private final State state;
private final Cleaner.Cleanable cleanable;

Resource() {
    state = new State(...);
    cleanable = CLEANER.register(this, state);
}
~~~

`State` is a static nested class so it does not accidentally hold a reference to the outer instance. With lambdas, inspect captures carefully: merely having the lambda access a field of the owner can keep the owner alive forever.

### Cleaner Does Not Replace close()

Cleanup triggered when GC detects phantom reachability is asynchronous and has no fixed execution deadline. Do not rely on Cleaner to release files, sockets, locks, or native memory at a specific business time.

The primary usage pattern remains:

~~~java
try (Resource resource = new Resource()) {
    resource.perform();
}
~~~

`close()` should call `cleanable.clean()` for explicit release. Cleaner is only a fallback layer if the caller forgets to close. The cleaning action is invoked at most once; actions should be short, non-blocking, and handle errors internally because exceptions from actions are ignored by Cleaner.

## 5. Where Should the Fence Be Placed?

The rule is to place the fence **after the last use of the resource**, not right after the first field read.

~~~java
int perform() {
    try {
        return useNativeHandle(state.handle());
    } finally {
        Reference.reachabilityFence(this);
    }
}
~~~

`finally` runs on both normal return paths and exception paths. If a method has multiple return branches or callbacks, ensure every execution path that needs to retain the object passes through the fence.

If a callback is invoked synchronously and uses the resource, the fence must come after the callback finishes. If a callback is scheduled asynchronously and the method returns immediately, a fence in the current method does not keep the object alive until the callback runs; you must pass a strong reference into the task or use a separate ownership/lifecycle mechanism.

There is no need to call fence for every object or every method. Use it only when premature reclamation of the object could cause an observable effect, such as Cleaner closing the resource while code is still using it. For ordinary heap objects that do not manage external resources, `reachabilityFence` is usually unnecessary.

## 6. Runnable Java Example: Cleaner and reachabilityFence

The example below simulates a wrapper holding an off-heap resource. `State` is independent of the owner, Cleaner registers `state` as the cleanup action, `read()` places a fence after the usage operation, and `close()` enables explicit release.

~~~java
import java.lang.ref.Cleaner;
import java.lang.ref.Reference;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ReachabilityFenceExample implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    private static final class NativeState implements Runnable {
        private final int value;
        private final AtomicBoolean released = new AtomicBoolean();

        NativeState(int value) {
            this.value = value;
        }

        int read() {
            if (released.get()) {
                throw new IllegalStateException("resource is closed");
            }
            return value;
        }

        @Override
        public void run() {
            if (released.compareAndSet(false, true)) {
                System.out.println("resource released");
            }
        }
    }

    private final NativeState state;
    private final Cleaner.Cleanable cleanable;

    public ReachabilityFenceExample(int value) {
        this.state = new NativeState(value);
        this.cleanable = CLEANER.register(this, state);
    }

    public int read() {
        try {
            return state.read();
        } finally {
            Reference.reachabilityFence(this);
        }
    }

    @Override
    public void close() {
        cleanable.clean();
    }

    public static void main(String[] args) {
        try (ReachabilityFenceExample resource =
                new ReachabilityFenceExample(42)) {
            System.out.println("value=" + resource.read());
        }
    }
}
~~~

Compile and run:

~~~shell
javac --release 17 -Xlint:all ReachabilityFenceExample.java
java ReachabilityFenceExample
~~~

Exact stdout output:

~~~text
value=42
resource released
~~~

Explanation:

1. The constructor creates `NativeState`, then registers the owner along with the cleanup action with Cleaner.
2. `NativeState` is a static nested class and does not reference `ReachabilityFenceExample`.
3. `read()` uses `state` first, then calls `Reference.reachabilityFence(this)` in `finally`.
4. The fence ensures the owner cannot yet become phantom reachable while `state.read()` is running.
5. When `try-with-resources` finishes, `close()` calls `cleanable.clean()` and the cleanup action runs explicitly. Therefore the example's output is deterministic, independent of GC timing.

`NativeState` here simulates native resource state with an integer. In a real native library, state typically holds a handle/pointer and the action invokes the corresponding release function. If the API allows `close()` concurrently with `read()` from another thread, locks or a lifecycle protocol must be added to coordinate explicit close with in-progress resource operations. `reachabilityFence` only prevents cleanup due to the object becoming unreachable; it does not block another thread from calling `cleanable.clean()`.

The example uses `try-with-resources` so cleanup is invoked explicitly. It verifies syntax, usage order, and cleanup; it does not try to test when GC automatically runs Cleaner because that timing is not guaranteed.

## 7. Relationship to happens-before and Cleanup

`reachabilityFence` has its own memory consistency effect: all actions in a thread before the fence call happen-before the GC clears references to that object.

When combined with Cleaner, this ordering chain helps the cleanup action observe state updates that occurred before the fence. This is useful if cleanup state contains bookkeeping updated while the resource was used.

However, a fence is not a lock:

- It does not protect a group of fields from concurrent updates.
- It does not make read/modify/write operations atomic.
- It does not synchronize explicit `close()` with an in-flight operation.
- It does not replace `volatile`, `synchronized`, `Lock`, or `Atomic` classes when threads concurrently modify state.

If multiple threads use or close a resource concurrently, a separate concurrency protocol is required. The fence only addresses when an object can lose strong reachability for GC purposes.

## 8. When Is It Needed and When Is It Not?

| Scenario | Need reachabilityFence? |
|---|---|
| Wrapper holds a native handle; method uses handle after last field read | May be needed |
| Cleaner may release the resource when owner becomes phantom reachable | May be needed |
| Method using resource can terminate via exception | Place in `finally` if needed |
| Ordinary heap object with no observable cleanup/reference processing | Usually not |
| Object is still explicitly used after the resource operation | Usually no extra fence needed |
| Want to prevent another thread from calling `close()` during `read()` | No; need lock/lifecycle coordination |
| Want to trigger GC or Cleaner immediately | No; a fence does not do that |
| Want to keep the object alive after the method finishes | No; need to hold an actual strong reference |

## 9. Common Pitfalls

- **Thinking an object always stays alive until the method finishes:** the JVM may consider the object no longer needed after its last use, even though the method has not returned.
- **Placing the fence before the native call:** the object may become unreachable during the exact interval the native call is using the resource.
- **Placing the fence after one branch while missing another:** exception paths or other return paths might not pass through the fence.
- **Using a fence to keep an object alive forever:** a fence only keeps it alive until after its invocation.
- **Thinking a fence invokes GC or Cleaner:** it only establishes reachability ordering; it does not initiate cleanup.
- **Cleaning action retains owner:** Cleaner cannot observe the owner as phantom reachable if the action holds a strong reference to the owner.
- **Using a non-static inner class as cleanup state:** the inner class holds an implicit reference to the outer instance.
- **Using Cleaner as a timely resource-closing mechanism:** automatic cleanup has no deadline; prefer `AutoCloseable` and `try-with-resources`.
- **Assuming a fence blocks explicit close from another thread:** a fence does not replace locks or a resource-closing protocol.
- **Assuming Cleaner actions always run before the process exits:** there is no guarantee cleanup actions complete when `System.exit` occurs.
- **Letting a cleanup action block for a long time:** one blocking action can delay other actions of the same Cleaner.
- **Treating examples calling `System.gc()` as reliable tests:** GC is not guaranteed to run immediately; proper testing should use explicit close for deterministic results.

## 10. Official References

- [Reference.reachabilityFence — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ref/Reference.html): strongly reachable contract, clear/enqueue timing, memory consistency effects, and example placing the fence in `finally`.
- [Cleaner — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ref/Cleaner.html): registering cleanup actions, phantom reachability, `Cleanable.clean`, and the requirement not to retain owner references.
- [AutoCloseable — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/AutoCloseable.html): resource-closing contract and integration with `try-with-resources`.

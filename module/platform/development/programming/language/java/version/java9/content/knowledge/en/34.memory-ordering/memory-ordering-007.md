# The Role of acquireFence, releaseFence, and fullFence

Java 9 added memory fence methods to `VarHandle` in the `java.lang.invoke` package. The three methods `acquireFence()`, `releaseFence()`, and `fullFence()` establish boundaries on the observable ordering of memory read and write operations. They are useful in low-level concurrent algorithms where ordering across memory accesses needs control without necessarily using a volatile operation for every individual variable.

A fence does not read, write, or update a specific variable. It places constraints on the order in which memory operations before and after the boundary can be observed. Therefore, you must understand the direction of each fence and combine it with an inter-thread communication mechanism.

## 1. What Problem Do Memory Fences Solve?

In source code, statements appear in a particular order. However, the compiler and CPU may reorder certain reads and writes as long as doing so does not change the behavior observable by a single-threaded program. Across multiple CPU cores, caches and processors also affect when changes are observed by other threads.

The Java Memory Model (JMM) defines which outcomes a multithreaded program is permitted to observe. Mechanisms such as `synchronized`, `volatile`, `VarHandle` access modes, and memory fences impose constraints so that a program does not depend on an accidental execution order.

A memory fence establishes a boundary between groups of memory accesses:

- Operations before the fence must obey the ordering constraints specified by the fence.
- Operations after the fence must not be observed as having crossed the boundary in a prohibited direction.
- A fence does not replace data reads/writes and does not by itself perform an atomic update.

All three methods in question are static methods, take no parameters, and return `void`:

~~~java
VarHandle.acquireFence();
VarHandle.releaseFence();
VarHandle.fullFence();
~~~

They have existed since Java 9 and remain current API.

## 2. acquireFence(): Boundary in the Acquire Direction

`VarHandle.acquireFence()` ensures that loads before the fence are not reordered with loads and stores after the fence.

In terms of usage direction: after a thread has observed a signal or shared state, an acquire fence establishes a boundary so that subsequent memory operations cannot move ahead of the loads that occurred before the fence.

Example of placing the fence after reading a signal:

~~~java
int signal = (int) READY.getOpaque();

if (signal == 1) {
    VarHandle.acquireFence();
    int value = payload;
}
~~~

Here `getOpaque()` reads the signaling variable. If the thread observes the value `1`, the acquire fence establishes a boundary before reading `payload`.

An acquire fence does not find or read the signal on its own. The program must perform a preceding read to determine when to apply the boundary. Nor does a fence turn a read into an atomic operation.

If you only need to read a single variable with acquire semantics, `VarHandle.getAcquire()` is usually clearer and easier to use:

~~~java
int signal = (int) READY.getAcquire();
~~~

`getAcquire()` binds ordering to the read of `READY` itself, whereas `acquireFence()` allows placing a boundary after a group of reads already performed.

## 3. releaseFence(): Boundary in the Release Direction

`VarHandle.releaseFence()` ensures that loads and stores before the fence are not reordered with stores after the fence.

In common usage, a thread prepares data for publication first, places a release fence, and only then writes a signal to let another thread know the data is ready:

~~~java
payload = 42;
VarHandle.releaseFence();
READY.setOpaque(1);
~~~

The release fence establishes a boundary between the data-preparation operations and the subsequent signaling write. Consequently, loads/stores before the fence cannot move past the publication write in a prohibited direction.

A release fence does not write the signal itself. The statement `READY.setOpaque(1)` in the example is the signaling write; the fence establishes ordering between that write and preceding memory accesses.

If you only need to publish a value through one variable, `VarHandle.setRelease()` is usually simpler:

~~~java
READY.setRelease(1);
~~~

`setRelease()` combines the write and release semantics in a single access mode. A release fence is more useful when placing a shared boundary covering multiple operations prior to a subsequent write, rather than attaching ordering to each individual variable.

## 4. fullFence(): Full Boundary for Loads and Stores

`VarHandle.fullFence()` places a stronger constraint on both sides of the boundary: loads and stores before the fence are not reordered with loads and stores after the fence.

~~~java
updateState();
VarHandle.fullFence();
validateOrPublishState();
~~~

A full fence can be used when an algorithm needs a boundary covering load-load, load-store, store-load, and store-store across operations on both sides. It commonly appears in low-level concurrent structures, lock-free algorithms, or mechanisms requiring a stronger global ordering than acquire/release.

The Java API note describes the memory-ordering effect of `fullFence()` as compatible with C++ `atomic_thread_fence(memory_order_seq_cst)`, while noting that the two languages have many semantic differences. Thus, the two APIs should not be treated as completely identical.

A full fence does not lock threads, does not guarantee mutual exclusion, and does not turn a sequence of writes into an atomic update. It only places memory-ordering constraints according to the specification.

## 5. Comparing the Three Methods

| Method | Formal Constraint | Typical Usage Direction |
|---|---|---|
| `acquireFence()` | Loads before the fence are not reordered with loads and stores after the fence | After reading/observing a signal, before reading related data |
| `releaseFence()` | Loads and stores before the fence are not reordered with stores after the fence | After preparing data, before writing a publication signal |
| `fullFence()` | Loads and stores before the fence are not reordered with loads and stores after the fence | When an algorithm needs a full boundary for both reads and writes |

This can be visualized as:

~~~text
Data-publishing thread                 Data-receiving thread

payload = 42                           signal = READY.getOpaque()
releaseFence()                         if signal == 1:
READY.setOpaque(1)                         acquireFence()
                                           read payload
~~~

The release/acquire pair establishes ordering for operations involved in publishing and observing data. `fullFence()` applies a broader constraint, covering reads on both sides as well.

## 6. How Do Fences Differ from setRelease(), getAcquire(), and volatile?

`VarHandle` provides both fence methods and access modes. They are related in memory ordering but differ in how they are used:

| Approach | Ordering Attached To | When to Consider |
|---|---|---|
| `setRelease()` | A single write via `VarHandle` | Publishing a value or signal |
| `getAcquire()` | A single read via `VarHandle` | Reading a signal and ensuring ordering for subsequent operations |
| `releaseFence()` | Boundary between prior accesses and subsequent stores | Multiple operations before a single publication |
| `acquireFence()` | Boundary between prior loads and subsequent accesses | Multiple reads before a validation or processing step |
| `fullFence()` | All loads/stores on both sides | Algorithms requiring more comprehensive ordering |
| `volatile` | Volatile reads/writes of a variable | Ordinary shared state requiring release/acquire and volatile ordering |

In typical application code, prefer `volatile`, `synchronized`, `java.util.concurrent` classes, or the `setRelease()` / `getAcquire()` access modes when they satisfy the requirements. Fences are appropriate when controlling ordering across a group of memory accesses, such as reading multiple fields before validating a state or preparing multiple fields before a single publication.

`VarHandle` access modes determine the semantics of the access. When mixing plain, opaque, acquire, release, and volatile on the same variable, clearly understand the ordering of each access; do not assume a `volatile` declaration automatically upgrades every `VarHandle` access to volatile semantics.

## 7. Combining a Fence with an Inter-Thread Communication Signal

A fence is not an inter-thread signal. It does not by itself carry a value from a writing thread to a reading thread. For one thread to know that data is ready, the program still needs a variable or communication operation that the other thread can observe.

One explicit way to use fences is combining release/acquire fences with Opaque accesses on the same signaling variable:

**Writing thread:**

~~~java
payload = 42;
VarHandle.releaseFence();
READY.setOpaque(1);
~~~

**Reading thread:**

~~~java
if ((int) READY.getOpaque() == 1) {
    VarHandle.acquireFence();
    int value = payload;
}
~~~

In this example:

- `payload` holds the data to be published.
- `READY` is a `VarHandle` pointing to the signaling variable.
- `setOpaque()` and `getOpaque()` provide coherent access on the `READY` variable itself.
- `releaseFence()` establishes ordering between the data-preparation operations and the signaling write.
- `acquireFence()` establishes ordering between the signaling read and subsequent reads/writes.

Opaque access alone does not establish ordering for other variables. The fences supply ordering between accesses on both sides. If you omit the fences or replace Opaque operations with plain access without an appropriate synchronization mechanism, you cannot assume the data is safely published.

In simple cases, the following form is usually easier to understand and less error-prone:

~~~java
// Writing thread
payload = 42;
READY.setRelease(1);

// Reading thread
if ((int) READY.getAcquire() == 1) {
    int value = payload;
}
~~~

The `setRelease()`/`getAcquire()` pair binds ordering directly to the signaling variable. Choose explicit fences when the algorithm genuinely needs a boundary spanning multiple operations.

## 8. Complete Example: Publishing Data with releaseFence and acquireFence

Save the program as **MemoryFenceDemo.java**. The example uses a signaling variable accessed in Opaque mode and places the two fences on the proper sides of the publish/observe operations.

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class MemoryFenceDemo {
    private static int payload;
    private static int ready;
    private static final VarHandle READY;

    static {
        try {
            READY = MethodHandles.lookup().findStaticVarHandle(
                    MemoryFenceDemo.class, "ready", int.class);
        } catch (ReflectiveOperationException exception) {
            throw new ExceptionInInitializerError(exception);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        int[] observed = {-1};

        Thread reader = new Thread(() -> {
            while ((int) READY.getOpaque() == 0) {
                Thread.onSpinWait();
            }
            VarHandle.acquireFence();
            observed[0] = payload;
        });

        Thread writer = new Thread(() -> {
            payload = 42;
            VarHandle.releaseFence();
            READY.setOpaque(1);
        });

        reader.start();
        writer.start();
        writer.join(5000);
        reader.join(5000);

        if (writer.isAlive() || reader.isAlive()) {
            throw new IllegalStateException("message publication timed out");
        }
        if (observed[0] != 42) {
            throw new AssertionError("unexpected payload: " + observed[0]);
        }

        VarHandle.fullFence();
        System.out.println("payload observed after acquire fence: " + observed[0]);
        System.out.println("release/acquire publication: successful");
        System.out.println("full fence invoked: true");
    }
}
~~~

Compile and run on Java 9 or later:

~~~bash
javac --release 9 MemoryFenceDemo.java
java MemoryFenceDemo
~~~

Stdout output:

~~~text
payload observed after acquire fence: 42
release/acquire publication: successful
full fence invoked: true
~~~

The program checks a single data publication between two threads. `Thread.onSpinWait()` is only a hint to the CPU inside the wait loop; it creates no synchronization. In real applications, if a low-level polling algorithm is unnecessary, consider `CountDownLatch`, `Semaphore`, `BlockingQueue`, a lock, or higher-level synchronization mechanisms.

The `fullFence()` call at the end of the program merely demonstrates that the API can be called; it does not participate in the already completed data publication/read pair.

## 9. Common Pitfalls and How to Avoid Them

| Pitfall | Consequence | Resolution |
|---|---|---|
| Placing `releaseFence()` after the signaling write | The boundary no longer stands between the data and the publication | Place the release fence before the publication write |
| Placing `acquireFence()` before reading the signal | Fails to create a boundary after observing the signal | Read the signal first; place the acquire fence after the needed condition holds |
| Thinking a fence reads or writes data itself | No variable is updated or returned | Pair with an access mode or communication operation |
| Thinking a fence makes an operation atomic | Does not eliminate race conditions or ensure mutual exclusion | Use CAS, atomic updates, locks, or an appropriate mechanism |
| Using a plain flag to signal between threads | Plain access does not guarantee necessary inter-thread ordering | Use Opaque/Release/Acquire access modes or `volatile` as appropriate |
| Using `fullFence()` everywhere | Imposes stronger ordering than needed, reducing optimization opportunities | Choose acquire/release or specific access modes when sufficient |
| Mixing multiple access modes on the same variable without rules | Can produce behavior hard to analyze under the JMM | Clearly define the mode for each read/write and keep the protocol consistent |
| Assuming a fence always emits the same CPU instruction | Implementation effects depend on the JVM and architecture | Rely on the Java specification, not assumptions about a specific CPU |

## 10. Key Takeaways

- `acquireFence()` prevents loads before the fence from being reordered with loads and stores after the fence.
- `releaseFence()` prevents loads and stores before the fence from being reordered with stores after the fence.
- `fullFence()` prevents loads and stores on either side from being reordered with each other.
- All three are static methods on `VarHandle`, available since Java 9, returning `void`.
- A fence enforces ordering; it does not read, write, atomically update, or lock a variable.
- Combine a fence with an appropriate communication operation when publishing data between threads.
- `setRelease()` and `getAcquire()` are usually easier to understand when ordering is tied to a single signaling variable.
- Use `fullFence()` when the algorithm genuinely needs full ordering; do not substitute it for a lock or atomic operation.
- The memory fence methods remain current API; there is no need to use internal APIs like `Unsafe` for this purpose.

## References

- [VarHandle — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/lang/invoke/VarHandle.html)
- [VarHandle — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html)
- [Using JDK 9 Memory Order Modes — Doug Lea](https://gee.cs.oswego.edu/dl/html/j9mm.html)
- [Java Language Specification, Chapter 17: Threads and Locks](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-17.html)
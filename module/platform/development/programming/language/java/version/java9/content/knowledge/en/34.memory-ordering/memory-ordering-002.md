# Comparing plain, opaque, acquire, release, and volatile in Java

## 1. What Is Memory Ordering in Java?

Memory ordering describes the guarantees Java provides regarding the observable order of variable reads and writes across multiple threads. The compiler and CPU can optimize or reorder certain operations as long as the outcome remains valid under the Java Memory Model (JMM).

Within a single thread, a program follows execution order according to language rules. However, when multiple threads access the same data, source code order does not automatically establish a data visibility relationship between threads.

For example, thread A writes data and then sets a readiness flag; thread B reads the flag and then reads the data. If both variables are accessed in plain mode, relying solely on statement order is not enough to guarantee that thread B sees the data written by A.

Since Java 9, `VarHandle` allows choosing a memory access mode for each individual access:

- **plain**: ordinary access, creating no inter-thread ordering.
- **opaque**: guarantees atomicity and coherence on a single variable, without ordering with respect to other variables.
- **acquire/release**: establishes one-way ordering between an acquire read and a matching release write.
- **volatile**: provides volatile semantics and a total order across volatile accesses.

These modes form different levels of guarantees. Choose the mode based on the synchronization protocol of the data; using a stronger mode does not automatically fix an incorrect algorithm.

## 2. Plain: Ordinary Access

Plain is the baseline memory mode of `VarHandle`:

~~~java
int value = (int) handle.get(target);
handle.set(target, 10);
~~~

`get()` and `set()` have the semantics of reading and writing non-volatile variables. They are suitable when data is accessed only by a single thread, or when synchronization is already guaranteed by another mechanism such as a lock, thread confinement, or immutable publication.

Plain access does not establish a happens-before relationship between threads. If one thread writes a plain variable and another thread reads it without proper synchronization, the reader may see stale values or unexpected behavior.

Regarding atomicity, the `VarHandle` contract guarantees bitwise atomic plain reads/writes for references and primitives up to 32 bits in size. Do not rely on plain access atomicity for `long` or `double` across all platforms; in particular, do not assume they are always read/written atomically on 32-bit platforms.

Plain does not mean "runs immediately" or "always reads the latest value". It provides only the minimal guarantees of ordinary access under the JMM.

## 3. Opaque: Coherence on the Same Variable

Opaque mode is provided via `getOpaque()` and `setOpaque()`:

~~~java
handle.setOpaque(target, 10);
int value = (int) handle.getOpaque(target);
~~~

Opaque accesses are atomic and coherently ordered with respect to accesses to the same variable. However, they impose no ordering with respect to other variables.

This means threads can observe opaque operations on the same variable in a consistent order, but an opaque flag is insufficient to publish prior writes to other payload variables.

Opaque is often useful when consistency is needed for an independent value, such as a simple status or a reference that does not require a publish/consume relationship with other fields.

Do not use opaque in place of acquire/release when a flag is used to signal that another set of data is ready. Opaque does not establish ordering between the flag and the payload.

## 4. Release: Publishing Operations Preceding a Write

Release mode is typically used on the producer side. `setRelease()` writes a value and ensures that loads and stores preceding that write are not reordered after it:

~~~java
PAYLOAD.set(data);
READY.setRelease(1);
~~~

In this example, the producer writes the payload first and then sets the `READY` flag with release. Operations before the release are kept before the release write under the memory ordering contract.

Release does not by itself force another thread to see the data. A corresponding acquire read is required on the consumer side to establish ordering between the two threads.

Release is suitable for publishing: prepare the data first, then signal that the data is ready.

## 5. Acquire: Receiving Data After Observing a Signal

Acquire mode is typically used on the consumer side. `getAcquire()` reads a value and ensures that loads and stores following that read are not reordered before it:

~~~java
while ((int) READY.getAcquire() == 0) {
    Thread.onSpinWait();
}

int data = (int) PAYLOAD.get();
~~~

When the acquire read observes the value written by a matching release on the same `READY` variable, operations before the release are ordered before operations after the acquire. Thus, the consumer can read the payload prepared by the producer.

The release/acquire pair forms a publish/consume protocol:

1. Producer writes the payload.
2. Producer writes the flag using `setRelease()`.
3. Consumer reads the flag using `getAcquire()`.
4. After observing the signal, consumer reads the payload.

Acquire and release are weaker than volatile in certain respects. They do not establish a global total order across all volatile-style accesses. They only establish the necessary ordering around the corresponding pair of accesses.

Do not invert the pair: use `setRelease` on the write side and `getAcquire` on the read side. `getOpaque` or plain `get` cannot substitute for acquire in this data publication protocol.

## 6. Volatile: Strong Ordering and Total Order

Volatile mode is used via `getVolatile()` and `setVolatile()`:

~~~java
handle.setVolatile(target, 1);
int value = (int) handle.getVolatile(target);
~~~

Volatile access has the semantics of reading/writing a `volatile` variable. A volatile write and volatile read establish a synchronization relationship under the JMM; volatile operations are also placed in a total order consistent with each thread's program order.

A publish/consume pattern:

~~~java
PAYLOAD.set(data);
READY.setVolatile(1);

// Another thread:
while ((int) READY.getVolatile() == 0) {
    Thread.onSpinWait();
}
int data = (int) PAYLOAD.get();
~~~

Volatile is suitable for status flags, simple publication, and data requiring clear visibility and ordering. It does not make a sequence of operations such as `count++` atomic. For read-modify-write updates, use `compareAndSet`, `getAndAdd`, or an appropriate lock.

Volatile access is often stronger than the acquire/release needed for certain publish/consume protocols. Choose volatile when straightforward volatile semantics or a total order are needed; consider acquire/release when you have an explicit protocol and want narrower ordering.

## 7. Comparing the Five Memory Modes

| Mode | Read | Write | Primary Guarantee |
|---|---|---|---|
| Plain | `get()` | `set()` | Non-volatile semantics; no inter-thread ordering |
| Opaque | `getOpaque()` | `setOpaque()` | Atomic and coherent on the same variable; no ordering for other variables |
| Acquire | `getAcquire()` | — | Operations after the read cannot move before it; pairs with a matching release |
| Release | — | `setRelease()` | Operations before the write cannot move after it; pairs with a matching acquire |
| Volatile | `getVolatile()` | `setVolatile()` | Volatile semantics; volatile operations have a total order |

You can visualize the increasing ordering strength as follows:

~~~text
Plain
  |
Opaque       (coherence on the same variable)
  |
Acquire / Release   (one-way ordering between matching pairs)
  |
Volatile     (volatile semantics and total order)
~~~

This diagram illustrates conceptual guarantee levels, not a performance scale. Actual cost depends on the CPU, JVM, memory architecture, variable type, and JIT optimizations.

Acquire is a read mode; release is a write mode. There is no `getRelease()` or `setAcquire()` in the basic access group; use the proper direction of the API.

## 8. Publish/Consume Example Using Release/Acquire

The complete example below uses two threads. The producer writes the payload with plain access and then signals the flag with release. The consumer waits on the flag with acquire and then reads the payload with plain access.

**File `VarHandleMemoryOrderDemo.java`:**

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class VarHandleMemoryOrderDemo {
    private static int plainValue;
    private static int opaqueValue;
    private static int volatileValue;
    private static int payload;
    private static int ready;

    private static final VarHandle PLAIN;
    private static final VarHandle OPAQUE;
    private static final VarHandle VOLATILE;
    private static final VarHandle PAYLOAD;
    private static final VarHandle READY;

    static {
        try {
            MethodHandles.Lookup lookup = MethodHandles.lookup();
            PLAIN = lookup.findStaticVarHandle(
                    VarHandleMemoryOrderDemo.class, "plainValue", int.class);
            OPAQUE = lookup.findStaticVarHandle(
                    VarHandleMemoryOrderDemo.class, "opaqueValue", int.class);
            VOLATILE = lookup.findStaticVarHandle(
                    VarHandleMemoryOrderDemo.class, "volatileValue", int.class);
            PAYLOAD = lookup.findStaticVarHandle(
                    VarHandleMemoryOrderDemo.class, "payload", int.class);
            READY = lookup.findStaticVarHandle(
                    VarHandleMemoryOrderDemo.class, "ready", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        PLAIN.set(10);
        System.out.println("plain value: " + (int) PLAIN.get());

        OPAQUE.setOpaque(20);
        System.out.println("opaque value: " + (int) OPAQUE.getOpaque());

        VOLATILE.setVolatile(30);
        System.out.println("volatile value: " + (int) VOLATILE.getVolatile());

        Thread writer = new Thread(() -> {
            PAYLOAD.set(42);
            READY.setRelease(1);
        });

        Thread reader = new Thread(() -> {
            while ((int) READY.getAcquire() == 0) {
                Thread.onSpinWait();
            }

            int observed = (int) PAYLOAD.get();
            System.out.println("release/acquire payload: " + observed);
        });

        reader.start();
        writer.start();
        writer.join();
        reader.join();
    }
}
~~~

Compile and run with Java 17 or later:

~~~bash
javac --release 17 -Xlint:all VarHandleMemoryOrderDemo.java
java VarHandleMemoryOrderDemo
~~~

Output:

~~~text
plain value: 10
opaque value: 20
volatile value: 30
release/acquire payload: 42
~~~

The first three lines demonstrate invoking the access modes within the same thread. The final line demonstrates publication between two threads: `reader` only reads `payload` after `getAcquire` observes the `READY` flag updated by `setRelease`.

The example does not attempt to prove that plain or opaque will definitely read stale values. Such race tests depend on timing and hardware; not observing an error in a single run does not prove the code has correct ordering.

## 9. Access Modes Override the volatile Modifier at Declaration

A crucial point: the `VarHandle` access mode determines the memory semantics of the access. It overrides the ordering specified at the variable's declaration.

For example, a field declared `volatile`:

~~~java
private volatile int state;
~~~

If a `VarHandle` accesses that field via `get()`, the read has plain semantics. If `getOpaque()` is used, the read has opaque semantics. Only `getVolatile()` requests volatile semantics for that read.

Similarly, `set()` on a volatile field is still a plain write according to the call's access mode.

Therefore, do not arbitrarily mix plain `get`/`set` with `getVolatile`/`setVolatile` on the same variable. If a synchronization protocol requires volatile, all relevant access paths must follow the same protocol. Declaring the field `volatile` does not automatically upgrade every `VarHandle` access mode to volatile.

## 10. Atomic Update Modes and Memory Ordering

`VarHandle` also provides atomic read-modify-write operations. Common methods include:

| Group | Methods |
|---|---|
| Compare-and-set volatile | `compareAndSet` |
| Compare-and-exchange | `compareAndExchange`, `compareAndExchangeAcquire`, `compareAndExchangeRelease` |
| Weak CAS | `weakCompareAndSetPlain`, `weakCompareAndSet`, `weakCompareAndSetAcquire`, `weakCompareAndSetRelease` |
| Get-and-set | `getAndSet`, `getAndSetAcquire`, `getAndSetRelease` |
| Get-and-add | `getAndAdd`, `getAndAddAcquire`, `getAndAddRelease` |
| Bitwise atomic update | `getAndBitwiseOr/And/Xor` and their `Acquire`/`Release` variants |

Example:

~~~java
boolean changed = HANDLE.compareAndSet(target, expected, update);
int oldValue = (int) HANDLE.getAndAdd(target, 1);
~~~

`compareAndSet` has volatile semantics for the atomic operation. The `Acquire`/`Release` variants let you choose appropriate ordering when an algorithm has been designed around weaker memory modes.

Atomicity and ordering are related but distinct properties. An operation can be atomic without providing strong ordering for other variables. Read the memory semantics of each method carefully rather than inferring them from the word "atomic".

Not every `VarHandle` supports every access mode. You can check with `isAccessModeSupported()`. If a mode is not supported, the call throws `UnsupportedOperationException`.

## 11. Memory Fences

`VarHandle` provides static fences for low-level control over memory ordering:

- `fullFence()`: prevents loads/stores before the fence from being observed as reordered after the fence, and vice versa.
- `acquireFence()`: ensures loads before the fence are not reordered after the fence, and loads/stores after the fence are not reordered before it under acquire rules.
- `releaseFence()`: ensures loads/stores before the fence are not reordered after the fence.
- `loadLoadFence()`: preserves order between loads.
- `storeStoreFence()`: preserves order between stores.

Example fence calls:

~~~java
VarHandle.releaseFence();
// Publish or perform operations according to the designed protocol.
VarHandle.acquireFence();
~~~

Fences do not by themselves constitute a complete synchronization protocol and do not replace inter-thread coordination. A corresponding signaling variable or mechanism is required for threads to establish an ordering relationship.

In most application code, prefer access modes with clear intent such as `setRelease`/`getAcquire` or `setVolatile`/`getVolatile`. Use standalone fences when you understand the exact ordering to protect and have a specific reason to separate the fence from the access.

## 12. Choosing a Memory Mode by Scenario

| Scenario | Typically Appropriate Mode |
|---|---|
| Data used only within a single thread | Plain |
| Atomic/coherent access to a single variable, without publishing other data | Opaque |
| Producer publishing data and then updating a flag | `setRelease` |
| Consumer reading a flag and then reading published data | `getAcquire` |
| Status flag needing straightforward volatile semantics | `setVolatile`/`getVolatile` |
| Conditional atomic variable update | `compareAndSet` or `compareAndExchange` |
| Atomic addition on a shared variable | `getAndAdd` or `AtomicInteger`/`AtomicLong` |
| Protecting an invariant spanning multiple variables | `synchronized` or `Lock` is usually easier to verify |

Do not choose a mode solely on the assumption that a weaker mode is always faster. Measure with an appropriate benchmark if performance is a goal, and verify protocol correctness first.

## 13. Common Pitfalls

- **Using plain for shared data without synchronization:** there is no happens-before between writer and reader; the reader may see stale values.
- **Using opaque to publish payload:** opaque only guarantees coherence on the same variable, not ordering between payload and flag.
- **Inverting acquire/release:** the writer needs `setRelease`; the reader needs `getAcquire` on the same signaling variable.
- **Assuming acquire/release creates a global total order:** this pair provides matching ordering, not a total order like volatile operations.
- **Assuming volatile makes `count++` atomic:** volatile only guarantees access semantics; the read followed by write can still race.
- **Arbitrarily mixing access modes on the same variable:** each call's mode can differ; a `volatile` modifier at declaration does not upgrade plain mode to volatile.
- **Using plain for `long`/`double` and assuming it is always atomic:** the plain contract does not guarantee bitwise atomicity on all platforms.
- **Reading payload before acquire:** reads preceding acquire do not receive the ordering that acquire establishes for operations following it.
- **Using fences without a signaling protocol:** a fence alone does not guarantee another thread has observed the required state.
- **Relying on a single stress test showing no errors:** races can be hard to reproduce; reason under the JMM and use appropriate concurrency testing tools.
- **Choosing a weak mode solely for performance:** weaker modes demand a precise protocol; incorrect ordering can cause hard-to-reproduce bugs.

## 14. Key Takeaways

Plain is ordinary access, establishing no inter-thread ordering. Opaque adds atomicity and coherence on the same variable but does not order other variables. Release keeps operations before the write ahead of it; acquire keeps operations after the read behind it and pairs with a matching release to publish data. Volatile provides volatile semantics along with a total order across volatile operations. `VarHandle` access modes override the ordering at variable declaration, so they must be used consistently with the protocol. For publication, use `setRelease`/`getAcquire` or `setVolatile`/`getVolatile`; for atomic updates, use CAS/`getAndAdd`; for complex invariants, consider locks for easier verification.

## 15. References

- [VarHandle – Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/VarHandle.html)
- [Java Language Specification – Threads and Locks, Chapter 17](https://docs.oracle.com/javase/specs/jls/se17/html/jls-17.html)
- [JEP 193: Variable Handles](https://openjdk.org/jeps/193)
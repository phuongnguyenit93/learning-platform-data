# Plain and Volatile Reads/Writes with VarHandle

`VarHandle` was added in Java 9 to provide a unified API for reading, writing, and updating object or class variables. The same variable can be accessed using multiple *memory access modes*. Two fundamental modes to distinguish are **plain** (`get()` / `set()`) and **volatile** (`getVolatile()` / `setVolatile()`).

Plain access has semantics similar to accessing a normal field not declared `volatile`. Volatile access has the memory semantics of a volatile operation in the Java Memory Model: it provides cross-thread visibility and ordering through the *happens-before* relationship. Choosing the right mode determines whether an operation only needs to read/write a value or must also coordinate state across multiple threads.

## Objectives

- Create a `VarHandle` for an instance or static field.
- Distinguish `get()` / `set()` from `getVolatile()` / `setVolatile()`.
- Understand visibility, ordering, and the happens-before relationship.
- Use a volatile flag to safely publish data between threads.
- Know why `volatile` does not make `counter++` atomic.
- Choose `compareAndSet()` or `getAndAdd()` when atomic updates are needed.
- Recognize acquire/release modes and errors from mixing memory modes.

## 1. VarHandle and memory access modes

`VarHandle` is a typed handle to a variable. The variable can be an object field, a static field, or an array element. After obtaining the handle, the program calls an access mode to operate on that variable.

Example of declaring a field and obtaining a handle for a static field:

~~~java
private static int value;
private static final VarHandle VALUE;

static {
    try {
        VALUE = MethodHandles.lookup().findStaticVarHandle(
            MyClass.class, "value", int.class);
    } catch (ReflectiveOperationException exception) {
        throw new ExceptionInInitializerError(exception);
    }
}
~~~

`findStaticVarHandle()` takes the declaring class, field name, and field type. For an instance field, use `findVarHandle()`; when accessing, a receiver object must also be passed.

`VarHandle` does not create a new variable. It is a way to access an existing variable, with the memory mode selected at each call site. Handles are typically stored in `static final` fields for reuse.

## 2. Plain read/write: get() and set()

`get()` and `set()` use plain memory mode:

~~~java
VALUE.set(10);
int current = (int) VALUE.get();
~~~

Plain mode has the same semantics as normal field access without volatile ordering. It is appropriate when the variable is used within a single thread, when all accesses are already protected by the same lock or another synchronization mechanism, or when the application does not need cross-thread visibility/ordering guarantees from this operation itself.

Plain mode **does not automatically establish a happens-before relationship** between two threads. If one thread performs a plain write and another thread performs a plain read without proper synchronization, the program has a data race. The reading thread is not guaranteed to see the new value or observe writes in the order the application expects.

This does not mean plain access always reads stale data or is always reordered. It means the Java Memory Model does not provide the cross-thread synchronization guarantees that volatile or locks provide.

### 2.1. Plain access is not a publication mechanism

~~~java
// Thread A
data = 42;
ready = true;

// Thread B
if (ready) {
    use(data);
}
~~~

If both `data` and `ready` are plain fields, these two access blocks have no synchronization. Thread B has no guarantee that upon seeing `ready == true` it will also see `data == 42`. Do not use a plain read/write pair as a readiness flag between threads.

## 3. Volatile read/write: getVolatile() and setVolatile()

`getVolatile()` and `setVolatile()` perform accesses with volatile memory semantics:

~~~java
VALUE.setVolatile(10);
int current = (int) VALUE.getVolatile();
~~~

Volatile access provides two important properties:

- **Visibility:** a volatile write *synchronizes-with* subsequent volatile reads of the same variable in synchronization order. As a result, writes performed before the volatile write can be observed by the reading thread after the corresponding volatile read.
- **Ordering:** the compiler and runtime must obey volatile access ordering constraints under the Java Memory Model; operations cannot be moved across volatile accesses in ways that violate the specified semantics.

A volatile read/write is also atomic with respect to that single read or write of the variable. However, the atomicity of a single access does not make a sequence of multiple operations atomic.

### 3.1. Comparing plain and volatile

| Criterion | Plain: `get()` / `set()` | Volatile: `getVolatile()` / `setVolatile()` |
| --- | --- | --- |
| Memory semantics | Plain | Volatile |
| Cross-thread visibility | Not automatically guaranteed | Yes, via volatile synchronizes-with relationship |
| Cross-thread ordering | Does not establish synchronization ordering | Ordered under the Java Memory Model |
| Happens-before | Not automatically created | Volatile write/read can establish happens-before |
| Use case | Thread-confined or already protected by other synchronization | Status flags, publication, and data requiring cross-thread visibility |

Do not choose a mode based on an assumption that volatile is always slower by a fixed ratio. Performance depends on architecture, runtime, contention points, and workload; measure on the actual application.

### 3.2. Volatile-declared fields and VarHandle

With a Java field declared `volatile`, direct reads and writes also carry volatile semantics:

~~~java
private static volatile boolean ready;

// Volatile write
ready = true;

// Volatile read
if (ready) {
    continueWork();
}
~~~

VarHandle allows expressing the mode right at the call site using `setVolatile()` and `getVolatile()`. In the complete example, the `ready` field is declared `volatile` to make intent easy to read; the VarHandle calls still explicitly specify the mode being used.

## 4. Happens-before and visibility

The Java Memory Model defines the happens-before relationship to determine when one thread must observe the effects of another thread.

A volatile write to `ready` synchronizes-with subsequent volatile reads of the same variable in synchronization order. Therefore, if Thread A writes data before a volatile write, and Thread B reads that volatile write via a volatile read, the earlier data writes happen-before the subsequent reads.

~~~text
Thread A (writer)                 Thread B (reader)
-----------------                 -----------------
PAYLOAD.set(42)                   while (!READY.getVolatile())
READY.setVolatile(true)     --->  reads READY and sees true
                                  PAYLOAD.get() sees 42

  write payload
      happens-before
  read payload after volatile read
~~~

A volatile flag can publish a group of data written prior to it. The payload itself does not need to be volatile if all payload reads occur after the volatile read guaranteeing publication and there are no other unsynchronized concurrent writes.

## 5. Safe publication with a volatile flag

The example below uses plain access for `payload` and volatile access for `ready`. The writer writes `payload` first, then sets the `ready` flag. The reader loops until it observes the flag via volatile mode, then reads `payload` using plain mode.

~~~java
private static int payload;
private static volatile boolean ready;

// Writer
PAYLOAD.set(42);
READY.setVolatile(true);

// Reader
while (!(boolean) READY.getVolatile()) {
    Thread.onSpinWait();
}
int observed = (int) PAYLOAD.get();
~~~

When the reader observes `ready == true` from the writer's volatile write, the prior write `payload = 42` is published to the reader. `Thread.onSpinWait()` is only an optimization hint for the runtime/CPU spin loop; it **does not create synchronization**. The visibility relationship comes from the volatile write/read.

Busy-spinning is only suitable for certain specialized cases. For longer waits, consider `CountDownLatch`, `BlockingQueue`, locks/conditions, or an appropriate thread coordination mechanism.

## 6. Volatile does not make read-modify-write atomic

A common mistake is thinking that using `volatile` on a counter makes `counter++` safe across multiple threads. In reality, incrementing is a sequence of operations:

1. Read the current value.
2. Add one.
3. Write the new value.

Two threads can both read `5`, both compute `6`, and both write `6`. One increment is lost even though each individual read and write is volatile.

~~~java
private static volatile int counter;

// Not guaranteed to be atomic when executed concurrently by multiple threads
counter++;
~~~

Volatile is suitable for simple state such as `ready`, `closed`, or `currentConfig` when a single read or write is sufficient. It does not replace locks or atomic read-modify-write operations.

### 6.1. Using getAndAdd()

With a VarHandle pointing to an integer variable, you can use an atomic read-modify-write:

~~~java
int previous = (int) COUNTER.getAndAdd(1);
~~~

`getAndAdd(1)` performs the addition and returns the pre-update value as a single atomic operation.

### 6.2. Using compareAndSet()

~~~java
boolean updated = (boolean) COUNTER.compareAndSet(expected, replacement);
~~~

`compareAndSet()` updates only if the current value equals `expected`, and the comparison/update happens atomically. It is the foundation for lock-free algorithms and conditional update loops.

Do not write your own `get()` followed by `set()` sequence when atomic compare/update is needed; use an appropriate read-modify-write access mode.

## 7. Other memory modes

In addition to plain and volatile, VarHandle provides other modes useful in certain concurrent algorithms:

| Mode | Example methods | General meaning |
| --- | --- | --- |
| Opaque | `getOpaque()` / `setOpaque()` | Guarantees per-variable coherence at a weaker level; does not provide full volatile ordering |
| Acquire | `getAcquire()` | Reads/writes after acquire are not reordered before the acquire in forbidden directions |
| Release | `setRelease()` | Operations before release are not reordered after the release in forbidden directions |
| Volatile | `getVolatile()` / `setVolatile()` | Ordering and visibility according to volatile semantics |

Acquire/release is typically used in pairs: the writer performs `setRelease()`, and the reader uses `getAcquire()` and observes the published value. These are specialized tools; unless there is a performance reason and a solid understanding of the Java Memory Model, volatile mode is easier to read and less error-prone.

Opaque is not a lighter-weight version of volatile that can be substituted arbitrarily. Only use opaque/acquire/release when the algorithm is designed specifically around their memory semantics.

## 8. Creating a VarHandle and checking access modes

### 8.1. Static field

~~~java
VarHandle handle = MethodHandles.lookup().findStaticVarHandle(
    Config.class, "version", int.class
);
~~~

### 8.2. Instance field

~~~java
VarHandle handle = MethodHandles.lookup().findVarHandle(
    User.class, "active", boolean.class
);

User user = new User();
handle.set(user, true);
boolean active = (boolean) handle.get(user);
~~~

For an instance field, the receiver object is the first argument of every access mode. For a static field, no receiver is passed.

### 8.3. Access permissions and data types

`MethodHandles.lookup()` enforces Java access rules. The Lookup must have permission to access the field; otherwise, handle creation can fail with `IllegalAccessException` or the corresponding lookup error.

The field type must match the type passed when looking up the handle. VarHandle invocations are signature-polymorphic; passing the wrong type or wrong number of arguments can throw `WrongMethodTypeException` or `ClassCastException`.

Some access modes are not supported for all variable types or all handle kinds. You can check beforehand using `handle.isAccessModeSupported(VarHandle.AccessMode.COMPARE_AND_SET)` when an algorithm requires a specific mode.

## 9. Complete runnable example on Java 9

The example consists of three parts:

- Using plain `set()` / `get()` to read and write a regular field in the same thread.
- Using volatile `setVolatile()` / `getVolatile()` to read and write a volatile field.
- Using a volatile flag to publish a plain payload from writer to reader.

**File:** `VarHandleReadWriteDemo.java`

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class VarHandleReadWriteDemo {
    private static int plainValue;
    private static volatile int volatileValue;
    private static int payload;
    private static volatile boolean ready;

    private static final VarHandle PLAIN_VALUE;
    private static final VarHandle VOLATILE_VALUE;
    private static final VarHandle PAYLOAD;
    private static final VarHandle READY;

    static {
        try {
            MethodHandles.Lookup lookup = MethodHandles.lookup();
            PLAIN_VALUE = lookup.findStaticVarHandle(
                VarHandleReadWriteDemo.class, "plainValue", int.class);
            VOLATILE_VALUE = lookup.findStaticVarHandle(
                VarHandleReadWriteDemo.class, "volatileValue", int.class);
            PAYLOAD = lookup.findStaticVarHandle(
                VarHandleReadWriteDemo.class, "payload", int.class);
            READY = lookup.findStaticVarHandle(
                VarHandleReadWriteDemo.class, "ready", boolean.class);
        } catch (ReflectiveOperationException exception) {
            throw new ExceptionInInitializerError(exception);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        PLAIN_VALUE.set(7);
        System.out.println("plain read: " + (int) PLAIN_VALUE.get());

        VOLATILE_VALUE.setVolatile(9);
        System.out.println("volatile read: " + (int) VOLATILE_VALUE.getVolatile());

        Thread reader = new Thread(() -> {
            while (!(boolean) READY.getVolatile()) {
                Thread.onSpinWait();
            }
            int observed = (int) PAYLOAD.get();
            System.out.println("published payload: " + observed);
        });

        reader.start();
        PAYLOAD.set(42);
        READY.setVolatile(true);
        reader.join();
    }
}
~~~

Compile and run with JDK 9 or later:

~~~text
javac --release 9 VarHandleReadWriteDemo.java
java VarHandleReadWriteDemo
~~~

Output:

~~~text
plain read: 7
volatile read: 9
published payload: 42
~~~

The output illustrates the values from a run. What the publication part verifies is that the reader only reads `payload` after the volatile read observes `ready == true`; the happens-before relationship ensures the reader sees the payload written by the writer before the volatile write.

## 10. Common mistakes

| Mistake | Cause | How to handle |
| --- | --- | --- |
| Using `get()` / `set()` for a flag shared across threads | Plain access does not create visibility/happens-before | Use volatile mode or another synchronization mechanism |
| Thinking plain access always reads old values | Plain mode does not guarantee visibility, nor does it guarantee always reading stale values | Reason in terms of JMM guarantees; do not rely on the outcome of a single run |
| Thinking volatile only guarantees visibility without ordering | Volatile has memory ordering semantics as well | Understand the synchronizes-with/happens-before relationship |
| Thinking volatile makes `counter++` atomic | Increment is a multi-step read-modify-write | Use `getAndAdd()`, `compareAndSet()`, or a lock |
| Using volatile for multiple fields that need consistent simultaneous updates | Volatile coordinates only one variable at a time, not multi-field transactions | Use a lock or an immutable structure published safely |
| Thinking `Thread.onSpinWait()` creates visibility | It is only a hint for a spin loop | Use volatile/locks/latches/queues to synchronize |
| Mixing plain and volatile accesses without a design | Each mode has different memory effects | Document the writer/reader protocol and choose modes consistently |
| Thinking `setRelease()` is fully equivalent to `setVolatile()` | Release has weaker ordering than volatile | Use volatile if volatile semantics are needed; only use release when you understand the requirements |
| Creating a VarHandle with the wrong field/type or lacking permissions | Lookup cannot find the field or the call site has wrong types | Verify class, name, type, and access permissions |

## 11. Best practices

1. Use `get()` / `set()` for plain access when thread confinement or other synchronization already protects the variable.
2. Use `getVolatile()` / `setVolatile()` for shared state requiring volatile visibility and ordering.
3. Use a volatile flag to publish previously written data; the reader must read the flag in volatile mode before reading the payload.
4. Do not infer synchronization guarantees from observing fresh values during tests on a single machine.
5. Do not use volatile as a substitute for atomic read-modify-write; use `getAndAdd()`, `compareAndSet()`, or a lock.
6. Distinguish `Thread.onSpinWait()` from actual synchronization mechanisms.
7. Only use opaque/acquire/release when you understand their memory semantics and have a specific reason.
8. Create handles once and store them in `static final` fields when appropriate.
9. Verify supported access modes and field access permissions.
10. Benchmark performance on real workloads rather than assuming one mode is always faster.

## 12. Self-check

- Which memory mode do `VarHandle.get()` and `set()` use? Plain.
- Which mode do `getVolatile()` and `setVolatile()` use? Volatile.
- Does plain access automatically create happens-before between two threads? No.
- What relationship can volatile write/read establish? Synchronizes-with, and from it happens-before for the corresponding prior/subsequent operations.
- Why can a volatile flag publish a plain payload? The writer writes the payload before the volatile write; the reader observes the volatile write via a volatile read and then reads the payload.
- Is `Thread.onSpinWait()` synchronization? No, it is a hint for a wait loop.
- Does volatile make `counter++` atomic? No.
- What should be used for an atomic increment? `VarHandle.getAndAdd()` or an appropriate atomic/locking mechanism.
- When should `compareAndSet()` be used? When you need to compare and update in a single atomic operation.
- When should acquire/release be used? When the algorithm needs one-way ordering and is designed and tested against its exact memory semantics.

Core takeaway: **plain `get`/`set` only reads and writes with normal semantics; volatile `getVolatile`/`setVolatile` adds cross-thread visibility and ordering.** Choose the mode according to your application's synchronization protocol, and use atomic read-modify-write operations when combined updates are required.
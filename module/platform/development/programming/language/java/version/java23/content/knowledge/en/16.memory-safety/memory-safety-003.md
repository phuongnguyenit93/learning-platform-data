# Choosing VarHandle for Variable Access with Memory Rules

**VarHandle** is the standard API in the **java.lang.invoke** package for reading, writing, and updating variables with explicitly chosen memory rules. A VarHandle can point to an instance field, a static field, or an array element. Its access modes include plain, opaque, acquire/release, and volatile reads/writes, as well as atomic update operations such as compare-and-set or get-and-add.

VarHandle has been standardized since Java 9 under JEP 193 and remains a stable API in current JDKs. It is not a preview or incubator feature. This article focuses on how to choose access modes to ensure visibility, ordering, and atomicity matching the application's synchronization goals.

## 1. When Should You Use VarHandle?

In a multithreaded program, multiple threads may read or update the same variable concurrently. Without an appropriate synchronization relationship, a reading thread may fail to see new values, or operations may be observed in an order different from the source code order.

VarHandle allows you to specify explicitly how a variable is accessed:

- Plain read or write when the variable is used in only one thread or already protected by another synchronization mechanism.
- Acquire read and release write to publish data between threads with the required ordering.
- Volatile read/write when stronger ordering among volatile operations is needed.
- Atomic updates when lost updates must be avoided without locking an entire block of code.

VarHandle does not automatically make every operation on an object thread-safe. The program must still choose the right access modes and design a synchronization protocol for all related state.

## 2. Choosing the Right Synchronization Tool

VarHandle is a low-level and flexible tool. Not every scenario requires using it.

| Need | Suitable Choice | Reason |
|---|---|---|
| Variable accessed from only one thread | Ordinary field | No synchronization overhead or complexity needed |
| Only need to publish a single simple value between threads | volatile or VarHandle acquire/release | Concise API, clearly expressing the visibility relationship |
| Counter or reference needing simple atomic updates | AtomicInteger, AtomicLong, AtomicReference | Easy to read and directly expresses intent |
| Need atomic access to an existing field or array element | VarHandle | Avoids wrapping the variable in a separate Atomic object |
| Need to choose memory ordering individually per access | VarHandle | Provides plain, opaque, acquire/release, and volatile modes |
| Need to protect invariants involving multiple variables or multiple steps | synchronized or Lock | Locks protect the entire critical section, not just a single variable |

For example, if only a standalone counter is needed, **AtomicInteger** is usually simpler. VarHandle fits when the counter is a field of an existing object, is an array element, or must coordinate with other access modes on the same variable.

## 3. Structure of a VarHandle

VarHandle is a strongly typed reference to a variable or a family of variables. It has two key type components:

- **Variable type**: the data type of the variable accessed by the handle.
- **Coordinate types**: the parameter types that identify the exact variable to access.

| Variable Kind | Variable Type | Coordinate Types |
|---|---|---|
| Instance field int value of Counter | int | Counter |
| Static field long total of Statistics | long | None |
| Element of int[] | int | int[], int (array and index) |

VarHandle is immutable and has no observable state. Therefore, handles are normally created once in a static final field and then reused.

The methods varType(), coordinateTypes(), and accessModeType(...) help inspect the variable type, coordinate types, and signature of an access mode. isAccessModeSupported(...) indicates whether a handle supports a specific access mode.

## 4. Creating a VarHandle for a Field

VarHandle is created via MethodHandles.Lookup. Lookup checks access permissions at the time the handle is created.

### Instance Field

findVarHandle(...) creates a handle for a non-static field:

    import java.lang.invoke.MethodHandles;
    import java.lang.invoke.VarHandle;

    final class Counter {
        private int value;

        private static final VarHandle VALUE;

        static {
            try {
                VALUE = MethodHandles.lookup().findVarHandle(
                        Counter.class,
                        "value",
                        int.class);
            } catch (ReflectiveOperationException e) {
                throw new ExceptionInInitializerError(e);
            }
        }
    }

MethodHandles.lookup() is called inside Counter, so the lookup has access to private fields of that same class. The handle VALUE has variable type int and coordinate type Counter; when using the handle, pass the instance to access as the first argument.

### Static Field

For a static field, use findStaticVarHandle(...):

    final class Statistics {
        private static long total;

        private static final VarHandle TOTAL;

        static {
            try {
                TOTAL = MethodHandles.lookup().findStaticVarHandle(
                        Statistics.class,
                        "total",
                        long.class);
            } catch (ReflectiveOperationException e) {
                throw new ExceptionInInitializerError(e);
            }
        }

        static void add(long amount) {
            TOTAL.getAndAdd(amount);
        }

        static long total() {
            return (long) TOTAL.getVolatile();
        }
    }

A handle for a static field has no coordinate types because no instance needs to be passed. The access modes take only the value to write or the arguments of the update operation.

### Accessing Fields of Another Class

If a non-public field resides in another class, the lookup must have permission to access that field. With modularization, MethodHandles.privateLookupIn(...) works only when appropriate readability and package openness conditions are met. This mechanism follows module rules; it is not a way to bypass strong encapsulation.

Access checking occurs when the VarHandle is created, rather than being repeated on every call like reflection. A handle to a private field is therefore also a capability. Do not pass handles with sensitive access permissions to untrusted code.

## 5. Four Main Memory Ordering Groups

Access modes govern how read/write operations are observed across threads. The same field can be accessed using different modes, but a consistent protocol must be designed.

| Mode | Read | Write | Meaning |
|---|---|---|---|
| Plain | get | set | Creates no inter-thread ordering; suitable when other synchronization exists or data is thread-confined |
| Opaque | getOpaque | setOpaque | Atomic and coherent for the same variable, but creates no ordering across other variables |
| Acquire / Release | getAcquire | setRelease | Acquire read pairs with release write to publish prior operations |
| Volatile | getVolatile | setVolatile | Stronger volatile ordering; volatile operations have a total order among themselves |

### Plain

get and set have the semantics of reading/writing a non-volatile variable. They create no happens-before relationship between threads. Do not use plain access as a synchronization mechanism if other threads need to observe changes.

Plain read/write still guarantees bitwise atomicity for references and most primitives; however, long and double have exceptions on 32-bit platforms. Do not rely on this atomicity to replace a synchronization protocol.

### Opaque

getOpaque and setOpaque provide atomic access and coherence for accesses to that variable itself. They create no ordering with other variables. Opaque can be useful in low-level data structures when threads only need to observe updates to the same variable in a consistent order.

Do not choose opaque just because its name sounds lighter than volatile. Use it only when the algorithm does not need to publish or order other data through that variable.

### Acquire and Release

setRelease ensures that reads and writes occurring before it in the writing thread are ordered before the release write. getAcquire ensures that reads and writes following it in the reading thread are not observed as if they occurred before the acquire read.

When an acquire read observes a value published by a release write on the same variable, the operations before the release write become visible and ordered relative to the operations after the acquire read. This is a way to publish a payload via a status flag without using stronger volatile ordering for every operation.

### Volatile

getVolatile and setVolatile have volatile semantics. Volatile operations have a total order among themselves; a volatile write synchronizes-with corresponding volatile reads under the Java Memory Model.

Volatile is useful for simple flags or states. However, volatile does not make a read-modify-write operation like count++ atomic. If an atomic update is needed, use CAS or a numeric atomic update mode.

## 6. Example: Publishing Data Using Release/Acquire

Suppose one thread writes a payload and then publishes that the data is ready. Another thread waits on this flag and then reads the payload. setRelease and getAcquire can be used:

    import java.lang.invoke.MethodHandles;
    import java.lang.invoke.VarHandle;

    final class MessageBox {
        private int payload;
        private boolean ready;

        private static final VarHandle PAYLOAD;
        private static final VarHandle READY;

        static {
            try {
                MethodHandles.Lookup lookup = MethodHandles.lookup();
                PAYLOAD = lookup.findVarHandle(
                        MessageBox.class,
                        "payload",
                        int.class);
                READY = lookup.findVarHandle(
                        MessageBox.class,
                        "ready",
                        boolean.class);
            } catch (ReflectiveOperationException e) {
                throw new ExceptionInInitializerError(e);
            }
        }

        void publish(int value) {
            PAYLOAD.set(this, value);
            READY.setRelease(this, true);
        }

        int awaitPayload() {
            while (!(boolean) READY.getAcquire(this)) {
                Thread.onSpinWait();
            }
            return (int) PAYLOAD.get(this);
        }
    }

In this example:

1. Producer writes payload using a plain write.
2. Producer writes ready = true using a release write.
3. Consumer loops with an acquire read until it observes ready == true.
4. Once the acquire read observes the value published by the release write, the consumer can read the payload written earlier.

The example illustrates a one-shot publication protocol with one producer and one consumer. It uses spin-waiting to highlight the memory relationship; applications that need to wait for long periods or wait on events should consider CountDownLatch, BlockingQueue, Condition, or an appropriate waiting mechanism to avoid continuous CPU consumption.

Do not arbitrarily reset ready and reuse the same payload across multiple cycles. A multi-publication protocol needs a sequence/version or another synchronization mechanism to prevent the consumer from reading a payload from the wrong cycle.

## 7. Atomic Updates with Compare-and-Set and Get-and-Add

VarHandle provides atomic update access modes. These operations read and update a variable as a single atomic action, preventing two threads from reading the same old value and overwriting each other's results.

Counter example:

    final class AtomicCounter {
        private int value;

        private static final VarHandle VALUE;

        static {
            try {
                VALUE = MethodHandles.lookup().findVarHandle(
                        AtomicCounter.class,
                        "value",
                        int.class);
            } catch (ReflectiveOperationException e) {
                throw new ExceptionInInitializerError(e);
            }
        }

        int incrementAndGet() {
            return (int) VALUE.getAndAdd(this, 1) + 1;
        }

        int get() {
            return (int) VALUE.getVolatile(this);
        }

        boolean compareAndSet(int expected, int update) {
            return VALUE.compareAndSet(this, expected, update);
        }
    }

getAndAdd(this, 1) returns the value before incrementing. Therefore, incrementAndGet() adds 1 to the returned result. compareAndSet(...) writes the new value only if the current value matches the expected value; this operation returns true if the update succeeds.

### compareAndSet and compareAndExchange

| Method | Result | When to Use |
|---|---|---|
| compareAndSet(expected, update) | boolean | Only need to know whether the update succeeded |
| compareAndExchange(expected, update) | Observed witness value | Need to know the actual value at the time of the update attempt |
| getAndSet(newValue) | Old value | Need to replace and retrieve the previous value |
| getAndAdd(delta) | Old value | Need to increment/decrement an integer or supported numeric type |
| getAndBitwiseOr(mask), getAndBitwiseAnd(mask), getAndBitwiseXor(mask) | Old value | Atomically update bits of a supported variable |

For reference variables, compare-and-set compares by identity (==), not by calling equals(). If business state is compared by content, use an immutable representation and manage the expected reference properly.

### CAS Loop

When an update must compute a new value based on the current value, a CAS loop can be used:

    int addIfBelowLimit(int delta, int limit) {
        for (;;) {
            int current = (int) VALUE.getVolatile(this);
            if (current + delta > limit) {
                return current;
            }

            int next = current + delta;
            if (VALUE.compareAndSet(this, current, next)) {
                return next;
            }
        }
    }

If another thread changes value before compare-and-set, the update fails and the loop reads the new value again. CAS protects only the variable being updated; if the business condition involves multiple fields, a synchronization design covering those fields is needed.

The example assumes the addition does not overflow the int range. If values can reach type limits, check for overflow with Math.addExact or use an appropriate numeric range before deciding to update.

The weakCompareAndSet... methods can fail spuriously even when the expected value matches. Use them only inside loops capable of retrying and when permitted by the algorithm; for normal code, compareAndSet is easier to understand.

## 8. Accessing Array Elements

VarHandle is not just for fields. You can create a handle for array elements with MethodHandles.arrayElementVarHandle(...).

    import java.lang.invoke.MethodHandles;
    import java.lang.invoke.VarHandle;

    final class ArrayCounters {
        private static final VarHandle ELEMENT =
                MethodHandles.arrayElementVarHandle(int[].class);

        static int increment(int[] counters, int index) {
            return (int) ELEMENT.getAndAdd(counters, index, 1) + 1;
        }
    }

The coordinate types of this handle are int[] and int: the first parameter is the array, and the second parameter is the index. getAndAdd(...) atomically updates the element at the chosen index.

A null array reference throws NullPointerException; an out-of-range index throws ArrayIndexOutOfBoundsException. Numeric and bitwise access modes also depend on the array's component type; check the factory documentation if using a type other than int.

## 9. Access Modes Can Override the volatile Declaration

This is a very important point: **the VarHandle access mode determines the memory semantics of the access**. If a field is declared volatile, but code calls handle.get(...), that read still uses plain semantics of get and does not automatically become a volatile read.

Example:

    private volatile int state;
    private static final VarHandle STATE = ...;

    int readPlain() {
        return (int) STATE.get(this);
    }

    int readVolatile() {
        return (int) STATE.getVolatile(this);
    }

Do not mix plain, opaque, acquire/release, and volatile accesses on the same variable without proving the memory ordering relationships. When multiple places access the same field, agree on a single protocol and document which modes are allowed.

Once VarHandle is chosen for a variable, you should not access the field using ordinary Java syntax in some places while accessing it with weaker modes in others without a clear reason. Doing so easily misleads readers into thinking every read/write has volatile semantics.

## 10. Checking Access Modes and Handle Types

VarHandle supports introspection methods:

    VALUE.varType();
    VALUE.coordinateTypes();
    VALUE.accessModeType(VarHandle.AccessMode.GET_AND_ADD);
    VALUE.isAccessModeSupported(VarHandle.AccessMode.GET_AND_ADD);

isAccessModeSupported(...) is useful when a handle is created from a generic field type or data structure. For example:

- Final fields support reads but do not support writes or atomic updates.
- Numeric atomic updates support only the numeric types specified by the API.
- Bitwise atomic updates support only a specific set of primitive types.
- Factory methods may restrict access modes according to the variable's characteristics.

Calling an unsupported access mode throws UnsupportedOperationException at runtime. Check the documentation of the factory method creating the handle rather than assuming every VarHandle supports every operation.

### Signature-Polymorphic Methods and Type Errors

Access modes such as get, set, compareAndSet, and getAndAdd are signature-polymorphic. Parameter types and return types at the call site must match the handle's access mode type.

For example, with an int field, the result must be explicitly cast:

    int current = (int) VALUE.getVolatile(this);
    int previous = (int) VALUE.getAndAdd(this, 1);

If coordinate types, value types, or return types do not match, runtime may throw WrongMethodTypeException or ClassCastException. Keep primitive/reference types aligned with the handle's variable type and coordinate types.

## 11. Final Fields and Write Restrictions

VarHandle can read final fields, but write, atomic update, numeric atomic update, and bitwise atomic update access modes are not supported for ordinary final fields. Do not use VarHandle to try to modify a final field after an object has been constructed.

If a value needs to be updated over an object's lifetime, design the field as mutable from the start or replace the entire immutable state with a new reference via CAS. Do not break object invariants by attempting to mutate final fields.

## 12. Memory Fence Methods

In addition to access modes, VarHandle provides static fence methods:

| Fence | Primary Effect |
|---|---|
| acquireFence() | Prevents loads before the fence from being reordered after loads/stores following the fence |
| releaseFence() | Prevents loads/stores before the fence from being reordered after stores following the fence |
| fullFence() | Prevents loads/stores before the fence from being reordered after loads/stores following the fence |
| loadLoadFence() | Prevents loads before the fence from being reordered after loads following the fence |
| storeStoreFence() | Prevents stores before the fence from being reordered after stores following the fence |

Fences are low-level tools for building specialized memory ordering algorithms. For most applications, use getAcquire, setRelease, getVolatile, setVolatile, or atomic update modes directly because they tie semantics to the variable being accessed.

Do not add fences by gut feeling "just to be safe." A fence must be placed in the exact right position and paired with corresponding read/write operations; a misplaced fence does not fix a data race or broken invariant.

## 13. When Are Locks Needed Instead of VarHandle?

VarHandle is suitable for single-variable synchronization. If logic needs to update multiple fields such as balance and version, or ensure multiple conditions hold together in a critical section, CAS on each individual field does not automatically protect the whole invariant.

For example, transferring money between two accounts requires decreasing account A's balance and increasing account B's balance as an atomic business operation. Using two independent VarHandles can allow another thread to observe an intermediate state. Using a shared lock or an appropriate transaction is usually easier to prove correct.

| Indicator | What to Consider |
|---|---|
| Updating only a single counter or state reference | VarHandle or Atomic* |
| Publishing a payload via a flag | volatile or release/acquire |
| Updating multiple variables as one unit | synchronized or Lock |
| Needing to wait/notify threads | Condition, CountDownLatch, Semaphore, queue, or high-level concurrency APIs |
| Managing multiple concurrent tasks and results | ExecutorService or Structured Concurrency suitable for the target JDK |

Higher-level abstractions usually make code easier to read and test. Use VarHandle only when you need control over memory semantics or direct field/array access that higher-level APIs do not express appropriately.

## 14. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Using plain get/set to exchange data between threads | No inter-thread ordering | Use acquire/release, volatile, or locks |
| Thinking a volatile field makes every VarHandle access volatile | May accidentally use plain mode | Choose getVolatile/setVolatile explicitly |
| Treating getAndAdd as returning the post-update value | Result is off by one | Remember the method returns the old value |
| Using CAS across multiple fields to protect one invariant | Other threads may see intermediate states | Use a lock or group immutable state into one reference and CAS it |
| Using weak CAS without retrying | Updates can fail spuriously | Use compareAndSet or a retry loop |
| Passing a handle to a private field to untrusted code | Recipient can use the granted access permission | Keep handles private or share capabilities intentionally |
| Calling an access mode with mismatched types | WrongMethodTypeException or ClassCastException | Check variable type and coordinate types |
| Calling write/CAS on a final field | UnsupportedOperationException | Use a mutable design or immutable replacement |
| Adding fences without understanding happens-before relationships | Fails to fix races and makes code hard to prove | Prefer access modes with direct semantics |

## 15. Process for Choosing VarHandle

1. Identify whether the shared variable is an instance field, static field, or array element.
2. Identify the variable's coordinate types and variable type.
3. Identify the primary requirement: visibility, ordering, atomicity, or all three.
4. Select plain, opaque, acquire/release, or volatile mode based on that requirement.
5. If read-modify-write is needed, choose CAS, compare-and-exchange, get-and-add, or bitwise update.
6. Check supported access modes, especially for final fields and non-integer data types.
7. Create the handle using a Lookup with appropriate access rights and cache it in static final.
8. Standardize access modes across all threads accessing the variable.
9. Test the algorithm with multiple threads; do not use tests that appear stable on one machine as sole proof of correctness.
10. If invariants span multiple variables, consider locks or higher-level synchronization abstractions.

## 16. API Status and Compatibility

VarHandle has been a stable API in java.lang.invoke since Java 9 (JEP 193). It is included in java.base, requiring no additional modules, preview flags, or incubator modules. The examples in this article use current public APIs and compile on JDK 9 and later; when running on modern JDKs, refer to the Javadoc for the exact target version.

VarHandle replaces many atomic field/array access and memory ordering needs that once required low-level operations. It is not a native memory allocation API or a replacement for all pointer operations; for native memory regions, use the Foreign Function & Memory API and manage lifetimes with Arena/MemorySegment.

## 17. References

1. [JEP 193: Variable Handles](https://openjdk.org/jeps/193) — design goals and standardization of VarHandle in Java 9.
2. [Oracle Java SE 27 — VarHandle API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html) — access modes, memory semantics, atomic updates, fences, and coordinate types.
3. [Oracle Java SE 27 — MethodHandles.Lookup API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html) — findVarHandle, findStaticVarHandle, access checking, and module access.
4. [Oracle Java SE 27 — MethodHandles API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.html) — arrayElementVarHandle and VarHandle factories.
5. [Oracle Java SE 27 — java.util.concurrent package](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/package-summary.html) — memory consistency properties and happens-before.
6. [Java Language Specification, Java SE 27 — Chapter 17](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-17.html) — Java Memory Model, synchronization order, and happens-before.
7. [Oracle Java SE 27 — AtomicInteger API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html) — high-level alternative for atomic counters.

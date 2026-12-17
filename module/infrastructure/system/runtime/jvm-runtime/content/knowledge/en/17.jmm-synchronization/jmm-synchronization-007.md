# CAS, `VarHandle`, and Memory Access Modes

Java offers several ways to synchronize data between threads. `synchronized` and `Lock` protect a critical section; classes in `java.util.concurrent.atomic` provide atomic update operations; and `VarHandle` enables direct operations on fields, array elements, or certain other memory locations using memory access modes with different levels of guarantees.

Two key concepts in this API group are **Compare-And-Set (CAS)** and **memory access modes**. CAS updates a variable conditionally upon comparison in a single atomic operation. Memory access modes further specify the ordering and visibility level of that operation: plain, opaque, acquire, release, or volatile. Choosing the right guarantee level helps build efficient concurrent structures; choosing incorrectly can introduce data races, stale reads, or prevent an algorithm from making progress.

This lesson situates CAS and `VarHandle` within the Java Memory Model (JMM), demonstrates how to use common APIs, explains the ABA problem, fences, and the limits to understand before building custom lock-free algorithms.

## 1. Atomicity, Visibility, and Ordering Are Three Different Questions

When multiple threads access the same data, three properties must be separated:

- **Atomicity:** is the operation executed as a unit that cannot be observed in a partial state?
- **Visibility:** is another thread guaranteed to see a published write?
- **Ordering:** are reads/writes before and after the operation ordered under the JMM contract?

An operation can be atomic without providing the full ordering an algorithm needs. Conversely, `volatile` provides visibility and ordering for reading/writing a field, yet does not turn a multi-step sequence into an atomic operation.

Example:

```java
volatile int count;

void increment() {
    count++;
}
```

`count++` consists of reading, adding, and writing. Two threads can read the same value and write the same result, losing an increment. `volatile` does not turn read-modify-write into an atomic operation.

When conditional updates are needed, CAS or atomic read-modify-write may fit. When an invariant spanning multiple fields must be protected, a lock is usually easier to express and verify.

## 2. How Does CAS Work?

### 2.1 Definition of Compare-And-Set

CAS takes three arguments:

1. The location to update.
2. The expected value (`expected`).
3. The new value (`newValue`).

In a single atomic operation, CAS reads the current value. If the current value equals `expected`, it writes `newValue` and reports success. If not equal, it does not update and reports failure.

```text
compareAndSet(location, expected, newValue)

current = atomically read location
if current == expected:
    atomically write newValue to location
    return true
else:
    leave location unchanged
    return false
```

For references, CAS comparison uses reference identity (`==`), not `equals()`. For primitives, comparison uses the corresponding value.

### 2.2 Example with `AtomicInteger`

```java
import java.util.concurrent.atomic.AtomicInteger;

final class Counter {
    private final AtomicInteger value = new AtomicInteger();

    int increment() {
        return value.incrementAndGet();
    }

    int current() {
        return value.get();
    }
}
```

`incrementAndGet()` performs an atomic increment. If multiple threads call it concurrently, each successful increment is accounted for as an atomic operation, without losing updates like `volatile int` with `++`.

Atomic classes typically use CAS or equivalent primitives underneath. Users do not need to write manual retry loops for built-in operations such as `incrementAndGet()`, `getAndAdd()`, or `compareAndSet()`.

### 2.3 CAS Does Not Automatically Turn Multiple Fields into a Transaction

Suppose an account has `balance` and `version`. CAS on `balance` only atomizes updates to that field. It does not automatically guarantee that `balance` and `version` are updated together as one consistent state.

If an invariant depends on multiple fields, typical options are:

- Protect the entire invariant with the same `synchronized` block or `Lock`.
- Encapsulate the state into an immutable object and CAS a single reference to a new object.
- Use a specialized multi-word atomic algorithm if genuinely needed and provably correct.

Do not perform a single CAS and assume all related fields are updated atomically.

## 3. CAS Loops and Retry Updates

### 3.1 The CAS Loop Pattern

When a new value is computed from the current value, a thread can read the value, compute the result, and attempt CAS. If another thread updates first, CAS fails and the loop reads the latest state again.

```java
import java.util.concurrent.atomic.AtomicInteger;

final class CasCounter {
    private final AtomicInteger value = new AtomicInteger();

    int increment() {
        int current;
        int next;
        do {
            current = value.get();
            next = current + 1;
        } while (!value.compareAndSet(current, next));
        return next;
    }
}
```

If CAS fails, it usually means another thread modified the value between the read and the update attempt. The current thread must recompute `next` from the fresh value rather than repeating the write with the stale value.

### 3.2 CAS Loops Can Retry Many Times

Under high contention, multiple threads may read the same value. Only one thread wins the CAS; the remaining threads must re-read and try again. Therefore:

- CAS avoids monitor-style locking in some algorithms.
- CAS still incurs hardware synchronization cost, cache-coherence traffic, and retries.
- Performance can degrade when many threads repeatedly contend on the same variable.
- An individual thread may have to retry many times.

Not every algorithm using CAS is automatically lock-free or faster than `synchronized`. Lock-freedom is a progress property of the entire algorithm, not just of the CAS primitive.

### 3.3 Avoid Side Effects in Retrying Update Functions

Methods like `AtomicInteger.updateAndGet()` or `getAndUpdate()` can invoke the update function multiple times under contention. The function passed in should have no side effects:

```java
AtomicInteger value = new AtomicInteger(10);
int updated = value.updateAndGet(current -> current + 5);
```

Avoid doing the following:

```java
// Unsafe: callback may be invoked multiple times.
value.updateAndGet(current -> {
    sendEmail();
    return current + 1;
});
```

If CAS retries, `sendEmail()` can be executed multiple times even though only one final update succeeds. Keep callbacks pure, or separate side effects until after a transaction is confirmed successful under an appropriate design.

## 4. Strong CAS, Weak CAS, and Compare-and-Exchange

### 4.1 Strong CAS

`compareAndSet(expected, newValue)` is strong CAS: it fails only when the current value does not match `expected` (or upon access/type errors). Users normally choose this form for standard update algorithms.

### 4.2 Weak CAS

Weak CAS can fail spuriously, even when the current value still equals `expected`. Therefore, weak CAS is normally used inside a retry loop:

```java
while (!handle.weakCompareAndSet(this, expected, update)) {
    expected = readCurrentValue();
    update = computeNext(expected);
}
```

The name and memory effects of weak access modes must be chosen explicitly, such as `weakCompareAndSetPlain`, `weakCompareAndSetAcquire`, or `weakCompareAndSetRelease`. Do not substitute weak CAS for strong CAS in a one-shot branch and treat failure as proof that the value changed.

### 4.3 Compare-and-Exchange Returns the Observed Value

`compareAndExchange(expected, newValue)` also performs an atomic compare-and-set, but returns the actual value observed at the update location (the witness value), rather than returning only a boolean.

```java
int witness = (int) HANDLE.compareAndExchange(this, expected, update);
if (witness == expected) {
    // CAS succeeded.
} else {
    // witness is the observed value; can be used to compute the next attempt.
}
```

For primitives, compare `witness` against `expected` by value. For references, keep identity semantics in mind. Acquire/release/volatile variants of compare-and-exchange let you select appropriate memory effects.

## 5. The ABA Problem

### 5.1 What Is ABA?

CAS normally only compares the current value with the expected value. Suppose one thread reads state `A` and is then paused. Meanwhile, another thread changes state `A → B → A`. When the first thread resumes, CAS sees the value is `A` again and succeeds, even though the state underwent an intermediate change.

```text
Thread 1: read A -------------------- CAS(expected=A, new=C)
Thread 2:          A -> B -> A

Thread 1's CAS sees A and succeeds.
```

If the algorithm only cares about the current value, that may be valid. Yet if semantics depend on change history or node identity/version, ABA can break the algorithm.

### 5.2 Using Version Stamps

One approach is attaching a version to the reference. On each update, increment the stamp to distinguish two states with the same reference but different histories:

```java
import java.util.concurrent.atomic.AtomicStampedReference;

final class VersionedHead<E> {
    private final AtomicStampedReference<E> head =
            new AtomicStampedReference<>(null, 0);

    boolean replace(E expected, E update) {
        int[] stampHolder = new int[1];
        E current = head.get(stampHolder);
        int stamp = stampHolder[0];

        if (current != expected) {
            return false;
        }
        return head.compareAndSet(expected, update, stamp, stamp + 1);
    }
}
```

`AtomicStampedReference` updates the reference and stamp as an atomic pair. In real code, handle retries if the read and CAS mismatch, and consider stamp limits/overflow.

`AtomicMarkableReference` is an option when only a single mark bit is needed instead of a numeric version.

### 5.3 GC Does Not Automatically Eliminate All ABA Issues

Java GC helps avoid certain manual memory-management errors such as freeing a node and reusing the exact same address in an uncontrolled way. However, ABA can still happen at the value/reference level: a reference can leave a structure and be reinserted, or a state can change away and return to the same value. If an algorithm depends on history, you still need versions/marks or a different protocol.

## 6. Atomic Classes in `java.util.concurrent.atomic`

Atomic classes provide ready-made APIs and are usually the first choice when types and operations fit:

| Group | Examples | Purpose |
|---|---|---|
| Primitive scalar | `AtomicInteger`, `AtomicLong`, `AtomicBoolean` | Atomic read/write and updates on a single value. |
| Reference | `AtomicReference<T>` | CAS on an object reference. |
| Array | `AtomicIntegerArray`, `AtomicLongArray`, `AtomicReferenceArray<T>` | Atomic operations on array elements. |
| Version/mark | `AtomicStampedReference<T>`, `AtomicMarkableReference<T>` | Combines a reference with a stamp or mark to handle ABA per protocol. |
| Field updater | `AtomicIntegerFieldUpdater`, `AtomicReferenceFieldUpdater<T,V>` | Updates eligible instance fields without a separate atomic wrapper per object. |

### 6.1 `AtomicInteger` and `AtomicLong`

```java
import java.util.concurrent.atomic.AtomicLong;

AtomicLong requests = new AtomicLong();

long sequence = requests.incrementAndGet();
long previous = requests.getAndAdd(10);
boolean changed = requests.compareAndSet(previous + 10, 100);
```

These methods provide atomic semantics under their API contracts. Consult the specific method's Javadoc when you need to know its memory effects and how return values are determined.

### 6.2 `AtomicReference`

`AtomicReference<T>` is useful when an entire state can be encapsulated into an immutable object:

```java
import java.util.concurrent.atomic.AtomicReference;

final class Config {
    private final int timeoutMillis;
    private final int retries;

    Config(int timeoutMillis, int retries) {
        this.timeoutMillis = timeoutMillis;
        this.retries = retries;
    }

    int timeoutMillis() {
        return timeoutMillis;
    }

    int retries() {
        return retries;
    }
}

AtomicReference<Config> config =
        new AtomicReference<>(new Config(500, 3));

void increaseRetries() {
    Config current;
    Config next;
    do {
        current = config.get();
        next = new Config(current.timeoutMillis(), current.retries() + 1);
    } while (!config.compareAndSet(current, next));
}
```

A single reference CAS publishes the entire new object as one state. Because `Config` is immutable, readers do not observe an object in a partially updated state.

### 6.3 `AtomicLong` and `LongAdder`

`AtomicLong` suits cases needing atomically updated values and consistent reads at a linearization point. `LongAdder` often delivers better throughput for cumulative statistics under high contention by distributing updates across multiple cells.

In return, `LongAdder.sum()` during concurrent updates is not an atomic snapshot at a single instant. If you need sequence numbers or control-flow decisions based on a linearizable value, use `AtomicLong` or an appropriate synchronization mechanism.

## 7. What Is `VarHandle`?

### 7.1 Introduction

Introduced in Java 9 in `java.lang.invoke`, `VarHandle` provides a strongly typed reference to a variable or storage location and allows performing multiple access types with specified memory effects.

A `VarHandle` can represent:

- An instance field or static field.
- An array element.
- Elements of certain view types over byte arrays or `ByteBuffer`.
- Certain memory locations supported by JVM APIs.

Compared to dedicated atomic classes, `VarHandle` is more flexible: the same field can be read/written using plain, opaque, acquire, release, or volatile access modes, and can use CAS/RMW if the location type supports it.

### 7.2 Creating a `VarHandle` for an Instance Field

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class Counter {
    private int value;
    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup().findVarHandle(
                    Counter.class, "value", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }
}
```

`findVarHandle()` takes the declaring class, field name, and field type. `MethodHandles.lookup()` provides access rights based on the context where the lookup is created. When accessing private fields of another class or another module, an appropriate lookup mechanism and module permissions are required; do not assume every field can be opened arbitrarily.

### 7.3 Static Fields and Array Elements

For static fields, use `findStaticVarHandle()`:

```java
VarHandle STATE = MethodHandles.lookup().findStaticVarHandle(
        StateHolder.class, "state", int.class);
```

For array elements, use the factory:

```java
VarHandle ELEMENT = MethodHandles.arrayElementVarHandle(int[].class);
int[] values = new int[10];

ELEMENT.setVolatile(values, 3, 42);
int value = (int) ELEMENT.getVolatile(values, 3);
```

Coordinate arguments of an array element handle include the array and index. For an instance field handle, the coordinate is typically the receiver object. Coordinate types and count must match the `VarHandle`.

### 7.4 Access Types and Supported Access Modes

`VarHandle` has strongly typed access calls. Each access mode is valid only when the variable type, coordinate types, and value type match. You can check whether a mode is supported:

```java
if (VALUE.isAccessModeSupported(VarHandle.AccessMode.COMPARE_AND_SET)) {
    // compareAndSet can be used for this location.
}
```

Some operations such as bitwise atomics only support certain data types. Writing to a `final` field is not supported as an ordinary update; `final` fields have special rules and cannot be turned into mutable variables via `VarHandle`.

## 8. Five Groups of Memory Access Modes

`VarHandle` defines many access modes. For read/write operations, five main levels can be distinguished:

| Mode | Examples | General guarantee | When to consider |
|---|---|---|---|
| Plain | `get`, `set` | Ordinary access; adds no inter-thread synchronization ordering. | Thread-confined data or data already synchronized by another protocol. |
| Opaque | `getOpaque`, `setOpaque` | Coherence for the same variable; creates no general ordering with other variables. | When consistent observation of one location is needed without publishing related data. |
| Acquire | `getAcquire` | Read with acquire semantics; subsequent accesses cannot move before the acquire. | Reader receiving data published using release. |
| Release | `setRelease` | Write with release semantics; preceding accesses cannot move after the release. | Writer publishing prepared data. |
| Volatile | `getVolatile`, `setVolatile` | Memory effects of volatile access under the JMM, including corresponding visibility and ordering. | When full volatile semantics or a simple, easy-to-reason protocol is needed. |

Weaker modes are not "always-safe faster versions". Use them only when the algorithm can prove that ordering level satisfies all permitted interleavings.

### 8.1 Plain

`get()` and `set()` have plain access semantics. They do not create a happens-before relationship merely because they are called through a `VarHandle`. If multiple threads read/write the same variable without a synchronization protocol, the program can have a data race.

```java
int current = (int) VALUE.get(this);
VALUE.set(this, current + 1);
```

This snippet is not an atomic increment. Two threads can still read the same value and overwrite each other's results.

### 8.2 Opaque

Opaque access guarantees coherence for accesses to the same variable, yet provides no ordering with respect to other independent variables. It is weaker than acquire/release and volatile.

Opaque is not suitable for publishing an object graph and expecting another thread to see all initialized fields merely by reading an opaque flag. When publication is needed, use release/acquire or volatile under a clear protocol.

### 8.3 Acquire

An acquire read places ordering constraints on accesses following it in the reading thread. When an acquire read observes a value published by a matching release write, the reader can rely on the release/acquire relationship to see operations published before the release.

```java
int state = (int) READY.getAcquire(this);
if (state == 1) {
    // Read payload after acquire.
    consume(payload);
}
```

Acquire does not replace predicate checks and does not automatically make an update sequence atomic.

### 8.4 Release

A release write places ordering constraints on accesses preceding it in the writing thread. When the writer prepares the payload and then release-writes a flag, a reader using an acquire-read on the flag can receive the published data if it reads that state.

```java
payload = message;
READY.setRelease(this, 1);
```

Release does not automatically protect other concurrent reads/writes to `payload`. It is only part of a publication protocol; readers must use the corresponding access mode and state transitions must be properly designed.

### 8.5 Volatile

`getVolatile()` and `setVolatile()` have the memory effects of volatile reads/writes. A volatile write to a variable has a synchronizes-with relationship with a subsequent matching volatile read under JMM rules; volatile actions have a consistent synchronization order.

Volatile fits when you need a shared flag or state with a simple contract. However, volatile does not make `x++`, checking and updating multiple fields, or a multi-step transaction atomic.

## 9. Ordering Table: Acquire/Release vs. Volatile

| Access | Ordering within calling thread | Typical inter-thread relationship |
|---|---|---|
| Plain read/write | Adds no synchronization ordering. | Does not by itself create happens-before. |
| Opaque read/write | Coherence on the same location. | Does not publish other data like release/acquire. |
| Acquire read | Subsequent accesses are kept after the acquire. | Pairs with release publication when read observes matching write. |
| Release write | Preceding accesses are kept before the release. | Publishes prior operations to matching acquire readers. |
| Volatile read/write | Ordering per volatile semantics. | Volatile write/read have a synchronizes-with relationship under the JMM. |

Acquire and release are often sufficient for a one-way producer/consumer protocol, whereas volatile has a stronger and simpler contract to explain. Downgrading from volatile to acquire/release should only be done after identifying the exact accesses that need ordering.

## 10. Example: Safe Publication with `VarHandle` Release/Acquire

A writer prepares `payload` and then publishes the `ready` flag. The reader accesses `payload` only after reading that the flag has been published:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class MessageBox {
    private String payload;
    private int ready;
    private static final VarHandle READY;

    static {
        try {
            READY = MethodHandles.lookup().findVarHandle(
                    MessageBox.class, "ready", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    void publish(String message) {
        payload = message;
        READY.setRelease(this, 1);
    }

    String readIfReady() {
        if ((int) READY.getAcquire(this) == 1) {
            return payload;
        }
        return null;
    }
}
```

This example is a one-shot publication: there is one write to `payload`, and afterward the flag only transitions from 0 to 1. `setRelease` keeps the payload-preparation operations before the publication; `getAcquire` keeps reading `payload` after the receipt. If the reader sees `ready == 1` from that release write, it can see the prepared `payload`.

If multiple updates, resetting the flag, or reusing the object across multiple rounds are needed, you must design an additional state machine/version to distinguish data generations. A simple boolean/int flag does not automatically solve overwrites or ABA.

## 11. Atomic Read-Modify-Write Access Modes

`VarHandle` does not only read/write; it also provides many read-modify-write (RMW) operations:

| Operation group | Examples | Meaning |
|---|---|---|
| Compare-and-set | `compareAndSet` | Writes new value if current value matches expected. |
| Compare-and-exchange | `compareAndExchange` | Attempts update and returns the observed witness value. |
| Weak compare-and-set | `weakCompareAndSetPlain`, `weakCompareAndSetAcquire`, `weakCompareAndSetRelease` | CAS that can fail spuriously, with specified memory effects. |
| Get-and-set | `getAndSet` | Swaps value and returns old value. |
| Get-and-add | `getAndAdd` | Atomically adds and returns old value. |
| Bitwise RMW | `getAndBitwiseOr`, `getAndBitwiseAnd`, `getAndBitwiseXor` | Performs atomic bitwise operations on supported types. |

Many RMW operations have `Acquire`, `Release`, or `Volatile` variants, such as `getAndAddAcquire`, `getAndAddRelease`, `compareAndExchangeAcquire`, and `compareAndExchangeRelease`. An operation's memory effects must be chosen according to the algorithm's ordering requirements.

### 11.1 CAS on a Field with `VarHandle`

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class CasCounter {
    private int value;
    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup().findVarHandle(
                    CasCounter.class, "value", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    int increment() {
        int current;
        do {
            current = (int) VALUE.getVolatile(this);
        } while (!VALUE.compareAndSet(this, current, current + 1));
        return current + 1;
    }
}
```

`compareAndSet` provides volatile memory effects. The example uses `getVolatile` to read the initial value, then CAS to update. All concurrent accesses to this field should follow the same protocol; do not arbitrarily mix plain reads/writes with CAS/volatile accesses.

### 11.2 Compare-and-Exchange Loop

```java
int add(int delta) {
    int witness = (int) VALUE.getVolatile(this);
    for (;;) {
        int update = witness + delta;
        int observed = (int) VALUE.compareAndExchange(this, witness, update);
        if (observed == witness) {
            return update;
        }
        witness = observed;
    }
}
```

When compare-and-exchange fails, `observed` contains the actual value the operation saw. It can be used as the basis for the next attempt, though if the calculation requires other data, that data must be re-read under an appropriate protocol.

## 12. `VarHandle` Access Modes for a Single Location

`VarHandle` access mode names are exposed via signature-polymorphic methods. For a `value` field, common forms are:

| Memory effect | Read | Write |
|---|---|---|
| Plain | `get(receiver)` | `set(receiver, value)` |
| Opaque | `getOpaque(receiver)` | `setOpaque(receiver, value)` |
| Acquire/Release | `getAcquire(receiver)` | `setRelease(receiver, value)` |
| Volatile | `getVolatile(receiver)` | `setVolatile(receiver, value)` |

For array elements, pass the array and index as coordinates. For static fields, no receiver instance is needed. Use the exact data types and access mode signature supported by the handle.

Some access modes lack symmetric read/write pairs, especially RMW operations; consult the Javadoc of the exact JDK when selecting a specific method. Do not assume that merely having an Acquire/Release suffix means every operation carries identical semantics to a volatile pair.

## 13. Fences in `VarHandle`

### 13.1 What Is a Fence?

A fence places ordering constraints between memory operations within a thread. `VarHandle` provides static fences:

| Fence | General meaning |
|---|---|
| `VarHandle.acquireFence()` | Prevents accesses after the fence from being reordered before the fence. |
| `VarHandle.releaseFence()` | Prevents accesses before the fence from being reordered after the fence. |
| `VarHandle.fullFence()` | Strong ordering constraint in both directions. |
| `VarHandle.loadLoadFence()` | Ordering constraint between loads. |
| `VarHandle.storeStoreFence()` | Ordering constraint between stores. |

A fence is a low-level tool. It does not by itself create a complete data-sharing protocol, does not protect invariants, and does not replace a shared synchronization variable. To achieve inter-thread publication, combine fences with a proper state-passing mechanism and prove ordering under the JMM.

### 13.2 Do Not Use Fences as Arbitrary Bug Fixes

Adding `fullFence()` after seeing a race condition is not a verifiable solution without specifying which operations must be ordered and how another thread detects publication. In most application code, `volatile`, `synchronized`, atomic classes, `Lock`, or `BlockingQueue` are clearer and less error-prone.

Fences are usually useful when building concurrency libraries, runtimes, high-performance data structures, or thoroughly analyzed low-level protocols.

## 14. Comparing Atomic Classes, `VarHandle`, and `synchronized`

| Mechanism | Protection scope | Memory ordering | Usage complexity |
|---|---|---|---|
| `synchronized` | Can protect multiple fields and multiple steps in a critical section. | Monitor unlock/lock creates happens-before. | Usually easiest to read and prove. |
| `ReentrantLock` | Can protect multiple fields; supports multiple `Condition`s. | Lock/unlock have synchronized memory effects. | Must manage `unlock()` in `finally`. |
| Atomic classes | One primitive/reference or specific location. | Per each API's contract, usually volatile semantics for basic operations. | Simple when built-in operations meet needs. |
| `VarHandle` | Fields, array elements, and supported locations. | Can choose plain, opaque, acquire, release, volatile, and RMW modes. | Flexible, but requires clear understanding of the JMM and access types. |
| Custom CAS | Usually a single state word or immutable reference. | Depends on chosen access mode. | Hardest; must handle retries, ABA, progress, and visibility. |

### 14.1 When to Choose an Atomic Class

Choose `AtomicInteger`, `AtomicLong`, `AtomicReference`, or an equivalent class when the built-in API directly expresses the operation. This reduces low-level code and makes intent immediately clear to readers.

### 14.2 When to Choose `VarHandle`

`VarHandle` fits when you need:

- CAS or RMW directly on a field without wrapping every instance in a separate atomic object.
- Specific memory modes for publication or data structures.
- Accessing array elements with atomic access modes.
- Building concurrent libraries needing a more general API than atomic classes.

### 14.3 When to Choose `synchronized`/`Lock`

If an invariant involves multiple fields, has multiple business branches, or requires waiting on conditions, using a lock is usually clearer. CAS on a single state variable can become complex when coordinating multiple resources or rollbacks.

## 15. Lock-Free, Wait-Free, and Contention

### 15.1 CAS Does Not Mean Wait-Free

A CAS loop algorithm can retry indefinitely under bad contention conditions. To call an algorithm lock-free, you must prove that within a finite number of steps, at least one thread always makes progress. Wait-free is even stronger: every thread finishes within an upper-bounded number of steps.

Using a CAS primitive is not enough to prove these two properties. You must analyze the entire algorithm, retries, allocations, GC, callbacks, and dependent operations.

### 15.2 Contention Makes CAS Expensive

Multiple threads updating the same cache line can generate cache-coherence traffic. Failed CAS attempts also burn CPU without changing the value. A global counter using a single `AtomicLong` can become a hotspot at high thread counts.

Ways to reduce contention:

- Partition counters per thread or shard and aggregate when needed.
- Use `LongAdder` for cumulative metrics that do not require atomic snapshots.
- Reduce updates to the same state word via batching.
- Avoid a central CAS for every request if state can be distributed.
- Consider locks when contention is high and critical sections are short; a lock can be more efficient than spinning/retrying in some workloads.

### 15.3 Spin Loops and `Thread.onSpinWait`

A CAS loop can use `Thread.onSpinWait()` as a hint to the CPU/runtime while spinning:

```java
while (!state.compareAndSet(expected, update)) {
    Thread.onSpinWait();
}
```

This hint does not yield the thread in the sense of `sleep()` or `yield()`, does not guarantee performance gains on every platform, and cannot fix an algorithm suffering prolonged contention. If waiting is long, blocking primitives or proper backoff may outperform busy-spinning.

## 16. Common Mistakes When Using Memory Modes

| Mistake | Why it is wrong | Direction to fix |
|---|---|---|
| Using plain `get()`/`set()` to share a flag across threads | Creates no synchronization ordering/visibility. | Use `volatile` or a release/acquire protocol. |
| Using opaque to publish an object graph | Opaque creates no ordering with other fields. | Use release write and acquire read or `volatile`. |
| Thinking acquire/release makes operations atomic | They specify ordering; they do not turn multiple operations into a single transaction. | Use CAS/RMW or a lock for atomic updates. |
| Using `volatile count++` | Read-modify-write consists of multiple steps. | Use atomic increment or a lock. |
| Not retrying after CAS failure | Value may have changed; computed result is based on stale snapshot. | Re-read and recompute in a loop. |
| Using weak CAS once | Weak CAS can fail spuriously. | Retry or use strong `compareAndSet`. |
| Ignoring ABA | Value may return to expected after intermediate changes. | Use stamps/versions/marks if history matters. |
| Arbitrarily mixing plain accesses with volatile/CAS accesses | Memory ordering protocol becomes hard to prove. | Enforce a consistent access mode across all threads. |
| Callback in `updateAndGet` has side effects | Callback can be invoked multiple times. | Use a pure function and execute side effects separately. |
| CAS on one field while invariant spans multiple fields | Only one location is updated atomically. | Use a lock or CAS an immutable state object. |
| Adding fences without a protocol | Fences do not by themselves transmit signals or protect state. | Define publication/consumption relationships and use clear APIs. |

## 17. Diagnostics and Performance Measurement

### 17.1 Identify the Real Problem Before Optimizing

When a concurrent structure is slow or incorrect, distinguish:

- Data race or visibility bug.
- Lost update from a non-atomic read-modify-write operation.
- ABA causing CAS to accept a state that returned to an old value.
- High CAS retries due to contention.
- Lock contention or long critical-section duration.
- Allocation/GC from creating new objects on every retry.

A correct algorithm with too many retries is a performance issue; an algorithm that is fast in a single-threaded benchmark yet has a data race is a correctness issue. Measure and prove the two aspects separately.

### 17.2 Tools

- **JFR:** observe CPU samples, thread states, allocations, GC, and contention over time. Certain events or profilers can help spot spin/retry hot paths.
- **Thread dumps:** find `RUNNABLE`, `BLOCKED`, or threads waiting in locks/conditions; a dump is a snapshot, so compare multiple timestamps.
- **JMH:** benchmark atomic operations, CAS loops, and locks across varying thread contention levels; use warmup and forks.
- **JOL or appropriate profilers:** help inspect object layout / cache-line effects when investigating low-level data structures; this is specialized analysis, not the first step for every application.
- **Stress testing:** exercise many interleavings and check invariants; tools like `jcstress` can help for concurrency libraries. Do not substitute a passing test run for JMM proof.

### 17.3 Benchmarks Must Reflect Realistic Contention

When comparing `AtomicLong`, `LongAdder`, `VarHandle` CAS, and `synchronized`, measure across thread counts, update distributions, read/write ratios, and CPU quotas similar to production. A single-threaded benchmark usually fails to reveal contention cost. Conversely, an extreme artificial contention benchmark does not represent real workloads either.

## 18. Process for Choosing CAS and Memory Modes

1. Identify which state is shared and which invariants need protection.
2. Determine whether the operation is a single read/write, single-variable read-modify-write, or multi-field update.
3. If an existing atomic API fits the need, prefer using that API.
4. If `VarHandle` is needed, choose the right handle and coordinate types; verify the access mode is supported.
5. Pick the minimal sufficient memory mode: plain for externally synchronized accesses, opaque for single-variable coherence, acquire/release for one-way publication, volatile for stronger semantics.
6. If conditional updates are needed, use strong CAS or a CAS loop; use weak CAS only when spurious failures are handled.
7. Check for ABA if the algorithm depends on state history or node identity.
8. Evaluate contention and progress properties; avoid prolonged busy-spinning.
9. Benchmark with JMH and stress-test invariants across many interleavings.
10. Document the memory protocol in code comments / API contracts so maintainers know which access modes every thread must use.

## 19. Key Points to Remember

- CAS compares the current value with expected and atomically updates if matched.
- CAS provides atomicity for a single location; it does not automatically turn multiple fields into a transaction.
- A CAS loop must re-read and recompute after failure; contention can cause many retries.
- Strong CAS does not fail spuriously; weak CAS can fail spuriously and normally requires a retry loop.
- Compare-and-exchange returns the witness value, useful when an update fails and you need the observed value.
- ABA occurs when state changes A → B → A; stamps/versions/marks help distinguish state generations.
- Atomic classes are the simple choice when built-in operations fit; `LongAdder` optimizes statistical updates under contention, though `sum()` is not an atomic snapshot during active updates.
- `VarHandle` (since Java 9) enables accessing fields, static fields, arrays, and supported locations using multiple access modes.
- Plain adds no ordering; opaque guarantees coherence on the same variable; acquire/release establishes one-way ordering; volatile provides volatile memory effects.
- Acquire/release does not automatically make multi-step operations atomic; CAS/RMW or locks handle atomic updates.
- `VarHandle` provides RMW modes such as compare-and-set, compare-and-exchange, get-and-set, get-and-add, and bitwise operations; the mode suffix determines memory effects.
- Fences constrain ordering, yet do not by themselves establish a complete state-passing protocol.
- CAS does not mean an algorithm is lock-free or wait-free; progress must be proved for the entire algorithm.
- Choose access modes based on invariants and happens-before relationships; prefer higher-level APIs when they express the requirement cleanly.

When choosing CAS or `VarHandle`, start from the memory contract the program requires: which operations must be atomic, which data must be published, and which ordering reading threads need. Then select an API and access mode that are just strong enough, design retries/ABA explicitly, and measure under representative contention. This approach leverages atomic operations while keeping programs correct under the Java Memory Model.

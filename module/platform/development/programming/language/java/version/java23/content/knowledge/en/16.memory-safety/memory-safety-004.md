# Plain, Volatile, Acquire, and Release Access

The Java Memory Model (JMM) specifies when one thread is permitted to observe data written by another thread and which operations must be observed in a specific order. When multiple threads access the same variable, the outcome depends on the access type and the synchronization relationships between them.

Java provides several levels of memory ordering. Plain access (*plain*) has the weakest constraints; volatile access provides stronger ordering and visibility; acquire and release allow establishing a one-way data publication relationship. These modes are explicitly expressed through **VarHandle**, a stable API since Java 9 and still supported in JDK 27. This article references the Java Language Specification (JLS) and the Java SE 27 VarHandle API.

## 1. Why Care About Memory Ordering?

Within a single thread, Java statements are written in a specific order. However, the JIT compiler and CPU can optimize, cache values temporarily in registers, or reorder the execution of memory operations, as long as the result still conforms to the Java Memory Model.

If two threads access the same variable and at least one access is a write, those accesses conflict. When there is no happens-before relationship between them, the program has a data race. In that case, the reading thread can observe stale values or an update order different from what the code author expected.

Unsafe example:

~~~java
final class UnsafeSignal {
    int data;
    boolean ready;

    void publish() {
        data = 42;
        ready = true;
    }

    int read() {
        while (!ready) {
            // Wait for another thread to publish data
        }
        return data;
    }
}
~~~

If one thread calls publish() and another calls read(), both ready and data are accessed from multiple threads without synchronization. The JIT can optimize the loop in a way that prevents the reading thread from seeing changes to ready; reading data also has no guarantee of seeing the new value.

Adding Thread.sleep(), Thread.yield(), or a busy-wait loop does not create a synchronization relationship. Publishing data between threads requires a mechanism recognized by the JMM such as monitors, volatile, appropriate VarHandle operations, or concurrency APIs with explicit memory consistency contracts.

### Happens-Before

An operation x happens-before an operation y if the JMM guarantees x is visible to and ordered before y. This relationship is formed from:

- **Program order:** earlier operations in the same thread happen-before later operations.
- **Synchronizes-with:** for example, unlocking a monitor happens-before a subsequent lock on the same monitor; a volatile write happens-before a subsequent volatile read of the same variable; calling Thread.start() happens-before operations in the new thread.
- **Transitivity:** if x happens-before y, and y happens-before z, then x happens-before z.

~~~mermaid
flowchart LR
    A["Writing thread: data = 42"] --> B["Write publication flag"]
    B --> C["Reading thread: read flag"]
    C --> D["Read data"]
    B -. "Release / volatile" .-> C
~~~

A simple mental model: the writing thread prepares the data first, then emits a publication signal; the reading thread receives the signal via a matching operation, and only then reads the data. The strength of the synchronization signal determines whether preceding data operations are guaranteed to be visible.

## 2. Plain Access

Plain access is ordinary reading/writing of a field or array element without volatile, locks, or special memory ordering.

With VarHandle, the two corresponding access modes are:

- get(...): reads with the semantics of a variable declared non-volatile.
- set(...): writes with the semantics of a variable declared non-volatile and non-final.

Plain access still obeys program order within the same thread, but provides no ordering or visibility guarantees across threads. Thread A writing a plain variable does not automatically guarantee that thread B will see the new value.

~~~java
final class PlainCounter {
    int value;

    void increment() {
        value++;
    }

    int get() {
        return value;
    }
}
~~~

If multiple threads call increment() concurrently, updates can be lost. The expression value++ consists of a read, an addition, and a write; it is not an atomic operation. Even if a single read or write is atomic, the overall read-modify-write sequence can still interleave with another thread.

### Atomicity of Plain Access

According to the VarHandle API, plain get and set are guaranteed to be bitwise atomic only for references and primitives of up to 32 bits. For long and double on 32-bit platforms, do not rely on the atomicity of plain access.

Stronger VarHandle read/write access modes (excluding get and set) provide atomic access for references and all primitive types when that access mode is supported. Even so, the atomicity of a single read/write does not automatically turn a multi-operation sequence into a transaction.

Plain access is appropriate when:

- The variable is used by only one thread.
- Another synchronization mechanism wraps all conflicting accesses.
- Only internal data manipulation is needed and the variable is not used as a signal to pass state between threads.

Do not use plain access as a completion flag, thread-stop flag, or object-publication signal without another synchronization relationship protecting it.

## 3. Volatile Access

A field declared volatile has synchronization semantics defined by the JMM. Writing to a volatile field synchronizes-with subsequent volatile reads of that same field in synchronization order. Therefore, operations prior to a volatile write can be published to threads performing the corresponding volatile read.

~~~java
final class VolatileSignal {
    private int data;
    private volatile boolean ready;

    void publish() {
        data = 42;
        ready = true;
    }

    int read() {
        while (!ready) {
            Thread.onSpinWait();
        }
        return data;
    }
}
~~~

In the example:

1. The writing thread updates data.
2. The writing thread sets ready = true.
3. The reading thread observes ready == true.
4. The volatile write to ready happens-before operations following the corresponding volatile read, so the reading thread sees data = 42.

This is a *one-shot publication* pattern. If the signal needs to be reset and reused across multiple rounds, an explicit state protocol must be designed to avoid a thread reading a signal from the previous or next round by mistake.

### What Does volatile Guarantee?

- **Visibility:** volatile writes are published to corresponding volatile reads.
- **Ordering:** operations before a volatile write are not observed as occurring after the publication point; operations after a volatile read are not observed as occurring before the signal reception point.
- **Access atomicity:** volatile reads and writes are atomic operations, including for long and double.
- **Total order:** volatile actions have a global synchronization order consistent with the program order of each thread.

### What Does volatile Not Guarantee?

volatile does not provide mutual exclusion and does not make multi-operation expressions atomic.

~~~java
final class VolatileCounter {
    private volatile int count;

    void increment() {
        count++; // Not atomic
    }

    int get() {
        return count;
    }
}
~~~

Two threads can read the same count value, both increment by one, and both write back the result, causing one increment to be lost. If a concurrent counter is needed, use AtomicInteger, LongAdder, or VarHandle atomic updates such as getAndAdd/compareAndSet depending on requirements.

## 4. VarHandle: Choosing Memory Semantics Per Access

VarHandle is a strongly typed reference to a variable or group of variables identified by coordinates, such as an instance field, static field, array element, or certain off-heap data regions. The API was standardized in Java 9 under JEP 193.

VarHandle provides different access modes for the same variable:

| Access Level | Read | Write | Key Properties |
|---|---|---|---|
| Plain | get | set | No ordering guarantee across threads |
| Opaque | getOpaque | setOpaque | Coherent for the same variable, but creates no ordering for other data |
| Acquire / Release | getAcquire | setRelease | Acquire read and release write create one-way ordering when paired properly |
| Volatile | getVolatile | setVolatile | Same semantics as volatile access; volatile actions have a total order |

opaque is a useful intermediate level in certain state protocols, but does not replace acquire/release when related data needs to be published.

### Creating a VarHandle for a Field

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class SharedState {
    int payload;
    int ready;

    static final VarHandle READY;

    static {
        try {
            READY = MethodHandles.lookup()
                    .findVarHandle(SharedState.class, "ready", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }
}
~~~

findVarHandle(...) creates a handle for an instance field; the first coordinate when calling an access mode will be the object containing the field. For static fields, use findStaticVarHandle(...). Access modes are invoked using signature-polymorphic calls, so argument types and return types at the call site must match the types described by the handle.

VarHandle checks access permissions when created. If a handle points to a non-public field, it should not be passed to untrusted code if access to that field is not permitted.

## 5. Acquire and Release: One-Way Data Publication

Acquire and release allow synchronization without imposing a strong total order like volatile across all operations.

- **Release write (setRelease):** ensures loads and stores preceding it are not reordered after this write.
- **Acquire read (getAcquire):** ensures loads and stores following it are not reordered before this read.
- When an acquire read observes a value written by a matching release write on the same variable, operations before the release are published to operations after the acquire.

You can think of release as the data publication point and acquire as the data reception point. Release places a boundary before the write; acquire places a boundary after the read.

### Example: Producer Publishing a Payload to a Consumer

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class Message {
    int payload;
    int ready;

    static final VarHandle READY;

    static {
        try {
            READY = MethodHandles.lookup()
                    .findVarHandle(Message.class, "ready", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    void publish(int value) {
        payload = value;
        READY.setRelease(this, 1);
    }

    int consume() {
        while ((int) READY.getAcquire(this) == 0) {
            Thread.onSpinWait();
        }
        return payload;
    }
}
~~~

This is a one-shot publication protocol:

1. The producer writes payload.
2. The producer calls setRelease on the ready field.
3. The consumer loops with getAcquire until it observes the published state.
4. After the acquire read reads the value 1 from the release write, the consumer reads payload and receives the value the producer wrote before the release.

In this protocol, payload is a plain field because its publication is protected by the release/acquire pair on ready. Crucial conditions are that the producer writes payload before the release, the consumer reads payload only after the acquire succeeds, and no other writer modifies payload while the consumer reads it.

Thread.onSpinWait() is merely a hint to the runtime/CPU inside a spin loop; it creates no memory ordering. The data visibility guarantee comes from the setRelease/getAcquire pair.

### Comparison with volatile

You could replace ready with a volatile int and use normal field assignment and reads. That approach is easy to understand and has stronger semantics. Use release/acquire when the protocol needs only one-way publication and the author clearly understands its limitations.

Acquire/release does not create a total order across all volatile-like operations throughout the entire program. Nor does it provide mutual exclusion. If multiple threads need to update a value concurrently, an atomic read-modify-write operation such as compare-and-set or a lock is required.

## 6. Mixing Access Modes Requires Extra Caution

An easy-to-miss point: **the VarHandle access mode determines the memory semantics of the access and overrides the semantics declared on the field**.

For example, if a field is declared volatile, but a VarHandle reads it using get(), that read still uses plain semantics. Conversely, an ordinary field can be accessed with getVolatile() to use volatile semantics.

~~~java
final class MixedAccess {
    volatile int state;

    static final VarHandle STATE;

    static {
        try {
            STATE = MethodHandles.lookup()
                    .findVarHandle(MixedAccess.class, "state", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    int plainRead() {
        return (int) STATE.get(this);          // Plain read
    }

    int volatileRead() {
        return (int) STATE.getVolatile(this);  // Volatile read
    }
}
~~~

In this example, plainRead() does not receive volatile ordering just because the field is declared volatile. If the same variable is accessed with multiple different modes, the entire protocol must be analyzed per access mode under the JMM; do not assume the volatile modifier automatically makes every VarHandle call volatile.

Good practice is to choose one consistent protocol for each shared variable. If switching between plain, acquire/release, and volatile is necessary, clearly document the writers, readers, synchronization variable, and required happens-before relationships.

## 7. When to Choose Each Level?

| Need | Suitable Choice |
|---|---|
| Single-threaded internal access or already lock-protected | Plain access |
| Publishing simple state between threads, needing easy-to-understand semantics | volatile or getVolatile/setVolatile |
| One-way payload publication, producer writes then consumer reads | setRelease + getAcquire |
| Tracking the same variable in coherent order without needing ordering with other data | Opaque access, if the protocol can be proven correct |
| Updating counters or state in read-modify-write style | AtomicInteger, AtomicLong, LongAdder, or VarHandle atomic update |
| Protecting invariants spanning multiple variables or multiple steps | synchronized, Lock, or high-level concurrency structures |

Do not choose acquire/release just because you think it is faster than volatile. Weaker synchronization increases the burden of proving protocol correctness. Without a clear reason to relax ordering, volatile or locks are usually easier to maintain.

## 8. Atomic Access Modes Are Different from Plain Read/Write

VarHandle also has atomic value-updating operations:

- compareAndSet(expected, newValue): updates if the current value equals the expected value.
- compareAndExchange(...): similar to CAS but returns the observed witness value.
- getAndSet(...): replaces the value and returns the old value.
- getAndAdd(...): adds to the value atomically.
- Acquire, Release, and Plain variants apply corresponding memory semantics to the update operation.

The CAS example below is a method of the `MixedAccess` class, using the `STATE` handle declared above:

~~~java
int incrementAtomically() {
    while (true) {
        int current = (int) STATE.getVolatile(this);
        int next = current + 1;

        if (STATE.compareAndSet(this, current, next)) {
            return next;
        }
    }
}
~~~

This is an atomic update loop. If another thread modifies state before CAS succeeds, the loop reads the new value again and retries. For numeric data types, if only atomic addition is needed, getAndAdd is usually more concise.

Do not confuse getAcquire with compareAndSet: acquire is only an ordered read; it does not update or lock the variable itself. Similarly, setRelease is an ordered write; it does not prevent other writers from overwriting the value.

## 9. Common Mistakes

- **Using a plain field as a flag between two threads:** provides no visibility or ordering guarantees. Use volatile, acquire/release, or another synchronization mechanism.
- **Thinking volatile makes count++ atomic:** volatile synchronizes only individual accesses, not making an entire read-modify-write a single operation.
- **Using acquire without a matching release:** acquire alone does not publish data from another thread.
- **Using release while the reader performs only a plain read:** plain read does not form an acquire pair to receive ordering from release.
- **Using acquire/release on two different variables:** the synchronization pair needs the same communicating variable and the proper reading of the published value.
- **Assuming sleep() or yield() creates visibility:** these methods have no synchronization semantics.
- **Mixing plain VarHandle access with volatile on the same field:** the access mode overrides the field's modifier; mixed access can produce unexpected results.
- **Assuming atomic read/write makes compound expressions atomic:** x = x + 1 still consists of multiple steps; use atomic updates or locks.
- **Using release/acquire to protect multi-field invariants:** this pair provides no mutual exclusion. An appropriate synchronization protocol or lock is needed.
- **Inferring performance purely from mode names:** actual cost depends on JVM, CPU, and workload; measure with proper benchmarks if performance is a requirement.

## 10. Memory Ordering Design Checklist

- [ ] Identify which variables are shared and which threads read/write them.
- [ ] Identify which operation serves as the data publication signal.
- [ ] Map out the required happens-before relationships between producer and consumer.
- [ ] Use plain access when there is a clear reason and no inter-thread synchronization is needed.
- [ ] Use volatile when simple visibility and ordering on the same variable are needed.
- [ ] Use release/acquire when a one-way protocol has been verified and the same synchronization variable is used on both sides.
- [ ] Use CAS or atomic updates for read-modify-write operations.
- [ ] Do not assume volatile protects multiple variables or multiple operations as a transaction.
- [ ] Do not mix access modes without analyzing the semantics of each access.
- [ ] Test the protocol with multiple threads; do not use a test that passes reliably on one machine as sole proof of correctness.

## References

- [Java Language Specification, Java SE 27 — Chapter 17: Threads and Locks](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-17.html)
- [VarHandle — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html)
- [MethodHandles.Lookup — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html)
- [JEP 193 — Variable Handles](https://openjdk.org/jeps/193)
- [java.util.concurrent package — Java SE 27 API, Memory Consistency Properties](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/package-summary.html)

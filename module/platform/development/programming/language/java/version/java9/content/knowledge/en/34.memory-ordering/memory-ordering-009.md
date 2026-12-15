# Proper Boundaries When Mixing VarHandle Access Modes

## Objectives

Within the **Memory Ordering** topic, an important issue is how threads use multiple access modes on the same variable. Java 9 introduced **VarHandle** with plain, opaque, acquire, release, volatile modes, and atomic read-modify-write operations. The fact that a `VarHandle` supports multiple modes does not mean modes can be substituted for one another while keeping the same synchronization guarantees.

Each access mode invocation carries its own contract for atomicity, visibility, and ordering. A `VarHandle` does not have a fixed memory mode for its entire lifetime; when different threads or components use different modes on the same variable, the program must ensure those operations form a consistent protocol. A stronger operation on one side does not automatically upgrade plain or opaque operations on the other side.

This article explains how to mix modes safely, release/acquire and volatile pairs, limits of opaque/plain, compare-and-set variants, and how to verify a concurrent protocol.

## 1. Access Modes Are Bound to Each Individual Operation

A **VarHandle** is a reference to a variable. It does not have a fixed memory mode for its entire lifecycle. The same handle can be invoked with different access modes if those modes are supported.

For example, a handle can be used as follows:

```java
int value = (int) HANDLE.get(box);             // plain read
HANDLE.setRelease(box, 1);                     // release write
int state = (int) HANDLE.getAcquire(box);      // acquire read
boolean changed = HANDLE.compareAndSet(box, 1, 2); // volatile CAS
```

The calls use the same handle yet carry different guarantees. When reading concurrent code, analyze each read/write operation and the relationship between them; do not apply a blanket label like "this variable is volatile" to every call.

Main mode groups:

| Group | Representative Methods | Guarantee |
|---|---|---|
| Plain | `get()`, `set()` | Similar to ordinary field access; establishes no inter-thread synchronization |
| Opaque | `getOpaque()`, `setOpaque()` | Guarantees consistency and access order on the variable itself; does not order other variables |
| Acquire/release | `getAcquire()`, `setRelease()` | Acquire prevents later operations from moving before it; release prevents earlier operations from moving after it |
| Volatile | `getVolatile()`, `setVolatile()` | Volatile visibility and ordering semantics |
| Atomic read-modify-write | `compareAndSet()`, `getAndAdd()` | Atomic update with corresponding volatile semantics |

A mode may not be supported for every variable type. Check with `isAccessModeSupported()` before building logic that depends on an optional mode.

## 2. Distinguishing Atomicity, Visibility, and Ordering

These three concepts address different problems:

- **Atomicity**: an operation is observed as an uninterrupted unit. For example, compare-and-set checks a value and updates it in one atomic operation.
- **Visibility**: one thread can see data written by another thread.
- **Ordering**: determines which operations are guaranteed to occur before or are prevented from moving across a synchronization point.

An atomic operation does not automatically make all related data visible. For instance, CAS on a status flag only atomizes flipping the flag; to publish a previously written payload, the reading side still needs an appropriate acquire operation.

Similarly, a volatile read does not turn all other plain reads into volatile reads. Guarantees are determined by the access mode actually invoked at each access point.

## 3. Release/Acquire Pairs for Publishing Data

A common pattern is writing data first, then publishing status with release; the reading thread waits on status with acquire and only then reads the data.

For example, an object holding a payload and a readiness flag:

```java
final class Message {
    int payload;
    int ready;
}
```

Creating a `VarHandle` for the flag:

```java
private static final VarHandle READY;

static {
    try {
        READY = MethodHandles.lookup()
                .findVarHandle(Message.class, "ready", int.class);
    } catch (ReflectiveOperationException exception) {
        throw new ExceptionInInitializerError(exception);
    }
}
```

Producer thread:

```java
message.payload = 42;
READY.setRelease(message, 1);
```

Consumer thread:

```java
while ((int) READY.getAcquire(message) == 0) {
    Thread.onSpinWait();
}
int value = message.payload;
```

If acquire reads the value published by the matching release, writes before the release are published to reads after the acquire. In this example, the consumer can read `payload` with plain access after observing the `ready` state via acquire.

The crucial requirement is that **both sides participate properly in the protocol**:

- The writer writes `payload` before the release call.
- The reader uses acquire on the same coordinating variable.
- The reader reads `payload` only after acquire observes the published state.
- No other writer modifies `payload` outside the protocol while the consumer reads.

This is a single-publication pattern. If `Message` is reused, the flag is reset, `payload` is written multiple times, or there are multiple producers/consumers, a dedicated state protocol must be designed to avoid reading the wrong generation of data or race conditions.

## 4. Mode Combinations That Do Not Produce the Desired Guarantees

Some pairs look similar on the surface yet fail to establish the same synchronization relationship:

| Writer | Reader | Conclusion |
|---|---|---|
| `setRelease()` | `getAcquire()` | Proper pair for publishing data when acquire observes the release value |
| `setVolatile()` | `getVolatile()` | Volatile pair with volatile guarantees |
| `setRelease()` | `get()` | Plain reader lacks acquire to receive publication guarantees |
| `set()` | `getAcquire()` | Plain writer does not establish a corresponding release |
| `setOpaque()` | `getOpaque()` | Consistent on the same variable, but does not publish ordering of payload in other variables |
| `setVolatile()` | `get()` | Plain read does not carry volatile read semantics |

Do not deduce that if one side uses a strong mode, the other side is automatically protected. For example, a release write does not turn a plain read into an acquire. Likewise, an acquire read cannot compensate for a writer that only uses a plain store.

If multiple components in an application access the same variable, explicitly document the mode used at each site and identify the operation pair creating the synchronization relationship. Avoid letting one component use volatile and another use plain while assuming the whole program shares the same guarantee.

## 5. Opaque Coordinates Only on the Same Variable

Opaque is stronger than plain in consistency for the same variable, yet weaker than acquire/release in ordering with respect to other variables.

Example:

```java
PAYLOAD.set(box, 42);
READY.setOpaque(box, 1);
```

On the reading side:

```java
if ((int) READY.getOpaque(box) == 1) {
    int value = (int) PAYLOAD.get(box);
}
```

Do not use this opaque pair as a payload publication protocol. Opaque gives accesses to `READY` proper ordering/coherence with respect to `READY` itself, but does not create the required ordering between `READY` and `PAYLOAD`.

When related data must be published, use release/acquire or volatile as required by the algorithm. Opaque is appropriate only when single-variable consistency is what is needed and synchronizing operations on other variables is unnecessary.

## 6. Volatile and Weaker Modes

Volatile provides stronger ordering guarantees than acquire/release and opaque. With `VarHandle`, you can use `setVolatile()` and `getVolatile()` to form a volatile access pair.

However, do not think that once a variable has been written with volatile, every subsequent access automatically has volatile semantics. If an access site calls `get()`, that is still plain access mode; if it calls `getOpaque()`, that is still opaque mode.

A protocol can intentionally combine strong and weak operations, but you must prove that every read/write path has the required relationship. Without a clear reason to weaken ordering, keeping the same mode pair is easier to read and verify.

When multiple components must interact through the same coordinating variable, a volatile pair is usually easier to understand. When performance or architecture calls for weaker ordering, use acquire/release after precisely identifying the publication relationships.

## 7. Atomic Read-Modify-Write Also Has Ordering Levels

`VarHandle` provides atomic operations and several ordering variants:

| Operation | Meaning |
|---|---|
| `compareAndSet()` | CAS with volatile semantics |
| `compareAndExchange()` | Conditional exchange with volatile semantics |
| `compareAndExchangeAcquire()` | Variant with acquire semantics |
| `compareAndExchangeRelease()` | Variant with release semantics |
| `weakCompareAndSetPlain()` | Weak CAS with plain semantics |
| `weakCompareAndSetAcquire()` | Weak CAS with acquire semantics |
| `weakCompareAndSetRelease()` | Weak CAS with release semantics |
| `getAndAdd()` | Atomic add with volatile semantics |
| `getAndAddAcquire()` | Atomic add with acquire semantics |
| `getAndAddRelease()` | Atomic add with release semantics |

The variant names indicate the operation's memory effect. Do not replace `compareAndSet()` with `weakCompareAndSetPlain()` simply because both return a boolean: weak CAS can fail spuriously and the plain variant provides no volatile ordering.

If using weak CAS, a retry loop is usually needed:

```java
int current;
do {
    current = (int) VALUE.getVolatile(box);
} while (!VALUE.weakCompareAndSetAcquire(
        box, current, current + 1));
```

The example above illustrates only the retry mechanism. A real algorithm must choose the right weak CAS variant and read access mode so the entire protocol has the necessary ordering. If weak CAS is not needed, `compareAndSet()` is usually easier to understand.

## 8. Do Not Arbitrarily Mix Modes in a Multi-Step Protocol

Suppose one thread writes two fields and then raises a flag:

```java
data.first = 10;
data.second = 20;
READY.setRelease(data, 1);
```

Another thread reads the two fields only after acquire observes the flag:

```java
if ((int) READY.getAcquire(data) == 1) {
    use(data.first, data.second);
}
```

This protocol has one clear publication point. Replacing either operation with plain or opaque in the wrong place can lose the guarantee.

Pay special attention to these scenarios:

- One thread writes with release, while multiple readers read the flag with plain.
- One reader uses acquire, while a writer updates the flag with plain.
- One thread resets the flag with a weak mode while a reader is still using the previous generation's protocol.
- A field is accessed via multiple `VarHandle`s or different APIs without unifying memory semantics.
- An atomic CAS is used to change state, but the payload is read before the necessary acquire occurs.

When designing, draw the explicit sequence: write data, publish state, observe state, read data. Mark the access mode at each step and identify exactly which operation establishes the relationship between the two threads.

## 9. Complete Java Example: Publishing Payload with Release/Acquire

The program below creates a producer and a consumer. The producer writes `payload` with plain access and then publishes the flag with `setRelease()`. The consumer waits via `getAcquire()` and then reads `payload`.

Create the file `VarHandleMixedAccessModesDemo.java`:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class VarHandleMixedAccessModesDemo {
    private static final class Message {
        int payload;
        int ready;
        int counter;
    }

    private static final VarHandle READY;
    private static final VarHandle COUNTER;

    static {
        try {
            MethodHandles.Lookup lookup = MethodHandles.lookup();
            READY = lookup.findVarHandle(Message.class, "ready", int.class);
            COUNTER = lookup.findVarHandle(Message.class, "counter", int.class);
        } catch (ReflectiveOperationException exception) {
            throw new ExceptionInInitializerError(exception);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        Message message = new Message();

        Thread consumer = new Thread(() -> {
            while ((int) READY.getAcquire(message) == 0) {
                Thread.onSpinWait();
            }
            System.out.println("payload after acquire: " + message.payload);
        });

        Thread producer = new Thread(() -> {
            message.payload = 42;
            READY.setRelease(message, 1);
        });

        consumer.start();
        producer.start();
        producer.join();
        consumer.join();

        int previous = (int) COUNTER.getAndAdd(message, 1);
        System.out.println("counter previous: " + previous);
        System.out.println("counter current: " + COUNTER.getVolatile(message));

        boolean transitioned = READY.compareAndSet(message, 1, 2);
        System.out.println("volatile CAS: " + transitioned);
        System.out.println("ready: " + READY.getVolatile(message));
    }
}
```

Compile and run on Java 17+:

```bash
javac --release 17 VarHandleMixedAccessModesDemo.java
java VarHandleMixedAccessModesDemo
```

Exact stdout:

```text
payload after acquire: 42
counter previous: 0
counter current: 1
volatile CAS: true
ready: 2
```

In this example:

1. `payload` is written using plain access.
2. `ready` is published using release.
3. The consumer reads `ready` using acquire before reading `payload`.
4. `counter` is atomically updated with get-and-add and read back with volatile.
5. compare-and-set transitions `ready` from `1` to `2` using an atomic operation with volatile semantics.

This example demonstrates a single-publication protocol. It does not prove that every way of mixing modes is safe; the correct outcome comes from the specific release/acquire relationship between producer and consumer.

## 10. Checklist for Reviewing a Mixed Access-Mode Design

Before accepting a design, answer these questions:

1. **What is the coordinating variable?** Identify the variable used to publish state or data.
2. **Who writes and who reads?** List all threads, including callbacks, executors, and library code that can access the variable.
3. **Which mode is called at each site?** Clearly distinguish plain, opaque, acquire, release, volatile, and atomic RMW.
4. **Which publication operation does the reader observe?** For release/acquire, verify whether acquire can read the value written by the corresponding release.
5. **Does any read path use a weaker mode?** A plain reader does not receive acquire guarantees just because another reader uses acquire.
6. **Is state reset or reused?** Consider multiple cycles, multiple producers, ABA, and payload overwrites.
7. **Is atomicity sufficient for the entire state?** CAS on one variable does not make multiple fields an atomic transaction.
8. **Can it be simplified with volatile or a lock?** Optimize ordering only after proving correctness and real benefit.

Use `isAccessModeSupported()` to check mode availability for a handle, keeping in mind that support does not prove the concurrent protocol is correct. Correctness comes from how operations link together under the Java Memory Model.

## 11. Common Pitfalls

1. **Assuming the same `VarHandle` has the same memory ordering everywhere**: ordering belongs to each invoked access mode.
2. **Writer using release while reader uses plain**: there is no matching acquire to receive publication guarantees.
3. **Writer using plain while reader uses acquire**: acquire cannot manufacture a release missing on the write side.
4. **Using opaque to publish payload in other variables**: opaque only guarantees ordering/coherence on the same variable, not required cross-variable ordering.
5. **Assuming one volatile access makes all other accesses volatile**: plain and opaque still carry their own semantics.
6. **Confusing atomicity with visibility**: an atomic CAS does not automatically publish auxiliary data without an appropriate ordering relationship.
7. **Treating weak CAS like ordinary CAS**: weak CAS can fail spuriously; retries and the right ordering variant are required.
8. **Mixing modes in multi-cycle protocols without considering resets**: stale state, new payloads, and ABA can cause readers to misinterpret data generations.
9. **Downgrading ordering based solely on benchmarks**: optimizing modes can break the protocol. Prove correctness first, then measure performance.
10. **Treating `isAccessModeSupported` as proof of thread safety**: the method only reports whether a mode is supported, not how it is used across threads.

## Conclusion

Multiple access modes can be used on the same `VarHandle`, yet each operation retains its own memory semantics. Plain creates no inter-thread synchronization; opaque coordinates only accesses to the same variable; acquire/release supports paired data publication; volatile provides stronger ordering; and atomic RMW operations have their own ordering variants.

When mixing modes, clearly identify writers, readers, coordinating variables, and data paths. Ensure every reader observes state through an appropriate mode before using the payload. If you cannot clearly explain the ordering relationships, choose a volatile protocol or a higher-level synchronization mechanism to reduce risk.
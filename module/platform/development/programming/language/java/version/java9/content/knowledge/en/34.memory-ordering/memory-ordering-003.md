# Pairing Acquire Reads with Release Writes

## 1. Goal of the Acquire/Release Pair

In a multithreaded program, one thread may prepare data and then notify another thread that the data is ready. Writing a status flag alone is not enough: the reading thread must also observe the flag with appropriate memory ordering so that the preceding data writes become visible.

Java 9 introduced `VarHandle` access modes into the Java platform. Two modes commonly paired for a data publication protocol are:

- `setRelease(value)`: writes a value with release semantics.
- `getAcquire()`: reads a value with acquire semantics.

This pair allows one thread to publish data via a release store and another thread to receive the signal via an acquire load. When an acquire read observes the value written by a matching release write on the same variable, operations before the release are ordered before operations after the acquire.

This establishes ordering between the two sides without requiring every access to participate in a total order like volatile accesses.

## 2. Release Store: Publishing Preceding Operations

A release store ensures that reads and writes appearing before the release write are not reordered after that write according to Java's memory semantics.

Example on the producer side:

~~~java
payload = 42;
READY.setRelease(1);
~~~

Meaning:

1. The producer writes data to `payload`.
2. The producer uses `setRelease` to publish the `READY` state.
3. A consumer can use an acquire read on the same `READY` variable to receive the signal.

Release does not synchronize the entire program and does not wait for the consumer. It only establishes ordering on the write side: operations before the release are kept before the publication operation.

## 3. Acquire Load: Receiving the Signal Before Reading Published Data

An acquire load ensures that reads and writes appearing after the acquire read are not reordered before that read according to Java's memory semantics.

Example on the consumer side:

~~~java
if ((int) READY.getAcquire() == 1) {
    use(payload);
}
~~~

When the acquire read observes the value `1` written by the producer via `setRelease(1)` on the same `READY` variable, the consumer has the ordering needed to read the data the producer wrote before the release.

Acquire does not automatically wait until the flag holds the desired value. `getAcquire()` reads once and returns the currently observed value. If waiting is needed, the program must loop on reads or use an appropriate waiting mechanism.

~~~java
while ((int) READY.getAcquire() == 0) {
    Thread.onSpinWait();
}
use(payload);
~~~

`Thread.onSpinWait()` is an optimization hint for spin loops, not a synchronization operation. It does not replace an acquire read and creates no ordering relationship.

## 4. Conditions for an Effective Acquire/Release Pair

Both sides must be paired properly:

1. The release write and acquire read must access the same synchronization variable.
2. The acquire read must observe the value published by the corresponding release write.
3. The data to be published must be written before the release.
4. The consumer must read the data after the acquire.

Correct example:

~~~java
payload = new Payload("ready");
READY.setRelease(1);

// Consumer thread:
if ((int) READY.getAcquire() == 1) {
    consume(payload);
}
~~~

In this example, `READY` is the signaling variable; `payload` is the published data. `payload` does not need to be `volatile` if the release/acquire protocol is designed properly.

If the acquire read still reads the old value, such as `0`, the consumer has not received the publication signal and must not assume the new data is ready. If acquire reads a value produced by a different write operation, it cannot automatically be assumed to pair with the release write the program intends to rely on.

Using a dedicated state variable, distinct state values, and a single-publication protocol helps prevent confusion across publication cycles. With multiple producers, buffer reuse, or states that can revert to old values (ABA), add a sequence number, CAS, or an appropriate synchronization protocol.

## 5. Release/Acquire Is Not Mutual Exclusion

A release/acquire pair establishes ordering for publishing and receiving data. It does not by itself provide:

- Mutual exclusion locks.
- Exclusive ownership of data.
- An atomic increment/decrement for a counter.
- A guarantee that all updates from multiple producers are preserved.
- A thread queue or wakeup mechanism.

If multiple threads concurrently update a variable, choose an appropriate atomic operation such as `compareAndSet`, `compareAndExchange`, `getAndAdd`, or use a lock/queue. Release/acquire only addresses ordering; it does not make a read-modify-write sequence atomic.

## 6. Comparing plain, opaque, acquire/release, and volatile

`VarHandle` access modes determine the memory semantics for each individual access:

| Mode | Read | Write | Characteristics |
|---|---|---|---|
| Plain | `get` | `set` | Ordinary access; creates no additional inter-thread ordering |
| Opaque | `getOpaque` | `setOpaque` | Consistent and coherently ordered on the same variable, but does not provide acquire/release ordering for other data |
| Acquire / Release | `getAcquire` | `setRelease` | Pairs read/write to order accesses around the signaling variable |
| Volatile | `getVolatile` | `setVolatile` | In addition to acquire/release properties, establishes a total order across volatile operations |

Acquire/release is often appropriate when publishing data under a clear protocol and a volatile total order is not needed. However, do not choose it solely on the assumption that it is always faster; performance depends on the JVM, CPU architecture, and workload.

### Opaque Does Not Replace Acquire/Release

Opaque access is useful when consistent access on the same variable is needed without ordering with respect to other data variables. If a consumer reads an opaque flag and then reads the payload, it must not deduce that the payload was published under an acquire/release protocol.

### Volatile Is Stronger in Overall Ordering

Volatile reads and writes establish a total order across volatile operations. Acquire/release only places ordering on the two sides of the corresponding pair. If a program needs a simple protocol with full volatile semantics, using `getVolatile`/`setVolatile` or an ordinary `volatile` field may be easier to understand.

### Access Mode Determines Actual Semantics

The memory semantics of the access mode override the semantics declared on the field. For example, a field declared `volatile` accessed via `VarHandle` mode `get` or `set` still uses the plain semantics of that mode. Do not assume a `volatile` declaration automatically upgrades every access mode to volatile.

Therefore, avoid arbitrarily mixing plain, opaque, acquire/release, and volatile on the same variable. If multiple modes must interact, explicitly specify the protocol and verify it against the Java Memory Model.

## 7. Runnable Java Example: Publishing Payload with setRelease/getAcquire

This example uses a static `int` as a status flag and an ordinary static `int` as the payload. The writer thread sets `payload` first and then publishes the flag with `setRelease`. The reader thread loops on `getAcquire` until it receives the flag, and only then reads `payload`.

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class AcquireReleasePublicationDemo {
    private static int payload;
    private static int ready;

    public static void main(String[] args) throws Exception {
        VarHandle readyHandle = MethodHandles.lookup().findStaticVarHandle(
                AcquireReleasePublicationDemo.class, "ready", int.class);

        Thread writer = new Thread(() -> {
            payload = 42;
            readyHandle.setRelease(1);
        });

        Thread reader = new Thread(() -> {
            long deadline = System.nanoTime() + 5_000_000_000L;
            int observed;
            while ((observed = (int) readyHandle.getAcquire()) == 0) {
                if (System.nanoTime() >= deadline) {
                    throw new IllegalStateException("publication timed out");
                }
                Thread.onSpinWait();
            }
            System.out.println("acquire observed ready = " + observed);
            System.out.println("payload after acquire = " + payload);
        });

        reader.start();
        writer.start();
        writer.join();
        reader.join();
        System.out.println("writer completed release store = 1");
    }
}
~~~

Save the source in `AcquireReleasePublicationDemo.java`, then compile and run with Java 9 or later:

~~~bash
javac --release 9 -Xlint:all AcquireReleasePublicationDemo.java
java AcquireReleasePublicationDemo
~~~

Output:

~~~text
acquire observed ready = 1
payload after acquire = 42
writer completed release store = 1
~~~

You can compile the same source with Java 17:

~~~bash
javac --release 17 -Xlint:all AcquireReleasePublicationDemo.java
java AcquireReleasePublicationDemo
~~~

The example uses one writer and one reader, and the flag transitions from `0` to `1` only once. The reader only reads `payload` after the acquire load observes `1`. The two `join()` calls in `main` merely wait for the two threads to finish; they do not replace the release/acquire pair that the reader uses before reading `payload`.

The spin loop includes a deadline so the example does not wait indefinitely if the protocol is modified incorrectly. In real applications, consider `LockSupport.park`, a condition, a queue, or an appropriate waiting mechanism if wait times may be long; continuous spinning can consume CPU.

## 8. Common Pitfalls

- **Writing payload after release:** the consumer may receive the signal before the payload is prepared. Write the data before the release store.
- **Reading payload before acquire:** data-receiving ordering has not yet been established at read time. Acquire before using the payload.
- **Using two different synchronization variables:** a release on flag A does not automatically pair with an acquire on flag B. Use the same variable for the signal.
- **Thinking `getAcquire` waits on its own:** it performs only a single read; a loop or waiting mechanism is needed if waiting for state.
- **Assuming any observed value is the intended release write:** it must be clear which publication the acquire reads, especially when flags are reused.
- **Using release/acquire instead of CAS:** this pair does not make a read-modify-write operation atomic.
- **Using opaque to publish payload:** opaque guarantees coherence on the variable but does not provide acquire/release ordering for the payload.
- **Mixing modes on the same variable without reason:** differing semantics can produce behavior that is difficult to analyze.
- **Assuming a `volatile` field makes every `VarHandle` access volatile:** the invoked access mode determines the operation's semantics.

## 9. Protocol Review Checklist

1. Which variable is the data publication signal?
2. Does the producer write the entire payload before `setRelease`?
3. Does the consumer use `getAcquire` on the exact same signaling variable?
4. Does the consumer read the payload only after the acquire observes the published value?
5. Are there multiple writers or multiple state-reuse cycles?
6. Is CAS/locking needed to protect concurrent updates?
7. Is acquire/release sufficient, or is a volatile total order needed?
8. Are plain/opaque/acquire/release/volatile being mixed on the same variable?
9. Does any spin loop have a deadline or an appropriate waiting mechanism?

## 10. References

- [VarHandle — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/lang/invoke/VarHandle.html)
- [VarHandle — Current Java SE API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html)
- [Java Language Specification — Threads and Locks](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html)
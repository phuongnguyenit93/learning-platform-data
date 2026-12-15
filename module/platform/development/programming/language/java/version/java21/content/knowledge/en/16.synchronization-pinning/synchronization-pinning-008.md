# Distinguishing JDK 21 Pinning Limitations from synchronized Improvements in JDK 24

Virtual threads were introduced in Java 21, but how the JVM handles monitors in `synchronized` was improved in JDK 24. Therefore, when analyzing carrier pinning, you must identify the **JDK running the application**, rather than looking only at the Java version the source code targets.

In JDK 21, a virtual thread can be pinned to its carrier when executing a blocking operation inside a `synchronized` block or method. Starting in JDK 24, JEP 491 allows virtual threads to unmount from their carrier even while holding a monitor. This improvement removes the monitor-induced pinning source, but does not eliminate lock contention and does not solve all pinning cases.

## 1. Why Must You Distinguish JDK Versions?

Java 21 was the first release to deliver Virtual Threads as a final feature (JEP 444). In this version, a virtual thread can normally unmount when waiting on JVM-supported blocking operations. However, if the blocking operation occurs inside a `synchronized` block or method, the virtual thread is pinned to its carrier.

JEP 491 was released in JDK 24. This JEP changed how the JVM manages monitors so virtual threads can unmount when blocked while holding a monitor. Source code using `synchronized` does not need to be rewritten just to receive this improvement; behavior depends on the actual running JDK runtime.

| Runtime | Blocking in `synchronized` | Potentially Blocking Native/Foreign Call |
|---|---|---|
| JDK 21 | Can pin the virtual thread to its carrier | Can pin the virtual thread to its carrier |
| JDK 22–23 | Still has the same monitor pinning limitation as JDK 21 | Can pin the virtual thread to its carrier |
| JDK 24 and later | Virtual thread can unmount when blocked even while holding a monitor | Can still pin the virtual thread to its carrier |

JEP 491 changes the JVM's execution mechanism; it does not change the synchronization semantics of `synchronized`: only one thread still owns the monitor at a time, and other threads must still wait.

## 2. Behavior on JDK 21: Blocking in synchronized Can Hold the Carrier

Example of a task loading data from an external service inside a `synchronized` region:

```java
final class ConfigService {
    private final Object lock = new Object();

    String refresh() {
        synchronized (lock) {
            // Assume this is a blocking I/O call.
            return fetchRemoteConfiguration();
        }
    }
}
```

When a virtual thread runs `refresh()` on JDK 21, it owns the `lock` monitor. If `fetchRemoteConfiguration()` waits on I/O while still inside the `synchronized` region, the virtual thread cannot unmount via the usual mechanism. The carrier running it is held for the entire blocking duration.

This can reduce scalability when many virtual threads perform similar tasks concurrently. The number of waiting virtual threads can grow while a portion of carriers is occupied by pinned tasks.

Entering `synchronized` by itself does not mean the carrier is immediately wasted. If the code block is short and has no blocking operations, the carrier is still executing useful work. The problem arises when a virtual thread blocks while in a pinned state.

## 3. Behavior from JDK 24: Unmounting While Holding a Monitor

JEP 491 changes how the JVM associates monitor ownership with virtual threads. When a virtual thread blocks inside `synchronized`, the JVM can unmount it from its carrier while preserving monitor ownership. The carrier is freed to run another virtual thread.

```text
JDK 21
Virtual thread V1 owns monitor
        |
        +-- calls blocking I/O in synchronized
        |
        v
V1 is pinned to carrier C1 while waiting
        |
        v
C1 cannot run another virtual thread yet

JDK 24+
Virtual thread V1 owns monitor
        |
        +-- calls blocking I/O in synchronized
        |
        v
V1 unmounts from carrier C1 while waiting
        |
        v
C1 can run another virtual thread
        |
        v
I/O completes, V1 is remounted and continues
```

The monitor still belongs to `V1` while `V1` is unmounted. Therefore, another thread wanting to enter the same critical section must still wait for `V1` to exit the monitor. JEP 491 frees the carrier during the wait; it does not allow multiple threads to enter the same `synchronized` region simultaneously.

## 4. What Improved and What Remains?

| Phenomenon | JDK 21 | JDK 24 and Later After JEP 491 |
|---|---|---|
| Virtual thread blocks inside `synchronized` | Can be pinned and hold carrier | Can unmount while still holding monitor |
| Multiple threads contending for the same monitor | Threads must wait for monitor | Still must wait for monitor; contention still exists |
| Long critical section | Makes other threads wait long; if blocking, can hold carrier | Still makes other threads wait long, though waiting threads' carriers can be freed |
| Blocking in native method/foreign function | Can pin carrier | Can still pin carrier |
| CPU-bound task | Occupies carrier while executing | Still requires CPU and carrier while executing |

Therefore, JDK 24 improves virtual thread scalability when blocking inside monitors. It does not make code inside the critical section run faster, does not reduce the number of lock contentions, and does not turn blocking operations into asynchronous operations.

## 5. Lock Contention Still Must Be Addressed

Suppose a virtual thread holds a monitor for 2 seconds to call a network service. On JDK 24, the carrier can be freed during the wait, but the monitor remains held. Other virtual threads needing the same monitor must still wait until the first task completes and releases the monitor.

This can create long queues and increase latency even though carrier pinning has been eliminated. If the I/O operation does not need to lie inside the critical section, separate the protected state update from the network call:

```java
final class ConfigService {
    private final Object lock = new Object();
    private Config current;

    void refresh() {
        Config loaded = fetchRemoteConfiguration();

        synchronized (lock) {
            current = loaded;
        }
    }
}
```

This example is only suitable if data can be loaded first and state updated atomically afterward. If business logic requires holding an invariant across the entire load operation, redesign synchronization carefully; do not move I/O outside the lock while ignoring data correctness.

## 6. Native Methods and Foreign Functions Remain Cases to Watch

JEP 491 focuses on monitor pinning. When a virtual thread is executing a native method or foreign function, the JVM may still be unable to unmount the virtual thread. If that native/foreign call blocks, the carrier may be held for the entire call duration.

```java
Thread worker = Thread.startVirtualThread(() -> {
    // Assume nativeLibraryCall() can block.
    nativeLibraryCall();
});
```

When integrating native libraries, drivers, or components that call code outside the JVM, check how the library performs I/O and blocking. When possible, prefer APIs that integrate well with the Java runtime or isolate potentially blocking native calls on separately managed platform threads.

Do not conclude that JDK 24 eliminated all carrier pinning. JEP 491's improvement removes the cause related to holding monitors in `synchronized`; other causes still need evaluation for the specific runtime and libraries.

## 7. Do You Need to Replace synchronized with ReentrantLock After Upgrading?

There is no need to replace `synchronized` solely to avoid monitor pinning when the application runs on JDK 24 or later. JEP 491 was designed to directly improve monitor behavior without requiring source code changes.

`ReentrantLock` remains useful when specific capabilities are needed, such as `tryLock()`, `lockInterruptibly()`, timed lock acquisition, or multiple `Condition`s. It does not automatically solve contention: other threads must still wait while the lock is held.

| Situation | Approach |
|---|---|
| Application runs JDK 21; blocking in `synchronized` causes significant pinning | Consider shortening the monitor region; if the lock must be held across blocking, evaluate `ReentrantLock` and synchronization semantics |
| Application runs JDK 24+, only concerned about monitor pinning | No need to change `synchronized` solely for pinning reasons; re-measure on the new runtime |
| High lock contention on any JDK | Shorten critical sections, reduce state sharing, or change synchronization design |
| Blocking occurs inside native/foreign calls | Inspect library/API and consider isolating the operation on platform threads |
| Need timeout or non-blocking lock attempt | Consider `ReentrantLock` for its lock-control API, not just because of virtual threads |

When using `ReentrantLock`, always call `unlock()` in `finally`. Changing locking primitives can affect fairness, ordering, reentrancy, and interaction with other synchronization components.

## 8. Diagnosing Accurately on Each Runtime

You must record the runtime version before analyzing pinning events. Compiling with `--release 21` only sets the target language/API level; it does not force the application to run on JVM 21. If bytecode is compiled with `--release 21` yet run on JDK 24, virtual thread behavior is determined by JDK 24.

Check the running runtime:

```bash
java -version
```

Record Java Flight Recorder to observe pinning in a representative workload:

```bash
java -XX:StartFlightRecording=filename=virtual-threads.jfr,settings=profile,dumponexit=true -jar app.jar
jfr print --events jdk.VirtualThreadPinned virtual-threads.jfr
```

When reading the results:

- On JDK 21, the `jdk.VirtualThreadPinned` event can help detect pinning occurrences related to `synchronized` and native/foreign calls.
- On JDK 24 and later, blocking in `synchronized` is no longer a pinning cause under the old mechanism; the event remains useful for investigating other pinning situations, such as native/foreign calls.
- Inspect stack traces, durations, and event configuration. Seeing no events does not prove the application has no contention or no blocking.
- Correlate pinning data with throughput, latency, CPU, and lock wait time to identify actual problems.

The `-Djdk.tracePinnedThreads` option was commonly used for diagnosis in JDK 21. Do not rely on this option as a general diagnostic tool for newer JDKs; prioritize JFR and documentation for the exact runtime version.

## 9. Evaluation Roadmap When Upgrading from JDK 21 to JDK 24+

1. Record the workload, throughput, p95/p99 latency, CPU, and concurrent task count on JDK 21.
2. Use JFR to identify whether pinning relates to `synchronized` or native/foreign calls.
3. Run the same workload on JDK 24+ with identical resource configuration and data.
4. Compare pinning event counts, lock wait times, throughput, and latency; confirm the improvements coming from the runtime.
5. If contention remains high, optimize critical sections or data design independently of JEP 491 having eliminated monitor pinning.
6. If native/foreign calls still hold carriers, evaluate libraries, alternative APIs, or ways to isolate the calls.

Do not perform a sweeping replacement of `synchronized` with `ReentrantLock` merely because of a JDK upgrade. Keep business-correct synchronization structures intact, then use measurements to identify where optimization is needed.

## 10. Compiling and Running

JEP 444 (Virtual Threads) became final in Java 21; JEP 491 (Synchronize Virtual Threads without Pinning) was integrated in JDK 24. Both are completed JVM features and do not require enabling Preview.

```bash
javac --release 21 -d out src/SynchronizedVirtualThreadDemo.java
java -cp out SynchronizedVirtualThreadDemo
```

To verify the effect of JEP 491, run the same bytecode on JDK 21 and JDK 24 or later, while confirming the runtime with `java -version`. Setting `--release 21` does not make a JDK 24 runtime revert to JDK 21's monitor pinning behavior.

## 11. References

- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491)
- [Java SE 21 API — Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html)
- [Java SE 21 API — ReentrantLock](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html)
- [Java SE 21 — Java Flight Recorder Event Reference](https://docs.oracle.com/en/java/javase/21/docs/specs/jfr/jfr-event-reference.html)

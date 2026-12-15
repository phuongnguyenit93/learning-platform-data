# Distinguishing GC region pinning from virtual-thread carrier pinning

In Java, two mechanisms are often both called *pinning*, yet they hold completely different things:

- **G1 region pinning** keeps a region of the Java heap at its current location so native code can continue using references to objects in that region. This is a garbage collector mechanism.
- **Virtual-thread carrier pinning** keeps a virtual thread bound to the platform thread running it, preventing the carrier from being released to run other virtual threads when an operation blocks. This is a thread scheduler mechanism.

Both mechanisms can occur at the same time in a JNI call, but they do not replace or automatically imply one another. G1 region pinning was introduced into G1 in Java 22 under JEP 423. For virtual threads, use the current status: JEP 491 eliminated pinning caused solely by `synchronized` as of JDK 24, though JDK 27 still notes native methods and foreign functions as cases that can pin the carrier.

## 1. G1 region pinning keeps objects in the Java heap

G1 divides the Java heap into fixed-size areas called *regions*. During garbage collection, G1 typically moves live objects out of selected regions to reclaim the old areas. This movement is called *evacuation*.

Some native code needs to hold a direct pointer to the data of a Java array for a short period. With JNI, the common mechanism is the `GetPrimitiveArrayCritical` and `ReleasePrimitiveArrayCritical` function pair. Between the two calls, native code may be using the addresses of array elements; the JVM must ensure those addresses do not change unexpectedly.

JEP 423 adds region pinning to G1 so that garbage collection does not have to be disabled during an entire JNI critical region. G1 can continue collecting other heap regions while keeping the region containing the object used by native code in its current position. After native code releases the reference, that region can be moved in a later collection cycle.

This does not mean the entire heap is pinned, nor does it mean G1 stops running. G1's unit of movement and reclamation is the region; if an object inside a region needs to stay in place, that region may temporarily not be evacuated.

## 2. JNI critical regions are the typical case

The C code below merely illustrates the mechanism G1 needs to support. It is an example for understanding existing JNI code, not a recommendation to use JNI for every new native integration:

```c
JNIEXPORT void JNICALL
Java_com_example_NativeOps_process(JNIEnv *env, jclass type, jintArray values) {
    jsize length = (*env)->GetArrayLength(env, values);
    jboolean is_copy = JNI_FALSE;
    jint *elements = (*env)->GetPrimitiveArrayCritical(
            env, values, &is_copy);

    if (elements == NULL) {
        return; // JVM already reported an error, such as out of memory
    }

    // Perform only short work on the acquired data region.
    for (jsize i = 0; i < length; i++) {
        elements[i] *= 2;
    }

    (*env)->ReleasePrimitiveArrayCritical(
            env, values, elements, 0);
}
```

In real code, ensure every path after acquiring the pointer calls the corresponding `ReleasePrimitiveArrayCritical` function. The critical region must be short; do not call other JNI functions or make system calls that may block waiting for another Java thread in this region. The JVM may return a copy instead of the direct address of the array, so native code must also obey the API contract.

G1 region pinning helps the collector continue working on other regions while the data region needs to stay in place. It does not relax the rules for using JNI critical regions.

## 3. Virtual-thread pinning holds the carrier thread

A virtual thread is scheduled by the JVM onto a platform thread, also known as a *carrier*. During blocking operations that can unmount, the JVM suspends the virtual thread and frees the carrier so the carrier can run another virtual thread.

If a virtual thread is pinned, the JVM cannot unmount it while blocking. The carrier remains held by that virtual thread. If many virtual threads frequently block while pinned, the number of available carriers can drop and application scalability can suffer.

According to the JDK 27 virtual threads documentation, a virtual thread is pinned when executing a native method or a foreign function. This includes native function calls via JNI and foreign function calls via the Foreign Function & Memory API (FFM).

### Important change since JDK 24

Before JDK 24, a virtual thread could be pinned when blocking inside a `synchronized` method or block. JEP 491, released in JDK 24, changed how the JVM manages monitors so virtual threads can unmount in these synchronization cases.

Therefore, on modern JDKs, you should not mechanically follow old advice to replace every `synchronized` with `ReentrantLock` just to avoid pinning. `synchronized` remains a valid synchronization mechanism. Find the actual cause of pinning through observational data; native methods and foreign functions remain cases that require attention. JFR can also record a blocking operation while a native or VM frame is still on the stack, such as waiting on a monitor in a call stack already pinned by a native frame.

## 4. How do the two types of pinning differ?

| Criterion | G1 region pinning | Virtual-thread carrier pinning |
| --- | --- | --- |
| What is held | Region containing an object in the Java heap | Virtual thread bound to a carrier platform thread |
| Managing component | G1 garbage collector | JVM virtual-thread scheduler/runtime |
| Purpose | Keep object address stable while native code is using it | Keep the native/foreign execution call stack on the carrier |
| Typical situation | JNI critical array access such as `GetPrimitiveArrayCritical` | Virtual thread calls a native method or foreign function |
| Main impact | A pinned region cannot be evacuated while held; may reduce reclamation of that region in the current cycle | Carrier is not released when the virtual thread blocks while pinned; may reduce capacity to serve other tasks |
| How to observe | GC log, e.g., `Evacuation Failure: Pinned` | JFR event `jdk.VirtualThreadPinned` |
| Scope | G1 collector mechanism | Virtual-thread scheduling mechanism, not specific to G1 |

G1 region pinning does not cause a virtual thread to automatically unmount from its carrier. Conversely, virtual-thread pinning does not mean a Java heap region is pinned by G1.

## 5. When can both mechanisms appear at the same time?

Suppose a virtual thread calls a JNI native method, and that native method acquires a pointer to a primitive array via `GetPrimitiveArrayCritical`:

1. The virtual thread enters the native method. While executing the native method, the virtual thread remains bound to its carrier platform thread.
2. The native method acquires the data address of the Java array via `GetPrimitiveArrayCritical`.
3. G1 must keep the object containing the data referenced by native code stable. G1 region pinning allows the collector to continue working on other areas while the region needing to stay fixed is preserved.
4. The native method calls `ReleasePrimitiveArrayCritical` and exits the call. The condition keeping the array address fixed is released; the virtual thread also leaves the native frame when returning to Java code.

In this situation, a heap region may be pinned and a virtual thread may be pinned to its carrier at the same time. The two states have separate lifecycles and diagnostics.

An FFM downcall can also pin a virtual thread's carrier because the virtual thread is executing a foreign function. However, calling a foreign function does not by itself mean G1 is pinning a Java heap region. G1 region pinning in JEP 423 focuses on protecting heap objects accessed by native code via JNI critical access.

## 6. Distinguishing them via logs and diagnostic tools

### Identifying G1 region pinning

Enable GC logging to view evacuation failures:

```bash
java -Xlog:gc -jar app.jar
```

A log line may contain:

```text
Evacuation Failure: Allocation/Pinned
```

Where:

- `Allocation` indicates G1 could not find enough destination regions to move objects.
- `Pinned` indicates G1 could not move an object kept at a fixed address for native code use, such as via `GetPrimitiveArrayCritical` or a similar JNI mechanism.

If G1 cannot move objects out of a region, that region is temporarily unavailable for allocation. G1 adds regions that hit evacuation failures to the candidate list to retry evacuation in later GCs. A log containing `Pinned` is a signal to investigate; by itself it does not prove the application has a bug or needs a collector change.

### Identifying virtual-thread carrier pinning

JDK Flight Recorder provides the `jdk.VirtualThreadPinned` event. This event is enabled by default with a 20 ms threshold; it records when a virtual thread is pinned long enough and provides information about the blocking operation and pinning reason.

Launch the application with a JFR recording:

```bash
java -XX:StartFlightRecording:dumponexit=true,filename=recording.jfr -jar app.jar
```

After the application exits, inspect the pinning events:

```bash
jfr print --events jdk.VirtualThreadPinned recording.jfr
```

The event may indicate a reason such as `Native or VM frame on stack`, which operation the virtual thread blocked on, and which carrier was held. If you need to diagnose pinning shorter than the default threshold, configure the JFR recording appropriately for the measurement environment.

### Quick comparison table

| Observation | Investigation direction |
| --- | --- |
| GC log has `Evacuation Failure: Pinned` | Check JNI critical access, array/string pointer hold duration, and release timing. |
| JFR has `jdk.VirtualThreadPinned` | Check stack trace, native methods, FFM downcalls, and blocking time inside native/foreign calls. |
| Both signs are present | Check whether a JNI critical call is both holding a heap object and running on a virtual thread. |
| Neither sign is present | Do not conclude pinning exists merely from seeing the application use JNI, FFM, or virtual threads. |

## 7. Remediation tailored to each type of pinning

### When a G1 region is pinned

- Keep JNI critical regions short and perform only necessary work on the acquired data region.
- Call `ReleasePrimitiveArrayCritical` or the corresponding release function properly on all paths.
- Do not perform I/O, wait on locks, or make arbitrary JNI calls inside a critical region.
- Use GC logs to determine the frequency of `Pinned` and see whether the region is successfully evacuated in a later cycle.
- Do not switch away from G1 or increase heap size based solely on a single log line; correlate with allocation rate, heap occupancy, and pause times.

### When a virtual thread is pinned to its carrier

- Identify which native method or foreign function is on the stack when the virtual thread blocks.
- Avoid letting long-running, blocking native calls execute on virtual threads if the design can be changed.
- If a native operation must block for a long time, consider executing it on a platform thread or dedicated executor so it does not hold a virtual-thread scheduler carrier.
- Keep `synchronized` for normal synchronization on JDK 24+; change locking mechanisms only for measured lock contention or performance reasons, not based on outdated pinning advice.
- Use JFR to identify call sites and frequency rather than guessing from the number of virtual threads.

## 8. Do these features still apply on modern JDKs?

| Feature | Status | Current notes |
| --- | --- | --- |
| G1 region pinning — JEP 423 | Implemented in Java 22 | A runtime improvement of G1, not a Java API to call or enable via preview. |
| Virtual-thread pinning | Runtime mechanism still exists | JDK 27 still notes native methods and foreign functions as carrier-pinning cases. |
| Monitor-related pinning in `synchronized` | Addressed since JDK 24 via JEP 491 | Do not mechanically apply old workarounds on JDK 24+. |
| `jdk.VirtualThreadPinned` JFR event | Present in modern JDKs | Used to diagnose carrier pinning, not GC region pinning. |

JEP 423 is a G1 optimization and is not a preview or incubator feature. JEP 491 is an official runtime change since JDK 24. According to JDK 27 documentation, virtual threads can still be pinned when running native methods or foreign functions; therefore, JEP 491 should not be understood as eliminating all kinds of carrier pinning.

## 9. Practical takeaway

When you see the word *pinning*, first ask what component is being held:

- If GC cannot move an object in the heap while native code holds its address, that is a G1 region pinning issue. Check GC logs and JNI critical region lifecycles.
- If a virtual thread cannot release its carrier while blocking because it is running native or foreign code, that is virtual-thread carrier pinning. Check the `jdk.VirtualThreadPinned` JFR event.

Diagnosing the right kind of pinning leads to the right remediation: one relates to G1's evacuation ability, while the other relates to freeing carriers for other virtual threads.

## 10. References

- [JEP 423: Region Pinning for G1](https://openjdk.org/jeps/423) — G1 improvement for JNI critical regions in Java 22.
- [JDK 22 Release Notes — Region Pinning for G1](https://www.oracle.com/java/technologies/javase/22-relnote-issues.html) — describes GC continuing to operate while keeping objects accessed by native code in their current location.
- [JDK 27 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html) — evacuation failure and the `Pinned` log reason.
- [JDK 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) — carriers, native/foreign function pinning, and the `jdk.VirtualThreadPinned` JFR event.
- [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — JDK 24 change for monitor-related pinning.
- [JNI Functions — GetPrimitiveArrayCritical / ReleasePrimitiveArrayCritical](https://docs.oracle.com/en/java/javase/17/docs/specs/jni/functions.html#getprimitivearraycritical-releaseprimitivearraycritical) — critical region contract and constraints.

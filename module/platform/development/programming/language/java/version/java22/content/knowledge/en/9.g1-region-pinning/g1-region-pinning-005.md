# Limitations of region pinning when pinned region count or pinning duration grows high

G1 Region Pinning enables G1 to continue running garbage collection (GC) while native code holds pointers to Java data through JNI critical regions. This mechanism reduces situations where GC has to wait for the entire critical region to finish. However, it does not make objects used by native code movable: G1 must still keep the object at a stable address and may have to delay reclaiming the region containing that object.

The feature was introduced in JDK 22 under JEP 423 and remains G1 behavior in JDK 27. It is an internal change in the garbage collector, not a new Java API, not preview or incubator, and does not need to be enabled with a separate flag. This lesson focuses on the limits when many regions are pinned simultaneously or critical regions live too long, how to recognize GC pressure, and how to design JNI to reduce pinning duration.

After this lesson, you will be able to:

- Explain why G1 still runs GC but cannot move objects whose pointers are held by native code.
- Distinguish the impact of the number of pinned regions from pinning duration.
- Recognize `Evacuation Failure: Pinned` in GC logs and understand the consequences for the heap.
- Design short, non-blocking JNI critical regions that always release pointers.
- Choose alternative data exchange approaches when native processing requires a long time or large data.

## 1. What problem does region pinning solve?

When native code needs direct access to elements of a Java primitive array, JNI provides the `GetPrimitiveArrayCritical` and `ReleasePrimitiveArrayCritical` function pair. After receiving the pointer, native code must use it within the critical region and return it to the JVM via the corresponding release function.

Before JDK 22, G1 could have to delay GC while a critical region held a pointer to the Java heap. If the critical region lasted long, other application threads could have to wait for GC. JEP 423 changes how G1 handles this: instead of needing to halt all GC activity during a critical region, G1 can pin the region containing the object used by native code and continue collecting other areas.

G1 divides the Java heap into regions. Regions are the collector's unit of memory allocation and reclamation. During GC, G1 typically moves live objects out of regions selected for reclamation and then reuses the old memory. A pinned object must keep its address because native code holds a pointer to it. If G1 cannot move all objects out of a region, G1 cannot yet reclaim that region in the current GC.

The point to remember is that GC can still run, but not every memory area can be moved or reclaimed immediately at that time. That is the core trade-off of region pinning.

## 2. How does the number of pinned regions affect the heap?

The impact depends on the number of distinct regions currently pinned, when GC occurs, and the amount of live data in each region. One pinned critical array can prevent the region containing it from being fully reclaimed. If many arrays are scattered across many regions and pinned at the same time, many regions may simultaneously fail to be reclaimed.

| Scenario | Possible impact |
|---|---|
| Only a few regions pinned briefly | G1 still collects other regions; affected memory is usually limited. |
| Many arrays across many regions pinned simultaneously | Many regions cannot be reclaimed immediately; heap available for allocation and evacuation drops. |
| One region has multiple objects held by native code | The region can only return to a fully reclaimable state after the associated pins are released and GC gets another chance to process it. |
| Pinned region count grows while the application allocates rapidly | Heap pressure increases; G1 may have to do more collection work to find enough free regions. |

The number of `GetPrimitiveArrayCritical` calls does not necessarily equal the number of pinned regions. Multiple arrays can reside in the same region, while a few different arrays can span multiple regions. Thus, heap pressure cannot be deduced merely by counting JNI calls. Data distribution in the heap and pointer release timing also matter.

JEP 423 notes the risk of heap exhaustion if an application pins too many regions simultaneously. When G1 cannot reclaim enough space, the application may face additional allocation pressure, back-to-back GCs, or a Full GC. Region pinning reduces GC blocking by critical regions, but it does not create additional heap capacity and does not eliminate physical memory limits.

## 3. Long pinning durations delay reclamation

When native code holds a pointer for a long time, the associated region must remain stable. During that time, G1 may encounter this region again across different GC cycles and fail to complete evacuation while the object remains pinned.

Common consequences:

- The region is not reclaimed even when most other data in it is no longer needed.
- G1 must retain the region or retry reclaiming it in later GCs.
- If many regions are held for a long time, the ability to find enough free regions drops and heap pressure increases.
- In severe cases, G1 may have to perform a Full GC; Full GC stops the application and can be very slow.

A region pinned briefly can be reclaimed in a subsequent GC after the pin is released. But if native code continues holding the pointer, placing the region in the collection candidate list does not mean G1 can move the object right away.

JDK 22 also improved how G1 handles regions that previously experienced evacuation failure: these regions can be returned as collection candidates in subsequent GCs rather than being kept until a later whole-heap analysis. This improvement reduces heap pressure from leftover failed-evacuation regions, but cannot resolve an active pin.

## 4. JNI example: holding a critical pointer longer than necessary

The code below illustrates a native method that only reads an `int[]`. The length is obtained before entering the critical region; after `GetPrimitiveArrayCritical`, native code only reads the data and calls the corresponding release function.

```c
#include <jni.h>

JNIEXPORT jlong JNICALL
Java_demo_NativeSum_sum(JNIEnv *env, jclass type, jintArray values) {
    jsize length = (*env)->GetArrayLength(env, values);

    jboolean is_copy = JNI_FALSE;
    jint *elements = (*env)->GetPrimitiveArrayCritical(
            env, values, &is_copy);

    if (elements == NULL) {
        // JVM may have set OutOfMemoryError; return immediately.
        return 0;
    }

    jlong total = 0;
    for (jsize i = 0; i < length; i++) {
        total += elements[i];
    }

    (*env)->ReleasePrimitiveArrayCritical(
            env, values, elements, JNI_ABORT);
    return total;
}
```

This is an example of a short, bounded processing section. `JNI_ABORT` is appropriate because native code only reads the array; if the JVM created a copy, changes on the copy will not be written back. If the JVM returned a direct pointer to the array, this release mode does not roll back original data because the example does not modify the data.

`is_copy` indicates whether the JVM returned a copy, but the program must not assume it always receives a direct pointer. JNI allows the JVM to make a copy if its internal data representation requires it. Both copy and pin cases must call the matching release function.

A problematic design is acquiring a pointer and then performing I/O, waiting for a lock, waiting for another thread, invoking a Java callback, or running an unbounded task before releasing. The longer the interval from `GetPrimitiveArrayCritical` to `ReleasePrimitiveArrayCritical`, the longer the region cannot be freed normally.

## 5. JNI critical region constraints remain intact

Region pinning does not change JNI rules. After calling `GetPrimitiveArrayCritical`, native code should not run for a long time before calling `ReleasePrimitiveArrayCritical`. Inside a critical region, native code must not call other JNI functions and must not make system calls that can cause the current thread to block waiting for another Java thread.

Things to avoid inside a critical region:

- Reading or writing files, sockets, or pipes.
- Waiting on condition variables, semaphores, monitors, or mutexes that may be held by another thread.
- Calling JNI to access fields, create objects, invoke methods, or call back into Java.
- Performing unbounded work or running an entire large pipeline while holding the pointer.
- Holding multiple critical pointers simultaneously unless truly necessary.

Prepare metadata, sizes, auxiliary buffers, and required resources before acquiring the pointer. Then perform only the short computation and release immediately. If waiting, system calls, or long work is needed, release the pointer before doing those operations.

An important detail: `GetPrimitiveArrayCritical` may return a copy instead of directly pinning the Java object. This does not waive the critical region rules; native code must still release properly and must not assume every call is zero-copy.

## 6. How does G1 report pinning pressure in GC logs?

The JDK 27 G1 tuning guide describes evacuation failures and the reasons that may be printed in GC logs when `-Xlog:gc` is enabled:

```text
Evacuation Failure: Pinned
```

A log line may record both `Allocation` and `Pinned`:

```text
[info][gc] GC(26) Pause Young (Normal) (G1 Evacuation Pause) \
    (Evacuation Failure: Allocation/Pinned) 2159M->402M(3000M) 6.108ms
```

The two reasons have different meanings:

| Reason | Meaning |
|---|---|
| `Allocation` | G1 could not find enough destination space to move objects. |
| `Pinned` | There is an object that cannot be moved because it is held fixed for native code use via `GetPrimitiveArrayCritical` or a similar JNI call. |

If G1 cannot move all objects out of a region, that region is temporarily unavailable for allocation. G1 places regions that hit evacuation failures into the collection set candidate list for subsequent GCs. If GC cannot reclaim the needed space, G1 may have to run a Full GC.

Note that a `Pinned` line is a clue for investigation, not proof by itself that all GC latency comes from JNI pinning. The log may simultaneously show `Allocation`, and the application may also face heap pressure from allocation rate, long-lived data, humongous objects, or other causes. Read the entire sequence of GC events and compare with native processing times.

## 7. Investigation workflow when suspecting pinning causes heap pressure

1. **Enable GC logging.** Run the application with `-Xlog:gc` in an environment with representative load to observe `Evacuation Failure: Pinned`, back-to-back GCs, and Full GCs.
2. **Correlate timestamps.** Compare GC timestamps with JNI operations using `GetPrimitiveArrayCritical`. Record the duration from pointer acquisition to release in the native library.
3. **Measure active critical sections.** Add metrics in native code for open pin count, average hold time, maximum hold time, and nested critical section count. GC logs do not replace application-level metrics.
4. **Inspect exit paths.** Confirm every success, error, and early-return branch calls the matching release function. One forgotten release branch can keep a region pinned longer than expected.
5. **Distinguish evacuation failure causes.** If logs show both `Allocation` and `Pinned`, check both destination space capacity and pinning; do not blame every issue on JNI.
6. **Retest after shortening critical regions.** Compare `Pinned` counts, GC times, post-GC heap occupancy, and throughput under the same load.

There is no standard Java API for an application to ask G1 to ignore an active pin or force-move an object whose pointer is held by native code. Therefore, the most valuable investigation step is usually measuring and fixing critical pointer lifetimes in the native library.

## 8. How to reduce impact when native processing needs significant time

| Need | Approach to consider |
|---|---|
| Quick processing of a small array | `GetPrimitiveArrayCritical` can work well if the critical region is short and JNI-compliant. |
| Only need a portion of an array | Use `Get<Type>ArrayRegion` to copy the needed part into a native buffer and process after the JNI call ends. |
| Large arrays or long-running algorithms | Copy data into a native buffer or split into chunks; avoid holding a Java pointer for the entire processing duration. |
| Large, repeated data exchange between Java and native | Consider direct `ByteBuffer` or native memory managed via the Foreign Function & Memory API (`MemorySegment`) if the application architecture fits. |
| Multiple nested critical pointers | Reduce the number of simultaneously held pointers and release in reverse order of acquisition. |

Copying data has memory and CPU costs, but in exchange the duration for which the Java heap must stay fixed can be much shorter. For long native algorithms, copying once and processing in a private buffer is often easier to control than pinning a Java array for the entire algorithm.

Direct buffers and native `MemorySegment`s reside outside the Java heap, so G1 does not need to move that native memory. However, they have their own lifecycles, access boundaries, and deallocation requirements. Switch to off-heap only when measurements show significant benefit and the application has clear memory ownership rules.

Increasing `-Xmx` can create extra headroom in some systems, but it does not free pinned regions. Changing `-XX:G1HeapRegionSize` is also not a default solution: changing region size affects all G1 behavior and requires benchmarking on a realistic workload. First shorten critical regions and confirm the root cause via logs.

## 9. Scope of applicability and status on modern JDKs

| Version | Status of G1 region pinning |
|---|---|
| JDK 21 and earlier | No region pinning mechanism under JEP 423; G1 could delay GC during JNI critical regions. |
| JDK 22 | JEP 423 integrated; G1 can continue GC while regions containing objects used by native code are pinned. |
| JDK 27 | Behavior still supported; current G1 docs describe `Evacuation Failure: Pinned` and how G1 retries reclaiming regions in subsequent GCs. |

JEP 423 applies to G1. You should not generalize this region pinning implementation detail as a universal guarantee for every garbage collector. G1 is the default collector in JDK 27, though applications can select a different collector; in that case, read the documentation for the chosen collector.

Region pinning is not an API for developers to call directly, has no separate toggle in Java code, and does not remove JNI critical section constraints. It is an internal mechanism helping G1 maintain better GC progress when native code needs to access the Java heap.

## 10. Conclusion

Region pinning allows G1 to continue collecting other heap areas while keeping the address of objects accessed by native code unchanged. Limits appear when many regions are pinned simultaneously or critical pointers are held too long: G1 cannot complete evacuation in the affected regions, memory available for allocation shrinks, and heap pressure can increase.

When investigating, look for `Evacuation Failure: Pinned` in `-Xlog:gc`, measure critical pointer hold times in the native library, and verify every branch calls the matching release. Keep critical regions short and non-blocking, or move data to native buffers/direct memory when work is long-running. JEP 423 is an official feature since Java 22 and remains useful on JDK 27, but does not replace the responsibility of managing JNI pointer lifetimes.

## References

- [JEP 423: Region Pinning for G1](https://openjdk.org/jeps/423)
- [Oracle JDK 22 Release Notes: Region Pinning for G1](https://www.oracle.com/java/technologies/javase/22-relnote-issues.html)
- [Oracle Java SE 27: Garbage-First (G1) Garbage Collector — Evacuation Failure](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html)
- [Oracle Java SE 27: Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html)
- [Oracle Java SE 27: JNI Functions — GetPrimitiveArrayCritical and ReleasePrimitiveArrayCritical](https://docs.oracle.com/en/java/javase/27/docs/specs/jni/functions.html)
- [OpenJDK review: Implementation details for JEP 423](https://mail-archive.com/serviceability-dev%40openjdk.org/msg09644.html)

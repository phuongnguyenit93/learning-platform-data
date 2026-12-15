# Impact on latency, throughput, and memory allocation behavior

G1 region pinning changes how the Garbage-First Garbage Collector (G1) handles Java objects currently accessed by native code inside JNI critical regions. Previously, G1 could have to delay garbage collection (GC) until a critical region ended to avoid moving objects whose pointers were held by native code. Since JDK 22, G1 can continue collecting other heap regions while keeping pinned objects in place.

The practical impact shows up in three areas: GC is less delayed by native code, memory reclamation in a single GC can decrease when regions are pinned, and regions that fail to evacuate can temporarily be unavailable for allocation. Therefore, pinning can improve latency in some workloads, but it does not guarantee higher throughput or lower GC time for every application.

JEP 423 was introduced in JDK 22 and is a G1 implementation change, not a preview or incubator API. Oracle JDK 27 G1 documentation still describes `Evacuation Failure: Pinned` when G1 cannot move an object pinned via `GetPrimitiveArrayCritical()` or a similar JNI call. JDK 27 also makes G1 the default collector in all environments; applications can still select another collector via JVM configuration. This mechanism remains useful on modern JDKs when applications use G1 and JNI.

## 1. What does G1 region pinning change?

G1 divides the heap into regions. During a collection, G1 selects a collection set and moves live objects out of the regions to be reclaimed. After evacuation succeeds, the source regions can be returned to the allocator.

JNI critical APIs such as `GetPrimitiveArrayCritical()` allow native code to access primitive array data. If the JVM provides a direct pointer to data in the Java heap, the object must stay in place for as long as native code uses the pointer. If GC moves the object, the native pointer may point to the old address and become invalid.

Region pinning allows G1 to keep objects accessed by native code in place while continuing GC on unaffected regions. If G1 cannot move all objects out of a region because a pinned object is present, that region may not be reclaimed in the current GC.

`GetPrimitiveArrayCritical()` does not always return a direct pointer to the array in the heap; the JVM may return a copy. Therefore, not every call necessarily results in a pinned heap object. When a copy is returned, native code operates on the copy and must call the corresponding release function according to the JNI contract.

## 2. Impact on latency

Before region pinning, a long critical region could prevent G1 from running GC during that time. If the application kept allocating objects while GC was delayed, the heap remained under pressure. When GC was allowed to run again, the amount of collection work could be larger, and the application could face allocation stalls if not enough free memory remained.

With region pinning, G1 can start or continue a GC cycle while native code still holds pointers. Unpinned regions can still be evacuated. As a result, GC timing no longer depends entirely on when the critical region ends; this eliminates one source of GC delays in applications using JNI.

However, region pinning does not make G1 a real-time collector and does not eliminate stop-the-world pauses. G1 still has application pauses to process the collection set. If a region with a pinned object cannot be evacuated, GC can hit an evacuation failure and must leave that region for a subsequent collection.

The impact on latency depends on the workload:

- Beneficial when native critical regions previously lasted a long time and the application continued allocating during that period.
- Minimal difference if critical regions are already very short, GC rarely needs to run during that window, or `GetPrimitiveArrayCritical()` frequently returns a copy.
- Potentially detrimental later if many regions are held for a long time, reducing reclaimable heap and creating additional allocation pressure.

You should not assume pause times will certainly decrease simply because region pinning is enabled or because you upgraded to a JDK that has it. Compare pause times and allocation stall times on a realistic workload.

## 3. Impact on throughput

Throughput is the amount of work an application completes per unit of time, such as requests per second or records processed per second.

Region pinning can improve throughput in workloads previously hurt by GC waiting on JNI critical regions. When G1 continues collecting other regions, the application is less likely to accumulate allocation pressure simply because native code holds a pointer.

On the other hand, pinned objects still occupy heap space and cannot be moved while pinned. If many objects or regions are pinned for extended periods:

- G1 may reclaim less memory in a single GC.
- Some regions may have to wait for the next evacuation before being reused.
- G1 may need to perform additional collection work to recover memory.
- When the heap nears capacity, the application may have to wait for GC or fall back to a Full GC.

G1 itself balances latency and throughput. G1 uses processor resources for GC work to keep pauses relatively short; compared with a collector optimized for maximum throughput, GC overhead may reduce some CPU available to the application. Region pinning removes one cause of GC delays, but does not remove GC overhead or the limits caused by pinned regions.

| Scenario | Possible impact |
|---|---|
| Short critical regions, few pins | Hardly any noticeable effect; G1 can continue GC if needed |
| Long critical regions, but few pinned regions | Reduces GC waiting on native code, though objects still occupy memory |
| Many regions pinned simultaneously | Fewer regions reclaimed in a single GC; heap pressure rises |
| Native code holds pointer while waiting on I/O or another thread | Prolonged pinning, increasing evacuation failure risk and reducing allocation capacity |

There is no fixed throughput percentage gain that applies to every application. Results depend on allocation rate, critical region hold time, number of pinned objects, heap size, object graph connectivity, and GC CPU load.

## 4. Impact on memory allocation behavior

The key thing to observe is that a region with a pinned object may not be returned to the allocator immediately during that GC.

When G1 cannot move all objects out of a region, that region becomes temporarily unavailable for allocation. G1 places regions that suffered evacuation failures into the collection-set candidates group to retry evacuation in subsequent GCs.

This creates several consequences:

1. **Fewer free regions in the short term:** the application cannot immediately use regions that failed to evacuate.
2. **Allocation can still continue in other regions:** pinning does not lock the entire heap. G1 can still allocate from the remaining free regions.
3. **Allocation pressure rises if pinning is prolonged:** if the application allocates rapidly while many regions cannot yet be reused, the number of free regions drops.
4. **May lead to Full GC:** if GC cannot reclaim enough memory, G1 may have to run a Full GC to compact the heap. A Full GC can cause significantly longer pauses.

Distinguish the two reasons in the logs:

- `Pinned`: G1 could not move an object because it is pinned for safe use by native code.
- `Allocation`: G1 could not find enough destination space to move objects.

A single GC may record one or both reasons. Do not treat every evacuation failure as a JNI bug; read the exact reason in the log.

## 5. Example of a workload that can be affected

Suppose an image-processing application receives a `byte[]` array, then passes the data to a native library to decode or transform the image.

General processing flow:

```mermaid
flowchart TD
    A["Java allocates byte[] containing image data"] --> B["JNI calls GetPrimitiveArrayCritical"]
    B --> C{"Does JVM return a direct pointer?"}
    C -->|"Yes"| D["Object is kept in place within its region"]
    C -->|"Returns a copy"| E["Native code operates on the copy"]
    D --> F["Native processes the data"]
    E --> F
    F --> G["ReleasePrimitiveArrayCritical"]
    G --> H["Critical region ends"]
    H --> I["Pinned region can be evacuated in a later GC"]
```

If native processing finishes quickly, the pin duration is short and the impact on heap reclamation can be small. If native code holds the pointer while waiting on I/O, waiting for a lock, or waiting for another Java thread, the region can be held for a long time. This is a pattern to avoid because critical regions are designed for short, bounded access.

Native code should follow a minimal pattern like:

```c
#include <jni.h>
#include <stddef.h>

jsize length = (*env)->GetArrayLength(env, array);
jbyte *data = (*env)->GetPrimitiveArrayCritical(env, array, NULL);
if (data == NULL) {
    return; // The JVM may have a pending exception.
}

/* Perform only short native processing, non-blocking and with no arbitrary JNI calls. */
int status = processImageData(data, (size_t) length);

(*env)->ReleasePrimitiveArrayCritical(env, array, data, 0);
if (status != 0) {
    /* Handle errors after leaving the critical region. */
}
```

This snippet only illustrates the critical region lifecycle. Real native code must handle errors thoroughly and always call the corresponding release function after acquiring a pointer. Do not retain the pointer for use after release.

## 6. JNI rules that must still be observed

Region pinning changes how G1 coordinates with native code; it does not relax the contract of the JNI critical APIs.

Between `GetPrimitiveArrayCritical()` and `ReleasePrimitiveArrayCritical()`:

- Keep the critical region as short as possible.
- Do not call arbitrary JNI functions.
- Do not perform operations that may block, especially waiting on another Java thread.
- Do not retain or use the pointer after release.
- Always call the corresponding release function when done accessing, even if native processing encounters an error.
- Do not assume the JVM always returns a direct pointer; it may return a copy.

If a native library needs long processing, I/O waits, or coordination across threads, design it to copy data into its own native memory and exit the critical region early. Copying has CPU and memory costs, but it can reduce how long pointers to the heap are held and give G1 more opportunities to reclaim regions.

## 7. How to observe in GC logs

On modern JDKs, use Unified Logging to observe GC:

```bash
java -Xlog:gc -jar app.jar
```

When G1 cannot move a pinned object, the log may record the `Pinned` reason under `Evacuation Failure`. A single GC may show `Allocation/Pinned` if both issues occur.

Example of the log text to look for:

```text
Pause Young ... (Evacuation Failure: Pinned)
```

More detailed logging can be enabled when investigating GC phases:

```bash
java -Xlog:gc,gc+phases=debug -jar app.jar
```

When analyzing, cross-reference the following metrics:

| Metric | Question to answer |
|---|---|
| Count of `Evacuation Failure: Pinned` | Does pinning occur frequently or only occasionally? |
| p50/p95/p99 pause times | Does GC latency change under load? |
| Post-GC heap occupancy | Does GC reclaim enough memory or does heap usage keep growing? |
| Allocation rate | How fast does the application allocate while native code is running? |
| Full GC count | Is there severe exhaustion of reclaimable space? |
| Application throughput | How do requests/records completed per second change? |
| JNI critical region hold time | Is native code holding pointers longer than necessary? |

A `Pinned` message is a signal to investigate JNI call paths; by itself it does not prove a bug or indicate the exact percentage of performance lost. Examine it alongside allocation rate, heap occupancy, and native pointer hold duration.

## 8. How to reduce the impact of pinning

Prioritize controlling the critical region lifecycle in native code:

1. **Shorten pointer hold time.** Acquire the pointer right before the required processing and release immediately afterward.
2. **Do not block in a critical region.** Do not wait on I/O, locks, or another Java thread during this interval.
3. **Consider copying to native memory.** For long tasks, copying costs extra memory and CPU, but reduces how long the Java heap is pinned.
4. **Reduce unnecessary allocations.** Reducing temporary objects created while native workloads run helps preserve heap headroom.
5. **Measure heap and GC under realistic load.** Evaluate pause times, pinned evacuation failure counts, Full GCs, and throughput.
6. **Keep G1 tuning aligned with application goals.** By default, G1 aims to balance relatively short pauses and throughput; pause target or heap size changes should be based on data.

There is no universal JVM flag to make every critical region non-pinning or guarantee G1 can always reclaim pinned regions. Start with pointer hold duration and application allocation patterns before adjusting GC configuration.

## 9. When do you need to care about G1 region pinning?

This mechanism is notable if the application:

- Uses G1 and has JNI native libraries accessing primitive arrays via critical APIs.
- Processes images, audio, data compression, or performs native computations on Java arrays.
- Has a high allocation rate while native code holds pointers.
- Records `Evacuation Failure: Pinned` in GC logs.
- Experiences unusual pauses or Full GCs in workloads combining Java and native code.

If the application does not use JNI critical APIs or has no pinned heap objects, the direct impact of this mechanism is usually negligible. G1 continues operating according to its normal evacuation model and pause-time goal.

## Conclusion

G1 region pinning allows G1 to continue collecting unaffected regions while native code holds pointers to Java objects. This can reduce GC delays and improve latency in workloads using JNI critical regions.

In return, pinned objects cannot move during access. If G1 cannot evacuate an entire region, that region is temporarily unusable for allocation and is retried in subsequent GCs. Prolonged pinning or pinning across many regions can reduce heap reclamation, increase allocation pressure, and ultimately affect throughput.

Effective operation requires keeping JNI critical regions short, non-blocking, releasing pointers promptly, and monitoring `Evacuation Failure: Pinned` with Unified Logging. JEP 423 is a G1 feature released in JDK 22 and still documented in Oracle JDK 27; no preview or incubator feature needs to be enabled.

## References

- [JEP 423: Region Pinning for G1](https://openjdk.org/jeps/423)
- [Oracle JDK 22 Release Notes — Region Pinning for G1](https://www.oracle.com/java/technologies/javase/22all-relnotes.html)
- [Oracle JDK 27 Release Notes — G1 Default in All Environments](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
- [Oracle Java 27 — Garbage-First (G1) Garbage Collector, Evacuation Failure](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html)
- [Oracle Java 27 — Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html)
- [Java SE 27 — JNI Functions](https://docs.oracle.com/en/java/javase/27/docs/specs/jni/functions.html)

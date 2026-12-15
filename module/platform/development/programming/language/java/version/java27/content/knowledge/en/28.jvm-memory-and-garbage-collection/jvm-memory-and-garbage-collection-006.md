# GC principles, pause time, throughput, and allocation rate in Java 27

In Java applications, we do not manually free memory for individual objects as in some manual memory-management languages. The **Garbage Collector (GC)** in the JVM determines which objects are no longer needed and reclaims space for future allocations. In return, the program incurs costs for tracing live objects, moving or reclaiming objects, **pauses**, and GC activity running **concurrently** with the application.

For Java 27, three metrics typically govern practical performance:

- **Pause time**: intervals during which the JVM pauses application execution to perform *stop-the-world* GC work.
- **Throughput**: how much useful work the application accomplishes; in GC tuning documentation, often expressed as the percentage of time the application is **not paused by GC**.
- **Allocation rate**: the speed at which the application allocates new objects, typically measured in MiB/s or bytes/second; this is the source of collection pressure, **not** the net heap growth in bytes.

This lesson belongs to the **JVM, memory, and garbage collection** chapter and uses concepts and tools applicable in **Java 27**, including **G1** (the default HotSpot GC in all environments since JDK 27), **Parallel GC**, **Serial GC**, current **ZGC**, unified logging `-Xlog`, Java Flight Recorder (JFR), and memory management APIs. Obsolete GC flags or assumptions about removed collectors are avoided.

> **Learning objective:** after this lesson, you will be able to distinguish a "full heap" from a "high allocation rate," understand how GC pauses differ from request latency, read GC telemetry yourself, and choose appropriate improvements before changing JVM settings.

## 1. What does GC do and not do?

GC manages the lifecycle of **Java memory allocated for objects**. In HotSpot, core responsibilities include:

1. Allocating heap memory when the application creates objects.
2. Identifying objects that remain **reachable** from reference roots.
3. Reclaiming memory of unreachable objects, depending on collector and GC cycle.
4. In some collectors, moving (*evacuating*) live objects to compact free space and reduce fragmentation.
5. Adjusting committed heap regions and managing generations/regions based on policy, load, and collector.

This does NOT mean:

- **Calling `close()` on external resources.** Sockets, files, database connections, and direct/native resources must be closed per API contracts, e.g., `try-with-resources`.
- **Guaranteeing immediate reclamation when a variable leaves scope.** The JVM chooses when GC runs.
- **Eliminating all memory leaks.** If objects stay reachable via caches, listeners, or unbounded collections, GC cannot know business logic no longer needs them.
- **Preventing all `OutOfMemoryError`s.** Heap, metaspace, direct memory, native memory, or process/container limits can still be exhausted.
- **Ensuring requests never pause.** Some collection phases must pause the application.

### 1.1. Reachability instead of "reference counting"

Simple mental model:

```text
GC roots
  │
  ├── thread stacks / live references
  ├── active static / class loader references
  ├── JNI handles and JVM-managed roots
  ▼
Object A ───> Object B ───> Object C
  │
  └───────> Object D

Object X ───> Object Y       (no path from GC roots)
   ▲             │
   └─────────────┘
```

Objects `A/B/C/D` are reachable from roots, so they cannot be reclaimed while those references remain valid. Even though `X/Y` reference each other in a **cycle**, they can be reclaimed because no path leads to them from roots.

This diagram illustrates the principle only; exact GC roots depend on the JVM, execution state, and reference types. **Do not** conclude "once a local variable exits scope, the JVM must free the object immediately"; the JIT and collector govern allocation/reclamation timing.

### 1.2. Long-lived objects are not automatically leaks

```java
// Example: keeping 1,000 results in a bounded cache.
java.util.Map<String, String> cache = new java.util.LinkedHashMap<>();
```

When a cache is managed intentionally, retained entries form a **valid live set**. Conversely, a `static List` retaining references to every processed request causes the live set to grow endlessly, causing a **logical memory leak** even without any "unfreed malloc."

**Diagnostic question:** is memory rising because the app creates many **short-lived** objects, or because it **retains more and more** objects over time?

## 2. Heap and JVM process memory are different

GC primarily manages the **Java heap**; however, OS memory used by a Java process includes many other components.

```text
Java process / container memory
┌────────────────────────────────────────────┐
│ Java heap (-Xms, -Xmx)                     │
│  ├─ young generation / new object regions  │
│  └─ old generation / long-lived regions    │
├────────────────────────────────────────────┤
│ Metaspace / class metadata                 │
│ Thread stacks, native JVM structures       │
│ JIT code cache                             │
│ Direct ByteBuffers / native allocations    │
│ Memory-mapped files, native libraries      │
│ Other areas depending on JVM/OS            │
└────────────────────────────────────────────┘
```

| Metric | Meaning | Do not confuse with |
| --- | --- | --- |
| **Heap used** | Heap bytes occupied at a point in time | Cumulative bytes ever allocated |
| **Heap committed** | Heap capacity the JVM has committed per VM reporting | Live object volume |
| **Heap max** | Java heap limit from `-Xmx`/ergonomics | Total container RAM or RSS |
| **Live set** | Objects still reachable, typically estimated after an appropriate GC cycle | All temporary objects ever created |
| **Process RSS** | Physical memory pages resident for the process per the OS | Java heap alone |
| **Native/direct usage** | Memory outside the Java object heap, e.g., direct buffers | Data GC reclaims deterministically on business schedule |

If monitoring shows 1 GiB heap used while process RSS is 2 GiB, you **cannot** conclude "GC is leaking 1 GiB." Inspect native memory, thread stacks, code cache, direct buffers, and OS RSS accounting.

`-Xms` sets initial/minimum configured heap size; `-Xmx` sets maximum heap size. Increasing `-Xmx` does not directly grow native areas; inside a memory-limited container, a larger heap **shrinks headroom** for everything else.

## 3. Why generational GC? Young, old, and object lifetimes

Applications create vast numbers of **short-lived** objects: iterators, DTOs, temporary JSON parsing objects, stream elements, and per-request scratch data. This underpins the *weak generational hypothesis*: in many workloads, most objects die young.

A generational collector typically:

1. Allocates new objects in a **young** area when eligible.
2. Collects young frequently to reclaim short-lived unreachable objects.
3. Keeps surviving objects; they may be copied or promoted into **old** per collector policy.
4. Manages the old generation with appropriate collection phases.

```text
Allocation requests
        │
        ▼
Young / Eden ── young GC ──► survivors
   │         (reclaim dead)       │
   │                               ▼
   └─ objects die early        old generation
                               (longer-lived data)
                                     │
                                old/mixed/concurrent work
                                     │
                              reclaim when unreachable
```

This diagram is **conceptual**, not a fixed physical layout for every collector. G1 uses **heap regions** serving young or old roles over time; ZGC uses its own concurrent layout and algorithms. Do not project contiguous Eden/Survivor/Old layouts onto every JVM.

### 3.1. Young collection, mixed collection, full collection

- **Young GC**: focuses on regions holding new/young objects; typically reclaims many early-dying objects.
- **Mixed GC**: in **G1**, a cycle collecting both young regions and selected old regions.
- **Concurrent work**: GC work running alongside application execution, consuming CPU/memory bandwidth.
- **Full GC**: typically a whole-heap collection or heavy fallback cycle that can cause very long pauses depending on collector and memory state.

Do not treat every log line containing "GC" as a "Full GC," nor assume "Full GC" uses the identical algorithm across collectors. When diagnosing, read **collector name, cause, phase, pre/post heap sizes, and duration** in the log.

### 3.2. Thread-local allocation blocks (TLAB)

HotSpot allocates many small objects quickly inside each thread's **TLAB**, reducing global heap contention during allocation. This means **allocating a small object does not necessarily hit an expensive global allocator**.

However:

- The JIT can apply **escape analysis** and **scalar replacement** to eliminate allocations when objects need not exist.
- Some objects follow other allocation paths depending on size, collector, and configuration.
- Allocation profiles reflect **actual runtime behavior** under JIT optimization; never mechanically equate source-code `new` counts with real allocated bytes.

## 4. Stop-the-world pauses vs. concurrent GC work

**Stop-the-world (STW)** is an interval during which the JVM pauses relevant application threads to perform work requiring a consistent state. Not all work in a GC cycle is STW.

```text
Time ───────────────────────────────────────────────►

App thread:   RUN ───────┐ PAUSE ┌── RUN ────────┐ PAUSE ┌─ RUN
                         └───────┘               └───────┘
GC threads:   [concurrent work]   [concurrent work]
                         [STW]                 [STW]
```

- **Parallel GC** uses multiple GC workers **while the application is paused**.
- **Concurrent GC** runs some phases alongside the application, shortening pauses while sharing CPU/memory bandwidth with business logic.
- A collector can be both parallel during pauses and concurrent outside pauses; these are **two distinct properties**.
- "Concurrent collector" does **not** mean "absolutely zero pauses."

### 4.1. What does pause time measure?

**GC pause duration** is the duration of a single GC event pausing the application, usually in ms or µs. Illustrative log line (not guaranteed fixed JDK output):

```text
[1.234s][info][gc] GC(3) Pause Young (Normal) (G1 Evacuation Pause) 80M->28M(256M) 9.2ms
```

How to read it:

- `GC(3)`: event identifier in the log.
- `Pause Young`: type of GC work in this pause.
- `80M->28M(256M)`: reported heap before/after this collection and capacity in this log line; **not** total bytes allocated since the prior GC.
- `9.2ms`: duration of the corresponding GC pause.

Do not confuse a **9.2 ms pause** with **9.2 ms total HTTP request time**. A request may run across one or more threads and suffer delays from queues/locks/I/O/CPU as well as non-GC safepoints.

### 4.2. Mean, max, p95, and p99 pauses

Suppose an observation window records these GC pauses:

```text
5 ms, 6 ms, 7 ms, 8 ms, 60 ms
```

- **Mean** = `(5+6+7+8+60)/5 = 17.2 ms`.
- **Max** = `60 ms`.
- High percentiles like **p95/p99** reveal the distribution tail, though with tiny sample counts they are unstable; always state percentile methodology and window length.

If a system has a 200 ms HTTP p99 SLO, monitor **p99 HTTP latency** alongside the **GC pause distribution**; never infer "GC p99 is under 100 ms so HTTP p99 must be under 200 ms."

### 4.3. MaxGCPauseMillis is a soft goal, not an SLA

For G1, you can request:

```text
-XX:MaxGCPauseMillis=100
```

This is a **hint/goal** guiding how much work G1 schedules per pause; it **does not guarantee** no pause will exceed 100 ms. Even when GC meets its target, the app can still experience high latency from disk/network/locks/scheduling.

In Java 27, G1 defaults to a pause goal of roughly **200 ms** per HotSpot documentation, though you should not treat the default as every app's SLO. Verify active settings in logs/JVM flags and measure on your workload.

## 5. Throughput: distinguishing GC efficiency from business throughput

**Two** distinct concepts share the name throughput and should be kept separate.

### 5.1. GC throughput — percentage of time the app is not paused

In a simplified measurement counting only STW intervals:

```text
GC throughput ≈ app-running time / (app-running time + GC pause time) × 100%
```

For example, in a 60-second window with 3 seconds of STW GC:

```text
Total time         = 60 s
Total GC pauses    =  3 s
Remaining app time = 57 s
Approx throughput  = 57 / 60 × 100% = 95%
```

This educational formula captures **wall-clock STW pause ratio**, not total GC cost. With concurrent collectors:

- GC still **consumes CPU** while the application runs.
- Barriers, reference tracking, and object relocation incur overhead.
- Concurrent GC time **does not appear** as STW pause time in the ratio above.
- Hence, `99.9%` "pause-free" **does not mean** only `0.1%` of CPU/resources went to GC.

### 5.2. Application throughput — useful work per second

Depending on the system, business metrics may be:

- Requests/s handled successfully.
- Valid transactions/s.
- Messages/s consumed from a queue.
- MiB/s of data processed.
- Batch jobs completed/hour.

If switching GC lowers **requests/s by 15%** while shortening STW pauses, the trade-off may favor a **p99 latency-sensitive** service, yet hurt a batch pipeline optimizing units of work per second.

**Define evaluation criteria:** specify workload, CPU quota, RAM/heap, concurrency, load level, and SLOs before declaring "GC A is better than GC B."

### 5.3. Common trade-offs

| Goal | Typical cost/trade-off |
| --- | --- |
| Shorter pauses | May require more frequent pauses plus concurrent CPU/metadata overhead |
| Higher throughput | May accept longer pauses or less frequent collections |
| Smaller heap footprint | Less headroom for allocation spikes, more frequent GC |
| Larger heap | Reduces pressure in some workloads, increases RAM and can make some GC phases heavier |
| Lower tail latency | May need concurrent GC and extra CPU/RAM headroom |
| Lower allocation rate | Lowers GC pressure, balanced against simplicity/CPU cost of object reuse |

No single configuration is globally optimal. Tuning one parameter can improve one metric while worsening another.

## 6. Allocation rate: creation speed is not heap used

**Allocation rate** measures how many bytes are **newly allocated** per unit of time:

```text
Allocation rate ≈ allocated bytes in window / elapsed seconds

If 1,000 MiB of objects are allocated in 5 seconds:
  allocation rate = 1,000 / 5 = 200 MiB/s
```

This is a **cumulative allocation flow**, not net heap growth. Example:

```text
5-second window
  Newly allocated objects:         1,000 MiB
  Dead objects reclaimed:            900 MiB (illustrative)
  Net heap used increase:            100 MiB

Allocation rate: 200 MiB/s
Heap used delta: 100 MiB over 5 seconds
```

The two numbers describe two distinct phenomena. Heap used fluctuates—climbing before GC and dropping sharply afterward; dividing `heapUsed(t2) - heapUsed(t1)` by elapsed time **does not** give an accurate allocation rate.

### 6.1. Allocation rate per request

If the system allocates 2,000 MiB across 10,000 completed requests:

```text
Allocated bytes per request ≈ 2,000 MiB / 10,000 = 0.2 MiB/request
```

This metric helps compare two builds under **identical workloads and inputs**. If an endpoint suddenly spikes in bytes/request, look for excessive temporary objects from JSON mapping, regexes, String conversions, Stream pipelines, collection copies, or serialization.

**Limitation:** accurate measurement requires allocation-aware tools. **JFR allocation sampling** excels at locating *allocation hotspots* but can rely on **statistical sampling** rather than an exact count of every single object in all configurations. When reading per-thread counters, account for work spawned onto other threads.

### 6.2. Allocation rate, live set, and headroom

Three distinct quantities:

| Quantity | Question |
| --- | --- |
| **Allocation rate** | How many bytes does the app allocate per second? |
| **Live set** | After an appropriate collection cycle, how much reachable data remains? |
| **Headroom** | Does the heap have enough free space for allocations while GC finishes reclaiming? |

Suppose a service holds `1.5 GiB` of persistent caches/profiles, allocates `200 MiB/s` of temporary DTOs, and concurrent GC takes time to complete a cycle. If `-Xmx` sits right next to the live set, the app can run out of room to allocate while GC works, causing **allocation stalls**, emergency collections, or `OutOfMemoryError`.

Multiplying `allocationRate × GC cycle duration` gives only a **rough initial pressure estimate**, **not an exact heap-sizing formula**. Reclamation speed, promotion, fragmentation, allocation bursts, copy overhead, and collector mechanics all affect headroom needs.

### 6.3. A high allocation rate is not automatically a memory leak

- If most objects **die quickly**, post-GC heap used remains stable; GC runs often without a leak.
- If the **live set** climbs steadily after collections under constant load, inspect object retention, unbounded caches, listeners, or unintended references.
- If the Java heap stays flat while **RSS climbs**, investigate native/direct memory before assuming a heap leak.
- If allocation rate stays flat while **pauses grow**, the live set or live-object processing time may have grown, or CPU contention may be occurring.

Never fix every "frequent GC" symptom by simply growing the heap. Determine whether the issue is **allocation churn**, **retention**, or **off-heap resources**.

## 7. Choosing a current collector in Java 27

Per the Oracle HotSpot GC Tuning Guide 27, the primary choices are **Serial, Parallel, G1, and ZGC**.

| Collector | Enablement | Strengths | Trade-offs/conditions |
| --- | --- | --- | --- |
| **G1** | Default, or `-XX:+UseG1GC` | Balances pauses and throughput; adapts to load | No hard pause bound; incurs concurrent overhead |
| **Parallel GC** | `-XX:+UseParallelGC` | Throughput for workloads tolerating longer STW | Pauses can be long, especially with large live data |
| **Serial GC** | `-XX:+UseSerialGC` | Simple, low GC synchronization overhead; sometimes fits tiny environments | Mostly single-threaded GC; does not leverage multiple CPUs |
| **ZGC** | `-XX:+UseZGC` | Low pauses; expensive GC work runs concurrently | Needs CPU/headroom; may trade throughput and footprint for latency |

### 7.1. Java 27 changes the default GC

Starting in **JDK 27**, HotSpot selects **G1 by default in all environments**, even with a single CPU or small RAM. Previously, resource-constrained environments defaulted to Serial automatically; therefore, older guides stating "small JVMs default to Serial GC" **are no longer true** for HotSpot JDK 27.

This **does not remove Serial GC**. When benchmarks prove Serial suits a small app better, you can still select `-XX:+UseSerialGC` explicitly. Never switch GC solely on unprofiled optimization folklore.

### 7.2. G1: a solid starting choice

G1 divides the heap into many regions, prioritizes regions with high reclamation efficiency, combines young-only and mixed collections, and runs concurrent marking. Oracle's recommended starting point for most workloads:

```text
# No GC flag: HotSpot Java 27 picks G1 automatically
java -Xmx1g -Xlog:gc MyApp
```

`MyApp` is a placeholder main class/entry point. The `-Xmx1g` cap is illustrative, **not a general recommendation**.

If a tighter pause target is needed, test an explicit configuration:

```text
java -XX:+UseG1GC -Xmx1g -XX:MaxGCPauseMillis=100 -Xlog:gc MyApp
```

**Note:** `100` is a **soft goal**, not a promise that every request or every pause finishes under 100 ms. G1 adjusts young sizing and collection sets; locking young size with `-Xmn`/`-XX:NewRatio` impairs G1's pause adaptation. Start from defaults and only adjust knobs when logs and metrics justify them.

### 7.3. ZGC: low latency, still needs headroom

In Java 27, **ZGC is generational** and has been generational-only since JDK 24. The transitional `-XX:+ZGenerational` flag from earlier releases was **removed**, so do not use it in Java 27 configurations.

```text
java -XX:+UseZGC -Xmx2g -Xlog:gc MyApp
```

ZGC performs most heavy work concurrently to keep pauses short. It fits workloads where tail latency is a top priority, yet:

- Heap must still accommodate both the live set **and** allocations arriving while GC runs.
- CPU headroom is needed for concurrent GC; under-provisioned CPUs can trigger allocation stalls.
- It does not guarantee every application wait stays sub-millisecond.
- `-Xmx` remains an important knob; validate under real load rather than guessing heap size.

### 7.4. Do not apply outdated tuning recipes mechanically

**Discouraged** in Java 27:

- Using CMS, PermGen, or flags belonging to removed collectors.
- Passing `-XX:+ZGenerational` as if Java 27 still needed to opt into generational ZGC.
- Using `-XX:+PrintGCDetails` or `-XX:+PrintGC` as primary logging; use **unified logging `-Xlog`**.
- Repeatedly calling `System.gc()` to "keep the heap clean." This is no automatic cure for pause/throughput; the JVM handles the hint per configuration and may add overhead.

## 8. Reading GC logs with unified logging

Java 27 uses **JVM unified logging**. Start with a lightweight setup:

```text
java -Xmx512m -Xlog:gc MyApp
```

For deeper analysis, log both GC and safepoints with timestamps and log rotation:

```text
java -Xmx512m -Xlog:gc*,safepoint=info:file=gc.log:time,uptime,level,tags:filecount=5,filesize=10M MyApp
```

These flags are examples for launching a Java app with main entry point `MyApp`, not output executed on a learner's machine.

- `gc*` enables tag sets containing `gc` for richer detail.
- `safepoint` helps distinguish non-GC JVM pauses.
- `time,uptime,level,tags` are decorators linking events to wall time and categories.
- `filecount`/`filesize` rotate logs to prevent unbounded disk growth during detailed logging.

**Important:** `info` for `gc*` produces substantially more output than `-Xlog:gc`. In production, measure log volume and overhead; enable `debug`/`trace` only during controlled investigations.

### 8.1. Fields to extract from logs

| Field | Meaning | Diagnostic question |
| --- | --- | --- |
| GC timestamp/uptime | When the event occurred | Does it align with load bursts or HTTP p99 spikes? |
| Collector/phase | Young, mixed, concurrent, Full | Is young running continuously, or are Full GCs occurring? |
| GC cause | Reason collection started | Normal allocation, allocation failure, explicit GC? |
| Heap before/after/capacity | Occupancy at start/end of event | Is post-GC live set creeping upward? |
| Pause duration | Logged STW duration | What are max/p95/p99 over the window? |
| GC frequency | Event rate over time | Is GC frequent due to a rising allocation rate? |
| Concurrent CPU/activity | Non-STW GC work, per collector/log | Is concurrent GC stealing CPU and lowering app throughput? |
| Safepoint time | JVM pause duration due to safepoints | Are non-GC pauses being mistaken for GC pauses? |

**Do not misinterpret before/after values:** `80M->28M` shows heap occupancy across one collection, not total allocations between events. To measure allocation rate, use allocation-aware tools like JFR or appropriate thread allocation counters.

### 8.2. G1 Full GCs demand attention

With G1, lines showing `Pause Full (G1 Compaction Pause)` warrant investigation. Possible causes include:

- Insufficient free regions for evacuation/continued allocation.
- Live set too large relative to heap capacity.
- Allocation and promotion outpacing concurrent marking/reclamation.
- Large/humongous objects and fragmentation.
- Heap/young/CPU settings preventing the collector from finishing on time.

Do not apply a single knee-jerk fix like "increase `-XX:ParallelGCThreads`" without reviewing GC phase breakdowns, CPU quotas, and memory pressure.

## 9. Runnable example: generating bounded allocation pressure

This is a **GC observation** example, not a production coding style. It intentionally allocates many short-lived arrays while retaining a small fraction to illustrate how allocation rate differs from live set.

Save as `AllocationPressureDemo.java`:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.util.ArrayList;
import java.util.List;

public class AllocationPressureDemo {
    // Keep latest reference so JIT cannot eliminate all allocations.
    private static volatile byte[] lastAllocated;

    private static void printSnapshot(String label) {
        MemoryUsage heap =
                ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

        System.out.printf(
            "%s: heap used=%.1f MiB, committed=%.1f MiB%n",
            label,
            heap.getUsed() / (1024.0 * 1024.0),
            heap.getCommitted() / (1024.0 * 1024.0)
        );

        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            // -1 indicates the implementation does not provide that metric.
            System.out.printf(
                "  %s: count=%d, collectionTime=%d ms%n",
                gc.getName(),
                gc.getCollectionCount(),
                gc.getCollectionTime()
            );
        }
    }

    public static void main(String[] args) {
        final int iterations = 8_000;
        final int bytesPerArray = 16 * 1024;
        List<byte[]> retained = new ArrayList<>();

        printSnapshot("Before");

        for (int i = 0; i < iterations; i++) {
            byte[] block = new byte[bytesPerArray];
            block[0] = (byte) i;
            lastAllocated = block; // Observable volatile reference

            if (i % 200 == 0) {
                retained.add(block); // Small fraction lives longer
            }
        }

        printSnapshot("After");
        System.out.println("Retained arrays = " + retained.size());
        System.out.printf(
            "Requested array payload = %.1f MiB%n",
            (iterations * (double) bytesPerArray) / (1024.0 * 1024.0)
        );
    }
}
```

Compile and run in a **resource-bounded learning environment**:

```text
javac AllocationPressureDemo.java
java -Xms32m -Xmx32m -Xlog:gc AllocationPressureDemo
```

In this code:

- `8,000 × 16 KiB = 125 MiB` is the **total requested array payload**; actual heap allocated may be higher due to headers/alignment and subject to runtime optimizations.
- Each iteration overwrites `lastAllocated` with a new array, so most prior arrays are not retained long by the program.
- Around `40` arrays stay in `retained` (roughly `0.625 MiB` payload), alongside the final array.
- With a `32 MiB` heap, GC **is likely** to run while the program allocates far more total bytes than the heap capacity; exact counts and durations depend on JDK, JVM, OS, and load.
- The before/after `heap used` snapshots **do not** measure the `125 MiB` total allocated, nor prove objects live long.
- `GarbageCollectorMXBean` counters are coarse observations; they can be missing or mean different things across collectors/implementations and **do not replace** p99 pause analysis.

**Do not call `System.gc()` to force demonstrating "how many bytes remain after collection"**: that call is merely a hint to the JVM and guarantees neither a specific GC cycle nor completion timing a lesson can rely upon.

## 10. Measuring allocation rate with ThreadMXBean: clear limitations

On HotSpot, the extended `com.sun.management.ThreadMXBean` interface provides `getThreadAllocatedBytes(threadId)`, returning **approximate** heap bytes allocated by a live **platform thread**, if supported and enabled by the JVM.

This is not the right API for tracking all **virtual threads**: Java SE 27 documentation specifies `getThreadAllocatedBytes(long)` returns `-1` for virtual thread IDs. For virtual-thread-heavy services, prefer event/allocation-profiling tools or process-wide measurements with suitable semantics.

Standalone example for a platform thread running `main`:

```java
// File: ThreadAllocationRateDemo.java
import java.lang.management.ManagementFactory;
import com.sun.management.ThreadMXBean;

public class ThreadAllocationRateDemo {
    private static volatile Object sink;

    public static void main(String[] args) {
        var standard = ManagementFactory.getThreadMXBean();

        if (!(standard instanceof ThreadMXBean bean)
                || !bean.isThreadAllocatedMemorySupported()
                || !bean.isThreadAllocatedMemoryEnabled()) {
            System.out.println("Thread allocation measurement unavailable");
            return;
        }

        long id = Thread.currentThread().threadId();
        long beforeBytes = bean.getThreadAllocatedBytes(id);
        long started = System.nanoTime();

        for (int i = 0; i < 10_000; i++) {
            byte[] block = new byte[4 * 1024];
            block[0] = (byte) i;
            sink = block;
        }

        long elapsedNanos = System.nanoTime() - started;
        long afterBytes = bean.getThreadAllocatedBytes(id);

        if (beforeBytes < 0 || afterBytes < 0 || elapsedNanos <= 0) {
            System.out.println("No valid measurement");
            return;
        }

        double mib = (afterBytes - beforeBytes) / (1024.0 * 1024.0);
        double seconds = elapsedNanos / 1_000_000_000.0;

        System.out.printf(
            "Approx allocated = %.2f MiB; avg rate = %.2f MiB/s%n",
            mib, mib / seconds
        );
    }
}
```

Run:

```text
javac ThreadAllocationRateDemo.java
java ThreadAllocationRateDemo
```

If a project uses its own **Java module**, read the module contract and declare `requires jdk.management;` to use the `com.sun.management` extension. If the capability is disabled, the example prints a message instead of mutating production JVM monitoring configuration.

**Interpretation limits:**

- The number approximates **heap allocation** by the measured thread, not RSS or native/direct allocations.
- A very short run is skewed by JIT warm-up, scheduling, and hardware, so a single MiB/s reading is **not** a benchmark.
- Objects allocated by other threads are excluded from this thread's counter.
- Never use this snippet to infer global allocation rates of systems running many virtual threads.
- In production, choose tools supporting **sufficiently long measurement windows** correlated with response throughput.

## 11. Java Flight Recorder (JFR) and Java Mission Control (JMC)

**JFR** is a JDK-supported profiling/event-recording tool for observing GC, allocation sites, CPU, threads, locks, and I/O across a time window. **JMC** visually analyzes recordings and highlights hot spots.

Example 60-second recording:

```text
java -XX:StartFlightRecording=duration=60s,filename=memory.jfr,settings=profile -Xmx512m MyApp
```

Or against an already running JVM:

```text
jcmd -l
jcmd <PID> JFR.start name=mem settings=profile duration=60s filename=memory.jfr
```

`<PID>` is the Java process ID to observe; replace it with the real number when running. `jcmd` commands may require matching user/host permissions and carry overhead. **Do not** issue diagnostic commands indiscriminately against unauthorized production environments.

Inspect the recording with JDK tools:

```text
jfr summary memory.jfr
jfr print --categories GC memory.jfr
```

Or open `memory.jfr` in JMC and inspect **Garbage Collections**, **Memory**, **Allocation**, and **Method Profiling** pages (page names vary by tool version).

### 11.1. When to use GC logs, JFR, or heap dumps?

| Tool | Best for | Limitations and notes |
| --- | --- | --- |
| **Unified GC logs** | GC pauses/causes, pre/post heap, phases, cadence | Does not point to which Java line allocates most |
| **JFR/JMC** | Correlating pauses, allocation samples, CPU, I/O, thread events | Sampling/event settings incur overhead; allocation samples are not always exact totals |
| **`jcmd PID GC.heap_info`** | Snapshot of running heap info | Not an allocation rate or time series |
| **`jcmd PID VM.flags`** | Effective JVM flags | Does not replace load observation |
| **Heap dump and histogram** | Finding object retention, dominators, references | Can cause pauses/overhead; dumps are huge and hold sensitive data |
| **Native Memory Tracking (NMT)** | Analyzing certain JVM native memory regions | Must be enabled at startup; adds overhead and excludes arbitrary third-party native allocations |

### 11.2. Heap dumps on OutOfMemoryError

In managed systems, you can prepare:

```text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/secure/dumps
```

Configure only when disk space, permissions, and **secure retention policies** exist. Heap dumps can hold tokens, usernames, payloads, API keys, and sensitive data. Never upload heap dumps to public analyzers or share them uncontrolled.

### 11.3. Native Memory Tracking is not heap profiling

To diagnose native memory in an **authorized observation** workflow, NMT can be enabled at startup:

```text
-XX:NativeMemoryTracking=summary
```

Then:

```text
jcmd <PID> VM.native_memory summary
```

NMT shows categories tracked by the JVM, not every allocation made by native libraries invoked by the app. If heap is steady while RSS climbs, check NMT alongside native direct buffers, thread counts, memory mappings, and container/OS reports.

## 12. Goal-driven tuning strategy, not random flags

A repeatable workflow:

1. **Define SLOs:** e.g., HTTP p99 under a bound, minimum requests/s, RSS/container memory limit, and CPU quota.
2. **Establish baseline:** identical workload, warm-up, user counts, concurrency, payloads, traffic pattern, and test duration.
3. **Enable proper observability:** GC logs, JFR, heap/RSS, CPU, allocation, and request latency.
4. **Classify the issue:** long pauses, overly frequent GC, low app throughput, growing retention, or native memory.
5. **Choose one small change:** reduce allocations, fix caches, add headroom, adjust G1 pause target, or test another collector with rationale.
6. **Re-measure under identical conditions:** collect mean/p95/p99, requests/s, CPU, memory, and GC logs.
7. **Evaluate trade-offs:** never optimize one chart while breaking another SLO.
8. **Record config and rollback:** flags, JDK build, CPU quota, container memory, and application load.

### 12.1. If GC pauses are long

Investigate first:

- Is it a **Full GC** or an unusual phase?
- Is the live set growing steadily?
- Are there humongous objects, high promotion, fragmentation, or CPU contention?
- Do long pauses coincide with safepoints/OS scheduling or request load spikes?
- Is G1 pinned with fixed `-Xmn`/`NewRatio` preventing adaptive pause tuning?

Only after gathering data, test a suitable `-XX:MaxGCPauseMillis` target or a lower-latency collector. Too tight a target can **increase GC frequency** and erode throughput.

### 12.2. If throughput is low

Measure all of:

- **Application transactions/s** and actual service CPU.
- Total pause time and **concurrent CPU used by GC**.
- Allocation rate, bytes/request, survival/promotion.
- I/O, lock contention, DB/network, because low throughput is not necessarily caused by GC.

If longer pauses are acceptable in a batch workload, **Parallel GC** may be worth benchmarking. If the app is sensitive to p99 latency, evaluate G1/ZGC alongside total CPU/RAM. Never declare one collector strictly better before measuring.

### 12.3. If GC runs too frequently

Find allocation hotspots in JFR, reduce unnecessary temporary objects, and trim redundant collection conversions/copies. Increase heap headroom if the memory budget permits. **Do not pool every small object**: modern JVM/TLAB/JIT paths allocate short-lived objects very cheaply; misguided pooling extends object lifetimes, adds retention/synchronization, and creates more GC work.

### 12.4. If post-GC heap used keeps climbing

Inspect caches, long-retaining collections, listeners, static field references, ThreadLocals, and object graphs. Heap dumps + dominator trees help, though avoid uncontrolled production dumps. Raising `-Xmx` only **delays** the failure if retention is unbounded.

## 13. Illustrative metric scenarios

### 13.1. Scenario A — high allocation rate, stable heap

```text
Allocated:       400 MiB/s
Post-GC heap:    ~350 MiB, fairly stable
GC pauses:       8–15 ms, multiple times per second
HTTP p99:        within budget
```

Acceptable if CPU and throughput remain within budget. If GC CPU climbs or throughput misses target, inspect allocation hotspots. **Do not** call this a leak merely because allocation rate is high.

### 13.2. Scenario B — rising live set, Full GCs appear

```text
Post-GC heap:    500 → 700 → 900 MiB
Xmx:             1 GiB
Full GC:         starts occurring
Requests/s:      dropping
```

Suspect object retention or growing live data under load. Use heap dumps/JFR to see what holds references. Before "bumping heap to 4 GiB," determine whether this is **valid business data** or an unbounded cache/collection.

### 13.3. Scenario C — low ZGC pauses, high CPU

```text
GC pauses:       tiny and steady
JVM process CPU: high
Application rps: lower than G1 baseline
Heap headroom:   sufficient
```

Concurrent GC may be consuming CPU or the workload may not benefit enough from sub-millisecond pauses. Compare under **identical conditions** and decide against SLOs. Short pauses **do not** guarantee high throughput.

### 13.4. Scenario D — stable heap, container OOM

```text
Java heap used:  ~700 MiB
Xmx:             1 GiB
Container limit: 1.5 GiB
Process RSS:     approaching container limit
```

Inspect direct memory, metaspace, stacks, code cache, native libraries, memory mappings, and thread counts. Lowering/adjusting `-Xmx` may leave room for native memory where appropriate, though heap GC logs alone cannot identify the off-heap culprit.

## 14. Common misconceptions

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| "Java has GC so it cannot leak" | Reachable objects are kept | Logical memory leaks still happen |
| "Allocation rate is how many MB heap used rose" | New objects may be reclaimed within the window | Measure total bytes allocated, not occupancy delta |
| "GC pause equals response latency" | Requests also involve I/O, locks, CPU, queues | Measure GC pause and HTTP p99 separately |
| "G1 MaxGCPauseMillis=100 guarantees under 100 ms" | It is a soft goal | Inspect the actual distribution |
| "G1 is default only on multi-CPU/high-RAM hosts" | **False in JDK 27** | G1 is default across all HotSpot configs |
| "Just raising -Xmx eliminates GC" | GC still runs; footprint grows | Larger heap may lower frequency, must measure |
| "ZGC never pauses" | Brief STW phases still occur | ZGC is mostly concurrent, not an absolute SLA |
| "ZGC requires enabling ZGenerational" | Flag was removed in JDK 24 | Java 27 ZGC is generational-only |
| "99% GC throughput means GC uses only 1% CPU" | Concurrent GC CPU is outside the pause fraction | Monitor CPU/transactions/s separately |
| "Heap committed equals RSS" | JVM also has native/direct/stack/mapped memory | Observe memory across layers |
| "Rising GC count means the program is broken" | Many short-lived objects are normal | Evaluate pauses, throughput, allocation, and SLOs |
| "1,000 `new` calls must allocate 1,000 objects" | JIT can eliminate/transform allocations | Use runtime profilers and measurements |
| "G1 Full GC is always due to too small a heap" | Can come from retention, humongous objects, pressure, tuning | Inspect causes and live set |
| "JFR profiles always count every single allocation" | Some events use sampling | Know event settings and sampling bias |
| "`System.gc()` cleans the heap immediately" | No timing or effectiveness guarantee | Do not use as routine memory management |
| "Object pooling always speeds things up" | Pooling extends lifetimes and adds contention | Benchmark first; prefer eliminating needless allocations |
| "GC logs show which code line makes the most garbage" | Logs mainly report GC activity | Use JFR allocation profiles/heap analysis |
| "Native OOM is fixed by raising Xmx" | Native memory is off-heap | Analyze RSS/NMT and memory budgets |

## 15. Checklist for putting GC knowledge into operations

- **Know the running collector:** check logs and JVM flags; remember Java 27 HotSpot selects G1 by default everywhere.
- **Define business SLOs:** real tail latency and throughput, not GC pauses alone.
- **Distinguish three quantities:** allocation rate, live set, and heap headroom.
- **Track max/p95/p99 pauses:** averages can hide severe tail spikes.
- **Never substitute GC throughput for CPU utilization:** concurrent GC costs CPU outside STW pauses.
- **Monitor both heap and native memory:** `-Xmx` does not cap the entire process.
- **Measure with the right tools:** `-Xlog` for events, JFR/JMC for hotspots, `jcmd` for snapshots.
- **Validate allocation hotspots:** check bytes/request and allocations/s; mind sampling and JIT effects.
- **Do not tweak multiple knobs at once:** change one variable, re-measure, keep baselines.
- **Do not pin G1's young generation arbitrarily:** it can undermine pause self-tuning.
- **Avoid legacy or removed flags:** use unified logging and current collectors.
- **Prioritize fixing retention or object churn in code** before scaling resources indefinitely.
- **Bound observability data:** logs, JFR, and heap dumps add overhead, storage cost, and sensitive data exposure.
- **Keep a rollback plan:** GC tuning needs benchmarks, SLOs, and a reversible configuration.

## 16. Self-check exercises

1. A service allocates `2,400 MiB` of objects in `12 seconds`, while heap used rises only `100 MiB`. What is the approximate allocation rate? **200 MiB/s**. Why can you not divide `100 / 12` to measure allocation rate?
2. Over one minute, total STW GC pauses equal `1.8 seconds`. Under the simple definition, roughly what is GC throughput? **97%**. Does that number tell you how much CPU concurrent GC used? **No**.
3. GC logs show frequent short young pauses, post-GC heap is flat, and HTTP p99 meets its SLO. Must you "fix" it? **No**; verify throughput/CPU and operating budget.
4. The same service runs default G1; setting `-XX:MaxGCPauseMillis=50` shortens pauses, yet CPU and average request latency worsen. Explain: G1 may adjust collection frequency/work volume, trading off throughput.
5. A container has 1 GiB RAM and `-Xmx1g`; the process gets OOM-killed even though the heap is not full. Name two off-heap areas to check: **direct/native memory, thread stacks, metaspace**, and others.
6. On JDK 27, with no GC specified and 1 CPU / low RAM, which collector does HotSpot choose by default? **G1**, not Serial by default as in some older guides.
7. Why is `-XX:+ZGenerational` unnecessary in Java 27? Because current ZGC became **generational-only** in JDK 24; the flag was removed.

## Official references (Java SE 27)

- [Oracle Java SE 27 — HotSpot VM Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/index.html) — version-authoritative foundation guide.
- [Introduction to Garbage Collection Tuning](https://docs.oracle.com/en/java/javase/27/gctuning/introduction-garbage-collection-tuning.html) — GC role and default collector selection.
- [Garbage Collector Implementation](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-collector-implementation.html) — reachability, generational hypothesis, throughput, and latency.
- [Ergonomics](https://docs.oracle.com/en/java/javase/27/gctuning/ergonomics.html) — pause goal, throughput, and JDK 27 default GC selection rules.
- [Available Collectors](https://docs.oracle.com/en/java/javase/27/gctuning/available-collectors.html) — Serial, Parallel, G1, ZGC.
- [Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html) — G1 regions, collection operation, and pause goal.
- [Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html) — goal-oriented tuning and Full GC analysis.
- [The Z Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html) — current generational ZGC, headroom, and concurrent collection.
- [The java Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-Xms`, `-Xmx`, GC selection, and `-Xlog`.
- [The jcmd Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html) — `GC.heap_info`, `VM.flags`, `JFR.start`, `VM.native_memory`.
- [The jfr Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html) — `summary`, `print`, and exporting JFR data.
- [Diagnostic Tools — Java SE 27](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html) — JFR, JMC, allocation profiling, and GC troubleshooting.
- [`com.sun.management.ThreadMXBean` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/com/sun/management/ThreadMXBean.html) — bytes allocated by platform threads and measurement limits.
- [OpenJDK JEP 523 — Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523) — JDK 27 default change.

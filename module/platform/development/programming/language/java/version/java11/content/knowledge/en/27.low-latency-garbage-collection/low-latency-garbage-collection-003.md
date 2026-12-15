# Low-Latency GC: Impact of Allocation Rate, Live Set, and Heap Headroom in Java 11+

> **Parent topic:** Low-Latency GC. **Focus:** Why does Application A maintain good p99 latency under the exact same garbage collector algorithm while Application B suffers frequent GC cycles, allocation stalls, or Full GCs? Three variables must be observed together: **allocation rate**, **live set** (live data that must be retained), and **heap headroom** (free space available for upcoming allocations and GC progress). These principles apply to G1 in Java 11 and to modern concurrent collectors such as Generational ZGC. This lesson uses Java 11-compatible APIs and does not recommend collectors or flags removed in newer JDKs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define **allocation rate**, **live set**, **heap occupancy**, **headroom**, and their units MiB/s, MiB, and %.
2. Distinguish **allocated bytes** (newly created) from **retained/live bytes** (still reachable), and understand why a high allocation rate does not automatically indicate a memory leak.
3. Explain the relationship between **GC cycle duration**, **peak allocation rate**, **live set**, and **buffer/headroom** with respect to latency.
4. Understand why a low-pause collector can still suffer **allocation stalls**, to-space/evacuation failures, Full GC, or `OutOfMemoryError` when memory is too tight.
5. Separate **maximum heap `-Xmx`**, **committed heap**, **used heap**, **after-GC live set**, **RSS/cgroup usage**, and **total container memory**.
6. Use a headroom/budget formula as a **hypothesis-testing model**, rather than a mathematical guarantee replacing load tests.
7. Observe G1 using **unified GC logging** `-Xlog:gc*,safepoint=info`, GC MXBeans, and JFR suitable for Java 11.
8. Run a program comparing **two phases that both allocate 192 MiB of payload** with different live sets and observe how headroom changes.
9. Measure a thread's allocated bytes on HotSpot using `com.sun.management.ThreadMXBean` when supported by the implementation.
10. Understand how to size and benchmark under steady load, burst load, post-warm-up, post-scale-down, and container memory limits.
11. Distinguish the capabilities and versions of G1, ZGC, and Shenandoah; avoid applying newer flags to a Java 11 JVM or legacy advice to modern JVMs.
12. Build a checklist to improve p99 without trading it for OOM, CPU overload, or uncontrolled memory cost.

## 2. The Big Picture: GC Does Not Run in a “Vacuum”

While an application works, it continuously allocates objects. Some quickly become garbage; others survive across multiple GC cycles. The collector must **reclaim garbage fast enough** while simultaneously maintaining enough **free space** for the application to continue allocating.

~~~text
Java heap bounded by -Xmx
+------------------------------------------------------------------+
|                     Live set                                     |
|       still-reachable objects: caches, sessions, queues, ...     |
+---------------------------------------+--------------------------+
|    Unreclaimed garbage                |  Practical headroom      |
|    / newly allocated objects          |  & space needed by GC    |
+---------------------------------------+--------------------------+
                           ^
                           |
                Allocation rate / bursts
                           |
                GC must reclaim in time

Larger live set --> less reusable space
Higher allocation rate --> free space consumed faster
Longer GC cycle --> must absorb more allocations while GC runs
Smaller headroom --> easier to stall/fail during bursts
~~~

With a concurrent collector, GC runs **concurrently with mutators** (application threads). If mutators generate garbage or grow live data faster than GC can reclaim or make progress, the system can run out of allocation space even while **individual STW pauses remain short**.

**Low latency requires more than small pauses**: a request can wait on allocation, locks, I/O, scheduling, or CPU contended by background GC threads. Therefore, monitor **end-to-end p95/p99**, **allocation stalls**, **GC pauses**, **throughput**, **GC CPU**, memory, and failure rates together.

## 3. Three Core Concepts

### 3.1. Allocation Rate

Denoted `A`, typically measured in **MiB/s** or **GiB/s**.

\[
 A_{\mathrm{avg}} =
 \frac{\text{bytes allocated during an interval}}
      {\text{seconds in that interval}}
\]

For example, code allocating a total of **2 GiB of objects in 4 seconds** has an average rate of roughly **512 MiB/s**. If most objects die within a few milliseconds, the application may retain very little heap, yet GC still has to process the **churn**.

Distinguish among:

- **Average allocation rate:** average over 1 minute or 10 minutes.
- **Peak / burst allocation rate:** rate over a short window such as 100 ms–5 s; many systems fail during bursts rather than on averages.
- **Promotion rate / old-gen allocation:** the fraction of objects surviving into the old generation; this can matter more than raw young allocation rate for G1.
- **Thread allocation rate:** distribution of allocated bytes by thread/code path; hotspots may live in one group of workers.
- **Allocation pressure:** stress placed on the collector by allocation volume and speed, including object count and sizes, not merely raw byte rate.

**Do not confuse rate with footprint:** an application can allocate 50 GiB in a minute while keeping a live heap of only 200 MiB if objects die quickly.

### 3.2. Live Set — Data That Must Actually Be Retained

The **live set** is the volume of objects the JVM determines to be **live/reachable** during a GC phase under the collector's semantics, including objects held by GC roots, static fields, thread stacks, queues, caches, request contexts, and so forth.

Examples:

- A service holds 2 million sessions, each keeping a small graph → live set grows.
- A `static Map` without eviction bounds keeps references alive → live set grows steadily.
- A system creates many short-lived `StringBuilder` instances → allocation rate is high, yet live set may not grow.
- Queue backpressure breaks and requests pile up → live set spikes **suddenly**, not a traditional leak.

`MemoryMXBean.getHeapMemoryUsage().getUsed()` measures **used heap at the instant of sampling**, which can include **unreclaimed garbage**, so it **must not be treated as equal to the live set**. After-GC occupancy, GC logs, and JFR heap summaries usually give a more practical estimate, though they also depend on the collector, how “after GC” is defined, concurrent phases, and workload progress.

When the **live set grows**, investigate whether it is *by design or abnormal*: cache warm-up, more valid active sessions, or larger payloads can explain it. A memory leak occurs when objects are **no longer needed yet remain held by references**.

### 3.3. Heap Headroom — Space to Absorb Allocations

Conceptually:

\[
 H_{\mathrm{optimistic}} = Xmx - \text{current heapUsed}
\]

If `-Xmx=8GiB` and a used heap snapshot `=5GiB`, the difference is `3GiB`. However, this is only a **calculated upper bound** and does **not** guarantee 3 GiB can immediately be allocated:

- Regions/space needed for promotion, survivor space, and evacuation must be considered;
- Fragmentation or humongous object constraints may exist;
- Some objects may not yet be dead or reclaimed by the collector;
- G1 and concurrent collectors maintain internal accounting and safety margins;
- Committed heap may be smaller than max, committing more memory has cost and is constrained by OS/cgroups;
- The JVM also uses **native/off-heap memory** outside the Java heap;
- Some memory pools do not have a finite `getMax()`.

**Practical headroom** is the capacity genuinely available **after accounting for peak workload needs and the space GC requires to make progress**, not just simple arithmetic subtraction.

## 4. Why Does Allocation Rate Affect Latency?

### 4.1. Many Short-Lived Objects

~~~java
// Illustrative anti-pattern, not a complete program.
for (Request request : requests) {
    String body = request.getPayload();
    String[] parts = body.split(",");
    consume(parts);
}
~~~

If every request splits strings, builds lists, boxes primitives, or serializes many objects, the allocation rate scales with requests/s. Most short-lived data is reclaimed efficiently by young GC, yet:

- GC frequency can increase;
- Each pause can introduce latency variance;
- GC cycles consume CPU and reduce throughput;
- A burst can quickly eat through headroom before the collector adapts;
- Objects surviving young GC may be promoted, adding pressure to the old generation.

**Do not optimize toward “zero allocation at any cost”.** Avoid unnecessary allocations, but do not sacrifice readability, safety, or contention via reckless object pooling. Profile and benchmark on real workloads before making changes.

### 4.2. Bursting Allocation Rates

Suppose normal rate is `A=200MiB/s`, rising during peak traffic to `A=1.2GiB/s`. Headroom that sufficed for normal traffic may fail under peak load. Sizing models must use **peak rates and peak live sets**, not averages.

### 4.3. An Allocation Stall Is Not the Same as a Long STW Pause

A low-pause collector can have short pauses while application threads still have to **wait for allocation space** if the collector cannot reclaim fast enough. This is an **allocation stall**, and it can degrade p99 even while a “GC pause max” dashboard looks healthy.

With G1, overly tight headroom/evacuation space can cause **evacuation failure** and even a **Full GC**. With concurrent collectors such as ZGC, allocation pressure can outpace reclamation, leading to stalls while waiting for GC progress.

**Therefore:** inspect **allocation stalls/failures**, GC pauses, CPU, and service latency together.

## 5. Why Is the Live Set a Decisive Factor?

### 5.1. Live Set Reduces Long-Term Free Space

Suppose two applications have `-Xmx=4GiB` and both allocate `600MiB/s`:

| Characteristic | Application A | Application B |
| --- | --- | --- |
| Xmx | 4 GiB | 4 GiB |
| Baseline live set | ~1 GiB | ~3.2 GiB |
| Simple Xmx–live difference | 3 GiB | 0.8 GiB |
| Churn workload | 600 MiB/s | 600 MiB/s |
| Burst tolerance | Relatively spacious | Runs out of headroom much more easily |
| Risk | GC CPU if churn is too high | Stall/evacuation failure/Full GC/OOM if reclamation falls behind |

This is a **hypothetical model**, not a benchmark comparing two collectors. B has far less free space for the exact same allocation rate. To fix p99, increasing `-Xmx` (when the OS allows), **reducing live retention**, or bounding bursts can be far more effective than merely lowering a pause target.

### 5.2. Live Set Affects Total GC Work

The collector must trace, copy, relocate, or mark live objects according to its algorithm. A larger live set can increase costs for tracing, remembered sets, relocation, scanning, or promotion. The exact impact **depends on the collector**:

- **G1:** evacuation of live objects in the collection set happens during pauses; more live data in collected regions can lengthen copying and make pause goals harder to meet.
- **ZGC:** most heavy work runs concurrently, so STW pauses depend far less on total heap size, though CPU/bandwidth for concurrent work and headroom must still be sufficient.
- **Shenandoah:** also aims to shorten pauses via concurrent work; evaluate throughput, headroom, and actual JDK/build support.

**There is no universal rule that “at a large live set, one collector is always slower than another”.** You must measure under equivalent workloads, CPU, and heap.

### 5.3. Live Set Is Not Just Caches

Common causes include:

- Too many in-flight requests or unbounded queues;
- Caches without size bounds or TTL, accidentally retaining reference graphs;
- Long-lived `ThreadLocal` values or unregistered listeners;
- Batches buffering entire datasets instead of streaming;
- Very large ORM entity graphs, JSON trees, or file buffers;
- Long-lived session or connection state;
- Long-lived classloaders or plugin registries;
- Soft/weak references have different semantics from strong references and do not replace capacity planning.

## 6. What Does Headroom Include and Exclude?

### 6.1. Numbers That Are Easily Confused

| Measurement | Source / Meaning | Immediately Usable Headroom? |
| --- | --- | --- |
| `-Xmx` / `Runtime.maxMemory()` | Maximum heap limit used by the JVM | No, it is a ceiling |
| `heap.getUsed()` | Currently used heap, including unreclaimed garbage | No, just a snapshot |
| `heap.getCommitted()` | Heap memory committed by the JVM | No, committed memory may already be used |
| `heap.getMax()` | Heap max per MXBean, may be `-1` if undefined | No, just a ceiling |
| `Xmx-used` | Arithmetic difference between ceiling and used | **Optimistic estimate**, does not subtract GC reserves |
| After-GC occupancy | Closer to retained/live footprint | Not necessarily exact whole-heap live set |
| `RSS` / container `memory.current` | Actual resident memory at OS/cgroup level | Includes heap + many native/off-heap segments |
| Native allocations / direct buffers | Memory outside the Java heap | Does not directly reduce `Xmx-used` yet still consumes process/container RAM |
| Cgroup hard memory limit | Total container memory ceiling | Not heap-only; OOM kill can occur before heap reaches Xmx |

### 6.2. Committed Differs from Used and Max

~~~text
Xmx (maximum heap)             8 GiB
Current committed heap         5 GiB
Current used heap              4 GiB
Committed - used difference    1 GiB
Xmx - used difference          4 GiB

Yet the app also has native memory, GC reserves, page commitment,
container memory pressure, and collector-specific limits.
~~~

**Illustrative data.** Do not treat 4 GiB as a “free cushion” that can be safely allocated without constraint. Inside a Linux container, the heap can commit further and be killed by the pod memory limit before Java ever throws `OutOfMemoryError`.

### 6.3. Leave Headroom for GC, Not Just Business Data

G1 needs destination regions when **evacuating live objects**. ZGC needs enough space for the application to continue allocating while **concurrent marking/relocation** runs. Sizing `Xmx ~= live set` leaves the collector no room to make progress just when workload rises.

There is no **fixed headroom percentage** that guarantees 99.9th latency. 20%, 30%, or 50% are only initial sizing examples; actual workload, CPU allocation concurrency, GC cycle time, and bursts determine what is required.

## 7. A Headroom Budget Model for Concurrent GC

A guiding calculation:

\[
 H_{\mathrm{needed}} \gtrsim
 A_{\mathrm{peak}} \times T_{\mathrm{reclaim}}
 + B_{\mathrm{burst}}
 + R_{\mathrm{collector}}
\]

Where:

- `A_peak`: peak allocation rate over an appropriate window;
- `T_reclaim`: duration the system must sustain before GC reclaims enough reusable space;
- `B_burst`: cushion for bursts, queues, and unmodeled live-set growth;
- `R_collector`: collector-specific reserve/fragmentation/evacuation margin;
- The `\gtrsim` sign indicates a **conservative estimate**, not a contract or exact predictive formula.

**Warning:** Within a GC cycle, the collector may reclaim incrementally while the application keeps allocating; a simple multiplication does not accurately simulate all memory flows. Use it to **choose initial parameters for testing**, then validate with **GC logs, JFR, p99, and failure metrics**.

### Hand-Calculated Example

Suppose:

- `Xmx = 8 GiB`;
- Baseline live set near `4.5 GiB`;
- Peak allocation `A_peak = 1 GiB/s`;
- Takes about `1.5 s` before enough free space is reclaimed in a bad case;
- Extra burst/collector cushion of `1 GiB`.

Simple budget: `1 × 1.5 + 1 = 2.5 GiB`. The `8 − 4.5 = 3.5 GiB` gap *looks* like it has spare room; however, after subtracting working garbage/current occupancy and real reserves, the outcome still depends on the collector. You must measure individual phases and container limits.

**Do not plug p99 GC pause into `T_reclaim`**: a concurrent collector can work for 1–3 seconds with tiny pauses, so the time until sufficient reclamation completes differs from STW pause duration.

## 8. Four Scenarios with the Same Heap but Different Behavior

| Allocation Rate | Live Set | Headroom | Likely Consequence |
| --- | --- | --- | --- |
| Low | Small | Ample | GC pressure is usually low |
| High | Small | Ample | More frequent Young GCs, higher GC CPU; not necessarily OOM |
| Low | Large | Tight | Little free memory, sensitive to bursts/caches |
| High | Large | Tight | **High risk:** stalls, eviction/evacuation failure, Full GC/OOM |
| Bursty high | Moderate | Rapidly shifting | Average metrics can hide spikes; need peak windows |
| Normal | Growing after-GC live set | Steadily shrinking headroom | Cache growth, backlog, or memory retention requires investigation |

Two applications with the same “60% average heap used” still face very different risks if one experiences 10x allocation bursts and slower GC reclamation.

## 9. G1 GC in Java 11: How Does It View Allocation and Live Data?

**G1** is the common default collector on server-class HotSpot Java 11, aimed at balancing throughput and a pause-time goal. It partitions the heap into **regions**, collects via **young/mixed collections**, and performs some concurrent work alongside **STW** phases. <i>“Low-pause” must not be mistaken for a real-time guarantee.</i>

### 9.1. High Allocation → Young Collections

With many short-lived objects:

- Eden fills faster;
- Young collections can happen more frequently;
- Surviving objects are copied to survivor/old depending on age/policy;
- GC incurs CPU cost and pauses; if both high throughput and low p99 are required, monitor both.

`-XX:MaxGCPauseMillis` is a **soft pause target** for G1, **not a hard SLA**. Too low a value can alter young-gen sizing and GC frequency, increasing overhead without fixing an oversized live set.

### 9.2. Large Live Set Makes Evacuation Harder

During pauses, G1 generally **copies live objects** into new regions. Without enough destination regions, the collector can hit an **evacuation failure**. Under sustained pressure, it may fall back to a Full GC/compaction with pauses much longer than normal.

**Signals to watch for:** GC logs showing evacuation failures, Full GC, to-space/region pressure, high old occupancy, promotion pressure, and humongous allocations. Exact log wording depends on JDK version.

### 9.3. Humongous Objects

G1 handles **humongous objects** exceeding a region-based threshold specially. Many very large arrays/objects can:

- Span and occupy multiple whole regions;
- Increase old-generation pressure and fragmentation;
- Make finding contiguous regions harder;
- Increase Full GC risk when the heap nears capacity.

Do not inspect only total used heap while ignoring **object size distributions** and GC logs. Limit very large allocations on hot paths via streaming, chunking, or bounded buffers when feasible; do not pool huge arrays if pooling pointlessly inflates the live set.

### 9.4. What Should You Try Before Tuning Flags?

1. Verify the GC collector/version and actual workload.
2. Measure allocation rate, after-GC live set, and occupancy/headroom.
3. Inspect the sequence of events preceding Full GC/evacuation failures.
4. Reduce unnecessary retained data and bound queues/caches.
5. Inspect batch sizes, object lifetimes, and humongous allocations.
6. Increase `Xmx` **within container limits** and benchmark if lack of headroom is the cause.
7. Only then tune G1 flags using **documentation for the exact JDK version**; do not copy flag sets from old blog posts.

**Do not treat Java 8-era G1 defaults as unchanging defaults in newer JDKs.** Heuristics and defaults evolve across releases.

## 10. ZGC on Modern JDKs: Very Short Pauses Still Require Headroom

**ZGC** is a low-latency collector performing most heavy work concurrently with the application. Oracle documentation stresses two things when sizing `-Xmx`:

1. The heap must hold the **live set**;
2. There must be **headroom** for the application to allocate while GC is running.

If the allocation rate exceeds GC's reclamation rate or bursts exceed the reserve, the application can hit **allocation stalls**. Thus a chart showing “tiny max GC STW pauses” **does not prove good end-to-end p99**.

### 10.1. Current Generational ZGC

Since **JDK 24**, ZGC is **generational**; non-generational mode has been removed and `-XX:+ZGenerational` is no longer a current flag. On newer JDKs supporting ZGC, select `-XX:+UseZGC` per runtime documentation. Do not tell Java 11 users to add flags from the Java 21 transition era, nor assume every Java 11 build's ZGC matches modern generational ZGC.

For **Java 11**, the exercises were tested using **G1**, because ZGC availability and experimental status vary by update, vendor, and OS. Only use ZGC on a runtime officially supported/approved for your system; verify with `java -version` and that JVM's help flags.

### 10.2. Xmx and SoftMaxHeapSize

On ZGC releases supporting `-XX:SoftMaxHeapSize`:

- `-Xmx` is the **hard maximum** of the Java heap;
- `SoftMaxHeapSize` is a **soft target** ZGC tries to stay below;
- When needed to prevent allocation stalls, ZGC may use more heap **above the soft max without exceeding Xmx**;
- Do not configure soft max assuming the collector will **never** exceed it.

Example on a modern ZGC JDK **verified to support it**:

~~~bash
java -XX:+UseZGC -Xmx5g -XX:SoftMaxHeapSize=4g -jar app.jar
~~~

**Illustrative command**, not unconditionally applicable to Java 11 or an app/OS lacking ZGC support. You must still ensure the container has enough RAM for heap plus native memory.

### 10.3. GC Threads Need CPU to Reclaim

ZGC runs concurrent GC threads. If the CPU budget is very tight, GC may not progress fast enough ahead of allocation bursts; raising `Xmx` is not the only remedy. Adjusting concurrent thread counts can help some workloads but takes CPU from mutators. **Do not tune `ConcGCThreads` by guesswork**: measure throughput, GC CPU, allocation stalls, and p99.

## 11. Shenandoah: Similar Principles, Availability Depends on Distribution

**Shenandoah** also aims to reduce pauses via concurrent work and faces practical risks when **allocation rates are high, free-set/headroom is low, or GC falls behind mutators**. However, it is not present in every JDK distribution or platform; certain flags and implementation modes vary by version.

For Java 11 learning goals:

- Use **G1** for portable exercises on HotSpot Java 11;
- Before trying Shenandoah, verify **distribution/version/OS** and support status first;
- Do not rely on a Shenandoah-enabling command from an old guide if a newer runtime has changed;
- Compare using identical **workload, heap/native memory limits, CPU quota, warm-up, and latency SLOs**.

**Switching collectors is not recommended as the first response to a retention leak or unbounded queue.** Regardless of collector, still-reachable objects cannot be arbitrarily deleted by GC.

## 12. Relationship with CPU, Throughput, and Tail Latency

Low-latency GC is part of a balanced system:

| When You Change | Usually Helps | Possible Trade-Off |
| --- | --- | --- |
| Reduce unnecessary allocations | Less GC work/churn | Added complexity if over-optimized |
| Bound caches/queues | Stabilizes live set and headroom | Cache misses, throughput or burst handling to verify |
| Increase Xmx sensibly | More headroom, lower stall/Full GC risk | Memory cost, container OOM if physical RAM is lacking |
| Use a more concurrent collector | Usually shorter STW pauses | More GC CPU/concurrent work, throughput trade-off |
| Lower G1 pause target | GC tries to shorten individual pauses | More frequent pauses/overhead; target not guaranteed |
| Reduce batch size | Peak live set and peak allocation | May increase per-item overhead |
| Increase workers / parallel requests | Throughput when resources suffice | More live request objects, allocation bursts, GC/CPU pressure |
| Controlled object pooling | Reduces certain expensive allocations | Increases live set, contention, memory retention |
| Enable JFR profiling / allocation instrumentation | Finds hotspots | Recording CPU/disk overhead |

**Only optimize after defining target metrics**: p99 response time, max pause, allocation stall frequency, throughput, RPS, CPU cost/request, memory footprint, and OOM risk. Improving “GC pause p99” may not improve “HTTP p99” if allocation stalls or downstream I/O are the real bottleneck.

## 13. Measuring Allocation Rate: Distinguishing Sources and Limitations

### 13.1. Practical Ways to Measure

- **JFR allocation events/sampling:** identifies allocation hotspots/classes/stacks. `jdk.ObjectAllocationSample` or TLAB allocation-related events may be supported depending on version; do **not** assume raw event counts equal total allocated objects.
- **GC logs:** show heap occupancy transitions, young collections, and patterns; can estimate allocation churn when you understand the collector, though not automatically every exact allocated byte in an interval.
- **HotSpot `ThreadMXBean`:** `com.sun.management.ThreadMXBean.getThreadAllocatedBytes(...)` can measure bytes allocated by a specific thread; this is a conditional JDK extension, not portable across every JVM.
- **Application instrumentation:** counts requested payload array buffers/objects known to code; does **not** accurately reflect all object overhead or JIT-eliminated allocations.
- **Profilers:** some tools support allocation sampling and weighted estimates; check each profiler's semantics.

**Remember to distinguish “attempted payload bytes” from “actual allocated heap bytes”.** Every Java array also carries headers, alignment, and metadata; JIT compilation can eliminate allocations, and GC itself may perform internal allocations.

### 13.2. Measurement Windows

~~~text
t0 ---- 1 second ---- t1
Thread allocated bytes(t1) - bytes(t0) = allocated bytes in window

MiB/s = (deltaBytes / 1_048_576) / (deltaNanos / 1e9)
~~~

Measuring over a few microseconds lets JIT compilation, clock resolution, scheduler noise, and warm-up wildly distort values. Use multiple intervals, percentiles, and representative traffic, focusing on meaningful **peak-rate** windows.

### 13.3. Do Not Infer “0 Allocations” from JFR When Sampling Is Off

If a profile recording disables allocation events, or thresholds/sampling miss them, the file may show no allocation samples even while the application continuously creates objects. Record **metric unavailable** rather than claiming the allocation rate is zero.

## 14. Measuring Live Set: After-GC Occupancy Is Only a Proxy

There are three distinct measurement steps:

1. **Instant snapshot**: `MemoryMXBean.getHeapMemoryUsage().getUsed()`; easy to obtain, but includes uncollected dead objects.
2. **After-GC occupancy/trend**: GC logs and JFR `GCHeapSummary`, graphed across many cycles during long-running steady traffic. This is a better proxy for live-set pressure, though imperfect.
3. **Retained object graph**: heap dumps and paths-to-GC-roots when you need to find **who** holds references; this can cause pauses, heavy I/O, and capture sensitive data.

### An Illustrative Distinction

If heap before GC is `2.7GiB` and after a GC is `0.9GiB`, roughly `1.8GiB` was reclaimed or shifted by phase. That does not mean all 1.8 GiB of objects came from one specific method. If after-GC climbs from 0.9 → 1.2 → 1.6 GiB over several hours under identical workload, check **cache growth, queue backlog, or leaks**.

### System.gc() Is Not a Production GC Tuning Tool

You may use `System.gc()` **in a controlled fixture** to request a collection before a snapshot, though the JVM may ignore it or handle it differently; in production it can trigger long pauses, including a Full GC. **Do not call System.gc periodically** to “reclaim headroom” instead of fixing allocation or retention.

## 15. Measuring Headroom: Java Heap Is Not All of RAM

### MemoryMXBean

~~~java
MemoryUsage usage =
        ManagementFactory.getMemoryMXBean()
                .getHeapMemoryUsage();

long used = usage.getUsed();
long committed = usage.getCommitted();
long max = usage.getMax();

long optimisticHeadroom =
        max < 0 ? -1 : Math.max(0, max - used);
~~~

**Illustrative snippet** inside a method; requires imports `java.lang.management.ManagementFactory` and `MemoryUsage`. `max=-1` means the JVM does not report a defined maximum for that memory pool/heap in that context, so do not subtract directly.

### Why Can OOM Kill Still Happen with Positive Headroom?

For example, container memory limit `=2GiB`, `-Xmx=1.8GiB`, plus:

- Code cache, metaspace/class metadata;
- Thread stacks/native memory;
- Direct ByteBuffers, compression/native libraries;
- JIT, GC metadata, memory-mapped files;
- I/O buffers and other process overhead.

The JVM can be OOM-killed by the OS/cgroup even before the Java heap reaches `Xmx`. Thus **container memory headroom** is a separate problem. Measure `RSS`/cgroup usage, native memory tracking (if enabled), non-heap metrics, and hard limits.

### Native Memory Tracking Is Supplementary Data

On supporting HotSpot JDKs, Native Memory Tracking (NMT) provides breakdowns of tracked native allocations. It generally must be enabled at startup and carries overhead; it must not be assumed to count all native allocations from every external library.

**Do not look only at a “heap used” chart and push Xmx right up against the container limit.**

## 16. Java 11 Demo: Same 192 MiB Allocations, Different Live Sets

This lab uses **G1 with `-Xmx96m`**. Both phases allocate **3,072 arrays × 64 KiB = 192 MiB of payload bytes**. However:

- **Transient phase:** does not retain the arrays after the loop, so once GC has a chance to reclaim, the fixture's retained payload is 0.
- **Retained phase:** retains **one in every 16 arrays**, equal to **192 × 64 KiB = 12 MiB** of payload reachable from a static `List`.
- **Release phase:** clears the references in the list and requests GC for test purposes.

Do **not** use this as a collector-comparison benchmark: the workload is synthetic, brief, has no request p99, and `System.gc()` appears only for the fixture.

Create file **`GcHeadroomLab.java`**:

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public class GcHeadroomLab {
    private static final int CHUNK = 64 * 1024;
    private static final int COUNT = 3_072;       // 192 MiB / phase
    private static final int KEEP_EVERY = 16;     // 12 MiB retained
    private static final long MIB = 1024L * 1024L;

    private static final List<byte[]> RETAINED = new ArrayList<>();
    private static volatile byte[] escape;

    private static long collectionCount() {
        long count = 0;
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            long value = bean.getCollectionCount();
            if (value >= 0) {
                count += value;
            }
        }
        return count;
    }

    private static long allocate(boolean keepSome) {
        long start = System.nanoTime();

        for (int i = 0; i < COUNT; i++) {
            byte[] block = new byte[CHUNK];
            block[0] = (byte) i;
            block[block.length - 1] = (byte) (i >>> 8);

            // Volatile write keeps allocations observable.
            escape = block;

            if (keepSome && i % KEEP_EVERY == 0) {
                RETAINED.add(block);
            }
        }

        escape = null;
        return System.nanoTime() - start;
    }

    private static void snapshot(String label) {
        MemoryUsage heap =
                ManagementFactory.getMemoryMXBean()
                        .getHeapMemoryUsage();

        long max = heap.getMax();
        long used = heap.getUsed();

        String headroom = max < 0 ? "unknown"
                : String.format(Locale.ROOT, "%.1f",
                        Math.max(0L, max - used) / (double) MIB);

        System.out.printf(Locale.ROOT,
                "%s.usedMiB=%.1f%n",
                label, used / (double) MIB);
        System.out.println(
                label + ".approxHeadroomMiB=" + headroom);
    }

    private static void requestedGcForDemo()
            throws InterruptedException {
        // Fixture only: not recommended in production.
        // The JVM may ignore or handle System.gc() differently.
        System.gc();
        Thread.sleep(150);
    }

    public static void main(String[] args) throws Exception {
        long max = ManagementFactory.getMemoryMXBean()
                .getHeapMemoryUsage().getMax();

        System.out.printf(Locale.ROOT,
                "heap.maxMiB=%.1f%n", max / (double) MIB);

        long before = collectionCount();
        long transientNanos = allocate(false);
        requestedGcForDemo();

        System.out.println(
                "transient.requestedPayloadMiB=192");
        System.out.println(
                "transient.retainedPayloadMiB=0");

        System.out.printf(Locale.ROOT,
                "transient.payloadRateMiBps=%.1f%n",
                192.0 / (transientNanos / 1_000_000_000.0));

        System.out.println(
                "transient.gcCountDelta="
                        + (collectionCount() - before));
        snapshot("transient");

        before = collectionCount();
        long retainedNanos = allocate(true);
        requestedGcForDemo();

        long retainedBytes =
                (long) RETAINED.size() * CHUNK;

        System.out.println(
                "retained.requestedPayloadMiB=192");
        System.out.println(
                "retained.retainedPayloadMiB="
                        + retainedBytes / MIB);

        System.out.printf(Locale.ROOT,
                "retained.payloadRateMiBps=%.1f%n",
                192.0 / (retainedNanos / 1_000_000_000.0));

        System.out.println(
                "retained.gcCountDelta="
                        + (collectionCount() - before));
        snapshot("retained");

        RETAINED.clear();
        requestedGcForDemo();

        System.out.println(
                "release.retainedPayloadMiB=0");
        snapshot("release");
    }
}
~~~

### Compiling and Running

~~~bash
javac --release 11 GcHeadroomLab.java
java -Xms96m -Xmx96m -XX:+UseG1GC GcHeadroomLab
~~~

If using JDK 11 directly, `javac GcHeadroomLab.java` is also valid. The 96 MiB `-Xms/-Xmx` is a **test-harness size**, not guidance to use a 96 MiB heap for every application. In production, size the heap based on live set, allocation bursts, and native/container memory budgets.

### Verified Stdout Run on a HotSpot JDK

~~~text
heap.maxMiB=96.0
transient.requestedPayloadMiB=192
transient.retainedPayloadMiB=0
transient.payloadRateMiBps=9068.8
transient.gcCountDelta=5
transient.usedMiB=1.5
transient.approxHeadroomMiB=94.5
retained.requestedPayloadMiB=192
retained.retainedPayloadMiB=12
retained.payloadRateMiBps=12212.5
retained.gcCountDelta=4
retained.usedMiB=13.5
retained.approxHeadroomMiB=82.5
release.retainedPayloadMiB=0
release.usedMiB=1.5
release.approxHeadroomMiB=94.5
~~~

**This is the stdout of ONE verified run, not invariant output:** MiB/s, GC counts, usedMiB, and headroom will vary with hardware, JIT, JVM, OS, and how `System.gc()` is handled. The lines **requestedPayloadMiB=192**, **transient.retainedPayloadMiB=0**, **retained.retainedPayloadMiB=12**, and **release.retainedPayloadMiB=0** follow directly from fixture logic and can be asserted in code.

### Valid Conclusions from the Experiment

1. Both phases requested **192 MiB of payload** in arrays even though max heap was only **96 MiB**. There is **no contradiction** because transient objects can be reclaimed and memory reused multiple times.
2. The transient phase keeps no references after the loop; the used heap snapshot after requesting GC in that run was ~1.5 MiB.
3. The retained phase keeps 12 MiB of payload; used heap after requesting GC in that run was ~13.5 MiB, higher due to live retained objects.
4. When live data increases, the snapshot's `Xmx-used` shrinks (~94.5 → ~82.5 MiB), yet **this is optimistic arithmetic headroom**, not guaranteed allocatable space.
5. After clearing references, used heap dropped in the test run; actual reclamation still depends on GC and is not guaranteed immediately upon `clear()`.
6. Both `payloadRateMiBps` figures measure the rate of **requested byte-array payload**, not all JVM allocations; auxiliary objects, JIT effects, and alignment are not reflected.
7. `gcCountDelta` from `GarbageCollectorMXBean` is only the counter of reporting collectors; it does not measure exact pauses, GC CPU, or all concurrent phases.
8. `System.gc()` is called solely to take a post-request snapshot in the lab. The JVM may ignore or handle it differently, and it should not be called periodically in production code.

**To measure a thread's allocated bytes more accurately on HotSpot**, use the next example.

## 17. Java 11 Demo: Measuring Thread Allocated Bytes via MXBean

`com.sun.management.ThreadMXBean` is a **HotSpot/JDK management extension** (not guaranteed by every JVM). When supported, `getThreadAllocatedBytes(threadId)` returns bytes allocated by a specific Java thread; subtracting two samples on the same thread and dividing by elapsed nanoseconds estimates **MiB/s**.

Create file **`ThreadAllocationRateDemo.java`**:

~~~java
import java.lang.management.ManagementFactory;

public class ThreadAllocationRateDemo {
    private static volatile byte[] escape;

    public static void main(String[] args) {
        java.lang.management.ThreadMXBean platform =
                ManagementFactory.getThreadMXBean();

        if (!(platform instanceof com.sun.management.ThreadMXBean)) {
            System.out.println("threadAllocation.supported=false");
            return;
        }

        com.sun.management.ThreadMXBean bean =
                (com.sun.management.ThreadMXBean) platform;

        if (!bean.isThreadAllocatedMemorySupported()) {
            System.out.println("threadAllocation.supported=false");
            return;
        }

        if (!bean.isThreadAllocatedMemoryEnabled()) {
            bean.setThreadAllocatedMemoryEnabled(true);
        }

        long id = Thread.currentThread().getId();
        long before = bean.getThreadAllocatedBytes(id);
        long start = System.nanoTime();

        for (int i = 0; i < 2048; i++) {
            byte[] a = new byte[64 * 1024];
            a[0] = (byte) i;
            escape = a;
        }

        escape = null;
        long elapsed = System.nanoTime() - start;
        long after = bean.getThreadAllocatedBytes(id);

        if (before < 0 || after < before) {
            System.out.println("threadAllocation.available=false");
            return;
        }

        double rate = (after - before)
                * 1_000_000_000.0 / elapsed
                / (1024.0 * 1024.0);

        System.out.println("threadAllocation.supported=true");
        System.out.println(
                "threadAllocation.bytesPositive=" + (after > before));
        System.out.println(
                "threadAllocation.rateMiBpsPositive=" + (rate > 0));
    }
}
~~~

Compile and run:

~~~bash
javac --release 11 ThreadAllocationRateDemo.java
java -Xmx96m ThreadAllocationRateDemo
~~~

Verified stdout on a HotSpot runtime supporting the thread allocation MXBean:

~~~text
threadAllocation.supported=true
threadAllocation.bytesPositive=true
threadAllocation.rateMiBpsPositive=true
~~~

**Do not assume these three lines are invariant across every JVM**: the code checks `instanceof` and `isThreadAllocatedMemorySupported()`, and unsupported JVMs will print `supported=false`. Enabling tracking may be subject to policies, permissions, or overhead; production code must check errors and support availability.

### Measurement Limitations

- This is the **allocation of the measured thread**, not total process allocation when multiple threads run.
- MiB/s over a brief 2,048-allocation loop can be abnormally high due to microbenchmark warm-up, cache, or JIT; do not use it for capacity planning.
- Does not measure live set or heap retention.
- When JIT escape analysis eliminates an allocation, the measured total may be lower than the `new` statements in source; the fixture uses `volatile escape` to keep allocations observable.
- Some JVMs do not support this extension or disallow enabling tracking; use JFR/profilers/metrics instead.
- For production reporting, sample over meaningful intervals on **target threads** and observe CPU, GC, and p99 simultaneously.

## 18. GC Unified Logging Since Java 11

Java 11 uses **Unified JVM Logging**, for example:

~~~bash
java -Xms96m -Xmx96m -XX:+UseG1GC -Xlog:gc*,safepoint=info GcHeadroomLab
~~~

This command has been verified **for JVM logging syntax** on a local JDK. To write to a file in a real system:

~~~bash
java -Xms96m -Xmx96m -XX:+UseG1GC -Xlog:gc*,safepoint=info:file=gc.log:uptime,level,tags GcHeadroomLab
~~~

**Illustrative command**: ensure the directory is writable and configure file rotation/retention for long runs. Do not make `gc*=trace` log volume a production default.

### Reading GC Log Output Correctly

A line like:

~~~text
GC(12) Pause Young (Normal) (G1 Evacuation Pause) 75M->30M(96M) 3.5ms
~~~

**Illustrative formatting example, not measured stdout**:

- `75M`: used before GC;
- `30M`: used after GC;
- `96M`: heap size in the log at that point;
- `3.5ms`: pause recorded for that event.

Do not treat `30M` as the perfect live set for the whole process forever; consider collector/event semantics, other cycles, and workload. Still, an after-GC occupancy chart is very useful for spotting live-set pressure.

### Warning Signs

- More frequent Young GCs at the same RPS;
- After-GC occupancy creeping upward over time;
- Rising old generation/promotions and concurrent marking failing to finish in time;
- G1 evacuation failures or Full GCs;
- GC pauses longer than the SLO;
- Allocation stalls on concurrent collectors;
- Container memory pressure/RSS climbing even though heap usage looks normal.

Exact event names and phrases differ across G1, ZGC, and JDK updates; always verify `java -version` and the GC log format of the target runtime.

## 19. JFR: Observing Allocation and Live Set Over Time

JFR is well suited for recording timestamped events with controlled overhead:

- `jdk.GarbageCollection` and `jdk.GCPhasePause`/phase events for GC timelines and pauses;
- `jdk.GCHeapSummary` for heap snapshots around GC, usually including `heapUsed`/`gcId`/`when` depending on schema;
- `jdk.ObjectAllocationSample` or allocation-related events supported on the JDK release to locate **allocation sites**;
- `jdk.CPULoad` and execution samples to see whether GC and the application contend for CPU in the same window;
- Custom events can add checkpoints for queue/backlog growth or bursts.

**Do not convert raw event counts directly into bytes/s** if the event is sampled or threshold-based. Follow the exact event schema, weights, and tool semantics.

### Configuring a Bounded Recording on a Running JVM

~~~bash
jcmd <PID> JFR.start name=GCDiagnostics settings=profile duration=60s filename=/secure/gc-diagnostics.jfr
~~~

**Illustrative command**; requires an attachable JVM, valid PID, file permissions, and overhead evaluation. `settings=profile` suits short investigations, whereas `default` is usually better for bounded continuous diagnostics.

### Reading the File

~~~bash
jfr summary /secure/gc-diagnostics.jfr
jfr print --events jdk.GarbageCollection /secure/gc-diagnostics.jfr
jfr print --events jdk.GCPhasePause /secure/gc-diagnostics.jfr
jfr print --events jdk.GCHeapSummary /secure/gc-diagnostics.jfr
~~~

`JDK Mission Control` is a separately distributed JFR analysis GUI; it helps inspect GC pauses, allocations, and CPU by **time window** and spot pressure phases. Do not assume the default JFR recording captures every allocation site; check event settings.

## 20. Headroom and Container Memory: Two Levels of “Survival”

### Same Xmx, Different OS Limits

Suppose two pods both configure `-Xmx=4GiB`:

- Pod A has a 6 GiB cgroup memory limit and 700 MiB native memory usage;
- Pod B has a 4.3 GiB limit while native usage can exceed 500 MiB.

Even with identical Java heap headroom, B is far more likely to hit a container OOM kill as the heap commits further. Therefore:

1. Verify the JVM sees the cgroup/container limit accurately;
2. Monitor process RSS, cgroup usage, and peak;
3. Measure native memory, direct buffers, metaspace, and thread stacks;
4. Choose `Xmx` large enough for live set + GC headroom yet **not consuming all container memory**;
5. Consider adjusting worker count, stack size, or native libraries when they impact RAM;
6. Do not raise heap reflexively if the process is already near the hard memory limit.

### Xms and Xmx Serve Different Purposes

- `-Xmx`: maximum heap; the ceiling for allocation headroom.
- `-Xms`: JVM's initial/minimum heap commitment policy; affects startup, commit/uncommit latency, and footprint.
- `-Xms=-Xmx` can help some benchmarked low-latency workloads, but increases committed footprint and container pressure.
- Modern ZGC offers uncommit and adaptive heap sizing mechanisms depending on JDK version; weigh latency vs. footprint rather than applying the same flags everywhere.

**Raising Xmx does not fix a memory leak**; it only delays heap exhaustion if the retained graph grows unboundedly.

## 21. Runbook: Investigating Allocation Pressure and Headroom

### Step 1 — Confirm the Problem

Measure **p95/p99 service latency**, max/p99 GC pauses, throughput, CPU%, after-GC heap, allocation rate/bursts, and OOM/restart counts.

If p99 is high without coinciding with GC/stalls, do not automatically blame GC: it could be DB, network, locks, queues, or CPU scheduling.

### Step 2 — Determine the Live Set

- Observe after-GC occupancy over many GC cycles after warm-up;
- Compare against RPS and counts of sessions, connections, and cached records;
- Look for an unrecoverable upward trend;
- If you need to know what holds references, take a controlled heap dump and inspect GC roots.

### Step 3 — Measure Windowed Allocation Rate

- Start with 1–5 second windows around spikes and baseline periods;
- Use appropriate JFR allocation/profiler tools or HotSpot thread allocated bytes;
- Separate short-lived churn from long-lived promotions;
- Check correlation with requests/s and serialized payload sizes.

### Step 4 — Determine Practical Headroom

- Compute `Xmx−used` as an indicator, not as guaranteed free bytes;
- Check G1 region/evacuation/humongous space or concurrent-collector allocation stalls;
- Check native and cgroup limits;
- Inspect concurrent GC cycle duration and burst rates.

### Step 5 — Intervene by Root Cause

- Excessive allocation: cut temporary object churn after profiling, limit batch sizes, stream instead of materializing;
- Excessive live set: bound caches/queues, add TTLs, clean up ownership, reduce in-flight requests;
- GC needs more space: consider raising Xmx within container budget;
- Collector / GC concurrency: test collector options/tuning based on JDK and CPU support;
- Low CPU quota: check whether GC CPU is competing with requests;
- Evaluate load shedding/backpressure to smooth bursts when resources are tight.

### Step 6 — Benchmark and Roll Out Safely

- Compare against baseline at the same RPS, payload distribution, CPU quota, and container limits;
- Warm up JIT, caches, and connection pools first;
- Run steady state **and bursts** long enough to expose delayed retention;
- Measure p99, throughput, GC pauses, stalls, Full GCs, after-GC heap, allocation rate, and RSS;
- Set rollback guardrails if OOM, latency, or throughput regress.

## 22. Four Illustrative Scenarios

### A. High Churn, Low Live Set

A JSON service allocates 1.5 GiB of short-lived objects per second; after-GC live set is only 500 MiB. With generous heap headroom, the collector can stay stable yet still burn GC CPU/throughput. Focus on optimizing **hot allocation sites** and avoid unbounded pooling that inflates the live set.

### B. Moderate Churn, Live Set Growing Hourly

An unbounded cache causes after-GC occupancy to climb 0.8 → 1.5 → 2.2 GiB under Xmx=3 GiB. Even though average allocation rate stays flat, headroom shrinks over time. Increasing heap only delays the failure; fix the object retention policy.

### C. Allocation Bursts and a Concurrent Collector

An application normally has 2 GiB of headroom, but a batch job spikes allocation severalfold for 2 seconds and GC cannot reclaim fast enough. Even though all pauses stay very short, allocation stalls and request p99 can spike. Reduce concurrency/batch size or raise headroom sensibly based on measurements.

### D. G1 Full GC When Old Generation Fills

Large old live set, many humongous allocations, and concurrent marking fails to finish in time. G1 can hit evacuation failures or a Full GC. Do not just tweak pause targets; inspect allocations/promotions, live data, humongous objects, and evacuation target space before tuning.

All scenario figures are **hypothetical** to illustrate relationships, not standard collector benchmark results.

## 23. Common Errors and Misconceptions

| Misconception | Why It Is Wrong | How to Correct It |
| --- | --- | --- |
| “High allocation rate means memory leak.” | Objects can simply die quickly | Check after-GC live set and references |
| “Heap used = live set.” | Used includes unreclaimed garbage | Track after-GC trend, heap dump when needed |
| “`Xmx-used` is guaranteed allocatable headroom.” | GC reserves, fragmentation, concurrent work, cgroups | Measure GC events and actual failures |
| “Heap still has free space, so the pod won't OOM kill.” | Native/OS/cgroup memory has separate limits | Measure RSS/non-heap/cgroups |
| “Low pauses = low HTTP p99.” | Allocation stalls, CPU, I/O, locks still cause latency | End-to-end latency + stall events |
| “Just increasing `Xmx` fixes a leak.” | References are still retained | Fix ownership/retention |
| “Full GC is a collector bug.” | Can stem from oversized live set or evacuation failure | Inspect root cause and workload |
| “Lowering `MaxGCPauseMillis` guarantees short pauses.” | It is a soft G1 target | Benchmark and watch trade-offs |
| “ZGC needs no headroom because it is concurrent.” | Mutators keep allocating during GC | Account for peak allocation, cycle time, reserves |
| “Modern ZGC needs `-XX:+ZGenerational`.” | Flag was removed in JDK 24 | Use current JDK flags |
| “Shenandoah exists on every JDK 11.” | Availability varies by vendor/build | Check `java -version`/supported collectors |
| “Java 8-style GC logs are standard on Java 11+.” | Java 9+ uses unified logging | Use `-Xlog` |
| “One `System.gc()` gives the exact live set.” | JVM may ignore it or phase behavior differs | Watch trends across cycles; lab only |
| “JFR allocation sample count = total allocations.” | Sampling and thresholds apply | Read schema/weights; use exact metrics when available |
| “One rise in after-GC occupancy = leak.” | Cache warm-up, traffic, GC semantics | Observe trend under comparable load |
| “Microbenchmark MiB/s = production allocation rate.” | JIT/warm-up/short intervals skew numbers | Measure the real application |
| “Object pools always reduce GC pressure.” | Pools can retain live objects and add contention | Bounded pools only after measurement |
| “G1 region size must be set manually.” | Modern heuristics are usually appropriate | Tune only when logs/benchmarks point to it |
| “One fixed headroom % fits all workloads.” | Rates, bursts, and cycle times vary | Model then validate under bursts |
| “Seeing frequent GC means GC caused slow requests.” | Time-window correlation is required | Use JFR/traces/metrics together |

## 24. Testing and Verification Matrix

| Test | Verification Condition | Expectation |
| --- | --- | --- |
| Java 11 compatibility | `javac --release 11` | Demo compiles |
| Identical payload allocation | Two phases of 3,072×64KiB | Prints `requestedPayloadMiB=192` in both |
| Transient retention | Do not store arrays in list | `retainedPayloadMiB=0` |
| Retained fixture | Keep 1/16 arrays | `retainedPayloadMiB=12` |
| Release | `RETAINED.clear()` | Fixture-retained payload returns to 0 |
| GC availability | `GarbageCollectorMXBean` | Does not crash if a bean reports -1 count |
| Heap max | `MemoryUsage.getMax()` | Checks cap/unknown rather than guessing |
| Headroom snapshot | `max-used` | Reported as optimistic, not guaranteed |
| HotSpot thread allocation | `ThreadMXBean` supported | Delta bytes >0 when fixture actually allocates |
| Alternative JVM | Extension unsupported | Prints `supported=false`, does not fake metrics |
| GC logging | `-Xlog:gc*,safepoint=info` | JVM accepts syntax |
| Steady-state traffic | 10–30 minutes or per target | Live set and headroom stabilize |
| Burst traffic | Spike near production peak | No allocation stalls or OOM violating SLO |
| Cache growth | Increase keys/sessions | After-GC occupancy remains bounded |
| Container memory | Xmx + non-heap below limit | No OOM kill, RSS maintains margin |
| G1 evacuation failure | High load, few free regions | Inspect logs, never ignore |
| ZGC test | JDK with Generational ZGC | Check allocation stalls and p99, not just pauses |
| Collector upgrade | JDK update | Re-run with identical workload and quotas |
| JFR analysis | Bounded recording | Transparent event settings and time window |
| Rollback | Canaries/alerts | Stop-rollout criteria if latency or memory worsens |

### Measurements That Must Not Be Hardcoded

GC count, GC time, usedMiB, allocation MiB/s, after-GC occupancy, CPU usage, and JFR event counts **all vary** by OS, JDK, collector, workload, and scheduling. Tests should assert **deterministic fixture logic**, while performance should compare **trends and thresholds under matching conditions**.

## 25. Checklist Before Concluding “GC Is Tuned”

- [ ] Allocation rate covers both average **and burst peaks** over realistic windows.
- [ ] Live set is evaluated via after-GC occupancy **across multiple cycles**.
- [ ] `-Xmx`, committed heap, used heap, and container hard memory limit are known.
- [ ] Headroom covers bursts, GC work, and collector reserves; not just `Xmx≈live set`.
- [ ] Cgroup/RSS/non-heap stay well below limits as heap grows.
- [ ] Actual active GC is known: G1/ZGC/Shenandoah, JDK/vendor/version.
- [ ] New flags are not applied to Java 11, nor legacy flags to modern JDKs.
- [ ] `-Xlog` GC logs or JFR timelines exist with documented settings.
- [ ] p95/p99 service latency is tracked **alongside** GC pauses, stalls, and GC CPU.
- [ ] Entire GC collection duration is not conflated with STW duration.
- [ ] A plan exists to bound caches, queues, and retained references if live set grows.
- [ ] Benchmarks cover steady state, bursts, and long runs to reveal delayed retention.
- [ ] `System.gc()` is not invoked regularly to keep heap low.
- [ ] Unbounded object pools are not introduced merely to cut allocations.
- [ ] Capacity, rollout, and rollback plans exist when changing Xmx or collector.
- [ ] Procedures protect JFR/heap dumps containing sensitive data.

## 26. Self-Check Questions

**Question 1.** A service allocates 10 GiB of objects in one minute, yet after-GC heap stays around 500 MiB. Is that definitely a memory leak?

**No.** Allocation rate can be high while objects die rapidly. You still need to monitor GC CPU/pauses, but a leak requires evidence of unjustified retained objects.

**Question 2.** With `-Xmx=8GiB` and used heap 6 GiB, is the application guaranteed to have exactly 2 GiB safely allocatable?

**No.** That is an optimistic arithmetic gap; collector reserves, fragmentation, regions, memory commitment, and OS/cgroups can reduce actual capacity.

**Question 3.** A collector has 1 ms pauses, yet HTTP p99 spikes to 2 s. Is GC definitely innocent?

**Not yet.** Allocation stalls or GC CPU pressure may be present, though it could also be I/O or locks. Correlated timelines and metrics are needed.

**Question 4.** Increasing the live set from 1 GiB to 3 GiB under the same Xmx and allocation rate affects headroom how?

**It shrinks headroom**, making the system less tolerant of bursts and potentially forcing the collector to reclaim more often or with greater difficulty.

**Question 5.** Why does peak allocation rate matter more than average for tail latency?

**Because** a brief burst can exhaust headroom faster than GC progresses even when the one-minute average looks low.

**Question 6.** Does G1 `MaxGCPauseMillis=50` guarantee every pause is ≤50 ms?

**No.** It is a soft goal; workload, copying live objects, or heap pressure can push pauses higher.

**Question 7.** Why not use `-XX:+ZGenerational` on JDK 24+?

**Because** ZGC is already generational and this transitional flag was removed. Follow the documentation for the current runtime.

**Question 8.** Is `MemoryMXBean.used` after a `System.gc()` call the absolute live set?

**No.** The JVM can handle or ignore the request, and collectors define liveness differently; inspect trends and GC semantics.

**Question 9.** How do you distinguish elevated GC CPU caused by churn from a retained leak?

**Measure** allocation rate, GC CPU, after-GC occupancy, and GC roots when needed. High churn can show a stable live set; a leak shows persistent after-GC growth.

**Question 10.** Should you push Xmx right up to the cgroup memory limit because the heap needs headroom?

**No.** Leave space for native/off-heap memory, threads, metaspace, and OS/kernel overhead.

**Question 11.** Can `ThreadMXBean` accurately measure total allocation for every Java process on every JVM?

**No.** It is a conditional extension measuring selected thread(s), not portable by default.

**Question 12.** What proves tuning succeeded?

**Repeatable results** across end-to-end p99, pauses/stalls, throughput, heap/GC CPU, and resource use under equivalent workloads, without introducing OOM or regressions.

## 27. Current References

1. [Oracle Java 11 — HotSpot Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/11/gctuning/): GC fundamentals, G1, and unified logging in Java 11.
2. [Oracle Java 11 — Garbage-First Garbage Collector](https://docs.oracle.com/en/java/javase/11/gctuning/garbage-first-g1-garbage-collector3.html): G1 regions, live objects, young/mixed GC, evacuation failure, and Full GC.
3. [Oracle Java 11 — Garbage Collector Implementation](https://docs.oracle.com/en/java/javase/11/gctuning/garbage-collector-implementation.html): explains `used-before → used-after (heap size)` logs.
4. [Oracle Java 11 — `java` tool and `-Xlog`](https://docs.oracle.com/en/java/javase/11/tools/java.html): `gc*,safepoint` logging, heap flags, and diagnostic options.
5. [Oracle JDK 27 — G1 Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html): current guidance on heap pressure, evacuation failures, Full GC, and region heuristics.
6. [Oracle JDK 27 — HotSpot GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/): overview/comparison of supported collectors.
7. [Oracle — Z Garbage Collector](https://docs.oracle.com/en/java/javase/17/gctuning/z-garbage-collector1.html): sizing `Xmx` for live set, allocation rate, and headroom; notes on generational ZGC since JDK 24.
8. [Oracle JDK 26 — ZGC](https://docs.oracle.com/en/java/javase/26/gctuning/z-garbage-collector.html): headroom management, concurrent GC, and soft max on modern ZGC.
9. [Oracle — JDK 24 Migration: ZGC non-generational removal](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): do not use `-XX:+ZGenerational` on JDK 24+.
10. [Java SE 11 — `MemoryMXBean`](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/MemoryMXBean.html) and [`MemoryUsage`](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/MemoryUsage.html): used, committed, max.
11. [Java SE 11 — `GarbageCollectorMXBean`](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): collection count/time, limits, and semantics.
12. [Java SE 11 — `com.sun.management.ThreadMXBean`](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.management/com/sun/management/ThreadMXBean.html): thread allocated bytes and conditional support.
13. [Oracle Java 11 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/11/troubleshoot/diagnostic-tools.html): JFR, JMC, jcmd, GC diagnostics, and memory observation.
14. [OpenJDK JEP 490](https://openjdk.org/jeps/490): removal of non-generational ZGC in JDK 24.

**Conclusion:** The three variables are tightly coupled: **allocation rate** determines how fast allocation space is consumed, **live set** determines non-reclaimable memory, and **heap headroom** determines how much work/bursting the system can absorb before GC finishes reclaiming. For low-latency GC, **trim excessive allocations, keep the live set bounded, provision headroom for peak workloads and GC pace**, and re-measure with JFR/GC logs and service p99. Picking the right collector for your JDK version is only part of the answer; no flag replaces capacity planning and realistic testing.
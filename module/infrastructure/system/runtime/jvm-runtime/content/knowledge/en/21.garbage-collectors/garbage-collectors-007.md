# ZGC and the Low-Latency Collection Model

Z Garbage Collector (ZGC) is a HotSpot garbage collector designed for applications requiring very short pause times, even with large heaps. ZGC performs most marking, relocation, and object remapping work concurrently with the application. Phases that require pausing threads still exist, yet the goal is to keep them brief and limit pause dependence on heap capacity.

To achieve this, ZGC uses techniques such as colored pointers, load barriers, concurrent marking, concurrent relocation, and remapping. When the application reads a reference, a load barrier can check pointer state and heal/remap the reference if the object has already moved. Consequently, the collector can relocate objects while Java threads keep running while preserving reference correctness.

ZGC prioritizes low latency, though not without cost: the collector requires CPU to execute concurrent work, heap headroom to allocate while collection is underway, and metadata/barrier overhead on reference accesses. A sound configuration must balance latency, throughput, CPU quota, allocation rate, and live set. Generational ZGC has also evolved across JDK releases, so you must verify the exact runtime version before choosing flags.

## 1. What Problem Does ZGC Solve?

### 1.1 Pause Time and Tail Latency

A GC pause stops Java threads for a period of time. If a pause hits while a server processes requests, in-flight requests stall, incoming requests wait, queues build up, and tail latency such as p99/p99.9 can degrade even when average latency looks fine.

Traditional collectors often perform substantial GC work inside stop-the-world pauses. When the heap or live set grows large, object scanning and relocation phases can stretch pauses. ZGC moves most of that work into concurrent phases to reduce application stop durations.

### 1.2 Goals of ZGC

- Keep pauses very short and less dependent on heap size than collectors with heavy stop-the-world work.
- Perform marking and relocation concurrently with the application.
- Support large heaps and workloads with strict latency requirements.
- Use load barriers and reference metadata to preserve correctness while objects move.
- Provide a generational mode to exploit differing short and long object lifetimes.

ZGC is often selected for services with strict tail-latency SLAs, large heaps, or inability to tolerate extended pauses. For workloads prioritizing maximum throughput that can tolerate longer pauses, another collector may fit better.

### 1.3 "Low Latency" Is Not a Guarantee That Every Pause Stays Under One Fixed Number

ZGC aims for very short pauses, often described as sub-millisecond under favorable conditions. This is a design goal, not a guaranteed SLA for every application and environment.

Actual pauses are also influenced by:

- JDK version, collector mode, and runtime configuration.
- Number of threads needing coordination at a safepoint.
- CPU availability, container quotas, and scheduler delays.
- Allocation rate, live set, and heap headroom.
- Native memory, JNI, pinning, and off-heap activity.
- Workload bursts, object graphs, and allocation pressure.

Therefore, evaluating ZGC requires running realistic workloads and measuring latency distributions, not inspecting a single sample GC pause.

## 2. How to Enable ZGC and Select Mode by JDK

### 2.1 Enabling ZGC

On modern JDKs that support ZGC, select the collector via:

```bash
java -XX:+UseZGC -jar app.jar
```

Always confirm the actual runtime using `java -version` and the effective JVM flags. Some JDK distributions/vendors may differ in support or defaults.

### 2.2 Generational ZGC Changes Across Versions

Generational ZGC divides the heap into separate age areas to collect young objects frequently and long-lived objects less frequently. Default status and flags have changed across JDK releases:

| JDK | Behavior to Know |
|---|---|
| JDK 21–22 | Generational ZGC can be enabled explicitly via `-XX:+ZGenerational`; check experimental/support status for your specific distribution. |
| JDK 23 | Generational ZGC becomes the default mode; non-generational mode is deprecated. |
| JDK 24 and later | Non-generational ZGC mode is removed; ZGC is generational only. |

These changes correspond to JEP 439 (Generational ZGC), JEP 474 (Generational ZGC by Default), and JEP 490 (Remove the Non-Generational Mode). When running JDK 21/22, verify supported flags and their status; on JDK 23/24+, do not copy old flags mechanically.

### 2.3 Inspect Flags Instead of Guessing

```bash
java -XX:+PrintFlagsFinal -version
```

You can filter output by flag name using OS tools, though flag lists vary by version. For a specific flag, consult documentation for the exact JDK or run:

```bash
java -XX:+UnlockExperimentalVMOptions -XX:+PrintFlagsFinal -version
```

Add `UnlockExperimentalVMOptions` only when the runtime requires it for the flag being inspected. Do not enable a suite of experimental flags just to gather information.

## 3. Architecture and ZGC Cycle Overview

### 3.1 Concurrent Work and Coordination Phases

ZGC executes multiple phases while the application keeps running. Conceptually, a cycle may include:

1. Starting marking and capturing required root state.
2. Concurrent marking to identify reachable objects.
3. Identifying reclaimable/relocatable regions and preparing relocation metadata.
4. Concurrent relocation to move selected objects.
5. Remapping/reference healing so stale references are resolved on access.
6. Completing the cycle and preparing for subsequent cycles.

This is a conceptual model; phase names, safepoint counts, and exact ordering can differ across ZGC versions. Some brief phases require stop-the-world coordination, while most scanning and relocation run concurrently.

```mermaid
flowchart TD
    A[Start GC cycle] --> B[Initial root processing]
    B --> C[Concurrent marking]
    C --> D[Select relocation set]
    D --> E[Prepare relocation]
    E --> F[Concurrent relocation]
    F --> G[Load barrier / remapping / healing]
    G --> H[Cycle completion]
    H --> I[Application continues; next cycle as needed]
```

This is a simplified diagram explaining core responsibilities, not an exact timeline of every ZGC implementation.

### 3.2 Stop-the-World Still Exists

ZGC does not eliminate safepoints. The JVM still must coordinate threads for operations like root processing or GC state transitions. The difference is that time-consuming phases like marking and relocation run concurrently, keeping pauses shorter.

When investigating pauses, distinguish among:

- Time for threads to reach a safepoint.
- Time the VM operation spends at the safepoint.
- Time concurrent GC consumes CPU while the application runs.
- Latency from the application competing for CPU with GC workers.

An application can exhibit very short pauses yet lower throughput because concurrent GC consumes substantial CPU. Looking only at pause duration misses this trade-off.

## 4. Colored Pointers

### 4.1 Metadata Embedded in References

ZGC uses pointer metadata to encode state related to objects and references. The concept of a **colored pointer** describes a reference carrying metadata bits (colors) alongside the object address bits. These bits tell the runtime how to handle the reference during marking, relocation, or remapping phases.

A reference may carry state indicating it has been marked, needs remapping, or needs handling via forwarding metadata. When the application reads a reference, the load barrier inspects that state and branches to the appropriate fast path or slow path.

### 4.2 Why Use Pointer Metadata?

Concurrent relocation creates situations where an object has moved to a new address while a field or local reference still holds the old address. Dereferencing the old address directly could read the wrong object or access recycled space.

Pointer metadata and forwarding information let the runtime detect references needing correction. Thus objects can move without forcing every reference across the heap to be synchronously updated at relocation time.

### 4.3 Do Not Hard-Code Colored Pointer Layout

Details of pointer encoding, metadata bit counts, address space, and virtual memory usage depend on CPU architecture, JVM configuration, and ZGC version. Never write application code assuming a particular object pointer bit layout or manipulating reference bits directly.

Colored pointers are a JVM implementation detail; Java code continues using references according to language semantics.

## 5. Load Barriers and Reference Healing

### 5.1 Load Barriers Sit on the Reference-Read Path

When Java code reads a reference field, ZGC may execute a load barrier. The barrier checks pointer state and decides:

- Fast path: the reference is already in a usable state; proceed immediately.
- Slow path: look up forwarding metadata, remap the reference, or perform additional runtime work.

```text
ref = load(object.field)
ref = load_barrier(ref)
use(ref)
```

This is illustrative pseudocode. The compiler/JVM can inline the barrier into machine code and optimize the fast path; there is not necessarily a separate method call on every field read.

### 5.2 Forwarding and Remapping

When an object is relocated, the collector records mapping metadata from the old address to the new object location. If a thread reads the old reference, the load barrier can look up the forwarding target and return the remapped reference.

### 5.3 Reference Healing

After detecting a stale reference, the runtime can update the location storing the reference so future reads avoid taking the same slow path. Updating that reference is often called **reference healing**.

Healing can occur in heap fields or other appropriate reference locations depending on the implementation. Not every reference is updated in one sweep; the load barrier ensures each use still obtains a valid object while remapping proceeds.

### 5.4 Costs and Benefits

Load barriers add work on the reference-read path, which can be very hot in applications. ZGC optimizes the fast path so everyday overhead stays low while keeping the slow path correct during relocation/remapping.

Trade-off:

- Adds some overhead to reference reads and metadata handling.
- Slow paths or healing can occur when stale references are accessed.
- In exchange, the collector relocates objects concurrently and avoids long pauses.

This is one reason ZGC requires benchmarking on real workloads: apps with heavy reference-read rates, large object graphs, or distinct allocation patterns can show varying overhead.

## 6. Concurrent Marking

### 6.1 Identifying Reachable Objects

Marking starts from GC roots and follows references to identify live objects. With concurrent marking, Java threads continue mutating the heap while the collector marks. Barriers and the marking protocol must ensure the collector does not miss reachable objects under ZGC's snapshot/algorithm.

### 6.2 Roots and Thread Stacks

Roots include references from thread stacks/registers, static state, JNI handles, and runtime structures. The JVM must capture accurate root state at appropriate coordination points. This part may require brief pauses before the collector continues marking concurrently.

### 6.3 Marking Does Not Imply Immediate Reclamation

An object that becomes unreachable may only be reclaimed once the collector finishes required phases and processes the region holding it. Concurrent marking determines reachability; relocation and reclamation perform the subsequent steps. Hence, heap occupancy does not necessarily drop the instant marking finishes.

## 7. Concurrent Relocation

### 7.1 Why Move Objects?

Relocation moves objects out of selected regions to create free space, reduce fragmentation, and manage the heap. In a moving collector, objects can be copied elsewhere while references continue pointing to the corresponding logical object.

### 7.2 Relocation Set

The collector selects suitable pages/regions for relocation based on utilization, reclaimability, and GC strategy. ZGC uses varying page sizes depending on allocation/object needs; page selection and relocation set formation are implementation details.

### 7.3 The Application Keeps Running During Relocation

This is central to ZGC. While the collector copies objects, Java threads may still hold old references. Load barriers and forwarding metadata ensure reference reads resolve to the new object. The collector does not need to stop all Java threads for the entire copy/relocation duration.

### 7.4 Large Objects

Very large objects may be managed via dedicated page/large-object paths. They can affect allocation, relocation, and heap region reclamation. If your application creates many large arrays or buffers, monitor humongous/large allocation behavior via logs from your running JDK rather than assuming all objects share identical relocation cost.

## 8. Generational ZGC

### 8.1 Why Separate Generations?

Many applications follow the generational hypothesis: most newly allocated objects die quickly, while a small fraction live long. Collecting every object at the same frequency wastes effort re-examining old objects that remain live.

Generational ZGC separates objects by age:

- **Young generation:** concentrates new allocations and objects not yet proven long-lived.
- **Old generation:** holds longer-lived objects or objects promoted under collector rules.

Young collections run more frequently to reclaim short-lived objects; old collections process long-lived objects less frequently.

### 8.2 Allocation and Promotion

New objects are typically allocated into the young generation. If an object survives young collection cycles, it can be promoted to the old generation. Specific age rules, promotion logic, and page allocation are implementation-specific; do not mechanically map minor GC counts from older collectors onto ZGC.

### 8.3 Barriers in Generational Mode

Generational GC must track cross-generation references. When an old object points to a young object, the collector must locate that incoming reference during a young collection. Write barriers and remembered metadata track cross-generation edges.

Generational ZGC uses a barrier strategy tailored for concurrent young/old cycles. Do not equate G1's card table/RSet directly with ZGC's internal metadata structures; both solve reference tracking, yet their implementations differ.

### 8.4 When Is Generational Mode Helpful?

Generational mode is often beneficial when:

- Allocation rate is high and most objects are short-lived.
- Request processing creates many temporary objects.
- Live set is significantly smaller than total allocation over time.
- The workload clearly separates short-lived from long-lived objects.

If most objects live long or object graphs have complex retention, gains may be smaller. Measure young/old collections, allocation, promotion, and live set rather than assuming generational is always faster for every workload.

## 9. Heap Sizing and Headroom

### 9.1 Why Does ZGC Need Headroom?

ZGC performs substantial concurrent work. While the collector marks or relocates objects, the application continues allocating. The heap needs enough room to absorb allocations while collections are in progress.

If allocation rate is high, live set is large, and the heap sits too tight against the limit, the collector may fail to reclaim free space before the application needs more memory. This can cause allocation stalls, GC pressure, or eventually `OutOfMemoryError`.

### 9.2 `-Xms` and `-Xmx`

- `-Xms` sets initial/minimum heap size per JVM configuration.
- `-Xmx` sets maximum Java heap size.

Example:

```bash
java -XX:+UseZGC -Xms4g -Xmx8g -jar app.jar
```

This illustrates syntax only, not a recommendation to allocate 8 GB to every application. Size the heap based on live set, allocation rate, collection duration, native memory, container limits, and latency requirements.

### 9.3 SoftMaxHeapSize

ZGC supports `-XX:SoftMaxHeapSize` to specify a soft heap goal less than or equal to `-Xmx`. ZGC tries to keep the heap within the soft goal when possible, yet can expand up to `-Xmx` if needed to avoid allocation failure.

```bash
java -XX:+UseZGC -Xms4g -Xmx8g -XX:SoftMaxHeapSize=6g -jar app.jar
```

Soft max is not a hard cap and does not replace `-Xmx`. Confirm flag support on your specific JDK.

### 9.4 Uncommit and Footprint

ZGC can return unused heap memory to the operating system under its uncommit policy. Depending on JDK, `-XX:ZUncommit` and related parameters govern this behavior. Uncommitting can shrink resident memory when the heap shrinks, though if workload fluctuates continuously, commit/uncommit activity can affect footprint and allocation latency.

Do not judge memory usage by `-Xmx` alone: inspect heap committed/used, RSS, native memory, and container memory limits.

## 10. CPU and Throughput Trade-offs

### 10.1 Concurrent GC Uses CPU While the Application Runs

ZGC keeps pauses brief by shifting work to concurrent threads. Those threads share CPU with application threads. If CPU quota is tight or the host is oversubscribed, GC and the application compete for CPU.

Consequences can include:

- Pauses remain short, yet request latency climbs due to CPU contention.
- Throughput drops as GC workers take a sizable share of CPU.
- Collections take longer because the collector lacks sufficient CPU.
- Greater heap headroom is needed if concurrent cycles lag behind allocation.

### 10.2 GC Thread Count

ZGC offers parameters controlling concurrent/parallel thread counts in certain versions. Adjusting them affects collection speed and CPU contention. Avoid raising thread counts arbitrarily: more GC threads can help catch up with allocation, yet also take more CPU from the application.

Before tuning flags, measure CPU usage, GC cycle duration, allocation rate, and CPU throttling. Start with JDK defaults as a baseline.

### 10.3 When Is Another Collector Better Suited?

If the application prioritizes throughput, has tight CPU headroom, and tolerates longer pauses, G1 or Parallel GC may fit better depending on workload. If ultra-low latency is the primary requirement and sufficient CPU/heap headroom exists, ZGC is worth benchmarking.

There is no single best collector for every application. Choose based on SLA, allocation/live set, CPU, heap size, and pause behavior.

## 11. Reading ZGC GC Logs

### 11.1 Enabling Unified Logging

On JDK 9 and later:

```bash
java -XX:+UseZGC \
  -Xlog:gc*,safepoint:file=gc-z.log:time,uptime,level,tags \
  -jar app.jar
```

Specific tags and levels can vary by JDK. View supported tags via:

```bash
java -Xlog:help
```

### 11.2 Metrics to Read

- Start/end timestamps of each GC cycle.
- Young/old collections in Generational ZGC.
- Pause duration and safepoint synchronization time.
- Concurrent phase duration.
- Heap used/committed/capacity before and after collection.
- Allocation rate and signs of allocation stalls.
- Promotion/old-generation pressure.
- Relocation/remapping activity if logged.

Phase names and log formats depend on version. Avoid building parsers locked to one exact log string if your applications span multiple JDK versions.

### 11.3 Distinguishing Pauses from Concurrent Cycle Duration

A GC cycle can span many milliseconds or longer while individual pauses stay very short. A long cycle duration does not automatically mean the application was paused that entire time.

To assess latency, look at pause distributions and safepoint logs. To assess throughput/CPU, inspect total concurrent GC work and CPU utilization. The two views answer different questions.

## 12. JFR and Runtime Tools

### 12.1 Starting JFR

```bash
jcmd <pid> JFR.start name=zgc settings=profile duration=120s filename=zgc.jfr
```

Then:

```bash
jfr summary zgc.jfr
jfr metadata zgc.jfr
```

JFR can capture GC, safepoint, CPU load, thread state, and allocation events depending on JDK/settings. Inspect recording metadata to confirm exact event names and fields.

### 12.2 Investigation Questions Using JFR

- Did GC worker CPU spike during degraded latency?
- Did concurrent GC coincide with CPU throttling or application CPU saturation?
- Did allocation pressure climb before cycles stretched out?
- Were safepoint pauses short while time-to-safepoint was long?
- Which threads were consuming CPU or holding locks in the same window?

### 12.3 `jcmd` and Heap Information

Useful runtime commands:

```bash
jcmd <pid> GC.heap_info
jcmd <pid> VM.flags
jcmd <pid> VM.info
```

Output depends on JDK and collector. `GC.heap_info` gives a snapshot heap summary; `VM.flags` shows flags; `VM.info` adds runtime details. These do not replace GC logs/JFR because they are snapshots or summaries.

### 12.4 Native Memory

Heap usage is not the entire process memory. ZGC and the JVM also use metadata, code cache, thread stacks, direct buffers, JNI/native allocations, and other native regions. When a process hits OOM in a container while Java heap has not reached `-Xmx`, check RSS, native memory tracking (if enabled), direct memory, and container limits.

## 13. ZGC Benchmarking Workflow

### 13.1 Define the Workload

Before comparing collectors, record:

- JDK vendor/version and JVM flags.
- Heap size, container memory/CPU quota.
- Allocation rate and live set.
- Ratio of short-lived to long-lived objects.
- Request rate, concurrency, and payload distribution.
- Target p50/p95/p99/p99.9 SLA and throughput.

### 13.2 Controlled Comparison

1. Use the same application, dataset, and traffic profile.
2. Keep the same CPU/memory quotas and environment configuration.
3. Run sufficient warm-up and steady-state duration.
4. Collect GC logs, JFR, and application latency metrics.
5. Compare pause distribution, total GC CPU, throughput, allocation stalls, and RSS.
6. Repeat multiple runs to avoid concluding from a single trial.

Do not compare one ZGC run with one G1 run in different environments and attribute all differences to the collector.

### 13.3 Metrics to Compare Side by Side

| Metric | Meaning |
|---|---|
| p99/p99.9 latency | User-perceived impact on tail latency. |
| Throughput | Work completed per unit of time. |
| Max/percentile pauses | Duration of application stops. |
| Concurrent GC CPU | CPU spent on marking/relocation and concurrent phases. |
| Allocation rate | Rate of new object creation. |
| Live set | Volume of live objects retained. |
| Heap headroom | Space left for allocations while GC runs. |
| RSS/container memory | Process footprint and risk of hitting memory limits. |

## 14. When ZGC Does Not Meet Expected Latency

### 14.1 Long Pauses

Inspect safepoint logs and GC logs to see whether pauses come from root processing, VM operations, thread synchronization, or other phases. Do not assume every pause is concurrent relocation.

### 14.2 Throughput Drops Despite Short Pauses

A common culprit is concurrent GC contending for CPU with the application. Check CPU quotas/throttling, GC worker utilization, and cycle durations. You may need more CPU headroom, different heap sizing, or to benchmark another collector.

### 14.3 Allocation Stalls or GC Falling Behind

Check allocation rate, live set, heap headroom, and concurrent cycle times. A heap that is too small or insufficient CPU for GC can prevent the collector from freeing enough space before the app needs to allocate.

### 14.4 High Memory Footprint

Check `-Xms`, `-Xmx`, soft max, committed heap, uncommit behavior, direct memory, thread stacks, and native allocations. A large heap does not mean all of it is resident; conversely, process RSS can exceed heap usage due to native memory.

### 14.5 Generational Mode Yields Little Benefit

Inspect object age distribution, promotion, old-generation pressure, and young/old cycle counts. If the live set consists mainly of long-lived objects, the generational hypothesis offers less leverage. Confirm you are running the intended mode for your JDK before comparing.

## 15. ZGC in Containers

### 15.1 CPU Quota and Concurrent Work

In containers, CPU quotas cap total CPU time across application and GC threads. ZGC needs CPU to finish concurrent cycles. If quotas are too tight, GC cycles lengthen and compete with request processing.

### 15.2 Memory Limit and Heap Headroom

`-Xmx` must fit inside container limits alongside native memory and other overhead. Never size heap equal to the entire memory limit; leave room for metaspace, code cache, thread stacks, direct buffers, JNI, and OS overhead.

### 15.3 Investigating OOM in Containers

If a container is killed or hits OOM while heap stays below `-Xmx`, inspect:

- Container memory limit and cgroup memory events.
- Process RSS and native memory.
- Direct buffer usage.
- Thread count/stack memory.
- Heap committed/used and ZGC uncommit behavior.
- Native library or JNI allocations.

GC cannot reclaim native allocations not managed as Java heap objects. A heap dump helps analyze the Java object graph, yet does not explain all native memory.

## 16. High-Level Comparison of ZGC, G1, and Parallel GC

| Criterion | ZGC | G1 | Parallel GC |
|---|---|---|---|
| Primary priority | Low latency, concurrent work. | Balance latency/throughput with pause target. | High throughput, tolerates stop-the-world pauses. |
| Concurrent work | Many marking/relocation/remapping phases. | Concurrent marking; evacuation mainly in pauses. | Less concurrent work; most work in pauses. |
| Reference barriers | Load barriers and ZGC barrier strategy. | Write barriers/card marking and remembered sets. | Collector-appropriate GC mechanisms, not ZGC load barriers. |
| Pauses | Very short target; no guarantee every pause stays under a fixed cap. | Can be longer depending on heap/live set and pause target. | Can grow with live data volume/collection work. |
| CPU trade-off | Concurrent GC consumes CPU while app runs. | Both concurrent and stop-the-world phases. | Concentrates CPU into collection pauses. |
| Fit | Strict tail-latency SLAs, large heaps, ample CPU/headroom. | General-purpose balanced workloads. | Throughput-bound workloads tolerating pauses. |

This table is a directional comparison, not an absolute ranking. Real-world results depend on JDK, heap, live set, CPU, and workload.

## 17. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| ZGC is never stop-the-world. | ZGC still has brief phases requiring safepoints; most marking/relocation runs concurrently. |
| Every ZGC pause is always under 1 ms. | That is a design target under suitable conditions, not an absolute guarantee. |
| Larger heaps always slow ZGC proportionally. | ZGC reduces pause dependence on heap size, though live set, allocation, and concurrent work still matter. |
| ZGC uses no CPU because it runs concurrently. | Concurrent GC consumes CPU alongside the application. |
| Colored pointers are a Java API. | They are internal encoding/reference metadata; applications must not manipulate them directly. |
| A load barrier is the same as a volatile read. | Load barriers serve GC relocation/remapping; `volatile` serves JMM visibility/ordering. |
| ZGC is always non-generational or always generational on every JDK. | Modes vary by version; JDK 23 defaults to generational, JDK 24 removes non-generational mode. |
| `SoftMaxHeapSize` is a hard cap. | It is a soft goal; `-Xmx` remains the hard maximum heap limit. |
| Short pauses guarantee low application latency. | CPU contention, allocation stalls, locks, I/O, and downstream latency can still slow requests. |
| Heap dumps show total process memory. | Heap dumps focus on the Java heap; native/direct memory requires other tools. |

## 18. Process for Selecting and Configuring ZGC

1. Define latency SLA, throughput target, and acceptable pause levels.
2. Record JDK vendor/version and verify supported generational mode/flags.
3. Measure allocation rate, live set, object lifetimes, and heap headroom.
4. Assess CPU quota, container memory limit, and native memory overhead.
5. Start with a simple ZGC configuration using `-XX:+UseZGC`; add flags only when backed by measurable hypotheses.
6. Enable GC Unified Logging and JFR to observe pauses, concurrent cycles, CPU, and allocations.
7. Benchmark with representative traffic/datasets; compare p99/p99.9, throughput, GC CPU, RSS, and allocation stalls.
8. Adjust heap/soft max/CPU resources based on evidence rather than a single pause.
9. Test behavior under traffic bursts, growing live set, and slow downstream dependencies.
10. Record JDK/flags/metrics for reproducibility and post-upgrade comparison.

## 19. Key Takeaways

- ZGC is a low-latency collector performing most marking and relocation concurrently with the application.
- ZGC still has short safepoint/stop-the-world phases; "low pause" does not mean "zero pause".
- Colored pointers carry reference-state metadata supporting marking, relocation, and remapping.
- Load barriers inspect references on read; slow paths handle forwarding/remapping and reference healing.
- Concurrent relocation moves objects while the application runs; barriers allow stale references to remain safely resolvable.
- Generational ZGC separates young and old to collect short-lived objects more often; gains depend on lifetime distribution.
- JDK 21–22 may require `-XX:+ZGenerational`; JDK 23 defaults to generational; JDK 24+ removes non-generational mode.
- ZGC requires CPU and heap headroom so concurrent cycles keep up with allocation; short pauses do not guarantee high throughput.
- `-Xmx` is the hard maximum heap; `SoftMaxHeapSize` is a soft goal; account for native memory and container limits.
- Read GC logs, safepoint logs, and JFR together with application latency to separate pauses, concurrent CPU cost, and allocation pressure.
- ZGC, G1, and Parallel GC serve different priorities; choose based on workload and SLA.

When choosing ZGC, evaluate pauses, concurrent CPU, allocation rate, live set, and heap headroom together. Colored pointers and load barriers let the collector move objects while the application keeps running, and generational mode exploits object lifetimes—yet all of this has measurable costs. A good configuration meets tail-latency targets without exhausting CPU, heap, or container resources.

# GC Cost by Allocation Rate, Live Set, and Resources

## 1. Where do GC costs come from?

Garbage collection (GC) automatically reclaims memory of objects that are no longer reachable, sparing applications from managing individual heap deallocations manually. However, GC is not free. The collector must coordinate with application threads, determine live objects, track references, reuse or relocate memory regions, and maintain required invariants while the application runs.

To understand GC cost, examine three factors together:

- **Allocation rate:** how many bytes of new objects the application creates per unit of time.
- **Live set:** how much data remains reachable and must be retained at a given point.
- **Available resources:** heap headroom, CPU, memory bandwidth, native memory, allocated core count, and container/host limits.

A high allocation rate can cause GC to run frequently even when most objects die very quickly. A large live set can make every marking, scanning, copying, or compaction cycle expensive even if the allocation rate is modest. Constrained CPU or memory bandwidth can slow the collector down or cause resource contention with application threads.

No single metric such as heap used, GC count, or pause time captures the entire cost. You need to look at collection frequency, live data volume, collector work performed, consumed resources, and impact on latency and throughput.

## 2. General cost model

### 2.1. Components of collector work

Depending on the algorithm and collector, a GC cycle may include several kinds of work:

| Component | What must the collector do? | Factors increasing cost |
|---|---|---|
| Root scanning | Inspect references from thread stacks, registers/handles, and runtime roots | Many threads, many roots, deep stacks, or many handles |
| Marking | Traverse the object graph to identify live objects | Large live set, reference-dense graph, objects with many reference fields |
| Remembered-set/card processing | Locate references crossing region/generation boundaries | Heavy reference writes, many dirty cards, complex heap topology |
| Reference processing | Handle weak/soft/phantom references and related mechanisms | Many special references, large processing queues |
| Copying/evacuation | Relocate live objects to another space | Large live bytes to copy, large objects, lack of target space |
| Sweeping | Scan and reclaim spaces containing dead objects | Number of regions and metadata to process |
| Compaction/relocation | Pack live data for contiguous free space or reorganize heap | Large live data, complex graphs, reference-updating requirements |
| Barrier work | Execute read/write barriers required by the collector | High reference load/store rates, many mutator threads |
| Coordination/pauses | Synchronize threads, reach safepoints or handshakes | Many threads, threads slow to reach safepoints, CPU throttling |

Not every collector runs these steps in the same order or uses the same names. For instance, a copying collector may reclaim a space by copying live objects out; a mark-sweep collector may sweep regions; a concurrent compacting collector may coordinate marking and relocation with application threads. This table is an analytical model, not a description of one concrete algorithm.

### 2.2. Two independent quantities: allocation rate and live set

Allocation rate is a flow over time, whereas live set is the volume of data retained at a point in time.

| Allocation rate | Live set | Common workload profile |
|---|---|---|
| Low | Low | Light tasks, few objects and little retained data |
| High | Low | Allocation churn: allocating many short-lived objects |
| Low | High | Caches, sessions, or large long-lived object graphs |
| High | High | High object-creation throughput combined with queues/caches/batches retaining large data |

Examples:

- An API decoding requests, creating DTOs and intermediate response objects, and discarding them after each request can have a high allocation rate yet low live set.
- A service loading a catalog into cache at startup and holding gigabytes long-term can have a low allocation rate yet high live set.
- A pipeline where producers outpace consumers can both allocate heavily and accumulate a large backlog, driving both allocation rate and live set upward.

Do not diagnose a memory leak solely from a high allocation rate. Conversely, do not assume GC is cheap solely because the live set is low; allocation churn can still consume substantial CPU and memory bandwidth.

### 2.3. Lifetime links allocation to live set

Under a relatively steady workload, you can use an approximation:

~~~text
average live bytes ≈ allocation rate × average byte-weighted lifetime
~~~

For example, if an application allocates an average of 80 MiB/s with an average byte-weighted lifetime of around 4 seconds, the average live data produced by that allocation stream may be roughly 320 MiB.

This is an approximation under steady workloads, not an exact formula for every collector. Lifetime must be byte-weighted: a 1 MiB object living 10 seconds contributes differently than a 32-byte object living 10 seconds. Caches, queues, sessions, and task backlogs can raise effective lifetimes sharply.

### 2.4. Collection frequency depends on headroom

When the allocation area has ample room, the application can keep allocating before needing a collection. As headroom shrinks, GC must run more frequently or start concurrent cycles earlier to prepare space.

An intuitive estimate for time to consume headroom is:

~~~text
time to consume headroom ≈ usable allocation headroom / allocation rate
~~~

For instance, with roughly 1,200 MiB of usable allocation headroom and a workload allocating 100 MiB/s, that headroom represents about 12 seconds of allocation at the current rate.

This figure does not predict exact GC timestamps. Collectors can collect subsets of regions, allocate into multiple pools, start concurrent cycles early, resize generations/regions, or be affected by surviving objects. Use it to understand trends, then confirm with GC logs.

## 3. Costs driven by high allocation rates

### 3.1. Fast allocation paths are quick, not free

On HotSpot, many small objects are allocated via Thread-Local Allocation Buffers (TLABs). Threads can normally allocate by bumping a pointer inside their private slice, reducing synchronization on the fast path.

Still, allocation must:

- Provision a sufficiently sized region.
- Initialize object headers and state per runtime requirements.
- Zero/initialize fields per Java semantics.
- Maintain TLABs and handle TLAB exhaustion.
- Take slow paths when objects are large or unsuitable for TLABs.
- Produce additional objects that GC must later classify and reclaim.

High allocation rates can consume CPU and memory bandwidth even when objects live only a few microseconds or milliseconds.

### 3.2. Allocation churn makes GC run more often

Example endpoint creating intermediate objects:

~~~java
import java.util.Arrays;

public final class PayloadTransformer {
    public static byte[] transform(byte[] input) {
        byte[] output = Arrays.copyOf(input, input.length);
        for (int i = 0; i < output.length; i++) {
            output[i] = (byte) (output[i] ^ 0x5A);
        }
        return output;
    }
}
~~~

Every call allocates a new array and returns it to the caller. If the caller processes it and drops the reference, the array becomes eligible for collection once unreachable.

If the system handles 50,000 requests/s and each request allocates an average of 16 KiB of temporary data, that component alone allocates roughly 781.25 MiB/s. This is an arithmetic illustration; measure actual object sizes and completed request rates rather than estimating solely from source code.

When objects die young, young collections can reclaim most of the data. Even so, GC count, pauses, or concurrent work can rise because allocation spaces fill quickly.

### 3.3. Surviving objects increase cost

If many objects survive one or more young collections, the collector must retain, scan, or relocate them depending on the algorithm. Surviving objects can be promoted to long-lived/old areas, increasing promotion pressure and old-region occupancy.

Key metrics:

- **Survival rate:** proportion of bytes/objects surviving after collection.
- **Promotion rate:** rate at which data moves to long-lived regions.
- **Allocation rate:** rate of creating new objects.
- **Old occupancy:** volume occupying old/long-lived space.
- **Evacuation reserve/headroom:** free capacity needed by the collector to relocate live objects.

High allocation rate combined with high survival rate can elevate both young collection frequency and the workload of managing long-lived data.

### 3.4. Reducing allocations can help, though not every object needs pooling

Ways to reduce churn:

- Avoid unnecessary data copies.
- Reduce intermediate `String`/collection/wrapper objects on hot paths.
- Avoid repeated boxing/unboxing when primitive APIs fit.
- Use streaming or chunked processing instead of buffering entire payloads.
- Cache results only when lifetime and eviction are controlled.
- Let the JIT leverage inlining, escape analysis, and scalar replacement where applicable.

Object pooling does not automatically make GC cheaper. Pools can prolong lifetimes, bloat the live set, retain large object graphs, and add synchronization. Use pooling only when profiling shows specific allocations are a bottleneck and benefits outweigh pool management overhead.

## 4. Costs driven by a large live set

### 4.1. Live objects must be kept and usually scanned

GC cannot reclaim reachable objects. The collector must preserve them and any needed references. Tracing collectors must traverse the live object graph; moving collectors may need to copy or relocate live objects.

The larger the live set, the greater the marking/scanning or relocation work usually becomes. However, cost does not depend on total bytes alone:

- A large byte array may have few or no reference fields.
- A graph of millions of small objects has many headers and references to traverse.
- Collections built from many node/map/list objects can induce heavy pointer chasing.
- Large objects may need special handling paths or dedicated regions depending on the collector.

Thus, two heaps with identical live bytes can incur very different GC costs.

### 4.2. Pointer density and object graph shape

A reference-heavy object graph can take far more work to traverse than contiguous primitive data. Pointer chasing also hurts cache locality: the collector must fetch objects scattered across memory, causing cache misses and memory latency.

Examples:

- A large byte array holding payload data is contiguous and holds no references to thousands of other objects.
- A large `HashMap` contains table arrays, nodes, keys, values, and many references.
- A bidirectionally linked entity graph has dense edges and poor locality.
- A cache holding many `String`/key/value objects can have a much larger retained graph than the visible business payload suggests.

When the live set is large, histograms and heap dumps reveal which classes occupy shallow bytes; dominator trees and retained size pinpoint objects holding massive graphs. They complement GC logs rather than replacing timing data.

### 4.3. A large live set shrinks heap headroom

Suppose max heap is 4 GiB and the steady live set is about 3 GiB. Remaining space for new allocations, evacuation reserves, fragmentation, collector metadata/overhead, and traffic spikes becomes tight.

When headroom is small:

- Allocations hit collection thresholds sooner.
- The collector has fewer free regions for copying/evacuating objects.
- Concurrent cycles may struggle to finish before memory runs out.
- Promotion/evacuation failures can happen depending on the collector.
- Full/degenerate collections or allocation stalls may occur under space pressure.

Increasing max heap can raise headroom and cut collection frequency, yet also raises RSS/committed memory and the maximum data volume the collector may need to manage. If the live set grows due to a retention leak, raising heap only delays the failure.

### 4.4. Post-GC heap used is an indicator, not the exact retained graph

Pre-collection heap used can include dead objects not yet reclaimed. Post-collection heap used is usually a better indicator of remaining data as reported by the collector at that moment, though it is not identical to total retained size in a heap dump.

Collectors vary in region layouts, concurrent phases, humongous allocations, and reclamation timing. Compare equivalent collections under the same workload and observe trends over time.

## 5. CPU and memory bandwidth resources

### 5.1. GC consumes CPU

GC uses CPU for root scanning, marking, copying, reference processing, card scanning, sweeping, and coordination. Some collectors run multiple GC workers in parallel; concurrent collectors also consume CPU while application threads remain active.

Increasing GC worker counts can shorten phase durations when spare CPU exists, yet leaves less CPU for application threads. On multi-core hosts, this can be a throughput trade-off; in containers with tight CPU quotas, too many workers can throttle both GC and the application.

### 5.2. Pause time is not GC CPU time

Distinguish:

- **Pause time:** duration application threads are halted during a stop-the-world phase.
- **Concurrent GC time:** duration the collector works concurrently with application threads.
- **GC CPU time:** total CPU time consumed by GC worker/concurrent threads.
- **Wall-clock cycle duration:** elapsed wall time from cycle start to completion.
- **Application CPU time:** CPU remaining for business workloads.

A 2-second concurrent cycle does not mean the application paused for 2 seconds. Conversely, a 50 ms pause may follow a concurrent phase where the collector consumed heavy CPU.

Two common ratios also answer two different questions:

~~~text
STW pause fraction = total stop-the-world pause / observation wall time
GC CPU share = CPU time used by GC threads / total process CPU time
~~~

Pause fraction approximates the share of wall time application threads spent halted in STW phases. GC CPU share reflects the proportion of process CPU capacity spent by the collector; combined CPU time across multiple GC workers can exceed wall-clock cycle duration. Do not equate `GarbageCollectorMXBean` collection time with total GC CPU time without verifying runtime semantics.

### 5.3. Memory bandwidth and caches

Marking/copying can read and write huge volumes of memory. Once memory bandwidth saturates, adding more GC workers does not necessarily improve throughput. Workers can also contend with application threads for caches, memory controllers, and NUMA locality.

Symptoms can include high CPU without proportional throughput gains, high memory bandwidth utilization, cache misses, or rising memory access latency. Use profilers or hardware counters where supported; GC logs alone rarely confirm bandwidth bottlenecks.

### 5.4. False sharing and write traffic

GC barriers, card tables, and collector metadata generate extra memory writes. If multiple threads update nearby metadata entries, contention or cache-line bouncing can occur depending on implementation.

These performance details vary by collector, JVM, and CPU. Do not attribute all CPU overhead to "GC scanning live set"; allocation fast paths, write barriers, synchronization, and runtime coordination all contribute.

## 6. Off-heap memory resources

### 6.1. Heap is not all of process memory

A Java process also uses:

- Metaspace and class metadata.
- JIT code cache.
- Thread stacks for platform threads.
- Direct byte buffers and native allocations.
- JNI/native library allocations.
- GC data structures and compiler/runtime structures.
- Memory-mapped files and other mappings.

Therefore, a 4 GiB max heap does not mean the process only needs 4 GiB of RAM. In containers, keep headroom for native memory and OS overhead.

### 6.2. GC does not reclaim all native memory like heap objects

Direct buffers have Java wrapper objects while their payloads reside off-heap. Once a wrapper becomes unreachable, releasing native memory depends on cleaner/management mechanics and processing timing; it is not the same as GC reclaiming an on-heap byte array in one step.

JNI or native libraries can allocate memory outside GC's direct control. If RSS climbs while post-GC heap stays flat, investigate native memory, direct buffers, thread stacks, metaspace, and mappings.

### 6.3. Native Memory Tracking and process metrics

On HotSpot, enable NMT at startup:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Inspect overview:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

NMT provides visibility into several JVM native-memory categories, though it adds overhead and excludes third-party native library allocations. Cross-reference with RSS, cgroup memory, and container limits.

## 7. Heap headroom, heap sizing, and trade-offs

### 7.1. A larger heap can reduce collection frequency

If allocation rate and live set stay constant, increasing heap headroom usually gives the application more time before a filled area must be collected. This can lower GC frequency or give concurrent cycles more room to finish.

However, a larger heap does not eliminate live objects. The collector still manages the live graph; some collectors may incur more marking/remembered-set work or longer cycles across larger managed spaces.

### 7.2. Heap too small

A heap too small relative to live set and allocation rate can trigger:

- Frequent young collections.
- Promotion pressure.
- Back-to-back concurrent cycles.
- Evacuation/allocation failures depending on collector.
- Full GC or allocation stalls.
- OOM when allocation demand cannot be met.

### 7.3. Heap too large

A max heap too large relative to the memory limit can:

- Leave too little headroom for native memory.
- Cause cgroup OOM-kills even before the Java heap hits `-Xmx`.
- Increase RSS/committed memory per JVM and OS policies.
- Increase collection times or metadata footprint depending on collector and settings.
- Mask a retention leak longer before failure surfaces.

No single `-Xmx`-to-container-limit ratio fits every application. Measure committed/used heap, RSS, native memory, thread count, and cgroup usage on real workloads.

### 7.4. Do not tune solely by GC count

A high GC count can be normal in allocation-heavy workloads with brief young collections. A low GC count does not guarantee good performance if individual collections drag out or concurrent GC burns heavy CPU.

Evaluate together:

- Throughput and request latency (especially p95/p99).
- Pause distribution and total pause time.
- GC CPU and worker activity.
- Allocation rate and promotion rate.
- Post-GC heap/live-set trends.
- Old occupancy and evacuation headroom.
- RSS/native memory and container limits.

## 8. How costs differ across collector types

### 8.1. Serial GC

The serial collector typically uses a single worker and executes much of its GC work sequentially, using stop-the-world pauses for those phases.

Benefits can include low footprint and overhead on small heaps or simple workloads. As heap/live set grows or latency targets tighten, pauses can lengthen because work is not parallelized across workers.

### 8.2. Parallel GC

The parallel collector uses multiple workers to speed up GC phases, generally targeting throughput. It can shorten pauses compared to serial collection on multi-core hardware, while still incurring noticeable stop-the-world pauses.

Watch total CPU consumption and pause distribution. Adding workers does not always help if CPU quota is tight or the application competes heavily for CPU.

### 8.3. G1 GC

G1 divides the heap into regions and typically combines young collections with mixed collections handling a subset of old regions. It maintains remembered sets and runs concurrent marking, evacuation, and refinement phases across cycles.

Cost factors to watch:

- Allocation rate and how quickly Eden regions fill.
- Survivor/promotion pressure.
- Remembered-set/card refinement work.
- Live bytes needing evacuation.
- Humongous object/region pressure.
- Mixed collection efficiency and old-region occupancy.
- Evacuation reserve and pause target.

G1 can hit evacuation failures or exceed pause targets when live data is high, free regions run low, or workloads spike. Do not infer from a single log line; inspect full cycles and trends.

### 8.4. ZGC and Shenandoah

ZGC and Shenandoah aim for short pauses by doing most work concurrently and using dedicated barrier and relocation mechanisms.

Trade-offs can include:

- CPU overhead for concurrent marking/relocation.
- Read/load or write barriers depending on collector/version.
- Memory headroom needed for relocation.
- Sensitivity to allocation rates and live-set growth.
- CPU remaining for application threads.
- Version- and configuration-specific characteristics.

Short pauses do not mean zero total GC cost. Measure CPU, throughput, allocation stalls, memory footprint, and latency together.

### 8.5. Choosing a collector by system goal

| Goal | Priority metrics to measure |
|---|---|
| High throughput | Total CPU for GC and application, throughput, pauses |
| Low tail latency | p95/p99, pauses, allocation stalls, concurrent CPU |
| Small footprint | Heap committed, RSS, native overhead |
| Large heap/large live set | Marking/relocation cost, headroom, cycle duration |
| Tight CPU quota | GC worker contention, throttling, application CPU |
| High short-lived allocation workload | Allocation rate, young GC frequency, survival rate |

Do not pick a collector solely on reputation or published pause figures. Benchmark a representative workload on your exact JDK, CPU, and memory limits.

## 9. Reading GC logs to quantify costs

### 9.1. Enabling unified GC logging

On JDK 9 and later, start with:

~~~bash
java -Xlog:gc*,gc+heap=debug,safepoint=info:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

On JDK 8, typical syntax is:

~~~bash
java -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:gc.log -jar app.jar
~~~

Exact syntax and supported tags depend on JDK version. Before enabling in production, verify log volume and I/O impact.

### 9.2. Reading before/after heap

An illustrative line:

~~~text
Pause Young: 900M->260M(4096M), 0.035s
~~~

Rough interpretation:

- Heap used before collection: ~900 MiB.
- Heap used after collection: ~260 MiB.
- Reported heap capacity: ~4,096 MiB.
- Pause in this example: ~35 ms.

The 640 MiB drop shows how much space the collector reclaimed or freed as reported by the collector. Do not treat this directly as total allocation rate over the preceding interval.

### 9.3. Estimating allocation rate across an interval

If allocated-byte counters are available at two timestamps, compute:

~~~text
allocation rate = (allocated bytes at t2 - allocated bytes at t1) / (t2 - t1)
~~~

For example, if the counter increases by 4,500 MiB over 30 seconds:

~~~text
4,500 MiB / 30 s = 150 MiB/s
~~~

With GC logs alone, you can estimate trends from heap growth between collections, though that is not exact total allocated bytes because of dead objects, promotions, humongous allocations, concurrent activity, and region changes.

### 9.4. Looking at post-GC trends

Compare post-GC heap across equivalent collections under steady load:

- Flat post-GC with fast pre-GC growth: likely allocation churn.
- Steadily climbing post-GC: live set/retention or workload data is growing.
- Rising old occupancy and high promotion: many objects surviving young collections.
- Short pauses yet high concurrent cycle CPU: collector shifts cost from pauses to concurrent work.
- Pauses growing alongside live bytes: scan/copy/evacuation work may be growing.

These are investigative signals, not root-cause conclusions. Correlate throughput, traffic, cache sizes, queue depths, and heap dumps when needed.

## 10. JFR, MXBeans, and heap analysis

### 10.1. GarbageCollectorMXBean

The Java Management API reports cumulative collection counts and times for each GC bean. Take two snapshots separated by an interval to compute deltas:

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

public final class GcCounters {
    public static void print() {
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.printf(
                "%s: count=%d, timeMs=%d%n",
                bean.getName(),
                bean.getCollectionCount(),
                bean.getCollectionTime()
            );
        }
    }
}
~~~

Bean names and groupings depend on the collector. Collection time is time reported by the bean, not necessarily exact total CPU time across all concurrent GC workers.

### 10.2. MemoryMXBean and MemoryPoolMXBean

`MemoryMXBean` gives snapshot heap used/committed/max. `MemoryPoolMXBean` gives usage by pool exposed by the JVM. Pool names vary across collectors and JDKs.

You can take deltas across snapshots to track how heap usage and pool occupancy fluctuate. Do not call `System.gc()` solely to take snapshots in production; doing so can trigger unexpected collections and skew measurements.

### 10.3. JFR

JFR supplies runtime data such as GC events, GC phases, heap summaries, allocation samples, CPU load, and thread activity depending on JDK and recording configuration.

Start a recording:

~~~bash
jcmd <pid> JFR.start name=gc-cost settings=profile duration=120s filename=gc-cost.jfr
~~~

Inspect overview:

~~~bash
jfr summary gc-cost.jfr
~~~

Print specific events if present in the recording:

~~~bash
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary,jdk.ObjectAllocationSample gc-cost.jfr
~~~

Event names, fields, and defaults vary by JDK. `ObjectAllocationSample` is sampled, not an exhaustive log of every allocation. Use JFR to find trends and call paths, not by summing samples as exact total allocations.

### 10.4. Heap histograms and heap dumps

Histograms show which classes hold many instances or shallow bytes:

~~~bash
jcmd <pid> GC.class_histogram
~~~

Heap dumps and tools such as Eclipse MAT help analyze:

- Object counts and shallow sizes.
- Retained sizes.
- Dominator trees.
- Paths to GC roots.
- Caches, queues, maps, and object graphs holding long-lived data.

Histograms and heap dumps can take noticeable time, memory, and pauses. Heap dumps can contain sensitive data; control access and storage per operational policies.

## 11. Measuring GC cost in containers and constrained environments

### 11.1. CPU quotas change collection durations

If a container receives only a fraction of CPU cores, GC workers and application threads share that quota. Concurrent collectors can experience stretched cycles under CPU throttling; raising worker counts can worsen contention.

Monitor CPU throttling and quotas alongside GC logs. On cgroup v2, CPU control files typically include `cpu.max` and `cpu.stat`; exact paths depend on cgroup namespaces and runtime.

### 11.2. Memory limits differ from max heap

Container memory limits encompass all process components, not just the Java heap. If `-Xmx` consumes nearly the whole limit, thread stacks, metaspace, direct buffers, code cache, and native memory can breach the cgroup limit before the heap reaches max.

Track:

- Heap used/committed/max.
- Process RSS.
- Cgroup `memory.current`/`max`/`events`.
- Native Memory Tracking if enabled.
- Direct buffers and thread count.
- Collector-specific GC reserve/headroom.

### 11.3. Low CPU does not necessarily mean GC is cheap

If CPU quota is very small or the process is throttled, GC may lack sufficient CPU to finish quickly. Observed CPU utilization may hit the quota while wall-clock cycle duration and latency climb.

Cross-check CPU usage against throttling counters and application throughput. Do not increase GC workers solely because GC cycles look long.

## 12. Investigation workflow when GC is expensive

1. **Record baseline:** JDK/vendor, collector, `-Xms`/`-Xmx`, container CPU/memory limits, traffic, throughput, and p95/p99 latency.
2. **Measure allocation rate:** use JFR/allocation profilers or suitable counters; break down by thread/class/call path when possible.
3. **Measure live-set trend:** compare post-GC heap/old occupancy across equivalent load intervals.
4. **Read GC logs:** classify young, mixed, concurrent, and full/degenerate collections; check pauses, cycle durations, and before/after usage.
5. **Assess survival/promotion:** check whether new objects die quickly or survive and promote to old.
6. **Inspect object graphs:** use histograms/heap dumps when the live set is high or growing steadily; check retained sizes and paths to GC roots.
7. **Check resources:** CPU quota/throttling, memory bandwidth if available, RSS, native memory, and thread count.
8. **Classify the cost type:** allocation churn, live-set scanning/copying, barrier/remembered-set work, pause coordination, or native memory pressure.
9. **Test a targeted change:** cut allocations, bound queues/caches, fix retention, increase headroom, or adjust collector/worker config if data supports it.
10. **Re-measure the same workload:** compare throughput, p95/p99, pause distribution, GC CPU, allocation rate, post-GC occupancy, and RSS.

Do not change multiple variables at once—such as heap size, collector, worker count, and application allocations—if your goal is isolating root cause. Controlled incremental changes make results interpretable.

## 13. Analysis of three sample workloads

### 13.1. Workload A: high allocation, low live set

Suppose an API allocates roughly 180 MiB/s. After equivalent young collections, heap used returns near 500 MiB and old occupancy stays flat. Young GCs occur frequently, yet pauses are short.

This likely reflects short-lived objects created and discarded quickly. Check allocation profiles for heavily allocated DTOs, `String`s, arrays, or intermediate objects. If GC CPU time is significant, reducing churn can improve throughput. If pauses and GC CPU are very low, optimizing allocations may not be top priority.

### 13.2. Workload B: low allocation, high live set

A service loads roughly 3 GiB into cache during warmup and thereafter allocates little. Post-GC heap remains high yet flat, and GCs are infrequent.

This may be a valid cache rather than a leak. Verify retained size, hit rate, eviction, TTL, memory limit, and warmup time. If the cache is unbounded or key cardinality grows without limit, the live set can keep expanding and become a retention problem.

### 13.3. Workload C: high allocation, growing live set

A pipeline produces events continuously, yet consumers lag behind producers. Queue depth grows and post-GC heap grows along with it.

GC cannot reclaim events sitting in the queue. Enlarging the heap only extends the time until memory exhaustion without fixing the producer/consumer imbalance. Add backpressure, bound queues, shrink payloads, scale consumers, or tune batching/lifetimes.

## 14. Misconceptions to avoid

| Misconception | Reality |
|---|---|
| High allocation rate means a memory leak | It can simply be short-lived objects causing churn |
| A high live set is always a leak | Caches or business data may legitimately need retention |
| Heap used is the exact live set | Heap used can include uncollected garbage |
| High GC count is always bad | Frequent short young collections can be normal behavior |
| Pause time equals total GC CPU time | Concurrent work consumes CPU outside pauses |
| Raising heap always reduces all GC costs | It can cut frequency, yet increases footprint/headroom pressure and never fixes retention |
| More GC workers is always faster | CPU quotas, memory bandwidth, and contention can slow the application |
| Concurrent collectors have zero pauses | Brief STW phases can still occur |
| GC barriers are application synchronization | Barriers serve collector invariants |
| Heap dumps show allocation call paths | Heap dumps show live/retained objects; allocation profilers are needed to locate creation sites |
| High RSS proves the heap is too large | RSS also includes native memory, stacks, metaspace, and mappings |
| `System.gc()` is a normal way to measure GC | It alters workloads and triggers unscheduled collections |

## 15. Key takeaways

GC cost is jointly shaped by allocation rate, live set, and available resources. High allocation rates fill allocation regions quickly and can trigger frequent young collections; large live sets increase work to retain, scan, copy, or relocate objects; limited CPU and memory bandwidth cause collectors to contend with application threads and stretch cycles.

Separate pause time from concurrent GC time and GC CPU time. Post-GC heap used indicates data remaining according to the collector, not exact retained size. A larger max heap can add headroom, yet will not eliminate large object graphs, retention leaks, or native memory pressure.

When investigating, combine GC logs, JFR, MXBeans, allocation profilers, heap histograms/dumps, NMT, and OS/container metrics. Categorize the issue before tuning: allocation churn, live-set/retention, scan/copy/barrier cost, CPU quota, or native memory. Then change one cause group and re-measure on the same workload across throughput, latency, GC CPU, pauses, and memory footprint.

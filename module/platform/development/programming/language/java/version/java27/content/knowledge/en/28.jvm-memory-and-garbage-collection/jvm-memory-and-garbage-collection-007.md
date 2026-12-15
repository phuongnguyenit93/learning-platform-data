# G1 and goal-oriented tuning parameters

A Java application may exhibit very good average response time while occasionally suffering abnormally slow requests; another application processing millions of records per hour may achieve high throughput while spending significant CPU on garbage collection. **G1 GC** (*Garbage-First Garbage Collector*) is the default garbage collector in most modern Java HotSpot configurations and a sensible starting point for many Java 27 applications.

Tuning G1 is not a contest to pile on `-XX` flags. The goal is to **meet application requirements** at acceptable CPU, RAM, and operational costs. Before changing any parameter, you must know whether the real issue lies in GC, excessive object allocation, external connections, lock contention, or memory outside the Java heap.

This lesson belongs to the **JVM, memory, and garbage collection** chapter of module **JAVA_VERSION_JAVA27 – Java 27 and related topics**. Content follows Java SE 27/HotSpot and current G1 documentation: pause-time goals, heap sizing, heap region mechanics, logging, Full GC diagnosis, humongous objects, concurrent marking, and verified experimentation. Following the principle of using only currently applicable knowledge, this article **does not recommend** legacy GC flags as a fixed recipe copied across projects.

## 1. Start from application goals, not a list of flags

Before configuring the JVM, state what needs improvement using a **measurable** criterion:

| Goal | Metrics to monitor | Illustrative criterion example |
| --- | --- | --- |
| **Latency/tail latency** | p95/p99/p99.9 response time, count and length of GC pauses | API p99 under 250 ms at target load |
| **Throughput** | Requests/second, jobs/hour, CPU/unit of work | Process 15% more jobs with identical resources |
| **Memory** | Java heap live set, used/committed heap, RSS/container memory | Run steadily within the allocated memory limit |
| **Stability** | Full GC, `OutOfMemoryError`, evacuation failures, restarts | Zero Full GCs due to allocation space exhaustion under target load |
| **Cost** | CPU-hours, memory/replica, replicas needed to meet SLA | Avoid disproportionate cost relative to gains |

These numbers are **examples of how to state goals**, not universal recommendations for every system.

### 1.1. Do not equate GC pauses with total response time

A 500 ms request can stem from many causes:

```text
Request latency
    |
    +-- Waiting on connection pool / database
    +-- Waiting on network / downstream
    +-- Lock contention / scheduler delay
    +-- Business logic / allocation
    +-- JVM safepoints and GC pauses
    +-- Other components
```

`-XX:MaxGCPauseMillis=100` is a **soft goal** for G1, **not** a promise that "every request finishes under 100 ms" or "no GC will ever pause longer than 100 ms." Compare slow request timestamps with GC logs, traces, and metrics before blaming GC.

### 1.2. Three goals can conflict

- Shortening pauses by collecting less work per pause can make **GC run more frequently**, raising total overhead.
- Enlarging the heap can reduce collection pressure while increasing **memory footprint** and altering marking cycle behavior.
- Maximizing peak throughput may tolerate **longer pauses**, which is unsuitable for online services with tight latency SLOs.

Therefore, no single set of GC flags is optimal for all workloads.

## 2. What kind of garbage collector is G1 in Java 27?

G1 is a **generational** collector that divides the heap into many **regions**, collects incrementally, and uses **parallel/concurrent** phases. It seeks to balance throughput with relatively short *stop-the-world* pauses, achieving a pause-time goal with high probability—**it is not a real-time collector**.

Java SE 27 lists G1 as the default collector; it can also be selected explicitly:

```shell
java -XX:+UseG1GC -jar app.jar
```

In most cases, there is no need to add `-XX:+UseG1GC` when the JVM already picks G1. In containerized environments, severely resource-constrained configs, or alternative JVM distributions, **verify which collector is actually running** rather than guessing.

### 2.1. G1 partitions the heap into regions

Instead of treating young and old as fixed contiguous ranges as in older diagrams, G1 divides the heap into equal-sized regions and assigns roles dynamically:

```text
Java heap (illustrative, not fixed physical positions)

+------+------+------+------+------+------+------+------+
| Eden | Old  | Free | Surv | Eden | Old  | Humo | Humo |
+------+------+------+------+------+------+------+------+
| Free | Eden | Old  | Eden | Surv | Free | Old  | Free |
+------+------+------+------+------+------+------+------+

Eden/Surv -> young generation
Old       -> old generation
Humo      -> space reserved for humongous objects
Free      -> unassigned regions
```

- **Eden regions:** where most newly allocated objects are placed.
- **Survivor regions:** hold objects surviving young collections.
- **Old regions:** hold long-lived or promoted objects.
- **Humongous regions:** hold objects large enough relative to region size; follow special allocation/reclamation rules.
- **Free regions:** regions available to be reassigned as needed.

The region is G1's unit of management/reclamation. G1 uses **evacuation**: copying live objects from selected regions into other regions, freeing contiguous space and reducing fragmentation for moved objects.

### 2.2. Region size is an advanced parameter

`-XX:G1HeapRegionSize` sets the size of a region. HotSpot normally chooses it automatically from heap size and environment to balance region count against management overhead.

Do not set region size merely because the heap looks large. Region size affects at least **region count, remembered sets, the humongous object threshold**, and how much live data is processed per evacuation. Adjusting it can help edge cases while hurting others.

## 3. Operational cycle: young collections, concurrent marking, and mixed collections

G1 alternates between phases focused on the young generation and phases reclaiming selected old regions:

```text
Application allocates objects
          |
          v
   Young GC (evacuation, STW)
          |
          +---- Long-lived objects -> Old
          |
          v
  Old occupancy reaches start threshold
          |
          v
   Concurrent Start young GC
          |
          v
  Concurrent Marking (includes Remark/Cleanup pauses)
          |
          v
    Mixed GCs (young + selected old regions)
          |
          v
     Return to young-only cycle
```

### 3.1. Event names in logs

| Event/phase | Primary meaning | What to watch |
| --- | --- | --- |
| **Young GC / G1 Evacuation Pause** | Collects young regions in a stop-the-world pause | Frequency, pause length, live data, promotion |
| **Concurrent Start** | Young GC initiating concurrent marking | Does it start early enough relative to old-gen growth? |
| **Concurrent Mark** | Traces live objects, mostly concurrently with app | CPU cost and cycle completion time |
| **Remark/Cleanup** | Pauses/steps completing marking data | Individual pause length, reference processing |
| **Mixed GC** | Collects young and selected old regions | Old-region reclamation effectiveness, pause duration |
| **Full GC** | Fallback mechanism compacting the entire heap when needed | Serious warning if long/frequent under normal load |

**Do not assume frequent Young GCs are a bug.** G1 is designed for frequent young collections in high-allocation apps. What matters is whether GC breaks SLOs, burns excessive CPU, or fails to free needed space.

### 3.2. Concurrent does not mean zero stop-the-world

G1 performs part of its work **concurrently with application threads**, yet still has **stop-the-world** phases when evacuating regions and updating references. If you need much shorter pauses than G1's characteristics support, you can evaluate another collector such as ZGC per Java 27 documentation, while comparing throughput and memory footprint. Never treat any collector as "strictly better everywhere."

## 4. Evidence-based tuning: capture a baseline first

A minimum tuning cycle must record:

1. **JDK version**, vendor, and specific build.
2. **Selected GC** and actual running flags.
3. **CPU/RAM quotas** of host/container and replica count.
4. **Requests/concurrent tasks**, payload sizes, allocation rate.
5. **Response-time percentiles**, throughput, and error rate.
6. **Heap used/committed, live set**, pause distribution, Full GC count.
7. **GC logs/JFR and application traces** over the same time window.

Baseline capture example:

```shell
java -Xmx2g -Xlog:gc*:file=gc-baseline.log:time,uptime,level,tags:filecount=5,filesize=10M -jar app.jar
```

`-Xmx2g` is a **hypothetical illustrative value**. Real choices must respect environment memory limits. `-Xlog:gc*` enables modern JVM **unified GC logging**; file rotation bounds file count and size to prevent unbounded log growth.

### 4.1. Measure under representative load

Do not tune based on a few seconds of startup or a laptop run if production experiences traffic bursts, cache warming, batch jobs, and very different CPU counts.

Keep these constant during A/B comparisons:

- Same JDK/driver/framework versions.
- Same input data, workload, concurrency, and warm-up.
- Same CPU/memory limits, replica count, and network/DB conditions.
- Long enough duration for marking/mixed collection cycles to occur if the workload triggers them.

Changing application code, heap size, and GC flags **simultaneously** makes it impossible to tell which factor caused the change.

## 5. The first two tuning knobs: `-Xmx` and `-Xms`

Per Java 27 G1 guidance, **start with defaults**, then examine heap bounds and pause goals. `-Xmx` sets maximum heap; `-Xms` sets initial heap. Neither represents total JVM process memory.

```shell
# Example: initial heap 512 MiB, maximum 2 GiB.
java -Xms512m -Xmx2g -jar app.jar
```

| Change | Potential effect | Risks/trade-offs |
| --- | --- | --- |
| **Increase `-Xmx`** | More room for live set, allocation bursts, and marking; can reduce GC pressure | Uses more RAM; can increase footprint and cost |
| **Decrease `-Xmx`** | Lowers heap cap; can improve deployment density if workload tolerates it | More frequent GC, evacuation space shortage, Full GC, or `OutOfMemoryError` |
| **Increase `-Xms`** | Avoids some heap expansions as load rises | Commits/residents memory earlier |
| **`-Xms = -Xmx`** | Can reduce variance from heap resizing | Keeps memory high even when idle; unsuitable for every container |

Do not think "set the heap as large as possible." To balance cost, measure the live set and GC behavior before granting more memory.

### 5.1. `-XX:+AlwaysPreTouch` is not a mandatory default

Latency-sensitive configurations sometimes test:

```shell
java -Xms2g -Xmx2g -XX:+AlwaysPreTouch -jar app.jar
```

`AlwaysPreTouch` instructs the JVM to touch memory pages at startup, shifting part of backing-memory fault cost into startup. **Trade-off:** longer startup time and higher early committed/resident memory; unfavorable for autoscaling, cold starts, or tightly RAM-constrained setups.

Never add `AlwaysPreTouch` blindly just because it appears as a "GC optimization" tip in older tuning guides. Measure startup time, RSS, and actual latency.

## 6. `-XX:MaxGCPauseMillis`: a soft goal, not an SLA

G1 uses a pause-time prediction model to pick how many regions to collect and adjust young-generation sizing. The primary flag expressing this target is:

```shell
# Example: G1 aims for roughly 150 ms GC pauses.
java -Xmx2g -XX:MaxGCPauseMillis=150 -jar app.jar
```

Per Java SE 27 documentation, G1 defaults to **`-XX:MaxGCPauseMillis=200`** (milliseconds). This is a **soft goal**: G1 strives to meet it using its model and historical data, yet individual pauses can exceed the target due to live object volume, reference processing, system time, Full GCs, or other factors.

### 6.1. Lowering the pause goal does not always improve quality

Suppose a service has 400 ms p99 latency and typical 30 ms GC pauses. Lowering the pause goal from 200 to 50 ms **is unlikely to improve** p99, because the real bottleneck probably sits in SQL/HTTP or application locking.

When lowering the pause goal:

- G1 may **shrink the number of young regions** per collection.
- Young collection frequency may rise.
- Total GC CPU work and throughput may suffer.
- If the target sits below what the workload/hardware permits, G1 cannot guarantee meeting it.

### 6.2. Raising the pause goal also has a purpose

For a throughput-oriented batch job, you might test:

```shell
java -Xmx2g -XX:MaxGCPauseMillis=300 -jar BatchMain
```

Giving G1 a wider pause budget **can** let it collect more regions at once and reduce overhead. Still, raising 200 to 300 ms **does not guarantee** the batch finishes faster; benchmark completion time and actual CPU/GC cost.

### 6.3. Pause target differs from interval between GCs

`MaxGCPauseMillis` controls target **pause duration**, not directly "run GC at most once per minute." G1 documentation also covers advanced settings around pause spacing over time; investigate those only when logs show back-to-back GC pauses genuinely causing harm.

## 7. Do not pin young generation size while using G1's pause goal

A common mistake is copying settings from another collector and adding:

```shell
# Do not use as default G1 settings:
# -Xmn512m
# -XX:NewRatio=2
# -XX:NewSize=512m -XX:MaxNewSize=512m
```

These options **constrain or fix the young generation**, depriving G1 of its primary lever for adapting collection work to meet the pause goal. Java 27 G1 guidance recommends **letting the JVM size the young generation automatically**, unless you have measured an unusual case precisely.

G1 dynamically adjusts young regions (Eden/Survivor) to workload behavior rather than a rigid "young is always 1/3 of heap" rule. For apps with varying allocation rates, automatic adaptation usually beats static sizing.

**This does not mean all young-generation flags were removed from the JVM**; the point is **not using them as default G1 optimizations**, because doing so interferes with meeting pause goals.

## 8. Distinguishing throughput, pause time, and GC CPU usage

A configuration with shorter pauses **may** spend more CPU time on GC. Track all of:

| Observation | What it may mean | Verification step |
| --- | --- | --- |
| Very frequent short pauses/second | Small young gen, high allocation rate | Measure allocations, young sizing, GC CPU |
| Infrequent but long pauses | Each collection does heavy work or copies lots of live data | Read `gc+phases` and pause causes |
| High concurrent GC CPU | Marking, remembered-set work, allocation pressure | Compare app/GC CPU and throughput |
| Full GCs appear | Out of free regions, marking falls behind, or external trigger | Check cause in logs, live set, humongous regions |
| High app p99 but low GC pauses | Unlikely GC is the bottleneck | Inspect traces, DB/network waits, safepoints |

A rough calculation can compute **GC stop time / wall-clock time** to gauge pause overhead. However, that **is not total GC CPU cost**, because G1 also performs concurrent work while the app runs. Never deduce true throughput from stop-the-world milliseconds alone.

## 9. Full GC and evacuation failure: fix by root cause

G1 normally avoids long Full GCs by collecting regions incrementally and finishing concurrent marking early enough. If insufficient regions remain to allocate/evacuate objects, a **Full GC (G1 Compaction Pause)** can occur as a last resort.

Indicators to look for in Java 27 GC logs:

```text
Pause Full (G1 Compaction Pause)
Evacuation Failure: Allocation
Evacuation Failure: Pinned
```

These strings are **event labels**, not output from a specific run. `Evacuation Failure: Allocation` shows G1 lacked enough destination space to move objects. `Pinned` relates to objects that cannot currently be moved, such as objects pinned for native/JNI operations under runtime rules.

### 9.1. Possible causes

- Heap is too small for the **live set** and object growth.
- App has a high allocation rate; objects survive/promote rapidly.
- Concurrent marking starts or finishes **too late** relative to old-generation growth.
- Many **humongous objects** occupy dedicated regions and cause fragmentation.
- High CPU pressure starves concurrent marking so it falls behind.
- `System.gc()` or an external tool triggers a whole-heap collection.

You cannot conclude from a single "Full GC" line alone that the heap has a leak, or that merely raising `-Xmx` solves it.

### 9.2. Remediation order

1. Read logs to identify whether the Full GC came from **allocation failure**, explicit GC, or another cause.
2. Measure post-GC live set across cycles; check how many objects are genuinely still referenced.
3. Look for humongous regions, allocation spikes, bursts/queues, and long-lived object graphs.
4. Assess heap headroom, CPU quota, and marking progress.
5. Test **one evidence-backed change**: cut allocations, raise heap appropriately, or only afterward adjust advanced parameters.

If Full GCs recur despite ample RAM, investigate **memory leaks**, unbounded caches, backlogs, or unintended reference retention; adding heap only postpones failure.

## 10. Humongous objects: when object size is the issue

In G1, an object is treated as **humongous** when its size is **half a region size or larger**. Such objects are allocated in one or more contiguous regions within the old generation and follow special reclamation/evacuation rules.

Suppose region size is 2 MiB (illustrative assumption):

```text
G1 region size = 2 MiB
                       |
                       v
Object of size >= 1 MiB => humongous

A 2.2 MiB object can occupy 2 regions (4 MiB of region space).
Unused space in the last region cannot be allocated to other
objects until the humongous object is reclaimed.
```

These numbers only illustrate the partitioning rule; the actual size of a `byte[]` includes header/alignment overhead and can cross the threshold even when element count looks slightly smaller.

### 10.1. Signs in GC logs

Track humongous region counts with:

```shell
java -Xmx2g -Xlog:gc+heap=info -jar app.jar
```

In the log, a sample line may look like:

```text
Humongous regions: 12->7
```

This is an **illustrative format sample**, not a fixed good/bad threshold. Compare humongous region counts against old region counts, heap size, marking cycles, and Full GC timestamps.

### 10.2. Ordered remediation steps

1. Check if app code allocates large `byte[]`s, long-held buffers, or loads entire files into the heap in batches.
2. Where contracts allow, split data, stream in chunks, or cap in-memory payload sizes.
3. If many humongous objects genuinely hurt GC, test a **larger region size** via `-XX:G1HeapRegionSize` in a controlled measurement.
4. Check side effects: region count, remembered sets, evacuation time, and waste from larger regions.

**Do not bump region size as a universal "trick" for every heap.** Changing region size may reduce humongous classifications while forcing G1 to evacuate more live data per region and altering footprint.

## 11. IHOP and concurrent marking: understand before tuning

As the old generation fills, G1 must trigger **concurrent marking** early enough to identify reclaimable old regions. That trigger threshold is **IHOP** (*Initiating Heap Occupancy Percent*).

In current Java 27 configurations, G1 uses **adaptive IHOP** by default: it observes allocation/marking behavior in past cycles to estimate when to start. Thus, the initial value **is not a permanently fixed hard threshold**.

```text
Old generation occupancy grows
              |
       Adaptive IHOP estimate
              |
              v
       Concurrent Start
              |
              v
       Concurrent Marking
              |
     Marked early enough?
           /       \
         yes        no
         |           |
    Mixed GCs    Risk of running out
         |       of evacuation regions
         v           |
   Reclaim old       v
                  Full GC risk
```

### 11.1. Do not copy static thresholds from old articles

Java SE 27 documents **`-XX:+G1UseAdaptiveIHOP`** and **`-XX:G1IHOP`**. While adaptive IHOP is enabled, `G1IHOP` acts mainly as the **initial** value before G1 gathers enough data to adapt. You can disable adaptive mode as documented and set a manual threshold, but only when clear evidence proves prediction fails for a specific workload.

**It is not recommended** to disable adaptive IHOP or hardcode an old-version threshold when starting G1 tuning. Read GC logs, measure promotion/marking, and address allocation pressure or heap headroom first.

### 11.2. Related advanced knobs

| Option | Purpose | When to consider |
| --- | --- | --- |
| `-XX:ConcGCThreads` | Max threads for concurrent GC tasks | Marking falls behind and CPU headroom remains |
| `-XX:ParallelGCThreads` | Max threads for parallel GC work during pauses | Evidence of CPU/parallel phase bottleneck, not just high p99 |
| `-XX:G1IHOP` and adaptive IHOP | Predict/trigger marking | Only after confirming marking cycles start too late |
| `-XX:G1ReservePercent` | Adjusts reserve/headroom used in adaptive occupancy calculations per tuning docs | Evacuation pressure after reviewing heap/headroom |
| `-XX:G1HeapRegionSize` | Change region size | Clear humongous/remembered-set pressure |

These are **advanced options**, not flags to enable all at once. Before deploying, verify exact flag names/semantics against the **documentation for your JDK build** and test with measurements; HotSpot can change ergonomics and flag names across versions.

## 12. Low latency goals: reading pause breakdowns

If GC logs show **Pause Young** or **Mixed GC** exceeding targets, find where time is spent. G1 supports detailed phase logging:

```shell
java -Xmx2g -Xlog:gc*=debug:file=gc-debug.log:time,uptime,level,tags:filecount=5,filesize=20M -jar app.jar
```

`gc*=debug` can produce huge logs; enable it only during targeted measurements or investigations. You can narrow it down:

```shell
java -Xmx2g -Xlog:gc+phases=debug,gc+cpu=info -jar app.jar
```

### 12.1. Notable timing groups

- **Ext Root Scanning / Code Root Scan:** scanning required reference roots.
- **Merge Heap Roots / Scan Heap Roots:** processing remembered sets and cross-region references.
- **Object Copy:** copying live objects during evacuation.
- **Reference processing:** processing reference types and related structures.
- **GC CPU User/Sys/Real:** comparing CPU time against wall time of the pause.

Do not look at one phase name and guess a flag change. For example, long Object Copy may reflect **large live data** or insufficient CPU/memory bandwidth; lowering `MaxGCPauseMillis` shrinks work per pause, yet the app might also need fewer live objects or less copied data.

### 12.2. Reading User, Sys, and Real properly

In GC CPU logs:

```text
User=0.19s Sys=0.00s Real=0.01s
```

This is a format example from documentation. `User` is total user-space CPU time, `Sys` is kernel time, and `Real` is wall-clock duration. With multiple parallel GC worker threads, **User can exceed Real** because it sums CPU time across threads.

If `Sys` or `Real` is unusually high, examine CPU throttling, OS scheduling, page faults, and host/container memory pressure before tweaking heap zones.

## 13. Throughput: optimizing by job completion time

For batch/ETL jobs, throughput can outweigh pause-time tails:

```text
Priority 1: batch finishes quickly
Priority 2: CPU/RAM stay within budget
Longer GC pauses are acceptable
```

Sensible workflow:

1. Measure wall time of the identical batch and total CPU.
2. Determine how much CPU GC takes and how it affects runtime.
3. Try **relaxing the pause goal** so G1 has more freedom over young/mixed work.
4. Check whether growing the heap cuts GC pressure or just increases memory cost.
5. If G1 still misses and latency is not required, **benchmark Parallel GC** as an alternative Java 27 collector.

Two **alternative** configurations:

```shell
# A: keep default G1 with hypothetical heap.
java -Xmx2g -XX:+UseG1GC -jar BatchMain

# B: relax pause goal to test throughput.
java -Xmx2g -XX:+UseG1GC -XX:MaxGCPauseMillis=300 -jar BatchMain
```

Conclude B is better only if under identical load it cuts completion time/CPU or meets another target metric. **Never declare performance better simply because GC count dropped.**

### 13.1. Should you adjust GC thread counts?

HotSpot chooses `ParallelGCThreads` and `ConcGCThreads` automatically from CPU and heap. Under small CPU quotas, setting too many GC threads manually causes contention/throttling; with abundant CPUs, adding threads does not guarantee higher throughput due to synchronization and memory bandwidth limits.

Test only when logs/JFR show GC phases or marking are genuinely concurrency-bound and spare CPU exists. Change **one flag**, re-benchmark, then decide whether to keep or revert.

## 14. Container memory: Java heap differs from total process memory

A container's memory limit covers **more than `-Xmx`**:

```text
Container memory / process footprint
      |
      +-- Java heap            (-Xmx is the heap maximum limit)
      +-- Metaspace / class metadata
      +-- JIT code cache
      +-- Native thread stacks
      +-- Direct buffers / native allocations
      +-- GC/JVM internal structures
      +-- Mapped memory and OS components
```

Setting `-Xmx` to 100% of container memory **is unsafe** because everything else still needs RAM. If a container is killed by the OS/orchestrator for hitting its memory limit, you may **never see** a Java `OutOfMemoryError`: the Java process is terminated externally.

### 14.1. Fixed heap vs. memory-percentage heap

Two common strategies:

```shell
# Approach A: explicit heap limit (example).
java -Xmx1g -jar app.jar

# Approach B: calculate heap ceiling as a percentage of JVM-visible RAM (example).
java -XX:MaxRAMPercentage=60 -jar app.jar
```

`-XX:MaxRAMPercentage` helps determine **maximum Java heap size** relative to available memory detected by the JVM; it is **not** an absolute cap on the whole process. 60% here is a **hypothetical figure**, not a Java 27 default or optimal ratio for every container.

When choosing a percentage, budget for metaspace, native allocations, thread stacks, buffers, GC overhead, page cache, and spikes. Verify that the JVM accurately detects container memory/CPU limits in your actual runtime.

### 14.2. `-Xms = -Xmx` has trade-offs with autoscaling

A fixed heap with `AlwaysPreTouch` can smooth resizing-related latency in some workloads. However, holding memory high upfront hurts **density**, cold starts, HPA/VPA behavior, and cost. In RAM-conscious deployments, G1 can shrink/uncommit unused heap per JVM policy; do not disable that capability without measuring.

### 14.3. Native memory needs separate tools

If RSS rises without matching growth in heap used, do not just raise `-Xmx`. You may need **Native Memory Tracking (NMT)**:

```shell
# Enable at JVM startup; incurs overhead.
java -XX:NativeMemoryTracking=summary -Xmx1g -jar app.jar
```

With appropriate process permissions, inspect NMT summary via `jcmd`; this tool focuses on JVM-tracked allocations and **does not guarantee covering every native allocation from external libraries**.

## 15. G1, ZGC, and Parallel GC: choosing by workload

Java SE 27 offers multiple collectors. G1 is a strong starting point, **not** an exclusive choice.

| Collector | Target profile | When to test |
| --- | --- | --- |
| **G1** | Balances throughput, memory, and pause-time goals | Most services without ultra-low pause requirements |
| **ZGC** | Minimizes pauses via more concurrent work, trading throughput/CPU | Services highly sensitive to latency that accept the cost |
| **Parallel GC** | Maximizes throughput, accepts stop-the-world pauses | Batch/compute jobs without strict pause SLAs |
| **Serial GC** | Low thread-coordination overhead, for tiny environments | Small workloads/very low CPU counts; benchmark first |

There is no rule that "large heaps require ZGC" or "batch always means Parallel." Outcomes depend on live set, allocation rate, hardware, and JDK build. If G1 with sensible heap/goals misses metrics, benchmark an alternative collector on the **same workload** rather than stacking poorly understood flags.

## 16. Unified GC logging: observe accurately before tuning

Java SE 27 uses **JVM Unified Logging** via `-Xlog`. Legacy logging flags such as `-XX:+PrintGCDetails` or `-Xloggc` are not the modern approach to prefer.

### 16.1. Practical logging levels

```shell
# Basic GC observation to console.
java -Xlog:gc -jar app.jar

# Detailed GC phases and heap info; can be very verbose.
java -Xlog:gc* -jar app.jar

# Investigate phase timings and CPU usage.
java -Xlog:gc+phases=debug,gc+cpu=info -jar app.jar

# Write rotating log file (example; directory must allow writing).
java -Xlog:gc*:file=gc.log:time,uptime,level,tags:filecount=5,filesize=10M -jar app.jar
```

These commands are **alternative ways to launch**, not four JVMs to run at once. When combining multiple `-Xlog` options, verify ordering and override rules in the JVM docs.

### 16.2. Reading a GC log line

A generic line may look like:

```text
[2.345s][info][gc] GC(3) Pause Young (Normal)
                           (G1 Evacuation Pause) 90M->28M(256M) 12.3ms
```

**This is an illustrative format sample**; numbers and event IDs do not come from a real app measurement. Read it as:

- `2.345s`: uptime when logged, depending on chosen decorators.
- `GC(3)`: GC event ID.
- `Pause Young (Normal)`: collection kind.
- `90M->28M(256M)`: heap occupancy before/after and heap size at the event.
- `12.3ms`: reported pause duration.

Do **not** infer that dropping from 90 MiB to 28 MiB represents total process memory savings; that is heap telemetry at one event, excluding native memory. Nor should you assume every "free" region on the heap is immediately returned to the OS.

### 16.3. Controlled log collection

G1 debug logs add storage overhead and can alter workload timing; pick sensible capture windows, set retention/rotation limits, and restrict read access. GC logs are generally less sensitive than heap dumps, yet can still expose process names, paths, flags, and system details—never publish them casually.

## 17. `jcmd` and JFR: current observation tools

`jcmd` is a JDK tool for requesting diagnostics from a running JVM when proper permissions and attach support exist.

Sample commands using `12345` as a **hypothetical PID**:

```shell
jcmd 12345 VM.version
jcmd 12345 VM.flags
jcmd 12345 VM.command_line
jcmd 12345 GC.heap_info
```

`VM.flags` verifies the effective HotSpot values instead of guessing from startup scripts. `GC.heap_info` gives heap status; it **does not by itself** explain high latency.

### 17.1. Java Flight Recorder

**JFR** records runtime events and correlates allocation/GC with application behavior:

```shell
# Example: record for 2 minutes into a protected directory.
jcmd 12345 JFR.start name=g1-review settings=profile duration=120s filename=g1-review.jfr
```

Examine these data groups:

- GC pauses and phases.
- Allocation rates and allocation hotspots.
- CPU, thread activity, relevant blocking/safepoint events.
- Correlation with requests/traces over time.

Available events/stats depend on JDK, recording configuration, and profiling level. Do not assume enabling JFR alone automatically performs full memory-leak analysis.

### 17.2. Native Memory Tracking

If the JVM was launched with:

```shell
java -XX:NativeMemoryTracking=summary -jar app.jar
```

You can inspect:

```shell
jcmd 12345 VM.native_memory summary
```

NMT adds overhead and mainly tracks HotSpot/JVM-managed memory; it does not necessarily capture every allocation in third-party native libraries. When container RSS climbs without matching Java heap growth, pair NMT with OS/container memory metrics.

### 17.3. Heap histograms and heap dumps

`jcmd` also provides diagnostic commands:

```shell
jcmd 12345 GC.class_histogram
# Take a heap dump only when approved and in secure space with capacity:
# jcmd 12345 GC.heap_dump /secure/diagnostics/heap.hprof
```

Heap histograms and dumps can incur substantial overhead/pauses. **Heap dumps can contain passwords, tokens, session data, personal information, and the entire object graph**, so enforce access controls, encryption/retention, and sensitive-data handling. Never run high-impact commands casually in production.

## 18. Java 27 example: observing heap and GC counts

`Demo.java` below allocates a controlled volume of objects, retains a small portion, and reads `java.lang.management`. It **does not** attempt exact performance benchmarking, create a memory leak, or require external libraries.

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.util.ArrayList;
import java.util.List;

public class Demo {
    private static final int BLOCK_BYTES = 16 * 1024;

    private static void printSnapshot(String phase) {
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        long used = memory.getHeapMemoryUsage().getUsed();
        long committed = memory.getHeapMemoryUsage().getCommitted();
        long max = memory.getHeapMemoryUsage().getMax();

        System.out.println(phase + " heap used=" + used
                + " committed=" + committed + " max=" + max);

        for (GarbageCollectorMXBean gc
                : ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.println("  " + gc.getName()
                    + " collections=" + gc.getCollectionCount()
                    + " timeMs=" + gc.getCollectionTime());
        }
    }

    public static void main(String[] args) {
        printSnapshot("Before");

        List<byte[]> retained = new ArrayList<>();
        long checksum = 0;

        for (int i = 0; i < 12_000; i++) {
            byte[] block = new byte[BLOCK_BYTES];
            block[0] = (byte) i;
            checksum += block[0];

            if (i % 250 == 0) {
                retained.add(block);
            }
        }

        System.out.println("Retained blocks: " + retained.size());
        System.out.println("Checksum: " + checksum);
        printSnapshot("After ");
    }
}
```

Compile and run to observe G1:

```shell
javac Demo.java
java -Xms32m -Xmx128m -XX:+UseG1GC -Xlog:gc* Demo
```

Values `32m` and `128m` serve only this standalone exercise; **never** copy them as production heap sizes.

### 18.1. Interpreting results accurately

- `GarbageCollectorMXBean` names, collection counts, and times depend on JDK/runtime; **there are no fixed numeric outputs**.
- Per API docs, `getCollectionCount()` and `getCollectionTime()` may return `-1` if undefined.
- `getCollectionTime()` is approximate cumulative time as recorded by the runtime, not a latency percentile metric.
- `getHeapMemoryUsage()` is a **snapshot**, not a peak meter or memory leak detector.
- The runtime may optimize some allocations; logs and numbers are not a reliable benchmark without a proper workload.

Production GC tuning requires representative load testing, JFR/logs, and application SLOs, not a synthetic demo.

## 19. Case study: p99-sensitive online API

**Hypothetical context:** A web service has a 350 ms p99 response time, requires p99 under 250 ms, max heap 2 GiB, default G1.

### 19.1. Diagnose first

Observation:

```text
p99 HTTP: 350 ms
G1 Pause Young p99: 28 ms
DB query p99: 260 ms
```

These numbers are **illustrative**, not real measured telemetry. Here, cutting `-XX:MaxGCPauseMillis` from 200 to 100 **cannot fix** most tail latency. Prioritize query latency, pool wait times, indexes, and downstream services.

Another scenario:

```text
p99 HTTP: 350 ms
Frequent G1 Mixed GC pauses of 180-260 ms
Object Copy / Scan Heap Roots dominate pauses
```

Here, GC is likely a major contributor. Run controlled experiments:

1. Inspect allocations and live data volume, especially caches/buffers.
2. Check heap headroom and concurrent marking.
3. Test `-XX:MaxGCPauseMillis=100` or an appropriate heap increase **one factor at a time**.
4. Compare app p99, GC pause distribution, CPU, and request throughput under identical load.
5. If tail pauses still miss requirements and cost permits, benchmark ZGC.

**Never promise 250 ms p99 simply by setting a 100 ms pause goal.**

## 20. Case study: throughput-oriented batch job

**Hypothetical context:** Batch ETL processing 15 million records with no short-pause SLA, yet constrained by CPU and RAM limits.

Baseline:

```text
Completion time: 22 minutes
Very frequent short Young pauses
Significant GC concurrent CPU
Zero Full GCs
```

Options to evaluate:

- Cut needless object allocations inside transformation loops.
- Tune processing batch size properly without loading the whole dataset into the heap.
- Compare default `MaxGCPauseMillis` against a higher value, such as 300 ms.
- If needed, compare G1 and Parallel GC at identical heap size and CPU quota.

**Measure results by** completion time, records/second, and CPU/RAM per unit of work. A configuration with more GC pauses that finishes faster can still win if it meets objectives; conversely, low pause totals with high CPU cost may fall short.

## 21. Case study: container-memory-constrained service

**Hypothetical context:** A container has a 1 GiB memory limit. At peak, the app uses around 550 MiB heap, while native memory and other components consume significant additional RAM.

Do not set:

```shell
# Risky when container has only 1 GiB:
# java -Xmx1g -jar app.jar
```

That is because `-Xmx` caps only the Java heap, **not** process RSS. A starting point to test is allocating an appropriate share of memory to the heap:

```shell
# Illustrative example, NOT a universal optimal config:
java -XX:MaxRAMPercentage=60 -Xlog:gc -jar app.jar
```

Choosing 60% requires validating native footprint, GC headroom, and real container limits.

### 21.1. Branching by observation

| Observation | Priority investigation |
| --- | --- |
| Java heap near `-Xmx`, high old occupancy, repeated GC | Live set, retention/leak, heap sizing, allocation pressure |
| Container OOMKilled while Java heap still has room | Native memory, direct buffers, metaspace, thread stacks, external allocations |
| Frequent Full GCs and humongous regions | Payload sizes, streaming, region size **only after measuring** |
| RSS climbs after startup then plateaus | JIT, heap growth, caches, native allocator — not enough to prove a leak |
| Memory climbs unboundedly across load cycles | Appropriate heap dump/JFR/NMT, object ownership, reference persistence |

Looking only at JVM heap used on dashboards can miss most reasons a container gets killed.

### 21.2. Do not let diagnostic tools worsen the incident

When memory is critically low, taking a heap dump can stall the app or fill up the filesystem. Enabling NMT at `detail` also adds overhead. Keep a safe incident response plan: capture existing metrics/logs first, and take dumps/recordings only within approved budgets into protected storage.

## 22. Diagnostic table: symptom → evidence → action

| Symptom | What to collect | Priority action |
| --- | --- | --- |
| p99 climbs while GC pauses stay short | Traces, downstream latency, safepoints | Do not tune GC before finding the bottleneck |
| Very frequent Young GCs | Allocation rate, young size, GC CPU, live data | Reduce allocations; consider pause goal/heap if suitable |
| Long Young pauses, high `Object Copy` | `gc+phases=debug`, live bytes, promotion | Reduce live set/copying; inspect young sizing |
| Long Mixed GCs | Old region candidates, remembered-set phases | Check old live set, cross-region refs, pause goal |
| Full GC due to allocation failure | `Pause Full`, `Evacuation Failure`, heap/old occupancy | Reduce pressure, add sensible headroom, check concurrent marking |
| Full GC tied to `System.gc()` | GC cause, invoking app/tool | Identify caller and remove unnecessary explicit GC |
| Many humongous regions | `gc+heap=info`, object sizes, payloads | Chunk/stream data; only afterward test `G1HeapRegionSize` |
| Concurrent marking cannot finish on time | Mark cycles, promotion rate, CPU quota | Cut allocations, add headroom; advanced flags with evidence |
| High GC CPU, falling throughput | GC logs/JFR and CPU profiles | Find object churn; evaluate relaxing pause goal |
| Heap stays high after GC | Post-marking live set, retained paths | Find unbounded caches, leaks, backlogs, static refs |
| Container OOMKilled without Java OOME | Container events, RSS, NMT, direct buffers | Budget native memory; do not blindly raise `-Xmx` |
| GC logs show high `Sys` time | GC CPU lines, OS metrics | Check CPU throttling, page faults, memory pressure |
| Larger heap does not improve p99 | Identical A/B workload and metrics | Stop raising heap; investigate non-GC bottlenecks |

**One symptom can have multiple causes.** This table guides investigation rather than mapping "one symptom to one flag."

## 23. Evidence-based tuning and rollback workflow

A GC change should be accepted only after verifying **application goals**, not merely because "GC logs look prettier."

### 23.1. Recommended workflow

1. **Set baseline:** JDK build, collector, flags, CPU/memory limits, workload, p95/p99/max pauses, throughput, and app SLOs.
2. **State hypothesis:** e.g., "too many young collections because pause goal is overly tight; relaxing target may cut GC CPU."
3. **Change one variable:** e.g., change only `MaxGCPauseMillis` from 200 to 300.
4. **Run identical workload:** long enough and repeatedly enough to avoid noisy single-run conclusions.
5. **Compare multi-dimensionally:** response-time tail, throughput, error rate, CPU, heap/RSS, GC pauses, Full GCs.
6. **Keep or revert:** if goals are missed or regressions occur, roll back to the baseline config.
7. **Record evidence:** save experiment ID, JDK version, command-line options, metrics, and decision.

### 23.2. Example comparison table

Suppose a service is load-tested under identical load:

| Illustrative metric | Baseline G1 | Trial A |
| --- | ---: | ---: |
| `-Xmx` | 2 GiB | 2 GiB |
| `MaxGCPauseMillis` | 200 ms | 100 ms |
| GC pause p99 | 85 ms | 62 ms |
| API p99 | 220 ms | 218 ms |
| Throughput | 6,000 req/s | 5,500 req/s |
| Total CPU | 65% | 76% |

All numbers are **hypothetical**. Here, A lowers GC pause p99, yet API p99 barely changes while throughput drops and CPU rises. If the goal is higher throughput with p99 under 250 ms, **A is likely not worth keeping**.

Conversely, if the application had a much tighter limit and GC truly caused tail spikes, the benefit might justify the CPU cost. Decisions must follow SLOs.

### 23.3. Why record the JDK build?

Each JDK release can improve G1 policies, region selection, heap sizing, or phase costs. Never carry tuning flags verbatim from Java 11/17/21 into Java 27 while ignoring updated defaults.

Consistent with this lesson's guidance, settings must be **verified against Oracle Java SE 27 documentation and the running JVM**. Advanced/experimental flags or legacy flag names do not become sound recommendations merely because they appeared in an old blog post.

## 24. Common mistakes when tuning G1

| Practice | Why it is unsuitable | Better alternative |
| --- | --- | --- |
| Copying 20 flags from an old GC config | Conflicting interventions in ergonomics; flags may change meaning | Start from defaults; tune only with measurements |
| Treating `MaxGCPauseMillis=50` as a hard SLA | G1 is not a real-time collector | Track pause distribution and app SLOs |
| Lowering pause goal as far as possible | More frequent GCs, potentially worse throughput | Test carefully against latency/CPU |
| Pinning young size with `-Xmn` | Prevents G1 from adapting work inside pauses | Let young sizing adapt automatically |
| Looking only at GC count, ignoring elapsed work | Fewer GCs do not automatically mean faster | Measure throughput and p99 |
| Raising `-Xmx` for every issue | Fixes neither database, CPU, locks, nor native OOM | Identify the real bottleneck |
| Setting `-Xmx` to 100% of container limit | Leaves no RAM for native memory | Leave headroom and measure RSS |
| Setting `-Xms` equal to `-Xmx` for every microservice | Increases startup time and needless footprint | Use only when latency/footprint evidence shows benefit |
| Enabling `AlwaysPreTouch` in every container | Can slow cold starts and raise RSS | Check goals; measure trade-offs |
| Changing `G1HeapRegionSize` without reading humongous logs | Can increase live data copied per region | Measure `gc+heap=info` first |
| Disabling adaptive IHOP immediately | Removes workload-driven adaptation | Keep adaptive; change only with clear evidence |
| Assuming concurrent GC has zero pauses | G1 still has stop-the-world phases | Read pause events properly |
| Calling `System.gc()` to "clean up" before requests | Triggers expensive collections without fixing retention | Let the JVM manage GC; fix object lifecycles |
| Assuming `OutOfMemoryError` always means bad GC flags | May be a leak, allocation spike, or native/DB resource | Investigate root cause |
| Comparing load tests with different CPU/memory quotas | No valid basis for comparison | A/B test in identical environments |
| Reading heap used and concluding RSS equals heap | JVM uses many off-heap regions | Inspect NMT and container metrics |
| Taking an uncontrolled production heap dump | Long pauses/I/O, risks exposing sensitive data | Follow authorized diagnostic procedures |
| Using deprecated flags from old examples | Unfit for Java 27; may have no effect | Use `-Xlog` and current flags |
| Blaming every p99 spike on GC | Systems also have network/SQL/schedulers | Correlate traces with GC timestamps |
| Picking collectors by hype | Every collector has trade-offs | Benchmark G1/ZGC/Parallel against SLOs |

## 25. Operational checklist before changing G1 flags

1. **Verified the HotSpot/Java 27 build and current GC?** Check via `VM.flags` or startup logs.
2. **Is the primary goal latency, throughput, or memory footprint?** Are there quantitative criteria?
3. **Measured GC pause p95/p99/max and frequency?** Correlated with application traces?
4. **Is GC actually contributing significantly to SLO violations?**
5. **What are heap used, committed, live set, and allocation rate?** Is there abnormal object retention?
6. **Does `-Xmx` fit the memory budget?** Accounted for native memory/container limits?
7. **Do you actually need to change `-Xms` or `AlwaysPreTouch`?** Measured startup/RSS?
8. **Is `MaxGCPauseMillis` overly tight for target throughput?** Have data before tightening/relaxing?
9. **Is young generation pinned via `-Xmn`/`NewRatio`?** If so, evaluated the impact?
10. **Are there Full GCs or evacuation failures?** Identified causes from logs?
11. **Are there many humongous objects?** Tried restructuring allocations/payloads before altering region size?
12. **Does concurrent marking finish early enough?** Are CPU quota and headroom adequate?
13. **Inspected GC phases and `gc+cpu`?** Any abnormal system time or throttling?
14. **Do `-Xlog` commands have rotation, retention, and safe file permissions?**
15. **Could JFR/heap dumps expose secrets?** Are protection policies in place?
16. **If heap is stable while RSS grows, checked NMT/native allocations?**
17. **Was the new config compared under identical workload, JDK, CPU/RAM, and data?**
18. **Measured app throughput, p99, CPU, and error rate after the change?**
19. **Is there a rollback plan and saved experiment metadata?**
20. **If G1 misses targets, benchmarked an alternative collector instead of adding random flags?**

## 26. Summary

**G1** is the default and sensible choice for many Java 27 applications because it balances throughput with relatively short GC pauses. However, **G1 does not guarantee hard pause bounds**; meeting SLOs depends on the application, workload, live set, CPU, RAM, and systems outside the JVM.

The tuning sequence should be **set goals → capture baseline → read logs → measure heap and allocations → test heap size/pause goal → evaluate workload-level metrics**. With G1, prefer starting from defaults, `-Xmx`/`-Xms` as needed, and `-XX:MaxGCPauseMillis` as a **soft goal**. Never pin the young generation or disable adaptive heuristics without evidence.

When facing Full GCs, evacuation failures, or humongous pressure, investigate the **root cause** rather than reaching for a flag with a matching name. When running in containers, remember that **Java heap differs from total process memory**, and logs/JFR/NMT must be used carefully.

The ultimate aim of GC tuning is not minimizing every GC event count: it is **meeting application requirements within acceptable resources and costs**, backed by repeatable experiments and a rollback plan.

## References

- [Java SE 27 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html) — regions, young/old, concurrent marking, mixed collections, humongous objects, and defaults.
- [Java SE 27 — Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html) — default-first guidance, heap/pause goals, Full GC, latency/throughput tuning.
- [Java SE 27 — Available Collectors](https://docs.oracle.com/en/java/javase/27/gctuning/available-collectors.html) — G1, Parallel, Serial, and ZGC selection criteria.
- [Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-Xmx`, `-Xms`, `MaxGCPauseMillis`, `MaxRAMPercentage`, `-Xlog`, and log file rotation.
- [Java SE 27 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html) — `jcmd`, JFR, native memory tracking, and performance troubleshooting tools.
- [Java SE 27 — The jcmd Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html) — `VM.flags`, `GC.heap_info`, `VM.native_memory`, and `JFR.start`.
- [Java SE 27 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html) — `getCollectionCount` and `getCollectionTime`.
- [Java SE 27 — MemoryMXBean](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/MemoryMXBean.html) — heap and non-heap usage info.
- [Java SE 27 — Java Flight Recorder API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.jfr/jdk/jfr/package-summary.html) — runtime event recording and analysis.

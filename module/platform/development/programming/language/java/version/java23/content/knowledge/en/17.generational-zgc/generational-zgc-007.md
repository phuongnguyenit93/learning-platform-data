# Heap Limits and Headroom for Concurrent Collection

Generational ZGC performs most of its collection work concurrently with application threads. While GC marks objects, processes references, and reclaims memory, the application continues allocating objects. Therefore, the heap must have enough room for live data as well as allocations that occur before GC reclaims sufficient space.

When sizing ZGC, distinguish four concepts: `-Xmx` is the upper limit of the Java heap; *live set* is the amount of data still retained after garbage has been collected; *allocation rate* is the speed at which the application creates new data; *heap headroom* is the remaining free space needed to continue allocating while GC is working. `-XX:SoftMaxHeapSize` adds a soft threshold for ZGC to optimize footprint, but it does not replace the hard `-Xmx` limit.

There is no fixed headroom percentage that fits every application. Measure the live set, allocation rate, concurrent cycle duration, and allocation bursts on a real workload before deciding heap sizes.

## 1. Status of Generational ZGC on JDK 27

ZGC is a low-latency garbage collector in HotSpot. Generational ZGC was introduced in JDK 21 per JEP 439. JDK 23 made generational mode the default per JEP 474; JDK 24 removed non-generational mode per JEP 490.

On JDK 27, enable ZGC with:

```bash
java -XX:+UseZGC -jar application.jar
```

There is no need to enable preview or use the `-XX:+ZGenerational` flag. The `ZGenerational` flag belongs to the old model and was removed starting in JDK 24. The contents of this article apply to current Generational ZGC.

ZGC automatically tunes generation sizes, the number of GC threads, and tenuring thresholds according to the workload. Oracle recommends starting with default settings and treating `-Xmx` as the most important tuning knob. Only modify advanced flags once data proves the current configuration does not meet requirements.

## 2. Four Concepts to Separate

| Concept | Meaning | Question to Answer |
| --- | --- | --- |
| `-Xmx` | Maximum Java heap size the JVM is allowed to use | Does the heap have enough capacity for the live set and allocations while GC runs? |
| Live set | Objects still reachable and required to remain after GC reclaims garbage | After a collection cycle, how much data does the application genuinely need to keep? |
| Allocation rate | Amount of new objects or bytes allocated by the application per unit of time | How quickly does the application consume headroom? |
| Heap headroom | Remaining free capacity to serve allocations while GC is processing | Is there enough space for allocation bursts and for GC to complete? |

These quantities are related but not interchangeable. An application may have a small live set yet a very high allocation rate because it continuously creates temporary objects. Conversely, an application may have a large live set but a low allocation rate. Both cases require different sizing approaches.

## 3. `-Xmx`: Upper Limit of the Java Heap

`-Xmx` sets the maximum heap size. When ZGC needs more space to satisfy allocations or maintain sufficient headroom during a concurrent cycle, the heap can grow up to this limit. If the heap reaches `-Xmx` before GC has reclaimed enough memory, the application may wait on allocations, experience allocation stalls, or eventually throw `OutOfMemoryError: Java heap space`.

Example configuring an 8 GB heap limit:

```bash
java -XX:+UseZGC -Xms2g -Xmx8g -jar application.jar
```

The numbers above only illustrate syntax. You cannot conclude 8 GB is sufficient solely from input data size, concurrent request count, or host RAM capacity. You must measure live objects, allocation rate, and GC execution time on a representative workload.

`-Xmx` is the limit for the Java heap, not the total memory limit of the process. The process also needs off-heap memory, such as:

- Metaspace and class metadata.
- JIT code cache.
- Thread stacks for platform threads and virtual threads.
- Direct buffers, native allocations, and native libraries.
- Internal JVM and GC data structures.
- Shared libraries, memory mappings, and other process memory regions.

In containers, budget for off-heap components and sidecar processes. If `-Xmx` is set right next to the container memory limit, RSS may exceed the limit even before the Java heap reaches `-Xmx`, causing the OS to kill the container.

## 4. Live Set: Data That Must Actually Be Retained

The live set is the amount of data still referenced by the application after garbage is reclaimed. It typically includes caches, sessions, object graphs actively serving requests, active business data, and other long-lived objects.

Do not take an arbitrary `heap used` reading as the live set. Before GC collects, `heap used` can include many objects that are no longer referenced yet not reclaimed. To estimate the live set, observe heap occupancy after comparable GC cycles, combining GC logs, JFR, and object retention data.

With Generational ZGC, observe both the young and old generations. Newly created objects can die early in the young generation; objects surviving multiple cycles can be retained or promoted to the old generation. Therefore, record:

- Heap occupancy after collection cycles.
- Long-lived data and the growth rate of the old generation.
- Survival rate of objects across young collection cycles.
- Caches or collections whose sizes grow over time.
- Unexpectedly retained references, which can indicate a memory leak.

If post-GC occupancy climbs steadily across many cycles under the same stable workload, investigate whether the live set is growing. Increasing `-Xmx` can delay running out of heap, but it will not fix a memory leak or an unbounded cache.

## 5. Allocation Rate: Speed of Consuming Headroom

Allocation rate expresses how much memory the application allocates per unit of time, typically in MB/s or GB/s. This is not the amount of live memory. An application can allocate gigabytes per minute yet retain only a small fraction after GC because most objects have short lifetimes.

The higher the allocation rate, the faster the application consumes remaining headroom while ZGC runs concurrently. If a GC cycle stretches out due to CPU scarcity, a large live set, or heavy workload, the application can allocate a great deal more data before memory is reclaimed.

Do not measure only the average allocation rate. Observe:

- Allocation rate over short intervals to detect bursts.
- Peak allocation rate during peak hours.
- Allocations by thread, class, and call site.
- Object survival rate and the volume of data kept long term.
- Concurrent GC cycle duration during high-allocation periods.
- CPU contention between application threads and GC threads.

Two applications with the same average allocation rate can still need different headroom. One application allocating steadily can be predictable; another producing large bursts within a few seconds may need significantly more free space to avoid allocation stalls.

## 6. Heap Headroom in Concurrent Collection

With collectors that stop the application for most of the collection, application allocations pause during those stoppages. ZGC does most of its work concurrently, so allocations still occur while GC processes the heap.

Headroom is the remaining capacity to satisfy allocations until GC finishes enough work and can reuse memory regions. It must cover allocations generated during the time GC needs to process the current workload, including fluctuations in allocation rate and cycle duration.

Multiplying the observed allocation rate by the concurrent cycle duration can serve as a **diagnostic estimate** of how much data might be created during a cycle. This is not a fixed formula for setting `-Xmx`: allocation rate varies over time, GC cycles vary in length, objects can die or survive, and ZGC manages young/old generations adaptively. Cross-check estimates against heap occupancy, GC logs, and actual peak bursts.

One way to visualize it:

```text
Maximum Java heap (-Xmx)
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│  Live set that must be kept                                 │
│  ┌───────────────────────────────┐                          │
│  │ reachable objects             │                          │
│  └───────────────────────────────┘                          │
│                                                             │
│  Headroom for allocations while GC runs                     │
│  ┌──────────────────────────────────────────────┐           │
│  │ normal allocations + bursts                  │           │
│  └──────────────────────────────────────────────┘           │
│                                                             │
│  Reserve for fluctuations and practical limits              │
└─────────────────────────────────────────────────────────────┘
```

This diagram illustrates conceptual relationships only and does not depict proportional capacities. Headroom is not a separately configured fixed heap region; it is the empty space that must remain sufficient within the heap limit while the application continues allocating.

If headroom is too small, GC may fail to keep up with allocations. Symptoms can include allocation stalls, increased latency, continuous GC activity, heap hitting `-Xmx`, or `OutOfMemoryError`. If the heap is sized too generously, the application may consume unnecessary memory budget. The goal is choosing a limit sufficient for peak workloads at a reasonable resource cost.

## 7. `-XX:SoftMaxHeapSize`: Soft Threshold, Not a Hard Cap

`-XX:SoftMaxHeapSize` gives ZGC a soft limit for sizing the heap. ZGC tries not to grow the heap past this threshold, but it is still allowed to exceed the soft limit up to `-Xmx` if needed to avoid stalling the application while waiting for GC to reclaim memory.

Example:

```bash
java -XX:+UseZGC \
  -Xms2g \
  -Xmx8g \
  -XX:SoftMaxHeapSize=6g \
  -jar application.jar
```

In this illustrative example, ZGC uses 6 GB as a soft limit for heuristics. If it cannot keep the heap below that level while still meeting allocations, ZGC can grow the heap up to 8 GB. `SoftMaxHeapSize` is not a hard cap and does not replace `-Xmx`.

Treat the soft limit as a footprint target:

- Set `SoftMaxHeapSize` lower than `-Xmx` if you want GC to prefer keeping the heap smaller when the workload permits.
- Leave enough distance to `-Xmx` to allow room for allocation bursts and live set fluctuations.
- If the soft limit is exceeded frequently, examine the live set, allocation rate, and cycle duration before changing the threshold.
- If `-Xmx` is reached, a soft limit cannot save the application from running out of heap; you must address the hard limit or reduce memory pressure.

Do not set a very low soft limit and expect ZGC to always hold the heap there. That can force GC to work more frequently, increase CPU cost, or cause the application to wait on allocations when headroom is insufficient.

## 8. Relationship Between `-Xms`, Uncommit, and Footprint

`-Xms` sets the initial/minimum heap size; `-Xmx` sets the maximum heap size. By default, ZGC can uncommit unused heap regions to return memory to the operating system. By default, regions must remain unused for 300 seconds before becoming eligible to uncommit; this duration is tuned with `-XX:ZUncommitDelay=<seconds>`.

| Configuration | Consequence |
| --- | --- |
| `-Xms` lower than `-Xmx` | Heap can grow as needed and shrink back, though never below `-Xms` |
| `-Xms` equal to `-Xmx` | Heap is kept at a minimum equal to the maximum; ZGC cannot uncommit to shrink below this level |
| `-XX:+ZUncommit` | Enables uncommit behavior; default on JDK 27 |
| `-XX:-ZUncommit` | Disables uncommit, retaining committed heap regions |
| `-XX:ZUncommitDelay=300` | Default duration a heap region must remain unused before it can be uncommitted |

Uncommitting reduces memory footprint and returns memory to other processes, but committing/uncommitting while the application is running is relatively expensive and can affect latency. If ultra-low latency is the top priority and the host has ample RAM, Oracle suggests considering setting `-Xms` equal to `-Xmx` and enabling `-XX:+AlwaysPreTouch` to page-in the heap before the application starts. This configuration keeps a higher footprint and is unsuitable when flexible memory budget sharing is needed in containers.

Do not confuse reserved heap, committed heap, used heap, and process RSS:

| Metric | Meaning |
| --- | --- |
| Reserved | Address space the JVM reserves for the heap; does not mean all of it occupies physical RAM |
| Committed | Portion of the heap the JVM has committed for use |
| Used | Portion of the heap currently holding objects or data counted as in use at measurement time |
| RSS | Resident memory of the entire process, including resident heap and off-heap memory regions |

When measuring memory footprint, look at both committed heap and RSS. A JVM with a large `-Xmx` does not necessarily always consume all that RAM; conversely, RSS can exceed committed heap due to native memory, thread stacks, and other components.

## 9. Measuring Live Set and Allocation Rate with Real Data

Do not pick `-Xmx` using a rule of thumb such as "twice the needed RAM" or "live set plus 30%". Collect data over a sufficiently long duration covering startup, steady state, peak hours, bursts, and low-load periods.

### GC Logs

On JDK 27, use Unified JVM Logging:

```bash
java -XX:+UseZGC \
  -Xms2g -Xmx8g \
  -Xlog:gc*=info,safepoint=info:file=zgc.log:time,uptime,level,tags \
  -jar application.jar
```

GC logs show cycle start/end times, generation activity, heap capacity/occupancy, allocation stalls, and phase durations. Read many consecutive cycles to observe trends rather than inferring from a single log line.

### Java Flight Recorder and JDK Mission Control

JFR records allocation, GC, CPU, and runtime data. A recording can be started when launching the application:

```bash
java -XX:+UseZGC \
  -XX:StartFlightRecording=filename=zgc.jfr,settings=profile,dumponexit=true \
  -Xms2g -Xmx8g \
  -jar application.jar
```

Open the recording in JDK Mission Control to examine allocations over time, allocation sites, threads creating many objects, GC events, and heap usage. Sampling-based allocation profiling helps find hot call sites; do not treat sampling records as an exact byte-for-byte count of every allocation.

### `jcmd` to Inspect JVM State

With the application's PID, the following commands are useful when investigating:

```bash
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
jcmd <pid> JFR.start name=ZgcSizing settings=profile duration=10m filename=zgc-sizing.jfr
```

`VM.flags` reports active flags, `GC.heap_info` provides a snapshot of heap information, and `JFR.start` begins a recording. A single heap snapshot is not enough to determine the live set or allocation bursts; combine this data with GC logs and time-series recordings.

## 10. Measurement-Driven Sizing Process

### Step 1: Determine Memory Budget

Document the RAM limit of the host or container, memory dedicated to the JVM process, and co-located processes. Leave budget for metaspace, code cache, thread stacks, direct/native memory, and GC metadata. Do not set `-Xmx` equal to the entire memory limit.

### Step 2: Measure Live Set in a Representative State

Run a production-like workload and observe heap occupancy after GC cycles. Record the live set at normal load, peak hours, and after bursts. Check long-term growth trends to rule out memory leaks or unbounded caches.

### Step 3: Measure Allocation Rate and Fluctuations

Use JFR/JMC and GC logs to identify average, high-percentile, peak, and burst allocation rates. Break down allocations by thread and call site to see which code creates many objects. Record object survival/promotion since high allocation does not automatically mean a large live set.

### Step 4: Observe Concurrent Cycles

Record how long ZGC takes to complete cycles across different load levels. Compare allocations occurring during those periods against remaining headroom. If CPU is constrained and GC cycles lengthen, required headroom can increase even if the allocation rate stays constant.

### Step 5: Choose `-Xmx` and Load Test

Select a maximum heap so the live set and headroom for in-cycle allocations fit comfortably within the limit while keeping the process inside the memory budget. Do not apply a fixed percentage formula. Test under peak and burst loads, then inspect allocation stalls, heap pressure, latency, and RSS.

### Step 6: Tune `-Xms` and `SoftMaxHeapSize`

If an elastic footprint is needed, keep `-Xms` lower than `-Xmx` and evaluate uncommitting. If consistent latency is the priority and RAM is sufficient, test a fixed heap with `AlwaysPreTouch`. Set `SoftMaxHeapSize` as a soft target only after confirming `-Xmx` is safely large enough; monitor how often the soft limit is exceeded.

### Step 7: Repeat on Real Workloads

Run multiple iterations with the same JDK version, same workload configuration, and same resource limits. Compare p95/p99 latency, throughput, CPU, committed heap, RSS, allocation stalls, and OOMs. Finalize configuration only after results are stable across both peak hours and low-load periods.

## 11. Signs of Insufficient Headroom

| Sign | What to Check |
| --- | --- |
| Allocation stalls appear | `-Xmx`, allocation bursts, live set, and concurrent cycle duration |
| Heap frequently reaches `-Xmx` | Growing live set, allocation rate, object promotion, and GC's ability to keep up |
| GC cycles run continuously | Allocation pressure, concurrent GC CPU, and reclamation duration |
| Latency rises during peak hours | Allocation bursts, CPU contention, commit/uncommit, and GC durations |
| `SoftMaxHeapSize` is exceeded frequently | Whether the soft limit is too low for the workload; still keep enough room up to `-Xmx` |
| RSS approaches memory limit while heap has not hit `-Xmx` | Native memory, direct buffers, thread stacks, metaspace, code cache, and GC overhead |
| Post-GC heap used increases steadily | Growing live set, caches retaining objects, reference leaks, or changing workloads |

Not every tight sequence of GC cycles proves insufficient headroom. An application may create many short-lived objects while GC still keeps up cleanly. Confirm using allocation stalls, heap pressure, latency, and occupancy trends before increasing the heap.

## 12. Related Flags and Careful Usage

| Option | Meaning | Approach |
| --- | --- | --- |
| `-Xmx` | Maximum Java heap | Primary sizing knob; choose from live set, allocation, and memory budget |
| `-Xms` | Initial/minimum heap | Adjusts elasticity and uncommitting capability |
| `-XX:SoftMaxHeapSize` | Soft limit for heap growth | Use to manage footprint, not as a hard cap |
| `-XX:+ZUncommit` | Returns unused heap regions to OS | Enabled by default; evaluate latency if memory scales up/down frequently |
| `-XX:ZUncommitDelay` | Wait time before uncommitting | Default 300 seconds; lowering delay uncommits sooner, though recommitting also has cost |
| `-XX:ZAllocationSpikeTolerance` | Tolerance factor for predicting allocation spikes | Default 2.0; consider adjusting only when burst patterns have been measured |
| `-XX:+AlwaysPreTouch` | Pages-in heap before the application runs | Can stabilize latency with a fixed heap, in exchange for memory required upfront |

Do not adjust `ZAllocationSpikeTolerance` to mask an `-Xmx` that is too small. This flag describes the spike factor heuristics anticipate; it does not create extra physical capacity and does not replace measuring allocation rates. Also do not lower `ZUncommitDelay` just to shrink RSS quickly if workload traffic is about to ramp back up.

## 13. Two Example Configurations for Different Goals

The two configurations below illustrate two operational goals and are not recommended sizings for every system.

### Prioritizing Consistent Latency, Fixed Heap

```bash
java -XX:+UseZGC \
  -Xms8g -Xmx8g \
  -XX:+AlwaysPreTouch \
  -jar application.jar
```

The heap is held at a fixed level and paged in before the application starts. This avoids runtime commits/uncommits, though it requires a memory budget sufficient for the entire heap and off-heap regions.

### Prioritizing Flexible Footprint

```bash
java -XX:+UseZGC \
  -Xms2g -Xmx8g \
  -XX:SoftMaxHeapSize=6g \
  -jar application.jar
```

The JVM can scale the heap up and down, uncommit unused regions after the delay, and try to keep the heap near the soft limit. When the workload needs more space, ZGC can still exceed 6 GB up to the 8 GB limit. This configuration should be tested across both peak and idle periods to balance RSS against latency.

## 14. Common Misconceptions

- **Treating `-Xmx` as RAM the JVM always uses:** `-Xmx` is a heap limit, not RSS or committed heap.
- **Treating live set as `heap used` at any moment:** `heap used` before GC still contains uncollected garbage.
- **Looking only at average allocation rate:** bursts and concurrent cycle duration reveal how fast headroom can be depleted.
- **Using a fixed headroom formula:** needs vary by live set, allocation, survival, CPU, and GC duration.
- **Treating `SoftMaxHeapSize` as a hard cap:** ZGC can exceed the soft limit up to `-Xmx` to avoid application stalls.
- **Setting `-Xmx` equal to container memory limit:** the process also requires native memory, metaspace, stacks, direct buffers, and GC metadata.
- **Lowering `ZUncommitDelay` to fix heap shortage:** uncommit only returns unused regions; it does not increase headroom needed during concurrent cycles.
- **Increasing heap to hide a memory leak:** a larger heap only delays running out of memory if the live set grows unchecked.
- **Using old non-generational ZGC options:** JDK 24 removed that mode; JDK 27 only uses Generational ZGC.
- **Tuning multiple flags simultaneously:** it is hard to tell which change helped or hurt. Change one group at a time and re-measure.

## 15. Practical Workflow

1. Run the application on the exact JDK 27 and a representative workload.
2. Record `-Xms`, `-Xmx`, `SoftMaxHeapSize`, memory limit, and RSS.
3. Use GC logs and JFR to measure post-GC live set, allocation rate, allocation bursts, and cycle duration.
4. Identify when the heap nears `-Xmx`, whether allocation stalls occur, and whether GC has enough CPU to finish concurrent work.
5. Choose `-Xmx` from the measured live set plus observed headroom, not from a fixed ratio.
6. Choose `-Xms` according to elasticity or consistent-latency goals; understand its effect on uncommit.
7. Set `SoftMaxHeapSize` only after the hard maximum is safely large enough.
8. Rerun peak/burst workloads and monitor latency, throughput, CPU, committed heap, RSS, stalls, and OOMs.
9. Change one group of parameters at a time, saving configurations and recordings for comparison.

Sizing Generational ZGC is a balancing problem between the live set, allocation rate, the time GC needs to reclaim memory, and the process memory budget. `-Xmx` sets the hard limit; headroom keeps allocations flowing during concurrent cycles; `SoftMaxHeapSize` helps control footprint with a soft target. A solid configuration must be determined from GC logs, JFR, and actual load rather than derived from a fixed heap formula.

## References

- [The Z Garbage Collector — Java SE 27 GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html) — live set, headroom, `-Xmx`, `SoftMaxHeapSize`, uncommit, and large pages.
- [The java Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-XX:+UseZGC`, `ZAllocationSpikeTolerance`, `ZUncommit`, `ZUncommitDelay`, and JVM options.
- [Diagnostic Tools — Java SE 27](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html) — JFR, JDK Mission Control, `jcmd`, allocation, and heap diagnostics.
- [Troubleshoot Memory Leaks — Java SE 27](https://docs.oracle.com/en/java/javase/27/troubleshoot/troubleshooting-memory-leaks.html) — using JFR to analyze object retention and live data.
- [JEP 439: Generational ZGC](https://openjdk.org/jeps/439) — introduces Generational ZGC.
- [JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — makes Generational ZGC the default in JDK 23.
- [JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — removes non-generational mode in JDK 24.
# Analyzing Allocation Rate, Live Data, and Memory Pressure in G1 GC (Java 10+)

## 1. Lesson Objectives

**G1 (Garbage-First Garbage Collector)** divides the heap into **regions**, prioritizing reclaiming regions containing lots of garbage and seeking to balance throughput with pause-time goals. In **Java 10**, **JEP 307 — Parallel Full GC for G1** made G1's **Full GC** path execute **in parallel** rather than on a single thread as in prior releases, helping trim worst-case pauses in scenarios requiring whole-heap collection. This mechanism remains present in current JDKs.

However, a change to the **Full GC algorithm** cannot solve why an application runs out of memory:

- Full GC is still **stop-the-world**, not a concurrent GC.
- GC cannot reclaim objects **still reachable**.
- If an application allocates too fast, keeps many objects alive long-term, or creates very large arrays, G1 can still run out of space to evacuate objects and be forced into Full GC.
- The operational objective is **reducing the need for Full GC**, not merely adding threads after Full GC starts appearing.

To diagnose, analyze three perspectives:

1. **Allocation rate** — bytes of new objects allocated per second.
2. **Live data/live set** — objects still alive that must be retained/moved during GC.
3. **Memory pressure** — real strain on young, old, evacuation reserve, concurrent marking time, and heap/container limits.

This lesson uses **Java 17+** to run code along with supported **Unified GC Logging, JFR, jcmd, jstat, MXBeans** tools. References to G1 in Java 10 provide version context; do not use legacy logging flags that have been replaced.

After this lesson, you will know how to distinguish churn from retention, read `Pause Full (G1 Compaction Pause)`, inspect eden/survivor/old/humongous regions, analyze evacuation failures, judge when increasing heap or reducing allocations helps, and verify with a deterministic Java program.

## 2. What Does G1 Do with a New Object?

Conceptual diagram:

~~~text
Application creates object
    |
    +--- regular object -------> Eden regions (young)
    |                                  |
    |                         Young GC (stop-the-world)
    |                           /                 \
    |                   No longer live           Still live
    |                     reclaimed            evacuate/copy
    |                                               |
    |                                      Survivor or Old
    |
    +--- humongous object ---> Old/Humongous regions
                                           |
                                  Concurrent marking
                                           |
                                      Mixed GC
                                           |
                              Reclaim suitable old regions
                                           |
                          If lacking room to continue allocating
                                           |
                                   Full GC (fallback)
~~~

Regular objects are allocated in **eden**. During young GC, G1 processes young regions, copies live objects to survivor/old, and can then reuse the source regions. Dead objects do not need copying.

When old data grows sufficiently, G1 starts **concurrent marking** to identify old regions with suitable garbage ratios; then **mixed collections** can reclaim old regions incrementally instead of waiting until the heap runs completely out of space.

A **humongous object** is an object whose size is **at least half a G1 region** per current JDK definitions. They are normally allocated directly into a contiguous sequence of regions in the old generation, bypassing the regular eden/survivor path.

### Which Type of GC Are We Talking About?

| Type / Phase | Main Work | Pauses Application? |
| --- | --- | --- |
| **Young GC** | Evacuates young regions | Yes, stop-the-world |
| **Concurrent marking** | Analyzes heap/old liveness | Mostly concurrent; has short app-stopping phases |
| **Mixed GC** | Evacuates young plus selected old regions | Yes, stop-the-world incrementally |
| **Full GC** | Whole-heap collection/compaction as last resort | Yes, typically a heavy pause |

Do not lump **mixed** and **Full** together just because both touch the old generation. When measuring latency, classify by log event name instead of using the term "major GC," which lacks a uniform contract across collectors and tools.

## 3. Parallel G1 Full GC Since Java 10: Right and Wrong

**JEP 307** parallelized eligible tasks in G1's Full GC path, reducing worst-case pause times compared to the earlier single-threaded Full GC algorithm. When using G1 on modern Java, parallel phases can use JVM-chosen workers; `-XX:ParallelGCThreads` is one of the related flags.

Example:

~~~bash
java -XX:+UseG1GC -Xms128m -Xmx128m -XX:ParallelGCThreads=4 -Xlog:gc* -cp classes G1PressureDemo retain
~~~

- `-XX:+UseG1GC`: explicitly selects G1.
- `-Xms`/`-Xmx`: heap bounds; these are **heap** bytes, not total process memory.
- `-XX:ParallelGCThreads`: workers for parallel GC tasks, **not exclusive** to Full GC.
- `-Xlog:gc*`: observes current GC events.

**Do not infer that the command above definitely produces a Full GC.** G1 may finish the program with only young GCs or negligible GC depending on runtime/workload.

Parallelization **does not**:

- Turn Full GC into a concurrent process.
- Create extra heap beyond `-Xmx`.
- Free objects still retained by caches, queues, or static maps.
- Guarantee pauses under a hard deadline.
- Make all other GCs "fast no matter how many threads run."

The right goal: understand why G1 has to stop to compact the **whole heap** and reduce that need.

## 4. Allocation Rate — Measuring Object Creation Speed, Not Heap-Used Growth

**Allocation rate** is defined as:

~~~text
allocationRate = allocatedBytesInWindow / elapsedSeconds
~~~

For example, an application allocates **2 GiB of objects in 10 seconds**:

~~~text
2 × 1024 MiB / 10 s = 204.8 MiB/s
~~~

This is the **total bytes allocated** in the window, including objects reclaimed immediately afterward. Do not use the difference between two `heap used` snapshots in place of total allocation.

A hypothetical scenario:

~~~text
At t=0: heap used = 200 MiB
Over 10 s: allocates 2048 MiB of objects
Over 10 s: multiple GCs reclaim 1950 MiB
At t=10: heap used ≈ 298 MiB
~~~

Although used rose by ~98 MiB, total allocation was still ~2048 MiB. These numbers are illustrative only, omitting other interactions.

### Thread-Local Allocation Buffers (TLAB)

Most small objects are allocated via **TLABs** to curb synchronization. Large objects or special cases may fall outside TLABs. When measuring per-thread allocation, understand:

- Bytes **allocated** do not equal bytes **still live**.
- Allocation results from a thread usually require computing deltas over time.
- JFR event `jdk.ObjectAllocationSample` samples rather than recording every allocation.
- Certain TLAB-related JFR events also have specific sampling/emission rules and must not be naively summed as exact total bytes.

To find **classes/stacks causing high allocation**, use JFR/JDK Mission Control. For per-thread byte totals, inspect `jdk.ThreadAllocationStatistics` or `com.sun.management.ThreadMXBean` in supporting HotSpot environments; be sure to reconcile time windows and measurement scope clearly.

## 5. Live Set — What Is Actually Alive?

A **live object** is an object GC evaluates as still reachable from **GC roots** (thread stacks, static fields, JNI roots, and related reference sources). They cannot be reclaimed while still active under reachability semantics.

Example inside a method:

~~~java
byte[] payload = new byte[4096];
cache.put("request", payload);
~~~

If `cache` holds the reference long-term, the array can survive across many GCs. If the cache evicts the entry and no other root holds it, the array becomes eligible for reclamation.

Distinguish four terms:

| Term | Meaning | Note |
| --- | --- | --- |
| **Allocated bytes** | Total bytes allocated over a time window | Can far exceed heap size |
| **Live set** | Data that must be kept because it remains reachable | Cannot be read directly from one young-GC log sample |
| **Occupied/used heap** | Bytes currently occupied per JVM accounting at a point in time | May include unreclaimed garbage in old |
| **Retained size** | Capacity kept alive via references to a specific object/root | Used in leak analysis with heap dumps/dominator trees |

A `heap used after Young GC` number **is not the exact whole-heap live set**: the old generation may still hold unreachable objects not yet reclaimed by mixed/full GC.

### Difference Between a Leak and Cache Warm-Up

- **Cache warm-up:** live baseline climbs for a while and then plateaus at its designed cap.
- **Memory leak/abnormal retention:** retained object count grows needlessly or fails to drop back as expected even under steady workload.
- **Temporary backlog:** queues grow during a burst and shrink once consumers catch up; if backlogs never drain, they can become persistent pressure.

One Full GC **is not enough** to confirm a leak. Track **trends across multiple cycles**, combined with heap dumps/GC roots and application behavior.

## 6. Memory Pressure Is Not Simply Percent Heap Used

G1 memory pressure comes from a **combination of factors**:

1. **Live-set floor:** how many objects truly must stay.
2. **Allocation rate:** how quickly young regions fill up.
3. **Promotion/old allocation rate:** how fast old regions are consumed.
4. **Free regions for evacuation:** is there room to copy live objects out of source regions?
5. **Marking duration:** does concurrent marking finish before old gets too crowded?
6. **Humongous fragmentation:** are there enough **contiguous** regions for large objects?
7. **CPU resources:** do marking/evacuation have enough CPU, or are they throttled?
8. **Heap size and container limits:** do `-Xmx` plus native/metadata areas fit within the actual budget?

A steady 80% heap can be less urgent than a 65% heap climbing rapidly with failing evictions/backpressure. Always read the **trend line**, not a single "80% used" figure in isolation.

### Max Heap, Committed, and RSS Differ

~~~text
max heap       Java heap limit set by -Xmx
committed heap heap memory requested/committed by the JVM
used heap      memory occupied at the time of measurement
process RSS    resident memory of the entire process, including off-heap areas
~~~

Raising `-Xmx` can give GC more breathing room, yet if container memory is too small, the OS may kill the JVM for **native/total RSS** even before throwing `java.lang.OutOfMemoryError: Java heap space`.

## 7. Survival and Promotion: Why New Live Data Pressures Old

After a young GC:

- Dead objects in eden → region can be reused.
- Live objects → copied to survivor, or **promoted** to old depending on age/size/G1 decisions.
- Humongous objects → usually allocated directly via old/humongous regions.

Two conceptual metrics:

~~~text
survivalRatio ≈ survivingBytesYoung / relevantYoungBytes
promotionRate ≈ promotedBytes / elapsedSeconds
~~~

**These are not formulas you can always fill straight from a single GC log line.** G1 uses adaptive sizing and collects differing region sets across GCs. Claiming "promotion X MiB/s" requires observing metrics with matching semantics or properly instrumented profilers.

Consider two workloads with the exact same 200 MiB/s allocation:

| Trait | A: Short-Lived Data | B: Heavy Retention |
| --- | --- | --- |
| Allocation rate | 200 MiB/s | 200 MiB/s |
| Objects dying in young | Many | Fewer |
| Survival/promotion | Usually low | Can be high |
| Old occupancy | Likely stable | May climb steadily |
| Full GC risk | Does not arise solely from high allocation | Increases if reclamation cannot keep up |

**High allocation ≠ memory leak.** Still, heavy allocation can cause frequent young pauses, raise GC CPU, and hurt throughput even when old is stable. Assess **latency and throughput** alongside memory pressure.

## 8. G1 Marking, Mixed GC, and Lead Time

G1 does not necessarily reclaim old immediately when an old object becomes garbage. It runs **concurrent marking** to identify which old regions are worth reclaiming, then collects them in **mixed GCs**.

Conceptual flow:

~~~text
Old occupancy rises
       |
       v
Reaches marking initiation threshold (IHOP)
       |
       v
Concurrent Start → Concurrent Marking → Remark/Cleanup
       |
       v
Space-Reclamation phase (mixed collections)
       |
       v
Old regions with lots of garbage are reclaimed
~~~

**IHOP (Initiating Heap Occupancy Percent)** has an **adaptive** adjustment mechanism based on workload behavior in current JDKs. If the app abruptly switches to holding data longer or allocating humongous objects, predicted thresholds may lag behind.

If object flow into old accelerates while marking is unfinished, G1 can run short on evacuation space and fall into Full GC.

**Do not reflexively disable adaptive IHOP or lower thresholds manually** after one unusual GC. Confirm the timeline: when marking started, how long it ran, where old/humongous grew, and whether CPU was scarce.

## 9. Humongous Objects and Fragmentation

In current G1, an object sized **at least half a G1 region** is considered **humongous**.

For example, with a 2 MiB region size: objects around 1 MiB or larger in actual size can fall into the humongous group. Actual object size includes headers and alignment, not just `byte[].length`.

Points to remember:

- Humongous objects usually reside in **a contiguous sequence of regions** in old.
- Leftover tail space in the last region can go wasted while the object remains live.
- In normal collection phases, G1 usually does not move them like small objects; special reclamation mechanisms apply.
- Humongous allocations can trigger GC early when crossing observed thresholds.
- Even with overall free heap remaining, **contiguous regions** may still run short for new allocations.

Therefore, when encountering Full GC + rising `Humongous regions`, search for places allocating:

- very large `byte[]`/char buffers;
- reading entire huge files/images/JSON payloads instead of streaming;
- compression/decompression producing a monolithic buffer;
- gathering entire query results into one giant array.

`-XX:G1HeapRegionSize` is a tuning option to consider **after gathering data**. Larger regions can cut the count of objects classed as humongous, yet alter other GC costs; it is not a default substitute for fixing allocations.

## 10. Evacuation Failure and Full GC

During young/mixed GC, G1 must move **live objects** to destination regions. When relocation cannot complete, logs may show lines like:

~~~text
Evacuation Failure: Allocation
Evacuation Failure: Pinned
Evacuation Failure: Allocation/Pinned
~~~

In modern G1 documentation:

- **Allocation:** insufficient suitable destination memory to move objects.
- **Pinned:** some objects are pinned, e.g., due to native/JNI, and cannot move at that time.

This describes **current JDKs**; do not back-project every `Pinned` detail onto Java 10. For **Java 10 Parallel G1 Full GC**, what matters is whether the application and G1 have enough space and speed to reclaim memory **before needing Full GC**.

A Full GC line typically features:

~~~text
Pause Full (G1 Compaction Pause)
~~~

Full GC can follow evacuation failure, yet **is not always caused by allocation failure**: `System.gc()` or external tools can request a collection. Inspect **GC cause and preceding event sequences**, rather than concluding from a single line.

## 11. Reading GC Logs: Do Not Confuse Occupancy with Allocation

A set of **format-illustrating** lines, not logs from the program below:

~~~text
[3.50s][info][gc] GC(12) Pause Young (Normal) (G1 Evacuation Pause) 220M->90M(512M) 14.2ms
[5.80s][info][gc] GC(13) Pause Young (Concurrent Start) (G1 Evacuation Pause) 310M->150M(512M) 17.0ms
[9.20s][info][gc] GC(18) Pause Young (Mixed) (G1 Evacuation Pause) 360M->190M(512M) 28.3ms
~~~

`220M->90M(512M)` only shows **heap used before → after GC**, plus the heap size logged; it **does not** mean:

- Total bytes the app allocated since the last GC equal 130 MiB.
- Whole-heap live data is exactly 90 MiB.
- All 130 MiB were objects unreachable long ago.
- Full GC ran (those lines are actually young/mixed GCs).

To understand young/mixed GC efficiency, check GC type, goal, before/after, collection set, survivor/old/humongous regions, and multi-GC trends.

### Regions Before/After GC

Illustrative example:

~~~text
Eden regions:       35->0(40)
Survivor regions:    4->6(8)
Old regions:       110->112
Humongous regions:  8->8
~~~

- Source Eden regions can be freed after young GC.
- Survivor/old can change as objects are copied/promoted.
- Humongous regions show **regions used for very large objects**.

**Do not read `Old regions: 110->112` as exactly two region-bytes promoted.** Region count is not a pure promoted-bytes counter; effects of reclamation/role changes and GC timing must be considered.

## 12. Java 17+ Diagnostic Toolkit

### 12.1. Unified GC Logging

Enable logging with GC and heap details:

~~~bash
java -XX:+UseG1GC -Xms128m -Xmx128m -Xlog:gc*,gc+heap=debug:file=gc.log:time,uptime,level,tags -cp classes G1PressureDemo churn
~~~

`-Xlog:gc*` records current GC events. `gc+heap=debug` provides finer region/heap details as supported by the JVM.

For deeper investigation, use `-Xlog:gc*=debug` **temporarily**, capture the failure window, and then lower the log level. Debug/trace GC can create large files and add overhead.

Do not use legacy flags like `-XX:+PrintGCDetails` or `-Xloggc:` as modern guidance; Unified Logging `-Xlog` is the proper approach.

### 12.2. jcmd and jstat

With the PID of a running JVM:

~~~bash
jcmd <pid> GC.heap_info
jstat -gcutil <pid> 1000 10
~~~

- `GC.heap_info` reflects heap state at the moment of capture, not the exact live set.
- `jstat -gcutil` takes **10 samples 1000 ms apart** to inspect utilization/counters.
- Inside containers, attach permissions, PID namespaces, and security configs may restrict access.

Do not force `jcmd <pid> GC.run` in production just to trigger a Full GC for measurement — it can cause a major pause, altering the very workload under investigation.

### 12.3. Java Flight Recorder (JFR)

On a running JVM:

~~~bash
jcmd <pid> JFR.start name=allocation-profile settings=profile duration=60s filename=allocation.jfr
~~~

Once `allocation.jfr` is captured, analyze it with **JDK Mission Control**. Useful events:

- `jdk.ThreadAllocationStatistics`: per-thread allocation volume over time.
- `jdk.ObjectAllocationSample`: object allocation samples to find classes/stacks.
- `jdk.ObjectAllocationInNewTLAB` and `jdk.ObjectAllocationOutsideTLAB`: inside/outside TLAB allocation signals depending on recording settings.
- `jdk.GarbageCollection` and `jdk.GCHeapSummary`: correlate GC events with heap states.

**Note:** not every event is enabled in every `.jfc` profile, and some events are **sampled**. Counting events or summing sample sizes does not necessarily equal exact total allocated bytes. For answering "how many exact bytes/second," pick a metric with the right contract.

### 12.4. MXBeans and Heap Dumps

`MemoryMXBean` provides heap used/committed/max at a point in time; `GarbageCollectorMXBean` provides collection counts/times where supported. They do not replace per-thread allocation counters.

Heap dumps + **dominator trees** pinpoint retained sizes and reference chains from GC roots; protect dump files carefully as they can hold **sensitive data** and incur notable overhead.

## 13. Java 17+ Program Distinguishing Churn from Retention

The program below intentionally allocates the **same payload bytes** in both modes, yet only one mode retains part of the arrays in a `List`:

- **churn**: creates many arrays without storing them in a long-lived list.
- **retain**: keeps 1/8 of the arrays per batch, leaving many more arrays reachable at method end.

A `volatile` field holds at least one array and helps prevent optimizations from eliminating unused allocations.

Save file **G1PressureDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class G1PressureDemo {
    private static volatile byte[] last;

    private static void run(String scenario) {
        boolean retain = "retain".equals(scenario);
        int batches = 6;
        int perBatch = 2048;
        int bytesPerArray = 4096;

        List<byte[]> held = new ArrayList<>();
        long requestedPayload = 0L;

        for (int batch = 0; batch < batches; batch++) {
            for (int i = 0; i < perBatch; i++) {
                byte[] block = new byte[bytesPerArray];
                block[0] = (byte) (batch + i);
                requestedPayload += block.length;

                if (retain && i % 8 == 0) {
                    held.add(block);
                } else {
                    last = block;
                }
            }
        }

        System.out.println("scenario: " + scenario);
        System.out.println("requested payload: "
                + requestedPayload / (1024 * 1024) + " MiB");
        System.out.println("retained arrays: " + held.size());
        System.out.println("retained payload: "
                + (held.size() * (long) bytesPerArray)
                / (1024 * 1024) + " MiB");
        System.out.println("last array bytes: " + last.length);
    }

    public static void main(String[] args) {
        String scenario = args.length == 0
                ? "churn" : args[0];

        if (!scenario.equals("churn")
                && !scenario.equals("retain")) {
            throw new IllegalArgumentException(
                    "Use churn or retain"
            );
        }

        run(scenario);
    }
}
~~~

Compile:

~~~bash
mkdir classes
javac -d classes G1PressureDemo.java
~~~

Run on JDK 17+:

~~~bash
java -XX:+UseG1GC -Xms64m -Xmx64m -cp classes G1PressureDemo churn
java -XX:+UseG1GC -Xms64m -Xmx64m -cp classes G1PressureDemo retain
~~~

**Stdout in churn mode:**

~~~text
scenario: churn
requested payload: 48 MiB
retained arrays: 0
retained payload: 0 MiB
last array bytes: 4096
~~~

**Stdout in retain mode:**

~~~text
scenario: retain
requested payload: 48 MiB
retained arrays: 1536
retained payload: 6 MiB
last array bytes: 4096
~~~

Logic output was verified on the JDK. It does **not** include GC log lines; GC event counts depend on the runtime.

### Detailed Explanation

1. **6 × 2048 × 4096 bytes = 48 MiB payload** is the array capacity requested by the program, identical in both modes.
2. `churn`: does not store arrays in the `List`, though `last` still holds one array. Thus `retained arrays: 0` **does not** mean the whole heap has 0 live objects.
3. `retain`: each batch retains 256 arrays → **1536 arrays**, total payload **6 MiB**.
4. `requested payload` **is not absolute JVM allocated bytes**: object headers, alignment, `List` backing array, and runtime objects also consume memory.
5. `retained payload` **is not the whole-heap live set**, only the payload of arrays held by `held` at print time.
6. The experiment does not deliberately force Full GC; the key point is **identical allocation, different retention**.

### Logging Both Modes

~~~bash
java -XX:+UseG1GC -Xms64m -Xmx64m -Xlog:gc*,gc+heap=debug:file=churn-gc.log:time,uptime,level,tags -cp classes G1PressureDemo churn
java -XX:+UseG1GC -Xms64m -Xmx64m -Xlog:gc*,gc+heap=debug:file=retain-gc.log:time,uptime,level,tags -cp classes G1PressureDemo retain
~~~

Compare GC types, heap used before/after, old/humongous regions, and pauses. Because the program is small/fast, logs may not show full old pressure or even any Full GC. **Do not try to cause memory exhaustion by looping endlessly**; production issues require longer, representative workloads with controlled resource limits.

## 14. A Quantitative Example: Same Allocation, Different Old Growth

Suppose two applications process the same request volume and both create **6 GiB of objects in 30 seconds**.

~~~text
Allocation rate = 6 × 1024 MiB / 30 s = 204.8 MiB/s
~~~

Data gathered after **state-comparable** GC cycles:

| Metric | Churn | Retention |
| --- | --- | --- |
| Allocation rate | 204.8 MiB/s | 204.8 MiB/s |
| Live baseline at window start (est.) | 400 MiB | 400 MiB |
| Live baseline at window end (est.) | 410 MiB | 700 MiB |
| Live baseline change | +10 MiB | +300 MiB |
| Interpretation | Likely near-steady | Must investigate retention |

Illustrative numbers only aid reasoning. Live baseline **must not** be estimated from an arbitrary difference between two young GCs when old garbage has not been reclaimed.

**Conclusion:** given the same allocated bytes, if more objects remain alive, copying cost, promotion, and old pressure can be far greater. That is why **live set and allocation rate must be measured together**.

### Estimating Remaining Runway — Use Only as a Heuristic

~~~text
netGrowthRate ≈ (comparableLiveBaseline2 - comparableLiveBaseline1) / Δt
headroom ≈ Xmx - relevantOccupiedBytes - reserve
runway ≈ headroom / netGrowthRate, if netGrowthRate > 0
~~~

Do not present runway as an exact countdown in seconds to OOM: marking, reclamation, load shifts, fragmentation/humongous, committed vs. max, container limits, and allocation feasibility can break the model. Use it as an **early warning signal** combined with other trends.

## 15. Step-by-Step Full GC Analysis Workflow

**Step 1 — confirm the environment.** Collect JDK/vendor build, GC collector, heap flags, CPU count, memory limits, request throughput, and failure timestamp.

**Step 2 — enable adequate logging.** `-Xlog:gc*` and `gc+heap` are good starting points. Keep timestamps to correlate with request latency.

**Step 3 — measure allocation rate.** Prefer JFR/per-thread allocation counters. Record exact units (bytes/s) and measurement window.

**Step 4 — inspect post-GC occupancy.** Observe old regions and used heap after **multiple mixed/concurrent reclaim cycles**; do not call it exact live set without supporting evidence.

**Step 5 — measure survival/promotion.** Check age/survivor logs, object retention sources, and old pressure. Distinguish cache warm-up, backlog, and leaks.

**Step 6 — check humongous allocations.** Look for `Humongous regions: X->Y`, large arrays, big buffers, and contiguous-region needs.

**Step 7 — check Full GC cause.** Is it `Evacuation Failure: Allocation`, `Pinned`, marking falling behind, or `System.gc()`?

**Step 8 — change one factor and re-measure.** Prioritize code fixes, bounding caches/queues, avoiding oversized buffers, and reviewing heap budgets. Try advanced GC flags only with a measurable hypothesis.

If the issue is **prolonged stop-the-world pauses**, also investigate CPU throttling, log I/O activity, safepoints, and reference-processing phases instead of merely raising GC thread counts.

## 16. Situational Symptoms and Investigation Paths

| Observed Symptom | Hypothesis | Next Check |
| --- | --- | --- |
| High allocation, stable old | Many short-lived objects | JFR allocation hotspots, young pause cost |
| Old grows then stabilizes | Valid cache warm-up | TTL/eviction/max size, observation duration |
| Old keeps climbing across mixed cycles | Retention/leak | Heap dump, dominator tree, GC roots |
| Old rises alongside queue depth | Producer faster than consumer | Backpressure and queue metrics |
| `Humongous regions` climbs high | Oversized arrays/buffers | JFR class/stack, payload sizes |
| Evacuation failure Allocation | Insufficient destination regions | Live set, reserve, heap, promotion |
| Evacuation failure Pinned | Pinned objects in native calls | JNI/GC cause, runtime support |
| Full GC due to `System.gc()` | An actor requesting GC | Trace code/tool/agent |
| Low heap used yet high process RSS | Native/off-heap memory pressure | NMT, direct buffers, metaspace, threads |
| Long pauses yet old not growing | CPU, phase cost, live copying, OS/I/O | `gc+phases`, `gc+cpu`, CPU quota |

A **single heap dump** does not prove a leak. Compare retained sizes over time after comparable load windows and trace **reference paths** from GC roots to suspect objects.

## 17. Why Isn't GC Tuning the First Step?

According to Oracle JDK 25's G1 guide, you should generally start with **defaults**, tuning only heap size and pause target when needed. G1 has an automatic mechanism to size the **young generation** to meet pause targets; locking `-Xmn`/young too tightly can strip away that flexibility.

Flags that can be useful **when backed by evidence**:

~~~text
-Xmx                        Java heap limit
-XX:MaxGCPauseMillis        Soft goal for pause duration
-XX:G1ReservePercent        Region reserve to reduce out-of-space risk
-XX:ConcGCThreads           Concurrent marking resources
-XX:G1HeapRegionSize        Region size / humongous threshold impact
-XX:ParallelGCThreads       Workers for parallel GC phases
~~~

### Symptom-Based Choice Examples

- **High allocation yet most die early:** reduce object churn, boxing, buffer copies; do not rush to raise heap solely for allocation rate.
- **Legitimate old live set nearly full:** evaluate raising heap within host limits, trimming retention, or sharding load; adding GC workers **does not create free heap**.
- **Concurrent marking delayed:** check CPU/time, flow into old, reserved regions; only then consider `ConcGCThreads`, `G1ReservePercent`, or IHOP.
- **Humongous fragmentation:** shrink large arrays / switch to streaming; evaluate region size via benchmarks.
- **Full GC from explicit GC:** locate and remove caller where appropriate; do not blame every failure on allocation.

**Do not** flip all the flags above at once: you will struggle to tell which change helped or caused side effects. `MaxGCPauseMillis` is a **goal**, not a hard SLA guarantee; setting it too low can raise collection frequency and hurt throughput.

## 18. Java Heap and Native Memory in Containers

A process also consumes memory outside the heap:

- Metaspace/class metadata.
- Thread stacks.
- Direct buffers, memory-mapped files.
- Code cache and JIT/compiler data.
- GC bookkeeping, JNI/native libraries.

If a container gets OOM-killed while heap used is not high, inspect **RSS, cgroup memory limits, and native allocations**. Do not raise `-Xmx` because that can leave even less room for native memory.

Native Memory Tracking can help:

~~~bash
java -XX:NativeMemoryTracking=summary -XX:+UseG1GC -Xmx128m -cp classes G1PressureDemo churn
~~~

In a running process with NMT enabled:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

NMT incurs overhead and does not track every native allocation from all libraries. Enable selectively and protect diagnostic output.

## 19. Building Useful G1 Dashboards/Alerts

Track at least:

1. **Heap used/committed/max**, Old/Humongous regions.
2. Allocation rate and allocation sources by thread/class.
3. Promotion or survival data appropriate for the collector.
4. Young/mixed/full GC counts and p95/p99 pauses.
5. Total GC time/GC overhead and GC CPU.
6. Concurrent marking, evacuation failures, and causes.
7. Request rate, p95/p99 latency, queue length, cache size.
8. Container RSS/limit, CPU throttling, and JDK build.

Alerts should combine **multiple metrics at once**: steadily rising old baseline + rising humongous + evacuation failures is far more meaningful than a lone 80% heap sample.

**Name metrics accurately per semantics**: `heapUsedAfterYoungGc` must not be labeled `liveSetExact`. When upgrading JDKs or changing collectors, re-verify telemetry meanings/formats.

## 20. Common Reasoning Errors

| Misconception | Why It Is Wrong | Correction |
| --- | --- | --- |
| "Parallel Full GC means no more pauses." | Still stop-the-world. | Analyze pressure sources; measure pauses. |
| "High allocation means a leak." | Many objects may die young. | Measure survival/old/live baseline. |
| "Heap used grew 50 MiB so exactly 50 MiB was allocated." | GCs ran during the window. | Use JFR/per-thread allocation stats. |
| "After young GC, used heap is the exact live set." | Old may hold unreclaimed garbage. | Inspect marking/mixed and suitable heap dumps. |
| "Full GC always means G1 lacked workers." | Could be missing destination regions, humongous, or explicit GC. | Read the GC cause. |
| "Old regions grew by 2 means 2 region-bytes promoted." | Region count is not a promoted-bytes metric. | Combine multiple sources. |
| "Free heap remaining guarantees room for a huge array." | Humongous needs contiguous regions. | Check fragmentation/region layout. |
| "`-Xmx` equals total process memory." | Native memory also exists. | Measure RSS/NMT/cgroup. |
| "Fixing `-Xmn` helps G1 self-optimize." | Can block adaptive young sizing. | Prefer ergonomics. |
| "JFR allocation samples count every object." | Sampling and settings vary. | Read event semantics. |
| "One Full GC proves a leak." | Many causes exist, including `System.gc()`. | Check time series and GC roots. |
| "Calling `System.gc()` more will solve Full GC." | Adds pauses, does not fix retention. | Find and fix root cause. |
| "Raising `ParallelGCThreads` always improves things." | CPU contention and overhead. | Benchmark one change at a time. |

## 21. Self-Check Questions

### Q1 — Java 10 Feature

**Question:** Did JEP 307 make G1 Full GC concurrent or parallel?

**Answer:** **Parallelized Full GC**; the application still pauses during Full GC.

### Q2 — Allocation Rate

An app creates 2 GiB of objects in 10 seconds, yet heap used only grows by 100 MiB. What is the estimated allocation rate from allocation data?

**Answer:** **204.8 MiB/s**, not 10 MiB/s. Used heap is net occupancy after GC.

### Q3 — Same Allocation, Different Live Data

Two workloads both allocate 48 MiB payload; one keeps 6 MiB payload in a list, the other keeps none in a list. Can you conclude identical old pressure?

**Answer:** **No.** Survival/promotion depend on references and GC timing; differing retention can produce very different old pressure.

### Q4 — Reading Heap Logs

Log `Pause Young ... 300M->110M(512M)`. Can you assert the whole-heap live set is exactly 110 MiB?

**Answer:** **No.** Old regions may still hold unreclaimed garbage.

### Q5 — Humongous

If region size is 2 MiB, what category does an object of actual size 1 MiB fall into?

**Answer:** Under the current **≥ half-region** rule, it is humongous (depending on actual object size including header/alignment).

### Q6 — Full GC Cause

Seeing `Pause Full (G1 Compaction Pause)` after `Evacuation Failure: Allocation`. What should you do first?

**Answer:** Check old/humongous, live set, allocation/promotion, evacuation reserve, and concurrent marking; do not merely add GC workers.

### Q7 — Cache

A cache's occupancy climbs during warm-up and then stabilizes. Does that prove a leak?

**Answer:** No. Observe under steady load, TTL/eviction, and retained references.

### Q8 — JFR

`jdk.ObjectAllocationSample` has 100 `byte[]` events. Can you assert only 100 arrays were allocated?

**Answer:** No. Sampled events do not represent all allocations.

### Q9 — Java Output

How many retained arrays and MiB payload does `G1PressureDemo retain` print?

**Answer:** **1536 arrays, 6 MiB payload**; this excludes headers and objects outside the List.

### Q10 — Increasing GC Workers

If the old live set is near `-Xmx` and genuinely needs to stay alive, will raising `ParallelGCThreads` make fewer bytes survive?

**Answer:** **No.** GC cannot reclaim reachable objects; adjust the heap budget or the application's retention policy.

## 22. Production Investigation Checklist

- [ ] Verify **G1**, JDK version, `-Xms`, `-Xmx`, CPU, and container memory limit.
- [ ] Have sufficiently long GC logs separating young/mixed/Full and causes.
- [ ] Have allocation rate or JFR allocation profile with clear semantics.
- [ ] Track old/humongous and post-GC baselines across suitable cycles.
- [ ] Check survival/promotion, marking duration, and evacuation failures.
- [ ] Check caches, queues, TTLs, backlogs, and object-retaining references.
- [ ] Distinguish heap pressure from native/off-heap/container memory.
- [ ] Evaluate whether the app or external tools issue `System.gc()`.
- [ ] Do not force Full GC just to observe in production.
- [ ] Have before/after latency/throughput measurements for each change.
- [ ] Do not toggle multiple tuning flags together without understanding the cause.

## 23. Summary and References

- **JDK 10 — JEP 307:** G1 Full GC was **parallelized** to cut worst-case pauses, yet remains **stop-the-world**.
- **Allocation rate** reflects bytes created over time; **it cannot be measured by heap-used delta**.
- **Live data** means reachable objects; heap used after young GC may still hold old garbage.
- **Promotion rate**, **old occupancy**, **humongous regions**, and **marking progress** govern Full GC risk far more than allocation rate alone.
- When evacuation space runs out or concurrent mark/mixed cannot keep pace, G1 may fall back to Full GC.
- **GC logs + JFR + live/old progression + workload** give a far more reliable view than one tuning flag or snapshot.
- Prioritize cutting unnecessary retention, optimizing allocation hotspots, and sizing the heap budget before touching advanced G1 flags.

Official references still applicable:

1. [OpenJDK — JEP 307: Parallel Full GC for G1](https://openjdk.org/jeps/307).
2. [Oracle JDK 25 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html).
3. [Oracle JDK 25 — Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html).
4. [Oracle JDK 25 — Garbage Collector Implementation](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-collector-implementation.html).
5. [Oracle JDK 25 — Troubleshoot Performance Issues Using JFR](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html).
6. [Oracle JDK 25 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html).
7. [Oracle JDK 25 — `java` launcher / Unified Logging](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html).
8. [Oracle JDK 26 — G1 and evacuation failure](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-g1-garbage-collector1.html).

**Conclusion:** To find Full GC causes, answer **three questions together**: **how fast** the app creates objects, **how much live data** it retains, and whether G1 still has **enough time and destination regions** to reclaim/evacuate. Parallel Full GC since Java 10 only handles the final fallback better; reducing pressure sources is the sustainable optimization.

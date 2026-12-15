# G1: Heap Regions, Prioritized Reclamation, and Pause-Time Goals

G1 (Garbage-First Garbage Collector) is HotSpot's region-based garbage collector (*region-based collector*). Instead of dividing the heap into generational spaces with fixed boundaries, G1 divides the heap into many equal-sized regions; each region can serve as Eden, Survivor, Old, or Humongous as needed. When collecting, G1 selects a set of regions to process (*collection set*) and prioritizes regions that can reclaim the most memory within a predictable cost.

G1 aims for a pause-time goal set by the application via `-XX:MaxGCPauseMillis`. This is a **soft goal for the JVM to optimize toward**, not a guarantee that every pause will stay below that number. G1 predicts the cost of scanning remembered sets, copying live objects, and processing selected regions to decide how much work can be performed in a single pause.

## Objectives

- Understand the heap region structure and the dynamic role of each region.
- Distinguish Young GC, Mixed GC, and the concurrent marking cycle.
- Understand how G1 selects regions with high reclaimable potential.
- Grasp remembered sets, card tables, and write barriers at the level needed to read GC logs.
- Understand humongous objects and the impact of region size.
- Understand that `-XX:MaxGCPauseMillis` is a soft goal and the trade-offs of changing it.
- Recognize evacuation failure, to-space exhaustion, and Full GC.
- Read Unified GC logs and inspect the heap using `jcmd`.
- Tune G1 based on actual metrics rather than adjusting multiple flags at once.

## 1. G1 divides the heap into regions

G1 divides the Java heap into equal-sized regions. The size is typically chosen automatically by the JVM based on heap capacity; valid values are powers of two between 1 MB and 32 MB. The goal is to keep the region count at a manageable level across many heap configurations.

For example, if the region size is 1 MB and the maximum heap is 32 MB, the heap has about 32 regions. If the region size is 16 MB and the maximum heap is 1 GB, the heap has about 64 regions. This is only an illustrative capacity division; part of the heap may remain uncommitted at a given time.

Related flag:

~~~text
-XX:G1HeapRegionSize=<size>
~~~

Normally, let the JVM choose the region size via ergonomics. Change it only when metrics show the default size is unsuitable, because changing region size affects region count, the humongous threshold, and remembered-set overhead.

### 1.1. Region types

| Region type | Role |
| --- | --- |
| Free | Contains no currently used objects; can be assigned for allocation or evacuation |
| Eden | Where most new objects in the young generation are allocated |
| Survivor | Holds objects surviving one or more young collections |
| Old | Holds longer-lived objects after promotion or direct allocation into old |
| Humongous | Reserved for large objects exceeding G1's threshold |

A region is not permanently bound to one generation for life. After a collection, freed regions can be reused as Eden, Survivor, or Old depending on G1's decisions. Therefore, do not picture the G1 heap as a fixed band of Eden/Survivor/Old spaces.

### 1.2. Young, Survivor, and Old in G1

- New objects are typically allocated in Eden regions.
- Objects surviving a Young GC may be copied into Survivor regions.
- Long-lived objects may be promoted to Old regions.
- G1 adjusts the number of regions for young/old based on allocation pressure, live object count, and the pause target.

Promoting an object does not mean it will remain in the same region forever. In subsequent collections, live objects may continue to be copied to other regions.

## 2. Collection Set and evacuation

During a pause, G1 selects a set of regions to collect called the **Collection Set (CSet)**. G1 pauses application threads for the evacuation pause, identifies live objects in the selected regions, and copies them to target regions.

General workflow:

~~~text
Select regions into CSet
          |
          v
Identify live objects in CSet
          |
          v
Copy live objects to target regions
          |
          v
Update references and metadata
          |
          v
Free source regions
~~~

Evacuation allows G1 to reclaim regions by moving live objects out and then freeing the entire source region. This also helps reduce fragmentation compared to merely sweeping and leaving objects in place.

Pause cost depends on the number of live objects to copy, external references pointing into the CSet, number of selected regions, memory speed, and auxiliary work. A larger CSet can reclaim more memory but generally takes more time.

## 3. Young GC

Young GC collects Eden and Survivor regions belonging to the young generation. This is a stop-the-world evacuation pause: application threads pause while G1 processes the CSet.

During a Young GC:

1. G1 identifies the young regions to collect.
2. Finds live objects, including objects referenced from outside the CSet.
3. Copies live objects to appropriate Survivor or Old regions.
4. Updates references to their new locations.
5. Frees the source regions.

Young GC typically occurs when Eden no longer has enough space for new allocations. G1 can resize the young generation to meet the pause-time goal and allocation rate.

The log typically contains a line such as:

~~~text
[info][gc] GC(0) Pause Young (Normal) (G1 Evacuation Pause) ...
~~~

Exact timing, before/after sizes, and phases depend on the runtime. Do not infer performance solely from Young GC frequency; examine pause duration, allocation rate, live objects, and the application's pause tolerance.

## 4. Mixed GC and reclaiming Old regions

Young GC processes only young regions. After concurrent marking determines object liveness in the old generation, G1 may begin a series of **Mixed GCs**.

Each Mixed GC typically includes in the CSet:

- Young regions needing collection.
- A subset of Old regions evaluated as reclaimable.

G1 does not necessarily collect all Old regions in a single pause. It splits the work across multiple Mixed GCs to balance reclaimed memory against pause duration. After completing the mixed collection cycle, G1 returns to a young-only cycle until another marking cycle is needed.

The log may show a pause such as:

~~~text
[info][gc] GC(n) Pause Young (Mixed) (G1 Evacuation Pause) ...
~~~

Mixed GC is where the meaning of "Garbage-First" shines: G1 prioritizes Old regions with an attractive amount of reclaimable garbage relative to their predicted processing cost, while respecting the pause limit.

## 5. Concurrent marking cycle

To know how many live objects exist in Old regions, G1 must mark reachable objects in the heap. The concurrent marking cycle has the following main phases:

1. **Initial Mark:** initiates marking; in G1, this phase is usually piggybacked onto a Young GC pause.
2. **Root Region Scan:** scans relevant root regions; this phase runs concurrently but must finish before the next Young GC.
3. **Concurrent Mark:** marks reachable objects while application threads continue running.
4. **Remark:** finalizes marking information and processes remaining updates during a pause.
5. **Cleanup:** summarizes results, identifies reclaimable regions, and prepares for mixed collections.
6. **Mixed collections:** collects young regions along with selected Old regions.

Concurrent does not mean the entire cycle never pauses the application. Initial Mark, Remark, Cleanup, and evacuation pauses still have stop-the-world components; only certain marking phases run concurrently with application threads.

### 5.1. SATB — Snapshot-at-the-Beginning

G1 uses a marking technique based on snapshot-at-the-beginning (SATB). When concurrent marking starts, G1 must preserve the ability to identify objects that were reachable at the time of the snapshot, even as the application continues mutating references.

A write barrier before overwriting a reference can record the old value into a buffer for marking to process later. Consequently, an object that was reachable at the snapshot point is not missed simply because an application thread clears or replaces a reference while marking is running.

SATB is part of the correctness mechanism for concurrent marking; do not think of it as an immutable snapshot copying the entire heap at one point in time.

### 5.2. When does marking start?

G1 must start concurrent marking early enough to reclaim Old regions before the heap runs out of space. It relies on an occupancy threshold and an adaptive IHOP (Initiating Heap Occupancy Percent) mechanism to predict when to begin.

Related flags:

~~~text
-XX:InitiatingHeapOccupancyPercent=<percent>
-XX:+/-G1UseAdaptiveIHOP
~~~

In modern configurations, adaptive IHOP is enabled by default in HotSpot; the JVM uses information from prior cycles to adjust the threshold. `InitiatingHeapOccupancyPercent` serves as the initial/starting value for this mechanism, so do not assume setting a fixed percentage always directly controls start time once the adaptive policy has learned data.

Tune IHOP only when GC logs show marking consistently starting too late or too early relative to allocation rate and reclaimability.

## 6. Remembered set and card table

Because each pause collects only a subset of regions, G1 must locate references from external regions pointing to objects inside the CSet without scanning the entire heap.

Each region has a remembered set (RSet) storing information about references from other regions pointing into that region. G1 uses a card table and write barriers to track memory regions that may contain modified references; this information is processed and updated into the remembered set.

Example:

~~~text
Region A (Old) ---- reference ----> Region B (Young, in CSet)
        |                               |
        +---- B's RSet records ---------+
~~~

When G1 collects Region B, it can use the RSet to find external references that need updating after objects are copied. It does not need to scan every object across all of Region A.

RSets make region-based collection feasible, though scanning and updating RSets also carry overhead. An application with heavy cross-region references can increase remembered-set processing cost during pauses.

G1's write barriers support both needs:

- Pre-write barrier supports SATB marking by recording old references when needed.
- Post-write barrier supports tracking cross-region references and updating card/RSet metadata.

Do not try to eliminate write barriers by speculatively changing application code. First measure pause phases and allocation/reference patterns from GC logs.

## 7. Garbage-First: prioritizing reclaimable regions

G1 evaluates Old regions based on the amount of dead objects that can be reclaimed and the predicted cost to process that region. Regions with lots of garbage and relatively low collection cost are typically attractive candidates.

Selection is not based solely on garbage ratio. G1 also considers:

- Expected reclaimable bytes.
- Number of live objects to copy.
- Remembered-set scanning cost.
- Reference processing and updating cost.
- Predicted remaining pause time available.
- Pause-time goal and internal collector constraints.

Thus, "Garbage-First" does not mean G1 always picks the region with the highest garbage ratio independently of cost. It optimizes the set of regions according to a predictive model to reclaim efficiently within the pause budget.

### 7.1. Collection Set and pause budget

During a pause, G1 uses a pause-time model to predict how many regions it can process. With a shorter pause target, the CSet may be smaller; when the target permits longer pauses, G1 may select more regions.

This creates a trade-off:

| Choice | Common impact |
| --- | --- |
| Small CSet | Shorter pauses but fewer regions reclaimed per pause; may require more collections |
| Large CSet | Reclaims more in one pause, though pause times may be longer |
| Regions with many live objects | High copy cost, lower reclaimed memory |
| Regions with lots of garbage | Can reclaim substantial space, though RSet/copy costs still matter |

## 8. Humongous objects

G1 treats an object as **humongous** if its size is greater than or equal to half the region size. Such objects are allocated directly into one or more contiguous humongous regions rather than going through Eden like ordinary allocations.

For example, with a 1 MB region size, objects of roughly 512 KB or larger are considered humongous. Objects larger than one region may occupy multiple contiguous regions.

Humongous allocation characteristics:

- Starts in a humongous start region; subsequent regions may be continuation regions.
- Requires contiguous regions, so free-space fragmentation can hinder allocation even when total free space remains substantial.
- Can put pressure on the old generation and affect marking/collection timing.
- Humongous objects are not handled via the normal Eden allocation path.

GC logs can display the `Humongous regions` count. Monitor this metric if the application frequently allocates large byte arrays, large buffers, or other large objects.

Do not increase region size solely to reduce the number of objects classified as humongous without measuring the impact. Larger regions alter the total region count across the heap, remembered sets, and collection granularity.

## 9. Pause-time goal with MaxGCPauseMillis

Key flag:

~~~text
-XX:MaxGCPauseMillis=<milliseconds>
~~~

The default value is typically 200 ms in HotSpot. This is an ergonomic goal: G1 uses it to adjust young generation sizing and the number of regions placed in the CSet based on cost predictions.

**This is not a hard real-time deadline or strict limit.** A pause can still exceed the goal due to large live data, large remembered sets, slow object copying, allocation pressure, lack of destination regions, OS scheduling, or workload changes.

### 9.1. Lowering the pause target

Example:

~~~text
-XX:MaxGCPauseMillis=100
~~~

A lower value asks G1 to aim for shorter pauses. Potential consequences include:

- Smaller young generation.
- Smaller CSet in certain pauses.
- More frequent GC pauses.
- Higher GC/concurrent work overhead and potentially reduced throughput.
- Under high allocation rates, the collector may experience continuous reclamation pressure.

Lowering the number does not automatically make the application faster. Measure pause percentiles and throughput before and after.

### 9.2. Raising the pause target

Example:

~~~text
-XX:MaxGCPauseMillis=300
~~~

A higher target gives G1 more time to process regions in a single pause. This can reduce collection frequency or increase the number of Old regions reclaimed per Mixed GC, though pauses may become longer and user-facing latency may increase.

### 9.3. Choosing a target based on SLO

Choose the target based on the application's latency budget, rather than picking the lowest possible value:

1. Identify the pause percentile affecting request latency.
2. Distinguish GC pauses from other application wait times.
3. Set a trial target aligned with the SLO.
4. Run the same workload and observe pause distribution, throughput, allocation rate, and heap occupancy.
5. Keep the change only if overall results improve.

## 10. Evacuation failure and Full GC

G1 needs enough free regions as destinations for copying live objects out of the CSet. If insufficient destination regions are available, evacuation can fail or result in `to-space exhausted`.

Common causes:

- Heap too small relative to the live set.
- High allocation rate consuming free regions quickly.
- Many live objects causing high copy volume.
- Humongous allocations consuming contiguous free regions.
- Concurrent marking starting too late or mixed collections not reclaiming enough Old regions.

When evacuation cannot complete as planned, G1 may require a Full GC. Full GC is stop-the-world and typically very expensive; G1 performs whole-heap compaction as a recovery fallback.

Do not treat Full GC as normal collection behavior. If logs show Full GC or to-space exhaustion, investigate heap sizing, live set, allocation rate, humongous allocations, and marking progress.

### 10.1. G1ReservePercent

`-XX:G1ReservePercent` reserves a portion of the heap to reduce the risk of running out of to-space during evacuation.

~~~text
-XX:G1ReservePercent=<percent>
~~~

Increasing the reserve can reduce evacuation failure risk in certain workloads, while also reducing the usable heap left for the application. Do not raise it arbitrarily without evidence in the logs; first determine why G1 is running short of destination regions.

## 11. Commonly used G1 flags today

| Flag | Purpose | Notes |
| --- | --- | --- |
| `-XX:+UseG1GC` | Explicitly selects G1 | Useful for reproducible configurations; G1 is the default collector in server configurations since JDK 9 |
| `-Xms<size>` | Initial/minimum heap | Can be set equal to `-Xmx` if a stable heap size is desired |
| `-Xmx<size>` | Maximum heap | Must be sufficient for live set and allocation pressure |
| `-XX:MaxGCPauseMillis=<ms>` | Pause-time goal | Soft goal, not a hard bound |
| `-XX:G1HeapRegionSize=<size>` | Selects region size | Ergonomic default; change only with metrics |
| `-XX:G1ReservePercent=<percent>` | Reserve for evacuation | Increasing reserve reduces usable heap |
| `-XX:InitiatingHeapOccupancyPercent=<percent>` | Initial threshold for concurrent marking | Adaptive IHOP may adjust it after cycles |
| `-XX:+/-G1UseAdaptiveIHOP` | Enables/disables adaptive IHOP | Usually kept at default unless tuning data indicates otherwise |

Do not change multiple flags simultaneously. Change one factor, run the same workload, and compare GC logs to observe the real effect.

### 11.1. Avoid arbitrarily fixing the young generation size

G1 needs to dynamically resize the young generation to meet the pause-time goal. Forcing a fixed size with settings such as `-Xmn` or `-XX:NewRatio` can restrict G1's ability to adapt and make the pause goal harder to achieve.

Only fix generation sizes when there is a clear measured reason and you understand the impact on collector ergonomics.

## 12. Reading Unified GC logs

JDK 9 introduced Unified Logging. To observe G1, you can start with:

~~~text
-Xlog:gc*:stdout:uptime,level,tags
~~~

To view detailed heap region and phase information:

~~~text
-Xlog:gc*=info,gc+heap=debug,gc+phases=debug:stdout:uptime,level,tags
~~~

Or write to rotating log files:

~~~text
-Xlog:gc*=info,gc+heap=debug,gc+phases=debug:file=logs/gc-%p.log:uptime,level,tags:filecount=5,filesize=10M
~~~

Signals to look for:

| Log line/phase | Question to answer |
| --- | --- |
| `Pause Young` | What are the frequency and duration of Young GCs? |
| `Pause Young (Mixed)` | Is G1 reclaiming Old regions via mixed collections? |
| `Concurrent Mark` | When does marking start/finish and how long does it take? |
| `Eden regions` | How does Eden change after pauses? |
| `Survivor regions` | How many regions hold surviving objects? |
| `Old regions` | Do Old regions increase or decrease after collections? |
| `Humongous regions` | Is there pressure from large objects? |
| `To-space exhausted` | Are destination regions lacking during evacuation? |
| `Pause Full` | Did G1 have to fall back to a Full GC? Why? |

Do not read a single line and jump to conclusions. Combine pause duration, before/after heap sizes, region counts, marking cycles, and allocation rates to understand root causes.

## 13. Inspecting the JVM with jcmd

`jcmd` allows querying a running process:

~~~text
jcmd -l
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
jcmd <pid> VM.command_line
~~~

- `VM.flags` shows the JVM flags currently in effect.
- `GC.heap_info` displays current heap details according to the collector.
- `VM.command_line` helps verify launch options.

Run commands as a user with appropriate permissions and in the right host/container namespace. Diagnostic commands carry varying overhead; avoid running operations that could cause long pauses in production without prior evaluation.

## 14. Complete runnable example on Java 9+

The following program allocates many short-lived batches of byte arrays, retains a few long-lived arrays, and computes a checksum to confirm the data is used. Run with a small heap to observe G1 young evacuations and region statistics. The 1 MB size in the example may be treated as humongous when the region size is 1 MB, since the humongous threshold is half a region.

**File:** `G1RegionPressureDemo.java`

~~~java
import java.util.ArrayList;
import java.util.List;

public class G1RegionPressureDemo {
    public static void main(String[] args) {
        List<byte[]> retained = new ArrayList<>();
        long checksum = 0;

        for (int batchIndex = 0; batchIndex < 64; batchIndex++) {
            List<byte[]> batch = new ArrayList<>();
            for (int item = 0; item < 8; item++) {
                byte[] data = new byte[256 * 1024];
                data[0] = (byte) (batchIndex + item);
                data[data.length - 1] = (byte) item;
                checksum += data[0] + data[data.length - 1];
                batch.add(data);
            }

            if (batchIndex % 16 == 0) {
                byte[] survivor = new byte[1024 * 1024];
                survivor[0] = (byte) batchIndex;
                retained.add(survivor);
            }

            batch.clear();
        }

        System.out.println("retained arrays: " + retained.size());
        System.out.println("checksum: " + checksum);
    }
}
~~~

Compile targeting Java 9 API:

~~~text
javac --release 9 G1RegionPressureDemo.java
~~~

Run with G1 and detailed logging:

~~~text
java -Xms32m -Xmx32m -XX:+UseG1GC -XX:MaxGCPauseMillis=100 -Xlog:gc*=info,gc+heap=debug,gc+phases=debug:stdout:uptime,level,tags G1RegionPressureDemo
~~~

Application output:

~~~text
retained arrays: 4
checksum: 19712
~~~

GC logs will include additional runtime-dependent lines, for example:

~~~text
[info][gc] Using G1
[info][gc] GC(0) Pause Young (Normal) (G1 Evacuation Pause) ...
[info][gc,heap] GC(0) Eden regions: ...
[info][gc,heap] GC(0) Survivor regions: ...
[info][gc,heap] GC(0) Old regions: ...
[info][gc,heap] GC(0) Humongous regions: ...
~~~

In a test run on OpenJDK 24.0.2 with a 32 MB heap, ergonomics selected a 1 MB G1 region size; the log showed Young evacuation pauses and counts of Eden, Survivor, Old, and Humongous regions. Exact pause counts and region counts depend on the JDK build, machine, and workload; do not treat them as fixed application stdout.

## 15. Controlled G1 tuning workflow

1. Measure a baseline with a representative workload: throughput, request latency, allocation rate, and pause percentiles.
2. Enable `-Xlog:gc*` and capture a full realistic load cycle.
3. Identify whether the issue lies in young allocation, old occupancy, marking, remembered sets, humongous allocation, or evacuation.
4. Check live set and heap headroom before increasing `-Xmx`.
5. If pause duration is the issue, adjust `MaxGCPauseMillis` incrementally and measure trade-offs.
6. If marking starts too late, examine adaptive IHOP and allocation rate before changing thresholds.
7. If humongous pressure exists, review object sizes and buffer management; change region size only after measuring.
8. If evacuation failure occurs, check free regions, reserve, live set, and allocation rate.
9. Change only one group of flags at a time, record the configuration, and compare on the same workload.
10. Disable debug/trace logging once diagnostics are no longer needed.

## 16. Common mistakes

| Mistake | Why it is wrong | Resolution |
| --- | --- | --- |
| Thinking G1 has physically fixed Eden/Survivor/Old areas | G1 uses regions with dynamic roles | Track region types in GC logs |
| Thinking every Young GC collects Old regions | Young GC focuses on young regions | Mixed GC adds selected Old regions |
| Thinking Mixed GC collects the entire Old heap in one pause | G1 picks a subset to stay within the pause budget | Monitor the sequence of mixed collections |
| Thinking Garbage-First simply picks the highest garbage ratio | G1 also weighs cost and pause prediction | Read CSet/phase timings and reclaimable bytes |
| Treating `MaxGCPauseMillis` as a hard deadline | It is only an ergonomic goal | Evaluate actual percentiles; pauses can exceed the goal |
| Lowering the pause target as much as possible | Can increase GC frequency and lower throughput | Choose per SLO and measure both latency and throughput |
| Ignoring humongous regions | Large objects may require contiguous regions and cause pressure | Inspect buffer/object sizes and region size |
| Setting `G1ReservePercent` too high | Reduces usable heap for the application | Adjust only when logs indicate to-space exhaustion |
| Setting a fixed IHOP while adaptive IHOP is active | Threshold may be overridden by the adaptive policy | Inspect adaptive state and marking cycles first |
| Forcing a fixed young generation size | Restricts G1's ability to self-adjust | Let G1 ergonomics manage unless special metrics justify it |
| Ignoring `to-space exhausted` | Can lead to evacuation failure and Full GC | Investigate live set, free regions, and allocation rate |
| Concluding from a single GC event | Workload and GC timing vary over time | Collect logs long enough and compare under the same workload |

## 17. Practical guidelines

1. Let G1 choose the region size in most cases.
2. Remember regions have dynamic roles; do not treat generations as fixed areas.
3. Distinguish Young GC, Mixed GC, and concurrent marking.
4. Remember Mixed GC only collects a chosen subset of Old regions per pause.
5. Inspect remembered-set and evacuation phases when pauses are high.
6. Monitor humongous regions if the application allocates large objects.
7. Treat `MaxGCPauseMillis` as a soft goal, not a real-time guarantee.
8. Measure both pause percentiles and throughput when changing the pause target.
9. Keep adaptive IHOP and ergonomic defaults unless logs point to a specific issue.
10. Avoid fixing the young generation with unnecessary flags.
11. Use Unified Logging to observe before tuning.
12. Investigate to-space exhaustion/Full GC instead of blindly increasing heap size.
13. Test one change at a time and preserve baseline metrics.

## 18. Self-check

- What does G1 divide the heap into? Equal-sized regions.
- Are regions permanently fixed as Eden/Survivor/Old? No; roles can change.
- Which regions does Young GC handle? Eden and Survivor regions in the young generation.
- Which regions does Mixed GC add to the CSet? A selected set of Old regions alongside young regions.
- How does G1 select Old regions? Reclaimable potential relative to predicted cost and pause budget.
- What is concurrent marking used for? Identifying live objects in the heap/Old regions in preparation for reclamation.
- What is SATB? Snapshot-at-the-Beginning, helping marking preserve liveness as of the snapshot point.
- What role does the remembered set play? Tracks references from other regions pointing into a region.
- What is the threshold for a humongous object? Size greater than or equal to half the region size.
- Is `MaxGCPauseMillis` a hard limit? No, it is a soft optimization goal.
- What trade-offs can lowering the pause target cause? More frequent GCs and lower throughput.
- What does evacuation failure usually relate to? Insufficient destination regions to copy live objects.
- What does `G1ReservePercent` do? Reserves heap space to reduce the risk of running out of to-space.
- Why use `-Xlog:gc*`? To observe pauses, regions, marking, humongous allocations, and evacuation.
- What is `jcmd <pid> GC.heap_info` used for? Viewing heap information of a running JVM.

## References

- [JEP 248: Make G1 the Default Garbage Collector](https://openjdk.org/jeps/248)
- [G1 Garbage Collector — Java 24 Tuning Guide](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-first-garbage-collector.html)
- [G1 Garbage Collector Tuning — Java 24 Tuning Guide](https://docs.oracle.com/en/java/javase/24/gctuning/garbage-first-garbage-collector-tuning.html)
- [java command — Unified Logging](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html)

Key takeaway: **G1 divides the heap into regions, collects via collection sets, and prioritizes Old regions with good reclaimability within the pause budget.** `MaxGCPauseMillis` helps G1 adjust predicted work volume, but is not a hard real-time guarantee; read GC logs and measure realistic workloads to tune effectively.
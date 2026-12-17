# G1 with Regions, Collection Sets, and Pause-Time Targets

The Garbage-First Garbage Collector (G1) divides the Java heap into many equally sized areas called **regions**. Rather than treating the young generation and old generation as two fixed contiguous address ranges, G1 assigns roles such as Eden, Survivor, Old, Humongous, or Free to regions and can change those roles across collection cycles.

During a collection, G1 selects a subset of regions called the **collection set (CSet)**. The collector pauses Java threads for a stop, identifies live objects in the selected regions, moves those objects to destination regions, and reclaims the source regions. G1 prioritizes regions rich in garbage to reclaim as much memory as possible at low relocation cost.

G1 also runs concurrent marking cycles to identify live objects in the old generation and select suitable regions for subsequent mixed collections. The pause-time target configured via **-XX:MaxGCPauseMillis** is a soft goal for the algorithm that chooses CSet size and contents; it is not a guarantee that every pause will stay below that threshold.

This lesson belongs to the **Garbage Collectors** chapter of the `RUNTIME_JVM_RUNTIME` module. It focuses on region layout, CSet selection, remembered sets, concurrent marking, evacuation, and reading GC logs to understand G1 pause times.

## 1. G1 Operates by Region

### 1.1 Heap Is Divided into Equally Sized Regions

G1 divides the heap into a set of equal-sized regions. In HotSpot, region size is typically a power of 2 chosen based on heap capacity, commonly ranging from 1 MiB to 32 MiB. You can inspect the actual setting through GC logs or JVM heap info.

As an illustration, a 4 GiB heap with a 2 MiB region size has about 2,048 regions:

~~~text
G1 heap
+------------------------------------------------------+
| R0 | R1 | R2 | R3 | R4 | R5 | ... | R2047            |
+------------------------------------------------------+
  each region has the same size
~~~

A region is G1's core unit of management and collection. When a region is collected, G1 can copy live objects to another region and then free the entire source region. This organization lets the collector pick regions to collect based on expected payoff instead of collecting the entire old generation every time.

### 1.2 Region Roles Can Change

Regions are not rigidly partitioned into one fixed young range and one fixed old range. A region can successively serve as Eden, Survivor, Old, or become Free after being collected.

| Region Type | Role |
|---|---|
| Free | Contains no active objects; available for allocation or as an evacuation destination. |
| Eden | Where most new objects are allocated in the young generation. |
| Survivor | Holds objects that survived young collections and have not yet been promoted. |
| Old | Holds promoted objects or objects allocated/placed into old according to collector rules. |
| Humongous | Reserved for very large objects, occupying at least roughly half a region. |

These types describe roles within the heap; exact display details depend on JDK version and GC log settings.

### 1.3 Region Size Affects How Large Objects Are Managed

Small objects are normally allocated in Eden. Longer-lived objects can move through Survivor and get promoted to Old. Objects from roughly half a region size upward are treated by G1 as humongous objects and allocated via a separate path in one or more contiguous humongous regions.

For example, with a 4 MiB region size, objects around 2 MiB or larger can follow the humongous allocation path. The actual threshold is based on object footprint and JVM rules, not just the payload size declared by the application.

Humongous allocations may require multiple contiguous regions and put pressure on free regions. A heap with enough total free bytes can still struggle to allocate a very large object if it lacks enough contiguous regions.

## 2. Young Generation and Old Generation in G1

### 2.1 Young Generation Is a Set of Regions

The young generation consists of Eden and Survivor regions. G1 adjusts the young region count based on allocation rate, collection capacity, and the pause target.

Typical flow:

1. New objects are allocated in Eden.
2. When a young collection triggers, G1 identifies live objects.
3. Live objects are copied to Survivor or promoted to Old depending on age and policy.
4. Source Eden/Survivor regions are reclaimed after successful evacuation.
5. Freed regions return to the Free list.

A young collection is a stop-the-world pause: Java application threads pause while G1 performs evacuation work.

### 2.2 Surviving Objects and Promotion

Short-lived objects are usually reclaimed in the first young collection after they become unreachable. Objects surviving multiple collections may remain in Survivor or be promoted to Old.

A high promotion rate can cause old occupancy to climb rapidly. If the old generation is not collected soon enough, G1 may run short of destination regions or be forced into a Full GC.

During investigation, inspect:

- Bytes allocated per second.
- Survival rate across young collections.
- Survivor/old region occupancy.
- Promotion rate.
- Post-GC live set.

Do not simply enlarge the young generation to reduce young GC frequency. More young regions can lengthen pauses and change the volume of surviving objects promoted.

### 2.3 Old Generation Is Not a Single Fixed Address Range

G1's old generation is the set of regions classified as Old. G1 can include a subset of these regions in the CSet during mixed collections. Remaining Old regions continue holding live objects and can be considered in later cycles.

This lets G1 reclaim old space incrementally rather than collecting the entire old generation in a single cycle.

## 3. Collection Set (CSet)

### 3.1 What Is the CSet?

The Collection Set is the group of regions G1 chooses to collect in a pause. During the pause, G1 finds live objects in these regions, copies them to destination regions, and then reclaims the source regions.

The cost of a pause depends on multiple factors:

- Number of regions in the CSet.
- Bytes of live objects that must be copied.
- External references pointing into the chosen regions.
- Cost of scanning remembered sets.
- Number of roots/references to process.
- Copying speed and ability to allocate destination regions.

Thus, the number of regions in the CSet is not the sole factor determining pause duration.

### 3.2 Young-Only Collection

In a young-only collection, the CSet contains Eden and Survivor regions belonging to the young generation. G1 reclaims temporary objects and maintains survivor/promotion behavior.

A GC log line might look like:

~~~text
[gc] GC(12) Pause Young (Normal) (G1 Evacuation Pause) 1024M->420M(4096M) 18.5ms
~~~

This is an illustrative example, not a fixed format across every JDK. It indicates a young pause occurred; occupancy and duration should be read according to your runtime's log format.

### 3.3 Mixed Collection

After concurrent marking identifies which old regions can be reclaimed, G1 can run mixed collections. A mixed collection's CSet contains young regions plus selected old regions.

G1 typically favors regions with high garbage relative to processing cost. An old region full of live objects that must be copied is less attractive than one with lots of garbage and few live objects.

~~~text
Mixed collection set
+-----------------------------------------------+
| Eden regions | Survivor regions | Selected Old |
+-----------------------------------------------+
        evacuate live objects to destination
        reclaim source regions after success
~~~

Mixed collection does not necessarily collect all old regions in one pass. G1 can spread work across multiple mixed pauses to balance reclaimed memory and pause duration.

### 3.4 CSet Selection Is a Cost- and Goal-Driven Decision

G1 estimates region processing cost using historical data and current heap state. The collector selects the CSet within the expected time budget while trying to reclaim enough space for the application to keep allocating.

Setting the pause target too low can force G1 to select fewer regions per pause. This can increase collection frequency, prolong the mixed collection sequence, or slow old-space reclamation. The pause goal must be balanced against throughput and reclamation needs.

## 4. Remembered Sets and Card Table

### 4.1 Why Does G1 Need Remembered Sets?

When G1 collects only a subset of regions, the collector must know which objects outside the CSet hold references pointing into objects inside the CSet. Scanning the entire heap to find all incoming references at every pause would be prohibitively expensive.

G1 maintains a remembered set (RSet) per region to record references from other regions pointing into that region. That way, when collecting a region, G1 can locate incoming references to examine without scanning the whole heap.

~~~text
Region A (outside CSet)       Region B (in CSet)
+--------------------+       +------------------+
| object A1 ---------|------>| object B1        |
| object A2          |       | object B2        |
+--------------------+       +------------------+
       remembered set of B records incoming reference
~~~

### 4.2 Card Table and Write Barriers

G1 uses a card table together with write barriers to track heap areas that may contain modified references. When the application writes a reference, a barrier records the card needing processing. Refinement threads can process dirty cards and update remembered sets.

Internal details vary by JDK, but operationally: writing cross-region references creates extra work for the collector. RSet scanning and refinement can impact pause time, CPU overhead, and concurrent work.

### 4.3 RSets Have a Cost

Remembered sets make partial heap collection practical, but they are not free:

- Writing references can invoke write barriers.
- Dirty cards must be processed.
- RSets consume memory.
- Pauses must scan entries relevant to the CSet.
- Large RSets or heavy cross-region references can raise costs.

A workload with a densely cross-referenced object graph spanning many regions can cause GC to spend considerable time processing references. Optimizing object graphs and allocation patterns sometimes improves GC more than merely enlarging the heap.

## 5. Concurrent Marking and Mixed Collection Cycles

### 5.1 Purpose of Concurrent Marking

Young collections can reclaim short-lived objects, but G1 needs to know which old regions hold enough garbage to choose for mixed collections. Concurrent marking marks live objects in the heap while the application continues running most of the time.

The marking cycle gives G1 live-data information in the old generation and guides region reclamation decisions.

### 5.2 High-Level Phases

A G1 marking cycle generally consists of:

1. **Initial Mark:** marks initial roots; typically piggybacked onto a young pause acting as concurrent start.
2. **Root Region Scan:** scans root regions associated with survivors while the application can continue running.
3. **Concurrent Mark:** traverses the object graph and marks live objects concurrently with the application.
4. **Remark:** completes marking with a stop-the-world pause.
5. **Cleanup:** finalizes statistics, reclaims completely empty regions, and prepares for mixed collections.

Phase names and log output can differ between versions. Concurrent marking does not mean all of GC runs concurrently; key phases still involve stop-the-world pauses.

### 5.3 SATB: Snapshot-at-the-Beginning

G1 uses a Snapshot-at-the-Beginning (SATB) marking variant. The idea is to preserve a logical snapshot of the object graph as of when marking began. A write barrier records overwritten references so the marker does not miss objects that should be considered live in that snapshot.

SATB allows marking to run concurrently while the application mutates references. It also generates barrier/buffer work that must be processed during marking and remark phases.

### 5.4 From Marking to Mixed Collection

Once marking completes, G1 can identify reclaimable old regions and estimate benefit/cost. The collector then runs a series of mixed collections, each pause collecting young regions alongside a subset of old regions.

Finishing marking does not mean every old region is immediately collected. G1 must still consider the pause budget, reclaimable space, region states, and the application's allocation demand.

## 6. Evacuation: Relocating Live Objects

### 6.1 Why Copy Objects?

G1 reclaims regions by copying live objects to destination regions. Once all live objects are moved and references updated, the source region can be freed in full.

~~~text
Source region                 Destination region
+--------------------+        +--------------------+
| live object A      | -----> | live object A      |
| garbage            |        | live object B      |
| live object B      | -----> |                    |
+--------------------+        +--------------------+
       source region becomes free after successful evacuation
~~~

### 6.2 Evacuation Needs Free Regions

The collector needs enough destination regions to hold copied live objects. G1 must retain a portion of the heap as reserve/headroom. If free regions run short, evacuation can fail or the collector may need recovery/Full GC.

Log indicators may include:

- Evacuation Failure.
- To-space exhausted.
- Full GC following one or more pauses.
- High post-GC old occupancy.

When you see these signs, inspect live set, promotion rate, humongous allocations, heap headroom, and reserve. Simply adding GC workers will not fix a shortage of destination regions.

### 6.3 G1ReservePercent

HotSpot provides `-XX:G1ReservePercent` to reserve a portion of the heap to reduce the risk of evacuation failure. Default values can vary by version/vendor; verify via `PrintFlagsFinal`.

Increasing reserve can give the collector extra free space for evacuation, but reduces the heap space the application can use for objects. If the live set is already right against `Xmx`, increasing reserve does not create extra RAM and can cause allocation pressure to surface sooner.

## 7. Humongous Objects and Region Pressure

### 7.1 Humongous Allocation Mechanism

G1 classifies objects of at least roughly half a region size as humongous. The object is placed into a contiguous sequence of humongous regions. The tail of the last region may contain unused leftover space.

Example:

~~~text
Humongous object needs 3 regions
+-----------+-----------+-----------+
| object    | object    | object    |
| continued | continued | tail      |
+-----------+-----------+-----------+
~~~

### 7.2 Why Can Large Objects Cause Problems?

- Require enough contiguous regions.
- Can leave unusable space in the final region.
- Put pressure on free regions.
- Can trigger marking/GC cycles earlier.
- Many long-lived large objects can occupy substantial old/humongous regions.

### 7.3 Remediation Approaches

- Measure sizes and lifetimes of large byte arrays/buffers.
- Avoid creating multiple copies of large payloads.
- Use streaming or chunking if the protocol allows.
- Bound the number of large payloads processed concurrently.
- Monitor humongous region counts and GC logs.
- Change region size only after benchmarking; larger regions shift both the humongous threshold and heap management granularity.

## 8. The MaxGCPauseMillis Pause Target

### 8.1 It Is a Soft Target

The setting:

~~~bash
-XX:MaxGCPauseMillis=200
~~~

sets a pause-time goal for G1. The JVM uses this goal to size the young generation, choose the CSet, and balance GC work. It is an ergonomic target, not a hard real-time deadline or SLA guarantee.

A pause can still exceed the target when:

- Much live data needs copying.
- RSet scanning is expensive.
- Allocation bursts are large.
- The heap is nearly full or evacuation reserve is lacking.
- CPU quotas/throttling slow down GC workers.
- Concurrent marking or refinement cannot keep up.
- Humongous allocations or promotions create unusual pressure.

### 8.2 Lower Targets Are Not Always Better

Lowering the target can cause G1 to pick smaller CSets or shrink young allocation space. Possible outcomes:

- Shorter individual pauses.
- More frequent GCs.
- Higher total CPU overhead.
- Lower application throughput.
- More mixed pauses needed to reclaim old space.
- Rising old occupancy if reclamation rate falls behind allocation.

Raising the target can let G1 collect more per pause and reduce frequency, though each pause may last longer. Balance latency against throughput.

### 8.3 Pause Time Has Multiple Components

A G1 pause can include:

- Root scanning.
- Remembered set scanning.
- Object copying/evacuation.
- Reference processing.
- Code root scanning.
- Other/termination/worker synchronization.

Total duration does not depend solely on bytes reclaimed. Read GC phase logs to see which phase dominates time rather than looking only at one overall pause number.

## 9. Common G1 Flags

| Flag | Role |
|---|---|
| `-XX:+UseG1GC` | Selects the G1 collector on supported HotSpot builds. |
| `-XX:MaxGCPauseMillis` | Soft pause-time goal used for ergonomics. |
| `-XX:G1HeapRegionSize` | Sets region size; usually left automatic unless there is a measured reason. |
| `-XX:G1ReservePercent` | Reserve percentage to assist evacuation. |
| `-XX:InitiatingHeapOccupancyPercent` | Occupancy threshold related to starting marking in applicable configurations/versions. |
| `-XX:G1MixedGCCountTarget` | Target number of mixed collections to process candidate old regions. |
| `-XX:G1HeapWastePercent` | Allowed heap waste before G1 stops mixed collections by policy. |

Flag names, defaults, support, and roles can vary across JDK versions. Mechanisms such as adaptive IHOP dynamically adjust when marking starts; therefore, `InitiatingHeapOccupancyPercent` should not be assumed to have identical fixed behavior in every runtime.

Check effective flags:

~~~bash
java -XX:+PrintFlagsFinal -version
jcmd <pid> VM.flags
~~~

Do not change multiple flags at once. Change one variable, re-run a representative workload, and compare pause distribution, throughput, allocation rate, heap occupancy, and CPU overhead.

## 10. Enabling and Reading G1 GC Logs

### 10.1 Unified Logging on JDK 9+

Example:

~~~bash
java -Xlog:gc*,gc+phases=debug,gc+heap=info:file=g1.log:time,uptime,level,tags -jar service.jar
~~~

Tags and log levels can vary by JDK. Use `java -Xlog:help` to see available tags. Debug/trace levels can create large logs and extra overhead; enable sufficient detail only for the investigation window.

### 10.2 What to Look For

- Young, mixed, and Full GC frequency.
- Pause duration and pause percentiles.
- Heap occupancy before/after GC.
- Eden/Survivor/Old/Humongous region counts.
- Concurrent marking start/end and duration.
- RSet scanning, refinement, and evacuation phases.
- Promotion rate and old occupancy.
- Evacuation failure/to-space exhausted.
- Humongous allocation and reclamation.
- CPU time/worker time if logged.

### 10.3 Example Young and Mixed Pauses

~~~text
[gc] GC(21) Pause Young (Normal) (G1 Evacuation Pause) 1800M->900M(4096M) 22.0ms
[gc] GC(34) Pause Young (Mixed) (G1 Evacuation Pause) 2500M->1500M(4096M) 48.0ms
~~~

These lines are condensed examples only. The first is a young-only pause; the second is a mixed pause with old regions added to the CSet. Inspect phase details and region statistics to understand why pause durations differ.

### 10.4 Full GC Is a Signal to Investigate

Full GC is typically stop-the-world and may compact the heap. If it occurs repeatedly, check:

- Post-Full-GC old/live occupancy.
- Preceding evacuation failures or to-space exhaustion.
- Allocation/promotion rates.
- Humongous regions.
- Heap max and container memory budget.
- Whether concurrent marking is starting early enough.

Increasing `Xmx` can help if the live set is legitimate and headroom is lacking; if the live set grows continuously due to retention/leaks, enlarging the heap only delays the recurrence.

## 11. Example Analysis of a G1 Scenario

A service is configured with:

~~~bash
-XX:+UseG1GC
-Xms4g
-Xmx4g
-XX:MaxGCPauseMillis=150
~~~

After a traffic surge, logs show:

- Young pauses appearing more frequently.
- Old occupancy rising across multiple cycles.
- Concurrent marking starts, yet mixed collections reclaim old space slowly.
- Some pauses show high RSet scanning.
- Eventually, an evacuation failure occurs.

Do not jump straight to concluding that the 150 ms pause target is too low. Investigate in order:

1. Check whether post-GC live set is increasing.
2. Measure allocation rate and promotion rate during the traffic spike.
3. Check which old regions have reclaimable bytes and whether mixed collections can select them.
4. Check RSet scan/refinement times to gauge cross-region reference costs.
5. Check humongous allocations and free region counts.
6. Check whether CPU throttling is slowing marking/refinement/evacuation.
7. Verify reserve/headroom against the volume of live objects needing to be copied.
8. Only then experiment with adjusting pause target, heap size, reserve, or allocation patterns.

If the live set is stable while the allocation burst is excessive, reducing object churn or bounding concurrency can be more effective than enlarging the heap. If old occupancy rises after every Full GC, investigate retention/leaks.

## 12. G1 Tuning Workflow

1. **Verify collector and JDK:** record vendor/version, flags, and container limits.
2. **Establish baseline:** enable GC logs with sufficient heap, phase, and ergonomic details.
3. **Measure workload:** collect throughput, p95/p99 latency, allocation rate, live set, and CPU usage.
4. **Classify pauses:** young-only, mixed, remark, cleanup, or Full GC.
5. **Read phase breakdowns:** determine whether root scan, RSet scan, object copy, or worker imbalance dominates time.
6. **Check region pressure:** Eden/Survivor/Old/Humongous and free regions.
7. **Check marking:** verify cycles start early enough and finish before old space runs short.
8. **Check evacuation reserve:** look for evacuation failure/to-space exhausted.
9. **Change one variable:** pause target, heap headroom, reserve, or allocation pattern based on a hypothesis.
10. **Re-run the same workload:** compare pause distribution, throughput, CPU, and post-GC heap.
11. **Check peak and steady state:** not just short warm-up benchmarks.
12. **Save baseline:** keep logs, JDK, flags, container settings, and workload for comparison.

## 13. When Should You Optimize the Application Instead of Flags?

G1 is strongly affected by allocation and object graphs. Before adding flags, check for:

- Excessive intermediate object creation on hot paths.
- Large payloads copied multiple times.
- Caches holding objects too long.
- Unbounded queues/backlogs.
- Continuous collection resizing.
- Object graphs with many cross-region references.
- High concurrency raising concurrent promotion and live set.
- `ThreadLocal` or static references retaining objects unexpectedly.

Reducing allocation rate, shortening lifetimes, bounding queues/caches, and streaming payloads can improve both pauses and throughput.

## 14. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| G1 has one contiguous young area and one contiguous old area like traditional collectors. | G1 uses regions assigned Eden, Survivor, and Old roles that can change over time. |
| A single pause always collects the entire young and old generation. | Young-only pauses collect young regions; mixed pauses add a subset of old regions. |
| The CSet contains only garbage regions. | The CSet consists of selected regions; live objects in them must be evacuated. |
| Regions with the most garbage are always chosen first. | G1 weighs reclaimable bytes, processing cost, and pause budget. |
| Remembered sets are free. | RSets/write barriers/refinement consume CPU and memory, and affect pauses. |
| Concurrent marking never stops application threads. | Some marking phases are concurrent, but initial mark/remark and collection pauses remain STW. |
| `MaxGCPauseMillis` is a hard limit. | It is a soft ergonomic target, not a guaranteed deadline. |
| Lowering the pause target always improves overall latency. | It can raise GC frequency, lower throughput, and slow reclamation. |
| Evacuation failure just needs more GC workers. | Causes may be insufficient free destination regions/headroom or an overly large live set. |
| If total free bytes are sufficient, humongous allocation always succeeds. | Humongous allocations require a sufficiently large contiguous run of regions. |
| Full GC always proves a memory leak. | It can result from lack of headroom, promotion pressure, or the collector falling behind; check post-GC live set. |
| Increasing `Xmx` is always the best way to reduce pauses. | A larger heap can reduce frequency, but increases footprint and does not fix retention/allocation issues. |

## 15. G1 Operations Checklist

- Confirm the JVM uses G1 and record the JDK vendor/version.
- Record actual region size and heap max.
- Monitor young, mixed, and Full GC frequency.
- Track p50/p95/p99 pauses, not just average pause.
- Read pre/post-GC heap occupancy and live set trends.
- Monitor Eden, Survivor, Old, Humongous, and Free regions.
- Track concurrent marking cycles and start times.
- Inspect RSet scan/refinement and evacuation phase times.
- Check promotion rate and old region reclamation.
- Investigate evacuation failure/to-space exhausted.
- Monitor humongous allocations and large object payloads.
- Correlate CPU quotas/throttling with GC worker time.
- Do not treat `MaxGCPauseMillis` as a hard guarantee.
- Change one flag at a time and benchmark on the same workload.
- Investigate retention/allocation before merely enlarging the heap.

## 16. Key Takeaways

- G1 divides the heap into equal-sized regions that can take Eden, Survivor, Old, Humongous, or Free roles.
- The Collection Set is the set of regions chosen for a pause; G1 evacuates live objects and then reclaims source regions.
- Young-only collections collect young regions; mixed collections combine young regions with a subset of old regions.
- Remembered sets track incoming references so G1 can collect regions without scanning the whole heap; card tables, write barriers, and refinement carry costs.
- Concurrent marking identifies reclaimable old regions; G1 uses SATB and still has STW phases such as initial mark, remark, and evacuation pauses.
- Humongous objects occupy at least roughly half a region and require contiguous regions; large payloads can cause pressure even when total free heap bytes remain.
- Evacuation requires destination regions and headroom; shortages can cause evacuation failures or Full GCs.
- `MaxGCPauseMillis` is a soft ergonomic target, not a guaranteed pause ceiling.
- Pause duration depends on region count, live bytes, RSet scanning, roots, worker throughput, and CPU quota.
- G1 tuning requires combining GC logs, phase breakdowns, allocation/live-set metrics, container CPU data, and a representative workload.

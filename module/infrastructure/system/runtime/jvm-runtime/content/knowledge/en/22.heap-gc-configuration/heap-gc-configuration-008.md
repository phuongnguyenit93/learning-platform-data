# Identifying Allocation Pressure, Promotion Pressure, and Insufficient Evacuation Space

When a JVM runs for long periods, memory issues are not just about whether the heap is full. An application can allocate objects faster than GC can reclaim them, retain many objects across each young collection, push long-lived objects into the old generation, or leave the garbage collector without enough free regions to relocate live objects during an evacuation cycle. These phenomena are related yet distinct; each leaves different footprints in GC logs, JFR, and heap metrics.

This lesson focuses on G1 GC because this collector clearly illustrates the three stages to distinguish: allocation into Eden, survival/promotion across Survivor and Old, and evacuation of live objects into destination regions. We will read trends in allocation rate, survivor age, promotion rate, free-region headroom, and signs of `to-space exhausted`/evacuation failure; then determine whether to change the workload, heap budget, or GC configuration.

Concepts of allocation, promotion, and relocation also appear in other collectors, though terminology, mechanisms, and logs are not identical to G1. Do not mechanically apply region interpretations or G1 flags to Parallel GC, ZGC, or Shenandoah.

## 1. Three Types of Pressure to Distinguish

### 1.1 Allocation Pressure

Allocation pressure occurs when the application creates objects at a high rate. With G1, small objects are usually allocated in Eden regions; each thread can use a Thread-Local Allocation Buffer (TLAB) to allocate quickly without synchronizing the entire heap per object. When a TLAB or Eden fills up, the thread must obtain a new allocation region or wait for GC to free space.

Common signs:

- Young GC occurs more frequently because Eden fills rapidly.
- JFR shows allocation samples concentrated in specific methods or call paths.
- Allocation rate (bytes/second) scales with throughput or request count.
- Heap used climbs quickly before young GC and drops substantially after collection.
- Live set after equivalent collections remains stable if most objects are short-lived.

A high allocation rate does not by itself prove a memory leak. A parser creating many temporary objects can generate heavy GC pressure without retaining objects long. Only if objects are unexpectedly retained in caches or queues does the live set grow persistently.

### 1.2 Promotion Pressure

Objects surviving a young collection are copied to Survivor regions or, depending on age and collector decisions, promoted into the Old generation. G1 tracks object age across survivals. The tenuring threshold is adjusted by the runtime within configured limits to keep survivor occupancy within target.

Promotion pressure rises when:

- Many objects survive across multiple young GCs.
- Survivor space is insufficient to hold objects under the current age distribution.
- Tenuring threshold is lowered to keep Survivor within target occupancy.
- Objects are promoted early or directly into Old due to collector decisions/conditions.
- Old regions grow faster than mixed collections can reclaim them.

Promotion is normal behavior for long-lived objects. A problem arises when a persistently high promotion rate makes Old occupancy climb rapidly, marking/mixed GC cycles fail to reclaim enough regions, or Old approaches full.

### 1.3 Evacuation/To-Space Pressure

During a G1 evacuation pause, the collector selects a collection set (CSet) of regions to collect. Live objects in the CSet are copied to destination regions, typically Survivor or Old. Source regions are freed only once evacuation completes.

The collector needs enough free regions as *to-space* for copied live objects. If the heap has very few free regions left, the live object ratio is high, or many objects need promotion simultaneously, G1 may run out of destination space. Logs may record `To-space exhausted` or signs of evacuation failure.

This pressure differs from raw allocation rate: the issue is that the collector needs free space to finish relocating/evacuating live objects. Evacuation failure can lengthen pauses and trigger a Full GC or heavier recovery path, depending on heap state and runtime version.

## 2. G1 Heap and Object Movement Flow

### 2.1 Regions Instead of Fixed Contiguous Spaces

G1 divides the Java heap into uniformly sized regions within a JVM. Regions serve as Eden, Survivor, Old, or Humongous; roles can change across cycles. G1 collects by sets of regions rather than having to collect an entire fixed contiguous generation as in classic generational models.

Main roles:

| Region | Role |
|---|---|
| Eden | Where most new objects are allocated. |
| Survivor | Where objects surviving young collections are kept to continue aging. |
| Old | Where objects are promoted or allocated per rules for Old. |
| Humongous | Reserved for objects at least roughly half a region in size; occupies one or more contiguous regions. |
| Free | Unused region available as an allocation/evacuation destination. |

Region size is chosen by the JVM based on heap size and can be adjusted with `-XX:G1HeapRegionSize` when backed by specific measurement. Do not change region size merely because many regions appear in logs.

### 2.2 A Young Evacuation Pause

Conceptually, a young collection proceeds as follows:

1. The application has partially or fully filled Eden.
2. G1 pauses mutator threads at a safepoint to perform an evacuation pause.
3. The collector determines the collection set of Eden and related regions.
4. G1 identifies live objects and copies them to destination Survivor or Old regions.
5. Dead objects do not need copying; source regions can be reclaimed once evacuation completes.
6. The application resumes and allocates into fresh Eden regions.

```mermaid
flowchart LR
    subgraph Before[Before young GC]
      E[Eden: new, live, and dead objects]
      S[Survivor: live objects from prior cycles]
      O[Old: long-lived objects]
      F[Free regions]
    end
    subgraph During[Evacuation pause]
      C[Collection set]
      D{Enough to-space?}
    end
    subgraph After[After young GC]
      S2[New Survivor]
      O2[Old grows due to promotion]
      F2[Source regions freed]
    end
    E --> C
    S --> C
    C --> D
    F --> D
    D -->|Yes| S2
    D -->|Yes| O2
    D -->|Complete| F2
```

The diagram depicts only the primary path. Details of CSet, remembered sets, concurrent refinement, and other phases are more complex; not every young collection has the same region composition.

### 2.3 Survivor Aging and Tenuring Threshold

G1 tracks the age of objects surviving across young collections. The GC age table can show data volume at each age. The runtime picks a new tenuring threshold to steer survivor occupancy toward its target; the effective threshold can be lower than the configured maximum.

`-XX:MaxTenuringThreshold` is the upper bound on age before promotion in the generational model; it does not force every object to stay in Survivor until that exact age. If Survivor space is insufficient or the age distribution shifts, G1 can promote earlier.

Therefore, merely raising `MaxTenuringThreshold` does not guarantee reduced promotion. If objects are genuinely long-lived, they will still enter Old; if Survivor lacks capacity, raising the threshold may fail to achieve the desired effect and increase Survivor pressure.

## 3. Identifying Allocation Pressure

### 3.1 Measuring Allocation Rate

Allocation rate is the number of bytes allocated per unit of time. It can be estimated from JFR allocation events/samples, profilers, or differences in allocation counters over a measurement interval. Measure under a representative workload and record the corresponding requests/second or throughput.

A useful interpretation:

```text
allocation rate = bytes allocated / elapsed time
```

Illustrative example: a service allocates 1.2 GiB in 60 seconds, giving an average allocation rate of about 20 MiB/s. If throughput doubles and allocation rate roughly doubles as well, that may be a consequence of higher request volume rather than a new leak.

### 3.2 TLAB and Out-of-TLAB Allocations

TLABs let each thread allocate small objects quickly within its own buffer. When a TLAB fills up, the thread must refill it or allocate outside the TLAB. Large objects may not fit in a TLAB and take a different allocation path.

JFR can provide allocation samples and, depending on recording/event settings, detailed events for inside/outside-TLAB allocations. Event names and recording granularity vary by JDK; inspect `jfr metadata` before relying on a specific event.

If a method creates many small objects, optimizations can include reducing temporary objects, reusing bounded buffers, or changing representations. However, object pooling is not automatically better: pools can keep objects alive longer, increase retention, and introduce contention.

### 3.3 Signs of Allocation Churn

Allocation churn typically exhibits the pattern:

- Young GC occurs regularly and relatively frequently.
- Eden is largely reclaimed after young collection.
- Old occupancy and post-GC live set stay stable.
- JFR highlights clear allocation hot spots.
- Pause times may remain acceptable despite high GC count.

If throughput/latency are good and the live set is stable, you do not necessarily have to minimize GC count at all costs. The goal is lowering total GC cost or meeting latency/throughput SLOs, not driving GC count to zero.

### 3.4 Where Does Allocation Pressure Cause Slowdowns?

When Eden fills rapidly, young GC can trigger frequently. During large allocation bursts, threads may have to wait for GC or wait for new allocation regions. GC threads also consume CPU, competing with application threads. A workload with a high allocation rate can raise p99 latency even when individual pauses are short.

Measure simultaneously:

- Allocation bytes/second and bytes/request.
- Young GC count and pause distribution.
- Application throughput and p50/p95/p99 latency.
- CPU utilization of application and GC threads.
- Live heap after collection.

## 4. Identifying Promotion Pressure

### 4.1 Reading the Age Table

Enable object age logging:

```bash
-Xlog:gc+age=trace
```

G1 can log desired survivor size, tenuring threshold, and surviving bytes by age. The age table helps answer:

- How many objects survive a young GC?
- Is data volume across ages rising or falling?
- Was the tenuring threshold lowered below the maximum limit?
- Is survivor occupancy near target or frequently running out of space?

Do not inspect a single age table in isolation to conclude a leak. Compare across multiple cycles under the same workload.

### 4.2 Tracking Old Regions and Promotion Rate

In GC heap logs, compare Old region counts before and after each young collection. Old growing after collection can reflect promotion. Distinguish growth from promotion versus humongous allocations or other allocations directly into Old.

Promotion rate can be estimated from bytes/regions added to Old over time, though region count logs only report region counts and may not suffice for exact byte accounting. Use GC phase details, JFR, and heap/region metrics to confirm.

### 4.3 High Promotion Can Push Marking Too Late

G1 needs concurrent marking cycles to know which Old regions contain lots of garbage and can be reclaimed in mixed collections. If Old occupancy rises rapidly, the marking cycle may start too late relative to promotion speed; when mixed collections start, the garbage needing reclamation may be large or free-region headroom already low.

Check:

- Whether Old occupancy climbs across cycles or merely fluctuates.
- At what occupancy level concurrent marking starts.
- Whether mixed GC reclaims enough Old regions.
- Whether free regions recover after mixed collections.
- Whether allocation/promotion rate exceeds the collector's reclamation capacity.

### 4.4 Survivor Pressure and Early Promotion

If surviving object volume is large, Survivor may not hold all data across ages. G1 can lower the tenuring threshold and promote some objects earlier. This relieves Survivor pressure but makes Old grow quickly.

Do not assume this is a collector bug. The application may genuinely have a large working set or caches holding data too long. Use heap dumps and object lifetimes/profiles to distinguish needed objects from accidentally retained ones.

## 5. Identifying Insufficient Evacuation Space

### 5.1 What Is To-Space?

To-space consists of free regions the collector uses as destinations to copy surviving objects out of regions being collected. G1 must have enough headroom for live data in the CSet, promotions, and necessary allocation fluctuations.

If most of the heap holds live objects, the collector cannot reclaim enough regions from the CSet to make room for evacuation itself. This is where free-region reserves and timely marking/mixed collections matter.

### 5.2 `To-space exhausted` and Evacuation Failure

In G1 logs, `To-space exhausted` signals the collector lacked enough destination regions for part of the evacuation. Some objects could not be copied along the normal path during that pause; the collector must run recovery handling, and the workload may continue with a severely constrained heap.

Consequences can include:

- Prolonged young/mixed pauses.
- Evacuation failure or promotion failure recorded.
- Source regions unable to be reclaimed as planned.
- Full GC or heavy GC cycles appearing afterward.
- Application threads experiencing allocation stalls and latency spikes.

A `To-space exhausted` line is a strong signal, yet you still need to inspect preceding/following lines, heap occupancy, region counts, and collector phases to pinpoint the specific cause.

### 5.3 Why Is Free Space Low?

Common causes:

1. Live set too large relative to `-Xmx`.
2. High promotion rate making Old grow rapidly.
3. High allocation rate while GC cannot reclaim fast enough.
4. Concurrent marking starting late, so mixed collections do not reclaim in time.
5. Heap has many humongous regions or humongous allocations causing region pressure.
6. Workload has large bursts or many threads allocating concurrently.
7. Heap sizing unsuited to memory limits/container budget.

### 5.4 G1 Reserve

`-XX:G1ReservePercent` configures the percentage of heap kept as a reserve to reduce the risk of evacuation failure. Reserve is headroom for the collector, not a guarantee that evacuation always succeeds. If the live set already fills too much of the heap or object survival is abnormally high, merely raising the reserve percentage shrinks usable heap without solving the root cause.

Do not set reserve too low to gain application capacity if logs already show to-space exhaustion. Nor should you raise reserve arbitrarily when the heap budget is already tight against the container limit.

## 6. Humongous Objects: A Separate Source of Pressure

In G1, objects roughly half a region or larger are treated as humongous and occupy one or more contiguous regions. These regions are managed differently from ordinary small objects and can create significant pressure if the application continually creates large objects or many long-lived ones.

Signs:

- Humongous regions rise in GC heap logs.
- Many large arrays, large buffers, or large serialization payloads.
- Heap still has total free space, yet struggles to find a contiguous sequence of regions large enough for a humongous allocation.
- Humongous allocations trigger GC or increase fragmentation pressure.

Inspect histograms/heap dumps to find classes and sizes of large objects; JFR allocation profiles to locate call sites. You can reduce batch sizes, stream data, split payloads, reduce copies, or use bounded buffer lifecycles.

Humongous allocation is not synonymous with evacuation failure. It is a distinct form of pressure; verify whether logs report humongous allocation, to-space exhaustion, or both.

## 7. Reading GC Logs as an Event Sequence

### 7.1 Enabling Unified Logging

Example running G1 with detailed logging:

```bash
java \
  -Xms2g -Xmx2g \
  -XX:+UseG1GC \
  -Xlog:gc*,gc+heap=debug,gc+age=trace,gc+ergo=trace,safepoint:file=logs/g1-pressure.log:time,uptime,level,tags \
  -jar app.jar
```

Tags and log levels can vary by JDK/vendor. Start with `-Xlog:gc*`; increase detail only when investigating age, heap regions, or ergonomics. Overly verbose logs can generate substantial I/O and disk usage.

### 7.2 Fields to Monitor

| Trace | Diagnostic Question |
|---|---|
| Pause Young count/frequency | How rapidly is Eden filling up? |
| Heap before → after GC | How much data was reclaimed? |
| Eden regions | Is allocation pressure rising? |
| Survivor regions/age table | How many objects survive and how are they aging? |
| Old regions | Are promotion/Old occupancy growing steadily? |
| Humongous regions | Are large objects consuming many regions? |
| Free regions/headroom | Is there enough to-space for evacuation? |
| To-space exhausted/evacuation failure | Is the collector short on destination regions? |
| Concurrent start/marking/mixed GC | Is G1 starting and finishing Old reclamation in time? |
| Full GC | Are recovery paths appearing after pressure? |

### 7.3 Illustrative Log Examples

The lines below are abbreviated examples; actual numbers, tags, and wording vary by JDK:

```text
[gc,start] GC(42) Pause Young (Normal) (G1 Evacuation Pause)
[gc,heap]  GC(42) Eden regions: 96->0(96)
[gc,heap]  GC(42) Survivor regions: 8->14
[gc,heap]  GC(42) Old regions: 120->137
[gc]       GC(42) Pause Young ... 3072M->2110M(4096M) 31.2ms
```

Interpretation: Eden was reclaimed, surviving objects moved to Survivor, and Old grew. A single Old increase does not prove a promotion problem; inspect multiple cycles and age data.

Evacuation pressure example:

```text
[gc] GC(57) To-space exhausted
[gc] GC(57) Pause Young (Concurrent Start) (G1 Evacuation Pause) ...
[gc] GC(58) Pause Full (G1 Compaction Pause) ...
```

Interpretation: G1 lacked enough to-space during evacuation; afterward, a Full GC appeared. Read the complete log to determine whether Full GC was direct recovery or had other events in between.

### 7.4 Reading Trends Instead of Single Lines

A sound diagnostic sequence needs at least:

1. Multiple young GCs over a time span.
2. Pre- and post-GC heap/region occupancy for each GC.
3. Survivor age/tenuring threshold.
4. Old region growth and mixed collection behavior.
5. Free-region headroom prior to problematic pauses.
6. Timing of `to-space exhausted`/evacuation failure and subsequent GCs.

Looking only at pause duration or post-GC heap used from one collection is insufficient to distinguish the three pressure types.

## 8. Using JFR and jcmd to Locate Sources

### 8.1 JFR Allocation and GC Events

Start a recording during a representative workload window:

```bash
jcmd <pid> JFR.start name=gc-pressure settings=profile duration=120s filename=gc-pressure.jfr
jfr summary gc-pressure.jfr
```

Inspect event metadata before selecting event names:

```bash
jfr metadata gc-pressure.jfr
```

Some events often useful if supported by the recording/JDK:

```bash
jfr print --events jdk.ObjectAllocationSample,jdk.GarbageCollection,jdk.GCHeapSummary gc-pressure.jfr
```

Allocation samples help identify methods creating many objects; GC events/heap summaries mark collection checkpoints and occupancy. Sampling is not an exact count of every allocation, and profile settings may omit some detailed events.

### 8.2 jcmd Snapshots

```bash
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
jcmd <pid> VM.native_memory summary
```

`VM.native_memory` provides useful information only when Native Memory Tracking was enabled at startup; it does not replace heap analysis. Use a heap dump when you need the object graph/retained paths:

```bash
jcmd <pid> GC.heap_dump dumps/pressure.hprof
```

Heap dumps can cause pauses and require significant disk space. Do not take repeated frequent dumps in production without weighing impact.

### 8.3 Combining Three Evidence Sources

| Source | Question Answered |
|---|---|
| GC log | When did GC run, how long were pauses, how did heap/regions change, were there evacuation failures? |
| JFR | Which methods allocate, when did allocation/GC events occur, how were CPU/latency affected? |
| Heap dump | Which objects are alive, which classes dominate retained heap, and which GC roots hold objects? |

Do not use JFR allocation samples to conclude objects remain alive; do not use a single heap dump to compute allocation rate; do not use GC count alone to conclude a leak.

## 9. Distinguishing Three Types of Pressure Through Data

| Metric | Allocation Pressure | Promotion Pressure | Evacuation/To-Space Pressure |
|---|---|---|---|
| Young GC frequency | Typically increases. | May or may not increase. | May increase during heap stress. |
| Eden occupancy | Fills quickly between young GCs. | Not necessarily abnormal. | May be high due to low headroom. |
| Survivor/age | Many die young if churn; survival ratio may be low. | High age distribution or lowered threshold. | Live ratio inside CSet may be high. |
| Old regions | May be stable. | Grow rapidly after young GCs. | Free regions low; Old may be nearly full. |
| Post-GC live set | Often stable if objects are temporary. | Can rise if long-lived objects promote. | High relative to heap capacity; hard to reclaim/evacuate. |
| Characteristic logs | Dense young GCs, Eden fills rapidly. | Old growth, age/tenuring, marking/mixed timing. | `To-space exhausted`, evacuation failure, Full GC. |
| Investigation path | Allocation hot spots, bytes/request, temporary objects. | Object lifetimes, survivor age, cache/queue retention. | Live set, free-region reserve, promotion burst, heap sizing. |

An application can experience all three simultaneously: high allocation rate makes young GCs frequent; many surviving objects raise promotion; low Old/free-region headroom leads to evacuation failure. Investigate along the timeline to trace the causal chain rather than forcing every symptom under a single label.

## 10. Real-World Incident Investigation Workflow

### Step 1: Identify Workload and Limits

Record JDK/vendor/build, collector, `-Xms`, `-Xmx`, container memory limit, CPU quota, throughput, request mix, and when the issue started. Verify whether the heap is sized against the real memory limit.

### Step 2: Identify Allocation Pressure

Capture JFR during the problematic period. Rank allocation hot spots, compute bytes/request and allocation rate. Determine whether allocation bursts tie to traffic, serialization, logging, cache misses, or batch sizes.

### Step 3: Identify Survival/Promotion

Read the age table, Survivor regions, and Old regions across multiple young GCs. Check whether the threshold shifted, which objects live longer, and whether Old occupancy rises quickly. Use a heap dump to separate legitimate working sets from over-retained objects.

### Step 4: Identify Evacuation Headroom

Track free regions, humongous regions, Old occupancy, marking cycles, and mixed GCs. If `To-space exhausted` occurs, examine the heap state right before that pause and quantify live data needing copy/promotion.

### Step 5: Locate Application Causes

Inspect unbounded caches, queue backlogs, request contexts, `ThreadLocal`, large object graphs, batch sizes, humongous payloads, and session lifecycles. GC cannot reclaim reachable objects.

### Step 6: Change One Variable and Re-Measure

Prioritize workload/retention fixes before tuning collector flags. If heap capacity is genuinely short and the container has headroom, test increasing `-Xmx` within safe bounds. If marking starts too late, test adjusting IHOP based on data. If to-space reserve is tight, consider G1 reserve after checking live set and heap budget.

### Step 7: Verify Under the Same Workload

Compare allocation rate, GC count/pauses, age table, Old/free regions, Full GCs, throughput, and p99 latency. Record both improvements and new costs, such as higher heap/RSS or higher GC CPU.

## 11. Related G1 Settings and Limits of Tuning

### 11.1 Heap Size: `-Xms` and `-Xmx`

`-Xmx` limits maximum Java heap; `-Xms` sets initial heap. Growing the heap can add headroom for live set, promotion, and to-space. However, it does not fix leaks, lower allocation rate, or automatically eliminate long-lived objects.

In containers, account for metaspace, code cache, thread stacks, direct buffers, JNI/native memory, and other memory. Do not set `-Xmx` equal to the entire container memory limit.

### 11.2 `-XX:G1ReservePercent`

Adjusts the percentage of heap kept as reserve for G1. Increasing reserve can reduce the risk of running out of to-space, yet reduces heap usable by the application. Try this only when logs and region metrics show evacuation headroom is the bottleneck; re-evaluate `-Xmx`, live set, and container budget at the same time.

### 11.3 `-XX:InitiatingHeapOccupancyPercent`

IHOP affects the threshold triggering concurrent marking per JDK mechanisms/ergonomics. If Old grows too fast and marking starts late, cycle start timing may need evaluation. Modern releases of G1 feature adaptive IHOP; a configured value is not always the sole threshold the runtime uses.

Do not lower IHOP just because Old looks high in one snapshot. Measure promotion rate, marking duration, mixed collection effectiveness, and reclamation before changing it.

### 11.4 `-XX:MaxTenuringThreshold`

Sets an upper limit on age before promotion. G1 can still choose a lower threshold based on survivor target. Raising this flag does not guarantee objects stay in Survivor longer; lowering it can trigger earlier promotion and raise Old pressure.

### 11.5 `-XX:MaxGCPauseMillis`

This is a soft goal for G1 ergonomics, not an SLA or hard pause limit. G1 may adjust young generation size and GC work to steer toward the goal, without guaranteeing every pause stays below that number. Overly ambitious targets can increase GC frequency or hurt throughput.

### 11.6 Tuning Rules

- Read GC logs/JFR before changing flags.
- Determine whether the symptom is allocation, promotion, to-space, or humongous pressure.
- Change only one group of variables at a time and preserve a baseline.
- Run a representative workload long enough to observe multiple GC/mixed cycles.
- Inspect container memory, CPU throttling, and RSS after enlarging the heap.
- Avoid using `System.gc()` as routine operations to keep heap low.
- Do not copy flags across JDKs/collectors without verifying semantics.

## 12. Other Collectors: Terminology Is Not Identical

| Collector | General Understanding |
|---|---|
| G1 | Region-based; evacuation pauses need to-space; logs may say `To-space exhausted`/evacuation failure. |
| Parallel GC | Young/Old generational; promotion failure can happen when Old lacks room for promoted survivors. |
| CMS (deprecated/removed in modern JDKs) | Uses terms `promotion failed` and `concurrent mode failure`; only seen on older runtimes. |
| ZGC | Concurrent relocation with dedicated barriers/forwarding; do not interpret via G1 Survivor/Old region counts. |
| Shenandoah | Concurrent evacuation/compaction with its own mechanisms; inspect version-specific logs and metrics. |

With Parallel GC, promotion failure typically reflects Old lacking space for promoted objects. With G1, `to-space exhausted` refers to destination space for evacuation. Both phenomena can lead to Full GC, yet the terms are not synonymous.

## 13. Scenario Interpretation Examples

### Scenario A: Frequent Young GCs with Stable Live Set

A service handles many small requests, creating many temporary objects. Eden fills every few seconds, young pauses are short, Old regions stay nearly constant, and post-GC heap is stable. JFR shows allocations centered in JSON parsing and response mapping.

Reasonable conclusion: high allocation churn. Inspect bytes/request and CPU spent in GC; optimize object creation if the cost is material. Do not call this a leak simply because GC happens often.

### Scenario B: Old Grows After Every Young GC

A batch job keeps result objects in a collection for later use. The age table shows many objects surviving multiple rounds; tenuring threshold drops; Old regions grow. Mixed GC reclaims little because data remains reachable.

Reasonable conclusion: promotion pressure reflecting workload lifetime/retention. Inspect batch retention and cache policies; if the data is genuinely needed, capacity must fit the live set.

### Scenario C: To-Space Exhausted After a Burst

A traffic surge increases both allocations and survivals. Old occupancy is high, free regions are low, an evacuation pause reports `To-space exhausted`, followed by a Full GC and a sharp p99 latency spike.

Reasonable conclusion: insufficient evacuation headroom amidst high live set/promotion. Investigate allocation burst, promotion, marking timing, and heap capacity; do not simply raise the pause target.

### Scenario D: Humongous Regions Increase

An application serializes large payloads into multi-MiB `byte[]` arrays. Humongous region count rises, and occasionally large allocations trigger GC even though total free heap appears available. A heap histogram points to many large arrays from one serializer.

Reasonable conclusion: humongous allocation pressure. Look at streaming/chunking, reducing copies, and bounding batches. Do not label it to-space failure if logs show no evacuation failure.

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Frequent young GCs mean a memory leak. | It may just be allocation churn; check post-GC live set and retained paths. |
| Every surviving object promotes immediately. | Objects can move to Survivor and keep aging; promotion depends on age/space/collector policy. |
| `MaxTenuringThreshold` forces objects to stay in Survivor until that age. | It is an upper bound; the runtime can pick a lower threshold. |
| Growing Old regions always mean a leak. | It may be legitimate promotion; examine the object graph and lifecycles. |
| `To-space exhausted` just means the heap hit `-Xmx` exactly. | It indicates insufficient destination regions for evacuation; causes can be live set, promotion, reserve, or timing. |
| Raising `G1ReservePercent` always fixes the error. | Reserve reduces space usable by the app and does not fix an oversized live set or leak. |
| Humongous allocation and evacuation failure are the same. | They are two different pressure forms, though both can strain the heap. |
| Enlarging the heap is always safe. | Headroom is needed in the container/host for native memory and other processes. |
| G1 pause target is a hard maximum. | `MaxGCPauseMillis` is a soft goal for ergonomics. |
| JFR allocation samples show which objects remain alive. | They show sampled allocations; heap dumps show retained objects/roots. |
| Switching collectors fixes a reference leak. | Collectors reclaim unreachable objects; they do not break valid strong references. |

## 15. Diagnostic Checklist

### Allocation

- [ ] Does Young GC frequency scale with traffic?
- [ ] What are allocation bytes/second and bytes/request?
- [ ] Which methods does JFR show creating many objects?
- [ ] Is the post-GC live set stable?

### Promotion

- [ ] How do Survivor regions and age distributions change?
- [ ] Did the tenuring threshold drop?
- [ ] After which collections do Old regions grow?
- [ ] Do mixed collections reclaim enough Old regions?
- [ ] Do promoted objects legitimately need to stay alive per business logic?

### Evacuation Headroom

- [ ] How many free regions remain before pauses?
- [ ] Are there `To-space exhausted` or evacuation failures?
- [ ] How do Old occupancy and live set compare to `-Xmx`?
- [ ] Are humongous regions/allocations growing?
- [ ] Does Full GC appear after a failure or from another cause?

### Verifying Changes

- [ ] Same JDK, collector, flags, and workload when comparing.
- [ ] Measured throughput, p95/p99 latency, GC pauses, and GC CPU.
- [ ] Tracked live heap, Old/free regions, and class histogram.
- [ ] Checked RSS/container memory after changing heap/reserve.
- [ ] Saved GC logs, JFR, and before/after configurations.

## 16. Key Takeaways

- Allocation pressure is object creation speed; frequent young GCs may merely reflect allocation churn.
- Promotion pressure occurs when many objects survive and move into Old; age tables, tenuring thresholds, and Old regions help identify it.
- G1 evacuation needs to-space to copy live objects from the collection set to destination regions.
- `To-space exhausted`/evacuation failure indicates insufficient relocation headroom, potentially triggering long pauses or Full GCs.
- G1 reserve preserves headroom, but does not replace capacity planning and does not fix memory leaks.
- G1 can lower the tenuring threshold below `MaxTenuringThreshold` to keep Survivor within target.
- Humongous objects occupy contiguous regions and create a distinct form of allocation pressure.
- GC logs show regions/phases/pauses; JFR finds allocation sources; heap dumps identify retained objects and GC roots.
- Increasing heap, changing IHOP, reserve, or tenuring flags should only be done after diagnosing the exact symptom and checking the container budget.
- Parallel GC promotion failure, G1 to-space exhaustion, and ZGC/Shenandoah relocation behavior are not interchangeable terms.

When investigating GC pressure, connect the timeline allocation → survival → promotion → free-region headroom → evacuation result. If only Eden fills quickly while the live set stays stable, focus on allocation churn. If Old climbs across multiple cycles, look for long-lived objects and marking/mixed collection timing. If G1 reports insufficient to-space, examine live set, promotion bursts, reserve, humongous regions, and heap capacity before tuning flags. Reading along this chain helps pick the right intervention point and prove changes on the same workload.

# Allocating Enough Space for Live Data and Allocation Bursts

Choosing a heap size is not just about setting an Xmx limit large enough for the application to start. The JVM needs enough room for live objects, newly created objects waiting for the next collection, short-term allocation bursts, and the reserve the collector requires to complete its work. If the heap sits too close to the live data volume, a surge in traffic or promotion can push the JVM into continuous GC, allocation stalls, evacuation failures, or Full GCs.

Conversely, setting the heap too large can inflate the memory footprint and leave a container without enough room for Metaspace, thread stacks, code cache, direct buffers, and native libraries. A larger heap also does not fix memory leaks or an uncontrolled allocation rate.

To allocate heap appropriately, estimate four factors:

1. **Live set:** the amount of objects the application needs to keep after GC has reclaimed unreachable ones.
2. **Allocation rate and bursts:** the rate of object creation under normal conditions and during load spikes.
3. **Reclamation delay:** the time from object creation until the collector can reclaim that memory region.
4. **GC reserve/headroom:** room for the collector to move objects, handle promotions, and continue allocating while GC is active.

This lesson is part of the **Heap and GC Configuration** chapter in module RUNTIME_JVM_RUNTIME. The content focuses on estimating required capacity, reading signs of insufficient headroom, and adjusting the heap for real workloads.

## 1. Heap Occupancy Is Not Just the Live Set

### 1.1 What Is the Live Set?

**Live set** is the amount of memory retained by objects that are still reachable. In operational practice, we typically estimate the live set from heap occupancy after an appropriate GC, once most garbage objects have been reclaimed.

Example:

- Before GC, the heap is using 5 GiB.
- After GC, 2.8 GiB remains on the heap.
- The difference of roughly 2.2 GiB is the memory reclaimed during that cycle.
- 2.8 GiB is an approximate observation of live objects at the time of measurement.

The post-GC number does not always equal the exact live set of the entire application. It depends on the GC type, GC phase, sampling moment, objects held by stacks/registers, concurrent marking, unreclaimed regions, and how logs report occupancy.

The live set can vary with:

- Cache growth or shrinkage.
- Active sessions/requests.
- Queues and backlogs.
- Batches currently being processed.
- Objects held by `ThreadLocal` or static references.
- Buffers, object pools, and shared data structures.
- Snapshot timing within a business cycle.

Therefore, do not use a single post-GC measurement to represent every moment. Observe multiple cycles and multiple load levels.

### 1.2 Pre-GC Heap Occupancy Includes Both Live Data and Garbage

~~~text
Heap in use
    |
    +-- Reachable objects (live set)
    |
    +-- Unreachable objects not yet reclaimed
~~~

GC reclaims the unreachable portion when the collector executes the appropriate phases. If the application creates objects faster than the reclamation rate, occupancy can grow even when the live set is unchanged.

This explains why two applications with the same 3 GiB live set may still need different heaps:

- Application A allocates 50 MiB of objects per second.
- Application B allocates 800 MiB of objects per second.

If Application B's objects live long enough for multiple generations of temporary objects to remain unreclaimed simultaneously, B needs more headroom than A even though the final live data volume is the same.

### 1.3 Live Set Differs from Allocation Rate

| Quantity | Question Answered | Common Units |
|---|---|---|
| Live set | How much data must continue to be retained? | MiB/GiB |
| Allocation rate | How fast is the application creating new data? | MiB/s or bytes/s |
| Allocation burst | Over a short span, how much extra data can the application create? | MiB/GiB within a time window |
| Reclamation delay | How long must objects wait before being reclaimed? | ms/s |
| Headroom | How much room remains to absorb allocations and GC? | MiB/GiB or heap ratio |

Looking only at the live set ignores allocation pressure. Looking only at the allocation rate ignores long-lived data that must be retained. The heap must accommodate both.

## 2. Allocation Rate and Allocation Bursts

### 2.1 Normal Allocation Rate

Allocation rate is the amount of heap memory allocated per unit of time. It can be estimated from GC logs, JFR, profilers, or runtime metrics.

For example, if a service allocates an average of 300 MiB per second, in 10 seconds it creates about 3 GiB of new data. Most may be reclaimed quickly, but during the interval before GC processes them, these objects still consume heap space.

Allocation rate varies with:

- Request rate and concurrency.
- Payload sizes.
- Intermediate objects during parsing/serialization.
- Boxing, string construction, and collection resizing.
- Cache misses and created object graphs.
- Batch sizes and concurrent task counts.

### 2.2 Burst Allocation

**Burst allocation** is a sharp short-term increase in allocation. Common scenarios:

- Sudden traffic spike after launching a campaign.
- Many requests simultaneously deserializing large payloads.
- A batch job starting a new partition.
- Cache warm-up loading large datasets.
- A fan-out wave creating many tasks and response objects.
- Many files or messages processed concurrently.
- A retry storm causing requests to be processed repeatedly.

Average allocation rate can hide bursts. For example, a service averages 200 MiB/s, yet during a 2-second peak it can reach 1.2 GiB/s. A heap sized for the average may lack enough room for the peak.

### 2.3 Measuring Peaks Across Time Windows

Instead of recording only a single session-wide average, inspect allocation rate across multiple windows:

| Window | Purpose |
|---|---|
| 1–5 seconds | Detect short bursts from concurrent requests/payloads. |
| 30–60 seconds | Evaluate sustained peaks and GC's ability to keep up. |
| 5–15 minutes | Observe trends across traffic, batches, or business cycles. |
| Full session | Estimate average and total allocation. |

These intervals are only examples. Choose windows suited to collector response time, traffic cadence, and application SLAs.

## 3. Reclamation Delay and Required Headroom

### 3.1 Why Time Until Reclamation Matters

Objects are not freed the instant code no longer needs them. GC must determine which objects are unreachable and run the corresponding reclamation phase. Depending on the collector, this may require a young GC cycle, a concurrent marking cycle, a remark phase, or a mixed/full collection.

During that wait, the application can continue allocating. With concurrent collectors, mutator threads can keep creating objects while GC is marking or preparing to reclaim. With STW collectors, the application stops during the pause but resumes allocating once the pause finishes.

Therefore, the heap needs enough free space to absorb accumulated allocations before memory regions can be reused.

### 3.2 Estimating Headroom from Allocation Rate

An initial estimate:

\[
H_{\text{allocation}} \approx A_{\text{peak}} \times T_{\text{reclaim}}
\]

Where:

- \(A_{\text{peak}}\) is the allocation rate during a representative high-load period.
- \(T_{\text{reclaim}}\) is a conservative time interval from when allocation rises until the collector reclaims enough space to continue.
- \(H_{\text{allocation}}\) is the reserve capacity for allocations during that interval.

This is an approximate sizing model, not an exact formula for a specific collector. Reclamation time can vary with heap occupancy, live set, CPU quota, GC workers, collector phase, and allocation speed.

If objects are reclaimed sooner or the collector handles concurrent work effectively, actual headroom needed may be lower. If more objects survive or promotion increases, demand may be higher.

### 3.3 Adding Extra Burst Above Baseline

If the allocation rate was already measured during a burst, do not add the entire burst a second time. One way to separate the components:

\[
H_{\text{allocation}} \approx
A_{\text{base}} \times T_{\text{reclaim}} + B_{\text{extra}}
\]

Where \(B_{\text{extra}}\) is the additional allocation above the baseline level within the same time window.

Example:

- Baseline allocation: 250 MiB/s.
- Time until GC reclaims enough space: 2 seconds.
- Extra burst above baseline: 600 MiB.

Then:

\[
H_{\text{allocation}} \approx 250 \times 2 + 600
= 1100\ \text{MiB}
\]

Around 1.1 GiB is the estimated headroom for allocation in this scenario. Validate this with logs and real workloads.

### 3.4 Headroom Is Not Only for Temporary Objects

Beyond allocations while waiting for reclamation, the collector may need room to:

- Copy live objects from source regions to destination regions.
- Promote objects from the young generation to the old generation.
- Evacuate regions in G1.
- Continue allocating while concurrent GC is running.
- Absorb live set fluctuations and measurement error.

Thus, a general budgeting model is:

\[
H_{\text{total}} \approx
H_{\text{allocation}} +
H_{\text{promotion}} +
H_{\text{evacuation}} +
H_{\text{safety}}
\]

Components can overlap depending on the collector and how metrics are measured. Do not add them mechanically if one term already accounts for another. The goal is to force the person sizing the heap to examine each source of pressure and verify with data.

## 4. Estimating Heap from Live Set and Headroom

### 4.1 Starting Formula

A practical sizing model:

\[
Xmx_{\text{target}} \geq
L_{\text{peak}} + H_{\text{total}}
\]

Where:

- \(L_{\text{peak}}\): highest representative live set in the target workload.
- \(H_{\text{total}}\): headroom for allocation, promotion, evacuation, and margin of error.
- \(Xmx_{\text{target}}\): target heap limit to evaluate.

This is a starting point to form a hypothesis. Heap ergonomics, collector reserves, fragmentation, large object allocations, and container memory limits can make actual requirements differ.

### 4.2 Preliminary Calculation Example

Suppose a service is measured during a peak period:

| Component | Estimate |
|---|---:|
| Peak live set after GC | 3.2 GiB |
| Baseline allocation 350 MiB/s over 2s reclaim | 0.684 GiB |
| Additional burst | 0.7 GiB |
| Estimated promotion/evacuation reserve | 0.8 GiB |

Preliminary total:

\[
3.2 + 0.684 + 0.7 + 0.8
= 5.384\ \text{GiB}
\]

You can start testing with a heap max larger than this estimate, such as a rounded value suited to the container and collector. Do not treat 5.384 GiB as an exact value to set as Xmx; reserve components must be verified with GC logs and peak testing.

### 4.3 Sizing for Percentiles and Reasonable Worst Cases

Not every ultra-rare spike needs to be accommodated by maximum heap size. Categorize:

- **Normal:** daily workload and seasonal peaks.
- **Expected peak:** known traffic surges or scheduled batches.
- **Abnormal incidents:** retry storms, unbounded backlogs, malicious inputs, or unavailable downstream services.

The heap should withstand expected peaks with a reasonable safety margin. Abnormal situations require backpressure, concurrency limits, payload quotas, or load shedding rather than simply enlarging the heap to absorb unbounded load.

## 5. Promotion and Old Generation Headroom

### 5.1 Young Objects May Live Longer Than Expected

New objects are typically allocated in the young generation. Objects surviving one or more young GCs can be moved to survivor space or promoted to the old generation.

If a burst creates many objects and most survive across young GC cycles, the promotion rate can spike rapidly. The old generation needs enough space to accept these objects.

### 5.2 Promotion Headroom

An estimate:

\[
H_{\text{promotion}} \approx
P_{\text{peak}} \times T_{\text{between-old-reclaim}}
\]

Where \(P_{\text{peak}}\) is the promotion rate during peak periods, and \(T_{\text{between-old-reclaim}}\) is a conservative interval between old-generation reclamations that can free enough space again.

Not every collector has an old generation and promotion under the same model. For generational collectors, promotion metrics apply directly; for other collectors, use corresponding metrics such as region allocations, live regions, or relocation reserves.

### 5.3 Signs of Insufficient Room for Promotion

- Young GC completes, yet old occupancy rises rapidly.
- Promotion fails or allocations cannot find an appropriate destination region.
- Full GC appears after a load spike.
- Post-GC old generation still shows high live occupancy.
- Pauses lengthen as more objects survive.

When seeing these signs, check survivor sizing, tenuring behavior, live set, cache retention, and the rate of long-lived object creation. Enlarging the young generation can reduce young GC frequency, but it also changes how many objects are retained and alters promotion pressure; measure the entire cycle.

## 6. Collectors Require Headroom Differently

### 6.1 Parallel GC

Parallel GC runs major collection phases as stop-the-world. During a pause, mutator threads stop allocating; GC workers process live objects and reclaim memory. The heap still needs enough space for:

- Allocations between young GCs.
- Surviving objects copied to survivor.
- Objects promoted to the old generation.
- Live set and allocation bursts before the next GC can free enough space.

If the old generation nears full or promotions run out of space, the JVM may have to run an old/full GC. Too little headroom causes frequent back-to-back GCs and raises the risk of allocation failure.

### 6.2 G1 GC

G1 divides the heap into regions and collects by collection set. During an evacuation pause, live objects from source regions are copied to destination regions. G1 needs enough free regions for evacuation to finish.

If there is not enough room for live objects being moved, an evacuation failure or a condition forcing recovery/Full GC can occur. Therefore, free space is not only for application allocations; part of it must stay available for evacuation.

G1 has reserve mechanisms and occupancy-based marking/collection policies. Flags such as **-XX:G1ReservePercent** and **-XX:InitiatingHeapOccupancyPercent** influence behavior on supported HotSpot releases. Do not change them using generic formulas; read GC logs and documentation for the exact JDK.

### 6.3 ZGC and Shenandoah

ZGC and Shenandoah perform significant concurrent work to reduce pauses. Because the application continues allocating while GC is working, the collector needs headroom to process objects and sustain allocations before regions can be reused.

If the allocation rate exceeds reclamation capacity for long enough, free space can run out even though the collector uses many concurrent phases. Concurrent does not mean zero headroom is needed or that allocation stalls cannot happen.

### 6.4 Do Not Compare Xmx in Isolation from the Collector

An 8 GiB heap on Parallel GC and an 8 GiB heap on ZGC do not necessarily share the same reserve characteristics, heap layout, native overhead, or resident RAM usage. When switching collectors, re-measure:

- Live set and allocation rate.
- Free space during GC phases.
- Pause distribution and allocation stalls.
- Native memory and RSS.
- Concurrent GC CPU overhead.

## 7. Large Objects and G1 Humongous Allocation

G1 handles objects that are large relative to region size on a separate path. An object sized at roughly half a region or larger is treated as a **humongous object** in G1 and requires contiguous humongous regions per collector rules.

For example, a very large byte array created for a payload or serialization buffer can span multiple regions. If many large objects appear in a burst:

- Heap occupancy can rise quickly.
- Large enough contiguous regions are required.
- Total free space may still exist yet fail to satisfy contiguous region requirements.
- Reclamation/fragmentation of humongous regions can affect allocations.

Do not solve every humongous allocation by increasing Xmx. Inspect payload sizes, concurrent buffer counts, lifetimes, and whether chunking or streaming can be used.

## 8. Distinguishing Xms, Xmx, Committed Heap, and RSS

### 8.1 Xms and Xmx

- **-Xms** sets the initial heap size and is the minimum heap level per JVM configuration.
- **-Xmx** sets the maximum heap limit.

Example:

~~~bash
java -Xms2g -Xmx6g -jar service.jar
~~~

The JVM can grow the heap from the initial size up to the maximum limit when needed and permitted by runtime policy.

### 8.2 Reserved, Committed, and Used

These three numbers describe different aspects:

| Term | General Meaning |
|---|---|
| Reserved | Address space the JVM reserves up front for a given purpose. |
| Committed | Memory the JVM has committed to use per runtime/OS management mechanisms. |
| Used | Portion of the heap currently holding objects or counted as used by the metric. |

Xmx is a heap limit and does not mean the entire capacity is always resident in physical RAM. Committed and RSS do not necessarily match either, due to paging, page touching, huge pages, and OS allocation mechanisms.

### 8.3 Process RSS Is Larger Than the Heap

RSS can include physical pages for:

- Java heap.
- Metaspace and class metadata.
- Code cache.
- Thread stacks.
- Direct ByteBuffers and native allocations.
- JIT/compiler/runtime structures.
- Native libraries and memory-mapped regions.
- Other process memory regions.

Therefore, a container memory limit cannot be set mechanically equal to Xmx.

## 9. Budgeting Heap in Containers

### 9.1 Accounting for Total Process Memory

A budgeting model:

\[
M_{\text{container}} \geq
M_{\text{heap}} +
M_{\text{metaspace}} +
M_{\text{code}} +
M_{\text{stacks}} +
M_{\text{direct/native}} +
M_{\text{overhead}}
\]

Components fluctuate with workload and JVM. Leave additional headroom for native allocations, OS accounting, sidecars if sharing the same cgroup, and off-heap spikes.

### 9.2 Budget Example

Suppose a container has an 8 GiB memory limit:

| Component | Illustrative Budget |
|---|---:|
| Java heap max | 5.5 GiB |
| Metaspace, code cache, and JVM runtime | 0.6 GiB |
| Thread stacks | 0.5 GiB |
| Direct/native buffers and libraries | 0.7 GiB |
| Room for OS/accounting and fluctuations | 0.7 GiB |
| Total | 8.0 GiB |

This is only a budgeting breakdown for illustration. Actual figures must come from metrics and native memory tracking. If the heap operates near Xmx while direct memory or thread count rises, the container can still be OOMKilled even before the Java heap reports `OutOfMemoryError: Java heap space`.

### 9.3 Container-Aware Ergonomics

Modern HotSpot releases can detect container limits and use those values for ergonomics. Relevant flags include:

- **-XX:MaxRAMPercentage**
- **-XX:InitialRAMPercentage**
- **-XX:MinRAMPercentage**
- **-XX:+UseContainerSupport** on releases that support this flag

Defaults and support depend on the JDK/vendor. Percentages typically apply to the memory limit perceived by the JVM, though they do not automatically calculate every application native memory consumer accurately.

Verify actual values:

~~~bash
java -XX:+PrintFlagsFinal -version
jcmd <pid> VM.flags
jcmd <pid> VM.info
~~~

Do not assume the JVM detects every cgroup or orchestrator configuration accurately. Cross-check against actual memory limits, RSS, committed heap, and native memory.

## 10. Reading GC Logs to Identify Insufficient Headroom

### 10.1 Enabling Unified GC Logging

On HotSpot JDK 9 and later:

~~~bash
java -Xlog:gc*,gc+heap=info,gc+ergo=debug:file=gc.log:time,uptime,level,tags -jar service.jar
~~~

Tags and detail levels can vary across versions. Run **java -Xlog:help** to inspect runtime capabilities. Debug logging can produce large volumes of data and overhead.

### 10.2 Metrics to Track

- Heap occupancy before and after each collection.
- Used, committed, and max heap.
- Young/old occupancy or region occupancy depending on collector.
- Allocation rate and time between collections.
- Promotion rate or amount of surviving objects.
- Pause duration and concurrent GC duration.
- Evacuation failure, to-space exhaustion, or allocation failure.
- Full GC frequency and heap after Full GC.
- Live set growth rate across multiple cycles.

### 10.3 Signals and Hypotheses

| Signal | Hypothesis to Check |
|---|---|
| Continuous GC, low and stable post-GC heap | High allocation rate while live set may be normal. |
| Post-GC heap gradually rising across cycles | Growing live set, caches/queues retaining objects, or memory leak. |
| Free space drops rapidly during peak | Allocation burst exceeds current headroom. |
| Promotion spikes sharply after burst | More objects live longer or survivor space is insufficient. |
| G1 evacuation failure/to-space exhaustion | Insufficient destination regions for live objects to relocate or reserve is insufficient. |
| Repeated Full GCs with post-GC heap still high | Live set near Xmx or retention needing investigation. |
| Heap stable but container OOMKilled | Inspect direct/native memory, thread stacks, Metaspace, and RSS. |
| Allocation stalls with concurrent collector | Allocation exceeds reclamation capacity in that period or headroom is too low. |

A single signal is not enough to draw a conclusion. Cross-check multiple cycles, workload, JFR, and container metrics.

## 11. Using JFR and Heap Dumps to Understand the Live Set

### 11.1 JFR Allocation Profiling

JFR can record allocation sampling and stack traces to locate classes/methods creating many objects. Use recordings during peak workloads to determine whether bursts come from serializers, collections, strings, ORMs, frameworks, or application logic.

~~~bash
java -XX:StartFlightRecording=filename=heap-sizing.jfr,settings=profile,duration=120s -jar service.jar
~~~

Or attach:

~~~bash
jcmd <pid> JFR.start name=heap-sizing settings=profile duration=120s filename=heap-sizing.jfr
~~~

Allocation sampling does not necessarily record every object. Use it to locate pressure sources; do not treat sample counts as exact total allocations without understanding sampling semantics.

### 11.2 Heap Dumps and Retained Size

If post-GC heap rises steadily, a heap dump helps find the object graph retaining data. In MAT or an equivalent tool, inspect:

- Dominator tree.
- Retained heap size.
- Paths to GC roots.
- Large collections, caches, and queues.
- `ThreadLocal` or static references.
- Objects held by unfinished sessions/requests.

Heap dumps can contain sensitive data and require significant storage space. Collect them under the system's data protection procedures. A heap dump usually reflects a single snapshot; compare snapshots over time if you need to identify a trend.

### 11.3 Native Memory Does Not Appear in Heap Dumps

A heap dump does not show all native memory. If RSS increases while heap occupancy is stable, check Native Memory Tracking (NMT), direct buffer pool metrics, thread counts, and native libraries.

On HotSpot configured with NMT:

~~~bash
java -XX:NativeMemoryTracking=summary -jar service.jar
jcmd <pid> VM.native_memory summary
~~~

NMT must be enabled at startup and carries overhead. Not every native allocation from external libraries is fully categorized by NMT.

## 12. Sizing and Tuning Workflow

A repeatable workflow:

1. **Determine memory limit:** obtain the container/cgroup limit and budget for heap, Metaspace, code cache, stacks, and direct/native memory.
2. **Measure live set:** record post-GC heap at multiple times and across load levels.
3. **Measure allocations:** record average allocation rate, windowed peaks, and burst sizes.
4. **Estimate reclaim delay:** observe the time between collections capable of freeing enough space again.
5. **Calculate headroom:** account for allocation, promotion, evacuation reserve, and measurement error; avoid double-counting.
6. **Choose initial Xmx:** set above peak live set plus headroom without exceeding the container budget.
7. **Choose Xms:** consider startup footprint, heap expansion ability, and deployment environment traits.
8. **Run peak tests:** reproduce representative traffic spikes, batches, cache warm-ups, and concurrency.
9. **Read GC logs/JFR:** verify sufficient headroom, collector keeps up, and pauses/stalls stay within targets.
10. **Check RSS/container:** ensure non-heap memory and OS headroom remain adequate.
11. **Adjust one factor at a time:** change Xmx, GC flags, or allocation patterns incrementally and re-measure.
12. **Save baseline:** record JDK, collector, flags, workload, and metrics for future comparisons.

## 13. Example: Traffic Spike Leaves Heap Short on Space

An API has:

- Normal live set: 2.4 GiB.
- Peak live set: 3.1 GiB due to increased concurrent requests and cache growth.
- Baseline allocation during peak window: 700 MiB/s.
- Time from GC start until enough space is reclaimed: 1.5 seconds.
- Additional burst above baseline: 500 MiB.

Preliminary allocation headroom:

\[
H_{\text{allocation}} \approx 700 \times 1.5 + 500
= 1550\ \text{MiB}
\]

Assume additional room is needed for promotion/evacuation and margin of error. Heap max must exceed the 3.1 GiB peak live set plus this headroom and identified reserves. An Xmx of 4 GiB may be too tight in this workload even though the normal live set is only 2.4 GiB.

Remediation paths:

- Increase Xmx if the container has enough budget.
- Reduce allocations on hot paths.
- Limit concurrency or payload sizes to control bursts.
- Apply backpressure when downstream is slow.
- Reduce retention time of objects in queues/caches if appropriate.
- Adjust collector/reserves based on logs rather than only growing the heap.

If increasing Xmx still leaves post-GC heap climbing across cycles, the issue may be retention/leak rather than simply insufficient headroom.

## 14. When Does Increasing the Heap Not Solve the Problem?

Do not keep increasing the heap if:

- Live set grows steadily after every Full GC.
- A cache or queue is unbounded.
- Requests are retained by incomplete futures/tasks.
- `ThreadLocal` retains objects after a request finishes.
- Retries/backlog grow faster than processing capacity.
- An object pool retains too many unreturned buffers.
- The allocation rate remains continuously higher than sustainable reclamation speed.

Possible fixes include:

- Bounding caches, queues, batch sizes, and concurrency.
- Releasing references when lifecycles end.
- Fixing leaks or object lifecycles.
- Reducing intermediate objects and unnecessary copies.
- Using streaming/chunking for large payloads.
- Applying backpressure and load shedding.
- Tuning the collector after understanding the live set and allocations.

A larger heap only delays running out of space if the root cause continues.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Setting Xmx equal to the live set is enough. | Headroom is needed for allocations, promotion, evacuation, and fluctuations. |
| High heap occupancy is always a memory leak. | It may be unreclaimed garbage or peak allocation; check post-GC heap and live-set trends. |
| A low live set means a small heap is sufficient. | Allocation rate/bursts and reclaim delay can still require substantial headroom. |
| Average allocation rate is enough for sizing. | Short bursts can far exceed the average; measure windowed peaks. |
| Concurrent GC does not need free space reserves. | Mutators keep allocating while GC works; the collector needs headroom. |
| Free bytes in the heap mean G1 can always evacuate. | Evacuation needs suitable destination regions; humongous allocations also require contiguous space. |
| Increasing Xmx always fixes Full GCs. | If live set grows or allocations are uncontrolled, enlarging the heap only postpones the problem. |
| Xmx is RSS. | Xmx is the heap limit; RSS also includes many native regions and OS pages. |
| Container memory limit can equal Xmx. | Additional budget is needed for Metaspace, code cache, stacks, direct/native memory, and overhead. |
| `System.gc()` immediately frees unused objects. | It is a request/hint; GC timing and effectiveness are not guaranteed. |

## 16. Checklist Before Setting Production Heap

- Measured post-GC live set at normal and peak loads.
- Measured average and windowed peak allocation rates.
- Reproduced expected bursts in load tests.
- Estimated time until GC reclaims enough memory.
- Accounted for collector-appropriate promotion and evacuation reserves.
- Avoided double-counting allocation bursts with peak allocation rate.
- Checked old occupancy, promotion rate, and survivor behavior if using a generational collector.
- Checked humongous allocations if using G1 with large objects.
- Distinguished heap used, committed, max, and RSS.
- Accounted for Metaspace, code cache, thread stacks, and direct/native memory in the container budget.
- Cross-checked GC logs, JFR, and heap dumps when the live set grows.
- Verified backpressure, payload limits, queue/cache limits, and concurrency.
- Re-benchmarked after each change and recorded flags/workload/metrics.

## 17. Key Takeaways

- The heap must accommodate the live set plus enough headroom for allocations while waiting for reclamation, bursts, promotions, and collector-specific needs.
- Live set is the amount of objects that must stay alive; allocation rate is the speed at which new objects are created. These two metrics are not interchangeable.
- An initial estimate can multiply allocation rate by the time until enough space is reclaimed, then add extra burst above baseline and appropriate reserves.
- Headroom must be verified via GC logs and workloads; no single fixed Xmx ratio fits all applications.
- Generational collectors require watching promotion and old-generation capacity; G1 needs evacuation headroom and has a separate path for humongous objects; concurrent collectors also need free space to keep up with allocations.
- Xmx is a heap limit, not RSS or the entire container memory budget.
- Steadily increasing post-GC heap suggests live set/retention growth; high allocation with a stable live set may be garbage churn.
- If bursts exceed headroom, consider reducing allocations, bounding concurrency, applying backpressure, and sizing payloads rather than only enlarging the heap.
- If the container is OOMKilled while the heap is not full, investigate native/direct memory, Metaspace, code cache, thread stacks, and RSS.
- Good sizing must be confirmed via peak testing, GC logs, JFR, heap analysis, and production metrics.

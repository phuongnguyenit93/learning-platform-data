# Relationship Between Allocation Rate, Live Set, and GC Frequency

A Java application can consume a huge amount of heap even when few objects remain alive. The usual reason is that the application continuously creates short-lived objects for the Garbage Collector (GC) to reclaim. Conversely, an application with a low allocation rate can still face memory pressure if it retains a large live object set for a long time. To understand why GC runs frequently, why pauses grow, or why the heap approaches full capacity, you need to examine three quantities together: **allocation rate**, **live set**, and **GC frequency**.

Allocation rate describes the pace of creating new objects. Live set describes the amount of memory currently held by objects that remain reachable. GC frequency reflects the collection cadence determined by allocation space, heap utilization, collector policy, and runtime conditions. The three quantities are closely linked yet cannot substitute for one another.

Within **RUNTIME_RESOURCE_MANAGEMENT**, understanding this relationship helps distinguish allocation churn from memory leaks, choose appropriate heap budgets, eliminate unnecessary allocation work, and tune load without raising GC or OOM risks.

## Learning objectives

After this lesson, learners can:

- Define allocation rate, live set, heap occupancy, and GC frequency.
- Explain the flow of allocation, object survival, and promotion in generational collectors.
- Analyze why a high allocation rate can cause young GCs to run more frequently.
- Explain why a large live set puts pressure on the old generation and major collection cycles.
- Estimate the interval between young GCs from allocation speed and allocation region capacity.
- Distinguish allocation churn, object retention, and memory leaks.
- Read GC logs, JFR, and heap metrics to pinpoint root causes.
- Assess the impact of throughput, concurrency, and payload on memory.
- Set a heap budget with headroom and validate results using a representative workload.

## 1. Three foundational quantities

### 1.1. Allocation rate

**Allocation rate** is the amount of memory allocated for new objects on the Java heap per unit of time, typically expressed in MB/s or GB/s. A specific metric may count only heap allocations; direct buffers and native allocations must be tracked separately. Allocation rate measures object creation speed, not the amount of heap currently retained.

For example, a request allocates 80 KB of temporary objects. If the service completes 1,000 requests/second, the approximate allocation rate is:

80 KB/request × 1,000 requests/second = **80,000 KB/second**, approximately 80 MB/second using decimal units.

This figure is total bytes allocated, including objects that live only microseconds before being reclaimed. An application with only 500 MB of post-GC heap can still allocate many GBs in a minute.

Allocation rate can increase due to:

- Creating many intermediate objects while parsing, serializing, or mapping data.
- Creating new collections inside loops or per request.
- Copying strings, byte arrays, buffers, or payloads.
- Boxing/unboxing and type conversions.
- Creating lambdas, wrappers, or temporary result objects.
- Retrying or re-executing the same work.
- Increasing throughput or payload size.

Allocation is not always a problem. Short-lived objects can be allocated very cheaply in TLABs and collected efficiently in the young generation. Examine the metric alongside CPU, GC, and latency to determine whether allocation levels cause actual pressure.

### 1.2. Live set

**Live set** is the amount of memory belonging to objects still reachable from GC roots and therefore not reclaimable at the time of observation. GC roots include references from thread stacks, static fields, JNI, and other runtime structures.

Live set is typically estimated from heap occupancy after GC has removed unreachable objects. Depending on the collector and sampling point, heap used after a collection may still include floating garbage or uncollected regions. Fragmentation and collector region management also mean heap occupancy does not directly reflect allocatable headroom.

The live set includes:

- Business objects still in use.
- Valid cache entries.
- Active sessions, request contexts, or running tasks.
- Queues and messages waiting to be processed.
- Shared data structures and application metadata objects stored on the Java heap.
- Objects unintentionally retained by unreleased references.

The live set is not total bytes allocated. An object that is created and subsequently loses all references does not belong to the live set once the collector determines it is reclaimable.

### 1.3. GC frequency

**GC frequency** is the number of times a collection type occurs within a time interval, or the average interval between collections. Distinguish the GC types:

- Young/minor collections in generational collectors.
- G1 mixed collections, collecting young regions and a subset of old regions.
- Old/full collections depending on collector and runtime version.
- Concurrent marking or concurrent cycles in collectors with phases running alongside the application.

No single GC counter suffices to describe memory pressure. Record counts, collection type, pause time, total GC CPU time if measurable, reclaimed capacity, and occupancy before/after.

High frequency does not automatically mean abnormal GC. Young GC can run frequently in a fast-allocating application while maintaining short pauses and good throughput. Conversely, a rare Full GC that runs long or repeatedly fails to free much memory can be a serious warning sign.

## 2. Flow from allocation to reclamation

In generational collectors, the heap is typically organized into regions for new objects and longer-lived objects. Exact partitioning depends on the collector and JVM configuration.

A common flow:

1. A thread creates a new object, usually allocating quickly in a Thread Local Allocation Buffer (TLAB) if space remains.
2. The new object resides in the young area, usually starting in Eden.
3. When the allocation region fills or the collector needs to collect, a young collection identifies still-reachable objects.
4. Unreachable objects are reclaimed; surviving objects are copied or retained in survivor spaces.
5. Objects surviving multiple collections may be promoted to the old generation per age policy or region pressure.
6. The old generation is collected according to the collector's cycles and policies.

Overview diagram:

~~~mermaid
flowchart TD
    A["Allocate new object"] --> B["Eden / allocation region"]
    B --> C{"Young GC"}
    C -->|No longer reachable| D["Reclaim memory"]
    C -->|Still reachable| E["Survivor"]
    E --> F{"Continues to survive?"}
    F -->|Yes, reaches age threshold| G["Promote to old"]
    F -->|No| D
    G --> H["Old generation / long-lived region"]
    H --> I["Mixed, old, or concurrent cycle"]
    I --> J["Reclaim unreachable objects"]
~~~

This is an explanatory model for generational collectors. Non-generational or concurrent collectors may organize the heap and collection cycles differently. Do not assume every JVM has identical Eden, Survivor, and Old Generation layouts.

## 3. How does allocation rate affect young GC frequency?

In generational collectors, young GC is typically triggered when the allocation region for new objects nears full or lacks space for further allocations. If effective allocation capacity remains constant, a higher allocation rate fills this region faster.

A simple estimation:

**Interval between young GCs ≈ available allocation capacity / allocation rate**

Example:

- Available Eden capacity per cycle: 1.2 GB.
- Allocation rate: 400 MB/second.

Estimated interval:

1,200 MB / 400 MB/second = **3 seconds**.

If the allocation rate increases to 800 MB/second with similar allocation region capacity:

1,200 MB / 800 MB/second = **1.5 seconds**.

Young GC may run nearly twice as often in the same time window. This is an approximate model to understand trends, not a formula for predicting exact GC schedules.

### 3.1. Why is the formula only an estimate?

In practice:

- Eden or young generation size may be dynamically adjusted by the collector.
- Part of the heap is reserved for survivor, promotion, or evacuation reserves.
- TLABs are allocated and retired per thread, causing differences between nominal and usable capacity.
- Large objects may follow special allocation paths.
- GC may be triggered by old generation pressure, concurrent cycles, or other conditions.
- Collectors may resize regions based on pause targets and load history.

Therefore, use the formula to form hypotheses, then verify against GC logs and actual metrics.

### 3.2. Allocation rate per unit of work

To see whether a request creates too many objects, normalize:

**Allocation/work = total bytes allocated / completed units of work**

If a service allocates 600 MB across 10,000 requests:

600 MB / 10,000 = **60 KB/request**.

If throughput rises from 1,000 to 2,000 requests/second while allocation/work stays unchanged, the total allocation rate doubles. That reflects increased load, which is not enough to conclude a code regression.

Conversely, if throughput remains steady while allocation/work climbs from 60 KB to 100 KB, inspect code changes, payloads, cache misses, retries, or workload mix.

## 4. How does live set affect GC?

Allocation rate primarily determines how fast new allocation space fills up. Live set determines how much memory stays held after GC reclaims dead objects. Both quantities can change independently.

### 4.1. A large live set shrinks headroom

Suppose a heap has a maximum capacity of 4 GB and a steady live set of 3.2 GB. The nominal difference is about 0.8 GB; actual headroom can be lower due to collector reserves, regions/fragmentation, and copy or evacuation needs. That difference must absorb:

- Newly allocated objects and transient working sets not yet part of the steady live set.
- Fluctuations in concurrency, payloads, queues, and in-flight batches.
- Reserve space for the collector to copy or evacuate objects.
- Fragmentation and regions not immediately usable for every allocation type.

When headroom is small, the heap can hit collection thresholds sooner. The collector must run larger or more frequent cycles to maintain allocation space. If not enough objects can be reclaimed, Full GCs or allocation failures can appear depending on the collector.

### 4.2. Promotion rate and old generation

In generational collectors, objects surviving young collections can be promoted to the old generation. If the survival ratio is high, many bytes leave the young generation and increase old occupancy.

A simple estimate for surviving data after a young collection:

**Survivor bytes ≈ allocated bytes in cycle × survival ratio**

For example, in a cycle with 500 MB allocated and 8% of bytes still reachable at collection time:

500 MB × 8% = **40 MB survivor bytes**.

Not all 40 MB will be promoted immediately; a portion may stay in survivor spaces to be tracked across later cycles. Actual promotion depends on object age, survivor capacity, and collector policy.

If objects are retained longer, promotion can increase. The old generation thus grows not only from large caches or sessions, but also from temporary objects living longer than intended.

### 4.3. Gradually growing live set

If post-GC heap grows across windows with equivalent workloads and states, one of these causes may exist:

- Unbounded caches or malfunctioning eviction.
- Queues accumulating unprocessed work.
- Sessions or request contexts holding references longer than intended.
- Listeners, ThreadLocals, or registries retaining unneeded objects.
- Object graphs held by static fields or shared collections.
- Actual load increasing and generating additional valid business state.

A growing live set is not automatically a leak. Inspect object counts by type, dominator trees, GC roots, and load levels. A cache growing with new customers may be legitimate growth that still needs a budget.

## 5. Allocation rate and live set combine into different pressure patterns

The following table helps distinguish four common cases:

| Allocation rate | Live set | Observable signs | Investigation focus |
|---|---|---|---|
| High | Low and stable | Frequent Young GC, high bytes reclaimed, stable old occupancy | Allocation churn, temporary objects, processing repetitions |
| Low | High | High post-GC heap, small headroom, large old occupancy | Retention, caches, sessions, queues, and object graphs |
| High | High | Frequent Young GC, growing promotion/old occupancy, rising GC CPU and pauses | Both allocation churn and retention, concurrency, and payloads |
| Low | Low | Infrequent GC yet collections may still occur due to special conditions | Explicit GC, collector policy, Metaspace/class unloading pressure, or heap configuration |

### 5.1. Allocation churn

Allocation churn happens when an application creates many objects but most die quickly. Common signs:

- High allocation rate.
- High reclamation ratio in Young GC.
- Relatively stable post-GC heap.
- Old generation does not climb steadily over time.
- Young GC may run frequently yet pauses stay short.

The application can operate normally in this case. However, an overly high allocation rate still consumes CPU for allocation and GC, increases memory bandwidth usage, and can impact throughput.

Optimization typically targets reducing intermediate objects, avoiding unnecessary data copies, reusing structures with clear lifecycles, and batching appropriately. Do not arbitrarily reuse mutable objects, as that can introduce concurrency bugs or unexpectedly retain large references.

### 5.2. Object retention and memory leaks

Retention occurs when objects stay reachable longer than business needs require. A memory leak is when references retain unneeded objects, preventing memory from being freed as expected.

Signs:

- Post-GC heap occupancy rises across equivalent cycles.
- Old generation grows steadily.
- GC reclaims less and less relative to used capacity.
- Full/mixed collections do not return occupancy to the prior baseline.
- Heap dumps reveal large object graphs held from specific GC roots.

To confirm a leak, compare heap dumps taken at equivalent points and inspect retained size, dominator trees, and reference paths. A single heap dump shows only the state at the moment it was captured.

### 5.3. Both allocation churn and retention high

This is a harder situation: the application creates many temporary objects while simultaneously holding a large object set. GC must handle new allocations as headroom shrinks. Symptoms may include:

- Frequent Young GCs.
- High promotion rate.
- Growing old occupancy.
- More frequent concurrent marking or mixed collections.
- Rising pauses and GC CPU.
- Allocation stalls or Full GCs when allocation space runs out.

Do not simply raise the heap immediately while ignoring retention. A larger heap may delay symptoms while increasing collection costs or raising container memory consumption.

## 6. GC frequency does not depend solely on allocation rate

Two services with the same allocation rate can still have different GC frequencies and durations due to live set, heap sizing, and collector choice.

Important factors:

1. **Heap size:** if a collector grows young/allocation space when given a larger heap, intervals between young collections can lengthen; this is not guaranteed because collectors also adjust for pause targets and internal policies.
2. **Live set:** a large live set cuts headroom and increases work needed to retain/move/mark objects.
3. **Survival ratio:** the fraction of objects surviving collection affects survivor space and promotion.
4. **Object lifetime:** longer lifetimes send more objects through multiple cycles and potentially into the old generation.
5. **Collector:** G1, Parallel, Serial, ZGC, and Shenandoah differ in algorithms, triggers, and pause reporting.
6. **Pause targets and throughput goals:** collectors can resize regions and adjust work levels to meet targets.
7. **Allocation pattern:** large objects, humongous allocations, or allocation bursts exert different pressure than steady allocation.
8. **Concurrent activity:** concurrent marking or relocation can consume CPU alongside the application and is influenced by allocation speed.
9. **Explicit GC and runtime conditions:** explicit GC calls or special triggers can cause collections outside normal allocation rhythms.

### 6.1. Generational collectors

For generational collectors like G1 or Parallel GC, reasoning about Eden, survivor, promotion, and old generation is generally helpful. High allocation rates usually fill the young generation faster. High survival and promotion can grow the old generation, triggering old or mixed collection cycles depending on the collector.

With G1, the heap is divided into regions. Young collections and mixed collections pick regions per collector policy. Do not interpret a mixed GC as a Full GC; nor can young GC count alone evaluate total pressure.

### 6.2. Concurrent collectors and varying heap modes

Some collectors organize collection cycles and heap regions differently from the classic young/old model. They may run marking or relocation concurrently with the application to cut pauses, while still requiring CPU and headroom.

With ZGC or Shenandoah, verify the mode and JDK version running. ZGC offers a generational mode on supporting JDKs; region organization and events do not necessarily match the Eden/Survivor model of G1 or Parallel GC. Track concurrent cycles, allocation stalls, relocation/evacuation, and collector-provided metrics. Only apply the Eden capacity / allocation rate formula when the collector actually has an equivalent allocation space and meaningful capacity metrics.

### 6.3. Frequency and pause duration are two different questions

GC running many times with short pauses can be better than a rare Full GC with a long pause. Monitor:

- Collection count by type per minute.
- Pause time p50/p95/p99 or event distribution.
- Total pause time in the window.
- GC CPU time or CPU usage if measurable.
- Heap occupancy before/after collection.
- Bytes reclaimed and promoted.
- Allocation stalls or evacuation failures.

An increase in GC count does not always slow the application if every collection is very fast. Conversely, few GCs do not guarantee health if the heap holds too many objects and lacks headroom.

## 7. Quantitative example: from throughput to GC pressure

Suppose an API processes 2,000 requests/second. Each request allocates on average 48 KiB of objects on the heap.

Estimated allocation rate:

2,000 × 48 KiB = 96,000 KiB/second ≈ **93.75 MiB/second** using 1 MiB = 1,024 KiB.

In 60 seconds, total allocation approaches:

93.75 × 60 = **5,625 MiB**, roughly 5.5 GiB.

That does not mean the application needs a 5.5 GB heap. If most objects die right after requests complete, GC can reclaim them via young collections and the steady-state heap is much smaller.

Suppose post-GC live set stabilizes at 1.4 GiB, heap max is 3 GiB, and the collector has enough headroom for allocation regions, evacuation, and background operations. The application can process total allocations many times the heap capacity in a minute without holding all of it simultaneously.

If a code change causes each request to retain an extra 20 KB in an unbounded cache, the live set can grow with the number of unique requests. In that case, allocation rate might stay nearly unchanged while post-GC heap climbs steadily and the old generation faces heavier pressure.

### 7.1. Estimating young GC

Suppose average usable Eden capacity is 750 MiB and allocation rate is 150 MiB/second:

750 / 150 = **5 seconds between young GCs**, under the simple model.

If throughput doubles while allocation/work stays constant, allocation rate becomes 300 MiB/second:

750 / 300 = **2.5 seconds**.

In practice, the collector may adjust young size and other conditions, so actual intervals will differ. Use logs to verify.

### 7.2. Estimating survivor and promotion

Suppose 600 MB is allocated in a cycle and 10% survives after a young collection:

600 MB × 10% = **60 MB survivor bytes**.

If a significant fraction continues surviving across multiple cycles and gets promoted, old occupancy will rise. Once the live set stabilizes, promotion volume must eventually be balanced by old-generation reclamation or eviction from object-retaining structures. Otherwise, the heap continues growing.

This is a conceptual model; not all survivor bytes are promoted immediately, and survival ratios must be measured per cycle.

## 8. Concurrency alters live set and allocation rate

When the number of in-flight requests increases, each request may retain buffers, DTOs, parser state, transaction contexts, and intermediate objects. Thus, higher concurrency can raise both total allocation rate and transient live set.

### 8.1. Memory per concurrent request

If each active request retains an average of 2 MiB of objects and there are 300 concurrent requests, request-bound memory can reach:

2 MiB × 300 = **600 MiB**.

This is a simple estimate; objects can be shared or vary in size. Still, it shows concurrency is part of the memory budget.

### 8.2. Queues and backlogs

Queues hold unprocessed messages or tasks. If each item averages 64 KiB and a queue holds 10,000 items:

64 KiB × 10,000 ≈ **625 MiB** using 1 MiB = 1,024 KiB.

When arrival rate exceeds throughput, queues grow and live set increases even though per-item processing code did not change. This is memory pressure caused by load and admission limits, not necessarily a leak.

Bound queues by item count and bytes, and apply backpressure or controlled rejection when thresholds are hit. Reducing concurrency and backlog can shrink the live set without changing GC algorithms.

### 8.3. Caches and sessions

Caches and sessions can constitute most of the live set. Measure entry counts, estimated bytes, entry ages, eviction rates, and size distributions. A high cache hit ratio does not prove the cache is properly sized.

Sessions or contexts must have TTLs, size limits, invalidation, and logout/expiry policies. If they reference large object graphs, a small number of entries can still hold many MBs.

## 9. Measuring allocation rate, live set, and GC

Do not rely on a single heap used metric. Combine figures from the JVM, GC logs, JFR, and the container.

### 9.1. Metrics to collect

| Group | Metric | Meaning |
|---|---|---|
| Allocation | Bytes allocated/sec | Object creation speed |
| Allocation | Bytes allocated/work | Allocation cost per request/job |
| Heap | Heap used before and after GC | Heap pressure over time |
| Heap | Old generation occupancy or old regions | Long-lived memory level |
| Heap | Live set after equivalent collections | Memory still retained |
| GC | Collection count by type | Collection cadence |
| GC | Pause duration and total pause | Direct impact on stop times |
| GC | GC CPU time or CPU share spent on GC | Computational cost of collector |
| GC | Promotion/survivor bytes | Objects surviving young GC |
| Runtime | Allocation stalls, evacuation failures, Full GC | Signs of lacking headroom or severe pressure |
| Container | RSS/working set and memory limit | Total memory pressure including off-heap |

### 9.2. Reading GC logs

With JDKs supporting unified logging, GC logs can be enabled at JVM startup:

~~~shell
-Xlog:gc*,gc+heap=info,safepoint:file=gc.log:time,uptime,level,tags
~~~

Depending on the JDK and collector, tags, log levels, and event contents vary. Do not leave overly verbose logging enabled long-term without evaluating log volume and overhead.

When reading logs, correlate:

- Collection type and recorded cause.
- Occupancy before/after.
- Eden, survivor, and old regions if provided by the collector.
- Pause duration.
- Concurrent cycle start/end.
- Promotion, evacuation, or allocation failures.
- Timestamps against throughput, p99, and CPU utilization.

If young GC runs frequently yet post-GC heap stays low and stable, allocation churn may be occurring. If old occupancy climbs across cycles and collections reclaim little, investigate retention or a large live set.

### 9.3. Using JFR

JFR can provide events on GC, allocations, threads, and CPU. Start a time-bounded recording:

~~~shell
jcmd PID JFR.start name=memory-check settings=profile duration=120s filename=memory-check.jfr
jfr summary memory-check.jfr
~~~

PID is the JVM process ID. Use a JDK tool compatible with the process and a JFR analyzer to inspect allocation, garbage collection, GC phase, and thread events. Event names, detail levels, and enabled events depend on the JDK, recording settings, and runtime configuration.

JFR allocation sampling helps identify notable object types or allocation stacks. Sampling does not necessarily record every single allocation, so do not treat sampled counts as exact total bytes unless the tool provides a corresponding conversion.

### 9.4. Heap dumps and retained size

When the live set grows abnormally, heap dumps can help locate object graphs retaining memory. Inspect:

- Dominator tree to find objects dominating most retained heap.
- Retained size rather than shallow size alone.
- GC roots and reference paths to objects.
- Collections, caches, listeners, ThreadLocals, sessions, or queues holding objects.
- Differences between two heap dumps captured under equivalent load states.

Heap dumps can pause the process or cause memory pressure and contain sensitive data. Choose appropriate timing, environments, and storage; avoid taking dumps casually on systems near memory exhaustion.

## 10. Analyzing common scenarios

### 10.1. Allocation rate increases, live set unchanged

For example, after a serializer change, allocation/work jumps from 40 KB to 90 KB while post-GC heap remains stable. Young GC frequency and GC CPU increase.

Allocation churn has likely increased. Use an allocation profile to find intermediate objects, copied buffers, or new collections. If p99 still meets SLOs while CPU/work rose, this is an efficiency and capacity optimization opportunity.

### 10.2. Allocation rate stable, live set increases

For example, throughput and allocation/work stay flat while old occupancy climbs over several windows. Young GC proceeds normally, yet mixed/full collections reclaim less and less.

Investigate caches, sessions, queues, listeners, and object graphs. Compare heap dumps to identify the object types and GC roots retaining them.

### 10.3. Both allocation rate and live set increase

For example, concurrent requests rise, each holding a large payload while creating many intermediate objects. Total allocation rate increases and transient live set grows; promotion and GC CPU can climb.

Check concurrency, queues, payload limits, request context retention duration, and allocation/work. Lowering admission or switching to streaming/small batches can reduce peak memory.

### 10.4. High GC frequency but low allocation rate

Do not immediately assume the allocation metric is wrong. Check:

- Explicit GC or components issuing GC requests.
- Heap max too small or low effective allocation space.
- Promotion/old occupancy and concurrent cycles.
- Humongous allocations or allocation bursts masked in long averages.
- Collector policies and specific triggers.
- Whether the allocation metric omits native/off-heap memory or measures only a subset of threads.

## 11. Setting a heap budget from live set and load

Do not choose Xmx simply by multiplying current heap used by a fixed factor. Measure the steady live set under representative load, add the additional transient working set not included in that steady live set, and reserve headroom for allocation bursts, evacuation, and collector policies.

A conceptual model:

**Required heap budget ≈ steady live set + additional transient working set + GC headroom + safety margin**

Where:

- **Steady live set:** required business objects and shared structures.
- **Additional transient working set:** object graphs of concurrent requests, queues, and in-flight batches not already counted in the steady live set.
- **GC headroom:** reserve space for survivor capacity, copying/evacuation, and collector-specific allocation fluctuations.
- **Safety margin:** reserve for bursts, data growth, and measurement variance.

This is a budgeting model, not a formula replacing collector tuning. Verify with load tests and GC logs.

### 11.1. Heap and container memory

Xmx is not total process memory. Containers also need memory for:

- Metaspace and code cache.
- Thread stacks.
- Direct buffers and native allocations.
- JNI or native libraries.
- Memory-mapped files.
- Agents, profilers, and auxiliary components.

Therefore, container memory limits must exceed heap max enough to cover non-heap/native memory and OS headroom. Increasing heap can push a container past its limit even when GC operates normally.

### 11.2. Per-replica budgeting

If a service runs N replicas, total cluster memory scales with N, yet each replica's live set depends on request distribution, local caches, and session affinity. Do not simply divide total heap by replica count if replicas carry different caches or workloads.

Measure both per-instance and service-wide. A replica receiving skewed traffic or holding a large cache can hit limits before the others.

### 11.3. Do not optimize solely to reduce GC count

Increasing heap can lengthen intervals between young GCs if the collector scales allocation space accordingly, though reduced frequency is not guaranteed across all collectors. Larger heaps also increase memory footprint and can increase costs of some collection cycles. Shrinking the young generation can change promotion and old pressure. Tuning collector or pause targets can affect throughput.

The goal is meeting all criteria together:

- Latency and pauses within SLO.
- Throughput reaching committed load.
- GC CPU overhead within budget.
- Heap and container maintaining headroom.
- Live set remaining stable without unexpected growth.

## 12. Diagnosis and optimization workflow

**1. Lock the workload.** Record arrival rate, throughput, workload mix, payload, concurrency, and replica count.

**2. Measure allocation rate.** Gather total allocated bytes over time and bytes per unit of work.

**3. Measure live set.** Observe heap occupancy after equivalent collections, old occupancy, and trends over time.

**4. Measure GC.** Record collection counts by type, pauses, GC CPU, promotion, bytes reclaimed, and failure indicators.

**5. Classify symptoms.** Identify allocation churn, retention, workload growth, insufficient heap budget, or specific collector triggers.

**6. Locate allocation or retention sources.** Use JFR allocation events, allocation profiles, heap dumps, and dominator trees.

**7. Form specific hypotheses.** For example: reduce byte array copies, cap caches, shorten request context lifetime, or reduce batch concurrency.

**8. Make controlled changes.** Keep workload and environment equivalent, change one primary group of factors, then re-run.

**9. Compare before/after.** Compare allocation/work, live set, GC frequency, pauses, GC CPU, throughput, p95/p99, and container memory.

**10. Record evidence.** Document versions, JVM config, collector, heap size, workload, GC logs, JFR, and clearly scoped conclusions.

## 13. Common mistakes

- **Equating allocation rate with heap used:** total allocated bytes can be many times larger than the heap.
- **Equating instantaneous heap used with live set:** pre-GC figures include objects about to be reclaimed.
- **Assuming high allocation rate always means a leak:** churn can be high while the live set stays stable.
- **Assuming high live set always means a leak:** caches or business data can be valid yet require a budget.
- **Counting only GC executions:** ignores pauses, CPU, bytes reclaimed, and collection types.
- **Applying a fixed Eden formula to every collector:** allocation regions and triggers vary by algorithm.
- **Checking only heap while ignoring container memory:** native, direct buffers, and thread stacks still consume RAM.
- **Raising Xmx to mask retention:** a larger heap merely delays the issue if the object graph keeps growing.
- **Comparing two measurements with different workloads:** throughput, payload, and concurrency alter allocation/live set.
- **Treating allocation samples as exact total bytes:** sampling may not capture every allocation.
- **Overlooking queues and in-flight requests:** backlogs can form most of the transient live set.
- **Taking only one heap dump:** growth trends cannot be inferred without a comparison baseline.

## 14. Allocation and GC evaluation checklist

- [ ] Measured allocation rate over time and allocation/work.
- [ ] Recorded throughput, workload mix, payload, and concurrency in the same window.
- [ ] Observed post-GC heap and old occupancy across multiple cycles.
- [ ] Distinguished allocation churn from a growing live set.
- [ ] Measured GC counts by type, pause distribution, and GC CPU overhead.
- [ ] Checked survivor, promotion, and bytes reclaimed when provided by the collector.
- [ ] Verified collector, JDK version, heap max, and runtime flags.
- [ ] Checked CPU throttling and container memory limits.
- [ ] Used allocation profiling/JFR to find object creation sources when needed.
- [ ] Used heap dumps/dominator trees to locate retained objects when live set grows.
- [ ] Audited caches, sessions, queues, ThreadLocals, and request contexts.
- [ ] Set a heap budget with appropriate working set and headroom.
- [ ] Tested sustained load, bursts, and recovery after load drops.
- [ ] Confirmed latency, throughput, GC, and memory guardrails after changes.

Allocation rate shows how fast the application creates new memory; live set shows how much memory stays retained; GC frequency reflects how the collector handles the allocation stream and heap pressure under given conditions. Measuring all three in the same load context helps separate churn from retention, explain frequent GCs, and set evidence-based memory budgets.
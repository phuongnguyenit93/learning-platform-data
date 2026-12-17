# Humongous Objects and Region Pressure in G1

Garbage-First (G1) divides the Java heap into many equally sized memory areas called **regions**. This layout lets G1 choose a subset of regions to collect instead of processing the entire heap on every collection. However, large objects create a special case: if an object's size is greater than or equal to half a region, G1 treats it as a **humongous object**.

Humongous objects are allocated via a dedicated path in the old generation and require a contiguous run of regions large enough to hold the object. Consequently, total free region count does not guarantee a large allocation will succeed. The heap can still have plenty of free regions scattered into disconnected segments; this is pressure from external fragmentation. Additionally, unused space left in the last region of a humongous object creates internal fragmentation.

This lesson explains G1's region model, the humongous threshold, allocation across multiple regions, impacts on GC and latency, how to read logs/JFR/heap evidence, and design and tuning options to reduce region pressure.

## 1. G1 Organizes the Heap by Regions

G1 does not split the heap into one contiguous Eden, one contiguous Survivor, and one contiguous Old Generation as classic generational collectors are often described. Instead, the heap is divided into equal-sized regions. At any point, each region holds a role such as Eden, Survivor, Old, Humongous, or Free.

~~~mermaid
flowchart TD
    H["G1 heap"] --> R["Equal-sized regions"]
    R --> E["Eden regions"]
    R --> S["Survivor regions"]
    R --> O["Old regions"]
    R --> U["Humongous regions"]
    R --> F["Free regions"]
~~~

Region size is chosen when the JVM starts. HotSpot usually selects it ergonomically based on heap size, within 1 MiB to 32 MiB as a power of two. The goal is enough regions for G1 to manage the heap at an appropriate granularity; a common ergonomic target is roughly a couple thousand regions.

You can set region size explicitly with:

~~~bash
-XX:G1HeapRegionSize=4m
~~~

This parameter is a startup option. Changing region size requires restarting the JVM. Do not set it based on a single observation, because changing region size simultaneously alters the humongous threshold, region count in the heap, and allocation rounding waste.

### 1.1. Region Roles

G1 picks regions into the collection set based on pause-time goals and expected reclamation payoff. Key concepts:

- **Eden:** region receiving allocations of new objects in the young generation.
- **Survivor:** region holding objects surviving young collections.
- **Old:** region holding promoted objects or objects allocated directly via special paths.
- **Humongous:** region dedicated to a large object meeting the humongous threshold.
- **Free:** region not currently holding objects managed as an allocated area.

Region roles change across GC cycles. A region that was Eden can become Free after evacuation; a Free region can be used as Survivor or Old in the next collection.

### 1.2. Region Size Is Not Object Size Limit

A region is a heap management unit, not a hard cap on object size. Objects can be smaller than, equal to, or larger than a region. When an object crosses the humongous threshold, G1 uses one or more contiguous regions to hold it.

## 2. What Is a Humongous Object?

In G1, an object is considered humongous when its size is **greater than or equal to 50% of the region size**. Object size is measured by its heap footprint, including header and alignment padding, not solely the payload bytes declared by the programmer.

For example, if the region size is 4 MiB, the humongous threshold is:

```text
threshold = 0.5 * 4 MiB = 2 MiB
```

Objects with a footprint of 2 MiB or more fall into the humongous category. A `byte[]` with roughly a 2 MiB payload can exceed the threshold after adding object header and alignment; inspect actual footprint.

### 2.1. Object Types That Often Cause Humongous Pressure

- Large byte arrays holding entire files or request bodies.
- Large char arrays holding decoded text.
- Large object arrays or table-like data structures.
- Large buffers allocated for serialization, compression, or image processing.
- Snapshots, batches, or cache entries holding oversized payloads.
- Temporary copies created during encoding/decoding.

Not every large object in an application is necessarily humongous. Compare the object size against the running JVM's region size.

### 2.2. Why Is the Threshold Half a Region?

If an object takes at least half a region, the remainder of that region is difficult to use efficiently for other objects under standard allocation paths. G1 handles such objects via humongous regions to manage a large object as a dedicated allocation.

The 50% threshold is a G1 rule, not a universal rule across all collectors or JVMs.

## 3. Humongous Objects Use Contiguous Regions

Humongous objects are allocated directly into the old generation via a specialized path. G1 needs a contiguous run of regions large enough to hold the entire object:

- The first region is marked **Humongous Start**.
- Subsequent regions, if needed, are marked **Humongous Continuation**.
- An object can occupy a single region if its size lies between half a region and one full region.
- Objects larger than one region span multiple contiguous regions.

~~~mermaid
flowchart LR
    A["Humongous Start"] --> B["Humongous Continuation"]
    B --> C["Humongous Continuation"]
    C --> D["Unused tail at end of region"]
~~~

This diagram shows an object spanning three contiguous regions. The tail of the last region cannot be used for another object and becomes wasted capacity for that allocation.

### 3.1. Calculating Required Regions

For an object with footprint `S` and region size `R`, the number of required regions is approximately:

```text
N = ceil(S / R)
```

Example:

- Region size: 2 MiB.
- Object footprint: 5 MiB.
- Regions required: `ceil(5 / 2) = 3`.
- Reserved capacity: 6 MiB.
- Unused tail space: about 1 MiB.

This is an illustrative calculation; actual footprint and alignment may shift results slightly.

### 3.2. Example Objects Just Below and Above the Threshold

Assume region size is 4 MiB:

| Object Footprint | Relative to 2 MiB Threshold | Classification |
|---:|---|---|
| 1.5 MiB | Below 50% | Non-humongous |
| 1.9 MiB | Below 50% | Non-humongous |
| 2.1 MiB | Greater than or equal to 50% | Humongous |
| 3.8 MiB | Greater than or equal to 50% | Humongous |
| 5 MiB | Greater than or equal to 50% | Humongous, needs two regions |

A 2.1 MiB object needs only one 4 MiB region, yet is still classified as humongous. A 5 MiB object needs two contiguous regions.

## 4. Two Forms of Fragmentation to Distinguish

Region pressure comes from both internal and external fragmentation.

### 4.1. Internal Fragmentation

Internal fragmentation is leftover capacity inside regions already dedicated to a humongous object. For instance, a 5 MiB object needs three 2 MiB regions, reserving 6 MiB total; roughly the final 1 MiB cannot be used for another allocation in that run.

For an object just slightly over half a region, wasted space inside the region can approach half a region. When thousands of objects sit near the threshold, reserved capacity not holding payload can be substantial.

### 4.2. External Fragmentation

External fragmentation occurs when free regions exist, yet do not form a contiguous run long enough for the next object.

For example, suppose the heap has six free regions distributed as follows:

~~~text
Index:   0 1 2 3 4 5 6 7 8 9
State:   F H F F H F H F F H
~~~

There are six Free regions, yet the longest contiguous Free run is only two regions. An object requiring three contiguous regions may fail to allocate even though total free capacity is 12 MiB (assuming 2 MiB regions).

### 4.3. Total Free Heap Does Not Tell the Whole Allocation Story

The following two states have the exact same number of free regions but different allocation capability:

~~~text
State A: F F F F H H H H
State B: F H F H F H F H
~~~

If four contiguous regions are needed, State A can satisfy the request; State B lacks a sufficiently long run. Therefore, checking only heap-used percentage or total free heap is insufficient to conclude whether G1 can allocate a humongous object.

## 5. Impact of Humongous Allocation on G1

Humongous allocations place pressure on the old generation and region structure. Depending on heap state, they can:

- Consume multiple regions in a single allocation.
- Reduce Free region count and the availability of contiguous runs.
- Increase wasted capacity in the final region.
- Trigger or accelerate concurrent marking cycles when occupancy crosses the initiation threshold.
- Increase collection frequency or build pressure leading to Full GC if needed regions cannot be reclaimed.
- Cause unusual pauses or allocation latency while G1 tries to free enough space.

### 5.1. Humongous Allocation Can Trigger Concurrent Marking

G1 tracks occupancy and can start concurrent marking when heap occupancy reaches the initiating threshold (IHOP), including when humongous allocations push occupancy up quickly. With adaptive IHOP, the effective threshold may be adjusted by the JVM based on application behavior.

Concurrent marking helps identify which objects remain live in the old generation to prepare reclamation. It does not mean every humongous allocation immediately causes a Full GC or a massive pause.

### 5.2. When Enough Contiguous Regions Are Unavailable

If a long enough contiguous run of regions cannot be found, G1 may try to reclaim more regions via an appropriate collection. The outcome depends on live set, marking state, region layout, and JDK:

1. A collection may free regions holding dead objects.
2. Some JDKs/configurations can eagerly reclaim certain humongous objects determined to be unreachable during a young collection.
3. Concurrent marking and cleanup can reclaim additional old/humongous regions.
4. If the allocation still cannot be satisfied, the JVM may proceed to Full GC or report an allocation failure.

Do not rely on eager reclamation as a guarantee for every object or every version. Check logs and collector documentation for your exact JDK.

### 5.3. Humongous Objects and Evacuation

G1 prioritizes evacuation by region and pause target. Humongous regions are handled specially because a single object can span multiple regions; do not assume they are relocated like small objects in Eden/Survivor during every young/mixed pause.

G1 releases can improve how humongous objects are handled. When diagnosing a specific pause or Full GC, inspect GC logs from the running version rather than inferring solely from region names.

### 5.4. Dead Objects Are Not Necessarily Reclaimed Immediately

A humongous object no longer used by the application may remain unreclaimed until the collector determines it is unreachable and completes the appropriate reclamation mechanism. Setting a variable to `null` does not immediately return regions to Free.

If the object is still held by a static field, cache, queue, thread-local, or request context, it remains live and keeps occupying humongous regions.

## 6. Why Allocation Patterns Matter

Two applications with the same heap size and identical total allocated bytes can place very different pressure on G1:

- Application A creates many small objects, most dying in the young generation.
- Application B creates large arrays exceeding the humongous threshold, each occupying one or more old regions.

G1 handles small allocations using TLABs and young collections relatively efficiently. Humongous allocations bypass the normal Eden allocation path and require a contiguous sequence of regions in the old generation.

### 6.1. Patterns That Commonly Create Pressure

**Reading an entire file into a single array**

~~~java
byte[] content = Files.readAllBytes(path);
process(content);
~~~

If the file is large, `content` can become a humongous object. If many concurrent requests read files, many region runs are reserved simultaneously.

**Creating multiple copies**

~~~java
byte[] compressed = compress(content);
byte[] encoded = Base64.getEncoder().encode(compressed);
~~~

Each step can allocate another large array. While copies remain reachable together, live humongous footprint climbs sharply.

**Unbounded batch buffering**

~~~java
List<byte[]> batches = new ArrayList<>();
while (hasMoreData()) {
    batches.add(readNextLargeBatch());
}
~~~

If batches are large and held until the end of the job, old/humongous regions stay occupied for a long time.

### 6.2. Large Yet Short-Lived Objects

Short-lived objects can still create pressure because allocation demands contiguous regions at creation time. If the allocation rate is high, G1 must continuously find and reclaim suitable regions. This can keep GC running frequently even when most objects are dead after each cycle.

### 6.3. Large and Long-Lived Objects

Long-lived large objects hold humongous regions across many cycles. If many large objects have differing lifetimes, runs of regions are freed at different times, potentially creating a layout where allocating subsequent large objects is difficult.

## 7. Objects Containing References and Remembered Sets

A humongous object may be a primitive array like `byte[]`, or an array/object structure holding references like `Object[]`. Objects with references generate additional work tracking reference relationships across regions.

G1 uses remembered sets and card information to track certain cross-region references so collections avoid scanning the entire heap. For a large object holding many references, reference count and write patterns can increase remembered-set/card processing overhead.

Distinguish:

- Large primitive arrays mainly create capacity pressure and contiguous-region allocation demand.
- Large object arrays both occupy regions and can hold very many references requiring tracking.
- Object graphs keeping large arrays live can prevent humongous regions from being reclaimed.

Do not assume every humongous object creates identical remembered-set overhead. Field types, write patterns, and JDK/collector influence actual cost.

## 8. Reading GC Logs to Spot Humongous Pressure

GC logs are key evidence because they show region counts, collection phases, and allocation/GC timing. On JDK 9+, unified logging is configured via `-Xlog`.

### 8.1. Enabling GC and Heap Logging

Example:

~~~bash
java \
  -Xlog:gc*,gc+heap=debug:file=gc.log:time,uptime,level,tags \
  -jar service.jar
~~~

More detailed region logging can produce large outputs. Enable trace level only for short-term investigation after assessing disk capacity.

On JDK 8, typical syntax is:

~~~bash
java \
  -XX:+PrintGCDetails \
  -XX:+PrintGCTimeStamps \
  -Xloggc:gc.log \
  -jar service.jar
~~~

Logging options differ across JDKs and vendors. Verify flags on the actual runtime before using.

### 8.2. Finding Humongous Region Counts

In G1 GC logs, you may see lines such as:

~~~text
[gc,heap] GC(42) Humongous regions: 18->12
~~~

This is an illustrative example. It shows humongous regions dropping from 18 to 12 in the recorded collection. Do not read this count as an object count: a single object can span multiple regions.

Track:

- Humongous regions before/after collection.
- Old regions and Free regions.
- Heap occupancy and after-GC heap.
- Concurrent marking start/remark/cleanup.
- Allocation failures, evacuation failures, or Full GCs.
- Pause duration and time-consuming phases.

### 8.3. Region Counts and Free Capacity

Example summary log:

~~~text
[gc,heap] GC(42) Eden regions: 8->0(10)
[gc,heap] GC(42) Survivor regions: 1->2(2)
[gc,heap] GC(42) Old regions: 120->123
[gc,heap] GC(42) Humongous regions: 18->12
~~~

These numbers are illustrative. Watch trends across multiple collections. Humongous regions dropping after GC indicates regions were reclaimed; if they climb steadily without dropping after collections, investigate allocation and reachability.

### 8.4. Warning Signs to Watch

- Humongous region count grows rapidly under workload.
- Free regions shrink even though overall heap used has not reached max.
- Concurrent marking starts frequently due to rapidly rising occupancy.
- Allocation stalls or GC pauses coincide with bursts of large objects.
- Full GC appears after failed humongous allocations.
- After-GC heap rises over multiple cycles, suggesting growing live data.

A single isolated sign does not prove fragmentation. Combine region counts, allocation stacks, live set, and symptom timing.

## 9. Using jstat, jcmd, and JFR

Other tools supplement GC log evidence.

### 9.1. jstat

~~~bash
jstat -gcutil <pid> 1000 20
~~~

`jstat` helps track space utilization and GC counters over time. It does not directly reveal contiguous free region layout or which objects are humongous. Use it to spot trends, not as sole proof of fragmentation.

### 9.2. jcmd Heap Information

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> VM.flags
~~~

These commands display heap summary and JVM flags. Check `G1HeapRegionSize`, active collector, and related parameters. Command output depends on JDK; view available commands with:

~~~bash
jcmd <pid> help
~~~

### 9.3. Class Histogram

~~~bash
jcmd <pid> GC.class_histogram
~~~

A histogram helps identify classes with many instances or high shallow bytes, such as `byte[]`, `char[]`, or payload-holding classes. A histogram does not indicate whether individual arrays cross the humongous threshold without a size distribution; nor does it show what holds the arrays.

Some ways of taking a live histogram can trigger a GC or heap scan and impact pauses. Assess impact before running in production.

### 9.4. Java Flight Recorder

JFR can help pinpoint allocation stacks and correlate them with GC:

~~~bash
jcmd <pid> JFR.start name=g1-large-allocation settings=profile duration=120s filename=g1-large-allocation.jfr
~~~

In JMC, inspect:

- Allocation events/samples by class and stack.
- Object allocation outside TLAB if the recording includes that event.
- GC events, GC phases, and heap summaries.
- Thread execution samples around allocation bursts.
- Correlation among allocations, GC pauses, and request latency.

Allocation events may be sampled or thresholded. Not every recording captures every allocation; check settings and event coverage.

## 10. Heap Dumps and Object Graph Analysis

When you need to see which objects hold humongous allocations, a heap dump lets you analyze:

- Class histogram.
- Instance sizes.
- Dominator tree.
- Path to GC Roots.
- Reference chains from caches, static fields, queues, or thread-locals.

Example command to capture a heap dump:

~~~bash
jcmd <pid> GC.heap_dump /secure-diagnostics/g1-heap.hprof
~~~

Heap dumps can cause pauses, trigger Full GC depending on command/options/JDK, and produce very large files. Check command help, disk space, and operational windows before running.

### 10.1. Histograms Are Not Enough to Prove Humongous Objects

A histogram may show many `byte[]` instances with large total shallow bytes, yet does not reveal the size distribution of individual arrays. With 4 MiB regions, 1,024 arrays of 64 KiB and 32 arrays of 2 MiB both sum to roughly 64 MiB of payload; the 2 MiB arrays can cross the humongous threshold once headers/alignment are included, while the 64 KiB arrays do not. Thus, identical total bytes can produce drastically different region pressure.

To locate humongous objects, inspect individual instance sizes or allocation stacks/size distributions with appropriate tools. MAT can help inspect individual instance sizes and retention paths.

### 10.2. Shallow Size and Retained Size

- **Shallow size:** size of the object itself.
- **Retained size:** heap memory that would be freed if an object/dominator no longer retained dependent objects.

A large array with high shallow size may be a humongous object. If it is held by a cache or session, the retained graph can be much larger. Identify both object size and reachability paths to distinguish allocation bursts from retention.

### 10.3. Securing Heap Dumps

Heap dumps can contain payloads, tokens, sessions, personal data, and cache contents. Store them in restricted-access locations, encrypt in transit/at rest, enforce retention limits, and avoid broad sharing.

## 11. Workflow for Investigating Humongous Allocations

A repeatable workflow:

1. Confirm the JVM uses G1 and obtain the actual region size.
2. Identify timestamps of latency spikes, allocation stalls, or unusual GCs.
3. Enable/collect GC logs with appropriate heap/region details.
4. Track humongous regions, old regions, and free regions across multiple collections.
5. Use JFR to find classes and stacks performing large allocations.
6. Check object size distributions; a histogram is only a screening step.
7. If needed, capture a heap dump and find dominators/paths to GC roots.
8. Determine whether objects are short-lived or long-lived, single or many concurrent allocations.
9. Test design changes or region size adjustments in a representative environment.
10. Compare throughput, tail latency, GC pauses, allocation, and memory footprint.

### 11.1. Example: API Receiving Large Request Bodies

An API receives file uploads. Each request reads the entire body into a `byte[]`, makes a copy to compute a checksum, and puts the object into an async queue.

Suppose:

- Region size is 4 MiB.
- Each request creates a 6 MiB array.
- Each request creates another 6 MiB copy.
- 30 requests are processed concurrently.

Just two large arrays per request can hold roughly 360 MiB of payload, excluding object overhead and other buffers. Each array needs two 4 MiB regions; many concurrent allocations can spike humongous regions and reduce free contiguous runs.

Investigation steps:

- Do GC logs show humongous region counts spiking with upload bursts?
- Does JFR show allocation stacks from body buffering/checksum computation?
- How long does the queue retain the arrays?
- Do request timeouts leave payloads retained in the queue?
- After GC, does the humongous region count drop?

Design direction:

- Stream uploads to storage instead of holding entire bodies in heap.
- Compute checksums in chunks.
- Pass references to file/object storage instead of byte array copies.
- Bound concurrent uploads and queue capacity.
- Enforce request size limits.

### 11.2. Example: Caching Large Arrays

A cache stores many large `byte[]` values in a static map. The humongous region count rises and stays high even though GC keeps running.

This may be intentional retention or an unbounded cache. Check:

- Cache maximum size and eviction policy.
- Whether TTL actually deletes expired entries.
- Whether other references retain arrays after eviction.
- Whether the cache makes copies.
- Whether objects are shared concurrently across requests.

Increasing the heap only delays running out of space if the cache keeps growing without bounds.

## 12. Reducing Pressure by Changing Allocation Patterns

The most effective measure is usually reducing the count and lifetime of large objects.

### 12.1. Streaming Instead of Materializing Everything

Instead of:

~~~java
byte[] data = Files.readAllBytes(path);
process(data);
~~~

Read in chunks:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    byte[] buffer = new byte[64 * 1024];
    int count;
    while ((count = input.read(buffer)) >= 0) {
        process(buffer, count);
    }
}
~~~

This example uses a 64 KiB buffer, below the humongous threshold in many common G1 setups. Choose buffer size based on workload measurements rather than a fixed universal number.

### 12.2. Splitting Large Objects into Chunks

Replacing one very large array with smaller chunks can reduce demand for contiguous region runs:

~~~java
List<byte[]> chunks = new ArrayList<>();
while (hasMoreData()) {
    chunks.add(readChunk(64 * 1024));
}
~~~

Chunking reduces contiguous allocation size but does not automatically reduce total live bytes. Retaining all chunks in a long-lived collection still consumes total heap and enlarges the object graph. Combine with streaming, backpressure, and releasing chunks after processing.

### 12.3. Avoiding Unnecessary Copies

Operations like `clone()`, `Arrays.copyOf()`, `ByteArrayOutputStream.toByteArray()`, or encoding/decoding can allocate extra large arrays. Audit call paths to reduce:

- Temporary copies.
- Intermediate buffers.
- Repeated `String`/`byte[]` conversions.
- Multi-pass serialization.
- Holding both input and output simultaneously when unnecessary.

### 12.4. Bounding Concurrency and Backpressure

If one request creates two humongous arrays, reducing concurrent large requests lowers peak region pressure. Use bounded queues, semaphores, request size limits, and backpressure.

Lowering concurrency can lower peak throughput, so measure the trade-off rather than setting overly tight limits.

### 12.5. Pooling Can Help or Hurt

Pooling large buffers can cut allocation churn, yet pools keep buffers alive longer and increase old/humongous footprint. An unbounded pool can exhaust the heap.

If using a pool:

- Cap total bytes, not just item count.
- Enforce eviction and clear lifecycles.
- Never hand the same buffer to two concurrent consumers.
- Clear references on release.
- Measure retained heap and humongous regions before and after.

Do not add object pooling reflexively without an allocation profile.

## 13. Adjusting G1HeapRegionSize

Changing region size shifts the humongous threshold:

```text
threshold = 0.5 * regionSize
```

Example for an object footprint of 1.5 MiB:

| Region Size | Humongous Threshold | 1.5 MiB Object Classification |
|---:|---:|---|
| 2 MiB | 1 MiB | Humongous |
| 4 MiB | 2 MiB | Non-humongous |
| 8 MiB | 4 MiB | Non-humongous |

Increasing region size can move certain objects out of the humongous class. However, this is not a free optimization.

### 13.1. Potential Benefits

- Higher humongous threshold.
- Objects that previously needed humongous regions can be allocated normally.
- Very large objects may need fewer regions.
- Fewer total regions to manage in some workloads.

### 13.2. Costs and Trade-offs

- Total region count drops, making collection set granularity coarser.
- Small objects can waste more space per region depending on allocation patterns.
- Objects still exceeding the threshold remain humongous and may waste more tail space in the last region.
- Evacuation and pause behavior can change.
- Larger region size does not solve retained object graphs or excessive allocation bursts.

### 13.3. When Should You Try It?

Try increasing region size when:

- Many objects sit just above the current humongous threshold.
- Humongous region pressure is confirmed by logs/JFR.
- The workload has a relatively stable object size distribution.
- A benchmark/canary environment is available for comparison.

Do not raise region size simply because heap used is high. If objects are several times larger than region size or stay live in caches, raising region size may not address the root cause.

### 13.4. Test Configuration

~~~bash
java -XX:+UseG1GC -XX:G1HeapRegionSize=4m -Xms4g -Xmx4g -jar service.jar
~~~

This example sets a 4 MiB region size for testing. Choose values according to heap size, object distribution, and JDK documentation; do not copy directly into production.

## 14. Heap Size, Reserve, and Related Flags

### 14.1. Enlarging the Heap

Increasing `-Xmx` creates more regions and increases allocation headroom. However:

- It does not eliminate internal fragmentation.
- It does not guarantee contiguous region runs if layout stays fragmented.
- It may only delay issues if the live set grows unboundedly.
- It increases process memory footprint and risks exceeding container limits.
- It can increase GC times or heap management overhead.

When increasing heap, account for native memory, thread stacks, direct buffers, metaspace, and container limits.

### 14.2. G1ReservePercent

`-XX:G1ReservePercent` sets aside a fraction of the heap as reserve to support evacuation/to-space needs. It relates to keeping free regions for GC to move objects during collections.

Reserve is not a dedicated contiguous region pool guaranteeing every humongous allocation succeeds. Raising reserve reduces usable heap for the application and does not fix designs that allocate oversized objects.

### 14.3. InitiatingHeapOccupancyPercent and Adaptive IHOP

IHOP governs the occupancy threshold at which G1 begins concurrent marking. On builds supporting adaptive IHOP, the JVM dynamically adjusts the threshold based on heap behavior.

Adjusting IHOP can start marking earlier to reclaim old regions before space runs out, yet it does not create contiguous free runs if live objects occupy interleaved regions. Do not treat IHOP as a direct fix for every humongous allocation failure.

### 14.4. No Single Flag Fixes All Fragmentation

Region pressure depends simultaneously on:

- Object size distribution.
- Allocation rate.
- Object lifetime/live set.
- Region size.
- Free region layout.
- Marking/cleanup frequency and effectiveness.
- Concurrency and workload bursts.

Choosing flags before identifying the dominant driver often merely shifts symptoms.

## 15. Comparing G1 with Other Collectors

G1 is a region-based collector with a pause-time goal that handles humongous objects using contiguous regions. Other collectors use different strategies for large objects.

If a workload primarily allocates very large objects and has strict latency requirements, you can evaluate ZGC or Shenandoah depending on JDK/vendor. However:

- No collector eliminates the cost of allocating or copying large objects.
- Native memory, allocation rate, and live set still require control.
- Switching collectors affects throughput, CPU, memory footprint, and operations.
- Benchmarking on the exact workload and JDK is essential.

Do not switch collectors based on a single humongous regions line in a GC log.

## 16. Practical Scenario: Reading Region Pressure

Suppose a service uses G1 and latency rises during large batch processing. An investigation approach:

### Step 1: Confirm Runtime

~~~bash
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
~~~

Verify G1 is active, along with heap size and region size. Record JDK vendor/version and container memory limit.

### Step 2: Read GC Logs

Look for:

- Humongous regions before/after collection.
- Free/Old/Eden regions.
- Concurrent marking start and cleanup.
- Allocation failures or Full GCs.
- Pause durations and GC phases.

Place these timestamps alongside request latency and batch start/end times.

### Step 3: Find Allocation Stacks

Use JFR with appropriate settings. In JMC:

- Select the batch time range.
- Filter allocation events/samples.
- Group by class and stack.
- Identify methods allocating large arrays/buffers.
- Correlate with GC events in the same window.

### Step 4: Determine Lifetime

If objects die quickly, look for allocation bursts and ways to cut copies/concurrency. If objects live long, check caches/queues/static references and Path to GC Roots.

### Step 5: Choose Remediation

Prefer trying streaming/chunking, concurrency limits, copy reduction, or cache bounds. Only test region size/heap/GC flag changes after establishing a baseline.

### Step 6: Re-Measure

Compare:

- Peak and post-GC humongous regions.
- Free regions and allocation satisfaction.
- GC pause count/duration.
- Allocation rate and live set.
- p95/p99 latency.
- Throughput and process/container memory.

## 17. Evaluating Before and After Changes

A sound experiment keeps the workload equivalent and changes one variable at a time.

| Measurement Group | Before Change | After Change |
|---|---|---|
| Humongous regions | Peak, trend, post-GC | Peak and post-GC reduction |
| Region availability | Free regions and allocation failures | Free regions and signs of contiguous pressure |
| GC | Pauses, Full GC, concurrent cycles | Pauses and collection frequency |
| Allocation | Bytes/s, class, stack | Allocation rate and size distribution |
| Memory | After-GC heap, process RSS | Live set and native footprint |
| Service | Throughput, p95/p99, errors | Latency and error rate |

Do not look solely at a drop in humongous region count. If changing region size stops classifying objects as humongous yet raises total heap waste or worsens latency, that change is not necessarily an improvement.

## 18. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| Only objects larger than one region are humongous | The threshold starts at 50% of region size |
| Every object over 50% of a region needs multiple regions | Objects between half and one full region can still fit in one humongous region |
| Humongous regions count equals object count | A single object can span multiple regions |
| If total free heap is large, large allocations always succeed | A sufficiently long contiguous run of free regions is needed |
| Allocation failure with free heap remaining makes no sense | External fragmentation or insufficient contiguous region runs can cause it |
| Leftover tail space at the end of a region can be given to another object | That space is internal waste of the humongous allocation |
| Setting a variable to null frees regions immediately | GC must determine unreachability and reclaim on its cycle |
| All humongous objects are long-lived | Objects can die quickly yet still cause allocation pressure |
| All humongous objects are evacuated like Eden objects | Humongous regions receive special handling in G1 |
| Histograms identify exactly which objects are humongous | Individual instance sizes and region threshold are needed |
| Enlarging the heap always solves fragmentation | A larger heap may delay symptoms without fixing allocation/lifetime patterns |
| Raising `G1ReservePercent` builds contiguous runs for large objects | Reserve mainly supports evacuation/to-space, not guaranteed humongous allocation |
| Increasing region size is always better | Threshold rises, yet granularity coarsens and internal waste may increase |
| Pooling always reduces GC | Pools retain objects longer and can increase humongous footprint |
| One GC log line suffices to prove root cause | Trends, allocation stacks, live set, and workload correlation are needed |

## 19. Operations Checklist

- [ ] Confirm the active collector is G1.
- [ ] Record G1 region size and corresponding humongous threshold.
- [ ] Track humongous regions across multiple GCs, not a single snapshot.
- [ ] Correlate free regions, old occupancy, and concurrent marking.
- [ ] Align GC logs with request latency and workload.
- [ ] Use JFR to find allocation classes/stacks in the problem window.
- [ ] Distinguish short-lived objects from long-retained objects.
- [ ] Use heap dumps when dominators and Path to GC Roots are needed.
- [ ] Assess disk, pause impact, and sensitive data before taking a heap dump.
- [ ] Try streaming, chunking, fewer copies, and backpressure before deep flag tuning.
- [ ] Measure throughput, tail latency, heap, and native memory together.
- [ ] Change region size/GC flags only after baseline testing.

## Key Takeaways

In G1, an object with a footprint greater than or equal to half the region size is a humongous object. It is allocated via a dedicated path in the old generation and requires a contiguous sequence of regions large enough to hold it. One object may occupy one or multiple regions; the final region may have leftover space unusable for other allocations.

Internal fragmentation is unused space inside regions already dedicated to an object; external fragmentation is the situation where total free regions are sufficient, yet no sufficiently long contiguous run exists. Therefore, total heap used/free does not fully represent the ability to allocate humongous objects. Humongous allocations can raise old-region pressure, trigger concurrent marking, increase GC activity, and lead to allocation failures or Full GCs when suitable regions cannot be reclaimed.

Verify region size, read humongous-region counts in GC logs, use JFR to locate allocation stacks, and capture heap dumps when you need to know what retains objects. Prefer streaming, chunking, reducing copies, bounding concurrency, and bounding caches before changing GC flags. Raising region size increases the humongous threshold, yet also alters granularity and internal waste; all tuning must be measured on a representative workload across latency, throughput, live set, region pressure, and memory footprint.

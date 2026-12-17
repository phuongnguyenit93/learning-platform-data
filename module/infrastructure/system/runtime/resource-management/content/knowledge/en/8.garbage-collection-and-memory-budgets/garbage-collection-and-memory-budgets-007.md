# Identifying Promotion Pressure and Large Objects

## Objectives

A Java application can create objects very rapidly, yet not all objects live long. Temporary objects are normally reclaimed in the young area; objects surviving multiple collection cycles can be moved to the old area. When the proportion of long-lived objects rises, survivor space runs short of capacity, or the application allocates very large objects, the garbage collector (GC) must do extra work. Consequences can include long pauses, slow allocations, rapid old-generation growth, or Full GCs.

Within the runtime resource management module, heap control must align with allocation speed, object lifetimes, and memory limits. This lesson focuses on two common phenomena: **promotion pressure** (pressure from moving objects from the young area to the old area) and **large object allocation** (allocating large objects or arrays).

After this lesson, learners can:

- Describe object lifecycles in generational garbage collection.
- Recognize signs of premature promotion or high-rate promotion.
- Distinguish high allocation rate, high survival rate, promotion pressure, and old-generation leaks.
- Explain the impact of large objects, particularly humongous objects in G1 GC.
- Collect GC logs, jstat, JFR, and heap metrics to test hypotheses.
- Choose ways to reduce allocations, adjust data structures, or split data while preserving business correctness.

## 1. Object lifecycle in generational GC

Many HotSpot JVM garbage collectors use generational memory management. This approach rests on the observation that most allocated objects exist only briefly.

A general model includes:

- **Young generation**: where new objects are allocated, typically comprising Eden and one or more survivor spaces depending on the collector.
- **Survivor space**: where objects surviving a young collection are held for continued tracking.
- **Old generation**: where objects reside after surviving enough cycles or being moved to the old region per collector policy.

Overview diagram:

~~~text
Allocation
    |
    v
  Eden
    |
    | Young GC: surviving objects
    v
 Survivor spaces
    |
    | survives multiple GCs or survivor lacks space
    v
 Old generation
    |
    | objects no longer reachable
    v
 Reclaimed by appropriate collector
~~~

This is a conceptual model, not an identical physical layout across all collectors. G1 divides the heap into regions and assigns region purposes dynamically; other collectors may organize memory differently. Some collectors like ZGC have heap management and relocation mechanisms that differ substantially from the classic Eden/Survivor/Old diagram.

### Why are objects promoted?

An object can be moved to the old generation when:

1. It remains reachable across multiple young GC cycles and reaches the age threshold applied by the collector.
2. Survivor space lacks capacity for all surviving objects; the collector may lower the age threshold and promote objects earlier.
3. Certain large objects or allocations follow a collector-specific path.

The age threshold is typically linked to tenuring settings such as MaxTenuringThreshold, though you should not treat the configured value as an actual age every object is guaranteed to reach. Collectors can dynamically lower the threshold based on survivor occupancy and object survival behavior.

### Young GC does not mean all objects die

Young GC determines which objects in the young region remain reachable. Surviving objects stay in survivor spaces or get promoted. If the application creates many temporary objects and most die before the next young GC, young collection can be efficient. If many objects stay alive, the collector must copy or move them, update metadata, and potentially move them into the old generation.

Thus, two applications with the same allocation rate can generate different GC pressure if survival rates and object sizes differ.

## 2. What is promotion pressure?

**Promotion** is the process of moving surviving objects from the young area to the old area. **Promotion pressure** describes the volume of surviving objects transferred to the old generation and its impact on capacity, growth rate, and GC activity.

Promotion pressure can increase when:

- Many objects survive multiple young GCs.
- Objects are held in caches, sessions, queues, or collections longer than intended.
- Survivor spaces lack sufficient capacity for the surviving object set.
- Tenuring threshold drops, causing premature promotion.
- The application creates many intermediate objects while some are retained by callbacks, futures, thread locals, or caches.
- The old generation cannot reclaim objects at a matching pace because they remain reachable.

Promotion is not always a problem. Configuration objects, bounded caches, or long-lived business data getting promoted is normal behavior. Problems arise when promotion speed outpaces old-generation reclamation or drives up collection costs and pauses.

### Allocation rate and promotion rate differ

**Allocation rate** is the creation speed of new objects, normally measured in bytes/second. **Promotion rate** is the speed at which objects move to the old generation, also expressible in bytes/second. The two metrics are related yet not identical.

~~~text
Allocation rate:
  Total new object bytes allocated / time

Promotion rate:
  Total object bytes moved to old generation / time
~~~

Example:

| Workload | Allocation rate | Survival/promotion | Possible consequence |
| --- | --- | --- | --- |
| Creates many temporary objects that die quickly | High | Low | Frequent Young GC, yet old gen can stay stable |
| Creates few objects but retains them long-term | Low or moderate | High survival ratio | Old gen climbs gradually |
| Creates many objects and retains them long-term | High | High | Heavy promotion pressure, rapid old gen growth |
| Creates large objects per request | Can fluctuate sharply | Depends on lifetime and collector | Allocation pauses, humongous regions, or heap pressure |

Do not conclude promotion pressure solely from Young GC count. Inspect surviving object volume, object ages, old-generation occupancy, and reclamation pace.

## 3. Tenuring, survivor space, and premature promotion

After a young GC, surviving objects may enter survivor space. The collector tracks object ages or equivalent metadata to decide when to promote.

### Tenuring threshold

The tenuring threshold is the age limit used in promotion decisions. On HotSpot, options include:

~~~text
-XX:MaxTenuringThreshold=<n>
~~~

This sets the maximum cap on the age threshold in collectors supporting that policy. The effective threshold may be lower because the collector adjusts it to keep survivor space within desired limits.

Do not raise MaxTenuringThreshold solely to delay promotion. If survivor space is too small, objects can still be promoted early; if objects are genuinely long-lived, keeping them in the young area longer increases copying cost and young collection work.

### Survivor space overflow

If objects surviving young GC exceed usable survivor capacity, the collector must handle the overflow differently. Some objects can be promoted prematurely. This causes the old generation to grow even though objects have not reached the configured age threshold.

Signs to watch for:

- Effective tenuring threshold drops below the configured maximum.
- Age tables show large surviving byte counts at low ages.
- Old generation climbs right after young collections.
- Promotion rate rises while the workload holds many transient objects.

Not every collector publishes identical survivor or age table details. Read logs according to your actual collector and JDK.

### Objects living long due to unintended references

A request object meant to live only milliseconds can be held long-term by:

- Unbounded caches or ineffective eviction.
- Static collections storing data keyed by unique values.
- Unremoved ThreadLocals on reused thread pools.
- Unregistered listeners or callbacks.
- Futures/tasks retained in queues even after expiration.
- Unclosed sessions or subscriptions.
- Large objects retained by logging contexts or diagnostic buffers.

In these cases, tuning GC will not fix the root cause. Trace the reference path keeping the object alive and fix lifecycles, bounds, or cleanup policies.

## 4. Signs of promotion pressure

No single metric suffices to diagnose promotion pressure. Combine GC logs, heap occupancy, allocation rate, object ages, and application behavior.

| Sign | Possible meaning | What to verify |
| --- | --- | --- |
| Old generation grows after multiple young GCs | Many surviving objects are promoted | Age tables, survivor occupancy, and promotion rate |
| Low effective tenuring threshold | Survivor space may be under pressure | Survivor capacity and object age distribution |
| Frequent Young GCs, each copying many objects | High survival rate or large young object set | Allocation rate and object lifetimes |
| Old gen keeps growing after load ends | Objects may still be retained or lack an appropriate collection cycle | Heap dumps, GC cycles, and retained set |
| Frequent mixed/old collections or rising pauses | Old regions need heavy reclamation or heap nears limit | Live data, marking, reclaimable regions, and GC logs |
| Promotion failure or allocation failure | Collector cannot satisfy allocation/evacuation demand | Heap headroom, fragmentation, object sizes, and collector type |

With G1, young collections and mixed collections manage regions in collector-specific ways. A mixed collection can collect selected old regions after marking; it is not simply a full scan of the entire old generation. With other collectors, terminology and collection cycles differ.

### Distinguishing promotion pressure from memory leaks

Promotion pressure is the stress arising when many surviving objects move to the old area. A memory leak is a state where unneeded objects remain reachable and continue being held.

A workload can exhibit promotion pressure without a leak: objects are legitimately held longer by business logic and eventually freed. Conversely, a leak can grow slowly without causing immediate pauses.

Check:

1. Does old gen stabilize after the workload finishes?
2. Do caches, queues, or sessions remain within design bounds?
3. Does the retained set of large objects grow across snapshots?
4. Is there a group of unneeded objects still reachable from roots?
5. After data expires, are objects removed from collections or reference owners?

## 5. Large objects

Large objects alter allocation and reclamation dynamics. A byte array of tens of MB can be created in one operation, yet it spikes heap occupancy abruptly and can cause pauses or allocation failures if no suitable space remains.

Common sources of large objects:

- Reading an entire file or HTTP response into a byte array.
- Parsing a huge payload into a complete in-memory object graph.
- Serializing an entire result into a single buffer before sending.
- Compressing or decompressing full contents in memory.
- Generating large images, documents, reports, or data copies.
- Collections with huge capacities or holding vast child objects.
- Off-heap direct or native buffer allocations.

### Shallow size and data size

For primitive arrays like `byte[]`, data sits directly inside the array's element region, so the array's shallow size is close to data size plus header and padding. For `Object[]`, the element region holds references; referenced objects live separately and must be added if measuring the full graph.

For example, a `byte[]` holding a 40 MB payload occupies roughly 40 MB of heap plus array overhead. An `Object[]` of 1 million elements holds only 1 million references; the referenced objects can make the total graph far larger.

Do not estimate real footprint purely from business payload byte counts. Account for copies, intermediate buffers, encodings, and object wrappers.

## 6. Humongous objects in G1 GC

G1 divides the heap into regions. In G1, an object whose size is greater than or equal to half a region size is treated as a **humongous object**. Such objects are allocated across contiguous humongous regions rather than through the normal Eden allocation path.

Conceptual illustration:

~~~text
G1 heap consisting of regions:

+------+ +------+ +------+ +------+ +------+
| Eden | | Eden | | Old  | |Free  | |Free  |
+------+ +------+ +------+ +------+ +------+

A large object needs multiple contiguous regions:

+-----------+-----------+-----------+
| Humongous | Humongous | Humongous |
+-----------+-----------+-----------+
~~~

Region size is chosen or configured by the JVM; do not assume a fixed value. The humongous threshold equals half the active G1 region size.

### Why do humongous allocations warrant attention?

- Objects can occupy multiple contiguous regions and shrink free regions available for other allocations.
- Allocations can trigger premature collections if suitable regions cannot be found.
- Contiguous regions needed can become hard to find when the heap fragments.
- Long-lived large objects can pin many regions in the old generation.
- Short-lived large objects can still drive up allocation pressure and reclamation work.

In G1, humongous objects follow a distinct management path and are generally treated as belonging to the old generation. Reclamation depends on GC cycles and detecting when the object is no longer live. Details may vary by JDK version.

### Humongous does not mean leak

A temporary 80 MB file processed and released can cause humongous allocations without being a leak. Conversely, a cache storing many 5 MB byte arrays can create a large retained heap even though no single array crosses G1's humongous threshold.

Therefore, inspect both individual object sizes and total counts of large objects:

- Histograms reveal array classes and instance counts.
- Heap dumps show specific objects and reference paths.
- GC logs identify humongous allocations/reclamations if logged by the collector.
- JFR can provide allocation samples and GC events.

## 7. Distinguishing large objects from high allocation volume

One huge object can be allocated at once. A vast stream of small objects can create a very high aggregate allocation rate. Both scenarios create different pressures.

| Workload pattern | Example | Signs |
| --- | --- | --- |
| One very large object | `byte[]` holding an entire file | Allocation spikes, humongous allocation in G1 if over threshold |
| Many small objects | DTOs, Strings, map entries per record | High allocation rate, frequent Young GCs |
| Many long-lived objects | Cache entries or sessions | Promotion and old gen growth |
| Multiple copies of the same payload | `String`, `byte[]`, compressed buffer, ciphertext | High peak heap because data exists in multiple forms simultaneously |
| Large reused buffers | `DirectByteBuffer` or pooled buffers | Heap may stay stable while native/off-heap usage climbs |

A request processing a 50 MB file may simultaneously retain:

~~~text
Input byte[]
  -> decoded String
  -> parsed object graph
  -> serialized byte[]
  -> compressed byte[]
  -> encrypted byte[]
~~~

If each step allocates a new copy while previous steps remain unfreed, peak memory can reach multiples of the original file size. This is why intermediate buffer allocations and lifetimes must be measured, not only payload size.

## 8. Collecting GC logs to observe promotion

On JDK 9 and later, unified logging provides options to record GC logs. For example:

~~~bash
java -Xlog:gc*,gc+age=trace:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

This option records detailed GC info and object age details. Log files can grow quickly; configure rotation or retention caps suited to the environment.

Information to look for:

- Young GCs and pause durations.
- Heap capacity before/after collection.
- Eden and survivor occupancy.
- Age tables or tenuring thresholds if reported by the collector.
- Promotion or old-generation growth.
- Mixed GCs, Full GCs, and trigger reasons.
- Humongous allocations/reclamations if logged by G1.

An age table entry can show surviving bytes at each age and the active tenuring threshold. Exact layout depends on collector and JDK version. Read consecutive cycles to spot trends rather than concluding from a single log line.

### JDK 8

JDK 8 typically uses legacy GC logging flags, such as:

~~~bash
java -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintTenuringDistribution -Xloggc:gc.log -jar app.jar
~~~

Flag names and availability can vary by distribution. Do not apply modern JDK unified logging syntax directly to JDK 8. Verify against documentation for the deployed JVM.

### Reading trends

Hypothetical example:

| Cycle | Eden before GC | Survivor after GC | Old gen after GC |
| --- | ---: | ---: | ---: |
| 1 | 300 MB | 40 MB | 500 MB |
| 2 | 300 MB | 55 MB | 560 MB |
| 3 | 300 MB | 60 MB | 630 MB |
| 4 | 300 MB | 62 MB | 700 MB |

If old gen grows after each cycle under equivalent load and conditions, inspect surviving objects and promotion. The table is an illustrative example; pull actual metrics from logs and metrics of the running collector.

If old gen climbs and then plateaus, that may reflect cache warming or objects with intentionally long lifetimes. If old gen continues climbing after load drops without returning to baseline, check for retained objects and leaks.

## 9. Using jstat, jcmd, and JFR

### jstat

The `jstat` command can observe GC statistics periodically:

~~~bash
jstat -gcutil <pid> 1000
~~~

This samples every 1,000 ms. Typical columns include Eden, survivor, and old generation utilization percentages, young/full GC counts, and cumulative GC times. Column names and exact meanings can differ across JDK versions.

You can inspect young area statistics in more detail:

~~~bash
jstat -gcnew <pid> 1000
~~~

`jstat` is useful for watching runtime trends, though it does not identify which objects hold memory. Pair it with GC logs and heap dumps when tracing root causes.

### jcmd

Check heap information:

~~~bash
jcmd <pid> GC.heap_info
~~~

Inspect active JVM flags:

~~~bash
jcmd <pid> VM.flags
~~~

Capture a per-class histogram:

~~~bash
jcmd <pid> GC.class_histogram
~~~

Histograms reveal classes with high instance counts or shallow bytes. They do not report individual retained sizes and do not replace heap dumps.

Note: `GC.class_histogram` carries high impact and, depending on JDK/invocation, may trigger a Full GC to count only live objects. This can cause noticeable pauses. Run `jcmd <pid> help GC.class_histogram` on the target JDK, weigh collection timing, and avoid repeating it in production without assessing impact.

### JFR

JFR can record GC events, heap summaries, and allocation samples. Useful events:

| Event | Purpose |
| --- | --- |
| jdk.GarbageCollection | Details of each GC cycle |
| jdk.GCHeapSummary | Heap summary before/after GC phases |
| jdk.ObjectAllocationSample | Allocation samples and associated stacks, if supported/enabled |
| jdk.ObjectAllocationInNewTLAB | Allocations tied to new TLAB allocation, if enabled |
| jdk.ObjectAllocationOutsideTLAB | Allocations outside TLAB, if enabled |

Allocation events differ in thresholds, sampling, and overhead. Do not treat standard JFR recordings as an exact count of every allocation. Pick appropriate settings, inspect actual events, and weigh overhead before capturing in production.

Example recording a short window:

~~~bash
jcmd <pid> JFR.start name=HeapPressure settings=profile duration=60s filename=heap-pressure.jfr
~~~

Open the file in Java Mission Control to examine GC pauses, allocation samples, and stack traces. Correlate against timestamps when old gen climbed or humongous allocations appeared in GC logs.

## 10. Finding large objects with histograms and heap dumps

When suspecting large objects or long-retained data, you can start with a class histogram:

~~~bash
jcmd <pid> GC.class_histogram
~~~

Look for classes commonly associated with large data:

- `byte[]`
- `char[]`
- `int[]` or `long[]`
- `Object[]`
- `String`
- Collections such as `ArrayList`, `HashMap`, `ConcurrentHashMap`
- Buffers and library-created wrappers

The histogram shows total shallow bytes per class and instance counts. A million small byte arrays can add up to huge volume; a handful of giant arrays can also consume massive heap. Inspect both counts and total bytes.

To find what is holding specific objects, generate a heap dump:

~~~bash
jcmd <pid> GC.heap_dump /path/to/heap.hprof
~~~

The path is an example; choose a location with ample disk space and write permissions. Heap dumps can cause significant pauses and contain sensitive data like tokens, request bodies, or personal details. Store and share them in compliance with organizational security policies.

Open the heap dump in Eclipse Memory Analyzer (MAT):

1. Inspect the Histogram and filter for large arrays or collections.
2. Open the Dominator Tree and sort by Retained Heap.
3. Select large objects or collections holding substantial data.
4. Use Paths to GC Roots to trace the retaining reference chain.
5. Check whether the object is still needed per business lifecycle.
6. Compare heap dumps captured after equivalent load cycles.

If large byte arrays are held by an active request, that may be temporary demand. If many arrays remain in caches or queues after requests complete, inspect bounds and eviction.

## 11. Strategies to reduce promotion pressure

The goal is not preventing every object from ever being promoted. The goal is matching object lifetimes to actual needs and avoiding unintended retention.

### Reduce unnecessary surviving objects

- Clear references to request data once processing finishes.
- Remove ThreadLocals in `finally` blocks when threads are reused.
- Unregister listeners and callbacks when sessions or components end.
- Bound caches by entry count, byte capacity, or TTL.
- Use bounded queues with rejection/backpressure when full.
- Cancel expired tasks and ensure tasks release data on completion.

### Reduce intermediate allocations

- Avoid copying Strings and byte arrays when APIs can process directly from streams or buffers.
- Parse using streaming when the full object graph is unnecessary.
- Create only needed DTOs or collections.
- Avoid unnecessary boxing/unboxing or wrapper creation on hot paths when profiling confirms meaningful cost.
- Avoid converting data across multiple representations when one representation suffices.

### Control concurrency

If each request retains 20 MB during parsing and 100 requests run concurrently, temporary memory can reach around 2 GB before counting overhead and other objects. Lowering concurrent request execution or applying backpressure can cut peak memory and survivor pressure.

Bound by bytes or work weight when request sizes vary. Capping request count alone is insufficient if one request can be hundreds of times larger than another.

### Do not overuse object pooling

Object pooling can reduce allocations for expensive-to-create objects, yet it also extends lifetimes and retains objects inside the pool. For small objects, pool management and contention can cost more than allocation.

Use pools only when profiling proves a clear gain. Pools need bounded sizes, state-reset policies, and safeguards preventing borrowed objects from being used after return.

## 12. Strategies for handling large objects

### Stream instead of reading all at once

Instead of loading an entire file into a byte array, process in chunks:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public class FileProcessor {
    public void process(Path path) throws IOException {
        try (InputStream input = Files.newInputStream(path)) {
            byte[] buffer = new byte[64 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) {
                processChunk(buffer, count);
            }
        }
    }

    private void processChunk(byte[] buffer, int length) {
        // Process the data slice within this read.
    }
}
~~~

A 64 KiB buffer is an illustrative value, not an optimal size for every workload. Pick chunk size based on benchmarks, throughput, copy counts, and library requirements. If `processChunk` retains a reference to `buffer`, do not reuse the buffer for the next chunk until the consumer finishes.

### Enforce size limits

- Limit request body and file sizes before reading in full.
- Limit decompressed output size.
- Limit record counts and parsed nesting depth.
- Set deadlines and concurrency caps for heavy tasks.
- Reject oversized payloads early against published limits.

Checking `Content-Length` is insufficient if data can be compressed or chunked-streamed. Count actual bytes while reading.

### Partition data structures

For large reports or queries, you can:

- Paginate results.
- Use cursors or streaming result sets.
- Write results to files or object storage incrementally.
- Process bounded-size batches.
- Release each data slice after writing or sending.

Ensure partitioning does not alter ordering, integrity, or transactional semantics. If business logic needs a consistent snapshot, use an appropriate snapshot or transaction mechanism rather than holding the full result on the heap indiscriminately.

### G1 region size and humongous threshold

Inspect G1-related JVM flags with:

~~~bash
jcmd <pid> VM.flags
~~~

The `G1HeapRegionSize` option can reveal or configure region size. Changing region size shifts the humongous threshold accordingly, yet it does not by itself shrink total object bytes or allocation rate.

Do not raise region size solely to stop objects from being classified as humongous without measuring impact. Larger regions can alter reclamation granularity, waste, and heap behavior. First reduce copies, partition data, or adjust lifetimes where appropriate.

## 13. Interpreting results and choosing actions

| Observed result | Priority hypothesis | Verification action |
| --- | --- | --- |
| High allocation rate, stable old gen, frequent Young GC | Many temporary objects | Profile allocations and cut intermediate objects if cost is significant |
| Old gen grows after every young GC, low age threshold | Survivor pressure and premature promotion | Inspect age tables, survivor occupancy, and allocation stacks |
| Old gen grows across cycles and stays high after load | Long-lived objects or leak | Heap dump, dominator tree, and Paths to GC Roots |
| G1 logs show frequent humongous allocations | Many arrays/objects exceeding region threshold | Identify classes, sizes, lifetimes, and counts of large objects |
| Heap has free space yet large allocation fails | Possible lack of contiguous regions or collector-specific issue | Inspect G1 regions, humongous regions, and allocation failure logs |
| Heap stable while container memory grows | Off-heap/native or memory mappings | Check direct buffers, NMT, thread stacks, and RSS |
| Long pauses alongside large surviving object volume | Copying/scanning/reclaiming takes time | Correlate GC phases, live data, and object graphs |

Do not alter heap size, collector, or tenuring threshold based on a single symptom. First confirm whether the issue stems from allocation rate, survival rate, large objects, retained objects, or container limits.

## 14. Investigation example: promotion pressure

An API processes batches of 5,000 records. Each record is parsed into a DTO and added to an `ArrayList`, then the batch is sent to another service. During processing, the old generation grows and Young GCs run frequently.

Investigation workflow:

1. Use GC logs to check whether old gen climbs right after young collections.
2. Inspect age tables to see which ages hold surviving objects.
3. Use JFR allocation samples to locate stacks creating DTOs, Strings, and collection entries.
4. Use a heap histogram or heap dump to measure how many objects the batch list retains.
5. Check whether the batch list stays held in a queue, future, or retry registry after sending.
6. Re-measure after reducing batch size or switching to streaming.

If the batch list is freed after sending and old gen returns to baseline, the issue may be peak survivor pressure from oversized batches. If batches remain in an unbounded retry queue, fix the lifecycle and bound the queue.

## 15. Investigation example: humongous allocation

A service receives large files and loads full contents into byte arrays. G1 GC logs show frequent humongous allocations and rising pauses when multiple uploads run concurrently.

Investigation workflow:

1. Record file sizes, concurrency, and duration per upload.
2. Check G1 region size and the humongous threshold of the running JVM.
3. Use JFR allocation samples or histograms to identify `byte[]` and the allocating stack traces.
4. Inspect code to see whether input arrays, decoded contents, and output buffers coexist simultaneously.
5. Test chunked streaming with upload caps and bounded concurrency.
6. Compare peak heap, humongous regions, pause times, and throughput.

If streaming cuts peak heap and humongous allocations while preserving output correctness, that confirms loading full files into memory was the cause. If humongous objects persist, inspect other buffers inside libraries or frameworks.

## 16. Checklist for spotting promotion pressure and large objects

- [ ] Recorded allocation rate and promotion/old-generation growth.
- [ ] Inspected Young GC, survivor occupancy, and age/tenuring details.
- [ ] Distinguished normal promotion from unintentionally retained objects.
- [ ] Audited caches, queues, ThreadLocals, callbacks, and task lifecycles.
- [ ] Identified classes and sizes of large objects/arrays.
- [ ] If using G1, checked region size and humongous allocations.
- [ ] Read GC logs across the same timeframe as traffic and latency.
- [ ] Used `jstat` or equivalent metrics to observe trends.
- [ ] Used JFR allocation/GC events or an appropriate profiler when needing object creation stacks.
- [ ] Used heap dumps and MAT when locating retained sets and GC roots.
- [ ] Bounded payloads, decompressed outputs, batch sizes, and concurrency.
- [ ] Evaluated streaming/chunking to cut peak memory.
- [ ] Checked off-heap and container memory when heap fails to explain RSS.
- [ ] Re-benchmarked under equivalent workloads after changes.

Promotion pressure reflects surviving objects shifting into the old generation; large objects introduce distinct allocation and collection pressures, notably humongous allocations in G1. Combining GC logs, JFR, jstat, histograms, and heap dumps separates temporary objects, legitimate long-lived data, and unintentionally retained data. Effective remediation usually starts with lifetimes, data sizes, copy counts, and task concurrency.
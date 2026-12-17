# Serial GC and Characteristics of Single-Threaded Collection

Serial GC is a HotSpot garbage collector that performs collection work using one GC worker at a time. When a collection cycle needs to process the heap, the relevant application threads must pause so the collector can work. In the young generation, Serial GC typically uses a copying algorithm to move surviving objects to a Survivor space or promote them to the Old Generation. When collecting the old generation or the whole heap, the collector marks live objects and compacts them to reduce fragmentation.

Its single-threaded nature gives Serial GC a compact execution model with minimal worker coordination overhead and a relatively small runtime footprint. In return, GC work is not parallelized across multiple cores. When the heap is large, the allocation rate is high, or the number of live objects is substantial, a single GC worker may take significant time to finish collection, increasing pauses and reducing application throughput.

Serial GC suits certain small applications, light workloads, CPU-constrained environments, or situations where a simple footprint matters more than GC scalability. Deciding whether to use it requires measuring pause durations, collection frequency, allocation rate, live set, CPU, and application latency rather than relying solely on collector name or heap size.

This lesson explains how Serial GC organizes generations, how a single-threaded collection task processes objects, why collections are stop-the-world, how to read GC logs, and how to determine whether Serial GC fits a workload.

## Learning Objectives

After this lesson, you will be able to:

1. Explain Serial GC and what it means to collect with one GC worker.
2. Distinguish application thread count from GC thread count.
3. Describe the generational heap structure and the roles of Eden, Survivor, and Old Generation.
4. Explain how young collection copies surviving objects and promotes objects.
5. Describe the mark-compact process in old/full collection at a conceptual level.
6. Explain stop-the-world pauses and their impact on latency.
7. Identify factors that make Serial GC pauses long or collections frequent.
8. Enable and read GC logs to evaluate young GC, full GC, heap occupancy, and pause duration.
9. Use JFR, jcmd, jstat, and heap metrics to supplement investigation data.
10. Select suitable workloads or recognize when to evaluate another collector.

## 1. What Is Serial GC?

### 1.1. A Single Collector Worker Performs Collection Work

Serial GC is a single-threaded collector in HotSpot. GC work is performed by one GC worker instead of being split across multiple parallel workers as in parallel collectors.

The application can still create many application threads. The word "Serial" describes how the collector performs collection work; it does not mean the Java program is limited to running on one thread.

During Serial GC stop-the-world phases, the relevant application threads pause while the GC worker processes the collection. Once the collection finishes, the JVM resumes application threads.

~~~text
Application threads:  RUNNING ---- STOPPED ---------------- RUNNING
                                      |
                                      v
GC worker:                         COLLECT
                                 (one worker)
~~~

### 1.2. Why Have a Single-Threaded Collector?

A parallel collector must create and coordinate multiple workers, partition work regions, synchronize results, and merge state. That overhead may not pay off for small heaps or low-allocation workloads.

Serial GC reduces worker coordination complexity. On machines with limited CPU or applications not needing high throughput, this simpler model can yield predictable behavior and a small footprint.

However, if the volume of data to process increases, one worker must handle the entire workload alone. Collection time can therefore grow with the amount of work and single-core processing speed.

### 1.3. Serial GC Is Still a Generational Garbage Collector

In HotSpot's generational layout, Serial GC organizes the heap into areas for short-lived and long-lived objects:

- **Young Generation:** where most new objects are allocated.
- **Old Generation:** where long-lived or promoted objects reside.
- **Eden:** the region in the young generation where new objects are allocated.
- **Survivor spaces:** regions holding objects that survive young collections.

Generational partitioning relies on the observation that many objects have short lifetimes. Collecting the young area frequently can reclaim most dead objects without scanning the entire heap every time.

Exact region sizes and promotion policies depend on the JVM, heap sizing, object allocation patterns, and runtime version.

### 1.4. Serial GC and Serial Old

In HotSpot, `-XX:+UseSerialGC` typically selects the combination of the Serial collector for the young generation and the serial collector for the old generation. The name "Serial Old" is commonly used to refer to the single-threaded collector for the old generation, using a mark-compact algorithm.

Collector names in logs and formatting can vary across JDKs. Always read the exact details from the JVM version you are running.

## 2. Serial GC's Place in JVM Architecture

### 2.1. Allocation and Collection

When the application creates objects, the JVM allocates memory for them on the heap. In HotSpot, many small allocations can use thread-local allocation buffers (TLABs) to reduce contention among application threads.

When the allocation space no longer has enough room, the JVM may need a collection to reclaim memory from unreachable objects. With Serial GC, the corresponding collection task is executed by a single GC worker during an application pause.

~~~text
Application thread
       |
       v
Create object -> allocate in Eden/TLAB
       |
       v
Allocation area no longer has enough space
       |
       v
Request young collection
       |
       v
Serial GC worker collects
       |
       v
Application threads resume
~~~

Not every allocation leads to a GC. A TLAB can be refilled, the heap may still have free space, or the collector may wait until the appropriate collection condition is met.

### 2.2. GC Roots and Reachability

The collector does not decide whether an object is live or dead based solely on its age or how recently it was used. It starts from GC roots and follows references to determine reachable objects.

Roots can include:

- References held in thread stack frames.
- Static fields and class state.
- JNI global/local handles and related runtime roots.
- References identified by the JVM as roots in the current execution state.

Objects no longer reachable from roots can be reclaimed. Objects still reachable must be retained, copied, or moved depending on the algorithm and collection type.

### 2.3. Why Must the Application Stop?

Serial GC uses stop-the-world phases. When the collector needs to move objects, update references, or modify heap structures, the JVM must ensure application threads do not concurrently alter the relevant references or heap state.

Therefore, application threads are stopped during collection. The GC worker can traverse the object graph, copy live objects, or mark and compact the heap without synchronizing with application threads mutating the heap.

This is why pause time is an important metric when evaluating Serial GC.

## 3. Young Generation and Young Collection

### 3.1. Eden and Survivor

In HotSpot's common generational model, new objects are typically allocated in Eden. When Eden runs out of space, the JVM may perform a young collection.

Live objects in Eden and the active Survivor space are copied to the other Survivor space or promoted to the Old Generation when appropriate.

~~~text
Before young collection

Young Generation
+----------------------+----------------+----------------+
| Eden                 | Survivor From  | Survivor To    |
| new objects          | live objects   | destination    |
+----------------------+----------------+----------------+

After young collection

+----------------------+----------------+----------------+
| Eden: reused         | Survivor From  | Survivor To    |
|                      | old source     | new live objs  |
+----------------------+----------------+----------------+
~~~

This diagram illustrates the concept; region layout, survivor selection, and copying details depend on the implementation.

### 3.2. Conceptual Steps of a Young Collection

A Serial GC young collection can be understood through these steps:

1. The JVM requests the necessary application threads to stop.
2. The collector identifies roots and references pointing to objects in the young generation.
3. Live objects are copied out of Eden and the source Survivor space.
4. Objects that reach an appropriate age or cannot fit in the survivor space may be promoted to the Old Generation.
5. Eden and the previous source Survivor region are reclaimed according to the post-collection state.
6. The JVM ends the pause and resumes application threads.

This is a conceptual description of the algorithm. Exact processing order and promotion decisions depend on HotSpot.

### 3.3. Why Copying Suits Short-Lived Objects

If most objects in Eden are already dead when collection occurs, the collector only needs to copy the small surviving fraction. Source regions can be reused once live objects have been moved out.

Cost depends heavily on the count and size of surviving objects, the volume of references to scan, and promotion activity. If the survival rate is high, the collector must copy more data and may have to promote many objects.

### 3.4. Object Age and Promotion

Objects that survive multiple young collections can have their age incremented and be promoted to the Old Generation when they reach an age threshold or when survivor space is insufficient.

Promotion does not have a single fixed age threshold across all applications. HotSpot can adjust the threshold based on survivor space conditions and collector policy.

If promotion happens heavily, the Old Generation can fill up quickly and trigger more frequent old-generation collections.

### 3.5. Allocation Rate and Young GC Frequency

Allocation rate is the speed at which the application creates objects, typically measured in bytes per second. When the allocation rate is high, Eden fills quickly and young collections can occur frequently.

Frequent young GC is not necessarily a problem if each collection is very short and the application still meets its SLA. Examine total pause time, pause distribution, allocation rate, object survival, and throughput.

## 4. Old Generation and Mark-Compact

### 4.1. Why Collect the Old Generation?

The Old Generation holds long-lived objects or objects promoted from the young generation. As this area fills up, the JVM may need a broader collection.

In Serial GC, old/full collection conceptually uses a mark-compact algorithm:

1. Mark: identify reachable objects.
2. Compute/prepare: determine new locations or information needed for compaction.
3. Compact: move live objects to compact heap regions and reduce fragmentation.
4. Update references: ensure references point to the appropriate new locations.

Phase details and implementation vary by HotSpot version.

### 4.2. Mark

The collector starts from GC roots and marks reachable objects. Unmarked objects are candidates for reclamation.

Marking requires traversing the object graph. If there are many live objects and references, marking work can be substantial.

### 4.3. Compact

After identifying live objects, the collector arranges them to form more contiguous memory regions. Compaction reduces fragmentation and creates space for subsequent allocations.

Moving objects requires updating relevant references. Because Serial GC performs this work during a stop-the-world phase, it can change object addresses without coordinating with concurrently accessing application threads.

### 4.4. Why Is Full GC Usually More Time-Consuming Than Young GC?

A full/old collection may have to process a larger heap scope, scan more objects and references, and mark then compact regions containing live objects. When the live set is large, the volume of data to traverse and move increases.

However, do not conclude that every full GC always takes longer than every young GC. Actual timing depends on heap, live set, allocation patterns, collection cause, and machine state.

### 4.5. Full GC and Promotion Failure

If a young collection cannot promote live objects into the Old Generation due to lack of space, the JVM may need a broader collection to free up room. If collection cannot reclaim enough capacity for subsequent allocation or promotion, the application may encounter an allocation error such as `OutOfMemoryError`.

Distinguish full GC caused by allocation pressure from explicit GC or other runtime causes. Read logs to identify the exact reason.

## 5. Characteristics of Single-Threaded Collection

### 5.1. One Worker Processes the Collection

In Serial GC, the main GC work of a collection is performed sequentially by one GC worker. Multiple GC workers do not split heap scanning/copying/compaction in parallel as in a parallel collector.

This makes the execution model simpler, but completion time depends on the processing capability of a single worker and the amount of work required.

### 5.2. Low Coordination Overhead

Because it does not need to divide work across multiple workers, Serial GC avoids several overheads:

- Creating or waking multiple GC workers.
- Partitioning regions/tasks among workers.
- Synchronizing results across workers.
- Handling worker contention and coordination.

For small heaps, low object counts, and limited CPU, these saved overheads can be meaningful.

### 5.3. Does Not Scale with Core Count

When the heap is large or the live set is sizeable, one worker must process the entire collection. Adding cores to the machine does not proportionally speed up a Serial GC task.

The application can still run on multiple cores between collections, but during a Serial GC stop-the-world phase, collector work is not parallelized across cores.

### 5.4. Pauses Depend on Workload Volume and Single-Worker Speed

Factors affecting pauses include:

- Heap size and collection scope.
- Proportion of live objects.
- Number of objects and references to traverse.
- Volume of data to copy or compact.
- Promotion and Old Generation state.
- CPU speed, memory bandwidth, and cache behavior.
- Scheduling delays or CPU throttling.

Therefore, heaps of similar size can still experience different pauses if live sets or allocation patterns differ.

### 5.5. Stop-the-World Is a Key Characteristic

Serial GC is not a concurrent collector. When a young or old collection needs to pause the application, relevant application threads stop during the collection.

If an application is latency-sensitive, even a single pause can push requests past timeouts or inflate p99. Collector evaluation must rely on pause distributions and service requirements, not average pause alone.

## 6. Strengths and Limitations

| Aspect | Serial GC Strengths | Limitations |
|---|---|---|
| Workers | Single worker, simple to understand, low coordination | Does not utilize multiple cores for GC |
| Runtime overhead | Lean model, relatively small footprint | Single worker can become a bottleneck |
| Small heap | Can suit small workloads | Does not scale well when heap/live set grows |
| Limited CPU | Does not require many GC workers | Collection still competes for CPU with other work before/after pauses |
| Pauses | Can be short when heap is small and few objects live | Pauses can be long when many objects must be processed |
| Throughput | Can be sufficient for lightweight apps | Easily outperformed by parallel collectors when GC work is large |
| Predictability | Simple mechanism, easy to observe | Pauses still depend on workload and heap state |

### 6.1. Cases Where Serial GC Is Often Considered

- Small applications or command-line tools.
- Small heaps and low allocation rates.
- Environments allocated one or a few CPUs.
- Applications prioritizing footprint and simplicity.
- Workloads with short, stable pauses based on actual measurements.
- Embedded environments or resource-constrained containers, after benchmarking.

### 6.2. Cases Where Another Collector Should Be Evaluated

- Large heaps or large live sets.
- High allocation rates with frequent young GCs.
- Full GCs causing pauses that violate the SLA.
- Applications needing high throughput across many cores.
- Latency-sensitive applications requiring pause control.
- Many long-lived objects or promotion pressure.

There is no universal heap threshold to decide whether Serial GC fits. Benchmark on the JDK, hardware, container limits, and workload matching the deployment environment.

## 7. Selecting Serial GC in HotSpot

### 7.1. JVM Option

You can instruct HotSpot to use Serial GC with:

~~~bash
java -XX:+UseSerialGC -jar app.jar
~~~

It can be combined with heap sizing:

~~~bash
java -XX:+UseSerialGC -Xms128m -Xmx512m -jar app.jar
~~~

The heap values in this example illustrate syntax only, not sizing recommendations for a specific application.

### 7.2. Confirming Which Collector Is Actually Used

Do not rely solely on declared configuration. Check command line, JVM flags, and GC logs:

~~~bash
jcmd PID VM.flags
~~~

Enable GC logging at startup to identify the collector and collection phases. Exact flags and output format depend on the JDK.

### 7.3. Ergonomics and Default Selection

The JVM may choose a collector automatically based on ergonomics, version, platform, detected resources, and other flags. Do not assume Serial GC is always the default on every JDK or every machine.

To control selection, pass the flag explicitly and verify via logs. When comparing collectors, keep other test conditions constant so results are meaningful.

## 8. Reading Serial GC Logs

### 8.1. Enabling Unified GC Logging

On JDK 9 and later, use unified logging:

~~~bash
-Xlog:gc*:file=gc.log:time,uptime,level,tags
~~~

If more detailed heap information is needed, consider:

~~~bash
-Xlog:gc*,gc+heap=debug:file=gc.log:time,uptime,level,tags
~~~

Debug level can produce large logs and higher overhead. Enable it only for the investigation window and configure appropriate rotation.

### 8.2. What Information to Read

When reading logs, look for:

- Timestamp and collection type.
- Young GC or full/old GC.
- Collection reason if provided by the log.
- Pause duration.
- Heap occupancy before and after collection.
- Young/old generation occupancy.
- Promotion or allocation failures.
- Intervals between collections.
- Total time the application paused due to GC over an observation window.

### 8.3. Illustrative Log Example

~~~text
[12.345s][info][gc] GC(4) Pause Young (Allocation Failure) 64M->12M(256M) 8.4ms
[28.910s][info][gc] GC(5) Pause Full (Allocation Failure) 220M->96M(256M) 72.6ms
~~~

This is a condensed example to illustrate how to read logs, not a fixed output format across all JDKs.

Interpreting the first line:

- The collection is a young pause.
- The reason is allocation failure in the young allocation space.
- Heap occupancy dropped from 64 MiB to 12 MiB in a 256 MiB heap according to the log's display format.
- The recorded pause is 8.4 ms.

The second line shows a full collection with a longer pause in this example. After the collection, 96 MiB remains used because reachable objects cannot be reclaimed.

### 8.4. Calculating Pause Time Ratio

Over a measurement window, you can estimate the GC pause ratio:

\[
\text{Pause ratio} =
\frac{\text{Total GC pause time}}{\text{Observation time}} \times 100\%
\]

For example, with 120 ms of pause in 60 seconds of observation:

\[
\frac{120}{60\,000} \times 100\% = 0.2\%
\]

A low pause ratio does not by itself prove good latency. A single 100 ms pause can still push a request past timeout even when the total pause percentage is very small.

### 8.5. Is Frequent Young GC Always Bad?

No. Young GC can happen frequently if the application creates many short-lived objects while each pause remains small and the overall pause ratio is low. Look at allocation rate, pause distribution, and throughput.

If frequent young GC is accompanied by rising promotion, rising old occupancy, or frequent full GC, investigate unusually long-lived objects or allocation pressure exceeding heap capacity.

## 9. Additional Diagnostic Tools

### 9.1. jstat

You can observe periodic GC statistics:

~~~bash
jstat -gcutil PID 1000 10
~~~

This command samples every second, 10 times. Displayed columns depend on the JDK version and usually show per-space occupancy and collection counters.

`jstat` is useful for observing trends, but does not replace detailed GC logs. Correlate sampling timestamps with logs.

### 9.2. jcmd Heap Information

You can inspect heap information:

~~~bash
jcmd PID GC.heap_info
~~~

This command helps confirm heap capacity/usage at the time of sampling. It does not fully explain which objects are retaining memory.

### 9.3. JFR

You can record JFR over a short interval:

~~~bash
jcmd PID JFR.start name=serial-gc settings=profile duration=60s filename=serial-gc.jfr
jfr summary serial-gc.jfr
~~~

Depending on the JDK and recording configuration, JFR can capture events on garbage collection, GC phases, heap summaries, allocations, and CPU load.

Use JFR to correlate GC pauses with allocation, CPU, and application execution. JFR alone does not conclude whether Serial GC is suitable; interpret results against the SLA and workload.

### 9.4. Heap Dump

If the old generation grows continuously or a large live set remains after full GC, a heap dump can help identify the object graph holding the heap.

Use the dominator tree and path to GC roots to find collections, caches, static fields, listeners, or task registries retaining objects. Heap dumps can be large and cause pauses/operational impact, so choose the timing carefully.

## 10. Analyzing Operational Scenarios

### 10.1. Very Frequent Young GC with Short Pauses

Symptoms:

- Eden fills quickly.
- Young GC runs frequently.
- Each pause is short.
- Old Generation is stable.
- p95/p99 and throughput still meet requirements.

Investigation steps:

1. Measure allocation rate.
2. Find object churn using JFR allocation profiling.
3. Check total pause ratio.
4. Determine whether allocations create CPU or memory bandwidth pressure.
5. Tune heap or code only when metrics show a real benefit.

You do not need to eliminate every young GC. Frequent collection can be normal behavior for a generational collector.

### 10.2. Frequent Full GC

Symptoms:

- Old Generation grows rapidly.
- Promotion from the young generation is high.
- Full GC repeats.
- Long pauses or heap remains high after GC.

Investigation steps:

1. Identify the full GC cause from logs.
2. Check the post-collection live set.
3. Use a heap dump if needed to find long-retained objects.
4. Check unbounded caches, listeners, static collections, and retained task results.
5. Measure promotion rate and allocation rate.
6. Verify whether the heap is sized adequately for the live set and workload.

Increasing `-Xmx` may only delay full GC if the root cause is retention/leak. Find the cause of object retention before increasing the heap.

### 10.3. Long Pauses Despite a Modest Heap

Pauses can be long because of a large live set, many small objects, a complex reference graph, CPU throttling, or the GC worker not receiving CPU promptly.

Correlate GC logs with CPU/container metrics and live set. Total heap size is not the only variable determining collection time.

### 10.4. Low CPU Yet GC Pauses Remain Long

A single GC worker can experience scheduling delays or CPU limits inside a container. Low average CPU utilization does not rule out GC thread throttling during the exact pause window.

Measure CPU at sufficiently fine granularity, check quotas/throttling, and correlate timestamps with GC logs. Avoid drawing conclusions from a long-term average CPU chart.

## 11. Benchmarking Serial GC Fairly

### 11.1. Keep the Workload Identical

When comparing Serial GC with other collectors, keep fixed:

- JDK version and JVM vendor.
- CPU/memory limits and runtime environment.
- Min/max heap or equivalent heap policy.
- Dataset and request mix.
- Concurrency and warm-up time.
- Run duration and metric collection method.

Changing multiple parameters at once makes it hard to isolate the cause of differences.

### 11.2. Collect Appropriate Metrics

| Metric | Meaning |
|---|---|
| Throughput | Requests or work items completed per second |
| p50/p95/p99 latency | Typical latency and tail latency |
| GC pause count | Number of collections |
| GC pause total/max | Total and largest pause |
| Pause ratio | Percentage of time paused in the window |
| Allocation rate | Object creation rate |
| Promotion rate | Rate at which objects enter the old generation |
| Live set | Memory of live objects after collection |
| CPU usage | CPU resources consumed by application and GC |

### 11.3. Run Multiple Iterations and Inspect Distributions

A single benchmark run can be affected by JIT warm-up, caches, host noise, or background tasks. Run multiple iterations under equivalent conditions and compare distributions rather than a single mean value.

If Serial GC delivers good throughput but p99 pauses violate the SLA, it is still unsuitable for that service. If pauses are short and footprint is small on a light workload, simplicity can be a practical advantage.

## 12. When Should You Switch to Another Collector?

Serial GC is a valid option, but not the optimal answer for every application.

- If high throughput across multiple cores is needed, benchmark Parallel GC.
- If a balance of throughput and pauses on a server workload is needed, evaluate G1.
- If very low latency is required and the workload fits, benchmark ZGC or Shenandoah depending on JDK/platform support.

Each collector carries trade-offs in CPU, memory overhead, pauses, concurrent work, and operational complexity. Verify support in the JDK in use and measure on a real workload.

Do not switch collectors because of a single pause. Determine whether pauses repeat, affect the SLA, and whether the cause can be addressed by reducing allocation or retention.

## 13. Serial GC Selection and Operations Checklist

- [ ] Confirm the JVM is actually using Serial GC.
- [ ] Record JDK version, vendor, and CPU/memory limits.
- [ ] Enable GC logging with timestamps and rotation.
- [ ] Measure young GC frequency and pause distribution.
- [ ] Monitor old generation occupancy and promotion.
- [ ] Measure allocation rate and post-GC live set.
- [ ] Check full GC reasons and frequency.
- [ ] Correlate pauses with p95/p99 latency and CPU throttling.
- [ ] Use JFR or heap dumps when logs point to allocation/retention needing investigation.
- [ ] Benchmark other collectors if pauses or throughput fail to meet requirements.
- [ ] Re-measure after each change and save the test configuration.

## 14. Common Misconceptions to Avoid

1. **Assuming Serial GC forces the entire application onto one thread.** Only GC work is single-threaded; the application can still be multithreaded.
2. **Assuming Serial GC is a concurrent collector.** Its main collection phases are stop-the-world.
3. **Assuming one GC worker is always faster than multiple workers.** Lower coordination overhead does not offset large workloads on a single core in all cases.
4. **Assuming adding CPU cores makes Serial GC scale linearly.** The collector does not split collection work across multiple workers.
5. **Assuming young GC must scan the entire heap.** Young collection mainly processes the young generation and relevant roots/references.
6. **Assuming long-lived objects always start in the old generation on first allocation.** Objects can start in the young generation and later be promoted.
7. **Assuming every object past a fixed age is promoted.** Promotion thresholds and decisions depend on heap state and policy.
8. **Assuming full GC is always caused by a heap that is too small.** Explicit GC, allocation/promotion pressure, and other runtime causes can also trigger full collection.
9. **Assuming full GC frees every object.** Reachable objects must be kept.
10. **Assuming low post-GC heap always means GC is healthy.** Pauses, frequency, throughput, and SLA must also be checked.
11. **Assuming frequent young GC is always a bug.** If pauses are short and total cost is low, this can be normal behavior.
12. **Assuming `System.gc()` guarantees running a full GC in one fixed way.** The JVM may handle or ignore the request depending on configuration and collector.
13. **Assuming increasing `-Xmx` always fixes full GC.** If objects are retained by leaks or unbounded caches, a larger heap only delays the problem.
14. **Assuming reading GC logs only means looking at the longest pause line.** Check frequency, causes, occupancy, allocation, and promotion.
15. **Assuming low average CPU utilization proves GC is not CPU-starved.** Check per-interval usage and quotas/throttling.
16. **Assuming a single benchmark run suffices to select a collector.** Multiple runs and representative workloads are needed.
17. **Assuming Serial GC is only for single-threaded applications.** Multithreaded apps can use Serial GC; only collection is single-threaded.
18. **Assuming all JDKs share the same default collector.** Ergonomics and defaults depend on version, platform, and configuration.

## Conclusion

Serial GC performs collection work using a single GC worker and stop-the-world phases. Young collections primarily copy live objects out of Eden/Survivor; objects may be promoted to the Old Generation. Old/full collections use mark-compact to identify live objects and compact memory regions.

The single-threaded model reduces worker coordination overhead and can suit small heaps, light workloads, or CPU-constrained environments. As the heap, live set, or allocation pressure grows, one worker can become a bottleneck for throughput and pause times. Application thread count is not restricted to one; "Serial" describes how the collector operates.

To evaluate properly, enable GC logs, distinguish young/full collections, read pauses and occupancy, measure allocation/promotion rates, and correlate p95/p99 latency with CPU. Use JFR and heap dumps when tracking down allocation churn or object retention. Select Serial GC only when benchmark data shows it satisfies footprint, throughput, and latency requirements on your actual workload.

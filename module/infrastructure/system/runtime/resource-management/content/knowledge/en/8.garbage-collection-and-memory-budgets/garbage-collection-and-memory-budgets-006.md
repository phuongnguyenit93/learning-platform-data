# Trade-Offs Between Throughput, Latency, and Heap Size

## 1. Three goals to balance

The garbage collector (GC) reclaims heap objects that are no longer reachable, enabling the application to reuse memory without manually freeing each Java object. However, GC also consumes CPU, uses auxiliary memory, and can pause or slow down application threads. Heap configuration and collector selection therefore simultaneously affect processing capacity, latency, and process memory usage.

Three goals commonly weighed:

- **Throughput:** the number of requests or units of work completed per unit of time. In GC tuning, the term can also refer to the percentage of JVM time spent on application work versus total application plus GC time; specify which definition is meant.
- **Latency:** the time for a request or task to complete, especially p95/p99 percentiles and long pause intervals.
- **Memory footprint:** the heap and off-heap memory used by the JVM/container, along with the reserve headroom needed to prevent OOM.

No single GC configuration is optimal for every workload. A batch service can tolerate longer pauses to achieve high throughput. An interactive API may prioritize low p99, even if the collector uses extra CPU for concurrent phases. A container with a tight memory limit must keep enough headroom for native memory, thread stacks, and direct buffers instead of dedicating the entire limit to the heap.

The goal is picking a balance point based on SLOs, workload, container limits, and measured data. Looking solely at average pause time or percentage of heap used is insufficient for making decisions.

## 2. How does GC affect performance?

### 2.1. GC cost and throughput

GC needs CPU to identify live objects, trace references, relocate objects, or reclaim regions. Some phases can run concurrently with the application; some phases must stop mutator threads for a period (stop-the-world, STW).

When GC consumes heavy CPU, remaining CPU for requests drops. If the container's CPU quota is already near saturation, concurrent phases can contend with application threads for CPU, lowering throughput or raising latency even when STW pauses are short.

Application throughput is also affected by allocation rate. If the application continuously creates temporary objects, the collector must process high object volume. Many objects die very quickly and are reclaimed efficiently in young collections; yet excessive allocation still triggers frequent GC and consumes CPU.

### 2.2. Pauses and tail latency

STW pauses halt application threads while GC performs work requiring consistent state. A long pause can spike latency for in-flight requests, build queues on client or server sides, and drive p99 sharply upward.

Not all high latency stems from STW pauses. Concurrent phases can consume CPU, or requests can wait on schedulers, locks, I/O, or connection pools. Therefore, correlate GC pauses against request latency, CPU throttling, queue depth, and dependency processing times.

A collector with shorter pauses does not necessarily make every request faster. If it consumes more concurrent CPU, the application can suffer sustained CPU contention. Conversely, a collector delivering strong throughput in batch jobs may fail strict p99 requirements.

### 2.3. Heap and footprint

A larger heap can create more room between collections, helping the application avoid overly frequent GC when live set and allocation rate are steady. Yet a larger heap can also increase region management overhead and the scope of certain collection phases depending on the collector, especially as live set grows; it can also increase the memory footprint the process retains.

A smaller heap can shrink footprint and give some GC phases less region space to process, yet if insufficient for live set and allocation bursts, GC may run more frequently, promotions can fail, or the process can hit `OutOfMemoryError`.

`-Xmx` sets only the maximum limit for the Java heap. It does not bound total process memory. Metaspace, code cache, thread stacks, direct buffers, native libraries, memory mappings, GC data structures, and agents also consume off-heap memory.

## 3. Understanding memory quantities before sizing

### 3.1. Heap committed, used, and max

Heap metrics have distinct meanings:

- **Heap used:** the portion of heap currently occupied by objects at measurement time.
- **Heap committed:** the portion of heap the JVM has committed with the OS for potential use, even if not all of it contains live objects.
- **Heap max:** the maximum heap limit the JVM is allowed to use, typically governed by `-Xmx` and how the JVM detects environment limits.

Do not treat `used / max` as container memory utilization. It is solely the ratio of heap used to the heap limit. A process with low heap used can still sit near its memory limit due to direct memory, metaspace, thread stacks, or native allocations.

Heap used right before GC can be high and drop sharply after collection. To estimate live set, observe used after equivalent GC cycles, typically after old/mixed collections appropriate to the collector. A single snapshot does not show live-set trends.

### 3.2. Allocation rate and live set

**Allocation rate** is the speed at which the application allocates objects, typically measured in MB/s or bytes/operation. **Live set** is the amount of reachable objects that must be retained after GC collects dead objects.

Two applications with the same heap max can exhibit very different GC behavior:

- Application A allocates 1 GB/s, yet most objects live only milliseconds. Young collections can reclaim most objects.
- Application B allocates 100 MB/s, yet objects are held long-term in caches or sessions. The live set can grow steadily and occupy most of the heap.

Application A may trigger frequent GC cycles due to high allocation rate; Application B may pressure the old generation due to long-lived objects. Both require different remedies: reducing temporary objects or batching allocations in A; controlling caching, retention, and reference lifecycles in B.

### 3.3. Off-heap memory

When budgeting a container, account for:

- Metaspace storing class metadata and related structures.
- Code cache storing JIT-compiled machine code.
- Thread stacks, especially with many platform threads.
- Direct buffers and native memory allocated by libraries or JNI.
- GC metadata, reference tables, and internal JVM structures.
- Memory mappings, native libraries, and agent/profiler memory regions.
- Memory of auxiliary processes if sharing the same cgroup/container.

For thread stacks, distinguish reserved address space from actual committed/resident memory. Do not multiply `-Xss × thread count` and treat the entire result as guaranteed RSS; still, it remains a useful estimate for spotting risks when platform thread count climbs.

## 4. Budgeting heap inside containers

### 4.1. Do not give the entire memory limit to `-Xmx`

Suppose a container has a 4 GiB memory limit. A 4 GiB heap max leaves virtually zero room for metaspace, code cache, thread stacks, direct memory, native allocations, and auxiliary areas. When the process hits the cgroup limit, the kernel can OOM-kill the container even though the heap has not hit `-Xmx`.

An illustrative budget table might look like:

| Component | Example budget |
|---|---:|
| Java heap max | 2.5 GiB |
| Metaspace and code cache | 0.25 GiB |
| Resident thread stacks and thread structures | 0.35 GiB |
| Direct/native buffers and libraries | 0.45 GiB |
| GC/JVM native data and memory mappings | 0.20 GiB |
| Headroom for fluctuations and auxiliary components | 0.25 GiB |
| **Total** | **4.0 GiB** |

These numbers only illustrate budget partitioning, not default recommendations. Measure actual RSS/working set, native memory, and cgroup memory under representative workloads. Any component that scales with load, thread count, loaded classes, or buffer sizes needs ample headroom.

### 4.2. Distinguishing heap max from RSS

`-Xmx` caps maximum heap, whereas RSS reflects resident memory pages currently mapped to the process as reported by the OS. Heap committed and RSS are not always equal; heap pages may remain untouched or be reclaimed by the OS via its own mechanisms. RSS also includes off-heap resident pages.

Do not add RSS and heap used together, as resident heap pages are already inside RSS; doing so double-counts. When budgeting, use component metrics to explain RSS, and use cgroup memory to verify consumption billed to the container.

### 4.3. Headroom and safety limits

Headroom is reserve memory for load swings, allocation bursts, class loading, thread growth, direct buffers, and operational activity. If heap max is set too close to the memory limit, a surge in native memory can get the container killed before GC even has a chance to reclaim heap.

Establish an alert threshold below the memory limit and watch growth trends. When RSS or cgroup memory nears the threshold, inspect heap, direct memory, thread count, metaspace, and native allocations to pinpoint the growing component. Do not raise `-Xmx` solely because heap used is high if the container lacks headroom.

## 5. Collector families and typical trade-offs

Collectors differ in goals and implementation. Actual behavior also depends on JDK version, configuration, heap size, CPU, workload, and platform.

| Collector | Common orientation | Trade-offs to weigh |
|---|---|---|
| Serial GC | Simple, suited for small heaps or low-thread apps | STW collections can lengthen as heap/live set grows; does not use parallel workers |
| Parallel GC | Maximizes throughput via parallel collection phases | Can have longer pauses; suits batch jobs prioritizing processing capacity over tail latency |
| G1 GC | Balances throughput and pauses by dividing heap into regions and collecting selectively | Can have variable pauses; concurrent marking and mixed collections need CPU and headroom |
| ZGC | Low-latency collector with concurrent phases, depending on JDK version | Needs CPU for concurrent work and may incur extra memory overhead; verify support, flags, and behavior on exact JDK |
| Shenandoah | Low-latency collector doing extensive concurrent work | Needs CPU and extra memory for concurrent evacuation; availability depends on JDK distribution |

Do not choose a collector merely by a "low latency" label or a public benchmark. Run your application's workload on the exact JDK, container limits, and SLO targets. Collectors can vary in defaults, availability, and flags across JDK releases.

## 6. Trade-offs across throughput, latency, and heap size

### 6.1. Larger heap

Potential advantages:

- Creates more room for allocations before GC is needed.
- Reduces frequency of certain collection types if live set and allocation rate are constant.
- Provides headroom for short bursts and temporary objects.

Costs and risks:

- Increases committed memory or likelihood of retaining more resident pages.
- Can increase time or work required for phases scanning large regions depending on collector.
- Can mask memory leaks or unbounded caches for longer periods.
- Shrinks headroom for native memory in fixed-limit containers.

A larger heap does not automatically make GC slower in every case; outcomes depend on collector and heap structure. Measure pauses, concurrent CPU, live set, and footprint rather than guessing from heap max.

### 6.2. Smaller heap

Potential advantages:

- Lowers the heap memory cap and leaves more headroom for native memory.
- Can shorten certain phases if the collector scans less memory on a smaller heap.
- Exposes overgrown caches or data structures sooner.

Costs and risks:

- GC can occur more frequently.
- Allocation bursts can cause frequent young collections or higher promotion pressure.
- A live set close to heap max can cause repeated old collections and increase `OutOfMemoryError` risk.
- Concurrent collectors may lack reserve space to complete cycles while allocations continue.

A smaller heap does not always shrink process footprint proportionally. The JVM still needs off-heap memory, and some committed regions may not shrink immediately after GC.

### 6.3. Lower pause goals

A lower pause goal can prompt the collector to complete less work per pause or offload more work to concurrent phases. This can trim individual pauses while increasing collection count, concurrent CPU, or total runtime spent on GC.

A pause goal is a collector tuning target, not a guarantee that every pause stays below the threshold. If the workload allocates too rapidly or maintains too large a live set, the collector may miss the target. Inspect actual pause distributions and warnings such as concurrent cycles falling behind allocation.

## 7. Reading GC and memory metrics

### 7.1. Metrics to monitor

| Group | Metric | Question to answer |
|---|---|---|
| Heap | Used, committed, max | How much heap space remains? Is post-GC used climbing over time? |
| Allocation | Bytes/s, bytes/request | How fast does the app create objects? Which request groups allocate heavily? |
| Live set | Post-GC used, retained heap | Which objects remain reachable and occupy memory? |
| GC | Count, duration, collection type | Is GC running frequently or experiencing long pauses? |
| Pause | p50/p95/p99, max pause | Does tail latency align with pauses? |
| CPU | GC CPU, application CPU, throttling | Is GC contending with requests for CPU? |
| Native | RSS, direct memory, metaspace, thread count | Where is off-heap memory growing? |
| Container | Cgroup memory, OOM events | Does the process still have headroom below the memory limit? |

Do not collapse all collections into one single number. Young/minor collections, old/mixed collections, and full GCs carry different costs and meanings depending on the collector. Read GC logs in the exact format of the active JDK and collector.

### 7.2. Enabling GC logging

On modern JDKs, unified logging can be enabled with a flag such as:

```bash
-Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags
```

Format and tags may vary across versions; verify documentation for the specific JDK. GC logs show collection types, pause times, heap before/after, and concurrent cycle details. Do not enable overly detailed logs without controlling file sizes and rotation policies.

During analysis, correlate GC log timestamps with request latency, CPU throttling, and deployment events. A 200 ms pause should only be treated as a latency culprit if it overlaps affected requests or shows evidence of queue buildup in that interval.

### 7.3. Distinguishing heap pressure from memory leaks

High heap used does not automatically signify a memory leak. If heap used climbs then drops after GC with a stable post-GC baseline, that may reflect normal allocation. If the baseline live set after equivalent GC cycles rises steadily over time under equivalent workloads, investigate object retention.

Common causes include unbounded caches, maps holding keys long-term, unremoved listeners, overly long-lived sessions, `ThreadLocal` retained on worker threads, queue backlogs, and unfinished tasks. Heap dumps and dominator trees help pinpoint objects holding large retained heap.

If heap is stable while RSS climbs, investigate direct/native memory, thread stacks, metaspace, memory mappings, and native libraries. Do not try to solve every RSS issue by shrinking heap max.

## 8. Choosing configurations by workload type

### 8.1. Batch or large data processing

Batch jobs typically favor throughput and can tolerate occasional longer pauses if overall deadlines remain intact. Parallel GC can be worth testing for suitable workloads, though it should be compared against the JDK default and other collectors.

What to measure:

- Total batch completion time and records/second.
- CPU-seconds/record.
- Total GC time and longest pause.
- Peak heap, live set, and RSS.
- Completion reliability within the memory limit.

If batch jobs run in containers, preserve headroom for native memory and avoid setting heap max right against the cgroup limit. A faster batch that risks OOM on larger datasets is not a stable configuration.

### 8.2. Interactive APIs needing low tail latency

APIs with strict p99 SLOs focus heavily on long pauses, CPU contention, and queueing. G1, ZGC, or Shenandoah may be worth testing depending on JDK and platform. Measure both STW pauses and concurrent CPU because a collector that reduces pauses while consuming substantial CPU can still slow requests down.

What to measure:

- p50/p95/p99 and count of SLO-violating requests.
- GC pause distribution, max pause, and safepoint time.
- Application CPU vs. GC/concurrent CPU.
- Allocation bytes/request and queue wait time.
- Errors, timeouts, and memory headroom.

Do not optimize p99 alone by inflating heap until the container nears OOM. Check memory limits, peak RSS, and peak-load scenarios.

### 8.3. Services with small heaps or tight memory limits

For small containers, prioritize controlling live set, allocation bursts, and off-heap memory. Inspect thread count, `-Xss`, direct buffers, metaspace, and agents before tuning the collector. Cutting allocations and bounding caches can yield bigger gains than switching GCs.

If using `-XX:MaxRAMPercentage` or container-aware options, verify which limit the JVM uses to calculate heap max. Do not assume the JVM always detects the memory limit accurately across legacy environments or special cgroup setups.

## 9. Experiment workflow for heap and collector tuning

Do not change multiple parameters simultaneously. A controlled workflow isolates which change produced which outcome.

1. **Define SLOs and limits:** minimum throughput, maximum p95/p99, error rate, memory limit, and required headroom.
2. **Measure baseline:** record JDK, collector, `-Xms`/`-Xmx`, CPU quota, memory limit, workload, warm-up, GC logs, and application metrics.
3. **Measure workload:** capture allocation rate, post-GC live set, object retention duration, request mix, and bursts.
4. **State a hypothesis:** e.g., raising heap will cut GC frequency but shrink headroom; or switching collectors will trim pauses but raise concurrent CPU.
5. **Change one factor:** change heap size or collector in a single trial; never alter heap, thread pools, and request rate together.
6. **Re-run under identical load:** use the same dataset, offered load, warm-up duration, and measurement window.
7. **Compare:** throughput, latency percentiles, GC pauses, GC CPU, allocations, live set, RSS, and cgroup memory.
8. **Test peak load and failure modes:** run bursts, slow dependencies, and high live-set workloads to verify headroom.
9. **Select configuration:** accept only when target metrics improve while keeping guardrails within bounds.

If differences are smaller than natural measurement variance, repeat runs or tighten measurement controls. Never pick a configuration based on a single run with the lowest pause.

## 10. Configuration comparison example

Suppose an API service runs in a 6 GiB container under the same 800 requests/second workload. Three hypothetical configurations are measured after warm-up:

| Metric | Config A | Config B | Config C |
|---|---:|---:|---:|
| Collector | G1 | G1 | ZGC |
| Heap max | 3 GiB | 4 GiB | 3 GiB |
| Throughput | 800 req/s | 800 req/s | 800 req/s |
| Latency p99 | 240 ms | 190 ms | 145 ms |
| Total pause time in window | 8.0 s | 5.5 s | 0.8 s |
| Average CPU | 2.4 cores | 2.5 cores | 2.9 cores |
| Peak container memory | 4.6 GiB | 5.5 GiB | 4.9 GiB |

In this example, C achieves lower p99 and pauses while using more CPU. B improves p99 over A, yet peak container memory nears the 6 GiB limit, shrinking headroom. C may be a strong candidate if CPU quota has room and peak memory keeps a safe buffer. If the container's CPU quota equals only 3 cores, C requires careful testing because concurrent GC could trigger CPU throttling.

These numbers only illustrate reading trade-offs, not universal benchmarks for G1 or ZGC. Conclusions must rest on data from your actual application, JDK, CPU, and workload.

## 11. Common configuration and interpretation mistakes

- **Setting `-Xmx` equal to the memory limit:** leaves no space for native memory and thread stacks. Budget the entire process and headroom.
- **Raising heap while live set is growing:** a larger heap only delays a retention problem. Use heap dumps to locate retained objects.
- **Choosing a collector by average pause:** p99/max pauses or concurrent CPU may still suffer. Inspect distributions and application latency.
- **Treating GC pauses as total GC cost:** concurrent work consumes CPU outside STW pauses. Monitor GC CPU and throttling.
- **Comparing two collectors under different workloads:** altered allocations, live sets, and request mixes invalidate comparisons. Keep workloads equivalent.
- **Calling `System.gc()` to handle memory pressure:** it is not deterministic reclamation and can trigger unnecessary full collections.
- **Reading heap used while ignoring committed/max:** those metrics answer different questions. Inspect all three and cross-check RSS/cgroup.
- **Equating RSS with heap used:** RSS includes native and other resident pages; heap used does not represent the whole process.
- **Ignoring CPU quotas:** concurrent GC can compete with application threads and trigger throttling. Measure within real container limits.
- **Changing multiple JVM flags together:** prevents isolating the effect of each change. Change one factor at a time and record configurations.

## 12. Heap and GC selection checklist

- Are throughput, p95/p99, and error-rate SLOs clear?
- Have allocation rate and post-GC live set been measured?
- Are heap used, committed, and max distinguished?
- Have metaspace, code cache, thread stacks, direct/native memory, and headroom been budgeted?
- Do RSS and cgroup memory maintain a safe margin below the memory limit?
- Have GC pause distribution, concurrent CPU, and GC frequency been measured?
- Have GC events been correlated with request latency and CPU throttling?
- Is the chosen collector supported on the exact JDK and distribution running?
- Are workload, warm-up, and environment equivalent before and after?
- Have peak load, bursts, and large live sets been tested?
- Does the new configuration improve targets without breaching guardrails?

## 13. Conclusion

Throughput, latency, and heap size exist in a trade-off relationship governed by allocation rate, live set, GC cost, concurrent CPU, and stop-the-world pauses. Larger heaps can cut collection frequency yet eat into headroom; smaller heaps shrink footprint yet drive more frequent GC; low-latency collectors trim pauses yet demand CPU and extra memory for concurrent work.

Start from SLOs and memory limits, measure allocation and live set, budget all JVM/container memory, and test configurations one at a time on representative workloads. Evaluate throughput, p95/p99, GC pauses, GC CPU, RSS, and cgroup memory together. The right configuration meets SLOs steadily, keeps headroom for peak load, and never trades away memory safety for one attractive number in a single test run.
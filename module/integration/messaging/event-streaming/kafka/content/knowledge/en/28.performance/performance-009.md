# JVM Heap, GC, and Memory Contention with Page Cache

Kafka brokers consume memory across multiple layers. The Java heap holds objects managed by the JVM; native memory holds direct buffers, thread stacks, metaspace, and other runtime regions; and the operating system uses RAM as a page cache to retain recently read or written log segments and indexes. All of these regions draw from the same physical host RAM or container memory limit.

Consequently, increasing heap does not automatically make a broker faster. Too small a heap can trigger continuous garbage collection (GC) and pauses; too large a heap leaves less RAM for the page cache, forcing log reads down to disk more often. This lesson focuses on balancing those two demands, measuring each memory category accurately, and tuning for real workloads.

In a Kafka system, topics are divided into partitions storing records by offset; producers write data, consumer groups read data, and replication maintains copies across brokers. KRaft manages cluster metadata. Whether Java/Spring Kafka applications, Kafka Connect, or Kafka Streams generate the workload, brokers still must process requests, store logs, and serve replicas. Heap, GC, and page cache therefore directly impact latency, throughput, and the entire system's ability to keep up with data.

## 1. Memory Landscape of a Kafka Broker

Kafka is written in Java, yet log data is not held entirely inside the Java heap. Brokers write logs to OS files. Linux uses the page cache to cache file pages, enabling subsequent reads to serve data from RAM rather than storage.

A broker typically consumes memory across these categories:

| Category | Contents | Managed By |
|---|---|---|
| Java heap | Objects, request state, metadata, and temporary broker objects | JVM garbage collector |
| JVM non-heap | Metaspace, code cache, and runtime data | JVM |
| Native memory | Direct buffers, thread stacks, native libraries, TLS/compression, and off-heap allocations | JVM, native libraries, and OS |
| File-backed page cache | Log segment contents, indexes, and recently accessed files | Linux kernel |
| Kernel memory | Socket buffers, slabs, page tables, and kernel structures | Linux kernel |

Do not equate Java heap with total process RAM. Nor should you add total log file size to heap to calculate memory requirements: page cache is a dynamic cache, not a fixed copy of all stored data.

### 1.1. Relationship Between Heap and Page Cache

~~~mermaid
flowchart TB
    RAM[Physical RAM / memory limit]
    RAM --> JVM[JVM process]
    RAM --> OS[Linux kernel]
    JVM --> HEAP[Java heap]
    JVM --> NATIVE[Native and non-heap memory]
    OS --> CACHE[File page cache]
    OS --> KERNEL[Kernel memory and socket buffers]
    CACHE --> LOG[Kafka log segments and indexes]
    HEAP --> GC[GC manages objects and reclaims heap]
    GC --> PAUSE[GC pauses / CPU cost]
    CACHE --> HIT[Page-cache hit: read from RAM]
    CACHE --> MISS[Page-cache miss: read from storage]
    MISS --> IO[Disk I/O and read latency]
~~~

Heap and page cache do not share an allocator, yet both compete for physical RAM. As the process commits and touches more heap pages, anonymous memory rises. If the host or cgroup faces memory pressure, the kernel may reclaim file cache. If reclaimed pages belong to Kafka's hot working set, brokers must read from storage again.

Conversely, if the heap is too small, the broker allocates short-lived objects rapidly, increasing allocation rate, GC CPU, and pauses. GC pauses stall request handlers, causing Produce/Fetch latency and request queues to climb.

### 1.2. Page Cache Is Not Kafka's Private Cache

The page cache is managed by Linux and shared across other processes. Kafka does not load entire logs into Java objects to serve consumers. When reading log segments, the kernel can serve data from page cache; if pages are absent from RAM, they must be read from storage.

Page cache can be reclaimed whenever the OS needs RAM. Low free RAM does not necessarily mean memory exhaustion: Linux actively uses idle RAM for file caching. Monitor `MemAvailable`, memory pressure, swap, page-cache hit/miss indirectly via I/O latency, and cgroup state rather than looking only at the `free` column.

### 1.3. Why Page Cache Matters to Kafka

Kafka is an append-only log system. Sequential file writes combined with the OS page cache and flushing utilize storage efficiently. For consumers reading recent data, log segments usually remain in the page cache. For consumers replaying older data or replay workloads, cache misses can turn storage into the bottleneck.

The page cache helps:
- Retain frequently accessed log blocks.
- Coalesce small writes into larger I/O operations.
- Let the kernel schedule and flush writes according to OS policies.
- Serve file reads efficiently without holding entire payloads in the Java heap.

Kafka can leverage `sendfile`/zero-copy when transferring files to sockets in supported cases. This skips several user-space copies, though it does not eliminate the need for RAM for page cache, socket buffers, and request structures.

## 2. Heap, Non-Heap, and Native Memory in the JVM

### 2.1. Java Heap

The Java heap holds objects allocated by applications and Java libraries. The garbage collector tracks reachable objects and reclaims memory from unreachable ones.

At configuration level:
- **`-Xms`** sets initial heap size.
- **`-Xmx`** sets maximum heap size.
- **Heap used** is the portion currently occupied by objects.
- **Heap committed** is the portion the JVM has committed from the OS.
- **Heap max** is the maximum ceiling the JVM may use.

Used, committed, and max values differ. For instance, a JVM with `-Xmx` 8 GiB might use only 3 GiB of heap at measurement time. Process RSS can still be much higher due to non-heap, native memory, mapped pages, and other regions.

### 2.2. Non-Heap Memory

Non-heap memory typically includes:
- Metaspace: class metadata.
- Compressed class space on JVM configs using compressed class pointers.
- Code cache: machine code generated by the JIT compiler.
- Certain runtime and GC structures.

Metaspace resides outside the Java heap. If classloaders continually create classes or fail to unload, metaspace can grow even when heap used stays flat.

### 2.3. Native Memory and Direct Buffers

Native memory covers allocations outside the Java heap. Consumers of native memory include:
- Direct `ByteBuffer` and network buffers.
- Thread stacks for each thread.
- JVM compiler, GC metadata, and internal structures.
- TLS, compression, and native libraries.
- Memory mappings and I/O structures.

Direct buffers help certain I/O operations avoid copying through the heap, yet direct memory still consumes RAM and belongs in the memory budget. Direct memory caps can be set via `-XX:MaxDirectMemorySize`; set an explicit limit only after measuring actual needs and understanding how clients/libraries allocate buffers.

Thread stacks also matter. If a broker spawns many threads with large stacks, total native memory becomes significant. Increasing network/request/replica threads raises memory footprint even with an unchanged heap.

### 2.4. RSS Does Not Equal `-Xmx`

RSS (Resident Set Size) is the number of process pages currently resident in RAM. RSS may include:
- Touched heap pages.
- Metaspace, code cache, and native allocations.
- Thread stacks.
- Certain file-backed mapped pages.

RSS is not the total page cache of all Kafka log directories. Page cache can be accounted at host/cgroup level and shared across processes. Thus, a broker with `-Xmx` 8 GiB does not mean the process consumes only 8 GiB of RAM; and a node with huge page cache does not mean all of that cache belongs solely to the JVM process.

## 3. Garbage Collection and Broker Impact

GC reclaims unreachable objects to reuse heap space. This consumes CPU and occasionally pauses application threads.

### 3.1. Allocation Rate and Object Lifetime

Each Produce/Fetch request can allocate objects for headers, request metadata, record batches, buffer wrappers, callbacks, metrics, and temporary structures. Most short-lived objects are reclaimed in the young generation.

Two factors to monitor:
- **Allocation rate:** how fast the JVM creates new objects.
- **Live set:** volume of objects remaining reachable after GC.

A high allocation rate is not necessarily a memory leak. If objects are short-lived and reclaimed quickly, the broker can still run smoothly. If many objects survive long, they promote to the old generation and increase collection cost.

### 3.2. Young GC, Mixed GC, and Full GC

With G1:
- Young collections reclaim young generation regions.
- Concurrent marking traces live objects in the old generation while the application keeps running through most phases.
- Mixed collections reclaim selected young and old regions.
- Full GC is a more severe event, usually requiring extensive stop-the-world work and causing long pauses.

Full GCs typically occur when heap fills up, concurrent marking cannot finish in time, large allocations spike, or heap fragments. Inspect GC logs to find the root cause instead of blindly raising `-Xmx`.

### 3.3. How GC Pauses Affect Kafka

During a stop-the-world pause, Java application threads freeze. For a broker, this can cause:
- Request handlers stop processing requests during the pause.
- Produce/Fetch latencies spike abruptly.
- Request queues and wait times grow.
- Replica fetches slow down, raising replication lag.
- Consumers observe throughput drops or lag growth.
- Broker responses slow down for certain coordination and management operations.

GC is not the sole cause of latency spikes. CPU throttling, disk saturation, network congestion, page-cache misses, and request overload produce similar symptoms. Always correlate GC pause timestamps with request latency, CPU, disk I/O, and replica lag.

### 3.4. GC Consumes CPU Even Without Pauses

G1 runs concurrent phases alongside the application. These shorten stop-the-world pauses yet consume CPU while brokers serve requests. Under tight container CPU quotas, GC threads and Kafka workers contend for CPU.

When latency climbs despite short stop-the-world pauses, check CPU utilization, CPU throttling, and concurrent GC duration. Looking only at total GC pause time misses concurrent GC CPU cost.

## 4. Choosing a Garbage Collector and JVM Flags

### 4.1. Starting from G1

G1 is the standard default on modern HotSpot server JVMs and is used in Apache Kafka's JVM configuration examples. G1 aims to balance throughput and pause times. Start with the JDK defaults supported by Kafka, then change individual flags based on logs and benchmarks.

Kafka 4.4 documentation notes full support for Java 17, 21, and 25; Java 11 is supported only for a specific subset of modules. Support matrices vary across Kafka releases, so check the Java Version page for your exact cluster version before upgrading the JDK. Run the latest JDK patch compatible with your Kafka release and operations policy.

Do not switch collectors simply because an external benchmark looks faster. Outcomes depend on JDK build, heap size, allocation patterns, live set, CPU quotas, and latency objectives.

### 4.2. Heap Sizing

Example broker with a 6 GiB heap budget:

~~~bash
export KAFKA_HEAP_OPTS="-Xms6g -Xmx6g"
~~~

Setting `-Xms` equal to `-Xmx` stabilizes heap size and avoids runtime heap resizing. However, it commits the full heap immediately; with `AlwaysPreTouch`, heap pages are also pre-touched before serving traffic. Therefore, include that full RAM allocation in the node/container budget.

If `-Xms` is smaller than `-Xmx`, the JVM expands heap on demand. This lowers initial footprint, though resize behavior and latency stability must be monitored.

Do not size heap solely by partition count. Measure heap used after GC, live set, allocation rate, request load, metadata footprint, and thread count on real brokers.

### 4.3. Common G1 Flags

| Flag | Meaning | Usage |
|---|---|---|
| `-XX:+UseG1GC` | Select G1 collector | Usually unnecessary if already the JDK default |
| `-Xms` / `-Xmx` | Initial and maximum heap | Size according to memory budget |
| `-XX:MaxGCPauseMillis` | G1 pause time target | Advisory target, not a hard guarantee |
| `-XX:InitiatingHeapOccupancyPercent` | Occupancy threshold starting marking in certain modes | Tune only when logs show marking starts too late |
| `-XX:G1HeapRegionSize` | G1 region size | Usually keep default; evaluate if humongous objects are frequent |
| `-XX:+AlwaysPreTouch` | Pre-touch committed heap pages | Lengthens startup but avoids runtime page-fault overhead |
| `-XX:+ExplicitGCInvokesConcurrent` | With G1, run explicit GC concurrently where applicable | Evaluate impact of `System.gc` and libraries calling it |

Some Kafka 4.4 configurations illustrate a 6 GiB heap, G1, and flags like `MaxGCPauseMillis`, `InitiatingHeapOccupancyPercent`, and `G1HeapRegionSize`. These are operational examples for heavy-load clusters, not universal parameters for every broker.

### 4.4. Do Not Lock Young Generation Too Early

With G1, young generation sizing is one of its primary mechanisms for meeting pause targets. Flags like `-Xmn` or fixed `NewSize`/`MaxNewSize` restrict G1's ability to self-tune.

If young GC pauses are too long, first check live object copy volume, collection set size, CPU contention, and allocation patterns. Override young generation bounds only when logs prove it is the bottleneck and benchmarks confirm it.

### 4.5. `MaxGCPauseMillis` Is Not an SLA

`MaxGCPauseMillis` is a target guiding G1's heuristics. The JVM may miss that target if heap is too small, live set is too large, CPU is starved, allocations spike suddenly, or the environment is throttled.

Setting the pause target too low forces G1 to shrink young generation and run GC more often, lowering throughput. Choose pause objectives from application latency budgets, then measure p95/p99 and total GC time.

### 4.6. Example Configuration and GC Logs

Example launching a broker with a 6 GiB heap and unified GC logging on modern JDKs:

~~~bash
export KAFKA_HEAP_OPTS="-Xms6g -Xmx6g"
export KAFKA_JVM_PERFORMANCE_OPTS="-XX:+UseG1GC -Xlog:gc*:file=/var/log/kafka/gc.log:time,uptime,level,tags:filecount=10,filesize=100M"
~~~

Environment variable names and how startup scripts apply JVM flags vary across packages, container images, and systemd units. Inspect the running process's actual command line after deployment.

GC logs answer:
- When did collections occur and why?
- Young, mixed, or Full GC?
- How long did pauses last?
- How much heap remained before and after GC?
- Were there evacuation failures or humongous allocations?
- Did concurrent marking finish in time?

Do not enable unbounded log growth. Use rotation with enough retention for investigation and place logs on storage that avoids adding I/O contention.

## 5. Page Cache, Log Segments, and Storage

### 5.1. Data Path

When a producer sends records, the broker validates the request, processes batches, and appends data to log segments. File writes normally pass through the page cache. The kernel flushes dirty pages to storage per OS policies and Kafka durability configs.

When a consumer fetches records, the broker reads log segments. If required pages reside in the page cache, data is served from RAM. On a cache miss, the kernel reads from storage.

This explains why, at identical throughput, brokers exhibit different latencies when:
- The working set fits cleanly in the page cache.
- Consumers replay older, uncached data ranges.
- Other brokers or processes contend for RAM.
- Storage overloads due to page-cache misses or flush backlogs.

### 5.2. Working Set Matters More Than Total Retention

Suppose a cluster retains 4 TiB of logs on disk while consumers primarily read the most recent 20 minutes of data. You do not necessarily need 4 TiB of RAM. The goal is keeping the hot working set covered to minimize cache misses while leaving RAM for OS operations.

Working set depends on:
- Producer and consumer rates.
- How many consumers replay historical data.
- Retention and segment sizes.
- Partition spread across brokers.
- Ratio of replication traffic.
- Random vs. sequential read patterns.

Kafka's Hardware and OS documentation offers a rough initial heuristic: assuming you want to buffer roughly 30 seconds of activity, multiply write throughput by 30 to estimate memory. For example, 200 MiB/s corresponds to about 6,000 MiB written over 30 seconds. This is only a rough estimate for active readers/writers, not a guarantee that page cache needs that exact amount; benchmark with real read rates, replication, retention, and patterns.

### 5.3. What Happens When Page Cache Shrinks?

When heap and native memory expand inside a fixed memory limit, the kernel has less room for file cache. If hot log segment pages are evicted:
1. Consumers reading back slightly older records hit cache misses.
2. Storage must serve more reads.
3. Disk utilization and I/O wait rise.
4. Fetch latency climbs and consumer lag can grow.
5. Replica fetches can also slow down if replicas must read uncached data.

This correlation is common, though not every cache miss is an error. If the workload inherently reads cold data, storage throughput may be the design limit. Compare cache behavior against disk latency, queue depth, and consumer access patterns.

### 5.4. Dirty Pages and Writeback

Page cache holds dirty pages: data written to cache not yet flushed to storage. If write rate exceeds storage flush capacity for prolonged periods, the kernel can throttle writers or introduce write latency.

Signals to inspect:
- `Dirty` and `Writeback` in `/proc/meminfo`.
- `file_dirty` and `file_writeback` in cgroup `memory.stat`.
- Disk await, utilization, and queue depth.
- Produce request latency and local time.
- I/O wait and writeback activity.

Never run `drop_caches` in production to relieve memory pressure. Clearing page cache destroys warm cache benefits and can trigger a sudden spike in disk I/O.

## 6. Budgeting Broker Memory

### 6.1. Practical Formula

When running on a host or container, sum all demands:

~~~text
Memory budget
  = Java heap resident/committed
  + JVM non-heap
  + native memory
  + thread stacks and direct buffers
  + file page cache working set
  + kernel memory and socket buffers
  + other processes / agents
  + safety headroom
~~~

For a conservative container budget, treat `-Xmx` as the potential heap ceiling, then add native/non-heap, page cache, kernel, and headroom. With partially committed heap, instantaneous usage can sit below `-Xmx`; do not rely on that to set `memory.max` overly tight.

### 6.2. Example Budget for a 64 GiB Node

This is an illustrative example, not a standard sizing formula for every workload:

| Component | Illustrative Budget |
|---|---:|
| Java heap resident | 8 GiB |
| JVM non-heap, direct/native, thread stacks | 6 GiB |
| Target page cache for hot working set | 36 GiB |
| OS, kernel, agents, and safety reserve | 14 GiB |
| Total | 64 GiB |

Raising `-Xmx` from 8 GiB to 20 GiB on the same node shrinks RAM available for page cache and headroom if other demands stay unchanged. If the old heap typically used only 4 GiB with no GC pressure, expanding heap may yield zero benefit.

### 6.3. Do Not Confuse Retention Size with Page-Cache Target

Disk retention answers how long data must be kept. Page-cache target answers how much hot data must stay in RAM to meet latency/throughput targets.

These two numbers differ. A topic with 7-day retention may have a working set of only tens of GiB if consumers read recent data. A workload replaying full history has a much larger working set.

### 6.4. Container Memory Limits

In containers, memory limits can charge anonymous memory, file cache, and certain kernel memory to the cgroup. Consequently, a container can face memory pressure or an OOM kill even while heap used remains below `-Xmx`.

Distinguish:
- **`-Xmx`:** JVM heap limit.
- **RSS:** process pages resident in RAM.
- **`memory.current`:** total memory currently charged to the cgroup.
- **`memory.max`:** cgroup hard limit.
- **`memory.high`:** threshold triggering reclaim/throttling pressure in cgroup v2.

Setting `memory.max` barely equal to `-Xmx` is wrong because the process also needs native memory, page cache, and kernel resources. If a broker container has a 16 GiB limit and `-Xmx` 12 GiB, only 4 GiB remains for everything else; that config risks OOM as workload or page cache grows.

## 7. Containers and Cgroup v2: Observing Memory Accurately

Linux cgroup v2 exposes useful files in the process/container cgroup directory. Exact paths depend on runtime, systemd, and namespaces; locate the exact cgroup before reading.

### 7.1. Files to Know

| File | Meaning |
|---|---|
| `memory.current` | Current total memory of cgroup and descendants |
| `memory.max` | Hard limit |
| `memory.high` | Memory pressure/throttling threshold |
| `memory.stat` | Breakdown of anonymous, file cache, socket, and kernel usage |
| `memory.events` | Counters for `high`, `max`, `oom`, `oom_kill` events |
| `memory.swap.current` | Current swap usage |
| `memory.pressure` | PSI pressure if supported by kernel/cgroup |

Inside `memory.stat`:
- **`anon`:** anonymous memory, typically covering heap and many native allocations.
- **`file`:** file cache, including page cache and certain file-backed memory.
- **`file_mapped`:** portion of file cache currently mmap'd.
- **`file_dirty` / `file_writeback`:** dirty file cache or cache actively writing back.
- **`sock`:** memory used for network transmission buffers.
- **`kernel`:** kernel memory tracked by the cgroup.

Field names can vary across kernel versions. Parse by field name rather than line position.

### 7.2. Commands to Inspect Cgroup v2

After identifying the broker's exact cgroup directory:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.high
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
~~~

If the container does not mount cgroup at `/sys/fs/cgroup` or runs inside a nested cgroup, the example path above will differ. Do not assume root cgroup files represent the container accurately.

### 7.3. Reading `memory.stat`

Example partial output:

~~~text
anon 8589934592
file 25769803776
file_mapped 1073741824
file_dirty 134217728
file_writeback 67108864
sock 268435456
kernel 536870912
~~~

In this example, file cache exceeds anonymous memory. That can be healthy if it holds an actively read log working set and the cgroup retains headroom. Correlate against `memory.current`, `memory.max`, `memory.events`, storage latency, and workload rather than concluding from a single snapshot.

### 7.4. When Cgroup Begins Reclaiming

When `memory.current` regularly approaches `memory.high` or `memory.max`:
- The kernel may reclaim file cache.
- Processes can be throttled upon crossing `memory.high`.
- Allocations slow down due to reclaim.
- If reclaim cannot free enough before hitting the hard limit, the cgroup can OOM-kill the process.

Watch `memory.events` over time to check whether `high`, `max`, `oom`, and `oom_kill` counters are climbing. One snapshot cannot reveal whether pressure is growing or subsiding.

## 8. Measuring Heap, GC, and Native Memory

### 8.1. JMX `MemoryMXBean`

The JVM exposes `MemoryMXBean` to monitor:
- `HeapMemoryUsage`: init, used, committed, and max.
- `NonHeapMemoryUsage`: non-heap portion.
- `MemoryPoolMXBean`: individual pools like G1 Eden, Survivor, Old Gen, Metaspace, and Code Cache depending on JDK/collector.

Track values over time:
- Heap used before GC and after GC.
- Heap committed vs. max.
- Old generation occupancy after mixed/major collections.
- Metaspace and code cache.
- Post-GC live set growth rate.

High pre-GC heap used that drops sharply after GC suggests allocation pressure. Post-GC heap used climbing steadily across cycles suggests live-set growth, long-lived object caching, or a memory leak; analyze heap dumps/class histograms before concluding.

### 8.2. `GarbageCollectorMXBean` and GC Logs

`GarbageCollectorMXBean` exposes cumulative collection counts and collection times. Compute time-window deltas to estimate GC activity. However, cumulative totals do not replace pause histograms and phase breakdowns in GC logs.

Build dashboards with:
- GC count by collector.
- GC time rate.
- Pause duration p50/p95/p99/max.
- Full GC count.
- Allocation rate if supported by metrics.
- Heap used/committed/max.
- Post-GC old generation occupancy.

### 8.3. Native Memory Tracking

Native Memory Tracking (NMT) can be enabled at JVM startup:

~~~bash
export KAFKA_JVM_PERFORMANCE_OPTS="-XX:NativeMemoryTracking=summary"
~~~

Once the broker is running, capture a baseline:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory summary.diff
~~~

NMT breaks down Java Heap, Class, Thread, Code, GC, Compiler, and Internal categories. NMT incurs overhead and does not account for every off-JVM native allocation or kernel page cache. Pair it with process RSS, cgroup `memory.stat`, and host metrics to see the full footprint.

### 8.4. Heap Dumps and Class Histograms

You can run:

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
~~~

Heap dumps can be huge, I/O-intensive, and disruptive to brokers. Capture them only with planned storage, data protection, and scheduling. Never trigger automatic heap dumps across all brokers during heavy production load.

## 9. Observing Host and Storage

### 9.1. RAM and Page Cache

~~~bash
free -h
grep -E 'MemAvailable|Cached|Buffers|Dirty|Writeback|Swap' /proc/meminfo
vmstat 1
~~~

Meanings:
- `MemAvailable` estimates RAM allocatable without swapping.
- `Cached`/`Active(file)`/`Inactive(file)` reflect file cache.
- `Dirty` and `Writeback` show data awaiting or undergoing storage flush.
- `vmstat` reveals swap-in/swap-out, runnable processes, blocked processes, and CPU wait.

Do not diagnose memory pressure simply because `free` is near 0. Linux proactively uses idle RAM for cache. Inspect `MemAvailable`, PSI, swap activity, cgroup counters, and latency.

### 9.2. Process Memory and CPU

~~~bash
ps -o pid,rss,vsz,comm -p <pid>
cat /proc/<pid>/smaps_rollup
pidstat -r -u -d -p <pid> 1
~~~

RSS and `smaps_rollup` show process footprint. They do not replace cgroup memory metrics because page cache and kernel memory may be accounted at the cgroup level.

### 9.3. Disk I/O

~~~bash
iostat -xz 1
pidstat -d -p <pid> 1
~~~

Monitor:
- Device utilization.
- Read/write throughput.
- Average request latency (`await`).
- Queue depth.
- I/O wait.
- Writeback and flush activity.

When page-cache hits drop, disk reads can climb. Yet disk saturation can also stem from replication, compaction, recovery, retention deletion, or flush backlogs. Correlate timelines with Kafka request metrics.

## 10. Correlating JVM Metrics with Kafka Metrics

A useful dashboard places related signals side by side rather than isolating them on disconnected pages.

| Group | Signals to Monitor | Question |
|---|---|---|
| JVM heap | Used, committed, max, post-GC old-gen | Is heap scarce or is the live set growing? |
| GC | Pause p95/p99/max, Full GC, GC time | Is the broker stalling or losing CPU to GC? |
| Native | NMT categories, direct buffers, thread count | Is process memory growing while heap is flat? |
| OS memory | `MemAvailable`, swap, PSI, page cache | Is the kernel reclaiming or swapping? |
| Cgroup | `memory.current`, `file`, `anon`, high/max/oom events | Is the container nearing its limit? |
| Disk | Read/write latency, queue, utilization | Are cache misses or writeback causing an I/O bottleneck? |
| Kafka requests | Produce/Fetch latency, request queue, handler idle | Are requests waiting on GC, CPU, disk, or network? |
| Replication | Replica lag, ISR, fetch rate | Is a slow broker hurting replication? |
| Consumer | Max lag, fetch rate | Are consumers stalling behind broker latency? |

Apache Kafka recommends monitoring GC time alongside CPU utilization, I/O service time, and server/client metrics. Watch both throughput and latency; viewing CPU or heap alone misses many bottlenecks.

### 10.1. Correlation Examples

Suppose at the same timestamp:
- GC pause p99 spikes to 800 ms.
- Produce request latency rises.
- Request queues grow.
- Disk await stays flat.
- `memory.current` still has ample headroom.

You should likely investigate GC/heap/allocation or CPU contention before replacing storage.

Another scenario:
- Post-GC heap is stable.
- GC pauses are low.
- Cgroup `memory.current` approaches `memory.high`.
- `memory.stat` `file` drops.
- Disk read latency and consumer lag rise.

This scenario points to page cache reclaim or cgroup memory pressure. Increasing `-Xmx` would likely make things worse.

## 11. Distinguishing Memory Failure Modes

### 11.1. Heap Pressure

Signs:
- Heap used regularly approaches `-Xmx`.
- Old generation stays high after GC.
- Frequent GCs or Full GCs occur.
- Allocation failures/evacuation failures appear in logs.

Remediation:
1. Measure allocation rate and live set.
2. Inspect class histograms to spot dominant objects.
3. Check caches or object retention inside brokers/plugins.
4. Re-measure required heap under representative load.
5. Increase `-Xmx` only when the node retains enough RAM for native memory, page cache, and headroom.

### 11.2. Native Memory Pressure

Signs:
- Heap used is low while RSS or `memory.current` is high.
- NMT shows Thread, Class, Code, or Internal rising.
- Thread counts or direct buffers increase.
- Containers OOM even when heap is not full.

Remediation:
1. Enable NMT on an appropriate restart.
2. Compare NMT baseline and diff.
3. Inspect thread counts, stack sizes, direct buffers, and native libraries.
4. Check socket buffers and cgroup `memory.stat`.
5. Do not mechanically shrink `-Xmx` if native allocations are the actual driver.

### 11.3. Page-Cache Pressure

Signs:
- Heap and GC are relatively stable.
- `memory.stat` `file` or `file_mapped` drops as load climbs.
- Disk reads and I/O latency increase.
- Consumer replay or fetch lag rises.
- `memory.current` sits near `memory.high`/`max`.

Remediation:
1. Determine the actual read working set.
2. Check cgroup limits and memory events.
3. Check whether other processes share the node/cgroup.
4. Lower heap if evidence shows excess unused heap.
5. Consider adding RAM or raising memory limits if the workload needs larger caching.
6. Re-benchmark with representative read patterns.

### 11.4. OS Writeback Pressure

Signs:
- Dirty/writeback pages rise.
- Disk write latency and queue depth climb.
- Produce latency rises despite low GC.
- CPU may stay moderate while I/O wait rises.

Remediation:
1. Check storage throughput and latency.
2. Inspect flush policies, disk schedulers, and volume caps.
3. Separate writeback pressure from GC pauses.
4. Check active replication and compaction.
5. Do not shrink page cache or force continuous fsync without evaluating impact.

### 11.5. OOMKilled in Containers

Signs:
- Container restarts with OOMKilled exit code or status.
- `memory.events` increments `oom`/`oom_kill`.
- Heap dumps may be absent.
- JVM logs may record no `OutOfMemoryError` because the kernel killed the process.

Remediation:
1. Capture `memory.current` and `memory.max` before restarts when available.
2. Inspect `memory.events` and runtime events.
3. Compare `-Xmx`, RSS, native memory, file cache, and socket memory.
4. Increase headroom or shrink footprint after identifying the driver.
5. Avoid merely raising `-Xmx`; that can trigger container OOM even sooner.

## 12. Hypothesis-Driven Tuning Process

Never change heap, GC flags, thread counts, and memory limits simultaneously. Changing too many variables hides what caused an improvement or regression.

Recommended process:

1. **Capture baseline:** throughput, produce/fetch p95/p99, consumer lag, GC pauses, post-GC heap, RSS, `memory.current`, page cache, and disk latency.
2. **Identify bottleneck:** heap pressure, GC CPU/pauses, native memory, page-cache reclaim, or storage saturation.
3. **Formulate hypothesis:** e.g., old-gen pressure causes Full GC; or oversized `-Xmx` starves page cache.
4. **Change one small group:** adjust only heap size, one GC setting, or memory limit.
5. **Run representative workload:** identical message sizes, partition count, replication factor, producer/consumer patterns, and retention.
6. **Compare:** latency percentiles, throughput, GC time, cache behavior, disk I/O, and errors/restarts.
7. **Keep or roll back:** keep the setting only if it improves the target without regressing other metrics.

### 12.1. Benchmark Controls to Hold Constant

To compare a 6 GiB heap against a 10 GiB heap, keep these fixed:
- Same Kafka and JDK versions.
- Same broker, partition, and replication factor counts.
- Same producer `acks`, compression, batch size, and message sizes.
- Same consumer concurrency and fetch patterns.
- Same retention and log segment configurations.
- Same storage class, filesystem, and CPU quotas.
- Same warm-up and measurement durations.

Page cache needs warm-up time. A few-second benchmark reflects cold-cache startup rather than steady state.

### 12.2. Evaluating Results by Objective

| Objective | Priority Metrics |
|---|---|
| Throughput | MB/s, records/s, CPU, disk throughput |
| Produce latency | p95/p99, request queues, GC pauses, disk write latency |
| Fetch latency | p95/p99, page-cache behavior, disk read latency |
| Consumer freshness | Max lag, fetch rate, broker request latency |
| Stability | Full GC, OOM, `memory.events`, ISR/replica lag |
| Cost efficiency | Throughput per GiB RAM/CPU and storage |

A configuration yielding higher throughput yet worse p99 latency or higher OOM risk may be unsuitable for production.

## 13. Practical Scenario: Raising Heap Shrinks Page Cache

Suppose a broker runs in a 32 GiB container. Initially:
- `-Xmx` = 6 GiB.
- Post-GC heap stabilizes around 3 GiB.
- Native/non-heap is roughly 4 GiB.
- File cache is roughly 16 GiB.
- Kernel, sockets, and agents take roughly 3 GiB.
- Roughly 3 GiB headroom remains.

Operators raise `-Xmx` to 14 GiB after seeing pre-GC heap used briefly touch 5 GiB. After rollout:
- Committed and resident heap expand.
- File cache is reclaimed.
- Consumer replays read older data heavily.
- Disk reads spike.
- Fetch latency and consumer lag climb.
- GC pauses barely change because post-GC heap was already stable.

The sound fix is checking heap profiles and GC logs. When the post-GC live set remains small, revert `-Xmx` to cover allocation peaks while preserving headroom for file cache. Then re-run the replay benchmark and compare disk reads, fetch latency, consumer lag, and GC metrics.

Key takeaway: a single pre-GC heap peak does not prove max heap is insufficient. Always examine post-GC heap and page-cache impact.

## 14. Production Checklist

| Item | Verification Question |
|---|---|
| JDK | Does the Kafka version support the running JDK? Are latest patch releases applied? |
| Heap | Are `-Xms`/`-Xmx` sized from live set and allocation peaks? |
| GC | Are GC log rotation and pause percentile dashboards active? |
| G1 | Is G1's adaptive behavior preserved without locking young generation unnecessarily? |
| Native | Are direct buffers, thread stacks, metaspace, and native libraries accounted for? |
| Page cache | Have file cache and read working sets been measured? |
| Container | Does `-Xmx` leave headroom below `memory.max`? |
| Cgroup | Are `memory.current`, `memory.stat`, and `memory.events` monitored? |
| OS | Are `MemAvailable`, swap, PSI, and dirty/writeback monitored? |
| Storage | Are disk latency, queue depth, and utilization monitored? |
| Kafka | Is GC correlated with Produce/Fetch latency, request queues, and replica lag? |
| Benchmark | Were page-cache warm-up and representative workloads used? |
| Recovery | Are OOMKilled and Full GC investigation runbooks ready? |
| Rollback | Can you revert to the pre-tuning heap/GC profile? |

## 15. Anti-Patterns to Avoid

- **Setting `-Xmx` equal to the full memory limit:** leaves no room for native memory, page cache, and kernel.
- **Expanding heap due to high pre-GC heap used:** ignores post-GC heap and live set.
- **Shrinking heap solely to grow page cache:** can trigger GC pressure and Full GCs.
- **Changing multiple GC flags together:** hides the effect of each change.
- **Locking young generation too early:** strips G1's ability to self-tune pauses.
- **Treating `MaxGCPauseMillis` as a hard limit:** the JVM does not guarantee meeting it.
- **Ignoring native memory:** processes can OOM even with stable heaps.
- **Using `free` memory as the sole metric:** Linux proactively uses RAM for page cache.
- **Running `drop_caches` in production:** destroys warm cache and spikes I/O.
- **Triggering uncontrolled heap dumps:** huge dumps spike I/O and disrupt brokers.
- **Reading only GC logs:** misses page-cache reclaim, disk latency, and cgroup throttling.
- **Reading only RSS:** fails to separate anonymous memory, file cache, and kernel memory.

## 16. Quick Diagnostic Runbook

When a broker experiences latency spikes or OOM, gather these within the same time window:

~~~bash
free -h
grep -E 'MemAvailable|Cached|Dirty|Writeback|Swap' /proc/meminfo
vmstat 1
iostat -xz 1
ps -o pid,rss,vsz,comm -p <pid>
cat /proc/<pid>/smaps_rollup
~~~

For cgroup v2, read `memory.current`, `memory.max`, `memory.high`, `memory.events`, and `memory.stat` from the broker's exact cgroup.

For the JVM:

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> VM.flags
jcmd <pid> VM.native_memory summary
~~~

`VM.native_memory` returns useful data only if NMT was enabled at JVM startup.

Then correlate:
- GC pause timestamps vs. Kafka request latency.
- Post-GC heap vs. `-Xmx`.
- RSS and NMT vs. `memory.current`.
- File cache vs. disk read throughput/latency.
- Dirty/writeback vs. disk write latency.
- `memory.events` vs. container throttling or OOM timestamps.
- Replica lag and consumer lag vs. request latency.

Do not raise heap or memory limits before identifying which memory category consumes most of the budget.

## 17. Summary of Operational Choices

| Observation | Priority Investigation Path |
|---|---|
| High post-GC heap, rising Full GC | Live set, allocations, and heap sizing |
| Low heap, high RSS | Native memory, thread stacks, direct buffers, mapped memory |
| Stable heap, shrinking file cache, rising disk reads | Page-cache pressure and container memory limits |
| Low GC pauses yet high latency, throttled CPU | CPU quotas and concurrent GC |
| High dirty/writeback, high disk await | Storage throughput and OS writeback |
| Rising `memory.events` `oom_kill` | Total cgroup memory budget, not just `-Xmx` |

Kafka needs both enough heap for brokers to process requests steadily and enough page cache to read/write logs efficiently. Sound tuning starts by measuring each memory pool, identifying the bottleneck, and adjusting one parameter at a time under control.

## References

- Apache Kafka 4.4 — Java Version: https://kafka.apache.org/44/operations/java-version/
- Apache Kafka 4.4 — Hardware and OS: https://kafka.apache.org/44/operations/hardware-and-os/
- Apache Kafka 4.4 — Monitoring: https://kafka.apache.org/44/operations/monitoring/
- Oracle Java 21 — Garbage-First Garbage Collector Tuning: https://docs.oracle.com/en/java/javase/21/gctuning/garbage-first-garbage-collector-tuning.html
- Oracle Java 21 — Garbage-First Garbage Collector: https://docs.oracle.com/en/java/javase/21/gctuning/garbage-first-g1-garbage-collector1.html
- Linux Kernel — Control Group v2: https://docs.kernel.org/admin-guide/cgroup-v2.html
- Oracle Java — Native Memory Tracking and diagnostic tools: https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html

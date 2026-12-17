# Setting Xms, Xmx, and Reserving Off-Heap Memory

The Java heap is where the JVM allocates most application objects and where the garbage collector (GC) reclaims objects that are no longer referenced. However, the memory consumed by a JVM is not just the heap. Metaspace, code cache, thread stacks, direct buffers, native library memory, internal GC/JIT structures, and monitoring agents all require off-heap memory. When running inside a container, all of these areas compete together against the container's memory limit.

Therefore, `-Xms` and `-Xmx` settings must be chosen within an overall memory budget. `-Xms` specifies the initial heap size, while `-Xmx` sets the maximum heap ceiling. If `-Xmx` is set close to the container's memory limit, the JVM may not even exhaust its heap before being OOMKilled because native memory, thread stacks, or direct buffers push total usage past the limit.

This lesson belongs to **RUNTIME_RESOURCE_MANAGEMENT**: managing CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; configuring timeouts and load limits; and monitoring JVM/container metrics to resolve bottlenecks or leaks. The focus here is sizing the heap and reserving adequate off-heap memory so the JVM runs stably under real load.

## 1. Distinguishing heap from total process memory

The heap is a memory region managed by the JVM to hold ordinary Java objects. GC tracks referenced objects, identifies reclaimable objects, and reuses heap regions. Objects such as DTOs, entities, collections, Strings, and most application data structures normally reside on the heap.

A JVM also uses several other memory regions:

| Memory region | Contents | How to monitor/control |
|---|---|---|
| Java heap | Application objects and arrays | `-Xms`, `-Xmx`, heap metrics, GC logs |
| Metaspace | Class metadata and structures related to class loading | Metaspace metrics, Native Memory Tracking; `-XX:MaxMetaspaceSize` can be set |
| Code cache | Machine code compiled by JIT and runtime code storage | Code cache metrics, `-XX:ReservedCodeCacheSize` |
| Thread stack | Platform thread stacks and per-thread execution data | Thread count, `-Xss`, thread metrics |
| Direct buffer | Off-heap buffers, commonly used for I/O and networking | `BufferPoolMXBean`, `-XX:MaxDirectMemorySize` |
| Native memory | Allocations from JNI, native libraries, allocators, and runtime | Native Memory Tracking, RSS/container metrics |
| GC/JIT/JVM internals | Management tables, GC structures, compiler, and runtime data | NMT, JVM metrics, GC logs |
| Agents and telemetry | Profilers, APM agents, tracing, logging, and monitoring libraries | Agent documentation, process/container metrics |

These regions are not always accounted for or reported identically across the JVM, OS, and container. Heap used is not total RSS; heap committed is not synonymous with RSS; `-Xmx` is the heap limit, not the process memory limit.

A general budgeting model:

\[
\text{Container memory budget}
=
\text{Heap}
+
\text{Non-heap/native}
+
\text{Headroom}
\]

Where:

- **Heap:** the maximum memory portion dedicated to Java objects.
- **Non-heap/native:** metaspace, code cache, stacks, direct buffers, GC/JIT, JNI, agents, and other native regions.
- **Headroom:** reserve capacity for load fluctuations, temporary allocations, thread growth, buffers, page cache, or memory that tools do not fully attribute.

Do not assign the entire memory limit to the heap. Leave enough room for the remaining regions and verify against actual consumption.

## 2. Meaning of Xms and Xmx

Two common heap options on the HotSpot JVM:

| Option | Meaning | Example |
|---|---|---|
| `-Xms` | Initial heap size when the JVM starts | `-Xms512m` |
| `-Xmx` | Maximum heap size the JVM can use | `-Xmx1200m` |

`-Xms` is commonly understood as the initial heap size and minimum heap size under standard HotSpot configuration behavior. `-Xmx` is the heap ceiling. The JVM can adjust the heap within the configured range when GC and ergonomics decide more capacity is needed or space can be shrunk.

Example:

~~~bash
java -Xms512m -Xmx1200m -jar service.jar
~~~

In the example, the heap starts at 512 MiB and can grow up to 1,200 MiB. This is only an illustrative configuration; appropriate values must be based on memory limit, post-GC heap usage, allocation rate, GC pauses, and off-heap budget.

### 2.1. Heap used, committed, and max

When reading JVM metrics, distinguish:

- **Used:** the amount of heap currently holding objects at sampling time.
- **Committed:** the amount of heap the JVM has committed for potential use.
- **Max:** the maximum heap limit, normally corresponding to `-Xmx` if explicitly set.

For example, the heap might report:

| Quantity | Illustrative value |
|---|---:|
| Used | 420 MiB |
| Committed | 768 MiB |
| Max | 1,200 MiB |

This means objects currently use around 420 MiB, the JVM has committed 768 MiB, and it can expand up to 1,200 MiB. These figures do not tell you exact process RSS because committed heap may not be fully resident in RAM, while the process holds additional native regions.

After GC, heap used may drop, yet committed does not necessarily shrink immediately. GC may retain committed regions for reuse on subsequent allocations. Therefore, do not conclude a memory leak merely because committed heap fails to shrink after a GC.

### 2.2. Should Xms equal Xmx or let the JVM resize?

Setting `-Xms` equal to `-Xmx` sets the initial heap size to the heap ceiling. This configuration can stabilize heap sizing and reduce the need to expand the heap while load rises. Some latency-sensitive workloads can benefit when the heap does not have to grow incrementally during processing.

In return, the JVM has less opportunity to start with a smaller heap or shrink according to usage. If each replica has a tight memory limit, setting Xms too high can make multiple instances hold large memory blocks even under low load. This reduces deployment density and native memory headroom.

There is no rule that Xms must always equal Xmx or always be smaller than Xmx. Choose based on:

- Heap level needed right after warm-up.
- Load fluctuations and heap growth rate.
- Latency targets and GC behavior.
- Container memory limit and replica count.
- Heap resizing capabilities of the active collector/JVM.

For services with fluctuating load, you can start with Xms lower than Xmx and observe heap expansion time and GC. For services with steady load and strict latency requirements, consider Xms close to Xmx if the overall budget suffices. Every choice should be load-tested.

## 3. Calculating Xmx from the container memory limit

Suppose a container has a 2 GiB memory limit. Do not set Xmx to 2 GiB because the heap is not the only consumer of memory. Estimate off-heap usage and headroom first, then determine maximum heap.

One way to calculate:

\[
\text{Xmx budget}
\le
\text{Container limit}
-
\text{Non-heap/native budget}
-
\text{Headroom}
\]

Illustrative example for a 2 GiB container:

| Budget item | Planned level |
|---|---:|
| Container memory limit | 2,048 MiB |
| Measured/estimated non-heap/native reserve | 500 MiB |
| Headroom for fluctuations and unattributed usage | 348 MiB |
| Target heap max | 1,200 MiB |
| **Total** | **2,048 MiB** |

In the example, you could begin testing with `-Xmx1200m`. The 500 MiB non-heap/native and 348 MiB headroom figures are illustrative only; they are not default ratios for every JVM. Measure metaspace, code cache, thread stacks, direct buffers, native allocations, agents, and actual container memory.

If non-heap/native grows to 650 MiB under peak load, a 1,200 MiB heap max may no longer fit. Lower Xmx, reduce native memory sources, or raise the memory limit after identifying the cause.

### 3.1. Do not use heap used as the sole basis

If post-GC heap used is only around 400 MiB, that does not mean you can set Xmx to 500 MiB. High load can generate many temporary objects before the next GC; allocation bursts, concurrent requests, and cache data can make heap needs significantly larger.

Inspect:

- Live heap after GC at normal load and peak load.
- Peak heap used between GCs.
- Allocation rate over time.
- GC frequency, pause duration, and concurrent GC activity.
- Concurrent request/task count and payload sizes.
- Heap dumps or allocation profiles when long-retained objects are suspected.

Heap max must be large enough for the application to handle peak workloads without continuously hitting GC thresholds, while still leaving off-heap memory and headroom for the container.

### 3.2. Calculate per replica

Memory limits typically apply per container/replica. If running 5 replicas, each with a 2 GiB limit, the cluster total is 10 GiB, yet each JVM must still fit within its own container's 2 GiB limit.

Do not take total cluster memory and divide Xmx per instance if replicas experience skewed loads. An instance receiving more requests can hit limits first. Track usage per replica, traffic distribution, and autoscaling behavior.

## 4. Budgeting off-heap memory

After choosing heap max, budget off-heap regions according to how the application actually operates.

### 4.1. Metaspace

Metaspace stores class metadata and uses native memory. Consumption depends on loaded class counts, classloaders, frameworks, proxies, dynamic generation, and in-JVM deployments/redeploys.

Monitor:

- Metaspace used/committed.
- Class count and class loading/unloading rates.
- Classloaders still referenced after an application or module is unloaded.
- Metaspace trends across deployment cycles or equivalent load periods.

You can set `-XX:MaxMetaspaceSize` to cap metaspace:

~~~bash
-XX:MaxMetaspaceSize=256m
~~~

This is a cap on metaspace under HotSpot configuration, not an automatic reservation. If set too low, the application may hit `OutOfMemoryError: Metaspace` when needing to load additional classes. Do not use this limit to mask a classloader leak; inspect class count trends and classloader lifecycles.

### 4.2. Code cache

The JIT compiler compiles hot methods into machine code and stores them in the code cache. When the code cache runs short on space, the JVM may restrict or stop certain compilations, degrading performance.

Track code cache used/free and compiler status. Depending on needs, configure:

~~~bash
-XX:ReservedCodeCacheSize=128m
~~~

This value is only an example. Choose based on method count, frameworks, workload, and code cache metrics. Do not shrink code cache too aggressively just to free heap space if the application relies heavily on JIT.

### 4.3. Thread stacks

Each platform thread normally has its own stack. Total stack budget depends on thread count and configured stack size:

\[
\text{Thread stack budget}
\approx
\text{Platform thread count}
\times
\text{Stack size per thread}
\]

For example, 100 platform threads with a 1 MiB stack setting create a nominal stack budget of about 100 MiB. This is a capacity/reservation estimate; actual resident and committed memory can differ depending on the OS and how threads use their stacks.

The `-Xss` option sets stack size per platform thread on HotSpot:

~~~bash
-Xss1m
~~~

Reducing Xss lowers stack budget, though too small a stack can cause `StackOverflowError`, especially with deep call chains or recursion. Increasing Xss increases potential memory per thread. Measure actual thread counts, including framework, GC, JIT, client, and telemetry threads.

Virtual threads have a different stack model than platform threads and should not have their count multiplied by Xss as if each virtual thread holds a fixed native stack. Even so, virtual threads can still hold objects, payloads, contexts, and resources while waiting; large numbers of virtual threads do not eliminate the need to bound concurrency and heap.

### 4.4. Direct buffers

DirectByteBuffer typically allocates memory off-heap for I/O or networking. Off-heap buffers can eliminate certain copies, yet still consume process memory and require lifecycle management.

Monitor via `BufferPoolMXBean`, specifically:

- Count: number of buffers.
- Total capacity: total logical capacity.
- Memory used: memory reported in use by the pool.

You can cap direct memory on HotSpot:

~~~bash
-XX:MaxDirectMemorySize=256m
~~~

This value is illustrative, not a recommended default. Verify whether networking libraries, NIO, drivers, and frameworks use direct buffers. Some libraries manage pools or native allocations through their own mechanisms, so `MaxDirectMemorySize` is not a cap on all native memory.

If direct buffers grow continuously, inspect buffer pools, buffer retention times, cleanup paths, and how libraries release buffers. Do not merely raise the limit before understanding why buffers are retained.

### 4.5. JNI, native libraries, and agents

JNI, compression libraries, cryptography, database drivers, networking libraries, and APM agents can allocate off-heap native memory. Some regions are not fully reflected in heap metrics or BufferPoolMXBean.

You should:

- Check library/agent documentation regarding native memory.
- Monitor RSS or container working set.
- Use Native Memory Tracking when supported by the JVM.
- Compare baselines with agents enabled vs. disabled in a test environment if overhead is suspected.
- Audit lifecycles of native handles, buffers, direct memory, and callback cleanup.

Do not assume any gap between RSS and heap is a leak. That gap can include metaspace, code cache, stacks, direct buffers, native allocators, and page cache. Classify components before concluding.

## 5. Headroom: a reserve not to overlook

Headroom is memory unallocated to the heap or a specific native region. It helps the container withstand fluctuations and allocations that cannot be predicted precisely.

Headroom must absorb:

- Request bursts and larger-than-usual payloads.
- Concurrency spikes or temporary thread increases.
- GC, JIT, and runtime structures scaling with workload.
- Sudden spikes in buffers, native allocations, or agents.
- Discrepancies between JVM metrics and container memory accounting.
- Page cache, kernel memory, or overhead charged to the cgroup depending on environment.

No fixed headroom percentage fits every service. Determine it from load tests, volatility, peak history, and application criticality. Services with large payloads or high concurrent connections often need different reserves than services with steady heaps and minimal native I/O.

One practical approach is starting with generous headroom and narrowing it only when peak-load data proves it safe. Do not treat headroom as a catch-all bin for uninvestigated native memory; measure and classify that usage.

## 6. Choosing fixed heap size vs. container-proportional sizing

There are two common ways to set heap limits.

### 6.1. Absolute sizes

~~~bash
-Xms512m -Xmx1200m
~~~

Advantages:

- Easy to read and predict for a specific container configuration.
- Easy to compare across environments with identical memory limits.
- Easy to budget heap and off-heap portions.

Limitations:

- When memory limits change, values must be reviewed.
- Risk of stale settings after changing replica sizes.
- May be suboptimal when sharing one image across multiple container profiles.

### 6.2. Using JVM-detected RAM percentages

HotSpot provides proportional ergonomics options such as:

~~~bash
-XX:InitialRAMPercentage=25
-XX:MaxRAMPercentage=60
~~~

When `-Xms` is unset, `InitialRAMPercentage` participates in determining initial heap; when `-Xmx` is unset, `MaxRAMPercentage` determines maximum heap as a percentage of RAM the JVM detects as available to it. Explicitly specified `-Xms` or `-Xmx` values take precedence over percentages. Check the JDK version and container support to confirm the JVM detects the memory limit accurately.

The advantage is that configuration adapts when container sizes change. The limitation is that percentages do not automatically understand application-specific non-heap needs. If direct buffers, thread stacks, or agents grow substantially, a heap percentage can still leave insufficient headroom.

Do not add `-Xmx` and `MaxRAMPercentage` together as two independent budgets. When setting absolute heap sizes, Xmx is the explicit ceiling; when using percentages, understand how the JVM computes available RAM and verify actual startup values.

### 6.3. Verifying JVM container awareness

Container-aware ergonomics depend on JDK version, vendor, and runtime flags. On modern JDKs, container support is usually enabled by default, yet must still be verified in the deployment environment. A JVM that fails to recognize the memory limit can size the heap off host RAM and pick an Xmx far too large for the container.

Inspect active JVM flags via:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.info
~~~

Depending on the JDK, output and available flags vary. Check startup logs, `Runtime.getRuntime().maxMemory()`, container limits, and heap max metrics to confirm actual values. Do not rely solely on YAML configuration or environment variables without inspecting the running process.

## 7. Container budgeting example

Suppose a Java service runs in a container with a 2 GiB memory limit. The operations team measures a representative workload and estimates:

- Peak load requires at most around 1,200 MiB of heap.
- Metaspace, code cache, thread stacks, direct buffers, and native/agents require around 500 MiB.
- Roughly 348 MiB of headroom must remain.

Initial configuration could be:

~~~bash
java -Xms512m -Xmx1200m -jar service.jar
~~~

Budget table:

| Component | Illustrative budget | How to verify |
|---|---:|---|
| Heap max | 1,200 MiB | Heap max/committed/used, GC logs |
| Non-heap/native | 500 MiB | Metaspace, code cache, stacks, direct buffers, NMT/RSS |
| Headroom | 348 MiB | Peak container memory and cgroup metrics |
| **Total** | **2,048 MiB** | Container memory usage |

During load testing, if RSS/container memory peaks at 1.95 GiB and repeatedly presses against the limit, the nominal 348 MiB headroom may be insufficient or non-heap/native usage was underestimated. Identify the growing source and adjust Xmx or bound the relevant component.

If post-GC heap used is only 500 MiB while container memory sits at 1.8 GiB, investigate native memory, direct buffers, thread stacks, metaspace, code cache, agents, and memory accounting. Do not raise Xmx simply because the heap looks underused; doing so shrinks headroom and increases OOMKilled risk.

## 8. Measuring memory with JVM tools

### 8.1. MemoryMXBean and MemoryPoolMXBean

`MemoryMXBean` provides an overview of JVM-managed heap and non-heap memory. `MemoryPoolMXBean` exposes individual pools such as Eden, Survivor, Old Gen, Metaspace, or Code Cache depending on collector/JVM.

Example:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;

MemoryUsage heap = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
System.out.printf(
        "heap used=%d committed=%d max=%d%n",
        heap.getUsed(), heap.getCommitted(), heap.getMax()
);

for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
    MemoryUsage usage = pool.getUsage();
    if (usage == null) {
        continue;
    }
    System.out.printf(
            "%s used=%d committed=%d max=%d%n",
            pool.getName(),
            usage.getUsed(),
            usage.getCommitted(),
            usage.getMax()
    );
}
~~~

`max` may be undefined (`-1`) for certain pools or JVMs. Do not assume every pool has a fixed limit. Pool names and partitions depend on the collector and JVM version.

### 8.2. BufferPoolMXBean

`BufferPoolMXBean` helps track buffer pools, commonly `direct` and `mapped`:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
            "%s count=%d capacity=%d memoryUsed=%d%n",
            pool.getName(),
            pool.getCount(),
            pool.getTotalCapacity(),
            pool.getMemoryUsed()
    );
}
~~~

These values are useful for spotting direct/mapped buffer trends, though they do not cover every native allocation in the process.

### 8.3. Native Memory Tracking

HotSpot's Native Memory Tracking (NMT) can classify a portion of native memory into categories such as Java Heap, Class, Thread, Code, GC, Compiler, and Internal. NMT must be enabled at JVM startup:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Then it can be queried via:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

Or use detail mode when deeper insight is needed, depending on overhead and environment:

~~~bash
-XX:NativeMemoryTracking=detail
~~~

NMT carries overhead and does not track every allocation made by every native library or kernel mechanism. Use it to categorize what the JVM knows about, then reconcile against RSS/container metrics. Do not treat total NMT as an absolute measure of all memory billed to the container.

### 8.4. GC logs

GC logs reveal collection activity, heap before/after GC, pause durations, and related events. On modern JDKs, unified logging is typically configured with:

~~~bash
-Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags
~~~

Unified logging syntax and capabilities depend on the JDK version; JDK 8 uses different GC logging flags. Logs need timestamps to correlate with request latency, CPU, container memory, and OOM events.

Do not enable verbose logging without managing file size. Configure rotation or log forwarding according to your deployment environment to avoid adding disk pressure.

## 9. Reading GC and heap signals to tune Xms/Xmx

Metrics must be read together:

| Signal | Possible meaning | Remediation direction |
|---|---|---|
| Heap used rises but drops cleanly after GC | Allocation rising with load, GC still reclaiming | Monitor allocation rate and pauses; not enough to conclude a leak |
| Post-GC live heap climbs continuously under equivalent load | Objects retained too long, cache/queue growing, or leak | Heap dump, dominator tree, retained references |
| Heap repeatedly nears Xmx and GCs are frequent | Heap budget too low, high allocation, or long-lived objects | Profiling, cap payload/concurrency, review Xmx vs. container |
| GC pauses grow despite heap having headroom | Collector, object promotion, allocation pattern, or CPU pressure | Inspect GC logs/JFR and CPU throttling |
| RSS climbs while heap stays stable | Native/direct buffers, stacks, metaspace, code cache, or agents | NMT, BufferPoolMXBean, thread count, and native libraries |
| Metaspace grows with class count | Increased class loading or classloader retaining metadata | Inspect classloaders and dynamic class generation |
| Direct memory scales with connection count | Networking buffers or pools being held | Check buffer pools, connection lifecycles, and direct memory limit |
| OOMKilled before heap hits Xmx | Total container memory exceeded limit | Reconcile RSS/cgroup, native memory, and headroom |

### 9.1. When to increase Xmx?

Increasing Xmx can make sense when:

- Post-GC live heap and peak heap show the legitimate workload needs more heap.
- The container has verified remaining headroom.
- Non-heap/native memory has been measured and shows no abnormal trend.
- GC logs show genuine heap pressure rather than primarily CPU throttling or I/O.

Increasing Xmx does not solve a memory leak. If objects remain referenced, a larger heap only delays memory exhaustion and can make full GCs heavier.

### 9.2. When to decrease Xmx?

Decreasing Xmx can be appropriate if heap max occupies too much container memory while live heap and peak workload retain large headroom. However, load-test to verify GC does not become overly frequent or break pause SLAs.

Do not reduce Xmx solely because average heap used is low. Examine peak allocation, live set, concurrency, batches, and peak load.

### 9.3. When to adjust Xms?

If frequent heap expansion during load ramp-up causes latency variance, you can raise Xms closer to the heap needed after warm-up. If containers need to conserve memory at low load, keep Xms below Xmx so the JVM has room to resize.

Xms does not replace concurrency limits or payload limits. If one request retains an overly large object graph, raising initial heap merely lets the problem persist longer.

## 10. Reserving off-heap memory tied to threads, connections, and buffers

Off-heap budgets are not just a fixed percentage. They must tie back to runtime configuration:

- **Threads:** adding workers increases stacks and object contexts; bound executors and thread counts.
- **Connections:** many connections can create socket buffers, direct buffers, and management objects; set pool max and timeouts.
- **Network buffers:** control direct memory, buffer pools, and buffer retention time.
- **Caches:** caches normally live on-heap or off-heap; set maximum size/weight and eviction.
- **Telemetry:** agents can hold buffers, queues, and native allocations; bound export queues and sampling.
- **GC/JIT:** cost depends on heap size, collector, workload, and thread count; verify via GC logs/JFR.

Changing one area can enlarge another. For instance, adding workers may cut queue wait while raising stacks, in-flight payloads, connections, and direct buffers. Therefore, when raising concurrency, inspect total memory and container peaks.

## 11. Verifying inside containers

Containers have memory limits and can be terminated by the kernel when memory accounting exceeds thresholds. JVM metrics do not always align with memory usage reported by the container runtime.

Monitor:

- Current/working-set container memory and memory limit.
- Process RSS and trends over time.
- Heap used, committed, max, and live heap after GC.
- Metaspace, code cache, and direct buffers.
- Thread count and stack configuration.
- NMT summary if enabled.
- OOM events, restart counts, and exit reasons.

If a container runs multiple processes, sidecars, or out-of-JVM agents, the memory limit is a shared budget across all components in the container. Factor them into planning or split containers if isolation is required.

When a JVM runs in Kubernetes or another container platform, verify memory request and memory limit are set properly. Request affects scheduling; limit is the memory ceiling the container is allowed to use. Do not confuse these two values.

## 12. Process for choosing and verifying Xms/Xmx

Apply the following process for each deployment profile:

1. **Identify the memory limit:** obtain the actual container value, calculate per replica, and check whether sidecars/other processes share the limit.
2. **Measure the baseline:** collect heap used/committed/max, RSS, metaspace, code cache, direct buffers, thread counts, and GC logs at normal load.
3. **Run a representative workload:** warm up the JVM, then run target load, peak load, batches, and large-payload requests.
4. **Measure live set and allocation:** inspect post-GC heap, peak usage, allocation rate, and long-retained objects.
5. **Budget non-heap memory:** estimate thread stacks, metaspace, code cache, direct buffers, native libraries, GC/JIT, and telemetry.
6. **Choose headroom:** set aside reserve for bursts and measurement error; never allocate 100% of the memory limit.
7. **Choose Xmx:** take what remains after non-heap/native and headroom, then test to confirm GC and latency meet goals.
8. **Choose Xms:** balance heap expansion overhead, latency, and low-load footprint.
9. **Verify JVM/container:** inspect running flags, actual heap max, container memory, and NMT/GC logs.
10. **Overload test:** increase concurrency, payloads, direct buffers, and thread counts in a test environment to confirm headroom holds and no OOMKilled occurs.
11. **Document configuration per environment:** record Xms/Xmx, memory limit, JDK, collector, agents, and benchmark results for reproducibility.

After any change to JDK, GC, networking libraries, APM agents, worker counts, or memory limits, re-evaluate the budget. Off-heap components can shift even when business code is untouched.

## 13. Common mistakes

1. **Setting Xmx equal to the memory limit:** leaves no room for metaspace, stacks, direct buffers, native memory, and headroom.
2. **Treating Xms as memory currently used by the app:** Xms is initial heap size; used, committed, and RSS are distinct quantities.
3. **Equating heap committed with RSS:** JVM and container memory accounting have different scopes.
4. **Increasing Xmx to cure a memory leak:** retained objects stay alive and eventually exhaust the heap anyway.
5. **Lowering Xmx based on average heap used:** ignores peak allocation, live set, and peak traffic.
6. **Setting Xms equal to Xmx without considering footprint:** can reduce resizing flexibility and container headroom.
7. **Ignoring thread stacks:** large thread counts can consume significant native memory.
8. **Treating MaxDirectMemorySize as a cap for all native memory:** JNI and native libraries can allocate outside that scope.
9. **Setting MaxMetaspaceSize too low:** causes `OutOfMemoryError: Metaspace` when the app loads classes.
10. **Using MaxRAMPercentage without verifying container support:** the JVM may detect available RAM differently than expected.
11. **Omitting sidecars/agents:** container memory limits may be shared with other processes.
12. **Leaving zero headroom:** minor fluctuations can push the container over its limit and trigger OOMKilled.

## 14. Completion criteria

A reliable heap configuration and memory budget must satisfy:

- Xms and Xmx are properly understood and sized for the workload.
- Xmx is below the memory limit by enough to reserve non-heap/native memory and headroom.
- Heap used, committed, max, and RSS are distinguished on dashboards.
- Metaspace, code cache, thread stacks, and direct buffers have monitoring metrics.
- Native allocations, agents, and sidecars are included in the container budget.
- Headroom is derived from peak load and variance, not guessed arbitrarily.
- Container-aware ergonomics and actual heap limits are verified on the running JDK.
- GC logs, NMT, and JVM metrics suffice to diagnose RSS growth or abnormal GC.
- Combined load tests confirm zero OOMKilled events, with GC pauses and latency within targets.
- Configuration is re-evaluated whenever JDK, collector, libraries, agents, or container sizes change.

`-Xms` and `-Xmx` are two vital controls for the Java heap, yet they govern only part of the runtime budget. By also accounting for metaspace, code cache, thread stacks, direct buffers, native memory, and headroom, and reconciling JVM metrics against the container, operations teams can size the heap appropriately while preserving sufficient memory for off-heap work and preventing process/container-level OOMs.
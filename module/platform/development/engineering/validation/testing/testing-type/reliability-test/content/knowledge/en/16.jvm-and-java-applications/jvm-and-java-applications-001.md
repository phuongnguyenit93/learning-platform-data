# Heap Leaks, Native Memory, and RSS Over Time

A Java application may show little heap growth after each garbage collection (GC), yet its resident process memory continues to climb steadily until the container is OOM-killed. In another case, heap used increases across load cycles, and GC runs more frequently without reclaiming most objects. Both symptoms are loosely referred to as a "memory leak" in operational reports, but their root causes and investigation methods differ.

For reliability testing, at least three perspectives must be monitored:

- **Java heap:** the memory region managed by the JVM for Java objects.
- **Native memory:** memory outside the Java heap, allocated by the JVM, native libraries, JNI, the allocator, or the operating system.
- **RSS (Resident Set Size):** the amount of a process's memory pages currently resident in RAM as measured by the operating system.

Heap, native memory, and RSS are related but not identical. The `-Xmx` flag limits the maximum Java heap, not the total process memory limit. A JVM whose heap remains under its limit can still exceed its container memory limit due to metaspace, thread stacks, direct buffers, code cache, native libraries, or other allocations.

This lesson belongs to the **JVM and Java Applications** chapter of the **reliability testing** module, focusing on **Heap Leaks, Native Memory, and RSS Over Time**. The objective is to design long-running measurements, distinguish normal growth from leaks, identify sources of memory growth, and prove that the application recovers after load or restart. Results must be tied to memory SLI/SLOs, container limits, stability windows, and evidence of avoiding OOM during soak tests.

## 1. Distinguishing Heap, Native Memory, Virtual Memory, and RSS

### 1.1. Java Heap

The Java heap is the region the JVM uses to allocate most Java objects. Its regions and management depend on the garbage collector:
- Eden and survivor spaces in generational collectors.
- Old generation or equivalent region holding long-lived objects.
- Region-based heap in G1.
- Heap regions and allocation spaces according to the selected collector.

Common metrics:
- **Heap used:** the amount of heap currently in use at the time of measurement.
- **Heap committed:** the amount of heap the JVM has committed and made ready for use.
- **Heap max:** the maximum heap limit per configuration/runtime.
- **Post-GC used:** the amount of heap still retained after GC completes.

Heap used can rise during an allocation cycle and drop after GC. A notable leak trend is post-GC used rising across multiple equivalent load cycles without reaching a plateau.

### 1.2. Native Memory

Native memory is memory not located inside the Java heap. Common sources include:
- Metaspace storing class metadata.
- Compressed class space.
- JIT code cache.
- Thread stacks.
- Direct byte buffers and mapped buffers.
- JNI and native libraries.
- GC structures, compiler, symbol tables, and JVM internal structures.
- Native allocator arenas, fragmentation, and memory retained by the allocator.

Native memory can grow even when heap used is stable. For example, each new thread created may allocate a native stack; each direct buffer created may allocate an off-heap region; unreleased classloaders can retain metadata in metaspace.

### 1.3. Virtual Memory and RSS

- **Virtual size / virtual address space:** the address space the process has mapped or reserved. It can be significantly larger than the amount of RAM actually resident.
- **RSS:** pages currently resident in RAM and charged to the process according to OS rules.
- **PSS:** proportional allocation of shared pages across processes, useful when you want to avoid attributing the entirety of shared pages to each process.
- **Private bytes / private dirty:** private memory regions of the process, depending on the tool and OS.

RSS is not a simple sum of heap used and native metrics. Heap committed may include pages that are not yet resident; shared libraries may be counted in RSS; the allocator may retain freed pages for reuse; memory mappings and file-backed pages may appear in their own ways.

### 1.4. Comparison Table

| Perspective | What Does It Measure? | How a Leak Typically Manifests |
|---|---|---|
| Heap used | Objects currently occupying the heap | Post-GC baseline increases |
| Heap committed | Heap committed by the JVM | Rises then plateaus, or continues rising |
| Metaspace | Class metadata | Increases alongside class/classloader count |
| Direct buffer | Off-heap buffers | Direct memory used increases |
| Thread count/stack | Number of threads and native stacks | Thread count increases or does not decrease |
| NMT | Native allocation categories tracked by the JVM | A category grows across baseline diffs |
| RSS | Resident pages of the process | Working set grows over time |
| Container memory | Memory charged to the cgroup/container | Approaches the limit despite heap headroom |

Do not conclude the leak source from a single metric. Correlate heap, native, process, and container metrics along the same timeline.

## 2. Normal Memory Growth vs. Leaks

Not every upward curve is a leak.

### 2.1. Warm-Up and Cache Growth

After startup, an application may:
- Load classes and create metadata.
- JIT-compile frequently executed methods.
- Initialize connection pools.
- Populate caches.
- Create worker threads.
- Allocate buffers for reuse.
- Increase heap committed as load increases.

If the workload and caches are bounded, memory typically approaches a plateau. An unbounded cache or continuously growing key cardinality can turn warm-up into a logical leak.

### 2.2. Allocation Churn

A high allocation rate can cause GC to run frequently without necessarily creating a leak. If short-lived objects are reclaimed and post-GC used returns near the baseline, the issue may be allocation pressure or throughput rather than a retained-memory leak.

Monitor:
- Allocation bytes/sec.
- Object allocation rate by class.
- GC frequency and pause duration.
- Post-GC heap used.
- Application throughput and latency.

### 2.3. Leaks Over Time

A leak typically exhibits one or more signs:
- Post-GC heap baseline increases continuously.
- Live object count grows with the number of requests or cycles.
- A collection/static map retains objects that are no longer needed.
- Classloader or class count grows without bound.
- Direct buffer used increases and does not decrease.
- Thread count increases with each processing cycle.
- A native category or RSS increases steadily despite repeated identical workloads.
- After load stops, memory does not return to a stable region.

### 2.4. Plateau and Slope

A soak test should distinguish:
- **Warm-up phase:** expected initial growth.
- **Steady-state phase:** stable workload, memory oscillates within a bounded band.
- **Leak phase:** baseline trends upward over time or per operation count.
- **Recovery phase:** after stopping load or removing a fault, does memory decrease or reach a new plateau?

A plateau higher than the initial baseline is not necessarily a leak; caches may have been populated. A plateau that keeps shifting upward after each identical workload cycle is a signal that requires investigation.

## 3. Reading Heap Metrics Correctly

### 3.1. Used, Committed, and Max

Suppose a JVM has:
- Heap max: 4 GiB.
- Heap committed: 3 GiB.
- Heap used before GC: 2.7 GiB.
- Heap used after GC: 1.4 GiB.

The difference between pre-GC and post-GC reflects reclaimable objects during that GC cycle, but does not tell you which objects are retained. Heap committed is not the byte count of live objects; the JVM can retain committed heap for reuse.

Do not use heap committed as proof of a leak if you only observe it growing during warm-up. Track post-GC used and class/object retention.

### 3.2. Post-GC Baseline

Measuring after equivalent GC cycles reduces noise from temporary objects. However:
- Do not force continuous full GCs in production just to create a baseline curve.
- Full GCs can alter behavior and pauses.
- Some objects remain reachable due to valid caches or in-flight work.
- Concurrent collectors may have moments where metrics do not reflect the final state.
- Comparisons require the same workload, timing, and application state.

In controlled tests, snapshots can be taken after a quiescence point and a completed GC cycle. Document how snapshots are taken so runs can be compared.

### 3.3. Heap Occupancy and GC

Monitor:
- Allocation rate.
- Live data size after GC.
- Old-generation occupancy.
- GC pause p95/p99.
- GC frequency.
- Promotion rate.
- Humongous allocations if using G1.
- Evacuation failure or allocation failure.
- Time spent in GC.

An application may not leak, yet allocation churn can cause CPU to be heavily consumed by GC. Conversely, a leak can grow slowly and not yet cause obvious GC pressure in a short test.

## 4. Common Heap Leak Patterns

### 4.1. Unbounded Collections

Examples:
- A static Map retaining every request ID.
- A List storing history without retention limits.
- A cache without size/TTL limits.
- A registry retaining deregistered listeners.
- An in-memory retry queue without a cap.

Objects remain reachable, so GC cannot reclaim them.

### 4.2. Listeners, Callbacks, and Subscriptions

A component registers a listener with a singleton/event bus and is later disposed without unregistering. The listener holds references to a large object graph, keeping the entire session/request state alive.

Check:
- Register/unregister pairs.
- Listener count across the lifecycle.
- Reference chains from static roots.
- Subscription cancellation on timeout/cancel.

### 4.3. ThreadLocal and Thread Pools

Thread pools reuse threads. If a ThreadLocal holds a request context, security context, or buffer and `remove()` is not called, data can outlive the request.

Check:
- ThreadLocal values.
- Thread pool lifecycle.
- Context cleanup in `finally`.
- Worker thread reuse across multiple requests.
- Classloader references from threads.

### 4.4. Classloader Leaks

Application servers, plugins, or hot-reload mechanisms may create new classloaders while old classloaders are still retained by:
- Static references.
- Thread context classloaders.
- ThreadLocals.
- Timers/tasks.
- Logging framework registries.
- JDBC drivers or MBean registrations.
- Native callbacks.

Signs:
- Loaded class count increases after each redeploy.
- Metaspace grows.
- Classloaders are not collected.
- Heap dumps show reference paths to old classloaders.

### 4.5. Object Caches and Sessions

Caches/sessions may be valid but lack eviction, TTL, or cardinality bounds. Distinguish:
- Cache hits/misses.
- Entry count.
- Weight/size.
- Expiry.
- Eviction count.
- Key cardinality per tenant.
- Object retention size.

Cache growth with traffic does not equate to a leak if bounds exist and eviction works.

## 5. Native Memory: Sources to Investigate

### 5.1. Metaspace and Class Metadata

Metaspace stores class metadata. Growth can come from:
- Dynamic class generation.
- Proxy/lambda generation in certain patterns.
- Repeated creation of new classloaders.
- Hot reload/deployment failing to release old loaders.
- Frameworks scanning/generating classes per request or tenant.

Metrics:
- Metaspace used/committed.
- Compressed class space.
- Loaded/unloaded class count.
- Classloader count if instrumented.
- NMT categories Class and Class space.

A one-time class count increase during warm-up can be normal. Growth per tenant/request/redeploy without unloading is a signal to investigate.

### 5.2. Direct ByteBuffers and Mapped Buffers

`ByteBuffer.allocateDirect()` allocates memory outside the heap. The buffer object on the heap only holds a reference/metadata; the large data region resides off-heap.

Signs:
- Heap used is relatively stable.
- Direct buffer pool used increases.
- RSS increases.
- Buffers are not freed due to live references or delayed cleanup.
- The application keeps buffers in an unbounded pool.

Monitor `BufferPoolMXBean` for pools such as direct and mapped:
- Count.
- Memory used.
- Total capacity.

Direct memory limits can be controlled by JVM options such as `MaxDirectMemorySize` depending on the runtime. Do not assume this limit covers every native allocation.

### 5.3. Thread Stacks

Each platform thread typically has a native stack reserved/committed according to the runtime and OS. Rising thread counts can increase native memory and RSS.

Monitor:
- Live thread count.
- Peak thread count.
- Thread creation rate.
- Thread stack configuration (`Xss`).
- Thread dumps and thread owners.
- Executor queue/worker lifecycle.

A pool that spawns workers under load without a bound can drive up thread count and stack memory. Virtual threads have a different stack model from platform threads; do not mechanically multiply platform thread stack size by virtual thread count.

### 5.4. JNI and Native Libraries

JNI or native libraries can allocate via `malloc`, `mmap`, or a custom allocator. Common bugs:
- Allocating without freeing.
- Freeing on a code branch that is not executed.
- Unclear ownership transfer.
- Lost native handles.
- Callbacks holding native resources.
- Native buffers cached without bounds.
- Libraries whose allocator arenas retain pages for reuse.

NMT does not necessarily track every allocation from third-party libraries or every OS-allocated region. If RSS grows while NMT cannot explain it, use appropriate native/OS profilers and inspect JNI libraries.

### 5.5. JIT Code Cache and JVM Internal Structures

The JIT compiler generates machine code in the code cache. The JVM also needs native structures for GC, compiler, symbols, monitoring, and runtime. These can grow during warm-up or when a workload produces a lot of code/metadata.

Monitor:
- Code cache used/free.
- Compilation count.
- NMT Code, Compiler, GC, Internal, Class.
- JVM version and collector configuration.

Do not attribute all native growth to an application leak. Compare by phase and against a post-warm-up baseline.

### 5.6. Allocator Fragmentation and Retained Pages

A freed native allocation does not imply RSS drops immediately. The allocator may keep memory arenas for reuse; pages may remain resident or become fragmented so they cannot be returned to the OS.

Distinguish:
- Live native allocations keep increasing: suspect a leak.
- Allocations are freed but retained by the allocator: retained/fragmented memory.
- RSS drops slowly or does not drop, yet subsequent workloads reuse that region: possible allocator behavior.
- RSS keeps climbing across identical workload cycles: deeper investigation required.

Compare live allocation profilers, allocator stats, NMT, and RSS rather than concluding from RSS alone.

## 6. RSS and Container Memory Over Time

### 6.1. RSS Is an Aggregate Signal

RSS can grow due to:
- Heap pages touched for the first time.
- Direct buffers.
- Thread stacks.
- Metaspace/code cache.
- JNI/native library allocations.
- Shared library mappings.
- File-backed mappings.
- Allocator retaining resident pages.

RSS rising during warm-up can be normal. What needs observation is the post-warm-up slope, plateau level, headroom relative to the limit, and response when load drops.

### 6.2. Container Memory Limits

In a container, a process can be OOM-killed when cgroup memory hits the limit even if the Java heap has not reached `Xmx`. Beyond the JVM, a container may also run sidecars, agents, or auxiliary processes.

Monitor:
- Container memory current/working set per platform.
- Memory limit.
- Memory events/OOM kill count.
- Process RSS and PSS.
- Heap used/committed/max.
- Native categories.
- Sidecar/agent memory.
- File cache and cgroup memory accounting.

With cgroup v2, files such as `memory.current`, `memory.max`, `memory.events`, and `memory.stat` can provide information. Exact names and semantics must be verified against the runtime/container platform.

### 6.3. Headroom

Do not configure `Xmx` equal to the entire container limit. Leave room for:
- Metaspace and class space.
- Thread stacks.
- Direct/mapped buffers.
- Code cache.
- GC/JIT/JVM native structures.
- JNI/native libraries.
- Agents/profilers/sidecars if running in the same container.
- Memory accounting and burst headroom.

An illustrative budget:

| Component | Example Budget |
|---|---:|
| Java heap max | 4 GiB |
| Metaspace/class metadata | 0.5 GiB |
| Direct/mapped buffers | 0.75 GiB |
| Thread stacks | 0.5 GiB |
| Code cache and JVM native | 0.5 GiB |
| JNI/native libraries/allocator | 0.75 GiB |
| Headroom | 1 GiB |
| Total container budget | 8 GiB |

This is only a planning example, not an exact RSS addition formula. Groups may overlap or be accounted for differently. Measure on the actual runtime and maintain headroom against peak, not just average.

## 7. Tools for Measuring Heap and Native Memory

### 7.1. JVM Metrics via JMX/MXBeans

You can collect:
- `MemoryMXBean`: heap/non-heap usage.
- `MemoryPoolMXBean`: per memory pool.
- `BufferPoolMXBean`: direct/mapped buffers.
- `ThreadMXBean`: live/peak thread count.
- `ClassLoadingMXBean`: loaded/unloaded class count.
- Garbage Collector MXBeans: collection count/time.

Strengths:
- Easy to scrape periodically.
- Suitable for dashboards and soak trends.
- Can be correlated with application metrics.

Limitations:
- Does not show full object retention paths.
- Non-heap is not equivalent to all native memory.
- Some pools and metrics vary by JVM/collector.

### 7.2. jcmd

Useful commands:
- `jcmd <pid> GC.heap_info`: heap information.
- `jcmd <pid> GC.class_histogram`: class/object histogram.
- `jcmd <pid> GC.heap_dump <file>`: heap dump for analysis.
- `jcmd <pid> VM.native_memory summary`: NMT summary if enabled.
- `jcmd <pid> VM.native_memory detail`: NMT details if enabled at the appropriate level.
- `jcmd <pid> VM.native_memory baseline`: create a baseline.
- `jcmd <pid> VM.native_memory summary.diff`: compare against the baseline.
- `jcmd <pid> Thread.print`: thread dump.
- `jcmd <pid> JFR.start ...`: start Java Flight Recorder per supported configuration.

Diagnostic commands can cause pauses, produce large files, or add overhead. Run them in test environments and assess impact before using on sensitive systems.

### 7.3. Native Memory Tracking (NMT)

NMT must be enabled at JVM startup, for example:
- `-XX:NativeMemoryTracking=summary`
- `-XX:NativeMemoryTracking=detail`

Once enabled, you can take a baseline and then capture `summary.diff` to see which categories grew. `detail` provides more information but incurs higher overhead than `summary`.

NMT tracks native allocation categories known to HotSpot/JVM. It is not a comprehensive counter for every allocation in every native library or all OS memory accounting. If RSS grows while NMT does not grow correspondingly, continue checking direct buffers, JNI, allocator, mappings, and container metrics.

### 7.4. Heap Dumps and Dominator Trees

Heap dumps help find objects retaining memory:
- Histogram shows which classes have the most instances/bytes.
- Dominator tree shows which objects retain the bulk of the retained heap.
- GC roots and reference paths explain why objects remain reachable.
- Comparison between two dumps reveals retained object growth.

Capture dumps at equivalent times after warm-up and after multiple workload cycles. Heap dumps may contain sensitive data; store and share them according to appropriate policies.

### 7.5. Java Flight Recorder (JFR)

JFR helps observe:
- Allocation events.
- Object allocation samples.
- GC pauses and heap summaries.
- Thread allocation/CPU.
- Class loading.
- Locks and thread activity.
- File/socket/native-related events depending on JDK and event configuration.

JFR allocation profiling is useful for finding where objects are created; heap dumps are useful for finding which objects are retained. These are two different questions.

### 7.6. OS and Container Tools

Depending on the operating system:
- Linux: `/proc/<pid>/status`, `/proc/<pid>/smaps_rollup`, `pmap`, `ps`, `top`.
- Linux/container: cgroup memory files and container runtime metrics.
- Windows: Process Working Set, Private Bytes, commit size, and performance counters.
- macOS: Activity Monitor, `vmmap`, and process memory tools.

Metric names are not uniform across OSes. When comparing, document the tool, field, and semantics instead of calling everything RSS.

## 8. Heap Leak Investigation Workflow

### Step 1: Confirm the Trend

Collect heap used, committed, max, GC count/time, and post-GC baseline. Compare equivalent workload windows. Verify that metrics were not reset by process restarts.

### Step 2: Reproduce the Workload

Use the same:
- Build/config.
- Dataset and seed.
- Request mix.
- Arrival rate/concurrency.
- Warm-up duration.
- Test duration.
- Cache state.
- GC configuration.

If the workload changes between runs, post-GC heap baseline comparisons can be misleading.

### Step 3: Capture Heap Snapshots

Capture histograms or heap dumps after warm-up and after a number of equivalent cycles. Do not compare only total heap; compare:
- Instance count by class.
- Shallow size and retained size.
- Dominators.
- GC root paths.
- Collection/cache/listener/thread-local growth.

### Step 4: Find the Retaining Owner

Follow reference paths:
- Static fields.
- Singleton registries.
- ThreadLocal.
- Listeners/subscriptions.
- Caches/maps/lists.
- Classloaders.
- Executor/task queues.
- In-flight requests or incomplete futures.

Determine whether the objects should have been freed after the request/session/task completed.

### Step 5: Fix and Verify

After fixing:
- Re-run the same workload.
- Compare the post-GC baseline.
- Verify retained object counts stabilize.
- Check that throughput and latency do not degrade.
- Run long enough for the previous leak slope to have an opportunity to appear.
- Check cleanup on cancellation, timeout, and process shutdown.

## 9. Native Memory and RSS Growth Investigation Workflow

### Step 1: Correlate the Timeline

At the same timestamps, collect:
- RSS/PSS or working set.
- Container memory current/limit.
- Heap used/committed.
- Metaspace/code cache.
- Direct/mapped buffer pools.
- Thread count.
- NMT summary/diff.
- Class count and GC events.

### Step 2: Identify the Growing Component

- Heap grows alongside RSS: check for an object retention leak.
- Direct buffers grow: check allocation/release and pool limits.
- Metaspace grows alongside classloader count: check dynamic class loading/unloading.
- Thread count grows: check thread lifecycle and executor bounds.
- An NMT category grows: identify the allocation stack/category.
- RSS grows while heap/NMT remain stable: check JNI, allocator, memory mappings, shared/file pages, and OS accounting.

### Step 3: Use Baseline Diffs

Enable NMT from startup in the test build. Take a baseline after warm-up, run the workload, then capture summary diffs at intervals. Compare which categories changed.

Do not compare NMT snapshots from two different processes without standardizing the build, JVM flags, and startup phase.

### Step 4: Check Allocation/Free Behavior

If JNI or native libraries are involved:
- Check allocate/free pairs.
- Check all error/exception paths.
- Check ownership transfer.
- Use a native allocation profiler or sanitizer in an appropriate environment.
- Check allocator statistics and fragmentation.
- Verify whether memory is reused across repeated workloads.

### Step 5: Verify After Load Reduction

Stop or reduce the workload on schedule:
- Heap may drop after GC.
- Direct buffer pool may drop when buffers are released/processed by the cleaner.
- Thread count may drop if pools have an idle timeout.
- RSS may not drop immediately because the allocator retains pages.
- Container memory may still hold file cache.

Assess whether memory reaches a safe plateau and subsequent workloads do not continue shifting the baseline upward. RSS is not required to return to the exact startup value if the allocator intentionally retains memory for reuse.

## 10. Distinguishing Leaks, Cache Growth, and Allocator Retention

| Observation | Hypothesis | How to Verify |
|---|---|---|
| Post-GC heap rises continuously | Heap retention leak | Heap dump, dominators, GC roots |
| Heap stable, direct pool rises | Direct buffer retention | `BufferPoolMXBean`, owner/references |
| Heap stable, thread count rises | Thread leak | Thread dump, executor lifecycle |
| Metaspace rises after each redeploy | Classloader leak | Classloader references, class unloading |
| RSS rises then plateaus after warm-up | Warm-up/allocator reserve | Repeat workload and compare plateaus |
| RSS rises, NMT stable | JNI/allocator/mapping/OS memory | Native profiler, smaps, library audit |
| RSS stays high after load but live allocations drop | Allocator retaining pages | Allocator stats, workload reuse |
| Heap and RSS both grow with cache entries | Unbounded cache | Entry count, eviction, retained heap |

A sound diagnosis may conclude "unexplained native allocation growth" rather than mislabeling it as a heap leak. Keep hypotheses open until supported by evidence.

## 11. Designing Soak Tests for Memory Reliability

### 11.1. Phases

1. **Startup:** start the process and record memory baseline.
2. **Warm-up:** run sufficient workload to load classes, JIT-compile, and populate caches.
3. **Steady load:** sustain a representative profile for an extended duration.
4. **Peak/burst:** apply controlled load spikes to test allocation and memory headroom.
5. **Idle/recovery:** reduce or stop load and observe cleanup.
6. **Repeat cycle:** re-run the same profile to detect baseline drift.
7. **Restart cycle:** restart the process on schedule and verify state/recovery if required by the test.

Do not merge warm-up into the steady-state trend when the goal is measuring slow leaks.

### 11.2. Workload Diversity

Cover:
- Common and uncommon request paths.
- Small and large payloads.
- Multiple tenants/key cardinalities.
- Long-lived sessions and short-lived requests.
- Timeouts/cancellations.
- Error/retry paths.
- Streaming or large buffers if applicable.
- Redeploy/restart if supported by the application.
- Concurrency and bursts.

A workload that only hits a warm cache can miss leaks in error paths or request cancellation.

### 11.3. Measuring by Operation and by Time

In addition to time, record memory against:
- Number of logical requests.
- Number of messages.
- Number of sessions created/destroyed.
- Number of connections opened/closed.
- Number of classloaders/redeploys.
- Number of direct buffers allocated/freed.
- Number of threads created/destroyed.

If memory grows with operation count rather than wall-clock time, you can quantify the leak rate per operation.

## 12. Quantifying Memory Growth

### 12.1. Slope Over Time

Within the steady-state window, estimate the trend:

\[
s_t = \frac{M_{end}-M_{start}}{\Delta t}
\]

Where `M` can be post-GC heap, direct memory, or RSS. Units can be MiB/hour.

### 12.2. Growth Per Operation

Given `N` logical operations:

\[
s_o = \frac{M_{end}-M_{start}}{N}
\]

Units are bytes/operation or KiB/1,000 operations. This metric is useful when runs have different load rates.

### 12.3. Multi-Cycle Baseline Comparison

Capture a baseline after each cycle with identical workload. If the baseline rises:
- Check whether warm-up was incomplete.
- Check cache cardinality.
- Check request/session cleanup.
- Check threads/classloaders/direct buffers.
- Check whether the workload unintentionally creates new data each round.

A small positive slope may be noise or a real trend. Use multiple checkpoints, regression/robust trends, and appropriate confidence bands; do not conclude from two isolated data points.

### 12.4. Headroom and Projected Exhaustion

If memory grows roughly linearly over a short window, time to limit can be estimated:

\[
T_{limit} \approx \frac{M_{limit}-M_{current}}{s_t}
\]

This is only an extrapolation when workload, allocation rate, and slope are stable. Do not apply linear projection across warm-up, cache eviction, or changing GC phases. For memory leaks, this serves as a risk indicator to decide test duration and stop conditions, not a guaranteed production forecast.

## 13. JVM Flags and Configurations to Record

Each run should record:
- JDK vendor/version/build.
- GC algorithm and flags.
- `-Xms`, `-Xmx`.
- `-Xss`.
- `-XX:MaxMetaspaceSize` if configured.
- `-XX:MaxDirectMemorySize` if configured.
- Code cache settings if customized.
- NMT mode.
- Container memory request/limit.
- CPU limit and processor count visible to the JVM.
- Native library versions.
- Agent/profiler flags.
- Framework/server configuration.

Example diagnostic flags in a test environment:

~~~text
-Xms2g
-Xmx4g
-Xss1m
-XX:NativeMemoryTracking=summary
-Xlog:gc*:file=logs/gc.log:time,uptime,level,tags
~~~

This is an example, not a recommended configuration for every service. NMT and logging add overhead; measure instrumentation impact. Do not change flags between two runs when comparing leaks unless changes are explicitly documented.

## 14. Example: Stable Heap but Rising RSS

Suppose after warm-up:
- Post-GC heap remains around 1.2 GiB.
- Heap max is 4 GiB.
- Direct buffer used rises from 200 MiB to 900 MiB.
- Thread count is stable.
- Metaspace is stable.
- RSS rises from 2.8 GiB to 4.1 GiB.

The priority hypothesis is direct buffer growth or another native source, not heap retention. Next steps:
1. Check `BufferPoolMXBean` direct/mapped counts and memory used.
2. Compare buffer allocations against releases/cleanup.
3. Identify code paths retaining references to buffers.
4. Check whether pools have bounds and eviction.
5. Capture an NMT baseline diff.
6. If NMT does not explain it, use a native/OS profiler to find allocations outside NMT's scope.
7. Re-run the same workload after fixing and verify direct memory/RSS plateau.

Do not conclude direct buffers are the sole cause from correlation alone; confirm via allocation ownership or intervention testing.

## 15. Example: Metaspace Growing After Each Redeploy

A plugin-hosting service creates a separate classloader for each version. After each redeploy:
- Loaded class count increases.
- Metaspace used increases.
- Heap histogram shows old `ClassLoader` objects remain reachable.
- Worker thread context classloaders hold references to the old loader.

Investigation:
1. Capture classloader statistics before and after redeploy.
2. Check worker threads and `ThreadLocal`.
3. Check listeners, timers, MBeans, and logging registries.
4. Verify plugins unregister/close resources.
5. Ensure plugin-owned executors are shut down.
6. Run multiple deploy/undeploy cycles.
7. Verify class unloading occurs and metaspace reaches a plateau.

A single redeploy increasing metaspace is normal if new classes are loaded. Unbounded growth across cycles without unloading is a signal requiring investigation.

## 16. Metrics, Evidence, and Dashboards

### 16.1. Minimum Metrics

| Group | Metrics |
|---|---|
| Heap | Used, committed, max, post-GC baseline |
| GC | Count, pauses, allocation rate, promotion |
| Classes | Loaded/unloaded count, classloader count |
| Metaspace | Used, committed, max |
| Direct/mapped | Count, capacity, memory used |
| Threads | Live, peak, created, terminated |
| NMT | Category committed/reserved and baseline diff |
| Process | RSS, PSS, private bytes/working set |
| Container | Current, limit, OOM events, `memory.stat` |
| Workload | RPS, logical operations, concurrency, errors |
| Reliability | p95/p99 latency, restart count, recovery time |

### 16.2. Dashboards Must Share a Timeline

Place metric curves on the same time axis and annotate:
- Startup/warm-up end.
- Workload phase transitions.
- Peak/burst.
- GC events.
- Fault injection.
- Deployment/restart.
- Memory snapshots.
- OOM/restart.
- Recovery/stable windows.

Do not compare RSS from one window with heap metrics from another window. Synchronize timestamps and record scrape intervals.

### 16.3. Evidence Bundle

Store:
- Run ID and scenario ID.
- Build/JDK/GC/JVM flags.
- Container limits and node identity.
- Workload manifest and seed.
- Heap metric time series.
- NMT baseline/diffs.
- JFR recordings.
- Heap dumps/histograms if available.
- Thread dumps.
- OS/container memory metrics.
- GC logs.
- Fault/restart timeline.
- Analysis notes and checksums/digests.

Heap dumps and JFR files may contain sensitive data or payloads; apply appropriate access controls, redaction, and retention.

## 17. Fault Injection Scenarios for Memory Reliability

| Scenario | How to Induce Conditions | What to Verify |
|---|---|---|
| Request retention | Send large requests then cancel/timeout | Objects and buffers are released |
| Thread growth | Burst to spawn workers/tasks | Thread count/pool is bounded |
| Cache cardinality | Generate many keys/tenants | Cache eviction/TTL works |
| Classloader churn | Deploy/undeploy plugins in test | Old classloaders are unloaded |
| Direct buffer churn | Repeatedly allocate/release buffers | Direct memory reaches a plateau |
| Native allocation | Use test JNI fixture that allocates/frees | Live native allocations do not grow |
| Dependency stall | Keep requests in-flight for a long time | Queues, threads, and buffers do not grow unbounded |
| Consumer backlog | Increase message ingress then recover | Backlog drains, memory does not leak |
| Restart cycle | Restart process on schedule | Recovery creates no unexpected retained state |
| Long soak | Sustain workload for hours | Post-GC baseline and RSS stabilize |

Fault injection must run in an isolated environment with memory limits and stop conditions. Never intentionally trigger OOM on shared or production nodes.

## 18. Sample Experiment Manifest

~~~yaml
experiment_id: REL-JVM-MEMORY-001
scenario: heap-native-rss-long-running-trend
environment: isolated-reliability-test

runtime:
  jdk_vendor: recorded-at-run
  jdk_version: recorded-at-run
  gc: recorded-at-run
  xms: 2g
  xmx: 4g
  xss: 1m
  nmt: summary
  container_memory_limit: 8Gi

phases:
  warmup_minutes: 30
  steady_load_minutes: 240
  peak_burst_minutes: 15
  recovery_minutes: 30
  repeat_cycles: 3

workload:
  target_rps: 200
  operation_mix:
    read: 60
    write: 30
    large_payload: 10
  concurrency: 80
  seed: 1701

observations:
  interval_seconds: 10
  metrics:
    - heap_used
    - heap_committed
    - post_gc_heap_used
    - metaspace_used
    - direct_buffer_used
    - mapped_buffer_used
    - loaded_class_count
    - live_thread_count
    - nmt_category_diff
    - process_rss
    - process_pss
    - container_memory_current
    - container_oom_events
    - allocation_rate
    - gc_pause
    - p99_latency

acceptance:
  - Post-GC heap reaches a stable band after warmup
  - Native categories do not show unexplained monotonic growth
  - RSS remains below approved headroom threshold
  - No OOM kill or unexpected process restart
  - Thread and buffer counts remain bounded
  - Latency and throughput remain within SLO
  - Memory reaches a stable recovery window after load reduction

stop_conditions:
  - Container memory crosses safety threshold
  - OOM event or unexpected process restart
  - Post-GC heap growth exceeds approved slope
  - Direct/native memory exceeds configured budget
  - Evidence collection fails
  - Critical latency/error SLI exceeds stop threshold

evidence:
  - JVM metrics time series
  - GC logs
  - NMT baseline and diffs
  - JFR recording
  - Heap histogram/dump when approved
  - OS/container memory samples
  - Workload and restart timeline
  - Run manifest and artifact digests
~~~

Values in the manifest are examples. Choose workload, duration, memory budget, and thresholds according to the service's baseline, environment limits, and approved SLOs.

## 19. Acceptance Criteria and Stop Conditions

### Acceptance Criteria

- Post-GC heap reaches a plateau within the steady-state window.
- No unexplained retained object growth.
- Metaspace/classloader growth aligns with lifecycle expectations.
- Direct/mapped buffer usage is bounded and freed per contract.
- Thread count and executor size do not grow uncontrollably.
- Native memory trends are explainable by NMT/profiler/OS evidence.
- RSS and container memory maintain headroom through peak workload.
- No OOM kills or unplanned restarts.
- After load reduction, memory settles into a stable band consistent with allocator/runtime behavior.
- Subsequent workloads do not keep shifting the baseline upward.
- Latency, throughput, and error SLIs continue meeting targets.
- Evidence is sufficient to reproduce and compare across builds.

### Stop Conditions

- Container memory exceeds the safety threshold.
- OOM kill or unplanned process restart.
- Heap/native growth exceeds the stop limit.
- Direct buffer/thread/cache cardinality grows without bound.
- GC pauses or latency exceed critical SLOs.
- Test causes impact outside the isolated environment.
- Diagnostic capture destabilizes the process.
- Unable to collect sufficiently reliable evidence to continue.

Stop the test before memory hits the hard limit. Do not wait for OOM to treat it as a failure; the safety threshold must leave margin for alert, stop, and cleanup time.

## 20. Common Mistakes

- **Treating Xmx as the process memory limit:** native memory and other components still need RAM.
- **Calling all RSS growth a heap leak:** RSS can rise from direct buffers, stacks, mappings, or the allocator.
- **Looking only at pre-GC heap used:** allocation churn can be mistaken for a leak.
- **Not comparing post-GC baselines:** misses slow retained object growth.
- **Forcing continuous full GCs:** alters behavior and induces unrepresentative pauses.
- **Treating NMT as all native memory:** JNI/third-party/OS allocations may not be fully tracked.
- **Ignoring direct buffers:** stable heap does not guarantee stable off-heap memory.
- **Ignoring thread stacks:** thread leaks can increase RSS.
- **Comparing runs with different JDK/GC/flags:** runtime differences make trends hard to interpret.
- **Not separating warm-up from steady state:** cache/JIT growth gets misdiagnosed.
- **Requiring RSS to return to startup baseline:** the allocator may retain memory for reuse.
- **Not monitoring container OOM events:** the process can be killed even when heap is low.
- **Capturing heap dumps without data protection:** artifacts may contain sensitive information.
- **Measuring only averages:** peak and p99 memory pressure can cause OOM.
- **Having no stop threshold:** the test can exhaust the node or affect other workloads.

## 21. Checklist for Testing Heap Leaks, Native Memory, and RSS

- [ ] Recorded JDK, GC, JVM flags, container limits, and native library versions.
- [ ] Separated heap used, committed, max, and post-GC baseline.
- [ ] Distinguished warm-up, steady state, peak, and recovery.
- [ ] Collected GC, allocation rate, and retained object evidence.
- [ ] Checked cache, listener, `ThreadLocal`, and classloader lifecycles.
- [ ] Measured metaspace, direct/mapped buffers, and thread count.
- [ ] Enabled appropriate NMT from startup if native diagnosis is needed.
- [ ] Understood NMT's coverage limitations.
- [ ] Correlated NMT with RSS/PSS and container memory.
- [ ] Checked JNI/native allocations and allocator retention when needed.
- [ ] Used the same workload/seed/config across comparative runs.
- [ ] Measured memory over time and per logical operation.
- [ ] Configured headroom, stop thresholds, and OOM event monitoring.
- [ ] Verified memory plateaus after load/recovery and across repeat cycles.
- [ ] Checked latency/throughput SLOs with instrumentation enabled.
- [ ] Applied access controls and retention policies to heap dumps/JFR/logs.
- [ ] Assembled a complete Run ID, timeline, manifest, and evidence bundle.

## 22. Key Takeaways

Heap leaks, native memory growth, and RSS growth are three related signals that cannot substitute for one another. Heap leaks typically manifest as reachable objects and rising post-GC baselines; native growth can stem from metaspace, direct buffers, stacks, JNI, or JVM internals; RSS reflects resident process pages under OS accounting.

Separate warm-up from steady state, measure JVM and OS/container metrics in sync, establish baselines after equivalent load cycles, and use heap dumps/JFR for object retention and NMT/native tooling for off-heap regions. Testing requires headroom, stop thresholds, and recovery windows. Conclude pass only when memory trends stabilize under representative workloads, there are no unplanned OOMs/restarts, and SLI/SLOs along with evidence remain traceable.

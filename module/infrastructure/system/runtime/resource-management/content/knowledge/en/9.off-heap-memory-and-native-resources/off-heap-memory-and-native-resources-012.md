# Measuring Native Footprint Before Scaling Concurrency

## Why measure native footprint before increasing concurrent tasks?

Increasing concurrency typically boosts throughput until a resource becomes a bottleneck. In Java applications, the bottleneck can be CPU, connection pools, or heap, yet it can also be native memory: direct buffers, thread stacks, metaspace, code cache, JNI allocations, memory mappings, and memory allocated by third-party libraries.

The heap may still have plenty of capacity while process RSS or container memory usage nears its limit. If you look only at `-Xmx` or heap used and add more workers, the application can get OOMKilled, fail to create native threads, or encounter direct buffer allocation failures. Some native allocations do not even show up completely in internal JVM monitoring tools.

Before scaling concurrency, measure **the post-warm-up baseline, incremental memory added per concurrent task, peak during bursts, and remaining container headroom**. Results must be reconciled across multiple layers: JVM/JMX, Native Memory Tracking, process RSS/PSS, and cgroups. No single metric represents the entire native footprint.

## 1. What is native footprint?

In this lesson, *native footprint* is a practical term for the portion of process memory not fully reflected by the Java heap. It can include regions managed by the JVM as well as regions backed by native libraries or the operating system.

| Component | Examples | Appropriate Observation Method |
|---|---|---|
| Direct buffers | `ByteBuffer.allocateDirect()`, direct buffer pools | `BufferPoolMXBean`, JMX, RSS/cgroup |
| Thread stacks | Platform thread stacks and native thread structures | Thread count, NMT Thread, RSS/PSS, cgroup PIDs |
| Metaspace | Class metadata, classloader data | `MemoryPoolMXBean`, class loading/unloading, NMT Class |
| Code cache | JIT-compiled machine code | Memory pool/code cache diagnostics, NMT Code |
| JVM runtime/GC | GC structures, compiler, symbols, internal allocations | NMT summary/diff |
| JNI and native libraries | `malloc`, native buffers, codecs, TLS, database drivers | Library-specific metrics, native allocation profiler, RSS/cgroup |
| Memory mappings | File mappings, shared memory | `/proc/<pid>/smaps_rollup`, `smaps`, cgroup `memory.stat` |
| Kernel/cgroup memory | Certain kernel memory, socket buffers, and charged file cache | Cgroup `memory.current`, `memory.stat` |

Not every component is completely separate in how the operating system accounts for memory. A memory page can be shared; RSS can count shared pages for each process; cgroups have their own charging rules. Therefore, do not sum every row in the table to produce total memory. Use component metrics to explain trends and use cgroup memory to verify the overall container budget.

### 1.1. Distinguishing reserved, committed, used, and resident

JVM and OS tools may use different concepts:

- **Reserved**: virtual address space set aside beforehand. It does not mean the entire region occupies physical RAM.
- **Committed**: memory region the JVM has committed for use under JVM/OS management. Committed does not necessarily equal resident pages.
- **Used**: amount of data or space reported in use within a specific pool. Exact meaning depends on the API and pool type.
- **RSS**: process memory pages currently resident in RAM; may include heap, native, stacks, and shared mappings.
- **PSS**: shared pages apportioned proportionally across processes mapping them, helping avoid part of the double-counting when comparing processes.
- **Cgroup memory current**: amount of memory currently charged to the cgroup per kernel accounting; scope may include anonymous memory, file cache, and other components.

Never treat `reserved` or `committed` as physical RAM. Nor should you treat `RSS - heap used` as an exact native measurement: heap used is not identical to resident heap pages, and RSS is also affected by shared mappings, page residency, and other regions.

### 1.2. Baseline footprint and incremental footprint

A JVM has a memory footprint even before handling requests: runtime, GC, compiler, class metadata, background threads, caches, and loaded libraries. Call this the **baseline**. When scaling concurrency, we care about the incremental addition over baseline.

For a concurrency level `n`, we can define:

\[
\Delta M(n)=M(n)-M(0)
\]

Where `M(0)` is the measurement once the application has warmed up with no target workload running; `M(n)` is the measurement with `n` concurrent target tasks in steady state. The metric `M` must clearly state whether it is cgroup memory, RSS/PSS, or a specific native category. Never mix metric types in the same subtraction.

## 2. Sources of native memory that grow with concurrency

### 2.1. Direct buffers

Multiple workers may simultaneously hold buffers for reading/writing network data, files, or processing payloads. If each task holds multiple buffers or large buffers, total direct memory grows roughly with the active task count.

Direct buffer footprint depends on:

- Size per buffer and buffer count per task.
- Number of tasks holding buffers at the same time.
- Whether buffers are freshly allocated or borrowed from a pool.
- Buffer hold duration, including time spent waiting on asynchronous I/O.
- Whether buffers are returned to the pool upon completion.

A fixed-capacity pool can raise footprint during pool warm-up and then plateau. If a pool is unbounded or leases are not returned, footprint can keep growing with load.

On HotSpot, you can cap direct buffer memory using options such as:

```bash
-XX:MaxDirectMemorySize=256m
```

This limit applies to JVM-managed direct buffer allocations per implementation; it does not cap all native allocations from JNI, third-party library allocators, thread stacks, or metaspace. Defaults and accounting must be verified on the exact JDK/vendor running. When measuring, record actual flags rather than intended configurations.

### 2.2. Thread stacks and thread resources

Increasing platform thread counts typically increases native stack reservations/commits and thread management structures. You should not compute exact usage via `thread count × -Xss`, because stacks may be reserved and committed in JVM/OS-dependent ways, only a subset of pages may be touched, and guard pages plus metadata also exist.

Virtual threads do not have fixed native stacks like platform threads. However, virtual threads can still retain object graphs, buffers, request contexts, connection leases, and continuation state. When evaluating concurrency, monitor both platform/carrier thread counts and task counts plus resources held per task.

### 2.3. Metaspace and code cache

The warm-up phase can increase class loading, proxy generation, and JIT compilation. Measuring right after startup can mistake this normal rise for concurrency-driven native footprint.

Metaspace grows with loaded classes and classloader lifecycles; code cache grows as JIT compiles hot methods. If concurrency increases dynamic classes, spawns more proxies, or exercises new hot code paths, these regions can change as well. Measure baseline after warm-up and track class loading/code cache over time.

### 2.4. JNI and native libraries

Compression, TLS, image/video codec libraries, database drivers, or native SDKs may allocate memory through custom allocators or `malloc`. These allocations do not necessarily appear completely in NMT or `BufferPoolMXBean`.

If each task opens its own native context, decoder, SSL session, or handle, concurrency can make context counts grow linearly. If a library maintains internal caches/arenas, footprint can rise in steps and fail to drop right after tasks finish because the allocator retains memory for reuse.

### 2.5. Memory mappings and page cache

File-processing tasks may open multiple mappings or touch many file pages. RSS/PSS and cgroup `memory.stat` can shift even when the Java heap barely changes. Distinguishing file-backed pages, anonymous memory, and shared mappings helps determine whether growth belongs to application buffers, mappings, or kernel cache.

## 3. Measurement tools at each layer

No single tool answers "what is the native footprint?" completely. Collect complementary perspectives.

| Tool / Metric | Good Visibility Into | Limitations to Remember |
|---|---|---|
| `BufferPoolMXBean` | Count/capacity/used of JVM-exposed direct and mapped buffer pools | Does not see all native allocations from external libraries |
| `MemoryPoolMXBean` | Heap, metaspace, code cache, and JVM-exposed pools | Not total native memory |
| Native Memory Tracking (NMT) | Many HotSpot-managed native allocation categories | Does not fully track all third-party native library allocations |
| JFR | Allocations, GC, threads, class loading, and runtime activity | Not a general native allocator profiler |
| `/proc/<pid>/smaps_rollup` | Process RSS/PSS and mapping breakdown on Linux | Per-process snapshot; must understand shared mappings |
| Cgroup `memory.current`/`memory.stat` | Memory charged to the container/cgroup | Includes various memory types per kernel accounting |
| Native allocation profiler | Native code allocation stacks if supported by tool/allocator | Carries overhead, requires permissions and proper setup |

## 4. Collecting metrics from the JVM

### 4.1. Enabling Native Memory Tracking at startup

HotSpot provides Native Memory Tracking to monitor several JVM native allocation categories. NMT must be enabled at process startup:

```bash
-XX:NativeMemoryTracking=summary
```

`detail` can be used for finer detail, at higher tracking overhead. Pick a level matching measurement goals and record the configuration in test results.

Common commands:

```bash
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
```

Basic workflow:

1. After warm-up and while no target workload is running, capture `baseline`.
2. Run the workload at a defined concurrency level.
3. Wait for steady state, then capture `summary.diff`.
4. Compare categories such as Thread, Class, Code, GC, Compiler, Internal, and other JVM-exposed categories.
5. Repeat across multiple concurrency levels under identical test conditions.

NMT distinguishes reserved and committed in its reports. Reserved is not RSS; committed is not necessarily fully resident either. NMT helps identify which JVM region grew, yet must be cross-referenced against RSS/cgroup for real RAM budget impact.

### 4.2. Reading direct buffer pools via JMX

`BufferPoolMXBean` reports buffer count, total capacity, and memory used for JVM-exposed buffer pools. Example:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

void printBufferPools() {
    for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(
            BufferPoolMXBean.class)) {
        System.out.printf(
                "%s count=%d capacity=%d MiB used=%d MiB%n",
                pool.getName(),
                pool.getCount(),
                pool.getTotalCapacity() / 1024 / 1024,
                pool.getMemoryUsed() / 1024 / 1024);
    }
}
```

Pool names typically include `direct` and `mapped`, though do not hardcode assumptions that every JVM exposes only those two pools or identical names. Retrieve the actual list and attach timestamps to each sample.

If count/capacity/used rise with task count and drop after tasks finish or pools shrink, direct buffers may be scaling with concurrency. If metrics do not drop immediately, distinguish still-reachable buffers, pending cleanup, and buffers retained in pools for reuse.

### 4.3. Collecting memory pools and thread counts

`MemoryPoolMXBean` tracks metaspace and code cache as exposed by the JVM; `ThreadMXBean` tracks live JVM threads and peak thread count.

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.ThreadMXBean;

void printJvmMemoryAndThreads() {
    for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
        MemoryUsage usage = pool.getUsage();
        if (usage != null) {
            System.out.printf(
                    "%s used=%d MiB committed=%d MiB max=%d MiB%n",
                    pool.getName(),
                    usage.getUsed() / 1024 / 1024,
                    usage.getCommitted() / 1024 / 1024,
                    usage.getMax() < 0 ? -1 : usage.getMax() / 1024 / 1024);
        }
    }

    ThreadMXBean threads = ManagementFactory.getThreadMXBean();
    System.out.printf("liveThreads=%d peakThreads=%d%n",
            threads.getThreadCount(), threads.getPeakThreadCount());
}
```

`ThreadMXBean` thread counts reflect the JVM view. To cross-reference against native OS threads in the process, also check `Threads` in `/proc/<pid>/status` or `nlwp` in `ps`. Virtual thread counts can exceed platform/native thread counts; depending on the JDK, capture separate virtual thread metrics if the workload uses them.

## 5. Measuring process footprint on Linux

### 5.1. RSS, PSS, and smaps

The following commands give a quick view:

```bash
ps -o pid,rss,vsz,nlwp,pcpu,comm -p <pid>
cat /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
```

Where:

- `VmRSS`/RSS reports the process's resident pages.
- `VmSize`/VSZ reflects virtual address space, which may include non-resident reserved regions.
- `Threads`/`nlwp` reports native/process threads from the OS perspective.
- `Pss` apportions shared pages proportionally across mapping processes.
- Anonymous, private/shared, and file-backed fields in `smaps_rollup` help distinguish mapping types.

RSS is a useful process metric, yet can count shared pages in multiple processes' RSS. Summing RSS of the JVM and a sidecar can double-count. PSS helps when analyzing per-process footprint; cgroup memory remains the figure to inspect when determining whether a container hits its limit.

### 5.2. Do not derive native memory by naive subtraction

A commonly misused calculation is:

```text
native = process RSS - Java heap used
```

This subtraction does not give an accurate native footprint because:

- Heap used measures live/allocated objects, not resident heap pages.
- Committed/reserved heap can exceed used, and only a portion may be touched.
- RSS includes shared libraries/mappings and shared pages per OS rules.
- RSS can include page cache/mapped pages, allocator arenas, and regions unclassified by NMT.
- Some heap pages may not yet be resident, while some native regions already are.

Use NMT/JMX to break down JVM components, smaps to inspect process mappings, and cgroups to verify the total budget. An unexplained gap is a signal to investigate, not an exact native measurement.

## 6. Measuring container footprint with cgroups

On Linux cgroup v2, common files reside under the corresponding cgroup mount:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
```

- `memory.current`: memory currently charged to the cgroup.
- `memory.max`: memory limit; `max` indicates no limit set at that file.
- `memory.stat`: accounting breakdown such as anonymous/file and certain kernel memory depending on kernel.
- `memory.events`: pressure/limit/OOM event counters depending on kernel.
- `pids.current` and `pids.max`: current PID count and cgroup PID limit.

Paths may point to a sub-cgroup rather than root `/sys/fs/cgroup`; locate the exact cgroup for the process/container before reading. Cgroup v1 uses different filenames and layout. On Kubernetes, container memory metrics and `OOMKilled` events can be cross-referenced via monitoring platforms or `kubectl describe pod` if permitted.

`memory.current` is suited for seeing how much headroom remains before the memory limit, though it does not isolate native memory specifically. `memory.stat` clarifies whether growth comes from anonymous, file cache, or other groups; cross-referencing with NMT/JMX identifies the application component.

## 7. Controlled measurement workflow before scaling concurrency

Measuring native footprint must be a repeatable experiment. Changing JDK, GC, heap size, request mix, and concurrency simultaneously makes it impossible to know what caused the difference.

### 7.1. Record the environment

Before each measurement run, record:

- JDK vendor/version and actual JVM flags.
- GC in use, `-Xms`, `-Xmx`, `-XX:MaxDirectMemorySize`, `-XX:MaxMetaspaceSize`, `-XX:ReservedCodeCacheSize`, `-Xss`, and NMT level.
- CPU request/limit, memory limit, cgroup version, and PID limit.
- Worker count, queue capacity, pool sizes, and timeouts.
- Versions of native libraries, drivers, TLS/codecs, and allocator config if known.
- Workload type, payload sizes, request ratios, and run duration.

Part of this information can be gathered via:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.flags
```

Never place credentials, payloads, or sensitive data into experiment logs.

### 7.2. Warm-up before taking a baseline

Start the application and run enough warm-up workload so that:

- JIT compiles hot methods.
- Main class loading and proxy generation stabilize.
- Connection pools, HTTP clients, and buffer pools reach expected state.
- Business caches hold representative baseline data.
- Background threads and worker pools have been created.

Taking a baseline right after process startup can mistake JIT/class loading/pool initialization growth for concurrency footprint. Nor should you warm up with a tiny workload if production exercises different code paths or data sizes.

### 7.3. Capture baseline at steady state

Once the target workload has stopped and the application rests in a stable baseline state:

1. Record `memory.current`, `memory.max`, `memory.stat`, and process RSS/PSS.
2. Record heap used/committed, memory pools, direct/mapped buffer pools, and thread counts.
3. Capture NMT summary and create an NMT baseline.
4. Record timestamps, uptime, and cache/pool state.
5. Repeat sampling over a long enough window to establish baseline variance.

Baseline does not mean heap must be zero. It reflects the warmed-up application retaining necessary objects/caches/runtime before target workload execution.

### 7.4. Step up concurrency incrementally

Run the same workload across concurrency levels, such as 1, 2, 4, 8, 12, and 16. Each step must run long enough to reach a plateau rather than taking a single snapshot right after adding workers.

At each step, record:

- Active task count and associated platform/virtual thread counts.
- Buffer pool count/capacity/used.
- NMT summary/diff by category.
- Process RSS/PSS and cgroup `memory.current`.
- Post-GC heap, allocation rate, GC pauses, and class loading.
- Throughput, p95/p99 latency, CPU usage/throttling, queue depth, and errors.

Keep input sizes and request mix constant when measuring concurrency scaling. Afterward, run mixed workloads or large payloads to test safety boundaries.

### 7.5. Measure peak and steady state

Native memory does not necessarily drop immediately when tasks finish. Buffer pools may retain buffers for reuse; native allocators may retain arenas; thread pools retain workers; RSS may remain flat even when memory is ready for reuse.

Therefore, record all three:

- **Peak**: highest level during bursts or when all tasks simultaneously reach peak resource retention.
- **Steady state**: fluctuating level once the workload reaches stability.
- **Post-load**: level after load drops and cleanup/GC/idle eviction policies run.

If post-load does not drop, determine whether memory remains reachable, sits in pools/allocators for reuse, or genuinely leaks. Do not conclude a leak solely because RSS does not immediately return to baseline.

## 8. Estimating incremental native memory per task

### 8.1. Using deltas and slopes

Suppose `N(n)` is a component native metric (such as direct buffer used or NMT Thread committed) at concurrency `n`. The growth over baseline is:

\[
\Delta N(n)=N(n)-N(0)
\]

Across concurrency ranges where growth is roughly linear, incremental addition per task can be estimated by slope:

\[
m_N\approx\frac{N(n_2)-N(n_1)}{n_2-n_1}
\]

Avoid using a single pair of points if measurements are noisy. Prefer capturing multiple concurrency levels and estimating slope via linear regression over the stable region. Use high percentiles or confidence margins to avoid planning around overly optimistic averages.

### 8.2. Do not assume footprint is always linear

Footprint can grow in steps or nonlinearly:

- Thread pools spawn workers up to a cap and then plateau.
- Buffer pools expand capacity in blocks and then reuse.
- Allocators open extra arenas as concurrency rises.
- Caches grow with working set until hitting capacity limits.
- A load threshold triggers libraries to create more contexts or switch code paths.
- GC or memory pressure alters object lifetimes and how many tasks simultaneously hold data.

If the curve exhibits steps, identify the mechanism causing steps rather than averaging slope across the whole range. You may need separate budgets: a fixed allowance for pools/threads, a per-task allowance, and a burst reserve.

### 8.3. Distinguishing native increments from total container increments

NMT/JMX helps break down native components; cgroup `memory.current` reflects total charged memory. When calculating scaling capacity, never add NMT, direct buffers, and RSS together since they can describe parts already included in the same footprint.

To size container memory limits, use cgroup memory deltas across concurrency. To explain what drove the growth, use NMT, BufferPoolMXBean, thread counts, smaps, and native library metrics. Both measurements answer different questions.

## 9. Computing safe concurrency from measurements

Suppose:

- `L`: container memory limit.
- `B0`: post-warm-up baseline cgroup memory.
- `S`: safety margin reserved for bursts, variance, kernel accounting, and measurement error.
- `m_task`: marginal cgroup memory increase per concurrent task in the measured range.

A preliminary estimate for the memory-based cap is:

\[
N_{memory}=\left\lfloor\frac{L-B_0-S}{m_{task}}\right\rfloor
\]

This estimate holds when workload and footprint scale roughly linearly within the measured range. With fixed-size or step-wise components, model them separately rather than applying a simple formula.

The final operational limit must also consider CPU, connection pools, threads/PIDs, downstream capacity, and latency:

\[
N_{safe}=\min(N_{memory},N_{CPU},N_{connections},N_{threads},N_{service})
\]

Each limit must be normalized to equivalent concurrency before comparing. Never use this calculation to replace load testing; it is a starting point for selecting test levels and setting guardrails.

### 9.1. Calculation example

A container has a 2,048 MiB memory limit. After warm-up, baseline cgroup memory is 930 MiB. Operations reserves 250 MiB as headroom for bursts, variance, and other processes. When stepping up concurrency, cgroup memory increases by roughly 52 MiB per task across 2–8 tasks; use a conservative `m_task = 55 MiB`.

\[
N_{memory}=\left\lfloor\frac{2048-930-250}{55}\right\rfloor=15
\]

If the CPU budget only allows 8 tasks, the connection pool allows 12 concurrent leases, and the worker limit is 10, then:

\[
N_{safe}=\min(15,8,12,10)=8
\]

The figure 8 is an initial limit for testing. Before rollout, run mixed workloads and bursts to verify p99, throttling, queue waits, direct buffers, NMT, and cgroup memory remain within budget.

### 9.2. Headroom is not memory "left over to consume"

Never set concurrency right up to the predicted point of hitting the memory limit. Leave margin for unusually large inputs, GC/allocator behavior, sidecars, page cache, transient spikes, and sampling error. Safety margins should reflect observed variance and recovery requirements rather than picking an arbitrary percentage and calling it safe.

## 10. Example collecting metrics in an experiment run

A data table should look like:

| Concurrency | Direct buffer used | NMT Thread committed | NMT Class/Code | Process RSS | Cgroup memory | p99 latency |
|---:|---:|---:|---:|---:|---:|---:|
| 0 (baseline) | 48 MiB | 36 MiB | 92 MiB | 780 MiB | 930 MiB | — |
| 1 | 54 MiB | 38 MiB | 92 MiB | 825 MiB | 980 MiB | 120 ms |
| 2 | 60 MiB | 40 MiB | 92 MiB | 870 MiB | 1,030 MiB | 125 ms |
| 4 | 72 MiB | 44 MiB | 93 MiB | 960 MiB | 1,130 MiB | 140 ms |
| 8 | 96 MiB | 52 MiB | 94 MiB | 1,150 MiB | 1,340 MiB | 190 ms |

These numbers only illustrate how to structure a table, not an actual benchmark. Direct buffers and NMT Thread are explanatory components; cgroup memory is the aggregate metric checked against limits. Never add component columns onto cgroup memory because they may already be included in the total.

If stepping from concurrency 4 to 8 raises cgroup memory by 210 MiB across 4 tasks, the average marginal increase is 52.5 MiB/task. Meanwhile direct buffers grew by 24 MiB and NMT Thread grew by 8 MiB. The remainder can stem from heap live set, other native/runtime memory, page cache, or cgroup accounting. Cross-reference post-GC heap and `memory.stat` to explain the difference.

If p99 spikes sharply at concurrency 8 even though memory remains below the limit, connection pools, CPU, or downstream services may have become the bottleneck. Do not scale further merely because memory headroom remains.

## 11. Native allocation profilers and NMT limits

NMT is valuable for HotSpot-managed allocations, yet it is not a tool tracking every `malloc` call in the process. If RSS/cgroup climbs significantly without NMT/JMX explaining it, check:

- Whether JNI libraries or native SDKs expose their own metric APIs.
- Whether libraries use custom allocators like jemalloc/tcmalloc or internal arenas.
- Whether allocator profiling or tools like heaptrack can be enabled in test environments.
- Whether eBPF/native allocation tracing fits kernel and system permissions.
- Whether mappings grow in `/proc/<pid>/smaps` without NMT categorizing them.

Native profilers generally carry overhead and can alter timing/allocation behavior. Use them only in test environments or evaluated observation windows; document the tool, sampling rate, and overhead when comparing results.

If a library provides no metrics, you can construct a controlled measurement: run a workload exercising only that native path, measure baseline and RSS/cgroup delta by task count, and compare against a workload bypassing that library. This isolates relative contribution without proving exact individual allocation stacks.

## 12. Factors that skew measurement results

| Factor | Why It Skews Results | How to Control |
|---|---|---|
| Measuring before warm-up | JIT, class loading, and pool initialization are still rising | Warm up with a representative workload |
| Changing multiple settings at once | Impossible to isolate cause of difference | Change only one variable per run |
| Using heap used as a native proxy | Not equivalent to resident heap | Measure JMX/NMT/RSS/cgroup separately |
| Treating NMT reserved as RAM | Reserved is virtual address space | Distinguish reserved/committed and cross-reference RSS |
| Summing RSS across multiple processes | Shared pages can be double-counted | Inspect PSS and cgroup accounting |
| Taking only one snapshot | Misses peaks and fluctuations | Collect time series, peaks, and steady state |
| Not fixing payload/request mix | Each concurrency runs a different workload | Keep input and arrival profiles identical |
| Pools retaining buffers after tasks finish | RSS/direct capacity does not drop right away | Track active/idle buffers and leases |
| Native allocators retaining arenas | RSS stays flat even when blocks are reusable | Inspect allocator metrics and post-load behavior |
| Wrong cgroup path | Reads parent or host cgroup by mistake | Locate the exact container/process cgroup |
| NMT not enabled from startup | Native tracking data is incomplete | Enable before starting measurement runs |

## 13. Decision workflow for increasing concurrency

1. **Verify baseline**: heap, NMT, direct buffers, RSS/PSS, and cgroups stabilize after warm-up.
2. **Measure target workload**: fix payloads, duration, request mix, and concurrency steps.
3. **Identify growing components**: cross-reference NMT, BufferPoolMXBean, thread count, class/code pools, and smaps.
4. **Measure total budget**: use cgroup memory current/limit and events, recording both peak and steady state.
5. **Estimate slope**: compute marginal memory/task in the stable region and inspect for steps/nonlinearity.
6. **Audit pools**: verify whether direct buffers, connections, threads, and native contexts have bounds and metrics.
7. **Compute guardrails**: select concurrency below the predicted limit-crossing level while satisfying CPU/downstream/latency targets.
8. **Burst load test**: verify large inputs, queue backlogs, cancellations, timeouts, and post-load cleanup.
9. **Roll out gradually**: step up concurrency incrementally while monitoring cgroup memory, OOM events, and p99.
10. **Roll back on threshold breach**: reduce admission/concurrency or disable new processing paths before the container hits its memory limit.

## 14. Common misconceptions

- **“If heap has free space, we can add more workers.”** False: native footprint and cgroup headroom may already be exhausted.
- **“NMT equals total process native memory.”** False: NMT does not fully track every allocation from third-party libraries.
- **“RSS minus heap used equals native.”** False: the two measurements cover different scopes.
- **“Committed equals used RAM.”** Not necessarily; distinguish committed from resident.
- **“Direct buffers drop immediately when tasks finish.”** Not necessarily; buffers may remain reachable, cleanup may lag, or pools may retain them for reuse.
- **“Non-decreasing RSS means a memory leak.”** Insufficient evidence; allocators may hold arenas and pools may retain capacity.
- **“Add NMT, direct buffers, and RSS to get total memory.”** False: measurements can overlap.
- **“One concurrency slope applies to every workload.”** False: input sizes, caches, pools, and native libraries can make footprint nonlinear.
- **“If memory remains, increasing concurrency will increase throughput.”** False: CPU, connection pools, locks, I/O, or downstream dependencies may already be saturated.

## 15. Pre-scaling concurrency checklist

Before increasing workers or concurrent requests, confirm:

1. Warmed up and recorded a stable baseline?
2. NMT enabled from startup with baseline/diff captured?
3. Direct buffer count/capacity/used collected?
4. Metaspace, code cache, and thread counts monitored?
5. RSS/PSS and cgroup `memory.current`/limit available?
6. Appropriate metrics or profilers in place for native libraries/JNI?
7. Measured peak and steady state across multiple concurrency levels?
8. Calculated marginal memory/task and checked for nonlinear regions?
9. Safety margins based on actual bursts and observed variance?
10. Direct buffer pools, native contexts, thread pools, and queues bounded?
11. p95/p99, CPU throttling, connection wait, and throughput still meeting targets?
12. Alert thresholds and admission-reduction/rollback plans ready before OOM?

## Conclusion

Measuring native footprint before scaling concurrency requires combining multiple observation layers. NMT explains several HotSpot-managed native memory categories; `BufferPoolMXBean` measures direct/mapped buffer pools; JMX tracks memory pools and threads; RSS/PSS reveals process residency; cgroup memory reports usage within the container scope. No single measurement fully replaces the others.

Warm up before taking a baseline, step up concurrency incrementally, record both peak and steady state, and compute incremental growth per task within the stable region. Use cgroup memory to calculate overall headroom, use NMT/JMX/native profilers to explain growing components, and cap concurrency at the smallest limit across memory, CPU, threads, connection pools, and downstream capacity. Scale only when measurements confirm remaining headroom, latency targets are met, and the system recovers reliably after bursts.

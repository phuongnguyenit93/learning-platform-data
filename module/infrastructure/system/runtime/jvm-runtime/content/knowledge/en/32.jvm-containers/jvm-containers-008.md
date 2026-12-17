# Distinguishing Memory Limit, Working Set, RSS, and JVM Metrics

When running Java in a container, a seemingly simple question frequently causes confusion: why is the heap using only a few gigabytes while the container is close to hitting its memory limit? Or why does Kubernetes report a working set lower than memory usage, while process RSS is higher than JVM metrics?

These figures measure different scopes:

- **Memory limit** is the memory boundary a cgroup/container is permitted to use. This is the threshold that can trigger reclaim, throttling, or OOM kill.
- **Working set** is an estimate of memory actively in use. In Kubernetes/cAdvisor, it is typically calculated as cgroup usage minus inactive file cache. On Windows, the term working set means something different: the pages of a process currently resident in RAM.
- **RSS (Resident Set Size)** is the volume of memory pages currently resident and mapped into a single process. RSS is not equivalent to total cgroup memory and can double-count shared pages across multiple processes.
- **JVM metrics** such as heap used, heap committed, Metaspace, direct buffer pools, and Native Memory Tracking describe only the regions tracked by each respective API/tool. No single JVM metric represents total container memory.

To diagnose accurately, place metrics on the same scope and timestamp: cgroup accounting for the container, RSS/PSS for the process, JVM metrics for heap and runtime regions, plus file cache, kernel memory, and other processes if they share the cgroup.

This lesson explains the definitions and limitations of each metric, how to read cgroup v1/v2, Kubernetes, and Linux process metrics, how to collect JVM figures using JMX/jcmd/NMT, how to build a memory budget, and an investigation workflow when a container nears its limit.

## 1. Four Non-Interchangeable Concepts

| Concept | Measurement Scope | Question Answered |
|---|---|---|
| Memory limit | Cgroup/container | How much total memory is the container allowed to use? |
| Working set | A platform-specific estimate | Which portion of memory is considered active or hard to reclaim? |
| RSS | One process | How many pages of this process are currently resident in RAM? |
| JVM memory metrics | Heap, memory pools, or tracked JVM groups | How much is the JVM using/committing in each region? |

For example, a JVM shows 2 GiB heap used, 3 GiB heap committed, 4.5 GiB process RSS, 5 GiB cgroup working set, and a 6 GiB memory limit. These numbers do not contradict one another: the process also holds Metaspace, code cache, thread stacks, direct buffers, native libraries, and mapped pages; the cgroup may also account for file cache, kernel memory, and other processes.

### 1.1. Scope Matters More Than Metric Name

A metric is only meaningful when you know:
- Does it measure a single process or the entire cgroup?
- Does it measure virtual address space or resident physical pages?
- Does it include file cache?
- Does it include shared memory?
- At what timestamp was it captured?
- Is it current, peak, limit, or maximum?
- Can it double-count memory with another metric?

Do not sum RSS across all processes to derive exact cgroup usage because shared pages may be counted in multiple processes' RSS. Do not add JVM heap used to RSS because resident heap pages are already inside RSS. Do not add working set to RSS because the two numbers largely describe overlapping memory.

## 2. Container and Cgroup Memory Limits

A container does not possess its own dedicated physical RAM. On Linux, container runtimes typically use cgroups to group processes and enforce resource controls. Memory limit is the cgroup accounting limit, not the Java heap limit.

### 2.1. Cgroup v2: memory.max

In cgroup v2, `memory.max` expresses the hard limit of the memory controller. Example:

~~~shell
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.peak
~~~

Meaning:
- `memory.max`: hard memory limit of the cgroup; the value `max` means no hard limit is set at that cgroup.
- `memory.current`: memory currently accounted to the cgroup.
- `memory.peak`: recorded peak usage if the kernel supports this file.

If cgroups have a nested hierarchy, the actual path may not be root `/sys/fs/cgroup`. Identify the process's cgroup and read the right directory.

### 2.2. Memory Limit Is Not the Java Heap Allocation Limit

Suppose a container has `memory.max` of 6 GiB and the JVM sets `Xmx` to 4 GiB. The JVM still needs off-heap memory. If combined cgroup memory exceeds 6 GiB, the kernel can reclaim or OOM kill the process even when the heap has not hit 4 GiB.

Conversely, the JVM can throw `Java heap space` when the heap reaches `Xmx` even when the cgroup still has ample memory. These are two distinct boundaries:
- `Xmx`: the JVM's heap limit.
- `memory.max`: the cgroup's memory accounting limit.

### 2.3. memory.high and memory.max

Cgroup v2 also provides `memory.high`:
- `memory.high` is a pressure/throttling threshold. When exceeded, the kernel attempts reclaim and can slow allocations noticeably.
- `memory.max` is the hard limit. When exceeded and reclaim is insufficient, the cgroup can enter an OOM condition.

Hitting `memory.high` can increase latency before a container is OOM killed. Therefore, `memory.current` staying below `memory.max` does not guarantee the application is healthy if the cgroup is constantly reclaiming or throttling.

Inspect:

~~~shell
cat /sys/fs/cgroup/memory.high
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
~~~

The value `max` means the corresponding threshold is unset at that cgroup.

### 2.5. Cgroup v1

On older systems using cgroup v1, the memory controller uses different file names:

~~~shell
cat /sys/fs/cgroup/memory/memory.usage_in_bytes
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
cat /sys/fs/cgroup/memory/memory.stat
cat /sys/fs/cgroup/memory/memory.failcnt
cat /sys/fs/cgroup/memory/memory.oom_control
~~~

Paths depend on mount layout and container runtime. `memory.usage_in_bytes` is usage accounted by the memory controller; `memory.limit_in_bytes` is the limit; `memory.failcnt` counts how many times charges hit the limit. These files do not have completely identical semantics to cgroup v2. Confirm the cgroup version and read corresponding kernel documentation before comparing or building dashboards.

### 2.4. memory.stat and Accounting Components

Cgroup v2 `memory.stat` provides a breakdown across many fields. Common fields include:
- `anon`: anonymous memory, typically covering heap and many native allocations.
- `file`: page cache and file-backed memory.
- `kernel`: kernel memory accounted per the version's accounting.
- `slab`: certain kernel slab allocations.
- `sock`: memory for network sockets if accounted.
- `inactive_file` / `active_file`: file-backed page groups by activity state.
- `inactive_anon` / `active_anon`: anonymous page groups.

The field list depends on the kernel. Do not assume every kernel exposes the exact same set of fields or identical detailed semantics.

~~~shell
cat /sys/fs/cgroup/memory.stat
~~~

`memory.stat` helps explain why cgroup usage exceeds process RSS. For instance, file cache or kernel memory may occupy a significant portion. Read fields alongside `memory.current` and kernel documentation for the running version.

## 3. Working Set: Same Name, Different Definitions

Working set is an easily misunderstood term because different platforms use it with different meanings.

### 3.1. Kubernetes/cAdvisor Working Set

In Kubernetes metrics, container working set is typically computed roughly as:

~~~text
working set = cgroup memory usage - inactive file cache
~~~

This is an estimate. Inactive file cache is treated as relatively easy to reclaim, so it is subtracted from usage to produce the working set metric.

However:
- Working set is not an exact measure of non-reclaimable memory.
- File cache can become active or be needed again.
- Calculations and fields can vary across kubelet, cAdvisor, runtimes, and versions.
- Working set does not necessarily equal the Java process's RSS.
- Working set is not Java heap used.

When running `kubectl top`, you are generally viewing memory working set from the cluster's metrics pipeline. Check the metrics source if you need an exact comparison against cgroup files.

### 3.2. Windows Process Working Set

On Windows, process working set typically refers to the process memory pages currently resident in physical RAM. It does not share the cgroup/cAdvisor working set formula.

Therefore, do not directly compare:
- Windows process Working Set.
- Kubernetes container `working_set_bytes`.
- Linux process RSS.

The names overlap while scopes and formulas differ.

### 3.3. Working Set Is Not the Memory Limit

Working set is a usage estimate; memory limit is a configured boundary. A working set below the limit may suggest headroom, yet you must check `memory.current`, `memory.events`, `memory.high`, peak usage, and pressure trends.

A container with a 4 GiB working set and a 6 GiB limit can still have significantly higher `memory.current` due to inactive file cache. The kernel can reclaim cache, though reclaim carries a cost and can affect I/O latency.

## 4. Process RSS, VSZ, and PSS

### 4.1. RSS

RSS is the total resident pages mapped into a process's address space. On Linux, you can check via:

~~~shell
grep -E 'VmRSS|VmHWM|VmSize|VmPeak' /proc/<pid>/status
~~~

Common fields:
- `VmRSS`: current resident set.
- `VmHWM`: peak resident set.
- `VmSize`: virtual memory size.
- `VmPeak`: peak virtual memory size.

RSS is typically displayed in KiB in proc status. It can include anonymous pages, file-backed mappings, and resident shared pages.

RSS does not indicate that the process exclusively owns all of those pages. Shared library pages or shared mappings can appear in the RSS of multiple processes.

### 4.2. VSZ / VmSize

Virtual size is the total virtual address range mapped or reserved by the process. It can be much larger than resident memory.

Examples:
- The JVM reserves a large heap address space.
- Metaspace reserves address space.
- Memory-mapped files are mapped before every page is touched.
- Thread stacks or code cache have reservations larger than the resident portion.

Thus, high `VmSize` does not automatically mean the process is consuming substantial physical RAM.

### 4.3. PSS

Proportional Set Size apportions shared pages across the processes using them. PSS is often more useful than RSS when estimating the resident memory attributable to a process.

You can read:

~~~shell
cat /proc/<pid>/smaps_rollup
~~~

Important fields include:
- `Rss`: resident pages.
- `Pss`: proportionally divided resident pages.
- `Shared_Clean` / `Shared_Dirty`.
- `Private_Clean` / `Private_Dirty`.
- `Swap` if provided by the kernel.

PSS is still a kernel mapping and accounting measurement; it does not replace cgroup usage. Cgroups can account for page cache or kernel memory not tied directly to a single process the way RSS/PSS shows.

### 4.4. Why Can Total RSS Exceed Cgroup Usage?

If two processes map the same shared library page, each process can include that page in its own RSS. The cgroup counts the physical page according to cgroup accounting rather than multiplying by process count.

Therefore, the sum of process RSS values can exceed cgroup `memory.current`. PSS apportions shared pages to reduce double-counting, though you still need to cross-check against cgroups.

## 5. JVM Heap and Non-Heap Metrics

The JVM exposes many metrics via JMX and Management APIs. They are helpful, though they are not a complete inventory of process memory.

### 5.1. Heap Used, Committed, and Max

`MemoryMXBean` provides `MemoryUsage` for the heap:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

MemoryUsage heap =
    ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

System.out.println("used=" + heap.getUsed());
System.out.println("committed=" + heap.getCommitted());
System.out.println("max=" + heap.getMax());
~~~

Meaning:
- `used`: heap space currently in use per JVM accounting.
- `committed`: heap space the JVM has committed and made ready for use.
- `max`: maximum heap limit the JVM can use per configuration/runtime; may be `-1` if undefined.

Committed is generally greater than or equal to used and less than or equal to max when max is defined. Heap committed does not mean all pages are already resident in RSS.

### 5.2. Heap Used Is Not the Exact Live Set

Heap used is the memory in use at measurement time, including objects that may already be unreachable but have not yet been collected by GC. After GC, `used` typically drops, though it does not necessarily equal the exact live set due to timing and collector behavior.

To assess the live set, examine occupancy after appropriate GC phases, GC logs, or heap dumps. Do not compare heap used at two different times while ignoring that one occurred before GC and the other after GC.

### 5.3. Non-Heap Memory

`MemoryMXBean` also provides non-heap usage. It can encompass memory pools such as:
- Metaspace.
- Compressed class space.
- Code cache.
- Other runtime areas depending on the JVM implementation.

Non-heap does not mean all native memory. Direct buffers, thread stacks, JNI allocations, and native libraries do not necessarily appear in non-heap usage.

### 5.4. MemoryPoolMXBean

`MemoryPoolMXBean` allows inspecting individual memory pools:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;

for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
    var usage = pool.getUsage();
    System.out.println(
        pool.getName() + " used=" +
        (usage == null ? -1 : usage.getUsed()) +
        " committed=" +
        (usage == null ? -1 : usage.getCommitted())
    );
}
~~~

Pool names vary by collector and JDK. Do not hard-code names like `G1 Old Gen` or `ZHeap` if the application runs across different collectors.

## 6. Direct Buffers and Mapped Buffers

NIO direct buffers typically allocate memory outside the Java heap. They are partially tracked via `BufferPoolMXBean`.

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.println(
        pool.getName() +
        " count=" + pool.getCount() +
        " capacity=" + pool.getTotalCapacity() +
        " used=" + pool.getMemoryUsed()
    );
}
~~~

Pools are typically named `direct` and `mapped`:
- `count`: number of buffers accounted in the pool.
- `totalCapacity`: total capacity of the buffers.
- `memoryUsed`: memory the pool reports as in use.

Do not equate `totalCapacity` with `memoryUsed`. Alignment or allocation overhead can cause them to differ.

`BufferPoolMXBean` does not represent every native allocation. FFM `Arena`, JNI `malloc`, native library allocators, or other memory mappings are not necessarily accounted in direct buffer pools.

### 6.1. MaxDirectMemorySize

The `MaxDirectMemorySize` flag limits direct buffer memory per JDK/HotSpot mechanisms. It is not a hard limit for all native memory.

An application can:
- Have plenty of free heap space.
- Hit `MaxDirectMemorySize` in the direct buffer pool and throw OOME.
- Or conversely, have low direct pool usage while JNI/native libraries drive RSS upward.

Cross-check `BufferPoolMXBean` against NMT, RSS, and cgroup metrics.

## 7. Native Memory Tracking

Native Memory Tracking (NMT) is a HotSpot tool for tracking selected JVM-managed native memory categories. NMT must be enabled at JVM startup.

### 7.1. Enabling NMT

Summary level:

~~~shell
java -XX:NativeMemoryTracking=summary -jar service.jar
~~~

Detail level provides additional allocation/call-site info depending on runtime, at higher overhead:

~~~shell
java -XX:NativeMemoryTracking=detail -jar service.jar
~~~

Full NMT cannot be enabled retroactively after the JVM is already running. Choose the level based on investigation needs and measure overhead in an appropriate environment.

### 7.2. Reading NMT Summary

~~~shell
jcmd <pid> VM.native_memory summary scale=MB
~~~

Common categories include:
- `Java Heap`.
- `Class`.
- `Thread`.
- `Code`.
- `GC`.
- `Compiler`.
- `Internal`.
- `Symbol`.
- `Arena Chunk`.
- `Module` and other groups depending on JDK.

NMT typically shows reserved and committed. This is HotSpot accounting, not actual RSS.

### 7.3. Baseline and Diff

Set a baseline:

~~~shell
jcmd <pid> VM.native_memory baseline
~~~

After the workload runs or after a deploy:

~~~shell
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Diff helps identify which category grows over time. For example:
- `Thread` committed grows alongside platform threads.
- `Class` grows with dynamic class loading.
- `Code` grows as the JIT compiles more methods.
- `Java Heap` committed grows due to heap expansion.

### 7.4. Limits of NMT

NMT does not fully track allocations from:
- Third-party native libraries.
- JNI code calling `malloc`/`new` directly.
- Allocators or drivers external to HotSpot.
- Memory accounted to the cgroup by the kernel or filesystem cache.

Thus, low NMT does not prove the process lacks native memory growth. If RSS climbs while NMT cannot explain it, check `smaps_rollup`, mappings, native library instrumentation, and cgroup `memory.stat`.

## 8. Java Memory Budget in a Container

A Java container typically uses multiple memory areas:

~~~text
Container memory limit
|
+-- Java heap
+-- Metaspace / compressed class space
+-- JIT code cache
+-- Direct and mapped buffers
+-- Platform thread stacks
+-- GC and JVM native structures
+-- JNI / FFM / native libraries
+-- Memory-mapped files and file cache
+-- Kernel/socket memory
+-- Sidecars or other processes in the same cgroup
+-- Headroom for bursts and runtime overhead
~~~

Do not mechanically add all metrics because they can overlap. The goal is to budget memory groups against actual cgroup and process accounting.

### 8.1. Xmx Should Not Equal the Container Limit

Illustrative example: container limit is 6 GiB. If `Xmx=6g` is set, the heap can consume nearly the entire budget under load, leaving out Metaspace, code cache, direct buffers, thread stacks, native libraries, and kernel/file cache.

A safer approach:
1. Measure peak RSS and cgroup usage of a representative workload.
2. Measure heap committed/used and post-GC live set.
3. Measure Metaspace, code cache, and direct/mapped buffers.
4. Measure thread count and stack memory.
5. Measure NMT categories.
6. Identify off-JVM memory not explained by NMT.
7. Reserve headroom for bursts, GC, deployment overlap, and file cache.
8. Select `Xmx` within the remaining budget and benchmark.

There is no single fixed `Xmx`/container ratio suitable for every application. The ratio depends on workload, collector, thread count, direct I/O, framework, and native libraries.

### 8.2. Committed Heap Does Not Equal Heap RSS

The JVM can reserve and commit heap regions larger than the pages already touched. RSS rises as pages are faulted into RAM. Thus:
- Heap max is the limit.
- Heap committed is the region the JVM has committed.
- Heap used is the object volume currently counted as in use.
- RSS is resident pages of the entire process.

Do not expect a 1 GiB rise in heap committed to always raise RSS by exactly 1 GiB at the exact same instant. Page touching, zeroing, OS accounting, and collector behavior affect the outcome.

### 8.3. Container Awareness and Heap Ergonomics

Modern JDKs support detecting container limits to pick ergonomic heap sizing. On HotSpot, `MaxRAMPercentage` and `InitialRAMPercentage` can influence heap sizing.

However, ergonomics do not guarantee total process memory always stays below the cgroup limit. The JVM cannot know every native allocation by external libraries or every sidecar sharing the cgroup.

Check runtime:

~~~shell
java -XshowSettings:system -version
jcmd <pid> VM.flags -all
java -Xlog:os+container=info -version
~~~

Syntax and output depend on the JDK. Verify container support, the memory limit seen by the JVM, and overriding flags in the exact runtime build.

## 9. Reading Kubernetes Memory Metrics

### 9.1. kubectl top

Commands:

~~~shell
kubectl top pod <pod> -n <namespace>
kubectl top pod <pod> -n <namespace> --containers
~~~

typically display CPU and memory working set via the Metrics API. These are convenient for quick checks, not a substitute for cgroup files or process-level diagnostics.

If a pod has multiple containers, use `--containers` to distinguish the application container from sidecars.

### 9.2. requests and limits

In Kubernetes:
- Memory `request` serves scheduling and QoS/resource decisions.
- Memory `limit` is typically enforced by the runtime using cgroups.
- Working set from the metrics pipeline is not the limit.
- A container can be `OOMKilled` when memory accounting exceeds the limit even if heap used is low.

Inspect actual configuration:

~~~shell
kubectl describe pod <pod> -n <namespace>
kubectl get pod <pod> -n <namespace> -o yaml
~~~

Check container resource requests/limits and termination states. Declared manifests are not always the final configuration after admission policies or mutations; inspect the created pod.

### 9.3. Metrics Server, kubelet, and cAdvisor

`kubectl top` reads from the Metrics API, typically provided by Metrics Server. Node/container data may flow through kubelet and cAdvisor or runtime metrics.

Version differences can affect:
- Working set formula.
- Scrape frequency.
- Data latency.
- Handling of inactive file cache.
- Container/pod aggregate presentation.

When investigating OOMs near the limit, pull cgroup metrics directly or detailed node telemetry rather than relying on a single `kubectl top` point.

## 10. Docker and Container Runtime Metrics

Docker stats provides a resource snapshot:

~~~shell
docker stats <container>
~~~

Memory output may display usage and limit, though cache presentation and formulas depend on Docker version, platform, and cgroup mode.

Use `inspect` to check configured limits:

~~~shell
docker inspect <container>
~~~

Check `State`, `HostConfig` memory settings, and runtime state. Cross-check with cgroup files inside the container or on the host when precision is needed.

Do not assume `docker stats`, `kubectl top`, and `memory.current` must match. They can differ due to:
- Working-set calculation.
- Cache subtraction.
- Sampling intervals.
- Container/pod aggregation.
- Shared pages and process scope.
- Runtime/cgroup version.

## 11. Linux Process and Cgroups: Capturing Metrics Side by Side

An investigative snapshot set should collect these groups around the same time.

### 11.1. Process Metrics

~~~shell
grep -E 'VmRSS|VmHWM|VmSize|VmPeak|Threads' /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
~~~

Read:
- Current and peak RSS.
- Virtual size.
- PSS and private/shared pages.
- Thread count.

### 11.2. Cgroup v2 Metrics

~~~shell
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.peak
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
~~~

If the process sits in a nested cgroup, find the path from `/proc/<pid>/cgroup` and mount information. Do not read the root cgroup when the process actually lives in a child cgroup.

### 11.3. JVM Metrics

~~~shell
jcmd <pid> VM.flags -all
jcmd <pid> GC.heap_info
jcmd <pid> VM.native_memory summary scale=MB
~~~

The NMT command works only if NMT was enabled at startup. Supplement with JMX metrics for:
- Heap used/committed/max.
- Non-heap memory.
- Memory pools.
- Direct/mapped buffer pools.
- Class loading.
- Thread counts.

### 11.4. Snapshot Comparison

| Metric | Hypothetical Value | Scope |
|---|---:|---|
| cgroup `memory.current` | 5.4 GiB | Entire cgroup |
| cgroup `memory.max` | 6.0 GiB | Hard limit |
| Kubernetes working set | 4.9 GiB | Estimated active working set |
| Java heap used | 2.2 GiB | Heap objects currently counted as used |
| Java heap committed | 3.0 GiB | Committed heap |
| Process RSS | 4.6 GiB | Resident pages of the JVM process |
| Process PSS | 4.1 GiB | RSS apportioned for shared pages |
| Direct buffer `memoryUsed` | 0.5 GiB | Direct buffer pool |
| NMT `Thread` committed | 0.3 GiB | One HotSpot native memory group |

These values are illustrative and cannot be added into a grand total. Resident heap pages are already inside RSS; direct buffer pages can be inside RSS; NMT categories can overlap with process resident pages; cgroup also includes file cache/kernel memory.

## 12. Example: Low Heap yet Container Near OOM

Suppose:
- `memory.max`: 6 GiB.
- `memory.current`: 5.8 GiB.
- Kubernetes working set: 5.3 GiB.
- Java heap used: 2.0 GiB.
- Process RSS: 4.9 GiB.
- Direct buffer pool `memoryUsed`: 0.8 GiB.
- NMT `Class`/`Thread`/`Code`/`GC` and native categories are elevated.
- `memory.stat` shows file cache and kernel memory also take a notable share.

You cannot conclude the JVM uses only 2 GiB merely because heap used is 2 GiB. Off-heap regions and cgroup accounting account for the remainder.

Workflow:
1. Capture `smaps_rollup` to see RSS/PSS/private/shared.
2. Read `memory.stat` to inspect anon/file/kernel.
3. Read `BufferPoolMXBean` and direct buffer limits.
4. Read NMT diff to see whether `Thread`, `Class`, `Code`, `GC`, or `Internal` grew.
5. Check thread count and stack size.
6. Check native libraries, JNI/FFM, and memory mappings.
7. Verify whether other processes/sidecars share the cgroup.
8. Adjust `Xmx` or native allocations after locating the growing component.

### 12.1. Example: kubectl top Lower Than memory.current

If `kubectl top` reports 4.7 GiB while `memory.current` is 5.5 GiB:
- Working set may have subtracted inactive file cache.
- Metrics Server may have sampled at a different timestamp.
- Pod aggregate and cgroup path may differ.
- The runtime may calculate cache differently.

Check `memory.stat`, scrape timestamps, and metrics source. Do not automatically treat the discrepancy as a JVM bug.

### 12.2. Example: RSS Larger Than Heap Committed

If RSS is 5 GiB while heap committed is 3 GiB:
- RSS also includes resident Metaspace, code cache, stacks, direct buffers, and native mappings.
- Shared library pages can also sit in RSS.
- Mapped files and native allocations can contribute.

This is normal for a JVM. Use NMT, `BufferPoolMXBean`, and `smaps_rollup` to decompose it.

## 13. Memory Pressure, Reclaim, and OOM Kill

A container can experience memory pressure before OOM kill:
- The kernel reclaims file cache.
- The cgroup exceeds `memory.high` and gets throttled.
- Allocation latency increases.
- The process slows down or health checks time out.
- If reclaim is insufficient upon hitting `memory.max`, a cgroup OOM condition can occur.

Cgroup v2 events:

~~~shell
cat /sys/fs/cgroup/memory.events
~~~

Monitor the counters:
- `high`: times `memory.high` was exceeded.
- `max`: times charge attempts hit `memory.max`.
- `oom`: times the cgroup entered OOM state.
- `oom_kill`: processes terminated by the OOM killer.

Counters can be cumulative and hierarchical. Capture a baseline before the workload and compare diffs. Looking only at absolute values after days of uptime can mislead.

### 13.1. File Cache Is Reclaimable Yet Carries a Cost

Portions of file cache are reclaimed by the kernel when memory is needed. However, reclaim can increase disk I/O or latency when data must be re-read. Therefore, working set minus inactive file does not always accurately represent performance cost.

An application reading JARs, classpath resources, memory-mapped data, or large files can affect file cache. When a container nears its limit, inspect `memory.stat` and I/O metrics instead of watching heap alone.

### 13.2. Shared Memory and Sidecars

Inside a pod, containers typically have separate cgroups and may have pod-level accounting depending on runtime/metrics. Logging sidecars, proxies, or agents can consume significant memory.

Inspect by container and by pod:
- Application container.
- Sidecar proxy.
- Logging/monitoring agent.
- Completed init containers (typically consume no memory after exiting).
- Auxiliary processes inside the same container.

Do not attribute all pod memory to the JVM process.

## 14. Common Interpretation Mistakes

| Misconception | Accurate Understanding |
|---|---|
| Memory limit is `Xmx` | Limit belongs to the cgroup; `Xmx` only caps the Java heap |
| Working set equals RSS | Kubernetes working set typically subtracts inactive file cache; RSS is process resident pages |
| Windows working set equals Kubernetes working set | The two terms have different semantics |
| RSS is memory exclusive to the process | RSS can include shared pages across multiple processes |
| Total RSS equals cgroup `memory.current` | Shared pages, file cache, kernel memory, and scope make the two differ |
| High `VmSize` means heavy RAM usage | `VmSize` is virtual address space, not resident memory |
| Heap used is all JVM memory | Heap is only one area; there are also Metaspace, stacks, buffers, and native |
| Non-heap equals all native memory | Non-heap MXBean does not cover every native allocation |
| NMT equals RSS | NMT tracks HotSpot categories, not resident pages |
| `BufferPoolMXBean` tracks every native buffer | It tracks exposed NIO buffer pools, not all FFM/JNI allocations |
| Heap committed must equal heap RSS | Committed and resident are different accounting models |
| `kubectl top` must equal `memory.current` | Metrics can use working-set formulas and different sampling |
| High `memory.current` is always a Java leak | It can stem from cache, kernel, sidecars, mapped pages, or native libraries |
| Working set below limit means no pressure | `memory.high`, reclaim, and peaks can still hurt latency |
| Increasing `Xmx` uses memory efficiently | A larger `Xmx` can cause cgroup OOM due to lack of native headroom |

## 15. Container Memory Diagnostic Workflow

When a Java container approaches its memory limit:

1. **Confirm scope:** container cgroup, pod, process, or whole node.
2. **Identify cgroup version/path:** read `/proc/<pid>/cgroup` and mount info.
3. **Capture cgroup snapshot:** `memory.current`, `memory.max`/`high`/`peak`, `memory.stat`, and `memory.events`.
4. **Capture process snapshot:** `VmRSS`, `VmHWM`, `VmSize`, `smaps_rollup`, and thread count.
5. **Capture JVM snapshot:** heap used/committed/max, memory pools, `BufferPoolMXBean`, and runtime flags.
6. **Capture NMT:** summary and diff if enabled from startup.
7. **Synchronize timestamps:** collect metrics near the same time and record timestamp/instance ID.
8. **Decompose discrepancies:** heap, direct buffers, Metaspace, stacks, code cache, native libraries, file cache, kernel, and sidecars.
9. **Check pressure:** `memory.high`, reclaim, `max`/`oom`/`oom_kill` counters, and cgroup peak.
10. **Check workload:** allocation rate, request concurrency, buffer sizes, thread count, and mapped files.
11. **Find trends:** post-startup baseline, peak during traffic, post-GC, and post-deploy.
12. **Formulate hypotheses:** heap retention, direct-buffer leak, thread growth, class loader leak, native allocation, or cgroup cache.
13. **Change one factor:** `Xmx`, pool size, concurrency, lifecycle, or container limit.
14. **Re-benchmark:** same workload, JDK, CPU quota, and memory limit.
15. **Verify headroom:** peak memory stays under limit with safety margin during bursts and deploys.
16. **Archive evidence:** cgroup files, process metrics, JMX/NMT, GC/JFR, and runtime configuration.

## 16. Designing Readable Dashboards

Dashboards should separate panels by scope rather than placing everything on one axis and labeling it all "memory."

### 16.1. Container/Cgroup Panel

- `memory.current`.
- `memory.max` and `memory.high`.
- `memory.peak`.
- Working set from the metrics pipeline.
- `memory.events`: `high`, `max`, `oom`, `oom_kill`.
- `memory.stat` anon/file/kernel.

### 16.2. Process Panel

- RSS and peak RSS.
- PSS.
- `VmSize` when diagnosing address space.
- Thread count.
- Process start time and restart count.

### 16.3. JVM Panel

- Heap used/committed/max.
- Old/young pool usage by collector.
- Metaspace and compressed class space.
- Code cache.
- Direct/mapped buffer pools.
- Class loading/unloading.
- Thread counts and GC metrics.
- NMT category diffs if collected.

### 16.4. Workload Panel

- Request rate.
- In-flight requests.
- Queue depth/wait.
- Payload size.
- Connection pool usage.
- p95/p99 latency.
- Error/timeout/retry rate.

Use the same time range and annotate deploys, traffic spikes, batch jobs, GC pauses, and container restarts. Avoid stacking cgroup bytes and JVM heap bytes on the same stacked chart when they overlap.

## 17. Key Takeaways

- Memory limit is the cgroup/container boundary; `Xmx` limits only the Java heap.
- Kubernetes working set is typically cgroup usage minus inactive file cache, yet it is an estimate dependent on the metrics pipeline.
- Windows process working set has a different meaning from Kubernetes working set.
- RSS is resident pages of a process; it can include shared pages and does not equal cgroup memory.
- PSS apportions shared pages proportionally, useful when analyzing process memory.
- `VmSize`/`VmPeak` is virtual address space, not resident RAM.
- Heap used, committed, and max are three distinct metrics; heap metrics do not represent the whole JVM process.
- Non-heap MXBean is not all native memory.
- `BufferPoolMXBean` tracks exposed direct/mapped NIO pools, not all FFM/JNI allocations.
- NMT measures selected HotSpot native categories; it does not fully cover native libraries or kernel/file cache.
- Cgroup v2: `memory.current`, `memory.max`, `memory.high`, `memory.peak`, `memory.stat`, and `memory.events` are vital data sources.
- `memory.high` can induce reclaim/throttling before OOM; `memory.max` is the hard limit.
- `kubectl top` typically shows working set, not a direct mirror of `memory.current`.
- `docker stats`, RSS, PSS, NMT, and JVM metrics cannot be summed mechanically because scopes and overlaps differ.
- Build a memory budget for heap, Metaspace, code cache, direct buffers, stacks, native libraries, file cache, kernel, and sidecars.
- Investigate using aligned timestamps and the exact process/container instance; verify with representative workloads and peak memory.

When numbers disagree, ask which scope each metric measures and which memory pages it counts. Cgroups show how close the container is to its limit; working set estimates active memory; RSS/PSS shows process resident pages; JVM metrics break down exposed heap and runtime regions. Combining these with `memory.stat`, NMT, and workload metrics pinpoints the true source of memory growth and helps set `Xmx`/limits with appropriate headroom.

## References

- Linux cgroup v2 memory controller: https://docs.kernel.org/admin-guide/cgroup-v2.html
- Linux proc process status: https://man7.org/linux/man-pages/man5/proc_pid_status.5.html
- Linux proc smaps: https://man7.org/linux/man-pages/man5/proc_pid_smaps.5.html
- Kubernetes resource metrics and kubectl top: https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/
- Kubernetes resource management for Pods and containers: https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/
- Java Management Extensions MemoryMXBean: https://docs.oracle.com/en/java/javase/24/docs/api/java.management/java/lang/management/MemoryMXBean.html
- BufferPoolMXBean: https://docs.oracle.com/en/java/javase/24/docs/api/java.management/java/lang/management/BufferPoolMXBean.html
- Native Memory Tracking: https://docs.oracle.com/en/java/javase/24/vm/native-memory-tracking.html
- jcmd command reference: https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html

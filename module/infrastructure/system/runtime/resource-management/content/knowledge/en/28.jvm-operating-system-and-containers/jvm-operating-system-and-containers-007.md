# Reading Cgroup Metrics Appropriate for the Deployment Environment Version

## 1. Why Must You Read the Right Cgroup Metrics?

A JVM running inside a container remains constrained by limits enforced by the Linux kernel and runtime. These limits can cover CPU time, permitted CPU sets, memory, swap, process/thread counts, and I/O. The JVM can detect some limits via container awareness, yet applications and operational tools still need to read cgroups accurately to confirm what resources are actually granted.

Looking solely at the heap or CPU count reported by the JVM can miss scenarios such as:

- Heap has free space yet the container nears its memory limit due to direct memory, thread stacks, metaspace, native allocations, or page cache.
- Average CPU usage is low yet the process is quota-throttled over short intervals, driving up latency.
- The JVM reports more processors than the actual CPU quota allows it to use.
- The container avoids a heap OOM yet suffers a kernel OOM kill because total cgroup memory exceeds the limit.
- A child container sees an uncapped limit in its own cgroup while a parent or pod cgroup enforces a tighter cap.
- OS, JVM, Docker, and Kubernetes metrics measure different scopes.

`cgroup` (control groups) is the Linux mechanism for organizing processes into groups and enforcing resource limits or accounting. Cgroup v1 and v2 differ in file structures, metric names, and certain semantics. You cannot take v2 file names and assume they always exist on v1.

This lesson focuses on identifying cgroup versions and mount paths, reading CPU/memory/PID/I/O metrics, correlating them with the JVM and container runtime, and using those figures to diagnose saturation or memory pressure.

## 2. Distinguishing Process, JVM, and Cgroup Metrics

Three measurement layers answer different questions.

| Scope | Examples | Question answered |
|---|---|---|
| JVM | Heap used, non-heap, GC, thread count, `BufferPoolMXBean` | Which resources managed or observed by the JVM is it using? |
| Process | RSS, virtual memory, CPU time, file descriptors | How many OS-level resources is the Java process occupying? |
| cgroup | `memory.current`, `memory.max`, `cpu.stat`, `pids.current` | How is the process/container group accounted and constrained? |
| Node/host | Total CPU, RAM, pressure, disk/network | What load is the host or node bearing from all workloads? |

Do not sum or directly compare figures without verifying their scopes.

For example, heap used reflects only the heap portion currently in use as reported by the JVM. Process RSS covers resident pages belonging to the process, potentially spanning heap, native memory, mapped pages, and shared pages per kernel accounting. Cgroup `memory.current` can include memory charged to processes in the cgroup and descendants, plus certain page cache/kernel memory depending on kernel configuration.

Therefore:

- Small heap used does not prove the container has plenty of memory left.
- A process's RSS does not necessarily equal the cgroup's `memory.current`.
- `memory.current` is not the sum of heaps across JVMs in the container.
- JVM CPU usage does not reveal whether the entire cgroup is constrained by quota or ancestor limits.

When diagnosing, place metrics side by side over the same time interval and explicitly note units, scope, and sampling timestamps.

## 3. Identifying Cgroup Version and Hierarchy

### 3.1. Reading `/proc/self/cgroup`

The `/proc/self/cgroup` file describes which cgroup path the current process belongs to in each hierarchy.

Example cgroup v2 format:

    0::/system.slice/my-service.service

A line with hierarchy ID `0` and an empty controller list typically denotes the unified cgroup v2 hierarchy.

Example cgroup v1 format:

    5:cpu,cpuacct:/docker/abc123
    4:memory:/docker/abc123
    7:pids:/docker/abc123

In cgroup v1, each controller or group of controllers can be mounted in a separate hierarchy. CPU, memory, and pids can therefore have different paths or mount points.

Some systems run in hybrid mode, where some controllers run v1 and others run v2. Do not deduce the version solely from whether a single metric file is present or absent.

You can check in a Linux shell:

    cat /proc/self/cgroup

This command must run inside the target container/process namespace being investigated. Running it on the host may return hierarchy paths different from those visible inside the container.

### 3.2. Reading Mount Information

`/proc/self/cgroup` shows the cgroup path, while `/proc/self/mountinfo` shows where the cgroup filesystem is mounted and what its mount root is.

You can search for relevant lines:

    grep -E ' - cgroup2? ' /proc/self/mountinfo

Or use `findmnt` if installed in the environment:

    findmnt -t cgroup,cgroup2

For cgroup v2, the filesystem type is typically `cgroup2`. For v1, the filesystem type is `cgroup`, and mount options/super options indicate which controllers are attached.

Do not assume every system mounts at `/sys/fs/cgroup`. Runtimes, systemd, Kubernetes, cgroup namespaces, and delegation settings can result in different mount points or mount roots.

### 3.3. Combining Cgroup Path with Mount Root

When locating metric files:

1. Get the controller path from `/proc/self/cgroup`.
2. Find the corresponding mount in `/proc/self/mountinfo`.
3. Read the mount root and mount point of that filesystem.
4. Map the hierarchy path onto the mount point.
5. Verify the file actually exists before reading.
6. Inspect parent cgroups if inherited limits need to be understood.

If the mount root is not `/`, you cannot append the cgroup path verbatim to the mount point. You must strip the hierarchy prefix matching the mount root before joining. Inside a cgroup namespace, a process may see a subtree as if it were the root; paths inside the namespace can differ from host paths.

### 3.4. Checking Parent Cgroups as Well

Limits can be set on a parent cgroup, such as a pod, slice, or workload group. A child container may have `memory.max` set to `max` yet still be bounded by a finite `memory.max` from an ancestor.

When investigating capacity, do not read only the leaf cgroup. Walk up any observable ancestors to find the tightest constraint. Some mount namespaces restrict visibility of the full host hierarchy; note the observable limits and supplement with runtime/orchestrator metrics.

## 4. Reading CPU Metrics in Cgroup v2

### 4.1. `cpu.max`: Quota and Period

The `cpu.max` file has two fields:

    quota period

Example:

    150000 100000

Quota and period are measured in microseconds. The `quota/period` ratio represents the maximum average CPU time, in equivalent cores, that the cgroup can use within a cycle.

\[
C_{\text{quota}} = \frac{\text{quota}}{\text{period}}
\]

In the example above:

\[
C_{\text{quota}} = \frac{150000}{100000} = 1.5
\]

The cgroup can use an average maximum of roughly 1.5 CPU cores under quota, even if `cpuset` allows running across more CPUs.

If the quota field is `max`, the controller enforces no hard CPU quota at that cgroup. This does not mean the workload is unconstrained by `cpuset`, ancestor quotas, or node CPU contention.

### 4.2. `cpu.stat`: Usage and Throttling

`cpu.stat` in cgroup v2 typically includes fields such as:

- `usage_usec`: total CPU time consumed.
- `user_usec`: CPU time in user mode.
- `system_usec`: CPU time in kernel mode.
- `nr_periods`: number of quota periods elapsed.
- `nr_throttled`: number of periods throttled.
- `throttled_usec`: total throttling time recorded.

Field names may vary by kernel/controller version. Inspect the actual file content before writing parsers.

Example:

    cat /sys/fs/cgroup/cpu.stat

Take two samples separated by a time interval to compute deltas. The fraction of throttled periods can be estimated as:

\[
R_{\text{throttled}} =
\frac{\Delta nr_{\text{throttled}}}
{\Delta nr_{\text{periods}}}
\]

This is the fraction of periods with throttling, not the percentage of CPU capacity lost. Also inspect deltas for `throttled_usec`, `usage_usec`, and workload latency. Do not interpret this ratio as CPU utilization percentage.

### 4.3. `cpu.weight` and `cpu.max` Differ

`cpu.weight` is the relative CPU sharing weight across cgroups under contention. It is not a hard cap in cores. `cpu.max` expresses the quota/period capping CPU time.

If a cgroup has `cpu.max` set to `max` yet a low `cpu.weight`, the workload can still receive less CPU when the node is busy. When the node is idle, the workload can use more CPU subject to other bounds.

### 4.4. `cpuset.cpus.effective`

If the `cpuset` controller is enabled and exposed, `cpuset.cpus.effective` lists the CPUs the cgroup is actually permitted to run on after applying hierarchy constraints. The file may not exist if the controller is not enabled or not mounted in the current namespace.

Example:

    cat /sys/fs/cgroup/cpuset.cpus.effective

The value may be a list or range such as `0-3,8-9`. Count the CPUs in this set to determine placement bounds. Effective available CPUs are typically bounded by both `cpuset` and quota:

\[
C_{\text{effective}} \le
\min(C_{\text{cpuset}}, C_{\text{quota}})
\]

If quota is unlimited, use `cpuset` as the placement limit while still accounting for CPU contention/weight. Ancestors may set tighter quotas.

## 5. Reading CPU Metrics in Cgroup v1

### 5.1. `cpu.cfs_quota_us` and `cpu.cfs_period_us`

In cgroup v1, the `cpu` controller typically provides:

- `cpu.cfs_quota_us`: CPU time quota per period.
- `cpu.cfs_period_us`: duration of one period.
- `cpu.shares`: relative CPU sharing weight.
- `cpu.stat`: period and throttling counts.

Example:

    cat cpu.cfs_quota_us
    cat cpu.cfs_period_us

If quota is `-1`, the cgroup has no hard CFS quota at that hierarchy level. If quota is positive:

\[
C_{\text{quota}} =
\frac{\text{cpu.cfs\_quota\_us}}
{\text{cpu.cfs\_period\_us}}
\]

`cpu.shares` is a relative weight under CPU contention and cannot be converted directly into guaranteed cores.

### 5.2. `cpu.stat` and `cpuacct`

`cpu.stat` in v1 typically contains `nr_periods`, `nr_throttled`, and `throttled_time`. `throttled_time` is typically measured in nanoseconds, differing in unit from `throttled_usec` in cgroup v2.

The `cpuacct` controller provides accounting metrics such as `cpuacct.usage`, typically in cumulative nanoseconds of CPU time. You can take deltas to compute average cores used over an interval:

\[
C_{\text{used}} =
\frac{\Delta CPU_{\text{time}}}
{\Delta t_{\text{wall}}}
\]

Both quantities must be converted to the same time unit. The result can exceed 1 if the process uses multiple cores concurrently.

### 5.3. `cpuset.cpus`

In cgroup v1, `cpuset.cpus` shows the set of CPUs assigned to the cgroup; also check ancestors and effective configuration if provided by the system. Do not treat `cpu.shares` as a `cpuset` or hard quota.

## 6. Reading Memory Metrics in Cgroup v2

### 6.1. `memory.current` and `memory.max`

`memory.current` represents the amount of memory currently charged to the cgroup and its descendants. `memory.max` is the hard limit; `max` indicates no hard limit at that cgroup.

Example:

    cat /sys/fs/cgroup/memory.current
    cat /sys/fs/cgroup/memory.max

Cgroup-level headroom can be estimated as:

\[
M_{\text{headroom}} =
M_{\text{max}} - M_{\text{current}}
\]

Only subtract when `memory.max` is finite and both metrics belong to the same cgroup/hierarchy. If `memory.max` is `max`, look for ancestors or orchestrator limits.

`memory.current` is not just the Java heap. It can include anonymous memory, file cache, and other memory types charged to the cgroup by the kernel. Read `memory.stat` to understand the breakdown.

### 6.2. `memory.high` and Reclaim Pressure

`memory.high` is a soft pressure threshold. When a cgroup exceeds this threshold, the kernel can reclaim memory and throttle allocations to regulate usage. This is not the same as the `memory.max` hard limit.

A workload may experience rising latency without touching `memory.max` because `memory.high` triggers reclaim pressure. Monitor `memory.events` and `memory.pressure` alongside latency to spot this condition.

### 6.3. `memory.stat`: Memory Breakdown

`memory.stat` provides accounting components. Common fields include:

- `anon`: anonymous memory.
- `file`: file-backed memory and page cache per kernel accounting.
- `kernel`: kernel memory charged to the cgroup.
- `slab`: part of slab memory.
- `sock`: socket-related memory on supporting kernels.
- `file_mapped`: mapped file-backed pages.
- `inactive_file`/`active_file` and `inactive_anon`/`active_anon`.

Field names and availability vary across kernels. Do not assume every field exists on every node. Sub-fields do not always sum simply to `memory.current` due to hierarchical relationships and accounting rules.

### 6.4. `memory.events` and OOM

`memory.events` exposes counters such as:

- `low`: number of times the low threshold was breached.
- `high`: number of times `memory.high` was hit.
- `max`: number of times `memory.max` was hit.
- `oom`: number of times the cgroup entered an OOM state.
- `oom_kill`: number of processes terminated by the OOM killer.
- `oom_group_kill`: number of group OOM kills if supported by the kernel.

Example:

    cat /sys/fs/cgroup/memory.events

These are cumulative counters. Take deltas over time to detect newly occurring events; do not draw conclusions merely from a non-zero value after days of uptime.

`memory.events` may reflect events in the cgroup and descendants per kernel semantics; `memory.events.local` (if present) narrows scope to local. Read the right file and document the scope when building dashboards.

### 6.5. Swap

Cgroup v2 can expose `memory.swap.current` and `memory.swap.max`. They indicate swap currently charged and the cgroup's swap limit. Not every environment permits swap; `memory.swap.max` may be `max` or `0` depending on configuration.

If swap is active, latency can jump sharply as pages swap out/in. Correlate swap metrics with memory pressure and latency rather than looking solely at `memory.current`.

## 7. Reading Memory Metrics in Cgroup v1

### 7.1. `memory.usage_in_bytes` and `memory.limit_in_bytes`

In cgroup v1, common files include:

- `memory.usage_in_bytes`: memory currently charged.
- `memory.limit_in_bytes`: memory limit.
- `memory.failcnt`: count of failed charges due to the limit.
- `memory.stat`: memory breakdown by category.
- `memory.memsw.usage_in_bytes` and `memory.memsw.limit_in_bytes`: memory plus swap if the `memsw` controller is enabled.

Example:

    cat memory.usage_in_bytes
    cat memory.limit_in_bytes
    cat memory.failcnt

`memory.usage_in_bytes` can be an approximate accounting figure due to how the kernel updates per-CPU counters. Track trends and cross-check `memory.stat` rather than treating a single sample as exact.

Some systems use a very large value as an unlimited sentinel in `memory.limit_in_bytes`. Do not interpret a huge value as an actual limit without verifying configuration and ancestors.

### 7.2. `memory.stat` and Cache

`memory.stat` in v1 typically has fields like `cache`, `rss`, `mapped_file`, `pgfault`, `pgmajfault`, and various inactive/active page types. Exact names and meanings depend on kernel and controller version.

Do not directly compare cgroup v1's `rss` field with v2's `memory.current` as equivalent metrics. `memory.current` covers a different accounting scope.

### 7.3. Fail Count and OOM Evidence

An increasing `memory.failcnt` indicates charges hit the limit in controller accounting. It does not mean a process was killed every time. Combine with kernel logs, container state, exit codes, and orchestrator events to confirm OOM kills.

When a container restarts, counters may reset with the new cgroup lifecycle. Record container ID/pod UID alongside metrics to avoid stitching two lifecycles together by mistake.

## 8. Reading PID and Thread Limits

### 8.1. `pids.current` and `pids.max`

The `pids` controller limits the number of tasks in a cgroup. In Linux, threads also count toward task count under `pids` controller semantics, so a JVM with many platform threads can approach `pids.max` even when few processes appear.

In cgroup v2, you typically have:

    cat /sys/fs/cgroup/pids.current
    cat /sys/fs/cgroup/pids.max

In cgroup v1, the `pids` controller also provides `pids.current` and `pids.max` when mounted.

If `pids.current` nears `pids.max`, spawning new threads or processes can fail. The JVM may report an error creating a native thread while the heap still has plenty of room. Check JVM thread count, auxiliary processes, and ancestor limits.

### 8.2. Distinguishing `pids` Limits from JVM Thread Limits

The JVM can fail to create threads due to:

- Cgroup `pids.max`.
- `ulimit` or `RLIMIT_NPROC`.
- Insufficient native memory for thread stacks.
- Address space or kernel limits.
- Uncontrolled application thread growth.

Do not blame every `unable to create native thread` error on `pids.max`. Inspect cgroup `pids`, process limits, and memory/stack usage simultaneously.

## 9. Reading I/O Metrics When Supported by Controllers

### 9.1. Cgroup v2 `io.stat`

`io.stat` can provide per-device I/O accounting, typically listing `major:minor` and fields such as `rbytes`, `wbytes`, `rios`, `wios`, `dbytes`, `dios`.

Example:

    cat /sys/fs/cgroup/io.stat

Values indicate bytes and read/write operations charged to the cgroup per device. Compute deltas over time to measure throughput. Interpreting I/O latency requires additional metrics from block devices, filesystems, or the application; `io.stat` does not by itself report how long each request took.

### 9.2. Cgroup v1 `blkio`

In cgroup v1, the `blkio` controller may expose files such as `blkio.throttle.io_service_bytes`, `blkio.throttle.io_serviced`, and service time/wait metrics depending on kernel configuration.

Do not assume every system enables throttling or provides the same set of files. Check mounts/controllers and read the actual files.

### 9.3. I/O Pressure

An application may have CPU and memory headroom yet still run slowly due to storage. Combine I/O accounting with PSI (Pressure Stall Information) if supported by the kernel and cgroup mount. Pressure files typically reflect the time tasks are stalled waiting on CPU, memory, or I/O.

On systems supporting PSI, common files are `cpu.pressure`, `memory.pressure`, and `io.pressure`. PSI can exist at both system and cgroup levels; verify the exact scope before comparing. Cgroup v1 or kernels/builds without this feature enabled may not expose pressure files.

## 10. JVM Container Awareness by JDK Version

### 10.1. The JVM Must Detect Container Limits

The JVM uses OS information to pick defaults such as effective processor count and heap memory limits. If the JVM lacks cgroup awareness or reads the wrong hierarchy, it may size based on the host rather than the container.

Consequences can include:

- The garbage collector or common pool assuming far too many CPUs.
- Default heap sized too large for the memory limit.
- Thread pools scaling to the host's processor count.
- GC and scheduling misaligned with actual quota.

Container awareness depends on JDK distribution, update level, OS, and cgroup version. Do not look only at the major version and assume every vendor build behaves identically.

### 10.2. HotSpot JDK 10 and Later

HotSpot has included Linux container support since JDK 10. In popular distributions, `UseContainerSupport` is enabled by default on supported platforms, though the exact vendor/build and running flags must be verified.

Flags can be inspected via:

    java -XX:+PrintFlagsFinal -version

Look for `UseContainerSupport`, `ActiveProcessorCount`, `MaxRAMPercentage`, `InitialRAMPercentage`, and related flags. For a running process, use `jcmd` with the right PID to view flags and JVM info:

    jcmd <pid> VM.flags
    jcmd <pid> VM.info

On JDKs supporting unified logging, container logging can be enabled to see how the JVM detects cgroups:

    -Xlog:os+container=trace

Unified logging was introduced in JDK 9; verify exact tags and log levels on the running build. Do not apply this syntax to JDK 8.

### 10.3. HotSpot JDK 8 and Backports

Some OpenJDK/HotSpot 8u builds backported container awareness, commonly noted from the `8u191` branch onward on Linux x64. However, vendors may backport differently or apply custom patches. Older JDK 8 builds may see only host memory/CPU or provide limited support.

A specific item to verify is cgroup v2. Initial container awareness and unified cgroup v2 support did not land simultaneously in every JDK branch. Cgroup v2 support was added in later releases/updates and backported differently across vendors. Thus, a JVM with `UseContainerSupport` does not guarantee accurate reading of `cpu.max` or `memory.max` on every cgroup v2 host. Check release notes for the exact vendor/build, enable diagnostic logging if available, and compare JVM-detected processor/memory values against actual cgroup files.

Therefore check:

- Vendor and full build string from `java -version`.
- Actual flags in `PrintFlagsFinal`.
- `Runtime.availableProcessors()` from the process running inside the container.
- JVM logs or `VM.info` if supported by the build.
- Comparison against directly read cgroup CPU/memory limits.

Do not mechanically add legacy flags like `UseCGroupMemoryLimitForHeap` to every JDK 8 deployment. That flag belonged to older/experimental releases and may not exist or be appropriate in newer builds.

### 10.4. `ActiveProcessorCount`

Some HotSpot JDKs support the `ActiveProcessorCount` flag to override the processor count the JVM uses for sizing and certain internal pools. This flag is useful when intentionally configuring environments with special quotas or when the runtime fails to read cgroups as desired.

Do not use overrides to mask misconfigured cgroup limits. Choose values based on effective quota and cpuset, then measure thread pools, GC, the common pool, and throughput. Verify the flag exists in the exact JDK build before adding it to startup options.

## 11. Reconciling Heap and Container Memory

### 11.1. `Xmx` Is Not the Container Memory Limit

`-Xmx` caps only the maximum Java heap. The container must also hold:

- Metaspace and class metadata.
- Code cache and JIT compiler data.
- Platform thread stacks.
- Direct `ByteBuffer`s and native allocators.
- GC structures and JVM native structures.
- JNI/native library allocations.
- Memory-mapped files and resident pages.
- Page cache and other cgroup-charged memory.

Consequently, setting `Xmx` equal to `memory.max` can cause the container to OOM before the heap even reaches `Xmx`.

### 11.2. Example Memory Budget

Suppose a container's `memory.max` is 2 GiB. A trial configuration might allocate:

| Component | Illustrative budget |
|---|---:|
| Java heap max | 1.2 GiB |
| Metaspace/code cache/GC/JVM native | 180 MiB |
| Thread stacks | 160 MiB |
| Direct buffers and native libraries | 180 MiB |
| Expected file-backed/kernel charges | 80 MiB |
| Headroom | 248 MiB |
| **Total** | **2 GiB** |

These numbers are not a default formula. Measure actual `memory.current`, `memory.stat`, RSS, heap, and direct pools under representative load. Reserve headroom for bursts, GC, class loading, thread growth, and cleanup operations.

### 11.3. `MaxRAMPercentage` and Heap Sizing

Some HotSpot JVMs use `MaxRAMPercentage` to calculate maximum heap based on the memory detected by the JVM. When container awareness works, the JVM can use the container limit instead of host memory; otherwise, the heap may be sized far too large.

Verify the effective value with `PrintFlagsFinal` and `VM.flags`. Do not rely only on values written in manifests or Dockerfiles. Also remember `MaxRAMPercentage` does not automatically budget off-heap native memory.

### 11.4. Direct Memory

Direct buffer pools can be observed via `BufferPoolMXBean`. However, not every library native allocation lives inside these JVM pools. Cross-check:

- `BufferPoolMXBean` `direct`/`mapped`.
- Library allocator metrics.
- Process RSS.
- `memory.current` and `memory.stat`.
- NMT if enabled and within supported scope.

If `memory.current` grows while heap/direct pools remain flat, widen the investigation to native libraries, page cache, threads, sockets, and other processes in the cgroup.

## 12. Kubernetes, Docker, and Container Scopes

### 12.1. Requests and Limits in Kubernetes

CPU requests typically influence scheduling and relative CPU share during contention; CPU limits are enforced by the runtime/kernel via quota if supported by configuration. Memory requests primarily assist the scheduler in placing pods; memory limits are typically enforced via cgroups and can result in OOM kills when exceeded.

Do not treat CPU requests as guaranteed exclusive cores. Do not treat memory requests as hard memory caps.

### 12.2. Pod Cgroups and Container Cgroups

Depending on Kubernetes version, runtime, cgroup driver, and pod-level resource settings, cgroups may exist at both the pod level and per container. Pod-level metrics may aggregate multiple containers, while the Java process runs inside a single container.

When comparing `memory.current` with JVM metrics, verify whether the measured cgroup belongs to the container or the pod. If the pod runs sidecars, sidecar memory may appear in the overall pod cgroup without belonging to the Java process.

### 12.3. Docker and Display Tools

`docker stats` or `kubectl top` are helpful for quick trend checks, yet aggregation methods, sampling intervals, and metric scopes can vary. When precise diagnosis is needed, read the corresponding cgroup files and cross-check the runtime/orchestrator.

In Kubernetes, use `describe pod` and `events` to inspect `OOMKilled`, restart reasons, resource requests/limits, and scheduling. `kubectl top` depends on the metrics pipeline and can lag behind brief events.

### 12.4. Exit Codes and OOM Evidence

Exit code 137 typically indicates the process received `SIGKILL`, yet does not by itself prove cgroup OOM. Inspect container state reason, pod events, `memory.events`, kernel logs if accessible, and the state of all processes in the same cgroup.

A process may be killed by an operator or another subsystem. Corroborate multiple pieces of evidence before concluding OOM.

## 13. Repeatable Procedure for Reading Cgroup Metrics

### 13.1. Step 1: Record the Environment

Collect:

- `java -version` and vendor/build.
- Kernel version.
- Container runtime and orchestrator.
- Cgroup v1, v2, or hybrid.
- Cgroup path and mount path.
- CPU/memory/pids limits at leaf and ancestors.
- Replica count and container count in the pod if applicable.

Do not log secrets or tokens when capturing environment details.

### 13.2. Step 2: Take a Baseline

While the workload is in normal operation, record:

- `cpu.max` or v1 quota/period.
- Effective `cpuset`.
- `cpu.stat` and CPU accounting.
- `memory.current`, `memory.max`, `memory.high`.
- `memory.stat` and `memory.events`.
- `memory.swap` metrics if present.
- `pids.current`/`max`.
- `io.stat` or `blkio` metrics if present.
- JVM heap, non-heap, direct pools, thread count, and `availableProcessors`.
- Process RSS and CPU time.

Record timestamps and sampling intervals. Cumulative counters require at least two samples to calculate deltas.

### 13.3. Step 3: Sample Under Load

Sample across phases:

1. Idle.
2. Normal load.
3. Peak load.
4. Burst.
5. Slow downstream.
6. After load drops and queues drain.

Compare deltas for usage, throttling, OOM events, memory pressure, and latency. A single sample cannot separate static config limits from upward trends.

### 13.4. Step 4: Correlate Across Layers

If CPU latency increases:

- Compare `cpu.stat` throttling deltas.
- Check `cpu.max`/`cpu.cfs` quota and `cpuset`.
- Check ancestor quotas and `cpu.weight`.
- Compare process CPU time, JVM thread states, and host contention.
- Correlate CPU throttling with request latency.

If memory pressure increases:

- Compare `memory.current` against `memory.max` and `memory.high`.
- Read `memory.events` deltas.
- Break down `memory.stat`.
- Cross-check heap, direct pools, RSS, and thread counts.
- Inspect ancestor/pod cgroups and sidecars.

If thread creation fails:

- Check `pids.current`/`max`.
- Check `RLIMIT_NPROC` and process counts.
- Check native memory and stack allocations.
- Check JVM thread counts and thread dumps.

### 13.5. Step 5: Verify After Changes

After changing `Xmx`, `MaxRAMPercentage`, CPU quota, worker count, or thread pools:

- Confirm the JVM detects the expected processor/memory limits.
- Confirm `memory.current` stays away from the hard limit during peaks.
- Check throttling and latency.
- Check GC pauses and allocation pressure.
- Check OOM/`failcnt` counters.
- Check thread creation and `pids` headroom.
- Re-run the same workload for comparison.

Do not verify only that the manifest changed. Confirm the actual cgroup and running JVM process received the intended limits.

## 14. CPU Throttling Diagnosis Example

An API runs in a container with a CPU quota equivalent to 1.5 cores and a `cpuset` permitting 4 CPUs. The JVM reports `availableProcessors` as 2. During peak traffic, average CPU usage hovers around 1.4 cores yet p99 latency spikes sharply.

The team takes two samples of `cpu.stat` and sees `nr_throttled` and `throttled_usec` climbing rapidly during peaks. `cpu.max` shows `quota/period = 1.5`. `cpuset` is not the tighter constraint. This indicates the process can execute in parallel across multiple CPUs yet is capped on total CPU time by quota.

The team further inspects:

- Worker counts and common pool parallelism.
- CPU-bound tasks on the request path.
- Queue wait and executor active counts.
- CPU usage of sidecars or other processes in the same cgroup.
- Ancestor CPU quotas.

After testing, they reduce background worker concurrency and move heavy tasks onto a bounded background queue. Request p99 improves without changing total CPU quota. If quota needs raising, the team must verify node capacity and neighboring workload limits first.

These figures are illustrative. A high throttling ratio does not by itself prove CPU quota is the sole cause; correlate host contention, locks, GC, and dependency latency.

## 15. Memory Pressure and OOM Diagnosis Example

A Java service has `Xmx` 1.4 GiB inside a container with a 2 GiB memory limit. The heap dashboard shows roughly 900 MiB after GC, yet the container restarts with status `OOMKilled`.

The team checks `memory.current` and finds usage hugging `memory.max`. `memory.events` shows a delta on `oom_kill`. `memory.stat` shows both `anon` and `file` memory are significant. `BufferPoolMXBean` direct pool usage increased, and platform thread count rose compared to baseline.

Further investigation reveals:

- The heap had not reached `Xmx`.
- Some requests retained direct buffers for long durations.
- Thread pools held more workers than expected.
- File cache grew during export phases.
- Headroom for native memory and bursts was insufficient.

The team lowers background concurrency, adds a byte budget for buffers, bounds thread pools, and tunes `Xmx` after re-measuring native footprint. In follow-up tests, `memory.current` keeps a safe margin below `memory.max` and `oom_kill` stops incrementing under equivalent load.

The takeaway is that heap usage alone cannot explain total container memory pressure. Combine cgroup memory accounting with JVM and process metrics.

## 16. Common Metric-Reading Mistakes

| Mistake | Why it is wrong | How to handle |
|---|---|---|
| Assuming every system uses cgroup v2 | Many environments still use v1 or hybrid | Read `/proc/self/cgroup` and `mountinfo` |
| Hardcoding `/sys/fs/cgroup` | Mount points and namespaces can differ | Resolve from `mountinfo` and controller path |
| Reading only the leaf cgroup | Ancestors may enforce tighter limits | Check parent hierarchy |
| Treating `cpu.shares`/`cpu.weight` as a core limit | These are sharing weights | Read quota/period and cpuset |
| Treating quota as pinned CPUs | Quota limits CPU time; cpuset limits placement | Read both `cpu.max` and `cpuset` |
| Looking only at CPU utilization | Can miss periodic throttling | Read `cpu.stat` deltas |
| Treating `memory.current` as heap | It accounts multiple cgroup memory categories | Cross-check `memory.stat`, JVM, and RSS |
| Setting `Xmx` equal to `memory.max` | Native memory and overhead can trigger OOM | Reserve off-heap budget and headroom |
| Treating `memory.high` as a hard limit | It triggers reclaim/throttling; semantics differ from `memory.max` | Monitor `high` events and pressure |
| Directly comparing v1 usage with v2 current | Semantics/accounting differ | Document version and metric definition |
| Treating exit 137 as always OOM | `SIGKILL` can have other causes | Check events, OOM counters, and runtime state |
| Assuming `availableProcessors` is always right | JDK builds or container awareness may vary | Compare with actual cgroups and flags |
| Relying only on `kubectl top` | Sampling and aggregation can hide short events | Read cgroup files and events |
| Ignoring sidecar/pod scope | Pod cgroups may encompass multiple containers | Verify the exact cgroup level |

## 17. Checklist for Reading Cgroups Before Tuning the JVM

- [ ] Record JDK vendor, build, kernel, and container runtime.
- [ ] Identify cgroup v1, v2, or hybrid from `/proc/self/cgroup` and `mountinfo`.
- [ ] Resolve exact mount point and controller paths.
- [ ] Check both leaf and ancestor cgroups.
- [ ] Read CPU quota/period, weight, and cpuset.
- [ ] Take `cpu.stat` deltas to detect throttling.
- [ ] Read `memory.current`/`max`/`high` and `memory.stat` on v2.
- [ ] Read `memory.usage_in_bytes`/`limit_in_bytes`/`failcnt` on v1.
- [ ] Read `memory.events` or `failcnt`/OOM evidence per version.
- [ ] Check swap, `pids`, and I/O controllers if enabled.
- [ ] Reconcile JVM heap/non-heap/direct pools/thread count against process RSS and cgroup memory.
- [ ] Verify `UseContainerSupport` and actual JVM processor count.
- [ ] Do not set `Xmx` equal to the entire container memory limit.
- [ ] Account for sidecar memory and pod scope where applicable.
- [ ] Sample at multiple timestamps and use deltas for cumulative counters.
- [ ] Re-verify cgroup and JVM metrics after every configuration change.

## 18. Conclusion

Reading the right cgroup version reveals the limits Linux actually enforces on a JVM inside a container. Cgroup v1 and v2 differ in structure, file names, and semantics; hybrid modes, mount namespaces, and ancestor limits make hardcoded paths prone to misinterpretation.

A reliable workflow is:

1. Determine cgroup version and mount paths from the running process.
2. Read the respective controllers for CPU, memory, `pids`, and I/O.
3. Check parent cgroups for inherited constraints.
4. Use counter deltas to spot throttling, pressure, and OOM events.
5. Cross-check cgroups with JVM flags, heap, direct buffers, threads, and process RSS.
6. Confirm container awareness for the exact JDK vendor/build.
7. Test under load and verify the runtime picks up expected limits after changes.

No single JVM metric represents all container resources. When operations teams understand the exact scope and version of each metric, they can separate CPU throttling, heap pressure, native memory growth, and cgroup limits before they escalate into service outages.

# Correlating JVM Metrics with Process and Operating System Tools

## 1. Investigation Goal: Connecting JVM Metrics with External Evidence

When a service slows down, grows in memory, creates many threads, or exhausts sockets, a standalone JVM dashboard is rarely enough to pinpoint the cause. The JVM describes heap, GC, thread, and runtime state; the operating system describes CPU time, resident memory, I/O, file descriptors, and sockets; cgroups describe resources accounted to the container. Each source measures a different layer of the same process.

An investigation needs to answer:

- How is the JVM using heap, metaspace, direct buffers, and threads?
- How much CPU, RSS, I/O, and file descriptors is the Java process consuming?
- How is the container being limited or pressured on CPU/memory/PIDs?
- Did the metrics rise at the same time, or did they merely coincide in one snapshot?
- Which change happened first: allocation, GC, queue growth, CPU throttling, or request latency?
- What evidence distinguishes a leak, a workload burst, a misconfiguration, and an infrastructure limit?

Do not add or directly compare numbers with different scopes. Heap used is a subset of JVM memory; RSS is the process's resident memory pages; cgroup memory current is memory charged to the process group. Three different numbers can appear without any metric being wrong.

## 2. Three Observation Layers and Each Layer's Scope

| Layer | Common Sources | What It Measures | Limits to Remember |
|---|---|---|---|
| JVM | JMX, MXBeans, jstat, jcmd, GC logs, JFR | Heap, GC, class loading, Java threads, runtime flags | Does not see all native allocations or kernel resources |
| Process | ps, top, pidstat, /proc/PID, lsof | Process CPU time, RSS, threads/tasks, FDs, I/O | Does not automatically distinguish Java objects or individual pools |
| Container/node | cgroups, vmstat, mpstat, iostat, sar, node metrics | Quotas, throttling, memory pressure, CPU and I/O contention | May include sidecars/other processes or node-wide load |

JMX typically provides current gauges, cumulative counters, or agent/exporter-generated histograms. jstat and jcmd are snapshot/diagnostic commands. OS tools typically sample over time intervals. Always determine whether a metric is a current value, cumulative counter, rate, or percentile before comparing.

Explicitly record the Java PID, container name, Pod UID, image digest, node, process start time, and deployment time. PIDs can be reused after restarts; do not merge data solely by PID if process start times differ.

## 3. Establishing a Timeline and Baseline

Before investigating, define the incident window and capture a baseline under the same workload type while the service is healthy.

Collect:

- Latency/error spike start time and restart/OOM time.
- Request rate, concurrency, payload size, and queue depth.
- CPU, memory, GC, thread, and pool metrics.
- Process start time, PID, and container restart count.
- Cgroup CPU/memory/PID limits and throttling/OOM counters.
- Deploy/config changes, autoscaling, rollouts, and periodic batch activity.

Use synchronized timestamps across application logs, JFR, GC logs, Prometheus, and the OS. If sources use different timezones or resolutions, normalize before correlating. For elapsed durations in code, use a monotonic clock; wall-clock timestamps are only for linking events across systems.

Do not draw conclusions from two snapshots spaced too far apart. For example, heap used may drop after GC while RSS has not dropped because the allocator/JVM retains committed regions. Sample densely enough to see event order, without polling so fast that it adds significant load.

A useful baseline includes idle, steady-state, and peak workload. Record median, p95/p99, or max according to metric type; do not compare p99 of one window against max of another window.

## 4. Identifying the Exact Process and Container

On Linux, locate the Java process PID and command line:

~~~sh
ps -eo pid,ppid,user,lstart,etime,stat,%cpu,%mem,rss,vsz,args
pgrep -a java
~~~

In containers, the PID seen from the host may differ from the PID inside the PID namespace. Commands run inside the container often see PID 1 for Java, while the node sees a different host PID. Verify the mapping via runtime/container tooling and do not arbitrarily mix host PID metrics with container PIDs.

On Kubernetes, inspect the exact Pod and container:

~~~sh
kubectl get pod POD_NAME -n NAMESPACE -o wide
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get pod POD_NAME -n NAMESPACE -o json
~~~

Cross-check container name, imageID, restart count, node, start time, and termination reason. If a Pod has sidecars, init containers, or auxiliary processes, determine which metrics belong to each container and which belong to the Pod/node as a whole.

In Docker, inspect host PID and container configuration with docker inspect. When exec'ing into a container, remember commands only see that namespace and the tools provided in the image. Do not treat container PID 1 as host PID 1.

## 5. Choosing Tools by Question

| Question | JVM | Process/OS | Container |
|---|---|---|---|
| Why is heap growing? | JMX MemoryPool, jstat, GC logs, JFR | RSS/smaps for cross-check | memory.current and memory.stat |
| Why is process CPU high? | JFR, thread dump, ThreadMXBean | pidstat, top -H, /proc/PID/task | cpu.stat, cpu.max |
| Why are there many threads? | ThreadMXBean, jcmd Thread.print | /proc/PID/status, task count | pids.current/max |
| Why is native memory rising? | NMT, direct buffer metrics | RSS, smaps_rollup | memory.current/stat |
| Why are FDs/sockets rising? | Pool/client metrics | lsof, /proc/PID/fd, ss | PID/container FD view |
| Why is I/O slow? | Application latency, JFR | pidstat -d, iostat, vmstat | storage/network metrics |
| Why was the process killed? | GC/error logs if preserved | kernel log, process exit | OOMKilled, memory.events |

Use multiple tools to verify the same hypothesis. For example, if JMX reports stable heap while RSS climbs, inspect NMT, direct buffers, thread count, and cgroup memory; do not immediately declare a JVM memory leak.

## 6. Collecting Snapshots Safely

Start with lightweight read commands, bounding execution count and duration:

~~~sh
date -Is
ps -p PID -o pid,ppid,lstart,etime,stat,%cpu,%mem,rss,vsz,nlwp,args
cat /proc/PID/status
cat /proc/PID/limits
~~~

Where:

- `/proc/PID/status` contains VmRSS, VmSize, Threads, and process state fields.
- `/proc/PID/limits` contains soft/hard limits such as Max open files.
- `nlwp` in `ps` typically shows the number of lightweight processes/tasks, useful to compare against thread count.
- RSS is typically expressed in KB in `/proc`; verify units before converting.

A snapshot only shows one point in time. Repeat the same command set periodically to observe trends while recording timestamps. If the PID disappears or start time changes, mark the series as broken rather than stitching old data onto a new process.

Do not run heap dumps, class histograms, or heavy profilers right at the start. They can trigger safepoints, pauses, CPU, or disk I/O. Start with lightweight metrics, narrow down the hypothesis, and then select diagnostics with appropriate cost.

## 7. Reading Key JVM MXBeans

JMX exposes standard MXBeans to observe runtime state. Understand what each bean reflects:

| Bean | Notable Metrics | How to Use |
|---|---|---|
| MemoryMXBean | HeapMemoryUsage, NonHeapMemoryUsage | Track overall heap/non-heap |
| MemoryPoolMXBean | used, committed, max per pool | Find growth in Eden, Survivor, Old Gen, Metaspace, or Code Cache |
| GarbageCollectorMXBean | CollectionCount, CollectionTime | Compute GC count and accumulated time via deltas |
| ThreadMXBean | ThreadCount, PeakThreadCount, DaemonThreadCount, TotalStartedThreadCount | Track live threads, peaks, and thread creation rate |
| ClassLoadingMXBean | LoadedClassCount, TotalLoadedClassCount, UnloadedClassCount | Spot steadily rising class loading or abnormal unloading |
| CompilationMXBean | TotalCompilationTime if supported | Correlate JIT activity and CPU |
| BufferPoolMXBean | count, totalCapacity, memoryUsed per buffer pool | Track JVM-reported direct/mapped buffers |
| OperatingSystemMXBean | availableProcessors and extension metrics depending on JDK | Correlate processors and process/system load |

MemoryUsage provides used, committed, and max fields. committed is memory the JVM has committed for the pool; used is the portion currently in use; max may be undefined and represented by -1. Do not mechanically sum the max of every pool because pool management depends on the collector and JVM.

BufferPoolMXBean helps observe direct and mapped buffers managed by the JVM. It does not cover every native allocation from JNI or third-party libraries. If direct memory metrics rise alongside RSS, cross-check NMT and cgroup memory.

## 8. Cumulative Counters: Compare Deltas Instead of Absolute Values

Many MXBeans return counters accumulated since JVM startup, such as GC count/time, total loaded classes, and total started threads. A large value after many days does not by itself prove an incident.

Calculate rates over a window using the counter difference divided by elapsed time between two samples:

~~~text
rate = (counter_at_t2 - counter_at_t1) / (t2 - t1)
~~~

For example, GC time rate is delta GC time divided by delta wall time. This is the ratio of cumulative collector-reported time over the window. It does not necessarily equal process CPU percentage, because GC can run in parallel across multiple threads and counter semantics vary across collectors.

If a counter decreases, resets, or process start time changes, the JVM may have restarted or the counter is no longer the same series. Start a new time series associated with the new process identity.

For gauges like heap used or thread count, record values over time and compute peaks/percentiles. For cumulative counters, convert to rates/deltas before plotting dashboards.

## 9. Checking Heap and GC with jstat

jstat reads HotSpot performance counters. Examples:

~~~sh
jstat -gcutil PID 1000 10
jstat -gc PID 1000 10
jstat -gccapacity PID 1000 10
~~~

- `-gcutil` displays percentage utilization of heap regions and GC counters.
- `-gc` displays capacities and more detailed counters.
- `-gccapacity` inspects capacities of heap regions.

Exact columns and meanings can vary by collector and JDK. Read the output header of the running version; do not copy dashboard column mappings from another JDK.

When investigating growing Old Gen:

1. Sample across multiple GC cycles.
2. Check whether Old Gen drops after major/mixed/full collections.
3. Correlate GC count/time and allocation rate.
4. Check whether RSS/cgroup memory rises alongside heap.
5. If needed, use JFR or heap analysis via safe procedures.

Old Gen rising before GC and dropping after GC can be normal workload behavior. Post-GC occupancy climbing over many cycles can suggest retention/leaks, though cache warm-up, traffic growth, and classloader lifecycles must be ruled out.

jstat is generally lighter than a heap dump, yet it is still a sampling tool. Do not run many jstat processes with very short intervals across a large fleet.

## 10. Using jcmd by Impact Level

jcmd provides JVM diagnostic commands. Select commands by cost:

| Command | Purpose | Notes |
|---|---|---|
| VM.command_line | Inspect VM command line | Usually light |
| VM.flags / VM.flags -all | Inspect effective flags | Usually light |
| GC.heap_info | Heap snapshot | Lighter than a heap dump |
| Thread.print | Thread dump | Can produce large output and need a safepoint |
| VM.native_memory summary | Inspect NMT summary | Requires NMT enabled at startup |
| GC.class_histogram | Histogram by class | Can cost CPU/safepoint depending on options/runtime |
| GC.heap_dump | Generate heap dump | Can pause, write huge files, and hold sensitive data |
| JFR.start / JFR.dump | Capture and export flight recording | Must bound duration, size, and destination |

Basic snapshot collection example:

~~~sh
jcmd PID VM.command_line
jcmd PID VM.flags -all
jcmd PID GC.heap_info
jcmd PID Thread.print
~~~

Before running heavy commands, verify disk space, permissions, pause impact, and data policies. Use orchestration timeouts if supported; do not kill the Java process just because a diagnostic command runs slowly.

## 11. GC Logs: Connecting Collector Activity to Latency and CPU

GC logs report timestamps, collection types, pause durations, heap before/after, and some concurrent phase details. How logging is enabled depends on JDK:

- JDK 9 and later typically use unified logging via `-Xlog:gc*`.
- JDK 8 uses legacy GC logging flags; exact syntax depends on update/vendor.

Do not add new flags to a running production process if doing so requires a restart just to capture logs, unless the change is approved. For services with existing GC logs, maintain timestamps, rotation, and appropriate retention.

When analyzing:

- Frequency of young/mixed/full GCs and total pause time.
- Heap occupancy before/after collection.
- Whether post-collection Old Gen grows over time.
- Whether concurrent cycles stretch out alongside CPU throttling.
- Allocation failures or evacuation failures.
- Humongous allocations, promotion pressure, and metaspace growth if reported by the collector.

GC pauses rising alongside request latency is a correlation to verify. Check traces/request timelines to see whether latency aligns with pauses; do not blame GC solely because both metrics are high within the same hour.

## 12. JFR to Connect Allocation, Threads, and CPU

Java Flight Recorder can provide timelines for allocations, GC, thread scheduling, monitor contention, socket/file I/O, and execution samples, depending on JDK version, recording settings, and event configuration.

Example capturing a short recording on a JFR-capable JVM:

~~~sh
jcmd PID JFR.start name=resource-investigation settings=profile duration=60s filename=/tmp/resource-investigation.jfr
~~~

Verify syntax and support on the exact JDK. Once saved, retrieve the file securely; do not let large JFR files accumulate in ephemeral storage.

JFR helps answer:

- Which threads are consuming CPU or blocked?
- Which classes/methods are allocation hotspots?
- Do GC events and allocation bursts coincide with latency spikes?
- Is there monitor contention or slow socket/file I/O?
- How long are threads parked, sleeping, or waiting on locks?

JFR samples are not always a complete trace of every event. Sampling can miss brief events; profile configurations incur overhead. Match recording duration and event sets to the investigation question.

## 13. Measuring Process CPU with pidstat and top

To see actual Java process CPU consumption over time, use pidstat:

~~~sh
pidstat -u -p PID 1 10
pidstat -w -p PID 1 10
~~~

- `-u` captures process CPU utilization.
- `-w` captures voluntary and involuntary context switches.
- 1-second intervals for 10 samples is an example; choose intervals matching incident length.

Inspect individual threads:

~~~sh
top -H -p PID
pidstat -t -u -p PID 1 10
~~~

top -H and pidstat -t locate native threads consuming CPU. Cross-reference thread IDs with Java thread dumps or JFR. Linux TIDs are decimal; some thread dumps display native IDs in hexadecimal, requiring proper conversion before matching.

Process `%CPU` depends on tool display and configuration mode. On Linux, a process can show over 100% when using multiple cores. Read tool headers/modes and compare against CPU quota/cpuset before concluding a process exceeded limits.

High CPU inside a process is not necessarily caused by request handlers. GC workers, JIT compilers, compression, crypto, logging, agents, or busy loops can also consume CPU. Use JFR/thread dumps to identify the thread type and stack.

## 14. Reading /proc/PID to Cross-Check Memory and Threads

`/proc` files expose kernel data on the process:

~~~sh
cat /proc/PID/status
cat /proc/PID/stat
cat /proc/PID/limits
cat /proc/PID/io
~~~

Useful fields:

| File/field | Meaning |
|---|---|
| VmSize | Virtual address space |
| VmRSS | Resident set size |
| RssAnon | Resident anonymous memory |
| RssFile | Resident file-backed memory |
| VmSwap | Swap accounted to the process if any |
| Threads | Kernel task/thread count of the process |
| voluntary_ctxt_switches | Voluntary context switches |
| nonvoluntary_ctxt_switches | Involuntary scheduler context switches |
| /proc/PID/io | Read/write bytes per kernel accounting |

Fields and accounting may vary by kernel. VmRSS is an approximate resident metric at read time, not heap usage. VmSize covers virtual mappings and does not equal physical RAM in use.

Compare Threads in `/proc/PID/status` with `ThreadMXBean.getThreadCount()`. They can diverge due to virtual threads, native threads, timing differences, or non-JVM threads in the process. Do not expect every virtual thread to appear as a kernel task.

## 15. Analyzing RSS with smaps and pmap

When RSS grows without corresponding heap growth, inspect which mappings hold memory:

~~~sh
cat /proc/PID/smaps_rollup
pmap -x PID
~~~

`smaps_rollup` summarizes RSS/PSS and related mapping details if supported by the kernel. `pmap -x` lists process mappings. Use them to find trends in anonymous/file-backed memory, shared pages, and large mappings.

- RSS counts all resident pages mapped into the process; shared pages can be counted in multiple processes' RSS.
- PSS apportions shared pages proportionally across mappings and is more helpful when attributing across multiple processes.
- Private clean/dirty and shared clean/dirty distinguish page types, though they do not directly identify which Java objects retain them.

If RSS climbs while heap used is stable:

1. Check direct/mapped buffer metrics.
2. Check NMT summary/diff if NMT is enabled.
3. Compare RssAnon, RssFile, and PSS.
4. Check thread count and stacks.
5. Check JNI/native libraries, allocators, memory mappings, and auxiliary processes.
6. Cross-check cgroup memory.current/stat.

Do not sum process RSS values to infer cgroup usage without accounting for shared pages and non-process memory charges. Do not treat PSS or RSS as a perfect substitute for cgroup accounting.

## 16. Monitoring Node I/O and CPU Pressure

A process can slow down from storage or node pressure even when CPU and heap are not high.

Useful commands:

~~~sh
pidstat -d -p PID 1 10
iostat -xz 1 10
vmstat 1 10
mpstat -P ALL 1 10
~~~

- `pidstat -d`: per-interval process I/O if exposed by the kernel.
- `iostat -xz`: block device throughput, queues, and latency.
- `vmstat`: runnable tasks, blocked tasks, swap, paging, interrupts, and CPU states.
- `mpstat`: per-processor CPU utilization.

If the service writes logs, spill files, or heap dumps to the same volume, I/O can affect request latency. Container storage layers, network filesystems, and ephemeral volumes can behave differently from local disks.

Correlate process I/O with node/device I/O. A process with low writes on a busy device may be impacted by another workload. Conversely, iostat showing high device latency does not prove the Java process generated the I/O.

Check the cgroup I/O controller when distinguishing container workload from node workload; filenames and metrics depend on cgroup version and runtime.

## 17. File Descriptors and Sockets

Process FD counts can be collected from:

~~~sh
ls /proc/PID/fd | wc -l
cat /proc/PID/limits
lsof -p PID
~~~

`lsof` is not present in every image and can take significant time when a process holds very many FDs. Use `/proc/PID/fd` for fast snapshots, then pick `lsof` when classifying files, pipes, sockets, and deleted-but-open files.

Inspect sockets:

~~~sh
ss -tanp
ss -s
~~~
`ss` shows TCP states, listening sockets, and connection counts. Access to PID/process details depends on user permissions and network namespaces.

Correlate FD/socket counts with connection pool metrics, HTTP client pools, in-flight requests, and threads waiting on I/O. An FD is a kernel handle; an HTTP/2 stream or request does not necessarily map to a separate socket. Connection pool leases also differ from TCP connection counts.

If FDs rise steadily without connection pool size rising, check files/logs/pipes, DNS/TLS, non-pooled sockets, or native library leaks. If CLOSE_WAIT grows, look for local code failing to close sockets after the peer closes. If TIME_WAIT grows, inspect connection churn and ephemeral port behavior rather than immediately assuming an FD leak.

## 18. OS Tools in Minimal Containers

Production images may lack ps, top, pidstat, lsof, ss, or even a shell. Do not install packages directly into running containers if release processes prohibit it.

Options include:

- Mounted `/proc` and cgroup files.
- `kubectl exec` for commands included in the image.
- Ephemeral debug containers or node diagnostic tools per cluster policy.
- Metrics agents already deployed on the node/container.
- JFR/JMX from the Java process if enabled and secured.

When using a debug container, verify it sees the target PID namespace, network namespace, and cgroup under investigation. Tools running inside a debug container may reflect only the debug process if namespaces are not properly shared.

Do not attribute debug container resource usage to the Java container. Correlate by container ID, PID mapping, and cgroup path. Record when the debug container was attached because it also consumes CPU/memory.

## 19. Correlating Process with Cgroup and Node

Process metrics do not capture all resources charged to a container. On Linux cgroup v2, inspect the files identified via membership and mounts:

~~~sh
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

- `memory.current` reports memory currently charged to the cgroup.
- `memory.events` reports pressure/limit/OOM events by controller counter.
- `cpu.stat` holds usage and throttling counters.
- `pids.current`/`pids.max` show task usage and limit in the cgroup.

Take counter deltas across intervals. If `oom_kill` increments during the restart window, that is strong evidence of a cgroup OOM kill. If `memory.current` nears `memory.max` without OOM events, the service may be approaching the threshold and requires checking trends/ancestor limits.

On cgroup v1, filenames and representations differ; inspect the proper controller mounts, such as `memory.usage_in_bytes`, `memory.limit_in_bytes`, `memory.failcnt`, `cpu.stat` or `cpuacct.stat`, `cpu.cfs_quota_us`, and `cpu.cfs_period_us`. Do not copy cgroup v2 paths blindly to v1.

If Linux Pressure Stall Information (PSI) is available, check `/proc/pressure/cpu`, `/proc/pressure/memory`, and `/proc/pressure/io` or the corresponding cgroup pressure files. PSI shows time tasks stalled due to resource pressure; read `avg10`/`avg60`/`avg300` and `total` per exact semantics. High PSI alongside rising latency helps spot pressure even when average utilization stays below 100%.

In Kubernetes, correlate with Pod events, restart reasons, `OOMKilled`, and node conditions. Container memory limits, Pod eviction from node pressure, and node-level OOMs are distinct events; do not collapse them into one cause.

## 20. JVM and OS Correlation Matrix

| JVM Signal | Process/OS Signal | Hypothesis to Verify |
|---|---|---|
| Rising heap used | Rising RSS and cgroup memory | Heap retention/allocation may be the growth source |
| Stable heap used, rising RSS | Rising RssAnon or mappings | Native allocations, direct buffers, thread stacks, or allocator |
| Rising heap committed, stable used | RSS may rise or stay flat | JVM expanded committed space; insufficient to declare a leak |
| Rising GC time | Rising process CPU or throttling | GC work may compete for CPU; inspect JFR and cpu.stat |
| Rising ThreadMXBean | Rising Threads/pids.current | Platform thread growth or thread leak may be occurring |
| Stable ThreadMXBean, rising pids | Rising OS tasks | Native threads/auxiliary processes or namespace differences |
| Rising BufferPool memoryUsed | Rising RSS/cgroup memory | Direct/mapped buffers may be contributing |
| Rising FD/socket count | Stable pool metrics | Files, pipes, native sockets, or unpooled clients |
| Rising request latency | Low CPU, rising I/O wait/PSI | Storage/network/node pressure or dependency wait |
| JVM logged no OOME | Pod OOMKilled, rising oom_kill counter | Kernel killed the process before the JVM could log an error |

This table lists hypotheses to test, not automatic conclusion rules. Multiple metrics may rise from the same workload without one causing the other.

## 21. Case Study: Rising Heap and Rising RSS

Hypothesis: the application retains more objects or allocation exceeds reclamation capacity.

Collect:

1. Heap used/committed/max and MemoryPoolMXBean over time.
2. jstat across multiple GC cycles or existing GC logs.
3. Post-GC Old Gen occupancy.
4. RSS/PSS and cgroup memory.current.
5. Allocation profile/JFR or heap dump if needed and permitted.

Interpret:

- Heap used rises before GC but post-GC returns to baseline: likely normal allocation burst.
- Post-GC Old Gen climbs across cycles: inspect caches, collections, listeners, ThreadLocals, static references, and classloader retention.
- Heap rises alongside RSS: heap may be a substantial share of growth; still inspect native/cgroup.
- Heap drops after GC while RSS does not drop: the JVM or allocator may retain committed memory; inspect committed, NMT, and smaps before concluding a leak.

If generating a heap dump, budget disk equal to or greater than the expected dump size, protect the file because it can contain sensitive data, and evaluate pause impact before running.

## 22. Case Study: Rising RSS with Stable Heap

Hypothesis: memory growth lies outside the heap or outside the Java object graph.

Check order:

1. Compare heap used, committed, and max.
2. Inspect BufferPoolMXBean direct/mapped buffers.
3. Inspect NMT summary/diff if enabled.
4. Compare RssAnon, RssFile, PSS, and smaps_rollup.
5. Inspect thread count, Xss, and stack growth.
6. Inspect JNI/native libraries, mmap, allocators, and sidecars/auxiliary processes.
7. Compare process RSS with cgroup memory.current/stat.

Examples:

- Direct buffers climb alongside BufferPool memoryUsed: inspect release lifecycles and direct memory limits.
- RssAnon grows while NMT is flat: a native library or allocator outside NMT's scope may be responsible.
- RssFile grows: inspect file mappings, shared libraries, page cache, and cgroup accounting.
- Thread count grows alongside RSS: inspect platform threads and stacks.
- Process RSS is steady while cgroup memory rises: look for other processes or cgroup-level memory charges.

Do not use Xmx to explain all memory growth. Xmx bounds only the Java heap, not total container memory.

## 23. Case Study: High CPU or Rising Latency

Start by identifying whether high CPU is at the process, container, or node level:

1. Sample `pidstat -u` over intervals and confirm PID/start time.
2. Check `cpu.stat` for throttling deltas.
3. Check `mpstat`/`vmstat` to separate a busy process from node contention.
4. Use `top -H`/`pidstat -t` to find CPU-consuming TIDs.
5. Match TIDs with thread dumps or JFR execution samples.
6. Inspect GC time, JIT compilation, request rate, and queue depth.

Common patterns:

- High process CPU, low throttling: possibly CPU-bound workload, busy loop, GC, or JIT.
- High process CPU, rising `cpu.stat` throttling: container hit quota; adding workers can worsen contention.
- Low process CPU, busy node CPU: service may be slowed by scheduler contention.
- Low CPU with high latency and rising I/O wait/PSI: inspect disk, network, locks, or dependency waits.
- GC time rising with CPU: inspect JFR and GC logs to verify whether the collector actually consumes most of the CPU.

CPU percentage is utilization within a window, whereas process CPU time is a cumulative counter. Compare CPU time deltas against elapsed time and core count/quota in matching units. Do not use one `top` snapshot to explain an earlier spike.

## 24. Case Study: Rising Thread Count or PIDs

Cross-check three sources:

- ThreadMXBean ThreadCount and TotalStartedThreadCount.
- `/proc/PID/status` Threads or `ps nlwp`.
- cgroup `pids.current`/`pids.max`.

If all three grow together, inspect unbounded thread pools, thread-per-request patterns, retries/blocking, and thread leaks. Use `Thread.print` or JFR to group stacks/states.

If OS Threads climb while ThreadMXBean stays flat, check native threads from JNI, profilers/agents, auxiliary processes, or PID namespace differences. If ThreadMXBean climbs while pids does not climb proportionally, check virtual threads and verify what type of thread each metric counts.

Look for thread groups:

- RUNNABLE with CPU hot stacks.
- BLOCKED on monitors.
- WAITING/TIMED_WAITING on queues, semaphores, sockets, or schedulers.
- Idle vs. active thread pool workers.
- Threads continuously created without terminating.

A thread dump is a snapshot; taking two or three dumps closely spaced can separate progressing threads from stuck threads. Do not conclude deadlock from a single BLOCKED thread; locate a monitor wait cycle or corresponding dependency cycle.

## 25. Case Study: Rising or Exhausted FDs/Sockets

Combine:

- FD count from `/proc/PID/fd`.
- FD types via `lsof` or symlinks in `/proc/PID/fd`.
- Socket states from `ss`.
- Connection pool active/idle/pending.
- In-flight requests, timeouts, and threads waiting on I/O.

If FD counts climb while pool size does not, inspect files, pipes, logs, deleted-but-open files, native sockets, and external libraries. If socket counts climb alongside retry rate, inspect retry storms and connection churn. If CLOSE_WAIT climbs, locate where the application fails to close sockets after the peer closes. If TIME_WAIT climbs, inspect connect/close frequency and ephemeral port ranges.

Do not confuse:

- FD count with TCP connection count.
- TCP connection count with HTTP/2 stream count.
- Connection pool size with pool leases currently held by requests.
- TIME_WAIT with a socket leak.
- CLOSE_WAIT with a remote peer error without examining local lifecycle.

A connection pool may intentionally retain idle sockets. Compare against configured max, idle timeouts, pending acquires, and trends over time before calling it a leak.

## 26. Correlating on Windows

On Windows hosts or Windows containers, keep the same principle of comparing JVM with process and OS state; only the OS tools change.

PowerShell example:

~~~powershell
Get-Process -Id PID |
  Format-List Id,StartTime,CPU,WorkingSet64,PrivateMemorySize64,HandleCount,Threads

Get-NetTCPConnection -OwningProcess PID
~~~

Commonly useful properties:

- `CPU` is cumulative process CPU time; take deltas over an interval to compute rate.
- `WorkingSet64` approximates resident working set, not Java heap.
- `PrivateMemorySize64` is private bytes under Windows accounting, not total container memory.
- `HandleCount` is the process handle count, not equivalent to TCP connection count.
- `Threads` is the process OS thread count.

Performance Monitor or `Get-Counter` can sample Process, Thread, Memory, Processor, and network counters over intervals. Counter names may be localized per Windows language settings. Process Explorer is helpful for viewing threads, handles, and memory mappings when permitted.

Correlate CPU time, working set, private bytes, and handle counts with JMX/JFR. Do not apply Linux RSS, `/proc/PID`, or cgroup file semantics directly to Windows.

## 27. Resource Exhaustion Investigation Runbook

Proceed from lowest-impact evidence to deeper diagnostics:

1. Identify service, Pod/container, image digest, PID, and process start time.
2. Record incident window, request rate, latency, error rate, and restart/OOM reason.
3. Take JVM snapshot: heap pools, GC counters, thread count, buffer pools, and effective flags.
4. Take process snapshot: CPU time, RSS, thread/task count, FDs, and I/O.
5. Take cgroup/node snapshot: memory current/events, CPU throttling, PID usage, PSI, and device pressure if available.
6. Normalize timestamps and units; compute deltas for counters.
7. Formulate one testable hypothesis, such as heap retention, native growth, CPU throttling, or FD leak.
8. Run the corresponding diagnostic: jstat, jcmd, thread dump, JFR, smaps, or lsof/ss.
9. Compare against a baseline of similar load and check deploy/config changes.
10. Document evidence, ruled-out hypotheses, high-probability cause, and next verification step.

Do not simultaneously run multiple heap dumps, class histograms, or heavy profilers across all replicas. Choose one representative instance where possible, bound duration, and record the impact of the investigation itself.

When a service is close to OOM or heavily throttled, prioritize lightweight snapshots and preserving service availability. A diagnostic command that causes a pause or writes large files can worsen the incident.

## 28. Recording Reproducible Evidence

Each investigation should preserve a brief, cross-team verifiable record:

| Field | Value to Record |
|---|---|
| Incident/window | Incident ID, start/end time, and timezone |
| Workload | Request rate, concurrency, payload, batch activity |
| Runtime identity | Image digest, JDK vendor/version/build, application build |
| Process identity | Container, PID, process start time, restart count |
| JVM | Heap used/committed/max, GC deltas, thread count, buffer pools |
| Process | CPU time delta, CPU%, RSS/PSS, task count, FDs, I/O |
| Container/node | cgroup memory/current/events, CPU quota/throttling, PID limits, PSI |
| Diagnostic | Tool, command, timestamp, duration, and output location |
| Result | Hypothesis, supporting/refuting evidence, and next steps |

State units clearly: bytes vs. MiB, milliseconds vs. seconds, cumulative count vs. rate, process vs. container. When using Prometheus, record metric names and label scopes; when using jstat, save the output header together with JDK version.

Do not store tokens, full environment variables, heap dumps, or JFR recordings in public places. Attach access controls, retention, and deletion procedures to artifacts containing application data. Keep only the excerpts necessary to reproduce conclusions.

## 29. Common Mistakes When Correlating Metrics

- **Comparing heap used to RSS as equivalent numbers:** RSS also contains native, mapped, and other pages.
- **Treating committed as used:** the JVM may retain committed regions after GC.
- **Treating RSS as equal to cgroup memory:** cgroups may account non-process memory and shared/page cache depending on controller.
- **Summing RSS across multiple processes:** shared pages can be double-counted.
- **Reading cumulative counters as rates:** compute time deltas.
- **Joining data solely by PID:** PIDs can be reused after restarts.
- **Comparing snapshots from different windows:** cannot determine event order.
- **Assuming every JVM thread is an OS task:** virtual threads do not have fixed 1:1 native threads.
- **Assuming CPU% has identical semantics across tools:** understand normalization by cores and quotas.
- **Treating GC time as CPU utilization:** GC can run across multiple threads in parallel.
- **Concluding a leak from a single high Old Gen point:** check post-GC trends across cycles and workload baselines.
- **Concluding a native leak from rising RSS:** rule out direct buffers, mappings, thread stacks, allocators, and cgroup accounting.
- **Treating FD count as connection pool size:** FDs also include files, pipes, and non-pooled sockets.
- **Running heap dumps/class histograms too early:** diagnostics can cause pauses, CPU, and disk pressure.
- **Running tools in a debug container and attributing metrics to Java:** namespaces and cgroups may differ.
- **Ignoring sidecars or auxiliary processes:** they can consume resources in the same Pod or cgroup.
- **Ignoring image/JDK identity:** metric semantics and diagnostic commands can differ across versions.
- **Omitting units and timestamps:** evidence cannot be reliably correlated or reproduced.

## 30. Investigation Completion Checklist

- [ ] Exact service, container, image digest, PID, and process start time identified.
- [ ] Incident timestamp, timezone, request rate, and latency recorded.
- [ ] JVM heap, pool, GC, thread, and buffer metrics collected.
- [ ] Effective JVM flags and JDK version/build captured.
- [ ] Process CPU time, RSS/PSS, threads/tasks, FDs, and I/O collected.
- [ ] Cgroup memory/CPU/PID limits and pressure counters collected.
- [ ] Node pressure, device I/O, and Pod restart/OOM events verified.
- [ ] Timestamps, units, and scopes normalized across all metrics.
- [ ] Deltas/rates computed for cumulative counters.
- [ ] Compared against baseline under equivalent workload.
- [ ] Falsifiable hypothesis written and lowest-impact diagnostic chosen.
- [ ] Primary cause cross-checked with at least two independent sources.
- [ ] Correlated metrics clearly distinguished from direct evidence.
- [ ] Impact of heap dumps, JFR, thread dumps, or profilers evaluated.
- [ ] Evidence saved securely alongside process/container identity.
- [ ] Conclusion, remaining uncertainties, and next verification steps documented.
- [ ] Xmx, worker counts, or resource limits not altered before identifying the bottleneck.
- [ ] Re-verified after remediation using the same window and equivalent workload.

## 31. Conclusion Principles

Resource exhaustion investigation requires stitching together three layers of evidence: JVM metrics show runtime and objects/pools; process tools show CPU, resident memory, threads, FDs, and I/O; cgroup/node data shows actual limits and pressure. Each layer has its own scope, units, and measurement timing.

A reliable conclusion identifies the exact process, computes counter deltas, compares matching load windows, and verifies hypotheses with at least one independent source. A stable heap does not prove stable memory; low CPU does not rule out throttling or I/O wait; JVM thread count does not necessarily equal kernel task count.

Start with lightweight snapshots, narrow down the cause, and only then use JFR, thread dumps, histograms, or heap dumps. Record identity, timestamps, commands, units, and diagnostic impact so others can reproduce your findings.

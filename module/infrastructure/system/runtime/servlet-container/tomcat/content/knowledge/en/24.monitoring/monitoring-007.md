# Operating System Metrics: CPU, RAM, File Descriptors, and Sockets

Apache Tomcat is a **JVM process**. Even when Tomcat's request, session, and thread counters look normal, the server can still slow down or stop serving because container CPU is throttled, off-heap RAM climbs, the process hits its file descriptor ceiling, or thousands of sockets enter abnormal states. Production Tomcat monitoring therefore requires placing **operating system** metrics alongside **JVM and Connector** metrics, drawing conclusions from their relationships rather than looking at a single chart.

This lesson belongs to the **Monitoring** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module, focusing on Apache Tomcat architecture and operations as a servlet container for Java web applications. The four primary groups are **CPU, RAM, file descriptors (FDs), and sockets**. Practical examples focus mainly on Linux; on Windows, counter names and tools differ, yet the principles of distinguishing host/process/JVM remain the same.

Lesson objectives:

1. Identify accurately whether a metric describes the **host, container/cgroup, Tomcat process, or JVM itself**.
2. Read CPU utilization, quotas/throttling, load, and CPU time without confusing them.
3. Distinguish available memory, RSS, Java heap, native/direct memory, and cgroup limits.
4. Understand FD limits, open FD counts, and how FDs relate to TCP connections, files, and OS resources.
5. Interpret socket states, backlogs, connection errors, and signs of leaks or overload.
6. Correlate OS metrics with JMX, access logs, GC/threads, HTTP latency, and Tomcat configuration.
7. Establish safe sampling, alerting, and diagnostic workflows for production.

## 1. Four measurement scopes to distinguish

On a host running multiple applications or a Kubernetes cluster, **“Whose CPU is at 95%?”** matters more than the 95% figure itself.

| Scope | Example metrics | Question answered |
|---|---|---|
| **Host/VM** | Total CPU, MemAvailable, disk I/O, host-wide sockets | Is the machine running out of resources? |
| **Container/cgroup** | `memory.current`, `memory.max`, `cpu.stat`, `cpu.max` | Is the workload hitting its allocated limit? |
| **Tomcat process/PID** | CPU time, RSS, FD count, thread count, TCP sockets | How much does this Tomcat JVM consume? |
| **JVM/Tomcat runtime** | Heap, non-heap, GC pauses, busy threads, request latency | Which Java/Connector component causes or suffers the impact? |

A host may still have 16 GiB of free RAM while a Tomcat container capped at 2 GiB gets OOM-killed. Conversely, a Java process can have high RSS due to direct buffers and memory-mapped files while **heap used** stays low. Similarly, node CPU may sit at 30% while one container suffers severe CPU quota throttling.

~~~mermaid
flowchart TD
    U["HTTP clients"] --> P["Proxy / Load balancer"]
    P --> T["Tomcat Connector"]
    T --> J["JVM: heap, GC, threads, direct buffers"]
    J --> OS["Linux process: CPU time, RSS, FD, sockets"]
    OS --> CG["cgroup: CPU quota, memory limit, pids"]
    CG --> H["Host/VM: CPU, RAM, kernel, network"]
    T -. "JMX / access log / request metrics" .-> OBS["Telemetry / dashboards"]
    J -. "JVM metrics" .-> OBS
    OS -. "/proc / process exporter" .-> OBS
    CG -. "cgroup / container metrics" .-> OBS
    H -. "node exporter / host tools" .-> OBS
~~~

**Diagnostic rule:** always label metrics with instance, node, container, PID, or service identity. When a JVM restarts, its PID and cumulative counters change; dashboards must never confuse a new counter series with a continuation of the previous process.

## 2. Identifying the exact Tomcat instance and environment

Before running tools, confirm **which PID** belongs to which Tomcat instance, which `CATALINA_BASE`, and which host or container it runs in. This is vital when one host runs multiple JVMs or multiple Tomcat instances sharing `CATALINA_HOME`.

~~~bash
# Linux: list JVMs visible to your account.
jcmd -l

# Or inspect Tomcat launch command and PID.
ps -eo pid,ppid,user,etime,%cpu,%mem,args | grep '[o]rg.apache.catalina.startup.Bootstrap'

# Example once PID is confirmed as 12345:
ps -p 12345 -o pid,ppid,etime,stat,nlwp,%cpu,%mem,rss,vsz,args
~~~

These commands are **read-only**. In practice, process command lines or JVM properties can contain sensitive paths or values depending on how the app is launched; never paste raw output directly into tickets/chat. If Tomcat uses a service wrapper or custom main class, the `Bootstrap` string may not appear as shown.

### How Linux hosts and Kubernetes differ

On a host, `ps`, `top`, `ss`, and `/proc` show processes permitted by OS visibility. Inside a container, PID namespaces and network namespaces determine **which processes/sockets** commands see; some metrics read from `/proc` are host-level, whereas cgroups reflect container limits. Never assume `free` or `top` inside a container reports the pod's actual memory/CPU limits.

For Kubernetes, label metrics with **namespace, pod, container, node**, and rollout timestamp. One Pod may run multiple containers (Tomcat, sidecar exporter, proxy); total Pod memory differs from the Tomcat process's memory.

### Recording baselines while healthy

Before incidents occur, collect baselines for comparable hours and traffic patterns:

- HTTP throughput (requests/s), p50/p95/p99 latency, 4xx/5xx.
- Host CPU, process CPU, cgroup throttling, and load.
- Host `MemAvailable`, process RSS, JVM heap/GC, and container working set.
- FD count/max, `ESTABLISHED`/`CLOSE_WAIT`/`TIME_WAIT` connections, socket errors.
- Tomcat busy/current threads, `maxConnections`, proxy and node queues.

Never set alerts from a single universal “golden threshold” for every workload. A streaming/WebSocket app has different FD/socket behavior from short-lived HTTP APIs; batch imports have different CPU/RSS profiles from read APIs.

## 3. CPU: utilization, CPU time, load, and iowait

CPU utilization measures the fraction of time CPUs spend doing work over an interval. It differs from **cumulative process CPU time**, **load average**, and **iowait**.

| Metric | Nature | Proper interpretation |
|---|---|---|
| Host CPU utilization | CPU time distribution across cores | Overall host busyness, including other workloads |
| Process CPU time | Total cumulative CPU seconds across process threads | Monotonic counter; compute rate |
| Process CPU utilization | Rate of CPU time over wall time | Can exceed 100% under the convention 100% = 1 core |
| Load average | Average runnable or uninterruptible I/O tasks on Linux | Not a CPU percentage |
| `iowait` | CPU idle time while I/O is pending per kernel accounting | Does not identify which service has I/O issues |
| CPU throttling | Time/periods the cgroup was prevented from running by quota | Can be high even when host CPU has idle capacity |
| CPU steal | Time a VM wanted to run while hypervisor scheduled other guests | Suggests virtualization-layer contention |

### Quick inspection commands

~~~bash
# Host load sampled once per second.
vmstat 1 5

# Inspect host-wide and per-process CPU; exit once enough samples are captured.
top

# If sysstat is installed, view CPU for the exact PID.
pidstat -p 12345 -u 1 5

# Load average and uptime.
uptime
~~~

In `vmstat` output, columns like `us` (user), `sy` (system), `id` (idle), `wa` (iowait), and `st` (steal) are host/CPU-level. The **first line** of some tools reports averages since boot rather than the last second; read subsequent sample lines.

### Why can process CPU read 250%?

Many Linux tools define **100% process CPU as one logical CPU fully busy over the interval**. For example, if Tomcat's threads consume 2.5 CPU-seconds in one wall-clock second, process CPU reports **250%** under that convention. On an 8-logical-CPU host, that corresponds to ~31.25% of total host capacity before considering cgroup quotas.

Do not compare 250% process CPU with 80% host CPU and think the dashboard is broken; they usually use **different denominators**.

### CPU time and sampling intervals

A counter like `process_cpu_seconds_total` accumulates over time. If it rises from 900 to 912 CPU-seconds over 6 wall-clock seconds, the process averaged 2 cores:

~~~text
(912 - 900) CPU-seconds / 6 wall-seconds = 2 CPU cores
~~~

Compute the **rate** of counters rather than comparing raw totals across JVMs. On process restart, counters reset; a proper metrics system accounts for resets in `rate()`.

## 4. CPU quotas and throttling in containers

In Kubernetes or container runtimes, CPU can be bounded by cgroup quotas. Read two numbers side by side: **actual CPU consumed** and **throttled time/periods**.

On Linux cgroup v2, details may sit in the process's cgroup path:

~~~bash
# Hint for locating cgroup membership, depending on namespace/permissions.
cat /proc/12345/cgroup

# Example reading inside a container if /sys/fs/cgroup is mounted accordingly.
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.pressure
~~~

Example `cpu.max`:

~~~text
50000 100000
~~~

This illustrates a quota of 50,000 microseconds per 100,000-microsecond period—averaging **0.5 CPU cores**. If the line starts with `max`, that cgroup imposes no CPU quota at that level; ancestor cgroups, resource requests/limits, or sibling workloads may still constrain it.

In `cpu.stat` (cgroup v2), counters like `nr_periods`, `nr_throttled`, and `throttled_usec` appear. Compute **deltas over an interval**, never treating cumulative totals since container start as “current” values.

### Example: CPU throttling hidden from host dashboards

Tomcat runs in a Pod capped at 0.5 cores. One request takes ~0.2 CPU-seconds to process JSON. When multiple requests arrive concurrently, completion time climbs as the quota exhausts, even though the Kubernetes node has abundant idle CPU.

Symptoms:

1. Request latency climbs and processing queues lengthen.
2. Process CPU hugs the quota ceiling while host CPU utilization stays low.
3. `nr_throttled`/`throttled_usec` climb during the same load window.
4. GC, JSON parsing, or CPU-heavy work slows down.

Do not conclude every throttle demands raising the CPU limit. Weigh throughput, latency, baseline, CPU demand, code hotspots, and cost; occasional brief throttles do not automatically equal an incident.

**Environment note:** cgroup v1 uses different files and units (e.g., `cpu.cfs_quota_us`, `cpu.cfs_period_us`, `cpu.stat`), so never hardcode cgroup v2 paths and claim “no quota” simply because those files do not exist.

## 5. Connecting CPU to Tomcat threads, GC, and HTTP latency

When CPU spikes, first identify whether it comes from **application code**, **GC**, **TLS/compression**, or **kernel work** before tuning `maxThreads`.

~~~text
High CPU
  |
  +-- Is Tomcat process CPU also high?
  |     |
  |     +-- Yes: capture thread-level CPU, JVM GC metrics/thread dumps.
  |     |        Inspect hot loops, JSON, regex, encryption, GC, logging.
  |     |
  |     +-- No: inspect other processes, system CPU, iowait, steal.
  |
  +-- Is container quota/throttling high?
  |     |
  |     +-- Yes: compare cpu.max, cpu.stat, actual load, latency.
  |
  +-- Are busy threads / backlog / HTTP latency rising?
        |
        +-- Yes: check thread states, downstream, and connection capacity.
~~~

A Tomcat Connector with 200 worker threads whose process consumes only 0.4 cores **does not prove 200 threads are busy burning CPU**. They may be `BLOCKED`, `WAITING`, or stalled on database or network I/O. Conversely, process CPU can spike from just a few threads running heavy computation while busy worker count remains below the cap.

### Inspecting per-thread CPU safely

~~~bash
# Linux: sample per-thread CPU for the exact JVM.
pidstat -t -p 12345 -u 1 5

# Thread dumps can be large, sensitive, and lightly impact the process.
# Run only when authorized under incident procedures.
jcmd 12345 Thread.print
~~~

To match a Linux TID to a Java thread in a dump, many dump formats print **`nid` in hexadecimal**. Convert the decimal TID to hex and search for `nid`, but never rely on thread names as sole proof since names can be reused or customized.

### GC does not explain every CPU spike

Place alongside process CPU these JVM metrics:

- Java heap used/committed/max.
- GC count, pause time, allocation rate.
- `RUNNABLE`/`BLOCKED`/`WAITING` thread counts.
- HTTP throughput, p95/p99 latency, and Tomcat busy threads.

If CPU climbs alongside allocation rate and GC pauses, inspect heap pressure, object allocations, or leaks. If CPU climbs while GC stays flat, check application code, compression, TLS, or logging. If latency climbs while CPU stays low, prioritize lock contention, I/O, database pools, downstream timeouts, or throttling before tuning heap.

## 6. RAM: never confuse free, available, RSS, and Java heap

**RAM is the most misunderstood metric** in Tomcat monitoring, especially inside containers.

| Term | Scope | Interpretation |
|---|---|---|
| `MemTotal` | Host | Total physical memory reported by OS |
| `MemFree` | Host | Completely unused memory at measurement time |
| `MemAvailable` | Host | Estimated memory available for workloads without heavy swapping |
| `Buffers`/`Cached` | Host | Kernel page cache/buffers; much of it reclaimable when needed |
| `RSS` (Resident Set Size) | Process | Memory pages of the process resident in RAM across multiple regions |
| `VSZ`/`VIRT` | Process | Mapped/reserved virtual address space, not physical RAM used |
| Java heap used | JVM | Heap memory currently holding Java objects |
| Java heap committed | JVM | Heap memory committed by the JVM |
| Java heap max | JVM | Heap limit per configuration/ergonomics |
| Native/direct/metaspace/thread stacks | JVM + OS | Memory outside Java heap that can contribute heavily to RSS |
| `memory.current` / `memory.max` | cgroup v2 | Total cgroup usage and limit per kernel accounting |

A host with low `MemFree` can run completely fine when RAM is serving as page cache and **`MemAvailable` is high**. Conversely, persistently low `MemAvailable`, heavy swap activity, or intense host reclaim indicates memory pressure to investigate.

### Commands to measure host and process memory

~~~bash
# Host overview: focus on the available column.
free -h

# OS memory counters via /proc.
grep -E 'MemTotal|MemFree|MemAvailable|Buffers|Cached|SwapTotal|SwapFree' /proc/meminfo

# RSS, VSZ, and RAM % for the Tomcat PID.
ps -p 12345 -o pid,rss,vsz,%mem,etime,cmd

# Process details; requires matching read permissions.
grep -E 'VmRSS|VmHWM|VmSize|VmSwap|Threads|FDSize' /proc/12345/status
~~~

`VmRSS`/`VmHWM` (in kB per procfs), `RSS`, and `VSZ` do not use identical units or accounting across every tool. Never sum values of different types or units directly. **`FDSize` is the allocated size of the FD table**, not the number of open FDs.

### Why RSS differs from heap used

A helpful mental model:

~~~text
Tomcat process RSS (approximate, not always exact addition)
  = resident Java heap
  + resident metaspace/class metadata
  + resident code cache/JIT
  + thread stack pages
  + direct/native buffers and native allocations
  + mapped libraries/files + shared pages
  +/- kernel/tool accounting of shared/mapped resident memory
~~~

Because of shared mappings and differences between resident and committed memory, **never subtract `heap used` from `RSS` and call the entire difference a memory leak**. Compare trends against workloads, baselines, and individual memory regions.

## 7. Cgroup memory limits and OOM behavior

Tomcat in a container can suffer a **cgroup OOM kill** even while the host has abundant RAM. Under cgroup v2, where the matching path is accessible:

~~~bash
cat /proc/12345/cgroup
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.pressure
~~~

For example, `memory.max` equal to `2147483648` means **2 GiB**. `max` means unlimited by **that cgroup**, though ancestor cgroups or infrastructure limits may still enforce caps. `memory.current` is kernel cgroup accounting and can include anonymous memory, file cache, and other allocations—not just the JVM heap.

In `memory.events`, counters like `high`, `max`, `oom`, and `oom_kill` indicate threshold hits or OOM kills. Track **deltas over time** alongside node/pod context rather than drawing conclusions solely from non-zero cumulative counters.

### Distinguishing two types of “out of memory”

| Phenomenon | Symptoms | Investigation path |
|---|---|---|
| **Java `OutOfMemoryError`** | JVM throws exceptions such as `Java heap space`, `Metaspace`, `Direct buffer memory` | Heap/native sizing, GC, leaks, classloaders, JVM memory areas |
| **Kernel/cgroup OOM kill** | Process receives `SIGKILL` or container reports `OOMKilled`, possibly without a Java stack trace | cgroup limits/events, RSS, page cache, sibling processes, JVM max heap |

A container can be killed before **ever writing a Java `OutOfMemoryError`**. Conversely, the app can throw a `Java heap space` OOME when heap hits `-Xmx` while the cgroup still has headroom. Combine runtime/container status, kernel/cgroup counters, and JVM metrics.

### Java heap max vs. container memory limit

Never set `-Xmx` equal to the entire container memory limit while ignoring metaspace, direct memory, thread stacks, JIT/code cache, native libraries, buffers, and file cache. For example, a 2 GiB container with `Xmx=2 GiB` can be OOM-killed before the heap even reaches max.

Headroom must account for thread count, TLS/NIO buffers, native libraries, class counts, traffic, and peak load. Never turn a rigid formula like “`Xmx` always equals 75% of limit” into an absolute rule for every application.

### Memory Pressure Stall Information (PSI)

Linux PSI (when supported by kernel/cgroup) measures **how long tasks are stalled waiting for resources**, such as `memory.pressure`. A dashboard showing high `memory.current` with zero OOMs and low PSI differs completely from a workload thrashing in reclaim stalls. PSI is valuable for detecting real pressure, yet read kernel docs on `avg10`/`avg60`/`avg300` and `total` before alerting on it.

## 8. Investigating native memory, direct buffers, and thread stacks

Beyond the heap, Tomcat uses substantial native memory: sockets/TLS, direct byte buffers, class metadata, JIT code, and thread stacks. Apps using JNI, Netty, compression libraries, image processing, or database drivers can add further off-heap allocations.

### Native Memory Tracking (NMT)

On supported HotSpot/OpenJDK builds, **Native Memory Tracking** categorizes JVM-managed native memory. It must be **enabled at JVM startup**, for instance with:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Once enabled and running, authorized administrators can inspect:

~~~bash
jcmd 12345 VM.native_memory summary scale=MB
~~~

NMT does not cover allocations made by third-party native libraries and adds overhead, especially at `detail` level. Never run it and treat NMT totals as equivalent to full RSS; cross-check `/proc/PID/smaps_rollup` (where kernel/permissions permit), heap/GC, thread counts, and other native allocations.

~~~bash
# Some kernels expose aggregated memory mapping stats.
cat /proc/12345/smaps_rollup
~~~

### Thread stacks can be substantial

If a JVM spawns hundreds or thousands of threads, each reserves stack space; resident stack pages accumulate and increase native memory usage. High thread counts do not mean 100% of reserved stack becomes RSS, yet they can contribute materially to memory pressure.

Monitor together:

- Java/native thread counts and Tomcat busy threads.
- Heap, GC, metaspace, direct buffers.
- Process RSS, `VmHWM`, and cgroup `memory.current`.
- Disk/page cache, upload temp files, and traffic.

When RSS grows after every redeploy, one possibility is a **classloader leak** or threads/background tasks retaining old WAR references, yet confirm with heap/classloader/thread evidence first. Do not repeatedly restart to clear symptoms without recording baselines and fixing root causes.

## 9. File descriptors: shared resource for sockets, files, and pipes

On Linux, a **file descriptor (FD)** is an integer handle for an open resource owned by a process: regular files, sockets, pipes, `eventfd`, `epoll` instances, etc. Each TCP connection typically holds a socket FD in the owning process. Tomcat also opens log files, JAR/files, temporary files, pipes, and other native objects.

FDs are allocated per process, with **per-process** and **system-wide** OS limits. Hitting the ceiling stops Tomcat from accepting new connections, opening upload/log files, or throws OS errors like **`Too many open files`**.

### Counting FDs for the exact Tomcat process

~~~bash
# Count open file descriptor entries for the confirmed PID.
ls -U /proc/12345/fd | wc -l

# Inspect soft/hard open-file limits of the process itself, not your current shell.
grep 'Max open files' /proc/12345/limits

# System-wide stats (semantics can vary by kernel version).
cat /proc/sys/fs/file-max
cat /proc/sys/fs/file-nr
~~~

**Open** file descriptors are counted via `/proc/PID/fd`. **`FDSize`** in `/proc/PID/status` shows allocated slots in the descriptor table, not open FD count; never mistake it for connection count. Listing may also race slightly as FDs open/close concurrently.

On Linux, `RLIMIT_NOFILE` has an active **soft limit** and a **hard limit** up to which the process can raise its soft limit if permitted. Running `ulimit -n` in an admin shell **does not prove** the Tomcat service uses that same limit.

### Example reading an FD ratio

Suppose a JVM holds 7,200 FDs with a soft limit of 8,192:

~~~text
open_fds / soft_limit = 7200 / 8192 ~= 87.9%
~~~

That warrants investigation, though 88% is not automatically a leak. An app serving many WebSocket connections or maintaining large outbound keep-alive pools can intentionally hold high FDs. Examine **growth slope over time**, user load, descriptor types, and headroom for spikes/restarts/draining.

### Inspecting FD types without leaking data

~~~bash
# Run only when authorized to read the process's procfs.
# Output may contain sensitive file paths or Unix sockets.
ls -l /proc/12345/fd

# List files/sockets by PID if lsof is installed.
lsof -nP -p 12345
~~~

To count by type, use an approved script/monitoring agent categorizing sockets/files/pipes rather than dumping full paths into tickets. **`lsof` line counts do not equal open FD counts** because `lsof` also lists memory-mapped files and working directories; filter strictly by the FD column.

## 10. Diagnosing FD leaks and configuring limits

A classic FD leak happens when code opens resources without closing them on all paths:

- `InputStream`/`FileInputStream` left unclosed on exception paths.
- Upload/temp file streams retained after cancelled requests.
- Outbound HTTP or database connections leaked in libraries or application code.
- WebSocket sessions and associated resources not freed on disconnect.
- Watchers, selectors, or handlers recreated across redeployments.

**Not every FD increase is a code leak.** Tomcat keeping keep-alive connections open, proxies holding pooled connections, growing active WebSocket clients, or high inbound concurrency all legitimately raise FD counts.

### Distinguishing connection demand from leaks

| Observation | Hint | Verification step |
|---|---|---|
| FDs rise alongside active HTTP/WebSocket connections | Legitimate load/socket demand increasing | Track FDs and sockets on the same timeline |
| Traffic drops sharply yet FDs stay flat across idle timeouts | Retained connections or leaked resources | Categorize FDs and check socket age |
| FDs climb after every redeployment | Potential classloader/thread/resource leak | Compare handle types, thread counts, cleanup callbacks |
| Many FDs are regular files | Possible stream/file or log-file leak | Filter paths safely within authorized code paths |
| Many Tomcat-owned `CLOSE_WAIT` sockets | Peer closed yet application has not closed | Identify inbound/outbound owner and lifecycle |
| Many host-wide `TIME_WAIT` sockets | Many short-lived TCP connections closed | Distinguish from process-held open FDs and source ports |

### systemd and `LimitNOFILE`

When Tomcat is managed by systemd, **`LimitNOFILE`** in unit files/overrides sets `RLIMIT_NOFILE` for the process. Reference snippet:

~~~ini
[Service]
LimitNOFILE=65536
~~~

This is a unit configuration snippet, **not a command to run live in production**. Raising the limit requires updating the unit via configuration management, reloading systemd, restarting the process on schedule, and verifying `/proc/PID/limits`. Typing `ulimit -n` in a shell will not raise a running Tomcat daemon's limit.

**Raising `RLIMIT_NOFILE` does not fix a leak.** It only raises the ceiling; find why FDs grow unboundedly and fix concurrent connections, file streams, timeouts, and cleanup.

### System-wide FD capacity

Linux enforces kernel-wide file handle limits alongside container-level boundaries. A single host can be impacted by multiple JVMs, proxies, or sidecars. When multiple processes hit errors simultaneously, inspect host-wide handle pressure, not just Tomcat's soft limit.

Do not bump `sysctl` settings blindly without assessing memory/OS capacity and sibling apps. If FDs exhaust alongside RAM pressure, raising the FD ceiling allows more connections and drives memory even higher.

## 11. TCP sockets and connection states

A TCP connection moves through several states across its lifecycle. When monitoring, separate **sockets owned by the Tomcat process** from **TCP states across the host/container network namespace**.

| State | Overview | When to pay attention |
|---|---|---|
| `LISTEN` | Server socket awaiting new connections | Is port 8080/8443 listening on the expected interface? |
| `SYN_RECV` | Server received SYN and is completing TCP handshake | Spikes can reflect connection surges or network attacks |
| `ESTABLISHED` | Active TCP connection established | Normal for HTTP keep-alive, WebSockets, outbound DB connections |
| `CLOSE_WAIT` | Local TCP received FIN from peer, waiting on app to close socket | High and persistent counts suggest incomplete close/cleanup |
| `FIN_WAIT1` / `FIN_WAIT2` | Local initiated close and awaits TCP teardown steps | Unusual growth warrants checking network/peer/timeouts |
| `TIME_WAIT` | TCP holds closed socket state briefly per protocol safety | Can be very high even after the process closed its FD |
| `LAST_ACK` | Local waiting for final ACK after FIN | Prolonged accumulation can indicate network/peer issues |

**`TIME_WAIT` does not equal an FD leak in the JVM**: the kernel retains `TIME_WAIT` entries after the application has closed its descriptor. Conversely, lingering process-owned `CLOSE_WAIT` sockets warrant investigating missing closes or stalled request completion.

### Socket summary commands

~~~bash
# Socket overview in the current namespace.
ss -s

# TCP listeners and listen queues.
ss -ltn

# TCP connections involving internal HTTP port 8080.
ss -tan '( sport = :8080 or dport = :8080 )'

# Filter specific socket states; elevated privileges may be needed for PIDs.
ss -tan state close-wait

# List process-owned sockets if permitted.
ss -tnp
~~~

`ss -s` reports aggregate socket states/protocols, which do not directly match JVM FD counts. One process also opens outbound connections to databases, caches, and brokers; filtering only port 8080 **misses** all those outbound sockets.

### Example: “many ESTABLISHED” is not automatically an error

Tomcat serves an app with thousands of long-lived WebSocket connections. Most sockets stay `ESTABLISHED` for long stretches. That is expected if:

- Active WebSocket sessions scale proportionally.
- RSS/native memory, FD count, and CPU stay within budget.
- Heartbeats/idle timeouts are managed properly.
- Handshake success, message delivery, and disconnect rates look normal.

Conversely, if `ESTABLISHED` climbs while active sessions do not, sockets may be stuck mid-handshake, uncounted HTTP keep-alives, or outbound connections. Break down by local/remote addresses, ports, and process ownership before tuning the Connector.

## 12. Listen backlog, connection errors, and Tomcat Connector limits

Tomcat exposes **`maxConnections`**, **`acceptCount`**, **`maxThreads`** (or an Executor), and timeouts, governing different facets of Connector capacity.

| Concept | Practical meaning | Do not confuse with |
|---|---|---|
| `maxConnections` | Connections managed by Connector per protocol/implementation | Worker thread count or total process open FDs |
| `acceptCount` | Requested connection queue when Connector/OS cannot accept immediately | Requests queued inside Servlets |
| `maxThreads` / Executor | Threads available to process work in the connector pool | `maxConnections` or TCP listen port |
| `connectionTimeout` | Timeout for certain connection setup/read operations | Hard end-to-end deadline for every request |
| `keepAliveTimeout` | Idle timeout between HTTP keep-alive requests | Application WebSocket idle timeout |
| OS listen backlog | Kernel queue of sockets awaiting `accept()` | All `ESTABLISHED` connections |

### Inspecting the kernel listen queue

~~~bash
# On Linux, for listening sockets:
# Recv-Q: completed TCP handshakes waiting to be accepted.
# Send-Q: configured/applied backlog limit, depending on kernel/tool.
ss -ltn '( sport = :8080 )'

# Kernel network counters; inspect deltas, not just totals.
cat /proc/net/netstat
cat /proc/net/snmp
~~~

If `Recv-Q` frequently hits `Send-Q` and counters like `TcpExt` `ListenOverflows`/`ListenDrops` climb, you may have **accept backlog pressure**. Cross-check Nginx/ingress upstream connection errors, SYN retransmits, active connections, and JVM CPU/GC.

Listen-queue numbers fluctuate instantaneously, and **not all kernels/tools display identical semantics**. A single `ss` reading `Recv-Q=0` does not prove the system never saturated. Use interval sampling/counters and authorized load tests to verify.

### When requests are slow yet FDs/sockets remain low

If busy threads are high, latency climbs, FD count stays low, and CPU stays low, the bottleneck is likely waiting/blocked code, database pools, locks, or downstream calls. Raising `maxConnections` will not resolve that. If `ESTABLISHED` sockets and FDs climb high while busy threads stay low, suspect many idle keep-alive/WebSocket connections or overly long idle timeouts.

Never change `maxConnections`, `acceptCount`, `maxThreads`, and OS backlog simultaneously and lose track of which change mattered. Baseline first, ramp load safely, record before/after policy, and check both 503/connect timeouts and memory/FD headroom.

## 13. Outbound sockets, `TIME_WAIT`, and ephemeral port limits

Tomcat does not only **accept** HTTP connections. It also acts as a TCP client to databases, Redis, message brokers, object storage, and downstream HTTP services. Many “Tomcat cannot connect” failures happen on the **outbound** side and have nothing to do with inbound `acceptCount`.

An outbound TCP connection is identified by the 4-tuple:

~~~text
(source IP, source port, destination IP, destination port)
~~~

The OS assigns a source port (typically an ephemeral port). Opening and closing rapid short-lived connections to the same destination can pressure ephemeral ports in that namespace/NAT, especially while connections linger in `TIME_WAIT`.

### Inspecting outbound pools and connection failures

~~~bash
# Inspect TCP connections to database port 5432 in the current namespace.
ss -tan '( dport = :5432 or sport = :5432 )'

# Network counters over time if nstat (iproute2) is available.
nstat -az

# Check Linux ephemeral port range.
cat /proc/sys/net/ipv4/ip_local_port_range
~~~

Do not automatically call high `TIME_WAIT` “port exhaustion”: inspect the port range, destination fan-out, NAT, concrete connect errors, and connection pool health. For HTTP or DB clients, use proper pooling/keep-alive, idle timeouts, and bounded concurrency before tweaking `sysctl`.

### `CLOSE_WAIT` when the remote peer closes first

When an outbound Tomcat socket stays in `CLOSE_WAIT` for a long time, the peer sent FIN yet application/library code inside Tomcat never closed the local side. Causes include unclosed streams/sockets, hung jobs, or cleanup bugs. Verify which **PID** and endpoint own the socket before blaming code; brief `CLOSE_WAIT` is normal.

Never run bulk socket-kill scripts in production just because a TCP table looks “ugly”; that can abort live transactions and hide root causes. The real fix lives in connection lifecycles, timeouts, and backpressure.

### Connection tracking and NAT layers

Kubernetes nodes, cloud NATs, or stateful firewalls maintain **conntrack tables** with their own limits. A Tomcat Pod hitting connection timeouts might not be out of JVM FDs—the node or network layer may be hitting conntrack limits, NAT mappings, or idle timeouts. Always correlate node/network metrics alongside `/proc/PID/fd` and Tomcat Connectors.

## 14. Combining OS, JVM, Tomcat, and application metrics

An effective dashboard links **user symptoms** to **underlying resources**:

~~~mermaid
flowchart TD
    R["p95 / p99 HTTP latency, 5xx, throughput"] --> TC["Tomcat: busy/current threads, connections, requests"]
    TC --> CPU["CPU: host, process, quota throttling"]
    TC --> RAM["RAM: RSS, heap/GC, native, cgroup"]
    TC --> FD["FD: open count / soft limit, FD types"]
    TC --> NET["Socket: states, backlog, retransmit"]
    CPU --> DIAG["Thread CPU and GC / profiling"]
    RAM --> DIAG
    FD --> DIAG
    NET --> DIAG
    DIAG --> ROOT["Hypothesis + root-cause verification"]
~~~

### Metric sets by diagnostic question

| Question | OS/container metrics | Tomcat/JVM metrics for interpretation |
|---|---|---|
| Why does latency climb while host CPU is low? | cgroup throttling, process CPU, memory PSI | GC pauses, busy threads, queues, downstream latency |
| Why was the container `OOMKilled`? | `memory.current`/`max`/`events`, process RSS | Heap max/used, direct pools, metaspace, thread count |
| Why are new connections refused? | open FDs/limit, `LISTEN` `Recv-Q`, socket errors | `maxConnections`, active connections, busy threads |
| Why is `CLOSE_WAIT` rising? | Socket states by PID/remote | Client pools, timeouts, async cleanup, request failures |
| Why is CPU high with zero requests? | Process/thread CPU, host `iowait`/`steal` | GC, scheduled jobs, background threads, logging |
| Why do 503s appear under rising load? | CPU quota, backlog, FD headroom | Connector saturation, Executor queues, proxy upstream errors |
| Why do WebSockets drop unexpectedly? | `ESTABLISHED` sockets, FD trend, TCP resets | WS active sessions, heartbeats, proxy idle timeouts |

**Never compare charts across mismatched timestamps or labels.** Process CPU on node A cannot explain requests routed to node B, and stale cgroup metrics from a terminated Pod must not blend into a running container.

### Tomcat and JVM MBeans

Tomcat exposes MBeans for **ThreadPool**, **GlobalRequestProcessor**, Connectors, and Catalina components; the JVM exposes MXBeans for Memory, Threads, and Garbage Collection. Correlate:

- **`CurrentThreadsBusy`** with request wait time and CPU.
- **`ConnectionCount`** or Connector connection metrics with actual OS sockets on that port.
- **`RequestCount`/`ErrorCount`/`ProcessingTime`** with access logs and app p95/p99 latency.
- **`HeapMemoryUsage` and `GarbageCollector` counters** with RSS, `memory.current`, and CPU.

Actual MBean names, ObjectNames, and attributes vary across HTTP/1.1, NIO, HTTP/2, shared Executors, and Tomcat branches. Never guess one universal MBean name; query JMX in your live environment.

**Secure remote JMX:** it is a sensitive management interface. Prefer least-privilege exporters/agents, or enforce TLS/auth and network isolation if remote JMX is required; never expose JMX publicly just to build dashboards.

## 15. Collecting via Prometheus, exporters, and cgroup metrics

A typical monitoring architecture:

~~~text
Linux node
  -> node_exporter         : CPU/host memory/network/filefd
Container / Kubernetes
  -> cAdvisor / kubelet    : CPU usage, throttling, memory, container identity
Tomcat JVM
  -> JVM metrics exporter  : heap/GC/process/thread metrics
Tomcat Connector
  -> JMX exporter / agent  : thread pool, request/connection counters
Application
  -> business metrics      : request latency, errors, queue, subscriptions
                    |
                    v
             Prometheus/OTel collector
                    |
                    v
             Dashboards + alerts
~~~

This is a reference layout—you do not have to deploy `node_exporter`, cAdvisor, JMX exporter, and another agent together if they emit duplicate metrics. Exact metric names depend on exporter, version, and config; verify directly via metric discovery.

### Common Prometheus metrics encountered

| Reference metric | Unit/type | Scope |
|---|---|---|
| `node_cpu_seconds_total` | Counter of CPU seconds by mode/core | Host/node |
| `node_memory_MemAvailable_bytes` | Gauge in bytes | Host/node |
| `process_cpu_seconds_total` | Counter of CPU seconds | Instrumented process |
| `process_resident_memory_bytes` | Gauge in bytes | Instrumented process |
| `process_open_fds` | Gauge of descriptor count | Process, when exported |
| `process_max_fds` | Gauge of descriptor limit | Process, when exported |
| `container_cpu_usage_seconds_total` | Counter of CPU seconds | Container per metrics pipeline |
| `container_cpu_cfs_throttled_periods_total` | Counter of throttled periods | Container/cgroup; may be absent/renamed |
| `container_cpu_cfs_periods_total` | Counter of periods | Container/cgroup; may be absent/renamed |
| `container_memory_working_set_bytes` | Gauge in bytes | Container; **differs** from Java heap and pure RSS |

`process_*` metrics are not always emitted by every JVM exporter; a process-level exporter may be needed. `container_*` metrics vary across cgroup v1/v2, kubelet, cAdvisor, and monitoring stack versions. **Do not treat this table as a guaranteed schema.**

### PromQL examples with explicit units

~~~promql
# Process CPU consumption in average CPU cores
rate(process_cpu_seconds_total{job="tomcat"}[5m])
~~~

If the value is 1.5, the process averaged **1.5 CPU cores** over the interval, not 1.5% host CPU. To divide by quota/capacity, use the container's matching denominator and distinguish CPU requests from CPU limits.

~~~promql
# Percentage of FD limit used by the process.
100 * process_open_fds{job="tomcat"}
  / process_max_fds{job="tomcat"}
~~~

The denominator must exceed 0 and both metrics must match labels for the exact process/instance. When Kubernetes exporters change PIDs after restarts, use stable process-identifying labels and watch out for stale series.

~~~promql
# Host non-idle CPU ratio by convention (covering all non-idle modes).
100 * (1 - avg by (instance) (
  rate(node_cpu_seconds_total{mode="idle"}[5m])
))
~~~

This is the host's **non-idle ratio**, not Tomcat alone and not split by `iowait`/`steal`. When investigating, plot individual CPU modes rather than assuming all non-idle time is compute execution.

~~~promql
# Example fraction of CFS periods throttled when the pipeline provides both counters.
rate(container_cpu_cfs_throttled_periods_total{container="tomcat"}[5m])
/
rate(container_cpu_cfs_periods_total{container="tomcat"}[5m])
~~~

This is the **fraction of periods throttled**, not the percentage of wall-clock time delayed. Filter out zero-denominator series, scope by namespace/pod labels, and inspect latency/other metrics before alerting. Never aggregate Pods/containers with different quota policies into an unexplainable combined ratio.

### Avoiding accurate charts with wrong conclusions

- **Host memory available** is not the remaining headroom of a Pod capped at 1 GiB.
- **`process_resident_memory_bytes`** is not Java heap used.
- **`process_open_fds`** is not Tomcat's TCP connection count.
- **`container_memory_working_set_bytes`** is neither exclusively unreclaimable RAM nor heap.
- **Node network sockets** can span multiple processes, proxies, and containers.
- **Tomcat's `ConnectionCount`** can differ from OS `ESTABLISHED` counts due to handshakes, keep-alive, HTTP/2, protocols, or namespaces.

Organize dashboards into clear sections—**USER IMPACT**, **TOMCAT**, **PROCESS**, **CONTAINER**, **HOST**—instead of plotting everything on one `%` axis with mismatched denominators.

## 16. Designing alerts from user impact down to resources

A good alert answers: **What is degrading? On which node/process? Are users impacted? What should on-call do next?**

Do not create hundreds of alerts just because every OS metric has a threshold. The thresholds below are **starting suggestions** to calibrate against baselines, peaks, SLOs, and actual resource budgets.

| Group | Suggested condition | Evidence to combine | First action |
|---|---|---|---|
| CPU saturation | Process near CPU quota for minutes, or sustained high host non-idle CPU | p95 latency, queues, busy threads, throttling | Identify whether host or cgroup hits the cap |
| CPU throttling | Throttled periods/time jump well above baseline | CPU usage, quota, JVM GC, request latency | Assess CPU demand and scheduling |
| Host RAM pressure | Sustained low `MemAvailable` plus reclaim/PSI or swap | Process RSS, OOM logs, kernel events | Identify which process drives pressure |
| Container memory pressure | `memory.current` near `memory.max` with rising `memory.events` | Tomcat RSS/heap/native, pod restarts | Separate heap vs. native vs. page cache |
| FD near limit | Open FDs occupy a high share of soft limit and keep climbing | FD types, sockets, active connections | Classify FDs and verify headroom |
| Suspected `CLOSE_WAIT` leak | Tomcat-owned `CLOSE_WAIT` climbs steadily under flat/falling load | FD count, outbound remote ports, pools | Locate unclosed code paths |
| Accept backlog pressure | `ListenOverflows`/`ListenDrops` climb alongside connect errors | `Recv-Q`, `acceptCount`/`maxConnections`, CPU/GC | Inspect Connector and traffic surge |
| Network retrans/resets | Retransmits/resets climb above baseline | Proxy upstream errors, latency, network gear | Isolate network hop/peer |
| Missing metrics | An instance stops exporting metrics while app runs | Scrape status, health, rollout events | Distinguish exporter outage from process outage |

### Why combine multiple signals?

Suppose FD utilization hits 80% while online users rise as expected, latency stays great, and FDs drop back after peak hours: that is a **capacity planning** notice, not an urgent page. Yet FD utilization climbing from 50% to 95% in 10 minutes with flat throughput and rising `CLOSE_WAIT` demands immediate investigation.

Similarly, 90% non-idle CPU during a scheduled batch job may be acceptable, while 35% host CPU with a throttled Tomcat container and 3x p99 latency demands priority attention.

### Rate and duration matter more than one snapshot

For counters, use deltas/rates. For gauges, use windows and trends. Avoid alerting on a single sample from a brief spike, restart, or scrape jitter. For severe events like `OOMKilled` or an unavailable app, immediate alerts combined with health verification are warranted.

Alerts should include **service, namespace/pod or host, dashboard link, start time, affected metric, and runbook link**—never raw credentials or sensitive query logs.

### Do not force every metric into `%`

- Process CPU rate: **CPU cores** consumed.
- CPU quota usage: fraction of allocated CPU cores.
- CPU throttling: fraction of periods or delayed time (two distinct concepts).
- Memory: bytes or GiB, plus ratio against the right layer's limit.
- FDs: open descriptors and percent of soft limit.
- Sockets: counts by state and network error rates.
- HTTP: requests/s, error ratio, latency quantiles.

Unitless chart axes invite false alarms and missed incidents.

## 17. Scenario A: p99 climbs while node CPU is only 25%

**Context:** A Tomcat Pod serves a lookup API. p99 latency jumps from 150 ms to 1.4 s as traffic rises. The Kubernetes node dashboard reports ~25% CPU utilization, yet the application crawls.

**Evidence:**

~~~text
Node CPU non-idle           ~25%
Tomcat container CPU limit  0.5 core
Tomcat process CPU rate     ~0.48 core
CFS nr_throttled            climbs sharply with load
Tomcat request p99          1.4 seconds
~~~

**Interpretation:** Abundant idle CPU on the node does not mean the container is allowed to use it. A container capped at 0.5 cores throttles right when the workload needs burst CPU. This is a **strong hypothesis** when throttling and latency rise together.

**Remediation steps:**

1. Confirm process, Pod, and cgroup labels belong to the same instance.
2. Read CPU limits/requests and `cpu.max`/`cpu.stat` or equivalent exporter metrics.
3. Compare process CPU rate against quota, throttled periods/time, and p99 over the same 5–15 minute window.
4. Inspect GC, JSON parsing, per-thread CPU, and background jobs to eliminate wasteful CPU work.
5. Test adjusting the quota or optimizing CPU hotspots in staging/canary, checking latency and cost.
6. If scaling horizontally, verify Pod count, traffic distribution, and node headroom.

**Do not** raise `maxThreads` as a first step when CPU quota is the primary constraint; extra threads worsen contention. Never lower HTTP timeouts to hide rising p99.

## 18. Scenario B: container OOMKilled while Java heap is not full

**Context:** Tomcat has a 2 GiB memory limit and ~1.2 GiB max heap. Before the container restarts, heap used fluctuates around 700–900 MiB, yet the runtime records `OOMKilled`.

**Hypothetical metrics:**

~~~text
Container memory.max         2 GiB
Container memory.current     near 2 GiB
JVM heap used                850 MiB
Process RSS                  1.8 GiB
Java threads                 700
Memory events: oom_kill      +1
~~~

**Interpretation:** Unfilled heap does not rule out a cgroup OOM. Direct/native buffers, metaspace, JIT, thread stacks, cgroup file cache, or sibling processes in the same cgroup may account for the rest. RSS can even sit below `memory.current` because cgroup accounting includes additional memory types.

**Remediation steps:**

1. Confirm it was a kernel/cgroup OOM kill, not purely a Java `OutOfMemoryError`.
2. Capture restart timestamp, `memory.current`/`max`/`events`, RSS, and pre-crash heap/GC if telemetry persisted.
3. Inspect thread counts, direct buffer pools, NMT (if enabled), and upload/streaming tasks.
4. Check for sidecars or other processes sharing the memory cgroup.
5. Review recent resource changes: `maxThreads`, connection counts, upload limits, application version.
6. Reduce native memory pressure/queues or raise memory headroom with evidence in staging.
7. Verify post-rollout via RSS, cgroup events, p95 latency, and GC—not just the heap chart.

Never jump to “JVM memory leak” from a single `OOMKilled`. If RSS climbs steadily while heap stays flat, audit native memory and connection/thread counts over time. Heap dumps can expose sensitive data and add load; collect only under approved procedures.

## 19. Scenario C: Tomcat logs Too many open files

**Context:** During peak hours, new requests get 503 or connection errors. Application/Connector logs record **`Too many open files`**. JVM FD count has climbed steadily for two hours.

**Illustrative observations:**

~~~text
Tomcat process soft FD limit     8192
Open FDs                        8000+
Active user requests            nearly unchanged
Outbound CLOSE_WAIT sockets     climbing across samples
Listener port                   still LISTEN yet accept errors appear
~~~

**Interpretation:** The application or an HTTP client library may be failing to close connections after the remote peer closes. Still categorize descriptors, because log files or temp files can also exhaust FDs.

**Remediation steps:**

1. Read `/proc/PID/limits` and count `/proc/PID/fd` for the exact Tomcat instance.
2. Use `ss`/`lsof` within authorized scope to classify sockets/files/pipes and remote endpoints.
3. Correlate FD count, `CLOSE_WAIT`, HTTP throughput, active connections, and deployments.
4. Locate code paths opening connections/streams, exception paths, and pool timeouts/cleanup.
5. For mitigation, consider reducing concurrency, draining the faulty node from the load balancer, or performing a controlled restart after capturing evidence.
6. Fix resource lifecycles with `try-with-resources` and proper pool/client timeouts; add regression tests.
7. Raise `LimitNOFILE` only after capacity analysis confirms the limit is genuinely insufficient—never as a substitute for fixing leaks.

**Note:** High host-wide TCP `TIME_WAIT` does not prove Tomcat is leaking descriptors. Confirm process ownership and true socket states.

## 20. Scenario D: sudden traffic surge causes connection timeouts

**Context:** During a traffic surge, clients report connection timeouts, yet requests that successfully enter Tomcat show modest latency. Tomcat access logs are missing requests that the proxy already recorded.

**Hypothesis:** Connections are dropping in the network/accept queue before Tomcat processes the HTTP request. Separate issues across the proxy, kernel backlog, FD limit, `maxConnections`, and GC.

**Remediation steps:**

1. Inspect proxy upstream connect errors/timeouts, retries, connection pools, and rate limits.
2. Inspect listener `Recv-Q`/`Send-Q` and `ListenOverflows`/`ListenDrops` or related TCP counters.
3. Inspect Tomcat active connections, busy threads, process CPU, cgroup throttling, and GC pauses.
4. Review `maxConnections`, `acceptCount`, thread Executor, keep-alive, and OS backlog settings.
5. If requests never reach Tomcat, do not rely solely on Servlet access logs for root cause.
6. Replay the traffic pattern in an authorized test environment, changing one variable at a time.
7. Maintain overload protections: admission/rate control, health checks, and sensible upstream timeouts.

Do not set every limit to infinity. Larger backlogs help absorb brief bursts in some cases, yet **they add zero CPU, RAM, or sustainable request-processing capacity**.

## 21. Scenario E: heavy TIME_WAIT after calling downstream services

**Context:** Every incoming HTTP request to Tomcat creates a fresh HTTP client to call a payment service and closes immediately afterward. Under higher traffic, `TIME_WAIT` counts and outbound connect errors climb while the inbound proxy and Tomcat Connector look healthy.

**Hypothesis:** Connection churn on the **Tomcat → downstream** leg increases TCP setup/teardown and can pressure ephemeral ports, NAT, or conntrack.

**Remediation steps:**

1. Use `ss` or metrics to identify the local/remote ports and destinations generating short-lived connections.
2. Check new connections/s, `TIME_WAIT` trends, errors, throughput, and node/namespace ephemeral port ranges.
3. Audit HTTP client pooling, keep-alive policies, DNS/TLS reuse, timeouts, and connection lifecycles.
4. Enable connection reuse and bound concurrency to downstream capacity.
5. If traffic traverses NAT/gateways, check conntrack/NAT limits and network metrics.
6. Audit retries/circuit breakers; unbounded retries amplify connection churn.

Never copy `tcp_tw_reuse`, `tcp_fin_timeout`, or random TCP `sysctl` tweaks from old blog posts without understanding your kernel version and system-wide impact. Fix connection pooling first.

## 22. Runbook: diagnosing slow or unreachable Tomcat in the first 15 minutes

During a production incident, prioritize **capturing evidence and mitigating impact safely**, rather than changing multiple JVM/OS/Connector limits at once.

### A. Isolate user impact

Record:

- UTC onset timestamp; affected routes/methods, Host, environment, and network region.
- 4xx/5xx ratios and p95/p99 latency; throughput and reproducible request IDs.
- Nodes/Pods/instances receiving traffic; recent deploy/config changes near onset.
- Proxy statuses, upstream connect errors, Tomcat access logs, and application errors.

### B. Capture resource snapshot for the exact PID

These Linux commands are **read-only**, suggested when authorized to inspect the target host/container:

~~~bash
# Replace 12345 with the PID verified from service inventory.
ps -p 12345 -o pid,ppid,stat,nlwp,%cpu,%mem,rss,vsz,etime

# Sample host CPU/memory over brief intervals.
vmstat 1 5
free -h

# Open FDs and soft/hard limits of Tomcat itself.
ls -U /proc/12345/fd | wc -l
grep 'Max open files' /proc/12345/limits

# Socket summary and port 8080 listen queue.
ss -s
ss -ltn '( sport = :8080 )'

# Under cgroup v2 where applicable:
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
~~~

`/sys/fs/cgroup` inside a container may point to a namespaced cgroup; on a host, locate the **PID's exact cgroup** rather than reading the root cgroup and assuming it is the Pod's quota. These files do not exist on cgroup v1 or non-Linux OSes; use matching methods rather than reporting zero quota.

Do not run heavy actions—heap dumps, full packet captures, or huge `lsof` runs—across every node simultaneously during peak load. Some output may contain sensitive info. Separate **lightweight triage snapshots** from **deep analysis requiring approval**.

### C. Correlate three charts over the same window

1. **User impact:** p95/p99 HTTP latency, errors, connection failures.
2. **Tomcat runtime:** busy/current threads, requests, connections, heap/GC, process CPU.
3. **OS/container:** CPU throttling, RSS/memory limit, open FDs/limit, TCP states/backlog.

If latency rises before CPU, suspect downstream resources; if FDs and `CLOSE_WAIT` climb before 503s, suspect leaks; if `memory.current` nears max before `OOMKilled`, investigate memory pressure; if process CPU hugs quota with throttling, investigate CPU demand.

### D. Mitigation decisions

Depending on root cause and change management:

- Shed/rate-limit traffic on overloaded routes.
- Remove an unhealthy instance from the load balancer and drain connections if healthy replicas exist.
- Roll back an application version proven to introduce a leak or spike.
- Raise quotas/replicas with evidence if workload genuinely exceeds provisioned capacity.
- Restart an instance **only after capturing necessary evidence**, with plans to minimize session/connection loss.

Never perform a “raise every limit” hotfix without understanding memory/FD/CPU headroom; loosening one limit often triggers a worse failure in another resource.

## 23. Resource budgeting and load testing

Capacity planning starts from **expected traffic** down to **host/container/Connector budgets**, not from a one-off `top` or `ss`.

### Example FD estimate for long-lived connections

Suppose one Tomcat node expects to serve:

- 5,000 open WebSocket connections.
- 800 HTTP keep-alive connections.
- 200 outbound sockets across connection pools.
- Several hundred descriptors for logs, JARs/files, epoll, pipes, monitoring, and temp work.

Theoretical minimum FDs already **exceed 6,000**, and can run higher depending on implementation and concurrency. With an 8,192 soft limit, headroom for spikes and node failover is tight. Test under realistic concurrency while watching open FDs, socket states, RSS, and GC.

This is an **estimation method**: never assume strictly 1 socket = 1 FD across every state/kernel (`TIME_WAIT` may no longer hold a process FD), nor assume every HTTP/2 or WebSocket case maps requests to connections identically.

### Per-connection memory budget

A connection has no universal “fixed RAM cost” across all Tomcat/JVM versions. Memory varies with TLS, NIO buffers, extensions, message queues, object state, auth/sessions, and client traffic.

Controlled measurement experiment:

1. Measure baseline RSS/cgroup `memory.current` with minimal connections.
2. Ramp connections across levels like 500 → 1,000 → 2,000 in authorized staging.
3. Keep message sizes and heartbeat patterns representative of real traffic.
4. Track deltas in RSS, heap, native/direct memory, FDs, CPU, GC, queues, and latency.
5. Measure after disconnecting to verify memory/FDs return to baseline promptly.
6. Use the slope across levels to estimate capacity while reserving headroom for uploads, GC, thread spikes, and failover.

Never extrapolate linearly from 100 sockets to 100,000 sockets because caches, buffers, load balancing, kernel limits, and GC exhibit **non-linear thresholds**.

### Building a repeatable test suite

| Test | What changes | Metrics to watch |
|---|---|---|
| HTTP burst | Short burst of high requests/s | CPU, throttling, backlog, 503, p99 |
| CPU-bound operation | Valid compute-intensive payloads | Thread CPU, core usage, GC, latency |
| Memory-intensive request | Larger valid payloads/fixtures | Heap, RSS, cgroup memory, GC, temp disk |
| Idle WebSocket connections | High connections, low message rate | FD count, `ESTABLISHED` sockets, native memory |
| Slow clients | Slow send/receive in staging | Socket lifetimes, queues, send timeouts, FDs |
| Downstream failure | Simulate DB/API timeouts | Busy threads, outbound connections, `CLOSE_WAIT` |
| Rolling restart | Drain/redeploy one node | Connection drops, reconnects, FD release, metric identity |

Run load tests only in authorized environments with hard limits and abort switches. Never treat unplanned production stress testing as a standard diagnostic step.

## 24. Notes for non-Linux operating systems and platforms

Examples using `/proc`, `ss`, and cgroups are **Linux tools**, not universal commands applicable on Windows.

On Windows, operators can use Task Manager, Resource Monitor, Performance Monitor (PerfMon), PowerShell, and JVM/JMX metrics. The closest analog to FD count is **process handle count**, though Windows handles do not have identical semantics to Linux file descriptors. Working Set and Private Bytes also do not match Linux RSS one-to-one. TCP states, connection counts, and memory pressure can be observed through appropriate OS counters and tools.

On VMs, account for **CPU steal** and hypervisor contention. In Kubernetes, verify node hosts, container identities, and cgroup versions; a host packing many Pods can hit host-level limits before individual Pods hit their own caps.

Across every platform, the invariant holds: always specify **scope, units, data source, sampling interval, and resource budget** on charts and alerts.

## 25. Checklist for monitoring Tomcat CPU, RAM, FDs, and sockets

1. Record exact PID, `CATALINA_BASE`, node, namespace/pod/container, and Tomcat version.
2. Maintain user-impact dashboards with HTTP p95/p99 latency, error ratio, and throughput.
3. Track host CPU by individual mode, not just total percentage.
4. Track process CPU seconds/rate against container CPU quotas.
5. Monitor cgroup throttling and align with p99 spikes.
6. Monitor host `MemAvailable` and workload cgroup `memory.current`/`max`/`events`.
7. Distinguish RSS, VSZ, JVM heap used/committed/max, metaspace, and direct/native memory.
8. Monitor GC pauses, allocations, thread counts, and PSI memory pressure where supported.
9. Measure open FDs of the exact Tomcat process plus soft/hard limits; never use `FDSize` as FD count.
10. Track FD growth rates, descriptor types, and peak headroom.
11. Monitor TCP states by namespace/PID and relevant inbound/outbound ports.
12. Do not confuse host-wide `TIME_WAIT` with a Tomcat socket FD leak.
13. Monitor `LISTEN` backlog/`ListenDrops` and upstream connection errors.
14. Correlate `maxConnections`, `acceptCount`, and Executor/`maxThreads` with OS saturation signs.
15. Check outbound connection pools, port churn, and NAT/conntrack on downstream connect errors.
16. Keep JVM, Tomcat Connector, container, and host metrics aligned by instance and timestamp.
17. Build alerts combining user impact, trends, and resources to avoid single-snapshot noise.
18. Handle counter resets, PID/container restarts, and missing metrics during rollouts.
19. Minimize sensitive data collection; never expose heap dumps, paths, tokens, or process args on public dashboards.
20. Validate via controlled load tests, including post-traffic recovery.
21. Maintain runbooks isolating CPU, RAM, FDs, and sockets before adjusting limits.
22. Re-verify baselines and exporter accuracy after any config/JDK/Tomcat/OS change.

## 26. References

- Apache Tomcat 10.1 — Monitoring and Management: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Apache Tomcat 10.1 — HTTP Connector Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 — Executor Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html
- Linux kernel documentation — Control Group v2: https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html
- Linux proc filesystem manual: https://man7.org/linux/man-pages/man5/proc.5.html
- Linux proc_pid_limits manual: https://man7.org/linux/man-pages/man5/proc_pid_limits.5.html
- Linux ss manual: https://man7.org/linux/man-pages/man8/ss.8.html
- Java Native Memory Tracking documentation (match your JDK): https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html
- Prometheus Node Exporter: https://github.com/prometheus/node_exporter
- Prometheus PromQL functions (`rate`): https://prometheus.io/docs/prometheus/latest/querying/functions/

These references are starting points for verifying **actual running versions** of Tomcat, JDK, Linux kernel, and monitoring exporters in your environment. Cgroup v1 and v2 use different file paths; different Tomcat branches, Connector protocols, and JVMs can change MBean/counter names and capacity behavior. Never apply `sysctl`, `ulimit`, `-Xmx`, or Connector changes solely from an example figure without measuring impact.

## Conclusion

Monitoring production Tomcat requires observing **CPU, RAM, file descriptors, and sockets** across **host, cgroup/container, JVM process, and Tomcat Connector** boundaries. High CPU may stem from code or GC, yet low node CPU does not rule out container throttling. Free heap headroom does not rule out RSS/native pressure or cgroup OOMs. High FD counts do not automatically indicate a leak, and abundant `TIME_WAIT` sockets do not equal open Tomcat FDs. Reliable conclusions always rest on **time trends, accurate denominators/units, multi-layer metrics, and real impact on HTTP latency, connection failures, sessions, and resources**.

Once the cause is isolated, fix the right layer: optimize code/GC or quotas for CPU; tune heap/native/threads and memory limits for RAM; close resources and set FD headroom for descriptors; and tune connection lifecycles, backpressure, and network policies for sockets. The ultimate goal is not pretty dashboards, but **early detection, accurate diagnosis, and safe recovery without introducing new production risk**.

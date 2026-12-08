# CPU, Memory, and File Descriptor Limits

A Java web application may serve requests reliably on a developer machine, yet under **systemd**, **Docker**, or **Kubernetes**, Apache Tomcat exhibits puzzling failures: host CPU sits idle while p99 latency climbs; the JVM heap uses only half of `-Xmx` yet the container gets `OOMKilled`; Tomcat still has worker threads free yet stops accepting connections and logs `Too many open files`.

These three limit families—**CPU, memory, and file descriptors (FD)**—stem from distinct layers of Linux, cgroups, container runtimes, processes, and Tomcat/JVM itself. They cannot be cured by tweaking a single parameter. This lesson belongs to the **Services and Containers** chapter of module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, connecting Connectors, servlet request threads, classloaders, TLS, JNDI, logging, monitoring, and production troubleshooting to construct a **measurable, verifiable resource budget**.

**After this lesson, learners can:** explain CPU throttling vs. CPU saturation; budget heap + non-heap + native + OS memory inside limits; calculate FD limits from Tomcat connections and other resources; configure resource constraints in systemd/Docker/Kubernetes; inspect effective limits via `/proc`, cgroup v2, `jcmd`, and metrics; and execute load tests, alerting, and runbooks when a limit is hit.

**Version context:** examples use Tomcat 11.0.x, HotSpot/OpenJDK 21+ on Linux, and cgroup v2. For other JDKs/Tomcats, cgroup v1, container runtimes, Linux distributions, or Kubernetes versions, consult version-specific docs and check **effective runtime values**. All lab figures such as `2 CPU`, `2 GiB`, or `65535 FD` illustrate calculation methods only—**not** universal production templates.

## 1. Five Layers Acting Simultaneously on a Tomcat JVM

### 1.1. Big Picture

```mermaid
flowchart TD
    U[Client request] --> L[Ingress / load balancer]
    L --> T[Tomcat Connector / Executor]
    T --> J[JVM heap, GC, threads, native memory]
    J --> P[Linux process RLIMIT: nofile, stack, nproc]
    P --> C[cgroup: CPU, memory, pids, I/O]
    C --> H[Node / VM: physical CPU, RAM, kernel, disk]
    T --> D[Database, broker, external APIs]
```

This diagram illustrates **nested constraint layers**, not a sequential execution path of a single HTTP request through each box. A Tomcat request simultaneously consumes CPU time, heap/native memory, socket FDs, and downstream resources.

### 1.2. Same Word "Limit", Different Targets

| Layer | Config examples | What is limited? |
|---|---|---|
| Tomcat Connector | `maxThreads`, `maxConnections`, `acceptCount` | Request-processing threads, accepted connections, OS listen backlog hint |
| JVM | `-Xmx`, `-Xss`, `MaxDirectMemorySize` | Specific memory pools or thread stack sizes; not total RSS |
| Process RLIMIT | `RLIMIT_NOFILE`, `RLIMIT_NPROC` | Open FDs per process, tasks/processes per OS semantics |
| cgroup v2 | `cpu.max`, `memory.max`, `pids.max` | Resources of the cgroup and descendants |
| Scheduler/orchestrator | K8s requests/limits, placement, QoS | Admission/scheduling, kernel cgroup caps, eviction behavior |
| Host/kernel | Physical RAM/CPU, `fs.file-max`, conntrack | Node/system-wide capacity |

For example, setting `maxConnections=8192` in Tomcat does not let the JVM open 8192 sockets if the process FD soft limit is 1024. Likewise, raising `-Xmx` to 4 GiB does not expand a 2 GiB Kubernetes memory limit; it may just get the container killed sooner.

### 1.3. Requests, Limits, and Effective Ceilings

In Kubernetes:

- **CPU request** guides scheduling and CPU weighting under contention; it is not a hard cap.
- **CPU limit** is a CPU time ceiling enforced by the kernel via cgroups; exceeding quota triggers throttling.
- **Memory request** drives scheduling and can influence cgroup v2 memory protection and eviction.
- **Memory limit** is a kernel-enforced ceiling via reclaim/OOM behavior, not a heap target.
- **FD limit** is usually process/container `RLIMIT_NOFILE`, **not** a standard Kubernetes `resources.limits.nofile` field.

Effective limits may be bounded by **parent slices/cgroups**, node policies, or runtimes even if child settings look larger.

### 1.4. Resource Budgets Must Start from Service Demand

Before choosing numbers, determine:

1. RPS/traffic mix and p95/p99 latency targets.
2. Concurrent requests and ratio of blocking JDBC/HTTP calls.
3. Idle HTTP keep-alive, WebSocket/SSE clients, and outbound connections.
4. Live-set heap after GC, Metaspace, direct/native memory, thread counts.
5. Startup speed, JIT/GC CPU overhead, and traffic bursts.
6. N+1 capacity after losing one Tomcat instance.
7. SLO/error budgets and restart/failover strategies.

**Setting limits establishes operational boundaries**; it never replaces capacity planning.

## 2. CPU: Physical Cores, CPU Requests, Quotas, and Saturation

### 2.1. How Much Is One CPU in a Container?

In Kubernetes, `cpu: "1"` equals **one CPU core worth of time** in Kubernetes accounting. `500m` is 0.5 CPU; `1500m` is 1.5 CPUs. It is a **scheduler quota/time allocation**, not mandatory pinning to a single physical core.

A container limited to 2 CPUs may run across multiple host cores, consuming up to roughly two core-seconds of CPU time per second under appropriate quota accounting.

### 2.2. Saturation vs. Throttling

**CPU saturation:** work demands more CPU than available compute capacity can supply, growing runnable queues and latency.

**CPU throttling:** the cgroup exhausts its CPU time quota for the current period and the kernel pauses CPU scheduling for tasks in that group **until the next period**, even while other host CPU cores sit idle.

```text
Container CPU limit: 1 core
Period (illustrative): 100 ms
Quota: 100 ms CPU time per period

If 4 threads actually run concurrently:
  4 threads x 25 ms wall time ≈ 100 ms CPU time
=> Quota can exhaust early in the period; tasks wait for reset.

The host may still have many idle cores.
```

These numbers illustrate quota sharing, not an exact kernel scheduler guarantee per thread. CPU throttling degrades request p99, GC stop-the-world wall times, and TLS handshakes.

### 2.3. Do Not Infer CPU % from a Single Metric

Prometheus `container_cpu_usage_seconds_total` is typically a counter of consumed CPU seconds. A rate of 1.2 CPU-seconds/second means the workload uses roughly 1.2 cores.

If a dashboard shows `120%`, check whether the denominator is **one core**, the whole node, container limit, or requested CPU. `120%` on a chart does not automatically mean exceeding the CPU limit.

### 2.4. CPU Weight/Shares Differ from Quotas

`cpu.weight` (cgroup v2), Docker CPU shares, or Kubernetes CPU requests govern relative share during CPU contention, not an absolute ceiling like `cpu.max`.

A container without a CPU limit can burst into spare host CPU. Leaving CPU limits unset introduces noisy-neighbor risk; evaluate cluster policies, requests, QoS, and isolation requirements.

### 2.5. cpuset/Affinity Is Another Constraint

`cpuset.cpus.effective` restricts which logical CPUs a cgroup may run on, whereas `cpu.max` sets the CPU time budget. Both can apply together; parent cpusets, Linux scheduling classes, NUMA, and SMT also affect real capacity.

Seeing `cpu.max = max ...` does not mean the process can always use every physical host CPU.

## 3. cgroup v2: Reading CPU Limits and Throttling

### 3.1. Key Files

In a cgroup v2 hierarchy with the CPU controller enabled, you normally see:

```text
cpu.max
cpu.stat
cpu.weight
cpu.pressure
cpuset.cpus.effective
```

Paths visible under `/sys/fs/cgroup` may reflect the container's mount namespace or a process subdirectory. On hosts, verify the process cgroup via `/proc/<PID>/cgroup` and mount topology rather than reading the host root cgroup and applying it to a container.

### 3.2. `cpu.max` Contains Quota and Period

Example:

```text
200000 100000
```

This means **200,000 microseconds of CPU quota per 100,000-microsecond period** ⇒ equivalent to 2 CPU cores worth of time over that interval.

```text
max 100000
```

means no local CPU quota via this cgroup's `cpu.max`. However, **ancestor cgroups**, cpusets, and node contention can still cap real capacity.

### 3.3. `cpu.stat`

Example:

```text
usage_usec 95740219
user_usec 82001311
system_usec 13738908
nr_periods 90223
nr_throttled 15102
throttled_usec 14532093
```

Meanings:

- `usage_usec`: CPU time consumed by the cgroup in microseconds.
- `nr_periods`: number of elapsed accounting periods.
- `nr_throttled`: number of periods experiencing throttling.
- `throttled_usec`: accumulated throttled time per kernel semantics.
- `user_usec`/`system_usec`: CPU time split by user/kernel mode.

Compute **deltas over the same measurement window** rather than drawing conclusions from cumulative counters since container start. Also never divide `throttled_usec` by wall time and label it "% failed requests": it is a scheduling counter, not an HTTP error rate.

### 3.4. Read Commands in Permitted Environments

```bash
# Example on the current container's cgroup v2 mount:
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.weight

# Check process cgroup and Linux mounts if paths differ:
cat /proc/self/cgroup
cat /proc/self/mountinfo
```

These are read-only commands; in containers with complex namespaces, actual paths may vary. Never write directly to `cpu.max` on a production host to "test quickly", as that can alter parent slices and neighboring services.

### 3.5. If the Host Uses cgroup v1

Equivalent interfaces typically live under:

```text
cpu.cfs_quota_us
cpu.cfs_period_us
cpu.stat
cpu.shares
```

Mount paths and semantics differ. Identify the cgroup version first; **never** write scripts assuming `/sys/fs/cgroup/cpu.max` exists on every Linux host.

## 4. How Does the JVM Detect CPU Quotas?

### 4.1. HotSpot Container Awareness

On HotSpot/OpenJDK builds supporting Linux containers, `-XX:+UseContainerSupport` is enabled by default. The JVM inspects cgroup constraints to determine available processors and memory limits for ergonomic defaults.

Inspect via:

```bash
java -XshowSettings:system -version
java -XX:+PrintFlagsFinal -version
```

`-XshowSettings:system` output varies by JDK/container and may omit details if cgroup support is unavailable. Run `java -version` before trusting defaults quoted in blogs.

### 4.2. `Runtime.availableProcessors()` Does Not Necessarily Equal CPU Request

The CPU count the JVM sees depends on affinity/cpuset, quotas, JVM version, and `-XX:ActiveProcessorCount`. A Kubernetes **CPU request** is not a guarantee that Java sees that exact CPU count.

This affects:

- GC worker/concurrent GC threads.
- `ForkJoinPool` common pool parallelism.
- JIT/compiler threads.
- Libraries sizing thread pools from `availableProcessors()`.

An app seeing a 2-CPU quota and spawning 64 worker threads will not magically run 64 threads efficiently in parallel.

### 4.3. Should `ActiveProcessorCount` Be Used?

Example when justified:

```text
-XX:ActiveProcessorCount=2
```

The JVM uses this value for thread pool/ergonomic calculations. However, it **does not raise the cgroup's real CPU quota** and shifts all library thread-pool defaults. Before overriding manually, measure JVM-detected CPUs, quotas/affinity, and performance; never set it to the host's physical core count.

### 4.4. Container CPU Limits Affect GC

A GC with many parallel worker threads can burn through the period's quota before finishing a phase, driving up p99 even on an idle host. Conversely, shrinking GC parallelism too aggressively lengthens GC pauses.

Observe together:

```text
CPU usage cores
cgroup CPU throttling rate / time
JVM GC pause duration and frequency
JVM application runnable threads
Tomcat busy request threads
Request p95/p99 and queue/DB waits
```

Never blindly bump `-XX:ParallelGCThreads` or `maxThreads` to "run faster" when the CPU is already throttled.

## 5. Choosing CPU Requests/Limits for Workloads

### 5.1. Example Comparing Two Policies

**Policy A — bounded CPU:**

```yaml
resources:
  requests:
    cpu: "500m"
  limits:
    cpu: "1"
```

The scheduler reserves 0.5 CPU by request, and the cgroup caps usage near 1 CPU. Bursts above 1 CPU will throttle; RPS/latency targets must tolerate that.

**Policy B — request set without CPU quota:**

```yaml
resources:
  requests:
    cpu: "1"
```

The container competes for CPU based on scheduling weights without a hard container CPU quota **from this config**. It remains subject to node contention, parent quotas, namespace policies, and runtime limits. This permits smoother bursts at the cost of noisy-neighbor governance.

### 5.2. CPU Limits and Autoscaling

HPA often scales on CPU utilization relative to **CPU request**. Setting requests too low triggers premature scaling; setting them too high delays scaling. Quota throttling can also degrade latency before CPU usage hits your HPA target.

Verify HPA metrics, requests, limits, scaling behaviors, and Pod warm-up times rather than tuning max replicas alone.

### 5.3. N+1 Capacity When One Instance Fails

Suppose a cluster has three Tomcat Pods, each handling 200 RPS at 0.8 CPU usage with a 1-CPU limit. If one Pod is lost, the remaining two share 600 RPS (~300 RPS/Pod). If CPU scaled linearly with RPS, each Pod might need ~1.2 cores, exceeding the 1-core quota. Yet linear scaling is **only an assumption**; real systems behave non-linearly across DB, GC, caches, and load balancing and require benchmarking.

A config that "handles normal load per Pod" is insufficient for failover SLAs.

### 5.4. When to Increase the CPU Limit?

If evidence shows rising `nr_throttled`/`throttled_usec` coinciding with rising p99/GC pauses, the host has spare CPU capacity, and the app can utilize more cores, test raising the quota in staging/canary.

If CPU usage stays low while p99 rises from JDBC pool waits or lock contention, raising CPU quota will not fix the bottleneck. If node CPU is already saturated, raising one Pod's limit can starve neighbors.

## 6. Memory: Never Equate `-Xmx` with Container Limit

### 6.1. Memory Components of a Tomcat JVM

```text
Tomcat JVM process / cgroup memory
├── Java heap: objects, Servlet request/session/caches
├── Metaspace: class metadata, WebappClassLoader generations
├── Compressed class space / class metadata related mappings
├── JIT code cache
├── Thread stacks and native thread structures
├── Direct / mapped ByteBuffers, NIO buffers
├── GC native data, JVM internal allocations
├── TLS/OpenSSL/JNI libraries and native allocators
├── File mappings and page cache (cgroup accounting rules)
├── Kernel socket-related memory (scope depends on kernel)
└── Other containers/processes in Pod or parent cgroup
```

Low **heap used** does not mean the cgroup has ample RAM left. Depending on container layout, memory cgroups can charge **file cache**, kernel memory, and co-located processes—not merely Java heap resident bytes.

### 6.2. Four Metrics to Distinguish

| Metric | Question answered | Cannot be used to conclude |
|---|---|---|
| `-Xmx` / max heap | Configured heap ceiling | Not an RSS ceiling |
| Heap used | How much heap objects occupy | Excludes all non-heap regions |
| Process RSS | Resident pages of the process | Does not equal total cgroup usage directly |
| `memory.current` | Memory charged to cgroup and descendants | Not just JVM heap |
| `memory.max` | Cgroup hard memory limit | Does not automatically become JVM `MaxRAM` |

With cgroup v2, a parent cgroup can enforce a tighter limit than a child. Seeing `max` on the child does not prove no ancestor imposes a cap.

### 6.3. Memory Limits Do Not Guarantee Instant OOM

Kubernetes docs explain that memory limits are enforced by the kernel via OOM behavior—**reactively** under allocation and reclaim pressure. Usage can briefly press against or drop via reclaim before any kill occurs, per kernel behavior.

CPU quotas cause waiting (throttling); hard memory limits cause kernel process kills when reclaim falls short. These are two distinct failure modes requiring different alerts and runbooks.

### 6.4. Why Raising `-Xmx` Can Trigger OOMKilled Faster

Example Pod container limit = 2 GiB:

```text
JVM heap max             1.5 GiB
Metaspace/native/etc.    0.7 GiB (illustrative)
Total charged memory     2.2 GiB
Container hard limit     2.0 GiB
```

The container will not grant extra RAM simply because the JVM was allowed a 1.5 GiB heap. Even before the JVM throws `java.lang.OutOfMemoryError: Java heap space`, the kernel can kill the process.

## 7. Build a Memory Budget Before Choosing Heap Size

### 7.1. Conceptual Formula

\[
M_{\text{container}} \ge
M_{\text{heap}}
+ M_{\text{metaspace}}
+ M_{\text{code}}
+ M_{\text{threads}}
+ M_{\text{direct/native}}
+ M_{\text{other cgroup charges}}
+ M_{\text{headroom}}
\]

This is a **budgeting breakdown**, not an exact identity at every instant: some measurements overlap, committed differs from resident, page cache is reclaimable, and GC/native buffers fluctuate dynamically. Use data from **the same workload** and verify against live cgroup charges.

### 7.2. Example 2 GiB Memory Limit

Suppose projected high-water marks are:

| Category | Hypothetical budget |
|---|---:|
| Java max heap | 1,024 MiB |
| Metaspace/class metadata | 192 MiB |
| JIT code cache | 64 MiB |
| Direct buffers/native I/O | 192 MiB |
| 200 thread stacks/native structures | 200 MiB |
| GC/internal/file/socket/other | 192 MiB |
| **Total budget** | **1,864 MiB** |
| 2 GiB limit = 2,048 MiB | **Headroom 184 MiB (~9%)** |

These numbers sit **very tight against the ceiling**, not a recommended profile. A traffic burst, heavy uploads, or thread/direct-buffer growth can wipe out headroom rapidly. Add safety margin guided by load tests and peak metrics rather than idle snapshots.

### 7.3. Accounting for Thread Stacks Properly

`-Xss1m` is the thread stack size setting used by HotSpot in applicable models, which does not mean every thread immediately consumes 1 MiB of resident RSS. Reserved vs. committed memory, guard pages, OS stack mechanics, and virtual threads differ.

If the Tomcat executor, background schedulers, JDBC pools, logging, and GC/JIT threads create many **platform threads**, native thread budgets become significant. Do not count each idle NIO connection as a dedicated platform thread.

### 7.4. `-XX:MaxRAMPercentage` and `-Xmx`

On container-aware JDKs:

```text
-XX:MaxRAMPercentage=50.0
```

lets the JVM size max heap relative to the memory the JVM sees per version/ergonomics rules, unless overridden by an explicit heap flag. It **does not** set the container memory limit to 50% or cap total native memory.

If `-Xmx1024m` is set, that is an explicit max heap. Check effective `MaxHeapSize` rather than guessing precedence when both flags appear.

### 7.5. Example Flags for Benchmarking

```text
-Xms512m
-Xmx1024m
-XX:MaxDirectMemorySize=256m
-XX:MaxMetaspaceSize=256m
-Xss1m
-XX:+ExitOnOutOfMemoryError
```

These are **lab test inputs**, not a cure for every OOM. Too low a `MaxMetaspaceSize` fails classloading early; too small a `MaxDirectMemorySize` breaks I/O. `ExitOnOutOfMemoryError` forces JVM exit on Java OOME per option semantics, yet cannot guarantee cleanup on a **kernel OOM kill**. Verify JDK flags and restart/orchestration goals before adopting them.

## 8. Container Memory Awareness and Configuration Traps

### 8.1. `UseContainerSupport`

JDK 21 HotSpot enables container support by default on compatible Linux platforms. The JVM reads container-reported CPU/memory limits to pick ergonomic settings where supported.

If disabled:

```text
-XX:-UseContainerSupport
```

the JVM may read full host RAM/CPUs and choose heap/GC thread counts misaligned with container limits. Do not disable it to "boost throughput" without benchmarking and understanding cgroup v1/v2 and JDK specifics.

### 8.2. Both JVM and Container Runtime Versions Matter

Key points:

- Very old JDK 8 updates may fail to recognize cgroup v2 or behave differently from JDK 21.
- JDK security/patch releases can alter active processor count calculations.
- Nested cgroups/parent limits can make reported numbers differ from Pod manifests.
- Kubernetes memory requests do not become `-Xmx`.
- Mutable tags like `latest` do not record exact JDK patch levels for reproducibility.

Document Java vendor/version and container image digest in runbooks.

### 8.3. Measuring Effective Heap and Container Resources

```bash
# Read JVM flags from a permitted JVM process:
jcmd <JAVA_PID> VM.flags
jcmd <JAVA_PID> GC.heap_info

# Compare with cgroup v2:
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.stat
```

`<JAVA_PID>` is a placeholder. JDK attach may require matching user/service namespaces, and minimal runtime images may omit `jcmd`. On multi-container hosts, identify the **exact process and cgroup** instead of running host `jcmd -l` and guessing by generic names.

### 8.4. Do Not Treat `free -h` as the Container Memory Limit

Inside many containers, `free -h` or `/proc/meminfo` reports host RAM. Verify the cgroup-enforced hard limit in the actual cgroup; in Kubernetes, also check Pod/container specs and parent constraints.

### 8.5. Issues with Swap

Memory + swap behavior varies across Docker flags, node settings, cgroup versions, kubelet, and Kubernetes swap feature settings. Swap can worsen latency/GC pauses and alter OOM behavior.

Never blindly pass `--memory-swap=-1` or enable swap on production nodes without reviewing policies and I/O latency; stick to governed limits, measure memory pressure, and rely on a real memory budget.


## 9. cgroup v2 Memory: Limits, Pressure, and OOM Events

### 9.1. Files to Know

```text
memory.current       Current memory charge (bytes)
memory.peak          Peak usage per kernel semantics
memory.min           Hard memory protection
memory.low           Best-effort protection
memory.high          Reclaim/throttling boundary
memory.max           Hard limit or max
memory.swap.max      Swap limit per cgroup policy
memory.events        Counters for low/high/max/oom/oom_kill
memory.stat          Breakdown of anon/file/kernel/sock ...
memory.pressure      Pressure Stall Information (if supported)
```

Not every file exists or behaves identically across all kernel versions/container runtimes. Cgroup v1 typically exposes `memory.usage_in_bytes`, `memory.limit_in_bytes`, and `memory.failcnt` with different semantics.

### 9.2. `memory.high` Differs from `memory.max`

Per cgroup v2 docs:

- `memory.high` is a pressure/reclaim threshold; exceeding it delays tasks or triggers reclaim. Exceeding `high` **does not trigger the OOM killer**.
- `memory.max` is the final hard boundary. When reclaim cannot keep up, the cgroup enters OOM and the kernel kills a process.
- `memory.low`/`min` provide memory protection, unlike Java minimum heap.
- `memory.current` is total charged memory, not `-Xmx` or GC used heap.

Seeing `memory.max` report `max` only means **no local hard limit at this file**; parent cgroups, the host, or orchestrators may still impose caps.

### 9.3. What Does `memory.events` Mean?

Example:

```text
low 0
high 381
max 74
oom 3
oom_kill 1
oom_group_kill 0
```

- `high`: times the cgroup hit reclaim/throttling at the `high` boundary.
- `max`: times usage pressed against hard `max`.
- `oom`: OOM situations per kernel semantics; does **not** always mean a kill occurred each time.
- `oom_kill`: processes killed by the OOM killer within this cgroup scope.

These counters track event counts, not bytes or failed requests. `memory.events` is **hierarchical**; check `memory.events.local` to isolate local cgroup events, and inspect parent cgroups for nested limits.

### 9.4. Read-Only Diagnostics

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat

# Check on the process's actual cgroup:
cat /proc/self/cgroup
```

Never mutate `memory.max` directly in a live production cgroup to dodge OOM without an approved change, because parent allocations, QoS, and orchestrator reconciliation differ.

### 9.5. Memory Pressure Before OOM

Heavy reclaim/pressure can spike latency long before the JVM throws an exception. When PSI is supported, `memory.pressure` tracks task stall times due to memory; pair it with `memory.events.high`, GC pauses, request p99, and node memory pressure.

Do not wait until `oom_kill>0` to alert.

## 10. Java OutOfMemoryError vs. Linux OOM Kill: Must Distinguish

### 10.1. Two Event Classes

**Java OOME:** the JVM detects an allocation failure for a specific pool or limit and throws an exception, such as:

```text
java.lang.OutOfMemoryError: Java heap space
java.lang.OutOfMemoryError: Metaspace
java.lang.OutOfMemoryError: Direct buffer memory
java.lang.OutOfMemoryError: unable to create native thread
```

**Kernel/cgroup OOM kill:** the kernel selects a process and sends a termination signal; the process **does not necessarily** get to write a Java OOME, heap dump, or shutdown hook.

### 10.2. Exit Code 137 Alone Does Not Prove OOM

On Linux, exit code 137 usually reflects termination via `SIGKILL` (128 + 9). Kubernetes may report `Reason: OOMKilled` and exit code 137 on OOM. Yet an operator-issued `kill -9` also yields exit code 137; verify **together** using Pod status, cgroup `oom_kill`, kernel logs, and timeline.

`CrashLoopBackOff` is merely the backoff state after repeated container startup failures, not a root cause.

### 10.3. Quick Triage Table

| Symptom | Evidence source | First action |
|---|---|---|
| `Java heap space` logged, JVM alive or exited per flag | JVM error/GC logs, heap stats | Inspect heap/live set, `-Xmx` |
| `Metaspace` | JVM logs, classloader stats | Check class unloading/redeploys |
| `Direct buffer memory` | Direct memory metrics/NMT | Check NIO/direct buffers, cap |
| `unable to create native thread` | Thread count, pids/stack/native memory | Check `pids.max`, `TasksMax`, RLIMIT |
| `OOMKilled`, no Java OOME | Pod `lastState`, cgroup/kernel events | Review container memory budget/limits |
| Host node OOM affecting multiple Pods | Node events, kernel journal | Review node memory pressure, scheduling |
| RSS climbs while heap used stays flat | NMT, direct buffers, threads, OS | Investigate native/cgroup accounting |

### 10.4. Heap Dump Options Cannot Save Every OOM

`-XX:+HeapDumpOnOutOfMemoryError` writes an HPROF file when the JVM throws a qualifying OOME; `-XX:HeapDumpPath` sets the target path. **Kernel SIGKILL does not guarantee these options execute.**

Heap dumps can be huge, pressure disks, and contain access tokens, passwords, sessions, and PII. Never enable dumps by default onto small container writable layers or shared public volumes without quotas, ACLs/encryption, retention, and incident handling.

### 10.5. Should the Process Restart on OOME?

Many Java OOMEs leave the service unreliable; `-XX:+ExitOnOutOfMemoryError` or crash policies let orchestration restart it, though you must still verify data integrity, active transactions, queue retries, and graceful paths. Auto-restarting **never fixes memory leaks**; capture and analyze evidence when failures repeat.

## 11. Observing JVM and Native Memory with Standard Tools

### 11.1. Basic JVM Metrics

Collect:

```text
jvm_memory_used_bytes{area="heap"}
jvm_memory_used_bytes{area="nonheap"}
jvm_memory_max_bytes
jvm_gc_pause_seconds
jvm_threads_live_threads
process_resident_memory_bytes
container_memory_working_set_bytes / container memory.current
container_memory_failures / cgroup memory.events
```

Exact names depend on Micrometer, Prometheus exporters, Kubernetes/cAdvisor, and versions. `working_set` is a computed metric, not a hard memory limit. Check metric metadata rather than swapping any metric containing "memory" interchangeably.

### 11.2. `jcmd` on a Running JVM

```bash
jcmd <JAVA_PID> VM.flags
jcmd <JAVA_PID> GC.heap_info
jcmd <JAVA_PID> Thread.print -l
```

Attach commands depend on JDK tools, process namespace rights, and security settings. Large thread dumps incur overhead; never poll them every second in production. Verify the exact PID first, and redact JVM flags/env containing secrets.

### 11.3. Native Memory Tracking (NMT)

To track part of HotSpot's native memory, enable at JVM startup:

```text
-XX:NativeMemoryTracking=summary
```

Then inspect:

```bash
jcmd <JAVA_PID> VM.native_memory summary
jcmd <JAVA_PID> VM.native_memory baseline
# After a controlled workload interval:
jcmd <JAVA_PID> VM.native_memory summary.diff
```

NMT adds overhead and does not track every third-party/JNI native allocation or kernel page cache. Never take NMT total as equal to cgroup `memory.current`; always verify scope/coverage.

### 11.4. When a Heap Dump Is Required

```bash
# Run only when authorized, with ample disk, and protect the output:
jcmd <JAVA_PID> GC.heap_dump /secure/dumps/tomcat.hprof
```

Dumping can trigger safepoints/GC pauses and heavy disk I/O, impacting latency. Treat the file as **sensitive data**; never attach it to public tickets or upload it to unapproved analysis tools.

### 11.5. Thread Stacks and Memory Leaks After Redeploys

Repeated Tomcat WAR redeploys can leave behind threads, ClassLoader references, schedulers, JDBC pools, or logging callbacks. If RSS/Metaspace grows per redeploy rather than with traffic, inspect retained old `WebappClassLoader` instances and GC roots. Raising memory limits only delays the crash.

## 12. What Is a File Descriptor and Where Does Tomcat Use FDs?

### 12.1. An FD Is a Linux Process Resource Handle

A file descriptor is an integer referencing a process's open-file description/socket/pipe/etc. Typically:

```text
0 = stdin
1 = stdout
2 = stderr
3... = sockets, files, pipes, epoll, eventfd, jar, ...
```

A Tomcat JVM opens FDs for:

- Connector TCP listening sockets.
- Accepted TCP client connections.
- Outbound DB/Redis/Kafka/HTTP connections.
- Access logs and JULI/app log files.
- Open JAR/resource files, temporary files/uploads.
- Pipes, epoll/eventfd, and monitoring handles.
- SSL/TLS connections (socket FD; TLS buffers are not separate FDs per TLS object).
- Unix domain sockets.

Not every memory buffer, session, or Java object is an FD. Conversely, FD counts can climb even when heap stays small.

### 12.2. Open FD Limits: Soft and Hard

`RLIMIT_NOFILE` typically defines:

- **Soft limit:** threshold currently enforced on the process when opening new FDs.
- **Hard limit:** ceiling up to which the soft limit can be raised within allowed privileges; raising the hard limit normally requires elevated privilege.

If the soft limit is 1024 and Tomcat holds ~1000 FDs, accepting connections or opening logs can fail. Raising Tomcat `maxConnections` to 50000 cannot bypass OS RLIMIT.

### 12.3. One FD ≠ One HTTP Request

With HTTP/1.1 keep-alive, one accepted socket FD can serve many sequential HTTP requests. With HTTP/2, one TCP connection multiplexes many concurrent streams. WebSockets hold one TCP FD for long durations even while idle.

A single browser/user may open multiple sockets, and a proxy may pool upstream sockets across many users. Thus **request count**, **active connection count**, and **FD count** are three separate quantities.

### 12.4. FD Groups in a Tomcat Instance

```mermaid
flowchart TD
    F[Tomcat process open file descriptors] --> A[Inbound Connector sockets]
    F --> B[Outbound DB/HTTP/broker sockets]
    F --> C[JARs, files and upload temp]
    F --> D[Logs and rotation handles]
    F --> E[epoll, pipes, eventfd, monitoring]
    A --> K[HTTP/1.1 keepalive, HTTP/2, WebSocket]
```

If up to 10,000 accepted sockets are open, the process needs **more than 10,000 FDs** to leave room for outbound traffic, logs, internal handles, and spikes.

### 12.5. `TIME_WAIT` Does Not Equal a JVM FD Leak

When a TCP connection closes, the kernel can keep a socket state in `TIME_WAIT`; the process FD may already be released. High `TIME_WAIT` counts signal connection churn or ephemeral port pressure, not directly JVM open FD leaks—do not add `TIME_WAIT` counts directly to JVM open FD counts.


## 13. FD Limits and Related OS Limits

### 13.1. `RLIMIT_NOFILE`: Per-Process

Check the effective limit of the **Tomcat process**:

```bash
cat /proc/<JAVA_PID>/limits
```

Look for:

```text
Max open files    65535    65535    files
```

Illustrative example. Never run `ulimit -n` in an operator terminal and assume the Tomcat service shares that shell's limit; systemd/Docker/container runtimes launch processes with different limits.

### 13.2. `fs.file-max` Differs from `RLIMIT_NOFILE`

- `fs.file-max`: system-wide limit on allocated file handles per Linux semantics.
- `fs.nr_open`: hard ceiling for per-process `RLIMIT_NOFILE`.
- `RLIMIT_NOFILE`: per-process limit.
- `/proc/sys/fs/file-nr`: system-wide file handle accounting.
- `pids.max`: limit on **tasks/threads**, not open FDs.
- `RLIMIT_NPROC`: limit on processes/threads per user semantics, not FDs.

Never run `sysctl -w fs.file-max=...` trying to fix a service capped by `LimitNOFILE=1024`.

### 13.3. `EMFILE` and `ENFILE`

Common Unix errors:

- **EMFILE:** the process reached its per-process maximum number of open files.
- **ENFILE:** the system-wide open file table reached its limit or the kernel cannot allocate handles.
- **EADDRNOTAVAIL/EADDRINUSE:** address/ephemeral port or bind issue; does not mean FD exhaustion.
- **EAGAIN/resource temporarily unavailable:** can stem from process/thread/pids limits or kernel resources; inspect errno and stack/context.

In Java, you often see `java.net.SocketException: Too many open files` or `java.io.FileNotFoundException: ... (Too many open files)`. Inspect stack traces and errno to distinguish FD exhaustion from network proxy issues.

### 13.4. When FDs Run Out, Multiple Features Break

FD exhaustion does not just cause HTTP 502/connection refused: the JVM may fail to open database connections, log files, upload temp files, keystores, or JAR resources. Readiness/metrics endpoints can also stop responding.

Handle it by **reducing new connection pressure, restoring headroom, and identifying the FD owner**, rather than merely bumping the soft limit and ignoring the leak.

## 14. Tomcat Connector Limits and FD Budget

### 14.1. Key Configuration Knobs

Per the Tomcat 11.0.29 HTTP Connector reference:

| Tomcat setting | Doc default | Semantics |
|---|---:|---|
| `maxConnections` | 8192 | Concurrent connections the HTTP endpoint accepts and processes |
| `maxThreads` | 200 | Request-processing threads when using internal pool |
| `acceptCount` | 100 | Desired OS listen backlog when connection limit is reached |
| `minSpareThreads` | 10 | Minimum pool threads in internal pool |
| `keepAliveTimeout` | Matches `connectionTimeout` | Wait time for the next HTTP request on an idle connection |

When a Connector uses a shared Executor, the Connector's `maxThreads` is ignored. The internal NIO connector can hold many idle sockets without blocking a worker thread per socket.

### 14.2. Example FD Budget Table

Suppose an instance has:

| Component | Estimated FDs |
|---|---:|
| Peak accepted HTTP connections | 6,000 |
| Outbound JDBC/HTTP/broker connections | 250 |
| Logs/JARs/files/temp resources | 150 |
| Listen sockets, epoll, pipes, monitoring | 100 |
| Burst/rollback headroom | 1,500 |
| **Hypothetical operational budget** | **8,000** |

With a per-process soft limit of `1024`, this configuration cannot run even though `maxConnections=8192`. The FD limit must exceed the real budget with headroom while staying within node/kernel capacity.

**This is an arithmetic example, not a fixed Tomcat FD rating.** Each accepted TCP connection normally uses one socket FD, yet total FDs cannot be inferred solely from `maxConnections`; measure `/proc/PID/fd`.

### 14.3. Backlog Does Not Rescue FD Exhaustion

`acceptCount` requests an OS listen backlog size, not an infinite queue for deferred sockets. Once `maxConnections`/FD/OS resources saturate, clients face timeouts/refusals; raising backlog may only prolong waits.

### 14.4. Caution with `maxConnections=-1`

With NIO/NIO2, Tomcat accepts `maxConnections=-1` to remove this attribute's connection cap. Without other hard caps from FD limits, RAM, and the LB, a connection flood can destabilize the service. Never uncap it by default just to chase benchmark RPS.

### 14.5. Connection Reuse Cuts Churn but Holds FDs Longer

Keep-alive cuts TCP/TLS handshakes and ephemeral port churn, yet idle connections still consume FDs. Tens of thousands of idle mobile clients holding sockets open for minutes quickly consume slots.

Monitor new connections/s, active/idle sockets, FD usage, p95/5xx, memory, and proxy pool settings together. Never slash `keepAliveTimeout` to 1 second assuming it makes the system faster; that can trigger connection churn and resets.

## 15. Inspecting FDs on the Right Process and Namespace

### 15.1. Checking FD Count

```bash
PID=<JAVA_PID>

# Count entries in the fd directory (requires appropriate permissions):
ls /proc/$PID/fd | wc -l

# Inspect JVM soft/hard nofile limits:
cat /proc/$PID/limits

# Summarize sockets by state in the current network namespace:
ss -s
```

Replace `<JAVA_PID>` with the real PID. In Kubernetes, PIDs seen from the host differ from PIDs inside the container; network namespaces may also differ. Never read counts from the wrong host PID and compare them against Tomcat stats from another container.

### 15.2. Identifying Which FD Type Is Growing

In authorized environments, `lsof -p <JAVA_PID>` helps categorize `TCP`, `REG`, `DIR`, and pipe/socket handles. However:

- Listing tens of thousands of FDs carries heavy overhead.
- Output may expose sensitive paths, IPs, and filenames.
- Sample and filter on staging/canary whenever possible.
- `ls -l /proc/PID/fd` can reveal secret file paths; never post raw output on public tickets.

### 15.3. Outbound Connections Also Consume FDs

If the app opens a fresh HTTP client per request instead of reusing pools, outbound sockets and `TIME_WAIT` climb. If JDBC pools fail to close on redeploy, DB sockets linger.

Inspect:

```text
Inbound TCP sockets on :8080
Outbound established connections to DB/broker
Outbound HTTP connection pool active/idle
WebSocket/SSE concurrent count
Open logs/upload/temp files
FD total and nofile soft limit
```

Do not blame all FD growth on inbound Tomcat `maxConnections`.

### 15.4. FD Leaks Across Multiple Redeploys

An external Tomcat hosting multiple WARs may retain old `WebappClassLoader`s, background threads, logging handlers, or HTTP clients after undeploy. If FD counts grow per redeploy even at constant traffic, inspect resource lifecycles and `ThreadLocal`/JNDI pool ownership; restarting the JVM is only a mitigation.

## 16. Task/Thread Limits: Not FDs, Yet Tied to OOM

### 16.1. `pids.max`

On cgroup v2, `pids.max` caps the number of tasks in the cgroup (processes/threads per kernel semantics); `pids.current` shows usage. If the JVM tries creating a thread at the ceiling, native thread creation fails at the OS layer.

```bash
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.events
```

Do not equate live Java threads one-to-one with kernel tasks; the JVM runs native threads, and the cgroup may include other processes.

### 16.2. systemd `TasksMax`

`TasksMax` maps to the cgroup `pids` controller; it differs from `LimitNOFILE`. Size `TasksMax` for Tomcat workers, GC/JIT threads, schedulers, and startup bursts with headroom.

Raising `maxThreads` from 200 to 500 when `TasksMax=256` or native memory is tight still fails thread creation.

### 16.3. Virtual Threads vs. Native Threads

Java virtual threads do not pin one OS thread per virtual task like platform threads; however, carrier threads, JVM housekeeping, stack chunks/heap allocations, and downstream concurrency pressure still apply. Enabling virtual threads does not make FDs or memory unlimited, nor does it clear JDBC pool queueing.

## 17. systemd: Resource Limits for Tomcat on VMs/Linux

### 17.1. Unit File Settings

A Tomcat process managed by systemd can enforce CPU/memory/FD/task controls. Depending on Linux distro and existing units, use drop-in overrides instead of editing vendor units directly.

**Illustrative fragment** (not a full production service):

```ini
[Service]
User=tomcat
Group=tomcat
WorkingDirectory=/opt/orders

# CPUQuota=200% means up to ~2 CPU cores worth of time.
CPUQuota=200%
CPUWeight=100

# MemoryHigh triggers reclaim/throttling before the hard limit.
MemoryHigh=1700M
MemoryMax=2G

# Open FDs per process and max tasks for the service.
LimitNOFILE=65535
TasksMax=1024

# Never put secrets in unit files.
Environment="JAVA_TOOL_OPTIONS=-Xms512m -Xmx1024m"
ExecStart=/usr/bin/java -jar /opt/orders/orders.jar
Restart=on-failure
RestartSec=5s
```

In practice, `ExecStart` cannot be duplicated in a drop-in without resetting it first; check `systemctl cat` and use `ExecStart=` reset syntax when overriding existing units. Never apply this fragment verbatim to an external Tomcat using `catalina.sh` or multiple WARs without verifying ownership/lifecycle.

### 17.2. `CPUQuota=200%` Does Not Mean 200% of the Whole Host

systemd defines `CPUQuota` percentages **relative to one CPU**: `200%` equals roughly two CPU cores worth of time. On a 16-core host, it is not 200% of all 16 cores.

`CPUWeight` sets relative allocation under contention, not a hard cap. `AllowedCPUs` and parent slice controls can constrain further.

### 17.3. `MemoryHigh` Differs from `MemoryMax`

- `MemoryHigh=1700M`: pressure/reclaim boundary; does not immediately kill.
- `MemoryMax=2G`: hard cgroup memory ceiling per resource-control semantics.
- `LimitNOFILE=65535`: per-process `RLIMIT_NOFILE`.
- `TasksMax=1024`: max tasks in the unit cgroup.

Never raise `MemoryMax` while forgetting node/slice effective ceilings and overall host capacity.

### 17.4. Verifying Effective systemd Config

```bash
systemctl cat orders-tomcat.service
systemctl show orders-tomcat.service \
    -p MainPID -p LimitNOFILE -p MemoryHigh -p MemoryMax -p TasksMax
systemctl status orders-tomcat.service

# With the exact MainPID:
cat /proc/<JAVA_PID>/limits
```

These commands are read-only and do not alter the service. Approved unit edits require `systemctl daemon-reload` and a proper rolling restart; never run them on production outside change windows. Available properties vary by distro/systemd version, so check your running version's docs.

### 17.5. Do Not Use Terminal `ulimit -n` to "Fix" a systemd Unit

Your current shell cannot alter limits of a running JVM. Limits are inherited at process start. To change them, update the proper service/runtime owner and restart with drain/rollback; also check hard limits, `fs.nr_open`, and parent constraints.


## 18. Docker: CPU, Memory, PIDs, and ulimit

### 18.1. Example Lab Container Command

```bash
# Illustrative example: use lab-only images, ports, and environments.
docker run --rm \
  --name orders-tomcat-lab \
  --cpus=2 \
  --memory=2g \
  --pids-limit=1024 \
  --ulimit nofile=65535:65535 \
  -e JAVA_TOOL_OPTIONS="-Xms512m -Xmx1024m" \
  -p 127.0.0.1:8080:8080 \
  registry.example.test/orders-tomcat:lab
```

- `--cpus=2`: limits to ~2 CPUs via the Linux CPU controller.
- `--memory=2g`: hard container memory limit per Docker/runtime/kernel.
- `--pids-limit=1024`: limits tasks/processes per runtime.
- `--ulimit nofile=65535:65535`: sets container soft/hard `RLIMIT_NOFILE`.
- `JAVA_TOOL_OPTIONS`: JVM flags picked up by compliant JVM launchers; never store credentials here.
- `-p 127.0.0.1:8080:8080`: publishes port only on host loopback in the lab.

This is not a production Dockerfile/image. Images may run another process instead of the JVM as PID 1, or run multiple processes; verify the real process. Avoid unpinned `latest` tags when reproducibility is required.

### 18.2. `--memory` Is Not `-Xmx`

With a 2 GiB container and `-Xmx1024m`, roughly 1 GiB remains **on paper** for Metaspace, code cache, thread stacks, direct buffers, kernel charges, page cache, and other processes. Actual headroom must be measured. Pairing `-Xmx2g` with `--memory=2g` leaves virtually no room for native memory.

### 18.3. Docker ulimit and Daemon Defaults

Docker syntax:

```text
--ulimit nofile=<soft>:<hard>
```

If omitted, limits inherit from daemon/default ulimits. Running `ulimit -n` in an interactive shell **outside** the container reveals nothing about Java inside the container.

Inspect:

```bash
docker inspect orders-tomcat-lab
docker stats orders-tomcat-lab
docker exec orders-tomcat-lab sh -c 'cat /proc/1/limits'
```

These read/inspect the running lab container, yet `/proc/1/limits` reflects the JVM only if Java is PID 1. If the entrypoint uses a shell/supervisor, find the Java PID and read that process. `docker inspect` prints metadata/environment that may hold secrets; never share raw output publicly.

### 18.4. CPU Quota and Docker Compose

Docker CLI accepts `--cpu-period`/`--cpu-quota` or `--cpus`. In Compose, field names and support differ across Compose specs, Swarm deploy resources, and CLI versions. Do not assume `deploy.resources.limits` works identically across every Compose engine; check version docs and **inspect container/cgroup limits** after starting.

### 18.5. Docker Memory/Swap Semantics

`--memory-swap` controls combined memory + swap per Docker constraints. Exact effects depend on the flag, host swap, and cgroup support; never say "`--memory-swap=2g` always disables swap" without stating `--memory` and runtime settings.

On a host without swap, `--memory-swap` creates no swap; verify `memory.swap.max`, kernel configs, and runtime metrics.

## 19. Kubernetes: Resources, QoS, and FD Limits

### 19.1. Illustrative Manifest for Tomcat

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-tomcat
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-tomcat
  template:
    metadata:
      labels:
        app: orders-tomcat
    spec:
      containers:
        - name: tomcat
          image: registry.example.test/orders-tomcat:release-123
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "1"
              memory: "1Gi"
            limits:
              cpu: "2"
              memory: "2Gi"
          readinessProbe:
            httpGet:
              path: /orders/_health/ready
              port: 8080
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /orders/_health/live
              port: 8080
            periodSeconds: 10
```

This is an **instructional Deployment fragment**, omitting `securityContext`, Service/Ingress, sidecar requests, topology spread, liveness thresholds, volume/log management, resource policies, and shutdown strategy. `/_health/*` endpoints **must be implemented by the app**, not generated by Tomcat automatically.

### 19.2. Explaining Each Constraint

- `requests.cpu: "1"`: used by scheduler for placement; governs CPU contention weight.
- `limits.cpu: "2"`: cgroup quota equivalent to 2 CPUs.
- `requests.memory: "1Gi"`: affects scheduling and, on cgroup v2, may factor into protection hints.
- `limits.memory: "2Gi"`: hard memory cgroup limit; exceeding can trigger OOM kill.
- `replicas: 3`: three desired Pods; does not guarantee three separate nodes/failure domains.
- `readinessProbe`: governs whether the Pod should accept new Service traffic; not a capacity benchmark.
- `livenessProbe`: detects unhealthy processes per policy; should not restart processes over transient CPU throttling with an overly tight probe timeout.

### 19.3. CPU QoS and Memory QoS Are Not Identical Terms

Kubernetes QoS classes—`Guaranteed`, `Burstable`, `BestEffort`—depend on how CPU and memory requests/limits are set across **every container in the Pod** per specific rules.

In the manifest above, requests differ from limits → Pod is typically `Burstable`. Reaching `Guaranteed` requires matching requests and limits across every container; an unresourced sidecar alters the Pod's QoS class.

**Kubernetes QoS class is not an HTTP QoS metric**; nor does it prevent OOM if application memory usage exceeds the cap.

### 19.4. No Standard `resources.limits.nofile` Field

Standard Kubernetes Pod resource specifications have no `nofile` key like CPU/memory. Soft/hard FD limits for container processes depend on container runtime/CRI/node configuration and launch settings.

Do not write:

```yaml
# WRONG: not a standard Kubernetes-supported resource key.
resources:
  limits:
    nofile: "65535"
```

Instead:

1. Check the Java process limit via `/proc/<JAVA_PID>/limits` inside the Pod.
2. Check container runtime and node ulimit policies managed by the platform team.
3. Configure FD policy at the authorized layer per cluster docs without asking for unnecessary privileged containers.
4. If adjusting image entrypoint/ulimits, verify hard limits and security restrictions; non-root processes cannot arbitrarily raise hard limits.
5. Verify process limits and open FDs after rollout.

### 19.5. Sidecars and Pod Memory

A multi-container Pod may give each container its own memory limit plus Pod-level constraints depending on version/features. Never look at total Pod memory on a dashboard and assume the Tomcat JVM is near its cap if a service-mesh sidecar or log agent consumes the memory.

Collect metrics by **container name**, Pod, and node; verify the exact cgroup holding Java. An OOMKill in a sidecar also breaks traffic even when JVM heap looks healthy.

### 19.6. Inspecting OOMKill Status

```bash
kubectl get pod -n staging -l app=orders-tomcat
kubectl describe pod -n staging <POD_NAME>
kubectl get pod -n staging <POD_NAME> -o yaml
```

Inspect `status.containerStatuses[*].lastState.terminated`, reason/exitCode, and timestamped events. Distinguish `OOMKilled`, `Evicted` (node pressure), and `CrashLoopBackOff`; root causes and fixes differ.

### 19.7. CPU Throttling and Pod Startup/Readiness

If the CPU limit is too tight, Tomcat boots slowly during classloading/JIT/GC; `startupProbe`/`readinessProbe` can fail and trigger restart loops. Fixes include adjusting startup budgets, tuning CPU requests/limits, or trimming init CPU bursts—**not merely raising liveness timeouts to mask an unresponsive Pod**.

### 19.8. Pod Rollouts and Full Memory Budgets

During rolling updates, old and new Pods run simultaneously. Check node scheduling/capacity against `maxSurge`/`maxUnavailable`, image memory, and startup warm-up. A cluster with enough RAM for N steady Pods may fail to host N+1 Pods concurrently during a rollout.

## 20. Comparison Table: systemd vs. Docker vs. Kubernetes

| Requirement | systemd | Docker | Kubernetes |
|---|---|---|---|
| CPU quota | `CPUQuota=200%` | `--cpus=2` | `resources.limits.cpu: "2"` |
| CPU relative weight | `CPUWeight=...` | CPU shares/weight | `requests.cpu` and node/cgroup policy |
| Memory hard limit | `MemoryMax=2G` | `--memory=2g` | `resources.limits.memory: "2Gi"` |
| Memory reclaim boundary | `MemoryHigh=...` | Runtime/OS dependent | Kernel/runtime policy, optional MemoryQoS |
| Open FDs per process | `LimitNOFILE=...` | `--ulimit nofile=...` | Runtime/node/entrypoint process limits |
| Tasks/processes limit | `TasksMax=...` | `--pids-limit=...` | Runtime/node/pid policy |
| CPU/memory usage | `systemctl status/show` + cgroup | `docker stats` + cgroup | Metrics + `kubectl top` + cgroup |
| Effective JVM heap | `jcmd VM.flags` | `jcmd` inside/attach right PID | JVM/JMX/metrics on Java process |
| Production rollout | systemd service drain/restart | image/orchestrator deployment | Deployment rollout/Pod readiness |

Never stop at reading configuration syntax: **same intent ≠ identical runtime behavior**. Kernel, cgroup version, parent slices, node policies, JDK versions, and container runtimes can alter outcomes.

## 21. Observing CPU, Memory, and FDs as One System

### 21.1. Complementary Metric Sources

```mermaid
flowchart TD
    A[Public HTTP SLI: RPS, p95/p99, 5xx] --> D[Incident correlation]
    B[Tomcat JMX: threads, connections, requestCount] --> D
    C[JVM JMX: heap, GC, Metaspace, live threads] --> D
    E[cgroup: cpu.stat, memory.current/events, pids] --> D
    F[OS: /proc/PID/limits, fd, RSS, sockets] --> D
    G[LB/DB/broker: timeouts, pools, retries] --> D
```

Never use `CPU usage` alone to judge HTTP capacity. Determine whether requests are slow due to CPU quota, JVM GC, DB pools, FD/sockets, or proxy timeouts.

### 21.2. Minimum Dashboard

| Group | Metrics | How to read |
|---|---|---|
| HTTP | RPS, 4xx/5xx, p50/p95/p99, in-flight requests | User impact |
| CPU | CPU usage cores, quota, throttled periods/time | Compute budget and contention |
| JVM | Heap used/max, Metaspace, GC pause, live threads | Java memory/GC |
| Container | Memory current/working set/limit, OOM events | Cgroup pressure |
| Native | Process RSS, NMT categories, direct buffers | Outside heap |
| FD | Open FDs/soft limit, sockets by state | Exhaustion headroom |
| Tomcat | `maxConnections`, `connectionCount`, busy threads | Endpoint/Executor pressure |
| Dependencies | JDBC pool waits, outbound timeouts, broker lag | Downstream bottlenecks |
| Orchestration | Pod restarts, OOMKilled, readiness changes | Recovery/flapping |
| Host | Node CPU/memory pressure, disk/I/O, conntrack | Shared bottlenecks |

Metric names/exporters vary by tooling; Tomcat/JVM do not expose all of these in Prometheus out of the box. Verify counter semantics and scrape intervals before authoring alerts.

### 21.3. Useful Headroom Ratios

**FD pressure:**

\[
\mathrm{FD\ usage\ ratio}
=
\frac{\mathrm{open\ FDs}}{\mathrm{soft\ RLIMIT\_NOFILE}}
\]

**Container memory headroom:**

\[
\mathrm{memory\ usage\ ratio}
=
\frac{\mathrm{memory.current}}{\mathrm{memory.max}}
\]

The memory ratio is meaningless if `memory.max=max`; locate the effective parent/Pod limit. The FD ratio shifts if the soft limit changes. Use consistent sampling points rather than hardcoding one cap across all Pods.

### 21.4. Calculating CPU Throttling Ratio

A common directional indicator:

\[
\mathrm{throttled\ period\ ratio}
=
\frac{\Delta \mathrm{nr\_throttled}}{\Delta \mathrm{nr\_periods}}
\]

It expresses the fraction of periods experiencing throttling per kernel semantics; it does **not** state what percentage of CPU time was lost or how many requests failed. View alongside `throttled_usec`, CPU cores, run queue/PSI, HTTP latency, and GC pauses to assess real impact.

### 21.5. Watch Out for CPU % During HPA Autoscaling

A CPU% chart normalized to `request` differs from CPU% normalized to `limit` or one core. Label units and denominators on charts—for example `0.8 cores / 1 CPU request = 80%`, whereas `0.8 cores / 2 CPU limit = 40%`. HPA may scale on requests while throttling depends on limits.

### 21.6. Actionable Alerts

Meaningful alerts:

- Open FDs approaching the soft limit **with an upward trend**.
- `memory.current` near `memory.max`, rising `memory.events.high`/`max`.
- Any `OOMKill` event or abnormal restarts.
- CPU throttling paired with p99/5xx/GC pause regression.
- Tomcat `connectionCount` near `maxConnections` with many idle sockets.
- Live threads/task count approaching `pids` limit.
- Container memory/FD climbing steadily after each redeploy (leak suspect).
- Node pressure/Pod eviction and zero healthy replicas.

Choose thresholds from baselines and error budgets. Never page an operator over one transient `nr_throttled` bump during a healthy burst when HTTP SLIs remain green.

## 22. Controlled Load Testing: Finding Real Limits

### 22.1. Staging Setup

- Match Tomcat/JDK/container runtime/cgroup versions to production where possible.
- Match WAR, JVM flags, session mode, DB pools, and proxy settings.
- Use test accounts/data with zero real financial side effects.
- Enable Tomcat, JVM, OS/cgroup metrics, and public test endpoints.
- Define test duration, load ceiling, abort criteria, and rollback.
- Ensure headroom on shared dependencies.

Never inject CPU/memory/FD exhaustion into production or shared clusters without explicit approval.

### 22.2. Test Matrix

| Scenario | Variable changed | Primary observations |
|---|---|---|
| Baseline | Current resource config | RPS/p95/5xx, CPU/memory/FD |
| Low CPU quota | 0.5 / 1 / 2 CPU in lab | Throttling, GC, tail latency |
| Low memory limit | 1.0 / 1.5 / 2 GiB | Heap/native headroom, OOM events |
| Heap budget | Varying `-Xmx` inside fixed limit | GC frequency, RSS, OOM |
| Low FD soft limit | 1024 vs 8192 lab only | Accept failures, open FD ratio |
| Keep-alive mix | Many idle connections | FD and socket memory pressure |
| WebSocket burst | Many long-lived sockets | FDs, direct buffers, messages |
| Slow DB | Inject downstream latency | Threads/JDBC pool, not just CPU |
| Repeated deploys | 10 stop/start rounds | FD/native/classloader leaks |
| N-1 failover | One Tomcat node removed | Surviving-node resource headroom |

Numbers are hypothetical benchmark inputs, not recommendations to break production.

### 22.3. One Variable Per Round

Never raise `-Xmx`, `MemoryMax`, `LimitNOFILE`, and `maxConnections` simultaneously and declare "fixed". Change one intentional group of variables, hold the load profile constant, record config diffs, and compare before/after metrics.

### 22.4. Pass Criteria

- Zero `OOMKilled`, FD exhaustion, or thread creation failures.
- Target throughput met and p95/p99 within SLO.
- Headroom remains during traffic bursts and single-instance loss.
- `memory.current`, FD count, and threads stabilize after test or return to reasonable levels.
- Logs/Actuator/metrics stay responsive under peak load.
- No duplicate business side effects from retries.
- Limits apply under the right owner and are recorded in release notes.


## 23. Incident Case 1: Host Has Idle CPU Yet API Slows from Throttling

### 23.1. Hypothetical Symptoms

```text
Container CPU request: 500m
Container CPU limit:     1 core
Host CPU usage:          30%
Container CPU usage:     1 core
HTTP p99 latency:        250 ms -> 2300 ms
Tomcat busy threads:     180 / 200
cgroup nr_throttled:     rising rapidly in same measurement window
GC pause wall time:      increasing
```

An idle host does not rule out a container hitting a hard CPU quota. If multiple threads burn CPU concurrently, the cgroup exhausts its quota early in the scheduling period, forcing request processing, JIT, and GC to wait.

### 23.2. Ordered Diagnosis

1. Read `cpu.max` on the **exact cgroup** and manifest CPU limit.
2. Compute deltas of `nr_periods`, `nr_throttled`, `throttled_usec`.
3. Correlate with CPU cores used, request p95/p99, 5xx, and GC pauses.
4. Check whether request threads are burning CPU or waiting on DB/locks.
5. In staging/canary, test raising CPU quota or cutting CPU-intensive work.
6. Measure tail latency, throughput, node contention, and cost before/after.

Never declare throttling the root cause merely because the counter is non-zero; prove correlation and validate with a controlled test.

### 23.3. What If CPU Is Not the Cause?

If CPU usage is only 0.2 cores while JDBC acquisition waits 3 seconds, raising CPU limits from 1 to 4 will not help. Focus instead on downstream tuning, concurrency, timeouts, backpressure, and SQL.

### 23.4. Do Not Recklessly Increase maxThreads

Raising Tomcat `maxThreads` under a tight CPU quota increases runnable queue/GC pressure without adding core-seconds. If the app uses a shared Executor or virtual threads, pool properties behave differently; inspect the effective config.

## 24. Incident Case 2: OOMKilled Before Java Heap Fills

### 24.1. Hypothetical Symptoms

```text
Pod container memory limit: 2 GiB
JVM max heap:              1.5 GiB
Heap used before kill:     1.1 GiB
Metaspace used:            210 MiB
Platform threads:          300
Direct buffers:            growing
Container status:          OOMKilled, exit code 137
Java OOME in logs:         none
```

On a kernel OOM kill, the JVM may never emit a Java OOME or run shutdown hooks. Spare room below `-Xmx` **does not** rule out the cgroup hitting its memory cap.

### 24.2. Investigation Path

1. Check Pod `lastState.terminated` and node events; exit 137 alone is inconclusive.
2. Read the exact `memory.max`, `memory.current`, `memory.events`, and parent cgroup limits.
3. Compare RSS, heap used/committed, Metaspace, direct buffers, and thread count.
4. If NMT was enabled at startup, check `VM.native_memory summary.diff`.
5. Check if the event followed upload bursts, WebSocket surges, deploy warm-up, or repeated redeploys.
6. Adjust heap budget, direct memory/threads, or memory limit via canary while fixing any leak source.
7. Re-test under the same workload and check restarts/OOM events.

### 24.3. Side Effects of Raising Memory Limits

Bumping every Pod from 2Gi to 4Gi across a multi-replica cluster alters scheduling density and rolling-update or N-1 failover headroom. If nodes run low on RAM, Pods can get stuck `Pending` or evicted under node pressure.

Shrinking `-Xmx` too far can also trigger full GC or Java heap OOME; choose heap via live-set baselines and GC/latency benchmarks rather than rigid ratios.

## 25. Incident Case 3: `Too many open files` While Tomcat Has Free Connections

### 25.1. Hypothetical Symptoms

```text
Tomcat maxConnections:       8192
Inbound connections:         900
Open FDs of Java process:   1014
RLIMIT_NOFILE soft:         1024
Proxy 502/refused:           intermittent
Application log:             Too many open files
Outbound JDBC connection:    sometimes fails
```

`maxConnections` is only one piece of FD demand. Outbound DB, logs, JARs, temp files, and poller handles all consume FDs.

### 25.2. Diagnosis and Pressure Relief

1. Verify process PID and `/proc/PID/limits`.
2. Count FDs over time, sampling socket/file/pipe breakdown with bounded overhead.
3. Audit inbound vs. outbound connections, JDBC/HTTP pools, WebSockets, and log handlers.
4. Check whether FD count grows with RPS or with redeploys.
5. Reduce new connection pressure at the proxy or trim idle pools if appropriate.
6. If legitimate load demands more sockets, raise `LimitNOFILE`/container ulimit at the proper owner while checking node headroom.
7. Fix any resource leaks, then re-run load tests.

### 25.3. Closing File Streams Properly

Wrong:

```java
InputStream in = Files.newInputStream(path);
byte[] data = in.readAllBytes();
// BUG: missing in.close(); repeated calls can exhaust FDs.
```

Right:

```java
try (InputStream in = Files.newInputStream(path)) {
    byte[] data = in.readAllBytes();
    // Large files must be streamed in chunks rather than unbounded readAllBytes.
}
```

This illustrates resource lifecycle only, not a secure file download handler. Client-supplied paths still require strict validation and authorization.

### 25.4. `TIME_WAIT` Is Not Automatically a File Descriptor Leak

Closed FDs can leave kernel TCP `TIME_WAIT` entries. High `TIME_WAIT` counts point to churn and port pressure—do not mechanically add them to Java's open FD count.

## 26. Cascade Chain: CPU → Memory → FD

### 26.1. Limits Can Amplify One Another

```mermaid
flowchart TD
    A[CPU throttling] --> B[Request latency rises]
    B --> C[In-flight requests/sockets rise]
    C --> D[FD usage, buffers and queues rise]
    D --> E[Cgroup memory pressure]
    E --> F[GC/reclaim slows requests further]
    F --> B
    E --> G[OOM kill or failed allocations]
```

This shows **one possible failure cascade**, not a mandatory order. Proxy/client retry storms can overload both the app and the DB simultaneously.

### 26.2. Why Raising All Limits Together Is Dangerous

- Giving one Pod more CPU can starve sibling Pods on the node.
- Raising `maxThreads` can push deeper queues onto the JDBC pool.
- Raising `maxConnections` increases FDs and socket memory.
- Raising FD limits allows more open sockets without bounding per-socket memory.
- Raising `-Xmx` shrinks native headroom under the same container memory limit.
- Raising Pod memory limits can leave insufficient headroom for scheduling/rolling updates.

Use metrics to isolate the **primary bottleneck**, canary one targeted variable set, and measure end-to-end impact.

### 26.3. Backpressure Belongs in Capacity Plans

Tomcat/Servlet apps need policies to reject or defer new work under overload rather than accepting unbounded queues:

- Bounded connection/rate limits at ingress and Tomcat.
- Executor/queue settings matching implementation semantics.
- JDBC/HTTP client pool caps and request timeouts.
- Circuit breakers/bulkheads for downstreams.
- Bounded upload/header/body sizes.
- Retry budgets with exponential backoff/jitter.
- Idempotency keys for side-effecting POSTs.
- Draining policies under memory/CPU pressure or deployment.

Never use infinite timeouts to mask backlogs. Under overload, controlled fail-fast beats dragging the entire system into timeouts.


## 27. Safety When Diagnosing and Changing Resource Limits

### 27.1. Reading `/proc`, cgroups, and JMX Under Least Privilege

- Never run Tomcat as root just to raise FD limits.
- Use systemd `User`/`Group`, non-root container UIDs, and tight `securityContext`.
- Do not grant `CAP_SYS_RESOURCE` to all containers if only one service needs different ulimit policy; adjust at the proper service/runtime owner.
- Protect remote JMX, Actuator `env`/`configprops`/`heapdump`, thread dumps, and diagnostic endpoints.
- Never publish `/proc/PID/environ` or process command lines holding credentials.
- Never post raw `lsof`, JFR, or HPROF files externally: they may reveal hostnames, IPs, file paths, tokens, or PII.

### 27.2. Limits Can Affect Neighboring Workloads

A systemd service under a parent slice may share hard CPU/memory caps with sibling services. A Kubernetes node hosts many Pods, so changing one Pod's requests/limits shifts placement, QoS, and scheduler pressure across neighbors.

Before changing anything: assess blast radius, resource owner, change approval, maintenance window, rollback, load tests, and production SLOs. Avoid writing directly to cgroup files of Kubernetes-managed Pods because the orchestrator may reconcile and changes are lost from deployment specs.

### 27.3. Diagnostic Tools Consume Resources Too

- `jcmd GC.heap_dump`: can pause the JVM and write huge files.
- `GC.class_histogram`: can trigger safepoints/GC overhead.
- `JFR`: overhead depends on enabled events/stack depth.
- `NMT`: must be enabled at startup and adds tracking overhead.
- `lsof` on processes with tens of thousands of FDs: can burn CPU/I/O and expose paths.
- Remote JMX: requires auth, TLS, firewalls, and authorization.

Read lightweight metrics first; collect heavy dumps only with a hypothesis and a safe storage/disposal plan.

## 28. Operational Runbook When Tomcat Shows Resource Exhaustion

### 28.1. First Step: Triage by User Impact

1. Record public 5xx, p95/p99, request throughput, and LB status.
2. Determine whether one instance or the whole cluster is affected.
3. Pinpoint the exact node/Pod/process PID and cgroup.
4. Read effective CPU/memory/pids limits and process `nofile` soft/hard limits.
5. Read usage: CPU cores/throttling, `memory.current`/events, JVM heap/GC, process RSS, open FDs.
6. Correlate against deploy timelines, traffic surges, upstream failures, GC, and service restarts.
7. Pick an evidenced hypothesis before editing configs.
8. Remediate under control and re-verify business correctness, p99/5xx, and resource headroom.

### 28.2. Quick Decision Matrix

| Observation | Primary hypothesis | Avoid doing immediately |
|---|---|---|
| Host CPU idle, Pod throttled, p99 rising | Cgroup CPU quota | Only raising `maxThreads` |
| Low CPU usage, high DB pool waits | Slow downstream/JDBC | Blindly raising CPU limit |
| `OOMKilled`, heap not full | Native/cgroup memory | Only raising `-Xmx` |
| `Java heap space`, container has headroom | Heap/live-set/cache growth | Only raising container memory limit |
| `unable to create native thread` | `pids`/tasks/native stack | Only raising FD limit |
| `Too many open files`, FDs near soft max | Process RLIMIT or leak | Only raising `maxConnections` |
| FDs near max due to idle accepted sockets | Keep-alive/connection budget | Extending `keepAliveTimeout` endlessly |
| RSS/Metaspace climbs after redeploys | Retained classloaders/resources | Restarting forever without fixing source |
| `memory.events.high` rising steadily, no OOM yet | Reclaim pressure | Ignoring because Pod is still Ready |
| All Pods slow after limit edits | Placement/QoS/shared node pressure | Disabling liveness everywhere |
| Connector 200 busy threads, DB pool 20 | App blocking/downstream wait | Raising `acceptCount` to "boost RPS" |

### 28.3. Mitigation vs. Root Fix

| Action | When helpful | Limitation |
|---|---|---|
| Raise CPU quota | Throttling proven and node has capacity | Does not fix CPU-hot code |
| Raise container memory | Legitimate footprint needs more | Leaks keep growing |
| Raise `LimitNOFILE`/ulimit | Valid workload needs more FDs | Unfixed file/socket leaks still exhaust it |
| Shed admission/rate | Protects downstreams during spikes | May cap throughput per policy |
| Scale replicas | Bottleneck is per-Pod and dependencies scale | DB/edge may remain SPOFs |
| Rolling restart | Temporary relief for leaked resources | Leak source remains in code |
| Fix ownership/close resources | Retained threads/sockets/streams | Needs redeploy regression tests |
| Rebalance heap/native budgets | OOM from poor heap-vs-native split | Too small a heap raises GC/errors |

### 28.4. When Can an Incident Be Closed?

Never close an incident simply because the JVM restarted and readiness turned green. Require:

- Public HTTP errors/latency returned to baseline over a stable window.
- `OOMKill`, JVM OOME, and FD errors stopped climbing.
- CPU throttling/GC pauses meet target SLOs.
- `memory.current` and open FDs maintain headroom under load.
- No duplicate payment/order/message side effects from retries.
- Actual config is versioned with rollback ready.
- Root-cause action items have owners and re-test plans.

## 29. Practice Exercise: Building a Tomcat Resource Budget

### 29.1. Prompt Data (Hypothetical)

A Tomcat 11 app on Kubernetes runs 3 replicas, serving REST + occasional uploads + 2,000 WebSocket clients, and must survive losing one instance:

```text
Peak cluster RPS:          600
Per-Pod CPU average:      0.8 cores
Per-Pod CPU burst:        1.6 cores
Heap-after-GC:            600 MiB
Java max heap:           1024 MiB
Metaspace:                180 MiB
Direct buffers peak:      160 MiB
Platform threads:         180
Open FDs peak:           3200
HTTP accepted sockets:   2900
Outbound DB/HTTP FDs:     180
```

### 29.2. Questions

1. With a 1-core CPU limit, what is the burst risk?
2. With a 1Gi memory limit and 1024MiB max heap, is there enough room for native memory?
3. With a 1024 `nofile` soft limit, can the process hold 3200 peak FDs?
4. Do 2900 accepted sockets mean 2900 Java worker threads?
5. When one Pod goes down, are the remaining two guaranteed to serve 600 RPS?
6. If FDs climb to 4500 after 10 redeploys, which resource owners do you suspect?
7. If restarting drops RSS, does that mean the leak source is fixed?

### 29.3. Reasoning Guide

- A 1-core CPU quota risks throttling during 1.6-core bursts; measure p99 and node capacity.
- A 1Gi memory limit alongside ~1Gi max heap leaves inadequate room for Metaspace/threads/direct buffers; budget the entire cgroup.
- A 1024 FD limit is below the 3200 peak; raise it via the right owner while preserving headroom.
- NIO idle sockets do not require one dedicated platform thread per connection.
- N-1 load/capacity requires benchmarking rather than linear extrapolation from average CPU.
- Post-redeploy FD growth points to HTTP/JDBC clients, logging handles, threads, stale `WebappClassLoader`s, and lifecycle cleanup.
- Restarting is only a mitigation; fix leaking code/configs and verify across multiple redeploys.

There is no single exact set of numbers without knowing CPU request policies, tail latency, kernel memory charges, native stack sizes, topology, and desired safety margins.

## 30. Production Checklist: CPU, Memory, and File Descriptors

### A. Architecture and Versions

- [ ] Identified Tomcat 11/10, JDK/vendor/version, and NIO/NIO2 Connector.
- [ ] Know whether the process is managed by systemd, Docker, Kubernetes, or another platform.
- [ ] Know whether running embedded standalone JVM or external Tomcat with multiple WARs.
- [ ] Know cgroup v1/v2 and parent slice/container hierarchy.
- [ ] Verified effective limits, not just deployment YAML.
- [ ] Defined traffic mix, p95/p99 SLOs, and failover/N+1 benchmarks.

### B. CPU

- [ ] Distinguished CPU request/weight from CPU quota/limit.
- [ ] Checked `cpu.max` or cgroup v1 equivalents.
- [ ] Tracked CPU throttled periods/time via deltas.
- [ ] Correlated charts for CPU cores, GC pauses, p99, and Tomcat busy threads.
- [ ] Verified HotSpot container awareness/active processors.
- [ ] Avoided raising Tomcat thread pools to mask CPU quota bottlenecks.
- [ ] Aligned HPA and node request/limit policies with autoscaling behavior.
- [ ] Tested burst and N-1 capacity, not just steady state.

### C. Memory

- [ ] Selected `-Xmx` or `MaxRAMPercentage` from measured budgets.
- [ ] Accounted for Heap, Metaspace, code cache, direct buffers, and thread stacks.
- [ ] Monitored process RSS and cgroup `memory.current`/`max`/`events`.
- [ ] Checked both container memory limits and parent memory limits.
- [ ] Distinguished Java OOME from kernel OOMKilled/exit 137.
- [ ] If using NMT, understand its overhead and partial RSS coverage.
- [ ] Secured heap dumps with disk capacity and retention policies.
- [ ] Avoided pushing max heap close to the memory limit without native headroom.
- [ ] Monitored Metaspace/RSS growth across multiple redeploys.
- [ ] Bounded uploads/sockets/queues under memory pressure.

### D. File Descriptors and Threads

- [ ] Verified `RLIMIT_NOFILE` soft/hard on the exact Java PID.
- [ ] Tracked open FDs over time against the limit.
- [ ] Budgeted inbound sockets, outbound clients, files/logs, and headroom.
- [ ] Distinguished `maxConnections`, `maxThreads`, and `acceptCount`.
- [ ] Did not treat idle keep-alive/WebSocket sockets as free.
- [ ] Audited JDBC/HTTP connection pools and resource cleanup.
- [ ] Verified `pids.max` or systemd `TasksMax` against thread counts.
- [ ] Did not confuse `TIME_WAIT` with process open FD counts.
- [ ] Avoided unsupported Kubernetes `resources.limits.nofile`.
- [ ] Avoided tuning host-wide `sysctl` just to fix per-process ulimits.

### E. Operations, Security, and Verification

- [ ] Staging baseline matches JDK/Tomcat/container runtime and traffic mix.
- [ ] Changed one resource setting group per test round.
- [ ] Dashboards combine CPU throttling + memory events + FD ratio.
- [ ] Alerts tie to user impact and resource headroom rather than arbitrary thresholds.
- [ ] Diagnostics follow least privilege and data-handling policies.
- [ ] Tomcat runs non-root; JMX/Actuator are not public.
- [ ] Load tests covered bursts, WebSockets, uploads, redeploys, and N-1 failover.
- [ ] Drain/restart/rollback procedures exist for limit changes.
- [ ] Verified no retry storms or duplicate business operations occur.
- [ ] Re-verified effective limits and public SLOs post-rollout.

## 31. Key Takeaways

1. CPU, memory, and file descriptors are **three distinct limit types**, enforced across JVM, process, cgroup, container runtime, or host layers.
2. **CPU throttling** occurs even on idle hosts when a container exhausts its quota; inspect `cpu.max` and `cpu.stat` deltas.
3. CPU request/weight is not a hard limit. A Pod requesting 1 CPU is not automatically capped at 1 CPU without a corresponding quota.
4. JDK container awareness helps the JVM tune ergonomics to its resource view, without increasing real cgroup limits.
5. `-Xmx` is **maximum heap**, not total RAM of the JVM/container.
6. Container memory includes Metaspace, code cache, thread stacks, direct buffers, native allocations, kernel charges, and caches.
7. `memory.high` induces reclaim/throttling; `memory.max` is the hard boundary risking OOM kills.
8. Java `OutOfMemoryError` and Kubernetes `OOMKilled` differ; exit 137 alone does not prove OOM.
9. Heap dumps generally do not run on kernel SIGKILL; account for pauses, disk, and secrets before enabling dumps.
10. `RLIMIT_NOFILE` is per-process; an operator shell's `ulimit -n` can differ from the service's.
11. Tomcat `maxConnections` **does not raise** `RLIMIT_NOFILE` and omits non-Connector FDs opened by the JVM.
12. NIO idle sockets need no dedicated Java worker thread, yet still consume FDs and memory.
13. `pids.max`/`TasksMax` caps tasks, not FD count; thread creation can fail long before heap fills.
14. systemd uses `CPUQuota`, `MemoryMax`, `LimitNOFILE`; Docker uses `--cpus`, `--memory`, `--ulimit`; Kubernetes `requests/limits` has no standard `nofile` field.
15. Whenever changing resource limits, verify **effective values**, not just config files.
16. Raising every limit simultaneously invites new failure cascades; prove the bottleneck and canary-measure changes.
17. Read FD usage ratio, memory pressure, and CPU throttling alongside HTTP p95/p99/5xx and DB pools.
18. High availability demands N+1 resource capacity, not merely surviving average load.
19. When mitigating with restarts, fix underlying classloader/file/socket leaks to stop recurrence.
20. Sound capacity is a **measurable resource budget** with headroom, actionable alerts, and clear rollbacks.

## 32. Official References

This lesson references official documentation for **Apache Tomcat 11.0.29 (2026-11-09)**, HotSpot JDK 21, Linux cgroup v2, systemd, Docker, and Kubernetes; verified **2026-11-28**. Parameters in this lesson are educational examples for designing and testing limits, not default production settings.

### Apache Tomcat and HotSpot JDK

- [Apache Tomcat 11 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Executor Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/executor.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html)
- [Oracle JDK 21 — The java Command (container flags)](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html)
- [Oracle JDK 21 — jcmd Diagnostic Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html)
- [Oracle JDK 21 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html)

### Linux, systemd, and Docker

- [Linux Kernel — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html)
- [Linux man-pages — getrlimit(2)](https://man7.org/linux/man-pages/man2/getrlimit.2.html)
- [Linux man-pages — proc_pid_limits(5)](https://man7.org/linux/man-pages/man5/proc_pid_limits.5.html)
- [Linux man-pages — file-max and file-nr](https://www.kernel.org/doc/html/latest/admin-guide/sysctl/fs.html)
- [systemd — Resource Control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html)
- [systemd — Execution Environment and LimitNOFILE](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html)
- [Docker — Resource Constraints](https://docs.docker.com/engine/containers/resource_constraints/)
- [Docker — docker container run / --ulimit](https://docs.docker.com/reference/cli/docker/container/run/)

### Kubernetes

- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Kubernetes — Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/)
- [Kubernetes — Assign Memory Resources](https://kubernetes.io/docs/tasks/configure-pod-container/assign-memory-resource/)
- [Kubernetes — Assign CPU Resources](https://kubernetes.io/docs/tasks/configure-pod-container/assign-cpu-resource/)
- [Kubernetes — Pod Lifecycle and Container Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)

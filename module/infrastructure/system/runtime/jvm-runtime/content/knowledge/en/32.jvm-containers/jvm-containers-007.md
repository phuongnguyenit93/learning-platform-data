# Launching Multiple JVMs on the Same Machine and Resource Contention

Every standard invocation of the `java` command creates a separate JVM process. Each process has its own Java heap, garbage collector, JIT compiler, code cache, metaspace, threads, and runtime configuration. However, JVMs on the same machine or inside the same container still share operating system resources: CPU, RAM, page cache, storage devices, network stack, file descriptors, and cgroup limits.

Therefore, launching an additional JVM does more than increase the process count. It can slow down other JVMs due to CPU oversubscription, memory pressure, concurrent GC runs, I/O contention, thread/PID exhaustion, or port conflicts. Inside a container, a common pitfall is that multiple JVMs in the same cgroup often perceive the exact same CPU quota and memory limit. If each JVM sizes its heap or thread pools as though it owns the entire limit exclusively, total resource demand can exceed the budget.

This lesson covers how multiple JVMs coexist on a host/container, how to budget CPU and memory, how to launch each process with isolated configuration, how to identify resource contention, and how to observe each JVM alongside cgroup limits.

## 1. One JVM Corresponds to One Process

### 1.1 Process Boundaries

When running:

```bash
java -jar service-a.jar
```

the operating system creates a process running a JVM. If you also run:

```bash
java -jar service-b.jar
```

there is typically a second JVM process. The two processes have separate virtual address spaces and do not share a Java heap.

Each JVM process generally owns its own:

- Java heap and generations/regions managed by the collector.
- Metaspace and class metadata for loaded classes.
- JIT compiler, compiled code, and code cache.
- GC workers, compiler threads, VM threads, and application threads.
- Runtime state, system properties, class loaders, and static fields.
- GC logs, JFR recordings, and per-JVM configuration.

Two JVMs do not share Java objects merely because they run on the same machine or in the same container. To exchange data, they must use IPC, sockets, files, protocol-managed shared memory, a database, or a messaging system.

### 1.2 What Remains Shared

Processes on the same host still compete for:

| Resource | How Multiple JVMs Affect Each Other |
|---|---|
| CPU/cores | Application threads, JIT, and GC threads are all scheduled across available CPUs. |
| RAM | Heap, native memory, thread stacks, page cache, and other processes all consume physical memory. |
| Disk I/O | Class loading, JAR reads, logs, heap dumps, JFR, and application files can contend for storage devices. |
| Network | Sockets, bandwidth, connection tracking, ephemeral ports, and network namespaces depend on host/container configuration. |
| File descriptors | Each process has its own limit; the system also has an overall limit. |
| Kernel tasks/PIDs | Platform threads and processes consume kernel task resources; the cgroup `pids` controller can cap the combined total. |
| Page cache | JARs, classes, logs, and file mappings may share the kernel page cache. |
| NUMA/cache topology | CPU and memory locality can affect latency when multiple processes run across multiple nodes. |

Process boundaries isolate JVM state, but they do not create a separate physical machine per JVM.

### 1.3 Multiple JVMs in One Container vs. Multiple Containers

Two common deployment patterns:

1. Multiple JVMs running inside one container: processes generally share a single cgroup CPU/memory/pids limit and typically share network namespace, filesystem view, and container lifecycle.
2. One JVM per container: each container can have its own cgroup and network namespace, yet containers still compete for host resources and may share a parent cgroup or node-level quota.

A container is not a full VM. Cgroups limit/account process resources; namespaces isolate certain OS views. JVMs inside the same container remain independent processes, yet container resource limits usually apply to their combined total.

## 2. Launching Multiple JVMs with Separate Configurations

### 2.1 Separating Ports, Logs, and Heap

Two instances of the same application need separate process settings, especially when listening in the same network namespace:

```bash
java \
  -Xms512m -Xmx2g \
  -XX:ActiveProcessorCount=2 \
  -Dserver.port=8081 \
  -Dinstance.name=service-a \
  -Xlog:gc*:file=/var/log/service-a/gc.log:time,uptime,level,tags \
  -jar service.jar
```

The second process can use:

```bash
java \
  -Xms512m -Xmx2g \
  -XX:ActiveProcessorCount=2 \
  -Dserver.port=8082 \
  -Dinstance.name=service-b \
  -Xlog:gc*:file=/var/log/service-b/gc.log:time,uptime,level,tags \
  -jar service.jar
```

This is an illustrative configuration. `ActiveProcessorCount` only adjusts the CPU count the JVM uses for certain ergonomic calculations; it does not reserve two dedicated physical cores for the process and does not replace OS CPU quota/affinity.

Beyond HTTP ports, separate any endpoints and paths that could collide:

- Management/JMX ports and remote management configuration.
- Debug ports if JDWP is enabled.
- Admin/metrics/health endpoints.
- PID files, lock files, and temporary directories.
- Log files, JFR output, and heap dump paths.
- Sockets or IPC files bound exclusively by the application.

If two JVMs write to the same file without coordination, logs can interleave, rotate incorrectly, or overwrite each other. Include instance ID or PID in file paths.

### 2.2 Checking Processes and PIDs

On Linux:

```bash
pgrep -af 'java|service.jar'
ps -eo pid,ppid,nlwp,%cpu,%mem,rss,etime,args --sort=-%cpu
```

`pgrep` finds processes; `ps` gives a snapshot of CPU, RSS, thread count (`nlwp`), and elapsed time. PIDs can change across restarts, so monitoring should tie PIDs to service/instance identity and start time.

For each process, record:

- PID and command line/JVM flags.
- JDK vendor/version.
- Heap limits and CPU ergonomics.
- Container/cgroup ID.
- Listen ports and management ports.
- Dedicated log, JFR, and dump directories.

### 2.3 Never Share Output Paths Across All JVMs

Each JVM needs independent outputs so the right process can be investigated:

```text
/var/log/app-a/gc.log
/var/log/app-b/gc.log
/var/log/app-a/jfr/recording.jfr
/var/log/app-b/jfr/recording.jfr
/var/dumps/app-a/heap-%p.hprof
/var/dumps/app-b/heap-%p.hprof
```

Some options support PID tokens such as `%p`; verify documentation for the exact option/JDK. If no token is available, use per-instance paths. Ensure volumes have sufficient capacity because heap dumps can be very large.

## 3. CPU: Scheduler, Quota, and Oversubscription

### 3.1 Multiple JVMs Sharing CPU

Suppose a host has 8 logical CPUs and runs 4 JVMs. Each JVM can create application threads, GC threads, JIT compiler threads, and VM service threads. Total runnable threads can far exceed 8.

When many runnable threads contend for CPU:

- The scheduler must context-switch more frequently.
- Threads wait longer for CPU slices.
- Cache locality can degrade.
- JIT compilation and GC can compete with request processing for CPU.
- Tail latency rises even without long GC pauses.

JVM count is not the only factor; thread count, CPU-bound fraction, concurrency level, and scheduler policy determine actual pressure.

### 3.2 CPU Quota Differs from CPU Affinity

Two frequently confused mechanisms:

- **CPU quota:** caps the amount of CPU time a cgroup can consume within a period. For example, a quota equivalent to 2 CPUs means all processes in the cgroup combined can consume roughly two CPUs continuously over the quota interval.
- **CPU affinity/cpuset:** restricts which CPUs a process/cgroup is allowed to run on. A cpuset may allow CPUs 2–5, yet quota can still limit total CPU time below that CPU count.

CPU shares/weight is a relative distribution weight under contention; it is not like a hard quota. A container with high weight can still be constrained by quota or a parent cgroup.

### 3.3 Cgroup v2: Inspecting CPU

On Linux using cgroup v2, common files include:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
```

`cpu.max` holds quota and period; `max` in the quota position indicates no quota is set at that level. `cpu.stat` can show usage time and throttling counts. `cpuset.cpus.effective` shows which CPUs are actually allowed per the cgroup hierarchy.

Actual paths may sit deeper in the cgroup tree; check `/proc/self/cgroup` and cgroup mounts before reading. On cgroup v1, files and controllers are mounted separately, such as `cpu.cfs_quota_us`, `cpu.cfs_period_us`, and `cpuset.cpus`.

### 3.4 JVM Container Awareness

Modern HotSpot on Linux can read container/cgroup limits to adjust ergonomics such as heap sizing and available processor count. Container support is enabled by default on many modern JDKs; support history and backports depend on version/vendor.

Check the JDK and container detection logs:

```bash
java -version
java -Xlog:os+container=info -version
```

The Unified Logging tag `os+container` and supported log levels depend on the JDK. On runtimes that do not support this tag, check flags and corresponding documentation.

### 3.5 Multiple JVMs in the Same Cgroup May Each Compute Against the Full Quota

This is a common source of oversubscription. If two JVMs share a container with a 4-CPU quota, both may see a 4-CPU quota. Each JVM may size its thread pools or GC concurrency based on that number. Total active and runnable threads across both processes can far exceed the combined CPU quota.

For example, each JVM uses the common `ForkJoinPool` with parallelism close to available processors. If both see 4 processors, each process can create a pool with parallelism near 3 under typical defaults. Add request threads, GC workers, and compiler threads, and combined concurrency can substantially exceed 4 CPUs.

### 3.6 Using ActiveProcessorCount Intentionally

```bash
java -XX:ActiveProcessorCount=2 -jar service.jar
```

This flag instructs the JVM to use the specified processor count for related ergonomic decisions. It can help constrain pools sized automatically from processor count, but:

- It does not pin the process to two cores.
- It does not create a dedicated quota.
- It does not guarantee all libraries use the same processor count.
- It does not replace parallelism configuration on application-created executors.

When running multiple JVMs in the same cgroup, divide the concurrency budget across processes and configure executors/GC to fit the total quota. When clear isolation is needed, consider placing each JVM in its own cgroup/container with its own quota.

## 4. Memory: Heap Is Not Total Process Memory

### 4.1 Memory Components of One JVM

A JVM consumes multiple kinds of memory:

| Component | Contents |
|---|---|
| Java heap | Objects and arrays managed by GC. |
| Metaspace | Class metadata and class-loader-related metadata. |
| Code cache | JIT-compiled machine code and related metadata. |
| Thread stacks | Native stacks of platform threads; virtual threads store stacks differently yet still require runtime memory. |
| Direct buffers | Off-heap memory, e.g., `ByteBuffer.allocateDirect()`. |
| GC/runtime metadata | Remembered sets, mark bitmaps, region/page metadata, and collector internals. |
| JNI/native libraries | Allocations from native code, C/C++ libraries, and runtimes. |
| Memory-mapped files | JARs, file mappings, and other mapped regions. |

`-Xmx` limits only maximum Java heap. It does not cap total process RSS and does not guarantee the process stays within the container memory limit.

### 4.2 Total Budgeting for Multiple JVMs

An initial estimation model:

```text
Container memory budget
  >= sum(per-JVM heap budget
         + per-JVM native/non-heap budget)
     + charged page cache / kernel overhead
     + safety margin
```

At the host level, you must also account for other processes, OS services, page cache, and other containers' memory. Never set the sum of `-Xmx` values equal to the entire memory limit.

Illustrative example: a container has a 12 GiB memory limit. The operations team reserves 2 GiB for overhead, cache, and margin; the remaining budget is split between two JVMs, giving each JVM roughly a 5 GiB process budget. If each process needs around 2 GiB for native/non-heap, a 3 GiB max heap is a starting point to measure, not a universal configuration for every workload.

```bash
java -Xms1g -Xmx3g -jar service-a.jar
java -Xms1g -Xmx3g -jar service-b.jar
```

Actual RSS/committed memory must be verified, because `-Xmx` does not mean the heap is always resident or fully committed. Conversely, native memory can grow beyond expectations.

### 4.3 The MaxRAMPercentage Pitfall

HotSpot supports RAM percentages for heap ergonomics, such as `-XX:MaxRAMPercentage`. When one JVM runs in its own container, the percentage is calculated against the RAM perceived by the JVM per runtime rules. However, if multiple JVMs share one cgroup, each JVM may see the exact same cgroup memory limit.

For instance, a container has an 8 GiB limit and two JVMs both use `-XX:MaxRAMPercentage=70`. Each JVM may compute a max heap near 70% of that same limit. Theoretical combined max heap can far exceed 8 GiB, before even counting native memory.

With multiple JVMs in the same cgroup, allocate per-process heap using `-Xmx` or choose percentages based on an explicitly divided budget. Do not apply the same large percentage to every JVM and assume the JVMs will share the budget automatically.

### 4.4 Xms and Heap Commitment

`-Xms` affects initial heap and how much heap the JVM may commit early. If `-Xms` is set large for every JVM, multiple processes starting simultaneously can create early memory pressure even while live sets are small. Depending on collector/JDK, committed heap and resident pages are not necessarily equal.

Set `-Xms` according to warm-up/latency goals and container budget. When co-locating multiple instances, do not copy a large heap configuration from a single-process machine to every process without summing totals.

## 5. OOM and Memory Pressure with Multiple JVMs

### 5.1 Two Different Failure Modes

- **Java heap OOM:** one JVM cannot allocate another object in its heap within its limit/mechanism and throws `OutOfMemoryError: Java heap space` or a related error.
- **Container/host OOM kill:** the kernel/cgroup OOM killer can terminate a process when memory charge exceeds the limit, even when Java heaps have not reached `-Xmx`.

If a process is killed, the JVM may not have time to write a heap dump or log a Java exception. Inspect container runtime, kernel logs, and cgroup memory events.

### 5.2 Cgroup v2 Memory Metrics

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
```

- `memory.current`: current memory charge of the cgroup.
- `memory.max`: memory limit at that cgroup; `max` means no limit at that level.
- `memory.events`: event counters such as `high`, `max`, `oom`, and `oom_kill` depending on kernel.

In cgroup v1, common file names are `memory.usage_in_bytes`, `memory.limit_in_bytes`, and `memory.failcnt`. Paths depend on mounts and hierarchy.

### 5.3 RSS, PSS, and Memory Charge

RSS is the resident pages mapped into a process, yet summing RSS across multiple JVMs can double-count shared library pages or file-backed mappings. PSS allocates shared pages proportionally across processes; cgroup memory charge is a different view and can include page cache/kernel memory depending on kernel configuration.

On Linux, you can inspect:

```bash
cat /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
```

Compare each process's RSS/PSS with cgroup `memory.current`. Do not sum RSS and treat it as the exact container memory charge.

### 5.4 Native Memory Tracking

If HotSpot native memory analysis is needed, enable NMT at startup:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Then:

```bash
jcmd <pid> VM.native_memory summary
```

NMT carries overhead and does not track every native allocation from libraries outside the JVM. Use it when investigating, and pair with RSS/PSS, direct buffer metrics, and container memory events.

## 6. Threads, PIDs, and Stack Memory

### 6.1 Each JVM Has Multiple Thread Groups

One JVM process can create:

- Application/platform threads.
- GC worker threads.
- JIT compiler threads.
- VM service threads.
- `ForkJoinPool`/common pool and framework executor threads.
- Native library threads.

When running multiple JVMs, total thread count can climb rapidly. Each platform thread generally maps to an OS thread and requires a native stack/metadata. Large thread counts increase memory, scheduler overhead, and kernel task count.

### 6.2 Cgroup Pids Limit

The cgroup `pids` controller can cap the number of tasks in a cgroup. On cgroup v2:

```bash
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
```

This limit counts both processes and threads as kernel tasks. A JVM can encounter thread creation failures such as `unable to create native thread` even with plenty of free Java heap, if `pids` limits or native/kernel resources run out.

### 6.3 Thread Stack Size

`-Xss` controls stack size for platform threads as supported by the JVM:

```bash
java -Xss512k -jar app.jar
```

Lowering `-Xss` can reduce virtual address reservation/native memory on workloads with many platform threads, though too small a stack can cause `StackOverflowError`. Do not lower it based purely on multiplying thread count × `Xss`; measure thread count, stack behavior, and actual RSS.

Virtual threads do not use a fixed OS thread/stack per virtual thread like platform threads do. However, virtual threads still require heap/runtime memory and use a carrier when mounted. Do not apply platform thread stack math directly to virtual thread counts.

## 7. Disk, Network, and Other Operating System Resources

### 7.1 Disk I/O

Multiple JVMs may simultaneously:

- Read JARs/classes during startup and class loading.
- Write GC logs, application logs, and JFR recordings.
- Write heap dumps during incidents.
- Read configs/certificates or data files.
- Write temporary files and caches.

Starting multiple JVMs concurrently can create a startup I/O burst. A heap dump from one process can increase disk latency for the other processes. Use sufficiently fast/sized volumes, separate log paths, and avoid dumping multiple JVMs simultaneously unless necessary.

### 7.2 Network Ports and Namespaces

Within the same network namespace, two processes cannot bind the same address/port under the same socket conditions. Each instance needs separate ports for HTTP, admin, JMX, metrics, and debugging. In containers with separate network namespaces, the same port number can be used inside each namespace, while host port mappings must still avoid conflicts.

Outbound connections also consume ephemeral ports and kernel state. Multiple JVMs creating excessive short-lived connections can cause ephemeral port pressure, connection tracking pressure, or downstream connection pool exhaustion.

### 7.3 File Descriptors

Each process has its own file descriptor limit (`ulimit -n` on Linux), while the host has a system-wide limit. A JVM opens sockets, log files, JARs, selectors, pipes, and other resources. Running many JVMs together can push total descriptor usage high.

Check:

```bash
ulimit -n
ls /proc/<pid>/fd | wc -l
cat /proc/sys/fs/file-nr
```

If `Too many open files` occurs, identify which process holds the descriptors, check for leaks, and review process/system limits before raising limits.

## 8. Startup Bursts and JIT Warm-Up

### 8.1 Multiple JVMs Starting Together

When multiple JVMs start simultaneously, each process may perform at once:

- Class loading and JAR reading.
- Class initialization and dependency scanning.
- Thread pool and runtime service thread creation.
- GC structure and heap page initialization.
- JIT compilation of hot methods after warm-up.
- Connecting to databases, message brokers, and remote services.
- Running migrations/cache warm-up or health checks.

This generates CPU, memory, disk, and network bursts. If every instance connects downstream at the exact same moment on startup, databases or dependent services can be overwhelmed even when the JVMs themselves are healthy.

### 8.2 JIT Warm-Up Is Per Process

Each JVM has its own profile and code cache. One warm JVM does not automatically give a newly started JVM the same compiled code/profile. When restarting or scaling out multiple instances, each process must warm up against its own workload.

If traffic is immediately distributed evenly across many new instances, latency can spike during warm-up. Consider readiness gates, gradual traffic ramping, and bounded warm-up.

### 8.3 Controlled Startup

- Stagger instance starts rather than launching all at once if host CPU/disk is constrained.
- Use jitter on reconnects/retries to avoid thundering herds.
- Accept traffic only after genuine readiness checks pass.
- Limit concurrency of cache warm-up and connection initialization.
- Monitor CPU, memory, GC, and downstream connection counts during startup.

## 9. Placement and Isolation Design

### 9.1 Multiple JVMs in One Container

This model can be useful when auxiliary processes must share a lifecycle or deployment environment. Keep in mind:

- CPU/memory/pids limits generally apply to all processes combined in the container.
- One process OOMing or burning CPU can affect the remaining processes.
- A container restart terminates all JVMs at once.
- Logging, health checks, signal handling, and child process management become more complex.
- Each JVM may perceive the same quota and size itself too large.

If you must run multiple JVMs inside one container, use a proper process supervisor or init to manage signals, exit codes, restarts, and logs; do not rely on simple shell backgrounding as a full management system.

### 9.2 One JVM Per Container

One JVM per container generally helps:

- Assign clear CPU/memory limits per service/instance.
- Separate network namespaces and port mappings.
- Track resource usage per container.
- Restart/scale/roll out independently.
- Prevent one JVM from exhausting another process's entire quota.

Yet containers still share a host, so node-level CPU/RAM/disk/network remain shared resources. Multiple containers do not replace node-level capacity planning.

### 9.3 When to Use Sub-Cgroups

Inside a container or service manager, processes can be placed into child cgroups to grant separate quotas if the deployment environment supports it and permissions allow. This limits individual JVMs instead of letting all processes contend in one shared cgroup.

Cgroup design must respect parent limits: combined quota/memory of child cgroups cannot exceed the parent budget. Creating child cgroups is the responsibility of the container runtime/orchestrator/system manager, not something a JVM does itself.

## 10. Budgeting Example for Two JVMs

Suppose a container has:

| Item | Illustrative Budget |
|---|---:|
| Memory limit | 12 GiB |
| Margin/cache/kernel/sidecar allowance | 2 GiB |
| JVM A process budget | 5 GiB |
| JVM B process budget | 5 GiB |

Each 5 GiB process budget can be split into a 3 GiB max heap and roughly 2 GiB for non-heap/native in a simple model. Measure in practice because native components vary with thread count, direct buffers, JNI, and collector.

A starting configuration:

```bash
java -Xms1g -Xmx3g -XX:ActiveProcessorCount=2 \
  -Dserver.port=8081 -Dinstance.name=a \
  -Xlog:gc*:file=/logs/a/gc.log:time,uptime,level,tags \
  -jar service.jar

java -Xms1g -Xmx3g -XX:ActiveProcessorCount=2 \
  -Dserver.port=8082 -Dinstance.name=b \
  -Xlog:gc*:file=/logs/b/gc.log:time,uptime,level,tags \
  -jar service.jar
```

Suppose the cgroup CPU quota is equivalent to 4 CPUs. Setting `ActiveProcessorCount=2` on each JVM can help some pools size themselves smaller, yet total CPU remains a shared 4-CPU quota. Measure runnable threads, throttling, and throughput; if each JVM runs a CPU-bound workload, separate quotas or one JVM/container each may be needed.

This example illustrates how to divide a budget, not a universal configuration formula.

## 11. Observing Individual JVMs and Cgroups

### 11.1 Identifying the Right PID

```bash
pgrep -af java
jcmd -l
```

Always run diagnostic commands against the right PID. On hosts with multiple JVMs, picking the wrong PID can cause you to inspect GC logs, thread dumps, or heap info from the wrong instance.

### 11.2 Heap and JVM Flags

```bash
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
jcmd <pid> VM.info
```

These commands provide flags and heap/runtime snapshots. Collect separately for each PID to compare heap usage, collectors, and configurations.

### 11.3 Threads and CPU

```bash
jcmd <pid> Thread.print -l
ps -p <pid> -o pid,nlwp,%cpu,%mem,rss,etime,args
top -H -p <pid>
```

Thread dumps show stacks/states; `nlwp` shows thread count; `top -H` shows per-thread CPU. Cross-reference with cgroup `cpu.stat` to detect throttling.

### 11.4 Per-Process JFR

```bash
jcmd <pid> JFR.start name=instance-a settings=profile duration=60s filename=/logs/a/a.jfr
```

Repeat with a distinct PID and file for instance B. JFR helps compare CPU samples, allocation, GC, thread states, and lock contention for each JVM.

### 11.5 Native Memory

If NMT is enabled at startup:

```bash
jcmd <pid> VM.native_memory summary
```

NMT assists in breaking down HotSpot native memory categories. Combine it with `/proc/<pid>/smaps_rollup`, RSS/PSS, and cgroup memory metrics to understand the whole process/container.

### 11.6 Process-Level and Cgroup-Level Observation Table

| Scope | Metric/Tool | Question |
|---|---|---|
| JVM process | `GC.heap_info`, GC log | How are this process's heap and collector behaving? |
| JVM process | `VM.flags`, `VM.info` | Which configuration/JDK is the process running with? |
| JVM process | Thread dump, `nlwp`, JFR | Which threads are running/waiting and where is CPU spent? |
| OS process | RSS/PSS, `/proc/<pid>` | How much resident/shared memory does the process occupy? |
| Cgroup | `cpu.stat`, `cpu.max` | Is the combined cgroup experiencing CPU throttling? |
| Cgroup | `memory.current`, `memory.events` | Is total memory charge near limit or OOM? |
| Cgroup | `pids.current`, `pids.max` | Are combined processes/threads nearing the task limit? |

## 12. Resource Contention Investigation Workflow

1. List all JVM processes, PIDs, JDK versions, and their containers/cgroups.
2. Record `-Xms`, `-Xmx`, percentage flags, `ActiveProcessorCount`, collector, and thread-related flags for each JVM.
3. Measure per-process/per-thread CPU and check cgroup quota/throttling.
4. Measure heap used/committed, RSS/PSS, native memory, and container memory charge.
5. Check thread counts, stack sizes, `pids` controller, and thread creation errors.
6. Check disk I/O, log volume, heap dump/JFR activity, and page cache pressure.
7. Check listen ports, ephemeral port usage, file descriptors, and downstream connection pools.
8. Correlate startup/restart/GC/JIT warm-up timing across processes.
9. Change one factor at a time: heap budget, CPU quota, processor count, executor concurrency, or placement.
10. Compare throughput, p95/p99 latency, GC pauses, GC CPU, RSS, and throttling after the change.

## 13. Common Failure Modes

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Multiple JVMs slow down together | CPU oversubscription or cgroup throttling. | `ps`, `top -H`, `cpu.stat`, JFR. |
| Container OOM even though individual heaps are not full | Combined heap/native/RSS exceeds memory limit. | `memory.current`, `memory.events`, RSS/PSS, NMT. |
| `unable to create native thread` | `pids` limit, OS thread limit, native memory, or stack reservation. | `pids.current`/`max`, `ulimit -u`, `ulimit -s`, thread count. |
| One JVM consumes most of the CPU | GC/JIT/application hot loop or oversized executor. | JFR, CPU profile, `top -H`. |
| Slow JIT warm-up after scale-out | Each process must load classes and compile code on its own. | Startup timeline, compilation events, CPU/disk. |
| Bind exception at startup | Two processes using the same port in the same network namespace. | `ss -ltnp`, command line, and port configuration. |
| Logs/JFR overwritten | Multiple processes using the same output path. | Check startup config and instance-specific paths. |
| Disk latency rises during restarts | Multiple processes concurrently reading JARs/writing logs/dumps. | `iostat`, disk metrics, and startup schedule. |
| Downstream overloaded after scale-out | Each JVM opens its own pool/connections, combined total exceeds capacity. | DB pools, remote connections, rate and queue metrics. |

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Each JVM has its own heap so they do not affect one another. | Heaps are separate, yet CPU, physical RAM, disk, network, and cgroup limits are shared. |
| `-Xmx` is the process memory limit. | `-Xmx` caps only Java heap; native/non-heap can drive RSS higher. |
| Two JVMs in one container automatically split CPU quota between them. | The same cgroup generally shares one combined quota; JVMs do not divide quota per process. |
| `MaxRAMPercentage=70` is safe for every JVM. | Each JVM may calculate the percentage against the same container limit, oversubscribing combined heap. |
| `ActiveProcessorCount=2` reserves two dedicated cores. | It only affects certain ergonomics; CPU scheduler/quota are still managed by the OS. |
| CPU shares are a hard CPU limit. | Shares/weight are relative weights; quota and cpuset have different semantics. |
| Summing RSS of JVMs equals exact container memory. | Shared pages can be double-counted; cgroup charge/PSS answer different questions. |
| Virtual threads consume no resources. | They still need heap/runtime memory, carriers, CPU while running, and downstream resources. |
| Separate containers mean no host contention. | Containers still share node CPU, RAM, disk, and network. |
| Starting multiple JVMs simultaneously only costs CPU for a few seconds. | It also creates disk/network bursts, connection storms, JIT warm-up, and memory pressure. |

## 15. Principles for Operating Multiple JVMs

- Document CPU, heap, native memory, thread/PID, and file descriptor budgets per process.
- Set maximum heap from the overall budget, not independently from the container limit each JVM perceives.
- Identify cgroup placement and actual CPU quota; avoid letting multiple JVMs size pools against the full shared quota.
- Use `ActiveProcessorCount` and executor parallelism as sizing signals, not as isolation.
- Separate ports, logs, JFR, heap dumps, PID files, and temporary directories per instance.
- Use startup staggering, readiness gating, and jitter to reduce thundering herds.
- Cap database/remote connections and concurrency to match downstream capacity.
- Monitor process metrics alongside cgroup/host metrics.
- Prefer one JVM per container when independent resource isolation, lifecycle, and scaling are needed; if running multiple JVMs in one container, manage them with an appropriate supervisor/init.
- Re-verify budgets after increasing instance counts, changing JDKs, enabling agents, or altering GC/executor configuration.

## 16. Key Takeaways

- Each standard `java` invocation creates a JVM process with its own heap, GC, JIT, and runtime state.
- JVMs on the same host/container still share CPU, physical RAM, disk, network, kernel tasks, page cache, and OS limits.
- Multiple JVMs in the same cgroup typically see the same combined CPU/memory quota; each JVM may size itself too large if budgets are not divided.
- CPU quota, CPU shares/weight, and cpuset are distinct mechanisms; `ActiveProcessorCount` does not reserve cores or replace quota.
- `-Xmx` limits only the Java heap; account for metaspace, code cache, thread stacks, direct buffers, GC metadata, JNI/native memory, and safety margin.
- `MaxRAMPercentage` can cause oversubscription when multiple JVMs compute against the same container memory limit.
- Cgroup v2 provides `cpu.max`, `cpu.stat`, `memory.current`, `memory.max`, `memory.events`, `pids.current`, and `pids.max` to inspect combined limits.
- Thread counts and stack/native memory can exhaust `pids` or native resources before the heap fills.
- Multiple JVMs starting together create class loading, JIT warm-up, GC initialization, disk I/O, and downstream connection bursts.
- Use PID-specific GC log/JFR/dump paths and distinct ports to prevent collisions and investigate the exact process.
- One JVM per container clarifies resource allocation, yet containers still compete for host resources.
- Investigations must combine process-level metrics, cgroup metrics, GC/JFR/thread data, and application/downstream metrics.

When operating multiple JVMs on the same machine, budget at the host/cgroup level first and then allocate per process. Next, configure separate heap, CPU ergonomics, executors, ports, and output paths for each JVM. Finally, measure both processes and cgroups to detect cases where a single JVM sees the full quota while multiple JVMs are consuming it concurrently. This approach prevents oversubscription and clearly distinguishes an issue internal to one JVM from machine- or container-level resource contention.

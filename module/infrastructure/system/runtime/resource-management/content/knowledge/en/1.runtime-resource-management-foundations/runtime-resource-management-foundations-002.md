# Distinguishing JVM, Process, OS, and Container Resources

## Why Distinguish Resource Layers?

A Java application running inside a container is simultaneously governed by the JVM, the operating system process, the kernel, and the container's resource-limiting mechanisms. These layers are interrelated, yet they do not measure the same scope. For example, heap memory is only a subset of process memory; process memory is only a subset of container memory usage; and the container continues to share the host machine with other workloads.

Looking at a single metric makes misdiagnosis easy. The heap may still have plenty of free space while the container is close to hitting its memory limit. The JVM may report more available CPUs than the container is actually allowed to use. An application might not allocate any extra Java objects yet still exhaust file descriptors by opening too many sockets.

In runtime resource management, it is essential to clarify **which layer a resource belongs to, who allocates it, who reclaims it, where limits are enforced, and what scope an observed metric actually measures**. This perspective helps set appropriate heap, thread pool, connection pool, and buffer limits while pinpointing the true root cause when an application experiences bottlenecks or leaks.

## 1. The Layered Hierarchy

The resource layers can be visualized in the following diagram:

```mermaid
flowchart TB
    HOST[Host machine and OS kernel]
    CG[Cgroup / container: accounting and limit scope]
    PROC[JVM process with a PID]
    JVM[JVM runtime]
    HEAP[Java heap]
    NONHEAP[Metaspace and code cache]
    DIRECT[Direct buffers and native memory]
    THREAD[Platform threads, virtual threads, and stacks]
    OSRES[File descriptors, sockets, mappings, and process resources]
    OTHER[Other processes in the container]

    HOST --> CG
    CG --> PROC
    CG --> OTHER
    PROC --> JVM
    PROC --> OSRES
    JVM --> HEAP
    JVM --> NONHEAP
    JVM --> DIRECT
    JVM --> THREAD
```

This diagram illustrates conceptual relationships; not every container runs only one process, nor is every memory region managed by the JVM. A single container can run multiple processes. A single JVM process uses both JVM-managed memory regions and resources allocated by native libraries and the operating system.

| Layer | Management scope | Resource examples | Questions to answer |
|---|---|---|---|
| JVM | Runtime and Java components within one JVM | Heap, GC, metaspace, code cache, buffer pools, threads | How much heap is the JVM using? Is GC frequent? Are there too many threads? |
| Process | A running program identified by a PID in the OS | Address space, RSS, CPU time, process threads, file descriptors, sockets | How much physical RAM is the process occupying? How many threads and files are open? |
| Operating System | The kernel and all workloads on the host | CPU, RAM, page cache, scheduler, file system, sockets, user limits | Does the host still have spare resources? Which workloads are contending? |
| Container | Isolated process group typically constrained by cgroups | CPU quota, memory limit, PID limit, I/O limit | How much budget remains before the container hits throttling or OOM? |

A container is not a virtual machine with its own kernel. On Linux, containers typically rely on **namespaces** to isolate views of processes, networking, mounts, and other resources, and **cgroups** to track and enforce resource usage limits. Containers on the same host still share the kernel and underlying hardware.

## 2. Resources at the JVM Layer

The JVM manages the lifecycle of many resources used to execute Java code. Some are directly managed by the garbage collector (GC), while others reside outside the heap or are allocated through the operating system.

### 2.1. Java Heap

The heap is the memory area used to store most objects and arrays created by a Java application. The GC tracks reachable objects and reclaims memory that can be reused. Common heap concepts include:

- **Used**: amount of heap currently occupied at the time of measurement.
- **Committed**: amount of heap the JVM has committed from the operating system for use.
- **Max**: the maximum heap limit configured for the JVM.

The `-Xms` and `-Xmx` flags configure initial and maximum heap size, respectively. High heap usage can stem from increased traffic, unintended object references, unbounded caches, or overly long-lived data structures. GC can reclaim unreferenced objects, but it cannot resolve a cache that keeps objects alive.

Example of quickly reading heap values in Java:

```java
Runtime runtime = Runtime.getRuntime();

long heapMax = runtime.maxMemory();
long heapCommitted = runtime.totalMemory();
long heapFreeInCommitted = runtime.freeMemory();
long heapUsedApprox = heapCommitted - heapFreeInCommitted;

System.out.printf("Heap used: %d MiB%n", heapUsedApprox / 1024 / 1024);
System.out.printf("Heap committed: %d MiB%n", heapCommitted / 1024 / 1024);
System.out.printf("Heap max: %d MiB%n", heapMax / 1024 / 1024);
```

These values describe the JVM heap, not the total RAM of the process or container. Nor do they replace GC metrics and time-series charts.

### 2.2. Non-Heap and Off-Heap Memory

The term **non-heap** in JVM memory management APIs does not mean all memory outside the heap. Non-heap typically includes areas such as:

- **Metaspace**: metadata of loaded classes. Dynamic class loading or retaining class loaders longer than needed can cause this region to grow.
- **Compressed class space**: space related to class metadata when compressed class pointers are enabled.
- **Code cache**: machine code generated by the JIT compiler to speed up execution.
- **Other internal JVM memory**: structures supporting GC, compilers, and the runtime.

In addition, there are native or off-heap memory areas, such as:

- Direct buffers created via `ByteBuffer.allocateDirect()`.
- Memory allocated by JNI or native libraries.
- Files mapped into the address space via memory mapping.
- Memory used by certain I/O, TLS, compression, or third-party library components.

These areas have different allocation and reclamation mechanisms. Direct buffers can be tracked through `BufferPoolMXBean`; reclamation is often tied to object lifetimes and JVM cleanup mechanisms, so you should not assume memory is returned immediately when a Java variable goes out of scope. For JNI or native libraries, the application may have to call explicit deallocation functions.

### 2.3. Threads and Stacks

A thread is the application's unit of execution. With **platform threads**, mainstream JVMs map Java threads to threads scheduled by the operating system. Each thread carries management overhead and its own stack; `-Xss` affects the stack size for platform threads. Creating too many threads can increase native memory consumption, process thread count, and scheduler pressure.

**Virtual threads** (available since Java 21) are scheduled by the JVM in user space and can exist in much larger numbers than platform threads. Many virtual threads can take turns executing on a pool of carrier threads. Therefore, you should not multiply virtual thread count by `-Xss` to estimate memory the way you do for platform threads; you still need to monitor carrier threads, blocked tasks, and the resources held by each task.

Threads also indirectly hold other resources: in-flight requests, buffers, database connections, locks, or data stored in `ThreadLocal`. An unbounded thread pool can simultaneously drive up thread count, active request count, and required connections.

### 2.4. Resources Used by the JVM Outside the Heap

The JVM and Java applications also use file descriptors, sockets, pooled connections, and I/O buffers. These resources are typically allocated or managed by the operating system. The JVM provides APIs to use them, but that does not mean the GC will automatically release every resource in a timely manner.

For example, `InputStream`, `Socket`, `FileChannel`, or JDBC `Connection` must be closed according to their lifecycle. For resources implementing `AutoCloseable`, prefer `try-with-resources`:

```java
var path = java.nio.file.Path.of("input.txt");
try (var input = java.nio.file.Files.newInputStream(path)) {
    // Read and process data while the resource remains open.
}
```

Connection pools and thread pools need maximum sizes, bounded queues, and timeouts. Simply spawning more workers or connections under load can turn one bottleneck into several others.

## 3. Resources at the Process Layer

A process is a running entity managed by the operating system. A running JVM typically corresponds to one process with a PID. From the OS perspective, the process encompasses the entire JVM execution, native libraries, threads, and memory regions mapped into the process.

### 3.1. Address Space, RSS, and Heap Memory

OS tools commonly display several distinct memory metrics:

- **Virtual size (VSZ/VIRT)**: total virtual address space the process has mapped or reserved. A reserved region does not necessarily occupy an equivalent amount of physical RAM.
- **Resident Set Size (RSS)**: the amount of process memory pages currently resident in physical RAM. RSS can include heap, native regions, stacks, libraries, and mapped file pages.
- **Heap used**: the volume of live objects in the Java heap from the JVM's perspective.

Consequently, RSS is usually larger than heap used. Nor can total system memory be computed by simply summing RSS across processes, because processes can share memory pages. When analyzing containers, consult cgroup metrics rather than adding up RSS values and treating the sum as exact memory usage.

A useful cross-check table:

| Observation | Possibilities to investigate |
|---|---|
| Heap used rises alongside RSS | Long-lived objects, cache growth, higher traffic or payload volume |
| Heap is stable while RSS rises | Direct buffers, metaspace, thread stacks, JNI/native allocations, memory mappings, or allocator fragmentation |
| JVM RSS is low while container memory is high | Sidecar or auxiliary processes, page cache, or shared memory within the same cgroup |
| VSZ climbs sharply while RSS does not | Memory regions reserved or mapped without many resident pages |

### 3.2. CPU, Threads, and File Descriptors

A process has its own CPU time, thread count, and set of file descriptors. Process CPU usage reflects the CPU time consumed by the process's threads over the measurement interval. This figure alone does not indicate whether the process is being throttled by a container or contending for CPU with other workloads.

A file descriptor is an integer handle a process uses to reference files, sockets, pipes, and certain I/O resources. An open network socket typically occupies one file descriptor. When an application fails to close streams or sockets, the descriptor count can climb until it hits the process or system limit, causing errors when opening files, creating sockets, or accepting new connections.

On Linux, a process's file descriptor limit is typically governed by `RLIMIT_NOFILE`, which can be inspected with `ulimit -n` in the shell launching the application or via appropriate admin tools. This limit is distinct from the cgroup process/thread count limit.

## 4. Resources at the OS Layer

The kernel manages hardware resources and provides mechanisms for processes to use them:

- **CPU and scheduler**: distributes execution time across runnable threads.
- **Virtual memory and physical RAM**: maps pages, reclaims pages, handles page faults, and coordinates OOM handling.
- **Page cache**: keeps file data in RAM to accelerate access. Cached pages can be reclaimed when needed, yet they may still be charged against a cgroup's memory usage.
- **File system and block I/O**: manages files, storage devices, and I/O queues.
- **Network stack**: manages sockets, network buffers, routing tables, and related resources.
- **Process/user limits**: such as file descriptor limits, process counts, or address space limits.

Host-level metrics reflect the overall health of the host machine. Plenty of free RAM on the host does not guarantee a container has spare RAM, as the container may have already reached `memory.max`. Likewise, overall host CPU may be idle while a specific container is hitting its own CPU quota.

During investigations, confirm whether a metric comes from the host or the process. For example, `free` describes host memory; `ps` describes a process; cgroup metrics describe a constrained group of processes. These three measurements answer three different questions.

## 5. Resources at the Container Layer

A container groups one or more processes into an isolated scope. On Linux, cgroups allow the kernel to track and enforce limits for that scope. Common limits cover CPU, memory, process/thread counts, and I/O. Cgroup paths and metric layouts can differ between cgroup v1, cgroup v2, and specific runtime environments.

### 5.1. CPU Limits

CPU requests and CPU limits in Kubernetes have distinct meanings:

- **Request** is the amount of CPU the scheduler uses when placing a Pod onto a node and serves as the basis for CPU sharing weights in certain contention scenarios.
- **Limit** is the maximum CPU a container is allowed to consume over a time period. When hitting its quota, the process can be throttled even if the node still has idle CPU.

Throttling increases request completion time and latency. An application may show many runnable threads, CPU usage capped at the limit, and flat throughput even as worker count grows. Expanding the thread pool in this situation usually increases contention and queuing.

Modern JVMs support container awareness, though exact behavior depends on JDK version, vendor, JVM flags, and runtime configuration. `Runtime.getRuntime().availableProcessors()` is useful to see how many processors the JVM detects; always cross-check it against actual CPU requests/limits and throttling metrics.

### 5.2. Memory Limits

A container's memory limit applies at the cgroup scope. It covers not only the Java heap, but may also include anonymous memory, page cache, shared memory, and usage by other processes inside the same cgroup, depending on kernel accounting and configuration.

For this reason, setting `-Xmx` equal to the container memory limit is risky. Beyond the heap, the JVM requires space for metaspace, code cache, stacks, GC structures, direct buffers, and native allocations. Inside the container there may also be agents or helper processes; a Pod may also run sidecars in separate containers whose usage must be accounted for in Pod-level metrics. When total usage exceeds the limit, the kernel may trigger a cgroup OOM event and terminate the container; Kubernetes may report a status such as `OOMKilled`.

When budgeting memory, reserve headroom for off-heap components and load spikes. There is no fixed heap percentage suitable for every application: the ratio depends on thread count, direct buffer usage, native libraries, workload patterns, GC choice, and container limits.

### 5.3. Process/Thread and I/O Limits

Cgroups can cap the number of processes and threads created within the group. On Linux, native threads also consume kernel resources and typically count toward the cgroup PID limit. An application creating too many platform threads can hit thread-creation errors even when heap space remains.

I/O can also be throttled or contended. An application may have spare CPU and heap yet remain slow due to storage latency, IOPS/bandwidth limits, network congestion, or an exhausted connection pool. Evaluating runtime resources therefore requires inspecting CPU, memory, threads, file descriptors, sockets, connection pools, and buffers together.

## 6. Correlating Metrics Across Layers

| Question | JVM metrics | Process/OS metrics | Container metrics |
|---|---|---|---|
| How much memory is Java using? | Heap used/committed/max, GC | RSS, VSZ, mappings, native memory | Memory current/working set vs. memory limit |
| Is off-heap memory growing? | Metaspace, code cache, `BufferPoolMXBean`, NMT if enabled | RSS, thread stacks, mappings, native allocations | Cgroup memory and OOM events |
| Are there too many threads? | `ThreadMXBean`, platform/virtual thread counts | PID thread count, thread states | PID/thread count and cgroup limits |
| Is CPU bottlenecked? | JFR, per-thread CPU time, GC activity | CPU time, runnable threads, scheduler | CPU quota, throttling, and CPU usage |
| Are connections/files leaking? | Pooled connection counts, app metrics | FD count, sockets, TCP states | Related PID/FD limits and container network metrics |
| Is I/O slow? | Wait times for DB, HTTP, files; queue depth | I/O wait, socket and disk stats | I/O throttling or storage resource limits |

It is vital to align measurements to the same timestamp. Comparing heap at 10:00 with RSS at 10:10 can lead to wrong conclusions if load or GC occurred between those two points.

## 7. Observing Each Layer

No single tool provides complete visibility across all resources. Combine JVM metrics, process metrics, and container metrics.

### 7.1. From the JVM

- Use `MemoryMXBean` to observe heap and non-heap regions.
- Use `BufferPoolMXBean` to track buffer pools, including direct buffers on supported JVMs.
- Use `ThreadMXBean` to inspect thread counts and per-thread CPU details.
- Monitor GC pauses, allocation rate, post-GC heap usage, and class loading.
- Use Java Flight Recorder (JFR) when analyzing CPU, allocations, lock contention, threads, and I/O events.
- Native Memory Tracking (NMT) can be enabled at JVM startup via `-XX:NativeMemoryTracking=summary` or `detail`, then inspected with `jcmd <pid> VM.native_memory summary` to view native memory tracked by NMT. NMT incurs overhead and does not cover every allocation made by third-party native libraries.

Quick inspection commands:

```bash
jcmd <pid> GC.heap_info
jcmd <pid> VM.native_memory summary
jstat -gcutil <pid> 1000
```

NMT commands provide useful output only if NMT was enabled at JVM startup. `jcmd` access also requires appropriate user permissions and runtime environment configuration.

### 7.2. From the Process and OS

On Linux, the following commands inspect process information:

```bash
ps -o pid,ppid,rss,vsz,nlwp,pcpu,comm -p <pid>
cat /proc/<pid>/status
ls /proc/<pid>/fd | wc -l
```

`rss` reports the process's resident memory; `nlwp` typically shows the thread count; `/proc/<pid>/status` exposes details such as `VmRSS` and `Threads`. Listing `/proc/<pid>/fd` counts open file descriptors. Tools like `lsof -p <pid>` or `ss` can investigate files and sockets in greater detail if installed and permitted.

These commands inspect processes on the host or within the namespace visible to the caller. When executed inside a container, PIDs and filesystem views may differ from the host.

### 7.3. From the Container/Cgroup

With cgroup v2 on Linux, the following files typically provide useful telemetry when cgroups are mounted at `/sys/fs/cgroup`:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
```

`memory.current` shows current cgroup memory usage; `memory.max` shows the limit, where `max` indicates no limit is set at that file. `cpu.max` shows quota and period; `cpu.stat` contains throttling-related counters. `pids.current` and `pids.max` show the current and maximum PID counts.

In Kubernetes, `kubectl top pod` or `kubectl top pod --containers` displays Pod-level or per-container usage if Metrics Server is available. `kubectl describe pod` and Pod events help check limits, restart states, and causes such as `OOMKilled`. The cgroup commands above are examples for cgroup v2; verify the node's mount paths and cgroup version before automating collection.

## 8. Diagnostic Example: Container OOM When Heap Is Not Full

Suppose a Java service runs in a container with a 1 GiB memory limit. Dashboards show heap used well below `-Xmx`, yet the container gets `OOMKilled`.

Do not immediately assume heap metrics are wrong. Check in order:

1. **Confirm scope and timing**: gather `memory.current`, `memory.max`, and OOM events for that exact container at the time of the incident. Verify whether auxiliary processes or sidecars share the measurement scope.
2. **Compare heap against RSS**: if heap is low while JVM RSS is high, the gap may lie in metaspace, code cache, direct buffers, thread stacks, JNI/native allocations, or memory mappings.
3. **Inspect threads and buffers**: check platform thread count, `-Xss` setting, direct buffer count, connection pool usage, and queues retaining requests.
4. **Inspect native memory**: if NMT is enabled, examine JVM native memory breakdown. Combine JFR, buffer pool metrics, and OS tools to isolate the source.
5. **Re-budget memory**: compare `-Xmx` against the container memory limit while reserving capacity for non-heap, native, stacks, page cache, auxiliary processes, and headroom. Adjust the heap limit or bound any uncontrollably growing resource.

For example, a container with a 1 GiB limit and `-Xmx` set to 900 MiB leaves only roughly 124 MiB nominally for everything else. That is usually too little headroom for a real-world JVM. Proper sizing must be determined through measurements under representative load, not just subtracting configuration numbers.

## 9. Diagnostic Example: Host Has Spare CPU Yet Application Is Slow

A service shows CPU usage hitting its limit while `cpu.stat` reports rising throttling. The host still has idle CPU, but the container is constrained by its quota so runnable threads must wait for scheduling turns.

In this case, compare CPU limit, throttling, queue depth, request processing time, and worker count. Increasing the thread pool while the CPU quota stays fixed can increase thread contention without improving throughput. Remediation options include reducing per-request CPU work, tuning parallelism, improving algorithms, or adjusting the CPU limit after assessing node capacity and deployment requirements.

## 10. Lifecycle Management and Limit Principles

Separating resource layers properly ensures controls are placed where they take effect:

| Resource | Application/JVM control | OS/container control |
|---|---|---|
| Heap | `-Xms`, `-Xmx`, optimizing data structures and object lifetimes | Memory limit must accommodate the entire process and shared usage |
| Direct/off-heap | Bound buffers, manage lifecycles, release native allocations via proper API | Monitor RSS and cgroup memory; reserve off-heap headroom |
| Thread | Bounded thread pools, bounded queues, timeouts, backpressure | Monitor thread/PID limits and CPU quota |
| File/socket | `try-with-resources`, timely closing, connection limits | `RLIMIT_NOFILE`, system limits, and socket metrics |
| Connection pool | Max size, acquisition timeout, idle/lifetime timeouts | CPU, network, target service connection limits |
| Buffer/cache | Max size, eviction, TTL, and backpressure policies | Memory limit and memory pressure monitoring |

Practical guidelines:

1. **Bound where allocation occurs**: thread pools, connection pools, queues, caches, and buffers must have maximums aligned with the container budget.
2. **Reclaim by proper owner**: close sockets/files/connections; release native memory via API; drop unneeded references so GC can reclaim objects.
3. **Set timeouts and backpressure**: do not let requests wait indefinitely in queues or hold connections unnecessarily.
4. **Leave headroom**: never dedicate the entire memory limit to the heap; account for non-heap, native, stacks, auxiliary processes, and load spikes.
5. **Measure across layers**: combine JVM metrics with RSS, cgroup memory, CPU throttling, thread/PID counts, and I/O to pinpoint root causes.
6. **Verify in the real deployment environment**: confirm JDK container awareness, effective CPU/memory limits, cgroup version, and how the platform collects metrics.

## 11. Common Misconceptions

- **"Free heap space means the container has free RAM."** False: heap is only part of JVM memory; the container also counts native regions, other processes, and certain caches/shared memory.
- **"RSS equals heap."** False: RSS measures resident pages of a process, including many off-heap regions.
- **"A container is a single process."** Not necessarily: a container can run multiple processes, and a Kubernetes Pod can contain multiple containers.
- **"If the host has spare CPU, the container cannot be CPU-bottlenecked."** False: a container can hit its quota and be throttled before the host runs out of CPU.
- **"GC will close files and sockets."** False: GC manages Java objects; OS resources must be closed per API contracts and application lifecycle.
- **"Adding threads always increases throughput."** False: threads consume resources and can worsen CPU, memory, connection, or downstream dependency contention.
- **"CPU request is the maximum CPU allowed."** False: request guides scheduling and resource sharing; limit is the usage cap enforced on the container.

## Conclusion

The JVM manages the runtime and heap; the process is the scope to which the OS assigns CPU, address space, threads, and file descriptors; the kernel manages machine-wide hardware resources; and the container groups processes into an isolated scope with limits on CPU, memory, PIDs, or I/O. These layers are connected, but their measurements cannot substitute for one another.

When operating Java applications, always place every metric in its exact scope, manage resource lifecycles at the point of allocation, and correlate JVM metrics with process, OS, and container telemetry. This provides the foundation for setting appropriate load limits, timeouts, pools, and buffers while accurately distinguishing heap pressure, native memory growth, thread exhaustion, file/socket leaks, CPU throttling, and container OOM.

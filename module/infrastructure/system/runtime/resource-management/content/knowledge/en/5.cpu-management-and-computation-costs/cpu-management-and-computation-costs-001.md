# CPU Cores, Logical Processors, and Actual Processing Capacity

In the **RUNTIME_RESOURCE_MANAGEMENT** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeout, and load-limiting lifecycles; and monitor JVM/container metrics to resolve bottlenecks or leaks. To properly configure concurrency, size thread pools, and evaluate runtime capacity, you must understand how many CPU cores and logical processors a machine has and how much compute capacity the application is actually permitted to use.

Specifications like "8 cores, 16 threads" frequently appear in server or developer machine configurations, but they do not mean the application always has capacity equivalent to 16 independent CPUs. A logical processor is the scheduling unit seen by the operating system; multiple logical processors may share execution resources of the same physical core. Inside a container or virtual machine, the visible CPU count may also differ from the CPU allocated by quota, affinity, or platform policy. Actual processing capacity must ultimately be measured with real workloads.

## 1. Distinguishing Socket, Physical Core, and Logical Processor

CPU topology can be viewed at several levels:

- **CPU package/socket:** the physical CPU chip installed on the motherboard. A server may have one or more packages.
- **Physical core:** the hardware unit inside a package containing instruction execution components. A package contains multiple physical cores.
- **Logical processor:** a hardware thread that the operating system can schedule. A physical core supporting SMT can expose multiple logical processors.
- **vCPU:** a virtual CPU presented by the hypervisor to a virtual machine. A vCPU is a scheduling unit at the VM layer; actual capacity still depends on physical CPUs and host contention levels.

For example, a machine with 1 package, 8 physical cores, and 2-way SMT can expose 16 logical processors. The operating system can schedule up to 16 software threads across the 16 logical processors simultaneously, but those 16 threads do not have 16 independent physical cores.

| Concept | What the OS sees | Hardware resource | Sizing implication |
|---|---|---|---|
| Package/socket | A CPU package or CPU node | Physical CPU chip | Important for topology, NUMA, and interconnect bandwidth |
| Physical core | One or more logical processors depending on SMT | Physical execution core | Closer to the count of independent compute units than logical processors |
| Logical processor | One schedulable CPU | One hardware thread on a core | The number of CPUs the scheduler can dispatch work across; not equivalent to a full core |
| vCPU | Logical CPU presented by a hypervisor | Execution time allocated by the host | May be shared or overcommitted on the host |

Operating system tools sometimes use the word "CPU" to mean a logical processor. Therefore, when reading dashboards or configurations, verify the metric definition rather than inferring from the display name.

## 2. SMT/Hyper-Threading and Logical Processor Limits

**Simultaneous multithreading (SMT)** allows a single physical core to maintain the state of multiple hardware threads. On some Intel processors, this technology is commonly called Hyper-Threading. The operating system sees these hardware threads as separate logical processors.

SMT helps utilize idle execution units when one thread stalls waiting for data, instruction dependencies, or does not fully consume the core's resources. When two hardware threads on the same core can use different parts of its resources at the same time, overall throughput can increase.

However, hardware threads on the same core share a subset of resources such as execution units, caches, and internal bandwidth. If two threads contend for the same contested resource, per-thread performance can drop. Therefore:

- 2 logical processors on the same core are not equivalent to 2 physical cores.
- SMT can improve overall throughput, but the gain depends on the workload and CPU architecture.
- A compute-bound workload heavily using the same types of operations may benefit less than a workload with frequent stalls.
- Benchmarks should be run with SMT enabled/disabled or with appropriate affinity if operational decisions depend on SMT gains.

There is no fixed factor such as "each logical processor equals 0.5 core" that applies to all CPUs. The capacity of a sibling thread depends on microarchitecture, clock speed, instruction mix, cache, and contention levels.

Some modern CPUs also feature heterogeneous core types, such as performance cores and efficiency cores. Two logical processors are both counted by the operating system as one logical CPU, yet they do not necessarily have the same single-core throughput. Thus, the logical processor count is important topology information, while benchmarking reveals actual capacity on a specific workload.

## 3. Core Count Alone Does Not Determine Compute Capacity

Two machines with 8 physical cores each can still process workloads very differently. Processing capacity depends on at least the following factors:

### Microarchitecture and Clock Speed

CPUs of different generations can execute different numbers of useful instructions per cycle. A higher clock speed does not automatically mean higher throughput because each instruction has different cost, latency, and parallelism. Turbo/boost can raise clocks when thermal and power headroom allow, but when all cores stay busy for long periods, sustained clocks may be lower than short-term boost levels.

### Operation Types and Instruction Mix

Integer arithmetic, floating point, vector/SIMD, encryption, compression, hashing, and branch-heavy tasks have different characteristics. A CPU may have strong vector instructions that the application cannot utilize if libraries, compilers, or data layouts are unsuitable.

### Cache and Memory

A workload may be limited by cache misses or RAM bandwidth rather than operation count. When multiple cores access large datasets, memory bandwidth or access latency can become the bottleneck. Adding threads when memory bandwidth is already saturated typically does not increase throughput proportionally.

### Branches, Locks, and Synchronization

Branch mispredictions, lock contention, atomic operations, and false sharing can cause the CPU to spend cycles without producing useful work. If multiple threads contend for the same lock, adding logical processors may only increase wait time and context-switch overhead.

### I/O, Scheduler, and Runtime Overhead

Threads waiting on disk, network, database, or locks do not consume CPU continuously. Garbage collection, JIT compilation, safepoints, context switches, and background tasks also consume CPU. Consequently, high CPU usage is not always business work; low CPU usage also does not prove the application has spare serving capacity if requests are waiting on I/O or a pool.

### Thermals, Power, and Host Sharing

Thermal throttling, power limits, firmware, hypervisor scheduling, and other workloads on the same host can reduce actual capacity compared to benchmarking on an idle machine.

## 4. CPU Affinity, cpuset, and NUMA

### CPU Affinity

CPU affinity restricts which logical processors a process or thread is allowed to run on. Affinity can help keep threads close to data/caches or avoid certain cores, but it can also reduce the scheduler's ability to distribute load if the CPU set is too narrow.

On Linux, `taskset` can inspect or set affinity:

```bash
# Inspect process affinity
taskset -pc <PID>

# Run a command on logical CPUs 0-3
taskset -c 0-3 java -jar service.jar
```

Affinity defines the set of allowed CPUs; it does not grant extra CPU time. If a process has a quota of 1 CPU but is allowed to run on 8 logical processors, total CPU time is still capped by the quota.

### cpuset in Containers

`cpuset` restricts a container or process to a specific set of CPUs. For example, a container might only be permitted to run on logical CPUs 2-5. This differs from quota: cpuset determines **where it runs**, whereas quota determines **how much CPU time can be consumed within a period**.

### NUMA

Multi-socket or multi-memory-node servers may use **Non-Uniform Memory Access (NUMA)** architecture. Each NUMA node has a group of CPUs and local memory; accessing memory on another node typically incurs higher latency or interconnect cost than accessing local memory.

An application with many threads whose data resides primarily on another NUMA node can lose capacity due to remote memory access. CPU affinity, memory policies, and heap/worker placement can affect performance. Do not pin threads or memory mechanically; measure on the actual topology.

On Linux, you can inspect the topology:

```bash
lscpu
numactl --hardware
```

`lscpu` typically displays sockets, cores, threads, and NUMA nodes. Inside a container, the output may reflect the host topology or the exposed topology subset; cross-check against the actual cpuset and quota.

## 5. CPU in Virtual Machines and Containers

An application does not necessarily get to use all CPUs visible to the host operating system. Distinguish three common limits:

1. **CPU quota:** limits the total CPU time a cgroup can consume within a period.
2. **CPU weight/shares:** relative weight when multiple cgroups compete for CPU; this is typically a fair-sharing mechanism rather than an independent hard cap.
3. **CPU set/affinity:** the set of logical processors on which the process/container is allowed to run.

In Linux cgroup v2, the `cpu.max` file has the format `quota period` in microseconds. If quota is `150000` and period is `100000`, the maximum average CPU capacity corresponds to:

\[
CPU_{quota} = \frac{150000}{100000} = 1.5\ \text{CPU}
\]

The value `max 100000` indicates no hard quota is set at this layer. For example, 1.5 CPUs means the cgroup can consume a total of roughly 1.5 CPU-seconds per second under the quota mechanism. This is capacity measured in CPU time, not a dedicated fixed physical core.

If cpuset allows running on 4 logical processors while the quota is 1.5 CPUs, threads can run in parallel across multiple CPUs for part of the period and then get throttled once the CPU time budget is exhausted. If cpuset only allows 1 CPU, a 1.5 CPU quota does not grant concurrent execution across 1.5 cores; cpuset still limits where execution can occur.

### Reading cgroup v2 Limits

In a cgroup v2 environment, you can inspect:

```bash
# Quota and period
cat /sys/fs/cgroup/cpu.max

# Effective CPUs allowed
cat /sys/fs/cgroup/cpuset.cpus.effective

# CPU time and throttling counts
cat /sys/fs/cgroup/cpu.stat
```

Paths may differ if the container uses a cgroup namespace or a different mount layout. On cgroup v1, quota, period, and cpuset reside in files under their respective controllers, such as `cpu.cfs_quota_us`, `cpu.cfs_period_us`, and `cpuset.cpus`.

In `cpu.stat`, common fields in cgroup v2 include:

- `usage_usec`: total CPU time consumed.
- `nr_periods`: number of quota periods elapsed.
- `nr_throttled`: number of periods in which throttling occurred.
- `throttled_usec`: total throttled duration recorded by the cgroup counter.

If `nr_throttled` and `throttled_usec` increase steadily while latency rises, the application may be hitting its CPU quota. Read metrics by rate of increase over a time window, not just cumulative counter totals.

### Container Configuration Examples

A container configured with `--cpus=1.5` has a CPU time limit equivalent to roughly 1.5 CPUs. If only `--cpuset-cpus="2-5"` is set, the container is restricted to running on those four logical CPUs but is not necessarily capped at 1.5 CPUs of CPU time. If both are set, the application must obey both the quota and the cpuset.

In Kubernetes, `resources.limits.cpu` is typically translated into CPU quota; `resources.requests.cpu` is used for scheduling and may map to CPU weight/shares at runtime. A CPU request is not always a hard cap. Distinguish requests, limits, and cpusets configured by node/runtime policies.

## 6. Logical Processors Seen by the JVM

The JVM needs to know the available CPU count to select certain defaults and runtime optimizations. In Java, this can be queried via:

```java
int processors = Runtime.getRuntime().availableProcessors();
System.out.println("Available processors: " + processors);
```

`availableProcessors()` returns the number of processors the JVM considers available. It is useful as a reference for sizing, but it is not a measure of processing capacity and does not guarantee each processor is an independent physical core.

Modern JVMs are container-aware, though the result still depends on JDK version, JVM options, cgroup version, quota/cpuset, and deployment configuration. Some older versions or configurations may see the host CPU count rather than the container's actual limit. Verify by comparing:

- `Runtime.getRuntime().availableProcessors()` inside the application process itself.
- The container's actual CPU quota and cpuset.
- Host/VM topology and logical processor count.
- CPU usage, throttling, and throughput under load testing.

Some JDKs support `-XX:ActiveProcessorCount=N` to override the processor count the JVM uses for internal sizing. This is an explicit configuration; use it only when you understand how the JVM detects CPUs and have measured the impact on GC, JIT, `ForkJoinPool`, or frameworks. Overriding the processor count does not increase CPU quota or create additional hardware capacity.

Do not use `availableProcessors()` as proof that the application can process that exact number of requests concurrently. Requests may wait on I/O, hold connections, or use CPU for only a small fraction of their lifecycle. Sizing must be based on workload characteristics and operational metrics.

## 7. CPU-Bound vs. I/O-Bound: Same Thread Count, Different CPU Demand

### CPU-Bound Workloads

**CPU-bound** tasks spend most of their time executing instructions on the CPU, such as data compression, encryption, image processing, numerical computation, or heavy parsing. Once enough workers exist to keep the CPU busy, adding threads usually does not increase throughput proportionally; it can increase context switching, cache contention, and synchronization overhead.

A reasonable starting point for a CPU-bound worker pool is usually close to the effective CPU count allocated to the process/container, followed by benchmarking to tune. If SMT provides a benefit, the optimal worker count may be higher than the physical core count; if the workload contends on caches or execution units, the optimal worker count may be lower than the logical processor count.

### I/O-Bound Workloads

**I/O-bound** tasks typically spend significant time waiting on databases, networks, files, or external services. While waiting, a thread may consume no CPU. Consequently, concurrent threads can beneficially exceed the effective CPU count, but only within the limits of connection pools, memory, downstream services, and latency.

Unbounded thread growth remains dangerous: each platform thread typically requires stack and metadata; many threads increase scheduler overhead, contention, and the number of concurrent requests holding resources. For I/O-heavy workloads, consider asynchronous I/O, reactive pipelines, or virtual threads, though these models do not increase CPU or database capacity. Concurrency must still be bounded at finite resources.

### Separating Pools by Work Type

A common design separates the CPU-bound pool from the blocking I/O pool. When an I/O task becomes slow, it does not exhaust workers dedicated to computation. Separate pools need bounded queues and concurrency limits for backpressure to take effect.

Example configuration of a CPU-bound executor in Java:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

int cpuWorkers = Runtime.getRuntime().availableProcessors();
int queueCapacity = 500;
ExecutorService cpuPool = new ThreadPoolExecutor(
    cpuWorkers,
    cpuWorkers,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(queueCapacity),
    new ThreadPoolExecutor.AbortPolicy()
);
```

This is only an illustrative starting point. A bounded queue lets the system reject or throttle when producers outpace workers; `RejectedExecutionException` must be handled according to the application's load policy. In production, account for CPU quota, worker counts of other pools, GC/JIT, background workloads, queue capacity, and shutdown handling. `availableProcessors()` may be a logical processor count, not the physical core count or benchmarked capacity.

## 8. Measuring CPU Demand and Estimating Throughput

A practical way to connect CPU to service capacity is measuring **CPU time per completed unit of work**.

Let:

- \(C\) be the CPU time consumed during the measurement interval, in CPU-seconds.
- \(N\) be the number of units of work completed successfully in the same interval.
- \(D = C/N\) be the average CPU demand per unit of work, in CPU-seconds/work unit.
- \(K\) be the effective CPU capacity available to the application, in equivalent CPUs.

When the workload is steady and CPU is the primary bottleneck, theoretical throughput can be estimated as:

\[
X_{max} \approx \frac{K}{D}
\]

For example, if a request consumes an average of 3 ms of CPU time and the container has a 1.5 CPU quota:

\[
X_{max} \approx \frac{1.5\ \text{CPU-seconds/second}}
{0.003\ \text{CPU-seconds/request}} = 500\ \text{requests/second}
\]

This is a theoretical ceiling assuming all CPU time can go to that request with no other overhead or contention. Production capacity must be lower to preserve headroom for GC, JIT, background tasks, bursts, and variance in CPU demand. If requests also depend on databases or networks, actual throughput may be much lower.

Measuring CPU demand must use the same scope and workload type. Do not divide total host CPU time by one service's request count if the host runs unrelated workloads. Measure CPU time at the process/container level or use appropriate profiling/tracing.

## 9. Parallel Efficiency and Amdahl's Law

Adding cores only accelerates the portion of work that can run in parallel. If a portion of work must execute sequentially, that portion limits overall speedup.

Amdahl's law describes ideal speedup:

\[
S(N) = \frac{1}{(1-P) + \frac{P}{N}}
\]

Where \(P\) is the parallelizable fraction of the work and \(N\) is the number of equivalent execution processors in the ideal model.

If 80% of the work can run in parallel and 20% must run sequentially, scaling from 1 to 8 processors yields:

\[
S(8) = \frac{1}{0.2 + \frac{0.8}{8}} \approx 3.33
\]

Increasing processors 8-fold yields an ideal speedup of only about 3.33x. Actual speedup is typically lower due to synchronization, inter-thread communication, memory bandwidth, cache coherence, scheduling, and overhead that grows with worker count.

Therefore, when throughput fails to scale despite adding threads, look for sequential sections, lock contention, queues, memory stalls, or constrained dependencies before continuing to increase worker counts.

## 10. Measuring CPU Capacity in Runtime Environments

Do not rely on a single metric. Combine topology, CPU time, utilization, throttling, throughput, latency, and profiling to determine effective capacity.

### Tools for Observing Topology and Load

On Linux:

```bash
# CPU topology: sockets, cores, threads, NUMA
lscpu

# Logical CPUs available in current environment (depends on tool version)
nproc

# Process CPU usage and threads
top -H -p <PID>

# CPU statistics over time
mpstat -P ALL 1

# Process affinity
taskset -pc <PID>
```

`lscpu` generally describes the topology exposed by the kernel; inside a container, do not assume it equals the quota-allocated CPU time. `nproc` is a quick indicator, though its handling of cgroups/affinity depends on coreutils version. Read `cpu.max`, `cpuset.cpus.effective`, and `cpu.stat` directly when confirming container limits.

### CPU Utilization and CPU Time

CPU utilization is the proportion of time CPUs are busy during a measurement window. A process can exceed 100% in some tools' display formats because it runs simultaneously across multiple logical processors. Another dashboard may normalize 100% to the container's total quota. Always check the denominator:

- Percentage of one logical processor.
- Percentage of the entire host.
- Number of core-equivalents in use.
- Percentage relative to the container's CPU limit.

CPU time is the actual amount of CPU execution time consumed. If a process uses the equivalent of 1 CPU for 10 seconds, it consumes roughly 10 CPU-seconds. With a 2 CPU container quota, consuming an average of 1 CPU over the same interval corresponds to roughly 50% of the quota.

### Detecting CPU Throttling

If a container is quota-limited, the scheduler can pause the cgroup once it exhausts its budget for the period. Indicators include rising `nr_throttled` and `throttled_usec`, flat throughput despite adding threads, and elevated latency during peak hours or bursts.

Dashboard CPU utilization may not always appear pinned at 100% even when throttling occurs; aggregation windows and metric normalization can obscure the signal. Compare CPU usage against quota, throttling counters, and latency over the same timeframe.

### Profiling and Identifying CPU Hotspots

When CPU is high, a profiler identifies which code consumes CPU. Java Flight Recorder (JFR), async-profiler, and comparable profiling tools reveal hot methods, allocations, lock contention, and call paths. Running a sampling profiler over a representative period usually has much lower overhead than instrumenting every method in production.

A flame graph may show CPU concentrated in serialization, regex, JSON parsing, cryptography, GC, or a specific loop. Distinguish CPU time from wall-clock time: a method with high wall-clock time may be waiting on I/O, while CPU samples concentrate in a different method.

## 11. Benchmarking Workflow to Determine Actual Capacity

CPU benchmarks must reflect realistic workloads and run in environments configured similarly to production.

1. **Identify work type:** CPU-bound or I/O-bound; read/write ratio; payload size; hot/cold data; cache hit rate; number of dependencies.
2. **Record the environment:** CPU model, physical cores, logical processors, SMT, NUMA, RAM, JDK, container CPU request/limit, quota, cpuset, and JVM flags.
3. **Warm up the JVM:** run long enough for the JIT to compile frequently executed paths and for caches to stabilize; do not treat the first few seconds as the sole baseline.
4. **Step up load:** vary concurrency or arrival rate in controlled steps, holding each step long enough to observe throughput, p95/p99, CPU usage, and throttling.
5. **Break down costs:** measure CPU time/request, wall-clock latency, GC/JIT, locks, and dependencies; determine whether CPU is actually the bottleneck.
6. **Repeat:** run multiple iterations under comparable conditions, avoiding background processes or unusual host contention; report median and variance.
7. **Run sustained load:** soak test to uncover thermal throttling, power limits, memory pressure, and performance degradation over time.

When comparing two configurations, keep workload, data, JDK, container limits, and measurement methodology identical. Do not compare runs on an idle host against runs inside a quota-constrained or host-contended container without stating the conditions.

## 12. Real-World Scenario: 16 Logical Processors, but the Container Only Has 2 CPUs

A server has 8 physical cores and 2-way SMT, so the host OS shows 16 logical processors. A Java application runs inside a container allocated a 2 CPU quota and a cpuset permitting 4 logical processors. `Runtime.getRuntime().availableProcessors()` may return different values depending on JDK and container-awareness settings; the operations team must verify the value inside the live process.

As load increases, the team observes:

- Container CPU time approaches 2 CPU-seconds per second.
- `nr_throttled` climbs steadily in `cpu.stat`.
- Throughput stays nearly flat despite increasing the worker pool from 2 to 8.
- p99 latency increases and task queues accumulate.
- Host CPU still shows many idle logical processors.

These signs indicate the container is hitting its 2 CPU quota. Idle CPUs on the host do not automatically allow the container to use more, because quota is a separate boundary. Adding workers merely causes more threads to compete for the same CPU budget and can increase queueing, context switching, or lock contention.

Reasonable investigation steps:

1. Verify `cpu.max`, `cpuset.cpus.effective`, and `availableProcessors()` inside the JVM.
2. Determine CPU demand/request from CPU time and successfully completed requests.
3. Use JFR or a profiler to locate hot methods, allocations, and lock contention.
4. Check GC, JIT, background tasks, and other pools sharing the quota.
5. Benchmark across different concurrency levels to find the optimal throughput point and the p99 level meeting SLOs.
6. If the workload needs more capacity, consider raising the CPU limit or replica count after confirming downstream dependencies have headroom.

If profiling shows most CPU goes to JSON serialization, reducing data copies, tuning the serializer, or changing payload format may help. If CPU goes primarily to GC due to excessive allocation, optimizing allocations and object lifetimes can increase throughput without immediately raising the quota.

## 13. Key Takeaways

- Physical cores are hardware execution units; logical processors are OS-schedulable hardware threads.
- SMT increases the logical processor count on a core but does not create an additional full physical core; gains depend on the workload.
- Actual capacity also depends on microarchitecture, sustained clock speed, instruction mix, caches, memory bandwidth, locks, NUMA, thermals, and host contention.
- Containers are governed by quota, CPU weight, and cpuset/affinity; quota caps CPU time, while cpuset restricts where execution runs.
- `Runtime.availableProcessors()` is information the JVM uses for sizing, not a benchmark and not a guarantee of core-equivalent throughput.
- CPU-bound pools typically start near the effective CPU count and are tuned by benchmarking; I/O-bound workloads may require higher concurrency, bounded by downstream services and memory.
- Measuring CPU time per unit of work estimates theoretical throughput; leave headroom for GC, JIT, background tasks, and load variance.
- Combine topology, quota, throttling, utilization, latency, throughput, and profiling to pinpoint bottlenecks.

Understanding CPU cores and logical processors accurately helps align concurrency limits with runtime capacity. Combining actual container CPU limits with benchmarking and profiling avoids sizing on nominal CPU counts, reduces contention, and enables more reliable throughput forecasting.

# Impact of CPU Limits, System Load, and Memory Locality

A program can spawn many threads and divide work cleanly yet still run slowly when deployed on a machine with CPU limits, under contention from other applications, or accessing data located far from the executing CPU. Performance then depends not only on the program's algorithms or thread count; it also depends on how the operating system allocates CPU time, resource limits on the process, and the physical location of data.

Three factors must be examined together:

- **CPU limits:** how much processing capacity a process or process group is allowed to use over a time window and on which CPUs.
- **System load:** the level of resource competition among active threads, processes, and services.
- **Memory locality:** where data resides in caches, memory nodes, or physical regions relative to the accessing CPU.

This lesson belongs to the **Scheduling** chapter of the **RUNTIME_FUNDAMENTALS** module. Runtime in this scope means the runtime of **programs and software in general**, not tied to any single programming language. These concepts apply to multithreaded applications, services, worker pools, processes in containers/VMs, and multi-core systems; exact limits, schedulers, and NUMA policies depend on the operating system and hardware platform.

## 1. Why Does Thread Count Not Directly Determine Performance?

A thread can execute only when granted a logical CPU by the scheduler. If more runnable threads exist than logical CPUs available to serve them, threads must wait their turn or share time.

For example, an application spawns 32 workers, yet its environment grants it processing capacity equivalent to 2 CPUs. If the work is predominantly computational, 32 workers cannot execute simultaneously on 32 CPUs; they must compete for the granted capacity slice.

~~~mermaid
flowchart TD
    A["Application creates many workers"] --> B["Workers become runnable"]
    B --> C["Scheduler and CPU limits"]
    C --> D{"CPU capacity still available?"}
    D -- "Yes" --> E["Some workers run"]
    D -- "No" --> F["Workers wait in queue"]
    E --> G["Finish chunk of work / wait / preempted"]
    G --> C
    F --> C
~~~

Worker count is an application- or runtime-level decision; how many CPUs are permitted and when execution occurs are determined by the system and resource policies. Adding workers can raise concurrency for I/O-waiting work, yet can increase context switches, contention, and memory usage when work is predominantly CPU-bound.

## 2. Distinguishing CPU Capacity, CPU Limit, and CPU Availability

These terms are related yet not synonymous:

| Concept | Meaning |
| --- | --- |
| **CPU capacity** | Processing capacity hardware can provide, based on core count, speed, and CPU traits. |
| **CPU availability** | CPU capacity currently usable after accounting for limits, affinity, competing load, and system state. |
| **CPU limit / quota** | Maximum CPU consumption or CPU budget a process/group is permitted to use under policy. |
| **CPU request / weight / shares** | Relative priority or CPU distribution weight under contention; usually not a hard cap. |
| **CPU affinity / cpuset** | Set of CPUs on which a thread or thread group is permitted to run. |

A machine with 16 logical CPUs does not mean every process gets to use all 16. A process may be capped at 2 CPU equivalents, restricted to a subset of CPUs, or forced to share CPUs with other processes.

Conversely, a process with no hard CPU limit may still receive little CPU time because the system is busy or priority policies allocate most time to other work.

## 3. Hard CPU Limits and CPU Distribution Weights

### 3.1. CPU Quota / Bandwidth Limit

Some systems cap total CPU time a process group can consume over a period. This is a **CPU bandwidth** limit.

Conceptual example: a group has a budget equivalent to 2 CPUs per period. The group may consume that budget across one or more permitted CPUs; this does not necessarily mean the group is pinned exclusively to two specific physical cores.

Once the group exhausts its budget before the next period starts, the system can throttle the group: its threads are paused from running until the budget replenishes. Consequently, intervals can occur where machine CPUs sit idle yet the group remains throttled because its quota is spent.

~~~mermaid
sequenceDiagram
    participant Q as CPU budget
    participant W as Worker group
    participant S as Scheduler
    Q->>W: Grant budget for period
    W->>S: Workers request CPU time
    S-->>W: Run and consume budget
    W->>Q: Budget exhausted
    Q-->>S: Throttle group until next period
    S-->>W: Resume running when new budget arrives
~~~

This models one kind of periodic quota. Not every OS or platform implements limits the exact same way; inspect the actual limiting mechanism.

### 3.2. CPU Weight / Shares

CPU weights usually determine how processing capacity is divided relatively among groups when they compete. A higher-weight group can receive a larger CPU share than a lower-weight group under contention.

Weights are usually not a promise that a group always receives a fixed percentage of CPU. If other groups need no CPU, an active group may consume spare capacity depending on policy.

### 3.3. CPU Request in Orchestration Systems

A workload orchestration platform may distinguish:

- **Request:** desired resource amount or basis for scheduling/placement.
- **Limit:** maximum allowed consumption.

A request does not necessarily represent dedicated exclusive physical CPU; exact semantics depend on the platform. When reading container or job specs, know which fields affect placement, which affect quotas, and which only affect weights.

### 3.4. Do Not Equate Quota with Core Count

A quota equivalent to 2 CPUs may let a group burst across multiple CPUs for part of a period and then get throttled, depending on the mechanism. It does not automatically guarantee:

- Two dedicated cores reserved exclusively for the group.
- One fixed core per worker.
- Consistent per-task latency.
- Equal physical performance across two equivalent CPUs.

Therefore, when sizing worker pools, account for the real CPU budget and measure throttling behavior rather than merely reading the logical CPU count reported by the host.

## 4. CPU Affinity and Permitted CPU Sets

**CPU affinity** constrains a thread or process to a set of permitted CPUs. A **cpuset** or similar mechanism can restrict available CPUs for a group.

Affinity can be helpful when:

- Reducing thread migration across CPUs.
- Keeping workers near data or devices attached to a CPU/node.
- Isolating latency-sensitive workloads from other workloads.
- Benchmarking on a controlled set of CPUs.

However, overly tight affinity reduces load-balancing flexibility. If one CPU in the allowed set is busy while another CPU outside the set sits idle, a thread may wait even though the system has spare processing capacity.

Affinity also does not create extra CPU time or bypass CPU quotas. It only restricts where threads are permitted to run.

## 5. How Does the Scheduler Allocate CPU Time?

The OS scheduler selects which runnable thread executes on a CPU. Its decision may consider:

- Runnable, blocked, or waiting states.
- Priority level and scheduling policy.
- Elapsed runtime and fairness.
- CPU affinity, resource groups, and quotas.
- Deadlines or real-time requirements if configured.
- Per-CPU load and balancing capability.

When a running thread is preempted, waits on I/O, or yields the CPU, the scheduler can pick another thread. Switching lets multiple threads progress together, yet incurs costs for saving/restoring state, updating the scheduler, and cache effects.

### 5.1. Run Queues and Runnable Threads

A runnable thread is ready to run yet has not been granted a CPU. The scheduler or equivalent mechanism manages these threads in queues according to system policy.

If runnable threads consistently outnumber permitted CPU capacity, run-queue wait time can grow. Adding more workers then merely lengthens the queue.

### 5.2. Context Switches and Migration

- **Context switch:** a CPU switches from executing one thread to another.
- **Thread migration:** a thread runs on a different CPU than the one it ran on previously.

A context switch does not necessarily imply migration; a thread can be switched out and later resumed on the same CPU. Migration can lose some local cache warmth from the previous CPU, yet also lets the scheduler balance load or move threads to better-suited CPUs.

Do not try to eliminate all context switches or migrations. The goal is avoiding unnecessary coordination overhead while retaining enough flexibility to use resources efficiently.

## 6. How System Load Affects Execution Time

**System load** describes the amount of work and resource demand on a system. Depending on the platform, load metrics may count runnable threads, threads waiting on certain resources, or other states. Therefore, never treat a load metric as raw CPU utilization percentage.

A system may exhibit:

- High CPU utilization due to heavy CPU-bound work.
- Low CPU utilization yet high latency due to threads waiting on I/O.
- Long run queues due to many runnable threads competing for CPUs.
- Memory pressure forcing processes to wait on reclaim or page-ins.
- I/O contention blocking workers even while CPUs sit idle.
- Lock contention causing many threads to wait on a critical section.

### 6.1. CPU-Bound and I/O-Bound

| Work Type | Characteristics | Scheduling Impact |
| --- | --- | --- |
| **CPU-bound** | Primarily needs compute time on CPUs. | More workers than CPU capacity increases contention and run queues. |
| **I/O-bound** | Frequently waits on networks, disks, or other services. | May need high task concurrency, though not necessarily one OS thread per task. |
| **Memory-bound** | Limited by memory latency or bandwidth. | Adding workers can increase memory-bandwidth contention without raising throughput. |
| **Lock-bound** | Frequently waits on locks or synchronization. | Adding workers can increase contention and wait times. |

Applications typically combine multiple types of work. Profile each stage to see whether workers are computing, waiting on I/O, waiting on locks, or waiting for memory data.

### 6.2. Competing Load from Other Processes

The scheduler allocates CPU across threads from many processes. A service may run quickly in an isolated test environment yet slow down when co-located with databases, monitoring agents, sidecars, or other workloads.

Even without changing the application's worker count, CPU wait time can increase due to:

- Other processes consuming CPU.
- Other workload groups having higher weights or priorities.
- CPU capped by container/job quotas.
- CPU affinity restricting the application to a small CPU subset.
- A VM contending for CPU with other VMs or delayed by the hypervisor.

In virtualized environments, **CPU steal time** or an equivalent metric can reveal how long a VM wanted to run yet the hypervisor did not grant it a CPU. Exact names and measurement details depend on the platform.

## 7. How Can CPU Limits Increase Latency?

CPU quotas are typically enforced over a time period. If a workload bursts briefly and burns through its quota early, workers may be throttled for the remainder of the period. This produces uneven latency:

- Early requests in the period are processed quickly.
- The worker group exhausts its budget.
- Later requests must wait until the quota refreshes.
- Latency rises even though physical CPUs on the host are idle at that moment.

For interactive or latency-sensitive workloads, measure latency distributions—especially p95/p99—instead of looking only at average throughput or average CPU utilization.

## 8. Memory Location and Locality

A CPU can access data across multiple tiers at different costs:

1. CPU registers.
2. Core-local caches such as L1/L2.
3. Shared caches or last-level cache.
4. Main memory (DRAM).
5. Memory on another NUMA node or higher-cost access region.
6. Data paged in from storage when not resident in RAM.

**Memory locality** describes how close in access cost data sits relative to the executing CPU. Data in cache or a local memory node can be accessed faster than data on a remote node.

### 8.1. Cache Locality

If a worker repeatedly operates on the same memory region, the CPU cache can retain needed cache lines. If the worker migrates to another CPU, the new CPU's cache may lack that data and need to reload it from another cache level or DRAM.

This does not mean migration is always bad. The new CPU may be idle, or the data may already live in a shared cache. Schedulers must balance CPU load against locality benefits.

### 8.2. NUMA Locality

On **NUMA (Non-Uniform Memory Access)** machines, memory is partitioned into nodes attached to CPU groups. A CPU accessing its node's local memory generally sees better latency and bandwidth than accessing another node's memory across an interconnect.

~~~mermaid
flowchart TB
    subgraph N0["NUMA node 0"]
        C0["CPU cores 0..N"]
        M0["Local memory 0"]
        C0 <--> M0
    end
    subgraph N1["NUMA node 1"]
        C1["CPU cores N+1..M"]
        M1["Local memory 1"]
        C1 <--> M1
    end
    C0 <-->|"Remote access over interconnect"| M1
    C1 <-->|"Remote access over interconnect"| M0
~~~

This diagram illustrates two nodes. Node counts, interconnect topology, latency, and bandwidth depend on the machine. Smaller systems may lack NUMA, or the OS may expose a topology different from a simple physical diagram.

### 8.3. Remote Memory Access

If a thread runs on node 0 while data is allocated on node 1, accesses must traverse the inter-node interconnect. For repeated accesses across large datasets, remote access overhead can impact latency and bandwidth.

A program may show high CPU utilization yet low throughput because workers stall waiting on memory data. Adding workers can sometimes worsen performance if they all generate more traffic toward a single node or memory region.

## 9. First-Touch and Page Placement Policies

On many NUMA systems, memory pages are placed on a node according to an allocation policy; a common policy is **first-touch**: the node of the CPU that first writes to or touches a page influences where the page is allocated.

Example:

1. One thread initializes an entire large array on node 0.
2. Subsequent workers run on node 0 and node 1.
3. Workers on node 1 access data slices that were placed on node 0.
4. A large share of accesses become remote memory accesses.

If data is partitioned by worker, each partition can be initialized on the node where its corresponding worker will process it. However, first-touch is not a universal rule across every OS/allocator; some systems use interleaving, explicit NUMA policies, or custom mechanisms.

### 9.1. CPU Affinity and Memory Affinity Must Align

Binding workers to a set of CPUs without considering where data resides can force workers into remote memory access. Conversely, placing data on a local node while letting workers migrate freely to other nodes can also alter locality.

A NUMA-aware design typically coordinates:

- Partitioning data per node.
- Binding worker groups to CPUs on corresponding nodes when beneficial.
- Allocating/first-touching data on that node.
- Minimizing cross-node sharing and writes on hot paths.
- Allowing the scheduler to balance load if one node saturates.

## 10. Thread Migration and Local Data

When a thread migrates between CPUs:

- Private caches of the previous CPU can no longer be leveraged.
- Caches of the new CPU may have to reload the working set.
- Data on the old NUMA node can become remote to the new CPU.
- CPU- or node-bound resources may require cross-interconnect access.

CPU affinity can reduce some migrations and improve locality under steady workloads. Yet overly rigid pinning can cause imbalance: one CPU saturates while another sits idle, and the restricted worker cannot move to the idle CPU.

A middle ground is pinning to a CPU group or NUMA node instead of a single CPU. This keeps workers within a reasonably close locality domain while still giving the scheduler some flexibility.

## 11. Memory Pressure Also Affects Scheduling

When physical memory comes under pressure, the system may need to:

- Reclaim page cache or reclaimable pages.
- Flush dirty data to storage.
- Page data back in when processes access it.
- Migrate or compact memory regions per platform mechanisms.
- Deny allocations or terminate processes when limits are exceeded.

If a worker touches a non-resident page, it may block while the system handles a page fault or I/O. CPUs can be granted to other workers meanwhile; once the page is ready, the worker is woken up.

Thus, a workload can slow down even if CPU limits remain unchanged. The root cause lies in memory pressure, page faults, swapping, or memory limits.

In runtimes with garbage collection, memory pressure can also increase GC frequency or pause cost. This is a runtime-level interaction; not every application or allocator uses GC.

## 12. CPU Capacity, Memory Bandwidth, and Saturation Points

Adding workers improves throughput only while the relevant resource still has headroom. If a workload is memory-bandwidth-bound, adding CPUs does not create proportional DRAM bandwidth.

For instance, multiple workers scanning large arrays can push memory controllers near saturation. In that case:

- CPU utilization may stay high.
- Throughput gains shrink or disappear when adding workers.
- Memory access latency can rise.
- Cache misses and memory traffic can increase.

Another workload may be constrained by CPU quota while memory remains plentiful. Distinguish **CPU-bound**, **memory-bandwidth-bound**, **latency-bound**, and **I/O-bound** before changing worker counts.

## 13. CPU Limits and Worker Pool Sizing

Worker pool sizing should account for effective CPU capacity, work type, and resource limits.

### 13.1. CPU-Bound Work

For primarily compute work, having far more runnable workers than CPU capacity usually increases:

- Run-queue wait time.
- Context switches.
- Cache and memory-bandwidth contention.
- Likelihood of hitting quota throttling.

A pool sized near available CPU capacity is a reasonable starting point for benchmarking. Still, there is no single formula: CPUs may vary in speed, workers may wait on locks, and some stages may not use CPU continuously.

### 13.2. I/O-Bound Work

For tasks frequently waiting on network or storage, concurrent tasks can exceed CPU count. However, you do not necessarily need one OS thread per task; event loops, asynchronous I/O, or bounded pools can manage concurrency at lower cost.

### 13.3. Pools Must Be Limit-Aware

If an application runs inside a container or job with a CPU quota, reading the host's logical CPU count and sizing the pool from that number can cause oversubscription. The runtime or application should read permitted CPU limits if exposed by the platform, while monitoring real quota/throttling behavior.

Do not read a single value at startup and treat it as immutable if limits can change as workloads are orchestrated or reconfigured.

## 14. Example: Worker Pool in a Quota-Constrained Container

Suppose a host has 16 logical CPUs, yet the service container is granted a CPU budget equivalent to 2 CPUs. The application initializes 16 CPU-bound workers because it reads 16 CPUs from host info.

What can happen:

1. Many workers become runnable at once.
2. The scheduler distributes workers across permitted CPUs.
3. The group rapidly exhausts its period quota.
4. The group is throttled until the budget refreshes.
5. Run queues and latency spike; adding workers does not increase total permitted CPU time.

Directions to adjust:

- Read the container/job's effective CPU limit where possible.
- Test a smaller pool for CPU-bound work.
- Measure throttling frequency and throttled duration.
- Use queues with backpressure to avoid creating excessive runnable work.
- Separate I/O-bound tasks from compute workers if necessary.

This is an illustrative example; how containers expose CPU quotas and how runtimes detect them depend on the platform.

## 15. Example: NUMA and Data Initialization

Suppose a machine has two NUMA nodes, each with a group of CPUs and local memory. An application processes a large array using two worker groups:

~~~text
Group 0:
    workers run on NUMA node 0
    process data partition 0

Group 1:
    workers run on NUMA node 1
    process data partition 1
~~~

If a single thread on node 0 initializes both partitions, pages for both regions may be placed near node 0 under a first-touch policy. Node 1 workers then read/write partition 1 remotely.

An alternative layout:

~~~text
Node 0 worker initializes and processes partition 0
Node 1 worker initializes and processes partition 1

Each group mostly accesses its local partition
Results are combined at a controlled aggregation point
~~~

This layout can reduce remote access yet requires load balancing. If partition 0 has more work than partition 1, keeping workers pinned per node can overload node 0 while node 1 sits idle. Finer chunking, controlled task stealing, or per-node data balancing may be required.

## 16. Measurement: Observe Multiple Layers Together

Do not infer root causes from a CPU utilization metric alone. A useful observability set includes:

| Category | Metrics to Inspect | Question |
| --- | --- | --- |
| CPU capacity | Logical CPUs, CPU quota, cpuset/affinity | Which CPUs and how much capacity is the process actually allowed to use? |
| CPU use | CPU time, utilization per CPU/group | Is the work exhausting its granted budget? |
| Throttling | Throttled duration/count | Are there moments the group runs out of quota despite idle host CPUs? |
| Scheduling | Run queues, runnable time, context switches | How long do workers wait for CPU? |
| Migration | Thread migrations, CPU affinity | Are threads migrating heavily across CPUs or nodes? |
| VM | Steal time or equivalent metric | Is the hypervisor delaying CPU grants to the VM? |
| Memory locality | NUMA local/remote access, page placement | Are workers accessing data on remote nodes? |
| Memory pressure | Page faults, reclaim, swap, allocation failures | Are workers stalling due to memory scarcity or paging? |
| Memory bandwidth | DRAM traffic, bandwidth utilization | Is the workload hitting memory-bandwidth limits? |
| Application | Throughput, p50/p95/p99 latency, queue depth | Is user-facing performance changing accordingly? |

Metric names and precision depend on the OS, hypervisor, CPU, and monitoring tools.

### 16.1. Reading CPU Utilization Correctly

High CPU utilization can indicate a workload using CPUs effectively, yet can also reflect spin loops, lock contention, or excessive coordination overhead.

Low CPU utilization does not mean the system is idle. Threads may be waiting on I/O, page faults, locks, or constrained to one CPU while other CPUs are off-limits.

Pair CPU utilization with run queues, throttle time, blocked time, and latency to see where the remaining time goes.

### 16.2. Reading Load Metrics Correctly

Load average or similar metrics are not CPU percentage. A load value must be interpreted alongside available CPUs, which thread states the metric counts, and workload type.

High load on a many-CPU machine may still leave plenty of capacity to run work; low load on a tightly constrained CPU group can still come with substantial wait times. Read metrics according to system definitions.

## 17. Procedure for Diagnosing a Slow Service

When latency rises or throughput misses targets, inspect in order:

1. **Verify the workload:** same input data, request rate, and test conditions?
2. **Identify effective CPU capacity:** what are the permitted CPUs, quota, weight, and affinity?
3. **Measure throttling:** is the group periodically CPU-throttled?
4. **Check the scheduler:** are run queues, runnable wait, context switches, and migrations climbing?
5. **Classify the work:** CPU-bound, I/O-bound, memory-bound, or lock-bound?
6. **Check locality:** which nodes are workers running on and where does data live?
7. **Check memory pressure:** are there page faults, reclaim, swapping, or allocation failures?
8. **Measure the application:** how do throughput, queue depth, and p95/p99 latency behave?
9. **Test one controlled change:** shrink the pool, adjust affinity, partition data, or tune batch sizes.
10. **Re-measure under the same conditions:** confirm gains and check for side effects.

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| Host CPU idle yet service stalls periodically | CPU quota exhausted and group throttled | Inspect quota period and throttled time. |
| Many workers yet flat throughput | Oversubscription, run queues, or lock contention | Compare pool size, runnable wait, and lock profiles. |
| Low CPU yet high latency | I/O, page faults, locks, or overly narrow CPU affinity | Check blocked time, wait reasons, and permitted CPU set. |
| Fast on one socket, slow across multiple sockets | NUMA remote access or coherence traffic | Inspect page placement and local/remote memory. |
| Performance drops after adding workers | Memory bandwidth or cache contention | Measure DRAM traffic, cache events, and throughput. |
| Periodic p99 latency spikes | CPU throttling, reclaim, or background tasks | Correlate quota timelines, memory pressure, and latency. |
| VM slow despite idle host CPUs | Hypervisor scheduling/steal or VM limits | Inspect guest and host metrics where available. |
| One CPU node busy, another idle | Imbalanced affinity/partitioning | Check cpuset, worker placement, and work distribution. |

## 18. Performance Improvement Strategies

### 18.1. Align Worker Count with CPU Capacity

For CPU-bound work, start with a pool sized near effective CPU capacity and benchmark. If workers frequently wait on I/O, higher concurrency may be needed, though asynchronous tasks and backpressure should be considered.

### 18.2. Curb Unnecessary Runnable Work

Bounded queues, admission control, and backpressure prevent the application from creating unbounded runnable work waiting for CPU. This can cut latency and memory usage even when peak throughput stays unchanged.

### 18.3. Use Affinity Selectively

Affinity can curb migration and keep workers near data, yet should only be applied after measuring. Leave enough flexibility for the scheduler to balance load, especially when worker processing times vary.

### 18.4. Partition Data by NUMA Node

For large workloads on NUMA machines, partitioning data per node and initializing it on the processing node can reduce remote access. Verify that workload stays balanced across nodes and check how results are aggregated.

### 18.5. Reduce Memory Pressure

Shrinking the working set, avoiding holding buffers too long, reusing memory regions appropriately, and bounding queues can reduce reclaim/page-ins. In GC runtimes, also monitor allocation rate and GC time.

### 18.6. Reduce Hot Shared State

Sharding, local accumulation, batching, and low-contention data structures can cut cache coherence traffic and lock contention. These are data-layer optimizations complementing scheduling optimizations.

### 18.7. Measure Both Throughput and Tail Latency

Boosting average throughput sometimes degrades p99 due to long queues or quota bursts. For interactive services, pick configurations meeting both throughput and latency targets.

## 19. Trade-Offs of Thread Pinning and Data Placement

| Choice | Potential Benefit | Risk / Trade-off |
| --- | --- | --- |
| Pin worker to one CPU | Cuts migration, steady locality | That CPU can overload while others sit idle |
| Pin worker to one NUMA node | Increases local memory hits | Can cause load imbalance across nodes |
| Per-worker first-touch | Places pages near processing | Policy-dependent; wrong initializing thread places pages on wrong node |
| Smaller pool | Cuts oversubscription and queueing | May fail to hide I/O latency |
| Larger pool | Raises concurrency for waiting tasks | Increases memory, context switches, and contention |
| Interleave memory | Spreads traffic across nodes | A worker may frequently perform remote memory accesses |
| Local accumulation | Reduces shared writes | Requires merge step and memory for local state |

No single configuration is optimal for every machine and workload. Account for topology, quotas, data traits, and service goals.

## 20. End-to-End Example: Image-Processing Service on a Multi-Socket Machine

A service receives images, decodes them, applies filters, and saves outputs. It runs on a two-NUMA-node machine inside a container with a CPU limit.

Stages have distinct traits:

- Receiving images: typically waits on network, I/O-bound.
- Decoding and filtering: uses CPU and accesses large buffers.
- Saving results: waits on I/O.
- Image cache: holds data potentially read by multiple workers.

If the application spawns a thread per request, thread counts can surge while many requests wait. If the CPU-bound pool reads the host's logical CPU count instead of the container quota, the group can oversubscribe and get throttled.

One possible organization:

1. Cap in-flight requests via admission control.
2. Use async I/O or a suitable pool for receiving/saving data.
3. Size the compute pool from effective CPU capacity.
4. Partition buffers by worker or NUMA node if profiling reveals significant remote access.
5. Initialize buffers on the node that processes them, if memory policy supports it.
6. Measure throttling, run queues, memory bandwidth, NUMA locality, and p99 latency.

After making changes, verify both throughput and tail latency. If a smaller pool reduces throttling yet lengthens wait queues, adjust admission control or separate I/O stages from compute.

## 21. Common Misconceptions

**“If a machine has 16 CPUs, the app can use 16 CPUs.”** Not necessarily. Quotas, cpusets, affinity, VMs, and system policies can cap effective capacity.

**“A CPU quota equals dedicated cores.”** No. A quota may be a periodic CPU budget rather than fixed exclusive cores.

**“CPU weight is a hard limit.”** No. Weights usually determine relative sharing under contention; exact semantics depend on the platform.

**“Low CPU utilization means the app is not CPU-limited.”** No. The app may be restricted to a small CPU subset, periodically throttled, or waiting on other resources.

**“Spawning more workers always utilizes CPUs better.”** No. Excess CPU-bound workers can increase run queues, context switches, and contention.

**“Pinning workers to CPUs is always faster.”** No. Pinning can cut migration yet cause load imbalance and block workers from using other idle CPUs.

**“NUMA only matters for huge systems.”** No. With large datasets and frequent accesses, remote memory access can visibly impact multi-socket machines or NUMA platforms.

**“CPU affinity automatically places data in local memory.”** No. CPU placement and memory placement are two related yet separate policies.

**“First-touch always determines page placement on every system.”** No. It is a common policy in some environments; systems may use other policies or allow explicit placement.

**“If host CPUs are idle, a group cannot be throttled.”** It can happen with periodic quotas: the group spent its allocated budget even while physical CPUs sit idle.

## 22. Self-Check Questions

**Scenario 1.** A host has 16 logical CPUs; a container is capped at the equivalent of 2 CPUs. The app spawns 16 CPU-bound workers. Why might throughput fail to increase?

Because the group only has a CPU budget equivalent to 2 CPUs. Workers compete for that budget, build run queues, and may get throttled when quota runs out. Adding workers does not increase total permitted CPU time.

**Scenario 2.** A group is throttled even though several CPUs on the host are idle. How can this be explained?

With periodic quotas, the group may have consumed its entire budget for the current period. The system temporarily throttles the group until the budget refreshes; idle CPUs do not override quota limits.

**Scenario 3.** A worker runs on NUMA node 1 while its buffer was initialized on node 0. What can happen?

The worker may have to perform remote memory accesses across the inter-node interconnect, increasing latency or bandwidth contention. You can partition and initialize data near the processing node if workload and policy permit.

**Scenario 4.** Does pinning all workers to one node always improve performance?

No. It may improve locality yet concentrate load onto one node, overloading it while other nodes sit idle. Measure both locality and load balance.

**Scenario 5.** CPU utilization is low yet p99 latency is high. What should be inspected next?

Check blocked time, I/O, lock contention, page faults, CPU affinity, periodic quota/throttling, and queue depth. CPU utilization alone does not explain wait time.

**Scenario 6.** A large array-scanning workload fails to scale throughput when adding workers despite remaining CPU capacity. What causes should be checked?

It may have hit memory-bandwidth limits or encountered NUMA remote access/cache contention. Measure DRAM traffic, page placement, and local/remote access before adding more workers.

## Summary

Scheduling performance depends on **actual granted CPU capacity, system-wide contention, and the location of data accessed by threads**. CPU quotas can throttle groups periodically; CPU weights influence relative sharing; affinity restricts where threads can run. System load can lengthen wait times even when the application's worker count stays unchanged.

On multi-core or NUMA systems, thread migration and memory placement also affect cache locality, remote memory access, and bandwidth. To improve performance, simultaneously measure CPU capacity, throttling, run queues, migration, memory pressure, NUMA locality, throughput, and tail latency. **Worker pool size, CPU affinity, and data partitioning should be chosen based on real limits and topology**, not merely the CPU count advertised by the machine.

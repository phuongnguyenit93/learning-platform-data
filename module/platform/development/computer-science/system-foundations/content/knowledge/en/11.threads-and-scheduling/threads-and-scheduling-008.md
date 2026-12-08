# Multicore Scheduling, CPU Affinity, and Load Balancing

Modern computers typically have multiple CPU cores, and each core may support one or more hardware threads. The operating system must decide which software thread runs on which logical CPU, when to switch threads, and when to move work to another CPU. Placement choices affect CPU utilization, latency, fairness, caches, NUMA memory, and power.

**Multicore scheduling** is the process of distributing runnable threads across multiple logical CPUs. **CPU affinity** describes the set of CPUs on which a thread is permitted or preferred to run. **Load balancing** adjusts work placement to prevent one CPU from being overloaded while another sits idle. These three concepts are closely linked: the scheduler must balance load while weighing the cost of migrating threads and data.

This lesson belongs to the **Threads and Scheduling** chapter of the `COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS` module. It connects processes, threads, schedulers, CPU caches, SMT, NUMA, and operating systems to explain how a multi-core system distributes work. Learners will know how to read CPU topology, understand affinity masks, analyze migration, and select policies suited to a workload.

After this lesson, you can:

- Distinguish package, physical core, logical CPU, and hardware thread.
- Describe how the scheduler distributes threads across multi-CPU systems.
- Distinguish a global run queue from per-CPU run queues.
- Explain CPU affinity, hard affinity, and soft affinity.
- Describe push balancing, pull balancing, and work stealing.
- Analyze benefits and costs of CPU migration.
- Explain how SMT, cache hierarchy, and NUMA affect execution placement.
- Identify differences between homogeneous CPUs and heterogeneous architectures.
- Use OS tools to inspect topology, affinity, and migration.
- Propose load balancing strategies that preserve locality and meet latency targets.

## 1. Multi-Core CPUs and Processing Units

Before discussing scheduling, we must distinguish hardware concepts. A system can have multiple sockets, each socket can have multiple cores, and each core can expose multiple logical CPUs via SMT.

### 1.1. Package, Core, and Logical CPU

- **CPU package/socket:** physical processor assembly mounted on the motherboard.
- **Physical core:** independent processing core inside a package, with its own pipeline and portion of execution resources.
- **Logical CPU:** the unit seen by the operating system onto which a software thread can be scheduled.
- **Hardware thread / SMT thread:** a hardware execution context within a physical core; one core can provide multiple logical CPUs using SMT.

For example, a CPU with 8 physical cores and 2-way SMT may present 16 logical CPUs. That does not mean the machine has the performance of 16 physical cores: two logical CPUs on the same core share certain resources such as execution units, caches, or internal bandwidth.

### 1.2. SMP and Multiprocessor Systems

In the **SMP (Symmetric Multiprocessing)** model, CPUs have equivalent roles and the OS can schedule work on any CPU in the allowed set, subject to affinity and policy.

Modern systems also have complex topologies:

- Multiple sockets with inter-socket interconnects.
- Multiple cache domains or shared last-level caches.
- Multiple NUMA nodes with RAM regions having different access latencies.
- Cores with differing capabilities in heterogeneous architectures.

Thus, the scheduler does not just see "how many CPUs exist"; it also needs to know which CPUs are close to each other, which resources they share, and what compute capacity they have.

### 1.3. Logical CPUs Are Not Uniform Performance Units

Two logical CPUs can differ because:

- One logical CPU is an SMT sibling of another CPU.
- One CPU resides on a different NUMA node.
- One core has a different clock frequency or capability.
- A CPU is constrained by thermals, power limits, or cgroup quotas.

The count of logical CPUs is necessary information, but insufficient by itself to predict throughput.

## 2. How Does the Scheduler Distribute Threads?

The scheduler selects a runnable thread to run on a logical CPU. A thread blocked waiting for I/O or a lock cannot be selected until its wait condition is satisfied.

### 2.1. Run Queue

A **run queue** tracks threads eligible to run. Depending on OS design, there may be:

- One global queue for multiple CPUs.
- A separate run queue per CPU.
- Multiple queues by group, priority, deadline, or scheduling class.

The scheduler picks a thread from the appropriate queue and transitions it to the Running state.

### 2.2. Global Run Queue

With a single global queue, every CPU pulls work from the same source.

Advantages:

- Work is easily shared across CPUs.
- Minimal need for balancing across separate queues.
- A runnable thread can be picked up immediately by any idle CPU.

Disadvantages:

- Multiple CPUs can contend on locks or queue structures.
- Accessing global structures can create contention.
- Harder to maintain locality if threads keep running on different CPUs.

### 2.3. Per-CPU Run Queue

Many modern schedulers use separate run queues for each CPU or CPU group. A CPU generally prefers running threads already in its local queue.

Advantages:

- Reduces contention on a single global queue.
- Easier to keep threads near the caches and data they already used.
- Improves scalability on many-core machines.

Disadvantages:

- One CPU can build up a long queue while another CPU sits idle.
- Requires load balancing to migrate threads.
- Migrating threads can lose cache locality or NUMA locality.

### 2.4. Thread Selection Considers Multiple Factors

The scheduler may weigh:

- Priority level and scheduling class.
- Runtime used, wait time, and fairness.
- CPU affinity and available CPU set.
- Whether CPUs are idle or busy.
- Cache topology, NUMA node, and SMT siblings.
- CPU capacity and power state.
- Deadlines or real-time constraints if applicable.

No single algorithm is optimal for every workload.

## 3. Goals of Multi-Core Scheduling

A scheduler must balance multiple potentially conflicting goals.

### 3.1. CPU Utilization

If one CPU has many runnable threads while another CPU sits idle, the system may be underutilizing compute capacity. Load balancing distributes work to raise throughput.

### 3.2. Reducing Waiting Time and Tail Latency

An interactive request may be delayed if its thread sits in a long run queue. Moving work to an idle CPU can reduce wait time, though migration and cold caches may make subsequent work slower.

### 3.3. Fairness

The scheduler must avoid letting one group of threads monopolize CPUs and starve others. Fairness can be evaluated per thread, process, user, cgroup, or scheduling class.

### 3.4. Preserving Locality

A thread generally runs more efficiently on a CPU close to the data and caches it has already warmed. The scheduler may prefer keeping a thread on its previous CPU unless migration yields a large enough benefit.

### 3.5. Power and Thermals

On mobile devices or power-constrained systems, the scheduler may consolidate load onto fewer cores or pick energy-efficient cores. When low latency or high throughput is needed, it may favor higher-performance cores.

A good load-balancing decision does not necessarily equalize runnable thread counts on every CPU; it must consider CPU capacity and system goals.

## 4. What Is CPU Affinity?

**CPU affinity** is a constraint or hint specifying the set of CPUs on which a thread can run. Affinity may be set by the application, administrator, runtime, container, or scheduler.

### 4.1. Affinity Mask

Affinity is commonly represented as a bitmask or set of CPU IDs. If a thread has an affinity mask containing CPUs 0, 2, and 4, the scheduler may only run the thread on CPUs within that set, provided other constraints also permit.

```text
Available CPUs:  0  1  2  3  4  5  6  7
Affinity mask:   1  0  1  0  1  0  0  0

Thread allowed to run on: CPU 0, CPU 2, CPU 4
```

An affinity mask does not guarantee a thread will run on every CPU in the set; it only restricts where the thread is allowed to run.

### 4.2. Hard Affinity

**Hard affinity** is a mandatory constraint. The scheduler cannot run the thread outside its allowed CPU set.

Hard affinity is useful when:

- An application needs to keep threads within a dedicated CPU set.
- Migration must be reduced to preserve cache locality.
- Real-time workloads need controlled CPU placement.
- A process must obey a cpuset or container limit.

If the CPU set is too narrow, threads may contend on a few CPUs while others sit idle.

### 4.3. Soft Affinity

**Soft affinity** is a tendency or hint to keep a thread on the CPU where it previously ran or near its data. The scheduler may override the hint if needed to balance load, satisfy priorities, or avoid an overloaded CPU.

Soft affinity allows the scheduler to preserve locality while retaining the freedom to migrate threads when balancing gains outweigh migration costs.

### 4.4. Thread vs. Process Affinity

On many operating systems, affinity is set at the thread level. A multithreaded process can have threads with different affinities. Some interfaces allow setting affinity for a process and applying it to existing or new threads according to OS-specific rules.

Do not assume setting process affinity once applies identically to all threads in every runtime. Verify the specific API and behavior.

## 5. Load Balancing Across CPUs

When using per-CPU run queues, the scheduler must detect imbalance and migrate work when appropriate.

### 5.1. Push Balancing

**Push balancing** occurs when a CPU or balancer proactively pushes one or more threads off an overloaded CPU onto a less-loaded CPU.

For example, CPU 0 has many runnable threads while CPU 3 is idle. The balancer can pick a suitable thread on CPU 0 and move it to CPU 3.

### 5.2. Pull Balancing

**Pull balancing** occurs when an idle or lightly loaded CPU searches for and pulls threads from another overloaded CPU.

This lets idle CPUs seek work when they do not have enough local work.

### 5.3. Work Stealing

**Work stealing** is a popular variant in parallel runtimes: a worker that runs out of tasks takes part of the work from another worker's queue. Implementations often use a deque, stealing from the opposite end of the queue to reduce contention.

Work stealing is widely used in runtime task schedulers, parallel libraries, and task execution frameworks. It is related to load balancing, though not identical to kernel scheduler algorithms.

### 5.4. Periodic and Idle-Time Balancing

The scheduler can balance:

- Periodically to detect skewed queues.
- When a CPU becomes idle with no local runnable threads.
- When a thread is woken up or becomes runnable.
- When affinity or CPU topology changes.

Balancing too frequently causes unnecessary migrations; balancing too slowly leaves a CPU overloaded for extended periods.

### 5.5. Scheduler Domains and Topology

Operating systems can organize CPUs into hierarchical groups by topology:

- SMT siblings within the same physical core.
- Cores sharing a last-level cache.
- Cores within the same socket.
- Different sockets or NUMA nodes.

The scheduler may prefer balancing within nearby groups first before migrating across distant groups. This preserves locality better, though it can occasionally leave one group busy while another has spare capacity.

## 6. Measuring Load: Not Just Counting Threads

Two CPUs with the same number of runnable threads can still have different loads if each thread consumes a different amount of CPU or if CPUs have different capacities.

### 6.1. Run Queue Length

Run queue length shows how many runnable threads are waiting or queued to run on a CPU. This metric is useful, yet does not directly express CPU utilization or work complexity.

A queue with 4 CPU-bound threads creates a very different load from a queue with 4 threads about to block on I/O.

### 6.2. CPU Utilization

CPU utilization shows the fraction of time a CPU is busy during a measurement interval. A CPU at 100% may be doing useful work or wasting cycles in spin loops, lock contention, and busy polling.

### 6.3. Load Average

On Linux, load average reflects the number of runnable tasks and certain uninterruptible sleep tasks over time windows. It is not a CPU utilization percentage and must be interpreted relative to CPU count, I/O state, and workload type.

For instance, a load average of 8 on an 8-CPU machine differs from a load average of 8 on a 2-CPU machine. Even this ratio does not fully reveal latency or root bottlenecks.

### 6.4. Capacity-Aware Load

On systems with heterogeneous core capacities, the scheduler must consider CPU capacity. A CPU-bound thread on a small core may show higher utilization percentage while completing less work than the same thread on a big core.

Therefore, modern load balancing can use capacity, utilization, and relative busyness rather than merely counting threads.

## 7. CPU Migration and Locality Costs

**CPU migration** is moving a thread from one logical CPU to another logical CPU. Migration can result from load balancing, affinity changes, CPU hotplug, or scheduler placement.

### 7.1. Benefits of Migration

- Moves work off an overloaded CPU.
- Utilizes idle CPUs.
- Places threads onto higher-capacity cores.
- Satisfies affinity or resource management policies.
- Helps the system meet target throughput or latency.

### 7.2. Impact on Cache Locality

A thread often reuses instructions and data already resident in the previous CPU's caches. After moving to another CPU, the thread may need to reload its working set from shared caches or RAM.

Migration does not automatically wipe all caches. Cache lines may still reside in the LLC or be shared according to topology. However, the target CPU may lack hot lines in its private caches, causing cache misses and higher latency.

### 7.3. TLB and Address-Space Locality

The TLB holds virtual-to-physical address translations. When a thread runs on a different CPU, the target CPU's TLB may lack the required translations. Some architectures use ASID/PCID to retain translations by address space; even so, TLB misses and page-table walks can still occur.

### 7.4. Migration vs. Context Switch

A context switch is a CPU switching from one thread to another on a logical CPU. CPU migration is one thread moving from one logical CPU to another logical CPU.

Both can happen together: thread A is descheduled on CPU 0 and later scheduled on CPU 2. However, a context switch can happen without migration, and migration can happen via appropriate deschedule/reschedule steps.

### 7.5. When Should Migration Be Avoided?

If a thread has a large working set and its current CPU is not overloaded, keeping it in place may be better. If the current CPU is severely overloaded or the thread has a deadline, the gain from moving to an idle CPU can outweigh cold-cache costs.

Do not optimize by trying to reduce migrations to zero. The goal is avoiding useless migrations while still balancing load.

## 8. SMT and Resource Sharing Within a Core

SMT allows one physical core to maintain state for multiple hardware threads and issue instructions from multiple threads to increase utilization of execution resources.

### 8.1. SMT Siblings

Two logical CPUs are SMT siblings if they belong to the same physical core. The OS can schedule two software threads onto these two logical CPUs, but they share portions of hardware resources.

### 8.2. Benefits

- Utilizes execution units when one hardware thread stalls.
- Increases overall throughput for certain workloads.
- Reduces core idle cycles caused by data dependencies or cache misses.

### 8.3. Contention

- Two CPU-bound threads can contend for execution ports, caches, and bandwidth.
- A memory-intensive thread can impact its sibling thread.
- Total throughput may rise while per-thread latency worsens.

The scheduler may prefer separate physical cores before using SMT siblings, or use SMT to fill remaining capacity. The best policy depends on workload and CPU.

### 8.4. SMT Does Not Double Core Capacity

One core presenting two logical CPUs is not equivalent to two physical cores. Throughput gains depend on the workload; some workloads see almost no gain or even slow down due to contention.

## 9. NUMA and Memory Placement

**NUMA (Non-Uniform Memory Access)** is an architecture where memory access time depends on CPU location and RAM region. Each NUMA node typically contains nearby CPUs and memory; a CPU can access another node's memory over inter-node links with different latency or bandwidth.

### 9.1. Local and Remote Memory

If a thread runs on a CPU in node 0 and accesses a RAM page in node 0, that is usually a local memory access. If the page resides in node 1, the CPU may have to perform a remote memory access.

Remote access is not always dramatically slower, yet it can increase latency and consume inter-node link bandwidth.

### 9.2. First-Touch Placement

Some operating systems use a first-touch policy: physical pages are typically allocated from the NUMA node of the CPU that first touches/writes the page, depending on policy and configuration.

If one thread initializes an entire array on node 0 and then multiple threads on node 1 process the array, the threads on node 1 may frequently perform remote memory accesses.

### 9.3. CPU Affinity and Memory Affinity

Keeping a thread close to a CPU is not enough if its data resides on another node. For NUMA-sensitive workloads, consider together:

- CPU affinity or CPU placement.
- Memory policy and page allocation placement.
- How data is partitioned across workers.
- Parallel data initialization per node.

### 9.4. CPU Balancing Can Degrade Memory Locality

Moving a thread to an idle CPU on another node can shorten the run queue while increasing remote memory access. The scheduler and runtime must balance CPU load against memory locality.

For large workloads, partitioning data by NUMA node and keeping workers near their data often helps. Still, if one node is overloaded, migration may remain necessary.

## 10. Heterogeneous Multicore and Capacity-Aware Scheduling

Some processors feature cores with differing performance and power characteristics, such as high-performance cores and power-efficient cores.

### 10.1. Big Cores and Efficient Cores

High-performance cores execute heavy tasks quickly at higher power draw. Efficient cores suit background tasks or sustained light loads.

### 10.2. The Scheduler Must Be Capacity-Aware

The scheduler can consider:

- Thread utilization level.
- Relative capacity of each core.
- Latency and deadline requirements.
- Thermal state and power budget.
- Energy efficiency of placement.

Putting every thread on the strongest cores can cause high power draw and heat. Putting every thread on efficient cores can make interactive tasks sluggish.

### 10.3. Placement Can Shift with Load

A thread may run on an efficient core under low load and move to a performance core when fast response or a CPU burst is needed. Migration still carries locality costs; the scheduler must weigh performance/energy gains against that cost.

### 10.4. Do Not Confuse Heterogeneous Cores with NUMA

NUMA concerns non-uniform memory access across nodes. Heterogeneous cores concern differences in core capability or characteristics. A system can have either or both; the scheduler must account for the actual platform topology.

## 11. Affinity, Isolation, and Special Workloads

Affinity can help latency-sensitive workloads or resource control, yet overly strict CPU constraints can reduce system flexibility.

### 11.1. CPU Isolation

Some systems dedicate a set of CPUs to a specific workload to minimize noise from background tasks. CPU isolation may combine:

- Affinity/cpuset to confine tasks.
- Tuning IRQ affinity to route interrupts appropriately.
- Managing kernel threads and housekeeping tasks.
- Reducing timer ticks or background tasks on isolated CPUs according to OS configuration.

Isolation is not merely setting affinity on one process. If interrupts, kernel threads, or housekeeping still run on that CPU, the workload can still experience jitter.

### 11.2. Real-Time Workloads

Real-time threads have strict deadlines or latency requirements. Affinity can make execution location predictable, but you must verify:

- Whether the CPU has enough capacity for worst-case execution time.
- Whether interrupts and kernel activity cause jitter.
- Whether high-priority threads can starve other threads.
- Whether locks and shared resources can cause priority inversion.

Pinning a real-time thread to a busy CPU does not guarantee it will run on time.

### 11.3. Cgroups and Cpusets

On Linux, `cpuset`/cgroup controls can restrict the set of CPUs and NUMA memory nodes a process group may use. This is a group-level resource management mechanism commonly used by container runtimes or orchestrators.

A thread with a broad affinity mask that is constrained by a narrow cgroup can still only run on the intersection of allowed CPU sets. When diagnosing affinity, inspect thread, process, and cgroup constraints together.

## 12. Observing Topology and Affinity on Linux

The following commands inspect configuration; output depends on kernel, CPU, privileges, and distribution.

### 12.1. Viewing CPU Topology

```bash
lscpu

# View CPUs, cores, sockets, and NUMA in table form
lscpu -e

# View NUMA nodes and corresponding memory
numactl --hardware
```

`lscpu` helps identify logical CPUs, cores, sockets, and cache topology. `numactl --hardware` displays NUMA nodes and access distances if exposed by the platform.

### 12.2. Viewing Which CPU a Thread Is Running On

```bash
# The PSR column usually shows the logical CPU the thread recently ran on
ps -eLo pid,tid,psr,comm

# Observe CPU statistics over time intervals
mpstat -P ALL 1
```

A `PSR` sample is a point-in-time snapshot; the thread may migrate immediately afterward. Do not infer affinity from a single `PSR` reading.

### 12.3. Setting Affinity for a Program

```bash
# Run a program on CPU 2 and CPU 3
taskset -c 2,3 ./workload

# View affinity of a PID
taskset -pc 1234

# Set affinity for a PID
taskset -pc 2,3 1234
```

These commands are Linux usage examples. Verify that CPU IDs lie within the set permitted by the system and cgroups; changing affinity on production hosts can affect latency or throughput. This lesson does not execute these commands on your machine.

### 12.4. Viewing Memory Placement

```bash
numastat
numastat -p 1234
```

`numastat` helps identify memory distribution by NUMA node, though it must be combined with topology, CPU placement, and workload analysis. Uneven memory distribution alone does not prove a problem.

## 13. Example: Balancing an 8-Logical-CPU Server

Suppose a machine has 8 logical CPUs divided into two nearby cache/NUMA groups. The server has 12 worker threads:

- Workers 0–5 perform CPU-bound processing.
- Workers 6–11 handle requests waiting on I/O interleaved with short CPU work.
- Initially, 10 workers are clustered on CPUs 0–3 and only 2 workers on CPUs 4–7.

### 13.1. Identifying Imbalance

Suppose during a measurement window:

| CPU Group | Average Runnable Workers | CPU Utilization |
| --- | ---: | ---: |
| CPU 0–3 | 6 | 95% |
| CPU 4–7 | 1 | 25% |

These hypothetical numbers suggest the first group may be overloaded while the second has spare capacity. Still, check whether workers are runnable or blocked, affinity masks, CPU capacity, SMT siblings, and NUMA placement before migrating.

### 13.2. Performing Balancing

The scheduler can:

1. Find runnable workers eligible to move without violating hard affinity.
2. Prefer target CPUs with spare capacity located near the worker's data.
3. Migrate some workers to CPUs 4–7.
4. Monitor run queues, latency, cache misses, and remote memory accesses after migration.
5. Stop migrating if locality cost exceeds the benefit of shortening queues.

### 13.3. Why Not Split Evenly by Brute Force?

If CPUs 0–3 sit near the memory node holding hot data while CPUs 4–7 are on another node, moving too many workers to the second group can spike remote memory access. If CPUs are SMT siblings of fewer physical cores, logical CPU counts also do not represent independent capacity.

The goal is distributing load by capacity and locality, not merely equalizing worker counts per CPU.

## 14. Process for Analyzing and Tuning Affinity

When a multithreaded application has low throughput or high tail latency, proceed in order:

1. Identify CPU topology: sockets, physical cores, SMT siblings, caches, and NUMA.
2. Measure CPU utilization, run queues, context switches, migrations, and latency.
3. Check affinity masks, cpusets, quotas, and scheduling policies.
4. Separate CPU-bound time, I/O-bound time, and lock wait time.
5. Identify the workload's working set and memory placement.
6. Form hypotheses: overload, excessive migration, remote memory, or SMT contention.
7. Change one factor at a time, such as worker count or affinity.
8. Re-measure throughput, p95/p99, CPU, cache misses, migrations, and NUMA counters.
9. Keep a change only if it improves target metrics without violating fairness or other SLOs.

### 14.1. When Should Affinity Be Used?

- Workloads with strong locality and long-lived threads.
- Benchmarks requiring controlled CPU placement to reduce noise.
- Real-time or latency-sensitive systems needing bounded CPU sets.
- NUMA-aware applications that partition data by node.
- Isolating workloads from background tasks or noisy neighbors.

### 14.2. When Should the Scheduler Decide Automatically?

- Workloads that vary over time.
- Threads that frequently block and wake across many CPUs.
- Systems with mixed core types or complex topologies that the application does not understand well.
- When the scheduler needs to dynamically balance load and handle CPU hotplug.
- When no data proves manual pinning improves performance.

### 14.3. Mistakes When Pinning Threads

- Pinning too many threads onto one CPU or a tiny group of CPUs.
- Pinning threads onto an SMT sibling already running heavy work.
- Setting CPU affinity while ignoring cgroup/cpuset limits.
- Keeping threads on nearby CPUs while their data sits on a remote NUMA node.
- Isolating CPUs while forgetting IRQs and kernel housekeeping.
- Applying one static affinity configuration across machines with different topologies.

## 15. Common Misconceptions

| Common Misstatement | Accurate Understanding |
| --- | --- |
| "8 logical CPUs means 8 physical cores." | Logical CPUs may include SMT siblings; inspect physical core count and topology. |
| "Affinity guarantees a thread always runs on the chosen CPU." | Affinity only restricts the allowed CPU set; the scheduler picks specific CPUs and other constraints can apply. |
| "Pinning threads always boosts performance." | Pinning can reduce locality disruption, yet can cause imbalance and contention. |
| "Load balancing just means equalizing thread counts." | Runnable time, CPU capacity, SMT, caches, and NUMA must be considered. |
| "CPU migration always flushes the entire cache." | Cache lines may remain in shared caches; migration mainly degrades private-cache locality and raises misses. |
| "Context switch and CPU migration are the same thing." | Context switching changes threads on a CPU; migration changes which logical CPU a thread runs on. |
| "100% CPU always means useful work." | The CPU may be spinning, polling, waiting on lock contention, or retrying. |
| "Load average is CPU percentage." | Load average counts runnable and certain uninterruptible tasks, not utilization percentage. |
| "SMT doubles core capacity." | SMT shares resources; throughput gain varies by workload and contention can occur. |
| "NUMA just means multiple sockets." | NUMA describes non-uniform memory latency/bandwidth; some systems can have multiple nodes within a single socket. |
| "CPU isolation only requires taskset." | You also need to account for cpusets, IRQs, kernel threads, and housekeeping tasks. |
| "Load balancing should always move threads to the idlest CPU." | An idle CPU may be far from data or be a weaker core; consider capacity and locality. |

## 16. Self-Check Questions

**Question 1.** Distinguish a physical core from a logical CPU.

**Answer:** A physical core is a physical processing core; a logical CPU is the unit visible to the scheduler. One core can provide multiple logical CPUs via SMT.

**Question 2.** What does CPU affinity do?

**Answer:** Restricts or guides the set of CPUs on which a thread is allowed to run, helping control placement and potentially preserve locality.

**Question 3.** Distinguish hard affinity and soft affinity.

**Answer:** Hard affinity is a mandatory constraint; soft affinity is a scheduler preference that can be overridden to balance load.

**Question 4.** How do push balancing and pull balancing differ?

**Answer:** Push proactively moves threads off an overloaded CPU; pull has an idle CPU seek and take threads from another CPU.

**Question 5.** Why can CPU migration increase latency?

**Answer:** The destination CPU may lack required cache lines or TLB translations; data may also reside on a remote NUMA node.

**Question 6.** Why can't runnable thread count alone be used mechanically for load balancing?

**Answer:** Threads consume different amounts of CPU and CPUs have different capacities; utilization, workload, SMT, and topology must be considered.

**Question 7.** What are the benefits and limits of SMT?

**Answer:** SMT can utilize execution units when one hardware thread stalls, but siblings share resources and are not equivalent to two physical cores.

**Question 8.** What problem can first-touch NUMA placement cause?

**Answer:** If one thread on one node initializes data frequently accessed by threads on another node, those accesses may become remote memory accesses.

**Question 9.** Why might setting thread affinity while ignoring cpuset fail to achieve the expected placement?

**Answer:** The actual permitted CPU set is the intersection of affinity and group limits like cpuset/cgroup; external constraints can narrow the CPU set.

**Question 10.** When should the scheduler balance automatically instead of pinning threads manually?

**Answer:** When workloads fluctuate, topology is complex, there is no evidence pinning helps performance, or the scheduler must adapt to load and CPU availability.

## Key Takeaways

A multi-core scheduler distributes runnable threads across logical CPUs while balancing priority, fairness, capacity, and topology. CPU affinity restricts or guides execution placement; hard affinity is a constraint, while soft affinity is a preference. Per-CPU run queues reduce contention but require push/pull balancing or work stealing to resolve imbalance.

Migrating threads can utilize idle CPUs, yet also degrades cache, TLB, and NUMA locality. Logical CPUs via SMT are not equivalent to physical cores; NUMA makes memory access cost depend on location; heterogeneous cores have differing capacities and power characteristics. Inspect topology, affinity, run queues, migrations, caches, and memory placement before pinning threads. The goal is balancing load according to capacity and locality while meeting the workload's throughput, latency, fairness, and energy targets.

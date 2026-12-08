# Single-Core, Multi-Core, Multiprocessor Systems, and NUMA Architecture

A computer can have a single processing core, multiple cores inside one processor, or multiple physical processors participating in execution. As core counts grow, a system gains parallel execution capacity, yet performance does not scale automatically with core count. Cores can contend for caches, memory, interconnect bandwidth, and I/O resources. In multi-socket machines, the distance from a core to RAM regions can also differ.

**NUMA (Non-Uniform Memory Access)** is an architecture in which memory access time depends on the location of the core and the RAM region. A core typically accesses RAM attached to its own node faster than RAM on another node. Consequently, both the OS and applications must care where threads run and where memory pages are placed.

This lesson belongs to the **Computer Architecture** chapter in the System Foundations track. Learners will distinguish cores, processors, sockets, and hardware threads; compare single-core, multi-core, and multiprocessor machines; understand UMA, NUMA, and cache coherence; and observe topology, CPU affinity, and memory locality using Linux tools.

## 1. Terms to Distinguish

In everyday speech, "CPU" may refer to a processor chip, a processing core, or the whole system. When analyzing architecture, use precise terminology:

| Term | Meaning |
|---|---|
| Core | Processing unit with its own pipeline and execution resources to run an instruction stream |
| Logical CPU / hardware thread | Hardware thread context schedulable by the OS; may be an SMT context on a core |
| CPU package | Physical chip package mounted on a board; may contain one or more dies/chiplets |
| Socket | Connector site attaching a package/processor to the motherboard |
| Processor | Term that may mean package or processing unit; check context |
| NUMA node | Group of CPUs and memory regions with relatively close access distance |
| Multiprocessor system | System with multiple processors participating in execution |

A package can contain many cores. A core can expose multiple logical CPUs via simultaneous multithreading (SMT). A multi-socket machine can have multiple packages, each with multiple cores. Thus, the number of logical CPUs shown by the OS does not necessarily equal the physical core count.

## 2. Single-Core Machines

A single-core machine has one core executing instructions. If the core does not support SMT, it executes one instruction stream at a time; the scheduler switches between multiple processes/threads. If the core supports SMT, multiple hardware thread contexts can issue instructions concurrently while sharing the execution resources of that single core.

~~~mermaid
flowchart TB
    OS["Operating System"] --> CORE["One processing core"]
    CORE --> REG["Registers"]
    CORE --> EXEC["Execution units"]
    CORE --> CACHE["Cache"]
    CACHE --> RAM["RAM"]
~~~

Characteristics:

- Simpler architecture to reason about and coordinate.
- Multiple processes can still coexist; the scheduler time-slices the CPU among them.
- CPU-bound tasks compete for the same core.
- Adding processes creates no additional parallel execution capacity on that core.

A single-core machine can still use I/O overlap: while one process waits on disk or network, the CPU runs another process. That is concurrency via interleaved execution, not parallelism across multiple cores.

Some single-core processors have SMT. The OS then sees multiple logical CPUs, yet those hardware threads still share many resources of the same core. SMT does not turn one physical core into two independent cores.

## 3. Multi-Core Machines

A multi-core machine has two or more cores inside one package or processing chip cluster. Cores can execute multiple threads in parallel, often sharing resources such as last-level cache, memory controllers, or paths to RAM.

~~~mermaid
flowchart TB
    PKG["CPU package"]
    PKG --> C0["Core 0"]
    PKG --> C1["Core 1"]
    PKG --> C2["Core 2"]
    PKG --> C3["Core 3"]
    C0 --> L2A["Private cache"]
    C1 --> L2B["Private cache"]
    C2 --> L2C["Private cache"]
    C3 --> L2D["Private cache"]
    L2A --> LLC["Shared last-level cache / interconnect"]
    L2B --> LLC
    L2C --> LLC
    L2D --> LLC
    LLC --> MC["Memory controller"]
    MC --> RAM["Main memory"]
~~~

The diagram shows a common layout, not a mandatory design for all CPUs. Some architectures share caches by core groups, have multiple dies, multiple memory controllers, or more complex cache topologies.

Advantages:

- Can run multiple threads truly simultaneously.
- Increases throughput for parallelizable workloads.
- Keeps multiple interactive tasks responsive with less contention for a single core.
- Shares address space and data within the same memory system.

Limitations:

- Threads can contend for caches, memory bandwidth, and execution resources.
- Inter-thread synchronization incurs overhead.
- Sequential portions of a program do not automatically speed up when adding cores.
- More cores can draw more power and generate more heat.

## 4. SMT Is Not the Same as Adding Cores

Simultaneous Multithreading allows one core to maintain multiple hardware thread contexts. When one thread stalls, the core can allocate execution slots to another thread; when resources permit, threads can issue instructions together.

For example, a core supporting two-way SMT appears as two logical CPUs to the OS. Those two logical CPUs still share parts of the front-end, execution units, caches, and core bandwidth. Throughput gains depend on the workload and do not double by default.

| Configuration | Physical cores | Visible logical CPUs |
|---|---:|---:|
| 1 core, no SMT | 1 | 1 |
| 1 core, 2-way SMT | 1 | 2 |
| 4 cores, no SMT | 4 | 4 |
| 4 cores, 2-way SMT | 4 | 8 |

Visible logical CPU counts can also be restricted by BIOS, firmware, hypervisor, or OS configuration. Inspect actual topology rather than inferring core count from a single number.

## 5. Multiprocessor Machines

A multiprocessor system has multiple physical processors operating together in one system. Traditionally, each processor may be a separate package/socket; modern packages typically contain multiple cores.

~~~mermaid
flowchart TB
    OS["OS / scheduler"]
    OS --> S0["Socket 0"]
    OS --> S1["Socket 1"]
    S0 --> C00["Core 0"]
    S0 --> C01["Core 1"]
    S0 --> C02["Core ..."]
    S1 --> C10["Core 0"]
    S1 --> C11["Core 1"]
    S1 --> C12["Core ..."]
    S0 <--> LINK["Inter-socket link"]
    LINK <--> S1
~~~

Multi-socket systems are commonly used in servers needing many cores, large RAM capacities, and high memory bandwidth. Sockets must coordinate across an interconnect to maintain cache coherence and exchange data.

Do not equate "multiprocessor" solely with "multi-core." A system can have multiple packages, each single-core or multi-core. Conversely, a single multi-core package is still a multi-core machine even with one socket.

| Configuration | Execution units | Common memory model |
|---|---|---|
| Single-core | One core | Single memory domain |
| Single-package multi-core | Multiple cores in one package | Shared memory; may be UMA or have internal locality domains |
| Multi-socket multiprocessor | Multiple packages, each possibly multi-core | Typically shared-memory NUMA/ccNUMA on modern servers |
| Multi-machine cluster | Multiple independent nodes | Distributed memory; communicates over network |

## 6. SMP and Shared-Memory Multiprocessors

**Symmetric Multiprocessing (SMP)** describes a system in which multiple processors/cores share a single main memory space and the OS schedules work across those CPUs symmetrically.

In classical SMP systems, processors had uniform access to shared memory. Many modern multi-socket systems still provide a shared-memory programming model while RAM access times are non-uniform; those are shared-memory NUMA or ccNUMA systems.

SMP describes the model of multiple processors operating together and how the OS manages them. UMA/NUMA describes memory-access characteristics. These classifications are related but not synonymous.

## 7. UMA — Uniform Memory Access

**UMA (Uniform Memory Access)** is a model where processors experience relatively uniform access times to main memory, independent of which processor a RAM region sits near.

~~~mermaid
flowchart TB
    CPU0["CPU 0"] --> FABRIC["Shared interconnect"]
    CPU1["CPU 1"] --> FABRIC
    CPU2["CPU 2"] --> FABRIC
    FABRIC --> MEM["Shared memory"]
~~~

UMA simplifies the programming model because a RAM address has no "near node" or "far node" in the NUMA sense. Still, multiple processors can contend for shared memory controllers and bandwidth.

UMA does not mean every access has strictly identical latency. Cache hits/misses, memory queues, contention, and system state still cause latency variation. "Uniform" refers to relative uniformity by location in the topology.

| Criterion | UMA | NUMA |
|---|---|---|
| Latency by RAM location | Relatively uniform | Local is typically faster than remote |
| Memory layout | Logically one uniform access domain | Multiple nodes with local RAM |
| Locality optimization | Less node-location dependent | Must mind where threads run and pages are placed |
| Scalability | Can be bottlenecked by shared resources | Can scale aggregate bandwidth across nodes |
| Operational complexity | Simpler | Must monitor placement, affinity, and remote accesses |

## 8. NUMA — Non-Uniform Memory Access

In **NUMA**, the system is partitioned into nodes. Each node has a group of cores and local RAM. A core can access local RAM with lower latency than RAM belonging to another node; remote accesses traverse an interconnect.

~~~mermaid
flowchart LR
    subgraph N0["NUMA node 0"]
        C0["Node 0 cores"]
        M0["Local RAM 0"]
        C0 <--> M0
    end
    subgraph N1["NUMA node 1"]
        C1["Node 1 cores"]
        M1["Local RAM 1"]
        C1 <--> M1
    end
    C0 <--> LINK["NUMA interconnect"]
    LINK <--> C1
    LINK <--> M1
    LINK <--> M0
~~~

NUMA commonly appears in multi-socket machines, though NUMA node boundaries do not always align 1:1 with sockets. One socket can be split into multiple NUMA nodes; some systems have complex topologies due to chiplets, memory controllers, or firmware modes.

NUMA remains a shared-memory architecture: CPUs can access the same shared memory address space while physical RAM pages reside on different nodes. The difference lies in access cost and physical RAM page placement.

## 9. Local Memory and Remote Memory

For a thread running on node 0:

- Accessing a RAM page placed on node 0 is a local access.
- Accessing a RAM page placed on node 1 is a remote access.

Remote accesses typically incur higher latency and consume inter-node interconnect bandwidth. The difference ratio depends on the CPU, node count, interconnect load, access pattern, and memory policies.

| Aspect | Local access | Remote access |
|---|---|---|
| Path | Core to local memory controller | Across interconnect to another node |
| Latency | Typically lower | Typically higher |
| Bandwidth | Uses local node bandwidth | May share inter-node links |
| Contention | Contention within the node | Contention on both interconnect and target node |
| Optimization | Keep threads near data | Reduce remote accesses or distribute data appropriately |

Remote does not mean an access fails or is invalid. Hardware and the OS support remote accesses; they simply carry a different performance cost.

## 10. NUMA Nodes and Interconnects

A NUMA node is a locality domain for memory access. It typically includes:

- A group of logical CPUs/cores.
- One or more memory controllers or local RAM regions.
- Private cache hierarchy or partially shared caches.
- Links to other nodes.

Interconnects carry read/write requests, cache-line data, and coherence messages across nodes. Different platforms use different link technologies (such as vendor-specific inter-socket links), though protocol names matter less than latency, bandwidth, and coherence characteristics.

Node counts and inter-node distances are discovered via firmware, BIOS, and the kernel. Do not deduce topology solely from socket count or DIMM count.

NUMA distances between nodes can vary in multi-node systems; remote access to one node does not necessarily cost the same as remote access to another. On Linux, `numactl --hardware` commonly displays a distance matrix showing this relationship.

## 11. ccNUMA and Cache Coherence

Many modern NUMA systems are **ccNUMA (cache-coherent NUMA)**. Cores have private caches, yet hardware coordinates so cached copies of a cache line do not yield conflicting values when multiple cores read/write the same memory region.

A coherence protocol tracks cache-line states such as Modified, Exclusive, Shared, and Invalid. MESI is a common textbook example, though real implementations may use variants or different protocols.

~~~mermaid
sequenceDiagram
    participant C0 as Node 0 Core
    participant I as Coherence interconnect
    participant C1 as Node 1 Core
    C0->>C0: Write cache line X
    C0->>I: Request exclusive ownership
    I->>C1: Invalidate copy of X
    C1-->>I: Coherence acknowledgment
    I-->>C0: Grant write permission
    Note over C0,C1: Other cores do not continue using stale copy as valid data
~~~

Cache coherence ensures consistency across cache-line copies. It does not automatically prevent race conditions in programs. Applications still require mutexes, atomic operations, or synchronization rules to ensure ordering and correctness of shared accesses.

## 12. False Sharing

False sharing occurs when two cores update different variables that happen to reside on the same cache line. Coherence hardware manages ownership at cache-line granularity, not per individual variable. Thus, cores can repeatedly invalidate each other's cache-line copies even without touching the same logical variable.

Example where two threads increment adjacent counters in a struct:

~~~c
struct counters {
    long count_a;
    long count_b;
};
~~~

If `count_a` and `count_b` sit on the same cache line, concurrent updates can cause cache-line bouncing. Padding or per-thread data layouts can reduce false sharing, though you should measure before optimizing because padding also increases memory footprint.

This example assumes each thread owns its own counter and no other thread reads/writes them without synchronization. False sharing differs from a data race: two threads update separate variables without violating logical access rules, yet performance degrades due to coherence traffic.

## 13. Shared Memory and Distributed Memory

Two common models for parallel programming:

- **Shared memory:** threads access a common address space; synchronized via mutexes, atomics, semaphores, or other primitives.
- **Distributed memory:** each process/node has its own memory space; data is exchanged via message passing or networking.

~~~mermaid
flowchart TB
    SH["Shared-memory model"]
    SH --> T0["Thread 0"]
    SH --> T1["Thread 1"]
    T0 --> MEM["Shared address space"]
    T1 --> MEM
    DM["Distributed-memory model"] --> P0["Process / node 0"]
    DM --> P1["Process / node 1"]
    P0 <-->|"Messages"| P1
~~~

NUMA is a shared-memory model at the programming level, even though RAM is split across nodes with non-uniform access costs. A distributed-memory cluster does not become NUMA simply because machines are networked together; each machine still has separate memory and must exchange messages.

## 14. Scheduler and CPU Affinity

The OS schedules threads onto logical CPUs. On NUMA systems, the scheduler may try to keep threads near the node holding data they frequently access. This is called NUMA-aware scheduling or locality-aware scheduling.

**CPU affinity** restricts which CPUs a thread/process can run on. Affinity can:

- Reduce migrations across cores or nodes.
- Keep caches warm and data close to the CPU.
- Make benchmarks more reproducible.
- Risk load imbalance if restricted too tightly.

Do not pin every thread blindly. The scheduler has visibility into system load; poor pinning can overload one group of cores while others sit idle. Measure latency, throughput, and CPU utilization before and after setting affinity.

## 15. Memory Placement and First-Touch Policy

On Linux, the default NUMA policy typically favors allocating a memory page on the node local to the CPU handling its first page fault, subject to policy and available resources. This allocation-on-first-access behavior is commonly called **first touch**.

This has important consequences:

1. Thread 0 allocates a virtual region, yet `malloc` may not immediately back all physical pages.
2. Whichever thread writes to a page first triggers the page fault.
3. The kernel selects a physical node according to NUMA policy and system state.
4. If a single thread initializes an entire array, many pages may concentrate on that thread's node.
5. Other threads running on other nodes will make remote accesses when processing their portions of the data.

First touch is a common default rule, not an absolute guarantee in every configuration. Memory policies, cpusets, local memory exhaustion, and automatic NUMA balancing can alter placement or migrate pages.

The placement unit is typically a page, not an individual variable or array element. When systems use transparent huge pages or explicit huge pages, unit sizes and placement behavior may differ from base pages.

## 16. NUMA Memory Placement Policies

Linux provides tools and APIs to control memory placement:

| Policy | High-level meaning |
|---|---|
| Default/local | Follows default policy, typically preferring the local node |
| Bind | Requires allocation within a specified set of nodes |
| Preferred | Prefers one node; may fall back to others if needed per policy |
| Interleave | Distributes pages round-robin across a set of nodes to spread bandwidth |

Interleave can help when many threads read/write a large dataset across multiple nodes. Conversely, if each thread mainly processes private data, keeping data local per thread can be better. Binding a process to a node with too little RAM can cause memory pressure or allocation failures.

## 17. Automatic NUMA Balancing

Linux includes automatic NUMA balancing on supported configurations. The kernel can track page accesses, detect when a thread frequently runs on a different node from its memory pages, and consider migrating tasks or pages to improve locality.

Migration has costs:

- Page contents must be copied over the interconnect.
- Cache state may be invalidated or disrupted.
- Latency spikes can occur during migration.
- If workload patterns shift rapidly, placement decisions may lag behind.

Thus, automatic balancing does not guarantee every page stays local and does not replace measurement. Understand your workload and kernel settings before toggling system-wide policies.

## 18. Parallel Performance: Speedup and Efficiency

For the same workload:

\[
Speedup(N)=\frac{T(1)}{T(N)}
\]

Where \(T(1)\) is execution time with one processing unit and \(T(N)\) is measured time using \(N\) cores/processors.

Parallel efficiency:

\[
Efficiency(N)=\frac{Speedup(N)}{N}.
\]

If 8 cores yield a 6x speedup, efficiency is 75%. The gap can come from sequential sections, synchronization, resource contention, memory bandwidth, cache misses, or load imbalance.

**Throughput** is work completed per unit time; **latency** is time to complete a single unit of work. Adding cores can boost throughput for many independent requests without reducing single-request latency proportionately. On NUMA workloads, remote accesses and contention can even raise tail latency while aggregate throughput rises.

## 19. Amdahl's Law

Amdahl's Law estimates the speedup limit when part of a program cannot be parallelized. If the sequential fraction is \(S\), the parallelizable fraction is \(1-S\), and the core count is \(N\):

\[
Speedup(N)=\frac{1}{S+\frac{1-S}{N}}.
\]

For example, if 10% of work is sequential and 90% divides evenly:

\[
Speedup(8)=\frac{1}{0{,}1+\frac{0{,}9}{8}}
\approx 4{,}71.
\]

Scaling from 8 to 16 cores:

\[
Speedup(16)=\frac{1}{0{,}1+\frac{0{,}9}{16}}
\approx 6{,}40.
\]

Core count doubles, yet speedup rises only from about 4.71 to 6.40. On NUMA systems, remote memory accesses and synchronization can push real results below the ideal Amdahl model.

## 20. Memory Bandwidth and Scaling Limits

A program can run more threads without running faster if all threads already saturate RAM bandwidth. Adding cores then simply adds requests contending for the same memory controllers.

Distinguish:

- **Compute-bound:** time is spent mainly on computation; adding cores helps if work is parallelizable.
- **Memory-bound:** time is limited by memory latency or bandwidth.
- **Synchronization-bound:** threads spend significant time waiting on locks, barriers, or atomic contention.
- **Communication-bound:** heavy data exchange over interconnects or networks.

NUMA can increase aggregate memory bandwidth by spreading accesses across multiple nodes. Yet if threads on node 0 repeatedly hit node 1 RAM, the interconnect can become the bottleneck and erode those gains.

## 21. Practical Example: A Dual-Socket Server

Suppose a server has two sockets, each with 16 cores and locally attached RAM. The system can be represented as two NUMA nodes:

| Component | Node 0 | Node 1 | Total |
|---|---:|---:|---:|
| Physical cores | 16 | 16 | 32 |
| Local RAM | 128 GiB | 128 GiB | 256 GiB |

A service runs 32 worker threads with 200 GiB of data. If all pages are initialized by one worker on node 0, most data may end up on node 0 under default first-touch. Workers on node 1 will generate heavy remote accesses.

A better design could:

- Initialize each data partition using the thread that will process it.
- Place workers close to the node holding their data.
- Partition by NUMA node when the workload has locality.
- Use interleaving if all nodes scan the entire dataset and measurements show a benefit.
- Monitor memory bandwidth and remote accesses to locate bottlenecks.

This is an illustrative example. Verify real topology and policies rather than assuming socket count always maps 1:1 to two nodes.

## 22. Observing Topology on Linux

The following tools help inspect CPUs, sockets, cores, and NUMA nodes:

~~~bash
lscpu
lscpu -e=CPU,CORE,SOCKET,NODE,ONLINE
numactl --hardware
~~~

Meaning:

- `lscpu` summarizes CPU architecture as seen by the kernel.
- `lscpu -e` shows each logical CPU and its core/socket/node relationships if supported.
- `numactl --hardware` lists nodes, CPUs per node, and memory capacity per node.

You can also inspect sysfs directly:

~~~bash
cat /sys/devices/system/node/node0/cpulist
cat /sys/devices/system/node/node0/meminfo
cat /sys/devices/system/node/node1/cpulist
cat /sys/devices/system/node/online
~~~

Node names and counts depend on the machine. Do not assume every machine has `node0` and `node1`; list actual node directories before running commands.

## 23. Monitoring Placement and Affinity

Useful commands:

~~~bash
numactl --show
numastat
numastat -m
numastat -p PID
taskset -cp PID
~~~

- `numactl --show` displays the current process's active NUMA policy.
- `numastat` displays system-wide NUMA allocation counters; it is not a direct counter of individual remote loads/stores.
- `numastat -p PID` shows per-node memory usage for a process if provided by the kernel.
- `taskset -cp PID` shows CPU affinity of the selected process/thread PID.
- `/proc/PID/numa_maps` shows placement per memory mapping on Linux.

Read these metrics together. A process having many pages on `node0` is not wrong if its threads mainly run on `node0`. Compare CPU placement, memory placement, remote accesses, and actual workload behavior.

## 24. Controlling Placement with numactl

`numactl` can apply CPU binding and memory policies to a process:

~~~bash
# Run on CPUs of node 0 and bind RAM allocations to node 0
numactl --cpunodebind=0 --membind=0 ./program

# Run on node 0 and prefer node 0 for allocations
numactl --cpunodebind=0 --preferred=0 ./program

# Allow CPUs on nodes 0 and 1, interleave pages across both nodes
numactl --cpunodebind=0,1 --interleave=0,1 ./program
~~~

Examples assume the machine has nodes 0 and 1 and `numactl` is installed. `--membind` is stricter than `--preferred`: if a bound node lacks free memory, allocation may fail instead of falling back to another node. Interleave distributes pages across specified nodes; it does not by itself ensure threads access memory locally.

Do not apply binding commands in production without understanding RAM and workload effects. Test in a lab environment or with an isolated benchmark process.

## 25. First-Touch Example with OpenMP

The following program allocates a large array, initializes it in parallel, and computes a parallel sum. On Linux with default policy, whichever threads first write to pages can influence which nodes hold those pages. Actual placement also depends on the OpenMP runtime, CPU affinity, memory policy, and automatic NUMA balancing.

~~~c
#include <omp.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int main(void) {
    const size_t n = 1u << 24;
    if (n > SIZE_MAX / sizeof(double)) {
        fprintf(stderr, "array size overflow\n");
        return 1;
    }

    double *values = malloc(n * sizeof(*values));
    if (values == NULL) {
        perror("malloc");
        return 1;
    }

    /* First-touch: threads initialize the elements assigned to them. */
    #pragma omp parallel for schedule(static)
    for (size_t i = 0; i < n; i++) {
        values[i] = (double)i * 0.5;
    }

    /* Enable pause only when inspecting placement in a lab. */
    if (getenv("NUMA_LAB_PAUSE") != NULL)
        sleep(10);

    double sum = 0.0;
    #pragma omp parallel for reduction(+:sum) schedule(static)
    for (size_t i = 0; i < n; i++) {
        sum += values[i];
    }

    printf("max_threads=%d sum=%.0f\n", omp_get_max_threads(), sum);
    free(values);
    return 0;
}
~~~

Compile, then open two terminals to observe placement:

~~~bash
gcc -O2 -Wall -Wextra -fopenmp numa_first_touch.c -o numa_first_touch
# Terminal A: hold process for 10 seconds after page initialization
NUMA_LAB_PAUSE=1 OMP_NUM_THREADS=16 OMP_PLACES=cores OMP_PROC_BIND=spread ./numa_first_touch
~~~

In Terminal B, retrieve the running PID and inspect page distribution:

~~~bash
pgrep -n numa_first_touch
numastat -p PID
cat /proc/PID/numa_maps
~~~

Replace `PID` with the `pgrep` output. Disable `NUMA_LAB_PAUSE` when timing benchmarks. `OMP_PROC_BIND=spread` asks the runtime to spread threads across available places; it does not guarantee places map 1:1 to NUMA nodes. Check topology and affinity rather than guessing.

## 26. NUMA in Virtualized Environments

Virtual machines can be exposed a vCPU and vNUMA topology so the guest OS sees multiple nodes. The hypervisor maps vCPUs and guest RAM pages onto physical CPUs and physical nodes.

If guest topology mismatches the host:

- The guest may assume RAM is local while the hypervisor places pages on a remote node.
- vCPUs may be migrated across host nodes by the scheduler.
- Guest NUMA policies may not reflect physical placement accurately.
- CPU/RAM overcommit can create extra contention.

When running NUMA-sensitive workloads in a VM, inspect both guest topology and host/hypervisor configuration. Improper vCPU pinning or vNUMA configuration can worsen locality.

## 27. Choosing Architecture and Programming Style by Workload

| Workload | What to focus on |
|---|---|
| Single sequential, low-latency task | Single-core performance, caches, and clock behavior |
| Many independent requests | Core count, SMT, scheduler, and contention |
| Large parallel computation | Work partitioning, memory bandwidth, synchronization |
| Large in-memory database | NUMA placement, locality, remote accesses, and allocator |
| Large array analytics | First-touch, interleave, cache locality, and bandwidth |
| Multi-process message passing | IPC/network, CPU affinity, and copy overhead |
| Multi-socket workloads | NUMA-aware scheduling and per-node partitioning |

There is no universal "more cores is always better" rule for every problem. A sequential workload may benefit from a faster core; a parallel workload may need more cores; a memory-bound workload may hit RAM limits before saturating cores.

## 28. Workflow for Analyzing a NUMA System

When investigating performance:

1. Identify socket/package count, physical cores, logical CPUs, and NUMA nodes.
2. Check which nodes have which CPUs and RAM capacities.
3. Measure CPU affinity and where threads actually execute.
4. Inspect memory page distribution across nodes.
5. Measure throughput, latency, CPU utilization, and memory bandwidth.
6. Determine whether the workload is compute-bound, memory-bound, or synchronization-bound.
7. Test first-touch, binding, preferred, or interleave on benchmarks.
8. Compare against the default configuration using identical inputs and run counts.
9. Check p95/p99 tail latency, not just average throughput.
10. Deploy fixed policies only after results stabilize across representative load conditions.

Do not conclude remote access is the root cause from a single `numastat` number. Combine placement, CPU topology, counters, and benchmarks to establish causality.

## 29. Common Misconceptions

1. **One socket equals one core:** a socket holds a package, and a package can have many cores.
2. **Logical CPUs equal physical cores:** SMT can expose multiple logical CPUs per core.
3. **Multi-core is always faster by a factor of core count:** sequential sections and resource contention limit speedup.
4. **Multi-socket machines are always UMA:** many multi-socket systems are NUMA/ccNUMA.
5. **NUMA is isolated memory like a cluster:** NUMA still provides a shared-memory programming model.
6. **Every NUMA node corresponds to one socket:** topologies can split one socket into multiple nodes.
7. **Remote memory is inaccessible:** remote accesses are valid, just typically costlier.
8. **Cache coherence guarantees race-free programs:** coherence does not replace synchronization and memory-ordering rules.
9. **First-touch always determines final placement:** memory policies, balancing, and memory pressure can alter outcomes.
10. **Pinning threads always speeds things up:** bad affinity can create load imbalance.
11. **Interleave is always best:** it can increase aggregate bandwidth while increasing remote accesses for workloads with locality.
12. **Logical CPU count alone is enough to evaluate a machine:** consider sockets, cores, SMT, nodes, and memory topology.
13. **VMs see NUMA identically to the host:** vNUMA and host placement can differ.

## 30. Hands-On Lab

Run on a Linux machine with NUMA support. If the machine has only one node, you can still complete the topology survey and explain the environment's constraints.

### Topology Survey

~~~bash
lscpu
lscpu -e=CPU,CORE,SOCKET,NODE,ONLINE
numactl --hardware
~~~

Record:

- Number of sockets.
- Cores per socket if reported by topology.
- Number of logical CPUs.
- Number of NUMA nodes.
- RAM capacity per node.
- CPU list belonging to each node.

### Observing Placement

Run the OpenMP program from section 25. Compare three runs if the machine has at least two NUMA nodes:

~~~bash
./numa_first_touch
numactl --cpunodebind=0 --membind=0 ./numa_first_touch
numactl --cpunodebind=0,1 --interleave=0,1 ./numa_first_touch
~~~

Observe execution time, CPU utilization, and `numastat -p` while the process runs. If the program finishes too quickly, increase data size or enable the pause only in the lab run. Never compare runs with different thread counts or inputs.

### Analysis Questions

1. Why does a machine with 32 logical CPUs not necessarily have 32 physical cores?
2. What components must a thread on node 0 traverse when reading a page located on node 1?
3. Why can initializing an entire array on a single thread cause other threads to make remote accesses?
4. When can interleave outperform local first-touch?
5. Why does adding cores help little if the workload has already saturated memory bandwidth?
6. How does false sharing differ from a data race?
7. In what cases can CPU affinity improve locality yet also hurt performance?
8. Why must guest vNUMA topology be checked against the host?

## 31. Key Takeaways

Single-core machines have one execution core; multi-core machines have multiple cores, typically in one package; multiprocessor systems have multiple processors/packages operating together. SMT creates multiple logical CPU contexts on one core and is not equivalent to adding physical cores. SMP describes multiple processors sharing memory; UMA and NUMA describe memory-access characteristics by location.

In NUMA, each node has CPUs and local RAM; remote accesses across the interconnect typically incur higher latency and can contend for bandwidth. ccNUMA coordinates cache coherence across nodes, though applications still need proper synchronization. Schedulers, CPU affinity, first-touch, and memory policies affect locality; Linux provides `lscpu`, `numactl`, `numastat`, and `taskset` for inspection and experimentation.

Multi-core performance is bounded by sequential fractions, synchronization, cache coherence, memory bandwidth, and remote accesses. **Inspect topology first, place threads near data appropriately, measure on real workloads, and only then choose NUMA policies or CPU pinning.**

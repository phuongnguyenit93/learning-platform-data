# Simultaneous Hardware Multithreading and Resource Sharing Limits

A modern processor can run multiple software threads concurrently via multiple CPU cores, multiple hardware contexts on a single core, or a combination of both. However, the number of threads that can run does not mean the number of threads that can use resources independently. Threads on the same core or same socket can share pipelines, execution units, caches, TLBs, memory bandwidth, and many other microarchitectural structures.

**Hardware multithreading** allows a core to maintain the state of multiple hardware threads and select instructions from those threads to feed into the pipeline. This technique helps utilize execution slots when one thread stalls waiting for data, instruction dependencies, or other events. **Simultaneous multithreading (SMT)** is a form in which instructions from multiple hardware threads can be issued or executed in the same cycle, provided resources and dependency rules permit.

The benefits of hardware multithreading are always bounded by shared resources. Two threads running together on an SMT core can increase aggregate throughput, yet each thread generally does not achieve the same performance as running alone on that core. When multiple threads access caches or DRAM simultaneously, contention can raise latency and reduce throughput.

This lesson distinguishes software threads, physical cores, and hardware contexts; explains coarse-grained, fine-grained multithreading, and SMT; analyzes which resources are shared or partitioned; and points out limits from caches, TLBs, execution units, memory bandwidth, NUMA, and the operating system. Learners will know how to inspect CPU topology, choose worker counts, measure throughput/latency, and determine when adding threads helps.

## 1. Three Concepts to Distinguish

### 1.1. Software Thread

A software thread is a unit of execution managed by the operating system or runtime. A process can have one or more threads. Each thread has its own execution state such as a program counter, stack, and register set saved during context switches.

A software thread can:

- Run on a CPU core when granted time by the scheduler.
- Be paused and resumed on another core.
- Wait on I/O, locks, timers, or events.
- Be managed by a runtime in a thread pool or task scheduler.

The number of software threads can exceed the number of CPU cores. That does not mean every thread runs at the exact same moment.

### 1.2. Physical Core

A physical core is a processing unit containing microarchitectural components such as pipelines, instruction decoders, execution units, load/store units, and certain cache structures. Exact configuration depends on the CPU design.

A core may support one or multiple hardware thread contexts. If it supports only one context, at any moment the core typically draws instructions from one hardware thread. If it supports SMT, the core can maintain multiple contexts and draw instructions from multiple threads.

### 1.3. Hardware Thread Context

A hardware thread context is the architectural state the CPU needs to continue a thread: program counter, register state, and certain control state. The operating system usually sees each schedulable context as a logical CPU or logical processor.

A CPU with 8 physical cores and 2 hardware threads per core may expose 16 logical processors. The number 16 describes the number of hardware contexts the OS can schedule; it does not mean the CPU has 16 independent physical cores.

Logical processor numbering diagrams in examples are purely illustrative. Actual numbering is presented by firmware and the OS and does not necessarily place two SMT siblings adjacent to each other.

### 1.4. Comparison

| Concept | Managed By | Role |
|---|---|---|
| Software thread | Operating system or runtime | Unit of program work |
| Physical core | Hardware design | Provides pipelines and processing resources |
| Hardware thread context | CPU and operating system | Thread state a core can interleave or concurrently exploit |
| Logical processor | Visible to operating system | Unit the CPU scheduler can pick to run a software thread |

Do not equate the number of software threads, logical processors, and physical cores. They describe different layers.

## 2. Why Does a Core Support Multiple Hardware Threads?

A CPU pipeline can stall even when the program still has many instructions left to execute. Some causes:

- **Data dependency:** a later instruction needs an uncompleted earlier instruction's result.
- **Cache miss:** data is absent from cache and must be fetched from a lower tier.
- **TLB miss or page walk:** address translation is needed before accessing data.
- **Branch misprediction:** the CPU must discard mis-speculated work and refill instructions.
- **Memory ordering or fence:** an instruction must wait on memory ordering constraints.
- **Resource contention:** an instruction lacks a suitable execution unit or queue slot.

If the core has only one hardware thread context, some cycles may produce no useful progress for that thread. With multiple contexts, the CPU can pick instructions from another thread while the first waits.

The goal of hardware multithreading is to raise utilization of available resources by exploiting thread-level parallelism. It does not make an individual instruction run faster on its own and does not eliminate memory latency.

## 3. Types of Hardware Multithreading

Three models are commonly used to explain how a CPU switches among hardware threads:

- Coarse-grained multithreading.
- Fine-grained or interleaved multithreading.
- Simultaneous multithreading (SMT).

Specific names and implementations may differ across architectures; these are conceptual models.

### 3.1. Coarse-Grained Multithreading

Coarse-grained multithreading typically runs one thread on the pipeline for an interval. When that thread hits a long stall, such as a costly cache miss, the CPU switches to another hardware thread.

    Time ---->
    Thread A: A A A A [stall]           A A
    Thread B:                 B B B B B

Advantages:

- Can hide long stalls by running another thread.
- Thread-switching mechanism can be simpler than SMT in some designs.
- An active thread can use most core resources during its slice.

Limitations:

- Does not necessarily exploit short gaps between consecutive instructions.
- Switching threads may require refilling the pipeline or losing some microarchitectural state.
- If no long stall occurs, other threads may get little chance to run.

### 3.2. Fine-Grained or Interleaved Multithreading

Fine-grained multithreading switches threads frequently, potentially every cycle or instruction group. The CPU selects a different thread on consecutive cycles to reduce pipeline stalls caused by a waiting thread.

    Cycle:        1  2  3  4  5  6  7  8
    Thread:       A  B  C  A  B  C  A  B
    Issue slot:   *  *  *  *  *  *  *  *

Advantages:

- Can hide many forms of latency by rotating threads.
- Reduces reliance on a single thread always having ready instructions.
- Can keep the pipeline steadily active when threads exhibit different behaviors.

Limitations:

- A single thread may progress slower because it is only selected in turn.
- If all threads wait on the same resource type, benefit diminishes.
- Requires enough independent threads and hardware state to interleave.

### 3.3. Simultaneous Multithreading (SMT)

SMT allows the CPU to draw instructions from multiple hardware thread contexts in the same cycle. Selected instructions must still satisfy data dependencies, issue width limits, execution ports, and microarchitectural rules.

    One SMT core
    +----------------------------------+
    | Thread A state | Thread B state  |
    +----------------------------------+
             \             /
              \           /
               v         v
          Frontend / Issue logic
                   |
                   v
          Shared execution resources
                   |
                   v
              Cache / Memory

SMT can raise aggregate throughput if one thread does not saturate core resources and another thread fills remaining slots. However, two threads can also contend for execution ports, caches, load/store queues, or memory bandwidth.

### 3.4. Comparing the Models

| Model | Thread Selection Method | Latency-Hiding Opportunity | Same-Cycle Contention Potential |
|---|---|---|---|
| Coarse-grained | Switches on long stalls | Good for long stalls | Usually one thread issues at a time in the simple model |
| Fine-grained | Rotates frequently | Can hide short and long stalls | Usually alternates rather than mixing threads in the same cycle |
| SMT | Can pick instructions from multiple threads in the same cycle | Exploits inter-thread parallelism | Yes, multiple threads share core resources concurrently |

SMT is common in modern server and desktop CPUs, though not every CPU supports or enables SMT. Inspect the processor and OS details on the system in use.

## 4. SMT Is Not the Same as Having Extra Physical Cores

Suppose a CPU has 4 physical cores and 2-way SMT. The operating system may show 8 logical processors.

    Physical core 0: Logical CPU 0, 1
    Physical core 1: Logical CPU 2, 3
    Physical core 2: Logical CPU 4, 5
    Physical core 3: Logical CPU 6, 7

Two logical CPUs in the same pair usually share many resources inside the same physical core. They do not have two completely independent pipelines.

If a workload requires heavy computation on the same type of execution unit, two sibling threads may contend and barely increase throughput. If one thread often waits on cache misses while the other has many independent instructions, SMT can utilize idle resources and improve total throughput.

Performance gains are not fixed. They depend on microarchitecture, instruction mix, working set, thread count, CPU state, and workload.

## 5. Private State and Shared Resources

To run multiple hardware threads, the CPU must keep separate architectural state for each context without duplicating the entire core.

### 5.1. State Typically Maintained Privately

Depending on the architecture, each hardware thread can have private state such as:

- Program counter or instruction pointer.
- Architectural register state.
- Stack pointer and certain control registers.
- Exception/interrupt state needed for the context.
- Partial metadata identifying the thread inside the pipeline.

This state allows the OS to see distinct logical processors and resume the right thread upon scheduling.

### 5.2. Resources That May Be Shared

Resources that can be shared or partitioned among hardware threads:

- Instruction fetch/decode bandwidth.
- Micro-op cache or instruction queue.
- Reorder buffer and scheduler/issue queue.
- Physical register file.
- Execution ports and arithmetic units.
- Load/store queue and miss-status handling resources.
- L1/L2/last-level caches depending on design.
- TLB and page-walk resources.
- Memory controller, interconnect, and DRAM bandwidth.
- Branch prediction structures.

There is no universal sharing table true for every CPU. Some structures are duplicated, some fully shared, and some shared via quotas or dynamic partitioning.

## 6. Frontend Contention: Fetch and Decode

The frontend feeds instructions from the instruction cache or micro-op cache to downstream stages. In an SMT core, multiple threads may need fetch and decode bandwidth simultaneously.

If one thread has frequent branch mispredictions or instruction cache misses, it may consume frontend resources while another thread also needs instructions.

Limits may include:

- Number of instruction bytes or micro-ops fetched in one cycle.
- Number of threads that can be fetched alternately.
- Decode bandwidth.
- Instruction queue capacity.
- Branch prediction and instruction-trace capacity.

If the frontend is the bottleneck, adding hardware threads may not increase throughput. Two threads can compete for instruction fetch and decode bandwidth.

## 7. Backend Contention: Issue and Execution Units

Once instructions are decoded, the CPU must route them to suitable execution units. A core may have multiple ports or execution units for integer, floating-point, vector, load/store, and branch operations.

Two SMT threads issuing many instructions needing a specific port can contend. For example, if both perform heavy vector operations and vector execution units are already saturated, the second thread may merely lengthen queues and slow down both individual threads.

Conversely, if Thread A mostly waits on data while Thread B uses idle execution units, SMT can raise hardware utilization.

### 7.1. Issue Width Does Not Double

If a core can issue at most a given number of micro-ops per cycle, enabling two hardware threads does not automatically double that limit. The scheduler selects a mix of instructions across threads but remains capped by the core's issue width and physical resources.

Thus, SMT increases opportunities to fill vacant slots; it does not turn an N-wide core into a 2N-wide core.

### 7.2. Reorder Buffer and Register File

Out-of-order CPUs use the reorder buffer (ROB), physical register file, and queues to track pending or executed-but-uncommitted instructions.

When multiple threads operate concurrently, these structures may:

- Share capacity among threads.
- Be statically or dynamically partitioned.
- Enforce per-thread limits to preserve fairness.

If one thread occupies many entries or holds resources for long periods, the other thread may have reduced ability to admit instructions into the pipeline. Exact allocation is a microarchitectural choice and cannot be inferred solely from logical CPU count.

## 8. Load/Store, Cache, and TLB Contention

Concurrent threads often contend for memory resources even when their computations are independent.

### 8.1. Load/Store Queue

The CPU tracks pending load/store instructions via structures such as the load queue, store queue, or load/store buffer. The number of memory requests maintained concurrently is finite.

If two threads issue many independent loads, they can exhaust queue entries. New instructions must wait even if DRAM still has bandwidth. If both follow dependent pointer-chasing chains, latency may dominate rather than request count.

### 8.2. Cache Capacity and Cache Bandwidth

Two threads on the same core can share certain cache levels. If their combined working set exceeds effective cache capacity, one thread's lines can evict the other thread's lines.

Consequences:

- Cache misses increase.
- Accesses to L2/LLC/DRAM increase.
- Latency of both threads rises.
- One thread can degrade the other's performance even without writing to the same variables.

Advertised cache size does not mean each thread gets that entire capacity. Caches can be shared across cores or partitioned via hardware/OS mechanisms.

### 8.3. TLB and Page-Walk Resources

The TLB caches virtual address translations. Multiple threads accessing large working sets can contend for TLB entries or page-walk resources. A TLB miss does not always cause a page fault, yet a page-table walk consumes resources and may access memory.

### 8.4. Memory Bandwidth

Cores and hardware threads ultimately share memory controllers and DRAM bandwidth. Once a workload nears the bandwidth limit, adding threads may not increase throughput. It can increase latency due to longer memory queues.

This is a common limit with streaming workloads: multiple threads reading/writing large arrays with few arithmetic operations per byte.

## 9. Shared Last-Level Cache and Memory Hierarchy

On many CPUs, L1 and L2 may be private per core or per hardware thread by design, while the last-level cache (LLC, typically L3) is shared across multiple cores. Exact topology varies across CPU generations.

A shared LLC helps cores exchange data via cache coherence and reuse shared data. However, it also introduces contention:

- Multiple threads scanning large datasets can evict one another from the LLC.
- A workload with a large working set can occupy most of the cache.
- Threads reading a shared dataset can benefit from cache hits.
- Threads writing to many different regions can increase coherence and writeback traffic.

Some platforms offer Cache Allocation Technology or similar mechanisms to partition cache by workload class. Such mechanisms are not present on all CPUs and require specific configuration and measurement.

## 10. Memory Controller, Interconnect, and NUMA

When caches cannot satisfy requests, data must travel through memory controllers and interconnects to DRAM. Multiple cores accessing RAM may share:

- Memory channels.
- Per-channel bandwidth.
- Read/write queues.
- Interconnects between cores, caches, and memory controllers.
- Power and thermal limits.

### 10.1. NUMA

In NUMA systems, memory is divided into nodes close to different CPU groups. A CPU accessing local RAM typically experiences lower latency and higher bandwidth than accessing remote RAM across an interconnect.

If a thread runs on node 0 while its data is allocated on node 1, accesses may traverse inter-node links. Many threads making remote accesses can saturate the interconnect or the target node's memory controller.

### 10.2. First-Touch and Placement

On many Linux NUMA systems, a first-touch policy places physical pages near the node of the CPU performing the first write. If one thread initializes an entire array and other threads then process it in parallel across nodes, the data may all reside on the initializing node.

Locality can be improved by:

- Initializing each partition from the worker expected to process that partition.
- Partitioning data by NUMA node.
- Keeping workers near their data region when locality matters.
- Using an appropriate memory policy when explicit placement is needed.

Avoid rigid hard affinity if workload fluctuates and load balancing is needed. Good locality must be balanced with work distribution flexibility.

## 11. Cache Coherence, False Sharing, and Data Contention

Cache coherence lets cores maintain consistency rules for cache lines when multiple cores read/write the same memory region. However, coordinating line ownership generates traffic and latency.

### 11.1. True Sharing

True sharing occurs when multiple threads access the same variable or logically shared data region. When writes happen, the application needs proper synchronization; cache coherence coordinates cache copies but does not replace mutexes, atomics, or language memory ordering.

For example, multiple threads incrementing a single atomic counter. The program may be correct, yet the cache line holding the counter must transfer ownership across cores, reducing throughput as thread count grows.

### 11.2. False Sharing

False sharing occurs when threads update logically distinct variables that happen to reside on the same cache line. Cache coherence tracks ownership at cache-line granularity, so cores still bounce the line back and forth.

Example:

~~~c
struct Counters {
    long count_a;
    long count_b;
};

struct Counters counters;
~~~

If thread A repeatedly writes `count_a` and thread B writes `count_b`, both fields may lie in the same cache line. Padding or separating counters onto distinct cache-line regions can reduce false sharing, though line size depends on architecture and padding increases memory footprint.

### 11.3. False Sharing Differs from a Data Race

- A data race is a synchronization bug that can corrupt results or produce undefined behavior under the memory model.
- False sharing is a performance issue caused by multiple cores contending for the same cache line.

A program can be free of data races yet still suffer false sharing. Conversely, padding does not fix a data race if threads still access shared data without synchronization.

## 12. Branch Predictors and Frontend State

Some branch prediction and frontend structures may be shared between hardware threads. If two threads have different branch patterns, they can compete for or perturb prediction state depending on the architecture.

Branch misprediction forces the pipeline to discard wrong-path work and refill instructions. For workloads with many hard-to-predict branches, SMT can help when one thread waits for pipeline refill while the other has ready instructions. Yet if both exhibit branch-heavy behavior, they still contend for frontend and execution resources.

Never claim a branch predictor is always shared or always private between SMT siblings. That structure is a microarchitectural detail and can vary across CPUs.

## 13. Power, Thermal, and Frequency Scaling

When multiple threads are active, the CPU consumes more electrical power and generates more heat. Power controllers may adjust clock frequency to stay within thermal, voltage, or power limits.

This creates a trade-off:

- A single active thread can reach high boost clocks.
- Many concurrent threads can lower all-core or package clocks.
- Aggregate throughput can still increase even at lower per-core frequency.
- If thermal or power limits are hit, long benchmarks can yield different results than short ones.

Thus, nominal clock ratings cannot alone predict multithreaded performance. Measure effective clock, temperature, power limits, and throughput over a sufficiently long window.

## 14. How the OS Schedules Software Threads onto Logical Processors

The OS scheduler picks runnable software threads and assigns them to logical processors. On SMT CPUs, two logical processors on the same physical core usually share certain resources. The scheduler must account for topology when deciding where to place threads.

Goals may include:

- Keeping CPUs busy when runnable work exists.
- Balancing load across cores.
- Preserving cache locality and affinity.
- Avoiding unnecessary thread migrations.
- Respecting priority, fairness, and latency.
- Enforcing CPU sets, affinity masks, or process/container quotas.

### 14.1. SMT Siblings

Two logical processors belonging to the same physical core are commonly called SMT siblings. If a CPU-bound thread already saturates most execution resources of a core, placing another heavy thread on its sibling can perform worse than placing it on another idle physical core.

Conversely, if the first thread mostly waits on cache misses or I/O, a second thread on the sibling can use idle resources and boost throughput.

### 14.2. Core Scheduling and Security

Some operating systems have mechanisms or policies to control whether workloads of different trust levels run simultaneously on SMT siblings. The reason is that shared microarchitectural resources can create side-channels.

Risk severity and mitigations depend on the CPU, microcode, OS, and threat model. Disabling SMT can reduce certain shared surfaces yet also reduce throughput or CPU efficiency; this is a security/operations trade-off based on specific requirements.

### 14.3. Affinity and Pinning

CPU affinity restricts or hints which logical processors a thread may run on. Pinning can stabilize benchmarks and keep data near a CPU, but poor pinning can:

- Place multiple heavy threads on the same physical core.
- Leave other physical cores idle.
- Cause remote NUMA accesses.
- Prevent the scheduler from balancing load.

Only pin after understanding topology and having data proving the benefit.

## 15. Inspecting CPU Topology

To know core counts and relationships among logical processors, inspect topology rather than just the total logical CPU count.

### 15.1. Linux

Common commands:

~~~sh
lscpu
lscpu -e
cat /sys/devices/system/cpu/cpu0/topology/thread_siblings_list
~~~

`lscpu` shows sockets, cores, threads, and caches as detected by the kernel. `lscpu -e` maps each logical CPU. `thread_siblings_list` shows logical CPUs sharing a core via Linux sysfs.

### 15.2. Windows

Task Manager can display Cores and Logical processors. Sysinternals Coreinfo can display relationships among logical processors, cores, sockets, and caches.

### 15.3. Do Not Infer from CPU Name

Marketing names or logical processor counts are not enough to know:

- Whether SMT is enabled.
- Which caches are shared.
- Whether all cores are identical.
- Whether the CPU has hybrid performance/efficiency cores.
- Which CPU group a process/container is restricted to.

Inspect topology on the actual deployment machine and check cgroup/CPU sets when running in containers.

Some CPUs use hybrid architectures with different core types, such as performance cores and efficiency cores. Not all core types have identical SMT capabilities or identical per-cycle performance. Hence, total logical processor count does not describe uniform capacity; inspect core types, affinity, and scheduler policies on the specific system.

## 16. Oversubscription and Thread Count

Oversubscription occurs when runnable software threads significantly exceed permitted logical processors. The OS must then time-slice CPU time across threads.

Oversubscription can be useful for workloads whose threads frequently wait on I/O, yet harmful for CPU-bound workloads:

- Context switches increase.
- Cache locality drops.
- Queue and lock contention increase.
- Latency and tail latency rise.
- Thread stack and metadata memory grows.

There is no universal optimal thread-to-CPU ratio. Worker counts should be based on workload type, blocking ratio, CPU quota, physical core count, SMT, and memory bandwidth.

## 17. Throughput, Latency, and Fairness Across Threads

Evaluating multithreading requires distinguishing aggregate performance from per-thread performance.

- **Throughput:** work completed per unit of time.
- **Latency:** time a task or request takes to complete.
- **Fairness:** how evenly resources are shared across threads or tenants.
- **Utilization:** fraction of time a resource is busy.
- **IPC:** instructions retired per cycle, often measured per core or per thread depending on tooling.

SMT can raise aggregate throughput while increasing per-thread latency. For example, two threads sharing one core can complete more total work than one thread alone, yet each individual request takes longer because execution resources are shared.

### 17.1. IPC Is Not the Sole Metric

High IPC shows the CPU retires many instructions per cycle, but does not mean the program finishes faster if:

- The number of instructions required increases.
- Instruction mix changes.
- The CPU runs at a lower frequency.
- Cache misses or memory stalls increase.
- Useful work per instruction decreases.

When comparing SMT, examine cycles, instructions, elapsed time, throughput, and latency together. Also verify whether counters are measured per logical CPU, per core, or per package.

### 17.2. Aggregate IPC vs. Per-Thread IPC

Under SMT, combined retired instructions of two threads can increase while each thread's individual IPC drops. This is not necessarily bad if total throughput is the goal.

If the goal is low latency for a critical workload, adding concurrent threads can worsen results even while aggregate IPC increases.

### 17.3. Fairness

One thread may consume more cache or execution resources than another. The CPU may use dynamic allocation or per-thread caps to prevent one thread from monopolizing all resources, though fairness behavior depends on microarchitecture.

At the OS level, the CPU scheduler also divides CPU time among threads. Fairness in CPU time does not guarantee fairness in cache or DRAM bandwidth.

## 18. Performance Models and Scaling Limits

In the ideal case, if work is completely parallel and resources are independent, P workers could reduce runtime close to T1/P. Reality involves serial sections, synchronization, contention, and overhead.

A conceptual model:

\[
T(P) \approx \frac{W}{P} +
T_{\text{serial}} +
T_{\text{sync}} +
T_{\text{contention}} +
T_{\text{memory}}
\]

Terms can overlap and the formula is not an exact predictor. Its purpose is to remind us that increasing P does not merely shrink W/P; it can also increase other costs.

### 18.1. Amdahl's Law

If fraction f of a program is strictly serial, ideal speedup is bounded by:

\[
S(P) \leq \frac{1}{f + \frac{1-f}{P}}
\]

SMT does not eliminate serial sections. If the bottleneck sits in code running on a single thread, adding hardware contexts helps little.

### 18.2. Contention Curves Scaling Downward

As thread count grows:

1. Initially, extra cores process additional independent work.
2. Then caches, memory controllers, locks, or execution units begin contending.
3. Throughput grows slower than thread count.
4. Once resources saturate, throughput plateaus.
5. If contention and overhead keep rising, throughput can decline.

This is why scaling curves are typically sublinear.

### 18.3. Strong Scaling and Weak Scaling

- **Strong scaling:** hold total problem size fixed and increase worker count. The goal is finishing the same work faster.
- **Weak scaling:** increase problem size proportionally with worker count, keeping work per worker roughly constant. The goal is maintaining completion time as problem scale grows.

SMT can assist certain weak-scaling workloads by hiding more latency, yet if bandwidth or cache is already saturated, adding hardware threads still cannot sustain linear scaling.

## 19. When Does SMT Help and When Can It Hurt?

### 19.1. Workloads Likely to Benefit

SMT generally has a chance to improve throughput when:

- One thread frequently stalls on cache misses or long dependencies.
- Threads have complementary instruction mixes.
- One thread underutilizes execution units needed by the other thread.
- Independent instructions exist, yet one thread lacks sufficient memory-level parallelism.
- Combined working set still fits within remaining cache and bandwidth headroom.

For instance, thread A mainly runs integer ops while thread B uses other resources; or A suffers memory stalls while B has ready instructions. Exact effectiveness depends on the CPU.

### 19.2. Workloads That May Not Benefit

SMT may provide little gain or slow things down when:

- One thread already saturates the core's execution units.
- Both threads heavily use the same vector/FP units.
- Both scan large datasets and already saturate memory bandwidth.
- Combined working set exceeds effective cache capacity.
- Both threads contend on the same cache lines or locks.
- Individual request latency matters more than aggregate throughput.

### 19.3. SMT Is Not a Free Speedup Switch

SMT provides extra opportunities to use core resources, but does not double every resource. Look at metrics for the target workload and CPU rather than applying a fixed speedup factor across all programs.

## 20. Examples: CPU-Bound and Memory-Bound

### 20.1. CPU-Bound

An arithmetic-heavy workload operating on cache-resident data can saturate execution units. If two threads share the same instruction mix, SMT may slow each thread down while raising aggregate throughput only slightly.

If two threads use different execution unit types, they can complement each other and boost throughput. This depends on compiler code generation and CPU issue capabilities.

### 20.2. Memory-Bound

A workload reading large arrays can saturate DRAM bandwidth. As threads increase, throughput can plateau. Adding SMT siblings does not add extra RAM channels.

If the workload is latency-bound due to dependent loads, SMT can help hide some latency by running another thread. However, if all threads wait on the same memory controller or interconnect, gains diminish.

### 20.3. Lock-Bound

A workload with long critical sections or many threads updating one counter can be limited by locks and cache coherence. SMT does not make critical sections vanish; adding threads can increase wait times and context switching.

Optimization usually focuses on reducing shared state, using local accumulation followed by reduction, partitioning data, or shortening lock hold times.

## 21. C Example: Multiple Workers and Sharing Limits

The code below illustrates workers summing disjoint ranges of an array. This is a simple streaming workload that can become memory-bandwidth-bound when worker count grows large enough.

~~~c
#include <pthread.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct {
    const uint64_t *data;
    size_t begin;
    size_t end;
    uint64_t sum;
} Worker;

static void *sum_range(void *arg) {
    Worker *worker = (Worker *)arg;
    uint64_t local = 0;

    for (size_t i = worker->begin; i < worker->end; ++i) {
        local += worker->data[i];
    }

    worker->sum = local;
    return NULL;
}

int main(void) {
    const size_t n = 64UL * 1024 * 1024;
    const size_t workers_count = 4;
    uint64_t *data = malloc(n * sizeof(*data));
    pthread_t *threads = calloc(workers_count, sizeof(*threads));
    Worker *workers = calloc(workers_count, sizeof(*workers));

    if (!data || !threads || !workers) {
        perror("allocation");
        return 1;
    }

    for (size_t i = 0; i < n; ++i) {
        data[i] = (uint64_t)(i & 1023);
    }

    for (size_t t = 0; t < workers_count; ++t) {
        size_t begin = n * t / workers_count;
        size_t end = n * (t + 1) / workers_count;
        workers[t] = (Worker){data, begin, end, 0};
        pthread_create(&threads[t], NULL, sum_range, &workers[t]);
    }

    uint64_t total = 0;
    for (size_t t = 0; t < workers_count; ++t) {
        pthread_join(threads[t], NULL);
        total += workers[t].sum;
    }

    printf("sum = %llu\n", (unsigned long long)total);
    free(workers);
    free(threads);
    free(data);
    return 0;
}
~~~

The example shows each worker writing its result to a separate structure before the main thread sums results after joining. It avoids having all workers update the same sum variable inside the loop.

The snippet omits detailed error checking for `pthread_create` and `pthread_join`. Production programs must check all return codes and clean up resources properly if creation fails.

### 21.1. Varying Worker Count

Try setting `workers_count` to 1, 2, 4, 8, or counts suited to your CPU. Record:

- Total runtime.
- Throughput in bytes/second.
- CPU utilization.
- Memory bandwidth if supported by tooling.
- Number of physical cores and logical processors permitted.

If throughput stops rising as workers increase, DRAM bandwidth may be saturated. If runtime spikes sharply, check oversubscription, NUMA placement, and background load.

## 22. False Sharing Example and Mitigation

Suppose each worker increments its own counter. If counters sit adjacent in memory, they may share a cache line:

~~~c
struct Counter {
    uint64_t value;
};

struct Counter counters[8];
~~~

One way to try reducing false sharing is spacing counters apart by a stride matching the machine's cache line. Avoid hardcoding 64 bytes for every platform if code must be portable; use architecture-configured constants or appropriate alignment APIs.

Then benchmark two versions:

- Adjacent counters.
- Padded/aligned counters to reduce cache-line sharing.

If the workload is too small or the compiler/CPU lays things out differently than expected, padding might not help. Measure across multiple runs and inspect actual memory layout.

## 23. Benchmarking SMT Fairly

To know whether SMT helps a workload, compare configurations under equivalent conditions.

### 23.1. Configurations to Compare

1. One worker on one physical core.
2. One worker per physical core.
3. Two workers on the same SMT physical core.
4. One worker per available logical processor.
5. SMT enabled and disabled if the platform permits safe toggling.

Not all systems allow toggling SMT at runtime. If firmware/BIOS changes are required, follow machine administration procedures; never alter production environments solely to run benchmarks.

### 23.2. Controlling Topology and Affinity

- Identify which logical CPUs are SMT siblings.
- Do not compare two threads on the same core against two threads on two distinct cores without stating it explicitly.
- Record CPU sets and container quotas.
- Pin or control affinity when the goal is microarchitectural benchmarking.
- Verify NUMA placement of data.

### 23.3. Controlling the Workload

- Use identical input data.
- Separate initialization time from processing time if not part of the workload.
- Warm up and run long enough to observe steady state.
- Repeat multiple times and report median, p95, or variance.
- Verify output results so every configuration does the exact same work.
- Record compiler flags, runtime, kernel, CPU model, and SMT state.

### 23.4. Metrics to Collect

- Elapsed time and throughput.
- Latency p50/p95/p99 for request-based workloads.
- Instructions, cycles, and IPC.
- Cache references/misses and TLB misses.
- Context switches and CPU migrations.
- Memory bandwidth and remote NUMA traffic if applicable.
- CPU frequency, temperature, and power if tooling supports it.

No single counter explains every case. Performance counters can vary in name and counting semantics by CPU; read architecture documentation.

## 24. Observation Tools

### 24.1. Linux

~~~sh
lscpu
lscpu -e
taskset -pc <PID>
perf stat -e cycles,instructions,cache-references,cache-misses \
  ./program
~~~

`lscpu` and `lscpu -e` show topology. `taskset` displays or sets process affinity. `perf stat` collects counters supported by the CPU and kernel.

Generic counters like `cache-misses` may not reflect the same cache level or definition across all microarchitectures. For deep analysis, select events specific to the target CPU.

### 24.2. Windows

Task Manager displays logical processors and CPU utilization. Resource Monitor and Performance Monitor can inspect CPU, context switches, processor queues, and certain cache/memory counters depending on the system.

Sysinternals Coreinfo shows processor, core, logical processor, and cache topology. Windows Performance Recorder/Analyzer can analyze scheduling and contention in deeper detail.

## 25. Optimization Directions by Bottleneck Type

| Observed Bottleneck | Common Optimization Direction |
|---|---|
| Saturated execution units | Optimize instruction mix, vectorization, or work distribution |
| Cache misses rise as threads increase | Improve locality, shrink working set, partition data |
| Saturated DRAM bandwidth | Reduce bytes transferred, increase cache reuse, avoid adding futile threads |
| Rising TLB misses | Improve page locality, check layout and page size |
| Lock contention | Shrink critical sections, local accumulation, sharding |
| False sharing | Padding/alignment or per-worker counters |
| Remote NUMA accesses | First-touch and per-node partitioning |
| Oversubscription | Reduce workers, use bounded thread pools |
| Contending SMT siblings | Try placing heavy workloads on distinct physical cores |
| Single-thread latency rises under SMT | Prioritize latency or limit concurrent workloads |

## 26. Common Misconceptions

- **A logical processor is not a physical core.** SMT can expose multiple logical CPUs on the same core.
- **SMT does not double all resources.** Many core structures remain shared or partitioned.
- **Many software threads do not mean many simultaneously running threads.** They may wait or time-slice via the OS scheduler.
- **SMT does not make a single thread twice as fast.** It mainly increases chances to exploit resources when one thread leaves slots unused.
- **Higher aggregate throughput does not mean lower per-thread latency.** The two goals can trade off against each other.
- **High CPU utilization does not prove the CPU is doing useful work.** Threads may spin or wait on locks.
- **Two SMT siblings are not equivalent to two separate cores.** They share microarchitectural resources.
- **RAM bandwidth does not increase just by enabling SMT.** Memory controllers and RAM channels remain physically bounded.
- **Cache coherence does not replace synchronization.** It does not fix data races on its own.
- **False sharing is not a data race.** It is performance contention at cache-line granularity.
- **Affinity can aid locality yet can also cause load imbalance.**
- **Optimal worker count depends on workload and quota.** There is no universal rule to always set workers equal to logical processor count.
- **Disabling SMT is not a default solution.** Weigh threat model, latency, and throughput.

## 27. Self-Check

1. How do software threads, physical cores, and hardware thread contexts differ?
2. Why can a core maintain multiple hardware thread contexts?
3. How do coarse-grained, fine-grained, and simultaneous multithreading differ in selecting instructions?
4. Why is SMT not equivalent to having an extra physical core?
5. Which state must be private per hardware thread and which resources can be shared?
6. How do frontend contention and backend contention differ?
7. How can the ROB, register file, execution ports, and load/store queue limit SMT?
8. Why can two threads streaming data saturate memory bandwidth?
9. How can a shared LLC and TLB create contention?
10. How do NUMA and first-touch affect multithreaded performance?
11. How do true sharing and false sharing differ?
12. Why can aggregate throughput rise while per-thread latency rises?
13. How do Amdahl's Law and resource contention limit scaling?
14. When can SMT help a workload and when can it slow it down?
15. How does the OS scheduler use topology and affinity?
16. What costs does oversubscription incur?
17. Which factors must be controlled to benchmark SMT fairly?
18. When throughput stops increasing, which counters and bottlenecks should be checked?

Once able to answer these questions, the learner can describe how multiple hardware threads share a core, distinguish latency-hiding benefits from resource limits, explain contention in pipelines/caches/memory/NUMA, and evaluate SMT via throughput, latency, IPC, and controlled benchmarks.

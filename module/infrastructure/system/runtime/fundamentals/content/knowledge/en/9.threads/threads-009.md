# Binding Work to Specific Threads or Processors

## Learning Objectives

In the **Execution Threads** chapter of **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Languages**, this lesson helps you:

1. Distinguish **binding a task to an execution thread** from **restricting a thread to run on one or a group of processors**.
2. Understand the roles of the scheduler, threads, worker pools, CPU affinity, and mechanisms preserving state continuity.
3. Recognize when binding reduces context switching, improves locality, or satisfies API requirements; and when it reduces load-balancing capability.
4. Analyze differences between physical cores, logical CPUs, sockets, and NUMA nodes before choosing processors.
5. Evaluate binding via measurements and choose the minimal binding level meeting system requirements.

> **Scope:** "Runtime" in this lesson refers to the execution environment of **programs and software in general**, not a specific language's runtime. Concepts of thread, task, worker, processor, and scheduler are explained at the system level. API names illustrate platform approaches; do not assume every runtime shares identical threads, CPU affinity, or scheduling models.

## 1. What Does Binding Work Mean?

A program can divide work into many small units. Each unit must be executed by an execution mechanism: an OS thread, a runtime worker, a processor, or a dedicated device. **Work binding (binding/affinity)** specifies where work is allowed or preferred to run, or keeps work tied to a specific execution context.

Examples:

- A UI task must run on the **UI thread** because only that thread is allowed to update UI state.
- A coroutine needs to resume on the **same worker thread** because it uses thread-local state or a thread-bound API.
- A compute worker is restricted to run on **a group of logical CPUs** to improve locality or avoid certain other CPUs.
- A signal-processing task needs to be dispatched to a **dedicated processor** such as a DSP or GPU per the device model.

All these examples concern "where it runs," yet binding occurs at **different layers**. Merging them into a single concept easily leads to misunderstanding configuration effects.

## 2. Distinguishing Task-to-Thread and Thread-to-Processor

First, separate three entities:

| Entity | Role | Question |
| --- | --- | --- |
| **Task / work** | Logical unit to complete; can be a request, job, coroutine, or compute step | Which work needs to be performed? |
| **Thread** | Execution context with private state, scheduled by a scheduler; can be an OS thread or worker thread per runtime model | Who is executing that work? |
| **Processor** | Hardware resource executing instructions; in CPU affinity context, typically logical CPUs seen by the OS | Which CPUs is the thread allowed or preferred to run on? |

Two primary binding types:

### A. Binding a Task to a Thread

**Task-to-thread binding** stipulates that a task must run on a specific thread or a defined group of threads. The goal is usually preserving context, state, or operation ordering.

Example: an API may only be called from the thread that created the object; a UI task must return to the main/UI thread; a coroutine is kept on a designated executor/thread.

### B. Binding a Thread to a Processor

**Thread-to-processor affinity** restricts a thread to one or a group of allowed logical CPUs. The scheduler still decides when the thread runs; affinity only restricts the valid CPU set.

Example: worker thread T is only permitted to run on logical CPUs 2 and 3. It can alternate between those two CPUs; that configuration **does not mean** T is hard-locked to CPU 2.

### Two-Layer Diagram

~~~mermaid
flowchart TB
    A["Task A"] -->|"dispatched to"| T1["Thread 1"]
    B["Task B"] -->|"dispatched to"| T2["Thread 2"]
    C["Task C"] -->|"bound to same worker"| T1
    T1 -->|"CPU affinity: {CPU 2, CPU 3}"| P23["Logical CPU 2 or 3"]
    T2 -->|"CPU affinity: {CPU 0}"| P0["Logical CPU 0"]
    P23 --> H["CPU Hardware"]
    P0 --> H
~~~

The diagram shows two independent decisions: the runtime or application picks the thread to run the task; the OS scheduler picks a logical CPU for the thread within the allowed CPU set. Binding a task to Thread 1 **does not automatically** mean Thread 1 runs on only one specific CPU.

## 3. Processors Have Multiple Levels

In casual conversation, "CPU," "core," and "processor" are sometimes used interchangeably. When configuring affinity, you must identify the exact object numbered by the operating system.

| Concept | Meaning | What to note |
| --- | --- | --- |
| **CPU package / socket** | Physical processor package mounted on the motherboard | A system may have one or multiple sockets. |
| **Physical core** | Independent hardware execution unit inside a package | One core can expose multiple logical CPUs if SMT is supported. |
| **Logical CPU** | Execution unit typically seen by the OS scheduler onto which threads are scheduled | One core can have multiple logical CPUs; two logical CPUs on the same core share certain resources. |
| **NUMA node** | Group of CPUs and memory with relatively local access characteristics | Accessing memory on another node can have different latency/bandwidth. |
| **Accelerator** | Specialized processing device such as GPU, DSP, or NPU | Usually has its own runtime, queues, and memory model; not a logical CPU in standard affinity masks. |

Illustrative example of a machine with 2 sockets, 4 physical cores per socket, 2 logical CPUs per core:

~~~text
Socket 0                         Socket 1
  Core 0: CPU 0, CPU 1             Core 4: CPU 8, CPU 9
  Core 1: CPU 2, CPU 3             Core 5: CPU 10, CPU 11
  Core 2: CPU 4, CPU 5             Core 6: CPU 12, CPU 13
  Core 3: CPU 6, CPU 7             Core 7: CPU 14, CPU 15

  NUMA node 0                      NUMA node 1
  Local memory                     Local memory
~~~

This is only a hypothetical diagram. CPU ID ordering, core numbering, NUMA nodes, and sockets have **no fixed rule** across machines. Read the topology provided by the OS rather than guessing from CPU counts or ID order.

## 4. What Does the Scheduler Decide?

In multithreaded systems, tasks generally do not directly "claim a CPU." A runtime may select a task to place on a worker thread; the OS scheduler then chooses which thread runs on which logical CPU.

~~~mermaid
flowchart TD
    Q["App/runtime task queue"] --> R["Runtime scheduler"]
    R --> W["Worker / OS thread"]
    W --> S["OS scheduler"]
    S --> C{"Valid logical CPU<br/>per affinity & topology"}
    C --> P["Selected logical CPU"]
    P --> X["Execute instructions"]
    X -->|complete / wait / preempted| W
~~~

In a simple system, an application may run one thread directly without a separate task scheduler. In runtimes with worker pools, the runtime scheduler manages tasks while the kernel manages OS threads. Two scheduling layers can coexist.

### Binding Does Not Replace the Scheduler

- Affinity does not decide **when** a thread runs; it restricts or hints **where** it runs.
- A thread with affinity to a busy CPU still has to wait.
- A task bound to a thread does not mean that thread gets an exclusive CPU.
- CPU affinity does not automatically grant high priority, deadlines, or real-time guarantees.
- The scheduler can migrate a thread among permitted CPUs when load balancing is needed.

## 5. Binding a Task to a Specific Thread

A task may need to remain on one thread because that thread owns state or resources that cannot be used arbitrarily from another thread.

### Common Reasons

| Reason | Example | Why thread binding is needed |
| --- | --- | --- |
| **Thread-local state** | A library keeps session state in thread-local storage | Task needs to read/write the state bound to the thread that set it up. |
| **Thread-affine API** | UI toolkits, certain graphics APIs, or objects callable only from their creating thread | Calling from another thread may violate the contract or be unsafe. |
| **Specific event loop** | Task needs to register callbacks into a single thread's event loop | Callbacks must run inside the loop owning those events. |
| **Operation ordering** | A sequence of operations on a device or session requires sequential execution | Keeping the same executor preserves ordering and local state. |
| **Avoiding logical context switches** | A long task with worker-bound state | Reduces migrating state between workers, if the cost is truly significant. |

### Example: UI Thread

An application has a UI thread and multiple background tasks:

~~~mermaid
flowchart LR
    U["UI thread"] -->|"update widget"| G["User Interface"]
    W["Worker thread"] -->|"compute / read file"| D["Background result"]
    D -->|"send message / dispatch"| U
~~~

The worker can compute and read files, yet when updating widgets it must send a message back to the UI thread. This is **task-to-thread** binding: update operations are dispatched to the thread owning the UI.

If a worker modifies the UI directly from a background thread, the outcome can be race conditions, assertion failures, or crashes depending on the framework. Binding operations to the right thread adheres to API contracts; it is not a CPU optimization trick.

### Async Tasks and Worker Threads

A coroutine or async task does not necessarily own an OS thread for its entire lifetime. It may:

- Start on worker A.
- Pause to wait on I/O.
- Be resumed by the scheduler on worker B.

This is usually valid if the task does not depend on thread-bound state. If the task holds a thread-affine resource, the runtime must provide **thread confinement**, a specific executor, or a region where migration is disallowed.

~~~text
Unpinned task:
    run on worker A -> await I/O -> resume on worker B

Task pinned to worker A:
    run on worker A -> await I/O -> routed back to worker A
~~~

Pinning tasks can reduce scheduler flexibility. If worker A is blocked for long, the task may wait even while worker B sits idle. Use pinning only when resource contracts or measurements show it is necessary.

## 6. Binding a Thread to Specific CPUs: CPU Affinity

**CPU affinity** specifies the set of logical CPUs on which a thread or process is allowed to run. In many OSes, affinity can be set per thread; some APIs also allow setting it per process or applying constraints externally.

Example:

~~~text
Worker A: allowed CPUs = {2}
Worker B: allowed CPUs = {3}
Worker C: allowed CPUs = {2, 3}
~~~

Worker A can only be scheduled onto logical CPU 2. Worker C is allowed to run on CPU 2 or 3; the scheduler retains the right to pick either based on system state.

### An Affinity Mask Is Not a Reservation

A mask `{2, 3}` states that the thread is allowed to run on CPUs 2 and 3. It does **not** state:

- CPUs 2 and 3 serve only that thread.
- The thread always runs immediately when work arrives.
- Those two CPUs do not run other threads.
- The thread has higher priority.
- The thread will not be preempted or wait on I/O.
- Logical CPUs 2 and 3 are two separate physical cores.

To reserve CPUs or control interference, look into cpusets/cgroups, processor sets, scheduling policies, system configuration, IRQs, and other processes. Even when restricting a thread to a single logical CPU, that CPU can still share hardware resources with its sibling logical CPU or experience system interrupts.

### Hard Affinity vs. Preferred Placement

Some platforms distinguish:

- **Hard affinity / allowed CPU set:** the thread is only allowed to run on the specified CPU set.
- **Preferred/ideal processor:** hints the scheduler to favor a CPU or group of CPUs, yet the scheduler may still choose elsewhere.

Do not confuse "prefer running on CPU X" with "forbid running on all other CPUs." API names and behaviors vary by OS.

## 7. NUMA and Memory Locality

On multisocket or multi-NUMA-node machines, CPU accesses to local memory generally exhibit different characteristics than accesses to memory on another node. If a worker repeatedly processes data allocated near one node, keeping that worker near that node can improve locality.

~~~mermaid
flowchart LR
    subgraph N0["NUMA node 0"]
        C0["CPUs 0-3"]
        M0["Memory 0"]
        C0 <-->|"local access"| M0
    end
    subgraph N1["NUMA node 1"]
        C1["CPUs 4-7"]
        M1["Memory 1"]
        C1 <-->|"local access"| M1
    end
    C0 <-->|"interconnect<br/>remote access"| M1
    C1 <-->|"interconnect<br/>remote access"| M0
~~~

Binding a thread to CPUs without considering where memory is allocated can **miss the goal**. For instance, a worker is pinned to node 1, yet large data was allocated and first-touched on node 0; the worker still incurs remote memory access.

A NUMA-aware strategy typically coordinates:

1. Select a CPU group suited to the data or device.
2. Allocate/touch memory pages per an appropriate NUMA policy.
3. Place workers processing that data on the same node when possible.
4. Measure remote memory access, bandwidth, cache misses, and latency.

This is a topology- and load-dependent optimization. If data is broadly shared, threads migrating across nodes may cause negligible issues; if workloads shift constantly, overly tight pinning can cause load imbalance.

## 8. Benefits and Costs of Binding

| Goal | Potential benefit | Cost / risk |
| --- | --- | --- |
| Preserving thread-local state | Avoids moving or re-establishing state | Fewer workers can handle the task; task easily bottlenecks on chosen thread |
| Complying with thread-affine APIs | Avoids wrong-thread API calls, preserves order | Must dispatch via queue; target thread can become a bottleneck |
| Cache locality | Can reuse CPU cache when thread stays on same CPU | Restricting scheduler can increase wait times if CPU is busy |
| NUMA locality | Can reduce remote memory access | Must coordinate CPU and memory placement; data might switch nodes |
| Avoiding specific CPUs | Reduces contention with CPUs reserved for other tasks | Can concentrate load onto remaining CPUs |
| Workload stability | Helps bound execution scope and investigate behavior | Does not automatically guarantee deadlines, fairness, or better performance |

**Pinning is not inherently faster.** It can cut migrations and improve locality in suitable workloads, yet can also cause hotspots, leave other CPUs idle while pinned CPUs overload, or reduce work-stealing effectiveness.

### Load Imbalance Example

Suppose there are 4 workers and 4 logical CPUs. If all workers are pinned to CPU 0:

~~~text
CPU 0: W1 + W2 + W3 + W4  -> long queue
CPU 1: idle
CPU 2: idle
CPU 3: idle
~~~

Binding has stripped the scheduler of its ability to distribute workers to other CPUs. If the goal was merely reducing migrations, this configuration can backfire. A multi-CPU affinity mask or letting the scheduler decide freely may make more sense.

## 9. Common Deployment Patterns

### Pattern A — Task Bound to a Dedicated Thread

A thread is created to serve one stateful job type, such as UI handling or device communication:

~~~text
Producer -> queue -> Dedicated thread -> Device/API
~~~

The upside is easy control over ordering and state. The cost is the thread may sit idle for long stretches, and one error/infinite wait can block all subsequent work. If the API allows multiple threads, a worker pool may be more efficient.

### Pattern B — Worker Pool with Unpinned Tasks

Many tasks enter a shared queue; idle workers pull the next task:

~~~mermaid
flowchart TB
    Q["Task queue"] --> S["Scheduler"]
    S --> W1["Worker 1"]
    S --> W2["Worker 2"]
    S --> W3["Worker 3"]
    W1 --> Q
    W2 --> Q
    W3 --> Q
~~~

This model aids load balancing and avoids creating a thread per task. Tasks may run on different workers after suspending, depending on the runtime. It suits independent work not relying on specific thread state.

### Pattern C — Worker Pool with Affinity

The pool still has multiple workers, yet each worker is restricted to a CPU group:

~~~text
Task queue
   |                 |
Pool A               Pool B
   |                 |
Workers 1, 2         Workers 3, 4
CPUs {0, 1}          CPUs {2, 3}
   |                 |
NUMA node 0          NUMA node 1
~~~

This model can fit when data or devices are partitioned by node. However, a strategy is needed to route tasks to the right pool; sending a task to the wrong pool can degrade locality instead of improving it.

### Pattern D — Tasks Offloaded to an Accelerator

A compute task can be sent to a GPU/DSP/NPU instead of a CPU:

~~~text
CPU task
   -> prepare data / command
   -> accelerator queue
   -> GPU/DSP executes
   -> synchronize / receive result
~~~

This is **selecting an execution device**, not CPU affinity. Accelerators have their own memory, queues, drivers, and synchronization rules. The CPU thread submitting the job is still scheduled onto logical CPUs; device work executes under the accelerator's model.

## 10. Platform Configuration and API Examples

The examples below illustrate approaches. Specific APIs, required privileges, and semantics may vary by OS version, architecture, and runtime.

### Linux / POSIX

- Linux can set thread affinity with APIs like **pthread_setaffinity_np** or task/process affinity with **sched_setaffinity**.
- These APIs use CPU sets/masks; CPU IDs are system logical CPUs.
- In container environments, cpusets/cgroups may restrict the CPUs a process is permitted to use. Effective CPUs may be the intersection of container limits and thread affinity.
- APIs suffixed with **np** are non-portable; do not treat them as portable POSIX APIs.

Conceptual example:

~~~c
// Linux illustration; check errors and CPU limits in real programs.
cpu_set_t allowed;
CPU_ZERO(&allowed);
CPU_SET(2, &allowed);
CPU_SET(3, &allowed);

pthread_setaffinity_np(thread, sizeof(allowed), &allowed);
~~~

This snippet restricts the thread to logical CPUs 2 and 3, not selecting a physical core by name. Verify that CPUs 2/3 actually exist and are permitted by the environment's cpuset.

### Windows

- **SetThreadAffinityMask** sets an affinity mask for a thread within the relevant processor group.
- **SetThreadGroupAffinity** specifies group and mask when working across processor groups.
- **SetThreadIdealProcessorEx** sets an ideal/hinted CPU for the scheduler, not equivalent to a hard restriction like an affinity mask.
- On systems with more than 64 logical processors, pay attention to **processor groups** and group-aware APIs; do not assume a single 64-bit mask covers the whole machine.

### macOS and Other Systems

Not every platform offers mechanisms to pin threads to logical CPUs the way Linux or Windows does. Some APIs provide affinity tags, QoS, or scheduling hints by resource group; these are not necessarily hard CPU affinity. Use mechanisms documented by the OS and avoid inferring from the word "affinity."

### Accelerators

GPUs/DSPs/NPUs are typically chosen via device APIs or runtimes. Selecting a device, queue, or stream is not setting CPU affinity for the calling thread. Buffer lifetimes, synchronization, data transfers, and device errors must be managed per separate contracts.

## 11. Measuring Before and After Pinning

Do not enable affinity simply because it exists as an option. Identify the phenomenon needing improvement and measure under the same workload.

| Metric | Question answered |
| --- | --- |
| **Throughput** | Did completed jobs per unit time increase? |
| **Latency p50/p95/p99** | How did typical latency and tail latency change? |
| **CPU utilization per logical CPU** | Is one CPU overloaded while others sit idle? |
| **Context switches / CPU migrations** | Are threads migrating CPUs or switching context excessively? |
| **Cache misses / cache hit rate** | Did locality improve or degrade? |
| **NUMA local/remote access** | Are threads making heavy remote memory accesses? |
| **Queue depth / run queue** | Is work waiting at the app scheduler or the OS scheduler? |
| **Power / temperature / throttling** | Is pinning creating local thermal hotspots or clock throttling? |

### Testing Procedure

1. Measure a baseline with the default scheduler, recording topology and actual CPU limits.
2. Identify which layer is being bound: task-to-thread, thread-to-CPU, or task-to-accelerator.
3. Change one factor at a time; start with a wider CPU set or preferred processor if the goal is solely locality.
4. Run identical data, identical load levels, warm-up periods, and multiple iterations.
5. Compare throughput, latency, CPU load distribution, and locality metrics.
6. Test scenarios with busy CPUs, blocked threads, task bursts, and shifting memory nodes.
7. Keep the configuration only when gains are consistent and do not violate fairness/latency requirements of other workloads.

If performance improves in a small microbenchmark yet drops when multiple processes run concurrently, the configuration may be locally optimizing at the expense of the whole system.

## 12. Common Design Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Pinning all workers to a single CPU | One CPU becomes a bottleneck, others idle | Distribute workers, widen affinity, or drop pinning |
| Confusing logical CPU with physical core | Two workers assumed independent share core/SMT resources | Inspect topology before grouping |
| Binding task to thread while task waits indefinitely on it | Co-resident tasks on the thread stall | Avoid blocking, use async properly, or split dedicated thread |
| Pinning thread to CPU node while data sits on another NUMA node | Remote memory accesses | Coordinate CPU affinity and memory placement |
| Treating preferred processor as a hard guarantee | Thread can still run on other CPUs | Use hard affinity API if genuinely needed and supported |
| Assuming affinity is CPU reservation | Contention with other threads/processes still occurs | Use isolation/quota/reservation mechanisms if needed |
| Hardcoding CPU IDs across all machines | CPU might not exist or sit on another node | Detect topology and configure per environment |
| Pinning impairs work stealing | Queue imbalance and rising latency | Partition tasks sensibly, use soft affinity or fitting scheduler |
| Assuming CPU affinity guarantees real-time | Deadlines can still miss due to preemption, IRQ, I/O, or priority | Design full real-time policies and measure worst-case latency |

## 13. Decision Method for Binding Level

Answer these questions in order:

1. **Is there a mandatory functional requirement?** If an API may only be called from one thread, satisfy thread affinity before optimizing performance.
2. **Which state depends on the thread?** Thread-local data, lock ownership, event loop, context, or device resources?
3. **Can state be decoupled from the thread?** If switching to message passing or explicit context works, tasks gain flexibility.
4. **Is there evidence that CPU migration or locality is a bottleneck?** Without measurements, there is no basis to pin CPUs.
5. **What topology is running?** How do logical CPUs, physical cores, SMT siblings, sockets, and NUMA nodes relate?
6. **What is the effective CPU set?** Account for affinity, cpuset/container limits, processor groups, and system policies.
7. **How does binding affect other tasks?** A pinned worker can starve another queue of CPU.
8. **Can soft binding be used?** Preferred processors, NUMA-aware scheduling, or worker partitioning may suffice.
9. **How will results be measured and rolled back?** Record baseline configuration, latency, throughput, and per-CPU load.

A practical rule: **use task-to-thread binding when thread contracts must be preserved; use CPU affinity when backed by measured topology/locality or isolation reasons; avoid hard binding just to "see if it runs faster."**

## 14. Self-Check Exercises

**Question 1.** A task is bound to the UI thread. Does that mean the UI thread runs only on logical CPU 0?

**Suggested answer:** No. Task-to-thread binding chooses the executing thread; the OS can still schedule the UI thread on any CPU in its permitted CPU set.

**Question 2.** A worker thread has affinity mask `{2, 3}`. Can it run concurrently on both CPU 2 and CPU 3?

**Suggested answer:** No. A single thread at any instant executes on at most one logical CPU; the mask permits the scheduler to choose CPU 2 or 3 at different times.

**Question 3.** Does CPU affinity guarantee a thread runs immediately when work arrives?

**Suggested answer:** No. The thread still waits on the scheduler, idle CPUs, priority, and other conditions. Affinity only restricts or hints where it runs.

**Question 4.** A coroutine resumes on another worker after awaiting. Is this always a bug?

**Suggested answer:** No. If the coroutine does not depend on thread-local state or thread-affine APIs, migration can be completely valid. If it does depend on them, an appropriate executor or pinning mechanism is needed.

**Question 5.** Why can pinning a worker to CPUs on NUMA node 1 while allocating data on node 0 hurt performance?

**Suggested answer:** The worker may access memory remotely across the interconnect, increasing latency or reducing bandwidth. Memory placement and CPU affinity should be coordinated.

**Question 6.** There are two logical CPUs on the same physical core. Is pinning two workers to those two logical CPUs equivalent to using two independent cores?

**Suggested answer:** No. The two logical CPUs may share execution/cache resources of the core; performance depends on workload and SMT.

**Question 7.** Does a Windows API setting an ideal processor guarantee the thread won't run on other CPUs?

**Suggested answer:** No. Ideal processor is a hint to the scheduler; distinguish it from affinity mask/group affinity which restricts allowed execution CPUs.

**Question 8.** When should CPU pinning be removed?

**Suggested answer:** When there is no measurable improvement, workloads shift frequently, pinning causes load imbalance, lowers throughput, or increases latency for other tasks.

## 15. Key Takeaways

**Binding tasks to threads** and **binding threads to processors** are two decisions at two different layers. The first typically aims to preserve state or API contracts; the second restricts or hints where the scheduler runs a thread. CPU affinity is not a reservation, does not guarantee immediate execution, and does not automatically provide real-time guarantees.

Before binding, understand CPU topology, NUMA, and the scheduler, then measure migration, locality, throughput, and latency. Keep binding at the minimal level that meets requirements: **preserve the proper execution context when necessary, while leaving the scheduler enough freedom to distribute load whenever possible**.

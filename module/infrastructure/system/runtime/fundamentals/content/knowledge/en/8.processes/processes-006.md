# Context Switching Between Processes and Related Overhead

## 1. Why must the operating system perform context switches?

A computer typically has to serve many programs simultaneously: a browser waiting on the network, a background service processing requests, an editor receiving user input, and system tasks performing their own work. While each CPU core executes only one instruction stream at a time, the operating system creates the illusion that many programs are running together by **time-slicing CPU time and switching execution control among threads**.

When the operating system pauses one thread and lets another continue, it must preserve the necessary state of the old thread, choose the next thread, restore that thread's state, and resume execution. This process is called a **context switch**.

This lesson belongs to the **Processes** chapter of the **RUNTIME_FUNDAMENTALS** module, focusing on the runtime of programs and software in general, independent of programming language. The focus is on how the OS manages execution units, why context switches are needed, and the costs that can arise in CPU, memory, latency, and overall performance.

First, distinguish:

| Concept | Role |
|---|---|
| **Program** | Code and data describing the work to be performed |
| **Process** | Entity managed by the OS, associated with an address space and resources |
| **Thread** | Execution flow of control with its own CPU state; typically the unit scheduled by the OS |
| **Context** | State that must be preserved so a thread or execution unit can resume at the exact point |
| **Context switch** | Switching the CPU from a running thread to another thread, including saving/restoring necessary state |
| **Scheduler** | Selects which thread gets the CPU and when it runs |

In many modern multitasking operating systems, the scheduler **schedules threads**, rather than simply switching a process as a single monolithic block. Therefore, the phrase "context switching between processes" commonly refers to the case where the CPU switches from a thread belonging to process A to a thread belonging to process B. A context switch can also happen between two threads **in the same process**.

## 2. What state constitutes a context?

For a thread to resume as if it had never been paused, the system must preserve relevant architectural and management state.

| State component | Role |
|---|---|
| **Program counter / instruction pointer (PC/IP)** | Address of the next instruction to execute |
| **Stack pointer (SP)** | Current stack position of the thread |
| **General-purpose registers** | Intermediate values, addresses, and operands currently in use |
| **Flags / status register** | Condition flags and required architectural state |
| **Floating-point/vector state** | FPU, SIMD/vector state if the thread has used them |
| **Thread-local state** | Thread-bound metadata such as TLS and relevant runtime state |
| **Kernel execution state** | Kernel stack, wait state, scheduling metadata, and permission to resume |
| **Memory-management context** | Address space metadata, page-table root, or address-space identifier depending on architecture |

Not every field is copied into a single structure on every switch. Hardware and the kernel may save some state automatically upon entering an interrupt or trap; the rest is saved according to architectural and operating system conventions. Some extended state may be managed lazily or optimized in specific ways.

**Context is not the entire RAM of a process.** When switching threads, the system does not copy the entire heap or every memory page. It preserves execution state and switches to the appropriate address space; memory pages continue existing per the process's lifecycle and memory management mechanisms.

## 3. What triggers a context switch?

There are two broad categories: the thread voluntarily yields the CPU, or the operating system decides to pause the currently running thread.

### 3.1. Voluntary context switch

The current thread cannot or chooses not to continue running immediately, so it transitions to a waiting state or yields control:

- Waiting to read/write a file, network, or I/O device.
- Waiting on a mutex, semaphore, condition variable, or synchronization event.
- Calling a sleep operation or waiting for a timer.
- Actively yielding the CPU.
- Waiting for another thread, process, or task to complete.

For example, a thread requests to read data from a device. If the data is not yet ready, the thread may block. The scheduler selects another ready thread to use the CPU during the wait.

### 3.2. Involuntary context switch

The running thread still wants to continue, yet the operating system decides to reassign the CPU:

- Quantum/time slice expired per scheduling policy.
- A higher-priority thread became ready.
- The kernel needs to balance load across CPUs.
- A system event or scheduling policy requires preemption.

A preempted thread is typically moved back to the ready state, keeping its state to resume later.

### 3.3. An interrupt does not always mean a context switch

An **interrupt** causes the CPU to switch to handling an event, usually via a kernel handler. After handling it, the CPU can return to the exact same previous thread. A context switch occurs only if the kernel decides to resume a different thread.

Similarly, a system call transitions the CPU from user mode to kernel mode, yet **does not automatically mean changing threads or processes**. The kernel can service the system call and return to the same thread. Only when the thread blocks, is preempted, or the scheduler picks another thread does a context switch occur.

| Event | Guaranteed to switch threads? | Explanation |
|---|---|---|
| Short system call | No | Can finish handling and return to the same thread |
| Hardware interrupt | No | Handler completion may restore the old thread |
| Waiting for incomplete I/O | Usually yes | Thread blocks; scheduler picks another thread |
| Time slice expired | Usually yes if another suitable thread exists | Current thread is preempted |
| Yield | Possibly | Scheduler has the opportunity to pick another thread |
| Running thread keeps computing | No | No reason to switch execution control |

## 4. Basic steps of a context switch

A context switch between two threads can be envisioned as follows:

1. **Entering the kernel:** an event, trap, system call, or preemption mechanism puts the CPU into kernel processing mode.
2. **Saving current thread state:** saves required registers and state into thread management structures or the kernel stack.
3. **Updating scheduling state:** the current thread is marked ready, waiting, or another appropriate state.
4. **Selecting the next thread:** the scheduler checks wait/run queues, priorities, affinity, deadlines, and active policies.
5. **Switching required execution resources:** if the next thread belongs to another process, the system may switch the page-table context, memory-management context, and corresponding protection metadata.
6. **Restoring new thread state:** restores PC/IP, SP, registers, and required architectural state.
7. **Resuming execution:** the CPU returns to the new thread at the point where it needs to continue.

~~~mermaid
sequenceDiagram
    participant T1 as Thread A
    participant K as Kernel / Scheduler
    participant T2 as Thread B
    T1->>K: Trap, block, yield, or preempted
    K->>K: Save A's state
    K->>K: Update state and select B
    K->>K: Switch memory context if needed
    K->>T2: Restore B's state
    T2->>T2: Continue at B's PC/IP
~~~

This is a conceptual model, not a fixed list of machine instructions or order of operations for every kernel. Some parts are performed by hardware and some by the kernel; the scheduler may also use more complex data structures and policies than simple queues.

## 5. Switching threads in the same process vs. between two processes

Both cases are context switches, yet their overhead can differ.

### 5.1. Switching between two threads in the same process

Two threads in the same process typically share:

- The virtual address space and code/data/heap regions.
- Loaded libraries and most process resources.
- File descriptors or handles per operating system rules.

Each thread still has its own PC/IP, SP, registers, stack, and scheduling state. When the scheduler switches from thread A1 to A2 in the same process, it still must save/restore thread state. However, the system typically **does not need to switch to a different process address space**.

### 5.2. Switching from a thread in process A to a thread in process B

When the new thread belongs to a different process, the system must ensure the CPU uses the new process's address space, permissions, and resources. Depending on the architecture, this may involve:

- Changing the page-table root or memory-management context.
- Switching address-space identifiers (ASID/PCID or equivalent mechanism).
- Changing protection metadata and required mappings.
- Affecting the TLB and cache locality.

Not every process switch forces a full flush of the TLB or CPU caches. CPUs can tag translations by address-space identifier to retain valid translations; data/instruction caches can also hold lines from the previous process without being wiped entirely. Actual impact depends on CPU, kernel, and security configuration.

| Case | Thread state needs switching? | Address space switch? |
|---|---|---|
| Thread A1 → A2 same process | Yes | Typically no |
| Thread A1 → B1 different process | Yes | Typically yes |
| Enter kernel then return to same thread | May need partial state save/restore | Not necessarily |
| Interrupt handler then resume old thread | Depends on architecture and handling path | Not necessarily |

**Process switch** is often shorthand for a context switch between threads belonging to two different processes. The execution unit selected by the scheduler is still typically a thread.

## 6. Direct overhead of a context switch

A context switch consumes system work at the exact moment of switching:

### 6.1. Saving and restoring state

The kernel and hardware must preserve the old thread's state and set up the new thread's state. This consumes CPU instructions, memory accesses, and management operations. The amount of state to handle can depend on CPU architecture, whether the thread used floating-point/vector state, and kernel optimizations.

### 6.2. Running the scheduler

The scheduler must:

- Determine whether the current thread can still run.
- Update state and queue structures.
- Find the next eligible thread.
- Apply priorities, affinity, deadlines, or CPU-sharing policies.

Cost depends on thread count, scheduler data structures, CPU count, and contention. A modern scheduler may use multiple run queues and load-balancing mechanisms, so not every thread selection can be described as a simple search.

### 6.3. Switching the memory-management context

If switching to a different process, the kernel may need to switch address space configurations and related state. This change can invalidate some translation metadata or require rechecking. Some architectures use ASID/PCID to avoid invalidating the entire TLB, yet management overhead and locality effects remain.

### 6.4. Time not spent directly on application work

While the kernel saves/restores state and the scheduler makes decisions, the CPU is doing management work rather than performing useful application computation. In workloads with frequent context switches, the sum of this time can become significant.

## 7. Indirect overhead: locality, TLB, and cache

The cost of a context switch is not limited to kernel instructions executed during the switch. After the new thread begins, it may pay additional costs because hardware data and state are no longer as favorable as before.

### 7.1. TLB and address translation

The **TLB (Translation Lookaside Buffer)** caches virtual-to-physical address translations so the CPU does not have to perform a page-table walk on every access. When switching address spaces, some translations may no longer apply to the new process. If they are evicted or not tagged to distinguish address spaces, subsequent accesses can trigger a **TLB miss** requiring a page-table lookup.

TLB misses increase memory access latency, though **not every context switch flushes the TLB**. Some CPUs support ASID/PCID or equivalent tagging mechanisms to retain translations across multiple address spaces. How the kernel uses them depends on the platform.

### 7.2. CPU cache and working set

CPU caches hold data/instructions likely to be reused. The paused thread may have warmed the cache with its data. When another thread runs, it has a different working set and may evict part of the cache lines useful to the previous thread. When the old thread runs again, some data may have to be reloaded from lower cache levels or RAM.

This is a **locality effect**, not a rule that context switching wipes caches clean. Cache coherence and hardware mechanisms continue operating; what changes is which data is likely still near the CPU when the thread needs it.

### 7.3. Instruction cache, branch predictor, and pipeline

The new thread may execute a different instruction stream, different branch patterns, and different data. The instruction cache, branch predictor, and pipeline state may no longer suit the new workload. The CPU continues fetching instructions and predicting branches for the new stream; in some cases it takes time for prediction state to become useful again.

Security mitigations against data leaks via speculative execution may require flushing or isolating certain microarchitectural state at specific boundaries. These operations **depend on CPU, kernel, and security policy**, and are not identical mandatory steps in every context switch.

### 7.4. Summary of indirect effects

| Resource/state | Potential impact | Notes |
|---|---|---|
| **TLB** | Translations no longer match, causing TLB misses/page-table walks | ASID/PCID may preserve part of translations |
| **Data cache** | New working set evicts lines useful to another thread | Not flushed entirely by default |
| **Instruction cache** | New code stream needs to fetch different instructions | Depends on code size and locality |
| **Branch predictor** | Different branch patterns lower prediction accuracy temporarily | Depends on architecture and workload |
| **Pipeline/execution units** | Previous work no longer continues on the same instruction stream | CPU manages pipeline itself; does not mean all caches are wiped |
| **Memory bandwidth** | Reloading working sets can increase memory traffic | Competes with other cores and workloads |

## 8. Latency cost and impact on system performance

### 8.1. Context-switch overhead and scheduling latency

Two concepts must be distinguished:

- **Context-switch overhead:** the CPU and kernel cost spent saving/restoring state, updating the scheduler, and switching resources.
- **Scheduling latency:** how long a runnable thread must wait before actually being granted a CPU.

A thread can wait a long time because many other threads are runnable, even if each individual context switch takes very little time. Conversely, a system with low scheduling latency can still consume substantial CPU if it constantly switches back and forth between threads.

### 8.2. Impact on throughput

**Throughput** is the amount of work completed per unit of time. If a workload creates too many runnable threads, the CPU may spend substantial time on scheduling and state switching. Cache/TLB locality can also degrade. As a result, requests or jobs completed per second drop even as thread count grows.

However, increasing threads from one to several can improve throughput if the CPU was previously idle on I/O or multiple cores were underutilized. The goal is not eliminating every context switch, but finding the balance between **useful parallelism and coordination overhead**.

### 8.3. Impact on latency and tail latency

A request can be delayed because:

- The thread handling the request is waiting for CPU.
- The thread is preempted before finishing.
- Lock contention causes the thread to block.
- Cache/TLB misses increase after switching workloads.
- The system is oversubscribed with a long run queue.

Rare but prolonged events can drive up **p95/p99 latency** even when average latency barely changes. Therefore, measuring averages alone can miss issues users clearly notice.

## 9. Example: too many workers in a service

Suppose a service receives requests and spawns one OS thread per connection. As connections surge, thread count rises. If most threads are runnable or wake up frequently contending for the same resources, the scheduler must manage more execution units.

~~~mermaid
flowchart TD
    R["Many concurrent requests"] --> T["Spawn many OS threads"]
    T --> Q["Long run queue / many waiting threads"]
    Q --> S["Scheduler switches back and forth frequently"]
    S --> C["Context switches and poor locality"]
    C --> P["CPU spends less time on useful processing"]
    P --> L["Throughput drops or tail latency rises"]
~~~

This is a **possible scenario**, not a rule that many threads are always bad. If threads mostly block waiting on I/O, many threads can help hide latency. Yet if thread count far exceeds concurrent processing capacity and creates heavy contention, coordination overhead can outweigh the benefits.

### 9.1. An illustrative calculation

Suppose a workload has 8 available CPU cores and creates 400 runnable threads. At any moment, at most roughly 8 threads can run on those 8 cores; the rest must wait or be switched off the CPU. If each thread only performs a tiny amount of work before yielding or blocking, dispatch frequency can spike sharply.

The numbers 8 and 400 are **hypothetical examples**, not recommended thresholds. The appropriate thread count depends on CPU time per task, I/O wait ratio, resource limits, core count, scheduler policy, and actual workload.

### 9.2. Producer-consumer and context switches

Suppose a producer pushes work into a queue and multiple consumers pull work to process. If consumers frequently wait on a mutex or condition variable, threads can transition to waiting; when the producer signals, they return to ready. If queue batches are small and tasks are very short, synchronization and context-switch costs can represent a large fraction relative to the processing itself.

Improvements to consider:

- Group multiple small items into batches to reduce wakeups.
- Tune consumer count based on CPU capacity and I/O ratio.
- Reduce lock hold times and queue contention.
- Choose queues or signaling mechanisms suited to the workload.
- Measure whether the bottleneck lies in locks, scheduler, CPU, or I/O before changing models.

## 10. Distinguishing context switch, mode switch, and IPC

Three concepts frequently appear together yet are not the same:

| Concept | What changes | Example |
|---|---|---|
| **Mode switch** | CPU changes privilege level, e.g., user mode to kernel mode | System call or interrupt |
| **Context switch** | CPU switches execution thread and preserves/restores required state | Thread A blocks, Thread B runs |
| **IPC (inter-process communication)** | Processes exchange data or signals | Pipe, socket, shared memory, message queue |

A system call sending data over a pipe can trigger a **mode switch**, perform IPC work, and then lead to a **context switch** if the sending thread blocks and the scheduler picks another thread. Yet a system call that completes immediately may incur only a mode switch without changing threads.

IPC also carries its own costs: data copying, serialization, kernel buffers, synchronization, waking the receiver, and crossing process protection boundaries. If IPC causes a thread to wait, it can trigger a context switch; one should not lump all IPC costs into a single context-switch overhead number.

## 11. Why are context switches still necessary?

Context switches carry overhead, yet they are a foundational mechanism for multitasking systems:

- **CPU sharing:** multiple programs get opportunities to execute on finite cores.
- **Interactive responsiveness:** an application waiting on I/O does not needlessly occupy the CPU.
- **Prioritizing critical work:** the scheduler can give CPU to a more appropriate thread.
- **Isolation and protection:** when switching between processes, the OS maintains each process's address space and permissions.
- **Responsiveness:** the system can keep processing other work while one thread waits for an event.

Without context switching, a long-running thread could monopolize the CPU and prevent other programs from making progress in a conventional multitasking model. Therefore, **a context switch is not inherently a bug or bad sign**. It should only be treated as an issue when its frequency, cost, or related latency exceeds what fits system goals.

## 12. Measuring context switches and finding bottlenecks

### 12.1. Metrics to observe

| Metric | Meaning | Read alongside |
|---|---|---|
| **Context switches per second** | Number of context switches per interval | CPU utilization, throughput, thread count |
| **Voluntary context switches** | Thread voluntarily yields/transitions to waiting | I/O wait, lock wait, condition variables |
| **Involuntary context switches** | Thread is preempted or switched by scheduler decision | Run queue, CPU contention, priority |
| **Runnable threads / run queue length** | Number of threads ready and waiting for CPU | Core count, CPU saturation |
| **CPU time / utilization** | CPU execution time and usage level | Distinguish user time, kernel time, and idle |
| **Scheduling latency** | Time from becoming ready until running | p95/p99 latency, priority, load |
| **Cache/TLB misses** | Signs of locality and memory access cost | Workload, core count, memory bandwidth |

**A high context-switch count does not prove poor performance on its own.** A server may have many context switches due to efficient I/O while throughput remains strong. Compare under the same workload, same measurement window, and alongside work-completion metrics.

### 12.2. Observing with system tools

On Linux, common tools can be used:

~~~bash
vmstat 1
pidstat -w -p <PID> 1
perf stat -e context-switches,cpu-migrations,page-faults -- <command>
~~~

- `vmstat` can display system-wide context switches periodically in the corresponding column.
- `pidstat -w` helps observe context switches of a process/thread depending on tool capabilities.
- `perf stat` collects hardware/kernel events supported by the system; available events and permissions depend on configuration.

These are examples of tools **on Linux**, not a universal interface across every OS. On Windows, tools such as Performance Monitor, Windows Performance Recorder/Analyzer, or performance counters can help analyze scheduling and context switches. On other systems, use corresponding tools.

### 12.3. Measuring before and after changes

A practical procedure:

1. Select a representative workload and define targets: throughput, p95/p99 latency, CPU, or responsiveness.
2. Measure baseline: context switches, thread count, run queue, CPU time, lock/I/O wait.
3. Change one factor, such as worker count or batch size.
4. Re-run the same workload in the same environment enough times to avoid conclusions from a noisy sample.
5. Compare both application outcomes and system metrics; verify whether the bottleneck shifted elsewhere.

## 13. How to reduce unnecessary overhead

No technique eliminates all context switches while preserving full responsiveness and CPU sharing. The goal is to **reduce unproductive switches** while still allowing threads to wait and yield the CPU when needed.

### 13.1. Avoid oversubscription

Do not create far more CPU-bound threads than parallel execution capacity without a clear reason. Use a worker pool sized for the workload, or tune concurrency limits based on available cores and measurements.

For I/O-bound workloads, thread counts can exceed core counts because many threads are waiting. Even so, consider stack memory, handles, scheduler load, and wakeup overhead.

### 13.2. Increase useful work per run

- Batch small operations when latency allows.
- Reduce overly frequent yielding or sleeping in tight loops.
- Avoid repeatedly creating and destroying threads when workers can be reused.
- Route groupable work through queues rather than waking multiple threads for each tiny item.

### 13.3. Reduce blocking and lock contention

- Shorten critical sections.
- Avoid holding locks while performing slow I/O.
- Choose suitable synchronization mechanisms and reduce contention on a single global lock.
- Consider sharding data or using thread-local state and aggregating later.

Do not replace every lock with a spinlock: spinning still consumes CPU while the resource is unavailable and can worsen performance if wait times are long.

### 13.4. Use asynchronous or task-based models when appropriate

For many I/O operations, an event loop or async task model can allow **many logical tasks to share fewer OS threads**. When a task waits on I/O, the runtime can run another task on the current thread instead of blocking the thread.

This can reduce OS thread counts and kernel-level context switches, though it does not eliminate all switching: there is still scheduling across OS threads, task scheduling in the runtime, synchronization, and callback/state-machine overhead. Model choice must match libraries, CPU-bound work handling, and latency requirements.

### 13.5. Tune affinity and locality only with evidence

CPU affinity can keep threads on a set of cores to improve locality or reduce migration. However, pinning threads too rigidly can cause load imbalance, leaving one core busy while another sits idle. Tune affinity only after measuring, understanding NUMA/cache topology, and testing realistic workloads.

## 14. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Every context switch changes processes." | It can switch merely between two threads of the same process. |
| "The scheduler schedules processes, not threads." | In many modern OSes, threads are the scheduled unit; processes manage resources and address spaces. |
| "A system call always causes a context switch." | A system call usually causes a mode switch; a context switch only occurs if switching to another thread. |
| "Every interrupt switches threads." | The handler may finish and return to the old thread. |
| "A context switch wipes the CPU cache." | Caches are usually not wiped entirely; locality can drop and lines get evicted over time. |
| "A process switch always flushes the entire TLB." | ASID/PCID and tagging mechanisms can retain translations for multiple address spaces. |
| "Fewer context switches is always better in every case." | Too little yielding/blocking can hurt responsiveness and let one thread monopolize the CPU. |
| "More threads always increase throughput." | Oversubscription and contention can lower throughput and raise tail latency. |
| "A high context-switch count is definitely the root cause." | It may be a symptom of I/O, lock contention, or load; find what triggers the switches. |
| "Context switch and IPC are the same cost." | IPC has its own costs; only some IPC paths trigger a context switch. |

## 15. Connecting the full mechanism

~~~text
           RUNNING THREAD
                  |
        Block / yield / preempt
                  |
         Enter kernel mode
                  |
       Save old thread state
                  |
      Scheduler selects new thread
                  |
   Switch address space if needed
                  |
        Restore new state
                  |
           CPU resumes
                  |
    Direct cost + locality effect
                  |
     Impacts latency/throughput
~~~

A **context switch is the mechanism for transferring execution progress between threads**. When switching between two processes, the OS must also ensure the new process's address space and permissions; yet one should not infer that every cache is wiped or every switch carries identical cost.

When investigating performance, separate **switch frequency**, **switch processing cost**, **time threads wait for CPU**, and **post-switch locality cost**. Comparing those factors against throughput, latency, run queues, I/O, and lock contention helps determine whether context switching is a root cause, an effect, or simply normal operation of a multitasking system.

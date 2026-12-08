# Process Context Switching and Its Cost Components

A multitasking operating system allows multiple processes and threads to make progress on a finite number of CPUs. When the CPU switches from executing one thread to another, the operating system must save the execution state of the running thread, select the next thread, and restore that thread's state. This process is called a **context switch**.

Context switching enables CPU sharing, improves responsiveness, and lets another thread run while the current thread waits for I/O. However, it consumes processing time and can degrade the effectiveness of caches, the TLB, and microarchitectural structures. To evaluate system performance, it is necessary to distinguish the direct cost of the switch operation from the indirect cost incurred after the new thread begins running.

This lesson belongs to the **Processes** chapter of the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module. It connects processes, threads, the scheduler, CPU registers, address spaces, the MMU, caches, and I/O mechanisms to explain why context switches happen and where their cost comes from.

After this lesson, you will be able to:

- Explain context switching and the execution states that must be saved and restored.
- Distinguish a context switch from a privilege-level **mode switch**.
- Describe the roles of the scheduler, PCB/TCB, and kernel stack.
- Compare switching between two threads in the same process with switching between two different processes.
- Explain the impact of page tables, the MMU, and the TLB when changing address spaces.
- Distinguish direct and indirect costs of a context switch.
- Identify causes of voluntary and involuntary context switches.
- Interpret context-switch metrics and propose ways to reduce unnecessary switches.

## 1. What Is an Execution Context?

A CPU executes a stream of instructions with specific state. To pause and later resume at the exact point, the operating system must preserve the information needed to restore that state.

An **execution context** typically includes:

- Program counter / instruction pointer: address of the next instruction.
- Stack pointer: current position of the stack.
- General-purpose registers and status/flags registers.
- Floating-point, SIMD/vector register state when needed.
- Information related to execution mode, TLS, and other architectural state.
- Management metadata used by the kernel to schedule and restore the thread.

The exact list depends on the ISA, ABI, kernel architecture, and operating system implementation. Not every field is copied into a single structure in one operation.

### 1.1. Processes and Threads

A **process** is an execution environment with its own resources and address space under the operating system model. A process typically owns:

- Virtual address space and page table structures.
- Open file descriptors/handles.
- Security information, permissions, and identifiers.
- Shared resources such as mapped memory regions, sockets, and kernel objects.
- One or more threads of execution.

A **thread** is the unit of execution scheduled by the scheduler. Each thread has its own CPU state and stack, whereas threads within the same process generally share an address space and many process resources.

Therefore, process state and thread state differ in part:

| Component | Belongs to process | Belongs to thread |
| --- | --- | --- |
| Virtual address space | Usually owned by process | Shared within the process |
| Heap and global data regions | Shared among threads | Accessed under synchronization rules |
| Program counter | No single PC for all threads | Each thread has its own PC |
| Register set | Not shared across all threads | Each thread has its own register state |
| User stack | Can have multiple stacks | Each thread has its own stack |
| Scheduling state | Process may summarize state | Scheduler manages per-thread state |

PCB (*Process Control Block*) and TCB (*Thread Control Block*) are conceptual names commonly used to describe metadata managed by the kernel. Real operating systems may organize them across multiple structures; there do not necessarily exist exactly two structs with these names.

### 1.2. Why Must Context Be Saved?

Suppose thread A is executing a calculation when its quantum expires. The scheduler selects thread B. The CPU must preserve A's execution point and registers so that when A runs again, it resumes from the exact position with the correct variable values held in registers.

Without saving state, thread B could overwrite registers that A was using. When A runs again, computation results would be wrong or the program would continue from an invalid address.

## 2. How Does a Context Switch Happen?

Details differ across operating systems and CPU architectures. A generalized sequence:

```mermaid
flowchart TD
    A["Thread A running in user mode"] --> B["Interrupt, exception, block, or preemption"]
    B --> C["CPU enters kernel mode"]
    C --> D["Save required state of A"]
    D --> E["Kernel updates state and schedules"]
    E --> F["Select thread B"]
    F --> G["Switch address space if needed"]
    G --> H["Restore state of B"]
    H --> I["Return to user mode / resume B"]
```

### 2.1. An Event Prevents or Advises Against Continuing the Current Thread

A context switch can be triggered when:

- A thread invokes a blocking operation and must wait for I/O or a resource.
- A thread voluntarily yields the CPU (*yield*).
- The time slice/quantum expires.
- A higher-priority thread becomes runnable.
- An interrupt or kernel event leads the scheduler to choose another thread.
- The thread terminates or is stopped.

An interrupt does not automatically mean a context switch occurs. The CPU can enter the kernel to handle the interrupt and then return to the same running thread if the scheduler does not pick another thread.

### 2.2. Saving the Current Thread's State

The CPU and kernel save the required registers, program counter, stack pointer, and architectural state to an appropriate storage area. On many systems, part of the state is pushed onto the thread's kernel stack, while other parts reside in the thread management structure or a dedicated save area.

The kernel also updates the thread's state, such as moving from Running to Runnable, Blocked, or Terminated depending on the cause.

### 2.3. The Scheduler Selects the Next Thread

The scheduler evaluates threads eligible to run, priorities, CPU affinity, fairness, deadlines, and scheduling policies. It selects the next thread for the logical CPU being handled.

Selecting a thread also has a cost: accessing run queues, updating accounting, evaluating priorities, and potentially locking scheduler structures. Exact structures depend on the operating system and scheduler policy.

### 2.4. Restoring the Selected Thread's State

The kernel restores the registers, stack pointer, and necessary state of the new thread. If the thread belongs to a process with a different address space, the kernel may need to switch page tables or update the corresponding MMU information.

The kernel then returns to the execution context of the new thread. The thread resumes from where it was paused, or from its configured entry point if this is its first run.

## 3. State Components Saved and Restored

A context switch does not copy the process's entire memory. The main portion consists of the CPU state needed to resume execution, along with associated kernel metadata.

| Component | Role |
| --- | --- |
| Program counter / instruction pointer | Identifies where execution resumes |
| Stack pointer | Restores the thread's stack |
| General-purpose registers | Hold variables, addresses, and intermediate values in registers |
| Flags / status register | Hold condition flags and certain architectural states |
| FPU/SIMD/vector state | Holds floating-point and vector data if the thread uses them |
| Kernel stack pointer | Allows the kernel to continue processing on the thread's own kernel stack |
| Scheduling metadata | Runnable/blocked state, priority, CPU affinity, and accounting |
| Address-space metadata | Identifies the page table or address space to use |

### 3.1. Not All Registers Are Saved the Same Way

ABIs and ISAs classify registers as caller-saved/callee-saved for function calls, yet a context switch is a different boundary. The kernel must ensure a thread can resume with required architectural state per OS and CPU rules, rather than relying solely on application calling conventions.

Certain special state can be saved lazily or use CPU-dependent optimizations. For instance, FPU/vector state may have dedicated management mechanisms; do not assume every context switch writes the entire maximum SIMD state into RAM identically.

### 3.2. Kernel Stack and User Stack

Each thread typically has a user stack for running application code and a kernel stack for running kernel code when the thread enters a system call, exception, or interrupt per architectural mechanisms. Separating the kernel stack lets the kernel handle privileged state without depending on the application's stack.

When switching to another thread, the kernel must use that thread's proper kernel stack and saved state. The user stack is restored when the thread returns to user mode.

### 3.3. Context Is Not Only Registers

A thread also has kernel state such as wait queues, waited-on locks, signal masks, I/O state, and scheduling information. Not all of this data consists of "CPU registers," yet it can influence whether the thread is chosen and how it resumes.

## 4. Context Switch and Mode Switch

Two concepts are frequently confused:

- **Mode switch:** the CPU transitions between privilege levels, typically user mode and kernel mode.
- **Context switch:** the operating system switches the CPU from one execution thread to another.

A normal system call causes the CPU to transition from user mode to kernel mode to process the request. Yet when the system call finishes, the kernel may return to the exact same calling thread; in that case, a mode switch occurred without necessarily having a context switch.

```text
Case A: system call, no thread switch
  Thread A user
      -> kernel handles syscall
      -> Thread A user resumes
  Mode switch occurred, no thread context switch.

Case B: blocking system call
  Thread A user
      -> kernel handles syscall
      -> A waits for I/O, scheduler selects B
      -> Thread B runs
  Both mode switch and context switch occurred.
```

An interrupt can likewise bring the CPU into kernel mode without changing the scheduled thread. Conversely, the scheduler can switch between two threads in the kernel depending on timing and execution state.

## 5. Why Do Context Switches Occur?

### 5.1. Voluntary Context Switch

A **voluntary context switch** occurs when a thread enters a waiting state on its own or intentionally yields the CPU:

- Waiting to read a file or receive socket data.
- Waiting on a mutex, semaphore, condition variable, or event.
- Waiting on a timer or sleep.
- Calling `yield` to relinquish the CPU.
- Waiting for a child process or another task.

In this case, the thread cannot continue its current work until the awaited condition is satisfied. Running another thread lets the CPU do useful work instead of spinning idle.

### 5.2. Involuntary Context Switch

An **involuntary context switch** typically occurs when the kernel decides to pause the running thread:

- Quantum expiration.
- A higher-priority thread needs the CPU.
- The scheduler load-balances across CPUs.
- An interrupt or kernel event causes the scheduler to select another thread.

A preempted thread can remain runnable and will resume when the scheduler picks it again.

### 5.3. Blocking Can Save CPU

If a thread waits for I/O while holding the CPU, it can waste processing time. Moving the thread to the blocked state and running another thread can increase overall CPU utilization. Therefore, not every context switch is waste; many switches are necessary to share resources and keep the system responsive.

### 5.4. Excessive Context Switching

If work units are too small or threads continually wake each other up, the system can spend substantial time on the scheduler, synchronization, and state transitions instead of useful work. This can happen when:

- Creating too many threads relative to CPU count and workload characteristics.
- Using locks with high contention.
- Having many threads continuously polling or yielding.
- Passing messages that are too small between threads.
- Severe oversubscription.

## 6. Switching Between Two Threads in the Same Process vs. Two Different Processes

Switching from thread A to thread B always requires changing thread CPU state. However, the amount of work related to the address space can differ.

### 6.1. Two Threads in the Same Process

Two threads in the same process normally share page tables, code, heap, and global data. When the scheduler switches between them:

- CPU state and stack of each thread must be saved/restored.
- Kernel stack and scheduling metadata must be switched.
- Normally there is no need to switch to a different page table if both use the same address space.
- The TLB can continue holding translations related to the same address space.

This does not mean switching between two threads is free. Register state, scheduler overhead, stacks, and cache working sets can still incur cost.

### 6.2. Two Threads Belonging to Different Processes

When switching to a thread of a different process, the kernel may need to:

- Switch the page-table root or address-space context.
- Update memory management permissions and metadata.
- Change protection info or related architectural state.
- Invalidate part of the TLB if the CPU does not support appropriate address-space tags.
- Incur cache and working-set disruption as the new process accesses different data.

Exact cost depends on CPU/OS architecture and optimizations. Not every process switch forces a full TLB flush; ASID/PCID mechanisms can retain translations for multiple address spaces simultaneously.

### 6.3. High-Level Comparison

| Component | Switch threads in same process | Switch to thread in different process |
| --- | --- | --- |
| Save/restore CPU registers | Yes | Yes |
| Switch thread stack | Yes | Yes |
| Scheduler picks thread | Yes | Yes |
| Switch address space/page table | Usually no | Usually yes |
| TLB impact | Can be smaller | Can be larger, depending on ASID/PCID and architecture |
| Cache impact | Can occur | Can be larger if working set differs |

This is a typical comparison, not an absolute rule across every operating system.

## 7. Address Space, MMU, and TLB

Each process typically sees a private virtual address space. The MMU translates virtual addresses to physical addresses based on page tables and access permissions. The CPU uses the TLB to cache frequently used address translation results.

### 7.1. Why Can Switching Address Spaces Be Costly?

When the CPU switches from process A to process B, the active page table may need to change. If TLB entries are not tagged by address space, the system requires appropriate invalidation to avoid using A's old translations for virtual addresses in B.

If the TLB is flushed or many entries become unusable, B suffers TLB misses when accessing pages whose translations are not in the TLB. The CPU/kernel must perform page-table walks or equivalent translation mechanisms, increasing memory latency.

### 7.2. ASID and PCID

Some architectures support tagging TLB entries with an address-space identifier:

- **ASID (Address Space Identifier):** identifier for an address space on supporting architectures.
- **PCID (Process-Context Identifier):** context identification mechanism in certain x86 CPUs.

Tags let the CPU retain translations for multiple address spaces and distinguish them, reducing the need to flush the entire TLB on every process switch. However, tags are finite in number, require lifecycle management, and may still require invalidation when page tables change.

### 7.3. Address Path Example

```text
Thread A of Process A
  virtual address 0x4000
        |
        v
  Process A's page table
        |
        v
  physical frame X

Scheduler switches to Thread B of Process B
  virtual address 0x4000
        |
        v
  Process B's page table
        |
        v
  physical frame Y
```

The same virtual address can map to different physical frames in two processes. Switching address space ensures the CPU interprets addresses according to the current process's page table and access permissions.

### 7.4. Switching Address Space Does Not Copy All of Memory

The kernel does not copy a process's entire heap, stack, and code on every context switch. It switches or selects the appropriate address translation structure; data remains in RAM or cache levels. Switching page tables and TLB effects are translation management work, not copying the entire address space.

## 8. Cost Components of a Context Switch

Costs are commonly divided into **direct** and **indirect**. This division prevents mistakenly concluding that register save/restore time represents the entire cost.

### 8.1. Direct Cost

Direct cost is the work performed by the kernel/CPU to switch from one thread to another:

- Entering the kernel and traversing the scheduler path if not already in the kernel.
- Saving the old thread's CPU state.
- Updating runnable/blocked state and accounting.
- Selecting the new thread, handling run queues, and evaluating priority policies.
- Switching kernel stacks and restoring the new thread's CPU state.
- Switching address space/page table if needed.
- Performing synchronization operations or updating related metadata.

### 8.2. Indirect Cost

After the new thread begins running, performance can drop because hardware structures no longer hold suitable data:

- **Cache misses:** the new thread's data/instructions are not yet in cache.
- **TLB misses:** required translations are absent or invalidated.
- **Branch predictor disruption:** the old thread's branch history may not suit the new thread.
- **Pipeline refill:** the front-end must fetch and decode the new instruction stream.
- **NUMA effects:** a thread running on a different CPU node may access data in remote memory nodes.
- **Lock/cache-line contention:** multiple threads contending on cache lines or locks can increase cache coherence traffic.

These effects do not always appear in full. If the new thread ran recently and its working set remains in cache, indirect cost may be small. If two threads have very different working sets, the impact can be significant.

### 8.3. A Context Switch Does Not Always Flush the Entire Cache

CPU caches are typically indexed or tagged with physical addresses or have dedicated tagging mechanisms; a context switch does not mean wiping all of L1/L2/L3. Old data can remain in cache and be reused. The cost comes mainly from capacity competition, cache-line eviction, poor locality, or working-set changes.

Similarly, the TLB is not necessarily flushed entirely if the architecture supports ASID/PCID. Distinguish actual hardware mechanisms from simplified textbook models.

## 9. Modeling and Calculating Cost

To estimate, the total cost of one switch can be modeled as:

```text
C_switch =
    C_save_restore
  + C_scheduler
  + C_address_space
  + C_sync
  + C_indirect
```

Where:

- `C_save_restore`: saving and restoring CPU state.
- `C_scheduler`: updating state and selecting the next thread.
- `C_address_space`: cost of switching page tables/TLB if required.
- `C_sync`: cost of locks, run queues, or related kernel synchronization.
- `C_indirect`: post-switch performance loss, such as cache/TLB misses and pipeline refills.

This is a conceptual model. Some components can overlap or already be captured in measured metrics; do not sum independent measurements if they double-count the same time interval.

### 9.1. Example Calculating CPU Share Spent on Switching

Suppose a system experiences 20,000 context switches per second. If the average direct cost is estimated at 4 microseconds per switch:

```text
CPU time per second =
  20,000 switches/s × 4 microseconds/switch
  = 80,000 microseconds/s
  = 0.08 seconds/s

Fraction of one logical CPU spent on this cost:
  0.08 / 1.0 = 8%
```

This is a hypothetical example to illustrate the calculation, not a universal cost for Linux or a specific CPU. If the 4-microsecond figure counts only save/restore while omitting scheduler and cache effects, actual cost can be higher; if operations overlap or are measured across multiple CPUs, the conversion must also be adjusted.

### 9.2. Cost by Switch Rate and Useful Time

If each switch has an average direct cost $C$ and the system performs $S$ switches per second, the approximate CPU time is:

$$
T_{switch} \approx S \times C
$$

Compared to one CPU-second:

$$
U_{switch} \approx \frac{S \times C}{1\text{ second}}
$$

If $S$ doubles and $C$ remains roughly constant, the direct cost approximately doubles. However, $C$ can vary with cache state, switch type, CPU migration, and system load.

### 9.3. Opportunity Cost

While the kernel is switching context, the CPU spends cycles on management work rather than executing useful application instructions. After switching completes, the new thread may spend additional cycles reloading data and instructions. Thus, context switching reduces useful throughput even when the save/restore part seems short.

## 10. Impact of Workloads and Oversubscription

### 10.1. CPU-Bound Workloads

CPU-bound threads perform heavy computation and little I/O waiting. If runnable threads outnumber logical CPUs, the scheduler must alternate them. Too short a quantum or too many threads can increase preemption frequency and reduce continuous CPU time for each thread.

### 10.2. I/O-Bound Workloads

I/O-bound threads frequently block while waiting for devices or networks. Context switching to another thread lets the CPU continue working while I/O proceeds. In this situation, many context switches can indicate the system is utilizing wait time effectively, not necessarily a problem.

### 10.3. Oversubscription

**Oversubscription** occurs when there are more runnable threads than logical CPUs capable of running them simultaneously. It often happens when thread pools are oversized, applications spawn a thread per request, or many services contend for CPU.

Consequences can include:

- Increased preemptions and context switches.
- Increased run-queue wait time.
- Frequent eviction of cache working sets.
- Increased lock contention and request completion time.
- Throughput failing to increase even as thread count rises.

The optimal number of threads depends on the CPU-bound/I/O-bound ratio, wait times, CPU count, resource limits, and runtime characteristics. There is no single "one thread per core" formula fitting every application.

### 10.4. Context Switch vs. CPU Migration

A context switch changes threads on one logical CPU; CPU migration moves a thread from one logical CPU to another. The two events can occur together but are not synonymous.

Migration can cause a thread to lose per-CPU cache locality, access more distant NUMA memory, or warm up caches again on the destination CPU. Affinity can reduce migration, though pinning too tightly can cause load imbalance.

## 11. Reducing Context-Switch Overhead

The goal is not to eliminate every context switch. The goal is to reduce unnecessary switches while preserving responsiveness, fairness, and CPU utilization.

### 11.1. Choosing an Appropriate Number of Threads

- Use thread pools instead of creating a new thread for each short task.
- Cap worker counts based on workload characteristics and resources.
- Avoid creating thousands of runnable threads for a small number of CPUs.
- Monitor queue depth and wait times to tune pools.

### 11.2. Batching Work and Reducing Overly Fine-Grained Exchanges

Grouping many small units into a batch can reduce wakeups, lock/unlock operations, message sends, and kernel transitions. For example, a worker can process a batch of events before returning control to the scheduler.

Batching requires bounds on size and wait time; overly large batches can raise latency and let one worker monopolize the CPU too long.

### 11.3. Using Asynchronous I/O When Appropriate

For many connections waiting on I/O, an event loop or async I/O model can manage many tasks using fewer threads. When an operation waits, the event loop switches to processing another event instead of keeping a dedicated thread blocked per connection.

Async does not eliminate kernel context switches, interrupts, or worker switches; it changes how the application uses threads and waits for I/O. If a callback performs lengthy computation, the event loop can still be blocked.

### 11.4. Reducing Contention

Lock contention can cause many threads to repeatedly block, wake up, and context switch. You can:

- Shrink critical sections.
- Shard or partition locks by data.
- Use data structures suited to the contention level.
- Avoid waking multiple workers when only one worker can handle the work.
- Use batching or queues with efficient coordination mechanisms.

Lock-free is not faster by default. It can increase retries, cache-line bouncing, and complexity; measure on the actual workload.

### 11.5. Affinity and NUMA

CPU affinity can keep threads on a set of CPUs to exploit cache locality. On NUMA machines, placing a thread near the memory region it frequently accesses can reduce remote memory access latency. However, pinning threads too strictly can cause load imbalance or leave one CPU busy while another sits idle.

### 11.6. User-Level Scheduling

Coroutines, fibers, or green threads can switch among tasks in user space without requiring the kernel to schedule a different kernel thread for each switch. User-level switching is typically lighter because it avoids changing kernel execution context, though tasks still run atop one or more underlying kernel threads.

If a user-level task executes a blocking system call on a kernel thread when the runtime lacks async/non-blocking support, it can block the entire kernel thread hosting many other tasks. The runtime must manage I/O and scheduling appropriately.

## 12. Measuring Context Switches

Do not conclude a system is slow simply because the context-switch count is high. Examine switch counts alongside CPU utilization, run queue, latency, CPU migration, cache misses, and workload type.

### 12.1. Metrics to Observe

| Metric | Meaning |
| --- | --- |
| Context switches/s | Number of context switches per second |
| Voluntary switches | Thread voluntarily blocks or yields the CPU |
| Involuntary switches | Thread is preempted or replaced by the scheduler |
| Run queue length | Number of runnable threads waiting for CPU |
| CPU utilization | CPU usage level |
| CPU migrations | Number of times threads move across logical CPUs |
| Cache/TLB misses | Indicator that locality or translation is affected |
| p95/p99 latency | Impact on response time |

Metrics should be read over the same time window and same scope (system-wide vs. single process). A high aggregate value on a many-core machine may be more normal than on a single-core machine.

### 12.2. Tools on Linux

Several observation commands:

```bash
# Overview of context switches, interrupts, and run queue
vmstat 1

# Context switch statistics per process/thread
pidstat -w 1

# Count context switch events in a workload
perf stat -e context-switches,cpu-migrations taskset -c 0 ./workload
```

`perf` event names and availability depend on kernel, CPU, and performance counter permissions. These commands are examples; when running on production systems, choose the right target process, measurement window, and test load.

### 12.3. Reading Metrics Carefully

- Increasing context switches alongside growing run queue and latency can point to CPU contention.
- High voluntary switches can reflect an I/O-bound workload or lock waiting; determine the cause of blocking.
- High involuntary switches can relate to quantum, priorities, or oversubscription.
- High CPU migration can degrade locality, though low migration alone does not prove good performance.
- Increasing cache misses after raising thread counts can signal working-set contention.

Compare before and after on the same workload, data, and machine conditions. Looking at a single isolated metric makes it easy to optimize the wrong cause.

## 13. Analysis Example: A Multithreaded Server

Suppose a server has 8 logical CPUs and spawns 200 worker threads. Each request needs about 2 ms of CPU and 20 ms waiting on a database. As traffic increases, many workers wait on the database simultaneously and are woken close together.

Several phenomena may appear:

1. Many workers transition from Running to Blocked while waiting on the database.
2. When the database returns results, many workers become Runnable.
3. The scheduler alternates the workers across 8 logical CPUs.
4. If 200 workers become runnable together, run queue length and context switches can spike.
5. Workers contend on caches, connection pools, and application locks.

Investigation steps:

- Measure database wait time relative to request CPU time.
- Check connection pool size and concurrent query counts.
- Measure voluntary/involuntary context switches per process/thread.
- Monitor run queue, CPU migration, p95/p99, and cache misses.
- Try bounding workers or applying backpressure to avoid waking too many workers at once.

If the workload mainly waits on the database, increasing workers from 200 to 1,000 can worsen queuing and contention without increasing database throughput. If the workload is CPU-bound, too many runnable threads can also force the scheduler to switch frequently.

## 14. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Every system call causes a context switch." | A system call usually causes a mode switch; the kernel can return to the same thread without switching threads. |
| "Every interrupt switches processes." | An interrupt brings the CPU into the kernel; the scheduler switches threads only if it decides to pick another thread. |
| "Context switching copies the process's entire RAM." | The kernel mainly saves/restores CPU state and metadata; it does not copy the entire address space. |
| "Switching between two threads of the same process is free." | Typically avoids switching address spaces, yet still incurs save/restore, scheduler, stack, and cache effects. |
| "Switching processes always flushes the entire TLB." | ASID/PCID and tagging mechanisms can retain translations for multiple address spaces; behavior depends on architecture. |
| "Fewer context switches always mean a faster system." | Switching is necessary when blocking/yielding; reducing it excessively can leave the CPU idle or hurt responsiveness. |
| "Voluntary switches are wasteful." | They typically happen when a thread waits for I/O or a lock and allow another thread to use the CPU. |
| "CPU migration and context switch are the same." | Context switch changes threads on a CPU; migration changes which logical CPU a thread runs on. |
| "Adding threads always increases throughput." | Oversubscription can increase run queues, contention, and latency without increasing completed work. |
| "User-level threads are never blocked by the kernel." | Blocking system calls can block the underlying kernel thread if the runtime lacks suitable async I/O. |

## 15. Self-Check Questions

**Question 1.** What is a context switch?

**Answer:** It is the process by which the CPU/operating system switches from the currently running thread to another thread by saving the old thread's state, selecting the new thread, and restoring its state.

**Question 2.** Does a system call necessarily cause a context switch?

**Answer:** No. A system call typically causes a transition from user mode to kernel mode and back; if the kernel resumes the same thread, there is no context switch.

**Question 3.** Why is switching between two threads of the same process usually lighter than switching to a thread of another process?

**Answer:** Two threads of the same process usually share an address space, so there is no need to switch page tables as when switching to another process. Still, register save/restore, stack, and scheduler costs remain.

**Question 4.** Name three CPU state components that must be preserved.

**Answer:** Program counter, stack pointer, and general-purpose registers; additionally flags, FPU/SIMD state, and other architectural state.

**Question 5.** Why can the TLB increase cost after switching processes?

**Answer:** If translations are no longer valid or the TLB was invalidated, the new thread incurs TLB misses and must perform page-table walks. ASID/PCID can reduce flushing needs.

**Question 6.** Distinguish voluntary and involuntary context switches.

**Answer:** Voluntary occurs when a thread blocks or yields on its own; involuntary occurs when the scheduler preempts the thread, such as when its quantum expires or a higher-priority thread is ready.

**Question 7.** If there are 10,000 context switches/s and the average direct cost is 5 microseconds/switch, approximately how much CPU time is used per second?

**Answer:** 10,000 × 5 microseconds = 50,000 microseconds = 0.05 CPU-seconds per second, equivalent to roughly 5% of one logical CPU under simplified assumptions.

**Question 8.** Why do many context switches not necessarily prove the system has a problem?

**Answer:** An I/O-bound workload may block frequently to let other work use the CPU. You must examine switch types, run queue, CPU utilization, latency, and waiting reasons.

**Question 9.** How can CPU affinity help and what risk does it carry?

**Answer:** Affinity can keep threads near suitable caches or NUMA memory regions, but pinning too strictly can cause load imbalance.

## Key Takeaways

A context switch saves the current thread's execution state, lets the scheduler choose another thread, and restores the chosen thread's state. This state includes the program counter, stack pointer, registers, flags, and required architectural state. Context switching differs from a mode switch: a system call or interrupt can enter the kernel and return to the same thread without switching threads.

Direct costs include save/restore, scheduling, synchronization, and switching address spaces if needed. Indirect costs can stem from cache/TLB misses, branch predictors, and locality. Switching between threads of the same process typically avoids switching address spaces; switching to another process may require changing page tables and managing the TLB. Context switching is an essential mechanism for multitasking, yet oversubscription, contention, and overly small work units can cause switch counts to rise unproductively. Measure alongside run queue, CPU time, migration, cache misses, and latency before changing thread counts or scheduling policies.

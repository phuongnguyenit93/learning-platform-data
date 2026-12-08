# Priority Scheduling, Preemption, and Thread Context Switching

A computer may have hundreds of existing threads while having only a finite number of CPU cores. At every moment, the operating system must decide which thread gets to run, which threads must wait, and when to switch the CPU to another thread. These decisions directly affect UI responsiveness, task completion time, fairness among applications, and the ability to meet deadlines.

**Priority scheduling** selects threads based on priority levels assigned by the operating system. In a **preemptive** system, the scheduler can pause a currently running thread to give the CPU to a higher-priority thread or to enforce a CPU-sharing policy. When switching from one thread to another, the kernel performs a **context switch**: saving the execution state of the old thread and restoring the state of the new thread.

These three concepts are closely tied together yet not synonymous. Priority determines competition order for the CPU; preemption determines when the scheduler can take the CPU away from a running thread; context switching is the technical work required for the CPU to continue executing a different thread. This lesson progresses from ready queues and priority algorithms to starvation, priority inversion, real-time scheduling, and observing behavior on Linux.

## Learning Objectives

After this lesson, you can:

1. Explain the roles of the scheduler, dispatcher, ready queue, and thread states.
2. Distinguish preemptive from non-preemptive priority scheduling.
3. Compute execution order, waiting time, and turnaround time in a priority scheduling example.
4. Describe causes of preemption and distinguish preemption from hardware interrupt handling.
5. Explain what a context switch entails and why it incurs overhead.
6. Identify starvation, aging, and priority inversion; describe priority inheritance.
7. Distinguish normal scheduling policies from real-time policies.
8. Read priority, policy, and thread state information on Linux.
9. Explain why setting high priority on every thread does not make the whole system faster.

## 1. Why Is Thread Scheduling Needed?

### 1.1. CPU Is a Limited Resource

A process can have many threads, yet the number of runnable threads usually exceeds the number of CPU cores. The scheduler must select one thread per logical CPU to execute. The remaining threads may wait in a ready queue, wait on I/O, or wait for a synchronization event.

For example, consider a machine with four CPU cores and twenty runnable threads. At any given moment, at most four threads can execute on those four logical CPUs; the others must wait or be scheduled by the scheduler in subsequent intervals.

**Scheduling** is deciding which thread runs and for how long. **Dispatching** is the process of handing the CPU over to the chosen thread. In practice, kernels often combine these steps in the scheduler and context-switch code.

### 1.2. Goals of the Scheduler

No single scheduling policy is optimal for every system. Common goals include:

- **Response time:** time from when a request arrives until the thread starts responding.
- **Turnaround time:** total time from when a task enters the system until it completes.
- **Waiting time:** total time a thread spends in the ready state without running.
- **Throughput:** number of tasks completed per unit of time.
- **Fairness:** appropriate CPU distribution among competing threads.
- **Deadline:** completing work before a specified point in time.
- **Predictability:** low variance and predictable response times.
- **CPU utilization:** keeping the CPU busy with useful work and minimizing unnecessary idle time.

Goals can conflict. Prioritizing an interactive thread can improve UI response time while making background threads wait longer. A real-time policy may prioritize deadlines over overall fairness.

### 1.3. States of a Thread

A simplified model:

~~~mermaid
stateDiagram-v2
    [*] --> New
    New --> Ready
    Ready --> Running
    Running --> Ready: preempted / quantum expired
    Running --> Blocked: waiting for I/O or event
    Blocked --> Ready: event completed
    Running --> Terminated: finished
    Terminated --> [*]
~~~

- **New:** thread has just been created and is not yet ready to run.
- **Ready:** able to run, waiting for a CPU.
- **Running:** currently executing on a CPU.
- **Blocked/Waiting:** waiting for I/O, a lock, a timer, or an event.
- **Terminated:** finished execution.

State names and implementation details vary by operating system. A blocked thread does not compete for the CPU; when the event completes, it moves back to ready and can be selected by the scheduler.

## 2. What Is Priority Scheduling?

### 2.1. Priority Determines Competition Order

In priority scheduling, each thread has a priority level. When a CPU needs to pick the next thread, the scheduler examines runnable threads and typically picks the highest-priority thread according to the active policy.

Some systems use smaller numbers to denote higher priority; others use larger numbers for higher priority. Therefore, when reading documentation or tools, check the OS convention rather than assuming a larger number means higher priority.

Illustrative examples in this lesson follow this convention:

- Priority 1: highest.
- Priority 2: medium.
- Priority 3: lower.

~~~text
Ready queue by priority level (illustrative example)

High priority   P1: [Thread H] [Thread K]
                P2: [Thread M]
Low priority    P3: [Thread L] [Thread N]

If a CPU is idle, the scheduler picks a runnable thread from the
highest priority level according to the active policy.
~~~

Some schedulers maintain separate queues per priority level; others use trees, heaps, or other structures. The diagram above illustrates the idea and does not assert the internal data structure of a specific operating system.

### 2.2. Static and Dynamic Priority

- **Static priority:** priority configured or assigned at thread creation that rarely changes during execution.
- **Dynamic priority:** the scheduler can adjust the effective priority based on behavior, wait time, I/O interaction, deadlines, or system policy.

Dynamic priority helps the OS adapt to workloads. For example, an interactive thread waking up after waiting on I/O may get an increased chance to run for quick responsiveness. A thread continuously consuming CPU may be allocated differently depending on the scheduler.

Distinguish **base priority** from **effective/current priority**. A thread with a low base priority can temporarily have its priority elevated due to priority inheritance while holding a lock needed by a high-priority thread.

### 2.3. Priority Is Not CPU Usage

High priority does not mean a thread always runs or gets exclusive CPU access. A thread can run only when:

- It is in the runnable state.
- An appropriate CPU is available and not restricted by affinity or resource limits.
- Scheduler policy permits it to be selected.
- Higher-priority threads or deadline conditions do not occupy the CPU in a way that prevents it from running.

A high-priority thread blocked waiting on the network cannot use the CPU. Conversely, a low-priority thread can run whenever no higher-priority threads are ready.

## 3. Preemptive and Non-Preemptive Scheduling

### 3.1. Non-Preemptive Scheduling

In a **non-preemptive** policy, once a thread is given the CPU, it continues running until it:

- Finishes on its own.
- Voluntarily yields the CPU.
- Transitions to the blocked state to wait for an event.
- Reaches a point where policy allows the scheduler to pick another thread.

A newly runnable high-priority thread may have to wait for the current thread to yield or block. This makes response time hard to predict if the currently running thread is long.

~~~text
Non-preemptive priority (illustration)

Time:       0               6       9       11
            |---------------|-------|-------->
CPU:                A              B       C
                    B and C have arrived but must wait for A to finish
~~~

The advantage is fewer context switches caused by newly arriving priorities; the running thread can finish a contiguous piece of work. The disadvantage is that a long task can block an important newly arrived task.

### 3.2. Preemptive Scheduling

In a **preemptive** policy, the scheduler can pause a running thread to give the CPU to another thread. A common case is when a higher-priority thread becomes ready while a lower-priority thread is running.

~~~text
Preemptive priority (illustration)

Time:       0       2       5       7       11
            |-------|-------|-------|-------->
CPU:        A       B       C       A
                    ^       ^
                    |       |
              B arrives   C arrives; B still
              preempts A  has higher priority
~~~

Preemption can improve response time for important tasks. In return, it creates additional context switches, can degrade cache locality, and makes it harder for frequently interrupted threads to finish a segment of work.

### 3.3. Events That Can Trigger Preemption

A running thread can be replaced by the scheduler when:

1. A higher-priority thread transitions to the ready state.
2. The current thread's quantum/time slice expires in a time-sharing policy.
3. The current thread blocks waiting for I/O, a lock, or an event.
4. The thread explicitly calls yield or surrenders the CPU.
5. An event wakes another thread and the scheduler decides to reschedule.
6. The scheduler balances load or migrates the thread to another CPU under a multi-core policy.

Not every event forces an immediate context switch. The kernel may defer rescheduling until a safe point or a preemption-enabled window, depending on kernel state and architecture.

### 3.4. Preemption vs. Interrupts

An **interrupt (hardware interrupt)** is a signal from a device or controller causing the CPU to jump to handling an asynchronous event. **Preemption** is a scheduling decision to pause one thread in order to run another.

A timer interrupt may cause the kernel to check whether rescheduling is needed. However, an interrupt handler is not synonymous with a context switch between two user threads. An interrupt can be handled and the CPU can return to the same thread if there is no scheduling reason to switch.

On an interrupt-driven system, some work runs in interrupt context or as deferred work; the scheduler decides which thread runs afterward. Do not use the terms interrupt and preemption interchangeably.

## 4. Time Slice and Round Robin Within the Same Priority

### 4.1. Quantum / Time Slice

A **time slice (quantum)** is the CPU duration allocated to a thread before the scheduler may re-evaluate CPU distribution. Some policies use an explicit quantum; some modern schedulers use target runtimes or weighted fair sharing instead of a simple fixed quantum.

A short quantum can:

- Improve responsiveness when many threads share the same priority.
- Give threads more frequent opportunities to run.
- Increase context switches and overhead.

A long quantum can:

- Reduce switching overhead.
- Increase how long a thread runs uninterrupted.
- Make other threads wait longer.

No single quantum value is optimal for every workload. Operating systems typically self-tune or apply policies per scheduler class.

### 4.2. Round Robin

**Round Robin (RR)** rotates the CPU among threads of the same priority. When a thread uses up its quantum and remains runnable, it is moved to the back of that priority level's queue so the next thread gets a chance to run.

~~~text
Same priority level, quantum = 4 ms

CPU: | Thread A | Thread B | Thread C | Thread A | ...
       0-4 ms     4-8 ms     8-12 ms    12-16 ms
~~~

Round Robin prevents a single thread at the same priority from monopolizing the CPU indefinitely if all are runnable. However, RR does not by itself solve starvation across different priority levels: a low-priority thread can still fail to run if higher levels constantly have work.

### 4.3. Combining Priority and Round Robin

A policy can pick the highest priority level first, then apply RR within that level:

1. Find the highest priority level that currently has ready threads.
2. Select the thread at the head of that level's queue.
3. Run it for a quantum or until it blocks, yields, or is preempted.
4. If the quantum expires and it is still runnable, move the thread to the tail of the same-priority queue.
5. Repeat when the scheduler needs to choose the next thread.

This is an easy-to-understand model for a priority-based RR system. Real schedulers may add fairness, boosts, deadlines, and other rules.

## 5. Preemptive Priority Scheduling Calculation Example

Suppose three threads arrive as shown below. In this example, a smaller priority number denotes higher priority:

| Thread | Arrival time | CPU burst | Priority |
| --- | ---: | ---: | ---: |
| A | 0 | 6 ms | 3 |
| B | 2 | 3 ms | 1 |
| C | 3 | 2 ms | 2 |

Assume a single CPU, ignore context-switch cost, and use preemptive priority scheduling.

### 5.1. Constructing the Execution Schedule

- At \(t=0\), only A is ready, so A starts running.
- At \(t=2\), B arrives with priority 1, higher than A (priority 3), so A is preempted and B runs.
- At \(t=3\), C arrives with priority 2. B still has higher priority than C and continues running.
- At \(t=5\), B finishes. C has higher priority than A, so C runs from 5 to 7.
- At \(t=7\), C finishes; A runs its remaining CPU burst until \(t=11\).

~~~text
Time (ms)
0       2           5       7           11
|--- A ---|---- B ----|-- C --|---- A ----|
          ^           ^       ^
       B arrives    B done  C done
       A preempted  C runs  A resumes
~~~

### 5.2. Computing Completion and Waiting Times

Formulas:

\[
Turnaround = Completion - Arrival
\]

\[
Waiting = Turnaround - CPU\ Burst
\]

| Thread | Completion | Turnaround | CPU burst | Waiting |
| --- | ---: | ---: | ---: | ---: |
| A | 11 ms | \(11-0=11\) ms | 6 ms | \(11-6=5\) ms |
| B | 5 ms | \(5-2=3\) ms | 3 ms | \(3-3=0\) ms |
| C | 7 ms | \(7-3=4\) ms | 2 ms | \(4-2=2\) ms |

Average waiting time:

\[
\frac{5+0+2}{3}=\frac{7}{3}\approx 2.33\ \text{ms}
\]

B receives immediate response upon arrival because it has the highest priority. A must wait while B and C run. This is the classic trade-off of priority scheduling: improving response time for critical threads can increase waiting time for lower-priority threads.

### 5.3. With Non-Preemptive Priority

If A is not preempted, it runs its entire burst from 0 to 6. Then B runs from 6 to 9, and C runs from 9 to 11. B arrives at 2 but must wait for A to finish.

~~~text
Non-preemptive:
0           6       9       11
|----- A -----|-- B --|-- C --|
              B and C wait for A to finish
~~~

B has the highest priority yet cannot claim the CPU immediately. This example illustrates the core difference between preemptive and non-preemptive priority policies.

## 6. Context Switch Overhead

### 6.1. What Must the Kernel Save and Restore?

When the CPU stops executing thread A and switches to thread B, the kernel must ensure A can resume at the exact spot later and B resumes from its saved state.

Information typically involved:

- General-purpose registers.
- Instruction pointer / program counter.
- Stack pointer.
- Flags state and certain architectural registers.
- Floating-point / SIMD state when needed.
- Scheduling information and thread state.
- Address space or memory protection information if switching to a different process.

The exact sequence depends on CPU architecture, ABI, and kernel. Some state is saved by hardware upon entering the kernel; some is managed by kernel code.

### 6.2. Switching Threads Within the Same Process vs. Different Processes

When switching between two threads in the same process:

- Both threads share the address space, code, heap, and many process resources.
- Each thread still has its own register state and private stack.
- The kernel must switch execution state, though it typically does not need to switch to an entirely different address space.

When switching between two different processes:

- The address space may change.
- The kernel must ensure the TLB and mappings match the new process.
- Overhead related to page tables, TLB, and cache locality may arise.

Modern CPUs have ASID/PCID or similar mechanisms to avoid unnecessary TLB flushes, though they do not eliminate all overhead when switching processes.

### 6.3. Why Does Context Switching Have Overhead?

Context switching performs no application business logic, yet requires CPU time to save/restore state and run the kernel scheduler. After switching, the new thread may not have its data in caches close to the CPU; TLB entries or cache lines may need to be reloaded.

Costs can include:

- Time spent executing kernel code.
- Cache misses due to different working sets.
- Related TLB misses or invalidations.
- Synchronization between CPUs.
- Loss of locality when a thread moves to another CPU.
- Scheduling and wakeup overhead.

There is no single fixed context-switch duration that applies to every machine. Cost depends on CPU, kernel, cache/TLB state, address-space switching, devices, and system load.

### 6.4. Context Switch vs. Mode Switch

A **mode switch** is transitioning between user mode and kernel mode, such as when an application makes a system call. A **context switch** is transferring execution from one thread to another.

A system call can enter the kernel and return to the same thread without switching to another thread. Conversely, a context switch usually requires entering the kernel so the scheduler can choose a new thread. The two concepts are related but not identical.

## 7. Starvation and Aging

### 7.1. What Is Starvation?

**Starvation** occurs when a runnable thread waits too long or never gets to run because other threads are continually prioritized ahead of it.

For example, suppose a scheduler always picks priority 1 threads before priority 2. If there is always at least one runnable priority 1 thread, a priority 2 thread might never be allocated CPU time. The lower-priority thread still exists and is not terminated, yet makes no progress.

Starvation differs from deadlock:

- Starvation: the thread could run if granted CPU by the scheduler, but is repeatedly bypassed.
- Deadlock: threads wait on each other or on resources in a cycle and cannot progress on their own.

### 7.2. Aging Reduces Starvation

**Aging** is the technique of gradually increasing a thread's effective priority the longer it waits. A low-priority thread, after waiting long enough, can be elevated so it eventually gets a chance to run.

~~~text
Initially:
Thread A: priority 1
Thread B: priority 3, waiting a long time

After a wait interval:
Thread B is aged up to priority 2

After further time:
Thread B can be raised further according to policy
~~~

Aging helps balance fairness and priority. However, the scheduler must set limits so aging does not violate real-time guarantees or deprive critical threads of necessary priority.

### 7.3. Other Ways to Reduce Starvation

- Use Round Robin within the same priority level.
- Cap continuous CPU time for a group.
- Dynamically adjust priority based on wait time and CPU usage.
- Use quotas or resource control groups.
- Design workloads to avoid continuously spawning unbounded high-priority threads.

## 8. Priority Inversion and Priority Inheritance

### 8.1. What Is Priority Inversion?

**Priority inversion** occurs when a high-priority thread is blocked by a low-priority thread holding a resource the high-priority thread needs. Meanwhile, a medium-priority thread can occupy the CPU, preventing the low-priority thread from running to release the lock. As a result, the high-priority thread is indirectly delayed by a lower-priority thread.

Three-thread example:

- **L:** low priority, currently holds mutex M.
- **H:** high priority, needs mutex M and blocks waiting for L.
- **M:** medium priority, does not need mutex M, remains runnable.

~~~text
1. L runs and locks mutex M.
2. H wakes up, needs M, and blocks waiting for L to release the lock.
3. M becomes runnable and preempts L.
4. L gets no CPU time and cannot release M.
5. H continues waiting even though H has the highest priority.
~~~

This is priority inversion: the medium-priority thread delays the low-priority thread holding the lock, thereby indirectly delaying the high-priority thread.

### 8.2. Priority Inheritance

**Priority inheritance** allows a thread holding a mutex to temporarily inherit the priority of a high-priority thread waiting on that mutex.

In the example above:

1. L holds mutex M.
2. H needs M and blocks.
3. The kernel/runtime raises L's effective priority to match H.
4. L is prioritized by the scheduler, finishes the critical section, and releases M.
5. H acquires the mutex and proceeds.
6. When L releases the mutex, L's priority is restored according to system rules.

Priority inheritance reduces the duration of priority inversion. It does not eliminate all waiting and must be supported by the mutex/runtime or kernel. With ordinary mutexes, do not assume priority inheritance is enabled automatically.

### 8.3. Priority Ceiling

Another mechanism is the **priority ceiling protocol**. Each mutex or resource is assigned a ceiling based on the highest priority among threads that may use it. When a thread locks the resource, its effective priority can be raised according to the ceiling rules.

Priority ceiling is used in some real-time systems to bound blocking and reduce the possibility of deadlock under a defined model. Misconfiguring ceilings or misusing the protocol can still cause errors.

### 8.4. How to Mitigate Priority Inversion in Design

- Keep critical sections short; do not perform I/O or long waits while holding a mutex.
- Use mutexes that support priority inheritance when system requirements call for it.
- Design consistent lock ordering to reduce deadlock risk.
- Avoid holding locks across callbacks or calls with unbounded duration.
- Measure lock wait times and lock hold times.
- For hard real-time systems, analyze worst-case blocking rather than measuring only averages.

## 9. Real-Time Scheduling

### 9.1. High Priority Alone Does Not Guarantee Deadlines

Real-time systems care about completion timing, not just average speed. A task might finish very quickly most of the time yet occasionally miss a deadline; for a control system, that rare delay can be severe.

- **Soft real-time:** missing a deadline degrades quality without necessarily causing system failure.
- **Hard real-time:** deadlines are strict constraints; missing a deadline is considered a system failure under design requirements.

To guarantee deadlines, one must analyze worst-case execution time (WCET), blocking, interrupt latency, scheduling overhead, and competing load. Simply setting a high priority is not enough.

### 9.2. Fixed-Priority Scheduling

In fixed-priority scheduling, each task is assigned a constant or near-constant priority. The scheduler selects the runnable task with the highest priority.

A classic algorithm is **Rate Monotonic Scheduling (RMS)**: tasks with shorter periods are assigned higher priorities. RMS is typically analyzed for periodic task sets under assumptions such as deadline equal to period and bounded execution cost.

RMS is straightforward to implement and analyze under certain models, but feasibility conditions must be verified; one cannot look only at periods and conclude every task will meet its deadline.

### 9.3. Earliest Deadline First (EDF)

**EDF** selects the ready task with the closest absolute deadline. Effective priority changes according to deadlines, making this a dynamic-priority strategy.

In an ideal single-CPU model with standard assumptions of independent tasks and preemption, EDF can achieve full CPU utilization for feasible task sets. In real systems, overhead, blocking, shared resources, interrupts, and multiple cores complicate analysis.

### 9.4. Deadline, Period, and Runtime

A real-time task is commonly described by:

- **Period (T):** time interval between task releases.
- **Deadline (D):** point by which execution must finish, measured from release or in absolute time.
- **Execution time (C):** amount of CPU time required per invocation.
- **Release time:** time when the task becomes ready.
- **Jitter:** variation in release times or response times.

A simple sanity check is \(C \leq D\), though this is insufficient when multiple tasks compete. One must account for total CPU load, blocking, relative deadlines, and scheduling rules.

## 10. Scheduling Policies on Linux

Linux has multiple scheduler classes. The selected policy affects how the scheduler handles a thread and how priorities are interpreted.

### 10.1. SCHED_OTHER

`SCHED_OTHER` (also called `SCHED_NORMAL`) is the standard policy for most user processes/threads. It aims for fair CPU sharing rather than a simple fixed-priority queue.

The `nice` value influences CPU-sharing weights among threads in the normal scheduling group:

- Nice values typically range from -20 to +19.
- Lower values generally carry higher weight.
- Nice is not the same as real-time priority and does not guarantee a thread always preempts every thread with a higher nice value.

Modern Linux kernels may use a fair scheduler whose internal algorithm evolves across kernel versions; one should not deduce full behavior from a simple fixed-quantum model.

### 10.2. SCHED_FIFO

`SCHED_FIFO` belongs to the real-time fixed-priority group:

- A runnable thread with a higher RT priority is chosen before one with a lower RT priority.
- A running thread typically continues until it blocks, yields, exits, or is preempted by a higher RT-priority thread.
- Threads of the same FIFO priority are queued; a thread is not automatically moved to the back just for running for some duration as in RR.

A `SCHED_FIFO` thread running a loop without blocking or yielding can monopolize the CPU and prevent normal threads from progressing. Using this policy therefore requires careful design.

### 10.3. SCHED_RR

`SCHED_RR` is similar to `SCHED_FIFO`, except threads at the same RT priority share a time quantum. When the quantum expires, a runnable thread is moved to the tail of the queue at the same priority level.

`SCHED_RR` helps share the CPU among real-time threads of equal priority; higher RT-priority threads can still preempt lower-priority ones.

### 10.4. SCHED_DEADLINE

`SCHED_DEADLINE` allows declaring parameters such as runtime, deadline, and period under Linux's deadline scheduling model. The scheduler uses a deadline-based mechanism and admission control to check whether the task can be accepted within system limits.

Do not configure runtime/deadline/period arbitrarily. Incorrect parameters can cause the system to miss requirements or cause policy-setting calls to fail. Consult kernel documentation for the target version and analyze the load.

### 10.5. High-Level Comparison

| Linux Policy | Allocation Style | Suitable For |
| --- | --- | --- |
| SCHED_OTHER | Weighted fair CPU sharing | General-purpose applications |
| SCHED_BATCH | Batch-oriented behavior, less interactive sensitivity | CPU-heavy background tasks |
| SCHED_IDLE | Very low priority | Deferrable background work |
| SCHED_FIFO | Fixed RT priority, no RR quantum within same level | Analyzed real-time tasks |
| SCHED_RR | Fixed RT priority, RR among threads at same level | RT tasks needing CPU sharing at equal priority |
| SCHED_DEADLINE | Based on runtime/deadline/period | Workloads with modeled deadlines |

Policy details, limits, and behavior depend on the kernel, configuration, and process privileges. Real-time policies may require capabilities such as `CAP_SYS_NICE` or appropriate `RLIMIT_RTPRIO` limits.

## 11. Priority on Windows and OS Differences

Windows uses process priority classes and thread priority levels to determine a thread's base priority. The scheduler can apply dynamic boosts to certain threads to improve responsiveness, such as after waiting on I/O or interactive events.

Some Windows concepts:

- Process priority class: the priority group of the process.
- Thread priority: relative priority level of a thread within its process.
- Base priority: baseline priority computed from the process class and thread priority.
- Dynamic boost: temporary adjustment according to scheduler policy.
- Realtime priority class: very high priority group requiring caution because it can affect system responsiveness.

Windows and Linux do not use the same numeric scales or semantics. You cannot take a Linux `nice` value and convert it directly into a Windows priority level. Always use the API and documentation of the target OS.

## 12. Scheduling on Multi-Core Systems

### 12.1. One Thread Runs on One CPU at a Time

A normal software thread does not execute simultaneously on two CPU cores. On a multi-core system, multiple threads can run in parallel, each on one logical CPU. The scheduler decides where each runs and can move threads between CPUs.

### 12.2. CPU Affinity

**CPU affinity** restricts the set of CPUs on which a thread is allowed to run. Affinity can help:

- Preserve cache locality.
- Prevent a thread from running on unsuitable CPUs.
- Partition workloads.
- Support performance analysis or device requirements.

However, overly strict affinity can cause imbalance: one CPU becomes busy while another sits idle because the thread is not permitted to run there.

### 12.3. Load Balancing and Migration

The scheduler can migrate runnable threads across CPUs to balance load. Migration helps utilize idle cores, though it can disrupt cache locality and force the thread to reload data.

On NUMA systems, CPU location and RAM location also matter. A thread moved to another socket may have to access remote memory, increasing latency and interconnect traffic.

### 12.4. Priority Across Multiple Cores Is More Complex

On a single CPU, one can picture a single global queue. Across multiple CPUs, the scheduler must also handle:

- Per-CPU run queues or other distributed structures.
- Load balancing and migration.
- Affinity and CPU isolation.
- Synchronization when a thread is woken on another CPU.
- Contention over caches, memory, and devices.
- Performance differences among cores on heterogeneous architectures.

Therefore, high priority does not guarantee a thread runs on the fastest core or receives all system resources.

## 13. C Example: Setting Policy and Priority for a Pthread

POSIX threads allow applications to request a scheduling policy and priority when creating a thread. The following example illustrates creating a thread with `SCHED_RR`. On Linux, creating real-time threads typically requires appropriate privileges or limits; otherwise, `pthread_create` may return `EPERM`.

Save as `rr_thread.c`:

~~~c
#include <pthread.h>
#include <sched.h>
#include <stdio.h>
#include <string.h>

static void *worker(void *arg) {
    (void)arg;

    int policy;
    struct sched_param param;

    int rc = pthread_getschedparam(pthread_self(), &policy, &param);
    if (rc != 0) {
        fprintf(stderr, "pthread_getschedparam: %s\n", strerror(rc));
        return NULL;
    }

    printf("Worker policy=%d, priority=%d\n",
           policy, param.sched_priority);
    return NULL;
}

int main(void) {
    pthread_attr_t attr;
    pthread_t thread;
    struct sched_param param;

    int min_priority = sched_get_priority_min(SCHED_RR);
    int max_priority = sched_get_priority_max(SCHED_RR);

    if (min_priority == -1 || max_priority == -1) {
        perror("sched_get_priority");
        return 1;
    }

    param.sched_priority = min_priority;

    int rc = pthread_attr_init(&attr);
    if (rc != 0) {
        fprintf(stderr, "pthread_attr_init: %s\n", strerror(rc));
        return 1;
    }

    rc = pthread_attr_setinheritsched(&attr, PTHREAD_EXPLICIT_SCHED);
    if (rc == 0) {
        rc = pthread_attr_setschedpolicy(&attr, SCHED_RR);
    }
    if (rc == 0) {
        rc = pthread_attr_setschedparam(&attr, &param);
    }
    if (rc != 0) {
        fprintf(stderr, "pthread attributes: %s\n", strerror(rc));
        pthread_attr_destroy(&attr);
        return 1;
    }

    rc = pthread_create(&thread, &attr, worker, NULL);
    pthread_attr_destroy(&attr);

    if (rc != 0) {
        fprintf(stderr, "pthread_create: %s\n", strerror(rc));
        fprintf(stderr, "Realtime scheduling may require permission.\n");
        return 1;
    }

    pthread_join(thread, NULL);
    return 0;
}
~~~

Compile:

~~~sh
gcc -Wall -Wextra -pthread rr_thread.c -o rr_thread
~~~

The program chooses the lowest valid `SCHED_RR` priority to illustrate the API, not as a configuration recommendation for production applications. If thread creation fails with `EPERM`, check the environment's permissions and real-time limits. Do not run the program as root merely to bypass the error without understanding the impact of real-time scheduling.

`pthread` functions return error codes directly; hence the example uses `strerror(rc)` to print errors. This differs from many POSIX functions that return `-1` and set `errno`.

## 14. Observing Thread Priority and State on Linux

Some useful tools:

~~~sh
# View threads, policy class, realtime priority, nice, and state
ps -eLo pid,tid,cls,rtprio,pri,ni,stat,comm

# View threads of a specific process
ps -L -p 1234 -o pid,tid,psr,cls,rtprio,pri,ni,stat,comm

# View current policy and priority of a PID
chrt -p 1234

# View threads in top
top -H -p 1234
~~~

Replace the sample PID with a real PID.

Common fields:

- **PID:** process ID.
- **TID:** thread ID on Linux.
- **CLS:** scheduling class.
- **RTPRIO:** real-time priority if applicable.
- **PRI:** displayed priority according to tool conventions.
- **NI:** nice value.
- **STAT:** thread state.
- **PSR:** logical CPU on which the thread is currently or was recently running.

Tools have their own display formats and conventions; do not compare the `PRI` column directly across operating systems or tools without reading their documentation. `chrt -p` in query form inspects policy/priority; other `chrt` options modify policy and require caution.

For deeper analysis, `perf sched` can be used if the kernel and tools support it:

~~~sh
perf sched record -- ./program
perf sched timehist
~~~

These commands help observe execution schedules, wait times, and thread switches. Results must be interpreted alongside workload, CPU affinity, and I/O state; a thread waiting a long time is not necessarily low priority—it may be blocked on a lock or device.

## 15. Designing Applications with Multiple Priority Levels

### 15.1. Do Not Put Every Thread at the Highest Level

If every thread has high priority, the scheduler loses the ability to distinguish critical work. A background thread can occupy the CPU and keep event-handling threads or real-time tasks waiting.

Classify work by need:

- Interactive threads needing fast response, though usually not hard real-time.
- Background processing threads that can wait when the system is busy.
- I/O threads that block and wake on events.
- Real-time threads requiring analyzed deadlines and worst-case latency.

### 15.2. Keep High-Priority Work Short and Predictable

High-priority threads should:

- Avoid unbounded CPU loops.
- Limit dynamic allocations or operations with unpredictable duration in time-sensitive paths.
- Hold mutexes for short durations.
- Avoid long synchronous I/O while holding resources.
- Have timeout, watchdog, or work-bounding mechanisms.
- Yield the CPU when there is no more work to process.

### 15.3. Do Not Use Priority as a Substitute for Synchronization

Priority only decides who runs when competing for the CPU. It does not protect shared data and does not prevent race conditions. If two threads update the same variable, you still need mutexes, atomics, or an appropriate ownership design.

Similarly, raising the priority of a thread waiting on I/O does not make the device finish faster. When a thread is blocked, the bottleneck may lie in disk, network, locks, or another service.

### 15.4. Measure Response Time and Waiting Time

When optimizing, record:

- Time when the thread is woken up.
- Time when the thread actually starts running.
- Actual CPU time consumed.
- Blocked time and wait reason.
- Preemption / context-switch counts.
- p50, p95, p99 response time.
- Lock hold time and lock wait time.

A new priority level is only beneficial if it improves target metrics without degrading other threads beyond acceptable limits.

## 16. Common Design Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Every thread set to high priority | Background threads can hog CPU, reducing ability to differentiate work | Classify by deadlines and responsiveness requirements |
| Using real-time policy for non-blocking loops | Can starve normal threads | Bound runtime, block/yield properly |
| Confusing interrupt with preemption | Misdiagnosing CPU execution path | Distinguish interrupt handlers from scheduler decisions |
| Holding mutex long in a low-priority thread | Priority inversion, high-priority thread blocked | Shorten critical sections, use priority inheritance when needed |
| Using too small a quantum | Increased context switches and overhead | Measure workload, choose appropriate policy |
| Pinning all threads to one CPU | Load imbalance, other cores idle | Use targeted affinity and measure locality |
| Raising priority to fix slow I/O | Does not resolve device bottleneck | Measure queues, I/O latency, and blocked state |
| Ignoring starvation | Low-priority threads fail to progress | Aging, quotas, or fairness policies |
| Comparing priority numbers across OSes | Misinterpreting conventions and semantics | Read API/documentation for the right platform |
| Measuring only average latency | Missing tail latency and deadline misses | Track p95/p99 and appropriate worst-case metrics |

## 17. Self-Check Exercises

### Exercise 1: Preemptive or Non-Preemptive?

A low-priority thread is running. A high-priority thread becomes ready. The scheduler immediately switches the CPU to the high-priority thread. What type of scheduling is this?

**Hint:** Preemptive priority scheduling. The running thread is paused to give the CPU to the higher-priority thread.

### Exercise 2: Computing Waiting Time

A thread arrives at 4 ms, first starts running at 9 ms, and completes at 15 ms. Total CPU burst is 4 ms. What is the waiting time if blocked time is excluded?

**Hint:** Turnaround = 15 - 4 = 11 ms. Waiting = 11 - 4 = 7 ms. Response time = 9 - 4 = 5 ms.

### Exercise 3: Priority and RR

Three threads A, B, and C have the same priority and are all runnable. Round Robin is used with a 5 ms quantum. After A uses up its quantum without finishing, which thread is selected next?

**Hint:** B is selected if it is at the head of the queue; A is moved to the tail of the same-priority queue.

### Exercise 4: Starvation

A low-priority thread never gets to run because higher-priority threads are always runnable. What phenomenon is occurring and how can it be mitigated?

**Hint:** Starvation. Aging, fairness, quotas, or dynamic priority adjustment can give long-waiting threads a chance to run.

### Exercise 5: Priority Inversion

Thread L holds a mutex; high-priority H needs that mutex and blocks; medium-priority M runs continuously. Why is H delayed? What mechanism helps mitigate the issue?

**Hint:** M preempts L, preventing L from releasing the mutex for H. Priority inheritance temporarily elevates L's effective priority so L can run and release the lock.

### Exercise 6: Context Switch and Mode Switch

An application makes a system call and returns to the same thread. Does a context switch necessarily occur?

**Hint:** No. A mode switch occurs from user mode to kernel mode and back, but if the scheduler does not switch threads, there is no context switch between two threads.

### Exercise 7: Calculating a Preemptive Priority Schedule

Three threads follow the convention where a smaller priority number is higher priority:

| Thread | Arrival | Burst | Priority |
| --- | ---: | ---: | ---: |
| A | 0 | 5 | 3 |
| B | 1 | 2 | 1 |
| C | 2 | 3 | 2 |

Draw the Gantt chart and compute completion time for each thread, ignoring context-switch overhead.

**Hint:** A runs from 0 to 1; B preempts A and runs 1 to 3; C runs 3 to 6; A runs 6 to 10. Completions are A=10, B=3, C=6.

### Exercise 8: Linux Nice and Real-Time Priority

Does a thread with nice -10 mean it belongs to `SCHED_FIFO`?

**Hint:** No. Nice affects weights in the normal scheduler such as `SCHED_OTHER`; `SCHED_FIFO` is a separate real-time policy with RT priority and different rules.

### Exercise 9: Choosing a Policy

A background task can complete anytime the CPU is idle; a control thread must respond within an analyzed time bound. Should both be placed in `SCHED_FIFO` at the highest priority?

**Hint:** No. The background task should use a normal policy or an appropriate low priority. The control thread needs a policy and priority analyzed for its deadline, WCET, blocking, and system capacity; do not use real-time policies based on guesswork.

### Exercise 10: Multi-Core and Affinity

A thread is restricted to running on CPU 0, where many other threads are competing for the CPU, while CPU 1 is idle. What can happen?

**Hint:** The thread must still wait on CPU 0 even though CPU 1 is idle because affinity forbids it from running on CPU 1. Relaxing affinity or adjusting partitioning may improve balance, though locality and device requirements must be considered.

## 18. Core Terminology

| Term | Meaning |
| --- | --- |
| **Scheduler** | Component that chooses which thread runs on a CPU |
| **Dispatcher** | Component that transfers the CPU to the selected thread |
| **Ready queue** | Queue of threads ready to run but waiting for a CPU |
| **Priority scheduling** | Scheduling based on thread priority levels |
| **Static / dynamic priority** | Rarely changing priority / priority adjusted according to state |
| **Preemption** | Pausing a running thread to give the CPU to another thread |
| **Non-preemptive scheduling** | A thread generally continues until it blocks, yields, or terminates |
| **Time slice / quantum** | CPU interval granted in one turn under a policy |
| **Round Robin** | Rotating the CPU among threads of the same priority |
| **Context switch** | Saving the old thread's state and restoring the new thread's state |
| **Mode switch** | Transitioning between user mode and kernel mode |
| **Starvation** | A runnable thread waiting too long because other threads are continually prioritized |
| **Aging** | Increasing effective priority when a thread waits for a long time |
| **Priority inversion** | High-priority thread indirectly delayed by a low-priority thread holding a resource |
| **Priority inheritance** | Temporarily elevating a lock-holding thread's priority to reduce priority inversion |
| **Priority ceiling** | Protocol raising priority according to a resource's ceiling level |
| **WCET** | Analyzed worst-case execution time |
| **RMS / EDF** | Fixed-priority / earliest-deadline real-time scheduling algorithms |
| **SCHED_FIFO / SCHED_RR** | FIFO / Round Robin real-time policies on Linux |
| **CPU affinity** | Set of CPUs on which a thread is permitted to run |
| **Load balancing** | Distributing threads across CPUs to balance load |

Priority scheduling lets the operating system distinguish importance among threads, while preemption enables rapid response when high-priority work appears. In return, interrupting and switching threads creates overhead; poorly chosen priorities can cause starvation or priority inversion. When designing applications, define responsiveness/deadline goals, keep critical sections short, pick the right policy for the OS, and measure both execution time and waiting time. **A good scheduler must balance priority, fairness, predictability, and switching overhead under realistic workloads.**

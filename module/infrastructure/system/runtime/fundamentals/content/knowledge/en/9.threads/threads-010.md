# Context-Switching Cost, Creating Too Many Threads, and Managing Blocked Threads

## 1. Why Does Thread Count Affect Performance?

Execution threads allow a process to organize multiple flows of work that can progress independently. When handling many requests simultaneously, using multiple threads can improve responsiveness and utilize the CPU while another thread waits on I/O. However, each thread also needs memory, scheduling state, and management time. When thread count grows excessively, the system may spend more time switching and coordinating than doing actual work.

This lesson belongs to the **Execution Threads** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Languages** module. "Runtime" in this module refers to mechanisms supporting execution of programs and software in general, not belonging solely to a specific programming language. Thread creation, scheduling, state transitions, and wake-ups may be handled by the OS, the runtime, or coordination between both.

The lesson focuses on three issues:

- **Thread-switching cost (context switching):** what happens when the CPU switches from one thread to another and why the cost is more than saving/restoring registers.
- **Creating too many threads (oversubscription):** why runnable thread counts exceeding CPU capacity can raise latency and lower throughput.
- **Managing blocked threads:** how to handle threads waiting on I/O, locks, or events; why threads not using CPU still consume resources.

After this lesson, learners can distinguish runnable from blocked, recognize direct and indirect costs of context switches, choose reasonable worker counts per workload type, and design bounded waiting mechanisms to avoid resource exhaustion or deadlocks.

## 2. Thread States and the Scheduler's Role

A thread typically cycles among several conceptual states:

| State | Meaning |
| --- | --- |
| **Running** | Currently executed by a CPU on a core at the moment examined. |
| **Runnable/Ready** | Eligible to run yet waiting for the scheduler to grant a CPU. |
| **Blocked/Waiting** | Cannot proceed yet because it is waiting for a condition, resource, or event. |
| **Terminated** | Finished and no longer scheduled for execution. |

State names and representations depend on the OS/runtime. A thread can transition from running to blocked when waiting on I/O or a lock; from blocked to runnable when the wait condition is met; from running to runnable when paused to yield the CPU or quantum expires; and from running to terminated upon completion.

~~~mermaid
stateDiagram-v2
    [*] --> Runnable: create thread
    Runnable --> Running: granted CPU
    Running --> Runnable: preempted / yield CPU
    Running --> Blocked: wait on I/O / lock / event
    Blocked --> Runnable: wait condition satisfied
    Running --> Terminated: exit
    Runnable --> Terminated: cancelled before running
    Terminated --> [*]
~~~

**Blocked does not mean actively using CPU.** A blocked thread is usually not chosen by the scheduler until the wait condition changes. However, it can still hold a stack, management structures, handles, buffers, and other resources. Therefore, thousands of blocked threads can still create memory pressure and complicate management.

In multicore systems, multiple threads can run in parallel on different cores. On a single core, multiple runnable threads are typically interleaved per scheduling policy. Having many threads does not automatically create extra compute capacity; core count, CPU time, and other resources remain limits.

## 3. What Is a Context Switch?

A **context switch** is the process of switching the CPU from executing one thread to executing another thread. To resume the old thread later, the system must save necessary execution state; to run the new thread, it restores that thread's state.

State may include:

- Program counter or next instruction address.
- CPU registers and stack pointer.
- Processor state needed to resume execution.
- Scheduling metadata, priority level, and thread state.
- Memory management or protection metadata required by the platform.

~~~mermaid
sequenceDiagram
    participant C as CPU
    participant S as Scheduler / OS
    participant A as Thread A
    participant B as Thread B
    A->>C: Executing
    C->>S: Thread switch event
    S->>S: Save A's state
    S->>S: Pick eligible B
    S->>S: Restore B's state
    S->>C: Transfer execution control
    C->>B: Resume at saved point
~~~

Context switches can occur when a running thread is interrupted to yield the CPU, when it voluntarily yields, when waiting on I/O/locks, or when another thread becomes eligible and is picked per scheduling policy. Details depend on the OS, runtime, and architecture.

**A context switch differs from a function call.** A function call typically transfers control within the same thread and uses calling conventions to save partial state. A context switch moves the CPU to a different execution thread, requiring restoration of that thread's independent context.

## 4. Direct Costs of Context Switching

When switching threads, the system may have to:

1. Identify the switch reason and update the current thread's state.
2. Save registers and state required for the current thread to resume.
3. Run or update scheduler structures and pick the next thread.
4. Restore the selected thread's state.
5. Transfer execution control to the proper mode and continuation point.

These steps consume CPU time. Additionally, updating queues, counters, clocks, statistics, and internal scheduler synchronization incurs overhead. When context switches occur frequently, the share of time spent orchestrating rises.

There is no fixed context switch cost number across all systems. Cost depends on the CPU, OS, security/protection configuration, cache/TLB state, switch type, contention level, and measurement method. Switching between two threads in the same process usually differs from switching between two processes with different address spaces.

## 5. Indirect Costs: Cache, TLB, and Locality

Thread-switching overhead does not stop at instructions saving/restoring state. The incoming thread may need different data than what resides in the CPU's caches. The CPU must then reload data and instructions from lower memory tiers, increasing wait times.

Common impacts:

- **Cache miss:** data or instructions needed by the new thread are not in caches close to the CPU core.
- **TLB miss:** virtual-to-physical address translations are absent from the Translation Lookaside Buffer and must be walked again.
- **Pipeline disruption:** switching threads can disrupt instruction streams already predicted or prepared by the CPU.
- **Core migration:** if a thread moves to another core, hot data in the previous core's private cache may not be available on the new core.
- **NUMA locality:** on systems with multiple memory domains, running a thread on a core far from the RAM holding its data can slow accesses.

A thread switch does not necessarily wipe the entire cache or TLB. Caches may still retain useful data from the prior thread; architectures may use ASID/PCID or equivalent mechanisms to retain some address translations. The key point is that **data locality and execution placement affect actual cost**, not that every switch erases all cache memory.

## 6. Switching Within the Same Process vs. Across Processes

Threads belonging to the same process typically share an address space and many process resources, yet each thread has its own execution state and stack. When the CPU switches between two threads of the same process, the system still saves/restores thread state, yet may avoid switching to a different address space.

When switching to a thread belonging to a different process, the OS may need to change address-space context, permissions, and protection info. This can incur extra cost, though modern hardware has mechanisms to reduce overhead.

| Case | Characteristics | Potential impact |
| --- | --- | --- |
| **Switch between two threads in same process** | Shares address space; each thread has private stack and state. | Still incurs save/restore, scheduling, cache effects, and shared-data contention. |
| **Switch between two processes** | May switch address space and protection context. | May incur additional mapping, TLB, and process resource management costs. |
| **Switch to a different CPU core** | Thread runs on a different core than previously. | May reduce cache/NUMA locality; does not always occur. |

Do not conclude that switching between two threads in the same process is always cheap or switching between two processes is always costlier by a fixed ratio. Lock contention, cache misses, and shared data can make a multithreaded workload inside one process very expensive.

## 7. Creating Too Many Threads: Oversubscription

**Oversubscription** occurs when runnable threads significantly exceed the number of logical CPUs capable of executing them simultaneously. For example, a machine has 8 logical CPUs yet an application consistently keeps 100 runnable threads. The OS must slice CPU time among many threads, increasing switching and wait times before running.

~~~mermaid
flowchart TD
    A["Many threads created"]
    B{"Runnable threads vs. CPUs"}
    C["Within capacity: CPUs can serve load"]
    D["Excessive: many threads wait turns"]
    E["More context switches and wait times"]
    F["Latency rises, throughput may drop"]
    A --> B
    B -->|"Appropriate"| C
    B -->|"Too many"| D --> E --> F
~~~

Impacts go beyond context switches:

- Each thread may need a private stack and management structs, raising memory usage.
- Many threads contend on locks, queues, allocators, or I/O resources.
- The scheduler must manage a larger set of runnable threads.
- Many threads waking simultaneously can trigger a **thundering herd**, where many threads compete for a single event/resource even though only a few can proceed.
- Cache locality drops when threads migrate or alternate too frequently.
- If the system begins paging/swapping from memory pressure, latency can spike dramatically.

However, there is no single thread-count threshold valid for every program. Reasonable thread counts depend on CPU count, CPU-bound/I/O-bound ratio, wait durations, memory, shared data structures, and latency targets.

## 8. CPU-Bound and I/O-Bound Need Different Organization

### 8.1. CPU-Bound Work

CPU-bound work primarily needs CPU processing time, such as compression, encryption, image computation, or simulation. Having more CPU-bound threads than logical CPUs forces them to compete for the same resource. Raising thread count far beyond CPU count usually does not increase compute capacity; it can raise overhead.

For CPU-bound workloads, a typical starting point is worker count near available CPU count, followed by measuring and adjusting for real characteristics. Fewer than CPU count may be needed if some cores are reserved for OS/other services, or slightly more in some models with wait/sync costs. Do not treat core count as a rigid formula.

### 8.2. I/O-Bound Work

I/O-bound work typically spends much time waiting on network, disk, devices, or external services. While one thread is blocked waiting on I/O, the CPU can run another thread. Thus, thread count can exceed logical CPU count and remain beneficial if threads truly spend a significant share of time blocked.

Yet creating one OS thread per request also has limits: each thread consumes memory, handles, and state; rising request volume can grow waiting thread counts unboundedly. That calls for pools, concurrency limits, queues, or asynchronous I/O.

| Workload profile | Organizational direction to consider |
| --- | --- |
| Heavy compute, little waiting | Worker pool bounded near CPU capacity; avoid too many runnable threads. |
| Many I/O wait operations | Appropriately bounded pool or async I/O mechanisms; manage timeouts and pending request counts. |
| Mixed CPU and I/O | Separate I/O stages from CPU stages, or use separate pools so CPU workers aren't tied up by long waits. |
| Spiky bursts | Bounded queues, backpressure, and rejection/load-shedding policies. |

## 9. Blocked Threads: Waiting on What and Holding Which Resources?

A thread can block for many reasons:

| Wait reason | Example | What to watch out for |
| --- | --- | --- |
| **I/O** | Reading files, waiting on network responses, waiting on devices. | Wait times can be unpredictable; async I/O can be used. |
| **Mutex/lock** | Waiting for another thread to release a lock. | If lock hold durations are long, many threads can pile up. |
| **Condition variable/event** | Waiting for a condition or signal. | Must re-check condition after waking up. |
| **Semaphore/permit** | Waiting for permission to use a limited resource. | Waiting thread count can surge when resources are held long. |
| **Join/wait** | Waiting for another thread or task to finish. | Can create dependency chains or deadlocks. |
| **Timer/sleep** | Waiting until the next scheduled time. | Avoid spawning too many threads merely to sleep periodically. |

A blocked thread typically does not consume continuous CPU, yet still holds stack memory, state, data references, and potentially other resources. If a thread blocks while holding a lock, other threads needing that lock can block as well.

### 9.1. Distinguishing I/O Wait and Lock Wait

I/O wait is typically waiting for an external device or system to finish. Lock wait is waiting for another thread to release a synchronization resource. The two waits require different treatments:

- For I/O, consider timeouts, cancellation, retries, async I/O, and capping in-flight requests.
- For locks, shorten hold durations, narrow critical sections, avoid performing I/O while holding locks, and analyze lock acquisition order.

Simply increasing thread count does not fix lock contention. If one lock protects an overly large shared region, more workers can worsen contention.

## 10. Managing Blocked Threads with Pools and Queues

Instead of spawning a new thread for every request, applications can use a **thread pool**: a bounded set of workers pulling jobs from a queue. When a worker finishes, it pulls the next job.

~~~mermaid
flowchart LR
    A["Incoming requests"]
    B["Bounded queue"]
    C["Worker 1"]
    D["Worker 2"]
    E["Worker N"]
    F["Results"]
    A --> B
    B --> C
    B --> D
    B --> E
    C --> F
    D --> F
    E --> F
~~~

Pools help control thread counts and running workload. However, a pool does not automatically solve all problems:

- If all workers block on slow I/O, the queue can stall unprocessed.
- If workers wait on another task submitted to the same pool, worker-starvation deadlock can occur.
- If the queue is unbounded, memory can still grow with pending requests.
- If a worker holds a lock while waiting, other jobs can stall.
- If the pool is too small, throughput can stay low despite idle CPU.

Thus, pools must pair with bounded queues, timeouts, rejection or backpressure policies, and monitoring of running/blocked worker counts.

### 10.1. Deadlock from Workers Waiting on Workers

Suppose a pool has two workers. Both workers pick up parent tasks, then each parent submits a child task into the same pool and waits for the child to complete. With both workers waiting, zero free workers remain to run the child tasks. The system can enter a deadlock.

~~~text
Worker 1: runs parent task A -> waits for child task A
Worker 2: runs parent task B -> waits for child task B

Queue: child task A, child task B
Free workers: 0

The two child tasks cannot start because all workers are waiting.
~~~

Avoid this by not blocking parent workers waiting on jobs in the same pool, using asynchronous completion mechanisms, splitting pools appropriately, or designing a scheduler able to run other tasks while one waits.

## 11. Asynchronous I/O, Event Loops, and Lightweight Tasks

One way to manage many waiting operations is **asynchronous I/O**. Rather than holding an OS thread for every waiting operation, the program registers an I/O request and receives notification when it finishes or is ready to proceed. An event loop or runtime can dispatch many requests onto fewer workers than the number of active requests.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant R as Runtime / event loop
    participant I as I/O subsystem
    A->>R: Submit async I/O request
    R->>I: Register operation
    R-->>A: Continue other work
    I-->>R: Completion / readiness notification
    R->>A: Trigger next processing step
~~~

In this model, waiting operations do not necessarily tie up an OS worker throughout the wait. However, when results arrive, subsequent processing still needs CPU; if a handler computes for too long, it can stall the event loop. Hence CPU-bound work typically needs offloading to appropriate workers.

Some runtimes support **user-space lightweight tasks** (user-mode threads, fibers, coroutines, or equivalent units). They let many logical flows of work be dispatched onto a small number of OS threads. This cuts part of OS thread creation/management cost, yet does not make resources infinite:

- If a lightweight task calls a blocking operation unmanaged by the runtime, its host OS worker can block.
- If a task fails to yield in a cooperative runtime, other tasks on the same worker can starve.
- If a CPU-bound task runs too long, it still needs CPU and may have to be moved to a separate pool.
- Cancellation, stacks, state saving, and worker migration depend on the runtime.

Do not equate coroutines, fibers, user-mode threads, and kernel threads. They may offer similar programming experiences yet differ in who schedules them, how I/O waits work, and how OS resources are consumed.

## 12. Concurrency Limits and Backpressure

A stable system needs bounds on both running work and waiting work. Otherwise, incoming load exceeding processing capacity will continuously inflate queues, memory, and latency.

Common mechanisms:

- **Bounded queue:** limits pending elements.
- **Concurrency limit:** limits tasks/threads running simultaneously.
- **Backpressure:** signals senders to slow down or pause.
- **Timeout:** never wait indefinitely for a resource or operation.
- **Cancellation:** allows dropping work no longer needed when possible.
- **Admission control:** rejects or defers new requests when overloaded.
- **Bulkhead:** isolates pools/queues by work type so one congested group doesn't consume all resources of another.

For example, a service might limit 32 running image-conversion tasks and 200 queued tasks. When the queue fills, the service returns an overload response or asks clients to retry later. These numbers are only illustrative; proper limits must be determined by load measurements and resource budgets.

## 13. Priority, Starvation, and Priority Inversion

When multiple threads compete for CPU or locks, priority policies can affect run order. Yet high priority does not guarantee work always finishes quickly:

- **Starvation:** a low-priority thread is repeatedly denied CPU or resources because other threads always preempt/precede it.
- **Priority inversion:** a high-priority thread waits on a lock held by a low-priority thread; a medium-priority thread may keep running, making it hard for the lock-holding thread to run and release the lock.
- **Lock convoy:** multiple threads queue up for the same lock, waking sequentially only to contend again, creating extra orchestration overhead.

Some systems support **priority inheritance** or **priority ceiling** to mitigate priority inversion under certain conditions. Specific mechanisms depend on the OS/RTOS and mutex type. Do not simply raise a blocked thread's priority without understanding which thread holds the resource.

In real-time systems, deadlines and worst-case response times must be analyzed, not just average throughput. A control thread with a deadline can be delayed by locks, I/O, interrupts, preemption, or other higher-priority tasks.

## 14. Measuring to Choose the Right Thread Count

There is no single formula for optimal thread count. Measure realistic workload types and observe metrics:

| Metric | What does it reveal? |
| --- | --- |
| **CPU utilization** | Whether CPUs are busy or have idle time; high usage alone doesn't prove good performance. |
| **Runnable queue length** | How many threads are eligible yet waiting for CPU. |
| **Context switches per second** | Switching frequency; compare against throughput and latency. |
| **Blocked thread count** | Number of threads waiting on I/O, locks, or other conditions. |
| **Queue depth / queue wait time** | Backlogged work and wait duration before starting. |
| **Lock contention / wait duration** | Degree of lock contention and time spent stalled. |
| **Memory per thread / total memory** | Stack and management structure costs of threads. |
| **Latency percentiles** | p50/p95/p99 latency, revealing slow requests in the distribution tail. |
| **Throughput** | Jobs completed per unit time. |

### Simple Example

Suppose a machine has 8 logical CPUs. Testing with a CPU-bound pool:

| Workers | Hypothetical throughput | Hypothetical p95 latency | Observation |
| ---: | ---: | ---: | --- |
| 4 | 720 jobs/sec | 42 ms | May underutilize available CPUs. |
| 8 | 1,000 jobs/sec | 48 ms | Throughput rises in this example. |
| 16 | 930 jobs/sec | 85 ms | Contention and orchestration increase. |
| 64 | 610 jobs/sec | 210 ms | Oversubscription impact is clear. |

Numbers above only illustrate trends, not benchmarks or recommendations for every machine. An I/O-bound workload may need more than 8 workers; a workload bottlenecked on a shared lock may see no throughput gain even with more CPUs. Change one factor at a time, keep input load comparable, and repeat measurements.

## 15. Design and Diagnostic Procedure

When an application has too many threads or slow responses, follow this sequence:

1. **Identify work type:** CPU-bound, I/O-bound, lock waiting, or event waiting?
2. **Measure threads by state:** running, runnable, blocked, terminated.
3. **Locate long wait points:** I/O, locks, queues, joins, or dependent services.
4. **Check worker counts and queues:** are they exceeding CPU/memory budgets or accumulating unboundedly?
5. **Observe context switches and cache locality:** does switch rate climb while throughput drops?
6. **Split work groups if needed:** do not let I/O-waiting tasks consume all CPU-dedicated workers.
7. **Set limits and overload policies:** queues, concurrency, timeouts, cancellation, backpressure.
8. **Re-measure latency and throughput:** check p95/p99 as well, not just averages.

Common symptoms and investigation directions:

| Symptom | Possibilities to check |
| --- | --- |
| High CPU, long runnable queue, flat throughput | Too many CPU-bound threads, lock contention, or switching overhead. |
| Low CPU yet many blocked threads | Slow I/O, long-held locks, exhausted pool, or slow downstream service. |
| Thread count and memory rising steadily | Unbounded thread creation, waits without timeouts, or thread lifecycle leaks. |
| Some requests very slow despite good average | Queue wait, lock convoy, starvation, or long tasks occupying workers. |
| Pool full yet CPU idle | Workers may be waiting on I/O/locks or pool design mismatches workload. |
| Adding workers worsens performance | Oversubscription, contention, poor cache locality, or overloaded downstream resource. |

## 16. Self-Check Scenarios

**Scenario A — Many CPU-bound threads.** Machine has 8 logical CPUs; app spawns 200 mostly-compute runnable threads. Why can adding threads slow it down? **Because threads compete for the same CPU capacity**, increasing scheduling wait times, context switches, and cache/memory pressure.

**Scenario B — Many threads waiting on network.** Service has thousands of threads yet CPU usage is low. Can you conclude there is no problem since blocked threads don't burn CPU? **No.** They still hold stacks and resources, can exhaust memory/handles, and trigger large bursts when woken together.

**Scenario C — Hung worker pool.** All workers wait on child tasks submitted to the same queue. Why is there no progress? **No free workers remain to run child tasks**, creating deadlock because parent workers occupy the whole pool while waiting.

**Scenario D — Slow event loop.** A handler runs long CPU computation on the event loop thread. Other incoming events aren't processed yet. How to improve? **Offload CPU-bound work to appropriate workers**, keeping handlers short and non-blocking on the event loop.

**Scenario E — Shared lock.** Increasing workers from 8 to 32 lowers throughput and raises lock wait time. Should you keep adding workers? **Not before addressing the contention point.** Narrow critical sections, reduce sharing, or redesign data structures/coordination.

**Scenario F — Thread blocked indefinitely.** A worker waits for a network response with no timeout. What is the risk? **The worker can be held forever**, gradually exhausting the pool; timeouts, cancellation, and recovery policies are needed.

## 17. Key Takeaways

**Context switching** lets the CPU alternate across threads yet incurs direct and indirect costs. **Oversubscription** makes excessive runnable threads compete for CPU capacity, raising latency and potentially lowering throughput. **Blocked threads** do not run on CPU while waiting yet continue holding memory and resources, requiring management of counts and wait durations.

When designing runtimes or multithreaded applications, classify work, bound workers and queues, avoid holding locks across I/O waits, use asynchronous mechanisms where appropriate, and measure both latency and throughput. Suitable thread counts depend on load, CPUs, memory, and platform policies; no single fixed number fits every program.

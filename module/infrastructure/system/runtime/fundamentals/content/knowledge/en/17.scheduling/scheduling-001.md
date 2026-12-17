# Schedulable Units in the OS and in the Runtime

A computer may have hundreds of concurrent tasks to process but only a few logical CPUs. The system must decide **which unit runs on the CPU, at what time, and for how long**. At the operating system layer, the schedulable unit is typically an operating system thread (*OS thread*). At the application runtime layer, the unit being coordinated may be a task, coroutine, fiber, or another logical unit of work. These two layers cooperate, yet they do not necessarily schedule the same kind of unit.

This lesson belongs to the **Scheduling** chapter of the **RUNTIME_FUNDAMENTALS — Understanding language-agnostic runtimes** module. Within this module, a runtime refers to the mechanisms that support programs and software in general during execution, rather than belonging to a single programming language. Therefore, this lesson focuses on the general model: **the operating system schedules kernel-managed execution entities; a runtime can schedule logical units of work onto those entities**. Specific terminology and implementation details vary across operating systems, runtimes, and libraries.

After completing this lesson, you will be able to:

- Distinguish between a process, OS thread, runtime task, fiber, and coroutine.
- Identify which layer actually selects a unit to run on the CPU.
- Explain the relationship between the OS scheduler and the runtime scheduler.
- Compare 1:1, M:1, and M:N mapping models between tasks/runtime threads and OS threads.
- Understand the difference between preemptive and cooperative scheduling.
- Explain event loops, thread pools, work stealing, and the impact of blocking operations.
- Recognize oversubscription, starvation, affinity, priority, and CPU quotas.
- Choose ways to observe, measure, and diagnose scheduling performance.

## 1. What Is Execution Scheduling?

**Scheduling** is the act of deciding which unit of work or execution entity gets to use processing resources, when it runs, and under what conditions it yields its turn or waits. Within the scope of this lesson, the focus is CPU scheduling and work coordination within the runtime.

A system may have:

- Multiple existing processes.
- Multiple threads within each process.
- Multiple tasks or coroutines within a runtime.
- A number of logical CPUs capable of executing at the same time.

Not every existing unit is currently running. A unit may be ready and waiting for a CPU, actively running, waiting on I/O, waiting on a lock, or already terminated.

### 1.1. Three Questions to Separate

When saying a piece of work is scheduled, you need to ask:

1. **Which unit is being selected?** A process, OS thread, runtime task, or coroutine?
2. **Who makes the selection?** The kernel scheduler, runtime scheduler, event loop, or another coordinator?
3. **Where does it run?** On a logical CPU, OS thread, worker thread, or a specific executor?

Without separating these three questions, it is very easy to mistakenly assume that every task always corresponds to one OS thread or that every process always occupies a dedicated CPU.

### 1.2. Scheduling Does Not Create Extra CPU Capacity

Scheduling distributes available processing time and resources. If there are 20 runnable threads but the machine only has 4 logical CPUs, typically at most around 4 threads can execute simultaneously on those CPUs at a given moment. The remaining threads wait for their turn or are blocked.

A runtime can manage thousands of logical tasks on a small group of workers, but that does not turn one CPU into multiple CPUs. It helps organize work and utilize waiting time more effectively.

## 2. Distinguishing Processes, OS Threads, and Runtime Units of Work

These concepts often appear together, yet they represent different roles.

| Unit | Role | Who Typically Manages/Schedules It? |
|---|---|---|
| **Process** | Resource, memory, identity, and protection domain of a running program | The OS manages its lifecycle; on many modern OSes, the CPU scheduler selects threads inside the process |
| **OS thread** | Execution stream with kernel context that can be scheduled onto a CPU by the kernel | Kernel scheduler |
| **Runtime task/job** | Logical unit of work managed by the runtime or application | Runtime scheduler/executor |
| **Fiber** | Lightweight execution unit, typically with its own stack or continuation state | Library/runtime coordinates it; mapping to OS threads depends on the model |
| **Coroutine** | Execution unit that can suspend and resume from a saved state | Runtime/event loop/executor, or a hybrid mechanism |
| **Callback/continuation** | Portion of work resumed when an event or condition occurs | Invoked next by an event loop or scheduler |

A process is typically the container domain for resources; a thread is the execution entity that the kernel can dispatch; a task/coroutine describes work at a higher level. A runtime may use tasks to decide which work runs next, then hand that work to an OS thread.

### 2.1. Service Example

Suppose a service process receives requests from the network. Inside it, there are:

- 8 OS threads acting as workers.
- 2,000 tasks representing requests being processed or waiting for I/O.
- An event loop monitoring sockets and completion events.

At a given point in time, the 8 workers can run at most 8 code paths on CPUs if enough logical CPUs are available and unthrottled. Having 2,000 tasks does not mean there are 2,000 OS threads. Many tasks may be waiting for network data without keeping a worker thread continuously occupied.

### 2.2. One OS Thread Can Run Multiple Tasks Over Time

A runtime can pick task A, run it until it finishes or suspends, and then use the same OS thread to run task B. When A is woken up by an event, the runtime can place A back into a queue and resume it on a different worker if the model permits.

Therefore, **the unit scheduled by the runtime is not necessarily the unit scheduled by the kernel**.

## 3. OS Scheduler: The Kernel Picks Which Thread Runs on the CPU

On many modern multitasking operating systems, the unit selected by the CPU scheduler is typically an **OS thread** or an equivalent schedulable entity. The kernel maintains runnable/waiting states, priority, affinity, and other information needed to allocate CPU time.

### 3.1. Common States

| State | Meaning |
|---|---|
| **Running** | The thread is currently executing on a CPU |
| **Runnable/Ready** | The thread can run, but is waiting for a CPU |
| **Blocked/Waiting** | The thread is waiting for I/O, a lock, an event, or another condition |
| **Suspended** | The thread is suspended by a platform mechanism and is not normally scheduled |
| **Terminated** | The thread has finished and no longer executes |

Exact state names and representations depend on the OS. A blocked thread does not need CPU time while waiting for its condition; when woken up, it usually returns to a runnable state.

### 3.2. Runnable Queues

The kernel needs to track which threads are eligible to run. This may be organized as one or multiple queues, structured per CPU, per priority level, or per resource group. When a CPU needs to pick the next piece of work, the scheduler applies the system policy.

Conceptual model:

~~~mermaid
flowchart TD
    A["OS threads"] --> B{"State"}
    B --> C["Runnable"]
    B --> D["Blocked / Waiting"]
    C --> E["Run queue"]
    E --> F["Kernel scheduler"]
    F --> G["Logical CPU 0"]
    F --> H["Logical CPU 1"]
    F --> I["Logical CPU N"]
    D --> J["I/O / event / lock satisfied"]
    J --> E
~~~

This is a simplified diagram. Real kernels may use multiple run queues, load balancing, and complex wake-up mechanisms.

### 3.3. Context Switch

When a CPU switches from thread A to thread B, the kernel saves the necessary state of A and restores the state of B. This is called a **context switch**.

A context switch incurs costs:

- Saving/restoring registers and execution state.
- Changing certain memory management or protection information depending on the situation.
- Impact on CPU caches and the TLB.
- Kernel bookkeeping work.

Not every task switch inside a runtime is an OS context switch. If a runtime switches from task A to task B on the same OS thread, it may only save/restore task state without requiring the kernel to switch threads.

## 4. Runtime Scheduler: Picking Which Task Runs Next

A runtime can provide its own scheduler to manage tasks, coroutines, fibers, or jobs. This scheduler decides:

- Which task is placed into the runnable queue.
- Which task runs next on a worker.
- Which task must wait for an event.
- When a task is resumed after waiting.
- How many workers are active and how work is distributed.

A runtime scheduler usually does not pick a physical CPU directly. It assigns a task to an OS thread/worker; the kernel scheduler then decides on which CPU and when that thread runs.

### 4.1. Two Cascading Scheduling Layers

~~~mermaid
flowchart TD
    A["Task / coroutine / job"] --> B["Runtime scheduler"]
    B --> C["Worker OS thread 1"]
    B --> D["Worker OS thread 2"]
    B --> E["Worker OS thread N"]
    C --> F["OS scheduler"]
    D --> F
    E --> F
    F --> G["Logical CPU"]
~~~

The runtime decides **which task is assigned to a worker**; the OS decides **which worker thread is granted a CPU**. A task may wait in a runtime queue even when CPUs are idle, if the runtime has not yet handed that task to a worker. Conversely, a worker thread may be runnable yet still wait for the kernel to grant it a CPU.

### 4.2. Scheduler and Executor

Some systems distinguish between:

- **Scheduler:** decides which work is ready or should run next.
- **Executor:** executes work using worker threads, a CPU pool, or another mechanism.

In many libraries, both roles are combined into a single component. When reading documentation, you need to understand the specific contract rather than relying solely on the name.

### 4.3. A Runtime May Not Have Its Own Scheduler

A program can create OS threads directly and let the kernel scheduler handle all CPU allocation. A thin runtime or simple native program might not need its own task scheduler.

Conversely, a runtime managing many lightweight tasks may have its own scheduler/executor to avoid creating one OS thread per unit of work.

## 5. Mapping Models Between Runtime Threads and OS Threads

An important question is how execution units managed by the runtime map onto OS threads. There are three common conceptual models.

### 5.1. The 1:1 Model

Each thread provided by the runtime corresponds to one OS thread.

~~~text
Runtime thread A ──► OS thread A
Runtime thread B ──► OS thread B
Runtime thread C ──► OS thread C
~~~

Characteristics:

- Each thread can be independently scheduled by the kernel.
- If one thread blocks in a syscall or synchronous I/O, other threads can still run.
- Creation, stack, and management costs are typically higher than for lightweight task units.
- Creating too many threads can cause oversubscription and consume excessive memory.

This is a common model for many OS thread APIs and runtimes that use threads directly.

### 5.2. The M:1 Model

Multiple runtime threads/fibers are multiplexed onto a single OS thread.

~~~text
Runtime task A ─┐
Runtime task B ─┼──► One OS thread
Runtime task C ─┘
~~~

Characteristics:

- Switching between lightweight units can be performed by the runtime.
- It does not necessarily create multiple OS threads.
- If the single OS thread blocks in an operation not switched by the runtime, all units multiplexed onto it may stall.
- It cannot utilize multiple CPUs in parallel through a single OS thread.

This model can fit certain cooperative runtimes or systems with a single-threaded event loop.

### 5.3. The M:N Model

Multiple tasks/fibers/coroutines are distributed onto a pool of OS threads.

~~~text
Task A ─┐             ┌──► OS thread 1
Task B ─┼── Runtime ──┼──► OS thread 2
Task C ─┤  scheduler  └──► OS thread 3
Task D ─┘
~~~

Characteristics:

- Can manage more lightweight units than the number of OS threads.
- Can utilize multiple logical CPUs through a group of workers.
- The runtime needs to handle queues, synchronization, and work distribution.
- Unmanaged blocking can occupy a worker and reduce execution capacity.
- A task may resume on a different worker if the model and contract allow.

This is a conceptual model; actual names and implementations may differ. Some systems use tasks instead of creating a dedicated runtime thread per unit.

### 5.4. Quick Comparison

| Model | Runtime Units | OS Threads | Strengths | Main Limitations |
|---|---:|---:|---|---|
| 1:1 | N | N | Kernel manages each thread; blocking one thread does not necessarily block others | Thread overhead and oversubscription |
| M:1 | N | 1 | Lightweight units, runtime-controlled switching | One blocking call can stall the entire group; no parallel CPU execution across multiple OS threads |
| M:N | N | M, usually M < N | Decouples task count from worker count; can utilize multiple CPUs | Complex scheduler; requires blocking and synchronization management |

## 6. Preemptive and Cooperative Scheduling

Two coordination approaches are frequently discussed: **preemptive** and **cooperative**.

### 6.1. Preemptive Scheduling

In preemptive scheduling, the scheduler can take the CPU away from a running thread and switch to another thread based on a timer, priority, or system policy. A thread does not need to voluntarily yield the CPU at every point.

Benefits:

- A long-running thread does not necessarily hold the CPU forever.
- The system can share time across multiple runnable threads.
- The kernel can react to priorities and load.

Trade-offs:

- A thread can be interrupted at various locations.
- Shared data must be synchronized because interleaving order is hard to predict.
- Context switches and timer/scheduling operations incur overhead.

### 6.2. Cooperative Scheduling

In cooperative scheduling, an execution unit typically must yield control at designated points, such as yield, await, or when waiting on a runtime-managed event.

Benefits:

- The runtime can switch tasks at known points.
- It can reduce switching overhead compared to OS threads.
- It makes organizing many I/O-waiting tasks over few workers easier.

Risks:

- A task running too long without yielding can starve other tasks.
- An unsupported blocking operation can tie up a worker.
- Programmers must understand yield points and reentrancy rules.

### 6.3. Two Layers Can Use Different Policies

A runtime can schedule tasks cooperatively on a worker pool, while the kernel still preempts the workers' OS threads. Thus, a task may only yield at `await`, yet the worker thread can still have its CPU taken away by the kernel to run another thread.

In other words, **cooperative scheduling at the runtime layer does not mean the entire system loses preemption**.

## 7. Event Loops and Event-Driven Scheduling

An event loop typically runs a loop that receives events, selects the corresponding callback or continuation, and executes them. When there is no work, it can wait for the OS to notify it of socket, timer, or I/O events.

~~~mermaid
flowchart TD
    A["Event loop"] --> B["Wait for events / I/O / timers"]
    B --> C["Event ready or completed"]
    C --> D["Enqueue callback/task"]
    D --> E["Run callback/task"]
    E --> F{"More synchronous work?"}
    F -- "Yes" --> E
    F -- "No" --> A
~~~

### 7.1. An Event Loop Is Not One OS Thread per Connection

An event loop can monitor many sockets or timers on one or a few OS threads. When a socket has no data yet, the event loop does not need to keep a dedicated thread blocked for that socket.

When an event arrives, the loop receives the notification, queues the associated callback or task, and executes it when its turn comes.

### 7.2. Long Callbacks Slow Down the Event Loop

If a callback runs CPU work for a long time without yielding, the event loop may fail to process other events in time. Consequences include:

- Event processing latency increases.
- Timers are delayed.
- Ready sockets do not have their callbacks executed yet.
- Other connections sharing the same event loop are impacted.

CPU-heavy work may need to be offloaded to an appropriate worker pool or executor so it does not occupy the event loop for too long.

### 7.3. Readiness and Completion

Some APIs notify that I/O is **ready** to be performed; other APIs notify that an I/O operation has **completed**. These are two different models:

- Readiness-based: the runtime is notified that a socket can read/write without blocking under current conditions, and then performs the operation.
- Completion-based: the runtime receives the result once the asynchronous operation has finished.

The event loop must correctly follow the semantics of the I/O API in use. A readiness event does not guarantee that all requested data is available; the operation may read less than expected or still need to retry.

## 8. Blocking and Its Impact on Workers

A thread blocked in a synchronous I/O operation usually cannot execute other tasks during the wait. In a 1:1 model, other threads can still run. In an M:1 model, a blocking call on the single OS thread can halt progress for all tasks on that thread. In M:N, blocking can occupy a worker and reduce the number of remaining workers.

### 8.1. Blocking in a Thread Pool

Suppose a pool has 4 workers. If all 4 workers are blocked waiting on an external service, new tasks may sit in the queue even when CPUs are idle.

This is not necessarily a CPU bottleneck; it may be **worker starvation** caused by all workers waiting.

### 8.2. How to Handle It

- Use asynchronous I/O APIs when supported and appropriate for the platform.
- Isolate blocking work into a dedicated pool.
- Limit the number of concurrent blocking operations.
- Set timeouts and cooperative cancellation for long-waiting operations.
- Monitor queue depth, busy/blocked workers, and wait times.
- Avoid calling blocking APIs directly on the event loop.

Not all asynchronous I/O is threadless; some runtimes may use internal workers or thread pools for implementation. What matters is the contract visible to the application and how worker resources are managed.

## 9. Thread Pools, Work Queues, and Work Stealing

A thread pool maintains a number of OS threads/workers to process queued tasks. Pools help reuse threads and bound the number of running entities.

### 9.1. Work Queues

A simple model:

~~~mermaid
flowchart LR
    A["Task producers"] --> Q["Work queue"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    Q --> W3["Worker 3"]
    W1 --> R["Result / completion"]
    W2 --> R
    W3 --> R
~~~

Queues can be FIFO, prioritized, partitioned, or structured as multiple local queues. An unbounded queue risks growing memory usage and latency when the arrival rate exceeds processing speed.

### 9.2. Work Stealing

In a **work stealing** model, each worker can have a local task queue. An idle worker can take some tasks from another worker's queue instead of sitting idle.

Benefits:

- Reduces worker idle time when load is uneven.
- Distributes tasks flexibly.
- Can reduce contention on a single global queue.

Trade-offs:

- Requires queue synchronization and handling races during stealing.
- Tasks may run on a different worker, affecting locality or thread affinity.
- Execution order behavior is not necessarily globally FIFO.

### 9.3. Backpressure

If producers continuously submit tasks faster than workers can process them, the queue grows without bound. Backpressure helps control this:

- Bounding the queue size.
- Making producers wait or slow down.
- Rejecting work during overload.
- Coalescing or dropping unneeded work.
- Adjusting the worker count within resource limits.

Backpressure is part of load management; merely increasing the worker count can worsen the situation if downstream dependencies or CPUs are already saturated.

## 10. CPU-Bound and I/O-Bound

Workload characteristics strongly influence how worker counts and scheduling models are chosen.

### 10.1. CPU-Bound

CPU-bound work primarily needs CPU processing time: data compression, encryption, computation, image processing, or numerical analysis.

For CPU-bound workloads:

- Increasing the worker count beyond available CPUs does not necessarily increase throughput.
- Too many runnable threads can increase context switches and cache contention.
- Work needs to be split into sufficiently large units so scheduling overhead does not dominate actual work.
- Concurrency may need to be capped near actual CPU capacity.

### 10.2. I/O-Bound

I/O-bound work frequently waits on networks, disks, databases, or devices.

For I/O-bound workloads:

- Many tasks may be waiting simultaneously.
- An event loop or async tasks can utilize wait time without needing one OS thread per task.
- If using a thread pool, worker count and timeouts must fit dependency latencies.
- Raising concurrency too high can overload external services.

### 10.3. Mixed Workloads

A service may receive data over the network, decrypt it on the CPU, query a database, and then encrypt the result. One strategy is to split I/O and CPU-bound stages into different executors or concurrency limits. However, splitting across additional queues also incurs data transfer and synchronization overhead; the entire processing path must be measured.

## 11. Priority, Fairness, and Starvation

A scheduler may use priorities or fairness policies to allocate CPU time. These concepts must be understood within the scope of a specific scheduler.

### 11.1. Priority

Priority indicates the relative preference a scheduler may use when selecting work. High priority does not mean immediate execution or a dedicated CPU.

Setting priority too high for a thread can make it difficult for other threads to run, especially when the workload stays continuously runnable.

### 11.2. Fairness

Fairness is the degree to which a scheduler distributes execution opportunities across units according to policy. Fairness does not necessarily mean each thread receives the exact same amount of CPU time; the scheduler may factor in priority, resource groups, deadlines, or weights.

### 11.3. Starvation

Starvation occurs when a unit consistently lacks sufficient opportunity to make progress because resources are consumed by other units or the policy is unfair to it.

At the runtime layer, tasks can starve due to:

- Low-priority queues never being picked.
- Workers being monopolized by long tasks.
- A task holding a lock for too long.
- The scheduler lacking appropriate fairness or yield mechanisms.

Solutions can include execution time limits, aging, quotas, pool partitioning, queue fairness, or splitting long tasks into smaller chunks.

## 12. CPU Affinity, Processor Groups, and Resource Limits

### 12.1. CPU Affinity

CPU affinity is a configuration that restricts or hints which logical CPUs a thread/process is allowed to run on. It can be useful for workloads needing locality or avoiding migration between CPUs, but it can also reduce load-balancing capability.

If affinity is too narrow, a thread may wait for a CPU while other CPUs sit idle. Unless there is a clear measured reason, it is usually best to let the scheduler balance load according to platform policy.

### 12.2. NUMA Locality

On NUMA machines, CPUs and RAM regions can have different access distances. The scheduler and allocator may need to cooperate so a thread runs close to the memory region it frequently accesses.

Migrating a thread to another node can alter locality. However, pinning threads to fixed CPUs can also cause imbalance. Memory latency, cache misses, and per-node load should be measured.

### 12.3. CPU Quotas and Containers

In VMs/containers or resource groups, the OS can limit the amount of CPU a workload is allowed to use. A process with multiple runnable threads can still be throttled when hitting its quota.

Consequently, the number of logical CPUs visible to a process does not necessarily equal the amount of CPU time it is permitted to consume continuously. When diagnosing slowdowns, check all of the following:

- CPU utilization.
- Runnable thread count.
- CPU quota/throttling.
- Affinity/cpuset.
- Host and resource-group load.

## 13. Switching Between Tasks and Threads: Constraints to Remember

When a runtime allows a task to resume on a different worker, certain assumptions about thread-local state or thread-bound resources may no longer hold.

### 13.1. Thread-Local Storage

Thread-local storage binds data to an OS thread. If a task runs on worker A and then resumes on worker B, thread-local data does not automatically follow the task.

If data needs to stay attached to the task, use task-local context or a context propagation mechanism supported by the runtime.

### 13.2. Thread Affinity

Some APIs or resources require operations to run on the same thread that created or registered them—for example, certain UI frameworks, native libraries, or specialized synchronization objects.

Tasks using such resources may need to stay pinned to an appropriate worker/thread. Not every task can migrate freely.

### 13.3. Held Locks and State

If a task suspends while holding a lock, other tasks may be blocked. Some runtimes forbid suspending at arbitrary points or have mechanisms to ensure locks are managed properly. You need to understand the rules of the runtime and synchronization library being used.

### 13.4. Continuations and Context Propagation

Coroutines/tasks can save continuation state to resume after an event occurs. Context such as trace ID, security context, transaction context, or locale may need to be propagated with the task instead of relying on thread-local storage.

If context is lost when switching workers, logs/tracing may become inaccurate or authorization checks may no longer work as expected.

## 14. Measuring and Diagnosing Scheduling

A slow program is not necessarily caused by a weak CPU. It can be slow because tasks sit in runtime queues, workers are blocked, OS threads wait for CPUs, quotas are throttled, or lock contention occurs.

### 14.1. Useful Metrics

| Metric | Meaning | Layer to Observe |
|---|---|---|
| **Runnable thread count** | Number of threads ready to run but waiting for a CPU | OS |
| **Context switches** | Number of context switches | OS |
| **CPU utilization** | CPU usage over time | OS/host/container |
| **Run queue latency** | Time a thread waits to be granted a CPU | OS |
| **Task queue depth** | Number of tasks waiting for a runtime worker | Runtime |
| **Task scheduling delay** | Time from when a task becomes ready until it starts running | Runtime |
| **Worker utilization** | Fraction of time workers spend working | Runtime/executor |
| **Blocked worker count** | Number of workers blocked or waiting | Runtime/OS |
| **Task execution time** | Time spent executing the actual work | Runtime/application |
| **I/O wait/latency** | Time spent waiting on external operations | OS/application |

Metric names and calculation methods depend on the tools. You should separate the time a task waits on the runtime from the time an OS thread waits for a CPU.

### 14.2. Common Bottleneck Patterns

| Symptom | Possibility | What to Check |
|---|---|---|
| High CPU, high latency | CPU saturation or too many runnable threads | Per-core CPU, run queue, context switches, task duration |
| Low CPU, growing task queue | Workers blocked or too few workers | Blocked workers, I/O, pool saturation |
| Low CPU, high run queue latency | Quota, affinity, or host contention | Throttling, cpuset, host load |
| Event loop lag | Long callbacks or blocking calls on the loop | Event loop lag, callback duration |
| Many threads yet low throughput | Oversubscription, lock contention, or context switching | Thread count, lock profile, scheduler trace |
| Some tasks wait very long | Starvation, priority, or queue policy | Queue order, task age, priority |
| Performance fluctuates when tasks switch workers | Locality or thread-affinity issue | Worker migration, cache/NUMA, thread-local state |

### 14.3. Measuring Wait Time and Run Time Separately

For a task, you should separate:

- Time from creation until queued as runnable.
- Time spent waiting in the runtime queue.
- Time when a worker begins execution.
- CPU execution time.
- Time spent waiting on I/O/locks.
- Time of completion and result publication.

If you only measure total time from request receipt to response return, it is hard to tell whether the bottleneck lies in the scheduler, CPU, I/O, or external dependencies.

## 15. Example: Same Workload with Two Coordination Models

Suppose a service receives 1,000 requests. Each request needs about 2 ms of CPU and waits an average of 80 ms on the network.

### 15.1. One Thread per Request

If each request is bound to one OS thread:

- Hundreds or thousands of threads may be created under burst load.
- Many threads remain in a blocked state while waiting on the network.
- Each thread has its own stack and metadata.
- The kernel manages many schedulable entities.

This model is easy to understand, but can consume substantial memory and management overhead when concurrent requests are large.

### 15.2. Asynchronous Tasks on a Worker Pool

If each request is a task/coroutine:

- Tasks run on a worker when CPU work is needed.
- When waiting on the network via an async API, the task saves its continuation and yields the worker.
- When I/O completes, the task is placed back into the runnable queue.
- A worker group smaller than the request count can handle many waiting tasks.

This model reduces the number of OS threads needed for I/O-waiting requests, but requires a runtime scheduler, event loop, and clear error/cancellation handling rules.

### 15.3. Trade-offs

| Criterion | Thread per Request | Async Tasks on a Pool |
|---|---|---|
| Kernel unit | Many OS threads | A group of worker OS threads |
| Runtime unit | May match the thread | Independent task/coroutine |
| Cost during I/O wait | Thread is blocked | Task can yield the worker |
| Complexity | More linear control flow | Requires understanding continuations, cancellation, and context |
| Main risks | Too many threads, stack and scheduler overhead | Blocking workers, event loop lag, queue growth |

Neither model is universally better. If the workload is CPU-bound, async tasks do not reduce the CPU required. If a dependent library only offers blocking APIs, a task model may still need a separate pool for those operations.

## 16. Choosing a Scheduling Model by Workload

| Need | Design Direction to Consider | What to Control |
|---|---|---|
| Few threads, long CPU work | Direct OS threads or dedicated workers | Worker count, affinity, CPU quota |
| Many concurrent I/O-waiting requests | Event loop or async tasks/coroutines | Blocking calls, queue depth, timeouts |
| Many small CPU tasks | Thread pool / work stealing | Concurrency level, task granularity, contention |
| Work requiring thread affinity | Dedicated thread/executor | Do not migrate tasks across workers |
| Bursty load spikes | Bounded elastic pool and backpressure | Peak workers, queues, scaling time |
| Deadline-sensitive work | Deadline-aware scheduler or suitable priorities | Admission control, deadline misses, interference |
| Multiple workloads sharing a host | Quotas, resource groups, and concurrency limits | Fairness between groups, throttling |

Decisions should be based on latency targets, throughput, workload type, resource limits, and the behavior of dependent libraries.

## 17. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| “The OS scheduler schedules every coroutine directly.” | The runtime usually schedules coroutines onto workers; the kernel schedules OS threads. |
| “Every task is a thread.” | A task is a logical unit of work; it can run on one of several workers. |
| “A process always occupies one CPU.” | A process may have multiple threads or no runnable threads; CPUs are allocated per scheduler policy. |
| “Cooperative scheduling means the kernel does not preempt.” | A runtime can be cooperative while the kernel still preempts worker threads. |
| “Async means no threads are used.” | A runtime may use a thread pool or internal OS threads to implement I/O. |
| “Increasing worker count always increases throughput.” | When CPUs are saturated or dependencies are overloaded, adding workers can degrade performance. |
| “Low CPU proves the machine still has spare capacity.” | Workers may be blocked, tasks may be queued, or the workload may be constrained by quotas/affinity. |
| “A task can run on any worker.” | Thread-local state, thread-affine APIs, and native state can restrict migration. |
| “Work stealing guarantees FIFO order.” | Work stealing optimizes load balancing; execution order may differ from a global queue. |
| “Context switches only happen when switching processes.” | The kernel can switch between threads; a runtime can also switch tasks without changing OS threads. |

## 18. Key Takeaways and Application

When analyzing a program with extensive concurrent work, ask five questions:

1. **Which unit is being scheduled?** Process, OS thread, task, fiber, coroutine, or callback?
2. **Which layer decides what runs next?** Kernel scheduler, runtime scheduler, event loop, or executor?
3. **How are the units mapped?** 1:1, M:1, or M:N; can a task migrate between workers?
4. **What makes work wait?** CPU, I/O, locks, queues, quotas, priority, or affinity?
5. **Which time is being measured?** Queue delay, run queue latency, CPU time, blocking time, or total wall-clock latency?

The **operating system** usually schedules OS threads or equivalent kernel entities onto CPUs. The **runtime** can schedule tasks/coroutines/fibers onto a group of workers. The two layers coordinate: the runtime selects work for workers, and the kernel selects worker threads for CPUs. Understanding this boundary explains why tasks can wait even when CPUs are idle, why blocked workers cause queues to grow, and why adding threads does not always make a program faster.

In **RUNTIME_FUNDAMENTALS**, scheduling is the mechanism for organizing execution time and sharing processing capacity across units of work. Concepts like process, thread, task, event loop, and scheduler appear across many software systems; understanding them by their roles and management layers helps analyze performance independently of any programming language.

# OS Threads and Runtime-Managed Execution Units

## 1. A Program Can Have Multiple Execution Flows

An application often needs to handle many things: receiving network data, updating the UI, writing logs, computing, and waiting on devices. If every task had to run sequentially on a single thread, one blocking wait operation could stall all other tasks. Systems therefore organize programs into **execution threads** or work units that can be dispatched independently.

In many operating systems, an **OS thread** is the unit scheduled by the kernel to run on the CPU. At the software layer, however, a **runtime** can create lighter execution units such as tasks, coroutines, fibers, or green threads. These units can be dispatched by the runtime onto one or more OS threads.

This lesson belongs to the **Execution Threads** chapter of the **RUNTIME_FUNDAMENTALS** module, exploring the runtime of programs and software in general, independent of programming languages. Names like task, coroutine, or fiber may differ across systems; what matters is identifying **who creates the execution unit, who schedules it, what state is saved, and which resources it runs on**.

### Concepts to Distinguish

| Concept | Meaning | Who typically manages/schedules? |
|---|---|---|
| **Process** | OS-managed entity with an address space and resources | Kernel manages lifecycle and resources |
| **OS thread / kernel thread** | Execution flow recognized and scheduled by the kernel | Kernel scheduler |
| **User-level thread / green thread** | Logical thread managed by the runtime; can be mapped onto OS threads | Runtime scheduler |
| **Task** | Unit of work defined by OS or runtime; usually has completion/wait state | Depends on model |
| **Coroutine** | Execution unit that can pause and resume at a state-saved point | Runtime or language mechanism |
| **Fiber** | Typically a lightweight user-space thread with private context, switched cooperatively or by runtime | Runtime or application |
| **Event/callback** | Work triggered when an event occurs | Event loop or event system |

**Names do not have a single definition applying to all platforms.** One system may call its unit a task yet actually map it directly to an OS thread; another system may call a task lightweight work running on a pool of worker threads. You must read the execution model of the specific runtime rather than inferring from names alone.

## 2. How Do Processes and Threads Differ?

A process is typically the **scope of resources and isolation**, while a thread is **a flow of control** inside that scope.

| Characteristic | Process | OS thread |
|---|---|---|
| Address space | Typically has its own virtual address space | Uses the address space of its containing process |
| Shared code and data | Separate processes do not automatically share private memory regions | Threads in the same process typically access shared heap, global data, and mappings |
| Stack | May contain multiple stacks corresponding to its threads | Each thread has a private stack per the OS/runtime model |
| Registers/PC/IP | Not a single thread state | Has private CPU state to resume execution |
| System resources | Manages handles, file descriptors, and process resources | Can use shared process resources and has some private states |
| Creation/switching cost | Typically requires setting up broader resource/isolation boundaries | Typically lighter than a new process, though still incurs kernel and memory costs |
| Errors/crashes | Severe errors can affect the entire process | A faulty thread is not isolated like a separate process; it can often corrupt or terminate the process |

Conceptual diagram:

~~~mermaid
flowchart TD
    P["Process: shared address space and resources"]
    P --> T1["OS thread A: PC, registers, stack A"]
    P --> T2["OS thread B: PC, registers, stack B"]
    P --> T3["OS thread C: PC, registers, stack C"]
    P --- H["Heap / global data / shared libraries"]
~~~

Threads in the same process typically share data and resources, so exchanging data can be fast and direct. However, that also means one thread can alter state that another thread is reading; synchronization is required to avoid race conditions.

**A process can have just one thread or multiple threads.** A program can also create multiple processes for stronger isolation. There is no rule saying "every program has only one process and one thread."

## 3. OS Threads: Threads Managed by the Kernel

### 3.1. What State Does an OS Thread Have?

For an OS thread to pause and resume, the system must manage state such as:

- **Program counter/instruction pointer (PC/IP):** instruction position to resume at.
- **Stack pointer (SP):** position of the thread's stack.
- **General-purpose registers:** intermediate values, addresses, and operands.
- **Flags and architectural state:** status bits that must be preserved.
- **Floating-point/vector state:** FPU/SIMD state if used.
- **Kernel stack and management info:** for system calls, interrupts, and context switches.
- **Scheduling state:** ready, running, waiting, or equivalent state.

The kernel scheduler chooses which thread gets the CPU. On a multicore system, multiple OS threads can actually run simultaneously on different cores. On a single core, multiple threads alternate using the CPU according to the schedule.

### 3.2. What Happens When a Thread Blocks?

If a thread calls a synchronous I/O operation and must wait, the kernel can transition the thread to a waiting state. The CPU is freed for another thread. When the I/O completes or the awaited event occurs, the thread can be marked ready and wait for the scheduler to assign a CPU.

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Ready: Initialized
    Running --> Ready: Preempt / yield
    Ready --> Running: Scheduler assigns CPU
    Running --> Waiting: Block on I/O / lock / event
    Waiting --> Ready: Wait condition satisfied
    Running --> Finished: Exits
    Finished --> [*]
~~~

This is a conceptual model. State names and transition details depend on the OS. A thread in the waiting state does not consume CPU spinning in a wait loop, though it still occupies some resources such as stack and management info.

### 3.3. Advantages and Costs of OS Threads

OS threads have advantages:

- The kernel can schedule and preempt threads without the application having to voluntarily yield at every point.
- A thread blocked in a system call does not force other threads in the same process to block.
- Multiple CPU cores can be utilized for parallel execution.
- The OS provides thread priority, affinity, waiting, synchronization, and observability mechanisms.

In return, OS threads require kernel resources, stacks, and management operations. Creating too many threads can increase memory usage, scheduler overhead, contention, and context switches. Threads also do not automatically make code multithread-safe; shared data still requires synchronization.

## 4. Runtime-Managed Execution Units

### 4.1. Why Do Runtimes Need Units Lighter Than OS Threads?

A service may need to manage tens of thousands of connections or logical jobs, yet does not necessarily need a matching number of OS threads. Many jobs spend most of their time waiting on network, disk, or timers. If every job occupied an OS thread throughout its wait time, the system would have to hold vast numbers of stacks and kernel states.

A runtime can create **lightweight execution units** and schedule them onto a pool of OS threads. When a unit waits for an event asynchronously, the runtime saves the necessary state and uses that OS thread to run another unit.

Conceptual example:

~~~text
Runtime scheduler:
    worker_thread_1:
        task A → network wait → task C
    worker_thread_2:
        task B → CPU work → task D

Task A:
    start request
    await network data
    resume processing when data is ready
~~~

In the example, Task A does not necessarily hold a worker thread during the network wait. The runtime can save the task's continuation/state, let the worker thread run another task, and put Task A back into the queue when the event completes.

### 4.2. What Does the Runtime Manage?

Depending on its design, a runtime may manage:

- Identifiers and states of tasks/coroutines/fibers.
- Private stacks or continuation state of execution units.
- Ready, waiting, and timer queues.
- Wake-up mechanisms when I/O or events complete.
- Mapping lightweight units onto OS threads.
- Synchronization, work cancellation, timeouts, and error handling mechanisms.
- Tracking lifecycles, results, and relationships between tasks.

The runtime scheduler typically operates **in user space**. It can move tasks between OS threads per its own policy, while the OS itself still schedules those worker threads onto CPUs.

## 5. Green Threads, Fibers, Coroutines, and Tasks

These terms overlap somewhat but emphasize different aspects.

| Type | Common characteristics | Execution switching |
|---|---|---|
| **Green thread** | Lightweight thread managed by the runtime, not necessarily matching one kernel thread | Runtime scheduler switches between green threads |
| **Fiber** | User-space execution unit with private context; typically stackful | Usually switched cooperatively or via runtime APIs |
| **Coroutine** | Can suspend and resume at defined points; usually saves continuation state | Upon hitting suspend/await/yield points or per runtime mechanism |
| **Task** | Describes a job with state, result, and lifecycle; can be executed by a coroutine or thread | Scheduler decides when to run; a task might not own a dedicated thread |
| **Event/callback** | Handler function invoked when an event occurs | Event loop invokes callback when event is ready |

These describe **tendencies**, not standardized boundaries. One runtime might call a coroutine a task, a task might be implemented using a fiber, and a green thread might be implemented as a stackful coroutine.

### 5.1. Stackful and Stackless Coroutines

- **Stackful coroutine/fiber:** each unit has its own stack or equivalent stack mechanism. It can suspend at many points in the call stack and resume with saved call state.
- **Stackless coroutine:** does not keep an independent call stack in the traditional sense; the compiler/runtime transforms continuation state into a structure like a state machine or continuation. Suspension typically occurs at designated points.

Stackful can offer more flexible control-flow switching but requires memory for stacks and context-switching overhead. Stackless can reduce stack costs and suit many async workloads, though code structure and handling of suspend points depend on the runtime/compiler.

### 5.2. Coroutine Does Not Automatically Mean Parallel Execution

A coroutine can suspend and resume on the same OS thread. Multiple coroutines running on one event loop can have **concurrency in progress** without actually executing in parallel on multiple cores.

To run in parallel across multiple cores, the runtime needs multiple worker OS threads or another multicore execution mechanism. Therefore:

- **Concurrency:** multiple jobs interleaving progress over a period of time.
- **Parallelism:** multiple jobs actually running at the same instant on different processing units.

The two concepts are related but not identical.

## 6. Mapping Models Between Runtime Threads and OS Threads

A runtime can organize mapping along three general models:

### 6.1. 1:1 Model

Each logical application thread corresponds to one OS thread:

~~~mermaid
flowchart TD
    U1["Application thread A"] --> K1["OS thread A"]
    U2["Application thread B"] --> K2["OS thread B"]
    U3["Application thread C"] --> K3["OS thread C"]
    K1 --> CPU["Kernel scheduler / CPU cores"]
    K2 --> CPU
    K3 --> CPU
~~~

**Advantages:** simple model; the OS manages scheduling and preemption; threads can run in parallel across multiple cores.

**Costs:** each thread has corresponding kernel resources and state; excessive counts can consume memory and strain the scheduler. If one thread blocks, that thread stops running, though other threads can continue operating.

### 6.2. N:1 Model

Multiple user-space execution units are multiplexed by the runtime onto one OS thread:

~~~mermaid
flowchart TD
    U1["Runtime unit A"] --> R["Runtime scheduler"]
    U2["Runtime unit B"] --> R
    U3["Runtime unit C"] --> R
    R --> K["One OS thread"]
    K --> CPU["CPU"]
~~~

**Advantages:** creating and switching lightweight units can be fast; the runtime controls the schedule itself; can manage large numbers of logical jobs.

**Limitations:** units can only run on one OS thread at a time, so multiple cores are not utilized in parallel in this simple model. If a blocking operation blocks the single OS thread, all runtime units on it may stall unless the runtime has a mechanism to move to another worker.

### 6.3. M:N Model

Multiple runtime units are distributed across a pool of OS threads:

~~~mermaid
flowchart TD
    U1["Task A"] --> R["Runtime scheduler"]
    U2["Task B"] --> R
    U3["Task C"] --> R
    U4["Task D"] --> R
    R --> K1["OS worker 1"]
    R --> K2["OS worker 2"]
    R --> K3["OS worker 3"]
    K1 --> CPU["Kernel scheduler / CPU cores"]
    K2 --> CPU
    K3 --> CPU
~~~

The runtime can dispatch many lightweight units onto a pool of OS threads to reduce management overhead and utilize multiple cores. This model is more complex because it must handle blocked workers, work stealing, synchronization, affinity, thread-local state, and tasks resuming on a different worker.

### 6.4. Comparing the Three Models

| Criterion | 1:1 | N:1 | M:N |
|---|---|---|---|
| Who schedules primary units? | Kernel | Runtime | Runtime and kernel at two layers |
| One unit blocks OS thread | Only blocks that thread | Can block all units on the single OS thread | Can reduce available workers; runtime may use other workers |
| Multicore parallelism | Possible | Not in a single-OS-thread model | Possible via multiple OS workers |
| Cost to create many units | Usually higher | Usually lower | Usually lower than raw OS threads, though runtime is complex |
| State management | Kernel and runtime | Primarily runtime | Both runtime and kernel |
| Challenges | High thread count and contention | Blocking, lack of parallelism | Scheduler, synchronization, migration, and OS interaction |

Not every runtime explicitly declares itself as M:N. Some runtimes use thread pools, event loops, or hybrid models. You need to look at **which unit the kernel sees** and **which units the runtime dispatches itself**.

## 7. Two-Layer Scheduling

In models with a runtime scheduler, two schedulers can exist:

1. **Runtime scheduler** chooses which task/coroutine/fiber runs on a worker thread.
2. **Kernel scheduler** chooses which OS thread runs on a CPU core.

~~~mermaid
flowchart TD
    A["Task / coroutine / fiber"]
    A --> R["Runtime ready queue"]
    R --> W["Worker OS thread"]
    W --> K["Kernel run queue"]
    K --> C["CPU core"]
    C --> K
    K --> W
    W --> R
~~~

A task in the runtime ready queue is not guaranteed to run immediately: it needs a worker thread, and the worker thread in turn needs a CPU. Conversely, a worker OS thread might be given a CPU by the kernel when the runtime has no ready tasks, so the worker may wait for events or perform management work.

### 7.1. Cooperative Scheduling

With **cooperative scheduling**, an execution unit voluntarily yields control at points like yield, await, or when waiting on an async operation. The runtime switches to another unit when the current unit permits.

Advantages:

- Switching overhead can be low and easy to control.
- The runtime can avoid preemption between certain logic segments if the contract requires it.
- Well-suited for event loops and asynchronous I/O tasks.

Limitations:

- A long-running piece of code that does not yield can block other tasks on the same worker.
- It is hard for the runtime to enforce fairness if execution units do not cooperate.
- Requires thoughtful design of suspend/yield points.

### 7.2. Preemptive Scheduling

With **preemptive scheduling**, the scheduler can pause a running unit without requiring it to yield voluntarily. OS threads are typically scheduled by the kernel using this mechanism. Some runtimes also support preemption or task run-time limits.

Preemption improves responsiveness when one unit runs too long, but requires preserving state and careful synchronization handling. Stopping at an arbitrary point can expose race conditions if the program is not designed to be thread-safe.

### 7.3. Work Stealing and Load Balancing

Runtimes with multiple workers may use **work stealing**: idle workers take tasks from another worker's queue. This mechanism helps distribute work when one group of tasks spawns many branches or load is uneven.

Work stealing can improve utilization, yet still incurs queue synchronization overhead, data movement, cache locality effects, and decisions about where tasks resume. It does not guarantee every task is distributed perfectly.

## 8. Blocking, Non-Blocking, and Asynchronous Execution

### 8.1. Blocking Operation

A **blocking** operation holds the calling thread in a waiting state until the operation finishes or is cancelled. If it is an OS thread, the kernel can block the thread. If it is a runtime task running synchronously on a worker, the worker thread can be held during the wait.

~~~text
worker:
    result = read_from_network_blocking()
    process(result)
~~~

While `read_from_network_blocking()` has not completed, the worker cannot run other tasks. With many workers and few requests, this may be acceptable; if the number of waiting tasks is large, the worker pool can be exhausted.

### 8.2. Non-Blocking and Asynchronous Operations

With **non-blocking** operations, the call does not hold the thread waiting for the entire I/O duration. It can return a "not ready" status immediately; the application/runtime receives an event when it can proceed.

With the **asynchronous** model, the program registers the operation and continues other work. When I/O completes, the runtime wakes the task or invokes the corresponding continuation.

~~~mermaid
sequenceDiagram
    participant T as Task A
    participant R as Runtime
    participant IO as OS / I/O subsystem
    participant W as Worker thread
    T->>R: Request async I/O
    R->>IO: Register operation
    R->>W: Worker runs another task
    IO-->>R: Completion event
    R->>R: Put Task A into ready queue
    R->>W: Worker resumes Task A
~~~

The diagram depicts a typical event-driven model. APIs and completion mechanisms differ across operating systems; some runtimes use completion ports, readiness notifications, callbacks, or equivalent mechanisms.

### 8.3. Async Is Not Necessarily Parallel

A single-threaded event loop can manage thousands of I/O-bound tasks. They interleave progress and wait on events together, yet only one task runs on the thread at a time. To run parallel CPU-bound computation, work must be placed onto multiple worker threads/processes or a suitable parallel mechanism.

**Asynchronous** describes how waiting time is handled and work is resumed; **parallel** describes simultaneous execution across multiple processing units. The two concepts are not synonymous.

## 9. Stack, Heap, and State of Runtime Units

### 9.1. OS Threads and Private Stacks

OS threads typically have private stacks to store call frames, local variables, return addresses, and thread-support data. Stacks are allocated according to OS/runtime policy; size and allocation vary by platform.

A thread has a private stack yet still shares the heap and global data with other threads in the same process. This facilitates fast communication, yet also requires synchronization.

### 9.2. Runtime Tasks Do Not Necessarily Have Private Stacks

A task may:

- Have a private stack (e.g., certain stackful fibers/green threads).
- Store a continuation or state machine instead of an independent stack.
- Use the worker's stack while running and save state when suspending.
- Merely represent a small callback without a private stack.

Thus, the number of tasks can exceed the number of OS thread stacks. However, tasks still need memory to store state, closures, input data, results, and associated objects.

### 9.3. Thread-Local Storage and Task-Local Context

**Thread-local storage (TLS)** binds state to an OS thread. If the runtime moves a task from one worker thread to another, the TLS value observed by the task can change. Therefore TLS is not automatically **task-local state**.

Some runtimes provide **task-local/context-local storage** so state travels with a task as it suspends/resumes or switches workers. These two mechanisms address different scopes:

| Mechanism | Bound to | Example |
|---|---|---|
| **Global/process-wide** | Entire process or module | Shared immutable configuration |
| **Thread-local** | OS thread | Worker-private buffer or state |
| **Task-local/context-local** | Task or execution context | Trace ID, request context, transaction info |
| **Local variable/continuation state** | Specific invocation or frame | Temporary value inside a coroutine |

Do not store request identity, transaction context, or user information in TLS if a task can switch threads, unless the runtime guarantees worker affinity or has an explicit context-propagation mechanism.

## 10. Synchronization and Data Sharing Between Threads

### 10.1. Why Is Synchronization Needed?

When multiple threads access the same data region, the result depends on read/write ordering if there are no synchronization rules. Example:

~~~text
shared_counter = 0

Thread A: shared_counter = shared_counter + 1
Thread B: shared_counter = shared_counter + 1
~~~

Each increment may involve reading, computing, and writing. If two threads read the same old value before writing, one update can be lost. This is a **race condition**.

### 10.2. Common Synchronization Tools

| Mechanism | Purpose | Points to note |
|---|---|---|
| **Mutex/lock** | Protects a critical section, letting one thread enter at a time per lock contract | Can block and cause contention/deadlock |
| **Semaphore** | Limits how many units can access a resource or signals | Must manage permit counts properly |
| **Condition variable** | Lets threads wait for a condition and be woken when it changes | Always check condition in a loop under appropriate lock |
| **Atomic operation** | Performs atomic update or read/write with defined memory ordering | Atomics do not automatically protect a multi-field data structure |
| **Channel/queue** | Passes messages or jobs between units | May have backpressure, capacity limits, and closing policies |
| **Read-write lock** | Allows multiple readers or one writer per rules | Can cause starvation depending on policy |

Synchronization not only protects values but also establishes **happens-before/memory visibility** relationships under the memory model. A thread writing data and signaling another thread must use a mechanism that ensures the receiver sees the data properly published.

### 10.3. Runtime-Managed Tasks Can Also Have Races

Even when tasks run on a single OS thread at a time, multiple tasks can interleave and access shared data concurrently. One task can suspend at an await point while another task modifies shared state. Thus, "having only one OS thread" does not mean logic is automatically race-free.

Conversely, some synchronization primitives designed for OS threads are unsuitable if held across a coroutine suspension point: a task holding a lock may yield the worker, while another task running on the same worker waits for that lock, exhausting workers or deadlocking. Synchronization primitives compatible with the runtime model must be used.

## 11. Cancellation, Timeouts, and Errors of Execution Units

An execution unit can complete, fail, or be asked to stop:

- **Completion:** work finishes normally and produces a result.
- **Failure:** errors are propagated via exceptions, error results, or failed states.
- **Cancellation:** the owner requests the job to stop via runtime mechanisms.
- **Timeout:** wait deadline expires, leading to cancellation or returning a timeout result per policy.

Cancellation typically requires **cooperative cancellation**: the task checks a stop signal at safe points and releases resources. Forcibly terminating a thread at an arbitrary point can leave shared data half-updated, locks unreleased, or resources uncleaned.

~~~text
Task:
    acquire resource
    while work remains:
        if cancellation_requested:
            cleanup resource
            return cancelled
        process next item
    cleanup resource
    return success
~~~

This is pseudocode. How cancellation is propagated and cleanup guaranteed depends on the runtime. Cancelling a task also does not automatically cancel every external operation already dispatched; for example, a network request may already be processed by the server even if the client stops waiting.

If a parent task spawns child tasks, the runtime may use **structured concurrency**: child task ownership scope and lifecycle are tied to the parent task, helping wait for completion or cancel as a group. Not every runtime supports this model.

## 12. Costs and Trade-offs of Execution Units

### 12.1. OS Thread Costs

OS threads require kernel resources, stacks, scheduling metadata, and context-switch operations. Creating too many threads can:

- Increase memory usage due to stacks and metadata.
- Increase runnable thread count, forcing the scheduler to manage more work.
- Increase context switches and cache/TLB contention.
- Increase lock contention, memory bandwidth pressure, or I/O queueing.
- Cause oversubscription when CPU-bound workers exceed available cores.

### 12.2. Runtime Task/Coroutine/Fiber Costs

Lightweight units generally reduce creation and switching costs compared to OS threads, yet still carry costs:

- Allocating and managing state/continuation/stack.
- Runtime scheduler, queues, and synchronization.
- Registering, receiving, and handling I/O events.
- Moving tasks across workers and locality impacts.
- More complex debugging, tracing, and stack inspection in some models.

A runtime can manage huge numbers of tasks yet remains bounded by CPU, memory, file descriptors, sockets, and other resources. **A large task count does not create additional processing capacity on its own.**

### 12.3. General Comparison

| Criterion | OS thread | Runtime-managed unit |
|---|---|---|
| Kernel-visible unit | Yes | Possibly not |
| Who schedules directly | Kernel | Runtime, then kernel schedules workers |
| Private resources | Kernel state and OS stack | Task state, continuation, or stack by type |
| Blocking I/O | Can block the thread | Can yield task if using async APIs; blocking calls can still tie up a worker |
| Parallelism | Multiple threads can run across multiple cores | Needs multiple worker OS threads or parallel mechanisms |
| High counts | Can be resource-heavy | Usually lighter, though still bounded |
| Observability/debugging | OS tools recognize threads | May need runtime tools to inspect tasks/coroutines |

There is no single best choice for all workloads. The right model depends on the CPU-bound/I/O-bound ratio, latency requirements, libraries used, async support, and isolation requirements.

## 13. Practical Example: A Service Handling Many Connections

Suppose a service accepts many network connections. Each connection may send requests, wait for data, process, and return results.

### 13.1. Thread-Per-Connection Model

Each connection is bound to an OS thread. When the connection waits on I/O, the thread can block. The model is easy to reason about and leverages OS scheduling, yet if the connection count is very high, thread counts and stack resources can grow substantially.

~~~mermaid
flowchart TD
    R1["Connection 1"] --> T1["OS thread 1"]
    R2["Connection 2"] --> T2["OS thread 2"]
    R3["Connection 3"] --> T3["OS thread 3"]
    R4["Connection N"] --> TN["OS thread N"]
    T1 --> CPU["Kernel scheduler / CPU"]
    T2 --> CPU
    T3 --> CPU
    TN --> CPU
~~~

### 13.2. Event Loop and Task Model

An event loop or runtime scheduler can manage many connections/tasks on a smaller pool of workers. When a task waits on async I/O, it suspends; the runtime continues other tasks and wakes the old task when an event arrives.

~~~mermaid
flowchart TD
    R["Many connections / requests"] --> Q["Runtime task queue"]
    Q --> S["Event loop / runtime scheduler"]
    S --> W1["Worker OS thread 1"]
    S --> W2["Worker OS thread 2"]
    S --> W3["Worker OS thread 3"]
    IO["I/O completion"] --> S
    W1 --> CPU["Kernel scheduler / CPU"]
    W2 --> CPU
    W3 --> CPU
~~~

This model can reduce the number of OS threads needed for I/O-bound workloads. However, a task performing long CPU computation without yielding can occupy a worker and slow down other tasks; CPU-bound work often needs its own pool or parallel mechanism.

### 13.3. Neither Model Is Always Faster

Thread-per-connection can fit when connection counts are moderate, synchronous code is simpler, and OS threads are inexpensive enough in the deployment environment. Event loops can fit when there are very many I/O-waiting connections and the runtime/libraries support async well. If the workload is primarily compute-heavy, what matters is distributing work across an appropriate number of cores and avoiding contention, regardless of whether units are called tasks or threads.

## 14. Measurement and Diagnosis

When an application is slow or unresponsive, you need to determine whether the bottleneck lies in OS threads, the runtime scheduler, blocking, or CPU work.

| Symptom | Possible cause | What to observe |
|---|---|---|
| OS thread count climbs very high | Thread-per-request, unbounded pool, thread leak | Thread count, stack memory, worker lifecycle |
| Low CPU yet requests wait long | I/O, locks, unnotified events, or blocked worker pool | I/O latency, waiting state, queue depth |
| High CPU and flat throughput | Oversubscription, contention, busy loop | Run queue, CPU profile, context switches, lock profile |
| One worker busy, others idle | Poor task distribution, long tasks, or affinity | Worker utilization, queue per worker, work stealing |
| Task hangs after await | Event never completes, continuation not scheduled | Async trace, cancellation, event registration |
| Wrong data when many tasks run | Race, missing synchronization, unpropagated context | Shared state, locks/atomics, task-local context |
| Hard-to-read stack traces | Coroutine/fiber suspends across frames or switches workers | Runtime-aware debugger, async trace |

### 14.1. Useful Metrics

- **OS thread count:** number of threads managed by the kernel.
- **Runnable/blocked thread count:** how many threads are ready or waiting.
- **Runtime task count:** number of tasks running, ready, waiting, or completed.
- **Worker utilization:** utilization level of each worker thread.
- **Queue depth and wait time:** number of queued jobs and time spent waiting.
- **Context switches:** number of context switches at the kernel layer.
- **Task switches/suspensions:** number of suspend/resume or task switches at the runtime layer if provided by tools.
- **Throughput and p95/p99 latency:** completed work rate and request latency.

You cannot draw conclusions from a single metric alone. For example, a high task count may be normal if most are waiting on I/O; however, a long ready queue and 100% worker utilization can indicate the runtime lacks processing capacity.

### 14.2. Diagnostic Questions

1. **Which unit is waiting?** Is an OS thread blocked or is a runtime task waiting?
2. **Who is scheduling?** Kernel scheduler, event loop, or runtime worker pool?
3. **Are workers occupied by blocking operations or overly long CPU-bound work?**
4. **Is shared data causing lock contention or races?**
5. **Does the number of execution units match the CPU, memory, and workload?**

## 15. Choosing an Appropriate Execution Model

| Workload type | Organizational direction to consider | Reason |
|---|---|---|
| CPU-bound computation, parallelizable | Pool of OS worker threads or runtime tasks across multiple workers | Utilize multiple cores and control parallelism level |
| Many long-waiting I/O operations | Event loop, async tasks, or runtime-managed units | Avoid holding an OS thread for the entire wait time |
| Few, long-lived background jobs | Dedicated OS threads or a small worker pool | Easy to isolate and monitor |
| Independent tasks needing strong isolation | Multiple processes | Separate address spaces and privileges; faults isolated better |
| Small, short jobs created in huge numbers | Tasks/coroutines/fibers if runtime fits | Reduce cost of creating an OS thread per job |
| Embedded/RTOS systems | Tasks per the RTOS scheduler model | May need deterministic priorities, deadlines, and resources |

These are guidelines, not a formula for picking worker counts. You must also check whether libraries make blocking calls, multithread safety levels, deadline requirements, cancellation capability, and observability on failure.

### 15.1. Avoiding Problematic Choices

- Do not spawn a new OS thread for every tiny operation when a pool or task fits better.
- Do not run long CPU-bound work on a single-threaded event loop without offloading to an appropriate worker.
- Do not assume every I/O API is non-blocking just because it is called from a coroutine.
- Do not hold a mutex across a suspend point if the primitive and runtime model do not support it.
- Do not store request context in TLS when a task may resume on a different thread.
- Do not set worker counts too high or too low without measuring the workload.

## 16. Common Confusions

| Confusion | Accurate understanding |
|---|---|
| "Task, thread, and process are the same." | Process manages resources; OS thread is the kernel-scheduled flow; task is a work unit depending on OS/runtime. |
| "Every coroutine is an OS thread." | A coroutine is typically a unit that can suspend/resume and may run on a pool of OS threads. |
| "Async means running in parallel." | Async manages waiting time; parallelism requires multiple processing units actually running at once. |
| "One blocked thread blocks the entire process." | The OS thread is blocked; other threads in the process can continue unless they depend on it. |
| "Green threads are always faster than OS threads." | Performance depends on workload, scheduler, blocking, memory, and runtime overhead. |
| "With only one OS thread, races are impossible." | Tasks can interleave at suspend points and access shared state concurrently. |
| "TLS is private data of a task." | TLS binds to the OS thread; task-local context is a separate mechanism. |
| "More tasks always increase throughput." | Ready tasks can contend for workers, CPU, locks, and other resources. |
| "The runtime scheduler replaces the kernel scheduler." | With worker OS threads, both layers coexist and have different responsibilities. |
| "Cancelling a task can safely stop at any instruction." | Cancellation usually needs cooperation at safe points and resource cleanup. |

## 17. Summary: Who Manages Which Unit?

~~~mermaid
flowchart TD
    A["Application / runtime"] --> B["Task, coroutine, fiber, or green thread"]
    B --> C["Runtime scheduler"]
    C --> D["OS worker thread"]
    D --> E["Kernel scheduler"]
    E --> F["CPU core"]
    F --> G["Execute machine instructions"]
    H["OS process: address space and resources"] --- D
    H --- C
~~~

In a simple 1:1 model, the runtime scheduler layer may not exist: one application thread corresponds to one OS thread. In N:1 or M:N models, the runtime manages additional lightweight units and distributes them onto one or more workers. Some systems also combine event loops, callbacks, and thread pools.

To properly understand any software's runtime, identify **the logical unit the application creates**, **the unit the kernel schedules**, **how the two layers map to each other**, and **what happens when a unit waits or is cancelled**. Once these boundaries are clear, you can explain concurrency, parallelism, thread overhead, blocking, synchronization, and performance without depending on a specific programming language.

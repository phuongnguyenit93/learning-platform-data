# Preemptive Scheduling and Cooperative Scheduling

A computer can have many processes, threads, or tasks competing for the CPU at the same time. The scheduler decides which execution unit runs, for how long, and when CPU control is transferred to another unit. Two fundamental ways of organizing this are **preemptive scheduling** and **cooperative scheduling**.

With preemptive scheduling, the scheduler can pause the running unit and allocate the CPU to another unit according to system policy. With cooperative scheduling, the running unit generally must actively yield control at an appropriate point. These two models affect responsiveness, fairness, context-switch overhead, fault isolation, and how tasks are designed.

This lesson belongs to the **Scheduling** chapter of **RUNTIME_FUNDAMENTALS**: understanding the runtime of programs and software in general, independent of any specific programming language. We examine both OS-level scheduling and schedulers managed by a runtime or host, without assuming every environment uses the same schedulable unit or algorithm.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain preemptive scheduling and cooperative scheduling, along with the CPU handoff conditions of each model.
2. Distinguish between the scheduler, dispatcher, execution unit, and states of a scheduled unit.
3. Describe the roles of timer interrupts, time slices, yield, blocking, and safe points.
4. Compare the two models across responsiveness, fairness, throughput, latency, and context-switch overhead.
5. Recognize starvation, priority inversion, convoy effects, and the impact of blocking tasks.
6. Explain how runtimes, event loops, worker pools, and the operating system coordinate scheduling.
7. Choose a suitable model or hybrid approach based on workload type and system requirements.
8. Analyze execution timelines and propose ways to test fairness, progress, and latency.

## 1. Why Is Scheduling Necessary?

A CPU or a single CPU core can execute only one instruction stream at a time. Meanwhile, a system typically has many units of work that need to make progress: background processes, UI updates, network handling, compute tasks, loggers, system services, or runtime workers.

**Scheduling** is deciding which execution unit is granted processing resources next. In this lesson, the focus is CPU scheduling. Some systems also schedule I/O, GPUs, distributed tasks, or other resources under separate rules.

### 1.1. Which Unit Is Scheduled?

Depending on the system layer, the schedulable unit can be:

- **Process:** a process managed by the operating system.
- **Kernel thread:** an execution thread that the kernel can select to run on a CPU.
- **User-level thread / fiber:** a thread unit managed by a runtime or library.
- **Coroutine / task:** a unit of work that can suspend and resume via a runtime mechanism.
- **Event handler:** a callback chosen by an event loop to execute.
- **Job:** a larger unit of work that may be split into multiple tasks or steps.

Do not assume an application task always corresponds to one kernel thread. A runtime can run many tasks on one thread, distribute tasks across a worker pool, or combine multiple models.

### 1.2. Scheduler and Dispatcher

Two roles are commonly distinguished:

- **Scheduler:** picks the next execution unit based on state and policy.
- **Dispatcher:** carries out the transfer of execution control, such as restoring CPU state, switching address contexts, and transferring control to the selected unit.

In a small system, both roles may live inside the same component. In an operating system, the selection logic and context-switching machinery may span multiple layers.

### 1.3. Goals of a Scheduling Policy

A scheduler may need to balance several goals:

| Goal | Meaning |
| --- | --- |
| Responsiveness | Interactive work receives responses quickly enough. |
| Fairness | Eligible units receive CPU opportunities according to a fair policy. |
| Throughput | Completing many units of work within a given period. |
| Latency | Reducing wait time or time from request to response. |
| Predictability | Execution duration and response timing can be predicted. |
| Utilization | Avoiding leaving CPUs idle while work is ready. |
| Isolation | One task cannot monopolize the CPU indefinitely and stall everything else. |
| Energy efficiency | Reducing unnecessary state transitions, wake-ups, and power consumption. |

No single algorithm optimizes all goals at once. Interactive, batch, server, and real-time systems have different priorities.

## 2. What Is Preemptive Scheduling?

**Preemptive scheduling** allows the scheduler to pause a running unit and assign the CPU to another unit before the current unit voluntarily finishes or yields control.

In common operating systems, preemption can be triggered by a timer interrupt, an event waking a higher-priority task, a state change, or another scheduling condition. A runtime can also support task-level preemption using timers, safe points, or dedicated mechanisms.

### 2.1. Time Slice and Timer Interrupt

Some schedulers grant a running unit an interval called a **time slice** or **quantum**. When the quantum expires, the system can re-evaluate its selection and switch the CPU to another unit.

```mermaid
sequenceDiagram
    participant CPU as CPU
    participant A as Unit A
    participant S as Scheduler
    participant B as Unit B
    S->>CPU: Select A
    CPU->>A: A starts running
    Note over A: A uses CPU
    CPU-->>S: Timer / scheduling event
    S->>A: Pause and save state
    S->>CPU: Select B
    CPU->>B: B resumes running
```

The diagram illustrates a preemption event. Timer interrupts do not necessarily occur at exact, absolute quantum boundaries; the exact timing of a context switch depends on the timer, resolution, kernel state, priorities, and system policy.

### 2.2. Characteristics

- A running unit does not need to voluntarily yield the CPU in order to be paused.
- The scheduler can react to newly ready or higher-priority tasks.
- A CPU-bound unit can be interrupted so other units can make progress.
- The system can apply time slices, priorities, deadlines, or other policies.
- Pausing typically requires saving state for later resumption.

### 2.3. Benefits

**Responsiveness:** interactive or high-priority tasks can be granted CPU time even when another task is running for a long time.

**CPU time isolation:** a task cannot hold the CPU indefinitely simply by omitting yield calls, provided the scheduling layer can preempt it.

**Suited for mixed loads:** the system can concurrently run compute, I/O, and interactive work without forcing every component to manually design yield points.

**Support for priorities and deadlines:** the scheduler can switch the CPU to higher-priority or earlier-deadline units according to policy.

### 2.4. Costs and Limitations

- **Context switches:** saving/restoring state and transferring control incurs overhead.
- **Cache disruption:** switching between units can reduce cache locality.
- **Complex synchronization:** a task can be paused mid-way through updating shared state.
- **Less predictable timing:** preemption timing can depend on load and system events.
- **Priority inversion:** a high-priority task may end up waiting on a resource held by a low-priority task.
- **No absolute deadline guarantee:** preemption aids responsiveness, but does not inherently create real-time guarantees without proper analysis and policies.

Preemption at the kernel thread level also does not mean every piece of application code can be stopped at any arbitrary bytecode or instruction safely with respect to logical state. The system still relies on synchronization rules, CPU state, and runtime safety mechanisms.

## 3. What Is Cooperative Scheduling?

**Cooperative scheduling** is a model in which the running unit typically keeps the CPU until it actively yields control, finishes, waits on an event, or reaches a handoff point defined by the runtime.

Common ways of yielding control:
- Calling a yield operation or equivalent.
- Waiting for an asynchronous task to complete.
- Waiting on I/O using a non-blocking model.
- Finishing a callback or a processing step.
- Reaching a point where the scheduler regains control and picks the next unit.

### 3.1. Voluntary Yield

A task can process part of its work and then yield to other tasks:

```text
task A:
    process a chunk of data
    yield()
    resume the rest when scheduled again
```

Yield is a hint or handoff operation governed by the runtime's contract. Calling yield does not necessarily guarantee that another specific task will run immediately; the scheduler decides which unit runs next.

### 3.2. Control Flow of a Cooperative Scheduler

```mermaid
flowchart TD
    A["Scheduler picks task A"] --> B["Task A runs"]
    B --> C{"Did A yield, block, or finish?"}
    C -->|Not yet| B
    C -->|Yes| D["Scheduler regains dispatch control"]
    D --> E{"Any ready tasks left?"}
    E -->|Yes| F["Pick next task"]
    E -->|No| G["Wait for event / I/O / timer"]
    F --> B
```

In a simple cooperative model, if task A never yields, blocks, or exits, other tasks may never get a chance to run on that same scheduler thread.

### 3.3. Benefits

- **Explicit handoff points:** tasks choose sensible moments to yield control.
- **Fewer context switches in some workloads:** the runtime can keep dispatch within the same thread and switch tasks at well-defined boundaries.
- **Easy task state management:** each task can suspend cleanly at I/O or result-wait points.
- **Fewer races on the same event loop:** if callbacks do not run concurrently on the same loop thread, a non-yielding segment can run to completion without another task interleaving on that thread.
- **Potentially lighter than native threads:** many tasks can share a small number of worker threads if the runtime supports it.

### 3.4. Limitations and Risks

- **Uncooperative tasks can block everything:** a CPU-bound loop or long blocking operation starves other tasks.
- **Fairness depends on tasks:** the scheduler struggles to reclaim control if a task never reaches a yield or block point.
- **Yield points require careful design:** yielding too rarely hurts responsiveness; yielding too often increases scheduling overhead.
- **Blocking calls are dangerous:** a synchronous I/O call can stall the event loop thread for a long time.
- **Single-task bugs have wide blast radius:** a hung task on the event loop can stall many other callbacks.
- **Not automatically safe across multiple workers:** if cooperative tasks run across multiple threads, shared data still requires synchronization.

## 4. Direct Comparison of the Two Models

| Criterion | Preemptive | Cooperative |
| --- | --- | --- |
| Who initiates CPU release? | The scheduler/system can pause the running unit. | The running unit actively yields, blocks, or finishes per contract. |
| Non-yielding CPU-bound task | Can still be preempted by a preemptive layer. | Can starve other tasks on the same scheduler thread. |
| Handoff points | Can arise from timers, interrupts, or scheduling events. | Typically at yield, wait, or completion points. |
| Responsiveness | Can be better with appropriate policies and priorities. | Depends on tasks yielding in a timely manner. |
| Overhead | Can involve more context switches and synchronization cost. | Can lower cost in lightweight runtimes, though task switching still has overhead. |
| Predictability | Affected by preemption and system load. | Yield points are clearer, though non-yielding tasks can cause stalls. |
| Synchronization | Must protect state that can interleave at many points. | Can be simpler within a single-threaded event loop; still needs synchronization across threads/workers. |
| Task isolation | The scheduler can reclaim the CPU from a hogging task. | Tasks must adhere to cooperative rules. |
| Common use cases | Multitasking kernel threads, preemptive schedulers. | Event loops, cooperative fiber/task schedulers, simple embedded systems. |

These two models are not mutually exclusive system categories. A runtime can run cooperative tasks on worker threads managed by a preemptive OS scheduler.

## 5. Context Switches and Handoff Costs

A **context switch** is the process of switching the CPU from one execution unit to another. The necessary state of the outgoing unit is saved, and the state of the incoming unit is restored.

Depending on the switching level, state may include:
- Program counter or instruction pointer.
- CPU registers and control status.
- Stack pointer.
- SIMD/FPU state if needed.
- Address space or memory protection info.
- Scheduler and accounting state.
- Runtime metadata when switching between user-level tasks.

### 5.1. Context Switches at Different Layers

| Switch Type | Characteristics |
| --- | --- |
| Kernel thread switch | The OS switches the CPU between kernel-managed threads. |
| User-level task switch | The runtime switches between tasks/fibers/coroutines, potentially staying on the same kernel thread. |
| Process switch | May require switching address spaces and additional process state. |
| Event-loop callback transition | May simply invoke the next callback on the same call stack or from a queue; not necessarily a full CPU context switch. |

Do not call every callback turn change a kernel context switch. The cost and saved state depend on the execution layer.

### 5.2. Preemptive vs. Cooperative Switches

With preemption, the system may have to save state at a time not chosen by the task. With a cooperative switch, the runtime usually switches at a known point, which can simplify state saving and maintaining certain invariants.

However, cooperative switches are not free: the runtime still needs to save the resumption point, stack/task state, update queues, and restore the next task.

### 5.3. Quantum Too Long or Too Short

- A quantum that is too long can force interactive tasks to wait a long time before getting the CPU.
- A quantum that is too short can cause frequent context switches, increasing overhead and hurting cache locality.
- An appropriate quantum depends on workload, core count, priorities, latency targets, and scheduler policy.
- Some schedulers do not use a simple fixed quantum, relying instead on fairness, deadlines, or dynamic priority levels.

## 6. States of a Scheduled Unit

An execution unit typically transitions through these states:

| State | Meaning |
| --- | --- |
| New / Created | Created but not yet ready to run. |
| Ready / Runnable | Able to run, waiting for a CPU. |
| Running | Currently assigned a CPU. |
| Blocked / Waiting | Waiting on I/O, a lock, an event, or a condition. |
| Suspended | Paused by request or policy. |
| Completed / Terminated | Finished or exited. |

### 6.1. State Diagram

```mermaid
stateDiagram-v2
    [*] --> New
    New --> Ready: enqueued
    Ready --> Running: scheduler selects
    Running --> Ready: preempt or yield
    Running --> Waiting: wait on I/O / event / lock
    Waiting --> Ready: condition complete
    Running --> Completed: finished
    Waiting --> Suspended: suspended
    Suspended --> Ready: resume
    Completed --> [*]
```

Preemption typically produces a Running → Ready transition. Cooperative yield can produce a similar transition. When a unit waits for I/O, it usually moves to Waiting; once the event completes, it returns to Ready. Exact state names and transition edges vary by system.

### 6.2. Ready vs. Waiting

- Ready: the unit can run immediately if given a CPU.
- Waiting: the unit cannot run yet because it is waiting for a condition or resource.

A CPU scheduler normally chooses from the runnable/ready set. If no unit is ready, the CPU may go idle or run an idle/kernel unit. A task waiting on I/O should not be mistaken for a task being starved by the scheduler.

## 7. Blocking, Yielding, and Asynchronous Waiting

These three behaviors are related but distinct.

### 7.1. Blocking

A **blocking** operation prevents the calling unit from continuing until a condition finishes. With a native thread, the thread may move to Waiting and the scheduler assigns the CPU to another thread. However, if a blocking call runs on an event loop's sole thread, the entire loop can stall.

### 7.2. Yield

Yield is voluntarily giving up scheduling control. The task typically remains runnable and can be picked again later. Yielding does not necessarily wait on a specific I/O event.

### 7.3. Asynchronous Wait

With an asynchronous wait, a task registers a continuation for when an event completes and then yields the worker so it can do other work. When I/O or a timer finishes, the runtime places the continuation back into the runnable queue.

```mermaid
sequenceDiagram
    participant T as Task
    participant R as Runtime
    participant I as I/O subsystem
    participant W as Worker
    T->>R: Request async I/O
    R->>I: Register operation
    R-->>W: Return worker to pool
    Note over W: Worker runs other tasks
    I-->>R: Completion event
    R->>W: Enqueue continuation
    W->>T: Resume task
```

This mechanism can allow many I/O-bound tasks to share fewer threads. However, if a callback or continuation performs long CPU work without yielding, the worker can still be tied up for a long time.

### 7.4. Blocking on an Event Loop

A single-threaded event loop typically runs callbacks sequentially. If one callback invokes a long blocking operation, other callbacks are not processed on that loop during that interval.

Ways to reduce risk:
- Use async I/O APIs when appropriate.
- Offload CPU-bound work to a worker pool.
- Split work into chunks and yield between chunks.
- Configure timeouts and cancellation.
- Avoid holding locks or resources during long waits if unnecessary.

## 8. Fairness, Starvation, and Priority Inversion

### 8.1. Fairness

**Fairness** is the degree to which eligible units share CPU time according to policy. Fairness does not necessarily mean every unit receives equal CPU time. A scheduler can balance by weights, priorities, deadlines, or quotas.

In a cooperative scheduler, fairness depends on tasks yielding appropriately. A non-yielding task can monopolize a worker. In a preemptive scheduler, the scheduler can reclaim the CPU, though continuous high-priority work can still starve low-priority units.

### 8.2. Starvation

**Starvation** occurs when an eligible unit continually fails to get required resources while other units make progress.

Causes:
- Overly high priorities on other task groups.
- A cooperative task refusing to yield.
- Unfair queueing.
- Older tasks being continually bypassed by new work.
- Locks or resources repeatedly granted to other contenders.

Mitigations:
- Aging: boosting priority as wait time grows.
- Fair queues or weighted scheduling.
- Limiting quotas for task groups.
- Yielding/chunking in cooperative tasks.
- Backpressure to prevent new work from drowning out older work.

### 8.3. Priority Inversion

**Priority inversion** occurs when a high-priority task is blocked on a resource held by a low-priority task, while a medium-priority task can keep running and deny the low-priority task any chance to release the resource.

```mermaid
flowchart TD
    L["Low task: holds mutex"] --> H["High task: waits on mutex"]
    M["Medium task: runnable"] --> M2["Runs, delaying low task"]
    H --> W["High task is delayed"]
```

Some systems use:
- **Priority inheritance:** temporarily elevating the priority of the lock owner so it can run and release the lock.
- **Priority ceiling:** assigning a ceiling priority rule to a resource.
- Shortening lock-hold durations.
- Avoiding I/O waits or long callbacks while holding locks.
- Designing clear ownership to limit contention.

Preemption does not automatically solve priority inversion; it can make the problem more pronounced if priority and synchronization policies are misaligned.

## 9. Cooperative Schedulers and Event Loops

An **event loop** typically runs a loop pulling events from a queue and invoking their corresponding handlers. Handlers run until completion or until yielding via the runtime's mechanism.

### 9.1. The Event Loop

```text
while runtime_is_active:
    event = wait_for_next_event()
    handler = find_handler(event)
    run(handler)
```

In a single-threaded event loop, a handler typically cannot be interleaved by another handler during synchronous execution if the runtime only dispatches the next handler after the current one returns. However, a handler might call reentrant APIs, trigger nested callbacks, or execute on another worker; you must understand the exact execution contract.

### 9.2. Cooperative Task Scheduler

A cooperative scheduler can manage a task queue by:
- Selecting a runnable task.
- Running the task until a yield, await, block, or completion point.
- Saving the continuation/state.
- Placing the task onto the appropriate wait or runnable queue.
- Selecting the next task.

Many coroutine/task runtimes operate this way at the task level, even though the underlying worker threads are preemptively scheduled by the OS.

### 9.3. CPU-Bound Tasks on an Event Loop

If a handler runs a long loop without yielding:
- The event loop fails to process other callbacks.
- Timers can be delayed.
- Completed I/O continuations wait to be dispatched.
- Queue latency rises.
- Users may observe an unresponsive UI or service.

The usual fix is to split into chunks, move computation to a worker pool, or use a runtime capable of preempting tasks by design. Never run long CPU work on a single-threaded event loop without measuring its impact.

## 10. OS-Level Preemption and Runtime-Level Cooperative Scheduling

A system can combine two layers:

- The operating system schedules kernel threads preemptively.
- The runtime runs multiple cooperative tasks on each kernel thread.
- A worker pool distributes runnable tasks across the threads.
- When a task awaits I/O, it yields the worker; on completion, its continuation returns to the queue.
- The OS can still preempt worker threads as needed.

```mermaid
flowchart TB
    A["Application creates many tasks"] --> R["Runtime task scheduler"]
    R --> Q["Runnable queue"]
    Q --> W1["Worker thread 1"]
    Q --> W2["Worker thread 2"]
    W1 --> OS["OS preemptive scheduler"]
    W2 --> OS
    OS --> C["CPU cores"]
    W1 -->|await/yield| Q
    W2 -->|await/yield| Q
```

This diagram shows that cooperative task scheduling does not mean the whole system is cooperative. A runtime can use cooperative tasks at the upper layer while relying on OS preemption for threads underneath.

### 10.1. The M:N Model

A runtime can map M user tasks onto N kernel threads. M is larger than N in many workloads, avoiding the overhead of creating excessive kernel threads. The runtime decides which task runs on which worker; the OS decides which worker thread runs on which CPU.

If a task runs on a worker and fails to yield, it can tie up that worker. If all workers are occupied by uncooperative tasks, other tasks still stall even as the OS preempts the worker threads across cores.

### 10.2. Common Variants

| Model | Organization | Points to Note |
| --- | --- | --- |
| 1:1 | Each application thread maps to one kernel thread. | The OS manages every thread; context switches can be heavier than lightweight tasks. |
| M:N | Many user tasks/threads run on a pool of kernel threads. | The runtime needs a scheduler, queues, and proper blocking handling. |
| Single-threaded event loop | One thread dispatches many handlers/tasks. | Long or blocking handlers can stall the loop. |
| Thread pool | A group of workers processes tasks from a queue. | Requires queue bounds, coordination, and handling of blocking tasks. |
| Hybrid | Combines event loops, worker pools, and native threads. | Requires clear understanding of scheduler boundaries and ownership. |

## 11. Scheduling by Priority, Deadline, and Work Type

Preemptive and cooperative describe how execution control changes hands; they are not the sole ordering algorithms. Schedulers can also use priority, deadlines, quotas, fairness, or workload traits.

### 11.1. Priority Scheduling

Each unit is assigned a priority level. The scheduler can choose higher-priority units first. If preemption is allowed, a newly ready high-priority unit can pause the currently running unit.

Risks:
- Low-priority tasks may suffer starvation.
- Priority inversion over mutexes.
- Misconfigured priorities allowing unimportant work to hog the CPU.
- Too many high-priority tasks inflating latency for everything else.

### 11.2. Round-Robin

Round-robin grants quanta to queued units in circular order. It can provide simple fairness among units in the same group, but does not guarantee deadlines or latency for every workload.

### 11.3. Deadline Scheduling

A scheduler can prioritize units with nearby deadlines or follow real-time policies. Distinguish between:
- **Deadline:** desired or mandatory completion time.
- **Period:** recurrence interval for periodic work.
- **Execution budget:** maximum/estimated CPU budget.
- **Response time:** time from request arrival to response.

Merely picking the earliest-deadline task does not guarantee every deadline will be met; capacity, resources, blocking, and overhead must all be analyzed.

### 11.4. CPU-Bound and I/O-Bound

| Work Type | Characteristics | Common Organizational Approaches |
| --- | --- | --- |
| CPU-bound | Continuously needs the CPU for computation. | Chunking, worker pools, preemption, or quota limits. |
| I/O-bound | Frequently waits on networks, disks, devices, or services. | Async waits, event loops, lightweight tasks, or appropriately sized thread pools. |
| Latency-sensitive | Requires fast response to events. | Priorities, deadlines, minimizing blocking and long work. |
| Batch | Prioritizes total throughput, tolerates wait time. | Queues, group fairness, quotas, and batch processing. |
| Real-time | Must meet defined time bounds. | Real-time policies and worst-case response time analysis. |

## 12. Designing Safe Cooperative Tasks

If a runtime relies on cooperative scheduling, every task must uphold progress rules.

### 12.1. Splitting Work into Chunks

Instead of processing one million elements in a single unyielding pass, a task can process small batches and yield:

```text
while elements remain:
    process at most B elements
    if work remains:
        yield()
```

Batch size requires balance:
- Small batches: better responsiveness, higher yield/queue overhead.
- Large batches: potentially better throughput, task holds the worker longer.
- Heterogeneous data: per-element time can vary, so measure elapsed wall time rather than just counting elements.

### 12.2. Avoiding Blocking on Constrained Workers

If a worker pool has a small number of threads and several tasks block synchronously, all workers can become occupied. The runnable queue grows yet no workers remain to run them.

Solutions:
- Use async I/O or non-blocking APIs.
- Offload blocking work into a dedicated pool.
- Limit concurrent blocking operations.
- Enforce timeouts and cancellation.
- Monitor worker utilization and queue wait times.

### 12.3. Yield Is Not a Cure-All

Yielding usually just lets other tasks run; it does not make blocking I/O non-blocking, does not release held locks, and does not fix an overly expensive CPU algorithm.

Before adding a yield, determine whether it is safe to pause at that point:
- Is data state consistent?
- Are any locks currently held?
- Are temporary resources required across resumption?
- Could cancellation occur between chunks?
- Could the resumed task run on a different worker?

## 13. Timeline Analysis and Measurement

A timeline reveals which unit is running, which is waiting, and where time is lost to blocking or preemption.

### 13.1. Preemptive Example

Suppose A and B are both runnable. A starts running; after an interval, the scheduler preempts A to run B; afterward, A resumes.

```mermaid
gantt
    title Illustrative Preemptive Scheduling Timeline
    dateFormat X
    axisFormat %s
    section CPU
    Task A :a1, 0, 4
    Task B :b1, 4, 3
    Task A resumes :a2, 7, 2
```

This is a conceptual timeline with arbitrary time units, not representing a specific system's quantum or measurement.

### 13.2. Cooperative Example

Task A runs until it yields; then B runs and completes; only then does the scheduler return to A.

```mermaid
gantt
    title Illustrative Cooperative Scheduling Timeline
    dateFormat X
    axisFormat %s
    section CPU
    Task A before yield :a1, 0, 4
    Task B :b1, 4, 3
    Task A resumes :a2, 7, 2
```

If A does not yield at mark 4, B cannot run on the same scheduler thread in a simple cooperative model.

### 13.3. Metrics to Track

- **Ready queue wait:** time a unit is runnable but has not been given a CPU.
- **Run time:** time actually spent running on a CPU.
- **Blocked time:** time spent waiting on I/O, locks, or events.
- **Preemption count:** number of times paused by the scheduler.
- **Context switch count:** number of context switches at the measured layer.
- **Yield count:** number of times a task voluntarily yields.
- **Queue depth:** number of waiting tasks.
- **Tail latency:** upper latency percentiles, not just averages.
- **Starvation indicators:** runnable tasks waiting excessively long.
- **Worker utilization:** fraction of workers running, waiting, or blocked.

Be explicit about whether a metric pertains to OS threads, runtime tasks, or event handlers. Counting kernel context switches does not fully reflect user-level task switches.

## 14. Choosing the Right Model

### 14.1. When to Prefer Preemptive Scheduling

- Diverse workloads exist and some tasks cannot be trusted to yield promptly.
- An interactive system must remain responsive even while other tasks run long.
- High-priority tasks must reclaim the CPU from low-priority tasks.
- General-purpose multitasking systems.
- Scheduler-level CPU isolation between units is needed.

This must be paired with data synchronization, priority bounds, priority inversion handling, and overhead measurement.

### 14.2. When Cooperative Scheduling Fits

- Tasks are designed in small steps with clear yield points.
- An event loop needs to dispatch many lightweight I/O-bound tasks.
- The runtime can manage continuations and async waits.
- Reducing native thread counts for large numbers of I/O-waiting tasks is needed.
- The scheduler's scope can enforce contracts across all tasks.

Blocking, chunking, queue growth, and uncooperative tasks must be kept under control.

### 14.3. When to Combine Both

Many systems use:
- OS preemption for kernel threads.
- Cooperative task scheduling at the application layer.
- Worker pools for CPU-bound or blocking work.
- Event loops for I/O and timers.
- Priorities or quotas for work groups.

Combining layers leverages the strengths of each, though it increases observability complexity. When a task is delayed, you must determine whether it is waiting on an OS thread, waiting in a runtime queue, waiting on I/O, or stuck behind another task holding a worker.

## 15. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "Preemptive means interrupting at any arbitrary instruction." | Systems have preemption points and mechanisms governed by architecture, kernel state, and runtime; not every logical operation can be stopped arbitrarily safely. |
| "Cooperative is always fair." | A task that fails to yield can starve other tasks on the same scheduler thread. |
| "Yield guarantees a specific other task runs immediately." | Yield returns control to the scheduler; the scheduler picks the next unit per policy. |
| "Blocking and yield are the same." | Blocking waits on a condition; yield voluntarily releases control and may remain runnable. |
| "Async means running across multiple threads." | Async can run on a single event loop; a thread pool is a separate implementation choice. |
| "Every task corresponds to one kernel thread." | A runtime can map many tasks onto one or more worker threads. |
| "Preemption eliminates all race conditions." | Preemption allows handoffs; shared data still requires synchronization. |
| "All context switches have the same cost." | Switching kernel threads, processes, user-level tasks, and callbacks involves different state and costs. |
| "Adding more workers always increases throughput." | It can increase contention, memory usage, context switches, or overload downstream systems. |
| "A high-priority scheduler guarantees deadlines." | You must analyze execution budgets, blocking, load, and worst-case response times. |
| "Event loops need no synchronization." | A single-threaded loop reduces some races within callbacks, but data shared with workers/OS threads still requires synchronization. |
| "Increasing the quantum is always better for throughput." | Long quanta can reduce switches yet raise latency and hurt responsiveness. |

## 16. Self-Check Exercises

### Exercise 1. CPU-Bound Task on an Event Loop

A callback computes continuously for several seconds without yielding. Meanwhile, network events and timers arrive.

- Why are other callbacks delayed?
- At which layer is this a cooperative scheduling problem?
- Propose two ways to handle it.

**Hint:** The callback holds the event-loop thread until it completes or yields. You can split work into chunks and yield, or move the computation to a worker pool.

### Exercise 2. Preemption and Shared Data

Two threads concurrently update a structure containing three fields governed by an invariant. The scheduler can preempt a thread between writes.

- Why might a reader observe an inconsistent partial state?
- Which mechanism should protect the invariant?
- Is preemption the sole root cause of the bug?

**Hint:** A mutex, transaction, or suitable synchronization mechanism is required so readers observe consistent state. The bug stems from unprotected concurrent access; preemption enables the interleaving to occur.

### Exercise 3. Blocking in a Worker Pool

A runtime has four workers. Four tasks all call a blocking API waiting on slow responses; many runnable tasks remain in the queue.

- Why do new tasks fail to run even though the CPU may not be busy?
- Which metrics should be observed?
- Is there a better way to organize the pool?

**Hint:** All four workers are blocked, leaving no workers to execute other tasks. Track blocked workers, queue wait, and worker utilization; use async I/O or a dedicated pool for blocking work.

### Exercise 4. Starvation in a Cooperative Scheduler

Task A runs a long loop without yielding. Task B is repeatedly placed into the queue.

- Can B suffer starvation?
- Why does OS preemption of the worker thread not automatically let B run on the same cooperative scheduler?
- Where does the change need to happen?

**Hint:** A holds the worker and the runtime does not reclaim task control. The OS can preempt the worker to run another thread, but when that worker resumes, A is still the active task. A must yield/chunk, or the runtime needs task preemption.

### Exercise 5. Priority Inversion

A low-priority task holds a mutex. A high-priority task needs that mutex; a medium-priority task is continuously runnable.

- Describe the delay chain.
- What part does priority inheritance solve?
- Why is shortening lock-hold time still necessary?

**Hint:** The high task waits for the low task; the medium task takes the CPU, preventing the low task from running to release the lock. Inheritance boosts the low owner's priority; short critical sections still reduce blocking duration and risk.

### Exercise 6. The M:N Model

A runtime runs thousands of tasks on eight worker threads. One CPU-bound task does not yield.

- At minimum, how does it affect the worker running it?
- What happens if all eight workers are occupied by uncooperative tasks?
- How do the roles of the OS scheduler and runtime scheduler differ here?

**Hint:** The task occupies one worker; if all eight workers are held, other tasks have no workers. The OS schedules the eight threads; the runtime schedules tasks onto those threads.

### Exercise 7. Reading a Timeline

A task's queue wait time spikes sharply while its run time remains steady. State hypotheses and data to check.

**Hint:** Possibilities include insufficient workers, other tasks monopolizing workers, unfair priorities, blocking, or arrival rate exceeding throughput. Check worker utilization, blocked time, queue depth, task priorities, and latency percentiles.

## Key Takeaways

- **Preemptive scheduling** lets the scheduler pause a running unit; **cooperative scheduling** relies on yields, waits, or completion to transfer control.
- The scheduler chooses the next unit; the dispatcher performs the handoff and restores necessary state.
- Timers, quanta, yields, blocking, and asynchronous waits are distinct mechanisms and should not be conflated.
- Kernel thread context switches differ from user-level task switches or event-loop callback transitions.
- Preemption supports responsiveness and CPU isolation yet still requires synchronization; cooperative scheduling can be lightweight with clear handoffs, yet non-yielding tasks can stall workers.
- Fairness, starvation, and priority inversion depend on both scheduler policy and how tasks hold resources.
- A runtime can run cooperative tasks on worker threads preemptively scheduled by the OS; both models can coexist at different layers.
- Choose a model based on workload, latency, throughput, blocking potential, deadlines, and task progress contracts.
- Measure ready-queue wait, run time, blocked time, yield/preemption counts, queue depth, and tail latency to pinpoint bottlenecks at the right layer.
- These principles apply to **runtimes of programs and software in general**, without being tied to any single programming language.

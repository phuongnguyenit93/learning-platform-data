# New, Ready, Running, Waiting, and Terminated States

> **Chapter:** Processes  
> **Scope:** Runtime of programs and software in general, independent of programming language. This lesson uses the familiar process state model to explain how an execution unit is created, waits to be allocated processing resources, runs, pauses waiting for events, and terminates. Real-world systems may use different state names and transition details.

## 1. Why is a state model needed?

Once a program has been launched, it does not necessarily use the CPU continuously until it finishes. It may have to wait for the scheduler to grant processing time, wait for data from a file or network, wait for a lock, wait for another task, or wait for a timer. Meanwhile, other execution units can run.

The state model helps answer operational questions:

- Why has a process been created yet is not running?
- Why is an active process not using CPU?
- What causes a running process to yield the CPU?
- When an I/O operation completes, does the process run immediately?
- Does finishing execution mean all resources have already been reclaimed?

The five commonly used conceptual states are:

1. **New:** the execution unit was just created, is still being set up, or is waiting to be admitted into the scheduling system.
2. **Ready:** eligible to run, but waiting to be granted CPU or execution capacity.
3. **Running:** currently granted processing capacity to execute.
4. **Waiting/Blocked:** unable to continue yet because it is waiting for another event or condition.
5. **Terminated/Exited:** execution has ended due to completion, error, or a stop request.

This is a **mental model of the lifecycle**, not a mandatory list of states exposed by every operating system, VM, runtime, or framework.

After this lesson, you should be able to:

- Distinguish Ready from Waiting and Running.
- Explain which events cause an execution unit to transition from one state to another.
- Understand the roles of the scheduler, dispatcher, preemption, and wait queues.
- Distinguish process states from thread and task states.
- Analyze execution termination, resource reclamation, and result recording.

## 2. Distinguishing program, process, and execution unit

Before studying states, identify which entity carries the state.

| Concept | Meaning | Example |
|---|---|---|
| **Program** | Code and data prepared to perform a task | Executable file, module, bytecode, or code package |
| **Process** | An execution instance with its own context, resources, and management boundaries per the environment's model | A running service or a file-processing tool |
| **Thread** | A schedulable flow of execution; within the same process, threads typically share most resources and address space | Request-receiving thread, background thread |
| **Task/job/coroutine** | Unit of work managed by the application or runtime | A request-handling task, a coroutine awaiting a response |
| **Worker/executor** | Component that picks up and executes tasks | Worker thread or worker process |

One program can be run multiple times, creating multiple processes or execution instances. One process can contain multiple threads; one runtime can coordinate many tasks across one or several worker threads.

**Process state** is not necessarily the detailed state of every task inside it. For example, a server process may be Running because one thread is processing on CPU, while many other tasks in the same process are waiting on I/O. In another system, the runtime might expose per-task states without exposing a process state using these exact five names.

## 3. Map of the five basic states

~~~mermaid
stateDiagram-v2
    [*] --> New
    New --> Ready: Created and admitted
    Ready --> Running: Granted CPU by dispatcher
    Running --> Ready: Quantum expired / preempted / yielded CPU
    Running --> Waiting: Waiting for I/O, lock, or event
    Waiting --> Ready: Wait event completed
    Running --> Terminated: Completed / error / stopped
    Ready --> Terminated: Canceled before running again
    Waiting --> Terminated: Canceled or terminated per policy
    Terminated --> [*]
~~~

The diagram describes common state transitions. A real environment may include additional states such as **Created, Suspended, Stopped, Zombie, Sleeping, Parked**, or many internal states. Some transition paths are also not directly supported or are implemented across multiple steps.

### State is not priority

Ready does not mean the process has high priority; Waiting does not mean the process is unimportant. **State** describes current execution eligibility. **Priority** and scheduling policies describe how the system chooses which unit runs next among eligible units.

## 4. New — Newly created state

New describes an execution unit whose creation was just requested and has not yet entered the ready-to-run state under the model being examined.

Activities that may occur during this phase:

- Creating a process or execution instance identifier.
- Setting up state management structures, permissions, and resource limits.
- Preparing the address space or runtime context.
- Loading the program image, modules, or executable representation.
- Preparing arguments, environment, and initial data.
- Registering the execution unit with the scheduler or runtime.

Not every system performs all of these actions in the New state. Some environments load code before creating the process object; some create the object first and then load modules; some runtimes merely create a task inside an already long-running process.

### When does New transition to Ready?

An execution unit can be considered Ready when:

- Mandatory setup steps have completed.
- No external waiting condition prevents it from starting.
- It has been placed into the scheduling mechanism or runnable queue.

If initialization cannot complete, the execution unit may fail immediately in the New phase. In that case, the cause must be recorded, allocated resources freed, and an error reported to the requester.

### New does not mean "has no code yet"

The code may already exist on disk, in cache, in memory, or in a module store. New describes the **lifecycle of the execution unit**, not the existence state of source code or artifacts.

## 5. Ready — Ready state

Ready means the execution unit is **eligible to continue yet is waiting to be granted processing capacity**. In the classic CPU model, it is waiting for a CPU core and its turn from the scheduler.

Examples:

- A process has been loaded and registered with the scheduler, but the CPU is busy with another process.
- A thread has exhausted its quantum and been placed back in the Ready queue.
- A task in an executor has all required input data and is waiting for a worker to pick it up.

### How does Ready differ from Waiting?

This is the most important distinction:

- **Ready:** if granted a CPU/worker immediately, the execution unit can proceed.
- **Waiting:** even if granted a CPU/worker immediately, it still cannot proceed because it lacks an event or condition.

For example, a process that has finished reading data and is waiting for CPU is Ready. A process waiting for network data that has not yet arrived is Waiting.

### Ready queues

The system may maintain one or more Ready queues. The scheduler selects the next unit per policy:

- **FIFO/FCFS:** selection by arrival order.
- **Priority scheduling:** considers priority levels.
- **Round-robin:** divides execution turns by quantum.
- **Multilevel feedback:** adjusts groups or priority levels based on behavior.

These are examples of scheduling policies, not something every runtime uses. A runtime assigning tasks to workers can also have its own queues independent of the operating system scheduler.

### Ready does not guarantee running immediately

An execution unit can remain in Ready for a long time due to:

- Many other units waiting for CPU.
- Low priority or fairness policies.
- CPU throttling or sharing with other workloads.
- A limited number of workers.
- Scheduling resources being partitioned or subject to quotas.

Time spent waiting in Ready can increase latency even when the process itself is not blocked by I/O.

## 6. Running — Running state

Running means the execution unit is currently granted processing capacity and its instructions or execution steps are advancing.

In the operating system model, a Running thread occupies one logical CPU for a span of time. In a task-based runtime, a task may be executed by a worker. A coroutine may be invoked to make progress until it completes, yields control, or awaits an event.

### Running can end in several ways

1. **Work completed:** the function or program exits normally.
2. **Waiting for an event:** calling a synchronous I/O operation, waiting on a lock, or waiting for a condition.
3. **Preempted:** the scheduler reclaims the CPU to assign it to another unit.
4. **Voluntary yield:** the execution unit actively yields or returns control.
5. **Error encountered:** an unhandled error causes the execution unit to terminate or transition to an error state.
6. **Requested to stop:** the runtime, operating system, or manager requests cancellation.

### Preemption and quantum

In time-sliced scheduling systems, each unit may receive a run duration called a **time slice/quantum**. When the quantum expires, the scheduler may preempt the running unit and return it to Ready if it still has work remaining.

~~~mermaid
flowchart TD
    A["Ready queue"] --> B["Dispatcher selects unit"]
    B --> C["Running on CPU"]
    C --> D{"Turn outcome"}
    D -->|Work left, quantum expired| E["Ready queue"]
    D -->|Wait for I/O or lock| F["Waiting queue"]
    D -->|Completed or fatal error| G["Terminated"]
    E --> A
    F --> H["Event completed"]
    H --> A
~~~

Preemption does not mean the process failed. It is a mechanism for sharing processing capacity so multiple execution units get a chance to make progress.

### Running does not mean the CPU is always busy

In some abstract models, Running describes a task being executed by a worker. Yet if the task calls a blocking operation, the execution thread may transition to a waiting state; the runtime may detach the task from the worker or keep the worker blocked depending on implementation.

Therefore, when measuring performance, distinguish:

- Actual CPU time consumed.
- Wall-clock time from start to finish.
- Time the task spent in Ready.
- Time the task spent in Waiting.
- Time the worker or thread was blocked.

## 7. Waiting/Blocked — Waiting state

Waiting or Blocked describes an execution unit that cannot advance because a required condition has not yet occurred. It is not eligible for the scheduler to grant CPU and resume its current work.

### Common wait causes

| Cause | Example | Condition to leave Waiting |
|---|---|---|
| **I/O** | Waiting for file read, network receive, or device completion | I/O result or corresponding event is signaled |
| **Synchronization** | Waiting on a mutex, semaphore, or lock | Lock is released or access permission granted |
| **Condition** | Waiting on a condition variable or signal | Condition is signaled and unit is woken up |
| **Timer** | Sleeping until a point in time | Timer expires |
| **Another task** | Waiting for a task/child process to finish | Awaited task terminates or returns a result |
| **Resource** | Waiting for a connection pool, buffer, or worker | Resource is freed/allocated |
| **Runtime event** | Waiting for callback, message, or completion event | Runtime receives and processes the event |

### Waiting does not consume CPU to advance that work

During the wait, the system can run other units. This is why asynchronous I/O and event-driven waiting mechanisms can improve resource utilization: a worker does not need to sit idle waiting if the runtime can save state and execute other work.

However, **Waiting does not always save resources**. A blocking operation can hold onto an operating system thread; a waiting task can still retain memory, references, buffers, connections, or other resources.

### When the event completes, the execution unit returns to Ready

A process waiting on I/O does not necessarily transition directly from Waiting to Running. When data becomes ready:

1. The device, kernel, or runtime detects the event.
2. The result is recorded and the wait state is updated.
3. The execution unit is woken up and moved to Ready.
4. The scheduler selects it when processing capacity is available.
5. It transitions to Running and resumes from the appropriate point.

This separation explains why "I/O has completed" does not mean "the program runs again immediately".

### Waiting differs from busy waiting

**Waiting/Blocked** generally means the execution unit is placed into a wait state and does not keep consuming CPU to repeatedly poll a condition.

**Busy waiting** is a loop continuously checking a condition. It is still executing and consuming CPU, even though it is not yet doing useful work. Busy waiting can occasionally be useful for very short intervals or specialized systems, yet it cannot be called Blocked merely because the program is logically waiting.

## 8. Terminated/Exited — Terminated state

Terminated means the execution unit has stopped executing work and will not continue running along that execution flow.

Common causes:

- Normal completion of work.
- Returning from the exit point or sending a result code.
- Encountering an unrecoverable error.
- Being requested to cancel or terminate.
- Being stopped by the system due to limit violations or operational conditions.

### Ending execution and reclaiming resources are two related tasks

After a program exits, the environment may still need to:

- Record the exit code or error status.
- Close remaining owned handles, files, sockets, and resources.
- Free memory and runtime structures.
- Notify the parent process, manager, or caller.
- Collect and persist results for other tools to query.

In some operating systems, a child process that has terminated still retains a short-lived metadata entry for the parent process to collect status. This state is commonly called **zombie** in Unix-like models. A zombie no longer executes code; it exists to hold termination information until collected (*reaped*).

Not every environment has the same zombie concept or parent/reaper workflow. Yet the general lesson is that **having ended execution does not necessarily mean all management traces have vanished immediately**.

### Exit code and termination cause

An exit code can indicate success/failure or classify errors per the application's conventions. An exit code is not necessarily enough to determine root cause. When investigating, combine the exit code with logs, termination signals, runtime events, resource limits, and prior state.

## 9. Important state transitions

| Current state | Event | Next state | Meaning |
|---|---|---|---|
| New | Mandatory setup complete and admitted for scheduling | Ready | Eligible to run |
| New | Load/initialization failed or canceled | Terminated/Failed | Cannot start session |
| Ready | Scheduler/dispatcher grants CPU or worker | Running | Begins making progress |
| Running | Quantum expired or preempted | Ready | Still has work, waiting for next turn |
| Running | Voluntary yield | Ready or corresponding queue state | Yields execution control |
| Running | Hits blocking operation or needs event | Waiting | Cannot continue yet |
| Waiting | I/O, timer, lock, or event completed | Ready | Can continue once scheduled |
| Running | Completed, fatal error, or stopped | Terminated | Execution ends |
| Ready/Waiting | Canceled before running again | Terminated or canceled state | Does not continue work |

### 9.1. Timeline example

Suppose a file-processing tool needs to read data, compute, and write results:

~~~text
09:00:00.000  New       session created
09:00:00.010  Ready     loading and setup complete
09:00:00.012  Running   granted CPU
09:00:00.020  Waiting   waiting to read file
09:00:00.035  Ready     data read complete
09:00:00.040  Running   resumes computation
09:00:00.060  Ready     preempted, work remaining
09:00:00.070  Running   granted CPU again
09:00:00.080  Waiting   waiting to write result
09:00:00.095  Ready     write operation complete
09:00:00.100  Running   completes processing
09:00:00.105  Terminated returns result and exits
~~~

The timeline is an illustrative example. Event timings, logging format, and exposed states depend on the tools and runtime.

### 9.2. Why is Waiting → Running not the standard transition?

In the classic CPU scheduling model, when an awaited event completes, the execution unit is moved to Ready. Then the scheduler decides when it gets to run. This avoids assuming that the moment a device signals completion, the CPU immediately switches to running that exact unit.

A task-based runtime may wake up a task and place it into a worker queue; the same meaning still holds even if internal state names differ.

## 10. Scheduler, dispatcher, and queues

### Scheduler

The **scheduler** decides which execution unit is selected to run next. Depending on the environment, it may consider:

- Priority level.
- Time waited.
- Quantum or CPU limits.
- Fairness across job groups.
- Affinity or resource partitioning.
- Deadlines or job types.

### Dispatcher

The **dispatcher** performs the transfer of execution control to the selected unit. In an operating system model, this may include saving the current unit's state, restoring the next unit's state, and switching the CPU to the selected context. In a task-based runtime, the dispatcher may pick a task and invoke the next function/coroutine on a worker.

### Ready queues and wait queues

A simple model:

~~~mermaid
flowchart LR
    N["New"] --> RQ["Ready queue"]
    RQ --> S["Scheduler"]
    S --> CPU["Running"]
    CPU -->|Preempt / yield| RQ
    CPU -->|Block| WQ["Waiting queue"]
    WQ -->|Event completed| RQ
    CPU -->|Exit| T["Terminated"]
~~~

A system can have multiple queues partitioned by CPU, priority level, event type, or task group. A task can wait in an event loop queue while the worker executing it belongs to another thread.

## 11. Process state and thread/task state

This is an easy point of confusion when analyzing multi-threaded or asynchronous applications.

### 11.1. A process can contain multiple thread states

For example, a server process has three threads:

| Thread | State | Work |
|---|---|---|
| T1 | Running | Processing a request on CPU |
| T2 | Waiting | Waiting for network data |
| T3 | Ready | Has work yet waiting for CPU |

You cannot accurately describe this process by simply saying "it is Waiting". At the process level, it is active and has one thread running; at the thread level, each thread has its own state.

On a multi-core machine, multiple threads of the same process can be Running simultaneously. In that case, one process can have multiple execution units running across different logical CPUs.

### 11.2. Tasks and coroutines have their own states

A runtime may have tasks with states such as:

~~~text
CREATED -> QUEUED -> RUNNING -> SUSPENDED -> QUEUED -> COMPLETED
~~~

SUSPENDED can conceptually correspond to waiting for an event, yet it does not necessarily put the operating system thread into Blocked. The task's state is saved and it yields the worker; the worker can pick up another task.

### 11.3. Do not collapse states across layers

| Layer | What the state describes | Example |
|---|---|---|
| Process | Execution instance / resource management lifecycle | Created, active, exited |
| OS thread | Eligibility for OS scheduler dispatching | Ready, Running, Blocked |
| Runtime task | Logical work coordinated by runtime | Queued, Running, Suspended, Completed |
| I/O request | State of a data-exchange operation | Submitted, Pending, Completed, Failed |

A task can be waiting on I/O while the process and worker remain active. When the result arrives, the task is re-queued into the execution queue; the I/O request's state may have already become Completed beforehand.

## 12. Extended states and variants

Five basic states are sufficient to learn the lifecycle, yet real systems may subdivide them further:

| Extended state | Common meaning | Distinction needed |
|---|---|---|
| **Suspended** | Paused by management request | May not yet be eligible to run even if previously Ready or Running |
| **Ready Suspended** | Eligible to run yet paused/swapped out of current execution region | Not the same as regular Ready |
| **Blocked Suspended** | Waiting on an event while also suspended | Needs both the event and resumption to run |
| **Stopped** | Stopped or waiting for a continue operation | Meaning depends on platform |
| **Zombie** | Execution ended yet termination metadata not yet collected | No longer running on CPU |
| **Degraded** | Service operating at reduced capacity | Typically an application health state, not a CPU state |
| **Parked** | Task/thread held back until woken up | Usage depends on runtime |

Identical state names across two tools do not guarantee identical meanings. When reading dashboards or operating system documentation, check the exact definition of the reported state.

## 13. Reading state metrics to find bottlenecks

A slow-responding application can have many causes. The proportion of time spent in each state helps formulate hypotheses:

| Observation | Possible hypothesis | What to verify further |
|---|---|---|
| High Ready time | CPU shortage, high competing load, unsuitable quota or priority | CPU usage, run queue, quota, worker count |
| High Waiting time | Slow I/O, lock contention, external service, or timers | Type of wait event, I/O latency, lock wait, traces |
| High Running time/CPU | Compute-heavy work or CPU-intensive loop | Profiler, completed job count, CPU time |
| Prolonged New | Slow initialization/code loading/dependencies | Startup timeline, loader and dependency logs |
| Abnormal Terminated | Unhandled error, cancellation, resource exhaustion, or stop signal | Exit status, error logs, system events, memory/CPU limits |

### Example: High Ready and high Waiting are different

- If a task is continuously in Ready, it is already able to work yet has not been granted a worker/CPU. Increasing I/O retries will not solve a scheduling issue.
- If a task is in Waiting because it awaits a network response, adding CPU may not reduce wait time. Examine external services, timeouts, connections, and parallelism.

A system can exhibit both phenomena simultaneously: many tasks wait on I/O, and when they all become ready at once, the CPU or worker pool becomes the bottleneck.

### Response time is not just CPU time

For a request:

~~~text
Response time =
    Ready wait
  + Running / CPU work
  + Waiting for I/O or synchronization
  + Runtime and queueing overhead
~~~

This is a conceptual breakdown. Intervals may overlap if a request consists of multiple tasks running in parallel; do not sum measurements across threads as if they were always sequential.

## 14. Common misconceptions

| Misconception | More accurate understanding |
|---|---|
| "Ready and Running are both active so they can be treated the same." | Ready is waiting to be granted execution capacity; Running currently holds that capacity. |
| "Waiting simply means the program is sleeping." | Waiting can be due to I/O, locks, resources, events, timers, or other tasks. |
| "Once I/O completes, the process runs immediately." | It usually returns to Ready first, then waits for the scheduler/worker. |
| "Waiting always releases all resources." | It may still retain memory, handles, connections, and even a blocked thread. |
| "Preempt means the process encountered an error." | Preemption is a CPU-sharing mechanism; the execution unit can return to Ready normally. |
| "A process has only one state for all threads." | Each thread/task can have its own state; a process contains multiple execution units. |
| "Running means the CPU is always doing useful work." | Measure CPU time and distinguish blocking operations, busy waiting, or overhead. |
| "Terminated means all information is deleted immediately." | Exit status, zombie records, or resources awaiting collection may remain. |
| "The five states are a mandatory standard for every runtime." | It is a conceptual model; actual names and states depend on the system. |
| "A newly created process is a program with no code yet." | Code may already exist; New describes the execution instance lifecycle. |

## 15. Practice exercises

### Exercise 1 — Identifying states

A data-processing tool goes through these events:

1. Runtime creates the instance and is configuring arguments.
2. Instance is ready, yet the CPU is busy.
3. Instance is granted CPU and begins computing.
4. Program requests a synchronous file read and must wait.
5. File read finishes; instance can continue yet waits for CPU.
6. Scheduler grants CPU and program continues computing.
7. Program returns results and exits.

Assign one of the five basic states to each milestone. Explain why milestone 4 is Waiting while milestone 5 is Ready.

**Guiding answer:** New → Ready → Running → Waiting → Ready → Running → Terminated.

### Exercise 2 — Distinguishing waiting and busy waiting

Two programs both wait for an event:

- A registers to wait for the event and yields execution control.
- B loops continuously to check a status flag.

Which program can be in Waiting/Blocked? Which program stays Running and consumes CPU? Give a case where busy waiting can be reasonable and the risks of using it for long durations.

### Exercise 3 — Reading a scheduler timeline

~~~text
T0: task A Ready
T1: task A Running
T2: task A preempted
T3: task B Running
T4: task A Ready
T5: task A selected and Running
T6: task A waits on I/O
T7: I/O completes
T8: task A Ready
~~~

Answer:

1. Which event causes A to transition Running → Ready?
2. Which event causes A to transition Running → Waiting?
3. Why is A not necessarily Running at T7?
4. What problem might A's time spent in Ready reflect?

### Exercise 4 — Process with multiple threads

A process has four threads:

| Thread | State |
|---|---|
| T1 | Running |
| T2 | Waiting for network |
| T3 | Ready |
| T4 | Waiting for lock |

Explain why saying "the process is Running" may be true from a high-level view yet does not sufficiently describe the state of all threads. If T1 terminates while T2/T3/T4 remain active, is the process Terminated?

### Exercise 5 — Latency diagnosis

A service has these measurements:

| Metric | Illustrative value |
|---|---:|
| Median response time | 800 ms |
| CPU time per request | 40 ms |
| Ready wait | 120 ms |
| Waiting for I/O | 500 ms |

Formulate an initial hypothesis about the bottleneck and list at least three additional pieces of data to collect. Do not conclude all latency comes from I/O without knowing how measurements were taken, whether intervals overlap, and what accounts for the remaining overhead.

### Exercise 6 — Termination and reclamation

A child process has returned an exit code, yet the parent process has not collected its status. Explain the difference between **ending execution** and **being fully reclaimed** in a model with zombies/reaping. Describe why child termination status must be handled.

## 16. Checklist for inspecting execution state

When encountering a new program, process, or runtime, ask:

1. **Which unit carries the state?** Process, OS thread, runtime task, coroutine, or I/O request?
2. **Where is New defined?** Which loading and setup steps have completed?
3. **What does Ready mean?** Is the unit eligible to run or still waiting on another resource?
4. **At which layer is Running measured?** OS CPU, runtime worker, or invoked task?
5. **What condition is Waiting waiting on?** I/O, lock, timer, resource, or event?
6. **Which event wakes the execution unit?** Which queue does it return to and who schedules it next?
7. **By what rules do preemption/yield occur?** Are there quantums, priorities, quotas, or deadlines?
8. **What does Terminated mean in this system?** How are exit status, cleanup, and reaping handled?
9. **Are there extended states?** Suspended, zombie, parked, degraded, or runtime-specific states?
10. **Do observability metrics separate CPU, Ready, and Waiting time?** What are the units and scope of each metric?

The **New → Ready → Running → Waiting/Ready → Terminated** model helps interpret an execution unit's lifecycle. The key is identifying the exact **entity being described, the event causing the state transition, and the responsible runtime/operating system layer**. When those factors are distinguished, we can explain why a program waits, why it has not yet run, when it resumes, and what persists after execution ends — regardless of the language the code is written in.

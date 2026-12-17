# Threads and Private Execution Context Components

A program can perform multiple tasks within the same time span: receiving network requests while processing data, writing logs while other threads compute, or updating the UI while loading resources. To organize those tasks, an execution environment can use **threads**.

A process can contain one or more threads. Threads within the same process typically share program code, the address space, and many process resources, but each thread needs its own **private execution context** so it can resume work at its own position and state. This context allows the operating system or runtime to pause one thread, let another thread use the CPU, and then resume the first thread without mixing up state.

This lesson belongs to the **Execution Threads** chapter of the **RUNTIME_FUNDAMENTALS** module. Here, "runtime" refers to the runtime of **programs and software in general**, without being tied to a specific programming language. Concepts are presented at the system and software level; details of thread creation, scheduling, synchronization, and reclamation may vary across operating systems, runtimes, and hardware architectures.

## 1. What Is an Execution Thread?

A **thread (execution thread)** is a flow of instruction execution with its own state and execution progress, scheduled or dispatched to run on processing resources. A process may have only one thread or multiple threads operating concurrently.

In a multithreaded process:

- Each thread has its own execution position: which step/instruction it is at and where it will resume from.
- Each thread has its own CPU state while running or when paused.
- Each thread typically has its own private stack to store call context and thread-local data.
- Threads can access the same code, heap, global data, and many shared resources of the process.

For example, a request-handling service can be organized as follows:

| Thread / work group | Illustrative responsibility |
| --- | --- |
| Connection acceptor thread | Waits for and accepts new connections. |
| Worker thread | Reads requests, validates input, and computes results. |
| Writer thread | Writes logs or persists results to a data store. |
| Monitor thread | Tracks service status, deadlines, and health. |

This is only one way to organize work. Another server might use an event loop, a thread pool, asynchronous tasks, or multiple processes instead of dedicated threads per responsibility.

## 2. Distinguishing Program, Process, and Thread

The three concepts describe three different layers:

| Concept | Meaning | Question answered |
| --- | --- | --- |
| **Program** | Code and resources describing work that can be executed. | What does the software need to do? |
| **Process** | An execution instance managed by the operating system, usually with its own address space and set of resources. | Which execution instance exists and what resources does it own? |
| **Thread** | A flow of execution inside a process or equivalent environment. | Who is executing instructions, and with what private state? |

This can be visualized as:

```mermaid
flowchart TB
    P["Program / application"]
    P --> PR["Process A"]
    P --> PR2["Process B (if spawned by application)"]
    subgraph A["Process A Space"]
        T1["Main thread"]
        T2["Worker thread"]
        T3["Logging thread"]
        SH["Shared code, heap, data, and resources"]
        T1 --- SH
        T2 --- SH
        T3 --- SH
    end
    PR --> A
    PR2 --> T4["Threads of Process B"]
```

The diagram only illustrates a common relationship in operating systems with processes/threads. An application may spawn multiple processes; each process in turn can have multiple threads. A module running inside a host may not have its own process. In bare-metal firmware, the execution model may also not use processes in the sense of a general-purpose operating system.

**A process is usually the boundary of resources and isolation; a thread is the unit of execution that is scheduled or dispatched.** This is a useful rule of thumb, though specific details regarding ownership and scheduling depend on the platform.

## 3. What Does a Thread's Private Execution Context Consist Of?

When a thread is paused, the system must have enough information to resume it later. This collection of information is commonly called the **thread execution context**.

| Component | Role | Private to thread or shared? |
| --- | --- | --- |
| **Program counter / instruction pointer** | Points to the next instruction or continuation point according to the architecture. | Private per thread. |
| **CPU registers** | Holds intermediate values, addresses, computation status, and callee/caller-saved registers. | State is saved separately for each thread. |
| **Stack** | Stores call frames, return addresses, and local data per execution conventions. | Usually has a private stack. |
| **Thread-local storage (TLS)** | Stores data scoped to a single thread, not shared like ordinary global variables. | Private per thread. |
| **Scheduling state** | Indicates whether the thread is ready, running, waiting, suspended, or terminated. | Private per thread. |
| **Priority/affinity metadata** | Can influence how the thread is scheduled or which CPUs it is allowed to run on. | Usually associated with the thread, depending on the system. |
| **Synchronization/wait state** | Records which lock, event, I/O, or condition the thread is waiting on. | Wait state belongs to the thread; synchronization objects may be shared. |
| **Process address space and heap** | Contains code, global data, dynamically allocated regions, and many shared resources. | Usually shared among threads in the process. |

The list above is a general model. Some state is kept in kernel structures, some in the runtime or thread data areas; how registers and state are saved depends on the CPU, ABI, and operating system.

### 3.1. Program Counter and CPU Registers

A CPU executes instructions along a flow of control. The **program counter (PC)** or **instruction pointer (IP)** identifies the current execution position according to the architecture. Other registers may hold:

- Values currently being computed.
- Addresses of memory regions being accessed.
- Parameters and intermediate results.
- Condition status or CPU flags.
- Information that must be preserved according to the calling convention.

When switching the CPU from thread A to thread B, A's necessary state must be saved; B's state is restored so that B resumes at its exact position and with its own data.

A thread without its own PC cannot maintain an execution flow independent from another thread. This is the core distinction between having multiple threads versus simply having multiple functions or multiple data items within a single sequential execution.

### 3.2. Thread-Private Stack

Each thread typically has its own stack to store *call frames*, local variables per execution conventions, return addresses, and temporary data. When one thread calls a function, that thread's stack changes; another thread has its own stack, so its function calls do not directly overwrite the first thread's stack.

Example:

```text
Thread A:
  main()
    -> process_order()
         -> calculate_total()

Thread B:
  main()
    -> write_log()
         -> format_message()
```

Two threads can be at different call positions. When A waits for I/O, B can continue using the CPU; A's stack still preserves its call frames so A can return when woken up.

A stack has finite capacity. Excessively deep recursion, overly large local allocations, or non-terminating call loops can cause stack overflow. Default sizes, allocation methods, and error reporting vary by environment.

### 3.3. Thread-Local Storage

**Thread-local storage (TLS)** is a mechanism that lets each thread have its own copy of data under the same name or access interface. For example, a system might keep the current request identifier, library scratch buffers, or diagnostic state separately for each thread.

If two threads access an ordinary global variable, they may be reading/writing the same memory region. If the data is placed in TLS, each thread sees its own private copy according to TLS rules.

TLS is useful for avoiding passing certain state through many call layers, but it does not replace shared data. If results need to be shared across threads, TLS does not automatically synchronize or merge those separate copies.

### 3.4. Scheduling State

The operating system or runtime needs to know whether a thread can run immediately, is currently using the CPU, or must wait for a condition. This state helps the scheduler decide which thread runs next.

For example, a thread waiting for data from a socket can transition to a waiting state; when data is ready, the system wakes it up and returns it to a schedulable state. This state does not mean the data has already been processed; it only indicates that the execution condition has changed.

## 4. What Threads Share Within the Same Process

In the common multithreaded process model, threads typically share:

- Loaded program code and libraries.
- The process's address space.
- The heap and global/static data regions.
- Many process handles or resources, depending on the operating system.
- Configuration and shared state managed by the application.

This allows threads to exchange data quickly through shared memory without copying all data across a process boundary. However, it also creates the risk of **data contention**: two threads can read and write the same object at the same time.

| Component | Threads in the same process typically have |
| --- | --- |
| Loaded executable code | Shared |
| Heap / global data | Shared |
| Stack | Private |
| PC and register state | Private |
| TLS | Private |
| Scheduler counters/state | Private per thread |
| Permissions and address space | Typically inherited/shared per process |
| Open resources | Many types are shared or referenced via the process resource table; details depend on the OS |

**Sharing resources does not mean threads access them safely by default.** A shared object requires synchronization rules or a design that avoids concurrent writes. In addition, some systems have mechanisms for per-thread state or private handles, so one should not assume everything outside the stack is shared.

## 5. Scheduler and Context Switching

### 5.1. How the Scheduler Chooses Which Thread Runs

On a machine with more ready threads than logical CPUs capable of executing simultaneously, the operating system or runtime must choose which thread is granted processing time. This component is commonly called the **scheduler**.

Scheduling decisions may depend on:

- Ready/running/waiting state.
- Priority levels and scheduling policies.
- CPU affinity or allowed resource groups.
- Fairness, deadlines, or real-time requirements.
- System load, core count, and waiting threads.

Some runtimes also have a task-level scheduler; the runtime scheduler decides which task runs on a thread, while the operating system scheduler decides which thread is executed by the CPU. These are two different orchestration layers.

### 5.2. What Is a Context Switch?

A **context switch** is the process of stopping execution of one thread/processing unit and switching to another unit. For switching between OS threads, the system typically needs to save the CPU state of the thread leaving the CPU and restore the state of the incoming thread.

```mermaid
sequenceDiagram
    participant CPU as CPU
    participant OS as OS / scheduler
    participant A as Thread A
    participant B as Thread B
    A->>CPU: Executing
    CPU->>OS: Scheduling event / A must wait
    OS->>OS: Save PC, registers, and required state of A
    OS->>OS: Select Thread B and restore B's state
    OS->>B: Resume execution
    B->>CPU: Run on CPU
```

The diagram simplifies the process; the reason for switching could be quantum expiration, the thread waiting on I/O, an interrupt, yielding the CPU, or another scheduler decision.

Context switches have overhead: saving/restoring state, updating scheduler data, potentially impacting the CPU cache and TLB, and increasing transition time that produces no direct business output. However, context switching is a necessary mechanism for sharing the CPU among runnable threads.

One should not conclude that **every switch from task A to task B requires a kernel context switch**. A runtime can switch between user tasks on the same thread without switching kernel threads.

### 5.3. Preemptive and Cooperative Scheduling

Two ways of organizing scheduling are commonly distinguished:

- **Preemptive scheduling:** the scheduler can pause a running thread to give the CPU to another thread, according to system policies and conditions.
- **Cooperative scheduling:** an execution unit voluntarily yields control or returns control at defined points.

An operating system may schedule kernel threads preemptively, while a runtime dispatches coroutines cooperatively inside each thread. Both mechanisms can coexist at different layers.

## 6. OS Threads and Runtime-Managed Threads

The word "thread" is sometimes used for many kinds of execution units. It is necessary to identify **who schedules** and **which unit is mapped to the CPU**.

### 6.1. Kernel Thread

A kernel thread is a thread that the operating system recognizes and manages in its scheduling mechanism. It can be placed on a CPU by the scheduler, wait for I/O, or be paused according to system state.

Advantages:

- The operating system can schedule threads across multiple logical CPUs.
- One thread waiting on I/O usually does not force all other threads in the process to wait with it.
- Multiple cores can be utilized when work is truly parallel and the system permits it.

Costs can include thread creation, stacks, management structures, context switches, and synchronization. A large number of threads does not always increase performance.

### 6.2. User-Level Thread / Green Thread

Some runtimes manage execution units in user space. The runtime can create many tasks or lightweight threads and dispatch them onto one or more OS threads.

Potential advantages:

- Creation/switching overhead between execution units can be lower than kernel threads in some implementations.
- The runtime can dispatch work according to application characteristics.
- A large number of waiting tasks can be managed without requiring one kernel thread per task.

Limitations:

- If multiple user-level tasks run on one kernel thread and a blocking operation blocks that thread, other tasks on the thread may be affected if the runtime cannot turn the wait operation asynchronous.
- Parallel execution depends on the number of kernel threads the runtime uses and how they are mapped.
- The runtime must manage the scheduler, stacks, state, and wait/wakeup mechanisms.

### 6.3. Mapping Models

| Model | Relationship | Characteristics |
| --- | --- | --- |
| **N:1** | N user-level threads on 1 kernel thread | Task switching can be lightweight; cannot leverage multiple CPUs in parallel via one kernel thread, and blocking operations can affect the entire group. |
| **1:1** | Each application thread corresponds to one kernel thread | Directly scheduled by the OS; can run in parallel, but thread count is subject to system overhead and limits. |
| **M:N** | M user-level threads mapped onto N kernel threads | The runtime distributes many tasks across a pool of OS threads; more flexible but complex to manage. |

These are general models. Real-world operating systems and runtimes may have different implementations or change across versions.

### 6.4. Thread, Fiber, and Coroutine Are Not Completely Synonymous

| Unit | Description |
| --- | --- |
| **Thread** | Execution flow with its own context; can be a kernel thread or a runtime-managed unit. |
| **Fiber** | Lightweight execution unit typically scheduled in user space; control transfer may be cooperative. |
| **Coroutine** | Unit that can pause and resume from saved state; how it maps to threads depends on the runtime. |
| **Task / job** | Scheduled unit of work; may not have a persistent dedicated stack or thread. |

Naming across platforms is not always consistent. When reading documentation, identify **which unit has its own stack, who schedules it, whom a wait operation affects, and whether it can run in parallel across multiple CPUs**.

## 7. Concurrency and Parallelism

**Concurrency** is the ability to manage multiple tasks whose execution times overlap; **parallelism** is actually executing multiple tasks at the same time on multiple processing resources.

```mermaid
flowchart TB
    subgraph C["Concurrency on a single logical CPU"]
        A1["A runs"] --> A2["A waits"]
        A2 --> B1["B runs"]
        B1 --> B2["B yields"]
        B2 --> A3["A resumes"]
    end
    subgraph P["Parallelism on multiple logical CPUs"]
        X1["CPU 1: A runs"] --- X2["CPU 2: B runs"]
    end
```

A program with multiple threads can achieve concurrency even when the machine has only one logical CPU; the scheduler alternates time slices. To achieve parallelism, the system needs multiple processing resources capable of executing simultaneously and the work must be divided appropriately.

| Situation | Concurrency | Parallelism |
| --- | --- | --- |
| One CPU alternating between A and B | Yes | Not at the same instant |
| Two CPUs running A and B simultaneously | Yes | Yes |
| One thread sequentially processing A then B | Not necessarily | No |
| Multiple async tasks waiting on the network together | Yes | Possibly not, if mostly waiting |

Adding threads does not automatically make a program faster. If all threads contend on a single lock or wait on the same I/O device, throughput may not increase; synchronization and context-switch overhead can even make the program slower.

## 8. Why Does Sharing Data Between Threads Require Synchronization?

Suppose two threads simultaneously increment a shared counter variable. Incrementing may consist of multiple operations: reading the value, adding one, and writing it back. If two threads interleave these steps, one update can be lost.

Example:

```text
Initial value: counter = 10

Thread A: read counter -> 10
Thread B: read counter -> 10
Thread A: compute 10 + 1 -> 11
Thread B: compute 10 + 1 -> 11
Thread A: write counter = 11
Thread B: write counter = 11

Actual result: 11
Expected result if both increments were counted: 12
```

This is a **race condition**: the outcome depends on the order or timing with which threads access shared state. A common form is a **data race**, when multiple threads access the same memory location, at least one access is a write, and proper synchronization according to the relevant memory model is missing.

Not every race condition is a data race: event ordering can cause business logic errors even when each individual read/write operation is safe under the memory mechanism. For example, two transactions checking a balance and then both deducting money can violate business rules if not coordinated.

## 9. Common Synchronization Mechanisms

### 9.1. Mutex / Lock

A mutex protects a region of data or an operation by allowing one thread to own the lock at a time according to the mechanism's rules. Other threads must wait or handle the lock-busy situation.

```text
lock(counter_mutex)
    counter = counter + 1
unlock(counter_mutex)
```

Pseudocode illustrating a *critical section*. In a real implementation, you must ensure the lock is released even if the operation encounters an error or returns from the function early.

### 9.2. Atomic Operation

Atomic operations provide read/write/update behavior that is not observed as a sequence of separate steps under the guarantees of the API and memory model. Atomics are suitable for counters, status flags, or certain synchronization structures, but they do not automatically turn a sequence of multiple business operations into an atomic transaction.

### 9.3. Condition Variable / Event

A condition variable allows a thread to wait until a condition is satisfied. A waiting thread typically combines a condition variable with a mutex and must re-check the condition after waking up; being woken up does not by itself prove the expected condition still holds.

### 9.4. Semaphore

A semaphore maintains a synchronization counter to limit the number of access permits or signal the number of available resource units/events. For example, a semaphore with a maximum value of 8 can limit the number of concurrent tasks accessing a pool of resources.

### 9.5. Read-Write Lock and Barrier

- **Read-write lock:** allows multiple concurrent readers while writes require exclusive access according to lock rules.
- **Barrier:** requires threads in a group to wait until enough members reach a synchronization point.

### 9.6. Message Passing

Instead of writing together to shared data, threads can send messages via queues or communication channels. This approach helps clarify the sender, receiver, and data ownership, though it still requires rules for ordering, queue capacity, backpressure, and message lifecycle.

No single synchronization mechanism fits every situation. Mutexes are simple for critical sections; atomics are useful for small operations; message passing fits when separating state ownership. Choose a mechanism based on the data, access frequency, and performance requirements.

## 10. Common Concurrency Bugs

| Bug | Meaning | Example |
| --- | --- | --- |
| **Race condition** | Result depends on the order or timing of operations. | Two requests update the same state without coordination. |
| **Data race** | Concurrent memory accesses involving a write without required synchronization. | One thread writes a variable while another reads it without guarantees. |
| **Deadlock** | Threads wait on each other in a cycle so none can progress. | A holds lock X waiting for Y; B holds Y waiting for X. |
| **Starvation** | A thread is repeatedly denied resources or execution opportunities. | A low-priority thread is starved of resources by other threads. |
| **Livelock** | Threads remain active but continually react to each other without making useful progress. | Two parties continuously yield to each other and retry. |
| **Priority inversion** | A high-priority thread must wait for a resource held by a low-priority thread while medium-priority threads interfere. | Real-time task waiting on a mutex. |
| **False sharing** | Threads modify different data that reside on the same cache line, causing cache contention. | Independent counters placed adjacent in memory. |

Deadlock example:

```text
Thread A:
    lock(X)
    lock(Y)

Thread B:
    lock(Y)
    lock(X)
```

If A holds X and waits for Y, while B holds Y and waits for X, both can wait indefinitely. A common mitigation is to **enforce a consistent lock acquisition order** across all execution paths, or redesign to reduce the number of locks held simultaneously.

## 11. Lifecycle of a Thread

A thread typically goes through these general stages:

1. **Created:** management structures and initial context are created.
2. **Ready:** eligible to be granted CPU time by the scheduler.
3. **Running:** executing instructions on the CPU.
4. **Blocked / Waiting:** waiting for I/O, a lock, an event, or a condition.
5. **Ready again:** the wait condition is satisfied and the thread can resume running.
6. **Terminating:** finishes its work function, is requested to cancel, or encounters an unrecoverable error.
7. **Terminated / joined / resources reclaimed:** exit status is recorded and thread management resources are reclaimed according to environment rules.

Actual state names and counts depend on the system. Some runtimes represent multiple distinct waiting states; some APIs use joinable/detached states to manage exit status collection.

### 11.1. Creating and Starting a Thread

When creating a thread, the system/runtime typically needs to set up a stack, initial state, work function or entry point, and scheduler information. Thread creation can fail due to resource exhaustion, exceeding system limits, or improper configuration.

A program should handle failure to create a thread. It should not assume thread creation requests always succeed, especially when the number of tasks scales with input data.

### 11.2. Waiting for a Thread to Complete (Join)

One thread can wait for another thread to finish to collect its status or result. This mechanism is commonly called **join**.

Example:

```text
worker = create_thread(process_batch, batch)
result = wait_for_thread_completion(worker)
combine(result)
```

Join creates a synchronization point: after waiting successfully, the caller knows the other thread has finished per the API contract. If waiting on a thread stuck indefinitely, the calling thread may also block; therefore systems need timeouts or cancellation mechanisms if the problem requires them.

### 11.3. Detached Threads or Threads Without Result Collection

Some APIs allow marking a thread so it does not need to be explicitly joined; exit resources are reclaimed according to platform rules. This is called detached or equivalent. That does not mean the thread can continue accessing process resources after the process itself has exited.

Detached threads are suitable for background work with a clearly managed lifecycle, but error reporting and monitoring mechanisms are needed; otherwise, failures in background threads may go unnoticed.

### 11.4. Cancelling and Terminating a Thread

Thread cancellation must be designed carefully. If stopped at an arbitrary point, a thread might be holding a lock, partially updating data, or owning unclosed resources.

Designs generally prefer **cooperative cancellation**:

- The manager sets a flag or sends a cancellation signal.
- The thread checks the request at safe points.
- The thread stops accepting new work.
- The thread completes or rolls back in-progress work per contract.
- The thread releases resources and reports termination.

Not every environment supports safe cancellation at any instruction. Forced mechanisms can leave shared state inconsistent or leave resources locked.

## 12. Example: Processing a Batch of Work with Multiple Threads

Suppose an application needs to process 1,000 records. One way to organize this is to split the data into batches, assign them to a group of workers, and aggregate the results.

```text
records = load_records()
batches = split_into_batches(records, batch_size)
results = create_result_slots(batches.count)

for each batch in batches:
    submit_task(worker_pool, process_batch, batch, results)

wait_until_all_tasks_complete()
report = combine(results)
write_report(report)
```

This example describes a **worker pool**: a number of threads are created and reused instead of creating a new thread for every record. The pool helps control thread count and bound resources. Batch splitting and aggregation must ensure workers do not overwrite the same data regions without synchronization.

### 12.1. What Happens When a Worker Fails?

You need to define:

- Can the worker retry the job?
- Are partial results retained?
- Does the job have external side effects such as writing to a database or sending messages?
- When one worker fails, do other workers continue or get cancelled?
- Who is responsible for collecting errors and releasing resources?

If each worker updates its own result slot, aggregating after all complete can be simpler than having multiple workers modify a single total variable. Designing data to minimize sharing generally reduces lock needs and race risks.

## 13. Performance and Overhead When Using Multiple Threads

Adding threads can increase throughput when work can be divided and spare processing resources exist. However, gains are limited by:

- Creation, management, and context-switching overhead.
- Synchronization and lock contention.
- Memory and cache bandwidth.
- I/O or external services that are already bottlenecks.
- Logical CPU count and scheduler policies.
- Sequential work that cannot be parallelized.

For example, if 90% of execution time can be parallelized and 10% must remain sequential, increasing the number of CPUs cannot speed up the whole job infinitely. The sequential portion remains a bound. Furthermore, splitting into too many tiny threads can cause orchestration overhead to outweigh computational gains.

### 13.1. Thread Pools and Thread Count Limits

A thread pool maintains a set of worker threads to take on multiple jobs. Pools avoid repeatedly creating/destroying threads and control concurrency levels.

Pool sizing should be based on workload type:

- CPU-bound work typically considers logical CPU count and the parallelizable portion of work.
- I/O-bound work may have many waiting tasks, yet creating too many threads still consumes memory and management overhead.
- Work bounded by external services needs backpressure to avoid sending too many concurrent requests.

There is no optimal thread count for every application. You need to measure under realistic load and monitor queues, wait times, throughput, latency, and RAM.

### 13.2. When Are More Threads Not Needed?

If work is primarily waiting on I/O, an event loop or asynchronous tasks may fit better than one OS thread per connection. If shared data needs are complex and computation is not large enough, a single simple thread may be easier to verify and achieve better performance.

Choosing threads should be based on real needs: separating independent work, utilizing parallel CPUs, isolating blocking operations, or meeting deadlines. Do not create threads merely because a program has many features.

## 14. Observing and Diagnosing Thread-Related Issues

| Symptom | What to check | Diagnostic question |
| --- | --- | --- |
| Low CPU, work not progressing | Wait states, I/O, locks, and dependencies | What are the threads waiting on? |
| High CPU, low throughput | Loops, lock contention, context switches | Is the CPU doing useful work or dispatching/retrying? |
| Thread count continuously rising | Thread creation, pools, task lifecycle | Are any threads failing to terminate or leaking? |
| Wrong results as concurrency increases | Race conditions, data races, memory ordering | How is shared data protected? |
| A thread waits indefinitely | Deadlock, unnotified condition, I/O without timeout | Who should wake the thread, and can the condition occur? |
| Sudden p99 spike | GC/runtime pauses, locks, scheduler, I/O | Are pauses or background tasks coinciding? |
| Process does not exit | Background workers, infinite joins, unclosed handles | Which threads are still alive and why haven't they exited? |

Observability tools can display thread IDs, states, stack traces, CPU time, wait times, and held locks. When analyzing, cross-reference with code and shared resources; looking only at thread count is insufficient to explain root causes.

### 14.1. Reading Multi-Thread Stacks

A stack snapshot can show:

- Which threads are running computation.
- Which threads are waiting on I/O or timers.
- Which threads are waiting on a mutex or condition.
- Whether threads are waiting on each other in a cycle.
- Whether the main thread is waiting for a worker to finish.

A single snapshot is only state at one instant. To confirm a deadlock or prolonged stall, multiple snapshots over time and correlation of lock/progress state may be necessary.

## 15. Common Misconceptions

**"A process only has one stack."** No. In a multithreaded model, each thread typically has its own stack.

**"Threads in the same process have completely separate memory."** No. They typically share an address space and heap, so they can exchange data directly, though this also brings contention risks.

**"Each thread has its own copy of all program data."** No. PC, registers, stack, and TLS are typical private states; code and much process data are shared.

**"Multiple threads always run in parallel."** No. They may simply alternate on a single logical CPU; parallelism requires multiple processing resources running simultaneously.

**"The more threads you create, the faster it gets."** No. Management overhead, context switching, memory, and synchronization can degrade performance.

**"Coroutines and threads are the same thing."** No. Coroutines can suspend/resume under a runtime and map onto threads in various ways; they do not necessarily have dedicated OS threads.

**"Having a mutex means no more concurrency bugs."** No. You can lock the wrong scope, deadlock, suffer starvation, or have business ordering bugs even when individual data regions have locks.

**"Exiting a thread means the process also exits."** No. A process can continue while other threads remain active; specific rules when the main thread exits depend on the environment.

## 16. Self-Check Questions

**Scenario 1.** Two threads in the same process are executing two different functions. Why can one thread be paused and then resume at its exact previous position?

Because the system/runtime saves the thread's private context, including instruction position, register state, and required execution metadata; when rescheduled, the state is restored.

**Scenario 2.** Two threads have separate stacks. Can they modify the same object on the heap concurrently?

Yes. The heap typically belongs to the process's shared address space. Private stacks do not automatically make heap data private or safe; synchronization rules or clear ownership are required.

**Scenario 3.** A machine has one logical CPU, yet a program uses multiple threads. Does the program have concurrency?

It can. The scheduler alternates threads so multiple tasks make progress over time. However, they do not actually execute in parallel at the same instant on a single logical CPU.

**Scenario 4.** A worker pool has 100 threads, yet there are only 4 logical CPUs. Is increasing the thread count to 200 guaranteed to increase throughput?

No. You must consider whether work is CPU-bound or I/O-bound, wait levels, contention, switching overhead, memory, and external service limits. Only measuring realistic load determines the right point.

**Scenario 5.** A thread is cancelled while holding a mutex. What can happen?

If the cancellation mechanism does not guarantee lock release, other threads may wait indefinitely. Designs should use cooperative cancellation and ensure locks/resources are released at safe points.

## Summary

A thread is an execution flow with a **private context**, typically consisting of a program counter, register state, stack, TLS, and scheduling metadata. Threads in the same process typically share code, heap, and many resources, enabling fast data exchange while requiring synchronization and data ownership management.

The scheduler decides which thread receives CPU time; a context switch saves and restores state so threads can take turns or run across multiple CPUs. It is important to distinguish OS threads from runtime-managed execution units, as well as concurrency from parallelism. When designing multithreading, identify which data is shared, how it is synchronized, the create/wait/cancel lifecycle of threads, and how to observe wait states or contention.

Understanding private execution context and shared resources is foundational for explaining how multithreaded programs work, why race conditions or deadlocks appear, and when adding threads actually improves performance.

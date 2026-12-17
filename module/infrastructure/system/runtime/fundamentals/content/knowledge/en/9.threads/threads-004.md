# One-to-One, Many-to-One, and Many-to-Many Mapping Between Thread Types

In a program, multiple units of work may need to execute concurrently: accepting connections, processing data, writing logs, updating the UI, or running background tasks. The system must decide how those units of work are mapped onto execution units that the operating system can schedule.

An important way to analyze this is to distinguish **threads managed by the runtime or program in user space** from **threads managed and scheduled by the operating system**. From there emerge three common mapping models: **one-to-one (1:1)**, **many-to-one (N:1)**, and **many-to-many (M:N)**.

This lesson belongs to the **Execution Threads** chapter of **RUNTIME_FUNDAMENTALS**. Here, "runtime" refers to the runtime of programs and software in general, not tied to a specific programming language. Concepts such as user-level thread, kernel thread, fiber, or green thread are used to describe execution roles, not proprietary names of a language.

## 1. First, Distinguish Process, Thread, and Task

These three concepts are related but not identical:

- **Process:** an execution context managed by the operating system, typically with its own address space and set of resources.
- **OS thread (kernel-supported thread):** an execution unit recognized and scheduled on the CPU by the kernel. Multiple OS threads can belong to the same process and share most of that process's resources.
- **Runtime-managed thread (user-level thread):** an execution unit created, scheduled, and switched by the runtime in user space. The operating system may not know each individual thread of this kind exists.
- **Task/job:** a high-level unit of work that needs to be executed. A task may run on one thread, be split into multiple steps, or migrate across multiple workers.

For example, a server has one process in which the runtime manages thousands of connection-handling tasks. Those tasks may be executed on a small pool of OS threads. Therefore:

**Process count ≠ OS thread count ≠ runtime thread count ≠ task count.**

In this lesson, for brevity:

- **U (user thread):** a thread managed by the runtime in user space.
- **K (kernel thread):** a thread that the operating system can schedule independently.

"User thread" here does not mean a thread running with user privileges as opposed to administrator privileges. It describes **who manages and schedules the thread**. Similarly, kernel thread does not mean application code runs inside the kernel; application code still typically runs in user mode on a thread scheduled by the kernel.

## 2. Why Is Mapping Needed Between the Two Thread Types?

The CPU executes threads that the operating system places on its run queue. Meanwhile, a program or runtime may want to create many lightweight execution units to organize work. A mechanism is needed to bridge the two layers:

1. The application or runtime creates work threads.
2. The runtime decides which threads run and which threads wait.
3. Runtime threads are mapped onto one or more OS threads.
4. The kernel schedules OS threads onto available logical CPUs.

This mapping affects:

- **Concurrency:** multiple tasks can coexist and make alternating progress.
- **Parallelism:** multiple threads can actually run at the same time across multiple logical CPUs.
- **Switching overhead:** who saves/restores execution state and switches from one thread to another.
- **Wait or blocking behavior:** whether an I/O operation blocks one thread or stalls many other threads.
- **Scalability:** whether the system utilizes multiple CPU cores.
- **Operational complexity:** synchronization, stacks, task cancellation, signals, and thread observability.

No model is optimal for every workload. The right model depends on workload characteristics, runtime implementation, operating system properties, and requirements for latency, throughput, and resources.

## 3. One-to-One Model (1:1)

In the **1:1** model, each thread created by the application corresponds to one OS thread:

```text
User/runtime threads       Kernel threads

       U1  -------------------- K1
       U2  -------------------- K2
       U3  -------------------- K3
       U4  -------------------- K4
```

Each application thread has a corresponding kernel thread for the operating system to schedule. When U2 needs to wait on a blocking operation, K2 may be blocked; threads K1, K3, and K4 can still be scheduled if they are ready and CPU resources are available.

### 3.1. How It Works

1. The runtime or OS API requests thread creation.
2. The operating system creates a kernel thread and sets up the necessary state.
3. The runtime binds the application thread to that kernel thread.
4. The kernel schedules each kernel thread onto logical CPUs.
5. When a thread waits on I/O, sleeps, or blocks, the kernel can schedule another thread.

In many systems, switching between kernel threads has overhead because it goes through operating system mechanisms and can involve context switches, stack management, memory, and scheduling. Specific cost levels depend on the OS and implementation; one should not treat every thread switch as having a fixed number.

### 3.2. Advantages

- **Multi-core utilization:** multiple kernel threads can run in parallel on multiple logical CPUs.
- **Isolation on blocking:** a blocked thread usually does not automatically block other threads in the same process.
- **Natural OS integration:** operating system tools can typically observe, schedule, and manage each kernel thread.
- **Relatively direct model:** easy to correlate application threads with units scheduled by the kernel.

### 3.3. Trade-offs

- Each thread typically incurs resource costs for kernel bookkeeping, stacks, and management structures.
- Creating too many threads can increase memory usage, scheduling overhead, and context switches.
- Useful concurrent thread counts may be limited by system resources or OS policies.
- Synchronizing shared data across multiple threads still requires mutexes, atomics, or appropriate mechanisms.

1:1 often fits when thread counts are moderate, true parallelism is needed, or predictable blocking behavior is desired. However, if each connection spawns a dedicated thread and connection counts grow very large, the system may need to cap thread counts or move to another dispatch model.

## 4. Many-to-One Model (N:1)

In the **N:1** model, multiple runtime-managed threads are multiplexed onto **one kernel thread**:

```text
User/runtime threads       Kernel threads

       U1  ---+
       U2  ---+
       U3  ---+---------------- K1
       U4  ---+
       U5  ---+
```

The runtime itself manages the execution schedule of U1, U2, U3... on the same thread K1. When U1 yields or waits via a mechanism controlled by the runtime, the runtime can switch to U2 without creating additional kernel threads.

### 4.1. How It Works

1. The runtime creates multiple user-level threads, each with its own execution state per the implementation.
2. The runtime maintains a queue of ready threads.
3. A user-space scheduler selects the next thread.
4. The runtime saves the current thread's state and switches to the selected thread.
5. The kernel only sees K1; it does not know whether U1 or U2 is being selected by the runtime inside K1.

Switching between user threads can be faster than switching kernel threads in some implementations because the runtime directly controls state and scheduling. However, this is not an absolute guarantee: stack management, synchronization, caches, and runtime mechanisms still carry costs.

### 4.2. Advantages

- Large numbers of lightweight threads can be created with lower management cost than creating a kernel thread for each.
- The user-space scheduler can be tailored to application characteristics.
- Thread switching may avoid kernel calls if only switching user-space state.
- The runtime can integrate scheduling with coroutines, tasks, and event queues.

### 4.3. Critical Limitations

**One kernel thread is a parallelism ceiling.** Even with many user threads, at any instant only one thread in that group can run on K1. The model still supports concurrency via interleaving, but it cannot leverage multiple CPU cores to run user threads in the same group simultaneously.

**A blocking system call can block everything.** If U1 performs an OS operation that blocks K1, the runtime has no chance to run U2, U3... until K1 is woken up. Other user threads can stall even though they do not need to wait on that operation themselves.

A runtime can mitigate this issue by:

- Using non-blocking I/O and event notifications.
- Offloading blocking operations to an auxiliary pool of kernel threads.
- Allowing user threads to yield only at controlled points.
- Using async or continuation mechanisms to represent waiting work.

These workarounds may add kernel threads for I/O or workers, at which point the overall system is no longer a pure N:1 model.

### 4.4. Example

Suppose a runtime has 1,000 user threads handling network requests. If all map to one kernel thread and each request uses non-blocking I/O, the runtime can alternate progress across many requests. However, if one user thread calls a blocking file read on K1, the entire group can stall along with it.

N:1 can suit constrained environments, applications with short tasks and controlled yielding, or a single-threaded runtime needing many lightweight work units. It is poorly suited if CPU-bound demands require running in parallel across multiple cores.

## 5. Many-to-Many Model (M:N)

In the **M:N** model, multiple user-level threads are multiplexed onto a pool of kernel threads. The runtime manages user threads and distributes them onto the kernel thread pool; the kernel continues scheduling kernel threads onto CPUs:

```text
User/runtime threads       Kernel threads

       U1  ---+
       U2  ---+------------- K1
       U3  ---+
                             
       U4  ---+------------- K2
       U5  ---+
       U6  ---+------------- K3
       U7  ---+
```

Here, many Us can be distributed across K1, K2, and K3. The number of user threads can exceed the number of kernel threads; a waiting user thread can be swapped out by the runtime for another user thread on an available kernel thread.

### 5.1. How It Works

1. The runtime creates and manages a set of user-level threads.
2. The runtime maintains queues or states of user threads: ready, running, waiting, blocked, or completed.
3. The runtime has a pool of kernel threads backing execution.
4. The scheduler distributes ready user threads onto available kernel threads.
5. The kernel schedules kernel threads onto logical CPUs.
6. When a user thread waits via a mechanism recognized by the runtime, the runtime can let the kernel thread run another user thread.
7. When one kernel thread is blocked by an operation not transformed by the runtime, other kernel threads can still continue executing remaining user threads.

### 5.2. Advantages

- **Combines large numbers of lightweight tasks with multi-core parallelism:** many user threads can be distributed across multiple kernel threads.
- **Better resource utilization:** one waiting user thread does not leave a kernel thread idle if the runtime can switch to other work.
- **User-space schedule control:** the runtime can apply priorities, task groups, or workload-specific policies.
- **Decouples task count from kernel thread count:** no need to create one kernel thread per unit of work.

### 5.3. Trade-offs and Complexity

- The runtime must coordinate two scheduler layers: the user-space scheduler and the kernel scheduler.
- State must be handled when user threads block, wake up, are cancelled, or migrate across kernel threads.
- Synchronization primitives, thread-local state, signals, and OS APIs may carry assumptions tied to kernel threads; the runtime must ensure proper semantics.
- Debuggers, profilers, and observability tools may need to map user threads to kernel threads over time.
- Too few kernel threads can cause bottlenecks; too many can negate resource benefits.
- If a kernel thread is blocked on an operation uncontrolled by the runtime, pool execution capacity drops.

M:N can deliver strong scalability, yet it is not automatically faster than 1:1. Results depend on the scheduler, workload, blocking behavior, CPU count, task duration, and synchronization overhead.

## 6. Comparing the Three Models

| Criterion | 1:1 | N:1 | M:N |
| --- | --- | --- | --- |
| Mapping | Each user/application thread has one kernel thread | Multiple user threads use one kernel thread | Multiple user threads use a pool of kernel threads |
| Kernel units created | Equal to application thread count | One for the entire group | A pool, typically fewer than user thread count |
| Multi-core parallelism | Possible, given multiple kernel threads and resources | No for a group with only one kernel thread | Possible across multiple kernel threads |
| Blocking syscall | Usually blocks only the corresponding kernel thread | Can block the entire group of user threads | May only tie up one kernel worker; runtime needs to detect/dispatch properly |
| User thread switching cost | Typically tied to kernel thread mechanisms | Can be low in user space | Can be low for user thread switches; adds two-layer coordination cost |
| Count of lightweight tasks | Practically bounded by kernel thread resources | Can be very large | Can be very large |
| Runtime complexity | Relatively simpler at the mapping layer | User-space scheduler must manage blocking | Scheduler and kernel integration are more complex |
| Suitable scenarios | Independent threads needing parallelism and natural blocking | Lightweight work, yielding, single-kernel-thread environments | Many lightweight tasks needing multi-core utilization and blocking management |

### Visualizing Concurrent Execution Capability

```mermaid
flowchart TB
    subgraph A["1:1"]
        A1["U1 → K1"] --> AC1["CPU 1"]
        A2["U2 → K2"] --> AC2["CPU 2"]
    end
    subgraph B["N:1"]
        B1["U1, U2, U3, U4"] --> BK["K1"]
        BK --> BC["One CPU at a time"]
    end
    subgraph C["M:N"]
        C1["U1, U2, U3, U4, U5"] --> CK1["K1"]
        C1 --> CK2["K2"]
        CK1 --> CC1["CPU 1"]
        CK2 --> CC2["CPU 2"]
    end
```

The diagram only illustrates distribution capability. In practice, a kernel thread can move to another CPU per the kernel schedule, and a user thread can run sequentially on different kernel threads if the runtime supports migration.

## 7. Blocking, Non-Blocking, and Yield Points

Whether one thread waiting drags other threads to a halt is a crucial difference across models.

### 7.1. Blocking Operation

A blocking operation forces the calling thread to wait until the condition completes or is cancelled/times out. Examples:

- Reading data from a socket that has no data yet.
- Waiting for a mutex currently held.
- Waiting for a child process to exit.
- Reading a device or file synchronously.

In 1:1, the kernel knows which thread is waiting and can schedule another kernel thread. In N:1, if the operation blocks the sole kernel thread, all user threads on it can stop. In M:N, if the runtime can detect and transition the wait state properly, other kernel threads can run other work; however, a blocking syscall uncontrolled by the runtime can still tie up one worker.

### 7.2. Non-Blocking and Asynchronous I/O

With non-blocking I/O, an operation can return immediately if data is not ready. The program registers interest in the event and continues other work. When the system signals the event, the runtime puts the corresponding task back onto the ready queue.

Asynchronous I/O describes a mechanism where completion is notified later, though implementations may use kernel facilities, worker threads, or a combination. **Async does not mean threadless, nor does it automatically mean parallel.**

### 7.3. Cooperative and Preemptive Scheduling

- **Cooperative scheduling:** user threads voluntarily yield at designed points, such as when waiting on I/O or calling yield. A task running CPU work for too long without yielding can starve other tasks.
- **Preemptive scheduling:** the operating system or scheduler can pause a running thread so another thread can execute. Kernel threads are typically scheduled preemptively by the OS; user-space runtimes may have their own preemption mechanisms if supported.

One should not assume every user-level thread is cooperative or every kernel thread has an identical preemption policy. You must examine the actual model of the runtime and platform.

## 8. Two-Layer Scheduler in the M:N Model

M:N involves two scheduling decisions:

1. **User scheduler:** chooses which user thread runs on a kernel thread.
2. **Kernel scheduler:** chooses which kernel thread runs on a logical CPU.

The two layers have different goals and information. The user scheduler understands task state, business priorities, or application queues. The kernel scheduler understands CPU capacity, OS priority, kernel wait states, and system resources.

For example, a runtime may have 10,000 user threads yet maintain only 8 kernel threads on a machine allocating 8 logical CPUs to the process. If 3 kernel threads block on operations not transformed by the runtime, only 5 workers remain to run other user threads until a worker wakes up. A runtime might add workers or offload blocking operations to another pool, though this needs limits to avoid creating too many threads.

### Some User Scheduler Policies

- **FIFO:** runs tasks in the order they become ready.
- **Round-robin:** divides execution turns among tasks, usually with a quantum or yield points.
- **Work stealing:** idle workers pull tasks from another worker's queue to balance load.
- **Priority-based:** prioritizes critical task groups, needing care to avoid starvation of lower-priority groups.
- **Deadline-aware:** accounts for completion deadlines, useful for systems needing timely responses.

These policies can be combined; not every runtime implements all of them.

## 9. Stack, Thread State, and Thread-Local Data

Each execution unit needs to maintain state so it can pause and resume. State typically involves:

- Instruction pointer or execution continuation position.
- Registers to save/restore per conventions.
- Stack or equivalent state to hold function calls and local variables.
- Wait, cancellation, priority states, and scheduler metadata.
- Thread-attached data, if the model supports it.

### 9.1. User Thread Stacks

In 1:1, each kernel thread typically has a private stack per OS/runtime mechanisms. In N:1 and M:N, each user thread also needs stack state or an equivalent state-saving mechanism; the runtime may allocate smaller stacks, grow/shrink them under its own strategy, or use continuation representations.

Small stacks save memory when there are many lightweight tasks, yet stack overflow and expansion strategies must be controlled. One should not assume all user threads have independent stacks in the exact same way.

### 9.2. Thread-Local Storage (TLS)

**Thread-local storage** is data bound to an execution thread per platform semantics. In the 1:1 model, TLS typically binds to the kernel thread. In runtimes with user threads, distinguish:

- **Kernel-thread-local:** data bound to the worker/kernel thread.
- **User-task-local:** data that must follow the user thread when it migrates from one worker to another.

If the runtime migrates a user thread across multiple kernel threads yet the application stores business state in kernel TLS, that data may not follow the user thread. The runtime needs to provide task-local/context-local mechanisms if state must stay with the task.

For example, a request ID needs to stay with a request across multiple yields. If stored only in worker TLS, the request might resume on another worker and observe the wrong ID or find no value. This is one of the key differences when moving from a 1:1 model to M:N or task-scheduling models.

## 10. Synchronization and Shared Data

Thread mapping does not automatically eliminate race conditions. Whether 1:1, N:1, or M:N, multiple execution units can access the same state:

- Two kernel threads can run in parallel on two CPUs.
- Two user threads in N:1 can alternate and interleave at yield points.
- In M:N, user threads can run in parallel if distributed across multiple kernel threads.

Therefore, suitable synchronization primitives must be used: mutexes, semaphores, condition variables, atomic operations, or message passing. With M:N, primitives may need to be compatible with user threads migrating across workers. A blocking kernel mutex wait could block a kernel worker; a runtime-aware lock can move the user thread to a waiting state and free the worker for another task.

### Avoiding Holding Locks Across Long Waits

Example:

```text
lock(shared_state)
    update part of state
    wait for network response
    update remaining part
unlock(shared_state)
```

If waiting on the network takes a long time while holding the lock, other threads needing `shared_state` can be blocked. Critical sections should be kept short, I/O separated from shared updates, or a messaging model used to transfer data ownership.

Locks cannot always be eliminated, but you must clearly establish:

- Which thread owns the lock.
- Whether the lock can be held across yields/blocking.
- Whether the runtime recognizes wait operations.
- If a task is cancelled or fails, how locks and resources are released.

## 11. When to Consider Each Model?

| Workload characteristics | Model worth considering | Reason |
|---|---|---|
| Moderate thread count, independent work, needs parallelism | 1:1 | Kernel schedules each thread; blocking isolation is relatively natural |
| Many very lightweight tasks, frequent yielding, one worker suffices | N:1 | Reduces kernel thread count and can make user thread switching cheap |
| Very high concurrent task count, needs multi-core utilization | M:N | Decouples user thread count from the kernel thread pool |
| Blocking I/O cannot be made async, needs per-thread isolation | 1:1 or M:N with a blocking-handler pool | Limits the impact of blocking operations |
| Embedded systems or resource-constrained environments | Depends on scheduler/runtime; N:1 or custom task mechanisms may fit | Must weigh CPU, stack, deadlines, and RTOS capabilities |
| CPU-bound load needing parallelism | Multiple kernel threads; 1:1 or M:N | A single kernel thread cannot run in parallel across multiple cores |

These are analytical suggestions, not rigid selection rules. You need to measure with realistic workloads, including I/O wait time, CPU time, stack size, concurrent task count, and synchronization cost.

## 12. Common Confusions

**"Many user threads mean running in parallel across multiple CPUs."** Incorrect for N:1. Many user threads can alternate, yet there is only one kernel thread for that group.

**"One blocked kernel thread always blocks the entire process."** Incorrect. In 1:1, other kernel threads of the process can still run. In M:N, other kernel workers can still run other user threads if the runtime has appropriate dispatching capability.

**"M:N is always faster than 1:1."** Incorrect. M:N has scheduler, migration, synchronization, and OS integration overhead. It can suit workloads with many lightweight tasks, yet results depend on implementation.

**"A user thread is a process."** Incorrect. A user thread is an execution unit managed by a runtime; many user threads can reside within one process.

**"Async I/O and M:N are the same concept."** Incorrect. Async I/O is a way to organize I/O operations; M:N is a way to map user threads onto kernel threads. A runtime can use async I/O in 1:1, N:1, or M:N.

**"TLS always follows a task when it moves between workers."** Incorrect. TLS typically binds to the kernel thread; if data must follow the user task, task-local/context-local per the runtime contract is needed.

## 13. Self-Check

**Question 1.** A process has 500 user threads yet only one kernel thread. Can it run two user threads simultaneously on two CPUs?

**Answer:** No, not in a pure N:1 model. The runtime has only one backing kernel thread, so user threads in the group take turns on one kernel-scheduled thread.

**Question 2.** In a 1:1 model, one thread waits on a blocking socket read. Do other threads in the same process necessarily stop?

**Answer:** No. The corresponding kernel thread may block while the kernel continues scheduling other ready threads.

**Question 3.** Can M:N both create many user threads and cap the number of kernel threads?

**Answer:** Yes. That is the primary goal of the model: the runtime manages many user threads and distributes them across a pool of kernel threads.

**Question 4.** Why can a blocking operation unrecognized by the runtime reduce the capacity of an M:N pool?

**Answer:** Because the kernel thread executing that operation may block and cannot run other user threads until woken up. If multiple workers block simultaneously, the pool has less execution capacity left.

**Question 5.** Is a request ID stored in worker TLS guaranteed to follow a user thread when the runtime moves it to another worker?

**Answer:** No. TLS may bind to the kernel worker; task-local/context-local is needed if data must stay with the user task.

**Question 6.** Is an application using an event loop and multiple worker kernel threads necessarily an N:1 model?

**Answer:** No. An event loop is an event-dispatching mechanism; thread mapping depends on how the runtime organizes execution units and workers. If many user tasks run across a pool of kernel threads, that part is closer to M:N or a similar pool model.

**Key takeaway:** **1:1** binds each application thread to one kernel thread; **N:1** multiplexes multiple user threads onto one kernel thread, yielding no multi-core parallelism for that group and vulnerability to blocking; **M:N** multiplexes multiple user threads onto a pool of kernel threads, combining lightweight task management with parallel execution capability at the cost of more complex scheduling and integration. Choosing properly requires examining workload, I/O, blocking, synchronization, resources, and how the runtime is actually implemented.

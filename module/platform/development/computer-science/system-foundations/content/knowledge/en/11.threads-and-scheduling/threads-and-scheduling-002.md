# User-Level Threads, Kernel-Level Threads, and Mapping Models

A process can perform multiple tasks nearly simultaneously: a user interface stays responsive while the program loads data, a server handles multiple requests, or an application computes across multiple CPU cores. To organize such activities, operating systems and runtime libraries use **threads**.

There are two important perspectives on threads. A **user-level thread** is managed by a library or runtime environment in user space. A **kernel-level thread** is recognized and managed by the kernel as a schedulable unit of execution. The two types of threads can be combined under several mapping models; how they are combined determines parallel execution capability, the impact of blocking operations, and thread management overhead.

This topic bridges the concept of processes with the CPU scheduler. Understanding mapping models helps explain why some programs can create huge numbers of lightweight tasks, why a blocking system call can affect other threads, and why the number of threads an application creates does not necessarily equal the number of existing kernel threads.

## 1. Recap: Processes and Threads

A **process** is an execution environment managed by the operating system, typically having an address space and resources such as open files, sockets, a working directory, and security credentials. A **thread** is an execution flow of control inside a process.

Threads belonging to the same process typically share:

- Program code and global data segments.
- The heap and shared memory-mapped regions.
- Process-level resources such as the open file table or sockets, depending on the operating system.

Each thread needs its own execution state:

- A *program counter* or next instruction location.
- CPU registers and status flags.
- A private *stack* to store local variables, parameters, and return addresses.
- Scheduling state, priority level, and related synchronization information.

For example, a desktop application might use one thread to handle the UI and another thread to load data. Both threads access the application's data, but each thread has its own execution position and private stack. Because they share memory, the program must coordinate access to shared data using mutexes, semaphores, condition variables, or other appropriate synchronization primitives.

## 2. User-Level Threads (ULT)

A **user-level thread (ULT)** is a thread managed by a thread library or runtime in user space. The library can create, destroy, switch, and schedule ULTs without requiring the kernel to create a separate kernel thread object for each ULT.

The kernel is generally unaware of individual ULTs. From the kernel's perspective, it only sees one or a few kernel threads executing the process's code. When the library switches from ULT A to ULT B on the same kernel thread, saving and restoring ULT context can occur entirely in user space.

A ULT library typically has to manage:

- The CPU context needed to pause and resume each ULT.
- The stack and state of each ULT.
- Queues of ready, waiting, or terminated ULTs.
- The policy for selecting the next ULT.
- Synchronization mechanisms and coordination with I/O operations.

### Advantages of ULTs

- **Fast creation and termination:** the library can manage many operations without creating a corresponding kernel thread for each one.
- **Lightweight switching:** switching between two ULTs running on the same kernel thread generally avoids a kernel-scheduled context switch between two kernel threads.
- **Policy control:** the runtime can choose a scheduling policy tailored to the application, such as prioritizing interactive tasks or time-slicing small tasks.
- **Support for large task counts:** each ULT still needs management structures and a stack, but the overhead can be lower than creating a full kernel thread for every task.

### Limitations of ULTs

- **The kernel does not individually schedule ULTs:** the kernel only allocates CPU time to the underlying kernel thread. If a process has only one kernel thread, its ULTs cannot run in parallel across multiple CPU cores.
- **A blocking operation can block the whole group:** in a model where multiple ULTs share one KLT, if one ULT makes a blocking system call and the KLT blocks, the other ULTs on that KLT cannot run during the wait.
- **Complex kernel coordination:** the library must handle signals, I/O, and wait states so the kernel does not stall the entire ULT group.
- **Cannot exploit multi-core parallelism in a pure many-to-one model:** parallel execution requires multiple backing kernel threads or another execution mechanism.

Some runtimes mitigate the impact of blocking operations using asynchronous I/O, non-blocking operations, or a pool of multiple kernel threads to run ULTs. These solutions are platform-dependent and do not eliminate all coordination overhead.

## 3. Kernel-Level Threads (KLT)

A **kernel-level thread (KLT)** is a thread managed and recognized by the kernel. The kernel maintains the information needed to schedule, suspend, resume, and terminate the thread. When a KLT is ready to run, the kernel scheduler can select it to execute on a logical CPU.

In the KLT model, the kernel is aware of each thread in the process. Therefore, if one KLT is blocked waiting on I/O, the kernel can still schedule another KLT belonging to the same process if that thread is ready.

### Advantages of KLTs

- **Independent scheduling:** the kernel can select each KLT without relying on a single user-space ULT scheduler inside the process.
- **Parallel execution support:** multiple KLTs of the same process can run simultaneously on multiple CPU cores if the system has available resources and an appropriate schedule.
- **Localized blocking:** a KLT waiting on an I/O operation does not inherently prevent other KLTs of the process from continuing to run.
- **Integration with OS mechanisms:** the kernel can apply priorities, scheduling policies, signals, and accounting to individual KLTs.

### Limitations of KLTs

- Creating and destroying threads typically involves the kernel, incurring higher management overhead than pure user-space ULT switching.
- Each KLT consumes kernel resources and execution resources such as a stack; creating too many KLTs can increase memory usage, scheduling overhead, and CPU contention.
- Context switching between KLTs typically passes through the kernel and can incur higher overhead than switching between ULTs on the same KLT.

On modern Linux, the common model for the pthreads library is one-to-one: each POSIX thread maps to a kernel thread. The Linux kernel schedules those thread entities. On other operating systems, the internal organization may differ even when applications use a similar threading API.

## 4. ULT-to-KLT Mapping Models

A program can have many ULTs, many KLTs, or both. The **mapping model** describes how ULTs are paired with KLTs for execution.

### 4.1. Many-to-One Model

Many ULTs are mapped onto a single KLT:

    ULT A ─┐
    ULT B ─┼────> KLT 1 ─────> CPU
    ULT C ─┘

The ULT library itself chooses which thread runs on that single KLT. Switching between ULTs can be fast because the library saves and restores context on its own.

**Advantages:**

- Simple ULT management in user space.
- ULT switching can occur without kernel involvement.
- Can create many ULTs at low cost.

**Limitations:**

- With only one KLT, only one ULT in the group executes on a CPU at a time; this model does not utilize multi-core parallelism.
- If one ULT performs a blocking system call that blocks the KLT, other ULTs relying on that KLT cannot run either.
- The kernel cannot independently schedule or distribute individual ULTs.

The many-to-one model suits environments where tasks are mostly non-blocking or the runtime controls waiting. It is unsuitable when a blocking operation can hold the single KLT for a long time.

### 4.2. One-to-One Model

Each ULT is mapped to one KLT:

    ULT A ─────> KLT 1 ─────> CPU 1
    ULT B ─────> KLT 2 ─────> CPU 2
    ULT C ─────> KLT 3 ─────> CPU 3

In the diagram, three KLTs can be scheduled across three logical CPUs if the machine has enough cores or logical CPUs and is not constrained by other policies. This enables parallelism; whether they actually execute simultaneously still depends on load and the scheduler.

**Advantages:**

- One KLT blocking does not necessarily stall other KLTs.
- The kernel schedules each thread and can distribute them across multiple cores.
- Relatively straightforward model that integrates cleanly with OS threading APIs and management facilities.

**Limitations:**

- Creating many threads means creating many KLTs, increasing kernel and memory overhead.
- Excessive thread counts can cause contention, frequent context switches, and degraded performance.
- Applications must carefully synchronize shared data because multiple KLTs can genuinely execute simultaneously.

The one-to-one model is widely used in modern operating systems. For example, Linux with NPTL maps pthreads using a one-to-one model.

### 4.3. Many-to-Many Model

Many ULTs are multiplexed across a set of KLTs whose count is less than or equal to the number of ULTs:

    ULT A ─┐        ┌────> KLT 1 ─────> CPU 1
    ULT B ─┼────────┤
    ULT C ─┤        └────> KLT 2 ─────> CPU 2
    ULT D ─┘

The runtime chooses which ULT runs on each KLT. The kernel schedules the KLTs, while the runtime manages the ULTs and assigns them to available KLTs. With multiple KLTs, multiple ULTs can run in parallel; if one KLT blocks, other ULTs can still run on other active KLTs.

**Advantages:**

- Can manage a large number of ULTs without creating a KLT for every ULT.
- Can exploit multiple CPU cores through multiple KLTs.
- The runtime controls ULT scheduling while the kernel distributes KLTs across CPUs.
- Can reduce the impact of a blocked KLT if other KLTs remain available to run ULTs.

**Limitations:**

- Coordination between the runtime and kernel is more complex.
- Must handle waiting ULTs, blocked KLTs, wakeups, and work redistribution.
- Harder to design, debug, and predict performance for than the simpler one-to-one model.

Some historical designs used mechanisms such as *scheduler activations* so the kernel could notify the runtime of scheduling and blocking events. Modern systems may use different mechanisms; scheduler activations should not be viewed as a mandatory component of every M:N implementation.

### 4.4. Two-Level Model

The two-level model is a variant of many-to-many that allows some ULTs to be **bound** to a specific KLT, while the remaining ULTs are flexibly scheduled over a shared pool of KLTs.

    ULT A ═════> KLT 1 ─────> CPU 1    (bound)

    ULT B ─┐
    ULT C ─┼────> KLT 2 ─────> CPU 2    (shared scheduling)
    ULT D ─┘

Binding can be useful when a thread needs a stable kernel identity, interacts with a specific OS API, or requires independent scheduling. Other ULTs remain multiplexed across the remaining KLTs.

The two-level model is not an architecture completely separate from many-to-many; it adds a bound-mapping option for selected threads. Level of support depends on the library and operating system.

## 5. Comparison Table of Mapping Models

| Model | ULT : KLT Relationship | Multi-Core Parallelism | When One Thread Blocks | Cost and Complexity |
|---|---|---|---|---|
| Many-to-One | Many ULTs on one KLT | No, via the single KLT | Can block all ULTs on that KLT | Lightweight ULTs; major limits on blocking and parallelism |
| One-to-One | Each ULT has one KLT | Possible | Other KLTs can still run | Kernel manages many KLTs; higher overhead at large thread counts |
| Many-to-Many | Many ULTs over a pool of KLTs | Possible if multiple KLTs exist | Other ULTs can run on active KLTs | Flexible, but runtime-kernel coordination is complex |
| Two-Level | Many-to-many, with ability to bind specific ULTs to KLTs | Possible | Depends on bound KLT and shared KLT pool | More flexible, but mapping management is complex |

No single model is always best for every program. The choice depends on task counts, I/O characteristics, parallelism needs, machine resources, and runtime capabilities.

## 6. What Happens When a Thread Performs a Blocking Operation?

An important distinction between models is how they react when a thread waits. Suppose a process has three tasks A, B, and C. Task A requests a disk read and the read call blocks until the data is ready.

### With Many-to-One

If A is running on the single KLT and the system call blocks that KLT, the kernel has no other KLT of the process on which to run B or C. Even though B and C are ready in the library's queue, they must wait until the single KLT wakes up.

### With One-to-One

If A has its own KLT and that KLT blocks, the kernel can continue scheduling the KLTs of B or C. A blocked task does not inherently prevent other threads of the same process from running.

### With Many-to-Many

If A blocks the KLT currently serving it, the runtime can schedule other ULTs onto remaining active KLTs. If the platform has a mechanism to detect and handle blocking events, the runtime can adjust the number of KLTs or scheduling decisions. Effectiveness depends on how the runtime coordinates with the kernel and the type of I/O operation.

This also explains why many modern runtimes use asynchronous I/O or a poller mechanism. Instead of keeping a kernel thread waiting for each operation, the runtime registers the event and continues running other tasks. When the data is ready, the runtime wakes up the corresponding task.

## 7. Concurrency and Parallelism

Two concepts often mentioned alongside threads are not synonymous:

- **Concurrency:** multiple tasks making overlapping progress within the same time period. A single-core CPU can still achieve concurrency by alternating between tasks.
- **Parallelism:** multiple tasks physically executing at the exact same instant on different CPU cores.

For example, a single CPU core can alternate between A, B, and C in time slices. Users observe the tasks making progress together, yet at any instant only one task executes on that core. On a multi-core machine, A can run on core 1 while B runs on core 2.

The many-to-one model can support concurrency among ULTs via switching inside the library, but a single KLT cannot execute multiple ULTs in parallel. One-to-one and many-to-many models can utilize multiple cores if multiple KLTs exist and tasks are actually ready.

Even with multiple threads, speed does not necessarily scale linearly with core count. Threads can contend over locks, caches, memory bandwidth, or I/O resources. Sequential portions of work and coordination overhead also limit speedup.

## 8. Examples from Popular Runtimes

An API name does not always reveal the underlying mapping model. We must distinguish the interface programmers call from how the runtime and kernel execute it.

### Pthreads on Linux

Pthreads is the POSIX standard threading API. The POSIX standard defines API behavior rather than mandating that every operating system use the same mapping model. On modern Linux, the pthreads library typically uses NPTL with a one-to-one model: each pthread corresponds to a kernel thread entity schedulable by the kernel.

### Goroutines in Go

Go provides goroutines to represent lightweight concurrent tasks. The Go runtime schedules many goroutines onto a set of OS threads. Conceptually, this is an M:N mapping, often described using the components G (goroutine), M (OS thread), and P (logical execution context required to run Go code).

Goroutines should not be equated with classical ULTs in every detail. The Go runtime has its own scheduler, system-call handling, network poller, and rules to prevent one blocking operation from stalling the entire process. Certain system calls or legacy operations may block an M; the runtime can use another M to keep running goroutines if a P and appropriate resources are available.

### Virtual Threads in Java

Modern Java virtual threads are scheduled by the JVM runtime onto platform threads, i.e., OS threads. Many virtual threads can be multiplexed onto a smaller number of platform threads, making this model also close to a many-to-many mapping. Details of *pinning* or yielding a carrier thread depend on the JVM version, operation type, and configuration.

These examples show that an application can expose a threading API at the language or runtime level while the mapping down to the kernel happens at a lower layer.

## 9. Scheduling at the User Level and Kernel Level

In a system with both ULTs and KLTs, two layers of decision-making can exist:

1. **User-level scheduler:** selects which ULT will run on an available KLT. It knows the application's logical tasks, runtime-level wait states, and can optimize for workload characteristics.
2. **Kernel scheduler:** selects which KLT runs on a logical CPU. It manages system-wide resources and balances kernel threads across multiple processes.

The two layers have different goals. The runtime may decide which goroutine should run next, but the kernel decides which OS thread is granted CPU time. A ULT can be ready at the runtime layer yet not run because its backing KLT has not been given CPU time by the kernel.

This also creates a coordination challenge: if the runtime assumes a KLT is idle while the kernel has blocked it, or if the runtime spawns too many KLTs, performance can suffer. The runtime must observe events, manage queues, and choose an appropriate KLT count.

## 10. Synchronization When Multiple Threads Share Data

Threads in the same process typically share global data and the heap. When multiple threads access the same variable, execution order can affect the result. This is the source of a **race condition**.

For example, a `counter` variable starts at 0. Two threads both perform an increment operation:

    counter = counter + 1

At the machine level, this operation may consist of reading the value, adding one, and writing it back. If both threads read 0 before either writes the result, both may write 1. The final result is 1 instead of 2. This is a *lost update*.

A mutex can protect the critical section:

    lock(mutex)
    counter = counter + 1
    unlock(mutex)

When one thread holds the mutex, another thread must wait until the lock is released. In a one-to-one model, the kernel can put the waiting KLT to sleep. In a ULT runtime, waiting on a lock may be managed by the runtime so the KLT can be yielded to another ULT. Implementation details depend on the synchronization library.

Key principles to remember:

- Shared data can be accessed from multiple threads and requires synchronization rules.
- Holding a lock too long reduces concurrency and can cause bottlenecks.
- Inconsistent nested locking can lead to deadlocks.
- *Atomic* variables and concurrent data structures can reduce the need for locks in some cases, but require understanding the language and architecture memory models.

## 11. Common Misconceptions

- **A ULT is not a separate process.** ULTs typically share the address space and resources of their containing process.
- **A KLT is not synonymous with a CPU core.** A KLT is an execution unit scheduled by the kernel; a single core can time-share multiple KLTs.
- **Many ULTs do not automatically mean parallel execution.** A many-to-one model has only one backing KLT, so it cannot run multiple ULTs simultaneously across multiple cores.
- **One blocked ULT does not always block all other threads.** The outcome depends on the mapping model and how the runtime handles blocking operations.
- **Pthreads does not mandate the same mapping model on every platform.** Modern Linux commonly uses one-to-one, but the POSIX API does not prescribe that implementation detail.
- **Concurrency and parallelism are different.** Alternating tasks creates concurrency; simultaneous execution across multiple cores is parallelism.
- **Creating more threads does not always make a program faster.** Scheduling overhead, synchronization, and resource contention can outweigh the benefits.

## 12. Self-Check

1. At what layer are ULTs managed, and what does the kernel see when multiple ULTs share a single KLT?
2. Why can a blocking system call stall all ULTs in a many-to-one model?
3. How does the one-to-one model support parallel execution, and what extra cost does it incur?
4. How does the many-to-many model combine the roles of the runtime and the kernel?
5. In what capability does the two-level model differ from many-to-many?
6. Why can the number of goroutines or virtual threads exceed the number of OS threads?
7. Distinguish concurrency and parallelism using single-core and multi-core machine examples.
8. Why do threads in the same process still need mutexes or synchronization mechanisms when updating shared data?

Once you can answer these questions, you can describe the roles of ULTs and KLTs, explain the four mapping models, predict the effect of blocking operations, and evaluate the trade-offs between management overhead, parallelism capability, and runtime control.

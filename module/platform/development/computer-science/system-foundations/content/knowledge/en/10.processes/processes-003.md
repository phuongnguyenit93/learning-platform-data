# Process Lifecycle and Running, Ready, and Waiting States

## What Is a Process?

When a user opens a browser, runs a command in a terminal, or starts a background service, the operating system creates and manages **processes**. A process is a running program together with the state and resources allocated to it by the operating system. A program file sitting on disk is only static code and data; once loaded and started, it becomes a process with its own execution context.

A process typically has:

- **Virtual address space:** the address range the process uses for instruction code, data, heap, and stack. The operating system and memory management unit map these addresses to RAM or backing storage regions.
- **CPU context:** program counter, registers, and processor state required to resume execution.
- **Operating system resources:** process identifier (PID), open files, sockets, access permissions, accounting information, signal handlers, and related kernel objects.
- **Management relationships:** information about the parent process, child processes, process group, or session, depending on the operating system.

The operating system uses processes as the unit of resource management and protection. Each process has its own address space under the standard model; one process cannot arbitrarily read or write another process's memory. When processes need to exchange data, they can use inter-process communication (*IPC*) mechanisms such as pipes, shared memory, message queues, sockets, or signals.

In the `COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS` module, the process lifecycle connects knowledge of the CPU, memory, operating system, I/O, and synchronization. A CPU executes only a limited number of threads at a time per core; the scheduler decides which process/thread runs; I/O operations can cause a process to wait; and the memory manager maintains address spaces and protection between processes.

## Distinguishing Program, Process, and Thread

These three concepts are related but not identical:

| Concept | Meaning | Example |
|---|---|---|
| Program | A stored collection of instructions and data, not necessarily running | A text editor's executable file |
| Process | An execution session managed by the operating system, with an address space and resources | An open instance of a text editor |
| Thread | A schedulable unit of execution within a process | An application's UI thread and background processing thread |

A process can have one or more threads. Threads within the same process typically share an address space and many resources such as open files, while each thread has its own stack, registers, and program counter. A process provides resource and protection boundaries; threads provide execution flows that can run concurrently or in parallel.

For example, a browser may use multiple processes for different tabs or components, while each process has multiple threads for UI, networking, decoding, and rendering. The exact structure depends on the product. Regardless of the model, the operating system still must track execution state and decide when a thread is granted the CPU.

## Basic Process State Model

A common textbook model describes the process lifecycle using five states: **New**, **Ready**, **Running**, **Waiting/Blocked**, and **Terminated**. This model helps explain the events that cause a process to start running, pause, wait for an event, or terminate.

~~~mermaid
stateDiagram-v2
    [*] --> New
    New --> Ready: Created and admitted to system
    Ready --> Running: Dispatched by scheduler
    Running --> Ready: Preempted / quantum expired
    Running --> Waiting: Waiting for I/O or event
    Waiting --> Ready: I/O / event completed
    Running --> Terminated: Exited or terminated
    Terminated --> [*]
~~~

The diagram is a conceptual model. Real operating systems may have additional states such as suspended, uninterruptible sleep, zombie, stopped, or other internal states. Furthermore, on multi-core CPUs, multiple threads can be in the Running state simultaneously, each on a different logical CPU.

### 1. New — Newly Created

New is the state in which a process has just been created but is not yet ready to execute on the CPU. The operating system is setting up the required management structures, such as identifier, protection information, address space, initial resources, and parent-child relationship.

Creating a process does not necessarily mean all of the program's memory pages are immediately loaded into RAM. Many operating systems use *demand paging*: code or data pages are brought into physical memory only when accessed. Therefore, creating a process and loading the entire program into RAM are two distinct steps.

After being initialized and admitted by the system, the process transitions to Ready to wait for CPU allocation. Some systems also have policies limiting process count or load, preventing a process from entering the schedulable set immediately.

### 2. Ready — Ready to Run

Ready means the process is eligible to continue execution but has not currently been assigned a CPU. It usually sits in a *ready queue* or an equivalent scheduler data structure.

A common point of confusion is that **Ready is not Waiting**. A Ready process is not waiting for I/O or an external event; it is only waiting for its turn to be served by the CPU. If the CPU is currently running another process, a Ready process can still be selected in the next scheduling turn.

For example, when a user opens more applications than there are CPU cores, threads can be in the Ready state simultaneously. The scheduler alternates CPU allocation according to priority policies, *time quantum* duration, or an appropriate algorithm.

### 3. Running — Currently Executing

Running means a thread of the process is currently executing on a CPU. In a single-CPU model, at most one thread runs on that CPU at any given time. On multi-core machines, multiple threads can genuinely run in parallel on different cores.

While Running, a thread may continue until completion, yield the CPU voluntarily, need to wait for an event, or have the CPU preempted by the scheduler. Operating systems commonly use timer interrupts, hardware events, and kernel entry points to regain control and perform scheduling.

A multithreaded process does not necessarily have a single Running state for the entire process. One thread may be running while another thread in the same process is waiting for a lock or I/O. Simplified process state models often use a single representative execution unit for explanation; real schedulers primarily schedule threads.

### 4. Waiting / Blocked — Waiting for an Event

Waiting (also called Blocked) means the process/thread cannot continue because it is waiting for an event or resource. It cannot make progress merely by being given the CPU at that moment.

Common causes include:

- waiting to read data from disk or a device;
- waiting for packets arriving on a socket;
- waiting for user input;
- waiting for a lock (*mutex*) or semaphore held by another thread;
- waiting for a child process to terminate;
- waiting for a timer or kernel event.

When the event occurs, the operating system wakes the process and moves it back to Ready. It does not necessarily transition straight to Running, because the CPU may currently be serving another thread.

For example, a program invokes a synchronous file read operation. If data is not yet available, the thread may block. Once the device completes the operation and the kernel receives notification, the thread is woken up, returns to Ready, and continues when the scheduler assigns it a CPU.

### 5. Terminated / Exit — Finished

Terminated means the process has finished executing, either by completing normally, calling an exit function, encountering an unrecoverable error, or being terminated by the system/administrator. The operating system reclaims most of the process's resources, such as its address space, memory, files, and related kernel objects.

However, some operating systems retain a small record of the process after it terminates so the parent process can read its exit code and termination status. On Unix-like systems, a child process that has terminated but whose status has not yet been collected by its parent is called a **zombie**. A zombie no longer executes and consumes no CPU; it holds an information entry in the process table until the parent calls `wait()`/`waitpid()` or the system handles it under the corresponding rules.

## Important State Transitions

The lifecycle is not a single linear path. A process may transition back and forth among Ready, Running, and Waiting many times before terminating. State transitions reflect interactions among the process, the scheduler, and system events.

### New → Ready: System Admits the Process

After the operating system creates the process structures and sets up initial context, the process is placed into the ready queue. It is now eligible to be selected to run, though it is not necessarily assigned a CPU immediately.

### Ready → Running: Dispatch

The short-term scheduler selects a Ready thread and the *dispatcher* switches the CPU to that thread. The operating system restores the necessary registers and context, switches back to the appropriate execution mode, and resumes from the saved program location.

The process of choosing a thread and switching the CPU is commonly referred to together as scheduling and dispatching. The scheduler decides **who** runs; the dispatcher performs the transfer of control to the chosen thread.

### Running → Ready: Preemption or Yielding the CPU

A running thread can return to Ready when:

- its time quantum expires in a time-sharing system;
- a higher-priority thread becomes ready and policy permits preemption;
- the thread voluntarily yields the CPU;
- the operating system needs to switch the CPU to another job.

When preempted, the thread does not lose progress. The operating system saves its context so it can resume later. The thread waits in Ready until dispatched again.

### Running → Waiting: Waiting for I/O or an Event

If a thread requests an operation that cannot complete immediately, such as reading data from a device or waiting for a lock, the operating system moves the thread to the waiting state. The CPU is freed to run another thread.

Not every I/O call blocks. Asynchronous I/O, non-blocking sockets, polling, or completion via callbacks/event loops can allow a thread to continue doing other work rather than transitioning to Waiting. Behavior depends on the API and I/O model.

### Waiting → Ready: Event Completes

When data arrives, I/O finishes, a lock is released, or the expected event occurs, the kernel wakes the thread. The thread returns to Ready. It only becomes Running once selected by the scheduler.

### Running → Terminated: Execution Ends

The thread or process ends normally, calls an exit function, returns from the main function, or is terminated by a signal/error. The operating system reclaims resources and records termination status so the parent process or management system can handle it.

A process can also be requested to terminate while in Ready or Waiting, such as when an administrator sends a termination signal. The basic diagram only draws the termination branch from Running for readability; when terminating a waiting process, the kernel must also remove it from associated wait structures and reclaim resources appropriately.

## Process Queues and the Role of the Scheduler

The operating system does not simply keep a single list of processes. It organizes processes/threads by state and the events they wait on. Common structures include:

- **Job queue:** the set of jobs/processes tracked by the system, including processes not yet running or not yet admitted to the scheduler depending on the model.
- **Ready queue:** threads eligible to run and waiting for a CPU.
- **Waiting/device queues:** threads waiting on a specific device, I/O, lock, or event.

~~~mermaid
flowchart TD
    NEW["New process"] --> ADMIT["System admits"]
    ADMIT --> READY["Ready queue"]
    READY --> SCHED["CPU scheduler"]
    SCHED --> RUN["CPU: Running"]
    RUN -->|Preempt / yield| READY
    RUN -->|I/O or waiting for event| WAIT["Waiting queue"]
    WAIT -->|Event complete / wakeup| READY
    RUN -->|Exit| DONE["Terminated"]
~~~

A process waiting for a disk read may sit in the storage device's wait queue; a process waiting for network data can be woken when the socket becomes ready; a process waiting for a lock is woken when the lock is released. In modern operating systems, queues may be implemented as lists, trees, heaps, per-CPU structures, or other optimized data structures; the word "queue" describes the logical role rather than mandating a simple FIFO queue.

### Three Common Levels of Scheduling

In traditional operating system models, three types of schedulers are distinguished:

1. **Long-term scheduler:** decides which jobs are admitted into the system for execution. It affects the *degree of multiprogramming*, i.e., the number of processes kept in the system able to compete for resources.
2. **Short-term scheduler (CPU scheduler):** selects the next Ready thread to assign to the CPU. It is invoked frequently, so it must execute quickly.
3. **Medium-term scheduler:** can temporarily move a process out of main memory or suspend it, and bring it back later. This technique is often described as swapping or suspended-state management in applicable system models.

Not every operating system has a distinct component corresponding to all three types. This is a functional classification for understanding load, CPU, and memory management decisions.

### Preemptive vs. Non-Preemptive Scheduling

- **Preemptive scheduling:** the operating system can reclaim the CPU from a running thread, for example when a time quantum expires or when a higher-priority thread becomes ready. This supports CPU sharing and improves responsiveness, but requires handling synchronization and context-switch overhead.
- **Non-preemptive scheduling:** a thread keeps the CPU until it finishes, blocks, or yields the CPU itself. This is simpler, but a long-running task can force other tasks to wait a long time.

Common algorithms include First-Come, First-Served (FCFS), Shortest Job First (SJF), Round Robin, Priority Scheduling, and multi-level variants. Each algorithm involves trade-offs in waiting time, response time, fairness, and throughput. Modern operating systems typically use more sophisticated policies that adapt based on priority and interactive behavior.

## Context Switch

When the CPU switches from one thread to another, the operating system must save the state of the current thread and restore the state of the chosen thread. That process is called a **context switch**.

A conceptual context switch typically involves:

1. The CPU enters the kernel due to an interrupt, system call, exception, or scheduling point.
2. The kernel saves the necessary registers and state of the running thread into its management structure.
3. The scheduler updates the old thread's state and selects the next thread from the Ready set.
4. The kernel sets up the address space and protection state required for the new thread.
5. The kernel restores registers, program counter, and other execution state.
6. The CPU returns to the mode for running the new thread.

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant K as Kernel / Scheduler
    participant B as Thread B
    A->>K: Interrupt or system call
    K->>K: Save A's context
    K->>K: Update state and select B
    K->>B: Restore B's context
    B->>B: Resume execution
~~~

A context switch has a cost: the CPU must run kernel code to save/restore state, caches and the TLB can be affected, and hot data from the previous thread may no longer be useful to the next thread. If context switching happens too often, the time spent on management can reduce the time spent doing useful work.

It is important to distinguish a **context switch** from a **mode switch**. A mode switch transitions between user mode and kernel mode, such as when invoking a system call; a mode switch does not necessarily change threads. A context switch changes the running thread and often entails a change in protection context, though not every kernel entry causes a context switch.

Switching between two threads of the same process may not require changing the process address space, whereas switching between two different processes typically requires updating memory mappings and corresponding protection state. Exact cost depends on CPU architecture and operating system.

## Lifecycle Example: A Process Reading a File

Suppose a program opens a file and reads data:

1. The user runs the program. The operating system creates the process, assigns a PID, and sets up the address space: New state.
2. The process is placed into the ready queue: Ready.
3. The scheduler selects the process and assigns the CPU: Running.
4. The program invokes a synchronous file read operation. If data is not yet available, the thread blocks: Waiting.
5. While the device reads data, the CPU runs other Ready threads.
6. When data is placed into the buffer and the read operation completes, the kernel wakes the thread: Waiting → Ready.
7. When assigned a CPU, the thread continues after the read call: Ready → Running.
8. The program processes the data and exits: Running → Terminated.

The key point is that while the process waits for the disk, the CPU does not sit idle waiting with it. The scheduler can use the CPU to run another process. This is one reason operating systems support multiprogramming and thread scheduling.

## POSIX Example: Parent Process Waiting for Child Process

On Unix-like systems, `fork()` creates a child process from the parent process. The child process gets its own PID and starts from execution state established by the kernel. The parent can call `waitpid()` to wait for the child to finish and collect its exit status.

~~~c
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#include <stdlib.h>
#include <stdio.h>

int main(void) {
    pid_t pid = fork();

    if (pid < 0) {
        perror("fork");
        return 1;
    }

    if (pid == 0) {
        /* Child process */
        execlp("sleep", "sleep", "2", (char *)NULL);
        perror("execlp");
        _exit(127);
    }

    /* Parent process */
    int status;
    if (waitpid(pid, &status, 0) < 0) {
        perror("waitpid");
        return 1;
    }

    if (WIFEXITED(status)) {
        printf("Child exited with code %d\n", WEXITSTATUS(status));
    }

    return 0;
}
~~~

In the example:

- `fork()` creates a child process. The return value distinguishes the parent branch from the child branch.
- `execlp()` replaces the child process's program image with the `sleep` program; the child's PID remains unchanged.
- The child process executes for roughly two seconds and then terminates.
- `waitpid()` causes the parent process to wait if the child has not yet finished. During this time, the parent may be in the Waiting state; the CPU is used for other work.
- When the child terminates, the kernel wakes the parent. The parent returns to Ready, is later scheduled to continue running, and reads the exit code.

This is a POSIX example that must be compiled on a Unix-like system. Certain details, such as how processes are created on Windows, differ from `fork()`/`exec()`.

## Extended States and How Operating Systems Represent Them

The five-state model helps teach the principles, but does not capture every operational scenario. Some operating systems add suspended states or represent multiple kinds of waiting.

### Suspended

A process may be suspended by administrative request, a debugger, or memory management policy. It is not selected to run until resumed. Some models distinguish:

- **Ready Suspended:** eligible to run, yet moved out of the active ready set, for example swapped out.
- **Blocked Suspended:** both waiting for an event and suspended.

When an I/O event completes while the process is suspended, it can transition from Blocked Suspended to Ready Suspended, and is only moved back to Ready when resumed and eligible.

Not every operating system implements these exact two state names. This is a model that helps describe the relationship between waiting for events and suspension.

### States Commonly Seen in Linux

The `ps` command on Linux can display a state column (`STAT`). Common symbols include:

| Symbol | Common name | General meaning |
|---|---|---|
| R | Running / Runnable | Currently running or able to run, including threads waiting for CPU |
| S | Interruptible sleep | Sleeping while waiting for an event and usually able to be woken by a signal |
| D | Uninterruptible sleep | Uninterruptible wait in certain kernel code paths, often related to I/O |
| T | Stopped | Stopped by a signal or debugger |
| Z | Zombie | Terminated but status not yet collected by the parent process |
| X | Dead | Internal termination state, rarely observed |

These symbols are how Linux represents states, not universal state names across every operating system. In particular, `R` means runnable, so it can include both Ready threads and threads actually executing; you cannot conclude from `R` alone that a thread is occupying the CPU at the exact instant of observation.

Processes can be observed with:

~~~bash
ps -eo pid,ppid,stat,comm
~~~

Here `PID` is the process identifier, `PPID` is the parent process's PID, `STAT` is the state, and `COMM` is the command name. State changes rapidly, so a single `ps` run is only a snapshot at the moment of observation.

## Scheduling Metrics: Waiting Time, Response Time, and Turnaround Time

When evaluating a scheduler, distinguish these time metrics:

- **Arrival time:** the time a process enters the system or the queue under consideration.
- **CPU burst:** the continuous duration for which a process needs the CPU before blocking, yielding, or terminating.
- **Waiting time:** the total time a process spends in the Ready queue waiting for the CPU. It does not include Blocked time waiting for I/O.
- **Response time:** the time from when a process arrives until the first time it is assigned the CPU or produces its first response, depending on the problem definition.
- **Turnaround time:** the time from when a process arrives until it completes.

In a simple CPU scheduling exercise model, if the process is not externally suspended:

\[
\text{Turnaround time} = \text{Completion time} - \text{Arrival time}
\]

Waiting time can be computed from turnaround time by subtracting total CPU burst time and known I/O time:

\[
\text{Waiting time} =
\text{Turnaround time} - \text{CPU time} - \text{I/O time}
\]

The second formula depends on how the problem defines time intervals and should not be applied mechanically when there are multiple wait types, suspension time, or multiple threads. In basic problems that do not consider I/O, it is common to use:

\[
\text{Waiting time} = \text{Turnaround time} - \text{Burst time}
\]

### Round Robin Example

Suppose three processes arrive at the same time, with CPU bursts P1 = 5 ms, P2 = 3 ms, and P3 = 1 ms. Round Robin uses a time quantum = 2 ms, ignoring context switch overhead.

CPU timeline:

~~~text
Time: 0---2---4--5---7--8-9
CPU: | P1 | P2 |P3| P1 |P2|P1|
~~~

| Interval | Process | Remaining CPU after turn |
|---|---|---:|
| 0–2 ms | P1 | 3 ms |
| 2–4 ms | P2 | 1 ms |
| 4–5 ms | P3 | 0 ms |
| 5–7 ms | P1 | 1 ms |
| 7–8 ms | P2 | 0 ms |
| 8–9 ms | P1 | 0 ms |

Completion times: P1 = 9 ms, P2 = 8 ms, P3 = 5 ms. Because all three arrived at time 0 and there is no I/O, the corresponding turnaround times are 9, 8, and 5 ms. Waiting time equals turnaround minus CPU burst: P1 = 4 ms, P2 = 5 ms, P3 = 4 ms.

The example shows that a process can transition Running → Ready multiple times when its quantum expires. Round Robin gives ready processes successive turns to use the CPU, though too small a quantum increases context switch overhead; too large a quantum makes the algorithm behave close to FCFS.

## Why Processes Wait and How to Avoid Unnecessary Blocking

A process in Waiting may be waiting for a resource that another process must release. If waiting for a lock, for example, the thread cannot run until the thread holding the lock releases it. If waiting for I/O, the thread is woken when the operation completes.

Common causes:

- **I/O-bound:** spending most of the time waiting for device or network reads/writes, interspersed with short CPU bursts.
- **CPU-bound:** requiring substantial CPU time, with few I/O blocks.
- **Lock contention:** multiple threads competing for the same lock, forcing some threads to wait.
- **Event wait:** waiting for a timer, signal, message, or synchronization condition.
- **Page fault:** accessing a page not yet in RAM can make a thread wait while the page is loaded; a page fault does not always cause blocking because the page might already be resident or handled quickly.

Application design can reduce unnecessary waiting by using asynchronous I/O, batching I/O operations, shrinking lock scope, avoiding holding locks during slow service calls, and using appropriate synchronization mechanisms. However, you should not eliminate all waiting: blocking is how the operating system frees the CPU for other work instead of letting a thread spin-poll and waste CPU cycles.

## Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Ready and Waiting both mean "waiting," so they are the same | Ready waits for the CPU; Waiting waits for I/O, a lock, or an event |
| A process in Waiting is still using the CPU | It does not execute until the awaited event occurs and it is woken up |
| Once Waiting finishes, the process runs immediately | It moves back to Ready, and still must be selected by the scheduler |
| A process can have only one thread | A process can contain multiple threads; each thread has its own scheduling state |
| A context switch occurs on every system call | A system call switches to kernel mode; only switching threads is a context switch |
| Many Ready processes mean many processes running in parallel | They may simply be waiting; true parallelism requires multiple available logical CPUs |
| A Terminated process disappears completely immediately | The operating system may retain termination info for the parent to collect, like a zombie on Unix-like systems |
| Blocking is always a performance bug | Timely blocking lets the CPU run other work; only prolonged waiting or excessive contention needs investigation |

## Key Takeaways

A process is an executing program together with context and resources managed by the operating system. The common five-state model consists of **New**, **Ready**, **Running**, **Waiting/Blocked**, and **Terminated**. A process is created and placed into Ready; the scheduler dispatches it to Running; when preempted it returns to Ready; when waiting for I/O or an event it moves to Waiting; when the event finishes it returns to Ready; when done it transitions to Terminated.

The distinction between Ready and Waiting is especially important: Ready waits only for the CPU, whereas Waiting waits for an external condition. The scheduler, queues, and context switches enable the operating system to share the CPU among multiple processes/threads. Understanding this lifecycle helps explain performance, responsiveness, I/O behavior, synchronization, and how the operating system manages resources.

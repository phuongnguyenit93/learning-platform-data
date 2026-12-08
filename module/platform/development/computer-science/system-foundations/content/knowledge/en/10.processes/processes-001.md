# What a Process Is and What Information the Operating System Must Store

When a computer runs multiple programs at the same time, the operating system must know which program is running, which program is waiting, which resources each program is allowed to use, and where execution should resume after the CPU switches to another job. The operating system solves this problem by managing **processes** along with the execution threads inside each process.

A process is one of the central concepts of an operating system. It connects CPU instruction execution with memory, input/output devices, protection mechanisms, and scheduling. Understanding processes helps explain why multiple applications can operate concurrently, why a hung application does not necessarily halt the entire computer, and why the operating system must save a substantial amount of state when the CPU switches from one job to another.

## 1. How Do a Program and a Process Differ?

A **program** is a collection of instructions and data stored as a file, such as a text editor application on disk. The program file itself is not an ongoing activity.

A **process** is an instance of a program currently in execution, together with the state and resources allocated to that instance by the operating system. When a user opens an application, the operating system creates or launches a process, sets up its address space, prepares the required resources, and places the process into the scheduling system.

A single program can create multiple processes. For example, opening two windows of an application may create two separate processes, depending on how the application is designed. Each process has the same program code, but can have its own data, execution state, and resources. Therefore, a data error in one process does not automatically alter the data of the other process.

| Concept | Meaning | Example |
|---|---|---|
| Program | A file containing instruction code and static data | Browser executable file |
| Process | An execution instance of a program with specific state and resources | A running browser with a PID |
| Thread | A thread of execution control inside a process | UI thread, network processing thread |

A process is usually the unit the operating system uses to isolate address spaces and manage various types of resources. A thread is the execution unit that the scheduler can dispatch onto a CPU. A process may have only one thread or multiple threads.

### Processes and Threads

Threads belonging to the same process typically share program code, the data region, the heap, and process-level resources such as open files. However, each thread has its own execution state: program counter, CPU registers, stack, and scheduling state.

Sharing memory allows threads to exchange data quickly, but also introduces synchronization requirements. If two threads update a variable concurrently without proper coordination mechanisms, the result may depend on their execution order. This is why process management is always tied to thread management and synchronization.

```text
Process A
├── Shared address space
│   ├── Program code
│   ├── Data and heap
│   └── Mapped memory regions
├── Shared resources: open files, sockets, working directory...
├── Thread 1: own instruction pointer, registers, stack
└── Thread 2: own instruction pointer, registers, stack
```

The diagram above illustrates the conceptual model. The details of how data structures are organized depend on the operating system, but the distinction between shared process resources and per-thread private state is an important foundation.

## 2. Why Does the Operating System Need to Manage Processes?

The operating system manages processes so that multiple jobs can coexist and use the CPU, memory, and devices in a controlled manner.

- **CPU sharing:** A CPU typically executes only one thread per core at a time. The scheduler alternates among threads to provide responsiveness and utilize the CPU effectively.
- **Isolation and protection:** Each process has a virtual address space and controlled resource access permissions. A normal process cannot arbitrarily read or write the private memory of another process.
- **Resource management:** The operating system tracks memory, files, sockets, devices, and objects that a process is using in order to allocate, reclaim, and enforce access permissions.
- **Work coordination:** Processes can exchange information through inter-process communication (*IPC*) mechanisms such as pipes, sockets, message queues, or shared memory.
- **Lifecycle tracking:** The operating system must know when a process was created, which process is its parent, whether the process has terminated, and what its exit code is.

A process is therefore an important management boundary, though not every operating system organizes every resource in the exact same way. Some resources are attached directly to the process; others are managed by separate kernel objects and referenced by the process.

## 3. Process Lifecycle and States

A process changes state throughout its lifecycle. The basic model typically consists of the following states:

| State | Meaning |
|---|---|
| New | The process is being created and its resources are being initialized |
| Ready | Eligible to run and waiting to be assigned a CPU |
| Running | A thread of the process is currently being executed by the CPU |
| Waiting/Blocked | The process or thread is waiting for an event, such as an I/O operation to complete |
| Terminated | The process has finished or been terminated; the operating system is reclaiming or completing reclamation of its resources |

```mermaid
stateDiagram-v2
    [*] --> New
    New --> Ready: Initialization complete
    Ready --> Running: CPU assigned
    Running --> Ready: Time slice expired / CPU preempted
    Running --> Waiting: Waiting for I/O or event
    Waiting --> Ready: Event completed
    Running --> Terminated: Exited or terminated
    Terminated --> [*]
```

For example, when an application requests to read data from disk, the thread making the request may transition to the waiting state. The CPU is given to another ready thread. Once the data read completes and the operating system receives the completion notification, the waiting thread can return to the ready queue.

This is a generalized model for understanding control flow. Real operating systems may subdivide or name states differently; some systems also have a *suspended* state. For multithreaded processes, threads within the same process may be in different states at the same time.

## 4. What Information Must the Operating System Store?

To manage and resume process activity, the operating system must maintain a set of management information. In operating systems textbooks, this set is commonly described as the **Process Control Block (PCB)**.

The PCB is a conceptual model for the information the kernel needs to manage a process. It should not be understood as every byte of process data being copied into a single PCB structure. Program code, data in RAM, page tables, file objects, and per-thread state may reside in different memory regions or kernel structures; the PCB or corresponding structure stores the necessary fields and references to those objects.

| Information group | Data the operating system must manage | Purpose |
|---|---|---|
| Identity and relationships | PID, parent process PID (PPID), owning user and group, parent–child relationship, process group or session | Distinguish processes, look them up, send signals, and manage lifecycles |
| State | Current state, reason for waiting, or event being awaited | Decide whether the process is eligible to run |
| Thread CPU context | Program counter, stack pointer, general-purpose registers, status flags, and other required registers | Resume execution at the exact position after the CPU switches to another thread |
| Scheduling | Priority, scheduling policy, queue info, CPU time or budget, CPU core affinity | Choose which thread runs next and for how long |
| Memory | References to address space, page tables, mapped regions, access permissions, and related memory info | Translate virtual addresses, protect memory regions, and manage allocation |
| Resources and I/O | File descriptor or handle table, sockets, pipes, working directory, devices, and kernel objects in use | Track ownership, sharing, and resource reclamation |
| Communication and events | Signals, IPC state, synchronization info, and pending events | Support coordination between processes and asynchronous event handling |
| Security | User/group identity, permissions, capabilities, or equivalent access control information | Check what the process is allowed to do and which resources it may access |
| Statistics and lifecycle | Creation time, CPU time used, resource limits, exit status, and exit code | Monitor, account for usage, and report results to the parent process |

Specific fields and organization depend on the operating system. Some information is stored at the process level, some at the thread level, and some resides in shared kernel objects. The table above describes the information groups functionally.

### 4.1. Identity and Relationships Between Processes

Every process needs an identifier so the operating system and administrative tools can reference it. On many Unix-style operating systems, this identifier is called a **PID** (*Process ID*). **PPID** (*Parent Process ID*) indicates the PID of the parent process.

Parent–child relationships form a process tree. For instance, a command-line interpreter can create a child process to run a user program. The parent process can wait for the child process to finish and read its exit code. Some operating systems also manage process groups, login sessions, or namespaces to organize processes for administrative purposes.

### 4.2. CPU Execution Context

When a running thread is interrupted, runs out of its time slice, or must wait for an event, the operating system needs to save enough CPU state so it can restore that thread later. This state typically includes:

- **Program counter:** the address of the instruction to be executed next.
- **Stack pointer:** the current position of the thread's stack.
- **CPU registers:** holding operands, addresses, and intermediate results used by instructions.
- **Flags and status registers:** reflecting the CPU's execution conditions.
- **Floating-point or vector state**, if the thread used them and the CPU architecture requires saving that state.

This information primarily belongs to the **thread**, because each thread has its own execution position and register set. A process contains one or more threads; therefore, more precisely, the operating system saves CPU context per thread and associates those threads with their owning process.

### 4.3. Scheduling Information

The operating system needs to know which threads are ready, which are waiting, their priorities, and the active scheduling policy. When a CPU becomes free or a thread becomes blocked, the scheduler uses this information to select the next thread.

For example, a system may prioritize interactive threads so the UI responds quickly, while still allocating CPU time to background tasks. Priority is only one factor; the scheduler may also consider elapsed execution time, fairness, deadlines, or suitable CPU cores.

### 4.4. Memory Information

Each normal process has its own **virtual address space**. This space describes which addresses running code can use and how they map to physical memory or backing storage.

The operating system must manage references to page tables, mapped regions, and the size and permissions of each region. A common layout includes code, data, heap, stack, and other mapped regions. Depending on the architecture and operating system, the actual layout may vary.

An important point is that memory management information does not mean the PCB contains the entire RAM contents of the process. The kernel manages pages and memory regions with specialized structures; process information links to those structures to control mapping and protection.

### 4.5. I/O Resources and Open Files

A process can open files, create network sockets, use pipes, or hold references to devices. The operating system must store the corresponding descriptor or handle table to know which object subsequent read/write operations refer to and what permissions the process has.

On Unix systems, programs typically access files and sockets through a **file descriptor**. A descriptor number is an index into the process's table; the file data itself and open object state are managed in other kernel structures. When the process terminates, the operating system closes or releases the references according to system rules.

### 4.6. Security, Communication, and Statistics

Identity and permission information enables the kernel to decide whether a process can read a file, send a signal, create a socket, or perform a privileged operation. Specific mechanisms may use UID/GID, access tokens, capabilities, security labels, or equivalent models.

The operating system also tracks signals, IPC requests, and synchronization state so processes can coordinate. Counters for elapsed time, CPU time, resource limits, and exit codes support monitoring as well as lifecycle management.

## 5. Why Must Context Be Saved and Restored?

A CPU core executes only one thread at a time, yet the operating system can alternate multiple threads on that core. When switching from thread A to thread B, the kernel performs a **context switch**: saving the necessary state of thread A, updating scheduling state, selecting thread B, and restoring B's state so the CPU continues running.

```mermaid
sequenceDiagram
    participant CPU
    participant Kernel as Operating System
    participant A as Thread A
    participant B as Thread B
    CPU->>A: Execute instructions
    CPU->>Kernel: Interrupt or A must wait
    Kernel->>Kernel: Save A's context and update state
    Kernel->>Kernel: Select thread B
    Kernel->>B: Restore B's context
    B->>CPU: Resume execution
```

If the operating system fails to save sufficient context, a thread might resume from the wrong address, use wrong register values, or corrupt data on the stack. Saving and restoring state allows multiple threads to share the CPU while each thread still perceives continuous operation.

Context switching has a cost: the CPU must execute kernel code, and switching address spaces or working data can affect caches and address translation buffers. Therefore, context switching is necessary for multitasking, but it is not free. Switching between two threads of the same process may also require saving and restoring registers, even if switching address spaces is not required.

## 6. Example: What Happens When Running a Command from the Command Line?

Suppose a user enters a command in a command-line window:

1. The command interpreter receives the command string and requests the operating system to create a child process or equivalent execution mechanism.
2. The kernel assigns an identifier, sets initial state, prepares the address space, and links necessary resources.
3. The program is loaded or replaces the current process image according to the operating system's mechanism. Command-line arguments and environment are provided to the program.
4. The process's thread is placed into the ready queue. When selected by the scheduler, the CPU begins executing the program's code.
5. If the program reads a file or waits for network data, the thread may block. The operating system switches the CPU to another thread while waiting.
6. When the program finishes, the kernel records the exit status, reclaims process resources, and allows the parent process to receive the result if it is waiting.

Detailed steps such as process creation, program loading, and inheritance of open files differ across operating systems. The example above describes the common responsibilities that an operating system must handle.

On Linux systems, part of a process's information can be observed using the following commands:

```bash
# View PID, parent process, state, priority, and command name
ps -o pid,ppid,stat,ni,comm -p <PID>

# View general process information
cat /proc/<PID>/status

# View mapped virtual address regions
cat /proc/<PID>/maps

# View descriptors held by the process
ls -l /proc/<PID>/fd
```

`/proc` is a virtual filesystem interface provided by Linux to expose kernel information. The commands above only illustrate part of the observable state; they do not display all internal kernel structures and are not a universal interface across all operating systems.

## 7. Common Points of Confusion

- **A process is not a program file.** A program file contains code; a process is an execution instance with specific state and resources.
- **A process is not synonymous with a thread.** A process provides the resource and isolation environment; a thread has its own execution state and is scheduled onto the CPU.
- **The PCB does not contain all of a process's memory.** It represents management information and necessary references; memory contents are managed in separate structures.
- **Process state and thread state can differ.** In a multithreaded process, one thread may be running while another thread is waiting on I/O.
- **Waiting does not mean the CPU is waiting on behalf of the process.** When one thread is blocked, the CPU can run another thread while the event is being handled.
- **A context switch does not always switch processes.** The kernel can also switch between two threads belonging to the same process.

## 8. Self-Check

1. Why can two processes created from the same program still have different state and data?
2. What information must be saved per thread so that a thread can resume running after losing the CPU?
3. Why does the operating system need references to page tables and mapped regions instead of only storing the executable filename?
4. When a thread waits for a disk read operation, what can the scheduler do to keep the CPU busy?
5. Classify PID, program counter, file descriptor table, and priority into the appropriate information groups in the PCB table.

By answering these questions, learners grasp the core relationship: a process is the execution entity managed by the operating system; control structures store identity, state, CPU context, memory information, resources, permissions, and scheduling data so the system can safely share the CPU and resume work in the right place.

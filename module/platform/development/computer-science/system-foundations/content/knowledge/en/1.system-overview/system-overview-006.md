# Distinguishing Program, Process, Thread, CPU Core, and Server

When you open an application, the operating system loads the program into memory and creates an environment for its instructions to run. An application may consist of one or more processes; each process may have one or more threads; threads are assigned by the scheduler onto CPU cores or logical processors. If the application serves requests over a network, it may run on a physical server, a virtual machine, or cloud infrastructure.

The concepts **program**, **process**, **thread**, **CPU core**, and **server** are closely related yet belong to distinct categories:

- A program is a stored set of instructions and data that a computer can execute.
- A process is an execution entity managed by the operating system, with its own address space and resources.
- A thread is an execution stream inside a process.
- A CPU core is hardware inside the CPU capable of executing instructions.
- A server is a computer or compute environment responsible for providing services to clients.

Understanding these concepts accurately explains why one program can launch multiple processes, why one process can use multiple threads, why multiple threads must share CPU time, and why one server can run multiple services concurrently.

## 1. Quick Overview of the Five Concepts

| Concept | Essence | Identifying Question |
|---|---|---|
| Program | Instructions and data stored in a file or provided to an execution environment | What content does the computer need to execute? |
| Process | A single execution instance managed by the operating system | Under which identity and resources is the program running? |
| Thread | A scheduled stream of instructions inside a process | Which part of the process is currently executing work? |
| CPU Core | Hardware unit executing instructions inside the CPU | Which hardware is executing instructions? |
| Server | Machine or environment tasked with providing services | Where is the service deployed and served? |

Typical relationship:

    Program file
          |
          | launch
          v
       Process
       /      \
      v        v
   Thread 1  Thread 2   ...   Thread N
      \        |                 /
       \       |                /
        Operating System Scheduler
                   |
                   v
        Logical CPUs / CPU Cores
                   |
                   v
              CPU Hardware

A server is the deployment environment surrounding processes and hardware resources. One server can run many programs, processes, and services; it is not a layer nested inside a process or thread.

## 2. Program

A **program** is a collection of instructions and data represented in a format an execution environment can handle. A program can be:

- A compiled executable file, such as a native binary.
- Source code or bytecode executed by an interpreter or virtual machine.
- A script run via a runtime, such as Python or a shell.
- An application bundle containing executables, libraries, configurations, and assets.

A program normally exists on a storage device before running. It can be copied, installed, updated, or deleted without necessarily having an active process running.

### 2.1. Instructions and Data

An executable file can contain several distinct sections or segments:

- Code/text: instructions executed by the CPU or runtime.
- Initialized data: global variables or data with initial values.
- Uninitialized data: regions allocated and typically zero-initialized upon loading.
- Linking info and metadata: library dependencies, symbols, permissions, format headers, and loader information.

At launch, the operating system and loader set up the necessary mappings in the process's address space. Code pages are typically mapped read-only and executable; data pages are readable/writable as needed.

### 2.2. One Program Can Spawn Multiple Processes

Suppose an editor program file is launched twice. The operating system can create two separate processes:

    Editor program file
          |             |
        launch        launch
          v             v
      Process A      Process B

Both processes may execute the same program code while maintaining separate states, address spaces, threads, and resources. Changing private data in Process A does not automatically alter private data in Process B.

Therefore, do not equate a program file with a process. A program is executable content; a process is a specific active execution.

## 3. Process

A **process** is an execution environment created and managed by the operating system. A process typically has:

- A private virtual address space.
- One or more threads.
- CPU state saved when paused and restored when resumed.
- Kernel resources such as file descriptors/handles, sockets, and synchronization objects.
- Identity and security metadata such as PID, UID/GID, or access tokens depending on the OS.
- Scheduling metadata, resource limits, and relationships with other processes.

Processes form management and protection boundaries between programs. The kernel and MMU prevent one process from arbitrarily reading or writing another process's private memory.

### 3.1. Process Address Space

The virtual address space is the set of addresses visible to the process. It may include:

- Mapped program code and libraries.
- Global data.
- Heap for dynamic allocations.
- Per-thread stacks.
- Memory-mapped files or shared memory regions.
- Regions reserved for runtime and system use.

Simplified diagram:

    Virtual address space of a process
    +-------------------------------+
    | Code and libraries            |
    +-------------------------------+
    | Global data                   |
    +-------------------------------+
    | Heap                          |
    |          grows as needed      |
    +-------------------------------+
    | Mapped regions                |
    +-------------------------------+
    | Thread stacks                 |
    +-------------------------------+

This diagram is conceptual. Actual layout depends on the OS, architecture, runtime, ASLR, and program loader. Stacks do not necessarily occupy a single region: each thread typically has its own stack within the process's address space.

Two processes can use the same virtual address yet map to different physical pages. This achieves memory isolation. When sharing is needed, the OS can map the same memory region into multiple processes through explicit, permitted mechanisms.

### 3.2. Process Resources

Beyond memory, a process can own or reference:

- Open files.
- Network sockets.
- Pipes and message queues.
- Timers.
- Mutexes, semaphores, or other synchronization primitives.
- Access permissions and security identities.
- CPU, memory, or I/O limit settings.

Some resources are shared or inherited between parent and child processes depending on process creation methods and OS rules. For example, on Unix-like systems, a child created via `fork()` can inherit open file descriptors; on Windows, handle inheritance depends on creation parameters and inheritability flags.

### 3.3. Process Management Metadata

The kernel maintains data structures to track each process and its threads. Textbooks often use the term **Process Control Block (PCB)** to describe the management metadata for a process, such as:

- PID and parent/child relationships.
- Process state.
- Memory and page table info.
- List of threads.
- Resource and security info.
- Scheduling metadata.

PCB is a textbook conceptual model. Actual names, layouts, and counts of internal structures differ across operating systems.

## 4. Process Lifecycle and States

A process passes through several states while running. A basic model typically includes:

- **New:** being created.
- **Ready:** ready to run, waiting for a CPU.
- **Running:** actively executing on a CPU.
- **Waiting/Blocked:** waiting for an event, I/O, or resource.
- **Terminated:** finished execution.

    New
      |
      v
    Ready <----------+
      |              |
      | scheduled    |
      v              |
    Running ---------+
      |   preempted
      |
      +------> Waiting/Blocked
      |              |
      |              | event completes
      |              v
      +----------> Ready
      |
      v
    Terminated

Real operating systems may have finer-grained states, such as interruptible sleep, uninterruptible sleep, stopped, or zombie.

### 4.1. Why Does a Process Leave the CPU?

A running process or thread can leave the CPU when:

- Its allocated time slice (quantum) expires.
- A higher-priority thread preempts it per scheduling policy.
- It waits for device I/O or an event.
- It waits on a mutex, semaphore, or another resource.
- It voluntarily yields the CPU.
- It exits or is stopped by the operating system.

When a thread waits on I/O, the scheduler can run another Ready thread. Thus, the CPU keeps doing useful work while devices complete requests.

### 4.2. PID and Process Identifiers

The operating system assigns an identifier to each process, commonly called a PID. PIDs let administration tools, debuggers, and system apps refer to processes.

PIDs can be reused after a process exits. In long-lived management systems, therefore, do not store only a PID and assume it forever identifies the same process. Some platforms provide start timestamps or process handles to identify targets reliably.

## 5. Thread

A **thread** is an execution stream within a process. A process can contain one thread or many threads sharing process resources.

Each thread typically has its own execution state:

- Program Counter (PC) or instruction pointer: location of the current instruction.
- Thread-specific CPU register values.
- Private stack storing call frames, local variables, and return addresses.
- Scheduling state and synchronization info.
- Thread-local storage if used by the application or runtime.

Threads in the same process typically share:

- Virtual address space.
- Machine code and global data.
- Heap.
- File descriptors/handles and process resources per platform rules.

Diagram:

    A single process
    +--------------------------------------+
    | Shared address space                 |
    | Code | Global data | Heap | Libraries|
    |                                      |
    | Thread A       Thread B       Thread C
    | PC/registers   PC/registers   PC/registers
    | Stack A        Stack B        Stack C
    +--------------------------------------+

Threads can read and write data on the shared heap. This makes data sharing fast, yet creates risks of race conditions if multiple threads mutate state without synchronization.

### 5.1. Why Use Multiple Threads?

A program may use multiple threads to:

- Keep a user interface responsive while a background thread works.
- Handle multiple network connections.
- Issue multiple concurrent I/O tasks.
- Split a computation into parts that can run concurrently.
- Separate threads for accepting requests, processing work, and writing logs.

More threads do not automatically make a program faster. If tasks depend on one another, contend for a single lock, or wait on the same bottleneck resource, adding threads can increase overhead instead of performance.

### 5.2. Thread Context Switch

When the CPU switches from one thread to another, the OS must save the old thread's execution state and restore the new thread's state. This is a **context switch**.

Saved/restored state can include registers, instruction pointer, stack pointer, control flags, and scheduling info. State such as address space or page tables may need switching depending on whether the next thread belongs to the same or a different process.

Switching between two threads in the same process usually avoids switching to a different process address space, yet still incurs state save/restore overhead and CPU cache effects.

## 6. How Do Processes and Threads Differ?

| Criterion | Process | Thread |
|---|---|---|
| Role | Execution environment and resource-management boundary | Execution stream inside a process |
| Address space | Usually has its own private address space | Shares address space with other threads in the same process |
| Stack | Each thread inside the process has its own stack | Has its own private stack |
| Heap and global data | Belongs to the process's address space | Shared among threads in the same process |
| Kernel resources | Owns a managed set of resources | Typically uses shared process resources plus thread-specific state |
| Fault isolation | Memory faults in one process are usually better isolated | Severe errors in one thread can corrupt or crash the entire process |
| Data exchange | Usually requires IPC or shared memory | Can directly access shared data, requiring synchronization |
| Creation/switch cost | Usually higher due to separate address space and resource setup | Usually lower within the same process, though still carries overhead |

This is a general comparison. Actual costs depend on the operating system, runtime, thread/process creation mechanisms, and amount of state involved.

### 6.1. When to Choose Multiple Processes?

Multiple processes suit cases needing:

- Stronger memory and fault isolation.
- Components with independent lifecycles.
- Multi-core CPU-bound work in runtimes with thread-level parallelism limits.
- Separation of trusted and untrusted components.
- Independently started or deployed services.

In return, processes need communication mechanisms such as pipes, sockets, message queues, shared memory, or RPC. Passing data can be more complex than sharing variables within a single process.

### 6.2. When to Choose Multiple Threads?

Multiple threads suit cases where:

- Tasks need to share data and state within the same process.
- Many concurrent I/O operations must be handled.
- Background work needs separation from the UI thread.
- Work can be cleanly partitioned and synchronized.

In return, programmers must handle race conditions, deadlocks, starvation, and thread lifecycle issues.

## 7. Concurrency and Parallelism

These two terms are often used interchangeably but have distinct meanings:

- **Concurrency:** multiple tasks make overlapping progress over time. The CPU can interleave them, even with just one core.
- **Parallelism:** multiple tasks literally execute at the exact same instant across different processing units.

Single-core example:

    Time       ------>
    CPU:      A A A | B B | A A | C C | B B

Tasks A, B, and C all progress over time as the scheduler interleaves them. This is concurrency, not parallel execution at the same instant.

Multi-core example:

    Time       ------>
    Core 0:   A A A A A A A
    Core 1:   B B B B B B B

Tasks A and B execute simultaneously on two cores. This is parallelism.

A multi-threaded program can exhibit concurrency even on a single-core CPU. True parallelism requires multiple processing units capable of simultaneous execution and threads eligible to be scheduled on them.

## 8. CPU Core

A **CPU core** is a hardware unit that executes instructions inside a processor. A core contains execution components such as pipelines, arithmetic logic units, load/store units, and required control logic.

Modern CPUs typically contain multiple cores in one package. For example, an 8-core CPU can run more hardware threads if it supports Simultaneous Multithreading (SMT).

### 8.1. CPU Package, Core, and Logical Processor

Key terminology:

- **CPU package/socket:** physical processor mounted on the motherboard.
- **Core:** physical processing core inside the package.
- **Hardware thread / logical processor:** hardware thread context onto which the OS can schedule work; with SMT, one core can expose multiple logical processors.
- **Software thread:** thread created by an application or runtime, scheduled by the operating system.

For example, an 8-core CPU with 2-way SMT may present 16 logical processors. That does not mean the CPU has 16 physical cores. Two hardware threads on the same core share internal execution resources, so throughput gains do not double automatically.

### 8.2. SMT and Hyper-Threading

**Simultaneous Multithreading (SMT)** lets one physical core maintain multiple hardware thread contexts and utilize idle execution units when one thread does not saturate the core's resources.

Intel brands a common SMT implementation **Hyper-Threading**. These terms are related, though Hyper-Threading is Intel's brand name; not all SMT CPUs carry that label.

SMT can raise overall throughput, especially when one hardware thread frequently stalls waiting for data or leaves core units idle. However, two hardware threads on the same core compete for caches, bandwidth, and execution units. Thus, SMT is not equivalent to two independent physical cores.

## 9. How the Scheduler Dispatches Threads to CPUs

The operating system maintains queues of runnable threads. The scheduler selects an eligible thread and dispatches it onto an available logical processor per scheduling policy.

One way to visualize it:

    Ready threads
      T1  T2  T3  T4  T5
           |
           v
       Scheduler
        /     \
       v       v
   Logical CPU 0   Logical CPU 1
       |               |
       v               v
     Core 0          Core 1

The scheduler does not necessarily pin a thread to one core permanently. A thread can run on a different logical processor the next time it is scheduled, unless affinity constraints or special policies apply.

### 9.1. Time Slice and Preemption

In time-sharing CPU scheduling, the scheduler lets a thread run for a time slice or until a scheduling event occurs. When its quantum expires or a higher-priority thread needs the CPU, the current thread can be preempted.

Preemption keeps the system responsive and shares resources fairly. However, switching too frequently adds overhead and lowers performance due to cold caches and context-switch costs.

### 9.2. CPU-Bound and I/O-Bound

- **CPU-bound:** tasks primarily needing CPU computation, such as video encoding or numerical simulation.
- **I/O-bound:** tasks spending significant time waiting on network, disk, or devices, such as a server handling many connections.

An I/O-bound thread can block waiting for data, yielding the CPU to other threads. A CPU-bound task usually needs sustained CPU execution time.

The optimal thread count depends on workload type. Creating too many CPU-bound threads causes oversubscription, while I/O-bound workloads may need more pending tasks than the number of logical processors.

### 9.3. Oversubscription

**Oversubscription** occurs when there are more runnable threads than logical processors available to run them simultaneously. The scheduler must time-slice among them.

For instance, a machine has 8 logical processors while an application has 100 CPU-bound threads always ready to run. At any moment, at most 8 threads run on the 8 logical processors; the rest wait to be scheduled.

Oversubscription is not always harmful: many I/O-bound threads spend most of their time waiting. Yet too many runnable threads can increase context switching, cache contention, and scheduling wait times.

## 10. Server

The word **server** can refer either to the role of providing a service or to the computer running that service. In the client-server model:

- **Client** sends requests.
- **Server** listens, receives requests, processes them, and returns responses.

Examples:

- A web server accepts HTTP requests and returns HTML, JSON, or files.
- A database server accepts queries and returns results.
- A file server provides file access over a network.
- A DNS server answers domain name queries.
- A game server maintains game state and handles player actions.

A server does not have to be a dedicated physical machine. It can be:

- A physical server in a data center.
- A virtual machine running on a hypervisor.
- A virtual server or instance provisioned by a cloud provider.
- A server process/service running inside a container on a host.
- A distributed service spanning multiple machines.

### 10.1. Physical Servers and Logical Servers

One physical machine can run multiple virtual machines. Each VM has a guest OS and can run multiple processes, threads, and services.

A container typically shares the host kernel while using namespaces and resource limits to provide an isolated deployment environment. A container is neither a CPU core nor automatically a virtual machine.

Thus, distinguish:

- Physical server: actual physical hardware.
- Virtual server: virtualized compute environment.
- Container: OS-level isolated deployment environment.
- Server process/service: running program providing server functionality.

### 10.2. One Server Can Run Multiple Services

For example, one host might run:

| Service | Potential Processes / Threads |
|---|---|
| Web server | One or more worker processes, each with multiple threads |
| Database | Main process and worker/background threads |
| Cache service | One or more processes serving requests |
| Monitoring agent | Metrics-collection process |
| Logging agent | Process receiving and forwarding logs |

This is a conceptual architecture example; exact process and thread counts depend on software, configuration, and load. Services share the host's CPU, RAM, storage, and networking unless isolated or bounded by system controls.

### 10.3. Server Is a Role, Not a CPU Type

An ordinary computer can act as a server if it runs service-providing software and is configured for client access. Dedicated server hardware is typically tailored with power, storage, and networking suited to heavy loads and availability needs, yet being a "server" stems from its role in the system.

## 11. Integrated Example: A Web Server Handling Requests

Suppose a server has an 8-core CPU with 16 logical processors. A web application is deployed as two worker processes, each with one connection-accepting thread and multiple worker threads.

    Physical server
    +--------------------------------------------------+
    | CPU: 8 cores / 16 logical processors             |
    |                                                  |
    | Operating System                                 |
    |   +----------------------+                       |
    |   | Web worker process A |                       |
    |   | accept / worker threads                      |
    |   +----------------------+                       |
    |   +----------------------+                       |
    |   | Web worker process B |                       |
    |   | accept / worker threads                      |
    |   +----------------------+                       |
    |                                                  |
    | Database process, logging, monitoring ...        |
    +--------------------------------------------------+
                    ^
                    |
             HTTP requests
                    |
             Clients / browsers

When a client sends a request:

1. The network card receives packets and the OS processes network data.
2. The server's socket becomes readable; the server process wakes or receives an event.
3. A thread in a worker accepts the request.
4. The thread may parse the request, query the database, or hand off work to another thread.
5. Threads in the same process share the heap and application state, so concurrent updates require synchronization.
6. The scheduler dispatches runnable threads onto logical processors.
7. The server sends the response back over the socket.

The two worker processes have separate address spaces. To share state between them, the application can use a database, cache service, IPC, or explicitly configured shared memory.

## 12. Code Example: One Process Spawning Multiple Threads

The following Python example creates one process with two worker threads:

~~~python
import threading

def worker(name):
    print("Xin chào từ", name)

thread_a = threading.Thread(target=worker, args=("thread-A",))
thread_b = threading.Thread(target=worker, args=("thread-B",))

thread_a.start()
thread_b.start()

thread_a.join()
thread_b.join()

print("Luồng chính kết thúc")
~~~

When the program runs:

- The operating system creates one process for this Python execution.
- The process has a main thread and two worker threads.
- The threads share the process's address space.
- `start()` asks the runtime to launch each thread; `join()` waits for each thread to finish.
- The order of printed lines from the two workers can vary because the scheduler decides execution timing.

This example illustrates thread lifecycles. It does not guarantee the two workers run in parallel across two cores.

### 12.1. Multi-Process Example

The `multiprocessing` module creates separate processes:

~~~python
from multiprocessing import Process

def worker(name):
    print("Xin chào từ", name)

if __name__ == "__main__":
    process_a = Process(target=worker, args=("process-A",))
    process_b = Process(target=worker, args=("process-B",))

    process_a.start()
    process_b.start()

    process_a.join()
    process_b.join()

    print("Tiến trình cha kết thúc")
~~~

On some platforms and start methods, the `if __name__ == "__main__":` guard is necessary so child processes do not re-execute process creation when importing the module. The two processes have separate state and address spaces; ordinary Python objects are not automatically shared between them.

These examples use Python to illustrate concepts. Actual performance depends on the runtime and platform. In traditional CPython builds with the GIL, multiple Python threads running CPU-bound bytecode do not execute in parallel across multiple cores; `multiprocessing` can use multiple processes to utilize multiple cores. Some newer Python builds offer free-threaded modes, so check the specific runtime rather than assuming one rule fits all Python environments.

## 13. Inspecting Processes, Threads, and CPUs on the OS

System tools let you inspect running programs and their CPU usage.

### 13.1. Linux

Common commands:

~~~sh
# List processes
ps -ef

# View threads belonging to a process
ps -T -p <PID>

# View processes and CPU/RAM usage over time
top

# View CPU, core, and logical processor info
lscpu

# Count logical CPUs visible to the current process
nproc
~~~

`ps -T` displays tasks/threads per procps conventions on Linux. In Linux, the kernel represents threads as tasks with their own IDs; `ps` can group them by process or display individual LWPs/TIDs.

### 13.2. Windows

You can use Task Manager:

- The Processes tab shows applications and processes.
- The Details tab shows PIDs.
- The Performance tab shows CPU, core count, and logical processors.
- Resource Monitor or advanced tools can show threads and detailed usage.

PowerShell:

~~~powershell
# List processes
Get-Process

# View thread count of a process
Get-Process -Id <PID> | Select-Object Id, ProcessName, Threads

# View logical CPU info
Get-CimInstance Win32_Processor |
  Select-Object Name, NumberOfCores, NumberOfLogicalProcessors
~~~

Displayed fields may vary with Windows versions and CPU configurations.

### 13.3. Reading the Numbers

If a machine has 8 logical processors and a process shows 200% CPU in a tool where 1 core = 100%, that indicates the process is consuming the equivalent of two logical processors during that interval. Percentage conventions vary across tools and operating systems; always check the tool's convention before comparing numbers.

A process having many threads does not mean all of them are running. Many threads may be sleeping, waiting, blocked, or runnable waiting for a CPU.

## 14. Choosing Processes or Threads for a Workload

| Need | Design Option Typically Considered | Reason |
|---|---|---|
| Isolate faults and memory between components | Multiple processes | Independent address spaces and lifecycles |
| Fast data sharing inside an application | Multiple threads | Direct access to shared data, requiring synchronization |
| Handle many concurrent I/O connections | Event loop, thread pool, or multiple worker processes | Depends on runtime, connection count, and latency needs |
| Multi-core CPU-bound computation | Multiple threads or processes depending on language/runtime | Must ensure the runtime allows parallel execution |
| Run independent services with separate deployments | Multiple services / processes / containers | Can be managed, scaled, and started independently |

There is no universal rule that every app must be multi-threaded or multi-process. Good design balances isolation, communication cost, parallelism, synchronization complexity, and operational manageability.

## 15. Common Misconceptions

- **A program is not a process.** One program can be launched multiple times to create multiple processes.
- **A process is not a thread.** A process is an execution environment; a thread is an execution stream inside a process.
- **A process does not necessarily have only one thread.** It can spawn many worker and background threads.
- **Threads in the same process share the heap and global data.** Each thread still has its own stack and register state.
- **Many threads do not mean many cores.** One core can interleave many threads; multiple cores enable hardware-level parallelism.
- **A logical processor is not a physical core.** SMT can expose multiple logical processors on a single core.
- **SMT does not double performance for every workload.** Hardware threads share some core resources.
- **Multiple processes do not automatically share ordinary variables.** IPC or explicitly configured shared memory is required.
- **A server is not necessarily a dedicated physical machine.** A server can be a VM, cloud instance, or container environment.
- **One server can run many server processes and service types.** Acting as a server does not dictate process or thread counts.
- **Having many existing threads does not mean all are running.** The scheduler only runs up to the available logical processors simultaneously.

## 16. Self-Check

1. How does a program differ from a process?
2. Why can the same program file create multiple processes with independent states?
3. What kinds of resources does a process typically own?
4. Why can two processes use the same virtual address without accessing the same physical data?
5. Which execution state does a thread own privately, and what does it share with sibling threads?
6. Why can a memory write bug in one thread affect the entire process?
7. Distinguish concurrency and parallelism using single-core and multi-core examples.
8. How do a physical core, hardware thread, and logical processor differ?
9. How can SMT/Hyper-Threading improve throughput, and what are its limits?
10. How does the scheduler pick runnable threads for CPUs? What is a context switch?
11. How does a server differ from a server process? How many services can one server run?
12. When should you use multiple processes, and when should you use multiple threads?

When you can answer these questions, you can trace from a launched program to its process and threads, explain how the OS dispatches threads onto CPUs, distinguish physical cores from logical processors, and understand servers as environments providing services.

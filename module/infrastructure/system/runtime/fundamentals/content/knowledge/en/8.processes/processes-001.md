# Process as an Execution and Resource Management Domain

A program file sitting on disk does not execute by itself. When launched, the operating system creates an environment in which code can run, maintain state, use memory, and access required resources. That environment is commonly called a **process**. Launching the same file twice can create two independent processes, each with its own memory, identifier, permissions, and lifecycle. A process can also contain multiple execution threads working together to handle work.

This lesson belongs to the **Processes** chapter of the **RUNTIME_FUNDAMENTALS — Understanding language-agnostic runtime** module. In this module, *runtime* refers to the mechanisms that support **programs and software in general during execution**, not the runtime specific to a single programming language. A process is a foundational concept of execution environments and operating systems: it helps organize execution, protect memory spaces, grant access permissions, manage resources, and track program lifecycles.

After this lesson, you will be able to:

- Distinguish **program**, **process**, **thread**, and **task**.
- Explain why a process is viewed as an execution and resource management domain.
- Describe the components commonly associated with a process: address space, threads, identifiers, permissions, files, and handles.
- Understand how the operating system creates, schedules, monitors, and terminates processes.
- Distinguish process isolation from VMs/containers, and understand the limits of protection boundaries.
- Identify how processes exchange data and common resource-related bugs.

## 1. Programs and processes are not the same thing

A **program** is typically code and data stored as a file or package that can be loaded/executed. It is the content describing the behavior to perform.

A **process** is an active instance managed by the operating system to execute a program. It has its own identifier and state; it is typically associated with a virtual address space, one or more threads, a security context, resource accounting information, and the resources it owns or is permitted to use.

You can picture it as:

```text
Program file on disk
        │
        ├── First launch  ──► Process A
        │
        └── Second launch ──► Process B

Processes A and B may run the same code,
but have separate identifiers, memory, and state.
```

One program file does not necessarily create exactly one process. Depending on how it is launched, the same program can have multiple instances running in parallel. Conversely, a process can load multiple libraries, modules, or additional code throughout its lifecycle.

| Concept | Nature | Example |
|---|---|---|
| **Program** | Stored or packaged code/resource content | An image-processing service built into an executable file |
| **Process** | Program execution instance managed by the operating system | A running instance of the image-processing service |
| **Thread** | Execution unit with its own CPU context inside a process or equivalent model | Request-receiving thread, image-processing thread, result-writing thread |
| **Task/job** | Logical unit of work managed by the application or runtime | Processing an image, sending a report, synchronizing a batch of data |

In everyday conversation, the phrase "running program" is often used interchangeably with "process", but in technical analysis we need to distinguish code content from a **stateful execution instance**.

## 2. Why is the process concept needed?

If machine code simply executed directly without a management domain, the system would struggle to answer basic questions:

- What code is running and who launched it?
- Where is the program's data located, and can other processes access it?
- Which files, network resources, or devices does the process have permission to open or use?
- If a program fails, which part does the system need to stop and how does it protect the rest?
- How are CPU and memory divided among active programs?

A **process** establishes a management unit that helps the operating system answer those questions. It is not merely "a running program", but also a **boundary for organizing state and resources**.

### 2.1. Process as an execution domain

A process typically has:

- **Execution context:** threads, state, and information needed to resume running.
- **Address space:** how the process sees code and data in virtual memory.
- **Identity:** PID or corresponding identifier, parent/child relationships, and administrative metadata.
- **Security context:** user, groups, permissions, tokens, or applied policies.
- **Resources:** open files, sockets, handles, shared memory regions, and other resources.
- **Accounting/monitoring information:** CPU time, memory, status, exit code, and resource limits.

This is a conceptual model. How internal structures are organized and which components reside in the kernel versus libraries depend on the operating system.

### 2.2. Process as a resource management domain

The operating system needs to know which resources are being used by which process so that it can:

1. Check permissions before allowing access.
2. Allocate or limit CPU, memory, handle counts, and other resources.
3. Record consumption and assist diagnostics.
4. Reclaim resources when the process terminates according to operating system rules.
5. Prevent bugs in one process from directly and arbitrarily overwriting another process's private memory space.

This does not mean all resources are exclusively owned. Multiple processes can read the same file, share a library, connect to the same service, or access an intentionally designed shared memory region.

## 3. Components commonly associated with a process

```mermaid
flowchart TB
    P["Process"]
    P --> A["Virtual address space"]
    P --> T["One or more threads"]
    P --> I["Process identifier and relationships"]
    P --> S["Security context"]
    P --> R["Resources / handles"]
    P --> M["Status and accounting information"]
    A --> AC["Code, data, heap, stack"]
    T --> TC["CPU context and scheduling state"]
    R --> RC["Files, sockets, pipes, devices..."]
```

The diagram shows the groups of information commonly managed around a process. It does not assert that every operating system stores all components in a single structure.

### 3.1. Process identifier

The operating system typically assigns a process a **Process ID (PID)** or equivalent identifier. The PID helps administrative tools, monitoring tools, and system components refer to a specific process.

Information commonly accompanying the identifier includes:

- Creation timestamp or process instance version information.
- Parent process or the relationship that created the process.
- Current state and exit code after exiting.
- User, group, or security context.
- Resource usage and applied limits.

PIDs can be reused after a process terminates. Therefore, in long-running monitoring systems, storing only a PID number may be insufficient to distinguish two runs at different times; it should be combined with the creation timestamp or a stable platform-provided identifier.

### 3.2. Virtual address space

Each process is typically given a **virtual address space**. This is how the process views its memory regions, not physical RAM that it exclusively owns in its entirety.

A common model has the following logical regions:

| Region | General role |
|---|---|
| **Program code** | Holds executable instructions according to configured permissions |
| **Static data** | Holds long-lived data lasting the process lifecycle |
| **Heap** | Region commonly used for dynamic allocation |
| **Thread stack** | Stores call frames and local data for each thread |
| **Mapped regions** | May map libraries, files, shared memory regions, or other resources |

This is only a conceptual description; actual address ordering and layout depend on CPU architecture, ABI, operating system, and memory protection mechanisms. A multi-threaded process typically has a **shared address space**, but each thread has its own stack and execution context.

The virtual address space supports:

- Separating how processes view memory.
- Protecting read/write/execute permissions per region.
- Mapping code/libraries and data on demand.
- Supporting virtual memory, paging, and other memory management mechanisms.

**A private address space does not mean private physical memory.** The operating system and hardware can map virtual addresses of multiple processes to the same physical page when it is legitimately shared code or data.

### 3.3. Execution threads

A process typically has at least one thread. A thread is the unit of execution that the operating system or runtime scheduler can dispatch. Threads within the same process typically share:

- Loaded program code and libraries.
- Heap and many global data regions.
- Process resources such as the handle table or shared configuration, according to platform rules.

Each thread typically has:

- Instruction pointer and CPU registers preserved during context switches.
- Its own stack.
- Its own scheduling state and synchronization metadata.
- Thread-local data if supported by the model.

Because they share a lot of data, threads within the same process communicate more conveniently, but also carry risks of **data contention**, race conditions, and deadlocks. If one thread corrupts shared data, other threads can be affected.

### 3.4. Resources and handles

A process can hold references to system resources:

| Resource | Purpose | Lifecycle notes |
|---|---|---|
| **Open file** | Read/write data | Must be closed or left for OS reclamation when the process terminates |
| **Socket** | Network communication | The remote peer may detect a closed or expired connection |
| **Pipe / inter-process channel** | Transfer data between components | Requires managing read/write ends and termination conditions |
| **Device handle** | Access devices or system objects | Depends on permissions and drivers |
| **Shared memory** | Exchange data directly between processes | Requires synchronization protocol and access permissions |
| **Locks or synchronization objects** | Coordinate access to shared data | Can cause other processes to wait if not properly released |
| **Timers / other kernel resources** | Perform background operations | Must be canceled or reclaimed per API contract |

Handle naming and management differ across operating systems. Some platforms use file descriptors, while others use object handles; one should not assume every resource is represented by the same integer type.

## 4. Process and operating system: who does what?

The **operating system** is responsible for creating and managing processes at the system level: assigning identifiers, setting up address spaces, managing threads, scheduling, enforcing permissions, and tracking resources. Applications and runtimes use these services through appropriate APIs.

### 4.1. Role of the kernel

The kernel typically participates in:

- Creating and terminating processes/threads upon valid requests.
- Managing state structures and scheduling metadata.
- Protecting address spaces and controlling access permissions.
- Handling system calls related to files, networking, devices, and memory.
- Scheduling runnable threads onto CPUs.
- Recording exit codes and reclaiming kernel-managed resources.

Some supporting services reside in system libraries or user-space components, so not every operation called by a programmer enters the kernel. However, protection boundaries and core resources are typically controlled by the kernel.

### 4.2. Role of the application runtime

The application runtime may provide:

- Memory and object management structures.
- A runtime-managed task or thread scheduler.
- Error handling and cleanup mechanisms.
- Libraries supporting I/O, synchronization, time, and data.
- Mechanisms for loading modules, verifying, or optimizing code at runtime.

The runtime typically operates **inside the process** or coordinates with the process. It is not a separate process in every architecture. An application may have a very thin runtime that uses many operating system services directly; another application may use a rich runtime that manages most activities.

### 4.3. Role of the application

The application decides business logic: what needs to be done, which data is meaningful, when to open/close resources, when to retry, and what is considered complete. The operating system provides mechanisms, and the runtime provides execution support, but **business correctness must still be designed at the application layer**.

| Concern | Operating system | Application runtime | Application code |
|---|---|---|---|
| Process creation | Provides mechanism and identifier | May request process creation via API | Decides whether helper processes are needed |
| CPU scheduling | Schedules system threads | May coordinate its own tasks/fibers | Defines units of work and concurrency level |
| Memory | Manages address spaces and memory pages | Allocates/reclaims objects per its model | Decides what data to retain and its lifetime |
| Resources | Controls permissions and system objects | Provides wrappers/pools/cleanup | Decides opening, sharing, closing, and error handling |
| Termination | Reclaims system state per rules | May run runtime cleanup code | Completes transactions, persists state, returns results |

## 5. Basic lifecycle of a process

A process typically goes through stages from creation to termination. Specific state names differ across operating systems, but the following model helps visualize it:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Ready: Initialization complete
    Ready --> Running: Assigned CPU
    Running --> Ready: Preempted / yielded
    Running --> Waiting: Waiting for I/O or event
    Waiting --> Ready: Wait condition satisfied
    Running --> Terminated: Exited / terminated
    Ready --> Terminated: Terminated before running again
    Waiting --> Terminated: Terminated while waiting
    Terminated --> [*]
```

This is a simplified diagram and does not depict every specialized state such as stopped, suspended, zombie, or other internal phases.

### 5.1. Process creation

When a launch request is made, the operating system and loader may:

1. Check permissions and program format.
2. Create management structures and a process identifier.
3. Set up the address space and load/map required code and data.
4. Set up the initial thread and startup context.
5. Set up the environment, arguments, permissions, and initial resources.
6. Place the thread into the ready queue to be scheduled.

The exact order depends on the platform. Process creation may also originate from a parent process, system service, session manager, or other launch mechanism.

### 5.2. Ready, Running, and Waiting

| State | Meaning | Example |
|---|---|---|
| **Ready/Runnable** | Eligible to run, waiting to be assigned a CPU | Thread is ready to handle a request, but the CPU is serving another thread |
| **Running** | Currently executing on a CPU at the time of observation | Thread is computing or processing data |
| **Waiting/Blocked** | Cannot proceed yet because it is waiting on a condition | Waiting for network data, file, lock, or event |

A process can still be considered active even if none of its threads are running on a CPU at the exact moment of observation. If all threads are waiting on I/O, the process still exists and holds resources.

### 5.3. Process termination

A process may terminate normally after completion, or be terminated due to an error, administrative request, resource limit, or system failure.

Upon termination:

- Threads are no longer scheduled for execution.
- The operating system reclaims most resources under the process's management.
- Files, sockets, and handles are closed/released per the platform contract.
- The exit code and some metadata may be temporarily retained for the parent process or administrative tools to collect.
- Remaining state may be cleaned up when monitoring relationships end.

One should not expect all application cleanup code to run when a process is forcibly terminated or when the system loses power. Data consistency requires its own design.

## 6. Parent process, child process, and management relationships

Many operating systems support a **parent/child** relationship between processes. A process can request the creation of other processes to split work, run helper tools, or organize services.

```mermaid
flowchart TD
    P["Parent process: coordinator"]
    P --> C1["Child process A: file processing"]
    P --> C2["Child process B: data compression"]
    P --> C3["Child process C: report sending"]
```

The parent/child relationship can help:

- Monitor and collect the termination status of child processes.
- Organize work into independent units.
- Configure or pass certain initial settings, environment, and resources.
- Manage process-group lifecycles on platforms that support it.

### 6.1. A parent process does not always outlive its children

Depending on the operating system, if the parent process terminates first, child processes may be reparented to another managing process, continue running independently, or be subject to group-termination policies. There is no universal rule that **when the parent dies, all children automatically die**.

The application must explicitly design:

- Who is responsible for monitoring child processes?
- Who collects exit codes and errors?
- If the parent stops, should the children continue, stop as well, or be handed over?
- When are resources and communication channels between parent/child closed?

### 6.2. Orphan processes and pending collection state

Some Unix-like systems have the concept of an **orphan process** for a process whose original parent no longer exists, and a **zombie process** for a child process that has terminated but whose exit status has not yet been collected by the parent. These are details of specific operating system models, not mandatory states on every platform.

A zombie no longer executes code like an active process; it retains part of its termination information so the parent process can retrieve it. Failing to collect this information can cause status entries to accumulate in the process table.

## 7. Process and thread: shared resource domain, separate execution flow

A process is typically the **domain of resource management and protection**; a thread is the **unit of execution** inside that domain. This is a useful distinction when analyzing performance and bugs.

| Aspect | Process | Thread within a process |
|---|---|---|
| Address space | Typically has its own address space | Typically shares address space with threads in the same process |
| Code and libraries | Has loaded code/library regions | Accesses the process's code and libraries together |
| Stack and CPU context | Manages the domain containing the threads | Each thread has its own stack/execution context |
| System resources | Owns or references handles/resources | Typically uses shared process resources and may have OS-specific per-thread resources |
| Communication | Typically requires IPC or an established sharing mechanism | Can exchange via shared data; requires synchronization |
| Memory errors | Separate space helps limit impact between processes | Invalid writes to shared data can affect multiple threads in the process |
| Creation/switching cost | Typically requires setting up a new management domain | Typically lighter than a new process, though still has overhead |

The characteristics above represent the common model. Some systems use runtime-managed threads or map user threads to operating system threads in various ways.

### 7.1. One process with multiple threads

```mermaid
flowchart TB
    P["Service process"]
    P --> A["Shared address space"]
    P --> T1["Request-receiving thread"]
    P --> T2["Processing thread"]
    P --> T3["Result-writing thread"]
    A --> D["Heap / shared data / libraries"]
    T1 --> D
    T2 --> D
    T3 --> D
```

For example, a service has one request-receiving thread, multiple processing threads, and one result-writing thread. Threads can coordinate via queues, locks, events, or synchronization structures. If one thread holds a lock for too long, other threads may wait; if one thread writes to the wrong shared memory region, multiple threads can fail.

### 7.2. Multiple processes

A system can also split work into multiple processes:

```text
Coordinator process
    ├── API process
    ├── Background processing process
    └── Data transformation process
```

Processes typically have separate address spaces, which helps reduce certain types of direct interference between them. In return, communication requires IPC mechanisms, data may have to be copied or synchronized, and deployment/monitoring incurs additional overhead.

## 8. Process as a protection boundary

A process's separate address space and access permissions help the operating system prevent code in one process from freely reading/writing private memory of another process. If a process accesses an invalid address, the operating system/hardware can block it and report an error rather than allowing arbitrary writes to any memory region.

### 8.1. Memory isolation

```text
Process A address space
    code A | heap A | stack A | libraries A

Process B address space
    code B | heap B | stack B | libraries B

The kernel manages mappings and access permissions between domains.
```

Two processes can load the same library or map an intentional shared memory region. In that case, the system sets up the corresponding mappings and permissions. Sharing must be explicitly designed; it does not happen simply because two processes share the same program name.

### 8.2. Security isolation

A process typically runs within a **security context** that determines its identity and permissions. Depending on the platform, this context may include:

- User and groups.
- Tokens, privileges, or capabilities.
- Read/write/execute permissions on files.
- Permissions to use sockets, devices, and system services.
- Sandbox policies, access controls, or additional restrictions.

Two processes running the same executable can have different permissions if launched with different identities or policies. Conversely, two processes running under the same user may still have limited isolation if granted broad permissions or accessing shared resources together.

### 8.3. A process is not a complete sandbox

Process boundaries help protect memory and control access, but they do not automatically guarantee absolute security. Processes can share the kernel, filesystem, network, and background services. Kernel vulnerabilities, overly broad permissions, misconfigured shared resources, or unvalidated data can still cause cross-process impact.

When stronger isolation is needed, systems may combine:

- Least-privilege user permissions and access control policies.
- Namespaces, cgroups, sandboxes, or operating system restriction mechanisms.
- VMs with separate guest kernels.
- Network and storage boundaries.
- Monitoring, patching, and controlling loaded code.

**Process isolation**, **container isolation**, and **VM isolation** should not be conflated. They create different boundaries and can be stacked.

## 9. How do processes use and share resources?

### 9.1. Memory

A process typically has its own address space, while physical memory is allocated by the operating system according to demand and policy. When memory is needed, the runtime or allocator library may request additional address regions; the kernel manages page mappings and system conditions.

Common situations:

- **Out of memory:** allocation fails or the operating system intervenes per policy.
- **Memory leak:** the process retains data that is no longer needed.
- **Peak memory growth:** many pieces of data/tasks coexist simultaneously.
- **Intentional sharing:** mapping memory regions between processes or using page-sharing mechanisms.

High RAM usage in a process does not necessarily indicate a bug; it must be compared against workload, caches, shared memory, virtual memory, and applied limits.

### 9.2. CPU

The operating system schedules runnable threads onto CPUs. A process with multiple runnable threads can utilize multiple logical CPUs, though this still depends on CPU count, resource limits, priority, and overall system load.

A process may show low CPU usage because:

- It is waiting on I/O or locks.
- There is no work in its queue.
- Threads are suspended or have not yet been allocated CPU time.
- It is CPU-throttled by policy.

High CPU usage may come from heavy computation, a buggy loop, processing too much data, or synchronization contention. Both per-process and per-thread utilization should be examined.

### 9.3. Files, networking, and devices

A process can open many files, create sockets, use devices, or access external services. The operating system controls operations according to permissions and limits. These resources can outlive a single operation, so the application must manage their lifecycles explicitly.

For example, a service opens database connections and keeps them in a pool. If the connection count is unbounded, multiple processes together may create too many connections, exhausting the database's capacity to serve. This issue involves both process resource management and application-layer policy.

### 9.4. Resource limits

The operating system or platform may enforce limits such as:

- CPU or processing time.
- Memory.
- Number of processes/threads.
- Number of open files or handles.
- File size, I/O, or other resources.

Limits can apply directly to a process, a user, a process group, a container, a VM, or the entire machine. Identify the right limiting layer before scaling up resources or optimizing the application.

## 10. Communication between processes

Because address spaces are typically separated, two processes cannot arbitrarily read/write each other's variables like two threads in the same process. They need **Inter-Process Communication (IPC)**.

| IPC mechanism | Idea | Use cases |
|---|---|---|
| **Pipe** | Transfers a data stream in one or two directions depending on type | Connecting the output of one process to the input of another |
| **Message queue** | Sends/receives messages through a queue | Decoupling sender and receiver in time |
| **Socket** | Communicates via a local or network endpoint | Client/server, independent services |
| **Shared memory** | Multiple processes map the same memory region | Exchanging large data volumes with lower copy overhead in certain cases |
| **Signal/event** | Notifies of an event or control request | Signaling stop, waking up, or reporting status |
| **File/storage** | Exchanges via data written to storage | Durable communication or batch exchange |

Each mechanism has distinct characteristics regarding latency, durability, ordering, security, and synchronization. Choosing IPC requires considering how to handle sudden termination of either the sender or receiver.

### 10.1. Shared memory requires synchronization

Shared memory allows multiple processes to access the same data, but it also introduces race condition risks. If two processes update a structure without a synchronization protocol, data can be overwritten or left in an inconsistent state.

You must design:

- Who has write permission and who has read-only access?
- How is the data structure updated atomically?
- How are locks/synchronization primitives created, owned, and reclaimed?
- If a process dies while holding a lock, how does the remaining process handle it?
- How are data versions and validity determined?

### 10.2. IPC is different from sharing libraries

Two processes loading the same shared library does not mean they have a data transmission channel between them. A library provides code/functionality; IPC provides a mechanism to exchange state between execution domains. If communication is needed, the application must use an IPC API or a shared service designed for that purpose.

## 11. Creating processes and launching programs

Operating systems have different APIs and process creation models. Conceptually, a launch request needs to specify:

- Program or command to execute.
- Initial arguments and environment.
- Identity/permissions of the new process.
- Working directory and inherited or granted resources.
- How the parent/child or manager tracks the new process.

### 11.1. Creating a process is not just loading a file

When a new process is created, the operating system does not simply read code from disk. It must also set up identifiers, permissions, the address space, the initial thread, handle tables, and scheduling state. The loader handles executable format and dependencies per platform mechanisms.

Some operating systems model process creation by cloning an existing process and then replacing the execution content; other platforms have APIs that create a new process directly with explicit configuration. These are different implementation details and do not change the general concept that **a process is an execution domain managed by the operating system**.

### 11.2. Inherited resources

Depending on the API and configuration, a child process may inherit or receive copied references to certain resources from its parent process, such as:

- Open handles/files.
- Environment and arguments.
- Certain permission settings, working directory, or signal configurations.
- Pre-established IPC channels.

Resource inheritance must be controlled. An unnecessary inherited handle can prevent a file or pipe from ever closing as expected, causing another process to keep waiting.

## 12. Process termination and resource reclamation

When a process terminates, the operating system must release the resources it manages. However, **process termination** and **completion of business work** are not always the same.

### 12.1. Normal termination

A thread or program may terminate after:

1. Completing assigned work.
2. Recording results or exit code.
3. Performing designed cleanup steps that can run.
4. Returning/closing resources per contract.
5. Terminating the process; the operating system reclaims remaining structures.

A process may have multiple threads; behavior when the main thread exits depends on the API and runtime model. One should not assume all background threads automatically finish their work or that all cleanup operations run in the order the application expects.

### 12.2. Abnormal termination

A process may be terminated due to a fatal error, administrative stop, exceeding limits, or a system failure. In these cases:

- Application cleanup code may not run.
- Data currently being written may be incomplete.
- Network peers may detect a closed connection.
- External locks or leases may only be released after a timeout.
- A transaction may need rollback or recovery per the storage mechanism.

Therefore, critical systems should design operations to be recoverable, using checkpoints, transactions, or idempotency as required, rather than relying on the process always terminating cleanly.

### 12.3. Exit codes and termination status

Many platforms allow a process to return an **exit code/status** to report an overall outcome to its parent process, shell, or manager. Code 0 is commonly used to indicate success in many command-line environments, though conventions and interpretation depend on the platform/application.

Exit codes do not replace logs or diagnostic data. They are usually only a compact signal about the outcome; to understand the root cause, one must combine error codes, logs, service state, and resource information.

## 13. Processes in virtual machines and containers

A process is an operating system concept, so it still exists when a program runs inside a VM or container. What changes is **which kernel manages the process** and **which resource boundaries are being applied**.

```mermaid
flowchart TB
    HW["Physical machine"] --> HV["Hypervisor"]
    HV --> VM["VM: Guest OS + kernel"]
    VM --> P1["Process A"]
    VM --> P2["Process B"]
    P1 --> C["May run in a container / namespace"]
    P2 --> C2["May run in another domain"]
```

The diagram merely illustrates layered relationships. A VM can run multiple processes directly or processes scoped inside containers. In common Linux containers, processes are managed by the host kernel that actually runs the container; if the container is inside a VM, that kernel is typically the VM's guest OS kernel.

### 13.1. A container is not a single process by definition

A container is an **isolated environment/group of processes** established using platform mechanisms. A container typically has a main process and may have child processes or multiple related processes. The engine/container runtime manages instance lifecycle, while the kernel remains the party that schedules threads and manages operating system resources.

Some deployment tools recommend one main process per container to simplify monitoring and termination, but that is an operational convention, not a platform definition that a container can only have one process.

### 13.2. A VM has its own kernel

A system VM boots a guest OS with its own kernel. Processes inside the VM are managed by the guest kernel just like processes of that operating system. The hypervisor manages CPU, memory, and device virtualization at the underlying layer.

Therefore, a bug inside a process typically affects the process domain; a guest kernel bug can affect the VM; a host/hypervisor bug can affect multiple VMs simultaneously. Incidents should be classified by layer rather than looking solely at PIDs.

## 14. Observing and diagnosing processes

When a program is slow or unresponsive, process information helps narrow down the root cause.

| Symptom | Questions to ask | Information groups to inspect |
|---|---|---|
| Process fails to launch | Is there a loader error, permission issue, format issue, or missing dependency? | Exit status, loader logs, configuration, permissions, and libraries |
| High CPU | Which thread is running? Is there a loop or heavy computation? | Per-process/per-thread CPU, stacks, profiler |
| Low CPU but unresponsive | Is it waiting on I/O, locks, or lacking work? | Thread states, wait reasons, I/O, queues |
| Continuously rising RAM | Is the heap, cache, buffer, or native memory growing? | Virtual memory, resident memory, heap profile, object counts |
| Many open handles | Are files/sockets forgotten unclosed, or is a pool kept too large? | Handle counts, file/socket lists, resource lifecycles |
| Lingering child processes | Is the parent collecting termination status or managing lifecycle properly? | Parent/child relationships, exit status, process table |
| One process affecting another | Is there contention on CPU, RAM, I/O, or shared resources? | Limits, usage levels, locks, IPC, and dependent services |

### 14.1. Do not look only at PID and CPU

The PID tells you which process is being observed; CPU tells you processing usage over a period of time. These two metrics are not enough to understand the full state. You should combine:

- Creation time and uptime.
- State of each thread.
- RAM usage, shared memory regions, and growth trends.
- Number of open files/handles/sockets.
- Identity and access permissions.
- Parent/child and supervisor process relationships.
- Logs, exit codes, kernel/runtime errors, and business outcomes.

One process may use little CPU while holding thousands of connections; another may have high CPU with no resource leaks. Diagnosis should rely on **symptoms combined with multi-dimensional evidence**.

### 14.2. Common design mistakes

- **Handle leaks:** opening resources without closing them on every exit path.
- **Orphaned child processes by management design:** spawning workers without monitoring, collecting status, or having a stop policy.
- **Too many processes:** creating a process per tiny unit of work, causing high startup, memory, and management overhead.
- **Resource contention:** multiple processes competing for CPU, RAM, connections, or I/O.
- **Overly broad permissions:** granting a process more permissions than its job requires.
- **Relying solely on RAM state:** process death loses progress because there are no checkpoints or durable state.

## 15. End-to-end example: document-processing service

Suppose a system has a service that receives documents, converts their content, and saves the results. One way to organize it:

```text
Coordinator process
    ├── Request-receiving thread
    ├── Status-monitoring thread
    ├── Worker process A
    │      ├── Data-reading thread
    │      └── Conversion thread
    └── Worker process B
           ├── Data-reading thread
           └── Result-writing thread
```

The coordinator process receives requests and assigns work. Workers A and B have separate memory domains if separated into processes; each worker can contain multiple threads sharing an internal heap. Processes exchange status via queues or sockets, rather than directly reading variables in each other's memory.

### 15.1. When a worker fails

If worker A fails:

1. The operating system records the process termination and status code per platform mechanisms.
2. Resources belonging to process A are reclaimed per system rules; external operations may require separate recovery.
3. The coordinator process detects that the worker has terminated via monitoring/IPC mechanisms.
4. The application checks how far A's work progressed and whether it can be retried.
5. If retried, the system must avoid duplicate writes or publishing an incomplete result file.

The process boundary makes memory bugs in worker A less likely to write directly onto worker B's heap, but it does not automatically protect shared data on storage or external services.

### 15.2. When the entire service is stopped

If both the coordinator process and workers terminate, threads inside those processes stop executing. The operating system reclaims their resources, but data already written to storage or messages already sent to other services may still exist.

When the service restarts, it needs to read durable state, determine which jobs are completed, which jobs need retrying, and verify whether external resources are still valid. This is the coordination between **process management** and **business lifecycle design**.

## 16. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "One program file has only one process." | Multiple instances can be launched from the same program. |
| "A process is a running thread." | A process is a management domain; it can contain multiple threads or other execution units. |
| "Each process has its own private physical RAM." | A process typically has its own virtual address space; physical pages may be shared or allocated per system mechanisms. |
| "Low CPU means the process is hung." | It may be waiting on I/O, locks, events, or have no work. |
| "Two processes running the same program share global variables." | Process memory is typically separated; sharing requires explicit mechanisms. |
| "When a process terminates, all written data is lost." | RAM/handles belonging to the process are reclaimed, but durable data and external side effects may still remain. |
| "Child processes always terminate when the parent process terminates." | Policy depends on the operating system and how processes are managed. |
| "A process is an absolutely secure sandbox." | It creates a useful protection boundary, yet still shares the kernel and can share system resources. |
| "A container is literally one process." | A container is an isolated environment/group of processes; multiple processes can exist inside. |
| "Application runtime and process are the same thing." | The runtime supports execution; the process is an OS-managed domain. The runtime typically operates inside the process. |

## 17. Key takeaways and application

When you need to understand a running program, examine the process through four questions:

1. **Which instance is it?** PID/identifier, creation time, program, and parent/child relationships.
2. **In which domain is it executing?** Address space, thread count, scheduling state, application runtime, and OS environment.
3. **Which resources does it own or use?** Memory, files, sockets, handles, devices, IPC, and limits.
4. **What happens when it fails or terminates?** Exit code, cleanup, reclamation, durable data, and recoverability.

A **process** is a way the operating system organizes a running program into a domain with an identifier, state, memory, permissions, and resources. It provides a useful management boundary for scheduling, protection, accounting, and resource reclamation; execution threads inside the process carry out specific work, while the runtime and application code collaborate to produce software behavior.

In **RUNTIME_FUNDAMENTALS**, understanding processes properly connects code, memory, resources, errors, and lifecycle into a unified model. Regardless of the language in which software is written, it still requires an execution environment and an appropriate state-management mechanism so it can run, communicate, terminate, and recover in a controlled manner.

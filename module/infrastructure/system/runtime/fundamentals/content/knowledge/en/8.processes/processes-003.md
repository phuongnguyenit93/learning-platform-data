# Private Address Space and Process-Owned Resources

A process can run concurrently alongside many other processes on a single machine. Each process needs a sufficiently independent execution environment so its code reads and writes its own data accurately, uses its granted resources, and does not arbitrarily corrupt the state of other processes. The operating system and hardware typically coordinate via a **private virtual address space**, resource management tables, and protection mechanisms.

This lesson belongs to the **Processes** chapter of **RUNTIME_FUNDAMENTALS**: understanding the runtime of programs and software in general, independent of any specific programming language. The focus is on the process model in systems with process management; embedded systems, virtual machines, hosts, or bare-metal environments may organize equivalents differently.

## Learning objectives

After this lesson, learners will be able to:

1. Explain a process's private virtual address space and distinguish it from physical memory.
2. Describe common regions in an address space and how the system maps and protects them.
3. Explain the role of address translation, page permissions, and memory sharing.
4. Classify process-owned resources, thread-owned resources, and system-managed resources.
5. Distinguish ownership, references, inheritance, and sharing of resources between processes.
6. Explain what is reclaimed when a process terminates and what can persist outside the process.
7. Read process and resource diagrams to analyze bugs, resource leaks, and isolation risks.

## 1. The process and its execution space

A **process** is an execution entity managed by the system. In a typical multitasking operating system, a process generally includes a program image, an address space, one or more execution threads, along with state and resources attached to the process.

A process is more than machine code. To run, it needs control state such as an identifier, scheduling state, protection metadata, memory mappings, resource objects, and relationships with other processes.

A conceptual model:

```mermaid
flowchart TB
    P["Process"]
    P --> A["Virtual address space"]
    P --> T["One or more threads"]
    P --> R["Resource reference table"]
    P --> C["Control and protection state"]
    A --> A1["Code, data, heap, stack, mapped regions"]
    T --> T1["Registers, stack, and per-thread state"]
    R --> R1["Files, sockets, pipes, IPC, handles"]
    C --> C1["PID, credentials, status, limits"]
```

The diagram shows the groups of state typically considered, not a mandatory data structure for every operating system. Some platforms integrate resource tables into internal kernel structures; some environments do not use PIDs or lack the process concept in the same sense.

### 1.1. Process differs from program

A **program** is an executable artifact or description, such as a binary file, script, or module. A **process** is a managed execution instance of a program in a specific environment.

The same program file can be launched multiple times, creating multiple processes with separate states, address spaces, and resources. Each process can receive different arguments, configurations, security identities, and launch times.

| Concept | Meaning | Example |
| --- | --- | --- |
| Program | Artifact that can be run. | Executable file of a data-processing tool. |
| Process | An execution instance managed by the system. | Two runs of the tool with two sets of arguments. |
| Thread | Schedulable unit of execution inside a process or runtime. | Threads reading data and generating reports inside the same process. |
| Work / job | Business unit or task to complete. | A report-generation request handled by one or more threads. |

A process can exist even if no thread is running on a CPU at the time of observation; it may be waiting on an event or resource. Conversely, a single process can have multiple threads while sharing most of its address space and process resources.

## 2. What is a private virtual address space?

An **address space** is the set of addresses that an execution context can reference according to system rules. On systems with virtual memory, a process typically sees a private **virtual address space**.

When code in a process reads or writes a virtual address, the memory management hardware and the operating system coordinate to locate the corresponding memory region, verify access permissions, and handle cases where a page is not yet ready or is invalid.

Two processes can use the exact same virtual address value, such as `0x400000`, yet that address can map to different physical pages. Therefore, a pointer in process A is not automatically a valid pointer in process B.

### 2.1. An address space is not pre-partitioned private RAM

The word "private" refers to the **address namespace and access permissions**, not that each process is given an isolated, fixed range of physical RAM. Virtual pages can:

- Map to different physical page frames.
- Map to the same physical page when legitimately shared.
- Have no backing physical page until accessed.
- Be paged out to secondary storage or reconstructed from a file per system mechanisms.
- Be reclaimed or remapped while the process runs.

The address space is a model used by the process; the memory subsystem decides how that model relates to RAM and other backing stores.

### 2.2. Diagram of two processes

```mermaid
flowchart TB
    subgraph PA["Virtual address space of process A"]
        A1["0x400000: code A"]
        A2["0x600000: data A"]
        A3["0x7FFF0000: stack A"]
    end
    subgraph PB["Virtual address space of process B"]
        B1["0x400000: code B"]
        B2["0x600000: data B"]
        B3["0x7FFF0000: stack B"]
    end
    A1 --> M1["Physical page X"]
    A2 --> M2["Physical page Y"]
    B1 --> M3["Physical page Z"]
    B2 --> M4["Physical page W"]
    A3 --> M5["Physical page V"]
    B3 --> M6["Physical page U"]
```

Virtual addresses in two processes can look identical while their contents and mappings differ. The numbers in the diagram are illustrative examples, not standard addresses of any specific platform.

## 3. Common regions in an address space

Actual layout depends on architecture, operating system, program format, runtime, and configuration. A common picture includes these regions:

| Region | What does it contain? | Characteristics |
| --- | --- | --- |
| Program code (*text/code*) | Machine instructions of the program and possibly part of libraries. | Usually mapped read-only and executable. |
| Initialized data | Global variables or data with initial values. | Usually has read/write permissions. |
| Uninitialized data (*BSS-like region*) | Region requiring default initial values by convention. | May not occupy corresponding space in the binary file. |
| Heap | Dynamically allocated memory during execution. | Can grow/shrink according to allocator mechanisms and limits. |
| Thread stack | Call frames, local variables, call state. | Each thread typically has its own stack. |
| Mapped library region | Code and data of shared libraries. | Code pages can be shared across processes. |
| File-mapped region | File contents or mapped data regions. | Can be used to share data or access files efficiently. |
| Shared/IPC region | Memory mapped jointly by multiple processes. | Requires synchronization protocol and appropriate permissions. |
| Guard region | Inaccessible region or region used to detect out-of-bounds access. | Can help detect stack overflow or invalid access. |

Not all systems place the heap and stack in the same direction or at the same locations. Some systems use multiple heap regions, multiple stacks, TLS regions, runtime regions, device-mapped regions, or other specialized regions.

### 3.1. Code and data have different permissions

A page containing code typically needs read and execute permissions but does not need write permission. Data that needs reading/writing typically does not need execute permission. Separating permissions in this way helps reduce the risk of data being interpreted as executable code.

Mechanisms such as **NX** (*No-eXecute*), **DEP** (*Data Execution Prevention*), and **W^X** policies (a region cannot simultaneously have write and execute permissions) may be used to mitigate certain types of exploits. Capabilities and enforcement depend on architecture, operating system, and configuration.

### 3.2. Stack and heap have different lifetimes

The stack is typically tied to a thread and call frames; stack space is reused when a function returns or a thread exits according to runtime rules. The heap is typically managed by an allocator and can persist across multiple function calls, or even be shared among threads in the same process.

One should not assume every local variable lives on the stack or every dynamically allocated object lives directly in a single heap. Compilers, runtimes, and allocators may optimize or manage memory differently, yet the stack/heap model remains useful for analyzing ownership and lifetime.

## 4. Address space protection mechanisms

A private address space helps isolate processes when supported by hardware and the memory management subsystem.

### 4.1. Address translation

On a CPU with an MMU, virtual addresses are translated through page table structures or an equivalent mechanism. The TLB typically caches recent translation results to reduce lookup overhead. If an address has no mapping or permissions disallow the operation, the CPU may raise an exception for the operating system to handle.

```mermaid
flowchart LR
    A["Instruction accesses virtual address"] --> B["MMU / address translation mechanism"]
    B --> C{"Valid mapping and permissions?"}
    C -->|Yes| D["Access physical page"]
    C -->|Page not present| E["Page fault / page handling"]
    C -->|No permission| F["Memory protection fault"]
    E --> G["Operating system checks and handles"]
    G --> D
```

Not every page fault is a program bug. A page might simply not yet be loaded from a file or physically allocated; the operating system can handle it and allow the instruction to continue. If the address or permission is genuinely invalid, the system may report an error and terminate the process.

### 4.2. Page tables and permissions

Mapping metadata typically records which virtual page corresponds to which physical frame along with associated permissions. Depending on architecture, permissions may include read, write, execute, user/privileged access, and other memory attributes.

When switching to another process, the system must ensure the CPU uses the correct address translation context. A mechanism such as switching page tables or address-space identifiers helps prevent the new process from accidentally accessing mappings of the old process.

### 4.3. Protection boundaries and their limits

Address space isolation prevents ordinary processes from arbitrarily reading/writing another process's private memory. However, it is not an absolute guarantee that all data is confidential or cannot be affected:

- Processes can actively share memory regions or IPC objects.
- The kernel, hypervisor, or privileged devices can access broader regions.
- Bugs in the kernel, drivers, or protection configuration can break isolation.
- Hardware side channels can leak information even when architectural access permissions are enforced.
- Processes running under the same user permissions may have other ways to interact or observe depending on system policy.

Therefore, **a private address space is an important layer of defense**, not a replacement for authentication, authorization, encryption, sandboxing, or other security controls.

## 5. What resources belong to a process?

Beyond memory, a process typically has many resources and states managed by the system. They can be grouped as follows:

| Group | Examples | Common management approach |
| --- | --- | --- |
| Identity and control | PID or process handle, state, parent/child relationships. | Managed by kernel or host. |
| Address space | Code, data, heap, stack, library, and shared mappings. | Memory subsystem and runtime coordinate. |
| File resources | File descriptors, file handles, I/O streams. | Process reference table points to system objects. |
| Communication | Sockets, pipes, endpoints, message queues, shared memory. | Managed by kernel, broker, or IPC service. |
| Identity and permissions | User/group identity, credentials, tokens, capabilities. | Enforced by security subsystem. |
| Execution environment | Arguments, environment variables, working directory, configuration. | Set up at launch and modifiable per rules. |
| Limits and statistics | Memory/CPU/file quotas, resource consumption. | Tracked by kernel, host, or orchestrator. |
| Signal/event state | Signal handling rules, timers, event subscriptions. | Depends on operating system and runtime model. |

Not all of these objects are **exclusively owned** by the process. Often the process only holds a handle or descriptor pointing to an object managed by the kernel or another service. The phrase "resources belonging to a process" in this lesson means resources attached to or referenced by the process within the scope of its lifecycle.

### 5.1. Process-level resources vs. thread-level resources

A process can contain multiple threads. Threads typically share the address space and most process resources, while each thread needs its own execution state.

| Typically attached to the process | Typically attached to each thread |
| --- | --- |
| Address space and mappings. | Program counter and register set when thread state is saved. |
| Shared process file descriptor/handle table in many systems. | Thread stack. |
| Credentials or tokens scoped to the process/security group per platform. | Scheduling state and potentially individual priority. |
| Working directory and initial environment. | Thread-local storage (TLS). |
| Open or referenced IPC resources. | Waiting state, synchronization, and thread metadata. |

Exact boundaries can vary. Some operating systems allow certain attributes to vary per thread; a runtime may also have managed user tasks that do not map one-to-one to kernel threads.

### 5.2. Why does the distinction matter?

If one thread terminates, that thread's stack and private state can be reclaimed, while the process's address space and sockets can still be used by other threads. If the process terminates, the system typically reclaims reference tables and resources attached to the process, though shared objects or external resources may still persist.

A shared socket should not be closed just because one thread exits if other threads still need it. Conversely, if a process has no remaining threads yet still holds open resources due to a management bug, process lifecycle and resource lifecycle may not align in some runtimes or hosts.

## 6. Handles, descriptors, and system objects

A process typically does not directly own hardware or kernel structures. It uses a **reference identifier** such as a file descriptor, handle, or capability to request that the system operate on the underlying object.

### 6.1. Descriptor model

Example on a descriptor-based system:

```mermaid
flowchart LR
    P["Process A"] --> T["A's descriptor table"]
    T --> D0["fd 0"]
    T --> D1["fd 1"]
    T --> D2["fd 2"]
    D0 --> O1["Input stream object"]
    D1 --> O2["Output stream object"]
    D2 --> O3["File or socket object"]
    O1 --> K["Kernel manages objects"]
    O2 --> K
    O3 --> K
```

A descriptor is a number or token used to look up an entry in the process's table. The descriptor number itself is neither the file contents nor the memory address of the kernel object.

On other systems, a handle may be an opaque value, capability, or reference per API convention. One should not assume every platform uses a POSIX-like descriptor table.

### 6.2. Descriptor duplication and shared state

When a descriptor is duplicated or inherited, two descriptors can reference the same underlying open object. In that case, certain state such as the read/write position may be shared, depending on the mechanism.

Conceptual example:

```text
Parent process: fd 4 ──┐
                       ├──> same open-file description
Child process:  fd 7 ──┘    (may share offset/state)
```

This differs from opening the same path twice independently. Two separate opens can create two open objects with independent read/write positions, even if both point to the same stored file.

### 6.3. Ownership and object lifetime

A system object can stay alive as long as valid references remain. A process closing a descriptor may only decrement the reference count; the object is actually freed when no references remain or when other system conditions are met.

This explains why:
- Closing a handle does not necessarily delete a file.
- Deleting a filename does not necessarily make already-open data vanish immediately.
- A shared memory region can persist after one process detaches from it, if system policy permits.
- Closing a socket at one end may let the other end observe connection state, without rolling back data already sent.

Lifecycle details depend on object type and operating system. When designing software, clearly specify who creates, who holds references, who closes, and who is responsible for cleanup.

## 7. Resource sharing between processes

A private address space does not prohibit sharing. Processes can exchange data using mechanisms provided by the system.

### 7.1. Memory sharing

**Shared memory** allows multiple processes to map the same data region into their respective address spaces. Each process may see that region at a different virtual address while referencing the same physical contents or shared memory object.

```mermaid
flowchart TB
    A["Address space A"] --> M["Shared memory region"]
    B["Address space B"] --> M
    M --> P["Shared memory object"]
```

Memory sharing is fast because data does not necessarily have to be copied through messages on every exchange. In return, processes need a synchronization protocol to avoid reading partially written data or overwriting each other's state.

Coordination tools may include inter-process mutexes, semaphores, futexes, events, or custom locking protocols. Specific mechanisms and cross-process usability depend on the platform.

### 7.2. Message-based IPC

Processes can also communicate via pipes, sockets, message queues, RPC, or host messaging mechanisms. This model typically provides a clearer boundary: the sender sends data, and the receiver receives the message and updates its own state.

| Mechanism | Characteristics | Notes |
| --- | --- | --- |
| Pipe | Byte stream between communication ends. | Requires framing conventions if the application needs message boundaries. |
| Socket | Local or network communication. | Can incur latency, connection errors, timeouts, and partial reads/writes. |
| Message queue | Messages stored in a queue per policy. | Must define ordering, durability, and behavior when the queue is full. |
| Shared memory | Multiple processes access the same memory region. | Requires synchronization and layout/version conventions. |
| RPC | Calling remote or brokered services via request/response interfaces. | A timeout does not prove the receiving side never executed the operation. |

### 7.3. Sharing does not mean identical permissions

The system can allow two processes to map the same pages with different permissions, such as read/write on one side and read-only on the other. Access permissions can be restricted by credentials, ACLs, capabilities, or sandbox policies.

When sharing, determine:
- Who creates the object and who has permission to open it?
- Who may read and who may write?
- Who synchronizes and who handles recovery if one party dies?
- Does the data persist after the creating process terminates?
- How are data version and consistency verified?

## 8. Resource inheritance during process creation

A new process can receive part of its state from its parent process or from the environment that created it. This is commonly called **inheritance** or resource passing.

Examples:
- Arguments and environment variables passed at launch.
- Initial working directory may be inherited.
- Certain descriptors or handles may be kept open for the child process.
- Certain security attributes, limits, and settings may be inherited or reset.
- The address space may be created fresh, copied via copy-on-write, or replaced with another program image, depending on the process creation operation.

### 8.1. Parent and child diagram

```mermaid
flowchart TB
    P["Parent process"]
    P --> E["Environment / arguments"]
    P --> H["Selected inheritable handles"]
    P --> C["Request child creation"]
    C --> CH["Child process"]
    E --> CH
    H --> CH
    CH --> M["Child address space per creation rules"]
```

The diagram only shows the ability to pass certain attributes; it does not assert that the child always receives an exact copy of all parent state.

### 8.2. Copy-on-write

Some systems may use **copy-on-write (COW)** when creating a process or duplicating memory regions. Instead of immediately copying all pages, the system lets two address spaces share read-only references to the pages for a time. When one side writes, the system creates the necessary copy and updates the mapping so both sides have independent data.

```mermaid
flowchart TD
    A["Before write: A and B both map page P"] --> B{"Process B writes to P?"}
    B -->|No| C["Continue sharing page P"]
    B -->|Yes| D["Create copy P' for B"]
    D --> E["A -> P; B -> P'"]
```

COW reduces initial copy overhead, though the first write may incur a page fault and copy cost. This is an implementation optimization, not a guarantee that all parent/child memory changes are isolated from the start in every API.

### 8.3. Handle inheritance requires policy

Inheriting every open handle can cause the child process to hold resources longer than intended or accidentally receive unnecessary permissions. Many systems provide non-inheritable flags or close-on-exec mechanisms when executing a new image. Safe design should pass only required resources and close the remaining references.

For example, a parent process spawns a child process to handle data. If an unnecessary log-writing descriptor is inherited, the log file may stay open after the parent terminates because the child still holds a reference. A pipe whose write end is unintentionally held by the child can also prevent the reader from ever receiving an end-of-stream signal.

## 9. Resource reclamation upon process termination

When a process terminates, the system typically reclaims resources exclusively attached to the process and its threads. However, one must distinguish **internal resources**, **references to system objects**, and **external effects**.

| Upon process termination | Common behavior | What must not be assumed |
| --- | --- | --- |
| Address space | Private mappings are unmapped and pages are released if no other references exist. | All physical pages are immediately zeroed or no longer shared. |
| Thread stacks and state | Thread state of the process is reclaimed. | Any external tasks started by the process also terminate automatically. |
| Descriptors/handles | Process-owned references are typically closed/released per rules. | Remote files, devices, sockets, or shared objects are deleted. |
| Shared memory | The process's mapping is removed. | The shared memory object is always destroyed when its creator terminates. |
| Created files | Descriptors close; written data may remain. | File contents are rolled back. |
| Sent network/IPC requests | The process no longer receives responses. | The receiver definitely has not processed the request. |
| Tasks on external services | Depends on the external party's logic. | Tasks self-cancel along with the requesting process. |

### 9.1. Reclaimed memory does not mean rolled-back side effects

Suppose a process sends a payment command to a remote service and is terminated before receiving the response. When the process dies, the operating system reclaims its address space and closes its socket per platform mechanisms. Yet the remote service may already have received and processed the request.

Therefore, **process termination does not mean external transactions are canceled**. Safe retries require request identifiers, status lookups, or idempotent retry mechanisms per system contract.

### 9.2. Last reference and object lifetime

Some kernel or IPC objects are reference-counted. When a process closes a handle, the object can remain alive because another process or system service still holds a reference. Conversely, an object may be freed when the last reference disappears, depending on the object type.

This is why three concepts should be separated:
- **Process lifetime:** how long the process entity exists.
- **Reference lifetime:** how long a process holds a handle/descriptor.
- **Object lifetime:** how long the resource actually exists in the system.

These three intervals are related but do not always coincide.

## 10. Resources, limits, and leaks

Process-owned resources are typically bounded so that one program cannot consume unlimited resources of the machine or other users.

### 10.1. Types of limits

- **Memory:** address space, resident RAM, commit, or host quota.
- **CPU:** processing time, quota, or priority level.
- **Files/handles:** number of open descriptors or held objects.
- **Processes/threads:** limit on child processes, threads, or tasks.
- **I/O and networking:** bandwidth, connection counts, rates, or service quotas.
- **IPC:** shared region size, queue capacity, semaphore or endpoint counts.

Limit names and measurement units depend on the system. For example, "process memory" may be reported as virtual size, resident set, private bytes, or container limit; these metrics are not synonymous.

### 10.2. Resource leaks

A **resource leak** occurs when a component retains resources longer than necessary or loses the ability to release references it created. Examples:
- Opening files repeatedly without closing them.
- Creating a socket per request and failing to release it.
- Spawning threads or tasks without reclaiming/awaiting them per contract.
- Retaining references to large objects so memory cannot be reclaimed.
- Inheriting unnecessary handles into child processes.
- Failing to release locks or shared regions upon completion.

Leaks can accumulate in long-lived processes. If a process terminates, the operating system usually reclaims many process-bound resources, but that does not replace proper lifecycle management while running. External resources or objects with other references may still remain.

### 10.3. How to monitor

| Indicator | Diagnostic question |
| --- | --- |
| Handle count rising over time | Are handles opened without closing? Are handles being inherited? |
| Private memory rising continuously | Are references retained, caches unbounded, or heap unreclaimed? |
| Thread count rising without dropping | Are new threads created without reuse or termination? |
| Network connections not decreasing | Are error paths skipping socket closure? Is a pool unbounded? |
| Child processes still lingering | Who is responsible for waiting, monitoring, and reaping child status? |

Measure over time and under realistic load. Memory growth during startup can be normal behavior; one snapshot alone cannot prove a leak.

## 11. Example: two processes processing the same data

Suppose an application splits work into a coordinator process and a worker process. The coordinator reads configuration, creates jobs, and sends data to the worker. The worker computes and returns results.

### 11.1. State partitioning

| Component | Address space | Resources | Responsibilities |
| --- | --- | --- | --- |
| Coordinator process | Coordination code, configuration, job dispatch state. | Socket/pipe to worker, log files, queues. | Create jobs, monitor, aggregate, and handle worker disconnects. |
| Worker process | Processing code, temporary buffers, job data. | Own I/O resources, result-return connection. | Process job chunks and report status. |
| Operating system/host | Mapping structures and kernel state. | Process table, descriptors, quotas, CPU schedule. | Memory isolation, resource allocation, dispatching. |
| Data store or external service | Service's own managed space. | Durable records, transactions, endpoints. | Persist results per its own contract. |

### 11.2. Data path and sharing boundaries

```mermaid
flowchart LR
    O["Coordinator process"] -->|Job message| W["Worker process"]
    W -->|Result / error| O
    O --> DB["Service or data store"]
    W --> DB
    O -.-> OS["OS / host managing processes and resources"]
    W -.-> OS
```

The two processes have separate address spaces yet still communicate through granted channels. If shared memory is used instead of message passing, a shared mapped region and synchronization protocol must be added. If the worker dies, the coordinator must determine what state the job is in; it must not assume data held by the worker in RAM was durably saved.

### 11.3. When a worker terminates unexpectedly

1. The operating system records the worker process termination and reclaims its private resources per rules.
2. The coordinator process may observe process status, a closed socket, or an error message.
3. The coordinator cross-checks the job identifier and saved state.
4. If it is uncertain whether the worker wrote the result, the system must query status or safely retry.
5. A new worker can be spawned to reprocess the remaining valid work.

This example shows that memory isolation supports independence, while resource protocols and job state determine recoverability.

## 12. Processes and isolation in containers or virtual machines

Process concepts remain useful in isolated environments, though visibility scopes and shared resources can change.

### 12.1. Containers

Containers typically rely on kernel mechanisms to isolate or restrict certain views and resources such as PIDs, mounts, networking, users, CPU, and memory. Processes inside a container are still processes managed by the host kernel; a container does not necessarily have its own kernel.

A process's address space is still protected by the kernel's memory mechanisms. Resource limits may apply to a process group or container scope, not just a single PID.

### 12.2. Virtual machines

In a system virtual machine, the guest OS manages processes and address spaces inside the guest. The hypervisor manages virtual machine resources and maps guest memory to physical resources. Thus there are multiple layers of isolation:
- Process address space inside the guest.
- Guest-visible address space and physical memory.
- How the hypervisor partitions and protects memory across virtual machines.

One should not equate process address spaces with virtual machine boundaries. They are different layers of abstraction.

## 13. Common misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| "Each process has its own private physical RAM range." | Each process typically has a private virtual address space; pages can be shared or loaded on demand. |
| "Two processes with the same virtual address hold the same data." | Identical virtual address numbers can map to different physical pages. |
| "A process is a running thread." | A process is a management entity; it can contain multiple threads or wait without running on a CPU. |
| "All resources reside inside the address space." | Many resources are kernel objects, handles, sockets, or host state outside user memory. |
| "A process completely owns every handle it holds." | A handle is typically a reference to an object managed by the kernel or a service. |
| "When the parent exits, all resources the child received are deleted." | Inherited resources follow their own rules; objects may still have references elsewhere. |
| "If a process dies, remote transactions are rolled back." | External side effects may have already occurred and persist after the process terminates. |
| "A private address space guarantees absolute confidentiality." | Isolation is one layer of protection; intentional sharing, kernel bugs, configuration, and side channels still matter. |
| "Resources are freed immediately when one handle closes." | An object may stay alive if other references or separate lifecycle policies exist. |
| "A container is a process with its own kernel." | Containers typically isolate processes on the same host kernel; isolation strength depends on deployment mechanisms. |

## 14. Self-check exercises

### Exercise 1. Same virtual address

Two processes both access virtual address `0x600000`. Explain why the data they read can differ and what mechanism prevents process A from arbitrarily writing into B's private data.

**Hint:** Each process has its own address mapping via page tables or an equivalent mechanism. Page permissions and execution modes are checked on access. Identical VA values do not mean the same physical page.

### Exercise 2. Thread exits while process stays alive

A process has four threads. One thread exits while the other three continue handling requests. Which resources can be reclaimed, and which resources remain shared?

**Hint:** The exiting thread's stack and private state can be reclaimed. The address space, many handles/descriptors, and process resources remain if used by the other threads. Details depend on the operating system and runtime.

### Exercise 3. Descriptor inheritance

A parent process creates a child process. Both hold references to the same open file object. Why does closing the descriptor in the parent not necessarily free the object or end the data stream?

**Hint:** The child may hold another reference to the same open object. Objects are managed by reference rules; all relevant references must be closed. The same open object can also share state such as offset.

### Exercise 4. Process dies after sending a request

A worker sends an update request to a data service and is terminated before receiving the response. What can be concluded? What design is needed for safe coordination?

**Hint:** We only know the worker was lost; we cannot know for sure that the request was not processed. A job identifier, status lookup, idempotency, or compensating procedure per contract is needed.

### Exercise 5. Continuously growing resources

A service shows open socket counts rising with request volume and not dropping when load decreases. List the places to check and how to distinguish an intentional pool from a leak.

**Hint:** Check success/error paths, timeouts, cancellations, socket closures, pool limits, and reference counts. Measure over time and load; a valid pool has clear limits and reuse policies.

## Key takeaways

- A **process** is an execution entity managed by the system; program, process, thread, and job are distinct concepts.
- A **private virtual address space** creates an independent address view and access-permission boundary; it does not mean the process owns a private range of physical RAM.
- Code, data, heap, stack, library, and mapped regions can carry different permissions; the memory subsystem translates addresses and enforces permissions.
- **Process-owned resources** include control state, file references, sockets, IPC, identities, configuration, and limits; many actual objects are managed by the kernel or host.
- Threads typically share the address space and many process resources, while having separate registers, stacks, and scheduling states.
- Sharing, inheriting, and closing handles must follow clear rules; process lifetime, reference lifetime, and system object lifetime do not necessarily coincide.
- Terminating a process typically reclaims private resources, but does not roll back effects already sent externally or delete every object that still holds references.
- Memory isolation is an important layer of protection in general software runtimes; it must be combined with proper permissions, sharing protocols, and resource management.

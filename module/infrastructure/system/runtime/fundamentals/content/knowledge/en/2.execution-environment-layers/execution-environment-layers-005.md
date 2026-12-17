# Operating System Services Used and Wrapped by the Runtime

A running program needs many capabilities that its own instructions cannot supply by themselves: creating execution threads, allocating memory, opening files, sending data over a network, checking the time, or verifying access permissions. On systems with an operating system, those capabilities are typically provided through **operating system services**. Components of the **runtime** can use, organize, and wrap these services so the program works more conveniently, safely, and consistently.

This lesson belongs to the **Execution Environment Layers** part of **RUNTIME_FUNDAMENTALS**. Here, *runtime* is understood in the general sense as the mechanisms, components, and conditions supporting a program or software **during execution**; it is not assumed to be the runtime of a specific programming language.

## 1. Where Do Operating System Services Sit in the Execution Environment?

**Operating system services** are capabilities organized, managed, or provided by the operating system so programs can use computer resources. They include mechanisms in the OS kernel and, depending on the platform, system libraries or services running in user space.

Ordinary programs do not arbitrarily access every hardware resource. Instead, they use interfaces permitted by the system; the operating system performs access control, resource management, scheduling, and coordination of hardware or related components.

In a common design, the path can be pictured as follows:

```mermaid
flowchart TD
    A["Running program / software"]
    R["Runtime support components<br/>Libraries, resource managers,<br/>I/O mechanisms, task schedulers..."]
    U["System interfaces<br/>OS APIs, system libraries,<br/>system calls"]
    K["Operating system services<br/>Processes, memory, files, network,<br/>synchronization, time, security"]
    H["Hardware and external resources"]
    A -->|"Requests operation"| R
    R -->|"Translates and delegates"| U
    A -.->|"May call directly"| U
    U --> K
    K <--> H
    K -->|"Result or error"| U
    U --> R
    R --> A
```

The diagram is a **conceptual model**, not a mandatory structure for every system. Several points must be understood accurately:

- The **kernel** manages resources and mechanisms needing protection; user-space programs usually interact with the kernel through **system calls** or higher-level APIs implemented by system libraries.
- Not every API called an "OS API" enters the kernel for every operation. Some work, such as data formatting, buffering, or domain name resolution, may be performed partly in user space or via other services.
- **A runtime is not necessarily an independent tier, a separate process, or a standalone product.** It may be a library linked into the program, a host program, an embedded execution system, or a collection of mechanisms inside the application itself.
- A program can also call OS APIs **directly**, bypassing a separate wrapper layer. In that case, the conditions of the execution environment still apply.
- The operating system does not replace business logic. It manages capabilities and resources so the program can carry out that logic.

## 2. How Does "Using" Differ from "Wrapping"?

When a runtime component **uses** an operating system service, it invokes a capability provided by the OS to perform work: creating a thread, opening a file, waiting on network data, or measuring time.

When a runtime **wraps** a service, it adds an interface or policy on the program side. A wrapper layer can:

1. **Simplify interfaces:** combine multiple low-level operations into one high-level operation such as "read entire file".
2. **Standardize usage:** provide a resource type, error structure, or processing model usable across multiple platforms.
3. **Manage resource lifecycles:** allocate, reuse, track, and release memory, threads, connections, or handles.
4. **Coordinate execution:** queue tasks, wait on I/O, wake waiting work, or limit concurrent jobs.
5. **Apply policies:** control timeouts, retry when appropriate, buffer/cache, enforce resource limits, or shape how errors are reported to the program.

Example: an application-level "read a file's contents" operation may cause the runtime support layer to validate inputs, open the file via OS APIs, read data in chunks, handle errors, close the handle, and return the result. The operating system provides access permissions and I/O mechanisms; the runtime provides how the operation is organized.

**Wrapping does not mean owning or replacing the underlying service.** A runtime layer can assign unified error names and formats, yet cannot manufacture permission to open a file when the operating system has denied that permission. Nor can the runtime guarantee the network is always connected or resources are always available.

## 3. Groups of Operating System Services Commonly Used

| Service Group | What the OS Typically Provides or Coordinates | What the Runtime May Wrap It For | Typical Risks / Errors |
| --- | --- | --- | --- |
| **Processes and threads** | Create/terminate processes, manage threads, schedule, wait on events | Launch work, manage thread pools, await or collect results | Cannot create thread, process exits, task stuck |
| **Memory** | Address spaces, page mapping, memory protection, region allocation mechanisms | Allocate objects/buffers, manage heap, reuse memory regions | Out of memory, limit exceeded, invalid memory access |
| **Files and storage** | Open/read/write/close files, access permissions, metadata, file systems | High-level read/write APIs, buffering, handle release | Path not found, missing permissions, disk full |
| **Networking** | Sockets, data transmission/reception, protocol handling at appropriate layers | Connect, read/write data streams, manage connection pools, timeouts | Port busy, connection refused, network loss, timeout |
| **Synchronization and IPC** | Locks, wait/wake primitives, IPC mechanisms depending on OS | Mutexes, task queues, inter-process communication, concurrency coordination | Deadlock, contention, queue backlog |
| **Time and timers** | System clock, interval measurement clock, wait/timer mechanisms | Measure duration, schedule timeouts, run periodic jobs | Clock drift, misconfigured timeout |
| **Devices and I/O** | Drivers, device interfaces, I/O completion notifications | Data streams, handling devices via common interfaces, buffers | Device unavailable, I/O failure |
| **Identity and security** | Users, permissions, protection boundaries, isolation mechanisms | Pre-checks, error translation, credential management, applying custom limits | Permission denied, unable to access resource |
| **System information and events** | Process arguments, signals/notifications, status information | Access runtime config, logging, handle shutdown requests | Missing config, improper signal handling |

Not every platform provides all groups above with the same API names or the same level of guarantees. For instance, an application running in a sandbox may only be permitted a subset of functions that exist on the host OS.

## 4. Three Interaction Groups to Understand Deeply

### 4.1. Processes, Threads, and Scheduling

In general-purpose multitasking operating systems, the OS is responsible for managing processes, threads, and distributing CPU time. When software needs to perform multiple tasks, the runtime can organize tasks and map them onto OS-managed threads.

Three concepts must be distinguished:

- **Process:** resource management and address-space boundary of a run on an OS with processes.
- **OS thread:** unit scheduled by the OS for execution; multiple threads can belong to the same process.
- **Runtime-organized task:** higher-level unit of work such as a job, coroutine, or callback; does not necessarily correspond one-to-one with a dedicated thread or process.

For example, a runtime can use a few OS threads to handle thousands of tasks waiting on I/O. Conversely, a program may use only a single thread yet handle many connections via I/O readiness notification mechanisms. **The number of tasks does not directly equal the number of threads, and the number of threads does not directly equal the number of processes.**

When a task has to wait for disk or network, the runtime can choose **blocking waits** or use **non-blocking, asynchronous, or event-notification I/O** capabilities supported by the platform. "Asynchronous" describes how work is coordinated; it does not by itself prove there are more CPU threads or that all operations run in parallel.

### 4.2. Memory: Resource Provided by OS, Policy Organized by Runtime

Modern operating systems usually provide virtual address spaces and memory protection/mapping mechanisms for processes. A runtime or allocator library may acquire memory regions from the OS, then subdivide and distribute them for the program's data structures.

Conceptual flow:

```text
Program needs a buffer
    -> allocator / memory manager of runtime or library
    -> requests or reuses an existing memory region
    -> when necessary, interacts with OS memory mechanisms
    -> returns usable memory region to the program
```

This explains why two "allocate memory" calls from the application **do not necessarily produce two system calls**. The memory management layer can reuse already-held regions. Conversely, a process may hit memory errors or limits even while the host server generally has free RAM, due to process limits, container limits, address-space limits, or allocation policies.

**Application heap**, **process virtual memory**, **physical RAM**, and **storage capacity** are different categories. When diagnosing, state clearly which quantity is being measured. Memory reclamation also varies by runtime and library: it may use explicit deallocation, lifetime management, or automatic collection mechanisms; not every program has a garbage collector.

### 4.3. Files, Devices, and Networks: Resources Opened, Used, and Released

I/O operations typically have an **open resource identifier**, such as a file descriptor or handle, so the system knows which resource the execution is using. A runtime can place an easy-to-use object or interface on top of that identifier.

Example with a file-read operation:

| Step | What the Program Wants | Possible Role of the Runtime | Role of the Operating System |
| --- | --- | --- | --- |
| 1. Open | Access file by path | Normalize parameters, translate open-mode options | Resolve path in context, check permissions, grant handle if successful |
| 2. Read | Receive an amount of data | Manage buffers, convert data into suitable structures | Perform read request based on file system, cache, and device |
| 3. Error handling | Know why operation failed | Translate error codes into useful messages/error objects | Return statuses such as file not found, access denied, I/O error |
| 4. Close | Stop holding the resource | Ensure close function or corresponding release mechanism is called | Release reference/handle and update related state |

With networking, the idea is similar: software requests opening a socket, connecting, listening, or transmitting/receiving data. The runtime can manage timeouts and established connections, yet **actual connectivity** still depends on the network, system policies, and the peer machine.

Three common misconceptions must be avoided:

- **Successfully writing a file does not automatically mean data is durable on the storage device.** Data may still sit in buffers/caches; durability guarantees depend on write protocols, sync mechanisms, and the storage system.
- **Successfully sending data does not mean the receiving system has succeeded in business processing.** Socket-operation guarantees and application-level responses from the other side are two different things.
- **Closing a runtime-managed resource does not mean all external activity has finished.** For example, work on another server may continue after our process disconnects.

## 5. Time, Synchronization, Events, and Access Permissions

### 5.1. Clocks and Timeouts

Execution environments usually need two types of time information:

- **Wall clock:** tells the actual calendar date and time; can be adjusted by time synchronization or machine configuration.
- **Monotonic clock (non-decreasing clock in the sense of not jumping backward):** suitable for measuring elapsed durations and computing timeout deadlines; details of behavior during system sleep/suspend vary across platforms.

A runtime can provide APIs to "get current timestamp", "wait 500 ms", or "cancel if expired", yet wake-up precision still depends on clock resolution, scheduling mechanisms, and system load. A timeout expresses a **desired time limit**, not a promise that the operating system will halt every piece of work to the exact millisecond.

### 5.2. Synchronization and Communication Between Execution Units

When multiple threads access shared state, the runtime can provide locks, queues, or coordination mechanisms, sometimes built on OS synchronization primitives. When processes need to exchange data, they can use **IPC (inter-process communication)** mechanisms such as pipes, sockets, shared memory, or message queues depending on the system.

A mutex can prevent two threads from concurrently updating data out of order, yet **does not prevent deadlocks if locks are acquired in the wrong order**. Likewise, a task queue can coordinate work conveniently yet does not by itself guarantee all work completes; resource limits, process crashes, or overload can still cause jobs to fail.

### 5.3. Permissions and Protection Boundaries

The operating system decides whether a process or security context is allowed to access a specific file, network port, or resource. The runtime can perform early checks, present clearer errors, or add its own sandbox, yet **has no authority to bypass OS controls** merely because it provides a high-level API.

For example, the same program reading `/data/orders` may succeed when run under an authorized account and fail when run under another account. This is an **execution environment / access permission** difference, insufficient evidence to conclude the data-reading algorithm is buggy.

## 6. End-to-End Example: A Service Receiving Requests and Writing Orders

Suppose software has a server program `order-service`. While running, the program receives requests over the network, validates data, and saves records. Let us see where OS services appear.

```mermaid
sequenceDiagram
    participant A as Program order-service
    participant R as Runtime support mechanisms
    participant O as OS APIs / services
    participant X as External resources
    A->>R: Initialize server on a port
    R->>O: Create socket, bind, listen
    O-->>R: Handle or error
    R-->>A: Server ready / startup error
    X->>O: Network request
    O-->>R: Data / socket event
    R-->>A: Request to process
    A->>R: Write order
    R->>O: Open/write storage resource
    O-->>R: I/O result or error
    R-->>A: Operation result
    A->>R: Build response
    R->>O: Send data
    O-->>X: Response over network
```

In this example:

1. **The program** decides when to accept requests, what data to validate, and what information to persist.
2. **The runtime or supporting libraries** organize sockets, buffers, event queues, manage timeouts, and turn results into interfaces the program uses.
3. **The operating system** controls sockets, CPU time, memory, storage access, and related resources.
4. **The execution environment** determines whether the port is available, whether the process has write permission, whether resources suffice, and whether external clients can reach it.

Suppose two instances run on the same machine. Instance A opens port `8101`, and instance B is configured to also open port `8101` in the same network address space under standard bind conditions. Instance B may receive an **address/port already in use** error. The OS returns the error from the socket operation; the runtime propagates that error up to the program. The runtime providing a convenient `startServer(...)` API does not erase OS port-ownership rules. Some socket options and OSes allow controlled port-sharing models, so "duplicate port always fails" should not be treated as an absolute rule.

Suppose next that the port opened successfully, yet when saving an order the program encounters a missing directory write permission error. The process may still exist and accept connections, yet the business function fails. The failure here belongs to **storage services / execution environment permissions**, distinct from a port-bind error and distinct from an order-data error.

## 7. How Far Does Wrapping Provide Portability?

One benefit of runtimes and supporting libraries is reducing how often programs must understand OS-specific APIs. For example, an `openFile(path)` interface may be implemented via different mechanisms across platforms while still returning results with a relatively similar shape.

However, **similar interfaces do not guarantee completely identical behavior**. Operating systems and environments can differ in:

- Path rules, case sensitivity, allowed characters, and file link handling.
- Types and scopes of access permissions, user/group mechanisms, protection policies.
- Limits on handles, processes, threads, ports, and memory.
- Asynchronous I/O features, event notifications, clock resolution, and scheduling behavior.
- File system and storage properties: atomicity of individual operations, caching, and durability guarantees.
- Signal mechanisms, process termination, inter-process communication, and configuration methods.

Therefore, a runtime can **partially hide interface differences**, while the program still needs to verify the guarantees the actual system provides. A good wrapper layer should also preserve enough error context so root causes at lower layers are not lost.

### Containers, Virtual Machines, and Sandboxes

- **Containers** on many platforms share the host machine's kernel while using isolation or resource-limiting mechanisms. Program operations remain governed by the kernel and container policies; a container does not by default have its own kernel.
- **System virtual machines** can run their own guest operating system. A program inside a VM uses guest OS services, and requests to hardware are supported by the virtualization layer and host system according to the specific architecture.
- **Sandboxes or host programs** may expose only a subset of APIs. Programs inside use capabilities permitted by the host program; one cannot infer they directly access all OS services.

These layers add runtime conditions and access boundaries. They do not alter the fundamental principle: an operation requires a sufficiently privileged component to serve the request.

## 8. When There Is No General-Purpose Multitasking OS

Not every program runs on an operating system with process concepts, system libraries, and kernel calls like a standard computer.

On **bare-metal** systems, a program can directly manage memory, interrupts, timers, and devices via hardware mechanisms or support libraries. On a real-time operating system (**RTOS**), scheduling, synchronization, and I/O services may be provided through APIs and task models different from server OSes.

Therefore, the items "kernel", "process", and "system call" in this article describe common models, **not mandatory prerequisites for having a runtime**. The general question remains: *Who provides execution capability, manages resources, and controls access?* It could be a general-purpose OS, an RTOS, firmware, a host program, or coordination across multiple components.

## 9. Diagnosing Incidents by Service Layer

When an operation fails, trace the chain **program request → wrapper layer → OS API/service → actual resource** to pinpoint where the fault lies.

| Symptom | Group to Check First | Diagnostic Questions |
| --- | --- | --- |
| Cannot open file | Files, paths, permissions, namespaces | Does the file exist in the environment visible to the process? Does the executing identity have sufficient permissions? |
| Cannot open port | Sockets, network namespaces, configuration | Is the port already in use or restricted by policy? Which address is the program binding to? |
| Task responds slowly or hangs | Scheduling, locks, I/O, dependencies | Is it waiting on locks, network, disk, or lacking CPU resources? |
| Program fails on allocation | Memory, resource limits | What is the process/container limit? At which layer is memory being used? |
| Resource usage climbs without dropping | Lifecycle of handles, sockets, memory regions, buffers | Are files/connections left unclosed? Are queues retaining unneeded objects? |
| Unusual timeouts | Timers, CPU scheduling, system load, network | Which clock is used? Which wait is the timeout measuring? Are tasks piling up in queues? |
| Process exists, yet features fail | Program logic and dependent services | Is the process actually serving requests? Are there I/O, permission, or external service errors? |

A practical workflow:

1. **Identify the specific operation** that failed: opening a file, network connection, creating a thread, allocating memory, or business processing.
2. **Record execution context:** program version, platform, running account, configuration, resource limits, and failure timestamp.
3. **Find the root error from API/resource:** preserve error codes or root causes if available; a "startup failed" message may just be a wrapper message.
4. **Inspect the corresponding layer:** business code, runtime mechanisms, OS permissions and limits, or external resource/service status.
5. **Verify after fixing:** test the specific feature and monitor resource lifecycles, rather than only confirming the process appeared.

Application logs reflect what the program and runtime observe; OS observability tools can show processes, threads, handles, sockets, and resource consumption. **Both perspectives complement each other**: an error reported by the runtime may stem from OS policy or external resources, whereas the OS only shows an I/O operation failed without understanding business rules.

## 10. Self-Check

**Question 1.** A runtime provides a unified file-reading function across multiple operating systems. Does that guarantee the application can always read every path?

**Answer:** No. The runtime can unify interfaces, yet file existence, path rules, access permissions, and device state still depend on the execution environment.

**Question 2.** A runtime manages 10,000 tasks waiting on network connections. Can we conclude it creates 10,000 OS threads?

**Answer:** No. Many tasks can be organized over a smaller number of threads using event-driven I/O or other scheduling approaches. One must know the system's execution model.

**Question 3.** A program writes data successfully through a high-level API. Can we assert the data has been stored durably and the receiving system has finished processing?

**Answer:** No. Local write return, storage durability, and processing outcome at the receiver are different levels of guarantees.

**Question 4.** Can an application in a container bypass host kernel limits or permissions by default?

**Answer:** No. With kernel-sharing container models, processes remain subject to kernel control and related isolation/limit policies.

**Question 5.** On a bare-metal device with no multitasking kernel, does the runtime concept still make sense?

**Answer:** Yes. Runtime remains the conditions and mechanisms when a program executes; the source providing capabilities may be firmware, libraries, hardware, or a host program rather than general OS services.

**Key takeaway:** The runtime of a program/software typically **uses** operating system services to access resources and may **wrap** those services into higher-level interfaces, coordination mechanisms, or policies. Wrapper layers make development and operations more convenient, yet the permissions, limits, errors, and guarantees of the underlying system must still be clearly understood.

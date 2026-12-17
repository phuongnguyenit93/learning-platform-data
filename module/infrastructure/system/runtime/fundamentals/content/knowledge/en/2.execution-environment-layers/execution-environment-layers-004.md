# User Space, Kernel Space, and Privilege Levels

## 1. Why Does a Runtime Need Multiple Environment Layers?

A running program commonly needs to read files, send data over the network, create threads, request additional memory, and receive events from devices. However, if every program were permitted to interact directly with hardware and with each other's memory regions, a small bug or a malicious program could bring down the entire system.

Many general-purpose operating systems solve this problem by separating **user space** and **kernel space**, combined with **execution privilege levels** supported by the hardware architecture. Ordinary programs run with restricted privileges; operations requiring control over system resources are handed off to the operating system kernel through checked interfaces.

This lesson belongs to the **Execution Environment Layers** chapter of the **RUNTIME_FUNDAMENTALS** module — studying runtimes independently of programming languages. Here, **runtime** refers to the execution phase and supporting environment of programs/software in general, not only the runtime of a specific language, virtual machine, or framework.

**Core idea:** three related but distinct concepts must be separated:

1. **Space:** within what address scope or environment are code and data organized, mapped, and protected?
2. **CPU mode / privilege level:** which privileged operations is the hardware permitting the currently running code to execute?
3. **Principal permissions:** which resources is the operating system allowing a user, process, or software component to access?

## 2. Terms to Understand Correctly

| Concept | Meaning | Examples |
| --- | --- | --- |
| **User space** | Execution region/context where most application and library code runs, with resource access restrictions enforced by the OS and hardware | Web browsers, web servers, CLI programs, runtime libraries |
| **Kernel space** | Context and memory regions reserved for the OS kernel and components operating with kernel privileges | Scheduler, memory management, system call handling; many types of drivers |
| **User mode** | Less-privileged CPU mode, typically used to execute application code | Computational instructions inside an ordinary process |
| **Kernel mode** | More-privileged CPU mode, typically used when executing kernel code | CPU handling a system call to read a file |
| **System call** | Interface for less-privileged code to request services from the kernel, with parameter and permission checks | Opening a file, reading data, creating a process, sending network packets |
| **Access permissions (authorization/permissions)** | Policy permitting or denying a principal from performing an action on a resource | Whether an account can read a file or open a network port |

In typical general-purpose operating systems, the pairs *user space–user mode* and *kernel space–kernel mode* are closely tied. Even so, "space" describes **organizational and resource-protection boundaries**, whereas "mode" describes **the CPU's privilege state while executing instructions**. The two words should not be used completely interchangeably.

## 3. User Space: Where Application Code Typically Operates

In user space, a program can:

- Perform computations, build data structures, and call functions in loaded libraries.
- Use memory regions validly allocated and mapped to the process.
- Call library or runtime APIs to schedule tasks, manage objects, and process data.
- Request the operating system to perform protected operations such as opening files, creating sockets, or altering memory mappings.

The **virtual address space of a process** is a crucial concept: two processes may both use the same virtual address, yet that address maps to different physical pages or does not yet have a valid mapping. The operating system manages these mappings, and memory-management hardware assists in checking accesses when the CPU reads or writes.

Because of this, process A cannot by default read or write the private memory of process B. Sharing data between processes can still occur through **intentional mechanisms**, such as shared memory, inter-process communication, or an intermediary service with appropriate permissions.

For example, an image-processing program can read and transform millions of pixels in its own valid memory region without a system call for every addition. Yet when it needs to read an image file from the file system, the program must use an interface provided by the operating system or an equivalent delegated mechanism.

### User Space Does Not Mean "Powerless"

A process in user mode can still do many powerful things: create files in permitted directories, serve network traffic, administer applications, or communicate with devices via APIs. The restriction here is **not arbitrarily using capabilities reserved only for higher privilege levels**. The set of valid operations also depends on the user, security policies, resource permissions, and capabilities granted to the process.

## 4. Kernel Space: Where the OS Manages Shared Resources

The operating system kernel is typically responsible for coordinating and protecting resources shared by multiple programs:

| Kernel Function | Why Is Centralized Control Needed? |
| --- | --- |
| **CPU scheduling** | Selects threads/processes to run, handles priorities and context switching |
| **Memory management** | Creates, modifies, and protects memory mappings; handles certain page faults |
| **Processes and threads** | Creates, terminates, synchronizes, and manages execution states |
| **I/O and devices** | Coordinates hardware access, drivers, and I/O requests |
| **File systems** | Organizes files, caches, access checks, and storage device operations |
| **Networking** | Provides sockets and most protocol processing, queues, and transmission/reception |
| **Resource protection** | Checks permissions, enforces policies, isolates and restricts access |

Many operating systems implement most of the functions above in kernel mode. However, **kernel architectures are not identical across all systems**: some drivers or system services can run in user space, and some functions are offloaded to dedicated service processes. One should not conclude that "all system services run inside the kernel".

A bug in a component with kernel privilege generally has a broader blast radius than a bug in an ordinary application. For example, a memory access error in a user-space process may cause only that process to terminate; a severe bug in kernel code can prevent the entire system from continuing to operate safely.

## 5. Privilege Levels: Under What Authority Does the CPU Execute?

Many modern processors provide privilege levels to distinguish instructions valid in application code from instructions permitted when handling system work. When the CPU is at a lower privilege level, executing privileged instructions or accessing kernel-only memory regions will normally be blocked and raise a protection exception.

Typical examples:

- On many x86/x86-64 operating systems, application code uses **ring 3**, while the kernel uses **ring 0**. The architecture supports other ring levels, yet these two levels are usually sufficient for user/kernel separation in general-purpose OSes.
- On AArch64, **EL0** is usually for applications, **EL1** is usually for the kernel, **EL2** is usually used for the hypervisor, and **EL3** for certain high-privilege firmware/security functions.
- Other architectures may name and provide different numbers of privilege levels; ring 0/ring 3 cannot be treated as universal hardware terminology for every CPU.

**Privilege level is not a user account role.** "Administrator", "root", or a privileged account is an identity/permission under OS policy. A program launched with administrative privileges still executes most of its application code in **user mode**; when it needs privileged services, it goes through appropriate checks and control transitions.

### How Are Memory Access Permissions Checked?

On systems supporting virtual memory, the CPU's memory management unit (commonly called the **MMU**) works with mapping structures, protection bits, and privilege state to determine whether a read/write/execute operation is valid. For example:

```text
                 CPU executes instruction of process A (user mode)
                                      |
                          access virtual address X
                                      |
                         MMU checks mapping / permissions
                                      |
                   +------------------+------------------+
                   |                                     |
             Valid permission                    Invalid permission
                   |                                     |
          Access memory page                   Access fault / exception
                   |                                     |
           Continue execution               Kernel handles or reports error
```

The example above is a simplified model. An address that is valid in terms of permissions can still cause a **page fault** when the page is not yet resident in RAM; the kernel can handle it and let the instruction continue. Conversely, an unauthorized access can result in a signal/exception sent to the application or process termination. A "page fault" therefore does not automatically mean a fatal error.

Depending on architecture and mitigations, kernel memory may be mapped differently within a process's page tables. **One should not assume the kernel is always present in every application's page tables or that every transition into kernel mode must switch processes.**

## 6. Crossing the Boundary via System Calls

Suppose a program wants to read a file. Calling a library function to construct a path string is still a user-mode operation. When it needs to ask the kernel to access the file, the system uses a service-call mechanism supported by the architecture and OS.

A generalized flow:

1. **Application (user mode)** calls a file-reading API; the library/runtime layer may prepare arguments, buffers, and resource handles.
2. **The system call mechanism** transfers control across the privilege boundary via a designated instruction/kernel entry step. The CPU uses a trusted entry point and state configured for the mode transition.
3. **Kernel (kernel mode)** identifies the request, validates the file handle, arguments, permissions, memory regions, and resource state. The kernel may retrieve data from cache or request I/O.
4. **The kernel returns the result** via the system call return protocol; the CPU returns to the less-privileged execution context when appropriate.
5. **Application continues (user mode)** processing the data or error code.

```mermaid
sequenceDiagram
    participant App as Application (user mode)
    participant Lib as Library / runtime (user space)
    participant Kernel as Kernel (kernel mode)
    participant Dev as Storage system / cache
    App->>Lib: Request to read file
    Note over App,Lib: Ordinary function calls remain in user mode
    Lib->>Kernel: System call to read data
    Note over Lib,Kernel: Transfers control across privilege boundary
    Kernel->>Kernel: Validate arguments, handle, and permissions
    Kernel->>Dev: Fetch data if needed
    Dev-->>Kernel: Data / I/O status
    Kernel-->>Lib: Byte count / error code
    Lib-->>App: File read result
```

Note that a system call **may return immediately or block waiting for I/O**, depending on the API and system state. The diagram does not claim every read hits physical disk: data may already be in cache, data may need to be copied/mapped, and some operations may not touch hardware directly.

### Language-Independent Pseudocode Example

```text
function show_config():
    handle = operating_system.open_file("/app/config", READ_ONLY)
    if handle.is_error():
        return "Cannot open config"

    bytes = operating_system.read_file(handle, maximum = 4096)
    operating_system.close_file(handle)
    return parse_config(bytes)
```

The `operating_system.*` names here are **conceptual interfaces**, not verbatim runnable APIs. `parse_config` is usually data processing in user space; whereas the file operations may require system calls. Different operating systems may implement multiple layers of APIs/libraries, checks, and optimizations.

### Mode Transition Is Not Process Switching

These are two events that must be separated:

| Event | What Changes? | Forces Switching the Served Process/Thread? |
| --- | --- | --- |
| **Privilege mode transition** | CPU switches privilege context to handle an event/system call | **No.** The kernel typically handles the request on behalf of the calling thread |
| **Execution context switch** | Scheduler saves/restores state so the CPU runs another thread or process | **Changes the running thread**, though not every entry into the kernel needs to do so |

For example: a system call reading from cache can switch from user mode to kernel mode and return to the same thread **without needing a context switch to another thread**. Conversely, if the thread is waiting for data, the kernel can let another thread run. Distinguishing these helps understand system call latency, CPU scheduling, and I/O wait states.

## 7. Beyond System Calls: When Else Does the CPU Enter Kernel Code?

System calls are the path of **actively requesting a service**. The operating system also needs to receive events that the application did not call directly:

| Mechanism | Trigger Source | Example | Meaning for Runtime |
| --- | --- | --- | --- |
| **Intentional system call / trap** | Running code requests a service per defined interface | Open file, create socket | Transfers control into the kernel to perform the service |
| **Synchronous exception** | Arises from the currently executing instruction itself | Page fault, division by zero depending on architecture, illegal instruction | Kernel or exception handler determines whether to continue, report error, or terminate |
| **Asynchronous interrupt** | Device event, timer, or configured source | I/O completion, timer tick | CPU temporarily branches to an appropriate handler; may trigger scheduling |

Details of how exceptions and interrupts map to privilege levels depend on the OS, CPU architecture, and system configuration. Not every exception necessarily passes through the same handler or privilege level in every environment.

### Key Point About Page Faults

When user-mode code accesses a valid virtual memory region whose corresponding page is not yet ready, the CPU can generate a page fault. The kernel inspects the mapping, loads/prepares memory if needed, and lets the instruction resume. This mechanism enables **demand paging** and virtual memory.

However, if the application accesses an invalid address or violates permissions, the operating system may report a protection error (for instance an event equivalent to *segmentation fault* or *access violation*). Both cases may start with a type of hardware exception, yet **the handling outcome differs**.

## 8. Runtime and Kernel Coordinate but Have Different Roles

In a modern application, "runtime" may include standard libraries, memory allocators, virtual machines, garbage collectors, task coordinators, event loops, or part of the execution environment. These components typically **run in user space**, yet may have to use kernel services.

For instance, a runtime can:

- Manage objects on its own inside an already allocated heap region; only asking the OS to add/remove memory regions when needed.
- Schedule thousands of lightweight tasks on a smaller set of OS threads; when a thread blocks on I/O, the runtime must coordinate with the OS's wait/notification mechanisms.
- Process application logic and code in user mode, while relying on the kernel to create OS threads, wait on network events, or establish memory mappings.

Conversely, the kernel usually manages the CPU, memory mappings, permissions, and devices, yet **does not understand the business meaning** of a "calculate price" or "validate order" function. The two layers have distinct responsibilities, even though both contribute to a program's observable behavior.

### Which Layers Does a Network Request Cross?

```mermaid
flowchart TB
    subgraph U["User space — application context"]
        A["Application receives request"]
        R["Library / runtime: parse, process business logic"]
        W["Call API to write response"]
        A --> R --> W
    end
    subgraph K["Kernel space — OS services"]
        S["System call entry point"]
        N["Check socket and permissions; process buffers/protocol"]
        S --> N
    end
    subgraph H["Devices and infrastructure"]
        D["Driver / network interface"]
        NIC["Network device or virtual link"]
        D --> NIC
    end
    W --> S
    N --> D
```

The diagram depicts a **generalized path** when sending data back over the network; it does not imply all drivers always reside in the kernel or that data cannot pass through additional layers. In practice, the kernel can signal I/O completion, wake threads, or provide asynchronous mechanisms for the application to continue processing.

## 9. Separating Types of "Permissions" to Avoid Confusion

The following concepts are frequently lumped together:

| Concept | Decided By What? | Accurate Example |
| --- | --- | --- |
| **CPU privilege** | Hardware architecture and execution state configured by the system | Privileged instructions cannot execute in user mode |
| **Account/process permissions** | OS policy, identity, ACL, capability, sandbox, etc. | A user is/is not allowed to read a file |
| **Memory page permissions** | Page mappings and memory protection mechanisms | A page allows reading but forbids writing or executing |
| **Application permissions** | Software's business-logic checks | An account can only view its own orders |

**Example 1 — administrative account:** running a tool under an administrative account may permit the tool to request OS operations that would otherwise be denied. Yet the tool's code **still runs in user mode** during normal computational steps.

**Example 2 — web server:** the process may be granted OS permission to read a configuration file. That **does not automatically** mean every user logged in via the web is allowed to view the file's contents; the application must check business permissions for each request.

**Example 3 — memory write permission:** a user having system administration privileges does not make a user-mode instruction bypass virtual-memory mapping/page checks. Accessing another process's memory typically requires OS-permitted mechanisms with corresponding protection checks.

A program can fail because it was denied at **one of several layers**. When investigating, one must pinpoint exactly which layer made the decision.

## 10. Protection, Limits, and Special Cases

### 10.1. Isolation Between Processes

Each process usually has its own virtual address space; the operating system controls mappings and sharing. Using the same virtual address does not imply accessing the same data, while sharing memory pages can be an intentional design. **User space is not one giant shared memory region that all processes freely read and write.**

### 10.2. Device and Driver Access

Most applications do not directly execute privileged instructions to control devices. The operating system provides safer interfaces through drivers or services. However, some systems place drivers in user space, provide controlled memory-mapped device access, or grant device access rights to specific components. The durable rule is **checking privileges and access policies**, not claiming every byte of I/O must go through the exact same kernel code path.

### 10.3. Containers and Virtual Machines

- **Containers** typically isolate processes, namespaces, resources, and permissions using features of the **same host OS kernel**. Processes inside a container still make system calls to that kernel under configured restrictions.
- **Virtual machines** typically run a guest operating system with the guest OS's own kernel; the hypervisor and hardware support an additional isolation boundary. "Kernel mode" inside a virtual machine does not automatically equal full privilege over the physical host.

Therefore, "user/kernel" is one dimension of the layered model; containers, virtual machines, and sandboxes create **additional isolation dimensions**.

### 10.4. Not Every System Has a Desktop/Server Model

Some small embedded systems run software in a single address space or a single privilege level; others use an MPU/MMU and privilege levels for isolation. Some models like unikernels also organize applications and OS services differently from general-purpose systems. This lesson presents the common model of a **general-purpose OS with user/kernel separation**, without claiming every program on every device has that boundary.

## 11. Identifying Faults by Environment Layer

| Symptom | Possible Involvement | What to Check |
| --- | --- | --- |
| Writing to a disallowed memory address, application stops | Memory mapping/permission check at CPU and OS levels | Pointers, indices, memory region lifetime, page permissions, stack trace |
| Reading a file returns "permission denied" | Resource permission check at API/kernel or policy tier | Process identity, ACL/capabilities, sandbox, path |
| System call returns "unsupported" code | API/OS interface, kernel version, policy, or environment | System call number/interface, support level, and environment restrictions |
| Application is slow because it waits on files or network | User/kernel interaction and I/O wait time | Syscall duration, I/O queues, cache, run time vs. wait time |
| Program fails when performing a high-privilege operation | Blocked at CPU level or OS permission check | Which mode the code is in, which operation was denied and why |
| Severe incident halting the entire system | May involve kernel, driver, hardware, or privileged component | System logs, kernel crash dumps, drivers, hardware |

Do not infer solely from when the failure occurred. A "runtime error" could be a logic bug in user space, an invalid memory access, a file permission denial, or a driver failure. Good diagnosis requires evidence about **the request, the boundaries crossed, and the component returning the error**.

### Two Investigation Scenarios

**Scenario A — application runs as administrator yet still fails with memory access errors.** This is not a contradiction: an account's administrative rights do not disable virtual-address protection mechanisms applied to user-mode code. Investigate memory mappings and access operations instead of merely escalating account privileges further.

**Scenario B — two programs read the same resource; one is allowed, the other is denied.** Both may be running in user mode. The difference may lie in identity, file permissions, sandbox, capabilities, resolved path, or OS policy. "Both are in user space" does not mean they share the same set of permissions.

## 12. Common Misconceptions

| Misconception | Correction |
| --- | --- |
| "User space is all memory shared by every application." | Processes usually have separate virtual address spaces; sharing requires permitted mechanisms. |
| "Kernel space is simply memory with higher addresses." | Address layout is an implementation detail; the essence is kernel scope and access privilege. |
| "User mode is not allowed to use the CPU directly." | The CPU still executes application instructions in user mode; only certain operations are restricted. |
| "Root/Administrator is kernel mode." | Account rights are software policy; kernel mode is a CPU execution privilege state. |
| "Every function call has to enter the kernel." | Most purely computational function calls stay in user mode. |
| "A system call always makes the OS switch to another process." | Mode transition and context switch are two different concepts. |
| "A page fault always kills the application." | Many page faults are handled normally by the OS, such as demand paging. |
| "All drivers run in kernel mode." | There are user-space driver/service designs with controlled permissions. |
| "Every system has x86 ring 0 and ring 3." | Privilege levels depend on architecture; other systems have different names and layering. |
| "A container has its own kernel like a virtual machine." | Standard containers share the host's kernel; VMs usually have their own guest kernel. |

## 13. Self-Check

**Question 1.** A process has opened a file. When the CPU processes data inside the process's memory region, must every addition transition to kernel mode?

**Question 2.** A program is run under an administrative account. Does that make every instruction of the program run in kernel mode by default?

**Question 3.** While reading a file, the kernel needs to wait for data from a device and the scheduler switches to another thread. In this situation, what kinds of transitions may have occurred?

**Question 4.** Two processes use the same virtual address value `0x1000`. Can we conclude they read the same physical data?

**Question 5.** A running application causes a page fault. Can we conclude the program encountered an unrecoverable error?

**Question 6.** A tool running in a container needs to make a system call. Must there necessarily exist a dedicated kernel solely for that container?

### Answer Hints

1. **No.** Computations on valid data in the process's memory can be executed directly by the CPU in user mode.
2. **No.** Account permissions and CPU privilege levels are two distinct concepts.
3. There may have been a **transition from user mode to kernel mode** when making the system call, as well as a **context switch** to another thread when the requesting thread waited on I/O. They are not the same operation.
4. **No.** Each process usually has its own virtual address mapping; the physical page only matches if the system intentionally shares it or has a corresponding mapping mechanism.
5. **No.** If a valid page is missing, the kernel can bring the page into memory or establish the mapping and resume the instruction; if the access is invalid, the OS may report a fault.
6. **No.** Standard containers use the host OS's kernel with appropriate isolation and permission restriction mechanisms.

## 14. Summary of the Mental Model

When tracing a program at runtime, ask in order:

1. **Where is the code running?** In user space, in kernel code, inside a virtual machine, or in an additional isolation layer?
2. **What privilege level is the CPU in?** Is the instruction permitted by hardware at that level?
3. **Who decides access permissions?** OS policy, memory permissions, or application business checks?
4. **Where are the boundary crossing points?** System calls, exceptions, interrupts, or other control-transfer mechanisms?
5. **Is the running thread switched?** This is a question about the scheduler and context switches, distinct from mode transitions.

For the scope of **software runtimes in general**, user space is where many programs and libraries operate with limited authority; kernel space is where the operating system performs protection, coordination, and resource-provisioning functions; CPU privilege levels enforce that boundary. Mastering these three conceptual layers helps explain how systems call APIs, access memory, handle I/O, switch contexts, and propagate faults across the execution environment.

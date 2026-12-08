# Private Address Space, Private Resources, and Shared Resources

An operating system can run dozens or hundreds of processes simultaneously. A browser, a text editor, background services, and a terminal can all operate in parallel, yet one program must not arbitrarily read or write the internal variables of another program. If every process could freely access the same memory region, a bug in one application could corrupt data across the entire system.

To solve this problem, the operating system organizes **each process in its own virtual address space**, manages resources associated with the process, and provides controlled sharing mechanisms. However, "private" does not mean every byte or every physical resource must have an independent copy; multiple processes can share a library code page, open the same file, or map a shared memory region.

This lesson explains the boundary between private address space, private state, and shared resources; how the operating system creates, inherits, and reclaims them; and the implications for memory protection, performance, communication, and reliability.

## Learning Objectives

After this lesson, you will be able to:

1. Explain a private virtual address space and distinguish virtual addresses from physical addresses.
2. Identify state, memory, and resources typically associated with a process.
3. Distinguish a process's file descriptor table from a shared kernel file object or open file state.
4. Explain why processes can share code pages, files, mapped memory, or kernel objects.
5. Describe the basic behavior of `fork`, `exec`, and copy-on-write on Unix/Linux systems.
6. Distinguish resources shared among threads within a single process from resources shared across multiple processes.
7. Assess risks when sharing data and choose appropriate protection, synchronization, or IPC mechanisms.

## 1. Processes and Isolation Boundaries

### 1.1. A Process Is a Managed Execution Environment

A **process** is an execution entity managed by the operating system. It has a running state, one or more threads, a virtual address space, security information, and references to system resources. A program is stored code and data; a process is an execution of that program along with the state and resources needed for that execution.

For example, opening two windows of a text editor may create one or more processes depending on the application architecture. Each process can have its own memory regions, document state, and open files. If two processes need to exchange content, they must use a mechanism designed for that purpose.

An operating system typically manages information such as:

- Process identifier (PID) and parent/child relationships.
- Execution state and scheduling information.
- Threads along with each thread's register/stack state.
- Virtual address space and mapped memory regions.
- References to files, sockets, pipes, and kernel objects.
- User, group, access permissions, and resource limit information.
- Statistics, CPU time, and resource usage levels.

Structural details vary among Linux, Windows, macOS, and other operating systems. The common model is that the operating system tracks process state, protects resources, and decides which resources a process may use.

### 1.2. Why Is a Private Address Space Needed?

A **virtual address space** is the set of addresses that a process can use during execution. The CPU generates virtual addresses when executing instructions; the memory management unit (MMU) cooperates with page tables configured by the operating system to translate those addresses into physical memory locations or raise a page fault if the mapping is invalid.

Each process typically has its own virtual address space. Therefore, the same virtual address in two processes does not inherently point to the same physical memory region.

~~~text
Process A                            Process B
Address space A                      Address space B

0x1000 ──> page A1                   0x1000 ──> page B1
0x2000 ──> page A2                   0x2000 ──> page B2
0x3000 ──> shared library            0x7000 ──> shared library
             │                                  │
             └──────────┬───────────────────────┘
                        ▼
              Physical page containing library code
              mapped into both processes
~~~

The diagram illustrates two ideas:

- Virtual address `0x1000` in A and B can map to different physical pages.
- A library code region can be mapped at different virtual addresses in two processes while pointing to the same physical page containing the library code.

**A virtual address is the process's view; a physical address is the location in memory managed by hardware.** You should not deduce that two processes share data simply because they print the same pointer address, or assume that identical virtual addresses mean identical data.

### 1.3. Benefits of Memory Isolation

A private address space provides an important protection boundary:

- **Prevents arbitrary access:** Process A cannot directly read/write B's private pages without an appropriate mapping and permissions.
- **Detects invalid access:** Accessing an invalid or unpermitted address can trigger a page fault and cause the operating system to signal an error to the process.
- **Allows address reuse:** Multiple processes can use the same range of virtual addresses without conflict.
- **Supports memory management:** The operating system can map, unmap, allocate, and reclaim pages according to the process lifecycle.
- **Reduces fault blast radius:** An out-of-bounds write bug in one process generally does not directly overwrite another process's private data.

Memory isolation does not mean an application is protected from all bugs. A process can still corrupt its own data, exhaust system resources, send malicious data over IPC, or exploit kernel vulnerabilities. This boundary is one important layer of defense in a multi-layered architecture.

## 2. Common Regions in an Address Space

A process can have multiple mapped regions. The diagram below is a generalized model, not a fixed layout for every architecture or operating system.

~~~text
Virtual address space of a process
┌──────────────────────────────────────┐
│ System / library mapped region       │
├──────────────────────────────────────┤
│ Thread stack                         │
│ (each thread has its own stack)      │
├──────────────────────────────────────┤
│                                      │
│ Heap                                 │
│ (dynamic allocation)                 │
│                                      │
├──────────────────────────────────────┤
│ Static data region                   │
│ (global, static)                     │
├──────────────────────────────────────┤
│ Code region                          │
│ (text/code)                          │
└──────────────────────────────────────┘
Growth direction and exact layout depend on platform
~~~

These regions are commonly described as follows:

| Region | What does it contain? | Characteristics |
| --- | --- | --- |
| **Code/Text** | Machine instructions of the program | Typically read/execute permissions; can be mapped shared if modification is not needed |
| **Data/BSS** | Global variables, static variables, and initialized/uninitialized data | Typically readable/writable; logical state belongs to the process |
| **Heap** | Dynamically allocated objects | Managed by the runtime or allocator; typically grows/shrinks on demand |
| **Stack** | Call frames, local variables, and call state | Each thread typically has its own stack |
| **Memory-mapped region** | Mapped files, shared libraries, shared memory, and other mappings | Can be private or shared depending on the object and mapping flags |

A process with multiple threads typically shares code, global data, heap, and mapped regions of the process; each thread has its own stack and register state. That is an important difference between a **process** and a **thread**.

### 2.1. Private Memory Does Not Necessarily Mean Dedicated Physical Pages Immediately

The operating system can use optimization mechanisms such as:

- **Demand paging:** only load or allocate physical pages when the process actually accesses them.
- **Copy-on-write (COW):** multiple mappings can temporarily reference the same page until one party needs to write.
- **Shared library mapping:** library code can be mapped shared across multiple processes in read/execute mode.
- **Page cache:** file data is stored in the kernel's cache and can serve multiple processes reading the same file.

Therefore, "private address space" describes the **permissions and logical view of the process**, rather than guaranteeing that every memory region always has an independent physical copy.

## 3. Process-Private Resources

Besides memory, a process also has state and resource references managed by the operating system. Some resources are generally considered private to the process context.

| State/Resource | Meaning | Why it must be private or attached to the process |
| --- | --- | --- |
| **PID** | Process identifier | Allows the operating system and management tools to identify an execution instance |
| **Address space** | Virtual memory map of the process | Isolates data and memory access permissions |
| **Registers and thread state** | Program counter, registers, stack, and scheduling state | Each thread must resume execution from its exact state |
| **Current working directory** | Base for resolving relative paths | Two processes can work in different directories |
| **Environment variables** | Configuration received by the process at launch | Allows each execution to have its own configuration |
| **File descriptor/handle table** | List of numbers or handles the process uses to reference objects | Each process has its own set of references and usage rights |
| **Signal and error handling state** | How the process receives/handles certain OS-specific events | Must be managed according to process/thread semantics |
| **Permission and limit info** | Identity, access rights, CPU/memory/file limits | Used by the operating system to control actions and resources |

"Private" here should be understood as **state managed per process**. Some state can be inherited when creating a child process, shared through references to the same kernel object, or replaced when executing a new program. Not every field is deep-copied or exists completely independently.

### 3.1. PID and Lifecycle

Each process has an identifier so management tools, monitors, or signal senders can target the right entity. A PID can be reused after a process terminates and the operating system reclaims the corresponding state; therefore, you should not store a PID long-term as a persistent application identifier.

A process can be created by another process, terminate normally with an exit code, or be stopped by a signal/error. The operating system must track termination state so the parent process can collect the result or handle the child process.

### 3.2. Working Directory and Environment Variables

Two processes can run the same executable file while having different working directories and configurations:

~~~text
Process A
  working directory = /srv/app-a
  CONFIG_PATH = /srv/app-a/config.yml
  LOG_LEVEL = debug

Process B
  working directory = /srv/app-b
  CONFIG_PATH = /srv/app-b/config.yml
  LOG_LEVEL = info
~~~

When A opens the relative path `logs/app.log`, the operating system resolves it based on A's working directory. When B opens the same relative path string, it may access a different file. Similarly, an environment variable set for a process at launch does not automatically become a global variable shared by all processes.

This is why an application may run fine in one terminal but fail in another: the current directory, environment variables, access permissions, or launch configuration may differ.

## 4. Shared Resources Between Processes

Some resources can be used by multiple processes at the same time. Sharing can be supported directly by the operating system or built by applications using IPC.

| Shared resource | How multiple processes use it | What must be managed |
| --- | --- | --- |
| **Library code pages** | Multiple processes map the same read/execute library code | Whether data sections are writable; mapping permissions |
| **Files and stored data** | Multiple processes open the same file or read data in the page cache | Locking, concurrent updates, consistency, and permissions |
| **Shared memory** | Multiple processes map the same memory object | Data layout, access permissions, mutex/semaphore/atomics |
| **Sockets, pipes, queues** | One process sends, another process receives | Protocol, ordering, timeouts, backpressure, and errors |
| **Kernel objects** | Multiple handles/descriptors reference the same object | Lifecycle, permissions, closing references, and shared state |
| **Devices and system resources** | Multiple processes request CPU, RAM, GPU, disk, network | Scheduling, allocation, limits, and contention |

**Sharing does not mean all parties have write permission.** For example, multiple processes can map a library code page in read-only mode. Multiple processes can read a file while only one process is authorized to update it under application policy. A socket can be shared across handles while still having read/write rules and per-connection state.

### 4.1. Library Code Pages Can Be Shared

Suppose multiple processes use a system library. If every process had to load its own physical copy of identical code pages, RAM would be wasted. The operating system can map the same pages containing library code into the address spaces of multiple processes.

Writable data portions of the library are typically organized so that each process has appropriate private state. For example, function code can be shared, whereas global variables may need separate copies per process. Regions can be mapped with different read/write/execute permissions under memory protection policy.

### 4.2. Opening the Same File

Two processes can open the same file path. They reference the same stored data on the device and can both benefit from the operating system's page cache. However, the state of the open operation is not always identical.

On Unix/Linux, it is necessary to distinguish:

- **File descriptor:** an integer in a process's descriptor table, such as 3 or 4. This table belongs to the process.
- **Open file description:** open state managed by the kernel, which can hold the current offset and file status flags.
- **Inode/vnode and file data:** the object representing the file and its stored content.

Two independent `open` calls normally create two separate open file descriptions, so read offsets can be independent. Conversely, after `fork`, an inherited descriptor can reference the same open file description as the parent process; when one side reads and advances the offset, the other side can observe the changed offset.

~~~text
After fork on Unix/Linux (conceptual model):

Parent descriptor table           Child descriptor table
fd 3 ───────────────┐               fd 3 ───────────────┐
                    │                                   │
                    └──────────────┬────────────────────┘
                                   ▼
                         Open file description
                         - shared file offset
                         - file status flags
                                   │
                                   ▼
                           File on filesystem
~~~

This point often surprises developers: **the two processes have separate descriptor tables, yet an inherited descriptor can point to the same open state in the kernel**. If two processes need independent offsets, each side can open the file separately instead of relying on an inherited descriptor, depending on the requirement.

Specific rules depend on the operating system and API. When multiple processes write to the same file concurrently, you must design a record format, locking, or appropriate write mechanism to avoid interleaved or corrupted data.

## 5. Process Creation and Resource Inheritance

### 5.1. `fork`: Creating a Child Process on Unix/Linux

On Unix/Linux systems, `fork` creates a child process based on the state of the parent process. After `fork`, the parent and child have different PIDs and execute independently. Semantically, their address spaces are isolated; the operating system typically optimizes with **copy-on-write** instead of immediately copying every memory page.

Attributes that can be inherited include:

- Memory contents under `fork` semantics, typically implemented with COW.
- Working directory and environment variables.
- Open descriptors, with reference rules to open objects in the kernel.
- Certain permission, limit, and process state information.
- Parent/child relationship and process creation information.

Not everything is inherited identically. Some attributes are reset or follow specific rules; for instance, the child's PID is new, and certain counters/timers or signal-handling states may differ. Consult operating system documentation when relying on a specific attribute.

### 5.2. Copy-on-Write (COW)

During `fork`, parent and child must have independent views of memory according to process semantics. If the kernel copied all of RAM immediately, process creation would consume significant time and memory, even if the child only reads data or quickly calls `exec`.

**Copy-on-write** optimizes this by initially having both processes reference the same existing physical pages with appropriate permissions, usually marking pages to be protected against direct writes. When either process writes to a page, the kernel handles the protection fault, allocates the necessary page copy, and updates the writer's mapping. The other side continues to see the old data.

~~~text
Before fork:
Parent ──> Physical page P (value = 10)

After fork:
Parent ──┐
         ├──> Physical page P (value = 10, temporarily shared)
Child ───┘

After Child writes:
Parent ─────> Physical page P (value = 10)
Child  ─────> Physical page C (value = 99)
~~~

COW reduces process creation cost when many pages are not modified. However, it does not mean all pages remain permanently shared, and writing to many pages can trigger many copy operations. Changes in one process do not automatically appear in the other process.

### 5.3. C Example Demonstrating `fork` and Private Memory

The following example is for Unix/Linux environments supporting `fork`. The variable `value` initially holds `10`. The child process changes the variable to `99`; the parent process waits for the child to finish and then prints its own value.

Save as `fork_memory.c`:

~~~c
#include <stdio.h>
#include <stdlib.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void) {
    int value = 10;

    /* Ensure no unflushed stdout data remains before fork. */
    fflush(stdout);

    pid_t pid = fork();
    if (pid < 0) {
        perror("fork");
        return 1;
    }

    if (pid == 0) {
        value = 99;
        printf("Child: value = %d\n", value);
        fflush(stdout);
        _exit(0);
    }

    if (waitpid(pid, NULL, 0) < 0) {
        perror("waitpid");
        return 1;
    }

    printf("Parent: value = %d\n", value);
    return 0;
}
~~~

Compile and run on Unix/Linux:

~~~sh
cc -Wall -Wextra fork_memory.c -o fork_memory
./fork_memory
~~~

Expected output:

~~~text
Child: value = 99
Parent: value = 10
~~~

The child modified its own view of memory; the parent still sees `10`. This demonstrates private address space semantics. COW is a common implementation optimization for `fork`, while the core point to understand is that the two processes do not share that local variable via ordinary reads and writes.

### 5.4. `exec`: Replacing the Program Inside a Process

After `fork`, the child process often calls `exec` to replace the running program with another program. The process's PID is normally preserved, while the contents of its address space are replaced by the new program: code, data, stack, and mapped regions are re-established according to the new executable.

Some descriptors can remain open across `exec` if they are not marked close-on-exec; descriptors with the close-on-exec flag are closed when `exec` succeeds. This allows a shell to create pipes, arrange input/output, and launch a child program with prepared descriptors.

Common sequence of operations:

~~~text
Shell (Parent)
    │
    ├── fork()
    │      │
    │      └── Child process
    │              │
    │              ├── set up descriptors / environment
    │              └── exec(program)
    │                     │
    │                     ▼
    │               New program
    │               in the same child process
    │
    └── wait() / continue work
~~~

`fork` creates a new process; `exec` replaces the program within the calling process. These two concepts are not the same.

### 5.5. Not Every Operating System Creates Processes via `fork`

Windows typically creates a new process using an API such as `CreateProcess`, which takes an executable path and startup parameters. This model does not resemble Unix's `fork` followed by `exec`. Mechanisms for handle inheritance, environment, working directory, and memory are configured through the corresponding API and flags.

Python `multiprocessing` also provides start methods such as `spawn` and `fork` (depending on platform and configuration). With `spawn`, the child process starts a fresh interpreter and receives necessary data through serialization; with `fork` on supported platforms, parent process state is inherited under `fork` semantics. Therefore, you should not assume every operating system or runtime exhibits identical memory inheritance behavior.

## 6. Threads Within the Same Process: What Is Shared?

A process can contain multiple threads. Threads within the same process typically share:

- The address space, including code, heap, global data, and mapped regions.
- The descriptor/handle table and many process resources.
- Working directory, environment variables, and certain process state.
- Synchronization objects created for shared use within the process.

Each thread has its own private execution state:

- Program counter and CPU registers at runtime.
- A private stack for function calls and local variables.
- Thread-local storage (TLS) if used by the program.
- Scheduling state and thread identifier.

~~~text
Process A
┌─────────────────────────────────────────────┐
│ Shared address space                        │
│  Code | Global data | Heap | Mapped regions │
│                                             │
│  ┌───────────┐  ┌───────────┐  ┌──────────┐ │
│  │ Thread 1  │  │ Thread 2  │  │ Thread 3 │ │
│  │ Registers │  │ Registers │  │ Registers│ │
│  │ Stack 1   │  │ Stack 2   │  │ Stack 3  │ │
│  └───────────┘  └───────────┘  └──────────┘ │
│                                             │
│  File descriptors / handles                 │
└─────────────────────────────────────────────┘
~~~

Because they share the heap and global data, threads can exchange data easily, yet they are also prone to race conditions. For instance, two threads incrementing a counter simultaneously without synchronization can lose updates. With two separate processes, ordinary variables are not shared automatically; IPC or shared memory is required.

| Attribute | Two threads in the same process | Two separate processes |
| --- | --- | --- |
| Address space | Typically shared | Separate by default |
| Heap/global variables | Shared | Not automatically shared |
| Stack | Private per thread | Each thread of each process has its own stack |
| Files/descriptors | Part of process state and shared by threads | Separate descriptor tables, but may reference the same kernel object |
| Data communication | Can use shared variables/objects; synchronization needed | Requires IPC or explicitly shared resources |
| Memory fault isolation | A memory bug in one thread can corrupt the shared process | User-space faults are generally isolated to that process |

## 7. Mechanisms for Sharing Memory and Objects

### 7.1. Shared Memory

The operating system can create a memory region for multiple processes to map. On Unix/Linux, there are POSIX shared memory, System V shared memory, or file mapping via `mmap` with an appropriate sharing mode. On Windows, there is the file mapping object.

~~~text
Process A                          Process B
Virtual address A                  Virtual address B
      │                                  │
      ▼                                  ▼
  Mapping A                          Mapping B
      │                                  │
      └──────────────┬───────────────────┘
                     ▼
           Same physical memory region
           with OS-managed mappings
~~~

Shared memory is useful when large blocks of data must be shared on the same machine, because processes can access the common data region directly rather than resending the entire payload through messages. However, sharing a memory region does not automatically synchronize read/write operations. You must design layout, ownership, data versioning, and mechanisms such as mutexes, semaphores, or atomics.

### 7.2. Memory-Mapped Files

A file can be mapped into a process's address space. Instead of calling `read`/`write` for each chunk, the program can access content through the mapped memory region. Depending on the mapping mode, processes can observe each other's changes according to operating system rules.

It is necessary to distinguish:

- **Private mapping:** changes are typically not shared as file updates with other mappings; on some platforms, COW is used to provide private behavior.
- **Shared mapping:** changes are shared through the mapped object and can be written back to the file according to operating system semantics.
- Memory-mapped files do not automatically replace requirements for locking, synchronization, flushing, and data integrity.

### 7.3. Sockets, Pipes, and Message Queues

Not all sharing involves accessing the same memory region. One process can send data over a pipe, socket, or message queue; the other process receives it at the other end. This is **message passing**, in which each side can still retain copies of data in its own private memory.

This approach clarifies ownership and state boundaries, especially when processes run on different machines (network sockets). In return, data must be framed, transmitted, received, validated, and possibly copied across multiple layers.

### 7.4. Shared References to Kernel Resources

A file descriptor or handle is a reference that a process uses to operate on a kernel object. The reference table belongs to the process, while the referenced object can exist independently and be held by multiple processes.

Examples:

- Two processes hold different descriptors referencing the same inherited socket.
- Multiple processes open the same file.
- A parent process creates a pipe, then calls `fork` so parent and child hold the two ends of the pipe.
- Processes share references to a synchronization object or shared object managed by the operating system.

Closing a descriptor normally only closes the reference in that process's table; the kernel object is reclaimed only when no references remain and other lifecycle rules allow. This is a reference model, not simply "each process owns a copy of the object."

## 8. Distinguishing Ownership, References, and Physical Data

When asking whether a resource is private or shared, separate three questions:

1. **Who holds a reference?** Which processes can access the object via an address, descriptor, or handle?
2. **Where does the object actually reside?** In a process's user space, in the kernel, on a storage device, or on another machine?
3. **Who has permission to modify it?** Does one side only read, do multiple sides write concurrently, or is locking/authorization required?

Examples:

| Case | References | Data/Object | Permissions and state |
| --- | --- | --- | --- |
| Local variable in Process A | Only A (in normal context) | Memory page in A's mapping | A reads/writes per page permissions |
| Shared library code | A and B have mappings | May share the same physical page | Typically read/execute only |
| Two `open` calls on the same file | Each process has its own descriptor | Same file content | Offsets are typically independent if they are two separate open descriptions |
| Descriptor inherited via `fork` | Each process has a descriptor | May share the same open file description | Offset can be shared |
| Shared memory | Multiple processes have mappings | Same data region | Requires synchronization rules and write permissions |
| Two sockets connected to the same service | Each process has its own socket/connection | Remote service may be the same | Connection states are typically independent |

This table helps avoid two common misconceptions: accessing the same object does not mean all open state is identical; and having two different handles does not mean the underlying kernel object consists of two independent copies.

## 9. Risks When Sharing Resources

Sharing resources saves memory, reduces copying, or enables coordination, but introduces risks that must be controlled.

### 9.1. Race Conditions and Inconsistent Data

If multiple processes modify a data region concurrently without synchronization rules, one process may read partially updated state. Read–modify–write operations can interleave and lose updates.

Controls:

- Use inter-process mutexes/semaphores or appropriate atomic operations.
- Define data ownership and handoff timing.
- Use versioned records, commit states, or data publication protocols.
- Limit the number of concurrent writers; prefer a single-writer, multiple-reader model when appropriate.

### 9.2. Deadlocks and Abnormal Process Termination

A process may crash or exit while holding a lock, partially writing a data structure, or holding a resource. Other processes may wait indefinitely or observe incomplete state.

Design must consider timeouts, dead-process detection, lock recovery mechanisms, journals, or ways to reconstruct the data region. Not every mutex recovers safely when its owner terminates abnormally.

### 9.3. Access Permissions and Data Leakage

If a shared memory region or socket has overly broad permissions, untrusted processes can read or modify data. You should:

- Grant least privilege to users/groups/processes that need access.
- Authenticate the sender when using communication channels.
- Validate message size, format, and contents.
- Clean up shared objects and descriptors when no longer needed.
- Avoid keeping sensitive data alive longer than necessary.

### 9.4. Resource Contention

Multiple processes sharing CPU, RAM, I/O, GPU, or network can increase wait times. One process consuming too much memory can force the system to reclaim or swap, impacting other processes. Operating systems and deployment platforms often provide limits/quotas to manage this.

Distinguish **address isolation** from **performance isolation**. Two processes with private address spaces can still contend for the same CPU, memory bandwidth, caches, storage devices, or network links.

## 10. Case Study: Multi-Process Browser

A modern browser may divide work into a UI process, page renderer processes, a GPU process, and service processes. The exact architecture depends on the browser and platform.

- The UI process maintains window, tab, and coordination state.
- A renderer process has a private address space for processing page content.
- The GPU process communicates with graphics drivers/hardware.
- Processes can share library code and exchange messages via IPC.
- Cache files, profile data, or databases can be accessed by multiple components under locking and permission rules.

If a web page triggers a memory fault in a renderer process, the browser can contain the crash within that process. However, bugs in the kernel, drivers, or shared resources can still have wider impact. Process isolation is a layer that reduces blast radius, not a guarantee that every failure affects only a single tab.

## 11. Self-Check Exercises

### Exercise 1: Does the Same Virtual Address Mean the Same Data?

Processes A and B both print pointer address `0x1000`. Can we conclude they are accessing the same RAM cell?

**Hint:** No. Virtual addresses are interpreted within each process's address space. The two addresses can map to different physical pages. Only when an appropriate shared mapping or shared object is in place can they reference the same data.

### Exercise 2: Do Shared Libraries Break Isolation?

Two processes load the same library. Can they share code pages while still keeping private data?

**Hint:** Yes. Library code can typically be mapped shared as read/execute; writable data is organized privately per process or uses COW depending on the loader and platform.

### Exercise 3: Private Descriptor or Shared Open Object?

On Unix/Linux, a parent process opens a file and then calls `fork`. Both parent and child have descriptor number 3. Do these two descriptors necessarily have independent offsets?

**Hint:** No. An inherited descriptor can reference the same open file description, so the current offset is shared. If each side calls `open` independently, they normally have separate open file descriptions and offsets.

### Exercise 4: When Should Shared Memory Be Used?

A camera process produces frames several megabytes in size and a processing process needs to read those frames on the same machine. Why can shared memory be helpful? What else is needed?

**Hint:** Shared memory can avoid copying the entire payload over a channel for each exchange. However, you must agree on layout, buffer ownership, size/versioning, and synchronization so the consumer does not read while the producer is writing.

### Exercise 5: Processes and Threads

Two threads in the same process update a global variable; two separate processes also have a global variable with the same name. In which case do they access the same variable by default?

**Hint:** Two threads in the same process share an address space, so they can access the same global variable; synchronization is needed for concurrent updates. Two separate processes have private data regions by default; variables with the same name are not shared automatically.

### Exercise 6: Distinguishing `fork` and `exec`

A shell calls `fork`, and then the child process calls `exec` to run a command. Does the PID change when `exec` succeeds? What changes?

**Hint:** Normally the PID of the process calling `exec` is preserved; the program and address space are replaced by the new executable. Descriptors without the close-on-exec flag can remain open according to operating system rules.

## 12. Core Terminology

| Term | Meaning |
| --- | --- |
| **Process** | An execution entity managed by the operating system |
| **Virtual address space** | The virtual address range used by a process |
| **Physical memory** | Physical memory managed by hardware |
| **Memory mapping** | Mapping a virtual address region to a memory object or page |
| **Isolation** | Mechanisms limiting access and blast radius between processes |
| **Copy-on-write (COW)** | Temporarily sharing pages and copying when one side needs to write |
| **File descriptor / handle** | A reference in a process's table to a system object |
| **Open file description** | Open state managed by the kernel, which may hold an offset and flags |
| **Shared memory** | A memory region mapped by multiple processes |
| **IPC** | Mechanisms for communication and coordination between processes |
| **Page cache** | A kernel cache holding file data in memory |
| **fork / exec** | Creating a child process / replacing the running program in a process |
| **Race condition** | Outcome depending on the order of concurrent accesses |
| **Resource contention** | Multiple processes competing for the same resource |

When analyzing a process, ask yourself **which state belongs privately to the process, which objects are merely referenced, and which data is actually shared**. Private address spaces help protect memory and limit fault propagation; shared resources save overhead and enable coordination. Good system design must clearly define ownership, lifecycle, permissions, and synchronization mechanisms for each resource type.

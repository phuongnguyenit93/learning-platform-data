# User Space, Kernel Space, and System Calls

When a Python program reads a file, a browser sends a packet, or a process spawns a child process, application code **does not directly hold full control over system devices and memory**. It asks the operating system to perform controlled operations. This separation of privilege is one of the foundations of modern operating systems.

Imagine a program grading student assignments that wants to read a file's contents:

~~~python
with open("submission.txt", "rb") as file:
    data = file.read()
~~~

Only a few lines of code appear here, yet underneath, permission checks, path lookups, allocating a file descriptor, reading from the page cache, waiting on the storage device, and copying data into memory the program is allowed to use can all take place. All of this must happen without allowing the program to **arbitrarily read another process's memory or modify internal kernel structures**.

The lesson **"User Space, Kernel Space, and System Calls"** belongs to the **Operating Systems** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module. We will move from the hardware privilege model, address spaces, virtual addresses, and system call flow through file descriptors, networking, processes, error handling, performance optimization, and safety. This knowledge connects computational thinking, data representation, algorithms, and data structures to how programs actually execute.

**Key takeaway:** Code running in user mode cannot do everything on its own. A **system call** is a designed pathway for less-privileged code to request kernel-managed functions; the kernel validates the request before executing it and returns a result or error.

## 1. Three Concepts You Must Distinguish

### 1.1. User Space

**User space** typically refers to the environment where application programs and libraries execute with **non-kernel privileges**. Processes such as browsers, editors, web servers, the Python interpreter, and many services spend most of their time running here.

A program in user space can:

- Perform additions, comparisons, sorting, data encryption, and most ordinary CPU operations.
- Access virtual address regions mapped and granted to the process.
- Call library functions and operate on objects in its own heap/stack.
- Request operating system functionality through supported interfaces.

Normally it **cannot arbitrarily** read kernel memory, modify any process's page tables, configure devices using privileged instructions, or access arbitrary files outside permission mechanisms.

### 1.2. Kernel Space

**Kernel space** refers to the privileged environment and mechanisms dedicated to the **operating system kernel**. The kernel is responsible for functions such as:

- Managing processes, threads, and CPU scheduling.
- Managing address spaces, virtual memory, and page access permissions.
- Managing files, devices, filesystems, caches, and I/O.
- Providing socket, networking, and inter-process communication mechanisms.
- Protecting resources and enforcing access control policies.
- Coordinating hardware, drivers, and interrupts per system architecture.

Not every operating system places **every service** in the kernel. In microkernel architectures, many services such as file servers or drivers can run in user-space processes, while a minimal kernel still coordinates core privileged mechanisms.

### 1.3. System Call

A **system call (syscall)** is an interface for a program to request a kernel service, typically via a **controlled privilege transition**. Common examples on POSIX-style systems:

- **open/openat**: open a file resource with appropriate permissions and modes.
- **read/write**: request reading/writing data via a file descriptor.
- **close**: release a resource descriptor held by a process.
- **mmap**: request memory mappings with specified permissions and mapping types.
- **fork/clone/execve**: mechanisms related to creating/replacing execution contexts.
- **wait**: wait for a child process.
- **socket/connect/accept**: kernel-managed networking operations.

API names and syscall boundaries vary across operating systems and architectures. In Python, calling `open()` or `file.read()` invokes a **language/library-level API**, not directly issuing a CPU instruction named `open`. The library/runtime may handle buffering and invoke one or more syscalls underneath.

### 1.4. Comparison Table

| Concept | Role | Who Primarily Executes? | Pitfalls to Avoid |
| --- | --- | --- | --- |
| User space | Unprivileged environment running applications | Processes and libraries | Not all user-space regions are shared across every process |
| Kernel space | Privileged execution environment for kernel code | The kernel and components in the kernel model | Not the entire operating system lives inside the kernel |
| User mode | Lower CPU privilege level | Normal application code | It is an **execution state**, not simply the name of a RAM region |
| Kernel mode | CPU privilege level for kernel code | Kernel code at appropriate entry points | Does not mean "high physical addresses" |
| System call | Service request across a controlled boundary | User→kernel interface | Not every function call is a syscall |
| Interrupt/exception | Control-transfer event handled by hardware mechanisms | CPU transfers to an appropriate handler | Not every interrupt is actively requested by a process |
| Context switch | Switching the actively executing thread/process | Scheduler/kernel | Not identical to every user→kernel transition |

## 2. How Does Hardware Protect the Privilege Boundary?

Separating user and kernel is not merely a **source-code organization convention**. The CPU, memory management unit (MMU), page tables, and permission checks work together to create an enforceable execution boundary.

### 2.1. CPU Privilege Levels

On x86, the classic model has privilege levels **ring 0 through ring 3**; conventional operating systems use ring 0 for the kernel and ring 3 for applications. Intermediate rings are rarely used in mainstream operating systems. Some virtualization mechanisms use separate operating modes that should not be equated directly with the four legacy rings.

On ARMv8-A/AArch64, there are **Exception Levels (EL)**. Typically EL0 is used for applications and EL1 for the kernel; higher levels such as EL2 for a hypervisor and EL3 for certain security/firmware mechanisms depend on the platform.

These labels are **not strictly equivalent number-for-number**, yet share the same privilege separation principle: application code cannot arbitrarily execute operations requiring elevated privilege.

### 2.2. Privileged Instructions and Traps

Certain operations managing CPU state, page tables, devices, or interrupt controllers require privilege. If user mode attempts an unpermitted operation, hardware can raise an **exception/trap**, and the kernel handles it per policy.

A legitimate system call path also uses a CPU-provided control-transfer mechanism, differing in that it **enters a designated entry point** so the kernel can validate the syscall number and arguments.

~~~text
Application in user mode
        |
        | requests privileged functionality
        v
Syscall entry point defined by CPU/OS
        |
        v
Kernel mode: validate and handle
        |
        v
Return result or error to application
~~~

The CPU does not "trust" a program simply because its filename is `administrator.exe`. Access rights are governed by **hardware privileges, identities, and security policies** of the operating system.

### 2.3. User Mode and Kernel Mode Are Execution States, Not Two Separate CPUs

In a typical computer, **the same CPU core** may execute user-mode code and then transition to kernel mode upon a syscall, interrupt, or exception. There is no need for a dedicated core solely to run the kernel.

Nor does every system call preempt the process and switch to another process. The kernel may handle it quickly and return to **the exact same calling thread**, without changing the task scheduled by the scheduler.

### 2.4. Memory Page Access Permissions

The MMU can enforce permissions on virtual address mappings such as:

- Read/write/execute according to the hardware model.
- User-accessible vs. supervisor-only.
- Other protection constraints depending on architecture and OS configuration.

A page holding kernel data can be marked inaccessible from user mode. The CPU will not permit user code to read it merely because the program guessed a virtual address.

**Note:** An address falling inside a "kernel-reserved range" does not mean all operating systems share the same address layout; some isolation mitigations even unmap most kernel mappings from page tables active in user mode.

## 3. Virtual Address Spaces Differ from Privilege Levels

### 3.1. Each Process Sees Its Own Address View

Two processes can both see a virtual address such as `0x1000`, yet that address may map to two distinct physical pages or remain unmapped. The OS and MMU collaborate to provide **each process's virtual address space**.

Conceptual illustration:

~~~text
Process A                    Process B
Virtual 0x1000               Virtual 0x1000
      |                              |
      v                              v
Physical page P17             Physical page P92
~~~

Thus "same address number" does not imply "same data." Intentional shared pages, shared memory, and special mappings can still allow multiple processes to access a physical region according to policy.

### 3.2. Typical Conceptual Layout

~~~text
Virtual address space of a process (conceptual)
+---------------------------------------+
| Kernel mappings                       |
| (if present; unusable from user mode  |
|  and varies across OSes)              |
+---------------------------------------+
| Mapped regions: shared libraries,     |
| shared segments, memory-mapped files  |
+---------------------------------------+
| Thread stacks                         |
+---------------------------------------+
| Heap and dynamic allocations          |
+---------------------------------------+
| Program Data/BSS                      |
+---------------------------------------+
| Code and read-only data               |
+---------------------------------------+
~~~

This is **not an exact address map** for Linux/Windows/macOS. Region sizes, heap/stack growth directions, guard gaps, ASLR, address limits, and kernel mapping presence depend on architecture, OS, and configuration.

### 3.3. User Space Does Not Mean "Memory Shared by All Users"

Here "user" refers to **execution privilege level**, not that all system users see one shared RAM space. Two user-mode processes are normally **isolated** by page tables and access permissions.

To share data, they can use:

- Authorized shared memory.
- Pipes, sockets, or message queues.
- Shared files with appropriate permissions.
- An intermediary service over RPC or APIs.

These mechanisms require explicit interfaces and policies; one process cannot directly read another process's entire heap just because both live in user space.

### 3.4. User→Kernel Transitions Do Not Create a New Address Space

When a thread performs a syscall, the CPU switches to kernel code as defined by the OS/architecture. It **does not necessarily** replace the running process or create a new process.

The kernel may use a **dedicated kernel stack**, update control registers, and in some protection schemes swap page tables appropriately. Upon return, the same thread resumes in user mode unless scheduling changed.

Distinguish clearly:
- **Privilege-mode transition:** changing privilege level.
- **Address-space switch:** switching the active address mapping.
- **Thread/process context switch:** switching which execution context the scheduler runs.

These three events can happen close together, yet are **not identical** and do not necessarily occur together every time.

## 4. Why Is the User/Kernel Boundary Needed?

### 4.1. Protecting the System from Application Bugs

If a program processes malformed input and writes through an invalid pointer, hardware and the kernel can reject access to unpermitted pages. Under properly functioning protections, a bug in one application process normally does not directly corrupt kernel memory or another process's memory.

That does not mean every user-space bug is harmless: an authorized program can still delete files it has permission to delete, send bad network requests, or exhaust resources. The privilege boundary **limits blast radius**, rather than proving business logic correct.

### 4.2. Sharing and Coordinating Resources

Multiple processes must share CPU, disks, networking, and devices. The kernel provides arbitration mechanisms:

- The scheduler divides CPU time among threads.
- The memory manager allocates and reclaims pages.
- The filesystem coordinates access permissions and caches.
- The networking stack handles connections/packets per protocol.
- Drivers control devices according to policy.

If every application could arbitrarily drive every device, applications could hardly coordinate and a single bug could disrupt the whole machine.

### 4.3. Security via Mandatory Access Checks

A process may attempt to open a secret file. The kernel must decide whether the request is permitted based on **identity, permissions, resource attributes, access control mechanisms, and context**. If unauthorized, the syscall fails.

Similarly, a program cannot rewrite page tables to access supervisor-only regions. Protection mechanisms allow the OS to anchor authorization decisions inside a privileged component.

**The kernel is trusted in the security model**, yet that does not mean kernel code cannot contain bugs. Bugs in the kernel or drivers carry high risk because they run with high privilege; this is why syscall validation and attack-surface minimization matter.

### 4.4. Portability Through Abstract Interfaces

Applications can call `read` on a file descriptor without implementing SSD controller commands, disk caches, FAT/ext4/NTFS tables, or DMA themselves. The kernel and library layers abstract away hardware differences.

Even so, **portability has limits**: POSIX APIs are not strictly equivalent to Win32 APIs, Linux's syscall ABI on x86-64 differs from ARM64, and syscall names/arguments can vary by version. Cross-platform libraries hide many differences, without guaranteeing identical behavior across every feature.

## 5. What Happens When a Program Calls a System Call?

Let us trace the path of a `read` request on an already open file. The following steps are a **conceptual model**, not fixed instructions across every OS/CPU.

~~~text
Application in user space
  |
  | 1. Call library API: read(fd, buffer, count)
  v
Library/runtime in user mode
  |
  | 2. Prepare arguments per syscall ABI
  v
Privilege-transition instruction / mechanism
  |
  | 3. CPU switches to valid kernel entry point
  v
Operating system kernel
  |
  | 4. Validate syscall number, fd, buffer, count, permissions
  | 5. Look up file object + open-file state
  | 6. Read from cache or coordinate device I/O
  | 7. Copy data out to valid user memory
  v
Return result or error code
  |
  | 8. CPU returns to user mode when ready
  v
Library/runtime
  |
  | 9. Map result/error per API convention
  v
Application continues processing data
~~~

Not every `read` needs to hit physical storage right away. Data may already sit in the page cache. Conversely, `read` may have to wait for a device or socket, blocking the thread so the scheduler can run another thread.

### 5.1. Step 1: Calling the User-Space API

A C program might call:

~~~c
#include <unistd.h>

ssize_t n = read(fd, buffer, count);
~~~

`read` is a POSIX-style API declared via the appropriate header. On many systems, the C library provides a wrapper transitioning to the corresponding syscall. That implementation is an ABI/runtime detail, not C code jumping directly into the kernel via a regular function call.

In Python, `file.read()` may use **user-space buffering**, so one Python call does not necessarily correspond to **one** syscall. If data is already buffered, the call might not issue any kernel `read` at all.

### 5.2. Step 2: Following the ABI

An **ABI (Application Binary Interface)** specifies machine-level rules such as argument passing, registers, stack usage, return conventions, and preserved state. The **syscall ABI** can differ from the normal user-space **calling convention**.

On Linux x86-64 (a common illustrative case), the direct syscall convention puts the syscall number in `rax` and the first arguments in `rdi, rsi, rdx, r10, r8, r9`; the `syscall` instruction has specified effects on certain registers such as `rcx` and `r11`. This is a **Linux/x86-64-specific convention**, and must not be applied verbatim to Windows or Linux/ARM64.

Beginners should normally call library APIs with stable contracts rather than hand-writing syscall assembly; doing so avoids ABI fragility and register-clobbering bugs.

### 5.3. Step 3: Privilege Transition

The CPU executes the established kernel entry mechanism. It jumps to an OS-configured entry point, switching privilege level and relevant architectural execution state. The kernel uses a dedicated stack and state for privileged execution.

Distinguish clearly:

- A normal user-space function call normally transfers control within user-space code.
- A syscall crosses the **privilege boundary** to a kernel entry point.
- A page fault or interrupt can also enter the kernel, but with different causes and semantics.

### 5.4. Step 4: Validating Untrusted Input

The kernel must never assume pointers, sizes, and file descriptors passed from user space are valid. For instance, a `read` request might supply:

- A nonexistent or already closed `fd`.
- An absurdly large or out-of-bounds `count`.
- An unmapped pointer.
- A buffer lacking write permissions in user space.
- Memory unmapped or altered concurrently by another thread during processing.
- A file descriptor not opened for reading.

The kernel must validate and access user memory safely, handle access faults properly, and uphold the syscall contract.

Do not assume the kernel can validate a user pointer once and then access it unconditionally: **concurrency and mapping changes** make such validation brittle.

### 5.5. Steps 5–6: Performing the Work

In a file read, the kernel inspects the open-file object, current read offset (if applicable), access rights, and page cache. For a socket, reading may pull bytes from networking stack buffers. For a device file, handling may delegate to a driver.

Many I/O paths wait on hardware, allowing the scheduler to act:

~~~text
Thread A calls read
    |
    v
No data yet -> A transitions to waiting state
    |
    v
Kernel runs Thread B
    |
    v
Device completes / data arrives
    |
    v
A is woken up
    |
    v
A resumes and receives read result
~~~

That is a case involving a **context switch**. However, if data is already cached and the syscall completes quickly, it can return directly to A without running B in between.

### 5.6. Steps 7–9: Returning Results and Errors

A syscall may return a byte count, a descriptor, a status code, or an error code per interface rules. On POSIX systems, many library wrappers return `-1` and set **errno** on failure; that is a library-level contract that may differ from the kernel's raw return convention.

Error handling in C:

~~~c
#include <errno.h>
#include <stdio.h>
#include <unistd.h>

ssize_t n = read(fd, buffer, count);

if (n < 0) {
    perror("read");
} else if (n == 0) {
    /* For regular files: EOF reached if count > 0. */
} else {
    /* n bytes available, not necessarily equal to count. */
}
~~~

**A successful `read` can return fewer bytes than requested.** For a `read` with `count=0`, returning `0` should not be interpreted as EOF in the same way as a positive-count read. For pipes/sockets, outcomes also depend on close states and protocols.

## 6. Example Table: Which Operations Require the Kernel?

Some activities run completely in user-space code; others require privileged assistance.

| Activity | Syscall Needed Every Time? | Explanation |
| --- | --- | --- |
| Adding two integers in registers | Typically no | Executed directly by CPU in user mode |
| Scanning an array already in valid RAM | Typically no | Reads already mapped user memory |
| Calling a factorial function | Not necessarily | Library/application code |
| Allocating a small object from an existing heap | Not necessarily | Allocator can reuse already allocated arenas |
| Allocating a new virtual memory region | Possibly | Runtime may invoke `mmap`/`brk` or equivalent APIs |
| Opening a file by path | Typically yes | OS validates path, permissions, and handle |
| Reading a file via Python `file.read()` | Not one syscall per call | User-space buffering may satisfy reads locally |
| Sending data over a socket | Typically involves kernel operations | Accesses network stack and socket buffers |
| Renaming a file | Typically requires kernel mechanism | Mutates filesystem namespace |
| Getting current time | May avoid syscalls each time | Some OSes provide vDSO or user-mode clock reads |
| Accessing an unready virtual page | Can trigger a page fault | CPU transfers to handler to map/allocate page |
| Accessing kernel memory from user mode | Disallowed under normal protection | Raises a fault, not an arbitrary read syscall |
| Creating a new process | Requires OS mechanism | Kernel manages processes/threads and resources |
| Printing via `printf` | Not necessarily on each `printf` | Library may buffer and `write` on flush |
| Reading from an application cache | Typically no | Depends on in-memory data and app sync |

**Common mistake:** Equating "file-related operation" with "every line of code makes one syscall," or "one CPU RAM access" with "one syscall." A page fault can occur during a normal load/store, yet it is a **CPU-detected exception**, not the program calling `read`.

### 6.1. One Library API May Trigger Multiple Syscalls

An API opening a network connection might perform DNS resolution via libraries, read config files, send packets, create sockets, try multiple addresses, and manage timeouts. One high-level call can trigger **many syscalls** alongside user-space code.

Conversely, a high-level API may serve from cache without entering the kernel on that call. Therefore **do not count syscalls from source-level function calls**; use proper observability tools if you need to measure.

### 6.2. A Syscall Is Not the Same Concept as a System Service

An application calling a daemon's HTTP API is requesting a system service at the **application level**, yet sending an HTTP request does not mean there is an **"HTTP syscall."** Underneath are typically socket syscalls, while a user-space daemon implements the protocol.

In a microkernel architecture, several system functions are implemented by **user-space servers** and applications communicate via IPC. Kernel syscalls/IPC still mediate capability transfers and messaging.

## 7. System Calls, Interrupts, and Exceptions Differ

### 7.1. System Call: Voluntary Request

A program wanting to read a file, sleep, map memory, or perform network I/O via an API actively invokes the syscall path. It is an **explicit request** by the user program.

On x86-64 Linux, the `syscall` instruction is commonly used. On other architectures, the CPU may provide an **SVC** instruction or equivalent mechanism. Do not claim all OSes use `INT 0x80` or `syscall` across every CPU.

### 7.2. Interrupt: Asynchronous Signal

A network card finishing packet reception or a hardware timer notifying the CPU can raise an **interrupt**. It is generally not explicitly invoked by the instruction executing at that exact instant.

The CPU transfers control to a handler per OS rules and priorities, whether currently running user or kernel code. An interrupt can notify the kernel that I/O finished so it can wake a waiting thread.

### 7.3. Exception: Event Synchronous to an Instruction

A **page fault** occurs when a memory-access instruction hits a condition requiring handling: page not present, insufficient permissions, or another mapping condition. Integer division by zero on certain CPU/language setups can also trigger a hardware exception.

A page fault **does not automatically mean a programming bug**. For example, the first access to a demand-paged region causes a valid fault; the kernel allocates the page and resumes the instruction. Unhandled faults can trigger an application signal/error (such as `SIGSEGV` in certain POSIX cases).

### 7.4. Diagram Distinguishing Kernel Entry Paths

~~~text
                         CPU executing user code
                                  |
                 +----------------+----------------+
                 |                |                |
                 v                v                v
           System call        Interrupt        Exception
           voluntary         asynchronous    triggered by instruction
                 |                |                |
                 +----------------+----------------+
                                  |
                                  v
                     Appropriate kernel handler
                                  |
                     +------------+------------+
                     |                         |
                     v                         v
                 Handled                  Cannot handle
                     |                         |
                     v                         v
             Resume / reschedule       Report error / signal / behavior
                                       per architecture and policy
~~~

Terms like **trap, fault, exception, interrupt** can carry architecture- and manual-specific technical definitions. Here we use a functional distinction: a syscall is a **service request interface**, an interrupt is an **asynchronous notification**, and an exception is an **event raised while executing an instruction**.

## 8. A Mode Switch Is Not Always a Context Switch

This is one of the most important points when reading operating systems documentation.

### 8.1. Privilege Mode Transition

Thread T is running user code:

~~~text
T in user mode
   |
   | syscall
   v
T enters kernel mode
   |
   | brief handling
   v
T returns to user mode
~~~

Thread T may continue running from start to finish without yielding the CPU to another thread in between. This is a **mode transition**, not necessarily a **scheduler context switch**.

### 8.2. Thread/Process Context Switch

Another scenario:

~~~text
T1 calls read and blocks
   |
   v
Kernel selects T2 to run
   |
   v
T2 executes
   |
   v
T1's I/O finishes, T1 becomes ready
   |
   v
Scheduler selects T1
   |
   v
T1 returns to user mode and resumes
~~~

Here a **context switch** occurs because the scheduler switches the running thread. A context switch can involve saving/restoring register state, stack, virtual address context, and cache/TLB effects depending on architecture and optimizations; its cost differs from a simple mode switch.

### 8.3. A Page Fault Can Also Be Handled In-Place

If the kernel only needs to map a fresh page into the page table and finishes quickly, the CPU can return to retry the faulting instruction without switching threads. If reading a page from disk is needed, the kernel may block the thread and run another.

**There is no rule "one syscall = one context switch."** Mode transitions, blocking, and context switches must be distinguished when measuring performance.

### 8.4. Why Costs Vary

A mode transition may execute a privilege-transfer instruction, save/restore part of CPU state, perform safety checks, and run entry/exit code. A thread switch may need to save full thread state, choose the next task, and switch address/runtime structures.

Actual costs depend on CPU, OS, security mitigations, caches, TLBs, and workload traits. **There is no fixed nanosecond or microsecond figure** for every syscall and context switch.

Do not optimize solely to lower syscall counts while ignoring byte volume, page faults, I/O waiting, or data copy costs.

## 9. File Descriptor: An Integer Representing a Permissioned Resource

On POSIX systems, a **file descriptor (fd)** is a non-negative integer used by a process to reference a kernel-managed open object. An fd can represent a regular file, pipe, socket, device, or several other resource types.

### 9.1. Per-Process Descriptor Table

Simplified model:

~~~text
Process P
  File descriptor table
  +-----+-------------------------------+
  | 0   | standard input                |
  | 1   | standard output               |
  | 2   | standard error                |
  | 3   | opened file object -> report  |
  | 4   | socket object -> connection   |
  +-----+-------------------------------+
                 |
                 v
      Open-file description / kernel object
                 |
                 v
            File / socket / driver
~~~

Descriptors 0, 1, and 2 are conventionally used by applications for stdin, stdout, and stderr, yet can be redirected, closed, or reused; they are not guaranteed to always be a terminal.

An **fd is an index in a process's descriptor namespace**, not a direct pointer to a file on disk. The kernel validates this index and checks access permissions on the associated object.

### 9.2. `open`, `read`, `write`, `close`

~~~c
#include <fcntl.h>
#include <unistd.h>

int fd = open("lesson.txt", O_RDONLY);

if (fd == -1) {
    /* Handle file open error. */
} else {
    char buf[128];
    ssize_t n = read(fd, buf, sizeof buf);

    /* Check n before using buffer. */
    close(fd);
}
~~~

This snippet shows the lifecycle. In real programs, you **must handle errors**, interrupted reads, short reads, and `close` per contract; never assume `buffer` contains a NUL-terminated string after `read`.

### 9.3. Descriptor Numbers Can Be Reused

After `close(fd)`, the kernel can reuse the exact same fd number for another resource. Thus:

~~~text
fd = open("a.txt")   -> may return 3
close(fd)
fd2 = open("b.txt")  -> may also return 3
~~~

If some code still holds the stale `3` and uses it after `close`, it may accidentally operate on **b.txt**. That makes **use-after-close / double-close** far more dangerous than a simple error return.

Good design uses clear ownership, marks closed handles invalid, and prevents multiple components from thinking they own `close`.

### 9.4. `dup`, `fork`, and the Open-File Description

Certain APIs can create a **new descriptor referencing the same open-file description**. Those descriptors then share the **file offset** and open status flags per POSIX rules.

~~~text
fd3 ----+
        |
fd7 ----+----> same open-file description
                  |
                  v
             file offset, related flags
~~~

Conversely, opening the same path twice via separate `open` calls normally creates distinct open-file descriptions with independent offsets. Thus **same file path** does not automatically mean two descriptors share the same read position.

This matters when multiple threads/processes read a file or combine `fork` with inherited fds.

### 9.5. Close-on-Exec and Inherited Permissions

A process calling `exec` may retain descriptors unless close-on-exec is set appropriately. If an application accidentally leaks a sensitive fd to another program, the new program could retain unintended access rights.

On POSIX systems, **FD_CLOEXEC** and descriptor-creation APIs supporting atomic close-on-exec flags help avoid permission leaks across `exec`. Prefer APIs that set the flag **atomically when possible** in multithreaded programs; creating an fd and setting the flag afterward can introduce a race window in certain designs.

**A handle not only consumes a slot, it also carries authority** over the open object.

## 10. Reading and Writing: Partial Results and I/O Loops

### 10.1. `read` Does Not Promise Exactly `count` Bytes

A successful `read(fd, buffer, count)` call can return \(n\) such that:

\[
0\le n\le count.
\]

When `count` is positive, `n=0` typically means EOF on a regular file; on pipes/sockets, EOF or end-of-stream semantics are equally important. With `count=0`, returning `0` is not proof of EOF.

Reasons for short reads include:

- Fewer bytes are currently available than requested.
- The source is a pipe, terminal, or socket.
- The system returns partial data after a signal or per I/O contract.
- The protocol or library imposes a per-call limit.

Never assume "I asked for 4096 so I definitely got 4096 bytes."

### 10.2. `write` Can Write Fewer Bytes

Similarly, `write(fd, data, count)` can return a positive byte count **less than `count`** if only part was accepted. You must track how much was accepted and continue according to policy rather than resending from index 0, which could **duplicate the prefix**.

A conceptual write loop in C:

~~~c
#include <errno.h>
#include <stddef.h>
#include <unistd.h>

int write_all(int fd, const unsigned char *buf, size_t len) {
    size_t done = 0;

    while (done < len) {
        ssize_t n = write(fd, buf + done, len - done);

        if (n > 0) {
            done += (size_t)n;
            continue;
        }

        if (n == -1 && errno == EINTR) {
            continue;
        }

        /* n==0 made no progress or another error occurred.
           For nonblocking fds, EAGAIN requires waiting for readiness. */
        return -1;
    }

    return 0;
}
~~~

This example illustrates **resuming from the written offset**. Production code must also ensure each call obeys OS transfer limits and handle `EAGAIN`/`EWOULDBLOCK` for nonblocking fds. Never spin in a tight busy-loop when `write` returns `EAGAIN`.

### 10.3. `EINTR`: Syscall Interrupted by a Signal

On some POSIX-style APIs, a blocking syscall can be interrupted by a signal and fail with `EINTR`. Some operations may be restarted automatically by the runtime or OS depending on rules, signal handlers, and flags such as `SA_RESTART`.

**Do not turn this into a blanket rule "on any EINTR, retry the entire operation."** Check the contract:

- For `read`/`write`, partial bytes may already have transferred, returning a positive count instead of `EINTR` per rules.
- For operations with side effects not safely repeatable, idempotency and state checks are needed.
- Under deadlines/cancellation, retries must respect remaining total time.

A retry loop is only sound when the program avoids re-applying already completed work.

### 10.4. `EAGAIN` and Nonblocking I/O

When an fd is in **nonblocking** mode, `read`/`write` can report it cannot complete immediately (commonly via `EAGAIN`/`EWOULDBLOCK`, depending on API). That is neither a data error nor a broken connection. The application can wait for **readiness** via `poll`/`select`/`epoll`/`kqueue` or an event framework and retry.

~~~text
nonblocking read
      |
      +-- data available -> return bytes
      |
      +-- none yet -> EAGAIN
                       |
                       v
                 Wait for readiness
                       |
                       v
                 Retry when appropriate
~~~

Readiness does not guarantee the next read will deliver **the whole message**. With multiple threads or consumers, conditions can also change before the operation runs.

### 10.5. With TCP, Bytes Differ from Messages

**TCP is an ordered byte stream**, preserving no application-defined message boundaries. Two `send` calls may be observed on the receiving end in one `recv` or across many `recv` calls.

If an application uses messages, it must build **framing**:

- Length prefixes.
- Line delimiters, with clear escaping/rules.
- Headers and body lengths per protocol.
- Standardized formats such as HTTP per specification.

A single `recv` syscall does not mean "receive one message." If you need exactly 1000 bytes, you need a bounded read loop handling EOF and timeouts.

### 10.6. Closing a Resource Does Not Prove Business Success

Closing a file, socket, or connection does not guarantee:

- Data has synced durably to storage.
- The server processed the request.
- The DB transaction committed.
- The peer read all contents.
- Retries caused no duplicate side effects.

Those are **distinct levels of commitment**. Defining "success" requires checking each layer's contract: user code, wrapper, kernel I/O, protocol, and business logic.

## 11. User and Kernel Memory: Copying, Validation, and Page Faults

### 11.1. User Pointers Are Untrusted Input

A program can pass a pointer and length to a syscall. For instance, `read(fd, buf, len)` asks the kernel to **write up to `len` bytes into `buf`**. If `buf` is not validly mapped or not writable, the kernel must reject it or follow error rules instead of blindly writing into supervisor memory or another process.

In principle, the kernel accesses user pointers through validated user-memory access mechanisms, often via helpers analogous to **copy_from_user/copy_to_user** in systems with such APIs. Exact helpers and fault-handling paths vary across OSes.

### 11.2. Why Can't User Pointers Be Dereferenced Arbitrarily?

A user pointer might:

- Be `NULL` or unmapped.
- Point to a read-only page even though the syscall wants to write.
- Point to a region unmapped concurrently by another thread.
- Sit near the end of a valid range so a large `len` overflows into forbidden addresses.
- Point to a valid lazy region whose access triggers a legitimate page fault needing handling.
- Have its contents modified **between check time and use time**.

The kernel must handle every case safely under its protection model to prevent application input from crashing the entire system.

### 11.3. `EFAULT` and Error Handling

On certain POSIX syscalls, invalid user memory addresses may return **EFAULT**. Yet do not assume **every** bad pointer always yields the exact same error code; semantics and partial read/write behavior depend on the syscall and OS.

At the application layer, **never treat a buffer as populated** after a syscall fails or only transfers partially.

### 11.4. Time-of-Check to Time-of-Use (TOCTOU)

When the kernel or an application checks state and uses it later, the state may change in between.

Application-level example:

~~~text
1. Check that path /tmp/report.txt is safe.
2. Another process swaps the path/symlink in the shared directory.
3. Open /tmp/report.txt.
4. May open a different object than the one checked.
~~~

This is a **check-vs.-use race condition**. A better pattern is opening the object via a safe API and operating on the **opened handle**, combined with relevant flags/rules such as relative paths, no-follow, or post-open verification depending on the OS.

Likewise, the kernel must handle mutable user data carefully: if user inputs can change after checks, copy/pin/locking strategies or protocols ensure validated values match used values.

### 11.5. Copying Data Across the Boundary Has Cost

A syscall transferring data between a kernel buffer and a user buffer may need to **copy bytes**. If an API transfers `n` bytes and performs a linear copy, copy cost often includes a term proportional to `n` in an analytical model:

\[
T(n)\approx T_{\text{entry}}+T_{\text{validation}}+T_{\text{I/O}}+T_{\text{copy}}(n).
\]

This is an analytical model, not a mandatory measurement formula. Some I/O paths use the page cache, DMA, memory mapping, zero-copy, or buffer ownership transfer, altering the number of copies.

Do not equate **fewer syscalls** with **zero-copy** or **low latency** without inspecting the entire data path.

## 12. Virtual Memory, Page Faults, and `mmap`

### 12.1. Accessing a Page Can Invoke the Kernel Without an Explicit Syscall

When a program reads a valid virtual address whose physical page is not yet ready, the CPU can raise a **page fault**. The kernel inspects mapping metadata and decides to:

- Allocate a new page and map it.
- Load data from a file-backed mapping or another source.
- Perform copy-on-write if a write requires a private copy.
- Reject the access if the address or permissions are invalid.

Once handled, the instruction can retry. An unrecoverable permission fault can raise a signal or process error.

### 12.2. Demand Paging

**Demand paging** lets an unused mapped page avoid occupying physical RAM at mapping creation time. Only upon first access does the kernel perform the required allocation/load.

This reduces physical allocation for regions never touched, at the cost of **page-fault overhead** on first touch. Virtual address allocation differs from physical pages actively backing it.

### 12.3. `mmap`: Mapping Rather Than Eagerly Reading the Whole File

On systems with `mmap` APIs, an application can request mapping a file or memory region into its virtual address space. Code then accesses data via **ordinary CPU loads/stores**, instead of issuing a `read` call for every slice.

~~~text
User program
    |
    | mmap request
    v
Kernel creates mapping
    |
    v
User virtual address range
    |
    | Normal CPU loads/stores
    v
MMU / page faults / page cache as needed
~~~

**`mmap` does not mean bypassing the kernel**: creating the mapping uses an OS syscall, page faults can enter the kernel, and access rights remain enforced by the MMU.

### 12.4. Shared vs. Private Mapping

A mapping can carry **shared** or **private/copy-on-write** semantics depending on API and OS. On some systems, `MAP_SHARED` allows updates to propagate to the shared backing object under API rules; `MAP_PRIVATE` isolates writes locally via copy-on-write without modifying the underlying file in the same way.

Disk-sync semantics, cross-process visibility ordering, and I/O fault behavior **cannot be inferred from the names shared/private alone**. Inspect `mmap`/`msync` contracts and file types.

### 12.5. Copy-on-Write During Process Creation

Certain `fork` implementations on Unix-like systems let parent and child **initially share physical pages** marked appropriately read-protected. When either writes a page, a fault triggers creating a private copy via **copy-on-write (COW)**.

This makes spawning processes much faster than copying all RAM up front in many scenarios. Yet `fork` still incurs page table, process state, and resource costs; there is no `O(1)` guarantee on process creation cost.

### 12.6. Buffer Cache and Page Cache

The operating system can cache file contents in the **page cache**, so subsequent reads do not necessarily hit physical storage. The kernel manages cached pages by policy and reclaims them when needed.

Therefore a file read does not imply a physical SSD read; nor is every read guaranteed to run at RAM speed. Observe workload, cache hits, page faults, I/O queues, and file sizes.

## 13. Processes, Threads, and Lifecycle Syscalls

### 13.1. Program, Process, and Thread Differ

- **Program** usually means executable code and data, such as a binary file on disk.
- **Process** is an execution entity with an address space and OS-managed resources.
- **Thread** is an execution flow with its own registers and stack, normally sharing its process's address space and resources.

A process can contain multiple threads. Multiple threads in the same process run user code and can call syscalls concurrently. **A syscall does not automatically spawn a new thread.**

### 13.2. `fork`: Creating a Child Process on Unix-Like Systems

On systems providing `fork()`, a child process is created following specific state inheritance rules:

~~~text
Parent process
    |
    | fork()
    +------------------+
    |                  |
    v                  v
Parent continues      Child continues
(ret > 0)             (ret == 0)
    |                  |
    v                  v
May wait()            May exec() or
for child exit        run child branch
~~~

In POSIX `fork`:
- In the parent, success returns the **child's PID**.
- In the child, the return value is **0**.
- On failure, the parent receives `-1` and `errno` per contract.

Inheritance of fds, signals, memory, and locks involves subtle rules. In multithreaded programs, operations in the child after `fork` and before `exec` require great care per POSIX and runtime rules.

### 13.3. `execve`: Replacing the Program Image

An `exec` mechanism **replaces the running program image inside a process** with a new program. On success, it does not return to the old code like a normal function call. Certain resources/attributes persist per policy; descriptors marked close-on-exec are closed.

~~~text
Shell process
    |
    | fork / system spawn
    v
Child process
    |
    | exec target program
    v
Process runs new code
    |
    | exit
    v
Parent collects status via wait
~~~

This is an illustrative model; shells/OSes may use other APIs. Windows does not create processes using Unix's exact `fork`+`exec` sequence.

### 13.4. `wait` and Zombies

On Unix-like systems, when a child exits, the kernel retains **termination status** for the parent to collect via `wait`/`waitpid`. During that window the child can be a **zombie**: most runtime resources are already reclaimed, leaving a status entry for the parent or reaper.

A zombie **does not mean the process is still burning CPU and holding every file descriptor**. Failing to reap when required accumulates terminated status entries.

### 13.5. PIDs Can Be Reused

A PID is not an immutable eternal identifier. The OS can reassign a PID to a different process after the previous process exits and is reaped. Saving a PID and acting on it much later risks targeting a brand-new process.

Some systems offer **handles/`pidfd`** or more stable references within appropriate scopes. Process lifecycle management must distinguish live identity, terminated status, and PID reuse risks.

## 14. Signals, the Scheduler, and Preemption/Suspension

### 14.1. Signals Differ from Normal Syscalls

On POSIX systems, a signal is a notification/event mechanism with special semantics. A process can request sending a signal through OS APIs; the kernel can also deliver a signal due to a fault such as an invalid memory access.

Signal handlers can run asynchronously relative to normal execution and are severely restricted in what is safe to do inside them. Never treat a signal as a plain synchronous function call.

### 14.2. Async-Signal-Safety

Inside a POSIX asynchronous signal handler, you cannot freely call library functions like `printf`, `malloc`, or acquire mutexes without verifying **async-signal-safety**. Libraries may be mid-update when interrupted; re-entering unsafe functions can deadlock or corrupt state.

Common designs set a flag per rules, write to a self-pipe/`eventfd` where supported, or hand heavy work off to an event loop in normal context. Never run a long DB transaction inside a signal handler.

### 14.3. Blocking Syscalls Do Not Mean the CPU Idles

If Thread A blocks waiting for I/O, the kernel can pick another thread to run:

~~~text
Thread A: socket read -> waiting
Thread B: computing -> running
Thread C: ready -> eligible to run
~~~

On one CPU core, threads still make interleaved progress; on multiple cores, they can run in parallel when eligible. Proper synchronization remains essential to prevent race conditions.

### 14.4. Syscalls and Cancellation

An interrupted syscall or a process receiving a termination signal **does not roll back side effects already performed**. Consider:

- Were partial bytes already transmitted?
- Does the runtime auto-restart the call?
- Are deadlines or timeouts still valid?
- Are descriptors/sockets/locks properly released?
- Did the remote transaction already commit?

Resource cleanup and business-effect correctness are two distinct questions.

## 15. OS Permissions: Protection at the Syscall Boundary

### 15.1. User Mode Differs from User Account Identity

There are two separate meanings:

1. **User mode:** CPU execution privilege level of the code.
2. **User identity:** account and rights used for access control decisions.

An application running under an administrator account still executes almost all its code in **user mode**. Strong account privileges do not turn application code into kernel mode.

An unprivileged program is still allowed to **invoke** syscalls; the kernel decides whether the specific requested action is permitted.

### 15.2. File Permissions

When opening a file, OS components evaluate:

- The path and referenced object.
- Process identity and privileges.
- Object and parent directory permissions.
- Requested access mode: read, write, create, truncate, or execute.
- Additional policies such as ACLs, MAC, or sandboxes.

A path can traverse symlinks, mount points, or racing directory entries; inspecting a path string alone cannot prove access rights on the final target object.

### 15.3. Permissions Bound to File Descriptors

An open descriptor carries authorized access rights to the underlying object per OS mode and policy. Renaming the file or changing certain path attributes **does not necessarily** invalidate an already open descriptor right away.

An fd inherited or passed to another process can transfer considerable authority. Therefore manage **close-on-exec, handle transfer rights, and IPC** properly.

### 15.4. Least Privilege and Capabilities

The principle of **least privilege** requires granting only necessary permissions for only as long as needed. Supporting mechanisms include:

- User/group permissions and ACLs.
- Mandatory access control or sandbox policies.
- Capabilities dividing specific privileged operations.
- Filtering permitted syscalls.
- Broker processes holding higher privileges behind narrow APIs.
- User namespaces, isolation, and quotas.

These mechanisms are not interchangeable. Linux capabilities split up privileges traditionally concentrated in superuser, yet **do not turn a user-space process into kernel code**.

### 15.5. `seccomp`

On Linux, **seccomp** provides mechanisms to restrict a process's syscalls by policy. A policy can allow, deny, or apply other actions depending on the interface used.

Syscall filtering shrinks attack surface, yet does not replace file permissions or business checks. A process can still cause harm through permitted syscalls and already granted fds.

Never build a syscall allowlist by guessing from high-level API calls, because runtimes rely on auxiliary syscalls for memory, signals, threading, or I/O.

### 15.6. Containers and the Host Kernel

Typical containers use **namespaces** and **cgroups** alongside other policies to isolate processes. Processes inside a container still run user-space code and their syscalls are serviced by the **host kernel**:

~~~text
Process in container (user mode)
             |
             | syscall
             v
Host kernel
  - checks namespaces/permissions/policies
  - schedules and limits host resources
             |
             v
Permitted target object
~~~

Containers do not automatically carry an independent kernel per application. Specialized isolating runtimes may add extra layers, so inspect the actual architecture.

### 15.7. Virtual Machines and the Guest Kernel

In a virtual machine, the guest OS normally has its own **guest kernel**. User-mode processes in the guest issue syscalls to the **guest kernel**, under virtualization provided by the hypervisor.

~~~text
Guest application (user mode)
             |
             | syscall per guest ABI
             v
Guest kernel
             |
             | Interacts with virtual devices as needed
             v
Hypervisor / underlying host
~~~

Key distinction:
- Containers typically **share the host kernel**.
- VMs typically **run a separate guest kernel** inside a virtualized machine.

You cannot claim every syscall from an app inside a VM goes straight into the host kernel along the same path as a container.

## 16. Operating System APIs and Portability

### 16.1. Syscalls, libc, and POSIX

**POSIX** standardizes a set of Unix-like behaviors and interfaces. `libc` implements those API functions, many calling syscalls when needed.

However:
- Not every POSIX function is a syscall.
- Not every Linux syscall is a POSIX API.
- One API may call **multiple syscalls** or execute solely in user space.
- Syscall ABIs vary across CPU architectures and OSes.
- Syscall numbers are not stable cross-OS APIs.

### 16.2. Windows APIs Differ from the Linux Syscall ABI

On Windows, applications normally use supported interfaces such as the **Win32 API**, passing through runtime layers and interfaces into the Windows NT kernel.

Internal syscall numbers are not a stable interface to hardcode into cross-version applications. Portable or maintainable programs should use documented APIs, not undocumented syscall numbers or internal offsets.

Reading a file may use `CreateFile`/`ReadFile` on Windows rather than POSIX `open`/`read`, even though both ask the OS to manage handles and permissions.

### 16.3. macOS and Unix-Like Systems

macOS/Darwin combines BSD/Mach components, yet does not copy the Linux syscall ABI. Linux-specific interfaces like `epoll` or Linux `/proc` layouts do not exist everywhere across Unix-like OSes; other systems use mechanisms such as `kqueue`.

### 16.4. High-Level Languages Only Hide Part of the Differences

Python or Java provide cross-platform standard libraries yet remain subject to differences in:

- File permissions, symlinks, and path encodings.
- Process management, signals, and subprocesses.
- Networking configuration.
- Socket timeouts, buffering, and async I/O.
- Rename, file locking, and durability behavior.
- Handle lifetimes and error codes.

A portable design requires **behavioral contracts and tests on supported OSes**, not merely calling identical function names.

## 17. Kernel Protection and Security Limits

### 17.1. Kernel Bugs Have High Impact

Hardware boundaries stop an application from accidentally overwriting kernel pages, yet a memory-safety bug in kernel code or a driver is severe because that code runs with elevated privilege.

Mitigations typically include:
- Validating arguments, pointers, and lengths.
- Accessing user memory via safe helpers.
- Limiting privileges and checking internal structures.
- Shrinking attack surface where feasible.
- Static analysis, fuzzing, and kernel hardening.
- Auditing concurrency, races, and object lifetimes.

**The kernel is trusted by the model**, yet that never means kernel code is bug-free.

### 17.2. KPTI and Side Channels

Certain **side-channel** attacks exploiting timing, caches, or microarchitecture can leak information even when architectural access controls forbid direct reads. Where applicable, **KPTI (Kernel Page Table Isolation)** reduces kernel mappings present while user code executes, mitigating specific risks.

Such mitigations can affect user/kernel transition costs. Never assert that all systems map kernel space identically or that KPTI eliminates all side channels.

### 17.3. Distinguishing Protection Mechanisms

- **Page permissions:** read/write/execute and user/supervisor bits.
- **ASLR:** randomizing parts of the address space layout.
- **NX/DEP:** preventing execution in non-executable memory regions.
- **Sandboxes and syscall filtering:** limiting actions a process may request.
- **Application authorization:** verifying whether a caller may view/edit business data.

Each layer has a distinct goal. An API permitted by the OS to read a file can still violate **business authorization** if it exposes that file to an unauthorized user.

### 17.4. The Kernel Boundary Is an Untrusted-Input Boundary

The kernel must treat all user-controllable parameters as untrusted input: syscall number, pointers, lengths, fds, flags, struct payloads, or requests sent to drivers.

This lesson applies equally to applications: data arriving from HTTP requests or input files must be validated for **type, domain, authorization, and semantics**, rather than trusting type annotations or assuming a successful syscall implies valid content.

## 18. Syscall Performance: Entry Overhead, Batching, and Data Transfer

### 18.1. Why Do Syscalls Have Overhead?

An ordinary addition can execute in user mode on registers already in the CPU. A syscall normally requires **crossing the privilege boundary**, validating inputs, looking up objects, doing work, and returning.

A conceptual model:

\[
T_{\text{syscall}}
\approx T_{\text{entry/exit}}+T_{\text{validation}}
+T_{\text{work}}+T_{\text{wait}}+T_{\text{copy}}.
\]

Terms are not always independent; this is not a rigid measurement formula. A slow call is often dominated by **waiting on a device** rather than raw user/kernel transition cost.

### 18.2. Buffering Reduces Boundary Crossings

Writing one byte per syscall to send `n` bytes takes `n` crossings. Batching into chunks of `B` bytes ideally reduces call count to:

\[
\left\lceil\frac{n}{B}\right\rceil.
\]

In practice, partial writes, kernel limits, signals, and library buffering also apply. Example:

~~~python
def write_lines(path: str, lines: list[str]) -> None:
    with open(path, "w", encoding="utf-8") as file:
        for line in lines:
            file.write(line)
~~~

`file.write` is a Python-level API; each call **does not necessarily trigger one `write` syscall** because buffering aggregates writes. Never chase fewer syscalls by ignoring flush/close error checks.

### 18.3. Batching in Databases and Networking

Querying a DB 1000 times to fetch 1000 students accumulates round-trip latency. An appropriate JOIN or batch query reduces round-trips. Yet overly huge batches inflate RAM, time-to-first-result, transaction duration, and error recovery cost.

**Measurement** is essential when sizing batches. Never assume "largest batch" is always fastest.

### 18.4. Zero-Copy Does Not Mean No Kernel

Paths such as `sendfile` or page-transfer mechanisms can reduce extra byte copies between user buffers and kernel buffers.

~~~text
Conventional path:
  File/page cache -> user buffer -> socket buffer/network

Reduced-copy path:
  File/page cache ------> socket/network
~~~

Not every device, kernel, or file type supports the same optimizations. Zero-copy does not mean **no syscalls**, no validation, or zero copies across all hardware/software layers. Page pinning and buffer lifetimes may also need extra care.

### 18.5. vDSO and Time

On certain Linux setups, **vDSO** lets specific system-query calls run directly in user mode via OS-supported shared mappings, avoiding a syscall trap each time—for example, variants of `clock_gettime` depending on architecture and clock source.

**Do not assume** every time query enters the kernel, or that every OS provides the same vDSO mechanism.

### 18.6. Measuring the Right Cost

Evaluating performance requires looking at:

- Wall-clock latency and CPU time.
- I/O wait time vs. active CPU execution time.
- Syscall counts by type and per-call latency.
- Context switches, page faults, and cache misses.
- Throughput, peak memory, and P95/P99 latency under load.
- Network cost and whether reads hit page cache or physical devices.

A program making few syscalls can still be slow if it processes huge inputs or runs an \(O(n^2)\) algorithm. Understanding the user/kernel boundary helps **ask the right performance questions**, rather than yielding one rigid optimization rule.

## 19. Asynchronous I/O, Readiness, and Completion

### 19.1. Blocking I/O

If a thread calls blocking `read` before data is available, the kernel puts the thread to sleep and schedules another thread:

~~~text
T1 calls read -> waits for data
      |
      v
Scheduler runs T2
      |
      v
Data arrives / I/O completes
      |
      v
Wake T1
      |
      v
T1 is scheduled and receives result
~~~

Blocking I/O does not halt the entire CPU; other ready threads continue making progress.

### 19.2. Nonblocking I/O

With a nonblocking fd, an operation returns immediately with available data or a status error such as `EAGAIN`/`EWOULDBLOCK` if not ready. An event loop waits for readiness via APIs:

- `select`/`poll` where supported.
- `epoll` on Linux.
- `kqueue` on BSD/macOS systems.
- Equivalent notification mechanisms on other OSes.

Do not treat them all as the same syscall or assume identical readiness semantics across all fd types.

### 19.3. Event Loops

~~~text
Register sockets to monitor
           |
           v
Wait for kernel readiness notifications
           |
           v
Handle ready sockets
           |
           v
Update connection state
           |
           +----> repeat loop
~~~

An event loop can manage many connections without dedicating a thread to each. Still, CPU-heavy callbacks stall the event loop; fairness policies and bounded buffers/queues remain necessary.

### 19.4. `epoll` Level-Triggered vs. Edge-Triggered

On Linux, `epoll` offers two notification modes:

- **Level-triggered:** readiness continues to be reported as long as the condition holds per API rules.
- **Edge-triggered:** notifications fire on state transitions; callers typically drain nonblocking reads/writes until `EAGAIN` per the required pattern.

A classic edge-triggered bug is reading only part of available data on an event, leaving bytes sitting in the buffer with no guaranteed new wakeup event. Always understand the contract and drain loop carefully.

### 19.5. Readiness Is Not I/O Completion

**Readiness** reports that an operation can currently make progress without blocking in that mode. It does not promise one `recv` returns a full message.

**Completion** reports the outcome of an I/O operation already submitted to the system. APIs like Windows IOCP or Linux `io_uring` support completion models with distinct semantics around buffer lifetimes, cancellation, ordering, and error reporting.

### 19.6. `await` Is Not a Syscall Name

~~~python
import asyncio


async def wait_a_moment():
    await asyncio.sleep(0.01)
    return "done"
~~~

`await` is part of language/runtime async machinery; **there is no OS syscall named `await`**. The runtime uses timers, an event loop, and OS syscalls underneath.

An async program does not automatically eliminate blocking calls, syscalls, or memory pressure. Always inspect the event loop, queues, and drivers/adapters in use.

### 19.7. Backpressure

When an application receives data faster than it can process, buffers and queues grow without bound unless constrained. Enforce:

- Maximum request/frame sizes.
- Concurrency limits on tasks/connections.
- Bounded queues with wait or reject policies.
- Pause/resume reading mechanisms.
- Deadlines and idle timeouts.
- Monitoring pending bytes and memory peaks.

This bridges **syscalls**, **queue data structures**, **scheduling algorithms**, and overload resilience.

## 20. Observing Syscalls and Finding Bottlenecks

### 20.1. `strace` on Linux

In an appropriate Linux environment, an illustrative command:

~~~bash
strace -e trace=openat,read,write,close -o /tmp/syscall-trace.log ./app
~~~

This traces selected syscalls while running a program if the tool is installed and permissions allow. This is an **illustrative conceptual example**, not a command run on the learner's machine.

Caveats:
- Tracing adds overhead and can perturb timing.
- Traces may expose sensitive paths, payloads, or metadata.
- One user-level API call may emit multiple syscalls or zero due to buffering.
- Calls served via vDSO/cache will not show up as syscalls each time.
- Appropriate permissions and permitted monitoring scope are required.

### 20.2. Other Tools

Windows provides ETW and appropriate performance/tracing tools; Unix-like systems have dedicated tracing frameworks; Linux also provides `perf`/`eBPF` in suitable environments.

You may need to observe syscall counts and latencies, scheduling, page faults, I/O latency, permission errors, and open resource counts. No single tool observes everything with zero overhead.

### 20.3. Reading a Sample Trace

~~~text
openat(...) -> 3
read(3, ..., 4096) -> 4096
read(3, ..., 4096) -> 500
read(3, ..., 4096) -> 0
close(3) -> 0
~~~

Assuming a regular file and positive count:
1. Opened successfully, returning fd `3`.
2. Read `4096` bytes.
3. Read remaining `500` bytes.
4. `read` returned `0`, consistent with EOF.
5. Closed descriptor.

Never conclude there were **three physical disk reads**, as data may have come from the page cache.

### 20.4. When Traces Look Slow

Many tiny writes suggest inspecting buffering, yet do not alone prove syscall entry overhead is the dominant cost. Slow `read`s can stem from waiting on storage, cache misses, networking, locks, or scheduling. Inspect timestamps, byte counts, concurrency, and workload context before concluding.

**A trace is an observation tool, not proof of program correctness.** A program can execute completely valid syscalls while writing to the wrong file or dropping data.

## 21. End-to-End Scenario: Serving Lesson Files Over HTTP

A learning platform provides an endpoint to download materials. The server must authenticate, check lesson access rights, open the file, stream bytes, and clean up the file/socket according to ownership.

### 21.1. Path from API to Kernel

~~~text
HTTP client
    |
    v
Web service in user space
    |
    | authenticate + check business permissions
    v
File API / Socket API
    |
    | appropriate syscalls
    v
Kernel
    | check OS permissions
    | page cache, filesystem, network stack
    v
Storage / network devices
~~~

The kernel knows the server process is allowed to read the file, yet **does not automatically know whether Student A is allowed to view Lesson B**. The application must enforce business authorization before releasing bytes.

### 21.2. Intentionally Flawed Design

~~~python
def download_bad(path, sock):
    file = open(path, "rb")
    content = file.read()
    sock.send(content)
    file.close()
~~~

Problems:
- If `read`/`send` fails, the file may leak open.
- Reading the entire file into `content` can consume excessive RAM.
- `send()` may transmit fewer bytes than `len(content)`.
- No HTTP framing/headers.
- No authentication/authorization, timeouts, or resource bounds.
- Unclear ownership over `sock`.

Never use this pattern in a production server.

### 21.3. Controlled Streaming Pattern

~~~python
def send_file_chunks(path: str, sock, chunk_size: int = 64 * 1024) -> int:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")

    total = 0

    with open(path, "rb") as file:
        while True:
            chunk = file.read(chunk_size)
            if not chunk:
                break

            sock.sendall(chunk)
            total += len(chunk)

    return total
~~~

Here the function **owns the file** and closes it via `with`, while **borrowing the socket** from its caller without closing it. Chunked reading reduces peak per-request memory usage.

**This is still not a complete HTTP protocol handler**. It emits no status/headers, omits Range/Content-Length/chunked encoding, and does not handle slow clients, framing, or timeouts; `sendall` raising an exception after partial transmission means `total` does not prove the peer processed the final bytes.

### 21.4. What Else Is Needed in Production?

- Authentication and per-user/document authorization.
- Protection against path traversal and unexpected symlinks.
- File size limits, content types, and concurrent download caps.
- Proper HTTP response semantics, including error paths.
- Timeouts and backpressure.
- Cleanup if the client disconnects or task cancels.
- Metrics for bytes, latency, errors, and open handles.
- Leveraging streaming/`sendfile` via the web server when appropriate.
- Testing empty files, huge files, missing files, permission errors, and network drops.

### 21.5. Memory Estimation

If 1000 clients simultaneously download a 100 MB file, loading full files into per-client buffers can require:

\[
1000\times100\text{ MB}=100000\text{ MB},
\]

excluding additional overhead. Using 64 KiB chunks sharply reduces buffer memory **per request**, though open connections, kernel caches, and active tasks still consume system resources.

Numbers illustrate order of magnitude; MB and KiB follow different unit conventions. Real capacity must be validated with limits and measurements.

## 22. Guided Practice: Tracing a Read/Write Call

This practice aims to **trace data paths across the user/kernel boundary**, recognize return values, and verify resource cleanup paths. The C/POSIX examples below apply to systems supporting those APIs; they are not native Windows programs.

### 22.1. C Example Reading a File in Chunks

~~~c
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

int main(void) {
    int fd = open("input.txt", O_RDONLY);
    if (fd < 0) {
        perror("open");
        return 1;
    }

    unsigned char buffer[4096];
    unsigned long long total = 0;
    int failed = 0;

    for (;;) {
        ssize_t n = read(fd, buffer, sizeof buffer);

        if (n > 0) {
            total += (unsigned long long)n;
            continue;
        }

        if (n == 0) {
            break; /* EOF for regular file, positive count. */
        }

        if (errno == EINTR) {
            continue;
        }

        perror("read");
        failed = 1;
        break;
    }

    if (close(fd) < 0) {
        perror("close");
        failed = 1;
    }

    if (failed) {
        return 1;
    }

    printf("Total bytes: %llu\n", total);
    return 0;
}
~~~

**How to analyze it:**

1. `open` asks the kernel to open `path` read-only and returns a descriptor or error.
2. Each `read` requests at most `sizeof buffer` bytes; `n > 0` is the byte count actually returned.
3. `n == 0` signals completion for a regular file with positive count.
4. `EINTR` can be retried within this read operation.
5. Other errors are reported; the program never treats `buffer` as validly filled.
6. `close` is called once after a successful `open`, even if the read loop failed.
7. Total bytes sums only positive return values.

**Limitations of this example:** Does not sandbox user-supplied paths, enforce file-size quotas, perform nonblocking I/O, or handle deferred write-close edge cases. Printing total bytes after `close` reflects what was read, not that the file stays unchanged across runs.

### 22.2. Why Handle `close` Errors?

On files or other resources, `close` can report errors per OS rules. On write paths, deferred I/O errors may surface during sync or `close`. Not every application should retry `close`; **blindly retrying** can be hazardous on systems that allow the descriptor number to be reassigned even after a failed or ambiguous `close`.

Designs should log the failure, determine business outcome, and apply appropriate recovery. **Never blindly call `close(fd)` again merely because a previous `close` failed** without verifying the OS/API contract.

### 22.3. Pseudocode: File Read Path from User to Kernel

~~~text
Application:
    fd = open(path, READ_ONLY)
    n  = read(fd, user_buffer, capacity)

Kernel:
    look up descriptor in fd table
    verify open state and read permission
    validate user_buffer range for writing
    retrieve bytes from page cache / filesystem / device
    copy at most capacity bytes into valid user region
    return n or error

Application:
    if n > 0: process exactly n bytes
    if n == 0: interpret EOF per resource type and count
    if n < 0: inspect errno and error policy
    close(fd) when ownership ends
~~~

Pseudocode omits internal kernel details. For pipes/sockets, data sources and blocking conditions differ from regular files; partial results and page faults can also arise mid-call. The core idea is that **fd, buffer, size, and permissions** all sit on a validated boundary.

### 22.4. Thought Experiment: Partial `read`

Suppose `capacity=4096` yet `read` returns `1200`. The application may use bytes at indices:

\[
0\le i<1200.
\]

Never treat `buffer[1200..4095]` as newly read data; it may contain stale bytes or uninitialized memory depending on allocation. If treating data as a C string, `read` **never appends a NUL terminator**; reserve space and terminate explicitly under a text contract.

Example:

~~~c
char buffer[4097];
ssize_t n = read(fd, buffer, 4096);

if (n >= 0) {
    buffer[n] = '\0';
    /* Process as text only if encoding/protocol permits. */
}
~~~

If `n < 0`, never use `n` as an array index. And if payloads contain interior `0` bytes or are binary, **never treat the buffer as an ordinary C string** merely because a trailing NUL was written.

### 22.5. Thought Experiment: Why "Every `read` Is a Syscall" Fails

In Python:

~~~python
with open("input.txt", "rb") as file:
    a = file.read(1)
    b = file.read(1)
~~~

A buffered reader object can pull a large block from the kernel into a library buffer on the first read. The second `read(1)` may simply copy one byte from that buffer, **issuing no new kernel `read` syscall right then**.

This also explains why mixing buffered and unbuffered read APIs on the same descriptor without coordination easily misaligns offsets and observed data.

### 22.6. Thought Experiment: Page Faults Differ from `read`

A program accesses:

~~~c
int x = array[i];
~~~

If `array[i]` belongs to a valid virtual mapping whose page is not resident yet, the CPU can trigger a **page fault**, the kernel allocates/loads the page, and the instruction resumes. That does not mean the program **called a `read` syscall** on that line.

Nor does every array access trigger a page fault; once the page is resident and mapped, subsequent accesses complete via ordinary CPU/memory operations.

## 23. Checklist for Designing Safe User/Kernel Interfaces

When writing software using files, networks, memory mappings, or processes, follow this sequence:

**Step 1 — Decide whether an operation actually needs OS assistance.** Arithmetic on in-memory data needs no syscalls simply because code runs on an OS.

**Step 2 — Pick documented APIs.** Prefer language/runtime/POSIX/Win32 APIs rather than hardcoding syscall numbers and register ABIs unless low-level systems work genuinely demands it.

**Step 3 — Validate inputs.** Paths, buffers, fds, lengths, flags, addresses, permissions, and formats must belong to valid domains.

**Step 4 — Check business authorization before invoking the OS.** The kernel checks process permissions, yet typically does not know per-student/document policies.

**Step 5 — Assign clear resource ownership.** Who opens files/sockets, who borrows them, who closes them? Prevent use-after-close, double-close, and unintended fd inheritance.

**Step 6 — Check return values and errors.** Never inspect a buffer before checking how many bytes arrived. Never ignore `-1`/`errno`.

**Step 7 — Handle partial I/O.** `read`/`write`/`send`/`recv` can return fewer bytes than requested; design loops, framing, deadlines, and size caps.

**Step 8 — Distinguish blocking from nonblocking.** For `EAGAIN`, wait for readiness/completion rather than busy-spinning. For blocking calls, apply timeouts/deadlines as needed.

**Step 9 — Distinguish committed state.** `close` differs from `fsync`; sending bytes differs from peer processing; a timeout does not prove remote side effects did not happen.

**Step 10 — Account for concurrency and state mutation.** Pointers, paths, fds, file offsets, and open data can be altered concurrently; use proper synchronization, handles, and contracts.

**Step 11 — Consider performance.** Are buffers appropriately sized? Is I/O hitting cache or disk? Are there excessive tiny syscalls, redundant copies, or blocking context switches?

**Step 12 — Observe and test.** Test empty inputs, permission failures, EOF, partial I/O, timeouts, cancellations, multiple processes, and concurrent load. Use tracing/profiling safely without leaking sensitive data.

**Step 13 — Account for containers and VMs.** Namespaces, seccomp, cgroups, guest kernels, and runtime caps can alter errors and permissions compared to dev machines.

**Step 14 — Document guarantee boundaries.** Document OS/CPU requirements, supported levels, retry/idempotency rules, durability commitments, and failure recovery.

### 23.1. Example Contract

~~~text
Function: load_submission(student_id, submission_id)

Input:
  student_id, submission_id validated for type and domain

Authorization:
  verify student_id has rights to view submission_id
  ensure permission check consistency before serving data

System API:
  open file object via validated handle/path
  read contents in bounded chunks within allowed limits

Resource ownership:
  this function owns the file handle and must close it on exit
  response socket is owned by the web framework

Success:
  payload matches expected format and response obeys protocol

Failure:
  permission denied -> do not read or leak data
  file error -> return error status, never substitute empty data
  client cancel -> close file, stop streaming per contract

Performance:
  stream instead of buffering huge files completely in memory
  bound bytes/concurrency/deadlines

Observability:
  metrics for bytes, latency, errors, active handles
  logs omit unnecessary personal contents
~~~

This contract joins **OS abstractions** with **application security and correctness**. Syscalls form part of the execution path, rather than determining all business outcomes on their own.

## 24. Misconceptions to Avoid

| Misconception | Why It Is Wrong | Correct Understanding |
| --- | --- | --- |
| "User space is memory shared by all users" | Each process has its own virtual address mappings per OS | User space is the execution realm without kernel privileges |
| "Kernel space is a separate CPU" | One core switches between both modes | Different modes, not necessarily different cores |
| "Only admin accounts make syscalls" | Normal user processes call syscalls too | The kernel validates permissions per request |
| "Running an app as admin runs it in kernel mode" | User identity and CPU privilege differ | Account privileges do not change ring/EL |
| "Every library call is a syscall" | Many library functions stay in user space | Syscalls are explicit entries into the kernel |
| "Each Python `file.read()` maps to one `read` syscall" | Buffering coalesces calls | Distinguish high-level APIs from underlying syscalls |
| "Every syscall causes a scheduler context switch" | Kernel can handle it and return to the same thread | Mode switch differs from context switch |
| "Page faults are always illegal accesses" | Demand paging/COW trigger valid faults | Kernel can resolve and retry the instruction |
| "A page fault is a `read` syscall" | It is a memory-access exception | No syscall need be involved |
| "Every syscall reads disk or network" | Many manage metadata/processes/memory | Kernel services span many subsystems |
| "The kernel trusts pointers passed from user space" | Pointers/lengths can be invalid or race | Kernel treats user inputs as untrusted |
| "`read(4096)` always returns 4096 bytes" | Reads can return fewer bytes | Use the actual returned `n` and loop if needed |
| "`recv` returns one whole TCP message" | TCP is a byte stream | Implement explicit framing |
| "`write` succeeding means peer processed it" | Kernel byte acceptance differs from app commit | Protocols require explicit acknowledgments |
| "`close` ensures durability across power loss" | Caches and buffers exist across layers | Use explicit sync/durability mechanisms |
| "An fd keeps the same physical resource forever" | Kernels reuse closed fd numbers | Prevent use-after-close / double-close |
| "`fork` copies all RAM immediately" | COW defers page copies | Performance depends on OS and workload |
| "`exec` spawns a new process with a new PID" | `exec` replaces the current process image | Distinguish `fork`/spawn from `exec` |
| "A zombie process is actively running CPU" | Mainly just an uncollected exit record | Parent/reaper collects termination status |
| "Containers have separate kernels like VMs" | Containers normally share the host kernel | VMs typically run separate guest kernels |
| "`seccomp` replaces file permissions" | Only filters syscalls per policy | Combine with permissions, sandboxes, and validation |
| "KPTI stops every side channel" | Mitigates specific risks in supported setups | Apply defense in depth |
| "Fewer syscalls always makes a program faster" | I/O, algorithms, caches, copies, latency still dominate | Profile and measure the actual workload |
| "Nonblocking means an API never errors" | Can return `EAGAIN` / partial results | Use readiness, timeouts, and state machines |
| "`await` is an OS syscall" | `await` is a language/runtime construct | Runtime uses OS mechanisms underneath |
| "A clean trace proves the program is right" | Traces observe behavior, not business specs | Specify invariants and write tests |

## 25. Self-Practice Exercises and Solutions

### Exercise 1 — Classify Operations

Consider these activities:

~~~text
A. Adding two integers in an existing array.
B. Calling a library function to compute sin(x).
C. Opening a file by path.
D. Sending data over a TCP socket.
E. Reading one byte from a pre-filled Python buffer.
F. Calling wait for a child process.
~~~

Which activities necessarily involve a syscall on every single call?

**Solution guide:** C, D, and F typically require OS mechanisms on POSIX systems, yet a wrapper API does not guarantee **one source call maps to exactly one syscall**. A and B can run purely in user space. E can be satisfied directly from the buffer without a `read` syscall at that instant. Distinguish **needing OS support** from **actual user/kernel crossing counts**.

### Exercise 2 — Privilege Mode vs. Virtual Address

Two user-mode processes both hold a pointer equal to `0x1000`. Can you conclude both pointers refer to the exact same physical RAM location?

**Answer:** No. Virtual addresses are translated via each process's address space mappings. Identical numbers can map to different physical frames or be unmapped. Only intentional shared memory mappings allow pointing to the same physical bytes under permitted rights.

### Exercise 3 — Admin Identity vs. Kernel Mode

An application runs under an administrator account. Someone claims it can use a pointer to write directly into any kernel memory address. Is this right?

**Answer:** Wrong. Account rights used by OS policy do not put application code into kernel mode. The CPU/MMU and OS continue protecting supervisor-only pages. Privileged operations must still pass through designed and permission-checked interfaces.

### Exercise 4 — Distinguish Three Kernel Entry Paths

Classify:
1. A process calls `read`.
2. A network controller signals an incoming packet.
3. A load targets a valid virtual address whose page is not yet in RAM.

**Answer:** (1) syscall, a voluntary request. (2) hardware interrupt / asynchronous event notification per architecture. (3) page fault, an exception synchronous with the memory access instruction. Fault (3) can be resolved via demand paging and resumed, rather than necessarily being a program error.

### Exercise 5 — Does Every Syscall Switch Processes?

Thread T invokes a fast syscall and gets a result back with no other thread scheduled in between. Did a process context switch necessarily happen?

**Answer:** No. Only a **user→kernel→user privilege transition** within the same thread may have occurred. A context switch happens when the scheduler switches to another thread/process, such as upon blocking or preemption. Never equate the two events.

### Exercise 6 — What Is a File Descriptor?

A process opens file A getting `fd=3`, closes `fd=3`, then opens file B and also gets `fd=3`. Is using the old `fd=3` after closing A safe?

**Answer:** No. Descriptor numbers can be reassigned by the OS. After `close`, stale code loses authority over A; if `3` was reassigned to B, stale operations corrupt or read B instead. Enforce strict ownership and invalidation to prevent use-after-close/double-close.

### Exercise 7 — Two Descriptors for the Same File Path

A program calls `open` twice on the same path, getting `fd3` and `fd4`. Does reading from `fd3` automatically advance `fd4`'s file offset?

**Answer:** No. Two independent `open` calls normally create distinct **open-file descriptions** with independent offsets. In contrast, descriptors created via `dup` or inherited across `fork` can share an open-file description per OS rules. Always trace **how descriptors were created and shared**, not just the path.

### Exercise 8 — Partial Read

Calling `read(fd, buffer, 100)` returns `35`. How many bytes may be treated as newly received data?

**Answer:** Exactly **35 newly received bytes** (`buffer[0..34]`) per the successful `read` contract. Do not treat the remainder as newly read valid data. If the application requires 100 bytes, loop according to policy until complete, EOF, error, or deadline.

### Exercise 9 — EOF and Zero Count

An app calls `read(fd, buf, 0)` and receives `0`. The author concludes the file has reached EOF. Is that right?

**Answer:** No. `read` with `count=0` has special semantics and may return `0` without attempting to read bytes. Only on a positive-count read on an eligible fd does returning `0` signify EOF per contract. Always consider resource type and requested count.

### Exercise 10 — Partial Write

An application wants to write a 1000-byte buffer. The first `write` returns `600`. How many bytes and from what offset should the next `write` send?

**Answer:** **400 remaining bytes**, starting at offset `600` of the original buffer. Retrying all 1000 bytes risks duplicating the already accepted 600 bytes. For nonblocking fds, handle `EAGAIN`/readiness; for other failures or external side effects, enforce an explicit retry contract.

### Exercise 11 — TCP Byte Stream

A server calls `send` twice: 20 bytes first, then 30 bytes. The client calls `recv(100)` once. Is it guaranteed to receive 50 bytes?

**Answer:** No. TCP can return fewer bytes than requested; boundaries between two `send` calls are not preserved as message boundaries. Clients must implement **framing** and an appropriate read loop. One `recv` does not equal one peer `send`.

### Exercise 12 — Invalid Buffer

A program passes a pointer to a read-only page for the kernel to write `read` results into. How should the kernel behave?

**Answer:** Never write blindly into unpermitted memory. The kernel must enforce safe user-memory checks/access helpers and fail or handle appropriately per syscall/OS rules (often `EFAULT`). Never assume every edge case yields the identical error or guarantees zero partial effects.

### Exercise 13 — Demand Paging

A program maps a 1 GB region yet touches only the first 4 KB. Must the OS have already committed 1 GB of physical RAM when creating the mapping?

**Answer:** No. With demand paging/overcommit and appropriate conditions, physical pages can be allocated/faulted in upon access. However, commit rules, reservation, overcommit, and out-of-memory failures depend on OS, mapping type, and policy. **Reserved virtual address space** does not always equal **physical RAM used**.

### Exercise 14 — `mmap` and Syscalls

Someone claims that after `mmap` succeeds, the kernel plays no further role in file access. True or false?

**Answer:** False. Creating the mapping uses an OS call; subsequent loads/stores can raise page faults for demand paging or COW, and the kernel manages page cache, permissions, and syncs per contract. `mmap` lets code use the mapped region like memory, **without removing kernel involvement**.

### Exercise 15 — `fork` and Copy-on-Write

Two processes initially share some physical COW pages after `fork`. When the child writes to a shared page, what happens?

**Answer:** The system can allocate a private copy of that page for the child via copy-on-write and update mappings, keeping the parent's page contents unchanged. This defers copying rather than promising `fork` itself costs `O(1)` overall.

### Exercise 16 — `exec` and PID

A process completes `execve` successfully. Should you assume code after `execve` runs as after a normal function call and always creates a new process with a new PID?

**Answer:** No. A successful `exec` replaces the current process's program image; it does not return to the old code normally, nor does it spawn a child process like `fork`. PID rules and retained resources depend on OS rules, not just the new binary's name.

### Exercise 17 — Zombie Processes

A child exits while the parent has not yet called `wait`. Must that zombie still be consuming CPU and holding every handle?

**Answer:** No. A zombie retains an **exit record** waiting for parent/reaper collection; most execution resources have already been reclaimed. Parents normally reap children per OS conventions to avoid accumulating zombie entries.

### Exercise 18 — Containers and VMs

Two apps run respectively inside a typical container and inside a VM. Whose syscalls enter the host kernel directly under a shared-kernel model?

**Answer:** The app in a typical container targets the **host kernel**, governed by permissions, namespaces, and policies. The app in a VM targets its **guest kernel**'s syscall ABI, which interacts with hypervisor/host virtualization underneath. Never treat containers and VMs as the exact same isolation boundary.

### Exercise 19 — Tracing vs. Physical Read Counts

A syscall trace shows three `read` lines on one file. Is that enough evidence that the storage device executed three physical reads?

**Answer:** No. Data may be served from the page cache, coalesced, or fetched independently at the block layer. Syscall traces show **calls crossing the kernel boundary**, not a direct count of hardware disk operations.

### Exercise 20 — I/O Optimization

A program writes one million bytes one byte at a time via raw `write` syscalls. Switching to 4096-byte chunks, what is the theoretical minimum number of `write` syscalls (ignoring partial writes)?

**Answer:**

\[
\left\lceil\frac{1\,000\,000}{4096}\right\rceil
=245.
\]

Ideal syscall count drops from one million to 245, though wall-clock speed also depends on library buffering, device speed, latency, and partial writes. Never conclude the entire program automatically speeds up by exactly 1,000,000 / 245x.

### Exercise 21 — Not Every Error Is `EINTR`

A nonblocking socket `read` returns `EAGAIN`. Should you spin immediately in a tight loop retrying `read` until bytes arrive?

**Answer:** Usually no, because that creates CPU-wasting **busy-waiting**. Use a readiness/completion mechanism or event loop respecting deadlines. `EAGAIN` simply indicates the operation cannot advance right now, not newly arrived data.

### Exercise 22 — Business Authorization vs. File Permissions

A web server process can read every lesson file on disk, yet Student A only has rights to view their own course. If the kernel lets the server open Student B's file, may the endpoint return it to A?

**Answer:** No. The kernel checks **process permissions per OS policy**. The application must verify business authorization for identity A and resource B before serving data. OS permissions provide a lower defense layer, not business authorization.

### Exercise 23 — Timeouts and Remote Side Effects

A client sends an order-creation request over a socket and times out waiting for a reply. Can it conclude the order was never created?

**Answer:** No. The server may have processed and committed the order before the reply was lost. Closing the socket only drops the connection; you need request IDs/idempotency, transaction status checks, and clear retry/reconciliation policies.

### Exercise 24 — Synthesis

An application opens a file with `open`, maps it with `mmap`, reads a region, writes results to a socket, then closes. Describe where execution can enter the kernel and which operations can stay in user space.

**Solution guide:**

1. `open` and `mmap` typically ask the kernel to manage descriptors/mappings/permissions.
2. Reading from an already resident `mmap` region can run in user mode without new syscalls.
3. First access to an unmapped/non-resident page can trigger a **page fault**, an exception handled by the kernel.
4. Socket `send`/`write` can issue a syscall and trigger kernel network stack I/O.
5. `close` releases descriptors/handles per API contracts.
6. Meanwhile, the scheduler may perform context switches if threads block on I/O, though not every kernel entry forces a context switch.
7. If the app needs proof the remote peer **processed** the data, an application-layer acknowledgment protocol is required; syscall success alone is insufficient.

## 26. Summary

**User space** is the lower-privilege environment where applications run; **kernel space** is the privileged domain of the operating system kernel; a **system call** is the mechanism through which applications request kernel-controlled services. The CPU and MMU enforce privilege separation, while the kernel manages files, processes, memory, I/O, networking, and access controls.

Three vital distinctions:

1. **Privilege level differs from address space.** User/kernel modes are execution states; each process has its own virtual address space and page-level permissions.
2. **System calls differ from interrupts/exceptions.** A syscall is an application request, an interrupt is typically an asynchronous hardware notification, and an exception like a page fault ties synchronously to an executing instruction.
3. **Mode switches differ from context switches.** A syscall can enter and exit the kernel within the same thread; the scheduler switches threads only when scheduling conditions warrant it.

Calling a library API does not necessarily issue a direct syscall. Buffering, vDSO, event loops, and runtimes perform substantial work in user space or batch high-level calls into fewer kernel crossings. Conversely, ordinary user-memory accesses can raise page faults without an explicit syscall.

Across the syscall boundary, **fds, pointers, lengths, flags, and permissions** must follow strict contracts and an untrusted-input model. A `read` can return fewer bytes than requested; a `write` can succeed partially; TCP preserves no message boundaries; timeouts do not prove remote side effects never occurred; and closing a handle never replaces transaction commits or data durability.

Understanding the user/kernel boundary helps engineers **diagnose issues at the right layer**, design clean resource lifecycles, optimize I/O, and enforce safety. Whenever analyzing a system operation, ask: **"Where does the data live?", "What privilege level is this code running in?", "What mechanism delivers the request to the kernel?", "Who validates inputs and permissions?", "What did the syscall actually finish?", "Could partial results or errors occur?"**, and **"What evidence proves business-level success?"**

Those questions connect computer science fundamentals directly to how real software behaves across operating systems, networks, memory, and databases.
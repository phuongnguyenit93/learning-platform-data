# Privileged Instructions, System Calls, and Privilege-Level Transitions

An ordinary program running in user mode is not allowed to arbitrarily modify page tables, configure interrupt controllers, access arbitrary I/O ports, or execute CPU control instructions reserved for the operating system. If every program could do those things, a bug in one application could corrupt another process's memory or bring the entire machine out of control.

The CPU and operating system solve this problem through **privilege levels** together with memory and device protection mechanisms. Applications run with restricted privileges. When an application needs a service managed by the kernel, it performs a **system call**. The CPU transfers control to a pre-established kernel entry point, the kernel validates the request, performs the permitted operation, and returns the result to user mode.

A system call is a controlled boundary between a program and the kernel. It is not an ordinary function call: the CPU performs a privilege-level transition, saves part of the architectural machine state, and the kernel saves the remaining context, validates parameters, and manages resources. However, **a system call does not necessarily cause a context switch to another process**. Many system calls finish inside the kernel and return to the same calling thread; only when an operation must wait or the scheduler decides to switch the CPU does a context switch occur.

This lesson explains privilege levels on x86 and ARM, privileged instructions, syscall entry/return mechanisms, system call ABIs, the differences among syscalls, exceptions, and interrupts, as well as how the kernel protects data and resources. Linux examples illustrate the path of a system call and how to observe it with practical tools.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why CPUs need privilege levels and distinguish user mode from kernel mode.
2. Identify privilege levels on x86 (rings/CPL) and ARM (Exception Levels).
3. Distinguish privileged instructions from ordinary instructions and describe what happens when user mode executes a forbidden instruction.
4. Explain the roles of the MMU, page-table permissions, I/O protection, and CPU protection mechanisms.
5. Describe a system call as a validated service interface between an application and the kernel.
6. Distinguish a library function call from an actual system call.
7. Describe the steps of syscall entry, dispatch, kernel execution, and syscall return.
8. Read the key components of the syscall ABI on Linux x86-64 and AArch64.
9. Distinguish system calls, exceptions/faults, and hardware interrupts.
10. Explain why a user↔kernel transition does not imply a process switch.
11. Distinguish UID/GID, Linux capabilities, file permissions, seccomp, and access-control layers.
12. Explain the role of vDSO and why some APIs do not need a syscall on every call.
13. Use `strace` and Linux tools to observe system calls.
14. Identify common issues involving syscalls, user-space pointers, partial I/O, `errno`, and security.

## 1. Why Are Privilege Levels Needed?

### 1.1. Multiple programs share a single machine

A multitasking operating system may simultaneously run a browser, editor, database, network services, and many background processes. They share:

- The CPU and architectural registers.
- Physical RAM and address spaces.
- Storage devices.
- NICs and I/O devices.
- Timers and interrupt controllers.
- Kernel structures managing processes, files, and sockets.

If an application had full control over the hardware, it could overwrite page tables, disable interrupts, read another process's memory, or monopolize devices. The operating system would then be unable to isolate faults and allocate resources.

### 1.2. User mode and kernel mode

Systems typically divide execution into two conceptual domains:

- **User mode:** where application code runs with restricted privileges. Applications may only access memory regions and operations allowed by the CPU/OS.
- **Kernel mode:** where the kernel runs with higher administrative privileges to manage page tables, interrupts, the scheduler, drivers, filesystems, and system resources.

User mode and kernel mode are standard operating-system terms. The actual names and number of privilege levels depend on the CPU architecture.

~~~text
+--------------------------------------+
| User mode                            |
|                                      |
| Applications, libraries, runtime     |
| Access rights are restricted         |
+------------------+-------------------+
                   |
             System call
             Exception entry
                   |
                   v
+--------------------------------------+
| Kernel mode                          |
|                                      |
| System call handler, scheduler,      |
| memory manager, filesystem, drivers  |
| Administrative rights per OS policy  |
+------------------+-------------------+
                   |
             Return to user
                   |
                   v
             Resume application
~~~

### 1.3. Privilege is a property of execution

A process typically runs most of the time in user mode. When calling `read()`, `open()`, or `socket()`, execution enters the kernel to request a service. The kernel handles it with elevated privileges and returns to user mode.

Entering the kernel does not turn an application into a kernel-privileged program. The kernel executes its own code, verifies credentials and permissions on the resource, and only then decides whether to fulfill the request.

### 1.4. Hardware privileges and OS access permissions

The CPU provides mechanisms to distinguish execution privileges, protect memory, and restrict certain instructions. The operating system builds policies on top of those mechanisms, for example:

- Which process may read a file.
- Which user may bind to a specific network port.
- Which process may load modules or configure devices.
- Which thread may access another process's memory space.
- Which container is allowed to create network interfaces or mount filesystems.

The CPU provides the enforcement foundation; the kernel decides specific permissions based on credentials, namespaces, capabilities, ACLs, and other policies.

## 2. Privilege Levels on x86 and ARM

### 2.1. x86 privilege rings

The x86 architecture traditionally defines four privilege levels, called rings:

| Ring | General Privilege Level | Common Usage |
| --- | --- | --- |
| Ring 0 | Highest | Kernel |
| Ring 1 | Intermediate | Usually unused in common desktop/server OSes |
| Ring 2 | Intermediate | Usually unused in common desktop/server OSes |
| Ring 3 | Lowest | User-space applications |

The current privilege level on x86 is represented by the Current Privilege Level (CPL). Common operating systems typically use ring 0 for the kernel and ring 3 for applications. Rings 1 and 2 exist in the architecture but are rarely used to isolate kernel subsystems.

### 2.2. Segment privilege and CPL

In x86, privilege involves segment selectors, descriptor privilege level (DPL), requested privilege level (RPL), and CPL. The CPU uses these values in certain access checks.

In modern x86-64 mode, segmentation is simplified for ordinary code and data addressing, yet mechanisms such as privilege levels, segment selectors, the TSS, and the interrupt descriptor table still play roles in privilege transitions and exception handling.

Do not think of a ring as a process or a CPU core. A ring is the privilege level of the code executing on the CPU at that moment.

### 2.3. ARM Exception Levels

ARM A-profile uses Exception Levels (EL), not rings:

| Exception Level | Typical Role |
| --- | --- |
| EL0 | User-space applications |
| EL1 | Operating system kernel |
| EL2 | Hypervisor |
| EL3 | Secure monitor/firmware managing Secure world in TrustZone-enabled systems |

A device might not use every EL in the same way. For example, a system not running a hypervisor may leave EL2 unused during normal operation. EL3 is typically tied to firmware and managing transitions between Secure/Normal worlds on supported platforms.

### 2.4. Comparing x86 and ARM

| Aspect | x86-64 | ARM A-profile |
| --- | --- | --- |
| Privilege naming | Rings/CPL | Exception Levels |
| User application | Usually CPL 3 | EL0 |
| OS kernel | Usually CPL 0 | EL1 |
| Hypervisor | VMX root/non-root and related config; typically runs at high privilege | Typically EL2 |
| Secure monitor | Platform-specific mechanism | EL3 on supported systems |
| System call instruction | SYSCALL on Linux x86-64 | SVC on AArch64 |

Do not carry ring 0/3 concepts verbatim onto ARM. Each architecture has its own entry rules, status registers, and protection mechanisms.

### 2.5. Privilege level is not security identity

CPL 0 indicates code is running at high CPU privilege, yet not all user processes share the same permissions to files, sockets, or devices. Conversely, a process running at CPL 3 can still be allowed many OS operations if its credentials and policies permit them.

CPU privilege levels guard the kernel/user boundary; OS identity and access control determine which process can use each resource.

## 3. Privileged Instructions and Ordinary Instructions

### 3.1. Ordinary instructions

Arithmetic, logic, comparison, ordinary load/store, and control-branch instructions can be used by applications in user mode, provided memory and resource accesses obey permitted rights.

Examples:

- ADD, SUB, AND, OR, XOR.
- CMP and conditional branches.
- Load/store to user memory regions the process is allowed to access.
- Address calculation and data processing in registers.

A load instruction can still raise a page fault if the address is invalid or lacks access rights. The instruction is not forbidden by its name; access permission depends on the address and MMU state.

### 3.2. Privileged instructions

A **privileged instruction** is an instruction permitted only at an appropriate privilege level. Some examples on x86:

- Reading/writing certain control registers such as CR0, CR3, CR4.
- Configuring descriptor tables via LGDT/LIDT.
- HLT under appropriate privilege conditions.
- CLI/STI to alter interrupt-enable state where permitted.
- Certain I/O port operations IN/OUT depending on IOPL and the I/O permission bitmap.

On ARM, certain system register operations and controls over the MMU, translation tables, interrupt controller, or exception state are permitted only at the appropriate EL.

The exact list depends on architecture, CPU mode, and configuration. Not every instruction related to I/O has the same level of restriction.

### 3.3. What happens when user mode executes a forbidden instruction?

If an application executes an instruction requiring higher privilege than its current level, the CPU raises an exception or fault per architectural rules. On x86, many cases trigger a General Protection Fault (#GP); other cases may raise different exceptions. The kernel catches the exception, identifies the source, and typically terminates the process or delivers a signal such as SIGSEGV/SIGILL depending on cause and OS handling.

~~~text
User code
   │
   ▼
Executes instruction requiring higher privilege
   │
   ▼
CPU checks privilege
   │
   ├── Sufficient privilege ──> Instruction executes
   │
   └── Insufficient privilege
          │
          ▼
      CPU exception
          │
          ▼
      Kernel exception handler
          │
          ▼
      Report error / signal / terminate process
~~~

An application cannot elevate itself to kernel privilege by flipping a bit in a user-space variable. Privilege state is managed by the CPU and can only change through architecturally sanctioned transition mechanisms.

### 3.4. Example: why can't an application write CR3 itself?

CR3 on x86-64 holds information pointing to the active page-table root. If a user application could arbitrarily write CR3, it could switch to a different page table and access memory outside its allocated space. Therefore, writing CR3 requires kernel privilege.

An application wanting to map additional memory must ask the kernel through an API like `mmap()`. The kernel validates parameters, file permissions, and process limits before creating the appropriate mapping.

### 3.5. Why can't an application disable interrupts itself?

The kernel needs timer interrupts for scheduling, device interrupts for I/O handling, and other synchronization mechanisms. If a user application could disable interrupts across the CPU, it could prevent the scheduler and drivers from making progress.

Hence, modifying the interrupt flag is restricted by privilege and IOPL per the architecture. Applications should synchronize data using mutexes, condition variables, futexes, or OS-provided primitives rather than directly interfering with interrupt state.

## 4. Memory and Device Protection Mechanisms

### 4.1. MMU and page-table permissions

The Memory Management Unit (MMU) translates virtual addresses to physical addresses and checks access permissions. A page table can specify:

- Whether the page is present/valid.
- Whether the page is read/write or read-only.
- Whether the page is executable.
- Whether the page belongs to user or supervisor/kernel.
- Cache attributes and other permissions depending on architecture.

On x86, the User/Supervisor bit in a page-table entry separates user and supervisor accesses. On ARM, page-table descriptors contain access permission and execute-never fields appropriate to the architecture.

### 4.2. Kernel memory is not freely readable by user space

The kernel has its own address space and may have part of its kernel mappings present inside a process's page table. Even though those mappings exist, page-table permissions prevent CPL 3/EL0 code from accessing supervisor-only pages.

Some systems use Kernel Page-Table Isolation (KPTI) to reduce kernel mappings in the page table while running in user mode, as a mitigation against certain hardware side channels. This is an OS/CPU implementation and configuration choice, not a rule used by every system.

### 4.3. SMEP, SMAP, and similar mechanisms

Some CPUs provide enhanced protection mechanisms:

- **SMEP (Supervisor Mode Execution Prevention):** on x86, prevents the kernel from executing code located in pages marked as user.
- **SMAP (Supervisor Mode Access Prevention):** on x86, restricts supervisor mode from accessing data on user pages unless the kernel explicitly enables controlled access.
- **PXN/PAN on ARM:** execute-never or user-access restriction mechanisms from privileged mode, depending on CPU features and configuration.

These mechanisms mitigate classes of bugs when the kernel handles user-supplied pointers or data. They do not replace parameter validation and secure design.

### 4.4. I/O protection

Applications normally cannot directly control arbitrary I/O ports or device registers. Kernel drivers manage devices, check permissions, and expose interfaces such as file descriptors, `ioctl`, or dedicated subsystems.

On x86, I/O port access can be controlled by IOPL and the I/O permission bitmap in the TSS. DMA must also be controlled; an IOMMU can restrict which RAM regions a device is allowed to access.

### 4.5. Why are multiple protection layers needed?

Privilege levels prevent user code from performing sensitive CPU operations. The MMU restricts memory regions. Drivers and kernel APIs manage devices. Access control determines which user may use a resource. These layers complement each other; no single layer suffices to protect the entire system.

## 5. What Is a System Call?

### 5.1. Definition

A **system call** is the interface a process uses to request a service managed by the operating system kernel. Examples:

- `openat()`: open or create a file.
- `read()`/`write()`: read from and write to a file descriptor.
- `mmap()`: create a memory mapping.
- `socket()`, `connect()`, `accept()`: network operations.
- `clone()`/`fork()`: create a process or thread per Linux semantics.
- `execve()`: replace the running program image.
- `wait4()`: wait for a child process.
- `ioctl()`: request a control operation on a device or kernel object.

System calls define an ABI between user space and the kernel. An application does not call internal kernel functions directly; it passes a syscall number and arguments according to architectural conventions.

### 5.2. System calls differ from ordinary function calls

An ordinary function call usually changes control flow within the same privilege domain. The CPU performs call/return, passes arguments per the calling convention, and remains in the same user mode.

A system call passes through an entry gate configured by the CPU and kernel. It transitions to kernel privilege, uses the kernel stack, and runs a higher-privilege handler. Once finished, the kernel returns to user mode.

| Criterion | Function call | System call |
| --- | --- | --- |
| Call target | Function within the same program/library | Kernel service |
| Privilege level | Usually unchanged | Transitions user → kernel → user |
| Mechanism | CALL/branch and return | SYSCALL/SVC or architectural mechanism |
| Permission check | Per program logic | Kernel verifies permissions and parameters |
| Cost | Usually low | Higher due to entry/exit and kernel handling |
| Examples | `strlen()`, `parse_header()` | `read()`, `openat()`, `mmap()` |

### 5.3. Library functions are not always syscalls

A library function may:

- Compute entirely in user space.
- Invoke one or more system calls.
- Batch multiple operations before making a syscall.
- Use vDSO to read kernel-provided data without entering the kernel each time.
- Use an internal cache to avoid syscalls.

Examples:

- `printf()` usually formats data in user space and may write via `write()` when flushing its buffer.
- `malloc()` can allocate from an existing heap; only when more memory is needed might the allocator use `brk()` or `mmap()`.
- `strlen()` only reads a string and computes its length, needing no syscall.
- `clock_gettime()` on Linux can be served by vDSO for supported clocks; otherwise the wrapper falls back to a syscall.

### 5.4. APIs, wrappers, and syscall numbers

Applications typically call standard C/POSIX APIs or runtime APIs. Wrappers in libc translate the call into a syscall per the ABI, handle error-return conventions, and may support cancellation or restarts.

Syscall numbers are architecture/OS-specific ABI details. Never hardcode syscall numbers in portable applications. Use standard wrappers like `read()`, `write()`, `openat()`, or `SYS_*` macros with `syscall()` when a specific Linux syscall is genuinely required.

## 6. Path of a System Call

### 6.1. General steps

A typical system call proceeds as follows:

1. The application calls a wrapper in libc.
2. The wrapper prepares the syscall number and arguments per the ABI.
3. The CPU executes a privilege-transition instruction such as SYSCALL or SVC.
4. The CPU jumps to the configured kernel entry point and saves required state per the architecture.
5. Kernel entry code sets up the kernel stack/context and saves additional registers.
6. The kernel identifies the syscall number and dispatches to the corresponding handler.
7. The handler validates parameters, access rights, and user-space data.
8. The kernel executes the operation in the appropriate subsystem.
9. The kernel prepares the return value and restores user state.
10. The CPU returns to user mode; the wrapper returns the result to the application.

~~~text
User application
      │
      ▼
libc wrapper
      │ syscall number + arguments
      ▼
SYSCALL / SVC instruction
      │
      ▼
CPU privilege transition
      │
      ▼
Kernel entry code
      │ save registers, switch to kernel stack
      ▼
System call dispatcher
      │
      ▼
Kernel handler
      │ validate, check permissions, perform operation
      ▼
Prepare return value
      │ restore user context
      ▼
SYSRET / ERET or architecture-specific return
      │
      ▼
libc wrapper → application
~~~

This is a conceptual model. Register saving, stack switching, entry trampolines, and return paths differ across x86-64, AArch64, and kernel versions.

### 6.2. Why must there be fixed entry points?

If user code were allowed to jump directly to any kernel address, it could invoke code with invalid CPU state or parameters. The syscall mechanism permits entry only at kernel-configured entry points. The kernel establishes safe state itself before dispatching the request.

### 6.3. Kernel parameter validation

The kernel does not trust user-supplied data. A syscall may need to verify:

- Whether the file descriptor is valid and of the right type.
- Whether the user has permission to access the object.
- Whether the buffer size exceeds limits.
- Whether an offset overflows or is invalid.
- Whether the user address is readable/writable.
- Whether flags and enums are within supported values.
- Whether an object is concurrently modified during validation.

Validation is not just to catch programmer mistakes; it is a security boundary between untrusted processes and the kernel.

### 6.4. Copying data between user and kernel

The kernel normally does not dereference user pointers directly like ordinary kernel pointers. It uses controlled user-memory access mechanisms, such as `copy_from_user()` and `copy_to_user()` in Linux.

Example `read()`:

- The application supplies a user buffer address and byte count to read.
- The kernel reads data from a file/socket into a kernel buffer or page cache.
- The kernel copies data into the user buffer through a safe mechanism.
- If the user address is invalid or inaccessible, the syscall can return an error.

Not every syscall copies all data. Some APIs use mappings, shared memory, or zero-copy mechanisms, yet still must establish safe memory permissions and lifetimes.

### 6.5. Kernel stack and CPU state

Kernel code needs its own stack for local variables, return addresses, and processing data. Upon entering the kernel, the architecture and entry code must ensure the kernel uses an appropriate stack instead of arbitrarily continuing to write to the user stack.

On some x86-64 entry paths, the SYSCALL instruction does not automatically switch RSP to the kernel stack. Linux entry assembly performs the stack switch and saves additional state. This illustrates why details of a single instruction cannot be extrapolated to the entire syscall path.

## 7. Syscall Entry on Linux x86-64

### 7.1. The SYSCALL instruction

Linux x86-64 normally uses the SYSCALL instruction for system calls from user mode. The CPU uses Model-Specific Registers (MSRs) configured by the kernel to determine the entry point and related selectors.

At a high level, SYSCALL:

- Saves the user's next instruction address into RCX.
- Saves RFLAGS into R11.
- Loads the kernel instruction pointer from MSR IA32_LSTAR.
- Sets CS/SS from values configured in IA32_STAR.
- Changes privilege level to kernel.
- Applies the status-flag mask per IA32_FMASK.

SYSCALL does not automatically save all general-purpose registers and does not automatically switch RSP to the kernel stack. Kernel entry code handles the remaining steps.

### 7.2. Linux x86-64 syscall ABI registers

Linux x86-64 uses the following common convention:

| Role | Register |
| --- | --- |
| Syscall number | RAX |
| Argument 1 | RDI |
| Argument 2 | RSI |
| Argument 3 | RDX |
| Argument 4 | R10 |
| Argument 5 | R8 |
| Argument 6 | R9 |
| Return value | RAX |
| Clobbered by SYSCALL for return path | RCX, R11 |

Note: The System V AMD64 function calling convention for ordinary functions uses RCX for the fourth argument, whereas the syscall ABI uses R10 because SYSCALL uses RCX to hold the return address. These are two distinct ABIs.

### 7.3. Returning via SYSRET

After the handler finishes, the kernel prepares the user instruction pointer and flags and may use SYSRET/SYSRETQ to return to user mode. Certain states or conditions unsuitable for SYSRET can cause the kernel to take another return path such as IRETQ. The kernel must validate addresses and state before returning to user mode to avoid privilege-escalation vulnerabilities.

### 7.4. Syscall ABI example

Suppose Linux x86-64 needs to invoke `write(fd, buffer, length)`:

| Component | Value |
| --- | --- |
| RAX | Syscall number of `write` per Linux x86-64 ABI |
| RDI | file descriptor |
| RSI | user buffer address |
| RDX | requested byte count |
| RAX after return | bytes written or negative error code in raw ABI |

Do not hardcode a syscall number as a portable example; numbers depend on architecture and ABI. The libc wrapper selects the right number for the running platform.

### 7.5. Raw syscall error convention

In the raw Linux syscall ABI, negative values in the range -1 to -4095 denote `-errno` error codes. The libc wrapper translates this into a return value of -1 and sets the thread's `errno` variable.

When using POSIX functions like `read()` or `write()`, applications typically check:

~~~c
ssize_t n = read(fd, buffer, size);
if (n == -1) {
    perror("read");
}
~~~

If using raw assembly, do not apply libc wrapper rules mechanically; interpret negative values according to the ABI.

## 8. Syscall Entry on Linux AArch64

### 8.1. The SVC instruction

On AArch64, user-space applications typically execute the SVC instruction to trigger a synchronous exception into a higher Exception Level, usually EL1 for the kernel.

The CPU saves exception info into the corresponding state registers of the target EL, including the return address and processor state, and transfers control to EL1's vector table. Kernel entry code saves additional registers and dispatches the system call.

### 8.2. Linux AArch64 syscall ABI

| Role | Register |
| --- | --- |
| Syscall number | X8 |
| Arguments 1 to 6 | X0 to X5 |
| Return value | X0 |
| Exception instruction | SVC #0 |

Other details such as scratch registers, exception state, and stack are defined by the AArch64 ABI and kernel entry code. Do not apply the x86-64 register table to AArch64.

### 8.3. Returning from exception

The kernel prepares the return state for EL0 and uses ARM's exception-return mechanism, typically via the ERET instruction. The CPU restores state and execution address according to the prepared exception registers.

### 8.4. Comparing syscall entry on two architectures

| Aspect | Linux x86-64 | Linux AArch64 |
| --- | --- | --- |
| User privilege | CPL 3 | EL0 |
| Kernel privilege | CPL 0 | EL1 |
| Entry instruction | SYSCALL | SVC #0 |
| Syscall number | RAX | X8 |
| Arguments | RDI, RSI, RDX, R10, R8, R9 | X0-X5 |
| Return value | RAX | X0 |
| Common return instruction | SYSRETQ, possibly IRETQ | ERET |

The common pattern is that user code enters a controlled kernel entry point, the kernel validates the request, and returns. Registers and state details are architecture-specific ABIs.

## 9. System Calls, Exceptions, and Interrupts

### 9.1. Exceptions

An exception is a synchronous event generated by an executing instruction or a condition tied to an instruction. Examples:

- Page fault when accessing an unmapped page or violating permissions.
- Divide error on invalid division.
- Invalid opcode when the CPU encounters an illegal instruction.
- System call instruction requesting control transfer to the kernel.

Exceptions are usually handled immediately at the point associated with the running instruction stream.

### 9.2. Hardware interrupts

A hardware interrupt is usually an asynchronous event relative to the current instruction stream, coming from a device or timer. Examples:

- A NIC signaling a received packet.
- A storage controller signaling I/O completion.
- A timer interrupt prompting the kernel to update time or schedule.
- A device signaling a hardware event.

The CPU saves necessary state and vectors to the interrupt handler. The kernel handles the event and resumes the appropriate execution flow.

### 9.3. System calls are intentional synchronous requests

A system call is deliberately invoked by the program through the ABI. On AArch64, SVC creates a synchronous exception to the kernel's exception level. On x86-64, SYSCALL uses a dedicated syscall entry mechanism rather than a hardware interrupt and does not go through the IDT like INT. Both deliver control to a kernel-configured entry point.

Architecture manuals may use the term "trap" for certain synchronous exceptions or software-generated events. Exact terminology depends on the ISA and operating system.

### 9.4. Comparison table

| Event Type | Source | Examples | Relation to Running Instruction |
| --- | --- | --- | --- |
| System call | Deliberate program request | `read()`, `write()`, `mmap()` | Synchronous; SVC is a synchronous exception, SYSCALL has a dedicated entry mechanism |
| Fault/exception | Condition during execution | Page fault, invalid opcode | Synchronous with the causing instruction |
| Hardware interrupt | Device/timer | NIC, timer, storage completion | Usually asynchronous |
| Software interrupt/trap | Instruction or software mechanism | `int` instruction on some architectures | Synchronous with the instruction |

### 9.5. Why distinguish them?

Confusing system calls with hardware interrupts leads to misunderstanding why execution entered the kernel. A system call is a service request from an application; an interrupt is a hardware event notification; a fault is an issue or condition occurring during execution. All three may go through entry/handler mechanisms, yet use different vectors, state, and recovery paths.

## 10. Privilege Transition Does Not Mean Context Switch

### 10.1. Privilege transition

A privilege transition is when the CPU switches from one privilege level to another, such as user → kernel on a syscall and kernel → user on return.

### 10.2. Context switch

A context switch is when the scheduler suspends one task/thread and switches the CPU to another task/thread. The kernel must save the current task's state and restore the next task's state per architectural rules.

### 10.3. A syscall might not context switch

For example, `getpid()` or a `read()` whose data is already available can enter the kernel, finish processing, and return to the same task. There is a privilege transition without necessarily a context switch.

A `read()` on a socket without data ready may block. The kernel puts the task into a waiting state and the scheduler picks another task to run. When data arrives and the task is woken up, the scheduler can eventually run the original task again. That case involves a context switch.

~~~text
Case A: fast syscall
User task A
   │ syscall
   ▼
Kernel handler
   │ return
   ▼
User task A continues

Case B: blocking syscall
User task A
   │ read() data not ready
   ▼
Kernel puts A on wait queue
   │
   ▼
Scheduler runs task B
   │ data arrives, A is woken
   ▼
Scheduler selects A at an appropriate time
   │
   ▼
Kernel finishes read and returns
   │
   ▼
User task A continues
~~~

### 10.4. Why does distinguishing them matter?

A privilege transition incurs entry/exit and kernel-handling overhead. A context switch adds scheduler overhead, saving/restoring state, and cache/TLB impacts. The two costs are related but not identical.

When optimizing applications, reducing syscall counts can lower overhead; reducing context switches may require reducing blocking, lock contention, or increasing batching. You cannot assume every syscall switches the CPU to a different process.

## 11. Resource Access Control in the Kernel

### 11.1. The kernel checks credentials

When a process opens a file, binds a socket, or requests a privileged operation, the kernel checks identity and access rights under active policies. This information can include:

- Real UID/GID.
- Effective UID/GID.
- Supplementary groups.
- File mode bits and ACLs.
- Linux capabilities.
- Namespaces and LSM policies.
- Mount, network, and user namespace states.

Specific field names and rules depend on the OS; the examples above focus on Linux.

### 11.2. UID 0 and root

On traditional Linux, effective UID 0 normally carries broad privileges. Yet root does not always bypass every boundary:

- A user namespace can map UID 0 inside the namespace to an unprivileged UID on the host.
- Linux capabilities split administrative privileges into distinct capabilities.
- Seccomp and LSMs can still restrict syscalls or actions.
- Container root is not automatically equivalent to host root.

Never treat UID 0 as proof that every operation is permitted across all namespaces and policies.

### 11.3. Linux capabilities

Capabilities break traditional administrative privileges into smaller groups, for example:

- CAP_NET_BIND_SERVICE: bind to privileged Internet ports per Linux policy.
- CAP_NET_ADMIN: certain network administration operations.
- CAP_SYS_ADMIN: a very broad capability covering many administrative operations; generally requires extra caution.
- CAP_SYS_PTRACE: certain controlled tracing/ptrace operations.

Capabilities have multiple sets and inheritance rules; these examples merely illustrate the principle of least privilege. Granting a capability can substantially expand a process's abilities.

### 11.4. Seccomp

Seccomp on Linux can restrict which system calls a process is allowed to make, commonly via a BPF filter. Policies can allow, deny, return errors, send signals, or take other actions based on supported syscalls and arguments.

Seccomp helps shrink the attack surface of services and containers. However, filters must match the application's actual syscalls; blocking the wrong syscall can prevent a program from starting or cause runtime failures.

### 11.5. Namespaces and LSMs

- **Namespaces:** isolate views of resources such as PID, mount, network, IPC, user, and cgroup.
- **Linux Security Modules (LSM):** provide security policy hooks such as SELinux or AppArmor.
- **File permissions/ACLs:** control access rights to file objects.
- **Cgroups:** limit and account for resources like CPU, memory, and I/O.

These mechanisms complement CPU privilege levels. A syscall entering the kernel is only a request; permission to perform it must still be verified.

## 12. User Pointers and Security Boundaries

### 12.1. Never trust user-supplied pointers

System calls often take buffer addresses sent by applications. The kernel must not assume those addresses are valid or their contents remain unchanged.

For instance, `read(fd, user_buffer, count)` must verify writability to `user_buffer` before copying data. A pointer could:

- Be non-canonical or outside the user address range.
- Point to an unmapped page.
- Point to a read-only page when the kernel needs to write.
- Have its mapping or contents modified concurrently by another thread.
- Have a `count` causing overflow during size calculation.

### 12.2. copy_from_user and copy_to_user

Linux provides helpers like `copy_from_user()` and `copy_to_user()` so the kernel accesses user memory in a controlled manner. They can detect access faults and report the number of uncopied bytes.

Kernel code must check the return value rather than assuming the copy succeeded completely. Directly dereferencing a user pointer as an ordinary kernel pointer can cause faults or create vulnerabilities.

### 12.3. Size checks and integer overflow

If a syscall receives `count`, `length`, or an element count, the kernel must verify that calculations like `count × element_size` do not overflow. Otherwise, a large size can wrap to a small value, leading to under-allocation followed by buffer overflow.

### 12.4. TOCTOU and concurrently changing data

Time-of-check to time-of-use (TOCTOU) occurs when data is checked at one moment and changed before use. With user memory, another thread can alter contents or mappings while the kernel is processing.

Kernel design must copy or snapshot required data, lock appropriate objects, and re-verify critical conditions. Never validate a pointer and then assume the contents at that address will stay unchanged.

## 13. vDSO and Syscall-Bypass Paths

### 13.1. What is vDSO?

The Linux Virtual Dynamic Shared Object (vDSO) is a code region provided by the kernel and mapped into a process's user address space. Certain functions such as `clock_gettime()` can read time data updated by the kernel via the vDSO, avoiding a kernel transition in supported cases.

The vDSO still executes in user mode. It does not grant applications kernel privileges and does not allow applications to arbitrarily access kernel data.

### 13.2. When can vDSO be used?

Whether vDSO is used depends on:

- CPU architecture.
- Kernel and ABI version.
- Clock ID or API called.
- System conditions and how the kernel exposes the data.
- Libc wrapper and runtime.

If the vDSO does not support that call path, the wrapper can fall back to a system call.

### 13.3. Not every libc API is a syscall

An application calling `clock_gettime()` may show no syscall in `strace` because the call is served by vDSO. Conversely, a library function like `printf()` may trigger `write()` when its buffer flushes.

When counting syscalls, understand wrappers and vDSO so you do not draw false conclusions from observed syscall counts.

## 14. C Examples: Observing System Calls

### 14.1. Calling a syscall through libc

On Linux, `syscall()` in libc allows invoking a specific syscall by the number defined in architecture headers. The following example fetches the Linux thread ID:

~~~c
#define _GNU_SOURCE
#include <stdio.h>
#include <unistd.h>
#include <sys/syscall.h>

int main(void) {
    long tid = syscall(SYS_gettid);

    if (tid == -1) {
        perror("syscall(SYS_gettid)");
        return 1;
    }

    printf("Linux thread id: %ld\n", tid);
    return 0;
}
~~~

`syscall()` is a libc wrapper, not a portable POSIX C call. `SYS_gettid` and syscall numbers are Linux/architecture-specific. In ordinary applications, prefer standard APIs when available.

### 14.2. Observing with strace

You can trace a program's system calls:

~~~sh
strace -f -e trace=openat,read,write,close ./program
~~~

`strace` displays syscalls, arguments, return values, and errors. Depending on architecture, kernel, and vDSO, some APIs may not appear because they do not go through a syscall.

### 14.3. Wrapper and syscall example

~~~c
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

int main(void) {
    int fd = openat(AT_FDCWD, "sample.txt", O_RDONLY);
    if (fd < 0) {
        perror("openat");
        return 1;
    }

    char buffer[128];
    ssize_t n = read(fd, buffer, sizeof(buffer));

    if (n < 0) {
        perror("read");
        close(fd);
        return 1;
    }

    if (n > 0 && write(STDOUT_FILENO, buffer, (size_t)n) < 0) {
        perror("write");
        close(fd);
        return 1;
    }

    if (close(fd) != 0) {
        perror("close");
        return 1;
    }

    return 0;
}
~~~

The APIs `openat()`, `read()`, `write()`, and `close()` are user-space wrappers leading to the corresponding Linux syscalls. A `write` may write fewer bytes than requested; this compact example checks for negative errors, whereas real applications must ensure full writes with a write-all loop.

### 14.4. Illustrating raw SYSCALL on x86-64

The following snippet is specific to Linux x86-64 and uses the `getpid` syscall number 39 under that architecture's ABI:

~~~c
static long raw_getpid_x86_64(void) {
    long result = 39;

    __asm__ volatile (
        "syscall"
        : "+a" (result)
        :
        : "rcx", "r11", "memory"
    );

    return result;
}
~~~

This is an ABI illustration, not a recommended default calling method. Inline assembly depends on compiler, architecture, and syscall ABI; it bypasses libc conveniences like `errno` normalization, cancellation, and portability. If a syscall takes arguments, they must be placed in the right registers with complete clobber declarations.

## 15. System Call Cost and Optimization

### 15.1. Cost components

A syscall can spend time on:

- Privilege transition and entry/exit.
- Saving/restoring registers.
- Validating parameters and permissions.
- Copying data between user and kernel.
- Looking up file descriptors or objects.
- Locking, scheduling, and I/O handling.
- Context switching if the task blocks or is preempted.

Costs vary dramatically by syscall type. A simple `getpid()` differs from a `read()` from storage or a complex `ioctl`.

### 15.2. Batching

Instead of calling `write()` for each small record, an application can group multiple records and write in batches. Vectored I/O APIs such as `readv()`/`writev()` allow multiple buffers in a single syscall. `sendmmsg()`/`recvmmsg()` can batch multiple datagrams in one call on Linux.

Batching reduces kernel entries but can increase latency if the application waits to accumulate enough data. Choose batch sizes according to SLAs and workloads.

### 15.3. Shared memory and memory mapping

If two processes need to exchange large volumes of data, shared memory can reduce copying across syscalls per message. However, setting up mappings, synchronization, access permissions, and memory lifetimes still requires kernel APIs and careful design.

### 15.4. io_uring and asynchronous I/O

Linux `io_uring` provides an asynchronous I/O interface based on submission/completion rings. It can reduce syscall overhead or allow submitting multiple requests together depending on mode and operations. Not every operation completely avoids entering the kernel; the kernel still validates, manages resources, and completes I/O.

### 15.5. Measure before optimizing

Do not optimize by replacing every syscall with inline assembly. First measure syscall counts, latency, CPU usage, context switches, blocking, and copy overhead. Bottlenecks may lie in storage, network, lock contention, or application algorithms rather than syscall entry.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| User mode can change CPL by writing a variable | Privilege state is managed by the CPU; transitions require architecturally permitted mechanisms |
| Every syscall switches to another process | A syscall enters the kernel and can return to the same task; context switches occur only when the scheduler switches tasks |
| A system call is a hardware interrupt | A syscall is an intentional synchronous request; hardware interrupts usually arrive asynchronously from devices/timers |
| Every libc function is a syscall | Functions can run in user space, call syscalls, use caches, or use vDSO |
| `printf()` is a syscall | `printf()` is a library function; when flushing it may call `write()` |
| `malloc()` always calls `mmap()` | The allocator can reuse existing heap/caches; only requesting more memory may enter the kernel |
| `O_DIRECT` or `mmap` bypasses the kernel completely | They change the data path; mapping management and permissions remain controlled by the kernel |
| Rings 1/2 are widely used for kernel subsystems | Common OSes typically use ring 0 and ring 3 |
| ARM uses ring 0/3 like x86 | ARM A-profile uses Exception Levels such as EL0/EL1/EL2/EL3 |
| The kernel can trust user-supplied pointers | The kernel must validate and access user memory via safe mechanisms |
| UID 0 always bypasses every policy | Namespaces, capabilities, seccomp, and LSMs can further restrict it |
| vDSO is a faster syscall | vDSO is user-space code using kernel-provided data, potentially avoiding a syscall |
| SYSCALL switches to the kernel stack automatically | On x86-64, kernel entry code handles the stack switch; the instruction does not alter RSP |
| Increasing syscall count is always the bottleneck | You must measure; I/O, locking, copying, and algorithms may dominate |

## 17. Self-Check Exercises

### Exercise 1: Why are privilege levels needed?

If a user program could write CR3 on x86, what risk could arise?

**Hint:** It could alter the page-table root and attempt to access mappings outside its granted scope; the CPU restricts this operation to the appropriate privilege level.

### Exercise 2: Rings and Exception Levels

Which ring do Linux x86-64 applications usually run in? Which ring does the kernel usually run in? On AArch64, what is the corresponding EL pair?

**Hint:** x86-64 user is usually CPL 3, kernel CPL 0; AArch64 user is EL0, kernel EL1.

### Exercise 3: Privileged instructions

A user program tries to execute an instruction that modifies a control register. What does the CPU normally do?

**Hint:** The CPU raises an exception/fault per the architecture; the kernel handles it and typically reports an error or terminates the process.

### Exercise 4: Function call or syscall?

How do `strlen()` and `read()` differ in terms of privilege transition?

**Hint:** `strlen()` normally runs entirely in user space; `read()` requests a kernel service and goes through syscall entry.

### Exercise 5: x86-64 syscall ABI

On Linux x86-64, which registers hold the syscall number and the fourth argument?

**Hint:** The syscall number is in RAX; the fourth argument is in R10, because SYSCALL uses RCX to save the return address.

### Exercise 6: AArch64 syscalls

On Linux AArch64, where is the syscall number placed and what is the entry instruction?

**Hint:** The syscall number is in X8; the application uses `SVC #0` to request the kernel.

### Exercise 7: Syscall and context switch

A `getpid()` enters the kernel and returns immediately to the same thread. Is there a privilege transition? Is a context switch mandatory?

**Hint:** There is a user→kernel→user transition; a task switch is not mandatory.

### Exercise 8: Exception or interrupt?

How do a page fault from loading an unmapped address and an interrupt from a NIC signaling an arriving packet differ?

**Hint:** A page fault is a synchronous exception tied to an instruction; a NIC interrupt is usually asynchronous to the running instruction stream.

### Exercise 9: User pointers

Why cannot the kernel trust a pointer and length passed by an application?

**Hint:** The pointer may be invalid, lack permissions, change concurrently, or the length may overflow; the kernel must validate and copy safely.

### Exercise 10: vDSO and strace

A program calls `clock_gettime()` repeatedly yet `strace` does not show corresponding `clock_gettime` syscalls. What is a plausible explanation?

**Hint:** The wrapper may use the vDSO to read time data in user mode without entering the kernel via a syscall on each call.

## 18. Core Terminology

| Term | Meaning |
| --- | --- |
| **Privilege level** | Execution privilege tier used by the CPU to restrict operations |
| **User mode** | Execution mode for applications with limited privileges |
| **Kernel mode** | Privileged execution mode of the kernel |
| **Ring / CPL** | How x86 represents the current privilege level |
| **Exception Level (EL)** | Privilege levels in ARM A-profile |
| **Privileged instruction** | Instruction executable only at an appropriate privilege level |
| **MMU** | Hardware that translates addresses and checks memory access rights |
| **Page-table permission** | Read/write/execute/user-supervisor permissions of a mapping |
| **SMEP** | x86 mechanism preventing supervisor execution of user pages |
| **SMAP** | x86 mechanism restricting supervisor access to user-page data |
| **System call** | Interface for requesting services from the kernel |
| **Syscall ABI** | Convention for syscall numbers, argument registers, and return values |
| **Syscall number** | Numeric identifier of a system call in the ABI |
| **Syscall entry** | Path by which the CPU/kernel transitions from user space to handler |
| **Syscall return** | Path by which the kernel restores state and returns to user space |
| **SYSCALL/SYSRET** | Common entry/return instruction pair on x86-64 |
| **SVC/ERET** | Common exception entry/return instructions on AArch64 |
| **Exception** | Synchronous event tied to an instruction or execution state |
| **Hardware interrupt** | Asynchronous event from a device or timer |
| **Context switch** | Scheduler switching the CPU from one task to another |
| **Kernel stack** | Kernel stack used when handling a task or exception |
| **`copy_from_user`/`copy_to_user`** | Helpers for transferring data between kernel and user memory |
| **Credentials** | Identity/permission attributes of a task such as UID/GID |
| **Linux capabilities** | Administrative privilege units finer-grained than traditional root |
| **Seccomp** | System call filtering mechanism on Linux |
| **Namespace** | Mechanism isolating a process's view of resources |
| **LSM** | Security control framework in Linux |
| **vDSO** | Kernel-provided user-space code region supporting certain APIs without syscalls |
| **strace** | Tool for tracing system calls and signals of a process |
| **IOPL** | I/O privilege level on x86 affecting permission for certain I/O/interrupt instructions |

The CPU uses privilege levels to protect sensitive operations; applications request kernel services via system calls with controlled ABIs and entry points. The kernel checks parameters, pointers, and permissions before operating on files, memory, devices, or networks. **Distinguish privilege transitions from context switches, syscalls from interrupts, and library APIs from actual syscalls**; these three distinctions help you read traces, understand execution cost, and design safer programs.

# Interrupts, Exceptions, and Synchronous Traps: Sources and Handling

A CPU does not merely execute instructions in a program sequentially. While a program is running, a device may finish an I/O operation, a timer may signal that an interval has elapsed, or another CPU core may ask the current core to coordinate. An instruction itself can also cause an error such as division by zero, accessing an unmapped memory page, or executing an illegal operation. The CPU needs a mechanism to transfer control to event-handling code while saving enough state for the system to resume or terminate the program cleanly.

That mechanism is organized around interrupts, exceptions, and synchronous entry points intentionally triggered by instructions, commonly called traps. They connect the instruction set with CPU architecture, the operating system kernel, device controllers, and the scheduler. Understanding their sources and handling helps explain how the operating system responds to devices, isolates a process's faults, and transitions from user mode to kernel mode.

After this lesson, learners will be able to:

- Distinguish asynchronous hardware events from synchronous exceptions caused by instructions.
- Explain the meaning of interrupt, exception, trap, fault, breakpoint, and system call.
- Describe the roles of interrupt vectors, descriptor tables, interrupt controllers, and handlers.
- Trace the steps by which the CPU enters a handler, saves context, and returns to the program.
- Explain how the operating system handles user-mode errors, kernel-mode errors, and deferred interrupt work.
- Read simple x86 and ARM examples to identify event sources.

## 1. Why does the CPU need control-transfer mechanisms?

A normal program executes along a control flow determined by the program counter (often called PC or instruction pointer). The CPU fetches, decodes, executes, and moves to the next instruction. With only this sequential flow, the CPU would struggle to respond promptly to events whose timing cannot be predicted in advance.

For example, a process requests reading data from disk. The device may take several milliseconds to finish, while the CPU executes millions of cycles in that time. The CPU should not continuously poll the device to see if data is ready. Instead, the operating system puts the process to sleep, schedules other work, and lets the device controller raise a signal when the operation finishes.

Another example is the timer. If one process monopolizes the CPU for too long, the operating system needs an opportunity to reclaim the CPU and schedule another process. The timer generates periodic interrupts or interrupts according to configured scheduling mechanisms, allowing the kernel to update time and decide whether to switch processes.

Exceptions arise from another source. If an instruction divides by zero or accesses an invalid address, the CPU detects the problem while executing that instruction. The CPU transfers to a handler so the operating system can decide whether to fix the condition, report an error to the program, or terminate the process.

The main scenarios can be grouped as follows:

| Scenario | Source | Nature | Handling Purpose |
|---|---|---|---|
| Network card receives a packet | Device and interrupt controller | Usually asynchronous to running instruction | Enqueue data and wake networking work |
| Timer signals end of interval | Hardware timer | Asynchronous | Update time, handle timeouts, or schedule |
| Instruction divides by 0 | Executing instruction | Synchronous | Report arithmetic error to the operating system |
| Access to non-present memory page | Executing instruction and MMU | Synchronous | Map page, load data, or report protection error |
| Breakpoint instruction | Program or debugger | Synchronous, intentional | Pause to inspect state |
| System call instruction | User program | Synchronous, intentional | Transition to kernel to request protected service |

## 2. Interrupts, Exceptions, and Synchronous Traps

### Asynchronous interrupts

An interrupt, in the common sense, is an event signaled from outside the current instruction stream, such as an I/O device or timer. The event can arrive while the CPU is executing another program. The CPU generally accepts interrupts at an appropriate instruction boundary, after completing the current instruction or at an architecturally permitted point.

Examples:

- A network controller signals that data needs processing.
- A storage controller signals that a DMA request has completed.
- A timer raises an interrupt for the OS to update ticks or check the schedule.
- A CPU core sends an inter-processor interrupt (IPI) asking another core to perform tasks such as TLB invalidation or scheduling coordination.

Interrupts allow the CPU to react to events without continuously polling devices. However, taking an interrupt has a cost: the CPU must perform a minimal context transition, run a handler, and may disrupt the currently running workload.

### Synchronous exceptions

An exception normally arises directly from executing an instruction. Because it is tied to a specific instruction, it is synchronous: if the same program state and input conditions are repeated, the exception normally occurs at the same instruction location.

Common sources include:

- Integer division by zero or overflow in certain checked operations.
- Executing an invalid instruction opcode.
- Accessing an unauthorized memory region.
- Address translation or paging errors.
- Data alignment violations on architectures requiring alignment.
- Breakpoints or single-step execution mode set by a debugger.

An exception does not necessarily mean the program is broken. A page fault is a key example: an instruction accesses a logically valid page, yet that page has not been loaded into RAM or mapped in the process's page table. The operating system can load the page, update the page table, and let the CPU re-execute the instruction. Conversely, if the address is invalid or access rights are violated, the OS can report an error to the process.

### Synchronous traps and intentional kernel-entry instructions

"Trap" is a term used in multiple ways depending on the architecture and documentation. In the familiar x86 classification, a trap is a type of exception reported after the associated instruction has executed; the return address usually points to the next instruction. A breakpoint is a classic example. More broadly, a synchronous trap can refer to any handler entry intentionally triggered by a program via a special instruction.

A system call belongs to intentional synchronous control transfers. A user program executes an instruction such as SYSCALL on x86-64 or SVC on AArch64. The CPU switches to the operating system's privilege level and enters the configured entry point. The kernel validates parameters, performs the requested service, and returns the result to the program.

Some older texts call this mechanism a software interrupt or trap instruction. Exact terminology depends on the ISA; you should not infer that all modern system calls are implemented via the same hardware interrupt vector.

### Comparing the three event groups

| Criterion | Hardware interrupt | Synchronous exception | Intentional synchronous trap/entry |
|---|---|---|---|
| Source | Device, timer, another CPU core | Condition while executing an instruction | Special instruction from program or debugger |
| Relation to current instruction | Not directly caused by current instruction | Tied to a specific instruction | Tied to the triggering instruction |
| Timing | CPU accepts at architecturally permitted point | When CPU detects the condition | When CPU executes the triggering instruction |
| Examples | NIC IRQ, timer IRQ, IPI | Page fault, divide error, invalid opcode | SYSCALL, SVC, breakpoint |
| Common purpose | Respond to external events | Handle errors or special conditions | Request service, debug, or intentionally switch modes |

The key point to remember is that terminology is not completely uniform across ISAs. When reading architecture manuals, check whether the author uses "trap" in the narrow exception-classification sense or in the broad sense of a synchronous entry.

## 3. Classification: Fault, Trap, and Abort

In x86 documentation, synchronous exceptions are commonly divided into faults, traps, and aborts. This classification is useful for reasoning about the saved return address and whether the instruction can be re-executed.

| Kind | Detection Time | Saved Return Instruction Address | Resumability |
|---|---|---|---|
| Fault | Before the instruction completes architecturally | Usually points to the faulting instruction | Condition may be fixed and the instruction re-executed |
| Trap | After the associated instruction completes | Usually points to the next instruction | Continues from the following instruction after handler finishes |
| Abort | Severe error, exact recovery not guaranteed | May be undefined or not useful for resuming | Usually cannot continue safely |

A **fault** generally allows the operating system to fix the cause and let the CPU re-run the instruction. A page fault is a crucial example. If the page is valid but not yet in RAM, the handler can load the page and update the page table. Upon returning, the CPU re-executes the original access instruction. If the error is due to access permissions, the OS may deliver an error signal to the process instead of retrying.

A **trap** is usually reported after the instruction completes. A breakpoint is an example: a debugger wants to pause the program at a specific point to inspect state. After handling the breakpoint, execution continues from the next location per ISA and debugger rules.

An **abort** indicates a severe situation where execution state may not be reliably recoverable. A machine check in certain severe hardware error scenarios is an example. The operating system may record diagnostic info, isolate a CPU or device, terminate a process, or panic the entire system depending on severity.

Specific classifications and names vary across architectures. Not every ISA uses the exact three labels fault/trap/abort as x86 does. Therefore, consult the ISA manual when you need the exact saved PC and return rules.

## 4. Event Vectors and Handler Tables

The CPU needs to know where to jump when an event occurs. Each interrupt or exception type is associated with a vector number or a slot in a vector table. Hardware and the operating system cooperate to map that vector to the appropriate handler.

### On x86

In protected mode and long mode, x86 uses the Interrupt Descriptor Table (IDT). The IDT holds descriptors defining entry points for each vector. When an exception or interrupt occurs, the CPU uses the vector to look up the descriptor, check attributes, and jump to the handler. Descriptors may define interrupt gates or trap gates; these gates have rules affecting whether interrupts remain enabled upon entering the handler.

Certain x86 vectors are architecturally reserved for exceptions such as divide error, invalid opcode, breakpoint, and page fault. Remaining vectors can be used by the operating system and platform for hardware interrupts or other purposes as configured.

### On ARM AArch64

AArch64 uses an exception vector table. The entry point depends on the exception type and source/target exception levels. Important categories include synchronous exceptions, IRQ, FIQ, and SError. Each category has its own entry region in the vector table. The SVC instruction raises a synchronous exception to enter the kernel; IRQ is commonly used for maskable hardware interrupts; FIQ has separate priority and purpose per platform configuration; SError reports certain asynchronous system errors.

### Role of the interrupt controller

Devices do not directly pick an operating system handler function themselves. An interrupt controller manages routing, prioritization, masking/unmasking, and delivery of interrupts to CPU cores.

- On multi-core x86 systems, the Local APIC receives and dispatches interrupts for each core; the I/O APIC or MSI/MSI-X mechanisms handle routing interrupts from devices.
- On ARM systems, the Generic Interrupt Controller (GIC) distributes IRQ/FIQ to cores and manages priority, target, and acknowledgment states.
- PCIe devices can signal MSI/MSI-X by writing a message to a configured address rather than asserting a dedicated physical IRQ line.

A CPU vector and a controller IRQ number are not necessarily the same number. The controller can map a device IRQ onto a CPU vector allocated by the operating system. This helps the OS distribute load and avoid conflicts between devices.

## 5. How Does the CPU Transition Into a Handler?

When receiving an event, the CPU must transfer control to handling code while preserving enough information to resume, report an error, or stop safely. Exact details depend on the ISA and privilege mode, but the general flow usually includes:

1. The CPU identifies the event type and corresponding vector.
2. The CPU completes or stops the instruction according to the event's rules.
3. The CPU saves part of the control state, such as the return address and required flags.
4. If transitioning from user mode to kernel mode is required, the architecture may automatically switch to a privileged stack or leave stack switching to kernel entry code per ISA rules.
5. The CPU obtains the handler address from the IDT, vector table, or an ISA-specific entry mechanism (such as MSRs configured for SYSCALL) and transfers execution there.
6. The handler prologue saves additional needed registers and builds a kernel context frame.
7. The handler processes the event, acknowledges the interrupt to the controller if needed, and schedules subsequent work.
8. The epilogue restores appropriate state and executes a privileged return instruction such as IRETQ, ERET, or SRET depending on the architecture.

~~~mermaid
flowchart TD
    A[Running program] --> B{Which event occurred?}
    B -->|Device or timer| C[Asynchronous interrupt]
    B -->|Instruction triggers special condition| D[Synchronous exception]
    B -->|Intentional instruction| E[Trap or system call]
    C --> F[Select vector and entry point]
    D --> F
    E --> F
    F --> G[CPU saves state and switches privilege if needed]
    G --> H[Kernel handler]
    H --> I[Process, acknowledge, or schedule work]
    I --> J[Restore state and return]
    J --> K[Resume, retry instruction, or terminate process]
~~~

The CPU does not necessarily save every register automatically. The state saved automatically by hardware is typically minimal per the ISA; the handler entry stub or kernel calling convention is responsible for saving any additional registers that must be preserved. Thus, assembly code for entry stubs and interrupt handlers must strictly follow architectural conventions and the kernel's internal ABI.

If the event occurs while the CPU is already in kernel mode, entering the handler does not necessarily involve a new privilege transition. The kernel must also distinguish recoverable errors from unrecoverable errors. For example, a page fault in the kernel may be a severe programming bug, yet certain annotated code regions may have exception tables to convert memory-access faults into handleable outcomes.

## 6. Hardware Interrupt Handling in the Operating System

An interrupt handler needs to respond quickly enough so devices do not drop events or data. However, not all device-related work needs to happen immediately inside interrupt context.

### Fast handling and deferred work

Many operating systems split interrupt handling into a fast part (top half or hard IRQ handler) and deferred work (bottom half or deferred work). Specific names and mechanisms differ across kernels, yet the general idea is:

- The fast part acknowledges the interrupt source, reads necessary status, captures minimal data, or queues the event.
- The deferred part performs longer work such as processing network packets, completing complex I/O, or updating data structures that can wait.
- When deferred work finishes, the OS can wake processes waiting for the result.

On Linux, related mechanisms include softirqs, tasklets in versions/configurations that still support them, workqueues, and threaded IRQs. On other operating systems, names and execution rules may differ.

Handlers in hard-interrupt context generally must not sleep, because they may hold the CPU in a state where normal scheduling is disallowed. Handlers should stay short, avoid blocking memory allocations, and use synchronization mechanisms suited to interrupt context. If an operation might sleep, the work should be handed off to an appropriate thread or worker.

### Acknowledging and ending interrupts

Interrupt controllers usually need to be notified that the CPU has accepted or finished handling an interrupt. In many designs, the handler or kernel dispatch code issues an end-of-interrupt (EOI) operation at the proper time. Without proper acknowledgment, the controller may keep the interrupt in an in-service state or fail to deliver subsequent interrupts as expected.

Some devices require the driver to read a status register or clear a pending bit before ending the interrupt. Otherwise, the IRQ line may remain asserted and cause an interrupt storm: the CPU repeatedly enters the same handler without making useful progress.

### Priorities and interrupt masking

Systems can classify interrupts by priority. A higher-priority interrupt may be allowed to preempt a lower-priority handler, depending on the architecture and kernel policy. Certain interrupts can be temporarily masked to protect data regions or prevent unsafe reentrancy. An NMI (non-maskable interrupt) on x86 is an example of an interrupt not disabled by standard interrupt masking; it is reserved for special situations such as hardware error monitoring or diagnostics.

Masking interrupts for too long increases interrupt latency: the time from when a device signals an event until the CPU begins the handler. High latency can degrade I/O performance or cause device buffers to overflow and lose data.

## 7. Handling Exceptions and Program Errors

When an exception occurs, the kernel handler must determine its source, execution context, and recoverability.

### Exceptions in user programs

If a user-mode process causes an error, the operating system typically isolates the fault to that process. On Unix-like systems, the kernel may translate the exception into a signal sent to the process. Some familiar mappings on Linux include:

| Cause | Common Signal | Meaning |
|---|---|---|
| Division by 0 or certain arithmetic errors | SIGFPE | Floating-point/arithmetic error |
| Invalid memory access or permission violation | SIGSEGV | Segmentation/memory protection fault |
| Unaligned address access where architecture and config report faults | SIGBUS | Bus or memory access error |
| Executing invalid opcode | SIGILL | Illegal instruction |
| Breakpoint or single-step | SIGTRAP | Debugging event |

These mappings depend on architecture, operating system, and fault details; not every exception maps one-to-one to a signal. A process can install signal handlers for some signals, yet cannot ignore every error or safely resume from every address. If the handler cannot handle it or the signal's default action is termination, the kernel terminates the process and may produce a core dump depending on configuration.

### Exceptions in kernel mode

Errors in kernel mode require greater care because the kernel shares a privileged execution space and manages system-wide resources. A bad pointer dereference in a driver can corrupt data belonging to multiple processes.

Depending on fault type and origin, the kernel may:

- Recover using a pre-designed exception table or fixup mechanism.
- Log the event, report an error to the calling process, and return an error code.
- Stop a component or isolate a faulty device.
- Trigger a kernel oops or panic if system state is no longer safe to continue.

Catching every exception in the kernel should not be treated as a bug-fixing strategy. If data structures are already corrupted, continuing to run can cause worse damage than a controlled system halt.

### Page fault: an example of a recoverable exception

When an instruction accesses a virtual address, the MMU consults the page table and checks permissions. If the page is not present or permissions do not permit the access, the CPU raises a page fault. On x86, the faulting address is recorded in CR2, and the page-fault error code provides architectural details about access type and cause.

The kernel handler inspects the virtual memory regions owned by the process:

1. If the address belongs to a valid region and the page is simply not yet loaded, the kernel can allocate a frame, read contents from file or swap, and update the page table.
2. If the fault is copy-on-write, the kernel can allocate a private page, copy the data, and update write permissions.
3. If the address lies outside valid regions or violates permissions, the kernel reports an error to the process.
4. If the handler resolved the cause, the CPU returns to the faulting instruction to re-execute it.

This demonstrates that a page fault is not synonymous with a segmentation fault. A page fault is a hardware event; only after inspecting context does the kernel decide whether it is a normal condition to resolve or an access error to report to the program.

## 8. System Calls as Intentional Synchronous Entries

User programs are not allowed to directly perform all privileged operations such as arbitrary device access, modifying page tables, or controlling the scheduler. Instead, they request kernel services via system calls.

A system call typically follows these steps:

1. The program places the syscall number and parameters into registers according to the ABI.
2. The program executes a privilege-transition instruction, such as SYSCALL on x86-64 or SVC on AArch64.
3. The CPU jumps to the configured kernel entry point and saves state per ISA rules.
4. Kernel entry code saves additional registers, determines the syscall number, and validates parameters.
5. The kernel performs the requested service, such as reading a file, creating a process, or sending data over a socket.
6. The kernel sets the result code, restores state, and returns to user mode.

C-level example:

~~~c
#include <unistd.h>

int main(void) {
    const char message[] = "Xin chao tu user mode\n";
    write(STDOUT_FILENO, message, sizeof(message) - 1);
    return 0;
}
~~~

The `write()` call in the C library normally goes through a wrapper that performs the system call matching the system ABI. The program does not need to write the SYSCALL instruction itself; libraries and runtime handle system-call details.

Illustrative architectural instructions:

~~~asm
; x86-64: SYSCALL instruction enters the kernel's system call entry point
mov eax, 1          ; write syscall number on Linux x86-64
mov edi, 1          ; stdout file descriptor
lea rsi, [rel msg]  ; buffer address
mov edx, 6          ; byte count of Hello plus newline
syscall

; AArch64: SVC generates a synchronous exception to enter the kernel
mov x8, #64         // write number on Linux AArch64
mov x0, #1          // stdout file descriptor
adr x1, message     // buffer address
mov x2, #6          // byte count of Hello plus newline
svc #0
~~~

In these shortened snippets, `msg` and `message` are the addresses of a 6-byte buffer holding the string `Hello` and a newline character; the buffer is declared separately in the data section. The numbers and registers in the example are Linux conventions for each ABI, not universal rules across all operating systems. A system call is also not guaranteed to succeed: the kernel must check permissions, memory addresses, sizes, and resource states before executing.

System calls differ from device interrupts in being intentional and synchronous. The program knows when it invokes a system call; a device interrupt can arrive while any thread is running. Nevertheless, both use mechanisms that transfer control into privileged code and require rules for saving and restoring state.

## 9. Reading Exception Examples on x86

Some x86 instructions commonly used during study or debugging:

~~~asm
; Division by 0: triggers divide error (#DE)
mov eax, 10
xor edx, edx
xor ecx, ecx
div ecx

; Architecturally invalid opcode: triggers invalid opcode (#UD)
ud2

; Breakpoint: triggers breakpoint exception (#BP)
int3
~~~

These three cases illustrate three distinct purposes:

- `DIV` with a zero divisor creates a synchronous exception from an invalid mathematical condition.
- `UD2` always generates an invalid opcode exception, commonly used to mark unreachable execution paths or to test handlers.
- `INT3` generates a breakpoint exception so a debugger can pause the program at a designated point.

On ARM AArch64, analogous instructions by purpose can include `BRK` for generating a breakpoint and `SVC` for requesting kernel services. Do not assume x86 opcodes, vectors, or PC rules apply unchanged to ARM.

## 10. Latency, Lost Interrupts, and Operational Faults

Interrupts help systems respond quickly, yet interrupt handling can also become a source of bugs or performance degradation.

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| CPU spends high time in handlers | Interrupts arrive too frequently or handler does too much work | Measure IRQ rate, shorten fast path, offload work to workers |
| Device repeatedly raises the same interrupt | Driver fails to clear pending state or acknowledges wrongly | Check device registers, acknowledge sequence, and EOI |
| I/O data is lost | High handling latency or device buffer overflow | Check interrupt latency, DMA rings, and throttling |
| One CPU core overloaded by IRQs | Interrupts concentrated on one CPU or poor affinity | Observe IRQ distribution, consider RSS, MSI-X, and IRQ affinity |
| Process receives SIGSEGV | Invalid memory access or permission violation | Check faulting address, backtrace, core dump, and page fault code |
| System panics after exception | Severe bug in kernel or driver | Read kernel logs, identify context, reproduce with symbols |

Several concepts help evaluate performance:

- **Interrupt latency**: time from when an event is raised until the CPU begins the handler.
- **Handler execution time**: time the CPU spends processing the interrupt.
- **Interrupt storm**: interrupts arriving continuously at a high rate, often because a device or driver fails to handle/acknowledge properly.
- **IRQ affinity**: policy assigning an IRQ to one or more specific CPUs.
- **Interrupt coalescing**: device batches multiple events into a single interrupt notification to reduce overhead, at the trade-off of higher per-event latency.

Not all systems optimize in the same direction. High-speed networking devices may prioritize throughput and interrupt coalescing; real-time control devices may prioritize low latency and predictable responsiveness.

## 11. Observation and Debugging Procedure

When investigating an interrupt- or exception-related bug, start from the event type and trace the path to the handler.

**For hardware interrupts:**

1. Identify the device or timer source generating the interrupt.
2. Observe IRQ counts and receiving CPUs. On Linux, inspect `/proc/interrupts`.
3. Verify the driver registered a handler and the controller routed it properly.
4. Check whether the handler acknowledges device state and issues EOI on time.
5. Measure execution time, frequency, and load distribution across CPUs.

**For synchronous exceptions:**

1. Record the exception type, instruction address, and associated data address.
2. Determine whether the process was in user mode or kernel mode.
3. Inspect the backtrace and registers at the time of fault.
4. For page faults, check the faulting address, region permissions, and page-table state.
5. For user-mode faults, inspect signals, core dumps, and the faulting instruction location.
6. For kernel-mode faults, identify the relevant driver or call path before concluding root cause.

On Linux, commonly useful tools and information sources include:

~~~sh
cat /proc/interrupts
dmesg
journalctl -k
strace -f -e trace=read,write,openat,close ./program
~~~

`/proc/interrupts` shows interrupt counts per CPU and registered IRQ source names. `dmesg` and `journalctl -k` display kernel messages. `strace` helps observe system calls and signals encountered by a process; it does not replace a debugger when you need to inspect the exact registers or CPU instruction causing an exception.

## 12. Key Points to Remember

- Hardware interrupts are usually asynchronous to the instruction stream; exceptions arise synchronously from executing an instruction.
- Synchronous traps are typically intentional entries, such as breakpoints or system calls; exact terminology depends on the ISA.
- Faults can allow fixing the cause and re-executing the instruction; traps are usually reported after the instruction; aborts indicate severe, hard-to-recover errors.
- Vectors and handler tables map events to handling code; interrupt controllers manage IRQ routing and priorities.
- The CPU saves part of the state when entering a handler; kernel entry code saves additional state per architectural conventions.
- Hardware interrupt handlers should be short and acknowledge interrupts properly; longer work is usually deferred to workers or schedulable contexts.
- User-mode exceptions are usually isolated within the process; kernel-mode exceptions can impact the entire system.
- System calls are synchronous privilege-transition mechanisms for programs to request kernel services.

## 13. Self-Check Your Understanding

1. A network card signals that it has received data while the CPU is running a computation process. Is this an interrupt or an exception? Why?
2. An instruction accesses a valid memory page that has not yet been loaded into RAM, causing a page fault. Why can the kernel resolve it and then re-run that exact instruction?
3. When a debugger sets a breakpoint using `INT3`, why is this a synchronous event?
4. Why do interrupt handlers usually perform only minimal work and offload long processing to a worker?
5. A device continuously raises IRQs even though the driver ran the handler. Which steps help determine whether the device failed to clear pending state or the kernel failed to send EOI?
6. Why is a system call an intentional synchronous entry, whereas a timer interrupt is asynchronous?
7. If a page fault occurs in kernel mode, why can you not simply send SIGSEGV to a user process by default?

Use these questions to check your ability to connect three layers: how the ISA specifies CPU detection and delivery of events; how hardware architecture routes events; and how the operating system handles, isolates, or recovers from events in each execution context.

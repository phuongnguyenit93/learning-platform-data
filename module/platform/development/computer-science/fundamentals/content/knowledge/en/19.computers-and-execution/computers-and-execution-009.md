# Interrupts, Processor Exceptions, and Event Handling

> **Chapter:** Computers and Execution  
> **Scope:** From instructions running on the CPU to hardware interrupts, instruction-caused exceptions, transferring control to the OS kernel, and application-level notification and event-handling mechanisms. Examples use conceptual computer diagrams and Python to simulate behavior; specific details depend on CPU architecture and operating system.

You press a key in an editor. Meanwhile, another program is computing, the network card receives a packet, the computer's timer fires a signal, and a process tries to access a memory page not yet in RAM. How does the computer react to all of this without every program having to check every device after every instruction?

Part of the answer lies in **interrupts** and **processor exceptions**. These are mechanisms that alter normal execution flow according to hardware and OS rules, enabling timely handling of events and protecting execution boundaries.

To understand this properly, we need to separate:

- **Hardware interrupts:** usually signal an event coming from outside the current instruction stream, such as a device completing an operation.
- **Processor exceptions:** usually arise synchronously with the instruction being executed, such as an invalid division or a memory access requiring handling.
- **System calls:** an intentional way for a user program to request a kernel service, typically using an architecture-defined control-transfer instruction/mechanism.
- **Application-level events:** such as button callbacks, readable sockets, or messages in a queue; they may be produced thanks to underlying system mechanisms, but do not necessarily correspond one-to-one with individual CPU interrupts.

## 1. Learning Objectives

After this lesson, you can:

1. Describe how a CPU executes instructions normally and why a control-transfer mechanism is needed.
2. Distinguish **asynchronous interrupts**, **synchronous exceptions**, **intentional traps**, **system calls**, and application-level events.
3. Explain the concepts of **interrupt vector**, **handler**, **interrupt controller**, **CPU state**, and **return path**.
4. Understand the difference between **fault**, **trap**, and **abort** under the familiar x86 classification, while avoiding imposing these terms on every CPU.
5. Trace the path from an I/O device to the OS kernel and ultimately to a user program.
6. Explain the role of clock/timer interrupts, the scheduler, context switching, and the limits of interrupting a program.
7. Understand that a **page fault** can be a normal step of virtual memory, not always a program error.
8. Distinguish immediate handling in interrupt context from deferred/queued processing.
9. Compare **polling**, **interrupt-driven I/O**, **DMA**, and **I/O completion** in terms of cost and latency.
10. Connect these concepts to **event loops**, callbacks, `async/await`, process signals, and programming-language exceptions.
11. Recognize risks of lost events, interrupt storms, deadlocks, starvation, race conditions, and reentrancy bugs.
12. Analyze practical examples from keyboards, networking, storage drives, timers, and the OS; construct appropriate tests and observation scenarios.

## 2. How Does a CPU Execute Instructions Normally?

A simple model of a CPU is a loop:

```text
Fetch instruction at the current location
        |
        v
Decode instruction
        |
        v
Read operands / perform operation
        |
        v
Update registers, memory, flags, and next instruction location
        |
        v
Continue to the next instruction
```

The **program counter** (*PC*, on x86 typically associated with the `RIP/EIP` register) points to the execution location; other registers hold data and state. A program can change control flow using conditional jumps, function calls, or returns.

However, **jumps within a program** differ from **control transfer caused by interrupts/exceptions**:

- Function calls are typically organized by software according to calling conventions and the program's stack.
- Interrupts or exceptions use a **special architectural mechanism** to transfer to the appropriate handler, save sufficient necessary state, and apply privilege/priority rules.
- A handler may run in a privileged mode and on a separate stack or a switched stack, depending on the architecture/OS design.

### 2.1. Why Not Let Every Program Continuously Poll Devices?

Suppose a program keeps asking:

```text
while true:
    if keyboard has a key: process
    if network has a packet: process
    if disk has completed: process
    if timer is due: process
```

This is the idea of **polling**. It can suit simple systems or situations requiring very low latency, but checking continuously when there is no work wastes CPU time and energy.

Interrupts allow a device or controller to **signal an event that needs attention** without the CPU having to loop over every device at every moment. Even so, in practice many systems combine **interrupts and polling**, rather than picking one approach for all circumstances.

### 2.2. An Interrupt Is Not an Automatically Parallel Thread

When a handler starts running on a core, the normal instruction stream on that core typically has its **execution control temporarily transferred**. The CPU needs to run the handler and then return or switch to another task. An interrupt does not create a new CPU core by itself and does not guarantee that the application program handles it in parallel immediately.

In a multicore machine, other cores may still be running; this leads to synchronization and interrupt-distribution issues examined later.

## 3. Three Classes of Events Often Confused

| Concept | Typical trigger source | Synchronous with current instruction? | Typical first handler |
| --- | --- | --- | --- |
| **Hardware interrupt** | Timer, NIC, device controller. | Usually **asynchronous** with respect to the running instruction stream. | CPU/interrupt-controller mechanism then OS handler. |
| **Processor exception** | Invalid division instruction, memory page access, invalid privileged instruction. | Usually **synchronous** with an instruction or execution operation. | CPU mechanism then appropriate handler, typically set up by the kernel. |
| **System call / intentional trap** | Program requests reading a file, writing to network, creating a process. | Initiated intentionally by the program at a specific location. | Kernel entry point according to the ABI and hardware mechanism. |
| **Application event** | User click, socket readable, timer callback, message queue. | Depends on the application execution model. | Event loop, framework, runtime, or registered callback. |

Key takeaway: **the same user action can pass through multiple layers**. A keypress can lead to a device interrupt, a driver updating a buffer, the OS waking a process, and a UI library creating a "key pressed" event. These are not different names for **one single handler**.

### 3.1. "Interrupt" and "Exception" Can Be Defined Differently Across Architectures

On some architectures, "exception" is an umbrella term covering both interrupts and synchronous events; in other documentation, "interrupt" refers only to asynchronous events. ARM and x86 do not have identical classifications, register names, or entry paths.

In this lesson, we use the conceptual distinction between **external-to-stream interrupts** and **instruction-linked exceptions**, while clearly noting when a classification applies only to x86. When reading specific hardware documentation, **prioritize that architecture's terminology**.

### 3.2. A CPU Exception Is Not Identical to `try/except` in Python

```python
try:
    value = int("khong-la-so")
except ValueError:
    value = 0

assert value == 0
```

`ValueError` is a **language/runtime exception** raised according to Python's rules. It does not necessarily require the CPU to generate a hardware exception. Conversely, a page fault can be handled by the kernel and the application **never sees a Python exception**.

The word "exception" at the two layers expresses **leaving the normal execution flow**, but the mechanisms and handling units are different.

## 4. Hardware Interrupts: From Device to CPU

A device such as a network card may finish receiving a packet or need to notify that a queue now has data. Instead of the application directly calling a hardware handler, the processing flow usually goes through a controller and the kernel.

```mermaid
flowchart LR
    DEV["Device / timer"] --> CTRL["Interrupt controller"]
    CTRL --> CPU["CPU accepts interrupt"]
    CPU --> K["Kernel interrupt entry"]
    K --> ISR["Driver / ISR"]
    ISR --> Q["Mark work, wake, continue processing"]
    Q --> APP["Application is woken / reads data"]
```

This is a general model; modern CPUs have many interrupt forms and delivery paths. Some devices signal via traditional signal lines; PCIe devices use **message-signaled interrupts** (MSI/MSI-X), in which a write transaction following a defined mechanism reports an event to the interrupt infrastructure.

### 4.1. Interrupt Request and Interrupt Controller

A device generates an **interrupt request** (commonly abbreviated IRQ). An **interrupt controller** helps:

- Receive/represent pending requests.
- Distribute interrupts to one or more cores as configured.
- Control masking/priority of interrupt sources.
- Support acknowledgment or end-of-interrupt signaling rules.

These details vary across architectures, such as the PIC/APIC/GIC families; no single hardware diagram applies verbatim to every machine.

### 4.2. At What Point Is an Interrupt Accepted?

An introductory model says the CPU **typically accepts external interrupts at well-defined execution boundaries**, in order to maintain recoverable state. This does not mean the entire microarchitecture must "wait for every physical activity to finish" before observing an interrupt: pipelined, out-of-order CPUs and **precise architectural state** mechanisms allow hardware to present an architecturally ordered state.

Synchronous instruction-linked exceptions may need different handling from external interrupts; event-priority rules and acceptance timing are defined by the architecture.

### 4.3. Vectors and Handlers

An **interrupt/exception vector** is a number/identifier used to select the corresponding handling path according to the architectural mechanism. The operating system sets up a table or structure containing handler entry points and necessary protection metadata.

On x86, for example, the **IDT** (*Interrupt Descriptor Table*) describes entry points; other architectures have an **exception vector table** with their own representation. You should not assume a device's IRQ number is **always identical** to the vector number used on the CPU: there may be a mapping/routing layer.

### 4.4. One Interrupt Source Does Not Always Correspond to One "Application Event"

A device can:

- Coalesce multiple I/O completions into one notification.
- Generate an interrupt when multiple packets are waiting in a queue.
- Have the driver temporarily disable interrupts and poll a batch of work.
- Split across multiple queues/interrupts to distribute across multiple cores.

Therefore, counting 1,000 IRQs is **not sufficient** to infer that the machine processed exactly 1,000 packets, 1,000 keypresses, or 1,000 application callbacks.

## 5. When the CPU Accepts an Interrupt, What Happens?

General model:

1. **Accept an eligible event** according to masks, priority, and CPU state.
2. **Determine the vector/entry path** and the privilege level to use.
3. **Save part of the architectural state** sufficient to return, according to CPU rules.
4. **Transfer to the configured handler**, typically in a privileged environment.
5. **The handler identifies the source and performs essential actions**, possibly queuing longer work to another context.
6. **Restore appropriate state and return**, or allow the scheduler to switch to another task when OS mechanisms permit.

```text
Running program
      |
      | Interrupt / exception
      v
CPU entry mechanism
      |
      v
Save required state / set up handler context
      |
      v
OS / driver handler
      |
      +--> completes quickly
      |          |
      |          v
      |     return control
      |
      +--> wake / queue follow-up work
                 |
                 v
           scheduler decides who runs
```

### 5.1. What Does the CPU Save Automatically and What Must Software Save?

There is no fixed register list applicable to every architecture. A CPU may automatically save the instruction location, status flags, and related information upon exception entry; the **handler/kernel** may have to save additional general-purpose registers, vector/FPU state, or other context structures according to the ABI and requirements.

You should not write "the CPU always pushes all registers onto the stack immediately on interrupt": generally that is **too broad an assumption**.

### 5.2. Privilege Mode Switch

User programs are not allowed to arbitrarily configure all devices or kernel memory. Interrupts, exceptions, and system calls can provide a transition path to **privileged code** according to architectural rules.

The CPU may simultaneously switch the **stack** or storage context when transitioning from user mode to kernel mode, so as not to rely on a user stack that could be corrupted or untrusted.

**A mode switch is not necessarily a process switch.** The operating system can run kernel code on behalf of the **current process itself**, then return to that process; switching to another process is a separate decision by the scheduler.

### 5.3. Where Does Execution Return?

Depending on the event type:

- External interrupts can usually return to the paused execution stream at the appropriate location.
- A **fault** may return to **retry the faulting instruction** after the condition has been resolved.
- A **trap** after an intentional instruction may return to the **next instruction**.
- An unrecoverable error may lead to an error signal, process termination, or other protective measures.

You must consult the architecture's **return address** rules; there is no rule that "every interrupt/exception returns to the next instruction."

### 5.4. The Interrupted Program Does Not Always Resume Immediately

A timer interrupt can bring the CPU into the kernel, where the scheduler evaluates whether another process should run. In that case **the old process's state is preserved**, though it may have to wait before resuming.

An interrupt can be **a point for the kernel to take control**, not a promise that the interrupted process continues immediately after the ISR.

## 6. Processor Exceptions: Events Synchronous with Instruction Execution

A **CPU exception** is typically triggered by instruction execution or memory access under hardware rules. For example:

- Division with invalid operands according to the instruction/architecture.
- Accessing a virtual address without a valid mapping.
- Privilege violation while executing an instruction.
- An illegal instruction.
- A supported breakpoint or debug operation.

Unlike external interrupts, synchronous exceptions are typically **tied to a specific location in the instruction stream**, so the CPU/OS can identify the cause and choose to retry, skip, fix context, or report an error to the program.

### 6.1. Fault, Trap, Abort in x86 Classification

| Familiar x86 type | Return address model | Typical example | Meaning |
| --- | --- | --- | --- |
| **Fault** | Saved state allows handling and then typically **retrying the faulting instruction**, when recoverable. | Page fault, many kinds of protection faults. | Recoverable or turns into a process error. |
| **Trap** | Typically reports the event **after the instruction**, returning to the next location per rules. | Breakpoints/tracing in specific mechanisms. | Useful for debugging, monitoring, intentional operations. |
| **Abort** | Does not guarantee enough information to recover/return accurately. | Certain severe CPU/system errors. | Typically requires severe-error handling. |

This is an **x86 conceptual classification**, not mandatory terminology for every ARM, RISC-V, or microcontroller. A trap/exception in another architecture's documentation may cover many cases.

### 6.2. Invalid Division and User Programs

Consider a machine instruction performing integer division that hardware determines is invalid. The CPU may raise a synchronous exception. The kernel receives the information, decides whether recovery is possible, and may send an error notification to the process or terminate it according to OS policy.

However:

```python
try:
    result = 7 // 0
except ZeroDivisionError:
    result = None

assert result is None
```

This is an example of a **Python runtime exception**. How Python detects and raises `ZeroDivisionError` depends on the runtime and how the operation is implemented, so you cannot infer that this snippet **necessarily produces a CPU division exception itself**.

## 7. Page Fault: Not Always a Program-Crashing Error

This is the most important example of a synchronous exception **handled by the operating system as normal operation**.

### 7.1. Virtual Memory and Page Mapping

A process typically works with **virtual addresses**. The CPU/MMU and page tables translate virtual addresses into physical addresses while checking read/write/execute permissions.

An access may encounter a page **without a ready mapping** or a permission violation. The CPU reports a **page fault** or corresponding mechanism to the kernel; the kernel inspects the reason.

```mermaid
flowchart TD
    A["Instruction accesses virtual address"] --> B{"Mapping/permissions valid in MMU?"}
    B -->|Yes| C["Continue access"]
    B -->|No| D["Page fault exception"]
    D --> E{"Can kernel handle it validly?"}
    E -->|Yes| F["Allocate page, load data, COW, or update mapping"]
    F --> G["Return to retry instruction per architecture"]
    G --> C
    E -->|No| H["Report error / protect process per OS policy"]
```

### 7.2. Cases Where a Page Fault Can Be Handled Successfully

- **Demand paging:** the page is allocated or loaded when needed.
- **Memory-mapped file:** the corresponding data page is brought into memory on access.
- **Copy-on-write:** a shared page needs to be copied on a valid write operation.
- **Lazy allocation:** a virtual memory region has been allocated at the address level, but does not yet have a physical page at access time.

If conditions are valid and resources remain, the kernel can update the page table and let the instruction re-execute. The program may **never know** a page fault occurred.

### 7.3. When a Page Fault Is an Actual Error

If the program accesses an unauthorized address or violates permissions in a way the kernel cannot resolve, the OS may send a signal/raise an exception or terminate the process. On Unix-like systems, memory access errors are typically associated with signals such as `SIGSEGV` or `SIGBUS` depending on the cause.

However, **not every page fault generates `SIGSEGV`**; nor are all access errors represented identically across operating systems.

### 7.4. Page Fault Differs from TLB Miss

The **TLB** is a translation address cache. A **TLB miss** can be handled by walking the page tables via a CPU mechanism, **without necessarily** trapping into the kernel as a page fault.

On some architectures/configurations, a TLB miss may trigger a separate trap/software handler. Therefore, "TLB did not find an entry" must not be equated with "program accessed an invalid page."

### 7.5. Connection to Performance

A page fault might only require allocating a page or might require reading from storage, causing much higher latency than normal RAM access. Therefore, programs with large data access loops can be sensitive to **memory access patterns**, page working sets, caches, and paging policies.

Page fault counts are a performance signal that **must be interpreted by fault type**; not every fault can be treated as a bug.

## 8. System Call: A Service Request, Not Just an "Error"

User programs are normally not allowed to directly alter kernel page tables, directly control every device, or arbitrarily allocate OS resources. Instead, they use **system calls** to request controlled services.

A system call can perform:

- Reading or writing to a file descriptor.
- Creating, terminating, or controlling processes/threads.
- Allocating or modifying virtual memory mappings.
- Sending/receiving network data.
- Waiting for signals, timers, or I/O conditions.

### 8.1. General Path

```text
Application calls data-read API
        |
        v
Runtime library / libc prepares arguments
        |
        v
Instruction / mechanism to enter kernel per ABI
        |
        v
Kernel validates arguments, permissions, object
        |
        +--> operation completes immediately
        |          |
        |          v
        |       return result
        |
        +--> needs to wait for device / data / lock
                   |
                   v
              process may be blocked
                   |
                   v
         kernel wakes it when condition is met
                   |
                   v
               return result
```

Example:

```python
def read_first_line(path: str) -> str:
    with open(path, "r", encoding="utf-8") as stream:
        return stream.readline()
```

This is application-level Python code. `open` and `readline` may lead to system calls at lower layers, but **not every Python call necessarily corresponds to exactly one system call**: libraries have buffering, character decoding, and other abstraction layers.

### 8.2. Intentional Traps and Dedicated System-Call Instructions

Different architectures use specific mechanisms for kernel entry, such as `syscall` on some x86-64 configurations, `SVC` on ARM, or `ecall` on RISC-V. In historical documentation, many systems describe system calls as a kind of **software interrupt** or **trap**.

The common point is that **the program intentionally requests** a transition across the privilege boundary following a specified protocol. You should not lump all modern system calls into the "device raises IRQ" model, because the source and mechanism differ.

### 8.3. Permission Checking and Untrusted Data

The kernel must treat arguments from user mode as **inputs requiring validation**: memory addresses, object descriptors, read/write permissions, and validity conditions. User mode must not be able to use a system call to bypass the permission model.

A syntactically valid system call can still fail because a file does not exist, permissions are lacking, resources are exhausted, or I/O fails. Successfully transitioning to the kernel **does not mean** the operation is guaranteed to succeed.

### 8.4. System Call, Mode Switch, and Context Switch

| Concept | What changes? | Does it necessarily switch processes? |
| --- | --- | --- |
| User → kernel transition | Privilege level / execution path changes per architecture. | **No.** |
| System call | Application requests a service, typically via kernel entry. | **No.** |
| CPU interrupt/exception | CPU transfers to handling path according to event type. | **No.** |
| Context switch | OS stops running one task and resumes another, saving/restoring appropriate state. | Usually switches task/thread; does not necessarily switch address space if two threads are in the same process. |

A data-reading system call may block the process, creating an opportunity for a context switch; however, a very fast system call can return to the **same process** without switching tasks.

## 9. Timer Interrupts and CPU Scheduling

If a long-running compute process does not voluntarily yield the CPU, how does the operating system still get an opportunity to schedule another process? **Timer interrupts** are a key mechanism.

### 9.1. From Timer to Scheduler

```mermaid
flowchart TD
    RUN["Task A running"] --> TIMER["Timer event / timer interrupt"]
    TIMER --> K["Kernel processes time, due work"]
    K --> DECIDE{"Need to reschedule?"}
    DECIDE -->|No| RESUME["Return to Task A"]
    DECIDE -->|Yes| SAVE["Save Task A context"]
    SAVE --> PICK["Scheduler picks suitable task"]
    PICK --> NEXT["Run next task"]
```

Depending on the OS, scheduling policy, and timer type, a timer event may trigger updating accounting, running expired timers, waking tasks, or considering rescheduling. **Not every timer interrupt forces a context switch**.

### 9.2. Timeslice Is a Policy, Not the Whole Nature of Interrupts

In many time-sharing operating systems, the scheduler may divide CPU time into execution intervals (*time quantum/timeslice*) and consider rotating among runnable tasks.

However:

- There is no fixed quantum mandatory across all operating systems or task classes.
- Some kernels use a tickless model or schedule timers only for needed deadlines, rather than requiring continuous periodic interrupts.
- A task may block on its own, yield the CPU, or be preempted for reasons other than exhausting its quantum.

Timer interrupts provide **the opportunity for the OS to react to time**, while the scheduling algorithm decides which task executes.

### 9.3. What Gets Saved During a Context Switch?

When switching from task A to B, the operating system must preserve those parts of state that B must not overwrite on behalf of A: registers, stack, scheduling metadata, and possibly virtual address state or CPU extensions.

Save/restore details depend on architecture, ABI, "lazy save" policies, and switch type. Other state such as CPU caches or TLB may experience performance effects without being "copied whole" in the introductory sense.

### 9.4. The Concept of "Preemption"

**Preemption** means the operating system can reclaim execution control from a task at an allowed point, without the task needing to call a yield function itself.

An interrupt can let the kernel regain control; however, the decision to preempt also depends on **priority, kernel state, preemption policy, interrupt masks, and synchronization constraints**.

In real-time systems, latency predictability and non-preemptible sections may matter more than maximum throughput.

## 10. Interrupt-Driven I/O: From Device to Waiting Process

Suppose a process issues a read from a device and the data is not ready yet:

1. The process submits the I/O request through the driver/kernel.
2. The kernel may put the process into a **waiting** state, letting another task run.
3. The device or controller completes part of the work.
4. The device **signals completion/readiness** via an interrupt or appropriate notification mechanism.
5. The driver/kernel processes device status and updates queues.
6. The kernel **wakes** the process or publishes the I/O condition.
7. The scheduler puts the process back on a CPU when appropriate.
8. The process reads the result or handles the I/O error.

```text
Task A: read request ------------ wait ------------ resume
                    |              ^                ^
                    v              |                |
Device:        perform I/O ---- complete            |
                                     |               |
                                     v               |
Kernel:                         handler / wake ------+
```

This is a case of **synchronization between software and device**, not an assumption that "the interrupt makes program A run immediately." The CPU may still be servicing another higher-priority task.

### 10.1. "I/O Complete" Differs from "Data Processed by the Application"

A NIC may have written a packet into a driver-managed buffer region and signaled via interrupt. Yet:

- The kernel still has to process descriptors/queues, protocols, and packet classification.
- The application's socket might not yet be scheduled to read.
- The application might not want to read or might not read fast enough.
- Data could be dropped per policy or due to buffer overload.

Therefore, **hardware completion notification** and **successful application callback** are two distinct milestones.

### 10.2. Blocking and Nonblocking Reads

- **Blocking I/O:** an operation that may cause the calling task to wait until data, completion, an error, or another interrupting wait condition occurs according to the API.
- **Nonblocking I/O:** an operation that can return immediately with a "not ready" status or return currently available data, so the application comes back later.
- **Asynchronous I/O / completion API:** the application registers or submits a request and receives a completion signal per the API.

Terminology has many OS/library-specific details. A nonblocking socket is **not automatically equivalent** to `async/await`; rather, `async/await` is language-runtime syntax that can be built on various I/O mechanisms.

## 11. Polling, Interrupts, and DMA Are Not Three Mutually Exclusive Alternatives

### 11.1. Polling

The CPU or software periodically checks device status:

```text
check status
  if not done: check again
  if done: process result
```

Advantages can include lower interrupt-switching overhead when events arrive continuously; disadvantages include wasting CPU if repeatedly checking with little work. Polling can intentionally **sleep for an interval** or run on a schedule rather than busy-waiting forever.

### 11.2. Interrupt-Driven I/O

The device notifies when work is available; a handler starts the processing pipeline or wakes another layer. This saves the CPU from continuous polling when idle, but each interrupt incurs overhead related to control transfer, state protection, and driver handling.

When event rates are very high, the number of IRQs can become a bottleneck, and the OS/driver may switch to **batching, coalescing, or periodic polling**.

### 11.3. DMA (Direct Memory Access)

**DMA** allows a device/controller to transfer data between the device and memory using a system-defined mechanism, reducing the need for the CPU to directly copy each data unit.

```text
CPU: set up buffers/descriptors, issue I/O command
          |
          v
Device/DMA: transfer data to/from authorized memory region
          |
          v
Device/Controller: signal completion or status
          |
          v
Driver: process metadata, synchronize buffers, notify upper layers
```

**DMA and interrupts complement each other:** DMA solves the **data path**; interrupts can serve as the **completion-notification path**. DMA does not always have to raise an IRQ per operation, and an IRQ does not imply the device used DMA.

### 11.4. Comparison Table

| Mechanism | Core idea | Key caveats |
| --- | --- | --- |
| Busy polling | CPU checks continuously until done. | Latency can be low, but burns CPU. |
| Periodic polling | Checks on an interval or after sleeping. | Trades off latency against polling cost. |
| Interrupt | Device/controller generates an attention notification. | Has interrupt overhead; requires masking, priority, acknowledgment. |
| DMA | Device transfers data without CPU handling each byte. | Needs memory authorization, cache/coherency handling, and device protection. |
| Completion queue | Driver/runtime writes results to a checked/consumed queue. | Can use polling, interrupts, or a hybrid. |

### 11.5. Why High-Speed Networking Often Uses a Hybrid Approach

When packet volume is low, interrupts avoid wasted polling effort. When packet queues are very dense, handling every packet with an individual IRQ can create high overhead; a driver may **suppress interrupts and poll a batch of packets** within a budget.

This is a workload-adaptive pattern. Concrete conclusions depend on the NIC, driver, and OS—you cannot guess performance just by seeing the words "interrupt-driven."

## 12. Interrupt Handlers: Keep Them Short and Context-Appropriate

An **Interrupt Service Routine** (ISR) or interrupt handler is the code executed when the kernel/firmware handles an interrupt event. The typical design principle is to **complete the minimal urgent work**, then push longer work to an appropriate context.

### 12.1. Work Typically Needed Early

Depending on the device and mechanism:

- Identify the actual interrupt source.
- Read or confirm a status register.
- Acknowledge/mask the interrupt source according to the proper protocol.
- Record descriptors or completions into a queue.
- Schedule follow-up work to run later.

Not every device needs all of these steps; **the acknowledgment order and how status is cleared** are critical and dictated by hardware.

### 12.2. Why Not Do Long Work in Hard IRQ Context?

In many kernels, hard-interrupt context carries constraints such as:

- Not being allowed to perform operations that might **sleep/wait** in the manner meant for normal threads.
- Being difficult or unsafe to call allocation/locking APIs that may block.
- Other interrupt sources or preemption potentially being restricted by priority/mask levels.
- Long handlers increasing latency for other events.

Exact rules depend on the OS, architecture, and **handler context**. On typical Linux, a hard IRQ handler differs from a **threaded IRQ**; you should not apply every hard-IRQ restriction to a handler that has been moved to a thread.

### 12.3. Deferred Processing

```mermaid
flowchart LR
    IRQ["Hard IRQ entry"] --> FAST["Acknowledge / minimal recording"]
    FAST --> QUEUE["Push follow-up work to deferred mechanism"]
    QUEUE --> WORK["Thread/worker/softirq or suitable mechanism"]
    WORK --> WAKE["Update state / wake consumer"]
```

Systems have many terms: *top half/bottom half*, softirq, tasklet, workqueue, threaded interrupt, DPC (deferred procedure call)... They are **not completely equivalent** in sleepability or priority; API names should not be conflated across OSes.

### 12.4. Handler and Worker Pseudocode

```text
on_interrupt():
    status = device.read_status()
    if status indicates relevant event:
        acknowledge_interrupt_according_to_device_protocol()
        queue_deferred_work()
    return_from_interrupt()

deferred_worker():
    while work_available_and_within_budget:
        process_completed_descriptors()
    notify_waiting_consumer_if_needed()
```

This is **pseudocode**, not runnable driver code: registers, barriers, memory ordering, acknowledgment sequence, and queue APIs must be implemented per device/OS documentation.

### 12.5. Why Can Race Conditions Arise?

Handlers and workers can interleave or run on multiple cores, accessing the same queues/descriptors. For example:

1. The worker checks and sees the queue is empty.
2. The device writes another completion and raises an interrupt.
3. The handler signals there is work, while the worker is about to disable notifications.
4. If the check/update operations are not synchronized properly, a notification can be **lost**.

Avoiding bugs requires a **state protocol and memory ordering** matching the hardware/driver, not just adding an ad-hoc Boolean variable.

## 13. Interrupt Masking, Priority, and Nested Interrupts

Not every interrupt is serviced the instant a source asserts a signal. The CPU/controller enforces rules on:

- **Masking:** certain sources can be temporarily blocked/disabled from delivery.
- **Priority:** precedence among pending events.
- **Pending state:** an event is latched to be handled when conditions allow.
- **Nesting:** a running handler can be interrupted by another higher-priority event per architecture/OS rules.

### 13.1. Masking Does Not Mean Deleting Events

Depending on the controller, a masked IRQ may still be recorded as pending for later handling; in other mechanisms, re-reporting depends on device state and signaling type. You cannot infer that "masking for 10 ms loses all events" or "you are guaranteed to receive exactly 10 events after unmasking."

### 13.2. Edge-Triggered vs. Level-Triggered

Two common mechanisms:

- **Edge-triggered:** detects a **state transition** of the signal.
- **Level-triggered:** the interrupt source is considered requesting service as long as the **signal level remains asserted**.

Design consequences:

- With level-triggered interrupts, if the handler does not clear the condition keeping the signal asserted, the interrupt may keep firing.
- With edge-triggered interrupts, if the handling/state-saving procedure is flawed, a transition can be missed.

Devices using MSI behave differently from traditional physical signal wires, so not every IRQ should be simplified to a rising-edge/level electrical pin.

### 13.3. Interrupt Storm

An **interrupt storm** is a situation where an excessive number of interrupts or abnormally repeated interrupt source triggers cause the CPU to spend too much time servicing IRQs. Causes may include:

- A device continuously reporting a condition that has not been properly acknowledged.
- Extremely high I/O load without batching mechanisms.
- A driver handling signal semantics or queues incorrectly.
- Hardware or configuration errors.

Responses should be evidence-based: inspect IRQ rates, sources/interrupts, driver logs, coalescing, and device state. Blindly disabling interrupts can break I/O processing.

### 13.4. Non-Maskable Interrupts and Critical Events

Some architectures have **NMI** (*non-maskable interrupt*) or high-severity error events that are not subject to the same masking rules as regular IRQs. These events are typically reserved for special-priority situations.

The name "non-maskable" does not mean **any NMI code is safe to perform arbitrary operations**; execution context is even more restricted and architecture-dependent.

## 14. Interrupt Latency and Real-Time Constraints

To evaluate whether a system responds on time, several quantities must be distinguished:

- **Interrupt latency:** time from when an event becomes eligible until the CPU starts the corresponding handler, per a specific measurement definition.
- **Handler execution time:** time spent executing the corresponding handler work.
- **Wakeup/scheduling latency:** time from when a task is woken until it actually runs.
- **End-to-end response time:** time from the physical event until the application completes the required reaction.

An approximate decomposition model:

\[
T_{\text{response}}
=T_{\text{irq-latency}}
+T_{\text{kernel-work}}
+T_{\text{queue/wakeup}}
+T_{\text{app-work}},
\]

where terms may overlap or be measured at different points depending on architecture. This is an **analytical decomposition model**, not an exact formula for every application.

### 14.1. Low Average Is Not Enough for Hard Deadlines

A system with 0.1 ms average latency that occasionally pauses for 500 ms may fail to meet a device-control requirement to respond within 2 ms.

For real-time systems, one must examine:

- **Worst-case** latency under the defined model/conditions.
- Priority rules and non-preemptible regions.
- Possibility of a high-priority task being blocked by a lower-priority lock or resource.
- Interrupt masking, nesting, and handler duration.
- Amount of work deferred to tasks.

### 14.2. Priority Inversion

A high-priority task needs a lock held by a low-priority task. Meanwhile, a medium-priority task occupies the CPU, preventing the low-priority task from running to release the lock. As a result, the high-priority task waits a long time despite relatively little compute work.

This is **priority inversion**, which may require techniques like **priority inheritance** in suitable systems. High-priority interrupts **do not automatically solve** task lock-waiting relationships.

### 14.3. Interrupt Affinity and Multiple Cores

On multicore systems, the OS/controller can route certain interrupt sources to a specific core or group of cores (*interrupt affinity*). Choosing a sensible distribution can improve locality/caching and load balancing; a poor choice can overload a single core.

However, setting affinity is a practical system performance decision—there is no universally best "one core per IRQ" configuration.

## 15. Operating System Events: From IRQ to Waitable Objects

Normal applications do not receive **hardware IRQs directly**. Operating systems build abstractions so programs can wait on conditions such as:

- A file descriptor being readable/writable without blocking under current conditions.
- Completion of an I/O task.
- A timer expiring.
- A child process changing state.
- Arrival of a synchronization event or message.

### 15.1. The Kernel Can Wake a Process, Not Run Application Callbacks in an ISR

An example path:

```text
Network card gets a new packet
       |
       v
Hardware/driver runs interrupt or completion mechanism
       |
       v
Network stack places data into socket receive queue
       |
       v
Kernel marks socket readable / wakes waiters
       |
       v
Scheduler runs the user process
       |
       v
Runtime/event loop invokes application handler
```

Between the IRQ and the callback there may be **queues, protocol stacks, scheduler decisions, context switches, and waiting time**. An application callback should not be thought of as "an ISR written in Python."

### 15.2. Readiness Differs from Completion

- **Readiness:** notifies that an I/O object currently meets conditions for an operation, e.g., a socket **can be read** without waiting indefinitely at the time of observation. It **does not guarantee** that a single read call always retrieves an entire application message.
- **Completion:** notifies that a previously submitted I/O request has **finished or returned a result/error**.

An API may use readiness, completion, or a combination. Mechanisms such as `select`, `poll`, `epoll`, `kqueue`, IOCP, and many other I/O APIs have distinct semantics and should not be conflated.

### 15.3. Level-Triggered and Edge-Triggered in Readiness APIs

Some readiness APIs may support:

- **Level-triggered:** keeps reporting while the condition remains true.
- **Edge-triggered:** reports when state transitions to ready according to API rules.

This is **application-API-level terminology**, conceptually related to hardware signaling but **not synonymous** with a device's IRQ edge/level configuration.

In edge-triggered APIs, programmers typically must read/write until reaching a "not ready" condition as instructed so as not to leave unread data sitting in the queue. Specific rules belong to the API documentation.

## 16. Event Loop: Reacting to Events Within a Program

An **event loop** is a dispatching loop:

1. Check for ready tasks/callbacks.
2. Wait for or receive I/O/timer notifications if no suitable work is ready.
3. Pick and execute one callback/coroutine step.
4. Update queue state and repeat.

```mermaid
flowchart TD
    A["Event loop"] --> B{"Ready callback/task?"}
    B -->|Yes| C["Execute one unit of work"]
    C --> A
    B -->|No| D["Wait for I/O, timer, or notification"]
    D --> E["Mark event ready"]
    E --> A
```

### 16.1. Simple Event Loop Simulation in Python

```python
from collections import deque
from collections.abc import Callable


def run_events(actions: list[Callable[[], None]]) -> None:
    queue = deque(actions)
    while queue:
        callback = queue.popleft()
        callback()


events: list[str] = []


def on_key() -> None:
    events.append("KEY")


def on_network() -> None:
    events.append("NETWORK")


run_events([on_key, on_network])
assert events == ["KEY", "NETWORK"]
```

This is only a **callback queue simulation**: it has no sleep, I/O multiplexing, timers, scheduler, cancellation, or multithreading. The goal is to see that a callback is called because **it sits in a software queue**, not because the CPU jumps straight into a Python function whenever a device sends an IRQ.

### 16.2. Callbacks May Run on the Event Loop's Thread

In many GUI/async frameworks, callbacks execute on an **event-loop thread**. If one callback performs synchronous computation for too long, other events must wait.

```python
def slow_callback() -> None:
    total = 0
    for i in range(5_000_000):
        total += i
    # Does not yield scheduling control to the event loop during this loop.
```

Hardware events can still be received and buffered by the kernel, but **the UI or other coroutines may not be processed in time** if the event loop is blocked inside a callback.

### 16.3. Event Queues Can Fill Up

If incoming event rates exceed callback processing rates, queues can grow or start dropping/coalescing events according to policy. This is the problem of **backpressure**.

An event arriving "once" does not guarantee the application receives all of them, in the desired order, or without duplicates. When messages carry business meaning, **delivery guarantees**, event IDs, retries, and idempotency must be defined by the protocol.

## 17. `async/await` Is Not an Enable/Disable-Interrupt Statement

In Python and many languages, `async/await` is a model for organizing **coroutines** and coordinating waiting for results. It does not create new hardware interrupts for each `await`.

### 17.1. `asyncio` Example with Runtime Timers

```python
import asyncio


async def job(name: str, delay: float) -> str:
    await asyncio.sleep(delay)
    return name


async def main() -> list[str]:
    results = await asyncio.gather(
        job("A", 0.01),
        job("B", 0.02),
    )
    return results


assert asyncio.run(main()) == ["A", "B"]
```

`asyncio.sleep` allows a coroutine to temporarily yield scheduling control so the event loop can handle other work until the runtime timer is due. **There is no guarantee that every `await` makes a system call or generates an IRQ**, and actual sleep duration may exceed the requested delay.

### 17.2. Coroutines and Threads Differ

- **Coroutine:** a unit of work that can suspend/resume at points permitted by the async model; typically scheduled by an event loop.
- **OS thread:** an execution context that can be assigned CPU time and preempted at appropriate points by the kernel scheduler.

An event loop can run in one thread, or multiple threads can own separate event loops depending on the framework. **Multiple coroutines** do not automatically mean **parallel execution across multiple cores**.

### 17.3. `await` Does Not Make Surrounding Code Atomic

```python
import asyncio


async def update_balance(state: dict[str, int]) -> None:
    value = state["balance"]
    await asyncio.sleep(0)
    state["balance"] = value + 1
```

If two coroutines call this function on the same `state`, both can read the old value before `await` and both write `value + 1`, causing a **lost update**. This is a coroutine-level race example.

Solutions may include async locks, sequential execution via a single owner, or conditional database updates depending on the source of state. **Asynchrony does not eliminate synchronization problems**.

### 17.4. I/O Events and Hardware May Not Have a One-to-One Relationship

An async runtime may:

- Use kernel readiness/completion APIs.
- Use a thread pool for a class of blocking operations.
- Use software timers.
- Schedule callbacks directly in a queue.

You cannot infer from a function name `await something()` that **a corresponding IRQ** exists underneath, or that all async code avoids blocking I/O if a library is implemented improperly.

## 18. Process Signals: OS-Level Notifications, Not Identical to IRQs

On Unix-like systems, a **signal** is a notification mechanism sent to a process/thread about certain events or requests. For example, `SIGINT` typically appears when a user requests interrupting a program from a terminal; `SIGTERM` is commonly used to request controlled termination.

### 18.1. A Signal Source Is Not Necessarily a Device Interrupt

A signal can be generated by:

- Terminal/user actions per driver rules.
- Another process sending a signal with appropriate permissions.
- The kernel detecting an error condition or process-related event.
- A timer API or OS mechanism.

Thus **signals are OS control objects**, not CPU IRQ vectors themselves. Nor is a signal guaranteed to appear the instant a device raises a related interrupt.

### 18.2. Python Handler for `SIGINT`

```python
import signal


stop_requested = False


def handle_sigint(signum, frame) -> None:
    global stop_requested
    stop_requested = True


# Illustrative example; do not install a signal handler merely when reading docs.
# signal.signal(signal.SIGINT, handle_sigint)
```

In CPython, Python-level signal handlers have a mechanism checked/executed by the runtime at appropriate points, typically on the main thread of the main interpreter. **A Python handler function cannot be treated as a hard-IRQ ISR running directly at the device's electrical timing**.

### 18.3. Signal Handler Rules Depend on Environment

In C/POSIX code, asynchronous signal handlers face strict restrictions on safe operations (*async-signal-safe*). Arbitrary library calls, allocations, or locks should not be called inside a signal handler.

Python has its own signal model, distinct from low-level C handlers. When needing to stop a program safely, a good approach is usually to **flag a stop request and perform cleanup in an appropriate control loop**, rather than doing complex I/O directly inside the signal handler.

### 18.4. Not All User/Error Notifications Are Signals

Windows has mechanisms such as structured exception handling and its own notification/control APIs. JavaScript operations in browsers may receive an `AbortSignal`, but `AbortSignal` is neither POSIX `SIGINT` nor a CPU interrupt.

**Similar names do not create the same guarantees around timing, threads, or cleanup.**

## 19. Language Exceptions vs. CPU Exceptions

A program can use `try/except`, `try/catch`, or `Result`/`Either` patterns to model errors. They normally run **on runtime/language semantics**, not necessarily tied directly to a hardware-raised exception.

### 19.1. Runtime Exceptions

```python
def parse_quantity(text: str) -> int:
    value = int(text)
    if value < 1:
        raise ValueError("Số lượng phải dương")
    return value


try:
    result = parse_quantity("khong-hop-le")
except ValueError:
    result = None

assert result is None
```

`int("khong-hop-le")` is handled by the library runtime and raises `ValueError` under Python rules. There is no need to assume the CPU had to raise a fault.

### 19.2. Hardware Faults Can Be Translated Into Signals or OS-Level Exceptions

A native instruction accessing invalid memory can generate a CPU exception; the OS then decides to deliver a signal or route to an appropriate exception mechanism. Depending on the environment, a runtime may use certain mechanisms to handle special situations, but **there is no simple mapping**:

```text
Every CPU exception  <=>  a Python Exception object
```

For example, a segmentation fault in native code is normally **not** recovered by Python's `except ValueError` or `except Exception`. The program may be terminated by the OS.

### 19.3. Do Not Use Exception Handlers as a Substitute for Domain Validation

A function processing a book-borrowing order should check quantity, permissions, and inventory before writing to the DB. Catching every exception and returning "success" hides errors and can corrupt data.

Validating **types, values, permissions, and business invariants** belongs to the application layer; CPU fault mechanisms primarily protect/recover execution-level violations and conditions.

## 20. From Keyboard to a UI Event

Let us trace a general scenario:

1. The user presses a key.
2. The keyboard controller or peripheral interface records the input data.
3. The operating system receives the device notification via the appropriate hardware/driver mechanism.
4. The driver feeds data into the OS input layer, possibly via buffers/queues.
5. The window system or UI library converts the information into a **key event**.
6. The application receives the event via the event loop and invokes a callback.

```text
Physical key
    |
    v
Device / controller / driver
    |
    v
Kernel input subsystem
    |
    v
Window system / UI framework
    |
    v
Application event queue
    |
    v
on_key_pressed(...)
```

### 20.1. Why Does a Character Not Equal a Hardware Code?

A physical key may produce information such as a scan code; converting it to a character also depends on keyboard layout, key combinations, input methods, dead keys, IME, and language settings.

Therefore, applications need to distinguish **physical key events** from **text input events**. Do not handle Unicode input by assuming "one IRQ = one UTF-8 character."

### 20.2. Callbacks Can Lag Behind Physical Events

If the event loop is running a heavy task or the UI thread is blocked, the event has already been recorded by the OS yet the callback still has not executed. This is an **application latency** bug, not necessarily meaning the hardware failed to raise an interrupt.

When designing UX, avoid long computation on the UI thread and provide appropriate feedback or event throttling.

## 21. From Network Packet to Application Handler

A TCP server receives data:

```mermaid
flowchart TD
    W["Packet enters NIC"] --> N["NIC receives data / buffer / DMA"]
    N --> IRQ["Device notification, interrupt, or batch processing"]
    IRQ --> D["Driver and network stack"]
    D --> S["Socket receive buffer and read state"]
    S --> R["Readiness/completion provided by kernel"]
    R --> L["Runtime / event loop / worker"]
    L --> H["Handle request in application"]
```

### 21.1. TCP Is a Byte Stream, Not "One Request per IRQ"

One HTTP request can span multiple TCP segments; one `recv` call may return part of a request or multiple bytes belonging to multiple application messages. Message framing is determined by HTTP or the application protocol.

You cannot write a correct network system using the rule "receive one IRQ, handle one request."

### 21.2. Lower-Layer Failures and Upper-Layer Reactions

Errors can occur at many layers:

- The NIC/driver may report a device error.
- The network stack may drop packets or perform retransmission.
- The socket API may report timeout, reset, or closed state.
- The HTTP parser may report malformed request syntax.
- The application may deny permissions or reject invalid business data.

That "the CPU accepted the interrupt successfully" **does not guarantee** the application request succeeds. The system must report errors at the proper layer and use an appropriate retry/idempotency strategy.

### 21.3. Backpressure in Network Services

If a server receives faster than it can process, buffers and queues can grow. Protections include limiting active connections/in-flight requests, limiting payload size, timeouts, throttling reads, and regulating work dispatch.

Those are decisions of the **kernel, runtime, and application**, not something a single IRQ handler can solve.

## 22. Combining Events with Databases: When Is Consistency Needed?

Suppose a server handles a "borrow book" event when receiving an HTTP request. We must distinguish:

- NIC IRQ: device notification that data/completion exists.
- Socket readable: kernel informing the application of an I/O condition.
- HTTP request: framework has parsed the message.
- Domain event `BookBorrowed`: business state has validly changed per rules.
- Message-broker event: a notification that can be sent after the transaction confirms.

### 22.1. Technical Events Are Not Business Events

An I/O completion IRQ does not prove "book borrowed successfully." Only after verifying permissions, stock, and completing state updates preserving invariants is there a basis to emit a business event.

### 22.2. Do Not Emit a "Succeeded" Business Event Before Durable Commit

If the application sends a "book borrowed" notification before the DB commits, and the commit later fails, other systems may trust an event that was never confirmed.

In distributed systems, mechanisms such as **transactional outbox**, idempotency keys, or recovery workflows may be needed depending on consistency specifications. Those mechanisms address **business event correctness**, not whether the CPU serviced an IRQ fast or slowly.

### 22.3. Retries Must Account for Duplicate Processing

A message may be resent due to a timeout even though the previous operation succeeded. If the server creates another loan record every time it receives the message, data can be duplicated.

Event types and delivery mechanisms must specify **idempotency, ordering, deduplication records, and delivery guarantees**. Being reactive to events does not automatically mean processing exactly once.

## 23. Timeline: From IRQ to Application

To avoid vague statements like "the event happens immediately," let us define time milestones:

```text
t0  Device has new data
 |
t1  CPU accepts eligible interrupt
 |
t2  Handler starts; driver handles minimal state
 |
t3  Kernel places data/condition into I/O queue
 |
t4  Waiting process is marked runnable
 |
t5  Scheduler actually runs that process
 |
t6  Event loop receives notification and dispatches callback
 |
t7  Callback finishes application processing
```

Not every path has all these steps: there may be no IRQ on the path the application observes, polling may be used, and some steps may overlap across multiple cores. This model simply helps ask **measurement questions at the right places**.

### 23.1. Latency from Device to IRQ

\[
\Delta_{\text{irq}}=t_1-t_0
\]

This latency can relate to interrupt masking, priority, controller arbitration, or device coalescing settings.

### 23.2. Latency from Kernel to Task

\[
\Delta_{\text{schedule}}=t_5-t_4.
\]

If the kernel has woken the task yet it does not run immediately due to priorities, CPU load, or cgroup/scheduling policies, optimizing the ISR will not necessarily fix the main cause.

### 23.3. Latency Due to a Busy Event Loop

\[
\Delta_{\text{app-queue}}=t_6-t_5
\]

according to specific timestamp instrumentation. If the event-loop thread is running a very long synchronous callback, the application task can be delayed even though the kernel already gave the thread CPU time earlier.

### 23.4. End-to-End Latency

\[
\Delta_{\text{total}}=t_7-t_0.
\]

Measuring total time without intermediate milestones tells you **there is a problem**, but makes it hard to tell whether the issue is in IRQ, driver, scheduler, network, or application code.

When collecting timestamps from different components, you must consider **clock synchronization, resolution, and measurement error**. You cannot arbitrarily add or subtract timestamps from different machines unless clocks share a compatible convention.

## 24. Simulating an Event Chain in Python

A few lines of user-space Python cannot be turned into a real hardware ISR. We only simulate **the queues and state transitions** to check our reasoning.

### 24.1. Simple Model: Controller, Kernel Queue, and Application

```python
from collections import deque
from dataclasses import dataclass, field


@dataclass
class ToyComputer:
    pending_irqs: deque[str] = field(default_factory=deque)
    ready_events: deque[str] = field(default_factory=deque)
    log: list[str] = field(default_factory=list)

    def device_raise_irq(self, kind: str) -> None:
        self.pending_irqs.append(kind)
        self.log.append(f"device:{kind}")

    def service_irq(self) -> bool:
        if not self.pending_irqs:
            return False
        kind = self.pending_irqs.popleft()
        self.log.append(f"kernel:handle:{kind}")
        self.ready_events.append(kind)
        return True

    def dispatch_app_event(self) -> bool:
        if not self.ready_events:
            return False
        kind = self.ready_events.popleft()
        self.log.append(f"app:handle:{kind}")
        return True


computer = ToyComputer()
computer.device_raise_irq("KEY")
computer.device_raise_irq("NETWORK")

assert computer.service_irq() is True
assert computer.service_irq() is True
assert computer.service_irq() is False

assert computer.dispatch_app_event() is True
assert computer.dispatch_app_event() is True
assert computer.dispatch_app_event() is False

assert computer.log == [
    "device:KEY",
    "device:NETWORK",
    "kernel:handle:KEY",
    "kernel:handle:NETWORK",
    "app:handle:KEY",
    "app:handle:NETWORK",
]
```

What the example intentionally illustrates:

1. **A device event being recorded** does not mean the application has handled it.
2. **Multiple notifications** can accumulate before dispatching.
3. The kernel queue and app queue can progress at different rates.

Things the model **does not simulate**: interrupt masks/priorities, precise CPU state, DMA, real drivers, OS scheduler, multicores, lost/coalesced signals, physical timing, or backpressure.

### 24.2. Adding Priority Assumptions to Reason About

Suppose we modify the model to prioritize `TIMER` over `NETWORK`. When multiple IRQs are pending, processing order may no longer be FIFO. That is not "losing events" if both are eventually handled, but it can cause **starvation** for lower-priority events if the high-priority source stays busy continuously.

In real hardware, priority mechanisms also depend on masks, nesting, affinity, and CPU state. You should not treat a `priority_queue` in a simulation as proof that a specific architecture handles interrupts that exact way.

### 24.3. Why Are Simple Models Useful?

They let us test **invariants**:

- Only dispatch application events that have already been placed in the queue by the kernel.
- In a non-coalescing FIFO model, the number of dispatched events never exceeds the number handled.
- Once everything is processed, both queues become empty.

If you want to simulate **coalescible** events, you must update the counting invariants to match the new policy. A good model is one that states explicitly **what is assumed**, rather than pretending to imitate all hardware.

## 25. Common Bugs in Event-Handling Design

### 25.1. Wasteful Busy-Waiting

```python
# Risky idea when there is no sleep/backoff:
# while not work_ready():
#     pass
```

A tight polling loop can keep the CPU busy even when there is no work. For typical applications, waiting via condition variables, blocking I/O, or an event loop is more efficient. However, in ultra-low-latency systems, **busy polling can be an intentional choice**, so it must be evaluated per workload.

### 25.2. Handler Taking Too Long

If an ISR spends time running long algorithms or waiting for I/O, other prioritized events can be delayed. Where supported by the OS, long work should be offloaded to a worker/thread following the **proper context and API constraints**.

### 25.3. Forgetting to Acknowledge an Interrupt

For a specific device/IRQ type, if the source is not acknowledged/cleared in the proper order, the controller may keep asserting the interrupt. This can lead to an interrupt storm or delay other sources.

**There is no standard acknowledgment sequence for all devices.** You must rely on datasheets, drivers, and interrupt-controller APIs.

### 25.4. Masking Interrupt Sources Too Long

Masking for too long can raise processing latency and overflow buffers; with edge-triggered signaling or specific controllers, notifications can be missed if the protocol does not latch full state.

Conversely, unmasking too early while shared data is inconsistent can create races. You must determine the protocol's **safe recovery point**.

### 25.5. Calling Sleepable APIs in Hard IRQ Context

In systems with restrictions against sleeping in hard IRQ context, waiting on a sleeping mutex or performing blocking operations is a severe error. Work requiring waiting must be moved to an appropriate **thread/worker**.

Do not apply one blanket rule to all RTOSes and IRQ paths; read the context contract of the corresponding kernel.

### 25.6. Confusing an Event with a Single Complete State

A `SOCKET_READABLE` event is a condition notification, not a guarantee that a complete HTTP message is waiting. If a parser assumes every notification carries an entire request, it may mis-handle data split across multiple reads.

Protocol **buffering and framing** must be used.

### 25.7. Synchronous Callbacks Blocking the Event Loop

A UI handler performing long computation can make the application unresponsive. Even though the OS still receives IRQs, the application software fails to dispatch in time.

Solutions include breaking up work, using worker threads/processes where appropriate, or offloading computation without blocking the event loop while ensuring proper result synchronization.

### 25.8. Wakeup Races

A worker checks "no work" and goes to sleep; right before it sleeps, a handler signals work, but the notification is not recorded properly. The worker may sleep forever even though the queue is non-empty.

Primitives like condition variables, atomics, `eventfd`, or wakeup APIs have **protocols to avoid lost wakeups**, requiring state checks and sleep/wake to be coordinated correctly.

### 25.9. Duplicate or Lost Notifications

In messaging systems, a broker may resend after a timeout. Receiving an event **does not guarantee exactly-once processing**. When side effects cannot be repeated arbitrarily, request identifiers, idempotency, and result-recording strategies are needed.

### 25.10. Lumping "Interrupt," "Signal," "Exception," and "Event" Together

A design saying "any exception must be retried" is risky:

- A valid page fault can be resolved by the kernel.
- An invalid-permission access fault may lead to process termination.
- A Python `ValueError` may indicate invalid input.
- A network timeout may have a retry policy.
- A termination signal requires cleanup.

These cases differ in **origin, recoverability, and ownership**. They must be classified at the right layer.

## 26. Observing and Debugging on Real Systems

When an application "does not receive events," you should not start by raising IRQ priority without evidence.

### 26.1. Layers to Observe

| Layer | Question | Examples of useful data |
| --- | --- | --- |
| Hardware | Did the device record data or completion status? | Device counters, queue state. |
| Interrupt controller / CPU | Was the IRQ received and routed to a core? | IRQ counters, affinity, masking. |
| Kernel / driver | Did the handler process, acknowledge, and queue work to a worker? | Driver logs, event traces, queue depth. |
| Scheduler | Was the waiting task woken, and how long until it ran? | Wakeup/scheduling latency, run queue. |
| Runtime / event loop | Was the callback queued and dispatched? | Event-loop lag, pending tasks, callback duration. |
| Application | Did event handling match data and contract? | Trace IDs, request metrics, processing results. |
| Storage / DB | Did the business event commit and record properly? | Transaction logs, idempotency records. |

### 26.2. Distinguishing Certain Metrics

- **IRQ count:** number of times an IRQ type was recorded per the measurement source, not the number of requests.
- **CPU utilization:** percentage of busy CPU time; does not separate user/kernel/IRQ unless metrics are broken down.
- **Interrupt rate:** can change due to batching/coalescing; does not imply the device is handling less data.
- **Event-loop lag:** callback dispatch delay; can be high even when the CPU is not continuously handling IRQs.
- **End-to-end latency:** spans multiple layers; must be tied to clear milestones and clocks.

### 26.3. Symptoms That Often Suggest Causes

| Symptom | Possibilities to investigate | Do not jump to conclusions |
| --- | --- | --- |
| IRQs rising rapidly, low app throughput. | Interrupt storm, many small interrupts, faulty driver queue, or app not consuming. | "CPU is definitely too weak." |
| Low IRQs, high network throughput. | Interrupt coalescing, batching, DMA, periodic polling. | "Device is not reporting events." |
| Socket readable, but HTTP parse has no request yet. | Incomplete bytes/framing; need to read more. | "Kernel lost data." |
| Timer due, but callback delayed. | Event loop blocked, scheduler lag, backlog of work. | "Hardware clock is broken." |
| Page faults increase when scanning a large array. | Demand paging, working set, page cache, low RAM. | "Every fault is an invalid access." |
| App crashes with SIGSEGV. | Invalid native access, memory corruption, page permissions. | "Python's exception handler caught it." |

### 26.4. OS-Dependent Tools

On Linux, tools/mechanisms such as `/proc/interrupts`, ftrace/tracepoints, perf, eBPF, or scheduler statistics can provide suitable views. Windows and other OSes have corresponding observation tools.

These are **examples of tool categories**, not a single measurement command valid on every version and configuration. Appropriate permissions, awareness of tracing overhead, and reading actual API documentation are needed before drawing conclusions.

### 26.5. Do Not Forget Measurement Errors

If device, kernel, and application timestamps use different clocks or sampling frequencies, concluding "kernel lost 10 ms" might just be a measurement flaw.

A performance report should record:

- Load conditions, machine/OS/runtime.
- Start/end milestones and measurement units.
- Clock used to compute intervals.
- Latency distribution (median, percentiles, worst observed), not just average.
- Outlier handling and tracing overhead.

## 27. Synthesis Problem: Server Receives Data, Updates Inventory, and Responds

Suppose a system has a service receiving book-borrowing commands over HTTP. A user sends a request and expects a response within a deadline.

### 27.1. A Possible Path

```mermaid
flowchart TD
    A["Client sends HTTP request"] --> B["NIC receives packet / DMA"]
    B --> C["Interrupt, batching, or polling"]
    C --> D["Driver + TCP/IP stack"]
    D --> E["Socket readable / completion"]
    E --> F["Event loop / worker"]
    F --> G["Parse and validate request"]
    G --> H{"Authorized and in stock?"}
    H -->|No| I["Return business error"]
    H -->|Yes| J["Conditional update transaction"]
    J --> K{"Commit succeeded?"}
    K -->|No| L["Rollback / error handling"]
    K -->|Yes| M["Record business event"]
    M --> N["Return response"]
```

The diagram shows **one hypothetical path**; it does not mean every HTTP library must use exactly one IRQ, one transaction, or one event loop.

### 27.2. Classifying Five Events

1. **NIC signals data arrival:** device-level event.
2. **Kernel notifies socket readable:** OS-level event/condition.
3. **Framework invokes HTTP handler:** runtime/application-level event.
4. **DB updates inventory successfully:** transaction outcome.
5. **`BookBorrowed` is published:** business event, valid only after commit guarantees are satisfied per design.

They have **different trigger conditions**. If the application fails after step 3, you cannot conclude steps 4–5 happened.

### 27.3. Failure Branches to Account For

- Packet arrives, but the network stack rejects it or times out.
- Socket has data, but HTTP payload is incomplete or malformed.
- Request is well-formed, but the account lacks permissions.
- Inventory is readable, but two requests contend for the last copy.
- Transaction fails after pure computation already succeeded.
- Response is partially sent, then the connection closes.
- Client retries after seeing no response, even though the transaction committed.

### 27.4. Consistency Constraints

An example invariant:

\[
\text{available}\ge0
\]

and the number of open loan records must not exceed the number of lendable physical copies, according to the chosen data model. The application must enforce this **inside the authoritative operation**, rather than expecting the event loop or interrupt controller to validate business rules automatically.

### 27.5. Layered Testing Opportunities

| Test scope | What it verifies |
| --- | --- |
| Parser/logic unit tests | Valid/invalid inputs, quantity and permission checks. |
| Driver/OS integration | Proper I/O completion path, queues, timeouts, and wakeups. |
| API integration | Multi-part payloads, large requests, early connection closes. |
| DB concurrency tests | Two users borrowing the last copy simultaneously; verifying invariants. |
| End-to-end latency | Processing milestones and latency distribution under load. |
| Recovery/retry | Retries do not create duplicate loans; handling uncertain commit outcomes. |

Key point: **a working IRQ handler** does not prove the service processes requests correctly; **passing API tests** does not replace proper lower-layer driver/OS design.

## 28. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "An interrupt is an ordinary function call." | The CPU uses a special control-transfer path, saving state/privileges per architecture; function calls follow normal ABI/syntax. |
| "All interrupts are caused by external devices." | There are synchronous exceptions, intentional traps, and differing architectural terms; identify the source. |
| "Interrupt and processor exception mean the same thing on every architecture." | Classification and terminology differ across x86, ARM, RISC-V, and OSes. |
| "The CPU always saves all registers immediately when an IRQ arrives." | The CPU saves the architecture-defined state; the rest may be saved by entry code/handler. |
| "After an interrupt, execution always resumes at the very next instruction." | Faults may retry the instruction; traps may return after it; timers may lead to another task. |
| "A page fault always causes a crash." | Demand paging/COW can be handled by the kernel and the instruction retried. |
| "A TLB miss is always a page fault." | A TLB miss can be resolved by hardware via a page-table walk without trapping to the OS page-fault handler. |
| "A system call is an IRQ from the network card." | A system call is an intentional entry from an application into the kernel, distinct from hardware notification sources. |
| "Entering the kernel means a context switch happened." | The kernel can execute on behalf of the current task and return to that same task. |
| "A timer interrupt always switches processes." | The scheduler may keep the current task; policy and runnable state decide. |
| "One IRQ = one packet = one HTTP request." | NIC/driver coalescing and batching exist; TCP is a byte stream, HTTP is a higher-layer protocol. |
| "DMA replaces interrupts." | DMA moves data; interrupts can signal completion. Both can be used together. |
| "No IRQs means the device has no I/O." | Drivers may poll or use completion/batching mechanisms. |
| "Masking an IRQ deletes all events." | Pending behavior and edge/level semantics depend on controller/device. |
| "Every ISR can sleep and call the same APIs as a worker." | Hard IRQ context on many OSes forbids blocking; threaded IRQs/workers have their own rules. |
| "More interrupts means higher throughput." | Interrupt storms/overhead can reduce throughput; measure real data. |
| "High-priority IRQs guarantee application deadlines." | Wakeup/scheduling latency, event loops, locks, I/O, and business logic still remain. |
| "An event-loop callback runs the instant a device raises an IRQ." | Multiple layers—kernel, queues, scheduler, runtime—lie in between. |
| "`await` creates a hardware interrupt." | `await` is coroutine/scheduling syntax; runtimes have many wakeup sources. |
| "`async` always means parallel execution on multiple cores." | Concurrency does not automatically mean parallel CPU execution. |
| "One `recv` returns a complete HTTP message." | TCP is a stream; a parser/buffer/framing is needed. |
| "A POSIX signal is the same object as an IRQ vector." | Signals are an OS notification interface to processes/threads; sources vary widely. |
| "Any Python `except` catches hardware faults." | Many CPU/native errors are handled by the kernel or result in signals/process termination outside normal Python exceptions. |
| "Event-handling failures only come from hardware." | They can stem from data validation, DB transactions, races, retries, and application state. |
| "Event counts equal handler call counts at every layer." | Coalescing, retries, filtering, and scheduling create non-one-to-one ratios. |
| "An acknowledged interrupt means the business transaction committed." | Commit conditions, permissions, and consistency are handled at the business/DB layer. |
| "Low average latency guarantees real-time deadlines." | Deadlines require examining worst-case under assumptions, jitter, and delay sources. |

## 29. Practice Exercises and Solutions

### Exercise 1 — Distinguishing Interrupts and Synchronous Exceptions

Identify the typical event category: (a) network card signals data; (b) instruction accesses a page not present; (c) program performs a syscall; (d) UI callback receives a click.

**Answer:** (a) hardware/IRQ source or device notification mechanism; (b) synchronous exception, likely a page fault; (c) intentional entry into the kernel; (d) application event. These mechanisms can form a chain, but they are not identical.

### Exercise 2 — Return Scope After a Fault

The CPU detects a page fault while executing an instruction that reads a valid virtual address whose page is not yet in RAM. If the kernel successfully allocates/loads the page, how does the program continue?

**Answer:** in a recoverable fault model, the kernel updates the mapping and returns to **retry the faulting instruction** per the architectural mechanism, rather than skipping the read instruction.

### Exercise 3 — Which Page Fault Is Unrecoverable?

Two cases: (1) a valid page under demand paging; (2) a program attempts to write to a write-protected memory region with no valid recovery mechanism. Which case can continue normally?

**Solution guide:** (1) can be handled by the kernel if resources permit. (2) is normally disallowed; the OS may report an error or terminate the process. The decision depends on **mapping state and permissions**, not just the event name "page fault."

### Exercise 4 — Page Fault vs. TLB Miss

A virtual address has a valid mapping, but its translation is not in the TLB. Does the operating system necessarily receive a page fault?

**Answer:** no. On many CPUs, a TLB miss is resolved by hardware via a page-table walk; only when page/permission conditions violate architectural rules is the corresponding fault raised.

### Exercise 5 — Mode Switch vs. Process Switch

A program calls `read`, and the kernel already has the data in buffer cache and returns very quickly. Must a context switch from process A to process B happen?

**Answer:** no. A user–kernel transition can occur and return to the same task A without switching tasks. If I/O must wait, the kernel can block A and schedule another task.

### Exercise 6 — Why Not Attribute "All Exceptions" to `try/except`?

A Python program raises `ValueError` when converting a non-numeric string. Another native library accesses an invalid address and is terminated by the OS. Do they follow the same handling path?

**Answer:** not necessarily. `ValueError` belongs to Python's exception mechanism. A native error can start from a CPU fault and be turned by the OS into a process-level signal/exception; `except ValueError` is not a general shield against native memory errors.

### Exercise 7 — Does a Timer Interrupt Always Cause Preemption?

Task A is running when a timer expires. The kernel handles the timer and decides to resume A. Is this valid?

**Answer:** yes. The timer brings control into the kernel, while the scheduler decides which task runs next. Not every tick means a task switch.

### Exercise 8 — Why Not Call `sleep` in Hard IRQ Context?

On a kernel where hard IRQ context must not block, a driver wants to wait for disk I/O inside the handler. What is the risk?

**Answer:** waiting APIs may require the scheduler or a sleepable context, violating hard-IRQ constraints and risking deadlock/kernel bugs. Minimal recording should be done, moving waitable work to an appropriate thread/worker.

### Exercise 9 — Finding the Root Cause of an Interrupt Storm

One core spends nearly all its time handling NIC IRQs, yet HTTP throughput drops. Name two hypotheses to measure.

**Solution guide:** check whether the device/driver is raising interrupts too frequently due to lack of coalescing or missing acknowledgment; measure IRQ handling time, queue/ring state, drops, and worker/application consumption rate. Do not draw conclusions from IRQ counts alone.

### Exercise 10 — Polling vs. Interrupts

A device generates one event every 10 seconds. Which approach typically saves more CPU: continuous busy polling or waiting for an interrupt?

**Answer:** waiting for an interrupt usually saves more CPU when events are very sparse, avoiding continuous checks. Still, latency and hardware mechanisms must be considered; polling with sleep or on a schedule is also an option.

### Exercise 11 — Does DMA Eliminate CPU Work?

A driver uses DMA to transfer 4 KiB of data. What work remains for the CPU?

**Solution guide:** it may still need to set up descriptors/buffers/DMA permissions, manage cache/coherency synchronization, handle completion, check errors, and notify the OS/application. DMA eliminates CPU byte-by-byte copying, not all I/O management.

### Exercise 12 — Is One IRQ Equal to One Packet?

A NIC uses interrupt coalescing to notify after 32 packets. If 10 IRQs are observed, can you conclude exactly 10 packets arrived?

**Answer:** no. One IRQ can represent multiple packets, and packet counts must be measured from queues/driver/NIC. Even `10 × 32` is not guaranteed exact if coalescing thresholds or timers vary.

### Exercise 13 — Edge-Triggered vs. Level-Triggered

A readiness event can be reported as edge- or level-triggered. Why must edge-triggered applications typically read until the API indicates "not ready"?

**Solution guide:** if you only read partially and then wait for a new transition, you may receive no further notification under edge rules even though data remains in the buffer. Follow the API contract, use nonblocking I/O, and drain available data properly.

### Exercise 14 — Distinguishing Hardware Interrupts from Readiness

The NIC has received packets, but the application socket does not yet hold a complete `\n`-delimited line of a custom protocol. The kernel marks the socket readable. Can a complete record be processed immediately?

**Answer:** not yet. Readiness only signals that reading is possible; bytes must be accumulated and framing checked (such as the newline delimiter) before treating a record as complete.

### Exercise 15 — Slow Callbacks

A UI receives hundreds of keystrokes per second, but the callback per key takes 0.5 seconds. Where does the UI delay lie?

**Solution guide:** the event loop cannot drain its queue fast enough; hardware events may already have been received by the OS. Reduce callback work, batch updates appropriately, offload heavy computation to workers, and manage UI update ordering.

### Exercise 16 — `async/await` and Interrupts

In Python:

```python
import asyncio


async def f():
    await asyncio.sleep(0.01)
    return 7
```

Does `await asyncio.sleep(...)` necessarily generate a dedicated hardware IRQ?

**Answer:** no. It temporarily yields control to the runtime/event loop and waits on a timer per runtime/OS mechanisms. There is no "one `await` = one IRQ" correspondence.

### Exercise 17 — Coroutine Races

Two coroutines both read `balance=0` and then both `await` before assigning `balance=1`. What can the final value be if both intended to increment by one?

**Answer:** it can be 1 instead of 2 due to a **lost update**. Use an async lock, a sequential owner task, or an atomic/transactional update. Concurrency does not automatically make read-modify-write atomic.

### Exercise 18 — `SIGINT` Signal

The user presses Ctrl+C in a terminal. On an appropriate Unix-like system, the program receives `SIGINT`. Can one claim the Python-level handler runs directly inside a hardware ISR?

**Answer:** no. The terminal/OS and signal mechanism handle the event; the Python runtime dispatches language-level handlers in its own way. It cannot be treated as a function running in hard IRQ context.

### Exercise 19 — Application Events Created Without Hardware Devices

An application calls `queue.put("REFRESH")` on its own, and the event loop runs a data-refresh callback. Must there be a corresponding device IRQ?

**Answer:** no. Events can be produced by software within the same process, even though overall runtime activity may rely on lower-layer scheduling or timers.

### Exercise 20 — Blocked High-Priority Thread

A high-priority task waits on a lock held by a low-priority task; a medium-priority task takes the CPU. What phenomenon is this?

**Answer:** **priority inversion**. Priority inheritance or proper locking policies can help in supporting systems; setting every IRQ to high priority does not fix this lock dependency.

### Exercise 21 — Computing Total Latency

Suppose a measurement model separates:

- IRQ latency: 0.2 ms.
- Kernel/driver processing: 0.3 ms.
- Wakeup/scheduling: 1.5 ms.
- App callback: 3.0 ms.

If these segments are sequential, non-overlapping, and measured on the same clock, approximately what is the end-to-end time?

**Answer:** \(0.2+0.3+1.5+3.0=5.0\) ms. This sum follows the **model assumptions** and does not prove that every real system decomposes cleanly like this.

### Exercise 22 — Deadlines vs. Average Latency

A system has an average response of 0.5 ms, occasionally delayed to 30 ms. A control task must respond within 5 ms. Can the average be used to confirm the deadline is guaranteed?

**Answer:** no. Deadlines require bounding latency under specified conditions; worst-case/tail latency and causes of overruns must be analyzed, not just the average.

### Exercise 23 — Context Switch After an Interrupt

Task A is interrupted, the kernel handles a timer, and decides to run task B. Why must A's state be saved?

**Answer:** so A can resume at the exact instruction and data when scheduled again. Which state must be saved depends on CPU/OS; it is not necessary to copy all CPU cache or process RAM.

### Exercise 24 — Interrupts in a Multicore System

A NIC signals IRQs on core 0 while the HTTP processing thread runs on core 2. Is this contradictory?

**Answer:** no. The kernel can route IRQs and wake tasks on different cores; multi-layer processing does not have to stay on the same core. Scheduling placement affects locality, locking, caches, and latency.

### Exercise 25 — Lost Wakeup Bug

A thread checks that a queue is empty and then prepares to sleep. A producer adds work and sends a notification right in between, but the notification is not properly recorded. What is the risk?

**Answer:** **lost wakeup**—the thread may stay asleep even though work is present. Use synchronization primitives with proper check/wait/wake protocols rather than an unsynchronized Boolean.

### Exercise 26 — Separating Network Failure Layers

An HTTP request fails due to:

1. TCP connection reset.
2. Invalid JSON syntax.
3. Unauthorized user.
4. Two requests competing for the last copy of a book.

Classify them.

**Answer:** (1) transport/connection; (2) parser/validation; (3) authorization; (4) concurrency/transaction invariant. All can occur after the initial I/O path, but they are **not the same kind of CPU exception**.

### Exercise 27 — Business Event After Commit

A service receives a request and logs `"BookBorrowed"` **before** the DB commits. Later, the commit fails. Can the business event be considered successful?

**Answer:** no, if the contract specifies events are emitted only after state is confirmed. Commit boundaries and reliable publishing (such as considering an outbox) must be designed properly, along with retries/idempotency.

### Exercise 28 — Conflated Metrics

A report states "100 interrupts per second, so the network handles at most 100 packets/sec." Where is the reasoning flawed?

**Answer:** one IRQ can represent multiple packets, and packets may be processed via polling/coalescing or other queues. Packets/bytes/throughput must be measured at the NIC and network stack, not inferred directly from IRQ counts.

### Exercise 29 — Protecting Handler Context

A driver uses a sleepable mutex inside a hard IRQ handler on an OS that forbids sleeping in that context. How should it be fixed?

**Solution guide:** keep non-blocking essential work in the handler, record state with appropriate primitives, and schedule a worker/thread for sleepable work. Follow the OS/device's synchronization APIs and memory ordering rules.

### Exercise 30 — Ordering the Path from Keypress to Application

Order the steps: UI callback; controller/driver; keypress; application event queue; OS input subsystem.

**General answer:** keypress → controller/driver and device notification mechanism → OS input subsystem → application event queue → UI callback. Window systems/IMEs and other layers may sit in between depending on the environment.

### Exercise 31 — "Data Available" Without a Complete Message

Your protocol uses a 4-byte length prefix per message; only 2 bytes are currently in the socket buffer. The kernel reports readable. Can you parse a message yet?

**Answer:** not yet. You must accumulate the full 4-byte header to learn the payload length, then read the full payload per framing rules. Readable does not guarantee a complete message.

### Exercise 32 — When Is Intentional Polling Appropriate?

A device generates data at very high speed, the application is continuously processing batches, and per-item IRQ overhead is high. What can be considered?

**Solution guide:** batching, budgeted polling, interrupt coalescing, or hybrid mechanisms if supported by the OS/driver. Measure throughput, CPU, and tail latency; do not apply one technique to every load.

### Exercise 33 — ISRs Do Not Replace Safety Validation

A controller reports receiving data from a device. The application sees `quantity=-3` in the request. Can you say "the IRQ was valid so the request is valid"?

**Answer:** no. An IRQ only signals a low-level device event. The application must still validate schema, types, value ranges, and business rules before updating state.

### Exercise 34 — Predicting Simulation Output

Given the `ToyComputer` model in Section 24, if we call:

```python
computer = ToyComputer()
computer.device_raise_irq("TIMER")
computer.service_irq()
assert computer.ready_events[0] == "TIMER"
assert not any(entry.startswith("app:") for entry in computer.log)
```

Why is there no `app:handle:TIMER` log entry yet?

**Answer:** the example separates two steps: `service_irq` places the event into the application's ready queue, whereas `dispatch_app_event` is what invokes the app handler. Receiving/handling an IRQ does not mean the callback has run.

### Exercise 35 — x86 Exception Classification

In the familiar x86 classification, which case typically allows retrying the offending instruction after kernel recovery: fault or trap?

**Answer:** **fault**, such as a recoverable page fault. Traps typically report after the instruction under their corresponding trap mechanism. Always check specific architectural rules rather than applying them mechanically to all CPUs.

### Exercise 36 — Analyzing Responsibility Boundaries

In the book-borrowing service, the kernel team ensured sockets wake up properly, yet two loan records ended up created for a single copy. Which team and which invariant should be investigated?

**Solution guide:** correct I/O handling does not prove DB/application logic is correct. Investigate transaction isolation, conditional updates, unique constraints, and loan-creation logic; verify the invariant "do not lend more copies than exist" on the authoritative data store.

## 30. Checklist When Designing or Analyzing Event Systems

| Question | What to determine |
| --- | --- |
| Where does the event originate? | Device, current instruction, system call, OS signal, or application queue? |
| External interrupt or synchronous exception? | Distinguish source and whether it is tied to an instruction. |
| Which architecture's terminology applies? | Do not carry x86 classification blindly to every CPU. |
| What state does the CPU save? | Architecture-defined state vs. what entry/handler saves additionally. |
| Where does control return after the handler? | Retry instruction, next instruction, task switch, or process termination? |
| Does privilege level change? | User/kernel transition and task switch are two separate decisions. |
| Does the IRQ source have masking/priority/nesting? | Understand controller, pending state, acknowledgment, and device source. |
| Can events be coalesced? | Do not count IRQs as messages or packets. |
| Is DMA involved? | Understand data flow, memory regions, synchronization, and completion notifications. |
| Can the handler block/sleep? | Obey hard IRQ / threaded worker context rules accordingly. |
| What work needs to be deferred? | Offload long work to a worker with proper wait capabilities. |
| Are there shared queues? | Check for races, memory ordering, lost wakeups, and backlogs. |
| Does a timer have deadline requirements? | Measure kernel, scheduler, and application—not just average. |
| Does the I/O API report readiness or completion? | Handle nonblocking, framing, and retries per the API. |
| Can the event loop get blocked? | Monitor callback duration, lag, and pending tasks. |
| Can async tasks be cancelled? | Have cleanup paths and resource-ownership rules. |
| Are signals or runtime exceptions involved? | Do not confuse them with hardware IRQ handlers. |
| After what conditions are business events emitted? | Depends on transactions, permissions, consistency, and idempotency. |
| Are metrics collected per layer? | IRQs, queues, scheduler, runtime, API, DB, and end-to-end. |
| Are failure and high-load tests present? | Timeouts, client disconnects, races, full queues, and driver errors if in scope. |

## 31. Summary

**Interrupts, processor exceptions, and event handling** are mechanisms across different layers that together help a computer handle conditions outside normal instruction flow. They must be connected using an accurate model rather than calling every callback or error an "interrupt."

Key conclusions:

- **Hardware interrupts** typically notify the CPU of an asynchronous event from a device/controller. **Processor exceptions** are typically tied to a executing instruction or operation. **System calls** are intentional control transfers across a privilege boundary.
- **CPUs use vectors/entry paths and state-saving mechanisms** to execute handlers; what is automatically saved depends on the architecture. Transitioning into the kernel **does not automatically mean** switching processes.
- **A fault is not necessarily a fatal error.** Page faults from demand paging or copy-on-write can be resolved by the kernel and the instruction retried. Faults must be distinguished from traps and aborts per architectural terminology.
- **Timer interrupts** give the scheduler an opportunity to dispatch tasks. They do not force a context switch on every tick.
- **I/O uses multiple complementary mechanisms:** polling, IRQs, DMA, batching, readiness, and completion. One IRQ **does not correspond to one packet, one system call, or one application event**.
- **ISRs operate in a constrained context.** Many OSes require hard IRQ handlers to be short and non-blocking, deferring longer work to workers or suitable deferred mechanisms.
- **Event loops and `async/await` are software mechanisms.** Callbacks may run later than device notifications; coroutines can still hit races on shared state.
- **Signals, runtime exceptions, and business events differ from CPU exceptions.** For example, Python's `ValueError` and a `BookBorrowed` event have distinct origins, handling privileges, and correctness rules.
- **Latency must be measured end-to-end.** Low IRQ latency does not guarantee application responses meet deadlines if the scheduler, event queue, or DB is slow.
- **Safety and consistency are not provided by IRQs.** Input validation, authorization, transaction protection, and retry handling must be designed at the proper layers.

When observing an event, ask four questions in order: **"At which layer does this event originate? Who receives and queues it? By what mechanism is follow-up work run? And what condition proves the intended effect actually completed?"** Answering these four questions clearly connects computer architecture to operating systems, networking, databases, algorithms, and timely reactive application design.

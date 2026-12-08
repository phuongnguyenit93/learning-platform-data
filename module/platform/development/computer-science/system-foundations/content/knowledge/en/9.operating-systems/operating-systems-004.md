# Hardware Interrupts, Processor Exceptions, and Deferred Work in the Kernel

A CPU does not merely execute program instructions sequentially. While a program is running, a device may need the CPU to handle newly arrived data, the processor may detect a special condition while executing an instruction, or a timer may signal that it is time to reschedule. These events are delivered into the operating system through **interrupts** and **exceptions**.

When an event occurs, the CPU pauses the current execution stream and transfers control to kernel handling code. However, not all work should be performed immediately inside an interrupt context: some operations need to wait for I/O, acquire a mutex, or process large amounts of data. The kernel therefore provides **deferred work** mechanisms so heavier processing can continue in an appropriate context.

## 1. What Are Interrupts and Exceptions?

Both interrupts and exceptions alter normal execution flow so the CPU transfers control to an event handler. The fundamental difference lies in their origin and timing:

- **Hardware interrupt:** typically an asynchronous event issued by a device or interrupt controller. It can occur between two instructions the program is executing.
- **Processor exception:** typically arises synchronously when the CPU executes an instruction or detects a condition tied to that instruction, such as division by zero or accessing an unmapped memory page.
- **Software interrupt or system call mechanism:** a program intentionally requests transfer of control into the kernel via an architectural instruction or mechanism. Depending on the architecture, this operation is described as a trap, software interrupt, or system-call instruction.

| Characteristic | Hardware interrupt | Processor exception |
| --- | --- | --- |
| Source | Device, timer, or interrupt controller | Detected by the CPU while executing an instruction |
| Relation to running instruction | Asynchronous; not necessarily caused by the current instruction | Synchronous with a specific instruction or execution condition |
| Examples | Network card receives a packet, timer expires, device finishes DMA | Page fault, divide by zero, breakpoint, invalid instruction |
| Handling goal | Service device, update time, or schedule CPU | Handle errors, special conditions, or enter kernel services |

Asynchronous interrupts are usually taken at instruction boundaries defined by the CPU. Exceptions are tied to a specific instruction, so the CPU must provide enough information for the operating system to identify the instruction or condition that triggered the exception.

## 2. Exception Types: Fault, Trap, and Abort

On the x86 architecture, exceptions are commonly categorized into **faults**, **traps**, and **aborts**. This classification helps explain which instruction address the CPU reports and how the operating system can resume the program.

- **Fault:** reported before the instruction completes architecturally. The saved instruction pointer usually points to the faulting instruction, so after the OS resolves the condition, the CPU can retry executing that instruction. A page fault is a classic example.
- **Trap:** reported after the associated instruction has executed. The saved instruction pointer usually points to the next instruction. A breakpoint is a common example in debugging.
- **Abort:** reports a severe error where the exact instruction location or execution state may not be reliable enough to resume normally. Machine check is an example on x86.

For example, when a process accesses a valid memory page that has not yet been loaded into RAM, the CPU raises a page fault. The kernel can load the page from secondary storage or allocate a new page, update the page table, and let the process re-execute the instruction. Conversely, if a process accesses a region without permission, the kernel may send a signal such as `SIGSEGV` instead of fixing the error and resuming.

Exact terminology and state-saving details depend on the architecture. Not all architectures use the exact terms fault, trap, and abort in the same way x86 does.

## 3. Examples of Common CPU Events

| Event | Typical category | How the OS may handle it |
| --- | --- | --- |
| Page fault | Fault | Map a page, load a page from disk, perform copy-on-write, or report an access error. |
| Integer division by zero | Fault on x86 | Translate into a signal or language exception depending on the environment. |
| Breakpoint | Trap | Pause at the debug point and hand control to the debugger. |
| Invalid instruction | Fault on x86 | Terminate/signal the process or handle per system policy. |
| Machine check | Usually abort on x86 | Log hardware error; possibly offline CPU/memory or halt the system. |
| System call | Intentional kernel entry | Validate arguments and perform the requested kernel service. |

A system call is not a program error. It is an intentional privilege transition point for an application to request a service that only the kernel has authority to perform, such as creating a process, reading a file, or sending data over a socket.

## 4. How Does Hardware Deliver Interrupts to the CPU?

Devices usually do not decide on their own which CPU will handle an event. An **interrupt controller** receives interrupt signals or messages, applies priority rules, and routes events to the appropriate CPU.

On modern x86 PC systems, common components include:

- **Local APIC:** receives and manages interrupts routed to a specific logical CPU, and also supports certain local interrupts and timers.
- **I/O APIC:** receives pin-based interrupt lines from devices and routes them to the appropriate local APIC.
- **MSI/MSI-X:** devices signal an interrupt by writing a message to a configured memory address rather than asserting a physical interrupt pin. MSI-X supports more vectors and more flexible configuration than MSI.

On ARM systems, the **Generic Interrupt Controller (GIC)** handles receiving, prioritizing, and distributing interrupts to CPU cores. Controller names and structures vary, but the common goal is managing events and routing them to handling CPUs.

### Interrupt Vector and IRQ Are Not Necessarily the Same Number

CPUs typically identify an event type via a **vector** or event code. On x86, the IDT (Interrupt Descriptor Table) maps vectors to handler entry points. An IRQ is an interrupt identifier at the device or interrupt-controller layer. The kernel can map an IRQ to a CPU vector; these two numbers do not have to match.

Therefore, when reading logs or hardware manuals, distinguish the IRQ line, the interrupt vector, and any handler index displayed by the kernel.

### Edge-Triggered and Level-Triggered Interrupts

Two common signaling modes:

- **Edge-triggered:** the interrupt is recognized on a signal transition edge. If an event arrives while masked or mishandled, hardware/driver design must ensure events are not lost.
- **Level-triggered:** the interrupt stays asserted at the active level until the device is serviced or the interrupt request status is cleared. If the handler fails to service or properly acknowledge the source, the CPU may immediately receive the interrupt again repeatedly.

Drivers must follow the device and interrupt controller rules to acknowledge or clear interrupt sources. Sending an EOI (End Of Interrupt) to the controller and clearing internal interrupt status on the device are two potentially distinct steps; the right order depends on hardware and driver specifications.

## 5. How Does the CPU Transition to a Handler?

Upon receiving an interrupt or exception, the CPU uses the vector or event type to locate the handler entry point. The CPU saves part of the required state according to architecture rules, switches privilege levels if necessary, and transfers control to kernel code.

On x86, the IDT describes entries for vectors. An entry can be an interrupt gate or a trap gate with different rules regarding whether interrupts remain enabled. Kernel entry code saves remaining registers, sets up the kernel execution context, and calls the appropriate handler.

General flow:

```mermaid
flowchart TD
    A[Device raises event] --> B[Interrupt controller receives and routes]
    B --> C[CPU receives interrupt vector]
    C --> D[CPU jumps to kernel entry]
    D --> E[Kernel saves required state]
    E --> F[Interrupt handler / top half]
    F --> G{Work to defer?}
    G -->|No| H[Finish, acknowledge interrupt, and return]
    G -->|Yes| I[Enqueue deferred work]
    I --> H
    I --> J[Softirq / workqueue / IRQ thread]
    J --> K[Process remaining work]
```

This is a conceptual model. Some events such as synchronous exceptions do not pass through an interrupt controller; the CPU generates the exception directly. Kernel entry paths and state-saving mechanisms also differ across x86, ARM, and other architectures.

## 6. What Should an Interrupt Handler Do?

An **interrupt handler** is kernel code invoked to service an interrupt event. The portion that runs immediately inside interrupt context is commonly called the **top half**.

The handler usually performs brief, immediately necessary steps:

1. Determine whether the device or interrupt source actually needs servicing.
2. Read device status and collect the minimum required information.
3. Acknowledge or clear the interrupt source as required by hardware.
4. Record the event, update data structures, or enqueue remaining work.
5. Return so the kernel can resume scheduling the CPU.

For example, a network card may signal that a receive queue has incoming packets. The handler can acknowledge the interrupt source and schedule NAPI to process a batch of packets later. Parsing protocols and processing packet payloads should not be done entirely inside the hard interrupt handler.

### Why Must the Handler Be Short?

While the CPU is executing an interrupt handler, other interrupts may be masked or delayed depending on interrupt type and kernel policy. A long-running handler increases **interrupt latency** for other events, potentially causing device buffer overflows or degrading system responsiveness.

A fast handler helps:

- Reduce the time the CPU is pinned in interrupt context.
- Reduce the risk of dropping events from high-speed devices.
- Allow the scheduler and other processes a chance to run sooner.
- Reduce lock hold times and contention across CPUs.

## 7. What Not to Do in Hard Interrupt Context

A hard interrupt handler runs in a special kernel context, not in a normal process. In Linux, this kind of handler is normally not allowed to sleep or wait on an operation that can block.

Avoid performing the following inside a hard IRQ handler:

- Calling functions that may sleep or wait for I/O completion.
- Acquiring a mutex or blocking semaphore.
- Waiting for another process or worker to finish.
- Executing long loops or processing large volumes of data.
- Holding locks too long or performing memory allocations incompatible with atomic context.

When synchronization is needed with process-context code that may run on another CPU, drivers typically use spinlocks or appropriate synchronization primitives. When the same data is accessed from both process context and hard IRQ context, interrupt-saving lock variants such as `spin_lock_irqsave()` may be needed to avoid deadlock if an interrupt handler preempts code already holding the lock.

Exact rules depend on the kernel and APIs. The essential principle is knowing whether code is executing in hard IRQ, softirq, or process context before calling functions that can sleep.

## 8. Deferred Work in the Kernel

Many events need an immediate response to acknowledge hardware, while the bulk of the processing takes longer. **Deferred work** separates minimal work in the handler from the remaining work.

For example, when a network card receives data:

- The hard IRQ acknowledges the event and signals that the receive queue needs servicing.
- The kernel schedules a deferred processing mechanism.
- The deferred handler drains descriptors and packets, updates queue state, and passes data up to the network stack.

Splitting work keeps handlers short, lowers latency, and lets the kernel batch multiple events into a single processing pass. However, deferred work mechanisms also require managing queues, ordering, synchronization, and load pressure.

## 9. Common Deferred Work Mechanisms in Linux

Linux provides multiple mechanisms to execute work after an interrupt handler finishes. They differ in execution context, ability to sleep, and scheduling behavior.

| Mechanism | Execution context | Can sleep? | Typical use |
| --- | --- | --- | --- |
| Hard IRQ handler | Hard interrupt context | No | Acknowledge event, minimal processing, schedule remaining work. |
| Softirq | Softirq/atomic context | No | Low-latency work capable of running under high load, such as parts of networking. |
| Tasklet | Executed on top of softirq | No | Historical bottom-half mechanism for short tasks; the same tasklet is serialized when running. |
| Workqueue | Worker thread context | Yes | Work that may sleep, wait for I/O, or use mutexes. |
| Threaded IRQ | Kernel thread context | Yes in thread handler | Interrupt handling requiring longer work or sleepable operations. |
| NAPI poll | Typically runs in softirq context or coordinated poll mechanism | No in normal atomic poll part | Batch and process network packets within a budget. |

### Softirq

**Softirq** is a bottom-half mechanism whose priority and execution are managed by the kernel. Softirqs are typically used for tasks requiring fast response that can run across multiple CPUs and must be designed to handle concurrent data access safely.

Softirqs run in atomic context and must not sleep. If the workload persists, Linux can offload processing to `ksoftirqd` kernel threads to avoid monopolizing the CPU in softirq context for too long.

### Tasklet

**Tasklets** are a mechanism built on top of softirqs, formerly used widely to defer short driver work. Two instances of the same tasklet do not run concurrently across multiple CPUs, though different tasklets can run in parallel. Tasklets cannot sleep and are unsuitable for tasks that wait for long periods.

Tasklets still appear in older kernel code and documentation. When designing new drivers, evaluate whether softirqs, workqueues, threaded IRQs, or another specialized mechanism are more appropriate; the choice depends on the workload and kernel version.

### Workqueue

**Workqueues** enqueue work items for one or more kernel worker threads to execute. Because workers run in process context, handler functions can sleep, acquire mutexes, wait for I/O, or perform longer operations.

For example, an interrupt handler simply records an event and calls `schedule_work()`. The worker later reads extended device state, issues management commands, or waits on required resources.

Workqueues incur scheduling and context-switch overhead. Do not push every tiny operation into a workqueue if it can be handled faster in a suitable mechanism; choose queues and concurrency levels based on requirements.

## 10. Threaded Interrupts

Linux supports **threaded IRQs** to separate a brief primary handler running in hard IRQ context from processing running in a kernel thread. A driver can supply a short primary handler and a thread function.

General flow:

1. The primary handler runs in hard IRQ context, checks the interrupt source, and performs minimal work.
2. If further processing is required, the handler returns `IRQ_WAKE_THREAD`.
3. The kernel wakes up the corresponding IRQ thread.
4. The thread function executes in process context and can perform operations that sleep.

API example (omitting device initialization and error handling):

```c
static irqreturn_t device_irq_top(int irq, void *data)
{
    struct device_state *dev = data;

    if (!device_has_pending_irq(dev))
        return IRQ_NONE;

    acknowledge_minimal_irq(dev);
    return IRQ_WAKE_THREAD;
}

static irqreturn_t device_irq_thread(int irq, void *data)
{
    struct device_state *dev = data;

    process_device_events(dev); /* May sleep if API permits */
    return IRQ_HANDLED;
}

/* During driver registration: */
request_threaded_irq(irq, device_irq_top, device_irq_thread,
                     IRQF_ONESHOT, "example-device", dev);
```

`IRQF_ONESHOT` is commonly used when the interrupt source needs to remain masked while the thread handler runs, depending on the IRQ type and controller semantics. Drivers must follow their device's interrupt acknowledgment rules; the example above only illustrates API structure, not ready-to-use code for arbitrary hardware.

Threaded IRQs are useful when handling requires a sleepable context yet remains tightly coupled to an interrupt event. If the work does not need to run immediately or can be grouped, a workqueue may be better suited.

## 11. Example: Interrupt Handler Queueing Work to a Workqueue

Suppose a device has a status register and requires further management operations after raising an interrupt. A driver can follow this pattern:

```c
static void device_deferred_work(struct work_struct *work)
{
    struct device_state *dev =
        container_of(work, struct device_state, work);

    /* Process context: may wait or use a mutex when appropriate. */
    process_pending_events(dev);
}

static irqreturn_t device_irq_handler(int irq, void *data)
{
    struct device_state *dev = data;
    u32 status = readl(dev->regs + STATUS_REG);

    if (!(status & DEVICE_IRQ_PENDING))
        return IRQ_NONE;

    acknowledge_device_irq(dev, status);
    queue_work(dev->workqueue, &dev->work);
    return IRQ_HANDLED;
}
```

The example assumes the driver has initialized `workqueue`, `work_struct`, register mappings, and interrupt acknowledgment rules. How registers are read/written, how multiple events before the worker runs are handled, and how missed events are avoided must follow the device specification. Calling `queue_work()` does not mean every call creates a new separate job instance; a work item already queued or running can be coalesced per API semantics.

The key point is that the handler reads minimal state, acknowledges the interrupt source, and schedules work. Long processing executes in a worker thread rather than holding the CPU in hard IRQ context.

## 12. NAPI: Combining Interrupts and Polling in Networking

High-speed network cards can receive thousands or millions of packets per second. If every packet generated a hard IRQ and the kernel processed the whole packet in the handler, interrupt overhead would be overwhelming.

Linux uses **NAPI (New API)** to combine interrupt notification with batched polling:

1. The device raises an interrupt when received data or an event needs attention.
2. The handler schedules a NAPI poll and typically temporarily masks interrupts for the corresponding queue.
3. NAPI poll consumes multiple descriptors/packets up to a bounded **budget**.
4. If the budget is exhausted and work remains, polling continues to be scheduled.
5. When the queue is drained, NAPI completes the cycle and re-enables interrupts according to driver rules.

```mermaid
flowchart TD
    A[Network card has packets] --> B[Raise IRQ]
    B --> C[Handler schedules NAPI]
    C --> D[Mask appropriate queue IRQ]
    D --> E[NAPI poll processes up to budget]
    E --> F{More packets or budget left?}
    F -->|Work remaining| E
    F -->|Queue drained| G[Complete NAPI]
    G --> H[Re-enable interrupt]
```

Budget-bounded polling lets the kernel handle many packets in one pass and limits interrupt frequency. The budget also prevents a single network queue from monopolizing the CPU indefinitely. Real mechanisms can involve multiple queues, CPU affinity, RSS, and driver-specific settings.

## 13. Synchronization Between Handlers and Deferred Work

Handlers and deferred workers can run on different CPUs or interleave with other threads. They often share data structures such as ring buffers, event lists, counters, or device state.

A driver must clearly specify:

- Which component writes and which reads each data field.
- Whether multiple handlers can run concurrently.
- Whether a worker can be scheduled repeatedly while one run is active.
- During driver removal, how to prevent handlers or workers from accessing freed memory.
- Which mechanism guarantees ordering when updating data and notifying another CPU.

Common synchronization tools in Linux:

- **Spinlock:** protects short data sections in contexts that cannot sleep.
- **`spin_lock_irqsave()`:** saves local interrupt state and acquires the spinlock; useful when data is shared between process context and hard IRQ on the same CPU.
- **Mutex:** protects data in process context where sleeping is allowed; must not be used in hard IRQ or softirq context.
- **Atomic operations:** updates simple values atomically; does not replace locks when protecting multi-field invariants.
- **Per-CPU data:** reduces contention when each CPU has its own data region, though aggregation and cross-CPU access must be handled properly.

Do not hold a spinlock during long processing or while calling sleepable functions. When using locks, design both lock acquisition ordering and error exit paths to prevent deadlocks.

## 14. Shared Interrupts, Spurious Interrupts, and Interrupt Storms

Some buses or devices allow multiple devices to share the same IRQ line. When that happens, each handler must inspect the status of the device it manages. If there is no pending event for its device, the handler returns `IRQ_NONE`; if it handled its device's interrupt source, it returns `IRQ_HANDLED`.

A **spurious interrupt** is an interrupt where, at the moment the handler checks, no valid corresponding source exists or the controller reports an event no longer pending. Drivers and the kernel must follow platform rules to avoid mistakenly acknowledging another device's interrupt source.

An **interrupt storm** occurs when an interrupt source fires continuously while the system fails to handle or clear the triggering condition. The CPU may spend most of its time servicing interrupts, starving normal processes from running.

Common causes:

- Driver forgets to clear a status bit or acknowledge the interrupt source.
- Device keeps asserting the interrupt because a queue has not been drained.
- Mismatched edge/level configuration.
- Handler returns the wrong status or misidentifies the device on a shared IRQ.
- Hardware or firmware bugs.

When investigating, look for abnormally rising interrupt counts, CPU time spent in IRQ/softirq, device register state, and kernel logs. Masking the interrupt can serve as temporary protection, but does not replace finding the root cause.

## 15. Interrupt Latency and Responsiveness

**Interrupt latency** is the interval from when an interrupt event occurs until the CPU begins or completes a corresponding stage of handling, depending on measurement definition. Latency depends on:

- How long the CPU has interrupts masked or disabled.
- Other running handlers and lock hold times.
- Interrupt priority, routing, and affinity.
- Time for the CPU to enter the kernel and save state.
- Softirq, workqueue, and other CPU/vCPU load.
- Delays waiting for DMA, bus transactions, or controllers to finish.

Real-time systems generally require bounding worst-case latency, not just average latency. Kernels have preemption configurations and threaded IRQ mechanisms to improve responsiveness, yet the entire handling path must still be evaluated.

High-priority interrupts or NMIs may follow special rules. An **NMI (Non-Maskable Interrupt)** is not masked by standard maskable-interrupt disabling mechanisms on x86, though it can still be subject to other architectural conditions. NMIs are typically reserved for special events such as watchdogs or critical hardware errors, not as a substitute for regular IRQs.

## 16. Timer Interrupts and Process Scheduling

Timers are an essential interrupt source for an operating system. A timer can generate periodic or one-shot events so the kernel can update time, check timeouts, and decide whether rescheduling is needed.

In older systems, periodic timer ticks were often used to take the CPU back from running processes. Modern kernels can use tickless operation and high-resolution timers to cut unnecessary periodic interrupts while providing more accurate wakeups for tasks that need them.

When a timer interrupt fires, the kernel can update time counters and mark a task as needing to run. Switching to another process typically occurs at a safe point per preemption and scheduler rules; not every timer interrupt triggers an immediate process switch.

Timer callbacks also usually run in a non-sleepable context. If a callback needs blocking operations, it should schedule work onto a workqueue or another suitable context.

## 17. Diagnosing Interrupt-Related Issues

When a system experiences high latency, unusual CPU usage, or sluggish device response, check the following:

| Symptom | Possibilities to investigate |
| --- | --- |
| Sudden spike in IRQ counts | Device firing excessive interrupts, misconfiguration, or interrupt storm. |
| High softirq CPU usage | Networking, block I/O, or a bottom-half mechanism handling heavy load. |
| CPU spending lots of time in `ksoftirqd` | Sustained softirq backlog or high deferred-processing load. |
| Workqueue backlog | Workers starved for CPU, slow handlers, or work blocked waiting on resources. |
| Latency spikes under high network load | Check IRQ affinity, RSS, NAPI budget, queues, or driver. |
| Device continuously signaling interrupts | Unacknowledged interrupt source or pending hardware state. |

On Linux, useful sources of information include:

```bash
cat /proc/interrupts
cat /proc/softirqs
watch -n 1 cat /proc/interrupts
```

`/proc/interrupts` displays interrupt counts by CPU and IRQ source; `/proc/softirqs` shows invocation counts across softirq types. Tools like `top`, `mpstat`, `perf`, tracepoints/ftrace, and kernel logs help identify whether CPU time is spent in hard IRQ, softirq, or worker threads.

High counts alone do not prove a bug: a heavily loaded network card can legitimately generate many interrupts. Compare growth rate, actual load, per-CPU distribution, application latency, and device status.

## 18. End-to-End Example: Network Card Receiving a Packet

Suppose a network card receives data and writes a packet into memory prepared by the driver via DMA:

1. The device writes packet data into a buffer and updates a descriptor in the receive ring.
2. The device signals an event using MSI-X or the configured interrupt mechanism.
3. The interrupt controller routes the vector to the appropriate CPU.
4. The CPU enters the kernel; the driver's handler acknowledges the interrupt source and schedules NAPI poll.
5. NAPI poll drains descriptors up to its budget, builds packet structures, and passes them up to the network stack.
6. If more packets remain, NAPI keeps polling in subsequent passes; once the queue is empty, the driver completes NAPI and re-enables interrupts per device rules.
7. The network stack processes the protocols and delivers data to the receiving process's socket.

In this example, the hard IRQ handler only kicks off the processing cycle. Receiving and processing batches of packets are deferred to reduce interrupt-context transitions and avoid holding the CPU too long inside the handler.

## Key Takeaways

- Hardware interrupts are usually asynchronous; processor exceptions are usually synchronous with the instruction causing the condition.
- Fault, trap, and abort describe different exception categories; whether an instruction can resume depends on the event type and architecture.
- The interrupt controller receives, prioritizes, and routes events; CPU vectors do not necessarily match device-layer IRQ numbers.
- A hard IRQ handler must be short and must not sleep; it should acknowledge the interrupt source and schedule longer work.
- Deferred work separates immediate handling from remaining processing; softirqs/tasklets cannot sleep, whereas workqueues and threaded IRQs run in process context and may sleep.
- NAPI combines interrupts with budgeted polling to handle high-rate network packet streams efficiently.
- Handlers and workers must synchronize properly when sharing data; spinlocks, mutexes, atomics, and per-CPU data apply to different contexts.
- Interrupt storms, softirq backlogs, and workqueue backlogs can slow the system down; inspect counters and measure latency under realistic load.

# Distinguishing Hardware Interrupts, CPU Traps, OS Signals, and Application Events

When a network device receives a packet, the CPU can receive a hardware interrupt. When a program performs an invalid operation, the CPU can raise an exception. The operating system can notify a process using a signal. An application can emit an event to indicate that an order has been created or data is ready. All four mechanisms can cause a piece of code to execute, but they differ in their origin, owning layer, delivery mechanism, and semantics.

This lesson belongs to the **Signals and Events** chapter of the **RUNTIME_FUNDAMENTALS — Understanding language-independent runtimes** module. In this module, a runtime refers to the mechanisms that support programs and software in general during execution, rather than belonging to any single programming language. This lesson distinguishes mechanisms at the hardware, CPU, operating system, and application layers, and describes how an event from a device can travel through a driver, kernel, and runtime before becoming a callback or message handled by the application.

After completing this lesson, you will be able to:

- Distinguish hardware interrupts, CPU exceptions/traps, OS/process signals, and application events.
- Identify the origin and responsible handling component for each type.
- Explain interrupt handlers, deferred work, exception handling, and signal delivery.
- Understand why "trap" is an architecture- and context-dependent term.
- Distinguish software-sent signals from signals raised by a CPU fault.
- Trace the path from a device to a driver, runtime, and event handler.
- Identify issues related to masking, priority, reentrancy, coalescing, ordering, and lost events.
- Design event handling with bounded duration, synchronization, and observability.

## 1. Four concepts and four processing layers

The concepts in this lesson can be distinguished by asking: **who or what raises the notification, and at which layer is it handled?**

| Mechanism | Typical origin | Primary processing layer | Purpose |
|---|---|---|---|
| **Hardware interrupt** | Device, timer, interrupt controller, or hardware | CPU/kernel/driver | Notify the CPU that a hardware condition needs handling |
| **CPU exception/trap** | Currently executing instruction or CPU-detected condition | CPU, kernel, or runtime exception mechanism | Report an error, special condition, or control-transfer request |
| **OS/process signal** | Kernel, another process, or signal-sending API | Delivered by kernel; received and handled by process | Notify a process/thread of a condition or request |
| **Application event** | Application logic, message broker, event source, or runtime | Event loop, dispatcher, subscriber | Announce a change or outcome in the application domain |

These mechanisms can be linked in the same chain without being synonymous. For example, a network device may raise a hardware interrupt; the driver handles it and updates socket state; the runtime receives a readiness notification; finally, the application emits a business event. A business event is not a hardware interrupt.

## 2. What is a hardware interrupt?

A **hardware interrupt** is a signal from hardware or an interrupt controller that causes the CPU to pause the current execution flow at an architecturally permitted boundary and transfer control to the corresponding interrupt handling code.

Common sources:

- Network controller reporting incoming data or a device event.
- Storage controller reporting completion of an I/O operation.
- Hardware timer reporting expiration.
- USB or peripheral device reporting a state change.
- Interrupt controller reporting a pending interrupt.

Interrupts allow the CPU to react to devices without continuously polling every device to check if work has arrived. However, a system can also combine interrupts with polling or interrupt moderation mechanisms to optimize load.

### 2.1. High-level path

~~~mermaid
flowchart TD
    A["Device raises interrupt signal"] --> B["Interrupt controller"]
    B --> C["CPU receives interrupt"]
    C --> D["Save required state and jump to handler"]
    D --> E["Kernel / driver handles urgent work"]
    E --> F["Record state and schedule deferred work"]
    F --> G["Return to execution flow or switch to other work"]
    G --> H["Worker / runtime handles remaining work"]
~~~

This diagram is a conceptual model. Details of vectors, controllers, priority levels, state saving, and how handlers exit depend on the CPU architecture, operating system, and driver.

### 2.2. Interrupt handler / ISR

Interrupt handling code is commonly called an interrupt handler or Interrupt Service Routine (ISR). It needs to perform the essential work required for the device and kernel to continue operating safely, such as:

- Identifying the interrupt source.
- Reading or acknowledging device status.
- Acknowledging/masking the interrupt source according to driver rules.
- Capturing minimal data or state.
- Waking up a worker or scheduling deferred processing.

An ISR generally needs to be short and time-bounded. A long-running handler can increase latency for other interrupts, hold the CPU in a high-priority context, and impact the entire system.

### 2.3. Deferred work

Not all work should be performed directly in interrupt context. Drivers/kernels typically provide mechanisms to offload heavy work to a context that can be scheduled normally, such as a worker, bottom half, tasklet, or equivalent mechanism depending on the operating system.

For example, the handler may acknowledge the device and record completed descriptors; a worker then processes the buffers, updates the socket queue, and wakes up the waiting process.

### 2.4. An interrupt does not necessarily correspond to one unit of data

A single interrupt can report multiple accumulated descriptors or events. Conversely, a single device operation can generate multiple interrupts. Drivers may use DMA, ring buffers, batching, or interrupt moderation to reduce how often the CPU enters the handler.

Therefore, do not assume every network packet, byte, or read corresponds to exactly one hardware interrupt.

## 3. Interrupt types and interrupt control

Hardware architectures may support multiple interrupt types and control mechanisms.

### 3.1. Maskable and non-maskable interrupts

- **Maskable interrupt:** can be masked or delayed using the CPU/controller interrupt control mechanisms.
- **Non-maskable interrupt (NMI):** a special interrupt type that generally cannot be masked via standard maskable mechanisms; used for conditions requiring special handling.

An NMI is not simply "an interrupt with higher priority than everything else" under a naive rule. NMI handlers have strict constraints, and their semantics depend on the architecture and operating system.

### 3.2. Edge-triggered and level-triggered

- **Edge-triggered:** notification is tied to a state transition or signal edge.
- **Level-triggered:** notification persists as long as the interrupt condition remains asserted.

With level-triggered interrupts, the handler/driver typically must clear or acknowledge the source keeping the signal asserted; otherwise, the interrupt may continue firing. With edge-triggered interrupts, care must be taken not to miss a new edge while handling and acknowledging.

These are semantics at the interrupt controller/device layer. Do not confuse them with level-triggered and edge-triggered readiness notifications in I/O APIs; the two concepts share similarities but belong to different interfaces.

### 3.3. Interrupt vectors and interrupt controllers

CPUs typically use vectors or routing mechanisms to jump to the appropriate handler. The interrupt controller may manage pending state, priority, masking, and interrupt distribution to a specific CPU or group of CPUs.

Names and exact behavior vary across architectures. Drivers and kernels hide most of these details from typical applications.

## 4. What is a CPU exception?

A **CPU exception** is a special condition detected by the CPU while executing an instruction or processing an architectural event. The CPU transfers control to a configured handler to deal with that condition.

Examples:

- Division by zero in contexts where the architecture defines an exception.
- Invalid memory address access or page permission violation.
- Executing an illegal instruction.
- Breakpoint/debug event.
- Alignment fault or machine check error per architecture.

Exceptions are usually tied to the current execution flow and can occur synchronously with an instruction, though exact classification and reporting timing depend on the architecture.

### 4.1. Fault, trap, and abort

Some architectures, particularly in x86 documentation, distinguish exception categories such as:

- **Fault:** typically reported in a way that allows correcting the condition and retrying the offending instruction; the instruction pointer may point to that instruction.
- **Trap:** typically reported after the associated instruction has executed according to architectural semantics; the instruction pointer may point to the next instruction.
- **Abort:** a severe condition where the exact offending location/instruction may not be precisely identified or normal recovery is impossible.

This classification comes from specific architectures/documentation and should not be rigidly applied to every CPU. The word "trap" is also used broadly for an intentional control transfer or system call mechanism.

### 4.2. Page fault

A page fault occurs when the CPU/MMU cannot complete a memory access under the current page table state. It is not necessarily a program bug.

The kernel can:

- Load a page from backing store.
- Allocate or map a new page.
- Handle copy-on-write.
- Deny access if permissions are invalid.

If the kernel handles it successfully, the instruction that caused the page fault can be resumed. Otherwise, the process may receive a signal or be terminated according to OS policy.

### 4.3. Exceptions are not hardware interrupts

Exceptions are generally generated by the CPU due to conditions during instruction execution or architectural state. Hardware interrupts usually come from sources external to the running instruction stream, such as devices or timers.

In practice, both can cause the CPU to jump to a handler and are described within the architecture's exception/interrupt mechanism. However, their origins and semantics differ.

## 5. Traps and system calls

Applications need to ask the kernel to perform privileged operations such as opening files, creating processes, or sending data. A system call mechanism provides a controlled transition from user mode to kernel mode.

Depending on the architecture, a system call may use a dedicated instruction or a defined trap/exception mechanism. Therefore, in technical documentation, "trap" sometimes refers to a control-transfer mechanism rather than an abnormal error.

~~~mermaid
flowchart TD
    A["Application in user mode"] --> B["Invoke system call API"]
    B --> C["Instruction / mechanism to transition to kernel"]
    C --> D["Kernel system-call handler"]
    D --> E["Check permissions and execute request"]
    E --> F["Return result to user mode"]
    F --> G["Application continues"]
~~~

A system call is not a hardware interrupt raised by a device. It is an intentional request from a program, executed by the CPU/kernel via a defined privilege-transition mechanism.

## 6. Exceptions in runtimes and applications

A runtime may provide software-level exception handling. When an operation or API reports an error, the runtime may construct an exception object, unwind the stack, or transfer control to a handler.

It is necessary to distinguish:

- **CPU exception:** condition detected by the CPU and dispatched to an architectural handler.
- **OS exception/fault report:** operating system interpretation of a CPU condition and decision on how to handle the process.
- **Language/runtime exception:** error mechanism represented and propagated within the program by the runtime or library.
- **Application error:** business error or failure state defined by application logic.

These layers can interact. For example, a memory access violating permissions may cause a CPU exception; the kernel translates it into a signal or exception report; the runtime may turn it into a software error if the platform supports it. However, not every software exception originates from a CPU exception.

### 6.1. Exceptions are not ordinary events

An exception typically represents an abnormal control flow or an error outcome that must be handled along the stack/call context. An application event is typically a message or notification about something that happened, which may be handled by multiple subscribers without necessarily jumping the current flow into an exception handler.

## 7. What is an OS/process signal?

In Unix-like operating systems, a **signal** is an asynchronous or synchronous notification mechanism sent to a process/thread to indicate a condition or request an action. The kernel manages signal generation, pending state, masking, and delivery; the process can use the default disposition, ignore the signal, or install a handler for signals that are allowed to be handled.

Common examples include:

- A signal requesting process termination.
- A signal reporting that a child process has changed state.
- A signal reporting a terminal interrupt.
- Signals related to errors such as invalid memory access or illegal arithmetic operations.
- A signal sent by another process or a process-management API.

Signals are a concept with specific semantics in operating systems that support them; not every OS implements POSIX signals identically.

### 7.1. Signals can originate from multiple sources

A signal can be generated by:

- The kernel when detecting a system condition.
- Another process with sufficient permissions.
- The process sending a signal to itself.
- A runtime or library calling a signal-sending API.
- Certain synchronous faults mapped to signals by the OS.

Thus, not every signal originates from a hardware interrupt. Signals can be purely a software mechanism.

### 7.2. Signal delivery

Conceptually, the kernel records a signal as pending, checks masks/dispositions, and delivers the signal to a process or thread according to OS rules. When a handler runs, the thread may temporarily leave its normal execution flow and then resume or terminate depending on the signal type and handler.

Details such as which thread is chosen, whether signals coalesce, delivery order, and behavior when a process is waiting depend on the OS/API.

### 7.3. Default disposition

A signal may have a default behavior such as:

- Terminating the process.
- Terminating and producing a core dump.
- Stopping the process.
- Continuing a stopped process.
- Ignoring the signal.

Applications should not assume every signal can be caught or ignored. Certain signals have special behavior and cannot be handled in the usual way.

## 8. Signal handlers and safety limits

A signal handler can execute at an unexpected point relative to normal code flow. Consequently, handlers must obey strict constraints.

### 8.1. Async-signal-safety

In POSIX environments, only a designated set of functions known as async-signal-safe may be safely called from a signal handler. Many seemingly harmless utility functions use internal locks or shared state, leading to deadlock or data corruption if invoked when a signal interrupts a library mid-operation.

### 8.2. Handlers should do minimal work

A common strategy:

1. The handler only records a safe flag or writes a single byte to a properly designed self-pipe/event mechanism.
2. The main thread/event loop receives the notification.
3. Complex processing is performed in normal execution context.

This is a general design pattern; how flags, synchronization, and wakeups are implemented must comply with the specific API/OS.

### 8.3. Reentrancy

If a signal handler calls into the same library that the main thread was in the middle of using, the library can be re-entered while in an inconsistent state. This is one reason not to allocate memory, perform complex logging, or acquire arbitrary mutexes inside a handler.

### 8.4. Signal mask

A thread can temporarily block certain signals via OS mechanisms. Blocked signals may remain pending until unmasked, according to OS semantics. Per-thread masks and process-directed signals have distinct delivery rules that must be understood properly before designing multithreaded programs.

## 9. What is an application event?

An **application event** is a message defined by an application, runtime, or software component to represent a meaningful change or condition at the application layer.

Examples:

- The user clicks the save button.
- An order is created.
- An uploaded file is ready.
- A task completes.
- A connection is established.
- A cache entry is invalidated.
- A message is received from a broker.

Application events can be passed via callbacks, event loops, internal queues, message brokers, or event buses.

### 9.1. Events can be synchronous or asynchronous

An event handler may be called directly on the same thread, or the event may be enqueued and processed later. Events can be processed sequentially, concurrently, or by multiple subscribers depending on the design.

Therefore, the word "event" alone does not specify:

- Whether a new thread is created.
- Whether the handler runs immediately or later.
- Whether the event is persisted durably.
- Whether ordering is guaranteed.
- Whether the event can be delivered multiple times.

These properties belong to the contract of the event system.

### 9.2. Event, command, and message

- **Event:** describes something that has happened or a state that has changed.
- **Command:** requests that a component perform something.
- **Message:** broad term for data transmitted between components; may carry an event or a command.

For example, `OrderCreated` is an event describing that an order has been created; `CreateOrder` is a command requesting to create an order. This distinction prevents treating a message as if its side effects have already completed when it is only a request.

## 10. From hardware interrupt to application event

A change at the device level can pass through multiple layers before the application sees it:

~~~mermaid
flowchart TD
    A["Device receives data"] --> B["Hardware interrupt"]
    B --> C["CPU and kernel interrupt handler"]
    C --> D["Driver processes / updates buffer"]
    D --> E["Deferred work or I/O completion"]
    E --> F["Kernel wakes thread / emits readiness"]
    F --> G["Runtime event loop or worker"]
    G --> H["Callback / task processes data"]
    H --> I["Application event: DataReceived"]
    I --> J["Subscriber / business logic"]
~~~

Not every system goes through all these steps or uses these exact names. For example, a completion API may place results directly into a completion queue; a polling-based device may not generate an interrupt for every arriving data unit.

The key takeaway is that the application event at the end of the chain has been interpreted and packaged by software with application semantics. It differs from the initial electrical signal or interrupt vector.

## 11. Comparing the four mechanisms

| Criterion | Hardware interrupt | CPU exception/trap | OS/process signal | Application event |
|---|---|---|---|---|
| Origin | Device/controller/timer | CPU and instruction execution | Kernel/process/API | Application, runtime, broker |
| Layer | Hardware and kernel | CPU, kernel, runtime | Kernel and process | Runtime/application |
| Timing | May be asynchronous to running instructions | Usually tied to instruction/CPU condition; architectural semantics | May be asynchronous or from synchronous fault | Determined by event-emission logic |
| Target | CPU handler/kernel/driver | Exception vector/handler | Process or thread | Subscriber/handler/task |
| Goal | React to device | Handle CPU condition/transition privilege | Notify process of condition | Coordinate application logic |
| Can queue/coalesce? | Has pending state and hardware mechanisms depending on type | Usually handled via specific exception flow | Some signals may coalesce; semantics depend on type/OS | Depends on event queue/broker |
| Example | NIC reports packet | Page fault | Request to terminate process | OrderCreated |

## 12. Ordering, priority, and potential loss/coalescing of notifications

Do not assume every type of signal is queued and delivered exactly once in the order it occurred.

### 12.1. Interrupt pending and coalescing

The interrupt controller/driver may hold pending state, coalesce events, or apply interrupt moderation. One interrupt can indicate multiple pending pieces of work. The driver must read status/ring buffers to process all data.

### 12.2. Signal coalescing

In some Unix systems, standard signals of the same type can be coalesced when already pending rather than storing one entry per send. Real-time signals have different queuing rules. Never assume every signal is delivered exactly once per send.

### 12.3. Application event delivery

An event queue may:

- Maintain FIFO within a single queue.
- Use a priority queue.
- Coalesce equivalent events.
- Drop events under overload according to policy.
- Deliver at-least-once or potentially redeliver if using a durable broker.

Applications need to understand delivery semantics to design idempotency, sequence numbers, and duplicate handling.

### 12.4. Ordering across layers is not automatically preserved

Interrupt order, driver processing order, runtime enqueue order, and subscriber completion order are different orders. When business guarantees are needed, attach sequence/version numbers or design an explicit serialization domain rather than relying on physical interrupt timing.

## 13. Context, privilege, and processing limits

Different mechanisms run in contexts with different privileges and constraints.

### 13.1. Interrupt context

Interrupt handlers usually run in a special kernel context that may be restricted regarding sleeping, blocking, locks, and execution duration. Certain operations are only permitted in deferred/thread context.

### 13.2. Exception context

A CPU exception may transition to a kernel handler with CPU state saved according to the architecture. The kernel must determine whether it can recover, fix state and resume, or report an error to the process.

### 13.3. Signal handler context

Signal handlers run according to OS delivery rules and face restrictions on safe functions, reentrancy, and thread state. A handler is not an ordinary application callback.

### 13.4. Application event context

Event handlers usually run in an event loop, worker, or thread pool. They are generally allowed to use more APIs, but still require attention to blocking, thread safety, exception propagation, and ownership.

## 14. Polling and interrupts: two ways to detect work

Interrupts are not the only option. Systems can use polling, meaning the CPU or driver actively checks device status periodically or when a worker runs.

| Approach | Detection method | Strengths | Trade-offs |
|---|---|---|---|
| Interrupt-driven | Device/controller notifies when a condition occurs | Avoids constant checking at low load | Interrupt and context/handler overhead; can raise interrupt rate |
| Polling | Actively checks status/buffer | Can reduce interrupt overhead at high load and control batching | Can waste CPU when idle; requires choosing interval |
| Hybrid/adaptive | Combines interrupts and polling based on load | Balances latency and overhead | More complex control logic |

Some network drivers switch to polling after receiving an initial interrupt to drain a burst of packets, then return to interrupt-driven mode when the queue is empty. This is an example of workload-based optimization.

## 15. Common design mistakes

### 15.1. Doing too much work in an interrupt handler

If a handler performs heavy parsing, memory allocation, or lock waiting, interrupt handling time increases and can slow down the system. Heavy work should be moved to deferred work when the architecture permits.

### 15.2. Treating a signal handler like a normal callback

Calling logging, allocators, mutexes, or non-async-signal-safe libraries can cause deadlocks and state corruption. The handler should do minimal recording and hand off work to a normal context.

### 15.3. Confusing CPU exceptions with application exceptions

Not every software exception is a CPU exception. A data validation error or business error can be represented by the runtime as an exception without any CPU trap occurring.

### 15.4. Assuming events are delivered exactly once

Events can be coalesced, duplicated, or redelivered after recovery. Consumers handling events with side effects should consider idempotency and event IDs.

### 15.5. Relying on unguaranteed ordering

Multiple sources and multiple workers can make processing order differ from occurrence order. If logic requires serialization, use queues/partitions/locks/versions with clear contracts.

### 15.6. Failing to distinguish interrupts from readiness notifications

A hardware interrupt is a mechanism that notifies the CPU/kernel of a hardware event. A readiness notification is an OS/runtime-layer I/O interface indicating that an operation can make progress. Readiness may be provided after multiple kernel/driver processing steps and does not necessarily correspond one-to-one with a single interrupt.

## 16. Measurement and diagnostics

When a system responds slowly or misses work, it is necessary to pinpoint which layer introduces the latency.

| Metric/observation | Layer | Question |
|---|---|---|
| Interrupt rate | Hardware/kernel | Is the device firing too many interrupts? |
| Interrupt handling time | Kernel/driver | Is the handler taking too long? |
| Deferred work queue depth | Kernel/driver | Is post-interrupt work backing up? |
| CPU exception/fault count | CPU/OS | Are there abnormal page faults, access violations, or exceptions? |
| Pending signal count/behavior | OS/process | Are signals being masked, pending, or coalesced? |
| Event queue depth/age | Runtime/application | Are events waiting too long before dispatch? |
| Handler duration | Runtime/application | Are callbacks running too long or blocking? |
| Event delivery/duplicate rate | Application/broker | Are events being lost, coalesced, or redelivered? |
| End-to-end latency | Whole system | What is the total time from origin to completed processing? |

### 16.1. Attaching correlation IDs and timestamps

In a multi-layer processing flow, timestamps or trace markers can be recorded at key points:

1. Device/driver captures data.
2. Kernel wakes thread or publishes I/O readiness/completion.
3. Runtime enqueues task.
4. Worker starts callback.
5. Application event is emitted.
6. Subscriber completes.

Not every layer allows direct application observation. Use appropriate tracing and OS tools; do not infer hardware timing solely from callback timestamps.

## 17. End-to-end example: receiving a packet and updating the application

Suppose a server receives network data and the application needs to update connection state.

1. The NIC receives a frame and writes data into a buffer region via DMA/driver mechanisms.
2. The device or controller raises an interrupt, or the driver detects data via polling.
3. The kernel/driver processes device state and updates the receive queue.
4. The kernel wakes a waiting thread or provides a readiness/completion notification.
5. The runtime event loop receives the notification and dispatches the socket-read callback.
6. The application parses the protocol data.
7. When a valid message is received, the application emits a business event such as `MessageReceived`.
8. The subscriber updates state or sends a response.

~~~mermaid
flowchart TD
    A["NIC receives frame"] --> B["DMA / receive buffer"]
    B --> C["Interrupt or polling"]
    C --> D["Driver and kernel network stack"]
    D --> E["Socket receive queue"]
    E --> F["Readiness / completion notification"]
    F --> G["Runtime event loop"]
    G --> H["Application reads and parses"]
    H --> I["Emit MessageReceived"]
    I --> J["Subscriber updates business state"]
~~~

This chain shows that multiple types of signals and events can appear sequentially, yet each has its own origin and contract. A hardware interrupt does not directly mean the application has received a complete message.

## 18. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Interrupts and signals are the same thing." | Interrupts belong to hardware/CPU mechanisms; signals are OS notification mechanisms to processes/threads. |
| "Every signal is generated by hardware." | Signals can be sent by the kernel, another process, or software APIs. |
| "A CPU exception is always an unrecoverable error." | A page fault can be handled by the kernel and the instruction resumed. |
| "Trap always means an error." | Traps are also used for intentional control transfers such as some system call mechanisms. |
| "An application event is an OS signal." | Application events are messages following semantics defined by the application/runtime. |
| "One interrupt corresponds to one packet." | An interrupt can report multiple descriptors or be moderated/coalesced. |
| "A signal handler can call any function like a callback." | Handlers have async-signal-safety and reentrancy constraints. |
| "An event queue always delivers exactly once and in emission order." | Delivery and ordering depend on the queue/broker; events can be coalesced, duplicated, or reordered. |
| "A readiness notification is the hardware interrupt." | Readiness is an I/O interface after the OS/runtime interprets state; it does not map one-to-one with interrupts. |
| "An interrupt handler should perform all data processing." | Handlers usually do minimal work; heavy work is deferred. |
| "Every OS has identical POSIX signals." | Signal semantics and APIs depend on the operating system. |
| "Runtime exceptions are always caused by CPU exceptions." | Many software exceptions are created by the runtime or libraries without any CPU trap. |

## 19. Key takeaways and application

When encountering a notification that causes a program to switch to handling another task, ask:

1. **What is the origin?** Device, CPU, kernel, another process, runtime, or application logic?
2. **Which layer owns the mechanism?** Interrupt controller/driver, CPU exception handler, OS signal subsystem, or event dispatcher?
3. **What does the notification represent?** Hardware condition, CPU error/condition, request to a process, or business change?
4. **In what context does the handler run?** Interrupt context, kernel exception context, signal handler, or worker/event loop?
5. **What ordering and delivery guarantees exist?** Pending, coalescing, FIFO, duplicates, or retries?
6. **Where is the heavy work processed?** ISR, deferred work, runtime task, or application subscriber?
7. **At which boundaries can latency be measured?** From origin, kernel, runtime dispatch, to completed processing?

**Hardware interrupts** notify the CPU/kernel of a hardware condition. **CPU exceptions/traps** arise from instruction execution or CPU control-transfer mechanisms. **OS signals** notify a process/thread of a condition according to OS semantics. **Application events** represent changes or outcomes in the application domain. They can follow one another in the same processing flow, but their names and contracts are not interchangeable.

In **RUNTIME_FUNDAMENTALS**, understanding the boundaries between hardware, CPU, operating system, and application helps trace a notification's path from its origin to where it is handled. This is valuable when designing drivers, runtimes, event loops, signal handling, and messaging systems; the principles apply to programs and software in general, independent of programming language.

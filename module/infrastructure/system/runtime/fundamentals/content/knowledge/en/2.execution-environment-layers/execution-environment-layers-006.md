# Running Directly on Hardware vs. Running Inside an Operating System

For a program to operate, it must have a processor to execute instructions, memory to store code and data, and a way to interact with required resources. However, **a program does not necessarily require an operating system to run**. Some software executes directly on hardware, whereas many other applications rely on an operating system to be granted resources and use devices.

Within the scope of understanding **runtimes of programs and software in general**, independent of programming language, these two models show how the **execution environment** is organized and **who is responsible for providing services at runtime**. They do not dictate which language a program is written in, nor do they imply whether a computer has machine code or not.

## 1. Two Ways to Organize the Execution Environment

### 1.1. Running Directly on Hardware (Bare-Metal)

In application development contexts, **bare-metal** usually refers to the case where software executes on hardware **without an application-managing operating system** in between. The software itself must directly handle, or integrate components that handle, necessary duties such as initialization, device access, interrupt handling, and resource management.

~~~text
        SOFTWARE RUNNING DIRECTLY
┌──────────────────────────────────┐
│ Program / firmware               │
│ - application logic              │
│ - startup code                   │
│ - interrupt handling, I/O control│
│ - needed runtime mechanisms      │
├──────────────────────────────────┤
│ Hardware                         │
│ CPU, RAM, code storage, timers,  │
│ device controllers, peripherals  │
└──────────────────────────────────┘

A bootloader or base firmware may run
before the main program begins.
~~~

A classic example is microcontroller control software: after the device powers on, control code starts up and continuously reads sensors, computes, and updates control signals. If scheduling, dynamic memory regions, or complex communication are needed, the program or accompanying libraries must provide the corresponding mechanisms.

**Bare-metal does not mean "without any intermediate software".** The device may still use code in ROM, initialization firmware, support libraries, a bootloader, or a device control layer. The distinguishing point is that **no operating system is standing in to manage the execution of that application**.

### 1.2. Running Inside an Operating System (OS-Hosted)

In the common model on personal computers, phones, and servers, an operating system initializes and manages the environment used by applications. Ordinary applications run in **user space** and ask the operating system to perform operations requiring higher privileges, such as opening files or communicating with devices.

~~~text
           APPLICATIONS RUNNING UNDER AN OS
┌──────────────────────────────────────────────┐
│ App A            App B            Service C  │
│ Libraries and supporting runtime of each app │
├──────────────────────────────────────────────┤
│ System interface: system calls, APIs         │
├──────────────────────────────────────────────┤
│ Operating system kernel                      │
│ Manages processes, memory, devices, rights,  │
│ scheduling, interrupt handling & resources   │
├──────────────────────────────────────────────┤
│ Hardware                                     │
└──────────────────────────────────────────────┘

Firmware/bootloader may participate in the boot phase.
~~~

The diagram above is a **conceptual model**, not a claim that every operating system has the exact same architecture. Functions may reside in the kernel, service processes, libraries, or other layers. For example, a device *driver* may operate in the kernel or in user space depending on OS design.

Note an important point: **the CPU still directly executes the program's machine instructions**. The operating system does not sit around "interpreting every instruction" of every application. Its main role is to create and manage execution contexts, distribute resources, coordinate work, and provide interfaces to access machine capabilities.

### 1.3. Core Similarities

Despite different organization, both models require:

- A way to take the system from a non-running state to **startup code**.
- Rules defining **where code and data reside** and how memory is used.
- A way for the CPU to switch among processing steps, receive events, or handle interrupts if the system uses them.
- Mechanisms to access resources the program needs.
- Ways to handle errors, halt, or restart suited to the system's goals.

These mechanisms fall under **runtime support** in the functional sense. They may be provided by the application, libraries, firmware, or the operating system; they do not have to be concentrated in a single component named "runtime".

## 2. Program Lifecycle When Running Directly on Hardware

### 2.1. From Power-On to Processing Work

A typical bare-metal startup path may include the following steps, though the exact order and components depend on hardware architecture:

1. **Reset/power-on:** the processor starts from a hardware-defined location or boot rule.
2. **Minimal initialization:** startup code prepares essential components, potentially including clocks, memory regions, stack, interrupt vector table, and peripheral state.
3. **Preparing program data:** some systems copy initialized data from non-volatile storage to RAM, zero-initialize initial data regions, and invoke necessary initialization routines.
4. **Running application logic:** the program loops to process work, responds to interrupts, or executes tasks on its own schedule.
5. **Halt, sleep, or reset:** the device may have no concept of "process exit"; the application runs until power state changes, reset, or replacement.

Conceptual example, not belonging to any specific language:

~~~text
initialize_memory_and_peripherals()
setup_timer()

while device_is_operating:
    data = read_sensor()
    result = process(data)
    update_output(result)
    wait_for_event_or_next_cycle()
~~~

The pseudocode does not imply every bare-metal program has an infinite loop. Some tasks may run only when triggered by an **interrupt**, finish, and return control to a wait state; others may put the device into a sleep mode to save power.

### 2.2. Accessing Resources Close to Hardware

In this model, the program can control peripherals through **device registers** mapped into the address space (*memory-mapped I/O*), CPU-specific instructions, or provided hardware interfaces. For example, to turn on a signal pin, code may need to configure the pin's mode register and write a value to the output register.

However, "close to hardware" **does not mean every bare-metal application writes registers directly**. Programs can still call hardware control libraries (*hardware abstraction layer*, HAL) to avoid repeating complex, chip-specific operations.

Having no operating system also does not automatically create memory protection or fault isolation. If hardware provides a memory protection unit (*MPU*) or memory management unit (*MMU*), bare-metal software can still actively configure them; if unused, writing to a bad address can directly affect other memory regions.

### 2.3. Interrupts, Concurrency, and Timing

Bare-metal does not mean doing only **one thing**. Systems can use interrupts, multiple processing cores, DMA (direct memory access), event loops, or a custom-written scheduler. However, whoever designs the software must decide how these activities coordinate, share data, and avoid conflicts.

Example: a program reads a sensor in the main loop, while a timer triggers an interrupt to sample at exact intervals. If both the interrupt handler and the main loop update a variable, appropriate synchronization rules must exist to avoid reading inconsistent state.

**Having no operating system does not automatically guarantee accurate response times.** Latency still depends on how long interrupts are masked, peripherals, memory, algorithms, and resource-competing activities. While bare-metal architecture can help control execution paths directly, real-time behavior still needs to be designed and verified.

## 3. Lifecycle of an Application Running Inside an Operating System

### 3.1. The Operating System Prepares the Execution Context

Before a typical application begins, the operating system has already booted the kernel and prepared foundational mechanisms. When a user or service requests launching a program, the OS generally:

1. Creates or activates a **process** along with associated management structures.
2. Loads or maps necessary components into the process's address space; prepares stack, data, and appropriate dependencies.
3. Configures access permissions, initial resources, arguments, and environment information.
4. Provides execution capability via the scheduler; the CPU begins executing application instructions.
5. When the application exits or is stopped, records the outcome and reclaims resources belonging to the OS's responsibility.

This is a **generalized** flow. Systems may share components across processes, demand-load code, or use other application models; not every piece of software on an operating system starts in the exact same way.

### 3.2. How Does an Application Request Services?

Ordinary applications do not arbitrarily control every device or alter machine protection mechanisms. When needing a managed resource, it calls an **API**; the API may lead to a **system call** asking the kernel to perform a privileged operation.

~~~text
Application wants to read a file
       │
       ▼
Calls library or API read operation
       │
       ▼
When needed, transitions to system call
       │
       ▼
OS kernel checks permissions / state
       │
       ▼
File system, buffers, drivers, and device
       │
       ▼
Data or error is returned to the application
~~~

Not **every library call** leads to a system call. Arithmetic operations, many data-processing operations, or accesses to validly mapped memory can occur entirely in user space. Conversely, a file-read operation may be served from a buffer/cache without touching the physical device at that moment.

Pseudocode for a task running inside an operating system:

~~~text
file = open_input_file(path)
if open_failed:
    log_error_and_exit()

data = read(file)
close(file)
result = compute(data)
write_output_file(result)
exit_with_appropriate_status()
~~~

Seen from the application, these are file operations. Seen from the execution environment, the operating system may have managed access permissions, data mapping, buffers, CPU scheduling, and device error handling.

### 3.3. Resource Isolation and Sharing

A typical multitasking operating system allows multiple processes to operate concurrently over time. The **scheduler** decides which process/thread gets a chance to use the CPU. **Memory management mechanisms** can create private address spaces so one process cannot freely read/write another process's memory. **Access permissions** govern the use of files, devices, and sensitive capabilities.

These capabilities are **mechanisms** rather than absolute guarantees: the degree of isolation depends on hardware, OS architecture, configuration, and potential vulnerabilities. Applications must still handle allocation failures, out-of-memory conditions, missing permissions, resource limits, stop signals, or failed network accesses.

In this model, an application typically has a **process lifecycle**: start, run, possibly wait, resume, and terminate. For long-running servers, a process may stay alive across very many requests; each request is merely a slice of work within the process's lifetime.

## 4. Comparison by Runtime Responsibilities

| Aspect | Running Directly on Hardware | Application Running Inside an OS |
|---|---|---|
| **Startup** | Startup code/firmware prepares state, then hands off to program | OS is already booted, creates context for app, and transfers execution control |
| **Management unit** | Usually the whole program on the device; may organize multiple tasks itself | Usually processes, threads, and OS task mechanisms |
| **Peripheral access** | Can use device registers, HAL, or integrated drivers | Usually via APIs, OS, and drivers; access permissions are controlled |
| **Memory** | App and support components actively lay out, allocate, reclaim; protection depends on hardware/config | OS handles mapping, base allocation, permissions, isolation; app still manages its own memory usage |
| **Coordination** | Loops, interrupts, timers, or software-implemented scheduler | OS scheduler together with coordination mechanisms inside the application |
| **Errors and crashes** | Severe errors can hang or reset the entire device | App errors can be isolated at process level, though kernel/driver errors can still affect the whole system |
| **Shared resources** | Depends on the program organizing sharing and protection itself | OS provides sharing policies and mechanisms |
| **Portability** | Usually tightly coupled to hardware configuration and peripheral interfaces | APIs/ABIs and drivers can hide device details, though platform dependencies remain |
| **Timing conditions** | Can control execution path more directly; still must analyze actual latency | May face CPU scheduling contention and system tasks; some OS/RTOSes have real-time mechanisms |
| **Resource overhead** | Can minimize memory and background components | Management, isolation, and service overhead is usually larger, in exchange for many shared capabilities |
| **Updates and maintenance** | Usually requires custom-designed update, monitoring, or recovery mechanisms | Can use platform process management, logging, software packaging, and update mechanisms |

**The comparison table expresses tendencies, not laws.** A complex bare-metal system can still consume substantial resources; a tiny embedded OS can still run on constrained devices. Having or lacking an OS does not by itself determine speed, safety, or real-time responsiveness.

## 5. Tracing the Same Task Across Two Environments

Suppose a device needs to **read temperature and turn on a fan if it exceeds a threshold**.

### Option A: Bare-Metal Program

~~~text
Power on
  → startup code configures RAM and peripherals
  → program schedules sensor reads
  → interrupt or loop triggers sensor read
  → driver/HAL or direct code fetches device value
  → program checks temperature
  → writes fan control signal
  → continues waiting for next cycle
~~~

Runtime responsibilities are concentrated in firmware and supporting libraries. If the sensor fails to respond, the program needs handling rules such as retrying, reporting a fault, or placing the fan in a safe state. If precise sampling timing is required, the program must control interrupt masking and completion times of other work.

### Option B: Application on an Operating System

~~~text
Operating system is already booted
  → launches controller process
  → application requests data from sensor interface
  → OS/driver supplies value or returns error
  → process is scheduled to process data
  → application requests updating fan state
  → OS/driver forwards request to device
  → application waits for next cycle
~~~

In this option, the OS lets the application coexist with logging services, a user interface, or data transmission. In return, the design must account for device access permissions, CPU scheduling, power policies, and background services affecting latency.

Both options share the same **business goal**, yet their responsibility boundaries differ. It is not "temperature" or "fan threshold" that decides whether there is an OS; it is an execution environment architectural decision.

## 6. Boundaries Very Easy to Confuse

### 6.1. An Operating System Also Runs on Hardware

In everyday speech, one might hear "an operating system running on bare-metal". That means **the OS itself operates directly on a physical machine**, as opposed to running inside a virtual machine. Yet when comparing **application runtime models**, a "bare-metal application" means the application **does not rely on an operating system to manage its execution**. Those two usages talk about **different subjects**.

Therefore, the fact that an OS kernel contains code accessing hardware directly **does not turn all OS-managed applications into bare-metal applications**.

### 6.2. Firmware and Bootloaders Are Not Automatically Operating Systems

**Firmware** is software tied to a device or hardware platform, typically responsible for initialization and low-level functions. A **bootloader** is a component that locates, prepares, and transfers control to the software that needs to run next. A bare-metal program can still boot via them. Only when appropriate OS-style execution management mechanisms exist do we speak of an OS layer; the mere presence of firmware/bootloader is insufficient to conclude that.

### 6.3. An RTOS Is Still an Operating System

A **real-time operating system (RTOS)** typically provides tasks, scheduling, synchronization, or APIs supporting timing constraints. It can be very small and run on a microcontroller, yet an application relying on an RTOS is still **using an operating system layer**.

Do not equate "runs on a microcontroller" with "bare-metal without OS". Nor should one conclude that all software using an RTOS automatically meets deadlines; that depends on design, configuration, load, and verification.

### 6.4. Virtual Machines and Containers Are Different Layers

A **system virtual machine** can provide virtual hardware for a guest operating system to boot and manage applications. Applications inside a guest OS still run **under an OS**, even though the hardware is virtualized.

Typical **containers** are a way to package, isolate, and distribute applications based on OS kernel mechanisms. Applications inside a container still depend on an OS kernel; a container does not make an application bare-metal.

A platform may combine **hardware → virtualization layer → OS → container → application**. More layers do not necessarily mean slower on every task, and layer count by itself cannot substitute for measuring actual latency, resources, or isolation capability.

### 6.5. An Application Runtime Is Not Synonymous with an Operating System

An application running inside an OS may carry memory allocation libraries, event handlers, an interpreter, or an execution virtual machine. Those are **application runtime support components**, while the OS continues providing many underlying platform services.

Bare-metal can also have initialization libraries, interrupt handling, memory management, or task coordination. Therefore, **having a runtime does not mean having an operating system**, and **having an operating system does not mean every runtime service is provided by the OS**.

## 7. Choosing an Environment Based on System Requirements

There is no single best choice for every program. When deciding whether a program should run directly or under an OS, clarify these questions:

| Design Question | Implication for Decision |
|---|---|
| How constrained are memory, power, and processing resources? | A minimalist model may fit when limits are very tight; measure whole-system overhead. |
| Is it necessary to run multiple independent applications or share the device? | An OS generally helps organize processes, permissions, and shared resources. |
| Must specific processing deadlines be met? | Must analyze execution path, interrupts, scheduling, and worst-case latency; bare-metal or a real-time-capable platform may be used. |
| Are file, network, storage interfaces, or many driver types needed? | An OS can reduce the amount of foundational code the application must develop itself. |
| Can a fault in one component be allowed to affect the entire device? | Must evaluate hardware/software isolation, supervision, and recovery mechanisms. |
| Must the software be easily portable across multiple hardware targets? | APIs and abstraction layers can help reduce coupling to device specifics. |
| Who maintains drivers, updates, security, testing, and fault recovery? | Must count total development and operations cost, rather than only initial code size. |

For example, a single-function controller with a clear cycle and small memory budget may suit bare-metal firmware. A server needing networking, files, monitoring, multiple processes, and resource protection usually benefits from an OS. A complex control system with real-time requirements may choose an RTOS or hybrid architecture depending on constraint strictness.

## 8. Identifying Which Layer a Fault Originates In

When a program encounters an issue, identifying the responsible layer helps find the root cause faster:

| Symptom | Bare-Metal: Where to Check | Under OS: Where to Check |
|---|---|---|
| Fails to start processing after power-on or launch | Reset vector, startup sequence, clocks, memory, chip configuration | System startup, program path, loader, permissions, dependencies |
| Device does not respond | Registers, wiring, peripheral config, driver/HAL, interrupts | Permissions, APIs, drivers, device state, system interface |
| Corrupted results when multiple tasks run | Shared access between interrupts/loop/cores, memory ordering | Data races between threads/processes, synchronization, application bugs |
| Slow or misses processing deadlines | Masked interrupts, long tasks, device/memory, custom scheduler design | Scheduling, system load, I/O, priority policies, wait points |
| Program stops abruptly | Memory access fault, watchdog, power fault, interrupt/exception | Process crash, resource exhaustion, signals, OS/driver bug, or hardware fault |

Do not assert the root cause from the symptom alone. The same "reading sensor slowly" symptom can stem from the device, communication, algorithm, or task coordination in either model. Good practice is to **record the operation's path**, identify where time is spent, and measure in the real environment.

## 9. Self-Check

**Question 1.** A program uses a bootloader to start up, then directly reads devices and handles interrupts, with no OS managing the application. Is it bare-metal?

**Answer:** Yes, according to the classification of application execution environments. A bootloader does not automatically turn the environment into OS-hosted.

**Question 2.** Does an operating system have to interpret every machine instruction of a running program?

**Answer:** No. The CPU still directly executes instructions. The OS manages contexts, resources, permissions, and provides service interfaces when needed.

**Question 3.** Can a bare-metal program without an OS handle interrupts and multiple tasks?

**Answer:** Yes. The program can use hardware mechanisms and a self-implemented scheduler; it must design coordination and synchronization itself.

**Question 4.** Is an application running on a small RTOS in a microcontroller bare-metal without an OS?

**Answer:** No, if the application relies on the RTOS to manage execution. Hardware size does not decide the existence of an OS.

**Question 5.** Does an application running inside a container bypass the operating system?

**Answer:** No. Containers typically rely on OS kernel mechanisms to run and isolate applications.

**Question 6.** Which model is always faster and better at real-time responsiveness?

**Answer:** One cannot conclude solely from the model name. One must examine timing requirements, actual execution paths, interrupts, scheduling, hardware, algorithms, and measure under appropriate load conditions.

**Key takeaway:** The main difference between the two environments is the **boundary of responsibilities**. When an application runs directly on hardware, device software bears most of the responsibility for setup and operation. When an application runs under an operating system, the OS provides many common mechanisms to create execution contexts, coordinate, and protect resources. Both have **run times** and **runtime support mechanisms**, even though those mechanisms sit at different layers.

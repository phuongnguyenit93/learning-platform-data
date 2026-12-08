# How the CPU, Memory, Controllers, and Peripherals Coordinate

In the **Computer Science System Foundations** module, computer architecture explains how hardware components work together to execute programs. A running program does not need only the CPU. The CPU must fetch instructions and data from the memory system; peripherals must exchange data with memory or the CPU; controllers must coordinate device operations; and interconnection paths must deliver data, addresses, and control signals to the right places.

A computer can be pictured as a system made of four component groups: the **CPU** processes instructions, **memory** holds active programs and data, **controllers** manage device access and operation, and **peripherals** perform input, output, storage, or communication. These components communicate via buses or internal links and interconnection networks inside the computer.

This lesson focuses on explaining the role of each component and how they coordinate in scenarios such as the CPU reading data from RAM, a keyboard sending an event, or an SSD transferring data into memory via DMA.

## Learning Objectives

After this lesson, learners can:

- Describe the roles of the CPU, memory, controllers, and peripheral devices.
- Explain the fetch, decode, and execute cycle at a high level.
- Distinguish registers, cache, RAM, and persistent storage.
- Explain the roles of the memory controller and device controllers.
- Distinguish the address bus, data bus, and control bus in a basic architectural model.
- Explain how devices exchange data with the CPU and RAM via polling, interrupts, and DMA.
- Describe a complete I/O flow involving the operating system and drivers.

## 1. The Four Main Component Groups

### CPU: Executing Instructions and Coordinating Processing

The **CPU** (*Central Processing Unit*) executes a program's machine instructions. It performs arithmetic and logic operations, comparisons, branches, address calculations, control-flow management, and coordinates with other components to read or write data.

A modern CPU may contain multiple cores. Each core has execution units and its own register set or is organized according to a specific architecture; cores may share some cache levels and other resources. Depending on system design, the CPU also often contains the memory management unit, memory controller, or high-speed interfaces.

The basic logical components commonly used to describe a CPU core include:

- **Control Unit (CU):** decodes instructions and issues control signals to coordinate the operation of units within the CPU.
- **Arithmetic Logic Unit (ALU):** performs arithmetic operations, logic operations, and basic comparisons.
- **Registers:** very small, fast storage areas inside the CPU used to hold operands, addresses, intermediate results, and execution state.
- **Datapath:** internal units and pathways that move data between registers, the ALU, and other execution components.

The CPU does not store entire programs and long-term data by itself. It continuously fetches information from the memory system and communicates with controllers when device access is needed.

### Memory: Holding Instructions and Data

**Memory** provides storage for programs and data for the CPU to access. Computer systems have multiple memory types with different speeds, capacities, costs, and purposes.

- **Registers** reside inside the CPU core, with very low latency and small capacity.
- **Cache** holds copies of recently used instructions or data to reduce how often the CPU must access RAM. Cache is typically organized into multiple levels such as L1, L2, and L3.
- **RAM** (*Random Access Memory*) holds active programs and data. RAM typically loses its contents when power is removed.
- **Storage memory** such as SSDs and HDDs retains data longer-term than RAM, but typically has much higher access latency than registers, cache, and RAM.

These memory types form a **memory hierarchy**. The CPU usually looks for data in registers and cache first; when cache does not have the required data, the hardware continues fetching from a lower memory tier, typically RAM. If the data is not yet in RAM, the operating system may need to read it from a storage device.

### Controllers: Managing Access and Operations

A **controller** is hardware or specialized logic responsible for managing a component or data-exchange path. For example:

- **Memory controller:** handles RAM read/write requests, schedules accesses, and issues the required commands to DRAM.
- **Device controller:** manages the operation of a device or group of devices, receives commands, tracks status, and exchanges data.
- **Storage controller:** manages communication with devices such as SSDs or HDDs; many modern drives have their own internal controller.
- **USB controller** or other I/O controller blocks manage communication with peripherals over the corresponding standard.

Controllers may reside inside the CPU, chipset, SoC, peripheral device, or be split across multiple components. Therefore, not every computer has a separate standalone chip for each controller.

### Peripherals: Interacting with the Outside World

A **peripheral device** is a device that supplies data to the computer, receives data from the computer, or performs an input/output function. Examples include keyboards, mice, displays, printers, network cards, webcams, SSDs, sensors, and audio devices.

Peripherals vary greatly in speed and operating behavior. A CPU can perform billions of operations per second, whereas a keyboard only generates data when a user presses a key. A network card may receive data continuously according to network traffic, while a storage drive transfers data per read or write request. Controllers allow the CPU to work with devices that have their own characteristics without requiring the CPU to directly manage low-level electrical signals.

## 2. The Fetch, Decode, and Execute Cycle

A program loaded into memory is executed by the CPU through the *instruction cycle*. Introductory models typically divide the cycle into three steps:

1. **Fetch:** the CPU uses the *Program Counter* (PC) to determine the next instruction's address, then fetches the instruction from cache or memory.
2. **Decode:** the control unit decodes the opcode to determine the operation to perform, operands, and data sources.
3. **Execute:** execution units perform the operation, compute an address, access data, or alter control flow.

After executing, the CPU updates state and proceeds to the next instruction. Some instructions require multiple steps, such as reading data from memory, performing an operation, and writing back the result. Modern CPUs also use pipelining, out-of-order execution, and many other techniques, so parts of different instructions can operate simultaneously in an overlapping manner. The three-step cycle is a conceptual model that helps explain component roles, not the complete micro-schedule of every CPU.

For example, for an addition of two values already in registers:

```text
Register A ----+
               +----> ALU performs addition ----> Result register
Register B ----+
```

If an operand is not yet in a register, the CPU must load the data from cache or RAM first. Loading data can take many more cycles than an ALU addition, so the memory hierarchy strongly impacts program performance.

## 3. How Does the CPU Access Memory?

The CPU needs a way to specify a data location and transfer the contents to read or write. In a basic architectural model, communication between the CPU, memory, and other components is often explained using three signal groups:

| Group | Function | Example |
|---|---|---|
| Address bus | Indicates the location or device the operation targets | Memory address to read |
| Data bus | Carries data between components | Value read from RAM or data the CPU needs to write |
| Control bus | Carries operation control and status signals | Read/write, acknowledgment, request, or interrupt |

When the CPU reads a memory location, it issues a request with the target address and a read signal. The memory controller receives the request, coordinates the operation with DRAM if needed, and returns the data to the CPU. When writing, the CPU provides the address, data, and corresponding write signal.

In modern computers, there are not always three shared bundles of bus wires matching this simple model. Many systems use point-to-point links, switched interconnect networks, or internal fabrics. However, distinguishing **address**, **data**, and **control** remains useful for understanding what information must be exchanged.

### Memory Controller

The *memory controller* is the logical bridge between memory access requests from the CPU or DMA devices and the RAM modules. It translates requests into operations suitable for the memory technology, schedules access timing, and manages characteristics such as memory rows, DRAM refresh, and contention among multiple access sources.

In many modern CPUs, the RAM controller is integrated directly into the CPU or SoC. This reduces latency and improves coordination between processing cores and memory. Some systems still have additional control or expansion components in a chipset.

### The MMU Is Not the Memory Controller

Two components easily confused are the **MMU** and the **memory controller**:

- **Memory Management Unit (MMU)** supports translating virtual addresses used by programs into physical addresses, while enforcing memory access permissions according to architectural mechanisms.
- **Memory controller** handles physical memory access requests and controls communication with RAM.

For example, a program instruction accesses a virtual address. The MMU and address-translation structures determine the corresponding physical address. Afterward, the access request may pass through cache; if RAM must be accessed, the memory controller coordinates the operation with DRAM.

## 4. Internal Interconnects and Connecting Buses

The CPU, RAM, and controllers need connection paths to exchange data. **Bus** is a term commonly used for a set of transmission lines and communication rules between components. In classical models, multiple components could share one bus. In modern computers, internal interconnects typically combine multiple link types and switched structures to meet bandwidth and scalability requirements.

A high-level diagram can be represented as follows:

```mermaid
flowchart TB
    CPU[CPU: cores and cache] <-->|Requests / data| MC[Memory controller]
    MC <-->|Read / write| RAM[RAM]
    CPU <-->|I/O link| IO[I/O controller / chipset]
    IO <-->|PCIe, USB, or appropriate link| DEV[Peripheral device]
    DEV -.->|DMA when supported| RAM
```

The diagram is a functional model. In a specific machine, the memory controller may reside inside the CPU, I/O controllers may be distributed across the SoC or chipset, and devices may connect through multiple layers of switches or bridges.

Several common interconnect technologies:

- **PCI Express (PCIe):** high-speed link commonly used for graphics cards, network cards, controllers, and NVMe SSDs.
- **USB:** common connection standard for keyboards, mice, webcams, external storage, and many other peripherals.
- **SATA:** interface commonly found on SATA storage drives.
- **DDR memory interface:** interface between the memory controller and DRAM.
- **SoC internal interconnect:** connects the CPU, GPU, memory controller, and functional blocks within a system-on-chip.

Each technology defines how devices send data, receive data, exchange status, and coordinate link usage rights. Interface standards ensure components are compatible at the signal and protocol levels.

## 5. Device Controllers and Control Registers

The CPU typically communicates with a device controller through a set of registers or command queues. These registers may hold:

- **Control register:** the CPU writes commands or configuration to ask the device to perform work.
- **Status register:** the device or controller updates it to report ready, busy, completed, or error.
- **Data register:** holds data or information related to an I/O operation.
- **Address/buffer register:** specifies a memory region or buffer involved in the operation, depending on device design.

For example, a driver may write a read command into an SSD controller's queue, then notify the controller that a new command is available. The controller performs the request and updates status upon completion.

### Memory-Mapped I/O

With **memory-mapped I/O (MMIO)**, a range of physical addresses is dedicated to device registers or memory regions. The CPU uses address read/write operations to access them. MMIO regions are not ordinary RAM: reading or writing can trigger hardware actions or return device status.

For example, a driver reads a status register to check whether a device has finished, or writes to a control register to start an operation. MMIO accesses must obey ordering, access-size, and caching rules specified by the architecture and the device. Drivers typically rely on OS APIs rather than arbitrarily reading/writing physical addresses.

Some architectures also support **port-mapped I/O**, where devices have a separate I/O address space and the CPU uses dedicated instructions to access them. The implementation depends on the processor architecture and platform.

## 6. Three Ways to Coordinate I/O: Polling, Interrupts, and DMA

The CPU and devices have different speeds and operating rhythms. The system needs mechanisms to know when a device is ready, has received data, or has completed work. Three fundamental techniques are polling, interrupts, and DMA.

### Polling: The CPU Actively Checks

**Polling** is when the CPU or driver periodically reads a status register to check whether the device is ready.

```text
CPU/driver                    Device controller
    |                                  |
    |------ read status -------------->|
    |<----- busy ----------------------|
    |                                  |
    |------ read status -------------->|
    |<----- completed -----------------|
    |                                  |
    +------ process result             |
```

Polling can be simple and effective when a device responds very quickly or when the system needs tight control over checking times. However, if polled too frequently, the CPU wastes cycles asking for status even when there is no work to handle. If polled too infrequently, the system may detect events slowly.

### Interrupt: The Device Signals an Event

An **interrupt** allows a device or controller to notify the CPU when an event needs handling, such as an I/O operation completing or new data arriving. The CPU pauses the current execution thread at an appropriate architectural point, saves necessary state, and jumps to an *interrupt handler*. After handling the required work, the CPU can resume its previous work.

```text
Device / controller              CPU
        |                         |
        |--- raise interrupt ---->|
        |                         | save necessary state
        |                         | run interrupt handler
        |                         | acknowledge / handle event
        |                         | resume previous thread
```

Interrupts prevent the CPU from constantly querying devices. However, interrupts also have overhead: the CPU must switch execution context, run the handler, and may need to defer or coalesce multiple events to avoid overload. Some devices use message-signaled interrupts such as MSI/MSI-X rather than only dedicated physical interrupt lines.

### DMA: The Device Exchanges Data Directly with Memory

**Direct Memory Access (DMA)** allows a controller or DMA-capable device to transfer data between the device and RAM without the CPU copying every byte or word. The CPU still participates in setting up the operation, but large data transfers can be carried out independently by hardware.

A typical DMA cycle:

1. The driver prepares a buffer in RAM and checks platform requirements.
2. The CPU/driver configures the buffer address, transfer direction, size, and parameters for the device or DMA controller.
3. The device transfers data between the device and memory.
4. On completion or error, the device reports status, usually via an interrupt.
5. The driver confirms the result and passes the data to the rest of the operating system or application.

DMA reduces direct CPU copying work and can increase I/O throughput. However, DMA does not mean the CPU is completely uninvolved. The CPU still sets up requests, manages buffers, handles completion, and ensures proper data access permissions.

On systems with caches, the platform must ensure consistency between DMA data and CPU caches. Some systems have coherent DMA, where hardware maintains consistency; other systems require the driver or DMA API to perform cache synchronization operations. Drivers must also use proper DMA addresses: the address a device sees may differ from the CPU's virtual address, especially when an IOMMU is present.

### Comparing the Three Techniques

| Technique | Who actively detects completion? | Advantages | Costs or limitations |
|---|---|---|---|
| Polling | CPU/driver checks status | Simple, controllable check timing | Can consume CPU cycles or detect slowly |
| Interrupt | Device/controller notifies CPU | CPU can do other work while waiting | Interrupt handling overhead and risk of excessive interrupts |
| DMA | Hardware transfers data; CPU handles setup and completion | Efficient for large data blocks | Requires buffer, DMA address, and cache coherence management |

These techniques can be combined. For example, a network card uses DMA to place packets into RAM and an interrupt to signal incoming data; under heavy load, the driver may switch to polling or batch multiple packets to reduce interrupt frequency.

## 7. Role of the Operating System and Drivers

Hardware provides capabilities to read, write, and control devices, but applications rarely manipulate device registers directly. The operating system provides an abstraction layer and controlled access.

A **device driver** is software in the operating system that knows how to communicate with a specific type of device or controller. The driver translates OS-level requests into commands and operations suitable for the hardware, while handling status, interrupts, errors, and I/O completion.

A simple I/O flow can proceed as follows:

```mermaid
flowchart TD
    APP[Application] --> SYS[System call / I/O API]
    SYS --> OS[OS Kernel]
    OS --> DRV[Device driver]
    DRV --> CTRL[Device controller]
    CTRL <--> DEV[Peripheral device]
    CTRL <-->|DMA / data| RAM[RAM]
    CTRL -->|Interrupt / completion status| DRV
    DRV --> OS
    OS --> APP
```

For example, when an application reads a file from an SSD, it calls a file-read API. The operating system checks permissions, locates file metadata, and forwards the request to the storage driver. The driver sends commands to the SSD controller. The controller reads data from flash memory and may use DMA to write the data into RAM. When the operation finishes, the device signals status; the OS updates I/O state and wakes the waiting process. The application then continues processing the data.

Real flows can be more complex due to OS caches, I/O queues, multiple driver layers, buffering, and asynchronous mechanisms. Still, the example shows that the CPU does not need to directly control every internal electronic operation inside the SSD.

## 8. Example: From a Key Press to an Application

When a user presses a key on a USB keyboard, a high-level sequence of operations may occur:

1. Circuitry inside the keyboard detects a change in the key matrix and generates input data.
2. The keyboard's USB controller packages the data according to the device protocol.
3. The computer's USB controller exchanges data with the keyboard over the USB link.
4. The host controller updates its data region or status according to its mechanism and signals an event to the CPU as supported by the system.
5. The USB driver and input device driver process the data, converting it into an OS-level key event.
6. The operating system sends the event to the application currently holding input focus.
7. The application handles the event, such as displaying a character in a text box.

Flow diagram:

```mermaid
flowchart LR
    KEY[Keyboard] --> USB[USB link]
    USB --> HC[USB controller]
    HC -->|Interrupt / data| CPU[CPU]
    CPU --> DRV[Driver and OS]
    DRV --> APP[Application]
```

Protocol details and how the host controller schedules transfers depend on the USB type and device. The key point is that data from a peripheral passes through a controller and driver before becoming an event used by an application.

## 9. Why Do Components Need to Coordinate?

No single component can perform all of a computer's work alone:

- The CPU processes instructions but needs memory to supply instructions and data.
- RAM holds active data but needs the CPU or devices to read/write it.
- The memory controller coordinates DRAM accesses and resolves multiple competing requests.
- Device controllers hide communication details and manage peripheral status.
- Peripherals produce or consume data but need interconnects and system software to exchange it with applications.
- The operating system and drivers distribute access rights, queue requests, and handle errors.

Overall system performance is often limited by the slowest or most contended component. A faster CPU helps little if the program constantly waits on RAM or storage devices. A fast SSD also cannot reach its potential if the bus, controller, driver, or transfer path is constrained. Conversely, DMA, caches, I/O queues, and high-speed links allow components to overlap work, reducing how long the CPU must wait.

## 10. Common Misconceptions

**Assuming the CPU directly controls every device.** The CPU sends requests through controllers and drivers. Controllers handle low-level communication details with devices.

**Treating RAM and SSD as the same type of memory.** RAM is low-latency working memory that typically loses data when power is lost; an SSD is persistent storage with different access mechanisms and characteristics.

**Confusing the MMU with the memory controller.** The MMU supports translating and controlling memory addresses; the memory controller coordinates physical accesses to RAM.

**Assuming a bus is just a single wire.** A bus is a conceptual model for transmission paths and communication rules. Modern machines can use multiple point-to-point links, switches, and fabrics.

**Assuming DMA does not need the CPU.** The CPU/driver still sets up the operation, prepares buffers, and handles completion; DMA lets hardware transfer data without the CPU copying each piece.

**Assuming an interrupt is a separate process or thread.** An interrupt is an event-notification mechanism for the CPU. The OS may do part of the work in interrupt context and defer the rest to another execution mechanism.

**Assuming devices always have a separate standalone controller chip.** Controllers can be integrated into the CPU, SoC, chipset, or the device itself.

## 11. Workflow for Analyzing a Computer Operation

When analyzing a hardware operation, trace the following questions:

1. **Who originates the request?** An application, the CPU, the OS, or another device?
2. **Where is the data located?** In registers, cache, RAM, or a storage device?
3. **Which component processes it?** The CPU, memory controller, I/O controller, or the device itself?
4. **Where does the data travel?** Across which bus, PCIe, USB, memory interface, or internal interconnect?
5. **What is the completion mechanism?** Polling, interrupt, DMA, or a combination?
6. **Which software receives the result?** How do the driver, OS kernel, and application coordinate?
7. **Where might the bottleneck lie?** CPU, cache, RAM, link, controller, device, or I/O queue?

Analyzing along data flow and control flow helps avoid blaming every performance issue on the CPU. It also builds a foundation for deeper study of the memory hierarchy, I/O devices, operating systems, and system architecture.

## Key Takeaways

The CPU executes instructions and coordinates processing; memory provides instructions and data; controllers manage RAM access or device operations; peripherals perform input, output, storage, and communication. Components exchange addresses, data, and control signals over buses or internal interconnects. When performing I/O, the CPU can check status via polling, receive notifications via interrupts, or delegate data transfer to hardware via DMA. The operating system and drivers connect application requests to hardware mechanisms. Understanding data flow and control flow helps explain how a computer works and pinpoint where bottlenecks or errors occur.

# Port-Mapped I/O, Memory-Mapped I/O, and Device Register Access

The CPU needs to exchange data with devices such as storage controllers, network cards, keyboards, timers, and USB controllers. Devices typically provide a set of **registers** for software to send commands, read status, or transfer data. An important question is how the CPU addresses these registers.

Two common models are **port-mapped I/O** (or isolated I/O) and **memory-mapped I/O**. With port-mapped I/O, devices have a separate I/O address space and the CPU uses specialized instructions to access them. With memory-mapped I/O, device registers appear within the physical memory address space and are accessed using ordinary memory read/write operations according to the architecture's rules.

This lesson belongs to the **Devices and Input/Output** chapter in the computer system foundations track. Learners will distinguish the two addressing models, understand the roles of data/status/control registers, trace an I/O transaction, and recognize considerations around access permissions, operation ordering, and side effects when reading or writing registers.

## 1. Devices Communicate with the CPU via Registers

A peripheral device typically has a *device controller* serving as a bridge between the device and the system. The controller provides an interface that the CPU or driver can use. This interface may include:

- **Data register:** receives data sent to the device or provides data the device has just received.
- **Status register:** indicates whether the device is ready, busy, has new data, has completed, or encountered an error.
- **Control/command register:** receives configuration bits or commands to start, stop, reset, and select an operating mode.
- **Configuration or interrupt mask register:** controls features and which event types can raise interrupts.

Register names and counts vary by device. A complex device may provide multiple queues, buffer regions, DMA descriptors, and multiple register groups.

~~~mermaid
flowchart LR
    CPU["CPU"] --> BUS["System interconnect / bus"]
    BUS --> CTRL["Device controller"]
    CTRL --> DEV["Peripheral device"]
    CTRL --> DATA["Data register"]
    CTRL --> STATUS["Status register"]
    CTRL --> CONTROL["Control register"]
~~~

A *device driver* is software that understands the protocol and meaning of the registers. The driver reads status, writes commands, handles interrupts, and coordinates with the OS to provide a stable interface for applications.

## 2. I/O Address Space and Memory Address Space

Before reading/writing a register, the CPU must identify which device and which register are targeted. This depends on the addressing model.

### Port-Mapped I/O: Separate I/O Address Space

In the **port-mapped I/O** model, device registers are placed in an I/O address space separate from the memory address space. Each register or register group has a designated *I/O port* number. The CPU uses specialized I/O instructions to read or write a port.

On the x86 architecture, the IN and OUT instructions are classic examples:

- IN reads data from an I/O port into a CPU register.
- OUT writes data from a CPU register to an I/O port.

I/O port space and memory address space are two distinct domains. Therefore, an I/O port number and a memory address can have the same numeric value while referring to two completely different targets.

~~~mermaid
flowchart TB
    CPU["CPU"]
    INS["IN / OUT instructions"]
    PORT["I/O address space"]
    MEM["Memory address space"]
    DEVICE["Device registers"]
    RAM["RAM"]
    CPU --> INS --> PORT --> DEVICE
    CPU --> MEM --> RAM
~~~

Hypothetical example: a controller has a status register at port 0x60 and a control register at port 0x64. The CPU must use the appropriate I/O instructions to access those ports. These port numbers are illustrative examples only, not a description of a specific device.

### Memory-Mapped I/O: Registers Reside in Memory Address Space

In the **memory-mapped I/O (MMIO)** model, device registers are assigned to a physical address range. The CPU accesses them with memory read/write instructions, syntactically similar to RAM operations. However, this address range is decoded to route transactions to the device instead of RAM chips.

~~~mermaid
flowchart TB
    CPU["CPU executes load/store instructions"]
    VA["Kernel virtual address"]
    PA["Physical address"]
    DEC{"Address decoder"}
    RAM["RAM region"]
    MMIO["MMIO register region"]
    DEVICE["Device controller"]
    CPU --> VA --> PA --> DEC
    DEC -->|"RAM address"| RAM
    DEC -->|"MMIO address"| MMIO --> DEVICE
~~~

Hypothetical example: a controller has a register region starting at physical address 0xF0000000. The status register is at offset 0x00, the control register at offset 0x04, and the data register at offset 0x08. The actual address used by a driver depends on the resource map provided by firmware, the bus, and the OS; one must never pick a fixed address arbitrarily and access it directly.

MMIO is ubiquitous in modern systems, especially on ARM architectures and in PCI/PCIe devices. x86 platforms also use MMIO extensively alongside port-mapped I/O.

## 3. Comparing Port-Mapped I/O and Memory-Mapped I/O

| Criterion | Port-mapped I/O | Memory-mapped I/O |
|---|---|---|
| Address space | Separate I/O space | Physical memory address space |
| Access instructions | Specialized I/O instructions, e.g., IN/OUT on x86 | Architectural load/store instructions |
| Addressing | I/O port number | Physical address of register region |
| Software view | Distinct I/O operations | Read/write operations on mapped addresses |
| Address resource | Uses the I/O port domain | Occupies a range in the physical address map |
| Platform support | Present on some architectures, notably x86 | Very common on modern architectures |

Do not conclude that MMIO is RAM. Both can be accessed using load/store instructions, but RAM stores ordinary data whereas MMIO represents a device control interface. Reading or writing MMIO can trigger hardware actions, change state, or consume data.

## 4. Reading and Writing Device Registers

Drivers typically execute a sequence of operations according to the device specification. For example, to send a byte to a controller:

1. Read the status register to check whether the device is ready to accept data.
2. If the device is busy, wait or do other work.
3. Write the byte to the data register.
4. Write the appropriate bit to the control register to signal new data or start the operation.
5. Monitor completion status or receive an interrupt when the device finishes processing.

~~~mermaid
sequenceDiagram
    participant CPU as CPU / Driver
    participant REG as Device registers
    participant DEV as Device
    CPU->>REG: Read status
    REG-->>CPU: Ready = 1
    CPU->>REG: Write data
    CPU->>REG: Write command / start
    REG->>DEV: Controller starts operation
    DEV-->>REG: Update status
    REG-->>CPU: Complete or raise interrupt
~~~

This is a general sequence. A real device may require writing data first, configuring multiple registers, checking errors, submitting DMA descriptors, or acknowledging interrupts in a specific order defined in the hardware manual.

### Polling: Continuously Checking Status

With **polling**, the CPU or driver repeats status register reads until the device is ready or finished:

~~~c
while ((read_status() & DEVICE_READY) == 0) {
    /* Wait for device ready */
}
write_data(value);
~~~

Polling is simple and can be suitable when wait times are very short or low response latency is needed. However, if the wait is long, the loop consumes CPU cycles without doing useful work. Drivers can use timeouts to avoid waiting indefinitely when a device fails or stops responding.

### Interrupt-Driven I/O: Using Interrupts

With interrupt-driven I/O, the driver configures the device to raise an interrupt when an event occurs, such as operation completion or data readiness. The CPU can run other tasks while the device operates. When an interrupt arrives, the CPU pauses the current execution flow per architectural mechanisms, transfers to an interrupt handler, and performs the required work.

Interrupts reduce the need for continuous polling, but carry context-switching, interrupt handling, and synchronization overhead. Some high-speed devices combine interrupts with batch polling or mechanisms like NAPI in networking systems.

## 5. Data, Status, and Control Registers

A device interface typically has several register types. The meaning of each bit must be taken from the device's technical specification.

| Register type | Role | Example contents |
|---|---|---|
| Data | Transfer I/O data | Received byte, data word to transmit |
| Status | Report status and errors | Ready, Busy, Done, Error |
| Control/Command | Control operation | Start, Reset, Enable, Mode |
| Interrupt mask | Enable or mask interrupt events | Enable interrupt on completion |
| Descriptor/base address | Point to descriptor or buffer region | DMA descriptor ring address |

Some registers have **side effects on read or write**:

- *Read-to-clear:* reading the register clears one or more status bits.
- *Write-one-to-clear (W1C):* writing a 1 to the corresponding bit clears the flag.
- *Write-only:* supports writes only; reading may be invalid or return undefined values.
- *Read-only:* supports reads only; writes are ignored or produce specified behavior.
- *Self-clearing bit:* the bit automatically returns to 0 after hardware accepts the command.

For example, if status is W1C, the driver may need to write a 1 bit to acknowledge interrupt handling. If the driver uses an inappropriate read-modify-write operation, it might accidentally clear other flags just set by the device. Therefore, read each register's rules carefully before operating on it.

## 6. Mapping MMIO in the Operating System

MMIO addresses are typically discovered and described to the OS by firmware or the bus. The driver receives the device's resource region, asks the OS to map that region into kernel virtual address space, and only then accesses it.

General flow:

1. The OS discovers the device and its resource regions.
2. The driver receives the assigned physical address and MMIO region size.
3. The driver requests mapping the MMIO region to a kernel virtual address using the appropriate API.
4. The driver reads/writes registers through the OS I/O access APIs.
5. On device removal or end of resource lifetime, the driver releases the mapping and resources per platform rules.

In the Linux kernel, APIs such as ioremap, readl, and writel are used for many MMIO cases. Exact function names and rules depend on architecture and kernel version; illustrative example:

~~~c
/* Pseudocode in Linux kernel style; requires kernel-assigned resource */
void __iomem *regs = ioremap(device_phys_addr, resource_size);
if (!regs)
    return -ENOMEM;

u32 status = readl(regs + STATUS_OFFSET);
if (status & DEVICE_READY)
    writel(command, regs + CONTROL_OFFSET);

iounmap(regs);
~~~

The snippet above illustrates the idea, not a complete driver. A real driver must check resource bounds, register width, alignment, access rules, I/O ordering, and error handling. One must not plug an assumed address into a user program and dereference it directly.

### Why Do Normal Applications Not Directly Access Arbitrary MMIO Addresses?

MMIO can control real hardware. If an arbitrary process writes to a register, it could reset a device, lose data, alter configuration, or affect the entire system. The OS restricts access and lets privileged drivers manage resource regions.

Some systems allow applications to access device regions through controlled mechanisms, such as driver-managed resource mapping or specialized device interfaces. This requires proper permissions, bounds checks, and synchronization; not every device can or should be directly mapped to user space.

## 7. Memory Characteristics of MMIO Regions

MMIO regions do not have the same semantics as regular RAM. CPU architectures and operating systems may apply special memory attributes to these regions:

- **Uncached or device-policy caching:** prevents the CPU from holding a cached copy that does not reflect the device's latest register state.
- **Device memory / uncached mapping:** marks the address region as having architectural device semantics.
- **Access ordering:** some reads/writes may be reordered by the CPU or bus without appropriate rules or barriers.
- **Width and alignment:** a device may only accept 8-, 16-, 32-, or 64-bit accesses at specified offsets.

For instance, if a driver writes a buffer address register and then writes a START bit, the device must observe the new address before receiving the start command. If transaction ordering is not guaranteed, the device could read an old address. The driver must use proper platform APIs and memory barriers to ensure protocol-required ordering.

**Volatile does not solve all MMIO synchronization issues.** In C, volatile mainly tells the compiler to perform observable accesses according to language rules; it does not by itself guarantee all ordering across CPU, caches, buses, and devices. In the kernel, use dedicated platform I/O primitives instead of crafting volatile pointers and assuming safety.

### Posted Writes and Readback

Some buses or bridges may acknowledge a write operation before the target device has actually processed it. This is a **posted write**. If the driver must ensure the prior write reached the device before proceeding, the platform may require a confirming read (*readback*) or appropriate barrier. This rule must follow bus, CPU, and driver framework documentation; not every device needs the same pattern.

## 8. Port I/O and MMIO in Bus Context

Addresses emitted by the CPU must be routed to the proper destination. The *address decoder* and bus bridges determine whether a transaction targets RAM or a device region. With MMIO, a physical address range is reserved for devices; with port-mapped I/O, transactions use a separate I/O address domain.

On PCI/PCIe, devices can advertise resource regions via Base Address Registers (BARs). A BAR may describe an MMIO region or an I/O port region depending on the device and platform. The OS allocates resource ranges, avoids conflicts, and provides the information to the driver.

PCIe is a packet-based serial link, not a simple parallel bus in the historical sense. Nevertheless, the concepts of address spaces and read/write transactions remain useful for understanding how the CPU and devices exchange data.

## 9. Illustrative Controller Example

Suppose a hypothetical controller has the following MMIO register map:

| Offset | Register | Access | Meaning |
|---:|---|---|---|
| 0x00 | STATUS | Read | Bit 0: READY; bit 1: ERROR |
| 0x04 | CONTROL | Read/Write | Bit 0: START; bit 1: RESET |
| 0x08 | DATA | Read/Write | Data to send or receive |
| 0x0C | IRQ_STATUS | Read/Write (W1C) | Interrupt event flags |

The base physical address assigned to the device is 0xF0000000. The CONTROL register is at base address plus offset 0x04, i.e., 0xF0000004. When the driver writes START, the device begins the operation per the hypothetical protocol.

~~~mermaid
sequenceDiagram
    participant D as Driver
    participant C as Controller
    participant P as Peripheral
    D->>C: Read STATUS
    C-->>D: READY = 1
    D->>C: Write DATA
    D->>C: Write CONTROL.START = 1
    C->>P: Execute operation
    P-->>C: Complete
    C->>C: Set IRQ_STATUS
    C-->>D: Raise interrupt
    D->>C: Read status and acknowledge flag
~~~

This is strictly an educational model. Real hardware may use FIFOs, DMA descriptors, multiple queues, or other acknowledgment mechanisms. You cannot deduce real hardware register maps from this example.

## 10. Connection to DMA

Not all data needs to be read or written byte by byte through registers by the CPU. With **Direct Memory Access (DMA)**, the driver configures the device or DMA controller to transfer a data region between the device and RAM. The CPU can continue other work during the transfer.

A general DMA workflow:

1. The driver prepares the buffer and describes the data region.
2. The OS or driver sets up appropriate DMA mappings so the device can access memory.
3. The driver writes the descriptor address and start command to device registers.
4. The device transfers data directly between the device and RAM via DMA.
5. On completion, the device updates status or raises an interrupt.
6. The driver synchronizes memory and processes the data per platform DMA rules.

~~~mermaid
flowchart LR
    CPU["CPU / Driver"] -->|"Configure descriptor and command"| REG["Device registers"]
    REG --> DEV["Device"]
    DEV <-->|"DMA"| RAM["RAM"]
    DEV -->|"Completion / interrupt"| CPU
~~~

DMA reduces copying work performed by the CPU, but does not eliminate the need for cache synchronization and access permissions. On systems without DMA cache coherence, the driver must use DMA APIs to synchronize buffers before and after device access. Never assume CPU virtual addresses can be used directly as DMA addresses; the system may use bus addresses or IOVAs via an IOMMU.

## 11. Common Register Access Mistakes

1. **Using the wrong addressing model:** using IN/OUT instructions for an MMIO address, or dereferencing a memory address as if it were an I/O port.
2. **Using the wrong access width:** performing a 32-bit read on a register that supports only 8-bit access, or using misaligned access.
3. **Ignoring side effects:** reading a read-to-clear register or writing the wrong W1C pattern, accidentally clearing event flags.
4. **Skipping status checks:** sending a command when the device is not ready or has not finished the previous command.
5. **Failing to guarantee ordering:** writing the START command before the related address or data has reached the device.
6. **Using volatile instead of I/O APIs:** assuming volatile guarantees cache coherence, memory ordering, and bus ordering.
7. **Accessing unallocated regions:** using a guessed MMIO address or a resource region not belonging to the driver.
8. **Waiting indefinitely:** polling without a timeout or error-handling path.
9. **Skipping DMA synchronization:** CPU and device both access a buffer while the driver fails to synchronize as required by the platform.

## 12. Approach to Reading Device Register Documentation

When handed a datasheet or device programming manual, follow this sequence:

1. **Identify the interface model:** does the device use port I/O, MMIO, PCI BARs, a peripheral bus, or another interface?
2. **Read the resource map:** find base addresses, region sizes, and register offsets.
3. **Read the bit tables:** determine read/write permissions, bit meanings, reset values, and side effects like W1C or read-to-clear.
4. **Determine width and alignment:** know whether registers support 8/16/32/64-bit accesses and address alignment requirements.
5. **Trace the operation sequence:** check the order for writing commands, data, acknowledgments, and interrupt handling.
6. **Check memory ordering:** identify which read/write APIs, barriers, or readbacks are needed.
7. **Identify the data transfer mechanism:** polling, interrupt, or DMA; check timeouts and error-handling paths.
8. **Cross-check with the driver framework:** use OS APIs to map, access, and release resources.

## 13. Key Takeaways

Port-mapped I/O uses a separate I/O address space and specialized instructions like IN/OUT on x86. Memory-mapped I/O places device registers in the physical memory address space and lets the CPU access them with load/store instructions under device attributes. In both models, software must understand the register map and device protocol.

Data, status, and control registers form the fundamental interface between driver and controller. Register accesses may have side effects and require specific widths and ordering. **MMIO is not RAM**, and volatile does not replace platform I/O APIs and barrier mechanisms. By understanding address spaces, access rights, and transaction sequencing, learners can explain how the CPU controls devices and how the OS organizes I/O safely.

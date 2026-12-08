# DMA and Data Transfers Between Devices and Memory

When a program reads data from a disk, receives a network packet, or records audio, data must be moved from the device into memory for the CPU and application to use. If the CPU had to read or write every data unit itself, it would spend many cycles on transportation rather than processing content. **Direct Memory Access (DMA)** lets a device controller or DMA controller transfer data directly between a device and memory without involving the CPU in every single transfer.

DMA does not eliminate the CPU's role. The CPU still prepares buffers, describes requests, configures the device, and handles results when the transfer completes. What changes is that hardware performs the bulk of moving data. Consequently, DMA is especially useful for large data transfers or continuous streams such as storage, networking, audio, and video.

This lesson explains DMA principles, the coordination sequence among CPU, device, and memory, transfer types, descriptors and scatter-gather, cache coherence issues, IOMMU, buffer ownership, and mistakes to avoid when programming devices.

## 1. Why Is DMA Needed?

The CPU can communicate with a device by reading or writing its control and data registers. For small amounts of data, this can be simple enough. But if every byte or word of data requires a CPU operation, processing overhead grows rapidly.

For example, a network device receives a 1,500-byte Ethernet frame. If the CPU must read each word from the device data register and write it to RAM, it must execute many reads/writes and loop iterations. During that time, the CPU cannot dedicate its full capacity to other work.

DMA allows a device or DMA controller to:

- Read data from RAM and send it to the device.
- Receive data from the device and write it into RAM.
- Transfer a block of data without the CPU processing every byte.
- Notify the CPU on completion, error, or when further handling is needed.

DMA usually improves throughput and reduces CPU operations per byte. However, it still consumes memory bandwidth and bus/interconnect resources and has setup cost. For very small payloads, DMA initialization overhead can exceed its benefit.

## 2. What Is DMA?

**Direct Memory Access (DMA)** is a mechanism enabling a hardware agent to transfer data between an I/O device and system memory without the CPU executing individual data read/write operations.

The agent performing DMA can be:

- A shared system DMA controller.
- A DMA controller integrated into a device, such as a network card or storage controller.
- A bus-mastering device capable of proactively issuing read/write transactions on the bus or interconnect.

The CPU typically programs the controller's registers or configuration region to specify:

- Source or destination memory address.
- Device address or channel.
- Data transfer direction.
- Number of bytes or units to transfer.
- Options such as interrupt on completion, repeat mode, or descriptor lists.

After receiving valid configuration, hardware executes the data transfer. Upon finishing, it can update status and raise an interrupt for the CPU to handle.

### DMA Does Not Mean Zero CPU Involvement

A DMA transaction typically still requires the CPU at these steps:

1. Allocating or preparing buffer regions.
2. Translating memory addresses into addresses accessible by the device.
3. Configuring the controller or populating descriptors.
4. Handing buffer ownership over to the device.
5. Waiting for or receiving completion notification.
6. Checking status, handling errors, and handing data to the application.

The CPU does not copy every byte, yet it still orchestrates the transaction lifecycle.

## 3. Comparing Programmed I/O, Interrupt-Driven I/O, and DMA

Three common I/O organization approaches:

| Mechanism | How data moves | CPU role | Suitable scenarios |
|---|---|---|---|
| Programmed I/O (PIO) | CPU reads/writes data through device registers | Directly involved in every transfer | Small data, simple devices |
| Interrupt-driven I/O | CPU initiates operation; device interrupts when service or completion occurs | Handles each event/interrupt and may transfer data in handler | Moderate-traffic devices or event-driven operations |
| DMA | Hardware transfers entire blocks between device and RAM | Sets up transaction and processes result | Large or continuous data transfers |

Interrupt-driven I/O and DMA are not mutually exclusive. A device can use DMA to transfer data and then raise an interrupt to signal that a descriptor or block has completed. Interrupts are a notification mechanism; DMA is a data-movement mechanism.

### Example with a Data Block

Suppose an application needs to read 64 KiB from a storage device:

- With PIO, the CPU repeatedly reads data from the device interface and writes it into RAM.
- With simple interrupt-driven I/O, the device may signal readiness piece by piece; the CPU handles interrupts and moves data.
- With DMA, the CPU supplies the buffer address and 64 KiB length; the controller transfers data into RAM and then reports completion.

Modern devices commonly combine request queues, DMA, and interrupts to process many transactions concurrently.

## 4. Basic DMA Operational Flow

Consider a device receiving data that must be written into RAM:

    CPU                 DMA controller/device              RAM
     |                              |                        |
     |-- allocate buffer ---------->|                        |
     |-- address, dir, length ----->|                        |
     |-- issue start command ------>|                        |
     |                              |<----- write data ------|
     |                              |<----- write data ------|
     |                              |<----- write data ------|
     |<--------- interrupt ---------|                        |
     |-- check status ------------->|                        |
     |-- process data in buffer

General sequence:

1. **Prepare the buffer:** the OS or driver selects a RAM region of sufficient size meeting device requirements.
2. **Prepare the DMA address:** the driver uses platform APIs to obtain an address the device is allowed to use.
3. **Configure the transaction:** write address, length, transfer direction, and control flags into registers or descriptors.
4. **Hand off to device:** the driver notifies the device that descriptors are ready, typically by writing a doorbell register or updating a queue index.
5. **Transfer data:** hardware reads/writes RAM over the bus or interconnect.
6. **Complete:** the device updates the descriptor or status register and may raise an interrupt.
7. **Reclaim buffer:** the driver confirms completion, synchronizes caches if required, and then passes data to the next software layer or reuses the buffer.

Exact details depend on bus architecture, device, OS, and driver. Not every system has a separate central DMA controller; many devices perform bus mastering themselves.

### How DMA Shares the Bus or Interconnect

When the CPU and devices both need memory access, the system must arbitrate use of the bus or interconnect. Some classic DMA controllers offer transfer modes such as:

- **Burst mode:** DMA acquires bus access and transfers a contiguous block of data. This gives good DMA throughput, though the CPU or other agents may wait for the bus during the burst.
- **Cycle stealing:** DMA takes individual bus cycles or single accesses interleaved with CPU activity. The CPU can keep running with reduced memory-access opportunities.
- **Transparent mode:** DMA uses the bus only when the CPU does not need it according to controller conditions. This minimizes CPU impact, though transfer speed may be uneven.
- **Demand mode:** the device keeps the DMA request active; the controller continues transferring while requested and stops when the device deasserts or the transaction ends.

These terms are common in traditional DMA controller models. Modern bus/interconnect systems may use multiple queues, priorities, arbiters, and custom transfer mechanisms, so not every device exposes these exact modes.

## 5. Two Data Transfer Directions

DMA direction is defined from the perspective of the device or DMA API. Read the conventions of the API in use carefully, as naming can cause confusion.

### 5.1. Device Writes to Memory (Device-to-Memory)

Examples: a network card receives a packet and writes payload into RAM; a storage controller reads sectors from a drive and puts data into a buffer.

    Device  ───── DMA write ─────>  RAM

The CPU prepares the buffer and hands it to the device. After the device finishes writing, the driver verifies the data is ready before letting software read it.

### 5.2. Memory Sends to Device (Memory-to-Device)

Examples: a network card transmits a packet, an audio controller plays audio samples, or a storage controller writes data out to a drive.

    RAM  ───── DMA read ─────>  Device

The CPU or driver prepares data in RAM, synchronizes caches as required, and hands the buffer to the device. After hardware finishes reading, the buffer can be reused per driver rules.

### 5.3. Why Identify the Direction Correctly?

Transfer direction dictates when the CPU is allowed to read or modify a buffer:

- For device-to-memory, the CPU must not read the destination region as complete data before the device reports write completion and caches are synchronized.
- For memory-to-device, the CPU must not modify data after handing it to the device, unless permitted by the protocol and ownership has been reclaimed.

Synchronizing cache or handing off buffers in the wrong direction can corrupt data even when the DMA address and length are correct.

## 6. CPU Addresses and DMA Addresses

A common mistake is assuming a CPU pointer address can always be written directly into a DMA register. This is not guaranteed.

A system can have multiple address spaces:

- **CPU virtual address:** the virtual address used by a program or the kernel.
- **CPU physical address:** the physical address after translation through page tables.
- **DMA/bus address:** the address emitted by the device on the bus or interconnect to access memory.

CPU virtual addresses typically undergo translation through page tables. DMA devices may not use that same translation mechanism. If an IOMMU is present, the DMA address emitted by the device can be translated through the IOMMU's separate mapping tables to physical RAM pages.

    CPU virtual address
            |
            v
        CPU MMU
            |
            v
      Physical memory

    Device DMA address
            |
            v
          IOMMU
            |
            v
      Physical memory

Do not cast a CPU pointer to a DMA address yourself. The driver must use the OS DMA API to map and obtain a suitable address. The API may return an address different from both the original physical and virtual addresses.

## 7. IOMMU and DMA Access Protection

An **Input-Output Memory Management Unit (IOMMU)** is hardware that manages translation and access control for memory accesses from I/O devices. It plays a role analogous to the CPU MMU, but for DMA transactions.

An IOMMU can:

- Map device DMA addresses to permitted RAM pages.
- Restrict a device to access only authorized memory regions.
- Isolate DMA address spaces across devices or device groups.
- Detect or block DMA accesses to unmapped regions.
- Support device virtualization and environments where physical devices are passed through directly to VMs.

Without an IOMMU or equivalent protection, a bus-mastering device may have broader memory access than intended. A buggy or compromised device could overwrite critical data or read sensitive data.

An IOMMU does not automatically make all transactions safe. The OS must still configure mappings properly, revoke mappings on completion, and avoid letting a device continue DMA into a buffer already reused for another purpose.

## 8. Descriptors and DMA Queues

For frequent data transfers, the CPU does not need to reprogram all registers for every transaction. Instead, the driver prepares one or more **descriptors** (transaction descriptions) in RAM.

A descriptor may contain:

- DMA address of the buffer.
- Data length.
- Transfer direction or operation type.
- Flags indicating last descriptor, interrupt on completion, or special status.
- Linking info to the next descriptor or queue index.

Conceptual structure example:

    Descriptor:
      buffer_dma_address
      length
      flags
      status

The driver writes descriptors into a queue and then notifies the device of new work. The device reads descriptors via DMA, transfers the data, and writes completion status back.

### Ring Buffers

A **ring buffer** uses a fixed-size region of descriptors. Upon reaching the end of the region, the index wraps back to the start. This organization lets memory be reused without shifting all elements.

    +------------------------------------------+
    | D0 | D1 | D2 | D3 | D4 | D5 | D6 | D7   |
    +------------------------------------------+
        ^                ^              ^
        |                |              |
      Consumer         Producer      end of ring

In many designs, the producer index tracks where software has populated descriptors; the consumer index tracks where the device has processed them. There may also be a completion ring where the device writes completion results. Exact naming and ownership of each index depend on the device protocol.

Ring buffers appear in network cards, storage controllers, audio hardware, and many high-speed devices.

## 9. Scatter-Gather DMA

A logical data region may reside across multiple non-contiguous physical memory segments. If a device only accepts one address and one length, the driver might have to copy data into a contiguous region before DMA.

**Scatter-gather DMA** allows a single transaction to reference multiple memory segments:

    Segment 1: address A, length 4 KiB
    Segment 2: address B, length 2 KiB
    Segment 3: address C, length 8 KiB

The device processes the segments in sequence as a single logical data stream. Benefits:

- Reduces data copying between memory regions.
- Enables transferring data from multiple non-contiguous buffers.
- Useful for network packets whose headers and payloads live in separate buffers.
- Can improve memory-management efficiency and throughput.

Scatter-gather must respect device limits on descriptors, maximum segment count, alignment, and per-segment size. If the device does not support it or limits are exceeded, the driver may need to coalesce segments or use a bounce buffer.

## 10. Cache Coherence and DMA Buffer Synchronization

Modern CPUs typically have data caches. When the CPU writes to a RAM region, new data may still sit in cache; when a DMA device reads RAM, it may fail to see the new data if the system does not guarantee coherence or perform required synchronization.

Similarly, when a DMA device writes data into RAM, the CPU cache may still hold an old copy of the same memory region. If the CPU reads from cache without refreshing or invalidating per platform rules, it may see stale data instead of what the device just wrote.

### 10.1. Coherent DMA

On systems with DMA coherence, hardware or the platform maintains consistency between CPU caches and DMA accesses according to architectural rules. This reduces the need for drivers to manually clean or invalidate caches per transfer.

However, coherent does not mean all access ordering is automatically right. Drivers must still obey memory ordering, ownership, and API synchronization rules.

### 10.2. Non-Coherent DMA

On non-coherent systems, drivers may have to synchronize caches explicitly:

- Before the device reads memory prepared by the CPU, clean/flush cache lines containing new data so the data is written out where the device can observe it.
- After the device writes to memory, invalidate or synchronize caches per platform guidelines before the CPU reads the new data.

Exact operation names and timing depend on the architecture, OS, and DMA API. Do not invoke arbitrary cache instructions when using standard DMA APIs; the API normally knows how to perform the right operations.

### 10.3. Synchronizing by Transfer Direction

| DMA direction | Before handing off to device | After device completion |
|---|---|---|
| Memory-to-device | CPU finishes writing data; synchronize so device can read new contents | CPU can reuse after confirming device stopped reading |
| Device-to-memory | Prepare target region; synchronize/ensure no stale cached data masks DMA data | Synchronize so CPU sees data just written by device |

For bidirectional or continuously reused buffers, track the exact moment ownership transfers between CPU and device.

## 11. Ownership: Who Is Allowed to Use the Buffer?

In DMA, a memory region generally has two users: the CPU and the device. At any moment, who has read/write rights depends on the transfer direction and transaction state.

A safe rule is to treat handing a descriptor or buffer to the device as transferring ownership:

1. CPU prepares data and metadata.
2. CPU synchronizes caches and memory ordering per API.
3. CPU publishes the descriptor to the device.
4. Device is permitted to access the buffer per the transaction.
5. Device reports completion.
6. CPU confirms status, synchronizes data, and reclaims usage rights.

If the CPU modifies a buffer while the device is reading it, the device may receive a mix of old and new values. If the CPU reads a buffer while the device is writing it, the application may observe incomplete data. If the CPU reuses a buffer too early, the device may DMA into memory already allocated to another object.

These are synchronization and lifecycle bugs, not merely address calculation bugs.

## 12. Completion Interrupts, Polling, and Interrupt Moderation

After processing a descriptor or finishing a data block, the device needs to notify the CPU. Two common approaches:

- **Interrupt:** the device raises an interrupt so the CPU runs an interrupt handler or corresponding deferred work.
- **Polling:** the CPU or driver periodically checks status or the completion queue.

Interrupts fit when events are not continuous or responsiveness is needed when work arrives. Polling can cut latency and avoid dense interrupt overhead under high load, though it consumes CPU if checking continuously.

High-speed devices often use **interrupt moderation/coalescing**: combining multiple completions into a single interrupt, or only interrupting after a time interval or descriptor count. This lowers interrupt handler entries but may increase latency for some packets or transactions.

Many drivers combine interrupts to signal work and polling to process a batch of completions. For example, a network card may raise one interrupt and the driver then processes multiple receive descriptors in one sweep.

## 13. Example DMA Lifecycle in a Driver

The following snippet is pseudocode, not directly compilable API code. It illustrates the key steps when a device writes data into a buffer:

    buffer = allocate_dma_buffer(size)
    dma_addr = map_buffer_for_device(buffer, DEVICE_WRITES)

    descriptor.address = dma_addr
    descriptor.length = size
    descriptor.flags = INTERRUPT_ON_COMPLETION
    descriptor.status = OWNED_BY_DEVICE

    publish_descriptor_with_required_memory_ordering()
    ring_device_doorbell()

    wait_for_completion_interrupt_or_poll()

    verify_descriptor_status()
    sync_buffer_for_cpu_if_required()
    process_received_data(buffer)

    unmap_buffer_from_device(dma_addr)
    free_dma_buffer(buffer)

In this example:

- allocate_dma_buffer allocates memory suitable for DMA.
- map_buffer_for_device creates a mapping and returns the DMA address used by the device.
- The descriptor describes the data region and ownership state.
- Memory ordering guarantees the device does not observe an incompletely written descriptor before seeing the doorbell.
- After completion, the driver synchronizes data for the CPU if needed.
- The mapping is unmapped only after the device has definitely stopped accessing the buffer.

Real drivers must additionally handle device errors, timeouts, transaction cancellation, device resets, multiple active descriptors, and races between interrupts and processing threads.

## 14. DMA in Linux: Principles for Using the API

In the Linux kernel, drivers should use the DMA mapping API rather than converting kernel pointers to physical or bus addresses manually. The API can choose direct mapping, IOMMU mapping, or bounce buffering depending on the platform.

Common concepts:

- **Coherent DMA allocation:** allocates memory where the CPU and device can observe consistent data per the API contract. Functions like dma_alloc_coherent() typically return both a CPU address and a dma_addr_t for the device.
- **Streaming DMA mapping:** maps an existing buffer for a transaction in a specific direction. APIs like dma_map_single() or dma_map_sg() are used depending on buffer and data layout.
- **DMA direction:** DMA_TO_DEVICE, DMA_FROM_DEVICE, and DMA_BIDIRECTIONAL describe data flow from the device's perspective.
- **Unmap/sync:** dma_unmap_*() or dma_sync_*_for_cpu() and dma_sync_*_for_device() perform necessary steps when transferring ownership per mapping type.

API names, usage constraints, and sync rules must be checked against the kernel version and memory type. For example, streaming mappings may require unmapping after the transaction; long-lived mappings may require explicit syncing before switching sides.

From the Linux DMA API perspective, DMA_TO_DEVICE means data moves from memory to the device; DMA_FROM_DEVICE means the device writes data into memory. This naming describes data direction relative to the device, not the CPU's viewpoint.

Never assume dma_addr_t is always identical to a CPU physical address. Nor may a driver access a buffer in violation of ownership while the device owns the mapping.

## 15. Bounce Buffers and Hardware Limits

Not every device can access all RAM addresses. Some devices have limits on DMA address width, alignment, or transaction size. For instance, an older device might only emit 32-bit DMA addresses while the machine has RAM above that address range.

A **bounce buffer** is an intermediate memory region within the range accessible by the device:

1. For memory-to-device transfers, the CPU copies data from the original buffer into the bounce buffer, and the device DMAs from the bounce buffer.
2. For device-to-memory transfers, the device writes into the bounce buffer; then the CPU or platform mechanism copies data to the original buffer.

Bounce buffering increases copies and CPU overhead, but enables devices to work on systems with address constraints or special requirements. An IOMMU can resolve many address-mapping issues, though not every platform or device offers the same capabilities.

Drivers must verify hardware limits such as:

- DMA address width.
- Buffer and descriptor alignment.
- Maximum transaction size.
- Scatter-gather segment count.
- Boundaries that must not be crossed, such as page boundaries or device-specified limits.

## 16. Common Bugs and Risks

DMA bugs can be hard to diagnose because data is accessed by hardware independently of the CPU instruction stream:

- **Using CPU addresses instead of DMA addresses:** the device accesses the wrong memory or triggers bus/IOMMU faults.
- **Wrong DMA direction:** caches are synced in the wrong direction or the device reads/writes the wrong region.
- **Buffer freed too early:** the device still DMAs into memory already reused, causing data corruption or security vulnerabilities.
- **Missing memory barriers:** the device sees the new descriptor status before seeing updated address/length fields.
- **Missing cache sync on non-coherent systems:** the CPU reads stale data or the device reads data not yet flushed to RAM.
- **Wrong length or alignment:** the device reads/writes past buffer bounds or fails hardware requirements.
- **Processing a completion multiple times:** the driver mismanages descriptor state and processes the same transaction repeatedly.
- **Unsafe transaction cancellation:** the driver unmaps or frees a buffer while the device has not stopped accessing it.
- **Overly broad IOMMU configuration:** the device is granted DMA permissions to memory regions it does not need.

When diagnosing, check device state, descriptors, mappings, transfer direction, ownership, cache synchronization, and IOMMU fault logs. Looking only at corrupted output data is rarely enough to pinpoint the root cause.

## 17. DMA Applications in Real Systems

### Network Cards

Network cards use DMA to write received packets into RAM buffers and read buffers containing outgoing packets. The driver manages RX/TX descriptor rings, updates queue indices, and handles completions. This allows network cards to handle many packets without the CPU copying every byte through device registers.

### Storage Controllers

NVMe and modern storage controllers use command queues and DMA to exchange data between device and memory. The CPU creates commands and descriptors; the device fetches commands, transfers data, and updates the completion queue.

### Audio and Video

Audio devices typically read audio samples from RAM buffers for playback or write captured samples into buffers. Periodic DMA keeps the data stream continuous. If buffers are not replenished or processed in time, underruns or overruns can occur.

Video and camera devices can also DMA frames into memory for further processing by the CPU or GPU.

### Accelerators and Peripherals

GPUs, AI accelerators, USB controllers, and many other devices can use DMA or similar transfer mechanisms to access system buffers. Devices may have multiple channels, queues, and custom synchronization rules.

## 18. Self-Check

1. Which limitation of Programmed I/O does DMA solve?
2. Why can interrupt-driven I/O and DMA be used together?
3. Describe the steps from when the CPU prepares a buffer to when the device signals DMA completion.
4. Distinguish memory-to-device and device-to-memory directions by buffer read/write permissions.
5. Why can a CPU virtual address not necessarily be used directly as a DMA address?
6. How does an IOMMU translate and restrict DMA accesses?
7. How do descriptors and ring buffers help a device handle multiple transactions?
8. In what scenario does scatter-gather DMA reduce data copying?
9. Why do cache coherence and memory ordering still matter when using DMA?
10. What can happen if the CPU reuses a buffer before the device finishes?
11. How is a bounce buffer used when a device has DMA address limitations?
12. Why must a driver use the DMA mapping API instead of manually converting pointers to bus addresses?

By answering these questions, learners can describe how devices exchange data directly with memory, distinguish CPU and DMA hardware roles, understand DMA addresses, descriptors, cache coherence, and IOMMUs, and identify common ownership and synchronization bugs in drivers.

# Buses, Point-to-Point Links, and Data Transfer Between Components

The CPU, RAM, storage controllers, network cards, and peripherals can only coordinate when they can exchange data and control signals. A memory read, for example, is not just "the CPU gets a number from RAM": the system must determine the address, issue a request, route the request to the right device, transfer the data, and signal when the transaction completes.

A **bus** and a **point-to-point link** are two ways of organizing communication paths between components. A bus shares a set of signal lines among multiple devices; a point-to-point link connects two endpoints directly, or forms a switched network of multiple links such as a fabric. Modern computers typically combine multiple interconnect types rather than using a single bus for all transactions.

This lesson explains bus structure, how access rights are arbitrated, bandwidth and latency metrics, how point-to-point links transport data, and mechanisms such as DMA and cache coherence. Through this, learners can understand why a fast device can still be limited by its link, why multiple active devices can contend for bandwidth, and how to trace a data path through a computer system.

## Learning Objectives

After this lesson, you can:

1. Describe a bus and distinguish address, data, and control lines.
2. Explain how a shared bus is arbitrated and why multiple devices may have to wait.
3. Distinguish bandwidth, throughput, latency, bus width, and transfer rate.
4. Describe the characteristics of point-to-point links and switched interconnect fabrics.
5. Explain high-speed serial transmission, lanes, full-duplex, clock synchronization, and flow control.
6. Trace an I/O transaction from the CPU to a device, including the roles of DMA and the IOMMU.
7. Identify the impact of cache coherence, NUMA, and interconnect topology on performance.
8. Use PCIe, memory, USB, and networking examples to analyze data-transfer limits.

## 1. Why Do Components Need Interconnects?

A computer system consists of many components with different speeds and functions. The CPU executes instructions, RAM stores active data, SSDs retain data long-term, network cards transmit packets, GPUs process graphics, and controllers manage devices. These components must exchange at least three kinds of information:

- **Data:** bytes read from RAM, data blocks sent to a device, pixels, packets.
- **Address or identifier:** specifies where the data or target device is located.
- **Control and status:** read/write requests, acknowledgments, ready signals, interrupts, errors, and transaction coordination.

For example, when the CPU reads a value at a memory address:

1. The CPU generates a virtual address during instruction execution.
2. The MMU and memory management system translate the address to a physical location or detect a page fault.
3. If the data is not in CPU cache, the request may travel across the memory interface to the RAM controller.
4. The memory controller performs operations on the DRAM channel.
5. The data is returned to the CPU and may be placed into cache.

The actual path also depends on caches, controllers, NUMA, SoC architecture, and transaction type. However, the example shows that **computation is only part of system activity; data must travel across interconnects that have physical limits**.

## 2. What Is a Bus?

### 2.1. Concept and Basic Structure

A **bus** is a set of signal lines shared by multiple components under a common protocol to exchange data, addresses, and control signals. In the classical system-bus model, the CPU, memory, and I/O controllers connect to one shared bus.

A conceptual bus is typically described by three groups of lines:

| Line group | Role | Example |
| --- | --- | --- |
| **Address bus** | Indicates the target location or device of the transaction | Memory cell address or device register address |
| **Data bus** | Carries the data being read or written | A 32-bit value read from memory |
| **Control bus** | Controls transaction type and status | Read/write, request/grant, ready, interrupt |

~~~text
                  SHARED BUS
      Address ───────────────────────────────>
      Data    <──────────────────────────────>
      Control <──────────────────────────────>

       ┌─────────┐       ┌─────────┐       ┌──────────┐
       │   CPU   │       │   RAM   │       │   I/O    │
       │         │       │         │       │Controller│
       └────┬────┘       └────┬────┘       └────┬─────┘
            │                │                 │
            └────────────────┴─────────────────┘
                    All share the bus
~~~

This is a logical model. In real hardware, a bus may use separate wires for each signal group or multiplex addresses and data over time. Some buses have more control lines, a dedicated clock, or differential signaling.

### 2.2. How Does a Bus Transaction Happen?

A high-level read transaction can include the following steps:

1. **Request:** a device wants to use the bus.
2. **Arbitration:** arbitration logic selects which device gets permission to issue a transaction.
3. **Address and command:** the initiator (traditionally called master) drives the address and transaction type.
4. **Target selection:** the target (traditionally called slave) recognizes that the address falls within its range.
5. **Data exchange:** data is transferred according to the protocol, possibly over one or more cycles.
6. **Completion:** the target or controller signals completion, error, or wait.

Some architectures allow splitting the address phase and data phase, allowing multiple pending transactions or out-of-order completion relative to the original issue order. Thus, not every bus works like a simple "place address, immediately return data" cycle.

### 2.3. Parallel Transmission and Wide Buses

A 32-bit-wide data bus can carry up to 32 bits in a single data transfer per interface design. If it transfers one 32-bit word per cycle at 100 MHz, the theoretical data throughput is:

\[
32\ \text{bit} \times 100 \times 10^6\ \text{cycles/s}
= 3{,}2 \times 10^9\ \text{bit/s}
\]

This equals 400 MB/s in decimal units, assuming every cycle transfers a full word and excluding overhead.

Increasing bus width or frequency can raise theoretical throughput, but also increases signal-line count, timing requirements, and design complexity. When many parallel lines run at high speed, timing skew between lines, crosstalk, and signal integrity become major challenges.

## 3. Bus Arbitration and Resource Contention

### 3.1. Why Is Arbitration Needed?

Because a shared bus can only allow certain transactions to occur at a time, multiple devices may want to transmit simultaneously. If two devices drive data lines or assert conflicting signals at the same time, transactions can be corrupted or cause electrical contention.

**Bus arbitration** is the mechanism that decides which device gets permission to use the bus at a given moment.

Common roles:

- **Requester:** device requesting usage permission.
- **Arbiter:** logic or controller that arbitrates requests.
- **Grant:** permission signal/mechanism.
- **Initiator:** component that initiates the transaction.
- **Target:** component that receives and responds to the transaction.

### 3.2. Common Arbitration Strategies

| Strategy | How it works | Advantages | Limitations |
| --- | --- | --- | --- |
| **Fixed priority** | Higher-priority device is chosen first | Simple; suited for priority-sensitive transactions | Lower-priority devices can suffer starvation |
| **Round-robin** | Rotates permission among requesters | Fairer under similar loads | Not optimal for every urgency level |
| **Time division** | Each device gets a dedicated time slot | Predictable transmission schedule | Can waste slots if a device has no data |
| **Distributed arbitration** | Devices coordinate via a distributed arbitration protocol | Can reduce reliance on a central arbiter | More complex design and synchronization |

Round-robin example with three requesters A, B, C:

~~~text
Turn 1: A → B → C → A → B → C → ...
        ↑
      starts at A

If A just finished transmitting, the next turn goes to B.
~~~

A real system may use multiple priority levels, queues, and preemption mechanisms depending on requirements. Arbitration affects waiting latency before a transaction begins, especially under high bus load.

### 3.3. Bus Master and DMA

In traditional architectures, the CPU is usually the primary bus master. However, to avoid having the CPU copy every byte between RAM and a device, a controller can be granted permission to initiate memory transactions. This is the foundation of **DMA (Direct Memory Access)**.

Example of a network device receiving a packet:

1. The driver prepares a buffer in RAM and buffer descriptor metadata.
2. The driver configures the network controller with the destination address and length.
3. The device receives data and uses DMA to write it into RAM.
4. When finished or needing further processing, the device raises an interrupt or updates a completion queue.
5. The CPU processes the data after receiving the notification.

DMA reduces direct CPU copying work, but does not mean data transfer is "free." DMA still consumes memory and I/O link bandwidth; devices must obey cache synchronization rules and memory access permissions.

## 4. Bandwidth, Throughput, and Latency

These three metrics describe different aspects of an interconnect.

### 4.1. Bandwidth

**Bandwidth** is the maximum transfer capacity of a link under defined conditions, usually measured in bits/s or bytes/s. For example, a link with a nominal rate of 10 Gbit/s has a raw limit of about 1.25 GB/s before subtracting encoding and protocol overhead.

Bandwidth can be calculated from bits per transfer and transfers per second:

\[
BW_{\text{raw}} =
\text{Bits per transfer} \times
\text{Transfers per second}
\]

For serial links, one must account for the per-lane transfer rate, number of lanes, and encoding/protocol efficiency.

### 4.2. Throughput

**Throughput** is the amount of useful data actually transferred successfully per unit time. It is usually lower than nominal bandwidth because resources are spent on:

- Headers, framing, and metadata.
- Line encoding and control symbols.
- Acknowledgments, retries, and error correction.
- Idle gaps, flow control, and times when the device has no data.
- Contention or sender/receiver bottlenecks.

A 10 Gbit/s link does not mean the application always achieves 10 Gbit/s of payload.

### 4.3. Latency

**Latency** is the time from when a request or data bit begins traversing the system until the target event is observed at the chosen measurement point. A simple breakdown model:

\[
T_{\text{total}} =
T_{\text{propagation}} +
T_{\text{serialization}} +
T_{\text{processing}} +
T_{\text{queueing}}
\]

Where:

- **Propagation delay:** time for the signal to travel through the medium.
- **Serialization delay:** time to push all bits of the packet onto the link.
- **Processing delay:** time for the device to inspect headers, route, or process.
- **Queueing delay:** time spent waiting in buffers/queues before transmission.

For example, a 1,500-byte packet on a 1 Gbit/s link requires a minimum serialization time of:

\[
\frac{1500 \times 8\ \text{bit}}{10^9\ \text{bit/s}}
= 12\ \mu s
\]

This excludes preamble, framing, propagation, queueing, or processing. On faster links, serialization shrinks, but the other components remain.

### 4.4. Why High Bandwidth Does Not Guarantee Low Latency

A high-bandwidth link can transfer large data blocks quickly, yet a small request must still wait for:

- The transmitter to become idle or get a time slot.
- Queues to be drained.
- The transaction to be arbitrated.
- The target device to process and respond.
- Acknowledgment or retry steps to finish.

A bus with high average throughput can still exhibit high p99 latency if bursty traffic occurs or lower-priority devices must wait. Therefore, interactive applications and real-time systems must pay attention to latency distributions, not just peak bandwidth numbers.

## 5. Shared Buses vs. Point-to-Point Links

### 5.1. Topology Differences

A **shared bus** connects multiple components to the same transmission medium. A transaction is observed by devices on the bus; only the appropriate target processes it. Participants must follow arbitration rules and share bandwidth.

A **point-to-point link** creates a dedicated path between two endpoints. If multiple devices need to communicate, the system can use multiple links or switches to form an interconnect fabric.

~~~text
SHARED BUS

 CPU ───────┐
 RAM ───────┼──────── BUS ─────────
 GPU ───────┤
 NIC ───────┘
     Devices share the transmission medium


POINT-TO-POINT LINKS VIA SWITCH

 CPU ─────┐
          │
 SSD ─── [Switch / Fabric] ─── GPU
          │
 NIC ─────┘
     Each branch is a dedicated link
~~~

Dedicated links can reduce contention between devices on the same path and support multiple concurrent transactions on different branches. However, the switch/fabric can still become a bottleneck if multiple flows pass through one port or a bandwidth-limited uplink.

### 5.2. Advantages and Disadvantages

| Criterion | Shared bus | Point-to-point / fabric |
| --- | --- | --- |
| Connectivity | Multiple devices share a transmission path | Each link connects two endpoints; switches connect multiple links |
| Contention | Multiple requesters arbitrate the same bus | Local contention at link/port/switch |
| Concurrency | Limited by the shared bus | Multiple link pairs can operate simultaneously |
| Scalability | Adding devices increases load and electrical loading | Scales via switch/fabric, but requires topology management |
| Complexity | Bus protocol and arbitration | Routing, switching, flow control, link training |
| Examples | Classical system bus, some peripheral buses | PCIe, SATA, many SoC interconnects and switched networks |

Buses have not completely vanished from modern computers. A system may use an internal bus within a block, point-to-point links between blocks, and a switched fabric at the system level.

## 6. High-Speed Serial Links

### 6.1. Serial and Parallel

**Parallel transmission** uses multiple data lines to transmit multiple bits in one beat or transfer. **Serial transmission** sends bits sequentially over one or a few high-speed line pairs.

| Characteristic | Parallel | High-speed serial |
| --- | --- | --- |
| Number of data lines | Many parallel lines | Fewer lines per lane |
| Synchronization | Must control skew across lines | Typically recovers clock or uses embedded clock |
| At high speed | Hard to maintain sync and signal integrity across many lines | Can reach high speeds via SerDes and proper channel design |
| Examples | Some memory buses, legacy parallel interfaces | PCIe, SATA, USB, Ethernet |

One should not conclude serial is always better than parallel in every situation. DDR memory still uses many parallel data lines because high bandwidth with low latency is needed inside a specially engineered memory channel. Serial is typically advantageous for high-speed links between components where synchronizing many parallel lines becomes difficult.

### 6.2. SerDes and Lanes

**SerDes (Serializer/Deserializer)** converts internal parallel data into a serial stream for transmission across signal lines, then converts it back into parallel data at the receiver.

A **lane** in a high-speed serial link typically consists of one differential pair for transmitting and another for receiving, enabling simultaneous two-way transmission (full-duplex). A protocol can bond multiple lanes to increase total bandwidth.

For example, a PCIe x4 link has four lanes. If each lane transmits independently at the specified rate, total theoretical bandwidth scales with the number of lanes, after accounting for encoding and protocol overhead.

### 6.3. Full-Duplex and Half-Duplex

- **Full-duplex:** can transmit and receive simultaneously on separate lines or duplex channels.
- **Half-duplex:** both directions share the medium in turns; only one direction transmits at a time.
- **Simplex:** transmits in only one direction.

One should not confuse full-duplex with "double the single-direction speed" in every measurement. If a link spec lists per-direction speed, the transmit direction can achieve nominal speed while the receive direction simultaneously achieves that same speed. Aggregate bidirectional throughput is only meaningful if the application workload genuinely sums traffic in both directions.

## 7. Clocking and Signal Integrity

### 7.1. Clock Synchronization

In synchronous transmission, parties use a deterministic timing relationship to know when signals are valid. One side may drive a separate clock; or the clock is embedded in the data signal and recovered by the receiver.

In asynchronous transmission, parties do not rely on a continuous shared clock per bit in the same way; protocols need start/stop detection mechanisms, handshaking, or flow control.

Key terms:

- **Clock skew:** difference in clock arrival times at different components.
- **Jitter:** variation of clock/signal edge timing around expected positions.
- **Setup time:** how long data must remain stable before the sampling edge.
- **Hold time:** how long data must remain stable after the sampling edge.
- **Clock domain crossing (CDC):** transferring signals across different clock domains, requiring synchronization to prevent metastability propagation.

If data changes too close to the sampling instant, a flip-flop can enter a metastable state for some duration. Synchronous designs typically use synchronizers, handshakes, or asynchronous FIFOs to reduce risk when crossing clock domains.

### 7.2. Differential Signaling and Noise

High-speed links often use differential signaling: information is represented by the voltage difference between two wires in a pair. This rejects common-mode noise better under many conditions and reduces emissions compared to some single-ended methods.

However, signal quality is still affected by:

- Attenuation and distortion along the transmission path.
- Reflections from impedance mismatches.
- Crosstalk between adjacent traces.
- Jitter, power-supply noise, and electromagnetic interference.
- Connector, cable, PCB, and termination quality.

High-speed links may require **equalization**, training, and retries to maintain reliable transmission. This is one reason nominal speeds are only achieved when cables, boards, and devices at both ends meet electrical requirements.

## 8. Data Transfer Protocols: Packets, Frames, and Flow Control

### 8.1. From Bytes to Protocol Units

A physical link only provides signal transmission capability. Both ends need a **protocol** to know where data begins, what transaction type it belongs to, who the destination is, and how to handle errors.

Depending on the technology, transfer units may be called:

- **Bit:** binary unit of information.
- **Symbol:** encoded symbol on the wire, representing one or more bits.
- **Flit (flow-control digit):** small data unit in some interconnect architectures.
- **Packet:** data unit containing header and payload per protocol.
- **Frame:** data unit at a link layer, usually with boundaries and error-checking fields.

Not all protocols use every one of these terms or share the same structure. For example, PCIe uses packets at the transaction/data-link layers, while Ethernet uses frames at the data-link layer.

### 8.2. Header and Payload

A packet typically contains:

- **Header:** destination/identifier, request type, length, control information.
- **Payload:** useful data if the packet type carries payload.
- **Trailer or check field:** CRC or error-checking info depending on the protocol.

~~~text
A general transmission unit
┌───────────────┬─────────────────────────┬───────────────┐
│ Header        │ Payload                 │ Check / Trailer│
│ dest, type,   │ useful data             │ error check   │
│ length, flags │                         │               │
└───────────────┴─────────────────────────┴───────────────┘
~~~

Headers and control fields introduce overhead. If payload is very small relative to header size, the ratio of useful data to total transmitted bytes drops. Some protocols support coalescing operations or larger payloads to utilize the link better.

### 8.3. Flow Control and Backpressure

**Flow control** prevents a sender from transmitting faster than the receiver or intermediate buffers can absorb. If a buffer fills while the sender continues, data may be dropped or require retries.

Common approaches:

- **Credit-based flow control:** the sender may transmit only while it has enough credits indicating free space on the receiving side.
- **Ready/valid handshake:** a transaction is accepted only when the sender has valid data and the receiver is ready.
- **Pause/backpressure:** the receiver or intermediate device asks the sender to pause or slow down.
- **Congestion control:** adjusts sending rate when the network shows signs of congestion, usually at higher protocol layers.

Flow control and congestion control are related but differ in scope. Flow control protects the receiver or a single hop's capacity; congestion control regulates load across a network path that may span multiple hops.

## 9. Real-World Examples of Buses and Point-to-Point Links

### 9.1. PCI Express (PCIe)

**PCI Express (PCIe)** is a high-speed serial point-to-point interconnect commonly used to connect the CPU/chipset to GPUs, NVMe SSDs, network cards, and expansion devices.

Key concepts:

- **Root Complex:** logic connecting the CPU/memory to the PCIe subsystem.
- **Endpoint:** a PCIe device such as a GPU, NIC, or SSD.
- **Switch:** connects multiple PCIe branches in a topology.
- **Lane:** full-duplex transfer unit consisting of transmit and receive paths.
- **Link width:** number of bonded lanes, such as x1, x4, x8, or x16.
- **Generation:** version specifying transfer rate and protocol/electrical characteristics.

~~~text
                CPU / Root Complex
                 /       |       \
             PCIe x16  PCIe x4   PCIe x4
                /         |         \
              GPU       NVMe SSD    Switch
                                      /  \
                                  NIC    NVMe
~~~

Each link branch can transmit independently, yet traffic from multiple devices can still share upstream resources such as a switch uplink, root complex, memory, or CPU limits. An NVMe SSD with an x4 link does not guarantee the application always reaches peak throughput if the workload, filesystem, CPU, or other devices are bottlenecks.

PCIe bandwidth depends on generation, lane count, encoding, and overhead. Formula for estimating maximum payload before protocol overhead:

\[
BW \approx \frac{\text{GT/s per lane} \times
\text{lane count} \times \text{encoding efficiency}}{8}
\]

The formula gives bytes/s in decimal units when speed is in gigatransfers/s divided by 8 bits/byte. For example, PCIe 3.0 uses 8 GT/s per lane and 128b/130b encoding; an x4 link has a raw post-encoding limit of:

\[
\frac{8 \times 4 \times 128/130}{8}
\approx 3{,}94\ \text{GB/s per direction}
\]

This figure excludes packet overhead, flow control, and device limits. Other PCIe generations have different speeds and encoding schemes.

### 9.2. SATA

SATA is a common point-to-point storage interface between a host controller and devices such as HDDs or SATA SSDs. Each SATA port typically connects to one device over a dedicated link. SATA uses differential serial transmission and the AHCI protocol commonly seen on personal computers.

A SATA SSD can be much faster than an HDD at random access, but sequential throughput is limited by the SATA interface and protocol overhead. An NVMe SSD over PCIe uses a different protocol and can exploit many parallel queues.

### 9.3. USB and Hubs

USB typically uses a host-centric topology: a host controller manages transfers, hubs expand port counts, and devices connect in branches. Devices do not simply seize the bus arbitrarily; the host coordinates transactions according to USB version and transfer type.

USB has several transfer types such as control, bulk, interrupt, and isochronous. Each serves a different purpose:

- Control: device configuration and control.
- Bulk: transfers large amounts of data with error checking, without fixed latency guarantees.
- Interrupt: small data that needs scheduled polling by the host.
- Isochronous: prioritizes timing and reserved bandwidth for streams like audio/video; typically does not retry like bulk because late data may lose value.

A hub or host port shares bandwidth; plugging multiple high-speed devices into the same branch can reduce each device's throughput.

### 9.4. Ethernet and Network Switches

Modern Ethernet typically uses point-to-point links between a NIC and a switch. The switch forwards frames to the appropriate port based on MAC addresses. Multiple ports can operate concurrently, yet devices still share uplinks, internal switch fabric, buffers, and egress bandwidth.

This mirrors the point-to-point principle inside a computer: dedicated links reduce contention on individual branches, but do not eliminate congestion at shared resources behind the switch.

## 10. DMA, IOMMU, and the I/O Data Path

### 10.1. DMA Reduces CPU Work

If the CPU reads data from a device byte by byte or word by word, it must spend many instructions copying. With DMA, a device or DMA controller can transfer data blocks directly between the device and RAM using prepared descriptors.

~~~mermaid
sequenceDiagram
    participant CPU
    participant RAM
    participant DMA as DMA / Controller
    participant DEV as I/O Device
    CPU->>RAM: Prepare buffer and descriptor
    CPU->>DMA: Configure address, length, direction
    DMA->>DEV: Receive data / request transfer
    DEV->>DMA: Data
    DMA->>RAM: Write/read buffer via DMA
    DMA-->>CPU: Interrupt or completion
    CPU->>RAM: Process result
~~~

In an outbound transfer flow, the direction can be from RAM to the device; the diagram illustrates a receive path for clarity. DMA typically reduces CPU copying, though the CPU still sets up transactions, handles completion, and manages buffers.

### 10.2. IOMMU

A DMA device needs addresses to access RAM. If a device could issue DMA to any physical address, a buggy or compromised device could overwrite sensitive memory.

The **IOMMU (Input-Output Memory Management Unit)** provides DMA address translation and access control. The OS configures access domains so devices can only access permitted regions. This mechanism is analogous to the MMU's role for the CPU, but applies to device I/O accesses.

The IOMMU is useful for memory protection, device virtualization, and DMA permission isolation. Performance can be affected by translation tables, IOTLB caches, and buffer mapping schemes; the OS and driver must coordinate properly.

### 10.3. Cache Coherence and DMA Synchronization

On systems with CPU caches, data in RAM and copies in cache may not automatically stay consistent across all architectures. If a DMA device writes to RAM while the CPU holds a stale cache line, the CPU may read old data unless the platform/driver performs appropriate synchronization.

Systems may use cache-coherent DMA, snooping mechanisms, or require the driver to invoke cache sync operations through platform APIs. One must not arbitrarily bypass the OS's DMA mapping/sync APIs.

High-level examples:

- Before a device reads a CPU-created buffer, data written by the CPU must be made visible where the DMA device accesses it.
- After a device writes to a buffer, the CPU must ensure it reads the new data rather than a stale cache copy.
- Buffers and descriptors must meet alignment, DMA address, and driver lifecycle requirements.

## 11. Interconnects in Multi-Core Processors and SoCs

### 11.1. From Shared Buses to Network-on-Chip

In a multi-core chip, if every core, cache, and controller shares one central bus, the bus becomes a bottleneck as core counts grow. Many architectures use an on-chip interconnect (**Network-on-Chip – NoC**) with topologies such as ring, mesh, or crossbar.

| Topology | Connection layout | Characteristics |
| --- | --- | --- |
| **Bus** | Multiple nodes share transmission lines | Simple for small node counts; high contention when scaling |
| **Ring** | Each node connects to one or two neighbors in a loop | Scales around the ring; latency depends on hop count and load |
| **Mesh** | Nodes connect to neighbors in a grid | Diverse routing paths; well-suited for many cores |
| **Crossbar** | Inputs/outputs connect via a switching matrix | Many concurrent communicating pairs, but hardware cost grows rapidly with port count |
| **Tree / hierarchical fabric** | Nodes organized in tiers | Easy hierarchical scaling, though upper branches can become bottlenecks |

A conceptual 2D mesh:

~~~text
[Core 0] ── [Core 1] ── [Core 2]
   │           │           │
[Core 3] ── [Core 4] ── [Core 5]
   │           │           │
[Core 6] ── [Core 7] ── [Core 8]
~~~

Data may traverse multiple hops. Internal routers select paths, temporary buffers, and flow control ensure data moves through the fabric. Topology affects latency, bisection bandwidth, power consumption, and scalability.

### 11.2. Cache Coherence

In a multi-core CPU, each core can hold a cached copy of the same cache line. If core A writes to that line, core B must not continue using an old copy as if it were still valid. A **cache coherence protocol** coordinates caches to maintain consistency rules at the cache-line level.

A protocol like MESI describes cache-line states (Modified, Exclusive, Shared, Invalid) and state transitions on core reads/writes. Coherence messages travel across the interconnect; older bus-based systems used snooping, while larger systems may use directory-based protocols.

Distinguish carefully:

- **Cache coherence:** consistency rules for a single address/cache line across caches.
- **Memory consistency model:** ordering rules for what reads/writes threads/CPUs are allowed to observe.
- **Interconnect:** the pathway carrying data and messages supporting the mechanisms above.

Coherence does not mean every write becomes immediately visible to all cores in an arbitrary global order. Multithreaded programming still requires atomics, memory barriers, and synchronization according to the platform's memory model.

### 11.3. NUMA and Inter-Socket Links

In multi-socket systems, each CPU may have its own memory controller and locally attached RAM region. This is **NUMA (Non-Uniform Memory Access)**: RAM access time depends on memory location relative to the CPU.

A CPU accessing local RAM typically has lower latency than accessing remote RAM over an inter-socket interconnect. If a thread runs on socket A while continuously accessing data located in RAM attached to socket B, performance can drop.

The OS and runtime can use NUMA placement, affinity, and first-touch policies to place threads and data close together. When analyzing performance, consider CPU topology, RAM placement, and inter-socket link traffic—not just total RAM capacity.

## 12. Analyzing Bottlenecks Along the Transfer Path

An application can be slow even when the CPU is idle. Examine the data path and identify which resource is limiting.

| Symptom | Possible causes | Evidence to check |
| --- | --- | --- |
| GPU fails to reach expected throughput | PCIe link, host-device copies, tiny batches, or slow CPU data prep | PCIe link width/speed, copy time, GPU utilization |
| NVMe SSD misses advertised speed | Link downgraded in lanes/gen, thermal throttling, low queue depth, random workload, or CPU/FS limits | Link status, temperature, IOPS, latency, workload benchmark |
| Multiple USB devices slow down together | Shared hub/host port or upstream bandwidth | Hub topology, USB version, per-device traffic |
| Low network throughput | Switch uplink congestion, packet loss, MTU, or CPU/NIC limits | NIC counters, switch port stats, retransmissions, queues/drops |
| I/O latency spikes under load | Queueing, arbitration, contention, or full buffers | Queue depth, p95/p99 latency, wait time |
| Multi-socket CPU loses performance | Remote RAM access or heavy interconnect traffic | NUMA placement, memory locality, socket traffic |

An analysis workflow:

1. Identify the specific data operation and which components its path traverses.
2. Measure useful throughput and latency at multiple points; avoid looking only at nominal specs.
3. Check link width, link speed, topology, queues, and device status.
4. Distinguish compute-bound from bandwidth-bound and latency-bound.
5. Change one variable in a controlled way and re-measure on the same workload.

## 13. Self-Check Exercises

### Exercise 1: Bus Bandwidth Calculation

A 64-bit-wide data bus transfers one word per cycle at 50 MHz. Ignoring overhead, what is the theoretical data throughput in MB/s?

**Hint:**

\[
64 \times 50 \times 10^6
= 3{,}2 \times 10^9\ \text{bit/s}
\]

Dividing by 8 gives 400 MB/s in decimal units.

### Exercise 2: Distinguishing Bandwidth and Latency

A link has high bandwidth, yet an 8-byte read request still waits a long time. What factors could cause this?

**Hint:** Queueing, arbitration, propagation, processing, round-trip time, and fixed device latency. Bandwidth describes maximum data per second; latency describes wait time for a single transaction.

### Exercise 3: Choosing Topology

A system has 8 I/O devices that need to operate simultaneously. Why might multiple point-to-point links via a switch be better suited than a shared bus?

**Hint:** Multiple link branches can transmit simultaneously, reducing contention on a single medium. However, the switch's uplink or fabric can still congest if multiple flows traverse it.

### Exercise 4: PCIe x4

A PCIe 3.0 x4 link has 8 GT/s per lane and 128b/130b encoding. Estimate the bandwidth after encoding but before protocol overhead.

**Hint:**

\[
\frac{8 \times 4 \times 128/130}{8}
\approx 3{,}94\ \text{GB/s per direction}
\]

Do not sum both directions if reporting per-direction bandwidth.

### Exercise 5: DMA and Caches

A DMA device just wrote new data into RAM, but the CPU reads stale data. What step might be missing?

**Hint:** Platform/driver-required cache synchronization may be missing. With non-coherent DMA, the CPU must invalidate/sync cache appropriately before reading; when a device reads CPU-generated data, flush/sync is needed before handing over the buffer. Use the OS DMA APIs.

### Exercise 6: Bus Arbitration

Three devices A, B, and C request the bus together. If fixed priority is used with A highest and A continuously has requests, what can happen to C?

**Hint:** C can suffer starvation because A and higher-priority devices always take precedence. Round-robin or aging mechanisms can improve fairness.

### Exercise 7: NUMA

A thread runs on socket 0, but its data resides mostly in RAM local to socket 1. Why can performance be lower?

**Hint:** Remote accesses must traverse the inter-socket interconnect, which can have higher latency and consume link bandwidth. Consider placing threads and data closer together.

## 14. Core Terminology

| Term | Meaning |
| --- | --- |
| **Bus** | Set of signal lines shared by multiple components under a protocol |
| **Address/Data/Control bus** | Address / data / control lines |
| **Arbitration** | Arbitrating permission to use a shared transmission path |
| **Initiator / Target** | Component initiating / receiving a transaction |
| **Bus master** | Component permitted to initiate bus transactions per architecture |
| **DMA** | Transferring data between devices and memory without the CPU copying every byte |
| **Bandwidth** | Maximum transfer capacity over time |
| **Throughput** | Useful data actually transferred successfully |
| **Latency** | Response time of a transaction |
| **Point-to-point link** | Link between two endpoints |
| **Interconnect fabric** | Switched/interconnection network connecting multiple components |
| **Serial / parallel** | Sequential transmission / transmitting multiple bits over multiple lines |
| **SerDes / lane** | Serializer-deserializer / lane unit of a link |
| **Full-duplex** | Simultaneous transmit and receive |
| **Flow control** | Controlling sending rate based on receiver capacity |
| **Packet / frame / flit** | Data units across different protocol layers |
| **IOMMU** | Unit translating and controlling memory access addresses from I/O devices |
| **Cache coherence** | Mechanism maintaining data consistency across caches |
| **NUMA** | Non-uniform memory access architecture by CPU location |

When examining a data path in a computer, ask four questions: **who sends, who receives, do the two sides share a path or have a dedicated link, and how does the protocol handle contention/errors/flow control?** A shared bus lets multiple components connect over a common medium but requires arbitration; point-to-point links create dedicated paths and can scale into a fabric. Regardless of topology, final performance still depends on bandwidth, latency, protocols, buffers, controllers, and how software generates I/O requests.

# System Resources: Compute Capacity, Memory, Storage, and Connectivity

A computer system can run programs, store data, and exchange information thanks to multiple resource types working together. Processors execute instructions; memory holds active data and state; storage devices retain data long term; networks and interconnects carry data into and out of the system. Each resource has its own capacity and limits. When multiple programs or users operate simultaneously, the operating system and hardware must partition resources, coordinate requests, and handle contention.

To understand the performance of a computer or server, looking at a single specification—such as CPU core count, RAM size, or network link speed—is not enough. You must consider **capacity**, **latency**, **throughput**, **utilization**, **scalability**, and **reliability** for each resource simultaneously. An idle CPU may be waiting on disk data; a machine with ample RAM may still be slow due to remote memory accesses; a high-nominal-speed network link can still suffer high response times due to queuing or packet loss.

Within computer system foundations, compute, memory, storage, and connectivity resources form the basis for explaining how operating systems schedule tasks, manage memory, organize file systems, drive devices, and handle network communication. These principles also underpin application design, data centers, virtual machines, containers, and distributed systems.

## 1. What Are System Resources?

**System resources** are the hardware components or logical capacities that programs need to accomplish work. Some resources can be shared over time; some are partitioned or allocated by capacity; others are accessed through request queues.

Major groups:

| Resource Group | Typical Components | Used by Programs To |
|---|---|---|
| Compute | CPUs, processor cores, execution units, GPUs, accelerators | Execute instructions, compute, and process data. |
| Memory | Registers, caches, RAM, GPU memory | Hold instructions, data, and state needing fast access. |
| Storage | HDDs, SSDs, NVMe, networked storage, backup devices | Retain programs and data over time, even across power loss. |
| Connectivity | Buses, PCIe, Ethernet, Wi-Fi, optical networks, device interfaces | Exchange data between CPU, devices, machines, and services. |
| Other system resources | Power, peripherals, timers, file descriptors, sockets | Support process execution and communication. |

A resource can be physical or logical. For example, a server may have 16 physical CPU cores while the operating system presents more logical CPUs due to hardware multithreading. One physical SSD can be divided into multiple partitions or volumes. One Ethernet link can carry many concurrent network streams.

### Capacity Does Not Equal Performance

When evaluating resources, distinguish these properties:

- **Capacity:** the amount of a resource that can be stored or provided, e.g., 32 GB RAM, a 2 TB disk, or 16 CPU cores.
- **Throughput:** the amount of work or data completed per unit time, e.g., requests per second or MB/s.
- **Latency:** the time from issuing a request until receiving the result or data.
- **Bandwidth:** the maximum data transfer rate or capacity of a connection path per unit time.
- **Utilization:** the fraction of time or capacity a resource is busy relative to what is available during a measurement window.
- **Reliability and availability:** the ability to function correctly and deliver service when needed.

A large-capacity disk does not necessarily have low latency. A CPU with a high clock speed does not automatically run every program faster than one with a lower clock speed. A high-bandwidth network does not guarantee every packet arrives quickly if the path is congested.

## 2. Resource Coordination Model

An application request often uses multiple resources sequentially or in parallel. For example, when a user opens a file:

1. The CPU executes application and operating system code.
2. The operating system looks up the path and permissions in the file system.
3. The storage device reads the required data blocks.
4. Data is placed into RAM or the OS cache.
5. The CPU processes the data in memory.
6. If the application sends results over the network, data continues through the network stack, buffers, and network interface.

~~~mermaid
flowchart LR
    APP["Application / process"]
    CPU["CPU / processor"]
    MEM["RAM / memory"]
    STO["SSD / HDD / storage"]
    NET["Network interface"]
    EXT["External device or service"]
    APP <--> CPU
    CPU <--> MEM
    MEM <--> STO
    CPU <--> NET
    NET <--> EXT
~~~

The diagram illustrates major resource groups, not every physical data path. On a real system, data may pass through CPU caches, memory controllers, buses, DMA, device buffers, and multiple software layers.

Resources depend on one another. The CPU may have to wait for RAM; RAM may wait for data from SSD; the application may wait for network responses. Consequently, overall system performance is often bounded by one or a few busy or high-latency resources.

## 3. Compute Capacity: CPUs and Accelerators

The CPU (*Central Processing Unit*) executes program instructions and coordinates many activities across the system. A CPU contains processing cores, registers, arithmetic and logic units, control units, caches, and prediction or execution mechanisms. Depending on architecture, a CPU can execute multiple instructions in parallel within a core or run multiple hardware threads on the same core.

### Cores, Threads, and Clock Speed

- **Physical core:** a processing unit capable of executing an independent instruction stream per CPU design.
- **Hardware thread:** an execution context that the OS can schedule as a logical CPU. Simultaneous multithreading (SMT) allows a single core to serve multiple hardware threads by sharing certain internal core resources.
- **Clock frequency:** the number of clock cycles per second, commonly expressed in GHz.

Frequency indicates operating tempo, not directly the amount of completed work. Two CPUs with the same frequency can differ in performance because of architecture, instructions completed per cycle, caches, memory, instruction sets, and thermal or power limits.

A simple model for single-thread processing time is:

\[
T_{\text{CPU}} \approx
\frac{N_{\text{instructions}}}
{f \times IPC}
\]

Where \(N_{\text{instructions}}\) is the number of machine instructions to execute, \(f\) is the clock frequency, and \(IPC\) is the average instructions completed per cycle. This is an approximation; IPC varies with the program, data dependencies, cache misses, branches, and microarchitecture. For multi-threaded programs, time also depends on parallelizability, synchronization, and resource contention.

### CPU and GPU

CPUs are designed to handle diverse workloads with complex control flow and low latency per thread. GPUs (*Graphics Processing Units*) have many compute units to execute huge numbers of parallel operations, especially on repetitive data structures such as graphics, matrices, and machine learning.

GPUs do not replace CPUs in all scenarios. Transferring data between RAM and GPU memory has overhead; small or branch-heavy tasks may underutilize GPU parallelism. Systems can also include specialized accelerators such as NPUs or FPGAs for particular workloads.

### CPU Scheduling

In a multitasking system, many processes and threads need the CPU simultaneously. The OS uses a scheduler to decide which thread runs, on which logical CPU, and for how long. Schedulers can consider priority, fairness, deadlines, or workload characteristics.

When a thread is paused to yield the CPU to another thread, the OS saves the required state and restores it when the thread resumes. This switch is called a **context switch**. Context switching enables multitasking, but incurs overhead from saving/restoring state, cache disruption, and impacts on CPU prediction.

### Measuring Compute Capacity

Common metrics include:

| Metric | Meaning | Things to Keep in Mind |
|---|---|---|
| CPU utilization | Percentage of time the CPU is busy. | High utilization can be normal if work finishes on schedule. |
| CPU time | Time the CPU actually spends running process or system code. | Differs from wall-clock wait time experienced by users. |
| Instructions per second | Number of instructions executed per second. | Does not directly reflect useful work across different architectures. |
| IPC | Average instructions completed per cycle. | Depends on program characteristics and system state. |
| Load average | Average system load by OS convention. | Calculation and meaning vary across systems; not a direct CPU percentage. |
| Queue length | Number of threads or requests waiting for the CPU. | Must be interpreted alongside logical CPU count and wait time. |

100% CPU utilization is not necessarily an error. For a compute task that needs to finish quickly, saturating the CPU may be the goal. Warning signs are rising response times, growing queues, missed deadlines, or degradation of other resources.

## 4. Memory: Keeping Data Close to Processing

Memory stores instructions, data, and state that the CPU or devices need to access. Systems use multiple memory tiers differing in capacity, speed, cost, and proximity to the processor.

### Memory Hierarchy

~~~text
Faster, smaller capacity
        CPU Registers
        L1 Cache
        L2 Cache
        L3 Cache / LLC
        RAM
        SSD / NVMe
        HDD
        Remote storage / backup storage
Slower, larger capacity
~~~

This is a general ordering. Specific technologies and configurations vary; remote memory can have markedly different latency from local storage devices.

| Tier | Role | Characteristics |
|---|---|---|
| Registers | Hold operands and state currently processed by the CPU. | Extremely fast, very small capacity. |
| L1/L2/L3 Cache | Hold copies of frequently accessed data/instructions. | Faster than RAM; capacity typically increases across levels. |
| RAM | Holds code and data of active processes. | Larger capacity than caches, but loses data on power loss unless backed by special persistence mechanisms. |
| Non-volatile or persistent memory | Retains data across power loss in certain architectures. | Access methods and latency depend on technology. |
| Storage | Retains data long term. | Large capacity, higher latency than main memory. |

### Caches and Locality

Caches exploit program locality:

- **Temporal locality:** recently accessed data is likely to be accessed again soon.
- **Spatial locality:** data near recently accessed locations is likely to be used next.

When the CPU finds data in cache, it is a **cache hit**. If the data is absent from cache, a **cache miss** occurs and the system must fetch data from a lower tier. Cache misses can increase wait times, especially when frequent RAM accesses are required.

Caches reduce average latency, but do not make all accesses equally fast. A program scanning an array sequentially typically exploits spatial locality better than one accessing random memory locations across a huge region.

### RAM, Capacity, and Bandwidth

RAM is where the OS and programs keep active working data. RAM capacity limits the total data that can reside in main memory without spilling to storage. Memory bandwidth indicates how fast data can be read/written between the CPU and RAM; memory latency indicates the time for an access request to receive data.

Large capacity does not guarantee high bandwidth. A system can have plenty of RAM yet still be slow if many cores contend for memory bandwidth or if accesses suffer high latency.

### Virtual Memory and Address Spaces

The operating system gives each process a **virtual address space**. Addresses used by a program are translated to physical addresses by memory management hardware and OS-managed page tables.

Benefits of virtual memory:

- Isolates address spaces between processes.
- Allocates logically contiguous address spaces even when physical pages are non-contiguous.
- Allows mapping files and libraries into the address space.
- Supports demand paging, copy-on-write, and other memory management techniques.

When a process accesses a page not currently in RAM or violates access permissions, the CPU raises a **page fault**. A page fault is not always a fatal error: the OS may load a valid page from a file or allocate a new page. If the page must be fetched from swap space or slow storage, handling time can be much higher.

### Memory Pressure and Swapping

When memory demand exceeds available RAM, the OS may reclaim caches, compress memory, or move less-used pages to swap/page files depending on the platform. When programs need those pages again, the system must read them back from storage.

If paging out and in occurs continuously, the system can enter **thrashing**: most time is spent managing and swapping pages instead of doing useful work. Symptoms can include rising page faults, heavy swap read/write activity, prolonged response times, and poor CPU efficiency despite the system being very busy.

## 5. Storage: Keeping Data Durable

Storage holds the operating system, programs, user files, databases, logs, and backups. Unlike standard RAM, data on storage devices persists when powered off, within the limits of device endurance and storage conditions.

### HDD, SSD, and NVMe

| Technology | High-Level Operation | Typical Characteristics |
|---|---|---|
| HDD | Spinning magnetic platters with moving read/write heads. | High capacity at low cost per GB; random access incurs mechanical latency. |
| SATA SSD | Flash memory connected via SATA interface. | No moving parts; faster random access than HDD; capped by SATA interface limits. |
| NVMe SSD | Flash memory using NVMe protocol over PCIe. | Supports deep queues and high throughput; performance depends on controller, flash, thermals, and configuration. |
| Networked storage | Data resides on storage appliances or clusters accessed over a network. | Shareable and scalable; latency depends on network, storage server, and protocol. |

The interface name alone does not dictate performance. Two NVMe SSDs can differ substantially in latency, IOPS, sustained write speed, performance under fill or heat, and write endurance.

### Storage Metrics

- **Capacity:** total storable data volume.
- **Throughput:** data read or written per unit time, typically measured in MB/s or GB/s.
- **IOPS (Input/Output Operations Per Second):** number of read/write operations per second.
- **Latency:** time to complete a read/write request.
- **Queue depth:** number of requests currently waiting or in flight.
- **Endurance:** total write volume tolerated over lifetime, often specified as TBW or DWPD for enterprise SSDs.

IOPS and throughput are related but distinct. A device may achieve high IOPS with small operations at sufficient concurrency, while throughput also depends on block size and access pattern. Random workloads of many small operations are usually sensitive to latency and IOPS; sequential workloads such as copying large files care more about throughput.

### File Systems and Storage Blocks

A **file system** organizes data into files and directories, managing metadata such as names, sizes, permissions, timestamps, and data block locations. When an application reads a file, the OS can serve data from the page cache if present; otherwise, the system issues requests to the storage device.

File writes can also pass through caches. A write call succeeding at the application layer does not necessarily mean data is durably persisted on the physical device immediately. Both the OS and device may use write-back caches; applications or systems need flush/sync mechanisms and proper write ordering when durability is required.

### RAID, Backups, and Data Durability

RAID combines multiple storage devices to improve performance, fault tolerance, or both depending on the RAID level. RAID does not replace backups. User error, ransomware encryption, software bugs, or accidental deletion can be replicated across drives in the same array.

Backups create copies of data in a separate storage domain to allow recovery after loss. A backup strategy must define:

- Which data needs backing up and how often?
- How long are copies retained and are they versioned?
- Are there offline or immutable copies to protect against unauthorized modification/deletion?
- What are the Recovery Time Objective (RTO) and Recovery Point Objective (RPO)?
- Has the recovery procedure been tested in practice?

**RTO** is the target duration to restore service after an incident. **RPO** is the maximum acceptable data loss, typically expressed as the time interval between an incident and the most recent recoverable backup.

## 6. Connectivity: Exchanging Data Inside and Outside the System

Connectivity enables internal components and external systems to exchange data. Connections can be internal to a machine, such as memory buses or PCIe, or between devices over Ethernet, Wi-Fi, cellular networks, and the Internet.

### Buses and Device Communication

CPU, RAM, and peripherals exchange data via hardware links and protocols. PCI Express (PCIe) connects the CPU/chipset to GPUs, NVMe SSDs, and expansion cards. USB connects a wide variety of peripherals. Device controllers and drivers coordinate to send commands, receive status, and transfer data.

**DMA (Direct Memory Access)** allows devices to transfer data directly to or from system-prepared memory regions, reducing the need for the CPU to copy every byte. The CPU still sets up and manages DMA operations; mechanisms like the IOMMU can restrict which memory regions a device may access.

### Networks and Connectivity Metrics

| Metric | Meaning | Example Impact |
|---|---|---|
| Link speed | Nominal speed of the link. | 1 Gbit/s Ethernet or Wi-Fi per standard and operating conditions. |
| Throughput | Actual rate of successfully transferred data. | Lower than link speed due to overhead, sharing, interference, or device limits. |
| Latency | Time for data to travel from source to destination, or response time. | Strongly affects interactive applications. |
| Jitter | Variation in latency across packets. | Can destabilize real-time voice and video. |
| Packet loss | Fraction of packets lost. | Causes retransmissions, reduced throughput, or disruptions. |
| Error rate | Rate of bit or frame transmission errors. | Can lead to drops and retransmissions at various layers. |

Link speed does not equal application speed. A 1 Gbit/s connection may yield lower goodput due to headers, protocols, server limits, competing traffic, or intermediate devices. For applications requiring quick responses, latency may matter more than peak throughput.

### Network Latency

Network latency typically includes processing, queuing, transmission, and propagation delays. For a packet of \(L\) bits on a link of rate \(R\) bits/s, transmission delay is approximately:

\[
d_{\text{trans}} = \frac{L}{R}
\]

Propagation delay depends on physical path length \(d\) and signal propagation speed \(v\):

\[
d_{\text{prop}} = \frac{d}{v}
\]

A small packet on a fast link can have very low transmission delay yet still wait a long time in queues or traverse a long physical path. Thus, upgrading link speed reduces only one component of latency.

### Sharing Connectivity

Multiple processes or devices can share a single network interface. The OS and network devices maintain buffers, queues, schedulers, and traffic classification policies. If concurrent streams exceed egress link capacity, queues grow and can overflow.

QoS (*Quality of Service*) allows classifying, prioritizing, or weighting certain traffic types. For instance, voice packets can be placed in a higher-priority queue than background backups. QoS allocates existing capacity; it does not create additional physical bandwidth.

## 7. How the Operating System Manages and Shares Resources

The operating system is the coordination layer between programs and hardware. It tracks resources, allocates them on request, reclaims them when no longer needed, and protects processes from unauthorized access.

### Allocation and Reclamation

Some resources are allocated in measurable units:

- CPU is granted in time slices or per scheduling policies.
- RAM is allocated as pages or virtual address regions.
- Storage is managed via files, blocks, volumes, and quotas.
- Devices are accessed through drivers, command queues, and device permissions.
- Sockets and network connections are created, tracked, and closed according to communication lifecycles.

Some resources are shared concurrently; others require locks or synchronization to prevent two tasks from unsafely modifying shared state. Allocation must balance performance, fairness, priority, and protection boundaries.

### Time-Sharing and Space-Sharing

- **Time-sharing:** multiple processes take turns using the same resource. The CPU is a clear example: the scheduler switches the CPU among threads.
- **Space-sharing:** a resource is partitioned into regions or slices so multiple consumers use it simultaneously. RAM can be partitioned into pages belonging to different processes; storage capacity can be partitioned into volumes or quotas.

Some resources combine both approaches. A disk can hold multiple volumes, each serving multiple I/O requests over time through device queues.

### Isolation and Limits

Operating systems and virtualization platforms can enforce:

- Access permissions limiting which resources a process can read, write, or execute.
- Quotas limiting storage space or object counts.
- CPU and memory limits for process groups, services, or containers.
- Limits on process, thread, socket, and file descriptor counts.
- Cgroups on Linux or equivalent resource management mechanisms on other OSes.
- Namespaces and isolation mechanisms restricting a process's view of resources.

Resource limits prevent a buggy or greedy task from disrupting the entire system. However, overly tight limits can cause services to be throttled, denied allocations, or frequently stalled.

## 8. Resource Contention and Bottlenecks

**Resource contention** occurs when multiple tasks simultaneously require a limited resource. If service capacity cannot meet total demand, some tasks must wait or be rejected.

A **bottleneck** is the resource or component that limits the overall performance of a workload. Bottlenecks can shift depending on workload type and over time.

Examples:

- Saturated CPU causes thread run queues to grow.
- Insufficient RAM triggers frequent page faults and swapping.
- A low-IOPS storage device makes database queries wait.
- A saturated network link causes packet queuing and higher latency.
- A shared lock makes many threads wait even while the CPU sits idle.

### Is High Utilization Always Bad?

No. High utilization of a resource may mean it is being put to effective use. Problems arise when high utilization is accompanied by rising wait times, stagnant throughput, errors, or missed job deadlines.

A system at 95% CPU utilization that still meets response-time targets may be operating healthily. Conversely, a system at only 30% CPU that feels slow may be waiting on storage, network, locks, or a single-threaded bottleneck.

### Queues and Latency

When requests arrive faster than they can be processed, they accumulate in queues. Longer queues generally increase wait times. If a finite buffer fills up, new requests may be rejected or data dropped.

A simple model:

\[
\text{Queue rate of change}
= \text{Arrival rate} - \text{Service rate}
\]

If the average arrival rate exceeds the service rate over a sustained period, the queue grows until load subsides, capacity increases, or buffers overflow. Increasing buffer sizes can absorb short bursts, but does not resolve sustained overload; it may simply turn packet drops into longer wait times.

### Bottlenecks Can Shift

Suppose a server is initially limited by a slow disk. After upgrading to an SSD, the CPU may become the next limit. Once CPU usage is optimized, the network or database may become the bottleneck. Therefore, re-measure the system after each change rather than assuming a single upgrade will speed up the entire application.

## 9. Coordinating Resources: A Web Server Example

Suppose a server runs a web application, serving browser requests and reading data from a database. Each request may touch all four resource groups.

### Request Processing Flow

1. The network interface receives packets and places data into OS buffers.
2. The network stack processes protocols and delivers data to the process's socket.
3. The CPU executes application code, validates the request, and builds a query.
4. The application accesses data in RAM or requests reads from the database on storage.
5. If data is already in cache, results return quickly; on a cache miss, the storage device must serve the request.
6. The CPU processes the results and builds the response.
7. The OS queues outgoing data; the network interface transmits the response to the client.

### Identifying Bottlenecks by Symptom

| Observed Symptom | Potentially Constrained Resource | Metrics to Inspect |
|---|---|---|
| Busy CPU, growing run queue, high app processing time | CPU | CPU time, per-core utilization, run queue, scheduling wait time. |
| RAM nearly full, rising page faults and swap | Memory | Memory pressure, working set, page faults, swap-in/swap-out. |
| Slow queries, high I/O latency | Storage | IOPS, throughput, I/O latency, queue depth, cache hit rate. |
| Slow network responses, rising retransmissions or packet loss | Connectivity | Throughput, RTT, jitter, loss, interface queues, and link errors. |
| Low CPU yet requests still wait | Other resources or synchronization | I/O wait time, lock contention, thread states, service queues. |

### Examples of Mitigation Directions

- If CPU is the bottleneck, optimize algorithms, eliminate redundant work, add appropriate parallelism, or scale compute capacity.
- If RAM is scarce, shrink the working set, tune caches, limit concurrent processes, or add memory.
- If storage is the bottleneck, optimize queries, reduce random I/O, add caching, upgrade devices, or distribute load.
- If network is the bottleneck, reduce payload sizes, apply appropriate compression, improve network paths, cache closer to users, or configure QoS.

Avoid applying mitigations before confirming via measurement. For example, adding threads may improve throughput when CPU headroom exists, yet worsen memory contention or lock contention.

## 10. Measuring Resource Performance and Health

Resource monitoring helps distinguish issues caused by insufficient capacity, high latency, contention, or hardware failure. A single metric is rarely enough; combine metrics over time and correlate them with application behavior.

### Metric Groups to Track

| Resource | Suggested Metrics | Questions to Answer |
|---|---|---|
| CPU | Utilization, run queue, CPU time, context switches, throttling | Does the CPU have enough capacity and is it thermally/power throttled? |
| Memory | Used/available, working set, page faults, swap, cache hits | Do processes have enough RAM and access data efficiently? |
| Storage | IOPS, throughput, latency, queue depth, device errors | Are read/write requests being served in time? |
| Network | Link utilization, throughput, RTT, jitter, packet loss, errors | Does the path have sufficient capacity and stability? |
| Application | Request rate, response time, error rate, queue length | Are users getting correct results on time? |

### Averages, Percentiles, and Peak Load

Averages can hide severe slowdowns. For interactive services, inspect percentiles such as p50, p95, and p99 of response times:

- p50 is the threshold within which 50% of requests complete.
- p95 is the threshold within which 95% of requests complete.
- p99 is the threshold within which 99% of requests complete.

If p50 is good while p99 is very high, a small subset of requests is suffering high latency. Causes may include slow queries, cache misses, queuing, garbage collection, lock contention, or a degraded network node.

### Measure in the Right Place and Time Window

When measuring resources, explicitly record:

- Is the measurement scope the whole machine, a process, a container, or a device?
- How long is the sampling interval?
- What are the tool's units and calculation method?
- Is the metric an average, peak, or percentile?
- Were there deployments, backups, updates, or traffic shifts during the same window?

A machine might show low average CPU over an entire day while saturating during a few peak minutes. Coarse sampling intervals can miss short saturation bursts.

## 11. Scaling Capacity and Distributing Load

As demand grows, systems can scale resources along two primary axes:

- **Vertical scaling:** increasing the capacity of a single machine, such as adding CPU, RAM, faster SSDs, or higher-speed network interfaces.
- **Horizontal scaling:** adding machines or instances to split load and increase total serving capacity.

Vertical scaling is often simpler for applications, yet bounded by single-machine limits and can leave a single point of failure. Horizontal scaling improves load distribution and redundancy, yet introduces routing, data synchronization, session state, load balancing, and partial failure across nodes.

### Load Balancing

A load balancer distributes requests across multiple machines or processes. Policies may use round-robin, open connection counts, capacity weights, latency, or health checks. Effective load balancing must account for actual capacity and shared dependencies such as databases, caches, or network links.

If you add more application servers that all hit an already-saturated database, the bottleneck simply moves to the database. Scaling one tier does not automatically scale the remaining tiers.

### Redundancy and Resilience

Critical resources can be made redundant using multiple devices, network paths, or data replicas. Redundancy helps keep a system running when a component fails, yet requires failure detection, failover, synchronization, and testing.

Two data replicas do not automatically guarantee consistency. If both accept writes without synchronization rules, data can conflict. Likewise, two network links do not improve availability if both traverse a single shared device or physical path prone to failure.

## 12. Resources in Virtual Machines and Containers

Virtual machines and containers enable sharing physical infrastructure across logically independent execution environments.

### Virtual Machines

A hypervisor partitions physical CPU, memory, devices, and storage across virtual machines. Each VM has a guest OS and sees a set of virtual hardware. Multiple VMs can contend for physical CPU, RAM, storage bandwidth, and network on the host.

If total allocated RAM exceeds physical capacity, the platform may rely on ballooning, swapping, or allocation denials depending on configuration. Overcommit allows total allocated logical resources to exceed physical resources under the assumption that VMs do not peak simultaneously; when that assumption fails, performance can drop sharply.

### Containers

Containers typically share the host OS kernel while being isolated via namespaces, cgroups, and related mechanisms. Cgroups can cap CPU, memory, and I/O; quotas limit the resources a container can consume.

Overly tight limits can cause CPU throttling or container termination on memory breaches. Overly loose limits allow one container to impact other services on the same host.

### Measuring Resources at the Right Layer

When an application runs inside a container or VM, inspect metrics both inside the guest environment and at the host/hypervisor level. A container may report low CPU usage under its own calculation while being throttled by a quota; a VM may see available logical CPUs while waiting on physical CPU scheduling. Metrics must be interpreted relative to the measurement layer and allocation policy.

## 13. Principles for Efficient Resource Use

- **Measure before optimizing:** identify bottlenecks using metrics and response times rather than guessing upgrades.
- **Right-size allocations:** provision resources for real demand and growth headroom while avoiding waste.
- **Isolate workloads:** constrain background jobs, backups, and batch work so they do not degrade interactive services.
- **Use caching purposefully:** keep frequently used data close to processing while managing consistency and expiration.
- **Reduce unnecessary I/O:** batch operations, use sequential access when appropriate, tune queries, and avoid redundant reads/writes.
- **Minimize data transfer:** send only needed data, and apply compression when savings outweigh CPU and latency costs.
- **Design for peak load:** evaluate bursts, concurrency, and queue limits rather than relying solely on average traffic.
- **Enforce limits and isolation:** set quotas, timeouts, concurrency limits, and least privilege so no single component monopolizes resources.
- **Monitor reliability:** track hardware errors, temperatures, power, device health, and backup/restore test outcomes.
- **Verify after changes:** confirm performance and stability after upgrades, deployments, or configuration edits.

## 14. Common Misconceptions

- **Assuming high CPU utilization is always bad:** check response times, queues, and service objectives. A busy CPU can indicate efficient capacity usage.
- **Equating core count with performance:** performance also depends on IPC, clock rate, caches, memory, architecture, and parallelism.
- **Treating RAM and storage as the same:** RAM serves active data at lower latency; storage retains data long term and is typically slower.
- **Assuming more RAM always fixes slow applications:** applications may be bound by CPU, memory bandwidth, storage, network, or synchronization locks.
- **Equating IOPS with MB/s:** IOPS measures operations per second; throughput measures data volume per second. Block size and access patterns govern their relationship.
- **Assuming nominal network speed equals application speed:** overhead, sharing, queuing, packet loss, and server limits reduce goodput.
- **Assuming bigger buffers are always better:** large buffers absorb bursts yet can prolong wait times if load exceeds service capacity over time.
- **Assuming RAID is a backup:** RAID provides device fault tolerance per configuration level; it does not fully protect against accidental deletion, malware, or logic bugs.
- **Assuming adding servers always increases throughput:** shared dependencies such as databases, storage, and networks can become new bottlenecks.

## 15. Self-Check Questions

Try analyzing the following scenarios:

1. A server has a 16-core CPU, yet the application responds slowly. Which resources or metrics should you check next?
2. Why do caches reduce average access time without guaranteeing every access is equally fast?
3. Distinguish RAM capacity, memory bandwidth, and memory latency.
4. An SSD exhibits high IOPS yet low throughput in a benchmark. What workload characteristics could explain this result?
5. Why does a successful file write call not automatically mean data is durable on the storage device?
6. Distinguish throughput and latency of a network connection using examples of file downloads and interactive queries.
7. If the arrival rate into a queue continuously exceeds the service rate, what happens?
8. How does flow control differ from congestion control when an application transmits data over a network?
9. Why might adding application servers fail to improve system performance if the database is already saturated?
10. A container is experiencing CPU throttling even though the host has plenty of spare capacity. Which limits should be checked?

If you can identify the resources a request uses, distinguish capacity from performance, read key metrics, and explain bottlenecks, you have the foundation needed to analyze the health of a computer system.

## Conclusion

Compute capacity, memory, storage, and connectivity are the four foundational resource groups enabling systems to execute programs, retain data, and exchange information. Each group has distinct capacity, latency, throughput, and limits; application performance depends on how resources coordinate and how the operating system shares them among tasks.

When multiple requests contend for resources, queues and latency can grow; if demand exceeds serving capacity for long periods, systems can saturate or reject work. Measuring the right metrics, identifying bottlenecks, allocating wisely, isolating workloads, and building redundancy help systems use resources efficiently, reliably, and scalably.

# Memory Virtualization, Nested Page Tables, and Address Translation Overhead

## Why Does Memory Virtualization Require an Extra Translation Layer?

Every process typically uses **virtual addresses**. The operating system maps virtual addresses to physical addresses that the process can use, while protecting address spaces between processes. This mechanism allows a program to use its own address space without knowing the physical location of data in RAM.

Inside a virtual machine, the *guest OS* also needs to perform this function. The guest believes it manages a dedicated physical memory region, yet the memory the guest sees is actually only a portion of resources allocated by the hypervisor. The hypervisor must map guest physical address regions to the server's physical RAM.

Therefore, memory accesses inside a VM typically involve two translation layers:

1. The guest OS translates process virtual addresses to guest physical addresses.
2. The hypervisor and hardware translate guest physical addresses to host physical addresses.

This mechanism is called **nested paging**, **two-dimensional paging**, or **second-level address translation**, depending on the literature and platform. Intel provides common hardware support via **Extended Page Tables (EPT)**; AMD uses **Nested Page Tables (NPT)**, also commonly referred to as Rapid Virtualization Indexing (RVI) in AMD documentation.

Two translation layers allow the guest OS to continue managing memory under its standard model, while the hypervisor retains control over physical RAM. In return, the CPU may perform extra work during address translation, especially when the TLB does not hold the needed mapping. Understanding this mechanism helps explain why a VM with sufficient configured vCPUs and RAM can still run slowly due to page walks, cache misses, memory pressure, or remote NUMA accesses.

## Three Address Types to Distinguish

When reading about memory virtualization, distinguish three address types:

| Symbol | Name | Meaning |
|---|---|---|
| GVA | Guest Virtual Address | Virtual address used by a process inside the guest |
| GPA | Guest Physical Address | Physical address in the memory space seen by the guest OS |
| HPA | Host Physical Address | Actual physical RAM address on the host server |

The path can be illustrated as follows:

~~~mermaid
flowchart LR
    A["GVA<br/>Process virtual address"] -->|"Guest page tables"| B["GPA<br/>Guest physical address"]
    B -->|"EPT / NPT"| C["HPA<br/>Host RAM address"]
    C --> D["Physical RAM"]
~~~

For example, a process inside a guest accesses GVA `0x4000`. The guest page table might map the page containing that address to GPA `0xA000`. Then EPT/NPT maps GPA `0xA000` to HPA `0x12000`. These addresses only illustrate the mapping relationship; actual values depend on the system and page size.

Crucially, **a GPA is not a real physical RAM address**. The guest OS may treat GPAs as physical addresses of its own computer, yet the hypervisor still decides which GPA maps to which HPA, and with which read/write/execute permissions.

## Reviewing Virtual Memory and Guest Page Tables

### Virtual Addresses and Paging

A program typically generates virtual addresses. The operating system's memory manager uses a **page table** to map virtual pages to physical **page frames**.

A virtual address is split into:

- **Page number:** page index used for page table lookup.
- **Page offset:** byte position within the page.

With a 4 KiB page, the offset requires 12 bits because \(2^{12}=4096\). The remaining bits of the address identify the virtual page and page table levels.

Page tables also store protection attributes, such as whether a page is readable, writable, or executable; whether the page is present in memory; and several status bits. If a mapping is invalid or access permissions are violated, the CPU raises a page fault for the operating system to handle.

### Multi-Level Page Tables

Modern virtual address spaces are typically very large. Using a flat page table holding an entry for every page would waste memory even when a process uses only a small fraction of its address space. Multi-level page tables only allocate sub-tables for address ranges actually in use.

On x86-64 with common four-level paging, a linear address is split into indices to look up PML4, PDPT, PD, and PT, plus the offset. Five-level configurations also exist on supported CPUs and operating systems. Not every architecture uses these exact names or level counts.

~~~mermaid
flowchart TD
    VA["Guest virtual address"] --> L4["Level 4: PML4"]
    L4 --> L3["Level 3: PDPT"]
    L3 --> L2["Level 2: Page Directory"]
    L2 --> L1["Level 1: Page Table"]
    L1 --> PF["Guest page frame (GPA)"]
~~~

When the lookup succeeds, the guest OS obtains the corresponding GPA. On a non-virtualized physical machine, the GPA here corresponds to the physical address used by hardware. Inside a VM, the GPA still needs to be translated through the EPT/NPT layer to reach the HPA.

## Second-Level Address Translation: EPT and NPT

### What Do EPT/NPT Do?

EPT/NPT are page tables established by the hypervisor to map GPA to HPA. The CPU consults these tables when accessing RAM from a guest. The hypervisor can modify mappings to allocate, reclaim, or protect VM memory.

EPT/NPT tables store information such as:

- the HPA corresponding to a GPA;
- whether the page is readable, writable, or executable;
- memory attributes and certain access states;
- bits supporting accessed or dirty page tracking, if hardware supports them and the hypervisor uses them.

EPT/NPT establish an extra protection boundary. Even if the guest OS has a bug or attempts to access a GPA outside its allocated range, hardware still checks the second-level mapping before permitting HPA access. The guest cannot modify EPT/NPT itself to seize RAM from another VM.

### Intel EPT and AMD NPT

| Mechanism | Platform | Role |
|---|---|---|
| EPT | Intel VT-x | Translates GPA to HPA via second-level page tables |
| NPT / RVI | AMD-V | Translates GPA to HPA via nested page tables |
| Shadow page tables | Software mechanism maintained by hypervisor | Builds an effective mapping table from GVA to HPA instead of relying directly on nested paging |

EPT and NPT differ in architectural details and configuration, but solve the same problem: the guest has its own page tables, while the hypervisor controls the final mapping to physical RAM.

### Permissions Are Checked Across Both Layers

A memory access must satisfy permissions in both the guest page table and the second-level page table. For instance, if the guest allows writing to a GPA but EPT only allows reading, the CPU must still block the write. The second level can tighten permissions relative to the guest; it cannot be used to grant permissions the guest denied.

This is vital for VM isolation and hypervisor memory protection. EPT/NPT also support execute permissions, helping the hypervisor prevent code execution from certain guest memory regions according to policy.

## How Does a Memory Access Happen?

Suppose a thread inside a VM reads data at a GVA not yet in the TLB. The CPU must locate the mapping before reading the data.

Conceptual flow:

1. The CPU checks the TLB for the corresponding GVA mapping.
2. On a TLB miss, hardware starts a page walk on the guest page tables.
3. Guest page table entries are read. Because the addresses used to access these entries are GPAs, each read of a guest page table entry must also be translated via EPT/NPT.
4. Once the data page's GPA is found, the CPU translates that GPA to an HPA via EPT/NPT.
5. The CPU checks access permissions and performs the read at the HPA.
6. The mapping may be cached in the TLB or translation caches so subsequent accesses are faster.

~~~mermaid
flowchart TD
    A["CPU receives GVA"] --> B{"TLB hit?"}
    B -->|"Yes"| C["Retrieve cached translation"]
    B -->|"No"| D["Walk guest page tables"]
    D --> E["Each guest PTE read requires translating GPA via EPT/NPT"]
    E --> F["Find data page GPA"]
    F --> G["Translate GPA to HPA"]
    G --> H["Check permissions and access RAM"]
    C --> H
    H --> I["Update / use TLB and translation caches"]
~~~

The diagram is simplified to show dependencies. Real CPUs may use page-walk caches, data caches, and hardware optimizations to avoid reading every page table level from RAM repeatedly.

### Why Can a Nested Page Walk Be Expensive?

In a non-virtualized system, on a TLB miss, the CPU reads page table levels to find the physical address. In a VM with EPT/NPT, each time hardware reads a guest page table entry, that entry's address is a GPA and must be translated through the second level.

Consequently, one guest page walk can trigger multiple EPT/NPT lookups. With multi-level page tables at both layers, the number of memory references in an uncached scenario can increase significantly compared to a single-level page walk. One should not assume a single fixed number for all CPUs: level counts, page sizes, TLBs, page-walk caches, CPU caches, and hardware implementations all affect the total.

For example, if a guest uses four-level page tables and EPT also uses four levels, reading each guest page table entry can require a separate EPT walk. Translation caches and CPU caches commonly retain intermediate results, so actual accesses do not necessarily traverse the full lookup chain from scratch on every TLB miss.

The highest overhead typically appears when a workload experiences frequent TLB misses, has a large working set, exhibits poor memory locality, or frequently modifies mappings. On a TLB hit, the CPU uses the cached translation and avoids most page-walk overhead.

## TLB and Translation Caches

### What Is the TLB?

The **Translation Lookaside Buffer (TLB)** is a small, high-speed cache storing recent address translations. The TLB prevents the CPU from walking full page tables on every memory access.

Inside a VM, hardware must ensure translations are tagged with the proper context. The same GVA can map to different GPAs in two VMs; the same GPA can map to different HPAs across VMs. Therefore, the TLB must distinguish address spaces and virtualization contexts.

Mechanisms such as **Address Space ID (ASID)**, **Process-Context ID (PCID)**, or **Virtual Processor ID (VPID)** tag TLB entries with the appropriate context depending on architecture. When switching processes or VMs, the CPU can retain tagged entries instead of flushing the entire TLB, provided hardware and hypervisor use the mechanism properly.

### TLB Hit and TLB Miss

- **TLB hit:** the required translation is found; the CPU proceeds quickly to permission checks and data access.
- **TLB miss:** no matching translation is present; hardware performs a page walk or invokes the corresponding handler.
- **Page fault:** the mapping does not exist, the page is not present, or access permissions are violated; the OS/hypervisor must handle it. A TLB miss is not the same as a page fault.

This distinction is critical. A TLB miss is usually just a cache miss handled automatically by a page walk. A page fault is an event regarding mapping validity or state, which may require kernel or hypervisor intervention.

### Page-Walk Cache

CPUs can cache intermediate results while walking page table levels. These caches are commonly called page-walk caches or paging-structure caches. If a subsequent access shares upper page table levels, the CPU can skip several memory reads.

These caches reduce nested page-walk overhead, though they do not eliminate all latency. When a workload moves to a new address region or page tables change, portions of cached data may no longer be useful.

### Invalidation and TLB Shootdown

When the OS or hypervisor modifies mappings, stale TLB entries may become invalid. The CPU must invalidate affected entries or use generation/tag mechanisms to avoid using stale translations.

On multi-core machines, the same address space may be used across multiple cores. Asking other cores to discard relevant TLB entries is commonly called a **TLB shootdown**. Cross-core synchronization and signaling can be time-consuming, especially when mappings change frequently.

Virtualization also has second-level mappings. Modifying EPT/NPT may require corresponding invalidation via hardware instructions such as `INVEPT` or `INVLPGA` depending on the platform. The hypervisor must ensure no core continues using stale translations after changing permissions or reclaiming RAM regions.

## Shadow Page Tables and Nested Paging

Before CPUs widely supported EPT/NPT, hypervisors commonly used **shadow page tables** to build mappings that hardware could use directly.

### How Do Shadow Page Tables Work?

The guest OS still maintains its own page tables, while the hypervisor tracks changes and constructs shadow page tables mapping GVA directly to HPA. The CPU uses the shadow page tables for address translation. The hypervisor must ensure shadow tables accurately mirror the mappings and permissions requested by the guest while preventing the guest from exceeding its allocated memory boundaries.

One implementation marks pages containing guest page tables so updates trigger a trap/VM exit. The hypervisor observes the change and updates the shadow table. This approach can create substantial overhead when the guest modifies page tables frequently.

### Comparing Shadow Paging and Nested Paging

| Criterion | Shadow Page Tables | EPT/NPT |
|---|---|---|
| Mapping used by hardware | Shadow table GVA → HPA | Guest page table GVA → GPA, then EPT/NPT GPA → HPA |
| Tracking guest changes | Hypervisor must monitor and synchronize shadow tables | Hardware supports two-level translation; hypervisor manages second-level tables |
| Primary overhead | Trap/VM exit when guest edits page tables, maintaining shadow tables | Nested page walk on TLB miss and managing second-level tables |
| Hardware support | Usable on platforms lacking nested paging | Requires CPU support for EPT/NPT |
| Characteristics | Can be effective for certain workloads but complex to manage | Eliminates much shadow-table synchronization overhead, generally suited to modern CPUs |

Nested paging does not mean zero address translation overhead. It shifts most two-layer mapping work to hardware, yet TLB misses can still be costlier than single-level translation.

## Distinguishing Guest Page Faults from EPT/NPT Violations

Inside a VM, a memory access can fail at two different layers.

### Guest Page Fault

A guest page fault occurs when the page table managed by the guest OS lacks a valid mapping or guest permissions are violated. For example:

- a process accesses an unmapped address;
- a page was swapped out and must be loaded back;
- a process writes to a read-only page;
- a process executes code from a non-executable region.

In normal configurations, the CPU delivers the page fault to the guest OS to handle. The guest kernel may allocate a page, load data, perform copy-on-write, or send an error signal to the process. Not every guest page fault requires hypervisor intervention.

### EPT Violation or NPT Fault

An EPT violation occurs when a GPA lacks an appropriate second-level mapping or a read/write/execute operation violates EPT permissions. This is an issue at the boundary managed by the hypervisor. The CPU typically generates a VM exit for the hypervisor to handle.

The hypervisor can:

- allocate or map an appropriate host page;
- adjust permissions if the access is valid per policy;
- handle dirty-page tracking or copy-on-write mechanisms;
- deny access if the guest exceeds its allocated bounds;
- report an error or terminate the VM in cases of misconfiguration or severe violation.

An EPT violation does not necessarily mean the VM is malicious. It can occur during legitimate mechanisms such as demand allocation, copy-on-write, or access tracking; some platforms also modify second-level mappings during memory reclamation workflows. Examine the reason, address, permissions, and hypervisor logs before drawing conclusions.

### Comparison Table

| Situation | Detecting Layer | Typically Handling Component |
|---|---|---|
| GVA not yet mapped by guest | Guest page table | Guest OS |
| Guest writes to a page marked read-only by guest policy | Guest page table | Guest OS or faulting process |
| GPA lacks an HPA mapping | EPT/NPT | Hypervisor |
| Guest accesses a GPA outside its allocated region | EPT/NPT | Hypervisor denies or handles per policy |
| Guest page table modified before shadow table updated | Shadow paging | Hypervisor synchronizes shadow table |

## Sources of Address Translation Overhead in VMs

Translation overhead does not stem from a single EPT lookup alone. Multiple factors combine:

### 1. TLB Misses and Nested Page Walks

A TLB miss requires hardware to walk page tables. With nested paging, reading guest page table entries also requires second-level translation. Workloads with working sets larger than TLB reach or random access patterns can generate more misses.

### 2. Cache Misses During Page Walks

Page table entries reside in memory. If CPU caches do not hold them, the page walker must access lower-level caches or RAM. RAM latency is much higher than a TLB hit, so a cold page walk can stall the pipeline.

### 3. Page Faults and VM Exits

When a page is not yet allocated or a second-level mapping does not exist, the hypervisor may have to handle a VM exit, allocate RAM, or update page tables. Control transfer, handling, and resuming the guest add latency.

### 4. Mapping Changes and Invalidation

The guest OS and hypervisor may frequently create/destroy mappings, change permissions, or migrate pages. TLB invalidation and cross-core synchronization can add overhead.

### 5. Memory Pressure and Paging

If the guest lacks RAM, the guest OS may swap pages to disk. If the host also lacks RAM, the hypervisor/host may reclaim or page out the VM's backing pages. When both layers page simultaneously, data can bounce between RAM and storage, causing severe latency.

### 6. Remote NUMA Access

On NUMA servers, a vCPU may run on one node while backing RAM pages reside on another node. Remote memory access typically incurs higher latency and different bandwidth than local RAM access. This issue is not the page walk itself, yet it slows every RAM access—including page table reads.

## How Do Huge Pages Reduce Overhead?

### What Are Huge Pages?

The base page size on many systems is 4 KiB. CPUs and operating systems also support larger pages such as 2 MiB or 1 GiB on certain x86-64 configurations. Actual sizes and support depend on architecture, OS, and hypervisor.

Huge pages allow a single TLB entry to cover a much wider memory region. For instance, an entry mapping a 2 MiB page covers 512 times as many bytes as a 4 KiB page. Thus, the same working set can require fewer TLB entries.

### Benefits for Nested Paging

If the guest uses huge pages and EPT/NPT can also map contiguous HPA regions with huge pages, hardware can skip lower page table levels. This reduces the number of page table entries read and relieves pressure on TLB and page-walk caches.

Benefits can include:

- increased TLB reach—the total memory capacity covered by TLB entries;
- fewer TLB misses for workloads with large working sets;
- fewer page-walk levels in certain cases;
- reduced page-table metadata and mapping management overhead;
- improved performance for memory-latency-sensitive workloads.

### Trade-Offs of Huge Pages

Huge pages are not always better:

- allocating large contiguous regions can be difficult when RAM is fragmented;
- a process using only a small part of a huge page may still hold the entire allocated region;
- copy-on-write, memory sharing, or ballooning may require splitting huge pages;
- fine-grained protection permissions are harder to express;
- overusing huge pages can reduce memory flexibility.

Choose page sizes based on workload and platform. Databases or VMs with large, stable working sets can benefit; small, fragmented workloads or those needing flexible allocation may not.

## Memory Overcommit, Ballooning, and Host Paging

### Memory Overcommit

A hypervisor can configure total VM RAM larger than physical RAM. This is **memory overcommit**. It exploits the fact that many VMs do not use all RAM simultaneously, but introduces risk when demand rises concurrently.

For example, a host has 64 GiB of RAM while total configured RAM across VMs is 100 GiB. That does not mean 100 GiB of data always sits in RAM; the hypervisor relies on actual usage, reclamation policies, and memory mechanisms to satisfy demand.

### Ballooning

**Ballooning** uses a driver inside the guest to coordinate reclaiming memory. When the hypervisor needs RAM, it asks the balloon driver inside the guest to allocate pages the guest can release. The guest OS views those pages as occupied and may reclaim caches or swap other pages to satisfy the request.

Ballooning lets the hypervisor reclaim RAM while keeping the guest OS involved in managing its own memory. However, if the guest is already under memory pressure, ballooning can force the guest to swap or slow down applications.

### Host Paging and Double Paging

If the host lacks RAM, it can page VM backing pages out to storage. The guest OS can also swap its own pages out to virtual disk. When both layers swap, accessing data may require the host to fetch the page holding VM memory first, before the guest reads the inner page. This scenario is sometimes called **double paging** and can severely degrade performance.

Not every hypervisor handles host paging identically; some platforms have dedicated reclaim, compression, ballooning, or reservation mechanisms. The key is monitoring memory pressure on both host and guest, rather than looking solely at configured RAM numbers.

### Memory Sharing and Deduplication

Some platforms can share pages with identical content across VMs via copy-on-write. This reduces RAM usage when multiple VMs hold identical pages, such as the same OS or libraries.

When a VM writes to a shared page, the hypervisor creates a private copy to preserve isolation. Memory sharing incurs scanning/comparison CPU overhead and can raise security considerations due to timing observations or resource contention. Consequently, page-sharing policies depend on the platform and security requirements.

## NUMA and VM Memory Placement

Multi-socket servers usually have a **NUMA (Non-Uniform Memory Access)** architecture. Each NUMA node has local CPUs and local RAM; CPUs access RAM on other nodes across inter-socket interconnects, typically with higher latency.

In virtualized environments, the hypervisor may try to place a VM's vCPUs and RAM close together. If vCPUs run on node 0 while most backing pages sit on node 1, memory accesses may cross the NUMA interconnect and run slower.

Related concepts:

- **vNUMA:** virtual NUMA topology exposed to the guest so the guest OS can schedule and allocate memory aligned with the host's approximate layout.
- **NUMA locality:** the degree to which vCPUs access local RAM versus remote-node RAM.
- **Memory affinity:** policy favoring placing memory near specific CPUs or nodes.
- **CPU pinning:** binding vCPUs to physical CPUs; can help latency-sensitive workloads at the expense of scheduling flexibility.

vNUMA is only helpful if the topology presented to the guest matches how the hypervisor places resources. An unsuitable vNUMA configuration can cause the guest to allocate memory on the wrong node or increase remote accesses.

## Is Nested Virtualization the Same as Nested Paging?

Both terms contain "nested," yet refer to different concepts:

- **Nested paging:** two-level address translation inside a VM: GVA → GPA → HPA.
- **Nested virtualization:** running a hypervisor inside a VM, so a second-level hypervisor (L1) can run third-level VMs (L2).

In nested virtualization, address translation can acquire yet another logical layer. CPUs and hypervisors must coordinate to map L2 memory through the L1 environment and then to host RAM. Modern hardware can support some optimizations, but nested virtualization is typically more complex and carries extra overhead compared to standard VMs.

For example, a developer might run KVM inside a VM to test creating child VMs. That is nested virtualization. Meanwhile, the EPT/NPT used by that VM to translate guest addresses to host addresses is nested paging.

## Estimating Performance Impact

A simple model illustrates average address translation cost:

\[
T_{\text{avg}} \approx T_{\text{hit}} +
r_{\text{miss}}\times T_{\text{walk}}
\]

Where:

- \(T_{\text{hit}}\) is the access cost on a TLB hit;
- \(r_{\text{miss}}\) is the TLB miss rate;
- \(T_{\text{walk}}\) is the average page-walk cost on a miss.

This model is simplified because some page walks can overlap, be cached, or incur page faults. Inside a VM, \(T_{\text{walk}}\) can be higher due to nested translation.

Illustrative example: suppose a workload has a TLB hit cost of 1 unit, a 5% miss rate, and an average page-walk cost of 20 units. Average cost per the model is:

\[
T_{\text{avg}} \approx 1 + 0.05 \times 20 = 2
\]

If huge pages and good locality reduce the miss rate to 1%, with the same assumed walk cost:

\[
T_{\text{avg}} \approx 1 + 0.01 \times 20 = 1.2
\]

These numbers only illustrate the calculation and do not represent benchmarks of any specific CPU. TLB miss rates, walk costs, and overlap behavior must be measured on real systems.

Beyond address translation, access time is also affected by data caches, RAM latency, NUMA, contention, I/O, and guest/host paging. Therefore, do not conclude a VM is slow solely because of two translation layers.

## Measuring and Diagnosing Virtualized Memory Overhead

### What to Observe

When a VM shows poor memory performance, inspect across multiple layers:

| Layer | Metrics or Indicators | Questions to Answer |
|---|---|---|
| Guest OS | Page faults, swap-in/swap-out, working set, memory pressure | Is the guest short on RAM or accessing non-resident pages? |
| CPU | TLB misses, page-walk cycles, cache misses, stall cycles | Is the CPU spending time translating addresses or waiting for data? |
| Hypervisor | Ballooning, host paging, memory reservation, EPT/NPT faults | Is the hypervisor reclaiming RAM or handling many mapping faults? |
| Host | Available RAM, swap, NUMA locality, memory bandwidth | Is the host overloaded or placing memory far from vCPUs? |
| Application | Latency, throughput, working set, access patterns | Does the workload access randomly or have an oversized working set? |

### Observation Tools on Linux

Several commands can help investigate:

~~~bash
# Inspect host/guest memory and swap
free -h
vmstat 1

# Inspect CPU and NUMA topology
lscpu
numactl --hardware

# Inspect system NUMA statistics
numastat

# Inspect CPU performance counters (depends on CPU/kernel and permissions)
perf stat -e cycles,instructions,cache-misses,page-faults -- ./workload
~~~

Specific TLB/page-walk counters vary across CPU generations and `perf` event names. You may need to look up supported events for your CPU before using them. On KVM hosts, some `perf` versions provide virtualization event groups like `perf kvm stat`, though observability depends on kernel, configuration, and permissions.

Inside a guest, `free` and `vmstat` only show the guest's perspective. Cross-check with hypervisor management tools to see whether the host is ballooning, swapping, or overcommitting.

### A Controlled Testing Process

1. Run the same workload on the host and inside the VM with equivalent input data.
2. Measure execution time, throughput, and latency; repeat runs to reduce noise.
3. Monitor RAM, swap, page faults, and CPU load on both host and guest.
4. Check TLB miss/page-walk events if supported by hardware and tools.
5. Check NUMA locality, ballooning, and host paging.
6. Change one factor at a time, such as page size, allocated VM RAM, or overcommit ratio.
7. Re-measure and compare results while verifying the workload still produces correct outputs.

Do not change multiple parameters at once and infer causality. Memory performance can depend on caches, CPU frequency, NUMA, I/O, and loads from other VMs.

## Ways to Reduce Address Translation Overhead

### Reducing TLB Misses

- Keep working sets sized appropriately for available memory;
- Improve spatial and temporal locality in programs;
- Avoid overly fragmented data structures for TLB-sensitive workloads;
- Consider huge pages for large, stable memory regions;
- Avoid unnecessary mapping changes.

### Reducing Page Faults and VM Exits

- Allocate sufficient RAM for the workload;
- Avoid excessive overcommit;
- Monitor ballooning and host paging;
- Use appropriate drivers and guest tools;
- Limit continuous mapping creation/destruction if possible;
- Configure memory reservations for critical VMs when supported and capacity permits.

### Improving Locality

- Place vCPUs and RAM on the same NUMA node when appropriate;
- Align vNUMA with host topology;
- Avoid rigid pinning if it prevents the scheduler from balancing load;
- Monitor memory bandwidth and inter-VM contention.

### Weighing Huge Pages and Memory Reservations

Huge pages can increase TLB reach and cut page walks, but require contiguous RAM and can reduce flexibility. Memory reservations guarantee RAM for a VM, yet reduce host memory shareable across other VMs. Choose based on latency requirements, working set stability, and actual allocation capacity.

## Common Misconceptions

- **"GPA is a real physical RAM address."** GPA is only a physical address from the guest's perspective; EPT/NPT map GPA to HPA.
- **"Nested paging means running a hypervisor inside a hypervisor."** Nested paging is two-level address translation; nested virtualization is running a hypervisor inside a VM.
- **"Every TLB miss is a page fault."** A TLB miss is typically resolved by a page walk; a page fault occurs when a mapping is absent or access permissions are invalid.
- **"EPT/NPT eliminate all address translation overhead."** EPT/NPT offload two-level translation to hardware, yet TLB misses can still require nested page walks.
- **"Every EPT violation is an attack."** Violations can occur during demand allocation, copy-on-write, or valid memory management mechanisms; examine context.
- **"Adding more configured RAM always makes a VM faster."** If the host lacks RAM or overcommit is too high, giving a VM more RAM can raise host pressure.
- **"Huge pages are always better than 4 KiB pages."** Large pages involve trade-offs in fragmentation, allocation, copy-on-write, and flexibility.
- **"The guest reporting plenty of free RAM means the host also has plenty of RAM."** A guest does not necessarily see host memory pressure; check both layers.
- **"Checking guest page faults alone is enough to diagnose."** Also inspect TLB misses, EPT/NPT faults, ballooning, host paging, and NUMA locality.

## Key Takeaways

Inside a VM, memory addresses are typically translated through two layers: **GVA → GPA** via guest OS page tables and **GPA → HPA** via hypervisor-managed EPT/NPT. This mechanism lets the guest manage its address space like a standalone machine while the hypervisor controls physical RAM and isolation boundaries.

On a TLB hit, the CPU uses the cached translation. On a TLB miss, a guest page walk can trigger additional EPT/NPT translations; page-walk caches and CPU caches help reduce overhead. Guest page faults are handled by the guest OS in standard cases, whereas EPT/NPT violations typically trigger VM exits for the hypervisor. Shadow page tables are an alternative approach in which the hypervisor maintains shadow GVA→HPA mappings.

Performance also depends on huge pages, TLB reach, memory overcommit, ballooning, host paging, and NUMA locality. Diagnosing issues requires observing guest, hypervisor, and host together; measuring actual workloads; and tuning one factor at a time. Understanding translation layers and their costs helps explain memory latency, scalability, and performance in virtualized systems.

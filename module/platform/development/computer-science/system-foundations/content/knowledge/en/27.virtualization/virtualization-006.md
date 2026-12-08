# Virtual CPUs, Allocated Memory, and the Impact of Overcommit

A virtual machine may be configured with 8 virtual CPUs and 16 GiB of RAM, yet that does not mean the hypervisor immediately reserves 8 dedicated physical cores and 16 GiB of isolated RAM for it. A virtual CPU (vCPU) is the processing resource seen by the guest operating system; the hypervisor schedules vCPUs onto the host's logical CPUs. Guest memory is mapped across multiple address layers; the hypervisor and host kernel manage allocating physical RAM pages, reclaiming, sharing, or swapping pages according to configuration and resource pressure.

**Overcommit (oversubscription)** occurs when the total virtual resources allocated or committed to virtual machines exceed available physical resources. For CPU, multiple vCPUs can share runtime on fewer host logical CPUs. For RAM, total configured guest memory may exceed physical RAM dedicated to VMs; the system relies on actual working sets, on-demand allocation, ballooning, page sharing, reclamation, or swap to manage the gap.

Overcommit boosts hardware utilization when VMs do not consume resources simultaneously. However, an overcommit ratio does not prove a system is safe. If multiple guests hit peak CPU concurrently or their RAM working sets grow together, vCPUs must wait for the scheduler, guests can experience memory pressure, and the host may swap or hit OOM. This lesson distinguishes configured resources, guaranteed resources, and actively used resources; explains how hypervisors schedule CPUs, map memory, and handle overcommit; and shows how to observe contention indicators.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish vCPUs, host pCPUs/logical CPUs, physical cores, and hardware threads.
2. Explain how a hypervisor schedules vCPUs onto host CPUs and why a vCPU is not a dedicated physical core.
3. Calculate and interpret vCPU/pCPU ratios with a clearly defined denominator.
4. Conceptually distinguish CPU reservation, limit/cap, and shares/weight.
5. Describe guest virtual addresses, guest physical addresses, and host physical addresses.
6. Explain nested paging such as EPT/NPT and the role of the TLB in address translation.
7. Distinguish configured guest memory, host allocated memory, resident memory, and working set.
8. Explain ballooning, page sharing/KSM, reclaim, host swap, and guest swap.
9. Calculate memory overcommit ratios and identify risks when working sets peak concurrently.
10. Distinguish hypervisor resource overcommit from Linux kernel memory commit accounting.
11. Explain the impact of NUMA, vCPU pinning, and huge pages.
12. Use Linux/KVM/libvirt tools to observe CPU, memory, and contention signs.
13. Build a capacity planning workflow and troubleshoot slow or OOM VMs.

## 1. Virtual Resources and Physical Resources

### 1.1. The Guest Sees Virtual Resources

A virtual machine (VM) runs a guest operating system (guest OS). The guest OS sees a set of resources presented by the hypervisor:

- One or more virtual CPUs (vCPUs).
- An amount of guest RAM.
- Virtual storage devices.
- Virtual network cards.
- Virtual controllers and other devices.

The guest OS schedules its processes and threads onto vCPUs as if they were a computer's CPUs. It manages guest memory as if it owned dedicated physical RAM. Underneath, however, the hypervisor must map and share host resources among multiple VMs.

~~~text
Application inside VM
       │
       ▼
Guest OS scheduler / memory manager
       │
       ▼
vCPU + guest physical memory
       │
       ▼
Hypervisor / host kernel
       │
       ├── schedule vCPUs onto host CPUs
       └── map guest pages into host RAM
       │
       ▼
Physical CPU and RAM
~~~

### 1.2. Configured Resources, Reservations, Limits, and Usage

Separate these concepts:

- **Configured/provisioned:** amount of CPU/RAM declared for the VM.
- **Reservation/guarantee:** host resources guaranteed or reserved under hypervisor mechanisms.
- **Limit/cap:** maximum amount the VM is permitted to use.
- **Shares/weight:** relative priority weight when multiple VMs compete for resources.
- **Current usage/resident:** host resources actively consumed at measurement time.
- **Working set:** portion of memory or dataset actively accessed by the workload over a time window.

Exact names and detailed semantics vary across VMware, Hyper-V, KVM/libvirt, and cloud platforms. Consult the specific hypervisor documentation before interpreting configuration fields.

### 1.3. Why Can Overcommit Be Useful?

Many VMs often have asynchronous workloads:

- Development machines may sit idle outside working hours.
- Reporting servers may use CPU heavily only during certain time windows.
- Web services experience seasonal or bursty traffic.
- Some guests allocate large RAM regions without touching all of them.

If every VM had all configured resources reserved upfront, hosts would leave CPU and RAM idle while guests sit quiet. Overcommit lets operators plan based on probability and actual load patterns.

In exchange, the system accepts the risk that multiple VMs might demand resources simultaneously. Capacity planning must account for peak workloads, service criticality, and redundancy margins—not nominal totals alone.

## 2. Virtual CPUs and vCPU Scheduling

### 2.1. What Is a vCPU?

A **vCPU (virtual CPU)** is a CPU seen by the guest OS. In some hypervisors, each vCPU is implemented as a host thread or execution context; the hypervisor coordinates with the host scheduler to run that thread on a physical logical CPU.

When a vCPU is running, the guest executes instructions normally. When the scheduler does not grant the vCPU CPU time, the VM makes no progress on that vCPU even if runnable guest threads are waiting.

A vCPU does not mean a dedicated physical core. An 8-vCPU VM can be scheduled across different host CPUs over time unless pinning or specific placement policies apply.

### 2.2. pCPU, Cores, and Hardware Threads

When stating a vCPU/pCPU ratio, define pCPU clearly:

- **Physical core:** physical execution core inside a CPU package.
- **Hardware thread/logical CPU:** an execution context seen by the host OS; SMT/Hyper-Threading can expose multiple logical CPUs per core.
- **Host CPU/pCPU in hypervisor tools:** usually a logical CPU onto which vCPU threads can be scheduled, though terminology varies by platform.

One core with two hardware threads does not double processing capacity. Both threads share several execution units and core caches. Therefore, a ratio of 2 vCPUs per logical CPU differs from 2 vCPUs per physical core; always state the denominator when comparing.

### 2.3. vCPU Scheduler

The hypervisor/host scheduler distributes CPU time across vCPU threads. Conceptually, a vCPU can be in these states:

- Running: currently executing on a host CPU.
- Runnable/ready: able to run, waiting for CPU time.
- Blocked: waiting for I/O, timers, locks, or other events.
- Halted/idle: the guest has no work to execute on that vCPU.

If more vCPUs are runnable than host CPUs available concurrently, some vCPUs must wait. The scheduler alternates running them according to fairness, weights, quotas, affinity, and priority policies.

~~~text
VM A: vCPU0 ─┐
VM A: vCPU1 ─┤
VM B: vCPU0 ─┼──> Host scheduler ──> Logical CPUs 0..N
VM B: vCPU1 ─┤
VM C: vCPU0 ─┘

Multiple runnable vCPUs may have to share host CPU time.
~~~

### 2.4. CPU Overcommit Ratio

A simple calculation:

\[
\text{CPU overcommit ratio}
=
\frac{\text{Total allocated vCPUs}}
{\text{Number of host CPUs chosen as denominator}}
\]

For example, a host has 32 logical CPUs usable by VMs and allocates 64 vCPUs in total:

\[
64 / 32 = 2:1
\]

This ratio states that on average two vCPUs are allocated per host logical CPU. It does not tell you whether those two vCPUs are busy at the same time, nor does it account for SMT scaling, CPU frequency, NUMA, or workload characteristics.

A host at 2:1 with mostly idle VMs may run smoothly. A host at 1:1 where all workloads constantly contend for caches, memory bandwidth, or I/O can still run slowly.

### 2.5. CPU Bursts and Concurrent Load

Overcommit works best when workloads are bursty and do not peak together. For instance, VM A uses heavy CPU in the morning, VM B at night. If peaks do not overlap, the host shares CPU effectively.

Risk increases when:

- Multiple VMs run batch jobs or builds simultaneously.
- Multiple guests have sustained CPU load.
- A VM has too many vCPUs relative to host core count.
- The host also runs storage, networking, and monitoring workloads.
- Interrupts, emulator threads, and I/O threads also require CPU.
- A workload causes heavy lock contention or cache/memory bandwidth pressure.

CPU overcommit can increase latency even when overall CPU utilization looks below 100%, because some vCPU threads may be delayed by affinity, quotas, NUMA, or local contention.

## 3. CPU Ready, Steal Time, and Contention Indicators

### 3.1. CPU Ready Time

On some platforms, **CPU ready time** measures how long a vCPU is ready to run but has not been scheduled onto a host CPU. Exact metrics and naming depend on the hypervisor.

Sustained rising ready time indicates the VM wants to run but is waiting on the scheduler. This is a stronger signal than looking at the vCPU/pCPU ratio alone.

### 3.2. Steal Time in Linux Guests

Linux guests can report **steal time**: time a vCPU could have run, yet the hypervisor assigned the host CPU to other work. In `top`, the `%st` field can reflect stolen CPU time on supported systems.

Low steal time does not prove a VM is unconstrained at every layer; reporting depends on hypervisor and guest. Combine latency, run queue, CPU utilization, and host metrics.

### 3.3. Distinguishing Guest CPU Usage from Host CPU Contention

A guest may report low CPU usage because its vCPUs are not getting enough runtime to execute. Looking only at `%CPU` inside the guest can mislead you into thinking the application needs no CPU.

Compare:

- Guest CPU utilization.
- Guest run queue and load.
- Guest steal time.
- Host CPU utilization per CPU.
- CPU time and run queue of vCPU threads.
- Ready/wait metrics reported by the hypervisor.
- CPU quotas/cgroups and affinity.

### 3.4. Signs of Excessive CPU Overcommit

- p95/p99 latency spikes when multiple VMs run concurrently.
- Guest steal time or CPU ready time rises.
- Run queues inside guests grow long.
- Host logical CPUs show uneven load, with some CPUs saturated due to pinning.
- Higher context switches and scheduler wait.
- Batch jobs run longer despite large configured vCPU counts.

Do not automatically add more vCPUs when a VM is slow. Extra vCPUs can add runnable threads and worsen scheduler contention, especially if the workload does not parallelize well.

## 4. CPU Reservation, Limit, Shares, and Pinning

### 4.1. Reservation/Guarantee

A CPU reservation in a hypervisor typically expresses a minimum resource guarantee for a VM under contention, as defined by the platform. Reservations protect critical workloads, but reduce CPU flexibly allocatable to other VMs.

### 4.2. Limit/Cap

A CPU limit caps the maximum CPU a VM may consume. A VM may still have runnable vCPUs yet be throttled because it hit its cap. The guest may experience CPU starvation even while the host has idle CPUs, depending on configuration.

### 4.3. Shares/Weight

Shares or weights specify relative priority when multiple VMs contend for CPU. Higher weight can earn more time under contention, though it does not guarantee a fixed GHz amount.

### 4.4. vCPU Pinning

Pinning binds vCPUs or vCPU threads to a set of host CPUs. It can reduce cross-CPU migration, improve locality, and make performance more predictable for suitable workloads.

However, rigid pinning can:

- Overload some host CPUs while others sit idle.
- Reduce the scheduler's ability to balance load.
- Create conflicts between VMs and host services/interrupts.
- Hurt locality if pinned vCPUs and memory reside on different NUMA nodes.

Pinning should be based on measurements, CPU topology, SMT, NUMA, and latency needs. Do not pin every vCPU mechanically.

### 4.5. Example KVM/libvirt Configuration

An illustrative XML snippet:

~~~xml
<vcpu placement='static'>4</vcpu>
<cputune>
  <vcpupin vcpu='0' cpuset='2'/>
  <vcpupin vcpu='1' cpuset='3'/>
  <vcpupin vcpu='2' cpuset='4'/>
  <vcpupin vcpu='3' cpuset='5'/>
</cputune>
~~~

This example pins four vCPUs to host logical CPUs 2, 3, 4, and 5. Valid CPU numbers and NUMA/SMT mappings must be checked on the host. Real configurations may need to reserve CPUs for emulator threads, I/O threads, and kernel tasks.

## 5. Memory in Virtual Machines: Three Address Layers

### 5.1. Guest Virtual Address

Applications in the guest use virtual addresses. The guest OS manages process page tables and translates guest virtual addresses to guest physical addresses.

### 5.2. Guest Physical Address

The guest OS sees its own physical address space called the guest physical address (GPA). The guest treats this as machine physical RAM, yet the hypervisor must map GPA to host physical RAM.

### 5.3. Host Physical Address

The host physical address (HPA) identifies the physical RAM page frame on the server. Hypervisor and hardware coordinate to translate addresses across layers.

~~~text
Application in guest
       │
       ▼
Guest Virtual Address (GVA)
       │ guest page table
       ▼
Guest Physical Address (GPA)
       │ second-level translation
       │ EPT (Intel) / NPT (AMD)
       ▼
Host Physical Address (HPA)
       │
       ▼
Host physical RAM
~~~

This is the common conceptual model with nested paging. Page walk details, TLBs, and permissions depend on CPU and hypervisor.

### 5.4. EPT/NPT and Nested Paging

Intel Extended Page Tables (EPT) and AMD Nested Page Tables (NPT), also known as second-level address translation, enable hardware-assisted GPA-to-HPA translation. The guest still manages its own process page tables; hardware combines both translation layers on memory accesses.

The TLB can cache combined translation results to reduce overhead. On a TLB miss, a page walk may take more steps than address translation in a non-virtualized OS. Modern CPUs optimize these operations with TLBs and page-walk caches.

### 5.5. Why Does Two-Level Translation Matter?

Memory virtualization must ensure a guest cannot arbitrarily access RAM belonging to another VM or the host. The hypervisor controls GPA → HPA mappings and permissions. The guest OS manages mappings only within the space granted by the hypervisor.

When a page fault occurs in the guest, the guest OS handles it if it is a guest-level mapping fault. If the issue involves GPA → HPA mappings or host resources, the hypervisor/host may handle it. Guest software does not necessarily see all host-level causes.

## 6. Configured Memory vs. Actual Memory

### 6.1. Configured Memory

When a VM is configured with 16 GiB of RAM, the guest OS typically sees the corresponding amount of guest physical memory. However, this figure alone does not mean the host dedicated 16 GiB of physical RAM solely to that VM.

Depending on the hypervisor and settings, the host may allocate backing pages on demand, set reservations, use huge pages, deduplicate identical pages, or support ballooning.

### 6.2. VM Resident Memory

Resident memory is the amount of host RAM currently backing the VM's pages according to hypervisor/kernel accounting. It can differ from configured guest memory.

Reasons include:

- The guest has not touched all configured RAM.
- Some pages are not yet physically backed due to demand allocation.
- Zero pages or identical pages may be shared if supported.
- The balloon driver returned some pages to the host.
- The host may have swapped some pages of the QEMU/VM process.
- Memory reservations or hugepage backing may hold more RAM than the current working set.

Check the hypervisor's metric definitions: resident, consumed, committed, active, and guest-used can measure different concepts.

### 6.3. Working Set

The **working set** is the portion of memory a workload actively accesses over a time window. A guest may be configured with 16 GiB, yet the application only actively touches 5 GiB. If multiple VMs have small working sets that do not peak simultaneously, the host can overcommit based on load statistics.

However, working sets can spike suddenly during backups, cache warm-ups, batch jobs, deployments, or large queries. Capacity planning must examine peaks and concurrency, not averages alone.

### 6.4. Memory Reservation and Guarantee

Some hypervisors support memory reservations or guarantees. Reserved RAM is typically guaranteed per platform policy and cannot be freely assigned to other VMs.

Reservations help critical workloads run stably under host pressure. In return, reservations reduce achievable overcommit. Distinguish reservations from configured maximums and current resident usage.

## 7. Memory Overcommit

### 7.1. Definition and Ratio

Memory overcommit occurs when total virtual RAM allocated or committed to VMs exceeds physical RAM available to dedicate to those VMs.

A simple calculation:

\[
\text{Memory overcommit ratio}
=
\frac{\text{Total configured/committed VM RAM}}
{\text{Physical RAM available to VMs after reserves}}
\]

The denominator must be clearly defined: it may be total host RAM, RAM remaining after hypervisor/host reserve, or the allocatable RAM pool. Do not compare ratios computed with different denominators.

### 7.2. Overcommit Calculation Example

Suppose a host has 128 GiB of RAM:

- 12 GiB reserved for host OS, hypervisor, and background services.
- 16 GiB kept as safety headroom.
- 100 GiB remaining as the allocatable pool for VMs.

Total configured RAM across VMs is 160 GiB:

\[
160 / 100 = 1.6:1
\]

A 1.6:1 ratio indicates guest configuration exceeds the available physical pool by 60%. If concurrent working sets total only 70 GiB, the host can run smoothly. If multiple VMs expand working sets to 115 GiB together, the host must reclaim, balloon, swap, or refuse allocations; latency can jump and OOM can occur.

### 7.3. Why Is Memory Overcommit Riskier Than CPU Overcommit?

CPU can be time-shared: a vCPU waits briefly and then continues. This increases latency and lowers throughput, yet compute capacity can be distributed across time.

RAM for an active working set needs to stay resident for fast access. If RAM runs short, the system must reclaim caches, push pages to swap, or reload data. If workloads repeatedly access reclaimed pages, the system can thrash: time is spent on reclaim and I/O instead of useful work.

Therefore, memory overcommit requires careful headroom and peak forecasting. Do not treat CPU and RAM ratios as carrying equal risk.

### 7.4. Mechanisms Supporting Memory Overcommit

Depending on the hypervisor, the system may use:

- Demand allocation: backing pages only when touched.
- Ballooning: asking the guest to return unneeded pages.
- Page sharing/deduplication: sharing identical pages.
- Memory compression: compressing some pages to reduce physical RAM usage.
- Host swapping: moving VM backing pages out to storage.
- Reclaiming host page cache or reclaimable regions.
- Memory hotplug/hot-unplug in supported configurations.

These mechanisms are not free. They can increase CPU usage, latency, and I/O, or cause memory starvation inside the guest.

## 8. Ballooning and virtio-balloon

### 8.1. How Does the Balloon Driver Work?

Ballooning is a cooperative mechanism between the hypervisor and guest OS. The guest has a balloon driver. When the hypervisor wants to reclaim host RAM, it asks the driver to inflate the balloon. The driver allocates and pins pages inside the guest, then reports those pages so the hypervisor can reclaim the corresponding host backing pages.

~~~text
Before ballooning:
Host RAM ── backing ──> Guest RAM 16 GiB
                         ├── working set
                         └── guest free pages

Hypervisor requests reclaim:
Guest balloon driver claims part of guest free pages
       │
       ▼
Guest sees less available RAM
       │
       ▼
Hypervisor can reclaim corresponding backing pages
~~~

"Inflate" refers to growing the balloon and claiming guest pages; "deflate" releases balloon pages so the guest can use them again. Exact controls depend on the driver and hypervisor.

### 8.2. What Does Ballooning Help With?

- The host can reclaim guest pages not actively in use.
- Reduces the need for the host to swap the entire VM process.
- Enables dynamic adjustment of host backing RAM based on demand.
- The guest OS decides whether to reclaim caches or swap according to its own policies.

Ballooning is often more effective than the host blindly swapping guest pages without guest-internal knowledge, because the guest OS understands its page cache, anonymous memory, and application working sets.

### 8.3. Ballooning Can Slow Down the Guest

If the guest still has ample free memory, the balloon can absorb those pages with minimal impact. If the guest is already short on RAM, ballooning forces the guest to reclaim caches or swap anonymous pages. When the guest subsequently needs those pages, page faults and I/O increase.

Signs may include:

- Guest `MemAvailable` drops.
- Guest swap-in/swap-out rises.
- Major page faults increase.
- Applications inside the guest experience higher latency.
- Balloon target grows concurrently with workload peaks.

Ballooning does not create extra physical RAM; it redistributes pressure between guest and host.

### 8.4. Virtio-balloon in KVM

With KVM/QEMU, `virtio-balloon` is the virtual device and guest driver exchanging information with the hypervisor. An illustrative libvirt XML snippet:

~~~xml
<devices>
  <memballoon model='virtio'/>
</devices>
~~~

The driver must be installed and active inside the guest. If the guest lacks a compatible driver or ballooning is disabled, the hypervisor cannot use this mechanism as intended.

### 8.5. Ballooning vs. Memory Hotplug

Ballooning alters the number of guest pages held by the balloon driver while the virtual RAM device and guest topology remain unchanged. Memory hotplug/hot-unplug changes the RAM configuration seen by the guest OS via hotplug mechanisms. Both techniques can complement each other, but are not synonymous.

## 9. Page Sharing, KSM, and Huge Pages

### 9.1. Page Sharing

If multiple VMs contain RAM pages with identical contents, some hypervisors can share one physical copy instead of keeping multiple copies. When a guest writes to a shared page, the system can use copy-on-write to create a private copy.

Page sharing can save RAM across VMs running identical operating systems or data. However, scanning and comparing pages incurs CPU overhead; when guests write, copy-on-write can add latency.

### 9.2. KSM on Linux

Linux Kernel Samepage Merging (KSM) can scan eligible anonymous pages (marked mergeable) with identical content and merge them into a single shared page using copy-on-write. KSM is typically enabled via kernel configuration and tuned through parameters under `/sys/kernel/mm/ksm`; not every anonymous page is automatically scanned and merged.

Fields observable while KSM is active:

~~~sh
cat /sys/kernel/mm/ksm/pages_shared
cat /sys/kernel/mm/ksm/pages_sharing
cat /sys/kernel/mm/ksm/pages_unshared
~~~

KSM does not guarantee every identical page merges immediately. It carries scanning overhead and benefits depend on the workload. Some deployments restrict or disable KSM due to side-channel security concerns, latency, or CPU cost.

### 9.3. Huge Pages

Huge pages use page sizes larger than the standard base page size. They can reduce page-table entry counts and TLB pressure, benefiting VMs with large working sets or memory-intensive workloads.

Trade-offs:

- Requires suitable RAM regions and alignment.
- Can be hard to allocate if RAM is fragmented.
- Reduces flexibility of reclaim/overcommit in some configurations.
- Memory reservations or pinned huge pages can lock RAM statically.
- Requires considering NUMA placement.

Huge pages do not automatically speed up every workload. Measure TLB misses, page faults, memory latency, and allocation availability before enabling them.

## 10. Host Swap vs. Guest Swap

### 10.1. Guest Swap

The guest OS can use its own swap device/file to push guest anonymous pages out of guest RAM. The guest manages page selection based on its knowledge of processes and working sets.

### 10.2. Host Swap

The host OS can swap pages of the QEMU process or VM memory backing out to storage. This can make the guest think its RAM remains resident, yet every time the guest accesses a host-swapped page, the host must read it back in.

### 10.3. Double Paging

If guest swap and host swap occur together, the access path becomes complex:

~~~text
Guest application accesses page
       │
       ▼
Guest page table / guest swap
       │
       ▼
Host backing page
       │
       ├── resident: continue access
       │
       └── host-swapped: must read back from storage
~~~

The guest may have to read from its virtual disk to fetch a guest-swapped page; the host may also need to read VM backing pages before the guest proceeds. This combination can create massive I/O and latency.

### 10.4. Avoid Using Host Swap as Primary Capacity Planning

Host swap can help a system survive brief spikes, yet heavy swapping of VM RAM pages typically makes latency unpredictable. For latency-sensitive workloads, maintain memory headroom, appropriate reservations, and monitor ballooning/reclaim before the host enters a swap storm.

Not every hypervisor treats host swap alike; some platforms discourage or disallow certain swapping setups. Follow platform operational guidance.

## 11. NUMA, vNUMA, and Locality

### 11.1. NUMA on the Host

Multi-socket servers usually have a **NUMA (Non-Uniform Memory Access)** architecture. Each node has local CPUs and local RAM. Accessing local RAM typically has lower latency and better bandwidth than accessing remote RAM across interconnects.

### 11.2. vNUMA in the Guest

The hypervisor can expose a vNUMA topology to the guest so the guest OS schedules CPUs and allocates memory per node. If the guest topology mismatches host placement, the guest may make suboptimal CPU and memory choices.

### 11.3. vCPU Pinning and Memory Placement

When vCPUs are pinned to one NUMA node while backing memory sits on another node, accesses cross the NUMA interconnect. This increases latency and lowers bandwidth.

Evaluate together:

- CPU topology and SMT.
- vCPUs per vNUMA node.
- Memory backing per host NUMA node.
- CPU pinning and emulator/I/O threads.
- Workload memory access patterns.

### 11.4. NUMA Imbalance

A VM can run slowly even when the host has plenty of total RAM if its local node is out of RAM while another node has plenty. Aggregate overcommit ratios do not fully reflect local allocation capability. Monitor per-node memory and placement.

## 12. Separating CPU and Memory Overcommit in Capacity Planning

### 12.1. CPU Planning

When sizing the CPU pool:

1. Determine the number of host logical CPUs genuinely dedicated to VMs.
2. Reserve CPU for host kernel, storage/network IRQs, emulators, and management.
3. Account for workload peaks and concurrency.
4. Size vCPU counts according to each VM's actual parallelism needs.
5. Configure reservations/weights/limits for critical workloads.
6. Monitor ready/steal time and tail latency.

Do not just sum vCPUs and divide by cores. A 16-vCPU VM whose application has only two CPU-bound threads may not need 16 vCPUs; a highly concurrent VM needs more.

### 12.2. Memory Planning

A simple model:

\[
\text{VM memory pool}
=
\text{Host RAM}
-
\text{Host reserve}
-
\text{Safety headroom}
\]

Then compare:

\[
\text{Peak concurrent working set}
\leq
\text{VM memory pool}
\]

This is a conceptual capacity planning model and does not detail hypervisor overhead, metadata, huge pages, device memory, kernel memory, or platform reservations. Add headroom based on workload type and practical reclaim behavior.

### 12.3. Do Not Use Averages as the Sole Limit

If 20 VMs average 2 GiB each yet can peak concurrently at 8 GiB, capacity based on the 2 GiB average underestimates risk.

Inspect distributions over time, concurrent peaks, workload correlation, and failure scenarios. A synchronized batch job after backups can cause many VMs to expand their working sets simultaneously.

### 12.4. Combined CPU and RAM Example

A host has 32 logical CPUs and 128 GiB of RAM. The VM pool uses 28 logical CPUs after reserving CPUs for the host; the allocatable RAM pool is 100 GiB after subtracting reserves and headroom.

- Total vCPUs allocated to VMs: 56 → 2:1 ratio against 28 logical CPUs.
- Total configured RAM: 150 GiB → 1.5:1 ratio against the 100 GiB pool.
- Concurrent peak CPU: 20 CPU-bound vCPUs running → within nominal compute capacity, though memory bandwidth and contention still need checking.
- Peak concurrent RAM working set: 115 GiB → exceeds the 100 GiB pool by 15 GiB, requiring reclaim/balloon/swap or load reduction.

The two ratios are not interchangeable. CPU can time-share; memory pressure triggers expensive reclaim and I/O.

## 13. Observing CPU and Memory on KVM/Linux

### 13.1. Viewing Host Topology

~~~sh
lscpu
numactl --hardware
~~~

`lscpu` shows sockets, cores, threads, and logical CPUs as reported by the system. `numactl --hardware` shows NUMA nodes and memory per node if installed.

### 13.2. Observing Host CPU

~~~sh
mpstat -P ALL 1
vmstat 1
top
~~~

Indicators:

- Sustained high CPU utilization.
- Growing host run queue.
- Specific CPUs saturated due to pinning.
- Increasing guest steal time.
- Application latency rising whenever multiple VMs run concurrently.

`mpstat` and `vmstat` observe the host, yet do not replace hypervisor-specific metrics.

### 13.3. Observing the Guest

Inside a Linux guest:

~~~sh
top
mpstat 1
vmstat 1
cat /proc/stat
~~~

Check CPU usage, run queue, steal time if reported, swap activity, and page faults. In `top`, the `st` column reflects steal time on supported platforms.

### 13.4. Observing libvirt

Common commands:

~~~sh
virsh domstats vm-name --vcpu --balloon --cpu-total
virsh dommemstat vm-name
virsh vcpupin vm-name
virsh vcpuinfo vm-name
~~~

Available fields and support depend on libvirt version, QEMU, drivers, and guest balloon drivers. `dommemstat` may omit or not update certain fields if the guest agent or balloon driver is unsupported.

### 13.5. Observing the QEMU Process

Find the QEMU PID and inspect threads:

~~~sh
ps -eLo pid,tid,psr,pcpu,comm | grep qemu
pidstat -t -p 1234 1
cat /proc/1234/status
cat /proc/1234/smaps_rollup
~~~

Replace `1234` with the actual PID. Each vCPU thread may show different CPU usage. `smaps_rollup` shows RSS/PSS of the QEMU process, though process metrics alone do not replace guest memory metrics or cgroup accounting.

### 13.6. Observing Host Memory Pressure

~~~sh
free -h
cat /proc/meminfo
vmstat 1
journalctl -k
~~~

Monitor `MemAvailable`, `SwapFree`, swap-in/swap-out, page faults, dirty/writeback, and OOM logs. If host `MemAvailable` is low and swap activity rises, check whether a VM's working set spiked abnormally or ballooning is ineffective.

### 13.7. QEMU Cgroups

On hosts using cgroup v2, QEMU may run inside a resource-managing cgroup. Files such as `memory.current`, `memory.max`, `memory.events`, `cpu.stat`, and `cpu.max` show usage, limits, OOM events, and throttling.

Actual paths depend on systemd/libvirt and configuration. Determine the PID's cgroup via `/proc/PID/cgroup` before reading those files. Do not assume every QEMU process sits directly under `/sys/fs/cgroup` root.

## 14. Linux Memory Commit Accounting Is Not the Same as VM Overcommit

### 14.1. Two Concepts Sharing a Name at Different Layers

Linux has a **memory overcommit accounting** mechanism deciding whether to accept certain virtual memory allocation/commit requests. This is a host kernel mechanism for processes, distinct from a hypervisor configuring total guest RAM larger than physical RAM.

On Linux, inspect:

~~~sh
cat /proc/sys/vm/overcommit_memory
cat /proc/meminfo | grep -E 'CommitLimit|Committed_AS'
~~~

### 14.2. overcommit_memory

Common values:

- `0`: heuristic overcommit; the kernel estimates whether to accept the request.
- `1`: always allow overcommit under this policy.
- `2`: strict accounting; commit limits are controlled by `CommitLimit`.

Exact formulas and exceptions depend on kernel, swap, and configuration. This is not a direct measurement of resident physical RAM.

### 14.3. CommitLimit and Committed_AS

- **CommitLimit:** commit ceiling calculated by the kernel per policy and configuration.
- **Committed_AS:** total memory accounted as committed by the kernel.

`Committed_AS` does not equal RSS or working set. Committed virtual memory regions may remain untouched and non-resident in RAM.

Specifically, do not substitute `CommitLimit`/`Committed_AS` for hypervisor memory overcommit metrics. They describe QEMU/host process allocation behavior rather than complete VM backing and reservations.

## 15. Troubleshooting Slow or OOM VMs

### 15.1. Distinguishing Guest OOM, Host OOM, and Cgroup OOM

- **Guest OOM:** the guest OS ran out of memory within the guest RAM it sees.
- **Host OOM:** the host kernel could not satisfy machine-wide memory demand and may select processes to kill.
- **Cgroup OOM:** a process group or VM was capped by `memory.max` and hit the cgroup limit.

A VM can hit guest OOM even when the host has free RAM, or QEMU can be killed by host/cgroup OOM even when the guest does not appear to have exhausted RAM from its own perspective.

### 15.2. CPU Contention Investigation Workflow

1. Check latency and when the slowdown began.
2. Inspect guest CPU usage, run queue, and steal time.
3. Inspect host CPU utilization per logical CPU.
4. Check hypervisor CPU ready/ready wait metrics if available.
5. Check vCPU counts, pinning, shares/weights, and CPU limits.
6. Inspect emulator/I/O threads and host workloads.
7. Evaluate whether the vCPU count exceeds the application's useful parallelism.
8. Try reducing contention or adjusting placement, then re-measure.

### 15.3. Memory Pressure Investigation Workflow

1. Determine whether the failure occurred in the guest, host, or cgroup.
2. Check `MemAvailable` and swap activity in the corresponding scope.
3. Check the guest working set and whether the application grew heap/caches/queues.
4. Check balloon target and hypervisor memory statistics.
5. Inspect host swap, reclaim, and OOM logs.
6. Check cgroup `memory.current`/`max`/`events` if applicable.
7. Check NUMA placement, huge pages, and reservations.
8. Reduce overcommit, add headroom, or throttle workloads if needed.
9. Re-run peak workload and monitor latency, page faults, swap, and OOM events.

### 15.4. Avoid Blindly Treating Symptoms by Adding vCPUs or RAM

Adding vCPUs can worsen scheduler contention or fail to help if the application does not parallelize. Adding configured guest RAM may not help if the host lacks backing memory or a cgroup caps QEMU. Before changing settings, pinpoint the bottleneck layer and ensure physical host resources exist.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| 8 vCPUs means 8 dedicated cores | vCPUs are mapped by the scheduler onto host CPUs; only pinning/reservations create platform-specific guarantees |
| 2:1 CPU overcommit is always safe | Depends on concurrent workload, ready time, latency, topology, and CPU pool |
| 2 hardware threads equal 2 physical cores | SMT shares one core's resources and does not double capacity |
| Guest configured with 16 GiB means host reserved 16 GiB | Configured memory, reservation, and resident backing are distinct concepts |
| Ballooning creates extra RAM | Ballooning returns or redistributes backing pages; it does not create physical RAM |
| Host has free RAM so guest cannot OOM | The guest can run out of RAM within its own limit; cgroups can also hit `memory.max` |
| Swap used always means an incident | Check active swap-in/out and latency, not total swap space used alone |
| Memory overcommit 1.5:1 means every VM uses 1.5× RAM | This is the ratio of configured/committed total to the pool; it does not describe working set |
| KSM always saves RAM for free | KSM incurs CPU overhead, COW costs, and security considerations |
| Huge pages are always faster | Benefits depend on TLB, locality, allocation, and reclaim flexibility |
| `Committed_AS` is used RAM | It is host kernel commit accounting, not RSS/resident memory |
| Adding vCPUs always makes a VM faster | Workloads may not parallelize; more vCPUs can increase contention |

## 17. Self-Check Exercises

### Exercise 1: CPU Overcommit Ratio

A host has 24 logical CPUs dedicated to VMs and has allocated 48 vCPUs. What is the CPU overcommit ratio using this denominator?

**Hint:** 48 / 24 = 2:1. Explicitly note that 24 refers to logical CPUs; do not call them 24 physical cores.

### Exercise 2: vCPU and Cores

A VM has 8 vCPUs. Can we conclude the VM can run 8 CPU-bound threads concurrently on 8 physical cores?

**Hint:** No. Check host CPU count, scheduler, pinning, reservations, SMT, and contention.

### Exercise 3: CPU Ready and Steal

A guest shows 35% CPU usage, yet steal time is high and the application is slow. What is a plausible hypothesis?

**Hint:** vCPUs want to run but are delayed by the host scheduler; low guest CPU usage does not prove the host has spare CPU for the VM.

### Exercise 4: Memory Overcommit Ratio

A host has a 96 GiB RAM pool for VMs after reserves. Total configured guest RAM is 144 GiB. What is the overcommit ratio?

**Hint:** 144 / 96 = 1.5:1.

### Exercise 5: Peak Working Set

Total configured guest RAM is 144 GiB, while peak concurrent working set is 70 GiB on a 96 GiB pool. Does that prove the system is safe in all cases?

**Hint:** No. Account for host/hypervisor headroom, overhead, workload bursts, peak correlation, and reservations; however, measured working set is currently below the pool.

### Exercise 6: Ballooning

The hypervisor increases the balloon target while the guest is already short on RAM. What can happen?

**Hint:** The guest must reclaim caches or swap; page faults and I/O can rise, slowing applications.

### Exercise 7: Double Paging

Why can guest swap and host swap happening simultaneously cause very high latency?

**Hint:** A single access may require reading a page from the guest virtual disk and/or reading QEMU backing pages back from host storage.

### Exercise 8: KSM

Three VMs share several identical anonymous pages. KSM merges these pages into one shared copy. What happens when one VM writes to that page?

**Hint:** Copy-on-write creates a private copy for the writing VM; this can increase RAM usage and incur CPU/latency overhead.

### Exercise 9: NUMA Placement

A VM's vCPUs are pinned to NUMA node 0 while most backing RAM sits on node 1. What problem can arise?

**Hint:** Remote memory accesses cross the interconnect, raising latency and lowering bandwidth; consider vNUMA and memory placement.

### Exercise 10: Distinguishing Commit Accounting

`Committed_AS` on the host rises sharply. Can we conclude VM resident RAM grew by the same amount?

**Hint:** No. `Committed_AS` is kernel commit accounting; it does not equal RSS or VM resident backing.

## 18. Core Terminology

| Term | Meaning |
|---|---|
| **VM** | Virtual machine running a guest OS on a hypervisor |
| **vCPU** | Virtual CPU seen by the guest OS |
| **pCPU / logical CPU** | Host logical CPU usable by the scheduler |
| **Physical core** | Physical execution core in a CPU |
| **Hardware thread / SMT** | Logical execution context sharing core resources |
| **CPU overcommit** | Allocating total vCPUs exceeding the chosen host CPU denominator |
| **CPU ready time** | Time a vCPU is runnable yet waiting for host CPU allocation |
| **Steal time** | Time a guest vCPU loses execution opportunity to the hypervisor |
| **Reservation** | Guaranteed/reserved resources per hypervisor policy |
| **Limit/cap** | Maximum permitted usage |
| **Shares/weight** | Relative weight during resource contention |
| **CPU pinning** | Binding vCPU threads to specific host CPU(s) |
| **GVA** | Process virtual address inside the guest |
| **GPA** | Physical address seen by the guest OS |
| **HPA** | Host physical RAM address |
| **EPT/NPT** | Second-level address translation supporting memory virtualization |
| **Nested paging** | Address translation through guest page tables and second-level mappings |
| **Memory overcommit** | Configured/committed guest RAM exceeding the available physical RAM pool |
| **Working set** | Portion of memory actively accessed by a workload |
| **Ballooning** | Mechanism where a guest driver returns backing pages to the host |
| **Virtio-balloon** | Balloon device/driver in KVM/QEMU systems |
| **Page sharing / KSM** | Sharing pages with identical contents |
| **Copy-on-write** | Creating a private copy when a side writes to a shared page |
| **Huge pages** | Memory pages larger than the base page size |
| **NUMA / vNUMA** | Non-uniform memory access architecture / NUMA topology exposed to the guest |
| **Host swap** | Swapping host or VM process pages out to storage |
| **Guest swap** | Swap managed by the guest OS inside the VM |
| **Memory pressure** | Memory demand pressure triggering reclaim, swap, or OOM |
| **Committed_AS** | Memory accounted as committed by the Linux host kernel |
| **CommitLimit** | Commit ceiling per Linux kernel policy |

Virtualization allows multiple VMs to share host CPU and RAM, yet virtual resources are not dedicated physical resources. vCPUs must be granted runtime by the host scheduler; guest RAM must be mapped and backed by host RAM. Overcommit utilizes idle resources when workloads do not peak concurrently, whereas risks emerge when CPU ready time rises, working sets exceed the pool, ballooning forces guest swap, or the host reclaims/swaps heavily. **Always specify the overcommit ratio denominator, measure concurrent peaks, and keep host headroom**; for CPU monitor ready/steal and latency, and for RAM monitor working sets, `MemAvailable`, ballooning, swap, NUMA, and OOM at the exact host, guest, or cgroup layer.

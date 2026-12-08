# I/O Virtualization, Emulated Devices, Paravirtualization, and Passthrough

A virtual machine needs to use disks, network cards, storage controllers, GPUs, and many other devices just like a physical computer. The hypervisor must provide the guest with device interfaces that the operating system inside can control, while forwarding those requests to real resources on the host. How this forwarding works directly affects performance, latency, sharing capability, compatibility, security, and virtual machine mobility.

There are three common organizational models. **Device emulation** simulates a known hardware device so the guest can use familiar drivers. **Paravirtualization** provides an I/O interface designed for virtualized environments, typically via drivers such as virtio. **Device passthrough** assigns a physical device or hardware function directly to the guest, usually relying on an IOMMU to isolate DMA. These approaches can coexist within the same virtual machine: for instance, the system disk uses virtio, the console uses an emulated device, and a GPU is passed through.

In module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, this lesson connects virtualization with drivers, DMA, interrupts, PCIe buses, kernels, memory, and networking. We will trace the path of an I/O request, compare the models, examine virtio, IOMMU, VFIO, and SR-IOV, and analyze the trade-offs when operating virtual machines.

## 1. Why Is I/O Virtualization Needed?

CPU and memory can be virtualized by time-sharing execution and mapping address spaces. I/O devices have different characteristics: they hold internal state, control registers, memory-mapped regions, queues, DMA, interrupts, and sometimes depend on specific firmware or drivers. Multiple guests need to use physical devices concurrently, while each guest expects to see an independent device.

I/O virtualization provides one or more device interfaces to guests and coordinates requests to host hardware or backends. Primary goals include:

- **Compatibility:** guests can use existing drivers or standard virtualization drivers.
- **Sharing:** multiple virtual machines share one physical device while maintaining limits and isolation.
- **Isolation:** a guest must not freely read/write another guest's memory or state through devices.
- **Performance:** minimize unnecessary VM exits, data copies, context switches, and interrupt handling.
- **Manageability:** the host can allocate, limit, monitor, and reclaim I/O resources.
- **Portability:** VM state can be saved, restored, or migrated within device-supported limits.

No single model optimizes all goals simultaneously. Emulated devices maximize compatibility; paravirtualization balances performance and shareability; passthrough can achieve near-hardware performance at the cost of shareability and flexibility.

## 2. General Path of an I/O Request

An application inside the guest typically calls an OS API such as `read()`, `write()`, or `send()`. The guest kernel passes the request to a device driver. The driver interacts with the device seen by the guest; the hypervisor or backend receives the request and forwards it to the real device or host storage/network service.

```mermaid
flowchart TD
    A["Application in guest"] --> B["Guest kernel / I/O subsystem"]
    B --> C["Guest device driver"]
    C --> D["Virtual device interface"]
    D --> E["Hypervisor / VMM / backend"]
    E --> F["Host driver or I/O service"]
    F --> G["Physical device / storage / network"]
    G --> F
    F --> E
    E --> D
    D --> C
    C --> B
    B --> A
```

This is a conceptual model. With device emulation, the VMM handles device-control operations and typically forwards data through a backend. With virtio, the guest driver and backend exchange data through shared queues. With passthrough, the guest driver controls the directly assigned device; the hypervisor still has to set up access rights and isolate DMA/interrupts.

### Participating Components

- **Guest driver:** driver inside the VM seeing an emulated device, virtio device, or assigned physical device.
- **VMM (Virtual Machine Monitor):** component creating and managing VMs, such as QEMU in many KVM deployments.
- **Hypervisor:** layer coordinating virtual CPUs, memory, and devices; KVM provides virtualization infrastructure in the Linux kernel.
- **Host driver:** driver controlling the physical device on the host, except when the device is assigned directly to a guest via VFIO.
- **Backend:** host-side component handling I/O requests, such as QEMU, vhost, the kernel block layer, or storage/network services.
- **IOMMU:** hardware unit translating and restricting DMA addresses, preventing devices from arbitrarily accessing host RAM.

## 3. Device Emulation: Simulating Hardware Devices

Device emulation creates a virtual device whose behavior and interface match a well-known type of hardware. The guest can use the operating system's standard driver for that device without knowing the underlying hardware is virtual.

Common examples include:

- Virtual network card emulating a common NIC model such as Intel E1000.
- Emulated IDE, SATA/AHCI, or SCSI controllers.
- Basic VGA graphics device or virtual display controller.
- Serial ports, keyboards, mice, and certain peripheral controllers.

### Trap-and-Emulate

The guest performs operations against device registers or I/O regions. Certain privileged operations or accesses are configured to trigger a VM exit, transferring control from the guest to the hypervisor/VMM. The VMM reads virtual state, emulates the operation's effect, and returns results so the guest can continue.

For example, a guest driver writes a command to a virtual NIC's control register:

1. The guest driver writes to an MMIO region or I/O port mapped to the virtual device.
2. The CPU/hypervisor detects an operation needing VMM handling and triggers a VM exit.
3. The VMM updates the emulated device state and issues a packet transmission request to the backend.
4. The backend forwards the packet through the host networking stack or an accelerated path.
5. Upon completion, the VMM updates device state and notifies the guest via a virtual interrupt.

Not every register read/write necessarily causes a VM exit across all architectures and configurations. Hypervisors can use memory mapping, shadowing, batching, or fast paths to cut exit counts. Even so, fully emulating complex device state and behavior incurs processing cost.

### Advantages and Limitations

| Advantages | Limitations |
|---|---|
| Guests use standard drivers, easing legacy OS installation | Emulating registers and complex state consumes CPU |
| Portable across diverse host hardware | Frequent VM exits and data copies can increase latency |
| Host controls backend and easily shares devices | Virtual device capabilities may lag real hardware |
| Often favorable for snapshots and migration since VMM manages device state | Some legacy emulated devices have lower throughput than virtio or passthrough |

Device emulation is useful for compatibility and basic devices. For heavy I/O workloads, emulated devices can become a bottleneck due to per-operation or per-packet overhead.

## 4. Paravirtualization: Devices Designed for Virtual Environments

Paravirtualization (PV) provides an interface aware that the guest runs in a virtualized environment. Instead of faithfully reproducing every detail of a legacy physical device, the guest uses a driver engineered to communicate efficiently with the hypervisor or backend.

A PV driver can share memory regions, write request descriptors into queues, and send notifications that new work is ready. The backend reads descriptors, performs I/O, and updates results. This reduces register-emulation steps and generally allows batch processing.

Paravirtualization does not necessarily require modifying the entire guest OS. With widespread standards like virtio, only compatible drivers need to be installed in the guest; many modern operating systems include them out of the box.

### Virtio

Virtio is a widely used suite of virtual device interfaces in the KVM/QEMU ecosystem. Common device types:

- `virtio-blk`: block device such as a virtual disk.
- `virtio-scsi`: virtual SCSI controller capable of managing multiple devices and SCSI features.
- `virtio-net`: virtual network card.
- `virtio-rng`: virtual entropy source.
- `virtio-vsock`: socket communication between guest and host/hypervisor in supported models.
- `virtio-gpu`: virtual graphics interface in supported configurations.

Virtio defines a protocol between the frontend inside the guest and the backend on the host. Both sides may have different implementations, yet must adhere to the same specification.

## 5. Virtqueue: Queues for Requests and Results

Virtio typically uses one or more **virtqueues** to exchange buffer descriptors between guest and backend. A virtqueue can comprise descriptor, available ring, and used ring structures.

- **Descriptor table:** describes memory regions holding data, their lengths, and flags such as read/write direction or chaining to the next descriptor.
- **Available ring:** the guest places prepared descriptors here for backend processing.
- **Used ring:** the backend records completed descriptors and bytes processed per protocol.
- **Notification/kick:** the guest alerts the backend to new requests; the backend can notify back upon completion.

```mermaid
flowchart LR
    G["Guest driver"] --> D["Descriptor table"]
    D --> A["Available ring"]
    A -->|"kick / notify"| H["Host backend"]
    H --> I["Process I/O"]
    I --> U["Used ring"]
    U -->|"interrupt / notify"| G
```

General flow:

1. The guest driver prepares buffers and descriptors pointing to those buffers.
2. The driver adds descriptors to the available ring.
3. The guest notifies the backend via a kick/notification, unless notifications can be coalesced or suppressed per queue state.
4. The backend reads descriptors, validates them, and executes the I/O operation.
5. The backend writes completion entries into the used ring.
6. The backend raises a notification or interrupt to inform the guest of completion.
7. The guest driver reclaims descriptors and wakes waiting processes if needed.

Rings may reside in memory shared between guest and host under virtio rules. Sharing memory does not grant the backend arbitrary access: the VMM must configure mappings and restrict the memory ranges the backend can use.

### Reducing Overhead with Batching and Interrupt Moderation

If every request triggered a kick and an interrupt, notification overhead would be high. Virtio supports mechanisms such as batching, suppression/event indices, and conditional notifications. Multiple requests are placed into the queue before notifying; the backend processes them in batches and delivers one completion notification for multiple requests.

Batching generally boosts throughput and lowers context switches, though individual requests may wait slightly longer before being submitted or acknowledged. Consequently, configurations tuned for high throughput may differ from those tuned for low latency.

## 6. Acceleration Paths for Virtio

Virtio is a protocol; the backend can run in user space or use an accelerated kernel processing path.

### QEMU Backend

In simple setups, QEMU handles the virtual device backend. This is flexible and easy to integrate, though it can incur user-space context switches, data copies, and processing overhead.

### vhost

For certain devices, vhost moves part of backend processing into the kernel to reduce transitions through QEMU. For example, `vhost-net` accelerates the `virtio-net` network data path; `vhost-scsi` and other vhost backends accelerate corresponding I/O types in suitable environments.

```text
Guest virtio driver
        |
        v
Shared virtqueue
        |
        +---- QEMU backend (user-space processing path)
        |
        +---- vhost backend (in-kernel accelerated processing path)
```

vhost does not turn the device into passthrough. The guest still communicates over the virtio protocol; the backend is simply implemented along a more efficient processing path.

### vhost-user

Some deployments use vhost-user so a user-space backend—such as a dedicated dataplane process—communicates with QEMU via the vhost-user protocol and shared memory. This model helps when a high-performance dataplane or integration with user-space networking frameworks is needed. It adds requirements for configuration, memory management, and IPC security across processes.

## 7. Device Passthrough: Assigning Physical Devices to Guests

Passthrough assigns a physical device or a device function to a virtual machine so the guest driver controls it directly. For example, a PCIe network card, GPU, or NVMe controller can be assigned to a guest if hardware, firmware, hypervisor, and drivers support it.

The guest sees the device nearly like real hardware and loads its corresponding native driver. The data path can bypass part of VMM device emulation, achieving higher throughput and lower latency. However, the hypervisor must still configure access rights, map MMIO/BAR regions, route interrupts, and isolate DMA.

### IOMMU and DMA Isolation

DMA-capable devices can read or write RAM without the CPU copying every byte. Without control, a device assigned to a guest could access memory outside that guest's bounds, corrupting data or reading host/other-guest data.

The IOMMU sits on the DMA path and translates DMA addresses issued by the device into permitted physical addresses. The hypervisor configures mapping tables so the device accesses only RAM pages allocated to that guest. When the guest updates mappings or a device is attached/detached, the management layer must update mappings and ensure no in-flight DMA targets reclaimed memory.

```mermaid
flowchart TD
    G["Guest driver"] --> D["Passed-through PCIe device"]
    D -->|"DMA address"| I["IOMMU"]
    I -->|"Permitted mapping"| M["Guest RAM"]
    I -->|"Invalid address"| X["Block DMA / fault"]
    H["Hypervisor / VFIO"] --> I
    H --> D
```

The IOMMU is crucial for protecting memory during direct device assignment. It does not replace every security layer: the hypervisor must still control device configuration space, device resets, interrupts, and mapping lifecycles.

### VFIO and PCI Device Assignment on Linux

VFIO is Linux's framework for providing safe device access to user space, commonly used alongside QEMU/KVM for PCI passthrough. A device assigned to a guest is typically bound to VFIO instead of its normal host driver.

Related concepts:

- **IOMMU group:** the unit of DMA isolation that the kernel can guarantee given hardware topology and capabilities. Functions in the same group may not be safely separable.
- **VFIO device access:** lets the VMM manage configuration space, BARs, interrupts, and DMA mappings of the assigned device.
- **Device reset:** the device must be safely reset upon assignment, reclamation, or state changes; reset capability depends on the device and bus.
- **Interrupt remapping:** helps route and control interrupts from assigned devices in virtualized environments.

Do not assume every PCI function is always an independent isolation unit. An IOMMU group may contain multiple functions or devices due to topology limits, bridges, and hardware ACS support.

## 8. SR-IOV and Mediated Devices

Traditional passthrough usually assigns an entire device or single function to one guest. Some devices support partitioning hardware into multiple functions so multiple guests can share them.

### SR-IOV

Single Root I/O Virtualization (SR-IOV) is a PCIe capability allowing one physical device to expose multiple **Virtual Functions (VFs)** alongside a **Physical Function (PF)**.

- **PF:** full-featured function used to administer and configure the device, typically managed by the host.
- **VF:** lighter-weight function created by the device that can be assigned to a VM or container per host policy.
- Each VF has its own configuration and resources per hardware capability, while still sharing underlying physical resources of the PF.

For example, an SR-IOV NIC can create multiple VFs to assign to VMs. Guests load VF drivers and process traffic more directly than over pure virtio-net. Even so, total bandwidth, buffers, queues, and control still depend on the physical NIC and PF policies.

SR-IOV does not mean each VF gets completely isolated physical resources. It is hardware-assisted functional partitioning with limits on VF counts, features, and migration support.

### Mediated Devices

A mediated device shares one physical device through a host mediation layer. A GPU can be partitioned into virtual instances or vGPU profiles if supported by the vendor and platform. Each guest sees a virtual device managed through a mediated device framework or equivalent mechanism.

This model sits between emulation and full passthrough: the guest can use a specialized device interface, while the host or vendor driver remains involved in partitioning and managing physical resources. Sharing capability, performance, isolation, and migration depend heavily on hardware and drivers.

## 9. Comparing the Three Main Models

| Criterion | Device Emulation | Paravirtualization (virtio) | Passthrough |
|---|---|---|---|
| Guest interface | Emulated hardware device | PV virtual device protocol | Physical device/function |
| Guest driver | Standard device driver | virtio/PV driver | Matching hardware driver |
| Emulation overhead | Typically higher | Typically lower than emulation | Low on data path, though virtualization management overhead remains |
| Device sharing | Easy via host backend | Easy via backend and queues | Typically exclusive per function; SR-IOV/mdev enable hardware sharing |
| Guest compatibility | Good, including legacy OSes if emulated driver exists | Requires supporting driver | Requires matching driver and device support |
| Performance | Model-dependent; can be lower | Typically good and balanced | Can be near native |
| Live migration | Usually easier since VMM manages state | Usually easier if backend supports it and state transfers | Harder; requires device migration support |
| Isolation | Relies on VMM/backend and sandboxing | Relies on VMM, mappings, and backend | Depends on IOMMU, reset, interrupt remapping, and device design |
| Management | Flexible, easy snapshots | Flexible, easy queue provisioning | Tied to host hardware and topology |

Performance observations reflect common trends, not guarantees. A well-tuned virtio backend can outperform a passthrough device with poor drivers or mismatched NUMA placement. Conversely, an ultra-low-latency workload may benefit from passthrough if the device and platform support it well.

## 10. DMA, Interrupts, and Memory Mapping in I/O Virtualization

Three hardware mechanisms typically govern I/O path performance and safety:

### DMA

DMA enables devices to transfer data directly between device and RAM without requiring the CPU to copy every byte. In virtualization, the hypervisor/backend must ensure devices only DMA into pinned/mapped buffers with proper access rights. With passthrough, the IOMMU restricts the address range a device can access.

### Interrupts

Devices signal completion via interrupts or polling. PCIe commonly uses MSI/MSI-X for message-signaled interrupts. The hypervisor must route interrupts to the guest accurately; with passthrough, interrupt remapping and platform configuration ensure a device cannot arbitrarily send interrupts to other CPUs or VMs.

### MMIO and PCI BARs

PCIe devices expose register or memory regions via Base Address Registers (BARs). The VMM can emulate or map these regions for the guest. With passthrough, the guest can access assigned BAR regions as configured by the hypervisor; access rights must be bounded and coordinated with IOMMU/interrupt management.

### Why Do These Mechanisms Matter?

- DMA eliminates CPU byte-copying work, but requires accurate mapping and isolation.
- Interrupts notify completion, yet excessive interrupts increase overhead.
- Polling can cut latency under high load, yet consumes CPU continuously.
- MMIO allows drivers to control devices efficiently, yet invalid accesses can corrupt device state.

## 11. Performance: Where Can Overhead Arise?

An I/O operation can incur costs across multiple layers:

1. System call and processing in the guest kernel.
2. Guest driver preparing buffers and descriptors.
3. VM exit or notification to VMM/backend.
4. Data copies between guest buffers, shared buffers, and host buffers.
5. Context switches among QEMU, vhost, workers, and related processes.
6. Host network/block stack and host driver.
7. Queueing at the physical device or storage/network backend.
8. Interrupt or polling to signal completion.

Common optimization techniques include:

- **Batching:** grouping multiple requests or packets to reduce notifications.
- **Multi-queue:** splitting into multiple queues to leverage multiple CPUs and reduce contention.
- **Zero-copy or copy reduction:** sharing buffers when safe and supported by APIs.
- **vhost/fast path:** moving the backend onto a lower-overhead processing path.
- **Interrupt moderation:** coalescing completion notifications over a time window or count threshold.
- **CPU pinning and NUMA placement:** co-locating vCPUs, backend threads, memory buffers, and NICs to avoid remote accesses.
- **Huge pages:** can cut mapping management overhead in some configurations, though memory fragmentation and flexibility must be weighed.

Do not enable every acceleration feature at once without measuring. Batching can increase latency; polling consumes CPU; poor pinning can overload one NUMA node; zero-copy increases buffer lifecycle management complexity.

## 12. Security and Trust Boundaries

I/O is a major attack surface because devices can access memory, raise interrupts, and process guest-controlled data.

### Risks in Device Emulation

The VMM must parse register accesses, descriptors, and state sent by the guest. A bug in the device model could let a guest crash or execute code in the QEMU/VMM process. Therefore:

- Keep the VMM and device models updated.
- Run QEMU with least privilege and appropriate sandboxing.
- Restrict virtual devices enabled per VM.
- Validate descriptor lengths, offsets, states, and operation ordering.

### Risks in Virtio

The backend must treat guest-supplied descriptors and buffer addresses as untrusted input. Bounds, read/write permissions, lengths, and descriptor chains must be validated. Shared memory regions require bounded mappings; never allow guests arbitrary access to host data.

### Risks in Passthrough

Directly assigned devices can perform DMA and raise interrupts. If the IOMMU is disabled or misconfigured, a guest could corrupt host or other VM memory. Additionally, firmware/driver bugs and incomplete reset behavior can leak device state across reassignments.

Necessary measures:

- Enable and properly configure the IOMMU.
- Only assign devices belonging to safely isolatable IOMMU groups.
- Use interrupt remapping when supported and required by the platform.
- Verify device reset paths and firmware.
- Do not assign DMA-capable devices to untrusted guests without assessing isolation.
- Restrict privileges of host processes managing VFIO and devices.

The IOMMU is an important protection layer, yet does not eliminate bugs in firmware, devices, drivers, or the hypervisor.

## 13. Live Migration and Snapshots

Live migration moves a running virtual machine from one host to another with brief interruption. The hypervisor must transfer CPU state, RAM, virtual devices, queues, interrupts, and related backend state.

### Emulation and Virtio

For emulated devices and virtio, device state is typically managed by the VMM/backend and has save/restore formats. If both hosts support the same device types and compatible versions, state transfer is generally feasible. However, storage/network backends must still be reachable or synchronized on both hosts; not all virtual devices or versions are migration-compatible.

### Passthrough

Physical devices typically maintain internal state that the hypervisor cannot fully read or write. That state may include firmware queues, in-flight DMA, hardware buffers, PCIe link state, and driver state. Consequently, traditional passthrough migration is usually difficult or unsupported.

Some modern devices and platforms support **device migration** by quiescing I/O, saving device state, and restoring it onto a compatible device on the destination host. This capability depends on vendor, model, firmware, driver, and hypervisor; it cannot be inferred merely from SR-IOV or VFIO support.

Snapshots also require data consistency handling. Saving RAM state without coordinating storage backends can produce application-inconsistent snapshots. Freeze/quiesce, flush, or coordinated snapshot mechanisms are needed per workload requirements.

## 14. Choosing a Model by Workload Type

| Workload | Commonly Considered Option | Rationale and Limitations |
|---|---|---|
| Legacy OS guest needing broad compatibility | Device emulation | Uses standard drivers; performance may be lower |
| Typical web or application server | Virtio-net and virtio-blk/virtio-scsi | Balances performance, sharing, and manageability |
| High storage/network throughput | Virtio multi-queue, vhost, or accelerated backend | Leverages multiple CPUs; requires queue, NUMA, and batching tuning |
| GPU compute or specialized graphics workload | Passthrough or vGPU/mediated device | Needs GPU performance and features; depends on migration and sharing support |
| NIC needing low latency or SR-IOV | VF passthrough | More direct data path; reduces flexibility and increases NIC coupling |
| Device needed only by one dedicated VM | PCI passthrough | Near native; device is generally unavailable to share on host |
| Service requiring frequent migration | Virtio or emulated devices | Virtual device state is usually easier to migrate than directly assigned hardware |

These are design suggestions, not rigid rules. Measure real workloads and weigh latency/throughput needs, device features, guest trust level, and migration requirements before choosing.

## 15. Illustrative Configuration in KVM/QEMU/libvirt

### Virtio Network Device

A domain XML snippet can declare a virtio network interface as follows:

```xml
<interface type='network'>
  <source network='default'/>
  <model type='virtio'/>
</interface>
```

The guest needs the `virtio-net` driver. The libvirt network backend can use a bridge, NAT, or other setup depending on network source and host policy.

### Virtio Disk

```xml
<disk type='file' device='disk'>
  <driver name='qemu' type='qcow2'/>
  <source file='/var/lib/libvirt/images/guest-data.qcow2'/>
  <target dev='vda' bus='virtio'/>
</disk>
```

The guest typically sees the disk as `/dev/vda` instead of traditional SATA/SCSI device names. `qcow2` is the image format; `virtio` bus is the device interface used by the guest driver.

### PCI Passthrough

An illustrative XML snippet assigning a PCI device:

```xml
<hostdev mode='subsystem' type='pci' managed='yes'>
  <source>
    <address domain='0x0000' bus='0x65' slot='0x00' function='0x0'/>
  </source>
</hostdev>
```

The PCI address above is just an example. Real configurations must use the host's actual device address, check IOMMU groups, driver binding, reset support, and guest compatibility. `managed='yes'` tells libvirt to manage certain host driver detach/reattach steps as supported by the platform; it does not automatically guarantee the device is safe or migratable.

Do not apply this XML snippet on a host running critical services without clearly identifying the assigned device, as the device may be unbound from its host driver and stop serving the host.

## 16. Observing Devices and IOMMU on Linux

The following commands inspect PCI devices, bound drivers, and IOMMU groups. Output depends on kernel, firmware, and access permissions.

```bash
lspci -nnk
```

Displays PCI devices, vendor/device IDs, and active kernel drivers. For a specific device, run `lspci -nnk -s 65:00.0` after substituting the real PCI address.

Check IOMMU logs:

```bash
dmesg | grep -Ei 'DMAR|IOMMU|AMD-Vi'
```

List IOMMU groups:

```bash
find /sys/kernel/iommu_groups/ -type l
```

Inspect devices within each group:

```bash
for g in /sys/kernel/iommu_groups/*; do
  echo "IOMMU group ${g##*/}"
  for d in "$g"/devices/*; do
    [ -e "$d" ] && lspci -nn -s "${d##*/}"
  done
done
```

Inspect VM configuration with libvirt:

```bash
virsh dumpxml vm-name
virsh domiflist vm-name
virsh domblklist vm-name
```

`dumpxml` prints the domain configuration; `domiflist` lists network interfaces; `domblklist` lists attached block devices. Replace `vm-name` with the actual domain name.

To observe performance, use `top`, `pidstat`, `iostat`, `ethtool`, `virsh domstats`, and appropriate NIC/storage counters. Distinguish guest CPU time, host backend CPU, queue depth, and device latency. Low guest CPU utilization can still occur while waiting on backend or storage.

## 17. Workflow for Diagnosing Slow I/O in a VM

When a guest experiences low throughput or high latency, inspect layer by layer:

1. **Identify the guest device:** emulated, virtio, or passthrough; is the guest driver of the right type?
2. **Measure inside the guest:** throughput, latency, queue depth, CPU utilization, interrupts, and error/retry counts.
3. **Measure the host backend:** QEMU threads, vhost threads, host block/network stack, CPU, and memory pressure.
4. **Inspect the physical device:** utilization, queues, firmware, link speed, errors, and bandwidth limits.
5. **Check mapping and NUMA:** are vCPUs, backend threads, memory buffers, and devices on the same NUMA node when needed?
6. **Check queue counts:** is multi-queue enabled on both guest and host; does queue count match vCPU count?
7. **Check notifications:** do interrupt rates, batching, polling, and notification suppression match target latency?
8. **Compare models:** benchmark the same workload on virtio, emulation, or passthrough if hardware and environment permit.
9. **Check limits:** cgroups, quotas, QoS, bandwidth caps, storage throttling, or backend limits.
10. **Check safety:** verify IOMMU, groups, driver binding, and firmware before altering passthrough configurations.

Do not change multiple variables at once. Keep workload, block size, queue depth, thread count, cache mode, and host state comparable for meaningful comparisons.

## 18. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Virtio is passthrough | Virtio is a PV virtual device protocol; the host backend still processes and shares resources |
| vhost is a form of passthrough | vhost accelerates a virtio backend; the guest still uses the virtio interface |
| Passthrough removes the hypervisor from the I/O path | The guest controls the device more directly, yet the hypervisor still manages mappings, interrupts, and device lifecycle |
| IOMMU only improves performance | The IOMMU's core role is DMA isolation and address translation; it can also incur mapping overhead |
| Each PCI function has its own IOMMU group | Groups depend on hardware topology and isolation capabilities |
| SR-IOV creates completely independent physical devices | VFs are functions exposed by the same physical device and still share hardware resources |
| Passthrough is always fastest | Results depend on drivers, NUMA, queues, device, and backend; benchmark to verify |
| Passthrough devices can always be live-migrated | Only devices and platforms with appropriate device migration support can safely transfer state |
| Device emulation is always slow | Overhead depends on the path; some operations have fast paths and small workloads may not hit significant limits |

## 19. Checklist for Choosing an I/O Virtualization Model

- [ ] Does the guest have compatible drivers for emulated or PV devices?
- [ ] Does the workload prioritize throughput, latency, hardware features, or migration capability?
- [ ] Does the device need to be shared across multiple VMs?
- [ ] Can virtio multi-queue or vhost handle the load?
- [ ] What IOMMU, interrupt remapping, and reset support does passthrough require?
- [ ] Does the IOMMU group isolate the intended device?
- [ ] Is the guest trustworthy enough to be granted device control?
- [ ] Can the VM be live-migrated or snapshotted with the chosen device?
- [ ] Are appropriate quota, queue, bandwidth, and NUMA placement limits configured?
- [ ] Are metrics collected across guest, host backend, and physical device?
- [ ] Is the plan for reclaiming the device and restoring the host driver clear?

## 20. Connecting with CPU, Memory, and Network Virtualization

I/O virtualization complements CPU and memory virtualization to form a complete virtual computer. CPU virtualization lets the guest execute instructions; memory virtualization maps guest addresses to host memory; I/O virtualization provides devices, queues, DMA, and interrupts so the guest exchanges data with the outside world.

Device emulation prioritizes compatibility and VMM control. Paravirtualization such as virtio lowers emulation overhead with virtual-environment protocols and queues. Passthrough brings physical hardware closer to the guest, yet requires IOMMU, interrupt isolation, reset support, and often complicates migration. SR-IOV and mediated devices extend hardware sharing as supported by the device.

When designing virtual machines, choose a model based on real requirements for **performance, sharing, isolation, compatibility, and mobility**. The fastest I/O path in a single benchmark may not be the best choice if the system needs live migration, device sharing, or multi-tenant isolation. Understanding the paths of requests, buffers, DMA, and interrupts explains both the performance and security boundaries of virtualized environments.

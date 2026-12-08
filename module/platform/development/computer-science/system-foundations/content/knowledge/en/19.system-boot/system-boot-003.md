# Kernel Initialization, Device Discovery, and Mounting the Root Filesystem

## 1. From a loaded kernel to an application-ready system

After firmware and the bootloader transfer control to the Linux kernel, the computer is still not ready to run ordinary applications. The kernel must initialize foundational mechanisms, discover hardware, load required drivers, locate the device containing the root filesystem, and mount that filesystem into the directory tree. Finally, the kernel launches the first process in user space, usually an init system such as systemd.

The **root filesystem** is the filesystem mounted at the root path / of a running Linux environment. It provides essential directories and programs such as /etc, /bin or /usr, libraries, configuration, and the init program. The root filesystem does not have to reside on a simple physical disk partition: it can reside on LVM, RAID, an encrypted device, a network device, or another storage layer.

The boot process requires coordination across multiple layers:

- The kernel manages CPU, memory, processes, drivers, devices, and filesystems.
- Drivers control storage devices and the buses needed to access those devices.
- Initramfs provides a minimal user-space environment to prepare the root filesystem when the kernel cannot access it directly.
- VFS (Virtual Filesystem Switch) provides a common interface for many filesystem types.
- Process PID 1 takes over launching services and managing the system lifecycle.

In **Computer Science System Foundations**, this is an example connecting the kernel, drivers, devices, memory, filesystems, processes, and user space.

## 2. Overview of the boot chain

A typical Linux boot chain can be described as follows:

~~~mermaid
flowchart TD
    FW["Firmware and bootloader<br/>have loaded kernel + initramfs"]
    K["Kernel: decompression and core initialization"]
    HW["Bus/device discovery<br/>and driver initialization"]
    IR["Mount initial rootfs<br/>and run /init in initramfs"]
    DEV["Detect storage devices<br/>load modules and create device nodes"]
    ROOT["Locate, check, and mount<br/>real root filesystem"]
    SWITCH["switch_root / pivot_root<br/>transition to real root filesystem"]
    PID1["Start init, typically PID 1"]
    SVC["Initialize services and system targets"]

    FW --> K --> HW --> IR --> DEV --> ROOT --> SWITCH --> PID1 --> SVC
~~~

This is the common model when the bootloader provides an initramfs. Some systems can omit initramfs and let the kernel mount the root filesystem directly if the necessary drivers, devices, and filesystem are already available. Some embedded systems or appliances have their own boot chains.

This lesson focuses on the stage from when the kernel receives control to when the real root filesystem is mounted and PID 1 starts running. Firmware finding the boot device and the bootloader loading the kernel belong to the preceding stage.

## 3. What does the kernel initialize?

The kernel begins with steps that depend on CPU architecture and build configuration. After decompressing itself if needed, the kernel establishes an execution environment sufficient to operate hardware and run kernel code.

Main groups of tasks include:

1. **CPU and interrupts:** setting up structures required for the CPU, exception handling, interrupts, and timers.
2. **Memory:** initializing physical memory management, memory zones, page tables, and kernel allocators.
3. **Scheduling:** setting up the scheduling mechanism so kernel threads and processes can execute.
4. **Core subsystems:** initializing the driver framework, VFS, block layer, networking, IPC, and other components according to configuration.
5. **Console and logging:** setting up suitable console output to report boot events and errors.
6. **Initial root filesystem:** preparing an in-RAM rootfs or equivalent environment so early initialization programs can run.

Not all drivers are initialized at a single moment. Some drivers are built directly into the kernel; others are loaded later as modules. The kernel can also continue discovering devices when buses or devices are detected later.

Boot messages can be inspected via kernel logs once the system is up, typically using:

~~~sh
dmesg
~~~

On systemd-based systems, you can inspect logs from the current boot:

~~~sh
journalctl -b -k
~~~

Commands and log access permissions may vary depending on distribution and configuration.

## 4. How does the kernel discover devices?

The kernel needs to know which devices are present, what kind each device is, and which driver can control it. Discovery methods depend on the bus and hardware platform.

### 4.1. Buses and hardware description mechanisms

A computer can contain many types of buses or interconnects:

- **PCI/PCI Express:** commonly used for network cards, storage controllers, GPUs, and many expansion devices.
- **USB:** peripherals that can be connected or disconnected while the machine is running.
- **SATA/SAS/NVMe:** common interfaces and protocols for storage devices.
- **I²C, SPI, and embedded buses:** common on embedded boards and SoC systems.

Firmware and platforms provide hardware description information in different ways:

- On many x86 systems, **ACPI** describes devices, resources, and power management methods.
- On many ARM and SoC systems, **Device Tree** describes integrated devices, addresses, interrupts, and bus connections.
- Some buses such as PCI can be probed directly by the kernel to discover devices.

The kernel combines platform information with bus probing to build its device model. Not every device is discovered in the same way.

### 4.2. Driver matching and device initialization

A driver is code that knows how to communicate with a specific type of device. When the kernel detects a device, the driver framework searches for a driver capable of supporting that device based on identifiers or compatible properties.

A general workflow:

1. A bus or firmware describes a device.
2. The kernel creates a device object in the device model.
3. A matching driver is found.
4. The driver's probe function checks the device and required resources.
5. The driver sets up register regions, interrupts, DMA, queues, or control structures.
6. The device is registered with the corresponding subsystem, such as the block layer or network stack.

If a driver is missing, not loaded, or fails probing, the device may not appear as a usable device. For example, the kernel may recognize an NVMe controller on the PCIe bus but be unable to read the root partition if the NVMe driver is not ready.

### 4.3. Modules and built-in drivers

Drivers can be:

- **Built into the kernel (built-in):** driver code resides in the kernel image and is ready during the appropriate initialization phase.
- **Compiled as modules:** driver code is loaded when needed, typically via the kernel module mechanism and user-space tools like modprobe.

If the root filesystem resides on a device requiring a driver module, that module must be available in initramfs or built directly into the kernel. Otherwise, the system may end up unable to find the root device to continue booting.

## 5. What interfaces does the kernel use to represent devices?

Linux provides several interfaces to observe devices and drivers:

| Interface | Role |
|---|---|
| /sys | sysfs reflects the device model, drivers, buses, and many kernel attributes |
| /dev | Device nodes that programs can open to access devices or kernel interfaces |
| /proc | Process information and various kernel runtime states |
| Kernel log | Messages about device probing, drivers, errors, and subsystem activity |

For example, you can view block devices recognized by the kernel:

~~~sh
ls /sys/block
cat /proc/partitions
~~~

You can list devices and partitions with user-space tools:

~~~sh
lsblk
lsblk -f
~~~

Distinguish between **devices recognized by the kernel** and **human-readable device nodes in /dev**. The kernel manages device objects and drivers; devtmpfs can provide basic device nodes, while udev typically handles device events in user space to set permissions, create stable symlinks, and apply naming rules. Specific organization depends on system configuration.

For example, the same device may appear as /dev/sda on one boot and /dev/sdb on another because detection order changes. Paths like /dev/disk/by-uuid or /dev/disk/by-partuuid allow referencing devices using more stable identifiers.

## 6. Block devices and the root filesystem

The root filesystem typically sits on a block device or a device layer built from multiple block devices. A block device provides read/write access in blocks of data; the filesystem organizes those blocks into files, directories, inodes, or equivalent structures.

A storage stack path may involve multiple layers:

~~~mermaid
flowchart TD
    FS["Filesystem<br/>ext4, XFS, Btrfs..."]
    DM["Device mapper<br/>LVM or encryption"]
    RAID["md RAID or other aggregation layer"]
    PART["Partition or block device"]
    CTRL["Controller and driver"]
    DEV["SSD / HDD / network device"]

    FS --> DM --> RAID --> PART --> CTRL --> DEV
~~~

The diagram is illustrative only; not every machine has all of these layers or uses this exact order. A root device can be a direct partition, a logical volume, a RAID device, a decrypted LUKS volume, an iSCSI device, or a network root filesystem.

To mount the root filesystem, the kernel or initramfs must make the entire dependency chain ready:

- Bus and storage controller drivers.
- Block device drivers.
- RAID, device mapper, or encryption layers if present.
- The corresponding filesystem driver.
- Accurate identifiers and mount options.

## 7. Role of the root= parameter on the kernel command line

The bootloader typically passes parameters to the kernel via the kernel command line. A key parameter is root=, used to specify the device or source containing the root filesystem. If initramfs is present, /init usually reads this parameter to locate the device and prepare storage layers; if initramfs is not used, the kernel can handle locating and mounting root itself once the required drivers and filesystem are ready.

An illustrative example:

~~~text
root=UUID=8f2a...-.... ro
~~~

Common ways to reference root:

- /dev/nvme0n1p2 or /dev/sda2: device path by kernel name.
- UUID=...: filesystem identifier.
- PARTUUID=...: partition identifier.
- LABEL=...: filesystem label.

UUID is usually more stable than kernel device names like /dev/sdX, because device probing order can vary. However, UUIDs can collide if an entire filesystem is cloned; in that case, check identifiers and choose the right device. PARTUUID identifies a partition, whereas UUID typically identifies a filesystem, so the two values are not necessarily the same.

Other parameters that may appear:

| Parameter | General Meaning |
|---|---|
| rootfstype= | Hints or specifies the filesystem type |
| rootflags= | Root filesystem mount options |
| rootwait | Waits for the root device to appear instead of giving up immediately |
| rootdelay= | Waits a specified duration before searching for the root device |
| ro | Requests mounting root initially in read-only mode |
| rw | Requests mounting root in read/write mode |

Exact syntax and behavior may depend on the kernel, initramfs, and image-generation tools. rootwait is useful for devices that appear late, but it cannot fix a missing driver or a wrong root parameter.

You can view the running kernel's command line:

~~~sh
cat /proc/cmdline
~~~

## 8. Initramfs and initrd: the early user-space environment

Some storage devices require driver modules or multiple preparation steps before the kernel can mount the real root filesystem. To solve this, the bootloader can load an additional initial image into RAM alongside the kernel.

**Initramfs** is an archive, usually in cpio format, that the kernel extracts into an initial root filesystem in memory. It contains the programs, libraries, modules, and scripts needed to locate, prepare, and mount the real root filesystem. The kernel executes the /init program inside that environment.

**Initrd** is an older approach, typically a block device image in RAM containing a filesystem. Documentation and tools sometimes use the word initrd broadly to refer to the initial boot image; distinguish the actual format used by the bootloader and kernel.

### 8.1. Why is initramfs needed?

Suppose the root filesystem resides on a logical volume built on top of an encrypted device. To mount root, the system needs:

1. Drivers for the storage controller.
2. Drivers for the block device.
3. Tools to unlock the encrypted volume.
4. Tools to activate the LVM volume group.
5. Filesystem drivers.
6. A program to mount the root filesystem.

If all tools existed only on the real root filesystem, the system would fall into a circular dependency: reading the tools requires mounting root, yet mounting root requires the tools. Initramfs breaks the cycle by providing minimal components in RAM.

### 8.2. Steps inside initramfs

A common workflow:

1. The kernel prepares the initial rootfs and extracts initramfs.
2. The kernel runs /init in initramfs as PID 1 of the early initialization environment.
3. /init or scripts call the module loader to load missing drivers.
4. User space receives device events, waits for devices to appear, and creates required device links.
5. Special storage layers are activated, such as RAID, LUKS, or LVM.
6. Initramfs locates the root device according to the parameters received.
7. The system may check the filesystem according to distribution policy.
8. The real root filesystem is mounted at a temporary mount point such as /sysroot or /root.
9. The process switches root to the real filesystem and executes the system init program.

Not every initramfs uses the exact /sysroot path or the same tools. Some environments use dracut, initramfs-tools, systemd in initrd, or custom scripts.

## 9. Initial rootfs and the real root filesystem

Distinguish two easily confused concepts:

- **Initial rootfs:** the special filesystem the kernel prepares to provide an initial directory tree. Initramfs is extracted here and /init can execute from this environment.
- **Real root filesystem:** the filesystem the operating system will use as / during normal operation, typically residing on persistent storage or another root source.

Once initramfs finishes its work, the system needs to switch from the initial directory tree to the real root filesystem. Two commonly mentioned tools or mechanisms are pivot_root and switch_root.

### 9.1. pivot_root

pivot_root is a system call that changes the root mount of a mount namespace: the new root filesystem is placed at /, while the old root is moved to another location so it can be unmounted afterward. It operates on mounts and is subject to certain requirements regarding mount points, directories, and namespaces.

### 9.2. switch_root

switch_root is a user-space utility commonly used in initramfs to switch to a new root filesystem and run the system init. It typically handles moving necessary mounts such as /proc, /sys, /dev and cleaning up the initial rootfs in a manner appropriate for the initramfs environment.

The two concepts are related but are not synonyms in every context: pivot_root is a system call; switch_root is a user-space utility or workflow that uses appropriate root-switching operations. Exact implementation depends on the tools and boot environment.

After switching root, initramfs usually executes the real init program. From that moment on, the system enters the normal user-space initialization stage.

## 10. Launching PID 1 and taking over the system

Once the real root filesystem is mounted, the kernel launches the first init program in user space. This process has PID 1 in the system's initial PID namespace.

Common options include:

- systemd on many modern Linux distributions.
- SysV init on legacy systems or compatibility configurations.
- BusyBox init on some embedded systems.
- Purpose-built init programs on appliances or embedded devices.

PID 1 is typically responsible for:

- Launching background services and daemons.
- Setting up additional filesystems or mounts per configuration.
- Managing dependency ordering between services.
- Reaping and handling terminated child processes.
- Responding to system shutdown or reboot signals.
- Bringing the system to the desired state or target.

If the init program does not exist, cannot be executed, or is missing required libraries, the kernel may fail to continue normal boot and emit an error message. Therefore, the root filesystem must contain a valid init at the path selected by the kernel or initramfs.

## 11. Example root filesystem path through LUKS and LVM

Consider a machine with an NVMe drive whose system partition is encrypted with LUKS, containing LVM inside, and a logical volume holding an ext4 filesystem.

~~~mermaid
flowchart TD
    NVME["NVMe partition"]
    LUKS["LUKS encrypted mapping"]
    PV["LVM physical volume"]
    VG["Volume group"]
    LV["Logical volume"]
    EXT["ext4 root filesystem"]
    ROOT["Mounted at /"]

    NVME --> LUKS --> PV --> VG --> LV --> EXT --> ROOT
~~~

Initramfs must perform the corresponding steps:

1. Load the NVMe driver if not already built into the kernel.
2. Identify the partition containing LUKS.
3. Prompt for a key or passphrase according to security policy.
4. Open the encrypted mapping so the decrypted block device appears.
5. Scan and activate the volume group.
6. Locate the logical volume designated as root.
7. Mount the ext4 filesystem at a temporary mount point.
8. Switch root and launch init.

If cryptsetup, device mapper modules, LVM support, or the filesystem driver are missing from initramfs, the process may stall before entering main user space. This example shows that root= can reference a logical device layer, and initramfs is responsible for making that layer appear before mounting.

## 12. Diagnosing errors when the kernel cannot mount root

Some common errors and troubleshooting directions:

| Symptom | Possible Cause | Troubleshooting Direction |
|---|---|---|
| VFS: Unable to mount root fs | Wrong root=, unsupported filesystem, or device not ready | Check command line, drivers, UUID, rootfstype |
| unknown-block(0,0) | Kernel has not yet identified the root device | Check controller drivers, modules in initramfs, and root= |
| /dev/disk/by-uuid/... not found | Device not detected or user space has not created symlink | Check /sys/block, /proc/partitions, udev, and logs |
| LUKS/LVM does not appear | Initramfs missing tools or did not activate storage layers | Check device mapper modules, cryptsetup, initramfs configuration |
| Filesystem reports error | Corrupted filesystem metadata or filesystem type mismatch | Check logs; use appropriate checking tools in a rescue environment |
| Kernel reports init not found | Root mounted but init binary missing or wrong path | Check root filesystem contents and init parameter |
| Boot stops in emergency shell | Initramfs script could not find or mount root | Read error messages and inspect devices, modules, mappings |

Useful inspection commands in a rescue or initramfs shell if the tools are available:

~~~sh
cat /proc/cmdline
cat /proc/partitions
ls /sys/block
ls -l /dev/disk/by-uuid
blkid
lsblk -f
dmesg
~~~

Not every initramfs has all of the above commands. In a minimal environment, only busybox and a limited set of commands may exist. Use the tools actually present in the environment and read logs before modifying devices.

Some distributions provide options to enter a debug shell inside initramfs, such as parameters like break or rd.break. Names and break points are specific to the initramfs generator tool; consult the documentation for the distribution in use.

## 13. An ordered investigation workflow

When a machine cannot find its root filesystem, you can check along the dependency chain from the outside in:

1. **Boot parameters:** verify that root=, rootfstype=, and related options point to the right device or root source.
2. **Bus and controller:** check whether the kernel detected the SATA, NVMe, SCSI, USB controller, or required bus.
3. **Drivers:** confirm the driver is built-in or the module is present and loaded in initramfs.
4. **Block devices:** check whether the device and partition appear in /sys/block, /proc/partitions, or listing tools.
5. **Identifiers:** confirm that the UUID, PARTUUID, or label matches the intended filesystem/partition.
6. **Storage layers:** if using RAID, LUKS, LVM, or iSCSI, verify each layer has been activated.
7. **Filesystem:** verify the kernel has the filesystem driver and metadata can be read.
8. **Mount:** check mount errors, mount options, and filesystem state.
9. **Init:** once root mounts successfully, confirm the init program exists, is executable, and has required libraries.

Working in order helps isolate the right layer. If the block device has not appeared yet, inspecting systemd init configuration will usually not solve the root cause.

## 14. Reliability and safety notes

Booting is a long dependency chain. A small change in the bootloader, kernel command line, initramfs, or storage configuration can prevent the machine from booting normally.

- Keep a known-working kernel or boot entry if the bootloader supports it.
- Ensure a way to boot from a rescue environment or installation media.
- Back up data and configuration before changing partitions, encryption, RAID, or LVM.
- After updating drivers or root device configuration, regenerate initramfs using the distribution's tools if needed.
- Test configurations in a virtual machine or staging environment before applying them to critical machines.
- When a filesystem has errors, do not arbitrarily run repair tools on a filesystem mounted read-write; use rescue mode and follow filesystem-specific instructions.
- Do not expose passphrases, encryption keys, or sensitive contents when sharing boot logs.

Reliability does not depend only on booting once successfully. You need a recovery plan when the kernel, drivers, initramfs, or root filesystem fail.

## 15. Connections to system foundations

Kernel initialization and mounting the root filesystem bring together many foundational topics:

- **CPU and interrupts:** the kernel sets up execution mechanisms and hardware event handling.
- **Memory:** the kernel manages RAM, page tables, allocators, and the initial in-memory rootfs.
- **Processes:** initramfs runs /init; after switching root, the kernel launches the system's PID 1.
- **Drivers and buses:** the kernel probes devices, matches drivers, and registers devices into appropriate subsystems.
- **Filesystems:** VFS and filesystem drivers turn block devices into an accessible directory tree.
- **Storage:** RAID, encryption, LVM, and network devices can form a stack of layers below the root filesystem.
- **User space:** initramfs and the init system illustrate how the kernel coordinates with user-space programs to complete boot.

Understanding this chain lets learners explain why the kernel can already be running while the machine still fails to finish booting: the root device has not appeared, a driver is not ready, the filesystem cannot be mounted, or init cannot execute.

## 16. Takeaways

- The kernel must initialize the CPU, memory, scheduler, and subsystems before running normal user space.
- The kernel discovers devices via buses and platform information such as ACPI or Device Tree, then binds matching drivers.
- /sys reflects the device model; /dev provides device nodes; udev typically handles device events and naming rules in user space.
- root= on the kernel command line specifies the root source; UUID and PARTUUID are usually more stable than /dev/sdX names.
- Initramfs provides early drivers and tools to locate, unlock, activate, and mount the real root filesystem.
- The initial rootfs in RAM differs from the real root filesystem used as / during normal operation.
- pivot_root is a system call; switch_root is a user-space utility or workflow that transitions to the real root filesystem.
- After switching root, the kernel launches init as PID 1 to take over system initialization.
- When boot fails, inspect sequentially: command line, buses, drivers, block devices, storage layers, filesystem, mount, and init.

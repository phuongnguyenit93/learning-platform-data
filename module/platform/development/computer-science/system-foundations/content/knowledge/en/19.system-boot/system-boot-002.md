# Bootloaders, Kernel Loading, and the Initial Filesystem

When the power button is pressed, a computer cannot immediately run a browser or an application server. The CPU must be initialized, firmware must locate a bootable device, a boot program must load the operating system kernel, and then the kernel must set up memory, devices, and filesystems to launch the first process in user space.

This sequence of tasks is called the **boot process**. On Linux systems, a common flow is firmware → bootloader → kernel and initramfs → root filesystem → init program. Each stage prepares the conditions for the next stage. If a link in the chain is missing files, misconfigured, or cannot access the storage device, the system may stop at the firmware screen, bootloader menu, a kernel panic message, or a rescue shell.

This lesson focuses on the role of the **bootloader**, how **kernel loading** works, and why an operating system needs an **initial filesystem** such as initramfs. Command examples are primarily for Linux; BIOS/UEFI and several cross-platform differences are explained to form a general model.

## Learning Objectives

After this lesson, you will be able to:

1. Describe the main stages from firmware to the first user-space process.
2. Distinguish the roles of legacy BIOS, UEFI, boot manager, and bootloader.
3. Explain how a bootloader finds and loads the kernel, initramfs, and boot parameters.
4. Describe why the kernel needs initramfs before mounting the real root filesystem.
5. Distinguish between initramfs, the root filesystem, and the init/PID 1 program.
6. Explain the role of Secure Boot and the chain of trust during boot.
7. Read key boot information in Linux and isolate failures by stage.

## 1. Overall Map of the Boot Process

A modern computer passes through multiple software and hardware layers before applications can run. The following diagram shows a typical Linux flow on a UEFI machine:

~~~mermaid
flowchart TD
    A["Power on / CPU Reset"] --> B["UEFI firmware initializes hardware"]
    B --> C["Select boot entry from Boot Manager"]
    C --> D["Load EFI bootloader"]
    D --> E["Read configuration and select kernel"]
    E --> F["Load kernel + initramfs + command line"]
    F --> G["Kernel initializes CPU, memory, drivers"]
    G --> H["Run initramfs in RAM"]
    H --> I["Find and mount real root filesystem"]
    I --> J["Switch to real root"]
    J --> K["Start init / PID 1"]
    K --> L["System services and login"]
    L --> M["User applications"]
~~~

The terms in the diagram have specific meanings:

- **Firmware:** low-level software residing on the motherboard or in a device, running before the operating system.
- **Boot manager:** component that selects a boot entry or boot device.
- **Bootloader:** program that loads the kernel and the data needed for the kernel to start running.
- **Kernel:** the operating system core that manages CPU, memory, devices, processes, filesystems, and networking.
- **Initramfs:** initial filesystem typically loaded into RAM, providing tools and drivers needed to find the real root filesystem.
- **Root filesystem:** the root filesystem of the running operating system, typically mounted at /.
- **Init/PID 1:** the first user-space program started by the kernel after preparing the root filesystem.

This is a common model, especially for Linux. Some embedded systems, mobile devices, hypervisors, or other operating systems have different boot chains. Even within Linux, initramfs can be built into the kernel, omitted in certain simple configurations, or accompanied by additional intermediate boot layers.

## 2. Firmware: the first step after power-on

### 2.1. What does firmware do?

When the CPU is reset, it begins executing at a location defined by the platform architecture. Firmware on the motherboard is responsible for bringing the system to a sufficiently stable state to transfer control to boot software.

Common tasks include:

- Initializing the CPU and chipset to the required level.
- Testing or initializing RAM.
- Setting up certain controllers and basic devices.
- Detecting storage devices, network cards, or boot-capable devices.
- Applying configuration from NVRAM/CMOS or the corresponding configuration storage.
- Selecting a boot entry by configured order or user choice.
- Transferring control to the boot program.

The initial hardware checking process is commonly referred to as POST (Power-On Self-Test), although details and naming vary across firmware. POST is not the entire boot process; after firmware finishes its work, the system still needs a bootloader, kernel, and user-space services.

### 2.2. Legacy BIOS and UEFI

**BIOS (Basic Input/Output System)** is the traditional PC firmware model. In a classic BIOS boot flow, firmware reads the first boot sector of a device, typically the MBR, and executes the boot code there. Because the initial code space is small, that code usually chains to a bootloader located elsewhere.

**UEFI (Unified Extensible Firmware Interface)** is the modern firmware interface. UEFI can read the EFI System Partition (ESP), usually formatted as FAT, and load an EFI program in the appropriate executable format. UEFI stores boot entries in NVRAM variables and can present a menu for selecting an operating system.

| Characteristic | Legacy BIOS | UEFI |
| --- | --- | --- |
| Typical PC boot method | Reads code in a device's boot area, typically via MBR | Runs an EFI application from the ESP or a supported device |
| Common partition scheme | MBR, with historical capacity/partition limits | Usually GPT; UEFI may also support other layouts depending on platform |
| Execution environment | Simple firmware mode, legacy conventions | Firmware environment with UEFI services and EFI applications |
| Boot entry management | Usually based on device order and on-disk boot code | Uses NVRAM variables such as BootOrder and Boot#### |
| Secure Boot | No standard UEFI Secure Boot mechanism of this type | Can verify signatures of boot components according to policy |

Do not equate MBR with BIOS or GPT with UEFI in all cases. MBR/GPT are partition table formats; BIOS/UEFI are firmware and boot interface types. Compatibility configurations and exceptions depend on hardware, operating system, and bootloader.

### 2.3. EFI System Partition (ESP)

On a typical UEFI-booted Linux machine, the ESP is a special partition containing EFI applications and boot-related files. The ESP is commonly mounted in Linux at /boot/efi, though the mount path may differ.

Simple example layout:

~~~text
EFI System Partition
└── EFI/
    ├── BOOT/
    │   └── BOOTX64.EFI
    └── linux/
        └── grubx64.efi
~~~

Directory and file names are illustrative only; actual installations may use different paths, vendor names, or boot managers. A machine can have multiple EFI applications, such as Windows Boot Manager and GRUB, and firmware selects the corresponding entry.

UEFI does not necessarily load the Linux kernel directly. Usually firmware loads a bootloader or a suitable EFI stub/UKI; that component then prepares the kernel and boot data.

## 3. Bootloader: the bridge between firmware and kernel

### 3.1. Responsibilities of a bootloader

A **bootloader** is a program that runs before the kernel, responsible for loading the kernel and required data into memory and transferring control. A bootloader may perform:

1. Reading configuration and displaying an OS/kernel selection menu.
2. Locating the kernel and initramfs on a storage device.
3. Loading those files into RAM according to platform conventions.
4. Passing boot parameters, such as root device, debug mode, or console settings.
5. Setting up the environment/data structures the kernel expects on entry.
6. Transferring control to the kernel.

Some common bootloaders:

- **GRUB 2:** widely used on many Linux distributions, supporting multiple operating systems and filesystems.
- **systemd-boot:** a simple UEFI boot manager that reads boot entries and kernel images according to its conventions.
- **Windows Boot Manager:** manages Windows boot entries and hands off to the Windows OS loader.
- **U-Boot:** widely used in embedded devices and SoC-based systems.

Not every bootloader has a graphical menu or supports all filesystems. Features and configuration depend on the product.

### 3.2. GRUB in a typical Linux flow

With GRUB 2, a general flow may be:

- Firmware loads the GRUB component corresponding to BIOS or UEFI mode.
- GRUB reads its configuration, usually generated from system settings and installed kernel entries.
- The user selects a kernel or GRUB uses the default entry.
- GRUB loads the corresponding kernel image and initramfs.
- GRUB passes kernel parameters and then transfers control to the kernel.

An illustrative Linux configuration entry might look like:

~~~text
menuentry 'Linux example' {
    linux /vmlinuz root=UUID=xxxx-xxxx ro quiet
    initrd /initramfs.img
}
~~~

This is **illustrative configuration**, not configuration that can be copied verbatim for every machine. Kernel/initramfs paths, syntax, and parameters depend on the distribution, filesystem, disk encryption, LVM/RAID, and how the bootloader is installed.

### 3.3. Kernel command-line parameters

The bootloader typically passes a parameter string (the kernel command line) to the kernel. These parameters can affect the root device, console, logging, and initialization behavior.

Examples:

| Parameter | Common Meaning |
| --- | --- |
| root= | Specifies the root device or filesystem to mount |
| ro | Requests mounting root initially read-only in many Linux configurations |
| rw | Requests mounting root in read/write mode |
| quiet | Reduces some displayed boot messages |
| loglevel= | Adjusts the level of kernel messages displayed |
| console= | Selects the output console, useful on servers or embedded devices |
| init= | Specifies an alternate init program in some configurations |
| systemd.unit= | Selects the systemd boot target/unit when using systemd |

Parameter names and semantics should be checked against kernel or distribution documentation. For example, root=UUID=... generally helps identify a filesystem by UUID rather than relying on device names that can change. However, the kernel can only mount root if the required drivers and components to access the device are ready.

## 4. Kernel loading: loading the operating system kernel

### 4.1. What is a kernel image?

A kernel image is a file containing the kernel code and data needed to boot the kernel on a specific architecture/platform. File names vary by system; for instance, on Linux you may see vmlinuz or Image. The file may be compressed and require the bootloader or a stub to decompress/prepare it according to convention.

The bootloader places the kernel image into memory at an appropriate location, prepares boot parameters and data structures, and transfers control. The kernel begins running in the initial environment defined by the platform; it does not immediately have all drivers, devices, and filesystems active.

### 4.2. Kernel initialization tasks

After receiving control, the kernel performs several architecture-dependent steps:

- Setting up CPU modes, page tables, and initial memory management.
- Initializing the scheduler, interrupt handling, and core data structures.
- Detecting or receiving information about the CPU, RAM, and hardware from firmware/bootloader.
- Initializing built-in drivers or drivers loaded later.
- Setting up subsystems such as block devices, buses, networking, and filesystems.
- Preparing the environment to run initramfs or the first init process.

Certain essential drivers must be available in the kernel image to access the device containing initramfs or the root filesystem. Other drivers can be loaded from initramfs or after the real root filesystem is mounted.

### 4.3. The kernel is not the entire operating system

The kernel manages resources and provides system interfaces. However, programs such as shells, the system manager, network services, login interfaces, and applications belong to user space.

You can picture it as:

~~~text
User space
  init / system manager
  system services, shells, applications
                 ▲
                 │ system calls / events
                 ▼
Kernel space
  scheduler, memory manager, VFS, drivers, network stack
                 ▲
                 │ hardware control
                 ▼
CPU, RAM, storage devices, network, I/O
~~~

The kernel can run and manage hardware before user services start. Once init begins, the system proceeds to bring up services and the full working environment.

## 5. Initial filesystem: initramfs and initrd

### 5.1. The problem to solve

Suppose the real root filesystem resides on an NVMe drive with LUKS encryption, containing an LVM logical volume inside, and finally an ext4 filesystem. To mount the real root, the kernel may need:

- PCIe/NVMe drivers to see the device.
- Device mapper drivers or tools to unlock LUKS.
- Tools to activate the LVM volume group.
- Filesystem drivers to mount ext4.
- Configuration or identifier information for the correct root device.

However, those tools and modules may reside **inside the very root filesystem that cannot yet be mounted**. This is a circular dependency problem: needing root to obtain the tools to access root.

**Initramfs** solves this problem by providing a minimal user-space environment in RAM containing the drivers, tools, and scripts needed to find, prepare, and mount the real root filesystem.

### 5.2. What is initramfs?

**Initramfs (initial RAM filesystem)** is an archive containing an initial filesystem, usually loaded into RAM by the bootloader alongside the kernel. The kernel extracts or sets up this content as the initial root filesystem and runs its initialization program (typically /init in the initramfs environment).

Its contents may include:

- Kernel modules needed for storage devices and filesystems.
- Device firmware if required.
- Minimal programs and libraries.
- Scripts or configuration to probe devices, unlock encryption, and activate RAID/LVM.
- Tools to locate the root filesystem, mount it, and switch to the real root.

Initramfs is typically generated according to the distribution's configuration, for example with initramfs-tools or dracut. Exact contents depend on the machine's hardware and configuration.

### 5.3. Are initramfs and initrd the same?

The two names are often mentioned together, but they have technical differences:

- **initrd (initial RAM disk):** a historical mechanism using a block device image in RAM; the kernel typically needed a filesystem driver and mounted that image.
- **initramfs:** the modern mechanism using a cpio archive extracted by the kernel into a rootfs in RAM, without needing to mount a separate block filesystem in the classic initrd manner.

In conversation and documentation, people sometimes loosely refer to the initial boot image as "initrd" even when it is actually initramfs. Check your distribution's format and mechanism when troubleshooting.

### 5.4. How initramfs works

~~~mermaid
flowchart TD
    A["Kernel receives initramfs"] --> B["Set up initial rootfs in RAM"]
    B --> C["Run /init in initramfs"]
    C --> D["Load required modules / firmware"]
    D --> E["Detect storage devices"]
    E --> F["Unlock encryption / activate RAID, LVM if needed"]
    F --> G["Locate root filesystem"]
    G --> H["Mount real root filesystem"]
    H --> I["Switch root to real filesystem"]
    I --> J["Run real init / PID 1"]
~~~

Not every machine needs all of these steps. A simple machine may only need to load a driver and mount root; machines using encryption, RAID, LVM, or network root require additional tools and configuration.

### 5.5. Switching from initramfs to the real root filesystem

Once initramfs has prepared the root filesystem, the system must switch from the temporary root in RAM to the real root. On Linux, the initramfs environment may use mechanisms such as switch_root or pivot_root depending on how user space is organized.

After switching, the init program on the real root filesystem is started (or the initramfs process executes `exec` into the real init according to its workflow). The real root filesystem is typically mounted at / and becomes the foundation for the remaining services.

Key points:

- Initramfs is an early initialization environment, typically short-lived.
- The real root filesystem contains the operating system's programs, libraries, configuration, and data.
- Init/PID 1 manages system services and processes once the kernel is ready.

Do not confuse /init inside initramfs with /sbin/init or systemd on the real root filesystem. They can be two different programs in two different environments and stages.

## 6. Root filesystem and the init/PID 1 process

### 6.1. What is the root filesystem?

The **root filesystem** is the root filesystem mounted at path / in the operating system's mount namespace. It provides the foundational directory tree, such as:

~~~text
/
├── bin/       essential programs (organization depends on distribution)
├── boot/      kernel, initramfs, and boot data
├── dev/       device nodes
├── etc/       system configuration
├── home/      user directories
├── lib/       essential libraries and modules (may be a symlink)
├── proc/      process/kernel information interface
├── root/      home directory of root
├── run/       runtime state
├── sys/       device/kernel information interface
├── tmp/       temporary files
├── usr/       shared programs, libraries, and data
└── var/       logs, caches, and variable data
~~~

This is a common layout on Linux; distributions may merge /bin with /usr/bin, /lib with /usr/lib, or organize things differently. /proc and /sys are typically virtual filesystems provided by the kernel, rather than regular data stored on disk.

The root filesystem can reside on a SATA drive, NVMe drive, USB device, encrypted volume, RAID, network, or a virtual storage layer. The way root is identified must match the boot environment.

### 6.2. Init and PID 1

Once the real root filesystem is ready, the kernel starts the init program as the first process in user space. On standard Linux, this process has PID 1.

Init is responsible for organizing the startup of system services and processes. Many modern distributions use **systemd** as the system manager; other systems may use SysV init, OpenRC, runit, or a custom solution.

With systemd, PID 1 reads unit configurations and orchestrates targets/services. Groups of tasks may include:

- Mounting remaining filesystems.
- Initializing devices and background services.
- Setting up networking.
- Starting logging, login management, and application services.
- Bringing the system to a multi-user or graphical state.

The kernel does not directly launch each desktop application or web server manually; init/the system manager orchestrates services in user space.

### 6.3. Mounting other filesystems

The root filesystem may initially be mounted read-only and then switched to read/write after checks or according to policy. Other filesystems such as /home, /var, /boot, network filesystems, or removable devices may be mounted in subsequent steps.

The /etc/fstab file on many Linux systems describes filesystems to mount and their options. systemd can generate mount units from this configuration. A wrong UUID, unavailable device, or damaged filesystem can cause boot to wait for a long time or drop into rescue mode, depending on configuration.

## 7. Secure Boot and the chain of trust during boot

### 7.1. Why is Secure Boot needed?

If an attacker replaces the bootloader or kernel with malicious code, the operating system can be compromised before user-space protections run. **Secure Boot** in UEFI helps verify signatures of EFI components against the firmware's trusted key policy.

A general flow may be:

1. Firmware holds configured trusted keys/certificates or signature databases.
2. Firmware verifies permitted EFI applications, such as a signed boot manager or bootloader.
3. The bootloader or subsequent verification mechanism checks the kernel and next components according to policy.
4. The verified kernel continues booting.

Chain-of-trust details vary across platforms, vendors, and configurations. Secure Boot does not automatically guarantee that every file in the root filesystem is safe; it primarily protects the boot path according to the configured components and policies.

### 7.2. Secure Boot is not disk encryption

These are two different goals:

- **Secure Boot:** verifies the validity/origin of boot components using signatures and trusted keys.
- **Full-disk encryption (FDE):** protects the confidentiality of stored data when a device is physically accessed or a drive is removed, using encryption and key management mechanisms.

A system can enable Secure Boot without encrypting data, or encrypt drives without Secure Boot. They can work together, for example when a verified bootloader runs and initramfs prompts to unlock the root volume.

### 7.3. Kernel modules and verification policy

On some Linux systems with Secure Boot, loading out-of-tree kernel modules may be subject to signature policies. If a module is not signed by a key trusted by the kernel, the kernel may refuse to load it or enter a restricted mode depending on configuration. This can affect GPU drivers, Wi-Fi drivers, or vendor modules.

Do not disable Secure Boot simply because of an error message without identifying the cause. First check the module, signature, trusted keys, kernel version, and distribution documentation.

## 8. Boot differences across operating systems

The concepts of firmware, boot manager, kernel, and root filesystem are widely useful, though the order and component names differ.

| Platform | General Boot Flow |
| --- | --- |
| **Linux on UEFI PC** | UEFI → EFI application/bootloader (e.g., GRUB) → kernel + initramfs → root filesystem → init/PID 1 |
| **Windows on UEFI PC** | UEFI → Windows Boot Manager → Windows OS Loader (winload.efi) → kernel and system components → system processes/services |
| **Linux on embedded devices** | Boot ROM/firmware → bootloader (often U-Boot) → kernel + device tree/initramfs depending on design → root filesystem → init |
| **Virtual machine** | Virtual firmware provided by hypervisor → guest bootloader → guest kernel → guest root filesystem → guest init |
| **Standard container** | Does not boot its own kernel; runtime creates an isolated process environment using the host kernel |

In Windows, the root filesystem concept is not organized along the same Unix/Linux model. Windows uses volumes and paths like C:\; its boot chain has its own components. Therefore, terms like "initramfs" or "PID 1" should be placed in the appropriate Linux/Unix context.

Containers typically do not have their own firmware, bootloader, and kernel inside the container. They launch processes in an isolated environment (namespaces, cgroups, separate root filesystem) while using the host kernel. This is an important distinction between containers and virtual machines.

## 9. Diagnosing boot issues by stage

When a machine fails to boot, the last displayed message often indicates how far the system progressed. Identify the failure boundary before changing configuration.

| Symptom | Possibly Related Stage | What to Check |
| --- | --- | --- |
| No display / no POST | Power, firmware, hardware | Power, RAM, monitor, beep codes / diagnostic LEDs |
| Firmware cannot find boot device | Firmware and boot configuration | Boot order, storage device, ESP, BootOrder, cables/connections |
| Bootloader not found or returns to firmware | ESP/MBR, boot entry, bootloader | UEFI entries, EFI files, boot partition, UEFI/legacy mode |
| GRUB shows menu but cannot find kernel | Bootloader and kernel file | Kernel path, /boot filesystem, GRUB configuration |
| Kernel starts running then reports root not found | Drivers/initramfs/root device | root= parameter, UUID, storage drivers, LUKS/LVM/RAID |
| Drops into initramfs shell | Initramfs environment | Has device appeared, filesystem errors, is root UUID correct |
| Kernel panic after mounting root or running init | Kernel/root filesystem/init | init binary, libraries, mount settings, kernel version |
| Machine enters rescue/emergency mode | Filesystem mounts/boot services | /etc/fstab, missing devices, filesystem errors, dependent units |

### 9.1. Some observation commands on Linux

The commands below mainly read state; permissions and available tools depend on the system.

~~~sh
# Check firmware mode and EFI information (if supported by the system)
test -d /sys/firmware/efi && echo "Booted in UEFI mode" || echo "Not booted in UEFI mode"

# View drives, partitions, filesystems, and UUIDs
lsblk -f

# View parameters received by the kernel
cat /proc/cmdline

# View current mounts
findmnt

# View logs of the current boot
journalctl -b

# View kernel messages from the current boot
dmesg
~~~

Some commands may require root privileges or be restricted by system policy. /proc/cmdline shows the parameters passed to the kernel; lsblk -f helps match devices and UUIDs; findmnt shows which filesystem is mounted where. These commands help gather evidence before editing the bootloader or mount configuration.

If the system enters an initramfs shell, available commands and tools can be very limited. Some initramfs environments provide commands such as blkid, ls, cat, or a BusyBox shell; do not assume every utility is present.

### 9.2. Example: root UUID mismatch

Suppose the bootloader passes:

~~~text
root=UUID=1111-2222
~~~

but the real filesystem has a different UUID. The kernel/initramfs may fail to locate the root device and report a timeout or drop into a rescue shell.

Analysis workflow:

1. Check the kernel command line via /proc/cmdline if you are in a Linux environment.
2. Use lsblk -f or blkid to view the UUIDs of existing filesystems.
3. Compare against the UUID configured in the bootloader or initramfs generation settings.
4. Check device drivers and unlock/activation steps if root resides on LUKS, LVM, or RAID.
5. Only update configuration after identifying the exact partition and having a recovery plan.

Do not change UUIDs by guessing; a machine with multiple filesystems or volumes can have complex names and relationships.

## 10. Creating and updating initramfs: operational principles

Initramfs is typically generated automatically when installing or updating a kernel. The tool depends on the distribution:

- Debian/Ubuntu commonly use initramfs-tools with commands such as update-initramfs.
- Fedora/RHEL and some other distributions commonly use dracut.
- Some systems use UKI or other kernel/initramfs packaging mechanisms.

Common example commands on some Debian/Ubuntu systems:

~~~sh
# List kernel images and initramfs in /boot
ls -lh /boot/vmlinuz* /boot/initrd.img*

# View installed kernel packages
dpkg -l 'linux-image*'
~~~

Commands that update initramfs or GRUB can alter boot state and must be used with the proper distribution, kernel version, boot partition, and administrative procedure. This lesson focuses on understanding and diagnosis; do not run configuration-modifying commands on a live machine without verifying the environment and having a recovery plan.

### Why does updating a kernel usually require updating initramfs?

A new kernel may require different modules or initialization configuration. An old initramfs may lack drivers to see the root device or tools to unlock volumes. Therefore, the kernel installation process typically builds a corresponding initramfs image, updates boot entries, and retains some older kernels so you can roll back if the new version has issues.

A machine can have multiple kernel versions installed simultaneously. The bootloader selects the default kernel or lets the user choose an older version from the menu. This is a useful recovery mechanism, though it does not replace backups and boot configuration management.

## 11. Applied scenarios

### Scenario A: Firmware sees the SSD but cannot boot Linux

**Observation:** UEFI lists the SSD in firmware setup, yet on reboot it reports no boot entry found.

**Analysis:** Firmware detecting storage hardware does not mean it found a valid EFI application. BootOrder/Boot#### may be wrong, the ESP may be missing the bootloader file, the entry may be lost, or the machine may be in a different UEFI/legacy mode than how it was installed.

**Approach:** verify boot mode, ESP, UEFI entries, and EFI files before reinstalling the OS. Do not rush to conclude the SSD is faulty.

### Scenario B: GRUB runs but the kernel cannot find root

**Observation:** The GRUB menu appears, the kernel begins booting, and then it reports it cannot find the root filesystem.

**Analysis:** Firmware and bootloader have already completed most of their work. The issue may lie in the root= parameter, UUID, missing drivers in initramfs, an unlocked/unopened encrypted device, or unactivated LVM/RAID volumes.

**Approach:** inspect the kernel command line, initramfs contents, and device visibility from a rescue environment.

### Scenario C: Root resides on the network

**Observation:** A machine without a local OS drive needs to mount root over the network.

**Analysis:** The kernel must have network drivers and initramfs must configure connectivity, addressing, routing, and the mechanism to locate the remote root before mounting it. This is why initramfs can contain network tools and specialized configurations.

**Approach:** verify NIC drivers, network link, DHCP or static IP settings, remote root protocol, and server services. Early network failures can prevent the kernel from finding root even when local storage hardware has no issues.

### Scenario D: After a kernel update, the machine only boots the old kernel

**Observation:** The new kernel appears in the menu but fails to mount root; the old kernel still runs normally.

**Analysis:** The new kernel may have driver incompatibility, missing modules in initramfs, incorrect boot configuration, or a regression. The fact that the old kernel works is useful evidence for isolating what changed.

**Approach:** boot the old kernel to collect logs, inspect the initramfs and modules of the new kernel, compare boot configurations, and update according to distribution procedures. Keep a working kernel until the new one is verified.

## 12. Self-check exercises

### Exercise 1: Order the stages

Order the following components in a typical UEFI Linux boot flow: init, firmware, kernel, bootloader, initramfs, root filesystem.

**Hint:** Firmware → bootloader → kernel → initramfs → real root filesystem → init/PID 1. The kernel and initramfs are loaded by the bootloader; initramfs helps locate and mount the real root.

### Exercise 2: Distinguish UEFI and GRUB

Is UEFI a Linux bootloader? What is the role of GRUB?

**Hint:** UEFI is a firmware interface and can provide a boot manager to select EFI applications. GRUB is a bootloader that can be loaded by firmware; GRUB reads configuration, loads the kernel/initramfs, and transfers control to the kernel.

### Exercise 3: Why is initramfs needed?

The root filesystem resides on a LUKS volume inside LVM. Why might the kernel need initramfs before mounting root?

**Hint:** The kernel needs drivers and tools to detect the device, unlock LUKS, activate LVM, and then mount the filesystem. Those components may not be built into the kernel image or available before the real root is mounted.

### Exercise 4: Initramfs or root filesystem?

An error occurs in the /init script of initramfs before the system mounts the real root. Which configuration should you inspect?

**Hint:** Inspect initramfs contents, modules, initialization scripts, the root= parameter, device detection, and unlock/activation steps. Do not start by fixing systemd services on the real root if the real init has not run yet.

### Exercise 5: Secure Boot and encryption

Does enabling Secure Boot mean data on the SSD is encrypted?

**Hint:** No. Secure Boot verifies boot components along a chain of trust; disk encryption protects stored data. The two mechanisms can work together, but they serve different purposes.

### Exercise 6: Diagnose from the last message

The machine displayed the GRUB menu, the kernel started running, and then it stopped at a message waiting for the root device. Is the firmware stage the first suspect?

**Hint:** No. Firmware successfully handed control to the bootloader, and the bootloader loaded the kernel. You should check the root parameter, initramfs, storage drivers, UUID, and encryption/RAID/LVM configuration.

## 13. Core terminology

| Term | Meaning |
| --- | --- |
| **Boot process** | Initialization chain from firmware to the operating system and user services |
| **Firmware** | Low-level software that initializes hardware and selects the boot component |
| **BIOS** | Traditional PC firmware model with a legacy boot flow |
| **UEFI** | Modern firmware interface supporting EFI applications and boot entries |
| **ESP** | EFI System Partition containing EFI applications and boot files |
| **Boot manager** | Component that selects a boot entry or boot device |
| **Bootloader** | Program that loads the kernel and required data |
| **Kernel image** | File containing operating system kernel code and data |
| **Kernel command line** | Boot parameters passed to the kernel |
| **Initramfs** | Initial filesystem in RAM supporting early initialization and mounting real root |
| **Initrd** | Historical RAM disk mechanism; the name is sometimes used loosely in practice |
| **Root filesystem** | The root filesystem mounted at / |
| **init / PID 1** | First user-space process, orchestrating system services |
| **Secure Boot** | Mechanism verifying boot components against a signature policy |
| **COW** | Copy-on-write; sharing pages until a party needs to write |
| **switch_root / pivot_root** | Mechanisms to switch root from the initial environment to the real filesystem |

Think of the boot process as **handing off responsibility layer by layer**: firmware prepares hardware and selects a boot application; the bootloader locates and loads the kernel; the kernel initializes the platform and runs initramfs; initramfs prepares devices and mounts the real root; init/PID 1 orchestrates user services. When diagnosing failures, identifying the last layer that operated successfully usually narrows down the cause much faster than changing multiple settings at once.

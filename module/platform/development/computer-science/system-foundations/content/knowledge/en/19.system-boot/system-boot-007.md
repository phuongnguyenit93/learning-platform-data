# Boot Logs, Rescue Modes, and Isolating Boot Failures

When powering on a machine, the system must pass through several stages before a user can log in: firmware initializes hardware, the bootloader selects a kernel, the kernel loads drivers and locates the root filesystem, and then the first initialization process brings services up to an operational state. Failures at each stage have different symptoms and different log sources. A machine that fails to reach the login screen is not necessarily a desktop issue; the cause may lie in firmware, the bootloader, initramfs, storage devices, mount configuration, or a system service.

To troubleshoot systematically, you need to understand the **boot sequence**, know where logs are recorded and whether they persist across reboots, distinguish **rescue mode**, **emergency mode**, and the **initramfs** shell, and isolate errors by stage. An important principle is to gather evidence first, identify the exact failing layer, make the smallest possible change, and re-verify after each change.

## 1. Boot stages of a Linux system

A Linux machine using UEFI or BIOS typically passes through the following main stages:

```mermaid
flowchart TD
    A[Power on] --> B[Firmware: POST, devices, boot order]
    B --> C[Bootloader: GRUB or systemd-boot]
    C --> D[Linux kernel + initramfs]
    D --> E[Discover devices and locate root filesystem]
    E --> F[Switch root / init]
    F --> G[PID 1: systemd or other init]
    G --> H[Targets and system services]
    H --> I[Login prompt / graphical session]
```

| Stage | Responsibility | Common Failure Symptoms |
| --- | --- | --- |
| Firmware (UEFI/BIOS) | POST, CPU/RAM/device initialization, selecting boot device | No POST, no boot device found, firmware messages |
| Bootloader | Reading config, selecting kernel and initramfs, passing kernel parameters | GRUB prompt, missing boot entry, error reading EFI/system partition |
| Kernel and initramfs | Kernel initialization, loading drivers, detecting storage, unlocking LUKS/LVM/RAID if needed | Kernel panic, root UUID not found, dropping into initramfs shell |
| Root filesystem and init | Mounting real root, switching root, launching PID 1 | `switch_root` failure, `/sbin/init` not found, root mount failure |
| User space/systemd | Mounting remaining filesystems, starting services and targets | Emergency mode, failed services, boot waiting on device or network |
| Login | Providing console or graphical session | Machine booted but no display manager/login |

Not every system shares this exact structure. Some use systemd-boot, GRUB, initramfs-tools, dracut, OpenRC, or another init. Nevertheless, dividing by stage remains useful for localizing failures.

## 2. Firmware, UEFI, and BIOS

Firmware is low-level software running before the operating system. It performs platform-level POST (Power-On Self-Test), initializes required devices, and chooses the boot path according to configuration.

### BIOS and UEFI

- **Legacy BIOS** usually looks for boot code in a device's boot sector and transfers control to the next-stage bootloader.
- **UEFI** reads EFI applications from the EFI System Partition (ESP), typically a FAT32 partition. Firmware stores boot entries and priority order in NVRAM.

On UEFI systems, you can inspect boot information with:

```bash
sudo efibootmgr -v
lsblk -f
findmnt /boot/efi
```

`efibootmgr` displays UEFI boot entries if the system booted in UEFI mode and the tool has permission to access firmware variables. Machines booted via Legacy BIOS may not provide this information.

### Secure Boot

Secure Boot checks signatures of boot components against a trust chain configured by firmware. An untrusted kernel, bootloader, or out-of-tree module may be rejected from loading. If an error appears immediately after installing a kernel or out-of-tree driver, check Secure Boot status and module signatures rather than assuming the filesystem is corrupted.

### Firmware logs

Firmware usually does not write logs into the Linux journal because Linux is not running yet. Some machines store event logs in firmware, UEFI variables, or a BMC/IPMI System Event Log (SEL). Servers with a BMC may support viewing logs using vendor management tools or `ipmitool sel list`; not every personal computer has a BMC or SEL.

If the machine fails before passing firmware or cannot find a boot device, Linux logs may not exist at all for that power-on attempt. Observe on-screen messages, firmware setup, and hardware logs if supported by the platform.

## 3. Bootloader and the kernel command line

A bootloader such as GRUB or systemd-boot allows selecting an OS/kernel, loading the kernel image and initramfs, and passing command-line parameters to the kernel.

Parameters can control:

- The device or UUID used as the root filesystem.
- Console mode and kernel log level.
- How initramfs unlocks LUKS, activates LVM/RAID, or locates the root device.
- Which systemd target to enter, such as rescue or emergency.
- Debug options for the kernel, initramfs, or systemd.

Once the kernel is running, you can inspect the parameters it received:

```bash
cat /proc/cmdline
```

If the machine fails to boot normally, the GRUB menu typically lets you select an older kernel or edit parameters for a single boot. You can temporarily remove `quiet`/`splash` to see more detailed messages, or add appropriate debug parameters. Changes made in the entry editor normally apply only to that single boot; how persistent configuration is saved depends on the bootloader and distribution.

## 4. Kernel and initramfs

The kernel initializes memory, the scheduler, drivers, and foundational subsystems. Before the real root filesystem can be mounted, the system may need a small environment called **initramfs** (initial RAM filesystem).

Initramfs commonly contains:

- Drivers needed to recognize storage controllers and filesystems.
- Tools to probe devices and UUIDs.
- Tools to unlock encryption such as LUKS.
- Tools to activate LVM or RAID.
- Scripts or a small init to prepare the root filesystem.

Once the root device is ready, initramfs switches to the real root filesystem using a mechanism such as `switch_root` or `pivot_root`, then runs the system init.

### Why does a machine drop into the initramfs shell?

Common causes include:

- The UUID in the kernel command line or boot config no longer exists.
- Storage drivers are missing from initramfs or failed to load.
- Encrypted devices are not unlocked or keys are missing.
- LVM volume groups or RAID arrays have not been activated.
- The root filesystem has errors or cannot be mounted.
- An older initramfs is incompatible with a new kernel/driver.

Inside an initramfs shell, the available command set can be very limited. Depending on the initramfs generator, commands such as `lsblk`, `blkid`, `lvm`, or `cryptsetup` may or may not exist. Rely on the error message and the tools actually present in that environment.

## 5. PID 1, systemd, and targets

After the real root filesystem is mounted and root switching completes, the kernel launches the first init process in user space, with PID 1. On many modern Linux distributions, PID 1 is systemd.

Systemd manages units such as services, mounts, sockets, timers, and targets. A **target** is a state grouping or collection of units with dependency relationships.

Common targets include:

| Target | Purpose |
| --- | --- |
| `sysinit.target` | Initializes basic system components, devices, and foundational mounts. |
| `basic.target` | Milestone where the basic system has been established. |
| `multi-user.target` | Text-based multi-user environment, typically with system services. |
| `graphical.target` | Graphical environment, typically pulling in `multi-user.target`. |
| `rescue.target` | Rescue environment with some basic services and an administrative shell. |
| `emergency.target` | Minimal environment for handling critical failures. |

The default target can be viewed with:

```bash
systemctl get-default
systemctl list-units --type=target
```

A machine may complete most of the boot process yet fail to reach `graphical.target` because the display manager fails. In that case, the kernel and root filesystem may still be functioning normally; diagnose the service/target instead of modifying the bootloader.

## 6. Boot log sources

There is no single log file containing the entire boot process. Each stage may emit information to a different location.

| Source | Contents | Limitations |
| --- | --- | --- |
| Firmware/bootloader screen | POST, boot entries, GRUB/UEFI messages | May not be saved once the screen disappears. |
| Kernel ring buffer | Kernel messages, drivers, devices, early mount errors | Bounded capacity; older entries can be overwritten or lost on reboot. |
| systemd journal | Kernel and user-space logs once journald is running | Logs may reside only in RAM if configured as volatile. |
| `/var/log/*` | Traditional logs or distro/service-specific logs | Location and contents depend on distribution, daemon, and configuration. |
| initramfs console | Messages about locating root device, unlocking encryption, activating volumes | May not be fully transferred into the main journal. |
| pstore/ramoops | Some panic/console logs preserved across reboots in dedicated memory | Requires kernel, firmware, and hardware support; not present on all machines. |
| Serial console/netconsole | Logs sent to another device or machine | Must be configured before the failure occurs. |
| BMC/firmware event log | Hardware, power, thermal, ECC, watchdog events | Available only on supported platforms and does not replace OS logs. |

Because logs can be scattered, identify the failing stage first when diagnosing and then choose the appropriate data source.

## 7. systemd journal and per-boot logs

On systems using systemd, `journalctl` is the primary tool for querying the journal.

```bash
journalctl -b
journalctl -b 0
journalctl -b -1
journalctl --list-boots
```

- `-b` or `-b 0`: logs from the current boot.
- `-b -1`: the previous boot.
- `--list-boots`: lists boot IDs still stored in the journal.

Each boot has its own boot ID. Using boot IDs helps distinguish logs across boots, especially when a machine has been rebooted multiple times during troubleshooting.

### Filtering by severity

```bash
journalctl -b -p warning
journalctl -b -p err
journalctl -b -p alert
```

Syslog priority levels include `debug`, `info`, `notice`, `warning`, `err`, `crit`, `alert`, and `emerg`. `-p warning` selects warning and higher severity; it does not select only exact warning entries.

### Viewing only kernel logs

```bash
journalctl -k -b
journalctl -k -b -1
```

`-k` restricts the query to kernel messages stored in the journal. To inspect a specific service:

```bash
journalctl -u NetworkManager.service -b
journalctl -u ssh.service -b -1
```

Unit names differ across distributions; use the system's actual service name.

### Viewing logs by time

```bash
journalctl -b --since "2026-11-29 08:00:00"
journalctl -b --since "10 minutes ago"
journalctl -b -o short-monotonic
```

The `short-monotonic` format displays relative time since boot start, useful when the system clock has not been synchronized via NTP or jumps during startup.

### Following logs live

```bash
journalctl -f
journalctl -u example.service -f
```

`-f` follows newly generated log entries, handy when restarting a service or reproducing an error.

## 8. Does the journal survive across reboots?

systemd-journald can store the journal in volatile or persistent mode.

- Volatile journals usually reside under `/run/log/journal` and are lost on reboot.
- Persistent journals usually reside under `/var/log/journal` and can retain logs across reboots.
- With `Storage=auto`, systemd-journald usually uses persistent storage if `/var/log/journal` exists; otherwise, the journal may remain in volatile storage.

Checking disk usage and directories:

```bash
journalctl --disk-usage
ls -ld /var/log/journal /run/log/journal
```

To enable persistent storage on systems supporting systemd-journald, an administrator can create the journal directory and configure `Storage=persistent` in `/etc/systemd/journald.conf` or an appropriate drop-in config file, then restart journald per distro procedures. Ensure the filesystem holding `/var/log` has free space and proper ownership.

Do not assume `journalctl -b -1` always has data. If the prior journal resided only in `/run`, the reboot erased it. When investigating boot failures, enable persistent logging before the failure occurs.

### Log limits and protection

Journals may be size-limited or pruned by retention policies. Logs can also contain hostnames, usernames, paths, device details, and occasionally sensitive data logged improperly by applications. Restrict read permissions and avoid sending entire logs externally without screening for sensitive data.

## 9. Kernel ring buffer and dmesg

The kernel writes many messages to its ring buffer. `dmesg` reads that buffer:

```bash
dmesg
dmesg -T
dmesg --level=err,warn
dmesg -w
```

- `dmesg -T` attempts to convert timestamps to human-readable time; wall-clock timestamps may be inaccurate if the system clock changed.
- `--level=err,warn` filters error and warning levels on `dmesg` versions supporting this option.
- `-w` follows new messages.

The ring buffer has a finite size. With heavy logging, older messages can be overwritten. `dmesg` after a reboot is not a historical archive of previous boots; to view old kernel logs, use a persistent journal or another log source.

Some systems restrict read access to `dmesg` via `kernel.dmesg_restrict`. If you encounter `Operation not permitted`, use appropriate privileges or query the journal; do not disable security restrictions merely for convenience when reading logs.

## 10. systemd-analyze and boot timing

If the system booted far enough to run systemd, you can use:

```bash
systemd-analyze time
systemd-analyze blame
systemd-analyze critical-chain
systemd-analyze plot > boot.svg
```

- `time` summarizes firmware, loader, kernel, and user-space timings if the platform provides those milestones.
- `blame` lists how long units spent in the activating state; it does not by itself prove a unit caused the entire boot to slow down.
- `critical-chain` shows the dependency chain affecting target milestones; it is more useful for understanding sequential dependencies.
- `plot` generates a timeline diagram showing which units ran in parallel or sequentially.

A service with a long startup time does not necessarily sit on the critical path. If it runs in parallel with other units and finishes before the target needs it, it may not extend total boot time.

## 11. Rescue mode and emergency mode

In systemd, `rescue.target` and `emergency.target` both provide repair environments, but with different levels of minimalism.

### Rescue mode

`rescue.target` brings the system into a single-user maintenance environment with some basic components initialized. Local filesystems are usually already mounted; some basic services may be active. This environment is suitable when you need to:

- Fix service configurations or boot targets.
- Check `/etc/fstab` and mounts.
- Disable a service causing boot hangs.
- Recover network configuration or packages at the user-space level.

You can instruct systemd to switch targets from a running system:

```bash
sudo systemctl isolate rescue.target
```

This command changes system state and may stop services not belonging to the rescue target. Execute it only with administrative privileges, an understanding of its impact, and console/recovery access.

### Emergency mode

`emergency.target` is a more minimal environment, used when rescue mode cannot be entered or very early problems must be inspected. Many services and additional mounts are not started; the root filesystem may be read-only. It is useful when errors in `sysinit.target`, mounts, or dependencies prevent even the rescue target from being reached.

```bash
sudo systemctl isolate emergency.target
```

In the emergency shell, check mount status before editing files. If root is read-only, do not automatically remount read-write before identifying the cause.

### Comparison

| Feature | Rescue mode | Emergency mode |
| --- | --- | --- |
| Goal | Basic system maintenance | Minimal, very early troubleshooting |
| User-space components | Some basic components running | Fewer dependencies and services |
| Filesystems | Local filesystems usually mounted | May only have minimal root, often read-only depending on boot path |
| When to use | User-space service/target or config errors | Early mount/init or system dependency failures |
| Tools | Additional initialized system utilities may be available | Available tools may be very limited |

Details depend on the distro and unit configurations. Do not treat rescue and emergency as two names for the exact same environment.

## 12. Entering rescue or emergency mode from the bootloader

If the system cannot reach normal user space, you can use the bootloader menu to tell systemd to boot into a repair target.

With GRUB, you can usually:

1. Open the GRUB menu (you may need to hold or press the menu-display key depending on configuration).
2. Highlight the kernel entry to boot and enter temporary edit mode.
3. Locate the line beginning with `linux` or `linuxefi`.
4. Append one of the following parameters at the end of the line:

```text
systemd.unit=rescue.target
```

Or:

```text
systemd.unit=emergency.target
```

5. Boot using the key combination shown by GRUB, typically `Ctrl+X` or `F10`.

This parameter instructs systemd to boot into the corresponding target. If the failure happens before systemd runs—for example, initramfs cannot find the root filesystem—systemd target parameters may not help; in that case, an initramfs shell or live/rescue media is needed.

Some distributions provide dedicated recovery menu entries. Menu names and parameter editing steps differ across GRUB, systemd-boot, and vendor bootloaders.

## 13. Initramfs shell differs from systemd rescue shell

This is a critical distinction when isolating failures:

- **Initramfs shell:** runs before the real root filesystem is mounted and root is switched. Used to fix root-device discovery, unlock LUKS, activate LVM/RAID, or mount root.
- **Systemd rescue shell:** runs after the kernel has switched to the real root filesystem and systemd manages user space. Used to fix services, configuration, mounts, and targets.
- **Systemd emergency shell:** minimal user-space environment, typically entered when an early initialization step fails or via a boot parameter.
- **Live/rescue media:** an independent operating system booted from USB/network that can mount the failing machine's filesystems for offline inspection.

With dracut, parameters such as `rd.break` or `rd.shell` can drop an administrator into a shell at initramfs milestones. Specific break points can be specified, such as `rd.break=pre-mount` or `rd.break=pre-pivot`, depending on version. With initramfs-tools on Debian/Ubuntu, the `break=` parameter has different semantics and locations. Consult the exact initramfs generator documentation for your distro.

## 14. Collecting logs when boot does not complete

If boot fails before the root filesystem's journald becomes active, the main journal may lack critical logs. Additional collection methods include:

### Removing quiet/splash

Temporarily remove `quiet` or `splash` from the kernel command line to observe kernel and initramfs messages on the console.

### Increasing kernel log level

Parameters like `loglevel=` or `ignore_loglevel` can display more kernel messages. Specific levels and output depend on kernel console configuration.

### Serial console

Servers or embedded devices can output logs to a serial console. An example kernel parameter looks like:

```text
console=ttyS0,115200n8
```

You must use the right serial device, baud rate, and receiver configuration. A serial console is useful when the local display shows nothing or the machine boots remotely.

### Early console

`earlycon` can help display very early kernel logs before full console drivers initialize. Syntax depends on hardware and firmware; incorrect usage may produce no output.

### pstore and ramoops

Some platforms configure pstore/ramoops to preserve panic or console logs across reboots. You can check:

```bash
mount | grep pstore
ls -l /sys/fs/pstore
```

If `systemd-pstore` is present, data may be archived in a location such as `/var/lib/systemd/pstore/`. Not every kernel or piece of hardware supports this; pstore also has capacity and retention limits.

## 15. Symptom-based isolation workflow

Instead of trying to fix multiple components at once, identify the last stage that completed.

| Symptom | First Suspect Layer | Evidence to Collect |
| --- | --- | --- |
| No POST or machine shuts off immediately | Power supply, motherboard, RAM, CPU, thermals | Firmware/BMC event logs, POST codes, hardware checks |
| Firmware reports no boot device | Boot order, ESP, storage drive | UEFI boot entries, disk detection, ESP status |
| GRUB prompt or missing kernel entry | Bootloader/config/partition | Screen capture, GRUB config, EFI entries, boot filesystem |
| Very early kernel panic | Kernel, initramfs, drivers, hardware | Console, `pstore`, serial logs, kernel version |
| Drops into initramfs shell | Root UUID, storage driver, LUKS/LVM/RAID | `/proc/cmdline`, `blkid`, `ls`, initramfs logs |
| Enters emergency mode | `fstab`, filesystem, mount units, sysinit dependencies | `journalctl -xb`, `systemctl --failed`, `findmnt` |
| Multi-user boots but no GUI | Display manager, GPU driver, graphical target | `systemctl status display-manager`, service journal |
| Very slow boot | Device timeout, network mount, service dependencies | `systemd-analyze`, journal with monotonic time |

A single symptom can have multiple causes. The table above only helps pick where to start investigating; it does not replace evidence.

## 16. Reading the journal to find boot errors

An initial workflow on a machine that successfully booted:

```bash
# List boots stored in the journal
journalctl --list-boots

# View warnings/errors of the current boot
journalctl -b -p warning

# View kernel logs of the current boot
journalctl -k -b

# View logs of the previous boot if the journal is persistent
journalctl -b -1

# View failed units
systemctl --failed
```

Finding logs near the end of the previous boot:

```bash
journalctl -b -1 -o short-monotonic
journalctl -b -1 -p err
```

When a service fails:

```bash
systemctl status example.service
journalctl -u example.service -b
systemctl cat example.service
```

`systemctl status` usually shows the most recent status and a snippet of logs; `journalctl -u` shows a fuller history. `systemctl cat` displays the unit and applied drop-ins, helpful when settings are overridden.

## 17. Isolating `/etc/fstab` and mount errors

An incorrect entry in `/etc/fstab` can cause boot to wait on a nonexistent device or drop into emergency mode.

Common causes:

- UUID or LABEL changed after replacing a drive/partition.
- Typo in the mount point or filesystem type.
- Network device not yet ready.
- Invalid mount options.
- Optional device missing `nofail` or an appropriate timeout.
- Filesystem needs checking/repair before mounting.

Inspection commands:

```bash
cat /etc/fstab
lsblk -f
blkid
findmnt --verify --verbose
systemctl status local-fs.target
systemctl --failed
```

`findmnt --verify` checks syntax and resolution of certain details in fstab; it does not prove every device will always be ready during an actual boot.

If a mount is optional and should not block boot when the device is absent, consider `nofail` alongside an appropriate timeout. Do not add `nofail` indiscriminately to the root filesystem, filesystems containing mandatory application data, or mounts that services depend on; doing so can leave the system booting with missing data.

After editing configuration, verify again with `findmnt --verify --verbose` and test mounting appropriately before rebooting. Keep a backup of the old configuration and change only the relevant line.

## 18. Isolating root UUID, LUKS, LVM, and RAID failures

When initramfs cannot find the root filesystem, check layers in order:

1. View the kernel command line with `cat /proc/cmdline` if the shell has `/proc`.
2. List devices and filesystems with `ls`, `blkid`, or `lsblk -f` if available.
3. Compare `root=UUID=...` against actual UUIDs.
4. If root is encrypted, check whether the LUKS device is unlocked and the key is correct.
5. If root is on LVM, check whether the volume group and logical volume have been activated.
6. If using RAID, check whether the array is assembled and check member status.
7. Check whether storage/controller drivers are loaded in initramfs.

Tools that may exist in initramfs:

```bash
cat /proc/cmdline
blkid
ls /dev/disk/by-uuid
ls /dev/mapper
```

Not every initramfs includes all commands. If the environment is too limited or complex operations are needed, use rescue media with the proper tools and mount the correct volumes.

## 19. Kernel regressions and out-of-sync initramfs

If errors began immediately after updating a kernel or driver, try booting an older kernel from the bootloader menu. If the older kernel boots successfully, the problem is likely tied to the new kernel, modules, firmware, or the corresponding initramfs.

Check:

```bash
uname -r
ls -lh /boot
```

`uname -r` reports the currently running kernel, not the kernel that failed on the previous boot. Record the version from the boot menu or logs before testing.

Initramfs may need regeneration if modules or new storage configurations are missing. Tools vary by distro, such as `update-initramfs` on Debian/Ubuntu or `dracut` on Fedora/RHEL. Do not blindly run initramfs regeneration commands before identifying the exact kernel, boot layout, and system tool.

If the failure involves an out-of-tree kernel module, check Secure Boot, module signatures, DKMS/build status, and compatibility with the chosen kernel.

## 20. Failed services and unreached boot targets

When the system reaches user space yet boot does not complete, inspect failed units and dependencies:

```bash
systemctl --failed
systemctl status example.service
journalctl -u example.service -b -p warning
systemctl list-dependencies multi-user.target
```

Not every failed unit blocks boot. An optional service may fail while the default target is still reached. Check whether the unit lies on a mandatory dependency path.

If the error appeared after installing or modifying a service:

1. Read the full error message in the journal.
2. Run `systemctl cat` to inspect the unit and drop-ins.
3. Check user/group, file permissions, environment variables, paths, and dependencies.
4. Check network ports or resources required by the service.
5. Fix one cause, run `systemctl daemon-reload` if the unit file changed, and restart the unit.
6. Verify status and logs after restarting.

Do not disable services wholesale just to boot faster; doing so can mask failures or break dependent functionality.

## 21. Safe filesystem repair

Filesystem errors can prevent root or data volumes from mounting. Before repairing, identify the exact filesystem, filesystem type, mount state, and data criticality.

Principles:

- Do not run filesystem repair tools on a mounted filesystem; use online check/repair mechanisms only when filesystem documentation explicitly confirms support for that case.
- For the root filesystem, you usually must boot from rescue/live media or an appropriate initramfs environment to unmount it before repairing.
- Identify the exact device by UUID, `lsblk -f`, `blkid`, and LUKS/LVM/RAID mappings; never guess `/dev/sda1`.
- Back up critical data or create a suitable snapshot before operations that may alter metadata.
- Use the tool matching the filesystem. For example, ext4 uses `e2fsck`; XFS uses `xfs_repair` per XFS guidance; Btrfs has its own tools and procedures.
- Read output and stop if the tool reports the wrong device, that it is mounted, or severe hardware errors.

`fsck` is a frontend that invokes a checker per filesystem type; it does not mean all filesystems are repaired the same way. In particular, never use aggressive repair flags or direct write operations without understanding the consequences.

After repairing, re-check the filesystem, mounts, and kernel logs. If I/O errors or bad sectors persist, investigate the storage hardware; repairing a filesystem cannot fix failing hardware.

## 22. Recovering from live/rescue media

If the system cannot enter the initramfs shell or rescue target, booting from USB/DVD/network rescue media can provide an independent environment.

General workflow:

1. Select the boot device from the firmware menu.
2. Boot a live/rescue environment matching the architecture and filesystems.
3. Identify disks, partitions, LUKS, LVM, and RAID using `lsblk -f`, `blkid`, and corresponding tools.
4. Mount the filesystem to inspect at a dedicated mount point without overwriting data.
5. Back up critical logs/configs before modifying anything.
6. If chroot is needed to repair the bootloader, initramfs, or packages, mount auxiliary filesystems properly such as `/dev`, `/proc`, `/sys`, and `/run` per distro instructions.
7. Fix the exact failing layer, re-verify configuration, unmount cleanly, and reboot.

Chroot does not automatically create a complete boot environment. If the wrong root is mounted or the ESP/boot partition is omitted, bootloader/initramfs update commands may write to the wrong location. Verify the layout before running repair tools.

## 23. Practical scenarios

### Scenario A: Emergency mode after adding a drive

The machine enters the emergency shell immediately after adding an entry to `/etc/fstab`.

Isolation:

1. Run `journalctl -xb` to see which mount unit or local-fs dependency failed.
2. Check `systemctl --failed` and `systemctl status local-fs.target`.
3. Compare the UUID in `/etc/fstab` against `blkid`.
4. If the UUID is wrong, fix the exact entry or handle optional devices per operational requirements.
5. Verify with `findmnt --verify --verbose`, then test mounting.
6. Reboot and confirm mounts/services work.

Do not delete all fstab entries or add `nofail` to every mount; fix the specific failing device.

### Scenario B: Dropping into initramfs after a kernel update

The new kernel cannot find the root filesystem, while the old kernel boots fine.

Isolation:

1. Record the new and old kernel versions.
2. Check `root=UUID` in `/proc/cmdline` if available.
3. Check whether storage devices, LUKS/LVM, and drivers appear in initramfs.
4. Compare the new initramfs with the current storage configuration.
5. Boot the old kernel to restore service temporarily.
6. Regenerate initramfs for the new kernel using the proper distro tool after identifying the cause.

### Scenario C: Boots completely but no graphical interface

The machine shows a console login, yet the desktop does not appear.

Isolation:

1. Check `systemctl get-default`.
2. Check `systemctl status display-manager`.
3. Read `journalctl -u display-manager -b`.
4. Check GPU drivers, display server configuration, and filesystem free space.
5. If multi-user.target works, troubleshoot the display manager/drivers instead of modifying the bootloader.

### Scenario D: Slow boot due to network mount

The machine waits a long time before login because an NFS mount is not ready.

Isolation:

1. Run `systemd-analyze critical-chain`.
2. Find the `.mount` or `.automount` unit in the journal.
3. Check DNS, routes, network-online target, and the NFS server.
4. Determine whether the mount is mandatory for boot; only use `nofail`, automount, or different timeouts if the application accepts that behavior.

## 24. Establishing logging and recovery procedures before incidents happen

Investigative capability relies heavily on advance preparation:

- Enable persistent journal if logs must be inspected across reboots.
- Maintain appropriate retention and ensure the log filesystem has capacity.
- Configure serial console or remote console for critical servers.
- Check pstore/ramoops if supported by hardware.
- Record kernel versions, bootloader, initramfs tools, and storage layout.
- Keep rescue media tested for bootability and disk detection.
- Keep copies of critical configs such as fstab, bootloader entries, and encryption configuration in a safe place.
- Maintain an out-of-band console access procedure for remote servers.
- Periodically test backups and recovery procedures instead of waiting until a machine fails to boot.

Logs are only valuable when accessible at the right time, equipped with timestamps/boot IDs for correlation, and not lost immediately upon reboot.

## 25. Security when using rescue mode and sharing logs

Rescue shells often grant high administrative privileges. Anyone with console access can read data, modify boot configuration, or alter accounts depending on how the system is protected. Therefore:

- Protect firmware setup with a password and restrict booting from external devices where appropriate.
- Use full-disk encryption when the threat model requires protecting data upon physical device loss.
- Restrict access to consoles and rescue media.
- Do not leave a rescue shell open on unattended servers.
- Review logs before sharing externally; scrub tokens, session IDs, internal addresses, or personal data if unnecessary.
- After repairs, exit rescue mode, verify the normal target, and ensure no temporary accounts/keys added during recovery remain.

## 26. Common misconceptions

- **"Every boot error is in the journal."** Firmware and the bootloader run before journald; initramfs may also not transfer all logs into the main journal.
- **"`journalctl -b -1` always shows the previous boot."** Only when the previous boot's journal was stored persistently and has not been pruned.
- **"Rescue mode and emergency mode are the same."** Rescue provides a fuller basic environment; emergency is minimal and used for early/severe failures.
- **"The initramfs shell is the systemd emergency shell."** Initramfs runs before the real root filesystem; the emergency target belongs to user space after systemd is running.
- **"One failed unit always fails the boot."** Optional units can fail while the default target is still reached.
- **"`systemd-analyze blame` tells you the exact cause of a slow boot."** You must cross-check dependencies and the critical chain; activating duration does not automatically equal impact on total boot time.
- **"You can run fsck on a mounted root."** Filesystem repair tools usually require an unmounted filesystem; operating on an active filesystem can corrupt data.
- **"Adding `nofail` fixes a mount error."** It changes whether mounting blocks boot, but can allow services to start while required data is unavailable.
- **"Regenerating initramfs always fixes root-device errors."** Only helpful if the cause is initramfs contents; inspect drivers, UUIDs, LUKS/LVM/RAID, and config first.
- **"Booting an old kernel means the disk is failing."** It may be a kernel/module/initramfs regression or Secure Boot; compare logs and versions.

## 27. Self-check exercises

### Exercise 1: Choosing a log source

The machine cannot find a boot device and stops in firmware before GRUB appears. Where can you look for information?

**Solution:** Check firmware setup, boot order, UEFI boot entries, storage device status, and firmware/BMC event logs if present. The Linux journal may not have been created yet for that boot.

### Exercise 2: Viewing the previous boot

The machine rebooted after an incident. Which command shows logs from the previous boot if the journal is stored persistently?

**Solution:** `journalctl -b -1`; use `journalctl --list-boots` to verify the boot ID is still present in the journal.

### Exercise 3: Distinguishing initramfs and emergency

The machine reports it cannot find the root UUID and drops to a shell before any systemd prompt. Which environment is this?

**Solution:** This is usually the initramfs shell, before the real root filesystem is mounted and switched. Check the kernel command line, UUID, storage drivers, and LUKS/LVM/RAID.

### Exercise 4: Emergency mode caused by fstab

After adding a mount to `/etc/fstab`, the machine enters emergency mode. What should you check first?

**Solution:** Check `journalctl -xb`, `systemctl --failed`, `systemctl status local-fs.target`, match UUIDs with `blkid`, and check syntax with `findmnt --verify --verbose`.

### Exercise 5: Slow boot

`systemd-analyze blame` shows a service taking 40 seconds. Can you conclude that service slowed down total boot by 40 seconds?

**Solution:** No. Check `systemd-analyze critical-chain` and dependencies to see whether the service lies on the critical path or ran in parallel.

### Exercise 6: Filesystem repair

The root filesystem is mounted read-write yet shows corruption warnings. Should you run repair tools directly on that mount?

**Solution:** No. Identify the filesystem type and boot into an appropriate environment to unmount it before running repair tools per the filesystem's guidance.

## Takeaways

- Boot passes through firmware, bootloader, kernel/initramfs, root filesystem, PID 1/systemd, services/targets, and login; identifying the last completed stage narrows the cause.
- Firmware and bootloader can fail before the journal is active; use firmware screens, UEFI/BMC logs, serial consoles, or separate log sources.
- `journalctl -b`, `-b -1`, `--list-boots`, `-k`, and `-u` query logs by boot, kernel, and service; past boot logs require a persistent journal.
- `dmesg` reads the current kernel ring buffer; the buffer is finite and does not replace historical log storage.
- `systemd-analyze critical-chain` helps reveal dependencies along the boot path; `blame` shows only one view of unit activating durations.
- Rescue target provides a basic maintenance environment; emergency target is more minimal; the initramfs shell runs before the real root filesystem.
- Errors with `fstab`, UUIDs, storage drivers, LUKS/LVM/RAID, initramfs, and services must be checked at the right stage.
- Persistent logging, serial consoles, and pstore should be prepared before incidents if high investigative capability is needed.
- Repair filesystems only after identifying the exact device, filesystem type, and mount state; unmounting before repair is usually required.
- Gather evidence, make small changes, verify after each step, and protect rescue shells/logs for safe recovery.

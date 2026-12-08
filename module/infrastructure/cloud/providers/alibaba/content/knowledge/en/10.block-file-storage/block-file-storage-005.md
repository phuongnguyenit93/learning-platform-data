# Expanding Disk Capacity and Filesystems on Alibaba Cloud ECS

> **Chapter:** Block and File Storage  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Context:** Operating Java/Spring Boot applications on Alibaba Cloud alongside ECS, VPC, OSS, RDS, containers, and managed services. This lesson focuses on how to **safely expand cloud disks and filesystem space**, from Alibaba Cloud control-plane operations to the steps inside Linux/Windows, including data verification, monitoring, and cost.

## 1. Problem: Disk Expanded in Console Yet Application Still Reports Full

An ECS instance running `order-service` writes logs and temporary processing files under `/data`. During peak hours, writes fail:

```text
java.io.IOException: No space left on device
```

The infrastructure team increased the cloud disk from 40 GiB to 80 GiB in the Alibaba Cloud Console, yet `df -h /data` on the machine still shows roughly a 40 GiB filesystem. This is a common misconception: **expanding a cloud disk** and **expanding a filesystem** are two operations at two distinct layers.

An ECS instance may see a larger disk while the partition still keeps its old size; even after expanding the partition, an ext4 or XFS filesystem may not yet use the newly added space. If LVM sits in between, the **physical volume (PV)** and **logical volume (LV)** must also be resized.

This lesson answers:

1. How do cloud disks, partitions, LVM, and filesystems differ?
2. What must be checked before expanding a disk to avoid targeting the wrong device?
3. How are ext4 and XFS filesystems expanded on Linux ECS?
4. How do you handle ECS instances using LVM, no partitions, or Windows Server?
5. When can expansion be performed online, and when is maintenance/reboot needed?
6. How should snapshots, backups, rollback, monitoring, and costs be prepared?
7. For a Spring Boot application, how do you verify the app can actually write data after expansion?

**Learning outcome:** learners can map the storage layers, select the right operational branch, execute a safe lab on a non-critical data disk, verify capacity and data integrity, and design production ECS operations.

**Scope and limitations:** the steps below are **technical examples**, not commands to apply blindly to every ECS instance. Devices, partition styles, filesystems, online expansion support, capacity limits, OS prerequisites, fees, and resize workflows depend on the Alibaba Cloud disk type, instance, image, and Region. Verify against official documentation at execution time.

## 2. Five Layers From Cloud Disk to Java Application

```mermaid
flowchart TD
    A["Alibaba Cloud ECS Cloud Disk\nExample: 80 GiB"] --> B["Block device in guest OS\nExample: /dev/vdb"]
    B --> C["Partition table / partition\nExample: /dev/vdb1"]
    C --> D["LVM if used\nPV → VG → LV"]
    D --> E["Filesystem ext4 / XFS\nExample: /data"]
    E --> F["Java/Spring Boot application\nLogs, temp files, uploads"]
```

Not every system has all five layers. Simpler structures exist:

```text
Cloud disk 80 GiB
  └── /dev/vdb (block device)
        └── ext4 filesystem directly on /dev/vdb
              └── mounted at /data
```

Or partitioned without LVM:

```text
Cloud disk 80 GiB
  └── /dev/vdb
        └── /dev/vdb1
              └── XFS filesystem
                    └── mounted at /data
```

Or using LVM:

```text
Cloud disk 80 GiB
  └── /dev/vdb
        └── /dev/vdb1
              └── LVM PV
                    └── volume group vgdata
                          └── logical volume lvapp
                                └── ext4 mounted at /data
```

**Principle:** when expanding one layer, never assume upper layers automatically pick up the added space.

| Layer | What Must the Administrator Do? | Tools or Places to Inspect |
| --- | --- | --- |
| Cloud disk | Increase allocated capacity on Alibaba Cloud | ECS Console/API/IaC, disk ID, task status |
| Guest block device | Confirm OS sees the new size | `lsblk`, `blockdev`, Windows Storage tools |
| Partition | Extend partition into free space if partitioned | `growpart`/`parted`, Windows partition tools |
| LVM | Resize PV then LV if using LVM | `pvs`, `vgs`, `lvs`, `pvresize`, `lvextend` |
| Filesystem | Grow filesystem metadata/structures to use extra blocks | `resize2fs` for ext4, `xfs_growfs` for XFS |
| Application | Verify mount, permissions, space, and write capability | `df -hT`, `findmnt`, Spring Boot logs and health |

### 2.1. Disk capacity is not identical to usable space

An 80 GiB disk usually does not yield exactly 80 GiB of *available space* on the filesystem because of partition overhead, filesystem metadata, reserved blocks, existing files, and potential quotas. `df -h` reports capacity from the filesystem's view; `lsblk` shows devices/partitions; `du` measures file sizes within a path.

Also distinguish **GB** (decimal) from **GiB** (binary) and tool rounding differences. Do not treat a few hundred MiB difference from the Console figure as proof that the system failed to recognize the expansion.

## 3. Choosing the Right Resource Type: ECS Cloud Disk, NAS, or OSS?

The chapter is named **block and file storage**, yet expansion mechanics differ across services.

| Storage Type | How Does It Attach to the App? | How Is It Expanded? |
| --- | --- | --- |
| **ECS cloud disk (block storage)** | Guest OS sees a block device; partitions, filesystems, and mounts created locally | Expand disk via ECS, then grow partition/LVM/filesystem inside guest if needed |
| **Alibaba Cloud NAS (file storage)** | Mounted via NFS/SMB or supported mechanism; multiple machines access concurrently | Depends on NAS capacity/quotas and product model; **never** run `growpart`/`resize2fs` on clients |
| **Object Storage Service (OSS)** | Object keys/buckets via SDK/API, not a standard block device | No partitions or filesystem expansion; manage objects, quotas/policies/lifecycles, and cost |
| **RDS managed database storage** | Database endpoint managed by Alibaba Cloud | Resize storage via the RDS service; do not SSH into DB hosts to run ECS disk commands |
| **Local/ephemeral disk** if instance has one | Storage device tied to instance/hardware lifecycle | Limits, data persistence, and expansion differ from cloud disks; check instance type |

In the lab examples, we work with an **ECS cloud data disk** hosting a Linux filesystem. If the data is truly shared files across multiple ECS instances, evaluate NAS; if it is images/documents uploaded via Java SDK, OSS is usually better than endlessly growing disks to hold objects. Never place sole copies of business data on local disks without durability guarantees.

### 3.1. System disk and data disk

- **System disk:** contains the OS, root filesystem, bootloader, and related partitions. Improper expansion can prevent booting or fail to grow the root filesystem.
- **Data disk:** commonly used for `/data`, `/srv`, logs, or application data. Easier to build safe labs with a separate data disk.
- **Cloud disk snapshot:** point-in-time block-state capture per service capabilities; aids recovery, though it does not replace an application data backup strategy.

When a system has both a root disk and data disks, select the exact **disk ID in the Console** and correlate it with the real block device inside the OS. Never assume the device based solely on `/dev/vdb`: names vary by instance, image, driver, and boot order.

## 4. Before Expanding: Verify the Root Cause of Space Exhaustion

Not every file-write failure comes from running out of total blocks.

### 4.1. Check filesystem and inodes

On Linux ECS:

```bash
# View capacity, filesystem type, and mount paths
df -hT
df -hT /data

# Check inodes: inodes can run out even when GiB remain free
df -i /data

# Device and filesystem tree: read-only, makes no changes
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
lsblk -f

# Where does the real mount point go?
findmnt -T /data -o TARGET,SOURCE,FSTYPE,OPTIONS

# Largest directories on the same filesystem (use sudo if lacking permissions)
sudo du -xhd1 /data | sort -h
```

`lsblk -o ...MOUNTPOINTS` works on many modern `util-linux` versions, whereas older images use `MOUNTPOINT`. If the command reports an unknown column, run `lsblk -f` or inspect command help.

Hypothetical sample output:

```text
NAME       SIZE TYPE FSTYPE MOUNTPOINTS
vda         60G disk
├─vda1       1G part ext4   /boot
└─vda2      59G part xfs    /
vdb         40G disk
└─vdb1      40G part ext4   /data
```

This shows `/data` is mounted from `/dev/vdb1`, not root `/dev/vda2`. Real output, however, may use `nvme...`, `vd...`, LVM `dm-...`, or an unpartitioned filesystem.

### 4.2. False disk-full scenarios

| Symptom | Other Cause to Check | Effect of Expanding Disk |
| --- | --- | --- |
| `df -h` 100% | Actual data or log growth | Helps if long-term growth is also addressed |
| `df -i` 100% | Inode exhaustion from too many small files | Increasing capacity may not suffice; address file/inode count |
| `df` full yet `du` much smaller | Deleted files still held open by processes, reserved blocks, hidden mounts | Find root cause; growing disk only masks symptoms |
| `Permission denied` | Unix/ACL/SELinux/AppArmor permissions | Growing disk does not fix permissions |
| `Read-only file system` | Filesystem remounted read-only, I/O error, or policy | Investigate filesystem health; do not only resize |
| `Disk quota exceeded` | User/project quota | Adjust quotas/policies, not necessarily disk size |
| Java heap OOM | Insufficient RAM/heap | Expanding cloud disk does not resolve |
| OSS upload fails 403 | RAM/bucket policy or bad request | Growing ECS disk does not fix OSS permissions |

Additional diagnostic commands:

```bash
# Check how much space systemd journal uses
sudo journalctl --disk-usage

# If lsof is available, list deleted files still held open by processes
sudo lsof +L1

# Check disk/filesystem errors logged by kernel
sudo dmesg --level=err,warn | tail -n 80
```

Never arbitrarily delete `/var/lib`, journals, Docker data, or database directories without understanding their structure. For deleted-but-open files, handle processes/descriptors via procedures that protect data integrity; never kill production apps merely to make `df` drop.

## 5. Two Mandatory Phases: Grow the Cloud Disk, Then Grow the Filesystem

```mermaid
flowchart TD
    Start["Is the cloud disk truly out of space?"] --> Backup["Backup/snapshot + verify topology"]
    Backup --> Cloud["Expand cloud disk size in ECS"]
    Cloud --> Wait["Wait for cloud operation to complete"]
    Wait --> Guest{"Does OS see the new block device size?"}
    Guest -->|No| Rescan["Check rescan / reboot per OS guide"]
    Rescan --> Guest
    Guest -->|Yes| Layout{"What is the guest layout?"}
    Layout --> Raw["Filesystem directly on disk"]
    Layout --> Partition["Partition + ext4/XFS"]
    Layout --> LVM["Partition/PV + VG + LV + filesystem"]
    Raw --> FS["Grow filesystem with right tool"]
    Partition --> GrowPart["Grow partition at the right index"] 
    GrowPart --> FS
    LVM --> GrowPV["Grow partition if any → PV → LV"]
    GrowPV --> FS
    FS --> Verify["Verify df/lsblk + safe test write"]
```

**Phase A — control plane:** expand the exact cloud disk's capacity on Alibaba Cloud.  
**Phase B — guest operating system:** update partitions/PV/LV and filesystem so the OS can use the added capacity.

Some configurations/services offer automatic guest expansion, yet you must never assume every image or disk type performs this automatically. Verify inside the OS via commands once the Console/API task completes.

### 5.1. Management methods on Alibaba Cloud

You can use the ECS Console, OpenAPI, or an appropriate Infrastructure as Code tool. Operational flow:

1. Confirm the **Region, instance ID, and disk ID** in use.
2. Check whether the disk is a **system disk or data disk**, its status, disk category, and expansion limits.
3. Ensure the new size is **larger** than the current size and within service bounds.
4. Obtain a suitable snapshot/backup and verify restore timing/readiness.
5. Run **Expand disk / Resize** in the active tool; verify reboot, stop, or instance-state requirements for the product.
6. Wait for the control-plane operation to succeed.
7. Return to the OS, identify the expanded block device, and extend the filesystem layers.

**Do not assume menus or APIs share identical names across all Console versions.** ESSD, enhanced SSD, basic disks, and other storage classes have different capacity/performance/billing limits. Verify support before making changes.

### 5.2. Can expanding capacity cause data loss?

The purpose of **capacity expansion** is adding space while preserving existing data, yet it touches a critical storage layer. Data loss can still occur if targeting the wrong disk/partition, resizing the wrong filesystem device, hitting machine errors, corrupting partition tables, or having unusable backups.

Therefore, never claim "online expansion guarantees zero backups needed and zero disruption." For production, schedule a maintenance window, take consistent snapshots, test restores, and prepare a rollback plan. **There is usually no one-click reverse shrink for cloud disks**; rolling back may require creating a new disk from snapshot/backup and restoring configs.

## 6. Preflight: Mapping Disks, Partitions, and Filesystems

Before running any write command, collect evidence:

```bash
hostnamectl
date -Is

# Read-only
lsblk -o NAME,PATH,SIZE,TYPE,FSTYPE,MOUNTPOINTS
sudo parted -l
df -hT
findmnt -T /data
sudo blkid
```

`parted -l` is strictly for listing—never run `mklabel`, `mkpart`, or `mkfs` during discovery. A block device can contain boot/EFI/recovery partitions or complex LVM layouts: **never pick a partition number by guessing**.

### 6.1. Questions that must be answered

- Is the target mountpoint `/`, `/data`, or another path?
- Does `findmnt` show source as `/dev/vdb1`, `/dev/mapper/vgdata-lvapp`, or a network filesystem?
- Does `lsblk` show the underlying disk has already grown?
- Is the filesystem **ext4**, **XFS**, **Btrfs**, or something else?
- Is there **LVM**, RAID/MD, LUKS encryption, overlay filesystems, or a storage pool?
- Is there another partition immediately following the target partition?
- Is the disk/partition currently mounted, and are processes writing to it?
- Does the application store data elsewhere or on another filesystem (`/var/log`, `/tmp`, Docker volumes)?

If you detect RAID, LUKS, multipath, Btrfs, ZFS, or specialized filesystems, **stop applying simple ext4/XFS recipes** and consult documentation tailored to that layer. For NAS/NFS, never perform partition growth on the client.

### 6.2. Quick decision table

| Observed Layout | Layers to Expand After Cloud Disk Grows | Corresponding Command Sequence |
| --- | --- | --- |
| ext4 directly on `/dev/vdb` | Filesystem | `resize2fs /dev/vdb` |
| ext4 on `/dev/vdb1` | Partition, then filesystem | `growpart /dev/vdb 1` → `resize2fs /dev/vdb1` |
| XFS on `/dev/vdb1` mounted at `/data` | Partition, then online filesystem | `growpart /dev/vdb 1` → `xfs_growfs /data` |
| ext4 on LVM LV; PV on `/dev/vdb1` | Partition → PV → LV → filesystem | `growpart` → `pvresize` → `lvextend` → `resize2fs` |
| XFS on LVM LV; PV is whole disk `/dev/vdb` | PV → LV → filesystem | `pvresize /dev/vdb` → `lvextend` → `xfs_growfs` |
| Windows Server with basic NTFS volume | Rescan → check contiguous unallocated → Extend Volume | PowerShell/Storage or Disk Management |
| NAS mount | Per NAS service/quotas | Never run `resize2fs` on a NAS mount |

Each row is an **example branch**, not a script to run sequentially across all rows. When multiple disks and LVs exist, match the exact PV, LV, and filesystem belonging to the target mountpoint.

## 7. Lab Branch A: ext4 on a Partitioned Data Disk

**Verified lab assumptions:**

- Alibaba Cloud data disk expanded from **40 GiB to 80 GiB**.
- Guest Linux sees the disk as `/dev/vdb`.
- `/data` uses ext4 on the **last partition** `/dev/vdb1`.
- No LVM, RAID, or LUKS.
- Snapshots/backups taken and no critical data.

Before expansion:

```text
NAME   SIZE TYPE FSTYPE MOUNTPOINT
vdb     40G disk
└─vdb1  40G part ext4   /data
```

After ECS disk expansion finishes, before growing the partition:

```text
NAME   SIZE TYPE FSTYPE MOUNTPOINT
vdb     80G disk
└─vdb1  40G part ext4   /data
```

In this state, `lsblk` shows the block device is larger while the partition stays at its old size; `df` will typically not increase yet either.

### 7.1. Growing the partition with `growpart`

```bash
# First, re-verify the disk name and partition number on this exact host.
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
findmnt -T /data

# Apply only after verifying /dev/vdb1 is the partition to grow
# and contiguous free space exists immediately after that partition.
sudo growpart /dev/vdb 1

# Re-read partition size; if kernel does not yet see the new size,
# stop and handle reread/reboot per OS guide.
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
```

`growpart` may come from the `cloud-utils-growpart` package or the corresponding distro package. If missing, install from a trusted repository or use an OS-supported partitioning workflow; **never re-run on another device by guessing names**.

**Key prerequisite:** the partition must have **contiguous free space immediately following it**. If another partition (such as EFI/recovery) sits in the way, you cannot simply extend `/dev/vdb1` into free space; a specialized plan with backups and maintenance is required.

### 7.2. Growing the ext4 filesystem

Only after `lsblk` confirms the partition shows the new size:

```bash
# Example ext4 on verified partition /dev/vdb1.
sudo resize2fs /dev/vdb1

# Verify filesystem actually grew.
df -hT /data
lsblk -f
findmnt -T /data
```

`resize2fs` grows/shrinks ext2/3/4 within filesystem limits and conditions; on supported ext4 setups, **online growth** can be performed while mounted. However, online resize support depends on kernel, filesystem state, and tool versions. Never take `growpart` success as proof that `resize2fs` ran.

**Never run `mkfs.ext4 /dev/vdb1`** on a volume containing data: `mkfs` creates a brand-new filesystem and risks wiping existing data. Nor is `fsck` a mandatory step on a mounted filesystem; handle filesystem checks/repairs using dedicated procedures, typically offline with backups.

### 7.3. If ext4 sits directly on the whole disk

If `findmnt` shows `/data` is mounted directly from `/dev/vdb` (no `/dev/vdb1`), skip the partition step:

```bash
# Example: /data sits directly on ext4 /dev/vdb.
sudo resize2fs /dev/vdb
df -hT /data
```

This applies only after confirming the ext4 filesystem sits directly on that whole disk. Do not create a new partition table or reformat an active block device containing data.

## 8. Lab Branch B: XFS on a Partitioned Data Disk

XFS is a widespread filesystem on enterprise Linux systems. Unlike ext4, the standard XFS expansion tool is `xfs_growfs`, which normally operates on a **mounted filesystem**, specifying the **mountpoint** rather than the block device path.

**Assumptions:** data disk `/dev/vdb` expanded from 40 to 80 GiB on ECS, partition `/dev/vdb1` uses XFS mounted at `/data`; no LVM.

```bash
# Survey before modifying
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
findmnt -T /data -o TARGET,SOURCE,FSTYPE
df -hT /data

# Grow partition if free space is contiguous and device verified
sudo growpart /dev/vdb 1

# Confirm kernel sees the new partition size
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS

# Only then grow XFS filesystem by MOUNTPOINT
sudo xfs_growfs /data

# Re-read
df -hT /data
```

**Common mistake:** running `resize2fs /dev/vdb1` for XFS, or running `xfs_growfs /dev/vdb1` when the tool expects the mounted filesystem path. Always run `findmnt -T /data` beforehand to verify `FSTYPE`.

XFS supports **growing** per filesystem and system capabilities, yet **there is no commonly supported XFS filesystem shrink operation**. If capacity must be reduced, build a copy/restore workflow to a new filesystem or disk with backups and planned downtime; do not attempt a direct "reverse grow."

### 8.1. If the kernel still sees the old partition size

On busy root/disk systems, the kernel may not re-read the partition table after editing partitions. In that case:

- Do not run `xfs_growfs`/`resize2fs` and blindly declare failure or success.
- Inspect `lsblk`, `parted -l`, and kernel logs.
- Use a distro-supported rescan/reread mechanism when safe.
- If a reboot is needed for the kernel to pick up the new partition table, schedule a maintenance window and verify the boot/recovery plan.

Do not repeatedly alter partitions on a busy critical system disk just because one `partprobe` call had no effect.

## 9. Lab Branch C: Expanding a Disk Using LVM

LVM (*Logical Volume Manager*) adds an abstraction layer between partitions/block devices and filesystems. A logical volume group can draw space from one or more PVs, though production designs must track durability of every member disk.

Example:

```mermaid
flowchart TD
    Disk["/dev/vdb expanded 40 → 80 GiB"] --> Part["/dev/vdb1: PV partition"]
    Part --> PV["LVM PV after pvresize"]
    PV --> VG["VG: vgdata (free extents increase)"]
    VG --> LV["LV: /dev/vgdata/lvapp"]
    LV --> FS["ext4 or XFS mounted /data"]
```

### 9.1. LVM diagnostics

```bash
lsblk -f
findmnt -T /data -o TARGET,SOURCE,FSTYPE
sudo pvs -o pv_name,pv_size,pv_free,vg_name
sudo vgs -o vg_name,vg_size,vg_free
sudo lvs -o lv_path,lv_size,vg_name
```

With LVM, `findmnt` may report source as `/dev/mapper/vgdata-lvapp`. Use `lvs`/`pvs` output to determine which PV backs the LV; never guess from names.

### 9.2. Case where PV sits on a partition

Assume `/dev/vdb1` is the sole PV of VG `vgdata`, which holds LV `/dev/vgdata/lvapp` serving `/data`, and you want to allocate all new space:

```bash
# Partition layer, only when layout matches
sudo growpart /dev/vdb 1
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS

# LVM PV layer
sudo pvresize /dev/vdb1
sudo pvs -o pv_name,pv_size,pv_free,vg_name

# LV layer: consume all remaining free extents in the VG
# Only do this if this VG belongs exclusively to this LV, not shared with other LVs.
sudo lvextend -l +100%FREE /dev/vgdata/lvapp

# Inspect LV
sudo lvs -o lv_path,lv_size,vg_name
```

`lvextend -l +100%FREE` allocates **all remaining free extents in the volume group**, not "add exactly 40 GiB." If a VG hosts multiple LVs or PVs, this could consume space reserved for another volume. In production, specifying an explicit increment (e.g., `-L +20G`) after checking VG free capacity may be safer.

### 9.3. Growing the filesystem inside the LV

If `/data` uses **ext4**:

```bash
sudo resize2fs /dev/vgdata/lvapp
df -hT /data
```

If `/data` uses **XFS**:

```bash
sudo xfs_growfs /data
df -hT /data
```

Do not run both commands. Run **only the single command matching `FSTYPE`** confirmed by `findmnt -T /data`.

Some LVM tools offer an option to auto-grow the filesystem when extending an LV (such as `lvextend -r`) where supported, yet separating PV/LV/filesystem steps helps learners see each layer clearly and isolate errors. Never use automation that does not understand the real filesystem structure.

### 9.4. PV directly on a whole disk

If `pvs` shows the PV is `/dev/vdb` with no `/dev/vdb1` partition, **skip `growpart`**:

```bash
# Only when /dev/vdb itself is the existing expanded PV
sudo pvresize /dev/vdb
sudo pvs
# Then extend the right LV and filesystem as above.
```

This is why preflight must distinguish partitions, LVM, and filesystems before acting.

### 9.5. Multiple PVs, RAID, or encrypted layers

If a VG spans multiple disks, data availability depends on the health of every PV. If disks use LUKS, multipath, or RAID, the sequence gains extra layers that must be expanded in exact order. Do not use this cookbook as a replacement for `dm-crypt`, `mdadm`, cluster filesystem, or storage array documentation. Snapshotting a single disk in isolation may also fail to produce a consistent backup of a multi-disk VG.

## 10. Expanding a System Disk Containing the Root Filesystem

Root filesystems are typically trickier than data disks because they involve bootloaders, EFI, swap, recovery partitions, LVM, and active OS files.

```text
Cloud system disk
  ├── EFI / boot partition (depends on image)
  ├── root partition or LVM
  └── other partitions (if any)
```

If root sits on a partition at the end of the disk and supports online expansion, steps resemble a data disk. **However, never copy `growpart /dev/vdb 1` onto a root disk without confirming the actual device and partition.** Root could be `/dev/vda2`, `/dev/nvme0n1p2`, LVM, or another layout.

To inspect:

```bash
findmnt -T / -o TARGET,SOURCE,FSTYPE,OPTIONS
lsblk -o NAME,PATH,SIZE,TYPE,FSTYPE,MOUNTPOINTS
df -hT /
sudo parted -l
```

Production plan:

1. Take a system disk snapshot/backup after ensuring required consistency.
2. Have console/serial/recovery access ready in case SSH fails to come up.
3. Record the partition table and OS/kernel versions.
4. Verify free space is contiguous after the root partition, or prepare a more complex workflow.
5. Expand the cloud disk on Alibaba Cloud per product instructions.
6. Run guest operations at the right layer, scheduling maintenance/reboot if required.
7. Verify boot, root mount, networking, applications, agents, logs, and monitoring afterward.

**Never alter EFI/boot partitions casually**, and never delete/move swap or recovery partitions without a full recovery plan. For tricky layouts, creating a new disk/image and migrating data under a controlled plan is safer than editing partitions live on an active system.

## 11. Windows Server: Detecting New Capacity and Extending Volumes

On Windows ECS, tools and terms differ from Linux: **disks**, **partitions**, **volumes**, and **NTFS/ReFS** filesystems. Workflows depend on Windows version, partition style (GPT/MBR), basic/dynamic disks, and Storage Spaces if used.

### 11.1. Inspection on Windows

Elevated PowerShell (run as Administrator):

```powershell
Get-Disk | Format-Table Number,FriendlyName,PartitionStyle,Size,OperationalStatus
Get-Partition | Format-Table DiskNumber,PartitionNumber,DriveLetter,Size,Type
Get-Volume | Format-Table DriveLetter,FileSystem,Size,SizeRemaining
```

Cross-check **Disk Number and capacity** with the real ECS disk; never assume Disk 1 is drive D. After expanding the cloud disk in the Console, a disk refresh/rescan via Storage/Disk Management may be required depending on Windows version.

### 11.2. Example extending NTFS volume D:

Assuming you verified that the cloud disk backing drive D grew, contiguous **Unallocated** space exists, and partition D can extend into it:

```powershell
# Run in elevated PowerShell, strictly on verified volume D:.
Update-HostStorageCache

# Check the maximum size Windows allows for partition D:.
$range = Get-PartitionSupportedSize -DriveLetter D
$range

# Extend partition/volume to supported max size.
Resize-Partition -DriveLetter D -Size $range.SizeMax

# Re-read actual capacity.
Get-Volume -DriveLetter D
```

`Resize-Partition` depends on Windows Storage cmdlet support and current volume layout. If expansion is blocked by a recovery/other partition sitting right behind it, partition style/size limits, or special volume configurations, **stop and build a dedicated plan**—never delete recovery partitions casually.

You can also use **Disk Management → Rescan Disks → Extend Volume** for supported layouts. Never Format a partition holding existing data.

### 11.3. Windows system volume C:

Drive C may have a recovery partition immediately behind the OS volume, blocking direct extension even when unallocated space exists on the disk. Never arbitrarily delete recovery partitions or convert MBR to GPT during production hours. Back up first, verify Windows/Alibaba Cloud support, and follow a runbook tested on an equivalent image.

## 12. When the OS Does Not See the New Disk Capacity

This scenario requires separating the **control plane** from the **guest OS**.

Suppose ECS Console shows an 80 GiB disk, yet `lsblk` still shows a 40 GiB block device.

**Investigation sequence:**

1. Confirm the right disk ID was expanded—not another disk on the same instance.
2. Check whether the Console/API expansion task has finished or is still running.
3. Verify the instance OS/driver/kernel and disk category support online resize detection.
4. Check kernel logs, block device sizes, and device mappings.
5. Attempt a controlled **block device rescan** mechanism supported by the OS/driver.
6. If a reboot is required to pick up the new disk size, schedule maintenance, shut down apps gracefully, reboot, and re-verify.
7. Proceed to partition/LVM/filesystem expansion only once the guest OS displays the new block device size.

`partprobe` or re-reading the partition table will not help if **the block device itself still reports the old size**. Likewise, never blindly write to sysfs rescan paths, as controllers, device paths, and drivers differ. Follow official documentation for your running instance/image.

### 12.1. When the disk grew but the partition did not

`lsblk` may show an 80G disk and a 40G partition. This indicates you need to inspect the partition layout and contiguous free space, then use `growpart` if conditions hold. Do not repeat cloud disk rescans when the partition layer is what needs extending.

### 12.2. When the partition grew but `df` did not

`lsblk` shows an 80G disk/partition, while `df -hT` still reads 40G. This indicates the filesystem has not been grown yet or another source is mounted. Use `findmnt` to identify the exact filesystem and matching tool, such as `resize2fs` or `xfs_growfs`.

### 12.3. When tools report "no change" or "data size unchanged"

This can happen if already extended, no contiguous free space exists, the partition is not last on the disk, or the command targeted the wrong device. Never chain different partition-editing commands blindly in production. Read tool output alongside `lsblk`/`parted -l` to pinpoint which layer did not grow.

## 13. Snapshots, Backups, and Data Consistency

**Snapshotting before expansion** is an important risk-mitigation measure, but distinguish:

- **Crash-consistent snapshot:** reflects block state as if power failed suddenly; filesystems/databases may need recovery on restore.
- **Application-consistent backup/snapshot:** applications, databases, or writers are quiesced/checkpointed via a procedure for stronger consistency.
- **Independent backup:** stored, restored, and retained independently rather than relying on a single snapshot or single account.
- **Restore test:** proof that a copy actually recovers usable data, not merely a "snapshot created" status.

For a data disk holding temporary logs, a crash-consistent snapshot may match data-loss tolerances. For storage backing a self-managed database on ECS, ensure proper database-aware backup/quiescing. If the app uses RDS, follow RDS backup/restore workflows instead of trying to quiesce a managed database from an ECS guest command.

### 13.1. What to record before making changes

| Item | Example Evidence to Save |
| --- | --- |
| Identification | Region, ECS instance ID, disk ID, mountpoint |
| Structure | `FSTYPE`, device path, partition number, PV/VG/LV |
| Previous capacity | Cloud disk size, partition size, filesystem total/avail |
| Backup | Snapshot ID, timestamp, status, consistency level |
| Data | Checksums of representative files, backup reference |
| Environment | OS/kernel, cloud-init/drivers, mount options |
| Safety | Maintenance window, application owner, rollback owner |
| Metrics | IOPS/latency, disk usage, error logs prior to change |

### 13.2. Rollback when expansion fails

In many configurations, **a cloud disk cannot be shrunk directly** back to its earlier capacity; even shrink-capable filesystems carry different constraints and risks from growing. Consequently, rollback usually means:

1. Assess error severity and stop further writes if filesystem corruption is suspected.
2. Confirm snapshots/backups are ready and valid.
3. Create a new disk from snapshot/backup via the service workflow without overwriting the source disk unless approved.
4. Attach/mount on a recovery instance, verify data and application behavior.
5. Shift traffic / restore service after verification, then handle damaged resources per procedure.

A snapshot taken prior to expansion **will not contain new data written after that point**. If production requires zero-data-loss rollback, pair with replication, log replay, or incremental backups matching business needs.

## 14. Expanding With Minimal Disruption for Spring Boot

For Java applications managed via systemd/ALB, evaluate impact:

- **Online disk/filesystem growth** on supported layouts may not require stopping Java, yet backups and error monitoring remain mandatory.
- If a stop/reboot is required, use ALB connection draining and traffic reduction workflows beforehand.
- Logs/traces, uploads, and temp files may keep writing during expansion; if the disk is already at 100%, safely clean up or halt growth first so the app stabilizes.
- Uncommitted DB transactions and open connections are not protected by storage ops alone; if rebooting, execute graceful shutdown.
- If ECS runs batch worker jobs, ensure checkpoints/retries prevent task loss when the instance stops.

Diagram:

```mermaid
flowchart LR
    User["HTTP client"] --> ALB["ALB"]
    ALB --> ECS1["Spring Boot ECS A\n/ data disk expanding"]
    ALB --> ECS2["Spring Boot ECS B\nserving normally"]
    ECS1 --> Disk["Cloud disk"]
    ECS2 --> RDS[("RDS")]
    ECS1 --> RDS
    Ops["Operator"] --> Snap["Snapshot / Backup"]
    Snap --> Disk
    Ops --> Cloud["Expand in ECS Console"]
    Cloud --> Disk
```

This is a logical diagram—it does not imply snapshots happen after disk expansion. **Snapshots must be created on schedule before running the expansion.** If downtime is needed, drain and remove ECS A from the pool, and re-admit it only after application readiness checks pass.

### 14.1. Detecting near-full disks in Spring Boot

A file-writing application should measure and alert before exhausting space. Java NIO can query total/usable space on the filesystem holding a real path:

```java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

public final class DiskCapacityCheck {
    public static void main(String[] args) throws IOException {
        Path dataPath = Path.of("/data");
        if (!Files.isDirectory(dataPath)) {
            throw new IllegalStateException("Data mountpoint missing");
        }

        FileStore store = Files.getFileStore(dataPath);
        long total = store.getTotalSpace();
        long usable = store.getUsableSpace();
        double usableRatio = total == 0
                ? 0.0
                : (double) usable / total;

        System.out.printf("Total bytes: %d%n", total);
        System.out.printf("Usable bytes: %d%n", usable);
        System.out.printf("Usable ratio: %.2f%%%n", usableRatio * 100);
    }
}
```

**Meaning:** this code prints how many bytes the OS filesystem reports as usable by the current process. It does not prove cloud disk expansion succeeded or backups are restorable. Inside containers, the filesystem Java sees may be a container overlay/quota/mount distinct from the ECS host disk; always confirm the real mountpoint before setting alerts.

Spring Boot Actuator can expose `DiskSpaceHealthIndicator` depending on config and version; however, a health indicator does not replace trend metrics or percentage-utilization alerts. Tying liveness directly to a full-disk condition can trap Kubernetes/auto-restarts in a restart loop instead of resolving root cause; separate readiness/alerts and operational policies.

### 14.2. Safe file writing practices

For apps handling uploads/images:

1. Place temp files and outputs on a mountpoint with space headroom.
2. Check quotas and upload size limits before writing.
3. Write to a unique temporary name, verify checksum/size, then rename atomically where supported by filesystem and app.
4. Avoid treating `File.getFreeSpace()` before a request as an absolute guarantee: other processes can consume space right after the check.
5. For long-lived data, consider uploading to OSS instead of endlessly expanding disks.
6. Set retention/lifecycle rules for temp files, logs, caches, and old artifacts.

## 15. Impact of Capacity Expansion on Performance

Increasing capacity **does not automatically increase IOPS and throughput on every cloud disk category**. Some tiers/services tie capacity and performance up to limits or offer separate performance provisioning; others do not scale proportionally. Consult current ESSD/cloud disk and instance documentation.

Monitoring:

| Metric | Why Needed |
| --- | --- |
| Filesystem used % / free bytes | Enough headroom for growth and temporary bursts? |
| Inode usage % | Many small files can trigger ENOSPC before block capacity runs out |
| Disk read/write IOPS | Is I/O hitting limits after expansion? |
| Throughput MB/s | Large file volume, backups, or compaction |
| Latency p95/p99 | Is Java stalling on I/O and slowing requests? |
| Queue depth / I/O wait | Device saturation, not merely lack of space |
| Filesystem errors | Read-only remounts, corruption, or I/O errors |
| Snapshot/backup health | Can you recover if storage fails? |
| Storage bill | Provisioned disk and snapshot costs |

For Java applications, observe API latency, HikariCP/database metrics, garbage collection, and filesystem latency together. Do not conclude "disk full caused API slowness" if the real bottleneck is RDS/network or Java heap.

### 15.1. Capacity forecasting

A rough forecast:

```text
Capacity to allocate ≈
    current data size
  + daily growth rate × target days of runway
  + temporary space for deploys/compaction/backups
  + safety margin for traffic peaks
```

Practice calculation example only: 30 GiB current data, growing 1 GiB/day over 30 days, needing 10 GiB temp and 20 GiB margin → roughly 90 GiB under simple addition. This is not an official sizing rule: also account for filesystem overhead, quotas, data types, performance tiers, cost, and potential growth slowdowns.

**Cost:** billing for provisioned disk size can rise immediately even before the filesystem is expanded. Snapshots/backups, traffic, and different disk categories may bill separately. When deleting ECS, check remaining data disks, disk release policies, snapshots, and images to avoid unexpected charges.

## 16. Operating via IaC and Automation

Expanding disk capacity on Alibaba Cloud can be a declarative change in IaC, yet updating disk size in Terraform/ROS **does not prove** the filesystem grew. Manage two separate layers:

1. **Infrastructure:** disk ID, target size, category, attachment, encryption, and snapshots.
2. **Guest configuration:** partition/LVM/filesystem operations and validation.

A safe pipeline should:

- Inspect current state before proposing changes.
- Block unsupported shrink operations and wrong-disk changes.
- Require appropriate snapshots/backups for production.
- Apply cloud disk changes and wait for the task to complete.
- Re-collect layout details from the guest; select the exact ext4/XFS/LVM branch.
- Abort if live data differs from assumptions—never proceed "best effort" with layout-destroying commands.
- Apply idempotent growth steps where supported by tools/OS.
- Verify `lsblk`, `findmnt`, `df`, and application health.
- Store logs, approver, timestamp, before/after sizes, and rollback readiness.

Never automate `mkfs` on a device containing data. With Auto Scaling groups, manually growing a disk on one ECS does not update the launch template/image for new instances. Audit provisioning pipelines so new machines do not launch with old disk sizes.

### 16.1. Why not put everything in user data?

Cloud-init/user data normally runs during initial boot provisioning, not as a runtime framework that grows filesystems whenever a disk expands. Some images include `growpart`/`resizefs` cloud-init modules targeting the root partition on boot per config, yet behavior depends on image, datasource, and module frequency.

When a running system needs disk expansion, use approved runbooks, IaC/configuration management, or operational tasks. Never expect editing user data and rebooting to reliably apply expansions across all ECS instances.

## 17. Troubleshooting Errors and Common Scenarios

| Symptom | Suspected Layer | Checks and Actions |
| --- | --- | --- |
| ECS Console shows larger size yet `lsblk` unchanged | Cloud/control plane, guest rescan | Check disk ID, task status, drivers, supported reboot/rescan |
| `lsblk` shows 80G disk, 40G partition | Partition | Inspect layout, contiguous free space, `growpart` with right partition number |
| 80G partition, `df` still 40G | Filesystem | Check `FSTYPE`; `resize2fs` for ext4, `xfs_growfs` for XFS |
| `growpart` reports no change | Layout/free space/wrong device | Check last partition, partition table, and block size |
| `resize2fs` reports wrong filesystem | Command mismatch for `FSTYPE` or source | `findmnt`/`blkid`, pick the matching tool |
| `xfs_growfs` reports invalid mountpoint | XFS not mounted or wrong path passed | `findmnt`, verify mount and source |
| LVM PV grew yet `df` unchanged | LV/filesystem not grown yet | `pvs`/`vgs`/`lvs`; grow LV then filesystem |
| `lvextend` reports insufficient free extents | VG lacks free space or wrong VG targeted | `vgs` and check PVs; stop if layout differs from assumptions |
| `df` still full despite expansion | Data/logs still growing, inodes/quotas, wrong mount | `df -hT`, `df -i`, `du`, `findmnt`, `lsof +L1` |
| ECS fails to boot after reboot | Boot/partition/system disk | Recover via snapshot, console, and OS runbook |
| Java still throws ENOSPC | App writing to a different filesystem, quota/container layer | Trace actual write path and process mountpoint |
| Windows Extend Volume grayed out | No contiguous unallocated space, recovery partition, or disk type | Disk Management, `Get-PartitionSupportedSize`, custom plan |
| NAS mount did not grow with cloud disk | Wrong storage type | Check NAS capacity/quotas; do not edit client partitions |
| Snapshot exists yet restore fails | Inconsistent/untested backup | Check application-consistency and run restore tests |

### 17.1. What to do if an expansion command fails mid-way

1. Record the command, output, and timestamp; **never run another write command to "try your luck."**
2. Re-verify the exact disk ID, device path, partition, PV/LV, and `FSTYPE`.
3. Determine which layers succeeded: cloud disk, partition, LVM, or filesystem.
4. Check kernel logs and mount status; if I/O errors or corruption appear, halt application writes and switch to data-preservation workflows.
5. Check snapshot/backup availability and recoverability.
6. If the kernel requires a reboot to read the updated partition table, schedule it safely after evaluating consistency.
7. Proceed only with complete proof of the layout and next command.

**Never run `fsck` or `xfs_repair` on a mounted filesystem as a "quick fix" after resizing.** Filesystem check/repair utilities have strict offline/backup prerequisites and can alter data.

## 18. End-to-End Lab on an ECS Data Disk

**Objective:** expand a lab data disk from 40 GiB to 80 GiB; verify disk/partition/filesystem grow properly and existing data remains intact.

**Assumptions:** you have access to an ECS instance in a lab Region, a separate data disk with ext4 or XFS, secure administrative access, and appropriate budget. Do not run on a production root disk, RDS managed storage, or a NAS mount.

### 18.1. Before expansion

1. Create/attach a data disk per service guidelines; create partitions/filesystems via provisioning workflows **strictly on an empty lab disk**. Document disk ID ↔ device mapping.
2. Mount at `/data`; verify `findmnt` and `lsblk`.
3. Create harmless dummy data and record its checksum:

```bash
# Run once /data is verified mounted on the lab data disk.
printf 'order-service-lab-v1\n' | sudo tee /data/probe.txt >/dev/null
sha256sum /data/probe.txt

df -hT /data
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
findmnt -T /data -o TARGET,SOURCE,FSTYPE
```

4. Take a snapshot/backup per ECS capabilities and confirm completion status. Record checkpoint, timestamp, disk ID, filesystem, and layout.

### 18.2. Expanding the cloud disk

5. In the Alibaba Cloud Console/API/IaC, expand the **exact data disk** from 40 GiB to 80 GiB and wait for the task to succeed.
6. In ECS Linux, run `lsblk` to confirm the disk displays 80 GiB. If not, handle guest rescan/reboot per OS guide before running any filesystem commands.

### 18.3. Choose the single matching branch

| Lab Layout | Next Operations |
| --- | --- |
| `/dev/vdb1` ext4, no LVM | `growpart /dev/vdb 1` → `resize2fs /dev/vdb1` |
| `/dev/vdb1` XFS, no LVM | `growpart /dev/vdb 1` → `xfs_growfs /data` |
| LVM on `/dev/vdb1` | `growpart` → `pvresize` → `lvextend` → grow matching filesystem type |
| ext4/XFS directly on whole disk | Grow matching filesystem, **do not** grow partition |

Do not run every branch. Match each command against `lsblk`, `findmnt`, and `pvs` outputs before executing.

### 18.4. Post-expansion verification

```bash
# Capacity and mount
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
df -hT /data
df -i /data
findmnt -T /data

# File integrity before/after
sha256sum /data/probe.txt

# Write and read a small test file without consuming large capacity
printf 'storage-expanded\n' | sudo tee /data/post-expand.txt >/dev/null
cat /data/post-expand.txt
```

**PASS criteria:**

- Cloud disk in Console and guest block device both show the expected increase.
- If partitions/PV/LV exist, each required layer grew and was verified.
- `df -hT /data` shows a larger filesystem than before; it does not need to equal 80 GiB exactly.
- SHA-256 of `probe.txt` is **unchanged**.
- `post-expand.txt` writes/reads cleanly with appropriate permissions preserved.
- Kernel/logs show no new I/O errors.
- Spring Boot reads/writes the required path if the lab includes the application.
- Pre-change snapshot/backup and test records are documented.

### 18.5. Cleanup and cost

If this is a test environment, after verifying and saving evidence:

- Stop the lab app/instance and detach/delete the data disk per policy when no longer needed.
- Check whether leftover snapshots, disks, images, monitoring/logs, and EIP/NAT/compute continue billing.
- Do not delete snapshots required by organizational backup policies without approval.
- Review billing/budget or cost breakdowns for post-expansion disk capacity.

## 19. Pre-Change Production Checklist

- [ ] Identified exact **Region, ECS instance ID, cloud disk ID, mountpoint**.
- [ ] Diagnosed true ENOSPC cause: blocks, inodes, quotas, deleted-open files, read-only state, or app bug.
- [ ] Confirmed disk category, expansion limits, online/offline requirements, and billing.
- [ ] Valid snapshot/backup taken; restore and data consistency verified where needed.
- [ ] Inspected `lsblk`, `findmnt`, `blkid`, `pvs/vgs/lvs` (if any), and partition layout.
- [ ] Confirmed filesystem type (`ext4`/`XFS`/`NTFS` or other).
- [ ] Confirmed no unsupported partitions/RAID/LUKS/multipath outside the runbook's scope.
- [ ] Maintenance window, Spring Boot/worker draining plan, and recovery access prepared.
- [ ] Operator holds properly scoped RAM permissions, never using root AccessKeys for daily ops.
- [ ] Guest commands controlled and targeted strictly at verified disk/partition/LV.
- [ ] Stop criteria defined if layouts or outputs look unexpected.
- [ ] Verified block device, partition, LV, filesystem, checksums, and app health after expansion.
- [ ] Monitoring thresholds for disk/inodes/IOPS/latency/cost updated to new size.
- [ ] For Auto Scaling, launch template/image/provisioning for **new** machines updated to match sizing.
- [ ] Change log, owner, snapshot ID, post-check status, and rollback plan recorded.

## 20. Self-Check Questions

1. Why might expanding a cloud disk from 40 to 80 GiB leave `df -h` unchanged?
2. Which layers do `lsblk` and `df -hT` inspect? What does `findmnt` help confirm?
3. When should `growpart` be used and when must it not be used?
4. For ext4 on `/dev/vdb1`, what is the sequence of steps after cloud expansion?
5. For XFS mounted at `/data`, why use `xfs_growfs /data` instead of `resize2fs`?
6. If a disk uses LVM, which layers do `pvresize`, `lvextend`, and filesystem growth each address?
7. Does `lvextend -l +100%FREE` always expand by the exact amount added to the cloud disk? Why or why not?
8. When does `df -i` matter more than `df -h`?
9. Why is a pre-expansion snapshot insufficient on its own to guarantee database/application-consistent recovery?
10. If a Windows volume cannot be Extended because a recovery partition sits behind it, how should you proceed?
11. Why must you never run `mkfs` after expanding a disk holding existing data?
12. Why does online expansion not mean zero risk or zero maintenance?
13. If Spring Boot writes to a container overlay filesystem, will expanding a host data disk fix the problem?
14. When should data be moved to OSS/NAS instead of continuing to grow ECS disks?
15. If a disk grew yet the application still gets `No space left on device`, what is the investigation flow?
16. Why must you update the Auto Scaling launch template after manually expanding a disk on one ECS?
17. Does increasing capacity automatically increase IOPS/throughput across all ESSD/cloud disk types?
18. What information must be saved to roll back or recover data after a failed operation?

## 21. Real-World Scenario Design Exercise

**Prompt:** `order-service` Spring Boot on ECS uses a cloud data disk for logs and temporary files; `/data` is currently 87% full. Usage grows by 1.5 GiB/day; the team wants 30 days of runway. Live transactional data sits in RDS and product images in OSS. ECS instances are launched by Auto Scaling, using an XFS filesystem on `/dev/vdb1` with no LVM.

Present:

1. Metrics to check to confirm space is genuinely exhausted (blocks/inodes/quotas/log retention).
2. Forecasted size to allocate, peak headroom, and cost/performance constraints.
3. Mapping diagram: disk ID → `/dev/vdb` → `/dev/vdb1` → XFS → `/data`.
4. Steps for snapshot/backup, cloud disk expansion, guest disk confirmation, `growpart`, `xfs_growfs`.
5. ALB draining plan or online execution matching environment verification capabilities.
6. Verification log covering `lsblk`/`df`/checksums/Java health before and after.
7. Contingency plan if `growpart` fails due to a blocking partition or the OS not seeing the new size.
8. Auto Scaling configuration update so newly launched instances get the right disk size.
9. Approach to detecting I/O overload and alerting on disk/inode usage via CloudMonitor/SLS or an appropriate agent.
10. Decision on cleaning logs/temp files or moving long-lived objects to OSS to curb disk growth.

**Pass criteria:** never targets the wrong device, never uses `mkfs` to expand, chooses XFS tooling properly, has recoverable backups, clearly explains both cloud and guest phases, verifies data remains intact, and updates provisioning/cost tracking.

## 22. References to Cross-Check During Live Deployment

When working on a real Alibaba Cloud account, consult documentation for your **exact disk type, instance, image, and Region**:

- **Alibaba Cloud ECS — Expand cloud disks:** capacity limits, operation prerequisites, system vs. data disks, instance states, online expansion, billing changes.
- **Alibaba Cloud ECS — Extend partitions and filesystems:** instructions per Linux distro, ext4/XFS, LVM, and Windows versions.
- **Alibaba Cloud Cloud Disk Snapshots / Backup:** consistency, snapshot/restore, disk cloning, and recoverability.
- **Alibaba Cloud Block Storage performance:** ESSD/disk tiers, performance provisioning, IOPS/throughput/latency, and size-based limits.
- **Alibaba Cloud NAS / OSS:** differences between managed filesystems and object storage, quotas/capacity, and cost.
- **Alibaba Cloud Auto Scaling / ROS / Terraform provider:** disk configuration for new instances, declarative changes, and guest post-checks.
- **Alibaba Cloud CloudMonitor / Simple Log Service:** disk metrics, alerts, OS logs, and observability cost.
- **Linux ext4 / XFS / LVM / util-linux and Windows Storage:** exact syntax of `growpart`, `resize2fs`, `xfs_growfs`, `pvresize`, `lvextend`, `Resize-Partition`, and online limits.

**Final principle:** expanding a **cloud disk** is an infrastructure change; growing **partitions/LVM/filesystems** changes how the operating system uses that space. Only after verifying **every involved layer and application data** is an expansion operation truly complete.

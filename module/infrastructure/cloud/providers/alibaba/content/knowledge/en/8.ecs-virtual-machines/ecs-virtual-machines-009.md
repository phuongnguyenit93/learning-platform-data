# Managing Data Disks, Filesystems, and Mounts on Alibaba Cloud ECS

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud, from accounts, RAM, VPC, ECS, and OSS to databases, containers, serverless, and event integration. A stable ECS server needs more than CPU and RAM: application data, logs, uploaded files, and service state must reside on storage devices that are properly **provisioned, attached, formatted, mounted, backed up, and expanded**.

This lesson in the **ECS Virtual Machines** chapter focuses on Linux **data disks** in **Elastic Compute Service**. Learners will distinguish cloud disks from filesystems, configure persistent UUID mounts, manage data disk lifecycles, safely expand storage capacity, and avoid data-destroying mistakes when running `mkfs`, `parted`, or editing `/etc/fstab`.

**Running scenario:** an ECS running the learning platform API needs to store application files under `/data`. At creation, the ECS has a **system disk** for the operating system and an independent **100 GiB data disk**. Months later, data grows; the administrator must expand it to 200 GiB without losing contents, while ensuring the disk automatically remounts after reboots.

> **Warning:** commands that create partitions, create filesystems, change UUIDs, roll back snapshots, re-initialize, or release disks can cause **irreversible** data loss. Examples using `/dev/vdb` are illustrative only. On real servers, cross-check the **Disk ID in the ECS Console**, serial/size/device, mount state, and backups; **never run destructive commands before identifying the exact device**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **system disk**, **data disk**, **cloud disk**, **local disk**, **partition**, **filesystem**, and **mount point**.
2. Describe the cloud disk lifecycle from **create → attach → initialize → mount → operate → resize/snapshot → detach/release**.
3. Identify storage devices on Linux using `lsblk`, `blkid`, `findmnt`, `fdisk`, and cross-check with the ECS Console.
4. Create a **GPT partition** and **ext4/XFS** filesystem on a **brand-new, empty data disk**, then mount it at `/data`.
5. Use **filesystem UUIDs** in `/etc/fstab` for automatic mounting at boot, and test without leaving the ECS stuck during startup.
6. Expand a cloud disk and distinguish **block capacity expansion**, **partition expansion**, **filesystem expansion**, and **LVM** cases.
7. Create snapshots/backups, safely detach a data disk from an ECS, and move it to another ECS when Zone constraints allow.
8. Monitor capacity, IOPS, latency, permissions, and costs; troubleshoot common mount and filesystem issues.

## 2. Understanding Storage Layers on ECS

A **cloud disk** is a **block device** provided by Alibaba Cloud to an ECS. The server sees readable/writable blocks; a filesystem organizes them into files and directories. **Mounting** attaches the filesystem into the Linux directory tree so applications can access it.

~~~mermaid
flowchart TB
  APP["Application / container / administrator"] --> PATH["Directory /data (mount point)"]
  PATH --> FS["ext4 or XFS filesystem"]
  FS --> PART["Partition /dev/vdb1 (GPT)"]
  PART --> DEV["Linux block device /dev/vdb"]
  DEV --> CLOUD["ECS cloud data disk — e.g., d-xxxx"]
  CLOUD --> SNAP["Snapshot / backup policy"]
  ECS["ECS instance"] -.-> DEV
~~~

The **partition** layer is optional: Linux can create a filesystem directly on a raw disk such as `/dev/vdb`. Partitioning helps if splitting space or managing LVM; for apps needing a single volume, either approach can work. Whichever model you choose, keep it consistent during expansion and mount configuration.

### 2.1. System Disk vs. Data Disk

| Characteristic | System Disk | Data Disk |
| --- | --- | --- |
| Primary purpose | Operating system, bootloader, system directories | Application data, uploads, logs, databases, temporary backups |
| At ECS creation | Created and attached with the instance | Can be created with ECS or created independently and attached |
| Filesystem | Usually prepared by the image/system | New, empty data disks normally must be initialized/mounted |
| Identifying in Linux | Usually the device containing root `/` | May be `/dev/vdb`, `/dev/nvme1n1`, etc. |
| On ECS release | Governed by system disk and instance lifecycle settings | Can be **released with ECS** or **retained** per option |
| Moving data | Separate snapshot/image procedures | Can be detached/attached when disk, Zone, and billing conditions permit |

**Never call a disk a "data disk" simply because it is named `/dev/vdb`.** Across different instance families, device names and enumeration order can change. Always inspect the **`/` root mount**, size, serial, ECS Disk ID, and existing partitions.

### 2.2. Cloud Disks and Local Disks Are Not Equivalent

- **Cloud disk:** a block storage service offering performance tiers/capacities, snapshots, attach/detach, and resizing per product support.
- **Local disk:** uses physical host-local storage on supported instance families. Lifecycle, data durability, detach/snapshot support, and host failure behavior have **different constraints**; do not mechanically apply cloud disk migration steps to local disks.
- **OSS:** object storage for storing and serving objects via API/HTTP—**not** a cloud disk you can `mkfs` or mount as ext4/XFS like a standard block device.
- **Apsara File Storage NAS:** network-shared file storage suited for multiple machines sharing one filesystem; unlike attaching a single standard ext4 cloud disk to multiple ECS instances.

### 2.3. Region, Zone, Disk Type, and Instance Limits

Cloud disks are **Region-scoped**; for most disk types, they can attach only to ECS instances in the **same Zone**. Certain **zone-redundant ESSDs** are exceptions that attach across supported Zones in the same Region. Max capacity, max attachable disk count, and supported disk categories depend on the **ECS instance type**, Zone, and resource availability. Do not assume direct cross-Region disk moves.

Common disk types may include **ESSD**, **ESSD AutoPL**, **ESSD Entry**, **ESSD PL-X**, or other cloud disk lines depending on Region and time. Choose based on **IOPS**, throughput, latency, capacity, snapshot/multi-attach features, and cost rather than per-GiB price alone.

## 3. Data Disk Lifecycle and Deciding Whether to Initialize

~~~mermaid
flowchart TD
  CREATE["Create data disk / create disk from snapshot"] --> ATTACH["Attach to compatible ECS"]
  ATTACH --> INSPECT["Verify disk ID, device, partition, filesystem"]
  INSPECT --> Q{"Is disk genuinely empty?"}
  Q -->|"Yes, confirmed no data to keep"| INIT["Choose GPT or raw disk, mkfs"]
  Q -->|"No: old disk / snapshot / previously used"| EXIST["Preserve partition & filesystem; mount only"]
  INIT --> MOUNT["Mount at application directory"]
  EXIST --> MOUNT
  MOUNT --> FSTAB["UUID in /etc/fstab + test"]
  FSTAB --> OPS["Monitor, back up, encrypt, resize as needed"]
  OPS --> RETIRE["Stop writes → umount → detach → retain/release carefully"]
~~~

Before acting, determine which category the disk belongs to:

| Scenario | May You Run `mkfs`? | Correct Action |
| --- | --- | --- |
| **Brand-new, empty data disk** | **Yes**, after verifying disk identity | Optionally create partition, format ext4/XFS, mount |
| Data disk from a **snapshot** | **No** | Already has data/partitions/filesystem; inspect and mount |
| Disk detached from old ECS with files | **No** | Attach, verify UUID, and remount |
| Raw disk used directly by a database/storage engine | **Not arbitrarily** | Follow the engine's workflow; may require no filesystem |
| Disk already mounted elsewhere | **No** | Confirm owner, unmount/migrate per plan |
| Disk has partition table/FS yet "looks absent" in `df -h` | **No** | `df` shows only mounted filesystems; verify with `lsblk -f`, `blkid`, `wipefs -n` |

**Safety rule:** never conclude a disk is empty just because `df -h` does not list it. A cloud disk created from a snapshot might be unmounted while containing an entire database. Running `mkfs.ext4`, `mkfs.xfs`, or `parted mklabel` on it will destroy data.

## 4. Preparing the Environment and Identifying the Exact Device

### 4.1. Lab Environment

Illustrative example:

| Component | Sample Value |
| --- | --- |
| Region | `ap-southeast-1` (Singapore) |
| ECS | `i-xxxxxxxx` running Linux |
| System disk | E.g. `/dev/vda` with root `/dev/vda1` |
| New data disk | 100 GiB, Disk ID `d-xxxxxxxx` |
| Observed data disk device | `/dev/vdb` (example only) |
| Planned partition | `/dev/vdb1` |
| Filesystem | ext4 |
| Mount point | `/data` |
| Application Linux account | `appuser` (already exists before changing ownership) |

**Cost:** ECS, data disks, and snapshots can all incur charges; create only in authorized accounts/Regions, attach owner tags, and plan cleanup.

### 4.2. Creating and Attaching a Disk in the ECS Console

1. Open **ECS Console → Block Storage → Cloud Disks** or the ECS instance's **Block Storage** tab.
2. Select the right Region and Zone. Create an empty cloud disk of suitable size or pick an existing disk. Verify the disk category is supported by the instance family.
3. For a standalone disk, choose **Attach Disk** and target ECS; confirm the **Release Disk with Instance** setting matches your data retention policy.
4. Verify the Cloud Disk transitions to **In Use** after attachment. Record **Disk ID** and ECS Instance ID to cross-check inside Linux.
5. If the Console offers **Cloud Assistant initialize/mount**, use it only after verifying the disk is new and empty. Note that console mounting may be **temporary**; still configure persistent UUID mounting for reboots.

**Especially important:** for disks created from snapshots or previously used disks, never run a default initialize wizard before inspecting the data. To move a data disk between two ECS instances, in most cases the target ECS must be in the **same Zone** (unless using a supported zone-redundant disk).

### 4.3. Reading Linux State Before Any Write Command

Log into the ECS via an authorized path (e.g., Workbench, Bastionhost, or private SSH) and run **read-only commands**:

~~~bash
# List devices, filesystems, UUIDs, and mount points.
lsblk -o NAME,SIZE,TYPE,FSTYPE,UUID,MOUNTPOINTS
sudo lsblk -f

# Confirm where the root filesystem currently resides.
findmnt /
df -hT /

# Inspect partition tables and device names:
sudo fdisk -l

# Inspect filesystem/partition signatures WITHOUT erasing them.
sudo wipefs -n /dev/vdb

# Some environments expose serial and model to cross-check Disk ID.
lsblk -o NAME,SIZE,TYPE,SERIAL,MODEL
~~~

**Illustrative** sample output, not live data:

~~~text
NAME   SIZE TYPE FSTYPE UUID                                  MOUNTPOINTS
vda     40G disk
└─vda1  40G part ext4   aaaaaaaa-1111-2222-3333-aaaaaaaaaaaa  /
vdb    100G disk
~~~

Only after matching the Disk ID and capacity against the ECS Console and confirming `/dev/vdb` has **no partitions, filesystems, data to keep, mount points, or LVM structures** may you proceed to initialization. If anything looks unexpected, **stop writing and inspect the disk's origin**.

### 4.4. Device Names Can Differ

| Protocol / Instance Type | Common Linux Device Names | Partition 1 Name |
| --- | --- | --- |
| Virtio block on many I/O-optimized ECS | `/dev/vdb`, `/dev/vdc` | `/dev/vdb1`, `/dev/vdc1` |
| NVMe on supported instances/disks | `/dev/nvme1n1`, `/dev/nvme2n1` | `/dev/nvme1n1p1` |
| Some legacy non-I/O-optimized instances | `/dev/xvdb`, `/dev/xvdc` | `/dev/xvdb1` |

Never hardcode block device names in fleet-wide scripts. Attachment order can shift after detach/attach or reboots; **filesystem UUIDs** or stable disk identifiers are far more reliable for persistent mount configs.

## 5. Initializing a New Linux Data Disk: GPT, ext4, and Mount

### 5.1. Step 1 — GPT Partition or Raw Disk Filesystem?

- **GPT** is recommended, especially for disks **larger than 2 TiB** or likely to grow past 2 TiB. GPT also supports managing multiple partitions.
- **MBR** has roughly a **2 TiB** limit for standard partitions; avoid it if large expansion is planned.
- **Raw disk filesystem** (formatting `/dev/vdb` directly) can be used if only one filesystem is needed and no partitions are desired. Note that `/dev/vdb1` will not exist for `growpart` later.

This lesson uses **GPT + one ext4 partition** to illustrate the clear boundary between **block disk**, **partition**, and **filesystem**. That layout is not mandatory for every data disk.

### 5.2. Step 2 — Creating GPT and Partition (Verified Empty Disk Only)

> **DESTRUCTIVE COMMANDS — ONLY FOR BRAND-NEW EMPTY DATA DISKS.** Replace `/dev/vdb` with the device name you **manually verified**. Never run on the root disk, snapshot disks, or disks containing data.

~~~bash
# (1) Re-verify the device inside the same SSH session.
sudo lsblk -f
sudo wipefs -n /dev/vdb

# (2) Create a GPT table. THIS REPLACES ANY EXISTING PARTITION TABLE.
sudo parted --script /dev/vdb mklabel gpt

# (3) Create one partition starting at 1 MiB using 100% of space.
sudo parted --script /dev/vdb mkpart primary ext4 1MiB 100%

# (4) Re-read partition table; some OSes need kernel partition refresh.
sudo partprobe /dev/vdb
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS /dev/vdb
~~~

Expected output shows `/dev/vdb` and child `/dev/vdb1`. On NVMe devices, the partition name is `/dev/nvme1n1p1`. If the new partition does not appear or the kernel reports the device is busy, **do not blindly repeat partition-table commands**; inspect device status and OS state.

### 5.3. Step 3 — Creating ext4 (New, Empty Partition Only)

~~~bash
# DESTRUCTIVE COMMAND: creates an ext4 filesystem on a NEW EMPTY partition.
sudo mkfs.ext4 -L appdata /dev/vdb1

# Verify the created filesystem type and UUID.
sudo blkid /dev/vdb1
sudo lsblk -f /dev/vdb
~~~

If choosing **XFS** instead of ext4, run `sudo mkfs.xfs -L appdata /dev/vdb1`, **only when the disk is completely empty and you have decided on XFS**. Never run both commands on the same partition with data. Never pass `-f` to force formatting if the tool warns an existing filesystem was detected.

### 5.4. Step 4 — Creating the Mount Point and Mounting Manually

~~~bash
# Create the target directory for the application.
sudo mkdir -p /data

# Check beforehand whether the directory already has files or another mount.
sudo ls -la /data
findmnt /data || true

# After verifying /data is safe to mount onto:
sudo mount /dev/vdb1 /data

# Verify the exact filesystem backing /data.
findmnt -T /data -o TARGET,SOURCE,FSTYPE,OPTIONS
df -hT /data
sudo lsblk -f
~~~

**Important effect:** mounting a filesystem onto a **directory that already holds files** **hides** the existing files beneath the mount while active (without deleting them). The application may "not see" old data or start writing to the wrong place if the mount fails. Therefore, use an **empty mount point**; if migrating data from an existing directory, follow a separate backup/copy/verify/cutover procedure.

### 5.5. Step 5 — Setting Directory Permissions

A newly mounted filesystem may have its root directory owned by `root`. Never set `777` just to let the application write data.

~~~bash
# Run ONLY when user and group appuser already exist.
id appuser

# Grant access to the application at the mount point:
sudo chown appuser:appuser /data
sudo chmod 750 /data

# Check owner and permissions after mounting.
ls -ld /data
~~~

For containerized applications, align UID/GID between host and container; assign permissions by UID/GID and filesystem security policies rather than blindly running `chmod 777`. For sensitive data, also review mount options, SELinux/AppArmor, and disk encryption per requirements.

## 6. Persistent Auto-Mount Across Reboots via UUID and `/etc/fstab`

Running `mount /dev/vdb1 /data` applies only for the current boot session; a reboot can leave `/data` as an empty directory on the root disk. Applications may then write data **accidentally onto the system disk**, filling `/` and hiding files once the data disk remounts. Add a **UUID** entry to `/etc/fstab`.

### 6.1. Why Avoid `/dev/vdb1` in `fstab`?

Device names can shift as disks are attached/detached, across NVMe enumeration, instance families, or OS changes. A filesystem UUID remains stable even when device names change.

**Watch out for snapshot clones:** if you attach **two copies of the same filesystem** simultaneously, they may share the **exact same UUID**, causing mount conflicts. Before attaching a clone to the same ECS, plan to inspect and change the UUID on the copy following **ext4/XFS instructions** while unmounted; never change UUIDs casually on the primary disk.

### 6.2. Retrieving the UUID and Editing `fstab` Safely

~~~bash
# Get UUID, filesystem type, and current mount.
sudo blkid /dev/vdb1
findmnt /data

# Back up fstab before editing.
sudo cp -a /etc/fstab "/etc/fstab.bak.$(date +%Y%m%d-%H%M%S)"

# Edit using a root-safe editor wrapper.
sudoedit /etc/fstab
~~~

Append **one line** like the following, replacing the UUID with the **actual value returned by `blkid`**:

~~~fstab
# This UUID is an example only; DO NOT copy into a real ECS.
UUID=12345678-1234-1234-1234-123456789abc  /data  ext4  defaults,nofail  0  2
~~~

Meaning of the six fields:

| Field | Example | Meaning |
| --- | --- | --- |
| 1. `fs_spec` | `UUID=...` | Filesystem to mount; independent of `/dev/vdb1` naming |
| 2. `fs_file` | `/data` | Existing mount point directory in Linux |
| 3. `fs_vfstype` | `ext4` | Must match the actual filesystem; XFS uses `xfs` |
| 4. `fs_mntops` | `defaults,nofail` | Mount options; `nofail` avoids halting boot if the disk is absent |
| 5. `fs_freq` | `0` | Legacy `dump` setting, typically `0` |
| 6. `fs_passno` | `2` | Boot-time fsck order; ext4 data disks typically `2`; XFS commonly `0` per policy |

**Never copy the sample UUID.** For XFS, use e.g. `UUID=<real-uuid> /data xfs defaults,nofail 0 0`.

### 6.3. Testing `fstab` Before Rebooting

~~~bash
# Check syntax/mount relationships if your mount version supports it.
sudo findmnt --verify --verbose

# For an unmounted /data: sudo mount -a attempts to mount all fstab entries.
# If /data is already mounted, test the entry and unmount flow during a maintenance window.
sudo mount -a

# Confirm the RIGHT DISK is backing /data, not just an existing folder.
findmnt -T /data -o SOURCE,TARGET,FSTYPE,UUID,OPTIONS
df -hT /data
lsblk -f
~~~

If `fstab` is wrong, restore the backup and fix it **before** rebooting. In production, run `umount /data` only after stopping writer processes and scheduling downtime.

**The `nofail` pitfall:** `nofail` lets the OS finish booting if the disk is missing, yet **the application must not run "normally" when `/data` is unmounted**. Check `findmnt -T /data` in startup/readiness checks, alert on missing mounts, and consider setting `RequiresMountsFor=/data` in the `systemd` unit to bind the service to the mount. Never enable `nofail` and let apps silently fill the root disk.

### 6.4. Post-Reboot Verification and systemd

Reboot only with an approved plan and permission:

~~~bash
# Only in maintenance/lab, after verifying fstab.
sudo reboot

# After the ECS comes back online, verify:
findmnt -T /data -o SOURCE,TARGET,FSTYPE
df -hT /data
systemctl --failed
journalctl -b -p warning --no-pager
~~~

Example addition to an organization-managed service unit file:

~~~ini
[Unit]
Description=Learning API service
RequiresMountsFor=/data

[Service]
User=appuser
ExecStart=/usr/local/bin/learning-api
Restart=on-failure
~~~

This is a **unit snippet**, not a complete production-ready service; configure binary paths, dependencies, restart policies, and filesystem checks for your environment.

## 7. Choosing a Filesystem: ext4, XFS, GPT, and Optional LVM

### 7.1. ext4 vs. XFS

| Criterion | ext4 | XFS |
| --- | --- | --- |
| Popularity | Very common across Linux | Popular for large files, parallel workloads |
| Format | `mkfs.ext4 /dev/vdb1` | `mkfs.xfs /dev/vdb1` |
| Grow capacity | `resize2fs` after disk/partition expansion | `xfs_growfs` on the **mounted mount point** |
| Shrink filesystem | Possible under some **offline** conditions | Shrinking is not supported via standard procedures |
| Check/repair | `e2fsck` when filesystem is **unmounted** | `xfs_repair` when filesystem is **unmounted** |
| Best suited for | General-purpose apps, logs, small/medium files | Large datasets, parallel I/O, write-heavy systems |
| Notes | Mind inode counts, reserved blocks, kernel | Cannot shrink; mount options and tools must match |

Never pick a filesystem based on "XFS is always faster than ext4." Real performance also depends on **cloud disk IOPS/throughput, instance I/O quotas, block size, fsync, queue depth, workload pattern, and caching**. Benchmark your workload in a production-like environment.

### 7.2. Why Is GPT Recommended?

GPT supports disks larger than MBR and offers flexibility when resizing partitions. For new disks that may grow past **2 TiB**, initializing with GPT upfront avoids complex or risky MBR conversions later. However:

- **GPT does not automatically expand the filesystem** when disk capacity increases.
- If the filesystem sits directly on a raw disk, there is no partition for `growpart`.
- If using **LVM**, the partition is only an input Physical Volume; you must also expand PV/VG/LV.

### 7.3. When Is LVM Needed?

**Logical Volume Manager (LVM)** adds a logical layer between physical block devices and filesystems:

~~~mermaid
flowchart TB
  D1["Cloud disk A /dev/vdb"] --> P1["Partition/PV /dev/vdb1"]
  D2["Cloud disk B /dev/vdc"] --> P2["Partition/PV /dev/vdc1"]
  P1 --> VG["Volume Group vgdata"]
  P2 --> VG
  VG --> LV1["Logical Volume lvdata"]
  VG --> LV2["Logical Volume lvlogs"]
  LV1 --> FS1["XFS mounted /data"]
  LV2 --> FS2["ext4 mounted /logs"]
~~~

LVM helps when flexible volume management, multiple logical volumes, or pooled capacity is required. On the other hand, it increases complexity for backups, monitoring, and scaling. If an LVM volume **spans multiple cloud disks**, losing one disk can corrupt the entire volume; **LVM does not replace RAID or backups**.

You do not need LVM on every single-disk ECS. The main practice exercises use one direct ext4 partition for clarity.

## 8. Expanding a Data Disk: Four Layers to Grow in Order

A common mistake is resizing a cloud disk from 100 GiB to 200 GiB in the ECS Console, only to see `df -h /data` still reporting 100 GiB. Increasing cloud disk capacity **does not automatically grow the filesystem**.

~~~mermaid
flowchart LR
  C["ECS Console / API: 100 GiB → 200 GiB"] --> B["Kernel sees 200 GiB block device"]
  B --> P["Grow GPT partition /dev/vdb1"]
  P --> L{"Using LVM?"}
  L -->|"No"| F["Grow ext4/XFS"]
  L -->|"Yes"| V["pvresize → lvextend → grow filesystem"]
  V --> F
  F --> DF["df -hT /data confirms usable capacity"]
~~~

**Cloud disks do not support shrinking capacity directly**; to downsize, you normally create a smaller disk and **migrate data** safely. Even though ext4 supports offline shrinking at the filesystem layer, that **does not mean** the cloud disk service lets you shrink disk billing size.

### 8.1. Step 0 — Pre-Checks and Snapshot

Before expanding capacity:

1. Record **Disk ID, ECS Instance ID, device, partition, UUID, filesystem type, mount point, and filesystem usage**.
2. Check whether the attached disk and instance/kernel support **online resize** or require offline resizing.
3. Take a recent **snapshot**; for databases, ensure application-consistent snapshots or native database backups.
4. Confirm target capacity is supported and matches quotas, billing, and Region rules.
5. For sensitive systems, schedule **maintenance**, rollback plans, monitoring, and approvals.

Read-only status checks:

~~~bash
lsblk -o NAME,SIZE,TYPE,FSTYPE,UUID,MOUNTPOINTS
df -hT /data
findmnt -T /data -o SOURCE,TARGET,FSTYPE,OPTIONS
sudo parted -s /dev/vdb print
~~~

**Large-data warning:** ECS documentation warns that certain **older kernels** combined with **pre-resize ext4 disks larger than 16 TiB** and sizes not divisible by 8 GiB can suffer corruption during online expansion. For large volumes, review kernel/OS compatibility in official resize documentation first.

### 8.2. Step 1 — Increase Cloud Disk Capacity in Alibaba Cloud

In **ECS Console → Block Storage → Cloud Disks**, select the target Disk ID and choose **Resize/Scale Out**. Select online or offline per supported features and operational rules.

- **Online:** expands capacity while attached to a running ECS if supported, followed by growing the partition/filesystem.
- **Offline:** if required by the product/OS, you may need to stop or restart the ECS at a planned window.
- Some setups allow **Cloud Assistant** to expand partitions and filesystems directly from the console; inspect the result. If automated expansion succeeded, **do not blindly run `growpart` again** afterward.

Verify block device capacity afterward:

~~~bash
lsblk -b -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
sudo parted -s /dev/vdb print
~~~

If Linux does not see the new capacity yet, follow OS/kernel rescan or reboot steps per ECS guidance. **Never modify partitions while the kernel still reports the old disk size.**

### 8.3. Step 2 — Grow the GPT Partition (e.g., `/dev/vdb1`)

Assuming the cloud disk **has grown**, partition 1 is the **last partition**, all free space sits immediately behind it, and there is no LVM or trailing partition:

~~~bash
# Check first; proceed only after verifying Disk ID and partition.
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS /dev/vdb
sudo parted -s /dev/vdb print free

# After snapshot and verifying layout compatibility, grow partition 1.
# Requires growpart (e.g., package cloud-guest-utils / cloud-utils-growpart).
sudo growpart /dev/vdb 1

# Verify the partition is now larger:
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS /dev/vdb
~~~

NVMe uses **different partition names**, e.g., `sudo growpart /dev/nvme1n1 1` followed by filesystem growth on `/dev/nvme1n1p1`. For **multi-partition** layouts, complex GPT layouts, LVM, or tools lacking online support, follow a tailored plan; never blindly grow "partition 1."

### 8.4. Step 3a — Grow ext4

For an **ext4 filesystem on `/dev/vdb1`**, after the partition has grown:

~~~bash
# After backup, confirming EXT4 + exact partition:
sudo blkid /dev/vdb1
sudo resize2fs /dev/vdb1

# Verify kernel and filesystem see the new capacity:
df -hT /data
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS /dev/vdb
~~~

`resize2fs` can grow mounted ext4 filesystems online when supported by the kernel and filesystem; older systems or special layouts may require offline resizing. **Never run `resize2fs` on XFS.**

### 8.5. Step 3b — Grow XFS

If `/dev/vdb1` uses **XFS** and is mounted at `/data`, after the partition grows:

~~~bash
sudo blkid /dev/vdb1
findmnt /data

# XFS grows by passing the active mount point path:
sudo xfs_growfs /data

df -hT /data
~~~

**Do not run `xfs_growfs /dev/vdb1` out of habit from ext4**: in current versions, the argument is normally the **mount point path**. XFS does not support shrinking filesystems via standard procedures.

### 8.6. If the Filesystem Sits Directly on a Raw Disk

For a raw disk formatted directly like `/dev/vdb`, **there is no `/dev/vdb1` for `growpart`**. Once block capacity increases, run the filesystem-specific command on the raw device or mount point:

~~~bash
# Example ONLY if /dev/vdb itself is ext4, not a partition container:
sudo resize2fs /dev/vdb

# If /dev/vdb is XFS, mounted at /data:
sudo xfs_growfs /data
~~~

These two commands are **mutually exclusive branches**; never run both sequentially on the same filesystem.

### 8.7. If Using LVM

When the filesystem resides on `/dev/vgdata/lvdata` backed by PV `/dev/vdb1`:

~~~bash
# After cloud disk and partition have grown:
sudo pvs
sudo vgs
sudo lvs

# Grow the physical volume.
sudo pvresize /dev/vdb1

# Grow the LV, e.g., consuming 100% of free extents in the VG.
sudo lvextend -l +100%FREE /dev/vgdata/lvdata

# Choose ONLY the command matching your filesystem:
# If ext4:
sudo resize2fs /dev/vgdata/lvdata

# If XFS mounted at /data:
sudo xfs_growfs /data
~~~

This is an **illustrative operation template**. In production, inspect the actual layout via `pvs/vgs/lvs` and **run only the matching filesystem branch**. If the VG has multiple PVs/LVs or snapshots/RAID/thin provisioning, plan separately. Do not alter UUIDs/`fstab` if the filesystem was not recreated and the mount source remains valid.

## 9. Snapshots, Data Consistency, and Recovery

### 9.1. What Are Snapshots Used For?

ECS cloud disk snapshots capture block disk state at a point in time, useful for:

- Recovering data before filesystem mistakes or software deployments.
- Creating new data disks from snapshots to clone data across authorized environments.
- Scheduled periodic backups via **automatic snapshot policies** and retention rules.
- Preparing restore points before resizing, repartitioning, releasing, or migrating.

**Snapshots do not equal application-consistent business backups.** If a database has active transactions or multiple disks form one dataset, a single snapshot may only be crash-consistent or lack cross-service consistency. Use **quiescing**, native backups (such as database backups), transaction/log backups, and periodic restore drills.

### 9.2. Before Taking a Critical Snapshot

1. Confirm the **snapshot targets the right Disk ID**, account, and Region.
2. If application consistency is required, pause/flush critical writes or use a supported application/database backup method.
3. Create the snapshot and wait for completion before starting risky changes.
4. Apply naming/tags and retention rules; monitor snapshot storage costs.
5. Test **creating a new disk from the snapshot and mounting it** in an isolated environment before trusting recoverability.

### 9.3. Disks Created from Snapshots Already Contain Data

Never run `mkfs` on a disk created from a snapshot. Instead:

~~~bash
sudo lsblk -f
sudo blkid
sudo wipefs -n /dev/vdc
# Mount only the verified partition and filesystem from the snapshot.
sudo mkdir -p /mnt/restore-check
# Example: sudo mount -o ro /dev/vdc1 /mnt/restore-check
~~~

**Important:** a snapshot clone may carry the **same filesystem UUID as the original disk**. If you attach the clone to an ECS still holding the original disk, identify devices carefully and resolve UUID conflicts per Alibaba Cloud guidance before adding to `fstab`; with XFS, you may need special mount options or an offline UUID change on the clone. Never "reformat to remove duplicate UUIDs."

**Rolling back a snapshot onto an existing disk** overwrites its current state, losing all changes made after the snapshot. This is a **data-impacting recovery operation** requiring approval and proper backups.

## 10. Safely Detaching, Moving, and Releasing Data Disks

### 10.1. Detach Procedure on Linux

Example moving `/dev/vdb1` mounted at `/data` to another ECS:

1. Announce maintenance; **stop applications**, queue workers, cron jobs, and any processes writing to `/data`.
2. Back up/snapshot and verify no active writes remain.
3. Use `lsof`/`fuser` to detect processes holding the mount open.
4. Unmount **inside Linux** using `umount`, confirming it is no longer mounted.
5. If `fstab` has an auto-mount entry for the disk being moved, **comment out or remove that exact entry** so future reboots don't mount the wrong disk or fail.
6. **Detach** the disk in the ECS Console and wait for **Unattached** state.
7. Attach to the target ECS in the **same Zone (or under supported zone-redundant exceptions)**; verify UUID, mount point, permissions, and test data.

Inspection commands:

~~~bash
# Verify mount and active processes using it.
findmnt -T /data
sudo fuser -vm /data

# Only after apps have stopped and write I/O has ceased:
sudo sync
sudo umount /data

# Re-check before clicking Detach in Console.
findmnt /data || true
lsblk -f
~~~

If `umount` reports `target is busy`, **never force-unmount** or force-detach while writes are ongoing. Find the process, stop it cleanly, and retry; `umount -l` delays detachment and is not a safe default for moving an active disk.

### 10.2. Detach Does Not Mean Release

- **Detach:** disconnects the cloud disk from the ECS; the standalone disk persists and **may continue incurring charges**.
- **Release:** deletes the cloud disk per product and billing terms; data on the disk is lost without external copies/recovery.
- **Release Disk With Instance:** controls whether a data disk is deleted alongside the ECS. Verify at creation/attachment time, especially for critical data.
- **Automatic snapshots:** options that delete automatic snapshots when releasing a disk can affect recoverability; read carefully before confirming.

Avoid auto-release disks for critical data when organizational policy requires keeping disks after instance termination; conversely, do not keep unowned disks/snapshots indefinitely and inflate bills.

### 10.3. Multi-Attach Limitations

Certain **ESSD/ESSD AutoPL** types on **NVMe-supported** ECS instances can enable **multi-attach** at creation. This **does not mean** two ECS instances can safely mount the same standard ext4 or XFS filesystem and write concurrently. Standard filesystems do not coordinate metadata across hosts, causing **corruption**.

To write concurrently to one disk from multiple ECS instances, you need a vendor-supported **cluster-aware filesystem** and coordination layer. For most shared-file needs, evaluate **NAS** or **OSS** object storage instead of multi-attach.

## 11. Monitoring, Performance, Security, and Cost

### 11.1. Metrics to Watch

| Layer | Inspection Command / Source | What to Detect |
| --- | --- | --- |
| Filesystem capacity | `df -hT /data`, `df -i /data` | Exhausting bytes **or inodes**, even when disk space remains |
| File/directory growth | `du -sh /data/*`, `find`, log rotation | Rapidly growing folders/logs, deleted files still held open |
| Block I/O | `iostat -xz 1`, `lsblk`, ECS disk metrics | Latency, IOPS, throughput, queue depth, and saturation |
| CPU/memory/OS | `top`, `vmstat`, OS journal | App bottlenecks rather than disk bottlenecks |
| Cloud disk state | ECS Console, CloudMonitor/CloudMonitor Agent | Offline/unattached disk, health errors, exceeding quotas/IOPS |
| Application mounts | `findmnt -T /data`, systemd readiness checks | Missing mount causing apps to write onto the root disk |
| Snapshots & backups | ECS snapshot tasks/policies, restore tests | Stalled backups, expired snapshots, failed restores |
| Cost | Billing/Cost Management, tags | Unattached cloud disks, long-retained snapshots, oversized disks |

Example checks:

~~~bash
df -hT /data /
df -i /data
findmnt -T /data -o SOURCE,TARGET,FSTYPE,OPTIONS
sudo du -sh /data/* 2>/dev/null

# Install the sysstat package if iostat is not present.
iostat -xz 1
~~~

**Note:** **filesystem usage** metrics such as `% used` on `/data` are not necessarily visible from external cloud disk metrics alone. CloudMonitor Agent or an in-OS observability tool may be needed to report mount points, inodes, and used space.

### 11.2. IOPS, Throughput, and Latency

- **IOPS:** read/write operations per second, critical for random I/O and small files.
- **Throughput:** data transferred per second, critical for large files, media, and backups.
- **Latency:** completion time per I/O operation, directly impacting database/API response times.
- **Queue depth / utilization:** pending I/O depth, helpful for spotting saturation.

Overall performance is bounded by **min(disk capability, instance I/O capability, OS/filesystem/application)** and exact settings. Increasing disk capacity does not necessarily scale IOPS linearly; check ESSD tier, Performance Level, quotas, and pricing rules.

### 11.3. Data Security

- **RAM least privilege:** only authorized operators/automation may create, attach, detach, resize, release cloud disks, or manage snapshots.
- **Encryption at rest:** enable cloud disk encryption with **Key Management Service (KMS)** when required. For customer-managed keys, manage RAM/KMS permissions, lifecycle, and rotation policies.
- **Encryption does not replace authorization:** applications permitted to read a mounted filesystem still read decrypted data from the service.
- **Linux access controls:** owner/group, POSIX modes, ACLs, SELinux/AppArmor, and secret hygiene protect files per application.
- **Backup & recovery:** verify restore procedures before signing off on critical data systems.
- **Data residency:** cloud disks and snapshots obey Region/Zone, copy policies, and organizational data-residency requirements.

### 11.4. Cost and Lifecycle

Cloud disks incur fees by **disk type, capacity, billing method, performance options**, and attached services; snapshots also incur charges per current policy. Creating a disk and forgetting to release it can still incur charges **while unattached**. Choose retain/release policies based on data retention needs, tag `owner`, `environment`, `cost-center`, `retention`, and schedule unattached-disk reviews.

Do not treat "quick format then snapshot rollback" as a free experiment; it still carries data risk and snapshot/I/O costs. Never delete the last snapshot before confirming an alternative backup exists.

## 12. Common Errors and Diagnostic Sequence

| Symptom | Likely Cause | Diagnostic Direction |
| --- | --- | --- |
| Cloud disk attached, missing in `df -h` | Unformatted or unmounted | `lsblk -f`, `blkid`, `findmnt`; never format if disk has data |
| `mkfs` warns filesystem already exists | Disk already initialized or from snapshot | **Stop**, check disk origin; never add `-F`/`-f` to force |
| `mount: unknown filesystem type` | Wrong type, missing driver/tool, corrupt FS | `blkid`, `dmesg`, journal; specify actual FS type |
| Mount reports `wrong fs type, bad superblock` | Wrong partition, FS corruption, damaged data | Snapshot, verify device/FS; offline fsck/repair per procedure |
| After ECS reboot, `/data` is empty | Missing `fstab`, bad entry, or failed mount | `findmnt -T /data`, `systemctl status data.mount`, `journalctl -b` |
| Slow boot or dropped to emergency mode | Wrong UUID, missing disk, broken/duplicate `fstab` | Use VNC/Workbench emergency console, restore `fstab` from backup |
| `nofail` lets app write onto `/` | Mount absent yet app starts anyway | Verify mount before starting; use `RequiresMountsFor`, health checks |
| `/dev/vdb` name changed | Block device order shifted after attach/reboot | `lsblk`, serial/UUID; use UUID instead of device names in `fstab` |
| `umount: target is busy` | App/container/process still holds `/data` | `fuser -vm /data`, stop services; do not force detach |
| Added 100 GiB, `df -h` unchanged | Only cloud disk resized; partition/FS unexpanded | Compare `lsblk` vs. `df`; run `growpart`/`resize2fs` or `xfs_growfs` per type |
| `resize2fs: Bad magic number` | Targeting XFS/other type or wrong device | `blkid`, `lsblk -f`; XFS uses `xfs_growfs` on mount point |
| `growpart` does not expand | Kernel hasn't seen capacity, non-last partition, complex layout | `parted print free`, check Console/kernel resize |
| Space remains, yet `No space left on device` | Out of inodes, quota, or accidentally writing to root disk | `df -i`, `df -hT /data /`, verify active mount |
| `Permission denied` at `/data` | Root directory owned by root, container UID/GID mismatch | `ls -ld`, `id`, ACLs; avoid chmod 777 |
| Snapshot disk attached to same ECS fails mount (duplicate UUID) | Clone shares UUID with source disk | Identify device, change clone UUID offline per docs |
| Disk won't attach to another ECS | Different Zone, unsupported billing/type/instance | Check Zone, instance compatibility, disk status |
| Detached disk still billed | Detach does not delete resource | Check Billing, Unattached disks list; release carefully |
| Two ECS instances write same disk, data corrupts | Standard ext4/XFS used on multi-attach | Stop I/O, restore from backup, redesign with cluster FS/NAS |

**Ordered troubleshooting sequence:** verify Disk ID in Console → inspect `lsblk/blkid` → identify partition and filesystem → check mount point/UUID/`fstab` → check app permissions → check I/O metrics and kernel logs → check snapshots, billing, and lifecycle. Any filesystem modification must have a **snapshot/backup and maintenance window**.

## 13. Comprehensive Lab: Creating, Mounting, Resizing, and Moving a Disk

### Scenario

A learning platform runs a Spring Boot application on Linux ECS. Logs and uploads are currently written to the root filesystem, filling up the system disk during traffic spikes. Operations decides to provision a **100 GiB data disk**, mount `/data`, move app data there, configure auto-mount, and later expand it to **200 GiB** as needed. Afterward, rehearse detaching and attaching it to a standby ECS in the same Zone.

### Tasks

1. Draw a diagram from **ECS instance → cloud disk → partition → ext4/XFS → mount point → application**, clearly separating system disk and data disk.
2. Build a checklist cross-referencing **Disk ID, instance ID, Region, Zone, device, filesystem, and backup** before running `parted` or `mkfs`.
3. Create a GPT partition and ext4 **on a new, empty data disk**, mount `/data`, and verify `findmnt` and `df -hT`.
4. Retrieve the filesystem UUID, update `fstab`, and test so ECS auto-mounts after reboot. Explain `nofail` and the risk of writing to the root disk.
5. Migrate existing uploads/logs to the data disk using a plan with **pause writes → copy/preserve metadata → verify → switch path → rollback**; do not delete originals until verified.
6. Walk through expanding the disk from 100 to 200 GiB. Distinguish growth across **block disk**, **partition**, and **filesystem**; write ext4 and XFS commands as **two separate branches**.
7. Set up monitoring for `/data` covering **% bytes, % inodes, IOPS, latency, snapshot age, missing mount**, and cost alerts.
8. Rehearse detaching: stop Spring Boot and containers using `/data`, run `fuser`, `umount`, edit `fstab`, detach, and attach to a standby ECS in the same Zone; verify data.
9. Assess the risks of mounting one ext4 data disk on two ECS instances simultaneously; explain when to switch to NAS or OSS.
10. Build a backup/restore plan and analyze the case "a new disk created from a snapshot has a **duplicate UUID** with the original disk."

### Verification Matrix

| Item | PASS Evidence |
| --- | --- |
| Accurate disk identification | Disk ID/size/serial match between Console and OS; system disk untouched |
| Safe initialization | Only verified empty new disks run `mkfs`; snapshot disks never formatted |
| Mount | `findmnt -T /data` points to the right filesystem, type, and UUID |
| Persistence | `fstab` has real UUID; `/data` stays mounted after reboot |
| Permissions | Application writes to directory without `chmod 777` |
| Resize | Both `lsblk` and `df -hT /data` reflect new capacity |
| Backup | Snapshot completed with restore test evidence |
| Detach | Zero active I/O, `umount` succeeded prior to detach |
| Monitoring & cost | Alerts configured for bytes/inodes, missing mount, and unattached disk costs |
| Security | IAM/KMS and OS permissions align with application data sensitivity |

### Self-Check Questions

1. If a newly attached data disk does not appear in `df -h`, is it definitely empty and ready for `mkfs`?
2. What is the difference between cloud disk capacity, partition size, and filesystem size?
3. Why should `/etc/fstab` use `UUID=...` instead of `/dev/vdb1`?
4. If `/data` is mounted over a folder that already contains files, are the old files immediately deleted?
5. Why is `nofail` helpful for booting ECS yet insufficient to protect application data?
6. How do filesystem expansion commands differ between ext4 and XFS?
7. After a disk grows from 100 → 200 GiB, why might `df -h` still show 100 GiB?
8. Do snapshots automatically guarantee transactional consistency for a database actively processing writes?
9. Does detaching a disk automatically stop billing for it?
10. Why shouldn't two ECS instances simultaneously mount the same standard ext4 disk read-write?
11. If you create a disk from a snapshot and attach it to the ECS containing the original disk, what UUID risk arises?
12. When `No space left on device` occurs even though `df -h /data` shows free space, what should you check next?

**Answer guidance:** (1) No; inspect with `lsblk/blkid`; (2) all three layers must expand in order; (3) device names can change; (4) they are hidden while mounted; (5) apps can write to the root disk if mount fails; (6) `resize2fs` for ext4, `xfs_growfs` on mount point for XFS; (7) partition/filesystem not grown yet; (8) no, requires application-consistent backups; (9) no; (10) metadata corruption without cluster coordination; (11) UUID conflict; (12) `df -i`, quotas, and the actual mount point.

## 14. Summary and Official Documentation

**An ECS data disk is block storage; Linux only uses it as a directory after formatting a filesystem and mounting it.** The safe workflow is **identify exact Disk ID → verify whether data exists → initialize only if genuinely empty → mount → configure UUID/fstab → secure permissions and snapshots → monitor → expand layers in order → unmount before detach/release**. In production, prioritize data recoverability over speed and never confuse a data disk with the system disk.

### Official Alibaba Cloud References to Verify Current Behavior

- [ECS — Create and use data disks](https://www.alibabacloud.com/help/en/ecs/user-guide/create-and-use-a-data-disk)
- [ECS — Data disk initialization overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-27)
- [ECS — Initialize a data disk (Linux)](https://www.alibabacloud.com/help/en/ecs/user-guide/initialize-a-data-disk-whose-size-does-not-exceed-2-tib-on-a-linux-instance)
- [ECS — Attach a data disk](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-a-data-disk)
- [ECS — Auto-mount a data disk with UUID in fstab](https://www.alibabacloud.com/help/en/ecs/user-guide/configure-uuids-in-the-fstab-file-to-automatically-attach-data-disks)
- [ECS — Resize a disk on Linux](https://www.alibabacloud.com/help/en/ecs/user-guide/resize-linux-cloud-disks)
- [ECS — Offline extend partitions and file systems on Linux](https://www.alibabacloud.com/help/en/ecs/user-guide/offline-extend-partitions-and-file-systems-on-a-data-disk-of-a-linux-instance)
- [ECS — Detach a data disk](https://www.alibabacloud.com/help/en/ecs/user-guide/detach-a-data-disk/)
- [ECS — Create a data disk from a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-cloud-disk-using-a-snapshot)
- [ECS — Change UUID of a disk partition](https://www.alibabacloud.com/help/en/ecs/user-guide/modify-the-uuid-of-a-disk)
- [ECS — Cloud disk encryption](https://www.alibabacloud.com/help/en/ecs/user-guide/encryption-overview)
- [ECS — FAQs about attaching, initializing and releasing disks](https://www.alibabacloud.com/help/en/ecs/disk-attachment-initialization-and-release-faqs)
- [ECS — Persist startup configurations](https://www.alibabacloud.com/help/en/ecs/start-configuration-cure)

# Mounts, Virtual File Systems, and Coordinating Multiple File System Types

## 1. Why does an operating system need multiple file systems?

A computer typically stores many kinds of data with different characteristics. An operating system may boot from a local file system, attach additional data volumes, expose process information as files, provide devices through nodes under `/dev`, access shared directories over a network, and create temporary file systems in RAM.

If each type of file system forced applications to use a separate set of APIs, programs would have to know whether data resides on ext4, XFS, NFS, tmpfs, or another source. Linux and many operating systems solve this problem with a unified abstraction layer.

On Linux, the **Virtual File System (VFS)** provides a common interface for file and directory operations. **Mount** attaches a file system into the directory tree visible to processes. As a result, multiple file systems can coexist in a single path namespace.

This topic belongs to the File Systems chapter of Computer Science System Foundations. It connects file systems, the kernel, memory, devices, networking, and containers to explain how a path is resolved, how data flows through VFS to a specific file system, and why mount namespaces affect what each process sees.

## 2. Directory trees and mount points

In Unix-like OSes, processes access data through a unified path tree starting from `/`. A file system can be attached at a directory in this tree, called a **mount point**.

Example:

~~~text
/
├── bin
├── etc
├── home
│   └── users
├── proc
├── sys
├── dev
├── var
└── data       <- data file system mounted here
~~~

Suppose a data partition is mounted at `/data`. When an application opens `/data/report.csv`, the kernel resolves the path components from `/`, reaches the `/data` mount point, and then continues lookup inside the file system attached there.

A mount point is usually an existing directory. When a file system is mounted on top of it, the directory's previous contents are obscured in the current mount tree; the old data is not automatically deleted. When the file system is unmounted, the old contents of the mount point directory reappear.

### 2.1. Mounting is not copying data

Mounting does not copy all data into the target directory. It attaches the root of a file system or an existing directory tree to a location in the namespace. Subsequent read/write operations are routed to the corresponding file system.

Example:

~~~bash
mount /dev/sdb1 /data
~~~

This command asks the kernel to attach the file system on device `/dev/sdb1` at `/data` with the appropriate file system type and options. It does not move old files from the `/data` directory onto the new device.

### 2.2. Nested mounts

A mount point can lie inside an already-mounted file system:

~~~text
/
└── data              <- file system A
    ├── archive
    └── current       <- file system B nested mount
~~~

The path `/data/archive` belongs to file system A, while `/data/current` belongs to file system B. A single path tree can traverse multiple different file systems.

## 3. Virtual File System (VFS)

VFS is an abstraction layer in the kernel that enables syscalls such as `open()`, `read()`, `write()`, `mkdir()`, `stat()`, and `rename()` to work with many file systems through a common operation model.

~~~mermaid
flowchart TD
    A["Application"] --> B["System calls: open/read/write/stat"]
    B --> C["VFS in the kernel"]
    C --> D["File system driver"]
    D --> E["Block device / network / device / data source"]
    E --> F["Data and metadata"]
~~~

When an application calls `open("/data/a.txt")`, VFS participates in path resolution, permission checks, and dispatching the operation to the file system managing the corresponding mount. The specific file system decides how to locate metadata and read data.

### 3.1. VFS is not a file system that stores data

VFS does not format partitions itself and does not define a specific on-disk data layout. It is an interface layer in the kernel. ext4, XFS, Btrfs, NFS, procfs, and tmpfs are concrete file systems or file system drivers that VFS can use.

### 3.2. Important VFS objects

Linux VFS uses several central data structures:

- **Superblock**: represents a mounted file system or file system instance; holds file-system-level information and operations.
- **Inode**: represents a file system object such as a file or directory; holds metadata and related operations. On-disk inodes and in-RAM inode objects are related but not the exact same thing.
- **Dentry (directory entry)**: represents a name component during path lookup, linking a name to an inode or a nonexistent state. The dentry cache speeds up path lookups.
- **File object (`struct file`)**: represents an open file instance in the kernel, holding state such as read/write position, open flags, and file operations.
- **Mount object**: attaches a file system tree or part of that tree to a location in a mount namespace.

These objects let the kernel handle paths and file descriptors uniformly even when data resides on different file systems.

### 3.3. Inodes, dentries, and file descriptors differ

Three easily confused concepts:

1. An inode describes a file system object and its metadata.
2. A dentry associates a name in a directory with an inode during lookup.
3. A file object represents the state of one open instance of a file.

A file descriptor is an integer in a process's descriptor table referencing a file object in the kernel. Two descriptors created via `dup()` can reference the same open file description and share the file offset. Two separate `open()` calls usually create separate open states even when pointing to the same inode.

## 4. Path of a file-open operation

When an application calls:

~~~c
int fd = open("/data/report.txt", O_RDONLY);
~~~

The kernel typically performs the following general steps:

1. Resolve the path starting from the root directory or current working directory.
2. Traverse name components and check mount points if encountered.
3. Look up the dentry cache or ask the file system to find metadata.
4. Check access permissions and related security rules.
5. Create a file object for the open instance and return a file descriptor to the process.

When the application calls `read(fd, ...)`, the kernel uses the file object to find the appropriate read operation. The file system can serve data from the page cache or request the device/network backend to supply the data.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Sys as System call
    participant VFS as VFS
    participant FS as File system driver
    participant Dev as Device/backend
    App->>Sys: open("/data/report.txt")
    Sys->>VFS: Resolve path
    VFS->>FS: Look up dentry/inode
    FS-->>VFS: Metadata and file operations
    VFS-->>Sys: File object
    Sys-->>App: File descriptor
    App->>Sys: read(fd)
    Sys->>VFS: Read via file object
    VFS->>FS: Invoke read operation
    FS->>Dev: Fetch blocks on cache miss
    Dev-->>FS: Data
    FS-->>VFS: Bytes read
    VFS-->>App: read() result
~~~

This is a general model. The exact path varies with caching, file system, direct I/O, network file systems, and other kernel mechanisms.

## 5. Mounting a file system

The user-space `mount` command typically invokes the corresponding system call to ask the kernel to create a mount. Before mounting, the kernel needs to identify the file system, the device or data source, and the options.

Example:

~~~bash
mount -t ext4 /dev/sdb1 /data
~~~

- `-t ext4` specifies the file system type.
- `/dev/sdb1` is the source device.
- `/data` is the mount point.

If the kernel supports auto-detecting the file system, `-t` may not be strictly necessary, though declaring it explicitly makes configurations easier to audit.

### 5.1. Mounting by UUID

Device names such as `/dev/sdb1` can change depending on device detection order. File system UUIDs are usually more stable:

~~~bash
blkid
mount UUID=1111-2222 /data
~~~

The UUID in the example is an illustrative value. Use the actual UUID of the file system.

### 5.2. Automatic configuration via /etc/fstab

`/etc/fstab` describes file systems and how the system mounts them, typically during boot or when requested by an administrator.

Example:

~~~fstab
UUID=1111-2222  /data  ext4  defaults,noatime  0  2
~~~

Fields typically include source, mount point, file system type, mount options, dump flag, and fsck pass number. Detailed meanings depend on tools and file systems.

On systems using systemd, entries in `fstab` can be converted into mount units; options such as `nofail` or `x-systemd.automount` alter boot or mount-triggering behavior. Understand their impact before applying them to file systems holding critical data.

## 6. Mount options

Mount options adjust how a file system is used. Some options apply at the VFS level, while others are specific to a file system or driver.

| Option | General meaning |
|---|---|
| `ro` | Read-only mount |
| `rw` | Allow read/write |
| `nosuid` | Do not honor set-user-ID/set-group-ID effects from files on that mount |
| `nodev` | Do not interpret device nodes on that mount as devices |
| `noexec` | Disallow direct execution of programs from that file system per mount rules |
| `noatime` | Do not update access time on reads per this policy |
| `relatime` | Update access time conditionally to reduce metadata writes |
| `sync` | Request synchronous writes per file system/mount semantics |
| `async` | Allow asynchronous writes per file system default |

Not every option has the same meaning or support across all file systems. Options such as `uid=`, `gid=`, or `credentials=` only apply to certain file systems or network mounts.

### 6.1. Security options

Options such as `nosuid`, `nodev`, and `noexec` are often useful for mounts holding user data or untrusted content.

Example:

~~~bash
mount -o nosuid,nodev,noexec /dev/sdc1 /srv/uploads
~~~

These options reduce certain attack vectors, though they do not replace Unix permissions, ACLs, SELinux/AppArmor, sandboxes, or process privilege controls. `noexec` also does not prevent an interpreter from reading and executing a script file as data if the process has read permission.

### 6.2. Remount

Some options can be changed via a remount operation:

~~~bash
mount -o remount,ro /data
~~~

Whether remounting works and which options can be changed depend on the file system and mount state. Before switching to read-only, check applications writing data and handle open files.

## 7. Bind mounts

A **bind mount** attaches an existing directory or directory tree to another location in the mount namespace. It does not create a new file system and does not copy data.

~~~bash
mount --bind /srv/app/config /etc/myapp
~~~

After this operation, both paths access the same data tree. Changes made through one path can be visible through the other, depending on permissions and mount state.

### 7.1. Bind mounts vs. symbolic links

| Bind mount | Symbolic link |
|---|---|
| A relationship in the kernel's mount tree | A file containing a target path |
| Path lookup enters the attached tree | Path lookup reads and follows the symlink's content |
| Can be scoped within a mount namespace | A file system object that can be shared |
| Can apply mount flags to the mount | Has no separate mount flags |
| Does not need to change the path seen by applications | Applications can still see the symlink component in the path |

### 7.2. Recursive bind mounts

`--bind` attaches the specified directory tree; `--rbind` or `-R` combined with `--bind` can include sub-mounts beneath the source tree.

This matters when a source directory has nested mounts. With a non-recursive bind mount, sub-mounts may not appear as expected at the destination.

### 7.3. Bind mounts do not automatically create independent copies

Both bind-mounted locations normally see the same underlying data. If the goal is a snapshot or an independent copy, use an appropriate file system/storage snapshot, copy, or clone mechanism.

## 8. Overlay file systems

An overlay file system combines multiple directory trees into one unified view. It is commonly used for container images and writable layers.

A typical setup:

- **Lower layer**: read-only layers containing base image content.
- **Upper layer**: writable layer containing container modifications.
- **Work directory**: OverlayFS's internal working directory, usually required to be on the same file system as `upperdir`.
- **Merged directory**: mount point presenting the unified tree to applications.

~~~mermaid
flowchart TD
    A["Application sees merged"] --> B["OverlayFS"]
    B --> C["Upper layer: writable changes"]
    B --> D["Lower layers: read-only image"]
    C --> E["Backing file system"]
    D --> E
~~~

### 8.1. Copy-up

When an application modifies a file that exists only in a lower layer, OverlayFS can copy that file up to the upper layer and apply the change in the upper layer. This mechanism is called **copy-up**.

After copy-up, the application sees the version in the upper layer. Original data in the lower layer remains unchanged.

### 8.2. Whiteouts

When an application deletes a file that exists in a lower layer, the overlay needs to record that the file must be hidden in the merged view. It uses a special object called a **whiteout** to mask the lower file.

Therefore, deleting a file inside a container does not necessarily erase data from the original image layer.

### 8.3. Overlay trade-offs

- Saves space when multiple containers share read-only layers.
- Provides a separate writable environment for each container.
- Copy-up can make the first write operation expensive.
- Performance depends on the backing file system and workload.
- Deleting/renaming, hard links, xattrs, and metadata have specific overlay rules.

Do not view the merged view as a standalone file system with no underlying layers. When diagnosing disk usage, distinguish image layers, the writable layer, and volume mounts.

## 9. Pseudo file systems

Some file systems do not store user data the way regular disk file systems do. They provide interfaces to kernel information, devices, or temporary memory.

| File system | Common mount point | Role |
|---|---|---|
| procfs | `/proc` | Process information and certain kernel state |
| sysfs | `/sys` | Device, driver, and kernel object model |
| devtmpfs | `/dev` | Kernel-managed device nodes |
| tmpfs | `/run`, `/dev/shm`, and temporary mounts | Stores temporary data in memory; can use swap |
| cgroup2 | `/sys/fs/cgroup` | Interface for managing and observing process group resources |

### 9.1. procfs

`/proc` exposes information about processes and the kernel through paths such as `/proc/<pid>/status`, `/proc/meminfo`, or `/proc/cpuinfo`.

Contents are typically generated dynamically on read. These files should not be understood as static copies on disk.

### 9.2. sysfs

`/sys` represents device, bus, driver, and kernel attribute objects. Some files allow writing to request device or kernel configuration changes; therefore, documentation and access permissions must be followed.

### 9.3. devtmpfs

`/dev` holds device nodes so processes can access devices via a file interface. A device node does not hold device data; it is an access point interpreted by the kernel and drivers.

### 9.4. tmpfs

tmpfs stores contents in kernel virtual memory and can be swapped out to a device when the system permits. It can have size and inode limits. Data is normally lost on unmount or reboot.

tmpfs differs from ramfs: tmpfs supports size limits and can swap, whereas ramfs lacks the same standard limits/swap mechanism.

## 10. Local file systems

Local file systems typically manage blocks on devices or volumes that the kernel accesses as block devices.

Some examples:

| File system | General characteristics |
|---|---|
| ext4 | Common on Linux, journaling, balances performance and simplicity |
| XFS | Suited for large and parallel workloads; supports large-capacity file systems |
| Btrfs | Copy-on-write, checksums, snapshots, and subvolumes |
| FAT/exFAT | Broad compatibility with removable devices and other systems; metadata/permissions differ from Unix file systems |
| NTFS | Primary Windows file system; supports ACLs and rich metadata |

Each file system has its own characteristics regarding journaling, copy-on-write, checksums, snapshots, quotas, case sensitivity, size limits, and recovery tools.

### 10.1. Not every file system supports the same features

VFS provides a common interface, but it does not give every file system identical capabilities. For example:

- Snapshots may exist in Btrfs or at the volume layer, yet not work the same way across every file system.
- ACLs, xattrs, case sensitivity, and quotas can differ.
- One file system may support hard links; another file system or protocol may have its own restrictions.
- Durability after `fsync()` also depends on the file system, driver, device, and backend.

Applications need to check capabilities rather than assuming every mount supports every operation.

## 11. Network file systems

Network file systems allow processes to access data on another machine over a network protocol. VFS still presents the familiar path interface, but the file system driver must send requests to a server or storage cluster.

### 11.1. NFS

Network File System (NFS) is commonly used to share directories among Unix/Linux machines. Clients mount exports from a server and access them via local paths.

Characteristics to note:

- Latency depends on the network and server.
- Clients can cache data and metadata.
- Locking and cache consistency depend on version, configuration, and application.
- Disconnection can cause syscalls to stall or fail depending on mount options and state.

### 11.2. SMB/CIFS

SMB is commonly used to share files in Windows and mixed-network environments. Linux can mount shares via the CIFS client to access them through normal paths.

Access permissions, identity mapping, credentials, locking, and cache semantics must be configured properly between client and server.

### 11.3. Network file systems are not like local disks

A `read()` call on a network file system may have to wait for the network, server, cache, or locks. Some errors only appear during disconnections or server failovers.

Do not infer that file operations have low latency or consistency identical to a local file system just because the application uses the same POSIX APIs.

## 12. FUSE and user-space file systems

**FUSE (Filesystem in Userspace)** allows implementing file system logic in a user-space process via the kernel FUSE interface.

~~~mermaid
flowchart TD
    A["Application: open/read/write"] --> B["VFS"]
    B --> C["Kernel FUSE"]
    C --> D["User-space file system process"]
    D --> E["Backend: local, network, object storage..."]
    E --> D
    D --> C
    C --> B
~~~

FUSE enables developing file systems without writing an entire file system driver in the kernel. For example, a user-space file system can map data from a remote source or custom format into a directory tree.

Trade-offs:

- Context transitions between kernel and user space introduce overhead.
- If the FUSE process stops or fails, file operations can hang or fail.
- Access permissions and user identity must be checked at both the kernel layer and the daemon.
- Cache, locking, and backend error semantics depend on the implementation.

FUSE does not mean all data is stored in RAM; the backend can be a disk, network, or another service.

## 13. Mount namespaces

A **mount namespace** lets a group of processes have its own view of the mount tree. Two processes can use the same path such as `/data` yet see different file systems if they are in different mount namespaces.

Example:

~~~text
Host namespace:
    /data -> /dev/sdb1

Container namespace:
    /data -> container volume
~~~

Mount namespaces are a key building block of containers. A runtime can create a new namespace, mount a separate root file system, bind-mount necessary directories, and hide mounts that should not appear inside the container.

### 13.1. Namespaces do not automatically copy data

Creating a new mount namespace creates a separate mount view; it does not automatically copy all file system data. Mounts can be shared or propagated between namespaces depending on propagation type.

### 13.2. Observing mount namespaces

Commands:

~~~bash
findmnt
cat /proc/self/mountinfo
lsns -t mnt
~~~

- `findmnt` displays the mount tree in a readable format.
- `/proc/self/mountinfo` describes mounts in the current process's namespace.
- `lsns -t mnt` lists mount namespaces the user has permission to inspect.

`/proc/mounts` also displays mount info, while `mountinfo` adds parent relationships, mount IDs, and propagation details.

## 14. Mount propagation

Mount propagation controls whether mount/unmount events propagate from one mount to another or across namespaces.

Linux has main types:

- **shared**: mount events can propagate among mounts in the same shared peer group.
- **private**: does not propagate mount events in a shared direction.
- **slave**: receives events from a master but does not propagate back to the master.
- **unbindable**: disallows bind-mounting that tree.

~~~mermaid
flowchart TD
    A["Host mount namespace"]
    B["Container mount namespace"]
    A -->|"shared propagation"| B
    C["Private mount"]
    D["Slave mount"]
    A -->|"master event"| D
    D -. "does not propagate back" .-> A
~~~

### 14.1. Why does propagation matter?

Suppose the host mounts a new volume under `/mnt/shared`. If the corresponding mount is in a shared propagation group, the container namespace can see the new mount. If the mount is private, that event does not automatically propagate to other namespaces.

Propagation affects how container runtimes, systemd, and volume management tools organize mount trees. Misconfiguration can leak unintended mounts into a container or prevent required mounts from appearing.

### 14.2. Checking propagation

`findmnt -o TARGET,PROPAGATION` or reading `/proc/self/mountinfo` helps inspect propagation state. Check both source and destination namespaces when investigating mount events that fail to propagate as expected.

## 15. Coordinating multiple file systems on one machine

A server can combine file systems by purpose:

~~~text
/
├── /                 ext4: operating system
├── /var/lib/app      XFS: application data
├── /home             NFS: shared user directories
├── /run              tmpfs: runtime state
├── /proc             procfs: process information
├── /sys              sysfs: devices and kernel
├── /dev              devtmpfs: device nodes
└── /mnt/archive      NFS or long-term storage file system
~~~

VFS lets applications use unified paths. However, each mount still has its own limits, latency, permissions, caching, and semantics.

### 15.1. Designing mounts by purpose

When splitting file systems:

- Separate fast-growing application data from the root file system to avoid filling up the OS.
- Use temporary file systems for regenerable data that does not need to survive a reboot.
- Use network file systems when data must be shared across machines, while evaluating latency and failure modes.
- Use read-only mounts for immutable data or image layers.
- Use appropriate security mount flags for upload directories and untrusted data.
- Monitor quotas, inodes, and capacity on each mount individually.

Do not split mounts merely to have many partitions. Every extra file system adds capacity planning, backup, monitoring, and troubleshooting requirements.

### 15.2. Example: web server

A web server might use:

- Root file system for OS and packages.
- `/var/lib/web` for application content.
- `/var/log` for logs, with quotas or rotation policies.
- `/srv/uploads` for user files, mounted `nosuid,nodev,noexec` if appropriate.
- `/run` for sockets and temporary state.
- An NFS mount for a content library shared across multiple web nodes.

When `/srv/uploads` fills up, the root file system can still have space. Conversely, if `/var/log` shares a file system with `/`, rapidly growing logs can prevent the OS from writing metadata or updating packages.

## 16. Coordinating file systems in containers

Container runtimes typically combine multiple mount mechanisms:

1. Overlay file system for the container's root file system.
2. Bind mounts for configuration directories or source code.
3. tmpfs for temporary directories or sensitive data that should stay in RAM.
4. Volume mounts for data that must persist beyond the container's lifecycle.
5. Pseudo file systems such as `/proc`, `/sys`, and `/dev` with restricted scope.

~~~mermaid
flowchart TD
    A["Container process"] --> B["Separate mount namespace"]
    B --> C["Overlay root file system"]
    B --> D["Bind mount: config"]
    B --> E["Volume: persistent data"]
    B --> F["tmpfs: temporary data"]
    B --> G["procfs / sysfs / devtmpfs"]
    C --> H["Host kernel and VFS"]
    D --> H
    E --> H
    F --> H
    G --> H
~~~

A container does not have an independent file system kernel. Mounts are created in a separate namespace, yet ultimately still pass through the host kernel.

### 16.1. Volumes vs. writable layers

Files written to the overlay's writable layer are normally tied to the container's lifecycle. When the container is removed, the writable layer can be removed with it. Separately mounted volumes have a more independent lifecycle and are typically used for data that needs to be retained.

A path inside a container is not enough to tell where data resides. Inspect the mount table and runtime configuration to distinguish overlay, bind mount, volume, and tmpfs.

## 17. Differences when operating across file system boundaries

VFS unifies syscalls, but it does not erase boundaries between file systems.

### 17.1. rename and EXDEV

`rename()` is normally atomic when renaming within the same file system under that file system's conditions. If source and destination lie on two different file systems, the operation can fail with `EXDEV` (cross-device link).

Applications must handle this by copying data to the destination and deleting the source after verification. Copy-then-delete is not equivalent to an atomic rename; other processes may observe intermediate states.

### 17.2. Hard links do not cross file systems

A hard link creates another name referencing the same inode. Because inodes belong to one file system, regular hard links cannot link across two different file systems. Symlinks can point across file systems because they store paths.

### 17.3. Inode numbers are not globally unique

An inode value only has meaning within its corresponding file system/device. When comparing file identity, you usually need to combine `st_dev` and `st_ino`; comparing only inode numbers can confuse two files on two different file systems.

### 17.4. Copying metadata

When copying across file systems, not every attribute is preserved:

- Owner/group can change based on privileges and mapping.
- ACLs and extended attributes may not be supported identically by the destination file system.
- Timestamps, sparse layouts, hard links, and file capabilities may require specific options.
- Permission semantics can differ on file systems that do not fully support Unix modes.

For data requiring metadata preservation, choose appropriate tools and options, then verify the result on the destination file system.

## 18. Unmounting and busy file systems

Unmounting detaches a mount from the current mount tree:

~~~bash
umount /data
~~~

Unmounting can fail with a "target is busy" message if a process still uses the directory as its current working directory, holds open file descriptors, or has child mounts.

Investigate:

~~~bash
findmnt -R /data
fuser -vm /data
lsof +D /data
~~~

- `findmnt -R` shows nested mounts underneath.
- `fuser` helps identify processes using the mount.
- `lsof` can list open files; scanning large directories can take time.

### 18.1. Lazy unmount

`umount -l` detaches the mount from the namespace immediately, while active references can continue existing until released. This is not a way to make busy data automatically close or flush.

### 18.2. Force unmount

`umount -f` is suitable only for certain file systems, particularly some network file systems. Forcing an unmount can cause applications to receive I/O errors. Do not use it as a default cleanup step without understanding the impact.

### 18.3. Unmount order

If nested mounts exist, child mounts must normally be unmounted before the parent mount. Another mount namespace can also keep a mount alive after the current namespace unmounts it.

## 19. Consistency, caching, and reliability

Different file systems can provide different semantics for caching, locking, durability, and errors.

### 19.1. Page cache

VFS and file systems usually work with the page cache to hold file data in RAM. Many reads can be served from cache; writes can be buffered prior to writeback.

With network file systems, caching can also exist on both client and server. Caching helps performance, yet requires invalidation and consistency rules so clients see changes at the proper time.

### 19.2. fsync and durability

A successful `write()` does not necessarily mean data is durable on the device. `fsync()` requests synchronizing file data and required metadata per file system semantics; `fdatasync()` focuses on data and metadata needed to retrieve the data.

However, final guarantees also depend on the file system, driver, device, controller cache, and backend. Network file systems can have their own semantics. Applications need to understand the contract of the storage stack they use.

### 19.3. Locking

Locking on local file systems and network file systems can differ in scope, durability, and handling when a client disconnects. Do not assume an in-application lock automatically protects data from all other clients or all network failures.

## 20. Checking and observing mounts

Useful commands:

~~~bash
findmnt
findmnt -T /var/lib/app
findmnt -o TARGET,SOURCE,FSTYPE,OPTIONS,PROPAGATION
mount
df -hT
lsblk -f
cat /proc/self/mountinfo
~~~

Each command answers a question:

| Command | Question |
|---|---|
| `findmnt` | What is in the current mount tree? |
| `findmnt -T path` | Which mount does this path belong to? |
| `mount` | What sources and options do visible mounts have? |
| `df -hT` | Capacity and file system type of each mount? |
| `lsblk -f` | How do block devices, partitions, and file systems relate? |
| `/proc/self/mountinfo` | How does the kernel describe mount ID, parent, and propagation? |

When a path is inaccessible, inspect the mount namespace of the actual process encountering the error. Running `findmnt` in the host shell is not guaranteed to reflect the mount tree of a container or service in another namespace.

## 21. Procedure for diagnosing mount issues

An investigation sequence:

1. Record the path and process encountering the error.
2. Identify the process's mount namespace.
3. Run `findmnt -T <path>` inside the right namespace to identify the mount.
4. Check source, file system type, mount options, and propagation.
5. Check whether the mount point is obscured by another mount.
6. Check block capacity, inodes, quotas, and device status.
7. If it is a network file system, check DNS, routing, server connectivity, latency, and backend state.
8. If it is FUSE, check the user-space daemon and its logs.
9. If unmount fails, find processes, file descriptors, and child mounts holding the mount.
10. Change mounts or restart services only after understanding the impact on open data.

### 21.1. Example: unexpectedly empty directory

If `/data` suddenly appears empty:

- Check `findmnt -T /data` to see if the file system is still mounted.
- Check whether the mount point is obscured by another mount layered on top.
- Identify which namespace is being observed.
- If the mount was lost, old contents may still sit on the underlying root file system beneath the mount point.
- Avoid writing new data into the mount point before confirming the right file system, as you may write onto the root file system and complicate recovery.

## 22. Common misconceptions

| Misconception or wrong action | Consequence | Correct understanding |
|---|---|---|
| Thinking mount copies data | Failing to understand why the old directory is hidden | Mount attaches a file system into the mount tree |
| Thinking VFS is an on-disk file system | Confusing an interface layer with a storage format | VFS is a kernel abstraction |
| Confusing dentry, inode, and file descriptor | Mistakes when analyzing caches and open state | Each object has a distinct role |
| Thinking all namespaces see the same mount tree | Container may not see a host mount | Check mount namespace and propagation |
| Thinking bind mount creates a copy | Modifying one path can affect the other | Bind mount shares the same data tree |
| Thinking deleting a file in overlay deletes the original layer | Misunderstanding image lifecycle | Overlay uses whiteouts and upper layer |
| Thinking tmpfs is unlimited RAM | Can cause memory pressure or inode exhaustion | Monitor size, inodes, and memory pressure |
| Thinking network file systems have local-disk semantics | Overlooking latency, caching, and network errors | Check protocol and failure modes |
| Using lazy unmount for every busy error | Old references remain and apps may keep using them | Find processes and child mounts first |
| Thinking rename is always atomic across all mounts | Getting `EXDEV` or exposing intermediate copy states | Atomic rename normally applies only within one file system |

## 23. Designing and operating mounts safely

When designing a mount tree:

- Choose file systems based on workload and required features.
- Place mount points clearly, avoiding accidental data masking.
- Use UUIDs or stable identifiers instead of mutable device names where appropriate.
- Choose mount options according to security and performance requirements.
- Identify which mounts are required for boot and which can be activated lazily.
- Use namespaces and propagation intentionally in containers.
- Monitor space, inodes, latency, and backend health separately for each mount.
- Test restarts, network loss, unmounting, and restoration in a controlled environment.
- Maintain backup and recovery procedures tailored to each file system.

With network file systems, determine how applications will react when the server disconnects. With tmpfs, account for memory limits. With OverlayFS, monitor upper-layer usage. With FUSE, monitor the daemon process and backend.

## 24. Self-check

1. What is a mount point and how are the old contents of a mount point directory handled?
2. How does VFS help applications work with multiple file systems?
3. How do superblock, inode, dentry, and file object differ?
4. How does a file descriptor relate to a file object?
5. How does a bind mount differ from a symbolic link?
6. What does OverlayFS use lower layers, the upper layer, and whiteouts for?
7. What kinds of data do procfs, sysfs, devtmpfs, and tmpfs provide?
8. Why can network file systems have different semantics from local file systems?
9. Where does FUSE allow file systems to be implemented?
10. How do mount namespaces alter a process's view?
11. How do `shared`, `private`, and `slave` propagation differ?
12. Why can `rename` between two file systems return `EXDEV`?
13. Why cannot regular hard links cross file systems?
14. Why can `umount` report busy?
15. What should be checked when a container cannot see a host mount?

**Answer hints:** A mount point is where a file system is attached and old contents are obscured until unmounted; VFS provides a common interface; superblock represents a file system, inode describes an object, dentry links a name to an inode, file object holds open-instance state; descriptor is an index referencing a file object; bind mount attaches a directory tree while symlink is a file storing a path; OverlayFS merges layers and whiteouts hide deleted lower files; procfs/sysfs/devtmpfs/tmpfs provide process/kernel info, device objects, device nodes, and temporary data respectively; network file systems depend on network/server/cache; FUSE runs file system logic in user space; mount namespaces have separate mount trees; `shared` propagates within a peer group, `private` does not propagate, `slave` receives from master without propagating back; cross-file-system `rename` can return `EXDEV`; hard links reference inodes within one file system; mount busy occurs because processes or child mounts still hold references; inspect namespace and propagation.

## 25. Conclusion

Mounts organize multiple file systems into a unified path tree, while VFS provides a common kernel interface so applications can access files without knowing every detail of the underlying file system. Superblocks, inodes, dentries, file objects, and mount objects cooperate to resolve paths and manage open state. Bind mounts, OverlayFS, pseudo file systems, network file systems, and FUSE expand how the operating system combines local data, temporary data, devices, and remote services. Mount namespaces and propagation govern which processes see which mounts, especially in containers. Despite a unified API, file systems still differ in caching, permissions, durability, locking, and cross-file-system operations; safe operations require inspecting the mount tree in the right namespace and understanding the characteristics of each backend.

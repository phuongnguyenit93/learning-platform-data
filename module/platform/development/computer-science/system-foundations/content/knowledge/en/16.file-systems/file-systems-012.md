# Quotas, Out of Space, Inode Exhaustion, and Open-After-Delete Files

A file system can report being out of space even when the user still sees only small files, or report that a user has exceeded quota while space-checking commands show the disk still has free space. Another commonly confusing situation is deleting a very large log file without seeing free space increase. These phenomena relate to the different resource types a file system manages: data blocks, inodes, metadata, quotas, and remaining references to files.

Within computer system foundations, understanding these phenomena helps operators explain I/O errors, manage storage, and diagnose performance and reliability issues. Developers also need to know how applications respond when write operations fail, how services hold files open, and how to design logs, caches, and temporary data to avoid filling up the system.

## 1. A file system manages multiple types of resources

Storage capacity is not merely the total number of bytes users see in files. A file system also needs space to store metadata, map filenames to storage objects, and manage access permissions.

### 1.1. Data blocks

A data block is the unit of space allocation for file contents on many file systems. Block size and allocation methods depend on the file system. A file with a small logical size can still occupy at least part of an allocation unit; directories and metadata also require space.

When available data blocks are exhausted, operations creating or extending files can fail with `ENOSPC` (No space left on device). The error can occur when writing data, creating new files, extending files, or updating metadata.

### 1.2. Inodes and metadata

On many Unix-like file systems, an inode is the structure storing information about a file object, such as object type, permissions, owner, size, timestamps, and references to data blocks. Filenames are stored in directories and linked to inodes. The name is not the inode itself.

An inode can represent a regular file, directory, symbolic link, or certain other file system object types. Therefore, creating a huge number of small files can exhaust inodes even when total content capacity still remains.

The inode concept is common on ext4 and many Unix-like file systems, yet not every file system manages or exposes inodes the same way. XFS allocates inodes dynamically; on Windows, administrators do not usually track inodes under a Unix model but observe the file system's own metadata structures.

### 1.3. Metadata and reserved space

A file system needs space for allocation tables, journals, metadata trees, directories, free-space maps, and other internal structures. File systems can reserve a portion of space for privileged accounts or for recovery purposes.

For example, ext4 can configure a percentage of blocks reserved for privileged processes. Regular users may see less available space than the unallocated space usable by administrators. Reserved space should not be treated as free space usable at will by every application.

Some file systems use copy-on-write, snapshots, compression, or block sharing. In those cases, actual space usage also depends on references to data blocks and snapshot metadata. Deleting a filename does not necessarily immediately free every block the file ever used.

## 2. File system quotas

Quotas are a mechanism limiting the amount of storage resources a user, group, or project is allowed to use on a file system. Quotas allow multiple users or services to share a storage region without one principal consuming all resources belonging to others.

### 2.1. Common quota types

Quotas typically limit one or more quantities:

- **Block quota:** limits the amount of allocated data space.
- **Inode quota:** limits the number of file objects a principal can create or own.
- **User quota:** applied per user.
- **Group quota:** applied per group.
- **Project or directory quota:** limits the space or inode count of a directory tree or project. Implementation depends on the file system and operating system.

For example, an account might be granted at most 10 GiB and 100,000 inodes. That account can be denied creating new files once all inodes are used even with many GiB still free. Conversely, a single large file can exceed the block quota even when the file count is very small.

### 2.2. Soft limits, hard limits, and grace periods

Some quota systems support two thresholds:

- **Soft limit:** normal threshold. When exceeded, the user may continue using resources for a grace period.
- **Hard limit:** strict limit. Allocations cannot exceed this threshold, unless special policy or privilege permits.

If the soft limit is exceeded past the grace period, the system can deny further allocations until usage drops below the threshold. Presentation and configuration of grace periods vary by platform.

Quotas are a policy specific to the file system or storage layer. They are not synonymous with the total capacity of the partition. Thus, a file system can still have plenty of free space while one user encounters `EDQUOT` (Disk quota exceeded).

### 2.3. Quotas differ from file-system-wide space

You can picture two limits operating simultaneously:

1. The file system must still have resources to allocate.
2. The principal requesting allocation must still have quota remaining.

A write operation succeeds only when the relevant conditions are met. If the file system runs out of blocks, many users may all encounter `ENOSPC`. If only one user exceeds quota, that user can encounter `EDQUOT` while others can still write.

Quotas can also be enforced at another storage layer, such as volume, container, or network storage service capacity limits. When diagnosing, identify precisely which layer holds the limit.

## 3. Distinguishing block exhaustion, inode exhaustion, and quota exceeded

Space-checking and inode-checking commands offer different perspectives. On Linux, you can start with:

~~~sh
df -hT /path/to/dir
df -i /path/to/dir
~~~

- **`df -hT`** displays file system capacity in human-readable units and file system type.
- **`df -i`** displays used inodes, free inodes, and inode usage percentage on file systems reporting this information.

If the capacity column is near 100% while inodes remain plentiful, look for what is consuming blocks. If inodes are near 100% while capacity remains, inspect file and directory counts. If both have room yet an account still cannot write, check quotas, access permissions, and limits at other storage layers.

The `du` command is commonly used to find directories consuming significant space:

~~~sh
du -xhd1 /path/to/dir
~~~

This is GNU `du` syntax on Linux. The `-x` option restricts traversal from crossing into other file systems; `-d 1` limits display depth. On macOS or BSD, equivalent options can differ.

Results from `df` and `du` do not necessarily match. `df` observes usage at the file system level, whereas `du` walks accessible paths in the directory tree. Differences can arise from:

- Files deleted from a directory yet still held open by a process.
- File system metadata and internal structures.
- Snapshots retaining old blocks.
- Sparse files, compression, deduplication, or shared blocks.
- Access permissions preventing `du` from reading the entire directory tree.
- Nested mounts, containers, or different mount namespaces.
- Data being allocated or reclaimed according to file-system-specific mechanisms.

Do not conclude that data is lost just because `df` is larger than the total from `du`. First identify the file system, mount point, access permissions, and remaining references.

## 4. Inode exhaustion despite remaining capacity

Inode exhaustion typically happens when an application creates an enormous number of small files. Examples include a cache creating one file per key, a queue creating one file per job, or an application writing a log file per request without cleaning up old files.

Common symptoms:

- Appending to some existing files succeeds, yet creating new files fails.
- Applications report `ENOSPC` even though `df -h` shows plenty of free capacity.
- `df -i` shows inode usage near 100%.
- Cache, session, temporary, or queue directories contain huge numbers of small entries.

### 4.1. Finding where inodes are consumed

On Linux, you can count files in a directory tree using `find`:

~~~sh
find /path/to/dir -xdev -type f | wc -l
~~~

This command counts only regular files within the specified file system; it does not include all object types such as directories, symbolic links, sockets, or FIFOs. It is a directional measurement, not a substitute for file system inode metrics.

You can find directories holding many entries by aggregating per branch or using dedicated inode-inventory tools. Ensure the command does not scan across mounts outside the investigation scope, especially on servers with multiple volumes.

### 4.2. Remediation

- Identify the application or task creating excessive files.
- Clean up cache files, temporary files, or expired data according to application policy.
- Delete in controlled batches to avoid creating sudden I/O load spikes.
- Adjust storage design, such as consolidating many small records into a database or segmented files where appropriate.
- If legitimate demand grows long-term, expand the file system or move data to a file system with a more suitable inode allocation model.

Do not bulk-delete files based solely on names or ages without understanding the application that owns them. Deleting session, queue, or metadata files by mistake can cause business data loss.

## 5. Deleted files still occupying space

On Unix-like systems, filenames and file objects are two distinct concepts. `unlink()` deletes a name link in a directory. If that was the last link, the inode's link count drops to 0. However, if a process still holds an open file descriptor, the file object and its data blocks continue to exist.

The operating system kernel can free the data only when no name links remain and no active references are using the object. Remaining references can include:

- An open file descriptor in a process.
- A duplicate descriptor created via `dup()` or inherited via `fork()`.
- A memory region still mapping the file (memory mapping).
- Other internal references managed by the operating system.

This explains the phenomenon of deleting a multi-gigabyte log file without seeing file system free space increase. The logging process still holds a descriptor pointing to the old inode, even though the filename vanished from the directory.

~~~mermaid
flowchart TD
    A["Filename in directory"] --> B["Inode and data"]
    C["Process file descriptor"] --> B
    A -->|"unlink: remove last name"| D["No name left in directory"]
    D --> E{"Any descriptor or mapping left?"}
    E -->|"Yes"| F["Data is still retained"]
    E -->|"No"| G["File system can reclaim inode and blocks"]
    F -->|"Close last descriptor and remove mapping"| G
~~~

### 5.1. Why does df show used space while du does not see the file?

After the last filename is deleted:

- `du` cannot find the file by normal directory-tree traversal.
- `df` still counts blocks that the file system has not reclaimed.
- The process holding the descriptor can continue reading or writing that object.
- Only when the final reference is closed or dropped can the file system reclaim the space, provided no snapshots or other retention mechanisms remain.

If a file has multiple hard links, deleting one name only decrements the link count. The data can still be found via the other name. The "deleted yet still open" phenomenon specifically explains the case where the last link name was deleted while an open reference still remains.

### 5.2. Identifying unlinked-yet-open files on Linux

The `lsof` tool can list files that are open yet have no remaining name links. On Linux, administrators can run:

~~~sh
sudo lsof -nP +L1
~~~

`+L1` filters files with a link count less than 1. Output usually shows the process, PID, descriptor, size, and old path. The path may be marked as `deleted`.

To inspect a specific descriptor on Linux, check the link in procfs:

~~~sh
readlink /proc/PID/fd/FD
~~~

Replace `PID` and `FD` with values found from `lsof`. This procfs path is Linux-specific; BSD and macOS systems have different observation tools and interfaces. Not every operating system provides procfs or identical output formats.

### 5.3. Safely freeing space

The preferred action is asking the application to close the old file and reopen the current log file. Depending on the service, you can use a log-reload mechanism, send a signal supported by the service documentation, or perform a controlled restart of the service.

Before taking action, verify:

1. The PID and descriptor belong to the right process.
2. The old file is genuinely a log file or regenerable data.
3. The application supports reopening or reloading files.
4. No child processes or other threads still hold the descriptor.
5. Closing the file will not drop data waiting to be written.

Do not arbitrarily kill processes or overwrite descriptors through procfs. Truncating a file currently being written by an application can cause data loss, alter content the application expects, or trigger unpredictable behavior. If descriptor-level intervention is required, follow a tested operational procedure for the service.

### 5.4. Relation to log rotation

A log rotation workflow typically renames or creates a new log file and then asks the application to reopen the log. If the application does not close the old descriptor, it can keep writing to the renamed or deleted file.

Two common approaches have trade-offs:

- **Rename/create then request reopen:** usually maintains clean file boundaries, yet requires the application to support reopening logs or have an appropriate signaling mechanism.
- **Copytruncate:** copies log contents and then truncates the original file. This approach can lose part of the records if the application writes concurrently during the copy-and-truncate window.

Prefer a log rotation mechanism supported by the application and tested under load. Do not assume deleting logs is enough to free space.

## 6. Common errors when storage resources are exhausted

The following errors have different causes and must be distinguished:

| Error code | Common meaning | Investigation direction |
|---|---|---|
| `ENOSPC` | File system or storage layer has no resources left to allocate | Check blocks, inodes, metadata, snapshots, and volume capacity |
| `EDQUOT` | User, group, or project has exceeded quota | Check principal's block and inode quotas |
| `EFBIG` | Operation makes file exceed permitted size limit | Check file limits, quotas, or application policies |
| `EROFS` | Read-only file system | Check mount status, file system errors, and protection policies |
| `EACCES` or `EPERM` | Insufficient permissions to perform operation | Check permissions, ACLs, owner, and security policies |
| `EMFILE` | Process has used all allowed file descriptors | Check for descriptor leaks and process limits |
| `ENFILE` | System-wide open file table is exhausted | Check total open files machine-wide and related services |
| `EIO` | I/O error at device or storage layer | Check kernel logs, devices, file system, and storage infrastructure |

`ENOSPC` does not appear only when writing file content. Creating directories, creating new files, updating metadata, or allocating blocks for another operation can also fail. `EDQUOT` can likewise appear when an operation creates an inode or extends a file past its corresponding quota.

With some file systems, block allocation can be deferred. A `write()` call may accept data into buffers, while the error surfaces only during flush or synchronization. Therefore, programs must handle errors from `write()`, `fsync()`, and `close()` per the contract of the OS and library in use; never assume a successful `write()` means data has been durably stored.

## 7. Step-by-step diagnostic workflow

When an application reports inability to write a file, identify the right file system and classify the limit before deleting data.

### Step 1: Identify the path and mount holding the data

~~~sh
df -hT /path/to/app/data
findmnt -T /path/to/app/data
~~~

On Linux, `findmnt -T` helps identify the mount containing the path. In container environments, inspect both the view inside the container and the file system/volume on the host. A path inside a container may reside on an overlay file system or a separate volume.

### Step 2: Check blocks and inodes

~~~sh
df -hT /path/to/app/data
df -i /path/to/app/data
~~~

Record available capacity, remaining inodes, and utilization percentages. Inspect the exact mount point instead of checking only the root file system.

### Step 3: Check quotas

On Linux systems with quota tools installed, users can try:

~~~sh
quota -s
~~~

Administrators can inspect file-system-wide quota reports with appropriate tools, e.g.:

~~~sh
sudo repquota -a
~~~

On XFS, the `xfs_quota` tool provides file-system-style quota reports:

~~~sh
sudo xfs_quota -x -c 'report -h' /mount
~~~

These commands and options depend on the operating system, file system, how quotas are enabled, and administrative privileges. If quotas are enforced at the storage backend, container, or network service, inspect at that exact layer.

### Step 4: Find data consuming blocks or inodes

Use `du` to find large directories, scoped to the file system under investigation:

~~~sh
sudo du -xhd1 /mount
~~~

If inode exhaustion is suspected, inspect directories with very large numbers of small entries. Do not delete files solely because a directory has a high count; first identify the application owning the data and its retention policy.

### Step 5: Find deleted files that are still open

~~~sh
sudo lsof -nP +L1
~~~

Cross-check size, PID, descriptor, and old path. Confirm the process can close or reopen the file before taking action.

### Step 6: Check logs and storage layers

On Linux, inspect kernel logs and service logs for device errors, file system errors, read-only remounts, or messages from volume backends. If the file system has snapshots, thin provisioning, project quotas, or copy-on-write mechanisms, check space at the corresponding layer.

Do not run file system repair tools on a mounted, active file system without following the operating system and storage vendor procedures. Diagnosis, backup, and identifying the exact device must precede repair actions.

## 8. Illustrative scenario

A service writes logs to `/var/log/service/app.log`. After an incident, the log file grows to 8 GiB. An administrator deletes the file to reclaim space, yet `df` still reports the file system is nearly full.

Investigation steps:

1. `df` shows the file system is still using many blocks.
2. `du` no longer lists the old log file because the filename was deleted.
3. `lsof +L1` reveals the service process still holds a descriptor to the large old file.
4. The service continues writing to that inode even though the `app.log` path vanished.
5. After confirming the right process, the administrator asks the service to reopen logs via its supported mechanism.
6. Once the old descriptor closes and no mappings or other references remain, the file system reclaims the blocks and `df` reflects increased free space.

If `lsof` finds no deleted files yet `df` still differs greatly from `du`, inspect metadata, snapshots, nested mounts, data masked by mount points, quotas, or space held at another storage layer. Do not assume every discrepancy comes from open files.

## 9. Incident prevention

### 9.1. Monitor multiple metrics

Storage monitoring should track at least:

- Used and available block capacity.
- Used and available inode percentages.
- Quota usage per user, group, or project.
- File counts and file creation rates.
- Size of logs, caches, temporary directories, and queues.
- Number of open file descriptors of critical processes.
- Snapshot, volume, and storage pool capacity if applicable.

Alerts should trigger before hitting exhaustion thresholds. Suitable thresholds depend on data growth rate and the time needed to expand or clean up.

### 9.2. Managing logs and temporary data

- Set up log rotation by size or time.
- Configure applications to reopen logs properly after rotation.
- Limit retention time for caches, sessions, and temporary files.
- Clean data according to application policies, not merely by filename.
- Avoid creating one small file per event if counts can grow unbounded.
- Monitor both capacity and the number of created objects.

### 9.3. Designing applications to handle I/O errors

Applications should treat storage errors as plausible operational events:

- Check return values of `open()`, `write()`, `fsync()`, `rename()`, and related operations.
- Distinguish `ENOSPC`, `EDQUOT`, `EIO`, and permission errors to record the right root cause.
- Handle partial writes and interruptions according to the API contract.
- Never delete original data before replacement data has been written successfully.
- When using temporary files for atomic updates, ensure the temporary file resides on a suitable file system and handle rename errors.
- Set bounds on caches, queues, and automatically generated data.
- Close descriptors when no longer needed; ensure child processes do not hold descriptors unintentionally.

For operations requiring data durability, the program must understand write ordering, file `fsync`, and directory synchronization when needed per file system and platform requirements. Writing data into a buffer does not mean data has been durably saved on the device.

### 9.4. Planning quotas and expansion

Quotas should reflect real demand with headroom. Setting hard limits too low can halt services abruptly; having no limits can let one service consume all shared resources. Monitor growth rates, assign owners, and maintain a procedure for raising quotas.

When expansion is needed, identify whether the limit sits at the file system, partition, logical volume, storage pool, container volume, or network backend. Increasing capacity at one layer does not automatically raise limits at all other layers.

## 10. Misconceptions to avoid

- **"Free space on the file system means every user can write":** false when a user's or project's quota is exhausted.
- **"Free blocks mean files can still be created":** false when inodes are exhausted or inode quota has reached its limit.
- **"Deleting a large file increases free space immediately":** false if descriptors, mappings, hard links, or snapshots still hold the data.
- **"`du` and `df` must produce the same result":** false because they measure at two different layers and can observe different object sets.
- **"`ENOSPC` is always caused by a full physical disk":** false because the error can stem from inodes, metadata, volumes, quotas, or storage backends.
- **"Restarting any process is safe":** false because a process may be handling transactions or holding data not yet durably written.
- **"Raising quota fixes every write error":** false if the cause is a full file system, failing device, read-only mount, or exhausted descriptors.

## 11. Operational checklist

When encountering a file write error, verify in order:

- [ ] Identified the exact path, mount point, and storage layer holding the data.
- [ ] Checked block capacity with `df -hT`.
- [ ] Checked inodes with `df -i`.
- [ ] Checked user, group, or project block and inode quotas.
- [ ] Compared `df` with `du` and understood the reason for any discrepancy.
- [ ] Checked for deleted-yet-open files using appropriate tools.
- [ ] Checked snapshots, nested mounts, containers, and storage backends.
- [ ] Identified the process owning the data before cleaning up or restarting.
- [ ] Checked I/O errors, read-only status, and system logs.
- [ ] Configured monitoring for blocks, inodes, quotas, logs, and data growth rates.

## 12. Conclusion

File system capacity, inodes, and quotas are distinct limits. A system can have blocks left yet run out of inodes, have total capacity left yet have a user exceed quota, or report a file deleted while blocks remain held by a process keeping the file open or by snapshots.

Accurate diagnosis combines metrics at the file system, quota, directory tree, process, and storage backend levels. By understanding the lifecycle of filenames, inodes, file descriptors, and data references, operators can free space safely, and developers can design applications that handle I/O errors and manage logs and temporary data more reliably.

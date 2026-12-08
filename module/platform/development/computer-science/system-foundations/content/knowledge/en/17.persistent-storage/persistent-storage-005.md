# Atomicity, Write Ordering, and Crash Durability

## 1. Why Can Written Data Still Disappear?

A program can call `write`, receive a successful return, and then immediately power off. When the machine restarts, the newly written data may be missing, only partially present, or accompanied by inconsistent metadata. The reason is that a write call typically passes through multiple buffering layers before the data actually rests on non-volatile storage media that retains contents across power loss.

In computer systems, **persistent storage** is the ability to preserve data across process termination, operating system reboots, or power loss, within the guarantees of the hardware and software. Achieving this requires coordination across the application, operating system, filesystem, storage controller, and device.

Three properties must be distinguished:

- **Atomicity**: an operation or transaction is observed as having completed entirely or not at all, without exposing an invalid intermediate state.
- **Write ordering**: writes reach storage in the order required by the protocol, so dependent data never appears before the foundational data it relies on.
- **Durability**: once the system acknowledges an operation as durable, the data survives failures within the committed scope.

These three properties are related but do not replace one another. A write can be atomic without yet being durable; data can be durable yet out-of-order writes leave structures inconsistent; blocks can be written in the right order yet an individual block is left partially written.

This topic belongs to the Persistent Storage chapter of Computer Science System Foundations. It connects memory, operating systems, filesystems, databases, and reliability to explain why systems require flushes, barriers, journals, write-ahead logs, and crash recovery procedures.

## 2. Three Core Properties

### 2.1. Atomicity: Not Exposing Half-Written States

Suppose a program updates a configuration file from version A to version B. If power fails mid-overwrite, the file may contain only the first half of B and the remaining half of A. Reading after reboot would see mixed data.

An atomic replacement operation must ensure readers observe either version A or version B, never an incomplete version. A common technique is to write B to a temporary file, sync the temporary file to storage, and then rename the temporary file to the target file via an atomic rename within the same filesystem.

Atomicity is a property of observable state. It does not automatically guarantee the new data resides on persistent media when rename returns; durability must be handled separately.

### 2.2. Write Ordering: Writing Underlying Data Before References to It

Suppose a filesystem needs to write block X's contents and then update metadata pointing to X. If the metadata is persisted before block X's contents, a crash can leave metadata pointing to an incompletely written block.

The protocol must require:

1. Write the contents of X.
2. Ensure the write of X has completed to the required durability level.
3. Only then write the metadata referencing X.

This is an ordering constraint. If the device or OS reorders writes, source-code statement order alone is insufficient to guarantee ordering on the medium.

### 2.3. Durability: Acknowledging Only After Data Is Protected

A program can write data into the OS page cache. A successful `write()` return typically only indicates the data was accepted into the I/O path, not necessarily that it reached non-volatile storage.

When durability guarantees are needed, applications typically must call `fsync`, `fdatasync`, equivalent APIs, or database transaction commit mechanisms. These APIs request the system to push data and necessary metadata through buffering layers per the platform contract.

If a device reports completion before data is genuinely durable, or has a volatile write cache without proper flush support, software guarantees can be broken. End-to-end durability depends on the entire storage stack.

## 3. The Path of a Write

An application write typically passes through multiple layers:

~~~mermaid
flowchart TD
    A["Application: write / transaction"] --> B["Libraries and runtime"]
    B --> C["Kernel: page cache"]
    C --> D["Filesystem: metadata and journal"]
    D --> E["Block layer and driver"]
    E --> F["Controller / device"]
    F --> G["Device write cache"]
    G --> H["Non-volatile storage medium"]
~~~

Each layer can buffer, batch, or reorder write requests to improve performance. For example:

- The runtime may hold data in a process buffer.
- The kernel may hold data in the page cache and write it out later.
- The filesystem may group multiple metadata changes into one transaction.
- The block layer may merge or sort requests to reduce seeks.
- The controller or SSD may hold data in cache before programming it into NAND.

Therefore, "written" has multiple meanings. When reading API documentation or designing protocols, identify the exact completion point: copied into an application buffer, accepted by the kernel, sent to the controller, placed in a power-protected cache, or residing on non-volatile media.

## 4. Failure Types and Crash Models

### 4.1. Process Crash

A process terminates due to a bug, kill signal, or exception. The kernel and devices remain running. Data already synchronized to storage usually persists, whereas data residing only in process buffers can be lost.

### 4.2. Kernel Crash or Reset

The operating system halts unexpectedly or the machine resets. Data residing only in the kernel page cache can be lost. Writes confirmed as durable by the device should remain intact per device guarantees.

### 4.3. Power Loss

The machine loses power suddenly. Data in RAM, volatile controller caches, or volatile drive caches can be lost. Devices with power-loss protection (PLP) can use backup energy to finish pending operations or protect internal metadata.

### 4.4. Torn Write

A **torn write** is a situation where a write unit is only partially updated when a failure occurs. For example, a 4 KiB block may contain some new sectors while the rest still holds old data or corruption.

Do not assume a 4 KiB write call is always atomic merely because the logical block size is 4 KiB. You must verify whether the device, protocol, and filesystem guarantee atomic writes at that specific size and under those conditions.

### 4.5. Reordering and Write Loss

- **Reordering**: a device or I/O layer changes the completion order of write requests.
- **Write loss**: a device reports completion while data still sits only in a volatile cache and is lost on power failure.
- **Partial metadata update**: a multi-block metadata structure is only partially updated.
- **Bit rot or media error**: data becomes corrupted after being written due to media or transport errors.

Crash consistency primarily focuses on crashes and power loss during updates. Bit rot, read errors, or hardware failure additionally require checksums, replication, scrubbing, and repair mechanisms.

## 5. Write Buffers and Volatile Caches

### 5.1. Operating System Page Cache

When an application writes to a regular file, the kernel typically copies data into the page cache and marks the pages dirty. The kernel may write dirty pages down to the device later according to writeback policies.

This helps because:

- Multiple small writes are coalesced into larger I/O.
- Subsequent `read()` calls can serve data from RAM.
- The application does not have to wait on the device for every write.

However, the page cache resides in volatile RAM. If power fails before data is flushed, unpersisted changes can vanish.

### 5.2. Device Write Cache

Drives and controllers may have write caches to boost throughput. Caches can be:

- **Volatile cache**: loses contents on power loss.
- **Non-volatile cache**: uses persistent memory or backup power to preserve data across power loss.

Devices with PLP typically feature capacitors or backup power to finish writing in-flight data and internal metadata when main power drops. Do not infer that every enterprise or consumer SSD has PLP; verify exact specifications and configuration.

### 5.3. Why Flushing Is Necessary

If an application needs to know data is durable, the system must have a way to force buffering layers to push data down to the device and wait for device acknowledgment. If flushing is skipped or the device fails to honor the contract, a write can disappear after power loss even though high-level APIs returned success.

## 6. Flush, FUA, and Write Barriers

### 6.1. Flush

**Flush** is a request telling a device to push prior writes within a defined scope from volatile cache down to non-volatile media. For example, SATA has a cache flush command; NVMe has a Flush command.

A successful flush is meaningful only if the device and firmware implement the specification faithfully. The system must also issue flushes with the right scope and await the result before relying on that durability.

### 6.2. Force Unit Access (FUA)

**FUA** is a flag or mechanism requiring a specific write command not to be reported complete until data reaches the protocol-defined durability level, rather than merely sitting in a volatile write cache. FUA and flush have different semantics depending on protocol and device support.

Conceptually:

- Flush: pushes previously queued writes down to persistent storage.
- FUA: attaches a durability requirement to a specific write command.

Not every I/O path or device supports FUA identically. Filesystems and block layers select mechanisms matching device capabilities.

### 6.3. Write Barriers and Ordering Constraints

A **write barrier** is a mechanism ensuring writes before a boundary complete to the required level before subsequent writes are allowed past that boundary. In some systems, barriers are implemented using flushes, FUA, or block-layer ordering mechanisms.

For example, a filesystem needs to write data blocks first and only then write metadata pointing to those blocks. A barrier ensures the data is pushed down before dependent metadata commits.

Barriers do not necessarily serialize every write across the entire device. They enforce ordering at required points; independent writes can still execute concurrently.

### 6.4. Why Ordering in Source Code Is Insufficient

CPUs, compilers, kernels, and devices can reorder operations at different layers. Mutexes or memory barriers in RAM control visibility order across threads, but do not guarantee data has reached persistent storage.

To achieve durable write ordering, use appropriate storage APIs—such as writing data, calling `fsync`, then writing metadata or a commit marker and syncing again. Exact boundaries depend on the filesystem, OS, and device protocol.

## 7. Atomic Writes and the Limits of Atomicity

### 7.1. Logical and Physical Write Sizes

A storage device may expose a 512-byte or 4 KiB logical block size; physical sectors can differ from logical blocks. SSDs have their own NAND programming and flash translation layer (FTL) management. A large write can be split into smaller lower-level units.

A device may guarantee atomicity for certain write sizes or conditions, but do not assume from sector size alone that every write of that size is atomic in all situations. Check device documentation, protocol specs, and filesystem behavior.

### 7.2. Syscall Atomicity

`write()` is a system call for transferring data to a file or device. It can return fewer bytes than requested, so applications must handle partial writes. Even when a single `write()` returns the full byte count, that does not mean the entire data range is written atomically or durably across power loss.

Atomicity of concurrent writes across multiple processes (such as atomicity limits of certain append operations) is a separate concern from crash atomicity. Do not use interleaving guarantees between concurrent writers to infer crash guarantees.

### 7.3. Atomic Rename

On many filesystems, renaming a file to another name within the same filesystem is atomic with respect to the namespace: processes observing the name see either the state before or after the rename, never a name pointing to half-written contents.

This does not automatically guarantee the new file's contents are durable, nor that the new directory entry is persisted after power loss. Sync the file contents first, perform the rename, and then sync the parent directory containing the new name if namespace durability is required.

Renames across two filesystems generally lack the same atomicity guarantee; the operation may fail with a cross-device error or be emulated by libraries via copy-then-delete. Safe procedures must ensure the rename stays within the same filesystem.

## 8. fsync, fdatasync, and Data Synchronization APIs

### 8.1. fsync

On POSIX-like systems, `fsync(fd)` requests synchronizing an open file's data and necessary metadata down to the storage device per the OS and filesystem contract. The call typically blocks until the system reports completion or returns an error.

`fsync` is a key boundary between asynchronous writes to the page cache and durability guarantees. However:

- It applies only to the passed file descriptor, not automatically to all related files.
- It does not automatically guarantee the directory entry naming the file is durable.
- It cannot fix a device or firmware that falsely reports completion.
- It can return errors such as `EIO`, `ENOSPC`, or device errors; applications must check the return value.

Exact details vary by OS, filesystem, mount options, and device type. Follow the documentation of the target platform.

### 8.2. fdatasync

`fdatasync(fd)` focuses on synchronizing file data and the metadata required to retrieve that data, such as file size if the size changed. Metadata unnecessary for reading the data back may not be synced immediately.

It can reduce I/O compared to `fsync` in some cases, but is not a way to skip all metadata. If an application requires durability for permissions, timestamps, or other metadata, determine which API meets the requirement.

### 8.3. O_SYNC and O_DSYNC

Some systems provide file open flags such as `O_SYNC` or `O_DSYNC`:

- `O_SYNC`: requires writes to complete with data and metadata per the API's synchronous semantics.
- `O_DSYNC`: requires data and metadata needed to read the data back to be synchronized.

These flags affect per-write behavior and can increase latency. Consult platform documentation because exact names, details, and support levels differ across systems.

### 8.4. Directory Synchronization

Creating, deleting, or renaming a file modifies directory contents. To ensure a new name survives power loss, an application may need to open the parent directory and call `fsync` on the directory file descriptor after updating the namespace.

This is easily overlooked: syncing file contents and syncing a directory entry are two separate tasks. A file can hold durable data while the new name pointing to it is not yet durable if the directory entry was never synced.

## 9. Safe File Replacement Procedure

A common pattern on filesystems supporting atomic same-filesystem rename:

~~~text
1. Create a temporary file in the same directory as the target file.
2. Write the full new content to the temporary file.
3. Verify all bytes were written and handle any errors.
4. fsync(temp_file).
5. rename(temp_file, target_file).
6. fsync(directory_containing_target_file).
7. Only after all required steps succeed, confirm durable replacement.
~~~

Pseudocode example:

~~~c
int fd = open(temp_path, O_WRONLY | O_CREAT | O_EXCL, 0600);
if (fd < 0) fail();

write_all(fd, new_data, new_length);  // handle partial writes
if (fsync(fd) < 0) fail();
if (close(fd) < 0) fail();

if (rename(temp_path, target_path) < 0) fail();

int dirfd = open(parent_dir, O_RDONLY);
if (dirfd < 0) fail();
if (fsync(dirfd) < 0) fail();
close(dirfd);
~~~

This is a conceptual pattern; production code must handle temp-file cleanup, permissions, symlinks, filenames, errors on close, and OS-specific details. With some APIs, `close` can report deferred write errors, so its return value should not be ignored. If the temporary file and target file are not on the same filesystem, rename may not provide the intended atomicity.

### 9.1. Post-Crash States

| Crash Timing | Observable State After Reboot |
|---|---|
| Before creating temp file | Old target file remains |
| While writing temp file | Old target file remains; temp file may be incomplete or corrupted |
| After fsync of temp file, before rename | Old target file remains; new temp file is durable |
| After rename, before directory fsync | Post-crash namespace depends on filesystem guarantees; do not assume the new name is durable |
| After successful directory fsync | New target file and new name are guaranteed per filesystem/device contract |

The goal is to ensure the target file always has a valid version and the application confirms success only after the required durability boundary.

## 10. Filesystem Journaling

Filesystems must maintain many metadata structures: inodes, block allocation bitmaps, directory entries, extent trees, and other indexes. Creating a file can modify multiple metadata blocks. If a crash happens mid-operation, the filesystem needs a way to recover its structures.

A **journaling filesystem** first writes a set of changes into a journal (log) before applying them to their final locations. The journal lets the filesystem determine which transactions committed upon reboot.

### 10.1. Journal Transactions

A simplified model:

1. Write records describing metadata changes to the journal.
2. Write a commit record marking the transaction complete.
3. Ensure the journal entries and commit record are durable.
4. Apply the changes to the final metadata locations.
5. When safe, mark the journal space as reusable.

If a crash occurs before the commit record is durable, recovery discards the incomplete transaction. If a crash occurs after the commit record is durable but before final metadata updates finish, recovery can replay the journal.

~~~mermaid
sequenceDiagram
    participant FS as Filesystem
    participant J as Journal
    participant D as Primary Metadata
    FS->>J: Write transaction records
    FS->>J: Write commit record
    Note over J: Commit synced durably
    FS->>D: Apply metadata
    FS->>J: Mark transaction checkpointed
~~~

### 10.2. Journaling Modes

Filesystems may offer different journaling levels:

- **Metadata journaling**: journals metadata while file contents are written separately. This protects filesystem structure but does not necessarily protect file contents from partial writes.
- **Ordered mode**: requires associated data to be written before committing metadata that points to it. It reduces the risk of metadata pointing to stale or unwritten blocks, though it does not mean all file data is journaled.
- **Data journaling**: journals both data and metadata, increasing protection at the cost of extra I/O and journal space.
- **Writeback mode**: metadata can commit without waiting for corresponding data to be written first; performance may be higher, but post-crash files may contain stale or unexpected content.

Mode names and implementation details vary by filesystem. Do not generalize one filesystem's behavior to all others.

### 10.3. What Does a Journal Protect?

Journals primarily target **filesystem consistency**: metadata structures can be recovered to a valid state. A journal does not automatically guarantee application-written file contents are intact, does not replace `fsync`, and does not make multi-file or multi-service business transactions atomic.

For example, after a crash, a filesystem might recover inodes and block bitmaps cleanly while a newly written file's contents remain stale or incomplete if the application never synced the data.

## 11. Write-Ahead Logging in Databases

A **write-ahead log (WAL)** is a log written ahead of data pages, commonly used in databases to provide transaction atomicity and durability. Core principle:

> Log records describing a change must be persisted durably before the data page containing that change is written to its primary location.

### 11.1. Commit Flow with WAL

A transaction may execute:

1. Generate log records describing changes.
2. Write log records into the WAL buffer.
3. On commit, write a commit record.
4. Flush the WAL through the commit position to persistent storage.
5. Once flush succeeds, acknowledge commit to the client.
6. Data pages are written out later by checkpoints or buffer pool policies.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant DB as Database
    participant L as WAL
    participant P as Data Pages
    C->>DB: BEGIN / UPDATE
    DB->>L: Append change records
    C->>DB: COMMIT
    DB->>L: Append commit record
    DB->>L: Flush through commit LSN
    L-->>DB: Durable
    DB-->>C: Commit success
    DB->>P: Write dirty pages later
~~~

An **LSN (Log Sequence Number)** is the position or sequence identifier of a log record. The WAL protocol normally requires logs associated with a page to be durable up to the necessary LSN before that page can be written to data files. This allows recovery to know which changes need to be redone.

### 11.2. Redo and Undo Recovery

After a crash, the database reads the log to classify transactions:

- **Committed transactions**: have a durable commit record; changes may need redo if data pages were not yet written out.
- **Incomplete transactions**: lack a durable commit record; changes are not considered committed and may need undo if already written to data pages.

Some databases use WAL with both redo and undo; others use variants based on shadow paging or other mechanisms. Recovery details vary by engine, yet the durable commit boundary must be clearly defined.

### 11.3. Group Commit

If every transaction flushed the WAL individually, latency overhead could be high. **Group commit** batches commit records from multiple transactions into a single flush. Once the flush completes, the database can acknowledge all transactions whose commit records precede that durable point.

Group commit improves throughput while preserving durability guarantees as long as the database confirms transactions only after their corresponding log records are synced.

### 11.4. Checkpoints

A **checkpoint** writes dirty pages and needed recovery state to storage to bound how much log must be scanned after a crash. A checkpoint does not mean every active transaction has committed. WAL records must still be retained until dependent pages and metadata are safe under the engine's rules.

## 12. Torn Pages and Database Protection Techniques

WAL protects transaction recovery, yet a data page can still be partially written during power loss. If an 8 KiB page is half-written, old and new portions may mix. The database must detect or repair this before applying log records.

### 12.1. Page Checksums

A database can store a checksum alongside each page. When reading a page, the engine recomputes the checksum and compares it against the stored value. A mismatch indicates the page may be torn or corrupted.

Checksums detect errors; they do not recover valid content on their own. Repair requires a valid replica, backup, full-page image in the log, or another recovery mechanism.

### 12.2. Full-Page Images

Some WAL implementations record a **full-page image** of a page on its first modification after a checkpoint. If a page becomes torn, recovery can restore the entire page from the image before replaying subsequent log records.

Full-page images increase log volume but reduce the risk from non-atomic page writes. Engines may optimize this by logging images only when required.

### 12.3. Doublewrite Buffer

Another technique is a **doublewrite buffer**. The database writes full pages into a staging area designed for safe writing, syncs that area, and only then writes pages to their final locations. After a crash, if a primary page is torn, the database can recover from the intact staged copy.

Naming and implementations vary across engines. Doublewrite adds protection for data pages; it does not replace WAL, nor does it mean every transaction is written twice identically across all databases.

## 13. Copy-on-Write and Updating via a New Root

**Copy-on-write (COW)** avoids overwriting blocks currently in use. Instead, the system writes new data into new blocks and then updates a pointer or root metadata to switch to the new version.

Tree structure example:

1. The old tree has root R0 and old nodes.
2. To modify a node, the system writes a new node and new parent nodes along the path from that node to the root.
3. Sync the new blocks to storage.
4. Update the root pointer to R1 via a recoverable commit operation.
5. After commit, the new tree becomes the active version; old blocks can be reclaimed once no snapshots or readers reference them.

~~~mermaid
flowchart TD
    subgraph Old["Old version"]
        R0["Root R0"] --> A0["Node A"]
        R0 --> B0["Node B"]
    end
    subgraph New["New version"]
        R1["Root R1"] --> A1["New Node A"]
        R1 --> B0
    end
    R0 -. "after commit" .-> R1
~~~

COW is used in several filesystems, storage engines, and persistent data structures. It lets readers observe either the old root or the new root rather than a half-updated structure.

However, the root pointer remains a critical commit point. The system must ensure all new blocks are durably written before the new root becomes active. Otherwise, the root could point to non-existent or torn blocks. Updating the root usually requires checksums, redundant copies, journals, or an appropriate atomic commit mechanism.

### 13.1. Journaling vs. COW

| Feature | Journaling | Copy-on-write |
|---|---|---|
| Update style | Writes changes to journal, then applies to primary location | Writes new version elsewhere, then switches root/pointer |
| Recovery | Replays or discards transactions per commit records | Selects valid committed root/metadata |
| Overwriting old blocks | May overwrite after journal is safe | Generally avoids overwriting referenced blocks |
| Benefits | Log-based metadata or transaction recovery | Facilitates snapshots and versioned updates |
| Costs | Journal I/O and checkpointing | Writing extra nodes/blocks, reclaiming old blocks, managing fragmentation |

These two techniques are not mutually exclusive. A filesystem or database may combine journaling, COW, checksums, and replication.

## 14. Transaction Atomicity and ACID

In relational databases, **ACID** describes four desired transaction properties:

- **Atomicity**: all changes in a transaction either commit together or roll back.
- **Consistency**: a transaction moves data from one valid state to another valid state obeying declared constraints.
- **Isolation**: concurrent transactions do not see intermediate states violating the chosen isolation level.
- **Durability**: once a commit is acknowledged, changes survive crashes per the database's guarantees.

Atomicity and durability differ. A transaction can be rolled back to an "uncommitted" state after a crash—preserving atomicity—yet if the database returned commit success and the data was lost, durability has been violated.

### 14.1. The Commit Record as the Boundary

In WAL, a durable commit record is the boundary recovery uses to distinguish committed transactions. If a crash happens before the commit record is durable, the transaction is not considered committed, even if some pages were written out. If a crash occurs after the commit record is durable, recovery must ensure the transaction's changes appear after restart.

Thus, a database must not report success to a client merely because a commit record sits in RAM or the page cache. It must wait until the log reaches the durability level promised by the durability configuration.

### 14.2. Configurable Durability

Some databases offer reduced log synchronization modes for higher speed. For example, commits may be acknowledged before the WAL is flushed, or data may be synced periodically. These modes accept losing the most recent transactions on a crash.

This is an explicit trade-off between latency and durability. Systems should choose configurations matching business needs: some data can be regenerated, whereas payment transactions or ledgers typically demand strict durability guarantees.

## 15. Example of Write Ordering and Crash Consistency

Suppose an application stores a new record and updates an index to point to it. There are two pieces of data:

- `record`: record contents.
- `index`: pointer from key to the record's location.

If `index` is durably persisted before `record`, a crash can leave the index pointing to unwritten data. A reader would locate the position but read stale or invalid contents.

A safe ordering could be:

~~~text
write(record)
fsync(record_file)
write(index_update)
fsync(index_file)
acknowledge_success()
~~~

This is a simplified model. If record and index reside in the same database, the engine's WAL or transactions can enforce ordering and atomicity more efficiently. If two separate files are used, recovery behavior must be defined when only the first `fsync` succeeds.

### 15.1. State Analysis Table

| Crash Point | Possible Surviving Data | Recovery Action |
|---|---|---|
| Before writing record | No new record | Do not update index |
| After record write, before fsync | Record may be lost or partially written | Do not treat operation as durable |
| After record fsync, before index | New record exists but is unreachable via index | Finish updating index or clean up orphan record |
| After index write, before index fsync | Index may be lost or in old/new state depending on filesystem | Recover from log or run consistency check |
| After index fsync | Record and index are confirmed in chosen order | Safe to acknowledge success per contract |

A sound protocol explicitly defines every possible intermediate state and how recovery handles each one.

## 16. Append-Only Logs and Detecting Incomplete Records

Some systems store data as an append-only log. Instead of updating records in place, they append new records to the end of the file and use offsets or indexes to find the latest record.

A log record might contain:

~~~text
+----------------+----------------+----------------+------------------+
| Magic / Version| Length         | Sequence / ID  | Payload          |
+----------------+----------------+----------------+------------------+
| Checksum       | Commit marker or trailer                           |
+---------------------------------------------------------------------+
~~~

On restart, recovery scans the log:

1. Check magic bytes, version, and length.
2. Verify the record contains all expected bytes.
3. Verify the checksum.
4. Check whether the record has a valid commit marker or status per format rules.
5. Stop at any incomplete tail and truncate or ignore it per log rules.

Checksums detect corrupted records; length fields detect truncated records. Commit markers or transaction IDs distinguish committed records. Formats must be designed so recovery never mistakes an incomplete tail for a valid record.

`append` or writing at the end of a file does not automatically make an entire record atomic or durable. Applications still need to handle partial writes, synchronize at the right points, and implement scan/recovery logic.

## 17. Durability via Replication and Acknowledgment Limits

Durability can be strengthened by storing copies across multiple devices or nodes. Still, "having multiple copies" and "durably committed" must both be tied strictly to the protocol.

For instance, a replicated log system might acknowledge a write after:

- The leader has appended the entry to its local log.
- A number of followers have received and stored the entry.
- The entry has committed per the system's quorum or consensus rules.

Some systems only wait for followers to buffer in RAM, while others require followers to flush to storage. Guarantees differ. If nodes ack before durable persistence, simultaneous power loss across nodes can still lose data even though multiple replicas received the message.

Replication also does not replace backups. Accidental deletions, malicious encryption, or logic bugs can be replicated to every replica. Independent backups and tested restores address a different class of risk.

## 18. Testing Crash Consistency

Crash consistency is hard to verify simply by running an application repeatedly and checking the final output. Failures must be actively triggered at write boundaries to inspect post-recovery state.

### 18.1. Enumerating Crash Points

For a multi-step update protocol, mark potential crash points:

- Before the first write.
- After data is written to the page cache.
- After each flush or `fsync`.
- After writing a commit marker.
- After renaming or updating a root pointer.
- After the device reports completion but before the application receives the response.

Every point must yield an allowed post-recovery state. For example, uncommitted transactions may be discarded; acknowledged committed transactions must appear intact.

### 18.2. Fault Injection

Fault injection can be used to:

- Terminate processes at deterministic points.
- Inject I/O errors or partial writes.
- Simulate slow devices, disconnects, or flush errors.
- Cut power to test machines or reset VMs during active writes.
- Restart the filesystem/database and verify recovery.

Killing a process tests only part of the failure model. It does not fully simulate power loss because the kernel and hardware may continue flushing data after the process dies. Testing power-loss behavior requires an appropriate test harness and power-controllable hardware or fault models.

### 18.3. Checking Invariants

After each recovery, check invariants rather than merely checking "does the file exist":

- No index points to a non-existent record.
- No duplicate records share the same identifier if uniqueness is required.
- Every acknowledged committed transaction has its complete effects present.
- Uncommitted transactions leave no visible business effects.
- Checksums and page/log structures are valid.
- The filesystem mounts cleanly and metadata is uncorrupted.

Run tests repeatedly across different crash points, because one specific write schedule can mask ordering bugs.

## 19. Handling Sync Errors and Commit Acknowledgments

A critical bug is ignoring the return status of `fsync`, `fdatasync`, `close`, or flush operations. An earlier write may have been accepted while an error is only reported during writeback.

Practical rules:

1. Check byte counts returned by every write; retry on partial writes and handle errors.
2. Check the result of data synchronization calls.
3. If synchronization returns an error, never confirm the operation as durable.
4. Retain enough information to report errors and recover; never silently treat a failed transaction as successful.
5. Recognize that after an I/O error, storage state may be ambiguous; run recovery or verification before continuing writes.

Some systems report deferred errors during sync or closing a file descriptor, making checking `write()` alone insufficient. Exact handling depends on APIs and operating systems.

## 20. Durability Levels and Performance Trade-Offs

Durability is not always a binary choice. Systems may offer varying commitment tiers:

| Level | Example | Remaining Risk |
|---|---|---|
| Accepted into application buffer only | Written to runtime buffer | Lost on process crash |
| Accepted by kernel | Written to page cache | Lost on kernel crash or power loss before writeback |
| Device accepted into volatile cache | Controller acks write without PLP | Can be lost on power loss |
| Device confirmed durable | Successful Flush/FUA per contract | Still vulnerable to hardware faults beyond model or buggy firmware |
| Committed across multiple replicas | Consensus/quorum per config | Depends on replica count, where flushes occur, and failure domains |
| Independent backup | Backup in another system or failure domain | Depends on backup point-in-time and restorability |

Syncing too frequently can lower throughput because each flush introduces a wait boundary. Techniques such as group commit, batching, write combining, and checkpointing reduce overhead while preserving durability contracts.

When designing, identify which data must be durable before replying to users, which can be written lazily, and what maximum data loss window the business accepts. Never weaken default durability without understanding the consequences.

## 21. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Treating `write()` success as durable | Data sits in page cache and is lost on crash | Use `fsync` or an appropriate commit mechanism |
| Assuming sector or page writes are always atomic | Torn writes corrupt data or metadata | Rely on verified atomic write guarantees; use checksums/WAL/COW |
| Writing metadata pointing to a block before the block is durable | Metadata points to old or unwritten content | Enforce write ordering and barriers |
| Only fsyncing the file after an atomic rename | Directory entry may not be durable | Sync the file before rename and the directory after rename |
| Assuming journals protect all file contents | Metadata is valid while app data may be stale/missing | Understand journaling modes and explicitly sync needed data |
| Returning commit success before WAL is durable | Acknowledged transactions can vanish on crash | Flush log through commit record before acknowledging |
| Ignoring fsync/close errors | Writeback or device failures go undetected | Check and handle all I/O results |
| Using mutexes/memory barriers instead of storage flushes | RAM ordering holds but data is not persistent | Use storage primitives for ordering and durability |
| Treating replication as backup | Logic bugs or accidental deletes replicate | Maintain independent backups and test restores |
| Testing only process kill to prove power-loss safety | Fails to test device caches and power cut | Use proper fault models and power-loss testing |

## 22. Designing Durable Updates

When building a critical storage operation, answer sequentially:

1. What are the valid states before and after the operation?
2. If a crash occurs after each step, what states can appear?
3. Where is the commit point or marker defining completion?
4. Which data must be written before which other data?
5. Which write units could be torn and how are they detected?
6. Which APIs sync data, metadata, and directory entries?
7. How do the device's volatile write cache, flush/FUA, and PLP behave?
8. Will recovery redo, undo, replay a journal, or select a root?
9. After which durability boundary may the application confirm success?
10. Can crashes be injected at those boundaries and what invariants are checked?

Document the contract clearly in API docs. For example, "success" might mean written to a buffer, accepted by a broker, committed on one node, or flushed across a quorum. These levels are not equivalent.

## 23. Self-Check

1. How do atomicity, write ordering, and durability differ?
2. Why does `write()` returning the full byte count not prove data is durable?
3. What roles do the page cache and device write cache play?
4. What is a torn write, and why is logical sector size insufficient to prove atomicity?
5. How do Flush and FUA differ?
6. Why does a memory barrier not replace a write barrier or `fsync`?
7. Why does safe file replacement require syncing both the file and the directory?
8. What does a journaling filesystem protect, and what does it not protect?
9. Why must WAL write logs before data pages?
10. What does a durable commit record mean for recovery?
11. How do full-page images and doublewrite buffers mitigate torn pages?
12. How must copy-on-write protect the root pointer?
13. Why does replication not replace backups?
14. Why does killing a process fail to fully simulate power loss?

**Answer hints:** Atomicity prevents half-done states; ordering preserves dependencies; durability preserves data across crashes; `write()` may only update the page cache; page cache sits in RAM while device cache sits in the controller/device; torn write partially updates a write unit; flush pushes prior writes out of volatile cache while FUA binds durability to a specific write; memory barriers order memory rather than storage; file fsync protects contents while directory fsync protects namespace; journaling primarily recovers metadata structure per mode; WAL must be durable before data pages so recovery has logs to redo/undo; commit records distinguish committed transactions; full-page images/doublewrite recover intact pages; COW must write new blocks before switching the root; replication can replicate logic errors; killing a process leaves the kernel and devices running.

## 24. Conclusion

Persistent storage requires clearly distinguishing atomicity, write ordering, and crash durability. A successful `write()` may only place data in the page cache; flushes, FUA, barriers, and APIs like `fsync` establish synchronization boundaries under OS and device contracts. Filesystem journaling aids metadata recovery, while database WAL guarantees durable commit logs before data pages are written; copy-on-write creates new versions and switches the root only after new data is safe. For reliable recovery, systems must define commit points, guard against torn writes, check I/O errors, and test crashes at every boundary. Durability is an end-to-end commitment from application to hardware, never a property of a single isolated write call.

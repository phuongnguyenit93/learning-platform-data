# Journaling, Copy-on-Write, and Filesystem Recovery Mechanisms

When a computer loses power, the kernel crashes, or a storage device encounters an error mid-write, a filesystem may complete only part of an operation. For example, an application creates a new file, and directory metadata gets updated while the inode or data blocks have not been fully written. Upon restart, the system may observe inconsistent structures, missing files, or old and new data mixed together.

**Journaling** and **copy-on-write (COW)** are two widespread techniques helping filesystems manage updates and recover from failures:

- Journaling records required changes into an ordered log region. After a crash, the system can replay committed transactions to bring metadata back to a consistent state.
- Copy-on-write allocates new blocks or nodes instead of overwriting referenced data in place. Once the new version is ready, the system switches the root reference to the new structure in a commit step.

Both techniques aim to reduce the risk of half-completed states, yet they have different update models, costs, and limitations. Journaling generally focuses on keeping filesystem structure recoverable; COW generally builds a new data version and switches to it. Neither automatically guarantees every application business transaction has been durably saved.

## 1. The Crash Consistency Problem

A file update operation can require multiple writes to the device:

1. Allocate data blocks.
2. Write block contents.
3. Update the corresponding inode or metadata.
4. Add the filename to a directory.
5. Update allocation bitmaps or free-block tracking structures.
6. Update counters, timestamps, or other metadata.

These writes are not necessarily executed by the storage device in the exact order submitted by the program. The kernel, filesystem, controller, and device may use caches, queues, and request coalescing to optimize performance.

If power fails midway through these steps, only part of the changes may have reached persistent storage. Consequences can include:

- Metadata pointing to unwritten data blocks.
- Blocks marked allocated yet unreferenced anywhere.
- Directories pointing to invalid inodes.
- Allocation bitmaps and inode structures disagreeing.
- A rename or multi-metadata update left half-finished.

**Crash consistency** is the ability of a filesystem to preserve valid structural state or recover to a valid state after sudden interruption.

Crash consistency does not mean the latest data is always preserved. A system may recover filesystem structure successfully while still losing writes that were never flushed or synced by the application.

### 1.1. An Example of a Non-Atomic Update

Suppose an application creates `report.txt`. Logically, the user expects file creation either to succeed completely or not happen at all. Yet the filesystem may have to write multiple structures:

    Allocate inode
         |
         v
    Allocate data blocks
         |
         v
    Write contents
         |
         v
    Update directory to point to inode

If power fails after the directory is updated but before required blocks are durably written, on-disk structures may not reflect a complete state.

This is why filesystems need an update and recovery protocol rather than overwriting structures in place in arbitrary order.

## 2. Write Ordering and Device Caches

To recover properly, a filesystem needs to control write ordering and know when data has reached persistent storage.

Layers that can temporarily hold data:

- Kernel page cache.
- Filesystem write buffers.
- Block-layer I/O queues.
- Storage controller caches.
- Internal SSD/HDD caches.

A write call returning success may only mean data was accepted into OS caches. It does not necessarily mean data has been durably written to the device.

### 2.1. Flushes, Barriers, and Write Ordering

Filesystems can require devices to complete prior writes or forbid reordering certain operations across a commit boundary. Depending on the platform, mechanisms include flush, force unit access (FUA), write barriers, or equivalent commands.

The goal is to enforce required ordering, such as:

1. Write journal contents.
2. Ensure required contents are durable.
3. Write the commit record.
4. Only after the commit record is durable, treat the transaction as committed.

If a device falsely reports flush completion, or power loss wipes an unprotected device cache, the filesystem may fail to achieve expected guarantees. Devices with power-loss protection mitigate this risk.

### 2.2. fsync and fdatasync

On Unix-like systems, applications can use:

- `fsync(fd)`: requests synchronization of file data and necessary metadata down to the storage device per the OS contract.
- `fdatasync(fd)`: requests synchronization of data and metadata required to read that data back, potentially skipping metadata unnecessary for content retrieval.

To ensure a new filename or rename operation is persisted durably, `fsync` on the file alone may be insufficient. Applications often need to `fsync` the parent directory as well after creation or rename, per platform semantics.

Example safe update pattern:

~~~c
int fd = open("report.tmp", O_WRONLY | O_CREAT | O_TRUNC, 0644);
write_all(fd, data, length);
fsync(fd);
close(fd);

rename("report.tmp", "report.txt");

int dirfd = open(".", O_RDONLY | O_DIRECTORY);
fsync(dirfd);
close(dirfd);
~~~

This pseudocode illustrates the sequence, omitting error checks and path handling details. `write_all` must handle partial writes and errors; real applications must inspect every return status. Exact guarantees depend on the filesystem and operating system.

## 3. What Is Journaling?

A **journaling filesystem** maintains a log region, commonly called a journal, to record changes belonging to a transaction before or while updating their primary locations on the filesystem.

The core idea resembles write-ahead logging:

1. Write transaction descriptions and metadata updates to the journal.
2. Ensure required log contents are durably written.
3. Write a commit record marking the transaction complete.
4. Write changes from the journal to their primary filesystem locations (checkpoint).
5. Once checkpointing completes, journal space for that transaction can be reused.

If a crash happens before the commit record is durable, the transaction is treated as uncommitted and not replayed as a completed transaction. If the commit record is durable yet checkpointing did not finish, mounting can replay the journal to finish applying updates.

### 3.1. Journals Do Not Necessarily Hold All File Data

Many journaling filesystems primarily journal metadata. File contents may be written directly to their final data locations according to chosen ordering rules.

Some modes can log file data into the journal as well. This increases data ordering protection at the expense of extra I/O and write overhead.

Therefore, when someone says a filesystem has journaling, clarify:

- Does the journal log metadata only or also data?
- Is data written before or after metadata commits?
- What mechanism enforces write ordering?
- Which transaction types does recovery replay?
- Which guarantees belong to the filesystem, and which belong to the application?

## 4. Lifecycle of a Journal Transaction

A journal transaction can be modeled through these stages:

    Modify metadata in memory
                 |
                 v
        Write log descriptor and payload
                 |
                 v
          Flush journal entries
                 |
                 v
          Write commit record
                 |
                 v
       Write metadata to primary locations
                 |
                 v
             Checkpoint
                 |
                 v
        Reclaim old journal space

Actual details vary by filesystem. Some filesystems batch multiple changes into a single transaction; some use checksums or sequence numbers to detect incomplete log entries.

### 4.1. Descriptors and Log Records

A journal may contain:

- Headers or descriptors describing the transaction.
- New metadata blocks or change records.
- Sequence numbers or transaction IDs.
- Checksums to detect corrupted log data.
- Commit records confirming transaction completion.

Upon restart, the filesystem validates records and replays only transactions with valid commit status.

### 4.2. Replay

**Journal replay** is the process of reading back committed transactions that were not fully checkpointed and applying their changes to primary locations.

For example:

- Transaction T1 committed and its metadata was completely checkpointed.
- Transaction T2 committed, yet only part of its metadata reached primary locations.
- Transaction T3 lacks a valid commit record.

After a crash, the filesystem can skip T1 because it is done, replay T2, and discard T3 because it never committed. As a result, metadata returns to a consistent state reflecting confirmed transactions.

Journal replay differs from running a full filesystem check tool. Replay uses logged records to finish committed transactions; a filesystem check scans on-disk structures to locate and repair remaining inconsistencies.

## 5. Journaling Modes in ext4

ext4 supports different journaling modes. Mode names reflect how file data and metadata are handled.

| Mode | Metadata | File Data | Characteristics |
|---|---|---|---|
| data=journal | Journaled | Journaled before moving to final location | Stronger data ordering protection, higher I/O |
| data=ordered | Journaled | Written directly, with associated data written before metadata commits | Balances performance and crash consistency; commonly the default |
| data=writeback | Journaled | Written directly, without guaranteeing data is written before metadata commits to the same ordered degree | Can be faster, though post-crash new files may hold stale or uninitialized data |

### 5.1. data=journal

In this mode, both file data and metadata pass through the journal. After the transaction commits, data is checkpointed to its final location.

The benefit is tighter control over data and metadata write ordering. The drawback is that data may be written multiple times, increasing I/O and lowering performance.

### 5.2. data=ordered

In ordered mode, metadata is journaled while file data is written directly. The filesystem ensures new associated data blocks are written before committing metadata that references them.

This avoids certain cases where metadata points to newly allocated blocks that still hold another file's old data. However, ordered mode is not an application-level transaction: it does not guarantee all application-written contents survive every crash if the application did not sync data as required.

### 5.3. data=writeback

In writeback mode, metadata is still journaled, yet without the same data-before-metadata ordering constraint as ordered mode. After a crash, filesystem structure can be recovered, though the contents of a newly extended or updated file may not reflect the new data the application expected.

Writeback should not be mistaken for having no journaling. Metadata is still journaled; the difference lies in file data write ordering and handling.

## 6. What Journaling Protects and What It Does Not

Journaling primarily reduces the risk of filesystem metadata corruption from interrupted updates. It does not automatically guarantee:

- Every byte recently written by an application has reached the device.
- A multi-file sequence of application updates is atomic.
- Databases can recover business transactions without their own logs.
- Storage devices have no physical or firmware faults.
- Data is backed up elsewhere.

For instance, an application writes 100 bytes to a file and gets a successful return from `write`. Without calling `fsync`, if power fails, the data may still sit only in cache. The filesystem journal can ensure valid metadata yet does not necessarily preserve those 100 new bytes.

### 6.1. Journaling and Database Transactions

Databases typically maintain their own write-ahead log to guarantee business transactions. Filesystem journals and database WALs operate at different layers:

- The filesystem journal protects the consistency of filesystem structures.
- The database WAL protects the ordering and recoverability of database data changes.
- Applications still must use appropriate commit, flush, or durability settings.

The two layers complement rather than replace each other. Consistent filesystem metadata does not mean a bank transfer transaction committed at the database layer.

## 7. What Is Copy-on-Write (COW)?

**Copy-on-write** is a technique that never overwrites referenced blocks or nodes in place. When modification is needed, the filesystem allocates new locations, writes the new version, and then updates references so the new version becomes active.

Simplified model:

1. Old data sits in block A, referenced by the metadata tree.
2. An application modifies the data.
3. The filesystem allocates block B and writes the new content into B.
4. The filesystem writes new metadata nodes pointing to B.
5. Once new data and nodes are safely written, the filesystem commits the new root.
6. Block A is reclaimed only when no snapshots or references still need it.

Diagram:

    Before update:
       Old Root
          |
          v
       Old Node ----> Block A (old data)

    During update:
       Old Root                New Node
          |                       |
          v                       v
       Old Node                Block B (new data)
          |
          v
       Block A

    After commit:
       New Root
          |
          v
       New Node ----> Block B

The old root and old blocks can remain intact if active snapshots or running transactions still reference them.

### 7.1. Why Does COW Aid Recovery?

If a crash occurs before the new root commits, the system can still use the old root because old blocks were never overwritten. Unreferenced new blocks can be reclaimed or cleaned up during checks.

Once the new root has validly committed, the filesystem can mount the new version. Generation numbers, checksums, transaction commits, or redundant superblocks help identify valid states; exact details depend on the filesystem.

COW creates a cleaner version-switching point than overwriting multiple active structures in place. Still, switching the root itself must be crash-protected through proper write and commit rules.

## 8. Metadata Trees and COW Updates

Many COW filesystems organize metadata as trees, typically B-trees or similar structures. Tree nodes store keys, child pointers, or references to data extents.

When modifying an entry:

1. Affected leaf nodes are copied or newly versioned.
2. Parent nodes are updated to point to the new leaves.
3. Ancestor nodes further up may also be rewritten so the path from root to the newest leaf stays valid.
4. The new root is committed after required nodes have been written.

This is commonly called **path copying**: only nodes along the modified path are re-versioned, without necessarily copying the entire tree.

### 8.1. Snapshots and Block Sharing

A snapshot is a logical point-in-time capture of a filesystem or subvolume. With COW, snapshots can share most blocks with the live state:

- Before changes occur, the snapshot and active filesystem reference the same old blocks.
- When data is modified, new versions are written to new blocks.
- The snapshot continues referencing old blocks.
- The live filesystem references new blocks.

Consequently, creating a COW snapshot can initially be fast and use little extra space. Space consumption grows over time as data changes and old versions must be retained.

Snapshots are not independent backups. If the same device or pool fails, snapshots can be lost alongside source data. If an attacker gains permission to delete snapshots, snapshots cannot protect against that either.

## 9. Examples of Filesystems and COW Mechanisms

Filesystems differ in how they use COW and journaling:

| Filesystem | Notable Mechanism | Notes |
|---|---|---|
| ext4 | Metadata journaling; multiple data modes | Not a full COW filesystem |
| XFS | Metadata journaling (log) | Log recovery keeps metadata consistent; not a COW filesystem |
| Btrfs | COW metadata and data by design, snapshots, checksums | Supports subvolumes and advanced data management features |
| ZFS | COW transaction groups, checksums, snapshots | Integrated pool and filesystem management |
| APFS | COW metadata and snapshots on Apple platforms | Optimized for Apple's ecosystem and devices |

Never infer solely from a "snapshot" feature name that all filesystems use the same COW mechanism or offer identical durability guarantees.

## 10. Journaling vs. COW: Comparison

| Criterion | Journaling | Copy-on-write |
|---|---|---|
| Update method | Logs changes then updates primary locations | Writes new block/node versions then switches references |
| Old state | May be overwritten after checkpoint | Generally preserved until unreferenced |
| Recovery | Replays committed journal transactions | Selects valid root/generation and reclaims unused blocks |
| Snapshots | Not an inherent requirement | Naturally facilitated by sharing old blocks |
| Write overhead | May write metadata an extra time to the journal | May rewrite multiple parent nodes and cause write amplification |
| Fragmentation | Depends on allocator and workload | COW updates can disperse data over time |
| Data protection | Depends on journal mode and flush ordering | Depends on checksums, transaction commits, and root update design |
| Examples | ext4, XFS | Btrfs, ZFS, APFS |

This is a high-level model comparison. A filesystem may combine journaling, COW, or log-structured techniques across different layers.

## 11. Checksums, Scrubbing, and Detecting Corruption

A filesystem may store checksums for metadata or both metadata and data blocks. On read, the system recomputes the checksum and compares it against the stored value.

Checksums help detect:

- Bit flips caused by device or transport errors.
- Misread or silently corrupted blocks.
- Certain incomplete writes or metadata inconsistencies.

However, checksums only detect discrepancies; they cannot reconstruct valid data on their own. Repair requires another valid copy, such as a mirror, suitable RAID, replica, or backup.

### 11.1. Scrub

Scrubbing is the process of reading and verifying data/metadata to catch latent errors—errors already sitting on the device that applications have not recently read.

On systems like ZFS or Btrfs, scrub verifies checksums and, when valid copies exist under supported configurations, repairs corrupted blocks using a good copy.

Scrub does not replace backups. If all copies are corrupted or a user validly deleted data by mistake, checksums cannot restore the original contents.

## 12. Crash Recovery: Journal Replay and Filesystem Check

After reboot, a filesystem may run recovery before allowing application access.

### 12.1. Journal Replay

For a journaling filesystem, mounting may:

1. Read the journal and identify transactions.
2. Validate descriptors, sequences, and commit records.
3. Discard uncommitted transactions or invalid log entries.
4. Replay transactions that committed yet had not finished checkpointing.
5. Update journal state so normal operation can resume.

Replay is usually far faster than scanning the entire filesystem because it processes only recent transactions near the crash time.

### 12.2. Filesystem Check

If metadata corruption exceeds what journal replay can resolve, the filesystem may require inspection and repair tools:

- `e2fsck` for the ext2/ext3/ext4 family.
- `xfs_repair` for XFS.
- `btrfs check` for Btrfs, with its own caveats and warnings.

These tools inspect structures such as inodes, directory entries, block allocations, extents, metadata trees, or reference links. They can fix certain errors by modifying filesystem structures.

Never run repair tools casually on a filesystem mounted read-write. Follow filesystem documentation, back up or image the device first if data is critical, and prefer appropriate offline procedures.

### 12.3. Repair Can Lose Some Data

A repair tool sometimes has to choose between conflicting structures. It may move orphaned inodes into `lost+found`, drop invalid references, or discard unverifiable metadata.

Thus, repair aims to restore a usable structure; it does not guarantee exact reconstruction of every filename, content, or pre-crash application state.

## 13. Recovery in COW Filesystems

COW filesystems typically use transactions or generations to determine valid metadata versions.

A general procedure:

1. Write new data blocks.
2. Write new metadata nodes.
3. Ensure required blocks/nodes are durable.
4. Commit the new root or transaction.
5. On mount, verify generation/checksums and choose a valid committed state.
6. Reclaim or handle new blocks not referenced by a valid root.

If a crash occurs before the commit step, the old root remains a trustworthy reference by design. If a crash occurs after commit, the new root can be used to proceed.

Some filesystems maintain multiple copies of critical metadata or superblocks at distinct locations to increase the odds of finding a valid state. Exact recovery behavior depends on implementation and filesystem version.

## 14. Practical Scenarios

### Scenario A: Power Loss While Creating a File on a Journaling Filesystem

An application creates a file and the filesystem updates the inode and directory entry. If a crash occurs mid-transaction, journal replay can complete committed transactions. If uncommitted, partial changes can be discarded.

The resulting filesystem structure may be consistent, yet newly written application contents are not guaranteed unless synced per the API contract.

### Scenario B: Power Loss While Updating Metadata on a COW Filesystem

The filesystem writes new nodes and new data blocks without committing the root yet. After the crash, the old root still references the old version; unreferenced new blocks can be reclaimed.

If the new root validly committed, the filesystem can mount the new version. Old snapshots continue preserving old blocks as long as references remain.

### Scenario C: Data Block Corrupted Months Later

A journal may not catch the error if the transaction finished long ago. A filesystem with checksums and scrub can catch the corrupted block during verification. With mirrors or valid copies, some filesystems self-heal; otherwise, backups are needed.

### Scenario D: Application Updates Multiple Files Yet Syncs Only One

A filesystem journal can keep metadata valid, yet the application may still observe one new file and one old file after a crash. If two files must change as a logical unit, the application must use a commit protocol, manifest, atomic rename within scope, database transactions, or an equivalent mechanism.

## 15. Costs and Operational Limits

### 15.1. Costs of Journaling

- Extra log writes prior to checkpointing.
- Need for flushes or ordering enforcement at commit points.
- Bounded journal capacity; write-heavy workloads can pressure the journal.
- Mounting after a crash may take time to replay logs.

Journaling usually lowers recovery time and complexity compared to scanning the entire filesystem, though it is not free.

### 15.2. Costs of COW

- Small updates can require writing multiple new metadata nodes from leaf to root.
- Old data must be retained while snapshots or clones reference it.
- Long-lived snapshots can pin many modified blocks, growing space consumption.
- COW can introduce fragmentation and write amplification depending on workload.
- Running out of pool space can cause writes to fail or complicate deleting snapshots/recovery.

### 15.3. Latency and Workloads

Small random writes, large sequential writes, databases, and virtual machines exhibit different behaviors. A filesystem optimal for one workload may underperform on another.

When selecting a filesystem, measure:

- Read/write throughput.
- p95/p99 latency of sync operations.
- Write amplification levels.
- Space usage with snapshots active.
- Post-crash recovery time.
- Scrub and repair effectiveness.

Never select based solely on a sequential benchmark or a single theoretical spec.

## 16. Hands-On Observation of Journaling and Recovery

### 16.1. Identifying Filesystems and Mount Options

On Linux, you can inspect:

~~~sh
findmnt -T /
findmnt -no SOURCE,FSTYPE,OPTIONS /
lsblk -f
~~~

With ext4, depending on the system, superblock details or mount configuration can be inspected via suitable tools. Never change mount options on production filesystems without evaluating their impact first.

### 16.2. Inspecting an ext4 Journal

Informational read commands:

~~~sh
sudo tune2fs -l /dev/DEVICE
sudo dumpe2fs -h /dev/DEVICE
~~~

Replace `/dev/DEVICE` with the actual device; these commands typically require administrative privileges. They inspect filesystem metadata and are not repair commands.

Never intentionally yank power or force kernel crashes on machines holding important data to test recovery. Practice inside a virtual machine using a dedicated test virtual disk and disposable snapshots.

### 16.3. Practicing in a Virtual Machine

A safe lab exercise:

1. Create a virtual machine with a dedicated virtual disk holding no real data.
2. Format a test filesystem and mount it under a dedicated directory.
3. Create several small files, write data, and call `fsync`.
4. Record file contents and metadata before testing.
5. Take a hypervisor snapshot so you can revert to the initial state.
6. Simulate a crash using tools or procedures designed for test environments.
7. Reboot and inspect mount logs, journal replay, or filesystem checks.
8. Compare actual surviving data against synced versus unsynced writes.

The goal is to understand durability and recovery boundaries, not to break user-facing systems.

## 17. Choosing Journaling or COW?

The choice depends on data requirements and operational ecosystem:

| Requirement | Consideration |
|---|---|
| Common, straightforward filesystem with fast metadata recovery | Journaling filesystems like ext4 or XFS |
| Frequent snapshots and rapid rollbacks | COW filesystems like Btrfs, ZFS, or APFS |
| Detecting data corruption via end-to-end checksums | Filesystems with data checksums and appropriate scrub tools |
| Databases with heavy synchronous write workloads | Evaluate sync latency, device caches, WAL behavior, and database recommendations |
| Protecting data against device failures | RAID/mirroring, replication, and independent backups; do not rely solely on journaling/COW |

Journaling and COW are not mutually exclusive across all layers. Specific designs may log certain metadata, apply COW to other structures, or combine multiple techniques.

## 18. Common Misconceptions

- **Journaling does not mean all application data is written to the journal.** Many filesystems primarily journal metadata.
- **A consistent filesystem does not mean the latest data is durable.** Applications must use `fsync`/`fdatasync` or suitable durability protocols.
- **Journal commit and checkpoint are two distinct steps.** A transaction can be committed without yet being fully written to primary locations.
- **Journal replay is not the same as a filesystem check.** Replay completes committed log entries; checks scan and fix structural inconsistencies.
- **`data=writeback` is still a metadata journaling mode on ext4.** It differs from `ordered` in data write-ordering rules.
- **COW does not copy the entire filesystem on every update.** Usually only affected blocks and ancestor nodes are newly versioned.
- **Snapshots are not independent backups.** Snapshots can be lost with the pool or deleted alongside source data.
- **Checksums detect corruption but cannot self-heal without a good copy.**
- **Repair can alter or discard corrupted structures.** Protect a copy of data before repairing.
- **Journaling and COW do not replace database transactions.** Each layer has its own consistency boundaries.

## 19. Self-Check

1. What is crash consistency? Why can creating a file require multiple writes?
2. How do write ordering and flushes/barriers help a filesystem?
3. Why does a successful `write()` return not guarantee data is durable?
4. What phases does a journal transaction typically go through?
5. How does a commit record differ from a checkpoint?
6. How does journal replay handle committed versus uncommitted transactions?
7. How do ext4's `data=journal`, `data=ordered`, and `data=writeback` modes differ?
8. Why does metadata journaling not guarantee every application-written byte?
9. How does copy-on-write create new data versions?
10. What role does a newly committed root play in COW filesystem recovery?
11. Why can COW snapshots use little space initially yet grow over time?
12. How do checksums and scrub differ from backups?
13. How does journal replay differ from `e2fsck` or `xfs_repair`?
14. Why must consistency also be checked at the database or application layer?
15. When is a journaling filesystem or a COW filesystem suited to a workload?

Once able to answer these questions, learners can explain how filesystems preserve consistency across crashes, describe the journal transaction lifecycle, analyze copy-on-write updates, distinguish replay from repair, and select storage mechanisms matching durability, snapshot, performance, and recovery requirements.

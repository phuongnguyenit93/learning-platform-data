# File Locking, Multiple Writers, and What Append Guarantees

In the `COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS` module, learners explore how the operating system manages processes, memory, devices, and stored data. This lesson belongs to the **File Systems** chapter, focusing on scenarios where multiple processes write to the same file: how to avoid overwriting each other's data, when file locking is required, and what append mode actually guarantees.

A file can be opened by multiple threads or processes at the same time. Each party calling `write()` does not automatically form a shared transaction. If parties alter the write position simultaneously, split a record across multiple writes, or fail mid-way, data can become interleaved or only partially written. File locks and append mode help coordinate writes, yet each mechanism has its own guarantee scope.

## 1. Write position, write operations, and logical records

When a process opens a file, the operating system provides an access handle such as a file descriptor on Unix or a handle on Windows. State information for the open instance can include the current file position, access flags, and synchronization mode. Multiple processes can open the same file via independent opens; one process can also create multiple descriptors referencing the same open object.

Distinguish three concepts:

- **Write operation:** a request to write data that the program sends to the operating system.
- **File offset:** the byte position in the file where the operation will write, or the position chosen by the operating system when using append mode.
- **Logical record:** the unit of data the application wants to store intact, such as a JSON log line, an event, or a transaction.

A logical record can be larger than one operating-system write call. For example, an application builds a long log line and writes the header, body, and newline using three `write()` calls. Other processes can interleave writes between those calls if there is no coordination protocol. Therefore, logical record boundaries do not automatically coincide with write operation boundaries.

## 2. Why can multiple writers corrupt data?

### 2.1. Contention over file offset

Suppose two processes A and B open the same file, both seek to the end of the file with `lseek(fd, 0, SEEK_END)`, and then write data. An execution schedule like the following can occur:

1. A reads the file size and gets end position byte 100.
2. B also reads end position byte 100.
3. A writes 20 bytes starting at position 100.
4. B writes 30 bytes also starting at position 100, overwriting part of the data A just wrote.

The bug lies in seeking to the end of the file and writing being two separate steps. Between the two steps, another process can modify the file. This is a classic **race condition**.

### 2.2. Interleaved records

Even when each writer chooses a suitable end position, a record composed of multiple write calls can still become interleaved:

```text
Process A: write "BEGIN A"
Process B: write "BEGIN B"
Process A: write "payload-A"
Process B: write "payload-B"
Process A: write "END A"
Process B: write "END B"
```

The file can end up containing interwoven data fragments, preventing readers from reconstructing the original records. Append mode solves part of the write-position problem, yet does not automatically bundle multiple write calls into a single logical operation.

### 2.3. Incomplete writes

A single `write()` call can write fewer bytes than requested. Programs must check the return value and continue writing the remainder when appropriate. A call can also be interrupted or fail due to device errors, out-of-space conditions, system limits, or I/O errors.

If an application assumes a single write call always saves the complete record, missing data can be silently dropped. If a process stops mid-way, the file can end with an incomplete record. This is a separate issue from two processes racing on the write position.

## 3. File locks for coordinating writers

A **file lock** is a synchronization mechanism allowing a process to request access rights to an entire file or a byte range. When one process holds an exclusive lock, other processes following the same protocol must wait before performing the protected operation region.

### 3.1. Shared locks and exclusive locks

- **Shared lock:** typically allows multiple parties to hold locks simultaneously for reading, provided no conflicting exclusive lock exists.
- **Exclusive lock:** at any given time only one party may hold a conflicting lock; typically used when writing or modifying state.

A read-and-update protocol might consist of: acquiring an exclusive lock, reading the current state, computing the new data, writing the complete data, and releasing the lock. If only the write call is locked while skipping the read or computation step, two processes can still read the same old value and overwrite each other based on that stale value. This is a **lost update** bug.

### 3.2. Advisory locking vs. mandatory locking

On many Unix systems, common mechanisms such as `flock()` and byte-range locks via `fcntl()` typically operate as **advisory locking**. The operating system tracks locks and lets other processes check or wait on locks, yet normal read/write operations by a process that does not acquire the lock can still proceed.

Therefore, advisory locks protect data only when all participating parties follow the protocol. If process A acquires a lock while process B ignores the lock and writes directly, the lock does not by itself stop B from modifying the file. Some platforms have or have had mandatory locking mechanisms, though support and activation requirements vary; cross-platform applications should not assume every file system enforces locks identically.

### 3.3. Whole-file locks vs. byte-range locks

Whole-file locks are suitable when all operations on a file must be serialized. Byte-range locks let processes protect different regions, enabling parallel processing of independent records if the application manages region offsets and sizes accurately.

Byte-range locks are more complex: parties must agree on how records map to byte ranges, handle file growth, and avoid unintended overlapping locks. Lock semantics also depend on the API and operating system. For example, traditional record locks via `fcntl()` on many Unix systems are tied to the process; closing another descriptor for the same file can affect locks held by that process. Do not generalize the semantics of one API to another.

File locks also do not necessarily replace mutexes inside a single process. If multiple threads in the same process update a shared data structure or use one file descriptor, also choose appropriate intra-process synchronization matching the platform's semantics.

### 3.4. Lock lifetime and scope

Locks work only when parties lock the same file object and share the same understanding of lock scope. If a program locks a file via a path and later replaces the file with `rename`, a new process opening the path may obtain a different file object that does not conflict with the lock held on the old object. Deleting and recreating a file used as a lockfile can also leave two groups of processes locking two different objects.

With kernel-managed locks, locks are usually released when the open object or process terminates according to the API's semantics. This differs from creating an empty file named `app.lock` and treating its mere existence as a lock. Marker files can be left behind after crashes and require a separate recovery protocol. Do not arbitrarily delete a lockfile currently used by running processes.

To avoid deadlocks when multiple locks are needed, processes should acquire locks in a consistent order. If waiting for a lock can take long, consider timeouts, non-blocking try-locks, logging wait states, and designing a fallback path when a lock cannot be acquired.

## 4. What does O_APPEND append mode guarantee?

**Append** mode instructs the operating system to set the write position to the end of the file for each write operation. On systems conforming to POSIX semantics for regular files, when a file is opened with `O_APPEND`, positioning the offset to the end of the file and performing a single `write()` call are coordinated as an atomic operation with respect to offset updating. Writers do not have to perform the race-prone `lseek()` followed by `write()` pair themselves.

Example on Unix systems:

```c
int fd = open("events.log",
              O_WRONLY | O_CREAT | O_APPEND | O_CLOEXEC,
              0640);
if (fd == -1) {
    /* handle file open error */
}

/* Each write() is positioned at the end of the file under O_APPEND mode. */
ssize_t n = write(fd, record, record_length);
if (n == -1) {
    /* handle error */
} else if ((size_t)n < record_length) {
    /* write() did not write everything; need to handle the remainder */
}

close(fd);
```

`O_APPEND` is useful when multiple processes append data to a file and each record can be sent in a single write call. It eliminates the race between finding EOF yourself and writing at the found offset.

However, understand its limitations clearly:

1. **Does not guarantee a logical record spanning multiple write calls is atomic.** One process may write a header, another writes data, and then the first writes the footer.
2. **Does not guarantee a write call always writes all requested bytes.** If `write()` returns fewer bytes than requested, the next write is a separate operation; if multiple processes are writing, their data can land between the two parts.
3. **Does not guarantee business-level ordering.** Competing processes may be served by the operating system in a different order than events occurred in the application.
4. **Does not guarantee data is durable on the device.** A successful write usually only indicates the operating system accepted the data; data may still sit in OS or device caches.
5. **Does not guarantee identical behavior across all file systems.** Some network file systems, compatibility layers, or storage services have append and locking semantics that differ from local files.

On some NFS implementations, append may be emulated by the client rather than executed atomically on the server like on local files. When multiple clients write concurrently, verify the exact version, configuration, and guarantees of the file system in use.

### 4.1. One write call is not synonymous with a transaction

In POSIX, the atomicity guarantee relates to updating the offset when using `O_APPEND`; it does not turn an application record into a rollback-capable transaction. The call can return short or fail. Even when small writes are placed back-to-back in a file, the system can still crash after only part of the data has been persisted.

Do not confuse regular-file guarantees with `PIPE_BUF` for pipes/FIFOs. For pipes or FIFOs, POSIX has specific rules that writes not exceeding `PIPE_BUF` will not be interleaved with data from other writers. That rule does not automatically apply to regular files.

### 4.2. When should O_APPEND be combined with locks?

If each record is encoded into one complete buffer and sent with one `write()` call, `O_APPEND` may suffice to avoid EOF-position races on file systems with suitable semantics. If a record must be written across multiple calls, or the application needs to read and then update shared state, wrap the entire logical operation with a lock.

Combining `O_APPEND` with an exclusive lock creates a clear protocol: open the file in append mode, acquire the lock, write the full record using a loop handling short writes, optionally sync data as required, and release the lock. This coordinates only writers that obey the same lock. An external writer bypassing the lock can still interleave data.

## 5. Atomicity, visibility, and durability are three distinct properties

When describing a write operation as "safe," specify which property is meant:

| Property | Question to answer | Typically related mechanisms |
|---|---|---|
| Atomicity | Can readers or other writers see a partial logical operation or interleaved data? | Shared lock, atomic replacement, suitable single-record write protocol |
| Visibility | When do other processes see the newly written data? | Caches, buffers, sync rules, and file system read/write mechanisms |
| Durability | After reporting success, does the data survive a power loss or kernel crash? | `fsync()`, `fdatasync()`, sync modes, and storage system guarantees |

### 5.1. Successful write vs. data synchronization

Operating systems typically use the page cache to batch and defer writing data down to the device. Therefore, a successful `write()` return does not mean data resides durably on the storage device. When an application needs to request synchronization, it can use `fsync(fd)` to request syncing file data and necessary metadata, or `fdatasync(fd)` when only data and metadata needed to read that data back are required.

Sync calls can reduce throughput if executed after every record. Logging systems can batch multiple records and sync in groups (group commit), balancing performance against the window of data that could be lost on a crash. `O_SYNC` or `O_DSYNC` are open modes requesting synchronous write behavior, though overhead and exact guarantees depend on the platform.

If an application has just created a new file or replaced a filename using `rename()`, syncing only file content may not suffice to ensure the filename change survives a crash. On systems supporting POSIX semantics, a durable workflow typically requires syncing the file and then syncing the directory containing the filename. Details must be checked against the operating system and file system.

### 5.2. Library-level buffering

Buffered I/O libraries such as `stdio` can hold data in process memory before issuing calls to the operating system. `fflush()` pushes data from library buffers to the operating system layer; it does not replace `fsync()` to request device-level durability. With lower-level APIs such as `write()`, the application works more directly with file descriptors yet remains subject to the page cache.

If one process writes via `FILE*` while another reads directly via a descriptor, pay attention to synchronization and flush timing. Mixing multiple I/O layers on the same file without clear rules can make data appear later than expected or cause bugs from uncoordinated offsets and buffers.

## 6. Safe designs for files with multiple writers

No single pattern fits every workload. Choose a pattern based on record size, number of writers, ordering requirements, and data durability level.

### 6.1. Single dedicated writer

Workers send events via a queue to one dedicated writer process or thread. The single writer handles record encoding, file appending, and syncing according to policy. This simplifies ordering, record boundaries, and error handling. In return, the queue and writer can become a bottleneck; bound the queue and apply backpressure when intake exceeds write speed.

### 6.2. Multiple writers with a locking protocol

Each writer acquires the same exclusive lock before writing a complete record, handles any short writes, and then releases the lock. Readers should use a compatible lock if they need to read a consistent state while a writer may perform multiple steps. All processes must use the same lock object and the same operation order.

Do not hold locks longer than necessary. Avoid network calls, waiting on users, or performing expensive work while holding a lock. If device syncing is required, explicitly decide whether `fsync()` sits inside or outside the locked region: placing it outside can improve concurrency yet makes commit ordering or data guarantees among writers harder to reason about.

### 6.3. Writing recoverable record-based logs

A log format should let readers recognize boundaries and detect incomplete records. Options include:

- Each record is one line with a clear delimiter; during recovery, discard a trailing fragment lacking the terminating delimiter. Escape the delimiter if content may contain it.
- Use a length prefix along with record type and checksum; readers check for complete bytes and valid checksums before accepting a record.
- Attach a sequence number or request ID to detect duplicates, missing events, and support idempotent replay.

On restart, the program scans from the beginning or from a known checkpoint, finds the last valid boundary, and handles any incomplete tail according to policy. Never silently treat every trailing byte in a file as a complete record.

### 6.4. Write a new file and replace

If the goal is updating a configuration file or snapshot so readers always see either the complete old version or the complete new version, write the new content into a temporary file on the same file system, sync the temporary file when needed, and then use `rename()` to replace the target name. On supporting systems, renaming within the same file system is atomic with respect to name observation: readers opening the filename see either the old version or the new version, rather than a partially written file.

This pattern fits snapshot replacement, not naturally appending individual events from multiple writers into a shared log. If multiple writers produce snapshots, you still need versioning or locking rules to stop a later writer from overwriting an earlier writer's result. Power-loss durability requirements also require syncing the file and directory per platform semantics.

### 6.5. Segmented logs

For high throughput, logs can be split across multiple files by writer, partition, or time window, then merged during reading or downstream processing. Segmentation reduces contention on one hot file and enables parallel scaling. In exchange, global ordering, log rotation, old-data cleanup, and multi-segment recovery become more complex.

## 7. Example: two processes writing an event log concurrently

Suppose a service has two workers A and B both writing events to `events.log`. Each event is a single-line JSON record. If both merely use `lseek(..., SEEK_END)` followed by `write()`, they can choose the same offset. If they use `O_APPEND`, each write call is placed at EOF per file system semantics, yet a record still risks being split across multiple writes or partially written.

An applicable protocol is:

1. Encode the entire event into one complete buffer, append the terminating delimiter, and check the size.
2. Open the log with `O_APPEND` and acquire a shared exclusive lock.
3. Call `write_all()` to loop until the full buffer is written or an error occurs; handle `EINTR`, short writes, and I/O errors.
4. If high durability is required, call `fsync()` according to the chosen commit policy.
5. Release the lock and record the outcome. If an error occurs mid-record, flag the error so recovery can identify the incomplete tail.

In this protocol, the lock protects the entire operation sequence among cooperating writers; `O_APPEND` positions each write at the end of the file; the `write_all()` loop handles short writes; `fsync()` requests data synchronization. Four pieces solve four distinct problems. If another writer fails to acquire the lock, or the file system does not provide the assumed append/lock semantics, the protocol's guarantees degrade.

## 8. Questions to check before deploying

Before putting a multi-writer design into production, answer these questions:

- Are the writers multiple threads in one process, multiple processes on one machine, or multiple machines over a network file system?
- Do all writers use the same locking API and the same file object?
- Is a logical record written in one call or multiple calls? How does the program handle short writes and mid-way errors?
- Can readers read while writers are writing? Do readers use locks or a way to detect complete records?
- Is the requirement merely no overwriting, or also ordering, record atomicity, and power-loss durability?
- Is the actual file system ext4, XFS, NTFS, NFS, SMB, or another storage layer? Have locking, append, cache, and sync semantics of that environment been verified?
- Are queues, lock wait times, retry counts, I/O errors, and sync latencies monitored to detect bottlenecks?

## 9. Key takeaways

- `lseek(EOF)` followed by `write()` are two separate operations; multiple writers can pick the same offset and overwrite data.
- File locks coordinate processes obeying the same protocol. Advisory locks do not by themselves stop a writer that ignores locks.
- `O_APPEND` handles positioning at the end of the file for each individual write operation per file system semantics; it does not turn multiple writes into an atomic logical record.
- A single `write()` call can write short or fail. Applications must check results, handle the remainder, and design recovery for incomplete records.
- A successful write, data being visible to other processes, and data being durable after a crash are three different guarantees. `fflush()` does not replace `fsync()`.
- A single dedicated writer, locking protocols, recoverable logs, snapshot replacement via rename, or segmented logs are design choices with different trade-offs.

When evaluating a file updated by multiple parties, clearly identify the atomic unit the application must protect, which parties participate in the protocol, and what level of guarantee is needed when a process or machine fails. Only when those three points are clear will your choice of locking, append, and data synchronization meet the system's requirements.

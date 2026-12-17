# File Buffering, Flushing, and Durable Data Synchronization Requirements

## 1. Why doesn't a successful file write guarantee data durability?

A program can call a file write operation and receive a successful result while the data still resides in a runtime buffer, an operating system cache, or a storage device's volatile write cache. If the process crashes, the operating system fails, or power is lost before the data reaches persistent storage, the newly written data can be lost.

To understand this accurately, distinguish:

- **Buffering:** temporarily holding data to batch operations, reduce operating system calls, or improve performance.
- **Flush:** transferring data out of a buffer to the next layer. Flushing a buffer does not by default mean data is durably stored on the device.
- **Synchronization to storage:** instructing the system to complete writing required data and metadata per the API/filesystem/device contract.
- **Durability:** data is confirmed to survive the failure classes the system promises to protect against, such as process crash, OS crash, or power loss.

This lesson belongs to the **File Systems** chapter of **RUNTIME_FUNDAMENTALS** — understanding language-independent runtimes. Runtime in this lesson refers to the runtime of **programs and software in general**, not belonging to any single programming language. The principles apply to native runtimes, virtual machines, I/O libraries, filesystems, databases, servers, and desktop applications.

**Key point:** know which buffer layer currently holds the data, what flush/sync guarantees, and what failure modes the application must tolerate. Never use "written" as if every layer had completed persistence.

## 2. Buffer layers along the file write path

A write operation can traverse multiple layers:

```text
Application data
      |
      v
Application / runtime buffer
      |
      | flush
      v
Kernel filesystem cache / page cache
      |
      | writeback / sync request
      v
Block layer / driver / controller
      |
      v
Device volatile write cache
      |
      | device flush / FUA (if supported)
      v
Persistent storage medium
```

This is a general model. Some I/O paths may bypass or combine certain layers, using direct I/O, memory mapping, DMA, network filesystems, or dedicated storage controllers. What matters is that **each layer can acknowledge completion at a different level**.

### Application/runtime buffer

A library or runtime may hold data in process memory. For example, a buffered I/O library coalesces many small writes into a larger write. While data remains here, the kernel may not even have received the data yet.

### Kernel page cache

The operating system may retain file contents in RAM for efficient reads and writes. A successful write system call may often mean only that the data has been accepted into the kernel's cache; writing to the device happens later.

### Device/controller cache

A storage drive or controller may have its own write cache. The device may report completion when data is still only in volatile cache, depending on device configuration and contract.

### Persistent medium

This is the storage layer capable of retaining data across the power-loss/failure events the device is designed to withstand. You must inspect device type, cache protection, firmware, and the synchronization commands used by the operating system.

## 3. What does buffering improve?

Buffering is commonly used to:

- Batch many small writes into larger batches.
- Reduce system call count and user-mode/kernel-mode transition overhead.
- Decouple producer speed from storage speed within memory bounds.
- Reduce device access frequency or optimize I/O sizes.
- Keep recently read data close to the application for reuse.

For example, instead of writing byte by byte:

    write(file, one_byte)
    write(file, one_byte)
    write(file, one_byte)

the runtime can batch data:

    append_to_buffer(data)
    append_to_buffer(data)
    append_to_buffer(data)
    flush_buffer(file)

Batching reduces overhead, yet widens the window during which data has not yet been pushed to the next layer. The larger the buffer or the less frequent the flush, the clearer the program's crash-handling policies and memory limits must be.

## 4. Common buffering modes

| Mode | How It Works | Trade-offs |
| --- | --- | --- |
| **Full buffering** | Writes when buffer fills or is flushed/closed per API | Efficient for many small writes; data may sit in buffer longer |
| **Line buffering** | Typically flushes on newline characters or equivalent conditions | Useful for line-oriented output; unsuitable for arbitrary data types |
| **Unbuffered** | API keeps no significant user-space buffer per write | Can increase system calls; may still pass through kernel/device caches |
| **Application-managed batching** | Application explicitly batches records or chunks before writing | Better batch control; must manage memory and flushing |
| **Kernel page cache** | Kernel retains data pages for reading/writing and writeback | Boosts overall throughput; write success does not equal durability |

"Unbuffered" at the library level does not mean the entire system has no buffers. The kernel, controller, or device may still cache data.

## 5. What is flush?

**Flush** is a request to push data out of a specific buffer to the next layer. Its exact meaning depends on the API and the layer being flushed.

Examples:

- Flushing a library buffer: transfers data from the user-space buffer to the kernel.
- Flushing a stream: asks the library to push data currently held in the stream.
- Flushing a device buffer: may ask the device to write its internal cache to media per its own contract.

Therefore, when reading an API, ask: **which buffer is flushed, to where, and with what durability guarantee?**

### User-space flush does not equal storage sync

A library flush operation usually guarantees only that data has been handed over to the operating system or underlying handle. The kernel can still hold data in the page cache and write it to the device later.

    application buffer
          |
          | library flush
          v
    kernel page cache
          |
          | filesystem sync
          v
    storage stack / device

Do not treat these two arrows as the same operation.

## 6. Write success may only mean data acceptance

A write call returning success may mean:

- Data was copied into the library buffer.
- Data was accepted by the kernel.
- Part or all of the data entered the device cache.
- The device acknowledged completion at a particular guarantee level.

The exact meaning depends on the API. For typical buffered I/O APIs, write success does not prove data has been durably persisted onto the medium.

### Three questions to separate

1. **Accepted?** Has the API received the data from the application?
2. **Pushed down?** Have runtime/kernel buffers been flushed onward?
3. **Durable?** Have required data and metadata been synchronized to the needed guarantee level?

A system may answer "yes" to the first question while not yet satisfying the next two.

## 7. Synchronizing data to storage

Operating systems typically provide APIs requesting synchronization of file data and/or metadata to the device. On POSIX-like systems, common APIs include:

- **fsync:** requests syncing file data along with necessary metadata per system semantics.
- **fdatasync:** focuses on file data and metadata strictly required to read that data back, potentially skipping certain non-essential metadata.

On Windows, APIs such as **FlushFileBuffers** request flushing buffers associated with a handle per the platform contract. API names and guarantee levels are not directly interchangeable across operating systems.

### Sync is not always an absolute promise

Actual guarantees also depend on:

- The filesystem and how it writes metadata/journals.
- Drivers and storage controllers.
- Whether the device honors flush/FUA commands properly.
- Whether write caches are protected against power loss.
- Whether storage is local, network, virtualized, or remote.
- Whether hardware/firmware bugs exist.

Applications must rely on the contract of the entire deployed storage stack, not just a function name.

## 8. File data and metadata

To read a file back after a crash, file contents alone are not enough. Metadata may also need synchronization:

- File size.
- Block mappings or extents.
- File name and directory entry.
- Permissions, owner, and timestamps when relevant.
- Filesystem/journal metadata.

For instance, a program creates a new file and writes content. The file data might be synced, yet if the directory entry is not durable, after a crash the new file name might not appear as expected.

### File fsync and directory synchronization

On some POSIX-like filesystems, to ensure file creation or renaming survives a crash, you may need to:

1. Write file contents.
2. Sync the file.
3. Perform the rename or create the directory entry.
4. Sync the parent directory to persist the namespace change.

Details depend on the OS/filesystem; consult platform documentation. File sync and directory sync protect two different kinds of state.

## 9. How do flush, close, and sync differ?

| Operation | Typical Meaning | What Not to Assume |
| --- | --- | --- |
| **Flush user buffer** | Push data from library buffer to handle/OS | Not automatically durable |
| **Close handle/stream** | End handle usage; may flush buffers per API | Not automatically equivalent to fsync |
| **File sync** | Request syncing file data/metadata per OS contract | Does not protect all directory metadata or faulty hardware |
| **Directory sync** | Sync directory namespace changes on supported platforms | Does not automatically sync contents of files inside |
| **Device cache flush** | Ask device to push write cache to media | Requires device/firmware honoring the contract |

Close can surface deferred write errors on some platforms. Therefore, for critical data, check the result of flush/sync and close per the API; do not ignore errors at the final step.

## 10. Failure types and required protection levels

"Durable" must be tied to specific failure classes:

| Failure Type | Example | What Must Be Protected |
| --- | --- | --- |
| **Application error** | Function returns error, validation fails | Do not publish invalid data; rollback or clean up |
| **Process crash** | Process killed or crashes | Data residing only in process RAM can be lost |
| **OS crash / kernel panic** | Operating system halts unexpectedly | Data not yet written to the device can be lost |
| **Power loss** | Machine loses power | Volatile caches in kernel/controller/device can be lost |
| **Device failure** | Media/controller fails | Sync cannot protect against physical hardware failure |
| **Remote storage failure** | Network filesystem or storage service disconnects | Depends on remote replication, commit semantics, and durability contracts |

A user-space flush may suffice to move data out of process buffers, yet fail to protect against power loss. A successful sync raises the guarantee level but does not replace backups, replication, or device health checks.

## 11. Atomicity and durability are two distinct properties

- **Atomicity:** readers observe a change as a single unit per contract; no partial intermediate state is visible.
- **Durability:** confirmed changes persist across the failure classes promised.

An operation can be atomic yet not durable. For example, renaming within the same filesystem can change a filename atomically as observed while the system is running, while the namespace change may still not be durably persisted across a power loss.

Conversely, data can be durably written while an application updates multiple files across several steps without a transaction; crashing mid-way still leaves an inconsistent business state.

Thus, systems must consider atomicity, consistency, isolation, and durability according to the data type.

## 12. Safe file writing with temporary files and rename

A common pattern for updating configuration or snapshot files is writing to a temporary file and then replacing the destination file:

    create temporary file in target directory
    write complete new content
    sync temporary file
    close temporary file and check errors
    rename temporary file to target name
    sync parent directory when supported/required

### Why use a temporary file?

If overwriting the old file directly and the process crashes mid-way, the file may contain only part of the new content. Writing to a temporary file keeps the old file intact while preparing the new content.

### Why rename?

On supporting filesystems and conditions, renaming within the same filesystem can change the directory entry atomically: readers see the name pointing to either the old version or the new version, rather than pointing to a half-written file.

### Why sync the directory?

Rename modifies directory metadata. If ensuring the new name exists after a crash/power loss is required, some platforms require syncing the parent directory after rename. This detail depends on filesystem/OS; do not generalize it as an identical guarantee on every platform.

## 13. Pseudocode example for durable file updates

    temp = create_temp_file_same_directory(target)
    try:
        write_all(temp, new_content)
        sync_file(temp)
        close_and_check(temp)

        atomic_rename(temp.path, target.path)
        sync_directory(parent_directory(target))
    catch error:
        cleanup_temp_if_present(temp)
        report_failure(error)

This pseudocode describes a common workflow on platforms supporting the corresponding semantics. In actual implementations, verify:

- Is the temporary file genuinely on the same filesystem as target?
- Does rename replace target per required semantics?
- Does file sync synchronize required content and metadata?
- Is directory sync supported and necessary on the platform?
- Does close report deferred write errors?
- Must permissions, owner, ACLs, and mode of the new file be preserved?
- If a crash occurs between steps, what state are old/temp/new files in?

Do not copy this pseudocode blindly while ignoring the deployed platform's filesystem and API documentation.

## 14. Do journaling filesystems guarantee application data?

Journaling filesystems typically record metadata or part of data according to configured modes to recover filesystem structure after a crash. However, **a filesystem journal does not automatically guarantee all recently written application content is durable**.

A filesystem can protect structural metadata consistency yet still fail to preserve the application's latest data if the application has not synced per contract.

Different journaling modes may:

- Journal metadata only.
- Journal both data and metadata.
- Write data first and then commit metadata.
- Use writeback or ordered mode.

Mode names and semantics vary across filesystems. Applications must invoke sync APIs when durability is required, rather than assuming the journal automatically flushes all writes.

## 15. Write ordering and write barriers

A durable operation may require multiple ordered writes:

1. Write data.
2. Ensure data is persisted first.
3. Write metadata or a commit record pointing to that data.
4. Sync the commit record.

If the device or storage stack reorders writes uncontrollably, metadata can be persisted before the data it references. Upon a crash, the system may observe a commit record whose corresponding content is not durable.

**Write barriers**, flush commands, FUA (Force Unit Access), or equivalents help the OS/driver enforce ordering and request completion per device contract. Details depend on protocols and hardware.

Applications should not assume physical write order from the order of write calls; use sync/transaction primitives supported by the platform.

## 16. Device write caches and power-loss protection

Storage devices may use DRAM or volatile caches to accelerate writes. When a device reports a write complete, data may still reside in that cache depending on configuration.

Some devices feature **power-loss protection (PLP)** or mechanisms safeguarding caches during power outages. Other devices require flush/FUA commands to push data to persistent storage.

### What to verify

- Does the device have a volatile write cache?
- Do drivers/controllers forward flush commands?
- Does firmware adhere to advertised semantics?
- Does the cache have battery/capacitor protection?
- Do virtual disks or RAID controllers introduce extra cache layers?

Sync APIs are one part of the guarantee chain. If a controller or device misreports completion semantics, software cannot fix it merely by calling sync repeatedly.

## 17. Direct I/O does not equal durability

Some systems support **direct I/O** to minimize or bypass the kernel page cache on the data path. This can benefit databases or workloads managing their own caches.

However:

- Direct I/O does not itself guarantee data sits durably on the medium.
- Devices/controllers may still have caches.
- Alignment and I/O size constraints can be strict.
- Filesystem metadata still needs handling per contract.
- Sync/FUA or suitable durability mechanisms remain necessary when durability is required.

Similarly, "unbuffered" at one layer does not imply the entire storage stack has no caches.

## 18. Memory-mapped files and data synchronization

With a **memory-mapped file**, a file region is mapped into the process address space. The program reads/writes via loads/stores instead of read/write calls for each segment.

This changes the access path without eliminating durability management requirements:

- Dirty pages may be written back to the file later by the kernel.
- Mapping sync APIs can request writing dirty pages to the backing file.
- Some platforms require an additional file sync operation to ensure durability per contract.
- Resizing or truncating a file while mapped can carry specific semantics/risks.

On POSIX-like systems, APIs like **msync** appear; on other platforms, equivalent view-flush mechanisms exist. Read documentation to learn what mapping, file, and metadata scopes are synced.

Do not conclude that writing to a memory-mapped region and reading the new value in-process means data survives power loss.

## 19. Async I/O completion does not equal durability

An asynchronous write operation can signal completion once data is accepted or written up to the boundary defined by the API. Completion does not automatically mean the device finished syncing to stable storage.

Example:

    submit_async_write(file, buffer)
    wait_for_write_completion()
    sync_file(file)

These are two conceptual steps:

- Wait for the write request to finish per the I/O API semantics.
- Request data synchronization to durable storage per sync semantics.

Some APIs or file open modes combine stronger sync semantics; check the specific contract. Do not add or omit sync steps based solely on the word "async."

## 20. Deferred errors: errors can surface late

Because data can be buffered, errors do not always appear on the initial write call. Examples:

- Runtime accepts data into a user buffer, yet a subsequent flush fails.
- Kernel accepts a write, yet writeback to the device fails.
- Device reports a media error during actual physical writing.
- Close or sync surfaces an error that occurred during earlier writes.

Therefore:

- Check the result of every write call.
- Check library flushes.
- Check storage syncs.
- Check close if the API can report errors there.
- Retain error codes and context for diagnostics.

Never ignore close or flush errors for critical data simply because earlier writes returned success.

## 21. Partial writes and retrying the remainder

A write call can complete partially. The program must track the offset and byte count written:

    offset = 0
    while offset < data.length:
        result = write(file, data[offset:])
        if result.bytes_written > 0:
            offset += result.bytes_written
        else:
            handle_no_progress_or_error(result)

This is pseudocode; how errors and interrupted operations are represented depends on the API.

With buffered streams, the library may manage partial writes underneath. However, if the API returns byte counts directly, the caller must follow the contract.

If an error occurs after part of the data has been written, do not assume the file remains in its initial state. You may need to truncate, rewrite from a safe offset, use temporary files, or rely on transactions.

## 22. Databases and Write-Ahead Logging

Databases must ensure committed transactions can recover after a crash per their durability contract. A common technique is **Write-Ahead Logging (WAL)**:

1. Write records describing changes into a log.
2. Ensure required log records are durably synced.
3. Acknowledge the transaction as committed.
4. Data pages can be written to storage later.
5. During recovery, the database reads the log to redo/undo per rules.

```text
Transaction changes
        |
        v
Append WAL records
        |
        v
Sync/commit log records
        |
        v
Acknowledge commit
        |
        v
Write data pages later
        |
        v
Checkpoint / reclaim old log
```

WAL lets a database confirm commits before all data pages are written to their final locations, provided the log suffices for recovery. Write ordering and syncing are core to durability guarantees.

## 23. Group commit and performance trade-offs

Syncing storage can be expensive. If every transaction invokes sync separately, throughput may be bottlenecked by device latency.

**Group commit** batches multiple transactions into a single sync:

- Multiple transactions write log records.
- The database waits or collects a group of commit records.
- One sync ensures the whole group's logs are durable.
- Eligible transactions are then acknowledged as committed.

Group commit can increase throughput while adding wait time for some transactions to be batched. Balance batch size, batching window, target latency, and durability contracts.

### Flush frequently or in batches?

| Strategy | Advantage | Trade-off |
| --- | --- | --- |
| Sync every operation | Easy to pinpoint durability point | Many syncs; throughput may be low |
| Group/batch sync | Higher throughput via batching | Added latency waiting to batch |
| Checkpoint-based sync | Fits data recoverable from logs | Needs recovery protocol and durable logs |
| No explicit sync | Potentially faster | Crash data loss depends on writeback and default contracts |

No single strategy fits all data types. Configuration must reflect the level of data loss acceptable to the business.

## 24. Crash consistency and recovery

**Crash consistency** is a system's ability to recover to a structurally valid state after an unexpected process/OS/machine halt during updates.

An application may need to ensure:

- Files are not replaced with half-written versions.
- Metadata points to existing data.
- Commit markers never appear before required data.
- Related files are not updated out of sync in version.
- Recovery can detect and remove temporary files or incomplete transactions.

### Common techniques

- Temporary file + atomic rename.
- Write-ahead log.
- Journal or transaction log.
- Checksums/version markers.
- Double-buffering or copy-on-write snapshots.
- Recovery scans and idempotent replay.

A single sync does not turn multiple independent operations into a transaction. If multiple files must be updated atomically in business terms, use an application-level or database-level commit/recovery protocol.

## 25. Network filesystems and remote storage

With NFS, SMB, object storage gateways, or remote storage services, sync/flush semantics are defined by the protocol and server.

Distinguish:

- Has the client sent the data to the server?
- Has the server received data into RAM/cache?
- Has the server committed data to persistent storage?
- Has data been replicated to required nodes?
- At what durability level does the API return acknowledgements?

A client-side flush might only push data out of client buffers. To know whether remote data is durable, examine the protocol/service contract, consistency modes, replication, and acknowledgements.

For object storage, upload/put operations typically differ from traditional file descriptor semantics; do not blindly apply local filesystem fsync/rename assumptions.

## 26. Access permissions and multiple-writer synchronization

Durability does not resolve multiple processes writing to the same file concurrently:

- Two writers can overwrite each other's data.
- Shared offsets can shift in unexpected orders.
- Renames can overwrite a newer version created by another writer.
- One writer may sync data while another writer is still updating.

If multiple writers must coordinate, use:

- File locks or inter-process mutexes.
- Single-writer architecture.
- Append-only logs with framing and recovery.
- Version/compare-and-swap protocols.
- Database transactions.

Locks coordinate access while processes are running; they do not protect data against crashing mid-way through multiple steps. Combine locks with transactions/recovery and appropriate syncs.

## 27. Buffer security and privacy

Buffers can contain passwords, tokens, personal data, or sensitive content. Writing to temporary files, logs, or caches can keep data around longer than intended.

Points to examine:

- Do temporary files have restricted access permissions?
- Is sensitive content written into logs or crash dumps?
- Should freed buffers be zeroed per security requirements?
- Do replacement files preserve proper owner, permissions, and ACLs?
- Can another process read or replace temporary files?
- Is data encrypted per storage requirements?

Clearing a buffer in RAM does not guarantee all copies are gone from page caches, swap, snapshots, or storage. Distinguish logical deletion requirements from physical erasure guarantees.

## 28. Measurement and diagnostics

To determine whether flush/sync is a bottleneck, measure:

| Metric | Meaning |
| --- | --- |
| **Write latency** | Time for the write API call to return |
| **Flush latency** | Time to push user/runtime buffers |
| **Sync latency** | Time to request storage synchronization |
| **Queueing delay** | Time requests wait in kernel/device/remote service queues |
| **Throughput** | Bytes or operations completed per second |
| **IOPS** | I/O operations per second |
| **Queue depth** | Number of pending/in-flight requests |
| **Dirty pages/writeback** | Amount of dirty data or data being written back |
| **Device utilization/latency** | Device busyness and response time |
| **Error/deferred error rate** | Write, flush, sync, or close errors |
| **Open handle count** | Number of open file/socket resources |

### Reading the signals

- Fast writes yet slow syncs: data may be buffered before syncing.
- Fast flush yet rising device writeback: flush may only push to the kernel.
- Sync latency rising alongside queue depth: storage is overloaded or experiencing high queueing.
- Late writeback errors: check deferred errors and device health.
- Higher throughput with group commit yet higher p99: batching wait time may be delaying transactions.

Do not measure averages alone. Track p95/p99 and correlate with queue depth, batch size, device type, and concurrent load.

## 29. Testing durability requirements

Testing durability must simulate the actual failure class and establish the application's confirmation point:

1. Write data following the production workflow.
2. Wait for the API to report commit/success.
3. Induce faults under controlled scenarios (process crash, OS reset, or power-loss tests in dedicated environments).
4. Restart and inspect data, metadata, checksums, and transaction state.
5. Repeat across various points between write/flush/sync/rename steps.
6. Verify whether recovery detects and handles incomplete states.

### Exercise caution

- Killing a process does not fully simulate power loss because the kernel can continue writeback.
- Resetting a virtual machine does not necessarily simulate physical controller caches.
- Power-loss testing requires dedicated hardware environments and safe procedures.
- A few successful test runs do not prove a device honors all failure modes.
- Use checksums/versions to detect torn or stale data.

Testing must reflect the durability contract the application actually requires, not merely checking that a file exists after a normal restart.

## 30. Applied example: saving critical configuration

A service updates a configuration file read concurrently by multiple processes. Goals:

- Readers never see a half-written file.
- Once the API reports success, the new version survives crashes per the chosen durability level.
- If a crash occurs mid-way, either the old file or the new file remains valid for recovery.

General workflow:

1. Create a temporary file in the same directory as the target file.
2. Write the complete new content and handle partial writes.
3. Flush user-space buffers.
4. Sync the temporary file per the filesystem contract.
5. Close and check for errors.
6. Rename the temporary file to the target name using the platform's atomic rename semantics.
7. Sync the parent directory if persisting the directory entry is required.
8. Return success only after required durability steps finish.

If the API only needs best-effort updates, the workflow can be lighter. However, if configuration data governs critical behavior across restarts, define the durability level explicitly and test crash recovery.

## 31. Common misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Flush means data is on disk." | Flush usually only pushes one buffer to the next layer; know which buffer and contract apply. |
| "Write returning success means durable." | Data may still sit in runtime/kernel/device caches. |
| "Close is always equivalent to fsync." | Close and sync have different semantics; close may not guarantee durability. |
| "Unbuffered I/O has no caches." | Kernel, controller, and device caches may still exist. |
| "Direct I/O automatically guarantees durability." | Direct I/O mainly alters the buffering path; devices may still require flush/FUA. |
| "Filesystem journaling protects all application data." | Journals may primarily protect metadata; applications still need sync as required. |
| "Atomic rename means the change survives power loss." | Atomic visibility and durability differ; directory metadata may need syncing. |
| "Syncing the file suffices to guarantee the new filename exists." | Some platforms require syncing the directory entry after create/rename. |
| "Async write completion means durable." | Completion only satisfies I/O API semantics; storage sync can be a separate step. |
| "Sync timeout means data was definitely not written." | Outcome may be uncertain; recovery/verification is required. |
| "One sync turns multiple files into a transaction." | Sync does not create an atomic multi-file transaction. |
| "Retrying writes is always safe." | Can duplicate data or repeat side effects; requires offsets, idempotency, and protocols. |

## 32. Self-check

**Question 1.** Why doesn't flushing a library buffer necessarily make data durable?

**Question 2.** How do the kernel page cache and device write cache differ?

**Question 3.** A write returns success, yet a subsequent sync fails. How should the application interpret the data state?

**Question 4.** Why can't close replace fsync or equivalent sync APIs by default?

**Question 5.** How do atomic rename and durability differ?

**Question 6.** Why do some workflows sync the temporary file before rename and sync the directory after rename?

**Question 7.** Does direct I/O eliminate the need to sync to storage?

**Question 8.** Does async write completion prove data is durably persisted?

**Question 9.** Why can a database sync its WAL first and write data pages later?

**Question 10.** Is killing a process enough to test power-loss durability?

### Suggested answers

1. Because flushing a user buffer usually only moves data to the kernel or underlying handle; kernel/device caches may still hold unpersisted data.
2. The kernel page cache is managed by the OS in RAM; the device write cache resides in the controller/device and may have its own power-loss semantics.
3. Data may have been accepted or partially written without a durability confirmation; inspect the error, offset, and sync contract, and run appropriate recovery/verification.
4. Close primarily ends the handle and may flush per API; it does not implicitly request durable persistence like sync APIs.
5. Atomic rename concerns observing name/entry changes as a single unit; durability concerns changes surviving failures.
6. Syncing the temporary file protects its contents; rename modifies directory metadata; syncing the directory may be needed to protect the name/entry after a crash.
7. **No.** Direct I/O may bypass the page cache, yet controller/device caches remain; durability requires appropriate primitives.
8. **No.** Completion means the I/O request finished per contract; syncing to storage can be a separate step.
9. The WAL suffices to redo/undo transactions after a crash; syncing the log before acknowledging commit lets data pages be written later per the recovery protocol.
10. **No.** The kernel can continue writeback after the process dies; power-loss testing requires simulating the right failure mode in a suitable environment.

## 33. Key takeaways

When designing file write operations, ask:

1. **Which layer holds the data?** User buffer, kernel page cache, controller cache, or persistent medium?
2. **Where does flush reach?** Which buffer is the API flushing and what guarantee does it return?
3. **When is success confirmed?** After write, flush, file sync, directory sync, or commit protocol?
4. **Which failure types must be survived?** Process crash, OS crash, power loss, or device failure?
5. **Is metadata protected?** Have filename, rename, size, directory entries, and write order been synced?
6. **What if an error occurs mid-way?** Are temporary files, journals, WAL, checksums, or recovery protocols present?

Buffering reduces overhead by holding and batching data; flush pushes data out of a buffer; sync requests the system to synchronize data/metadata per platform contract; durability is the guarantee of surviving defined failure classes. Write success, flush, close, atomic rename, and sync are distinct concepts. Safe design requires understanding every cache layer, handling deferred errors, controlling write ordering, and testing crash recovery.

For **program and software runtimes in general**, distinguishing buffers from durability prevents post-crash data loss, enables safe file update workflows, supports sound WAL/transaction design, and balances write performance against durability needs.

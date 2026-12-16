# Distinguishing Memory Modifications from When Data Is Durably Persisted

## 1. Why Does Modifying Data Through Memory Mapping Not Mean It Is Durable?

A memory-mapped file lets an application access file contents through a mapped memory region. Instead of calling `read`/`write` for each byte range, the application reads and writes directly on `MappedByteBuffer`. The operating system manages moving data pages between memory and the file.

This approach is convenient for random access, large indexes, and fixed-position data structures. However, a `put` call on `MappedByteBuffer` only modifies the contents of the mapped memory region. Data may still reside in the page cache or operating system caches and may not yet be durably written to the device.

Distinguish:

- **Memory modification:** the application has modified bytes through the mapped memory region.
- **Write-back:** the operating system is writing or has written dirty pages back to the file.
- **Durability request:** the application calls `force` to request synchronizing changes.
- **Acknowledgement:** the application confirms success to the caller after the durability milestone is reached.

If the application acknowledges success immediately after `put`, the process may crash or power may fail before data is durably stored. Therefore, memory mapping does not eliminate the need to design a commit protocol.

## 2. Operating Model of Memory-Mapped Files

When `FileChannel.map()` is called, the JVM asks the operating system to map a file region into the process address space.

~~~text
Java application
     |
     | MappedByteBuffer.get / put
     v
Process virtual address space
     |
     v
Mapped memory pages
     |
     v
OS page cache / buffers
     |
     | write-back / force
     v
Filesystem and storage device
~~~

Several consequences follow:

- The entire file is not necessarily loaded into RAM immediately upon mapping.
- Accessed pages may be loaded on demand.
- Writing through the mapping can turn pages into dirty pages.
- The operating system can write back pages on its own schedule.
- `force()` requests flushing the mapped region's changes to storage per the platform contract.
- Closing `FileChannel` does not mean all mapped buffers have been unmapped or all changes have been forced.

Mapping is a data access mechanism. Durability remains a property that must be designed and verified separately.

## 3. Three Mapping Modes and Storage Semantics

`FileChannel` provides the primary mapping modes:

| MapMode | Read | Write via buffer | Are changes written to the file? |
| --- | --- | --- | --- |
| READ_ONLY | Yes | No | No |
| READ_WRITE | Yes | Yes | Can be written back; `force` is needed when durability is required |
| PRIVATE | Yes | Yes | Does not write copy-on-write changes back to the source file |

`READ_ONLY` suits readers that do not need to edit data. `READ_WRITE` is used when the application intends to modify file contents through the mapping. `PRIVATE` creates a process-private copy-on-write view; modifications belong only to the private mapping and do not update the stored file data.

Do not use `PRIVATE` if the goal is durable file updates. Also do not assume `READ_WRITE` automatically synchronizes immediately after every `put`.

## 4. Distinguishing Visibility, Write-Back, and Durability

Three frequently confused concepts:

| Concept | Question |
| --- | --- |
| Visibility | Can other threads or processes observe the change? |
| Write-back | Have dirty pages been written back to the filesystem by the operating system? |
| Durability | Is the change guaranteed to survive the failure class the system commits to withstand? |

Another thread observing the new value does not prove the data is durable. A page having undergone write-back does not necessarily carry the same contract as a successful `force` to the storage device.

Thread synchronization requires locks or appropriate memory-ordering mechanisms. Storage synchronization requires `force` and a clear durability contract. These two solve different problems.

## 5. `MappedByteBuffer` and `force()`

`MappedByteBuffer` provides `force()` to request writing changes in the mapped region out to the storage device.

~~~java
mapped.putInt(0, 42); // Modify bytes in the mapped region.
mapped.force();       // Request synchronizing the mapping's changes.
~~~

`force()` is not a transaction. It does not make a sequence of multiple fields atomic, does not verify checksums automatically, and does not coordinate multiple writers.

For files on local storage devices, a successful `force()` provides a guarantee of writing mapping changes to the device per the Java and platform contract. For files on non-local devices or specialized providers, guarantees can differ; consult provider documentation and test in the deployment environment.

Since Java 13, `MappedByteBuffer` has an overload `force(index, length)` to request synchronizing a range within the buffer. When using this overload, `index` and `length` must fall within the mapping's capacity; the chosen range must cover all bytes that the commit operation needs to protect.

~~~java
// Available since Java 13:
mapped.force(recordOffset, recordLength);
~~~

If the application supports JDKs older than Java 13, use `force()` for the whole mapped region or provide runtime-versioned implementations. Do not call the ranged overload and assume bytes outside the range were also synchronized.

## 6. `force()` Does Not Turn Multiple Writes into a Transaction

Suppose a record consists of sequence, payload length, payload, and checksum. The application writes each field:

~~~text
Write sequence
    |
    v
Write payload length
    |
    v
Write payload
    |
    v
Write checksum
    |
    v
force()
~~~

If the process or machine stops between steps, the file may contain a new record that is only partially written. `force()` only synchronizes the state present at the time of the call; it cannot automatically recover unwritten fields.

Even a single `putLong` or `putInt` should not be assumed crash-atomic across every platform and alignment. Do not infer from a primitive appearing to execute as one CPU instruction that it cannot suffer a torn write on power loss.

Framing, generations, checksums, and a commit protocol are needed to determine which records are valid after recovery.

## 7. Preparing File Size Before Mapping

A mapping covers a specific byte range: starting offset and size. The design must decide whether the file is fixed-size or extensible.

With `FileChannel.map(MapMode.READ_WRITE, position, size)`, the mapped region must fit the file and API/runtime limits. For predictability, it is usually best to extend the file to the required size before mapping.

`MappedByteBuffer` has an `int` capacity, so traditional mapping via `FileChannel.map` is unsuitable for representing a region larger than `Integer.MAX_VALUE` bytes in a single buffer. Partition data into smaller regions/segments; on JDK 22 and above, consider the `map` API returning `MemorySegment` when larger regions and `Arena`-managed lifetimes are needed.

Do not use `truncate(size)` to extend a file: `truncate` only shortens when `size` is smaller than the current size; passing a larger `size` does not guarantee the file will be extended.

Example of extending a file by writing one byte at the final position:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void ensureFileLength(FileChannel channel, long requiredLength)
        throws IOException {

    if (requiredLength <= 0) {
        throw new IllegalArgumentException("requiredLength must be positive");
    }

    long currentLength = channel.size();
    if (currentLength >= requiredLength) {
        return;
    }

    channel.position(requiredLength - 1);
    ByteBuffer lastByte = ByteBuffer.allocate(1);
    lastByte.put((byte) 0).flip();

    int zeroWrites = 0;
    while (lastByte.hasRemaining()) {
        int written = channel.write(lastByte);
        if (written == 0) {
            if (++zeroWrites > 16) {
                throw new IOException("Unable to extend file");
            }
            Thread.yield();
        } else {
            zeroWrites = 0;
        }
    }

    channel.force(true);
}
~~~

The gap between the old EOF and the final byte reads back as zero bytes per file semantics. The filesystem may represent this region as a sparse extent. Check disk space, quotas, and filesystem limits before extending.

## 8. Example: Mapping, Modifying, and Forcing a Data Region

The following example uses a fixed 4 KiB region and writes an integer at offset 0. The goal is to illustrate the order of `map`, `put`, and `force`:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class MappedValueStore {
    static void writeValue(Path path, int value) throws IOException {
        try (FileChannel channel = FileChannel.open(
                path,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE)) {

            ensureFileLength(channel, 4096);

            MappedByteBuffer mapped = channel.map(
                    FileChannel.MapMode.READ_WRITE,
                    0,
                    4096);

            mapped.order(ByteOrder.BIG_ENDIAN);
            mapped.putInt(0, value);

            // Force the entire mapping for compatibility with JDKs older than Java 13.
            mapped.force();
        }
    }

    private static void ensureFileLength(
            FileChannel channel,
            long requiredLength) throws IOException {
        if (requiredLength <= 0) {
            throw new IllegalArgumentException("requiredLength must be positive");
        }
        if (channel.size() >= requiredLength) {
            return;
        }

        channel.position(requiredLength - 1);
        ByteBuffer lastByte = ByteBuffer.allocate(1);
        lastByte.put((byte) 0).flip();
        int zeroWrites = 0;

        while (lastByte.hasRemaining()) {
            int written = channel.write(lastByte);
            if (written == 0) {
                if (++zeroWrites > 16) {
                    throw new IOException("Unable to extend file");
                }
                Thread.yield();
            } else {
                zeroWrites = 0;
            }
        }
        channel.force(true);
    }
}
~~~

In production code, add handling for quotas, disk space, I/O errors, and lock coordination. The example assumes the parent directory already exists, the mapped region is not resized by another process, and no other writer updates the same offset.

Closing `FileChannel` after `force` is not an explicit unmap operation. The mapping may remain in memory until the JVM releases it via its runtime mechanism.

## 9. Ordering `force` and Caller Acknowledgement

A write workflow with a durability contract can look like:

~~~text
Validate input and lock data region
            |
            v
Write payload / record into mapping
            |
            v
Write checksum and commit metadata
            |
            v
MappedByteBuffer.force()
            |
            v
Update verifiable commit state
            |
            v
Force commit metadata
            |
            v
ACK caller
~~~

The exact order depends on the format and commit protocol. If commit metadata is written in the same mapping, it can also suffer a torn write. If a separate manifest file is used, force the manifest and publish according to a dedicated protocol.

Never ACK solely because `put()` completed. ACKs must follow the durability milestone the product commits to.

If `force` throws an exception, the operation's state is uncertain. Stop writing to the affected region, scan, and verify via sequence/checksum/commit marker before retrying.

## 10. Mapping State Across Each Interruption Point

Suppose a writer updates a slot in a mapped file:

| Crash point | Bytes that may remain | Interpretation and recovery |
| --- | --- | --- |
| Before `put` | Old slot | Use old generation |
| After partial `put` | Slot may contain mix of old/new bytes | Verify checksum and generation |
| After full payload write, before checksum | Payload may have changed but slot is not yet valid | Reject slot |
| After checksum, before `force` | Slot may be readable but durability is unconfirmed | Recovery verifies; caller was not ACKed |
| During `force` | Durability outcome is uncertain | Rescan slots and metadata |
| After `force`, before ACK | Data was requested synced, but caller does not know result | Use request ID/idempotency on retry |
| After ACK | Under the durability contract, data must survive covered failures | Recovery selects the new valid slot |

If the crash is a process crash, dirty pages may still be written back by the OS afterward. On power loss, unforced changes may be lost or only partially written. Do not assume all crashes leave the same state.

## 11. Slot Design with Generations and Checksums

A simple way to avoid overwriting the sole copy is using two slots or multiple generations. Each slot has:

- Magic and format version.
- Monotonically increasing generation ID.
- Payload length.
- Payload.
- Checksum.
- Commit marker or completion status per format.

~~~text
File
+-----------------------------+
| Slot A                      |
| generation = 41             |
| payload + checksum          |
+-----------------------------+
| Slot B                      |
| generation = 42             |
| payload + checksum          |
+-----------------------------+
~~~

The writer writes to the inactive slot, forces it, and lets the reader pick the slot with the highest generation whose full framing and checksum are valid.

A single active pointer is unnecessary if the reader can verify both slots. A standalone pointer can also suffer a torn write; if a pointer is used, it needs its own commit and validation mechanism.

If power fails before `force`, the new slot may be invalid; the old slot remains intact. If `force` completes but the ACK is lost, the new slot may be selected even though the caller received no response. That is an uncertain-outcome state for the caller; idempotency keys help handle retries.

## 12. Checksums Detect Torn Writes, Not Repair Data

Checksums detect when a slot has inconsistent bytes. They do not restore old bytes that were overwritten.

Therefore, if there is only one slot and the writer updates in place, a checksum mismatch can render the sole data copy unusable. Two slots or immutable generations keep a valid copy intact while writing the new one.

A slot should carry a sequence/generation to distinguish older from newer copies. During recovery:

1. Read each slot's header.
2. Validate version and payload length before allocating.
3. Verify commit marker and checksum.
4. Confirm generations do not duplicate or regress outside policy.
5. Select the newest valid slot.
6. If no valid slot exists, halt and restore from log/backup.

Never select a slot based solely on a higher generation if the checksum fails.

## 13. Memory Mapping Does Not Provide Atomic Transactions

`MappedByteBuffer` provides convenient byte access but has no transaction spanning multiple fields. A multi-field update can be interrupted midway.

Solutions:

- Use two slots and generations.
- Write append-only records and `force`.
- Use a write-ahead log before updating a mapped index.
- Use copy-on-write generations and publish the pointer last.
- Store checksums and commit markers to detect incomplete states.

If the data is a rebuildable index, rebuilding after a crash may be acceptable. If it is the sole authoritative data, a log or independent copy is needed before mutating in place.

## 14. Synchronization Across Multiple Threads

Threads within the same JVM can access the same `MappedByteBuffer`. If two threads modify the same region, data can be overwritten or readers can observe a structure mid-update.

You must use:

- `ReentrantLock` or `ReadWriteLock` for the data region.
- A single writer per partition/region.
- Immutable records or slot generations so readers read a stable version.
- Consistent lock-ordering rules when multiple regions are involved.

Thread locks protect memory visibility and mutual exclusion inside the JVM. They do not automatically force data to storage.

Do not assume a `putInt` or `putLong` call creates an atomic transaction for a record structure. When atomic state transitions are needed, use a data protocol with versions and checksums.

## 15. Synchronization Across Multiple Processes

Multiple processes can map the same file. If they modify the same offset concurrently without a protocol, data can be overwritten or interleaved.

One coordination approach:

- Use a stable lock file.
- Each process acquires a `FileLock` before modifying the shared region.
- Within each JVM, additionally use a `ReentrantLock` to coordinate threads.
- Define the exact byte range protected by the lock.
- Do not delete or replace the lock file while processes may have it open.

`FileLock` is typically an advisory lock and its behavior depends on the platform/filesystem. All participating processes must follow the same protocol. Mapping does not automatically lock data on `put`/`get`.

`FileLock` is also not a memory-ordering mechanism across threads. Use in-JVM locks for thread coordination and `FileLock` for process coordination; use `force` for durability.

## 16. Readers Can Observe In-Progress Updates

If a writer modifies a record in place, another reader can read right after the payload changed while the checksum or generation has not yet been updated. The reader can observe an intermediate state.

This can be avoided in one of several ways:

- Readers acquire a shared lock; writers acquire an exclusive lock.
- Writers write a new immutable slot and publish the generation after `force`.
- Use a seqlock/version marker checking the version before and after reading, while still handling crashes and durability separately.
- Use immutable snapshot views for readers.

If using a version marker, the reader must verify the version did not change and is in a committed state before accepting the payload. The version marker itself must also be protected by a checksum or commit protocol; it does not solve torn writes on its own.

## 17. Do Not Truncate or Resize Files While Mappings Are Active

A mapping represents a defined file region. Truncating or resizing a file while another process still uses a mapping can render accesses to the missing region invalid.

Behavior when reading/writing a truncated region depends on the operating system and filesystem; it can cause access faults or behavior unsuitable as a portable contract.

Safety rules:

1. Acquire an exclusive lock on the store.
2. Stop issuing new mappings.
3. Wait for readers and writers to release the old region.
4. Close associated channels.
5. Perform the resize or generation swap.
6. Force and publish metadata.
7. Create new mappings for the new generation.
8. Re-enable readers/writers.

For growing data, fixed-size segments or generations are generally easier to manage than a single mapped file continuously resized.

## 18. Mapping Lifecycle and Resource Limits

`MappedByteBuffer` has no portable `close`/`unmap` method in the traditional API. Closing `FileChannel` does not guarantee immediate mapping release.

This can cause:

- Holding virtual address space longer than expected.
- Holding file handles or native mappings depending on runtime/OS.
- Difficulty deleting or replacing files on some platforms.
- Mapping accumulation if too many small segments are created.

Limit concurrent mapping counts, reuse mappings for reasonable durations, and avoid continuous map/unmap cycles in hot loops.

On newer JDKs, `MemorySegment`/`Arena`-based mapping APIs provide clearer lifetimes. When using that API, follow the exact JDK version and close the `Arena` to end the lifetime. Do not mix `MemorySegment` semantics with `MappedByteBuffer`.

## 19. `load()` and `isLoaded()` Are Not Durability APIs

`MappedByteBuffer` provides `load()` and `isLoaded()`:

- `load()` hints to load the mapping's pages into physical memory.
- `isLoaded()` returns loaded status on a best-effort basis.
- These two methods serve access characteristics and paging.
- They do not replace `force()` and do not prove data is durable.

Similarly, calling `get()` and reading the new value only proves the process observes that value. It does not prove the value survived power loss.

Never use `isLoaded()` as an ACK or checkpoint condition.

## 20. Error Handling When Forcing a Mapping

`force()` can fail due to I/O errors or filesystem/device issues. After a failure:

1. Do not ACK the write in progress.
2. Mark the region or store as needing recovery.
3. Stop other writers from modifying the same region.
4. Re-read slots/records and verify generation, length, and checksum.
5. Determine whether an older version remains valid.
6. If a log exists, replay from a verified commit point.
7. If no valid copy remains, restore from a replica/backup.
8. Re-enable writers only after invariants are verified.

Do not retry `force` infinitely on the same error state. Log the exception, offset, generation, and store state for operational handling.

## 21. Crashes During Mapping Updates and Generation Publishing

With an immutable-generation design, the workflow can be:

~~~text
Generation 41 in use
        |
        v
Create generation 42
        |
        v
Map and write generation 42
        |
        v
force mapping
        |
        v
Verify checksum
        |
        v
Publish manifest pointing to generation 42
        |
        v
ACK
        |
        v
Keep generation 41 until reader/rollback window expires
~~~

| Crash point | State | Recovery |
| --- | --- | --- |
| While writing generation 42 | New file may be incomplete | Use generation 41 |
| After `force`, before verify | Generation 42 may be durable but not yet accepted | Re-verify |
| After verify, before manifest | Generation 42 is an orphan | Use 41; can resume or clean up later |
| After manifest publish | Manifest selects generation 42 | Verify 42 then open |
| After publish, before ACK | Caller does not know outcome | Retry by idempotency key |
| After ACK | Generation 42 must exist per durability contract | Recovery loads 42 or defined fallback |

If the new generation file was newly created, consider directory entry durability. Mapping `force` protects the mapped region's contents per platform capabilities; it does not automatically provide portable directory fsync.

## 22. Backups and Snapshots of Mapped Files

Never copy a mapped file while a writer is updating it and assume the copy is a consistent snapshot. The copy may read part before and part after an update.

Options:

- Pause/lock writers and create a consistent copy.
- Use immutable generations: publish a new generation, then back up the old/sealed generation.
- Use filesystem snapshots if provided by the platform and covering all related metadata.
- Use WAL/checkpoints to determine committed offsets and reconstruct a snapshot.

After copying, verify file size, format version, generation, checksum, and sequence. A backup is trusted only once a test restore succeeds.

## 23. Performance and Memory Pressure

Memory mapping can reduce copying between heap and kernel buffers, but is not guaranteed faster for every workload.

Consider:

- Sequential vs. random access.
- Whether the working set exceeds RAM.
- Number of concurrent mappings.
- Page faults and page cache pressure.
- Mapped region size and segmentation scheme.
- Frequency of `force`.
- Contention between readers and writers.
- Filesystem behavior on the target device.

Calling `force` too often can increase latency. Calling `force` too rarely can increase the amount of non-durable data. Choose batch sizes and checkpoint cadences based on RPO, throughput, and actual measurements.

Do not map an entire data store just because the API permits it. Mapping by segment or working region can help bound resources and simplify recovery.

## 24. Testing Memory Modifications and Durability

A test suite should separate visibility from durability:

| Scenario | What to verify |
| --- | --- |
| `put` then `get` on same buffer | Process reads the change |
| Two threads edit same offset | Lock prevents lost updates |
| Two processes edit region | `FileLock` protocol is obeyed |
| `READ_ONLY` writes data | Rejected |
| `PRIVATE` modifies data | Source file is not updated |
| `READ_WRITE` `put` then `force` | Contents are requested synchronized |
| Crash before `force` | Recovery does not assume data committed |
| Crash after `force`, before ACK | Retry creates no business duplicates |
| Torn slot write | Checksum/generation detects it |
| `force` on only one range | Bytes outside range are not assumed forced |
| Truncate while mapping in use | Locking procedure prevents unsafe resize |
| Map multiple segments | Mapping count and resources are bounded |
| Copy while writer runs | Backup protocol produces consistent snapshot |
| Power-loss test | Tested on actual filesystem/device |

Killing a process only tests a process crash. To test power-loss durability, reset the VM or device and verify on the target filesystem, controller cache, and storage configuration.

## 25. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming `put()` equals durable | ACK before data is forced | `force` per commit policy before ACK |
| Using `MapMode.PRIVATE` to persist data | Changes not written to source file | Use `READ_WRITE` when updating a file |
| Treating `force()` as a transaction | Multi-field records can be partial | Framing, checksums, and generations |
| Treating `force()` as an atomic write | Primitives or records can tear | Two slots/WAL/copy-on-write |
| Testing only with `get()` | Confuses visibility with durability | Test `force` and recovery |
| Closing channel then thinking mapping unmapped | Mapping still holds resources | Manage lifetime and mapping counts |
| Truncating while another process maps | Reader can access invalid region | Locks and new generations |
| Using `FileLock` instead of thread locks | Threads in same JVM can still race | Combine with `ReentrantLock` |
| Using `isLoaded()` as proof of durability | Wrong condition | Use `force` |
| Mapping files larger than API limit | Map fails or design incompatible | Partition regions; consider `MemorySegment` on JDK 22+ |
| Copying a mapped file being written | Inconsistent backup | Locks, immutable generations, or filesystem snapshots |
| Ignoring `force` errors | Unknown whether commit persisted | Stop writer and run recovery |

## 26. Checklist Before Introducing Memory Mapping

| Question | Required outcome |
| --- | --- |
| Is the map mode correct? | `READ_ONLY`, `READ_WRITE`, or `PRIVATE` chosen intentionally |
| Are file/region sizes managed? | Do not rely on `truncate` to extend |
| Is mapping size bounded? | Fits the JDK and API in use |
| Where is the `force` milestone? | Before ACK per the durability contract |
| Are visibility and durability distinguished? | Locks and `force` have separate responsibilities |
| Do records have framing/checksums? | Recovery detects partial/torn writes |
| Are generations or a WAL present? | Preserves a valid copy before updating |
| Are there multiple writers? | Single writer or locking protocol |
| Can readers see intermediate states? | Snapshot/lock/version validation present |
| Are active mappings resized/truncated? | Stop-and-remap procedure exists |
| How are mappings released? | Lifetime and count limits exist |
| Are backups consistent? | Generation/lock/snapshot protocol |
| Have `force` failures and crashes been tested? | Fault injection in place |
| Has power loss been tested? | On the actual target filesystem and device |

Memory mapping changes how an application accesses file bytes, but does not change durability principles. `put()` updates the mapped memory region; `force()` requests synchronizing changes; the commit protocol determines which record/generation is valid; locks coordinate threads and processes. When visibility, write-back, atomicity, and durability are cleanly separated, applications can leverage `MappedByteBuffer` random access while still recovering from crashes and power loss per the designed contract.

# Non-Volatile Memory and Memory-Mapped Files (NVM / Memory-Mapped Files) in Java

## Objectives

**Non-volatile memory** (NVM) retains data when power is lost. A **memory-mapped file** is a technique that maps a region of a **file** into a process's address space so that the program reads/writes through a buffer like a memory region, instead of having to call `read()` or `write()` for each operation.

The two concepts are related but **not identical**: Java can map a regular file on an SSD/HDD **without using byte-addressable NVM**. Only on compatible hardware, operating systems, and filesystems does file mapping leverage a specialized persistent memory access path.

The current Java NIO foundation is `FileChannel.map(...)` and `MappedByteBuffer`. The connection to **Java 14** is **JEP 352 — Non-Volatile Mapped Byte Buffers**, which adds `jdk.nio.mapmode.ExtendedMapMode.READ_ONLY_SYNC` and `READ_WRITE_SYNC` for mapping files backed by non-volatile RAM.

After this lesson, you will be able to:

- Distinguish **volatile RAM**, **NVM/persistent memory**, **SSD/NVMe/HDD**, and **memory-mapped files**.
- Understand the mechanism of `FileChannel.map` and `MappedByteBuffer`, byte offsets, size, endianness, and the three modes `READ_ONLY`/`READ_WRITE`/`PRIVATE`.
- Write/read binary data using `putInt`, `putLong`, `getInt`, `getLong`, choose `ByteOrder`, and know when `force()` is needed.
- Explain the boundary between **flush/persistence** and **atomicity/crash consistency**.
- Distinguish regular mapping from `ExtendedMapMode.READ_WRITE_SYNC`/`READ_ONLY_SYNC` and DAX/persistent memory requirements.
- Understand the size limit of a single `MappedByteBuffer`, mapping lifecycle, multi-thread/multi-process synchronization, and the risk of file truncation.
- Compile/run **Java 17+** examples on regular files, and know how to adapt the concepts to a real NVM environment.

**Still-applicable scope:** `FileChannel` and `MappedByteBuffer` are current APIs. `ExtendedMapMode` has existed since **Java 14** and remains present in **JDK 25/26** documentation. This is a **JDK-specific** module; not every JVM/OS/filesystem is guaranteed to support synchronous modes. The Java examples use JDK 17+, requiring no preview features or legacy PMEM libraries.

## 1. Three layers to distinguish: memory, files, and persistent storage

### 1.1. RAM, NVM, and SSD

| Component | Primary behavior | Do not infer |
|---|---|---|
| **Standard DRAM/RAM** | Byte-addressable, fast access, contents lost on power loss | Writing to RAM means it is durably saved |
| **NVM / persistent memory** | Can retain data across power loss; some platforms allow byte-level access via DAX | Every "non-volatile" device has the same mapping mechanism |
| **SSD/NVMe/HDD** | Block-based storage device or storage protocol; contents are generally preserved | An NVMe SSD is the byte-addressable NVM of JEP 352 |
| **Memory-mapped file** | Process virtual address space bound to a backing file region | Calling `map` alone uses the NVM SYNC path |

For example, on a Windows machine with an SSD, you can typically still call `FileChannel.map(MapMode.READ_WRITE, ...)` to modify a file. However, this **does not prove** the machine has NVM/DAX suitable for `ExtendedMapMode.READ_WRITE_SYNC`.

### 1.2. When is memory mapping useful?

A mapped region can help:

1. Manipulate data at byte offsets in a way close to memory access.
2. Reduce repeated small I/O calls for large files and random access.
3. Rely on the OS's memory page management and caching.
4. Map only the required windows of a large file.
5. With true NVM, leverage cache-line flushing mechanisms that are more efficient than standard block-device flush paths.

**Mapping is not always faster:** for small files, single-pass reads, or strictly sequential access, `FileChannel.read`, `InputStream`, or `Files.readAllBytes` may be simpler and more efficient. You should benchmark on real workloads and storage, accounting for page faults and setup/flush costs.

## 2. FileChannel.map creates a MappedByteBuffer region

Common classes:

~~~java
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
~~~

Illustrative call:

~~~java
// channel is already opened with both READ and WRITE permissions.
MappedByteBuffer buffer =
        channel.map(FileChannel.MapMode.READ_WRITE, 0, 4096);
~~~

Parameters:

- `MapMode.READ_WRITE`: read/write mapping.
- `0`: starting **file offset**, in bytes.
- `4096`: size of the mapped region, in bytes.

`MappedByteBuffer` is a `ByteBuffer` directly mapped to a file, allowing data access at offsets without calling `FileChannel.write(...)` for each field.

### 2.1. Indices are relative to the mapped window

~~~java
// Illustrative snippet: file is larger than 12 KiB and channel is opened for reading.
MappedByteBuffer window =
        channel.map(FileChannel.MapMode.READ_ONLY, 8192, 4096);
byte first = window.get(0);
~~~

`window.get(0)` corresponds to the byte of the **file at offset 8192**. If you use `window.getInt(4)`, the starting position in the file is `8192 + 4`, not offset 4 of the entire file.

### 2.2. position, limit, capacity, and byte order

A newly mapped buffer has `position=0`, `limit=size`, `capacity=size`. Two ways to operate on it:

- `buffer.putInt(4, 123)`: **absolute write** at index 4, without changing position.
- `buffer.putInt(123)`: **relative write** from position, advancing position.
- `flip()`: sets limit to the current position and sets position to 0, useful right after relative writes before relative reads.
- `clear()`: resets position/limit; **does not erase data in the file**.

Multi-byte numbers require an **endianness** convention:

~~~java
// Buffer has been successfully mapped.
buffer.order(ByteOrder.LITTLE_ENDIAN);
buffer.putInt(0, 1234);
int sameValue = buffer.getInt(0);
~~~

When defining a persistent format, you must specify byte order, field sizes, offsets, magic header, version, and encoding. If written in little-endian but read in big-endian, values can be wrong even though the backing file is not corrupted.

## 3. Three standard MapModes

| Mode | Read | Write via mapping | Changes written back to original file? |
|---|---|---|---|
| `READ_ONLY` | Yes | **No** — `ReadOnlyBufferException` when calling `put` | No |
| `READ_WRITE` | Yes | Yes | **Yes**, with data propagation managed by the OS; use `force()` when controlled flushing is needed |
| `PRIVATE` | Yes | Yes, in a private copy-on-write mapping | **No**, modified data is not propagated to the backing file |

To map `READ_ONLY`, the channel must be opened for **READ**; to map `READ_WRITE` or `PRIVATE`, the channel must have both **READ and WRITE**.

**`PRIVATE` is not a durable persistence mode.** It is a copy-on-write mapping: the buffer may show modified contents while the backing file remains unchanged. Do not use `PRIVATE` to implement persistence.

## 4. force(): writing changes to the storage device

When you modify data in a `READ_WRITE` mapping:

~~~java
// Illustrative snippet: mapped buffer has at least 8 bytes.
buffer.putLong(0, 123456789L);
~~~

the mapped region's contents are updated, but the moment the OS actually pushes the changes down to storage does not necessarily coincide with the `putLong` call.

`MappedByteBuffer` provides:

~~~java
// Flush the entire region or a sub-region of the mapped buffer.
buffer.force();
buffer.force(0, Long.BYTES);
~~~

- `force()` flushes changes of the region corresponding to the entire buffer.
- `force(index, length)` flushes a sub-region, with index/length measured in bytes within the buffer.
- Implementations may write additional bytes outside the requested range to match storage granularity.
- Flush errors may surface as `UncheckedIOException`.

According to the Javadoc, for a **file residing on a local storage device** and a buffer mapped `READ_WRITE`, when `force()` returns successfully, changes to the corresponding buffer are guaranteed to be written to the device. For files on a **non-local device**, the Javadoc **makes no** equivalent guarantee.

### 4.1. FileChannel.force and MappedByteBuffer.force are two different APIs

~~~java
// Illustrative: channel and buffer already exist.
channel.force(true);
buffer.force();
~~~

`FileChannel.force(boolean metaData)` applies to changes under the channel's I/O operations contract; it **may or may not** flush changes made by modifying a mapped buffer. To flush **data modified through a mapping**, use `MappedByteBuffer.force()`.

If you also need to ensure file metadata such as size, name, or permissions, you must check filesystem rules and the corresponding operations. A mapped region's `force` does not itself provide a transaction for all metadata.

### 4.2. force is not an atomic transaction

Suppose a record stores:

~~~text
[magic: 4 bytes][id: 4 bytes][amount: 8 bytes]
~~~

A program writes `id`, then writes `amount`. If a crash occurs between the two steps, the file may reflect an **intermediate state**. `force` does not automatically guarantee multiple fields are committed atomically and does not replace:

- Versioning/commit markers.
- Checksums and torn-write detection.
- Write-ahead logging or shadow copy/double buffering.
- Transaction isolation when multiple writers are active.
- Recovery testing after power loss or process crash.

You must distinguish **durability/persistence** ("bytes reached the device per the contract") from **crash consistency** ("data format remains valid after an abnormal stop"). Use a proven database/storage engine if complex transactions are required.

## 5. New since Java 14: JEP 352 and ExtendedMapMode

### 5.1. NVM modes

JEP 352 adds the class `jdk.nio.mapmode.ExtendedMapMode` in module `jdk.nio.mapmode`:

~~~java
import jdk.nio.mapmode.ExtendedMapMode;
~~~

| Mode | Purpose |
|---|---|
| `ExtendedMapMode.READ_ONLY_SYNC` | **Read-only** mapping of a file backed by non-volatile RAM |
| `ExtendedMapMode.READ_WRITE_SYNC` | **Read/write** mapping of a file backed by non-volatile RAM, using a specialized flush path when `force()` is executed |

Both constants have type `FileChannel.MapMode`, so they are passed directly to the existing `FileChannel.map(...)` without changing the entire buffer access API.

With `READ_WRITE_SYNC`, JDK documentation describes `force` as using **cache-line writeback** instead of flushing through a block device as in regular mappings. This is an optimization for persistent memory on supported platforms, **not a flag that automatically turns an SSD file into NVM**.

### 5.2. System requirements

For `READ_WRITE_SYNC` to actually work, all of the following must be considered together:

1. A JDK build containing module `jdk.nio.mapmode` and an implementation supporting synchronous modes.
2. OS/kernel support for synchronous memory mapping mechanisms.
3. Filesystem and backing device support for **DAX (Direct Access)** or an equivalent model.
4. The file actually resides on that filesystem/device, with appropriate permissions and sufficient size.
5. CPU/hardware capable of executing the implementation's cache-line flush path.

Oracle's implementation notes for Linux mention the two `mmap` flags `MAP_SYNC` and `MAP_SHARED_VALIDATE`.

**Do not conclude that a machine with an SSD/NVMe supports NVM SYNC.** Code using `ExtendedMapMode` may compile while mapping a regular file still fails.

The Javadoc mentions `UnsupportedOperationException` when the implementation does not support the mode. On an unsuitable filesystem, `IOException` may also occur when attempting to map. Code must detect actual errors and must not report "NVM enabled" if it fell back.

### 5.3. NVM example specific to systems with DAX

Create file **`NvmModeProbe.java`**:

~~~java
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import jdk.nio.mapmode.ExtendedMapMode;

public final class NvmModeProbe {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Supply an existing DAX-backed file");
        }

        Path file = Path.of(args[0]);

        try (FileChannel channel = FileChannel.open(
                file,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE)) {

            MappedByteBuffer mapped =
                    channel.map(ExtendedMapMode.READ_WRITE_SYNC, 0, 16);

            mapped.putInt(0, 42);
            mapped.force(0, Integer.BYTES);

            System.out.println("syncMappingCommitted=true");
        }
    }
}
~~~

**Run prerequisites:** The file **already exists**, is at least 16 bytes long, and is verified by the system to reside on a compatible NVM/DAX filesystem. The program **modifies the first four bytes of the file**, so only run it on test data you have permission to write.

Compile:

~~~bash
javac --release 17 --add-modules jdk.nio.mapmode \
  -encoding UTF-8 NvmModeProbe.java
~~~

Run on a supported host:

~~~bash
java --add-modules jdk.nio.mapmode \
  NvmModeProbe /path/to/validated-dax-file
~~~

**Verification boundary:** The Java syntax above was **successfully compiled** with `javac --release 17 --add-modules jdk.nio.mapmode`. `READ_WRITE_SYNC` was not executed because the test machine lacked a verified DAX/NVM configuration. `syncMappingCommitted=true` is only the **expected stdout after a successful map/force on a suitable device**, not a result measured on an NVM device.

`READ_ONLY_SYNC` is used for read-only NVM files and corresponding read channels. Code declares `requires jdk.nio.mapmode;` if placed in a JPMS application with `module-info.java`; classpath examples typically need `--add-modules jdk.nio.mapmode` when compiling/running.

**Intentional fallback:** If synchronous mode is rejected, you may stop the app to protect an SLA requiring NVM, or switch to regular `READ_WRITE` **only if** the design permits it, documentation distinguishes the behavior, and tests and telemetry clearly indicate the actual mode. Never silently switch modes while still claiming the result is NVM SYNC.

## 6. Complete Java 17+ program: regular memory-mapped file

The hands-on example below **does not require persistent-memory hardware**; it demonstrates standard file mapping on a regular filesystem. The program creates a 16-byte record, flushes it, reopens the file for reading, and tests `READ_ONLY` and `PRIVATE`.

Record format:

| Offset | Length | Value |
|---|---:|---|
| 0 | 4 bytes | Magic number `0x4D415031` |
| 4 | 4 bytes | Record ID `7` |
| 8 | 8 bytes | Amount `123456789` |
| **Total** | **16 bytes** | Numbers written in little-endian |

### 6.1. Code for MappedFileNvmIntro.java

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.ReadOnlyBufferException;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;

import static java.nio.file.StandardOpenOption.*;

public final class MappedFileNvmIntro {
    private static final int SIZE = 16;

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Supply a fresh data file path");
        }

        Path file = Path.of(args[0]);

        try (FileChannel ch = FileChannel.open(
                file, CREATE_NEW, READ, WRITE)) {

            // Create a 16-byte backing file before mapping.
            ch.write(ByteBuffer.wrap(new byte[]{0}), SIZE - 1L);

            MappedByteBuffer data =
                    ch.map(FileChannel.MapMode.READ_WRITE, 0, SIZE);
            data.order(ByteOrder.LITTLE_ENDIAN);

            data.putInt(0, 0x4D415031);
            data.putInt(4, 7);
            data.putLong(8, 123456789L);

            data.force(0, SIZE);
            System.out.println("writtenRecord=7,123456789");
        }

        try (FileChannel ch = FileChannel.open(file, READ)) {
            MappedByteBuffer data =
                    ch.map(FileChannel.MapMode.READ_ONLY, 0, SIZE);
            data.order(ByteOrder.LITTLE_ENDIAN);

            System.out.println("reopenRecord="
                    + data.getInt(4) + "," + data.getLong(8));

            try {
                data.putInt(4, 99);
                System.out.println("readOnlyRejected=false");
            } catch (ReadOnlyBufferException ex) {
                System.out.println("readOnlyRejected=true");
            }
        }

        try (FileChannel ch =
                FileChannel.open(file, READ, WRITE)) {
            MappedByteBuffer copy =
                    ch.map(FileChannel.MapMode.PRIVATE, 0, SIZE);
            copy.order(ByteOrder.LITTLE_ENDIAN);
            copy.putInt(4, 99);
            System.out.println("privateValue=" + copy.getInt(4));
        }

        try (FileChannel ch = FileChannel.open(file, READ)) {
            MappedByteBuffer original =
                    ch.map(FileChannel.MapMode.READ_ONLY, 0, SIZE);
            original.order(ByteOrder.LITTLE_ENDIAN);
            System.out.println("fileValueAfterPrivate="
                    + original.getInt(4));
        }

        System.out.println("fileSize=" + Files.size(file));
    }
}
~~~

### 6.2. Run commands

Compile with **JDK 17+**:

~~~bash
javac --release 17 -encoding UTF-8 MappedFileNvmIntro.java
java MappedFileNvmIntro mapped.bin
~~~

**Note:** The path `mapped.bin` must **not already exist** because the example uses `CREATE_NEW`. To run it again, pick another test filename or safely delete the test file when no mapping is still using it; do not delete/overwrite important data.

**Stdout verified by compiling and running Java:**

~~~text
writtenRecord=7,123456789
reopenRecord=7,123456789
readOnlyRejected=true
privateValue=99
fileValueAfterPrivate=7
fileSize=16
~~~

### 6.3. Explaining the output

- `writtenRecord`: wrote ID and amount via a `READ_WRITE` mapping, called `force(0, SIZE)`.
- `reopenRecord`: opened a new channel and mapped `READ_ONLY`, reading back the exact values. This only proves **successful read-back**, **not a power-loss simulation to confirm crash durability**.
- `readOnlyRejected=true`: `putInt` on a read-only buffer throws `ReadOnlyBufferException`.
- `privateValue=99`: `PRIVATE` allows modifying data **within the private view**.
- `fileValueAfterPrivate=7`: the backing file still holds ID `7` because a private mapping does not propagate changes to the file.
- `fileSize=16`: the file was created with a full 16 bytes before mapping.

**Why extend the file beforehand?** According to `FileChannel.map`, the details of mapping a region beyond EOF are OS-dependent. The example writes one byte at offset `SIZE - 1` to create the file at the exact size before mapping, avoiding reliance on unspecified behavior beyond the file's bounds.

**Why use LITTLE_ENDIAN?** A binary format must choose an intentional endianness. Readers in other processes/languages/JDKs must know the layout and byte order to decode correctly.

**Why use putInt(offset,value)?** Absolute access does not modify the buffer's position; this makes manipulating fields at fixed offsets easy to understand. It **does not automatically solve data races** if multiple threads write concurrently.

## 7. Mapping lifecycle and unmapping

Several important API points:

- `FileChannel.close()` closes the channel but **does not immediately invalidate the mapping**.
- A mapped region exists independently of the channel after creation and is tied to the lifetime of the buffer/mapping; for `MappedByteBuffer`, releasing the mapping is tied to garbage collection.
- Do not assume a file can be deleted/renamed immediately after closing the channel. On some OSes, especially Windows, the file may still have mapping resources holding it.
- Avoid using internal cleaners/reflection into private JDK APIs to force unmapping as a portable design.

Applications should stop all tasks using the buffer before replacing a file, manage reference retention scopes, and test the lifecycle per target OS.

### 7.1. Do not truncate a file while mapped readers remain

According to the `MappedByteBuffer` Javadoc, a mapping may become inaccessible if the backing file is truncated or modified by another process. Errors may manifest at read/write time and depend on the OS.

If multiple processes access the same file, a coordination protocol is needed: file locks where appropriate, versioning, avoiding truncation while readers exist, OS-compliant rename/swap, and recovery testing.

### 7.2. Mapping is not inherently thread-safe for all operations

- `position`, `limit`, and `mark` are mutable buffer state.
- `duplicate()` creates a view with its own position while still sharing the **same backing content**.
- Multiple threads/processes modifying a region need proper synchronization.
- Mapping does not automatically provide `volatile` semantics, atomic multi-field commits, or transaction isolation.

With NVM, data **survives restarts** but may contain an incomplete record if power fails between operations. Durability and consistency still must be designed explicitly.

## 8. Size limits, load/isLoaded, and current API options

### 8.1. A single MappedByteBuffer is limited by int

`FileChannel.map(MapMode,long,long)` returns a buffer with an `int` capacity; the size of a single mapped buffer region via this overload cannot exceed `Integer.MAX_VALUE` bytes.

Larger files can still be processed using **multiple mapping windows**, each with an appropriate offset and size. Do not try to fit a multi-tens-of-GB file into a single buffer.

On **JDK 22+**, the `FileChannel.map(..., Arena)` API returning a mapped `MemorySegment` is another current option when you need an `Arena`-bound lifecycle, large regions, and scoped access. This is a separate API with newer JDK requirements; do not treat it as Java 17 code in main examples.

### 8.2. load/isLoaded is not flush

- `MappedByteBuffer.load()` attempts to bring the mapping's pages into physical memory, **best effort**.
- `isLoaded()` returns a **hint** about pages likely being resident, not a guarantee.
- `force()` is the mechanism for flushing mapped buffer changes.

Therefore, `isLoaded()==true` **does not prove** bytes are persisted, does not indicate DAX backing, and does not guarantee crash recovery.

### 8.3. When is mapping not the right solution?

Do not force mapping if:

- Files are small or read only once; simple streams/channels are easier to maintain.
- Files are continuously rotated/truncated and lifetimes cannot be managed.
- The system requires transactions, rollback, locking, and complex recovery; a database/storage engine is more suitable.
- OS/filesystem/hardware cannot be controlled yet `READ_WRITE_SYNC` is required in every environment.
- There are no tests and measurements proving mapping improves throughput/latency.

When benchmarking, measure **page faults, cache behavior, file size, `force` time, mapping/unmapping overhead, random/sequential workloads**, and concurrent multi-process impact.

## 9. Common errors and how to fix them

| Symptom or misconception | Why it happens | Resolution |
|---|---|---|
| Assuming NVMe SSD is NVM SYNC | NVMe SSD is block-based storage, not DAX by default | Check backing file/FS/hardware and `ExtendedMapMode` |
| `NonReadableChannelException` | Mode needs READ but channel lacks permission | Open channel with `READ` |
| `NonWritableChannelException` | `READ_WRITE`/`PRIVATE` requires WRITE permission | Open with both `READ` and `WRITE` |
| `ReadOnlyBufferException` | Writing to a `READ_ONLY` buffer | Choose a writable mapping if contract and permissions allow |
| `IllegalArgumentException` on map | Negative offset/size, size exceeding limit, or invalid args | Validate bounds before calling |
| Mapping beyond EOF | OS-dependent; may error or cause unwanted behavior | Proactively create file with sufficient size |
| `UnsupportedOperationException` on SYNC | Runtime/OS does not support extended map mode | Verify platform; explicitly fall back or fail |
| `IOException` on SYNC over regular file | Backing FS does not support MAP_SYNC/DAX or I/O error | Check filesystem, permissions, and actual configuration |
| `BufferOverflowException` / `IndexOutOfBoundsException` | Reading/writing past capacity/limit | Calculate layout and offsets accurately |
| `PRIVATE` put succeeds but file is unchanged | Copy-on-write does not update the backing file | Use `READ_WRITE` if persistence is wanted |
| Channel closed yet file remains locked | Mapping is still alive | Manage lifetime; do not assume channel close unmaps |
| Truncating file while another process maps it | Mapping may lose accessibility | Coordinate lifecycle and avoid risky operations |
| Using `channel.force(true)` instead of `buffer.force()` | Channel force does not guarantee flushing all mapped changes | Use the mapped buffer's force |
| Claiming crash safety because data reads back after reopen | Reopen does not test power loss; records may lack transactions | Test crash consistency, checksums/versioning |
| Treating `isLoaded()` as persisted | Only a hint about resident pages | Use force and evaluate the storage contract |
| Assuming multiple writers auto-sync because they map the same file | Shared backing content lacks automatic atomicity/isolation | Define locking/commit protocol |
| Silent fallback from SYNC to READ_WRITE | Changes storage path while misreporting status | Record mode and only fall back intentionally |

## 10. Workflow for adopting mapping/NVM in an application

1. **Set the goal:** do you need random file access performance, or true byte-addressable NVM?
2. **Inspect backing:** storage type, filesystem, DAX, permissions, size, and host configuration.
3. **Choose JDK:** Java 17+ for standard examples; if using `ExtendedMapMode`, ensure `jdk.nio.mapmode` and a suitable runtime.
4. **Design layout:** offsets, byte order, magic/version, alignment, checksums, and expected endianness.
5. **Select mode:** `READ_ONLY`, `READ_WRITE`, `PRIVATE` for regular files; SYNC modes only on supported NVM.
6. **Test error cases:** missing permissions, insufficient file size, unsupported mode, IOException, truncation, and concurrent access.
7. **Define flush policy:** when to `force`, commit markers, and how to recover from a crash mid-operation.
8. **Synchronize:** coordinate reads/writes across threads or processes, avoiding races with file lifecycle.
9. **Benchmark:** never assume mapping is always faster than stream/channel I/O.
10. **Protect data:** do not overlook file permissions, backups, encryption, and secrets inside memory-mapped regions.
11. **Release resources properly:** close channels, stop using mapped buffers, do not truncate/delete while active.
12. **Observe real failures:** log the active mode, map/force errors, flush latency, and recovery results.

## 11. Self-check questions

**Question 1.** Does `FileChannel.map(READ_WRITE, ...)` on a regular SSD mean the application is using NVM SYNC from Java 14?

**Answer:** No. That is a regular memory-mapped file. NVM SYNC uses extended modes and only works with compatible DAX/non-volatile RAM backing.

**Question 2.** How does `READ_WRITE_SYNC` differ from `READ_WRITE`?

**Answer:** It is an extended mode in `jdk.nio.mapmode` for NVM-backed file regions; `force` uses a cache-line writeback path when supported by the implementation, rather than being an optimization available on every filesystem.

**Question 3.** Does `force()` returning mean a multi-field record was committed atomically?

**Answer:** No. Flush and transaction atomicity are different; you still need versioning/checksums/commit protocols when crash consistency is required.

**Question 4.** Does closing `FileChannel` immediately unmap the buffer?

**Answer:** No. The mapped region does not depend on the channel after creation, and `MappedByteBuffer` persists tied to the buffer/GC lifecycle.

**Question 5.** Is `MapMode.PRIVATE` suitable for writing changes back to the original file?

**Answer:** No. Modifications belong to a private copy-on-write mapping and are not propagated to the backing file.

**Question 6.** Does `MappedByteBuffer.isLoaded()` returning `true` mean data has been flushed to NVM?

**Answer:** No. The result is only a hint about loaded pages, not a persistence guarantee.

**Question 7.** Why did the example write one byte at `SIZE-1` before mapping a new file?

**Answer:** So the file has a full 16 bytes before mapping, avoiding reliance on mapping-beyond-EOF behavior that documentation leaves OS-dependent.

**Question 8.** When SYNC mode is unsupported, should you silently switch to `READ_WRITE` and keep the "NVM enabled" label?

**Answer:** No. Only fall back when permitted by the storage contract, with tests and telemetry reflecting the true active mode. If NVM is required, reporting an error and stopping is appropriate.

**Question 9.** To process a 20 GB file, can you create a single `MappedByteBuffer` via `map(MapMode,long,long)`?

**Answer:** No. A single buffer's size is limited by `int`; mapping multiple windows or using the mapped `MemorySegment` API in newer JDKs is appropriate.

## Official documentation

- [OpenJDK JEP 352 — Non-Volatile Mapped Byte Buffers](https://openjdk.org/jeps/352): motivation and design of NVM mapping since Java 14.
- [JDK 25 — `ExtendedMapMode`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.nio.mapmode/jdk/nio/mapmode/ExtendedMapMode.html): `READ_ONLY_SYNC`, `READ_WRITE_SYNC`, support limits, and `MAP_SYNC`.
- [JDK 25 — `FileChannel`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/FileChannel.html): `map`, `force(boolean)`, MapModes, and lifecycle.
- [JDK 25 — `MappedByteBuffer`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/MappedByteBuffer.html): `force()`, `force(index,length)`, `load`, `isLoaded`, and truncation hazards.
- [JDK 17 — `MappedByteBuffer`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/MappedByteBuffer.html): baseline API of the executed example.
- [JDK 25 — `ByteBuffer`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteBuffer.html): byte-offset access, primitive encoding, byte order.
- [JDK 25 — `FileChannel.map(...,Arena)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/FileChannel.html): mapped MemorySegment on newer JDKs.
- [Linux Kernel — Direct Access for Files](https://docs.kernel.org/filesystems/dax.html): DAX requirements and states on Linux.
- [OpenJDK JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454): foundation of the `MemorySegment`/`Arena` API since Java 22.

**Key takeaway:** **Regular mapped files** and **NVM SYNC mapped files** can both be accessed via `MappedByteBuffer`, but they differ in storage backing, mapping mode, and flush mechanism. `force` does not create a transaction; closing a channel does not immediately unmap; changes on `PRIVATE` do not write to the file; and `READ_WRITE_SYNC` applies only on systems with supporting persistent-memory infrastructure. Verify the mode, backing file, and storage contract before deploying to production.
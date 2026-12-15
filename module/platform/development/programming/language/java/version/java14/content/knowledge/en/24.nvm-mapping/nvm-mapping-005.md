# Creating `MappedByteBuffer` via `FileChannel.map` — File and NVM Mapping in Modern Java

> **Objective:** learn how to use `java.nio.channels.FileChannel.map(MapMode,long,long)` to create a `MappedByteBuffer`, understand how file offsets map to buffer indices, choose among `READ_ONLY`/`READ_WRITE`/`PRIVATE`, synchronize with `force()`, manage lifecycles safely, and properly apply `ExtendedMapMode.READ_ONLY_SYNC`/`READ_WRITE_SYNC` when **supported NVM is truly present**. File-mapping APIs remain supported in Java SE 17/25/26; **JEP 352** NVM extensions have been available since Java 14. Main examples use **JDK 17+** without depending on preview features or deprecated internal native hacks.

## 1. What is file mapping? Distinguishing mmap, heap, and NVM

**Memory mapping** is a mechanism that maps a byte region from a file into a process's virtual address space. Instead of calling `read(...)` and copying data into a `byte[]` on the heap, an application can use buffer `get`/`put` operations to access file contents through the operating system's memory page management.

```text
Data file on storage
    byte 0 .......... 15 | 16 .......... 31 | 32 .....
                           ^               ^
                           | 16 B map area |
                           v               v
                       MappedByteBuffer
                       index 0 .......... 15
                           ^
                           |
                        Java get/put
```

Key components:

- **`FileChannel`**: file access channel supporting read, write, and `map`. Opened from a `Path` with `FileChannel.open(...)`.
- **`MappedByteBuffer`**: a **direct buffer** `ByteBuffer` representing the mapped file region. Provides `capacity()`, `position()`, `limit()`, `get()`, `put()`, `getInt()`, `putInt()`, plus `load()`, `isLoaded()`, and `force()`.
- **Virtual memory / page cache**: the OS handles mapping virtual addresses to memory pages and performing I/O as needed. Mapping **does not mean** the entire file is read into RAM upon creation.
- **NVM (non-volatile memory, e.g., properly configured persistent RAM)**: a hardware class that retains data even when power is off, which may enable optimized synchronous mapping through extended map modes. **A regular SSD does not imply NVM/DAX mapping is supported.**

**Lesson scope:** focuses on `FileChannel.map` creating `MappedByteBuffer`. `MemorySegment` with `Arena` from Java 22+ is another modern option for file mapping when deterministic lifetimes are needed; it is compared in section 10 rather than replacing the main content.

## 2. API signature and meaning of the three parameters

```java
MappedByteBuffer map(FileChannel.MapMode mode,
                     long position,
                     long size) throws IOException
```

- **`mode`** is the mapping mode: `READ_ONLY`, `READ_WRITE`, `PRIVATE`, or an implementation-supported custom mode such as `ExtendedMapMode.READ_WRITE_SYNC`.
- **`position`** is the **byte offset within the file**, counted from byte 0, **not** the current `FileChannel.position()`.
- **`size`** is the **number of bytes to map**, not the ending offset or total file size. `size` must be from 0 to `Integer.MAX_VALUE`; `position` must be non-negative.
- The return value is a `MappedByteBuffer` with **`position() == 0`**, **`limit() == capacity() == size`**, and an undefined mark.
- Creating a mapping **does not alter the current position of `FileChannel`**. Use `channel.position()` to check the channel's position and `mapped.position()` to check the buffer's position; they are independent states.

**Example mapping bytes 16–31:**

```java
MappedByteBuffer mapped = channel.map(
    FileChannel.MapMode.READ_WRITE, 16L, 16L);

mapped.putInt(0, 123); // Writes to bytes 16, 17, 18, 19 of the FILE.
mapped.putInt(4, 456); // Writes to bytes 20, 21, 22, 23 of the FILE.
```

This is a snippet inside a method with a `FileChannel channel` opened with **READ and WRITE**, and a file at least 32 bytes long. `mapped.putInt(0,...)` uses **index 0 relative to the mapped region**, not offset 0 in the file. `putInt(index,...)` is an **absolute** operation and does not change `mapped.position()`; whereas `putInt(value)` is **relative** and advances the buffer's position.

**Safety requirement:** before mapping, ensure the range `[position, position + size)` **already lies within the file**. According to the Javadoc, behavior when part of the requested region falls outside the file is **unspecified across operating systems**. Do not rely on a JVM sometimes extending the file automatically during `map` to write portable code.

## 3. Three standard `FileChannel.MapMode`s

| Map mode | Open `FileChannel` with | Writable via buffer? | Do writes affect the original file? |
|---|---|---|---|
| `READ_ONLY` | `READ` | **No**, writes throw `ReadOnlyBufferException` | Does not modify the file |
| `READ_WRITE` | **`READ` and `WRITE`** | **Yes** | Yes: changes eventually propagate to the file; use `force` to request durable writes per contract |
| `PRIVATE` | **`READ` and `WRITE`** | **Yes** (copy-on-write) | **No**: modified parts are a private copy and are not written back to the file |

Note that `PRIVATE` **still requires the file channel to be opened with both read and write permissions** per the `FileChannel.map` specification, even though changes in a private mapping are not written to the file. Lacking permissions may cause `NonWritableChannelException`.

### When to use `READ_ONLY`

```java
try (FileChannel channel =
         FileChannel.open(path, java.nio.file.StandardOpenOption.READ)) {
    MappedByteBuffer view = channel.map(
        FileChannel.MapMode.READ_ONLY, 0, channel.size());
    byte first = view.get(0); // Only valid if the file is non-empty.
    System.out.println(first);
}
```

This snippet assumes `Path path` exists and the file is non-empty. Any `put` on a read-only view is invalid. This mode suits data indices, lookup tables, or binary formats you do not want modified.

### When to use `READ_WRITE`

```java
MappedByteBuffer view = channel.map(
    FileChannel.MapMode.READ_WRITE, 0, 4096);

view.putInt(0, 42);
view.force(0, Integer.BYTES);
```

This snippet is valid only when the file is **at least 4096 bytes** long and the channel has read/write permissions. `force(index,length)` is how you request synchronizing the modified region to storage. Do not assume `putInt` itself guarantees data durability in case of power loss.

### When to use `PRIVATE`

```java
MappedByteBuffer privateView = channel.map(
    FileChannel.MapMode.PRIVATE, 16, 8);
privateView.putInt(0, 777);
```

If the file previously held a different integer at position 16, `privateView.getInt(0)` observes `777`, while the bytes at position 16 of the **original file** remain unchanged by this operation. `PRIVATE` is a *copy-on-write* mechanism, **not a transaction** that can be committed to the file via `force()`. To save new data, a separate file-writing workflow is required.

## 4. Opening the file, ensuring size, and creating the buffer properly

A safe practical sequence for portable examples:

1. Create or select a file **owned by the program**, in a directory with valid permissions.
2. Open `FileChannel` with `StandardOpenOption.READ` and `WRITE` (add `CREATE` when creating).
3. **Write defined data/padding** so the file is genuinely long enough; do not think `channel.truncate(newLength)` will **grow** a file — `truncate` only shrinks when the current length exceeds the parameter.
4. Compute offset + length with overflow checks and ensure the entire region lies within the file.
5. Call `map` with the appropriate mode. Then read/write using relative indices and synchronize if needed.
6. Close the channel with `try-with-resources`, while managing the **mapping lifecycle** per section 8.

Example initializing a 64-byte file:

```java
Path file = Files.createTempFile("mapped-", ".bin");
try (FileChannel channel = FileChannel.open(
        file, StandardOpenOption.READ, StandardOpenOption.WRITE)) {
    channel.write(ByteBuffer.wrap(new byte[64]));
    MappedByteBuffer mapped =
        channel.map(FileChannel.MapMode.READ_WRITE, 16, 16);
    mapped.putInt(0, 42);
    mapped.force();
}
```

This is a snippet inside a class/method that already imported `Path`, `Files`, `FileChannel`, `ByteBuffer`, `MappedByteBuffer`, and `StandardOpenOption`, **not a complete standalone program**. Do not map with `size=4096` when the file only contains 64 bytes and expect uniform behavior across OSes.

**Binary reading/writing:** `MappedByteBuffer` inherits `ByteBuffer.order(ByteOrder)`. The default byte order is `BIG_ENDIAN`; if a protocol stores data in little-endian, you must consistently call `order(ByteOrder.LITTLE_ENDIAN)` for both writing and reading. When working with bytes, `get(index)` returns a signed `byte`; to represent values 0–255, use `Byte.toUnsignedInt(...)`.

## 5. `force()` synchronization and durability semantics

`MappedByteBuffer` has two forms:

```java
mapped.force();                 // Request writing the entire mapped region.
mapped.force(0, Integer.BYTES); // Request writing the first 4 bytes of the buffer.
```

In `READ_WRITE`, `force()` requests pushing mapping changes to the storage device. According to Oracle Javadoc, if the file is on a **local storage device**, when the method returns, changes within the forced region of the buffer are guaranteed to have been written to the device per the API contract; for files on a **non-local device**, no such guarantee is made. `force(index,length)` may cause the system to flush additional bytes outside the requested range due to device granularity.

**Comparing two easily confused APIs:**

- `mapped.force()`: used to force **changes made through the mapped buffer** to be written to storage.
- `channel.force(true)`: guaranteed for changes made through **`FileChannel` methods**; the documentation explicitly states it **may or may not have any effect** on changes made through a `MappedByteBuffer`.

Therefore, **do not replace `mapped.force()` with `channel.force(true)`** when the goal is to synchronize data written via `mapped.put(...)`.

**Limits on durability and consistency:**

- `force()` does not automatically turn a sequence of `put` calls into an **atomic** transaction. An application can terminate mid-update of a record, leaving only some fields written.
- `force()` does not automatically perform WAL (write-ahead logging), checksums, versioning, replication, backups, or data-corruption recovery.
- If crash-consistency is required, design an explicit **format and write protocol**: write payload first, force, update verified metadata/commit marker, force again, and verify version/checksum on recovery. Exact flush ordering details also depend on storage and the application contract.
- If using network filesystems, container overlays, or special devices, understand the storage layer's semantics. Do not interpret a `force()` call as an absolute promise across all infrastructure.

**Other modes:** `force()` may **have no effect** on `READ_ONLY` or `PRIVATE`. For implementation-specific modes, force behavior is defined by that mode; see `READ_WRITE_SYNC` in section 9.

## 6. Standalone JDK 17+ program: `MappedFileDemo.java`

This example creates a **64-byte** file, maps exactly **16 bytes** starting at offset 16, writes two integers, forces the first 8 bytes, reads back from the file, and verifies `PRIVATE`, `READ_ONLY`, and buffer lifetime after channel closure.

Create file **`MappedFileDemo.java`**:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.ReadOnlyBufferException;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class MappedFileDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("mapped-demo-", ".bin");
        file.toFile().deleteOnExit();

        MappedByteBuffer mapped;
        try (FileChannel channel = FileChannel.open(file,
                StandardOpenOption.READ, StandardOpenOption.WRITE)) {
            channel.write(ByteBuffer.wrap(new byte[64]));

            long beforePosition = channel.position();
            mapped = channel.map(FileChannel.MapMode.READ_WRITE, 16, 16);
            mapped.order(ByteOrder.BIG_ENDIAN);
            mapped.putInt(0, 0x12345678);
            mapped.putInt(4, 2026);
            mapped.force(0, 8);

            System.out.println("size=" + channel.size());
            System.out.println("mappingCapacity=" + mapped.capacity());
            System.out.println("mappingPosition=" + mapped.position());
            System.out.println("channelPositionUnchanged=" +
                (beforePosition == channel.position()));
            System.out.println("mappedFirst=" + mapped.getInt(0));

            ByteBuffer data = ByteBuffer.wrap(Files.readAllBytes(file))
                .order(ByteOrder.BIG_ENDIAN);
            System.out.println("fileFirst=" + data.getInt(16));
            System.out.println("fileSecond=" + data.getInt(20));

            MappedByteBuffer privateView =
                channel.map(FileChannel.MapMode.PRIVATE, 16, 8);
            privateView.order(ByteOrder.BIG_ENDIAN);
            privateView.putInt(0, 777);
            System.out.println("privateFirst=" + privateView.getInt(0));
            System.out.println("fileAfterPrivate=" +
                ByteBuffer.wrap(Files.readAllBytes(file))
                    .order(ByteOrder.BIG_ENDIAN).getInt(16));

            MappedByteBuffer readOnly =
                channel.map(FileChannel.MapMode.READ_ONLY, 16, 8);
            System.out.println("readOnly=" + readOnly.isReadOnly());
            try {
                readOnly.put(0, (byte) 1);
            } catch (ReadOnlyBufferException expected) {
                System.out.println("readOnlyWriteRejected=true");
            }
        }

        System.out.println("mappedAfterClose=" + mapped.getInt(0));
    }
}
```

Compile and run from the file's directory using JDK 17+:

```bash
javac -encoding UTF-8 MappedFileDemo.java
java MappedFileDemo
```

**Exact stdout verified with OpenJDK 24 on Windows:**

```text
size=64
mappingCapacity=16
mappingPosition=0
channelPositionUnchanged=true
mappedFirst=305419896
fileFirst=305419896
fileSecond=2026
privateFirst=777
fileAfterPrivate=305419896
readOnly=true
readOnlyWriteRejected=true
mappedAfterClose=305419896
```

### Analyzing each result

1. `size=64`: the file is opened and written before mapping; the mapped range `[16,32)` lies **completely** inside the file.
2. `mappingCapacity=16` and `mappingPosition=0`: the buffer has a 16-byte view whose index starts at 0 even though the file offset starts at 16.
3. `channelPositionUnchanged=true`: `map` does not alter `FileChannel`'s current position, while absolute `putInt(index,...)` also does not advance the buffer's position.
4. `mappedFirst=305419896`: decimal value of `0x12345678` written at relative position 0. The next statement writes `2026` at relative index 4.
5. `fileFirst=305419896` and `fileSecond=2026`: after `force`, reading bytes from the file at **offset 16** and **offset 20** yields the same integers.
6. `privateFirst=777` while `fileAfterPrivate=305419896`: `PRIVATE` is copy-on-write and does not change the backing bytes.
7. `readOnly=true` and `readOnlyWriteRejected=true`: writing to `READ_ONLY` throws `ReadOnlyBufferException`, caught explicitly in the demo.
8. `mappedAfterClose=305419896`: after `FileChannel.close()`, the mapped buffer remains accessible because the mapping is **independent of the channel that created it**.

**Temp file note:** the demo calls `file.toFile().deleteOnExit()` to request cleanup on JVM exit. This is **not a guarantee of immediate deletion or deterministic mapping lifecycle cleanup**, especially upon abnormal process termination. In real applications, establish a dedicated file/mapping management strategy; never leave files holding sensitive data in unprotected temp directories.

## 7. Region mapping, buffer cursors, large data, and performance

### 7.1. File-relative offsets vs. buffer-relative indices

```text
File:   [bytes 0..15][bytes 16..31][bytes 32..63]
                      [ MAPPED 16 BYTES ]
Buffer:                0 .. 15
                            ^
mapped.get(0)  -> File byte 16
mapped.get(5)  -> File byte 21
mapped.get(15) -> File byte 31
```

Do not add the file offset again to `mapped.get(index)`. If mapped starting at file offset 16 and then calling `mapped.get(16)`, with capacity 16 that exceeds the view's bounds (index 16 is already **outside** `[0,16)`).

`ByteBuffer.get()/put()` has two variants:

- **Relative:** `buffer.get()`, `buffer.put(byte)`, `putInt(int)` use the current position and advance it accordingly.
- **Absolute:** `buffer.get(index)`, `put(index, byte)`, `getInt(index)`, `putInt(index, value)` do not modify the position.

You can use `slice()` or `slice(index,length)` to create a view over a sub-region of the mapping; contents share the same storage while position/limit/mark are independent. Across multiple threads, do not carelessly share a single buffer's mutable position state.

### 7.2. The `Integer.MAX_VALUE` limit

`FileChannel.map(MapMode,long,long)` returns `MappedByteBuffer` and requires `size <= Integer.MAX_VALUE`. Even for files larger than 2 GiB, a **single mapped buffer** from this overload remains bounded by the `int` type of capacity/index.

To handle large files on JDK 17+, you can **split into multiple mapped regions** using `long` offsets and care at page/chunk boundaries — for instance, chunks smaller than 1 GiB or aligned to the data format. Do not assume an entire multi-tens-of-GiB file can fit into a single `MappedByteBuffer`.

From **Java 22+**, the overload `FileChannel.map(mode,offset,size,Arena)` returns a `MemorySegment` with a `long` size and `Arena`-managed lifetime; it is the official alternative for problems requiring large mappings or deterministic unmap timing. See section 10.

### 7.3. `load()` and `isLoaded()` are not performance guarantees

- `mapped.load()` tries to load pages of the mapped region into physical memory; **best effort**, and may trigger page faults and I/O.
- `mapped.isLoaded()` returns a hint that data is "likely resident in RAM." `true` does not guarantee pages stay in RAM later; `false` does not prove all data is non-resident.
- Mapping is not always faster than `FileChannel.read()/write()`, especially for small files because creating mappings has its own overhead. Benchmark with real workloads, access patterns, page cache state, file sizes, and hardware.

**Do not call `load()` assuming it "pins" pages permanently in RAM.** If an application strictly requires page residency or low latency, OS tools/configurations and real measurements are needed.

## 8. Lifecycle, thread safety, and risks from file changes

### 8.1. Closing `FileChannel` does not destroy the mapping

According to the Javadoc:

- `MappedByteBuffer` and its mapping remain valid until the buffer is reclaimed by GC; **there is no public `MappedByteBuffer.close()`**.
- `FileChannel.close()` closes the channel but **does not invalidate the mapping**.
- Do not rely on undisclosed internal methods or `sun.misc.Unsafe` hacks to "unmap immediately"; that is not a portable, safe, or modern resource-management approach.

**Consequence:** on some OSes, the file remains mapped and may be hard to delete/rename even after the channel closes. For systems needing immediate file cleanup, log rotation, or file reuse, design the lifecycle and consider the `MemorySegment` with `Arena` API (Java 22+) in section 10.

### 8.2. Do not truncate / rewrite a file currently being mapped

If a process (or another process) shrinks or alters a mapped file, part of the mapped region may become **inaccessible**. The Javadoc warns that read/write operations on that region may produce OS/JVM-dependent exceptions or behavior, so **do not allow arbitrary file modifications while a mapping remains alive**.

Safe practices:

1. Fix the file size or establish an explicit resizing protocol.
2. Do not let a producer truncate or replace a file while consumers are reading from an older mapping.
3. If multiple processes access the file, define dedicated locking, versioning, and sequence/consistency protocols.
4. Do not use `force` to "repair" a mapping invalidated by file resizing.

### 8.3. Multiple threads and multiple processes

Mapping file contents **does not automatically make Java operations atomic or thread-safe**. `position()`/`limit()` methods mutate buffer state; multi-byte writes or multi-field updates are not guaranteed as a transaction by `MappedByteBuffer`.

Each thread can create `duplicate()` or `slice()` for independent position/limit, yet the views still share the **underlying contents**. If they write concurrently, proper synchronization is needed; across processes, purposeful IPC or file-locking mechanisms must be designed. `FileLock` can coordinate processes on supporting OSes, but does not automatically create a commit protocol or keep a mapped file consistent if another process ignores it.

## 9. Java 14+ synchronous NVM modes: `ExtendedMapMode`

Java 14 added **JEP 352 — Non-Volatile Mapped Byte Buffers**. Module **`jdk.nio.mapmode`** contains the class:

```java
import jdk.nio.mapmode.ExtendedMapMode;
```

Modes still present in **Oracle Java SE 25/26**:

| Extended mode | Purpose | Characteristics |
|---|---|---|
| `ExtendedMapMode.READ_ONLY_SYNC` | Read-only mapping backed by NVM | Disallows writes; requires OS/storage support for sync mapping |
| `ExtendedMapMode.READ_WRITE_SYNC` | Read/write mapping backed by NVM | `MappedByteBuffer.force()` can use **cache-line writeback** instead of file-device flush on supported platforms |

On Linux, the implementation note in the documentation mentions `mmap` flags `MAP_SYNC` and `MAP_SHARED_VALIDATE`. This pertains to files and filesystems supporting **direct access (DAX)/persistent memory**, not simply "running Linux means every file supports it." When the runtime does not support the mode, `FileChannel.map` may throw **`UnsupportedOperationException`**; I/O or storage errors must also be handled.

**Do not use `READ_WRITE_SYNC` unconditionally on HDD/SSD/NVMe or arbitrary temp directories.** This is an *NVM-specialized mode*, not a way to speed up every file mapping. `FileChannel.MapMode.READ_WRITE` itself is the appropriate portable path for most applications needing regular file mmap.

### 9.1. Synchronous mode probe example — with unsupported branch

Create file **`NvmSyncProbe.java`**:

```java
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import jdk.nio.mapmode.ExtendedMapMode;

public class NvmSyncProbe {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("nvm-sync-check-", ".bin");
        file.toFile().deleteOnExit();
        try (FileChannel channel = FileChannel.open(file,
                StandardOpenOption.READ, StandardOpenOption.WRITE)) {
            channel.write(ByteBuffer.wrap(new byte[4096]));
            try {
                var mapped = channel.map(
                    ExtendedMapMode.READ_WRITE_SYNC, 0, 4096);
                mapped.put(0, (byte) 7);
                mapped.force(0, 1);
                System.out.println("syncMappingAvailable=true");
            } catch (UnsupportedOperationException | java.io.IOException ex) {
                System.out.println("syncMappingAvailable=false");
                System.out.println("reasonType=" +
                    ex.getClass().getSimpleName());
            }
        }
    }
}
```

Module `jdk.nio.mapmode` is JDK-specific; compile and run explicitly with the module:

```bash
javac --add-modules jdk.nio.mapmode -encoding UTF-8 NvmSyncProbe.java
java --add-modules jdk.nio.mapmode NvmSyncProbe
```

**Verified result on OpenJDK 24 Windows with a regular temp file:**

```text
syncMappingAvailable=false
reasonType=UnsupportedOperationException
```

On a Linux system configured with **supported NVM/DAX** and a JDK supporting the mode, the program can enter the `syncMappingAvailable=true` branch, though there is **no guarantee** because default temp files are created in the temp directory which may not reside on NVM. To test a real NVM environment, place the file on an **administrator-configured NVM/DAX volume**, understanding permissions and mount options; do not assume `Files.createTempFile(...)` uses that region automatically.

**Do not automatically catch the exception and silently fall back to `READ_WRITE`** if business requirements depend on sync mode's durability semantics. Decide explicitly: report missing NVM capability, switch storage, or perform a fallback under a verified durability contract. That is why the probe code only **prints status** instead of changing modes silently.

## 10. Another modern option since Java 22+: `MemorySegment` and `Arena`

`FileChannel.map(MapMode,long,long)` returning `MappedByteBuffer` remains supported and **is not deprecated by the new API**. However, since Java **22**, the Foreign Function & Memory API (JEP 454) became final, providing a new overload:

```java
MemorySegment FileChannel.map(
    FileChannel.MapMode mode, long offset, long size, Arena arena)
```

A closeable `Arena` controls the **lifetime of the file mapping**. When `Arena.ofConfined()` is closed, the corresponding mapped `MemorySegment` becomes invalid and the memory region can be unmapped deterministically. `MemorySegment.byteSize()` uses `long`, making it suitable for regions exceeding `MappedByteBuffer`'s `int` limit.

Standalone Java 22+ program, also verified on OpenJDK 24:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.ValueLayout;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class MappedSegmentDemo {
    public static void main(String[] args) throws Exception {
        Path path = Files.createTempFile("segment-demo-", ".bin");
        path.toFile().deleteOnExit();
        try (FileChannel channel = FileChannel.open(
                     path, StandardOpenOption.READ, StandardOpenOption.WRITE);
             Arena arena = Arena.ofConfined()) {
            channel.write(ByteBuffer.wrap(new byte[16]));
            var segment = channel.map(
                FileChannel.MapMode.READ_WRITE, 0, 16, arena);
            segment.set(ValueLayout.JAVA_INT, 0, 42);
            segment.force();
            System.out.println("mapped=" + segment.isMapped());
            System.out.println("value=" + segment.get(ValueLayout.JAVA_INT, 0));
            System.out.println("size=" + segment.byteSize());
        }
    }
}
```

Run:

```bash
javac -encoding UTF-8 MappedSegmentDemo.java
java MappedSegmentDemo
```

**Verified stdout:**

```text
mapped=true
value=42
size=16
```

**Which one should you use?**

- **JDK 17/21 or existing APIs returning `ByteBuffer`:** `FileChannel.map(MapMode,long,long)` → `MappedByteBuffer` remains suitable, stable, and portable.
- **JDK 22+ and needing deterministic unmap timing / large mapped regions:** consider `FileChannel.map(..., Arena)` → `MemorySegment`.
- **Specialized NVM:** `ExtendedMapMode` remains a conditional specialized option; choose it when hardware, filesystem, and JDK genuinely support it. Using a modern Java API does not turn a regular file into a persistent-memory device.

Do not write code manually calling `Cleaner`, `Unsafe.invokeCleaner`, `finalize`, or touching raw native addresses to simulate unmapping; these approaches are not guaranteed replacements for `Arena` lifecycle management on modern JDKs.

## 11. Common errors when creating and using `MappedByteBuffer`

| Symptom | Common cause | Fix |
|---|---|---|
| `NonReadableChannelException` | Channel lacks `READ` permission yet mode requires reading | Open `FileChannel` with appropriate permissions |
| `NonWritableChannelException` | `READ_WRITE` or `PRIVATE` but missing `WRITE` | Open channel with **READ + WRITE** |
| `ReadOnlyBufferException` | Writing into a `READ_ONLY` mapping | Use an appropriate mode and check write permissions |
| `IllegalArgumentException` at `map` | `position < 0`, `size < 0`, or `size > Integer.MAX_VALUE` | Validate offset/size before calling |
| `IndexOutOfBoundsException` | Using file offset directly as buffer index | Compute index relative to the start of the mapped region |
| Mapping past EOF with unexpected behavior | Mapped region not yet within file size | Initialize/write sufficient size before mapping |
| Wrong-endian data | `ByteBuffer` defaults to big-endian while format expects little-endian | Set `order(ByteOrder.LITTLE_ENDIAN)` explicitly |
| Writes lack durability guarantees | Calling `put` without `mapped.force` | Force the appropriate buffer/region; verify storage semantics |
| `channel.force(true)` fails to guarantee flushing mapping | Channel force does not promise flushing mapped-buffer changes | Call `mapped.force()` |
| `PRIVATE` does not persist `put`s to file | Copy-on-write, not a writeback mode | Use `READ_WRITE` or write to file explicitly |
| `UnsupportedOperationException` with `READ_WRITE_SYNC` | Runtime/OS/file does not support NVM sync mapping | Verify NVM/DAX and choose an explicit error/fallback policy |
| Thinking `isLoaded() == false` means buffer is unusable | It is only a residency hint, not validity state | Still readable if the mapping is valid |
| Unable to delete/rename file on an OS | Mapping still alive even after FileChannel closed | Design lifecycle or use `MemorySegment` + `Arena` in Java 22+ |
| Error when file is truncated while mapped | Virtual memory region becomes inaccessible | Do not alter file/size outside protocol |
| Mapping a file >2 GiB into one buffer | `MappedByteBuffer` has `int` capacity | Split mapping into chunks or use `MemorySegment` from Java 22+ |
| Race condition / inconsistent data | Shared buffer lacking locking/versioning | Design ownership, synchronization, and crash-consistency protocol |

## 12. Checklist for production NVM mapping and mmap applications

1. Check JDK, OS, filesystem, and storage; determine **regular file vs. true NVM**, never guessing from drive names.
2. Select `FileChannel.MapMode` based on read/write permissions and data semantics; if using NVM sync, verify module and implementation support.
3. Ensure `[position,position+size)` lies within the file, avoiding `long` overflow during arithmetic.
4. If using `MappedByteBuffer`, map regions of size `<= Integer.MAX_VALUE` and compute relative indices.
5. Use the `ByteOrder` matching the binary format and test byte-level readback.
6. With `READ_WRITE`, call `mapped.force()` at points requiring durability; do not substitute `channel.force(true)` for mapped changes.
7. Distinguish **persisted bytes** from **transaction atomicity**; build commit/version/checksum protocols when crash recovery is needed.
8. Do not let files be truncated/replaced while live mappings exist; manage locking/permissions and cross-process coordination.
9. Do not assume `FileChannel.close()` releases the mapping; pick `MemorySegment` + `Arena` on Java 22+ if deterministic lifecycle is required.
10. Verify performance with real workloads (page faults, memory pressure, cache state, file size, latency) before optimizing.
11. With NVM sync, treat `UnsupportedOperationException` and `IOException` as normal unsupported-handling branches; never silently fall back.
12. Protect files containing sensitive data: permissions, encryption as required, trusted paths, cleanup, and avoiding leaking data in logs.
13. Only declare "NVM sync operational" after **succeeding on the target NVM volume itself** and verifying durability requirements; RAM/regular-file demos do not replace infrastructure tests.

## Official documentation

- Oracle Java SE 26 API, `FileChannel.map(MapMode,long,long)`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/FileChannel.html
- Oracle Java SE 26 API, `MappedByteBuffer` (`force`, `load`, `isLoaded`, lifetime): https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/MappedByteBuffer.html
- Oracle Java SE 25 API, `FileChannel.MapMode`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/FileChannel.MapMode.html
- Oracle Java SE 26 API, `jdk.nio.mapmode.ExtendedMapMode` (`READ_ONLY_SYNC`/`READ_WRITE_SYNC`): https://docs.oracle.com/en/java/javase/26/docs/api/jdk.nio.mapmode/jdk/nio/mapmode/ExtendedMapMode.html
- OpenJDK JEP 352 — *Non-Volatile Mapped Byte Buffers* (Java 14): https://openjdk.org/jeps/352
- OpenJDK JEP 454 — *Foreign Function & Memory API* (final feature in Java 22): https://openjdk.org/jeps/454
- Oracle Java SE 25 API, `java.lang.foreign.Arena` and `MemorySegment`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/foreign/package-summary.html
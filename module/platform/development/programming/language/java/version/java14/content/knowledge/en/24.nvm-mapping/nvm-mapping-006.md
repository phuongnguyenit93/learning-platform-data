# NVM Mapping: `force` and Pushing Data to Persistent Storage (Java 14+)

## 1. The problem to solve: once written to mapped memory, is data durable?

When using `FileChannel.map(...)`, Java brings a region of a file into the memory address space and returns a `MappedByteBuffer`. The program can modify bytes via `put(...)` as if manipulating memory. However, **modifying bytes in the buffer and ensuring changes reach the storage device are two distinct steps**.

For example:

```java
// Snippet inside a method with a MappedByteBuffer mapped as READ_WRITE.
mapped.putInt(4, 2026);   // Modify data through mapped memory.
mapped.force(4, 4);       // Request pushing the corresponding byte range to storage.
```

If `force` is omitted, changes in a `READ_WRITE` mapping may be flushed to the file by the OS **later**, yet the program has no explicit confirmation point that modified regions were pushed to storage. This is especially important for:

- Files holding crash-recovery state.
- Metadata records, checkpoints, or indices on storage.
- File regions placed on devices supporting **non-volatile memory (NVM)** / persistent memory and **direct access (DAX)**.
- Programs with explicit **data durability** checkpoints.

**Lesson topic:** understanding `MappedByteBuffer.force()` and `force(int index, int length)`, how they behave on regular mappings and specialized NVM mappings, limits of the Java API guarantees, proper usage, and how to test without equating "can read it back" with "power-loss survival proven."

### Currently applicable knowledge

`MappedByteBuffer` is a long-supported Java NIO API. The **`force(int, int)` overload has existed since Java 13**; **Java 14 added synchronous mapping for NVM** via JEP 352, through `jdk.nio.mapmode.ExtendedMapMode.READ_WRITE_SYNC` and `READ_ONLY_SYNC`. Those APIs still exist in modern JDKs, though **SYNC mapping is a JDK-specific extension dependent on device/OS support**. The main example uses **Java 17+** on regular files so every environment with NIO mapping can practice; NVM/DAX is separated and probed for support.

## 2. Understanding storage layers before calling `force`

You can picture the data path as follows:

```text
Java app: mapped.put(...)
           |
           v
Mapped memory addresses (mapped region)
           |
           +-- Regular READ_WRITE
           |       |
           |       v
           |   OS page cache / mmap mechanism
           |       |
           |     force()
           |       |
           |       v
           |   storage device holding the file
           |
           +-- READ_WRITE_SYNC if system supports NVM/DAX
                   |
                   v
               direct mapping to non-volatile memory
                   |
                 force()
                   |
                   v
              cache-line writeback per JDK/OS
                   |
                   v
              corresponding persistent domain
```

This diagram is an explanatory model, **not a guarantee that every OS/JVM shares the exact same physical pipeline**. Devices may have caches, controllers, write-guarantee policies, and custom paths. What matters most is **the `force` contract defined in the Javadoc**, not inferences drawn from a read operation.

### How do RAM, caches, and NVM differ?

- **Regular RAM** is volatile working memory: contents can be lost upon power loss.
- **File-backed mapped memory** is an address window into file contents; calling `put` to modify bytes does not mean all bytes have reached persistent storage.
- **NVM/persistent memory** is storage capable of retaining data when powered off due to hardware properties; direct mapping typically requires suitable hardware, filesystem, and **DAX** configuration.
- **CPU caches** may hold modifications not yet pushed to the persistence domain; therefore SYNC mappings use an appropriate writeback mechanism when `force` is called.

Do not equate **NVM** with "a file on an SSD." A file on a regular SSD can still use `READ_WRITE` and call `force`, yet **it does not automatically become `READ_WRITE_SYNC`/DAX**. Conversely, a virtual RAM region mapped from a file does not automatically gain persistent-memory durability.

## 3. `FileChannel.MapMode` options and the effect of `force`

`FileChannel.map(MapMode mode, long position, long size)` maps a file region. Understand the right mode:

| Mode | Meaning | What does `force` do? |
| --- | --- | --- |
| `FileChannel.MapMode.READ_WRITE` | General read/write mapping; changes can propagate to the file | **Yes**: requests pushing buffer changes to storage per the Javadoc contract |
| `FileChannel.MapMode.READ_ONLY` | Read-only mapping | **No useful effect** because contents cannot be modified through the buffer |
| `FileChannel.MapMode.PRIVATE` | Private copy-on-write mapping | **Does not write private modifications back to the file** |
| `ExtendedMapMode.READ_WRITE_SYNC` | Synchronous NVM read/write mapping when OS/JDK support it | On supporting implementations, `force` uses **cache-line writeback** instead of flushing through a file device |
| `ExtendedMapMode.READ_ONLY_SYNC` | Read-only NVM mapping, synchronous when OS/JDK support it | No buffer modifications exist to push to storage |

### Why is `PRIVATE` unsuitable for file durability?

`PRIVATE` performs **copy-on-write**: the program sees modified data in its private view, yet those changes are **not written back to the original file**. Calling `force` does not turn a private mapping into a permanent write.

If the goal is to persist changes to the file, choose **`READ_WRITE`**, open `FileChannel` with read/write permissions, and call `force` over the appropriate range. Never test `PRIVATE` by reading contents back *from that same private buffer* and concluding the file changed.

### NVM mapping is platform-optional

`jdk.nio.mapmode.ExtendedMapMode` belongs to **module `jdk.nio.mapmode`**, not the three standard `FileChannel.MapMode` constants. Both `READ_ONLY_SYNC` and `READ_WRITE_SYNC` carry `Since: 14` in the Java 25 API.

If the platform **does not support** the synchronous mode, `FileChannel.map(...)` may throw **`UnsupportedOperationException`**. According to Oracle's implementation notes, Linux uses mmap flags `MAP_SYNC` and `MAP_SHARED_VALIDATE` when selecting SYNC modes. Actual support also depends on the filesystem and whether the file is genuinely backed by persistent memory/DAX.

**Do not write `READ_WRITE_SYNC` expecting automatic support on Windows, every SSD, or every Linux filesystem.** If business requirements mandate NVM flushing, the program must **probe support and fail fast when unmet** rather than silently switching to another mode.

## 4. Two overloads of `MappedByteBuffer.force`

```java
MappedByteBuffer force()
MappedByteBuffer force(int index, int length)
```

These are concise method signatures. They belong to `java.nio.MappedByteBuffer` and both return `MappedByteBuffer` itself for chaining.

### 4.1. `force()`: entire mapped region

`mapped.force()` has the same effect as:

```java
mapped.force(0, mapped.capacity());
```

It operates on the **entire `capacity()`**, not merely the range from `position()` to `limit()`. Thus:

```java
// Snippet: assume mapped has capacity 16.
mapped.position(12);
mapped.limit(15);
mapped.force();        // Does not flush only the 3 bytes [12, 15).
```

If you only want to affect the modified range, choose the overload taking `index` and `length`, while remembering that the OS may flush beyond the requested range.

### 4.2. `force(index, length)`: selecting a range by byte offset in the buffer

```java
mapped.force(4, 4);
```

This means requesting to push changes of the **byte region from index 4 up to (before) index 8** in the buffer. `index` is an **offset relative to the buffer**, not the absolute byte offset from the start of the file if the mapping started at a non-zero offset.

Suppose:

```java
MappedByteBuffer mapped = channel.map(
        FileChannel.MapMode.READ_WRITE, 4096, 1024);
mapped.putInt(20, 123);
mapped.force(20, Integer.BYTES);
```

This is a snippet inside a method with a read/write `FileChannel channel` and a file containing the corresponding region. It requests flushing the region corresponding to **file offset 4096 + 20 = 4116**, not file offset 20.

**Note:** A `force(index,length)` range may cause the OS to write **bytes outside the requested range** if page/block/cache granularity requires it. This is permitted by the Javadoc, not a bug.

### 4.3. Bounds and exceptions

For a buffer with positive capacity, the Javadoc specifies:

- `index >= 0`;
- `index < capacity()`;
- `length >= 0`;
- `length <= capacity() - index`.

If violated, `force(index,length)` throws **`IndexOutOfBoundsException`**. For example, with capacity = 16, `force(14, 3)` is invalid because the range runs past the last byte. Using `index=0, length=0` with positive capacity is valid yet flushes zero bytes; do not abuse length 0 as a durability verification mechanism.

When writing data to the device fails, `MappedByteBuffer.force` may throw **`UncheckedIOException`** — unlike `FileChannel.force(boolean)`, which declares checked `IOException`.

### 4.4. `position()` and `limit()` are not the flush range

`force` is not a sequential `get/put` read/write and does not depend on the current cursor. Do not confuse `flip()`, `clear()`, or `rewind()` with flushing; those methods only adjust buffer state and do not guarantee writing data to the device.

In tests, you can record `position/limit` before and after `force` to verify they remain intact, though the main point remains **pushing data through the persistence API**, not moving cursors.

## 5. The durability contract of `force`: how far does the guarantee go?

According to the Java 25 Javadoc:

- For a `READ_WRITE` mapping on a **file residing on a local storage device**, when `force` returns normally, changes made to the **forced range** since buffer creation or the previous corresponding force **are guaranteed to be written to that storage device**.
- For a **file not residing on a local device** (e.g., some network filesystems), the API **makes no equivalent guarantee**.
- For `READ_ONLY` and `PRIVATE`, `force` **has no effect in pushing modified buffer data to the file**.
- For extended mapping modes such as `READ_WRITE_SYNC`, behavior is implementation-dependent; Oracle notes cache-line writeback for NVM/DAX regions when supported.
- For `force(int index,int length)`, the system **may write additional bytes outside the requested range**, yet only bytes within the specified range are what the application can rely on for the guarantee.

### What must not be inferred from this guarantee?

**`force` is neither a transaction nor an atomic commit mechanism.** On its own, it does not:

- Guarantee multiple fields are updated atomically together.
- Establish business commit ordering across unsynchronized writer threads.
- Perform checksums, versioning, journaling, or partial-corruption recovery.
- Guarantee that a rename, file creation, or directory metadata update has the same durability as mapped data.
- Protect against data loss from hardware failure, firmware bugs, filesystem bugs, misbehaving controllers, or physical destruction.
- Guarantee bytes on a **network filesystem** are safely on the final device.
- Prevent another program from modifying/truncating the mapped file or prevent races among threads.

**Recommendation:** Use `force` as **one part of a durability strategy**, and design data formats with versions/checksums, commit markers, or journals when self-recovery after crashes is required. Do not treat a single `force` as proof that a multi-update transaction completed atomically.

## 6. Complete Java 17+ program: `force` on a local file

The following example uses a **regular file** on an existing filesystem, requiring no special DAX/NVM. It verifies `MappedByteBuffer.force` behavior and range selection via arguments.

Create file **`MappedForceDemo.java`**:

```java
import java.nio.ByteBuffer;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class MappedForceDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("mapped-force-demo-", ".bin");

        try {
            boolean sameBuffer;
            boolean boundsChecked = false;
            int savedPosition, savedLimit;

            try (FileChannel channel = FileChannel.open(
                    file,
                    StandardOpenOption.READ,
                    StandardOpenOption.WRITE)) {

                // Create a 16-byte file before mapping.
                ByteBuffer initial = ByteBuffer.allocate(16);
                while (initial.hasRemaining()) {
                    channel.write(initial);
                }

                MappedByteBuffer mapped = channel.map(
                        FileChannel.MapMode.READ_WRITE, 0, 16);

                // Absolute puts do not alter position.
                mapped.put(0, (byte) 'N');
                mapped.put(1, (byte) 'V');
                mapped.put(2, (byte) 'M');
                mapped.put(3, (byte) '!');
                mapped.putInt(4, 2026);
                mapped.put(8, (byte) 'A');

                // Intentionally change position and limit before force.
                mapped.position(12);
                mapped.limit(15);
                savedPosition = mapped.position();
                savedLimit = mapped.limit();

                // Force range [0, 8) and verify returned buffer.
                sameBuffer = mapped.force(0, 8) == mapped;

                if (mapped.position() != savedPosition ||
                        mapped.limit() != savedLimit) {
                    throw new AssertionError(
                            "force changed position/limit");
                }

                // Force entire mapping, including marker at index 8.
                mapped.force();

                // capacity is 16, so [14, 17) is out of bounds.
                try {
                    mapped.force(14, 3);
                } catch (IndexOutOfBoundsException expected) {
                    boundsChecked = true;
                }
            }

            // Re-read the file to inspect visible data.
            byte[] data = Files.readAllBytes(file);
            String label = new String(
                    data, 0, 4, StandardCharsets.US_ASCII);
            int number = ByteBuffer.wrap(data).getInt(4);

            if (!"NVM!".equals(label) || number != 2026 ||
                    data[8] != (byte) 'A') {
                throw new AssertionError(
                        "Unexpected data after remapping");
            }

            System.out.println("fileBytes=" + data.length);
            System.out.println("label=" + label);
            System.out.println("version=" + number);
            System.out.println("marker=" + (char) data[8]);
            System.out.println("sameBuffer=" + sameBuffer);
            System.out.println("positionUnchanged=" +
                    (savedPosition == 12 && savedLimit == 15));
            System.out.println("boundsChecked=" + boundsChecked);
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

**Compile and run** with JDK 17+:

```bash
javac --release 17 -encoding UTF-8 MappedForceDemo.java
java MappedForceDemo
```

**Standard output from verified run:**

```text
fileBytes=16
label=NVM!
version=2026
marker=A
sameBuffer=true
positionUnchanged=true
boundsChecked=true
```

### Explaining each output line

- `fileBytes=16`: the program prepared a full 16-byte file instead of relying on mapping past an unallocated file end.
- `label=NVM!`: first four bytes written via absolute `put(index,byte)` calls.
- `version=2026`: `putInt(4, 2026)` writes four bytes at indices 4..7. `ByteBuffer` defaults to BIG_ENDIAN, and `ByteBuffer.wrap(...).getInt(4)` reads the same format.
- `marker=A`: byte at index 8 was also written, followed by `force()` on the whole mapping.
- `sameBuffer=true`: `force(0,8)` returns the buffer itself without creating a new copy.
- `positionUnchanged=true`: verifies `force` does not mutate the active cursor/limit.
- `boundsChecked=true`: range `force(14,3)` exceeds capacity 16 and throws `IndexOutOfBoundsException` as expected.

**What this example does NOT prove:** Successful read-back **is not a power-loss or crash test**. After writing, the OS may serve data from cache or an already-flushed mapping. The test demonstrates **API invocation, boundary checks, and observable file state**. Durability guarantees must be understood through the **Javadoc contract** and device/filesystem capabilities, not simulated by "it reads back."

### Why use `try-with-resources`?

`FileChannel` closes automatically. `MappedByteBuffer` is a mapped buffer whose mapping lifetime **does not depend on closing the channel**; the mapping generally remains valid until the buffer is GC'd, per `FileChannel.map` contract. Therefore **closing the channel does not replace `mapped.force()`** and is not an immediate deterministic unmap.

The temp file is deleted in `finally`; on platforms with strict mapping-lock policies (notably Windows), deleting a file still mapped may be affected by native mapping/GC lifetime. Real applications should manage lifecycle and deletion/truncation policies very carefully; do not rely on `System.gc()` as a guaranteed unmap or durability mechanism.

## 7. Real NVM mapping: `ExtendedMapMode.READ_WRITE_SYNC`

Java 14's headline NVM feature is the **extended map mode**:

```java
import jdk.nio.mapmode.ExtendedMapMode;

// Snippet: assume an existing read/write FileChannel channel,
// file backed by persistent memory, and filesystem supporting DAX.
MappedByteBuffer mapped = channel.map(
        ExtendedMapMode.READ_WRITE_SYNC, 0, 4096);

mapped.putInt(0, 2026);
mapped.force(0, Integer.BYTES);
```

This snippet **only illustrates the API** and is not a complete program. It **cannot run universally** on all machines; if the OS/JDK/filesystem does not support SYNC map modes, calling `map` may throw `UnsupportedOperationException`.

**When the mode is supported**, the `ExtendedMapMode` Javadoc states that `force` on a `READ_WRITE_SYNC` buffer is performed via **cache-line writeback** instead of regular file-device flushing. The goal is to push CPU cache updates to the NVM persistence domain appropriately for this mapping type.

### What does `READ_ONLY_SYNC` mean?

`READ_ONLY_SYNC` is a read-only mode for mapping files backed by non-volatile RAM. Because modifying the buffer through standard APIs is disallowed, calling `force` has no updates to push to storage. For durable updates, you must use **`READ_WRITE_SYNC`** on a supporting platform, rather than attempting to write to a read-only buffer.

### NVM and extended modes are not portable across all JVMs

`ExtendedMapMode` is **JDK-specific**, belonging to module `jdk.nio.mapmode`. To compile an example importing this module, declare the module in your build:

```bash
javac --release 17 --add-modules jdk.nio.mapmode -encoding UTF-8 SyncMapCapabilityDemo.java
java --add-modules jdk.nio.mapmode SyncMapCapabilityDemo
```

These commands pair with the file in section 8. On platforms not supporting SYNC mode, `map` may throw `UnsupportedOperationException`. Never automatically turn that failure into "NVM is enabled."

## 8. Program probing SYNC mapping capability without pretending every machine has NVM

File **`SyncMapCapabilityDemo.java`**:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import jdk.nio.mapmode.ExtendedMapMode;

public class SyncMapCapabilityDemo {
    public static void main(String[] args) throws IOException {
        Path file = Files.createTempFile(
                "sync-map-probe-", ".bin");

        try (FileChannel ch = FileChannel.open(
                file,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE)) {

            ch.write(ByteBuffer.wrap(new byte[4096]));

            try {
                ch.map(ExtendedMapMode.READ_WRITE_SYNC, 0, 4096);
                System.out.println("syncMapSupported=true");
            } catch (UnsupportedOperationException expected) {
                System.out.println("syncMapSupported=false");
            } catch (IOException mappingError) {
                System.out.println("syncMapOpenFailed=" +
                        mappingError.getClass().getSimpleName());
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

**On the tested Windows JDK 24 environment**, build targeting Java 17:

```bash
javac --release 17 --add-modules jdk.nio.mapmode -encoding UTF-8 SyncMapCapabilityDemo.java
java --add-modules jdk.nio.mapmode SyncMapCapabilityDemo
```

**Standard output of this test run:**

```text
syncMapSupported=false
```

This states that **the platform/file in the test does not support `READ_WRITE_SYNC`**. This is a **valid and important result**, not a Java compiler error. When actually using a file on supported NVM/DAX, the result can be `true`. If mapping encounters a real I/O error, the program prints `syncMapOpenFailed=...` with the corresponding exception class name.

**Test limitation:** The temp file is created on the default filesystem. A `false` result there **does not prove no other NVM device exists in the machine or system**; it only reflects the SYNC map request at the exact path and environment tested.

### How should fallback be handled?

If you need **regular file durability**, you can pick `READ_WRITE` and `force` per the Javadoc contract for local storage. If the problem requires **DAX/persistent-memory SYNC characteristics** for specific latency and design reasons, do not silently fall back and log "NVM mode active."

Example of an explicit policy:

```java
// Snippet: use only if the project explicitly designed an allowed fallback.
try {
    useSyncMapping();
} catch (UnsupportedOperationException unsupported) {
    // Fall back only when product requirements accept regular mode
    // and performance/durability have been re-evaluated.
    useOrdinaryReadWriteMapping();
}
```

This snippet is not standalone: `useSyncMapping` and `useOrdinaryReadWriteMapping` are hypothetical business methods. If SYNC mode is a **mandatory requirement**, fail fast with a helpful configuration error and preserve the cause, rather than silently disabling the feature.

## 9. `MappedByteBuffer.force` differs from `FileChannel.force(boolean)`

This is a very common mistake when migrating from `FileChannel.write` to memory mapping.

| API | Primary scope | Exceptions | Guarantee notes |
| --- | --- | --- | --- |
| `MappedByteBuffer.force()` | Contents of the entire mapped buffer | `UncheckedIOException` on write error | Intended for changes made **through the mapped buffer** |
| `MappedByteBuffer.force(index,length)` | Specified range within the mapping | `IndexOutOfBoundsException`, `UncheckedIOException` | Byte offset relative to buffer; allowed to write beyond the range |
| `FileChannel.force(false)` | File contents updated via channel | `IOException` | Forces content only; may not force metadata |
| `FileChannel.force(true)` | File content and metadata per contract | `IOException` | OS decides details; does not replace `mapped.force()` by default |

**Key point from `FileChannel.force` Javadoc:** This method **only guarantees** forcing changes made through FileChannel methods (or related FileOutputStream/RandomAccessFile per contract); it **may or may not have any effect** on changes to a `MappedByteBuffer` obtained from `map(...)`.

Thus, when code does:

```java
// Snippet: writing via mapped buffer
mapped.putInt(0, 2026);
channel.force(true); // Should not be treated as a reliable substitute for mapped.force()
```

what must be used to guarantee mapped region changes are pushed is:

```java
mapped.force(0, Integer.BYTES);
```

Conversely, when modifying contents via `channel.write(...)` and needing to push both content and metadata, `channel.force(true)` is the appropriate API for changes within the channel's contract.

**If a transaction both updates a mapping and changes file metadata**, the design must account for both scopes, write ordering, crash consistency, and filesystem behavior. **No single `force` call guarantees multiple resources/paths are committed atomically.**

## 10. `force` vs. `load`, `isLoaded`, `flip`, and `clear`

Nearby methods are easy to mix up:

- `mapped.load()`: attempts to bring the mapping's data **into RAM**; may cause page faults/I/O. **Not a persist operation**.
- `mapped.isLoaded()`: indicates it is likely that data is resident in physical memory; this is a **hint**, not a firm guarantee, and **does not indicate it was flushed to storage**.
- `mapped.force()`: requests **pushing mapping modifications** to storage per contract.
- `mapped.flip()`: swaps `limit/position` to switch from sequential writing to sequential reading; **does not flush**.
- `mapped.clear()`: resets cursor/limit to reuse the buffer; **does not erase data and does not guarantee flushing**.
- `mapped.rewind()`: resets position to the start of the buffer; **does not affect durability**.
- `channel.close()`: closes the channel; the created mapping has its own lifetime, **and closing must not be treated as `mapped.force()`**.

A program calling `load` before `force` may inadvertently trigger extra I/O without solving durability properly. Choose APIs by purpose: **faster reads** and **durable writes** are two distinct goals.

## 11. Performance: what range to force, when, and at what cost?

`force` can trigger storage synchronization or cache-line writeback, so cost depends on:

- Size and number of data pages needing flushing.
- Mapping type: regular `READ_WRITE` vs. NVM `READ_WRITE_SYNC`.
- Filesystem, driver, controller, device, and concurrent I/O load.
- Width of the forced region and scatter of modifications.
- Call count, frequency, batching opportunities, and logging strategy.
- Page/memory granularity and actual flushes extending beyond the specified range.

### Three usage patterns

**A. Flush the entire mapping at a checkpoint**

```java
// Snippet: multiple edits have been written to the mapped buffer.
updateManyRecords(mapped);
mapped.force();
```

Appropriate when the entire data region should be pushed at a clear checkpoint. `updateManyRecords` is a hypothetical business method; the snippet is not standalone.

**B. Flush the exact logical range just modified**

```java
mapped.putLong(128, 42L);
mapped.force(128, Long.BYTES);
```

This snippet assumes the mapping has sufficient `capacity()` and is writable. Use when only a small segment needs immediate durability. Still, do not assume the OS writes **only** eight physical bytes, since the API allows writing additional bytes due to granularity.

**C. Batch modifications at durability milestones**

```java
// Business pseudocode:
for (RecordUpdate update : batch) {
    writeMappedRecord(update);
}
forceAffectedRegions();
markBatchComplete();
```

The block above is **pseudocode**, not a program with defined classes and methods. If crash consistency is required, `markBatchComplete` also needs safe ordering and persistence design rather than merely marking "done" in RAM.

### Do not force every byte unconditionally

Calling `force(0,1)` after every `put(byte)` can produce a huge number of sync operations, especially when storage has page/block granularity. Choose flush frequency based on **required durability**, **acceptable data loss window**, and **latency SLOs**. Measure on real devices with realistic data sizes and loads rather than inferring NVM speed from a temp-file JVM microbenchmark.

## 12. Crash consistency: `force` must work together with data format

Suppose a record consists of:

```text
version (4 bytes)
length  (4 bytes)
payload (n bytes)
checksum (4 bytes)
commit flag
```

If fields in the mapped file are updated in place followed by a single `force`, the system can crash **mid-update**, leaving the record **part old, part new**. The API does not turn `putInt` and `put(byte)` into a transaction.

Several design principles (not a complete crash-safe algorithm):

1. **Define an explicit on-disk format**, including byte order, size, alignment, version, and checksum.
2. **Avoid modifying an already-committed record in place** if readers must always observe a consistent state.
3. **Consider dual slots / copy-on-write or a journal**, each entry carrying a sequence number and checksum.
4. **Push the new record's contents** by calling `force` on the right range before publishing the new state.
5. **Design commit markers/metadata** and durability ordering rules matching hardware/filesystem behavior; markers also need dedicated persistence handling.
6. **After a crash**, recover by selecting a complete/valid record via checksum/version, rather than assuming all writes were atomic.
7. **Test failures and restarts** at multiple points; do not test only "normal run completes then reads back."

**Warning:** The strategy above outlines principles for design analysis. Atomicity, tear-free writes, ordering, and flushing in storage systems have strict requirements; **you cannot claim two consecutive `force` calls automatically form a safe transaction** without an explicit commit protocol and clear hardware assumptions.

## 13. Mapping lifecycle, concurrency, and data safety

### 13.1. Do not write/truncate the file concurrently without coordination

`MappedByteBuffer` reflects a file-backed region. Contents can be modified by another program or thread. If the file is **truncated** while the buffer remains mapped, part of the mapping may become inaccessible, with OS/JVM-dependent error behavior per the Javadoc.

Therefore:

- Allow only a single writer or an explicit coordination protocol for multiple writers.
- Avoid resizing/truncating the same file while a mapping is still in use.
- Partition the byte ranges each writer is permitted to modify.
- Document locking, memory visibility, and read-after-write design; `force` **is not a lock or memory barrier for the entire Java object graph**.
- Do not assume changes from another process appear immediately on a fixed schedule.

### 13.2. Mappings outlive `FileChannel`

`FileChannel.map(...)` returns a `MappedByteBuffer`; the mapping persists until the corresponding buffer is garbage-collected per the API contract. **`FileChannel.close()` does not cause the created mapping to disappear immediately.**

This affects file deletion, renaming, address space, and resource lifecycles on some OSes. For systems needing **deterministic unmapping**, modern Java also supports mapped memory segments via `FileChannel.map(..., Arena)` (since Java 22) in a different design context; avoid hacks accessing `sun.misc.Unsafe` or internal APIs to force unmapping.

This lesson focuses on `MappedByteBuffer.force`; when choosing another API such as `MemorySegment.force()`, read that mapping type's documentation and manage the `Arena` accordingly.

### 13.3. Exceptions and failure handling

`MappedByteBuffer.force` can throw **`UncheckedIOException`** when an I/O flush fails. For example:

```java
// Snippet inside a method that has logger and mapped.
try {
    mapped.force();
} catch (java.io.UncheckedIOException failure) {
    logger.log(
            java.util.logging.Level.SEVERE,
            "Failed to persist mapped file region", failure);
    throw failure;
}
```

This is not standalone code; it illustrates **preserving the Throwable/stack trace** when logging. When flushing fails, do not record "checkpoint completed" or transition state to success. Decide whether to retry, quarantine the file, fail fast, or enter read-only mode based on business requirements and storage characteristics.

If using `FileChannel.force(boolean)`, handle its checked `IOException` per that method's contract. Never catch all exceptions and return a default value that fools the system into thinking data is durable.

## 14. Common misconceptions

| Claim / mistake | Why it is wrong | Proper practice |
| --- | --- | --- |
| "Once `put(...)` finishes, data is persistent" | Mapping may still be dirty only in cache | Call `force` when durability milestones are required |
| "Calling `flip()`/`clear()` flushes" | Only changes buffer state | Use `MappedByteBuffer.force` |
| "`load()` = pushes data down to NVM" | `load` brings pages **into RAM**, not persistence | Distinguish `load` and `force` |
| "`force()` only flushes from position to limit" | It equals `force(0,capacity())` | Use `force(index,length)` to target a range |
| "`force`'s index is an absolute file offset" | Index is relative to the mapped buffer | Add mapping offset when reasoning about file location |
| "`force(14,3)` is valid for capacity 16" | Range exceeds capacity | Verify `index+length <= capacity` |
| "`force(index,len)` writes strictly len physical bytes" | OS may flush extra blocks/pages | Do not rely on exact physical I/O byte count |
| "`PRIVATE.force()` saves edits to original file" | Private copy-on-write does not propagate to file | Use `READ_WRITE` |
| "`READ_ONLY.force()` guarantees persistence" | No writes occur through a read-only buffer | Do not use force to claim the file was updated |
| "`FileChannel.force(true)` always replaces `mapped.force()`" | Javadoc does not guarantee flushing writes made via mapped buffer | Flush using the mapped buffer itself |
| "`READ_WRITE_SYNC` works on every machine" | JDK/OS/filesystem/NVM may not support it | Check capability, handle UOE |
| "SSD = NVM DAX" | Regular SSD storage differs from direct persistent memory | Verify hardware and DAX filesystem |
| "force succeeds = multiple records committed atomically" | `force` is not a transaction | Use journals/checksums/commit protocols |
| "Reading file back after close proves power-loss survival" | Caches may return normal data | Check per contract; run separate crash tests |
| "Mapping disappears when channel closes" | Mapping has its own lifecycle | Manage lifecycle; avoid truncating/deleting while active |
| "If force errors, report saved anyway" | Durability was not confirmed | Log Throwable, fail or retry under control |
| "Forcing a network file has local guarantees" | API offers no equivalent guarantee | Verify NFS/SMB/provider semantics |
| "Any `MappedByteBuffer` maps NVM" | Standard modes do not prove DAX | Use `ExtendedMapMode` in proper environments when needed |

## 15. Checklist for deploying durable data on mapped files

- [ ] Identified **actual storage** as regular local file, network file, or NVM/DAX?
- [ ] Selected **`READ_WRITE`** or `READ_WRITE_SYNC` (only when supported) as required?
- [ ] File created/sized appropriately before mapping?
- [ ] Every `put` needing durability covered by a **corresponding `force` range**?
- [ ] `index` of `force(index,length)` buffer-relative and within capacity?
- [ ] Understood `force()` flushes full capacity, not just position..limit?
- [ ] Handled `UncheckedIOException` and channel open/map errors?
- [ ] Not treating `FileChannel.force(true)` as a default substitute for mapped force?
- [ ] If using SYNC mapping, verified DAX/OS/JDK without silent fallback?
- [ ] Not assuming network storage provides local durability guarantees?
- [ ] For critical data, planned checksums, versions, crash recovery, and testing?
- [ ] Coordinated concurrent writers and prevented unintended resizing/truncation of mapped files?
- [ ] Measured flush overhead and chosen appropriate batching/range sizes?
- [ ] Not using `load`/`clear`/`flip` as fake persistence?
- [ ] Established OS-appropriate mapping lifecycle and file cleanup strategy?
- [ ] Distinguished **successful read-back** from genuine power-loss/durability testing?

## 16. Self-check questions

**1. Why is `mapped.putInt(...)` insufficient if the application needs a durably written checkpoint?**

Because it only modifies mapped memory. `force` provides the operation to request pushing changes per the Java API contract; without `force`, writeback timing is left to the OS.

**2. Does `force()` flush `position..limit` or the entire `capacity`?**

The **entire `capacity`**; the API defines it as equivalent to `force(0, capacity())`.

**3. With a mapping at file offset 4096, which bytes does `force(20,4)` refer to?**

Buffer byte indices 20..23, corresponding to file offsets 4116..4119 of that mapping.

**4. After `force(0,4)`, is the OS guaranteed to write strictly four bytes?**

No. The Javadoc permits writeback outside the range when required by storage/page granularity.

**5. Does `FileChannel.force(true)` definitely push changes written via `MappedByteBuffer.put`?**

No. The `FileChannel.force` Javadoc makes no general guarantee for changes made via mapped buffers; use `mapped.force` for that purpose.

**6. How does `READ_WRITE_SYNC` differ from `READ_WRITE`?**

SYNC mode targets persistent-memory-backed files and, on supporting implementations, uses cache-line writeback on `force`; regular mode flushes via the file/device mechanism. SYNC mode **is not portable to every OS/file**.

**7. Why does reading back `NVM!` in the example not prove power-loss resilience?**

Because a normal read can observe data from cache or after a flush; it does not simulate power loss between steps. You need the API contract, device guarantees, and controlled crash/recovery tests together.

**8. Does `force` automatically make a multi-field record update atomic?**

No. You must design layout, checksums/versions, journals/commit markers, and verify persistence/ordering on real storage.

## 17. Currently applicable official sources

- [Oracle Java 25 API — `MappedByteBuffer`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/MappedByteBuffer.html): `force()` and `force(index,length)` contracts, local/non-local limits, exceptions, and lifecycle.
- [Oracle Java 25 API — `FileChannel`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/FileChannel.html): `map`, `force(boolean)`, MapModes, guarantee limits when using mapped buffers.
- [Oracle Java 25 API — `ExtendedMapMode`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.nio.mapmode/jdk/nio/mapmode/ExtendedMapMode.html): `READ_ONLY_SYNC`/`READ_WRITE_SYNC` and NVM cache-line writeback.
- [Oracle Java 25 API — `FileChannel.MapMode`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/FileChannel.MapMode.html): `READ_ONLY`, `READ_WRITE`, `PRIVATE`.
- [OpenJDK JEP 352 — Non-Volatile Mapped Byte Buffers](https://openjdk.org/jeps/352): history of adding non-volatile memory mapping support in Java 14 and persistence goals.
- [Oracle Java 25 API — `MemorySegment`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/foreign/MemorySegment.html): another modern mapped-memory option when applications require `Arena`-managed lifecycles.

**Key takeaway:** With `MappedByteBuffer`, **`force` is the point where you request pushing mapping changes to storage**, not a cursor change, thread synchronization, or transaction. Use **`force(index,length)`** when only a sub-region is needed; use **`READ_WRITE_SYNC`** for NVM/DAX **only when supported by the platform**. Always distinguish **local-file guarantees**, network/storage limits, and the need for crash-recovery design.
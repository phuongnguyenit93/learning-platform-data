# Managing Channel Lifecycles, Mapped Regions, and Resource Limits in Java NVM Mapping

## 1. Why manage the lifecycle of mapped regions?

**Memory-mapped files** let Java access a file region like memory instead of performing individual `FileChannel.read/write` calls. This is a foundational Java NIO mechanism and is also used for **NVM (non-volatile memory)** when the OS, filesystem, and device support appropriate mappings.

When using memory mapping, developers must distinguish at least three resources:

1. **File channel (`FileChannel`):** represents an I/O channel; can be closed via `close()` and should be placed in `try-with-resources`.
2. **Mapped region:** a virtual address range bound to a file region. It can continue existing **after the channel is closed**.
3. **Stored data and persistence lifecycle:** edits in the mapping may need `force()`; closing the channel or freeing the mapping is not an automatic substitute for ensuring data has been written to the device.

Since Java 22, explicit management is also available through **`MemorySegment` and `Arena`**, allowing mapped segments whose lifetime is tied to a closeable arena. This is the modern approach for new applications needing exact unmap control; `MappedByteBuffer` remains standard, supported, and well suited when targeting Java 17/21.

**Takeaway to remember:** `channel.close()` **is not equivalent to** "the mapping was unmapped"; `mapped.force()` **is not equivalent to** "the mapping was freed"; `arena.close()` **should not be treated as a data-flush call replacing `force()`**.

## 2. Java 14 NVM context and currently applicable APIs

### 2.1. MappedByteBuffer: standard mapping mechanism

Java can create a mapped region with:

~~~java
MappedByteBuffer buffer = channel.map(
        FileChannel.MapMode.READ_WRITE, offset, length);
~~~

The `FileChannel.map(MapMode, long, long)` overload returns `MappedByteBuffer`, part of `java.nio` for a long time and **still supported in Java 17, 21, 25/26**.

Basic modes:

| Mode | Access permissions | Effect on file |
| --- | --- | --- |
| `READ_ONLY` | Read-only | Disallows writing via the mapped region |
| `READ_WRITE` | Read/write | Changes can propagate to the file; use `force()` when flushing is needed |
| `PRIVATE` | Copy-on-write | Private changes are not propagated back to the file |

To map `READ_WRITE` or `PRIVATE`, the channel generally must be opened with **both read and write permissions**. For `READ_ONLY`, the channel needs read permission.

### 2.2. Extended NVM feature since Java 14

JEP 352 (*Non-Volatile Mapped Byte Buffers*) introduced module `jdk.nio.mapmode` with `ExtendedMapMode`:

~~~java
import jdk.nio.mapmode.ExtendedMapMode;

MappedByteBuffer mapped = channel.map(
        ExtendedMapMode.READ_WRITE_SYNC, offset, length);
~~~

This is a **snippet for supporting NVM environments**, not an example runnable on every machine. Extended map modes:

- `READ_ONLY_SYNC`: read-only mapping for files on non-volatile RAM.
- `READ_WRITE_SYNC`: read/write mapping for NVM; `force()` can use cache-line writeback depending on implementation and platform.

Per Oracle documentation for modern JDKs, these modes are **JDK-specific**, defined in module `jdk.nio.mapmode`. On Linux, the mechanism may use `MAP_SYNC` and `MAP_SHARED_VALIDATE`. It **requires compatible filesystem/mount/device/NVM support**; passing `READ_WRITE_SYNC` on a temp file over a regular SSD or Windows expecting universal success is incorrect.

When unsupported, `FileChannel.map` may throw `UnsupportedOperationException`. Never silently switch from `READ_WRITE_SYNC` to `READ_WRITE` by default for data requiring NVM persistence guarantees; an explicitly evaluated fallback policy is needed.

**The standalone runnable examples in this lesson use standard `READ_WRITE`** so no NVM hardware is required. The goal is learning **lifecycle and resource limits**; on real NVM systems, the same ownership/lifetime rules still apply.

### 2.3. Modern MemorySegment API since Java 22

Since **Java 22 (JEP 454)**, the Foreign Function & Memory API is final. `FileChannel` has the overload:

~~~java
MemorySegment mapped = channel.map(
        FileChannel.MapMode.READ_WRITE,
        offset, length, arena);
~~~

Here `arena` is `java.lang.foreign.Arena`. **The mapped segment's lifetime is controlled by the arena**: closing a closeable arena invalidates further access to the segment and unmaps the memory region.

Two currently supported API directions:

| API | Suitable JDK | Lifecycle |
| --- | --- | --- |
| `FileChannel.map(mode, offset, size)` → `MappedByteBuffer` | Java 17+ and modern releases | Mapping remains valid until the buffer is GC'd; no public `close()` on buffer |
| `FileChannel.map(mode, offset, size, arena)` → `MemorySegment` | **Java 22+** | Mapping is unmapped when the closeable arena is closed |
| `ExtendedMapMode.READ_WRITE_SYNC` | JDK with `jdk.nio.mapmode` and platform support | Specific NVM mode; **does not solve lifecycle by itself** |

Do not copy `java.lang.foreign.Arena` code into a build targeting Java 17/21 expecting it to compile: the official arena-based overload carries **`Since: 22`**. Old incubator/preview APIs are unnecessary for new applications running Java 22+.

## 3. Accurate lifecycle diagram

~~~text
Open FileChannel
    |
    +-- map(mode, offset, length) --> MappedByteBuffer
    |       |
    |       +-- Read/write mapped bytes
    |       +-- force() if data flush needed
    |       |
    |       +-- Closing FileChannel DOES NOT destroy mapping
    |       +-- Mapping persists until buffer is GC'd
    |           (not deterministically scheduled)
    |
    +-- map(mode, offset, length, arena) --> MemorySegment
            |
            +-- Read/write while arena is alive
            +-- force() if data flush needed
            +-- Closing FileChannel DOES NOT destroy mapping
            |
            +-- Close closeable Arena -> unmaps segment
            +-- Accessing segment afterward -> IllegalStateException
~~~

This diagram illustrates **resource relationships**, not that the JVM always flushes physically in arrow order. Durable data writes still depend on map mode, filesystem, device, and `force` calls.

### FileChannel layer

`FileChannel` implements `AutoCloseable`, so:

~~~java
try (FileChannel channel = FileChannel.open(
        path, StandardOpenOption.READ,
        StandardOpenOption.WRITE)) {
    // Create and use mapping.
}
~~~

This is a **code snippet** requiring `Path path`/imports. Upon leaving the block, the channel closes even if an exception occurs. This releases the **channel** resource yet **does not destroy the created memory mapping**.

### Mapped region layer

According to `FileChannel.map`, **once created, a mapping does not depend on the FileChannel used to create it**. Therefore, do not treat a `MappedByteBuffer` variable as invalid simply because the channel closed; equally, do not forget the mapping still holds OS resources.

### Durable data layer

With `READ_WRITE`, write bytes to the mapping and call `mapped.force()` (or `MemorySegment.force()`) when pushing changes to the device. Never swap in `channel.force(true)` assuming all mapping edits are guaranteed: `FileChannel.force` Javadoc only commits for changes made through corresponding channel APIs, **and may not commit modifications made via a mapped buffer**.

## 4. Java 17+: MappedByteBuffer after closing the channel

This is a **standalone runnable** program compiled/executed on JDK 24 with `--release 17`, showing the separation between channel and mapped region.

Create file **`MappedBufferLifecycleDemo.java`**:

~~~java
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import static java.nio.file.StandardOpenOption.READ;
import static java.nio.file.StandardOpenOption.WRITE;

public class MappedBufferLifecycleDemo {
    public static void main(String[] args) throws Exception {
        Path path = Files.createTempFile("mapping-17-", ".bin");
        path.toFile().deleteOnExit(); // Best-effort cleanup only on JVM exit.
        Files.write(path, new byte[8]);

        MappedByteBuffer mapped;
        FileChannel channel = FileChannel.open(path, READ, WRITE);
        try (channel) {
            mapped = channel.map(
                    FileChannel.MapMode.READ_WRITE, 0, 8);
            mapped.order(ByteOrder.BIG_ENDIAN);
            mapped.putInt(0, 0x01020304);
            mapped.force();

            System.out.println(
                    "channel-inside=" + channel.isOpen());
        }

        System.out.println(
                "channel-after-close=" + channel.isOpen());
        System.out.println(
                "mapping-after-close="
                    + String.format("%08x", mapped.getInt(0)));

        byte[] bytes = Files.readAllBytes(path);
        System.out.println("file-prefix="
                + String.format("%02x%02x%02x%02x",
                        bytes[0], bytes[1], bytes[2], bytes[3]));
        System.out.println(
                "mapping-capacity=" + mapped.capacity());
    }
}
~~~

Compile and run with Java 17+:

~~~bash
javac --release 17 -encoding UTF-8 MappedBufferLifecycleDemo.java
java MappedBufferLifecycleDemo
~~~

**Verified output on OpenJDK 24:**

~~~text
channel-inside=true
channel-after-close=false
mapping-after-close=01020304
file-prefix=01020304
mapping-capacity=8
~~~

**Explanation:**

1. `Files.write(path, new byte[8])` creates an 8-byte zeroed test file, avoiding accessing unbacked regions or depending on per-OS file-extension behavior.
2. `FileChannel.open(path, READ, WRITE)` has sufficient permissions for `MapMode.READ_WRITE`.
3. `map(...,0,8)` returns a buffer of capacity 8. `putInt(0, 0x01020304)` writes 4 bytes in `BIG_ENDIAN`.
4. `mapped.force()` requests flushing mapping changes to the file. Then `channel.close()` runs automatically via try-with-resources.
5. `channel.isOpen()` is false after the block, yet **`mapped.getInt(0)` still works** and returns `0x01020304`. This proves channel and mapping have separate lifetimes.
6. Re-reading the first four bytes of the file yields `01 02 03 04`; capacity remains 8.
7. `deleteOnExit()` is used in the lab because Java 17 lacks a public `MappedByteBuffer.close()` API to unmap deterministically. Deleting a file while a mapping lives **varies across OSes**, especially Windows; do not use this pattern to assert temp files always delete immediately.

**Resource conservation note:** the Java 17 example above illustrates the mechanism, **without providing deterministic unmap timing**. If you need to create thousands of short-lived mappings and immediately delete files within one process, `MappedByteBuffer` is not the most convenient option. From Java 22+, arena-scoped memory mapping simplifies lifetime management.

## 5. Why does MappedByteBuffer lack close()?

`MappedByteBuffer` is a direct `ByteBuffer` and does not implement `AutoCloseable`. Its mapping remains valid until the buffer is garbage collected. This means:

- **You cannot rely on `try (MappedByteBuffer mapped = ...)`**: there is no close contract.
- **Do not call `System.gc()` to "unmap immediately."** GC may not run, may be disabled, and gives no deterministic timing to release OS mappings.
- **Do not use reflection, `sun.misc.Unsafe.invokeCleaner`, or internal APIs to force unmapping** in new code. Such techniques are not Java SE contracts and pose compatibility, permission, and invalid-memory-access risks.
- **Do not cache mappings indefinitely** without resource budgets. Retaining a reference to a `MappedByteBuffer` keeps the memory-mapped region alive.
- **Slices/duplicates/views** share backing data and can keep the mapped region alive. They must never be used after an out-of-contract unmap hack forcefully frees the memory region.
- **Do not confuse a buffer object with a file descriptor.** Closing FileChannel frees the channel; the mapped region is a separate resource that can retain the backing file and virtual address space.

If exact control over when a file is unmapped is required, choose `MemorySegment + Arena` on Java 22+, or alter your read/write design when constrained to Java 17/21.

## 6. Java 22+: managing mapped regions with Arena

Since Java 22, use the `FileChannel.map(MapMode, offset, size, Arena)` overload. An Arena can be closed explicitly, **unmapping the mapping upon exiting scope**.

Common arena types:

| Arena | Explicitly closeable? | Thread access | When to use |
| --- | --- | --- | --- |
| `Arena.ofConfined()` | Yes | Owner thread only | Handling a mapping in a single thread |
| `Arena.ofShared()` | Yes | Multiple threads | Multiple workers accessing the same region, with shutdown coordination |
| `Arena.ofAuto()` | Not explicitly closeable | Multiple threads | GC-managed lifetime; unsuitable if timely unmapping is needed |
| `Arena.global()` | Non-closeable | Multiple threads | Process-wide lifetime; usually unsuitable for temporary mappings |

**Prefer `try (Arena arena = Arena.ofConfined())`** when a single thread owns the mapping's lifecycle. Exiting the try closes the arena; subsequent access to the segment becomes invalid.

If using `Arena.ofShared()`, stop or synchronize workers before closing. Active concurrent accesses may force arena closure to wait or fail per concurrency rules. Do not close from an arbitrary thread while other threads are actively reading/writing.

## 7. Complete Java 22+ program: close channel, close arena, then delete file

The code below was **compiled with `javac --release 22` and run on OpenJDK 24**, needing no preview flags. It proves:

- The mapping stays usable after the channel closes, as long as the arena remains alive.
- `segment.force()` flushes changes from the mapping.
- After closing the arena, the segment becomes inaccessible and an attempted `get` throws `IllegalStateException`.
- After closing the arena, the temp file can be cleaned up with `Files.deleteIfExists` in the tested environment.

Create file **`ArenaMappingLifecycleDemo.java`**:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import static java.nio.file.StandardOpenOption.READ;
import static java.nio.file.StandardOpenOption.WRITE;

public class ArenaMappingLifecycleDemo {
    public static void main(String[] args) throws Exception {
        Path path = Files.createTempFile("mapping-22-", ".bin");
        try {
            Files.write(path, new byte[8]);
            ValueLayout.OfInt layout =
                ValueLayout.JAVA_INT_UNALIGNED.withOrder(ByteOrder.BIG_ENDIAN);

            MemorySegment segment;
            try (Arena arena = Arena.ofConfined()) {
                try (FileChannel channel =
                        FileChannel.open(path, READ, WRITE)) {
                    segment = channel.map(
                        FileChannel.MapMode.READ_WRITE, 0, 8, arena);
                }

                // FileChannel is closed while arena remains alive.
                segment.set(layout, 0, 0x01020304);
                segment.force();
                System.out.println("segment-inside="
                    + String.format("%08x", segment.get(layout, 0)));
            }

            boolean inaccessible = false;
            try {
                segment.get(layout, 0);
            } catch (IllegalStateException expected) {
                inaccessible = true;
            }

            System.out.println(
                "segment-after-arena-close-inaccessible=" + inaccessible);

            byte[] bytes = Files.readAllBytes(path);
            System.out.println("file-prefix="
                + String.format("%02x%02x%02x%02x",
                    bytes[0], bytes[1], bytes[2], bytes[3]));
        } finally {
            Files.deleteIfExists(path);
        }
    }
}
~~~

Run command:

~~~bash
javac --release 22 -encoding UTF-8 ArenaMappingLifecycleDemo.java
java ArenaMappingLifecycleDemo
~~~

**Verified output on OpenJDK 24:**

~~~text
segment-inside=01020304
segment-after-arena-close-inaccessible=true
file-prefix=01020304
~~~

**Key points:**

- `FileChannel.map(..., arena)` is an API introduced in Java 22. Running class files targeting 22 on a Java 17 JVM is incompatible.
- `FileChannel` closes at the end of the inner try. `segment.set(...)` executes **after the channel closed** yet **before the arena closed**, so the mapping still works.
- `ValueLayout.JAVA_INT_UNALIGNED.withOrder(BIG_ENDIAN)` ensures identical 4-byte encoding regardless of the machine's native endianness.
- `segment.force()` is called **while the segment is still valid**. Never call `force()` after closing the arena.
- `Arena.ofConfined()` keeps the lifetime on the current thread; after `arena.close()`, segment access is blocked with `IllegalStateException`.
- Unlike GC-reliant buffers, an arena releases the mapping at a **deterministic point**, which is very helpful when creating/deleting temp files or cycling through many mappings.
- `Files.deleteIfExists` performs real cleanup. It can still fail due to permissions, antivirus, another process holding the file, or filesystem reasons; this example does not claim every OS deletes successfully in all cases.
- This example verifies **lifecycle**, not an NVM/DAX test. When running on non-volatile memory, operators must still choose an appropriate map mode and test the durable write path.

## 8. force(), close(), and durability are not interchangeable

These are three independent actions:

| Action | Primary effect | Do not infer |
| --- | --- | --- |
| `MappedByteBuffer.force()` | Requests writing mapped buffer changes to storage | Does not unmap the mapping; does not close FileChannel |
| `MappedByteBuffer.force(index,length)` | Forces a slice of the buffer | Does not mean the rest is flushed; may write a wider block due to OS granularity |
| `MemorySegment.force()` | Forces mapped segment changes | Does not substitute for closing Arena |
| `FileChannel.force(metaData)` | Forces changes made via channel API, depending on metadata flag | Not guaranteed to flush all edits made through mapping |
| `FileChannel.close()` | Closes channel | Does not automatically unmap buffer/segment |
| `Arena.close()` (closeable arena) | Invalidates scope, unmaps arena-bound mappings | Do not treat as a flush step replacing explicit force |
| `Files.deleteIfExists(path)` | Requests file deletion | May fail if file is still mapped or held by OS/another process |

`MappedByteBuffer.force` documentation guarantees for **files on local storage devices** that changes in the forced buffer region are written within the described scope; on **non-local devices** no identical guarantee exists. `force` can perform I/O and throw errors; applications must handle them.

**Never treat `force()` as a multi-field transaction**: if you write multiple data structures and power fails between steps, the file may hold a partially updated state. For critical NVM systems, design proper record formats, checksums, versions/sequences, commit markers, or journals, and test write ordering and recovery mechanisms.

### Exact rules for force

- With **`READ_WRITE`** mappings, `mapped.force()` or `segment.force()` is the right API for **contents changed through the mapping**.
- With `READ_ONLY` and `PRIVATE`, force typically has no effect in writing changes back to the original file.
- With `ExtendedMapMode.READ_WRITE_SYNC` on supported NVM, force can use cache-line writeback instead of traditional file-device flushing per `jdk.nio.mapmode` docs; **do not** assume every SSD filesystem offers the same guarantee.
- When changing **size or metadata** through the channel, also consider `FileChannel.force(true/false)` and filesystem durability contracts. It does not replace flushing mapped-byte edits.
- Never ignore `UncheckedIOException` from `MappedByteBuffer.force()` when the system reports an I/O error.

## 9. Virtual address space, off-heap memory, and OS resources

A file mapping is not simply a `byte[]` on the Java heap.

**Resources that can be consumed:**

1. **Virtual address space** reserved for mapped regions.
2. **OS page tables and VM mapping metadata**; large numbers of mappings can incur management overhead.
3. **Page cache / physical pages** as pages are touched or `load()` is called.
4. **Disk I/O / storage bandwidth** during page faults or `force`/flushing.
5. **File-backed objects/OS handles** per OS implementation, even after FileChannel is closed.
6. **Kernel/process limits** such as maximum mapping count, address space quotas, and open file descriptor limits for active channels.
7. **GC or Arena cleanup time** depending on lifecycle strategy.

Do not inspect only **`Runtime.maxMemory()` or `-Xmx`** and conclude there is plenty of room for all mappings. Many mappings use **off-heap/virtual memory**, affecting process RSS, page cache, and OS/container limits differently from the Java heap.

### `load()` and `isLoaded()` do not guarantee pinning all data

`MappedByteBuffer.load()` asks the OS to **attempt paging the region into RAM**, which can trigger page faults and I/O. `isLoaded()` is only a **hint** about pages likely being resident; it is not a lasting guarantee.

Mapped `MemorySegment` has corresponding `load()`/`isLoaded()` methods. Do not call `load()` habitually across tens of GBs of data: it can cause memory pressure, I/O bursts, and degrade other workloads.

**Better monitoring:** RSS, virtual memory, page faults, mapping/unmapping rate, disk I/O, p95/p99 latency, open file/channel counts, and shutdown/cleanup durations.

## 10. Size and limits of mapped regions

### 10.1. MappedByteBuffer limit: Integer.MAX_VALUE

The overload returning `MappedByteBuffer` takes `long position` and `long size`, yet the specification limits `size <= Integer.MAX_VALUE` because `ByteBuffer` uses `int` for capacity/position.

~~~java
// Illustrative snippet: do not map a buffer larger than int max.
long regionSize = 3L * 1024 * 1024 * 1024;
// channel.map(MapMode.READ_ONLY, 0, regionSize); // Invalid.
~~~

`FileChannel.map(..., Arena)` returns a `MemorySegment` sized by `long`, making this API preferable when large mapped regions are required, **within real OS/virtual-address/file/resource limits**. Do not assume every OS/machine can map an arbitrary region simply because the parameter is `long`.

### 10.2. Handling large files on Java 17

When limited to `MappedByteBuffer`, split the file into **multiple bounded mapping windows**. Example:

~~~java
static void scanFile(FileChannel channel, long fileSize)
        throws java.io.IOException {
    final long chunkSize = 256L * 1024 * 1024;
    for (long offset = 0; offset < fileSize; ) {
        long size = Math.min(chunkSize, fileSize - offset);
        MappedByteBuffer part = channel.map(
            FileChannel.MapMode.READ_ONLY, offset, size);
        // Process part and do not retain references longer than needed.
        offset += size;
    }
}
~~~

This is an **illustrative method snippet**, not real production code. When mapping `MappedByteBuffer` repeatedly, each mapping still has a GC-driven lifetime, so **merely chunking the file does not guarantee OS mappings are freed right away**. If workloads create thousands of windows, consider reusing mappings, bounding live regions, or using `MemorySegment + Arena` on JDK 22+.

Also check `offset + size` for overflow before mapping. For large files, always use `long` for file offsets and sizes; never cast total file length to `int`.

### 10.3. Offsets and backing file bounds

Preconditions to check:

- `offset >= 0`, `size >= 0`.
- Offset and size **do not overflow**.
- For read-only mappings, map only bytes actually present in the file for predictable behavior.
- For read/write mappings, is the file already long enough? File-extension rules vary across modes/OSes. Never rely on mapping past EOF hoping data initializes cleanly.
- If existing data must be preserved, **do not pass `TRUNCATE_EXISTING`** when opening the file.

For durable files, the safest logic is to **establish file format and size first**, then map a region of verified length.

## 11. Do not resize the file while a mapping is in use

A serious hazard: another process or your own code **truncates** the file while a mapping still covers the old region.

According to the Javadoc:

- Part or all of a mapping can become **inaccessible** if the backing file shrinks.
- Attempting to read/write the invalidated region can trigger **unspecified exceptions** at access time or later.
- Modifying file size/contents through other mechanisms and visibility into the mapping are OS-dependent.

**Never write tests relying on "it always throws exact IndexOutOfBoundsException"** when someone truncates a backing file. That is not a safe file-size check mechanism.

### Safer design workflow

1. Maintain clear ownership of the backing file throughout the mapping's lifetime.
2. Forbid or coordinate any truncate, replace, or delete while mapped.
3. When replacing a file is necessary, create a **new file** with valid format, apply a version/path switch mechanism, and remove the old file only after zero readers remain.
4. Across multiple processes, build an **application-level synchronization protocol**; do not rely solely on mapped memory.
5. If using file locks, understand `FileLock` mechanics and OS/filesystem limits: locks do not guarantee every actor obeys them.
6. Consider checksums/versions to detect in-flight updates or corruption.

### Concurrent modification warning

Mapped bytes can change as another thread/process writes to the same backing file. When changes become visible and how two processes observe mapped memory for the same file is partially **OS-dependent/unspecified**.

If multiple threads write to the same region, control data races, write ordering, atomicity rules, and visibility per real contracts. Sharing a mapping **does not mean every write is atomic or transactional**.

## 12. Closing, renaming, deleting: especially on Windows

In Java 17:

~~~java
MappedByteBuffer mapped;
try (FileChannel channel = FileChannel.open(
        path, StandardOpenOption.READ)) {
    mapped = channel.map(
        FileChannel.MapMode.READ_ONLY, 0, channel.size());
}
// channel is closed; mapped may still be alive.
~~~

This is a **code snippet**. If the program immediately attempts:

~~~java
Files.delete(path);
~~~

the result **depends on OS/filesystem conditions and mapping state**. On Windows, a live mapping commonly causes deleting/renaming/replacing the file to fail. On other OSes, unlinking the file may succeed while the old mapping continues referencing the old backing contents.

Therefore:

- Do not promise file deletion succeeds immediately when `channel.close()` returns.
- Do not rely on `path.toFile().deleteOnExit()` for primary data lifecycle management; it is only best-effort cleanup at JVM exit.
- Do not call `System.gc()` inside production file-cleanup logic.
- On Java 22+, use a **closeable `Arena`** before deleting/renaming if controlled unmap timing is needed.
- Manage **views/slices/consumer threads** so no one still accesses the mapping when the arena is about to close.

**Never truncate/delete a file with real data just to "see if it unmaps."** Examples in this lesson all use self-created temp files.

## 13. Concurrency strategies: Arena, channels, and multi-threading

### MappedByteBuffer

`FileChannel` has its own concurrency rules (some operations are serialized). However, **ByteBuffer's `position/limit/mark` indices are mutable state** and must not be mutated carelessly from multiple threads. If multiple threads share backing bytes:

- Use separate views to avoid cursor collisions, such as `duplicate()`, `slice()`, or absolute `get(index)/put(index,value)`.
- Still synchronize **shared data** during reads/writes, because separate views do not make underlying data thread-safe.
- Do not cache duplicates indefinitely if the mapping owner needs to unmap/delete the file.

### MemorySegment + Arena

With `Arena.ofConfined()`:

- The segment is validly accessible only from the **owner thread**.
- Using it from another thread can throw `WrongThreadException`.
- Lifetime is managed exclusively by the owner; ideal for single-thread processing without shutdown races.

With `Arena.ofShared()`:

- Allows multiple threads to access the segment.
- Requires an **ownership protocol**: stop accepting new requests, wait for workers to finish accessing the region, then close the arena.
- Never close while another worker is actively reading/writing; concurrency coordination is the application's responsibility.

Do not switch to `Arena.global()` merely to dodge `WrongThreadException`. Global arenas have non-closeable lifetimes, keeping mapped resources alive for the rest of the process — unsuitable when bounding mapping counts or deleting temp files.

## 14. Designing a Resource Owner for real applications

When a mapped region serves multiple functions, create **a single lifetime-managing class**, rather than letting every function open channels and create mappings and forget them.

Conceptual flow:

~~~text
open file / check size
    -> create Arena + map
        -> hand out range views
            -> synchronized read/write
            -> force when durability needed
        -> block new accesses
        -> wait for in-flight operations to finish
    -> Arena.close() to unmap
    -> FileChannel.close() if not already closed
    -> delete/rename/rotate file if needed and permitted
~~~

Note: the order of closing FileChannel and Arena need not match the diagram strictly; **mapping is independent of channel**. Core rules:

1. Never allow consumers to access the segment **after the arena closes**.
2. Never truncate the backing file while a mapping is in use.
3. If durability is needed, flush **before** the mapping is released.
4. Close all `FileChannel`s using try-with-resources.
5. Limit total live mappings and enforce shutdown conditions.

### Defining a budget policy

A service can set budgets (numbers must be based on real workloads; Java has no universal threshold):

- Total size of **virtual mapped regions**.
- Concurrent mappings/arenas count.
- Open file channels/handles count.
- Concurrent operations accessing mappings.
- Page cache / physical memory usage and I/O budget.
- Cleanup or shutdown wait timeouts.
- Backing files retained for old snapshots/versions.

If a budget is exceeded, **reject or wait before creating new mappings per policy**, rather than calling `map` endlessly until the JVM or OS reports resource exhaustion.

## 15. Testing lifecycle and resilience

### 15.1. Useful unit tests

1. Open an 8-byte temp file, map READ_WRITE, and write a fixed value.
2. Close FileChannel and verify the mapping remains validly accessible **when using MappedByteBuffer**.
3. Call `force()`, read bytes back, and compare values.
4. On Java 22+, close `Arena` and verify accessing `MemorySegment` throws `IllegalStateException`.
5. Test closing channel or arena after business-logic exceptions to prove `try-with-resources` cleans up.
6. Verify temp file deletion succeeds after arena unmaps the mapping on target OSes.
7. Verify the app rejects mapping when `offset/size` are invalid or exceed budget.
8. Inspect I/O error logging: `force` can fail; never treat a failed call as a successful commit.

### 15.2. Performance and resource tests

Measure with representative data volumes and thread counts:

| Metric | What to detect |
| --- | --- |
| Virtual memory / mapped regions count | Many long-lived mappings exhausting address space or OS limits |
| RSS / page faults / page cache | Working set too large, random access causing pressure |
| File descriptors / handles | Leaks of FileChannel or other resource handles |
| Throughput, p95/p99 latency | `load()` or `force()` causing I/O bursts |
| Shutdown / rotation time | Whether workers are awaited and unmapped in order |
| Delete/rename errors on Windows | Unreleased mappings or locked files |
| GC frequency and mapping cleanup latency | Java 17 design relying too heavily on GC? |

Do not measure mmap overhead solely via heap usage. And **never claim map is always faster than read/write**: `FileChannel.map` Javadoc notes mapping is usually worthwhile only for relatively large files, whereas mapping many tiny regions can cost more than standard I/O.

### 15.3. Controlled failure testing

Do not corrupt production backing files or real NVM to test failures. Use temp files and isolated test procedures. Scenarios operating on truncated files may produce **unspecified exceptions** per documentation; avoid making tests assert a single hard-coded exception type there.

## 16. Troubleshooting: isolating which resource has a problem

| Symptom | Possible cause | How to investigate |
| --- | --- | --- |
| `channel.close()` ran yet file still cannot be deleted | Mapping still alive; another process holds file; OS/file permissions | Check mapping lifetime, file handles, OS, and Java version |
| `MappedByteBuffer` still readable after channel.close | Matches specification, not a channel leak | Manage mapped region separately |
| Reading segment after arena.close throws `IllegalStateException` | Region's lifetime expired | Prevent segment escaping scope or design clear owner API |
| Accessing segment from another thread throws `WrongThreadException` | Confined arena used on wrong thread | Use owner thread or shared arena with safe lifecycle |
| `map` throws `UnsupportedOperationException` with `READ_WRITE_SYNC` | OS/filesystem/NVM lacks synchronous mapping support | Check NVM/DAX support; do not silently fall back |
| `IllegalArgumentException` when mapping overly large buffer | Size > `Integer.MAX_VALUE` or invalid offset/size | Split into windows or use MemorySegment 22+ |
| `force()` fails | Write error, permissions, storage, or filesystem error | Handle error; do not consider data durable |
| Process has free heap yet map fails | Exhausted virtual space, kernel mapping limit, or OS resource | Inspect VM mappings, RSS, OS limits, not just `-Xmx` |
| App slows down after `load()` | Page faults, disk I/O, RAM pressure | Use load purposefully; profile under real workload |
| Mapping inaccessible after truncate | Backing file resized | Prevent file modifications while mapping is active |
| File has new data yet another reader does not see it | OS caching/concurrency/flush semantics | Verify sync and snapshot protocol; do not assume force solves all visibility |
| Cannot map NVM file on Linux | Wrong mount, missing DAX/MAP_SYNC, permissions, or module config | Verify NVM-capable FS and ExtendedMapMode support |

## 17. Common design errors

| Misconception | Correct understanding |
| --- | --- |
| "`FileChannel.close()` unmaps all created regions." | Mapping is independent of channel once created. |
| "`MappedByteBuffer` has `close()` like FileChannel." | No public close; lifetime depends on GC. |
| "`MappedByteBuffer` becomes unusable once channel closes." | It can remain valid and read/write normally. |
| "Simply calling `System.gc()` frees the mapping right away." | No timing guarantee for GC/unmapping. |
| "Using `Unsafe`/internal cleaners is standard." | Discouraged; not a Java SE API. |
| "`Arena.close()` equals `flush()` to NVM." | Arena controls lifetime; force controls flushing. |
| "`force(channel)` always flushes all mapped writes." | `FileChannel.force` does not guarantee all edits via mapped buffer. |
| "NVM `READ_WRITE_SYNC` works on every machine." | Requires matching filesystem/OS/device; may be unsupported. |
| "One ByteBuffer maps tens of GB." | `MappedByteBuffer` size is limited by `int`. |
| "`MemorySegment` long size has no resource limits." | Still bounded by OS/virtual space, files, and physical resources. |
| "Having plenty of heap means mmap cannot OOM." | Mmap uses virtual memory, page cache, and OS limits. |
| "Altering a file while mapped is safe." | Truncate/replace can invalidate mappings or expose OS-dependent data. |
| "`force()` means multiple fields write atomically." | Force does not replace transactions, formats, and recovery protocols. |
| "`load()` keeps the entire mapping in RAM forever." | Only a best-effort hint; OS can still page out. |
| "`MappedByteBuffer` should be abandoned as legacy." | It remains a standard supported API; pick Arena when deterministic lifetime is needed and Java 22+ is available. |

## 18. Pre-production checklist for file mapping

1. **Target JDK:** does the app run only on Java 17/21 or allow Java 22+ with Arena?
2. **Goal:** regular file mapping or NVM/DAX with `READ_WRITE_SYNC`? Verified platform support?
3. **Ownership:** who owns FileChannel, mapping, Arena, and backing file?
4. **Lifecycle:** is FileChannel closed via try-with-resources? When is the mapping released?
5. **Durability:** for read/write mappings, was `force()` called before unmapping/completing commit?
6. **Size:** valid offset/length, no overflow, not exceeding `Integer.MAX_VALUE` for MappedByteBuffer?
7. **Backing file:** file size checked or prepared? Could anyone truncate/replace while mapping lives?
8. **Concurrency:** do shared segments and threads have shutdown/synchronization rules?
9. **OS:** does Windows require releasing mappings before deleting/renaming files?
10. **Resource limits:** are there budgets for virtual mappings, page cache, file handles, and I/O?
11. **Performance:** benchmarked map against read/write on real workload across sizes and concurrency?
12. **Recovery:** if power loss occurs mid-write, are data format and recovery safe?
13. **Observability:** are there metrics for mapping count, mapped bytes, page faults, force latency, and cleanup failures?
14. **Security:** do backing files with sensitive data have proper access permissions, encryption, and retention?

## 19. Hands-on exercises with answers

### Exercise 1 — Channel closed, mapping still valid?

~~~java
MappedByteBuffer mapped;
try (FileChannel channel =
        FileChannel.open(path, StandardOpenOption.READ)) {
    mapped = channel.map(FileChannel.MapMode.READ_ONLY, 0, 16);
}
// Can mapped.get(0) be read?
~~~

**Answer:** Per specification, the mapping can remain valid **after the channel closes**, provided the backing file/mapped region has not been modified in a way that invalidates it. Do not treat `channel.close` as unmap. The snippet is only valid if the file has at least 16 bytes and read permission.

### Exercise 2 — Cleaning up mappings immediately on Java 17

A Java 17 service creates several thousand `MappedByteBuffer`s and calls `System.gc()` after each file to delete it.

**Answer:** Avoid this. GC does not guarantee immediate unmapping and can cause large pauses. Limit concurrent mappings, reuse mappings, or choose a different read/write design if Java 22+ cannot be used. On Java 22+, consider `FileChannel.map(..., Arena)`.

### Exercise 3 — Closing Arena and accessing segment

~~~java
MemorySegment segment;
try (Arena arena = Arena.ofConfined()) {
    segment = channel.map(FileChannel.MapMode.READ_ONLY, 0, 8, arena);
}
segment.get(ValueLayout.JAVA_BYTE, 0);
~~~

**Answer:** Accessing after close throws `IllegalStateException`. Keep all operations within the arena's lifetime. This is Java **22+** code, not syntax runnable on Java 17.

### Exercise 4 — Writing mapped bytes and durability

You call `channel.force(true)` after modifying contents via `mapped.putInt(...)` without calling `mapped.force()`. Have mapped contents been guaranteed flushed?

**Answer:** Not under `FileChannel.force()`'s contract. Use `mapped.force()` or `MemorySegment.force()` for mapping changes; if metadata is needed, consider separate channel forcing and filesystem contracts.

### Exercise 5 — File larger than 2 GiB

For a 5 GiB file, a program tries `channel.map(READ_ONLY,0,5L*1024*1024*1024)` into a `MappedByteBuffer`.

**Answer:** Size exceeds `Integer.MAX_VALUE`, invalid for the buffer-returning overload. Split into smaller-sized regions or use the mapped `MemorySegment` overload on Java 22+ while managing Arena/OS resources.

### Exercise 6 — Unsupported NVM mode

A program calls `map(ExtendedMapMode.READ_WRITE_SYNC,...)` on a filesystem lacking MAP_SYNC support and hits `UnsupportedOperationException`.

**Answer:** That is an expected scenario to anticipate; inspect platform and NVM/DAX support. Only fall back to `READ_WRITE` if the durability contract and architecture allow it; never silently switch modes in applications requiring NVM data consistency.

### Exercise 7 — Truncating file while a worker reads mapping

One thread holds a 1 MiB mapping while another thread calls `channel.truncate(4096)` on that file.

**Answer:** The operation can make part of the mapping inaccessible. Never rely on a specific exception for control flow. Coordinate ownership and prevent truncation/replacement while consumers remain.

### Exercise 8 — Running both verification programs

Run `MappedBufferLifecycleDemo.java` with JDK 17+ and `ArenaMappingLifecycleDemo.java` with JDK 22+. Observe two differences:

- First program: `channel-after-close=false` yet `mapping-after-close=01020304`.
- Second program: `segment-after-arena-close-inaccessible=true` and the file is cleaned up after arena closure.

Explain why this difference matters when an application needs to rotate snapshots or delete files on Windows.

## 20. Still-applicable official documentation

- [Oracle JDK 25 — FileChannel](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/FileChannel.html): `map` returning `MappedByteBuffer`, `map` returning `MemorySegment`, channel independence, size limits, and `force` semantics.
- [Oracle JDK 25 — MappedByteBuffer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/MappedByteBuffer.html): GC-dependent lifecycle, `force`, `load`/`isLoaded`, impact of backing-file truncation.
- [Oracle JDK 26 — FileChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/FileChannel.html): overloads and contracts that continue to be supported.
- [Oracle JDK 25 — ExtendedMapMode](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.nio.mapmode/jdk/nio/mapmode/ExtendedMapMode.html): `READ_ONLY_SYNC`, `READ_WRITE_SYNC`, and platform requirements supporting NVM.
- [Oracle JDK 26 — Arena](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/Arena.html): confined/shared/auto/global, lifetime, and cross-thread accessibility.
- [Oracle JDK 25 — Backing a Memory Segment with a File](https://docs.oracle.com/en/java/javase/25/core/backing-memory-segment-memory-region-inside-file.html): mapping via `FileChannel.map(..., Arena)` and standard examples.
- [OpenJDK JEP 352 — Non-Volatile Mapped Byte Buffers](https://openjdk.org/jeps/352): rationale for supporting synchronous mapping on NVM since JDK 14.
- [OpenJDK JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454): foundation of the official MemorySegment/Arena API since Java 22.
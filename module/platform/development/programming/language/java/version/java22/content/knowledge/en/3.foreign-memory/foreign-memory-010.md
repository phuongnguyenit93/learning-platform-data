# Memory-Mapping Files with FileChannel and Arena

## Objectives

When processing a large file, a program can read data in chunks using `FileChannel`, or map a region of the file into memory and access that region like a `MemorySegment`. The latter approach is called a *memory-mapped file*.

Starting in JDK 22, `FileChannel` provides a `map` overload that accepts an `Arena` and returns a `MemorySegment`. This integrates file mapping with the Foreign Function & Memory API (FFM), which became official in Java 22 via JEP 454. This API remains available in modern JDKs; examples in this article use stable syntax from JDK 22 onward, without needing preview flags.

By combining `FileChannel`, `MemorySegment`, and `Arena`, we can:

- Map a file region into a native memory region for reading or writing.
- Access data by offset and data type using `ValueLayout`.
- Work with mapped region sizes represented as `long`.
- Explicitly control when the mapped region is released via the `Arena` lifetime.

## What Is Memory Mapping?

Memory mapping allows the operating system to map a region of a file into the process's address space. The program reads and writes that region through memory; the operating system manages paging data in and synchronizing it with the file according to the platform's mechanisms.

```text
File on storage device
        |
        | FileChannel.map(mode, offset, size, arena)
        v
Mapped memory region
        |
        v
MemorySegment
        |
        | get / set / getAtIndex / setAtIndex
        v
Values read or written according to ValueLayout
        |
        | MemorySegment.force() when durable write is requested
        v
File on storage device
```

`MemorySegment` is not a Java heap copy of the entire file. It represents a contiguous memory region backed by the contents of the mapped file region. Thus, the program can access data by offset without manually reading the entire data range into a `byte[]`.

Memory mapping is typically useful for large files or structured data accessed repeatedly. Mapping carries setup overhead and depends on the operating system; for small data, conventional reading/writing via `Files` or `FileChannel` can be simpler and more efficient.

## Current API in Java

The key types reside in two packages:

| Type | Package | Role |
|---|---|---|
| `FileChannel` | `java.nio.channels` | Opens a file and creates a mapping for a region of the file. |
| `FileChannel.MapMode` | `java.nio.channels` | Chooses the mapping mode: read-only, read/write, or copy-on-write. |
| `MemorySegment` | `java.lang.foreign` | Represents the mapped memory region and provides bounds-checked access operations. |
| `Arena` | `java.lang.foreign` | Manages the segment's lifetime and thread-access rules. |
| `ValueLayout` | `java.lang.foreign` | Describes the type, size, alignment, and byte order of values read/written. |
| `MemoryLayout` | `java.lang.foreign` | Describes composite data structures such as structs or sequences. |

Key method to remember:

```java
MemorySegment FileChannel.map(
        FileChannel.MapMode mode,
        long offset,
        long size,
        Arena arena) throws IOException;
```

- `mode`: how the file is mapped.
- `offset`: starting position in the file, in bytes.
- `size`: number of bytes to map.
- `arena`: manages the lifetime of the returned `MemorySegment`.

This overload was introduced in JDK 22. Both `offset` and `size` are `long`; hence the API is not subject to the `Integer.MAX_VALUE` limit of a `ByteBuffer`. Actual usable sizes still depend on the operating system, filesystem, and machine resources.

## Choosing a Mapping Mode

`FileChannel.MapMode` determines what the program can do with the data region:

| Mode | Access permissions | Effect on file |
|---|---|---|
| `READ_ONLY` | Read-only. The returned segment is read-only; write operations fail. | No changes are written through this mapping. |
| `READ_WRITE` | Read and write. | Changes are propagated to the file per OS mechanisms; call `MemorySegment.force()` to request flushing changes to storage. |
| `PRIVATE` | Read and write on a private mapped region. | Changes behave as copy-on-write and are not written back to the original file. |

The permissions used to open `FileChannel` must be compatible with the mapping mode:

- `READ_ONLY` requires the channel to be opened with `StandardOpenOption.READ`.
- `READ_WRITE` and `PRIVATE` require the channel to be opened with both `READ` and `WRITE`.

Example opening a read-only channel:

```java
FileChannel channel = FileChannel.open(path, StandardOpenOption.READ);
```

Example opening a channel for reading and writing:

```java
FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.READ,
        StandardOpenOption.WRITE);
```

## Arena Manages the Lifetime of the Mapped Region

`Arena` determines when the segment remains valid and which threads can access it. Closing an explicitly closeable arena invalidates all segments attached to it and releases the corresponding native memory. Because `FileChannel.map(..., arena)` binds the mapped segment's lifetime to the arena, keep the arena open for the entire time the segment is needed.

Common arena types:

| Type | Created with | Lifetime and thread scope |
|---|---|---|
| Confined | `Arena.ofConfined()` | Explicitly closeable; only the thread that created the arena can access and close it. |
| Shared | `Arena.ofShared()` | Explicitly closeable; multiple threads can access the segment. |
| Automatic | `Arena.ofAuto()` | Automatically reclaimed when the arena and related segments become unreachable; cannot be explicitly closed. |
| Global | `Arena.global()` | No closing point; segment persists for the entire process lifetime. |

For a mapping operation occurring on a single thread, `Arena.ofConfined()` combined with `try-with-resources` is usually the clearest option:

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment mapped = channel.map(
            FileChannel.MapMode.READ_ONLY,
            0L,
            channel.size(),
            arena);

    // Access mapped only while the arena is open.
}
// mapped can no longer be accessed after the arena closes.
```

If the segment must be accessed from multiple threads, use `Arena.ofShared()` and design appropriate data synchronization. A shared arena permits multi-threaded access; that alone does not make concurrent reads/writes to the same location safe or atomic.

Avoid using `Arena.global()` for a mapping that only needs to live for a short time: the global arena cannot be closed, so there is no explicit release point. `Arena.ofAuto()` is also unsuitable when the application needs precise control over when unmapping happens.

## Accessing Data with MemorySegment and ValueLayout

A segment has a size measured in bytes. `get` and `set` operations accept a `ValueLayout` along with a byte offset:

```java
int value = segment.get(ValueLayout.JAVA_INT, 0L);
segment.set(ValueLayout.JAVA_INT, 0L, 42);
```

If the data is a sequence of elements of the same type, you can use `getAtIndex` and `setAtIndex`. The index parameter is a logical index; the API automatically multiplies the index by the layout's size:

```java
segment.setAtIndex(ValueLayout.JAVA_INT, 2L, 99);
int value = segment.getAtIndex(ValueLayout.JAVA_INT, 2L);
```

`ValueLayout.JAVA_INT` uses the native byte order of the machine running the program. When a file format requires a consistent byte order across multiple platforms, specify it explicitly:

```java
ValueLayout.OfInt INT_BIG_ENDIAN =
        ValueLayout.JAVA_INT.withOrder(ByteOrder.BIG_ENDIAN);
```

Then both read and write operations must use the `INT_BIG_ENDIAN` layout so bytes are interpreted identically on machines with different byte orders.

Access operations check segment bounds, arena lifetime, thread rules, and layout alignment. Accessing beyond `byteSize()` may throw `IndexOutOfBoundsException`; accessing after the arena closes throws `IllegalStateException`; accessing a confined segment from another thread may throw `WrongThreadException`.

## Complete Example: Writing and Reading a Sequence of Integers

This example creates `numbers.bin`, maps the file to write four integers, requests flushing changes to storage, and then reopens the file in read-only mode.

```java
import java.io.IOException;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class FileMappingExample {
    private static final ValueLayout.OfInt INT_BE =
            ValueLayout.JAVA_INT.withOrder(ByteOrder.BIG_ENDIAN);

    private static final int[] VALUES = {10, 20, 30, 40};

    public static void main(String[] args) throws IOException {
        Path path = Path.of("numbers.bin");

        writeNumbers(path);
        readNumbers(path);
    }

    private static void writeNumbers(Path path) throws IOException {
        long byteSize = (long) VALUES.length * INT_BE.byteSize();

        try (FileChannel channel = FileChannel.open(
                     path,
                     StandardOpenOption.CREATE,
                     StandardOpenOption.TRUNCATE_EXISTING,
                     StandardOpenOption.READ,
                     StandardOpenOption.WRITE);
             Arena arena = Arena.ofConfined()) {

            // Ensure the file has enough bytes before mapping the data region.
            channel.position(byteSize - 1);
            ByteBuffer lastByte = ByteBuffer.wrap(new byte[] {0});
            while (lastByte.hasRemaining()) {
                channel.write(lastByte);
            }

            MemorySegment mapped = channel.map(
                    FileChannel.MapMode.READ_WRITE,
                    0L,
                    byteSize,
                    arena);

            for (int i = 0; i < VALUES.length; i++) {
                mapped.setAtIndex(INT_BE, i, VALUES[i]);
            }

            // Request writing the mapped segment's changes to storage.
            mapped.force();
        }
    }

    private static void readNumbers(Path path) throws IOException {
        try (FileChannel channel = FileChannel.open(
                     path,
                     StandardOpenOption.READ);
             Arena arena = Arena.ofConfined()) {

            long byteSize = channel.size();
            if (byteSize % INT_BE.byteSize() != 0) {
                throw new IOException("File size is not a multiple of 4 bytes");
            }

            MemorySegment mapped = channel.map(
                    FileChannel.MapMode.READ_ONLY,
                    0L,
                    byteSize,
                    arena);

            long count = mapped.byteSize() / INT_BE.byteSize();
            for (long i = 0; i < count; i++) {
                System.out.println(mapped.getAtIndex(INT_BE, i));
            }
        }
    }
}
```

Run with JDK 22 or later:

```shell
javac FileMappingExample.java
java FileMappingExample
```

Output:

```text
10
20
30
40
```

Points to note in the example:

1. `FileChannel.open` opens the file with both read and write permissions because `READ_WRITE` mode requires both.
2. Writing the final byte expands the file to the exact required size. Do not assume data in a newly mapped file region is initialized to a specific value.
3. `map` accepts offset `0L`, byte size, and arena; the channel's current position does not determine the mapping offset.
4. `setAtIndex` writes integers using the chosen Big-Endian layout.
5. `force()` requests flushing the mapped segment's changes to the storage device. The arena closes after the write operation finishes.
6. When reading back, the channel only needs `READ` permission; the mapped segment is created in `READ_ONLY` mode.

## Mapping Part of a File and Slicing Segments

You do not have to map the entire file. The `offset` and `size` parameters specify the region to work with:

```java
long offset = 4096L;
long length = 8192L;

MemorySegment region = channel.map(
        FileChannel.MapMode.READ_ONLY,
        offset,
        length,
        arena);
```

`region` represents the bytes from `offset` to the end of the `length`-byte region. Both offset and size are in bytes. Ensure the requested region is valid for the file and operating system; checking `channel.size()` before mapping is a good way to catch ranges exceeding the current file size.

You can create a sub-segment using `asSlice` to restrict the range a piece of code is allowed to access:

```java
MemorySegment header = region.asSlice(0L, 64L);
MemorySegment payload = region.asSlice(64L);
```

Sub-segments share memory and lifetime with the original segment, while having smaller spatial bounds. Therefore, an operation exceeding `payload`'s bounds is still caught even when the original memory region is larger.

## Synchronizing Changes and Durability

A `READ_WRITE` mapped segment lets you write directly into the mapped memory. Changes are propagated to the file via operating system mechanisms; when changes become visible to other processes depends on the platform and filesystem.

`MemorySegment.force()` requests writing changes of a mapped segment to the storage device. For a file descriptor residing on a local storage device, when the method returns, changes made since segment creation or the most recent `force()` call are guaranteed to have been written to the device. For non-local devices, no such guarantee exists. `force()` has no effect on `READ_ONLY` or `PRIVATE` mappings.

Do not treat `force()` as a database transaction or a synchronization mechanism among multiple writers. If multiple threads or processes read and write a file concurrently, the application still needs coordination protocols, partitioned write ranges, and appropriate locking mechanisms. `FileLock` can assist coordination between processes in some scenarios, but it does not replace thread synchronization within the same JVM.

## Operational Limits and Considerations

- **Do not resize the file while a mapping is in use.** If the backing file is truncated, part or all of the mapped segment may become inaccessible; exact behavior and exceptions depend on the operating system.
- **Keep the arena open for the exact required duration.** Closing the arena invalidates the segment; do not return a segment outside the arena's ownership scope if the recipient might access it after the arena closes.
- **Choose the right arena type.** Confined fits single-thread access; shared is used when multiple threads genuinely need to access the segment. Shared does not automatically provide data synchronization.
- **Open the channel with the right permissions.** `READ_WRITE` and `PRIVATE` mappings require a channel opened for both reading and writing; `READ_ONLY` requires read permission.
- **Handle byte order and alignment.** File formats exchanged across multiple systems should specify byte order clearly. Access offsets must also be compatible with layout alignment.
- **Do not assume mapping is always faster.** For small files or simple sequential operations, `FileChannel.read/write` or `Files` may be more appropriate.
- **Do not treat a mapping as an independent copy.** Modifications to the file by another program can affect the mapped segment's contents. Avoid letting external actors truncate or alter file structure during access.
- **Control OS resources.** Mapping many regions or keeping arenas alive too long can increase pressure on virtual address space, memory, and file resources.

## When Should You Use FileChannel and Arena?

Use `FileChannel.map(..., arena)` when an application needs to access a large file region as memory, manipulate binary structures directly, or control the mapping lifetime explicitly.

For small files, single sequential reads, or data that needs to be converted into regular Java objects, `Files` and `FileChannel.read/write` APIs are usually easier to understand. Memory mapping shines when the data access pattern fits the mapping model; performance should be measured on actual workloads and filesystems.

## References

- [JEP 454 — Foreign Function & Memory API (JDK 22)](https://openjdk.org/jeps/454)
- [Java SE 27 API — `FileChannel.map(MapMode, long, long, Arena)`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/channels/FileChannel.html)
- [Java SE 27 API — `MemorySegment`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html)
- [Java SE 27 API — `Arena`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html)
- [Java SE 27 API — `ValueLayout`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/ValueLayout.html)
- [Oracle Java 27 Core Libraries Guide — Backing a Memory Segment with a Memory Region Inside a File](https://docs.oracle.com/en/java/javase/27/core/backing-memory-segment-memory-region-inside-file.html)

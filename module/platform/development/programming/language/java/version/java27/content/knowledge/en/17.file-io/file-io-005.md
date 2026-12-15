# Channels, ByteBuffer, and Positional File Access

When working with files in Java 27, an application does not always read an entire file and rewrite it from scratch. Systems storing binary records, indexes, large datasets, or structures with *headers* often need to read and modify **a byte region at a specific offset**. Java NIO provides `FileChannel` and `ByteBuffer` for this purpose.

This lesson belongs to the **File and I/O** chapter of the **JAVA_VERSION_JAVA27 — Java 27 and Related Topics** module. It focuses on official, supported APIs in Java SE 27, avoiding obsolete I/O techniques. You will learn how to manage buffer state, distinguish sequential access from *positional I/O*, read and write complete byte counts, and handle resources and data durability deliberately.

## 1. From `Path` to `FileChannel` and `ByteBuffer`

Three components hold three distinct responsibilities:

- **`Path`** in `java.nio.file`, describing the file's location in the file system.
- **`FileChannel`** in `java.nio.channels`, connecting to the file to read, write, change position, check size, lock regions, map regions, or transfer data.
- **`ByteBuffer`** in `java.nio`, holding bytes used as the source of a write or the destination of a read. A buffer maintains its **own** `position` and `limit` indices.

```mermaid
flowchart LR
    A["Path: file location"] --> B["FileChannel: I/O connection"]
    B <-->|"read / write"| C["ByteBuffer: byte region"]
    B <-->|"byte offset"| D["File on disk"]
```

Typical reading flow: `FileChannel.read(buffer)` transfers data **from the file into the buffer**, then the program retrieves bytes from the buffer via `get()`. When writing: the program places bytes into the buffer via `put()`, switches the buffer to read mode via `flip()`, and calls `FileChannel.write(buffer)`.

If you only need to handle small text files, `Files.readString(path)` and `Files.writeString(path, text)` are usually simpler and easier to maintain. Choose `FileChannel` when you genuinely require **offsets, binary records, data transfers, large volumes, or fine-grained I/O control**.

## 2. Opening and Closing `FileChannel` Properly

Create a channel via `FileChannel.open(Path, OpenOption...)`, explicitly specifying read/write access and creation or truncation policies:

```java
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path path = Path.of("data.bin");

try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.READ,
        StandardOpenOption.WRITE,
        StandardOpenOption.CREATE)) {

    System.out.println("Size: " + channel.size());
    System.out.println("Position: " + channel.position());
}
```

`try-with-resources` closes the channel automatically whether the block finishes normally or throws an exception. I/O operations can throw `IOException`; the enclosing method must declare `throws IOException` or handle exceptions appropriately for its context.

| Option | Meaning | Points to note |
|---|---|---|
| `READ` | Open for reading | Does not allow writing without the corresponding option |
| `WRITE` | Open for writing | Does not implicitly allow reading |
| `CREATE` | Create the file if it does not exist | Does not erase existing file data |
| `CREATE_NEW` | Create only if no file exists | Fails if the file already exists; useful to prevent accidental overwrites |
| `TRUNCATE_EXISTING` | Truncate an existing file to 0 bytes when opened for writing | **Loses old content**; do not use when modifying a region in place |
| `APPEND` | Append writes at the end of the file | Unsuitable for arbitrary offset updates |
| `SYNC` / `DSYNC` | Request synchronization of content and/or metadata per the API contract | May increase I/O overhead |

When no options are passed to `FileChannel.open(path)`, the default behavior opens an existing file for reading. In maintainable code, specify `READ` or `WRITE` explicitly according to intent.

**Note:** the effect of `write(buffer, position)` in `APPEND` mode is *unspecified* per the `FileChannel` specification. Do not combine append mode with positional record updates.

## 3. ByteBuffer Has `capacity`, `position`, and `limit`

A `ByteBuffer` is more than a `byte[]`. It has three fundamental indices:

| Property | Meaning |
|---|---|
| `capacity` | Fixed storage capacity, in bytes |
| `position` | Index of the next byte to be read or written by a *relative* operation |
| `limit` | Upper bound; relative operations cannot read or write at or beyond this index |
| `remaining()` | `limit - position`: number of remaining bytes in the active region |
| `hasRemaining()` | Whether unprocessed bytes exist between position and limit |
| `mark` | Optional saved position for `reset()`; not part of the file's data |

Invariant always maintained: `0 <= position <= limit <= capacity`.

```java
import java.nio.ByteBuffer;

ByteBuffer buffer = ByteBuffer.allocate(8);

System.out.println(buffer.capacity());  // 8
System.out.println(buffer.position());  // 0
System.out.println(buffer.limit());     // 8

buffer.put((byte) 10);
buffer.put((byte) 20);

System.out.println(buffer.position());  // 2
System.out.println(buffer.remaining()); // 6
```

After two `put` calls, populated data sits at indices 0 and 1, while `position` is now 2. Calling `get()` immediately would read the byte at index 2 rather than **automatically returning to the first byte**.

### 3.1. `flip()`, `clear()`, and `rewind()`

```java
ByteBuffer data = ByteBuffer.allocate(8);
data.put((byte) 10);
data.put((byte) 20);

data.flip(); // position = 0, limit = 2.

System.out.println(data.get()); // 10
System.out.println(data.get()); // 20

data.rewind(); // position = 0, keeps limit = 2.
System.out.println(data.get()); // 10

data.clear();  // position = 0, limit = capacity = 8.
```

**Meaning of these operations:**

- `flip()`: switches from **filling data into** the buffer to **reading existing data**. It sets `limit` to the previous `position`, then sets `position = 0`.
- `clear()`: prepares the buffer to **receive new data**, setting `position = 0` and `limit = capacity`.
- `rewind()`: sets `position = 0` while keeping `limit`, useful when re-reading the same content.
- None of the three reads or writes the file itself; they only change the buffer's **index state**.
- `clear()` **does not erase physical bytes** in memory. Never use it as a security measure to wipe sensitive bytes.

### 3.2. `compact()` Preserves Unconsumed Bytes

`compact()` is especially useful when a processing or write step did not consume all bytes in the buffer. It copies bytes from the current `position` up to `limit` to the start of the buffer, sets `position` to the number of preserved bytes, and sets `limit = capacity`.

```java
ByteBuffer buffer = ByteBuffer.allocate(6);
buffer.put(new byte[] {1, 2, 3, 4});
buffer.flip();                  // position=0, limit=4.

buffer.get();                   // Read 1.
buffer.get();                   // Read 2; position=2.
buffer.compact();               // Keep [3, 4] at start, position=2, limit=6.

buffer.put((byte) 5);
buffer.flip();                  // Prepare to read [3, 4, 5].

while (buffer.hasRemaining()) {
    System.out.println(buffer.get());
}
// Prints 3, 4, 5 in order.
```

Do not call `clear()` if unconsumed bytes are still needed; doing so resets pointers and allows overwriting unprocessed data.

### 3.3. Relative vs. Absolute `get`/`put`

`get()`/`put(value)` **advance the buffer position**. By contrast, `get(index)`/`put(index, value)` access an absolute index within the **buffer** without modifying `position`.

```java
ByteBuffer flags = ByteBuffer.allocate(4);
flags.put(0, (byte) 7);       // Absolute put; position stays 0.

System.out.println(flags.get(0));  // 7; position stays 0.
System.out.println(flags.position()); // 0
```

**Distinction:** `buffer.get(index)` uses an **offset inside the buffer**; `channel.read(buffer, filePosition)` uses an **offset inside the file**. These two coordinate systems are completely independent.

## 4. Sequential Reading and Writing at the Current Position

`FileChannel` maintains a **current file position**. Operations without an offset argument—such as `read(dst)` and `write(src)`—start at that position and advance it by the **actual number of bytes** read or written.

```java
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import static java.nio.file.StandardOpenOption.READ;

try (FileChannel input = FileChannel.open(Path.of("data.bin"), READ)) {
    ByteBuffer chunk = ByteBuffer.allocate(4096);
    int count;

    while ((count = input.read(chunk)) != -1) {
        if (count == 0) {
            continue; // Do not assume every read makes progress.
        }

        chunk.flip();
        while (chunk.hasRemaining()) {
            byte value = chunk.get();
            // Process byte value according to the defined binary format.
        }
        chunk.clear();
    }
}
```

The state lifecycle is **read → flip → consume → clear → read next**. For large files, reading in chunks avoids loading the entire file onto the heap.

### 4.1. A Single Read/Write Does Not Guarantee Processing the Entire Buffer

`read(ByteBuffer)` returns the actual number of bytes read, which may be less than the initial `remaining()`, or `-1` at EOF. `write(ByteBuffer)` can likewise write fewer bytes than remaining; never assume one call suffices.

A relatively safe write loop:

```java
static void writeAll(FileChannel channel, ByteBuffer src)
        throws java.io.IOException {
    while (src.hasRemaining()) {
        int n = channel.write(src);
        if (n == 0) {
            throw new java.io.IOException("File write made no progress");
        }
    }
}
```

This example targets a typical **blocking file channel**, throwing an error when no progress is made instead of spinning in a busy loop. For other channel types or non-blocking models, retry policies must be designed separately.

When writing data, after putting bytes into the buffer, call `flip()` so `write` sees the prepared byte region; forgetting to flip may cause the channel to write unintended/garbage bytes or miss the target region.

## 5. Positional File Access: Two Families of APIs

To read or write at a specific location, `FileChannel` offers two approaches. Both use a **byte offset from the start of the file**, beginning at 0.

| Call pattern | Starting position | Changes `channel.position()`? | Changes `buffer.position()`? |
|---|---|---|---|
| `channel.read(dst)` | Current file position | **Yes**, by bytes read | **Yes**, by bytes read |
| `channel.write(src)` | Current file position | **Yes**, by bytes written | **Yes**, by bytes written |
| `channel.position(offset); channel.read(dst)` | Newly set offset | **Yes** | **Yes** |
| `channel.position(offset); channel.write(src)` | Newly set offset | **Yes** | **Yes** |
| `channel.read(dst, offset)` | Supplied offset | **No** | **Yes** |
| `channel.write(src, offset)` | Supplied offset | **No** | **Yes** |

**Approach 1 — moving the channel's position**:

```java
channel.position(128);
int read = channel.read(buffer);
// channel.position() increases by the number of bytes actually read.
```

**Approach 2 — explicit positional I/O**:

```java
int read = channel.read(buffer, 128);
// channel.position() does not change, while buffer.position() increases.
```

Positional I/O lets algorithms access records at explicit addresses without temporarily mutating the channel's global position. It also reduces the risk of operations sharing a channel accidentally altering each other's current file position. However, it **does not** mean each operation is an atomic transaction or that every OS executes concurrent calls truly in parallel.

### 5.1. File Position and File Size

```java
long currentOffset = channel.position();
long bytesInFile = channel.size();

channel.position(1_000_000L);
// If the file is smaller than 1,000,000 bytes, setting position does not extend the file.
```

Key points:

- File position is a `long` and must be **non-negative**.
- Setting `position(long)` beyond EOF **does not automatically extend the file**. Subsequent reads will indicate EOF.
- Writing beyond the current size extends the file; bytes in the gap between the previous EOF and the newly written region have **unspecified** values under the `FileChannel` contract. Do not rely on them being zero-filled.
- `truncate(newSize)` shortens the file if `newSize < size()`; it does not extend the file when `newSize` exceeds the current size.
- After truncating, if the current position exceeds the new size, the position is adjusted according to API rules.

## 6. Reading and Writing Complete Bytes at a Specified Offset

When an application requires an **exact N-byte** record, a single `read(dst, offset)` call does not fulfill the full business contract. You must loop and advance the offset by the **actual number of bytes processed**. Below are two helpers for a `FileChannel` opened with appropriate permissions:

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void readFullyAt(FileChannel channel, ByteBuffer dst, long offset)
        throws IOException {
    if (offset < 0) {
        throw new IllegalArgumentException("Offset must not be negative");
    }
    while (dst.hasRemaining()) {
        int n = channel.read(dst, offset);
        if (n < 0) {
            throw new EOFException("File ended before record was complete");
        }
        if (n == 0) {
            throw new IOException("Read made no progress");
        }
        offset = Math.addExact(offset, n);
    }
}

static void writeFullyAt(FileChannel channel, ByteBuffer src, long offset)
        throws IOException {
    if (offset < 0) {
        throw new IllegalArgumentException("Offset must not be negative");
    }
    while (src.hasRemaining()) {
        int n = channel.write(src, offset);
        if (n == 0) {
            throw new IOException("Write made no progress");
        }
        offset = Math.addExact(offset, n);
    }
}
```

After each successful call:

1. The channel transfers data between the file and the buffer.
2. `buffer.position()` advances by `n` bytes.
3. The **helper's local** `offset` advances by `n`, so the remainder starts right after the processed portion.
4. `channel.position()` stays unchanged because the offset-taking overload is used.

If EOF is reached before N bytes are read, the read helper throws `EOFException` instead of returning an incomplete record. Depending on business rules, you might return the byte count received for a variable-length read instead of using an "all-or-nothing" helper. Those two contracts should never be confused.

## 7. Complete Example: Writing and Patching a Byte Region

The following example creates a temporary file, writes a 10-byte ASCII string, reads 4 bytes starting at offset 2, replaces 2 bytes at offset 4, and reads the whole file to verify. It uses positional I/O to prove **the current file position does not change**.

Save as `PositionalFileDemo.java` and run with JDK 27:

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import static java.nio.file.StandardOpenOption.READ;
import static java.nio.file.StandardOpenOption.WRITE;
import static java.nio.file.StandardOpenOption.TRUNCATE_EXISTING;

public class PositionalFileDemo {
    static void readFullyAt(FileChannel ch, ByteBuffer dst, long offset)
            throws IOException {
        while (dst.hasRemaining()) {
            int n = ch.read(dst, offset);
            if (n < 0) {
                throw new EOFException("Insufficient bytes");
            }
            if (n == 0) {
                throw new IOException("Read made no progress");
            }
            offset = Math.addExact(offset, n);
        }
    }

    static void writeFullyAt(FileChannel ch, ByteBuffer src, long offset)
            throws IOException {
        while (src.hasRemaining()) {
            int n = ch.write(src, offset);
            if (n == 0) {
                throw new IOException("Write made no progress");
            }
            offset = Math.addExact(offset, n);
        }
    }

    public static void main(String[] args) throws IOException {
        Path file = Files.createTempFile("positional-", ".bin");
        try {
            try (FileChannel ch = FileChannel.open(
                    file, READ, WRITE, TRUNCATE_EXISTING)) {

                ByteBuffer initial = ByteBuffer.wrap(
                        "0123456789".getBytes(StandardCharsets.US_ASCII));
                while (initial.hasRemaining()) {
                    int n = ch.write(initial);
                    if (n == 0) {
                        throw new IOException("Write made no progress");
                    }
                }

                System.out.println("Initial position: " + ch.position());

                ByteBuffer segment = ByteBuffer.allocate(4);
                readFullyAt(ch, segment, 2);
                segment.flip();
                System.out.println("Read @2: "
                        + StandardCharsets.US_ASCII.decode(segment));

                ByteBuffer replacement = ByteBuffer.wrap(
                        "XY".getBytes(StandardCharsets.US_ASCII));
                writeFullyAt(ch, replacement, 4);

                System.out.println("Position after: " + ch.position());

                ByteBuffer whole = ByteBuffer.allocate(10);
                readFullyAt(ch, whole, 0);
                whole.flip();
                System.out.println("Content: "
                        + StandardCharsets.US_ASCII.decode(whole));
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

Run:

```bash
java PositionalFileDemo.java
```

Output:

```text
Initial position: 10
Read @2: 2345
Position after: 10
Content: 0123XY6789
```

Notable detail: the initial write uses `write(buffer)`, so the current file position increases from 0 to 10. Subsequent `read(buffer, offset)` and `write(buffer, offset)` calls leave the current file position unchanged; only the buffer position and local offset variable advance. `Files.deleteIfExists` runs after the channel has been closed. This example **creates and deletes a temporary file when run**, so only execute it in environments where writing temporary files is allowed.

## 8. Fixed-Size Binary Record Model

Positional I/O is especially useful when each record has a fixed size. Suppose each record consists of:

| Field | Binary type | Bytes |
|---|---|---:|
| Order ID | `int` | 4 |
| Amount in smallest unit | `long` | 8 |
| Quantity | `int` | 4 |
| **Total** | | **16** |

The offset of the `index`-th record (0-based) is `index * 16`. When computing offsets for large indices, use `long` and `Math.multiplyExact` to detect overflow rather than silently accessing the wrong region.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;

record OrderRecord(int id, long amountCents, int quantity) {}

static final int RECORD_BYTES = Integer.BYTES + Long.BYTES + Integer.BYTES;

static long recordOffset(long index) {
    if (index < 0) {
        throw new IllegalArgumentException("Index must not be negative");
    }
    return Math.multiplyExact(index, (long) RECORD_BYTES);
}

static ByteBuffer encode(OrderRecord record) {
    ByteBuffer buffer = ByteBuffer.allocate(RECORD_BYTES)
            .order(ByteOrder.BIG_ENDIAN);
    buffer.putInt(record.id());
    buffer.putLong(record.amountCents());
    buffer.putInt(record.quantity());
    buffer.flip();
    return buffer;
}

static OrderRecord decode(ByteBuffer buffer) {
    buffer.order(ByteOrder.BIG_ENDIAN);
    return new OrderRecord(
            buffer.getInt(),
            buffer.getLong(),
            buffer.getInt()
    );
}
```

After constructing a buffer with `encode(record)`, call `writeFullyAt(ch, buffer, recordOffset(index))`. To read, allocate a 16-byte buffer, call `readFullyAt` at the offset, and `flip()` before calling `decode`.

```java
// Inside a method with FileChannel ch opened for READ + WRITE:
OrderRecord input = new OrderRecord(101, 250_000L, 3);
writeFullyAt(ch, encode(input), recordOffset(2));

ByteBuffer bytes = ByteBuffer.allocate(RECORD_BYTES);
readFullyAt(ch, bytes, recordOffset(2));
bytes.flip();
OrderRecord restored = decode(bytes);
System.out.println(restored);
```

This example writes the record at position index 2 (the 3rd record) in the file. If preceding records do not yet exist, it leaves a gap; **do not assume bytes in uninitialized gaps contain valid values**. In real storage formats, write a header (version, record size, record count), manage allocation, and check offsets against `channel.size()` before reading.

**Byte order (endianness):** `ByteBuffer` uses `BIG_ENDIAN` by default. If a format requires `LITTLE_ENDIAN`, configure it consistently on both writing and reading. Changing byte order between steps misinterprets `int` and `long` values even when the byte count is right.

## 9. Heap, Direct, and Mapped ByteBuffers

Three common buffer types:

| Buffer type | How created | Characteristics and when to use |
|---|---|---|
| Heap buffer | `ByteBuffer.allocate(size)` or `ByteBuffer.wrap(byte[])` | Easy to allocate; suited for small/medium I/O chunks and byte-array interop |
| Direct buffer | `ByteBuffer.allocateDirect(size)` | JVM attempts direct native I/O, avoiding certain intermediate copies |
| Mapped buffer | `FileChannel.map(mode, offset, length)` | Maps a file region into memory for buffer-style access |

`allocateDirect` does **not automatically mean faster**. Allocating and freeing direct buffers is typically more expensive than heap buffers, and their memory footprint may be harder to spot if monitoring only the Java heap. They suit large, long-lived, or heavily reused I/O buffers **after benchmarks** demonstrate a benefit.

### 9.1. MappedByteBuffer

```java
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import static java.nio.channels.FileChannel.MapMode.READ_ONLY;
import static java.nio.file.StandardOpenOption.READ;

try (FileChannel channel = FileChannel.open(Path.of("data.bin"), READ)) {
    long length = Math.min(channel.size(), 1024L);
    MappedByteBuffer mapped = channel.map(READ_ONLY, 0, length);
    if (mapped.hasRemaining()) {
        byte firstByte = mapped.get();
        System.out.println(firstByte);
    }
}
```

Memory mapping works well for random or repeated access over a large file region. However, mapped memory has a different lifecycle from a regular `ByteBuffer.allocate`: closing the channel **does not immediately unmap** the mapped region. Do not assume you can freely modify, truncate, or delete a file while a mapped buffer remains alive, especially across different operating systems.

When using `MapMode.READ_WRITE` and modifying data via a `MappedByteBuffer`, call `mapped.force()` to request flushing mapped changes to storage. `FileChannel.force(...)` **is not a general guarantee** that updates made through a mapped buffer are persisted; the documentation directs using `MappedByteBuffer.force()` for that case.

## 10. Copying Files with `transferTo` and `transferFrom`

`FileChannel.transferTo(position, count, target)` and `transferFrom(source, position, count)` transfer bytes between channels and can be optimized by the OS to reduce copying through the application's heap.

However, a single call **may transfer fewer than `count` bytes**. Example copying an entire file to a new file:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import static java.nio.file.StandardOpenOption.READ;
import static java.nio.file.StandardOpenOption.WRITE;
import static java.nio.file.StandardOpenOption.CREATE_NEW;

static void copyFile(Path source, Path target) throws IOException {
    try (FileChannel from = FileChannel.open(source, READ);
         FileChannel to = FileChannel.open(target, WRITE, CREATE_NEW)) {

        long offset = 0;
        long size = from.size();
        while (offset < size) {
            long n = from.transferTo(offset, size - offset, to);
            if (n == 0) {
                throw new IOException("Copy made no progress");
            }
            offset = Math.addExact(offset, n);
        }
    }
}
```

`transferTo` does not change the **source channel's** current position; the target channel may advance its position. For a file that could change concurrently while copying, reading `size` once does not produce an atomic snapshot: update coordination is required if consistency is needed.

In ordinary cases where channel-level control is unnecessary, `Files.copy(source, target)` is also an appropriate, more readable high-level API.

## 11. Durable Writes: `force()`, `SYNC`, and `DSYNC`

Returning from a `write(...)` call does not mean the system has written every byte to physical storage. Depending on OS and caching behavior, data may still reside in buffers.

`FileChannel.force(boolean metaData)` requests synchronizing file updates to the storage device per Java's contract:

```java
try (FileChannel channel = FileChannel.open(
        path, java.nio.file.StandardOpenOption.WRITE)) {
    ByteBuffer data = ByteBuffer.wrap(new byte[] {1, 2, 3});
    while (data.hasRemaining()) {
        int n = channel.write(data);
        if (n == 0) throw new java.io.IOException("Write made no progress");
    }
    channel.force(true);
}
```

- `force(false)` requests syncing file content; metadata may not be fully synced.
- `force(true)` requests syncing both content and metadata within platform capabilities/contracts.
- `SYNC`/`DSYNC` are open options requesting synchronous writes on each update, suitable when high durability is required and higher I/O cost is acceptable.
- Guarantees may depend on whether the file resides on **local storage** or another filesystem type; do not extrapolate absolute guarantees to all network filesystems and hardware.

Calling `force` also does not turn a series of writes into a **transaction**. For fault-tolerant updates to critical data, designs still need temporary-file staging, atomic replacement where supported, journaling, or proper recovery mechanisms.

## 12. File Locking and Concurrent Access

`FileChannel.lock(position, size, shared)` or `tryLock(...)` lets you request a lock on a region of a file:

```java
import java.nio.channels.FileLock;

try (FileLock lock = channel.lock(0, 16, false)) {
    // Operate on the 16-byte region protected by the platform's locking mechanism.
}
```

- Locks can be **exclusive** or **shared** when supported by the system. Whether the OS enforces mandatory or advisory locks, as well as compatibility details, is platform-dependent.
- `tryLock` attempts to acquire the lock immediately; it may return `null` if another program holds an incompatible lock. Overlapping locks within the same JVM can throw `OverlappingFileLockException`.
- `FileLock` is `AutoCloseable`, so it should be closed with `try-with-resources`.
- Channels allow multi-threaded use under the API contract, yet **do not** guarantee that concurrent positional operations run in parallel or that read-modify-write sequences are atomic. Operations involving the current position or file size changes have separate concurrency constraints.

A positional read or write avoids mutating the current position, **not replacing** coordination strategies when multiple threads or processes write to overlapping byte ranges. For data requiring consistency, design explicit lock regions, offset partitioning, write ordering, and error recovery.

## 13. Files Are Bytes, Not Character Indices

A very common mistake: confusing `file position` with character index in a string. In UTF-8, a single character can occupy multiple bytes:

```java
import java.nio.charset.StandardCharsets;

byte[] bytes = "Tiếng Việt".getBytes(StandardCharsets.UTF_8);
System.out.println(bytes.length);
```

`offset=5` in `channel.read(buffer, 5)` means the **6th byte**, not the 6th character. If you read chunks and decode each with `new String(chunk, UTF_8)`, chunk boundaries can split a multi-byte Unicode sequence, producing replacement characters or decoding corruption.

For line-oriented text, prefer `Files.newBufferedReader(path, StandardCharsets.UTF_8)` or `Files.lines(path, UTF_8)` when appropriate. If you need streaming text via `FileChannel`, use `CharsetDecoder` and retain incomplete character bytes across reads—for example, using a controlled `compact()` loop.

For binary formats, explicitly specify **byte order, field lengths, format version, checksums, and offset semantics**. Do not treat a character string as if it had a fixed byte count without specifying a charset.

## 14. Performance and Tool Selection

| Need | Commonly suitable API | Reason |
|---|---|---|
| Read/write an entire small text file | `Files.readString` / `Files.writeString` | Less code, explicit charset |
| Read a large file sequentially in chunks | `FileChannel` + `ByteBuffer` or buffered stream | Avoids loading the whole file |
| Update binary records by offset | `FileChannel.read/write(buffer, position)` | Avoids mutating current file position |
| Seek back and forth in a file | `FileChannel.position(...)` | Cleanly expresses seekable sequential access |
| Ordinary file copy | `Files.copy` | Simple high-level API |
| Transfer data between channels | `transferTo` / `transferFrom` | Opportunity for OS-level I/O optimization |
| Repeated access to a large file region | `FileChannel.map` | Memory-mapped I/O when appropriate |
| Repeated native I/O with large buffers | `allocateDirect` (when measured beneficial) | May reduce intermediate copies |

**Do not optimize by guesswork.** Heap buffers can outperform direct buffers for short-lived tasks. Memory mapping introduces its own lifecycle costs and risks when files are modified or truncated. Compare on real workloads using actual file sizes, filesystem types, latency, throughput, and memory allocation metrics.

Furthermore, reducing system calls via an appropriate buffer size often matters more than choosing complex "low-level" I/O techniques. Testing should cover small, large, complete, and malformed files.

## 15. Common Mistakes

| Mistake | Consequence | How to avoid |
|---|---|---|
| Calling `put(...)` then `channel.write(buffer)` without `flip()` | Writes the wrong region, potentially writing unintended bytes | Call `flip()` before consuming the buffer |
| Using `clear()` to keep unprocessed bytes | Remaining bytes are overwritten on the next read | Use `compact()` when preserving unconsumed bytes |
| Assuming `clear()` erases memory | Old data remains in memory | Never use `clear()` as a security wipe |
| Calling `write` or `read` only once for a fixed record | Can read/write fewer bytes than required | Loop until `!hasRemaining()`; handle EOF / 0 bytes |
| Confusing `buffer.position()` with `channel.position()` | Wrong offset calculation or corrupted data | Track the two coordinate systems independently |
| Using `channel.position(offset)` on an unsynchronized shared channel | Another thread can disturb sequential flow | Consider positional I/O and proper synchronization |
| Writing by offset when opened with `APPEND` | Unspecified effect | Do not combine `APPEND` with random-offset updates |
| Writing past EOF and expecting zero-filled gaps | Not guaranteed | Explicitly initialize/manage gaps per format |
| Assuming `write` success guarantees absolute durability | Caches and filesystems may not be flushed | Consider `force`, transaction/recovery mechanisms |
| Using `allocateDirect` for every buffer | Can increase memory and allocation overhead | Benchmark and reuse buffers where appropriate |
| Decoding each UTF-8 chunk independently | Can split multi-byte character sequences | Use text APIs or stateful `CharsetDecoder` |
| Uncoordinated concurrent writes to overlapping byte ranges | Data loss, inconsistent state | Lock or partition write regions and control access |
| Forgetting to close channels/locks | Resource leaks, files or locks held too long | Use `try-with-resources` |

## 16. Testing Positional Access and Edge Cases

When building record-based file applications, test at least:

| Test case | Expected behavior |
|---|---|
| Read N complete bytes at a valid offset | Receives N bytes and `buffer.position()` advances by N |
| Positional read and write | `channel.position()` remains unchanged |
| Read starting exactly at EOF | Returns `-1` if buffer has space and channel is at EOF |
| Read a record truncated before EOF | `readFullyAt` helper throws `EOFException` |
| Negative offset | Rejected |
| Offset beyond file size | Reads return EOF; writes can extend the file |
| Write with buffer `remaining()` smaller than capacity | Writes only bytes between `position` and `limit` |
| Mismatched byte order | Detects misinterpretation of binary fields |
| File truncation | Content and new size match; do not assume `truncate` extends a file |
| File locked or modified by another program | Errors and consistency handled per contract |
| Large transfer via `transferTo` | Loop handles short transfers without dropping bytes |

**Self-practice 1:** Modify `PositionalFileDemo` to write the two ASCII characters `"AB"` at offset 0 and prove that a positional read does not alter the current position. Verify the final string and file size.

**Self-practice 2:** Write a record reader for `int id`, `long amount`, and `int quantity`. Compute offset with `Math.multiplyExact(index, 16L)`, reject negative indices, read all 16 bytes, and decode with the same byte order used during writing.

**Self-practice 3:** A UTF-8 text protocol sends data across multiple chunks. Explain why calling `new String(chunk)` per chunk can fail, and design a `CharsetDecoder` approach that preserves incomplete bytes across chunk boundaries.

## 17. Checklist for Using FileChannel in Java 27

1. Does the file genuinely require random access by byte offset, or are high-level `Files` APIs sufficient?
2. Do `OpenOption` flags accurately reflect **READ/WRITE/CREATE/TRUNCATE**? Is there any risk of wiping existing files?
3. Are all channels and locks closed with `try-with-resources`?
4. Have you clearly distinguished **buffer position** from **channel/file position**?
5. After writing into a buffer, is `flip()` called before reading from or writing to a channel?
6. When data is partially consumed, is `compact()` used instead of `clear()`?
7. When exactly N bytes are needed, does the loop handle **partial I/O, 0 bytes, EOF, and advancing offsets**?
8. With positional I/O, are you accounting for the fact that `channel.position()` stays fixed while `buffer.position()` advances?
9. Are offsets non-negative, free of `long` overflow, and strictly in **byte units**?
10. Are byte order, charset, and record sizes explicitly defined?
11. If concurrent updates occur, are proper locking/synchronization and recovery mechanisms in place rather than treating positional I/O as a transaction?
12. Does data durability require `force`/`SYNC`/`DSYNC` or an explicit commit protocol?

**Conclusion:** `FileChannel` manages file operations and tracks the current file position, while `ByteBuffer` manages a byte region with its own position and limit. `read(buffer, offset)` and `write(buffer, offset)` are the primary tools for random access without changing the channel's current position. Safe Java 27 code coordinates **buffer lifecycles, complete-byte read/write loops, offsets, resource management, and consistency requirements**.

## 18. Official References

- [Java SE 27 — FileChannel API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/channels/FileChannel.html): current file position, positional read/write, `force`, `transferTo`, `map`, and region locking.
- [Java SE 27 — ByteBuffer API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/ByteBuffer.html): `allocate`, `allocateDirect`, `wrap`, `flip`, `clear`, `compact`, `get`, `put`, and `order`.
- [Java SE 27 — Buffer API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/Buffer.html): position, limit, capacity, and state-mutating operations.
- [Java SE 27 — StandardOpenOption API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/StandardOpenOption.html): file open options and durability flags.
- [Java SE 27 — Files API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html): high-level file reading/writing, temporary files, buffered readers, and file system operations.
- [Java SE 27 — MappedByteBuffer API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/MappedByteBuffer.html): managing mapped regions and forcing durable writes via `force()`.
- [Java SE 27 — CharsetDecoder API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CharsetDecoder.html): stateful decoding across multiple byte chunks.

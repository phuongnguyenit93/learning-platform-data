# Distinguishing Channel Position from Explicit Read/Write Position

When working with `FileChannel`, Java provides two ways to read and write data: relative operations based on the **channel's current position**, and positional operations using an absolute position passed directly to the method. Both approaches use `ByteBuffer`, but they affect channel state differently.

When using `read(buffer)` or `write(buffer)`, the channel reads/writes at the current position and automatically updates that position by the number of bytes processed. When using `read(buffer, offset)` or `write(buffer, offset)`, the operation begins at the specified offset and does not modify the channel's current position. Properly distinguishing these two position types prevents bugs during random access, multi-record processing, or multi-threaded channel sharing.

This lesson belongs to module `DATA_PERSISTENCE_FILE_PERSISTENCE`, where learners design persistent storage with `Path`, `Files`, record formats, and directory organization. Examples use Java 11 or newer; the `FileChannel` API and positional operations have existed since earlier NIO releases.

## Objectives

After this lesson, you will be able to:

- Explain that the current position belongs to each `FileChannel` instance.
- Distinguish relative read/write operations from absolute positional read/write operations.
- Predict how the channel position changes after each operation.
- Write loops handling partial reads and partial writes at a specific offset.
- Use positional I/O to access multiple data regions without altering a shared pointer.
- Identify risks when multiple threads share a channel, share a buffer, or write to overlapping regions.

## 1. Current Position Belongs to the Channel

`FileChannel` maintains a current position representing the offset that the next relative operation will use. The position is measured in bytes from the start of the file, beginning at `0`.

Two methods manage this position:

- `position()`: reads the channel's current position.
- `position(long newPosition)`: sets the current position.

Example:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path path = Path.of("data", "records.bin");

try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
    long current = channel.position();
    System.out.println("Current position: " + current);

    channel.position(128);
    System.out.println("New position: " + channel.position());
}
```

`position(128)` only changes the channel's position state. It does not read bytes, write bytes, or modify file contents. You can set the position past the current file size; the next relative read will be at EOF, while a relative write can extend the file.

Each time `FileChannel` is opened, it creates a channel with its own position state. If two channels open the same path, changing `position()` on the first channel does not alter the second channel's position.

## 2. Relative Reading and Writing Using Current Position

Overloads without an offset parameter use the channel's current position:

```java
int read(ByteBuffer destination)
int write(ByteBuffer source)
```

Relative reading fetches bytes at the current position and updates the position by the number of bytes actually read. Relative writing writes bytes at the current position and updates the position by the number of bytes actually written.

Example of writing two data sections sequentially:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path path = Path.of("data", "message.bin");

try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING)) {
    ByteBuffer header = ByteBuffer.wrap(new byte[] { 1, 2, 3, 4 });
    while (header.hasRemaining()) {
        channel.write(header);
    }

    ByteBuffer payload = ByteBuffer.wrap(new byte[] { 10, 20, 30 });
    while (payload.hasRemaining()) {
        channel.write(payload);
    }

    System.out.println(channel.position()); // 7 after writing all bytes
}
```

After writing the four-byte header, the channel position is at byte `4`; the payload continues writing from there. After writing all three bytes, the channel position is at byte `7`.

A single `read` or `write` does not necessarily process the whole buffer. `ByteBuffer` maintains its own `position` and `limit` state; each operation updates buffer state by the number of bytes read/written. Therefore, check `hasRemaining()` and loop until finished or handle EOF/errors.

## 3. Reading and Writing at an Absolute Position

`FileChannel` offers overloads accepting a file position directly:

```java
int read(ByteBuffer destination, long filePosition)
int write(ByteBuffer source, long filePosition)
```

The `filePosition` parameter is an absolute offset from the beginning of the file, not relative to the channel's current position. These operations do not change the channel's current position.

Example of reading a header at offset `0`, then reading a record at offset `128`:

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path path = Path.of("data", "records.bin");

try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
    ByteBuffer header = ByteBuffer.allocate(16);
    readFullyAt(channel, header, 0);

    ByteBuffer record = ByteBuffer.allocate(32);
    readFullyAt(channel, record, 128);

    System.out.println("Channel position remains: " + channel.position());
}

void readFullyAt(FileChannel channel, ByteBuffer destination, long offset)
        throws IOException {
    if (offset < 0) {
        throw new IllegalArgumentException("offset must be non-negative");
    }

    long position = offset;
    while (destination.hasRemaining()) {
        int count = channel.read(destination, position);
        if (count < 0) {
            throw new EOFException("Unexpected end of file at offset " + position);
        }
        if (count == 0) {
            throw new IOException("Read made no progress at offset " + position);
        }
        position += count;
    }
    destination.flip();
}
```

`readFullyAt` is an illustrative helper: it reads the exact number of bytes requested by the buffer, advances a local offset after each read, and calls `flip()` to prepare the buffer for reading data. If the file lacks sufficient bytes, the helper throws `EOFException`. The channel never needs to move its current position throughout this process.

Similarly, a structure can be written to a known offset:

```java
void writeFullyAt(FileChannel channel, ByteBuffer source, long offset)
        throws IOException {
    if (offset < 0) {
        throw new IllegalArgumentException("offset must be non-negative");
    }

    long position = offset;
    while (source.hasRemaining()) {
        int count = channel.write(source, position);
        if (count == 0) {
            throw new IOException("Write made no progress at offset " + position);
        }
        position += count;
    }
}
```

This helper does not call `force` itself; synchronizing data to the device must be decided per the application's durability requirements. When writing multiple fields or multiple regions as one logical record, a dedicated commit/verification protocol is needed to handle mid-operation crashes.

## 4. Comparing the Two Position Types

| Operation | Starting Offset | Modifies Channel's Current Position? | Can Change File Size? |
|---|---|---|---|
| `read(dst)` | Current position | Yes, by bytes read | No |
| `write(src)` | Current position | Yes, by bytes written | Yes |
| `read(dst, offset)` | Passed-in offset | No | No |
| `write(src, offset)` | Passed-in offset | No | Yes |
| `position(offset)` | No read/write | Sets current position to offset | No |

For example: if a channel is at position `20`, calling `read(buffer, 100)` reads starting from byte `100`, yet afterward `channel.position()` is still `20`. A subsequent `read(buffer)` reads from byte `20`, not from the byte immediately after the region read at offset `100`.

This is especially useful when an algorithm needs to read metadata at the beginning of a file and access records at various offsets, while preserving the current sequential position for another processing stream.

## 5. Files and Offsets When Writing Past End of File

A positional write offset is measured from the beginning of the file. If the offset is greater than the current size, the write can extend the file up to the new position plus the number of bytes written. The gap between the old end of file and the starting offset is not written by that operation; its values are undefined under the API contract.

For example, a file currently has 100 bytes and the program writes 4 bytes at offset `200`. After writing completely, the file size is at least 204 bytes. Do not assume bytes `100` through `199` have value `0` on every filesystem. If the format requires deterministic padding values, write padding bytes explicitly or use a format with an explicit offset table.

With a positional read, if the starting offset is at or beyond EOF, the operation normally returns `-1` to indicate EOF. If only partial data remains relative to buffer capacity, a single read may return fewer bytes than requested; loop or accept a partial record according to the format protocol.

## 6. Why Is Positional I/O Useful with Multiple Threads?

`FileChannel` is designed to be usable by multiple threads concurrently. However, operations based on the current position rely on shared mutable state. If multiple threads execute `position(offset)` followed by `read(buffer)`, another thread can alter the position between the two calls. As a result, the read may happen at an unexpected offset.

Conceptual example of the race condition:

```java
// Thread A
channel.position(100);
channel.read(bufferA);

// Thread B can interleave between Thread A's two calls:
channel.position(500);
channel.read(bufferB);
```

If Thread B changes the position after Thread A sets `100` but before Thread A calls `read`, Thread A may read from `500`. Individual `position` and `read` calls do not form an atomic transaction.

You could synchronize the entire sequence of relative operations using a shared JVM lock, but that limits concurrency and cannot coordinate across separate processes. For regions with known offsets, positional I/O avoids mutating the current position and usually fits multiple threads performing independent reads/writes better.

`FileChannel` documentation permits multiple concurrent operations; only one operation involving or altering the channel position, or potentially altering file size, proceeds at a time per the channel's synchronization mechanism. Operations with explicit offsets can proceed concurrently, though actual parallelism depends on the implementation and operating system. Do not deduce that positional I/O always executes in parallel or is always faster.

### Buffers Are Not Thread-Safe When Shared

Even when using positional I/O, do not share the same `ByteBuffer` being read/written across multiple threads without synchronization. `ByteBuffer` has mutable `position`, `limit`, and `mark` state; two threads updating this state concurrently will corrupt data or state.

Each concurrent operation should use its own buffer. You can create buffer views using `duplicate()` or `slice()` when sharing an underlying byte region, but each view still has its own state and you must ensure accessed byte regions do not conflict across threads.

## 7. Writing to Independent Data Regions

A file format can place a header at the beginning and fixed-size records at specific offsets. Positional writes allow updating individual records without moving the channel position:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void updateRecord(Path path, long recordOffset, byte[] encodedRecord)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ, StandardOpenOption.WRITE)) {
        ByteBuffer record = ByteBuffer.wrap(encodedRecord);
        writeFullyAt(channel, record, recordOffset);
        channel.force(false);
    }
}
```

This snippet assumes `recordOffset` was computed and verified according to the file format. In real applications, verify the record stays within the allocated region, data has the expected length, and no other writer updates the same region.

If two threads write to non-overlapping offset ranges, they can perform positional writes on the same channel without contending on the current position. If write ranges overlap, the final outcome depends on write ordering and may corrupt records. Positional I/O does not provide byte-range locking or multi-operation transactions.

To update a logical record composed of multiple fields, you can use a single fully encoded buffer and write the whole buffer at the offset. Nevertheless, the write can still complete only partially before a failure occurs. If crash recovery is required, add checksums, sequence/version numbers, commit markers, a journal, or write a new generation and publish safely.

## 8. Combining Sequential Reading and Offset-Based Reading

Some storage formats require scanning records sequentially while also jumping to offsets to fetch detail payloads. Positional reads can look up a record without altering the channel's sequential position:

```java
try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
    ByteBuffer nextHeader = ByteBuffer.allocate(8);
    int headerBytes = channel.read(nextHeader); // reads at current position
    if (headerBytes > 0) {
        nextHeader.flip();
        long detailOffset = decodeDetailOffset(nextHeader);

        ByteBuffer detail = ByteBuffer.allocate(64);
        readFullyAt(channel, detail, detailOffset); // leaves current position unchanged

        // Continue scanning from the sequential position after the header.
        ByteBuffer nextRecord = ByteBuffer.allocate(32);
        channel.read(nextRecord);
    }
}
```

The example illustrates the independence of the two position types; production code must handle short header reads, validate offsets extracted from data, enforce length limits, and handle EOF. Never trust an offset read from a file without checking that it lies within valid format bounds.

## 9. Limitations and Anti-Patterns to Avoid

### Do Not Use `position(offset)` as Positional Read

Calling `position(offset)` followed by `read(buffer)` relies on shared channel state. With multiple threads, they can interleave. When operating at a specific offset, use the `read(buffer, offset)` overload.

### Do Not Forget That Positional Write Still Alters File Content and Size

It leaves the current position unchanged, yet can overwrite existing bytes or extend the file. Validate offsets and write ranges before operating.

### Do Not Assume Positional Write Is Atomic

A single call may write fewer bytes than remaining in the buffer. A completion loop can involve multiple writes; another process or a crash can occur between them. Use a commit protocol and synchronization when needed.

### Do Not Share Mutable Buffers Across Threads

The channel may support concurrent operations, but `ByteBuffer` does not synchronize itself. Each operation should have its own buffer or appropriate synchronization.

### Do Not Confuse Channel Position with Buffer Position

`ByteBuffer.position()` is the read/write index inside buffer memory. `FileChannel.position()` is the current offset in the file. Positional I/O takes a file offset parameter; it does not reset `ByteBuffer.position()` to 0. Use `flip()`, `clear()`, or `rewind()` according to the desired buffer state.

## 10. Access Choice Workflow

| Need | Suitable Usage |
|---|---|
| Sequential read from current position | `channel.read(buffer)` |
| Sequential write from current position | `channel.write(buffer)` |
| Move pointer for next read/write | `channel.position(offset)` then relative operation, when there is no position contention |
| Read at an independent offset | `channel.read(buffer, offset)` |
| Write at an independent offset | `channel.write(buffer, offset)` |
| Multiple threads accessing different regions | Prefer positional I/O, separate buffers, and write-region control |
| Updating the same region or multi-step record | Add locking/commit protocol; positional I/O alone is insufficient |

Before using positional I/O, identify where offsets come from, how long data regions are, whether overlaps can occur, and who is responsible for synchronization. For formatted files, maintain a single offset calculation function so different parts of the application do not compute offsets differently.

## 11. Practice Exercise

Create a binary file containing a 16-byte header and 10 fixed 32-byte records. Write a program using `FileChannel` to write the header and each record via positional writes. Then read the 7th record using a positional read and verify that `channel.position()` has not changed.

Next, open the same file with another channel and demonstrate that the current positions of the two channels are independent. Use one channel for sequential reads and the other for arbitrary offsets; compare results and track positions after each operation.

Finally, create two threads reading records at different offsets on the same channel using positional reads and separate buffers. Try replacing them with `position(offset)` followed by `read(buffer)` to observe why synchronization is needed. Add tests for negative offsets, offsets past EOF, short buffer reads, positional writes extending the file, and overlapping write regions.

# Handling Partial Reads and Writes with Completion Loops

When using `FileChannel` to read or write data, never assume a single `read` or `write` call will process the entire requested byte count. A single read may only partially fill a `ByteBuffer`; a single write may transfer only part of the bytes from the buffer to the channel. If an application treats the first call as complete, records can end up missing data or cut off mid-way.

Therefore, I/O code must inspect buffer state and loop until the operation finishes. The loop must distinguish three outcomes: progress made, valid stream termination, and no progress. For persistent storage, also understand that completing a write loop only means bytes have been handed off to the channel; strengthening crash guarantees still requires synchronization design, record framing, locking, and recovery procedures.

## 1. Why Can a Read or Write Complete Only Partially?

`ByteBuffer` describes a byte region with position state. `FileChannel` reads bytes into the buffer or drains bytes from the buffer to write. The actual number of bytes processed is returned by each call.

- `read(buffer)` returns the number of bytes read or `-1` on EOF. For a blocking `FileChannel` with space remaining in the buffer, the result is normally positive or EOF; if the buffer has no space left, the operation reads zero bytes and returns `0`.
- `write(buffer)` returns the number of bytes written. The result may be less than `buffer.remaining()`.
- Overloads with an absolute position such as `read(buffer, position)` and `write(buffer, position)` perform I/O at the specified offset without altering the channel's current position.
- Every read/write updates the `ByteBuffer`'s own `position` by the number of bytes processed.

For example, a buffer has 1,000 bytes remaining, yet `write` only writes 400 bytes. After that call, 600 bytes remain in the buffer. If the code discards the buffer and returns success, the remaining 600 bytes were never written.

```mermaid
flowchart TD
    A[Prepare ByteBuffer] --> B{Bytes left in buffer?}
    B -- No --> F[Complete]
    B -- Yes --> C[Call read or write]
    C --> D{Result}
    D -- Byte count greater than 0 --> B
    D -- EOF on read --> E[Check whether EOF is valid]
    D -- 0 bytes --> G[No progress]
    G --> H[Wait for readiness or fail per channel type]
    H --> B
```

With `FileChannel` operating on normal files, the channel is in blocking mode; when the buffer has space or data to write, the operation usually makes progress or throws an error. If a file I/O loop repeatedly receives `0`, never spin endlessly and burn CPU. With non-blocking channels such as `SocketChannel`, returning `0` can be normal; wait for readiness via a `Selector` or suitable coordination mechanism.

## 2. Understanding `ByteBuffer` State Properly

The three core properties of `ByteBuffer` are:

- `capacity`: total bytes the buffer can hold.
- `position`: next index to read or write.
- `limit`: current boundary; operations do not cross `limit`.

`remaining()` equals `limit - position`. Buffers typically go through two cycles:

**Preparing data to write:** put bytes into the buffer, call `flip()` to switch from filling the buffer to reading from the buffer, and then the channel reads bytes from the buffer to write to the file.

**Reading data from a file:** the channel writes bytes into the buffer, call `flip()` so the application can read the received bytes, then call `clear()` if discarding the remainder or `compact()` if retaining unprocessed bytes.

| Method | Effect |
|---|---|
| `flip()` | Sets `limit` to current `position`, then resets `position` to 0 |
| `clear()` | Resets `position` to 0 and `limit` to `capacity`; old bytes are not erased |
| `compact()` | Moves remaining bytes from `position` to `limit` to the start of the buffer, preparing trailing space for further reads |
| `rewind()` | Resets `position` to 0 while keeping `limit` unchanged to re-read the current region |

Example of writing the entire contents of a buffer:

```java
ByteBuffer buffer = ByteBuffer.allocate(16);
buffer.putInt(7);
buffer.putLong(1234L);
buffer.putInt(99);

buffer.flip();
writeFully(channel, buffer);
```

After `flip()`, the buffer has 16 bytes ready for the channel to consume. `writeFully` in the next section loops across writes until `remaining()` reaches 0 and fails if a call makes no progress.

A common mistake is calling `clear()` right after a `read` while bytes remain in the buffer that the application has not yet processed. Those bytes are logically dropped. For line-oriented or record-oriented parsers, `compact()` is usually preferable because it keeps the incomplete tail to combine with the next read.

## 3. Write Completion Loop with `FileChannel`

A sequential buffer-writing helper should continue until the buffer has no remaining bytes:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(FileChannel channel, ByteBuffer source)
        throws IOException {
    while (source.hasRemaining()) {
        int written = channel.write(source);
        if (written == 0) {
            throw new IOException("FileChannel write made no progress");
        }
    }
}
```

`FileChannel.write` consumes bytes from the buffer's current position. Upon returning `written`, the buffer has already incremented `position` by that exact byte count. Do not increment `position` again, or data will be skipped.

If using a non-blocking `WritableByteChannel`, throwing immediately upon receiving `0` may be inappropriate. A non-blocking channel should be registered with a `Selector` and only retried when writable readiness is signaled. The helper above is specifically for `FileChannel` writing files in blocking mode.

### Writing Structured Data

When writing binary records, specify byte order in the format. `ByteBuffer` defaults to big-endian, but setting it explicitly lets the code document the contract:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

static ByteBuffer encodeRecord(int version, long id, int state) {
    ByteBuffer record = ByteBuffer.allocate(Integer.BYTES
            + Long.BYTES + Integer.BYTES)
        .order(ByteOrder.BIG_ENDIAN);

    record.putInt(version);
    record.putLong(id);
    record.putInt(state);
    record.flip();
    return record;
}
```

After encoding, call `writeFully` to ensure the loop transfers every byte from the buffer to the channel. When writing important files, follow up with `channel.force(true)` per durability requirements. `writeFully` by itself does not synchronize data to the storage device.

## 4. Loop to Read the Full Requested Byte Count

Reading a fixed-size structure requires enough bytes before decoding. If EOF appears while the buffer still has room, data is missing relative to the structure expected by the caller.

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void readFully(FileChannel channel, ByteBuffer destination)
        throws IOException {
    while (destination.hasRemaining()) {
        int read = channel.read(destination);
        if (read < 0) {
            throw new EOFException("Unexpected end of file");
        }
        if (read == 0) {
            throw new IOException("FileChannel read made no progress");
        }
    }
}
```

When the function returns normally, the buffer has received all bytes and `position` sits at the end of the read region. To read fields from the buffer, call `flip()` first:

```java
ByteBuffer header = ByteBuffer.allocate(16);
readFully(channel, header);
header.flip();

int version = header.getInt();
long recordId = header.getLong();
int flags = header.getInt();
```

If `readFully` throws `EOFException`, the buffer may already hold partial data. The caller must treat that fragment as an incomplete record and not parse or commit it as valid.

### Reading Until a Valid EOF

When reading a file of unknown size, EOF can be a normal termination condition. Do not use `readFully` up to EOF without knowing the exact byte count expected. Instead, read in chunks:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void consumeFile(FileChannel channel) throws IOException {
    ByteBuffer buffer = ByteBuffer.allocate(8192);

    while (true) {
        int count = channel.read(buffer);
        if (count < 0) {
            break; // EOF: entire file read
        }
        if (count == 0) {
            throw new IOException("FileChannel read made no progress");
        }

        buffer.flip();
        consumeAvailableBytes(buffer);
        buffer.compact(); // retain trailing bytes not yet forming a complete record
    }

    buffer.flip();
    if (buffer.hasRemaining()) {
        throw new EOFException("Trailing incomplete record");
    }
}

static void consumeAvailableBytes(ByteBuffer buffer) {
    // Parser consumes complete records and leaves incomplete trailing bytes intact.
}
```

`consumeAvailableBytes` is the integration point for the application's parser. The parser must advance `position` by the exact number of bytes consumed; remaining bytes are retained by `compact()`. After EOF, any leftover bytes must be handled per the format: either an incomplete trailing record, or valid trailing data if the format permits.

If a record's maximum size exceeds buffer capacity, the parser needs a mechanism to grow the buffer or read the payload separately. An unboundedly large record cannot fit in a fixed buffer without size limits.

## 5. Reading and Writing at an Absolute Position

`FileChannel` provides overloads accepting an offset:

- `read(destination, position)` reads from byte offset `position`.
- `write(source, position)` writes starting at byte offset `position`.

These operations do not alter the current `channel.position()`, though they still update the buffer's position. Because an operation can complete partially, the caller must advance the offset by the actual number of bytes processed.

```java
static void readFullyAt(
        FileChannel channel,
        ByteBuffer destination,
        long startPosition) throws IOException {
    if (startPosition < 0) {
        throw new IllegalArgumentException("position must be non-negative");
    }

    long position = startPosition;
    while (destination.hasRemaining()) {
        int count = channel.read(destination, position);
        if (count < 0) {
            throw new EOFException("Record is truncated at offset " + position);
        }
        if (count == 0) {
            throw new IOException("Positional read made no progress");
        }
        position = Math.addExact(position, count);
    }
}

static void writeFullyAt(
        FileChannel channel,
        ByteBuffer source,
        long startPosition) throws IOException {
    if (startPosition < 0) {
        throw new IllegalArgumentException("position must be non-negative");
    }

    long position = startPosition;
    while (source.hasRemaining()) {
        int count = channel.write(source, position);
        if (count == 0) {
            throw new IOException("Positional write made no progress");
        }
        position = Math.addExact(position, count);
    }
}
```

Key points to remember:

- The initial offset is an absolute byte position in the file, not an element index or record number.
- After each call, `ByteBuffer.position()` advances automatically; the local offset must also be incremented by the returned byte count.
- Do not advance the offset by `buffer.remaining()` before writing, because the actual byte count written may be smaller.
- Reject negative offsets and use overflow-detecting arithmetic when computing offsets from IDs or record sizes.
- `readFullyAt` treats EOF before reaching the full byte count as a missing/truncated record; if the caller reads an optional region that may be shorter, use an API returning the byte count read instead of turning every EOF into an error.

### Example: Computing a Fixed-Record Offset

If every record has a fixed size, the position of record `recordIndex` can be computed as:

\[
offset = headerSize + recordIndex \times recordSize
\]

In Java, validate the index and check for overflow:

```java
static long recordOffset(long headerSize, long recordIndex, long recordSize) {
    if (headerSize < 0 || recordIndex < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("Invalid record layout");
    }
    return Math.addExact(
        headerSize,
        Math.multiplyExact(recordIndex, recordSize)
    );
}
```

Example of storing a 16-byte record at a specific position:

```java
long offset = recordOffset(32, recordId, 16);
ByteBuffer record = encodeRecord(1, recordId, state);
writeFullyAt(channel, record, offset);
channel.force(true);
```

This example assumes a format with a 32-byte header and 16-byte records. Verify that `recordId` is truly a valid record index rather than an arbitrary business ID. For large files, also check size and offset limits supported by the filesystem/provider.

Reading the record back at the same offset:

```java
ByteBuffer stored = ByteBuffer.allocate(16).order(ByteOrder.BIG_ENDIAN);
readFullyAt(channel, stored, offset);
stored.flip();

int version = stored.getInt();
long id = stored.getLong();
int state = stored.getInt();
```

If the offset lies past EOF or the record region was not completely written, `readFullyAt` throws `EOFException`. When writing at an offset larger than the current size, the file may expand; the contents of the gap between the old EOF and the new offset should not be assumed to be zero bytes across all systems/providers. Explicitly write the layout and initialize data regions if the format requires deterministic values.

## 6. Distinguishing EOF, Partial Read, and No Progress

A proper loop must interpret return values in the operation's context:

| Result | `read` | `write` |
|---|---|---|
| Positive number | Bytes were placed into the buffer | Bytes were taken from the buffer and written via the channel |
| `0` | No bytes read; abnormal for a non-empty buffer on blocking FileChannel | No bytes written; abnormal for a non-empty buffer on blocking FileChannel |
| `-1` | EOF, no more bytes to read | Not a normal return value for `WritableByteChannel.write` |
| Exception | I/O error, closed channel, or other error | I/O error, closed channel, or other error |

EOF is not always an error. When reading a file to the end, EOF is normal termination. When reading a header or payload where the format requires N bytes, EOF before N bytes indicates truncated data.

A value of `0` is also not synonymous with EOF. With non-blocking channels, `0` usually means not currently ready. With a blocking `FileChannel` reading/writing a file, receiving `0` on a non-empty buffer is a no-progress condition requiring explicit handling; avoid an infinite loop.

Do not infinitely retry all exceptions. `ClosedByInterruptException`, `AsynchronousCloseException`, `AccessDeniedException`, or device errors carry distinct meanings. Propagate errors up to the transaction management layer or apply bounded retry policies only to identified transient errors.

## 7. A Completed Write Loop Is Not an Atomic Transaction

The `writeFully` loop only guarantees that the buffer has been fully consumed across `write` calls. It does not guarantee:

- That the file cannot be truncated if the process stops mid-loop.
- That readers will not observe a new record containing only partial bytes.
- That two writers will not overwrite or interleave data at the same offset range.
- That bytes flushed out of the Java buffer reside durably on the storage device.
- That directory metadata or filename changes are durable across power loss.

For an important record, the format can add version, length, and checksum. Readers accept a record only after reading the full length, verifying the checksum, and checking semantics. However, checksums only detect errors; they do not automatically repair records.

Common protection strategies:

1. Write the new version to a temporary file, call `force(true)`, and replace the target file using `ATOMIC_MOVE` if supported by the provider.
2. Write the new record to an append region or new slot, verify completeness, and write a commit marker per a defined protocol.
3. Use a journal/write-ahead log to determine which transactions committed and recover after a crash.
4. Hold locks or writer coordination to prevent two operations from updating the same data region concurrently.
5. Retain old versions or backups long enough to recover if a new record is found invalid.

`FileChannel.force(true)` requests synchronizing file contents and metadata through the OS. Final guarantees still depend on the OS, filesystem, device, and hardware. It does not turn multiple writes into an atomic transaction and does not automatically sync directory metadata on all platforms.

## 8. Concurrency When Using Positional I/O

Positional I/O helps when reading or writing independent regions without modifying the shared channel position. Multiple threads can use different offsets, but that does not automatically make updating a record atomic.

For example, two threads concurrently write a record at offset 128. Both may perform partial writes and then write the rest. The end result can be bytes interleaved from both versions. Even if two threads update different regions, if those regions share an index or checksum, they can still violate application-level invariants.

Coordination options:

- Use `synchronized` or a `Lock` within the JVM if only one process exists and all writers respect a shared lock object.
- Use `FileLock` when inter-process coordination is needed, while testing on the target deployment file store. Locks have platform-dependent semantics and may be advisory.
- Partition offset ranges so each writer owns its own region, followed by a protected index/commit update step.
- Use immutable generations or a journal if readers must see a consistent snapshot.

`FileChannel` allows positional reads/writes without changing the channel's current position, yet buffers remain mutable objects. Never share a single `ByteBuffer` across multiple threads without proper synchronization.

## 9. Testing Completion Loops

Tests should cover both the happy path and mid-operation interruptions:

| Case | Outcome to Verify |
|---|---|
| Write buffer smaller than one write call | Buffer empties, file data is accurate |
| Write spanning multiple calls | Offsets and byte sequence are neither dropped nor duplicated |
| Read full record | Buffer receives all bytes and parser reads fields accurately |
| EOF before full record | Reports truncated record; never returns a partial record as valid |
| EOF at record boundary | Handled according to end-of-file rules |
| Buffer has incomplete trailing data | `compact()` retains trailing bytes to join with next read |
| Negative offset or arithmetic overflow | Rejected before I/O |
| Writer interrupted mid-record | Recovery does not publish incomplete record |
| Two writers on the same offset range | Locking or conflict rules prevent interleaved data |
| Channel closed or thread interrupted | Error propagates properly, no infinite retry |

To deliberately test partial I/O, wrap a mock channel that accepts only a small maximum number of bytes per call. That way, the test does not depend on whether the OS happens to return a partial result on a small file. With real `FileChannel`, add integration tests for offsets, EOF, force, and file store behavior.

## 10. Read/Write Loop Checklist

- Is the buffer in the right `flip`, `clear`, or `compact` state?
- Is the termination condition based on `hasRemaining()` or context-appropriate EOF?
- Does the code handle partial results by looping?
- Does it detect `0`-byte progress to prevent busy loops?
- When reading fixed records, is EOF before full byte count treated as missing data?
- In positional I/O, is the offset incremented by the exact bytes actually read/written?
- Are negative offsets, lengths, and overflow validated before access?
- Are format byte order, version, and framing defined?
- Is locking used when multiple writers can update the same data region?
- Is completing the write loop distinguished from durable sync and transactional commit?
- Have partial I/O, EOF, crashes, and retries been tested on the deployment platform?

## Conclusion

`FileChannel.read` and `write` may process fewer bytes than remain in the buffer. The proper implementation tracks `ByteBuffer.hasRemaining()`, loops until complete, distinguishes EOF from missing data, and avoids zero-progress loops. With positional I/O, callers must advance the offset by actual bytes processed; the channel's current position remains untouched while the buffer advances. Ultimately, completion loops only ensure full byte transfer through the API. Atomicity, concurrency, durability, and recovery still require a dedicated storage protocol.

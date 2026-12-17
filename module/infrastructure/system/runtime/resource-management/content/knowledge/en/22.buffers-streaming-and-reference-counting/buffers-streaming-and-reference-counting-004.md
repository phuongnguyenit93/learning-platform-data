# ByteBuffer position, limit, capacity, and Reuse Lifecycle

## 1. ByteBuffer Is a Stateful Memory Region

Java NIO ByteBuffer provides a fixed-size byte memory region along with state pointers to read, write, and pass data across processing steps. Buffers are commonly used with SocketChannel, FileChannel, AsynchronousFileChannel, protocol parsers, codecs, and streaming pipelines.

Three properties must be clearly understood:

- capacity: the total number of bytes the buffer can hold; this value is fixed after creation.
- limit: the current boundary beyond which read/write operations may not pass.
- position: the next index to be read or written.

In addition, a buffer has an optional mark to remember a position and return to it later.

In the RUNTIME_RESOURCE_MANAGEMENT module, ByteBuffer relates directly to heap, direct memory, sockets, file I/O, and non-JDBC pools. Using a buffer in the wrong state can drop bytes, read stale data, write incomplete data, or retain memory regions longer than necessary.

This lesson explains position/limit/capacity invariants, read/write state transitions, flip/clear/rewind/compact/mark, relative and absolute operations, partial I/O, buffer views, pool reuse, and lifecycle testing.

## 2. Three Invariants of ByteBuffer

For any valid ByteBuffer:

    0 <= position <= limit <= capacity

These three values are tightly coupled:

- capacity never changes after the buffer is created.
- limit cannot exceed capacity.
- position cannot exceed limit.
- remaining equals limit minus position.
- hasRemaining() returns true when position is less than limit.

Example:

    ByteBuffer buffer = ByteBuffer.allocate(16);

Immediately after creation:

| Property | Value |
|---|---:|
| capacity | 16 |
| limit | 16 |
| position | 0 |
| remaining | 16 |

The buffer can currently accept up to 16 bytes via relative write operations.

After writing 5 bytes:

    buffer.put(new byte[] { 10, 20, 30, 40, 50 });

State becomes:

| Property | Value |
|---|---:|
| capacity | 16 |
| limit | 16 |
| position | 5 |
| remaining | 11 |

Position is the next index to write. It is neither the count of bytes read from a channel nor the remaining space across the entire unflipped buffer.

## 3. Capacity Is a Fixed Size

capacity defines the buffer's maximum storage. ByteBuffer.allocate(1024) creates a heap buffer with a 1024-byte capacity; ByteBuffer.allocateDirect(1024) creates a direct buffer with the same capacity, though its memory is allocated off-heap per the JVM implementation.

You cannot grow the capacity of an existing ByteBuffer. If a larger region is needed, you must allocate a new buffer and copy the data to keep, or use a chunked buffer strategy.

Avoid sizing capacity to unbounded payload sizes. Under high concurrency, approximate total memory is active buffer count times capacity, plus overhead and other memory regions.

For example, 500 requests each holding a 1 MiB direct buffer can retain around 500 MiB of direct memory, excluding TLS, socket buffers, heap objects, and other native allocations.

### 3.1. Choosing Capacity by Workload

Small buffers increase read/write calls and syscalls; oversized buffers increase memory footprint and cache pressure. Select size by benchmarking realistic workloads, considering:
- Typical frame or record sizes.
- Target throughput and latency.
- Concurrent operation count.
- Heap/direct memory budget.
- Batch sizes and downstream processing.
- Maximum payload limits.

For large payloads, chunked processing is usually safer than allocating a single buffer for the entire payload.

## 4. Limit Is the Current Operation Boundary

limit defines the buffer region currently permitted for reading or writing. It may be smaller than capacity.

Example:

    ByteBuffer buffer = ByteBuffer.allocate(16);
    buffer.limit(8);

The buffer still has capacity 16, but only the first 8 bytes belong to the current operational region. Relative get/put operations cannot cross limit.

Setting limit below position clamps position down to limit. A mark located beyond limit is discarded.

Limit typically changes when transitioning between write mode and read mode:
- When writing data into a buffer, limit usually equals capacity.
- When preparing to read newly written data, flip() sets limit to the current position.

Limit does not indicate total payload size; it is only the boundary of the current operation pass.

## 5. Position Is the Pointer for the Next Operation

Relative operations use the current position and advance position automatically upon success.

Example:

    ByteBuffer buffer = ByteBuffer.allocate(8);
    buffer.put((byte) 7);
    buffer.put((byte) 9);

After two puts, position is 2. Calling get() immediately would read starting at position 2, not re-read the byte at index 0.

A relative get/put throws BufferUnderflowException or BufferOverflowException if remaining is insufficient.

Position lets pipelines advance sequentially through data without manually tracking offsets after each operation. However, you must switch modes properly before changing from writing to reading.

## 6. Write Mode and Read Mode

Write mode means the buffer is receiving data. Applications typically write via put() or channel.read(buffer). Position advances by the number of bytes written into the buffer.

Read mode means the buffer is supplying data. Applications typically read via get() or channel.write(buffer). Position advances by the number of bytes consumed.

The same ByteBuffer serves both directions; flip(), clear(), and compact() transition state between stages.

### 6.1. Write Mode

A newly created buffer starts in a state ready for writing:

    ByteBuffer buffer = ByteBuffer.allocate(32);
    buffer.put(header);
    buffer.put(payload);

Position reflects how many bytes have been inserted. Limit normally equals capacity.

### 6.2. Switching to Read Mode

After finishing writes, call:

    buffer.flip();

flip() sets limit to the current position, resets position to 0, and clears the mark. Now the buffer permits reading only the newly written region.

### 6.3. Finishing Reads and Preparing to Write Again

Once all data has been consumed, call:

    buffer.clear();

clear() sets position to 0 and limit to capacity. The buffer is ready to accept new data.

clear() does not erase old byte contents. It only resets position/limit/mark metadata.

## 7. flip(): Finish Writing, Start Reading

flip() is the most common operation when transitioning a buffer from write mode to read mode.

Before flip:
- position is the count of written bytes.
- limit is usually capacity.

After flip:
- position is 0.
- limit equals the old position.
- remaining equals the count of written bytes.

Example:

    ByteBuffer buffer = ByteBuffer.allocate(8);
    buffer.put(new byte[] { 1, 2, 3 });
    buffer.flip();

State after flip is position 0, limit 3, capacity 8. Subsequent get() calls read only the first three bytes.

If you forget flip(), limit remains capacity and position remains at the end of written data. Calling get() can read unwritten regions instead of actual payload, or return stale leftover bytes in the buffer.

Do not call flip() multiple times consecutively without intervening writes. A second flip sets limit to the current position—typically 0 after the first flip—making data appear to vanish.

## 8. clear(): Reset State, Do Not Erase Data

clear() sets:

    position = 0
    limit = capacity
    mark = undefined

It does not write zeros into memory and does not free the buffer. Old bytes remain in backing storage.

This matters when buffers are reused across requests:
- If code reads only up to limit, old bytes beyond limit are not read via relative get.
- If code uses absolute access, slices, duplicates, or passes the memory region to native code, stale data remains observable.
- If the buffer held secrets, clear() is not zeroization.

If security policy mandates erasing data, overwrite the memory region before returning the buffer to the pool. For direct buffers, zeroing must happen while the buffer and views remain valid.

## 9. rewind(): Re-Read from the Start Within the Same Read Limit

rewind() sets position to 0 and clears mark, while preserving limit.

Use it when you want to re-read the same data region without changing boundaries:

    buffer.flip();
    consume(buffer);

    buffer.rewind();
    consumeAgain(buffer);

Unlike clear(), rewind() does not reset limit to capacity. It is meant for re-reading prepared data, not starting a fresh write pass.

## 10. compact(): Keep Unprocessed Bytes and Make Room for More Writes

compact() is useful when a buffer may hold an incomplete partial record at the end.

Before compact:
- The buffer is in read mode.
- Unread data sits between position and limit.

compact() copies remaining bytes to the beginning of the buffer, sets position to the count of remaining bytes, sets limit to capacity, and discards mark.

Example:

    ByteBuffer buffer = ByteBuffer.allocate(16);
    buffer.put(new byte[] { 1, 2, 3, 4, 5, 6 });
    buffer.flip();

    buffer.get();
    buffer.get();

    buffer.compact();

After reading the first two bytes, the remaining four bytes shift to the start of the buffer. Position is 4, limit is 16. The application can write more data starting at position 4 while preserving the four unprocessed bytes.

### 10.1. When to Use compact Instead of clear?

- Use clear() when all current bytes have been consumed or need not be kept.
- Use compact() when unread bytes remain and additional trailing data must be received.

Calling clear() while unread bytes remain drops that data from the active region and can lose part of a frame or record.

### 10.2. compact() Has Copying Cost

compact() moves remaining bytes inside backing storage. If a buffer frequently retains large leftovers, this operation can cost CPU and memory bandwidth.

For protocol parsers, keep leftovers small by bounding frame sizes and processing early. If many large frames must be handled, consider an incremental parser or a ring-buffer structure.

## 11. mark() and reset()

mark() records the current position. reset() returns position to the most recent mark.

    buffer.mark();
    inspectHeader(buffer);

    buffer.reset();
    parseHeaderAgain(buffer);

Mark is only a temporary restore point, not a data snapshot. If position is moved below mark or limit changes make mark invalid, the mark is discarded. Calling flip(), clear(), rewind(), and compact() also discards mark.

Calling reset() when mark is invalid throws InvalidMarkException.

Do not use mark/reset as a rollback mechanism for complex parsers if the parser mutates external state outside the buffer. Mark restores only position, not other objects or side effects.

## 12. Relative Access and Absolute Access

Relative access uses the current position and updates position:

    byte first = buffer.get();
    buffer.put((byte) 42);

Absolute access specifies an explicit index and leaves position unchanged:

    byte value = buffer.get(3);
    buffer.put(3, (byte) 42);

Absolute indices must still fall within the limit-bounded region, not merely capacity. Out-of-bounds indices throw IndexOutOfBoundsException.

Absolute access is helpful for reading fixed-offset headers or patching a field without disturbing the current read cursor. However, multiple threads writing to the same backing storage via absolute access can still race.

## 13. Reading from a Channel: clear, read, flip, consume

With FileChannel or SocketChannel, read(buffer) transfers bytes from the channel into the buffer and advances position by the number of bytes received.

Simple cycle:

    ByteBuffer buffer = ByteBuffer.allocate(8192);

    int count = channel.read(buffer);
    if (count == -1) {
        handleEndOfStream();
    } else {
        buffer.flip();
        while (buffer.hasRemaining()) {
            processByte(buffer.get());
        }
        buffer.clear();
    }

This illustrates the case where all buffered data is fully processed. With non-blocking channels, read() returning 0 means no bytes are currently available; exit the loop and await OP_READ from the selector instead of spinning on read.

### 13.1. Never Assume One Read Fills the Buffer

A single read may receive fewer bytes than capacity. TCP is a byte stream and does not preserve message boundaries. One read may return:
- Part of a header.
- A header and part of a body.
- Multiple consecutive frames.
- Zero bytes during a non-blocking read.

Parsers must accumulate enough bytes to process one protocol unit while preserving leftovers using compact().

### 13.2. EOF with Data Remaining in the Buffer

If read() returns -1, the channel has signaled EOF. Yet the buffer may still contain previously read bytes. Process remaining data in the buffer before shutting down the parser, and only then handle EOF or truncated frames per protocol.

Never discard remaining data merely because the final read returned -1.

## 14. Incremental Parser Example Using compact()

A parser reading frames with a 4-byte length header can process incrementally across reads:

    ByteBuffer buffer = ByteBuffer.allocate(64 * 1024);
    buffer.order(ByteOrder.BIG_ENDIAN); // Match the byte order specified by the protocol.

    // Invoked when selector signals OP_READ; buffer is in write mode.
    int count = channel.read(buffer);
    if (count == -1) {
        buffer.flip();
        processCompleteFrames(buffer);
        if (buffer.hasRemaining()) {
            throw new EOFException("Truncated frame at end of stream");
        }
        return;
    }
    if (count == 0) {
        return; // Preserve buffer state and wait for next OP_READ.
    }

    buffer.flip();

    while (buffer.remaining() >= 4) {
        buffer.mark();
        int payloadLength = buffer.getInt();

        if (payloadLength < 0 || payloadLength > MAX_FRAME_SIZE) {
            throw new IOException("Invalid frame length");
        }

        if (buffer.remaining() < payloadLength) {
            buffer.reset();
            break;
        }

        processFrame(buffer, payloadLength);
    }

    buffer.compact();

This is an illustrative skeleton executing inside a callback when the selector signals OP_READ. processFrame must consume exactly payloadLength bytes; processCompleteFrames must parse any complete frames remaining when EOF arrives. If the parser reads the header without enough payload bytes, reset() restores position to the start of the header and compact() preserves the entire incomplete frame for the next read. With a fixed buffer, MAX_FRAME_SIZE must not exceed capacity minus the 4-byte header; if frames can be larger, a bounded buffer-growth strategy or dedicated chunked parser is required, otherwise the buffer can fill with no space left to receive the rest of the frame. When read() returns 0, preserve buffer state and return to the selector awaiting OP_READ instead of immediately retrying read.

In production code, handle mid-frame EOF, non-blocking read returning 0, frame length overflow, and payload limits. Never allocate unbounded buffers based on peer-supplied lengths.

## 15. Writing to a Channel: flip and Handle Partial Writes

Channel.write(buffer) reads bytes from the buffer and advances position by the number of bytes written. A single write is not guaranteed to write all remaining bytes.

Example with a blocking channel:

    buffer.flip();
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
    buffer.clear();

With a non-blocking SocketChannel, write can write partially or return 0. Retain the remainder and register/wait for OP_WRITE:

    buffer.flip();
    int written = channel.write(buffer);

    if (buffer.hasRemaining()) {
        registerWriteInterest(channel);
    } else {
        buffer.clear();
    }

When notified writable, continue writing from the current position. Call clear() only after all bytes are written or when policy drops the remainder.

### 15.1. compact() When Appending More Data

If a buffer holds unwritten bytes and the producer needs to append new data, compact() moves unwritten bytes to the front and sets position right after them for further writes.

Never overwrite remaining bytes before the channel finishes consuming them. That is a common cause of truncated or interleaved messages.

## 16. Slice, Duplicate, and Read-Only Views

ByteBuffer can create views operating on the same backing storage:

- slice(): creates a new buffer starting at the original buffer's current position with capacity equal to the original buffer's remaining.
- duplicate(): creates a new buffer with matching contents, position, limit, capacity, and mark at creation time.
- asReadOnlyBuffer(): creates a view that forbids writes through that view.

Views maintain independent position/limit states, yet typically share backing storage and byte contents with the original buffer.

### 16.1. Slice Does Not Copy Data

Example:

    buffer.position(4);
    buffer.limit(12);

    ByteBuffer slice = buffer.slice();

Slice has capacity 8, and index 0 of the slice maps to index 4 of the original buffer. Writing into the slice alters memory seen by the original buffer.

If the original buffer is returned to a pool while the slice is still in use, a new borrower can overwrite data the slice is reading.

### 16.2. Duplicate Is Not an Independent Copy

duplicate() creates separate pointer state, yet byte storage remains shared. Advancing the duplicate's position does not alter the original buffer's position; mutating bytes through the duplicate is visible through the original buffer.

Do not treat duplicate() as copying a payload to hand off ownership to another thread.

### 16.3. Read-Only Views Do Not Guarantee Immutable Data

A read-only buffer prevents writing through that specific view. However, the original buffer or another writable view can still modify backing storage. If an immutable snapshot is needed, copy the data into consumer-owned storage or guarantee the owner does not mutate during reading.

### 16.4. View Byte Order

When reading multi-byte fields like short, int, or long, set ByteOrder explicitly on the buffer/view used for parsing. Do not assume all views or code paths share the same byte order.

## 17. Heap ByteBuffers and Direct ByteBuffers

ByteBuffer.allocate() creates a buffer backed by a byte array on the heap. It is convenient, easy to inspect, and usually fits application data processing.

ByteBuffer.allocateDirect() requests direct memory, typically residing off-heap. Direct buffers can cut some copies in native I/O depending on the JVM, OS, and driver, though they do not guarantee zero-copy across an entire pipeline.

Comparison:

| Characteristic | Heap buffer | Direct buffer |
|---|---|---|
| Backing storage | Heap byte array | Direct/native memory region |
| array() access | Usually available | Not directly supported |
| Allocation cost | Usually lower | Usually higher |
| Reclamation | Governed by GC | Governed by JVM direct memory management |
| Best fit | Short-lived buffers, application processing | I/O needing direct memory, reused pools |
| Risk | Heap pressure | Native/direct memory pressure |

Direct buffers are not free and are not freed immediately when calling clear(). clear() only modifies state. ByteBuffer has no portable close API to release direct memory immediately; pools should drop all references when resources are no longer needed, cap total direct buffer capacity, and monitor direct memory/RSS. When native memory is reclaimed depends on JVM management mechanisms.

## 18. Buffer Reuse Lifecycle in a Pool

A pooled buffer should follow a clear lifecycle:

    IDLE
      |
      | borrow
      v
    LEASED
      |
      | operation completes
      v
    RESETTING
      |
      +---- reset/validate succeeds ---> IDLE
      |
      +---- error or unsafe -----------> DESTROYED

On borrow:
- Grant an exclusive lease.
- Put the buffer in a defined state, typically position 0 and limit equal to capacity.
- Set byte order if required by the API.
- Ensure no stale borrower or stale view remains active.

On return:
- Wait for all reads/writes/callbacks using the buffer to finish.
- Erase sensitive data if policy requires.
- Reset position/limit/mark.
- Verify the buffer is still valid and not held by another operation.
- Return exactly once; if state is indeterminate, discard/destroy it.

### 18.1. clear() Is Usually a Reset Step, Not Full Cleanup

clear() does not:
- Zero byte contents.
- Free direct memory.
- Invalidate created slices/duplicates.
- Wait for running callbacks.
- Detect stale references.
- Guarantee the buffer is unused by another thread.

Thus, state reset is only part of returning a buffer. Ownership and completion must be verified beforehand.

### 18.2. Do Not Let Views Escape the Lease

If code creates a slice or duplicate and passes it to an async consumer, the lease must remain alive until that consumer finishes. Never return the original buffer while a view is still in use because views share memory.

If the consumer needs to retain data longer, copy it into a consumer-owned buffer or transfer ownership of the entire lease per contract.

## 19. Thread Safety and Ownership

ByteBuffer is not thread-safe. Multiple threads must not concurrently alter position/limit or write to shared backing storage without synchronization and an explicit contract.

Even if two threads use duplicate() with separate positions, they can still write to the same memory region. Independent pointer state does not mean independent data.

Principles:
- One borrower owns a buffer per lease by default.
- Transfer buffers across threads only via explicit ownership handoff.
- Never return a buffer while another thread/callback still uses it.
- If sharing read-only, ensure backing storage stays unmutated throughout reads.
- Use copying or synchronization if multiple writers are needed.
- Do not ignore data races simply because ByteBuffer is a Java object.

## 20. Common Mistakes When Managing position, limit, and capacity

1. Forgetting flip() after writing and reading unwritten memory regions.
2. Calling flip() twice, dropping limit to 0.
3. Calling clear() while unprocessed bytes remain.
4. Using rewind() as if it resets limit to capacity.
5. Confusing capacity with current valid byte count.
6. Thinking clear() erases buffer contents.
7. Assuming a single channel.read() or write() processes all data.
8. Ignoring read() returning -1 or 0.
9. Failing to preserve incomplete frames using compact().
10. Overwriting remaining bytes after a partial write.
11. Using an absolute index past limit.
12. Calling mark/reset after an operation discarded the mark.
13. Thinking slice()/duplicate() copies byte storage.
14. Returning a buffer to the pool while views remain active.
15. Letting multiple threads write to the same buffer without ownership.
16. Using direct buffers unboundedly while monitoring only heap.
17. Thinking a read-only view makes backing storage immutable.
18. Failing to clear sensitive data before reuse when policy requires.

## 21. Testing ByteBuffer State and Reuse Lifecycle

Unit tests should assert state after every step:

| Operation | Position | Limit | Capacity |
|---|---:|---:|---:|
| allocate(8) | 0 | 8 | 8 |
| put 3 bytes | 3 | 8 | 8 |
| flip() | 0 | 3 | 8 |
| get 1 byte | 1 | 3 | 8 |
| compact() | 2 | 8 | 8 |
| clear() | 0 | 8 | 8 |

In the compact example, after flip there are 3 valid bytes; getting one byte leaves 2 bytes, and compact shifts those two bytes to the start of the buffer.

Required tests:
- Invariant position <= limit <= capacity after every operation.
- BufferOverflowException and BufferUnderflowException when exceeding bounds.
- Mark/reset and InvalidMarkException.
- Partial channel read/write.
- Mid-frame EOF and read returning 0 on non-blocking channels.
- compact preserving unprocessed bytes.
- slice/duplicate sharing contents while maintaining independent state.
- Read-only views rejecting writes.
- Pool resetting state before the next borrow.
- Use-after-return and double-return checks in debug leases.
- Direct buffer capacity budget and cleanup on pool shutdown.
- Sensitive bytes zeroed prior to reuse per policy.

### 21.1. Reuse Test with a Small Pool

Use a pool of one or two buffers. Borrow, write payload A, return, then borrow again and write payload B. Verify:
- position/limit state is properly reset.
- Borrower B's parser never reads bytes beyond limit.
- If policy requires zeroization, old bytes are overwritten.
- Borrower A no longer holds access to the buffer or old views.
- No two active leases ever receive the same buffer identity.

### 21.2. Repeatable Partial I/O Tests

Use test channels or non-blocking channels to simulate reads/writes that process only part of the data. Verify the parser preserves incomplete frames, the writer resumes from current position, and clear is not called before remaining hits 0.

Never use Thread.sleep() to guess channel readiness. Use selectors, latches, or fake channels controlling exact byte counts per read/write.

## 22. Design and Operations Checklist

Before deploying ByteBuffers or buffer pools to production, confirm:

- Capacity is sized for payloads and concurrency budgets.
- Code enforces invariant 0 <= position <= limit <= capacity.
- Every write/read transition uses flip/clear/compact properly.
- clear() is not mistaken for zeroization or freeing.
- Partial reads/writes and EOF are handled.
- Unprocessed bytes are preserved via compact or a suitable incremental structure.
- Mark/reset is used only for position rollback within valid bounds.
- Absolute accesses never exceed limit.
- Slice/duplicate/read-only views are treated as aliases to backing storage.
- Byte order is set explicitly when parsing multi-byte fields.
- Direct memory has dedicated bounds and metrics.
- Buffers have a single owner per lease.
- Buffers are not returned while callbacks or views remain active.
- State is reset and sensitive data cleared per policy.
- Corrupted buffers or indeterminate states are evicted from the pool.
- Tests cover partial I/O, reuse, stale views, races, and shutdown.

position, limit, and capacity describe three distinct aspects of the same memory region: the next operation index, the current operational boundary, and maximum size. flip(), clear(), rewind(), and compact() only alter state; they do not erase bytes, free memory, or terminate ownership. When reusing buffers, enforce exclusive leases, drain all views and operations before return, reset state per contract, and bound total heap/direct memory under concurrency.

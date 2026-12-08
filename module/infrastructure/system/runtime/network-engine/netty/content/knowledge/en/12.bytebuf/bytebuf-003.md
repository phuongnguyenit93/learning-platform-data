# readableBytes, writableBytes, and the Valid Data Region

In module **`RUNTIME_NETWORK_ENGINE_NETTY`**, learners build asynchronous clients and servers using Netty; understand `EventLoop`, `Channel`, pipelines, handlers, codecs, and TCP/UDP; and practice `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel`, and avoiding event-loop blocking. In the **ByteBuf** chapter, reading the right data and writing to the right position does not start with a memory allocation call—it starts with the **index model**.

Two frequently encountered methods are **`readableBytes()`** and **`writableBytes()`**. They describe the **lengths of logical regions** inside a `ByteBuf`, not the total byte count of a TCP message, not the remaining RAM in the JVM, and not proof that every byte in the buffer already holds valid data. If misunderstood, an application can easily read unwritten regions, miss incomplete frames, corrupt the protocol, or accidentally send stale memory over the network.

This article focuses on the relationship among `readerIndex`, `writerIndex`, `capacity`, `maxCapacity`, and meaningful byte ranges; and from there connects to decoders, outbound writes, ownership, and practical testing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the invariant `0 <= readerIndex <= writerIndex <= capacity <= maxCapacity` of an accessible `ByteBuf`.
2. Calculate `readableBytes() = writerIndex - readerIndex` and `writableBytes() = capacity - writerIndex` accurately.
3. Identify the consumed region, readable region, and writable region in a buffer using an index diagram.
4. Distinguish index-advancing `read*()/write*()` from absolute-index `get*()/set*()`.
5. Understand `isReadable()`, `isWritable()`, `ensureWritable(...)`, `clear()`, `discardReadBytes()`, `capacity()`, and `maxCapacity()`.
6. Know why you must never use `capacity()` instead of `readableBytes()` to determine the payload size to send or decode.
7. Write a decoder handling fragmented TCP via `ByteToMessageDecoder`, validating header/payload completeness, and maintaining proper `ByteBuf` ownership.
8. Observe states with Java code, test with `EmbeddedChannel`, and apply this knowledge to TCP/UDP, TLS, and backpressure.

## 2. Why Does Netty Use ByteBuf Instead of Just byte[]?

`ByteBuf` is an abstraction for manipulating binary data with **independent read/write indices**, selectable heap/direct storage, allocation mechanisms, and I/O-friendly APIs. In standard Java NIO, `ByteBuffer` relies on `position`, `limit`, and `flip()/compact()`. Netty provides an interface suited for read/write pipelines and capable of using buffers allocated from a `ByteBufAllocator`.

A networking example: a TCP client sends **"HELLO"** (5 bytes). The server uses a `ByteBuf` with a 16-byte capacity. Just because the server allocated a 16-byte buffer **does not mean** all 16 bytes belong to the request.

- **Capacity**: the addressable region of the current buffer, e.g., 16 bytes.
- **Writer index**: the end of the region placed into the logical data stream, e.g., 5.
- **Reader index**: the position of the next byte to be consumed by sequential reads, e.g., 0.
- **Readable bytes**: 5 bytes, matching the exact unread payload size.
- **Writable bytes**: 11 bytes, the region available for further writes without growing capacity.

Crucial principle: **valid network data must be determined by the protocol and the `ByteBuf`'s readable region, not merely by the allocated memory region**.

## 3. Four Numbers Defining ByteBuf State

For a still-valid `ByteBuf`, the index model normally satisfies:

```text
0 <= readerIndex <= writerIndex <= capacity <= maxCapacity

readableBytes() = writerIndex - readerIndex
writableBytes() = capacity - writerIndex
maxWritableBytes() = maxCapacity - writerIndex
```

Where:

| Concept | Meaning |
|---|---|
| `readerIndex()` | Index of the **next** byte to be read by sequential read APIs, 0-based |
| `writerIndex()` | Index **immediately after the last byte** written into the logical data region |
| `capacity()` | Number of bytes the buffer currently holds under its current configuration |
| `maxCapacity()` | Maximum capacity limit to which the buffer is permitted to grow |
| `readableBytes()` | Number of bytes in `[readerIndex, writerIndex)` |
| `writableBytes()` | Number of bytes in `[writerIndex, capacity)` |
| `maxWritableBytes()` | Number of bytes expandable for writing up to `maxCapacity` |
| `isReadable()` | Whether at least one byte can be read in the current readable region |
| `isReadable(n)` | Whether at least `n` bytes are readable |
| `isWritable()` | Whether at least one byte can be written **immediately within current capacity** |
| `isWritable(n)` | Whether at least `n` bytes exist in the current writable region |

**The notation `[a, b)`** means starting at offset `a` and **excluding** offset `b`. The length of this region is exactly `b - a`. `writerIndex` is the **right boundary**, not the position of the last data byte.

In practice, certain implementations have specialized storage structures, yet Netty's index checks and common APIs maintain a consistent logical interpretation.

## 4. Diagram of the Three Data Regions

Suppose `capacity = 12`, `readerIndex = 3`, `writerIndex = 8`:

```text
Byte offset:    0   1   2 | 3   4   5   6   7 | 8   9  10  11
              +-----------+-------------------+----------------+
              | Consumed  | Unread            | Writable       |
              |           | (readable)        |                |
              +-----------+-------------------+----------------+
              0        readerIndex=3      writerIndex=8    capacity=12

Consumed region: [0, 3)    -> 3 bytes
Readable region: [3, 8)    -> 5 bytes
Writable region: [8, 12)   -> 4 bytes
```

Readable: `8 - 3 = 5` bytes. Immediately writable without expansion: `12 - 8 = 4` bytes.

**The consumed region `[0, readerIndex)`** may still contain previously written bytes. `readByte()` only advances `readerIndex` and **does not necessarily clear physical contents**. They simply no longer belong to the buffer's **unread byte stream**.

**The writable region `[writerIndex, capacity)`** is future storage capacity, **not valid payload**. Memory here may hold stale data or allocation-dependent uninitialized values; it must never be read or sent as protocol content that has not been properly written and published.

**The readable region `[readerIndex, writerIndex)`** holds logical bytes that the caller can process next. However, they are only meaningful **according to the protocol** after verifying complete frame structure, length, and content. Having 20 readable bytes does not prove a 100-byte message is complete.

### Why Can a Buffer Have a Read Region Yet Still Have Small writableBytes?

When reading, `readerIndex` increases while `writerIndex` stays unchanged:

```text
Before read: reader=0, writer=8, capacity=12  -> writable=4
After read 3: reader=3, writer=8, capacity=12 -> writable=4
```

Reading three bytes **does not automatically increase `writableBytes`**. The consumed region at the front of the buffer does not turn into writable space at the end until you explicitly compact using `discardReadBytes()`, `clear()` (when discarding all data is permitted), or change buffer layout.

## 5. Operation State Transition Table

Given an initial buffer with `readerIndex=0`, `writerIndex=0`, and `capacity=8`:

| Operation | readerIndex | writerIndex | readableBytes | writableBytes |
|---|---:|---:|---:|---:|
| Newly created, capacity = 8 | 0 | 0 | 0 | 8 |
| `writeByte('A')` | 0 | 1 | 1 | 7 |
| `writeBytes({'B','C','D'})` | 0 | 4 | 4 | 4 |
| `readByte()` | 1 | 4 | 3 | 4 |
| `getByte(2)` | 1 | 4 | 3 | 4 |
| `setByte(2,'X')` | 1 | 4 | 3 | 4 |
| `writeByte('E')` | 1 | 5 | 4 | 3 |
| `discardReadBytes()` | 0 | 4 | 4 | 4 |
| `clear()` | 0 | 0 | 0 | 8 |

Notice after `discardReadBytes()`: the buffer shifts the four unread bytes to the beginning, so `readerIndex` becomes 0 and `writerIndex` becomes 4. The table assumes `capacity` stays constant and no derived views need protection.

At every point, the invariants should hold:

```java
assert 0 <= buf.readerIndex();
assert buf.readerIndex() <= buf.writerIndex();
assert buf.writerIndex() <= buf.capacity();
assert buf.capacity() <= buf.maxCapacity();
assert buf.readableBytes() ==
       buf.writerIndex() - buf.readerIndex();
assert buf.writableBytes() ==
       buf.capacity() - buf.writerIndex();
```

In Java, `assert` expressions only run when assertions are enabled (`-ea`). In applications handling external data, **never use `assert` as the sole security validation step**; check lengths with explicit conditionals and raise appropriate protocol errors.

## 6. Complete Java Example: Observing Each Index

This code uses the Netty 4.1.x API and requires no network connection. Run it in a project with the appropriate Netty dependency added. Save as `ByteBufIndexWalkthrough.java`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

import java.nio.charset.StandardCharsets;

public final class ByteBufIndexWalkthrough {
    private ByteBufIndexWalkthrough() {}

    private static void show(String step, ByteBuf b) {
        System.out.printf(
            "%s: reader=%d writer=%d capacity=%d max=%d " +
            "readable=%d writable=%d%n",
            step,
            b.readerIndex(), b.writerIndex(),
            b.capacity(), b.maxCapacity(),
            b.readableBytes(), b.writableBytes()
        );
    }

    public static void main(String[] args) {
        ByteBuf buf = Unpooled.buffer(8, 32);

        try {
            show("new", buf); // reader=0, writer=0, capacity=8

            buf.writeBytes("ABCD".getBytes(StandardCharsets.US_ASCII));
            show("write ABCD", buf); // readable=4

            byte a = buf.readByte();
            System.out.println("read = " + (char) a);
            show("read A", buf); // reader=1; writer=4

            byte peek = buf.getByte(buf.readerIndex());
            System.out.println("peek = " + (char) peek);
            show("get next", buf); // indices unchanged

            buf.discardReadBytes();
            show("discard", buf); // reader=0, writer=3

            // Retain "BCD" within the readable region.
            byte[] snapshot = new byte[buf.readableBytes()];
            buf.getBytes(buf.readerIndex(), snapshot);
            System.out.println(
                "remaining = " +
                new String(snapshot, StandardCharsets.US_ASCII)
            );

            // Request writable space for 12 more bytes; capacity may grow.
            buf.ensureWritable(12);
            show("ensureWritable(12)", buf);

            // clear only resets both indices, does not wipe memory.
            buf.clear();
            show("clear", buf);
        } finally {
            buf.release(); // Unpooled buffers also have an ownership lifecycle.
        }
    }
}
```

Key observations:

- After `writeBytes("ABCD")`: `reader=0`, `writer=4`, `readable=4`, `writable=4`.
- After `readByte()`: `reader=1`, `writer=4`, `readable=3`, `writable=4`. Byte `A` is not erased automatically.
- `getByte(readerIndex)` reads `B` **without** advancing the reader index.
- After `discardReadBytes()`: `BCD` is compacted to the front; `reader=0`, `writer=3`.
- `ensureWritable(12)` requests at least 12 writable bytes, which may increase `capacity`, but **does not** alter the writer index or create 12 bytes of new payload. Never assume the exact new capacity value because allocator strategies vary.
- `clear()` only resets `readerIndex` and `writerIndex` to 0. To erase sensitive data, deliberate memory wiping and a suitable security policy are required; **`clear` does not zero-fill**.
- `release()` is called in the `finally` block because the demo owns the buffer. Never use a buffer after it has been released.

## 7. `read*` and `get*`: Two Ways to Read, Two Different Effects

Netty provides sequential read APIs and absolute-position read APIs.

### Sequential Read: `readByte()`, `readInt()`, `readBytes(...)`

```java
ByteBuf b = Unpooled.buffer();
try {
    b.writeByte(0x12);
    b.writeByte(0x34);

    int first = b.readUnsignedByte();  // 0x12, readerIndex increases by 1
    int second = b.readUnsignedByte(); // 0x34, readerIndex increases by 1

    // All payload in the readable region has been consumed.
    if (b.isReadable()) {
        throw new AssertionError("Unexpected remaining data");
    }
} finally {
    b.release();
}
```

`readByte()`/`readUnsignedByte()` advances `readerIndex` by one byte if sufficient data exists. `readInt()` requires four bytes and advances by four if successful. Sequential read methods **check readable region bounds**; when data is insufficient, they may throw `IndexOutOfBoundsException`.

### Absolute Read: `getByte(index)`, `getInt(index)`, `getBytes(index,...)`

```java
int index = buf.readerIndex();
if (buf.readableBytes() >= Integer.BYTES) {
    int length = buf.getInt(index);
    // readerIndex unchanged.
}
```

This is very useful when you need to **peek at the header** of a TCP frame without knowing whether the payload has arrived yet. You read the length at the current position **without marking the header as consumed**, and only advance the index once a complete frame is available.

**Distinguish logical bounds from API bounds:** `getByte(index)` belongs to absolute access and generally validates `index` against **`capacity`**, not necessarily just the readable region. Thus code could access a byte past `writerIndex` if the index is still within `capacity`. That **does not make that byte valid protocol content**.

To check payload at the API level:

```java
int unread = buf.readableBytes();
if (unread < neededBytes) {
    return; // Insufficient content yet.
}
```

If `neededBytes` comes from untrusted input, check that it is non-negative, within protocol limits, and will not cause integer overflow before using it.

## 8. `write*` and `set*`: Writing Data vs. Placing Content at an Offset

### Sequential Write: `writeByte`, `writeInt`, `writeBytes`

The `write*` APIs normally write starting at `writerIndex` and then **advance the writer index** by the number of bytes added.

```java
ByteBuf buf = Unpooled.buffer(8, 32);
try {
    buf.writeInt(0x01020304);
    buf.writeByte(0x05);

    // reader=0, writer=5, readable=5.
    System.out.println(buf.readableBytes());
} finally {
    buf.release();
}
```

In the example, `writeInt` writes four bytes in the buffer's byte order (typically big-endian by default for `writeInt/getInt`; if the protocol uses little-endian, use the matching LE API). **Byte order** is part of the protocol specification and is unrelated to how much space remains in the buffer.

### Absolute Write: `setByte`, `setInt`, `setBytes`

`set*` writes at a specified offset but **does not automatically advance `writerIndex`**:

```java
ByteBuf buf = Unpooled.buffer(8, 8);
try {
    buf.setByte(0, 0x41); // Places 'A' into allocated space.
    System.out.println(buf.readableBytes()); // Still 0.

    // Only do this if the application ACTUALLY wrote all of [0,1).
    buf.writerIndex(1);
    System.out.println(buf.readableBytes()); // Now 1.
} finally {
    buf.release();
}
```

This is a low-level technique for cases with a clear reason. It is very easy to misuse if you advance the writer index past bytes that were never properly initialized and send that region over the network.

**Recommendation:** for standard sequential writing, use `write*` instead of `set*` + manual index updates. When you need to patch an already-written header, `setInt(headerOffset, value)` can be used within the space genuinely reserved; length and encoding contracts must still be upheld.

Header-reservation example:

```java
ByteBuf frame = Unpooled.buffer(8, 1024);
try {
    int headerOffset = frame.writerIndex();

    frame.writeInt(0); // Properly reserve 4 bytes for length.
    int payloadStart = frame.writerIndex();

    frame.writeBytes(new byte[] {1, 2, 3});

    int payloadLength = frame.writerIndex() - payloadStart;
    frame.setInt(headerOffset, payloadLength);
    // writerIndex unchanged; readable frame = header + payload.
} finally {
    frame.release();
}
```

This is safer than calling `setInt(0, length)` on a fresh buffer and arbitrarily setting `writerIndex(...)`, because the four header bytes were **reserved with `writeInt`**.

## 9. `isReadable(n)` and Checking Before Decoding

A decoder cannot assume an entire TCP request arrives in a single `channelRead`. Before each fixed-length read, check `readableBytes()` or `isReadable(n)`:

```java
if (!in.isReadable(4)) {
    return; // Less than 4-byte header available.
}

int length = in.getInt(in.readerIndex()); // Peek, do not consume.

if (length < 0 || length > MAX_FRAME_SIZE) {
    throw new CorruptedFrameException("Invalid frame length");
}

if (!in.isReadable(4 + length)) {
    return; // Header complete, payload incomplete.
}

in.skipBytes(4);
ByteBuf payload = in.readRetainedSlice(length);
// Hand off ownership of payload to downstream pipeline.
out.add(payload);
```

`in`, `out`, and `MAX_FRAME_SIZE` are decoder variables; this snippet assumes `MAX_FRAME_SIZE` is small enough that `4 + length` does not overflow `int`.

This is the **peek → validate → check full frame → consume** pattern. It is especially important when clients are slow or the network segments packets: **missing bytes are not a protocol error** while data is still arriving within allowed timeouts.

Also distinguish:

- **Sufficient readability to parse** is only a byte-count condition; content still needs validation (version, checksum, schema, authentication).
- **Insufficient bytes to parse** usually means the decoder should wait for more. Do not attempt to read beyond readable bounds.
- **Oversized/negative frame length** must be rejected per policy; never allocate based on an unbounded client-supplied length.
- **No progress** in a decoder can cause buffer accumulation; combine length caps, idle/read timeouts, and connection quotas.

## 10. `writableBytes()` and `ensureWritable(n)`

`writableBytes()` is the remaining writable space within **current `capacity`**. It is not the buffer's entire expansion potential.

Suppose:

```text
readerIndex = 2
writerIndex = 6
capacity    = 8
maxCapacity = 64

readableBytes    = 6 - 2 = 4
writableBytes    = 8 - 6 = 2
maxWritableBytes = 64 - 6 = 58
```

Right now only 2 bytes can be written **without growing `capacity`**, yet the buffer can expand up to its allowed limit.

```java
ByteBuf buf = Unpooled.buffer(8, 64);
try {
    buf.writeBytes(new byte[6]); // writer=6, writable=2.

    // Request at least 20 writable bytes; capacity may grow.
    buf.ensureWritable(20);

    if (buf.writableBytes() < 20) {
        throw new AssertionError("ensureWritable contract broken");
    }

    // Only when write happens is valid content created.
    buf.writeBytes(new byte[20]);
} finally {
    buf.release();
}
```

Points to remember:

1. `ensureWritable(n)` checks and guarantees writable space per the API contract; depending on the implementation, it may **expand `capacity`**.
2. Requests exceeding `maxCapacity`/limits can fail, e.g. `IndexOutOfBoundsException`; fixed buffers cannot grow.
3. `ensureWritable(n)` **does not write `n` bytes itself** and does not advance `writerIndex`.
4. `writeBytes`/`writeInt` already ensure space within the buffer's capabilities, so manual `ensureWritable` calls are not always necessary.
5. Repeated expansion incurs allocation/copy or memory-management costs. When valid sizes are known, choose an appropriate initial capacity and enforce protocol limits.

### ByteBuf's `isWritable()` Differs from `Channel.isWritable()`

Similar names, different meanings:

| API | What does it ask? |
|---|---|
| `buf.isWritable()` | Is there at least one byte in the current writable region of **this buffer**? |
| `buf.writableBytes()` | How many bytes remain from `writerIndex` to `capacity`? |
| `channel.isWritable()` | Is the Channel currently able to accept more pending outbound data under Netty's management? |
| `channelWritabilityChanged(...)` | The Channel's writability state just changed under its management conditions |
| `WRITE_BUFFER_WATER_MARK` | Channel outbound pending signal thresholds, not the capacity of a single `ByteBuf` |

A `ByteBuf` can still have 100 writable bytes while the Channel is already non-writable because the peer reads slowly. Conversely, `buf.writableBytes() == 0` does not mean the Channel is experiencing backpressure; it only says the current buffer is out of trailing space and may need expansion or a new buffer.

## 11. `clear()`, `discardReadBytes()`, and Reusing Memory

### `clear()`: Forgetting the Entire Readable Region

```java
buf.clear();
// readerIndex = 0, writerIndex = 0.
// Capacity is unchanged; old data is not physically erased.
```

Use when **all previous content is no longer needed** and you own the buffer to reuse it. Never call `clear()` while the decoder still holds a partial frame: this destroys frame boundaries and pending data.

Dangerous example:

```text
TCP received header + 2/10 payload bytes.
Application calls clear() to "make room".
Remaining 8 payload bytes arrive later.
=> Decoder forgot the header and first 2 bytes; cannot assemble the frame properly.
```

For sensitive data, `clear()` is **not secure erasure**; stale data can remain in backing memory. Use appropriate zeroing/redaction/ownership policies; never treat an index reset as scrubbing.

### `discardReadBytes()`: Compacting Unread Bytes

After consuming part of the data:

```java
ByteBuf buf = Unpooled.buffer(8);
try {
    buf.writeBytes(new byte[] {10, 20, 30, 40, 50});
    buf.skipBytes(2); // reader=2, writer=5; unread=30,40,50

    buf.discardReadBytes();

    // reader=0, writer=3, unread is still 30,40,50.
    if (buf.readableBytes() != 3 ||
            buf.getUnsignedByte(0) != 30) {
        throw new AssertionError("Wrong compaction result");
    }
} finally {
    buf.release();
}
```

`discardReadBytes()` moves unread bytes to the front; thus trailing writable space increases as `writerIndex` decreases. However, it can **copy/shift data**, so it is not zero-cost.

**Never compact while someone else holds a view referencing old offsets/contents.** A `slice`, `duplicate`, or `ByteBuffer` view may share backing memory with the original buffer. Shifting data can alter what the view observes. For codec cumulation, letting Netty manage compaction via the decoder's strategy is usually safer and more efficient than calling `discardReadBytes()` unconditionally after every frame.

### Why Is discardReadBytes Different from readBytes?

`readBytes(dst)` **consumes** readable bytes from the source to transfer elsewhere. `discardReadBytes()` **does not consume additional payload**; it only compacts unread bytes and rearranges indices. Their names sound somewhat alike, yet their responsibilities are completely different.

## 12. markReaderIndex, resetReaderIndex, and When to Peek

In a parser, there are two common ways to speculatively read a potentially incomplete frame.

**Approach A: Peek without advancing `readerIndex`** (recommended for fixed-length headers):

```java
if (in.readableBytes() < 4) {
    return;
}
int length = in.getInt(in.readerIndex());
if (length < 0 || length > MAX_FRAME_SIZE) {
    throw new CorruptedFrameException("bad length");
}
if (in.readableBytes() < 4 + length) {
    return;
}
in.skipBytes(4);
out.add(in.readRetainedSlice(length));
```

**Approach B: Mark and rollback**:

```java
if (in.readableBytes() < 4) {
    return;
}
in.markReaderIndex();

int length = in.readInt(); // readerIndex increases by 4.

if (length < 0 || length > MAX_FRAME_SIZE) {
    throw new CorruptedFrameException("bad length");
}
if (in.readableBytes() < length) {
    in.resetReaderIndex(); // Return before header.
    return;
}
out.add(in.readRetainedSlice(length));
```

Both approaches can be correct when implemented consistently with length bounds. Never perform partial reads and `return` without rolling back when those bytes must be reprocessed. `markReaderIndex`/`resetReaderIndex` do not modify `writerIndex` and do not pull additional bytes from the network.

For complex protocols, an explicit state machine is often easier to test than deeply nested mark/reset sequences.

## 13. ByteBuf and TCP: "Readable" Does Not Mean "A Complete Message"

TCP is a **byte stream**. One `channelRead(ctx, ByteBuf)` invocation does not correspond to one client `writeAndFlush`. For instance, suppose the client sends a frame with a 4-byte header and 6-byte body:

```text
Application frame:  [00 00 00 06] [H E L L O !]
                         4 B         6 B

TCP read #1:       [00 00]
TCP read #2:       [00 06 H E]
TCP read #3:       [L L O !]

Each channelRead may deliver its own ByteBuf,
with readableBytes of 2, 4, and 4 respectively.
No single read contains the whole 10-byte frame.
```

To reconstruct valid messages, a decoder must **cumulate** incomplete bytes and only emit output when the frame is complete. `ByteToMessageDecoder` supports this. You can use built-in decoders such as `LengthFieldBasedFrameDecoder` when the format matches instead of reimplementing the logic.

**Never use `buf.capacity()` to determine remaining bytes expected**, because capacity can exceed the received content. Nor should you treat `buf.readableBytes()` as the final message length if the protocol still lacks part of the header or payload. Always combine indices with **protocol structure**.

## 14. Safe Decoder: Reading a Length Header Without Exceeding the Readable Region

Example decoder receiving frames of **4 big-endian bytes representing payload length**, followed by the payload. Valid lengths range from 1 to 1024 bytes. On each `decode`:

1. If fewer than 4 header bytes exist, wait for more.
2. Read the length with `getInt(readerIndex)` without modifying the index.
3. Validate `length` against protocol limits to reject requests demanding oversized allocations.
4. If fewer than `4 + length` readable bytes exist, wait for more.
5. Only when the full frame is available, `skipBytes(4)` and `readRetainedSlice(length)`, then emit downstream.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.util.List;

public final class SafeLengthFrameDecoder extends ByteToMessageDecoder {
    private static final int HEADER_BYTES = Integer.BYTES;
    private static final int MAX_PAYLOAD = 1024;

    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf in, List<Object> out) {
        if (in.readableBytes() < HEADER_BYTES) {
            return; // Wait for header.
        }

        // Peek, do not consume header.
        int payloadLength = in.getInt(in.readerIndex());

        if (payloadLength <= 0 || payloadLength > MAX_PAYLOAD) {
            throw new CorruptedFrameException(
                "Invalid payload length: " + payloadLength
            );
        }

        // Avoid reading past available bytes.
        int required = HEADER_BYTES + payloadLength;
        if (in.readableBytes() < required) {
            return; // Wait for remaining payload.
        }

        in.skipBytes(HEADER_BYTES);

        // View holds a retained reference for downstream.
        out.add(in.readRetainedSlice(payloadLength));
    }
}
```

Understand **`readRetainedSlice(length)`** thoroughly:

- It advances the source's `readerIndex` by `length` bytes.
- It creates a view sharing backing storage, **without necessarily copying** data.
- `Retained` means a reference count is held so the output outlives the decoder's cumulation cleanup.
- Downstream receives the output and follows Netty's contract: whichever handler consumes it releases it, and whichever forwards it transfers ownership.
- Never call `release()` right after `out.add(...)`, as doing so can leave downstream with an already-freed view.

**Additional controls:** frame lengths must be bounded to application requirements; configure read idle timeouts for clients sending partial frames indefinitely; cap Channel count and memory; define handling policy for invalid frames. Having enough `readableBytes()` is only a byte-count condition and does not prove the payload has passed authentication or validation.

## 15. Testing Split-Frame Decoding with EmbeddedChannel

`EmbeddedChannel` pushes byte chunks into the pipeline without real sockets. The test below is **self-contained** with both decoder and test driver, based on Netty 4.1.x:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.nio.charset.StandardCharsets;
import java.util.List;

public final class ByteBufFrameDecoderCheck {
    private static final int MAX_PAYLOAD = 1024;

    private static final class Decoder extends ByteToMessageDecoder {
        @Override
        protected void decode(ChannelHandlerContext ctx,
                              ByteBuf in, List<Object> out) {
            if (in.readableBytes() < Integer.BYTES) {
                return;
            }

            int n = in.getInt(in.readerIndex());
            if (n <= 0 || n > MAX_PAYLOAD) {
                throw new CorruptedFrameException("Bad frame size");
            }

            if (in.readableBytes() < Integer.BYTES + n) {
                return;
            }

            in.skipBytes(Integer.BYTES);
            out.add(in.readRetainedSlice(n));
        }
    }

    private static String takeUtf8(EmbeddedChannel channel) {
        ByteBuf frame = channel.readInbound();
        if (frame == null) {
            throw new AssertionError("No decoded frame");
        }

        try {
            byte[] bytes = new byte[frame.readableBytes()];
            frame.getBytes(frame.readerIndex(), bytes);
            return new String(bytes, StandardCharsets.UTF_8);
        } finally {
            frame.release();
        }
    }

    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel(new Decoder());

        try {
            // Frame: header length=3, payload="cat".
            // Chunk 1 only contains the header and byte 'c'.
            ByteBuf first = Unpooled.buffer(5);
            first.writeInt(3);
            first.writeByte('c');
            channel.writeInbound(first); // Ownership moves to pipeline.

            if (channel.readInbound() != null) {
                throw new AssertionError(
                    "Decoder emitted a partial frame"
                );
            }

            // Chunk 2 sends the missing two bytes: "at".
            ByteBuf second = Unpooled.wrappedBuffer(
                new byte[] {'a', 't'}
            );
            channel.writeInbound(second);

            if (!"cat".equals(takeUtf8(channel))) {
                throw new AssertionError("Expected cat");
            }

            // A complete frame sent in one shot.
            byte[] next = "dogs".getBytes(StandardCharsets.UTF_8);
            ByteBuf complete = Unpooled.buffer(4 + next.length);
            complete.writeInt(next.length);
            complete.writeBytes(next);
            channel.writeInbound(complete);

            if (!"dogs".equals(takeUtf8(channel))) {
                throw new AssertionError("Expected dogs");
            }

            if (channel.readInbound() != null) {
                throw new AssertionError("Unexpected extra frame");
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

What this test proves:

- `ByteToMessageDecoder` retains partial bytes in cumulation; it does not emit a frame merely because a few bytes are readable.
- Reading the header via `getInt(readerIndex)` preserves the header between two reads.
- Only when all 4 header bytes and 3 payload bytes arrive does the decoder emit the unread region as output.
- `readRetainedSlice` keeps the output buffer valid as the decoder continues processing or releases cumulation.
- `takeUtf8` uses `getBytes(readerIndex, ...)` to copy only the readable region and releases the frame afterward.
- `EmbeddedChannel` manages handed-off inbound `ByteBuf` instances; the test must not release `first/second/complete` again after `writeInbound`.
- This test does not prove OS/TCP packetization behavior or real network speeds; integration tests are still required.

### Failure Testing

Add cases for:

1. Header with only 1–3 bytes: decoder **does not** emit a frame.
2. Header length equal to 0, negative, or over 1024: emits a protocol error rather than allocating a huge buffer.
3. Header length 10 with only 9 body bytes: holds pending data, never accesses outside unread bounds.
4. Two consecutive frames in one inbound `ByteBuf`: decoder must emit **two** frames in order.
5. Channel closes while a frame is incomplete: no cumulation/buffer leak in the test.
6. Vary payload lengths with randomized inputs within bounds, always checking `readerIndex <= writerIndex`.

## 16. TCP Loopback Example: Outbound Sends Only the Readable Region

The following example connects a client to a Netty NIO server within the same JVM. We use `LengthFieldPrepender(4)` outbound and `LengthFieldBasedFrameDecoder` inbound to establish message boundaries. The server handler receives a `ByteBuf` holding the **payload**, inspects `readableBytes()`, and echoes it back; the client handler verifies the response.

To avoid accidentally sending consumed bytes or unwritten writable space, the code only handles **`[readerIndex, writerIndex)`**.

Save as `ByteBufTcpLoopbackDemo.java` in a project with a Netty 4.1.x dependency:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class ByteBufTcpLoopbackDemo {
    private ByteBufTcpLoopbackDemo() {}

    private static void addFraming(SocketChannel channel) {
        channel.pipeline()
            // Inbound: [4 byte length][payload] -> payload ByteBuf.
            .addLast(new LengthFieldBasedFrameDecoder(
                1024, 0, 4, 0, 4
            ))
            // Outbound: payload ByteBuf -> [4 byte length][payload].
            .addLast(new LengthFieldPrepender(4));
    }

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(1);
        EventLoopGroup clients = new NioEventLoopGroup(1);

        CountDownLatch replyReceived = new CountDownLatch(1);
        Channel listener = null;
        Channel client = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        addFraming(ch);
                        ch.pipeline().addLast(new EchoPayloadHandler());
                    }
                });

            listener = server.bind("127.0.0.1", 0).sync().channel();
            int port = ((InetSocketAddress)
                listener.localAddress()).getPort();

            Bootstrap bootstrap = new Bootstrap()
                .group(clients)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        addFraming(ch);
                        ch.pipeline().addLast(
                            new VerifyReplyHandler(replyReceived)
                        );
                    }
                });

            client = bootstrap.connect("127.0.0.1", port)
                .sync().channel();

            ByteBuf payload = client.alloc().buffer(16);
            payload.writeBytes(
                "HELLO".getBytes(StandardCharsets.UTF_8)
            );

            // Readable payload = 5; does not send entire capacity 16.
            client.writeAndFlush(payload)
                .addListener(ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);

            if (!replyReceived.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("No reply received");
            }
        } finally {
            if (client != null) {
                client.close().syncUninterruptibly();
            }
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            clients.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class EchoPayloadHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    ByteBuf message) {
            System.out.printf(
                "Server: reader=%d writer=%d readable=%d capacity=%d%n",
                message.readerIndex(), message.writerIndex(),
                message.readableBytes(), message.capacity()
            );

            // SimpleChannelInboundHandler auto-releases message.
            // Hold a new reference to pass into the outbound pipeline.
            ByteBuf echo = message.retainedDuplicate();
            ctx.writeAndFlush(echo)
                .addListener(ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable error) {
            System.err.println("Server: " + error);
            ctx.close();
        }
    }

    private static final class VerifyReplyHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        private final CountDownLatch received;

        VerifyReplyHandler(CountDownLatch received) {
            this.received = received;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    ByteBuf message) {
            byte[] bytes = new byte[message.readableBytes()];
            message.getBytes(message.readerIndex(), bytes);

            String text = new String(bytes, StandardCharsets.UTF_8);
            if (!"HELLO".equals(text)) {
                throw new IllegalStateException(
                    "Unexpected response: " + text
                );
            }

            System.out.println("Client got: " + text);
            received.countDown();
            // message is auto-released by SimpleChannelInboundHandler.
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable error) {
            System.err.println("Client: " + error);
            ctx.close();
        }
    }
}
```

Sample output:

```text
Server: reader=0 writer=5 readable=5 capacity=5
Client got: HELLO
```

The `capacity` of the buffer produced by the decoder **may differ** across versions/allocators; the value 5 in the output is only illustrative. **Business logic should rely on `readableBytes()`**, not `capacity()` or assuming `readerIndex()` is always 0. In the client handler, `getBytes(readerIndex, bytes)` works even if the buffer starts reading at a non-zero offset.

**Ownership safety conditions:**

- `LengthFieldPrepender` processes outbound `ByteBuf`; when sent via `client.writeAndFlush(payload)`, ownership transfers to the pipeline. Do not release `payload` manually afterward.
- `EchoPayloadHandler` is a `SimpleChannelInboundHandler<ByteBuf>`, so input `message` is auto-released after `channelRead0`. Because the echo must survive independently of the callback, `retainedDuplicate()` holds a reference for outbound.
- When `echo` is passed to `ctx.writeAndFlush(echo)`, the pipeline takes over ownership; do not release `echo` again.
- `VerifyReplyHandler` only copies the readable region and lets the handler auto-release the inbound `ByteBuf`.
- `sync()` in the demo only appears in `main`, never inside `channelRead0` waiting on the network.

This is a demo of data region lifecycles and reference counts, not a server with TLS/auth, throttling, and overload policies. In real applications, apply frame limits, idle timeouts, and backpressure.

## 17. Slices, Duplicates, Copies: Readable Region of a View

`ByteBuf` supports creating views/copies:

| API | Shares content with original buffer? | Independent indices? | Ownership note |
|---|---|---|---|
| `slice(index, length)` | Yes | View has its own indices, usually `readerIndex=0`/`writerIndex=length` | Does not increment reference count; lifetime tied to source |
| `readSlice(length)` | Yes | Separate view; source **advances `readerIndex`** | Does not retain automatically |
| `retainedSlice(index, length)` | Yes | Separate view | Increments reference count; must release per ownership |
| `readRetainedSlice(length)` | Yes | Separate view; source advances `readerIndex` | Retains reference for output |
| `duplicate()` | Yes | Copies indices into an independent view | Does not retain automatically |
| `retainedDuplicate()` | Yes | Copies indices into an independent view | Retains to outlive source/callback |
| `copy()` | No, copies bytes | New buffer with independent ownership | Must release the new buffer |

A view can have `capacity()` equal to the **slice length**, not the backing buffer's capacity. Therefore, when reasoning about `readableBytes`, always check the **indices of the exact object you hold**, not by inferring from the parent buffer.

### Example When a View Must Outlive the Callback

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf inbound) {
    if (inbound.readableBytes() < 4) {
        return;
    }

    ByteBuf payload = inbound.readRetainedSlice(4);

    // Hand off payload to outbound. Inbound may be auto-released.
    ctx.writeAndFlush(payload)
        .addListener(ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
}
```

The handler here uses `SimpleChannelInboundHandler<ByteBuf>`. `readRetainedSlice(4)` gives outbound an independent reference while inbound is auto-released after the callback. Never use an unretained `readSlice(4)` when it must survive past the callback without lifetime management; if inbound is released, the view can become unsafe.

**Never treat duplicate/slice as an immutable snapshot.** Views can share underlying bytes; writing into one view can alter bytes observed from another view. If a task on another executor needs a stable snapshot, `copy()` or copying into a `byte[]` is usually easier to control. Correct reference counting alone does not make shared bytes thread-safe.

## 18. Reading/Sending Only the Exact Byte Region, Without Exposing Old Data

Common errors when developers use storage capacity instead of the logical region:

```java
// Wrong: treating capacity as the payload length to send/parse.
byte[] payload = new byte[buf.capacity()];
buf.getBytes(0, payload);
```

Two risks exist:

1. `capacity` may exceed `writerIndex`, reading the writable region that has not been defined as payload.
2. `readerIndex` may be non-zero, capturing already-consumed bytes and ignoring unread boundaries.

Correct pattern:

```java
int length = buf.readableBytes();
byte[] payload = new byte[length];

// Copy starting from the first UNREAD byte.
buf.getBytes(buf.readerIndex(), payload);
// readerIndex is unchanged; payload contains only the readable region.
```

When preparing outbound messages, use `writeBytes`, `ByteBufUtil`, or a serializer with a clear contract; never advance `writerIndex` past genuinely initialized data. If fields contain sensitive data, also check frame limits, log security, and buffer lifecycles.

### `toString(Charset)` and Hex Dump

`buf.toString(StandardCharsets.UTF_8)` generally reads the buffer's logical readable region; `ByteBufUtil.hexDump(buf)` is helpful when debugging bytes, with overloads reading the appropriate region. **Never print all received bytes in production**: they may contain tokens, passwords, personal data, or sensitive TLS/protocol contents; furthermore, logging huge payloads causes memory/I/O pressure.

During debugging, log **`readerIndex`, `writerIndex`, `capacity`, `readableBytes`, `writableBytes`, frame ID**, and a bounded/redacted preview.

## 19. Valid Data Regions in TLS, UDP, and Other Transports

### TCP

TCP preserves byte order **per connection** but does not preserve message boundaries. `readableBytes` reports how many bytes **have currently reached the decoder/callback**, not how many bytes the peer attempted to send or the total message length. For complete handling, combine framing, cumulation, length caps, and timeouts.

### UDP

`NioDatagramChannel` receives a `DatagramPacket` containing a `ByteBuf` for one datagram. UDP preserves datagram boundaries at the API level, though it does not guarantee delivery, ordering, or retransmission. Always read content via `packet.content().readableBytes()` and keep max lengths appropriate for the path/MTU.

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx,
                            DatagramPacket packet) {
    ByteBuf content = packet.content();

    int bytes = content.readableBytes();
    System.out.println("sender=" + packet.sender() +
        ", bytes=" + bytes);
    // Do not use content.capacity() as the datagram length.
}
```

This snippet lives inside `SimpleChannelInboundHandler<DatagramPacket>` and requires the corresponding imports. With auto-releasing handlers, never retain `packet.content()` beyond the callback unless properly copied or retained.

### TLS

`SslHandler` processes TLS records and emits plaintext down the pipeline. Decoded inbound `ByteBuf` instances still follow standard `readerIndex/writerIndex/readableBytes` rules. TLS adds its own buffers/overhead and **does not replace application-protocol framing** over the plaintext stream.

Never attempt to mutate `readerIndex` of a buffer managed by `SslHandler` from another thread. Each `SslHandler` maintains per-connection state; handshake completion must be tracked separately and does not by itself prove an application message is complete.

### Local/EmbeddedChannel

`EmbeddedChannel` is a tool for testing handlers and decoders without real sockets. For that reason, it is suited for checking indices/ownership, but it does not fully reproduce selectors, kernel receive buffers, packet loss, or cross-platform network behavior.

## 20. ByteBuf Writability and Channel-Level Backpressure

These two concepts are often confused in systems sending large volumes of data:

```text
Application creates ByteBuf
    | buffer.writableBytes() -> room left in this buffer?
    v
channel.writeAndFlush(buffer)
    | channel.isWritable() -> Channel has too many pending outbound writes?
    v
Netty outbound queue -> kernel TCP buffer -> network -> peer
```

Suppose a `ByteBuf` has `capacity=64 KiB` and `writerIndex=1 KiB`. It still has plenty of writable room, yet the Channel may be **non-writable** if the peer reads slowly and many writes are pending. When `channel.isWritable() == false`, the application must proactively throttle data generation, bound queues/requests/bytes, or pause inbound producers per design.

`WRITE_BUFFER_WATER_MARK` is the threshold for Netty to signal outbound pending writability, **not an absolute memory cap**. Never expand buffer capacity or call `ensureWritable` merely to "solve" a non-writable Channel: those are two separate problems.

Example signal handler:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        resumeProducerIfPaused();
    } else {
        pauseProducer();
    }
    ctx.fireChannelWritabilityChanged();
}
```

`resumeProducerIfPaused` and `pauseProducer` are application-defined methods; they should execute very quickly on the EventLoop to avoid stalling reads/writes for other Channels sharing the EventLoop.

If a producer or decoder runs on a separate worker pool, clearly define state ownership and bound the task queue. Never read/modify indices of the same `ByteBuf` concurrently from two threads without appropriate synchronization/ownership design.

## 21. Common Mistakes

| Symptom or mistake | Cause | Fix |
|---|---|---|
| `readableBytes() == 0` yet parsing `getInt(readerIndex)` | Accessibility within capacity does not mean payload arrived | Verify sufficient readable bytes first |
| Using `capacity()` as request size | Writable region mistaken for data | Use `readableBytes()` and validate frames |
| Thinking `readByte()` automatically increases `writableBytes` | `readerIndex` rises while `writerIndex` stays put | Compact if appropriate or allocate a new buffer |
| Calling `clear()` to "wipe" sensitive data | `clear` only resets indices | Apply appropriate zeroing/retention policies |
| Calling `clear()` when a TCP frame is only partially received | Loses pending header/payload | Use decoder cumulation or preserve unread bytes |
| Using `setByte` then forgetting `writerIndex` | Placed bytes are outside the readable region | Use `writeByte` or manage indices precisely |
| Advancing `writerIndex` past unwritten space | Leaks stale or invalid bytes | Only publish initialized regions |
| Using `readSlice` then handing to async task without retaining | Buffer may be released when handler returns | `readRetainedSlice` or `copy()` with clear ownership |
| Releasing `ByteBuf` right after `writeAndFlush` | Double-release / use-after-free | Hand off ownership to pipeline |
| Failing to release `ByteBuf` in self-managed queues | Heap/direct memory leak | Clean up on close/timeout/retry |
| Treating `buf.isWritable()` as network flow control | Only indicates buffer capacity remaining | Check `channel.isWritable()` and watermarks |
| Believing `ensureWritable(n)` creates `n` bytes of payload | Only guarantees writable capacity, does not move `writerIndex` | Must actually write/initialize bytes |
| Decoder consumes header and returns on short payload | Loses frame alignment | Peek first or mark/reset `readerIndex` |
| Leaving client length unbounded | OOM / unbounded cumulation | Enforce frame limits, timeouts, quotas |
| Compacting while another view holds the data | Shared-storage view sees shifted data | Ensure ownership, copy, or avoid compacting |
| Assuming one `channelRead` = one TCP message | TCP has no message boundaries | Use framing and fragmentation tests |
| Reading buffer after `release()` | Reference no longer valid | Clear lifecycle design; release once per owner |

## 22. Practice Exercises

### Exercise A — Draw Valid Regions by Hand

Given `capacity=16`, `readerIndex=5`, `writerIndex=11`. Compute `readableBytes` and `writableBytes`, and label the offsets belonging to the consumed, readable, and writable regions.

**Answer:** readable=6, writable=5. Consumed `[0, 5)`, readable `[5, 11)`, writable `[11, 16)`.

### Exercise B — Distinguish get/read and set/write

Use a `ByteBuf` with initial capacity 8. Write 4 bytes, call `getByte(1)`, then `readByte()`, then `setByte(1, ...)`, and `writeByte(...)`. Print `reader`/`writer`/`readable`/`writable` after each step; explain why `get` and `set` do not move indices.

### Exercise C — Compact Unread Data

Write 6 bytes into an 8-byte capacity buffer, consume 4 bytes, and call `discardReadBytes()`. Show which bytes remain and the new indices. Create a `slice` before compacting to discuss why sharing backing memory can cause errors if the view is still used.

### Exercise D — Fragmentation-Resilient Decoder

Run `ByteBufFrameDecoderCheck`, then modify the input into 4 fragments (1, 2, 3, and the remaining bytes). Assert that the decoder does not emit a frame prematurely. Test two frames in a single `writeInbound` call.

### Exercise E — Frame Limit Protection

Send headers declaring a huge, negative, or 0 length. Require the decoder to report a controlled protocol error instead of calling `ensureWritable` or allocating according to an untrusted length. Add an idle timeout in an integration test to handle clients lingering mid-frame.

### Exercise F — Testing Data Leak via Writable Region

Create a `ByteBuf` with capacity 64 and write only `"OK"`. Prove that the array obtained from `getBytes(readerIndex, new byte[readableBytes])` has length 2, not 64. Explain why sending 64 bytes by sizing an array from `capacity` can leak non-payload data over the network.

### Exercise G — Outbound Backpressure Interaction

In `ByteBufTcpLoopbackDemo`, have the server send many responses to a slow-reading client. Configure a small write-buffer watermark; log `channel.isWritable()`, `buf.readableBytes()`, and `buf.writableBytes()`. Demonstrate that the three quantities mean different things. Never use `Thread.sleep` on the EventLoop; use events or external load tools.

### Quick Questions

1. **How is `readableBytes()` calculated?** `writerIndex - readerIndex`.
2. **How is `writableBytes()` calculated?** `capacity - writerIndex`.
3. **Does increasing `readerIndex` automatically increase `writableBytes`?** No.
4. **Does `getInt(readerIndex)` consume the header?** No.
5. **Can `readInt()` read 4 bytes when only 3 are readable?** No, it fails bounds checking.
6. **Does `setByte(0, value)` automatically make that byte readable?** No, `writerIndex` does not advance.
7. **Does `ensureWritable(100)` write 100 bytes?** No, it only ensures writable space if possible.
8. **Does `clear()` erase old data from memory?** No.
9. **What does `discardReadBytes()` do?** Compacts unread bytes to the front and adjusts indices to reuse space.
10. **Does `ByteBuf.isWritable()` mean the same thing as `Channel.isWritable()`?** No.
11. **Does `readRetainedSlice()` create an independent payload copy?** Not necessarily; it creates a view with a retained reference count.
12. **Is one TCP `channelRead` guaranteed to be one frame?** No, decoder/framing is required.
13. **Is `capacity()` always equal to payload length?** No.
14. **When `SimpleChannelInboundHandler<ByteBuf>` receives a message, can you hold a reference past the callback without retaining or copying?** Unsafe.

## 23. Pre-Pipeline ByteBuf Checklist

- [ ] Content length comes from **`readableBytes()`** or a validated protocol frame length, never `capacity`.
- [ ] Every `readInt/readBytes/readSlice` checks sufficient readable bytes before consuming.
- [ ] Peer-supplied header lengths are validated to be non-negative, upper-bounded, and overflow-safe.
- [ ] `get/set` and `read/write` are used according to intent to change indices.
- [ ] `writerIndex` is never advanced beyond genuinely written data.
- [ ] `clear/discardReadBytes` are not called while needed data or views remain.
- [ ] `ByteBuf` instances crossing pipelines/async tasks have explicit ownership: copied, retained/released, or transferred once.
- [ ] No `ByteBuf` is accessed after its final reference is released.
- [ ] Slow clients/backpressure are handled at the **Channel** level, not confused with buffer writable space.
- [ ] TCP pipelines include framing; decoders tolerate partial headers and partial payloads.
- [ ] Frame limits, in-flight request limits, byte queue bounds, timeouts, and cleanup on Channel close are enforced.
- [ ] `EmbeddedChannel` tests cover fragmented/coalesced frames, invalid lengths, and `ByteBuf` lifetimes.

## 24. Summary

**`readableBytes()` describes unread data in `[readerIndex, writerIndex)`; `writableBytes()` describes immediately writable space in `[writerIndex, capacity)`.** Both intervals belong to the indices of the `ByteBuf` itself—not the TCP packet size, the on-wire request length, or the `Channel`'s writability state.

Always keep in mind: **`read`/`get` differ in whether they advance `readerIndex`; `write`/`set` differ in whether they advance `writerIndex`; `clear` does not wipe data; `discardReadBytes` only rearranges the unread region; `ensureWritable` creates no payload; and `capacity` is not valid content**. Combined with framing, `ByteToMessageDecoder`, ownership/reference counting, and backpressure, Netty reading and writing becomes testable, resilient to fragmented input, and free from accidentally sending non-message memory.

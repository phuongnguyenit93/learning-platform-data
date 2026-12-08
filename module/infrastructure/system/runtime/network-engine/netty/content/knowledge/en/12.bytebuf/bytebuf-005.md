# Marking, Restoring Indices, and Peeking Reads

## 1. The Problem: Speculatively Reading Data When a Complete Message May Not Have Arrived Yet

In TCP, a single read from a socket may receive only **part** of an application message. For example, suppose a protocol defines each frame as a **4-byte big-endian length** followed by that exact number of payload bytes:

```text
Frame: [ length: 4 bytes ][ payload: length bytes ]

Example:
00 00 00 05 68 65 6C 6C 6F
|-- len=5 ---| h  e  l  l  o

Receive #1: 00 00
Receive #2: 00 05 68 65
Receive #3: 6C 6C 6F
```

If a handler immediately calls `readInt()` when only the first two bytes are present, Netty cannot read the full header. If the handler reads the four-byte header while the payload is incomplete and keeps going, it leaves the read index in the middle of the frame. On the next receive, the code can **misinterpret payload bytes as a header**.

`ByteBuf` provides three groups of tools for this scenario:

1. **Marking and restoring position:** `markReaderIndex()` and `resetReaderIndex()` to try reading and then roll back to a marked point.
2. **Non-advancing peeking reads:** methods such as `getByte()`, `getInt()`, `getUnsignedShort()`, `getBytes()`, etc., using absolute indices.
3. **Checking available byte counts before reading:** `readableBytes()`, `isReadable(int)`, and bounds checks before `read*()`.

This lesson belongs to the **ByteBuf** chapter of module **RUNTIME_NETWORK_ENGINE_NETTY**, aimed at building asynchronous TCP/UDP clients and servers, understanding `EventLoop`, `ChannelPipeline`, codecs, reference counting, backpressure, TLS, and testing with `EmbeddedChannel`. The central topic is **marking, restoring indices, and peeking reads**, not "trying to read and swallowing data" or blocking until the socket has enough bytes.

After this lesson, you will know how to choose among `read*()`, `get*()`, and mark/reset; write frame parsers that do not lose data when input is incomplete; handle malformed input safely; and verify behavior with repeatable tests.

## 2. Four Important Regions in ByteBuf

`ByteBuf` has two persistent indices, `readerIndex` and `writerIndex`, along with a `capacity`. Valid relationship:

\[
0 \leq \text{readerIndex} \leq \text{writerIndex} \leq \text{capacity}
\]

A buffer can be visualized as follows:

```text
                   ByteBuf (capacity = 12 bytes)
       0          3                    8              12
       |----------|--------------------|---------------|
       | read     |   readable         | writable      |
       |----------|--------------------|---------------|
                  ^                    ^
             readerIndex=3       writerIndex=8

readableBytes() = writerIndex - readerIndex = 5
writableBytes() = capacity - writerIndex = 4
```

| Component | Meaning | Common ways it changes |
| --- | --- | --- |
| `readerIndex()` | Next read position. | `read*()`, `skipBytes()`, `readerIndex(newIndex)`, `resetReaderIndex()`. |
| `writerIndex()` | Index after the last byte written into the logical region. | `write*()`, `writerIndex(newIndex)`, `resetWriterIndex()`. |
| `capacity()` | Addressable capacity of the buffer for absolute indexing. | May vary across expandable, fixed-size, or slice buffers. |
| `readableBytes()` | Logical bytes remaining to read: `writerIndex - readerIndex`. | Decreases when reading; increases when writing more or adjusting indices. |
| `writableBytes()` | Unused space after `writerIndex`. | Decreases when writing; may increase after grow/clear/index adjustment. |
| `maxCapacity()` | Capacity limit for the buffer object/configuration. | Not a default frame/protocol limit. |

Commands like `readByte()`, `readShort()`, and `readInt()` normally advance `readerIndex` by 1, 2, or 4 bytes respectively. Commands like `write*()` advance `writerIndex`. Conversely, `get*()` and `set*()` use **absolute indices** and do not move `readerIndex`/`writerIndex`.

### 2.1. Short Example of Index Movement

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

ByteBuf buf = Unpooled.buffer(8);
try {
    buf.writeByte(0x11);
    buf.writeByte(0x22);
    buf.writeByte(0x33);

    // After write: readerIndex = 0, writerIndex = 3.
    assert buf.readerIndex() == 0;
    assert buf.writerIndex() == 3;
    assert buf.readableBytes() == 3;

    int first = buf.readUnsignedByte(); // 0x11
    assert first == 0x11;
    assert buf.readerIndex() == 1;
    assert buf.readableBytes() == 2;

    int peek = buf.getUnsignedByte(buf.readerIndex()); // 0x22
    assert peek == 0x22;
    assert buf.readerIndex() == 1; // get does not consume.
} finally {
    buf.release(); // Because this example allocated the buffer itself.
}
```

**Do not confuse "read" with "erased".** Advancing `readerIndex` does not erase bytes preceding it. `clear()` resets reader/writer indices to 0 for **logical reuse** of memory; it is not an operation for erasing secrets.

## 3. Marking and Restoring the Read Index

### 3.1. What Do `markReaderIndex()` / `resetReaderIndex()` Do?

These two methods operate on **a single `readerIndex` checkpoint on that `ByteBuf`**:

- `buf.markReaderIndex()`: saves the current `readerIndex` as the *marked reader index*.
- Subsequent `read*()` or `skipBytes()` calls may advance `readerIndex`.
- `buf.resetReaderIndex()`: restores `readerIndex` to the marked position, **provided that position is still valid for the buffer's current state**.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

ByteBuf buf = Unpooled.wrappedBuffer(
    new byte[] { 0x10, 0x20, 0x30, 0x40 }
);
try {
    buf.markReaderIndex();              // mark = 0
    int a = buf.readUnsignedByte();     // 0x10, reader = 1
    int b = buf.readUnsignedByte();     // 0x20, reader = 2

    buf.resetReaderIndex();             // reader = 0
    int again = buf.readUnsignedByte(); // 0x10, reader = 1

    assert a == 0x10;
    assert b == 0x20;
    assert again == 0x10;
} finally {
    buf.release();
}
```

Resetting **does not read additional data from the network**. It only changes a single number: the next read offset within the **same byte region**. Thus, a parser can try reading a header and roll back if the payload is still incomplete.

### 3.2. A ByteBuf Has Only One Reader Mark at a Time

Calling `markReaderIndex()` again **overwrites the previous reader checkpoint**:

```text
readerIndex = 0
markReaderIndex()     -> mark = 0
readByte()            -> reader = 1
markReaderIndex()     -> mark = 1  (mark=0 is gone)
readByte()            -> reader = 2
resetReaderIndex()    -> reader = 1
```

Therefore, mark/reset **is not a nested checkpoint stack**. If multi-layer parsers both call `markReaderIndex()` on the same buffer, the inner parser can overwrite the outer parser's mark. When multiple checkpoints are needed, save positions in explicit **local variables** and restore with `readerIndex(savedIndex)` after checking invariants.

Example:

```java
int frameStart = buf.readerIndex();
try {
    // Only advance readerIndex after confirming enough bytes are present.
    // ...
} finally {
    if (needRollback) {
        buf.readerIndex(frameStart);
    }
}
```

This is an illustrative snippet: `needRollback` and parsing steps are defined by the application. **Never try to reset a saved index that now exceeds the current `writerIndex`** after the buffer has been cleared, compacted, or restructured.

### 3.3. When to Reset, When to Commit?

A safe model is:

1. Place the mark **right before reading a potentially incomplete section**.
2. Verify sufficient bytes exist for fixed-size fields.
3. Once the header is read, validate its value and bounds.
4. If the payload is insufficient, call `resetReaderIndex()` and **return control** so the next receive can resume.
5. Once complete, read the payload and **do not reset**: `readerIndex` advances past the entire frame.

Note: **malformed input is different from incomplete input**. For a negative or over-limit frame length, do not reset and wait forever. You must raise a protocol error and close or drop the connection per policy.

## 4. Marking and Restoring the Write Index

### 4.1. `markWriterIndex()` / `resetWriterIndex()`

`ByteBuf` also has an independent checkpoint for the write side:

- `markWriterIndex()` saves the current `writerIndex`.
- `write*()` advances `writerIndex` as data is written.
- `resetWriterIndex()` restores `writerIndex` to the marked position, **as long as it does not violate `readerIndex <= writerIndex`**.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

ByteBuf buf = Unpooled.buffer(8);
try {
    buf.writeByte(0x41);       // 'A'; writerIndex = 1
    buf.markWriterIndex();     // mark writer = 1

    buf.writeByte(0x42);       // 'B'; writerIndex = 2
    buf.writeByte(0x43);       // 'C'; writerIndex = 3

    buf.resetWriterIndex();    // writerIndex = 1
    assert buf.readableBytes() == 1;

    buf.writeByte(0x44);       // 'D', overwrites position index 1
    assert buf.readableBytes() == 2;
    assert buf.readUnsignedByte() == 0x41;
    assert buf.readUnsignedByte() == 0x44;
} finally {
    buf.release();
}
```

**Key point:** restoring `writerIndex` only **rolls back what is visible through the logical indices**; it **does not erase bytes already written in memory**. Old bytes can remain inside `capacity` until overwritten. Never use this operation as a mechanism to scrub sensitive data.

### 4.2. Writer Mark Does Not Roll Back a Write Already Sent to the Socket

Once you have called `ctx.writeAndFlush(msg)`, calling `resetWriterIndex()` on another buffer **cannot recall data that has entered the outbound pipeline**, nor can it cancel callbacks/futures or network side effects. A writer mark is only meaningful **before transferring ownership** of the message, while the application is still assembling local data.

Example of building a length-prefixed frame by **reserving space for the header**:

```java
import io.netty.buffer.ByteBuf;
import java.nio.charset.StandardCharsets;

ByteBuf frame = ctx.alloc().buffer(); // ctx: ChannelHandlerContext
boolean transferred = false;
try {
    int headerIndex = frame.writerIndex();
    frame.writeInt(0); // Reserve 4 header bytes; writerIndex advances by 4.

    int payloadStart = frame.writerIndex();
    frame.writeCharSequence("hello", StandardCharsets.UTF_8);
    int payloadLength = frame.writerIndex() - payloadStart;

    // setInt replaces bytes at an absolute index without moving writerIndex.
    frame.setInt(headerIndex, payloadLength);

    ctx.writeAndFlush(frame); // Transfer ownership to outbound.
    transferred = true;
} finally {
    if (!transferred) {
        frame.release(); // If ownership was not transferred.
    }
}
```

This pattern is usually **simpler** than using a writer mark when you need to backfill a header after knowing the length. To send multiple frames, store separate buffers and handle ownership, size limits, encoding errors, and backpressure. Production applications must ensure exception branches during write submission are handled cleanly; the example above merely illustrates the role of `setInt` and `writerIndex`.

### 4.3. Conditional Restoration of writerIndex

If `readerIndex` has already passed the marked writer position, Netty will not permit lowering `writerIndex` below `readerIndex`. For instance, if you mark writer when only 1 byte exists, write more, read past the first byte, and then reset writer, the operation can throw an error for violating the invariant.

In an encoder using a writer mark, the flow should be **write speculatively → verify data validity → commit**, before any consumer can read and advance `readerIndex`.

## 5. Peeking Reads: `get*()` vs. `read*()`

### 5.1. `get*()` Inspects at a Position Without Consuming

If you only need to inspect upcoming bytes to choose a processing branch, `get*` methods are often cleaner than `read*` followed by reset:

```java
// Only read header if at least 4 bytes exist in the readable region.
if (buf.readableBytes() >= 4) {
    int candidateLength = buf.getInt(buf.readerIndex());
    // readerIndex unchanged.
}
```

Conversely:

```java
buf.markReaderIndex();
int candidateLength = buf.readInt(); // readerIndex advances by 4.
buf.resetReaderIndex();              // Return to old readerIndex.
```

Both read the same value when sufficient input is present, but the first approach avoids mutating read state.

| Method | Position reference | Advances `readerIndex`? | Use when |
| --- | --- | --- | --- |
| `readByte()` / `readUnsignedByte()` | Current reader | Yes, 1 byte | Deciding to **consume** the byte. |
| `readShort()` / `readInt()` | Current reader | Yes, 2/4 bytes | Parsing fixed fields once complete. |
| `readBytes(dst)` | Current reader | Yes, by byte count | Copying data and **consuming** it. |
| `skipBytes(n)` | Current reader | Yes, `n` bytes | Skipping validated data. |
| `getByte(index)` / `getUnsignedByte(index)` | Absolute index | No | Peeking at 1 byte. |
| `getUnsignedShort(index)` / `getInt(index)` | Absolute index | No | Peeking at a header. |
| `getBytes(index, dst)` | Absolute index | No | Copying data to parse without consuming. |
| `setInt(index, value)` | Absolute index | Does not change `writerIndex` | Backfilling a reserved header. |
| `readSlice(n)` / `readRetainedSlice(n)` | Current reader | Yes, `n` bytes | Extracting a message after confirming enough data. |

**Distinction:** `readRetainedSlice(n)` both advances `readerIndex` and creates a view **holding an additional reference**. `getInt(index)` does not advance `readerIndex` yet **still requires a valid index**.

### 5.2. Never Read Past the Readable Region Just Because Capacity Is Large

A subtle trap: many `get*` methods check the **index against `capacity`**, which does not mean the bytes at that location belong to data "published" by the writer. Reading bytes past `writerIndex` can observe stale or meaningless data.

Therefore, **before peeking**, verify that the target range lies inside `[readerIndex, writerIndex)`:

```java
int start = buf.readerIndex();

// RIGHT: at least 4 bytes actually exist to read.
if (buf.readableBytes() >= 4) {
    int length = buf.getInt(start);
}

// WRONG: capacity >= 4 does not guarantee 4 new bytes arrived from the socket.
if (buf.capacity() >= 4) {
    // int unsafeLength = buf.getInt(start);  // Do not do this.
}
```

Regardless of whether using heap, direct, or pooled `ByteBuf`, code must treat bytes outside the readable region as **not belonging to a valid message**. Never use `capacity()` in place of `readableBytes()`.

### 5.3. Reading Unsigned Numbers and Endianness

Protocols often encode length/version fields as unsigned values:

```java
if (buf.isReadable(2)) {
    int version = buf.getUnsignedByte(buf.readerIndex());
    int flags = buf.getUnsignedByte(buf.readerIndex() + 1);
}
```

`readByte()` returns a signed `byte`; if the bit pattern is `0xFF`, Java represents it as `-1`. `readUnsignedByte()`/`getUnsignedByte()` return values 0–255 in a `short`/`int` depending on the API. For 2-byte lengths, `getUnsignedShort()` yields the 0–65,535 range.

`ByteBuf` defaults to **big-endian** for methods like `readInt()`/`getInt()` in common usage; if the protocol is little-endian, use variants like `readIntLE()`/`getIntLE()` or configure byte order accordingly. Sender and receiver disagreeing on endianness causes lengths to be misread, potentially triggering huge allocation requests or frame-parsing failures.

## 6. A Parser Using mark/reset for Incomplete Frames

Suppose frames have a 4-byte signed big-endian length, with at most 1 MiB payload:

```text
[ 4-byte payloadLength ][ payloadLength bytes ]

Frame "hi":
00 00 00 02 68 69
```

A parse attempt can complete **only when both header and payload have arrived**. The code illustrates the rule, assuming the input is a **cumulation** buffer holding bytes from prior reads:

```java
import io.netty.buffer.ByteBuf;
import io.netty.handler.codec.CorruptedFrameException;

// Inside a parser invoked on a buffer accumulating input.
private static final int MAX_PAYLOAD = 1024 * 1024;

private static ByteBuf tryDecodeOneFrame(ByteBuf in) {
    if (in.readableBytes() < Integer.BYTES) {
        return null; // Header incomplete; readerIndex not moved at all.
    }

    in.markReaderIndex(); // Remember start of frame.
    int length = in.readInt(); // Read 4-byte header.

    if (length < 0 || length > MAX_PAYLOAD) {
        throw new CorruptedFrameException(
            "Illegal length: " + length);
    }

    if (in.readableBytes() < length) {
        in.resetReaderIndex(); // Header must be parsed again next time.
        return null;
    }

    // Complete: finish frame, do not reset readerIndex.
    // Caller receives a separate reference and must release when done.
    return in.readRetainedSlice(length);
}
```

**Why reset when the payload is short?** After `readInt()`, `readerIndex` advanced by 4. Without resetting, the next invocation would parse the first 4 payload bytes as the length, breaking frame synchronization.

**Why not reset when `length` is invalid?** Because that is not an "insufficient input" condition. Resetting and waiting would leave the same malicious header at the front of the buffer, potentially looping forever. You must fail the protocol, close the connection, or transition state per explicit policy.

**Important limitation of the snippet:** `ByteBuf` must genuinely hold data **accumulated** across multiple receives. If each network read produces a separate `ByteBuf` that is immediately released, resetting on an old buffer will not stitch chunks together. In Netty, use `ByteToMessageDecoder` or a framing decoder built for accumulation.

### 6.1. How Do Successive Receives Progress?

For the frame `00 00 00 05 68 65 6C 6C 6F`:

| `decode` call | Readable bytes on entry | Progression | `readerIndex` afterward (relative) |
| --- | ---: | --- | --- |
| #1: `00 00` | 2 | Insufficient header, return. | 0 |
| #2: add `00 05 68 65` | 6 | Read length = 5; payload currently 2/5 bytes; reset. | 0 |
| #3: add `6C 6C 6F` | 9 | Read length = 5 and 5 payload bytes; emit frame. | 9 |
| #4: new frame arrives | Per new input | Begin parsing from current `readerIndex`. | Depends on frames consumed |

These indices are **relative logical positions inside the cumulation buffer**, not absolute offsets over the entire connection lifetime. Netty may replace, copy, or compact cumulation between `decode` invocations.

### 6.2. Decision Tree: Restore on Short Data, Fail on Invalid Data

```mermaid
flowchart TD
    A["Start decode"] --> B{"At least 4 header bytes?"}
    B -->|No| R0["Return, nothing consumed"]
    B -->|Yes| C["markReaderIndex; readInt length"]
    C --> D{"Length valid?"}
    D -->|No| X["Throw CorruptedFrameException"]
    D -->|Yes| E{"At least length payload bytes?"}
    E -->|No| R1["resetReaderIndex; return"]
    E -->|Yes| F["readRetainedSlice(length); out.add(frame)"]
    F --> G["Commit readerIndex, continue processing"]
```

The distinction between the **incomplete** branch and the **malformed** branch is critical: the incomplete branch preserves the header and awaits more bytes; the error branch must never infinitely retry the same invalid header.

## 7. ByteToMessageDecoder: Combining mark/reset and TCP Cumulation

### 7.1. Why Use a Decoder Instead of Handling Each channelRead Manually?

`ByteToMessageDecoder` is designed to accept inbound `ByteBuf` fragments, accumulate them according to Netty's policy, and invoke `decode(ctx, in, out)` when messages may be ready. It helps avoid bugs from manually stitching TCP chunks together.

Inside `decode`:

- **Complete frame available:** consume the bytes and call `out.add(frame)` to pass the message downstream.
- **Incomplete frame:** leave incomplete input unconsumed (or restore `readerIndex` to the frame start) and return.
- **Corrupt data:** throw `CorruptedFrameException` or an appropriate decoder exception so the application can close or isolate the error.
- **Multiple frames present:** Netty may invoke the decoder repeatedly to emit remaining frames per contract; ensure every emitted message makes finite progress.

### 7.2. Complete Decoder Example

This example uses the familiar Netty 4.1.x API:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.util.List;

public final class ProbeFrameDecoder extends ByteToMessageDecoder {

    private static final int HEADER_SIZE = Integer.BYTES;
    private static final int MAX_PAYLOAD = 1024 * 1024; // 1 MiB

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        if (in.readableBytes() < HEADER_SIZE) {
            // Do not read a partial header.
            return;
        }

        // Checkpoint start of frame: if payload is short, roll back.
        in.markReaderIndex();

        int length = in.readInt(); // 4-byte big-endian header.

        if (length < 0 || length > MAX_PAYLOAD) {
            // Protocol error, not an incomplete frame.
            throw new CorruptedFrameException(
                "Invalid payload length: " + length);
        }

        if (in.readableBytes() < length) {
            // Header was read, but payload is incomplete.
            in.resetReaderIndex();
            return;
        }

        // Header and payload complete: commit readerIndex.
        // Create retained slice: downstream has explicit ownership.
        out.add(in.readRetainedSlice(length));
    }
}
```

**Code walkthrough:**

1. Check `readableBytes() >= 4` before `readInt()` so partial input is not treated as an ordinary exception.
2. Mark right before the header; if payload is insufficient, `resetReaderIndex()` returns to the frame start.
3. `MAX_PAYLOAD` rejects negative or oversized lengths before parsing payload; read timeouts, cumulation byte limits, and connection limits must also be accounted for separately.
4. `readRetainedSlice(length)` creates a shared-memory view and **increments the reference count** so the emitted message remains valid after the decoder continues managing cumulation.
5. When a downstream handler consumes the frame with default `SimpleChannelInboundHandler<ByteBuf>`, it auto-releases the frame. If retaining the frame for another task, retain dedicated ownership.
6. If `length == 0`, the decoder may emit an empty frame; allowing or forbidding empty frames is a protocol choice. If empty frames are disallowed, add an explicit check before emitting.
7. When a payload is malformed, the exception must be handled in the pipeline (e.g., closing the Channel in `exceptionCaught`) to avoid attempting to re-parse the bad header.

**Performance note:** a mark/reset setup like this can re-parse the header when data arrives in many pieces; for short headers that cost is usually small, though optimization decisions should be **measured** under realistic workloads. Never assume mark-based algorithms are automatically faster than `get*` methods.

### 7.3. Installing into a TCP Pipeline

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.buffer.ByteBuf;

ChannelInitializer<SocketChannel> initializer =
    new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new ProbeFrameDecoder());

            ch.pipeline().addLast(
                new SimpleChannelInboundHandler<ByteBuf>() {
                    @Override
                    protected void channelRead0(
                            ChannelHandlerContext ctx,
                            ByteBuf frame) {
                        // Echo demo: transfer one outbound reference.
                        // Inbound reference auto-releases after callback.
                        ctx.writeAndFlush(frame.retain())
                           .addListener(
                               ChannelFutureListener.CLOSE_ON_FAILURE);
                    }

                    @Override
                    public void exceptionCaught(
                            ChannelHandlerContext ctx,
                            Throwable cause) {
                        // Production needs bounded metrics/logs and error policy.
                        ctx.close();
                    }
                }
            );
        }
    };
```

**Warning about the echo example:** this pipeline **only decodes inbound** and does not add an outbound length-prefix encoder. `ctx.writeAndFlush(frame.retain())` sends the **raw payload** without a 4-byte header, so it is **incompatible** with a client expecting length prefixes in both directions. For protocol-compliant echo, place `LengthFieldPrepender(4)` **toward HEAD** relative to the business handler:

```java
// In initChannel, after the decoder and before the business handler:
ch.pipeline().addLast(new LengthFieldPrepender(4));
```

Then outbound writes from the handler travel backward through the prepender, writing header and payload. Never add two conflicting header encoders. To compile this snippet, import `io.netty.handler.codec.LengthFieldPrepender`.

### 7.4. Using a Built-in Decoder Instead of Hand-Rolling

If the protocol uses standard length-prefixing, `LengthFieldBasedFrameDecoder` is a common choice, for example:

```java
ch.pipeline().addLast(
    new LengthFieldBasedFrameDecoder(
        1_048_580, // maxFrameLength: 4-byte header + 1 MiB payload
        0,         // lengthFieldOffset
        4,         // lengthFieldLength
        0,         // lengthAdjustment
        4          // initialBytesToStrip
    )
);
```

The built-in decoder handles chunk stitching and frame lengths per its contract. Writing a custom decoder with mark/reset is useful for learning the mechanics or when a protocol has custom headers (magic/version/flags/checksum), but you should not duplicate manual framing code when the standard decoder meets all requirements.

## 8. Alternative: Peek Header First, Consume Only When the Full Frame Arrives

Using mark/reset is not mandatory. You can use `getInt(readerIndex)` to **peek**, and only advance `readerIndex` once the entire frame is complete:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import java.util.List;

public final class PeekFrameDecoder extends ByteToMessageDecoder {
    private static final int HEADER = 4;
    private static final int MAX_PAYLOAD = 1024 * 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {

        if (in.readableBytes() < HEADER) {
            return;
        }

        int start = in.readerIndex();
        int length = in.getInt(start); // Does not change readerIndex.

        if (length < 0 || length > MAX_PAYLOAD) {
            throw new CorruptedFrameException(
                "Illegal frame length: " + length);
        }

        // Avoid overflow of HEADER + length by subtracting HEADER
        // from current readableBytes().
        if (in.readableBytes() - HEADER < length) {
            return; // readerIndex remains at the start of the frame.
        }

        in.skipBytes(HEADER);           // Commit header.
        out.add(in.readRetainedSlice(length)); // Commit payload.
    }
}
```

Comparison:

| Criterion | Mark/read/reset | Peek/get then commit |
| --- | --- | --- |
| Moves `readerIndex` while checking header? | Yes, then resets if short. | No. |
| Stores checkpoint inside `ByteBuf`? | Yes, via `markReaderIndex`. | Not needed. |
| Risk of overwriting mark in nested parsing? | Yes, if multiple layers share reader mark. | No mark used, fewer constraints. |
| Consumes once full frame arrives? | Yes, by not resetting. | Yes, via `skipBytes` and `readRetainedSlice`. |
| Fails on invalid/malicious length? | Yes. | Yes. |
| Guaranteed faster? | No. | No; must benchmark under real workload. |

In many parsers that **only need to inspect a length at the start of the frame**, peeking with `getInt()` is very explicit: *no read state changes until committing*. Mark/reset fits better when multiple **sequential fields**, variable-length headers, or speculative branches are involved.

## 9. Testing with EmbeddedChannel: Split and Coalesced TCP Frames

`EmbeddedChannel` lets you push `ByteBuf` chunks through a decoder without opening a real socket. We will verify that **no output appears while the frame is incomplete**, and **exact output appears once the remaining bytes arrive**.

### 9.1. Test 1 — Splitting Header and Payload Across Three Receives

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

public class ProbeFrameDecoderTest {

    @Test
    void waitsForHeaderAndPayloadThenEmitsOneFrame() {
        EmbeddedChannel ch = new EmbeddedChannel(new ProbeFrameDecoder());

        try {
            // Header 00 00 00 05, payload "hello".
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] { 0x00, 0x00 }));
            assertNull(ch.readInbound());

            // Complete header, only 2/5 payload bytes so far.
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] { 0x00, 0x05, 'h', 'e' }));
            assertNull(ch.readInbound());

            // Remaining 3 payload bytes.
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] { 'l', 'l', 'o' }));

            ByteBuf frame = ch.readInbound();
            assertNotNull(frame);
            try {
                assertEquals("hello",
                    frame.toString(StandardCharsets.UTF_8));
            } finally {
                frame.release(); // Test receives ownership.
            }

            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Because the decoder used `readRetainedSlice`, the object retrieved by the test from `readInbound()` holds a valid reference. The test must call `release()` after verification; never retain the `ByteBuf` past the test's lifetime.

### 9.2. Test 2 — One Chunk Containing Multiple Frames

```java
@Test
void emitsTwoFramesFromOneInboundChunk() {
    EmbeddedChannel ch = new EmbeddedChannel(new ProbeFrameDecoder());

    ByteBuf input = Unpooled.buffer();
    input.writeInt(2).writeBytes(
        "hi".getBytes(StandardCharsets.UTF_8));
    input.writeInt(3).writeBytes(
        "bye".getBytes(StandardCharsets.UTF_8));

    try {
        ch.writeInbound(input);

        ByteBuf first = ch.readInbound();
        ByteBuf second = ch.readInbound();
        try {
            assertNotNull(first);
            assertNotNull(second);
            assertEquals("hi", first.toString(StandardCharsets.UTF_8));
            assertEquals("bye", second.toString(StandardCharsets.UTF_8));
        } finally {
            if (first != null) first.release();
            if (second != null) second.release();
        }

        assertNull(ch.readInbound());
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

This is a **second test method** placed inside the same class from Section 9.1, sharing the same imports. Once `writeInbound(input)` accepts the input, ownership of the inbound message transfers to the pipeline; the test does not call `input.release()` again. The decoder manages cumulation and provides references for emitted frames.

### 9.3. Test 3 — mark/reset, Peek, and Indices

```java
@Test
void markResetAndPeekRespectReaderIndex() {
    ByteBuf b = Unpooled.wrappedBuffer(
        new byte[] { 0x01, 0x02, 0x03, 0x04, 0x05 });
    try {
        assertEquals(0, b.readerIndex());
        assertEquals(5, b.writerIndex());

        int peek = b.getUnsignedShort(b.readerIndex());
        assertEquals(0x0102, peek);
        assertEquals(0, b.readerIndex()); // Peek does not consume.

        b.markReaderIndex();
        assertEquals(0x01020304, b.readInt());
        assertEquals(4, b.readerIndex());

        b.resetReaderIndex();
        assertEquals(0, b.readerIndex());
        assertEquals(0x01, b.readUnsignedByte());
    } finally {
        b.release();
    }
}
```

In a real test suite, you should also deliberately overwrite the mark twice to prove **a new mark overwrites the previous mark**, and test `readerIndex(savedIndex)` with independent checkpoints in nested parsers.

### 9.4. Test 4 — Writer Checkpoint Does Not Erase Physical Bytes

```java
@Test
void writerResetRollsBackLogicalLengthOnly() {
    ByteBuf b = Unpooled.buffer(8);
    try {
        b.writeByte(0x11);
        b.markWriterIndex();
        b.writeByte(0x22);

        assertEquals(2, b.writerIndex());

        b.resetWriterIndex();
        assertEquals(1, b.writerIndex());
        assertEquals(1, b.readableBytes());

        b.writeByte(0x33);
        assertEquals(2, b.writerIndex());
        assertEquals(0x11, b.readUnsignedByte());
        assertEquals(0x33, b.readUnsignedByte());
    } finally {
        b.release();
    }
}
```

The test does not assert that memory for `0x22` was wiped; in reality resetting the writer only changes the **logical data boundary**.

### 9.5. Test 5 — Invalid Frame Lengths

Cases:

- Negative header length.
- Header length exceeding `MAX_PAYLOAD`.
- Header length = 0 (if disallowed by the protocol).
- Header and payload never completing before timeout or channel close.

The decoder must distinguish **malformed** from **incomplete**. For malformed input, the code throws `CorruptedFrameException` (handled along Netty's codec exception path, possibly wrapped depending on version), and the application handler must enforce a close/error-reply policy. For incomplete input, a decoder cannot turn a silent connection into a timely error without a **timeout policy**.

A malformed-input test can assert the pipeline exception, whereas an integration test must verify the Channel does not retain buffered input indefinitely when a peer intentionally sends a valid length followed by only a few payload bytes.

## 10. Crucial Distinction: Reader Mark Does Not Replace Cumulation

There are three separate concerns:

1. **Byte ordering within a buffer:** managed by `readerIndex` and `writerIndex`.
2. **Rollback-capable read checkpoints:** supported by `markReaderIndex/resetReaderIndex` or `get*`.
3. **Retaining data across multiple socket reads:** managed by cumulation/decoders and ownership.

Only the first two belong to mark/peek techniques. A broken example:

```java
@Override
public void channelRead(
        ChannelHandlerContext ctx, Object msg) {
    ByteBuf chunk = (ByteBuf) msg;
    chunk.markReaderIndex();
    // Insufficient length-prefix -> reset.
    // Yet afterward chunk is released and expected to still exist next time.
}
```

Even though `readerIndex` was reset, if `chunk` is released and no component retains the bytes from that read, **the data is lost from parser state**. The right approach is `ByteToMessageDecoder`, `LengthFieldBasedFrameDecoder`, or a designed cumulation mechanism with memory bounds and ownership.

### 10.1. Why Should You Not Store a Mark Across Callbacks as a Permanent Address?

`ByteToMessageDecoder` may compact, swap cumulation buffers, or free consumed regions depending on runtime policies and conditions. An **old buffer's absolute index** may no longer point to the same byte in the new buffer. Therefore:

- Marking and resetting within the **same `decode` invocation** as shown in the example is clean.
- Never store an old `readerIndex` in state and expect it to point to the same byte across multiple `decode` calls when cumulation changes.
- Never retain an old inbound `ByteBuf` across callbacks without holding an appropriate reference.
- For long-lived state-machine parsers, design **logical states** (header/body phase, remaining byte count) and let the decoder manage bytes instead of holding raw "pointers" into a changing buffer.

### 10.2. `discardReadBytes()` and `clear()` Can Invalidate Checkpoints

`discardReadBytes()` can shift unread bytes to the start of the buffer, changing index values; `clear()` resets `readerIndex`/`writerIndex` for reuse. In these cases, **never assume** an earlier checkpoint still refers to the same physical or logical bytes.

When code manages cumulation itself and needs to compact, finish any parse/rollback **before** compacting and recompute positions after transforming the buffer. Never attempt to reset to an old marked index that now exceeds current bounds.

## 11. Ownership, Slices, and Reference Counting When Peeking

### 11.1. get and mark/reset Do Not Change refCnt

Calling `getByte`, `getInt`, `markReaderIndex`, and `resetReaderIndex` **does not increment or decrement the reference count**. They only inspect data or adjust indices.

Reference counting governs **buffer lifetime**, not read position:

- A newly created `ByteBuf` usually starts with `refCnt() == 1`.
- `retain()` increments the reference count so another owner can hold lifetime.
- `release()` decrements the reference count per contract; when it reaches 0, the buffer is no longer valid to access.
- `slice()`/`duplicate()` normally create views sharing backing data **without adding a separate reference count**.
- `retainedSlice()`/`retainedDuplicate()` create corresponding views while retaining an additional reference.

### 11.2. Distinguishing readSlice and readRetainedSlice

```java
ByteBuf frame = in.readSlice(length);
```

`readSlice(length)` advances `readerIndex` and creates a shared-memory view **without retaining**. If you pass that view to a downstream handler and the decoder's cumulation is later released or altered, the view can become invalid. When using `ByteToMessageDecoder` to emit buffers downstream, the normally safe pattern is:

```java
ByteBuf frame = in.readRetainedSlice(length);
out.add(frame);
```

This is an **ownership transfer**: the receiving handler/consumer must release the frame when finished. With default `SimpleChannelInboundHandler<ByteBuf>`, the input frame is auto-released after `channelRead0`. If a handler keeps the frame for async work, copy or retain before the callback ends, then release exactly once when finished.

### 11.3. Never Peek After a Buffer Is Released

```java
ByteBuf b = Unpooled.wrappedBuffer(new byte[] { 1, 2, 3 });
b.release();

// WRONG: b.getByte(0), b.resetReaderIndex(), b.readByte()
// are all unsafe because lifetime has ended.
```

A mark is not a "ticket" keeping memory alive. Especially in `SimpleChannelInboundHandler<ByteBuf>`, input is auto-released after the callback; never store `ByteBuf` in a field and peek inside a scheduled task without copying or retaining.

## 12. Variable-Length Headers, Magic/Version, and Multi-Branch Parsers

Not every protocol has only an `int length` header. Suppose a frame has:

```text
[magic: 2 bytes][version: 1 byte][flags: 1 byte]
[payloadLength: 2 bytes unsigned][payload]
```

The fixed header total is 6 bytes. We can **peek first** to decide how to proceed:

```java
import io.netty.buffer.ByteBuf;
import io.netty.handler.codec.CorruptedFrameException;

static final int HEADER_BYTES = 6;
static final int MAGIC = 0xCAFE;
static final int MAX_PAYLOAD = 8192;

// Inside decode() of ByteToMessageDecoder.
if (in.readableBytes() < HEADER_BYTES) {
    return;
}

int start = in.readerIndex();
int magic = in.getUnsignedShort(start);
int version = in.getUnsignedByte(start + 2);
int flags = in.getUnsignedByte(start + 3);
int length = in.getUnsignedShort(start + 4);

if (magic != MAGIC) {
    throw new CorruptedFrameException("Bad magic");
}
if (version != 1) {
    throw new CorruptedFrameException("Unsupported version");
}
if ((flags & 0xF0) != 0) {
    throw new CorruptedFrameException("Reserved flags not zero");
}
if (length > MAX_PAYLOAD) {
    throw new CorruptedFrameException("Payload too large");
}
if (in.readableBytes() - HEADER_BYTES < length) {
    return; // Header and payload remain completely unconsumed.
}

in.skipBytes(HEADER_BYTES);
out.add(in.readRetainedSlice(length));
```

Every offset is computed **from the current `readerIndex`**, never hardcoded starting at 0. A cumulation buffer may hold prior consumed frames, so `getUnsignedShort(0)` is usually wrong.

### 12.1. When Is mark/reset Better Than Peeking?

If a protocol has variable-length branches—for example, an optional field present only when a flags bit is set—code can be clearer when you:

1. Mark the start of the structure being parsed.
2. Read fields sequentially with `read*`.
3. Before each variable-length section, check `readableBytes()`.
4. If input is short, reset back to the start of the structure.
5. If input is complete, commit the index.

Keep one strict boundary in mind: **one mark is not a stack**. For nested parsers, save `int start = readerIndex()` per layer and restore with `readerIndex(start)` safely, or split into a parser with explicit logical state.

## 13. Untrusted Input: Validate Before Allocating or Retaining Buffers

### 13.1. Never Allocate Based on an Unvalidated Length

If a peer controls the four header bytes, it can send a value like `0x7FFFFFFF`. If the server runs:

```java
int length = in.readInt();
ByteBuf payload = ctx.alloc().buffer(length); // Dangerous if unvalidated.
```

a single request can cause huge allocations, OOM, or prolonged cumulation. Instead:

- Verify sufficient header bytes have arrived.
- Parse length and reject if negative, above `MAX_PAYLOAD`, or invalid per protocol.
- Verify available byte count before reading the payload.
- Limit total accumulated bytes, in-flight requests, connections, and time allowed to complete a frame.
- Enforce timeouts for peers intentionally sending partial headers/bodies and stalling (*slow client*).

### 13.2. Never Use Exceptions as Normal Control Flow for Missing Bytes

An anti-pattern:

```java
try {
    int length = in.readInt(); // Did not check sufficient header.
    // ...
} catch (IndexOutOfBoundsException ignored) {
    return;
}
```

This is unclear: if `readerIndex` already moved in earlier steps, catching without resetting leaves the parser misaligned; meanwhile exceptions incur overhead and easily mask real bugs. Better:

```java
if (in.readableBytes() < 4) return;

in.markReaderIndex();
int length = in.readInt();

// After validating length, if payload is incomplete:
if (in.readableBytes() < length) {
    in.resetReaderIndex();
    return;
}
```

Validate negative/over-limit `length` before the comparison above. Avoid `int` addition `length + HEADER` if input could overflow; compare using `readableBytes() - HEADER` or validate bounds first.

### 13.3. Security Properties of resetWriterIndex and clear

`resetWriterIndex()`, `readerIndex(0)`, and `clear()` **do not erase memory contents**. Never use them to "scrub" tokens, passwords, or keys before returning a pooled buffer to the allocator. Handling sensitive data requires lifetime policies, minimizing secret retention, and performing zeroization appropriate to the contract and environment; never assume a pool zeroes bytes before reuse.

### 13.4. Stopping Slowloris at the Protocol Layer

A peer can send a valid 1 MiB length header and then trickle 1 byte per minute. Mark/reset protects **parser correctness**, but does not by itself prevent memory exhaustion or connection starvation.

You need:

- Frame-completion timeouts, byte quotas per connection, and idle connection policies.
- Limits on connections with incomplete handshakes/requests.
- Admission control and monitoring for CPU/heap/direct memory.
- Metrics for incomplete frames, malformed lengths, decode failures, and timed-out connections.
- Policies to close or rate-limit misbehaving peers without blocking the `EventLoop` with `Thread.sleep()`.

## 14. Connections to EventLoop, Backpressure, TLS, and UDP

### 14.1. EventLoop Never Waits for a Complete Frame

When `decode(...)` sees missing bytes and returns, Netty yields control back to the `EventLoop`, which continues servicing other Channels. **Never** write:

```java
while (in.readableBytes() < expected) {
    Thread.sleep(10); // WRONG on EventLoop; new bytes cannot be processed.
}
```

Likewise, never use `Future.get()` or synchronous I/O to wait for a peer to send more payload. Waiting happens **asynchronously across `channelRead` events**. `EmbeddedChannel` and integration tests must verify the decoder still succeeds when remaining input arrives later.

### 14.2. Backpressure Is Still Necessary

A correct parser does not solve slow downstream processing. When complete frames are produced faster than consumed, the system can accumulate:

- Decoded `ByteBuf` instances waiting for handlers/workers.
- Tasks in business executor queues.
- Responses in outbound pending buffers.
- Data in kernel socket receive/send buffers.

Apply frame-size limits, bounded executor queues, in-flight limits, `WriteBufferWaterMark`, `Channel.isWritable()`, and appropriate timeouts. `AUTO_READ=false` can be used conditionally to throttle TCP reads, provided there is a clear resume mechanism; never sleep to "slow down" an I/O thread.

### 14.3. TLS Does Not Replace Framing

When running TCP+TLS, `SslHandler` handles TLS encryption/decryption, after which the application still receives plaintext **as a byte stream** with no built-in application message boundaries. Typical pipeline order:

```text
HEAD
  SslHandler                      TLS decrypt/encrypt
  ProbeFrameDecoder               4-byte length + payload
  BusinessHandler                 handles one ByteBuf frame
TAIL
```

If there is an outbound encoder, position it so `ctx.writeAndFlush(...)` from the business handler passes through the encoder and then `SslHandler` before reaching the socket. `channelActive()` does not guarantee the TLS handshake succeeded; monitor `SslHandler.handshakeFuture()` if business logic requires the secure channel to be ready.

### 14.4. UDP Preserves Datagram Boundaries Yet Still Supports Peeking

With UDP, Netty typically delivers a `DatagramPacket` containing `ByteBuf content()` to the handler. Datagram boundaries are preserved per packet, unlike a TCP stream. Still, you can use `content().getUnsignedShort(...)` to peek at header/version/length without moving `readerIndex`, after checking `readableBytes()`.

If a packet lacks a complete header or its length disagrees with actual content, the application usually **drops the packet and records a metric**, rather than waiting for "the next read to append the rest" unless a custom protocol implements fragmentation/reassembly. Never assume a single UDP datagram is split across multiple `channelRead` events like a TCP byte stream.

When using `SimpleChannelInboundHandler<DatagramPacket>`, input is normally auto-released after the callback; if retaining payload for async work, copy/retain and release properly.

## 15. Technique Selection Table and Common Pitfalls

### 15.1. Choosing How to Read by Scenario

| Need | Recommended approach | Reason |
| --- | --- | --- |
| Only inspecting magic/version/length at current position | `get*` after checking `readableBytes()`. | Does not alter state; commit decision is clear. |
| Parsing multiple sequential fields when payload may be short | `markReaderIndex` → `read*` → `resetReaderIndex` if short. | Supports speculative read and rollback. |
| Parser with nested checkpoints | Store `int start` per layer and restore safely. | A `ByteBuf` mark is not a stack. |
| Reading a complete frame and passing to a consumer | `readRetainedSlice(length)` or copy with explicit ownership. | Consumes data and preserves message lifetime. |
| Creating a header before payload length is known | Reserve header with `writeInt(0)`, then `setInt(headerIndex, len)`. | Avoids backing up `writerIndex` to fill length. |
| Speculatively writing local buffer then discarding scratch write | `markWriterIndex` / `resetWriterIndex` before ownership transfer. | Logical rollback only; does not erase bytes or undo socket writes. |
| Standard length-prefixed TCP framing | `LengthFieldBasedFrameDecoder`. | Avoids manual cumulation and common framing bugs. |
| Complex custom protocol parser | `ByteToMessageDecoder` + controlled state/mark/peek. | Focus on frame semantics while Netty manages input. |

### 15.2. Symptoms and Diagnosis

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Header decoded as an abnormally huge number | Endianness mismatch, desync, reading payload by mistake. | Check read/peek offsets, log bounded hex dump, reset on short input. |
| After second read, decoder keeps waiting forever | Forgot to reset `readerIndex` when payload was short after reading header. | Restore in incomplete branch; test split frames. |
| Decoder emits message with only 2 header bytes | Used `capacity()` instead of `readableBytes()`. | Check readable region before any `get*`. |
| Second frame in one chunk gets lost | `decode` only ran once or consumed wrong index. | Verify `decode` progress; test multi-frame buffers. |
| `IllegalReferenceCountException` downstream | Emitted unretained `readSlice` then owner released, or consumer kept buffer after auto-release. | Use `readRetainedSlice`/retain/copy and proper cleanup. |
| `resetReaderIndex()` jumps to unexpected position | Mark overwritten by an inner parser. | Use local checkpoints for multi-layer parsers. |
| `resetReaderIndex()` throws error | Mark invalid relative to current `writerIndex`. | Never reset across `clear`/compaction/buffer swaps. |
| `resetWriterIndex()` throws error | Writer mark precedes current `readerIndex`. | Never read past checkpoint before writer rollback. |
| Secret bytes remain in memory after reset | Confused index reset with physical erasure. | Establish a separate sensitive-data protection policy. |
| Peer sending partial payload exhausts RAM | Decoder accumulates without timeout or quota. | Frame deadlines, connection limits, resource monitoring. |
| Client cannot decode responses | Missing outbound length-prefix encoder. | Place `LengthFieldPrepender` on the outbound path. |
| EventLoop freezes when payload is incomplete | Using sleep/busy-wait for more bytes. | Return from `decode` and let Netty invoke again on new input. |

## 16. Practice Exercises and Self-Check Questions

### 16.1. Practice Exercise A — Predict Indices by Hand

Given a buffer with `capacity=16`, `readerIndex=0`, and `writerIndex=0`. Execute sequentially:

1. `writeInt(0x01020304)`.
2. `writeByte(0x05)`.
3. `markReaderIndex()`.
4. `readUnsignedShort()`.
5. `getUnsignedByte(readerIndex())`.
6. `resetReaderIndex()`.
7. `readInt()`.

Record `readerIndex`, `writerIndex`, and `readableBytes` after each operation. Verify with a JUnit test using assertions; note step 5 **does not move indices**.

### 16.2. Practice Exercise B — Implement Two Equivalent Decoders

For the same TCP length-prefix protocol, implement:

- `ProbeFrameDecoder` using `markReaderIndex/readInt/resetReaderIndex`.
- `PeekFrameDecoder` using `getInt/skipBytes`.

Run identical test cases: split header, three-way split payload, two frames in one chunk, empty frame, negative length, length over 1 MiB. Verify both decoders produce the **exact same payload sequence and error behavior** (not necessarily the exact same wrapper exception class across Netty versions).

### 16.3. Practice Exercise C — Verify Ownership and Leaks

Using `EmbeddedChannel`, read inbound `ByteBuf` outputs produced by the decoder and release them. Omit release in a controlled test to inspect leak warnings (if detectable by the tool), then fix it. Try replacing `readRetainedSlice` with `readSlice` in the decoder; explain why an unretained view becomes invalid when the owner's lifetime changes. Never induce leaks intentionally in production environments.

### 16.4. Practice Exercise D — Parser with Magic/Version

Use the 6-byte `magic/version/flags/length` header from Section 12. Write a validator using `get*`; then write a `mark/read/reset` version with identical semantics. Add tests for unsupported version, reserved flags, and over-limit length. On error, the application must enforce a reject/close policy rather than buffering infinitely.

### 16.5. Practice Exercise E — Observing Backpressure and Slow Clients

Have a TCP client send a valid header and trickle the payload slowly. Measure connections awaiting frames, cumulation volume, timeouts, and EventLoop lag. Add frame-completion limits/deadlines. Verify the server keeps serving other connections because the decoder **returns on insufficient bytes** instead of blocking the EventLoop.

### 16.6. Self-Check Questions

1. What is the valid relationship among `readerIndex`, `writerIndex`, and `capacity`?
2. When calling `readInt()` vs. `getInt(readerIndex())`, how do indices change?
3. When should you prefer `markReaderIndex`/`resetReaderIndex` over `get*`?
4. How many sequential reader marks can one `ByteBuf` hold under the standard API?
5. Why does `capacity() >= 4` not guarantee 4 valid header bytes exist?
6. If you read the length header and discover the payload is incomplete, why must you reset back to the start of the frame before returning?
7. What is the difference between an **incomplete** frame and a **malformed** frame?
8. Does `resetWriterIndex()` erase previously written bytes or recall data already sent over the socket?
9. Does `setInt(headerIndex, length)` automatically advance `writerIndex`?
10. Why is `ByteToMessageDecoder` more useful than calling mark/reset on individual received chunks?
11. How does `readSlice(length)` differ from `readRetainedSlice(length)` regarding reference count?
12. Why must an `EmbeddedChannel` test release a `ByteBuf` retrieved from `readInbound()`?
13. If one chunk contains two frames, what must the decoder handle and test?
14. What bugs can big-endian vs. little-endian mismatches cause between sender and receiver?
15. Why must `clear()` never be used to wipe sensitive information?
16. In UDP, if content lacks a full header, should you wait for subsequent datagrams or handle it as an invalid packet?
17. Why can resetting `readerIndex` never preserve the data of an already-released `ByteBuf`?
18. Does mark/reset stop a slow client from exhausting memory, or are timeouts, quotas, and backpressure still required?

**Conclusion:** `markReaderIndex()/resetReaderIndex()` enables **speculative reads with rollback** when data is short; `get*()` enables **peeking without mutating `readerIndex`**; and `markWriterIndex()/resetWriterIndex()` only restores **logical write boundaries**, without erasing bytes. Over TCP, pair these techniques with an accumulating decoder like `ByteToMessageDecoder`, validate lengths before reading, preserve `ByteBuf` ownership properly via retain/copy/release, never block the `EventLoop`, and bound resources. Whenever a parser is unsure a complete frame is present, the right choice is usually to **return without consuming incomplete data** so the next receive can proceed safely.

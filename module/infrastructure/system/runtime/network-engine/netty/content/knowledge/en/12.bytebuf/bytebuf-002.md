# capacity, maxCapacity, readerIndex, and writerIndex

> **Chapter: ByteBuf**  
> **Context:** Module `RUNTIME_NETWORK_ENGINE_NETTY` focuses on building asynchronous clients and servers with Netty, handling TCP/UDP, codecs, pipelines, and proper `ByteBuf` management. This lesson focuses on the **capacity** and **two read/write indices** of `ByteBuf`, before connecting them to reference counting, backpressure, `EmbeddedChannel`, and the rule of not blocking the `EventLoop`.

## 1. What Problem Does ByteBuf Solve?

Networks transmit **bytes**, whereas applications need to read integers, strings, length prefixes, binary messages, headers, or protocol-specific payloads. Netty provides `io.netty.buffer.ByteBuf` to manage byte memory and perform efficient read/write operations.

Unlike a `byte[]` array that only carries data and length, `ByteBuf` carries **buffer state**:

- **`capacity()`:** the number of bytes the buffer can currently hold.
- **`maxCapacity()`:** the maximum capacity limit permitted by that buffer type.
- **`readerIndex()`:** the starting index of the **unread** data region.
- **`writerIndex()`:** the ending index of the **validly written** data region.
- It also tracks reference count, allocator, heap/direct storage type, expandability, and shared-memory views (`slice`/`duplicate`).

A TCP frame often arrives **in multiple fragments**, or multiple frames can arrive in a single read. Without understanding `readerIndex` and `writerIndex`, a decoder can easily read too early, skip unprocessed bytes, hold onto buffers too long, or corrupt the protocol.

The goal of this lesson is to let you answer accurately: "Which bytes already contain data? Which bytes have been read? Is there room to write? When does capacity need to grow, and when can it no longer grow?"

## 2. The Four-Number Model: Core Invariant

For a normal readable/writable `ByteBuf`, these values always satisfy:

\[
0 \leq \text{readerIndex} \leq \text{writerIndex} \leq \text{capacity} \leq \text{maxCapacity}
\]

This is the **single most important invariant to remember**.

Suppose a buffer has:

~~~text
capacity     = 16
maxCapacity  = 64
readerIndex  =  5
writerIndex  = 11
~~~

We have the following diagram:

~~~text
                 readerIndex=5         writerIndex=11  capacity=16
                       |                    |             |
                       v                    v             v
index:   0 1 2 3 4 | 5 6 7 8 9 10 | 11 12 13 14 15
         └─────────┘ └────────────┘ └────────────────┘
            (A)          (B)               (C)

(A) Read / skipped bytes          : [0, 5)
(B) Readable bytes                : [5, 11)
(C) Currently writable space      : [11, 16)

If capacity growth is allowed, total capacity may reach maxCapacity=64.
~~~

The segments use **half-open intervals** `[start, end)`: including `start` and excluding `end`. The region `[readerIndex, writerIndex)` contains exactly `writerIndex - readerIndex` readable bytes.

### 2.1. Formulas to Memorize

| Quantity | Formula / API | Above example |
|---|---|---:|
| Total current capacity | `capacity()` | 16 |
| Maximum allowed capacity | `maxCapacity()` | 64 |
| Readable bytes remaining | `readableBytes() = writerIndex - readerIndex` | 6 |
| Free bytes writable **immediately** | `writableBytes() = capacity - writerIndex` | 5 |
| Additional bytes writable if expanded to max | `maxWritableBytes() = maxCapacity - writerIndex` | 53 |
| Already read / traversed region | `[0, readerIndex)` | 5 bytes |
| Validly written region | `[0, writerIndex)` | 11 bytes |

These formulas do not imply that `[0, readerIndex)` has been wiped from RAM: bytes may still remain in memory, but they **no longer belong to the valid sequential read region**.

### 2.2. capacity Is Not writerIndex

A newly created `ByteBuf` with `capacity=16` typically has:

~~~text
readerIndex=0
writerIndex=0
readableBytes=0
writableBytes=16
~~~

Even though space for 16 bytes has been allocated, **no bytes have been written yet**. Therefore, you cannot call `readInt()` merely because `capacity() >= 4`; you must check `readableBytes() >= 4` or `isReadable(4)`.

### 2.3. maxCapacity Does Not Mean Allocated Capacity

`maxCapacity()` is the **permitted limit**, not memory already allocated. A buffer with `capacity=16` and `maxCapacity=1024` does not necessarily occupy 1024 data bytes up front. As more is written, the allocator/implementation can expand `capacity` gradually; the actual allocation behavior depends on the buffer type.

Conversely, a large `maxCapacity` does not prove the application has sufficient heap/direct memory in every situation. Expansion can fail due to resource exhaustion or allocator limits.

## 3. Creating ByteBuf with capacity and maxCapacity

### 3.1. Example Using Unpooled

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

public final class AllocateExample {
    public static void main(String[] args) {
        ByteBuf buf = Unpooled.buffer(8, 32);
        try {
            System.out.println("capacity=" + buf.capacity());       // 8
            System.out.println("maxCapacity=" + buf.maxCapacity()); // 32
            System.out.println("reader=" + buf.readerIndex());      // 0
            System.out.println("writer=" + buf.writerIndex());      // 0
        } finally {
            buf.release();
        }
    }
}
~~~

`Unpooled.buffer(8, 32)` illustrates a buffer with initial capacity 8 and `maxCapacity` 32. `release()` ends the example code's ownership. When using `ByteBuf` inside a Netty pipeline, **do not release arbitrarily** if the message has already been forwarded or handed off to the framework.

### 3.2. Allocating from a Channel Allocator

Inside a handler, you usually use the Channel's allocator:

~~~java
ByteBuf out = ctx.alloc().buffer(128, 4096);
try {
    // Build a message or write data.
    out.writeInt(42);
    consumeLocally(out);
} finally {
    out.release(); // Only valid if consumeLocally does NOT take ownership.
}
~~~

`consumeLocally` is an illustrative method. If replaced with `ctx.writeAndFlush(out)`, you **must not** release `out` in `finally` as in this example because ownership of the outbound message has transferred to Netty. Reference count management is detailed in Section 11.

### 3.3. Not Every ByteBuf Can Expand

| Creation style / view | Key characteristics to note |
|---|---|
| `Unpooled.buffer(initial, max)` | Typically expandable up to the configured limit |
| `ctx.alloc().buffer(initial, max)` | Allocator chooses an appropriate pooled/heap/direct implementation |
| `Unpooled.wrappedBuffer(byte[])` | Typically wraps fixed storage; do not assume it can grow |
| `slice(...)` / `readSlice(...)` | A view over another buffer's memory, with capacity bounded by the slice |
| `duplicate()` | A view of the same memory with separate indices, still sharing underlying data |
| Read-only view | Cannot be written to even with valid `capacity` and `writerIndex` values |

Therefore, check the contract of the **buffer type in use**. Do not write logic assuming "every `ByteBuf` can grow `capacity` up to `maxCapacity`" when handling slices, wrapped buffers, or read-only views.

## 4. How Do readerIndex and writerIndex Change on Read/Write?

The `read*` and `write*` methods normally operate sequentially at the current index:

~~~text
readXxx()   reads from readerIndex  → advances readerIndex by bytes read
writeXxx()  writes at writerIndex   → advances writerIndex by bytes written
~~~

Conversely, `get*` and `set*` access at a **specified offset** and generally **do not change** the two indices.

### 4.1. Sequential Operations

~~~java
ByteBuf buf = Unpooled.buffer(8, 16);
try {
    buf.writeByte(0x11);
    buf.writeShort(0x2233);
    buf.writeByte(0x44);

    // readerIndex=0, writerIndex=4, readableBytes=4
    int first = buf.readUnsignedByte();   // 0x11
    int next = buf.readUnsignedShort();   // 0x2233

    // readerIndex=3, writerIndex=4, readableBytes=1
    int last = buf.readUnsignedByte();    // 0x44
    // readerIndex=4, writerIndex=4, no data left to read.
} finally {
    buf.release();
}
~~~

Netty defaults to big-endian for standard integer read/write methods; `readIntLE()`/`writeIntLE()` variants or order-swapping views exist when a protocol requires little-endian.

A single `readInt()` requires **at least 4 readable bytes**, not merely `capacity >= 4`.

### 4.2. Table of API Effects on the Two Indices

| API | `readerIndex` | `writerIndex` | Meaning |
|---|---|---|---|
| `writeByte(v)` | Unchanged | +1 | Writes one byte at writer |
| `writeInt(v)` | Unchanged | +4 | Writes four bytes |
| `writeBytes(src)` | Unchanged | + bytes written | Writes multiple bytes |
| `readByte()` | +1 | Unchanged | Consumes one byte |
| `readInt()` | +4 | Unchanged | Consumes four bytes |
| `skipBytes(n)` | +n | Unchanged | Skips n readable bytes |
| `getByte(i)` | Unchanged | Unchanged | Absolute read at i |
| `setByte(i, v)` | Unchanged | Unchanged | Absolute write at i |
| `getInt(i)` / `setInt(i,v)` | Unchanged | Unchanged | Reads/writes at a fixed offset |
| `clear()` | Set to 0 | Set to 0 | Resets indices, **does not clear memory** |
| `markReaderIndex()` | Unchanged | Unchanged | Records reader checkpoint |
| `resetReaderIndex()` | Restores to mark | Unchanged | Rolls back when parsing lacks enough data |
| `discardReadBytes()` | Set to 0 | Decreases by old `readerIndex` | Compacts readable region to the front |

Note that read/write operations only update indices when they succeed; exceeding bounds may throw `IndexOutOfBoundsException`.

### 4.3. getByte and setByte Do Not Make Data "Automatically Readable"

Example:

~~~java
ByteBuf buf = Unpooled.buffer(8, 16);
try {
    buf.setByte(0, 0x41);

    System.out.println(buf.writerIndex()); // 0
    System.out.println(buf.readableBytes()); // 0

    // Byte at offset 0 was set, but sequential readable region is still empty.
    buf.writerIndex(1); // Only do this when certain [0,1) bytes are valid.
    System.out.println(buf.readUnsignedByte()); // 0x41
} finally {
    buf.release();
}
~~~

Here `setByte` can write within `[0, capacity)`, but it **does not automatically raise `writerIndex`**. If you manually move `writerIndex` past bytes that were not actually initialized, the application can accidentally read or leak stale data. In most message-building code, prefer `writeByte`/`writeBytes` over combining `set...` with manual index adjustments.

## 5. Step-by-Step State Diagrams

Starting with:

~~~text
ByteBuf(capacity=8, maxCapacity=16)
readerIndex=0, writerIndex=0

0        7
|--------|   all unwritten
 ^R,W
~~~

After `writeBytes(new byte[]{'N','e','t','t','y'})`:

~~~text
index:    0   1   2   3   4  |  5   6   7
value:    N   e   t   t   y  |  (empty space)
         └────── readable ──┘
readerIndex=0
writerIndex=5
capacity=8
readableBytes=5
writableBytes=3
~~~

After calling `readByte()` twice:

~~~text
index:   0   1  |  2   3   4  |  5   6   7
         N   e  |  t   t   y  |  (empty)
         read      readable
readerIndex=2
writerIndex=5
capacity=8
readableBytes=3
writableBytes=3
~~~

Then `writeBytes(new byte[]{'4','2','!'})`:

~~~text
index:   0   1 |  2   3   4   5   6   7
         N   e |  t   t   y   4   2   !
readerIndex=2
writerIndex=8
capacity=8
writableBytes=0
~~~

**Very important:** reading advanced `readerIndex` but **did not lower `writerIndex`** and did not automatically "reclaim" the front of the buffer. When `writerIndex == capacity`, current `writableBytes()` is 0 even though `readerIndex > 0`.

Context-dependent solutions: (a) expand capacity if allowed, (b) shift unread bytes to the front with `discardReadBytes()`, or (c) allocate a new buffer or let a Netty codec manage cumulation.

## 6. Writing Past Capacity: ensureWritable and maxCapacity

### 6.1. Distinguishing writableBytes from maxWritableBytes

Suppose:

~~~text
capacity=8, maxCapacity=32, readerIndex=2, writerIndex=8
~~~

We have:

~~~text
readableBytes()     = 8 - 2 = 6
writableBytes()     = 8 - 8 = 0
maxWritableBytes()  = 32 - 8 = 24
~~~

There is no space to write **immediately**, yet on an expandable buffer Netty can raise `capacity` to write more. Do not read `writableBytes() == 0` and conclude the buffer has reached `maxCapacity`.

### 6.2. ensureWritable(minWritableBytes)

~~~java
ByteBuf buf = Unpooled.buffer(4, 16);
try {
    buf.writeInt(0x01020304);

    // readerIndex=0, writerIndex=4, capacity=4, writableBytes=0
    buf.ensureWritable(4);

    // If successful, free space is at least 4 bytes.
    // Netty may grow capacity per allocator strategy;
    // do not assume the new capacity equals exactly 8.
    buf.writeInt(0x05060708);

    // writerIndex=8, readableBytes=8
} finally {
    buf.release();
}
~~~

`ensureWritable(4)` guarantees enough writable space for 4 bytes if possible; it does **not write 4 bytes** and does not alter `writerIndex`. If the request exceeds `maxCapacity` or cannot be allocated/resized, the operation can fail (e.g., `IndexOutOfBoundsException`). Never assume expansion always succeeds.

### 6.3. When Does maxCapacity Prevent Writing?

~~~java
ByteBuf buf = Unpooled.buffer(4, 6);
try {
    buf.writeInt(100); // writerIndex=4
    buf.ensureWritable(2); // May expand up to >=6.

    // writerIndex is still 4 after ensureWritable(2).
    // Requesting 3 more bytes exceeds maxCapacity 6:
    // buf.ensureWritable(3); // Will fail.
} finally {
    buf.release();
}
~~~

Two separate checks are required:

- **Logical limit:** Is `writerIndex + minWritableBytes <= maxCapacity`?
- **Practical capability:** Can the implementation and memory allocator actually expand?

`maxCapacity` is the limit of a **single buffer**, not a memory quota for the entire application. A server with 10,000 Channels where each Channel holds up to a 1 MiB buffer still faces severe memory pressure.

### 6.4. capacity(newCapacity) and Memory Changes

Some buffer types support:

~~~java
buf.capacity(128);
~~~

If capacity needs to be changed directly, verify the buffer type and the range `0 <= newCapacity <= maxCapacity`. When **shrinking** capacity, data truncated beyond the new limit cannot be preserved; indices may also be adjusted to maintain invariants. Do not arbitrarily shrink a buffer holding pending frames.

For pooled/direct buffers, growing capacity may involve reallocating or moving the memory region. When holding a `slice`, `duplicate`, `ByteBuffer.nioBuffer()`, or underlying references, do not assume the original region remains valid after resize or release. Check the buffer type's contract and manage references properly.

## 7. mark/reset: Speculatively Reading a Header When a TCP Frame Is Incomplete

TCP is a **byte stream**; there is no guarantee each `channelRead` carries a complete frame. A decoder may see 2 of 4 length-prefix bytes and have to **wait for more data**.

### 7.1. Wrong: Reading the Header Before Enough Bytes Arrive

~~~java
int length = in.readInt(); // May throw IndexOutOfBoundsException.
~~~

If `in.readableBytes() < 4`, the header is not yet complete. Even when the full header is present but the payload is incomplete, the code must preserve state to retry when more bytes arrive.

### 7.2. Right: Check First, Then Mark readerIndex

Conceptual example:

~~~java
if (in.readableBytes() < 4) {
    return;
}

in.markReaderIndex();
int length = in.readInt();

if (length < 0 || length > MAX_FRAME_BYTES) {
    throw new CorruptedFrameException("Invalid length: " + length);
}

if (in.readableBytes() < length) {
    // Payload incomplete; restore reader before the header.
    in.resetReaderIndex();
    return;
}

// Frame has enough bytes here; payload can be consumed.
ByteBuf payload = in.readRetainedSlice(length);
out.add(payload); // Transfer ownership to decoder pipeline.
~~~

`MAX_FRAME_BYTES` and `out` are decoder variables, not built-in Netty fields. This code must reside inside a decoder with a **byte cumulation mechanism** if it is to wait for frames spanning multiple TCP reads. **Merely calling `resetReaderIndex` on a buffer received in `ChannelInboundHandlerAdapter` does not make Netty keep that buffer automatically**; a component such as `ByteToMessageDecoder` is required to manage cumulation and ownership.

### 7.3. Minimal ByteToMessageDecoder Example

Using Netty 4.1.x, Java 11+:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import java.util.List;

public final class LengthPrefixFrameDecoder extends ByteToMessageDecoder {
    private static final int HEADER_BYTES = 4;
    private static final int MAX_PAYLOAD_BYTES = 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) throws Exception {

        if (in.readableBytes() < HEADER_BYTES) {
            return;
        }

        in.markReaderIndex();
        int length = in.readInt();

        if (length < 0 || length > MAX_PAYLOAD_BYTES) {
            throw new CorruptedFrameException(
                "Invalid payload length: " + length
            );
        }

        if (in.readableBytes() < length) {
            in.resetReaderIndex();
            return;
        }

        // readRetainedSlice increments ref count so payload survives
        // after the decoder processes/releases cumulation.
        out.add(in.readRetainedSlice(length));
    }
}
~~~

**Flow:** read all 4 header bytes → validate length → if payload is short, reset before header → once payload is complete, create a retained slice as a frame and pass it down the pipeline.

Key notes:

- `ByteToMessageDecoder` manages an accumulation buffer (cumulation) across multiple `channelRead` calls; create a **dedicated decoder instance per Channel**, and do not carelessly annotate it `@Sharable`.
- Never emit a frame with an unvalidated `length`, as it can cause unbounded allocation or protocol errors.
- `readRetainedSlice(length)` produces a `ByteBuf` with its own ownership sharing underlying memory; downstream handlers must process and release it per contract.
- When custom logic is not required, `LengthFieldBasedFrameDecoder` handles most standard length-prefix cases and provides options for length field offset/stripping.
- Never block the `EventLoop` with `sleep`, polling, or synchronous socket reads to "wait for the header"; simply **return** and let Netty invoke the decoder again when more data arrives.

### 7.4. Distinguishing Frame Length from Capacity

A client sending a 16 MiB length prefix does not mean the server should automatically create a `ByteBuf(capacity=16MiB)`. First enforce **protocol limits**, connection limits, and memory budgets. A buffer's `maxCapacity` is no substitute for `MAX_PAYLOAD_BYTES` in the decoder.

## 8. clear, setIndex, and Direct Index-Modification APIs

### 8.1. clear() Is a Logical Reset, Not Memory Zeroing

~~~java
ByteBuf buf = Unpooled.buffer(8, 16);
try {
    buf.writeBytes(new byte[] {1, 2, 3});

    buf.clear();

    // readerIndex=0, writerIndex=0
    // capacity is still 8; maxCapacity is still 16.
    // Old data is NOT guaranteed to be erased from memory.
} finally {
    buf.release();
}
~~~

`clear()` does not call `release()` and does not allocate a new buffer. It only resets `readerIndex` and `writerIndex` to 0 and usually retains the current memory region.

**Security:** never use `clear()` as a mechanism to erase passwords, tokens, or encryption keys from RAM. When sensitive data must be cleared, an appropriate memory-handling policy is required; even when overwriting content, copies and regions created by TLS/codecs/OS must still be considered.

### 8.2. Manual Index Adjustment Is Error-Prone

`ByteBuf` permits:

~~~java
buf.readerIndex(newReaderIndex);
buf.writerIndex(newWriterIndex);
buf.setIndex(newReaderIndex, newWriterIndex);
~~~

Calls must satisfy `0 <= readerIndex <= writerIndex <= capacity`. For example:

- Setting `readerIndex` past `writerIndex` is invalid.
- Setting `writerIndex` past `capacity` is invalid.
- Advancing `writerIndex` after `setByte(...)` is only valid if every byte marked readable has genuinely been initialized.
- Lowering `writerIndex` can remove previously written data from the readable region, even though the physical bytes remain in memory.

In typical code, prefer `read*`/`write*` and only adjust indices directly when you thoroughly understand the framing protocol.

### 8.3. markReaderIndex and resetReaderIndex

~~~java
ByteBuf buf = Unpooled.wrappedBuffer(new byte[] {0x01, 0x02, 0x03});
try {
    buf.markReaderIndex(); // readerIndex=0
    int a = buf.readUnsignedByte(); // readerIndex=1
    int b = buf.readUnsignedByte(); // readerIndex=2

    // Speculative parse invalid; re-read from start.
    buf.resetReaderIndex(); // readerIndex=0
} finally {
    buf.release();
}
~~~

`markWriterIndex()`/`resetWriterIndex()` exist for speculative write paths. Be cautious when using `resetWriterIndex` after writing or after creating shared views, because old bytes may remain in memory while logical indices have changed.

## 9. discardReadBytes and Reusing Space at the Front of the Buffer

Returning to the example:

~~~text
capacity=8, readerIndex=2, writerIndex=8
readableBytes=6, writableBytes=0
~~~

There are **2 already-read bytes** at the front of the buffer while `writerIndex` is at the end. `discardReadBytes()` can shift the unread part from `[2, 8)` to `[0, 6)`:

~~~text
BEFORE:
index: [0 1] [2 3 4 5 6 7]
         old    6 unread bytes
readerIndex=2, writerIndex=8, capacity=8

AFTER discardReadBytes():
index: [0 1 2 3 4 5] [6 7]
        6 readable     free
readerIndex=0, writerIndex=6, capacity=8
~~~

`capacity` does not change; `writableBytes` increases from 0 to 2.

### 9.1. Example

~~~java
ByteBuf buf = Unpooled.buffer(8, 16);
try {
    buf.writeBytes(new byte[] {10, 20, 30, 40, 50});
    buf.skipBytes(2);

    // readerIndex=2, writerIndex=5, readable=3
    buf.discardReadBytes();

    // readerIndex=0, writerIndex=3
    // readable: [30, 40, 50]
    // writableBytes=8-3=5
} finally {
    buf.release();
}
~~~

### 9.2. Do Not Call discardReadBytes on Every Read

Shifting data may require **copying/moving bytes**, incurring CPU overhead. With many small frames, compacting continuously bit by bit can degrade throughput. Additionally, if a `slice` or another view references the shared memory, moving bytes can alter the contents seen through that view.

In practice, `ByteToMessageDecoder` and Netty codecs already manage cumulation/discarding; do not write unconsidered compaction loops on every `channelRead`. Distinguish **freeing memory** via reference counting from **reclaiming write space inside a buffer** via compaction; they are two different tasks.

## 10. slice, duplicate, copy, and Index Lifecycles

A `ByteBuf` can produce multiple views:

| API | Backing data | View indices | Effect on ownership |
|---|---|---|---|
| `slice(index, length)` | Shares underlying bytes | Indices relative to slice region | Does not increment reference count |
| `readSlice(length)` | Shares underlying bytes | Consumes `length` bytes from source reader | Does not increment reference count |
| `retainedSlice(index, length)` | Shares underlying bytes | Independent view | Increments reference count for independent lifetime |
| `readRetainedSlice(length)` | Shares underlying bytes | Advances source `readerIndex` | Increments reference count |
| `duplicate()` | Shares underlying bytes | Independent indices | Does not increment reference count |
| `retainedDuplicate()` | Shares underlying bytes | Independent indices | Increments reference count |
| `copy(...)` | Copies bytes | New buffer with its own memory | Independent ownership/release |

**Two separate ideas:** a view can have **independent `readerIndex`/`writerIndex`** while still **sharing physical data**; mutating a byte in the backing region can affect every view pointing to that region. Conversely, adjusting a view's indices does not necessarily change indices on the original buffer.

### 10.1. retainedSlice Example

~~~java
ByteBuf original = Unpooled.buffer(8, 16);
original.writeBytes(new byte[] {11, 22, 33, 44});

ByteBuf frame = original.retainedSlice(1, 2);
try {
    // frame represents two bytes: [22, 33]
    System.out.println(frame.readUnsignedByte()); // 22
    System.out.println(frame.readUnsignedByte()); // 33
} finally {
    frame.release();     // Drop reference added by retainedSlice.
    original.release();  // Drop original reference.
}
~~~

Do not call `original.release()` and then continue using an unretained `slice()`: the view has no independent ownership and may become invalid. If the application needs to keep a payload region beyond the decoder callback, `readRetainedSlice` or a copy with explicit ownership is the usual choice.

### 10.2. Slices Have Their Own Capacity

A slice of length 2 typically has `capacity=2` for that view even if the backing buffer has a larger capacity. The slice's `readerIndex`/`writerIndex` refer to the **relative range from 0 to 2**, not absolute offsets in the original buffer. Do not accidentally use a view's index to access the original buffer.

## 11. Reference Counting, Ownership, and Memory Protection

`capacity` and the two indices describe **read/write space**, but they **do not describe who owns the buffer or when memory is freed**. Netty `ByteBuf` instances generally implement reference counting.

### 11.1. Inbound/Outbound Handoff

- In `SimpleChannelInboundHandler<ByteBuf>`, inbound messages are **auto-released** after `channelRead0` by default. To use one outside the callback, you must `retain()` or copy and release accordingly.
- In `ChannelInboundHandlerAdapter.channelRead`, if the handler consumes the buffer without forwarding, it must `release()` per contract. If it forwards via `ctx.fireChannelRead(msg)`, do not release on the branch where ownership was transferred.
- When calling `ctx.writeAndFlush(buf)`, outbound message processing transfers to the pipeline/transport; do not release immediately after the call.
- When maintaining your own queue of buffers, the application must reclaim buffers **still owned by it** on Channel close, timeout, or request cancellation.

### 11.2. Easy Mistakes to Make

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf payload = msg.readSlice(4);

    // Wrong if payload is sent to a worker thread and the callback returns:
    // readSlice does not retain and SimpleChannelInboundHandler auto-releases msg.
    backgroundExecutor.execute(() -> process(payload));
}
~~~

If offloading is needed:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    if (msg.readableBytes() < 4) {
        return;
    }

    ByteBuf payload = msg.readRetainedSlice(4);
    try {
        backgroundExecutor.execute(() -> {
            try {
                process(payload); // Do not access after release.
            } finally {
                payload.release();
            }
        });
    } catch (RejectedExecutionException rejected) {
        payload.release();
        ctx.close(); // Or handle overload per protocol.
    }
}
~~~

`backgroundExecutor` and `process` are application-supplied; import `RejectedExecutionException`. This illustrates ownership. For a long-running task, copying the data into an immutable form and releasing the `ByteBuf` early may be better to avoid holding pooled/direct memory for too long. Never submit blocking work directly onto the I/O EventLoop.

### 11.3. clear Does Not Replace release

`clear()` resets indices to 0 but does **not** free memory; `release()` affects the reference count lifecycle but is **not** an operation that resets `readerIndex`. Never substitute one method for the other.

## 12. Using the Four Numbers to Design a Correct TCP Decoder

A common bug:

~~~java
if (buffer.capacity() >= HEADER_SIZE) {
    int length = buffer.readInt();
}
~~~

This is wrong because the buffer might be allocated with 8 KiB while having received only 2 bytes. The correct condition must be based on **readable bytes**:

~~~java
if (buffer.readableBytes() >= HEADER_SIZE) {
    int length = buffer.readInt();
}
~~~

### 12.1. Defensive Design

A good decoder should:

1. Verify enough header bytes exist: `readableBytes() >= HEADER_SIZE`.
2. Parse the length using the correct byte order/encoding and enforce bounds.
3. Avoid permanently consuming the header if the payload is short: use mark/reset or a state machine.
4. Never perform huge allocations solely because of a client-supplied length field.
5. Emit frames with proper ownership so downstream handlers can use them safely.
6. Bound the number of pending buffers/frames/tasks **per Channel** and server-wide.
7. Handle EOF, oversized frames, timeouts, and clients sending half a header and stalling.
8. Keep decode logic short, with no blocking I/O on the EventLoop.

### 12.2. Per-Channel State Management

`ByteToMessageDecoder` typically holds its own cumulation state and must not be casually shared across Channels. Each TCP client can send different fragments; sharing one cumulation buffer across multiple clients will interleave and corrupt frames.

On `channelInactive`, buffers held by the application for that session must be released/cancelled per contract. A Channel closing does not automatically clean up buffers stored in an application's own pools or queues.

### 12.3. UDP Differs from TCP

UDP receives **datagrams**, meaning transport message boundaries are preserved at the datagram level. However, each datagram's payload is still a `ByteBuf` with reader/writer indices. Do not call `readInt()` merely because a datagram arrived when its payload has fewer than 4 bytes. Size validation, datagram authentication, packet loss/reordering risks, and memory limits still apply.

## 13. Complete Java Code to Observe Index Changes

Below is a standalone program using Netty 4.1.x, Java 11+. No TCP socket is needed.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

public final class ByteBufIndexWalkthrough {
    private static void show(String stage, ByteBuf b) {
        System.out.printf(
            "%-19s capacity=%2d max=%2d reader=%2d writer=%2d"
                + " readable=%2d writable=%2d%n",
            stage,
            b.capacity(),
            b.maxCapacity(),
            b.readerIndex(),
            b.writerIndex(),
            b.readableBytes(),
            b.writableBytes()
        );
    }

    public static void main(String[] args) {
        ByteBuf buf = Unpooled.buffer(4, 16);

        try {
            show("new", buf);

            buf.writeInt(0x01020304);
            show("writeInt", buf);
            // capacity=4, reader=0, writer=4

            int peek = buf.getUnsignedByte(0);
            if (peek != 1 || buf.readerIndex() != 0) {
                throw new AssertionError("get changed indexes");
            }

            buf.markReaderIndex();
            int first = buf.readUnsignedByte();
            show("read one", buf);
            // reader=1, writer=4

            buf.resetReaderIndex();
            show("reset reader", buf);
            // reader=0, writer=4

            buf.ensureWritable(4);
            show("ensure 4", buf);
            // writer does not increase when only ensuring writable space.

            buf.writeInt(0x05060708);
            show("second int", buf);
            // reader=0, writer=8; capacity >=8

            buf.skipBytes(3);
            show("skip 3", buf);
            // reader=3, writer=8, readable=5

            buf.discardReadBytes();
            show("discard read", buf);
            // reader=0, writer=5, readable=5

            buf.clear();
            show("clear", buf);
            // reader=0, writer=0; does not zero memory.

            if (first != 1) {
                throw new AssertionError("Unexpected value");
            }
        } finally {
            buf.release();
        }
    }
}
~~~

Observations to make:

- `getUnsignedByte(0)` does not alter `readerIndex`.
- `writeInt` advances `writerIndex` by 4, while `readUnsignedByte` advances `readerIndex` by 1.
- `resetReaderIndex` returns the reader to the marked checkpoint.
- `ensureWritable(4)` can expand capacity without advancing `writerIndex`.
- `skipBytes(3)` decreases readable count without erasing bytes.
- `discardReadBytes` shifts the unread region to the front, setting `readerIndex=0`.
- `clear` sets `readerIndex=writerIndex=0`, and does **not** zero out data or release memory.

The `capacity` value after `ensureWritable` is implementation-dependent; **do not** write tests asserting capacity must equal an exact fixed number, as long as the API contract holds and `maxCapacity` is not exceeded.

## 14. Testing Indices and Framing with EmbeddedChannel

`EmbeddedChannel` runs the pipeline in a test environment without opening real sockets. It is ideal for testing decoders receiving fragmented data and checking `ByteBuf` ownership.

### 14.1. Testing Indices and Formulas

JUnit 5 example:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class ByteBufIndexTest {
    @Test
    void readerWriterIndexesAndCapacityFollowInvariant() {
        ByteBuf b = Unpooled.buffer(8, 16);

        try {
            assertEquals(0, b.readerIndex());
            assertEquals(0, b.writerIndex());
            assertEquals(8, b.capacity());
            assertEquals(16, b.maxCapacity());

            b.writeBytes(new byte[] {10, 20, 30, 40, 50});
            assertEquals(5, b.writerIndex());
            assertEquals(5, b.readableBytes());
            assertEquals(3, b.writableBytes());

            assertEquals(10, b.getUnsignedByte(0));
            assertEquals(0, b.readerIndex());

            assertEquals(10, b.readUnsignedByte());
            assertEquals(1, b.readerIndex());
            assertEquals(4, b.readableBytes());

            b.discardReadBytes();
            assertEquals(0, b.readerIndex());
            assertEquals(4, b.writerIndex());
            assertEquals(20, b.readUnsignedByte());

            b.clear();
            assertEquals(0, b.readerIndex());
            assertEquals(0, b.writerIndex());
        } finally {
            b.release();
        }
    }

    @Test
    void cannotGrowPastMaxCapacity() {
        ByteBuf b = Unpooled.buffer(4, 6);

        try {
            b.writeInt(123);
            b.ensureWritable(2);
            assertTrue(b.capacity() >= 6);
            assertTrue(b.capacity() <= b.maxCapacity());
            assertEquals(4, b.writerIndex());

            assertThrows(
                IndexOutOfBoundsException.class,
                () -> b.ensureWritable(3)
            );
        } finally {
            b.release();
        }
    }
}
~~~

This test does not depend on the allocator's capacity rounding strategy. It only verifies that capacity meets the requirement, does not exceed `maxCapacity`, the write index does not advance on its own, and an over-limit request is rejected.

### 14.2. Testing Fragmented TCP Length-Prefix Input

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

final class FragmentedFrameTest {
    @Test
    void waitsForCompleteHeaderAndPayload() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new LengthPrefixFrameDecoder());

        try {
            // Fragment 1: first 3 bytes of the length prefix.
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 0, 0})
            ));

            // Fragment 2: 4th byte (length=3) + payload "abc".
            assertTrue(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {3, 97, 98, 99})
            ));

            ByteBuf frame = channel.readInbound();
            try {
                assertNotNull(frame);
                assertEquals(0, frame.readerIndex());
                assertEquals(3, frame.readableBytes());
                assertEquals(
                    "abc", frame.toString(StandardCharsets.UTF_8)
                );
            } finally {
                if (frame != null) {
                    frame.release();
                }
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test assumes `LengthPrefixFrameDecoder` from Section 7 is on the test classpath. When the first fragment only has 3 header bytes, the decoder must **return** without creating a frame; once header and payload are complete, it emits the exact 3-byte frame.

`EmbeddedChannel.writeInbound(...)` transfers ownership of the input buffer to the pipeline. `readInbound()` returns the `ByteBuf` to the test code, so the test must `release()` it after checking. `finishAndReleaseAll()` cleans up any messages still residing in the `EmbeddedChannel` queues.

### 14.3. Additional Cases to Test

- Full header present but payload short: decoder must reset `readerIndex` and wait for more data.
- Two consecutive frames in one inbound buffer: decoder must split them into two messages.
- Negative length, length exceeding max, or EOF mid-frame: reject or close per policy without reckless allocation.
- Buffer with large `capacity` but small `writerIndex`: reading is driven by `readableBytes`, not `capacity`.
- Buffer at `maxCapacity`: do not assume `ensureWritable` will definitely succeed.
- `readSlice`/`readRetainedSlice` views and reference counting: released exactly once.
- Inbound handler offloading async work: buffer is never used after release and does not retain memory indefinitely.

`EmbeddedChannel` unit tests do not prove TCP accept behavior, actual kernel network fragmentation, TLS handshakes, or production backpressure. Those requirements need integration tests with real sockets.

## 15. Performance, Backpressure, and Memory Configuration

### 15.1. Is maxCapacity a Total Memory Limit?

No. A `maxCapacity=1 MiB` only bounds **one buffer** of a type supporting that limit. A Channel can still hold many inbound/outbound buffers, application queues, TLS buffers, codec cumulation, allocator pooled chunks, and pending requests. Hence:

~~~text
Server memory budget
  ≠ maxCapacity of one ByteBuf

Server memory budget
  = many live ByteBufs
    + queues holding messages
    + TLS/codec state
    + heap/direct pools and other objects
~~~

You must bound client count, frame size, pending message count, outbound bytes, and wait times.

### 15.2. When to Expand Capacity vs. Flush or Apply Backpressure

- **For a local buffer building a small frame:** `ensureWritable(n)` can be appropriate if `maxCapacity` permits.
- **For an inbound TCP decoder:** generally rely on `ByteToMessageDecoder`, frame limits, and timeouts; never blindly expand up to an unvalidated client-declared length.
- **For the outbound queue:** increasing a buffer's capacity **does not fix** a slow-reading client. Use `Channel.isWritable()`, `channelWritabilityChanged()`, `WRITE_BUFFER_WATER_MARK`, and producer quotas.
- **For off-thread processing:** do not keep pooled `ByteBuf` instances alive too long just because tasks sit in a queue; copy small payloads into application data or design explicit ownership and rate limits.

### 15.3. Blocking the EventLoop Does Not Make Missing Bytes Arrive Faster

Wrong:

~~~java
while (in.readableBytes() < expectedLength) {
    Thread.sleep(1);
}
~~~

This code inside a decoder/handler can **block the very EventLoop** needed to read more data from the socket, stalling many Channels on the same loop. The right approach is to check `readableBytes()`, return so Netty can read new data, or use a built-in codec.

## 16. Common Errors and Fixes

| Symptom | Common misconception | Solution |
|---|---|---|
| `IndexOutOfBoundsException` on `readInt` | Checking `capacity >= 4` instead of `readableBytes >= 4` | Check `readableBytes`, wait for more bytes |
| Large capacity yet no bytes can be read | Newly allocated, `writerIndex=0` | Write data first; never advance writer arbitrarily |
| `writableBytes=0` despite reading many bytes | Reader advanced while writer stayed at the end | Compact or expand per policy |
| `ensureWritable` fails | Low `maxCapacity` or fixed-size/non-resizable buffer | Enforce frame limits, choose the right allocator/type |
| Stale data exposed after `clear()` | Thinking `clear` zeroes memory | Distinguish index reset from memory erasure |
| Frame misparsed when TCP fragments | Reading header/payload before enough bytes arrive | `ByteToMessageDecoder`, mark/reset |
| `setByte` followed by `readByte` reports insufficient data | `setByte` does not advance `writerIndex` | Use `writeByte` or set writer properly after initialization |
| Error when `readSlice` outlives callback | Unretained view released along with source | `readRetainedSlice`/copy and release properly |
| `IllegalReferenceCountException` | Using buffer after release or double-releasing | Establish ownership, retain/release |
| Direct memory grows continuously | Buffers held in queues/decoders without limits | Quotas, timeouts, metrics, cleanup |
| Calling `discardReadBytes` on every read slows things down | Shifting bytes too frequently | Let the codec manage cumulation/compaction |
| Sharing one decoder across multiple clients | Mixing state and buffers across Channels | Create per-Channel decoders |
| Manually setting `writerIndex` past `capacity` | Violates invariant | Use write APIs or validate indices first |
| Oversized frame causes OOM | Trusting client length prefix directly | Validate max frame size and overall memory budget |

## 17. Applied Exercises

### Exercise 1 — Compute the Regions

Given `capacity=24`, `maxCapacity=64`, `readerIndex=7`, `writerIndex=19`. Compute `readableBytes`, `writableBytes`, `maxWritableBytes`, and the number of bytes in the read region. Draw the diagram for `[0, readerIndex)`, `[readerIndex, writerIndex)`, `[writerIndex, capacity)`.

### Exercise 2 — Trace Operations

Start with `Unpooled.buffer(8, 16)` and execute:

~~~java
buf.writeInt(100);
buf.writeShort(200);
buf.readByte();
buf.markReaderIndex();
buf.readShort();
buf.resetReaderIndex();
buf.clear();
~~~

Record `readerIndex`, `writerIndex`, and `readableBytes` after each step; identify which operations (if any) change `capacity`.

### Exercise 3 — Distinguish get/set from read/write

A developer calls `setInt(0, 42)` on a new buffer and then `readInt()` reports insufficient data. Explain why and write two fixes: `writeInt(42)` or using `setInt` and advancing `writerIndex` only after verifying the byte range is valid.

### Exercise 4 — Capacity Limits

With `Unpooled.buffer(4, 12)`, call `writeInt` twice and then `ensureWritable(4)`. When does this succeed? Why can you not continue ensuring 5 more bytes if `writerIndex` is 8 and `maxCapacity=12`? Distinguish `writableBytes` from `maxWritableBytes` before and after expansion.

### Exercise 5 — Framing Across Multiple TCP Reads

A frame with a 4-byte length header and 6-byte payload arrives in three chunks: 2 header bytes, 2 header bytes + 2 payload bytes, then 4 payload bytes. Describe `ByteToMessageDecoder`'s `readerIndex` after each chunk, mark/reset points, and when a frame can safely be emitted. Do not block the EventLoop with a loop.

### Exercise 6 — Compact or Expand?

A buffer has `capacity=16`, `maxCapacity=32`, `readerIndex=12`, `writerIndex=16`. To append 8 bytes, compare:

1. `discardReadBytes()` then write;
2. `ensureWritable(8)` then write.

Analyze unread data volume, copy cost, impact on existing slices pointing to the memory, and performance/memory trade-offs.

### Exercise 7 — Ownership

A handler calls `msg.readSlice(100)` and dispatches the slice to a worker pool. After the callback finishes, `SimpleChannelInboundHandler<ByteBuf>` releases `msg`. Explain the hazard; fix it using `readRetainedSlice` or copy, and document release paths for success/error/rejected/cancelled cases.

### Exercise 8 — Write EmbeddedChannel Tests

Add tests for:

- Complete header with missing payload, verifying the decoder preserves bytes properly;
- Two consecutive frames emitted separately;
- Over-limit length rejected;
- `clear` only resetting indices;
- `discardReadBytes` preserving unread content;
- `readRetainedSlice` not accessed after release.

## 18. Self-Assessment Checklist

- [ ] Memorized the invariant `0 <= readerIndex <= writerIndex <= capacity <= maxCapacity`.
- [ ] Know `readableBytes = writerIndex - readerIndex` and `writableBytes = capacity - writerIndex`.
- [ ] Distinguish current `capacity` from the `maxCapacity` bound and the server's memory budget.
- [ ] Understand `read*/write*` mutate indices while `get*/set*` generally do not.
- [ ] Never read when `readableBytes` is insufficient, even if `capacity` is large.
- [ ] Use `ensureWritable` in a controlled manner; never assume every buffer can resize.
- [ ] Understand `clear` resets indices without zeroing memory or releasing.
- [ ] Know when `discardReadBytes` is appropriate and the risks to shared views.
- [ ] Use mark/reset or decoder state to handle TCP frames arriving in fragments.
- [ ] Never allocate unbounded buffers based on a client's length prefix.
- [ ] Master ownership of `slice`, `retainedSlice`, `duplicate`, `copy`, and reference counting.
- [ ] Never hold a `ByteBuf` past a callback without retaining/copying and releasing at the proper time.
- [ ] Never use blocking wait loops on the EventLoop to wait for bytes.
- [ ] Test indices and framing with `EmbeddedChannel`, supplemented with integration tests when needed.
- [ ] Enforce memory quotas, frame sizes, outbound watermarks, and queue limits.

**Conclusion:** `capacity` and `maxCapacity` define the bounds of **byte storage space**, while `readerIndex` and `writerIndex` define **how many bytes have been validly written and how many bytes remain readable**. Understanding these four values correctly helps you build safe TCP decoders, avoid out-of-bounds reads, manage buffers efficiently, and avoid confusing index resets/compactions with freeing memory. In real Netty deployments, always combine them with reference counting, frame limits, backpressure, and the rule against blocking the `EventLoop`.

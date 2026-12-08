# ByteBuf Differs from ByteBuffer in Its Data Access Model

In Java NIO, `java.nio.ByteBuffer` organizes reading and writing around **a single `position` pointer and a `limit`**. After finishing writing and wanting to read the data just written, we usually have to call `flip()` to switch from write mode to read mode. Conversely, Netty's `io.netty.buffer.ByteBuf` uses **two independent indices**: `readerIndex` and `writerIndex`. The program can read the already-written data and continue writing more data **without calling `flip()`**.

This difference does not just make the code shorter. It determines how you build **TCP codecs**, read fragmented frames, manage memory, hand off data between handlers, and handle asynchronous processing in `ChannelPipeline`. If you mechanically apply `ByteBuffer` habits to `ByteBuf`, you can easily read an unwritten region by mistake, lose data when adjusting indices, or cause reference counting errors.

This lesson belongs to the **ByteBuf** chapter, in module `RUNTIME_NETWORK_ENGINE_NETTY`, supporting the goal of building asynchronous network clients/servers; understanding `EventLoop`, `Channel`, handlers, codecs, and TCP/UDP transports; and practicing `ByteBuf`, reference management, backpressure, TLS, and `EmbeddedChannel` testing without blocking the event loop.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Accurately describe the `position/limit/capacity` model of `ByteBuffer` and the `readerIndex/writerIndex/capacity/maxCapacity` model of `ByteBuf`.
2. Explain why `ByteBuffer` typically requires `flip()`, `clear()`, and `compact()`, whereas `ByteBuf` allows interleaved reading and writing with two indices.
3. Distinguish **relative** APIs (`readByte`, `writeInt`) from **absolute** APIs (`getByte`, `setInt`); identify which APIs modify indices.
4. Read a length-prefixed record split across multiple receives without confusing "socket readable" with "frame complete".
5. Understand the boundaries between `capacity`, the written bytes region, the readable bytes region, and the remaining writable space.
6. Choose among `slice`, `retainedSlice`, `duplicate`, or `copy`, while controlling the lifecycle of reference-counted memory.
7. Transfer data between `ByteBuf` and `ByteBuffer` when interoperating with Java NIO or external APIs is truly needed, without assuming shared memory or identical indices.
8. Write `EmbeddedChannel` tests for a length-prefixed decoder with fragmented and coalesced frames.

**Prerequisites:** Core Java, byte buffer concepts, TCP as a byte stream, Netty pipeline, and EventLoop. Examples use the Netty 4.x API; the test section uses JUnit 5.

## 2. The Access Model of Java NIO ByteBuffer

A `ByteBuffer` has three fundamental properties:

- **`capacity`**: the maximum storage size of the buffer; fixed for a standard `ByteBuffer` instance.
- **`position`**: the index where the next **relative** operation will read or write.
- **`limit`**: the exclusive upper bound of the current operational region; `position <= limit <= capacity`.

In addition, `ByteBuffer` has an optional **mark** so `reset()` can return to a previously marked position.

~~~text
ByteBuffer.allocate(8), initially:

index       0 1 2 3 4 5 6 7
storage    [_ _ _ _ _ _ _ _]
           ^               ^
        position=0        capacity=8
limit=8

After put('A'), put('B'), put('C'):

index       0 1 2 3 4 5 6 7
storage    [A B C _ _ _ _ _]
                 ^
             position=3
limit=8 (preparing to write more)

After flip():

index       0 1 2 3 4 5 6 7
storage    [A B C _ _ _ _ _]
           ^     ^
      position=0 limit=3

After get():

index       0 1 2 3 4 5 6 7
storage    [A B C _ _ _ _ _]
             ^   ^
       position=1 limit=3
~~~

Key takeaway: **`position` does not have a fixed meaning of "how far has been read"**. While the application is writing, `position` indicates the next write location; after `flip()`, it becomes the next read location.

### 2.1. The put → flip → get → compact Cycle

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

public final class NioBufferWalkthrough {
    public static void main(String[] args) {
        ByteBuffer b = ByteBuffer.allocate(8);

        b.put("ABC".getBytes(StandardCharsets.US_ASCII));
        System.out.printf("write: pos=%d lim=%d cap=%d%n",
            b.position(), b.limit(), b.capacity());  // 3, 8, 8

        b.flip(); // limit=3, position=0: switch to reading.
        System.out.printf("read:  pos=%d lim=%d%n",
            b.position(), b.limit());                 // 0, 3

        byte first = b.get();                          // 'A'
        System.out.println((char) first);             // A

        b.compact(); // Move 'B','C' to front, pos=2, lim=8.
        b.put((byte) 'D'); // Storage now contains B,C,D at the front.

        b.flip();
        byte[] unread = new byte[b.remaining()];
        b.get(unread);
        System.out.println(
            new String(unread, StandardCharsets.US_ASCII)); // BCD
    }
}
~~~

Distinguish the operations:

| NIO API | Effect |
| --- | --- |
| `put(value)` | Writes at the current position, increments position |
| `get()` | Reads at the current position, increments position |
| `flip()` | `limit = position`, then `position = 0`; prepares to read what was just written |
| `clear()` | `position = 0`, `limit = capacity`; prepares to write again, **does not erase bytes** |
| `rewind()` | `position = 0`, keeps limit unchanged; re-reads from the start of the current region |
| `compact()` | Moves remaining bytes from position..limit to the beginning; sets position after those bytes, limit=capacity |
| `mark()/reset()` | Records and restores position, when mark is still valid |
| `remaining()` | `limit - position`, has different meaning depending on read/write mode |
| `get(index)/put(index, value)` | Absolute access; does not change position |

**Common drawback in asynchronous parsers:** when a frame is incomplete, the programmer must carefully manage `flip`/`compact` calls and the unread region. Forgetting a single flip or compact can cause the parser to read stale bytes, overwrite unprocessed data, or encounter `BufferUnderflowException`/`BufferOverflowException`.

## 3. The Access Model of Netty ByteBuf

`ByteBuf` uses **two independent pointers** instead of a single position shared by both directions:

- **`readerIndex`**: the next byte to be read by relative APIs such as `readByte()` or `readInt()`.
- **`writerIndex`**: the next byte to be written by relative APIs such as `writeByte()`, `writeInt()`, or `writeBytes(...)`.
- **`capacity()`**: the current capacity of the buffer.
- **`maxCapacity()`**: the upper limit to which the buffer can grow, depending on the implementation/allocator.

Key invariants:

~~~text
0 <= readerIndex <= writerIndex <= capacity <= maxCapacity

          read bytes         readable bytes           writable region
       +----------------+----------------------+----------------------+
index  0              readerIndex          writerIndex          capacity
       |<--- consumed -->|<----- readable ---->|<------ writable ---->|

readableBytes() = writerIndex - readerIndex
writableBytes() = capacity - writerIndex
~~~

`readableBytes()` returns the number of bytes **written but not yet consumed by `readerIndex`**. `writableBytes()` returns the free bytes from `writerIndex` to the current `capacity`; if the buffer allows capacity growth, writing more can trigger capacity expansion.

### 3.1. Interleaved Reading and Writing Without flip()

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.charset.StandardCharsets;

public final class NettyBufferWalkthrough {
    public static void main(String[] args) {
        ByteBuf b = Unpooled.buffer(8, 32);
        try {
            b.writeBytes("ABC".getBytes(StandardCharsets.US_ASCII));
            // readerIndex=0, writerIndex=3, capacity=8.
            System.out.printf("r=%d w=%d cap=%d%n",
                b.readerIndex(), b.writerIndex(), b.capacity());

            byte first = b.readByte(); // 'A'; readerIndex=1.
            System.out.println((char) first);

            b.writeByte('D');          // writerIndex=4; NO flip() needed.
            // Remaining readable: B, C, D. readerIndex=1, writerIndex=4.
            System.out.println(b.readableBytes()); // 3

            byte[] unread = new byte[b.readableBytes()];
            b.readBytes(unread);       // readerIndex=4.
            System.out.println(
                new String(unread, StandardCharsets.US_ASCII)); // BCD
        } finally {
            b.release(); // Do not continue using b after refCnt reaches 0.
        }
    }
}
~~~

In this example, `readerIndex` moved from 0 → 1 → 4, while `writerIndex` moved from 0 → 3 → 4. The two indices have no "mode switch" step, so the developer can append incoming TCP bytes while older data remains unprocessed.

### 3.2. Quick Comparison Table

| Need | `ByteBuffer` | `ByteBuf` |
| --- | --- | --- |
| Next read position | `position` when in read mode | `readerIndex` |
| Next write position | `position` when in write mode | `writerIndex` |
| Read limit | `limit` when in read mode | `writerIndex` by default for `read...` APIs |
| Unread byte count | `remaining()` in read mode | `readableBytes()` |
| Immediate writable space | `remaining()` in write mode | `writableBytes()` |
| Switch from write to read | Usually requires `flip()` | **No flip needed** |
| Keep unread portion to write more | Usually `compact()` | Can continue writing if capacity remains, or `discardReadBytes()` when needed |
| Read one byte and advance pointer | `get()` | `readByte()` |
| Write one byte and advance pointer | `put(value)` | `writeByte(value)` |
| Absolute read | `get(index)` | `getByte(index)` |
| Absolute write | `put(index, value)` | `setByte(index, value)` |
| Capacity | `capacity()` fixed per instance | Current `capacity()`, `maxCapacity()` is the growth limit |
| Memory management in Netty | Not tracked by Netty refCnt | Many `ByteBuf` instances use `refCnt()`, `retain()`, `release()` |

**Not a 1:1 equivalence:** `ByteBuffer.remaining()` depends on the mode you are currently in; a `ByteBuf` provides both `readableBytes` and `writableBytes` simultaneously. Therefore, do not write conversion wrappers merely by renaming methods.

## 4. Relative and Absolute Access

On `ByteBuf`, the two most important API groups are **read/write** and **get/set**.

### 4.1. Relative: read and write Modify Indices

~~~java
ByteBuf b = Unpooled.buffer(16);
try {
    b.writeInt(0x01020304); // writerIndex: 0 -> 4.
    b.writeByte(0x7F);      // writerIndex: 4 -> 5.

    int header = b.readInt(); // readerIndex: 0 -> 4.
    byte marker = b.readByte(); // readerIndex: 4 -> 5.
    // readableBytes() == 0, but bytes are not automatically erased.
} finally {
    b.release();
}
~~~

`writeInt` uses big-endian byte order by default according to standard operation contracts; if the protocol requires little-endian, use `writeIntLE`/`readIntLE` for the corresponding field.

**Rule:** `readInt()` requires at least 4 **readable** bytes; otherwise it may throw `IndexOutOfBoundsException`. Never call `readInt()` just because the socket reports readable or `ByteBuf.isReadable()` is true; a single readable byte is still insufficient for a 4-byte header.

### 4.2. Absolute: get and set Do Not Modify Indices

~~~java
ByteBuf b = Unpooled.buffer(8);
try {
    b.writeBytes(new byte[]{10, 20, 30});
    int beforeRead = b.readerIndex();   // 0
    int beforeWrite = b.writerIndex();  // 3

    byte second = b.getByte(1);         // 20
    b.setByte(1, 99);                   // Modifies an existing byte.

    assert beforeRead == b.readerIndex();
    assert beforeWrite == b.writerIndex();
    assert second == 20;
    assert b.getByte(1) == 99;
} finally {
    b.release();
}
~~~

`getByte(index)` and `setByte(index, value)` access by **absolute index** without advancing the reader or writer index. This is convenient when a parser needs to peek at a header or patch a length field after writing the payload.

**Warning:** `setByte` **does not increment `writerIndex`**. If you call `setByte(5, ...)` when `writerIndex=3`, the byte just set is still **not within the readable region** for relative APIs. Intentionally moving `writerIndex` to expose uninitialized data regions is dangerous, especially when memory is reused. Use `write...` for new bytes, and `set...` when modifying already-written bytes.

### 4.3. Commonly Used API Table

| API | Modifies `readerIndex`? | Modifies `writerIndex`? | Purpose |
| --- | --- | --- | --- |
| `readByte()`, `readInt()` | Yes | No | Consumes data |
| `readBytes(byte[])` | Yes | No | Copies bytes from the readable region into an array |
| `skipBytes(n)` | Yes | No | Skips n existing bytes |
| `writeByte(v)`, `writeInt(v)` | No | Yes | Writes new data |
| `writeBytes(byte[])` | No | Yes | Sequentially writes multiple bytes |
| `getByte(i)`, `getInt(i)` | No | No | Absolute read, non-consuming |
| `setByte(i, v)`, `setInt(i, v)` | No | No | Modifies bytes at an absolute index |
| `markReaderIndex()` | Not immediately | No | Marks the read position |
| `resetReaderIndex()` | Restores | No | Returns to the saved mark |
| `readerIndex(i)` | Sets directly | No | Adjusts deliberately with index validation |
| `writerIndex(i)` | No | Sets directly | Adjusts deliberately; must ensure valid data |
| `clear()` | Sets to 0 | Sets to 0 | Treats the buffer as empty; does not erase contents |
| `discardReadBytes()` | Usually to 0 | Decreases by bytes read | Shifts unread portion to the front; may incur copy cost |

`ByteBuf` also provides many specialized methods such as `readUnsignedByte`, `readShortLE`, `readLong`, `readSlice`, `readRetainedSlice`, and charset-based accessors. When building a codec, always read the exact size, signedness, and byte order of the wire format.

## 5. Step-by-Step Index Walkthrough

Suppose a `ByteBuf` has capacity 12 and is initially empty. Execute:

~~~java
ByteBuf b = Unpooled.buffer(12);
try {
    b.writeBytes(new byte[]{'A', 'B', 'C', 'D'});
    b.readByte();
    b.readByte();
    b.writeBytes(new byte[]{'E', 'F'});
    byte peek = b.getByte(2);
    // ...
} finally {
    b.release();
}
~~~

| Step | `readerIndex` | `writerIndex` | `readableBytes` | Readable region |
| --- | ---: | ---: | ---: | --- |
| Initial | 0 | 0 | 0 | Empty |
| `writeBytes(ABCD)` | 0 | 4 | 4 | ABCD |
| `readByte()` → A | 1 | 4 | 3 | BCD |
| `readByte()` → B | 2 | 4 | 2 | CD |
| `writeBytes(EF)` | 2 | 6 | 4 | CDEF |
| `getByte(2)` → C | 2 | 6 | 4 | CDEF, indices unchanged |

Diagram after the final step:

~~~text
index:         0   1   2   3   4   5   6   7   8   9  10  11
bytes:         A   B   C   D   E   F   .   .   .   .   .   .
               |_______|   |_____________|   |_________________|
                 read         readable             writable

readerIndex = 2
writerIndex = 6
capacity = 12
~~~

**Crucial point:** The two read bytes A and B **may still reside in memory**. Setting `readerIndex=2` only excludes those bytes from the readable region. Netty does not automatically zero out read data to protect secrets; if sensitive security requirements apply, design an appropriate data-wiping and release policy.

## 6. Current Capacity and ByteBuf Growth Capability

A `ByteBuffer.allocate(8)` has a fixed capacity of 8. To hold more, the application usually must allocate another buffer, copy the unprocessed bytes, and keep writing. With many `ByteBuf` implementations, the buffer can automatically **expand capacity within `maxCapacity`** when writing requires it.

~~~java
ByteBuf b = Unpooled.buffer(4, 32);
try {
    System.out.println(b.capacity());     // 4
    System.out.println(b.maxCapacity());  // 32

    b.writeBytes(new byte[10]); // May grow capacity automatically.
    System.out.println(b.writerIndex());  // 10
    System.out.println(b.readableBytes()); // 10

    // Do not assume the new capacity equals exactly 10:
    // Netty may use a capacity growth strategy.
    assert b.capacity() >= 10;
} finally {
    b.release();
}
~~~

**Not every ByteBuf can grow.** A slice can have a bounded capacity; a read-only buffer or a specialized implementation has its own rules. Writing past `maxCapacity` can fail. Never assume unlimited allocation is allowed just because `writeBytes` works for small payloads.

| Property | Meaning |
| --- | --- |
| `capacity()` | Number of bytes that can fit in the current memory region |
| `maxCapacity()` | Capacity limit imposed by the buffer/allocator |
| `writableBytes()` | Number of bytes writable before expansion is needed |
| `maxWritableBytes()` | Additional bytes writable considering `maxCapacity` |
| `ensureWritable(n)` | Ensures space for at least n bytes or fails |
| `isReadable()` | At least one byte exists between `readerIndex` and `writerIndex` |
| `isWritable()` | Writable space exists within current capacity; does not guarantee an arbitrary number of bytes will fit |
| `readableBytes()` | Number of bytes the application can read immediately |

**Distinction from backpressure:** `ByteBuf.isWritable()` asks whether the **memory buffer** has remaining space. `Channel.isWritable()` asks about the writability state of the **Channel** under its outbound queue/watermarks mechanism. Having free space in a buffer does not mean the socket or client is reading fast enough.

### 6.1. Allocator, Pooled, and Direct Memory

Netty typically allocates `ByteBuf` instances through a `ByteBufAllocator`, for example:

~~~java
ByteBuf buf = ctx.alloc().buffer(1024);
try {
    // Process data in the callback or actively manage ownership.
} finally {
    buf.release();
}
~~~

The snippet above is **only appropriate when the callback itself still owns the buffer by the time `finally` runs**. If the buffer has already been passed to `ctx.writeAndFlush(buf)` or `ctx.fireChannelRead(buf)`, ownership has been handed off and **must not be released again** in `finally`.

- **Heap ByteBuf:** typically stores data on the Java heap; when `hasArray()` is true, `array()` and `arrayOffset()` can be used with bounds checking. Not every `ByteBuf` has an accessible backing array.
- **Direct ByteBuf:** stores data in direct memory; favorable for some native I/O paths, though that does not mean every operation is faster.
- **Pooled ByteBuf:** the allocator can reuse memory regions to reduce allocation overhead; references must be released at the right time.
- **Unpooled ByteBuf:** useful for examples, tests, or suitable scenarios; can still be reference-counted and require `release()`.

`ByteBuffer` also has `allocateDirect`, so concluding that **"ByteBuf differs from ByteBuffer because ByteBuf is off-heap" is wrong**. The core distinction in this lesson is the access index model; pooling/reference counting are additional Netty characteristics that must be understood.

## 7. clear, discardReadBytes, and compact: Similar Names, Different Effects

A common bad habit is calling `ByteBuf.clear()` to "clean up the read portion". On `ByteBuf`, `clear()` sets **both `readerIndex` and `writerIndex` to 0**, meaning all old data is no longer in the readable region according to the indices. It does not wipe memory and can cause you to **lose track of pending data** if called at the wrong time.

### 7.1. When Unread Bytes Remain

~~~text
Before:
  memory:       A B C D E F . .
  readerIndex:      2
  writerIndex:              6
  readable:     C D E F

After discardReadBytes():
  memory:       C D E F ? ? . .
  readerIndex: 0
  writerIndex:         4
  readable:     C D E F
~~~

`discardReadBytes()` shifts the unread region to the beginning and adjusts the indices. It may **copy bytes**, so you should not call it after every single-byte read out of habit. Furthermore, if another view/slice shares the storage, moving data can invalidate assumptions about offsets and contents held by that view. Manage derived buffers carefully.

Comparison with `ByteBuffer.compact()`:

| After partially consuming | `ByteBuffer` | `ByteBuf` |
| --- | --- | --- |
| Keep unread bytes and prepare to write more | `compact()` from `position..limit`, sets position after remaining bytes | Usually can keep calling `write...` if space remains; if reclaiming read prefix is needed, can call `discardReadBytes()` |
| No data left to keep | `clear()` to return to write mode | `clear()` to set `readerIndex=writerIndex=0` |
| Re-read from start of current data | `rewind()` depending on limit | Can set `readerIndex` to a valid position, or `resetReaderIndex` to mark |
| Copy cost | `compact()` may move bytes | `discardReadBytes()` may move bytes; unnecessary if writable capacity remains |

**Practical rule:** prefer letting the decoder manage incomplete frames; do not manually call `clear` or `discardReadBytes` on a buffer owned by Netty or another decoder.

## 8. Mark/Reset and Speculatively Reading an Incomplete Frame

Consider a framed TCP protocol:

~~~text
[4-byte big-endian length][UTF-8 payload]
00 00 00 05 | H E L L O
~~~

Suppose TCP has only delivered `00 00 00 05 48 45`: enough for the header, but missing three bytes of `HELLO`.

### 8.1. Wrong Approach: Read Header Then "Wait" Inside the Handler

~~~java
// Do not use this pattern on a Netty EventLoop.
int length = in.readInt();
while (in.readableBytes() < length) {
    Thread.sleep(10); // WRONG: blocks EventLoop, new bytes cannot be processed.
}
~~~

This is wrong in two ways: incoming bytes from the socket are not guaranteed to be appended into the exact `in` object being held, and blocking the callback prevents the EventLoop from servicing other Channels. **Readiness does not mean a request is complete.**

### 8.2. Right Model: Preserve State and Wait for the Next Event

There are two common approaches:

1. Use a built-in decoder such as `LengthFieldBasedFrameDecoder` to accumulate bytes, enforce size limits, and emit frames once complete.
2. Write a custom `ByteToMessageDecoder`, leveraging Netty's cumulation mechanism, checking `readableBytes()` and only reading when sufficient bytes are present. When speculatively reading a header before the payload arrives, use `markReaderIndex()/resetReaderIndex()`.

The decoder below demonstrates approach 2 for educational purposes.

## 9. Complete Decoder Example: 4-Byte Length-Prefix

`ByteToMessageDecoder` manages insufficient bytes across `channelRead` calls and invokes `decode(...)` when new data arrives. You do not need to call `flip()` manually. Crucially, the decoder must never consume half a frame and lose the rest.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import java.nio.charset.StandardCharsets;
import java.util.List;

public final class LengthPrefixedStringDecoder
        extends ByteToMessageDecoder {

    private static final int MAX_PAYLOAD_BYTES = 4096;

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {

        // Fewer than 4 header bytes: do not advance readerIndex.
        if (in.readableBytes() < Integer.BYTES) {
            return;
        }

        // Speculatively read header; if payload is short, return to mark.
        in.markReaderIndex();
        int payloadLength = in.readInt();

        if (payloadLength < 0 || payloadLength > MAX_PAYLOAD_BYTES) {
            throw new CorruptedFrameException(
                "Invalid payload length: " + payloadLength);
        }

        if (in.readableBytes() < payloadLength) {
            in.resetReaderIndex();
            return;
        }

        // Full frame available. readCharSequence advances readerIndex by byte count.
        // Converts to String, holding no reference to the cumulation ByteBuf.
        String message = in.readCharSequence(
            payloadLength, StandardCharsets.UTF_8).toString();

        out.add(message);
    }
}
~~~

### 9.1. Step-by-Step and Index Explanation

Suppose `in` receives `00 00 00 05 48 45` (header + `HE`):

1. `in.readableBytes() == 6`, so 4 header bytes are available.
2. `markReaderIndex()` records the initial `readerIndex`, say 0.
3. `readInt()` reads value 5, advancing `readerIndex` from 0 to 4.
4. Only 2 readable bytes remain, which is less than 5.
5. `resetReaderIndex()` resets `readerIndex` back to 0: preserving both header and partial payload to re-read next time.
6. `decode` returns **immediately**, yielding control back to the EventLoop. When TCP delivers more bytes, Netty invokes the decoder again.

When `LLO` arrives, the readable region has the full `[header][HELLO]`:

1. The decoder reads header 5 again.
2. Checks that 5 payload bytes are available.
3. `readCharSequence(5, UTF_8)` reads the exact payload and advances `readerIndex`.
4. `out.add("HELLO")` emits **one String message** to the next handler.
5. `ByteToMessageDecoder` handles the remaining region/cumulation according to Netty's mechanism.

If another frame immediately follows in the same read batch, Netty can call `decode` again to emit the next message.

**Note:** This decoder produces a `String`, so it does not emit a `ByteBuf` requiring ownership transfer. If you emit a `ByteBuf` as a zero-copy view, you must strictly follow `ByteToMessageDecoder`'s ownership contract; see Section 10.

### 9.2. Built-in Decoders Are Usually Better Than Hand-Rolled Ones

For a corresponding 4-byte length-prefixed frame, Netty provides out of the box:

~~~java
ch.pipeline().addLast("frame",
    new LengthFieldBasedFrameDecoder(
        4100, // maxFrameLength: 4-byte header + up to 4096-byte payload
        0,    // lengthFieldOffset
        4,    // lengthFieldLength
        0,    // lengthAdjustment
        4     // initialBytesToStrip: strip 4-byte header
    ));
ch.pipeline().addLast("utf8",
    new StringDecoder(StandardCharsets.UTF_8));
~~~

`LengthFieldBasedFrameDecoder` reads big-endian lengths by default under standard configuration. Its `maxFrameLength` parameter counts the **entire frame**, whereas `MAX_PAYLOAD_BYTES` in our custom decoder limits only the **payload**. These two limits differ by 4 bytes; verify them explicitly so you do not accept frames exceeding your intended cap.

### 9.3. ByteBuf Does Not Make TCP Preserve Message Boundaries

A common misconception: having `readerIndex`/`writerIndex` does **not automatically** make a `ByteBuf` hold exactly one frame. TCP can split or coalesce bytes depending on read timing, buffer allocators, and the kernel. Explicit protocol framing is required. `ByteBuf` only helps track written and unread byte regions; the decoder decides **when a complete message has arrived**.

## 10. slice, duplicate, copy, and Reference Counting

`ByteBuffer` has `slice()`/`duplicate()` to create views sharing storage with independent position/limit. `ByteBuf` also provides view-creation operations, but with **reference counting rules** that must be understood accurately.

| ByteBuf API | Shares storage? | Copies bytes? | Lifecycle management semantics |
| --- | --- | --- | --- |
| `slice(index, length)` | Yes | No | View usually **does not increment refCnt**; do not use after the original memory is released |
| `readSlice(length)` | Yes | No | View of the readable region and advances source `readerIndex`; usually does not increment refCnt |
| `retainedSlice(index, length)` | Yes | No | Creates a view holding an additional reference; recipient must release |
| `readRetainedSlice(length)` | Yes | No | Advances `readerIndex` and holds an additional reference for the view; recipient must release |
| `duplicate()` | Yes | No | View with independent reader/writer indices, does not automatically hold an extra reference |
| `retainedDuplicate()` | Yes | No | Duplicates while also holding an extra reference for new ownership |
| `copy(index, length)` | No | Yes | An **independent** buffer with its own memory, must be managed/released separately |

**Views share content:** modifying a byte in a view can modify the corresponding byte in the parent, even though each view can have separate `readerIndex`/`writerIndex`. A view does not mean an independent memory region.

### 10.1. Example of Safe retainedSlice When Outliving the Parent

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.charset.StandardCharsets;

public final class RetainedSliceExample {
    public static void main(String[] args) {
        ByteBuf parent = Unpooled.copiedBuffer(
            "ABCDEFG", StandardCharsets.US_ASCII);

        // An extra reference is held for the slice.
        ByteBuf retained = parent.retainedSlice(2, 3); // "CDE"
        try {
            parent.release(); // Drop parent's ownership.
            System.out.println(
                retained.toString(StandardCharsets.US_ASCII)); // CDE
        } finally {
            retained.release(); // Drop slice's ownership.
        }
    }
}
~~~

In this example, `retainedSlice` keeps the memory region alive after the parent has released one reference. If you only used `slice(2, 3)` and `parent.release()` dropped `refCnt` to 0, continuing to access the slice could throw `IllegalReferenceCountException`.

**Never release arbitrarily twice:** the number of `retain` and `release` calls must match the ownership actually created and handed off. For a message sent outbound via `ctx.writeAndFlush(buf)`, the pipeline/transport manages the handed-off ownership; the handler must not release that same reference immediately after writing.

### 10.2. When Should You Copy?

- When passing data to an API that may retain the byte array long-term without understanding Netty reference counting.
- When you want an **immutable** snapshot even if the parent continues to be written to.
- When an object is passed between executors and lifetimes are hard to coordinate, while the payload size is bounded and small.
- When you need to avoid the effects of `discardReadBytes()` on views sharing the same memory.

Copying costs CPU and memory; it is not always better than a retained view. For large payloads, consider zero-copy paired with explicit ownership, timeouts, and cancellation. Never pass an auto-released handler `ByteBuf` into an async task without retaining or copying.

## 11. Transferring Data Between ByteBuf and ByteBuffer

Because Netty interoperates with Java NIO and many other Java libraries, you sometimes need a `java.nio.ByteBuffer` view of a `ByteBuf`.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.ByteBuffer;

ByteBuf netty = Unpooled.wrappedBuffer(new byte[]{10, 20, 30});
try {
    ByteBuffer nioView = netty.nioBuffer(
        netty.readerIndex(), netty.readableBytes());

    int nettyReader = netty.readerIndex();
    byte value = nioView.get(); // Advances NIO view's position.

    // Accessing via NIO view does not automatically change ByteBuf's readerIndex.
    assert value == 10;
    assert netty.readerIndex() == nettyReader;
} finally {
    netty.release();
}
~~~

**The two classes have independent index systems**, even when looking at the same memory region. Additionally:

- `ByteBuf.nioBuffer()` typically spans the readable region based on current indices; `nioBuffer(index, length)` creates a view of the specified range.
- `nioBuffers()` is useful when a `CompositeByteBuf` consists of multiple components; `nioBufferCount()` indicates how many NIO buffers are needed to describe the contents.
- **Do not claim every `nioBuffer()` is zero-copy.** For non-contiguous composite buffers or specialized implementations, producing a single contiguous NIO buffer may require copying/merging data regions.
- The existence of an NIO view **does not grant permission to keep using the ByteBuf after it is released**. The lifetime of Netty memory must be maintained for the entire duration the external library uses the view.
- `ByteBuf.hasArray()` can be false for direct/composite buffers. Never call `array()` unless you have checked `hasArray()`.

### 11.1. Byte Order and Wire Format

`ByteBuffer` has `order(ByteOrder.BIG_ENDIAN/LITTLE_ENDIAN)`. On `ByteBuf`, many methods come in big-endian/little-endian pairs such as `readInt()` and `readIntLE()`, `writeInt()` and `writeIntLE()`.

~~~text
Value: 0x01020304

Big-endian:    01 02 03 04
Little-endian: 04 03 02 01
~~~

The protocol must explicitly define the byte order for **every numeric field**. If the sender writes a prefix with `writeIntLE` while the decoder reads with `readInt`, the length is misinterpreted, easily leading to frame-too-large errors, truncated frames, or memory issues. Never rely on the CPU's native byte order as an implicit protocol default without explicit agreement.

## 12. ByteBuf in ChannelPipeline: Who Owns the Data?

Netty typically allocates/receives a `ByteBuf` in the transport and passes it through the pipeline. Advancing `readerIndex` does not imply permission to own or release the buffer. **These are two independent concerns**:

1. **Access:** Which APIs advance `readerIndex`/`writerIndex`?
2. **Lifecycle:** Which handler currently owns the reference and who is responsible for releasing it?

### 12.1. Inbound Handler That Observes and Forwards

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class ByteBufObserver extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            ByteBuf bytes = (ByteBuf) msg;
            int n = bytes.readableBytes(); // Does not advance readerIndex.
            recordByteCount(n);            // Application-provided metric helper.
        }
        ctx.fireChannelRead(msg); // Hands off ownership to the next handler.
    }
}
~~~

**Do not** perform both `ctx.fireChannelRead(msg)` and `ReferenceCountUtil.release(msg)` on the same reference. A downstream handler may still need the data; releasing prematurely creates a use-after-release bug.

### 12.2. Inbound Handler That Fully Consumes the Buffer

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        consume(msg); // Application method; does not forward this message.
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
~~~

This is the pattern when a handler decides to **fully consume** a message. If one branch forwards the message to another handler or executor, the ownership rules must be adjusted accordingly; do not release unconditionally in `finally` after ownership has already been handed off.

### 12.3. SimpleChannelInboundHandler Auto-Release

`SimpleChannelInboundHandler<ByteBuf>` automatically releases the handled message after `channelRead0` by default. When you want to echo that same `ByteBuf`, you must create ownership for the outbound path:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.writeAndFlush(msg.retain());
}
~~~

`retain()` increments the reference count; the outbound path takes over the handed-off ownership. If you only call `ctx.writeAndFlush(msg)` and let the callback return, auto-release can invalidate the buffer while outbound is still using it.

**If you want to keep the content for a CompletableFuture:** perform a bounded copy or retain a reference properly, and handle all branches—success, error, timeout, cancellation, and Channel close.

## 13. ByteBuf, EventLoop, Backpressure, and Security

### 13.1. ByteBuf Is Not a Channel Flow Controller

`ByteBuf` can expand its capacity within `maxCapacity`, but that does not mean the system can tolerate unbounded incoming requests or pending outbound replies. A pipeline must have:

- Frame size limits (`LengthFieldBasedFrameDecoder.maxFrameLength` or a custom decoder).
- Per-Channel limits on in-flight messages/bytes.
- Bounded application queues for async work.
- Observation of `Channel.isWritable()`/`channelWritabilityChanged()` and `WriteBufferWaterMark` when writing.
- Producer pause/resume policies; if using `AUTO_READ=false`, there must be a clear path calling `read()` to resume.
- Timeouts and cancellation to avoid holding `ByteBuf`/retained views indefinitely.

Never use `Thread.sleep()`, a `while (!channel.isWritable())` loop, or synchronous `Future.get()` inside a handler to wait on a connection. A single EventLoop usually serves multiple Channels; a blocking callback stalls all other Channels on that loop.

### 13.2. TCP, UDP, and TLS

| Case | How ByteBuf is used | Key considerations |
| --- | --- | --- |
| TCP stream | Transport emits `ByteBuf` instances containing received bytes | No request boundaries; a frame decoder is required |
| UDP datagram | `DatagramPacket.content()` is the payload `ByteBuf` | Datagram preserves packet boundaries; sender/recipient belong to the packet; the holder is also reference-counted |
| TCP with TLS | `SslHandler` decrypts ciphertext into plaintext before application codecs | Do not parse plaintext headers before TLS; track the handshake future |
| Unix domain stream | Data is a local byte stream similar to TCP | Still needs request framing; different Channel/transport types |

`channelRead()` may receive a raw `ByteBuf` or another message type depending on preceding handlers. You should never unconditionally cast `(ByteBuf) msg` at a stage that might receive a `DatagramPacket`, `String`, or decoded object.

### 13.3. Holding Sensitive Data

`clear()`, `discardReadBytes()`, and `release()` **are not guaranteed to scrub secrets from memory**. Pooled buffers can be reused; designs holding tokens or keys should minimize retention lifetimes, avoid dumping/logging raw memory, and apply appropriate secure erasure mechanisms rather than treating index resets as zeroization.

## 14. EmbeddedChannel Tests: Fragmentation and Frame Coalescing

The JUnit 5 test suite below uses `LengthPrefixedStringDecoder` from Section 9. No real TCP socket is needed: `EmbeddedChannel.writeInbound(...)` feeds `ByteBuf` fragments into the pipeline to simulate multi-chunk arrival.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ByteBufFramingTest {

    private static ByteBuf bytes(byte... values) {
        return Unpooled.wrappedBuffer(values);
    }

    @Test
    void splitLengthPrefixAndPayloadProducesOneMessage() {
        EmbeddedChannel ch =
            new EmbeddedChannel(new LengthPrefixedStringDecoder());
        try {
            // Incomplete 4-byte header.
            assertFalse(ch.writeInbound(bytes((byte) 0, (byte) 0)));
            assertNull(ch.readInbound());

            // Header is 5, only byte 'H' arrived so far.
            assertFalse(ch.writeInbound(bytes(
                (byte) 0, (byte) 5, (byte) 'H')));
            assertNull(ch.readInbound());

            // Add 4 more payload bytes to complete HELLO.
            assertTrue(ch.writeInbound(bytes(
                (byte) 'E', (byte) 'L', (byte) 'L', (byte) 'O')));
            assertEquals("HELLO", ch.readInbound());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void twoFramesInOneInputProduceTwoMessages() {
        EmbeddedChannel ch =
            new EmbeddedChannel(new LengthPrefixedStringDecoder());
        try {
            ByteBuf frames = Unpooled.buffer(32);
            frames.writeInt(2).writeBytes(
                "OK".getBytes(StandardCharsets.UTF_8));
            frames.writeInt(4).writeBytes(
                "NEXT".getBytes(StandardCharsets.UTF_8));

            assertTrue(ch.writeInbound(frames));
            assertEquals("OK", ch.readInbound());
            assertEquals("NEXT", ch.readInbound());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void absoluteGetDoesNotAdvanceReaderIndex() {
        ByteBuf b = Unpooled.buffer(8);
        try {
            b.writeInt(0x01020304);
            assertEquals(0, b.readerIndex());
            assertEquals(4, b.writerIndex());

            assertEquals(0x01020304, b.getInt(0));
            assertEquals(0, b.readerIndex()); // Absolute read.

            assertEquals(0x01020304, b.readInt());
            assertEquals(4, b.readerIndex()); // Relative read.
            assertEquals(0, b.readableBytes());
        } finally {
            b.release();
        }
    }
}
~~~

### 14.1. Explaining Test Results

- `writeInbound(...)` returns `false` on the first two calls because the decoder **has not yet emitted a complete message** into the EmbeddedChannel's inbound queue.
- On the third call, once both length and payload are complete, `out.add("HELLO")` executes, so `writeInbound(...)` returns `true` and the test reads exactly one `String`.
- A single buffer containing `[len=2][OK][len=4][NEXT]` can emit two Strings in a single pipeline write.
- `getInt(0)` does not change `readerIndex`, whereas `readInt()` advances `readerIndex` by 4 bytes.
- `finishAndReleaseAll()` cleans up messages remaining in the queues. Raw input consumed by the decoder is managed by Netty according to the decoder contract; the test does not manually release input buffers already handed off to `writeInbound`.

**Limitation:** `EmbeddedChannel` verifies decoder logic and reference ownership on a simulated pipeline. It does not prove network throughput, real-world TCP packet segmentation, Channel distribution across workers, or a real TLS handshake. Those scenarios require integration tests over real sockets.

### 14.2. Additional Tests You Should Include

| Scenario | Expected result |
| --- | --- |
| Header with negative length | Reports frame error per policy; never allocates negative payload |
| Header with length exceeding 4096 | Rejects frame; does not hold unbounded memory |
| Prefix arriving one byte at a time | Decoder does not emit a message prematurely |
| Two frames in one `writeInbound` call | Two messages in the right order |
| Complete frame + incomplete payload frame | Emits only the complete frame; retains trailing bytes |
| Multi-byte UTF-8 payload | Prefix counts **bytes**, not Java char count |
| Retained `ByteBuf` with cancelled task | Reference is released according to ownership |
| Handler forwarding a `ByteBuf` | No double-release |
| `ByteBuf` still writable while Channel is not writable | Producer still applies backpressure per Channel |

## 15. Common Pitfalls When Moving from ByteBuffer to ByteBuf

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Looking for `flip()` on `ByteBuf` | Carrying NIO's single-position model into Netty | Use `readerIndex`/`writerIndex`; no flip needed |
| Reading empty data right after calling `setByte` | `setByte` does not advance `writerIndex` | Use `writeByte`/`writeBytes` when writing new data |
| Payload missing bytes | Calling `readInt` before header or payload is complete | Use `readableBytes` + `markReaderIndex`/`resetReaderIndex`, or a standard decoder |
| Parser splits one request into multiple chunks | Assuming one `channelRead` equals one TCP frame | Use `ByteToMessageDecoder` or a built-in frame decoder |
| Buffer loses unprocessed data | Calling `clear()` or misadjusting indices | Preserve unread portion and control buffer ownership |
| High CPU from constant compaction | Calling `discardReadBytes` after every byte | Avoid frequent moves; let the decoder manage cumulation |
| `IllegalReferenceCountException` | Using a view after release or double-releasing | Retain/release strictly per ownership |
| Pooled memory grows continuously | Retained buffers not released | Audit error/cancellation/timeout paths and leak detection |
| `nioBuffer()` does not yield a single contiguous view as expected | Composite/non-contiguous `ByteBuf` | Handle `nioBuffers()` or perform a controlled copy |
| Wrong byte order | Encoder writes little-endian, decoder reads big-endian | Define a consistent wire format |
| `ByteBuf.isWritable()==true` while client is still slow | Confusing buffer capacity with outbound backpressure | Monitor `Channel.isWritable()` and queues |
| Sensitive data remains in RAM after clearing buffer | `clear()` only resets indices | Design appropriate zeroization and lifetime limits |

## 16. Practice Exercises

### Exercise A — Hand-Trace Indices

A `ByteBuf` has capacity 16, `readerIndex=0`, `writerIndex=0`. Execute sequentially:

1. `writeInt(5)`.
2. `writeBytes(new byte[]{1,2,3})`.
3. `readInt()`.
4. `getByte(5)`.
5. `readByte()`.
6. `writeByte(9)`.

Tabulate `readerIndex`, `writerIndex`, `readableBytes`, and `writableBytes` after each step. **Hint:** `getByte(5)` does not change indices, but index 5 must lie within valid capacity.

### Exercise B — Compare ByteBuffer and ByteBuf

Write two snippets that write `"ABC"`, then read `'A'`, append `'D'`, and finally extract `"BCD"`. With `ByteBuffer`, explicitly show `flip/compact/flip`; with `ByteBuf`, demonstrate that neither flipping nor shifting bytes is required.

### Exercise C — TCP Decoder

Modify `LengthPrefixedStringDecoder` to accept frames with multi-byte UTF-8 payloads. Send a header containing the **actual UTF-8 byte count**, not `String.length()`. Write tests with split headers/payloads of varying sizes and oversized frames.

### Exercise D — get/set vs. read/write

Create a 12-byte buffer. Write `writeInt(0)` as a length placeholder, write the payload, then use `setInt(0, payloadLength)` to patch the header. Explain why `setInt` does not advance `writerIndex` and why the payload can still be read at the proper position.

### Exercise E — Derived Views and Ownership

Create a buffer `"ABCDEFG"`, take `retainedSlice(2, 3)`, and then release the parent. Verify the slice still reads `"CDE"`, then release the slice. Try a variant using an unretained `slice` in a test environment to observe failure when the parent is released; never use the broken pattern in production.

### Exercise F — Backpressure

A worker produces response `ByteBuf` instances very quickly, while the client reads slowly. Explain why increasing a single `ByteBuf`'s `maxCapacity` does not relieve pressure on the outbound queue. Describe how to use `Channel.isWritable()`, bounded queues, and pause/resume policies to avoid memory exhaustion.

### Exercise G — Incident Analysis

A handler calls `ByteBuf.nioBuffer()`, passes the NIO view to an async library, and immediately releases the original `ByteBuf`. Identify the lifetime hazard, how to use retain/copy, and why modifying `nioView.position()` is not equivalent to updating `ByteBuf.readerIndex()`.

## 17. ByteBuf Code Review Checklist

- [ ] Know exact `readerIndex`, `writerIndex`, and readable region before reading.
- [ ] Do not mechanically carry NIO's `flip()`/`compact()` into `ByteBuf`.
- [ ] Verify sufficient readable bytes before calling `readInt`/`readLong`/`readBytes`.
- [ ] Use `get/set` for absolute access and `read/write` when intentionally advancing indices.
- [ ] Never "expose readable data" merely by advancing `writerIndex` over uninitialized memory.
- [ ] Explicitly specify byte order and length-field semantics in the protocol.
- [ ] Bound max frame length and limit memory/in-flight requests.
- [ ] Do not call `clear`/`discardReadBytes` on buffers owned by another codec.
- [ ] Every `slice/duplicate/copy` has clear ownership and release rules.
- [ ] Do not use a `ByteBuffer`/NIO view after its owning `ByteBuf` is released.
- [ ] Forwarding handlers do not release the same reference handed off to downstream handlers.
- [ ] Business handlers do not block the EventLoop waiting for more TCP bytes.
- [ ] Evaluate `Channel.isWritable()` separately from `ByteBuf.isWritable()`.
- [ ] Include tests for split/coalesced frames and non-advancing absolute reads.
- [ ] Have leak-detection tests/metrics and safe cancellation/timeout handling.

## 18. References

- [Netty `ByteBuf` API](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html) — `readerIndex`, `writerIndex`, `get/set`, `read/write`, `slice`, and `capacity`.
- [Netty `ByteBufAllocator` API](https://netty.io/4.1/api/io/netty/buffer/ByteBufAllocator.html) — allocating heap/direct buffers.
- [Netty `ByteToMessageDecoder` API](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html) — accumulating and decoding byte streams into messages.
- [Netty `LengthFieldBasedFrameDecoder` API](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html) — size-bounded length-prefixed framing.
- [Netty `EmbeddedChannel` API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — unit testing codecs and handlers.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — `refCnt`, `retain`, and `release`.
- [Java NIO `Buffer` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/Buffer.html) — `position`, `limit`, `capacity`, `mark`, `clear`, `flip`, and `rewind`.
- [Java NIO `ByteBuffer` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteBuffer.html) — relative/absolute access, `compact`, direct buffers, and slicing.

**Conclusion:** `ByteBuffer` uses **a single `position` with a `limit`** to coordinate read and write phases, whereas `ByteBuf` uses **separate `readerIndex` and `writerIndex`** so reading and writing can be interleaved directly. On Netty, that advantage only pays off when you simultaneously control **framing**, **memory ownership**, and **never blocking the EventLoop**. These examples illustrate Netty 4.x API concepts; always run tests and follow proper Content QA review before production deployment.

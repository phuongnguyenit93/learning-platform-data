# How get/set and read/write Differ in Index Impact

## 1. Why Does Netty Have Both getByte and readByte to Read One Byte?

A TCP server receives 12 bytes from a socket. The first four bytes are the **payload length**; the remaining eight bytes are the message. The server must check whether enough data has arrived before deciding to extract the message. If it uses **`readInt()`** to read the length while the payload is still incomplete, the read position has already moved forward by four bytes; without proper rollback, the next data arrival may be decoded incorrectly. With **`getInt(readerIndex())`**, the server can *peek* at the length **without consuming** any bytes.

That is the core difference:

- **`get/set`** are **absolute-position** accesses: they do not move either read/write index of the **ByteBuf being operated on**.
- **`read/write`** are **index-sequential** operations: reading advances **`readerIndex`**, and writing advances **`writerIndex`** by the corresponding number of bytes.

Misunderstanding this API pair commonly leads to **broken TCP framing, duplicated data, dropped bytes, malformed headers, `IndexOutOfBoundsException`**, or accidentally sending memory regions not established as payload over the network.

This lesson belongs to the **ByteBuf** chapter of module **RUNTIME_NETWORK_ENGINE_NETTY**. The module aims at building asynchronous clients/servers with **Netty**, mastering **EventLoop, Channel, ChannelPipeline, codecs, TCP/UDP**, managing **ByteBuf, reference counting, backpressure, TLS**, testing with **EmbeddedChannel**, and avoiding event-loop blocking.

### Learning Objectives

After this lesson, you will be able to:

1. Diagram and maintain the **`0 <= readerIndex <= writerIndex <= capacity`** invariant of `ByteBuf`.
2. Explain why **`getByte/setByte`** leave indices unchanged while **`readByte/writeByte`** update them.
3. Compute exact indices after a sequence of **`get/set/read/write`** calls, including multi-byte operations like **`readInt`** and **`writeShort`**.
4. Use **`getInt(readerIndex())`** to peek at a length prefix when a TCP frame is incomplete.
5. Use **`setInt(headerOffset, length)`** to backfill a reserved header without losing the current write position.
6. Distinguish **`slice/copy`**, **`readSlice/readRetainedSlice`**, ownership, **`retain/release`**, and test these cases with **JUnit 5 + EmbeddedChannel**.

## 2. ByteBuf Has Two Logical Pointers, Not Just One Position Pointer

Netty's **`ByteBuf`** exposes these basic properties:

| Property | Meaning |
| --- | --- |
| **`capacity()`** | Number of bytes currently addressable by absolute index in the buffer |
| **`maxCapacity()`** | Maximum capacity limit permitted by the buffer |
| **`readerIndex()`** | Start index of the **unread** region |
| **`writerIndex()`** | End index of the **validly written** region |
| **`readableBytes()`** | **`writerIndex - readerIndex`** |
| **`writableBytes()`** | **`capacity - writerIndex`** |
| **`isReadable()`** | Whether at least one unread byte exists |
| **`isWritable()`** | Whether writable space remains under the buffer's current conditions |
| **`refCnt()`** | Reference count if it is a reference-counted `ByteBuf` |

The indices must always maintain:

\[
0 \le \text{readerIndex} \le \text{writerIndex} \le \text{capacity}.
\]

Diagram for **`capacity = 10`**, **`readerIndex = 3`**, **`writerIndex = 7`**:

~~~text
Absolute index:
   0   1   2   3   4   5   6   7   8   9
 +---+---+---+---+---+---+---+---+---+---+
 | X | X | X | A | B | C | D | ? | ? | ? |
 +---+---+---+---+---+---+---+---+---+---+
              ^               ^           ^
        readerIndex=3    writerIndex=7  capacity=10

 [0, 3)   : logically consumed bytes
 [3, 7)   : readable bytes (4 bytes)
 [7, 10)  : remaining writable space
~~~

**X** marks bytes already passed by `readerIndex`, and **?** marks a region **not considered valid data** even though absolute indices can technically reach within `capacity`.

**Reading does not erase bytes.** Advancing `readerIndex` may leave old bytes in physical memory, though they are no longer part of the readable portion. **Writing does not automatically send data over the network**: it only updates the `ByteBuf`; transmission requires Channel/transport operations.

### Two Different Boundary Conditions

- **Absolute access** such as **`getByte(index)`** checks whether `index` lies within the valid address range of the buffer's capacity. It does not automatically protect you from reading regions **not yet established as payload** past `writerIndex`.
- **Sequential read** such as **`readByte()`** requires enough bytes inside **`[readerIndex, writerIndex)`**; if missing, it can throw **`IndexOutOfBoundsException`**.

This point is critical for security: **`getBytes` past `writerIndex` is not a valid way to read payload**. With pooled buffers, memory regions may be reused; never send, log, or process bytes that have not been validly written.

## 3. get*: Inspect at an Absolute Offset Without Moving Indices

Methods like **`getByte(index)`**, **`getUnsignedByte(index)`**, **`getShort(index)`**, **`getInt(index)`**, and **`getLong(index)`** fetch data from a passed offset:

~~~java
ByteBuf buf = Unpooled.buffer(8, 8);
try {
    buf.writeBytes(new byte[] {0x10, 0x20, 0x30, 0x40});

    int first = buf.getUnsignedByte(0);  // 0x10
    int third = buf.getUnsignedByte(2);  // 0x30
    int value = buf.getUnsignedShort(1); // 0x2030, big-endian

    assert buf.readerIndex() == 0;
    assert buf.writerIndex() == 4;
} finally {
    buf.release();
}
~~~

The **`get`** calls above **do not alter `readerIndex` or `writerIndex`**, even across consecutive `get` calls reading the same data region.

### get Uses an Absolute Index, Not Relative to readerIndex

Suppose `readerIndex` has already advanced from 0 to 2. **`getByte(0)`** still reads the byte at absolute offset 0, **not the byte currently at the start of the readable region**. To peek at the **next byte to be read** without moving the index, use:

~~~java
byte next = buf.getByte(buf.readerIndex());
~~~

To peek at a 4-byte header, verify **`readableBytes() >= 4`** before calling **`getInt(readerIndex())`**. This check is stronger than checking `capacity`: it ensures those four bytes lie in the **written and unconsumed** region.

### Endianness

Standard integer methods like **`getInt`** and **`readInt`** on `ByteBuf` use big-endian representation by default. For little-endian protocols, use the corresponding methods like **`getIntLE`** or **`readIntLE`**. **The difference between `get` and `read` remains index behavior**, not byte order.

## 4. set*: Modify Bytes at an Absolute Offset Without Publishing New Written Space

**`setByte(index, value)`**, **`setShort`**, **`setInt`**, and **`setLong`** write data at a specific offset but **do not advance `writerIndex`**:

~~~java
ByteBuf buf = Unpooled.buffer(8, 8);
try {
    buf.writeBytes(new byte[] {0x10, 0x20, 0x30});
    // Initially: reader=0, writer=3.

    buf.setByte(1, 0x7F); // Modifies already-written byte at offset 1.

    assert buf.readerIndex() == 0;
    assert buf.writerIndex() == 3;
    assert buf.getUnsignedByte(1) == 0x7F;
} finally {
    buf.release();
}
~~~

**Important warning:** **`setByte(6, 0x55)`** may succeed because offset 6 lies within `capacity=8`, yet it **does not jump `writerIndex` to 7**. For sequential read/write logic, the buffer still contains only **3 bytes of valid payload**.

~~~text
Before setByte(6, 0x55):
  [10 20 30 ?? ?? ?? ?? ??]  reader=0 writer=3 capacity=8

After setByte(6, 0x55):
  [10 20 30 ?? ?? ?? 55 ??]  reader=0 writer=3 capacity=8
             ^                         ^
       valid region is still only [0,3)
~~~

Never call **`writerIndex(7)`** just to "publish" the byte at offset 6 when positions 3–5 were never validly initialized; doing so can make the application treat uninitialized memory as data and transmit it over the network.

### When Is set* Very Useful?

When writing a binary frame with a length header, you sometimes **reserve space for the header first**, write the payload afterward, and then go back to fill in the exact length using **`setInt`**. Here, the header already belongs to the validly written region; `setInt` only updates its value without moving the final write position.

## 5. read*: Read Sequentially and Advance readerIndex

**`readByte()`** reads the byte at the **current `readerIndex`**, then increments `readerIndex` by **1**. **`readShort()`** reads **2 bytes**, advancing `readerIndex` by **2**. **`readInt()`** advances by **4**; **`readLong()`** advances by **8**. All require enough readable bytes.

~~~java
ByteBuf buf = Unpooled.wrappedBuffer(
    new byte[] {0x10, 0x20, 0x30, 0x40});
try {
    assert buf.readerIndex() == 0;
    assert buf.writerIndex() == 4;

    int first = buf.readUnsignedByte();  // 0x10
    assert buf.readerIndex() == 1;

    int nextTwo = buf.readUnsignedShort(); // 0x2030
    assert buf.readerIndex() == 3;

    int last = buf.readUnsignedByte();   // 0x40
    assert buf.readerIndex() == 4;
    assert buf.readableBytes() == 0;
} finally {
    buf.release();
}
~~~

Continuing to call **`readByte()`** when `readerIndex == writerIndex` causes Netty to report insufficient readable data (usually **`IndexOutOfBoundsException`**). Never assume a `ByteBuf` at full capacity still has data left to read: **`capacity` is not `readableBytes`**.

### readUnsignedByte Differs from readByte in Value Type, Not Index Behavior

- **`readByte()`** returns a **signed byte** (-128 to 127), advancing `readerIndex` by 1.
- **`readUnsignedByte()`** returns a **`short`** representing 0–255, also advancing `readerIndex` by 1.

If the physical byte is **`0xFF`**, `readByte` gives `-1` while `readUnsignedByte` gives `255`. **Both consume one byte**. With `getByte`/`getUnsignedByte`, the signedness difference is the same while both indices stay stationary.

## 6. write*: Write Sequentially and Advance writerIndex

**`writeByte(value)`** writes at the **current `writerIndex`**, then increments `writerIndex` by **1**. Similarly, **`writeShort`** advances by 2, **`writeInt`** by 4, **`writeLong`** by 8, and **`writeBytes(byte[])`** by the length of the array.

~~~java
ByteBuf buf = Unpooled.buffer(16, 16);
try {
    buf.writeByte(0x01);          // writer=1
    buf.writeShort(0x0203);       // writer=3
    buf.writeInt(0x04050607);     // writer=7
    buf.writeBytes(new byte[] {8, 9}); // writer=9

    assert buf.readerIndex() == 0;
    assert buf.writerIndex() == 9;
    assert buf.readableBytes() == 9;
} finally {
    buf.release();
}
~~~

### Does write Always Grow Capacity?

Do not assume every `ByteBuf` grows infinitely. Some buffers **can grow `capacity`** when writing while below **`maxCapacity`**; fixed, read-only, or limit-reached buffers may reject the operation. Distinguish:

- **`writerIndex`**: next write position, advances on a successful write.
- **`capacity`**: current capacity, changeable on expandable buffers.
- **`maxCapacity`**: configured capacity ceiling, not the number of bytes currently holding data.

In the example using **`Unpooled.buffer(8, 8)`**, both `capacity` and `maxCapacity` are 8. If `writerIndex` is 6, **`writeInt(...)`** needs 4 bytes while only 2 bytes are available; the operation fails because sufficient writable space cannot be ensured.

### writeBytes and Data Sources

**`writeBytes(byte[])`** advances the destination `ByteBuf`'s `writerIndex` by the bytes written. With **`writeBytes(ByteBuf src)`**, some overloads also **consume bytes from the source `ByteBuf`'s `readerIndex`**. Thus, the rule "write only affects `writerIndex`" applies to the **destination `ByteBuf` receiving the write**, whereas **auxiliary source/destination objects** may have their own changes depending on the overload.

To keep a source `ByteBuf`'s indices unchanged, use an overload taking explicit **`srcIndex`** and **`length`** after bounds checking. Read the Javadoc of the exact overload rather than guessing behavior from the method name alone.

## 7. Comparison Table of get/set and read/write

| Task | Example API | Target index | buf's `readerIndex` | buf's `writerIndex` |
| --- | --- | --- | --- | --- |
| Inspect 1 byte | **`getByte(i)`** | Absolute position **`i`** | Unchanged | Unchanged |
| Inspect 4 bytes | **`getInt(i)`** | **`i..i+3`** | Unchanged | Unchanged |
| Modify 1 byte | **`setByte(i,x)`** | Absolute position **`i`** | Unchanged | Unchanged |
| Modify 4 bytes | **`setInt(i,x)`** | **`i..i+3`** | Unchanged | Unchanged |
| Consume next byte | **`readByte()`** | **`readerIndex`** | **`+1`** | Unchanged |
| Consume next 4 bytes | **`readInt()`** | From **`readerIndex`** | **`+4`** | Unchanged |
| Write 1 new byte | **`writeByte(x)`** | **`writerIndex`** | Unchanged | **`+1`** |
| Write 4 new bytes | **`writeInt(x)`** | From **`writerIndex`** | Unchanged | **`+4`** |
| Skip n readable bytes | **`skipBytes(n)`** | From `readerIndex` | **`+n`** | Unchanged |
| Reset logical position | **`clear()`** | Does not necessarily write/erase memory | Set to 0 | Set to 0 |

**This table describes operations on the target buffer itself when successful.** For APIs accepting **another `ByteBuf`** as source/destination, check the second object's indices as well:

- **`getBytes(index, byte[])`**: does not alter source `ByteBuf`'s `readerIndex`/`writerIndex`; reads from absolute offset.
- **`getBytes(index, ByteBuf dst)`**: **source `ByteBuf`** indices stay unchanged, though an overload may **advance `dst`'s `writerIndex`**.
- **`setBytes(index, byte[])`**: does not advance destination `ByteBuf`'s `writerIndex`.
- **`setBytes(index, ByteBuf src)`**: **destination `ByteBuf`** keeps both indices unchanged, though overloads without `srcIndex` can **advance `src`'s `readerIndex`**.
- **`readBytes(byte[])`**: advances source buffer's `readerIndex`; Java arrays have no `ByteBuf` indices.
- **`writeBytes(byte[])`**: advances destination buffer's `writerIndex`; Java arrays have no `ByteBuf` indices.

A method named **`get`** does not inherently guarantee that all involved objects remain unchanged. Always verify the contract of the **exact overload**.

## 8. Practice Tracing Indices Step by Step

Given a `ByteBuf` with **`capacity=8, maxCapacity=8`**, initially `readerIndex=writerIndex=0`. Execute these statements in exact order:

~~~java
buf.writeBytes(new byte[] {0x10, 0x20, 0x30, 0x40});
int x = buf.getUnsignedByte(2);
buf.setByte(1, 0x7F);
int y = buf.readUnsignedByte();
int z = buf.readUnsignedShort();
buf.writeByte(0x55);
~~~

| Step | Value / transition | readerIndex | writerIndex | readableBytes |
| --- | --- | ---: | ---: | ---: |
| Initialize | Empty | 0 | 0 | 0 |
| `writeBytes(4 bytes)` | Valid content: **`10 20 30 40`** (hex) | 0 | 4 | 4 |
| `getUnsignedByte(2)` | **`x = 0x30`** | 0 | 4 | 4 |
| `setByte(1, 0x7F)` | Content: **`10 7F 30 40`** | 0 | 4 | 4 |
| `readUnsignedByte()` | **`y = 0x10`** | 1 | 4 | 3 |
| `readUnsignedShort()` | **`z = 0x7F30`** (big-endian) | 3 | 4 | 1 |
| `writeByte(0x55)` | Content: **`10 7F 30 40 55`** | 3 | 5 | 2 |

So after the final statement:

- **`readerIndex = 3`**
- **`writerIndex = 5`**
- **`readableBytes = 2`**
- The next two readable bytes are **`0x40`** and **`0x55`**.

**`get`** does not advance the parser; **`set`** does not publish new data; **`read`** consumes data; **`write`** appends to the end of the written region. Work through the table by hand before running the code.

### Standalone Java Class for Observation

**ByteBufIndexWalkthrough.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

public final class ByteBufIndexWalkthrough {
    static void printState(String step, ByteBuf b) {
        System.out.printf("%s: reader=%d writer=%d readable=%d capacity=%d%n",
            step, b.readerIndex(), b.writerIndex(),
            b.readableBytes(), b.capacity());
    }

    public static void main(String[] args) {
        ByteBuf buf = Unpooled.buffer(8, 8);
        try {
            printState("start", buf);
            buf.writeBytes(new byte[] {0x10, 0x20, 0x30, 0x40});
            printState("after writeBytes", buf);

            int x = buf.getUnsignedByte(2);
            printState("after getUnsignedByte(2)", buf);

            buf.setByte(1, 0x7F);
            printState("after setByte(1)", buf);

            int y = buf.readUnsignedByte();
            printState("after readUnsignedByte", buf);

            int z = buf.readUnsignedShort();
            printState("after readUnsignedShort", buf);

            buf.writeByte(0x55);
            printState("after writeByte", buf);

            System.out.printf("x=0x%02X y=0x%02X z=0x%04X%n", x, y, z);
        } finally {
            buf.release();
        }
    }
}
~~~

To run, the application needs a **`Netty 4.1.x`** dependency consistent with the project. In ordinary Java programs, **`assert`** only runs when the JVM is launched with **`-ea`**; the JUnit test examples in the later section do not rely on that flag.

## 9. Real-World Scenario 1: Write Header First, Patch Length Afterward with setInt

A TCP protocol writes frames consisting of a **4-byte payload length** and a UTF-8 payload. When starting to construct the frame, the application does not yet know how long the payload will be. It can:

1. **`writeInt(0)`** to reserve header space, advancing `writerIndex` by 4.
2. **`writeBytes(payload)`** to write the payload, advancing `writerIndex` by the byte count.
3. **`setInt(headerOffset, payloadLength)`** to update the header **without altering `writerIndex`**.

~~~mermaid
flowchart LR
    A["reader=0, writer=0"] --> B["writeInt(0): writer=4"]
    B --> C["writeBytes(PING): writer=8"]
    C --> D["setInt(0,4): writer still =8"]
    D --> E["Frame: 00 00 00 04 50 49 4E 47"]
~~~

**LengthPrefixWriter.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.charset.StandardCharsets;

public final class LengthPrefixWriter {
    public static void main(String[] args) {
        ByteBuf out = Unpooled.buffer(16, 1024);
        try {
            int headerOffset = out.writerIndex();
            out.writeInt(0); // 4 header bytes written and published.

            int payloadStart = out.writerIndex();
            byte[] payload = "PING".getBytes(StandardCharsets.UTF_8);
            out.writeBytes(payload);

            int payloadLength = out.writerIndex() - payloadStart;
            out.setInt(headerOffset, payloadLength);

            System.out.println("length=" + out.getInt(headerOffset));
            System.out.println("reader=" + out.readerIndex()
                + ", writer=" + out.writerIndex());
            // length=4, reader=0, writer=8.
        } finally {
            out.release();
        }
    }
}
~~~

**Why not use `writeInt(payloadLength)` in the final step?** Because `writeInt` writes at the **current `writerIndex`**, i.e., after the payload; it would **append four new bytes at the end of the frame** instead of patching the earlier header. **`setInt`** fits because an already-written offset needs to be modified.

### Warning on Manually Adjusting writerIndex

You can call **`writerIndex(...)`** manually in specialized algorithms if every byte in the newly published range has been validly initialized and bounds are guaranteed. However, for beginners, **never use `writerIndex` to "compensate" for `setByte` not advancing the index**. The safe pattern for appending payloads is **`writeByte/writeBytes`** or reserving headers via `write` and patching via `set`.

In Netty, **`LengthFieldPrepender`** is the standard handler for prepending outbound length fields. You do not need to write length headers manually in every app; the example here illustrates the difference between `set` and `write`.

## 10. Real-World Scenario 2: Peeking Length Prefix When TCP Frame Is Incomplete

Suppose the client sends a frame formatted as:

~~~text
4-byte length | N-byte payload
00 00 00 04   | 50 49 4E 47
    length=4  |   P  I  N  G
~~~

Because TCP is a byte stream, the server might receive:

~~~text
Read #1: [00 00]
Read #2: [00 04 50 49]
Read #3: [4E 47]
~~~

If the decoder calls **`readInt()`** when only two bytes exist, it fails due to insufficient data. If all four header bytes are present while the payload is incomplete, calling `readInt` up front advances `readerIndex` by four bytes, forcing the decoder to roll back properly when waiting for more.

### Safe Pattern: get First, read When Sufficient

~~~java
if (in.readableBytes() < Integer.BYTES) {
    return; // Insufficient 4-byte header.
}

int payloadLength = in.getInt(in.readerIndex()); // Does not consume.
if (payloadLength < 0 || payloadLength > MAX_PAYLOAD) {
    throw new CorruptedFrameException("Invalid length: " + payloadLength);
}

if (in.readableBytes() < Integer.BYTES + payloadLength) {
    return; // Incomplete full frame, keep readerIndex unchanged.
}

in.skipBytes(Integer.BYTES); // Consume header once frame is complete.
out.add(in.readRetainedSlice(payloadLength)); // Consume payload.
~~~

In this logic, **`getInt`** is a peek; it leaves the index unchanged when waiting for more data. Only once the entire frame is guaranteed present does the decoder call **`skipBytes`** and **`readRetainedSlice`** to consume the exact amount of data.

### Complete Netty 4.1.x Decoder

**LengthFrameDecoder.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import java.util.List;

public final class LengthFrameDecoder extends ByteToMessageDecoder {
    public static final int MAX_PAYLOAD = 1024;

    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf in, List<Object> out) {
        if (in.readableBytes() < Integer.BYTES) {
            return;
        }

        // Absolute peek: does not change readerIndex.
        int length = in.getInt(in.readerIndex());
        if (length < 0 || length > MAX_PAYLOAD) {
            throw new CorruptedFrameException(
                "Invalid payload length: " + length);
        }

        if (in.readableBytes() < Integer.BYTES + length) {
            return; // Buffer preserves readerIndex to wait for remaining bytes.
        }

        in.skipBytes(Integer.BYTES);
        // Derived slice carries its own retain to stay safe after
        // ByteToMessageDecoder cleans up the cumulation buffer.
        out.add(in.readRetainedSlice(length));
    }
}
~~~

In practice, Netty's **`LengthFieldBasedFrameDecoder`** already solves many framing and size-limiting needs and should normally be preferred when the format fits. **`LengthFrameDecoder`** here demonstrates why **peeking** should be separated from **consuming**.

### Why Bound the Length?

If a client sends an excessively large length, a decoder without bounds checking may hold waiting data indefinitely, inflating memory or overflowing when computing header + payload. Bounding **`0 <= length <= MAX_PAYLOAD`** and adding **`Integer.BYTES`** only after validation protects both arithmetic and memory in this example.

If the protocol requires non-empty payloads, change the condition to **`length <= 0`**. For protocols allowing zero-length frames, **`readRetainedSlice(0)`** can still represent an empty message; the application must define semantics clearly rather than assuming zero is an error by default.

## 11. mark/reset: Another Way to Handle Incomplete Data

**`markReaderIndex()`** and **`resetReaderIndex()`** save and restore the read position:

~~~java
buf.markReaderIndex();
int header = buf.readInt();
// If rolling back is needed:
buf.resetReaderIndex();
~~~

However, the snippet above **only runs `readInt` when 4 bytes are already present**. Marking does not make an underflowing read valid. The full pattern must check:

~~~java
if (buf.readableBytes() < Integer.BYTES) {
    return;
}

buf.markReaderIndex();
int length = buf.readInt(); // readerIndex advanced by 4.
if (length < 0 || length > MAX_PAYLOAD) {
    throw new CorruptedFrameException("Invalid length");
}
if (buf.readableBytes() < length) {
    buf.resetReaderIndex(); // Need to wait for more, roll back header too.
    return;
}

out.add(buf.readRetainedSlice(length));
~~~

**In parsers that only need to inspect a few leading bytes**, **`getInt(readerIndex())`** is usually less stateful than mark/reset. The mark/reset pattern is helpful when a parser has multiple speculative read branches, though it requires strictly resetting on every short-input branch.

**`markWriterIndex()/resetWriterIndex()`** have a similar effect on the write index, but they are not an undo mechanism for physical memory contents. Resetting `writerIndex` only changes the published byte range; it does not erase or revert bytes already written into memory.

## 12. slice, readSlice, retainedSlice, copy: Indices and Memory Ownership

Both frame splitting and business offloading require knowing whether a returned `ByteBuf` is a **shared-memory view** or a **copy**.

| API | Effect on source `ByteBuf` | Returned data | Ownership note |
| --- | --- | --- | --- |
| **`slice(index, length)`** | Reader/writer unchanged | View sharing memory | Does not retain; do not outlive source without ownership |
| **`retainedSlice(index, length)`** | Reader/writer unchanged | View sharing memory | Increments/manages reference properly for the view |
| **`readSlice(length)`** | **Advances `readerIndex` by `length`** | View sharing memory | Does not retain; bug-prone if source gets released |
| **`readRetainedSlice(length)`** | **Advances `readerIndex` by `length`** | View sharing memory | Holds reference ownership suitable for forwarding |
| **`copy(index, length)`** | Reader/writer unchanged | New `ByteBuf` holding a copy | Recipient must release the copy |
| **`readBytes(length)`** | **Advances `readerIndex` by `length`** | New `ByteBuf` holding a copy | Recipient must release the copy |

**Indices of a slice/duplicate `ByteBuf` are logically independent**, while physical data may be shared; modifying a byte in one view can reflect in another. **Do not confuse index independence with memory independence or reference-count independence.**

### Example of readSlice and readRetainedSlice

~~~java
ByteBuf parent = Unpooled.buffer(8, 8);
try {
    parent.writeBytes(new byte[] {1, 2, 3, 4});

    // Advances parent's readerIndex from 0 to 2.
    ByteBuf view = parent.readSlice(2);
    assert parent.readerIndex() == 2;
    assert view.readUnsignedByte() == 1;

    // Caution: view has no independent retain; must NOT
    // use view after parent releases down to refCnt=0.
} finally {
    parent.release();
}
~~~

**If a slice must cross to another handler, be queued, or survive past the callback**: use **`readRetainedSlice`** or **`retainedSlice`** per the decoder's contract, and release when the recipient finishes. Never retain indiscriminately, as every retain must have a balanced release.

### discardReadBytes Is Not Data Erasure

**`discardReadBytes()`** can compact the readable region to the front of the buffer and shift indices:

~~~text
Before: [A B | C D E | ? ?]   reader=2, writer=5
After:  [C D E | ...   ]     reader=0, writer=3
~~~

This is a storage-space optimization, **not secure erasure of old contents**. Previously recorded offsets may no longer point to the expected data; avoid indiscriminate use when slices/views still depend on the original memory.

**`clear()`** only resets `readerIndex` and `writerIndex` to 0; it does not necessarily zero all bytes. Never use `clear` to protect secrets stored in memory.

## 13. JUnit 5 Tests: Index Effects

The following tests use **Netty 4.1.x** and **JUnit Jupiter**. Exercises can use a compatible **`io.netty:netty-all`** dependency; add JUnit 5 per your build system.

**ByteBufIndexTest.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ByteBufIndexTest {
    @Test
    void getAndSetDoNotMoveIndicesButReadAndWriteDo() {
        ByteBuf buf = Unpooled.buffer(8, 8);
        try {
            buf.writeBytes(new byte[] {0x10, 0x20, 0x30, 0x40});
            assertEquals(0, buf.readerIndex());
            assertEquals(4, buf.writerIndex());

            assertEquals(0x30, buf.getUnsignedByte(2));
            buf.setByte(1, 0x7F);
            assertEquals(0, buf.readerIndex());
            assertEquals(4, buf.writerIndex());

            assertEquals(0x10, buf.readUnsignedByte());
            assertEquals(0x7F30, buf.readUnsignedShort());
            assertEquals(3, buf.readerIndex());
            assertEquals(4, buf.writerIndex());

            buf.writeByte(0x55);
            assertEquals(3, buf.readerIndex());
            assertEquals(5, buf.writerIndex());
            assertEquals(2, buf.readableBytes());
            assertEquals(0x40, buf.readUnsignedByte());
            assertEquals(0x55, buf.readUnsignedByte());
            assertEquals(0, buf.readableBytes());
        } finally {
            buf.release();
        }
    }

    @Test
    void setOutsideWriterIndexDoesNotPublishReadableBytes() {
        ByteBuf buf = Unpooled.buffer(8, 8);
        try {
            buf.writeByte(0x11); // writer=1
            buf.setByte(5, 0x66); // Valid per capacity, writer still 1.

            assertEquals(0, buf.readerIndex());
            assertEquals(1, buf.writerIndex());
            assertEquals(1, buf.readableBytes());
            assertEquals(0x66, buf.getUnsignedByte(5));

            assertEquals(0x11, buf.readUnsignedByte());
            assertThrows(IndexOutOfBoundsException.class, () -> {
                buf.readUnsignedByte(); // Byte at offset 5 not published.
            });
        } finally {
            buf.release();
        }
    }

    @Test
    void setIntPatchesHeaderWithoutMovingWriterIndex() {
        ByteBuf out = Unpooled.buffer(16, 16);
        try {
            int offset = out.writerIndex();
            out.writeInt(0);
            out.writeBytes(new byte[] {'P', 'I', 'N', 'G'});
            assertEquals(8, out.writerIndex());

            out.setInt(offset, 4);
            assertEquals(8, out.writerIndex());
            assertEquals(0, out.readerIndex());
            assertEquals(4, out.getInt(offset));
            assertEquals(4, out.readInt()); // Now consume the header.
            assertEquals(4, out.readerIndex());
        } finally {
            out.release();
        }
    }
}
~~~

The three tests clearly distinguish:

1. **`get/set` do not alter indices**, whereas `read/write` advance by the exact byte counts.
2. **`set` within capacity does not automatically make that region readable**.
3. **`setInt` can patch a reserved header**, while `writerIndex` remains at the end of the payload.

**Not executing code in STEP 4** is a constraint of the authoring workflow; these snippets are provided for learners and subsequent verification stages to run in an appropriate Netty/JUnit environment.

## 14. Testing Partial-Input Parsing with EmbeddedChannel

**`EmbeddedChannel`** runs a handler pipeline in memory. It creates no real TCP socket, yet it can simulate **inbound `ByteBuf` chunks split at arbitrary points**, making it an effective way to catch index bugs in a frame decoder.

### 14.1. Frame Arriving in Three Chunks

**LengthFrameDecoderTest.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.*;

class LengthFrameDecoderTest {
    @Test
    void fragmentedLengthAndPayloadProduceExactlyOneFrame() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new LengthFrameDecoder());
        ByteBuf frame = null;
        try {
            // Only 2 of 4 header bytes arrived.
            channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 0}));
            assertNull(channel.readInbound());

            // Header completes, only 1 payload byte arrived.
            channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 4, 'P'}));
            assertNull(channel.readInbound());

            // Final 3 payload bytes complete one PING message.
            channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {'I', 'N', 'G'}));
            frame = channel.readInbound();
            assertNotNull(frame);
            assertEquals("PING",
                frame.toString(StandardCharsets.UTF_8));
            assertEquals(4, frame.readableBytes());
            assertNull(channel.readInbound());
        } finally {
            if (frame != null) {
                frame.release(); // Test owns the returned frame.
            }
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void twoCompleteFramesInOneReadProduceTwoMessages() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new LengthFrameDecoder());
        ByteBuf first = null;
        ByteBuf second = null;
        try {
            ByteBuf input = Unpooled.buffer();
            input.writeInt(2).writeBytes(new byte[] {'O', 'K'});
            input.writeInt(1).writeByte('X');
            channel.writeInbound(input); // Ownership moves to pipeline.

            first = channel.readInbound();
            second = channel.readInbound();
            assertNotNull(first);
            assertNotNull(second);
            assertEquals("OK",
                first.toString(StandardCharsets.UTF_8));
            assertEquals("X",
                second.toString(StandardCharsets.UTF_8));
            assertNull(channel.readInbound());
        } finally {
            if (first != null) first.release();
            if (second != null) second.release();
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Why are these two tests important?** One received `ByteBuf` does not equal one frame. The first test shows multiple reads combining into one message; the second shows one read producing multiple messages. **`getInt(readerIndex())`** lets the decoder avoid consuming the header while the payload is incomplete, so it still decodes properly once all bytes arrive.

**Limitation:** `EmbeddedChannel` tests codec/pipeline code and reference counting, not real behavior of **Selectors, EventLoopGroup, TCP kernel buffers, TLS handshakes, socket accept**, or backpressure under load. Those factors require integration and load tests.

## 15. Dangerous Misconceptions

| Misconception | Why it is wrong | How to handle it |
| --- | --- | --- |
| “`getByte()` reads the next byte.” | `getByte` uses an **absolute offset**, not the current `readerIndex` | Use `getByte(readerIndex())` to peek at the next byte |
| “`setByte()` automatically increments `writerIndex`.” | `set` writes at an absolute offset, **without publishing new data** | Use `writeByte` to append |
| “`getInt(index)` always reads valid data if `index` is within `capacity`.” | The offset might lie in an **unwritten** region | Check `readableBytes` and offset bounds before parsing |
| “`readInt()` only inspects the header.” | `readInt` **advances `readerIndex` by 4** | Use `getInt(readerIndex())` to peek |
| “`writeInt(length)` at the end fixes the header.” | `writeInt` appends 4 bytes at `writerIndex` | Use `setInt(headerOffset, length)` |
| “`capacity` equals `readableBytes`.” | Only `[readerIndex, writerIndex)` is readable | Use `readableBytes()`/`writableBytes()` |
| “When `readerIndex` increases, old bytes disappear from RAM.” | It is a logical index, not physical erasure | Do not treat read/clear/discard as secure deletion |
| “All `get/set` calls leave every buffer's indices unchanged.” | Overloads accepting another `ByteBuf` as src/dst may change the other object's indices | Check the Javadoc for the exact overload |
| “`readSlice` produces an independent copy.” | `readSlice` is a shared-memory view | Use `copy` or `retainedSlice` when appropriate ownership is needed |
| “`readRetainedSlice` only advances `readerIndex`.” | It also creates a view carrying reference ownership that must be released | Ensure the owner releases it properly |
| “One TCP read is one frame.” | TCP is a byte stream, not segmented by message | Use a framing decoder and partial-input tests |
| “`clear()` erases sensitive data.” | `clear` only resets indices | Design dedicated secret-handling policies |
| “Having enough `capacity` allows calling `readInt`.” | `readInt` requires **`readableBytes >= 4`**, not just capacity | Check published data |
| “Setting at offset 10 and advancing `writerIndex` to 11 is always safe.” | May expose uninitialized bytes between offsets | Write sequentially or initialize everything before publishing |

### Diagnosing IndexOutOfBoundsException

When a `ByteBuf`-related exception occurs, log/measure in a bounded way:

- **`readerIndex`**, **`writerIndex`**, **`capacity`**, **`readableBytes`**, **`writableBytes`**.
- Size of the header/frame being read or written.
- Operation type: get/set/read/write and index/length (if absolute access).
- Protocol state and **Channel ID**, while avoiding dumping sensitive payloads.

Never "fix" `IndexOutOfBoundsException` by recklessly increasing `writerIndex`. Determine whether the root cause is **incomplete TCP data**, **wrong framing**, **an already-released buffer**, **insufficient `capacity`/`maxCapacity`**, or **an index-management bug**.

## 16. Relationship to ChannelPipeline, EventLoop, TLS, UDP, and Backpressure

### Inbound TCP and ChannelPipeline

The TCP byte stream enters the pipeline as one or more `ByteBuf` instances. **`ByteToMessageDecoder`** can accumulate bytes for incomplete frames and emit messages when ready. If a custom decoder modifies `readerIndex` when a frame is incomplete without rolling back, parsing will break when subsequent bytes arrive.

Typical pipeline layout:

~~~text
NioSocketChannel
  -> LengthFieldBasedFrameDecoder or LengthFrameDecoder
  -> StringDecoder / MessageDecoder
  -> BusinessHandler
  -> Outbound Encoder
  -> Transport
~~~

Outbound flow in the pipeline travels toward **`HeadContext`**, opposite to inbound. The **`get/set/read/write`** rules still hold for whichever `ByteBuf` a decoder/encoder holds, but a write's **`ChannelFuture`** only confirms local write completion per Netty's contract, not that the peer has processed the data.

### Never Block the EventLoop While Parsing

An EventLoop can serve multiple Channels. Parsing must have **bounded size and work**; never use busy loops waiting for bytes, `Thread.sleep`, synchronous JDBC, or **`writeFuture.sync()/await()`** inside callbacks. When a frame is incomplete, the decoder simply **returns** so Netty can read more bytes on the next cycle.

### Reference Counting

**`ByteBuf`** can use direct memory and reference counting. Handlers that auto-release inbound messages must **`retain`** before keeping a buffer past the callback. If a parser emits **`readRetainedSlice`**, the next stage owns a reference to release; when a test reads from `EmbeddedChannel`, the test must release the result.

Never use `refCnt` as a counter of "how many bytes were read": **`readerIndex` and `writerIndex`** track read/write state, whereas **`refCnt`** tracks memory ownership. They are completely different.

### TLS

With TLS enabled, **`SslHandler`** decrypts ciphertext into plaintext `ByteBuf` before custom frame decoders interpret the application protocol. Calling **`getInt(0)`** on ciphertext is not how you read a plaintext length field; parse **after TLS decryption**, at the right payload offset and frame format. A successful TCP connect also does not mean the TLS handshake has finished.

### UDP

UDP is typically represented in Netty as **`DatagramPacket`** whose **`content()` is a `ByteBuf`**. Received datagrams carry their own message boundaries, yet the payload can still be a binary structure with headers/fields; when parsing it, **`ByteBuf`** index rules work identically to TCP. The difference is that TCP stream framing is not needed just to separate two independent datagrams.

### Backpressure

When an application receives payloads too fast or generates outbound data too quickly, growing `capacity` or retaining many `ByteBuf` instances can increase memory usage. **`AUTO_READ`**, **`Channel.isWritable()`**, **`WriteBufferWaterMark`**, and bounded queues regulate load at different layers; never advance `writerIndex` to "bypass" limit checks. Parsers must reject oversized lengths early, not wait until gigabytes accumulate.

## 17. Practice Exercises

### Exercise A — Hand-Trace Indices

Buffer `capacity=12`, initially `reader=writer=0`. Execute sequentially:

~~~java
buf.writeInt(0x01020304);
buf.getUnsignedShort(1);
buf.readUnsignedByte();
buf.setByte(2, 0x7F);
buf.writeShort(0x5566);
~~~

Compute `readerIndex`/`writerIndex`/`readableBytes` after each step. What is the value of **`getUnsignedShort(1)`**? After `setByte`, which bytes remain readable?

### Exercise B — Fix a Broken Frame Encoder

Given:

~~~java
int header = buf.writerIndex();
buf.writeInt(0);
buf.writeBytes(payload);
buf.writeInt(payload.length); // Where is the bug?
~~~

Fix it with **`setInt(header, payload.length)`**. Explain why the valid frame's `writerIndex` must equal **`4 + payload.length`** if the buffer starts at `writerIndex=0`.

### Exercise C — Parser Receiving Incomplete Data

Modify the decoder in Section 10 to receive a frame split across four chunks, where the first two chunks do not complete the header. Prove `readerIndex` does not advance on short reads; when the frame completes, verify exactly **one message** is emitted.

### Exercise D — Compare slice and copy

Create a `ByteBuf` containing `ABCDE`, call `readSlice(2)`, and then create a `copy` of the remaining region. Mutate one byte in the original buffer and check how the slice and copy reflect the change differently. Explain why a view must not be kept after the parent is released if it lacks a retain.

### Exercise E — Two-ByteBuf Overloads

Given **`src`** with `readerIndex=2`, `writerIndex=8` and an empty **`dst`**. Compare **`dst.writeBytes(src)`** with an overload taking fixed `srcIndex`/`length`. Measure `src`'s `readerIndex` and `dst`'s `writerIndex` before and after, and explain why saying "write only increments `writerIndex`" does not tell the whole story when a source buffer is involved.

### Exercise F — Guarding Against Abnormal Lengths

Suppose a client sends a length field of **`0x7FFFFFFF`**. Design the decoder's response when **`MAX_PAYLOAD=1024`**: do not allocate memory based on the length, do not advance `readerIndex` arbitrarily, emit a protocol error, and close/drop per policy.

### Self-Check Questions

1. What is the invariant among `readerIndex`, `writerIndex`, and `capacity`?
2. Does `getByte(0)` still inspect offset 0 after `readerIndex` has advanced to 5?
3. Does `setInt(0, n)` increase `writerIndex` by 4?
4. How do `readInt` and `getInt(readerIndex)` differ?
5. Why can `readInt` fail when `capacity` has 100 bytes yet `readableBytes` is only 2?
6. At which offset does `writeInt` write? Is it guaranteed to expand capacity when needed?
7. Does `clear()` erase physical data?
8. Can you `setByte` at an offset greater than `writerIndex` and less than `capacity`? Does that make the region readable?
9. Why should a length-prefixed decoder peek at the header with `getInt`?
10. How does `readRetainedSlice` differ from `readSlice` in ownership?
11. Why can a single TCP read produce multiple messages or zero messages?
12. When `getBytes`/`setBytes` take another `ByteBuf` as source/destination, can the other buffer's indices change?
13. Why must a test reading a `ByteBuf` from `EmbeddedChannel` release it?
14. Are `readerIndex`/`writerIndex` directly tied to `ChannelFuture` write success?

**Completion criteria:** Learners accurately predict the index effects of `get/set/read/write`, know how to use **`getInt` to peek** and **`setInt` to patch** without misaligning data regions, build a decoder handling fragmented TCP frames, test with **`EmbeddedChannel`**, manage ownership, and never rely on `capacity` as a measure of readable data.

## 18. References

- **Netty 4.1 — ByteBuf:** https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html — `readerIndex`, `writerIndex`, `get/set/read/write`, `capacity`, and index helpers.
- **Netty 4.1 — ByteBuf API readRetainedSlice:** https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html#readRetainedSlice-int- — views and ownership.
- **Netty 4.1 — Unpooled:** https://netty.io/4.1/api/io/netty/buffer/Unpooled.html — creating/wrapping `ByteBuf`.
- **Netty 4.1 — ByteToMessageDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html — accumulating bytes and partial decoding.
- **Netty 4.1 — LengthFieldBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html — binary TCP framing.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — testing decoders without sockets.
- **Netty 4.1 — ReferenceCountUtil:** https://netty.io/4.1/api/io/netty/util/ReferenceCountUtil.html — release and retain rules.

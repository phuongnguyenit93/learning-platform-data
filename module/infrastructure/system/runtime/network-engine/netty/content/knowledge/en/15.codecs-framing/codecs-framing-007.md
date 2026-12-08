# FixedLengthFrameDecoder and Fixed Frame Sizes

## 1. Why Does TCP Need Message Framing?

TCP provides a **continuous byte stream**, preserving no boundaries between application calls to `write()` or `writeAndFlush()`. A server might send two messages across two writes while the client receives them in one read; conversely, a single message might be split across multiple reads.

Suppose a protocol specifies every record is exactly **8 bytes**:

```text
Record A: 01 02 03 04 05 06 07 08
Record B: 11 12 13 14 15 16 17 18

Socket reads might receive:
  read 1: 01 02 03
  read 2: 04 05 06 07 08 11 12
  read 3: 13 14 15 16 17 18

Or:
  read 1: 01 02 03 04 05 06 07 08 11 12 13 14 15 16 17 18
```

If a handler treats every `channelRead()` as one message, logic breaks immediately whenever TCP splits or coalesces bytes. `FixedLengthFrameDecoder` handles protocols with a **fixed frame size**: it cumulates inbound bytes and emits a frame only once the exact configured number of bytes has arrived.

This lesson belongs to the **Codecs and Framing** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module. The module aims to build asynchronous network clients/servers with Netty, covering `EventLoop`, `Channel`, `ChannelPipeline`, handlers, codecs, TCP/UDP transports, `ByteBuf`, reference counting, backpressure, TLS, and `EmbeddedChannel` testing.

After this lesson, you will be able to:

- Explain why TCP does not preserve message boundaries.
- Configure `FixedLengthFrameDecoder` with lengths measured in **bytes**.
- Distinguish a fragmented frame, multiple coalesced frames, and an incomplete frame.
- Build decoders/encoders for fixed-size binary records.
- Arrange inbound/outbound pipelines in proper order, including with TLS.
- Test frames with `EmbeddedChannel` and manage `ByteBuf` ownership.
- Recognize when fixed-size protocols fit and when length-field or delimiter framing is better.

## 2. What Is Fixed-Length Framing?

### 2.1. Definition

A fixed-length protocol mandates that every message has the exact same byte size. For example:

```text
FRAME_SIZE = 16 bytes

[ magic: 2 ][ version: 1 ][ type: 1 ]
[ requestId: 4 ][ payload: 8 ]
      2          1       1        4          8
  ---------------------------------------------
                  16 bytes
```

Once the frame size is known to be 16 bytes, the decoder slices the stream into blocks:

- 0–15: first frame.
- 16–31: second frame.
- 32–47: third frame.

These offsets are relative to the start of the protocol stream; in a live `ByteBuf`, positions also depend on the current `readerIndex()`.

### 2.2. Decoder Does Not Need to Read a Length Field

Unlike length-prefix framing, fixed-length framing **needs no payload length field to locate the end**. The size is agreed upon beforehand via protocol or configuration.

Example of a 16-byte frame:

| Offset | Size | Field | Meaning |
| ---: | ---: | --- | --- |
| 0 | 2 bytes | Magic | Identifies protocol. |
| 2 | 1 byte | Version | Record version. |
| 3 | 1 byte | Type | Message type. |
| 4 | 4 bytes | Request ID | Correlation ID. |
| 8 | 8 bytes | Payload | Fixed-length data. |
| | **16 bytes** | **Total** | Frame size. |

If the actual payload is shorter than 8 bytes, the protocol must explicitly define padding or how content length is encoded within those 8 bytes. The fixed-length decoder does not know which bytes are padding.

### 2.3. Size Is in Bytes, Not Characters

Frame length is always measured in **bytes**. With UTF-8, a character can occupy one to several bytes; `String.length()` returns the number of UTF-16 code units in a Java String, not UTF-8 bytes.

Example:

```java
import java.nio.charset.StandardCharsets;

String text = "Netty";
int javaLength = text.length(); // 5
int wireLength = text.getBytes(StandardCharsets.UTF_8).length; // 5

String vietnamese = "mạng";
int charUnits = vietnamese.length();
int utf8Bytes = vietnamese.getBytes(StandardCharsets.UTF_8).length;
// The two values are not necessarily equal.
```

Never compute frame sizes using Java character count. Determine the charset and count bytes after encoding.

## 3. TCP Segmentation and Coalescing

### 3.1. One Frame Can Arrive Across Multiple Reads

Suppose a frame is 8 bytes, but Netty initially receives 3 bytes:

```text
Expected frame:  [01 02 03 04 05 06 07 08]

Inbound chunk #1:
                  [01 02 03]
                  readableBytes = 3
                  fewer than 8 → emit no frame yet

Inbound chunk #2:
                  [04 05 06 07 08]
                  cumulation reaches 8 → emit frame
```

There is no error simply because one read receives fewer bytes than the frame size. The decoder must **retain the incomplete portion** to combine with the next chunk.

### 3.2. Multiple Frames Can Arrive in One Chunk

```text
One inbound chunk:
[01 02 03 04 05 06 07 08 11 12 13 14 15 16 17 18]
 \---------------/ \---------------/
     frame A             frame B

FixedLengthFrameDecoder(8):
  output #1: [01 02 03 04 05 06 07 08]
  output #2: [11 12 13 14 15 16 17 18]
```

A decoder must never assume one `channelRead()` corresponds to exactly one frame. When multiple complete frames are present, `ByteToMessageDecoder` invokes decode logic repeatedly to emit each remaining frame.

### 3.3. Processing Model

```mermaid
flowchart TD
    A["TCP inbound ByteBuf"] --> B["ByteToMessageDecoder cumulation"]
    B --> C{"readableBytes >= frameLength?"}
    C -->|No| D["Hold incomplete bytes<br/>return, wait for next chunk"]
    D --> B
    C -->|Yes| E["Slice exact frameLength bytes"]
    E --> F["Emit one frame ByteBuf"]
    F --> G{"Enough for another frame?"}
    G -->|Yes| E
    G -->|No| H["Keep remainder if any"]
```

Cumulation and repeated decode invocation are why you should use Netty's built-in decoder instead of manually concatenating chunks in business handlers.

## 4. FixedLengthFrameDecoder in Netty

### 4.1. API and Key Behavior

`FixedLengthFrameDecoder` resides in package:

```java
io.netty.handler.codec.FixedLengthFrameDecoder
```

Basic usage:

```java
import io.netty.handler.codec.FixedLengthFrameDecoder;

int frameLength = 16;
ch.pipeline().addLast(new FixedLengthFrameDecoder(frameLength));
```

Points to remember:

- `frameLength` is the number of **bytes** per frame.
- The value must be a positive integer; 0 or negative values are invalid.
- The decoder is an inbound decoder inheriting `ByteToMessageDecoder` cumulation.
- When insufficient bytes are present, it emits no complete frame.
- Once sufficient bytes arrive, it emits a frame of exact size.
- It does not parse magic, version, type, checksum, or business payloads.
- It does not produce outbound fixed-length records; encoding requires a separate encoder.

### 4.2. Minimal Example

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.FixedLengthFrameDecoder;

public final class FixedFrameInitializer
        extends ChannelInitializer<SocketChannel> {

    private static final int FRAME_BYTES = 16;

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(
            new FixedLengthFrameDecoder(FRAME_BYTES)
        );
    }
}
```

Downstream of this decoder, the next handler receives `ByteBuf`s each having `readableBytes()` equal to 16 (assuming frame size is configured as 16). The decoder only slices frames; contents remain raw bytes.

### 4.3. Do Not Confuse Frame Decoder With Message Parser

The pipeline can continue as:

```text
HEAD
  FixedLengthFrameDecoder(16)  ByteBuf stream → ByteBuf[16]
  FixedRecordDecoder           ByteBuf[16] → FixedRecord
  BusinessHandler              process FixedRecord
TAIL
```

`FixedLengthFrameDecoder` handles only **frame boundaries**. `FixedRecordDecoder` decodes protocol fields; `BusinessHandler` runs business logic. Separating these three responsibilities clarifies unit testing and error handling.

## 5. Building a 16-Byte Record Protocol

### 5.1. Defining the Wire Format

Let's use a fixed-record example:

| Offset | Field | Wire Type | Value / Size |
| ---: | --- | --- | --- |
| 0 | Magic | unsigned 16-bit, big-endian | `0xCAFE` |
| 2 | Version | unsigned 8-bit | `1` |
| 3 | Type | unsigned 8-bit | Per protocol |
| 4 | Request ID | signed 32-bit big-endian in example | 4 bytes |
| 8 | Payload | byte array | Exactly 8 bytes |
| | **Total** | | **16 bytes** |

`FixedLengthFrameDecoder(16)` guarantees the frame has 16 bytes before the parser reads it. The business decoder must still validate magic/version/type and all payload rules.

### 5.2. Immutable Domain Object

```java
public final class FixedRecord {
    public static final int PAYLOAD_BYTES = 8;

    private final int type;
    private final int requestId;
    private final byte[] payload;

    public FixedRecord(int type, int requestId, byte[] payload) {
        if (type < 0 || type > 255) {
            throw new IllegalArgumentException("type must fit in one byte");
        }
        if (payload == null || payload.length != PAYLOAD_BYTES) {
            throw new IllegalArgumentException("payload must be exactly 8 bytes");
        }
        this.type = type;
        this.requestId = requestId;
        this.payload = payload.clone();
    }

    public int type() {
        return type;
    }

    public int requestId() {
        return requestId;
    }

    public byte[] payload() {
        return payload.clone();
    }
}
```

Cloning in the constructor and getter prevents callers from mutating the payload after object construction. For large payloads, weigh copy cost; in this example 8 bytes is tiny and immutable state simplifies ownership.

### 5.3. Decoding One Frame Into FixedRecord

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.MessageToMessageDecoder;
import java.util.List;

public final class FixedRecordDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    private static final int FRAME_BYTES = 16;
    private static final int MAGIC = 0xCAFE;
    private static final int VERSION = 1;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf frame,
            List<Object> out) {

        if (frame.readableBytes() != FRAME_BYTES) {
            throw new CorruptedFrameException(
                "Expected 16 bytes, got " + frame.readableBytes());
        }

        int magic = frame.readUnsignedShort();
        int version = frame.readUnsignedByte();
        int type = frame.readUnsignedByte();
        int requestId = frame.readInt();

        if (magic != MAGIC) {
            throw new CorruptedFrameException("Invalid magic");
        }
        if (version != VERSION) {
            throw new CorruptedFrameException(
                "Unsupported version: " + version);
        }

        byte[] payload = new byte[FixedRecord.PAYLOAD_BYTES];
        frame.readBytes(payload);

        out.add(new FixedRecord(type, requestId, payload));
    }
}
```

`MessageToMessageDecoder` auto-releases the accepted input by default after decoding. Here the parser copies 8 payload bytes into `FixedRecord`'s `byte[]`, so the domain object holds no reference to the input frame. If a domain object holds a `ByteBuf` or a view directly, you must design explicit ownership; never let the object point to an auto-released input.

### 5.4. Encoder Producing Exactly 16 Bytes

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToByteEncoder;

public final class FixedRecordEncoder
        extends MessageToByteEncoder<FixedRecord> {

    private static final int MAGIC = 0xCAFE;
    private static final int VERSION = 1;

    @Override
    protected void encode(
            ChannelHandlerContext ctx,
            FixedRecord record,
            ByteBuf out) {

        byte[] payload = record.payload();
        if (payload.length != FixedRecord.PAYLOAD_BYTES) {
            throw new IllegalArgumentException("Invalid payload size");
        }

        out.writeShort(MAGIC);
        out.writeByte(VERSION);
        out.writeByte(record.type());
        out.writeInt(record.requestId());
        out.writeBytes(payload);

        if (out.readableBytes() != 16) {
            throw new IllegalStateException("Encoder did not write 16 bytes");
        }
    }
}
```

`MessageToByteEncoder` allocates the output buffer and manages it per the encoder contract. The application never releases `out` manually inside this method. If encoding fails, the exception propagates through the pipeline; define a policy for write failures and connection handling.

### 5.5. Assembling a Bidirectional Pipeline

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.FixedLengthFrameDecoder;

public final class FixedRecordInitializer
        extends ChannelInitializer<SocketChannel> {

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(new FixedLengthFrameDecoder(16));
        ch.pipeline().addLast(new FixedRecordDecoder());
        ch.pipeline().addLast(new FixedRecordEncoder());

        ch.pipeline().addLast(
            new SimpleChannelInboundHandler<FixedRecord>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, FixedRecord record) {
                    // Business logic receives decoded object.
                    // Responses must be created as valid FixedRecords.
                }
            }
        );
    }
}
```

Inbound flows HEAD to TAIL: frame decoder → record decoder → business handler. Outbound from the business handler flows backward toward HEAD: record encoder serializes `FixedRecord` and then transport writes bytes. The two preceding inbound decoders are not encoders; they do not frame outbound messages.

Never call `channel.writeAndFlush()` or `ctx.writeAndFlush()` with an object type lacking a matching encoder on the outbound path. When using `ctx.writeAndFlush`, the encoder must sit **closer to HEAD than the context initiating the write** in order to be traversed.

## 6. Padding and Fixed-Byte Text Fields

### 6.1. When Payload Is Shorter Than the Field

A fixed-size protocol might reserve 32 bytes for a device name. If the name is shorter, the sender writes UTF-8 bytes and pads with `0x00`:

```text
Example 8-byte field:
"AB" UTF-8 = 41 42
padding    = 00 00 00 00 00 00
wire field = 41 42 00 00 00 00 00 00
```

You must specify the exact padding byte, truncation/overflow rules, charset, whether zero bytes are allowed in content, and how received data is validated.

### 6.2. Encoding UTF-8 by Byte Length

```java
import io.netty.buffer.ByteBuf;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

static void writeFixedUtf8(ByteBuf out, String value, int fieldBytes) {
    byte[] encoded = value.getBytes(StandardCharsets.UTF_8);
    if (encoded.length > fieldBytes) {
        throw new IllegalArgumentException("UTF-8 value is too long");
    }

    out.writeBytes(encoded);
    for (int i = encoded.length; i < fieldBytes; i++) {
        out.writeByte(0);
    }
}
```

Do not truncate a `String` using `substring(0, fieldBytes)` to fit a field: that counts UTF-16 code units, risking splitting a surrogate pair or producing UTF-8 bytes exceeding the limit after encoding.

### 6.3. Decoding a Zero-Padded Field

```java
import io.netty.buffer.ByteBuf;
import java.nio.charset.StandardCharsets;

static String readFixedUtf8(ByteBuf frame, int fieldBytes) {
    byte[] raw = new byte[fieldBytes];
    frame.readBytes(raw);

    int contentLength = raw.length;
    while (contentLength > 0 && raw[contentLength - 1] == 0) {
        contentLength--;
    }

    // If the protocol specifies zero-padding, a 0 byte before the padding
    // region should be treated as invalid data.
    for (int i = 0; i < contentLength; i++) {
        if (raw[i] == 0) {
            throw new IllegalArgumentException("Embedded NUL is not allowed");
        }
    }

    return new String(raw, 0, contentLength, StandardCharsets.UTF_8);
}
```

This example is for a protocol that **forbids NUL in content** and uses trailing zero-padding. If the protocol uses space padding or a separate length byte, write the matching decoder; never blindly call `trim()` if trailing whitespace is meaningful.

### 6.4. Fixed-Size Does Not Mean Every Record Must Be Padded

If payloads vary in size, forcing every message up to the maximum size wastes bandwidth and memory. You can use a fixed header containing a payload length with `LengthFieldBasedFrameDecoder`, or delimiter framing for text protocols. Base framing choices on protocol requirements, not merely whichever decoder looks simplest to write.

## 7. Placing FixedLengthFrameDecoder in a TLS Pipeline

### 7.1. Inbound and Outbound Ordering

With TCP+TLS, TLS decrypts ciphertext into a plaintext byte stream before the application decoder frames it. Overview pipeline:

```text
HEAD
  SslHandler                      TLS decrypt/encrypt
  FixedLengthFrameDecoder(16)     plaintext stream → 16-byte frame
  FixedRecordDecoder              frame → FixedRecord
  FixedRecordEncoder              FixedRecord → 16-byte bytes
  BusinessHandler
TAIL
```

Inbound moves HEAD → TAIL: `SslHandler` decrypts, then `FixedLengthFrameDecoder` splits frames. Outbound from `BusinessHandler` moves backward toward HEAD: the encoder builds record bytes, then `SslHandler` encrypts before writing to the socket.

If you place the frame decoder before `SslHandler` on inbound, it will inspect ciphertext instead of protocol plaintext; framing will break because TLS record boundaries do not correspond to application frame boundaries.

### 7.2. TLS Handshake Is Not Application Readiness

`SslHandler.handshakeFuture()` reports the TLS handshake outcome. An active Channel does not imply the TLS handshake has completed. If the application may only send business records once TLS is ready, gate requests on handshake completion and handle handshake failures/timeouts. Fixed-length framing does not replace certificate validation, hostname verification, or peer authentication.

## 8. UDP: Datagram Boundaries Differ From Fixed-Length TCP Streams

UDP preserves individual datagram boundaries. Each `DatagramPacket` is a distinct packet; no cumulating decoder is needed to reassemble a datagram from stream reads like TCP.

You can use a handler verifying that each packet has the exact expected size:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.DatagramPacket;

public final class FixedDatagramHandler
        extends SimpleChannelInboundHandler<DatagramPacket> {

    private static final int PACKET_BYTES = 16;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, DatagramPacket packet) {
        int size = packet.content().readableBytes();
        if (size != PACKET_BYTES) {
            // Drop malformed packet and record a bounded metric.
            return;
        }

        // Parse packet.content() inside callback.
        // DatagramPacket wrapper will be auto-released after callback.
    }
}
```

Do not use `FixedLengthFrameDecoder` as though UDP were a TCP stream. If a UDP protocol has application-level fragmentation/reassembly, that is a separate mechanism with packet IDs, fragment indices, timeouts, and memory limits. UDP also does not guarantee delivery, ordering, or deduplication.

## 9. Limits and Security of Fixed-Size Framing

### 9.1. Fixed Size Is a Good Bound, Yet Must Be Chosen Sensibly

A fixed frame size makes every record's size predictable and simplifies parsing. However, choosing 1 MiB for all frames when most messages need only 100 bytes wastes bandwidth and buffer capacity.

When selecting frame size, evaluate:

- The largest payload actually required.
- Concurrent connections and in-flight frames.
- Padding/bandwidth overhead.
- TLS overhead and batch sizes.
- Outbound queue/backpressure.
- Time required to receive a full frame from slow clients.

A rough estimate for pending payloads is `connectionCount × average bytes held per connection`. This is not an exact RSS formula because allocators have capacity/fragmentation overhead and many connections may not hold a full frame at once, yet it illustrates the impact of large frame sizes.

### 9.2. Slow Senders and Incomplete Frames

A peer can connect, send 1 byte of a 16 KiB frame, and stop. The decoder must hold received bytes until the frame completes or the Channel closes. Across many peers, incomplete cumulations consume memory and connection slots.

Use:

- Read/idle timeouts and a deadline to finish receiving a frame.
- Connection limits and in-flight request caps.
- A frame size only as large as needed.
- Metrics for incomplete frames and wait durations.
- Admission control and close policies for slow/malicious peers.

`FixedLengthFrameDecoder` does not enforce an application-level deadline for an incomplete frame. Pair it with timeout handlers or appropriate lifecycle management.

### 9.3. Fixed Decoders Do Not Validate Content

The decoder slices every N bytes regardless of content validity. A 16-byte frame with an invalid magic number is still emitted as a 16-byte frame; the business decoder must validate magic, version, flags, type, reserved bytes, and checksums if specified by the protocol.

If the stream shifts by one byte due to a sender/receiver format mismatch or a buggy upstream parser, the fixed-length decoder keeps slicing N-byte groups and can remain **permanently desynchronized**. TCP does not insert or drop bytes by itself; errors normally stem from framing/configuration/protocol mismatches or invalid input data.

Protocols needing recovery can include magic markers, checksums, sequence numbers, and custom resynchronization policies. Never expect `FixedLengthFrameDecoder` to rediscover alignment after a corrupted frame.

### 9.4. Incomplete Frame When Channel Closes

If a peer closes the connection before sending a full frame, the decoder lacks enough bytes to emit a complete frame. The application must define a policy: record a metric, treat as an aborted request, tear down the session, or raise a protocol error depending on requirements.

Never assume the decoder will pad and emit a final frame; nor should partial bytes be processed as a complete record. If the protocol requires explicit error reporting on mid-frame close, add lifecycle/error handling and integration tests for mid-frame disconnects.

## 10. ByteBuf Ownership and Reference Counting

### 10.1. Frame Output Is a ByteBuf per the Decoder Contract

`FixedLengthFrameDecoder` emits `ByteBuf` frames down the pipeline. In standard Netty 4.1.x implementations, frames are produced from cumulation via a retained slice of exact length `frameLength`; hence the output holds a valid reference independent of the reference the decoder uses to manage cumulation. Downstream must manage ownership properly. With a handler:

```java
public final class FixedFrameConsumer
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf frame) {
        int type = frame.getUnsignedByte(0);
        // Parse quickly inside callback.
        // SimpleChannelInboundHandler auto-releases frame by default.
    }
}
```

No manual release is needed in the callback above. If saving the frame for a worker, copy or retain for the required lifetime.

Conceptual lifecycle:

```mermaid
sequenceDiagram
    participant D as FixedLengthFrameDecoder
    participant B as Cumulation ByteBuf
    participant H as Downstream handler
    D->>B: readRetainedSlice(frameLength)
    Note over B: Extra reference for output frame
    D->>H: Emit frame ByteBuf
    H->>H: Read in callback
    H->>H: autoRelease frame after callback
    Note over B: Cumulation reference managed separately
```

### 10.2. Forwarding a Frame to Another Handler

If `SimpleChannelInboundHandler<ByteBuf>` accepts a frame and wants to forward the same object:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf frame) {
    ctx.fireChannelRead(frame.retain());
}
```

The new reference is handed to the next handler; the original inbound reference is auto-released when the callback exits. If using `ChannelInboundHandlerAdapter` and passing ownership straight through via `ctx.fireChannelRead(frame)`, do not release that same reference after forwarding.

### 10.3. Echoing a Frame

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf frame) {
    // Outbound encoder (if needed) must sit closer to HEAD.
    ctx.writeAndFlush(frame.retain());
}
```

If the protocol requires echoing the exact 16 bytes back, the outbound path must preserve exact size and pass through TLS if enabled. If an encoder creates a new record from a domain object, allocate a new output buffer; never reuse the same input buffer after auto-release without retaining.

## 11. Testing FixedLengthFrameDecoder With EmbeddedChannel

`EmbeddedChannel` lets you feed multiple inbound chunks into the pipeline in memory and read frames at the end. Tests must release every `ByteBuf` pulled out because the test becomes the consumer owning those frames.

### 11.1. Test 1 — One Frame Split Across Two Chunks

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.FixedLengthFrameDecoder;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class FixedLengthFrameDecoderTest {

    @Test
    void emitsFrameOnlyAfterAllBytesArrive() {
        EmbeddedChannel ch =
            new EmbeddedChannel(new FixedLengthFrameDecoder(8));

        try {
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {1, 2, 3}));
            assertNull(ch.readInbound()); // Only 3/8 bytes so far.

            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {4, 5, 6, 7, 8}));

            ByteBuf frame = ch.readInbound();
            assertNotNull(frame);
            try {
                assertEquals(8, frame.readableBytes());
                assertEquals(1, frame.getUnsignedByte(0));
                assertEquals(8, frame.getUnsignedByte(7));
            } finally {
                frame.release();
            }

            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

This test proves the decoder emits nothing when only 3 bytes arrive; after the second chunk completes 8 bytes, the frame is emitted.

### 11.2. Test 2 — Two Frames in One Inbound Chunk

```java
@Test
void emitsMultipleFramesFromOneChunk() {
    EmbeddedChannel ch =
        new EmbeddedChannel(new FixedLengthFrameDecoder(4));

    try {
        ch.writeInbound(Unpooled.wrappedBuffer(new byte[] {
            1, 2, 3, 4,
            5, 6, 7, 8
        }));

        ByteBuf first = ch.readInbound();
        ByteBuf second = ch.readInbound();
        try {
            assertNotNull(first);
            assertNotNull(second);
            assertEquals(4, first.readableBytes());
            assertEquals(4, second.readableBytes());
            assertEquals(1, first.getUnsignedByte(0));
            assertEquals(5, second.getUnsignedByte(0));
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

This is a second test method in the same class above. It verifies frame boundaries are determined by the decoder, independent of inbound write counts.

### 11.3. Test 3 — Frame Spanning Chunks With Remainder Starting Next Frame

```java
@Test
void preservesRemainderForNextFrame() {
    EmbeddedChannel ch =
        new EmbeddedChannel(new FixedLengthFrameDecoder(4));

    try {
        ch.writeInbound(Unpooled.wrappedBuffer(new byte[] {
            10, 11, 12, 13, 20, 21
        }));

        ByteBuf first = ch.readInbound();
        assertNotNull(first);
        try {
            assertEquals(10, first.getUnsignedByte(0));
            assertEquals(4, first.readableBytes());
        } finally {
            first.release();
        }

        assertNull(ch.readInbound()); // First two bytes of second frame missing.

        ch.writeInbound(Unpooled.wrappedBuffer(new byte[] {22, 23}));
        ByteBuf second = ch.readInbound();
        assertNotNull(second);
        try {
            assertEquals(20, second.getUnsignedByte(0));
            assertEquals(23, second.getUnsignedByte(3));
        } finally {
            second.release();
        }
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

This test demonstrates that a single chunk can hold a complete frame plus part of the next frame. The remainder is not lost when the decoder emits the first frame.

### 11.4. Test 4 — Invalid Frame Length Configuration

```java
import io.netty.handler.codec.FixedLengthFrameDecoder;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FixedLengthConfigurationTest {
    @Test
    void frameLengthMustBePositive() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new FixedLengthFrameDecoder(0)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new FixedLengthFrameDecoder(-1)
        );
    }
}
```

A frame length of 0 makes no progress boundary; negative values are also invalid. This test validates decoder configuration rather than protocol semantic validation.

### 11.5. Test 5 — Business Decoder Detects Invalid Magic

Using `FixedRecordDecoder` from section 5, build a 16-byte frame whose magic differs from `0xCAFE`. Use `EmbeddedChannel(new FixedRecordDecoder())`, send the frame, run pending tasks, and verify the pipeline reports an error per the exception handler/Netty version contract in use. If catching exceptions directly in tests, verify exact `EmbeddedChannel` exception propagation in your Netty version; in production, `exceptionCaught` should enforce close and metrics policies.

### 11.6. Test 6 — Channel Closes Mid-Frame

Send 5 bytes into an 8-byte decoder and close the Channel. No complete frame is emitted. Verify cumulation/buffers are cleaned up by the decoder's lifecycle and that the application records an incomplete request if required by the protocol. This is a good test to catch accidentally retaining buffers outside the pipeline; do not assume `FixedLengthFrameDecoder` automatically throws a business exception on every incomplete frame at close.

### 11.7. Limitations of EmbeddedChannel Tests

`EmbeddedChannel` tests pipeline cumulation/segmentation logic. It does not fully simulate kernel TCP packetization, retransmissions, congestion control, real TLS handshakes, network latency, or slow-reader pressure. Add loopback/integration/load tests for socket- and OS-dependent behaviors.

## 12. Comparing Framing Strategies

| Strategy | Message Boundary | Pros | Cons | Common Netty Codec |
| --- | --- | --- | --- | --- |
| **Fixed length** | Every frame is exactly N bytes. | Simple parser, predictable size. | Padding/waste; inflexible; offset bugs desync stream. | `FixedLengthFrameDecoder`. |
| **Length field** | Header carries payload/frame length. | Variable payloads, bandwidth-efficient. | Must validate length and bound frames. | `LengthFieldBasedFrameDecoder` / prepender. |
| **Delimiter** | Ends with separator byte/sequence. | Fits text protocols, human-readable. | Escaping delimiters, long frames, charset issues. | `DelimiterBasedFrameDecoder`, `LineBasedFrameDecoder`. |
| **Custom state machine** | Custom protocol rules. | Supports magic, version, checksum, optional fields. | More code and tests needed. | `ByteToMessageDecoder`. |
| **UDP datagram** | One datagram is one packet. | Transport provides boundary. | Loss/reordering/duplicates; packet size limits. | `DatagramPacket` handler. |

### 12.1. When Is Fixed Length Appropriate?

- Binary records with fixed structure dictated by hardware/protocol design.
- Telemetry or messages with fixed-size schemas.
- Legacy protocols requiring constant record widths.
- Small control messages with predetermined layouts.

### 12.2. When Should You Avoid Forcing Fixed Length?

- Payloads vary widely in size.
- Text protocols without padding semantics.
- Large max messages where most payloads are tiny.
- Protocols needing forward compatibility via optional fields.
- Streaming content with unknown upfront length.

In those cases, length-field framing, delimiter framing, or custom decoders are better choices.

## 13. Common Errors and Diagnosis

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Handler receives fewer than N bytes | Handler runs before frame decoder or reads raw chunk. | Place decoder before business handler. |
| One frame processed repeatedly / mismerged | Assumed one read = one message or kept chunks wrongly. | Use standard cumulating decoder and test fragmentation. |
| Two frames merged into one | Missing frame decoder or wrong frame size. | Verify protocol size in bytes. |
| Frame cut wrong with UTF-8 | Used character count instead of byte count. | Encode with exact charset first, then measure byte length. |
| Every frame after some point is wrong | Mismatched N between sides or initial stream misalignment. | Check version/config/magic; design resync if needed. |
| Frame has exact N bytes yet data is bad | Framing decoder does not validate fields. | Add typed decoder validating magic/version/type/checksum. |
| Memory grows when client sends partial frames | Cumulation pinned by slow sender. | Timeouts, frame size, connection caps. |
| Direct memory grows when client reads slowly | Outbound pending queue and response buffers. | Watermarks, isWritable, producer throttling. |
| Echoed frame lacks header | Missing outbound encoder / LengthFieldPrepender. | Place encoder on the outbound path. |
| TLS client fails to parse frames | Frame decoder placed before TLS decryption or encoder bypasses SslHandler. | Place SslHandler near HEAD in proper order. |
| ByteBuf leak after test | Failed to release frames read from readInbound/readOutbound. | Have test consumer release references properly. |
| UDP packets wait to be merged | Wrongly applied TCP stream assumptions to datagrams. | Validate each DatagramPacket independently. |

## 14. Performance, Memory, and Backpressure

### 14.1. Frame Size Directly Affects Capacity

Fixed frames simplify message sizing, yet larger frames mean more incomplete data may be cumulated. Across many Channels, memory pressure depends on connection counts, received bytes, allocator capacity, and frames waiting for consumers.

Do not simply multiply `frameLength × connectionCount` and treat it as exact RSS: Netty's allocator uses chunk/size classes, many Channels may not hold complete frames simultaneously, and other buffers exist too. Still, this rough formula shows why 1 MiB frames across tens of thousands of connections require careful scrutiny.

### 14.2. Outbound Backpressure

If a peer reads slowly, response frames accumulate in the outbound buffer. Configure `WriteBufferWaterMark` to produce writable/non-writable signals:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
```

Watermarks **do not automatically block** an application from writing unboundedly. Business producers must inspect `channel.isWritable()` or react in `channelWritabilityChanged()`, bounding queues and deadlines. Never use `Thread.sleep()` or `Future.get()` on the EventLoop waiting for writability.

### 14.3. Metrics Worth Tracking

- Frame size distribution (if the protocol has multiple profiles).
- Incomplete frame count and frame wait durations.
- Decoder errors: invalid magic/version/type.
- Active connections and idle/slow connections.
- Pending outbound bytes and channel non-writable transitions.
- Heap/direct allocator metrics, RSS, and cgroup memory.
- In-flight requests, queue depth, timeouts, throughput, and p95/p99 latency.

`FixedLengthFrameDecoder` reduces frame-splitting complexity, yet does not replace admission control, timeouts, or resource quotas.

## 15. Practice Exercises and Self-Check Questions

### 15.1. Exercise A — 16-Byte Fixed Record

Build a 16-byte protocol with 2-byte magic, 1-byte version, 1-byte type, 4-byte request ID, and 8-byte payload. Write `FixedLengthFrameDecoder(16)`, `FixedRecordDecoder`, and `FixedRecordEncoder`. Test round-trip with `EmbeddedChannel` and verify the encoder always writes 16 bytes.

### 15.2. Exercise B — Fragmentation / Coalescing

Write a test sending one frame across 4 chunks, then a test sending 10 frames in a single chunk. Verify output counts and exact bytes of every frame. Never assume `writeInbound` count equals frame count.

### 15.3. Exercise C — UTF-8 Padding

Create a 32-byte zero-padded field. Encode accented Vietnamese text; verify byte length after UTF-8 encoding rather than using `String.length()`. Test strings exceeding 32 bytes and embedded NUL bytes; define explicit rejection policies.

### 15.4. Exercise D — TLS and Outbound

Assemble `SslHandler`, frame decoder, typed decoder, encoder, and business handler in the right directions. Use a TLS integration test to confirm handshake before sending business messages; observe plaintext frames after decryption and encrypted bytes outbound.

### 15.5. Exercise E — Slow Sender and Memory

Have a client send a 16 KiB frame very slowly. Measure incomplete frames, wait times, and memory. Add a read timeout, connection cap, and metrics. Explain why fixed-size frames can still cause resource exhaustion if many incomplete cumulations are held.

### 15.6. Self-Check Questions

1. Why does TCP not preserve boundaries between write calls?
2. Does `FixedLengthFrameDecoder(16)` count 16 in bytes or characters?
3. Across how many socket reads can a single frame be split?
4. How many frames can a single read contain?
5. What does the decoder do when readableBytes is less than frameLength?
6. Does `FixedLengthFrameDecoder` validate magic, version, or checksums?
7. Why can differing frame sizes between two sides desynchronize the entire stream?
8. For a fixed-width UTF-8 field, why must you not use `String.length()`?
9. What contract must zero-padding have so decoding does not lose data?
10. Is `FixedLengthFrameDecoder` an outbound encoder?
11. Where should an encoder sit relative to the business handler when calling `ctx.writeAndFlush()`?
12. Where should the TLS handler sit so framing operates on plaintext?
13. Does UDP need FixedLengthFrameDecoder to reassemble packets?
14. When a Channel closes mid-frame, how should the application handle the incomplete record?
15. Why can a large fixed frame size increase memory pressure across many connections?
16. Does `WriteBufferWaterMark` automatically prevent all outbound writes?
17. What must a downstream `SimpleChannelInboundHandler<ByteBuf>` do to keep a frame beyond the callback?
18. When should you choose length-field or delimiter framing instead of fixed-length?
19. What segmentation/cumulation logic can EmbeddedChannel verify, and what aspects of real TCP can it not simulate?
20. Why should slow senders and slow readers be tested alongside the frame decoder?

**Conclusion:** `FixedLengthFrameDecoder` is a clear choice when the protocol specifies every message is **exactly N bytes**. It handles TCP splitting and coalescing via cumulation and emits complete frames one by one. Still, it only establishes boundaries; typed decoders must validate content, encoders must emit exact byte counts, TLS must be ordered properly, and applications must manage ByteBuf ownership, timeouts, backpressure, and resource limits. Pick fixed-size framing when records are genuinely fixed; for variable payloads, choose a more suitable framing strategy.

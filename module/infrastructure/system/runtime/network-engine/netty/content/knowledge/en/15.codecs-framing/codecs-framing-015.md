# Testing Fragmentation, Coalescing, and Invalid Data

> **Chapter:** Codecs and Framing  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Focus:** Verifying Netty decoders and encoders against fragmented TCP reads, multiple coalesced frames in one read, and malformed or out-of-bounds inputs.

TCP provides an **ordered byte stream**, not application message boundaries. A single **write()** on the client may arrive across multiple **channelRead()** calls on the server; conversely, multiple writes may be coalesced by the OS and Netty into one read. Consequently, decoders must tolerate both **fragmentation** (one frame split across multiple reads) and **coalescing** (multiple frames in a single read).

A codec tested only with "clean" inputs sent in one write has not been thoroughly tested. Real-world decoders must also handle incomplete headers, invalid lengths, oversized frames, corrupted payloads, mismatched checksums, frames truncated on connection close, and consecutive frames. Mishandling these can desynchronize the byte stream, trigger huge allocations, hold cumulation forever, or break **ByteBuf** ownership.

This lesson belongs to the **RUNTIME_NETWORK_ENGINE_NETTY** module: building asynchronous network clients/servers with EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; managing ByteBuf/reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding blocking the EventLoop.

**Learning Objectives:**

1. Explain why **write()** boundaries are not TCP frame boundaries.
2. Use **EmbeddedChannel** to simulate fragmentation, multiple frames in one read, and edge cases.
3. Design decoders that consume bytes only once a complete frame is present, never reading past **readableBytes()**.
4. Distinguish **CorruptedFrameException**, **TooLongFrameException**, payload errors, and mid-frame disconnects.
5. Verify frame limits, checksums, versions, magic numbers, length fields, and Channel recovery/closure behavior.
6. Ensure ByteBufs are released or transferred with exact ownership in both success and failure tests.

## 1. TCP Is a Byte Stream: Why Must We Frame?

Suppose a client sends two messages:

~~~text
write #1: [HEADER A][PAYLOAD A]
write #2: [HEADER B][PAYLOAD B]
~~~

The server does not necessarily receive two matching callbacks. Valid fragmentation/coalescing patterns include:

~~~text
Case 1 — one frame split:
read #1: [HEADER A][PAY]
read #2: [LOAD A]

Case 2 — two frames coalesced:
read #1: [HEADER A][PAYLOAD A][HEADER B][PAYLOAD B]

Case 3 — split at arbitrary boundaries:
read #1: [HEAD]
read #2: [ER A][PAYLOAD A][HEADER B]
read #3: [PAYLOAD B]
~~~

There is **no guarantee** that one **channelRead** matches one **write** from the peer. This is inherent to TCP streams, not a Netty or NIC bug.

### How Does UDP Differ From TCP?

UDP preserves datagram boundaries: sending one datagram corresponds to receiving one datagram unit (if delivered). However, UDP can lose, duplicate, or reorder datagrams, and datagram sizes are bounded by network/IP limits. A **DatagramPacket** never needs to merge across datagrams to recover TCP-like frame boundaries, yet its payload still requires validating protocol length, version, and layout.

**In this lesson, primary framing tests use TCP/ByteBuf.** For UDP, write separate tests for individual DatagramPackets and payload policies rather than blindly applying TCP cumulation models.

## 2. Decoders Must Hold Incomplete Data and Emit All Complete Frames

Netty provides **ByteToMessageDecoder** as the foundation for many decoders. It manages the cumulation buffer and invokes **decode(ctx, in, out)** whenever data is available. A well-behaved decoder follows two rules:

- If the header or payload is incomplete, **return without consuming bytes of the unfinished frame**.
- Once a full frame is available, consume its exact bytes, add the message to **out**, and continue if another frame remains in cumulation.

~~~mermaid
flowchart TD
    A["New ByteBuf from socket"] --> B["Cumulate with remaining bytes"]
    B --> C{"Header complete?"}
    C -- "No" --> W["Keep bytes and wait for next read"]
    C -- "Yes" --> D["Validate magic/version/length"]
    D --> E{"Payload + trailer complete?"}
    E -- "No" --> W
    E -- "Yes" --> F["Create frame and consume exact bytes"]
    F --> G{"Bytes left in cumulation?"}
    G -- "Yes" --> C
    G -- "No" --> H["Wait for next read"]
    D --> X["Invalid data: reject/close per policy"]
~~~

### Length-Prefix Frame Example

A simple protocol layout:

~~~text
+---------------------+--------------------------+
| Length (4 bytes)    | Payload (N bytes)        |
+---------------------+--------------------------+
~~~

Suppose the length field stores **total bytes of the whole frame, including the 4-byte header**. When using **LengthFieldBasedFrameDecoder**, configuration must match that exact definition. If length counted only payload, **lengthAdjustment** and **maxFrameLength** would change accordingly.

~~~java
int maxPayload = 64 * 1024;
int headerBytes = 4;

pipeline.addLast("frame", new LengthFieldBasedFrameDecoder(
    maxPayload + headerBytes, // max frame including header
    0,                        // length field starts at offset 0
    4,                        // length field is 4 bytes
    -4,                       // length includes header; subtract 4 plus field end
    4                         // strip header before emitting payload
));
~~~

Netty computes frame length from the length field value, **lengthAdjustment**, and the end offset of the length field. Misconfiguring a single parameter can make the decoder wait too long, slice off payload bytes, or emit bytes belonging to the next frame.

### Common Framing Decoders

| Decoder | Format | Testing Focus |
| --- | --- | --- |
| **FixedLengthFrameDecoder** | Every frame has the same length | Fragmentation and back-to-back frames |
| **LineBasedFrameDecoder** | Lines ending in CR/LF | Split mid-line, overlong lines, split delimiter |
| **DelimiterBasedFrameDecoder** | Frames ending with custom delimiter | Multiple delimiters, split delimiter, max length |
| **LengthFieldBasedFrameDecoder** | Header holds frame/payload length | Fragmented header, invalid length, boundaries, oversize |
| **Custom ByteToMessageDecoder** | Custom protocol | Partial header/body, malformed fields, checksum, trailing bytes |

**Never write a custom decoder just to reimplement a standard built-in decoder.** Use built-in decoders when framing fits; custom decoders are needed when protocols enforce custom magic numbers, versions, checksums, compression, or complex field validation.

## 3. What Must a Test Suite Cover?

A solid test suite divides into these groups:

| Group | Input | Expectation |
| --- | --- | --- |
| Fragmentation | Header split across multiple reads | No early frame emission, no error |
| Fragmentation | Payload split in the middle | Cumulation holds prefix, emits once complete |
| Coalescing | Two or more adjacent frames | Emits each frame properly, never merges wrongly |
| Boundary | Frame at exact maximum size | Accepted |
| Boundary | Frame one byte over limit | Rejected |
| Header invalid | Bad magic/version/length | Corrupted/validation failure |
| Payload invalid | Bad checksum, encoding, or field | Rejected per protocol |
| Truncated | Channel closes with missing header/body | Never silently treated as valid frame |
| Trailing bytes | Valid frame followed by garbage bytes | Valid frame emitted, garbage handled per protocol |
| Empty payload | Frame with length 0 if allowed by protocol | Handled explicitly |
| Burst | Many frames inside one large ByteBuf | No dropped frames, no leaks |
| Ownership | Decoder emits retained ByteBuf, test pulls message | Released exact right number of times |

### Never Test Only One Example per Group

A 100-byte frame can be split into 100 single-byte reads, or split at critical boundaries:

- The final byte of the length field.
- The last byte of the header and first byte of the payload.
- The last byte of the payload and the checksum/trailer.
- The boundary between frame A and frame B.
- One ByteBuf holding complete frame A plus half of frame B.

These boundaries uncover **readerIndex** bugs, length math bugs, and "frame complete" condition errors far better than arbitrary midpoint splits.

## 4. Designing a Sample Protocol With Header and Checksum

To test malformed data clearly, this lab uses an example protocol:

~~~text
+--------+---------+----------------+-------------+----------+
| Magic  | Version | Payload length | Payload     | Checksum |
| 2 bytes| 1 byte  | 2 bytes        | N bytes     | 1 byte   |
+--------+---------+----------------+-------------+----------+
~~~

Conventions:

- **Magic**: **0xCAFE**, identifying the expected protocol.
- **Version**: currently accepts only **1**.
- **Payload length**: payload byte count, unsigned 16-bit big-endian.
- **Payload**: maximum **4,096 bytes**.
- **Checksum**: 8-bit XOR of all payload bytes, solely to illustrate random corruption detection.

Total frame size:

\[
\text{frameBytes} = 2 + 1 + 2 + \text{payloadLength} + 1
= 6 + \text{payloadLength}
\]

**XOR is not a strong checksum or security mechanism.** It does not prevent intentional tampering and can miss multi-bit errors. Production protocols should use a proper CRC for transmission errors or a MAC/signature when integrity against adversaries is needed, while validating and bounding length before allocating payloads.

### Malformed Cases

| Field | Deviation | Reason for Rejection |
| --- | --- | --- |
| Magic | Not **0xCAFE** | Not the expected protocol |
| Version | Not **1** | Unsupported version |
| Length | Greater than 4,096 | Risk of allocation/CPU/memory abuse |
| Payload | Checksum mismatch | Corrupted data or protocol mismatch |
| Frame | Channel closes with missing bytes | Mid-stream truncated frame |
| Sequence | Invalid field/flag (if extended) | Violates protocol state machine |

## 5. Custom Decoder: Emit Frames Only Once All Data Arrives

The sample protocol has a 5-byte header and a 1-byte trailing checksum. The decoder must:

1. Wait for **5 header bytes** before reading magic, version, and length.
2. Validate the header before buffering/allocating large payloads.
3. Reject lengths exceeding **MAX_PAYLOAD**.
4. Compute total frame length, including header + payload + checksum.
5. If the full frame is missing, return **without advancing readerIndex**.
6. Once complete, slice payload via **readRetainedSlice** to hand an owned frame ByteBuf downstream.
7. Verify checksum; on mismatch, release the just-retained payload before throwing.
8. When the Channel closes, reject leftover bytes if they form an incomplete frame.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.TooLongFrameException;

import java.util.List;

public final class ProtocolFrameDecoder extends ByteToMessageDecoder {
    static final int MAGIC = 0xCAFE;
    static final int VERSION = 1;
    static final int HEADER_BYTES = 5;
    static final int TRAILER_BYTES = 1;
    static final int MAX_PAYLOAD = 4096;

    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf in, List<Object> out) {
        // Do not read header until 5 bytes are available.
        if (in.readableBytes() < HEADER_BYTES) {
            return;
        }

        int start = in.readerIndex();
        int magic = in.getUnsignedShort(start);
        int version = in.getUnsignedByte(start + 2);
        int length = in.getUnsignedShort(start + 3);

        if (magic != MAGIC) {
            throw new CorruptedFrameException("Invalid magic");
        }
        if (version != VERSION) {
            throw new CorruptedFrameException(
                "Unsupported protocol version: " + version);
        }
        if (length > MAX_PAYLOAD) {
            throw new TooLongFrameException(
                "Payload length " + length + " exceeds " + MAX_PAYLOAD);
        }

        int totalFrameLength = HEADER_BYTES + length + TRAILER_BYTES;
        if (in.readableBytes() < totalFrameLength) {
            return; // Keep readerIndex unchanged, wait for next read.
        }

        in.skipBytes(HEADER_BYTES);
        ByteBuf payload = in.readRetainedSlice(length);
        int expectedChecksum = in.readUnsignedByte();

        int actualChecksum = 0;
        for (int i = payload.readerIndex();
             i < payload.writerIndex(); i++) {
            actualChecksum ^= payload.getUnsignedByte(i);
        }

        if (actualChecksum != expectedChecksum) {
            payload.release(); // Do not transfer ownership since frame is rejected.
            throw new CorruptedFrameException("Checksum mismatch");
        }

        out.add(payload); // Downstream takes ownership of retained frame.
    }

    @Override
    protected void decodeLast(ChannelHandlerContext ctx,
                              ByteBuf in, List<Object> out) throws Exception {
        // On Channel close, flush out all remaining complete frames.
        while (in.isReadable()) {
            int oldReaderIndex = in.readerIndex();
            decode(ctx, in, out);

            if (in.readerIndex() == oldReaderIndex) {
                throw new CorruptedFrameException(
                    "Connection closed with an incomplete frame");
            }
        }
    }
}
~~~

### Why Must decode Not Skip the Header Before Payload Arrives?

A common bug:

~~~java
// WRONG: consumed header even though payload is missing.
int length = in.readUnsignedShort();
if (in.readableBytes() < length) {
    return;
}
~~~

When the next read arrives, the decoder starts mid-payload and mistakes payload bytes for a new header. The stream loses alignment and subsequent frames get misparsed.

The sample decoder above uses **getUnsigned...** to peek the header without shifting indices. Only once the full frame is present do **skipBytes/readRetainedSlice/readUnsignedByte** consume the exact bytes.

### About decodeLast

By default, **ByteToMessageDecoder** runs decode logic when the Channel becomes inactive, yet protocols needing truncated-frame detection should explicitly define behavior in **decodeLast**. The loop here drains multiple complete frames sitting in cumulation; if bytes remain without decode progressing, that trailing incomplete frame is rejected.

If a protocol allows closing with an optional trailer or ignores padding, adjust the decodeLast policy per spec. Never treat arbitrary leftover bytes as valid automatically.

### Notes on Checksums and ByteBuf Ownership

- **readRetainedSlice(length)** creates a view that stays valid even when cumulation is released by the decoder.
- If the checksum fails, the decoder already created a retained payload without adding it to `out`, so it must call **payload.release()** before throwing.
- If the checksum matches, **out.add(payload)** transfers ownership downstream; the decoder must not release payload again.
- Downstream releases upon consuming, or forwards per contract.
- Never call **in.release()** inside decode; cumulation is managed by ByteToMessageDecoder.

## 6. Building a Frame Helper for Tests

The helper below creates a frame matching the sample layout. It allocates a new ByteBuf, writes header, payload, and XOR checksum. In tests, each returned buffer is handed to EmbeddedChannel via **writeInbound** or released if never handed off.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

static ByteBuf encodeFrame(byte[] payload) {
    if (payload.length > ProtocolFrameDecoder.MAX_PAYLOAD) {
        throw new IllegalArgumentException("Payload too large");
    }

    int checksum = 0;
    for (byte value : payload) {
        checksum ^= value & 0xff;
    }

    ByteBuf frame = Unpooled.buffer(
        ProtocolFrameDecoder.HEADER_BYTES
            + payload.length + ProtocolFrameDecoder.TRAILER_BYTES);

    frame.writeShort(ProtocolFrameDecoder.MAGIC);
    frame.writeByte(ProtocolFrameDecoder.VERSION);
    frame.writeShort(payload.length);
    frame.writeBytes(payload);
    frame.writeByte(checksum);
    return frame;
}
~~~

This is a test/demo helper; production encoders should define explicitly whether **caller or pipeline owns output ByteBufs**, and cap total concurrently generated output.

## 7. Testing Fragmentation: Splitting Header and Payload Across Reads

**EmbeddedChannel.writeInbound(...)** pushes data into the pipeline as inbound traffic. When the decoder has not emitted a frame, the inbound queue is empty and the call normally returns **false**. Once the final fragment completes the frame, the decoder emits the ByteBuf to the inbound queue.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolFragmentationTest {
    @Test
    void headerAndPayloadCanArriveInThreeFragments() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameDecoder());

        ByteBuf encoded = encodeFrame(
            "HELLO".getBytes(StandardCharsets.UTF_8));
        byte[] bytes = new byte[encoded.readableBytes()];
        encoded.getBytes(encoded.readerIndex(), bytes);
        encoded.release();

        try {
            // Fragment 1: only 2 magic bytes arrived.
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(Arrays.copyOfRange(bytes, 0, 2))));

            // Fragment 2: header complete, payload/checksum incomplete.
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(Arrays.copyOfRange(bytes, 2, 7))));

            // Fragment 3: remaining payload + checksum.
            assertTrue(channel.writeInbound(
                Unpooled.wrappedBuffer(Arrays.copyOfRange(bytes, 7, bytes.length))));

            ByteBuf payload = channel.readInbound();
            assertNotNull(payload);
            try {
                assertEquals("HELLO",
                    payload.toString(StandardCharsets.UTF_8));
            } finally {
                payload.release();
            }
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

The test splits the frame at deliberate boundaries: inside magic, right after header, and inside payload. If the decoder reads the header prematurely or shifts readerIndex before payload completes, this test exposes the bug.

**Note:** Each buffer passed to **writeInbound** is handed over to the pipeline; do not release those fragments again in the test. Output ByteBufs pulled with **readInbound()** become the test's responsibility and must be released after assertions.

## 8. Testing Coalescing: Multiple Frames in One ByteBuf

The decoder must not stop after emitting the first frame while cumulation still holds another complete frame. ByteToMessageDecoder keeps calling decode until no complete frames remain or the decoder makes no progress.

~~~java
class ProtocolCoalescingTest {
    @Test
    void twoFramesInOneInboundBufferProduceTwoMessages() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameDecoder());

        ByteBuf first = encodeFrame(
            "ONE".getBytes(StandardCharsets.UTF_8));
        ByteBuf second = encodeFrame(
            "TWO".getBytes(StandardCharsets.UTF_8));
        ByteBuf combined = Unpooled.buffer(
            first.readableBytes() + second.readableBytes());

        try {
            combined.writeBytes(first);
            combined.writeBytes(second);

            first.release();
            second.release();

            assertTrue(channel.writeInbound(combined));

            ByteBuf decodedOne = channel.readInbound();
            ByteBuf decodedTwo = channel.readInbound();
            assertNotNull(decodedOne);
            assertNotNull(decodedTwo);
            try {
                assertEquals("ONE",
                    decodedOne.toString(StandardCharsets.UTF_8));
                assertEquals("TWO",
                    decodedTwo.toString(StandardCharsets.UTF_8));
            } finally {
                decodedOne.release();
                decodedTwo.release();
            }
            assertNull(channel.readInbound());
        } finally {
            // In case buffer wasn't transferred due to test failure before writeInbound.
            // After writeInbound succeeds, pipeline owns combined.
            channel.finishAndReleaseAll();
        }
    }
}
~~~

In this test, **first** and **second** are written into `combined`; after copying bytes, both source buffers are released. **combined** is handed to the channel at `writeInbound`. To also guard against assertion failures prior to handoff, track a **transferred** boolean and release `combined` in `finally` only if false; that prevents leaks if an assertion throws before `writeInbound`.

## 9. Testing Boundaries, Malformed Headers, and Checksums

A decoder must do more than handle valid data. It must reject bad fields **before** allocating or holding huge payloads. For the sample protocol:

- A payload of exactly **4,096 bytes** must be accepted.
- A payload of **4,097 bytes** must be rejected as soon as the header completes, without waiting for the payload.
- Magic other than **0xCAFE** must be rejected.
- Unsupported versions must be rejected.
- Checksum mismatches must release the retained payload before throwing.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DecoderException;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolInvalidDataTest {

    private static void assertRejected(ByteBuf malformed) {
        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameDecoder());
        try {
            assertThrows(DecoderException.class,
                () -> channel.writeInbound(malformed));
        } finally {
            // Decoder/channel cleans up cumulation after error.
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void acceptsPayloadAtExactMaximum() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameDecoder());
        byte[] payload = new byte[ProtocolFrameDecoder.MAX_PAYLOAD];
        Arrays.fill(payload, (byte) 'A');

        try {
            assertTrue(channel.writeInbound(encodeFrame(payload)));
            ByteBuf decoded = channel.readInbound();
            assertNotNull(decoded);
            try {
                assertEquals(ProtocolFrameDecoder.MAX_PAYLOAD,
                    decoded.readableBytes());
            } finally {
                decoded.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void rejectsPayloadOneByteAboveMaximumFromHeaderAlone() {
        ByteBuf header = Unpooled.buffer(ProtocolFrameDecoder.HEADER_BYTES);
        header.writeShort(ProtocolFrameDecoder.MAGIC);
        header.writeByte(ProtocolFrameDecoder.VERSION);
        header.writeShort(ProtocolFrameDecoder.MAX_PAYLOAD + 1);

        // No payload sent: decoder already has enough info to reject.
        assertRejected(header);
    }

    @Test
    void rejectsWrongMagic() {
        ByteBuf malformed = encodeFrame(
            "DATA".getBytes(StandardCharsets.UTF_8));
        malformed.setShort(malformed.readerIndex(), 0x1234);
        assertRejected(malformed);
    }

    @Test
    void rejectsUnsupportedVersion() {
        ByteBuf malformed = encodeFrame(
            "DATA".getBytes(StandardCharsets.UTF_8));
        malformed.setByte(malformed.readerIndex() + 2, 99);
        assertRejected(malformed);
    }

    @Test
    void rejectsChecksumMismatch() {
        ByteBuf malformed = encodeFrame(
            "DATA".getBytes(StandardCharsets.UTF_8));
        int checksumIndex = malformed.writerIndex() - 1;
        malformed.setByte(checksumIndex,
            malformed.getUnsignedByte(checksumIndex) ^ 0xff);
        assertRejected(malformed);
    }
}
~~~

These tests assume helper **encodeFrame(...)** from section 6 is in the same test fixture or moved to a test utility class. In a real codebase, place the helper in a package-private utility class to avoid duplicating encoding logic across tests.

**Why does the oversize test send only the header?** The decoder sees the out-of-bounds length as soon as the header completes. If it waited for 4,097 payload bytes before rejecting, attackers could hold many connections open forcing the server to cumulate unneeded data.

## 10. Testing Truncated Frames on Channel Close

An incomplete fragment is not immediately invalid: the rest may still be in transit. It becomes a **truncated frame** when the Channel closes while the protocol demands a complete frame.

The sample decoder overrides **decodeLast** to detect leftover bytes failing to form a valid frame:

~~~java
@Test
void closingChannelWithIncompleteFrameIsReported() {
    // Required imports: EmbeddedChannel, DecoderException, Test,
    // ByteBuf, Unpooled, StandardCharsets, and Arrays.
    EmbeddedChannel channel =
        new EmbeddedChannel(new ProtocolFrameDecoder());

    ByteBuf complete = encodeFrame(
        "HELLO".getBytes(StandardCharsets.UTF_8));
    byte[] bytes = new byte[complete.readableBytes()];
    complete.getBytes(complete.readerIndex(), bytes);
    complete.release();

    // Send header + partial payload omitting checksum and last byte.
    int partialLength = bytes.length - 2;
    assertFalse(channel.writeInbound(
        Unpooled.wrappedBuffer(Arrays.copyOfRange(
            bytes, 0, partialLength))));

    try {
        assertThrows(DecoderException.class, channel::finish);
    } finally {
        // finish closed Channel; release any remaining inbound/outbound.
        channel.finishAndReleaseAll();
    }
}
~~~

Depending on EmbeddedChannel/exception propagation in your Netty version, exceptions may be stored and thrown when tests check Channel status. If a test harness catches exceptions in a dedicated **exception handler**, assert that the handler recorded **CorruptedFrameException** rather than expecting an exception directly out of close.

### Alternative Policy: Silently Dropping Incomplete Tails

Not every protocol needs to raise an application error when a socket closes mid-frame; some systems treat it as a normal disconnect and drop incomplete frames. Still, that choice must be deliberate:
- Never emit the partial frame as a valid message.
- Cumulation must still be released.
- Record metrics on truncated input if it signals abuse or client bugs.
- Retain no Channel state after closure.

For strict protocols, rejecting partial frames is appropriate. Where frequent disconnects are normal, another policy works as long as cleanup is thorough.

## 11. Testing Multiple Frames and Cross-Boundary Fragments

Beyond testing "two frames in one read", also test **one complete frame + one partial frame**. The decoder must emit the first frame, retain the start of the second frame, and finish it once the remaining bytes arrive.

~~~java
@Test
void emitsCompleteFrameAndKeepsNextPartialFrame() {
    // Required imports: ByteBuf, Unpooled, EmbeddedChannel, Test,
    // StandardCharsets, and Arrays.
    EmbeddedChannel channel =
        new EmbeddedChannel(new ProtocolFrameDecoder());

    ByteBuf first = encodeFrame(
        "ONE".getBytes(StandardCharsets.UTF_8));
    ByteBuf secondEncoded = encodeFrame(
        "SECOND".getBytes(StandardCharsets.UTF_8));
    byte[] secondBytes = new byte[secondEncoded.readableBytes()];
    secondEncoded.getBytes(secondEncoded.readerIndex(), secondBytes);
    secondEncoded.release();
    ByteBuf combined = Unpooled.buffer(first.readableBytes() + 7);

    try {
        combined.writeBytes(first);
        combined.writeBytes(secondBytes, 0, 7); // Header + 2 payload bytes.

        first.release();

        assertTrue(channel.writeInbound(combined));

        ByteBuf decodedFirst = channel.readInbound();
        assertNotNull(decodedFirst);
        try {
            assertEquals("ONE",
                decodedFirst.toString(StandardCharsets.UTF_8));
        } finally {
            decodedFirst.release();
        }

        assertNull(channel.readInbound());

        // Rest of second frame arrives later.
        ByteBuf rest = Unpooled.wrappedBuffer(
            Arrays.copyOfRange(secondBytes, 7, secondBytes.length));
        assertTrue(channel.writeInbound(rest));

        ByteBuf decodedSecond = channel.readInbound();
        assertNotNull(decodedSecond);
        try {
            assertEquals("SECOND",
                decodedSecond.toString(StandardCharsets.UTF_8));
        } finally {
            decodedSecond.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

The test stores the encoded **byte[]** of the second frame so it can split at an exact boundary. The first read holds one complete frame plus the first seven bytes of the next frame; the decoder emits the first frame while retaining the second. The next read supplies the rest and the decoder emits the second message properly.

## 12. Testing Built-In LengthFieldBasedFrameDecoder

The custom decoder above gives full control over the sample protocol, yet when a protocol uses only a length prefix, prefer **LengthFieldBasedFrameDecoder**. The tests below verify three crucial behaviors:

- Header and payload can arrive split across multiple inbound writes.
- One inbound write can contain multiple frames.
- Lengths smaller than header or above max are rejected.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DecoderException;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class LengthFieldDecoderTest {
    private static EmbeddedChannel newChannel() {
        // length field holds total frame, including its own 4 length bytes.
        return new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                64, 0, 4, -4, 4, true));
    }

    private static ByteBuf frame(String payload) {
        byte[] bytes = payload.getBytes(StandardCharsets.UTF_8);
        ByteBuf result = Unpooled.buffer(4 + bytes.length);
        result.writeInt(4 + bytes.length);
        result.writeBytes(bytes);
        return result;
    }

    @Test
    void acceptsFragmentedLengthAndPayload() {
        EmbeddedChannel channel = newChannel();
        try {
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 0})));
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 8, 'A'})));
            assertTrue(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {'B', 'C', 'D'})));

            ByteBuf payload = channel.readInbound();
            assertNotNull(payload);
            try {
                assertEquals("ABCD",
                    payload.toString(StandardCharsets.UTF_8));
            } finally {
                payload.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void decodesSeveralFramesFromOneRead() {
        EmbeddedChannel channel = newChannel();
        ByteBuf one = frame("A");
        ByteBuf two = frame("BC");
        ByteBuf all = Unpooled.buffer(one.readableBytes() + two.readableBytes());

        try {
            all.writeBytes(one);
            all.writeBytes(two);
            one.release();
            two.release();

            assertTrue(channel.writeInbound(all));
            ByteBuf first = channel.readInbound();
            ByteBuf second = channel.readInbound();
            assertNotNull(first);
            assertNotNull(second);
            try {
                assertEquals("A",
                    first.toString(StandardCharsets.UTF_8));
                assertEquals("BC",
                    second.toString(StandardCharsets.UTF_8));
            } finally {
                first.release();
                second.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void rejectsLengthSmallerThanLengthFieldEnd() {
        EmbeddedChannel channel = newChannel();
        ByteBuf malformed = Unpooled.buffer(4).writeInt(3);
        try {
            assertThrows(DecoderException.class,
                () -> channel.writeInbound(malformed));
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void rejectsFrameAboveMaximum() {
        EmbeddedChannel channel = newChannel();
        ByteBuf headerOnly = Unpooled.buffer(4).writeInt(65);
        try {
            assertThrows(DecoderException.class,
                () -> channel.writeInbound(headerOnly));
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

In this configuration:
- **maxFrameLength = 64** includes the 4 length bytes.
- **lengthFieldOffset = 0**, **lengthFieldLength = 4**.
- Length field includes the header, so **lengthAdjustment = -4**.
- **initialBytesToStrip = 4** strips the header before emitting payload.
- **failFast = true** tells the decoder to report oversize immediately upon seeing length exceed limit.

If the protocol records length as **payload bytes only**, configuration typically uses **maxFrameLength = maxPayload + 4**, **lengthAdjustment = 0**, and still strips 4 header bytes. Always verify the protocol's length-field definition before picking parameters.

### failFast in LengthFieldBasedFrameDecoder

When a frame exceeds **maxFrameLength**:
- **failFast = true**: raises `TooLongFrameException` early when the limit violation is detected.
- **failFast = false**: the decoder discards the rest of the overlong frame first, raising the error once discarding finishes.

Discard mode helps when the protocol permits continuing to the next frame after an oversized frame. Yet for untrusted inputs, keep in mind a client could declare a huge frame and drip bytes slowly to pin the Channel in discard state. Timeouts, rate limits, and connection-closure policies remain essential.

## 13. Testing Every Split Point of a Frame

A highly effective deterministic test runs **every possible split point** of the same frame. For a 30-byte frame, the test tries all 29 ways to split it into two fragments:

~~~java
@Test
void everyTwoFragmentSplitProducesTheSamePayload() {
    // Requires importing ByteBufUtil and Arrays.
    byte[] payload = "fragment-boundaries".getBytes(StandardCharsets.UTF_8);
    ByteBuf encoded = encodeFrame(payload);
    byte[] wire = new byte[encoded.readableBytes()];
    encoded.getBytes(encoded.readerIndex(), wire);
    encoded.release();

    for (int split = 1; split < wire.length; split++) {
        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameDecoder());
        try {
            boolean firstProduced = channel.writeInbound(
                Unpooled.wrappedBuffer(
                    Arrays.copyOfRange(wire, 0, split)));
            assertFalse(firstProduced, "split=" + split);

            boolean secondProduced = channel.writeInbound(
                Unpooled.wrappedBuffer(
                    Arrays.copyOfRange(wire, split, wire.length)));
            assertTrue(secondProduced, "split=" + split);

            ByteBuf decoded = channel.readInbound();
            assertNotNull(decoded);
            try {
                assertArrayEquals(payload,
                    ByteBufUtil.getBytes(decoded));
            } finally {
                decoded.release();
            }
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This snippet requires importing **io.netty.buffer.ByteBufUtil** and **java.util.Arrays**. It tests every two-piece split boundary, including cuts right inside each field. Add tests splitting into 3–5 fragments or one byte at a time to exercise decoders with more complex arrival schedules.

**Do not assert one-to-one on each channelRead callback.** A single `writeInbound` may emit zero outputs or multiple outputs. What matters are the **final messages**, ordering, and emitted data.

## 14. Testing LineBasedFrameDecoder and Fragmented Delimiters

Line protocols still need framing tests. A newline can land in a different fragment from the text; an unterminated line can exceed max length.

~~~java
@Test
void lineDelimiterCanBeSplitAcrossReads() {
    EmbeddedChannel channel = new EmbeddedChannel(
        new LineBasedFrameDecoder(16, true, true),
        new StringDecoder(StandardCharsets.UTF_8)
    );

    try {
        assertFalse(channel.writeInbound(
            Unpooled.copiedBuffer("HELLO\r", StandardCharsets.UTF_8)));
        assertTrue(channel.writeInbound(
            Unpooled.copiedBuffer("\n", StandardCharsets.UTF_8)));

        String line = channel.readInbound();
        assertEquals("HELLO", line);
        assertNull(channel.readInbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

With **LineBasedFrameDecoder(16, true, true)**:
- Frame limit is 16 bytes as measured by the decoder.
- **stripDelimiter = true** strips CR/LF from emitted messages.
- **failFast = true** fails as soon as a line exceeds the limit instead of waiting for the delimiter.

With UTF-8, byte limits and Unicode character counts differ. One character can take multiple bytes; frame limits must be understood in **wire bytes** to protect memory and framing.

Testing an overlong line:

~~~java
@Test
void rejectsLineLongerThanConfiguredMaximum() {
    EmbeddedChannel channel = new EmbeddedChannel(
        new LineBasedFrameDecoder(4, true, true));

    try {
        assertThrows(DecoderException.class, () ->
            channel.writeInbound(
                Unpooled.copiedBuffer("ABCDE", StandardCharsets.US_ASCII)));
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Once the decoder detects an overlong frame and enters discard state, subsequent tests must verify the application's policy: closing the Channel vs. waiting for the delimiter to continue. Never assume the decoder chooses your session policy automatically.

## 15. Testing Encoders and Protocol Round-Trips

Decoder tests do not prove encoders produce valid wire formats. Test both directions:
- **Encoder** generates valid header/length/checksum.
- **Decoder** parses encoder output back cleanly.
- Encoder does not mutate inputs beyond contract.
- Output ByteBufs are released per ownership.
- Multiple consecutively encoded messages form a valid byte stream.

For the sample protocol, helper **encodeFrame(...)** from section 6 acts as a simple encoder. Round-trip tests can build a frame via the helper, feed it through the decoder, and compare against the original payload:

~~~java
@Test
void encodedFrameCanBeDecodedBackToOriginalPayload() {
    // Requires importing ByteBufUtil.
    byte[] original = "round-trip".getBytes(StandardCharsets.UTF_8);
    EmbeddedChannel channel =
        new EmbeddedChannel(new ProtocolFrameDecoder());

    try {
        assertTrue(channel.writeInbound(encodeFrame(original)));
        ByteBuf decoded = channel.readInbound();
        assertNotNull(decoded);
        try {
            assertArrayEquals(original, ByteBufUtil.getBytes(decoded));
        } finally {
            decoded.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

This tests a round-trip of **helper encoder + decoder**. Once the application has real **MessageToByteEncoder** or **MessageToMessageEncoder** classes, install those actual encoders into **EmbeddedChannel** to verify real wire bytes rather than only simulated helpers.

### Testing Outbound Encoders

With **EmbeddedChannel(new MyEncoder())**, call **writeOutbound(message)** and pull from **readOutbound()**. If the encoder emits a ByteBuf, the test must release every ByteBuf retrieved. If the encoder rejects a message type, verify the expected exception or passthrough forwarding contract.

**Never check only that writeOutbound returns true.** Verify byte-by-byte: magic, version, length, payload, checksum, frame order, and zero trailing bytes.

## 16. On Invalid Data: Close Connection, Discard, or Resynchronize?

Upon detecting a malformed frame, the application must choose a consistent policy:

| Error | Common Policy | Reason |
| --- | --- | --- |
| Bad magic at stream start | Close Channel | Cannot reliably locate next frame |
| Unsupported version | Return protocol error if framing is trustworthy, then close or negotiate version | Avoid parsing with incompatible schema |
| Negative length / smaller than header | Close Channel | No valid frame length |
| Length exceeds max | Fail-fast and close, or bounded discard | Protect memory/CPU |
| Checksum mismatch | Usually close or reject frame per protocol | Payload untrusted |
| Payload parse error while frame length remains trustworthy | May reject message and continue to next frame | Next frame boundary remains known |
| Frame truncated at EOF | Record truncated input and end session | No remaining bytes to finish frame |
| Invalid data mid-stream | Resynchronize only if protocol has markers/escaping and safe scan algorithm | Naive magic scanning can falsely sync on payload bytes |

### Why Not Arbitrarily Scan for the Next Magic?

If valid payloads can contain bytes **0xCAFE**, a decoder scanning remaining data for magic can mistake payload bytes for a new frame. Resynchronization is only safe when the protocol defines unambiguous markers, escaping, checksum/length checks, and strong candidate-validation rules. For many TCP protocols, the cleanest choice on corrupted headers is **closing the Channel**.

### exceptionCaught Needs an Explicit Policy

~~~java
@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    if (cause instanceof CorruptedFrameException
            || cause instanceof TooLongFrameException) {
        // Invalid protocol data: terminate session.
        ctx.close();
        return;
    }

    // Other errors must be logged/classified per application policy.
    ctx.close();
}
~~~

This is an example handler; **TooLongFrameException** and **CorruptedFrameException** are both subtypes of **DecoderException**. They represent distinct error categories and can be classified separately before applying a shared policy. Avoid logging raw untrusted payloads; log error type, lengths, Channel ID, and safe correlation metadata.

## 17. Testing Random Fragmentation and Fuzz Data

Testing every two-fragment split is great, yet decoders can also see hundreds of multi-chunk split shapes. You can write a deterministic test with a fixed seed to split the same frame into varying chunk sizes:

~~~java
@Test
void randomChunkBoundariesStillDecodeTheSameFrame() {
    byte[] payload = new byte[512];
    new Random(12345L).nextBytes(payload);

    ByteBuf encoded = encodeFrame(payload);
    byte[] wire = new byte[encoded.readableBytes()];
    encoded.getBytes(encoded.readerIndex(), wire);
    encoded.release();

    EmbeddedChannel channel =
        new EmbeddedChannel(new ProtocolFrameDecoder());
    Random random = new Random(9876L);
    int offset = 0;

    try {
        while (offset < wire.length) {
            int chunkLength = Math.min(
                1 + random.nextInt(11), wire.length - offset);
            byte[] chunk = Arrays.copyOfRange(
                wire, offset, offset + chunkLength);

            channel.writeInbound(Unpooled.wrappedBuffer(chunk));
            offset += chunkLength;
        }

        ByteBuf decoded = channel.readInbound();
        assertNotNull(decoded);
        try {
            assertArrayEquals(payload, ByteBufUtil.getBytes(decoded));
        } finally {
            decoded.release();
        }
        assertNull(channel.readInbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Requires importing **java.util.Random**, **java.util.Arrays**, **io.netty.buffer.ByteBufUtil**, and the EmbeddedChannel/JUnit types already used. A fixed seed keeps failures reproducible. You can expand with multiple seeds in property-based tests, printing the failing seed and chunk boundaries so failures can be reproduced exactly.

### Fuzzing Malformed Inputs

Fuzz tests should not require all random inputs to throw one specific exception. The main goal is guaranteeing the decoder:

- Never throws unexpected errors like **IndexOutOfBoundsException** from reading past buffer bounds.
- Never hangs in a non-advancing decode loop.
- Never emits messages exceeding size limits.
- Never leaks emitted retained frames or rejected frames.
- Terminates deterministically when the Channel closes with incomplete data.

~~~java
@Test
void randomWireBytesNeverProduceOversizedMessages() {
    Random random = new Random(42L);

    for (int run = 0; run < 500; run++) {
        byte[] bytes = new byte[random.nextInt(128)];
        random.nextBytes(bytes);

        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameDecoder());
        try {
            try {
                channel.writeInbound(Unpooled.wrappedBuffer(bytes));
            } catch (DecoderException malformed) {
                // Random bytes rarely carry valid magic/headers.
            }

            Object message;
            while ((message = channel.readInbound()) != null) {
                ByteBuf frame = (ByteBuf) message;
                try {
                    assertTrue(frame.readableBytes()
                        <= ProtocolFrameDecoder.MAX_PAYLOAD);
                } finally {
                    frame.release();
                }
            }
        } finally {
            try {
                channel.finishAndReleaseAll();
            } catch (DecoderException truncated) {
                // Incomplete frame at EOF is malformed per decoder policy.
            }
        }
    }
}
~~~

This is a basic fuzz smoke test, not a complete fuzzing harness. When extending it, separate expected protocol exceptions from programming bugs; **never catch Throwable and ignore everything**, as that hides decoder bugs. Add a corpus of valid headers, boundary lengths, bad checksums, and nested/coalesced frames matching the protocol.

## 18. Each Channel Needs Its Own Decoder State

**ByteToMessageDecoder must not be marked @Sharable** and must not share one instance across multiple Channels. It manages cumulation and read state for an individual byte stream; sharing one decoder instance between two Channels can mix client data or race on internal state.

~~~java
// CORRECT: create a new decoder per Channel.
bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel channel) {
        channel.pipeline()
            .addLast("frame", new ProtocolFrameDecoder());
    }
});
~~~

Never do this:

~~~java
// WRONG: sharing one ByteToMessageDecoder across multiple Channels.
ProtocolFrameDecoder shared = new ProtocolFrameDecoder();

bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel channel) {
        channel.pipeline().addLast("frame", shared);
    }
});
~~~

Netty's **ChannelInitializer** is designed to initialize pipelines per Channel; instantiate stateful decoders inside **initChannel**. A handler can only be shared if designed to honor **@Sharable**, holding no per-Channel state and remaining thread-safe. Never slap `@Sharable` onto a cumulating decoder.

## 19. Testing at Real Socket Level and Realistic Load

**EmbeddedChannel** lets you control exact fragment boundaries, which is invaluable for unit tests. However, it does not test:
- NIO/epoll/kqueue transports and EventLoop read dispatch.
- Socket receive buffers, kernel coalescing, and packet retransmissions.
- TLS handshakes, encrypted records, and certificate errors.
- Slow-reading clients, write buffer watermarks, and outbound pressure.
- Shutdown mid-I/O or native ByteBuf allocations.

Integration tests should open real TCP servers/clients and send:
1. Header and payload across separate write/flush calls.
2. Multiple consecutive frames before reading responses.
3. Valid headers whose bodies never complete.
4. Oversized frames and invalid magic/versions.
5. Connections closed mid-header or mid-payload.
6. Multiple clients sending bursts while the server processes slowly.

**You cannot force the OS to fire exactly one channelRead callback per write/flush call.** TCP stacks may coalesce writes or fragment them depending on network state. Therefore, test exact splits with EmbeddedChannel; integration tests confirm the protocol works end-to-end over real sockets without asserting callback counts equal write counts.

### Testing Slow-Reading Clients

Create a client that stops reading responses or throttles its read rate. The server must prove:
- **Channel.isWritable()** transitions per watermarks as outbound buffers fill.
- The application pauses or throttles response producers.
- Custom queues are bounded, never holding unbounded outbound ByteBufs.
- Write Futures are monitored and timeouts/closures release pending state.
- When the client resumes reading or disconnects, resources are reclaimed per ownership.

## 20. Charset, Compression, and Payload Validation

A frame decoder only recovers message boundaries. It does not prove internal contents are valid.

### Invalid UTF-8

**StringDecoder(StandardCharsets.UTF_8)** is convenient for text protocols, yet default charset decoders can substitute malformed byte sequences with replacement characters instead of rejecting them per application policy. If the protocol mandates strict UTF-8, use **CharsetDecoder** with **CodingErrorAction.REPORT** and test sequences such as:
- Lone continuation bytes.
- Multi-byte sequences truncated at the end of a frame.
- Overlong or invalid UTF-8 sequences.
- Valid characters split across TCP reads yet intact within one frame.

Charset boundaries must apply **after framing**: never decode individual TCP fragments independently into Strings, because a multi-byte UTF-8 character can split across two reads.

### Compression Bombs

If payloads are compressed, limiting **compressed frame length** is insufficient. Decompression can produce far larger data. Cap:
- Output bytes after decompression.
- Expansion ratio if required by protocol.
- Time/CPU spent per message.
- Concurrent decompression tasks.
- Total bytes retained in worker/outbound queues.

### Validate Before Building Huge Object Graphs

Once a frame completes:
1. Validate magic/version/length/checksum.
2. Validate field counts, nesting depth, and total string/binary sizes.
3. Only then parse JSON/Protobuf/complex formats.
4. Never let a wire-valid payload build an object graph huge enough to exhaust the heap.

## 21. Codec and Framing Review Checklist

Before deploying a codec to production pipelines, check:

1. Does the frame spec clearly state byte order, whether length includes/excludes headers, delimiters, and checksums?
2. Does the decoder wait for a full header before reading fields?
3. When payload is incomplete, does the decoder keep `readerIndex` unchanged and emit no partial frame?
4. When multiple frames sit in cumulation, does the decoder emit all of them in order?
5. Are exact-max frames accepted and over-max frames rejected at the exact right moment?
6. Are negative lengths, lengths smaller than header, overflows, and invalid values rejected before allocating?
7. Does mid-frame Channel closure have an explicit truncated-frame policy?
8. Does the decoder handle invalid magic/version/checksum/payload and close/discard/resync per spec?
9. Do emitted ByteBufs have clear ownership, with retained buffers released properly and no double releases?
10. Does every Channel get its own decoder instance without sharing stateful `ByteToMessageDecoder`s?
11. Are there tests for fragmentation, coalescing, every split point, exact boundaries, malformed data, and random inputs?
12. Are there real-socket integration tests for slow peers, TLS, and shutdown mid-I/O?
13. Are memory/CPU limits in place for compression, string parsing, and object graphs?
14. Are logs/metrics sufficient for debugging without logging sensitive payloads or blocking the EventLoop?

## 22. References

- [Netty 4.1 — ByteToMessageDecoder](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html): cumulation, decode, decodeLast, and decoder lifecycle.
- [Netty 4.1 — LengthFieldBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html): length field configuration, max frame length, failFast, and discard.
- [Netty 4.1 — LineBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html): CR/LF framing and line limits.
- [Netty 4.1 — DelimiterBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/DelimiterBasedFrameDecoder.html): delimiter framing.
- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html): testing inbound/outbound pipelines in memory.
- [Netty — Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html): ownership, retain/release, and derived ByteBufs.
- [Netty 4.1 — CorruptedFrameException](https://netty.io/4.1/api/io/netty/handler/codec/CorruptedFrameException.html) and [TooLongFrameException](https://netty.io/4.1/api/io/netty/handler/codec/TooLongFrameException.html): framing error classification.

Examples are based on Netty **4.1.x** APIs. When applying them, verify exact dependency versions and your active protocol contract. The sample tests focus on framing and ownership; technical content QA, load testing, and security reviews remain separate steps.

**Takeaway:** TCP is a **byte stream** that does not preserve application message boundaries. Decoders must preserve bytes when headers/bodies are incomplete, emit all complete frames in order, validate lengths prior to allocation, and cleanly handle oversized, malformed, or truncated frames. **EmbeddedChannel** gives exact control over fragmentation/coalescing and every split boundary; real-socket integration tests verify end-to-end behavior without assuming write counts equal channelRead counts. Every emitted ByteBuf needs explicit ownership: release when consuming, transfer when forwarding, and release retained buffers on error paths. A codec is trustworthy only when it works across **every valid byte boundary**, rejects bad data safely, and never leaks memory under load.

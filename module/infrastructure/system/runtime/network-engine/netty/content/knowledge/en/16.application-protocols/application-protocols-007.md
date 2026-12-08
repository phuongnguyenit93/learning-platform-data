# Checksums, Detecting Corrupted Data, and Their Role Limits

A network protocol needs to know whether received data still matches what was sent. A **checksum** provides a check value computed from a message's bytes; the receiver recomputes it and compares values to detect many forms of accidental corruption. With Netty, an application can verify checksums right inside the codec before delivering payloads to business handlers. However, checksums have clear limits: **they do not repair corrupted data, authenticate sender identity, encrypt content, or stop an active attacker from modifying data and recomputing the checksum**.

This lesson belongs to the **Application Protocols** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module. The module focuses on building asynchronous network clients and servers with Netty, understanding `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports; practicing `ByteBuf` management, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding EventLoop blocking. This lesson focuses on **checksums, detecting corrupted data, and the limits of a checksum's role** in application protocol design.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain which accidental byte modifications checksums detect and what they do not guarantee.
2. Distinguish simple additive checksums, CRCs, cryptographic hashes, MAC/HMACs, and authenticated encryption.
3. Design a wire format with a checksum specifying covered bytes, algorithm, byte order, and version.
4. Integrate CRC32C into Netty encoders/decoders, validating frames before forwarding payloads to business handlers.
5. Distinguish bad checksums from oversized frames, truncated frames, and business errors.
6. Handle checksum mismatches with an explicit policy: increment metrics, drop the message, or close the Channel—never silently process corrupted data.
7. Test valid frames, bit flips, corrupted checksums, fragmented data, and coalesced frames with `EmbeddedChannel`.
8. Understand the relationship between application checksums, TCP/UDP checksums, and TLS.
9. Avoid treating checksums as authentication or security mechanisms they were never designed to provide.

**Prerequisites:** Core Java, `ByteBuf`, `ByteToMessageDecoder`, `MessageToByteEncoder`, TCP framing, and `ChannelPipeline`. Examples use Netty 4.x; Java `CRC32C` requires JDK 9 or later.

## 2. What problem does a checksum solve?

A checksum is a short value computed from data. The sender computes it and attaches it to the message. The receiver extracts bytes over the exact specified range, recomputes it, and compares against the received value.

~~~text
Sender:
  payload bytes
       |
       v
  checksum algorithm
       |
       +------> checksum field
       |
  frame = [header][payload][checksum]

Receiver:
  receive frame
       |
       v
  recompute checksum over same byte range
       |
       v
  compare expected and calculated
       |
       +---- equal ----> proceed with processing
       |
       +---- different -> invalid data
~~~

Checksums are useful when data can be accidentally corrupted in memory, files, hardware, transit, or across system hops. For example:

- A disk data block is altered by hardware faults.
- A packet or record suffers a transmission error.
- A message passes through a buggy queue, gateway, or proxy.
- A payload is split into fragments and reassembled improperly.
- A downloaded file needs verification against a checksum published over a trusted channel.

**A checksum does not identify which byte is wrong and cannot restore the original bytes.** It only indicates that the recomputed check value mismatches, with detection probability depending on the algorithm and error pattern.

## 3. How do checksums, CRCs, hashes, and MACs differ?

These terms are often loosely grouped under "checksum," yet their roles differ fundamentally.

| Mechanism | Secret key? | Primary purpose | Protects against active tampering? |
| --- | --- | --- | --- |
| Additive checksum | No | Detect simple single-byte errors | No |
| CRC-16/CRC-32/CRC32C | No | Detect bit/burst errors per polynomial properties | No |
| Cryptographic hash (SHA-256) | No | Content fingerprint, data comparison | No if attacker replaces both data and hash |
| MAC/HMAC | Shared key | Integrity and authenticity of key holder | Yes, when key and algorithm are protected |
| AEAD (e.g., AES-GCM, ChaCha20-Poly1305) | Key | Encryption and authentication of ciphertext/AAD | Yes, per algorithm's security properties |
| TLS | Key management and security protocol | Channel protection, configured peer auth, record integrity | Yes, when config/certificates/keys are properly verified |

**CRC is not a cryptographic hash.** CRCs are optimized to detect specific classes of transmission errors quickly. An attacker who knows the bytes can recompute the CRC after altering the payload. SHA-256 also fails to authenticate the sender if an attacker can replace both payload and hash. Message authentication requires a keyed MAC/HMAC or authenticated encryption.

### 3.1. Simple additive checksum example

A basic 8-bit checksum sums all bytes and keeps the low 8 bits:

~~~java
static int additiveChecksum8(byte[] data) {
    int sum = 0;
    for (byte value : data) {
        sum = (sum + (value & 0xFF)) & 0xFF;
    }
    return sum;
}
~~~

This is cheap but weak. Swapping two bytes leaves the sum identical, and multiple byte errors can cancel each other out. It should not be relied upon as strong protection for public protocols.

### 3.2. CRCs detect structured errors

CRC (Cyclic Redundancy Check) treats a bit sequence as a binary polynomial and computes the remainder under a chosen polynomial. Error-detection capability depends on the polynomial, message length, and CRC definition:

- CRC-16 uses a 16-bit checksum with a specific polynomial.
- CRC-32 uses the standard CRC-32 polynomial.
- CRC32C uses the Castagnoli polynomial, yielding different detection properties than CRC-32 even though both are 32 bits wide.

**CRC32 and CRC32C are not interchangeable.** Both sides must agree on the exact variant, initialization/finalization, byte coverage, and checksum field byte order.

## 4. Define the wire format before writing the codec

In this lesson, we choose an illustrative protocol:

~~~text
+----------------------+-----------------------+----------------------+
| payloadLength (4 B)  | payload (N bytes)     | CRC32C (4 B)         |
| unsigned, big-endian | raw bytes              | unsigned, big-endian|
+----------------------+-----------------------+----------------------+

N = 0..65536
CRC32C computed over: 4-byte payloadLength + N-byte payload
CRC field itself is excluded from CRC computation
Total frame = 4 + N + 4 bytes
~~~

Client and server must agree on this specification:

| Property | Example rule |
| --- | --- |
| Length field | UInt32 big-endian |
| Length semantics | Counts payload only, excluding header/checksum |
| Payload maximum | 65,536 bytes |
| Checksum algorithm | CRC32C (Castagnoli) |
| CRC coverage | Length header + entire payload |
| CRC field width | 4 bytes |
| CRC field byte order | Big-endian |
| Checksum field | Not included in its own computation |
| Invalid checksum | Reject frame, close Channel per sample policy |
| Incomplete frame | Wait for remaining bytes; EOF mid-frame counts as truncated |

Example ASCII payload `"CAT"`:

~~~text
Length:       00 00 00 03
Payload:      43 41 54
CRC32C:       [4 bytes computed by algorithm]

Wire frame:
              00 00 00 03 43 41 54 [CRC32C]
~~~

CRC is not an arbitrary number you can make up to "pass" a test. Client and server must run the exact same algorithm over **the exact same byte sequence in the exact same order**.

### 4.1. Why does the checksum include the length field?

If the checksum covered only the payload, a bit flip in the length header could mislead the receiver about frame boundaries without being caught by payload CRC. This example computes CRC over both header and payload to protect both. If a protocol includes magic, version, flags, sequence numbers, or metadata affecting parsing, decide explicitly whether they belong in checksum coverage.

Checksums do not protect fields outside their computation range. Document coverage as part of the wire specification.

## 5. CRC32C in Java

JDK 9+ includes `java.util.zip.CRC32C`, implementing CRC-32C (Castagnoli). `update(int)` feeds the low byte into the calculation; `getValue()` returns the 32-bit value as a non-negative `long`.

~~~java
import java.util.zip.CRC32C;

static long crc32c(byte[] bytes, int offset, int length) {
    CRC32C crc = new CRC32C();
    crc.update(bytes, offset, length);
    return crc.getValue();
}
~~~

On JDK 8, `java.util.zip.CRC32C` is unavailable in the standard JDK. Use a compatible library or vetted CRC32C implementation; **never silently substitute `CRC32`** because wire bytes will differ.

### 5.1. Computing CRC over a ByteBuf without advancing readerIndex

For any ByteBuf—heap, direct, or composite—you can iterate bytes using absolute indexing:

~~~java
import io.netty.buffer.ByteBuf;
import java.util.zip.CRC32C;

static long crc32c(ByteBuf buffer, int index, int length) {
    CRC32C crc = new CRC32C();

    for (int i = 0; i < length; i++) {
        crc.update(buffer.getUnsignedByte(index + i));
    }

    return crc.getValue();
}
~~~

`getUnsignedByte(index)` does not advance `readerIndex`. This method reads only within the specified index range, does not release the buffer, and creates no new ownership.

For very large buffers, you can optimize using backing arrays or NIO views when storage permits. However, never assume every ByteBuf supports zero-copy `array()` or `nioBuffer()`. Optimize only after profiling while keeping checksum semantics identical.

## 6. Netty CRC32C encoder

The encoder below accepts a `ByteBuf` payload and produces `[length][payload][CRC32C]`. CRC is computed over the header + payload just written to output.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.MessageToByteEncoder;
import java.util.zip.CRC32C;

public final class Crc32cFrameEncoder
        extends MessageToByteEncoder<ByteBuf> {

    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;
    private static final int HEADER_BYTES = Integer.BYTES;
    private static final int CHECKSUM_BYTES = Integer.BYTES;

    @Override
    protected void encode(
            ChannelHandlerContext ctx,
            ByteBuf payload,
            ByteBuf out) {

        int length = payload.readableBytes();
        if (length > MAX_PAYLOAD_BYTES) {
            throw new EncoderException(
                "Payload too large: " + length);
        }

        int frameStart = out.writerIndex();

        // Length is payload byte count, big-endian.
        out.writeInt(length);

        // Copy exact readable region of input without moving input readerIndex.
        out.writeBytes(
            payload, payload.readerIndex(), length);

        int coveredBytes = HEADER_BYTES + length;
        long checksum = crc32c(out, frameStart, coveredBytes);

        // Write low 32 bits big-endian.
        out.writeInt((int) checksum);
    }

    private static long crc32c(
            ByteBuf buffer, int index, int length) {
        CRC32C crc = new CRC32C();
        for (int i = 0; i < length; i++) {
            crc.update(buffer.getUnsignedByte(index + i));
        }
        return crc.getValue();
    }
}
~~~

`MessageToByteEncoder` manages the input message per its encoder contract; here the input payload is a `ByteBuf` handed to the encoder. Do not continue using that same input ownership after passing it outbound. The encoder constructs a new output frame, so this example **copies the payload** into output. That choice is straightforward and easy to audit; adding a checksum does not magically make an encoder zero-copy.

### 6.1. Why write CRC after writing the payload?

The CRC must observe all covered bytes. Exact order:

1. Write length field.
2. Write payload.
3. Compute CRC over length + payload.
4. Write checksum field.

Never compute CRC over the checksum field just written; if coverage includes additional fields, the spec must state the exact calculation rules.

## 7. CRC32C decoder: verify before emitting payload

The decoder reads the fixed-width length, enforces bounds, waits for header + payload + checksum, recomputes CRC, and emits the payload only if the checksum matches.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.TooLongFrameException;
import java.util.List;
import java.util.zip.CRC32C;

public final class Crc32cFrameDecoder extends ByteToMessageDecoder {

    private static final int HEADER_BYTES = Integer.BYTES;
    private static final int CHECKSUM_BYTES = Integer.BYTES;
    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        if (in.readableBytes() < HEADER_BYTES) {
            return;
        }

        int start = in.readerIndex();
        long payloadLength = in.getUnsignedInt(start);

        if (payloadLength > MAX_PAYLOAD_BYTES) {
            throw new TooLongFrameException(
                "Payload exceeds limit: " + payloadLength);
        }

        int bodyLength = (int) payloadLength;
        int coveredBytes = HEADER_BYTES + bodyLength;
        int totalFrameBytes = coveredBytes + CHECKSUM_BYTES;

        if (in.readableBytes() < totalFrameBytes) {
            return; // Frame incomplete; consume no bytes.
        }

        long calculated = crc32c(in, start, coveredBytes);
        long received = in.getUnsignedInt(start + coveredBytes);

        if (calculated != received) {
            throw new CorruptedFrameException(
                "CRC32C mismatch: calculated=0x"
                    + Long.toHexString(calculated)
                    + ", received=0x"
                    + Long.toHexString(received));
        }

        // Commit indices only after checksum passes.
        in.skipBytes(HEADER_BYTES);
        ByteBuf payload = in.readRetainedSlice(bodyLength);
        in.skipBytes(CHECKSUM_BYTES);

        out.add(payload); // Downstream receives ownership of payload.
    }

    private static long crc32c(
            ByteBuf buffer, int index, int length) {
        CRC32C crc = new CRC32C();
        for (int i = 0; i < length; i++) {
            crc.update(buffer.getUnsignedByte(index + i));
        }
        return crc.getValue();
    }
}
~~~

### 7.1. Key invariants

- `getUnsignedInt` reads length as `long`, preventing high-bit UInt32 values from turning negative.
- Length is checked against max before computing total frame size or holding payloads.
- `totalFrameBytes` cannot overflow because payload is capped at 65,536 bytes.
- When data is insufficient, the decoder returns without advancing `readerIndex`.
- When checksum mismatches, the decoder throws `CorruptedFrameException` and emits nothing to business handlers.
- When checksum matches, `readRetainedSlice` produces a payload view with downstream ownership; subsequent handlers must release or forward it per contract.
- Never release `in`, because `ByteToMessageDecoder` manages cumulation.

### 7.2. Why verify before emitting the message?

If the payload were forwarded to business logic before checking the checksum, business handlers could execute side effects on corrupted data: writing to a DB, updating state, triggering commands, or sending replies. **Checksums must be verified before crossing the application's trust boundary.** If very large payloads must stream chunk by chunk, design streaming checksums and explicit commit/transaction semantics; never commit partial data before knowing the final checksum is valid.

## 8. Handling checksum mismatches in the pipeline

A handler can classify frame errors:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.TooLongFrameException;

public final class ProtocolFailureHandler
        extends ChannelInboundHandlerAdapter {

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {

        if (cause instanceof TooLongFrameException) {
            // metric: protocol_frame_too_large
            ctx.close();
            return;
        }

        if (cause instanceof CorruptedFrameException) {
            // metric: protocol_frame_corrupted
            // Never log payload or auth credentials.
            ctx.close();
            return;
        }

        ctx.close();
    }
}
~~~

This is a clean policy for a TCP server receiving untrusted client input. Dropping a message and continuing is possible only if the protocol has independent frame boundaries, a bad checksum does not break synchronization, and the spec permits it. For standard TCP protocols, closing the Channel after a checksum mismatch prevents parsing a potentially desynchronized stream.

**Never echo the entire corrupted payload back in an error response.** That amplifies bandwidth, memory, and logging overhead. Metrics, generic error codes, or closing the connection are usually sufficient.

### 8.1. Distinguishing error types

| Scenario | Error category | Handling |
| --- | --- | --- |
| Payload/length CRC differs from recomputed value | Checksum mismatch | Corrupted frame, reject/close |
| Length exceeds max | Oversized frame | `TooLongFrameException` |
| Missing header/payload/checksum bytes | Incomplete frame | Wait for more bytes |
| Connection closes mid-frame | Truncated frame | EOF policy, cleanup |
| Valid checksum but bad business field | Business validation | Business error response if protocol allows |
| Valid checksum but spoofed sender | Undetected by CRC | Requires MAC/TLS authentication |

## 9. CRC is not an authentication or security mechanism

This is the most critical limitation in this lesson.

### 9.1. Attackers can recompute CRCs

Suppose a frame carries:

~~~text
[length][amount = 100][CRC32C]
~~~

An active attacker changes `amount` from `100` to `9000` and recomputes CRC32C over the new bytes. The receiver sees a matching checksum and has no idea the data was deliberately altered.

CRCs have no secret key. They detect accidental corruption, not data origin or tampering.

### 9.2. CRCs do not encrypt

Checksums do not hide payload contents. Any observer seeing the frame can read the data unless an encryption layer like TLS or application encryption protects it.

### 9.3. CRCs do not repair data

CRCs signal a mismatch without telling you which bytes to restore. Recovery requires retransmission, redundancy/error-correcting codes, or another application mechanism.

### 9.4. CRCs have collisions

Checksums have finite width. Distinct payloads inevitably collide on the same CRC value. CRC32C has strong error-detection properties for many transmission error classes, yet it offers no adversarial collision resistance or absolute guarantee for every pattern.

## 10. Checksums vs. TCP/UDP checksums and TLS

Lower network layers already check data integrity, but with different scopes and goals:

| Mechanism | Scope | Role and limits |
| --- | --- | --- |
| Ethernet FCS | Ethernet frame on one link | Link-level error detection; usually handled by NIC and not end-to-end across layers |
| IP header checksum (IPv4) | IPv4 header | Protects IPv4 header only, not end-to-end payload |
| TCP checksum | TCP pseudo-header, header, and segment payload | Detects TCP transmission errors; not cryptographic auth |
| UDP checksum | UDP pseudo-header, header, and datagram payload | Checks datagram errors; provides no authenticity |
| Application CRC | Byte range chosen by application protocol | Checks records/messages across application, storage, or intermediary boundaries |
| TLS AEAD record protection | TLS records and protocol-associated data | Protects channel integrity/authenticity and confidentiality when properly configured |

TCP checksums are 16-bit, useful for catching transmission faults but no substitute for cryptographic protection. UDP checksums are likewise not MACs. IPv4 header checksums cover only the header; IPv6 omits header checksums altogether.

### 10.1. When is an application checksum needed over TCP?

It may be unnecessary if TCP/TLS already satisfies application requirements and data does not cross external storage or intermediary hops. Application checksums remain helpful when:

- Writing messages to file/object storage and verifying upon read.
- Messages traverse multiple brokers, queues, processes, or hardware devices.
- The protocol requires transport-independent checksums.
- Data travels over UDP or a transport lacking equivalent guarantees.
- Records must be verified at the application layer after reassembly.

Never add checksums out of habit. Specify **which faults to detect, at which boundary, who checks them, and what happens on mismatch**.

### 10.2. TLS does not turn a CRC into an HMAC

If an application frame embeds a CRC and travels inside TLS, `SslHandler` encrypts and protects TLS records. The CRC remains an unkeyed application field and does not authenticate messages independently. If end-to-end authentication outside the TLS channel is needed, or data is stored/forwarded by intermediaries, use HMAC/AEAD at the proper layer with proper key management.

## 11. Compression, checksums, and processing order

If the protocol compresses payloads, specify whether the checksum covers **compressed bytes** or **uncompressed bytes**. Both choices serve different goals:

~~~text
Option A:
  original payload
      -> compress
      -> CRC(compressed bytes)
      -> frame

Receiver:
  verify CRC
      -> decompress
      -> application
~~~

~~~text
Option B:
  original payload
      -> CRC(original bytes)
      -> compress payload + carry checksum
      -> frame

Receiver:
  decompress
      -> verify CRC(original bytes)
      -> application
~~~

Option A verifies the compressed representation before decompressing. Option B verifies the original content after decompression, forcing the receiver to decompress first. Both require bounds on compressed size, decompressed size, compression ratio, and CPU. **A valid checksum does not prove a payload is safe to decompress**; crafted payloads can still trigger decompression bombs.

With TLS, application frames are encrypted at the TLS layer after the encoder builds the frame. Inbound TLS decrypts before the application decoder checks CRC. Never verify a plaintext-defined CRC against ciphertext bytes.

## 12. UDP: application checksums and datagram boundaries

UDP preserves datagram boundaries without TCP's retransmission or ordering guarantees. The transport checksum validates the datagram per UDP rules, while the application may add checksums or sequence numbers if the protocol must detect corruption, loss, or duplicates at the message level.

In Netty, UDP pipelines typically receive `DatagramPacket`, whose payload is a `ByteBuf`:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.DatagramPacket;

final class UdpPacketHandler
        extends SimpleChannelInboundHandler<DatagramPacket> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, DatagramPacket packet) {
        // packet.content() is the payload ByteBuf.
        // Validate header, length, and checksum per protocol.
        // Do not assume TCP stream cumulation.
    }
}
~~~

If one datagram holds one frame, verify the checksum within that datagram. If a datagram holds multiple records, define record framing and bound total bytes. Never drop a TCP `ByteToMessageDecoder` into a UDP pipeline expecting it to handle `DatagramPacket`.

## 13. Testing CRC32C with EmbeddedChannel

Tests must construct frames matching the exact wire format and verify:

- Valid frames emit payloads.
- A bit flip in the payload triggers checksum mismatch.
- Modifying the checksum field triggers mismatch.
- Header/payload/checksum split across multiple inbound writes still accumulate properly.
- Multiple frames coalesced into one ByteBuf emit in order.
- Oversized lengths are rejected before waiting for large payloads.

### 13.1. Test frame builder helper

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.util.zip.CRC32C;

final class Crc32cTestFrames {
    static ByteBuf makeFrame(byte[] payload) {
        ByteBuf frame = Unpooled.buffer(
            Integer.BYTES + payload.length + Integer.BYTES);

        int start = frame.writerIndex();
        frame.writeInt(payload.length);
        frame.writeBytes(payload);

        CRC32C crc = new CRC32C();
        for (int i = start; i < frame.writerIndex(); i++) {
            crc.update(frame.getUnsignedByte(i));
        }

        frame.writeInt((int) crc.getValue());
        return frame;
    }
}
~~~

This helper is for tests only; the caller owns the returned ByteBuf and must release it unless transferred to `EmbeddedChannel`.

### 13.2. JUnit 5 tests

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.TooLongFrameException;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class Crc32cFrameCodecTest {

    private static EmbeddedChannel decoderChannel(
            AtomicReference<Throwable> error) {
        return new EmbeddedChannel(
            new Crc32cFrameDecoder(),
            new ChannelInboundHandlerAdapter() {
                @Override
                public void exceptionCaught(
                        ChannelHandlerContext ctx, Throwable cause) {
                    error.set(cause);
                }
            });
    }

    @Test
    void validFrameProducesPayload() {
        AtomicReference<Throwable> error = new AtomicReference<>();
        EmbeddedChannel ch = decoderChannel(error);

        try {
            ByteBuf frame = Crc32cTestFrames.makeFrame(
                "CAT".getBytes(StandardCharsets.US_ASCII));

            assertTrue(ch.writeInbound(frame));

            ByteBuf payload = ch.readInbound();
            assertNotNull(payload);
            try {
                assertEquals("CAT",
                    payload.toString(StandardCharsets.US_ASCII));
            } finally {
                payload.release();
            }
            assertNull(error.get());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void bitFlipInPayloadIsRejected() {
        AtomicReference<Throwable> error = new AtomicReference<>();
        EmbeddedChannel ch = decoderChannel(error);

        try {
            ByteBuf frame = Crc32cTestFrames.makeFrame(new byte[]{10, 20, 30});
            frame.setByte(5, frame.getByte(5) ^ 0x01);

            ch.writeInbound(frame);

            assertNotNull(error.get());
            assertTrue(error.get() instanceof CorruptedFrameException);
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void corruptedChecksumFieldIsRejected() {
        AtomicReference<Throwable> error = new AtomicReference<>();
        EmbeddedChannel ch = decoderChannel(error);

        try {
            ByteBuf frame = Crc32cTestFrames.makeFrame(new byte[]{1, 2, 3});
            int checksumIndex = frame.writerIndex() - 1;
            frame.setByte(checksumIndex,
                frame.getByte(checksumIndex) ^ 0x80);

            ch.writeInbound(frame);

            assertNotNull(error.get());
            assertTrue(error.get() instanceof CorruptedFrameException);
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void fragmentedFrameIsNotEmittedUntilChecksumArrives() {
        AtomicReference<Throwable> error = new AtomicReference<>();
        EmbeddedChannel ch = decoderChannel(error);

        try {
            ByteBuf complete = Crc32cTestFrames.makeFrame(
                "HELLO".getBytes(StandardCharsets.US_ASCII));
            int size = complete.readableBytes();
            byte[] all = new byte[size];
            complete.getBytes(complete.readerIndex(), all);
            complete.release();

            assertFalse(ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[]{all[0], all[1]})));
            assertNull(ch.readInbound());

            assertFalse(ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[]{all[2], all[3], all[4], all[5]})));
            assertNull(ch.readInbound());

            byte[] rest = new byte[all.length - 6];
            System.arraycopy(all, 6, rest, 0, rest.length);
            assertTrue(ch.writeInbound(Unpooled.wrappedBuffer(rest)));

            ByteBuf payload = ch.readInbound();
            assertNotNull(payload);
            try {
                assertEquals("HELLO",
                    payload.toString(StandardCharsets.US_ASCII));
            } finally {
                payload.release();
            }
            assertNull(error.get());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void oversizedLengthIsRejectedBeforeBodyArrives() {
        AtomicReference<Throwable> error = new AtomicReference<>();
        EmbeddedChannel ch = decoderChannel(error);

        try {
            // Send only length = MAX_PAYLOAD_BYTES + 1.
            ch.writeInbound(Unpooled.buffer(4).writeInt(65537));

            assertNotNull(error.get());
            assertTrue(error.get() instanceof TooLongFrameException);
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void coalescedFramesProducePayloadsInOrder() {
        AtomicReference<Throwable> error = new AtomicReference<>();
        EmbeddedChannel ch = decoderChannel(error);

        ByteBuf first = Crc32cTestFrames.makeFrame(
            "ONE".getBytes(StandardCharsets.US_ASCII));
        ByteBuf second = Crc32cTestFrames.makeFrame(
            "TWO".getBytes(StandardCharsets.US_ASCII));
        ByteBuf combined = Unpooled.buffer();
        try {
            combined.writeBytes(
                first, first.readerIndex(), first.readableBytes());
            combined.writeBytes(
                second, second.readerIndex(), second.readableBytes());
        } finally {
            first.release();
            second.release();
        }

        try {
            assertTrue(ch.writeInbound(combined));
            ByteBuf one = ch.readInbound();
            ByteBuf two = ch.readInbound();
            assertNotNull(one);
            assertNotNull(two);
            try {
                assertEquals("ONE",
                    one.toString(StandardCharsets.US_ASCII));
                assertEquals("TWO",
                    two.toString(StandardCharsets.US_ASCII));
            } finally {
                one.release();
                two.release();
            }
            assertNull(error.get());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

### 13.3. Ownership and test explanation

- Input ByteBuf ownership passes into `writeInbound`; the test does not release it again afterward.
- Output payloads read via `readInbound` are owned by the test and released in `finally`.
- `finishAndReleaseAll()` frees remaining queued messages; it does not replace releasing buffers already read out.
- The exception handler sits after the decoder to observe errors. The test leaves the Channel open so assertions can run; production policies typically close the connection on checksum mismatch.
- The fragmentation test proves the decoder never emits payloads before the checksum arrives and validates.
- The oversized test proves lengths are rejected as soon as the header arrives, without waiting for the body.
- These tests verify codec logic and ownership; they do not prove detection probabilities for every error class or real-socket throughput.

## 14. Common mistakes when implementing checksums

| Symptom | Cause | Fix |
| --- | --- | --- |
| Client and server always report mismatch | CRC32 vs. CRC32C or different polynomial | Agree on the exact algorithm |
| Mismatch only on longer payloads | Wrong byte coverage or offset | Document header/body coverage and test boundaries |
| Mismatch on certain machines | Inconsistent checksum endianness | Specify checksum field byte order |
| Checksum passes while header is corrupt | Header excluded from coverage | Include length/magic/version per protocol |
| Business handler runs before error is reported | Verifying after emitting message | Verify before `out.add`/forwarding |
| Partial frame triggers false checksum mismatch | Computing CRC before full frame arrives | Wait for full header + payload + checksum |
| Empty frames fail unexpectedly | Inconsistent handling of body length 0 | Define empty-payload policy and test it |
| Attacker edits payload and CRC passes | Treating CRC as authentication | Use HMAC/AEAD/TLS as appropriate |
| Memory spikes on huge frames | Unbounded length held before verification | Max length and timeouts |
| UDP packet processed like TCP stream | Wrong message type/pipeline | Handle `DatagramPacket` and datagram boundaries |
| Compression bomb passes CRC | Checksum verifies raw bytes only | Cap decompressed size and ratio |
| Test leaks ByteBuf | Unreleased outputs | Clear ownership and release in `finally` |

## 15. Application policy on checksum mismatch

A checksum mismatch must trigger a specified action, never merely a log line followed by processing as if the data were valid.

Example policy for a public TCP server:

1. Never pass invalid payloads to business handlers.
2. Increment an `application_checksum_mismatch` metric tagged by protocol/version.
3. Emit rate-limited logs with error category, appropriate Channel ID, and non-sensitive correlation ID; never log payloads.
4. Close the Channel unless the protocol defines safe frame skipping and continuation.
5. Release application-owned buffers and let Netty manage cumulation per contract.
6. If retries are needed, have the client resend per request ID/idempotency policy; checksums do not retransmit.

For file/object storage, mismatches fail the read and trigger re-download or reading another replica. For UDP, applications drop corrupted packets; reliable delivery requires protocol-level sequences and retransmission. **Checksums are not a recovery mechanism.**

## 16. TLS, MAC, and checksums: picking the right tool

| Requirement | Mechanism to consider | Why |
| --- | --- | --- |
| Detect accidental record corruption | CRC/CRC32C | Fast, good transmission-error detection properties |
| Compare file contents against trusted hash | SHA-256 | Strong fingerprint, provided hash comes from trusted source |
| Authenticate messages between peers sharing a key | HMAC-SHA-256 | Attackers without the key cannot forge valid MACs under standard assumptions |
| Encrypt and authenticate payloads | AEAD like AES-GCM/ChaCha20-Poly1305 | Confidentiality + integrity/authenticity |
| Secure client-server network channels | TLS with proper certificate/hostname validation | Protects channel and authenticates peers as configured |

**Never invent homegrown MACs or encryption** by concatenating hashes, XORing with secrets, or adding CRCs. Use vetted libraries and standards, and manage key rotation, nonces/IVs, replay protection, and identity verification per system requirements.

CRCs can complement TLS when checking data after passing through storage or brokers, though adding a CRC field does not automatically increase TLS channel security. Avoid redundancy without a clear requirement.

## 17. Practice exercises

**Exercise A — checksum coverage.** A protocol has `[magic][version][length][payload][CRC]`. Pick the exact bytes covered by the CRC and explain why. If `version` is excluded, what happens when a version bit flips?

**Exercise B — endianness.** Create a CRC32C frame, write the checksum big-endian, and intentionally read it little-endian. Observe the mismatch. What must a checksum field specification state?

**Exercise C — corruption.** Using `EmbeddedChannel`, flip one bit in the payload and one bit in the checksum field. Verify the decoder emits no payload and increments the error metric.

**Exercise D — fragmented frames.** Split header, payload, and checksum across multiple `writeInbound` calls. Verify the decoder emits only after all bytes arrive.

**Exercise E — multiple frames.** Concatenate three valid frames into one ByteBuf and verify the decoder emits three payloads in order. Then corrupt the second frame's checksum; design a policy for handling the first and third frames.

**Exercise F — role limits.** An attacker modifies the payload and recomputes CRC32C. Why does the decoder accept it? Rewrite the threat model if switching to HMAC.

**Exercise G — TLS.** Diagram a pipeline with `SslHandler` and an application CRC decoder/encoder. Identify whether CRC is checked over plaintext or ciphertext and why.

**Exercise H — compression.** Design a protocol with compressed payloads and checksums. Choose between checksum over compressed vs. uncompressed bytes; add decompressed size limits and explain the trade-off.

**Exercise I — UDP.** A `DatagramPacket` has a checksum mismatch. Identify where the message is dropped, whether sequence numbers/retries are needed, and why transport checksums do not replace application authentication.

## 18. Checksum review checklist

- [ ] Checksum goal is stated: accidental faults, storage verification, or other requirement.
- [ ] Exact algorithm is specified: CRC16, CRC32, CRC32C, or another variant.
- [ ] Neither side substitutes CRC32 for CRC32C.
- [ ] Checksum coverage includes all fields requiring protection.
- [ ] Byte order, width, and checksum field position are defined.
- [ ] Length is validated and bounded before waiting for or holding payloads.
- [ ] Decoder waits for full header + payload + checksum before computing.
- [ ] Payloads are never passed to business logic before checksum validation succeeds.
- [ ] Mismatches are classified, metered, and handled per policy.
- [ ] Unkeyed CRCs/hashes are never treated as authentication.
- [ ] When authenticity/confidentiality is required, proper MAC/HMAC, AEAD, or TLS is used.
- [ ] With compression, compressed/decompressed sizes and ratios are bounded.
- [ ] For TCP, differences in scope between application and transport checksums are understood.
- [ ] For UDP, `DatagramPacket` and datagram boundaries are handled properly.
- [ ] Reference-counted inputs/outputs are released per ownership.
- [ ] Tests cover valid, bit-flip, checksum-field, boundary, fragmented, and coalesced frames.
- [ ] Payloads and secrets are never logged when diagnosing checksum mismatches.
- [ ] EventLoop is never blocked computing checksums or waiting for bytes; for huge payloads, measure CPU and consider bounded offloading.

## 19. References

- [Java CRC32C API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/zip/CRC32C.html) — CRC-32C in the JDK.
- [Java Checksum API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/zip/Checksum.html) — checksum computation contract.
- [Netty ByteBuf API](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html) — absolute access, readable bytes, and reference counting.
- [Netty ByteToMessageDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html) — cumulation and frame decoding.
- [Netty MessageToByteEncoder API](https://netty.io/4.1/api/io/netty/handler/codec/MessageToByteEncoder.html) — encoding outbound messages.
- [Netty EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — testing codecs and pipelines.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — `ByteBuf` ownership and lifecycle.
- [RFC 4960, Appendix B](https://www.rfc-editor.org/rfc/rfc4960#appendix-B) — CRC32C algorithm and test vectors in SCTP.
- [NIST FIPS 198-1](https://csrc.nist.gov/pubs/fips/198-1/final) — HMAC.
- [NIST SP 800-38D](https://csrc.nist.gov/pubs/sp/800/38/d/final) — GCM and authenticated encryption.
- [RFC 8446](https://www.rfc-editor.org/rfc/rfc8446) — TLS 1.3 record protection and protocol security.

**Conclusion:** Checksums are tools for **detecting many forms of data corruption**, not for repairing data or authenticating senders. In Netty, define exact byte coverage, cap frame sizes, wait for complete data, verify before emitting payloads, and manage ByteBufs by ownership. When your threat model requires defense against intentional tampering, use HMAC/AEAD/TLS rather than expecting CRC32C to provide security. Examples illustrate Netty 4.x and JDK 9+; technical QA and live integration testing belong to subsequent steps of the workflow.

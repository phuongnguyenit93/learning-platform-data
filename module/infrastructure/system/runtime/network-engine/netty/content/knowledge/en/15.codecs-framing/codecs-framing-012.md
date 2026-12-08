# Frame Limits, Malformed Data, and TooLongFrameException

TCP provides a **byte stream**, offering no guarantee that each read corresponds to one request. A Netty application needs a framing rule to establish message boundaries. A frame decoder must enforce **maximum sizes**, validate length fields, wait when data is incomplete, and handle cases where a peer sends oversized or structurally invalid frames. If a server blindly trusts client-supplied lengths, it can be forced to hold excessive memory or keep connections open indefinitely waiting for payloads that never arrive.

`TooLongFrameException` is Netty's exception thrown when a frame exceeds the decoder's configured limit. It commonly arises with `LengthFieldBasedFrameDecoder`, `LineBasedFrameDecoder`, and `DelimiterBasedFrameDecoder`. You must distinguish **oversized frames**, **malformed frames**, **truncated frames**, and **business errors**; each requires different handling and affects stream synchronization differently.

This lesson belongs to the **Codecs and Framing** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module. The module aims to build asynchronous network clients/servers with Netty, covering `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports; managing `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding blocking the event loop. The focus here is **frame limits, malformed data, and TooLongFrameException**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why TCP needs framing and why one `channelRead` does not equal one frame.
2. Distinguish **payload length** limits from whole-frame `maxFrameLength`.
3. Configure `LengthFieldBasedFrameDecoder` properly with offset, length-field width, adjustment, and bytes to strip.
4. Understand the difference between `failFast=true` and `failFast=false` when frames exceed limits.
5. Distinguish `TooLongFrameException`, `CorruptedFrameException`, and truncated frames.
6. Design policies for invalid data: closing the Channel, recording metrics, bounding logs, and avoiding parsing desynchronized streams.
7. Use `LineBasedFrameDecoder` / `DelimiterBasedFrameDecoder` safely with length limits.
8. Write a custom decoder checking unsigned length, overflow, and EOF.
9. Test boundaries, oversized frames, bad headers, partial payloads, and coalesced frames with `EmbeddedChannel`.
10. Combine frame limits with timeouts, bounded queues, backpressure, and TLS.

**Prerequisites:** `ByteBuf`, `readerIndex/writerIndex`, `ChannelPipeline`, `ByteToMessageDecoder`, and TCP streams. Examples use Netty 4.x APIs and JUnit 5.

## 2. TCP Is a Byte Stream, Not a Message Transport

Suppose a client calls `write()` three times:

~~~text
write #1: [HEADER]
write #2: [PAYLOAD-A]
write #3: [PAYLOAD-B]
~~~

The server may receive the bytes in various ways:

~~~text
channelRead #1: [HE]
channelRead #2: [ADER][PAY]
channelRead #3: [LOAD-A][PAYLOAD-B]
~~~

Or all three writes may be read together:

~~~text
channelRead #1: [HEADER][PAYLOAD-A][PAYLOAD-B]
~~~

Never treat the number of `channelRead` calls as the request count. Framing decoders must rely on protocol structure: length prefix, delimiter, fixed-length records, or an explicit state machine.

~~~mermaid
flowchart LR
    TCP["TCP byte stream"] --> Read["channelRead calls"]
    Read --> Acc["ByteToMessageDecoder cumulation"]
    Acc --> Frame["Frame boundary"]
    Frame --> App["One or more complete messages"]
~~~

A frame decoder must wait when header/payload is incomplete, validate length before emitting messages, avoid unbounded peer-controlled data retention, and decide whether to drop a frame or close the connection upon detecting an error.

## 3. Payload Limit vs. Total Frame Limit

A length-prefixed frame often looks like:

~~~text
[4-byte bodyLength][body bytes]
~~~

Suppose max payload is 64 KiB:

~~~text
MAX_PAYLOAD_BYTES = 65,536
HEADER_BYTES      = 4
MAX_FRAME_LENGTH  = 65,540
~~~

**`LengthFieldBasedFrameDecoder`'s `maxFrameLength` counts the entire frame**, including the length field and any bytes preceding the length field. It does not default to payload-only.

| Concept | Example Value | Meaning |
| --- | ---: | --- |
| `MAX_PAYLOAD_BYTES` | 65,536 | Permitted payload body |
| `HEADER_BYTES` | 4 | Length field |
| `MAX_FRAME_LENGTH` | 65,540 | Combined header + payload |
| `initialBytesToStrip` | 4 | Bytes stripped from output |
| `readableBytes()` | Varies | Received and unconsumed bytes |

Setting `maxFrameLength=65536` in this example limits actual payload to 65,532 bytes because the 4-byte header is also counted. That may be intentional, yet must be documented clearly in the protocol.

### 3.1. LengthFieldBasedFrameDecoder Formula

Key parameters:

- `lengthFieldOffset`: starting position of the length field relative to the start of the frame.
- `lengthFieldLength`: byte width of the length field.
- `lengthAdjustment`: adjustment added to the read length value to obtain total frame length.
- `initialBytesToStrip`: leading bytes stripped from the emitted frame.
- `maxFrameLength`: maximum total frame size.
- `failFast`: when `TooLongFrameException` is raised.

Total frame calculation formula:

~~~text
lengthFieldEndOffset = lengthFieldOffset + lengthFieldLength

frameLength =
    lengthFieldValue
    + lengthAdjustment
    + lengthFieldEndOffset
~~~

For `[4-byte bodyLength][body]`:

~~~text
lengthFieldOffset = 0
lengthFieldLength = 4
lengthAdjustment = 0
lengthFieldEndOffset = 4
frameLength = bodyLength + 4
initialBytesToStrip = 4
~~~

For `[2-byte magic][4-byte bodyLength][body]`, if length counts only body:

~~~text
lengthFieldOffset = 2
lengthFieldLength = 4
lengthAdjustment = 0
lengthFieldEndOffset = 6
frameLength = bodyLength + 6
initialBytesToStrip = 6
~~~

If the length field includes part of the header or counts bytes following the field, tune `lengthAdjustment` to match the wire format. Draw the byte layout and compute total frame length before selecting constructor arguments.

## 4. Configuring LengthFieldBasedFrameDecoder

Example protocol:

~~~text
+----------------------+-------------------------+
| 4-byte body length   | body (0..65536 bytes)   |
| big-endian unsigned  | raw payload             |
+----------------------+-------------------------+
~~~

Configuration:

~~~java
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import java.nio.ByteOrder;

final int MAX_PAYLOAD_BYTES = 64 * 1024;
final int HEADER_BYTES = Integer.BYTES;
final int MAX_FRAME_LENGTH = HEADER_BYTES + MAX_PAYLOAD_BYTES;

LengthFieldBasedFrameDecoder frameDecoder =
    new LengthFieldBasedFrameDecoder(
        ByteOrder.BIG_ENDIAN,
        MAX_FRAME_LENGTH,
        0,                  // lengthFieldOffset
        HEADER_BYTES,       // lengthFieldLength
        0,                  // lengthAdjustment
        HEADER_BYTES,       // initialBytesToStrip
        true                // failFast
    );
~~~

`maxFrameLength` equals 65,540 bytes. `initialBytesToStrip=4` makes the next handler receive **only the body**, without the length header. If downstream needs the header for auditing or verification, choose an appropriate strip count or write a custom decoder.

### 4.1. Pipeline Order

~~~java
ch.pipeline()
    .addLast("frame", new LengthFieldBasedFrameDecoder(
        ByteOrder.BIG_ENDIAN,
        4 + 64 * 1024,
        0,
        4,
        0,
        4,
        true
    ))
    .addLast("decode", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("business", new RequestHandler());
~~~

Inbound flows from HEAD to TAIL: transport receives bytes, frame decoder identifies messages, payload decoder converts contents, and business handler processes complete messages.

If the protocol requires strict UTF-8, do not assume every utility decoder applies your exact malformed-input policy; you may need a custom decoder using `CharsetDecoder` with `CodingErrorAction.REPORT`.

### 4.2. Length Fields Can Have Different Meanings

| Wire Layout | Meaning of Length | What to Compute |
| --- | --- | --- |
| `[len][body]` | Body only | Adjustment is usually 0 |
| `[len][body][crc]` | Body; CRC sits outside length | Add CRC length into total frame |
| `[magic][len][body]` | Body only | Offset and header end include magic |
| `[len includes header][body]` | Total frame | Adjust so header is not counted twice |
| `[fixed header][extension][body]` | Custom rules | May require a custom decoder |

`initialBytesToStrip` changes only emitted bytes, **never the total frame calculation**.

## 5. What Is TooLongFrameException?

`TooLongFrameException` signals that a declared or detected frame exceeds the decoder's permitted limit. With length-prefixing, Netty can detect an oversized frame as soon as the full header arrives, before the payload finishes arriving.

~~~text
MAX_FRAME_LENGTH = 8 bytes

Input:
  [00 00 00 05][A B C D E]
   4-byte length  5-byte body

Total frame = 9 bytes > 8
=> TooLongFrameException
~~~

This differs from structural corruption and EOF errors:

| Error Category | Example | Classification |
| --- | --- | --- |
| Frame exceeds limit | Body declares 1 MiB, limit is 64 KiB | `TooLongFrameException` |
| Structurally invalid length | Adjusted frame length is smaller than minimum header | `CorruptedFrameException` |
| Header/payload cut off on close | Received 2/4 header bytes or partial body | Truncated-frame policy |
| Malformed UTF-8 | Payload contains invalid byte sequence | Decoder/codec exception |
| Business validation failure | Frame valid yet unauthorized/bad state | Dedicated business error |

**Do not use `TooLongFrameException` for every kind of invalid input.** Accurate classification makes metrics and connection-closure policies meaningful.

### 5.1. Detecting Oversized Frames From the Header Alone

~~~text
t = 1: receive [00 00 10 00]  // declares 4096-byte body
t = 2: decoder computes total frame
t = 3: total frame exceeds maxFrameLength
t = 4: fires TooLongFrameException per failFast policy
~~~

The server does not have to wait for the full payload to reject an oversized frame. How the decoder handles subsequent bytes depends on `failFast` and discard state.

## 6. failFast=true and failFast=false

`LengthFieldBasedFrameDecoder` supports two error-reporting timings:

| Setting | When Exception Is Thrown | Oversized Frame Handling |
| --- | --- | --- |
| `failFast=true` | Immediately upon seeing frame exceeds `maxFrameLength` | Reports early; decoder enters discard mode for remainder of frame |
| `failFast=false` | After skipping the entire oversized frame | Reports later, once discarding completes |

### 6.1. failFast=true

The advantage is detecting violations early and closing the Channel immediately. It fits when the protocol dictates **an oversized frame is a fatal error requiring connection closure**.

An early exception does not mean all bytes of that frame have already been read/drained from the stream. If the application catches the exception yet keeps the connection open, remember the decoder may still be discarding the remainder of that frame.

### 6.2. failFast=false

The decoder skips the rest of the oversized frame before raising the error. This helps realign boundaries for the next frame if the application intentionally recovers.

However, a peer could declare a huge frame and drip one byte slowly. The decoder would have to keep the connection occupied discarding. Thus timeouts, connection limits, and appropriate closing policies remain mandatory. **`failFast=false` does not make oversized frames harmless.**

### 6.3. Choosing a Policy

- Public protocols where oversized frames are violations: use `failFast=true`, increment metrics, and close the Channel.
- Protocols allowing frame-skipping and continuation: consider `failFast=false`, paired with timeouts and thorough resynchronization testing.
- Never catch `TooLongFrameException` and ignore it generically.
- Never echo back the full offending payload; that risks amplification.
- Rate-limit logs to prevent attackers from causing log floods.

## 7. Discard State and Continuing to Read

Suppose max frame is 8 bytes (4-byte header, max 4-byte body). A client sends a 5-byte body frame followed by another frame:

~~~text
[00 00 00 05][A B C D E][NEXT FRAME...]
~~~

With `failFast=true`, the exception fires right after the header. The decoder must still discard the oversized body if the connection remains open. With `failFast=false`, the exception fires after that body has been discarded.

If the exception handler closes the Channel, the next frame is never processed. That is typically the simplest policy for public servers.

If keeping the Channel open, verify:

1. Exactly how many bytes did the decoder discard?
2. Was the oversized frame completely skipped?
3. Did the exception fire before or after discarding?
4. Was the next frame in the same inbound ByteBuf?
5. If the connection closes mid-discard, is cumulation cleaned up?

Never scan for an arbitrary magic byte inside payloads to resynchronize unless the protocol explicitly defines such a mechanism.

## 8. Delimiter-Based Framing Also Needs Limits

For line protocols, delimiters can be `LF` or `CRLF`. If a peer sends a huge line with no delimiter, the decoder must avoid unbounded cumulation.

~~~java
import io.netty.handler.codec.LineBasedFrameDecoder;

LineBasedFrameDecoder lineDecoder =
    new LineBasedFrameDecoder(
        8 * 1024, // maxLength
        true,     // stripDelimiter
        true      // failFast
    );
~~~

- `maxLength` caps line frame length.
- `stripDelimiter` selects whether to strip delimiters from output.
- `failFast` selects immediate error reporting upon exceeding limit vs. reporting after discarding the line.

With custom delimiters:

~~~java
import io.netty.buffer.Unpooled;
import io.netty.handler.codec.DelimiterBasedFrameDecoder;

DelimiterBasedFrameDecoder decoder =
    new DelimiterBasedFrameDecoder(
        8 * 1024,
        true,
        true,
        Unpooled.wrappedBuffer(new byte[]{'\r', '\n'}),
        Unpooled.wrappedBuffer(new byte[]{'\n'})
    );
~~~

This illustrates multiple delimiters; production must match the exact delimiters allowed by the protocol. If only `CRLF` is valid, do not add bare `LF` as a valid delimiter since that alters the grammar. Manage delimiter buffers per API contract rather than recreating them per request.

### 8.1. When Delimiters Never Appear

~~~text
Client sends:
  "GET /path/..." + many MB of data with no LF

Without maxLength:
  decoder keeps buffering bytes waiting for delimiter.

With maxLength:
  decoder detects overlong line
  -> TooLongFrameException per failFast policy
~~~

An unterminated line at connection close is truncated input. The application must decide whether a trailing unterminated line is accepted or an explicit terminator is required.

## 9. Distinguishing Malformed Data From Oversized Frames

### 9.1. TooLongFrameException

Used when frame length exceeds limits. This may indicate a buggy client, a protocol version mismatch, or intentional resource exhaustion.

### 9.2. CorruptedFrameException

Used when framing cannot be validly parsed, for instance:

- Length field smaller than minimum header.
- Length adjustment yields total frame smaller than length-field end offset.
- `initialBytesToStrip` exceeds frame length.
- Invalid magic/version/flags in a custom decoder.
- A length field using invalid encoding per spec.

### 9.3. Truncated Frames

For example, the server expects `[4-byte length][5-byte body]` yet only receives:

~~~text
[00 00 00 05][A B]
channelInactive
~~~

This is not an oversized frame. If the application needs explicit truncated-frame reporting, a custom decoder can check remaining bytes in `decodeLast`. Never assume every built-in decoder throws a distinct exception for every EOF scenario; check your Netty version's semantics and add policy logic as needed.

## 10. Custom Decoder: Bounding Length and Detecting EOF

Example using a fixed 4-byte unsigned length and 64 KiB max payload. The decoder does not advance `readerIndex` when data is missing, emits `readRetainedSlice` when complete, and checks leftover bytes when the Channel closes.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.TooLongFrameException;
import java.util.List;

public final class StrictLengthFrameDecoder
        extends ByteToMessageDecoder {

    private static final int HEADER_BYTES = Integer.BYTES;
    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        if (in.readableBytes() < HEADER_BYTES) {
            return;
        }

        long payloadLength = in.getUnsignedInt(in.readerIndex());
        if (payloadLength > MAX_PAYLOAD_BYTES) {
            throw new TooLongFrameException(
                "Payload exceeds " + MAX_PAYLOAD_BYTES
                    + ": " + payloadLength);
        }

        int bodyLength = (int) payloadLength;
        if (in.readableBytes() < HEADER_BYTES + bodyLength) {
            return;
        }

        in.skipBytes(HEADER_BYTES);
        ByteBuf frame = in.readRetainedSlice(bodyLength);
        out.add(frame);
    }

    @Override
    protected void decodeLast(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) throws Exception {

        // Process any complete frames still in cumulation.
        while (in.isReadable()) {
            int oldReaderIndex = in.readerIndex();
            decode(ctx, in, out);
            if (in.readerIndex() == oldReaderIndex) {
                break; // Partial frame remains.
            }
        }

        if (in.isReadable()) {
            throw new CorruptedFrameException(
                "Connection closed with a truncated frame: "
                    + in.readableBytes() + " trailing bytes");
        }
    }
}
~~~

### 10.1. Why Read Unsigned Into long?

`getInt` can interpret the high bit as a negative Java int. The protocol here defines UInt32, so `getUnsignedInt` returns `long`. The decoder checks against max before casting to int or computing body size.

### 10.2. Why Does decodeLast Loop decode?

The final read may contain a complete frame plus part of a trailing frame. `decodeLast` calls decode while `readerIndex` keeps advancing; once it stops advancing, remaining bytes are a partial frame and are reported as truncated.

This is an illustrative policy: **closing a connection with leftover partial bytes is treated as truncated**. If the protocol allows an optional trailer or EOF marker, adapt to the actual grammar.

### 10.3. Do Not Release Cumulation

`in` in `decode`/`decodeLast` is managed by `ByteToMessageDecoder`. Never call `in.release()`. Frames emitted via `readRetainedSlice` carry separate ownership; downstream handlers must release or forward them per contract.

## 11. Handling Exceptions in the Pipeline

A trailing pipeline handler can classify errors, increment metrics, and close the Channel:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.TooLongFrameException;
import io.netty.handler.codec.CorruptedFrameException;

public final class ProtocolErrorHandler
        extends ChannelInboundHandlerAdapter {

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {

        if (cause instanceof TooLongFrameException) {
            // Increment metric protocol_frame_too_long.
            // Do not log full payloads.
            ctx.close();
            return;
        }

        if (cause instanceof CorruptedFrameException) {
            // Increment metric protocol_frame_corrupted.
            ctx.close();
            return;
        }

        ctx.close();
    }
}
~~~

This is a simple policy for public servers. For recoverable protocols, define which error types allow skipping a frame and continuing. Never swallow exceptions and keep parsing a stream whose boundaries are uncertain.

### 11.1. Does Closing the Channel Release Every ByteBuf?

Netty manages internal buffers per transport/pipeline lifecycle. However, buffers retained by the application or held in custom queues/tasks still require cleanup:

- Retained views must be released by their owners.
- Async tasks must be cancelled/drained or release when skipped.
- Outbound writes must track futures and ownership.
- Application-created composites must be released by their owner.
- Never manually release the decoder's cumulation buffer.

## 12. Max Frame Length Needs Timeouts and Backpressure

Max frame length caps only **a single frame**, not all resources:

| Mechanism | Protects Against | Example |
| --- | --- | --- |
| Max frame length | Single-frame size | 64 KiB |
| Read/idle timeout | Client stalling mid-frame | Header sent, body never arrives |
| Connection limit | Total stateful connections | Concurrent channels |
| In-flight limit | Concurrent processing requests | 100 requests/Channel |
| Bounded executor queue | Pending queued tasks | Bounded-capacity queue |
| Outbound watermarks | Bytes queued to write | `WriteBufferWaterMark` |
| Rate limit | Request frequency | Requests/second/client |

### 12.1. Partial-Frame Clients

A client may declare a valid 64 KiB frame and drip one byte every few seconds. It stays below max length while pinning the connection and cumulation for a long time. Enforce timeouts matching valid sizes/rates, per-client quotas, and expiration cleanup.

### 12.2. Slow Outbound Consumers

The server receives valid small frames yet generates responses faster than the client reads them. Watch `Channel.isWritable()`, `channelWritabilityChanged()`, and `WriteBufferWaterMark`. When unwritable, throttle or pause producers; never spin-wait or block the EventLoop.

### 12.3. AUTO_READ

You can use `AUTO_READ=false` to throttle inbound, provided there is a resumption path calling `read()` as queues drain. Stopping reads without resuming can wedge an incomplete frame forever. Max frame length and backpressure are complementary controls.

## 13. TLS and UDP Do Not Eliminate Frame Limits

With TCP/TLS, `SslHandler` decrypts ciphertext into plaintext before the frame decoder:

~~~text
Inbound:
socket ciphertext
  -> SslHandler
  -> LengthFieldBasedFrameDecoder
  -> payload decoder
  -> business

Outbound:
business
  -> payload encoder
  -> frame encoder
  -> SslHandler
  -> socket ciphertext
~~~

TLS provides confidentiality/integrity, yet does not stop an authenticated client from sending huge or partial frames. Application frame limits must be enforced **after TLS decryption**; TLS handshakes and records also need timeouts and bounds.

With UDP, messages arrive as `DatagramPacket`s with their own datagram boundaries. Oversized datagrams or bad payloads must still be checked, though do not blindly attach a TCP-stream `ByteToMessageDecoder` to a `DatagramPacket` pipeline. If a datagram holds multiple records, the decoder must understand its internal layout and cap total bytes and record count.

## 14. Testing With EmbeddedChannel

Tests should cover exact boundaries, oversized frames, fragmented headers, fragmented bodies, coalesced frames, and mid-frame EOF.

### 14.1. Testing LengthFieldBasedFrameDecoder

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.TooLongFrameException;
import java.nio.ByteOrder;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FrameLimitTest {

    private static final int MAX_FRAME = 8;

    private static LengthFieldBasedFrameDecoder decoder() {
        return new LengthFieldBasedFrameDecoder(
            ByteOrder.BIG_ENDIAN, MAX_FRAME,
            0, 4, 0, 4, true);
    }

    @Test
    void acceptsFrameExactlyAtLimit() {
        EmbeddedChannel ch = new EmbeddedChannel(decoder());
        try {
            ByteBuf input = Unpooled.buffer()
                .writeInt(4)
                .writeBytes(new byte[]{1, 2, 3, 4});

            assertTrue(ch.writeInbound(input));
            ByteBuf body = ch.readInbound();
            assertNotNull(body);
            try {
                assertEquals(4, body.readableBytes());
                assertEquals(1, body.getUnsignedByte(0));
                assertEquals(4, body.getUnsignedByte(3));
            } finally {
                body.release();
            }
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void reportsTooLongAsSoonAsLengthIsKnown() {
        AtomicReference<Throwable> observed = new AtomicReference<>();
        EmbeddedChannel ch = new EmbeddedChannel(
            decoder(),
            new ChannelInboundHandlerAdapter() {
                @Override
                public void exceptionCaught(
                        ChannelHandlerContext ctx, Throwable cause) {
                    observed.set(cause);
                }
            });

        try {
            // 4-byte header + declared 5-byte body = 9 > 8.
            ch.writeInbound(Unpooled.buffer(4).writeInt(5));
            assertNotNull(observed.get());
            assertTrue(observed.get() instanceof TooLongFrameException);
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void accumulatesFragmentedHeaderAndBody() {
        EmbeddedChannel ch = new EmbeddedChannel(decoder());
        try {
            assertFalse(ch.writeInbound(
                Unpooled.wrappedBuffer(new byte[]{0, 0})));
            assertNull(ch.readInbound());

            assertFalse(ch.writeInbound(
                Unpooled.wrappedBuffer(new byte[]{0, 3, 10})));
            assertNull(ch.readInbound());

            assertTrue(ch.writeInbound(
                Unpooled.wrappedBuffer(new byte[]{20, 30})));

            ByteBuf body = ch.readInbound();
            assertNotNull(body);
            try {
                assertEquals(10, body.readUnsignedByte());
                assertEquals(20, body.readUnsignedByte());
                assertEquals(30, body.readUnsignedByte());
            } finally {
                body.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void multipleFramesInOneInputProduceMultipleBodies() {
        EmbeddedChannel ch = new EmbeddedChannel(decoder());
        try {
            ByteBuf input = Unpooled.buffer()
                .writeInt(2).writeBytes(new byte[]{1, 2})
                .writeInt(1).writeByte(9);

            assertTrue(ch.writeInbound(input));
            ByteBuf first = ch.readInbound();
            ByteBuf second = ch.readInbound();
            assertNotNull(first);
            assertNotNull(second);

            try {
                assertEquals(1, first.readUnsignedByte());
                assertEquals(2, first.readUnsignedByte());
                assertEquals(9, second.readUnsignedByte());
            } finally {
                first.release();
                second.release();
            }
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

An exception handler sits after the decoder to capture exceptions propagated down the pipeline. The test handler leaves the Channel open to observe the error; production typically closes the Channel on frame violations.

### 14.2. Testing failFast=false

You can add a test proving the decoder reports errors only after discarding the entire oversized frame:

1. Use the same max frame with `failFast=false`.
2. Send a header declaring an oversized body.
3. Send part of the body; assert no exception has fired yet.
4. Send the remaining body; assert `TooLongFrameException` fires.
5. If policy allows continuing, send a subsequent valid frame and verify boundaries recovered.

Verify exact behavior on your target Netty version and configuration. If production policy closes the Channel immediately on exception, testing continuation on subsequent frames is unnecessary.

### 14.3. Testing Truncated Frames With the Custom Decoder

With `StrictLengthFrameDecoder` from section 10:

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.CorruptedFrameException;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class TruncatedFrameTest {
    @Test
    void reportsPartialBodyWhenChannelFinishes() {
        AtomicReference<Throwable> observed = new AtomicReference<>();
        EmbeddedChannel ch = new EmbeddedChannel(
            new StrictLengthFrameDecoder(),
            new ChannelInboundHandlerAdapter() {
                @Override
                public void exceptionCaught(
                        ChannelHandlerContext ctx, Throwable cause) {
                    observed.set(cause);
                }
            });

        ch.writeInbound(Unpooled.buffer()
            .writeInt(5)
            .writeBytes(new byte[]{1, 2}));

        assertNull(ch.readInbound());
        ch.finish();

        assertNotNull(observed.get());
        assertTrue(observed.get() instanceof CorruptedFrameException);
    }
}
~~~

This test verifies the EOF policy of the **custom decoder**. For built-in decoders, verify their exact semantics and add custom logic if your application needs explicit truncated-frame reporting.

### 14.4. Ownership in Tests

- Input ByteBufs passed to `writeInbound` must not be released again by the test.
- Output ByteBufs pulled via `readInbound` are owned by the test; release them in `finally`.
- `finishAndReleaseAll()` cleans up messages left in queues; it does not replace releasing outputs already pulled out.
- Never assert on leak detector logs via `System.gc()`/`Thread.sleep()`; assert refCnt/ownership directly.
- Test exception handlers exist only to capture errors for assertions, not necessarily to mirror production close policies.

## 15. Common Implementation Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Exact-limit payload triggers TooLongFrameException | `maxFrameLength` forgot to add header | Compute total frame via formula |
| Server waits for huge body | Length unchecked or checked after allocation | Validate max as soon as header arrives |
| Output still holds header | Wrong `initialBytesToStrip` | Specify exact bytes to strip |
| Frame strips off CRC | `lengthAdjustment` omitted trailer | Specify total frame and adjustment |
| Exception fires right after header | `failFast=true` | Expected behavior |
| Exception fires only after discarding | `failFast=false` | Understand discard state and timeouts |
| Line without delimiter grows memory | Missing maxLength | Use bounded line/delimiter decoders |
| UInt32 turns into negative int | Cast to signed too early | Read unsigned into long and validate |
| Mid-frame EOF silently ignored | Missing truncated-frame policy | Inspect `decodeLast` if required |
| Parsing continues after malformed frame and desyncs | Swallowed error without resync contract | Close Channel or define resync |
| Log flood from bad client | Logging every exception/payload | Use metrics and rate-limited logs |
| Connection holds partial body long | Only max size enforced, no timeout | Add read/idle timeouts and quotas |
| Queue overflows despite small frames | Only per-frame limit enforced | In-flight limits, bounded queues, backpressure |
| Double-release in tests | Unclear output ByteBuf owner | Release outputs in finally |

## 16. Error Policy for Production Servers

A pragmatic policy:

1. **TooLongFrameException:** increment metric, log minimal metadata, and close the Channel.
2. **CorruptedFrameException:** increment dedicated metric and close the Channel because the stream may be desynchronized.
3. **Truncated frame:** record client disconnect/truncated input and clean up associated resources.
4. **Business validation error:** if framing remains intact, return business error response and keep Channel open if protocol permits.
5. **Transport exception:** handle per cause (reset, timeout, TLS failure) and clean up in-flight requests/tasks.

Never return full stack traces to offending clients. Never log payloads, credentials, or PII. Use categorized metrics and sampled logging to mitigate log floods.

### 16.1. When Can a Connection Continue?

Continue only when the decoder proves **frame boundaries are restored** and the protocol defines frame skipping. With `failFast=false`, a decoder can discard an oversized frame before reporting; application policy still decides whether to continue or close. With corrupted headers where the next frame's start is unknown, closing the Channel is usually safer.

## 17. Frame Decoder Review Checklist

- [ ] Protocol specifies frame header, payload, trailer/checksum, and length semantics.
- [ ] `maxFrameLength` covers the whole frame, not confused with payload limit.
- [ ] `lengthFieldOffset`, `lengthFieldLength`, `lengthAdjustment`, and `initialBytesToStrip` match the byte layout.
- [ ] Unsigned lengths are read into a wide type and checked before casting/allocating.
- [ ] Line/delimiter-based frames have max length limits.
- [ ] `failFast` is chosen intentionally per discard/close policy.
- [ ] TooLongFrameException and CorruptedFrameException are classified separately.
- [ ] Truncated frame/EOF policy exists if required by protocol.
- [ ] Incomplete data never mis-advances `readerIndex` and never blocks the EventLoop.
- [ ] Exception handler closes the Channel when the stream cannot recover.
- [ ] No payload dumping or log floods from misbehaving clients.
- [ ] Timeouts handle clients holding partial frames too long.
- [ ] Connection limits, in-flight request limits, and bounded queues exist.
- [ ] Input/output ByteBufs are released per ownership.
- [ ] Tests cover boundaries, oversized frames, split/coalesce, EOF, and failFast behavior.
- [ ] For TLS/UDP, decoders sit at the right layer and accept the right message types.

## 18. Practice Exercises

**Exercise A — Compute maxFrameLength.** A protocol has 2-byte magic, 4-byte length counting only body, max 32 KiB body, and 4-byte CRC. Compute `lengthFieldOffset`, `lengthFieldLength`, `lengthAdjustment`, `initialBytesToStrip`, and `maxFrameLength`. Draw the frame before choosing constructor arguments.

**Exercise B — failFast.** With max frame 8 bytes, 4-byte header, and declared 5-byte body, trace the event sequence for `failFast=true` and `false`. When can a server skip a frame and continue? What timeouts are needed?

**Exercise C — EOF.** Client sends length=10 and 3 body bytes before closing the socket. Explain why this is a truncated frame rather than `TooLongFrameException`. Write a custom `decodeLast` to report the error.

**Exercise D — Delimiters.** Use `LineBasedFrameDecoder` with max 1024 bytes and `stripDelimiter=true`. Test an exact-limit line, an over-limit line, and a line missing LF.

**Exercise E — Overflow.** Send a UInt32 header whose high bit makes a Java signed int negative. Compare `getInt` and `getUnsignedInt`; why must you validate bounds before casting?

**Exercise F — Pipeline.** Assemble a frame decoder, strict UTF-8 decoder, and business handler. How should a malformed UTF-8 payload with a valid length be classified? Can the Channel continue?

**Exercise G — Backpressure.** Server accepts frames up to 64 KiB while a client sends thousands of small frames when the backend is slow. Design in-flight limits, queues, read pause/resume, and outbound watermarks.

**Exercise H — Testing.** Write EmbeddedChannel tests for exact boundaries, oversized frames, fragmented header/body, two coalesced frames, truncated EOF, and `failFast=false`. Release every output ByteBuf.

## 19. References

- [Netty LengthFieldBasedFrameDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html) — offset, length, adjustment, strip, max frame, and failFast.
- [Netty TooLongFrameException API](https://netty.io/4.1/api/io/netty/handler/codec/TooLongFrameException.html) — oversized frames.
- [Netty CorruptedFrameException API](https://netty.io/4.1/api/io/netty/handler/codec/CorruptedFrameException.html) — malformed frame structures.
- [Netty LineBasedFrameDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html) — line framing limits.
- [Netty DelimiterBasedFrameDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/DelimiterBasedFrameDecoder.html) — delimiter framing and max length.
- [Netty ByteToMessageDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html) — cumulation, decode, and decodeLast.
- [Netty EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — codec/handler testing.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — ByteBuf ownership.
- [Java ByteBuffer API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteBuffer.html) — reading/writing bytes and buffer bounds.

**Conclusion:** Frame decoders must **bound total frame size, validate lengths before retaining payloads, wait on incomplete data, and classify errors accurately**. `TooLongFrameException` signals frames exceeding thresholds; `CorruptedFrameException` signals invalid structures; truncated frames require an explicit EOF policy. Pair frame limits with timeouts, connection quotas, backpressure, and `EmbeddedChannel` boundary tests to protect the server against both buggy clients and intentional resource exhaustion. Examples illustrate Netty 4.x APIs; technical content QA and live integration testing belong to subsequent workflow steps.

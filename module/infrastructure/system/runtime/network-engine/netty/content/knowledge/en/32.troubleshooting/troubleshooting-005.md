# Decoder Waiting Forever Due to Wrong Length Field or readerIndex

When a Netty decoder fails to emit a message even though data has arrived, the cause usually lies in how frame boundaries are determined. The decoder may be waiting for more bytes because the length field was misread, or because `readerIndex` was advanced before the frame was complete. These two bugs produce very similar symptoms: downstream handlers receive no messages while data keeps arriving over the connection.

This article focuses on decoders based on `ByteToMessageDecoder`, especially `LengthFieldBasedFrameDecoder`. The goal is to compute frame sizes accurately, keep the read position unchanged when data is insufficient, and verify behavior when data is split across multiple reads.

## Why Can a Decoder Wait Forever?

TCP provides a continuous stream of bytes. A single read may contain half a header, one frame, multiple consecutive frames, or the end of a previous frame followed by the start of the next frame. Netty does not guarantee that read boundaries align with application message boundaries.

`ByteToMessageDecoder` retains unprocessed data in its cumulation buffer and calls `decode` whenever new data arrives. If the decoder sees the frame is incomplete, it must return to wait for the next read. That is normal behavior. The problem arises when the size calculation leads the decoder to believe the frame requires more bytes than it actually does, or when the decoder loses the start position of the frame while checking incomplete data.

For example, suppose the protocol specifies a 6-byte header and a 20-byte payload. If the decoder misreads the length field as 2,000,000, it will keep waiting for that many bytes. If the decoder called `readInt()` to fetch the length and then returned when the payload was incomplete, the next invocation may begin reading from the middle of the header or payload. Both cases cause framing to lose synchronization.

Distinguish this condition from a blocked EventLoop. When a decoder returns because a frame is incomplete, the EventLoop can still process other events. When a handler runs a loop waiting for bytes, performs synchronous I/O, or executes time-consuming work on the EventLoop, the thread itself is actually blocked. Logging at the start of `decode` along with `readableBytes` helps tell the two situations apart.

## Determining the Exact Meaning of the Length Field

Before configuring a decoder, write down the exact frame format from the protocol specification. Consider the following sample frame:

```text
+----------------+----------------------+------------------+
| magic: 2 bytes | payloadLength: 4 bytes | payload: N bytes |
+----------------+----------------------+------------------+
```

In this example, `payloadLength` counts only the payload bytes, the length field uses big-endian byte order, and the header is 6 bytes long. A frame with a 5-byte payload has a total size of 11 bytes.

You can configure `LengthFieldBasedFrameDecoder` as follows:

```java
int maxFrameLength = 1024 * 1024;

LengthFieldBasedFrameDecoder frameDecoder =
    new LengthFieldBasedFrameDecoder(
        ByteOrder.BIG_ENDIAN,
        maxFrameLength,
        2,      // lengthFieldOffset: magic takes 2 bytes
        4,      // lengthFieldLength: length field takes 4 bytes
        0,      // lengthAdjustment: field counts only payload
        6,      // initialBytesToStrip: strip entire header from output
        true    // failFast: report oversized frame immediately upon detection
    );
```

Netty calculates frame size using the formula:

```text
lengthFieldEndOffset = lengthFieldOffset + lengthFieldLength
frameLength = unadjustedLength + lengthAdjustment + lengthFieldEndOffset
```

With the configuration above, `lengthFieldEndOffset` equals `2 + 4 = 6`. If the length field holds the value 5, `frameLength` equals `5 + 0 + 6 = 11` bytes. The decoder emits a frame only when all 11 bytes are available. `initialBytesToStrip` controls how many bytes are stripped from the output message; it does not participate in calculating the total frame size.

`lengthAdjustment` must reflect the exact definition of the length field in the protocol:

| Meaning of the value in the length field | Adjustment setting with header ending at byte 6 |
| --- | ---: |
| Counts only payload; no trailing fields | `0` |
| Counts the entire frame, including the 6-byte header | `-6` |
| Counts payload, plus a 4-byte checksum after the payload | `4` |

For instance, if the length field contains the total frame size of 11, the formula must evaluate to 11: `11 + (-6) + 6 = 11`. Setting `lengthAdjustment` to 0 in that case causes the decoder to wait for 17 bytes. This is a classic reason why a decoder appears never to finish a frame.

Frequently confused parameters:

- `lengthFieldOffset` is the number of bytes from the start of the frame to the start of the length field. It is not an absolute position inside `ByteBuf`.
- `lengthFieldLength` is the number of bytes used to encode the length. This value must match the protocol, such as 2 or 4 bytes.
- `lengthAdjustment` compensates for bytes that the length value omitted or double-counted relative to Netty's formula.
- `initialBytesToStrip` only removes leading bytes from the output frame. Misconfiguring it can cause downstream handlers to miss the header or lose data, even though the decoder still finds frame boundaries.
- `maxFrameLength` caps the total frame size in bytes, including header bytes counted in `frameLength`. Choose a limit appropriate for the maximum size of the entire frame.

In addition, check byte order and numeric signedness. If the protocol sends big-endian while the decoder reads little-endian, the decoded length can become huge. In custom decoders, `readInt()` returns a signed `int`; if a 4-byte field is defined as an unsigned integer, use `getUnsignedInt()` and keep the result as a `long` until after bounds checking.

## Keeping readerIndex Stable When the Frame Is Incomplete

`readerIndex` is the current read position in `ByteBuf`, and `writerIndex` is the end position of written data. The number of readable bytes is:

```text
readableBytes = writerIndex - readerIndex
```

`read*()` methods consume data and advance `readerIndex`. `get*()` methods read at an absolute index without modifying `readerIndex`. When inspecting a header to decide whether a frame is complete, use `get*()`; advance the read index only after confirming the entire frame is present.

A common mistake is reading the length field with `readInt()`, discovering the payload is incomplete, and returning. The decoder has already consumed 4 bytes of the header. When new data arrives, `readerIndex` no longer points to the start of the frame, so the next parse reads the wrong bytes. The fix is to peek using `getUnsignedInt()` at an offset relative to the current `readerIndex()`.

Example custom decoder for the frame format above:

```java
public final class PayloadDecoder extends ByteToMessageDecoder {
    private static final int HEADER_LENGTH = 6;
    private static final long MAX_PAYLOAD_LENGTH = 1024 * 1024;
    private static final int MAGIC = 0xCAFE;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        // Wait until a full header is available without reading or consuming any bytes.
        if (in.readableBytes() < HEADER_LENGTH) {
            return;
        }

        int frameStart = in.readerIndex();
        int magic = in.getUnsignedShort(frameStart);
        if (magic != MAGIC) {
            throw new CorruptedFrameException("Invalid frame magic");
        }

        // The length field starts right after magic; getUnsignedInt does not move readerIndex.
        long payloadLength = in.getUnsignedInt(frameStart + 2);
        if (payloadLength > MAX_PAYLOAD_LENGTH) {
            throw new TooLongFrameException(
                "Payload length exceeds limit: " + payloadLength);
        }

        long frameLength = HEADER_LENGTH + payloadLength;
        if (in.readableBytes() < frameLength) {
            return;
        }

        // Consume header and payload only after the entire frame is present.
        in.skipBytes(HEADER_LENGTH);
        out.add(in.readRetainedSlice((int) payloadLength));
    }
}
```

The critical detail is that every header read uses an index offset from `in.readerIndex()`, never assuming the frame always sits at buffer index 0. After one frame is processed, `ByteToMessageDecoder` can continue invoking `decode` for the next frame already sitting in the same buffer. Using a fixed absolute index like `getUnsignedInt(2)` works on the first frame yet fails after the previous frame has been consumed.

The decoder advances `readerIndex` only after verifying sufficient header bytes, a valid length value, and the availability of the entire frame. When the frame is incomplete, `return` preserves the read position so the next call re-parses the exact same header. If the header has an invalid magic value or an out-of-bounds length, the decoder must apply an explicit error policy, such as throwing `CorruptedFrameException` or `TooLongFrameException`; returning indefinitely on invalid input makes bugs hard to detect.

`readRetainedSlice()` creates a view that retains a reference to the underlying buffer memory. The handler receiving the message must release the `ByteBuf` after use, typically via `ReferenceCountUtil.release(msg)` or according to the pipeline's ownership rules. If you need an independent copy as output, consider `readBytes()` with its corresponding allocation and copy cost.

## Configuration Mistakes and Tell-Tale Symptoms

| Mistake | Typical symptom | How to check and fix |
| --- | --- | --- |
| Wrong byte order | Decoded length is abnormally huge or jumps wildly on the same packet | Compare wire bytes with `ByteOrder` in the protocol; compute the value manually from a hex dump |
| Wrong offset or width of length field | Decoder misreads magic, flags, or part of payload as length | Count bytes from the start of the frame; verify `lengthFieldOffset` and `lengthFieldLength` |
| Wrong `lengthAdjustment` | Decoder consistently waits for a fixed extra number of bytes, often header or checksum size | Compute `frameLength` using Netty's formula on a known sample frame |
| Confusing `initialBytesToStrip` | Downstream handler misses magic/header or even the start of the payload | Identify which header bytes should remain in output; remember this parameter does not fix total frame length |
| Using signed type for unsigned field | Negative length or wrong value when the highest bit is set | Use `getUnsignedShort()` or `getUnsignedInt()` and check bounds before casting |
| Calling `read*()` before confirming full frame | `readerIndex` shifts after `decode` returns; next call parses from wrong byte | Use `get*()` to peek; consume the buffer only after the frame is complete |
| Using fixed absolute indices | First frame succeeds, subsequent frames fail or wait for wrong sizes | Compute offsets relative to `in.readerIndex() + lengthFieldOffset` |
| Unbounded length | A corrupt value causes the decoder to hold the buffer and wait for huge data | Set `maxFrameLength` or an explicit payload limit before allocating/casting |

If the decoded length is smaller than actual, the decoder may emit a truncated frame and misinterpret the remaining bytes as a new frame. If the length is larger than actual, the decoder keeps waiting. Therefore, observing that a decoder has not emitted a message is insufficient to conclude a timeout should be increased; verify the input bytes and frame length calculation first.

## Diagnostic Procedure at the Pipeline

1. **Write down the wire format.** Record field order, byte counts, byte order, and the exact meaning of the length field. Determine whether the field counts only payload, everything after the length field, or the whole frame.
2. **Capture a hex sample with clear boundaries.** Mark the start of the frame, the position of the length field, and the end of the payload. Do not treat the boundary of a single `channelRead` call as a TCP frame boundary.
3. **Log buffer state at the entry of `decode`.** Log `readerIndex()`, `writerIndex()`, and `readableBytes()`. You can use `get*()` to log the length field value without mutating the buffer.
4. **Compute frame length independently.** For `LengthFieldBasedFrameDecoder`, compute `unadjustedLength + lengthAdjustment + lengthFieldEndOffset`. For custom decoders, sum header, payload, and trailers per specification.
5. **Track `readerIndex` across `decode` calls.** If data is insufficient yet `readerIndex` advances, locate the `read*()` calls executed before the `return` branch.
6. **Check limits and malformed input.** Ensure length does not exceed `maxFrameLength` or payload limits. Verify how invalid magic, negative/invalid lengths, and connection close mid-frame are handled.
7. **Test fragmentation and coalescing.** Send the header in multiple chunks, the payload in multiple chunks, and two consecutive frames in one write. The decoder must handle all three cases properly.

Helpful logs should reveal a sequence like: first call has 4 bytes, header needs 6 bytes so decoder returns with `readerIndex` unchanged; next call has 11 bytes total, payload length is 5, and the frame completes. If logs show a length of hundreds of millions of bytes for a packet only a few dozen bytes long, inspect offset, byte order, and length field interpretation first.

Never add a loop waiting for data inside `decode`, call `Thread.sleep()`, or block the EventLoop waiting for payload. When bytes are insufficient, return immediately; Netty will invoke the decoder again when cumulation receives more data.

## Testing with EmbeddedChannel

`EmbeddedChannel` lets you test decoders without opening a socket. The test below simulates the header arriving first and the payload arriving later. With this configuration, the length field counts only payload, and the decoder strips the 6-byte header from the output message.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.util.CharsetUtil;
import java.nio.ByteOrder;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class FrameDecoderTest {
    @Test
    void waitsForTheRestOfTheFrameWithoutLosingTheHeader() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                ByteOrder.BIG_ENDIAN,
                1024,
                2,
                4,
                0,
                6,
                true));

        try {
            // Only magic and part of the length field: less than the 6-byte header.
            assertFalse(channel.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {(byte) 0xCA, (byte) 0xFE, 0, 0})));
            assertNull(channel.readInbound());

            // Supply the rest of the length field and the payload "hello".
            assertTrue(channel.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {0, 5, 'h', 'e', 'l', 'l', 'o'})));

            ByteBuf payload = channel.readInbound();
            assertNotNull(payload);
            try {
                assertEquals("hello", payload.toString(CharsetUtil.US_ASCII));
            } finally {
                payload.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

This test verifies the decoder emits nothing when receiving only part of the header and emits the exact payload after the remaining bytes arrive. Add cases matching your real protocol: multiple frames in a single write, a single frame split into multiple fragments, zero length if permitted, lengths at the boundary, lengths exceeding the limit, wrong byte order, and invalid headers. For custom decoders, also assert that `readerIndex` stays unchanged after a return due to an incomplete frame.

When testing multiple consecutive frames, verify each message is emitted once and ordering is preserved. This catches fixed-index bugs and over-consumption bugs that single-frame tests often miss.

## When the Connection Closes Before a Frame Completes

If the peer closes the connection while cumulation still holds a partial header or payload, the frame will never complete. This differs from a decoder waiting for data on an open connection. Inspect `channelInactive` logs, remaining byte counts, and the protocol specification. If the application must report an explicit error when the stream ends with a truncated frame, implement appropriate handling in `decodeLast`; never treat remaining partial bytes as a valid frame.

Once resolved, verify three things: the frame length calculation matches the specification and real wire samples; the decoder preserves `readerIndex` in every branch waiting for more data; and tests pass under both fragmented data and multiple frames coalesced into a single write. This ensures downstream handlers receive complete messages in the right order.

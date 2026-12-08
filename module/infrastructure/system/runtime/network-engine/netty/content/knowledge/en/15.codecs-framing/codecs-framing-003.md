# Never Advance readerIndex Without a Complete Frame

## 1. The Problem: TCP Does Not Deliver Complete Messages One by One

Suppose a client sends a message with a **4-byte payload-length header** and UTF-8 data. The client calls `write()` once, but the Netty server may receive the bytes in multiple chunks:

~~~text
One frame on the wire:
+----------------------+----------------------+
| 00 00 00 04          | 50 49 4E 47          |
| length = 4           | "PING"               |
+----------------------+----------------------+

Chunks the server might read:
  channelRead #1: 00 00
  channelRead #2: 00 04 50
  channelRead #3: 49 4E 47
~~~

TCP is a **byte stream**: it guarantees byte ordering within a connection, but **does not preserve boundaries between application write calls**. A single read may contain part of a header, part of a payload, exactly one frame, or multiple concatenated frames.

If a decoder advances `readerIndex` past the header before enough payload bytes arrive, the next decoder invocation will easily misread payload bytes as a new header. One tiny mistake with the read index can corrupt **every subsequent frame on the connection**.

In the **Codecs and Framing** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module, the rule to remember is:

> **When there are not enough bytes for a complete and valid frame, consume zero bytes of that frame: keep readerIndex unchanged before returning control.**

This lesson focuses on this invariant when building a `ByteToMessageDecoder` on Netty 4.x. It connects to designing `ChannelPipeline`, `EventLoop`, `ByteBuf`, reference counting, backpressure, TLS, TCP/UDP, and `EmbeddedChannel` testing.

### Scope of the Invariant

The invariant above applies to the case of **missing bytes for a pending frame** in the presented decoder logic. It does not mean `readerIndex` must remain immutable in every situation:

- **Complete frame:** the decoder is entitled to consume the exact header and payload of that frame.
- **Invalid frame:** the decoder may raise an error and close the channel per protocol, or transition to controlled byte-discarding state.
- **Deliberately stateful decoder:** a state-machine design may consume portions and persist state, though that is a different contract requiring its own correctness proof.
- **ByteToMessageDecoder managing cumulation:** Netty may merge or discard already-read bytes; the absolute readerIndex on the internal buffer can change due to compaction after earlier frames are consumed.

The crucial check in this lesson is that **if the decode method finds insufficient bytes for the frame under examination, it must not accidentally consume part of that frame**.

## 2. ByteBuf Has Two Indices That Directly Affect Framing

A `ByteBuf` maintains two positions:

~~~text
0                    readerIndex       writerIndex           capacity
|--------------------------|-----------------|------------------|
         read bytes            readable bytes    writable space

readableBytes() = writerIndex - readerIndex
~~~

| API | Effect on readerIndex | When to Use |
| --- | --- | --- |
| `readableBytes()` | None | Check whether enough bytes are available |
| `readerIndex()` | None | Get the starting position of the frame |
| `writerIndex()` | None | Determine the end position of valid bytes |
| `getByte(index)` | None | Peek a byte without consuming |
| `getInt(index)` | None | Peek a 4-byte length field |
| `readByte()` | Yes, advances by 1 | Once committed to consuming one byte |
| `readInt()` | Yes, advances by 4 | Once committed to consuming the length field |
| `skipBytes(n)` | Yes, advances by n | Skip bytes already confirmed valid |
| `readRetainedSlice(n)` | Yes, advances by n | Slice a complete payload to emit downstream |
| `markReaderIndex()` | None | Record position for potential rollback |
| `resetReaderIndex()` | May reset | Undo speculative reads |

**Rule:** use `get...()` to **inspect** when you do not yet know whether the frame is complete; only use `read...()` or `skipBytes()` once you have verified all bytes of the frame are present.

### readerIndex Is Not Necessarily Zero

This is a very common indexing mistake:

~~~java
int length = in.getInt(0); // WRONG when the frame starts at readerIndex != 0.
~~~

The decoder may already have consumed one or more frames earlier in the buffer. The next frame begins at the current `in.readerIndex()`, not necessarily at offset 0.

The right way:

~~~java
int start = in.readerIndex();
int length = in.getInt(start);
~~~

Similarly, the number of unread bytes is `in.readableBytes()`, **not** `in.capacity()` or `in.writerIndex()`. Unwritten capacity must never be treated as data received from the network.

## 3. Classic Bug: Reading the Header Before Knowing the Payload Is Complete

Broken decoder example:

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {

    if (in.readableBytes() < 4) {
        return;
    }

    int length = in.readInt(); // Already consumed the 4-byte header!

    if (in.readableBytes() < length) {
        return; // WRONG: header is lost from the readable region.
    }

    out.add(in.readRetainedSlice(length));
}
~~~

On first receiving the full 4-byte header without payload:

~~~text
Before decode:
readerIndex = 0
ByteBuf readable = [00 00 00 04]              length = 4

Calling readInt():
readerIndex = 4
ByteBuf readable = []                         payload incomplete

Return and wait for more bytes:
  next channelRead appends [50 49 4E 47]

Decoder reads the next 4 bytes as length:
  0x50494E47 (bytes of "PING"), NOT a real header.
~~~

The system may report an oversized frame, close the connection, or break protocol synchronization. This is not TCP or Netty "dropping bytes": the decoder moved the pointer in violation of the contract.

**What not to do:** when payload is missing, never simply `return` after `readInt()` hoping ByteToMessageDecoder automatically restores the header. Netty has no idea those 4 bytes your application just read were a speculative peek needing rollback.

## 4. Strategy A: Peek With getInt() Before Consuming

For a **4-byte length prefix + payload** frame, the safe sequence is:

1. Check that **4 header bytes** are available.
2. Peek the length with `getInt(in.readerIndex())`; leave readerIndex unchanged.
3. Verify the length is valid and within limits.
4. Check that **4 + length** bytes are available.
5. **Only once the whole frame is present**, skip the header via `skipBytes(4)` and take the payload via `readRetainedSlice(length)`.
6. Emit the payload down the pipeline and transfer reference ownership downstream.

~~~text
Start of one decode call
            |
            v
readableBytes >= 4 ?
   |               |
  No              Yes
   |               |
 return        getInt(readerIndex) -- peek only
   |               |
   |        valid length?
   |           |          |
   |          No         Yes
   |           |          |
   |         error    readableBytes >= 4 + length ?
   |                       |             |
   |                      No            Yes
   |                       |             |
   +---------------------return      skipBytes(4)
  readerIndex unchanged                  |
                                     readRetainedSlice(length)
                                          |
                                     out.add(payload)
~~~

### Complete Decoder Code for Netty 4.x

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.TooLongFrameException;

import java.util.List;

public final class SafeLengthFrameDecoder
        extends ByteToMessageDecoder {

    private static final int HEADER_SIZE = 4;
    private final int maxPayloadLength;

    public SafeLengthFrameDecoder(int maxPayloadLength) {
        if (maxPayloadLength < 0 ||
                maxPayloadLength > Integer.MAX_VALUE - HEADER_SIZE) {
            throw new IllegalArgumentException("Invalid maxPayloadLength");
        }
        this.maxPayloadLength = maxPayloadLength;
    }

    // Public in this example to unit-test the readerIndex invariant directly.
    // Caller owns the returned ByteBuf and must forward or release it.
    public static ByteBuf tryReadFrame(
            ByteBuf in, int maxPayloadLength) {

        if (in.readableBytes() < HEADER_SIZE) {
            return null; // Incomplete header: consume nothing.
        }

        int start = in.readerIndex();
        int length = in.getInt(start); // Does not change readerIndex.

        if (length < 0) {
            throw new CorruptedFrameException(
                "Negative payload length: " + length);
        }
        if (length > maxPayloadLength) {
            throw new TooLongFrameException(
                "Payload exceeds limit: " + length);
        }

        // Use long to avoid overflow when summing large limits.
        long required = (long) HEADER_SIZE + length;
        if ((long) in.readableBytes() < required) {
            return null; // Incomplete payload: readerIndex stays unchanged.
        }

        // From here, a full valid frame is confirmed.
        in.skipBytes(HEADER_SIZE);
        return in.readRetainedSlice(length);
    }

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        ByteBuf payload = tryReadFrame(in, maxPayloadLength);
        if (payload != null) {
            // Transfer ownership of the retained payload downstream.
            out.add(payload);
        }
    }
}
~~~

Key points:

- `getInt(start)` runs only after verifying `readableBytes() >= 4`.
- `getInt` reads a **big-endian signed int** per the buffer's default byte order. Both ends of the protocol must agree on byte order and length semantics.
- `length < 0` is a corrupted frame; `length > maxPayloadLength` is an oversized frame.
- Required byte count is **header + payload**, not just `length`.
- On every `return null` branch for insufficient data, `readerIndex` is untouched.
- Once enough data is present, `skipBytes(4)` and `readRetainedSlice(length)` consume the exact bytes of **one** frame, leaving bytes of any following frame intact.
- `out.add(payload)` forwards the message down the pipeline; the downstream handler is responsible for consuming/forwarding/releasing per its handler contract.
- The example permits length = 0 as **a valid empty frame**, because a complete 4-byte header forms a frame. If your protocol forbids empty payloads, check and throw an explicit error.

Choosing `readRetainedSlice()` ties to **reference counting**: the output stays valid even as the decoder continues processing, compacting, or releasing cumulation. Never replace it with `readSlice()` and forward downstream unless you can prove the lifetime of the shared backing memory.

### Why Is `while(true)` Not Needed Inside `decode`?

Netty's `ByteToMessageDecoder` handles calling `decode()` repeatedly while the buffer still has data and the decoder makes appropriate progress. The pattern above intentionally processes **one frame per call**. If the input contains two back-to-back frames, Netty can call it again to extract the next frame.

A hand-written `while(true)` loop missing a progress condition can hang the I/O EventLoop. In particular, **never repeatedly emit output without consuming bytes**; Netty checks for cases where a decoder consumes no input yet keeps adding outputs.

## 5. Strategy B: markReaderIndex() and resetReaderIndex()

It is not always convenient to use `get...()` with absolute offsets. When a header consists of multiple variable-length fields, you can **read speculatively and roll back**:

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx,
        ByteBuf in,
        List<Object> out) {

    if (in.readableBytes() < 4) {
        return;
    }

    in.markReaderIndex(); // Mark start of frame.
    int length = in.readInt();

    if (length < 0 || length > MAX_PAYLOAD) {
        throw new CorruptedFrameException(
            "Invalid payload length: " + length);
    }

    if (in.readableBytes() < length) {
        in.resetReaderIndex(); // Restore the 4 header bytes already read.
        return;
    }

    out.add(in.readRetainedSlice(length));
}
~~~

This is a **code skeleton** with `MAX_PAYLOAD` defined by the decoder. When the header is complete but the payload is incomplete, `resetReaderIndex()` restores the exact start of the frame.

### Comparing the Two Approaches

| Criterion | Using getInt() | Using mark/reset |
| --- | --- | --- |
| Incomplete frame | Never moves readerIndex | Speculatively reads then resets readerIndex back |
| Simple, fixed header | Very easy to see correctness | Valid, though more steps |
| Multi-field header | Can use getUnsignedByte/getShort/getInt by offset | Convenient when reading consecutive fields |
| Risk of forgetting rollback | Lower | Higher when there are multiple return branches |
| Exception on bad header | No consumption needed | May have consumed partway before throwing |
| Testing the invariant | Compare readerIndex before/after | Must cover every insufficient-byte return path |

**Preferred choice in this lesson:** for a simple length-prefix header, `getInt(readerIndex)` makes maintaining the invariant easier. For complex headers, `markReaderIndex()/resetReaderIndex()` fits well provided all exit paths are strictly audited.

Do not re-mark the reader index mid-way through a speculative read and then `resetReaderIndex()` to somewhere other than the start of the frame. If multiple marks are needed, save `int start = in.readerIndex()` and restore `in.readerIndex(start)` when data is missing, per buffer contract.

## 6. Conditions You Must Not Skip When Reading a Length Field

### 6.1. Check the Header Before Calling getInt

~~~java
if (in.readableBytes() < 4) {
    return;
}
int length = in.getInt(in.readerIndex());
~~~

Calling `getInt()` when only 1–3 bytes remain can throw `IndexOutOfBoundsException`. The decoder must **wait for more bytes**, never treating normal incomplete data as a protocol error.

### 6.2. Use readableBytes Instead of capacity

~~~java
// Wrong: capacity can exceed the number of bytes received.
if (in.capacity() >= 4 + length) {
    // No proof the payload has actually arrived.
}

// Correct:
if ((long) in.readableBytes() >= 4L + length) {
    // All frame bytes are present in the readable window.
}
~~~

A 16 KiB direct buffer does not mean a 16 KiB frame has arrived. `writerIndex` reflects the valid data limit; `readableBytes()` reflects the unconsumed portion.

### 6.3. Avoid Integer Overflow

~~~java
// Avoid unbounded int addition on untrusted data.
int total = 4 + length;

// Safer:
long required = 4L + (long) length;
~~~

With a signed 4-byte length prefix, negative lengths must be rejected, and oversized lengths must be rejected **before** computing/allocating. If the protocol uses an **unsigned 32-bit** length, `getUnsignedInt()` returns a `long`; check practical limits before casting to `int`.

### 6.4. Does Max Frame Length Include the Header?

If a decoder checks `maxPayloadLength = 1024`, the total frame can reach **1028 bytes** due to the 4-byte header. If security requires limiting the **entire frame** to 1024 bytes, set max payload = 1020 or use whole-frame limit logic accordingly.

Do not use `maxFrameLength` and `maxPayloadLength` interchangeably when they mean different things.

### 6.5. Payload Length Must Match the Encoding

If a string contains Unicode characters, frame length must be computed from the **encoded byte count**, not the Java character count:

~~~java
byte[] utf8 = text.getBytes(StandardCharsets.UTF_8);
int payloadLength = utf8.length;

// Do not substitute text.length() because UTF-8 has multi-byte characters.
~~~

If the length field uses a different endianness, sender and decoder must configure matching `ByteOrder` or read methods. Mismatched endianness can make the decoder see a tiny or huge length and stall indefinitely or reject valid frames.

## 7. Why Can a Single Byte Read Contain Multiple Frames?

Suppose a client sends two frames back-to-back:

~~~text
Frame A: [00 00 00 04][P I N G]
Frame B: [00 00 00 02][O K]

A single channelRead from the socket may receive:
  [00 00 00 04 P I N G 00 00 00 02 O K]
~~~

The decoder must consume exactly **4 + 4 = 8 bytes** for frame A. `readerIndex` then points to the first byte of header B. Netty invokes `decode()` again to extract frame B, regardless of whether the client called write once or twice.

Conversely, if only:

~~~text
[00 00 00 04 P I]
~~~

arrives, the decoder **must not yet consume the 4 header bytes** because the frame is missing two payload bytes. When `N G` arrives later, the combined buffer is sufficient and the decoder consumes the whole frame.

### readerIndex Progression Table in the Decoder

| Data Arrival | Unread Bytes | Decision | readerIndex on Missing-Byte Return |
| --- | --- | --- | --- |
| 1 | `00 00` | Less than 4 header bytes | Unchanged |
| 2 | `00 00 00 04 P I` | Header complete, payload short by 2 | Unchanged |
| 3 | `00 00 00 04 P I N G` | Complete PING frame | Consumes 8 bytes |
| 4 | `00 00 00 02 O K` | Complete OK frame | Consumes 6 bytes |

In practice, Netty may alter cumulation representations and absolute offsets between reads. The table depicts **logical progression**: never lose bytes of an incomplete frame, and never consume bytes of the next frame.

## 8. Directly Unit-Testing the readerIndex Invariant

To verify **the exact condition from this lesson**, do not merely test whether a response is present or absent. You can call the `tryReadFrame()` helper from section 4 with an incomplete payload `ByteBuf` and compare the reader index before and after:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

public final class ReaderIndexInvariantCheck {

    public static void main(String[] args) {
        // Header declares 5-byte payload, but only 2 bytes exist.
        ByteBuf input = Unpooled.buffer();
        input.writeInt(5);
        input.writeByte('A');
        input.writeByte('B');

        try {
            int start = input.readerIndex();

            ByteBuf frame = SafeLengthFrameDecoder.tryReadFrame(
                input, 1024);

            if (frame != null) {
                frame.release();
                throw new AssertionError(
                    "Decoder emitted incomplete frame");
            }
            if (input.readerIndex() != start) {
                throw new AssertionError(
                    "readerIndex changed for incomplete frame");
            }

            // Simulate arrival of remaining bytes.
            input.writeByte('C');
            input.writeByte('D');
            input.writeByte('E');

            frame = SafeLengthFrameDecoder.tryReadFrame(input, 1024);
            if (frame == null) {
                throw new AssertionError("Complete frame not decoded");
            }
            try {
                if (frame.readableBytes() != 5) {
                    throw new AssertionError("Wrong payload size");
                }
            } finally {
                frame.release();
            }

            if (input.readableBytes() != 0) {
                throw new AssertionError("Frame bytes not fully consumed");
            }
        } finally {
            input.release();
        }
    }
}
~~~

This snippet runs with Java and Netty 4.x without needing a network socket. It checks that:

- The helper **emits no frame** when only part of the payload is present.
- `readerIndex` **remains unchanged** on the missing-bytes branch.
- Once full data arrives, the helper emits exactly one payload and consumes the full frame.
- The test releases both the original buffer and the retained slice it took ownership of.

### Why Not Read the Payload From input After Releasing frame?

`readRetainedSlice()` creates a view sharing memory with `input` and holding a valid reference per Netty's model. The test must release everything it owns. **Do not treat a live Java variable reference as proof that a buffer is still alive.** If `input` was handed into a pipeline, the test must not release it a second time.

## 9. EmbeddedChannel to Test Split and Coalesced TCP Reads

`EmbeddedChannel` simulates event flow through a pipeline in memory. It is especially well-suited for testing inputs split across multiple `writeInbound()` calls and multiple concatenated frames.

The example below uses `SafeLengthFrameDecoder` from section 4. Input sequence:

~~~text
Call 1: [00 00]
Call 2: [00 04][P I]
Call 3: [N G][00 00 00 02][O K]

After call 1: no frame.
After call 2: still no frame.
After call 3: receive "PING" and "OK" in order.
~~~

### Test Checking Output ByteBuf Ownership

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;

import java.nio.charset.StandardCharsets;

public final class FragmentedFramesCheck {

    private static void assertPayload(
            EmbeddedChannel ch, String expected) {

        ByteBuf payload = ch.readInbound();
        if (payload == null) {
            throw new AssertionError("Missing frame: " + expected);
        }

        try {
            String actual =
                payload.toString(StandardCharsets.US_ASCII);
            if (!expected.equals(actual)) {
                throw new AssertionError(
                    "Expected " + expected + ", got " + actual);
            }
        } finally {
            // readInbound() transfers output ownership to the test.
            payload.release();
        }
    }

    public static void main(String[] args) {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SafeLengthFrameDecoder(1024));

        try {
            boolean emitted = ch.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 0}));

            if (emitted || ch.readInbound() != null) {
                throw new AssertionError("Incomplete header decoded");
            }

            emitted = ch.writeInbound(
                Unpooled.wrappedBuffer(
                    new byte[] {0, 4, 'P', 'I'}));

            if (emitted || ch.readInbound() != null) {
                throw new AssertionError("Incomplete payload decoded");
            }

            // Completes PING and brings the entire second frame in one inbound call.
            ch.writeInbound(Unpooled.wrappedBuffer(new byte[] {
                'N', 'G', 0, 0, 0, 2, 'O', 'K'
            }));

            assertPayload(ch, "PING");
            assertPayload(ch, "OK");

            if (ch.readInbound() != null) {
                throw new AssertionError("Unexpected extra frame");
            }

            System.out.println("PASS: fragmented and coalesced TCP frames");
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

**Important:** `EmbeddedChannel` does not open a TCP socket; deliberately splitting input across three calls only proves the decoder works for **possible input fragmentation patterns**. It does not prove the OS will split data into those exact three reads.

When integrated into a real server, `ByteToMessageDecoder` is attached separately to **each child Channel** inside `ChannelInitializer`. It cumulates bytes and maintains internal state, so **never share one decoder instance** across connections.

## 10. Prefer Built-In Decoders Over Custom Ones for Common Protocols

Netty already provides standard framing decoders. For the `[4-byte payload length][payload]` wire format, you can use `LengthFieldBasedFrameDecoder`:

~~~java
pipeline.addLast("frame", new LengthFieldBasedFrameDecoder(
    1028, // maxFrameLength including 4-byte header
    0,    // lengthFieldOffset
    4,    // lengthFieldLength
    0,    // lengthAdjustment
    4     // initialBytesToStrip: strip 4 header bytes
));
~~~

In this configuration:

- Netty's default codec byte order must match the sender.
- `lengthFieldOffset = 0`: the length field begins at byte 0 of the frame.
- `lengthFieldLength = 4`: 4 bytes hold the length.
- `lengthAdjustment = 0`: length measures only the payload after the header.
- `initialBytesToStrip = 4`: output omits the header.
- `maxFrameLength = 1028`: **whole-frame** limit, equivalent to a 1024-byte max payload if there are no extra fields.

A typical TCP pipeline:

~~~java
ch.pipeline()
    .addLast("frame", new LengthFieldBasedFrameDecoder(
        1028, 0, 4, 0, 4))
    .addLast("string",
        new StringDecoder(StandardCharsets.UTF_8))
    .addLast("business", new BusinessHandler());
~~~

`BusinessHandler` is application-defined. `LengthFieldBasedFrameDecoder` already handles waiting for complete frames; you do not need to call `readInt()` in the business handler to extract length.

**Note:** a built-in decoder's policy on oversized frames may include entering a discard state and throwing `TooLongFrameException`. Therefore, do not enforce an invariant that "readerIndex never changes" on **every invalid-frame case**. The lesson's invariant is **never accidentally consume a valid frame merely because bytes are still missing**.

## 11. Delimiter-Based Framing: Finding the End Marker Without Consuming Early

Not every protocol uses a length prefix. A text protocol might use newlines:

~~~text
"PING\n"           one frame
"GET key\n"        one frame
"LINE 1\nLINE 2\n" two frames
~~~

If the input currently has only `"PI"`, it cannot be treated as a complete frame. A simple approach is to **search for the delimiter using getByte()** within the readable window without changing readerIndex:

~~~java
int start = in.readerIndex();
int end = in.writerIndex();
int delimiterIndex = -1;

for (int i = start; i < end; i++) {
    if (in.getByte(i) == (byte) '\n') {
        delimiterIndex = i;
        break;
    }
}

if (delimiterIndex < 0) {
    // No newline yet: zero bytes consumed.
    // Must also check max line length to prevent unbounded buffering.
    return;
}

// Found a complete frame.
int payloadLength = delimiterIndex - start;
ByteBuf line = in.readRetainedSlice(payloadLength);
in.skipBytes(1); // Skip '\n'.
out.add(line);
~~~

This is an **illustrative pattern**, omitting line-length checks, CRLF handling, oversize discarding, and error paths. If input is heavily fragmented, re-scanning from the beginning on every read increases repeated work, so optimized decoders usually track scan position or use built-in classes.

Prefer Netty's built-in codecs:

| Protocol | Typically Suitable Decoder |
| --- | --- |
| Lines terminated by LF/CRLF | `LineBasedFrameDecoder` |
| Arbitrary delimiter, e.g., `\0` | `DelimiterBasedFrameDecoder` |
| Header with fixed length field | `LengthFieldBasedFrameDecoder` |
| Fixed-size frames | `FixedLengthFrameDecoder` |
| Custom multi-stage variable-length format | Custom `ByteToMessageDecoder` |

Regardless of codec choice, set **size limits**. A client could intentionally withhold delimiters or declare huge payloads to pin large amounts of bytes in cumulation.

### When Is mark/reset Appropriate for Delimiters?

You can mark the start of the frame and scan forward until newline; if not found, reset. However, scanning with `getByte()` expresses intent more clearly when finding a delimiter. Remember to handle CRLF if the protocol treats `\r\n` as a single delimiter.

## 12. Multi-Stage Headers: Watch the Pointer on Every Branch

A protocol might include:

~~~text
[magic 2B][version 1B][flags 1B][length 4B][payload N bytes]
       2 + 1 + 1 + 4 = 8-byte fixed header
~~~

A decoder can check the fixed header first:

~~~java
final int headerSize = 8;

if (in.readableBytes() < headerSize) {
    return;
}

int start = in.readerIndex();
int magic = in.getUnsignedShort(start);
short version = in.getUnsignedByte(start + 2);
short flags = in.getUnsignedByte(start + 3);
int length = in.getInt(start + 4);

if (magic != EXPECTED_MAGIC || version != SUPPORTED_VERSION) {
    throw new CorruptedFrameException("Invalid protocol header");
}
if (length < 0 || length > MAX_PAYLOAD) {
    throw new TooLongFrameException("Invalid payload length");
}
if ((long) in.readableBytes() < headerSize + (long) length) {
    return; // Preserve readerIndex at the start of the frame.
}

in.skipBytes(headerSize);
out.add(in.readRetainedSlice(length));
~~~

This is a code skeleton; the constants belong to the application's protocol. `getUnsignedShort/getUnsignedByte/getInt` inspect the header without altering readerIndex. If the payload is incomplete, the entire header **remains intact** for the decoder to re-read when new bytes arrive.

If the header contains variable-length fields (such as varints), you usually need a parser capable of **peeking and rolling back the entire frame** or a formal state machine. Never reset only the last 4 bytes and lose the leading magic/version/flags.

## 13. How Does ByteToMessageDecoder Store Incomplete Bytes?

`ByteToMessageDecoder` does not require handlers to manually stitch bytes across `channelRead` calls. It maintains a **cumulation ByteBuf** for bytes received but not yet decoded completely.

~~~text
Network delivers:
  read #1: [00 00]
  read #2: [00 04 P I]
  read #3: [N G]

ByteToMessageDecoder cumulation:
  after #1: [00 00]                  -> decode: return, no consume
  after #2: [00 00 00 04 P I]        -> decode: return, no consume
  after #3: [00 00 00 04 P I N G]    -> decode: emit "PING"
~~~

Netty offers cumulation strategies such as:

- `MERGE_CUMULATOR`: merges new bytes by writing into the cumulation buffer, potentially triggering copies or allocations.
- `COMPOSITE_CUMULATOR`: can use `CompositeByteBuf` to logically join regions, reducing some copying while increasing component count.

**Neither strategy knows your application protocol.** The decoder must still decide how many bytes form a frame, and consume only when valid conditions are met.

### Decoders Should Not Be @Sharable

`ByteToMessageDecoder` holds cumulation and per-connection stream state. **Never share a single instance across multiple channels** like a stateless sharable handler.

Correct example for a TCP server:

~~~java
bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
            .addLast("framing", new SafeLengthFrameDecoder(1024))
            .addLast("business", new BusinessHandler());
    }
});
~~~

Each `initChannel()` creates a new decoder. Even if multiple clients share one `EventLoop`, they still have **separate cumulations** without mixing bytes between connections A and B.

## 14. Connection Closed Mid-Frame: How to Handle It?

Suppose a client declares a 1,000-byte payload, sends only 200 bytes, and then closes the connection. There are two separate questions:

1. **Should the incomplete payload be emitted to the business handler?** For protocols requiring intact frames, **no**.
2. **Should a truncated frame error be reported?** It depends on the protocol spec and logging/metrics policy. For length-prefixed request/response protocols, this is usually a framing error.

When a channel becomes inactive, `ByteToMessageDecoder` runs end-of-stream decoding; subclasses can override `decodeLast()` to check whether partial bytes remain.

An illustrative policy:

~~~java
@Override
protected void decodeLast(
        ChannelHandlerContext ctx, ByteBuf in, List<Object> out)
        throws Exception {

    // Attempt to process if remaining bytes form a valid frame.
    decode(ctx, in, out);

    if (in.isReadable()) {
        // If undecoded bytes remain, treat as a truncated frame.
        throw new CorruptedFrameException(
            "Connection closed with an incomplete frame");
    }
}
~~~

This is optional for `SafeLengthFrameDecoder` in section 4, not a universal rule for every protocol. When multiple complete frames sit back-to-back at close time, an implementation may need to decode repeatedly with progress or rely on appropriate `decodeLast` invocation; avoid infinite loops and follow `ByteToMessageDecoder`'s cleanup/cumulation conventions.

**Important:** never manually release `in` managed by `ByteToMessageDecoder`; the framework manages the cumulation buffer per its contract. If a decoder holds a separate `ByteBuf` outside cumulation (for example, a retained view in a field), it must clean up that reference when the handler is removed or the channel closes.

### TCP Half-Close

One side of TCP may stop sending while still keeping its receive direction open. If the server permits half-closure, determine whether closing the **read side** signals frame completion or not. Do not emit an incomplete frame merely because FIN arrived when payload is missing; error/cancel/close behavior depends on the protocol.

## 15. Error Branches and Invalid Data: Different From Insufficient Bytes

Distinguish three conditions:

| Condition | Appropriate Handling |
| --- | --- |
| Header/payload incomplete, received bytes valid so far | Consume nothing; wait for more bytes |
| Negative length, bad magic header, unsupported version | Emit protocol error; usually close connection |
| Length exceeds safety limit | Reject/discard frame in a controlled manner; avoid unbounded retention or allocation |

A frame with length = 1 GiB must not make the server silently hold the socket waiting for 1 GiB just because "no complete frame is present yet". Validate **whether length is valid and permitted** right after the full header arrives.

For invalid frames, the application must choose a policy:

- **Fail-fast and close channel:** simple, usually appropriate when frame boundaries cannot be trusted after an error.
- **Discard oversize frame:** only when the decoder/protocol has clear state to determine how many bytes to skip; may need to consume bytes even without the full payload.
- **Report error and continue:** only when the protocol allows reliable resynchronization.

The invariant "keep readerIndex unchanged when a valid frame is incomplete" **does not forbid** a decoder from intentionally discarding bytes as part of a defensive protocol policy.

### exceptionCaught Must Have a Clear Policy

~~~java
@Override
public void exceptionCaught(
        ChannelHandlerContext ctx, Throwable cause) {
    // Example: close on framing error. Log lightly, avoid dumping sensitive payloads.
    ctx.close();
}
~~~

Place this code in the appropriate pipeline handler. Depending on Netty and the decoder type, errors may be wrapped in `DecoderException`; never catch all exceptions and silently ignore them, as that allows a client to keep sending data after framing has lost synchronization.

## 16. Reference Counting When Emitting a Complete Frame

In the example, the decoder uses:

~~~java
in.skipBytes(4);
ByteBuf payload = in.readRetainedSlice(length);
out.add(payload);
~~~

Ownership:

~~~text
ByteToMessageDecoder holds cumulation ByteBuf
          |
          +-- readRetainedSlice(payloadLength)
          |          |
          |          v
          |     retained output view
          |          |
          +-- out.add(payload)  --> downstream owns reference
          |
          +-- Netty continues managing/releasing decoder cumulation
~~~

If replaced with `readSlice(length)` without retaining on output emission, downstream handlers may access an already-freed buffer after cumulation is cleaned up.

### In the Downstream Handler

A handler:

~~~java
final class PayloadHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf payload) {

        String request = payload.toString(StandardCharsets.UTF_8);
        handleRequest(ctx, request);

        // SimpleChannelInboundHandler auto-releases input ByteBuf
        // by default after the callback finishes.
    }
}
~~~

`handleRequest(...)` is an application function. With default `SimpleChannelInboundHandler<ByteBuf>`, do not release `payload` manually inside the callback unless there is an explicit extra reference reason.

If passing the payload to an async worker, you must `retain()`/copy according to ownership:

~~~java
ByteBuf retained = payload.retainedDuplicate();

try {
    businessExecutor.execute(() -> {
        try {
            processRetainedPayload(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    retained.release();
    ctx.close();
}
~~~

This is a code skeleton; `businessExecutor` and `processRetainedPayload()` belong to the application. The executor rejection branch must release the untransferred reference. If the client disconnects before the worker finishes, the worker remains responsible for releasing its own reference.

## 17. Never Block the EventLoop Waiting for More Bytes

An incorrect way to handle an incomplete frame:

~~~java
// WRONG: waiting for data via blocking sleep inside decode().
while (in.readableBytes() < expectedBytes) {
    Thread.sleep(10);
}
~~~

This causes multiple problems:

- `ByteToMessageDecoder.decode()` typically runs on the I/O `EventLoop`. Blocking that thread stalls all other connections on it.
- New bytes need the event loop to keep reading the socket to enter cumulation; waiting inside the decoder can prevent new data from **ever being added**.
- CPU and latency suffer; timer callbacks, write completions, and TLS handshakes are also delayed.

**Correct way:** when data is insufficient, **return immediately**. Netty invokes the decoder again when new inbound bytes arrive. Do not spin up timers to "retry decode" continuously while simply waiting for part of a frame.

### What If a Peer Intentionally Sends Very Slowly?

Do not block to wait, yet do not let a client pin cumulation forever either. You need:

- Length/max frame byte limits.
- Idle/read timeouts or a dedicated deadline for an in-progress frame.
- Connection limits and a total memory budget.
- Backpressure/admission control when backends are overloaded.
- Metrics for connections waiting on frames, cumulation sizes, timeouts, and invalid frames.

`IdleStateHandler` detects a connection with no read activity, but **a client steadily sending 1 byte** can evade a reader idle timeout. If you need to cap **total time to complete a frame**, build a per-frame deadline rather than relying solely on idle timeouts.

## 18. Do TLS, UDP, and Transports Change the Invariant?

### TLS

For TCP with TLS, the pipeline is typically:

~~~text
TCP ciphertext
    -> SslHandler (TLS decryption)
    -> LengthFieldBasedFrameDecoder / custom decoder
    -> PayloadHandler

Outbound:
PayloadEncoder
    -> SslHandler (TLS encryption)
    -> TCP ciphertext
~~~

Beneath TLS, data can fragment across multiple records. Downstream of `SslHandler`, application framing must still wait for a complete **plaintext frame**. Do not treat TLS record boundaries as application message boundaries unless the protocol defines them that way.

While the TLS handshake is in progress, TCP `Channel.isActive()` does not mean a valid application stream exists yet. Track `SslHandler.handshakeFuture()` and handle handshake failures.

### UDP

UDP transmits **datagrams**, not a byte stream like TCP. One `DatagramPacket` represents a datagram delivered by the transport to the application, though that datagram can still contain an internal header/payload structure requiring inspection.

For UDP:

- If a datagram holds only part of an application-level message, **you cannot simply return to wait for more bytes on the same ByteBuf like TCP**; you need an application-level fragmentation/reassembly design (message ID, fragment index, timeouts, memory limits, deduplication).
- DatagramPacket/content are reference-counted and must be released or transferred properly.
- Length fields inside a datagram must be validated against the byte length **within that datagram**, unless the protocol defines application fragmentation.

### NIO, epoll, kqueue

Different transports may produce reads of varying sizes, yet **TCP remains a byte stream**. A correct decoder must never depend on a transport usually returning a complete frame per read.

## 19. Backpressure and Memory Impact When Frames Are Incomplete

The invariant of preserving `readerIndex` when a frame is incomplete prevents data loss, yet also means cumulation **must retain already-received bytes**. With thousands of connections stalled mid-frame, retained memory can grow large.

Example: 10,000 connections, each waiting on a frame up to 64 KiB and having received 32 KiB:

\[
10,000 \times 32 \,\text{KiB} \approx 312.5 \,\text{MiB}
\]

This is only the pending payload volume, before counting headers, metadata, buffer allocators, TLS, worker queues, or outbound responses.

Therefore design for:

| Mechanism | Purpose |
| --- | --- |
| `maxFrameLength` / max payload length | Cap bytes per single frame |
| Frame assembly deadline | Prevent a client from holding incomplete bytes too long |
| Connection / in-flight limits | Cap total number of pending states |
| `Channel.isWritable()` and outbound watermarks | Observe pending outbound write pressure |
| Conditional `setAutoRead(false)` | Pause reading more bytes when system is overloaded |
| Cumulation/timeout/memory metrics | Detect abnormal data retention trends |

`Channel.isWritable()` is an outbound signal and **does not directly reflect** inbound cumulation size. Separate metrics are needed to spot many clients sending partial frames.

Do not set `setAutoRead(false)` and forget to re-enable it; that can leave an incomplete frame permanently stalled. Backpressure requires explicit read-recovery logic and deadlines.

## 20. Essential Test Matrix

| Input / Scenario | Expected Result |
| --- | --- |
| First 0–3 bytes of 4-byte header | No frame emitted; readerIndex unchanged |
| Complete header, payload short by 1 byte | No frame emitted; readerIndex unchanged |
| Exact header + payload | Emits exactly one frame, consumes exact bytes |
| Two back-to-back frames in one inbound call | Emits two frames in order |
| Header split into 1 + 1 + 2 bytes | Does not emit early; decodes properly in the end |
| Payload split into many tiny fragments | Fragments never mistaken for messages |
| length = 0 (if permitted by protocol) | Emits empty frame without wedging decoder |
| Negative length | Protocol error, never used for allocation |
| Length exceeding limit | Rejected before retaining large data |
| Length near Integer.MAX_VALUE | No overflow on header + length addition |
| Header endianness mismatch | Caught by validation/limits |
| Multi-byte UTF-8 Unicode | Header uses byte length, not character count |
| Incomplete frame then client closes | Partial payload not emitted; cleanup and error per policy |
| `readRetainedSlice()` output | Usable downstream and properly released |
| Business handler offloads to worker | Retain/copy; release on success/failure/reject/close |
| 10,000 connections sending slow frames | Deadlines, memory limits, and backpressure hold |
| TLS before framing | Decoder receives only application plaintext |
| UDP datagram with missing payload | Reject or app-level reassembly, never wait like TCP |

### Testing Decoder Quality Over Real Sockets

After unit testing with `EmbeddedChannel`, integration tests against a real Netty server should:

1. Bind the TCP server to loopback with an OS-assigned ephemeral port (e.g., `127.0.0.1:0`).
2. Have a client send header/payload byte-by-byte with controlled pauses between sends.
3. Send two coalesced frames and verify response order.
4. Close the connection mid-frame and verify cleanup per policy.
5. Open many connections with large/slow payloads to verify memory budgets and timeouts.
6. Test with TLS and the actual transport if production uses them.

**Never design tests assuming** "if the client calls write three times, the server will definitely get three channelRead calls." TCP and the OS may coalesce or split at any time; tests must assert **decoded results**, not arbitrary socket read boundaries.

## 21. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `readInt()` before verifying full payload | readerIndex skips header then returns, losing sync | Use `getInt(readerIndex)` or mark/reset |
| Checking `capacity()` instead of `readableBytes()` | Unreceived region treated as payload | Check the readable window |
| Checking `readableBytes() >= length` forgetting header | Reads payload early or wrong bytes | Account for header + payload before consuming |
| Using `getInt(0)` for every frame | Re-reads old frame's length | Always start at `readerIndex()` |
| Unbounded header length | Infinite byte retention or OOM | Validate min/max and overflow |
| Not checking negative length | Index errors, invalid allocation sizes | Reject invalid frames |
| Confusing character count with UTF-8 byte length | Misaligned message boundaries | Compute byte length after encoding |
| Using `readSlice()` downstream without retaining | Output invalidated when cumulation is released | Use `readRetainedSlice()` or copy |
| Manually releasing decoder's `in` buffer | Double release or corrupted cumulation | Let ByteToMessageDecoder manage it |
| Sharing one decoder instance across channels | Mixed state/cumulation | Create per-channel in initializer |
| Using a while loop waiting for socket bytes inside decode | Blocks EventLoop; potential deadlock | Return immediately, wait for next inbound event |
| Emitting output without consuming bytes | Infinite loop / DecoderException | Every emitted frame must make progress |
| Attaching `SslHandler` in wrong order | Decoder sees ciphertext instead of plaintext | SSL before framing on inbound |
| Treating ReaderIdle as frame deadline | Slow-dripping client evades idle timeout | Add total frame completion deadline |
| Ignoring `channelInactive()` while holding custom buffers | Retained view leak | Clean up ownership on close/handlerRemoved |
| Testing only single complete frames | Misses fragmentation bugs | Test partial header/payload, multi-frame, malformed |
| Treating UDP like a TCP byte stream | Broken reassembly | Design for datagram/fragment protocol |

## 22. Reasoning Exercises

**Scenario:** A Netty server uses a 4-byte little-endian header, UTF-8 payload, max 4096 bytes. A client sends the header in two chunks, then half the payload arrives and stops. Meanwhile, the server handles thousands of other connections on the same `EventLoopGroup`.

1. **When only the first two header bytes arrive, what should happen to `readerIndex`?** Leave it unchanged. There is not enough data yet to read the length.
2. **When the header is readable but payload is missing, can you call `readInt()` and return?** No, unless you called `markReaderIndex()` and accurately reset back to the start of the frame. Using `getInt(readerIndex)` in the agreed byte order is safer.
3. **If the header is little-endian but the decoder defaults to big-endian, what can happen?** Length is misinterpreted, leading to false rejections or waiting for far too many bytes. Byte order must be configured consistently.
4. **When length = 4096, how many bytes must be available before consuming?** At least 4100 bytes: 4 header + 4096 payload, assuming no trailer in the protocol.
5. **Should you call `Thread.sleep()` inside decode to wait for the remaining half payload?** No. Yield back to the EventLoop; Netty will invoke it again when more bytes arrive.
6. **If a client sends 1 byte every few seconds to evade idle timeouts, what measures help?** Total deadline per frame, buffer limits, connection quotas—not just a reader-idle timer.
7. **If the input already holds two frames, should a custom decoder extract one frame or loop to extract all?** It can process one frame per call and let ByteToMessageDecoder loop while progress is made; or use a tightly guarded loop avoiding non-advancing iterations.
8. **If payload is emitted via unretained `readSlice()`, what failure can occur?** Downstream accesses backing memory whose reference count dropped to zero when cumulation was cleaned up. Use a retained slice or copy when transferring ownership.
9. **If a frame travels over TLS, can TLS record boundaries serve as application frames?** No, unless the application protocol explicitly defines it so. The decoder must receive plaintext from SSL and perform its own framing.
10. **When a TCP connection closes with an incomplete frame, should remaining bytes be emitted as a request?** Usually no for length-prefix protocols; handle the truncated frame and clean up resources per policy.
11. **If two channels share one EventLoop, can they share one ByteToMessageDecoder instance?** No. Cumulation and state must be per-channel.
12. **Is a unit test that only checks the decoder returns null on missing bytes sufficient?** No. It must verify readerIndex remained unchanged, the frame decodes properly once remaining bytes arrive, and subsequent frames stay aligned.

### Checklist When Writing a New Decoder

- [ ] Understand the exact wire format, length field, endianness, and payload byte length.
- [ ] Check that the full header is present before inspecting length.
- [ ] Validate negative/oversized/overflowing length before waiting for payload.
- [ ] For an incomplete valid frame, preserve `readerIndex` before returning.
- [ ] Consume header and payload only after confirming the full frame is available.
- [ ] Never consume bytes of the next frame, even when two arrive in one read.
- [ ] Emit retained outputs and manage ownership; never manually release cumulation.
- [ ] Never block the I/O EventLoop or poll waiting for socket bytes.
- [ ] Cap frame/connection/memory; enforce deadlines for very slow clients.
- [ ] Create a separate decoder instance per channel.
- [ ] Prefer `LengthFieldBasedFrameDecoder` or built-in decoders when appropriate.
- [ ] Test incomplete header/payload, multi-frame, malformed length, and mid-frame close.
- [ ] Add real socket/TLS tests for behavior outside `EmbeddedChannel`.

**Takeaway:** For a length-prefix TCP decoder, **when bytes are insufficient, never consume any part of the frame**. *Peek ahead* with `getInt(readerIndex)`, or read speculatively and `resetReaderIndex()`, check that **header + payload** are complete, and only then call `skipBytes()` and `readRetainedSlice()`. This small invariant keeps the decoder synchronized when TCP splits or coalesces data, preventing dropped frames, misparsing, ByteBuf leaks, and EventLoop stalls.

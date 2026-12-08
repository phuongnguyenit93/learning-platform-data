# Byte Order, Variable-Length Integers, and Character Encoding

In a network protocol, bytes only carry meaning when **both ends agree on how to decode them**. For example, `01 00 00 00` represents 16,777,216 when read as big-endian but 1 when read as little-endian. The number 300 takes four bytes in fixed32 format, yet only two bytes as an unsigned VarInt. The string `"đ"` is one Java `char` yet two bytes in UTF-8. Even a minor mismatch in **byte order**, **VarInt**, or **charset** is enough to desynchronize client and server parsers.

This lesson belongs to the **ByteBuf** chapter of module `RUNTIME_NETWORK_ENGINE_NETTY`. This knowledge supports building asynchronous Netty clients and servers, reading fields cleanly from `ByteBuf`, structuring `ChannelPipeline` and codecs for TCP/UDP, managing reference counting, backpressure, TLS, `EmbeddedChannel` testing, and never blocking the `EventLoop`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **big-endian** and **little-endian** when reading/writing fixed-width numeric fields with `ByteBuf`.
2. Understand, encode, and decode **unsigned base-128 VarInt32**, including when the prefix is split across multiple TCP reads.
3. Explain **ZigZag** encoding for signed integers and distinguish it from unsigned VarInt and two's complement.
4. Distinguish **UTF-8 byte count**, UTF-16 code units (`String.length()`), and Unicode code points.
5. Define a `[VarInt payloadLength][UTF-8 payload]` protocol with strict limits to prevent overflow, overlong continuations, and charset errors.
6. Implement a matching `ByteToMessageDecoder` and `MessageToByteEncoder` and install them into a TCP `ChannelPipeline`.
7. Write `EmbeddedChannel` tests verifying raw hex, byte order, VarInt, Unicode, split frames, and coalesced frames.
8. Control `ByteBuf` lifecycles, resource bounds, timeouts, and backpressure.

**Prerequisites:** Core Java, bitwise operators (`&`, `|`, `<<`, `>>>`), Java NIO, `ByteBuf` `readerIndex`/`writerIndex`, TCP as a byte stream, and `ChannelPipeline`. Examples use Netty 4.x and JUnit 5.

## 2. Specify the Wire Format Before Coding

A correct parser can only be written after the on-wire format is precisely specified:

| Decision | Choice illustrated in this lesson |
| --- | --- |
| Fixed-width numeric fields | Big-endian per network byte order |
| Variable-length integers | Unsigned base-128 VarInt, little-endian in 7-bit groups |
| VarInt32 value range | 0 to `2^32 - 1`, at most 5 bytes |
| Negative numbers | ZigZag + VarInt if specified by the *protocol* |
| Text encoding | UTF-8 |
| Text length | **UTF-8 byte count**, not character count |
| Application framing | `[VarInt length][N-byte UTF-8 payload]` |
| Maximum payload size | 65,536 bytes |
| Charset errors | Report error; do not silently substitute corrupt bytes |
| Insufficient data | Preserve read state, wait for next I/O turn |
| Malformed data | Reject frame and handle Channel per policy |

There is no one-to-one correspondence among client `write()` calls, server `channelRead()` calls, and complete frames. TCP can **split one frame across multiple reads** or **coalesce multiple frames into a single read**.

~~~mermaid
flowchart LR
    Text["Application String"] --> UTF8["Encode UTF-8"]
    UTF8 --> Size["Count UTF-8 bytes"]
    Size --> Varint["Encode length as VarInt"]
    Varint --> Frame["VarInt prefix + payload"]
    Numeric["Fixed-width numeric fields"] --> Order["Apply byte order"]
    Order --> Frame
    Frame --> TCP["ByteBuf → TCP socket"]
~~~

## 3. Byte Order: Big-Endian vs. Little-Endian

A multi-byte numeric value must specify its transmission byte order. Take `0x01020304`:

~~~text
32-bit value: 0x01020304

Big-endian:    01 02 03 04
               ^        ^
             MSB       LSB

Little-endian: 04 03 02 01
               ^        ^
             LSB       MSB
~~~

Big-endian transmits the most significant byte first; little-endian transmits the least significant byte first. In classic IP protocols, **network byte order** is big-endian; however, a custom application protocol may choose little-endian as long as both sides agree.

| Bytes | Big-endian UInt32 | Little-endian UInt32 |
| --- | ---: | ---: |
| `00 00 00 01` | 1 | 16,777,216 |
| `01 00 00 00` | 16,777,216 | 1 |
| `01 02 03 04` | 16,909,060 | 67,305,985 |

**Signedness differs from byte order.** For the same four bytes `FF FF FF FF`, `readInt()` returns `-1` as a Java signed `int`, whereas `readUnsignedInt()` returns `4,294,967,295L`. Byte order does not determine whether a number is interpreted as signed or unsigned.

### 3.1. ByteBuf Supports Both Orders

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

public final class EndianExample {
    public static void main(String[] args) {
        ByteBuf buf = Unpooled.buffer(8);
        try {
            buf.writeInt(0x01020304);      // BE: 01 02 03 04
            buf.writeIntLE(0x01020304);    // LE: 04 03 02 01

            for (int i = 0; i < buf.writerIndex(); i++) {
                System.out.printf("%02X ", buf.getUnsignedByte(i));
            }
            // 01 02 03 04 04 03 02 01
            System.out.println();

            int a = buf.readInt();
            int b = buf.readIntLE();
            System.out.println(a == b); // true
        } finally {
            buf.release();
        }
    }
}
~~~

`getUnsignedByte(index)` does not change `readerIndex`. Conversely, `readInt()` and `readIntLE()` consume four bytes in their respective byte orders. `writeInt()` and `writeIntLE()` advance `writerIndex` by four.

| Data type | Big-endian | Little-endian |
| --- | --- | --- |
| 16-bit signed | `writeShort`, `readShort` | `writeShortLE`, `readShortLE` |
| 16-bit unsigned | `writeShort`, `readUnsignedShort` | `writeShortLE`, `readUnsignedShortLE` |
| 32-bit | `writeInt`, `readInt` | `writeIntLE`, `readIntLE` |
| 64-bit | `writeLong`, `readLong` | `writeLongLE`, `readLongLE` |

When a protocol contains multiple numeric fields, each field needs its own contract. Never assume a little-endian CPU implies a TCP protocol should transmit little-endian.

### 3.2. An Easy Mistake with Length Prefixes

~~~text
Client intends to send length = 1.
Client writeIntLE(1): 01 00 00 00.

Server readInt():     0x01000000 = 16,777,216
~~~

A server can misread a gigantic length, hold incoming data in buffers, or reject the frame. To troubleshoot, **compare raw hex of the header**, verify the format's endianness, and check length bounds before allocating memory.

## 4. Unsigned VarInt: Variable-Length Integers

A base-128 **unsigned VarInt** (LEB128-style) splits a value into **7-bit** groups:

- The lower seven bits (`0x7F`) of each byte carry part of the value.
- The high bit (`0x80`) is the **continuation bit**: 1 means more bytes follow; 0 means this is the final byte.
- The least significant 7-bit group is transmitted first.

~~~text
One VarInt byte:

   bit: 7 6 5 4 3 2 1 0
        C d d d d d d d

   C = 1: more bytes follow
   C = 0: end of VarInt
   d = 7 data bits
~~~

**VarInt is not simply `readIntLE` with fewer bytes.** It carries continuation bits and variable byte lengths. Simply calling something "VarInt" is also ambiguous: protobuf unsigned VarInt, signed LEB128, ZigZag+VarInt, and other variants do not share identical contracts.

### 4.1. Example: 300 Encoded as `AC 02`

The number 300 equals `44 + 2 × 128`.

~~~text
Low group:   44 = 0x2C  → more bytes → 0xAC
High group:   2 = 0x02  → end        → 0x02

Wire: AC 02

Decode:
  (AC & 7F) + ((02 & 7F) << 7)
  = 44 + 256
  = 300
~~~

| Unsigned value | VarInt hex | Byte count |
| --- | --- | ---: |
| 0 | `00` | 1 |
| 1 | `01` | 1 |
| 127 | `7F` | 1 |
| 128 | `80 01` | 2 |
| 300 | `AC 02` | 2 |
| 16,383 | `FF 7F` | 2 |
| 16,384 | `80 80 01` | 3 |
| 65,536 | `80 80 04` | 3 |
| `2^32 − 1` | `FF FF FF FF 0F` | 5 |

UInt32 VarInt requires **at most five bytes**. In the fifth byte, only the lower four bits may carry payload bits; a continuation bit or higher bits must be rejected. UInt64 VarInt can take up to ten bytes; never use a UInt32 decoder for UInt64.

### 4.2. Encoding UInt32 into ByteBuf

Java lacks a standalone unsigned `int` primitive, so `long` is used to represent the full UInt32 range.

~~~java
import io.netty.buffer.ByteBuf;

public final class VarintWire {
    public static final int MAX_UTF8_BYTES = 64 * 1024;

    private VarintWire() {}

    public static void writeUnsigned32(ByteBuf out, long value) {
        if (value < 0L || value > 0xFFFF_FFFFL) {
            throw new IllegalArgumentException(
                "Outside UInt32: " + value);
        }

        while ((value & ~0x7FL) != 0) {
            out.writeByte(((int) value & 0x7F) | 0x80);
            value >>>= 7;
        }
        out.writeByte((int) value);
    }
}
~~~

Each `writeByte` advances `writerIndex` by one byte. If the client sends a VarInt **length**, check the max length before sending; if the server reads a VarInt, validate the max length before accepting the body.

### 4.3. VarInt Inputs to Guard Against

| Bytes | Meaning | Policy |
| --- | --- | --- |
| `80` | Continuation set, next byte not arrived | Preserve input, wait for more |
| `AC` | First part of 300 | Wait for byte `02` |
| `80 80 80 80 80` | Fifth byte still sets continuation | VarInt32 error |
| `FF FF FF FF 1F` | Value exceeds UInt32 | Overflow error |
| `FF FF FF FF 0F` | Valid UInt32, yet huge | Reject as payload length if above limit |
| `80 00` | Non-minimal encoding of 0 | Define a **canonical encoding policy** |

**Non-canonical VarInt:** The bytes `80 00` decode to 0 in a permissive decoder, whereas a wire protocol requiring canonical form may need to reject them. This matters when bytes are signed, hashed, compared directly, or used in authentication; the decoder below illustrates a policy that **permits redundant forms while still blocking overflow**. Minimal-length checks can be added if the protocol requires them.

## 5. Negative Numbers, Two's Complement, and ZigZag

If you take a negative 32-bit two's-complement integer and encode it as an unsigned VarInt, its bit pattern is huge. Some protocols (such as protobuf `int32` fields) also sign-extend negatives, causing negative values to consume **10 bytes**.

**ZigZag** maps signed integers to unsigned integers so small negative numbers stay close to 0:

| Signed int | ZigZag unsigned | VarInt hex |
| --- | ---: | --- |
| 0 | 0 | `00` |
| −1 | 1 | `01` |
| 1 | 2 | `02` |
| −2 | 3 | `03` |
| 2 | 4 | `04` |
| −3 | 5 | `05` |
| 3 | 6 | `06` |

~~~java
static long zigZagEncode32(int value) {
    int bits = (value << 1) ^ (value >> 31);
    return Integer.toUnsignedLong(bits);
}

static int zigZagDecode32(int encodedBits) {
    return (encodedBits >>> 1) ^ -(encodedBits & 1);
}
~~~

**Important limitation:** Do not blindly apply ZigZag to every signed VarInt. In protobuf, `sint32` uses ZigZag while `uint32` does not; `int32` follows a different encoding rule for negatives. Length fields are always non-negative in the protocol we are designing, so they are encoded as **unsigned VarInt32**, not ZigZag.

## 6. String.length() Is Not the UTF-8 Byte Count

Java `String` uses **UTF-16 code units** to represent Unicode text. `String.length()` counts code units—neither Unicode code points nor UTF-8 encoded bytes.

| String | `String.length()` | Unicode code points | UTF-8 bytes |
| --- | ---: | ---: | ---: |
| `"A"` | 1 | 1 | 1 |
| `"đ"` | 1 | 1 | 2 |
| `"ế"` | 1 | 1 | 3 |
| `"🚀"` | 2 | 1 | 4 |
| `"Ađ🚀"` | 4 | 3 | 7 |

For instance, `🚀` is one code point yet requires two UTF-16 code units (a surrogate pair) and four UTF-8 bytes. If the client sends `String.length() == 4` as the length prefix for `"Ađ🚀"`, the server expects the wrong payload byte count (when it should be 7), misaligning the stream.

~~~java
import java.nio.charset.StandardCharsets;

String text = "Ađ🚀";
int javaLength = text.length(); // 4 UTF-16 code units
int codePoints = text.codePointCount(0, text.length()); // 3
byte[] encoded = text.getBytes(StandardCharsets.UTF_8);
int wireLength = encoded.length; // 7 UTF-8 bytes
~~~

**Use only `wireLength` for byte-length-prefixed frames.** Never substitute code-point counts or UTF-16 code-unit counts for payload length.

### 6.1. Charset Must Be Specified Explicitly

~~~java
// Do not design a wire format relying on platform default charset:
byte[] platformDependent = text.getBytes();

// Explicitly specify in the protocol:
byte[] utf8Bytes = text.getBytes(StandardCharsets.UTF_8);
~~~

UTF-8 uses a variable number of bytes per code point. US-ASCII covers only 7-bit ASCII, while UTF-16LE and UTF-16BE specify byte order per code unit. **The byte order of a numeric header does not dictate the payload's charset**: a frame can pair a big-endian header with a UTF-8 payload.

### 6.2. Normalization and Two Visually Identical Strings

`"é"` can be encoded as U+00E9 (UTF-8: `C3 A9`), or letter `e` (U+0065) plus combining acute accent (U+0301), whose UTF-8 bytes are `65 CC 81`. Both render almost identically yet differ in bytes and may fail `String.equals`.

If a protocol uses text as identifiers, usernames, digitally signed payloads, or authentication inputs, specify Unicode normalization (NFC/NFKC, etc.) at the **appropriate application/protocol layer**. Never silently rewrite text inside a low-level decoder without specification; normalization changes byte lengths and signature digests.

## 7. Corrupt UTF-8: Report Error or Replace Characters?

Not every byte sequence is valid UTF-8. For example, `C3 28` is invalid because `C3` expects a continuation byte whereas `28` is not a continuation byte.

Convenience encode/decode APIs sometimes substitute corrupt data with a replacement character. That may suit text display, yet **should not be the default** for tokens, signed requests, keys, or byte-exact protocols.

### 7.1. Strict UTF-8 Decoder

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(ByteBuffer bytes)
        throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(bytes).toString();
}
~~~

Only invoke the strict decoder after **the entire frame payload is present**. If TCP only delivered half of a multi-byte code point, decoding prematurely will falsely flag partial bytes as invalid UTF-8.

### 7.2. Strict UTF-8 Encoder

A Java `String` can contain an unpaired surrogate. For protocols demanding strict Unicode, use `CharsetEncoder` with `REPORT` instead of assuming `getBytes(UTF_8)` always throws on invalid strings.

~~~java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static ByteBuffer encodeUtf8Strict(String text)
        throws CharacterCodingException {
    return StandardCharsets.UTF_8.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .encode(CharBuffer.wrap(text));
}
~~~

**BOM:** UTF-8 does not need a byte order mark. If a client sends leading bytes `EF BB BF`, define in the protocol whether they count as content, supported metadata, or forbidden input. Never strip a BOM blindly, as doing so alters byte lengths and signed bytes.

## 8. Hands-On Protocol: VarInt Length + UTF-8 Payload

Let us build a simple protocol with this format:

~~~text
+-------------------------+-----------------------------+
| Unsigned VarInt32 N     | N-byte UTF-8 payload        |
| Prefix 1..5 bytes       | 0..65536 bytes              |
+-------------------------+-----------------------------+

N is the payload byteLength, EXCLUDING the prefix.
N = 0 permits an empty string.
N <= 65536.
UTF-8 without BOM, strict malformed-input policy.
~~~

Wire examples:

~~~text
"PING":   04 | 50 49 4E 47

"đ":      02 | C4 91

"Ađ🚀":   07 | 41 C4 91 F0 9F 9A 80

300-byte payload:
          AC 02 | [300 bytes]
~~~

From just the two bytes `AC 02`, the decoder knows the payload length is 300. Still, it **must not emit a message** to the business handler until all 300 subsequent bytes arrive.

~~~mermaid
sequenceDiagram
    participant Client as TCP client
    participant Loop as EventLoop
    participant Frame as VarInt frame decoder
    participant App as Business handler
    Client->>Loop: Send prefix and initial payload bytes
    Loop->>Frame: channelRead(ByteBuf #1)
    Note over Frame: Prefix complete or partial,<br/>payload still incomplete
    Frame-->>Loop: Return without blocking
    Client->>Loop: Send remaining payload bytes
    Loop->>Frame: channelRead(ByteBuf #2)
    Frame->>App: channelRead(complete String)
    Note over App: Only processes once full<br/>frame and valid UTF-8 arrive
~~~

## 9. Writing VarintUtf8FrameDecoder with ByteToMessageDecoder

`ByteToMessageDecoder` retains insufficient bytes across `channelRead` calls. Therefore our decoder never calls `sleep()` or spawns threads waiting for bytes. When prefix or payload is short, it **returns immediately without modifying `readerIndex`**.

The decoder does:

1. Peek up to five bytes via `getUnsignedByte` (without advancing `readerIndex`).
2. Reject excess bits in the fifth byte and overlong continuations.
3. Accumulate length in a `long` to avoid UInt32 values turning into negative signed `int`s.
4. Enforce `MAX_UTF8_BYTES` before decoding the payload.
5. Once sufficient bytes exist, run the strict UTF-8 decoder, and only then call `skipBytes` and `out.add(String)`.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.List;

public final class VarintUtf8FrameDecoder extends ByteToMessageDecoder {

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {

        int start = in.readerIndex();
        int available = in.readableBytes();
        long length = 0L;

        for (int i = 0; i < 5; i++) {
            if (available <= i) {
                // Prefix incomplete; do not advance readerIndex.
                return;
            }

            int b = in.getUnsignedByte(start + i);
            if (i == 4 && (b & 0xF0) != 0) {
                throw new CorruptedFrameException(
                    "VarInt32 overflow or overlong continuation");
            }

            length |= ((long) (b & 0x7F)) << (7 * i);

            if ((b & 0x80) != 0) {
                continue;
            }

            if (length > VarintWire.MAX_UTF8_BYTES) {
                throw new CorruptedFrameException(
                    "Payload too large: " + length);
            }

            int prefixBytes = i + 1;
            int bodyBytes = (int) length;

            if (available - prefixBytes < bodyBytes) {
                // Have header, but payload is incomplete.
                return;
            }

            ByteBuffer view = in.nioBuffer(
                start + prefixBytes, bodyBytes);

            final String decoded;
            try {
                decoded = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(view)
                    .toString();
            } catch (CharacterCodingException invalidText) {
                throw new CorruptedFrameException(
                    "Invalid UTF-8 payload", invalidText);
            }

            in.skipBytes(prefixBytes + bodyBytes);
            out.add(decoded);
            return; // Netty will process the next frame if data remains.
        }

        throw new CorruptedFrameException(
            "VarInt32 longer than five bytes");
    }
}
~~~

### 9.1. Why Not Read Directly with readUnsignedByte?

If you read the first byte `AC` and `02` has not arrived yet, a naive decoder loses track of the initial offset and does not know where to resume. Here `getUnsignedByte(start + i)` **does not advance `readerIndex`**, so when the prefix is incomplete, all bytes remain intact in `ByteToMessageDecoder`'s cumulation buffer. Only once **both header and payload are complete** do we call `skipBytes`.

### 9.2. How the Decoder Behaves on Different Inputs

| Available bytes | Behavior |
| --- | --- |
| `80` | Waits for next prefix byte |
| `AC 02` | Knows length=300, no payload yet; waits |
| `AC 02` + 100 bytes | Waits for remaining 200 bytes |
| `04 50 49 4E 47` | Emits `"PING"` |
| `02 C4` | Knows length=2, has only one byte of `"đ"`; waits |
| `02 C4 91` | Emits `"đ"` |
| `02 C3 28` | Throws error on malformed UTF-8 |
| `80 80 80 80 80` | Error: continuation beyond five bytes |
| `FF FF FF FF 0F` | Valid UInt32, yet length exceeds 65,536 so rejected |

**Limitation of this demo decoder:** Non-canonical VarInts like `80 00` are accepted since their decoded value is valid. If the wire protocol mandates minimal-length encoding, add a canonical representation check. Framing/malformed-input errors should typically close the Channel per policy because the stream may have lost synchronization.

**Performance note:** `in.nioBuffer(...)` may create a shared-memory view or copy depending on the `ByteBuf` implementation; never assume every case is zero-copy. This implementation prioritizes semantic clarity and strict UTF-8 checking. Any post-profiling optimizations must preserve byte-level tests.

## 10. Writing VarintUtf8FrameEncoder

The outbound path must **encode the text first before measuring byte length**:

1. Use strict UTF-8 `CharsetEncoder`.
2. Measure `payload.remaining()`: the encoded byte count.
3. Validate bounds.
4. Write the unsigned VarInt length and the payload bytes.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.MessageToByteEncoder;

import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public final class VarintUtf8FrameEncoder
        extends MessageToByteEncoder<String> {

    @Override
    protected void encode(
            ChannelHandlerContext ctx, String text, ByteBuf out) {
        final ByteBuffer payload;
        try {
            payload = StandardCharsets.UTF_8.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .encode(CharBuffer.wrap(text));
        } catch (CharacterCodingException invalidText) {
            throw new EncoderException(
                "Cannot encode text as UTF-8", invalidText);
        }

        int size = payload.remaining();
        if (size > VarintWire.MAX_UTF8_BYTES) {
            throw new EncoderException(
                "UTF-8 body exceeds limit: " + size);
        }

        VarintWire.writeUnsigned32(out, size);
        out.writeBytes(payload);
    }
}
~~~

`payload.remaining()` counts **UTF-8 bytes**, not `String.length()`. When `ByteBuf.writeBytes(ByteBuffer)` executes, `writerIndex` advances by the exact bytes written. The encoder does not call `flip()` on `ByteBuf` because `ByteBuf` maintains separate `readerIndex` and `writerIndex`.

**Comparison with fixed32 framing:** Replacing `VarintWire.writeUnsigned32(out, size)` with `out.writeInt(size)` changes the wire header into a fixed four-byte field. Client and server must **update their decoders together**. `LengthFieldPrepender(4)` also produces a fixed-width length prefix, not equivalent to VarInt.

## 11. Installing the Codec into a TCP ChannelPipeline

A sample server can configure the pipeline as follows:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class VarintEchoServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("decode", new VarintUtf8FrameDecoder())
                            .addLast("encode", new VarintUtf8FrameEncoder())
                            .addLast("business",
                                new SimpleChannelInboundHandler<String>() {
                                    @Override
                                    protected void channelRead0(
                                            ChannelHandlerContext ctx,
                                            String request) {
                                        ctx.writeAndFlush("ACK:" + request)
                                            .addListener(
                                                ChannelFutureListener
                                                    .CLOSE_ON_FAILURE);
                                    }

                                    @Override
                                    public void exceptionCaught(
                                            ChannelHandlerContext ctx,
                                            Throwable cause) {
                                        // Demo: close Channel on protocol error.
                                        cause.printStackTrace();
                                        ctx.close();
                                    }
                                });
                    }
                });

            Channel server = bootstrap.bind("127.0.0.1", 9000)
                .sync().channel(); // Wait on main, never block EventLoop.
            System.out.println("VarInt echo at 127.0.0.1:9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

**Inbound:** TCP bytes → `VarintUtf8FrameDecoder` → `String` → business handler.

**Outbound from business:** `ctx.writeAndFlush("ACK:" + request)` → `VarintUtf8FrameEncoder` (closer to HEAD than business) → byte frame → socket.

Do not use netcat typing `PING` and pressing Enter to test this protocol: netcat typically sends plain text/newline bytes **without inserting a VarInt prefix**. Use a client running the matching encoder or `EmbeddedChannel` tests.

### 11.1. Do TLS and UDP Change the Rules?

- For TCP/TLS, place `SslHandler` near HEAD, before the application decoder so ciphertext is decrypted into plaintext; outbound data from the application encoder flows through `SslHandler` before the socket. TCP `channelActive` does not guarantee the TLS handshake has finished.
- For UDP, `NioDatagramChannel` normally receives a `DatagramPacket` holding a `ByteBuf` content and sender/recipient metadata. Do not attach a `ByteToMessageDecoder` expecting TCP `ByteBuf` messages directly onto a UDP pipeline expecting it to receive `DatagramPacket` automatically; use a datagram-aware adapter/decoder.
- For Unix domain **streams**, VarInt framing still works cleanly because the transport remains a byte stream, even though the Channel/address types differ from TCP.

## 12. Byte-Level Testing with EmbeddedChannel

`EmbeddedChannel` lets you inject fragmented or coalesced bytes and inspect outbound bytes. This confirms the decoder never treats one `channelRead` as one request and the encoder always uses UTF-8 byte lengths.

### 12.1. JUnit 5: VarInt, Endianness, Framing, and Unicode

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class VarintUtf8CodecTest {

    private static EmbeddedChannel channel() {
        return new EmbeddedChannel(
            new VarintUtf8FrameDecoder(),
            new VarintUtf8FrameEncoder());
    }

    private static ByteBuf bytes(int... octets) {
        ByteBuf b = Unpooled.buffer(octets.length);
        for (int octet : octets) {
            b.writeByte(octet);
        }
        return b;
    }

    @Test
    void varintEncodingUsesExpectedOctets() {
        ByteBuf b = Unpooled.buffer(16);
        try {
            VarintWire.writeUnsigned32(b, 300);
            VarintWire.writeUnsigned32(b, 16384);

            assertEquals(0xAC, b.readUnsignedByte());
            assertEquals(0x02, b.readUnsignedByte());
            assertEquals(0x80, b.readUnsignedByte());
            assertEquals(0x80, b.readUnsignedByte());
            assertEquals(0x01, b.readUnsignedByte());
            assertEquals(0, b.readableBytes());
        } finally {
            b.release();
        }
    }

    @Test
    void endianEncodingChangesRawBytes() {
        ByteBuf b = Unpooled.buffer(8);
        try {
            b.writeInt(0x01020304);
            b.writeIntLE(0x01020304);
            assertEquals(0x01, b.getUnsignedByte(0));
            assertEquals(0x04, b.getUnsignedByte(3));
            assertEquals(0x04, b.getUnsignedByte(4));
            assertEquals(0x01, b.getUnsignedByte(7));

            assertEquals(0x01020304, b.readInt());
            assertEquals(0x01020304, b.readIntLE());
        } finally {
            b.release();
        }
    }

    @Test
    void utf8PayloadCanBeSplitAcrossReads() {
        EmbeddedChannel ch = channel();
        try {
            // "đ" = C4 91, payload length = 2.
            assertFalse(ch.writeInbound(bytes(0x02, 0xC4)));
            assertNull(ch.readInbound());

            assertTrue(ch.writeInbound(bytes(0x91)));
            assertEquals("đ", ch.readInbound());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void twoFramesInOneInputProduceTwoStrings() {
        EmbeddedChannel ch = channel();
        try {
            ByteBuf combined = Unpooled.buffer();
            combined.writeByte(4).writeBytes(
                "PING".getBytes(StandardCharsets.UTF_8));
            combined.writeByte(2).writeBytes(
                "đ".getBytes(StandardCharsets.UTF_8));

            assertTrue(ch.writeInbound(combined));
            assertEquals("PING", ch.readInbound());
            assertEquals("đ", ch.readInbound());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void outboundLengthMeasuresBytesNotJavaChars() {
        EmbeddedChannel ch = channel();
        try {
            assertTrue(ch.writeOutbound("Ađ🚀"));
            ByteBuf out = ch.readOutbound();
            assertNotNull(out);
            try {
                // A=1, đ=2, 🚀=4 bytes => prefix 07.
                assertEquals(7, out.readUnsignedByte());
                assertEquals(7, out.readableBytes());
                assertEquals("Ađ🚀", out.toString(
                    out.readerIndex(),
                    out.readableBytes(), StandardCharsets.UTF_8));
            } finally {
                out.release();
            }
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void partialTwoByteVarintPreservesFrame() {
        EmbeddedChannel ch = channel();
        try {
            // VarInt 128 = 80 01.
            assertFalse(ch.writeInbound(bytes(0x80)));
            assertNull(ch.readInbound());

            // Full prefix, only one byte of 128-byte payload.
            assertFalse(ch.writeInbound(bytes(0x01, 'A')));
            assertNull(ch.readInbound());

            ByteBuf rest = Unpooled.buffer(127);
            for (int i = 0; i < 127; i++) {
                rest.writeByte('B');
            }
            assertTrue(ch.writeInbound(rest));

            String result = ch.readInbound();
            assertNotNull(result);
            assertEquals(128, result.length()); // ASCII only.
            assertEquals('A', result.charAt(0));
            assertEquals('B', result.charAt(127));
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

### 12.2. Explaining Assertions and Ownership

- `writeInbound(...)` returns `false` when the decoder has not yet added a complete message to the inbound queue; **it does not mean Netty rejected the bytes**.
- VarInt 128 has the two-byte prefix `80 01`. The decoder only emits the frame after receiving all 128 payload bytes.
- A single `ByteBuf` containing two frames can produce **two Strings** in the inbound queue.
- For `"Ađ🚀"`, `String.length() == 4`, yet the outbound prefix must be `07` because UTF-8 uses seven bytes.
- A test reading an outbound `ByteBuf` via `readOutbound()` must call `release()`. An input `ByteBuf` already passed to `writeInbound()` must not be released again by the test.
- `finishAndReleaseAll()` cleans up remaining messages held inside `EmbeddedChannel`, without replacing the release of buffers already pulled out by the test.

### 12.3. Error Cases to Add

| Case | Expectation |
| --- | --- |
| Five consecutive `80` bytes | Reject overly long VarInt32 |
| `FF FF FF FF 1F` | Reject overflow |
| Prefix declaring 65,537-byte payload | Reject immediately once prefix is read, without buffering large payload |
| `02 C3 28` | Reject malformed UTF-8 without replacing characters |
| Java `String` with unpaired surrogate | Strict encoder reports error |
| `80 00` | Per policy: accept or reject non-canonical form |
| Partial prefix then Channel closes | Handle truncated frame/EOF per policy without leaking |
| One complete frame plus one partial frame | Emit the first frame, hold partial bytes for next read |
| Multi-byte Unicode payload | Prefix counts UTF-8 bytes |
| 1,000 small frames on one Channel | Bound total in-flight requests and memory, not just frame size |

If a test expects a thrown exception, use `assertThrows` for the `DecoderException`/`CorruptedFrameException` type matching the specific pipeline. On stream framing errors, production code usually closes the Channel to avoid continuing in a desynchronized state. `EmbeddedChannel` only tests codec logic and propagation; it does not replace integration tests with real sockets or TLS handshakes.

## 13. Security and Load Limits

Correct encoding does not automatically guarantee safe behavior under load. Risks to manage include:

- **Oversized headers or overflow:** limit VarInt32 to at most five bytes, validate the fifth byte, and reject lengths above max.
- **Lingering partial frames:** a client may send a valid length and stop. Enforce timeouts, connection limits, and memory budgets; never wait synchronously.
- **Flood of tiny frames:** capping frames at 65,536 bytes does not bound total pending requests, queue sizes, or CPU usage.
- **Unusual Unicode:** enforce strict decoding, specify normalization, and validate control characters per protocol. Never treat decoded text as implicitly trusted data.
- **Sharing `ByteBuf`:** `ByteToMessageDecoder` manages cumulation; never keep `in` past callbacks or release it arbitrarily. When offloading `ByteBuf` work to another thread, perform bounded copies or explicit retain/release.
- **Outbound backpressure:** `Channel.isWritable()`, `channelWritabilityChanged()`, `WriteBufferWaterMark`, and bounded queues prevent producing replies faster than clients consume them.
- **EventLoop:** never call `Thread.sleep()`, `Future.get()`, or wait loops inside codecs when bytes are missing; return immediately.

`ByteBuf.isWritable()` refers to free space inside a **buffer**, whereas `Channel.isWritable()` refers to the **outbound Channel state**. Never substitute one concept for the other.

## 14. Consistent Byte-Level Debugging Sequence

If a client connects successfully yet the server fails to read requests:

1. Re-read the **wire format specification**: fixed BE/LE fields, unsigned/signed VarInt, charset, BOM, byte length, frame limits.
2. Capture raw hex of one sample frame on both client and server (cap log size, redact secrets). Avoid heavy synchronous logging on the EventLoop.
3. For fixed32, match `writeInt` with `readInt` and `writeIntLE` with `readIntLE`.
4. For VarInt, inspect each byte's continuation bit, max five bytes, UInt32 value, and canonical policy if mandated by the protocol.
5. For Unicode, **encode first and then count bytes**, never use `String.length`.
6. For split TCP, verify the decoder never advances `readerIndex` when prefix or payload is short.
7. For UTF-8 errors, verify `REPORT` vs. `REPLACE` policy instead of blaming the network.
8. Inspect `refCnt`, buffer ownership, queue sizes, timeouts, and business handler speed.
9. Run `EmbeddedChannel` tests for malformed, split/coalesced frames, and Unicode payloads; only then verify over a real transport.

| Symptom | Cause | Fix |
| --- | --- | --- |
| Length 1 decoded as 16,777,216 | BE/LE mismatch | Compare raw header and APIs |
| `ByteBuf` has 2-byte header while decoder expects 4 bytes | VarInt vs. fixed32 mismatch | Align both sides on header format |
| Vietnamese text truncated | Length used Java char count | Use UTF-8 byte length |
| Emoji split into corrupt UTF-8 | Decoded before full frame arrived | Frame first, strict decode afterward |
| Prefix reads forever | No cap on continuation bytes | Reject VarInt longer than five bytes |
| Negative length in Java | Confused UInt32 with signed `int` | Use `long` and validate bounds |
| Memory grows from clients sending partial frames | Missing timeout or connection quota | Apply frame bounds and idle timeout |
| Write future succeeds yet client misreads data | Wrong wire format or charset | Add byte-level regression tests |
| Buffer hits use-after-release | Broken ownership | Audit retain/release paths |

## 15. Practice Exercises

**Exercise A — Endianness.** Write `0x01020304` in BE and LE and predict the eight output bytes. Intentionally read the LE bytes with `readInt()` and explain the resulting integer value.

**Exercise B — Hand-Compute VarInt.** Compute the bytes for 0, 127, 128, 300, 16,383, 16,384, and 65,536. Mark continuation bits and verify against `VarintWire.writeUnsigned32`.

**Exercise C — ZigZag.** Encode and decode ZigZag32 for −3, −2, −1, 0, 1, 2, 3. Why is ZigZag not used for unsigned payload length? Why can protobuf negative `int32` and negative `sint32` produce different encoded byte lengths?

**Exercise D — Unicode.** Measure `length()`, `codePointCount()`, and byte length of `"Ađ🚀"`. Compare `"é"` with `"e"` + combining accent, noting their impact on hex bytes and equality.

**Exercise E — Split Frame.** Send `80` on the first read, `01 41` on the second, and 127 bytes of `42` on the third. Verify the decoder preserves the incomplete prefix and only emits the frame once the full payload arrives.

**Exercise F — Protocol Errors.** Send `02 C3 28` and a six-byte VarInt. Verify the program rejects the frame, never allocates unbounded memory, and closes the Channel according to the defined error policy.

**Exercise G — Switch Framing.** Switch from VarInt prefix to 4-byte fixed32 big-endian. List every place that must change, including encoder, decoder, and tests. Why must you never change only one side?

**Exercise H — Backpressure.** Have a client send thousands of small frames while the backend is slow. Design max in-flight limits, bounded queues, timeouts, and pause/resume policies. Why is a 65,536-byte/frame cap insufficient to protect RAM?

## 16. Codec Review Checklist

- [ ] Define exact byte order for every fixed-width field.
- [ ] Specify VarInt variant, signedness, max byte count, and overflow policy.
- [ ] Define a non-canonical VarInt policy.
- [ ] Length prefix measures **UTF-8 byte count**, not UTF-16 code units.
- [ ] Specify charset, BOM, Unicode normalization, and malformed input handling.
- [ ] Decoder never consumes a partial prefix; returns immediately when bytes are short.
- [ ] Validate length before decoding or allocating large contents.
- [ ] Encoder and decoder share the exact same wire contract and limits.
- [ ] Position encoder properly so outbound `ctx.write` does not bypass it.
- [ ] Manage `ByteBuf`/reference counting cleanly; never retain cumulation arbitrarily.
- [ ] Include tests for boundaries, split/coalesced frames, Unicode, malformed UTF-8, and invalid VarInt.
- [ ] Never block the EventLoop inside decoders or handlers.
- [ ] Enforce timeouts, concurrent request limits, and outbound backpressure.
- [ ] For TLS/UDP, ensure the pipeline uses the right message types and encryption order.

## 17. References

- [Netty ByteBuf API](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html) — `readIntLE`, `readUnsignedInt`, `getUnsignedByte`, `writerIndex`, and `readerIndex`.
- [Netty ByteToMessageDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html) — accumulating incomplete TCP data.
- [Netty MessageToByteEncoder API](https://netty.io/4.1/api/io/netty/handler/codec/MessageToByteEncoder.html) — encoding messages into `ByteBuf`.
- [Netty LengthFieldBasedFrameDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html) — comparison with fixed-width framing.
- [Netty EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — testing codecs.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — `ByteBuf` ownership.
- [Protocol Buffers Encoding Guide](https://protobuf.dev/programming-guides/encoding/) — unsigned base-128 VarInt, ZigZag, and protobuf wire types.
- [Java StandardCharsets API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html) — UTF-8 and standard charsets.
- [Java CharsetDecoder API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/CharsetDecoder.html) — reporting malformed input.
- [Java CharsetEncoder API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/CharsetEncoder.html) — encoding Unicode and handling invalid input.
- [Unicode Standard – Encoding Forms](https://www.unicode.org/versions/latest/core-spec/chapter-3/) — UTF-8, UTF-16, and Unicode code points.

**Conclusion:** Byte order defines how bytes are arranged in **fixed-width numeric fields**; VarInt encodes **integers as 7-bit groups with continuation bits**; and UTF-8 defines the bytes representing characters. A Netty codec is only correct when both ends agree on all three, enforce resource limits, manage `ByteBuf` properly, and verify byte-level behavior with `EmbeddedChannel`. Examples illustrate Netty 4.x concepts and do not replace formal Content QA or integration testing.

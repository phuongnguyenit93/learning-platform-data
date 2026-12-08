# LengthFieldBasedFrameDecoder and Length Field Parameters

In the **Codecs and Framing** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module, TCP provides a **continuous byte stream** without preserving boundaries between sender writes. One write may be split across multiple reads; multiple writes may be coalesced into one read. Consequently, a Netty server needs a **framing** mechanism to know where an application message begins and ends before handing data to a business handler.

A common protocol places a **length field** in the header. This field describes the payload byte count or frame size per protocol convention. Netty provides `LengthFieldBasedFrameDecoder` to cumulate bytes, read the length field, compute the total frame size, wait for complete data, and emit individual complete frames.

The easiest mistake is not constructor syntax, but **the meaning of the length number**. The field may count only the payload, include itself, count the remainder after a prefix, or exclude a trailer such as a checksum. The parameters `lengthFieldOffset`, `lengthFieldLength`, `lengthAdjustment`, and `initialBytesToStrip` must match the wire protocol definition exactly.

> **Formula to remember:** `frameLength = lengthFieldValue + lengthAdjustment + lengthFieldEndOffset`, where `lengthFieldEndOffset = lengthFieldOffset + lengthFieldLength`. This is the total frame length the decoder must wait for before stripping bytes per `initialBytesToStrip`.

This article uses Netty 4.1.x APIs and Java NIO. The goal is to build asynchronous network clients/servers with correct codecs, bound untrusted frames, manage `ByteBuf`s, and prevent a client sending partial data from consuming unbounded memory on the `EventLoop`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why TCP needs framing and why one `channelRead` is not equivalent to one message.
2. Compute `frameLength` from the length field and the four parameters offset/length/adjustment/strip.
3. Choose proper `lengthFieldOffset`, `lengthFieldLength`, `lengthAdjustment`, `initialBytesToStrip`, and `maxFrameLength`.
4. Recognize big-endian/little-endian length fields and field widths supported by Netty.
5. Distinguish payload-only lengths, header-inclusive lengths, post-prefix lengths, and frames with trailers.
6. Understand how the decoder handles fragmented data, oversized frames, and `failFast` mode.
7. Place the decoder in `ChannelPipeline` in the right order relative to other decoders/encoders.
8. Handle ownership of emitted frame `ByteBuf`s, including when downstream retains or offloads them.
9. Test fragmented frames, multiple frames in one read, malformed lengths, and oversized frames with `EmbeddedChannel`.

## 2. Why Does TCP Need Framing?

TCP is a byte-stream protocol. Suppose a client makes three writes:

```text
write("HELLO")
write("WORLD")
write("BYE")
```

The server may receive the data in reads like:

```text
Read 1: "HE"
Read 2: "LLOWOR"
Read 3: "LD BYE"
```

Or all bytes might arrive in a single read. TCP guarantees byte order within a connection, yet **does not preserve message boundaries**. Therefore:

- Never assume one `channelRead(ctx, msg)` corresponds to one client `write`.
- Never parse a header before confirming enough bytes are available.
- Never call `readInt()` on a `ByteBuf` without verifying at least 4 bytes remain.
- Never treat `channelReadComplete()` as the end of a message.
- Frame boundaries must be defined using length-prefix, delimiter, fixed-size frames, or another framing protocol.

### 2.1. Common Framing Styles

| Framing Style | Rule | Example | Key Notes |
| --- | --- | --- | --- |
| Fixed length | Every frame has fixed size | Every record is exactly 64 bytes | Simple, yet can waste space |
| Delimiter-based | Ends with separator char/sequence | Lines terminated by `\n` | Must handle split delimiters and cap length |
| Length-prefixed | Header contains length | `[4-byte length][payload]` | Must validate length before holding/allocating huge data |
| Self-describing protocol | Parser determines structure and end | Some binary protocols with markers/nested fields | Complex decoder, needs explicit state machine |
| Datagram boundary | Each UDP datagram has its own boundary | `DatagramPacket` | Never use TCP stream decoders as if UDP were a byte stream |

`LengthFieldBasedFrameDecoder` solves **length-prefixed frames**. It does not validate business content, decode the full message, or replace magic/version/checksum checks if required by the protocol.

### 2.2. A Typical Length-Prefixed Frame

Suppose a protocol has the layout:

```text
+----------------------+---------------------------+
| Payload length (4 B) | Payload (N bytes)         |
+----------------------+---------------------------+
        big-endian
```

If the length field counts only the payload:

- Header is 4 bytes.
- Payload is N bytes.
- Total frame is `4 + N` bytes.
- The decoder must wait for `4 + N` bytes.
- Once the frame is complete, the 4 length bytes can be stripped so the downstream handler receives only the payload.

Example:

```text
00 00 00 05  48 45 4C 4C 4F
| length = 5 |  H  E  L  L  O
```

This frame is 9 bytes total. The length value is 5, not 9. If the decoder mistakenly treats length as total frame length, it will slice the frame incorrectly.

## 3. Formula for Computing frameLength

This is the most critical part of `LengthFieldBasedFrameDecoder`.

Let:

- `lengthFieldOffset`: number of bytes from the start of the frame to the first byte of the length field.
- `lengthFieldLength`: number of bytes encoding the length field.
- `lengthFieldEndOffset = lengthFieldOffset + lengthFieldLength`: position immediately after the length field, measured from the start of the frame.
- `lengthFieldValue`: numeric value read from the length field.
- `lengthAdjustment`: byte offset added/subtracted to convert the wire length value into the total frame size.
- `frameLength`: total bytes the decoder must gather for one frame, starting from the first byte of the frame.

Netty computes:

```text
frameLength =
    lengthFieldValue
    + lengthAdjustment
    + lengthFieldEndOffset
```

Equivalently:

```text
frameLength =
    lengthFieldValue
    + lengthAdjustment
    + lengthFieldOffset
    + lengthFieldLength
```

**`initialBytesToStrip` does not participate in the frameLength formula.** It only specifies how many leading bytes are stripped from the already-complete frame before passing it downstream.

### 3.1. Example 1 — Length Field Counts Only Payload

Wire format:

```text
[length: 4 bytes][payload: N bytes]
```

Parameters:

| Parameter | Value | Reason |
| --- | ---: | --- |
| `lengthFieldOffset` | 0 | Length field starts at byte 0 of frame |
| `lengthFieldLength` | 4 | Length field is 4 bytes |
| `lengthAdjustment` | 0 | Length value covers only payload, no adjustment needed |
| `initialBytesToStrip` | 4 | Strip length field before passing payload |
| `maxFrameLength` | Per protocol | Covers both 4-byte header and payload |

We get:

```text
lengthFieldEndOffset = 0 + 4 = 4
frameLength = N + 0 + 4 = N + 4
```

Configuration:

```java
new LengthFieldBasedFrameDecoder(
    1024 * 1024, // maxFrameLength
    0,           // lengthFieldOffset
    4,           // lengthFieldLength
    0,           // lengthAdjustment
    4            // initialBytesToStrip
);
```

If the payload is 5 bytes, the decoder waits for 9 bytes and emits the 5-byte payload.

### 3.2. Example 2 — Length Field Includes Itself

Some protocols define length as the **total bytes from the start of the length field to the end of the payload**, meaning the length value already includes the 4-byte length field itself, excluding any preceding prefix.

Wire format:

```text
[length: 4 bytes][payload]
```

If the length field is `L = 4 + payloadLength`, then the total frame is also L. Since the formula adds `lengthFieldEndOffset = 4`, we subtract 4:

| Parameter | Value |
| --- | ---: |
| `lengthFieldOffset` | 0 |
| `lengthFieldLength` | 4 |
| `lengthAdjustment` | -4 |
| `initialBytesToStrip` | 4 |

Calculation:

```text
frameLength = L + (-4) + 4 = L
```

Configuration:

```java
new LengthFieldBasedFrameDecoder(
    1024 * 1024,
    0,
    4,
    -4,
    4
);
```

If the payload is 5 bytes, the length field carries 9; the decoder waits for 9 bytes total, strips the 4 header bytes, and emits the 5-byte payload.

### 3.3. Example 3 — Magic Prefix and Checksum Trailer

Suppose the frame is:

```text
[magic: 2 B][payloadLength: 4 B][payload: N B][CRC: 4 B]
```

The length field counts only the payload, while a 4-byte CRC follows the payload. We have:

| Parameter | Value | Explanation |
| --- | ---: | --- |
| `lengthFieldOffset` | 2 | Skip 2-byte magic to reach length |
| `lengthFieldLength` | 4 | Length field is 4 bytes |
| `lengthAdjustment` | 4 | Add 4-byte CRC trailer |
| `initialBytesToStrip` | 6 | Strip magic + length, emit payload + CRC |
| `maxFrameLength` | Whole-frame limit | Includes magic, length, payload, and CRC |

Calculation:

```text
lengthFieldEndOffset = 2 + 4 = 6
frameLength = N + 4 + 6 = N + 10
```

Configuration:

```java
new LengthFieldBasedFrameDecoder(
    ByteOrder.BIG_ENDIAN,
    1024 * 1024,
    2,
    4,
    4,
    6,
    true
);
```

The decoder only handles framing; it **does not verify magic or CRC automatically**. Because `initialBytesToStrip=6`, downstream handlers receive payload plus the 4-byte CRC. A subsequent handler/decoder must verify magic/CRC on the remaining layout, or use a custom decoder if verification is required before stripping headers.

### 3.4. Example 4 — Prefix Before Length, and Length Includes Length Field

Wire format:

```text
[magic: 2 B][length: 4 B][payload: N B]
```

Suppose length counts **4-byte length + payload**, excluding magic. Then:

```text
lengthFieldOffset = 2
lengthFieldLength = 4
lengthFieldEndOffset = 6
lengthAdjustment = -4

frameLength = (4 + N) - 4 + 6
            = N + 6
```

Configuration:

```java
new LengthFieldBasedFrameDecoder(
    1024 * 1024,
    2,
    4,
    -4,
    6
);
```

This is a very easy case to misconfigure: offset 2 makes `lengthFieldEndOffset` equal to 6, yet because the length value already includes the 4-byte length field, we subtract 4 to get total frame size starting from magic.

### 3.5. Summary Table of Four Length Conventions

| Wire Format | Meaning of Length | Offset | Field Length | Adjustment | Strip |
| --- | --- | ---: | ---: | ---: | ---: |
| `[L4][payload]` | Payload only | 0 | 4 | 0 | 4 |
| `[L4][payload]` | Length + payload | 0 | 4 | -4 | 4 |
| `[magic2][L4][payload][CRC4]` | Payload only | 2 | 4 | +4 | 6 |
| `[magic2][L4][payload]` | Length + payload, excluding magic | 2 | 4 | -4 | 6 |

**Do not memorize adjustment values.** Draw the wire frame, mark the exact bytes counted by length, and apply the formula. If the protocol changes to add trailers, prefixes, or alter length semantics, recalculate parameters and update tests accordingly.

## 4. Constructor Parameter Meanings

Netty 4.1 provides the general constructor:

```java
new LengthFieldBasedFrameDecoder(
    ByteOrder byteOrder,
    int maxFrameLength,
    int lengthFieldOffset,
    int lengthFieldLength,
    int lengthAdjustment,
    int initialBytesToStrip,
    boolean failFast
);
```

There are also overloads defaulting to big-endian and omitting `failFast`. Use the full constructor when the wire protocol requires explicit byte order or error-reporting behavior.

### 4.1. `maxFrameLength`

This is the **total frame length limit** as calculated by the decoder's formula, not just payload length and not total server memory limit.

For frame `[length:4][payload:N]`, if max payload is 64 KiB:

```text
maxFrameLength = 4 + 64 KiB
```

If you set `maxFrameLength=64 KiB` while expecting a full 64 KiB payload, the decoder will reject it because the total frame includes the 4-byte header.

Choose the value based on:

- Published protocol limits.
- Whether headers/trailers count toward total frame size.
- How many concurrent frames may exist.
- Inbound cumulation and auxiliary buffers.
- Aggregate byte limits per Channel and server-wide.
- TLS, business queues, and outbound responses.

**Never set `maxFrameLength` huge just to avoid TooLongFrameException.** Peer-supplied length fields are untrusted input. A client could send a header claiming gigabytes and hold the socket open, forcing the server to wait and retain resources for a long time.

### 4.2. `lengthFieldOffset`

The starting position of the length field, measured from the **start of the frame**, not from the current read offset of a single socket read.

Example:

```text
[magic:2][version:1][flags:1][length:4][payload]
0       2          3       4       8
                            ^
                     lengthFieldOffset = 4
```

In this format, the length field starts at byte offset 4 and is 4 bytes long; `lengthFieldEndOffset=8`. If length counts only payload, adjustment is 0 and total frame size is `8 + payloadLength`.

### 4.3. `lengthFieldLength`

Number of bytes in the length field. Netty 4.1 supports standard widths:

- 1 byte: unsigned 8-bit value.
- 2 bytes: unsigned 16-bit.
- 3 bytes: unsigned 24-bit.
- 4 bytes: unsigned 32-bit as read by the decoder.
- 8 bytes: 64-bit field.

These are **field widths**, not maximum frame byte counts. In real applications, `maxFrameLength` remains the tighter bound preventing oversized frames.

### 4.4. `lengthAdjustment`

Adjusts the read length value into the total frame length. Can be positive, negative, or zero.

Cases:

- **0:** length value equals the number of bytes following the length field; adding `lengthFieldEndOffset` yields total frame size.
- **Negative:** length value already includes part of the header (typically the length field itself), so the double-counted portion must be subtracted.
- **Positive:** there is a trailer or extra bytes not included in the length value that must be added.

Do not set `lengthAdjustment` to `-lengthFieldLength` out of habit. That is only right when the protocol defines length as including the length field itself while excluding any preceding prefix.

### 4.5. `initialBytesToStrip`

Number of bytes stripped from the **start of the complete frame** before emitting downstream.

- `0`: emit entire frame, including magic and length.
- `lengthFieldEndOffset`: commonly strips prefix/header through the end of the length field.
- Smaller value: keeps part of the header for downstream handlers.
- Cannot strip a field in the **middle of a frame** while keeping a preceding prefix; if non-contiguous removal is needed, write a custom decoder or transformation handler.

The strip count must not exceed actual frame length. The decoder waits for the full frame before stripping.

### 4.6. `byteOrder`

Constructors without a byte order parameter default to **big-endian**, matching many binary/network protocols. If the wire format specifies little-endian, pass `ByteOrder.LITTLE_ENDIAN`.

Never infer byte order from the server CPU architecture. Byte order is a **wire contract** that must match between client and server.

### 4.7. `failFast`

Controls **when the decoder fires `TooLongFrameException`** upon detecting a frame exceeding `maxFrameLength`:

- `true`: fail early as soon as the length is read and determined to exceed max.
- `false`: finish discarding the oversized frame first, then fire the error once the entire oversized frame has been skipped.

In both modes, the decoder must still handle the remainder of the oversized frame to avoid misinterpreting its bytes as the next frame. `failFast` **does not mean** one mode closes the connection and the other keeps it open; closing or keeping is the application's pipeline policy.

If the error policy closes the Channel immediately after a `failFast=true` error, discarding the rest has no practical effect on that connection. If keeping the Channel open after an oversized frame, rigorously verify decoder resynchronization and protocol policy; the safe default is usually closing.

## 5. Choosing lengthFieldLength and Byte Order

### 5.1. 1-, 2-, 3-, 4-, or 8-Byte Fields

| Field Length | Bits | Max Wire-Representable Value | Scenario |
| ---: | ---: | ---: | --- |
| 1 byte | 8 | 255 | Very small frames, save header space |
| 2 bytes | 16 | 65,535 | Small/medium messages |
| 3 bytes | 24 | 16,777,215 | Protocols specifying 3-byte headers |
| 4 bytes | 32 | 4,294,967,295 unsigned wire value | Common protocols; practical limits are much lower |
| 8 bytes | 64 | 2^64 - 1 wire representation | Very wide field; app must enforce practical caps |

The decoder takes `maxFrameLength` as a Java `int`, so you cannot accept arbitrarily huge frames just because the wire length field is 8 bytes wide. Pick a field width matching product bounds; **a wider field does not make the application safer**.

### 5.2. Big-Endian and Little-Endian Example

Payload length 5 bytes, 4-byte length field:

```text
Big-endian:    00 00 00 05
Little-endian: 05 00 00 00
```

Big-endian setup:

```java
new LengthFieldBasedFrameDecoder(
    ByteOrder.BIG_ENDIAN,
    1024 * 1024,
    0, 4, 0, 4, true
);
```

Little-endian setup:

```java
new LengthFieldBasedFrameDecoder(
    ByteOrder.LITTLE_ENDIAN,
    1024 * 1024,
    0, 4, 0, 4, true
);
```

If a client sends little-endian while the server uses big-endian, 5 gets interpreted as a huge number, triggering oversized frame errors or waiting for the wrong byte count. Write tests with **explicit byte patterns** rather than only testing a client and server sharing the same library, since both sides could share the same bug.

## 6. Placing LengthFieldBasedFrameDecoder in ChannelPipeline

A common TCP pipeline:

```text
Inbound:
TCP bytes
  → LengthFieldBasedFrameDecoder
  → StringDecoder / Protobuf decoder / custom message decoder
  → BusinessHandler

Outbound:
BusinessHandler
  → StringEncoder / message encoder
  → LengthFieldPrepender
  → TCP socket
```

Pipelines are declared in a specific order. **Inbound travels from head to tail**, while **outbound travels backward from the write-initiating context toward head**. Thus encoders are typically registered before response-producing handlers so outbound writes pass backward through those encoders.

### 6.1. Pipeline Line-Up Example for Binary Length-Prefixed Text

Suppose the request wire format is:

```text
[4-byte big-endian payload length][UTF-8 payload]
```

Pipeline:

```java
ch.pipeline()
    .addLast("frameDecoder",
        new LengthFieldBasedFrameDecoder(
            1024 * 1024,
            0,
            4,
            0,
            4
        ))
    .addLast("stringDecoder",
        new StringDecoder(StandardCharsets.UTF_8))
    .addLast("lengthPrepender",
        new LengthFieldPrepender(4))
    .addLast("stringEncoder",
        new StringEncoder(StandardCharsets.UTF_8))
    .addLast("business", new CommandHandler());
```

- Inbound: frame decoder strips the 4-byte length and emits a payload `ByteBuf`; String decoder converts it into `String`; business handler receives the string.
- Outbound: business handler calls `ctx.writeAndFlush("PONG")`; traversal goes backward through String encoder to produce a ByteBuf, then through LengthFieldPrepender to add the 4-byte length, and finally to the transport.
- `LengthFieldPrepender(4)` prepends payload length by default; it must match the peer decoder's convention.
- If the business handler were improperly placed before the encoder in the pipeline, outbound traversal would bypass the necessary encoder.

### 6.2. `initialBytesToStrip` Determines What Downstream Sees

For `[length:4][payload]`:

- `initialBytesToStrip=4`: downstream sees only the payload.
- `initialBytesToStrip=0`: downstream sees both the length field and payload; the next decoder must handle the header itself.
- `initialBytesToStrip=2`: downstream sees the last 2 bytes of the length field plus payload, usually not desired.

Do not strip bytes merely for handler convenience if it discards data needed for verification or tracing. If you need to keep a message ID/version while removing length, design the frame format and decoder accordingly.

## 7. Complete Example: Netty TCP Server and Java Client

The example below implements a simple protocol:

```text
Request/response:
[4-byte big-endian payload length][UTF-8 text payload]

PING   → PONG
ECHO x → x
Other  → ERR unknown command
```

The server caps max payload at 64 KiB. Since total frame size includes 4 length bytes plus payload, `maxFrameLength` is `4 + 64 KiB`. The server needs no manual header parsing inside the business handler: the decoder handles framing.

### 7.1. Server Code

```java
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
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class LengthPrefixedTextServer {
    private static final int MAX_PAYLOAD = 64 * 1024;
    private static final int LENGTH_FIELD_BYTES = 4;
    private static final int MAX_FRAME =
        LENGTH_FIELD_BYTES + MAX_PAYLOAD;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_FRAME,
                                    0,
                                    LENGTH_FIELD_BYTES,
                                    0,
                                    LENGTH_FIELD_BYTES,
                                    true))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("lengthOut",
                                new LengthFieldPrepender(
                                    LENGTH_FIELD_BYTES))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business", new CommandHandler());
                    }
                })
                .bind("127.0.0.1", 9101)
                .sync() // Wait on main thread, never block EventLoop.
                .channel();

            System.out.println("Listening on 127.0.0.1:9101");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class CommandHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String command) {
            final String response;

            if ("PING".equals(command)) {
                response = "PONG";
            } else if (command.startsWith("ECHO ")) {
                response = command.substring(5);
            } else {
                response = "ERR unknown command";
            }

            ctx.writeAndFlush(response)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Client protocol error: "
                + cause.getClass().getSimpleName());
            ctx.close();
        }
    }
}
```

In the example, `LengthFieldBasedFrameDecoder` is added before `StringDecoder`, so the decoder emits one complete frame each time. `StringEncoder` and `LengthFieldPrepender` are added before the business handler, so outbound writes from business pass through String encoder first and then have the length field prepended.

`SimpleChannelInboundHandler<String>` consumes decoded strings; strings are not reference-counted. If a handler receives `ByteBuf` directly, follow the auto-release/ownership rules of the chosen handler type.

### 7.2. Java Client Sending and Receiving Frames

The client uses `DataOutputStream.writeInt` to write big-endian length and `DataInputStream.readInt` to read response length. This is a simple blocking client illustrating the wire protocol; in an asynchronous app, a Netty client would use a matching pipeline.

```java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class LengthPrefixedTextClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9101);
             DataOutputStream out =
                 new DataOutputStream(socket.getOutputStream());
             DataInputStream in =
                 new DataInputStream(socket.getInputStream())) {

            socket.setSoTimeout(5000);

            for (String command : new String[] {
                    "PING", "ECHO hello", "UNKNOWN"}) {
                byte[] payload = command.getBytes(StandardCharsets.UTF_8);

                out.writeInt(payload.length);
                out.write(payload);
                out.flush();

                int responseLength = in.readInt();
                if (responseLength < 0 || responseLength > 64 * 1024) {
                    throw new IllegalStateException(
                        "Invalid response length: " + responseLength);
                }

                byte[] response = new byte[responseLength];
                in.readFully(response);

                System.out.println(command + " -> "
                    + new String(response, StandardCharsets.UTF_8));
            }
        }
    }
}
```

Expected output:

```text
PING -> PONG
ECHO hello -> hello
UNKNOWN -> ERR unknown command
```

The client must validate length **before allocating the array**. In the example, the server is trusted over loopback, yet the client still validates to demonstrate the principle. `readInt()` may block until 4 bytes arrive; `readFully()` blocks until the full payload arrives or throws EOF/timeout. This reading style is unsuitable for a Netty EventLoop.

## 8. How Does the Decoder Handle Fragmented Data and Multiple Frames?

`LengthFieldBasedFrameDecoder` builds on Netty's byte-to-message decoder mechanism. When a read lacks the full header or body, the decoder **retains cumulation** and waits for more bytes. Once a full frame arrives, it emits that frame and checks whether cumulation holds another frame.

### 8.1. Header Split Across Multiple Reads

Suppose the frame is `[length:4][payload:5]`:

```text
TCP read #1: 00 00
TCP read #2: 00 05 48 45
TCP read #3: 4C 4C 4F

After read #1:
  Less than 4 header bytes → wait.

After read #2:
  Read length = 5,
  but only 2/5 payload bytes present → wait.

After read #3:
  Full payload present → emit frame "HELLO".
```

The business handler receives only complete frames without needing to stitch TCP chunks. This is why framing decoders belong ahead of business handlers.

### 8.2. Multiple Frames in One Read

```text
One TCP read:
[00 00 00 02][H I][00 00 00 03][B Y E]

Decoder emits:
  Frame 1: "HI"
  Frame 2: "BYE"
```

One read can produce multiple messages. Never bundle them all into a single request merely because they arrived together in one inbound `ByteBuf`.

### 8.3. An Incomplete Frame Is Not an Immediate Error

A header with only 2 of 4 bytes arrived can just be **normal TCP segmentation**. The decoder must wait; do not fire `TooLongFrameException` or close the Channel simply because one read had incomplete data.

However, if a client sends a valid header declaring a huge frame and stops sending, the server could hold cumulation and the Channel open for a long time. Therefore combine:

- `maxFrameLength` to bound each frame.
- Read-idle timeouts and an **overall deadline** to bound transmission time.
- Connection count and in-flight byte limits.
- Backpressure so you do not keep reading unboundedly when downstream is overloaded.
- Policies to close connections when frames are truncated or exceed limits.

## 9. Oversized Frames, failFast, and Discarding

When the length field indicates a frame exceeds `maxFrameLength`, the decoder fires `TooLongFrameException`. For example:

```text
maxFrameLength = 1024
length field specifies payload = 5000
frameLength = 4 + 5000 = 5004
```

Netty cannot treat the byte immediately following the header as the start of a new frame, because 5,000 payload bytes of the oversized frame may still be arriving. The decoder enters **discarding** mode to skip the remainder of the offending frame and preserve alignment for subsequent frames if the app chooses to continue.

### 9.1. `failFast=true`

- Once the length is read and determined to exceed max, the decoder fires the error early.
- Remaining bytes of the oversized frame are still handled by the decoder's discard state.
- If the error handler closes the Channel immediately, the connection ends; the decoder does not need to recover for a next frame.

### 9.2. `failFast=false`

- The decoder keeps discarding the rest of the oversized frame.
- The error fires only after the offending frame has been completely discarded.
- This can help when the protocol and app policy want to resynchronize, though a client can keep the connection busy for a long time by trickling the rest very slowly.

**Never use `failFast=false` as DoS protection.** It can delay error reporting until all oversized bytes arrive. You need timeouts, rate limits, and proper closing policies.

### 9.3. Close or Keep Connection Open After TooLongFrameException?

The safe policy is usually to **close the Channel** when a peer sends an oversized frame. You may keep the connection if the protocol explicitly defines recovery, the decoder properly discards the frame, and tests prove subsequent frames parse correctly. However, continuing after size errors often gives clients another chance to burn bandwidth/CPU on huge payloads.

Simple error policy example:

```java
@Override
public void exceptionCaught(
        ChannelHandlerContext ctx, Throwable cause) {
    if (cause instanceof TooLongFrameException) {
        // Frame limit violated: terminate connection.
        ctx.close();
        return;
    }

    ctx.close();
}
```

In production systems, classify exceptions and log metadata, while never sending stack traces or untrusted payloads back to clients.

## 10. A Length Field Does Not Replace Protocol Validation

The decoder knows how to compute frame size; it does not know whether frame contents are valid. After framing, the application may still need to check:

1. **Magic/preamble:** does the frame start with the expected marker?
2. **Version:** is the protocol version supported?
3. **Flags/reserved bits:** are reserved bits zero per spec?
4. **Message type:** is the message type code valid?
5. **Payload schema:** are protobuf/JSON/custom fields valid?
6. **Checksum/MAC:** is data corrupted or tampered with?
7. **Authorization:** is the client permitted to perform the operation?

If a header contains magic before length, `LengthFieldBasedFrameDecoder` can use offset to read length, yet **does not validate magic automatically**. Add a separate decoder/handler to verify it. If magic must be verified before trusting the length field, a custom decoder may be better suited to validate the prefix before accepting the size.

### 10.1. Negative Length, Overflow, and Invalid Data

A length field that cannot resolve to a valid frame length is malformed input. The decoder checks conditions such as negative or out-of-bounds lengths; applications must not sum lengths using `int` while ignoring overflow.

In a custom decoder, use checked arithmetic:

```java
long total = (long) lengthValue
    + lengthAdjustment
    + lengthFieldEndOffset;

if (total < lengthFieldEndOffset
        || total > MAX_FRAME_LENGTH) {
    throw new CorruptedFrameException("Invalid frame length");
}
```

This is a **pattern for custom decoders**; you do not need to repeat this calculation when using `LengthFieldBasedFrameDecoder`. Casting to `long` before adding avoids `int` overflow in custom code. Verify enough length-field bytes exist before reading and never allocate based on an unvalidated value.

### 10.2. Never Trust Client-Supplied Length Fields

A malicious client may send:

- Length 0 even when the protocol requires a minimum payload.
- Negative length or unusual high-bit patterns.
- Huge length to force the server to wait.
- Length smaller than required headers/trailers.
- Valid length whose payload never completes.
- Many rapid tiny frames to exhaust aggregate quotas.

`maxFrameLength` bounds only **one frame**. Also bound total in-flight bytes, request counts, request rates, frame-completion deadlines, and connection counts.

## 11. When Do You Need a Custom Decoder Instead of LengthFieldBasedFrameDecoder?

`LengthFieldBasedFrameDecoder` fits when:

- The length field sits at a fixed offset from the start of the frame.
- Field width is one of the supported sizes.
- Frame size is computed by a linear formula.
- Prefix validation is not needed before reading length.
- Stripping means dropping contiguous leading bytes.

Consider a custom `ByteToMessageDecoder` if:

- Magic/version must be verified **before** trusting length.
- Length uses varint encoding or sits at an offset dependent on another field.
- Frames contain multiple length fields with complex sizing rules.
- Checksums must be verified before emitting messages.
- Stateful decompression or decryption is required.
- Marker-based resynchronization is needed after corrupted data.
- A field in the middle of the frame must be stripped while keeping prefix and suffix.
- Length depends on another field or an algorithm not expressible via a single `lengthAdjustment`.

### 11.1. Minimal Custom Decoder Skeleton

The snippet below only demonstrates waiting for a 4-byte header and reading payload length; production must add bounds checks, overflow checks, exception handling, and malformed-input policies:

```java
public final class SimpleLengthDecoder extends ByteToMessageDecoder {
    private static final int HEADER_BYTES = 4;
    private static final int MAX_PAYLOAD = 64 * 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {
        if (in.readableBytes() < HEADER_BYTES) {
            return; // Wait for full header.
        }

        in.markReaderIndex();
        long length = in.readUnsignedInt();

        if (length > MAX_PAYLOAD) {
            throw new TooLongFrameException(
                "Payload too large: " + length);
        }

        if (in.readableBytes() < length) {
            in.resetReaderIndex(); // Missing body; re-read header next time.
            return;
        }

        out.add(in.readRetainedSlice((int) length));
    }
}
```

Required imports include `ByteBuf`, `ByteToMessageDecoder`, `ChannelHandlerContext`, `TooLongFrameException`, and `List`. `readRetainedSlice` produces a frame view with its own reference ownership; downstream must release the frame per contract. Do not call `release()` again on that same reference after adding it to `out`.

The snippet illustrates the principle rather than replacing a production decoder: it omits checks for zero length, magic/version, checksums, aggregate quotas, deadlines, or mid-frame EOF cases. In a real decoder, handle every state and test fragmented/oversized/truncated frames.

## 12. LengthFieldPrepender on the Outbound Path

If inbound uses `LengthFieldBasedFrameDecoder`, outbound usually needs an encoder to prepend the length prefix. `LengthFieldPrepender` does this for standard conventions.

Example:

```java
pipeline.addLast("lengthOut", new LengthFieldPrepender(4));
pipeline.addLast("stringOut",
    new StringEncoder(StandardCharsets.UTF_8));
pipeline.addLast("business", new CommandHandler());
```

When business calls `ctx.writeAndFlush("PONG")`, outbound traversal runs backward:

```text
CommandHandler
   ↓
StringEncoder: String → payload ByteBuf
   ↓
LengthFieldPrepender: prepend 4-byte payload length
   ↓
Transport
```

Thus, `LengthFieldPrepender` must receive a message type it supports—usually a `ByteBuf` produced by `StringEncoder`. Declared pipeline order must be understood alongside outbound direction.

### 12.1. Do Not Confuse Payload Length With Frame Length

`new LengthFieldPrepender(4)` defaults to prepending the length of the written message. When paired with a peer decoder for `[length:4][payload]` using `lengthAdjustment=0` and `initialBytesToStrip=4`, both directions match.

If the protocol specifies length includes the length field itself or a trailer, configure the matching `LengthFieldPrepender` overload or write a custom encoder. **Never assume every protocol shares the same semantics.**

### 12.2. Outbound Frames Must Also Be Bounded

An encoder can prepend lengths accurately yet cannot prevent responses from exceeding the peer's limits. Business handlers must bound response sizes instead of allocating a huge `ByteBuf` only to fail writing later. Combine response size caps, write-buffer watermarks, and backpressure.

## 13. UDP and Datagram Boundaries

UDP differs from TCP: each received datagram delivers one packet with its own boundary. Netty normally delivers messages as `DatagramPacket`. Therefore, never put `LengthFieldBasedFrameDecoder` on a UDP pipeline as if datagrams were a TCP byte stream.

Still, an application may use a **length field inside a UDP payload** to validate message structure or share a common protocol format. In that case, the decoder must process one complete datagram and verify the length field matches the exact remaining bytes; it must never wait for another datagram to complete a frame.

| Characteristic | TCP | UDP |
| --- | --- | --- |
| Transport message boundaries | None; byte stream | Present; per datagram |
| LengthFieldBasedFrameDecoder | Suitable for splitting frames from stream | Not used as default stream cumulator |
| Split messages | Can span multiple reads | One datagram does not auto-merge into another at UDP layer |
| Oversized messages | Can pin cumulation/connection | Hits datagram/IP path limits and IP fragmentation risks |
| Order / reliability | TCP provides ordered byte stream | UDP does not guarantee delivery or order |

If a protocol runs over both TCP and UDP, define the same length-prefixed wire format clearly while implementing **transport-specific framing** for each.

## 14. Backpressure and Memory When Frames Are Incomplete

A length field may declare a 1 MiB payload. The decoder must hold received bytes until the frame finishes or the Channel closes/errors. A client might send the header first and trickle one byte every few seconds to keep cumulation alive for a long time.

Protections:

- Cap `maxFrameLength`.
- Enforce a frame-completion deadline, not just a read-idle timeout.
- Limit total cumulated bytes and in-flight requests per Channel.
- Use `setAutoRead(false)` coordinated with capacity when downstream overloads; re-enable once capacity frees up.
- Use `isWritable()` and write watermarks for outbound.
- Close connections on malformed/oversized frames per policy.
- Avoid holding small retained slices pinned to large cumulations in business tasks longer than necessary.

**A frame valid in size can still cause DoS via slow transmission.** Size limits and time limits are two distinct layers.

## 15. Testing With EmbeddedChannel

`EmbeddedChannel` lets you test decoders without opening TCP sockets. Test at least four behaviors: fragmented frames, multiple consecutive frames, invalid lengths, and oversized frames.

### 15.1. Testing a Fragmented Frame

For format `[4-byte payload length][payload]`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

import java.nio.charset.StandardCharsets;

EmbeddedChannel ch = new EmbeddedChannel(
    new LengthFieldBasedFrameDecoder(
        1024, 0, 4, 0, 4)
);

try {
    // Only first 2 header bytes: no frame emitted yet.
    ch.writeInbound(Unpooled.wrappedBuffer(
        new byte[] {0, 0}));

    if (ch.readInbound() != null) {
        throw new AssertionError("Frame emitted too early");
    }

    // Rest of header and 2/5 payload bytes.
    ch.writeInbound(Unpooled.wrappedBuffer(
        new byte[] {0, 5, 'H', 'E'}));

    if (ch.readInbound() != null) {
        throw new AssertionError("Incomplete payload emitted");
    }

    // Complete the payload.
    ch.writeInbound(Unpooled.wrappedBuffer(
        new byte[] {'L', 'L', 'O'}));

    ByteBuf frame = ch.readInbound();
    if (frame == null) {
        throw new AssertionError("Missing complete frame");
    }
    try {
        String actual = frame.toString(StandardCharsets.UTF_8);
        if (!"HELLO".equals(actual)) {
            throw new AssertionError("Wrong frame: " + actual);
        }
    } finally {
        frame.release();
    }
} finally {
    ch.finishAndReleaseAll();
}
```

This test shows the decoder emits no message when only part of the header or body has arrived. Once complete, the test owns the buffer returned by `readInbound()` and must release it after checking.

### 15.2. Testing Multiple Frames in One Buffer

Build a buffer containing two consecutive frames:

```java
ByteBuf combined = Unpooled.buffer();
combined.writeInt(2).writeBytes(new byte[] {'H', 'I'});
combined.writeInt(3).writeBytes(new byte[] {'B', 'Y', 'E'});

EmbeddedChannel ch = new EmbeddedChannel(
    new LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4)
);

try {
    ch.writeInbound(combined);

    ByteBuf first = ch.readInbound();
    ByteBuf second = ch.readInbound();
    try {
        if (!"HI".equals(first.toString(StandardCharsets.UTF_8))) {
            throw new AssertionError("Bad first frame");
        }
        if (!"BYE".equals(second.toString(StandardCharsets.UTF_8))) {
            throw new AssertionError("Bad second frame");
        }
    } finally {
        if (first != null) first.release();
        if (second != null) second.release();
    }
} finally {
    ch.finishAndReleaseAll();
}
```

In production test code, add null checks and exception handling for both frames before reading; this snippet assumes both frames are valid. Once `writeInbound` succeeds, the pipeline takes ownership of the input per API; do not release `combined` again in the caller after handing it off.

### 15.3. Testing Oversized Frames

Configure a small `maxFrameLength`, send a header declaring a payload beyond the limit, and verify the decoder emits `TooLongFrameException` per the chosen `failFast` mode.

Exception details may be rethrown by `EmbeddedChannel` from `writeInbound`, or stored and emitted when running tasks/checking exceptions depending on handling path and Netty version. Thus tests should assert the **cause chain/error type** appropriate for the harness rather than relying on fixed console output.

### 15.4. Framing Test Matrix

| Test | Input | Verification Needed |
| --- | --- | --- |
| Fragmented header | 2 bytes then remaining 2 bytes | No frame emitted before full header |
| Fragmented body | Complete header, incomplete body | Decoder retains cumulation, emits nothing |
| Multiple frames | Two frames in one inbound buffer | Emits exact two messages in order |
| Zero length | Header declares zero payload | Accepted or rejected per protocol |
| Length above max | Header declares excessive size | `TooLongFrameException`, proper close/keep policy |
| Strip header | `initialBytesToStrip=4` | Downstream sees payload only |
| Keep header | `initialBytesToStrip=0` | Downstream sees full frame |
| Negative adjustment | Length already includes field | Frame total computed right, not truncated |
| Trailer | Length covers payload + CRC | Decoder waits for trailer per adjustment |
| Little-endian | Little-endian byte pattern | Reads length accurately per `ByteOrder` |
| Mid-frame EOF | Client closes with incomplete body | Partial frame never treated as valid request |
| Slow sender | Trickles bytes after header | Deadline/read timeout frees cumulation |
| Reference count | Frame consumed downstream | Buffer released exactly once |

`EmbeddedChannel` suits testing decoder logic and ownership. To verify real TCP segmentation, timeouts, kernel socket buffers, and slow senders, add integration tests with loopback sockets.

## 16. Common Configuration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming length field always counts payload | Total frame size miscalculated | Read protocol spec, apply formula |
| Forgetting to add `lengthFieldEndOffset` | Decoder waits too few or too many bytes | Compute `offset + fieldLength` |
| Setting `lengthAdjustment=-4` for every 4-byte field | Wrong when length counts only payload or has trailers | Subtract only when length already includes those 4 bytes |
| Setting `maxFrameLength` equal to max payload | Valid max frames rejected due to headers/trailers | Set max to total frame size |
| Thinking `initialBytesToStrip` affects frameLength | Wrong stripping or misparsing | Separate frame calculation from prefix stripping |
| Using little-endian on one side, big-endian on the other | Length becomes huge or tiny | Wire protocol must enforce byte order |
| Thinking one TCP read is one frame | Messages sliced or merged wrongly | Use a framing decoder |
| Treating `channelReadComplete()` as end of frame | Processes early when frame is incomplete | Wait for decoder to emit frame |
| Placing decoder after business handler | Business receives unframed bytes | Place decoder before handlers expecting messages |
| Ordering outbound encoders backward | Writes not encoded/prepended properly | Trace outbound traversal from context toward head |
| Thinking `failFast=false` ignores errors | Error delayed until discard completes | Understand timing and enforce timeouts |
| Trusting `maxFrameLength` as total memory limit | Many frames/Channels can still exceed memory | Add aggregate in-flight quotas |
| Waiting forever for huge frames | Slowloris pins cumulation | Total deadline and read-idle policy |
| Using length decoder on UDP like TCP | Misaligns datagram boundaries | Handle datagrams per packet boundary |
| Testing only client/server sharing one codec | Both sides can share the same bug | Test independent byte patterns and golden frames |
| Forgetting to release frame ByteBufs in tests | Leaks test buffers | Release every retrieved test message |

## 17. Practice Exercises

**Exercise 1 — Basic parameter calculation.** Protocol `[length:2][payload:N]`, length counts only payload. Choose offset, field length, adjustment, strip, and max frame for a max payload of 8 KiB. Compute `frameLength` for N = 100.

**Exercise 2 — Header-inclusive length.** Protocol `[length:4][payload]`, length value includes the 4-byte length field. Compute adjustment and explain why 0 does not work.

**Exercise 3 — Magic and trailer.** Protocol `[magic:2][version:1][length:4][payload:N][CRC:4]`, length counts only payload. Compute offset, end offset, adjustment, and strip if downstream needs version + payload + CRC without magic/length. Note that stripping removes a contiguous leading slice.

**Exercise 4 — Little-endian.** Construct golden bytes for a 5-byte payload. Test the decoder with big-endian and little-endian; observe the difference in interpreted length.

**Exercise 5 — Frame fragmentation.** With EmbeddedChannel, send the header byte-by-byte and the body in parts. Verify no message emits until the frame completes.

**Exercise 6 — Coalesced frames.** Send 100 concatenated frames in a single ByteBuf. Verify the decoder emits all 100 messages in order without merging them.

**Exercise 7 — failFast.** Test the same oversized frame with `failFast=true` and `false`. Record when the exception fires and when discarding completes. Explain why `failFast` does not directly decide whether to close the Channel.

**Exercise 8 — Malicious length field.** Send a huge length with no body. Add max frame, total deadline, and connection quotas, and measure cumulation held.

**Exercise 9 — Outbound symmetry.** With `LengthFieldPrepender(4)` and `StringEncoder`, verify wire bytes match `[4-byte payload length][UTF-8 payload]`. Reverse handler order and explain outbound traversal.

**Exercise 10 — Custom decoder.** Write a decoder validating magic/version before reading length. Emit `CorruptedFrameException` on bad magic, wait on incomplete frames, and close per policy on oversized lengths.

**Exercise 11 — Mid-frame EOF.** Client sends a full header and half the payload before closing. Specify how the app cleans up cumulation and request state without treating partial data as a valid frame.

**Exercise 12 — UDP.** Receive a `DatagramPacket` containing a length field. Verify the declared length matches the exact remaining payload in that datagram without waiting for another datagram.

### Self-Check Questions

1. Why does TCP need framing even if each sender `write()` sends one message?
2. What is the `frameLength` formula of `LengthFieldBasedFrameDecoder`?
3. Which two parameters determine `lengthFieldEndOffset`?
4. When length counts only payload, what is adjustment typically?
5. When length already includes the length field itself, why is adjustment typically negative?
6. Does `initialBytesToStrip` affect `frameLength` or only output content?
7. Does `maxFrameLength` include headers and trailers?
8. How do `failFast=true` and `false` differ in timing?
9. Does the decoder lose frame boundaries if TCP splits the header across multiple reads?
10. Why is `channelReadComplete()` not a frame boundary?
11. When do you need a custom decoder instead of `LengthFieldBasedFrameDecoder`?
12. How must `LengthFieldPrepender` be ordered relative to encoders and business handlers?
13. Why does max frame not replace aggregate memory quotas?
14. Why can a slow sender still pin cumulation even with a valid length?
15. Why should you not use a TCP-style stream framing decoder for UDP datagrams?
16. Who is responsible for releasing emitted frame ByteBufs consumed downstream?
17. What can `EmbeddedChannel` tests prove, and what can they not prove?

**Conclusion:** `LengthFieldBasedFrameDecoder` turns a TCP byte stream into complete frames by reading a length field and applying `frameLength = lengthFieldValue + lengthAdjustment + lengthFieldEndOffset`. Configuring it correctly requires knowing what the length counts, where headers/trailers sit, byte order, and leading bytes to strip. For safe operation, always enforce `maxFrameLength`, deadlines, in-flight quotas, backpressure, and ByteBuf ownership; proper framing is the foundation of codecs, yet does not replace application-layer validation and resource protection.

## References

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — LengthFieldBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html)
- [Netty 4.1 API — LengthFieldPrepender](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldPrepender.html)
- [Netty 4.1 API — ByteToMessageDecoder](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html)
- [Netty 4.1 API — TooLongFrameException](https://netty.io/4.1/api/io/netty/handler/codec/TooLongFrameException.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
- [Java SE 21 — DataInputStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/DataInputStream.html)
- [Java SE 21 — DataOutputStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/DataOutputStream.html)

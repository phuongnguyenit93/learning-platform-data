# LengthFieldPrepender and Encoding-Side Symmetry

## 1. Why Must Encoder and Decoder Agree on the Exact Same Formula?

A TCP server receives a **PING** request and returns **PONG**. At the application layer, the business handler only wants to deal with the strings `PING` and `PONG`. On the wire, each message needs a boundary so the receiver knows exactly where the payload ends. A simple protocol uses a **4-byte big-endian length prefix**, followed by the payload:

~~~text
Payload: PING

Frame:
+---------------------------+----------------------+
| 4-byte length (big-endian)| payload              |
+---------------------------+----------------------+
| 00 00 00 04               | 50 49 4E 47          |
+---------------------------+----------------------+
  length = 4                  P  I  N  G
~~~

When sending, **LengthFieldPrepender** prepends the length field before the payload. When receiving, **LengthFieldBasedFrameDecoder** reads the length field, waits for sufficient bytes, and extracts the exact frame. These two components are two halves of the same protocol format. If the encoder computes length by one convention while the decoder interprets it by another, frames will be sliced wrongly, the decoder will wait forever, or it will reject frames as oversized.

This lesson covers **"LengthFieldPrepender and Encoding-Side Symmetry"**, part of the **Codecs and Framing** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module. The module focuses on building asynchronous clients/servers with **EventLoop, Channel, ChannelPipeline, handlers, codecs, TCP/UDP**, while managing **ByteBuf, reference counting, backpressure, TLS**, testing with **EmbeddedChannel**, and avoiding blocking the EventLoop.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the role of **LengthFieldPrepender** on the outbound path and **LengthFieldBasedFrameDecoder** on the inbound path.
2. Accurately match **lengthFieldLength, lengthIncludesLengthFieldLength, lengthAdjustment, lengthFieldOffset, and initialBytesToStrip**.
3. Calculate length field values and **maxFrameLength** for protocols with different headers/payloads.
4. Order handlers properly so outbound messages pass through **StringEncoder → LengthFieldPrepender**.
5. Understand why one logical frame may appear as two outbound ByteBufs in EmbeddedChannel.
6. Test round-trips, byte order, split/coalesced frames, invalid lengths, empty payloads, and ownership using **JUnit 5 + EmbeddedChannel**.
7. Recognize limitations of writeFuture, TCP byte streams, TLS, UDP, and backpressure in real systems.

## 2. What Does LengthFieldPrepender Do?

**LengthFieldPrepender** is an outbound encoder responsible for **creating a length field and placing it in front of a message ByteBuf**. It knows nothing about the payload's business structure; it simply applies the configured framing rule.

~~~java
pipeline.addLast("framePrepender", new LengthFieldPrepender(4));
~~~

For a **4-byte** payload PING, the encoder creates a 4-byte header representing **4** and forwards both header and payload into the outbound pipeline:

~~~text
Input to LengthFieldPrepender:
  ByteBuf payload = [50 49 4E 47]  readableBytes = 4

Logical output:
  header  = [00 00 00 04]
  payload = [50 49 4E 47]

Frame on TCP:
  [00 00 00 04 50 49 4E 47]
~~~

**LengthFieldPrepender is not a decoder** and does not process inbound data. It executes when the application writes a ByteBuf through the outbound pipeline.

### Which Bytes Does It Count?

LengthFieldPrepender computes length from the ByteBuf's **readable bytes**, i.e., the range from **readerIndex to writerIndex**:

\[
\text{payloadLength} = \text{writerIndex} - \text{readerIndex}.
\]

It does not use **capacity()** as length, since capacity can exceed valid data. If a ByteBuf has `readerIndex=5` and `writerIndex=13`, the computed length is **8 bytes**, not 13.

### Does It Encode Strings Automatically?

No. **LengthFieldPrepender accepts ByteBuf**. If business logic calls:

~~~java
ctx.writeAndFlush("PONG");
~~~

the outbound pipeline must include a **StringEncoder** to convert the String into a ByteBuf before LengthFieldPrepender sees the message. Without a suitable encoder, Netty can throw `UnsupportedMessageTypeException` or an outbound pipeline error.

## 3. Parameters of LengthFieldPrepender

Common constructors in Netty 4.1 control:

| Constructor / Property | Meaning |
| --- | --- |
| `LengthFieldPrepender(int lengthFieldLength)` | Writes length field in default byte order; value counts payload |
| `LengthFieldPrepender(int lengthFieldLength, boolean lengthIncludesLengthFieldLength)` | Chooses whether the written value includes the length field itself |
| `LengthFieldPrepender(int lengthFieldLength, int lengthAdjustment, boolean lengthIncludesLengthFieldLength)` | Adds an adjustment to the length before writing |
| `LengthFieldPrepender(ByteOrder byteOrder, int lengthFieldLength)` | Specifies byte order explicitly |
| Constructor with `ByteOrder`, `lengthFieldLength`, `lengthAdjustment`, `lengthIncludesLengthFieldLength` | Configures all byte order and length rules |

### 3.1. lengthFieldLength

The number of bytes representing the length. Common widths:

| Width | Representable Unsigned Range | Example |
| ---: | ---: | --- |
| 1 byte | 0 to 255 | Tiny datagrams/messages |
| 2 bytes | 0 to 65,535 | Protocols with max 64 KiB payload |
| 3 bytes | 0 to 16,777,215 | Binary formats using 24-bit medium integers |
| 4 bytes | 0 to 4,294,967,295 unsigned representation | Most common length prefix |
| 8 bytes | 64-bit range | Protocols needing wide length fields |

These ranges describe **unsigned bit patterns**; practical limits also depend on Java APIs, max ByteBuf size, decoder constructors, and application resource limits. Even with a 4-byte length, you should not accept multi-gigabyte payloads merely because the field is 32 bits wide. Set a much smaller **MAX_PAYLOAD** per service requirements.

**LengthFieldPrepender checks whether the value fits the chosen field width** and throws if it exceeds representable bounds. Applications should still validate payloads prior to encoding to surface clear business errors and avoid wasted allocations.

### 3.2. lengthIncludesLengthFieldLength

This boolean decides **whether the written length value includes the byte size of the length field itself**.

For a 4-byte payload PING:

| Configuration | Written Length Value | Total Frame |
| --- | ---: | ---: |
| `new LengthFieldPrepender(4)` | 4 (payload-only) | 4 + 4 = 8 bytes |
| `new LengthFieldPrepender(4, true)` | 8 (length field + payload) | 4 + 4 = 8 bytes |

Both frames occupy the exact same bytes on the wire, yet **the value inside the header differs**. The decoder must be configured to match that convention.

### 3.3. lengthAdjustment

**lengthAdjustment** is added to the payload length before writing the length field. It helps when the protocol specifies that length includes or excludes extra bytes.

With the three-argument constructor:

~~~java
new LengthFieldPrepender(4, 0, false);
~~~

the length value is `payloadReadableBytes + 0`, excluding the length field.

~~~java
new LengthFieldPrepender(4, 0, true);
~~~

the length value is `payloadReadableBytes + 4`, including the 4-byte length field.

If `lengthAdjustment=2`, the encoder adds 2 to the length value on top of the payload and the chosen include-length-field setting. Do not use adjustment as a "blind hack" for a misconfigured decoder; write out the frame formula on paper first.

### 3.4. ByteOrder

Byte order must match on client and server:

~~~java
new LengthFieldPrepender(ByteOrder.BIG_ENDIAN, 4);
~~~

or:

~~~java
new LengthFieldPrepender(ByteOrder.LITTLE_ENDIAN, 4);
~~~

In network protocols, **big-endian** is commonly chosen. If a client writes little-endian while the server reads big-endian, header `04 00 00 00` can be interpreted as a huge length. Choose one byte order in the protocol specification and test both sides.

## 4. Symmetric Decoder: LengthFieldBasedFrameDecoder

**LengthFieldBasedFrameDecoder** reads the length field from inbound ByteBufs, determines total frame length, waits for sufficient data, and emits complete frames. Key parameters:

| Parameter | Meaning |
| --- | --- |
| **maxFrameLength** | Total max bytes of a frame, including header and payload |
| **lengthFieldOffset** | Offset from start of frame to length field |
| **lengthFieldLength** | Width of the length field in bytes |
| **lengthAdjustment** | Adjustment applied to length value to compute total frame size |
| **initialBytesToStrip** | Leading bytes stripped from output |
| **failFast** | Selects when to raise error on oversized frames in matching overloads |
| **ByteOrder** | How the length field is interpreted |

### Formula to Know by Heart

Netty calculates frame length conceptually as:

\[
\text{frameLength}
= \text{lengthFieldValue}
+ \text{lengthFieldEndOffset}
+ \text{lengthAdjustment}
\]

Where:

\[
\text{lengthFieldEndOffset}
= \text{lengthFieldOffset} + \text{lengthFieldLength}.
\]

Once the frame is complete, the decoder can strip `initialBytesToStrip` leading bytes before emitting output.

**lengthFieldValue** is the number read from the header per byte order and field width. **lengthFieldEndOffset** is the position immediately after the length field relative to frame start. **lengthAdjustment** aligns the computed sum with the actual frame size.

### Payload-Only Example

Protocol:

~~~text
00 00 00 04 | 50 49 4E 47
length=4      payload=4 bytes
~~~

Configuration:

~~~java
new LengthFieldBasedFrameDecoder(
    1028, // maxFrameLength = 4 header + 1024 payload
    0,    // lengthFieldOffset
    4,    // lengthFieldLength
    0,    // lengthAdjustment
    4     // initialBytesToStrip
);
~~~

Calculation:

~~~text
lengthFieldValue       = 4
lengthFieldEndOffset   = 0 + 4 = 4
lengthAdjustment       = 0
frameLength            = 4 + 4 + 0 = 8
initialBytesToStrip    = 4
output                 = 4-byte payload PING
~~~

This pairs symmetrically with:

~~~java
new LengthFieldPrepender(4);
~~~

### Header-Inclusive Length Example

Still an 8-byte total frame, yet the header carries **8**:

~~~text
00 00 00 08 | 50 49 4E 47
length=8      payload=4 bytes
~~~

Encoder:

~~~java
new LengthFieldPrepender(4, true);
~~~

Decoder:

~~~java
new LengthFieldBasedFrameDecoder(
    1028,
    0,
    4,
    -4, // Subtract 4 length-field bytes since length already includes header.
    4
);
~~~

Calculation:

~~~text
lengthFieldValue       = 8
lengthFieldEndOffset   = 4
lengthAdjustment       = -4
frameLength            = 8 + 4 - 4 = 8
initialBytesToStrip    = 4
output                 = PING
~~~

**Why -4 is needed:** the length field already counts the 4 header bytes inside the value 8; the decoder's formula adds `lengthFieldEndOffset=4` to account for the header before the payload. Subtracting 4 avoids double-counting the header.

## 5. Encoder/Decoder Symmetry Table

| Protocol Convention | LengthFieldPrepender | LengthFieldBasedFrameDecoder |
| --- | --- | --- |
| Length counts payload only | `new LengthFieldPrepender(4)` | `max=4+MAX`, `offset=0`, `field=4`, `adjustment=0`, `strip=4` |
| Length counts header + payload | `new LengthFieldPrepender(4, true)` | `max=4+MAX`, `offset=0`, `field=4`, `adjustment=-4`, `strip=4` |
| Little-endian, payload-only | `new LengthFieldPrepender(ByteOrder.LITTLE_ENDIAN, 4)` | Decoder overload with `ByteOrder.LITTLE_ENDIAN`, `adjustment=0` |
| Length field after 2-byte magic, payload-only | Needs extra encoder to write magic prefix; Prepender writes length before payload | `offset=2`, `field=4`, `adjustment=0`, `strip=6` |
| Length field after magic, includes 4-byte field | Encoder must emit magic + length + payload with spec length | `offset=2`, `field=4`, `adjustment=-4`, `strip=6` |

**Symmetry does not mean encoder and decoder take identical parameters.** The encoder computes the length value to write; the decoder derives total frame size from that value and field position. Both sides must yield the **exact same physical frameLength**.

### Case Where Length Field Follows Magic

Frame:

~~~text
CA FE | 00 00 00 04 | 50 49 4E 47
magic    length=4     P  I  N  G
~~~

The length field begins at offset 2 and is 4 bytes long. If length counts only payload:

\[
\text{frameLength} = 4 + (2+4) + 0 = 10.
\]

`initialBytesToStrip=6` drops magic and length from output, leaving downstream with only PING. **LengthFieldPrepender only prepends the length field**, not magic `CA FE`; the application needs a custom encoder/handler for extra prefixes, with outbound order ensuring magic sits outside the length field.

### Never Guess Adjustment by Intuition

For each protocol, write a table:

| Bytes in Frame | Offset | Counted by Length Field? |
| --- | ---: | --- |
| Magic (if any) | 0..1 | Per spec |
| Length field | 2..5 or other position | Per `lengthIncludesLengthFieldLength` |
| Type/flags | After length | Per spec |
| Payload | Data portion | Usually yes |
| Checksum/trailer | End of frame | Per spec |

Then compute `frameLength` from first byte to last byte and match against the decoder formula. The encoder must write the exact number specified by the protocol. If the length field also counts flags or checksums, both the decoder's `lengthAdjustment` and the prepender's `lengthAdjustment` must accurately reflect that.

## 6. Correct Bidirectional ChannelPipeline Ordering

A common mistake is ordering StringEncoder and LengthFieldPrepender backward. A pipeline list runs **Head → Tail**, yet outbound events look up handlers **backward from Tail toward Head**.

For a server exchanging Strings:

~~~java
pipeline.addLast("frameDecoder",
    new LengthFieldBasedFrameDecoder(MAX_FRAME, 0, 4, 0, 4));
pipeline.addLast("framePrepender",
    new LengthFieldPrepender(4));
pipeline.addLast("stringDecoder",
    new StringDecoder(StandardCharsets.UTF_8));
pipeline.addLast("stringEncoder",
    new StringEncoder(StandardCharsets.UTF_8));
pipeline.addLast("business", new PingHandler());
~~~

### Inbound Path

~~~text
HEAD
  -> frameDecoder       raw ByteBuf -> payload ByteBuf
  -> framePrepender     skipped (outbound-only)
  -> stringDecoder      payload ByteBuf -> String
  -> stringEncoder      skipped (outbound-only)
  -> business           receives String
  -> TAIL
~~~

### Outbound Path When Business Calls ctx.writeAndFlush(String)

~~~text
business
  -> stringEncoder      String -> UTF-8 ByteBuf
  -> stringDecoder      skipped (inbound-only)
  -> framePrepender     payload ByteBuf -> length header + payload
  -> frameDecoder       skipped (inbound-only)
  -> HEAD               transport
~~~

**StringEncoder must sit after LengthFieldPrepender in the pipeline list** (closer to business), so on the reverse outbound pass StringEncoder runs first to produce a ByteBuf, and then LengthFieldPrepender prepends the header.

If the two handlers are swapped:

~~~text
HEAD -> stringEncoder -> framePrepender -> ... -> business
~~~

Outbound from business reaches `framePrepender` before StringEncoder runs. The prepender receives a String instead of a ByteBuf and cannot frame it. Check the **message type at every handler boundary**, not just handler names.

### ctx.write vs. channel.write

- `ctx.writeAndFlush(msg)` starts outbound traversal from the current context toward Head; outbound handlers **before that context** are invoked.
- `channel.writeAndFlush(msg)` starts from Tail toward Head; it can pass through outbound handlers placed after business as well.
- `ctx.fireChannelRead(msg)` forwards inbound toward Tail, not an outbound operation.

In the example, calling `ctx.writeAndFlush("PONG")` from the business context passes through StringEncoder and LengthFieldPrepender since both precede business.

## 7. How Many ByteBufs Does LengthFieldPrepender Emit?

A protocol-layer frame is **one logical message**. However, **LengthFieldPrepender in Netty 4.1 is a MessageToMessageEncoder** and can emit the **header ByteBuf** and **payload ByteBuf** as two separate outbound pipeline outputs.

~~~text
Application calls:
  ctx.writeAndFlush("PONG")

StringEncoder:
  String "PONG" -> payload ByteBuf (4 bytes)

LengthFieldPrepender:
  header ByteBuf  (4 bytes: 00 00 00 04)
  payload ByteBuf (4 bytes: PONG)

EmbeddedChannel.readOutbound():
  1st call -> header
  2nd call -> payload
~~~

When the TCP transport writes the data, these two buffers still form **one ordered contiguous byte stream**. TCP may coalesce or split data arbitrarily; peers must never rely on write boundaries.

### Tests Must Not Miscount Frames

If a response arrives with separate header and payload, calling `readOutbound()` twice in a test does not mean the server sent **two responses**. Tests should merge them per protocol or check each explicitly:

1. Header length equals payload bytes.
2. Payload holds expected contents.
3. No leftover outbound ByteBufs remain.
4. Release both buffers after assertions.

### Payload Ownership

LengthFieldPrepender manages input per the encoder contract and emits valid outputs down the outbound pipeline. Callers must not manually release payload right after `writeAndFlush`. Tests take ownership of ByteBufs retrieved from `readOutbound()` and must release them.

## 8. Netty TCP Server Example

This example uses **Netty 4.1.x**, a **4-byte big-endian payload-only length** protocol, and UTF-8 payloads. Request `PING` replies `PONG`; `ECHO hello` replies `hello`.

**LengthPrefixServer.java**

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class LengthPrefixServer {
    static final int MAX_PAYLOAD = 1024;
    static final int MAX_FRAME = Integer.BYTES + MAX_PAYLOAD;

    static void installPipeline(ChannelPipeline p) {
        p.addLast("frameDecoder",
            new LengthFieldBasedFrameDecoder(
                MAX_FRAME, 0, Integer.BYTES, 0, Integer.BYTES));
        p.addLast("framePrepender",
            new LengthFieldPrepender(Integer.BYTES));
        p.addLast("stringDecoder",
            new StringDecoder(StandardCharsets.UTF_8));
        p.addLast("stringEncoder",
            new StringEncoder(StandardCharsets.UTF_8));
        p.addLast("business", new PingHandler());
    }

    static final class PingHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String request) {
            String response;
            if ("PING".equals(request)) {
                response = "PONG";
            } else if (request.startsWith("ECHO ")) {
                response = request.substring(5);
            } else {
                response = "ERR unsupported command";
            }

            int responseBytes =
                response.getBytes(StandardCharsets.UTF_8).length;
            if (responseBytes < 1 || responseBytes > MAX_PAYLOAD) {
                ctx.close();
                return;
            }

            ctx.writeAndFlush(response)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Protocol error: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        installPipeline(child.pipeline());
                    }
                });

            Channel listening = server.bind(
                new InetSocketAddress("127.0.0.1", 9000))
                .sync() // Main thread is allowed to wait on bind.
                .channel();
            System.out.println("Listening at 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

**Why doesn't the handler build the length header itself?** Because that responsibility belongs to `LengthFieldPrepender`. Business returns only a String; StringEncoder converts it into a ByteBuf, and the prepender applies framing. Separating concerns lets you swap payload serialization without rewriting framing.

### Matching Java Socket Client

**LengthPrefixClient.java**

~~~java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class LengthPrefixClient {
    private static final int MAX_PAYLOAD = 1024;

    static void send(DataOutputStream out, String message)
            throws Exception {
        byte[] payload = message.getBytes(StandardCharsets.UTF_8);
        if (payload.length < 1 || payload.length > MAX_PAYLOAD) {
            throw new IllegalArgumentException("Invalid payload length");
        }
        out.writeInt(payload.length); // 4-byte big-endian, payload-only.
        out.write(payload);
        out.flush();
    }

    static String receive(DataInputStream in) throws Exception {
        int length = in.readInt();
        if (length < 1 || length > MAX_PAYLOAD) {
            throw new IllegalStateException("Invalid response length");
        }
        byte[] payload = new byte[length];
        in.readFully(payload);
        return new String(payload, StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            socket.setSoTimeout(3000);
            DataInputStream in =
                new DataInputStream(socket.getInputStream());
            DataOutputStream out =
                new DataOutputStream(socket.getOutputStream());

            send(out, "PING");
            System.out.println(receive(in)); // PONG

            send(out, "ECHO Xin chào");
            System.out.println(receive(in)); // Xin chào
        }
    }
}
~~~

`DataOutputStream.writeInt` and `DataInputStream.readInt` use big-endian, matching Netty's configuration in the example. `readFully` guarantees the client waits for the full payload per length rather than assuming one read returns an entire frame.

## 9. Testing Encoder/Decoder Symmetry With EmbeddedChannel

**EmbeddedChannel** runs the pipeline in memory, well-suited for verifying:

- The encoder writes the right length field.
- The decoder reconstructs the exact payload.
- Header and payload use the right byte order.
- Split data is cumulated.
- One input with multiple frames emits multiple messages.
- Oversized frames are rejected.
- Tests release ByteBufs retrieved from outbound.

It does not simulate kernel TCP, packet loss, real TLS handshakes, or production throughput.

### 9.1. Testing LengthFieldPrepender: Header and Payload

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.*;

class LengthFieldPrependerTest {
    @Test
    void prependerWritesPayloadLengthAndKeepsPayloadBytes() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldPrepender(4),
            new StringEncoder(StandardCharsets.UTF_8));
        ByteBuf header = null;
        ByteBuf payload = null;
        try {
            channel.writeOutbound("PING");
            header = channel.readOutbound();
            payload = channel.readOutbound();

            assertNotNull(header);
            assertNotNull(payload);
            assertEquals(4, header.readInt());
            assertEquals("PING",
                payload.toString(StandardCharsets.UTF_8));
            assertNull(channel.readOutbound());
        } finally {
            if (header != null) header.release();
            if (payload != null) payload.release();
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Handler list order is `LengthFieldPrepender` then `StringEncoder`; outbound runs backward so **StringEncoder runs first**. The test reads two outbound ByteBufs because the prepender emits header and payload as two components.

### 9.2. Testing the Symmetric Payload-Only Decoder

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.TooLongFrameException;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.*;

class LengthFieldDecoderTest {
    @Test
    void decoderStripsFourBytePayloadOnlyHeader() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                1028, 0, 4, 0, 4),
            new StringDecoder(StandardCharsets.UTF_8));
        try {
            ByteBuf frame = Unpooled.buffer(8, 8);
            frame.writeInt(4);
            frame.writeBytes("PING".getBytes(StandardCharsets.UTF_8));

            channel.writeInbound(frame);
            String message = channel.readInbound();
            assertEquals("PING", message);
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void decoderRejectsFrameAboveConfiguredMaximum() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                8, 0, 4, 0, 4)); // Max 4 header + 4 payload.
        ByteBuf headerOnly = Unpooled.buffer(4, 4).writeInt(5);
        try {
            assertThrows(TooLongFrameException.class,
                () -> channel.writeInbound(headerOnly));
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

The test confirms the header is stripped and StringDecoder receives the exact payload. Ownership of the input ByteBuf transfers to the pipeline; the test must not release the input again after `writeInbound`.

### 9.3. Round-Trip Through Complete Pipeline

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.*;

class LengthPrefixPipelineTest {
    private static EmbeddedChannel newChannel() {
        EmbeddedChannel channel = new EmbeddedChannel();
        LengthPrefixServer.installPipeline(channel.pipeline());
        return channel;
    }

    private static String readResponse(EmbeddedChannel channel) {
        ByteBuf header = null;
        ByteBuf payload = null;
        try {
            header = channel.readOutbound();
            payload = channel.readOutbound();
            assertNotNull(header);
            assertNotNull(payload);
            int length = header.readInt();
            assertEquals(length, payload.readableBytes());
            return payload.toString(StandardCharsets.UTF_8);
        } finally {
            if (header != null) header.release();
            if (payload != null) payload.release();
        }
    }

    @Test
    void fragmentedRequestProducesOneFramedResponse() {
        EmbeddedChannel channel = newChannel();
        try {
            channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 0}));
            assertNull(channel.readOutbound());

            channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 4, 'P'}));
            assertNull(channel.readOutbound());

            channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {'I', 'N', 'G'}));
            assertEquals("PONG", readResponse(channel));
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void twoFramesInOneInputProduceTwoLogicalResponses() {
        EmbeddedChannel channel = newChannel();
        ByteBuf input = Unpooled.buffer();
        input.writeInt(4).writeBytes("PING".getBytes(StandardCharsets.UTF_8));
        input.writeInt(10).writeBytes(
            "ECHO hello".getBytes(StandardCharsets.UTF_8));
        try {
            channel.writeInbound(input);
            assertEquals("PONG", readResponse(channel));
            assertEquals("hello", readResponse(channel));
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

The first test proves **a header split across multiple inbound writes** does not make the server reply early. The second test proves **a single inbound call can hold multiple frames** and invoke business logic multiple times. Each logical response has a header and payload, so the helper reads both ByteBufs and releases both.

## 10. Common Configuration Variations

### 10.1. Length Field Includes Header

~~~java
EmbeddedChannel encoder = new EmbeddedChannel(
    new LengthFieldPrepender(4, true));
~~~

For a 4-byte payload, the header value must be **8**. The matching decoder uses:

~~~java
new LengthFieldBasedFrameDecoder(
    1028, 0, 4, -4, 4);
~~~

Never pair a payload-only encoder with a header-inclusive decoder or vice versa.

### 10.2. Little-Endian

~~~java
LengthFieldPrepender prepender =
    new LengthFieldPrepender(ByteOrder.LITTLE_ENDIAN, 4);
~~~

The decoder must use the constructor taking the same **ByteOrder.LITTLE_ENDIAN**. For a 4-byte payload:

~~~text
Big-endian:    00 00 00 04
Little-endian: 04 00 00 00
~~~

### 10.3. Two-Byte Width

~~~java
new LengthFieldPrepender(2);
new LengthFieldBasedFrameDecoder(
    2 + MAX_PAYLOAD, 0, 2, 0, 2);
~~~

With a 2-byte length, **MAX_PAYLOAD cannot exceed 65,535** per the field's unsigned range. Enforce a lower application limit if needed by the service.

### 10.4. Length Includes an Extra Portion

Suppose the payload ByteBuf already contains a **1-byte message type + body**, and the protocol specifies the length field counts all of that. Since the type is already inside the payload ByteBuf, `LengthFieldPrepender(4)` counts both type and body by default. No adjustment is needed.

If the protocol specifies the length field **excludes a 2-byte trailer** that sits inside the frame, the encoder must adjust length per that definition and the decoder must add back two bytes to compute total frame size. Using `lengthAdjustment` must reflect the trailer's actual position, not just the business payload size.

### 10.5. Length Field Not at Start of Frame

For instance, a 2-byte magic precedes the length field:

~~~text
CA FE | 00 00 00 04 | P I N G
~~~

`LengthFieldPrepender` does not add magic automatically. You can use a custom outbound encoder or handler to add magic alongside length/payload. The decoder sets:

~~~java
new LengthFieldBasedFrameDecoder(
    MAX_FRAME,
    2, // length field starts after 2-byte magic
    4,
    0,
    6  // strip magic + length if output needs only payload
);
~~~

If the length field counts **length field header + payload** excluding magic, the decoder's adjustment is **-4**:

~~~java
new LengthFieldBasedFrameDecoder(
    MAX_FRAME, 2, 4, -4, 6);
~~~

Frame length calculation: lengthValue (4+payload) + endOffset (6) - 4 = 2+4+payload, matching total magic + length + payload.

## 11. Protecting Length Fields and Resources

Network-supplied length fields are **untrusted data**. Never allocate buffers using a client-supplied value before validation.

### Conditions to Check

- Length is non-negative per protocol.
- Length does not exceed **MAX_PAYLOAD**.
- Total frame computed from header + payload + trailer does not exceed **MAX_FRAME**.
- Summing length and offset does not overflow.
- Size after decompression or object decoding also has its own bounds.
- Timeouts/idle policies handle clients that send headers and stall without sending the rest.

**LengthFieldBasedFrameDecoder** enforces `maxFrameLength`; oversized frames are rejected per decoder policy. In custom decoders, validate length manually before adding or allocating.

### Empty Payloads

If the protocol allows length=0, LengthFieldPrepender can write a header with value 0. The decoder may emit an empty frame after stripping the header. Business handlers must define whether empty messages are valid.

If the protocol forbids empty payloads, reject them at the semantic/business layer or in a custom decoder with explicit checks. Never assume the default frame decoder knows every business rule.

### Length Field Too Small

With a 1-byte length field, a 256-byte payload cannot be represented. LengthFieldPrepender throws an error when a value exceeds field capacity. Applications should validate early and return clean errors instead of letting unexpected exceptions happen in the outbound pipeline.

### Never Let the Decoder Wait Indefinitely

A client can send a valid header declaring 1024 bytes and then send 1 byte per minute. The decoder holds cumulation until the frame completes or the Channel closes. You need **read/idle timeouts**, connection caps, and slowloris policies; capping maxFrameLength alone does not limit connection hold duration.

## 12. ByteBuf Ownership When Using LengthFieldPrepender

LengthFieldPrepender is an encoder, so input/output ownership must be clear:

1. Caller calls write with a payload ByteBuf.
2. Encoder receives payload per the `MessageToMessageEncoder` contract.
3. Encoder creates the header ByteBuf and emits header/payload outputs to the outbound pipeline.
4. Framework manages releasing the encoder's input per contract; outputs are forwarded.
5. Transport handles outbound buffers; caller must not release the same ownership once transferred.

**Do not manually release payload right after `ctx.writeAndFlush(payload)`**, and do not release outbound ByteBufs inside a writeFuture listener. If a test retrieves header/payload via `readOutbound()`, the test owns them and must release them.

### Double Release Bug Example

~~~java
ByteBuf payload = ctx.alloc().buffer();
payload.writeBytes(bytes);
ctx.writeAndFlush(payload).addListener(done -> {
    payload.release(); // WRONG: outbound pipeline already took ownership.
});
~~~

### When Encoding Fails Before Output Transfer

If an application writes a custom encoder allocating a new buffer, it must release that new buffer if an error happens before output is added/transferred. With standard LengthFieldPrepender, let the codec manage it per Netty's contract; do not insert manual cleanup in callers based on internal assumptions.

### Reference Count vs. Write Completion

`refCnt()` indicates ByteBuf reference ownership; `ChannelFuture` indicates the result of a write operation. Do not conflate them. **A successful WriteFuture** also does not prove the peer read or processed the payload; if business confirmation is needed, the protocol needs a dedicated response/ACK with a request ID.

## 13. TLS, UDP, and Codec Ordering

### TLS: Encrypt Outside Application Framing

With TLS over TCP, a typical pipeline is:

~~~text
Inbound:
  Socket ciphertext
    -> SslHandler (decrypt)
    -> LengthFieldBasedFrameDecoder
    -> StringDecoder
    -> Business

Outbound:
  Business
    -> StringEncoder
    -> LengthFieldPrepender
    -> SslHandler (encrypt)
    -> Socket ciphertext
~~~

`SslHandler` must sit so inbound plaintext is decrypted before the frame decoder reads the length field; outbound frames are constructed before TLS encrypts them. Placing the framing decoder ahead of TLS causes it to read ciphertext as a length header and fail with invalid-frame errors.

**TCP connect success does not mean TLS handshake success.** Monitor handshakeFuture and handle certificates/timeouts separately. LengthFieldPrepender still only frames application plaintext; TLS record framing is a separate layer.

### UDP: Each Datagram Already Has a Boundary

A UDP server typically uses `NioDatagramChannel` and receives `DatagramPacket`. Datagram boundaries are already provided by the transport, so LengthFieldBasedFrameDecoder is not needed just to separate datagram A from datagram B. However, if the **payload inside a single datagram** has a length-prefixed structure or multiple records, the application still needs codecs to parse that content.

Datagrams can be lost, duplicated, or reordered. A successful UDP writeFuture only indicates local write completion by the transport; it does not prove the peer received the datagram. If reliability is required, the protocol must add sequence/request IDs, ACKs, and retries.

### Backpressure

Encoders can produce ByteBufs faster than clients read them. As outbound buffers grow, `Channel.isWritable()`, `WriteBufferWaterMark`, and `channelWritabilityChanged(...)` signal the application to throttle. LengthFieldPrepender **does not limit total pending messages**, so bounded queues, max concurrent requests, timeouts, and slow-client policies are required.

Never block the EventLoop with `sync()`, `await()`, sleep, or loops waiting for writability. Never manually release ByteBufs sitting in the outbound queue to "reduce memory"; throttle producers and handle queues per ownership rules.

## 14. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Decoder reads unusually huge length | Client/server byte order mismatch | Align BIG_ENDIAN/LITTLE_ENDIAN |
| Frame treated as header-bytes longer than reality | Length already included header, yet decoder adjustment remained 0 | Use negative adjustment equal to header bytes counted in length |
| Decoder strips away payload | `initialBytesToStrip` too large | Strip exact number of header bytes to omit |
| Business still sees length header | `initialBytesToStrip` is 0 or wrong | Configure appropriate strip count |
| Outbound throws UnsupportedMessageType | Prepender received String instead of ByteBuf | Put StringEncoder before prepender on outbound path |
| Swapped encoder/prepender order | Outbound runs backward so prepender ran before StringEncoder | Pipeline list: Prepender first, StringEncoder second |
| Test reads two ByteBufs and thinks two responses | Prepender emits header and payload separately | Combine per logical frame in test |
| Length exceeds field range | Field too narrow or payload unbounded | Validate before encoding, choose appropriate width |
| Memory grows with valid header but missing body | Slow-sending / stalled client | Idle/read timeouts, connection limits |
| Frame decoder fails on split input | Custom decoder consumed header too early | Peek with getInt(readerIndex), consume when complete |
| Frames stick together | Missing decoder or wrong max/adjustment | Verify formula and install frame decoder |
| Outbound ByteBuf leak | Test/handler forgot release or queue holds buffers | Ownership map and refCnt checks |
| Double release | Caller released after write transferred ownership | Let outbound pipeline manage it |
| WriteFuture succeeds yet peer didn't process | Confused local completion with application ACK | Add response/ACK and correlation ID |
| TLS handshake succeeds then decoder fails | Wrong SslHandler/framing order or format mismatch | TLS decrypt before frame decode |

## 15. Process for Designing a Length-Prefixed Protocol

Before coding, write a protocol contract specifying:

| Property | Lesson Example |
| --- | --- |
| Transport | TCP |
| Length field offset | 0 |
| Length field size | 4 bytes |
| Byte order | Big-endian |
| Length counts | Payload only |
| Header bytes | 4 |
| Max payload | 1024 |
| Max frame | 1028 |
| Bytes stripped | 4 |
| Empty payload | Disallowed at business layer |
| Oversized frame | Decoder rejects/closes per policy |
| Charset | Strict UTF-8 for semantic decoder |
| Response correlation | Sequential in demo; production uses request IDs if concurrent |

Next:

1. Select **LengthFieldPrepender** matching the length convention.
2. Compute **LengthFieldBasedFrameDecoder** using the frameLength formula.
3. Verify byte order on both sides.
4. Order inbound/outbound handlers according to message types at each boundary.
5. Test encoding alone, decoding alone, and round-trip.
6. Test fragmented/coalesced input, oversized/zero length, and malformed payloads.
7. Audit ByteBuf and Future ownership across all branches.
8. Add TCP/TLS integration and load tests under realistic workloads.

## 16. Practice Exercises

### Exercise A — Compute the Length Field

Payload is 17 bytes, length field is 2 bytes:

1. If length counts payload only, what is the header value?
2. If length counts the 2-byte header as well, what is the header value?
3. How many total bytes is the frame in both cases?
4. What is the matching decoder `lengthAdjustment`?

### Exercise B — Symmetry for a Different Header

A protocol has a 2-byte magic, 4-byte length, and N-byte payload. The length field **counts payload only**:

~~~text
CA FE | length(4) | payload(N)
~~~

Configure `LengthFieldBasedFrameDecoder` with the exact offset and strip. Design an encoder emitting magic + length + payload; explain why LengthFieldPrepender alone does not emit magic.

### Exercise C — Switch Byte Order

Switch the protocol to little-endian. Write encoder and decoder with the same ByteOrder, encode a PING frame, and inspect the actual header bytes with EmbeddedChannel. Explain the representation `04 00 00 00`.

### Exercise D — Fix a Broken Pipeline

Current pipeline:

~~~java
pipeline.addLast("stringEncoder", new StringEncoder(UTF_8));
pipeline.addLast("framePrepender", new LengthFieldPrepender(4));
pipeline.addLast("business", handler);
~~~

Business calls `ctx.writeAndFlush("PONG")`. Predict which handler runs first and why the data type mismatches. Reorder the pipeline so StringEncoder runs before LengthFieldPrepender on the outbound path.

### Exercise E — Length Includes Field

Write a test with encoder `new LengthFieldPrepender(4, true)` and decoder `lengthAdjustment=-4`. Verify a 4-byte payload produces header value 8, an 8-byte total frame, and decoder output containing only the payload.

### Exercise F — Multiple Frames in One Inbound Call

Send PING and ECHO hello together in a single ByteBuf. Verify two logical responses. Count the outbound ByteBufs and explain why four buffers do not mean four responses.

### Exercise G — Limits and Slow Clients

A client sends header length=1024 and then 1 byte every 10 seconds. Design idle/read timeouts and connection limits. Explain why maxFrameLength alone is insufficient to stop a client from holding cumulation for a long time.

### Exercise H — TLS

Redraw the pipeline with SslHandler. Point out inbound decryption before framing, outbound framing before encryption, and which Future tracks TCP connect vs. TLS handshake.

### Exercise I — Ownership

Write a test retrieving header and payload via `readOutbound()`. After assertions, release both. Intentionally release again in a writeFuture listener and explain why this causes a double release.

## 17. Self-Assessment Questions

1. What message type does LengthFieldPrepender accept?
2. Does it compute length from capacity or readableBytes?
3. How does `lengthIncludesLengthFieldLength` change the header value?
4. What does `lengthAdjustment` do in the encoder?
5. How do `lengthFieldOffset` and `lengthFieldEndOffset` differ?
6. What is the frameLength formula of LengthFieldBasedFrameDecoder?
7. With a payload-only 4-byte length field, what is the decoder adjustment?
8. When the length field includes itself, how must the decoder adjustment change?
9. What part of output does `initialBytesToStrip` control?
10. Why does maxFrameLength include the header?
11. Why must StringEncoder sit after LengthFieldPrepender in the pipeline list?
12. Which direction do outbound events travel in ChannelPipeline?
13. Why can LengthFieldPrepender produce two outbound ByteBufs for one logical frame?
14. Must EmbeddedChannel tests release buffers retrieved from readOutbound?
15. Why does TCP not preserve write-call boundaries?
16. Why must a huge length field be rejected before the decoder holds too much data?
17. Where does SslHandler sit relative to the frame decoder?
18. Do UDP datagrams need stream framing to separate datagrams?
19. Is a successful WriteFuture an application ACK?
20. Which metrics should be tracked when clients read slowly?

**Completion Criteria:** Learners can configure **LengthFieldPrepender** and **LengthFieldBasedFrameDecoder** under a shared protocol contract, prove both encode and decode paths handle the exact same frames, order pipelines accurately, handle limits and ownership, and test both fragmented and coalesced TCP inputs.

## 18. References

- **Netty 4.1 — LengthFieldPrepender:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldPrepender.html — constructors, lengthAdjustment, and lengthIncludesLengthFieldLength.
- **Netty 4.1 — LengthFieldBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html — frameLength formula, offset, strip, and maxFrameLength.
- **Netty 4.1 — MessageToMessageEncoder:** https://netty.io/4.1/api/io/netty/handler/codec/MessageToMessageEncoder.html — output list and input ownership.
- **Netty 4.1 — StringEncoder:** https://netty.io/4.1/api/io/netty/handler/codec/string/StringEncoder.html — converting String to ByteBuf.
- **Netty 4.1 — ChannelPipeline:** https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html — inbound/outbound handler ordering.
- **Netty 4.1 — ChannelFuture:** https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html — asynchronous write result.
- **Netty 4.1 — ByteBuf:** https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html — readableBytes, readerIndex, writerIndex, and reference count.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — testing pipelines in memory.
- **Netty 4.1 — SslHandler:** https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html — TLS handshake and pipeline integration.
- **Netty Reference-counted objects:** https://netty.io/wiki/reference-counted-objects.html — ownership, retain, and release.

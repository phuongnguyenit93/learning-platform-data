# Codecs That Turn a Byte Stream into Application Messages

## 1. Why Receiving Bytes Does Not Mean Receiving a Request

A client calls a send function to transmit the string **PING** to a Netty server. At the application layer, we want the handler to receive exactly one **Command("PING")** object. However, **TCP is an ordered byte stream** with no message boundaries corresponding to each client write/send call.

Suppose the protocol has a **4-byte length + UTF-8 payload**:

~~~text
Application request: PING

Frame on TCP:
00 00 00 04 | 50 49 4E 47
 length = 4     P  I  N  G

These eight bytes may be received by Netty as:
  Read A: 00 00
  Read B: 00 04 50
  Read C: 49 4E 47

Or as a single read containing multiple concatenated frames:
  [00 00 00 04 50 49 4E 47][00 00 00 04 50 4F 4E 47]
                 PING                         PONG
~~~

If the business handler treats **each ByteBuf from channelRead as a complete request**, it will read an incomplete header, receive half a character, mix two requests, or cause index errors. **Codecs and framing** are the components that transform data from a byte stream without explicit application boundaries into **structured application messages** before business logic uses them.

This lesson covers **"Codecs That Turn a Byte Stream into Application Messages"**, part of the **Codecs and Framing** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module. The overall goal of the module is to build asynchronous network clients/servers with **EventLoop, Channel, ChannelPipeline, handlers, codecs, TCP/UDP**, while managing **ByteBuf, reference counting, backpressure, TLS**, testing with **EmbeddedChannel**, and avoiding blocking the EventLoop.

### Learning Objectives

After studying this lesson, you will be able to:

1. Distinguish between **TCP byte stream**, **protocol frame**, and **application message/command**.
2. Explain the two conversion layers **bytes → frame → domain object** and the reverse direction.
3. Choose the right codec for **fixed-length, delimiter-based, line-based, and length-field-based** framing.
4. Configure **LengthFieldBasedFrameDecoder**, **LengthFieldPrepender**, **ByteToMessageDecoder**, and **MessageToMessageDecoder/Encoder**.
5. Understand the impact of **channelRead, ctx.fireChannelRead, ctx.writeAndFlush**, and handler ordering in the pipeline.
6. Handle incomplete/coalesced incoming bytes, oversized frames, invalid UTF-8 data, ByteBuf ownership, and slow clients.
7. Write a Java server/client with business codecs, then verify it using **JUnit 5 + EmbeddedChannel**.

## 2. Three Layers of Data Representation: Bytes, Frames, and Business Objects

A system can divide responsibilities as follows:

| Layer | Common Data Type | Meaning | Who Usually Handles It? |
| --- | --- | --- | --- |
| **Transport bytes** | Raw ByteBuf from TCP socket | A segment of the byte stream, not guaranteed to be a complete message | Channel, EventLoop, transport |
| **Framed payload** | ByteBuf containing exactly one payload | Request/response boundary has been identified | Frame decoder |
| **Application message** | Command, Request, Event, POJO | Data types and fields have been decoded | Message decoder + business handler |
| **Application response** | Reply, Response, DTO | Business decision to be sent | Business handler |
| **Encoded frame** | ByteBuf header + payload | Data ready to be sent back over transport | Message encoder + frame encoder |

Example of a "PING" message:

~~~text
Inbound (from network to application):

TCP byte stream
     |
     v
  LengthFieldBasedFrameDecoder
     |
     v
ByteBuf payload [50 49 4E 47]
     |
     v
  CommandDecoder
     |
     v
Command{name="PING", argument=""}
     |
     v
 BusinessHandler
     |
     v
Reply{body="PONG"}

Outbound (from application to network):

Reply{body="PONG"}
     |
     v
  ReplyEncoder
     |
     v
ByteBuf payload [50 4F 4E 47]
     |
     v
  LengthFieldPrepender
     |
     v
Frame [00 00 00 04 | 50 4F 4E 47]
     |
     v
TCP transport
~~~

**Framing** determines *which bytes belong to the same message*. **Message decoding** determines *what meaning the bytes inside a frame carry*. **Message encoding** turns an application object into its byte representation, while **frame encoding** adds information so the receiver knows the boundary.

A single codec can perform multiple responsibilities if the protocol is simple, but cleanly separating **framing** and **semantic decoding** makes testing, reuse, memory management, and error diagnosis easier.

## 3. Why Does TCP Not Preserve Message Boundaries?

TCP provides a reliable, ordered byte stream at the connection level while the connection is active. However, **the boundaries of send/write calls on the sender side are not preserved as read boundaries on the receiver side**.

Three scenarios:

~~~text
Scenario 1 — partial read:
  Send:     [Complete REQUEST A]
  Read #1:  [header + half payload]
  Read #2:  [remaining half payload]

Scenario 2 — coalesced read:
  Send:     [REQUEST A] [REQUEST B]
  Read #1:  [REQUEST A + REQUEST B]

Scenario 3 — cross-boundary read:
  Send:     [REQUEST A] [REQUEST B]
  Read #1:  [REQUEST A + beginning of B]
  Read #2:  [remainder of B]
~~~

The cause relates to I/O buffering, segmentation, scheduling, and how Netty performs reads—not a random system bug.

**Never use** an assumption like "one channelRead equals one request" to write a TCP parser. When insufficient data arrives, the decoder must wait for more **without losing the bytes already received**. When multiple frames arrive in a single buffer, the decoder must emit the corresponding multiple messages.

### TCP Does Not Automatically Create a Message Boundary on channelReadComplete

**channelReadComplete()** is an event related to a Netty read cycle. It does not mean a request is complete, does not mean the peer has finished sending all bytes, and does not replace a newline or length prefix.

### How Is UDP Different?

UDP provides **datagram boundaries** at the transport layer: a received DatagramPacket contains the content of a single datagram. A UDP server typically uses **Bootstrap + DatagramChannel** and receives a **DatagramPacket** carrying a ByteBuf and sender/recipient. Do not use TCP stream-framing just to separate two independent datagrams; you still have to decode the **application content inside each datagram** and handle packet loss, duplication, and reordering.

## 4. Strategies for Determining Frame Boundaries

Netty supports several framing styles, each with its own conditions of use.

| Strategy | Idea | Netty Codec/Handler | Best For | Risks to Handle |
| --- | --- | --- | --- | --- |
| **Fixed-length** | Each frame is exactly N bytes long | FixedLengthFrameDecoder | Fixed records, simple protocols | Padding waste, desynchronization if position is lost |
| **Delimiter-based** | Frame ends with a delimiter | DelimiterBasedFrameDecoder | Text protocols with an end marker | Escaping delimiters, frames missing an end marker |
| **Line-based** | Frame ends with LF or CRLF | LineBasedFrameDecoder | Line-oriented chat/log/text protocols | Overlong lines, newlines inside payload |
| **Length-field-based** | Header contains frame/payload size | LengthFieldBasedFrameDecoder | Binary and framed text protocols | Spoofed length, overflow, DoS buffer retention |
| **Protocol-specific** | Custom header/magic/type/checksum | Custom ByteToMessageDecoder | Protocols with multiple frame types | Complex parser state and error recovery |
| **HTTP/WebSocket/Protobuf** | Use standard protocol framing and codecs | HTTP codecs, WebSocket codecs, Protobuf codecs | Protocols with existing specifications | Requires exact handler order, size limits, upgrade handling |

There is no single universal codec for every protocol. A JSON protocol running over TCP **still needs a boundary-detection mechanism**; curly braces alone are unsafe when strings contain escape characters, nested objects, or incomplete payloads.

### Line-Based Example

~~~java
pipeline.addLast("line", new LineBasedFrameDecoder(4096));
pipeline.addLast("decode", new StringDecoder(StandardCharsets.UTF_8));
pipeline.addLast("business", new TextCommandHandler());
~~~

Here **TextCommandHandler** is an application-defined business class. The decoder will only emit a String after receiving a complete line; if the line exceeds the limit, errors are handled according to the decoder configuration and error policy.

### Fixed-Length Example

~~~java
pipeline.addLast("fixed", new FixedLengthFrameDecoder(32));
pipeline.addLast("decode", new FixedRecordDecoder());
~~~

This example assumes **FixedRecordDecoder** has been implemented by the application to convert a 32-byte ByteBuf into an object. Use fixed-length framing only when the protocol truly defines records as exactly 32 bytes, not merely for testing convenience.

## 5. Length Prefix: Define the Format Clearly Before Choosing a Decoder

Consider the example protocol in this lesson:

~~~text
+----------------------------+---------------------------+
| 4-byte length (big-endian) | N-byte UTF-8 payload      |
+----------------------------+---------------------------+
        length = N                 1 <= N <= 1024

PING example:
00 00 00 04 | 50 49 4E 47
     4      |  P  I  N  G
~~~

Mandatory decisions that must be in the protocol spec:

1. **At what offset is the length field located?** In the example: **offset = 0**.
2. **How many bytes long is the length field?** In the example: **4 bytes**.
3. **Byte order?** In the example: **big-endian / network byte order**.
4. **What does the length count?** In the example: **the payload after the header**, excluding the header.
5. **Are there additional headers or trailers?** Simple example: none.
6. **Are empty payloads allowed?** In the example: the application requires **1 to 1024 bytes**.
7. **How is invalid data handled?** Report an error and close the connection when framing is invalid.

### Corresponding Decoder Configuration

~~~java
int maxPayload = 1024;
int maxFrameLength = Integer.BYTES + maxPayload;

pipeline.addLast("frameDecoder",
    new LengthFieldBasedFrameDecoder(
        maxFrameLength, // Whole-frame limit: header + payload.
        0,              // lengthFieldOffset
        Integer.BYTES,  // lengthFieldLength = 4.
        0,              // lengthAdjustment = 0.
        Integer.BYTES   // initialBytesToStrip = 4.
    ));
~~~

**LengthFieldBasedFrameDecoder** returns the payload portion when **initialBytesToStrip = 4**. Downstream handlers see a ByteBuf containing PING, **without the length header**.

If **initialBytesToStrip = 0**, the output ByteBuf still retains the header. If the length field counts **the entire frame including the header**, **lengthAdjustment** must be set according to Netty's formula rather than left at 0 by default.

### Parameter Explanation

| Parameter | In Example | Meaning |
| --- | ---: | --- |
| **maxFrameLength** | 1028 | Maximum number of bytes in a frame including overhead |
| **lengthFieldOffset** | 0 | Starting position of the length field |
| **lengthFieldLength** | 4 | Number of bytes of the length field |
| **lengthAdjustment** | 0 | Offset adjustment when length does not cover all bytes following the field or when extra headers exist |
| **initialBytesToStrip** | 4 | Number of bytes at the start of the frame to strip from the output |
| **failFast** | Depends on constructor, usually true in common overloads | Chooses when to report an oversized frame error |

Do not confuse **maxFrameLength** with **maxPayload**: if the maximum payload is 1024 bytes and the header is 4 bytes, **maxFrameLength must be 1028**, not 1024.

### Corresponding Length-Prefix Encoder

~~~java
pipeline.addLast("framePrepender", new LengthFieldPrepender(4));
~~~

**LengthFieldPrepender(4)** sits on the **outbound path** to prepend a 4-byte length field to the payload ByteBuf. In Netty 4.1, this codec may **emit the header and payload as two separate outbound ByteBufs**, even though at the protocol level they form **one logical frame**. **Do not assume that EmbeddedChannel.readOutbound() always returns a single ByteBuf containing concatenated header+payload**.

### Client and Server Byte Order Must Match

A Java client using **DataOutputStream.writeInt(...)** emits big-endian. If the server decodes the first 4 bytes as little-endian, the same byte sequence **00 00 00 04** can be interpreted as a huge length, causing errors or resource exhaustion. Byte order, field width, and **length definition** must be agreed upon in the protocol.

## 6. ByteToMessageDecoder: From Multiple Reads to Framed Messages

**ByteToMessageDecoder** is Netty's base class for decoders that turn an input **ByteBuf** into **0, 1, or more messages** on each batch of received data.

It handles **cumulation**: retaining incomplete frame bytes across multiple reads, invoking **decode(ctx, in, out)** whenever possible, and forwarding decoded messages down the pipeline.

~~~mermaid
flowchart TD
    A["read #1: 00 00"] --> C["Cumulation buffer"]
    B["read #2: 00 04 50"] --> C
    D["read #3: 49 4E 47"] --> C
    C --> E{"Header + payload complete?"}
    E -->|No| F["return; preserve readerIndex"]
    E -->|Yes| G["Consume header and payload"]
    G --> H["out.add(frame ByteBuf)"]
    H --> I["Next handler receives complete frame"]
~~~

### Safe Custom Decoder Pattern

Sometimes a protocol has a header more complex than standard decoders support. The simple example below decodes a 4-byte length-prefix frame; it is for learning and is not required if **LengthFieldBasedFrameDecoder** already suffices.

**SafeLengthFrameDecoder.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import java.util.List;

public final class SafeLengthFrameDecoder extends ByteToMessageDecoder {
    public static final int MAX_PAYLOAD = 1024;

    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf in, List<Object> out) {
        // 1. Not even the length field has arrived: consume nothing.
        if (in.readableBytes() < Integer.BYTES) {
            return;
        }

        // 2. Peek length WITHOUT advancing readerIndex.
        int length = in.getInt(in.readerIndex());

        // 3. Reject invalid values before adding or allocating.
        if (length < 1 || length > MAX_PAYLOAD) {
            throw new CorruptedFrameException(
                "Invalid payload length: " + length);
        }

        // 4. Full frame not yet arrived: keep readerIndex unchanged.
        if (in.readableBytes() < Integer.BYTES + length) {
            return;
        }

        // 5. Consume header only once the entire frame is available.
        in.skipBytes(Integer.BYTES);

        // 6. Output has valid reference ownership to survive
        //    after ByteToMessageDecoder cleans up cumulation.
        out.add(in.readRetainedSlice(length));
    }
}
~~~

**Why use getInt(in.readerIndex())?** An accumulated ByteBuf can have a readerIndex other than 0. **getInt(0)** is wrong if the next frame starts at a different offset; **readInt()** advances readerIndex too early when the payload has not arrived yet.

**Why readRetainedSlice?** The output shares data with the cumulation buffer but holds a valid reference. If you only use **readSlice** and the decoder releases the underlying memory, downstream handlers may see an invalid view.

**Why not use a while loop waiting on the socket?** The decoder must return when data is missing; the EventLoop will continue handling I/O. Busy-waiting, **Thread.sleep**, or waiting on a readFuture on the EventLoop can stall all other connections.

### Key Rules to Remember About ByteToMessageDecoder

- The decoder maintains **per-Channel cumulation state**, so never share one instance across multiple Channels.
- **Do not annotate subclasses of ByteToMessageDecoder with @ChannelHandler.Sharable**.
- **decode(...)** is called repeatedly by the framework while conditions permit; each pass must either consume bytes or detect insufficient data and return, avoiding infinite loops.
- Do not manually release **in** managed by the decoder; only release newly created objects if ownership has not yet been transferred.
- One input may produce multiple outputs; multiple inputs may produce zero outputs.
- When the Channel closes with partial frame bytes remaining, a clear **EOF/incomplete frame handling policy** is needed; decodeLast may be invoked during the final stage.

### When Should You Avoid Writing a Custom Decoder?

If a protocol only uses a length prefix, delimiter, or fixed length, prefer **standard codecs**. A custom decoder requires handling tricky edge cases: **oversized frames, length overflow, resynchronization, closing mid-frame, ownership, max cumulation, and fuzz testing**.

## 7. MessageToMessageDecoder: From ByteBuf Frame to Business Object

Once a complete frame is available, the application can decode the payload into:

- A **UTF-8 String**.
- A **Command** consisting of **verb** and **argument**.
- An **OrderRequest** with version, id, size, and checksum.
- A **Protobuf** message generated from a schema.
- A binary record with strictly validated fields.

**MessageToMessageDecoder<I>** receives an object of type I and adds one or more new objects to **out**. It is suitable for semantic decoding after framing.

Example of splitting an input String into a command:

~~~java
String payload = frame.toString(StandardCharsets.UTF_8);
String[] tokens = payload.split(" ", 2);
String verb = tokens[0];
String argument = tokens.length == 2 ? tokens[1] : "";
~~~

In this example, convert to a String only **after** the frame decoder guarantees sufficient bytes. If the protocol requires strict UTF-8, use a **CharsetDecoder** with **CodingErrorAction.REPORT** instead of silently accepting replacement characters used by default in some String conversion APIs.

### Auto-Release of Decoder Input

By standard contract, **MessageToMessageDecoder<ByteBuf>** **automatically releases the input ByteBuf** after decoding. If the decoder only creates a Java object that does not reference the ByteBuf's memory, the application does not need to retain the input.

~~~java
final class ExampleCommandDecoder
        extends MessageToMessageDecoder<ByteBuf> {
    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf msg, List<Object> out) {
        String text = msg.toString(StandardCharsets.UTF_8);
        out.add(new Command(text)); // New POJO does not hold original ByteBuf.
        // The framework will release msg.
    }
}
~~~

In this snippet, **Command** is an application class whose constructor accepts a String. If a decoder wants to emit the **same ByteBuf** or **a view sharing memory**, it must use retain/retainedSlice appropriately. Calling **out.add(msg)** and letting the framework auto-release the input can cause downstream handlers to see an already-released ByteBuf.

### StringDecoder Is a Built-In Option

If the business logic only needs a String, you can assemble:

~~~java
pipeline.addLast("frame",
    new LengthFieldBasedFrameDecoder(1028, 0, 4, 0, 4));
pipeline.addLast("decode",
    new StringDecoder(StandardCharsets.UTF_8));
pipeline.addLast("business", new SimpleTextHandler());
~~~

Here **SimpleTextHandler** must be defined by the application. This approach is simpler than a custom CommandDecoder, though the business handler still has to parse **verb, fields, and invalid data** if the protocol requires structured objects.

## 8. The Reverse Path: Application Object → ByteBuf → Frame

Inbound decoding alone is not enough for a complete protocol. The server must also **send responses** with proper framing:

~~~text
Request TCP bytes
  -> FrameDecoder
  -> CommandDecoder
  -> BusinessHandler
  -> Reply
  -> ReplyEncoder
  -> FramePrepender
  -> TCP bytes
~~~

Encoding options:

| Handler | Input | Output | Role |
| --- | --- | --- | --- |
| **StringEncoder** | String | UTF-8 ByteBuf | Simple text |
| **MessageToByteEncoder<Reply>** | Reply | ByteBuf filled via encode(...) | Encode object into a single ByteBuf |
| **MessageToMessageEncoder<Reply>** | Reply | One or more messages, usually ByteBuf | Transform messages between types |
| **LengthFieldPrepender** | ByteBuf payload | Header and payload ByteBuf per contract | Prepend length prefix |
| **HttpResponseEncoder** | HTTP response objects | Data in HTTP format | HTTP protocol |

**MessageToByteEncoder** differs from **MessageToMessageEncoder** in its output API shape. Choose based on whether you need to write directly into one ByteBuf or emit one/more outbound objects. Both require clear ownership rules when creating outputs and when exceptions occur.

### How Does MessageToMessageEncoder Create a ByteBuf?

~~~java
ByteBuf encoded = ctx.alloc().ioBuffer(payload.length);
boolean transferred = false;
try {
    encoded.writeBytes(payload);
    out.add(encoded);
    transferred = true; // Ownership transferred to output list.
} finally {
    if (!transferred) {
        encoded.release();
    }
}
~~~

The **payload** variable is a validated byte[]. When the encoder adds the output to the list, the framework forwards that output along the outbound pipeline; the encoder must not release it a second time. If an error occurs **before ownership is transferred**, the encoder must clean up the buffer it allocated.

**Do not write a String directly to the socket via ctx.writeAndFlush(String)** if the outbound pipeline lacks a String encoder or suitable handler. Over standard TCP transport, Netty expects a supported outbound representation, such as a ByteBuf.

## 9. Handler Ordering in ChannelPipeline: Inbound and Outbound Paths

A TCP server child pipeline typically looks like this:

~~~text
   HEAD
     |
     v
 frameDecoder          inbound  raw ByteBuf -> frame ByteBuf
     |
 framePrepender        outbound payload ByteBuf -> length-prefixed data
     |
 commandDecoder        inbound  frame ByteBuf -> Command
     |
 replyEncoder          outbound Reply -> payload ByteBuf
     |
 business              inbound  Command -> Reply (write)
     |
   TAIL

Actual inbound flow:
  HEAD -> frameDecoder -> commandDecoder -> business

Outbound if business calls ctx.writeAndFlush(reply):
  business -> replyEncoder -> framePrepender -> HEAD
~~~

**Inbound** events traverse inbound handlers from **Head to Tail**. **Outbound** operations traverse outbound handlers **toward Head** starting from the write point.

Distinction:

- **ctx.writeAndFlush(msg):** starts from the current context position; only outbound handlers **ahead of** that context participate.
- **channel.writeAndFlush(msg):** starts from **TailContext**, so it passes through any outbound handlers placed after business as well.
- **ctx.fireChannelRead(msg):** forwards an inbound event from the current context to the next inbound handler, without returning to the head of the pipeline.

Because business sits at the end of the list, placing **replyEncoder** and **framePrepender** before it ensures responses pass through both. Placing StringEncoder after business and writing with **ctx.writeAndFlush(String)** can easily cause the encoder to be skipped.

### Parent and Child Pipelines Are Different

With a TCP ServerBootstrap, the **parent ServerChannel** listens and accepts connections. The **accepted child SocketChannel** is what receives ByteBuf payloads from a specific TCP connection. Codecs handling framing and the application protocol are normally added in **childHandler(...)** so that **each connection gets its own decoder/cumulation**.

Never attach a single **ByteToMessageDecoder** instance to all children and mark it @Sharable: the decoder holds per-stream state and is unsafe to share that way.

## 10. Hands-On Example: Command/Reply Domain with Length-Prefix Protocol

The self-contained example below uses **Netty 4.1.x** APIs and compatible Java. The project needs the appropriate Netty dependency (a small lab can use the **io.netty:netty-all** artifact with a consistent Netty 4.1.x version).

Example protocol:

~~~text
Request:
  4-byte signed length (big-endian) + UTF-8 command

Command body:
  PING
  ECHO hello
  ECHO Xin chào

Response:
  4-byte signed length (big-endian) + UTF-8 response text

Responses:
  PONG
  hello
  Xin chào
  ERR unsupported command

Valid payload in this lesson:
  1 .. 1024 UTF-8 bytes, excluding header.
~~~

In the example, **the server and client process proper frames rather than relying on TCP read counts**. The response body may be longer than the request body, but is still bounded by the same MAX_PAYLOAD.

### 10.1. Complete Server

**CodecMessageServer.java**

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
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.MessageToMessageDecoder;
import io.netty.handler.codec.MessageToMessageEncoder;

import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.List;

public final class CodecMessageServer {
    static final int MAX_PAYLOAD = 1024;
    static final int MAX_FRAME = Integer.BYTES + MAX_PAYLOAD;

    // Immutable POJO: holds no ByteBuf or pooled memory.
    static final class Command {
        final String name;
        final String argument;

        Command(String name, String argument) {
            this.name = name;
            this.argument = argument;
        }
    }

    static final class Reply {
        final String body;

        Reply(String body) {
            this.body = body;
        }
    }

    // Receives a frame ByteBuf with header stripped -> Command.
    // MessageToMessageDecoder auto-releases the input ByteBuf.
    static final class CommandDecoder
            extends MessageToMessageDecoder<ByteBuf> {

        @Override
        protected void decode(ChannelHandlerContext ctx,
                              ByteBuf frame, List<Object> out)
                throws CharacterCodingException {
            // Strict UTF-8 check: do not silently replace malformed bytes with U+FFFD.
            ByteBuffer source = frame.nioBuffer(
                frame.readerIndex(), frame.readableBytes());
            CharBuffer textBuffer = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(source);

            String text = textBuffer.toString();
            if (text.isEmpty()) {
                throw new CorruptedFrameException("Empty command");
            }

            String[] parts = text.split(" ", 2);
            String name = parts[0];
            String argument = parts.length == 2 ? parts[1] : "";
            out.add(new Command(name, argument));
            // Do not release(frame) here: the base class does that.
        }
    }

    // Reply -> UTF-8 ByteBuf payload; framePrepender handles the header.
    static final class ReplyEncoder
            extends MessageToMessageEncoder<Reply> {

        @Override
        protected void encode(ChannelHandlerContext ctx,
                              Reply reply, List<Object> out) {
            byte[] payload = reply.body.getBytes(StandardCharsets.UTF_8);
            if (payload.length < 1 || payload.length > MAX_PAYLOAD) {
                throw new IllegalArgumentException(
                    "Invalid reply size: " + payload.length);
            }

            ByteBuf encoded = ctx.alloc().ioBuffer(payload.length);
            boolean transferred = false;
            try {
                encoded.writeBytes(payload);
                out.add(encoded);
                transferred = true;
            } finally {
                if (!transferred) {
                    encoded.release();
                }
            }
        }
    }

    // Command -> Reply; do not call blocking APIs on the EventLoop.
    static final class CommandHandler
            extends SimpleChannelInboundHandler<Command> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    Command command) {
            Reply reply;
            switch (command.name) {
                case "PING":
                    reply = command.argument.isEmpty()
                        ? new Reply("PONG")
                        : new Reply("ERR PING takes no argument");
                    break;
                case "ECHO":
                    reply = command.argument.isEmpty()
                        ? new Reply("ERR missing argument")
                        : new Reply(command.argument);
                    break;
                default:
                    reply = new Reply("ERR unsupported command");
                    break;
            }

            ctx.writeAndFlush(reply)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Production: log error code, Channel ID; do not dump secret payloads.
            System.err.println("Protocol error: " + cause);
            ctx.close();
        }
    }

    static void installPipeline(ChannelPipeline pipeline) {
        pipeline.addLast("frameDecoder",
            new LengthFieldBasedFrameDecoder(
                MAX_FRAME, 0, Integer.BYTES, 0, Integer.BYTES));
        pipeline.addLast("framePrepender",
            new LengthFieldPrepender(Integer.BYTES));
        pipeline.addLast("commandDecoder", new CommandDecoder());
        pipeline.addLast("replyEncoder", new ReplyEncoder());
        pipeline.addLast("business", new CommandHandler());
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
                .sync() // Wait only on the main thread.
                .channel();
            System.out.println("Listening 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### 10.2. Design Explanation

**FrameDecoder** ensures CommandDecoder only sees the payload of **one frame**, even if the client sends the frame across multiple writes or a single read contains multiple frames.

**CommandDecoder** converts the payload into an immutable POJO, using **CharsetDecoder REPORT** to detect malformed UTF-8 bytes. It does not retain the ByteBuf, so it needs no retain call; the base class **MessageToMessageDecoder** releases the input after decoding. A more complex protocol might need to validate version, request ID, message type, and checksum before creating the POJO.

**CommandHandler** knows nothing about readerIndex or TCP segments; it only processes Command.name/argument. This is the **benefit of codecs decoupling transport from business logic**.

**ReplyEncoder** converts Reply into a ByteBuf from **ctx.alloc()**. It checks the size **by UTF-8 byte count**, not merely Java character count, then transfers output ownership to the outbound pipeline.

**LengthFieldPrepender** adds the length prefix to the response so the client can reconstruct the frame. One logical message can be represented by **multiple outbound ByteBufs**; the TCP transport remains a byte stream and does not preserve write boundaries.

**The parent ServerChannel** only listens/accepts; the codecs live in each connection's **child pipeline**. Thus every frame decoder maintains isolated state for that connection.

### 10.3. Simple Java Socket Client

Non-Netty clients can also communicate if they follow the protocol properly.

**CodecMessageClient.java**

~~~java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class CodecMessageClient {
    private static final int MAX_PAYLOAD = 1024;

    static void sendCommand(DataOutputStream out, String command)
            throws Exception {
        byte[] bytes = command.getBytes(StandardCharsets.UTF_8);
        if (bytes.length < 1 || bytes.length > MAX_PAYLOAD) {
            throw new IllegalArgumentException("Invalid command length");
        }
        out.writeInt(bytes.length);  // Big-endian 4-byte header.
        out.write(bytes);
        out.flush();
    }

    static String receiveReply(DataInputStream in) throws Exception {
        int length = in.readInt();   // readFully 4-byte header.
        if (length < 1 || length > MAX_PAYLOAD) {
            throw new IllegalStateException("Invalid reply length");
        }
        byte[] payload = new byte[length];
        in.readFully(payload);       // Do not assume a single read yields a full frame.
        return new String(payload, StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            socket.setSoTimeout(3000);
            DataInputStream in =
                new DataInputStream(socket.getInputStream());
            DataOutputStream out =
                new DataOutputStream(socket.getOutputStream());

            sendCommand(out, "PING");
            System.out.println(receiveReply(in)); // PONG

            sendCommand(out, "ECHO Xin chào");
            System.out.println(receiveReply(in)); // Xin chào
        }
    }
}
~~~

**DataInputStream.readFully(...)** reads the exact number of bytes specified by the validated length or throws an error/EOF; it does not treat a single network read as a frame. Output when running the server then the client:

~~~text
PONG
Xin chào
~~~

This example only binds to localhost and lacks TLS, authentication, rate limiting, and production shutdown; its purpose is to demonstrate codecs, not a public-ready service.

## 11. Tracing a Frame End-to-End Through the Pipeline

When a client sends PING, what actually happens can be illustrated as:

~~~mermaid
sequenceDiagram
    participant C as TCP Client
    participant T as Netty transport
    participant F as FrameDecoder
    participant D as CommandDecoder
    participant B as BusinessHandler
    participant E as ReplyEncoder
    participant P as FramePrepender
    C->>T: 00 00 / 00 04 50 / 49 4E 47
    T->>F: channelRead(ByteBuf segment)
    F->>F: Cumulate until full frame
    F->>D: ByteBuf payload PING
    D->>B: Command(PING)
    B->>E: ctx.writeAndFlush(Reply(PONG))
    E->>P: ByteBuf PONG
    P->>T: length header + payload
    T-->>C: 00 00 00 04 | PONG
~~~

### One Callback Does Not Equal One Message

| Stage | Observed ByteBuf/Request |
| --- | --- |
| Transport inbound | May be 3 raw reads |
| FrameDecoder output | Only **1** PING payload once enough bytes arrive |
| CommandDecoder output | Only **1** Command |
| Business invocation | Only **1** Command execution |
| ReplyEncoder output | **1** PONG payload ByteBuf |
| FramePrepender outbound | Header + payload (possibly multiple outbound ByteBufs) |
| Client logical response | **1** frame with PONG payload |

You cannot infer request count from the number of **channelReadComplete** calls or raw ByteBufs. Count requests **after the frame decoder and validation**.

### Where Should Tracing Be Attached?

- **Before frame decoder:** raw byte count, read event count, byte arrival timestamps.
- **After frame decoder:** frame count, payload size, incomplete/complete read counts if the decoder exposes metrics.
- **After command decoder:** message type, protocol version, request ID, field/UTF-8 errors.
- **Before outbound encoder:** Reply type and request correlation ID.
- **After frame encoder:** encoded byte count and local ChannelFuture result.

ByteBuf tracing should only read metadata like **readableBytes()** or **get*** operations that do not alter readerIndex. Avoid **readBytes(...)** in logging if it accidentally consumes parser bytes. Never log tokens, credentials, or secret payloads.

## 12. Testing Codecs with EmbeddedChannel

**EmbeddedChannel** executes a ChannelPipeline in memory, allowing you to test framing logic, decoders, encoders, ByteBuf ownership, and exceptions without opening a real TCP port. It **does not accurately simulate kernel sockets, NIO Selectors, real TLS handshakes, or backpressure under load**.

Place tests in the same package as **CodecMessageServer** to access package-private classes and methods.

### 12.1. Frame Arrives in Three Chunks → One Command → One Response

**CodecMessageServerTest.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.DecoderException;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class CodecMessageServerTest {
    private static EmbeddedChannel newChannel() {
        EmbeddedChannel channel = new EmbeddedChannel();
        CodecMessageServer.installPipeline(channel.pipeline());
        return channel;
    }

    // One logical response consists of two outbound ByteBufs because
    // LengthFieldPrepender produces header and payload separately.
    private static String readOneResponse(EmbeddedChannel channel) {
        ByteBuf header = channel.readOutbound();
        ByteBuf payload = channel.readOutbound();
        assertNotNull(header);
        assertNotNull(payload);
        try {
            int length = header.readInt();
            assertTrue(length >= 1 && length <= 1024);
            assertEquals(length, payload.readableBytes());
            return payload.toString(StandardCharsets.UTF_8);
        } finally {
            header.release();
            payload.release();
        }
    }

    @Test
    void fragmentedHeaderAndPayloadProduceOneReply() {
        EmbeddedChannel channel = newChannel();
        ByteBuf input1 = Unpooled.wrappedBuffer(new byte[] {0, 0});
        ByteBuf input2 = Unpooled.wrappedBuffer(
            new byte[] {0, 4, 'P'});
        ByteBuf input3 = Unpooled.wrappedBuffer(
            new byte[] {'I', 'N', 'G'});

        try {
            channel.writeInbound(input1);
            assertNull(channel.readOutbound()); // Header incomplete.

            channel.writeInbound(input2);
            assertNull(channel.readOutbound()); // Header complete, body incomplete.

            channel.writeInbound(input3);
            assertEquals("PONG", readOneResponse(channel));
            assertNull(channel.readOutbound()); // Only one logical response.
            assertNull(channel.readInbound());  // Business consumed Command.
        } finally {
            channel.finishAndReleaseAll();
        }

        assertEquals(0, input1.refCnt());
        assertEquals(0, input2.refCnt());
        assertEquals(0, input3.refCnt());
    }

    @Test
    void twoFramesInOneInputProduceTwoReplies() {
        EmbeddedChannel channel = newChannel();
        ByteBuf input = Unpooled.buffer();
        byte[] a = "PING".getBytes(StandardCharsets.UTF_8);
        byte[] b = "ECHO hello".getBytes(StandardCharsets.UTF_8);
        input.writeInt(a.length).writeBytes(a);
        input.writeInt(b.length).writeBytes(b);

        try {
            channel.writeInbound(input); // One raw read, two frames.
            assertEquals("PONG", readOneResponse(channel));
            assertEquals("hello", readOneResponse(channel));
            assertNull(channel.readOutbound());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
        assertEquals(0, input.refCnt());
    }

    @Test
    void oversizedFrameIsRejectedByFramingLayer() {
        // Isolate frame decoder so errors are not consumed by business handler.
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                CodecMessageServer.MAX_FRAME,
                0, Integer.BYTES, 0, Integer.BYTES));
        ByteBuf malformedHeader = Unpooled.buffer(4, 4);
        malformedHeader.writeInt(CodecMessageServer.MAX_PAYLOAD + 1);

        try {
            assertThrows(DecoderException.class,
                () -> channel.writeInbound(malformedHeader));
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

### Why Does the Test Check **Two Outbound ByteBufs**?

In Netty 4.1, **LengthFieldPrepender** produces two outputs readable separately from EmbeddedChannel: one ByteBuf containing the **length prefix** and one ByteBuf containing the **payload** (often a retained view of the input). They are **two parts of the same protocol frame**. The test reads both header and payload and **releases both**, without concluding that "the server returned two responses".

### What Does the Test Actually Prove?

1. Fragmented TCP bytes do not trigger business processing prematurely.
2. Only once a full frame arrives is one **Command** emitted.
3. A single raw ByteBuf containing two frames triggers two processing invocations.
4. Responses are encoded back into length prefix + payload.
5. The test takes ownership of outbound ByteBufs and returns it via release.
6. Oversized frames are blocked by the decoder according to policy.

The test does not prove that **a successful writeFuture means the peer received the data**, nor does it verify TLS certificates or throughput with 10,000 Channels. Those requirements call for integration and load testing.

### Strict Unicode and Malformed UTF-8 Tests

Additional tests should cover:

- **ECHO Xin chào**: the length prefix must equal the **number of UTF-8 bytes**, not the character count.
- Frame containing invalid UTF-8 bytes: **CommandDecoder** must raise an error via **CodingErrorAction.REPORT**, not silently substitute U+FFFD.
- Frame with length=0: **the frame decoder may produce an empty frame**, but the application's CommandDecoder rejects it.
- Frame longer than MAX_PAYLOAD: rejected without allocating based on an arbitrary client-supplied length value.
- Mid-frame EOF: no valid Command is emitted; the connection error policy must be explicit.

## 13. Ownership: Codecs Must Not Leak or Double-Free ByteBufs

A codec flow has key ownership handoff points:

| Step | Input | Who Owns It Afterward? | Pitfall |
| --- | --- | --- | --- |
| Transport → FrameDecoder | Raw ByteBuf | ByteToMessageDecoder manages cumulation | Do not arbitrarily release input inside decode |
| FrameDecoder → CommandDecoder | Frame ByteBuf | CommandDecoder receives frame | Using unretained readSlice and forwarding can cause lifetime bugs |
| MessageToMessageDecoder | Frame ByteBuf | Base class auto-releases input; Command output is a POJO | Calling out.add(frame) without retain |
| Business Handler | Command POJO | Handler processes and creates Reply | Blocking on EventLoop, unbounded queues |
| ReplyEncoder | Reply POJO | Encoder creates output ByteBuf and transfers ownership | Allocated ByteBuf not yet transferred must be released if encoding fails |
| LengthFieldPrepender | Payload ByteBuf | Codec manages input, emits header and payload outputs | Miscounting 2 outputs as 2 application responses |
| Outbound transport | Frame ByteBuf parts | Netty writes/flushes and handles completion | Caller releasing right after writeAndFlush |
| EmbeddedChannel.readOutbound() | Output ByteBuf | Test receives ownership | Test forgetting to release |

### Reference Count Is Not the Parser's Read Count

**readerIndex/writerIndex** track read/write data positions. **refCnt()** tracks the number of valid ownership references in Netty. They are independent: reading 100 bytes does not mean calling release 100 times, and a retain does not add any bytes.

### Forwarding vs. Consuming

An observer that does not modify data can do:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    recordByteCount(msg);
    ctx.fireChannelRead(msg);
    // Do not release: ownership has been passed downstream.
}
~~~

Conversely, a handler that **actively drops** a ByteBuf must release the ownership it holds:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (shouldDrop(msg)) {
        ReferenceCountUtil.release(msg);
        return;
    }
    ctx.fireChannelRead(msg);
}
~~~

**recordByteCount** and **shouldDrop** are example application functions, not built-in Netty APIs.

### SimpleChannelInboundHandler Auto-Releases

If the business handler uses **SimpleChannelInboundHandler<ByteBuf>**, the base class auto-releases the inbound ByteBuf by default after the callback. If you want to echo that same ByteBuf back:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.writeAndFlush(msg.retainedDuplicate())
       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
}
~~~

Without retaining, auto-release can cause the outbound path to see an invalid buffer. If the handler uses **ChannelInboundHandlerAdapter** and directly transfers ownership via writeAndFlush, it normally does not need an extra retain; avoid gratuitous retains that cause leaks.

### ByteBufHolder and DatagramPacket

**DatagramPacket**, **HttpContent**, and several other Netty message types implement **ByteBufHolder**. Releasing the holder manages its ByteBuf content per contract; **do not additionally release holder.content()** for that same ownership. If you need to keep the content beyond an auto-release callback, use **retainedDuplicate/retainedSlice/copy** as appropriate.

## 14. Security: Broken Framing Can Turn Into Resource Exhaustion

A codec is a **trust boundary**: network data is untrusted until validated.

### 14.1. Spoofed Length Fields

A client sends a 4-byte header claiming a **2 GiB** payload, yet only sends a few bytes. An unbounded decoder may:

- Hold large amounts of data waiting indefinitely.
- Cause memory growth or prolonged processing.
- Overflow when computing **headerBytes + payloadLength**.
- Starve other requests of resources.

**Limits must be enforced before allocating or waiting for the full payload**. With **LengthFieldBasedFrameDecoder**, set **maxFrameLength** consistently with the protocol. Custom decoders must validate length values, negative signs, overflow, and missing data before advancing readerIndex.

### 14.2. Never Use Charset Decoding to Fix Framing Errors

A UTF-8 message may be split right **in the middle of a multi-byte Unicode character**. If each raw read is independently converted into a String, the decoder may throw errors or emit replacement characters even though the actual frame is completely valid.

**Correct order:** accumulate bytes → identify a complete frame → decode UTF-8 for the entire payload. If a complex streaming text protocol must decode incrementally, maintain proper **CharsetDecoder state** instead of calling `new String` independently on each chunk.

### 14.3. Nested or Compressed Payloads

Limiting **frame bytes** is insufficient when a compressed payload can decompress into huge data or contain deeply nested JSON/XML structures. Enforce limits after decompression, as well as depth, field count, object count, or parsing CPU limits depending on the protocol.

### 14.4. Do Not Let Codecs Block the EventLoop

Complex regexes, deeply nested JSON parsing, heavy cryptography, synchronous database calls, or sleep can block the EventLoop. Bound inputs and offload heavy work to a bounded executor when necessary. Before offloading a ByteBuf, **retain or copy** it properly; converting it into an independent POJO/String first makes ownership simpler.

### 14.5. Codec Errors and Connection Closure Policy

When **TooLongFrameException**, **CorruptedFrameException**, or charset errors occur, you usually need to close the Channel or execute a **clearly protocol-defined** resynchronization mechanism. Do not swallow exceptions and arbitrarily keep interpreting remaining bytes; the decoder may have lost frame alignment.

## 15. TLS, Backpressure, and Operational Factors

### How TLS Affects Codec Ordering

For TCP protected by TLS, a typical pipeline is:

~~~text
Inbound:
  Ciphertext from socket
    -> SslHandler (decrypt)
    -> FrameDecoder
    -> CommandDecoder
    -> Business

Outbound:
  Business
    -> ReplyEncoder
    -> FramePrepender
    -> SslHandler (encrypt)
    -> Socket ciphertext
~~~

**SslHandler** must process ciphertext **before** the frame decoder; otherwise a length-prefix decoder will read encrypted data as a plaintext header and fail. **TCP accept/connect success does not mean TLS handshake success**; track handshake status separately and configure certificates and timeouts.

### Backpressure Is Not Solved by a Fast Codec Alone

A very fast decoder can push 100,000 Commands/s into a business executor while workers can only process 10,000/s. Queues can grow unboundedly. Likewise, ReplyEncoder can produce many outbound ByteBufs even when a client reads slowly.

Countermeasures include:

- **Frame and payload limits** at the codec layer.
- **Bounded queues**, limits on concurrent requests and outstanding bytes.
- **Channel.isWritable()**, **WriteBufferWaterMark**, and **channelWritabilityChanged(...)** for outbound pressure.
- Inbound throttling via **AUTO_READ** or manual reads with an **explicit condition to resume reading**.
- **Timeout/idle policies** and closing misbehaving clients.
- Monitoring **event-loop lag**, p95/p99 latency, direct memory, allocation rate, and write failures.

A successful write **ChannelFuture** only reflects the local write operation from Netty/transport's perspective; it **does not prove the peer decoded the Command/Reply or processed the transaction**. If confirmation is needed, the protocol must include a **request ID** and an application-level ACK.

## 16. Designing Multi-Message Codecs in Production

Production protocols often contain a header like:

~~~text
+-------+---------+------------+--------------+---------+
| magic | version | messageType| requestId    | length  |
+-------+---------+------------+--------------+---------+
                                                    |
                                                    v
                                               payload bytes
~~~

A design can follow:

1. **Framing:** identify the full header and payload, rejecting oversized frames.
2. **Version check:** reject unsupported versions early.
3. **Type dispatch:** construct distinct POJOs based on messageType.
4. **Validate:** verify fields, checksum, auth, and protocol preconditions.
5. **Business:** process with request ID to correlate responses.
6. **Encode:** build a Reply object and write header fields consistently.

### Versioning

When upgrading a protocol, do not silently change the meaning of the same messageType without adding a version or negotiation. A version 1 parser should reject incompatible formats; if multiple versions are allowed, decode using the matching schema/serializer and enforce size limits per type.

### Checksums and Integrity

Application checksums can detect some content corruption, but **do not replace TLS/MAC** for peer authentication or anti-tampering. If network security is required, use TLS and proper authentication; checksums must clearly define byte order, covered byte range, and failure behavior.

### Message Correlation

When multiple requests are in flight on one Channel, outbound responses may finish **out of order** relative to inbound requests if business logic offloads work in parallel. **requestId** lets the client pair requests and responses accurately. If strict ordering is required by the protocol, implement per-Channel coordination and queue limits.

### Do Not Put Every Responsibility Into One Handler

A "God Handler" that accumulates bytes, decodes UTF-8, validates auth, queries a database, encodes frames, and writes is very hard to unit-test and reason about ownership. Separating **framing → semantic decoding → validation → business → encoding** improves readability and gives each layer a clear contract.

## 17. Testing Strategy: From Unit to Integration and Load

| Test Layer | Tools | What Must Be Proven |
| --- | --- | --- |
| **Framing unit** | EmbeddedChannel + FrameDecoder | Partial header/body, coalesced frames, length limits |
| **Semantic decoder unit** | EmbeddedChannel + CommandDecoder | UTF-8, field validation, type dispatch |
| **Encoder unit** | EmbeddedChannel + ReplyEncoder + Prepender | Byte order, header length, ownership |
| **Internal pipeline integration** | EmbeddedChannel with full pipeline | Request produces response, outbound context order is right |
| **TCP integration** | Netty ServerBootstrap + Socket/Bootstrap client | Bind/accept, socket streaming, shutdown |
| **TLS integration** | SslHandler, test certificates | Handshake, plaintext/ciphertext separation, errors |
| **Fault/fuzz** | Controlled random data | Negative length, overflow, malformed UTF-8, truncated frame |
| **Load/soak** | Realistic workload | Throughput, p99, direct memory, event loop lag, leaks |

### Priority Test Cases

1. **Header split byte-by-byte:** decoder does not consume prematurely.
2. **Payload split:** Command is emitted only once the full frame arrives.
3. **Two frames in one ByteBuf:** must produce two Commands.
4. **Empty frame:** rejected by the application per protocol.
5. **Negative length or length > MAX_PAYLOAD:** blocked before allocation.
6. **Malformed UTF-8:** triggers decoder failure, does not emit invalid business message.
7. **Valid Unicode:** length is based on UTF-8 byte count.
8. **Decoder emits retained slice:** reference count drops to 0 after consumption.
9. **Outbound response:** header and payload are released by the test after readOutbound.
10. **Slow client:** pending bytes are bounded; EventLoop is not blocked waiting.
11. **Close mid-frame:** no partial request is processed as complete.
12. **RequestId:** responses correlate accurately under parallel processing.

### Distinguishing Unit PASS From Production Readiness

An EmbeddedChannel PASS proves **handler logic** on the test's supplied inputs. It does not validate kernel socket I/O, NAT, TLS certificates, FD limits, thread pool sizing, or behavior under container CPU throttling. Production requires independent integration and load tests.

## 18. Common Pitfalls When Turning a Stream Into Messages

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| Business receives half a request | Missing frame decoder or parsing raw ByteBuf per read | Add framing matching the protocol |
| Two requests stuck together | Assuming one channelRead equals one message | Decoder must emit 0..N messages |
| Parser errors when Unicode spans chunks | Decoding String before all bytes arrive | Frame at the byte level first, decode charset after |
| First 4 bytes of payload missing | Wrong initialBytesToStrip/lengthAdjustment | Verify header layout and decoder parameters |
| Decoder waits forever | Header length mismatches encoder or missing bytes | Check byte order, length definition, and timeouts |
| Buffer bloat from huge client-declared length | No maxFrameLength limit | Reject invalid length immediately during framing |
| `IndexOutOfBoundsException` | Calling readInt/readBytes before enough readableBytes | Use getInt(readerIndex) to peek, consume only when complete |
| `IllegalReferenceCountException` | Decoded output shares input without retain | Use retainedSlice/retainedDuplicate or copy |
| Direct memory leak | Handler drops ByteBuf without releasing | Track ownership and clean up on all branches |
| Reply is String/POJO but write fails | Outbound encoder is not on path from ctx.write | Check handler order and write origin |
| EmbeddedChannel reads two outbound ByteBufs | LengthFieldPrepender emits header and payload separately | Combine them into one logical frame in tests |
| Tests pass but real sockets fail | Only unit-tested codecs, never ran accept/network | Add TCP integration tests |
| EventLoop lag spikes during parsing | Heavy parsing or blocking work | Limit size/CPU, offload to bounded executor |
| TLS reports invalid frames | FrameDecoder reading ciphertext instead of plaintext | Place SslHandler before decoder on inbound |
| UDP server has no child pipeline | UDP does not accept per datagram | Use DatagramChannel/DatagramPacket codecs |
| WriteFuture succeeds but client sends no ACK | Confusing local write with business completion | Design explicit response/ACK and timeout |

### How to Debug a Message

Log **Channel ID**, **request ID**, **raw readableBytes**, **frame size**, **message type**, **decode error code**, **outbound encoded bytes**, and Future completion timestamp. Do not dump sensitive payloads. Keep traces concise, sampled, and avoid excessive synchronous logging on the EventLoop.

## 19. Practice Exercises

### Exercise A — Identify Boundaries

A client sends two frames: PING and PONG. Netty receives a first chunk containing the entire PING frame plus the first two bytes of PONG's header; the second chunk contains the rest.

1. How many Commands should the Business Handler receive?
2. Which bytes must the decoder retain after the first chunk?
3. Why can't you rely on the number of channelRead calls?

### Exercise B — Choose a Codec

Choose among FixedLengthFrameDecoder, LineBasedFrameDecoder, DelimiterBasedFrameDecoder, or LengthFieldBasedFrameDecoder for each protocol:

- Binary records always 64 bytes long.
- Text chat using newlines to end lines.
- Protobuf payloads with a length prefix.
- Text protocol using `|END|`, where content itself may contain that marker.

Explain special considerations, especially escaping delimiters and length limits.

### Exercise C — Switch Byte Order

The protocol switches to a 4-byte little-endian length. Write a matching client and configure the decoder with the **ByteOrder.LITTLE_ENDIAN** overload if supported by your Netty version. Verify that decoder and encoder agree on byte order.

### Exercise D — Write a Safe Custom Decoder

Starting from SafeLengthFrameDecoder, add:

- A 2-byte magic and 1-byte version before the length field.
- Validation for maxPayload and non-negative payload length.
- Errors when magic or version is invalid.
- A test splitting the header across 3 input writes.

Do not use a blocking loop to wait for more bytes. Clearly state whether readerIndex may advance when a frame is incomplete.

### Exercise E — Ownership

Write a MessageToMessageDecoder<ByteBuf> that creates a new Request object and a variant that intentionally does `out.add(input)` without retaining. Explain why the second variant is buggy, then fix it with retainedDuplicate or copy depending on the use case.

### Exercise F — Test Two Inbound Frames

Create a single ByteBuf containing concatenated frames for PING and ECHO hello, and call EmbeddedChannel.writeInbound exactly once. Verify:

- Two commands are processed.
- Two logical responses are returned.
- With the example's LengthFieldPrepender setup, the test receives **four outbound ByteBufs**, two headers and two payloads.
- The test releases all ByteBufs obtained via readOutbound.

### Exercise G — Malformed UTF-8

Feed a frame with an invalid UTF-8 sequence, such as a leading byte of a multi-byte character missing continuation bytes. CommandDecoder using CodingErrorAction.REPORT must fail. Design an error policy: send an error response (if allowed by the protocol) or close the connection.

### Exercise H — TLS + Backpressure

Place SslHandler before the frame decoder on inbound and trace the outbound path. Predict the order of encryption/encoding. Add pending request limits, outbound buffer limits, and timeouts; specify conditions to pause/resume reading to prevent memory growth under slow downstream consumers.

### Exercise I — Protocol Version + Request ID

Extend the frame to include version, type, and request ID. Create a Command object holding requestId, and have business logic return a Reply carrying the same ID. Describe how to test two requests processed concurrently whose responses return out of order while the client still correlates them accurately.

## 20. Self-Assessment Questions

1. Why does TCP not preserve message boundaries?
2. How does framing differ from semantic decoding?
3. How many outputs can a single ByteToMessageDecoder.decode call emit?
4. How does ByteToMessageDecoder manage incomplete frame bytes?
5. Why use getInt(in.readerIndex()) instead of getInt(0) or readInt when peeking a header?
6. Which LengthFieldBasedFrameDecoder parameters must match the protocol specification?
7. With a 4-byte header and a maximum payload of 1024 bytes, what should maxFrameLength be?
8. How many outbound ByteBufs can LengthFieldPrepender emit for a single logical response?
9. Why should a ByteToMessageDecoder instance not be shared across multiple Channels?
10. How does MessageToMessageDecoder release its input?
11. When a decoder emits a derived ByteBuf, when is a retain required?
12. Why must UTF-8 decoding happen **after** framing?
13. How does ctx.writeAndFlush differ from channel.writeAndFlush in terms of outbound starting point?
14. Why should you test multiple frames inside a single raw ByteBuf?
15. What can EmbeddedChannel verify, and what can it not simulate?
16. Why does maxFrameLength not replace all protection against compression bombs?
17. When TLS is enabled, where does SslHandler sit relative to FrameDecoder?
18. Does UDP need TCP stream framing for each datagram?
19. Why is a successful writeFuture not an application ACK?
20. What problem can a fast codec without bounded queues lead to?

**Completion Criteria:** Learners can diagram and implement the full flow **TCP bytes → frame ByteBuf → Command object → business → Reply object → encoded bytes → framed TCP response**, handle split/coalesced input, preserve proper ByteBuf ownership, set sensible bounds, and use EmbeddedChannel to prove the codec works.

## 21. References and JavaDoc

- **Netty 4.1 — ChannelPipeline:** https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html — inbound/outbound event direction, handler positioning.
- **Netty 4.1 — ByteToMessageDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html — cumulation, decode, decodeLast, @Sharable notes.
- **Netty 4.1 — LengthFieldBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html — lengthFieldOffset/lengthAdjustment/initialBytesToStrip parameters.
- **Netty 4.1 — LengthFieldPrepender:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldPrepender.html — length-prefix encoder.
- **Netty 4.1 — MessageToMessageDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/MessageToMessageDecoder.html — message transformation and input ownership.
- **Netty 4.1 — MessageToMessageEncoder:** https://netty.io/4.1/api/io/netty/handler/codec/MessageToMessageEncoder.html — outbound transformation.
- **Netty 4.1 — MessageToByteEncoder:** https://netty.io/4.1/api/io/netty/handler/codec/MessageToByteEncoder.html — encode objects into ByteBuf.
- **Netty 4.1 — FixedLengthFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/FixedLengthFrameDecoder.html — fixed records.
- **Netty 4.1 — LineBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html — split frames by newline.
- **Netty 4.1 — DelimiterBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/DelimiterBasedFrameDecoder.html — split frames by delimiter.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — testing handlers without sockets.
- **Netty 4.1 — ByteBuf:** https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html — indices, byte order, retainedSlice/release.
- **Netty 4.1 — SslHandler:** https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html — TLS handler and handshakeFuture.
- **Netty Reference-counted objects:** https://netty.io/wiki/reference-counted-objects.html — ownership, retain, and release.

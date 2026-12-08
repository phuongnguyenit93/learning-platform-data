# Tracing a Message Through Both Read and Write Paths

## 1. From Request to Response: One Journey, Two Event Directions

A TCP client sends a **PING** message to a Netty server. The server must receive the bytes, frame the data, decode it into a message, process the request, and send back an **ACK:PING** reply. Looking at the code, the entire journey seems to consist of just one **channelRead0(...)** and one **ctx.writeAndFlush(...)**. In reality, the message traverses **two distinct event paths**:

- **Inbound (read direction):** events travel from **HeadContext** of ChannelPipeline toward handlers at **TailContext**. Decoders transform raw bytes into messages; business handlers may consume the message.
- **Outbound (write direction):** write operations travel **backward toward HeadContext**, starting from the calling **ChannelHandlerContext** or from **TailContext** if **channel.writeAndFlush(...)** is used. Encoders turn application messages into ByteBufs; the transport writes bytes onto the socket.

This is the topic **“Tracing a Message Through Both Read and Write Paths”**, in the **Pipeline** chapter, module **RUNTIME_NETWORK_ENGINE_NETTY**. The module focuses on asynchronous network servers/clients with **EventLoop**, **Channel**, **handlers**, **codecs**, **TCP/UDP** transports, **ByteBuf** management, reference counting, backpressure, TLS, **EmbeddedChannel** testing, and avoiding blocking the EventLoop.

> A request successfully processed by a handler does not mean the reply has reached the client application. Distinguish **receiving a message**, **producing a reply**, **completing Netty's write operation**, and **application-layer ACK**.

### Lesson Objectives

After studying, you can:

1. Accurately draw the **inbound** and **outbound** paths in the same pipeline, including each direction's start and end points.
2. Explain the roles of **HeadContext**, **TailContext**, **ChannelHandlerContext**, decoders, encoders, and business handlers.
3. Trace a TCP frame split across multiple reads and a response message augmented with a length prefix.
4. Distinguish **ctx.write(...)**, **ctx.writeAndFlush(...)** from **channel.write(...)**, **channel.writeAndFlush(...)**.
5. Interpret **ChannelFuture** results properly, preserve **ByteBuf** ownership, and avoid blocking the **EventLoop**.
6. Set up tracing with **message IDs**, and use **EmbeddedChannel** to verify step ordering without real sockets.

## 2. Components Participating in the Journey

A Netty **Channel** represents an I/O entity; for accepted TCP, typically one connection to one client. Each Channel has its own **ChannelPipeline**. A pipeline consists of sequential **ChannelHandlerContext** instances, each holding a handler and knowing its position in the pipeline.

~~~text
          Context list in a TCP child Channel

HEAD
  |
  v
WireTrace                (inbound + outbound)
  |
FrameDecoder             (inbound:   ByteBuf -> ByteBuf payload)
  |
FramePrepender           (outbound:  ByteBuf -> framed ByteBuf)
  |
StringDecoder            (inbound:   ByteBuf -> String)
  |
StringEncoder            (outbound:  String  -> ByteBuf)
  |
MessageTrace             (inbound + outbound)
  |
BusinessHandler          (inbound: request -> response)
  |
TAIL
~~~

Although handlers are listed top to bottom, Netty **does not invoke every handler in both directions**. Handlers only receive the event types they support. A **StringEncoder** can sit between two inbound handlers without ever receiving a **channelRead(...)** callback.

| Component | What does it observe or transform? | Path |
| --- | --- | --- |
| **HeadContext** | Connector between pipeline and Channel I/O operations | Inbound origin, outbound final destination |
| **WireTrace** | ByteBuf sizes near the transport | Both inbound and outbound |
| **LengthFieldBasedFrameDecoder** | Splits TCP byte stream by length field | Inbound |
| **LengthFieldPrepender** | Prepends length field to outgoing payload | Outbound |
| **StringDecoder** | Converts UTF-8 payload ByteBuf to String | Inbound |
| **StringEncoder** | Converts String response to UTF-8 ByteBuf | Outbound |
| **MessageTrace** | Observes application messages before/after business | Both inbound and outbound |
| **BusinessHandler** | Receives request, generates response | Consumes inbound and fires outbound |
| **TailContext** | Fallback endpoint for unhandled inbound events | Inbound end; starting point when calling write APIs on Channel |

### Head and Tail Are Anchors, Not Business Handlers

**HeadContext** enables Netty to perform actual I/O at the end of the outbound path. **TailContext** provides fallback handling for inbound messages not consumed by any handler; Netty may log a warning and release unhandled reference-counted objects. Never treat a request reaching TailContext as successful business processing.

For a TCP server, the pipeline described here belongs to the **accepted child SocketChannel**, configured via **ServerBootstrap.childHandler(...)**. The **parent ServerChannel's** pipeline handles accepting new connections, not decoding/handling TCP payload bytes from individual clients.

## 3. Inbound: From Socket to Business Handler

Consider an illustrative protocol with frames:

~~~text
+-----------------------------+-------------------------+
| 4-byte length (big-endian)  | N-byte UTF-8 payload    |
+-----------------------------+-------------------------+

Request frame: 00 00 00 04 | 50 49 4E 47
                           |  P  I  N  G
~~~

The length field holds the **payload byte count**, excluding the four header bytes themselves. A client sending **PING** writes **4-byte length = 4** followed by the **4 UTF-8 bytes of PING**. Total frame size is **8 bytes**.

### Step 1 — EventLoop Reads Data from TCP

The transport receives a read-ready signal, reads bytes from the socket into one or more **ByteBuf**s, and fires **channelRead(...)** events into the child pipeline. One TCP read is **not** one application message: it may hold part of a frame, multiple frames, or arbitrary slices.

For example, bytes enter the pipeline in two batches:

~~~text
Pipeline push #1: [00 00 00 04 50 49]    6 bytes
Pipeline push #2: [4E 47]                2 bytes

Combined:         [00 00 00 04 50 49 4E 47]
                  length = 4  P  I  N  G
~~~

### Step 2 — WireTrace Sees Raw Data

An observer near HeadContext receives the **ByteBuf** and can read **readableBytes()** to log each chunk's size. To forward the same message, the observer calls **ctx.fireChannelRead(msg)**.

This call **does not copy the ByteBuf**, does not increment the reference count, and does not “restart from the head of the pipeline.” It transfers execution to the **next inbound context**.

### Step 3 — FrameDecoder Holds Incomplete Frame Bytes

**LengthFieldBasedFrameDecoder(maxFrameLength, 0, 4, 0, 4)** reads 4 length bytes at offset 0 and **strips the 4 header bytes** from the emitted message. On receiving the first six bytes, the decoder has the full header yet only two payload bytes; it **does not emit a complete message yet**. When the final two bytes arrive, it emits **one ByteBuf containing PING** to the next step.

A handler placed before the decoder can see **two channelRead calls**, whereas a handler placed after the decoder sees only **one channelRead with the complete frame**. This is why **inbound callback count does not equal application request count**.

### Step 4 — StringDecoder Converts ByteBuf to String

**StringDecoder** receives the frame ByteBuf for PING and creates a UTF-8 **String** with value **PING**. The decoder manages ownership of the input ByteBuf per its API; the business handler does not need to manually release the old ByteBuf because it only receives a String.

For multi-field binary protocols, this step might be a Protobuf decoder or custom decoder returning a **request object**. The goal stays identical: business logic need not care how many TCP reads delivered those bytes.

### Step 5 — MessageTrace and BusinessHandler Process

**MessageTrace** observes String PING and calls **ctx.fireChannelRead(msg)**. **BusinessHandler** receives the request and produces **ACK:PING**. The handler consumes the message and **does not need to call fireChannelRead further**.

When a handler does not forward, clarify that it **intentionally consumes/drops** the message. For ByteBufs, a handler retaining ownership must release properly when swallowing a message; otherwise memory leaks occur.

~~~mermaid
flowchart LR
    A["TCP input: 8-byte frame"] --> H["HeadContext"]
    H --> W["WireTrace: ByteBuf"]
    W --> F["LengthFieldBasedFrameDecoder"]
    F --> D["StringDecoder"]
    D --> M["MessageTrace: PING"]
    M --> B["BusinessHandler: PING"]
    B --> R["Produces ACK:PING"]
~~~

**Note:** the diagram shows one fully assembled request. In practice, FrameDecoder may receive multiple byte chunks before emitting one message as pictured.

## 4. Outbound: From Response Back to Socket

Once the business handler decides on a response, it calls:

~~~java
ChannelFuture future = ctx.writeAndFlush("ACK:PING");
~~~

From here, Netty looks for **outbound handlers toward HeadContext**, without revisiting the business handler along the inbound path. In the sample pipeline:

~~~text
BusinessHandler:
    ctx.writeAndFlush("ACK:PING")
          |
          v
MessageTrace:         sees String "ACK:PING"
          |
          v
StringEncoder:        String -> ByteBuf (8-byte payload)
          |
          v
LengthFieldPrepender: emits 4-byte header and 8-byte payload
          |
          v
WireTrace:            sees two writes: 4-byte ByteBuf and 8-byte ByteBuf
          |
          v
HeadContext:          writes/flushes via TCP transport
~~~

Response ACK:PING has **8 ASCII bytes**; LengthFieldPrepender adds a 4-byte header **00 00 00 08**. The **total protocol-layer frame is 12 bytes**, though in Netty 4.1, **LengthFieldPrepender emits two separate outbound ByteBufs**: one buffer holding the 4-byte header and one buffer holding the 8-byte payload (with the payload retained per encoder contract). The TCP transport may transmit those two buffers in one or more writes; the peer must still rely on framing rather than write boundaries.

~~~text
00 00 00 08 | 41 43 4B 3A 50 49 4E 47
 length=8     A  C  K  :  P  I  N  G
~~~

Thus **for the very same request**, observers see **different representations of the data**:

| Trace point | Timing | Data type | Observed content |
| --- | --- | --- | --- |
| WireTrace inbound | Before frame decoder | ByteBuf | 6 bytes then 2 bytes |
| MessageTrace inbound | After decoder | String | PING |
| BusinessHandler | After decode and validate | String | PING |
| MessageTrace outbound | Before encoder | String | ACK:PING |
| WireTrace outbound | After encoder and prepender | ByteBuf | Two writes: 4-byte header, 8-byte payload; 12-byte total frame |

There is no contradiction when one observer reports **2 read events**, another reports **1 request**, and outbound has **1 write event**: they observe **different layers**.

## 5. Outbound Starting Point: ctx vs. channel

A rule that easily causes bugs is **the starting point of an outbound operation**:

| Call | Where outbound traversal starts | Typical use case |
| --- | --- | --- |
| **ctx.write(msg)** | Searches from the context **before the current context** toward Head | Handler wants writes to go through outbound handlers ahead of it |
| **ctx.writeAndFlush(msg)** | Same as above, plus requests flush | Returning a response from a business handler |
| **channel.write(msg)** | Starts at **TailContext**, searching toward Head | Caller outside a specific handler/context |
| **channel.writeAndFlush(msg)** | Starts at Tail, searches toward Head and flushes | Sending from a component owning the Channel |
| **ctx.pipeline().writeAndFlush(msg)** | Same starting point via pipeline API, from Tail | Sending from pipeline scope |

Suppose the pipeline order is:

~~~text
HEAD -> EncoderA(out) -> Business(in) -> AuditB(out) -> TAIL
~~~

- Calling **ctx.writeAndFlush(msg)** inside **Business**: outbound goes **EncoderA → Head**; **AuditB never sees** the event.
- Calling **channel.writeAndFlush(msg)**: traversal starts at Tail, so **AuditB → EncoderA → Head** can all run.

**Saying “outbound goes right-to-left” is not enough**; you must know **at which context** the operation starts. Therefore, when adding tracing, compression, signing, metrics, or encoders, verify the handler's position **relative to write call sites**.

### Why Install StringEncoder Ahead of BusinessHandler?

In the example, business calls **ctx.writeAndFlush(String)**. If StringEncoder sat **after** BusinessHandler, that operation would skip the encoder, leaving a String message that the transport cannot handle properly. Placing the encoder before business on the outbound path converts String into ByteBuf before writing.

### Inbound Handlers Can Initiate Outbound Writes

A **SimpleChannelInboundHandler<String>**, though an inbound handler, can still call **ctx.writeAndFlush(...)**. A handler does not need to implement an outbound interface to **initiate** writes; Netty locates matching outbound handlers on the pipeline segment ahead of that context.

## 6. write, flush, and ChannelFuture Have Distinct Meanings

**write(...)** passes a message into the outbound pipeline, possibly buffering it; **flush()** requests pushing queued writes down to the transport when possible. **writeAndFlush(...)** combines both operations.

~~~java
ChannelFuture a = channel.write(firstMessage);
ChannelFuture b = channel.write(secondMessage);
channel.flush();

a.addListener((ChannelFutureListener) done -> {
    if (!done.isSuccess()) {
        System.err.println("First write failed: " + done.cause());
    }
});
b.addListener((ChannelFutureListener) done -> {
    if (!done.isSuccess()) {
        System.err.println("Second write failed: " + done.cause());
    }
});
~~~

In the code above, **firstMessage** and **secondMessage** are assumed to be types handled by the pipeline. Each write's future reports its individual operation result; **channel.flush()** does not return a single ChannelFuture for the whole batch.

### How Far Does ChannelFuture Completion Go?

A **ChannelFuture** from **writeAndFlush(...)** completes when the write finishes under **Netty/transport semantics**:

- **isSuccess()**: Netty's write operation succeeded.
- **cause()**: reason if the operation failed.
- **addListener(...)**: callback when the result is ready; no thread blocking needed.

It is **not** proof that:

- The TCP peer has read the data.
- The client decoder finished creating the response object.
- The client wrote data to its database.
- The client application confirmed a business transaction.

For requirements needing confirmation, add **request IDs**, **response IDs**, or ACKs at the application protocol layer. Transport **TCP ACKs** do not replace business ACKs either.

### Do Not Wait on writeFuture Inside the EventLoop

~~~java
// WRONG inside channelRead0 or any EventLoop callback:
ctx.writeAndFlush(response).sync();
~~~

Calling **sync()/await()/get()** on the EventLoop risks blocking or deadlocking: the very EventLoop waiting may need to run to complete that write. Proper pattern:

~~~java
ctx.writeAndFlush(response)
   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
~~~

A **ChannelFutureListener** is typically notified on the Future/Channel's executor; listeners must also be **short and non-blocking**. In the example below, the listener closes the Channel on write failure; production systems may need different policies.

## 7. End-to-End Example: TCP Server Tracing Both Directions

This Java example uses **Netty 4.1.x**. To run it, the project needs the corresponding Netty module dependencies; in a small lab, **io.netty:netty-all** from a single 4.1.x version can be used. The server binds **127.0.0.1:9000** for local use only.

Example design choices:

- Protocol: **4-byte length field + UTF-8 payload**.
- Request: **PING**; response: **ACK:PING**.
- **WireTrace** observes ByteBufs near transport (both read and write).
- **MessageTrace** observes Strings at the application layer (both read and write).
- **ReplyHandler** consumes String and returns response via **ctx.writeAndFlush(...)**.
- **TraceSink** is a learning callback: production requires bounded logging/metrics and avoiding sensitive payloads.

### 7.1. Java Code

**RoundTripTraceServer.java**

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.ChannelPromise;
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
import java.util.function.Consumer;

public final class RoundTripTraceServer {
    // maxFrameLength includes the 4-byte header.
    static final int MAX_FRAME_BYTES = 1024 + 4;

    static final class WireTrace extends ChannelDuplexHandler {
        private final Consumer<String> trace;

        WireTrace(Consumer<String> trace) {
            this.trace = trace;
        }

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            if (msg instanceof ByteBuf) {
                trace.accept("wire.in:" + ((ByteBuf) msg).readableBytes());
            }
            // Forward the exact object; do not release.
            ctx.fireChannelRead(msg);
        }

        @Override
        public void write(ChannelHandlerContext ctx, Object msg,
                          ChannelPromise promise) {
            if (msg instanceof ByteBuf) {
                trace.accept("wire.out:" + ((ByteBuf) msg).readableBytes());
            }
            // Preceding layer/transport completes the original promise.
            ctx.write(msg, promise);
        }
    }

    static final class MessageTrace extends ChannelDuplexHandler {
        private final Consumer<String> trace;

        MessageTrace(Consumer<String> trace) {
            this.trace = trace;
        }

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            if (msg instanceof String) {
                trace.accept("message.in:" + msg);
            }
            ctx.fireChannelRead(msg);
        }

        @Override
        public void write(ChannelHandlerContext ctx, Object msg,
                          ChannelPromise promise) {
            if (msg instanceof String) {
                trace.accept("message.out:" + msg);
            }
            ctx.write(msg, promise);
        }
    }

    static final class ReplyHandler
            extends SimpleChannelInboundHandler<String> {
        private final Consumer<String> trace;

        ReplyHandler(Consumer<String> trace) {
            this.trace = trace;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String request) {
            trace.accept("business.in:" + request);
            ctx.writeAndFlush("ACK:" + request)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            trace.accept("pipeline.error:" +
                cause.getClass().getSimpleName());
            ctx.close();
        }
    }

    static void installPipeline(ChannelPipeline p,
                                Consumer<String> trace) {
        p.addLast("wireTrace", new WireTrace(trace));
        p.addLast("frameDecoder",
            new LengthFieldBasedFrameDecoder(
                MAX_FRAME_BYTES, 0, 4, 0, 4));
        p.addLast("framePrepender",
            new LengthFieldPrepender(4));
        p.addLast("stringDecoder",
            new StringDecoder(StandardCharsets.UTF_8));
        p.addLast("stringEncoder",
            new StringEncoder(StandardCharsets.UTF_8));
        p.addLast("messageTrace", new MessageTrace(trace));
        p.addLast("business", new ReplyHandler(trace));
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
                    protected void initChannel(SocketChannel ch) {
                        Consumer<String> sink = event ->
                            System.out.println(
                                ch.id().asShortText() + " " + event);
                        installPipeline(ch.pipeline(), sink);
                    }
                });

            Channel listening = server.bind(
                new InetSocketAddress("127.0.0.1", 9000))
                .sync() // Wait on main thread, not inside EventLoop.
                .channel();

            System.out.println("Listening: 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### 7.2. Why Does This Handler Installation Order Work?

In **HEAD → TAIL** list order, we deliberately install:

~~~text
wireTrace -> frameDecoder -> framePrepender
  -> stringDecoder -> stringEncoder -> messageTrace -> business
~~~

**Inbound** skips **framePrepender** and **stringEncoder**. Those two handlers only support outbound. The actual inbound sequence is:

~~~text
wireTrace (raw ByteBuf)
 -> frameDecoder (payload ByteBuf)
 -> stringDecoder (String)
 -> messageTrace (String)
 -> business (String)
~~~

**Outbound** starts at **business**'s context and goes backward:

~~~text
messageTrace (String)
 -> stringEncoder (payload ByteBuf)
 -> framePrepender (ByteBuf with length header)
 -> wireTrace (frame ByteBuf)
 -> HEAD (transport)
~~~

If **messageTrace** were placed **before stringEncoder** in the list, outbound messageTrace would see a ByteBuf instead of a String, depending on write position. If **wireTrace** were placed **after frameDecoder**, the observer would no longer see raw data right before decoding. A tracing handler's position determines **the meaning of what it measures**.

### 7.3. Distinguishing Illustrative Tracing from Production Logging

The code uses **System.out.println** and logs raw payloads because the data is **PING/ACK:PING** on loopback. This is not how production logging should behave for services handling large or sensitive payloads:

- Never directly log tokens, passwords, personal data, or uncontrolled request contents.
- Prefer **Channel ID, message ID, message type, byte count, timestamp, error code, and latency**.
- Use bounded asynchronous logging/metrics, sampling, rate limits, and retention policies.
- Never turn tracing into long blocking work on the EventLoop; one EventLoop serves multiple Channels.

## 8. Testing the Inbound–Outbound Path with EmbeddedChannel

**EmbeddedChannel** lets you feed ByteBufs into a pipeline, retrieve outbound ByteBufs, and verify **handler event order**. No real socket is opened, keeping tests independent of port 9000.

The JUnit 5 test below sits in the same package as **RoundTripTraceServer** to access **installPipeline(...)**.

**RoundTripTraceServerTest.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class RoundTripTraceServerTest {
    @Test
    void splitRequestTraversesInboundAndOutboundInExpectedOrder() {
        List<String> events = new ArrayList<>();
        EmbeddedChannel channel = new EmbeddedChannel();
        RoundTripTraceServer.installPipeline(
            channel.pipeline(), events::add);

        ByteBuf responseHeader = null;
        ByteBuf responsePayload = null;
        try {
            // Length=4 header and first two bytes of PING.
            ByteBuf part1 = Unpooled.buffer()
                .writeInt(4)
                .writeBytes(new byte[] {'P', 'I'});
            channel.writeInbound(part1);
            assertNull(channel.readOutbound());

            // Remaining two bytes trigger decoder to emit one complete frame.
            channel.writeInbound(
                Unpooled.copiedBuffer(
                    "NG", StandardCharsets.UTF_8));

            // LengthFieldPrepender emits header and payload separately.
            responseHeader = channel.readOutbound();
            responsePayload = channel.readOutbound();
            assertNotNull(responseHeader);
            assertNotNull(responsePayload);
            assertEquals(8, responseHeader.readInt());
            assertEquals("ACK:PING",
                responsePayload.toString(StandardCharsets.UTF_8));
            assertNull(channel.readOutbound());

            assertEquals(Arrays.asList(
                "wire.in:6",
                "wire.in:2",
                "message.in:PING",
                "business.in:PING",
                "message.out:ACK:PING",
                "wire.out:4",
                "wire.out:8"
            ), events);
        } finally {
            if (responseHeader != null) {
                // readOutbound transferred ownership to the test.
                responseHeader.release();
            }
            if (responsePayload != null) {
                responsePayload.release();
            }
            channel.finishAndReleaseAll();
        }
    }
}
~~~

### Meaning of the Assertions

The test verifies every key point:

1. **WireTrace** receives two raw TCP chunks of **6** and **2 bytes**.
2. **FrameDecoder** does not forward the request to business after the first chunk.
3. Once enough bytes arrive, **MessageTrace** sees only one String PING.
4. **BusinessHandler** receives PING **once**.
5. The response passes through **MessageTrace outbound** while still a String.
6. **StringEncoder + LengthFieldPrepender** produce a **12-byte** logical frame; **WireTrace outbound** separately observes the 4-byte header and 8-byte payload emitted by the prepender.
7. The test reads **two outbound ByteBufs** and calls **release() on both** to avoid leaks.

The test **does not prove** the kernel wrote data to the network, the peer received the reply, or that a Netty EventLoopGroup scales across thousands of connections. That belongs to integration and load tests with real sockets.

### Additional Tests You Should Add

Build an input with **two consecutive frames in one ByteBuf**, such as PING and PONG. Assert **two message.in events**, **two business.in events**, and **two logical outbound frames** (with LengthFieldPrepender in this example, normally **four outbound ByteBufs**: two headers and two payloads). Add a case where **frame length exceeds MAX_FRAME_BYTES**; verify the decoder raises an error, the Channel closes per policy, and **no ByteBuf is retained**.

For encoder-failure tests, insert an outbound handler that calls **promise.tryFailure(cause)** before forwarding to the transport, verifying ChannelFutureListener sees the failure. Never call **setSuccess()** prematurely when a handler still forwards **ctx.write(msg, promise)**.

## 9. Should You Attach a Message ID to Trace the Full Round Trip?

A **Channel ID** identifies a connection, **not each individual request**. If a single Channel processes overlapping requests, logging only Channel ID will not correlate inbound requests with outbound responses.

A real protocol can include a **request ID** in decoded messages or metadata:

~~~text
Request  {id=41, command="PING"}
Response {id=41, result="ACK:PING"}

Request  {id=42, command="FETCH"}
Response {id=42, result="..." }
~~~

When both requests and responses carry IDs, you can measure milestones:

| Milestone | Observed event | Meaning |
| --- | --- | --- |
| T1 | Inbound frame emitted by decoder | Complete message received from byte stream |
| T2 | Business handler starts processing | Business execution start time |
| T3 | Business handler builds response and calls write | Result ready to send |
| T4 | ChannelFuture write completes | Netty/transport write completion |
| T5 | Client confirms processing (if any) | Dedicated business ACK |

**T1 through T4** can be measured on the server; **T5** requires defining an ACK protocol. Do not call the difference between **T1 and T4** “network round-trip latency”; that is only part of server-side latency.

### Note on Multiple Asynchronous Requests

If the business handler offloads work to a **bounded executor**, request 42 may finish before request 41. Even though inbound reads are sequential, **business completion order and outbound response order are not automatically identical to inbound order** once offloaded. The protocol needs one of two approaches:

- Carry a **request ID** so the client correlates responses, permitting out-of-order replies.
- Enforce **response ordering** using a per-Channel coordinator when the protocol requires it, while bounding queues and timeouts.

Never store a “latest request ID” in a single mutable field on the handler if a Channel can have multiple requests in flight; responses could be tagged with the wrong ID.

## 10. Observing Errors and Lifecycle in Both Directions

A request fails to complete the full journey whenever one of these occurs:

| Failure point | What you observe | How to handle |
| --- | --- | --- |
| Socket closes mid-frame | WireTrace sees bytes, no message.in | Decoder/close policy handles incomplete frames |
| Frame length exceeds limit | Decoder reports error | Log error code, close or resync per protocol |
| Decoder sees invalid data | Fails to build request object | Handle exception; do not send corrupt data to business |
| Validation rejects | MessageTrace may see request; business does not | Define error reply or drop, release properly |
| Business handler throws exception | No valid message.out | `exceptionCaught`, handle failure and close if needed |
| Encoder/outbound handler rejects | message.out appears, no wire.out | Observe promise/ChannelFuture failure |
| Transport write fails | wire.out appears, writeFuture fails | Close/retry per policy; do not assume peer received nothing |
| Client reads slowly | Pending outbound grows, writable=false | Backpressure, queue/byte limits, timeouts |

### channelReadComplete Is Not Response Complete

**channelReadComplete()** marks the end of a read cycle performed by Netty/transport. It does not confirm a full frame arrived, business finished, or replies flushed to the peer.

Similarly, **channelInactive()** indicates the Channel is no longer active, not “transaction complete.” If a request needs strong guarantees, design transaction state and ACKs at the application layer.

### Use exceptionCaught Within Its Scope

An inbound handler can forward errors via **ctx.fireExceptionCaught(cause)**. The terminal handler owns final policy: recording metrics, sending an error notice, releasing resources, or closing the Channel. Never swallow exceptions just to keep tracing running once a decoder loses framing sync.

## 11. ByteBuf Ownership Across the Pipeline

The word “message” hides an important detail: at different spots, data may be a **ByteBuf**, **String**, **POJO**, **DatagramPacket**, or another object. Each type has its own ownership contract.

| Scenario | Rule |
| --- | --- |
| Observer **only inspects** ByteBuf and calls **ctx.fireChannelRead(msg)** | **Do not release** or needlessly retain; transfer existing ownership |
| Outbound handler **only traces** and calls **ctx.write(msg, promise)** | Do not complete promise early; do not release message after forwarding |
| Handler **swallows** ByteBuf | Release held ownership, usually via **ReferenceCountUtil.release(msg)** |
| **SimpleChannelInboundHandler<ByteBuf>** receives data | By default, auto-releases inbound after **channelRead0** |
| Auto-releasing handler wants to echo same ByteBuf | **retain()** before sending so outbound holds a valid reference count |
| Test **readOutbound()** receives ByteBuf | Test must release buffer after asserting |
| Decoder converts ByteBuf to String | Decoder manages source ByteBuf; String has no Netty reference count |

### Small Example: Directly Echoing ByteBuf

~~~java
final class RawEchoHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // SimpleChannelInboundHandler auto-releases inbound msg by default.
        // retain() creates ownership for the outbound pipeline.
        ctx.writeAndFlush(msg.retain())
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}
~~~

Do not mechanically add **retain()** to every handler. If a **ChannelInboundHandlerAdapter** forwards a ByteBuf to outbound without auto-releasing inbound, an extra retain without a matching release causes a leak. Always map out **who owns the reference count** at every handoff.

### Warning on Tracing ByteBuf

**ByteBuf.toString(...)**, **readBytes(...)**, or **readByte()** have different effects. Specifically, **read*** methods advance **readerIndex** and cause downstream decoders to see truncated payloads. Tracing must never accidentally alter message contents or read indices.

When taking a debug snapshot, use read methods that **do not advance readerIndex** with a strict size cap; never dump huge or sensitive ByteBufs on the hot path. In the example code, **WireTrace** only reads **readableBytes()** so content stays untouched.

## 12. Backpressure and TLS Make the Round-Trip More Complex

### 12.1. Backpressure

A server can receive requests faster than it can process them, or produce responses faster than clients read them. This swells inbound task queues, outbound buffers, and memory even when every callback is asynchronous.

- **Line/length frame limits** protect decoders from unbounded payloads.
- **Bounded executor queues** limit work offloaded from the EventLoop.
- **Channel.isWritable()** and **WriteBufferWaterMark** reflect Netty-level writability conditions, signaling to throttle outbound message producers.
- **channelWritabilityChanged(...)** lets handlers check when to resume producing from **bounded** queues.
- **AUTO_READ=false** can reduce inbound pressure if paired with a **clear policy to re-enable reads**; never turn it off and forget to re-enable.

**Never call sync()/await(), Thread.sleep(...), or busy-wait to “wait for the socket to become ready” on the EventLoop**. One EventLoop serves many Channels; blocking one callback spikes latency for other Channels.

### 12.2. TLS

When a server uses TLS, **SslHandler** typically sits near the head of the child pipeline, **before the frame decoder**:

~~~text
Inbound:
socket ciphertext -> WireTrace -> SslHandler (decrypt)
  -> FrameDecoder -> StringDecoder -> MessageTrace -> business

Outbound:
business -> MessageTrace -> StringEncoder -> FramePrepender
  -> SslHandler (encrypt) -> WireTrace -> socket ciphertext
~~~

Here, WireTrace sits **before SslHandler on inbound**, so it sees **ciphertext**, not plaintext PING payloads. Outbound correspondingly sees **encrypted** data. TLS record/handshake overhead makes wire byte counts differ from application frame lengths.

**A successful TCP connect/accept does not mean TLS handshake is complete**; with SslHandler, monitor handshake futures and enforce dedicated timeouts. Never infer from outbound traces that the peer verified certificates or completed business logic.

### 12.3. UDP

With UDP, Netty typically receives **DatagramPacket** containing **content()**, **sender()**, and **recipient()**. Each datagram has an independent boundary, so TCP length-field decoders are unnecessary just to separate two datagrams.

~~~text
Inbound UDP: DatagramChannel -> PacketTrace -> DatagramHandler
Outbound UDP: DatagramHandler -> PacketTrace -> DatagramChannel
~~~

Tracing must preserve sender/recipient addresses per packet rather than assuming one accepted child Channel per client like TCP. Datagrams can be lost, reordered, or dropped when receive buffers overflow; **a successful UDP write ChannelFuture does not prove the datagram arrived**. Reference-counting rules for **DatagramPacket/ByteBufHolder** still apply.

## 13. Common Mistakes When Tracing

**Mistake 1 — Assuming inbound always reaches TailContext.** Business handlers usually consume messages; once handled, they do not have to call `fireChannelRead`.

**Mistake 2 — Expecting equal channelRead counts at every position.** Frame decoders may buffer multiple raw reads before emitting one message, or emit multiple messages from one raw read.

**Mistake 3 — Reading data in traces and advancing readerIndex.** Traces can break frame decoders. Observation must not mutate messages unintentionally.

**Mistake 4 — Placing an outbound observer after business and calling ctx.writeAndFlush.** The observer is not on the outbound path starting from business's context; relocate it or use `channel.writeAndFlush` if semantics fit.

**Mistake 5 — Treating writeFuture success as client ACK.** It only reflects Netty/transport operation state; application ACKs require dedicated messages and correlation IDs.

**Mistake 6 — Calling setSuccess on ChannelPromise immediately when forwarding.** When calling **ctx.write(msg, promise)**, let the next layer/transport complete the promise. Early `setSuccess` hides real errors.

**Mistake 7 — Tracing ByteBuf and forgetting ownership.** Forwarding then releasing can use freed buffers; retaining without releasing leaks direct memory.

**Mistake 8 — Attaching a mutable trace list to a handler shared across Channels.** Two Channels can run concurrently on different EventLoops. Scope traces per Channel/request or use bounded thread-safe sinks.

**Mistake 9 — Logging unbounded payloads on the EventLoop.** Leaks sensitive data and creates blocking I/O / log floods. Log metadata or controlled samples.

**Mistake 10 — Assuming EmbeddedChannel simulates real networks.** It verifies pipelines; kernel sockets, TLS handshakes, packet loss, and throughput require integration and load tests.

## 14. Practice Exercises

### Exercise A — Redraw the Paths

Given pipeline:

~~~text
HEAD -> RawTrace -> FrameDecoder -> FrameEncoder
  -> MessageDecoder -> MessageEncoder -> BizTrace -> BizHandler -> TAIL
~~~

1. Draw the inbound path when a valid TCP frame arrives.
2. Draw the outbound path when **BizHandler** calls **ctx.writeAndFlush(response)**.
3. Identify which outbound handler would not run if placed **after BizHandler**.
4. Indicate whether each trace sees **ByteBuf** or **String**.

### Exercise B — One Frame Split Across Three Reads

Replace the test input with three chunks:

~~~text
Read #1: 00 00
Read #2: 00 04 50
Read #3: 49 4E 47
~~~

Predict how many **wire.in**, **message.in**, **business.in**, and **wire.out** events occur. Run the test and explain when the decoder emits the complete message.

### Exercise C — Two Requests in One ByteBuf

Pack two frames PING and PONG into one ByteBuf and pass it to **writeInbound(...)**. Verify two replies ACK:PING and ACK:PONG with exact length prefixes. Distinguish the **raw read event count** from the **decoded request event count**.

### Exercise D — Moving MessageTrace

Move **MessageTrace** before **StringDecoder** and **StringEncoder**. Describe what message types the handler observes on inbound/outbound, then update the code to log only **data type and size** instead of assuming String.

### Exercise E — Adding Request IDs

Replace plain String requests with **Request(id, command)** and responses **Response(id, result)**. Describe how to add decoders/encoders, log IDs in both directions, measure **T1→T4**, and distinguish that from client application ACKs.

### Exercise F — Simulating Write Failure

Add an outbound handler that rejects messages containing a special marker, **releases the object if owned and swallows the message**, and calls **promise.tryFailure(...)**. Verify the listener receives the failure, no outbound ByteBuf is emitted, the Channel applies the error policy properly, and zero reference leaks remain.

### Exercise G — Tracing Under Backpressure

Suppose a client stops reading while the server keeps producing 10,000 responses. Design trace/metric indicators covering **pending outbound bytes**, **isWritable()**, **write completion failures**, business queue depth, and latency. Explain how to bound and pause the producer without blocking the EventLoop.

### Self-Assessment Questions

1. Where do inbound events start in ChannelPipeline?
2. Why does outbound normally traverse in the opposite direction from inbound?
3. How do **ctx.writeAndFlush(...)** and **channel.writeAndFlush(...)** differ in starting point?
4. Why can two raw reads produce only one callback in the business handler?
5. Why must FrameDecoder hold data until all 4 length bytes and the full payload arrive?
6. Where must StringEncoder sit so responses from business context are converted to ByteBuf?
7. When an outbound handler forwards **ctx.write(msg, promise)**, who should complete the promise?
8. Does **channelReadComplete** guarantee a complete application request has been assembled?
9. Why does EmbeddedChannel's **readOutbound()** require the test to manage reference counts?
10. Why shouldn't a successful writeFuture be treated as proof that the peer's transaction succeeded?
11. With TLS, which side's observer sees ciphertext and which sees plaintext?
12. Why are request IDs necessary when one Channel has multiple in-flight requests?

**Completion criteria:** Learners can trace a request **from raw ByteBuf through decoders to business**, trace responses **from String through encoders and framing back to transport**, verify paths with **EmbeddedChannel**, explain **ChannelFuture** results, and avoid mistakes in **ownership, handler order, log security, or EventLoop blocking**.

## 15. Reference Documentation

- **Netty 4.1 — ChannelPipeline:** https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html — inbound/outbound order and pipeline modifications.
- **Netty 4.1 — ChannelHandlerContext:** https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html — write/fire event starting points.
- **Netty 4.1 — ChannelDuplexHandler:** https://netty.io/4.1/api/io/netty/channel/ChannelDuplexHandler.html — observing both directions.
- **Netty 4.1 — LengthFieldBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html — TCP frame splitting.
- **Netty 4.1 — LengthFieldPrepender:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldPrepender.html — outbound length prefixing.
- **Netty 4.1 — ChannelFuture:** https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html — asynchronous network operation outcomes.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — testing handler flows without sockets.
- **Netty 4.1 — ByteBuf:** https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html — reader/writer indices, refCnt, and memory.

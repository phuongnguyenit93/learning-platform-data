# Inbound Event Flow from Start to End of the Pipeline

## 1. Where Does a Byte Go When Entering Netty?

Suppose a TCP client sends the string `PING\n` to a Netty server. On the server side, bytes from the socket are read by the transport into a **ByteBuf**, then enter the **ChannelPipeline** of that connection. A frame decoder determines the end of the line; a decoder converts the payload into a **String**; the business handler receives the `PING` message and decides how to respond.

This flow consists of separated responsibilities:

1. **Transport and EventLoop** receive the socket-readable signal and perform non-blocking I/O operations.
2. **Channel** represents a specific TCP connection; each Channel has one **ChannelPipeline**.
3. **Inbound handlers** receive events in pipeline order and can transform, forward, handle, or intentionally drop messages.
4. **Business handler** processes the decoded message; if it produces a response, it performs an **outbound** operation going in the opposite direction.

That is the subject of the lesson **“Inbound Event Flow from Start to End of the Pipeline”** in the **Pipeline** chapter, belonging to module **RUNTIME_NETWORK_ENGINE_NETTY**. The module focuses on building asynchronous network clients/servers with Netty, understanding **EventLoop, Channel, handler, codec, TCP/UDP**, while managing **ByteBuf, reference counting, backpressure, TLS**, testing with **EmbeddedChannel**, and avoiding blocking the EventLoop.

### Learning Objectives

Learners can:

- Accurately describe the path **socket → Channel → HeadContext → inbound handlers → final handler**, including the position of **TailContext**.
- Distinguish **channelRead** (data/message), **channelReadComplete** (end of a read cycle), **channelActive**, **userEventTriggered**, and **exceptionCaught**.
- Explain when to call **ctx.fireChannelRead(msg)**, when a handler is allowed to consume a message, and who is responsible for releasing a **ByteBuf**.
- Assemble a pipeline consisting of **frame decoder, String decoder, validator, business handler, and String encoder**, understanding why an outbound encoder does not handle inbound events.
- Write and test a pipeline using **EmbeddedChannel**, including fragmented TCP byte streams, multiple frames at once, and rejected data.

## 2. What Is ChannelPipeline Actually?

**ChannelPipeline** is a chain of **ChannelHandlerContext** instances, each wrapping a **ChannelHandler** and linked to the other contexts. A pipeline belongs to a **Channel**; two accepted TCP connections will have two separate pipelines, even though they may reuse certain handlers that are safe to share.

Conceptually, a pipeline has **HeadContext** at the start and **TailContext** at the end:

~~~text
                      A ChannelPipeline
            (in the order handlers are installed)

Socket -> [HEAD] -> [RawProbe] -> [FrameDecoder] -> [StringDecoder]
                                                   |
              [TAIL] <- [CommandHandler] <- [Validator] <- [StringEncoder]

Inbound:  HEAD -----------------------------------------------> TAIL
          (only handlers supporting inbound events are invoked)

Outbound: TAIL <----------------------------------------------- HEAD
          (outbound traversal path depends on the write/flush starting point)
~~~

The diagram shows the list order, **not that every handler receives every event**. When Netty searches for a handler for an inbound event, it only invokes contexts that support **inbound** and skips handlers that only support **outbound**. Similarly, an outbound operation skips handlers that only support inbound.

For example, a **StringEncoder** is an outbound handler; even though it sits between **StringDecoder** and **Validator** in the list, a **channelRead** event passes through without calling `StringEncoder.write(...)`. When the business handler writes a response `String`, the outbound path can then pass through StringEncoder to produce a ByteBuf.

### What Do HeadContext and TailContext Do?

**HeadContext** is the link connecting the pipeline to the Channel's underlying I/O operations. Data read by the transport is fired into the pipeline from the head; outbound operations also eventually travel back to the head to perform writes through the Channel.

**TailContext** is the fallback endpoint for inbound events. If a message travels all the way through the pipeline without being consumed by any handler, Netty treats it as an **unhandled inbound message**; TailContext's default handling path releases reference-counted messages and may log a warning. You should not rely on TailContext as a business handler, nor treat “reaching tail” as a successful processing result.

**Distinguishing three concepts:**

| Concept | Object | Responsibility |
| --- | --- | --- |
| **Channel** | A socket/connection or I/O entity | Read/write, connection state, EventLoop, address |
| **ChannelPipeline** | Chain of contexts attached to a Channel | Coordinates inbound/outbound event flow |
| **ChannelHandlerContext** | Position of a handler in the pipeline | Invokes the next handler, accesses Channel/executor, fires events |

A **ChannelHandler** is the processing code; a **ChannelHandlerContext** is the position where that handler is attached to the pipeline. For sharable handlers, the same handler instance can reside in multiple pipelines, but each attachment has its own context.

## 3. Stage-by-Stage Inbound Flow

~~~mermaid
flowchart TD
    A["TCP socket receives a byte chunk"] --> B["EventLoop / transport reads ByteBuf"]
    B --> C["HeadContext fires channelRead"]
    C --> D["RawProbe: observes, fireChannelRead"]
    D --> E["LineBasedFrameDecoder: accumulates and splits lines"]
    E --> F["StringDecoder: ByteBuf → String"]
    F --> G["Validator: forwards or rejects"]
    G -->|Valid| H["CommandHandler: processes message"]
    G -->|Invalid| I["Error reply / drop per policy"]
    H --> J["writeAndFlush: outbound toward Head"]
    H -.-> K["Message consumed, no need to reach Tail"]
~~~

### Stage A — Transport Receives Data

When a TCP socket has readable data, the Channel's EventLoop can read one or more byte chunks into a **ByteBuf**. Netty turns the read chunks into **channelRead(ctx, msg)** events on the pipeline.

A single **channelRead** may contain:

- Only part of an application message.
- Exactly one message.
- Multiple messages concatenated in the same ByteBuf.

This is normal because **TCP is a byte stream** and does not preserve the boundaries of each client `send` call. **Do not treat each channelRead callback as a complete TCP request.**

### Stage B — HeadContext Starts the Inbound Flow

The pipeline finds the first inbound handler. If the first handler is **RawProbe**, it receives the raw **ByteBuf**. It can measure `readableBytes()`, record metrics or diagnostics, and then call:

~~~java
ctx.fireChannelRead(msg);
~~~

This call fires the same event **from the current context to the next inbound handler**; it does not create an extra copy of the ByteBuf and does not automatically increment the reference count.

### Stage C — Framing Decoder Creates Message Boundaries

A **LineBasedFrameDecoder** accumulates bytes across multiple reads until it encounters a newline character; when a complete frame is available, it emits each line's **ByteBuf** to the next handler. One `channelRead` entering the decoder can produce **0, 1, or many** outgoing `channelRead` events.

For example:

~~~text
TCP read #1: "HE"
    |
LineBasedFrameDecoder: no newline yet -> no frame emitted

TCP read #2: "LLO\nPING\n"
    |
LineBasedFrameDecoder:
    +--> ByteBuf("HELLO")
    +--> ByteBuf("PING")
~~~

**LineBasedFrameDecoder** has a length limit to avoid buffering an overly large or never-ending line. For binary protocols, **LengthFieldBasedFrameDecoder** or another decoder can be used. The frame structure is a protocol convention, independent of how the kernel splits reads.

### Stage D — Message Decoder Changes Representation

**StringDecoder** receives the ByteBuf of one line and converts it to a **UTF-8 String**. Downstream handlers can work with `"HELLO"` instead of manually manipulating `readerIndex`, `writerIndex`, and ByteBuf memory.

The transformation **ByteBuf → String** also changes the ownership concern: the decoder is responsible for managing the input buffer according to its contract, while a plain String has no reference counting.

### Stage E — Validation and Business Handler

**Validator** checks whether the message is valid. For a valid message, it calls **ctx.fireChannelRead(msg)** to send the String to the business handler. For an invalid message, it can **consume** the data and return an error; when consuming a reference-counted object itself, it must ensure the object is properly released.

**CommandHandler** is typically the terminal handler consuming a decoded request. If it extends **SimpleChannelInboundHandler<String>**, the **channelRead0(ctx, line)** callback receives the String; by default, this class automatically releases the inbound message after the callback. For String, release is a no-op, but for ByteBuf/DatagramPacket this is critical.

A handler that **has finished processing a request** is not required to call `fireChannelRead`. “Inbound flow going from start to end” means each event **can be passed through the chain of inbound handlers**, not that it must reach TailContext.

## 4. How Are Events Forwarded?

### 4.1. ctx.fireChannelRead Starts from the Current Position

Consider the pipeline:

~~~text
Head -> A(inbound) -> B(inbound) -> C(inbound) -> Tail
~~~

Handler A receives a message and calls `ctx.fireChannelRead(msg)`; Netty locates the **next inbound handler after A**, which is B. If B also calls `ctx.fireChannelRead(msg)`, the event continues to C. If B consumes the message, C does not receive that event.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class PassThroughHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Observe the message only; do not release it when forwarding.
        ctx.fireChannelRead(msg);
    }
}
~~~

### 4.2. pipeline.fireChannelRead Starts from the Beginning of the Pipeline

`ctx.pipeline().fireChannelRead(msg)` fires the event from the **beginning of the pipeline**, rather than from the current handler's context. Calling it inside a handler currently processing a message without a termination condition easily creates **repeated processing or infinite recursion**:

~~~java
// WRONG when intending to pass to the handler immediately after yourself:
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.pipeline().fireChannelRead(msg); // Starts over from the head.
}
~~~

To pass a message to the next step, use **ctx.fireChannelRead(msg)**. Only fire from the beginning of the pipeline when intentionally designing a new event or needing to restart while guaranteeing no loop is created.

### 4.3. Not Forwarding Is Also a Decision

For example, if a handler processes the **PING** command and does not want other handlers to receive it, it can stop propagation. However, if the message is a ByteBuf, stopping without releasing will leak:

~~~java
import io.netty.util.ReferenceCountUtil;

@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (shouldDrop(msg)) {
        ReferenceCountUtil.release(msg); // Drop the message owned by this handler.
        return;
    }
    ctx.fireChannelRead(msg); // Hand over ownership onward; do not release here.
}
~~~

The snippet above illustrates the **ownership rule**. `shouldDrop` is a hypothetical policy function, not a built-in Netty method. In a real system, logic errors may require an error response, metrics, and rate limiting instead of silently dropping.

### 4.4. Not Every Event Uses fireChannelRead

| Inbound callback | When it typically occurs | Corresponding forwarding method |
| --- | --- | --- |
| **channelRegistered** | Channel registers with an EventLoop | `ctx.fireChannelRegistered()` |
| **channelActive** | Channel becomes active | `ctx.fireChannelActive()` |
| **channelRead** | Receives an inbound object | `ctx.fireChannelRead(msg)` |
| **channelReadComplete** | Ends a transport read cycle | `ctx.fireChannelReadComplete()` |
| **userEventTriggered** | Event fired by a handler/framework, e.g., idle | `ctx.fireUserEventTriggered(evt)` |
| **channelWritabilityChanged** | Channel writable state changes | `ctx.fireChannelWritabilityChanged()` |
| **channelInactive** | Channel is no longer active | `ctx.fireChannelInactive()` |
| **channelUnregistered** | Channel is unregistered from the EventLoop | `ctx.fireChannelUnregistered()` |
| **exceptionCaught** | Error propagated through the pipeline | `ctx.fireExceptionCaught(cause)` if forwarding |

**ChannelInboundHandlerAdapter** has default implementations that forward many inbound events. If you **override** a callback, you must explicitly consider whether to continue propagating that event. Do not call `fireChannelRead(...)` inside **channelReadComplete**: the two callbacks have different semantics.

## 5. channelReadComplete Does Not Mean Message Complete

This is one of the most common misconceptions when first learning Netty.

Suppose a client sends a long line and the kernel splits the data into two reads. The EventLoop may fire **channelReadComplete** after finishing a read cycle, even though the decoder still has not received the newline. Conversely, a single read cycle may produce multiple complete frames.

~~~text
I/O Cycle #1:
  channelRead(ByteBuf("HEL"))
  channelReadComplete()

I/O Cycle #2:
  channelRead(ByteBuf("LO\nPING\n"))
    FrameDecoder -> channelRead("HELLO") -> business
                 -> channelRead("PING")  -> business
  channelReadComplete()
~~~

**channelReadComplete** is a signal related to the read cycle and the end of a read batch at the I/O layer. It does **not** confirm that the client closed the connection, does not replace a frame decoder, and does not mean “a full request has arrived.”

An observer that wants to measure events without breaking the flow can be written as:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class RawReadProbe extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            int bytes = ((ByteBuf) msg).readableBytes();
            System.out.println("Raw read bytes = " + bytes);
        }
        ctx.fireChannelRead(msg); // Do not release the forwarded ByteBuf.
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        System.out.println("Finished a Channel read cycle");
        ctx.fireChannelReadComplete();
    }
}
~~~

`System.out.println` is used to make behavior visible in the lab exercise; in production, excessive synchronous logging on the EventLoop can hurt throughput and p99 latency. Replace it with controlled metrics/logging.

## 6. Complete Example: TCP Inbound Pipeline with Validation and Response

The program uses **Netty 4.1.x** on a compatible Java version. Add the appropriate Netty dependency to the project; a small lab exercise can use the `io.netty:netty-all` artifact with a consistent 4.1.x version. The server listens on **127.0.0.1:9000** and treats each UTF-8 text line as a command.

Rules:

- **Non-empty** line → reply `OK <line content>\n`.
- **Empty or whitespace-only** line → reply `ERR empty\n`.
- Line exceeding the limit or encountering a decoder error → error handler closes the connection and stops processing corrupted messages.

### 6.1. Server Code

**InboundPipelineServer.java**

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.ReferenceCountUtil;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class InboundPipelineServer {
    static final int MAX_LINE_BYTES = 1024;

    // Can forward the inbound message or intentionally consume it.
    static final class NonEmptyValidator
            extends ChannelInboundHandlerAdapter {
        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            if (!(msg instanceof String)) {
                // When dropping a reference-counted message,
                // the current handler must release it.
                ReferenceCountUtil.release(msg);
                ctx.fireExceptionCaught(new IllegalArgumentException(
                    "Expected String after StringDecoder"));
                return;
            }

            String text = (String) msg;
            if (text.trim().isEmpty()) {
                // Message consumed; do not fireChannelRead onward.
                ctx.writeAndFlush("ERR empty\n")
                   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                return;
            }

            ctx.fireChannelRead(msg);
        }
    }

    static final class CommandHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String command) {
            // SimpleChannelInboundHandler consumes the message by default.
            // Do not sync/await, sleep, or perform synchronous database calls.
            ctx.writeAndFlush("OK " + command + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Pipeline failed: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        child.pipeline()
                            // Inbound: raw ByteBuf from transport.
                            .addLast("rawProbe", new RawReadProbe())
                            // Inbound: TCP byte stream into individual lines.
                            .addLast("frame",
                                new LineBasedFrameDecoder(
                                    MAX_LINE_BYTES, true, true))
                            // Inbound: per-line ByteBuf -> String.
                            .addLast("stringDecode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            // Outbound: response String -> ByteBuf.
                            .addLast("stringEncode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            // Inbound: continue or reject.
                            .addLast("validate", new NonEmptyValidator())
                            // Inbound: consume command, produce response.
                            .addLast("business", new CommandHandler());
                    }
                });

            Channel listening = bootstrap.bind(
                new InetSocketAddress("127.0.0.1", 9000))
                .sync() // Main thread is allowed to wait for bind to succeed.
                .channel();

            System.out.println("Server listening on 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

**Note:** `RawReadProbe` is the class defined in Section 5; place it in the same package as the server class or organize the classes into source files according to Java rules. This example is for learning purposes and does not configure TLS, authentication, connection limits, rate limiting, or full timeouts for public environments.

### 6.2. Analyzing the Pipeline in Exact Order

| Step | Handler | Input | Output / Action |
| --- | --- | --- | --- |
| 1 | **RawReadProbe** | Raw ByteBuf from transport | Logs byte count, `fireChannelRead(msg)` |
| 2 | **LineBasedFrameDecoder** | One or more ByteBuf chunks | 0, 1, or more **line-delimited** ByteBufs |
| 3 | **StringDecoder** | Frame ByteBuf | UTF-8 String |
| 4 | **StringEncoder** | Does not participate in inbound | Skipped for inbound events; serves outbound |
| 5 | **NonEmptyValidator** | String | Forwards, or sends error reply and consumes |
| 6 | **CommandHandler** | Valid String | Processes and consumes message, writes response |
| 7 | **TailContext** | Only events still forwarded to the end | Fallback for unhandled inbound events |

For `HELLO\n`, the inbound path is:

~~~text
RawReadProbe(ByteBuf) -> LineBasedFrameDecoder(ByteBuf)
 -> StringDecoder("HELLO") -> NonEmptyValidator("HELLO")
 -> CommandHandler("HELLO")
~~~

For `\n`, the validator receives `""`, sends `ERR empty\n`, and **does not fire channelRead onward**. CommandHandler never sees that empty request.

For raw bytes `HE` without a newline yet, the decoder **does not emit a message**; RawReadProbe has still observed the arriving bytes. When the remaining bytes `LLO\n` arrive, the decoder emits one `HELLO` frame.

### 6.3. Outbound Goes in the Other Direction

In the code, `CommandHandler` calls:

~~~java
ctx.writeAndFlush("OK " + command + "\n");
~~~

The outbound path from **CommandHandler's context** goes **backward toward the head of the pipeline**, looking for outbound handlers capable of handling String. `StringEncoder` converts the String into a ByteBuf, and then the transport sends the bytes out to the socket.

~~~text
CommandHandler
   |
   v (outbound, searching toward Head)
StringEncoder -> UTF-8 ByteBuf -> HeadContext -> socket
~~~

If using `channel.writeAndFlush(...)`, the outbound starting point is the **tail of the pipeline**; if using `ctx.writeAndFlush(...)`, the starting point is the **current context**. This determines which outbound handlers get a chance to process the message. **Do not install StringEncoder after CommandHandler and assume it will automatically process writes originating from CommandHandler's ctx.**

### 6.4. Child Pipeline Differs from Parent Pipeline

A Netty TCP server has a **NioServerSocketChannel** listening on the boss EventLoop, and each accepted **SocketChannel** is registered onto a worker EventLoop. The pipeline in the example is installed in `childHandler`, meaning it is for **each accepted TCP connection**.

The **parent pipeline** of the ServerChannel receives accept events and can see the **child Channel object**, not the client's TCP ByteBuf payload. The frame decoder, StringDecoder, and business handler must be in the **child pipeline**. Each Channel has its own pipeline; each decoder instance maintains the byte accumulation state for that connection, without mixing bytes from two clients.

## 7. Testing the Entire Inbound Path with EmbeddedChannel

**EmbeddedChannel** lets you feed data directly into a pipeline without opening a real socket. It helps verify important causal relationships:

1. Bytes arrive, but not enough for a full frame → the business handler does not run yet.
2. One write of bytes into the pipeline contains multiple frames → each frame becomes a separate message.
3. The validator consumes an invalid message → the business handler does not receive it.
4. The encoder produces response ByteBufs; **the test must release outbound ByteBufs** returned by `readOutbound()`.

### 7.1. Testing Split TCP Segments and Multiple Frames at Once

Place the JUnit 5 test below in the same package as `InboundPipelineServer` and `RawReadProbe`.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class InboundPipelineServerTest {
    private static EmbeddedChannel newPipeline() {
        return new EmbeddedChannel(
            new RawReadProbe(),
            new LineBasedFrameDecoder(
                InboundPipelineServer.MAX_LINE_BYTES, true, true),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new InboundPipelineServer.NonEmptyValidator(),
            new InboundPipelineServer.CommandHandler()
        );
    }

    @Test
    void partialReadThenTwoMessagesProducesTwoResponses() {
        EmbeddedChannel channel = newPipeline();
        ByteBuf first = null;
        ByteBuf second = null;

        try {
            channel.writeInbound(Unpooled.copiedBuffer(
                "HE", StandardCharsets.UTF_8));
            assertNull(channel.readOutbound()); // Decoder waiting for newline.

            channel.writeInbound(Unpooled.copiedBuffer(
                "LLO\nPING\n", StandardCharsets.UTF_8));
            first = channel.readOutbound();
            second = channel.readOutbound();

            assertNotNull(first);
            assertNotNull(second);
            assertEquals("OK HELLO\n",
                first.toString(StandardCharsets.UTF_8));
            assertEquals("OK PING\n",
                second.toString(StandardCharsets.UTF_8));
            assertNull(channel.readOutbound());
        } finally {
            if (first != null) first.release();
            if (second != null) second.release();
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void blankLineIsConsumedByValidator() {
        EmbeddedChannel channel = newPipeline();
        ByteBuf response = null;

        try {
            channel.writeInbound(Unpooled.copiedBuffer(
                "\n", StandardCharsets.UTF_8));
            response = channel.readOutbound();

            assertNotNull(response);
            assertEquals("ERR empty\n",
                response.toString(StandardCharsets.UTF_8));
            assertNull(channel.readOutbound());
        } finally {
            if (response != null) response.release();
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Testing limitations:** EmbeddedChannel does not run a Java NIO Selector or prove that a real socket accepted connections, flushed through the kernel, performed a TLS handshake, or behaved properly under slow-reading clients. You need additional **integration tests** with real TCP clients, frame size limits, connection errors, timeouts, and load tests when deploying a system.

### 7.2. Verifying Exactly Which Handler Receives Events

When you want to observe the order, you can insert a tracing handler before and after the decoder:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import java.util.List;

final class TraceInbound extends ChannelInboundHandlerAdapter {
    private final String label;
    private final List<String> events;

    TraceInbound(String label, List<String> events) {
        this.label = label;
        this.events = events;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        events.add(label + ":" + msg.getClass().getSimpleName());
        ctx.fireChannelRead(msg);
    }
}
~~~

With the pipeline `TraceInbound("raw") → LineBasedFrameDecoder → StringDecoder → TraceInbound("decoded") → CommandHandler`, a valid frame can produce the trace sequence **raw:ByteBuf → decoded:String → business processing**. The number of raw trace entries depends on how many times bytes enter the pipeline; the number of decoded entries depends on **how many messages the decoder produced**, so the two counts are not necessarily equal.

## 8. Reference Counting: Who Owns the Message at Each Stage?

**ByteBuf** supports **readerIndex**, **writerIndex**, heap or direct memory, and reference counting depending on its type. An object with `refCnt() == 0` must no longer be accessed. In an inbound pipeline, the following decisions are critical:

| Handler behavior | Responsibility for the message |
| --- | --- |
| Only observes, then calls **ctx.fireChannelRead(msg)** | Forwards the same object and processing ownership; **do not release** the message here |
| Intercepts and drops ByteBuf/ByteBufHolder | **Release** exactly once for the held ownership |
| Consumes ByteBuf with default **SimpleChannelInboundHandler<ByteBuf>** | The class auto-releases after `channelRead0`; **do not manually release again** |
| Wants to keep ByteBuf after an auto-release callback | Keep a valid ownership via **retain()**, retainedDuplicate, or copy as appropriate; release after use |
| Wants to send the received ByteBuf back via outbound | Ensure outbound has its own ownership, e.g., `msg.retain()` when the inbound handler still auto-releases |
| Handler works with String | String does not use Netty reference counting; no need to release the ByteBuf memory already handled by the decoder |

### Example: Directly Echoing a ByteBuf

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class ByteBufEcho extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // The default handler will release the inbound msg after the callback.
        // retain() passes an additional reference to outbound.
        ctx.writeAndFlush(msg.retain())
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}
~~~

**Do not automatically add retain to every handler.** If a `ChannelInboundHandlerAdapter` is **transferring ownership** of a ByteBuf to outbound and does not auto-release, adding an unchecked retain can also cause a leak. You must clearly determine **who owns**, **who will release**, and when a message is handed over.

### A Framing Decoder Is Not Like a Handler That Only Holds a Reference

Decoders like **ByteToMessageDecoder** may accumulate multiple reads into an intermediate buffer before emitting a message. Do not manually release a ByteBuf owned by the decoder, or `fireChannelRead` a slice that has not been properly retained. Use decoder APIs and helpers with clear ownership contracts; if implementing a custom decoder, you must control `readerIndex`, frame size, partial input cases, and buffer lifetime.

When a message is rejected by a decoder for being too long, that is a protocol/limit error. The error handler should close the connection or execute a clear policy, rather than continuing to treat the remaining bytes as valid frames unless a resynchronization mechanism exists.

## 9. Handling Exceptions and Other Events in the Pipeline

### 9.1. Which Handlers Does exceptionCaught Pass Through?

A handler can call `ctx.fireExceptionCaught(cause)` to forward the error to the **next handler** in the pipeline. Handlers implementing `exceptionCaught` can log, close the Channel, return a response, or continue forwarding the error depending on the error type.

~~~java
@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    System.err.println("Inbound failure: " + cause);
    ctx.close(); // Example policy: close connection on protocol error.
}
~~~

Unhandled errors reaching the end of the pipeline may be logged at TailContext. **Do not simply swallow an exception and leave the Channel in a corrupted state**, especially when the decoder can no longer determine frame boundaries.

In the server example, **CommandHandler.exceptionCaught** acts as the inbound error-handling boundary. When an earlier handler fires `fireExceptionCaught`, the error reaches this handler and the connection is closed. Which errors are returned to the client before closing must be designed per protocol, while also considering byte limits and slow clients.

### 9.2. channelActive and channelInactive Are Not channelRead

**channelRegistered** typically fires when a Channel attaches to an EventLoop; **channelActive** when the connection becomes active; **channelInactive** when it is no longer active; **channelUnregistered** when unregistered. For a TCP server, the parent **ServerChannel** handles accepts, while child **SocketChannel** instances carry each client's inbound data.

For example, a handler counting active child connections must be placed in the **child pipeline**, not in the listening ServerChannel's pipeline expecting it to count clients automatically. Lifecycle callbacks should also be **fired onward** when overridden, unless intentionally stopping propagation.

### 9.3. userEventTriggered Is for Internal Events, Not Payloads

**IdleStateHandler** can fire an **IdleStateEvent** via `userEventTriggered` when it detects the configured read/write inactivity period. The business handler can close idle connections or send a heartbeat per protocol.

~~~java
@Override
public void userEventTriggered(
        ChannelHandlerContext ctx, Object evt) {
    if (evt instanceof io.netty.handler.timeout.IdleStateEvent) {
        System.out.println("Idle event on " + ctx.channel().id());
    }
    ctx.fireUserEventTriggered(evt);
}
~~~

Do not convert an IdleStateEvent into `channelRead(evt)` just to reuse the same data handler. Each event type should use **its proper propagation path**.

### 9.4. Do Not Block the EventLoop

Inbound callbacks are normally executed on the **Channel's EventLoop**. One worker EventLoop may serve many Channels; calling **blocking JDBC, blocking HTTP, Thread.sleep, future.sync/await**, or performing long CPU-bound work in `channelRead0` will delay other Channels.

When offloading is required, use an executor with bounded threads/queues; if a task receives a **ByteBuf**, clearly retain/release ownership. When results return, interact with the Channel through asynchronous APIs, noting that response order on the same connection may invert if business tasks complete at different times.

## 10. Backpressure and the Read Direction of the Pipeline

A correctly running inbound pipeline **does not mean the system can handle infinite load**. If a Channel receives data faster than the business handler can process it, buffers and queues can accumulate.

Levels of limits that can be applied:

- **Frame limits** at the decoder, e.g., `LineBasedFrameDecoder(MAX_LINE_BYTES)`.
- **In-flight request limits** and bounded queues in the business executor.
- **Read throttling** using `AUTO_READ=false` or `ctx.read()` with a policy to re-enable when the system recovers.
- **Outbound limits** and observing `Channel.isWritable()`, `channelWritabilityChanged`, and `WriteBufferWaterMark` so you do not queue unbounded responses to a slow client.
- **Timeouts and closing overloaded connections** with appropriate messages/policies.

### Is channelReadComplete the Right Time to Re-Enable Reading?

It can be an appropriate point for a manual-read policy, but **there is no rule that “every channelReadComplete must call ctx.read()”**. For instance, when `AUTO_READ=false`, the application may allow one read burst and only continue after prior work has been sufficiently processed or the queue has capacity.

A backpressure configuration must both **stop the source of pressure** and have a **clear recovery mechanism**. Turning off `AUTO_READ` and forgetting to re-enable it can cause the Channel to stop receiving data forever.

**WriteBufferWaterMark** relates to the outbound write queue; it is not an inbound frame limit. TCP has transport-level flow control, yet the application still needs to manage message creation and its own queues.

## 11. How Do TLS and UDP Affect the Inbound Path?

### 11.1. TLS Changes the Bytes Seen by the Decoder

When a server accepts TLS connections, **SslHandler** is usually placed near the start of the **child pipeline** to decrypt ciphertext before the frame decoder and business handler see the payload.

~~~text
TCP encrypted bytes
  -> Head
  -> SslHandler (decrypt / TLS events)
  -> FrameDecoder
  -> MessageDecoder
  -> Authentication / Business handler
~~~

**SslHandler** also generates events and futures related to the TLS handshake; **a successful TCP accept does not mean the TLS handshake has succeeded**. Putting a text frame decoder ahead of SslHandler will make it try to read ciphertext as plaintext and usually result in protocol errors. Depending on the protocol, an explicit TLS upgrade mechanism may be needed; in that case, pipeline modification order and timing must be carefully controlled.

### 11.2. UDP Differs from TCP in Its Inbound Unit

A UDP server typically uses **Bootstrap + NioDatagramChannel** rather than **ServerBootstrap + accepted child SocketChannel**. The inbound object is usually a **DatagramPacket**, where `content()` is a ByteBuf and `sender()` is the source address.

UDP **preserves the boundary of each fully received datagram**, so TCP line framing is not needed just to separate two different datagrams. You must still validate size/payload, handle packet loss, reordering, potential buffer truncation, and manage DatagramPacket reference counting.

A UDP pipeline might look like:

~~~text
DatagramChannel -> Head -> DatagramValidator -> DatagramHandler -> Tail
~~~

A single DatagramChannel can receive from multiple senders; there is no separate child Channel per UDP datagram as in TCP accept.

## 12. Modifying the Pipeline at Runtime

A pipeline can be modified using `addFirst`, `addLast`, `addBefore`, `addAfter`, `remove`, or `replace`. Common scenarios include adding a decoder after protocol version negotiation or swapping handlers when a connection changes state.

~~~java
// Illustrative example when code runs inside the Channel's EventLoop.
ctx.pipeline().addAfter(
    "stringDecode", "audit", new AuditInboundHandler());
~~~

This snippet assumes `AuditInboundHandler` is defined elsewhere and the pipeline has a context named `stringDecode`. When adding/removing handlers:

1. Check whether the handler is placed **before or after data transformation steps**. Placing it before StringDecoder will see ByteBuf; placing it after may see String.
2. Pay attention to **handlerAdded/handlerRemoved** callbacks and which events the new handler receives.
3. Do not rely on runtime pipeline changes to retroactively process events that have already passed the previous handler.
4. When adding/removing handlers from another thread, use Netty/EventLoop-safe mechanisms instead of concurrently mutating handler state without synchronization.
5. For TLS, framing, or protocol upgrades, establish a **clear state-transition boundary**; swapping a decoder mid-flight while partial bytes remain can corrupt messages.

### @Sharable and Per-Channel State

A handler that accumulates message state, counts per-connection requests, or manages TLS session state **should not arbitrarily share one instance across multiple Channels**. Netty provides the **@ChannelHandler.Sharable** annotation for handlers designed to be attached to multiple pipelines.

**@Sharable does not automatically make code thread-safe**: multiple Channels can run on multiple EventLoops, so mutable shared state still requires synchronization and proper ownership. Stateful decoders like **ByteToMessageDecoder** are normally created **anew per Channel**, as shown in the `childHandler` configuration in the example.

## 13. Troubleshooting Common Errors

| Symptom | Common cause | Fix |
| --- | --- | --- |
| Final handler receives no data | Prior handler forgot to call **ctx.fireChannelRead(msg)** | Find where the message was consumed; add tracing before/after each step |
| Server receives bytes but sends no response | Decoder is waiting for a complete frame | Check delimiter/length field, frame size, and read boundaries |
| Handler receives ByteBuf instead of String | StringDecoder is misplaced or missing | Install decoder before the business handler |
| Writing String reports unsupported message type | StringEncoder is not on the outbound path | Check encoder position relative to the context calling write |
| **channelReadComplete** occurs with no request yet | Confusing read cycle with message boundary | Put framing in a decoder; do not process requests solely on readComplete |
| Direct memory leak | Handler swallowed ByteBuf and forgot to release | Check ownership and `ReferenceCountUtil.release` |
| **IllegalReferenceCountException** | Handler both forwarded and released, or held buffer past callback | Transfer ownership properly; retain/copy when needed |
| One faulty connection slows down all clients | Blocking handler on worker EventLoop | Offload with bounds; measure event-loop lag and p99 |
| Continuous decoder errors | Wrong protocol or frame exceeding limit | Validate input, catch exceptions, and close/reset per policy |
| TLS bytes fail to decrypt | SslHandler placed after text decoder | TLS must decrypt ciphertext before plaintext decoders |
| Unit tests PASS but real socket fails | EmbeddedChannel does not open network sockets | Add TCP/UDP integration tests and timeouts |
| Processed message still reaches Tail | Handler accidentally called `fireChannelRead` after consuming | Clearly choose consume or forward; avoid duplicate handling |

### Procedure for Debugging a Message

When an error occurs, identify the **Channel id**, transport path (TCP or UDP), raw bytes read, decoder state, message type at each context, where propagation stopped, and outbound result. Keep tracing concise enough that logging does not become an EventLoop bottleneck. For sensitive data, log **length/type/message ID** instead of dumping payload contents.

## 14. Practice Exercises

### Exercise A — Simulating Propagation

Given the pipeline:

~~~text
Head -> A(inbound) -> B(outbound) -> C(inbound) -> D(inbound) -> Tail
~~~

A calls `ctx.fireChannelRead(msg)`; C inspects the message and **does not forward**; does D receive the message? If C receives a **ByteBuf** and simply `return`s, what happens? Fix C so one branch forwards and one branch drops and releases the message properly.

### Exercise B — Fragmented TCP Stream

Use the pipeline from the server example. Send two chunks sequentially:

~~~text
Read 1: "PING\nHEL"
Read 2: "LO\n"
~~~

Predict how many times RawReadProbe runs and how many commands the handler receives, assuming the transport fires exactly two channelRead events. Verify with EmbeddedChannel and explain why the handler result depends on the decoder rather than the number of socket reads.

### Exercise C — Comparing ctx.fire and pipeline.fire

Write three inbound handlers A, B, and C that log each execution. In B, change `ctx.fireChannelRead(msg)` to `ctx.pipeline().fireChannelRead(msg)`. Explain why a processing loop can occur. Fix the code to use the proper forwarding mechanism.

### Exercise D — Handling Invalid Messages

Extend **NonEmptyValidator** to reject lines longer than an application limit, such as 128 Unicode characters; distinguish the **character limit** from the **UTF-8 byte limit** of the frame decoder. Design an `ERR` response and record metrics without holding the ByteBuf past the callback.

### Exercise E — TLS and Backpressure

Add `SslHandler` at the start of the child pipeline, and explain the impact on the raw probe and decoder when incoming data is ciphertext. Set a limit on pending commands, pause reading when the threshold is exceeded, and state the exact condition to resume reading. Do not use `Thread.sleep` in the handler.

### Exercise F — Lifecycle Testing

Add observers for **channelRegistered, channelActive, channelRead, channelReadComplete, channelInactive**; open a real TCP client, send two lines, and close the connection. Record the event types and explain why the `channelReadComplete` count cannot be used to count requests. Distinguish logs from the parent ServerChannel and logs from the accepted child Channel.

### Self-Assessment Questions

1. Why are inbound handlers in a pipeline invoked in **Head → Tail** order, whereas outbound handlers travel toward Head?
2. How do `ctx.fireChannelRead(msg)` and `ctx.pipeline().fireChannelRead(msg)` differ in their starting point?
3. Which handler is responsible for framing TCP data: transport, LineBasedFrameDecoder, or CommandHandler?
4. How many inbound String events can a single inbound ByteBuf event produce after the decoder?
5. Why does **channelReadComplete** not mean an application message is complete?
6. What must a **ChannelInboundHandlerAdapter** handler do when swallowing a ByteBuf to avoid a leak?
7. How does **SimpleChannelInboundHandler<ByteBuf>** manage release by default?
8. When CommandHandler calls `ctx.writeAndFlush(String)`, where must StringEncoder be located?
9. Why is the parent ServerChannel pipeline not the usual place to put a business handler processing TCP payloads?
10. What can EmbeddedChannel verify, and what can it not prove about real sockets?
11. What changes on the inbound path when **SslHandler** is at the start of the pipeline?
12. When the business executor is overloaded, what mechanisms should be combined beyond writing asynchronous handlers?

**Completion criteria:** Learners can describe the entire inbound path, clearly know how each handler **forwards, transforms, consumes, or rejects** messages, test event flow from ByteBuf to the business handler using EmbeddedChannel, preserve ByteBuf ownership, and avoid blocking the EventLoop when processing messages.

## 15. Reference Documentation

- **Netty 4.1 — ChannelPipeline:** https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html — inbound/outbound direction, Head/Tail, and handler modification operations.
- **Netty 4.1 — ChannelHandlerContext:** https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html — firing events, writing, and context position.
- **Netty 4.1 — ChannelInboundHandler:** https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html — callbacks and propagation rules.
- **Netty 4.1 — ChannelInboundHandlerAdapter:** https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandlerAdapter.html — default forwarding mechanism.
- **Netty 4.1 — SimpleChannelInboundHandler:** https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html — auto-release.
- **Netty 4.1 — ByteToMessageDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html — framing with byte streams and cumulation.
- **Netty 4.1 — LineBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html — line splitting and frame limits.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — testing handlers without sockets.

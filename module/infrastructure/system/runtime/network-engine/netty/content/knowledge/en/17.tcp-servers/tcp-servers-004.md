# Receiving, Decoding, and Responding to Messages

> **Chapter: TCP server**  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — build asynchronous network clients/servers with Netty, understand `EventLoop`, `ChannelPipeline`, handlers, codecs, and TCP/UDP transports; practice managing `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding blocking the EventLoop.  
> This lesson follows a request from the moment the TCP server receives bytes, splits frames, decodes content, processes business logic, until encoding and sending the response. The focus is on separating responsibilities of transport, framing, codecs, and business handlers; understanding inbound/outbound directions; managing Channel lifecycle, errors, and write pressure.

## 1. What Does a Netty TCP Server Do?

A TCP server needs to perform an ordered sequence of steps:

1. Open a listening socket at an address/port.
2. Accept new TCP connections.
3. Create a `Channel` for each accepted connection.
4. Attach a handler pipeline to that Channel.
5. Receive bytes from the socket and accumulate data.
6. Split bytes into messages according to the framing protocol.
7. Decode payloads into application data types.
8. Process requests and generate responses.
9. Encode responses into bytes, add framing, and write to the socket.
10. Handle timeouts, exceptions, connection closures, and server shutdown.

Netty provides asynchronous components to organize this work. A Channel does not require a dedicated thread; many Channels can be served by one `EventLoop`.

~~~mermaid
flowchart TD
    A["TCP client connects"] --> B["ServerBootstrap / boss EventLoop"]
    B --> C["Accept and create child Channel"]
    C --> D["worker EventLoop + ChannelPipeline"]
    D --> E["Receive ByteBuf"]
    E --> F["Frame Decoder"]
    F --> G["Message Decoder"]
    G --> H["Business Handler"]
    H --> I["Response Encoder"]
    I --> J["Frame Encoder"]
    J --> K["Outbound bytes / socket"]
~~~

A single TCP read may contain multiple messages or only part of a message. Therefore, the server must have a framing decoder before turning data into business objects.

## 2. ServerBootstrap, Boss Group, and Worker Group

`ServerBootstrap` configures the server socket and accepted child Channels.

- **Boss EventLoopGroup:** accepts new connections on the listening Channel.
- **Worker EventLoopGroup:** handles I/O of child Channels after acceptance.
- **Listening Channel:** represents the bound server socket.
- **Child Channel:** represents a specific TCP connection with one client.
- **ChannelInitializer:** sets up the pipeline for each child Channel.

~~~java
EventLoopGroup bossGroup = new NioEventLoopGroup(1);
EventLoopGroup workerGroup = new NioEventLoopGroup();

ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new RequestHandler());
        }
    });
~~~

This snippet is a minimal configuration skeleton; a real server needs framing, codecs, size limits, lifecycle management, and error handling.

### 2.1. Not One Thread per Client

An `EventLoop` is typically bound to one thread and can serve many Channels. I/O callbacks for a given Channel are normally executed sequentially on the EventLoop owning that Channel, simplifying per-connection state.

This means:

- Do not create a new thread for every connection.
- Handlers must not block the EventLoop with JDBC, synchronous HTTP, slow file I/O, sleep, or waiting on Futures.
- One heavy callback can slow down other Channels sharing the same EventLoop.
- If work must be offloaded, use a bounded executor and manage returning results to the Channel according to its lifecycle.

### 2.2. Common Channel Options

| Option | Purpose | Notes |
|---|---|---|
| `SO_BACKLOG` | Queue of connections awaiting accept | Actual value also depends on the OS |
| `TCP_NODELAY` | Disables Nagle to reduce latency for small writes | May increase the number of small segments |
| `SO_KEEPALIVE` | Enables OS-level TCP keepalive | Does not replace application heartbeats/idle timeouts |
| `WRITE_BUFFER_WATER_MARK` | Low/high thresholds for the outbound buffer | Helps detect non-writable Channels |
| `AUTO_READ` | Toggles automatic reading | Can be used in controlled backpressure |

Do not enable every option from a template configuration without understanding your workload and transport behavior.

## 3. Define the Protocol Before Writing Handlers

The example in this lesson uses a simple protocol:

~~~text
Frame = [4-byte payload length, big-endian][UTF-8 payload]

- Length counts payload bytes, excluding the 4-byte header.
- Maximum payload is 64 KiB.
- Each frame contains one text request.
- Responses also use the same length-prefix structure.
~~~

Example request `"ping"`:

~~~text
00 00 00 04 70 69 6E 67
└─ length=4 ─┘ └─ ping ─┘
~~~

Response `"ACK:ping"`:

~~~text
00 00 00 08 41 43 4B 3A 70 69 6E 67
└─ length=8 ─┘ └──── ACK:ping ─────┘
~~~

A protocol must clearly specify:

- Header layout, byte order, and length semantics;
- Frame size limits;
- Payload text charset;
- How errors are represented;
- Request/response correlation if multiple concurrent requests exist;
- Timeouts and connection closure rules;
- Versioning, authentication, and TLS if needed.

Do not let business handlers guess message boundaries from each `channelRead`.

## 4. Pipeline: Inbound and Outbound Flow in Opposite Directions

A pipeline is a chain of handlers attached to a Channel. The same pipeline serves both inbound and outbound events, but in opposite directions.

For the length-prefixed UTF-8 protocol:

~~~text
addLast order:
1. frameIn
2. textIn
3. frameOut
4. textOut
5. business
~~~

**Inbound flows from head to tail:**

~~~text
Socket
  → frameIn: ByteBuf stream into individual payload frames
  → textIn: ByteBuf payload into String
  → business: process each request
~~~

**Outbound flows from tail back to head:**

~~~text
business
  → textOut: String into UTF-8 ByteBuf
  → frameOut: prepend length header
  → Socket
~~~

Because outbound travels backward through the pipeline, handlers registered later are invoked earlier. Thus, outbound writes from `business` must hit **StringEncoder first**, and then **LengthFieldPrepender**. The `addLast` list places `frameOut` before `textOut`, followed by `business`:

~~~java
pipeline.addLast("frameIn", frameDecoder);
pipeline.addLast("textIn", new StringDecoder(StandardCharsets.UTF_8));
pipeline.addLast("frameOut", new LengthFieldPrepender(4));
pipeline.addLast("textOut", new StringEncoder(StandardCharsets.UTF_8));
pipeline.addLast("business", new RequestHandler());
~~~

This is an easy place to make mistakes when configuring a bidirectional pipeline. Test the outbound wire byte format rather than just looking at handler names.

### 4.1. Where Do ctx.write and channel.write Start?

`ctx.write(msg)` starts outbound traversal from the current context and moves toward the head. `channel.write(msg)` starts from the tail of the pipeline. How you invoke write in the business handler determines which outbound handlers are traversed.

In the example, `business` calls `ctx.writeAndFlush(response)`; therefore, encoders must be placed **before the business handler** in the pipeline.

## 5. Split Frames Before Decoding Text

`StringDecoder` only converts a `ByteBuf` into a `String`. It does not determine TCP message boundaries.

Correct pipeline for the lesson's protocol:

~~~java
pipeline.addLast(
    "frameIn",
    new LengthFieldBasedFrameDecoder(
        MAX_PAYLOAD_BYTES + 4,
        0, 4, 0, 4
    )
);
pipeline.addLast(
    "textIn",
    new StringDecoder(StandardCharsets.UTF_8)
);
~~~

`LengthFieldBasedFrameDecoder` accumulates bytes across multiple reads, parses the length field, and emits complete frames one by one. If a single receive holds three frames, the decoder can emit three separate payloads. If a frame is incomplete, it retains the remainder for the next receive.

`StringDecoder` receives each payload frame and converts it into a String using UTF-8.

### 5.1. Meaning of Length Decoder Parameters

| Parameter | Value | Meaning |
|---|---:|---|
| `maxFrameLength` | `MAX_PAYLOAD_BYTES + 4` | Limit for the entire frame, including header |
| `lengthFieldOffset` | 0 | Length starts at the first byte of the frame |
| `lengthFieldLength` | 4 | Length occupies 4 bytes |
| `lengthAdjustment` | 0 | Length counts payload only |
| `initialBytesToStrip` | 4 | Strips the header from the output frame |

If the protocol layout changes, these parameters must be recalculated. Do not use `String.length()` as the payload byte length; UTF-8 has multi-byte characters.

### 5.2. Bound Inbound Data Before Creating Strings

The frame decoder must set a maximum size. This prevents a peer from sending a header declaring an oversized frame, causing the server to accumulate infinitely or allocate huge payloads. However, a single-frame limit is not enough: you also need per-Channel total quotas, limits on in-flight requests, timeouts, and a server-wide memory budget.

## 6. Complete TCP Server Configuration

The example below uses Netty 4.1.x and Java 11+. The server binds loopback `127.0.0.1:9000`. Each child Channel gets its own pipeline; the server tracks the child Channel group to close them on shutdown.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBufUtil;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.nio.charset.StandardCharsets;

public final class TextTcpServer {
    private static final String HOST = "127.0.0.1";
    private static final int PORT = 9000;

    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;
    private static final int MAX_FRAME_LENGTH = MAX_PAYLOAD_BYTES + 4;
    private static final int MAX_RESPONSE_BYTES = 64 * 1024;

    private static final ChannelGroup CHILD_CHANNELS =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

    private static final class RequestHandler
            extends SimpleChannelInboundHandler<String> {

        private long requestSequence;

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            // This handler is created separately for each child Channel.
            requestSequence = 0;
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {

            requestSequence++;

            String response =
                "ACK:" + requestSequence + ":" + request;

            // Bound by UTF-8 byte count, do not use String.length().
            if (ByteBufUtil.utf8Bytes(response) > MAX_RESPONSE_BYTES) {
                response = "ERROR:response-too-large";
            }

            // Outbound ownership is handed over to the pipeline.
            ctx.writeAndFlush(response)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            // Clean up per-connection state here if any.
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: controlled exception logging, do not log payload.
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        Channel serverChannel = null;

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
                )
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        CHILD_CHANNELS.add(ch);

                        ch.pipeline()
                            // Inbound framing.
                            .addLast("frameIn",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_FRAME_LENGTH, 0, 4, 0, 4))
                            // Inbound text decoding.
                            .addLast("textIn",
                                new StringDecoder(StandardCharsets.UTF_8))
                            // Outbound framing: runs after StringEncoder.
                            .addLast("frameOut",
                                new LengthFieldPrepender(4))
                            // Outbound text encoding.
                            .addLast("textOut",
                                new StringEncoder(StandardCharsets.UTF_8))
                            // Business handler at the end of the pipeline.
                            .addLast("business", new RequestHandler());
                    }
                });

            serverChannel = bootstrap.bind(HOST, PORT).sync().channel();

            System.out.println(
                "TCP server listening on " + serverChannel.localAddress()
            );

            // Wait on the main thread; never wait synchronously inside an EventLoop.
            serverChannel.closeFuture().sync();
        } finally {
            if (serverChannel != null) {
                serverChannel.close().syncUninterruptibly();
            }

            // Close accepted connections as well.
            CHILD_CHANNELS.close().awaitUninterruptibly();

            bossGroup.shutdownGracefully().syncUninterruptibly();
            workerGroup.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### 6.1. Why Keep a ChannelGroup?

Closing the listening Channel only stops accepting new connections. Already-accepted child Channels may still be active. `ChannelGroup` lets the server close child Channels on shutdown or when applying a system-wide policy.

In larger servers, a drain deadline may also be needed: stop accepting new requests, let in-flight requests complete within the deadline, and then close remaining child Channels.

### 6.2. Handler Created per Channel

`ChannelInitializer` runs for each child Channel and instantiates a dedicated `new RequestHandler()`. The `requestSequence` field therefore belongs to one connection. If sharing a handler with mutable state across multiple Channels, you must handle thread safety and state isolation; never add `@Sharable` merely to reuse objects.

## 7. From Bytes to Business Request

Inbound flow of the server:

~~~text
TCP socket
  ↓
LengthFieldBasedFrameDecoder
  ↓
Complete payload ByteBuf
  ↓
StringDecoder(UTF-8)
  ↓
String request
  ↓
RequestHandler.channelRead0(...)
~~~

### 7.1. Multiple Frames in One Read

If TCP delivers three frames in a single buffer, the framing decoder can emit three payloads. `StringDecoder` converts each payload into a String, and the business handler is invoked three times.

Do not assume a single transport `channelRead` contains only one request. The business handler receives messages post-framing and can focus on application logic.

### 7.2. One Frame Split Across Multiple Reads

If the header or payload is incomplete, the framing decoder keeps the cumulation and waits for subsequent bytes. The business handler will not receive a half-baked String just because the socket delivered a partial chunk.

### 7.3. Do Not Decode Text Before Framing

If `StringDecoder` is placed immediately after the socket, a chunk may contain multiple concatenated messages or split in the middle of a multi-byte UTF-8 character. Therefore, framing must complete before decoding text per message.

## 8. Processing Requests and Producing Responses

`SimpleChannelInboundHandler<String>` fits well when the business handler consumes the String during the callback. The handler only needs to:

- Validate the request against schema/business limits;
- Invoke non-blocking business logic;
- Build a response;
- Send the response through the outbound pipeline;
- Handle errors and close the Channel when necessary.

Minimal example:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, String request) {

    if ("ping".equals(request)) {
        ctx.writeAndFlush("pong");
        return;
    }

    ctx.writeAndFlush("ERROR:unknown-command");
}
~~~

Strings are immutable so they can be passed to worker threads without reference counting. However, queues holding Strings still consume heap; you must bound queue depth and request sizes.

### 8.1. Responses Must Match the Protocol

If inbound uses length-prefixing, outbound must also add a length prefix. Simply calling `ctx.writeAndFlush("pong")` works when the pipeline already has `StringEncoder` and `LengthFieldPrepender` in the proper order. Without a framing encoder, the client will not know where the response ends.

### 8.2. Responses Can Be Larger Than Requests

Do not assume responses are always smaller than requests. Business logic can produce large responses, serialize nested objects, or return database records. Bound outbound byte length before encoding and manage pending writes.

## 9. ByteBuf Ownership Along the Request Path

In the example pipeline:

- `LengthFieldBasedFrameDecoder` produces a bounded frame `ByteBuf`.
- `StringDecoder` decodes the ByteBuf into a String and manages the input message per the decoder's contract.
- The business handler receives a String, holding no inbound ByteBuf.
- `StringEncoder` allocates an outbound ByteBuf.
- `LengthFieldPrepender` adds the header and passes the message through the outbound pipeline.
- Transport/Netty manages the outbound buffer once the write is handed off.

### 9.1. Do Not Release a Buffer Handed Off Outbound

Incorrect:

~~~java
ByteBuf response = ctx.alloc().buffer();
response.writeBytes(payload);

ctx.writeAndFlush(response);
response.release(); // Wrong: ownership was already transferred to the pipeline.
~~~

After `writeAndFlush(response)`, the caller must not use or release that buffer. Working with Strings in the business handler usually lets codecs create ByteBufs and reduces manual ownership boilerplate.

### 9.2. If the Handler Receives ByteBuf Directly

With `SimpleChannelInboundHandler<ByteBuf>`, auto-release happens by default after the callback. If processed inline, manual release is not needed. If handed off to a worker beyond the callback, you must copy or retain a dedicated reference and ensure cleanup on task rejection/cancellation/shutdown.

With `ChannelInboundHandlerAdapter`, if the handler consumes the message it must release it; if forwarding via `ctx.fireChannelRead(msg)`, do not release after handoff.

## 10. EventLoop: Keep Handling Short and Non-Blocking

Callbacks such as `channelRead0` run on the Channel's EventLoop. Inside them, it is appropriate to:

- Perform small structural request checks;
- Perform lightweight state transitions;
- Write ready responses;
- Register Future listeners;
- Schedule asynchronous work.

It is inappropriate to:

- Run synchronous JDBC;
- Make blocking HTTP client calls;
- Perform slow file reads;
- Call `Thread.sleep`;
- Wait on `future.sync()` or `await()`;
- Run unbounded CPU-heavy decompression/parsing.

A blocking handler can slow down all Channels on the same EventLoop, not just the client that sent the request.

### 10.1. Offload Heavy Work with a Bounded Executor

Conceptual example:

~~~java
private final ThreadPoolExecutor businessPool =
    new ThreadPoolExecutor(
        4,
        4,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(256),
        new ThreadPoolExecutor.AbortPolicy()
    );

@Override
protected void channelRead0(
        ChannelHandlerContext ctx, String request) {

    try {
        businessPool.execute(() -> {
            final String response;

            try {
                response = service.handle(request);
            } catch (Exception failure) {
                ctx.executor().execute(ctx::close);
                return;
            }

            try {
                ctx.executor().execute(() -> {
                    if (ctx.channel().isActive()) {
                        ctx.writeAndFlush(response);
                    }
                });
            } catch (RejectedExecutionException shuttingDown) {
                // EventLoop already shut down; drop the result for this request.
            }
        });
    } catch (RejectedExecutionException overloaded) {
        ctx.writeAndFlush("BUSY");
    }
}
~~~

`service.handle` represents application work. The executor has a bounded queue; under overload, `RejectedExecutionException` lets the server apply a rejection/backpressure policy. Do not use a thread pool with an unbounded queue for requests.

### 10.2. Preserve Response Ordering During Parallel Processing

If multiple requests on the same Channel are processed in parallel, responses can finish out of order relative to requests. If the protocol requires ordering, use a request ID/correlation ID or serialize processing per Channel. Do not assume a worker pool finishes tasks in submission order.

### 10.3. Check Channel Liveness Before Sending Results

A worker may complete after the client has already disconnected. Upon returning to the EventLoop, check `ctx.channel().isActive()` and session/request identity if reconnects occur. Do not write a stale request's response to a new connection just because the application reused a session object.

## 11. write, flush, and ChannelFuture

Netty separates queuing a message into the outbound buffer from pushing data down to the transport:

| API | Meaning |
|---|---|
| `ctx.write(msg)` | Puts message into outbound pipeline/buffer without flushing immediately |
| `ctx.flush()` | Flushes previously written messages |
| `ctx.writeAndFlush(msg)` | Writes and then flushes |
| `channel.isWritable()` | Indicates outbound buffer is below the high watermark |
| `ChannelFuture` | Asynchronous result of an I/O operation |

### 11.1. Do Not Synchronously Await Futures Inside Handlers

Incorrect:

~~~java
ctx.writeAndFlush(response).sync();
~~~

If invoked on the Channel's EventLoop, waiting synchronously can block the thread needed to complete the I/O itself. Use a listener:

~~~java
ctx.writeAndFlush(response)
   .addListener(future -> {
       if (!future.isSuccess()) {
           ctx.close();
       }
   });
~~~

Or `ChannelFutureListener.CLOSE_ON_FAILURE` when the policy is to close the Channel if the write fails.

### 11.2. When to Batch write/flush?

If a single read yields multiple requests and each has a small response, you can call `ctx.write(response)` for each request and then `ctx.flush()` in `channelReadComplete`. This can reduce flush calls.

However, `channelReadComplete` marks the end of a read batch, not a business transaction boundary. For responses produced from a worker pool after the callback, flush when the result is ready or use a deadline-bounded batching mechanism. Do not leave responses sitting in the outbound buffer indefinitely.

## 12. Backpressure: How the Server Must React to Slow-Reading Clients

If the server writes faster than the client reads, the outbound buffer can grow. Netty provides write buffer watermarks:

~~~java
.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
)
~~~

- When pending outbound bytes exceed the high watermark, the Channel can become non-writable.
- When dropping below the low watermark, the Channel becomes writable again.
- `channelWritabilityChanged` notifies when writable status changes.

Example observation:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (!ctx.channel().isWritable()) {
        // Pause producer or slow down response generation.
    } else {
        // Resume draining bounded outbound queue.
    }

    ctx.fireChannelWritabilityChanged();
}
~~~

Watermarks do not automatically bound every queue created by the application. If the application holds responses in its own queue, that queue must also enforce max size/bytes.

### 12.1. Pause Reading When Unable to Process More

One policy can temporarily turn off `AUTO_READ` when outbound is overloaded:

~~~java
if (!ctx.channel().isWritable()) {
    ctx.channel().config().setAutoRead(false);
}
~~~

When the Channel becomes writable again, the application can re-enable reading:

~~~java
if (ctx.channel().isWritable()) {
    ctx.channel().config().setAutoRead(true);
}
~~~

This is a simple example; production systems need to avoid multiple components toggling `AUTO_READ` without coordination. Account for in-flight requests, cap pending responses, and ensure other Channels are not starved.

## 13. Channel Lifecycle and Error Handling

A child Channel typically goes through:

~~~text
REGISTERED
   ↓
ACTIVE
   ↓
READ / WRITE / Writability changes
   ↓
INACTIVE
   ↓
UNREGISTERED
~~~

Common callbacks:

| Callback | Meaning |
|---|---|
| `channelRegistered` | Channel is registered with an EventLoop |
| `channelActive` | Connection is active |
| `channelRead` / `channelRead0` | Inbound message received |
| `channelReadComplete` | Completed a read batch |
| `channelWritabilityChanged` | Writable status changed |
| `exceptionCaught` | Exception propagated through the pipeline |
| `channelInactive` | Channel is no longer active |

### 13.1. Framing and Protocol Errors

If a client sends a length exceeding the limit, `LengthFieldBasedFrameDecoder` may throw `TooLongFrameException`. If the decoder sits before the business handler, the exception propagates through the pipeline to `exceptionCaught`. The server typically closes the child Channel that violated the protocol.

Do not log entire payloads for diagnostics. Log the exception class, an appropriate connection identifier, remote address per policy, and metrics; avoid leaking credentials or personal data.

### 13.2. Client Disconnects Mid-Frame

When the peer closes the socket mid-header/payload, the decoder may hold incomplete cumulation. The server needs to clean up Channel state, pending tasks, and application-owned retained buffers when the Channel becomes inactive. Never try to process a partial frame as a complete message.

### 13.3. Timeouts Differ from TCP Keepalive

`SO_KEEPALIVE` is a TCP/OS-layer mechanism and typically uses long OS-dependent intervals. It does not replace application idle timeouts, request deadlines, or heartbeats. If the protocol needs to detect clients failing to finish a frame, set a specific frame/request deadline.

## 14. Small TCP Client to Test the Server

Use a Java Socket to send two length-prefixed frames and read two responses. This client verifies the protocol at the wire-byte level:

~~~java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class TextTcpClient {
    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;

    private static void writeFrame(
            DataOutputStream out, String text) throws Exception {
        byte[] payload = text.getBytes(StandardCharsets.UTF_8);
        if (payload.length > MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException("Request too large");
        }

        out.writeInt(payload.length);
        out.write(payload);
    }

    private static String readFrame(
            DataInputStream in) throws Exception {
        int length = in.readInt();

        if (length < 1 || length > MAX_PAYLOAD_BYTES) {
            throw new IllegalStateException("Invalid response length");
        }

        byte[] payload = new byte[length];
        in.readFully(payload);
        return new String(payload, StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            socket.setSoTimeout(3000);

            DataOutputStream out =
                new DataOutputStream(socket.getOutputStream());
            DataInputStream in =
                new DataInputStream(socket.getInputStream());

            // Two frames written before a single flush.
            writeFrame(out, "ping");
            writeFrame(out, "Xin chào 🙂");
            out.flush();

            System.out.println(readFrame(in));
            System.out.println(readFrame(in));
        }
    }
}
~~~

Do not use `DataOutputStream.writeUTF` for this protocol: `writeUTF` uses modified UTF-8 and its own length format, which is not equivalent to the defined `[4-byte length][UTF-8 bytes]`.

The client reads by length-prefix; it does not assume a single `InputStream.read` returns exactly one frame.

## 15. Testing Server Handlers with EmbeddedChannel

`EmbeddedChannel` helps test pipelines without needing real sockets. The example below tests a buffer containing two request frames, verifying the business handler receives two requests and outbound produces two response frames.

### 15.1. Testing Multiple Requests and Parsing Response Bytes

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

final class TcpRequestResponseTest {
    private static final int MAX_PAYLOAD = 1024;

    @Test
    void decodesTwoRequestsAndEncodesTwoResponses() {
        List<String> received = new ArrayList<>();

        SimpleChannelInboundHandler<String> business =
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String request) {
                    received.add(request);
                    ctx.writeAndFlush("ACK:" + request);
                }
            };

        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                MAX_PAYLOAD + 4, 0, 4, 0, 4),
            new StringDecoder(StandardCharsets.UTF_8),
            new LengthFieldPrepender(4),
            new StringEncoder(StandardCharsets.UTF_8),
            business
        );

        ByteBuf wire = Unpooled.buffer();
        writeFrame(wire, "one");
        writeFrame(wire, "two");

        ByteBuf combinedOutbound = Unpooled.buffer();

        try {
            channel.writeInbound(wire);
            assertEquals(List.of("one", "two"), received);

            // LengthFieldPrepender may emit header and payload
            // as separate ByteBufs. Concatenate them to verify wire format.
            ByteBuf part;
            while ((part = channel.readOutbound()) != null) {
                try {
                    combinedOutbound.writeBytes(part);
                } finally {
                    part.release();
                }
            }

            List<String> responses = new ArrayList<>();
            while (combinedOutbound.isReadable()) {
                assertTrue(combinedOutbound.readableBytes() >= 4);
                long length = combinedOutbound.readUnsignedInt();

                assertTrue(length <= MAX_PAYLOAD);
                assertTrue(length <= combinedOutbound.readableBytes());

                responses.add(
                    combinedOutbound
                        .readCharSequence(
                            (int) length, StandardCharsets.UTF_8
                        )
                        .toString()
                );
            }

            assertEquals(
                List.of("ACK:one", "ACK:two"),
                responses
            );
        } finally {
            combinedOutbound.release();
            channel.finishAndReleaseAll();
        }
    }

    private static void writeFrame(ByteBuf out, String text) {
        byte[] payload = text.getBytes(StandardCharsets.UTF_8);
        out.writeInt(payload.length);
        out.writeBytes(payload);
    }
}
~~~

### 15.2. Why Must Outbound Parts Be Released?

`channel.readOutbound()` hands each outbound object over to the test. When the object is a `ByteBuf`, the test receives ownership and must release it. `combinedOutbound` is allocated by the test so it must also be released.

`wire` was handed over to `EmbeddedChannel.writeInbound`; do not release it again from the caller after handoff. `finishAndReleaseAll` cleans up messages still sitting in EmbeddedChannel's queues.

### 15.3. Testing Split Frames

You can feed header/payload across multiple `writeInbound` calls:

~~~java
@Test
void waitsForTheRestOfAFrame() {
    List<String> received = new ArrayList<>();

    EmbeddedChannel channel = new EmbeddedChannel(
        new LengthFieldBasedFrameDecoder(1028, 0, 4, 0, 4),
        new StringDecoder(StandardCharsets.UTF_8),
        new SimpleChannelInboundHandler<String>() {
            @Override
            protected void channelRead0(
                    ChannelHandlerContext ctx, String msg) {
                received.add(msg);
            }
        }
    );

    try {
        channel.writeInbound(
            Unpooled.wrappedBuffer(new byte[] {0, 0})
        );
        assertTrue(received.isEmpty());

        channel.writeInbound(
            Unpooled.wrappedBuffer(
                new byte[] {0, 2, 'O', 'K'}
            )
        );
        assertEquals(List.of("OK"), received);
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

The test proves the framing decoder retains an incomplete header and only emits the message once the full payload arrives.

### 15.4. Testing Protocol Violations

Add a test sending a length larger than the max frame and verify the decoder rejects it. In an integration test, verify the server closes the faulty child Channel while the listening Channel remains active and continues accepting other clients.

## 16. Operations: Observing the Right Layer

A TCP server needs metrics distinguishing transport, framing, and business layers:

| Metric | Meaning |
|---|---|
| Active child Channels | Number of currently active connections |
| Accept rate / connection failures | Status of accepting connections |
| Inbound bytes and decoded frames | Traffic volume and actual message count |
| Frame too large / malformed count | Protocol violations |
| Request latency | Business processing duration |
| Response write failures | Outbound write errors |
| Channel non-writable duration | Slow-reading clients or server writing too fast |
| Pending queue bytes/tasks | Memory and executor pressure |
| EventLoop task latency | Detecting overly long callbacks/blocking |
| Disconnect reason / idle timeout | Connection quality and peer behavior |

Do not use remote addresses or request IDs as metric labels with unbounded cardinality. Do not write sensitive payloads to logs.

### 16.1. Graceful Shutdown

A sensible shutdown sequence:

1. Stop accepting new connections by closing the listening Channel.
2. Stop accepting new requests or mark the server as draining.
3. Wait for in-flight requests within a finite deadline.
4. Close remaining child Channels.
5. Shut down the business executor and clean up unstarted tasks.
6. Call `shutdownGracefully` on boss/worker EventLoopGroups.
7. Observe shutdown results and log any remaining errors.

Closing the listener without closing child Channels leaves existing connections alive. Stopping the executor before accepted tasks finish can also drop responses or miss cleanup.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating one `channelRead` as one request | Dropped or merged messages | Framing decoder |
| Placing StringDecoder before frame decoder | Header mixed into text, split Unicode | Framing first, StringDecoder after |
| Missing outbound LengthFieldPrepender | Client cannot tell where response ends | Add framing encoder |
| Ordering outbound encoders incorrectly | Handler receives wrong message type | Trace tail → head and test wire bytes |
| Blocking inside `channelRead0` | EventLoop lag affecting multiple Channels | Offload to bounded executor |
| Calling `sync()` on EventLoop | Deadlock/frozen I/O | Future listener |
| Unbounded frame size | Memory DoS | Max frame, timeouts, and quotas |
| Not managing child Channels | Lingering connections on shutdown | ChannelGroup or registry |
| Ignoring write failures | Silent outbound errors | ChannelFuture listener |
| Unbounded business queue | Heap/direct memory growth | Bounded queue, reject/backpressure |
| Not checking Channel active when task finishes | Writing response to closed connection | Return to EventLoop and check state |
| Sharing stateful handler across Channels | Races/mixed state | Per-Channel handler or thread-safe state map |
| Confusing keepalive with request timeout | Connections hang indefinitely | Application deadlines/idle timeouts |
| Testing only the String handler | Fails to catch framing bugs | Test inbound/outbound wire bytes |

## 18. Practical Exercises

### Exercise 1 — Draw the Bidirectional Pipeline

Given `LengthFieldBasedFrameDecoder`, `StringDecoder`, `LengthFieldPrepender`, `StringEncoder`, and a business handler, draw the `addLast` order and inbound/outbound paths. Explain why outbound traverses in reverse.

### Exercise 2 — Handling Multiple Requests

One TCP read contains three request frames. Describe how many times the framing decoder emits, how many times the business handler receives requests, and how many responses are produced. Why should you never rely on socket read counts?

### Exercise 3 — Designing ServerBootstrap

Write a server binding loopback, configuring boss/worker, backlog, `TCP_NODELAY`, child initializer, and shutdown. Explain the responsibilities of the listening Channel and child Channels.

### Exercise 4 — Limiting Payloads

Configure a 64 KiB max payload for a 4-byte length-prefix protocol. Explain why `maxFrameLength` must include the header, and how the server should behave upon receiving an oversized length.

### Exercise 5 — ByteBuf Ownership

If the business handler receives a String, who manages the inbound ByteBuf? If changing the handler to receive ByteBuf directly, contrast `SimpleChannelInboundHandler` auto-release with `ChannelInboundHandlerAdapter` manual release. Can you release an outbound buffer after `writeAndFlush`?

### Exercise 6 — Offloading Business Work

A request needs to call a blocking service. Design a bounded worker pool, handle queue rejection, return results to the EventLoop, and check Channel active. Explain how to preserve response ordering when multiple requests run concurrently.

### Exercise 7 — Backpressure

A client reads very slowly and the Channel becomes non-writable. Design a policy to bound pending responses, pause the producer or `AUTO_READ`, and resume processing when writable again.

### Exercise 8 — Lifecycle

A client disconnects mid-frame. State which callbacks are invoked, how cumulation is managed, what cleanup running tasks need, and whether the server should close the listening Channel.

### Exercise 9 — EmbeddedChannel Testing

Write a test where one inbound ByteBuf contains two frames, business logic receives two requests, and outbound produces two response frames. Combine the outbound ByteBufs to verify length-prefixes and payloads.

### Exercise 10 — Integration Testing

Use a Java Socket to send two frames in a single flush and read two responses. Add tests for a client sending oversized frames, early disconnect, slow reader, and server shutdown while connections are open.

## 19. Pre-Production TCP Server Checklist

- [ ] Use `ServerBootstrap` and separate boss/worker EventLoopGroups properly.
- [ ] Listening Channel and child Channels have separate lifecycles.
- [ ] Each child Channel is configured with an appropriate pipeline.
- [ ] Framing decoder sits before String/JSON/protocol decoders.
- [ ] Max frame and byte length are checked before processing payloads.
- [ ] Understand that one read may hold multiple frames or a partial frame.
- [ ] Outbound encoders are ordered properly along tail → head.
- [ ] Business handler runs fast and never blocks the EventLoop.
- [ ] Blocking work uses a bounded executor with reject/cancel policies.
- [ ] I/O Futures are handled asynchronously; never call sync inside an EventLoop.
- [ ] ByteBuf ownership is explicit; never release after handoff.
- [ ] Responses have size limits and write failure handling.
- [ ] Watermarks, writable state, and application queues enforce backpressure.
- [ ] Exceptions/protocol violations affect only the offending child Channel.
- [ ] `channelInactive` cleans up application-owned state, tasks, and buffers.
- [ ] Shutdown closes the listener, child Channels, executors, and EventLoopGroups.
- [ ] EmbeddedChannel tests verify framing, codecs, and response bytes.
- [ ] Integration tests verify real TCP, fragmentation, coalescing, disconnects, and slow readers.

**Conclusion:** A reliable Netty TCP server organizes each step cleanly: accept connections, receive byte streams, split frames, decode payloads, process requests, encode responses, and write asynchronously. `ServerBootstrap` with boss/worker EventLoopGroups manages transport; `ChannelPipeline` combines framing and message codecs; business handlers keep callbacks short, handle errors, and respond via Futures. When lifecycle, ByteBuf ownership, backpressure, and shutdown are managed properly, the server can handle many concurrent clients without depending on TCP read/write boundaries.

# Building a Minimal TCP Echo Server and Client

This practice builds a TCP echo server and a TCP client using Netty. The client sends a line of text; the server receives that line and sends back the exact same content. Through this example, you will see how Netty opens sockets, attaches handlers to a pipeline, converts data using codecs, and manages the lifecycle of EventLoops.

## Objectives

After this lesson, you can:

- Initialize **ServerBootstrap** and **Bootstrap** for the NIO transport over TCP.
- Distinguish between an EventLoopGroup that accepts connections, one that handles I/O, and a Channel that represents a connection.
- Build a pipeline with a decoder, an encoder, and a business handler.
- Explain why TCP needs a message framing mechanism.
- Trace inbound/outbound data flow and handle connection errors.
- Recognize **ByteBuf** ownership rules when a handler passes data to an asynchronous operation.

## 1. Program Architecture

An echo server does not need to understand the business logic of the data. It receives data from a client and sends that data back over the same TCP connection.

In Netty, the main components play the following roles:

| Component | Role in the Example |
|---|---|
| **ServerBootstrap** | Configures and binds the TCP server |
| **Bootstrap** | Configures and connects the TCP client |
| **NioEventLoopGroup** | Manages EventLoops running on Java NIO |
| **EventLoop** | Processes I/O events and tasks for the Channels assigned to it |
| **Channel** | Represents a server socket or a client/server connection |
| **ChannelPipeline** | Chain of handlers processing inbound and outbound events |
| **ChannelInitializer** | Configures the pipeline when a new Channel is created |
| Codec | Converts data between bytes and application data types |
| Handler | Processes data or connection events |

A server typically has two EventLoop groups:

- **Boss group** accepts new connections and creates child connections.
- **Worker group** handles reading and writing data on child connections.

A client normally only needs one EventLoopGroup to handle its connection. Netty assigns each Channel to an EventLoop; callbacks for that Channel are executed sequentially on the corresponding EventLoop. Therefore, handlers should not perform long-blocking work.

General flow:

```mermaid
sequenceDiagram
    participant C as TCP Client
    participant CE as Client EventLoop
    participant S as TCP Server
    participant WE as Worker EventLoop

    C->>S: TCP connect
    S->>WE: Create and register child Channel
    CE->>S: Send "hello\n"
    S->>WE: Read bytes from socket
    WE->>WE: Split frame, decode to String
    WE->>C: Encode and write back "hello\n"
    CE->>C: Decode to String
    C->>C: Print result and close Channel
```

## 2. TCP Is a Byte Stream, Not a Message Stream

TCP guarantees reliable and ordered data delivery, but it does not preserve boundaries between application **write()** calls. If the client sends twice:

```java
channel.writeAndFlush("hello");
channel.writeAndFlush("netty");
```

the server may read the data as a single read **"hellonetty"**, two reads **"hello"** and **"netty"**, or many smaller chunks. The size of a single read does not define the message boundaries sent by the application.

Therefore, the application needs a framing rule to know where a message ends. Common approaches include:

- **Delimiter-based framing:** terminates with a delimiter character such as newline (**\n**). This example uses **LineBasedFrameDecoder**.
- **Length-field framing:** the beginning of the message contains the payload length. Netty provides **LengthFieldBasedFrameDecoder** and **LengthFieldPrepender**.
- **Fixed-length framing:** every frame has a fixed size.

This example uses text lines terminated by newline. The pipeline splits frames first, then decodes UTF-8. This ordering ensures the decoder receives a complete message even if the message's bytes arrive across multiple socket reads.

## 3. Preparing Dependencies

Add the Netty dependency to your Java project, for example the artifact **io.netty:netty-all**. Use a specific Netty 4.1.x version consistently managed by the project; do not let versions diverge across Netty modules.

The examples below use the Netty 4.x API and Java with **StandardCharsets.UTF_8**. Place the four classes **EchoServer**, **EchoServerHandler**, **EchoClient**, and **EchoClientHandler** in the same package so they can compile and run together.

## 4. Building the TCP Echo Server

The server binds to port **8080**, accepts TCP connections, and installs a pipeline for each child connection. The pipeline consists of a line-splitting decoder, a decoder converting bytes to a UTF-8 string, an encoder converting strings to bytes, and an echo handler.

### 4.1. Server Bootstrap Class

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class EchoServer {
    public static void main(String[] args) throws InterruptedException {
        int port = args.length > 0 ? Integer.parseInt(args[0]) : 8080;

        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap();

            bootstrap.group(bossGroup, workerGroup)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel channel) {
                            channel.pipeline()
                                    .addLast(new LineBasedFrameDecoder(8192))
                                    .addLast(new StringDecoder(StandardCharsets.UTF_8))
                                    .addLast(new StringEncoder(StandardCharsets.UTF_8))
                                    .addLast(new EchoServerHandler());
                        }
                    });

            Channel serverChannel = bootstrap.bind(port).sync().channel();
            System.out.println("Echo server listening on port " + port);

            // Wait for the server Channel to close; waiting happens on the main thread.
            serverChannel.closeFuture().sync();
        } finally {
            workerGroup.shutdownGracefully();
            bossGroup.shutdownGracefully();
        }
    }
}
```

**ServerBootstrap** is configured with boss and worker groups. **NioServerSocketChannel** selects the server socket implementation based on Java NIO. **childHandler** configures the pipeline for each socket connecting to the server; **handler** is for the server Channel itself.

**bind(port).sync()** waits for the bind operation to complete. **closeFuture().sync()** keeps the main thread waiting for the server Channel to close. These two waits do not run inside a handler and do not block the EventLoop processing I/O.

### 4.2. Handler to Receive and Echo Data

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class EchoServerHandler extends SimpleChannelInboundHandler<String> {
    @Override
    protected void channelRead0(ChannelHandlerContext context, String message) {
        System.out.println("Received: " + message);
        context.writeAndFlush(message + "\n");
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext context, Throwable cause) {
        cause.printStackTrace();
        context.close();
    }
}
```

When inbound data passes through **LineBasedFrameDecoder** and **StringDecoder**, the handler receives a **String** without the trailing newline character. The handler writes back the content with **\n** appended; **StringEncoder** converts that string into UTF-8 bytes to write to the socket.

**SimpleChannelInboundHandler<String>** is suitable here because the input object is a **String**, not a reference-counted resource. If a handler receives a **ByteBuf**, you must understand Netty's release rules before retaining or passing the buffer to an asynchronous operation.

## 5. Building the TCP Echo Client

The client connects to **127.0.0.1:8080**, sends a line when the Channel becomes active, receives the echoed line, and closes the connection.

### 5.1. Client Bootstrap Class

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class EchoClient {
    public static void main(String[] args) throws InterruptedException {
        String host = args.length > 0 ? args[0] : "127.0.0.1";
        int port = args.length > 1 ? Integer.parseInt(args[1]) : 8080;

        EventLoopGroup group = new NioEventLoopGroup();

        try {
            Bootstrap bootstrap = new Bootstrap();

            bootstrap.group(group)
                    .channel(NioSocketChannel.class)
                    .handler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel channel) {
                            channel.pipeline()
                                    .addLast(new LineBasedFrameDecoder(8192))
                                    .addLast(new StringDecoder(StandardCharsets.UTF_8))
                                    .addLast(new StringEncoder(StandardCharsets.UTF_8))
                                    .addLast(new EchoClientHandler());
                        }
                    });

            Channel channel = bootstrap.connect(host, port).sync().channel();
            channel.closeFuture().sync();
        } finally {
            group.shutdownGracefully();
        }
    }
}
```

**Bootstrap** configures a client Channel. **NioSocketChannel** is the client-side TCP socket. **connect(host, port).sync()** waits for the connection to complete; if the server is not running or unreachable, this operation fails and enters the error handling flow.

### 5.2. Handler to Send and Receive Echo

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class EchoClientHandler extends SimpleChannelInboundHandler<String> {
    @Override
    public void channelActive(ChannelHandlerContext context) {
        context.writeAndFlush("hello from Netty client\n");
    }

    @Override
    protected void channelRead0(ChannelHandlerContext context, String message) {
        System.out.println("Received echo: " + message);
        context.close();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext context, Throwable cause) {
        cause.printStackTrace();
        context.close();
    }
}
```

**channelActive** is invoked when the connection is ready. The client sends a string with a newline so the server can complete a frame. Upon receiving the response, the client prints the content and closes the Channel. **closeFuture().sync()** in the main thread completes after the Channel closes.

## 6. Running and Observing Results

Compile the four classes together with the Netty dependency in the project. Open two terminals:

**Terminal 1 — start the server**

```bash
java EchoServer 8080
```

Expected output:

```text
Echo server listening on port 8080
Received: hello from Netty client
```

**Terminal 2 — run the client**

```bash
java EchoClient 127.0.0.1 8080
```

Expected output:

```text
Received echo: hello from Netty client
```

You can use another TCP client, such as **nc**, to test the server independently of the Netty client class:

```bash
nc 127.0.0.1 8080
```

Type **hello** and press Enter. The server receives a frame and sends back **hello** with a newline. The **nc** command may not be available on every operating system; in that case, use **EchoClient** or an equivalent TCP client.

## 7. Reading the Event Flow in the Pipeline

With the pipeline added in order:

```java
channel.pipeline()
        .addLast(new LineBasedFrameDecoder(8192))
        .addLast(new StringDecoder(StandardCharsets.UTF_8))
        .addLast(new StringEncoder(StandardCharsets.UTF_8))
        .addLast(new EchoServerHandler());
```

Inbound events travel from the head of the pipeline to the tail:

1. The socket receives bytes and Netty feeds the data into the pipeline.
2. **LineBasedFrameDecoder** accumulates bytes until encountering a newline, then emits a frame.
3. **StringDecoder** converts the byte frame into a **String** using UTF-8.
4. **EchoServerHandler.channelRead0** processes the string and requests writing the response.

Outbound events travel in the opposite direction, from the handler back toward the head of the pipeline. When **EchoServerHandler** calls **context.writeAndFlush(String)**, **StringEncoder** positioned before the handler receives the string and encodes it into a **ByteBuf**. Netty then writes the buffer down to the socket.

These two directions explain why decoders are typically placed before the business handler, while encoders must lie on the outbound path from the business handler back to the socket. If you placed the encoder after the handler in this example, a write starting from the handler's context would not traverse backward through that encoder.

**ChannelInitializer** only sets up the pipeline when the Channel is created. Each child connection has its own pipeline and receives a new **EchoServerHandler** instance in this example. If you want to share a handler across multiple Channels, the handler must be designed to be thread-safe and annotated with **@ChannelHandler.Sharable** according to Netty's requirements.

## 8. ByteBuf and Memory Ownership

The main example uses **StringDecoder** and **StringEncoder**, so the business handler works with **String**. The codecs are responsible for converting between bytes and objects. When working directly with **ByteBuf**, you must follow reference counting rules:

- An allocated **ByteBuf** normally has an initial reference count of **1**.
- **SimpleChannelInboundHandler<ByteBuf>** automatically releases the inbound message by default after **channelRead0** finishes.
- If you need to pass that buffer to an outbound write or retain it beyond the callback, you must increment the reference count or create a copy before the handler releases it automatically.
- After transferring ownership to the outbound pipeline, do not release it again yourself if you no longer hold your own separate reference.

For example, a raw echo handler can retain a view of the buffer before writing:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class RawEchoHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext context, ByteBuf message) {
        context.writeAndFlush(message.retainedDuplicate());
    }
}
```

**retainedDuplicate()** creates a view with independent reader/writer indices and increments the reference count of the shared backing memory. After the callback finishes, **SimpleChannelInboundHandler** releases the inbound message; the retained reference still belongs to the outbound write. When Netty completes or discards the outbound message, that reference is released. If you use **duplicate()** without retaining and let the handler auto-release the message, the outbound write may access a buffer that has already been freed.

If you want an independent buffer, you can copy the data instead of sharing memory. Copying incurs additional memory and CPU overhead but simplifies ownership. Which approach to choose depends on data lifetime and performance requirements.

## 9. EventLoop and What Not to Do in a Handler

Netty uses an EventLoop to process socket events and callbacks. One EventLoop can serve multiple Channels; callbacks for a given Channel are processed sequentially on the EventLoop bound to that Channel. This model reduces locking needs when accessing per-Channel state, but means a long-blocking handler can slow down multiple connections.

Avoid performing work like the following directly inside a handler:

- Making synchronous HTTP or database calls and waiting for results.
- Performing large blocking file reads/writes.
- **Thread.sleep()** or waiting on a lock that may be held for a long time.
- Running heavy CPU loops or unbounded data processing.

If blocking work is needed, offload it to an executor with bounded threads and a bounded queue. Once the result is ready, send the response via the Channel. Do not spawn a new thread per message; that approach makes resource control difficult under load.

The **bind(...).sync()**, **connect(...).sync()**, and **closeFuture().sync()** calls in the example are invoked from the main thread. They wait for results on the startup thread and are not blocking calls placed inside a handler.

## 10. Common Errors and Diagnostics

| Symptom | Common Cause | How to Check |
|---|---|---|
| **Connection refused** | Server not running, wrong host/port, or port not listening | Check server bind logs and the address the client connects to |
| **Address already in use** | Port is already used by another process | Choose another port or identify the process holding the port |
| Client sends data but server does not respond | Line lacks a newline so the decoder has not emitted a frame | Send **\n** or switch to framing suitable for the protocol |
| **TooLongFrameException** | Frame exceeds the **8192**-byte limit | Inspect sent data and align frame size limits |
| Corrupted Vietnamese characters | Both sides use different charsets or decode before a complete frame | Use UTF-8 consistently and split frames before **StringDecoder** |
| Slow EventLoop response | Handler runs blocking work or takes too long on CPU | Measure callback duration and offload blocking tasks to an executor |
| **IllegalReferenceCountException** | Buffer released too early, released twice, or used after transferring ownership | Inspect where **ByteBuf** is allocated, retained, transferred, and released |

When debugging, log important events such as **channelActive**, **channelInactive**, **exceptionCaught**, remote address, and frame size. Do not log entire sensitive payloads. Ensure handlers close the Channel when encountering unrecoverable errors while recording the cause for investigation.

## 11. Testing Handlers with EmbeddedChannel

**EmbeddedChannel** allows testing a pipeline in memory without opening a real TCP socket. This is a fast way to verify that decoders, encoders, and handlers work together properly. The example below uses JUnit 5 to test the server handler:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class EchoServerHandlerTest {
    @Test
    void echoesOneLine() {
        EmbeddedChannel channel = new EmbeddedChannel(
                new LineBasedFrameDecoder(8192),
                new StringDecoder(StandardCharsets.UTF_8),
                new StringEncoder(StandardCharsets.UTF_8),
                new EchoServerHandler()
        );

        try {
            channel.writeInbound(
                    Unpooled.copiedBuffer("ping\n", StandardCharsets.UTF_8)
            );

            ByteBuf response = channel.readOutbound();
            assertNotNull(response);
            try {
                assertEquals("ping\n", response.toString(StandardCharsets.UTF_8));
            } finally {
                response.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

The test feeds a byte frame into the pipeline, reads the outbound **ByteBuf**, and verifies the echoed content. The test explicitly releases the retrieved buffer; **finishAndReleaseAll()** cleans up any remaining messages in the EmbeddedChannel. This test verifies pipeline processing, but does not replace integration tests for bind, connect, timeouts, socket closure, or real network failures.

Cases to add when extending this practice:

- Send two lines in a single write and verify the server returns both frames.
- Split one line across multiple writes to verify the decoder accumulates bytes.
- Send a frame longer than the limit and verify the connection is handled according to the error policy.
- Test the client when the server closes the connection before sending a response.

## 12. Extension Directions for Production Applications

The current example is suitable for learning basic TCP flow. When developing into a real service, policies tailored to the protocol and load must be added:

- **Timeouts and lifecycle:** configure connect timeout, idle timeout, and controlled connection closing.
- **Backpressure:** set limits on the write queue; monitor **Channel.isWritable()** and **channelWritabilityChanged** events to throttle emission rate. Avoid holding an unbounded number of messages in memory.
- **TLS:** add **SslHandler** at the head of the pipeline to encrypt/decrypt data before frame decoders and application codecs. Configure certificates and peer identity verification appropriate for the environment.
- **Protocol validation:** limit frame sizes, validate input data, and handle invalid messages.
- **Observability:** measure connection counts, byte counts, latency, decode errors, handler processing time, and how often a Channel becomes unwritable.
- **Graceful shutdown:** stop accepting new connections, finish or reject remaining work according to policy, close Channels, and shut down the EventLoopGroup.

TCP echo should not be treated as a complete application protocol. A real service must define frame format, protocol version, authentication, authorization, timeouts, and behavior when clients send malformed data.

## 13. Self-Practice Exercises

1. Replace the fixed message in **EchoClientHandler** with a string received from command-line arguments. Always append a newline to terminate the frame.
2. Replace **LineBasedFrameDecoder** with **LengthFieldBasedFrameDecoder** and **LengthFieldPrepender**. Describe the structure of the length header and byte order.
3. Allow the client to send multiple lines before closing the Channel. The server must echo each line in the correct order.
4. Add logging for **channelActive**, **channelInactive**, and **exceptionCaught**; compare logs on both sides when the client proactively closes the connection.
5. Add TLS to the pipeline and verify the client only connects successfully when trust is configured properly.
6. Generate load from multiple concurrent clients; observe the EventLoop, latency, and writable state when send rate exceeds processing rate.

## 14. Review Questions

**Why can the server not assume one channelRead corresponds to one write from the client?**

Because TCP provides a continuous byte stream. Data segmentation depends on the socket, operating system, and read timing; application message boundaries are not preserved. Framing is required to reconstruct messages.

**Why must LineBasedFrameDecoder come before StringDecoder?**

The decoder needs to determine frame boundaries on the byte stream before converting a complete frame into a string. If arbitrary byte chunks were decoded first, multi-byte UTF-8 character boundaries could also be split.

**What two things does writeAndFlush perform?**

**write** places the message into the outbound pipeline/buffer; **flush** asks Netty to push written data toward the transport. Multiple **write** calls can be batched followed by a single flush to reduce flush frequency when appropriate.

**Why should blocking APIs not be called inside a handler?**

Handlers run on the EventLoop. When a callback waits for I/O or a lock, the EventLoop cannot process other events for the Channels assigned to it, increasing latency and reducing throughput.

**When is retainedDuplicate() needed in a raw echo handler?**

When a handler uses **SimpleChannelInboundHandler<ByteBuf>** and wants to forward inbound data to outbound after the callback. The handler automatically releases the message when the callback ends, so an extra reference must be kept for the outbound write. **retainedDuplicate()** increments the reference count and creates a view with independent indices.

Complete this practice when you can run the server and client, explain the inbound/outbound pipeline flow, demonstrate framing working on fragmented data, and accurately describe buffer ownership and the role of the EventLoop.

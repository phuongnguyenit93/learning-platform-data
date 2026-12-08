# From Sockets to Channel, EventLoop, Pipeline, and Handler

> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients/servers with Netty. This lesson moves from TCP sockets to Netty's core abstractions: `Channel`, `EventLoop`, `ChannelPipeline`, and `ChannelHandler`. Subsequent deep dives can continue with codecs, ByteBuf, TLS, backpressure, TCP/UDP, and testing.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between an OS socket, a Java NIO `SocketChannel`, and a Netty `Channel`.
2. Describe how `EventLoop` serves multiple connections without creating one thread per socket.
3. Trace the path of data through inbound and outbound handlers in a `ChannelPipeline`.
4. Write a small Netty TCP server, using codecs to handle message boundaries and reply to clients.
5. Identify fundamental mistakes: blocking the EventLoop, misunderstanding TCP's byte-stream nature, holding a `ByteBuf` after release, and writing faster than the receiver can consume.

## 1. From Traditional Sockets to Netty

Suppose a server needs to receive `PING\n` command lines from thousands of TCP clients and return `ACK: PING\n`. At the OS layer, a **socket** represents a communication endpoint. A TCP connection has IP addresses and ports on both sides, capable of reading/writing bytes through the socket once the connection is established.

With simple blocking socket programming, a server typically calls `accept()` on a connection and dedicates a thread to `read()` and `write()` for that client. While `read()` waits for data, the thread can block. This is easy to understand, but as connection counts rise, maintaining many threads incurs memory, context-switching, and operational costs.

Java NIO provides non-blocking channels and `Selector` so a single thread can monitor read/write readiness across many sockets. Netty builds atop I/O mechanisms like Java NIO and OS native transports, delivering a more consistent event-processing model, pipeline, buffers, and connection lifecycle management.

| Concept | Role | Key Point to Remember |
| --- | --- | --- |
| TCP Socket | Network communication endpoint managed by the OS | TCP carries a **byte stream**, not automatic message boundaries |
| Java NIO `SocketChannel` | Java API for socket operations capable of non-blocking mode | You must organize the event-selection loop and buffer handling yourself if used directly |
| Netty `Channel` | Netty abstraction of an I/O entity | Has a pipeline, configuration, state, `EventLoop`, and asynchronous operations |
| `EventLoop` | Loop executing I/O tasks/events | One EventLoop typically handles multiple Channels |
| `ChannelPipeline` | Chain of handlers attached to each Channel | Defines inbound and outbound processing flows |
| `ChannelHandler` | Component processing events or transforming data | Can handle protocols, validation, logging, business logic, and errors |

**Netty does not replace the TCP protocol.** It helps developers organize and operate asynchronous TCP/UDP communication. The `Channel` and `Handler` concepts belong to Netty, not a guarantee that each operation translates into an individual TCP packet.

### Why Add Another Abstraction Layer?

Imagine TCP delivering two byte reads to the server: first `"PI"`, then `"NG\n"`. If business logic handles `channelRead` and immediately treats each read as a command, it will parse incorrectly. Netty lets you place a **framing** decoder handler before the business handler. The framing handler waits until `\n` arrives, then forwards `"PING"` as a single complete message.

This is why Netty needs all four: **Channel to communicate**, **EventLoop to run events**, **Pipeline to order processing**, and **Handler to perform each step**.

## 2. Big Picture of a Netty TCP Server

```mermaid
flowchart TB
    C["TCP client"] --> OS["OS Socket / TCP stack"]
    OS --> P["Server Channel: accepts connections"]
    P --> B["Boss EventLoopGroup: accept"]
    B --> S["Client child SocketChannel"]
    S --> W["Worker EventLoop: read/write and run Channel tasks"]
    W --> L["Channel's dedicated ChannelPipeline"]
    L --> F["Frame decoder"]
    F --> D["Message decoder"]
    D --> H["Business handler"]
    H --> E["Outbound encoder"]
    E --> OS
```

The diagram shows the logical flow. In reality, the pipeline belongs to `SocketChannel` and handlers are invoked by the EventLoop when events occur; the EventLoop is not a standalone byte-transforming layer sitting between Channel and Pipeline.

Common components:

- `ServerBootstrap` configures a TCP server, attaching `EventLoopGroup`s, server channel type, and `ChannelInitializer` for accepted connections.
- `NioServerSocketChannel` is the Netty Channel representing the listening socket; it accepts new connections.
- `NioSocketChannel` is the Netty Channel representing each client TCP connection; each connection has its own `ChannelPipeline`.
- `NioEventLoopGroup` manages multiple EventLoops, which execute assigned I/O processing and tasks.
- `ChannelInitializer<SocketChannel>` builds the pipeline when Netty initializes a new child Channel.
- `ChannelHandlerContext` binds a handler to the pipeline, Channel, and event-propagation mechanism.

### How Do Boss and Worker Differ?

With the common `group(bossGroup, workerGroup)` configuration, **boss** manages accepting new connections on the server channel; **worker** manages accepted child channels, including read/write events and handler callbacks. One worker EventLoop can serve many connections, so this model is not "one thread per client."

In a typical I/O configuration, once a Channel is registered with an EventLoop, that Channel's I/O callbacks execute sequentially on its assigned EventLoop for the duration of registration. This makes working with Channel-local state simpler, yet **does not make every handler thread-safe**: there may be state shared across multiple Channels, tasks on other executors, or asynchronous callbacks.

> **Distinction:** The Server Channel listening on port 8080 is not the child SocketChannel exchanging data with a client. Each child SocketChannel has its own pipeline and communication session.

## 3. Channel: Where I/O and Connection Lifecycle Happen

Netty's `Channel` provides operations such as `bind()`, `connect()`, `read()`, `write()`, `flush()`, and `close()`. Asynchronous I/O operations typically return a `ChannelFuture`: an object tracking the operation's completion outcome, to which you can attach listeners instead of blocking.

Example:

```java
ChannelFuture future = channel.writeAndFlush(message);
future.addListener((ChannelFutureListener) completed -> {
    if (!completed.isSuccess()) {
        completed.cause().printStackTrace();
    }
});
```

`writeAndFlush` queues data to write and requests a flush. The future succeeding generally means Netty's write operation completed per transport semantics; **it does not prove the client received, decoded, or processed the message**. If business-level confirmation is required, the protocol must define its own ACK or response message.

### Key Events

| Callback / Event | Common Meaning | Use Case |
| --- | --- | --- |
| `handlerAdded` | Handler was added to the pipeline | Initialize resources tied to the handler |
| `channelRegistered` | Channel registered with an EventLoop | Track EventLoop attachment |
| `channelActive` | Channel transitioned to active state | Send greeting, initialize session; for TCP child, typically when connection is ready |
| `channelRead` / `channelRead0` | An inbound message arrived at the handler | Decode or process request |
| `channelReadComplete` | Current read batch ended | Potential place to flush queued responses |
| `channelWritabilityChanged` | Channel writability state changed | Adjust rate of data creation/pushing |
| `exceptionCaught` | An exception propagated to the handler | Log error, decide whether to close connection |
| `channelInactive` | Channel became inactive | Clean up session state |
| `channelUnregistered` | Channel detached from EventLoop | Finish registration-related cleanup |

Not every Channel follows the exact progression of a TCP connection. For instance, `DatagramChannel` serves UDP, where data is sent/received as datagrams with no TCP connection handshake.

### Reference Event Sequence

For a TCP client accepted by the server:

```text
ServerChannel accept()
    ↓
Child SocketChannel created and registered onto worker EventLoop
    ↓
handlerAdded / channelRegistered / channelActive (depending on init phase)
    ↓
channelRead ... channelReadComplete (repeats many times)
    ↓
channelInactive → channelUnregistered (on disconnect)
```

This diagram describes the general progression; do not build business logic assuming an absolute ordering across every initialization callback in every transport type. A single `channelRead` also does not equate to a single user command.

## 4. EventLoop: Asynchronous Execution Mechanism

EventLoop continuously processes I/O events and scheduled tasks. It does not spawn a new thread for each `channelRead`. On a worker EventLoop, execution can look like:

```text
EventLoop #2
  ├─ handle read for Channel A
  ├─ run handler for Channel A
  ├─ handle write for Channel B
  ├─ run scheduled task for Channel C
  └─ continue waiting for / consuming new I/O events
```

Its strength is that a bounded number of threads can serve many Channels as long as handlers do not hold the thread for long.

**Rule:** Callbacks running on the EventLoop must finish fast. Operations such as synchronous database queries, blocking HTTP calls, blocking large file reads, `Thread.sleep()`, or overly heavy encryption can increase latency for **all Channels sharing that EventLoop**.

When time-consuming work is required, you can:

1. Use asynchronous APIs of external services, continuing processing when the future completes.
2. Offload blocking tasks to a dedicated executor with bounded task and queue limits.
3. When you need to touch Channel state again, dispatch the callback back onto the EventLoop via `ctx.executor().execute(...)` (or equivalent coordination), checking that the connection is still active.

Sketch illustrating offloading heavy processing off the EventLoop:

```java
// applicationExecutor: dedicated executor, provisioned and closed by the application.
CompletableFuture
    .supplyAsync(() -> callBlockingService(request), applicationExecutor)
    .whenComplete((result, error) ->
        ctx.executor().execute(() -> {
            if (!ctx.channel().isActive()) {
                return;
            }
            if (error != null) {
                ctx.close();
            } else {
                ctx.writeAndFlush(result);
            }
        })
    );
```

This illustrates the mechanism; `request`, `result`, and `callBlockingService` must be defined in your application. If `request` holds a `ByteBuf`, you must manage ownership and reference counts before passing it across threads. A safer approach is decoding/copying data into an independent Java object first.

## 5. ChannelPipeline and Handlers: Which Way Does Data Travel?

Each Channel has a `ChannelPipeline` consisting of handlers added in order. A handler can receive and forward:

- **Inbound:** data/events flowing from the transport into the application, such as `channelRead`, `channelActive`.
- **Outbound:** operations flowing from the application toward the transport, such as `write`, `flush`, `connect`, `close`.

Main handler types:

| Type | Used For | Examples |
| --- | --- | --- |
| `ChannelInboundHandler` | Receiving and forwarding inbound events | Authentication, packet validation, business handlers |
| `ChannelOutboundHandler` | Intercepting outbound operations | Encoders, write throttling, logging |
| `ChannelDuplexHandler` | Handling both inbound and outbound | Bidirectional monitoring |
| `ChannelInitializer` | Assembling initial pipeline for a Channel | Installing codecs and business handlers |
| `ByteToMessageDecoder` | Reassembling/decoding bytes into messages | `LineBasedFrameDecoder` |
| `MessageToMessageDecoder` / `Encoder` | Transforming message types | `StringDecoder` / `StringEncoder` |
| `SimpleChannelInboundHandler<T>` | Handling inbound messages of type `T` | Business handlers with auto-release for eligible inputs |

### Directions to Remember

Suppose the pipeline is declared in this order:

```text
HEAD → [LineBasedFrameDecoder] → [StringDecoder]
     → [StringEncoder] → [EchoHandler] → TAIL
```

When a client sends `"ping\n"`:

```mermaid
flowchart LR
    R["TCP bytes"] --> F["LineBasedFrameDecoder"]
    F --> D["StringDecoder"]
    D --> H["EchoHandler: String 'ping'"]
    H -->|writeAndFlush String| E["StringEncoder"]
    E --> T["TCP bytes 'ACK: ping\n'"]
```

**Inbound** advances from `HEAD` to `TAIL` and invokes only inbound-capable handlers. **Outbound** moves backward from `TAIL` toward `HEAD` and invokes only outbound-capable handlers.

There is an easily confused detail: calling `ctx.writeAndFlush(...)` starts searching for outbound handlers **preceding the current handler's position** in the pipeline; whereas `channel.writeAndFlush(...)` starts from the tail of the pipeline. Hence, when calling `ctx.writeAndFlush` inside `EchoHandler` at the end of the chain, `StringEncoder` placed before `EchoHandler` encodes the response properly.

An inbound handler that wants downstream handlers to receive the same event can call `ctx.fireChannelRead(msg)`. If it has finished consuming the message, it does not need to forward it. Forwarding is tied to **buffer ownership**: never both release and forward a `ByteBuf` that is no longer valid.

### A Pipeline Does Not Mean "One Handler Runs in Its Own Thread"

Handlers in the same pipeline normally execute on the Channel's EventLoop; adding more handlers **does not increase the number of threads**. If you want to assign a handler to a separate `EventExecutorGroup`, Netty supports that configuration, though you must control synchronization, processing order, and queue overhead.

Annotate with `@Sharable` only when the handler is genuinely safe to share across multiple Channels. A handler storing counters or session state in fields should typically be instantiated **once per Channel**, or redesigned with properly synchronized shared state.

## 6. Complete Example: Framed TCP Echo Server

Below is a Java example using the Netty 4.x API. Each line ends with `\n`. The server reads a UTF-8 line and sends back `ACK: <content>\n`. The application needs the corresponding Netty dependency in the project; the Java file can be named `NettyEchoServer.java`.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class NettyEchoServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(8192))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new EchoHandler());
                    }
                });

            Channel serverChannel = bootstrap.bind(8080).sync().channel();
            System.out.println("Netty server listening on port 8080");
            serverChannel.closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully().sync();
            workerGroup.shutdownGracefully().sync();
        }
    }

    public static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            ctx.writeAndFlush("ACK: " + line + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }
}
```

**Step-by-step analysis:**

1. `new NioEventLoopGroup(1)` creates a boss group with one EventLoop; the worker group picks a default EventLoop count per Netty's configuration.
2. `bootstrap.bind(8080).sync()` opens the server socket, completing the bind before the program waits for server shutdown. `sync()` in `main` waits during startup, **not** inside an EventLoop callback.
3. `ChannelInitializer` runs for each child Channel to assemble a per-connection pipeline.
4. `LineBasedFrameDecoder(8192)` splits lines with an 8192-byte frame length limit; if no terminator is found, the decoder holds bytes while waiting for more data. The limit prevents a client from sending an unbounded line; exceeding it raises a decoding error.
5. `StringDecoder` turns a line-split `ByteBuf` into a UTF-8 `String`. `StringEncoder` handles the reverse direction.
6. `EchoHandler` receives each complete `String` in `channelRead0`, without managing TCP read buffers manually.
7. `ChannelFutureListener.CLOSE_ON_FAILURE` requests closing the Channel if writing the response fails.
8. The `finally` block shuts down both EventLoopGroups when the server stops.

You can use a line-based TCP client (such as netcat) to connect to port 8080 and enter:

```text
Client sends:   ping\n
Server replies: ACK: ping\n

Client sends:   hello\n
Server replies: ACK: hello\n
```

This is a **notation representing the newline character** in the example; when actually sending, the client must emit an actual newline byte, not a literal backslash and `n`.

### Two TCP Scenarios Solved by Framing

| Data Netty Receives from Transport | Result After `LineBasedFrameDecoder` |
| --- | --- |
| Read 1: `"pi"`, Read 2: `"ng\n"` | One frame `"ping"` |
| Single read: `"a\nb\n"` | Two frames `"a"` and `"b"` |

Boundaries between reads depend on the network, kernel, and buffers; never rely on those boundaries to delimit messages. Other protocols can use length-based framing, such as `LengthFieldBasedFrameDecoder`, instead of `\n`.

## 7. Managing ByteBuf and Message Ownership

Netty typically carries binary data in `ByteBuf`. Unlike a plain `byte[]` array, many `ByteBuf` instances use **reference counting** to manage resources, especially direct/off-heap memory.

Basic rules:

- If a handler **receives and retains ownership** of a `ByteBuf` without passing it on, release it when done.
- If forwarding an inbound message via `ctx.fireChannelRead(msg)`, processing/release ownership transfers to downstream components; do not release early.
- `SimpleChannelInboundHandler<T>` auto-releases the message it consumes after `channelRead0` by default (for reference-counted messages). Do not keep such a `ByteBuf` for asynchronous use after the callback without incrementing its reference count or copying the data.
- `retain()`/`retainedDuplicate()` increment the reference count and carry a corresponding release responsibility. Plain `slice()`/`duplicate()` share the underlying data region without creating independent ownership.
- When passing data to a worker outside the EventLoop, the easiest approach to manage is decoding/copying into an immutable object or non-reference-counted data first.

Simple example of manually consuming a `ByteBuf` in `ChannelInboundHandlerAdapter`:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        ByteBuf buf = (ByteBuf) msg;
        // Read and process buf immediately within the callback.
        processBytes(buf);
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
```

This illustration assumes the handler only receives `ByteBuf` and `processBytes` does not retain the buffer. If multiple message types exist, check the type before casting. With `SimpleChannelInboundHandler<ByteBuf>`, you normally do not release manually inside `channelRead0`, since that handler already performs auto-release.

## 8. Backpressure, TLS, and TCP/UDP Differences

On the write side, `ctx.write(...)` enqueues the message onto the outbound path; `flush()` pushes pending writes down to the transport. Calling `writeAndFlush(...)` for every small message is convenient, though under high load it can trigger many flushes. You can batch `write` calls and `flush` at appropriate points, as long as latency and protocol requirements are met.

**Backpressure** arises when the application produces data faster than the network channel or receiver can consume it. `channel.isWritable()` and `channelWritabilityChanged(...)` report writability changes based on outbound buffer watermarks (configured via `WRITE_BUFFER_WATER_MARK`). These are signals to pause or slow down data producers, not hard memory caps or guarantees that the client has processed data. `AUTO_READ` reading behavior can also be tuned intentionally when designing bidirectional flow control.

For TLS, `SslHandler` is normally placed at the front of the pipeline so inbound data is TLS-decrypted before application decoders, and outbound data is encrypted before hitting the socket. Handshakes, certificate errors, and TLS closure are asynchronous states requiring dedicated handling.

For UDP, Netty still uses Channel, EventLoop, and Pipeline, yet data arrives as datagrams—typically using `DatagramChannel` and `DatagramPacket`, which includes both payload and sender/recipient addresses. Do not apply the TCP child `SocketChannel` model or **byte-stream** framing verbatim to UDP: each UDP datagram already has packet boundaries, but may be lost, duplicated, or arrive out of order.

## 9. Testing Pipelines with EmbeddedChannel

`EmbeddedChannel` lets you verify codec/handler logic in memory without opening TCP ports. The example below verifies that piecemeal incoming data only triggers a response once a newline arrives. Place the test class in an environment with Netty and JUnit Jupiter; `EchoHandler` is the `public static` class from the server example above.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class NettyEchoServerTest {
    @Test
    void repliesOnlyAfterCompleteLine() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(8192),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new NettyEchoServer.EchoHandler()
        );

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "pi", StandardCharsets.UTF_8));
            assertNull(ch.readOutbound());

            ch.writeInbound(Unpooled.copiedBuffer(
                "ng\n", StandardCharsets.UTF_8));
            ByteBuf response = ch.readOutbound();

            assertNotNull(response);
            try {
                assertEquals("ACK: ping\n",
                    response.toString(StandardCharsets.UTF_8));
            } finally {
                response.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

This test primarily checks **framing + decoder + handler + encoder**. It does not verify network performance, real TCP fragmentation, OS behavior, or TLS handshakes over a real network. Additional edge cases to test include oversized frames, multiple frames in one read, early client disconnect, write failures, and ByteBuf leaks.

## 10. Common Mistakes

| Mistake | Consequence | How to Handle |
| --- | --- | --- |
| Treating one `channelRead` as one message | Incomplete parsing or merged messages | Use protocol-appropriate framing: delimiter, length field, or custom decoder |
| Thinking one EventLoop serves only one Channel | Thread waste, misunderstanding scalability | Understand many-Channel → one-EventLoop mapping |
| Thinking every handler has its own thread | Broken blocking or state-sharing designs | Identify which executor runs callbacks and bound work on the EventLoop |
| Calling blocking APIs inside handlers | Other connections on the same EventLoop stall | Offload or use asynchronous APIs |
| Assuming `writeAndFlush` success means peer processed the request | Premature business completion reporting | Use application-protocol responses/ACKs |
| Holding `ByteBuf` after handler auto-releases | Accessing freed memory | Copy data or manage `retain`/`release` carefully |
| Sharing stateful handler fields without synchronization | Cross-connection data corruption | Instantiate handlers per Channel or manage state safely |
| Ignoring writability state | Outbound queues and memory grow unbounded | Enforce limits, backpressure, monitor `isWritable()` |
| Writing handlers without an exception path | Errors ignored, connections left uncleaned | Establish an `exceptionCaught` policy and close connections appropriately |

## 11. Self-Check

1. A TCP connection delivers `"GET"` on the first read and `" /home\n"` on the second read. Why shouldn't you parse the command directly inside each `channelRead` event?
2. A server has 5,000 clients yet only a bounded number of worker EventLoops. What enables it to serve so many clients, and what could slow them all down?
3. In pipeline `FrameDecoder → StringDecoder → StringEncoder → BusinessHandler`, why does `ctx.writeAndFlush(String)` inside `BusinessHandler` still pass through `StringEncoder`?
4. When a handler retains a `ByteBuf` to hand off to a task outside the EventLoop, what must it do to prevent memory-lifecycle errors?
5. How does a successful write `ChannelFuture` differ from a client application ACK?
6. If you need to receive UDP datagrams, which Channel/Pipeline structures can be reused, and what differs from TCP?

**Practice exercise:** extend the echo server into an `UPPERCASE` service: each UTF-8 line returns uppercase letters per application rules. Then write `EmbeddedChannel` tests for (a) one line split across two `ByteBuf`s, (b) two lines arriving together, and (c) a line exceeding the 8192-byte limit. Finally, observe `channelWritabilityChanged` when intentionally generating heavy outbound load in a test environment.

## Key Takeaways

A **TCP socket** transfers a byte stream. Netty uses **Channel** to represent I/O endpoints, **EventLoop** to dispatch asynchronous events, **Pipeline** to route bidirectional processing, and **Handlers** to implement each protocol step. To build correct and stable applications, you must define message boundaries, keep EventLoop callbacks short, manage `ByteBuf` ownership, and monitor writability as load rises.

# The Reactor Pattern and Separating Connection Acceptance from Connection Processing

## 1. Why Separate Accepting and Processing Connections?

Consider a TCP server with 30,000 connected devices. Most devices wait for data; some send short messages, some send slowly, and some require business processing. If the server dedicates one Java thread just to wait on each connection, thread, stack, context-switching, and resource-management costs grow with the number of connections. If a single thread both **accepts** new connections and directly runs long business tasks, accepting subsequent connections can be delayed.

**Reactor** solves I/O coordination by **waiting for signals that an I/O operation is ready**, then **dispatching events** to the appropriate handler. One thread running an event loop can monitor many sockets. With a multi-Reactor architecture, we can cleanly separate:

- **Accepting connections (accept):** waiting on the listening socket, accepting new TCP sockets.
- **Handling I/O of accepted connections:** monitoring read/write readiness on those sockets, processing messages through a pipeline.
- **Long-running business processing:** when needed, offloading to a separate resource-controlled executor so the I/O thread is not blocked.

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, this is the foundation for understanding why **ServerBootstrap** usually has two **EventLoopGroup**s, how a **Channel** is assigned to an **EventLoop**, why **ChannelPipeline** receives events sequentially on a Channel, and why blocking an EventLoop increases latency across many connections.

### Learning Outcomes

After this lesson, you will be able to:

1. Explain the Reactor pattern based on **I/O readiness** and the role of Java NIO **Selector**.
2. Draw the flow from **listening socket → acceptor → worker EventLoop → ChannelPipeline → handler**.
3. Distinguish **single Reactor**, **Reactor with a business worker pool**, and **multiple Reactors with boss/worker**.
4. Configure a Netty TCP server with an acceptor group and an I/O worker group; test a pipeline with **EmbeddedChannel**.
5. Identify mistakes such as blocking the EventLoop, unbounded queues, wrong-thread registration, **ByteBuf** leaks, and missing backpressure.

## 2. At Which Layer Does Reactor Operate?

### 2.1. Reactor Receives Readiness Signals, Not Completed Business Results

In Java NIO, **Selector** monitors **SelectableChannel** instances configured as non-blocking and registered with it. Each registration has a **SelectionKey** containing the operations of interest (*interest operations*) and the currently ready events (*ready operations*).

For TCP, the key events include:

| Java NIO Signal | Interpretation | Typical reaction |
| --- | --- | --- |
| **OP_ACCEPT** | ServerSocketChannel has a connection waiting to be accepted | Call **accept()**, configure the new socket, and register I/O handling |
| **OP_CONNECT** | Non-blocking SocketChannel is ready to complete connecting | Call **finishConnect()** according to state |
| **OP_READ** | Socket can be read without traditional blocking wait | Call **read()**, handle actual byte count received and EOF state |
| **OP_WRITE** | Socket can accept more data into its send buffer | Attempt to write pending data; drop OP_WRITE interest when nothing remains to write |

**Readable readiness does not mean a complete application message has arrived.** TCP provides a byte stream; a single **read()** may receive part of a frame, multiple frames, or a connection close. **Writable readiness** likewise does not mean the peer has received or processed the data; it only permits attempting to push more bytes into the send path.

Reactor is a **readiness notification + event dispatch** pattern. In the **Proactor** model in its strict sense, a program typically registers an asynchronous I/O operation and receives a **completion notification** when that operation finishes. You should not call every future-returning API a Proactor: Netty has **ChannelFuture** for asynchronous operation results, yet its typical NIO infrastructure still uses an EventLoop and readiness notifications.

### 2.2. Components of the Reactor Pattern

~~~mermaid
flowchart LR
    Socket["One or more sockets"] -->|Readiness events| Demux["Demultiplexer: Selector"]
    Demux --> Loop["Reactor / EventLoop"]
    Loop --> Dispatcher["Dispatch by Channel and event"]
    Dispatcher --> Accept["Acceptor"]
    Dispatcher --> Read["Read / Decode handler"]
    Dispatcher --> Write["Write / Flush handler"]
~~~

The **event demultiplexer** monitors multiple event sources; the **Reactor/EventLoop** retrieves ready events and dispatches them; **handlers** perform the brief necessary actions. After each iteration, the EventLoop continues observing the other sockets.

A minimal loop illustrating Java NIO (pseudocode, omitting error handling and resource cleanup):

~~~java
while (running) {
    selector.select(); // Wait for at least one event or wakeup.
    Iterator<SelectionKey> keys =
        selector.selectedKeys().iterator();
    while (keys.hasNext()) {
        SelectionKey key = keys.next();
        keys.remove(); // Avoid reprocessing stale selected keys.

        if (!key.isValid()) {
            continue;
        }
        if (key.isAcceptable()) {
            acceptNewConnections(key);
        } else {
            if (key.isConnectable()) {
                completeConnection(key);
            }
            if (key.isReadable()) {
                readAvailableBytes(key);
            }
            if (key.isValid() && key.isWritable()) {
                flushPendingWrites(key);
            }
        }
    }
}
~~~

Here **acceptNewConnections**, **readAvailableBytes**, and **flushPendingWrites** represent non-blocking operations that check their results—not an invitation to run database queries, large file reads, or sleep inside handlers. With Netty, the framework already provides the loop and registration/dispatch machinery, so applications typically **do not write their own selector loop**.

## 3. Why Should Acceptor and Worker Have Separate Responsibilities?

For a TCP server, **ServerSocketChannel** is the listening socket. It does not receive payloads from a connected client; it accepts new sockets via **accept()**. Each accepted socket has its own **SocketChannel** for reading/writing bytes. Distinguishing these two Channel types is the key to understanding Netty's architecture.

~~~mermaid
sequenceDiagram
    participant C as TCP client
    participant B as Boss EventLoop
    participant S as Listening Channel
    participant W as Worker EventLoop
    participant P as Child ChannelPipeline
    C->>S: TCP connection request
    S-->>B: OP_ACCEPT ready
    B->>S: accept()
    S-->>B: Accepted SocketChannel
    B->>W: Register child Channel
    Note over W,P: Worker continues serving this Channel
    C->>W: TCP bytes
    W->>P: channelRead -> decoder -> handler
    P->>W: writeAndFlush(response)
    W-->>C: Write response over TCP
~~~

Responsibilities:

1. **Boss/acceptor** handles readiness on the listening Channel and accepts new sockets, then hands those Channels over to workers. It must return quickly to the accept loop.
2. **Worker EventLoop** registers child Channels, observes read/write events, and executes pipeline callbacks for the Channels it manages.
3. **ChannelPipeline** turns bytes into application messages and forwards outbound operations down to the transport.
4. **Business executor (if needed)** receives genuinely blocking or CPU-intensive tasks, then safely hands results back to write on the Channel.

**Handing off a connection does not mean creating a dedicated thread for that connection.** One worker EventLoop can handle hundreds, thousands, or more Channels depending on workload and resource limits. A registered Channel typically stays bound to one EventLoop for its registration lifetime, making event handling for a single Channel conveniently sequential.

### The Exact Separation Point

~~~text
Port 9000
  |
  v
[NioServerSocketChannel]  --- Boss EventLoop --- accept() ---> SocketChannel A
                                                    |          SocketChannel B
                                                    |          SocketChannel C
                                                    v
                                           Worker EventLoopGroup
                                              |            |
                                         EventLoop 1   EventLoop 2
                                         Channel A     Channel B
                                         Channel C     ...
                                              |
                                         Child pipelines
~~~

This is a **division of responsibility across EventLoops**. The word "worker" in **worker EventLoopGroup** refers to I/O processing of accepted connections; it is **not by default a pool for JDBC, synchronous HTTP calls, or heavy CPU computation**. A long blocking task on a worker EventLoop can still slow down other connections bound to the same EventLoop.

## 4. Three Common Reactor Variants

| Variant | Organization | Benefit | Main limitation |
| --- | --- | --- | --- |
| **Single Reactor, single thread** | One EventLoop accepts, reads/writes, and runs handlers | Simple, minimal cross-thread handoff | Long tasks impact accept and all connections |
| **Single Reactor + business workers** | One Reactor does accept/I/O, offloads expensive work to another pool | I/O loop rarely runs blocking business tasks | I/O Reactor remains a single point; requires queue bounds and response ordering |
| **Multi-Reactor, multi-thread** | Boss Reactor accepts connections; worker Reactors handle read/write | Can spread many child Channels across multiple I/O loops | Needs Channel handoff, memory management, overload control, and thread coordination |

These are **architectural patterns**, not three separate Java APIs. In Netty, **ServerBootstrap.group(bossGroup, workerGroup)** typically represents the third variant. Thread counts and worker groups must be chosen based on goals, workload, and measurement; a larger thread group does not guarantee lower latency.

### Is Single Reactor Useless?

No. For a lightweight internal tool, small connection count, or very short handler callbacks, a single event loop can still be a good choice. The purpose of separating boss/worker is to **isolate accept cadence and distribute I/O load**, not a mandatory rule for every socket.

### How Do Business Workers Differ from I/O Workers?

An **I/O worker** still needs to process events steadily. If you call **Thread.sleep(2_000)** or run a synchronous database query on an I/O worker, all Channels sharing that EventLoop may wait nearly 2 extra seconds before being served. To run blocking tasks, dispatch them to a separate executor with **bounded threads, bounded queue, timeouts, and a rejection policy**. On a protocol requiring ordered responses, design a mechanism to restore order before writing.

## 5. Java NIO Supplies Raw Primitives; Netty Packages the Machinery

Java NIO uses **ServerSocketChannel**, **SocketChannel**, **Selector**, **SelectionKey**, and **ByteBuffer** for developers to build a Reactor. For a stable system, the application must also handle cross-thread Channel registration, Selector wakeup, key close/cancel, partial read/write, framing, write queues, socket errors, and resource cleanup.

Netty organizes those parts into higher-level APIs:

| Java NIO / Reactor concept | Typical equivalent in Netty |
| --- | --- |
| Listening ServerSocketChannel | **NioServerSocketChannel** |
| Accepted SocketChannel | **NioSocketChannel** |
| Selector and event loop | **NioEventLoop** inside **NioEventLoopGroup** |
| Registering Channel with Selector | Registering child Channel into worker **EventLoopGroup** |
| Dispatch by socket and event | **ChannelPipeline**, **ChannelHandlerContext**, handler callbacks |
| ByteBuffer for I/O | **ByteBuf** and decoders/encoders |
| Write queue and operation completion | **write/flush**, **ChannelFuture**, writable state |
| Connecting, closing socket, error reporting | **Channel** lifecycle and callbacks |

These correspondences help understand the processing flow, **but do not mean every Netty API is a one-to-one wrapper over a NIO API**. For example, Netty has native transports (epoll, kqueue depending on platform) and supports UDP, TLS, codecs, and pipelines where the application abstraction is not directly tied to a specific Selector.

### One Channel Typically Stays on One EventLoop

Once registered, a Channel is repeatedly served by the same EventLoop. Consequently, default callbacks for one Channel run sequentially within its assigned EventLoop context. This **does not automatically make all shared variables in the server thread-safe**: two different Channels may belong to two different EventLoops, and a business executor may run on other threads.

When code on a thread outside the EventLoop needs to interact with a Channel, use Netty's asynchronous APIs and scheduling mechanisms (for example, **channel.eventLoop().execute(...)** when logic must run on the right EventLoop), rather than mutating unsynchronized handler state directly.

## 6. Example: Netty TCP Server with Explicit Boss and Worker

The following example creates a server listening on **127.0.0.1:9000**. Clients send **UTF-8 lines terminated by newline**; the server replies with **OK** plus the line content. Each line is an application message thanks to **LineBasedFrameDecoder**. The example uses the **Netty 4.1.x** API and a compatible Java version; the Netty dependency must be added to the project (in small exercises you can use a consistent version of the **io.netty:netty-all** artifact).

**ReactorLineServer.java**

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class ReactorLineServer {
    static final int MAX_LINE_BYTES = 8_192;

    static final class ReplyHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            // Never perform blocking I/O or long CPU tasks on the EventLoop.
            ctx.writeAndFlush("OK " + line + "\n");
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();
        try {
            ServerBootstrap server = new ServerBootstrap();
            server
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ChannelPipeline p = ch.pipeline();
                        p.addLast("lineFrame",
                            new LineBasedFrameDecoder(MAX_LINE_BYTES));
                        p.addLast("decodeUtf8",
                            new StringDecoder(StandardCharsets.UTF_8));
                        p.addLast("encodeUtf8",
                            new StringEncoder(StandardCharsets.UTF_8));
                        p.addLast("reply", new ReplyHandler());
                    }
                });

            Channel listeningChannel = server
                .bind(new InetSocketAddress("127.0.0.1", 9000))
                .sync()
                .channel();
            System.out.println("Server listening at 127.0.0.1:9000");
            listeningChannel.closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully().sync();
            workerGroup.shutdownGracefully().sync();
        }
    }
}
~~~

### Following the Example Step by Step

**Step 1 — Initialize two EventLoopGroups.** **bossGroup** is configured with one thread for accepting. **workerGroup** uses Netty's default thread count based on configuration/runtime, handling I/O on child Channels. Do not create a new workerGroup every time a client connects.

**Step 2 — ServerBootstrap creates the listening Channel.** **NioServerSocketChannel** listens on port 9000 and is managed by the boss EventLoop. **option(SO_BACKLOG, 128)** relates to the listening socket's connection backlog; actual effective limits also depend on the OS and network configuration.

**Step 3 — Boss accepts and hands off.** When a connection arrives, Netty accepts the socket, creates/initializes the child **SocketChannel**, selects a worker EventLoop, and registers the child Channel with that EventLoop. **childOption(TCP_NODELAY, true)** applies to child sockets, not the ServerSocketChannel.

**Step 4 — Child pipeline processes bytes.** **LineBasedFrameDecoder** buffers bytes until a newline appears and extracts a message, respecting a length limit. **StringDecoder** turns the payload into a UTF-8 **String**; **ReplyHandler** handles only the decoded string. No manual **read()** loop is needed in the handler.

**Step 5 — Send response via outbound.** **ctx.writeAndFlush("OK ...\n")** passes the message through **StringEncoder** into a ByteBuf, then requests the transport to write. Outbound handlers are searched backward from the writing context toward the head of the pipeline; the placement of **StringEncoder** in the example ensures the response gets encoded.

**Step 6 — Shutdown.** **bind(...).sync()** and **closeFuture().sync()** on the **main thread** wait for startup and server closure. These are **not** blocking calls inside an EventLoop callback. **shutdownGracefully()** shuts down the EventLoop groups when the server stops.

The demo server above does not provide authentication, TLS, total client limits, idle timeouts, or overload protection. Binding to **127.0.0.1** supports local testing. For real deployments, configure those safeguards according to system requirements.

### Do Not Confuse the Listening Channel's Handler with the Child Channel's Handler

In **ServerBootstrap**:

- **handler(...)** (if used) installs handlers on the **parent/listening Channel**'s pipeline. It does not automatically apply to individual TCP clients' data.
- **childHandler(...)** initializes the pipeline for **each accepted SocketChannel**. This is where framing decoders, TLS handlers, codecs, and business handlers for client connections belong.
- **option(...)** applies to the listening Channel; **childOption(...)** applies to child Channels.

In the example, each child Channel receives a new **ReplyHandler**. Handlers holding per-connection state can be placed here. If you try to share a handler with mutable state across Channels, you must account for **@Sharable**, concurrency, and proper data synchronization.

## 7. Testing the Pipeline Independently of the Acceptor with EmbeddedChannel

A major benefit of separating responsibilities is testing **codec + handler** without starting a TCP server or creating real sockets. **EmbeddedChannel** runs the pipeline in memory, making it ideal for verifying byte streams split at arbitrary points that do not align with message boundaries.

The following JUnit 5 example sits in the same package as **ReactorLineServer** to access nested **ReplyHandler**:

**ReactorLineServerTest.java**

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

class ReactorLineServerTest {
    @Test
    void repliesToTwoLinesEvenWhenReadsSplitAndMerge() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(ReactorLineServer.MAX_LINE_BYTES),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new ReactorLineServer.ReplyHandler()
        );

        ByteBuf firstReply = null;
        ByteBuf secondReply = null;
        try {
            // Only part of a line so far, so no reply yet.
            channel.writeInbound(
                Unpooled.copiedBuffer("pi", StandardCharsets.UTF_8));
            assertNull(channel.readOutbound());

            // Completes first line and includes full second line in one read.
            channel.writeInbound(
                Unpooled.copiedBuffer("ng\nhello\n",
                    StandardCharsets.UTF_8));

            firstReply = channel.readOutbound();
            secondReply = channel.readOutbound();
            assertNotNull(firstReply);
            assertNotNull(secondReply);
            assertEquals("OK ping\n",
                firstReply.toString(StandardCharsets.UTF_8));
            assertEquals("OK hello\n",
                secondReply.toString(StandardCharsets.UTF_8));
            assertNull(channel.readOutbound());
        } finally {
            if (firstReply != null) {
                firstReply.release();
            }
            if (secondReply != null) {
                secondReply.release();
            }
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test verifies **framing and pipeline processing**: a line split across two reads is still reassembled accurately, and two lines arriving in one read still produce two replies. The test does not prove acceptor/worker performance, OS socket behavior, TLS handshake, or behavior under load; those properties require integration testing and real measurements.

## 8. Separating Blocking Business Logic from I/O Workers

Suppose **ReplyHandler** must run a synchronous JDBC query taking 400 ms before returning a result. If invoked directly in **channelRead0**, a worker EventLoop cannot promptly handle other events assigned to it during those 400 ms. Boss can still accept new connections, yet that worker's Channels stall; as a result, p95/p99 latency spikes, timeouts fire, or read/write buffers accumulate.

**Separating boss from worker does not fix this.** You must also separate **I/O workers** from blocking work. Recommended flow:

~~~mermaid
flowchart LR
    I["Worker EventLoop receives message"] --> V["Fast validation / payload cap"]
    V --> Q{"Bounded business queue has space?"}
    Q -->|No| R["Reject / throttle / close per policy"]
    Q -->|Yes| B["Business executor runs blocking work"]
    B --> C["Return result to Channel EventLoop"]
    C --> O["Encode + writeAndFlush"]
~~~

The snippet below shows the core of a handler **after receiving a String**. **businessPool** is a **ThreadPoolExecutor with a bounded queue**, created and managed outside the handler. **queryBlocking** is a separate business method:

~~~java
// Logic example inside channelRead0(ctx, request):
try {
    businessPool.execute(() -> {
        String response;
        try {
            response = queryBlocking(request);
        } catch (Exception ex) {
            response = "ERROR";
        }

        final String result = response;
        ctx.executor().execute(() -> {
            if (ctx.channel().isActive()) {
                ctx.writeAndFlush(result + "\n");
            }
        });
    });
} catch (java.util.concurrent.RejectedExecutionException full) {
    // Pool/queue full: send brief response or close per protocol policy.
    ctx.writeAndFlush("BUSY\n");
}
~~~

This is an **illustrative handoff snippet**, not a standalone runnable Java class. Production implementations also need timeouts, task cancellation, queue monitoring, failure-handling strategies, executor shutdown, per-Channel in-flight limits, and mechanisms to prevent unbounded response queues.

Consequences to design explicitly:

1. **Do not block the I/O EventLoop:** slow work runs on `businessPool` instead of the event-loop thread.
2. **Bound resources:** the executor has bounded threads and queue, rejecting under overload; an unbounded queue merely shifts the problem from the EventLoop to memory.
3. **Response ordering:** two tasks on the same Channel can finish out of arrival order. If the protocol requires order, use request IDs, per-Channel queues, or an order coordinator.
4. **Data ownership:** the example passes an immutable **String**, which is easy to keep safe. Passing a **ByteBuf** across asynchronous threads/tasks requires explicit **retain/release** management, especially when an inbound handler auto-releases data.
5. **Connection lifecycle:** the Channel may close before the result returns; check **isActive()**, timeouts, and cancellation policies to avoid pointless writes.

Netty's **DefaultEventExecutorGroup** also lets you register a handler to run on a dedicated executor via **pipeline.addLast(group, handler)**. This is an option in some scenarios, though you must still account for queue length, blocking, ordering, and shutdown. Never use **workerGroup.execute(...)** for blocking work thinking it is offloaded from I/O: `workerGroup` is the very group of EventLoops that must stay responsive to sockets.

## 9. Thread-Safety, Ordering, and Channel Lifecycle

### 9.1. One EventLoop Handles Many Channels, Without Locking the Whole App

Under default configuration, callbacks for a single Channel run sequentially on that Channel's EventLoop. However, a **singleton service** sharing mutable state across multiple handlers can still be accessed by multiple EventLoops. Choose thread-safe data structures, proper synchronization, or funnel mutations to a dedicated executor.

Similarly, if you attach a separate **EventExecutorGroup** to a handler, its callbacks may not run on the I/O EventLoop. Always verify **which executor owns the work** before assuming ordering or thread-safety.

### 9.2. Accepting a New Connection Does Not Mean Processing Is Complete

Distinguish the stages:

~~~text
Connection arrives
    |
    v
Socket is accepted
    |
    v
Child Channel is registered and activated
    |
    v
One or more byte chunks received (channelRead)
    |
    v
Framing / decode into message
    |
    v
Handler finishes work and queues write data
    |
    v
Transport writes bytes as socket allows
~~~

These are **distinct stages**. **writeAndFlush**'s **ChannelFuture** reflects the write operation's outcome in Netty semantics; it **does not prove** the peer received the data or finished business processing on the other side. If business logic needs confirmation, the application protocol must define an acknowledgment.

### 9.3. Avoiding CPU Spin Loops While Waiting to Write

In plain Java NIO, keeping **OP_WRITE** enabled with no pending data causes the selector to continuously report the socket writable, causing a *busy spin*. Enable write interest only when pending writes actually exist and clear it once all are written.

Netty manages outbound queues and flushing, yet the application must still watch **Channel.isWritable()**, **WriteBufferWaterMark**, and any data it buffers itself. **Writability** is a sender-side throttling signal, **not** a guarantee that the client is consuming fast enough or has processed responses.

### 9.4. Handoff Between Boss and Worker Must Use the Right Thread

In plain Java NIO, when one thread registers a Channel with a Selector driven by another thread, you must coordinate registration and **wakeup()** the selector when needed, along with thread-safety rules. Netty handles most registration/handoff mechanics. Normal applications should not invoke the underlying **Selector** directly beneath Netty or move a Channel from one EventLoop to another by mutating internal NIO objects.

## 10. Backpressure, Framing, TLS, and Operational Observability

The Reactor pattern supports many connections via readiness, yet **does not automatically make a system handle infinite load**. When clients read slowly, outbound buffers grow; when business logic is slow, inbound task queues grow; when many clients connect simultaneously, socket and CPU resources are finite.

| Area | Signals to observe | How to control |
| --- | --- | --- |
| **Accept** | New connections/sec, failed connects, open child Channels | Connection limit, timeouts, reasoned socket backlog |
| **Worker EventLoop** | Callback latency, CPU load, Channels/loop | Short handlers, load distribution, avoid blocking work |
| **Inbound decoder** | Frame size, malformed frames, data arriving faster than processed | Frame limits, validation, read throttling if needed |
| **Business executor** | Queue length, wait time, rejections, timeouts | Bounded queue, deadlines, load shedding |
| **Outbound** | Pending bytes, writability, slow clients | WriteBufferWaterMark, throttle data generation, backpressure policy |
| **ByteBuf** | Memory usage, leak detector, refCnt errors | Obey **retain/release** ownership, buffer limits |
| **TLS** | Handshake latency/failures, certificates, cipher config | **SslHandler**, timeouts, proper authentication |

With **TCP**, one read may contain half a message or multiple messages. **LineBasedFrameDecoder** in the example is just one option; binary protocols typically use **LengthFieldBasedFrameDecoder** or custom formats with size bounds. With **UDP**, each received datagram has its own boundary and Netty typically delivers it as a **DatagramPacket**; UDP has no TCP **accept** step and does not create a child Channel per datagram.

In a TLS server, **SslHandler** is typically placed near the start of the pipeline to decrypt TLS before codecs/business handlers parse payloads. TLS does not eliminate the need to keep callbacks fast, bound frames, and manage backpressure.

**Important:** If the app pauses reading via **AUTO_READ=false** to relieve pressure, there must be a mechanism to resume reading when capacity recovers. Without a recovery plan, the Channel can stay stalled indefinitely. Every queue and limit must come with metrics, alerts, and overload testing.

## 11. Common Misconceptions

**“One TCP client corresponds to one worker thread.”** False. One worker EventLoop typically manages **many** SocketChannels; EventLoop thread count and connection count are two different quantities.

**“The Boss EventLoop processes client requests.”** In a typical Netty boss/worker layout, boss manages the **listening Channel** and accepts child Channels. Child Channel I/O goes through the **worker EventLoop** and **child pipeline**.

**“Splitting boss/worker is enough to freely run synchronous JDBC.”** False. Synchronous JDBC inside a child handler blocks the **I/O worker**, slowing down other Channels sharing that EventLoop.

**“OP_READ means a full request has been received.”** False. With TCP, readiness only indicates **readability**; framing must handle the byte stream independently of read events.

**“Having a ChannelFuture means every operation is automatically confirmed at the receiver.”** False. A future reports operation status within Netty/transport, not business execution on the peer.

**“A handler doesn't need to be thread-safe because Netty has EventLoops.”** False when a handler or service is shared across **multiple Channels/EventLoops** or uses a separate executor.

**“With Netty, a ByteBuf can be freely used after a callback.”** False. Many handlers auto-release inbound ByteBufs; data handed off for asynchronous processing needs an explicit reference-counting policy.

**“Increasing EventLoop threads always increases throughput.”** False. Too many threads can increase scheduling cost, cache contention, and resource overhead; choose based on workload and controlled benchmarks.

## 12. Exercises and Self-Assessment Questions

### Exercise A — Tracing Accept/Handoff Flow

Given a server with one **boss EventLoop**, four **worker EventLoops**, and 10,000 connected TCP clients. Trace the path of client #10,001 through the listening Channel, accept, child Channel registration, and pipeline. Explain why this problem **does not require 10,001 I/O threads** and why you cannot state exactly how many clients each worker holds without load-balancing details.

### Exercise B — Spotting Blocking Points

A handler calls a synchronous HTTP API taking 1.5 seconds and then writes the result. Explain the impact on the worker EventLoop and remaining Channels. Propose offloading to a bounded executor, describe timeouts and full-queue handling, and explain what happens if two requests from the same client finish out of order.

### Exercise C — Framing and Backpressure

Replace **LineBasedFrameDecoder** with **4-byte length + payload** framing. Design message limits; try sending a frame split across three TCP writes; describe how to watch **isWritable()** when a client stops reading. Indicate where decoding, business logic, and response writing occur in the pipeline.

### Exercise D — Testing

Extend the **EmbeddedChannel** test to send partial bytes and multiple concatenated lines in one ByteBuf; verify the decoder emits no message before a newline arrives. Trigger an oversized line and observe an appropriate exception/close policy. Then run integration tests with real sockets to verify accept and workers.

### Self-Check Questions

1. **Selector** reports readiness; how does that differ from a completed I/O operation in the Proactor model?
2. Why does Netty use **childHandler** to attach TCP client codecs, rather than only the listening Channel's **handler**?
3. Does an **EventLoopGroup** with 8 threads and 8,000 Channels mean each Channel gets its own thread?
4. Why should **workerGroup.execute(...)** not be used for blocking database tasks?
5. Why is a successful **writeAndFlush** not sufficient to conclude the peer processed the message?
6. Can two offloaded tasks on the same Channel return results out of order, and how is ordering handled when the protocol requires it?
7. How do **ByteBuf**, **WriteBufferWaterMark**, and **AUTO_READ** relate to keeping memory stable?

**Completion criteria:** You properly distinguish **listening Channel** from **accepted child Channel**, explain readiness-based Reactor dispatch and its variants, implement **ServerBootstrap.group(bossGroup, workerGroup)** with a child pipeline, and know how to protect the **EventLoop** from blocking, unbounded queues, and broken buffer lifecycles.

### Further Reading

- **Java SE NIO**: **Selector**, **SelectionKey**, **ServerSocketChannel**, **SocketChannel**.
- **Netty 4.1 API**: **ServerBootstrap**, **EventLoopGroup**, **NioServerSocketChannel**, **ChannelPipeline**, and **EmbeddedChannel**.
- **Netty 4.1 API**: **ChannelFuture**, **ByteBuf**, **WriteBufferWaterMark**, **LineBasedFrameDecoder**, and **SslHandler**.

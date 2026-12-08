# Distinguishing ServerChannel from Accepted Connection Channel

## 1. One TCP Port, Multiple Connections: How Many Channels Are There?

Suppose a Netty application opens a TCP server at **127.0.0.1:9000**. Three clients connect successfully from three different source ports. The server has **one listening Channel** along with **three accepted connection Channels**:

~~~text
Client A :50101 --------------------+
                                    |
Client B :50102 --------------------+----> TCP server :9000
                                    |          |
Client C :50103 --------------------+          |
                                               v
                                [ServerChannel: listening socket]
                                     /       |       \
                                    v        v        v
                              [Child A] [Child B] [Child C]
                                socket    socket    socket
                                data A    data B    data C
~~~

**ServerChannel** represents the **connection-acceptance endpoint**. After a TCP connection is **accepted**, Netty creates a **dedicated Channel for the accepted connection** (often called an *accepted Channel* or *child Channel*) to read/write data with that client.

These are two distinct roles, even though both implement the **io.netty.channel.Channel** interface:

- ServerChannel receives **new connection acceptance events** (*accept*), bound to the **listening address/port**.
- A child Channel receives the **TCP bytes of a specific connection**, with its own local and remote addresses, pipeline, and lifecycle.

Therefore, "the server only has one port 9000" **does not mean the server only has one Channel**. Each accepted TCP client has its own socket/Channel even though multiple child Channels share **local port 9000**.

This lesson belongs to the **Channel and Lifecycle** chapter in the **RUNTIME_NETWORK_ENGINE_NETTY** module. The goal of the module is to build asynchronous clients/servers, master **EventLoop, Channel, ChannelPipeline, codecs, TCP/UDP**, and properly handle **ByteBuf, reference counting, backpressure, TLS, and EmbeddedChannel** without blocking the EventLoop.

### Learning Objectives

After this lesson, you can:

1. Accurately identify **ServerChannel, accepted child Channel, and client-side Channel** in a TCP session.
2. Explain the flow **bind -> accept -> register child onto worker EventLoop -> receive data -> close**.
3. Distinguish **handler / childHandler**, **option / childOption**, and **parent pipeline / child pipeline** of **ServerBootstrap**.
4. Interpret **channelRegistered, channelActive, channelRead, channelInactive, channelUnregistered** events for each Channel type.
5. Write a Netty TCP server with lifecycle logging, unit-test child pipeline logic, and verify accept with an integration test.
6. Handle connection closing, timeouts, TLS, backpressure, and ByteBuf ownership according to the corresponding Channel.

## 2. Channel Classification in Netty

### 2.1. What Is a ServerChannel?

In Netty, **io.netty.channel.ServerChannel** is a marker interface for a Channel whose role is **listening for/accepting connections**. Common examples:

- **NioServerSocketChannel**: TCP listening Channel using Java NIO.
- **EpollServerSocketChannel**: TCP listening Channel using native epoll on Linux when supported by the runtime.
- **KQueueServerSocketChannel**: TCP listening Channel using native kqueue on supported platforms.
- **LocalServerChannel**: listening Channel for in-JVM local transport.

Not every Channel on the server side is a **ServerChannel**. Once a TCP socket is accepted, Netty uses the **SocketChannel** corresponding to that connection; it **does not become a ServerChannel** merely because it lives inside the server process.

### 2.2. What Is an Accepted Child Channel?

After accept, each TCP connection has its own Channel, for example:

- **NioSocketChannel** when using **NioServerSocketChannel**.
- **EpollSocketChannel** when using **EpollServerSocketChannel**.
- **KQueueSocketChannel** when using **KQueueServerSocketChannel**.

An accepted Channel has important properties:

- **localAddress()**: the server-side address/port on the connection, typically **127.0.0.1:9000** in the example.
- **remoteAddress()**: the client-side address/port, for example **127.0.0.1:50101**.
- **pipeline()**: the handler chain dedicated to **that specific Channel**, where payloads are read/written, decoded, validated, and protocol logic is executed.
- **eventLoop()**: the EventLoop to which the Channel has been registered to handle I/O events.
- **closeFuture()**: the future completed when **that specific Channel** closes.
- **parent()**: for a Channel accepted by a Netty ServerChannel, normally points to the **parent ServerChannel**.

A SocketChannel proactively created by a **client** via **Bootstrap.connect(...)** is also a TCP connection Channel, but has no parent ServerChannel inside the client process; **parent()** is usually **null**.

### 2.3. Direct Comparison

| Property | Parent ServerChannel | Accepted Child Channel | Client Channel |
| --- | --- | --- | --- |
| NIO example | **NioServerSocketChannel** | **NioSocketChannel** | **NioSocketChannel** |
| Created via | **ServerBootstrap.bind(...)** | Created by Netty on **accept** | **Bootstrap.connect(...)** |
| Responsibility | Listen on port, accept new sockets | Read/write data for one TCP connection | Read/write data on client side |
| Implements ServerChannel? | **Yes** | **No** | **No** |
| Local address | Bound address/port | Server-side address/port of the connection | Client's local address/port |
| Remote address | Typically **null** for listening Channel | Client address/port | Server address/port |
| parent() | Typically **null** | The ServerChannel that accepted it | Typically **null** |
| Pipeline | Lifecycle/accept events | Framing, codec, TLS, business handler | Client codec, TLS, response handling |
| Typical EventLoop | **Boss** | **Worker** | Client-side EventLoopGroup |
| Closing the Channel | Stops listening/accepting new connections | Closes one TCP connection | Closes the connection on the client |

**Transport characteristics can alter details of addresses, active state, and how Channels are created**. This table describes the common Netty NIO TCP case, not a claim that every Channel of every transport has identical states to a TCP socket.

## 3. From Bind to Accept and Handoff to Worker

Components in a Netty TCP server are typically wired as follows:

~~~mermaid
flowchart TD
    B["ServerBootstrap.bind(9000)"] --> P["Parent NioServerSocketChannel"]
    P --> Boss["Boss EventLoop: monitors accept readiness"]
    Client["TCP client connect()"] --> Boss
    Boss --> A["Accept: creates child NioSocketChannel"]
    A --> I["childHandler / ChannelInitializer"]
    I --> W["Registers child into worker EventLoop"]
    W --> CP["Child ChannelPipeline"]
    CP --> Dec["Frame decoder / String decoder"]
    Dec --> H["Business handler"]
    H --> Enc["Outbound encoder / writeAndFlush"]
~~~

With **ServerBootstrap.group(bossGroup, workerGroup)** configuration, the process conceptually unfolds as follows:

1. **Create parent Channel:** ServerBootstrap creates a **NioServerSocketChannel** with the listening socket configuration.
2. **Register and bind:** the parent is registered onto an EventLoop of **bossGroup**, then binds the address/port. The **ChannelFuture** of **bind(...)** reports the result of the bind operation.
3. **Receive accept event:** the boss EventLoop watches the listening Channel. When a connection arrives, the transport accepts the socket and Netty creates a child **NioSocketChannel**.
4. **Prepare child:** **childOption**, **childAttr**, and **childHandler** settings are applied by the ServerBootstrap mechanism.
5. **Register child:** the child is placed onto an EventLoop of **workerGroup**; from then on, I/O on the child is handled by the worker EventLoop.
6. **Process data:** the child pipeline receives inbound and outbound events. Each connection has its own state, lifetime, and I/O operations.
7. **Close:** a child can close independently of the parent; the parent can close to stop accepting new connections.

**One worker EventLoop can manage many child Channels.** There is no need to spawn a new thread per client. At the same time, sharing an EventLoop across many children means a long-blocking callback can slow down other connections on the same loop.

### What Does ServerChannel Receive in the channelRead Event?

An often-overlooked point: in the standard TCP ServerBootstrap implementation, **the parent pipeline can receive a newly accepted child Channel object through the channelRead event**. ServerBootstrap's internal handler takes that child, configures it, and registers it with the worker group.

It is **not a ByteBuf payload** sent by the client. TCP bytes will appear in the **child pipeline** after the child is registered and begins reading. If you add your own parent inbound handler to observe accept events, be sure to **forward the event** using **ctx.fireChannelRead(msg)** or equivalent. Swallowing the event without forwarding can prevent Netty from processing the accepted Channel.

## 4. Two Pipelines, Two Kinds of Events

~~~text
  PARENT (listening TCP Channel)
  +---------------------------------------------------------+
  | NioServerSocketChannel.pipeline()                       |
  | Parent logging -> Internal acceptor                     |
  |       |               |                                 |
  |       |               +--> hands off child to worker    |
  |       +--> registered, active, accepted child event     |
  +---------------------------------------------------------+
                                  |
                         accept succeeds
                                  |
                +-----------------+------------------+
                |                                    |
                v                                    v
  CHILD A (TCP connection A)             CHILD B (TCP connection B)
  +-----------------------------+        +-----------------------------+
  | frame -> decoder -> handler |        | frame -> decoder -> handler |
  | child I/O, timeout, TLS     |        | child I/O, timeout, TLS     |
  +-----------------------------+        +-----------------------------+
~~~

### Parent Pipeline

The **parent pipeline** is attached to the listening Channel. It is useful when you need to observe the listening socket's lifecycle, accept errors, or add specialized parent-level handlers. In ordinary Netty TCP applications, you rarely write **payload-processing business handlers** here.

### Child Pipeline

The **child pipeline** is attached to a specific TCP connection. This is the common place to put:

- **SslHandler** if the connection uses TLS.
- **LengthFieldBasedFrameDecoder** or **LineBasedFrameDecoder** for TCP framing.
- **StringDecoder**, protobuf decoders, or custom protocol codecs.
- Authentication/authorization handlers and business handlers.
- **IdleStateHandler**, write timeouts, and read/write throttlers when needed.

A **ChannelInitializer<SocketChannel>** is used in **childHandler(...)** to initialize the pipeline each time a child is accepted. Stateful handlers should be instantiated **fresh per child** if not designed to be safely shared.

### Which Direction Does Netty Invoke Handlers?

For inbound events, data from the socket is passed forward through decoders to the business handler. For outbound operations, **ctx.writeAndFlush(...)** travels from the current context backward toward the head of the pipeline to reach outbound encoders. **channel.writeAndFlush(...)** starts from the tail of the pipeline.

Therefore, in the list:

~~~text
LineBasedFrameDecoder -> StringDecoder -> StringEncoder -> ReplyHandler
~~~

**ReplyHandler** receives the decoded String; a **ctx.writeAndFlush(String)** call passes through **StringEncoder** before reaching the transport. Placing StringEncoder in a position not on the outbound path can prevent outbound Strings from being converted into ByteBufs.

## 5. ServerBootstrap: handler, childHandler, option, childOption

Two pairs of APIs with similar names serve completely different purposes:

| API | Applies to | Example and meaning |
| --- | --- | --- |
| **.handler(parentHandler)** | Parent ServerChannel | Log listening socket lifecycle, observe accept |
| **.childHandler(initializer)** | Accepted child Channel | Initialize TLS, framing, codecs, business handlers per connection |
| **.option(ChannelOption.SO_BACKLOG, n)** | Listening socket | Hint for pending connection queue size at the OS level |
| **.childOption(ChannelOption.TCP_NODELAY, true)** | Accepted TCP sockets | Tune Nagle's algorithm for outbound data on each TCP connection |
| **.childOption(ChannelOption.SO_KEEPALIVE, true)** | Accepted TCP sockets | Enable OS-level TCP keepalive per connection |
| **.childOption(ChannelOption.AUTO_READ, false)** | Accepted child Channel | Application must explicitly schedule subsequent reads; requires a clear policy |
| **.childAttr(key, value)** | Accepted child Channel | Attach initial attributes to children if needed |

**SO_BACKLOG** is not the maximum number of concurrent connections Netty can maintain: it relates to the accept queue during connection establishment and also depends on the OS. **TCP_NODELAY** does not apply to the listening Channel. Tuning socket options must be based on protocol, load, and testing; there is no single universal set of optimal values.

In **ServerBootstrap**, configuring **childHandler** does not automatically attach child codecs to the parent; likewise, a parent handler does not automatically receive application data from all children. Confusing these two paths often leads to the symptom "server binds successfully, but no handler processes requests."

## 6. Parent and Child Channel Lifecycles

### 6.1. Observable States

Methods of **Channel**:

| Method | Meaning | TCP server example |
| --- | --- | --- |
| **isOpen()** | Channel resource has not been closed | Listening socket or connection is still open |
| **isRegistered()** | Channel has been registered with an EventLoop | Parent on boss; child on worker |
| **isActive()** | Channel is in the active state as defined by the transport | TCP parent typically active after bind; TCP child active when connection is ready |
| **localAddress()** | Current local endpoint if present | Both parent and child usually have the server port |
| **remoteAddress()** | Remote endpoint if present | Listening parent is usually null; child is the client |
| **closeFuture()** | Future completed when **this Channel** closes | Used to track the lifecycle of the right parent/child |

**isOpen**, **isRegistered**, and **isActive** measure **three different conditions**. For example, a Channel can be created but not yet registered; a closed Channel becomes inactive. Do not treat a single **isActive()** check as a guarantee that every message will be sent successfully: the connection can close immediately after the check.

### 6.2. Pipeline Events

A **typical** sequence when starting a TCP parent:

~~~text
Create parent
   |
channelRegistered  (registered onto boss EventLoop)
   |
bind succeeds
   |
channelActive      (parent is listening)
   |
channelRead(child) (each accepted child, handled by parent acceptor)
   |
...
   |
channelInactive    (parent stops being active)
   |
channelUnregistered
   |
closeFuture completes
~~~

For an accepted TCP child:

~~~text
Socket accepted
   |
Child ChannelInitializer configures pipeline
   |
channelRegistered  (child attached to worker EventLoop)
   |
channelActive      (connection active)
   |
channelRead        (ByteBuf or decoded message)
   |
channelReadComplete (end of a Netty read cycle)
   |
... multiple independent reads/writes ...
   |
channelInactive
   |
channelUnregistered
   |
closeFuture completes
~~~

These diagrams show **typical flows**, not a guarantee that every Channel always fires all callbacks. If connect/bind fails, the Channel closes before becoming active, gets deregistered, or uses a different transport, the set of events can differ. In particular, **channelReadComplete does not mean a TCP request is complete or the peer has finished sending a message**; the decoder is responsible for determining application boundaries.

### 6.3. Parent and Child Have Independent Lifecycles

Closing **child** A does not stop the parent from listening; children B and C continue serving normally. Conversely, **closing the parent ServerChannel** prevents accepting new connections, yet already-connected TCP children **do not necessarily close immediately just because the parent closed**.

Therefore, for a controlled service shutdown, **two resource groups** must be considered:

1. **Parent**: stop accepting new connections.
2. **Children**: finish or reject new work, wait for in-flight work within a deadline, then close remaining Channels according to policy.
3. **EventLoopGroups and business executors**: shut down after appropriately handling Channel lifecycles.

If you want to close children in bulk, Netty provides **ChannelGroup** to track and operate on a set of Channels. The group does not automatically guarantee business completion or peer ACKs; the application still needs protocol-level handling and a drain deadline.

### 6.4. TCP Half-Close and Abnormal Errors

TCP can **close one transmission direction** (*half-close*), for instance when a peer sends FIN on its write side while the other direction remains open depending on socket configuration. Netty can handle half-closure states per transport/config and emit **ChannelInputShutdownEvent** if configured to allow it. In the usual case where half-closure is not enabled, EOF can lead to closing the Channel.

Do not assume **channelInactive** always means the server has finished processing all business requests or that outbound data has been received by the peer. If confirmation is needed, design an **application-level ACK**; if error causes are needed, monitor **exceptionCaught**, write futures, and connection metrics.

## 7. Complete Example: Observing Parent and Child on a TCP Server

The example uses the **Netty 4.1.x** API, a compatible Java version, and appropriate Netty dependencies for the project (in a small lab, **io.netty:netty-all** of the same version can be used). The server binds **127.0.0.1:9000**, using one boss EventLoop and the default worker group.

- **ParentEvents** observes parent active/inactive and accepted children passing through the parent pipeline.
- **ChannelInitializer** initializes each accepted SocketChannel.
- **ChildReplyHandler** tracks child lifecycle events and sends application responses.
- **ChannelGroup** records children so they can be closed on shutdown.

**ChannelRolesServer.java**

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class ChannelRolesServer {
    static final int MAX_LINE_BYTES = 4096;

    static final class ParentEvents extends ChannelInboundHandlerAdapter {
        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            System.out.println("PARENT active: " +
                ctx.channel().localAddress());
            ctx.fireChannelActive();
        }

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            // Parent typically receives a child Channel object, not a TCP ByteBuf.
            if (msg instanceof Channel) {
                Channel child = (Channel) msg;
                System.out.println("PARENT accepted: child=" +
                    child.id().asShortText() + ", peer=" +
                    child.remoteAddress());
            }
            // MUST forward so ServerBootstrapAcceptor handles the child.
            ctx.fireChannelRead(msg);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            System.out.println("PARENT inactive");
            ctx.fireChannelInactive();
        }
    }

    static final class ChildReplyHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        public void channelRegistered(ChannelHandlerContext ctx) {
            System.out.println("CHILD registered: " +
                ctx.channel().id().asShortText());
            ctx.fireChannelRegistered();
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            Channel child = ctx.channel();
            System.out.println("CHILD active: local=" +
                child.localAddress() + ", remote=" +
                child.remoteAddress() + ", parent=" +
                (child.parent() == null ? "null" :
                    child.parent().id().asShortText()));
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String msg) {
            // Only processes messages of this child TCP connection.
            // Do not call JDBC, sleep, or sync() on the EventLoop.
            ctx.writeAndFlush("ACK:" + msg + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            System.out.println("CHILD inactive: " +
                ctx.channel().id().asShortText());
            ctx.fireChannelInactive();
        }

        @Override
        public void channelUnregistered(ChannelHandlerContext ctx) {
            System.out.println("CHILD unregistered: " +
                ctx.channel().id().asShortText());
            ctx.fireChannelUnregistered();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        ChannelGroup children = new DefaultChannelGroup(
            GlobalEventExecutor.INSTANCE);

        try {
            ServerBootstrap bootstrap = new ServerBootstrap();
            bootstrap
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .handler(new ParentEvents()) // Parent pipeline.
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        children.add(child); // Automatically removed when Channel closes.
                        child.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(MAX_LINE_BYTES))
                            .addLast("stringDecoder",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("stringEncoder",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("childLogic", new ChildReplyHandler());
                    }
                });

            Channel parent = bootstrap.bind(
                new InetSocketAddress("127.0.0.1", 9000))
                .sync() // Main thread, not an EventLoop callback.
                .channel();

            System.out.println("PARENT id=" + parent.id().asShortText() +
                ", address=" + parent.localAddress());
            parent.closeFuture().sync();
        } finally {
            // Demo: close remaining children when service stops.
            // Production needs work draining, timeouts, and a shutdown policy.
            children.close().awaitUninterruptibly();
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### How to Test Using a Java TCP Client

The demonstration client below uses **java.net.Socket**, so it does not depend on whether the client knows about Netty. Run the server from Section 7, then run **ChannelRolesClient** in another process:

~~~java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class ChannelRolesClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            socket.setSoTimeout(3000);
            BufferedWriter out = new BufferedWriter(
                new OutputStreamWriter(
                    socket.getOutputStream(), StandardCharsets.UTF_8));
            BufferedReader in = new BufferedReader(
                new InputStreamReader(
                    socket.getInputStream(), StandardCharsets.UTF_8));

            out.write("PING\n");
            out.flush();
            System.out.println(in.readLine()); // ACK:PING

            out.write("HELLO\n");
            out.flush();
            System.out.println(in.readLine()); // ACK:HELLO
        }
    }
}
~~~

Observe the server logs when running one client:

~~~text
PARENT active: /127.0.0.1:9000
PARENT id=..., address=/127.0.0.1:9000
PARENT accepted: child=..., peer=/127.0.0.1:<client-port>
CHILD registered: ...
CHILD active: local=/127.0.0.1:9000, remote=/127.0.0.1:<client-port>, parent=...
CHILD inactive: ...
CHILD unregistered: ...
~~~

**Log ordering across multiple threads does not guarantee a strict order of System.out lines.** Parent events run on the boss EventLoop, child events run on a worker EventLoop, and the main thread also logs; logs may interleave. What to verify is that **the parent remains listening**, while **each client has its own child id, remoteAddress, pipeline, and close**.

### Code Analysis

1. **ParentEvents** receives events related to the listening Channel and can see the accepted Channel object in **channelRead**; it always forwards the event so the internal acceptor handler works.
2. **ChildReplyHandler** is created fresh for each child. The **ctx.writeAndFlush** call uses the outbound path of **the child Channel itself**, not the parent.
3. **LineBasedFrameDecoder** handles the TCP stream: a single read does not necessarily correspond to one line; the decoder only emits a message upon seeing a newline without exceeding the limit.
4. **StringDecoder/Encoder** transform bytes and Strings in the child pipeline; the parent does not need these codecs.
5. **ChannelGroup** manages the set of children, automatically removing a Channel once closed. It does not replace waiting for business completion during graceful shutdown.
6. **parent.closeFuture().sync()** waits for the **listening Channel** to close, not for "all children to close." In the example, child resources are closed in `finally`. Production systems need a bounded drain procedure before forced closing.

## 8. Testing: EmbeddedChannel for Child, Real Sockets for Accept

### 8.1. EmbeddedChannel Properly Tests Child Pipeline Logic

**EmbeddedChannel** runs handlers in memory to test decoders, encoders, and business logic. It **does not perform TCP accept**, does not create a real **NioServerSocketChannel**, and does not prove parent/child relationships over a real socket.

The JUnit 5 example below tests **ChildReplyHandler** (place the test in the same package as the server class to access the nested handler):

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

class ChannelRolesChildTest {
    @Test
    void oneConnectionDecodesAndRepliesToTwoLines() {
        EmbeddedChannel child = new EmbeddedChannel(
            new LineBasedFrameDecoder(ChannelRolesServer.MAX_LINE_BYTES),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new ChannelRolesServer.ChildReplyHandler());

        ByteBuf reply1 = null;
        ByteBuf reply2 = null;
        try {
            child.writeInbound(Unpooled.copiedBuffer(
                "PI", StandardCharsets.UTF_8));
            assertNull(child.readOutbound()); // Incomplete frame.

            child.writeInbound(Unpooled.copiedBuffer(
                "NG\nHELLO\n", StandardCharsets.UTF_8));
            reply1 = child.readOutbound();
            reply2 = child.readOutbound();

            assertNotNull(reply1);
            assertNotNull(reply2);
            assertEquals("ACK:PING\n",
                reply1.toString(StandardCharsets.UTF_8));
            assertEquals("ACK:HELLO\n",
                reply2.toString(StandardCharsets.UTF_8));
            assertNull(child.readOutbound());
        } finally {
            if (reply1 != null) reply1.release();
            if (reply2 != null) reply2.release();
            child.finishAndReleaseAll();
        }
    }
}
~~~

The test verifies **child pipeline logic** and **releasing outbound ByteBufs owned by the test**. It cannot confirm that the parent is registered onto boss, that a child is accepted, or that remote addresses are set properly.

### 8.2. Integration Test with Real TCP Sockets

To demonstrate parent/child separation, the test must open a real listening socket, let a client connect, and inspect **ServerChannel** and **accepted SocketChannel**. The following test uses dynamic port **0** so the OS picks a free port, independent of whether port 9000 is occupied by another process:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.ServerChannel;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import org.junit.jupiter.api.Test;

import java.net.InetSocketAddress;
import java.net.Socket;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

class ChannelRolesIntegrationTest {
    @Test
    void acceptedChildIsNotTheListeningServerChannel() throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(1);
        AtomicReference<Channel> acceptedChild = new AtomicReference<>();
        AtomicInteger parentAcceptEvents = new AtomicInteger();
        CountDownLatch childActive = new CountDownLatch(1);
        Channel parent = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .handler(new ChannelInboundHandlerAdapter() {
                    @Override
                    public void channelRead(ChannelHandlerContext ctx,
                                            Object msg) {
                        if (msg instanceof SocketChannel) {
                            parentAcceptEvents.incrementAndGet();
                        }
                        // Do not block Netty's accept processing.
                        ctx.fireChannelRead(msg);
                    }
                })
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        child.pipeline().addLast(
                            new ChannelInboundHandlerAdapter() {
                                @Override
                                public void channelActive(
                                        ChannelHandlerContext ctx) {
                                    acceptedChild.set(ctx.channel());
                                    childActive.countDown();
                                    ctx.fireChannelActive();
                                }
                            });
                    }
                });

            parent = server.bind(
                new InetSocketAddress("127.0.0.1", 0))
                .sync()
                .channel();

            assertTrue(parent instanceof ServerChannel);
            assertTrue(parent.isActive());
            assertNull(parent.remoteAddress()); // Listening socket.
            int port = ((InetSocketAddress) parent.localAddress()).getPort();

            try (Socket client = new Socket("127.0.0.1", port)) {
                assertTrue(childActive.await(5, TimeUnit.SECONDS));
                Channel child = acceptedChild.get();
                assertNotNull(child);
                assertNotSame(parent, child);
                assertFalse(child instanceof ServerChannel);
                assertSame(parent, child.parent());
                assertTrue(child.isActive());
                assertEquals(port,
                    ((InetSocketAddress) child.localAddress()).getPort());
                assertNotNull(child.remoteAddress());
                assertTrue(parentAcceptEvents.get() >= 1);
            }

            // Client closing connection does not stop parent from listening.
            assertTrue(parent.isActive());
        } finally {
            if (parent != null) {
                parent.close().sync();
            }
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

This test uses **NioServerSocketChannel** and a real TCP client to verify the parent/child relationship, addresses, and accept path. Tests running in CI environments may need machine-appropriate timeouts, avoiding fixed port collisions, and exception-safe clean-up so EventLoop threads do not leak.

## 9. Closing Channels in the Right Scope and Graceful Shutdown

Distinguish four actions:

| Action | Primary effect | Should not infer |
| --- | --- | --- |
| **child.close()** | Closes one accepted TCP connection | That the parent auto-closes or other children close |
| **parent.close()** | Closes listening socket, stops accepting more | That all children are immediately closed in the same transaction |
| **child.closeFuture()** | Tracks the child close event | That outbound content was processed by the peer |
| **workerGroup.shutdownGracefully()** | Begins stopping EventLoops and related Channels/tasks | That all requests complete successfully without a drain policy |

A controlled shutdown typically follows this sequence:

1. Stop accepting new connections, e.g., close the **parent** and mark the service state as draining.
2. Stop accepting new business requests on active **children** or send shutdown notifications per protocol.
3. Allow in-flight requests to complete within a deadline; track ChannelFutures, application ACKs if needed, and never let requests/queues hang indefinitely.
4. Close remaining children and release buffers and business resources.
5. Stop **boss/worker EventLoopGroups**, business executors, and metrics/tracing after the shutdown deadline has been handled.

**Closing the parent first does not immediately kill children**, which is a useful property for service draining, though without managing children, the system can hold old connections longer than intended. With **ChannelGroup**, you can target a set of children to broadcast notices or close in bulk, but the group does not automatically provide a business deadline either.

### close(), disconnect(), and deregister() Are Not Identical

**close()** releases/closes the Channel. **disconnect()** has transport-dependent semantics: for TCP it typically leads to closing the connection, whereas for datagrams it may clear the default peer association. **deregister()** detaches the Channel from its EventLoop per the Netty API and **is not equivalent** to the peer receiving EOF or a business request completing. Do not use these operations interchangeably based merely on their names.

## 10. Implications for TLS, Framing, ByteBuf, and Backpressure

### 10.1. Which Connection Does TLS Belong To?

For TLS directly on a Netty TCP server, **SslHandler** normally resides **in the child pipeline** to perform the handshake and encrypt/decrypt data for **each connection**. The listening ServerChannel does not have a per-client TLS session prior to accept.

~~~text
Listening ServerChannel
    |
    +-- accepted Child A -> SslHandler A -> Codec A -> Handler A
    |
    +-- accepted Child B -> SslHandler B -> Codec B -> Handler B
~~~

**SslContext** can be prepared and reused per the corresponding API; **SslHandler/SSLEngine** holds per-TLS-session state and is therefore normally created for each child. Successful TCP connect/accept **does not prove a successful TLS handshake**; track TLS status separately, e.g., via **SslHandler.handshakeFuture()**.

### 10.2. Frame Boundaries Belong to the Child

An accepted TCP Channel carries only **the byte stream of that connection**. **LineBasedFrameDecoder** or **LengthFieldBasedFrameDecoder** must be attached to the right child pipeline to assemble and split that specific client's messages. Never mix bytes of child A with child B, and never put an application TCP decoder in the parent listening pipeline.

When one client sends two consecutive lines, Netty may receive one ByteBuf containing both or multiple ByteBufs containing fragments. The decoder emits two messages on **child A**, completely independent of child B's activity.

### 10.3. ByteBuf and Reference Counting

In a child pipeline, some handlers like **SimpleChannelInboundHandler<ByteBuf>** automatically release the inbound ByteBuf by default after the callback finishes. If you pass that same ByteBuf to outbound or keep it across an asynchronous task, you must **retain()** or properly copy it before the callback finishes.

ByteBuf echo example (different from the String example in Section 7):

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx,
                            io.netty.buffer.ByteBuf msg) {
    // Increment reference count because the inbound handler auto-releases.
    ctx.writeAndFlush(msg.retain())
       .addListener(io.netty.channel.ChannelFutureListener.CLOSE_ON_FAILURE);
}
~~~

Do not release the buffer again after **writeAndFlush(...)** once ownership has been handed over to the outbound pipeline. Netty manages the buffer's reference count during writing/failure; a test calling **readOutbound()** must release the ByteBuf whose ownership the test receives. These principles apply to **child Channels carrying data**, not to child Channel objects forwarded by the parent acceptor through the parent pipeline.

### 10.4. Backpressure and Slow Clients Belong to the Child

Each TCP child can become a **slow-reading client** independently. When the application sends faster than the transport can write, pending data for that child can grow. Monitor:

- **Channel.isWritable()** and **channelWritabilityChanged(...)** on the **child Channel**.
- **WriteBufferWaterMark** and pending bytes/messages at the application layer.
- **ChannelFuture** of individual writes, timeouts, and corresponding close/retry policies.
- **AUTO_READ=false** on the child if inbound reads need to be throttled, paired with a clear condition to re-enable.

Disabling **AUTO_READ** on the parent listening Channel can affect accepting new connections; disabling **AUTO_READ** on a child affects reading inbound data from that connection. The two decisions target **two different overload levels**.

### 10.5. Do Not Block the Worker EventLoop

Callbacks in **ChildReplyHandler** typically run on the **worker EventLoop** serving that child. Calling synchronous JDBC, blocking HTTP, large file reads, **Thread.sleep(...)**, or **writeFuture.sync()** inside a callback can delay other children on the same EventLoop.

If blocking work is required, use a **business executor with bounded threads and queue**, return results to the Channel via asynchronous APIs, and verify the Channel is still active before writing. If passing a **ByteBuf** through an executor, manage ownership and message ordering carefully. Adding boss EventLoops will not fix a blocked worker EventLoop.

## 11. UDP and Other Transports: Not Always Child Channels

**The parent ServerChannel -> accepted child Channel model is a connection-oriented TCP model**, not the structure of every Netty server.

For **UDP**, a server typically uses:

~~~java
// UDP configuration snippet for comparison:
new io.netty.bootstrap.Bootstrap()
    .group(eventLoopGroup)
    .channel(io.netty.channel.socket.nio.NioDatagramChannel.class)
    .handler(datagramHandler)
    .bind(9000);
~~~

UDP **has no TCP accept** per datagram. A single **NioDatagramChannel** can receive **DatagramPacket** instances from many different senders. UDP payloads preserve **datagram boundaries** for intact packets, but can still be lost, duplicated, or reordered. Data from every peer arrives on the same Channel, so peer state storage must rely on addresses/protocol identifiers rather than a child Channel per datagram.

For **local transport**, **LocalServerChannel** also acts as a listener and has child **LocalChannel** instances. Event APIs may look similar, though they do not traverse TCP/IP kernel sockets like NIO TCP. For a **TCP client**, **Bootstrap.connect(...)** directly creates a connected Channel with no client-side connection-acceptance step.

## 12. Diagnosing Common Failures

| Symptom | Likely cause | How to check and fix |
| --- | --- | --- |
| Server binds successfully but receives no payload | Business handler placed only in parent **handler(...)** | Move codecs/business handlers to **childHandler(...)** |
| Connections arrive but child does not become active | Parent handler swallows the accepted Channel event | Ensure **ctx.fireChannelRead(msg)** forwards to the acceptor |
| Handler receives **NioSocketChannel** instead of ByteBuf | Observing **parent channelRead** | Distinguish accept events from child inbound data |
| Closing one client disconnects all clients | Mistakenly calling parent.close() or closing the whole group | Close the specific child; check Channel id/parent() |
| Listening socket closes yet old clients remain active | Parent and child have independent lifecycles | Track and drain/close children with an explicit policy |
| Setting **SO_BACKLOG** on child has no expected effect | Confused **option** and **childOption** | SO_BACKLOG belongs on the parent listening socket |
| Codecs placed on parent pipeline | Misunderstood ServerChannel's role | Codecs handle TCP streams per child |
| ByteBuf throws **IllegalReferenceCountException** | Improper release or holding past ownership lifetime | Check auto-release, retain/copy before offloading |
| TLS fails despite successful accept | **SslHandler** missing/misplaced in child pipeline or handshake failed | Inspect TLS config and per-child handshakeFuture |
| Multiple clients see p99 spikes simultaneously | Worker EventLoop blocked or overloaded | Profile callbacks, bounded offload, backpressure |
| EmbeddedChannel test passes but production fails to accept | EmbeddedChannel does not create a real listening socket | Add integration tests with NioServerSocketChannel |

### Effective Observability

When debugging, log **channel.id()**, Channel class type, **parent().id()** if present, **localAddress**, **remoteAddress**, **eventLoop**, and lifecycle timestamps. Avoid logging raw sensitive payloads. Pairing **parent id** and **child id** logs quickly distinguishes listening-socket events from data on a specific connection.

## 13. Practice Exercises

### Exercise A — Identify Channels

A server listens at **10.0.0.10:9000**; client A connects from **10.0.0.21:50100**, client B from **10.0.0.22:50101**.

1. At least how many TCP Channels does the server have while both clients are connected?
2. Which Channel implements **ServerChannel** and which Channels are **SocketChannel**?
3. On each child, what addresses do **localAddress()** and **remoteAddress()** return?
4. If A closes, what happens to the parent and to B?

### Exercise B — Fix Misconfigured Bootstrap

Given the configuration:

~~~java
new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(io.netty.channel.socket.nio.NioServerSocketChannel.class)
    .handler(new BusinessByteBufHandler())
    .option(io.netty.channel.ChannelOption.TCP_NODELAY, true);
~~~

Suppose **BusinessByteBufHandler** needs to read data from TCP clients. Point out two misplaced settings, fix them using appropriate **childHandler** and **childOption**, and add a decoder if the protocol uses framing. Explain why a parent handler may receive a Channel object rather than a ByteBuf payload.

### Exercise C — Trace Lifecycle

Start the server in Section 7 and connect three clients sequentially. Record **parent id**, **child id**, remote port, and EventLoop/thread name for each Channel. Close one client, verify the parent stays active and the remaining two clients still exchange data. Then close the parent and observe the active children before stopping workerGroup.

### Exercise D — Graceful Shutdown

Design a 10-second server shutdown policy: reject new accepts, stop accepting new business requests on children, wait for in-flight operations to finish within the deadline, close remaining children, and shut down EventLoopGroups. Distinguish **ChannelFuture write success** from **business ACK** during the drain phase.

### Exercise E — TLS and ByteBuf

Describe whether **SslHandler** belongs in the parent or child pipeline. Write an inbound handler using **SimpleChannelInboundHandler<ByteBuf>** to echo data and explain why `retain` is required. Create an **EmbeddedChannel** test verifying no unreleased ByteBuf remains.

### Self-Check Questions

1. How does **ServerChannel** differ from an accepted child Channel in responsibility?
2. Why do 50,000 TCP connections not require 50,000 listening Channels or 50,000 EventLoop threads?
3. How does Netty use **handler** and **childHandler** differently?
4. What object type does a parent ServerChannel's **channelRead** event typically carry on accept?
5. At which level should **SO_BACKLOG** and **TCP_NODELAY** be applied?
6. Does **parent.closeFuture()** track all child closes?
7. Does closing an accepted child stop the parent from accepting?
8. Why does **LineBasedFrameDecoder** belong in the child pipeline?
9. Why does **EmbeddedChannel** not replace a TCP accept integration test?
10. Does a UDP server always create one child Channel per sender or per datagram?
11. How do parent and child **channelActive** events differ in meaning?
12. If an application encounters a slow-reading client, should you check writable state on the parent or the child?

**Completion Criteria:** You can distinguish **parent ServerChannel serving accept** from **child Channels serving individual TCP connections**, configure the right pipelines/options, verify the parent-child relationship with real sockets, explain independent lifecycles, and place TLS, framing, reference counting, timeouts, and backpressure on the proper **child Channel**.

## 14. Reference Documentation

- **Netty 4.1 — Channel:** https://netty.io/4.1/api/io/netty/channel/Channel.html — lifecycle, parent(), localAddress(), remoteAddress(), closeFuture().
- **Netty 4.1 — ServerChannel:** https://netty.io/4.1/api/io/netty/channel/ServerChannel.html — marker interface for listening Channels.
- **Netty 4.1 — ServerBootstrap:** https://netty.io/4.1/api/io/netty/bootstrap/ServerBootstrap.html — group, childHandler, childOption, childAttr.
- **Netty 4.1 — NioServerSocketChannel:** https://netty.io/4.1/api/io/netty/channel/socket/nio/NioServerSocketChannel.html.
- **Netty 4.1 — NioSocketChannel:** https://netty.io/4.1/api/io/netty/channel/socket/nio/NioSocketChannel.html.
- **Netty 4.1 — ChannelInitializer:** https://netty.io/4.1/api/io/netty/channel/ChannelInitializer.html.
- **Netty 4.1 — ChannelGroup:** https://netty.io/4.1/api/io/netty/channel/group/ChannelGroup.html.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html.

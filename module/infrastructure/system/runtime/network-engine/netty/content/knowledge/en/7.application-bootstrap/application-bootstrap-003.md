# Acceptor Group and Worker Group in a TCP Server

In the **Application Bootstrap** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module, a key design step when building a TCP server is separating responsibilities between the **connection acceptor group** (*boss group*) and the **accepted-connection processing group** (*worker group*). Both are typically `EventLoopGroup` instances, but they serve **different Channels**: boss manages the listening Channel accepting connections; worker manages the TCP Channels of individual clients.

Understanding this separation helps you configure `ServerBootstrap` properly, distinguish `handler` from `childHandler`, apply socket options at the right scope, and avoid threading mistakes. The boss/worker architecture also ties directly into `ChannelPipeline`, codecs, TCP transport, `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and the rule **never block the EventLoop**.

> **Key takeaway:** `bossGroup` typically serves the `ServerChannel` to accept new connections; `workerGroup` serves accepted `SocketChannel`s. **A single worker EventLoop can manage many connections**, so there is no dedicated worker thread per client.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of boss group, worker group, parent ServerChannel, and child SocketChannel.
2. Describe how a connection flows from `accept` to EventLoop registration, pipeline initialization, reading, and writing data.
3. Distinguish `ServerBootstrap.handler(...)`, `childHandler(...)`, `option(...)`, and `childOption(...)`.
4. Write an NIO TCP server with two EventLoopGroups, a framing codec, and a non-blocking echo handler.
5. Choose an EventLoop count suited to the workload and identify where blocking work must be offloaded.
6. Understand what must be managed for connection limits, shutdown, latency measurement, TLS, and testing.

The terms "boss" and "worker" are role names in the common Netty TCP server pattern. **Both are still EventLoop groups**, not two fundamentally different thread types.

## 2. Boss/Worker Structure in a Netty TCP Server

```mermaid
flowchart TB
    CL["Multiple TCP clients"] --> LISTEN["Server socket listening on IP:port"]
    subgraph BOSS["Boss EventLoopGroup"]
        BE["Boss EventLoop"]
        SC["Parent ServerChannel<br/>NioServerSocketChannel"]
        BE --- SC
    end
    LISTEN --> SC
    SC -->|"accept connection"| CHILD["Accepted SocketChannels"]
    subgraph WORK["Worker EventLoopGroup"]
        W1["Worker EventLoop A"]
        W2["Worker EventLoop B"]
        W3["Worker EventLoop ..."]
    end
    CHILD -->|"register child Channel"| W1
    CHILD -->|"register child Channel"| W2
    CHILD -->|"register child Channel"| W3
    W1 --> P1["Child pipeline<br/>decoder → handler → encoder"]
    W2 --> P2["Child pipeline<br/>decoder → handler → encoder"]
```

The **Parent ServerChannel** represents the socket performing `bind` and `listen`. It has its own pipeline, typically serving server-socket lifecycle events. A **Child Channel** is the socket for a specific newly accepted TCP connection; each child has its own pipeline and connection state.

| Component | Typical Netty NIO Object | Primary Responsibility |
| --- | --- | --- |
| Boss group | `NioEventLoopGroup(1)` | Registers and serves the listening ServerChannel, handles accept events |
| Parent Channel | `NioServerSocketChannel` | Listens for TCP on an address/port; creates accepted child Channels |
| Worker group | `NioEventLoopGroup(n)` | Registers and serves multiple child Channels |
| Child Channel | `NioSocketChannel` | Reads/writes bytes for an accepted TCP connection |
| Parent pipeline | Configured via `.handler(...)` | Handles events belonging to the parent ServerChannel |
| Child pipeline | Configured via `.childHandler(...)` | Framing, decoding, logic, encoding, TLS, and per-connection events |

**Avoid a common misconception:** Boss does not "read the request and hand the whole request to a worker." Boss mainly **accepts the new socket**; once the child Channel is registered on a worker EventLoop, I/O events on that connection flow through the **child Channel's pipeline**.

### 2.1. Channel Count Does Not Equal EventLoop Count

Suppose there are 10,000 open TCP connections, one boss EventLoop, and four worker EventLoops. The structure can look like:

```text
TCP server
  Parent ServerChannel — boss EventLoop (1 thread)
      |
      +-- Child Channel #1  ──┐
      +-- Child Channel #5  ──┼── worker EventLoop 0 (1 thread)
      +-- Child Channel #9  ──┘
      |
      +-- Child Channel #2  ──┐
      +-- Child Channel #6  ──┼── worker EventLoop 1 (1 thread)
      +-- Child Channel #10 ──┘
      |
      +-- ... more child Channels across other worker EventLoops
```

Each child Channel normally retains affinity to the EventLoop it was registered with for the connection's lifetime. However, one EventLoop serves **many child Channels**, meaning callbacks on Channels sharing an EventLoop run sequentially on the same I/O thread. Do not assume each worker receives the exact same client count; actual distribution depends on EventLoop selection strategy, connection timing, and system state.

### 2.2. Must the Two Groups Be Different?

You can use the **same EventLoopGroup** for both parent and child via the appropriate configuration API, such as `ServerBootstrap.group(group)`, instead of always creating two separate groups. Nevertheless, **`group(bossGroup, workerGroup)`** expresses a clearer boundary of responsibilities, especially when a server handles many connections.

What matters is not variable names like `boss` or `worker`, but **which Channel is registered to which EventLoop** and whether the group supports the right transport/channel class. When sharing a single group, avoid calling `shutdownGracefully()` twice on the same object in cleanup logic.

## 3. How a New Connection Flows Through the Server

The steps below describe the **general** path of a TCP client in Netty NIO:

```mermaid
sequenceDiagram
    participant C as TCP Client
    participant OS as Kernel TCP stack
    participant B as Boss EventLoop
    participant P as Parent ServerChannel
    participant W as Worker EventLoop
    participant CH as Child Channel/Pipeline
    C->>OS: TCP connect (TCP handshake)
    OS-->>P: Listening socket ready to accept
    B->>P: Handle readiness / accept
    P-->>B: Create accepted SocketChannel
    B->>W: Request child Channel registration
    W->>CH: Register child, initialize pipeline
    W->>CH: channelRegistered / channelActive
    C->>OS: Send TCP data
    OS-->>W: Child socket has data
    W->>CH: channelRead(ByteBuf / decoded message)
    CH-->>W: writeAndFlush(response)
    W->>OS: Write TCP response when ready
    OS-->>C: Response data
```

Stage-by-stage explanation:

1. The application creates boss/worker `EventLoopGroup`s and configures `ServerBootstrap`, choosing `NioServerSocketChannel` as the listening Channel.
2. `bind(...)` registers and opens the ServerChannel on the address/port, with the boss EventLoop serving accept. When listening succeeds, the bind `ChannelFuture` completes.
3. When a client connects, the kernel completes the TCP handshake and notifies the server socket that a new connection is ready to accept.
4. Boss handles accept and Netty creates a **child `NioSocketChannel`** for the accepted connection.
5. Netty applies `childHandler`, `childOption`, and related child settings; it then registers the child onto an EventLoop in the worker group. Exact callback order between pipeline initialization and registration depends on implementation and lifecycle specifics; do not write logic relying on internal ordering not guaranteed by the API.
6. The child's worker EventLoop handles reads/writes, pipeline events, and tasks tied to the connection. When bytes arrive, handlers decode frames, execute fast business logic, and produce a response.
7. When the connection closes, the child emits lifecycle events like `channelInactive`; the parent ServerChannel can keep accepting new clients until the server stops listening.

**Boundary to remember:** Boss manages **accepting connections**; workers manage **transferring data on accepted connections**. Never treat a callback on boss as the place to process every client's HTTP/TCP messages.

### 3.1. Events That Do Not Mean the Same Thing

| Event/Object | Meaning | Do Not Infer |
| --- | --- | --- |
| `bindFuture.isSuccess()` | Bind succeeded at the Netty layer | All future clients can reach and connect |
| `parent.channelActive(...)` | ServerChannel is active/bound in lifecycle | A new client arrived or a request arrived |
| `child.channelRegistered(...)` | Child is registered with an EventLoop | Application has received a complete request |
| `child.channelActive(...)` | Child is active | Peer has sent data |
| `child.channelRead(...)` | Pipeline received an inbound message | One call equals one complete TCP request |
| `child.channelInactive(...)` | Connection is no longer active | All custom business tasks automatically cancelled |

Because TCP is a byte stream, **framing is still required**. If a client calls `write()` once with 10 KiB, Netty may emit multiple read events. Conversely, multiple small writes may be read in a single batch. Application handlers need codecs such as `LineBasedFrameDecoder`, `DelimiterBasedFrameDecoder`, or `LengthFieldBasedFrameDecoder`.

## 4. Key APIs in ServerBootstrap

`ServerBootstrap` specializes in initializing a **server**. It differs from `Bootstrap`, which is used for **clients** or endpoints like UDP.

| API | Applies To | Role |
| --- | --- | --- |
| `group(bossGroup, workerGroup)` | Both groups | Selects the group for parent server and the group for accepted children |
| `channel(NioServerSocketChannel.class)` | Parent | Selects the TCP ServerChannel class compatible with the boss group |
| `handler(parentHandler)` | Parent pipeline | Installs handlers to monitor/handle server socket events |
| `childHandler(childInitializer)` | Each child pipeline | Installs codecs, TLS, and business handlers for TCP connections |
| `option(ChannelOption.SO_BACKLOG, n)` | Parent server socket | Requests OS-controlled accept/backlog queue size |
| `childOption(ChannelOption.TCP_NODELAY, true)` | Accepted TCP sockets | Controls Nagle's algorithm on child sockets |
| `childOption(ChannelOption.SO_KEEPALIVE, true)` | Accepted TCP sockets | Enables OS TCP keepalive, system-dependent |
| `childAttr(attributeKey, value)` | Accepted child Channel | Attaches initial attribute value to the child's AttributeMap |
| `bind(host, port)` | Parent | Starts bind/listen, returns `ChannelFuture` |

### 4.1. How Does `handler` Differ from `childHandler`?

```java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .handler(parentLifecycleHandler)
    .childHandler(childPipelineInitializer);
```

This illustrative code assumes the handler and group variables have already been initialized.

- `handler(...)` applies to the **parent ServerChannel**, useful for logging server lifecycle events or adding necessary parent logic.
- `childHandler(...)` applies to **each newly accepted connection**. Place `StringDecoder`, `LengthFieldBasedFrameDecoder`, `SslHandler`, and TCP business handlers here.
- `ChannelInitializer<SocketChannel>` is commonly used in `childHandler` to build the pipeline for each child. Handlers with per-connection state should be instantiated **every time a Channel initializes**, unless explicitly designed to be safely shared.

**Common mistake:** Putting a business handler that reads TCP payloads into `.handler(...)` and wondering why it never receives client `channelRead` events. That handler is attached to the parent ServerChannel; children have **their own pipelines**.

### 4.2. How Does `option` Differ from `childOption`?

```java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .option(ChannelOption.SO_BACKLOG, 128)
    .childOption(ChannelOption.TCP_NODELAY, true)
    .childOption(ChannelOption.SO_KEEPALIVE, true)
    .childHandler(childPipelineInitializer);
```

- `SO_BACKLOG` is a hint for the listening backlog; it is **not a cap on active connections** or worker tasks. The actual value is subject to kernel policies and limits.
- `TCP_NODELAY` controls TCP's Nagle algorithm; it does not guarantee each `writeAndFlush()` produces a separate TCP packet or immediate peer delivery.
- `SO_KEEPALIVE` enables OS-level TCP connection probing; it does not replace **application-protocol** heartbeats/timeouts, especially when failures must be detected within seconds.
- Socket options vary by transport and OS; unsupported configurations may be ignored or behave unexpectedly. Verify behavior in your target deployment environment.

Choosing parent/child options at the right level matters far more than "turning on as many options as possible."

## 5. Complete Example: Boss Accepts Connections, Workers Return TCP Echo

The following Netty 4.x example listens on `127.0.0.1:9090`. One boss EventLoop serves the ServerChannel, and two worker EventLoops serve accepted connections. The server uses a text protocol where **each newline-terminated line is one message**, replying `echo: <message>`.

The code explicitly logs `thread`, `Channel ID`, and EventLoop to observe execution scope. Callbacks perform brief operations and never invoke blocking JDBC/file I/O or `Thread.sleep`.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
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

public final class BossWorkerEchoServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup(2);

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)

                // Handler for the parent server socket (boss EventLoop).
                .handler(new ChannelInboundHandlerAdapter() {
                    @Override
                    public void channelActive(ChannelHandlerContext ctx) {
                        log("PARENT ACTIVE", ctx);
                        ctx.fireChannelActive();
                    }
                })

                // Handler for EACH accepted child socket (worker EventLoop).
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(4096))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("echo", new EchoHandler());
                    }
                });

            Channel server = bootstrap.bind("127.0.0.1", 9090)
                .sync()   // Wait for bind on main thread, not on an EventLoop.
                .channel();

            System.out.println("Listening on 127.0.0.1:9090");
            server.closeFuture().sync(); // Demo runs until server closes.
        } finally {
            workerGroup.shutdownGracefully().sync();
            bossGroup.shutdownGracefully().sync();
        }
    }

    private static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            log("CHILD ACTIVE", ctx);
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String message) {
            log("CHILD READ " + message, ctx);
            ctx.writeAndFlush("echo: " + message + "\n")
                .addListener(ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            log("CHILD INACTIVE", ctx);
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Client error: " + cause);
            ctx.close();
        }
    }

    private static void log(
            String label, ChannelHandlerContext ctx) {
        System.out.printf(
            "%-22s id=%s thread=%s ioLoop=%s%n",
            label,
            ctx.channel().id().asShortText(),
            Thread.currentThread().getName(),
            ctx.channel().eventLoop().inEventLoop());
    }
}
```

### 5.1. Run and Observe

Once the appropriate Netty dependency is configured in your project, run `BossWorkerEchoServer`. You can open multiple terminals with `nc` (if available on your OS):

```bash
nc 127.0.0.1 9090
hello
another request
```

Example response:

```text
echo: hello
echo: another request
```

Observing the server logs:

- `PARENT ACTIVE` usually appears once for the **listening ServerChannel**, on a thread from the boss group.
- Each new connection logs a `CHILD ACTIVE` on the worker EventLoop to which the child Channel is registered.
- Subsequent `CHILD READ` events for clients run on a worker EventLoop, **not** on the boss thread.
- Different Channel IDs can display **the same worker thread name**, demonstrating that a single worker EventLoop manages multiple connections.
- `CHILD INACTIVE` appears when a client connection closes, while the parent continues listening for subsequent connections.
- `ioLoop=true` in this default example indicates the callback is running on the EventLoop managing that Channel.

This is an **observational check**, not a guarantee that clients are split evenly across the two workers or that log order across connections is fixed.

### 5.2. Why Does the Example Include LineBasedFrameDecoder?

TCP transfers data as a **byte stream**; one `channelRead()` at the `ByteBuf` layer does not correspond to one logical line. `LineBasedFrameDecoder(4096)` accumulates bytes up to the line delimiter and bounds frame length before `StringDecoder` converts them to UTF-8 text. `StringEncoder` performs the reverse for application responses.

`SimpleChannelInboundHandler<String>` operates on `String`, so the example does not require manually calling `release()` on inbound `ByteBuf`s in the echo handler. If you switch to a handler processing `ByteBuf` directly, you must understand **reference counting**, ownership, and `retain()/release()`. Never retain a `ByteBuf` that will be auto-released by a handler for later use in an asynchronous callback.

### 5.3. What the Example Leaves Out

To keep the focus on observing boss/worker behavior, the example binds only to **loopback**, caps line length, and echoes text. When building a production server, also account for TLS, connection limits, idle/read timeouts, rate limiting, backpressure, active connection tracking, metrics, graceful draining on shutdown, and error policies. The `finally` block ensures EventLoopGroups are asked to shut down when the server lifecycle ends, but a true graceful drain strategy must also coordinate active child Channels and in-flight business work.

## 6. Sizing: How Many Boss and Worker EventLoops to Choose?

Do not multiply the number of TCP clients to get your thread count. In Netty, **many Channels are multiplexed onto one EventLoop**. One boss EventLoop is usually enough for typical TCP servers; worker EventLoops are chosen based on CPU capacity, I/O load, callback frequency, connection count, and resource constraints.

| Parameter | Common Starting Point | Measure and Tune When |
| --- | --- | --- |
| `bossGroup` | One EventLoop for simple servers | Very high connection accept rates, many listening sockets, or accept is a measured bottleneck |
| `workerGroup` | Bounded threads, e.g., based on CPU cores and workload | High worker CPU, event-loop lag, heavy I/O work, and rising tail latency |
| Connection count | Can far exceed worker thread count | File descriptors, memory, kernel buffers, quotas, and network errors increase |
| Business executor | A dedicated bounded pool if using blocking libraries | Workers are waiting on blocking DB/file/network calls or long CPU tasks |
| Task queue size | Bounded with an overload policy | Pending tasks/latency grow continuously |

`NioEventLoopGroup()` uses a default EventLoop count determined by Netty/version/configuration; `NioEventLoopGroup(n)` sets an explicit count. The example intentionally uses `NioEventLoopGroup(2)` for easy observation, **not** as a recommendation to use two workers for every production server.

### 6.1. Does Adding Boss Threads Make Request Processing Faster?

Usually **no**, if the bottleneck is in read/parse/business handlers on workers. Adding boss threads only makes sense once accept itself is proven to be the bottleneck and the actual transport/configuration can exploit the extra capacity. A ServerChannel has its own EventLoop lifecycle; do not assume creating more boss threads automatically parallelizes a single listening socket across all boss threads.

### 6.2. Does Adding Worker Threads Make Every Handler Faster?

Not **automatically**, either. If worker EventLoops run many short callbacks and CPU has spare capacity, adding workers can spread load. If handlers repeatedly make blocking JDBC calls, call `Thread.sleep`, or do heavy cryptography, adding EventLoops often only masks the bottleneck slightly and can increase contention. Slow work must be properly designed or moved to a bounded business executor.

If threads far outnumber useful CPU cores, scheduling overhead and cache-sharing penalties can rise as well. Always measure throughput, per-thread CPU, p95/p99 latency, event-loop lag, connection count, errors, and memory.

## 7. Three Execution Boundaries to Distinguish

```text
                 Boss EventLoop
                (parent channel)
                       │
               ACCEPT child socket
                       │
                       ▼
                Worker EventLoop
                 (child channel)
                       │
               decoder / handler
                       │
              ┌────────┴─────────┐
              │                  │
      Fast I/O work         Slow business call
      on worker             offload to bounded executor
              │                  │
              │            completion callback
              │                  │
              └──────────┬───────┘
                         │
                Send response via Channel
```

**Boundary 1 — Boss → Worker.** Accepting and registering a child belongs to connection initialization. Normal child requests go through the worker, not boss.

**Boundary 2 — Worker → Dedicated Handler Executor.** In a default pipeline, handlers run on the child's worker EventLoop. If you register a handler with a `DefaultEventExecutorGroup`, that handler's `ctx.executor()` can differ from `ctx.channel().eventLoop()`. This shifts that handler's callbacks to a dedicated executor, **but does not turn a blocking library into a non-blocking one**.

**Boundary 3 — Worker → Business Pool → Worker.** When you must call JDBC/JPA, a blocking HTTP client, slow file I/O, or CPU-intensive logic, isolate the heavy part in a bounded executor. Completion can return to the worker EventLoop to update session state, build a reply, or check if the connection is still active; you must manage ordering, cancellation, and ownership.

### 7.1. Why Does One Blocked Worker EventLoop Slow Down Many Clients?

Suppose one worker EventLoop manages 2,000 child Channels. Client A's `channelRead()` executes `Thread.sleep(800)`. Meanwhile, other child Channels on the same worker cannot be served for I/O callbacks, write completions, timeouts, or due tasks until the EventLoop can resume.

```mermaid
sequenceDiagram
    participant A as Child Channel A
    participant W as Worker EventLoop
    participant B as Child Channel B
    participant T as Timer of Child C
    A->>W: channelRead() performs 800 ms blocking call
    Note over W: EventLoop is occupied
    B-->>W: Bytes arrive, need read
    T-->>W: Timeout expires
    W->>W: Callback A finishes
    W->>B: Read/handler resumes when its turn comes
    W->>T: Timer processed late
```

Consequences include widespread delayed responses, delayed heartbeats, request timeouts, piling write buffers, and event-loop lag. Calling `ctx.channel().eventLoop().execute(() -> blockingCall())` **does not solve the problem**, because the task still runs on that same worker.

### 7.2. How to Offload Properly

A suitable pattern is to receive data quickly on the worker, check quotas, submit the task to a **bounded business executor**, and return the result to the worker when updating state or writing the reply. If the executor is full, have a rejection/load-shedding policy; if the request expires, discard stale results and release resources.

```java
// Illustrative snippet: assumes businessPool is a bounded Executor,
// request is an immutable object, and service.query(request) may block.
try {
    businessPool.execute(() -> {
        String result = service.query(request);
        ctx.channel().eventLoop().execute(() -> {
            if (ctx.channel().isActive()) {
                ctx.writeAndFlush("result: " + result + "\n");
            }
        });
    });
} catch (RejectedExecutionException overloaded) {
    // Reject cleanly or temporarily slow down request intake.
}
```

This snippet is **not complete production code**: you must add `try/catch` around `service.query`, timeouts, cancellation, quotas, ordering guarantees when multiple requests share a Channel, handling tasks rejected during EventLoop shutdown, and buffer cleanup paths. If you must process a `ByteBuf` outside the inbound callback, copy or `retain()/release()` strictly per contract.

## 8. Backpressure: Boss and Worker Face Different Limits

The acceptor group and processing group experience pressure at different stages:

| Stage | Overload Symptom | Tools / Mitigations |
| --- | --- | --- |
| **Before accept** | High new-connection rate, backlog pressure, connect timeouts/refusals | Backlog/OS tuning, connection rate limit, capacity planning |
| **During accept/child registration** | Many new children, rising FDs and memory, slow registration/init | Connection quotas, logging/metrics, controlled rejection/closing |
| **Inbound on worker** | Expensive decoding, client sending too fast, growing request queues | Framing limits, quotas, `autoRead`, in-flight & business queue bounds |
| **Outbound on worker** | Slow-reading client, accumulating write buffers | `Channel.isWritable()`, `channelWritabilityChanged()`, `WriteBufferWaterMark` |
| **Business pool** | Blocking DB/API exhausts business workers | Bounded pool/queue, timeouts, load shedding/circuit breaker |

**`SO_BACKLOG` does not replace business-logic backpressure.** Once accepted, a child Channel is no longer "in the backlog" in the sense of the unaccepted socket queue. With thousands of active connections, you must control resources across the child/pipeline and downstream systems.

### 8.1. AutoRead and Write-Buffer Watermarks

For connections reading faster than they can be processed, you can use `channel.config().setAutoRead(false)` to pause automatic reads and re-enable or call `read()` when capacity returns. This **does not** stop the peer from sending immediately and does not clear data already sitting in kernel buffers.

On the write side, `channel.isWritable()` reflects the Channel's buffer/watermark state, not confirmation that the remote application has received the data. When writability changes, handlers can throttle outbound message production. Avoid unbounded queues and timers: task queues themselves can become a memory-exhaustion source.

## 9. TLS and Dividing Responsibility Between the Two Groups

TLS is normally handled **per child connection**, because each client has its own session/handshake and cryptographic state. In Netty, `SslHandler` is usually added to the **child pipeline** inside `childHandler(ChannelInitializer)`.

```java
// Illustration inside ChannelInitializer<SocketChannel>.initChannel(...)
// Assumes sslContext was already built during configuration.
ch.pipeline().addLast(
    "tls", sslContext.newHandler(ch.alloc()));
ch.pipeline().addLast(
    "frame", new LineBasedFrameDecoder(4096));
ch.pipeline().addLast(
    "decode", new StringDecoder(StandardCharsets.UTF_8));
// ... business handler and encoder/outbound handlers as required by the pipeline.
```

This code only illustrates TLS placement; real systems must configure certificates, trust, SSL context, and remaining handlers. `SslHandler` must sit in the right position to decrypt TLS records **before** inbound application-protocol decoding. Outbound handler ordering must also ensure application data is encrypted before hitting the socket.

A TLS TCP server does **not** simply add `SslHandler` to the parent ServerChannel and expect all children to be encrypted automatically. TLS handshaking is per-accepted-connection work, typically served on worker EventLoops. If handshaking is heavy or involves blocking operations, consult Netty documentation for appropriate offloading and measure load rather than tuning boss threads by guesswork.

## 10. Server Lifecycle, Closing Connections, and Shutdown

During application shutdown, there are at least **three resource scopes** to consider:

1. **Parent ServerChannel:** close the listening Channel to stop accepting new connections.
2. **Active child Channels:** connections still transferring data or with unfinished requests. Closing the parent **does not automatically mean** every child has finished processing.
3. **Boss/worker EventLoopGroups and business executors:** shut down gracefully to release threads and I/O resources; handle remaining queued tasks.

The minimal example in Section 5 uses `server.closeFuture().sync()` to keep the program running and `shutdownGracefully().sync()` in `finally`. That lifecycle is fine for learning basic startup/shutdown, not for zero-downtime operation.

A production graceful shutdown flow typically looks like:

```text
Receive stop signal
    ↓
Stop accepting new connections (close parent)
    ↓
Reject new requests / signal drain
    ↓
Let in-flight requests finish within deadline
    ↓
Close remaining active child Channels
    ↓
Shut down worker group, boss group, business pools
    ↓
Await completion with timeout and report errors if needed
```

You can use a `ChannelGroup` to track active child Channels needing closure, combined with a "draining" state and deadline. `shutdownGracefully()` coordinates stopping the executor; it does not replace application tracking of business state, completion confirmation, and full resource cleanup.

**Do not block synchronously on an EventLoop:** `bind(...).sync()`, `closeFuture().sync()`, and `shutdownGracefully().sync()` in the example run on the main thread. Calling `future.sync()`/`await()` on an EventLoop when work depends on that EventLoop risks deadlock or Netty throwing an invalid-context wait exception. Inside handlers, use listeners/futures or asynchronous callbacks.

## 11. Which Transports Support Boss/Worker?

Boss/worker is a **responsibility pattern**, not locked to NIO. However, each group must be compatible with the Channels registered to it:

| Transport | Boss group + parent Channel | Worker group + accepted child Channel |
| --- | --- | --- |
| **NIO** | `NioEventLoopGroup` + `NioServerSocketChannel` | `NioEventLoopGroup` + `NioSocketChannel` |
| **Linux epoll** | `EpollEventLoopGroup` + `EpollServerSocketChannel` | `EpollEventLoopGroup` + `EpollSocketChannel` |
| **kqueue** (supported OSes) | `KQueueEventLoopGroup` + `KQueueServerSocketChannel` | `KQueueEventLoopGroup` + `KQueueSocketChannel` |

Do not configure a parent `NioServerSocketChannel` with an NIO boss alongside an `EpollEventLoopGroup` worker and assume an accepted `NioSocketChannel` can register with epoll. The failure may only surface **when the first client connects**, even though bind succeeded.

Using native transports requires OS/CPU-matched dependencies and availability; `Epoll.isAvailable()` or `KQueue.isAvailable()` verifies whether native modules are usable. Native transports do not automatically fix blocking handlers or memory leaks; choose based on requirements and measurements rather than transport name.

## 12. Observing and Testing Boss/Worker Assignment

### 12.1. Runtime Observation

Inside the pipeline, check thread and executor in the right context:

```java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    boolean onChannelIoLoop =
        ctx.channel().eventLoop().inEventLoop();
    boolean onHandlerExecutor =
        ctx.executor().inEventLoop();

    System.out.printf(
        "channel=%s thread=%s io=%s handler=%s%n",
        ctx.channel().id().asShortText(),
        Thread.currentThread().getName(),
        onChannelIoLoop, onHandlerExecutor);

    ctx.fireChannelActive();
}
```

If child handlers run on the worker EventLoop by default, both values are usually `true`. If a handler is assigned a dedicated `DefaultEventExecutorGroup`, `ctx.executor()` may differ from `channel.eventLoop()`, even though the Channel still belongs to the worker group for I/O.

Operational signals to collect include: connection accept rate, active child count, read/write rates, event-loop lag, queue/task pressure, p95/p99 latency, in-flight request count, write buffer pressure, TLS handshake failure rate, and connection close errors. A server with healthy accept rates can still be slow if workers or business pools are saturated.

### 12.2. Handler Unit Tests and Parent/Child Integration Tests

**`EmbeddedChannel`** is useful for testing `LineBasedFrameDecoder`, `StringDecoder`, business handlers, and `StringEncoder` without opening real TCP sockets. Partial unit test example:

```java
EmbeddedChannel channel = new EmbeddedChannel(
    new LineBasedFrameDecoder(4096),
    new StringDecoder(StandardCharsets.UTF_8),
    new StringEncoder(StandardCharsets.UTF_8),
    new EchoHandler()
);

// In a real test, write an inbound ByteBuf containing "hello\n",
// assert the outbound ByteBuf contains "echo: hello\n", then release buffers.
channel.finishAndReleaseAll();
```

This is a directional sketch lacking imports, assertions, and buffer inputs, so it is **not a complete test**. Nor does it prove boss/worker created accept threads properly, because `EmbeddedChannel` simulates a pipeline.

To verify **real boss/worker dispatch**, you need a `ServerBootstrap` integration test over loopback, connecting from a `Bootstrap`/socket client, awaiting bind/connect futures, and recording the parent vs. child threads/`EventLoop`s. In automated tests, bind to an OS-assigned ephemeral port (e.g., port `0`) and read the actual bound address to avoid port conflicts.

### 12.3. Diagnosing Issues by Symptom

| Symptom | Causes to Inspect | Remediation |
| --- | --- | --- |
| Bind fails, port in use | Address/port occupied, permissions, or config | Check address, permissions, lifecycle, and error on bind future |
| Server binds but new clients fail | Worker group incompatible with child Channel; child initializer throws | Check transport pair and errors during child registration |
| `handler` on parent receives no requests | Business handler attached to parent pipeline | Move to `childHandler(...)` |
| Thread count grows with every new client | Application spawns `new Thread` outside worker model | Use EventLoops and bounded business executors |
| Multiple existing clients slow down together | Blocking/long CPU work on worker EventLoop | Profile callbacks, offload, and cap load |
| Many new connections rejected | Backlog/FD/connection quota or overloaded server | Measure accept rate, OS limits, connection policy |
| Memory / direct memory grows | Inbound/outbound buffer accumulation, `ByteBuf` leak | Framing/backpressure, ownership, and leak detection |
| TLS handshake hangs or fails | `SslContext`/pipeline/timeout config or peer protocol | Inspect child pipeline and handshake metrics |
| Server closed but clients stay open | Parent closed without draining/closing children | Track active Channels and shutdown flow |

## 13. Practice Exercises

**Exercise 1 — Observe threads.** Run `BossWorkerEchoServer` with `NioEventLoopGroup(1)` for boss and `NioEventLoopGroup(2)` for worker. Open six TCP clients and record Channel IDs and thread names for `PARENT ACTIVE`, `CHILD ACTIVE`, and `CHILD READ` logs. Diagram how child Channels map to the two workers.

**Exercise 2 — Identify pipeline placement.** Intentionally move `EchoHandler` from `childHandler` to `handler` in a test copy. Explain why per-client text messages are no longer processed as expected. Restore the right placement and distinguish parent vs. child pipelines.

**Exercise 3 — Distinguish socket options.** Set `SO_BACKLOG` via `option` and `TCP_NODELAY` via `childOption`. Explain each option's purpose. Why doesn't a backlog of 128 mean only 128 active clients are allowed?

**Exercise 4 — Observe blocking.** In a test environment, add `Thread.sleep(500)` inside `EchoHandler.channelRead0`. Send concurrent requests from two clients sharing the same worker. Measure latency and explain the impact; then remove the blocking call.

**Exercise 5 — Bounded slow processing.** Sketch or implement a bounded business executor for slow logic. Specify queue location, quotas, overload rejection, returning completion to the worker, preserving reply order, and cancellation when the client disconnects.

**Exercise 6 — TLS and testing.** Draw the child pipeline for a TLS-enabled TCP text protocol. Indicate positions of `SslHandler`, decoders, business handler, and encoder. Design an `EmbeddedChannel` unit test for echo and an integration test for accept/child registration.

**Exercise 7 — Graceful shutdown.** Describe how to stop accepting new connections while allowing in-flight clients to finish within a deadline. Distinguish when to close the parent ServerChannel, child Channels, business pool, and EventLoopGroups.

## 14. Knowledge Self-Check

1. Does parent `NioServerSocketChannel` have its own pipeline? Why?
2. Why isn't `.handler(...)` on `ServerBootstrap` the usual place for client TCP business handlers?
3. Does `bossGroup` receive all byte payloads sent by clients after connecting?
4. How many child Channels can one worker EventLoop serve? What resources limit the practical number?
5. How do `SO_BACKLOG` and active child connection count differ?
6. Why might adding boss threads not speed up request processing?
7. If client A runs blocking JDBC on a worker, how is client B on the same worker affected?
8. Why is `SslHandler` normally configured in the child pipeline?
9. When closing the parent Channel, why must child Channels still be handled?
10. What can `EmbeddedChannel` test and what can it *not* test about boss/worker?

**Technical conclusion:** A Netty TCP server assigns a **boss EventLoopGroup** to manage new connections on the parent ServerChannel and a **worker EventLoopGroup** to manage accepted child SocketChannels. This division of responsibility only shines when worker handlers stay **short and non-blocking**, use proper codecs, manage `ByteBuf` lifecycles correctly, and enforce per-connection resource limits.

## References

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 — ServerBootstrap API](https://netty.io/4.1/api/io/netty/bootstrap/ServerBootstrap.html)
- [Netty 4.1 — EventLoopGroup API](https://netty.io/4.1/api/io/netty/channel/EventLoopGroup.html)
- [Netty 4.1 — NioEventLoopGroup API](https://netty.io/4.1/api/io/netty/channel/nio/NioEventLoopGroup.html)
- [Netty 4.1 — NioServerSocketChannel API](https://netty.io/4.1/api/io/netty/channel/socket/nio/NioServerSocketChannel.html)
- [Netty 4.1 — ChannelPipeline API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html)
- [Netty 4.1 — ChannelOption API](https://netty.io/4.1/api/io/netty/channel/ChannelOption.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)

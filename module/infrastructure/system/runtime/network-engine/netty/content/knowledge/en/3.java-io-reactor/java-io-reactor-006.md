# Single Reactor and Multi-Reactor

## 1. Goals and Context

In the **Java I/O and Reactor** chapter, the question “single Reactor or multiple Reactors?” relates directly to how a network application accepts connections, detects read/write readiness on sockets, and distributes work across threads. For the `RUNTIME_NETWORK_ENGINE_NETTY` module, this knowledge helps explain why Netty has `EventLoop`, `EventLoopGroup`, `Channel`, `ServerBootstrap`, and `ChannelPipeline`; from there, how to build asynchronous clients/servers, manage `ByteBuf`, backpressure, TLS, and avoid blocking the event loop.

The two models compared here are:

- **Single Reactor:** one event loop manages accepting connections and the I/O events of those connections.
- **Multi-Reactor:** two or more event loops exist, typically separating roles into an **acceptor/boss** group accepting connections and a **worker** group handling I/O on accepted connections.

**Reactor** is an **event-handling architectural pattern**, not necessarily a specific class. In Java NIO, a Reactor is typically built on `Selector`, `SelectableChannel`, and `SelectionKey`. In Netty's NIO transport, `NioEventLoop` implements the event-loop role for its assigned channels. An `EventLoopGroup` manages multiple `EventLoop`s; therefore, do not equate an entire group with a single Reactor.

After this lesson, you should be able to distinguish **connection**, **event**, **handler**, and **thread**; draw the accept/handler-invocation flow in both models; configure and test single/multi-Reactor in Netty; and choose a model based on measurements rather than looking only at connection count.

## 2. How Does Reactor Work?

### 2.1. The Thread-per-Connection Problem

In a simple blocking I/O model, a server can use one thread per connection:

```text
ServerSocket.accept()
  ├── Connection A → Thread A → blocking read()
  ├── Connection B → Thread B → blocking read()
  └── Connection C → Thread C → blocking read()
```

When most clients keep connections open while exchanging little traffic, many threads sit waiting on I/O. A large thread count incurs stack memory, scheduling, and context-switching costs without automatically increasing application throughput. This model can still make sense at small scale or on a different threading substrate, but the traditional limits of one OS thread per connection are why Reactor became valuable.

In the **non-blocking I/O** model, the server registers sockets with a multiplexer and processes whichever sockets have ready events. A small number of threads can serve many connections.

### 2.2. Four Conceptual Components

| Component | Responsibility | Java NIO / Netty |
| --- | --- | --- |
| **Event demultiplexer** | Monitors many sockets and detects readiness events. | `Selector`; Netty NIO transport integrates it into `NioEventLoop`. |
| **Reactor loop** | Waits for events, classifies them, invokes registered handlers. | `select()`/key-processing loop; `EventLoop`. |
| **Handler** | Reacts to accept, read, write, exception; drives protocol logic. | `ChannelHandler` in `ChannelPipeline`. |
| **Channel / socket** | Represents a connection or data endpoint. | `SocketChannel`, `ServerSocketChannel`; Netty `Channel`. |

A conceptual Reactor cycle:

```mermaid
flowchart LR
    A["Multiple TCP sockets"] --> B["Event selector (Selector)"]
    B --> C["Reactor / EventLoop"]
    C --> D{"Event?"}
    D -->|ACCEPT| E["Register new socket"]
    D -->|READ| F["Read bytes / decode"]
    D -->|WRITE| G["Write pending bytes"]
    E --> B
    F --> H["Business handler"]
    G --> B
    H --> B
```

A real NIO event loop also handles **scheduled tasks**, interest-registration updates, and internal housekeeping. A *readable* event means the socket can currently be read without traditional blocking; **it does not guarantee a complete application message can be read**. A *writable* event likewise does not guarantee an entire large payload can be written in one go.

**Reactor differs from “one thread per event”:** Reactor routes events to callbacks on the loop thread (or configured executor). Long or blocking handlers can keep the loop busy and slow down other channels.

### 2.3. NIO Pseudocode to See the Essence

This is **pseudocode**, not a complete Java server (lacking EOF handling, partial writes, socket errors, close, and buffer management):

```java
// Selector selector = Selector.open();
// ServerSocketChannel listener = ServerSocketChannel.open();
// listener.configureBlocking(false);
// listener.register(selector, SelectionKey.OP_ACCEPT);

while (running) {
    selector.select(); // Wait for at least one event or wakeup.

    Iterator<SelectionKey> it = selector.selectedKeys().iterator();
    while (it.hasNext()) {
        SelectionKey key = it.next();
        it.remove(); // Avoid reprocessing stale selected keys.

        if (!key.isValid()) continue;

        if (key.isAcceptable()) {
            // accept() new socket, configureBlocking(false),
            // then register OP_READ with Selector.
        } else if (key.isReadable()) {
            // Read until data temporarily ends / quota reached.
            // Handle framing, do not block loop.
        }

        if (key.isValid() && key.isWritable()) {
            // Write remaining pending buffers; if empty,
            // disable OP_WRITE to avoid busy loop.
        }
    }
}
```

Key takeaway: with Java NIO, **readiness does not equal I/O completion**. The application must handle reading 0 bytes, `read() == -1` (EOF), partial writes, proper `OP_WRITE` registration, and protecting data across callbacks. Netty encapsulates most of the event loop, channel lifecycle, and low-level I/O operations so the application can focus on pipelines/handlers.

## 3. The Single Reactor Model

### 3.1. Execution Flow

A single Reactor has **one event loop** accepting connections and handling I/O events for all channels registered with it:

```mermaid
flowchart TB
    C1["Client A"] --> L["Listening socket"]
    C2["Client B"] --> L
    C3["Client C"] --> L
    L --> R["One Reactor / one EventLoop"]
    R --> A["ACCEPT: create Channel"]
    R --> D["READ: decode message"]
    R --> W["WRITE: send data"]
    A --> R
    D --> P["Handler in same EventLoop"]
    P --> W
```

Example sequence:

1. Reactor receives notification that the listening socket is ready for `ACCEPT`.
2. Reactor calls accept, sets the new socket to non-blocking mode, and registers it with that same loop.
3. When a client sends data, Reactor receives a `READ` event, reads bytes, and passes them through decoder and handler.
4. If there is a response, the server queues write data and writes/flushes when appropriate.
5. Reactor returns to the loop and serves other sockets.

**Advantages:** easy-to-explain and debug design; few threads, minimal synchronization coordination; well suited for demos, tests, or small services with lightweight I/O callbacks.

**Limitations:** a single loop thread becomes a bottleneck once total work exceeds its processing capacity; if a handler blocks or takes too long, every socket managed by this loop is affected. One Reactor does not mean the server accepts only one client: **one thread can manage many connections**.

### 3.2. A Single Reactor Can Still Have Separate Business Workers

“**Single Reactor**” describes the number of loops receiving/dispatching **I/O**, not claiming the whole process has only one thread. CPU-heavy or blocking work can be offloaded to another executor:

```text
N clients ──> 1 Reactor (accept, read, write)
                     │
                     └──> bounded worker executor (heavy logic)
                                   │
                                   └──> result to write back to Channel
```

This is still **one Reactor in charge of I/O**, combined with worker threads for business logic. If every heavy task is submitted to the executor with an unbounded queue, the system can still overload and suffer high tail latency. Distinguish the **Reactor thread** from **business executor threads** to diagnose the right bottleneck.

## 4. The Multi-Reactor Model

### 4.1. One Boss Reactor and Multiple Worker Reactors

A common TCP server model uses an **acceptor Reactor** and **worker Reactors**:

```mermaid
flowchart TB
    C["TCP client connections"] --> S["ServerSocketChannel"]
    S --> B["Boss Reactor: ACCEPT"]
    B --> R1["Worker Reactor 1"]
    B --> R2["Worker Reactor 2"]
    B --> R3["Worker Reactor 3"]
    R1 --> P1["Pipeline on Channel A, D..."]
    R2 --> P2["Pipeline on Channel B, E..."]
    R3 --> P3["Pipeline on Channel C, F..."]
```

Sequence:

1. **Boss** monitors the listening socket, performs accept, and creates a child channel for the TCP connection.
2. **Worker group** selects a worker EventLoop to register the child channel.
3. The selected worker EventLoop handles **read/write readiness**, tasks, and handlers running on that loop (unless a handler is assigned to a separate executor).
4. When a channel closes, the event loop handles related cleanup; shared resources such as a session registry may require synchronization.

A connection **normally keeps the same EventLoop throughout its active lifetime**, making channel callbacks sequential and reducing locking needs for per-channel state. Nevertheless, **different channels can run on different threads**, so shared maps, global counters, caches, etc., still need thread-safety protection.

### 4.2. Multi-Reactor Does Not Always Mean Multiple Bosses

A server binding **one listening socket** usually has only one `ServerChannel` registered with one boss EventLoop. Creating `bossGroup = new NioEventLoopGroup(8)` does not mean all 8 loops accept from **one** server channel in parallel. If a server binds multiple listening channels or uses a special architecture, different accept loops may be active, but this depends on actual configuration.

With multi-Reactor, a common starting point is a **single-thread boss group** and a **multi-thread worker group**; worker count depends on CPU, connection count, traffic, codecs, TLS, and actual profiles. There is no fixed rule that "more workers is always faster": too many event-loop threads can increase CPU contention and context switching.

### 4.3. Multi-Reactor Variants

| Variant | Organization | Notes |
| --- | --- | --- |
| **Single Reactor** | One selector/event loop handles accept and read/write. | Simple, bounded by one loop for I/O. |
| **Single Reactor + business workers** | One I/O loop, heavy business tasks run separately. | Multiple threads exist, yet still only one I/O Reactor. |
| **One group of multiple Reactors sharing accept/read/write** | Multiple EventLoops in one group, each channel registered to one loop. | Distributes load by channel; does not necessarily split boss/worker groups. |
| **Boss + worker Reactors** | Boss group accepts connections; worker group manages I/O of accepted channels. | Typical Netty TCP server setup. |
| **Multiple pipeline stages/executors** | Codec/I/O on event loop, business logic on a separate executor. | Does not automatically add Reactors; requires queue and ordering control. |

“**Multi-Reactor**” refers to the number of I/O loops and how they are assigned, not that each message is split across multiple worker EventLoops concurrently. In Netty, a specific `Channel` is normally handled by one EventLoop, so raising the worker count does not automatically spread read/write of a single connection across multiple cores.

## 5. Comparing Single Reactor and Multi-Reactor

| Criterion | Single Reactor | Multi-Reactor |
| --- | --- | --- |
| Number of I/O loops | One. | Two or more. |
| Typical thread model | One I/O thread; optional business executor. | Multiple I/O threads, usually boss + worker. |
| Connection distribution | All channels in the same loop. | Channels distributed across different worker loops. |
| Ability to use multiple cores for I/O/codec | Limited by one loop; business logic can be offloaded. | Can utilize multiple cores across multiple channels. |
| Complexity | Easy to observe callback order. | Must account for shared state, scheduling, and load distribution. |
| Impact of a blocking handler | Can affect all channels. | Affects channels sharing that loop; risks spreading via shared dependencies. |
| Latency under low load | Can be low, minimal coordination overhead. | Not necessarily faster; depends on workload. |
| When appropriate | Demos, small services, low I/O CPU usage. | Servers with many connections, substantial traffic, multiple cores. |
| Remaining bottlenecks | Loop CPU, queues, bandwidth, DB, memory. | Same limits; plus load/queue imbalance. |

**There is no universal connection-count threshold for switching models.** For example, 50,000 idle connections may generate less traffic than 2,000 connections continuously sending payloads. Examine **read/write bytes/s, messages/s, callback duration, event-loop lag, CPU, tail latency, memory, and errors** to determine how many loops are needed.

## 6. Mapping the Reactor Pattern to Netty

### 6.1. Key Netty Classes

| Reactor concept | Netty 4.1.x | Meaning |
| --- | --- | --- |
| Listening socket | `NioServerSocketChannel` | TCP server channel accepting connections. |
| Client TCP socket | `NioSocketChannel` | Channel for one TCP connection. |
| Reactor loop | `NioEventLoop` | Manages selection and tasks; bound to one thread while active. |
| Reactor group | `NioEventLoopGroup` | Creates, selects, and coordinates EventLoops. |
| Attaching channel to Reactor | `EventLoopGroup.register(...)` (via bootstrap) | Channel is registered with one EventLoop. |
| Callback / protocol processing | `ChannelPipeline` and `ChannelHandler` | Processes inbound/outbound events along the pipeline. |
| Initializing TCP server | `ServerBootstrap` | Configures listener and pipeline for accepted channels. |
| Initializing TCP client | `Bootstrap` | Connects client and configures channel pipeline. |

In principle, a server uses:

```java
new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel channel) {
            // Dedicated pipeline for each accepted connection.
        }
    });
```

`ServerBootstrap.group(bossGroup, workerGroup)` configures groups for the **parent server channel** and **child accepted channels**. `handler(...)` attaches to the server channel; `childHandler(...)` attaches to **client TCP channels**. Distinguish these clearly when adding codecs or reply logic: they usually belong in `childHandler(...)`.

### 6.2. A Java Example Switching Between Single and Multi-Reactor

The program below uses Netty 4.1.x and implements TCP echo with **newline-terminated frames**. Run with argument `single` to use one `NioEventLoopGroup(1)` for both boss and worker; run with `multi` to use one boss EventLoop and four worker EventLoops.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class ReactorEchoServer {

    public static void main(String[] args) throws InterruptedException {
        boolean multi = args.length > 0
                && "multi".equalsIgnoreCase(args[0]);

        // 1 boss EventLoop accepts connections.
        NioEventLoopGroup bossGroup = new NioEventLoopGroup(1);

        // Single: both accept and I/O share one loop.
        // Multi : 1 accept loop + 4 I/O worker loops.
        NioEventLoopGroup workerGroup = multi
                ? new NioEventLoopGroup(4)
                : bossGroup;

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(8192))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String request) {
                                    // Demo only: very short callback.
                                    // Never call sleep(), JDBC, sync() here.
                                    String threadName =
                                        Thread.currentThread().getName();
                                    ctx.writeAndFlush(
                                        "from=" + threadName
                                        + " echo=" + request + "\n"
                                    );
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            });
                    }
                });

            ChannelFuture bindFuture = bootstrap.bind(8080).sync();
            System.out.println("Mode: " + (multi ? "multi" : "single"));
            System.out.println("Listening at TCP port 8080");
            bindFuture.channel().closeFuture().sync();
        } finally {
            if (workerGroup != bossGroup) {
                workerGroup.shutdownGracefully().sync();
            }
            bossGroup.shutdownGracefully().sync();
        }
    }
}
```

**Implementation notes:**

1. The program requires a matching Netty 4.1.x dependency. The code includes full imports and its own class declaration; save as `ReactorEchoServer.java` in a project configured with Netty.
2. In `single` mode, there is only **one I/O EventLoop**. The listening channel and all accepted channels are registered on that group, so accept and read/write contend for the same loop thread.
3. In `multi` mode, the server uses one boss EventLoop for accept and four worker EventLoops for TCP child channels. Each child channel is bound to a worker loop, not a brand-new worker thread.
4. `LineBasedFrameDecoder` handles TCP streams that may split or coalesce data. Maximum payload is **8,192 bytes per line-based frame** per decoder configuration; `StringDecoder` converts frames to `String`; `StringEncoder` encodes responses.
5. `SimpleChannelInboundHandler<String>` handles decoded messages. Here the data is `String`, so manual `ByteBuf` release is unnecessary; if holding reference-counted messages beyond a callback, understand ownership thoroughly.
6. `bind(...).sync()` and `closeFuture().sync()` run on the **main thread**, not inside an event loop. Production code should add idle timeouts, connection limits, authentication, TLS, and error controls.
7. The program runs one instance on port 8080 at a time; to compare modes, stop the server and restart in the other mode (or configure a different port).

Example commands after compiling with a classpath containing Netty and the demo class:

```text
java ReactorEchoServer single
java ReactorEchoServer multi
```

Open another terminal and use a TCP client to send `\n`-terminated lines. You can use `nc 127.0.0.1 8080` in environments with netcat. Multiple clients may observe different worker thread names in `multi` mode; a single connection typically continues running on the same worker loop. Thread names are an observational detail in this demo, **not an API for routing or correctness guarantees**.

### 6.3. Why Does One Worker Loop Not Mean One Socket?

In Netty, channels registered to a worker group are distributed across EventLoops; each EventLoop can manage many channels. For example, if a worker group has four loops and the server holds 10,000 open connections, assignment may put a few thousand connections on each loop, yet **this does not guarantee bytes, messages, or CPU are evenly balanced**. Some connections may stream data nonstop while many others sit idle.

Boss thread count, worker thread count, and client connection count are therefore **three distinct metrics**. Profile the loops to spot "hot" workers caused by high-traffic channels or heavy handlers.

## 7. Reactor with Clients, UDP, and Other Protocols

### 7.1. TCP Client

A Netty TCP client typically uses `Bootstrap`, not `ServerBootstrap`:

```java
NioEventLoopGroup clientGroup = new NioEventLoopGroup(1);

Bootstrap client = new Bootstrap()
    .group(clientGroup)
    .channel(NioSocketChannel.class)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            // Decoder, encoder, and client protocol handlers.
        }
    });

// connect() returns ChannelFuture.
// Do not call sync() inside an EventLoop callback.
```

A client may maintain one or many connections. For a client application opening many connections, multiple worker EventLoops can distribute channels; there is no separate "boss" because no server-side accept happens. Do not use a multi-threaded group merely because there are many requests over **one** connection.

### 7.2. How UDP Differs from TCP at the Accept Step

For UDP, Netty provides `NioDatagramChannel` and handles `DatagramPacket` via `Bootstrap.bind()`. There is no TCP accept step creating a child channel per peer. One UDP channel can receive datagrams from many addresses. Hence the TCP server boss/worker model **does not translate verbatim** to UDP.

If one UDP socket must handle hundreds of thousands of datagrams/sec, scaling strategies depend on sockets, OS, queue architecture, workload, and packet processing; do not conclude that setting `NioEventLoopGroup` to N threads automatically lets **one channel** be read in parallel by multiple loops.

### 7.3. HTTP, WebSocket, HTTP/2, and TLS

HTTP/1.1, WebSocket, and HTTP/2 on Netty all use event loops to read/write bytes, though pipeline codecs and protocol states differ. In HTTP/2, one TCP connection can carry many logical streams; streams **do not by default turn one socket into multiple physical Reactors**. WebSocket keeps long-lived connections and can have very many idle clients.

`SslHandler` adds TLS encryption/decryption to the pipeline and consumes CPU/memory; an event loop also runs TLS-related work per the transport/provider mechanism. Never assume increasing workers just because TLS is enabled is always better. Clients must validate certificates and hostnames properly; using TLS on servers also requires handshake timeouts and resource bounds.

## 8. Risks of Multi-Reactor: Thread Safety and Ordering

### 8.1. Channel-Private State vs. Shared State

In Netty, most handler callbacks for a channel run on its assigned EventLoop's thread (unless registered with a different executor). You can hold per-connection state inside a **non-shared** handler, or use `AttributeKey` to attach data to a channel when appropriate.

Conversely, data shared across all connections—such as user registries, counters, caches, or session maps—can be accessed from **multiple EventLoop threads**. Using an unsynchronized `HashMap` for shared mutable state can trigger race conditions. Consider `ConcurrentHashMap`, immutable state, atomic counters, or partitioned state ownership; choose based on actual semantics.

**Warning about `@Sharable`:** a handler annotated with `@ChannelHandler.Sharable` can be added to multiple pipelines, but you must ensure its logic and mutable fields are safe under concurrent execution. Do not annotate `@Sharable` just to save object allocations if the handler stores per-session buffers or state.

### 8.2. Ordering When Offloading

Even though a channel belongs to one event loop, business work offloaded to a pool can finish **out of arrival order**:

```text
Channel receives:  REQUEST A → REQUEST B
Pool processes:    A (120 ms) | B (10 ms)
Completion:                   B → A
```

If the protocol requires ordered responses, the design must enforce ordering (e.g., serialize per-channel work, sequence IDs, or reorder results). Never infer completion order from Netty's request arrival order once work has been dispatched for parallel execution on an external executor.

### 8.3. ByteBuf and Reference Counting Across Threads

Netty inbound data may be a reference-counted `ByteBuf`. `SimpleChannelInboundHandler<ByteBuf>` by default **auto-releases the inbound message** after `channelRead0()` finishes. If passing the buffer to another task for deferred processing, **retain/copy before exiting the callback**, and release exactly once when the consumer finishes.

Conceptual example:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf incoming) {
    // Detach independent data for a task outside the EventLoop.
    ByteBuf copy = incoming.copy();
    try {
        workerExecutor.execute(() -> {
            try {
                // Process copy; respond asynchronously if still needed.
                // Do not block the EventLoop in this step.
            } finally {
                copy.release();
            }
        });
    } catch (RejectedExecutionException rejected) {
        copy.release(); // Task was not accepted by the executor.
        ctx.close();    // Example overload policy.
    }
}
```

This snippet assumes the handler extends `SimpleChannelInboundHandler<ByteBuf>` and has a queue-bounded `workerExecutor` (`Executor`); imports for `ByteBuf`, `ChannelHandlerContext`, and `RejectedExecutionException` are needed. `copy()` incurs allocation/byte-copying and may not suit every workload. `retain()`/`retainedDuplicate()` can be used when ownership is clear, provided no concurrent writer modifies the same backing memory. Keeping references without lifecycle management easily causes leaks or use-after-free bugs.

## 9. Performance Limits and Backpressure

### 9.1. What to Measure Instead of Counting Threads?

| Metric | When there is a problem | Investigation direction |
| --- | --- | --- |
| `p50/p95/p99` request latency | p99 rises with load, possibly due to queues or loop lag. | Measure each stage from decode, business, to encode/write. |
| EventLoop task delay/lag | Handler or task occupies the loop too long. | Profile handlers, check for blocking calls. |
| Messages/s, bytes/s per channel/loop | Some channels are very "hot." | Track hot connections, frame sizes, load distribution. |
| CPU per core, GC pauses | CPU or memory is the bottleneck. | Profile codec/TLS, reduce copies, manage buffers. |
| Connections and in-flight requests | Many idle connections or growing request queues. | Limit concurrent work, timeouts, admission control. |
| Pending outbound bytes, `isWritable()` | Producer outpaces peer or network. | Apply backpressure, bounded queues. |
| Errors, timeouts, disconnects | Overload or unstable protocol. | Compare success RPS against latency. |

**Little's Law** relates average in-flight requests to throughput and time in the system under steady state:

\[
L = \lambda \cdot W
\]

For example, if a server completes 4,000 requests/s with an **average** time in system of 0.1 s, there are roughly 400 in-flight requests on average. Here `L` represents **requests**, not TCP channels. Adding Reactor workers may reduce I/O queuing if I/O is the bottleneck, but if the database handles at most 2,000 requests/s, it will not help sustain 4,000 requests/s.

### 9.2. Never Block the EventLoop

Operations likely to cause problems:

- `Thread.sleep()`, `Future.get()`, `ChannelFuture.sync()` inside handlers.
- Synchronous JDBC or HTTP clients, synchronous network calls, large file I/O.
- Long CPU loops, heavy compression/decompression, bulk encryption inside one callback.
- Excessive synchronous logging or long lock contention.

Mitigate impact by using asynchronous APIs or offloading blocking work to an executor **with a bounded pending task count**. Netty allows attaching a handler to a `DefaultEventExecutorGroup`:

```java
DefaultEventExecutorGroup businessGroup =
    new DefaultEventExecutorGroup(4);

// Inside ChannelInitializer:
// Lightweight framing/codec stays on the I/O EventLoop.
ch.pipeline().addLast(new LengthFieldBasedFrameDecoder(
    1_048_576, 0, 4, 0, 4
));
ch.pipeline().addLast(businessGroup, new BusinessHandler());
```

The example requires importing `DefaultEventExecutorGroup` and `LengthFieldBasedFrameDecoder`; `BusinessHandler` must be implemented by the application. Manage `businessGroup.shutdownGracefully()` when shutting down the server. Adding an executor alone does **not** automatically bound business queues or guarantee parallel callback execution; admission control, timeouts, and backpressure are still required.

### 9.3. Backpressure Traverses Both Inbound and Outbound

Netty provides `Channel.isWritable()` and `channelWritabilityChanged()` based on outbound buffer watermarks. When a peer reads slowly, continuous `writeAndFlush()` calls can cause pending bytes to grow. Applications should slow data generation, limit pending requests, consider pausing `AUTO_READ`, and ensure reading resumes at the right time.

`WriteBufferWaterMark` is a **signaling threshold**, not a hard cap on all heap/direct memory. Bound application-level queues separately and never treat `isWritable() == true` as license to write unboundedly.

From a single/multi-Reactor perspective, if one worker accumulates a backlog, **channels sharing that worker** suffer higher tail latency. Adding workers sometimes spreads pressure, yet fixing emission behavior and bounding queues at the source is needed for stability. For UDP without TCP-style reliable flow control, enforce protocol-level rate limits/drops/retries.

## 10. Running Experiments to Choose Single or Multi-Reactor

An experiment can use the server in Section 6.2 together with a load-generating client collecting metrics:

1. **Prepare environment:** fix machine, CPU quota, JVM/Netty versions, OS tuning, payload sizes, and connection limits.
2. **Single-Reactor baseline:** run `single` with 1,000 open connections where a subset sends messages. Measure successful messages/s, p50/p95/p99, error rate, CPU, and event-loop lag.
3. **Vary connection count:** scale from 1,000 to 5,000 and 20,000 with the same message arrival rate. This mainly tests connection-maintenance cost rather than scaling CPU proportionally.
4. **Vary message rate:** keep connections fixed, raise messages/s until p99/timeouts/queues surge; record the saturation point.
5. **Run multi-Reactor:** use `multi` with four workers, repeat the equivalent workload, compare results; optionally test 2/8 workers depending on hardware.
6. **Test blocking handler:** simulate a controlled-latency synchronous task in the test environment, observe its effect on connections sharing the loop; then test offloading with bounded queues. Never introduce intentional blocking in production.
7. **Add TLS and large payloads:** compare handshake time, codecs, CPU, throughput, and direct memory separately to understand real costs.

The table below gives **hypothetical expectations** to guide observation, not Netty benchmark numbers:

| Workload | Single Reactor may show | Multi-Reactor may show |
| --- | --- | --- |
| Few connections, light I/O and processing | Good performance, simple config. | Minor benefit, extra management threads. |
| Many idle connections | Can still run well within resource limits. | Not automatically better. |
| Many active connections, CPU-heavy codec/TLS | One loop hits CPU ceiling early. | Opportunity to spread I/O/codecs across cores. |
| Blocking business logic in handler | All channels stall when the loop blocks. | Only narrows blast radius; blocking must still be removed. |
| Saturated downstream database | Growing queues and tail latency. | More loops do not fix database limits. |
| Swelling outbound queue | Can exhaust memory. | Can still exhaust memory without backpressure. |

**Beware of closed-loop benchmarks:** if a client always waits for a response before sending the next request, when the server slows down the request rate drops automatically. This hides tail latency during saturation (coordinated omission). Report arrival rate, failed/timed-out requests, and latency sampling methodology. Analyze steady-state windows after warm-up across multiple runs.

## 11. Common Design Mistakes

### Mistake 1: Using Single Reactor and Running All Business Logic Inside the Loop

**Consequence:** one slow handler slows down every other socket on the loop. **Fix:** measure callback duration; offload blocking work and cap pending task counts.

### Mistake 2: Increasing Boss Threads Hoping to Accept Faster on One Listener

**Consequence:** one listening channel is bound to one EventLoop at a time; extra boss loops do not necessarily raise accept throughput. **Fix:** profile accept, workers, backlog, and OS before changing configuration.

### Mistake 3: Increasing Worker Threads Unboundedly

**Consequence:** context switches, CPU contention, memory, and queuing can increase; latency is not guaranteed to fall. **Fix:** benchmark a few realistic configurations against SLOs and profile bottlenecks.

### Mistake 4: Sharing a Handler with Mutable State Across All Channels

**Consequence:** race conditions, cross-session data corruption. **Fix:** per-channel state, immutable data, proper synchronization, and `@Sharable` only when thread-safe.

### Mistake 5: Treating “Asynchronous” as “Writes Never Fill Up”

**Consequence:** pending writes and queues grow without bound; OutOfMemory or timeouts. **Fix:** backpressure, watermarks, bounded queues, in-flight limits, pause reading/throttle when needed.

### Mistake 6: Retaining a ByteBuf After a Handler Auto-Releases It

**Consequence:** accessing freed memory or leaks from unbalanced retain/release. **Fix:** define ownership, safely copy/retain, and release along the proper lifecycle.

### Mistake 7: Calling `sync()` Inside the Event Loop to Wait for a Write Result

**Consequence:** blocks or causes deadlock/exceptions. **Fix:** use `ChannelFutureListener`; use blocking waits only on startup threads or independent threads when truly needed.

## 12. Testing with EmbeddedChannel

`EmbeddedChannel` tests handlers/codecs **without sockets**, making it well suited to verify framing, handler order, and `ByteBuf` management before benchmarking. Example of two inbound TCP fragments forming one frame:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

// Place inside a JUnit 5 @Test method.
EmbeddedChannel channel = new EmbeddedChannel(
    new LineBasedFrameDecoder(128)
);

channel.writeInbound(
    Unpooled.copiedBuffer("one ", StandardCharsets.UTF_8)
);
assertNull(channel.readInbound()); // No '\n' yet.

channel.writeInbound(
    Unpooled.copiedBuffer("message\n", StandardCharsets.UTF_8)
);

ByteBuf frame = channel.readInbound();
try {
    assertEquals(
        "one message", frame.toString(StandardCharsets.UTF_8)
    );
} finally {
    frame.release();              // Caller receives ownership.
    channel.finishAndReleaseAll();
}
```

Testing should extend to oversized frames, decoder exceptions, partial writes in application logic, error handlers, off-EventLoop tasks, and channel closure. **`EmbeddedChannel` cannot test multi-core scaling, network speed, TCP retransmission, or real TLS handshakes**, since it does not run over real sockets and selectors; choosing Reactor counts requires real client/server benchmarks.

## 13. Review Questions and Practice Exercise

1. **Can a single Reactor serve 10,000 TCP connections?** Yes, if resources and per-callback work allow; one thread per connection is not mandatory.
2. **Can a single Reactor also have separate business worker threads?** Yes. Reactor count measures I/O dispatch loops, not the total threads in the process.
3. **How do boss and worker groups differ?** Boss accepts TCP connections; workers handle I/O for accepted channels once registered.
4. **Is one accepted Channel processed concurrently by multiple worker EventLoops?** In the standard Netty model, it binds to one EventLoop, keeping per-channel I/O callbacks sequential.
5. **Does increasing boss threads from 1 to 8 make accept 8× faster?** No. With a single listening channel, only one loop directly manages that channel.
6. **Why can multi-Reactor still bottleneck?** Because CPU, network, TLS, queues, DB limits, and blocking-handler bugs still apply.
7. **When adding an executor for business logic, what can be lost?** Default completion order if parallel execution is allowed; ordering and buffer ownership must be managed.
8. **How must ByteBuf be handled when tasks run off the EventLoop?** Copy or retain before the callback exits, release when the task finishes, and guard against races.
9. **How do channel count and in-flight request count differ?** A channel can be idle or carry multiple requests depending on protocol; one does not directly imply the other.
10. **Why not use `EmbeddedChannel` to conclude 4 Reactors are faster than 1 Reactor?** Because it is a pipeline-logic test tool, not a real network benchmark.

**Hands-on exercise:** build the same length-prefixed TCP echo protocol with a 64 KiB cap; implement three modes: (a) single Reactor, (b) single Reactor + bounded business executor, (c) boss + multiple worker Reactors. Use a client maintaining 2,000 connections, increase message/s load in each configuration, and record p50/p95/p99, success RPS, per-core CPU, EventLoop lag, memory, and queue depth. Then add a 20 ms business task and observe tail latency on connections sharing a loop; finally add backpressure and describe the conditions under which the system starts rejecting requests.

**Academic conclusion:** both single Reactor and multi-Reactor follow event-driven I/O principles, differing in **loop count, how connections are accepted/assigned, and multi-core I/O parallelism**. In Netty, the choice lies in `EventLoopGroup`/`ServerBootstrap` configuration, pipeline and executor design, and is validated through measurements of **latency, throughput, concurrency, errors, and memory**.

# On-Demand Reading and autoRead Mode

> **Chapter:** Channel and Lifecycle  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients/servers with Netty, understanding EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; managing ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel testing, and avoiding blocking the EventLoop.

In Netty, a socket may **already have received bytes in the kernel**, yet the application does not want to push that data into the pipeline right away. For instance, a server may need to process requests in batches, cap work dispatched to a database, or throttle reads when response consumers are too slow. Netty lets you choose between **automatic reading (`AUTO_READ = true`)** and **on-demand reading (`AUTO_READ = false` paired with `read()`)**.

A common point of confusion is: **`read()` in Netty is a request to perform an *asynchronous I/O read pass*, not a blocking call returning a single message**, nor does it guarantee "one `read()` call corresponds to exactly one `channelRead()` call." This lesson explains that exact model and how to apply it without stalling connections.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the role of `ChannelOption.AUTO_READ` and `channel.config().setAutoRead(...)`.
2. Distinguish `Channel.read()`, `ChannelHandlerContext.read()`, and the inbound callback `channelRead(...)`.
3. Describe the event flow from `channelActive`, `channelRead`, and `channelReadComplete` to `channelInactive` when autoRead is enabled/disabled.
4. Write a Netty 4.x TCP server using `childOption(AUTO_READ, false)`, initiating reads with `ctx.read()` and requesting the next pass in `channelReadComplete`.
5. Understand why a single read pass can produce multiple `ByteBuf`s or multiple decoded messages, and why `AUTO_READ=false` does not equal "one message per request."
6. Design inbound throttling using in-flight request counts, queue limits, outbound writability, and TCP flow control.
7. Properly handle thread ownership, `ByteBuf` reference counting, shutdown, TLS, and UDP specifics.
8. Test pipelines with `EmbeddedChannel` and identify what must be tested with real TCP connections.

## 2. Core Mechanism: Who Decides When to Read?

A Netty `Channel` represents an I/O endpoint, such as a TCP `NioSocketChannel`. The Channel's `EventLoop` monitors socket events and coordinates non-blocking reads/writes. When the kernel signals that a socket is readable, Netty transport can place bytes into a `ByteBuf` and pass them down the `ChannelPipeline`:

```mermaid
flowchart LR
    K["Kernel TCP receive buffer"] --> T["Netty transport / EventLoop"]
    T --> D["Frame decoder / message decoder"]
    D --> H["Business handler"]
    H --> R["Outbound response"]
```

However, the application does not always want Netty to keep pulling more bytes from the socket:

- **Automatic mode:** Netty continuously maintains reading across I/O cycles according to the `AUTO_READ` policy; the application focuses on handling messages.
- **Manual mode:** The application issues a `read()` request when ready for more work. After the read cycle finishes, the application decides whether to request the next cycle.

When Netty stops reading, network data **does not disappear**: the kernel can still accept incoming bytes into the TCP receive buffer; gradually the TCP receive window can shrink, causing the sender to be throttled by flow control. This is part of backpressure, though not an "instant stop client" switch.

## 3. `AUTO_READ`: Default and Two Modes

`ChannelOption.AUTO_READ` is a `Channel` configuration option. In standard Netty 4.x configurations, the default value is **`true`**.

| Aspect | `AUTO_READ = true` | `AUTO_READ = false` |
| --- | --- | --- |
| Read decision | Netty keeps requesting reads per transport policy | Application must explicitly call `read()` to continue |
| When Channel becomes active | Can read automatically when data is ready | Needs an initial read request to receive data |
| After `channelReadComplete` | Netty can automatically start the next read cycle | Typically schedules `ctx.read()` when app is ready |
| TCP data in kernel | Kernel operates normally | Kernel may still buffer bytes even while Netty pauses reading |
| Best suited for | Typical interactive protocols, fast processing | Inbound backpressure, in-flight caps, downstream coordination |
| Common mistake | Thinking handlers can block indefinitely | Forgetting to call `read()`, leaving connections "stalled" |

**Do not confuse:** enabling `AUTO_READ` does not mean "read endlessly inside one callback." Netty regulates I/O, caps each read loop via the receive allocator, and services other EventLoop tasks. Disabling `AUTO_READ` also **does not** guarantee no other inbound callbacks are already queued or in the pipeline.

### Initial Configuration

For a TCP server, this is usually set on **child SocketChannels**, not the listening parent:

```java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childOption(ChannelOption.AUTO_READ, false)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new ManualReadHandler());
        }
    });
```

`bossGroup`, `workerGroup`, and `ManualReadHandler` are defined by the application; a complete server example is in Section 8.

Why use `childOption`? The parent `NioServerSocketChannel` needs to keep reading **accept** events to accept new clients. Setting `option(AUTO_READ, false)` on the listening parent without logic to request subsequent accepts can stop the server from accepting connections as expected. For a TCP client using `Bootstrap`, apply `option(ChannelOption.AUTO_READ, false)` for the client Channel itself.

### Switching Modes at Runtime

```java
ChannelConfig config = ctx.channel().config();

config.setAutoRead(false); // Temporarily stop automatically requesting new read cycles.
// ... handle pressure / work limits ...
config.setAutoRead(true);  // Restore automatic reading mode.
```

When switching from `false` to `true`, Netty's configuration mechanism generally triggers a corresponding read request. **You do not need to automatically call an extra `read()` right after `setAutoRead(true)`**; duplicate reads or extra events can occur depending on pipeline/transport.

Calling `setAutoRead(false)` does not cancel messages already in the pipeline, does not abort a currently executing handler, and does not guarantee stopping an in-progress read cycle immediately.

## 4. Three Similar-Sounding APIs with Different Responsibilities

### 4.1. `Channel.read()`: Request Read from Channel End

```java
channel.read();
```

This is a Netty **outbound operation**: it sends a read request through outbound handlers in the pipeline, ultimately reaching the transport. It **does not return a `ByteBuf` or byte count** and does not block like `InputStream.read()`. Results arrive asynchronously via inbound events like `channelRead` and `channelReadComplete`.

`Channel.read()` enters the pipeline from the **TAIL**, so it passes through `ChannelOutboundHandler`s implementing `read(...)`.

### 4.2. `ChannelHandlerContext.read()`: Request Read from Handler Position

```java
ctx.read();
```

`ctx.read()` also initiates an outbound read, yet begins propagating the event from **ahead of the current context** toward the HEAD of the pipeline. When inside the last inbound handler in the pipeline, this is usually the natural way to request the next read cycle.

If an outbound handler lies **after** the current context, `ctx.read()` will skip it, whereas `channel.read()` starts from the TAIL. This detail matters when the pipeline places read-control or metrics handlers at different positions.

### 4.3. `channelRead(...)` Is the *Data-Receiving* Callback

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Inbound message from transport/decoder.
    ctx.fireChannelRead(msg);
}
```

`channelRead` is an **inbound** event delivering data/messages to process, not a request to "read more." If a handler consumes a `ByteBuf` without forwarding, it must follow ownership/release rules. If merely observing, forward with `fireChannelRead(msg)`.

| Name | Direction | Meaning |
| --- | --- | --- |
| `Channel.read()` | Outbound from TAIL -> HEAD | Asks Channel to perform an asynchronous read |
| `ChannelHandlerContext.read()` | Outbound from before context -> HEAD | Asks to read starting from handler's position |
| `ChannelInboundHandler.channelRead(...)` | Inbound from HEAD -> TAIL | Processes a message received by Netty |
| `ChannelInboundHandler.channelReadComplete(...)` | Inbound from HEAD -> TAIL | End of a read cycle; time to consider flushing or requesting next read |

## 5. Manual Read Lifecycle on a Channel

With `AUTO_READ = false`, a common pattern is:

```mermaid
sequenceDiagram
    participant K as Kernel TCP socket
    participant E as Netty EventLoop
    participant H as Application handler

    K-->>E: Child Channel registered / becomes active
    E->>H: channelActive
    H->>E: ctx.read() requests first read
    Note over E,K: Waits for readiness if no bytes yet
    K-->>E: Readable data arrives
    E->>H: channelRead(msg1)
    E->>H: channelRead(msg2) if in same batch
    E->>H: channelReadComplete
    H->>H: Finish short processing / flush
    H->>E: ctx.read() for next cycle
    Note over E,H: When paused, do not call read again until ready
```

Key callbacks:

- `channelActive`: Channel transitions to active; for a TCP child this is typically when the connection is ready to exchange data. It is a convenient place to request the initial read when autoRead is off.
- `channelRead` or `channelRead0`: receives inbound messages. On pipelines with a frame decoder, one message typically corresponds to one decoded frame.
- `channelReadComplete`: current read cycle finishes. Can flush `write`-queued replies and decide when to call `read()` next.
- `channelInactive`: connection is no longer active. Stop requesting reads; cancel session-bound tasks/timeouts and handle buffers still owned by the application.
- `exceptionCaught`: pipeline errors delivered to the handler. Have policies for logging, releasing, closing the connection, or sending error responses depending on context.

**Key point:** A single `ctx.read()` normally triggers **one transport-managed read cycle/pass**, not "one ByteBuf," "one message," or "one business request." The count of `channelRead` callbacks in a cycle depends on available data, receive allocator limits, decoders, and transport. A decoder can emit multiple messages from **the exact same `ByteBuf`**.

### Why Consider Requesting the Next Read in `channelReadComplete`?

In a simple handler, you can do:

```java
@Override
public void channelReadComplete(ChannelHandlerContext ctx) {
    if (ctx.channel().isActive()) {
        ctx.read(); // Request next read cycle if continuing.
    }
    ctx.fireChannelReadComplete();
}
```

Compared to calling `read()` for every single received message, this avoids issuing multiple read requests inside one inbound batch and aligns directly with transport-managed read boundaries.

There is no rule that you must *always* read more here: if waiting on asynchronous processing or out of quota, wait until the consumer is ready before requesting the next read.

## 6. What Happens If You Forget the Initial Read Request?

Suppose:

```java
.childOption(ChannelOption.AUTO_READ, false)
.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(new MyHandler());
    }
});
```

And `MyHandler` only overrides `channelRead` without **calling `read()` anywhere**.

Likely outcome:

1. Server still binds, accepts, and children become active normally.
2. Client connects and sends TCP data.
3. Bytes may already be sitting in the kernel receive buffer.
4. Netty's child Channel **never automatically asks to read** because `AUTO_READ` is off.
5. Business handler receives no messages; client waits for a response until timeout.

This is not necessarily a network or codec bug. Check first: **has anyone called `channel.read()`/`ctx.read()` for the child?**

Common places to issue the initial read include:

- `channelActive` of the child handler;
- after the TLS handshake completes or after a protocol session activation step (if pipeline/TLS is still permitted to progress);
- a callback restoring quota / receiving processing permission from upstream;
- a controller running on the Channel's owning executor.

If the Channel is not active yet, do not assume `read()` will immediately read bytes. For a client `Bootstrap` using manual mode, start only once connected per the appropriate lifecycle.

## 7. Why `AUTO_READ=false` Is Not "Read Exactly One Message per Request"

Suppose a TCP protocol uses newline delimiters:

```text
Client sends: "one\ntwo\nthree\n"
```

When a single transport read grabs the entire string, `LineBasedFrameDecoder` can produce **three messages**: `"one"`, `"two"`, `"three"`. This remains true even when the application called `read()` exactly once.

In the opposite case, the client sends only `"lo"` without `\n`. The transport can read two bytes, yet **the framing decoder emits no message**. If the application only accepts `String` after the decoder, `channelRead0` does not run, even though a transport read cycle occurred.

| Network event | What can Netty transport read? | What does the line decoder emit? |
| --- | --- | --- |
| One pass receives `"a\nb\n"` | One or more `ByteBuf`s | Two messages: `a`, `b` |
| Two passes receive `"HE"`, `"LLO\n"` | `ByteBuf` fragments | One message `HELLO` when line completes |
| One pass receives only part of length-prefix header | `ByteBuf` containing partial header | Emits no message until full frame arrives |
| One pass drains socket when temporarily non-readable | May produce no new message | Application needs a mechanism to read again at the right time |

Therefore:

- `AUTO_READ=false` is **Channel I/O request control**, not a mechanism to limit post-decode message counts.
- To limit in-flight requests, you must keep an **application-level quota/in-flight counter**.
- Already-decoded messages may still be pending or running in the same read loop when you turn autoRead off.
- An application that only calls `read()` after a request finishes while forgetting incomplete frames can **cause a self-inflicted deadlock**: the decoder needs more bytes to finish the request, while the application waits for a request that does not exist yet.

**Nuance to understand accurately:** Certain stateful Netty decoders, such as subclasses of `ByteToMessageDecoder`, may automatically request another read in certain situations when failing to decode a message under `AUTO_READ=false`. This is auxiliary behavior of specific decoders, **not** a guarantee that every handler, codec, or multi-phase protocol will make progress on its own when the application stops reading. Backpressure design must still handle insufficient bytes to complete a frame.

The right approach is separating **reading enough bytes to form a frame** from **having capacity to process more frames**.

## 8. Complete Example: On-Demand Reading TCP Echo Server

The Java code below uses **Netty 4.x** APIs to implement a manual-reading TCP server. The protocol uses UTF-8 lines ending in `\n`; responses are `ACK: <content>\n`. The server installs a dedicated pipeline for each child SocketChannel without changing the parent's accept policy.

Place the example in `ManualReadEchoServer.java` inside a project with the corresponding Netty dependency declared.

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

public final class ManualReadEchoServer {
    private static final int PORT = 9000;
    private static final int MAX_FRAME_LENGTH = 8192;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                // Parent stays auto-read to continue accepting clients.
                .option(ChannelOption.SO_BACKLOG, 128)
                // Only child TCP Channels read on demand.
                .childOption(ChannelOption.AUTO_READ, false)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        configureChildPipeline(ch);
                    }
                });

            Channel server = bootstrap.bind(PORT).sync().channel();
            System.out.println("Manual-read TCP server on :" + PORT);
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    // Create fresh handlers per connection; do not share stateful decoders.
    static void configureChildPipeline(Channel channel) {
        channel.pipeline()
            .addLast("frame",
                new LineBasedFrameDecoder(MAX_FRAME_LENGTH))
            .addLast("decode",
                new StringDecoder(StandardCharsets.UTF_8))
            .addLast("encode",
                new StringEncoder(StandardCharsets.UTF_8))
            .addLast("echo", new ManualReadHandler());
    }

    public static final class ManualReadHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            // With AUTO_READ=false, explicitly request the first read cycle.
            ctx.fireChannelActive();
            ctx.read();
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            // One read cycle may produce multiple lines; write each response.
            ctx.write("ACK: " + line + "\n")
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void channelReadComplete(ChannelHandlerContext ctx) {
            // Coalesce responses from the read cycle and flush once.
            ctx.flush();

            // Echo is fast, so ready to request the next cycle.
            if (ctx.channel().isActive()) {
                ctx.read();
            }

            ctx.fireChannelReadComplete();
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

### Lifecycle Analysis of the Example

1. `ServerBootstrap.bind(PORT)` creates the listening parent Channel; the parent retains the default read policy to accept connections.
2. `childOption(ChannelOption.AUTO_READ, false)` applies to accepted child SocketChannels.
3. `ChannelInitializer` invokes `configureChildPipeline`, creating dedicated codecs/handlers per connection.
4. When a child becomes active, `ManualReadHandler.channelActive` calls `ctx.read()` to request **the first read cycle**.
5. Netty transport reads bytes asynchronously; `LineBasedFrameDecoder` can hold incomplete lines or emit multiple lines in one pass.
6. `StringDecoder` passes each complete line as a `String` into `channelRead0`; the handler calls `ctx.write(...)` to queue responses.
7. `channelReadComplete` flushes all queued responses and calls `ctx.read()` for **the next read cycle**. This is the example's simple throttling decision, imposing no in-flight request limit.
8. `StringEncoder` must sit **before** `ManualReadHandler` in the pipeline because outbound `ctx.write` searches outbound handlers backward from the current context.
9. `bind(...).sync()` and `closeFuture().sync()` appear only in `main`, never blocking EventLoop callbacks; after the server stops, both EventLoopGroups shut down.

**Important:** This example demonstrates how to manually trigger reads, **not how to limit to exactly one request at a time**. Because the handler processes very quickly, it immediately requests the next cycle. To throttle traffic when downstream is slow, use the pause/resume policy in Sections 9–11.

### Trying with a TCP Client

Connect to port 9000 using a line-based TCP client, such as netcat:

```text
Client input:  ping<newline>
Server reply:  ACK: ping<newline>

Client input:  hello<newline>
Server reply:  ACK: hello<newline>
```

You must send an **actual newline character**. If the client sends `ping` without a newline, `LineBasedFrameDecoder` has not emitted a message yet, so the server sends no response; this is correct framing behavior, not an `AUTO_READ` bug.

## 9. On-Demand Reading to Bound In-Flight Work During Async Processing

A more realistic scenario is a server receiving requests and calling a slow database/HTTP client or business service. You cannot block the EventLoop waiting on `Future.get()` or `Thread.sleep()`; instead:

1. Decode enough of the frame to identify a request.
2. Check and **acquire a permit / in-flight quota** before dispatching work to workers.
3. Do not request a new read cycle if the quota is exhausted.
4. Workers process outside the EventLoop and return results via asynchronous callbacks.
5. The callback dispatches work back to the **executor owning the Channel/handler state**; verify the connection is still active, complete the response, and release the permit.
6. Once the previous read cycle has ended and quota is available, request the next `ctx.read()`.

```mermaid
flowchart TB
    A["channelRead: decoder produced request"] --> B["Increment in-flight, submit task"]
    B --> C["channelReadComplete: check quota"]
    C -->|Quota available| D["ctx.read() for next cycle"]
    C -->|Quota exhausted| E["Do not call read: pause inbound"]
    B --> W["Business executor processes asynchronously"]
    W --> F["Post result back to Channel owner executor"]
    F --> G["Decrement in-flight, check connection"]
    G --> H{"Previous cycle ended and quota available?"}
    H -->|Yes| D
    H -->|No| E
```

### 9.1. Managing State on the Right Executor

For a default handler without a custom `EventExecutorGroup`, `ctx.executor()` is normally the Channel's EventLoop. If using a custom group, the handler's executor **may differ** from `channel.eventLoop()`. To protect handler state via thread confinement, execute state updates on the executor **actually running that handler's callbacks**.

Illustrative **pseudocode** of handler logic:

```java
// Per-Channel fields: int inFlight; boolean batchEnded;
// int maxInFlight;
// Variables and helper functions must be defined; all fields mutated only on owner executor.

@Override
protected void channelRead0(ChannelHandlerContext ctx, Request request) {
    inFlight++;

    try {
        workerPool.execute(() -> {
            Result result = processBlocking(request);

            ctx.executor().execute(() -> {
                try {
                    if (ctx.channel().isActive()) {
                        ctx.writeAndFlush(encode(result));
                    }
                } finally {
                    inFlight--;
                    resumeReadIfAllowed(ctx);
                }
            });
        });
    } catch (RejectedExecutionException e) {
        inFlight--;
        rejectOverloadedRequest(ctx);
    }
}

@Override
public void channelReadComplete(ChannelHandlerContext ctx) {
    batchEnded = true;
    resumeReadIfAllowed(ctx);
    ctx.fireChannelReadComplete();
}

// Idea: only request a new cycle when no read is already pending,
// the previous cycle has ended, Channel is active, and under quota.
private void resumeReadIfAllowed(ChannelHandlerContext ctx) {
    if (batchEnded && inFlight < maxInFlight
            && ctx.channel().isActive()) {
        batchEnded = false;
        ctx.read();
    }
}
```

This is **pseudocode**, not a complete class. `batchEnded` only flips from `false` to `true` when receiving `channelReadComplete` for the active cycle; after requesting the next cycle, it resets to `false`. You must fully implement branches where the worker throws an exception (must still decrement `inFlight`), the executor rejects the completion task, timeouts, Channel closing, and buffer ownership. The snippet only illustrates the **in-flight quota** idea, not a production-ready state machine to copy verbatim.

**Major trap:** If one transport read cycle emits multiple requests at once, `inFlight` can **exceed the chosen threshold before you have a chance to stop reading**. For a hard cap, check at every message and decide whether to reject, hold in a **bounded** queue, or temporarily halt downstream forwarding at the decoder/application layer. `AUTO_READ` is only one piece of backpressure.

### 9.2. The "One Request at a Time" Choice

If a protocol requires strict sequential processing, you can finish one request before accepting another, while keeping in mind:

- A TCP read can still deliver **multiple frames at once** into the pipeline.
- Never drop already-decoded frames due to exhausted quota without a handling policy.
- Distinguish bytes accumulated in the decoder from requests dispatched to business logic.
- Waiting until "the request finishes processing" before reading more can deadlock multi-phase protocols or incomplete requests.
- One slow request can cause **head-of-line blocking** for subsequent requests.

In such cases, a **bounded serial request queue** or request IDs/multiplexing is often better than trying to force "one `read()` = one request."

## 10. `AUTO_READ` and Backpressure: Two Directions to Distinguish

**Inbound pressure** occurs when incoming data/requests arrive faster than processing capacity. **Outbound pressure** occurs when the application produces replies faster than the transport/peer can send and receive them. The two are related yet measured at **different queues**.

| Signal / setting | Affected layer | Meaning |
| --- | --- | --- |
| `ChannelOption.AUTO_READ` | Channel inbound read policy | Whether reads are automatically requested from transport |
| `channel.read()` / `ctx.read()` | Asynchronous read request | Allows performing a read cycle when the app wants |
| `Channel.isWritable()` | Netty outbound writability | Signal for whether producers can/should continue writing |
| `WRITE_BUFFER_WATER_MARK` | Channel pending outbound bytes | Netty's high/low watermarks, **not** socket send buffer |
| `SO_RCVBUF` | TCP kernel receive buffer | Kernel buffers bytes waiting for app reads |
| `SO_SNDBUF` | TCP kernel send buffer | Kernel buffers outbound bytes and related TCP state |
| Business executor queue limit | Application layer | Caps number of pending work requests |

A design can temporarily turn off `AUTO_READ` when a client/sink is slow, then turn it back on when outbound becomes writable:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean writable = ctx.channel().isWritable();

    if (writable) {
        ctx.channel().config().setAutoRead(true);
    } else {
        ctx.channel().config().setAutoRead(false);
    }

    ctx.fireChannelWritabilityChanged();
}
```

**This is an illustrative pattern for Channels using automatic read mode**; do not paste it mechanically into the **manual-read** handler in Section 8. In manual-read mode, continue controlling via **conditional `read()`** calls rather than constantly toggling `setAutoRead(true/false)`.

### Important Caveats

1. `isWritable()==false` indicates **Netty outbound pressure**; it does not necessarily mean the receive side must stop. Reads and writes may serve two independent business flows.
2. Stopping reads solely because outbound is congested can **deadlock the protocol** if the peer needs to send a new control message/ACK to release state.
3. `channelWritabilityChanged` may fire while the application is still waiting for a business permit; coordinate **multiple conditions** (quota, in-flight count, Channel state, writability) before resuming.
4. Watermarks do not bound other queues. If a worker pool keeps accepting unbounded tasks, throttling reads later may be too late.
5. In manual-read mode, avoid repeatedly calling `read()` while `isWritable()==false`; yet do not forget the resume signal once the Channel becomes writable again.
6. For interactive protocols, **controlled slowing** is usually better than freezing all reads; a small allowance for control messages may be necessary.

## 11. How Does Reading Less Affect TCP Flow Control?

For TCP, the receiver's kernel advertises a **receive window** to the sender. When the Netty application stops reading:

```mermaid
flowchart TB
    A["App is slow / quota exhausted"] --> B["Netty stops requesting further reads"]
    B --> C["Kernel receive buffer keeps newly arriving bytes"]
    C --> D["TCP advertised receive window may shrink"]
    D --> E["Peer is limited on unacknowledged bytes in flight"]
    E --> F["Peer's send buffer / queue may fill up"]
    F --> G["Backpressure propagates back to producer"]
```

This process does not happen instantaneously; the kernel can still read, ACK, and buffer data up to OS limits. If the client has already sent many bytes, the application may still receive additional buffered messages before reading halts completely.

Distinguish:

- **TCP flow control:** protects the receiver kernel's buffering capacity.
- **TCP congestion control:** protects the network path from congestion based on network signals.
- **Netty `AUTO_READ`:** controls whether the application asks the transport to keep reading.
- **Business backpressure:** limits the requests/tasks/resources the program accepts.

**Do not treat `AUTO_READ=false` as a complete anti-DDoS tool.** It does not replace max frame limits, rate limits, authentication, connection limits, socket timeouts, or overall memory control.

## 12. Thread Safety and ByteBuf Management When Resuming Reads

### 12.1. Operating on a Channel from Another Thread

Netty's Channel APIs are designed for asynchronous usage; to protect Channel-specific handler state, dispatch the resume decision back to the appropriate executor:

```java
void onBusinessCapacityAvailable(ChannelHandlerContext ctx) {
    ctx.executor().execute(() -> {
        if (!ctx.channel().isActive()) {
            return;
        }

        // Assume quota/flags are owned by this executor.
        if (hasCapacity() && shouldRequestAnotherBatch()) {
            ctx.read();
        }
    });
}
```

`hasCapacity()` and `shouldRequestAnotherBatch()` are application-defined functions. **Never use `EventLoopGroup.next()` to arbitrarily pick another EventLoop** for state that already has an owning Channel executor.

`ctx.executor()` usually equals `channel.eventLoop()` for ordinary handlers, though it can differ if the pipeline binds a handler to a separate `EventExecutorGroup`. Choose whichever executor genuinely owns the mutable state.

### 12.2. Managing ByteBuf Lifecycle

Netty typically uses **reference-counted** `ByteBuf`s. Turning autoRead off/on does not release buffers already owned by the application:

- A handler receiving and **consuming** a `ByteBuf` without forwarding must release it when finished.
- A handler forwarding via `ctx.fireChannelRead(msg)` transfers ownership downstream; do not release prematurely.
- `SimpleChannelInboundHandler<ByteBuf>` auto-releases consumed messages after `channelRead0` by default; do not keep the buffer for a worker past the callback without copying or properly `retain`ing it.
- Decoders like `ByteToMessageDecoder` may accumulate bytes not yet forming a frame. Pausing reads leaves the partial frame **unfinished**, requiring size limits and timeouts.
- When the Channel closes or a worker is canceled, release all application-owned ByteBufs; do not "wait for the next read" to free already-accumulated resources.

Example copying data before handing off to a worker:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    byte[] payload = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), payload);

    // Data is independent of the ByteBuf auto-released after callback.
    try {
        businessExecutor.execute(() -> process(payload));
    } catch (RejectedExecutionException overloaded) {
        rejectRequest(ctx);
    }
}
```

The snippet assumes `businessExecutor`, `process`, and `rejectRequest` are defined by the application. If using mutable `byte[]`, also enforce rules against concurrent modification across threads.

**Never call blocking APIs such as `Future.get()`, `Thread.sleep()`, synchronous JDBC, or `ChannelFuture.sync()` on an EventLoop.** They stall the EventLoop instead of scaling across many connections.

## 13. TLS, UDP, and Special Conditions

### TLS Handshake and `SslHandler`

If a child pipeline uses TLS, `SslHandler` normally precedes application frame decoders. The handshake needs read/write passes and can happen before application logic is permitted to process data:

```text
TCP bytes → SslHandler → application frame decoder → business handler
business response → encoder → SslHandler → TCP transport
```

Enabling `AUTO_READ=false` and only requesting reads after "an application message arrives" is dangerous: the handshake may still be incomplete, so **no message can arrive** to trigger the next read.

When using TLS:

- Allow the reads needed for the handshake to progress, or drive resume via appropriate TLS state events.
- Use events such as `SslHandshakeCompletionEvent` to know handshake success/failure before permitting commands requiring a secure session.
- Recognize that `SslHandler`/transport may need to trigger extra internal reads; never assume one manual read equals one TLS record.
- Configure handshake timeouts, certificate/cipher policies, and cleanup on handshake failure.
- Never treat TCP `channelActive` as meaning the TLS handshake succeeded.

### UDP and DatagramChannel

UDP also has a socket receive buffer and read-request policy, yet data arrives as **datagrams** rather than a TCP byte stream. Netty typically uses `DatagramChannel` and `DatagramPacket` containing payload plus sender/recipient addresses.

Differences to remember:

- Each datagram has its own boundary; do not apply "one TCP read = one message" assumptions.
- UDP lacks an advertised TCP receive window, retransmissions, and TCP-style flow control.
- If Netty stops reading while datagrams keep arriving and the kernel receive buffer fills up, **packets can be dropped**, rather than held and retransmitted by TCP.
- Measure packet loss/drops and build pacing, retransmissions, or application-level reliability if required.

### Half-Close and Lifecycle

TCP can close **in one direction** (half-close) in certain scenarios. `ALLOW_HALF_CLOSURE` and `ChannelInputShutdownEvent` govern these cases depending on Channel/transport. Do not assume every "input ended" event means all outbound activity has ceased.

Manual-read policies must cleanly handle EOF, timeouts, `channelInactive`, and protocol errors; do not let tasks waiting for capacity linger forever after the connection terminates.

## 14. Testing Logic with EmbeddedChannel

`EmbeddedChannel` is useful for verifying decoders/handlers and checking that handlers emit outbound `read()` calls by design, **without real TCP sockets**. Example reusing `ManualReadHandler` from Section 8, adding an outbound spy handler to count read requests.

Netty 4.x + JUnit Jupiter:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

class ManualReadEchoServerTest {
    @Test
    void fragmentsAreDecodedAndHandlerRequestsFurtherRead() {
        AtomicInteger readRequests = new AtomicInteger();

        // Place spy ahead of the handler calling ctx.read().
        ChannelDuplexHandler readSpy = new ChannelDuplexHandler() {
            @Override
            public void read(ChannelHandlerContext ctx) {
                readRequests.incrementAndGet();
                ctx.read(); // Forward outbound read.
            }
        };

        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(8192),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            readSpy,
            new ManualReadEchoServer.ManualReadHandler()
        );

        try {
            ch.config().setAutoRead(false);
            int before = readRequests.get();

            // Fragment lacks newline, so no response yet.
            ch.writeInbound(Unpooled.copiedBuffer(
                "he", StandardCharsets.UTF_8));
            assertNull(ch.readOutbound());

            // Newline arrives; frame decoder emits String to business handler.
            ch.writeInbound(Unpooled.copiedBuffer(
                "llo\n", StandardCharsets.UTF_8));

            ByteBuf response = ch.readOutbound();
            try {
                assertNotNull(response);
                assertEquals("ACK: hello\n",
                    response.toString(StandardCharsets.UTF_8));
            } finally {
                if (response != null) {
                    response.release();
                }
            }

            // Verify handler requested further read through outbound pipeline.
            assertTrue(readRequests.get() > before);
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

### What This Test Verifies

1. The decoder accumulates `"he"` and `"llo\n"` into a single line `"hello"`.
2. The handler replies properly through `StringEncoder`.
3. The handler emits at least one outbound `read()` during processing; `readSpy` records the invocation.
4. The test releases the `ByteBuf` retrieved from `readOutbound()` and cleans up the pipeline.

### What This Test Does **Not** Prove

- Does not prove the kernel only reads when `AUTO_READ=false`, because `EmbeddedChannel.writeInbound(...)` **injects events directly** into the pipeline.
- Does not fully simulate NIO `Selector`, epoll/kqueue, receive windows, TCP send/receive buffers, or real client rates.
- Does not automatically measure syscall counts, bytes per read loop, or real EventLoop latency.
- Does not verify TLS handshakes or end-to-end backpressure on real sockets.

To verify manual reads genuinely defer socket receives, you need an **integration test** with a real TCP server and client.

## 15. Integration Testing: Confirming With and Without Read Requests

A worthwhile test uses a Netty server with child `AUTO_READ=false` and a handler that can **toggle read requests on signal**. Plan:

1. Bind the TCP server to port `0` so the kernel picks an available port, retrieving the actual address via `serverChannel.localAddress()`.
2. Accept a client without **calling `read()` yet** on the child; use a test synchronization primitive to know the child is active.
3. Client sends `"first\n"`.
4. Confirm the application handler **has not received** the message within a reasonably timed check window. This is a controlled asynchronous check without `Thread.sleep` on the EventLoop.
5. From the control path, submit `child.eventLoop().execute(child::read)`. Then confirm the handler receives `first`.
6. Send `"second\n"` without issuing another read request; confirm no new inbound callbacks arrive beyond data already part of the earlier read cycle.
7. Issue a second read request and confirm the handler receives `second`; account for kernel buffering and transport batching.
8. Close client/child/parent, shut down EventLoopGroups, clean up timeouts, and avoid hanging tests.

**Do not write a brittle assertion expecting "exact one `channelRead` per `read()`."** One read can produce multiple callbacks and multiple messages. Tests should assert **control over read progression** rather than a 1:1 ratio.

For production applications, collect independent metrics for **read requests, complete messages, in-flight requests, worker queues, pending outbound bytes, and handler duration**. Observe those metrics together when tuning autoRead.

## 16. Diagnosing "Stalled" Connections or Memory Growth

| Symptom | Likely cause | Check / solution |
| --- | --- | --- |
| Child active yet no messages arrive | `AUTO_READ=false` and no one called `read()` | Issue/log read request in `channelActive` or control path |
| Bytes arrive yet decoder emits no message | Frame lacks delimiter/length | Send complete frame, inspect decoder, do not stop reading waiting on incomplete message |
| One `read()` produces multiple requests | One cycle carried multiple ByteBufs/frames | Enforce in-flight/message limits; never assume 1:1 |
| After first request finishes, second never arrives | Forgot to resume after `channelReadComplete` or completion | Establish next-read trigger path with proper state |
| Paused yet still receiving a few messages | Inbound already entered pipeline or cycle in flight | Enforce quota check at message boundary |
| Calling `setAutoRead(true)` yet throughput stays low | Bottleneck in downstream, kernel, network, or worker pool | Inspect queues, RTT, `isWritable()`, CPU, and GC |
| Many connections slow together | Blocking EventLoop or saturated executor | Bounded offload; eliminate blocking callbacks |
| Direct memory grows | ByteBuf leak or decoder/queue accumulating buffers | Frame limits, leak detection, reference-count audit |
| TLS handshake makes no progress | Reads paused while handshake still needs bytes | Ensure read mechanism permits TLS/handshake |
| UDP drops packets while paused | UDP receive buffer full, no TCP flow control | Slow producers, increase processing, measure drops |
| Deadlock when pausing reads on `isWritable` | Protocol needs inbound control messages to progress | Separate control/data planes or reserve read capacity |
| Calling `read()` from worker while mutating handler state concurrently | Thread confinement broken | Dispatch state logic back to owning executor |

### Useful Measurements

- **Inbound:** bytes/s, frames/messages/s, max frame size, decoder exceptions, read requests, paused connections.
- **Business:** per-Channel in-flight requests, queue length and time-in-queue, rejected tasks, p95/p99 processing latency.
- **Outbound:** `channel.isWritable()`, writability changes, pending bytes, write failures, peer read rate.
- **Kernel TCP:** receive/send queues, receive window, retransmissions, and RTT if OS exposes them.
- **Memory:** heap, direct memory, pooled allocator usage, `ByteBuf` leaks; distinguish decoder accumulation from business queues.
- **Lifecycle:** connection active/inactive, timeouts, TLS handshake status, resume reasons, and autoRead mode switches.

Never log every byte or every `read()` synchronously on the EventLoop under heavy load; lightweight instrumentation and metric aggregation are far better.

## 17. Mistakes to Avoid

1. **"`AUTO_READ=false` turns off the whole network."** No: the kernel can still receive/buffer bytes; messages already in the pipeline still exist.
2. **"Calling `read()` returns data immediately."** No: it is an asynchronous I/O request, returning neither a `ByteBuf` nor byte counts.
3. **"One `read()` produces exactly one `channelRead`."** No: transport and decoders can emit multiple callbacks/messages.
4. **"One `channelRead` means one TCP request."** No: TCP is a byte stream; proper framing is required.
5. **"Turning autoRead off requires no initial read call."** No: the application can stall even after the socket receives bytes.
6. **"`ctx.read()` and `channel.read()` always pass through the same outbound handlers."** No: they start from different points in the pipeline.
7. **"Pausing reads after each request strictly limits in-flight requests to one."** No: message-level quotas and handling decoder-emitted messages are required.
8. **"Always wait for the business request to complete before reading more, even for partial frames."** Can deadlock because not enough bytes exist to form the request.
9. **"`isWritable()` is equivalent to `AUTO_READ`."** No: one signals write pressure, the other controls reads.
10. **"Stopping reads whenever outbound is congested is always safe."** Can break protocol progress if inbound traffic is required to advance.
11. **"Keeping `ByteBuf` past the callback is fine since reads are paused."** No: reference counting/ownership is independent of autoRead mode.
12. **"EmbeddedChannel tests prove TCP flow control works."** No: real socket integration tests are needed.
13. **"Toggling autoRead solves unbounded business queues."** No: queues/in-flight/rates must be bounded at the application layer.
14. **"With TLS, manual read control works identically to plaintext TCP."** No: handshakes and `SslHandler` internals need compatible read policies.

## 18. Practice Exercises and Self-Check Questions

### Exercise A — Fill Out the Manual-Read Timeline

Draw the timeline when a client sends `"PING\n"` to `ManualReadEchoServer`, including at least:

- `channelActive`;
- the first `ctx.read()`;
- `LineBasedFrameDecoder` emitting a frame;
- `channelRead0("PING")`;
- `ctx.write("ACK: PING\n")`;
- `channelReadComplete`, `ctx.flush()`, and requesting the next read.

Explain why the same workflow still works if the client splits `"PI"` and `"NG\n"` across two TCP writes.

### Exercise B — Experiment with Auto and Manual Modes

Create two echo server variants: one with `AUTO_READ=true`, one with `false` and `ctx.read()` inside `channelReadComplete`. Run multiple TCP clients in a test environment; observe:

- Completed message count, throughput, and latency.
- Number of read requests issued by application logic.
- CPU/EventLoop delay and memory footprint.
- Differences when a client sends multiple lines in a single TCP write.

Do not conclude manual is always faster than auto; they serve different throttling policies.

### Exercise C — Limit Business In-Flight Work

Simulate a slow processing service with a bounded executor. Enforce at most `N` in-flight requests per Channel. When permits are exhausted, stop requesting new read cycles. Add a direct check inside `channelRead0` to guard against one batch carrying more than `N` messages. When a job finishes, post completion to the state-owning executor and resume reading.

Extend tests to ensure permits/ByteBufs are returned on worker rejection, timeout, or client disconnect.

### Exercise D — Combine Manual Read with TLS

Place `SslHandler` ahead of the decoder. Allow the business handler to process messages only after a successful handshake; still ensure inbound bytes needed for the handshake are read. Test normal TLS connections, clients sending invalid handshakes, and timeouts. Explain why waiting for an application frame before calling `read()` can hang.

### Exercise E — Test UDP

Use a UDP `DatagramChannel` with an intentional read policy. Generate datagram load in a test environment and observe packet drops when the consumer cannot read fast enough. Explain why the outcome differs from TCP when the kernel receive buffer fills up.

### Review Questions

1. What does default `ChannelOption.AUTO_READ` mean for a Netty TCP child?
2. Does `Channel.read()` return bytes? Why is it considered an outbound event?
3. Where does `ctx.read()` start processing compared to `channel.read()`?
4. When `AUTO_READ=false`, in which callback is the initial read request typically placed?
5. Why is `channelReadComplete` suitable for deciding on the next read cycle?
6. Can multiple frames arrive from a single read request? How must in-flight work be bounded?
7. Why does the kernel continue buffering bytes when Netty pauses reading?
8. On which traffic directions do `isWritable` and `AUTO_READ` differ?
9. Why can you not guarantee one-request-at-a-time using autoRead alone?
10. Why should callbacks from a business worker dispatch resume decisions back to the executor owning Channel/handler state?
11. Why must a handler manage `ByteBuf` ownership even when reading is paused?
12. What parts can `EmbeddedChannel` test, and where can it not test TCP readiness/flow control?

## 19. Takeaways

**`AUTO_READ=true`** lets Netty automatically maintain reads per transport mechanics; **`AUTO_READ=false`** lets the application decide when to request reads via `Channel.read()` or `ctx.read()`. This is **asynchronous batch-level read control**, not blocking reads, does not correspond 1:1 to messages, and does not immediately stop the kernel from receiving data. When using manual reads, request the first pass at the proper point in the Channel lifecycle, decide subsequent passes at appropriate times like `channelReadComplete` or when business capacity frees up, and control frame sizes, in-flight quotas, queues, `ByteBuf` ownership, and outbound backpressure. Pay special attention to TLS handshakes, TCP flow control, UDP packet drops, and integration tests using real sockets.

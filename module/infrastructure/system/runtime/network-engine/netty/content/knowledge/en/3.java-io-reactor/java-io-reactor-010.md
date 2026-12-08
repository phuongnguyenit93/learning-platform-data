# Reading Thread-Flow Diagrams for a Single Connection

Network server diagrams often contain boxes labeled **main**, **boss**, **worker**, **Channel**, **pipeline**, **handler**, and **executor**. A common mistake is thinking each box corresponds to its own thread, or that every connection needs a dedicated thread. In the Reactor model of Java NIO and Netty, one I/O thread can serve many connections, while handlers are event-processing steps running on the assigned thread.

This lesson belongs to the **Java I/O and Reactor** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module, supporting the goal of building asynchronous clients/servers with Netty. Reading diagrams accurately helps you place `EventLoop`, `Channel`, pipelines, and TCP/UDP codecs in their proper roles; recognize `ByteBuf` handoff boundaries, reference counting, backpressure, TLS, and `EmbeddedChannel` testing; and above all **avoid blocking the event loop**.

## 1. What Should You Be Able to Read After This Lesson?

After this lesson, you will be able to:

1. Separate **data-flow diagrams** from **execution-thread diagrams** and **I/O-event diagrams**.
2. Explain which thread typically handles server startup, accept, TCP data handling, codecs, business handlers, and write callbacks.
3. Annotate handoff arrows from boss to worker, from worker to business executor, and from executor back to the Channel.
4. Trace a connection using **Channel ID** and **thread name**, without inferring thread counts from handler counts or socket counts.
5. Identify callbacks that are dangerous to block; explain why one slow Channel can stall other Channels sharing the same EventLoop.
6. Distinguish receiving a complete frame, finishing business processing, completing transport writes, and client processing acknowledgments.

Recommended prerequisites: Java threads and executors, TCP as a byte stream, Java NIO `Selector`, `SocketChannel`, and non-blocking I/O concepts.

## 2. Conventions for Reading Boxes and Arrows

| Diagram component | Role | Is it a thread? |
| --- | --- | --- |
| `main` | Initializes configuration, binds, waits on server lifecycle and shutdown | **Yes**, but does not run every request |
| `NioEventLoopGroup` boss | EventLoop group handling server socket and accept | **Group** of EventLoops; each EventLoop has a thread |
| `NioEventLoopGroup` worker | EventLoop group serving accepted TCP connections | **Group**; many Channels can share one EventLoop |
| `EventLoop` | Runs I/O readiness, callbacks, tasks, and scheduled tasks | Bound to one event-processing thread |
| `NioServerSocketChannel` | Listening socket representing the server's bound port | **No** |
| `NioSocketChannel` | Socket for an accepted TCP connection | **No** |
| `ChannelPipeline` | Chain of handlers attached to a Channel | **No** |
| `ChannelHandler` / `ctx` | Code receiving/forwarding events; handler's position in pipeline | **Not by default** |
| `DefaultEventExecutorGroup` | Executor group that can isolate work from the I/O EventLoop | **Has** execution threads |
| `ChannelFuture` | Object representing the eventual outcome of an I/O operation | **No** |

**Tip for reading diagrams:** For each arrow, ask whether it represents **bytes flowing**, **an event being forwarded**, **a task being scheduled**, or **Channel ownership being handed off**. Not every arrow is a synchronous call between two threads.

## 3. Overall Diagram: main, boss, and worker

Suppose a TCP server uses one boss EventLoop and two worker EventLoops. A client connects to port 9000, sends newline-terminated text, and receives that same text back.

~~~mermaid
flowchart TB
    Main["Main thread<br/>ServerBootstrap / bind"] --> Server["NioServerSocketChannel<br/>server socket"]
    Server --> Accept
    subgraph Boss["Boss EventLoop"]
        Accept["Selector / ACCEPT<br/>accept connections"]
    end
    Accept -->|"register child Channel"| Child["NioSocketChannel<br/>TCP connection"]
    subgraph Workers["Worker EventLoopGroup"]
        W1["Worker EventLoop #1<br/>serves many Channels"]
        W2["Worker EventLoop #2<br/>serves many Channels"]
    end
    Child -. "pick one worker" .-> W1
    Child -. "or the other worker" .-> W2
    W1 --> Pipe["Child Channel's pipeline"]
    W2 --> Pipe
    Pipe --> Frame["Frame decoder"]
    Frame --> Handler["Business handler"]
    Handler --> Encode["Outbound encoder"]
    Encode --> Network["TCP socket / client"]
~~~

The two dashed arrows from child Channel show **two possible assignments**, not that one connection runs concurrently on both workers. In a typical Netty setup, a Channel is registered with **one EventLoop**, processing its own I/O events on that EventLoop. One EventLoop can serve many Channels.

### 3.1. Separating Server Channel from Child Channel

- **Server Channel:** `NioServerSocketChannel` listens for new connections. It does not directly carry individual client requests. Handlers attached with `ServerBootstrap.handler(...)` belong to the server Channel.
- **Child Channel:** `NioSocketChannel` is created after accept and bound to a specific TCP connection. This is where `channelRead`, frame decoding, and application message exchanges occur. Handlers attached with `ServerBootstrap.childHandler(...)` belong to child Channels.

Confusing these two Channel types leads to wrong diagrams for where decoders, TLS, and business logic run. A normal TCP echo application places `LineBasedFrameDecoder` and `StringDecoder` in **the child Channel's pipeline**.

### 3.2. One Worker Serves Many Connections

The table below illustrates **one possible distribution**, not a fixed Netty ordering:

| Client | Channel | Worker EventLoop | Default business handler |
| --- | --- | --- | --- |
| A | `ch-A` | Worker-1 | A's callbacks run on Worker-1 |
| B | `ch-B` | Worker-2 | B's callbacks run on Worker-2 |
| C | `ch-C` | Worker-1 | C's callbacks run on Worker-1 |

If A's handler calls `Thread.sleep(5000)`, Worker-1 stalls, causing **C to potentially be delayed for multiple seconds** even though A and C are separate Channels. B can continue on Worker-2 if other resources remain available. Reactor avoids holding a thread per idle waiting socket, yet it does not erase CPU time consumed by callbacks.

## 4. Reading a Sequence Diagram for One TCP Connection

~~~mermaid
sequenceDiagram
    autonumber
    participant Main as Main thread
    participant Boss as Boss EventLoop
    participant Worker as Worker EventLoop
    participant Pipe as Child pipeline
    participant Client as TCP client
    Main->>Boss: bind(9000) initiated asynchronously
    Boss-->>Main: Bind ChannelFuture completes
    Note over Main: May sync() on main to await bind
    Client->>Boss: TCP connection ready to accept
    Boss->>Boss: Accept, create child Channel
    Boss->>Worker: Enqueue/register child Channel
    Worker->>Pipe: channelRegistered, channelActive
    Client->>Worker: TCP bytes available to read
    Worker->>Pipe: channelRead(ByteBuf) through inbound handlers
    Note over Pipe: Framer waits for full bytes<br/>decoder builds message
    Pipe->>Pipe: Business handler processes
    Pipe->>Worker: writeAndFlush(reply)
    Worker->>Client: Send bytes via transport
    Worker-->>Pipe: Write ChannelFuture completes
    Client->>Worker: Connection closes
    Worker->>Pipe: channelInactive / cleanup
~~~

**Arrows in a sequence diagram denote event relationships**, not a strict 1:1 mapping to one syscall, one TCP packet, one CPU context switch, or one function call. For example, the client may send one line yet the worker may need multiple reads; conversely, one read may contain multiple frames.

| Milestone | Primary responsible thread/object | Accurate interpretation |
| --- | --- | --- |
| **T0: Init** | Main | Creates boss/worker groups and configures `ServerBootstrap`. |
| **T1: Bind** | EventLoop serving server Channel; main may wait | `bind(port)` returns a future. `sync()` on main blocks main to observe bind outcome, not forcing workers to wait on requests. |
| **T2: Accept** | Kernel and boss EventLoop | TCP connection is ready to accept; Netty creates child Channel. |
| **T3: Register child** | Boss hands off to worker | Worker EventLoop registers the Channel and drives that connection's lifecycle and I/O. |
| **T4: Active** | Worker EventLoop | Handlers receive events like `channelRegistered`, `channelActive`. |
| **T5: Read** | Worker EventLoop | Transport reads bytes and emits inbound events into the pipeline. |
| **T6: Decode** | Usually still worker | Frame decoder waits for message boundary; subsequent decoder builds application object. |
| **T7: Business** | Worker by default or separate executor | Handler processes message; heavy/blocking tasks should be intentionally offloaded. |
| **T8: Write** | Outbound pipeline and transport | `writeAndFlush()` requests write and returns a future to observe result. |
| **T9: Close** | Worker and lifecycle handlers | Receives `channelInactive`, releases resources, and cleans up state. |

**Precision when reading diagrams:** Constructors or `handlerAdded` can run at different times/threads than I/O callbacks depending on how handlers are instantiated and registered. Distinguish **creating a handler** from **handling a connection event**; never assume every pipeline-related call always runs on the worker.

## 5. Why Can One EventLoop Handle Many Connections?

### 5.1. Simple Blocking Model

~~~text
Accept thread
    |
    +-- Client A --> Thread A: blocking read() --> parse --> write()
    +-- Client B --> Thread B: blocking read() --> parse --> write()
    +-- Client C --> Thread C: blocking read() --> parse --> write()
~~~

A traditional model may assign a dedicated thread per connection. While `read()` blocks waiting for data, the thread still consumes OS resources.

### 5.2. Reactor Model with Java NIO

Java NIO's `Selector` monitors many non-blocking sockets; `SelectionKey` reports readiness by operation type. An EventLoop processes events and tasks in turns:

~~~text
Worker EventLoop (single thread)
    |
    +-- Selector: Channel A readable --> read A bytes, invoke inbound callbacks
    +-- Task queue: run an enqueued runnable
    +-- Selector: Channel C readable --> read C bytes, invoke inbound callbacks
    +-- Scheduled task: run timer / timeout
    +-- Selector: Channel B writable --> continue flushing bytes
    +-- ... next loop iteration
~~~

Familiar operations:

| Java NIO readiness | Meaning |
| --- | --- |
| `OP_ACCEPT` | Server socket has a connection ready to accept |
| `OP_CONNECT` | Non-blocking connection can complete via `finishConnect()` |
| `OP_READ` | Socket is readable; **does not guarantee** a full request |
| `OP_WRITE` | Socket can accept more outbound data; **does not guarantee** the client received or processed it |

**Readiness is not a business message.** TCP is a byte stream; frames must be split explicitly. If the Client sends `HELLO\n`:

~~~text
read pass 1: "HE"       -> frame decoder buffers, does not emit String yet
read pass 2: "LL"       -> still no newline seen
read pass 3: "O\n"      -> decoder emits message "HELLO"
~~~

A business handler must not run merely because `ByteBuf.readableBytes() > 0`. While a frame is incomplete, the decoder returns control to the EventLoop so it can continue serving other sockets. Using a busy `while` loop or `Thread.sleep()` inside a callback to wait for a full frame both violates I/O readiness principles and stalls Channels sharing the EventLoop.

## 6. Code Example: Observing Threads on a TCP Line-Echo Server

The complete code below uses Netty 4.x, creates **1 boss and 2 workers**, listens on port 9000, and logs the thread name and child Channel ID at key milestones. It is for learning purposes: `System.out` inside callbacks can block under heavy load, so real systems should use bounded logging and proper observability.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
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

import java.nio.charset.StandardCharsets;

public final class ThreadFlowEchoServer {
    private static void trace(ChannelHandlerContext ctx, String stage) {
        System.out.printf(
            "stage=%s thread=%s channel=%s inChannelEventLoop=%s%n",
            stage,
            Thread.currentThread().getName(),
            ctx.channel().id().asShortText(),
            ctx.channel().eventLoop().inEventLoop());
    }

    static final class WireTrace extends ChannelInboundHandlerAdapter {
        @Override
        public void channelRegistered(ChannelHandlerContext ctx) {
            trace(ctx, "registered");
            ctx.fireChannelRegistered();
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            trace(ctx, "active");
            ctx.fireChannelActive();
        }

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            if (msg instanceof ByteBuf) {
                trace(ctx, "raw-bytes=" + ((ByteBuf) msg).readableBytes());
            }
            // Transfer message ownership to the next handler.
            ctx.fireChannelRead(msg);
        }

        @Override
        public void channelReadComplete(ChannelHandlerContext ctx) {
            trace(ctx, "read-complete");
            ctx.fireChannelReadComplete();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            trace(ctx, "inactive");
            ctx.fireChannelInactive();
        }
    }

    static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            trace(ctx, "business-message=" + line);
            // Outbound travels backward through StringEncoder ahead of this handler.
            ctx.writeAndFlush(line + "\n")
                .addListener((ChannelFutureListener) future -> {
                    trace(ctx, "write-finished=" + future.isSuccess());
                    if (!future.isSuccess()) {
                        future.cause().printStackTrace();
                    }
                });
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            trace(ctx, "exception=" + cause.getClass().getSimpleName());
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("wire-trace", new WireTrace())
                            .addLast("frame",
                                new LineBasedFrameDecoder(1024))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business", new EchoHandler());
                    }
                });

            ChannelFuture bindFuture = bootstrap.bind(9000);
            Channel listening = bindFuture.sync().channel();
            // sync() runs ONLY on main, NOT inside an I/O callback.
            System.out.println("Listening on port 9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### 6.1. How to Observe and Interpret

Start the server in a Java project with a matching Netty 4.x dependency. Use a TCP client to send lines to `127.0.0.1:9000`; if Netcat is available, use `nc 127.0.0.1 9000`, type `xin chao`, and press Enter. Open two more client sessions and inspect the logs.

**Illustrative** example (not measured output):

~~~text
stage=registered        thread=nioEventLoopGroup-3-1 channel=11ab34ef inChannelEventLoop=true
stage=active            thread=nioEventLoopGroup-3-1 channel=11ab34ef inChannelEventLoop=true
stage=raw-bytes=9       thread=nioEventLoopGroup-3-1 channel=11ab34ef inChannelEventLoop=true
stage=business-message=xin chao thread=nioEventLoopGroup-3-1 channel=11ab34ef inChannelEventLoop=true
stage=write-finished=true thread=nioEventLoopGroup-3-1 channel=11ab34ef inChannelEventLoop=true
stage=read-complete     thread=nioEventLoopGroup-3-1 channel=11ab34ef inChannelEventLoop=true
~~~

Thread names, log order, and byte counts per read pass can vary. **Channel ID** groups callbacks for the same connection; `ctx.channel().eventLoop().inEventLoop()` tells you whether the current callback is running on the Channel's own EventLoop. That check is more reliable than guessing from numbers in thread names.

**What you can observe:** `WireTrace`, `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder`, and `EchoHandler` **do not spawn threads themselves**. They participate in the pipeline and callbacks normally run on the assigned executor. `ctx.fireChannelRead(msg)` forwards an inbound event to the next matching handler—it does not mean spawning a new worker.

### 6.2. Why Doesn't `WireTrace` Release `ByteBuf`?

`WireTrace` receives a `ByteBuf` and calls `ctx.fireChannelRead(msg)`: it **hands over ownership** to the next handler. If it both forwarded and called `release()` on that reference, the downstream decoder could hit `IllegalReferenceCountException` or read freed memory.

Conversely, a handler that **fully consumes** a reference-counted `ByteBuf` must release the reference it owns. When handing a reference across an executor for post-callback use, consider `retain()` before handoff and `release()` on every exit branch, including errors or cancellation. In the example above, `StringDecoder` produces a `String` and `SimpleChannelInboundHandler<String>` handles Strings; the handler does not manually release the decoder's ByteBuf.

## 7. Highlighting Thread-Transition Boundaries

### 7.1. Main → Boss: Startup and Future

`bootstrap.bind(9000)` starts an asynchronous operation and returns a `ChannelFuture`. Main can call `bindFuture.sync()` to wait for the server to bind, yet **never call `sync()`, `await()`, or `Thread.sleep()` inside an I/O callback**. Waiting on a future that depends on the current EventLoop itself can deadlock or trigger Netty's blocking-operation check.

### 7.2. Boss → Worker: Child Channel Handoff

~~~text
Boss EventLoop                              Worker EventLoop
--------------                              ----------------
ACCEPT socket -> create child Channel ----> register child Channel
                                            channelRegistered
                                            channelActive
                                            read ByteBuf -> codec -> handler
                                            outbound / close / channelInactive
~~~

Boss continues accepting new connections; it does not wait for the child Channel's business work to finish. In a typical Netty setup, a child Channel is assigned to one EventLoop for I/O events, so pipeline callbacks on that Channel execute sequentially on the EventLoop unless a separate executor is attached.

### 7.3. Worker → Business Executor: Intentional Offloading

A handler performing synchronous database calls, blocking file I/O, or heavy CPU tasks will hold the worker long, impacting other Channels on the same EventLoop. One way to isolate processing is configuring a `DefaultEventExecutorGroup` for the business handler:

~~~java
// Create ONCE at startup and share across child pipelines.
EventExecutorGroup businessGroup = new DefaultEventExecutorGroup(4);

// Inside child Channel's ChannelInitializer:
ch.pipeline()
    .addLast("frame", new LineBasedFrameDecoder(1024))
    .addLast("decode", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("encode", new StringEncoder(StandardCharsets.UTF_8))
    .addLast(businessGroup, "business", new BusinessHandler());

// When shutting down server, call businessGroup.shutdownGracefully().
// Import EventExecutorGroup, DefaultEventExecutorGroup from
// io.netty.util.concurrent and the corresponding Netty handlers.
~~~

Inside `BusinessHandler`, you can compare:

~~~java
boolean onChannelIoThread = ctx.channel().eventLoop().inEventLoop();
boolean onHandlerExecutor = ctx.executor().inEventLoop();
// Offloaded handler: onChannelIoThread is usually false,
// onHandlerExecutor is usually true.
~~~

This is a **configuration pattern**: `BusinessHandler` is your custom handler. Its callbacks are scheduled on the attached executor; preceding codecs without a custom executor still run on the Channel's EventLoop.

**Important limitations:** a business executor still has bounded threads and a queue; dumping all requests into an unbounded queue merely moves the bottleneck. Set concurrency limits, queue bounds, deadlines, timeouts, and overload rejection rules. `DefaultEventExecutorGroup` keeps blocking callbacks off workers, yet does not automatically guarantee overload resilience or completion order for work outside the executor.

### 7.4. External Executor → Channel: Returning Results to the Right Context

Illustrative example using `CompletableFuture`, assuming `externalPool` is a bounded executor and `blockingLookup` is a custom business function:

~~~java
String safeRequest = request; // Immutable String, does not hold old ByteBuf.
CompletableFuture
    .supplyAsync(() -> blockingLookup(safeRequest), externalPool)
    .whenComplete((result, error) -> {
        ctx.channel().eventLoop().execute(() -> {
            if (!ctx.channel().isActive()) {
                return;
            }
            if (error != null) {
                ctx.writeAndFlush("ERROR\n");
            } else {
                ctx.writeAndFlush(result + "\n");
            }
        });
    });
~~~

This snippet illustrates **work handoff**, not a complete server example. The pipeline needs an outbound encoder for the sent type; the application must also manage timeouts, cancellation, resources, and behavior when the Channel closes. If a handler uses `DefaultEventExecutorGroup` and maintains **private state accessed sequentially only on the handler's executor**, dispatch state updates back to `ctx.executor()` rather than arbitrarily hopping to the Channel's EventLoop and mutating the same state.

**Result ordering:** A and B arrive in order on one Channel, yet asynchronous task B may finish before A. If the protocol requires ordered responses, use request IDs, response queues, or reordering logic. Inbound ordering on an EventLoop does not automatically guarantee an external executor finishes in order.

## 8. Reading the Outbound Direction: What Does Write Completion Mean?

A single arrow `BusinessHandler → writeAndFlush → Client` often hides multiple stages:

1. **Application requests send:** `ctx.writeAndFlush(reply)` fires an outbound event from the current handler position through matching outbound handlers.
2. **Netty finishes write operation:** `ChannelFuture` reports success/failure per write-call contract; it does not confirm the client read or processed the message.
3. **Client finishes business work:** known only via an **application-layer ACK/response** when defined by the protocol.

~~~mermaid
flowchart LR
    A["BusinessHandler<br/>writeAndFlush"] --> B["Outbound encoder"]
    B --> C["Netty Channel<br/>outbound buffer"]
    C --> D["OS send buffer"]
    D --> E["TCP network"]
    E --> F["Client decode"]
    F --> G["Client business"]
    C -. "write future" .-> H["Completion listener"]
    G -. "ACK if protocol has one" .-> A
~~~

`ctx.writeAndFlush(...)` traverses backward from the **current handler** toward earlier outbound handlers in the pipeline; `channel.writeAndFlush(...)` starts from the tail of the pipeline. Therefore, the ordering of encoders and handlers determines whether a message gets encoded.

### 8.1. Adding Backpressure to the Diagram

`Channel.isWritable()` reflects Channel writability and outbound queue state, incorporating `WriteBufferWaterMark`. It **differs** from `ByteBuf.isWritable()`, which asks whether a buffer has space to write bytes. When a client reads slowly, a message producer can push the queue to grow unboundedly unless controlled.

~~~text
business producer -> bounded app queue -> Netty outbound queue -> socket
        ^                                      |
        |                                      v
        +------ pause/resume <- channelWritabilityChanged()
~~~

Inside `channelWritabilityChanged()`, the application can resume or pause its data source based on `Channel.isWritable()`. Never spin with `while (!channel.isWritable())` on the EventLoop. If disabling `AUTO_READ` to ease inbound pressure, design when reading turns back on.

## 9. When Adding TLS or Switching to UDP, Where Does the Diagram Change?

### 9.1. TCP with TLS

~~~text
worker EventLoop reads TCP ciphertext
    |
    v
SslHandler: TLS handshake / decrypt
    |
    v
frame decoder -> message decoder -> auth -> business handler
~~~

TCP `channelActive()` does not mean the TLS handshake has succeeded. Watch `SslHandler.handshakeFuture()` or corresponding TLS events; handshake completion still does not mean a full frame, valid request, or authorized user has arrived. `SslHandler` is typically placed so inbound/outbound bytes pass through TLS before/after application codecs.

### 9.2. UDP

`NioDatagramChannel` handles `DatagramPacket`s with datagram boundaries and source/destination addresses. It **has no accept step creating a child TCP Channel per client** like a TCP server diagram. Readable readiness only indicates ability to receive a datagram, not that an entire business transaction has all its packets. UDP can lose, duplicate, or reorder packets; if reliability is needed, the application protocol must handle it.

## 10. Common Diagram-Reading Mistakes

| Misconception | Why it is wrong | Correct interpretation |
| --- | --- | --- |
| “One Channel is one thread.” | A Channel is an I/O object; many Channels share an EventLoop. | Look at the EventLoop count and which EventLoop each Channel registers with. |
| “Every handler has its own thread.” | A pipeline is a callback chain. | Look for where a separate `EventExecutorGroup` is attached, if any. |
| “Boss processes request contents.” | Boss mainly accepts; child Channels belong to workers. | Separate server Channel and child Channels. |
| “`channelRead()` means a full request arrived.” | TCP does not preserve application boundaries. | Use a frame decoder and wait until a frame is complete. |
| “Write future success means client confirmed.” | Future is not a business ACK. | Use request IDs and protocol replies if required. |
| “Async means it cannot block.” | Callbacks can still block on DB, `sleep()`, `sync()`. | Keep I/O callbacks short; offload appropriately. |
| “Offloading always preserves completion order.” | Jobs outside the EventLoop can finish out of order. | Define semantics, correlation IDs, and reorder when needed. |
| “A ByteBuf sent to an executor lives forever.” | Reference counting governs lifetime. | Explicitly manage retain/release and ownership across handoffs. |
| “EmbeddedChannel tests boss/worker.” | It is a simulated Channel for pipeline testing. | Use real-socket integration tests to observe thread mapping. |

## 11. Self-Check Practice Exercises

**Exercise A — Assigning threads.** Given 1 boss, 2 workers, and three connections A/B/C. Suppose A and C share Worker-1 and B is on Worker-2. Identify the threads for these events: (a) main calls `bind(9000)`, (b) accept A, (c) `channelRead0()` for A, (d) `channelRead0()` for C, (e) A calls `Thread.sleep(2000)`, (f) A offloads a query to another executor. Note which steps are **API calls** and which are **actual execution**.

Hint: (a) main calls the API, bind is coordinated asynchronously by Netty; (b) boss; (c) and (d) Worker-1; (e) both A and C risk getting delayed; (f) Worker-1 dispatches the task and continues handling other events.

**Exercise B — Reading a pipeline diagram.** Place `LineBasedFrameDecoder`, `StringDecoder`, `BusinessHandler`, and `StringEncoder` in a pipeline. The client sends `HEL`, then one second later sends `LO\n`. Explain why the business handler receives only **one** String `HELLO`, even though raw `channelRead` may fire twice. If one read contains two lines, how many Strings can be emitted?

**Exercise C — Changing threads.** Attach `BusinessHandler` to `DefaultEventExecutorGroup`. Record `Thread.currentThread().getName()`, `ctx.executor().inEventLoop()`, and `ctx.channel().eventLoop().inEventLoop()` in the decoder and business handler. Identify which handler runs on the worker, which has a different executor, and why shared mutable state cannot be accessed arbitrarily across executors.

**Exercise D — Using the right tools.** Use `EmbeddedChannel` to test the decoder with split/coalesced bytes and verify reference counting. Use a real TCP client/server logging Channel ID and thread name to observe boss/worker. `EmbeddedChannel` **does not prove** which worker Netty assigns real connections to.

To evaluate yourself further, answer: Why is a successful write `ChannelFuture` insufficient proof that the client processed it? Why is `channelReadComplete()` not the end of a TCP request? When must a `ByteBuf` be `retain()`ed before passing it to an asynchronous callback?

## 12. Checklist When Reading Any Diagram

- Where is the server Channel, where is the child Channel, and who accepts?
- Which EventLoop is each child Channel bound to? Do other Channels share that EventLoop?
- Which parts still deal with raw bytes, and which deal with complete frames/messages?
- Which handlers run on the EventLoop and which have their own executor?
- Are there blocking tasks, unbounded queues, timeouts, or state races across thread boundaries?
- Where does message ownership transfer and release, especially for `ByteBuf`?
- Where are outbound encoders and write futures, and is a business ACK needed?
- Does TLS or UDP change the pipeline/accept path?
- Does the diagram include a backpressure pause/resume loop and a clean shutdown path?

A connection can pass through **many processing components** while I/O remains coordinated by one worker EventLoop. Reading diagrams accurately means separating **execution threads**, **triggering events**, and **byte/message flows**; from there, you decide where codecs belong, where business logic should be offloaded, and where resources must be bounded.

## 13. References

- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html): EventLoopGroup, Channel, pipeline, TCP server.
- [`ServerBootstrap` API](https://netty.io/4.1/api/io/netty/bootstrap/ServerBootstrap.html): distinguishing handler and childHandler.
- [`EventLoop` API](https://netty.io/4.1/api/io/netty/channel/EventLoop.html): EventLoop-to-Channel relationship.
- [`ChannelPipeline` API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html): inbound/outbound propagation and handler order.
- [`ChannelFuture` API](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html): futures, listeners, and blocking waits.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html): `ByteBuf` ownership.
- [Java NIO `Selector` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/Selector.html): I/O multiplexing.

*Scope:* examples use APIs from the Netty 4.x line. Thread names and Channel distribution algorithms are implementation details; when measuring real systems, verify against the exact version, executor configuration, and application logs.

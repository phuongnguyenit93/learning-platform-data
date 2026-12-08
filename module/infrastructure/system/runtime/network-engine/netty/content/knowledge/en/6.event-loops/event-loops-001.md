# How One EventLoop Manages Multiple Channels

In Netty, **a single `EventLoop` can manage hundreds or thousands of `Channel` instances without creating a separate thread for each connection**. Instead of waiting on each socket sequentially or dedicating a blocked thread to every socket, the EventLoop waits for I/O notifications across multiple channels, processes those that are ready, runs scheduled/queued tasks, and then returns to wait for the next events.

That is the foundation of the **Reactor** model that the `RUNTIME_NETWORK_ENGINE_NETTY` module uses to build asynchronous clients and servers. Understanding this loop helps you design non-blocking handlers, manage the `ByteBuf` lifecycle properly, coordinate codecs, backpressure, and TLS, and understand why a slow operation on **one connection** can slow down **many other connections**.

## 1. Core Model: Multiplexing, Not One Thread per Socket

Suppose a server has three TCP connections:

- `Channel A`: the client is sending a few bytes.
- `Channel B`: the client sends nothing and keeps the connection open.
- `Channel C`: the client needs to continue writing a response after socket buffer space becomes available.

With a **one-thread-per-connection** model, three threads might wait on their respective sockets. With Netty using the NIO transport, a single thread belonging to a `NioEventLoop` uses Java NIO **I/O multiplexing** to determine which sockets are ready.

~~~text
                 ONE WORKER NIO EVENTLOOP
             ┌─────────────────────────────┐
             │ Thread: nioEventLoop-1      │
             │                             │
             │  Selector                   │
             │  ├── Channel A: readable    │
             │  ├── Channel B: not ready   │
             │  └── Channel C: writable    │
             │                             │
             │  I/O events + task queue    │
             └──────────────┬──────────────┘
                            │
               ┌────────────┴─────────────┐
               ▼                          ▼
        Channel A pipeline         Channel C pipeline
        channelRead(...)           handle pending write
               │
        application handler

        Channel B has no ready I/O:
        EventLoop does not need to wait separately for B.
~~~

The EventLoop processes events for each channel in turns on the thread it manages. When `Channel B` is idle, waiting on B does not occupy a dedicated thread. When B has data, it is woken up via the readiness mechanism and processed during a turn of the loop.

**Three things to distinguish:**

1. **One EventLoop → many Channels:** true in normal operation; each EventLoop is designed to manage multiple channels.
2. **One Channel → one EventLoop at a time:** a channel is registered with one EventLoop and normally stays on that EventLoop throughout the lifetime of its registration.
3. **One EventLoop → one event-execution thread at a time:** I/O callbacks of the channels bound to a loop are serialized on that thread by default; this does not mean the entire system has only one thread, or that a channel is never accessed by tasks from another thread.

The third property simplifies **per-channel state**, but it does not make state shared across multiple channels thread-safe. In particular, if a pipeline has a handler attached to a dedicated `EventExecutorGroup`, callbacks of that handler may run on a different executor.

## 2. How Do EventLoop, EventLoopGroup, Channel, and Selector Relate?

| Component | Role | Who manages it? |
| --- | --- | --- |
| `Channel` | Represents a TCP connection, UDP socket, listening socket, or another transport | Netty provides the abstraction; the application decides how to use it |
| `EventLoop` | Dispatches I/O and related tasks for the channels registered to the loop | Netty |
| `EventLoopGroup` | A set of EventLoops; selects an EventLoop when registering a channel and manages loop lifecycles | Netty; the application configures sizing |
| `NioEventLoop` | The EventLoop of the NIO transport, typically owning a `Selector` to monitor multiple Java NIO channels | Netty |
| `ChannelPipeline` | A chain of handlers receiving read/write events, errors, and connection state changes | Netty dispatches; the application configures handlers, ordering, and logic |
| `ChannelHandlerContext` | The context of a handler in a pipeline, supporting event propagation, writing data, and accessing its executor | Netty |
| `ChannelFuture` | The result of an asynchronous operation such as bind, connect, write, or close | Netty provides it; the application handles the result |

With the NIO transport, the EventLoop uses a `Selector` to monitor readiness instead of calling a blocking `read()` on each socket. Java NIO uses `SelectionKey` to represent events such as `OP_ACCEPT`, `OP_READ`, and `OP_WRITE`. Netty manages key registration, selecting ready channels, and performing reads/writes so handlers only need to process higher-level callbacks.

You should not equate all of Netty with `Selector`: transports such as epoll/kqueue or in-memory `EmbeddedChannel` have different implementations. The "EventLoop manages multiple Channels" model remains the key commonality, while I/O monitoring details depend on the transport.

### Why Are Both Boss and Worker EventLoops Needed?

In a typical TCP server, `ServerBootstrap` uses a **boss EventLoopGroup** to handle the listening channel (primarily accept) and a **worker EventLoopGroup** to handle accepted child channels:

~~~text
                        ServerBootstrap
                              │
               listening Channel (port 9000)
                              │
                       boss EventLoop
                         accept TCP
                              │
                 child Channels A, B, C, D ...
                              │
                      register with worker
                              │
                     worker EventLoopGroup
                           /       \
                          ▼         ▼
                  worker Loop 1   worker Loop 2
                  ├── Channel A   ├── Channel B
                  └── Channel C   └── Channel D
                       │               │
                  pipeline A/C     pipeline B/D
~~~

The diagram illustrates one **possible distribution**; actual assignment depends on the number of workers and the group's EventLoop selection strategy. When a child channel is registered, Netty assigns it to a worker EventLoop. That channel does not need its own thread. A single worker can accept many more child channels.

Boss/worker is the standard organization for servers using `ServerBootstrap`. For clients using `Bootstrap`, an application typically only needs an EventLoop group serving outbound connections it initiates.

## 3. What Does One Iteration of an EventLoop Actually Do?

Conceptually, an EventLoop must coordinate **two groups of work**:

1. **I/O readiness:** handling connect/accept/read/write for registered channels.
2. **Queued tasks:** running `execute(...)`, scheduled tasks `schedule(...)`, and internal tasks that must run on the right EventLoop.

You can picture a simplified version:

~~~java
// PSEUDOCODE: conceptual model, not Netty source code.
while (!shutdown) {
    waitForIoReadinessOrPendingTasks();

    for (Channel channel : channelsWithReadyIo) {
        processNonBlockingIo(channel);
        // May trigger channelRead(), channelActive(),
        // channelWritabilityChanged(), ... in the pipeline.
    }

    runPendingTasksWithConfiguredBudget();
    runDueScheduledTasksAsAppropriate();
}
~~~

**The exact ordering and I/O/task time budget are not fixed like the pseudocode above**: Netty versions and transports have their own time-allocation strategies, optimizations, and wake-up handling. The core idea is that a single loop can process multiple channels **in turns**, interleaved with running tasks, rather than dedicating the thread to wait on one channel.

A timeline example:

| Hypothetical time | State | Work on the same EventLoop |
| --- | --- | --- |
| `t0` | A has data | Read some bytes from A, push into pipeline A |
| `t1` | B remains silent | No need to invoke B's handlers when there is no event |
| `t2` | C is writable | Continue flushing pending outbound data of C |
| `t3` | A's task was scheduled | Run callback/task when its turn comes |
| `t4` | B sends data | Read B's new data, invoke pipeline B |

The table only illustrates **possible turns**, without guaranteeing specific ordering or latencies. The OS may report multiple channels ready simultaneously; Netty still executes callbacks for each channel sequentially on the same thread. There is no guarantee that a channel is granted a fixed number of milliseconds or strict fairness.

### Why Does One Read Not Correspond to One Message?

The EventLoop reads **bytes** from a TCP socket when the socket is ready. TCP does not preserve boundaries between client write calls. A single `channelRead()` invocation may contain half a message or multiple messages. The pipeline needs a frame decoder, such as `LengthFieldBasedFrameDecoder`, before delivering data to business handlers.

`channelReadComplete()` signals that a read cycle has ended, **not** that a full request has been read. The EventLoop decides when to read; the application protocol decides when a message is complete.

## 4. Why Does Netty Avoid One Thread per Connection?

In plain Java NIO, you can build your own `Selector.select()` loop, iterate over selected keys, call `read()`/`write()`, and manage partial write queues and connection state. Netty performs that foundational work and exposes the result through `Channel`, `ChannelFuture`, and `ChannelPipeline`.

Suppose 10,000 TCP connections are open, but only a small fraction send data at any given moment:

- With thread-per-connection, a huge thread count can consume substantial stack memory and scheduling overhead.
- With EventLoops, a small number of worker threads can watch many connections and only process sockets with ready I/O.
- An EventLoop's I/O processing time is still a **finite resource**. If all connections send data continuously, a worker can still become saturated.

There is no formula saying "one EventLoop always serves exactly N connections." Actual capacity depends on payload size, traffic rate, handler work, codec/TLS overhead, CPU cores, OS, memory, and load-management policies.

## 5. Practical Example: One Worker EventLoop Serving Multiple Clients

The following Java snippet uses Netty 4.x with **1 boss thread** and **1 worker EventLoop**. The intentional goal is to make the sharing model clear: open multiple TCP connections to port 9000 and observe that the child channels are dispatched by **the same worker EventLoop**.

The server echoes back **the received bytes**, without trying to interpret every `channelRead0()` call as a complete message. For a real application protocol, add appropriate framing/codecs.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class SharedEventLoopEchoServer {

    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup bossGroup = new NioEventLoopGroup(1);
        NioEventLoopGroup workerGroup = new NioEventLoopGroup(1);

        try {
            Channel server = new ServerBootstrap()
                    .group(bossGroup, workerGroup)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            // A new handler instance for each Channel.
                            ch.pipeline().addLast(new EchoHandler());
                        }
                    })
                    .bind(9000)
                    .sync()                 // Only main thread waits for bind.
                    .channel();

            System.out.println("Echo server listening on port 9000");
            server.closeFuture().sync();     // Only main thread waits for close.
        } finally {
            bossGroup.shutdownGracefully().sync();
            workerGroup.shutdownGracefully().sync();
        }
    }

    static final class EchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            Channel channel = ctx.channel();

            System.out.printf(
                    "active channel=%s loop=%s thread=%s%n",
                    channel.id().asShortText(),
                    channel.eventLoop(),
                    Thread.currentThread().getName());

            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf msg) {

            // Netty invokes this handler on the default worker EventLoop.
            // retainedDuplicate increments reference count: outbound keeps
            // the buffer after SimpleChannelInboundHandler auto-releases
            // the original msg when the callback finishes.
            ctx.writeAndFlush(msg.retainedDuplicate())
                    .addListener(future -> {
                        if (!future.isSuccess()) {
                            ctx.close();
                        }
                    });
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // In production, log according to system policy.
            ctx.close();
        }
    }
}
~~~

**When testing:** create multiple independent TCP connections to `localhost:9000` using any client. Each connection has a different `ChannelId`; the printed `loop` info and worker thread name are identical (with the single-worker configuration). If changed to `new NioEventLoopGroup(2)`, channels can be distributed across two workers; that does not mean each channel gets its own thread.

In the example, `System.out.printf(...)` is only for manual observation. High-frequency synchronous console/logging writes can also affect the EventLoop; in real systems, use appropriate logging and avoid blocking I/O inside handlers.

### Technical Points of the Echo Example

- Each `SocketChannel` has its own `ChannelPipeline` and its own `EchoHandler`, so there is no need to share handler state across clients.
- `channelActive()` runs after the channel becomes active; `ctx.fireChannelActive()` lets the event continue to the next inbound handler.
- `SimpleChannelInboundHandler<ByteBuf>` automatically **releases** the message by default when `channelRead0()` finishes. `retainedDuplicate()` creates a buffer sharing the content with an additional reference for sending outbound; **do not** manually release the outbound instance just handed to Netty.
- `writeAndFlush()` does not wait for the socket write to finish by blocking the thread; it returns a `ChannelFuture` to track write completion.
- `bind().sync()` and `closeFuture().sync()` are called on the **main thread**, so they are valid for organizing the demo lifecycle. Do not place those waiting calls inside `channelRead0()` or an EventLoop callback.

## 6. Thread Affinity: Why Is Per-Channel State Usually Easy to Manage?

With a default pipeline that does not assign an auxiliary executor, inbound handlers of the same channel normally run on **the EventLoop thread to which that channel was registered**. The events `channelActive`, `channelRead`, and `channelInactive` are therefore executed sequentially on the EventLoop thread, preventing two I/O callbacks of the same channel from concurrently modifying local state.

~~~text
Worker EventLoop: single thread
  │
  ├── channelRead(A) ──► update stateA
  │
  ├── channelRead(C) ──► update stateC
  │
  ├── task for A ──────► update stateA
  │
  └── channelRead(B) ──► update stateB

The callbacks in the diagram do not run in parallel on the same worker.
~~~

However, you must understand the scope:

- **Per-Channel state:** a new handler per channel and callbacks running on the EventLoop avoid many internal race conditions.
- **State shared between Channel A and B:** if they are on **two different EventLoops**, two threads may access the same map/counter; synchronization or concurrent data structures are still required.
- **Tasks from other threads:** callbacks from a database, HTTP client, or executor may run outside the EventLoop. Do not arbitrarily mutate handler-private state from that thread.
- **Handlers with their own executor:** if a handler is added via `pipeline.addLast(executorGroup, handler)`, that handler's callbacks may run on another thread. Do not assume every callback in every pipeline runs on the same worker thread.

To update channel state on the original EventLoop when an asynchronous result arrives from another thread:

~~~java
// Example placed inside the completion callback of an asynchronous task.
// response and error are provided by the business result.
ctx.channel().eventLoop().execute(() -> {
    if (!ctx.channel().isActive()) {
        return; // Connection closed while waiting.
    }

    if (error != null) {
        ctx.close();
        return;
    }

    ctx.writeAndFlush(response);
});
~~~

This is an **illustrative snippet** placed inside a handler that has `ctx` and appropriate `response/error` variables. `execute(...)` **enqueues a task** for the EventLoop to execute when its turn comes; it does not create a new worker thread and does not automatically turn the code inside into asynchronous processing. Tasks submitted to the EventLoop must be **fast**, avoiding blocking I/O or long computations.

Netty also supports issuing writes from another thread, but bringing **per-connection application state reads/writes** back to the same EventLoop makes ownership rules clearer.

## 7. A Blocking Handler Can Slow Down Many Channels

Suppose A and B belong to the same worker EventLoop:

~~~text
Hypothetical time     What is the EventLoop doing?
0 ms                  channelRead(A)
5 ms                  handler A makes a synchronous database call
5 - 505 ms            EventLoop is blocked; B gets no I/O processing
505 ms                handler A finishes
510 ms                EventLoop resumes processing channelRead(B)
~~~

Even though B is unrelated to A's request, B is delayed because A's callback holds the **shared thread**. Common causes:

- `Thread.sleep()`, reading large files, or blocking JDBC inside `channelRead()`.
- `Future.sync()`/`await()` inside the EventLoop, especially when waiting on a task that also needs the same EventLoop to complete.
- Encryption/decryption or compression of very large payloads on the I/O thread without bounds.
- Long CPU loops, contended lock operations, or slow synchronous logging.

**Appropriate pattern:** do lightweight decoding/validation on the EventLoop, offload blocking/heavy work to a **bounded executor**, and then bring the short result back to the EventLoop or write the response according to Netty's thread-safety contract.

~~~text
channelRead(A) on EventLoop
       │
       ├── validate input, enforce in-flight limit
       │
       └── submit to bounded business executor
                   │
                   ├── DB query / heavy processing
                   │
                   └── completion callback
                               │
                               └── EventLoop.execute(...)
                                         │
                                     writeAndFlush()
~~~

**Note:** `EventLoop.execute(...)` is not an offload mechanism. If you put a blocking task onto the EventLoop queue itself, you only postpone the bottleneck. Both the business executor's queue and the number of in-flight requests must be bounded; otherwise, moving heavy work elsewhere can cause out-of-memory failures under high load. Responses completing out of request order also require correlation IDs or a protocol ordering policy.

## 8. I/O Readiness, Outbound Queues, and Backpressure

An EventLoop can serve multiple channels because I/O on each channel is **non-blocking** on suitable transports. That does not mean every `writeAndFlush()` call can immediately push all data into the socket or that the receiver always keeps up.

For example, if Channel C's peer reads slowly:

1. The application builds a response and calls `writeAndFlush()`.
2. Netty attempts to write; if the transport cannot write everything yet, the remaining data is managed in the channel's outbound buffer.
3. The EventLoop continues processing other channels and tasks; when the socket becomes writable again, Netty continues processing the pending outbound data.
4. If the application keeps producing messages faster than the peer consumes them, buffers and queues can grow.

**Netty provides mechanisms; the application decides the policy:**

| Tool | Meaning | What the application needs to do |
| --- | --- | --- |
| `Channel.isWritable()` | Status of capacity to enqueue more data based on watermarks and internal transport conditions | Slow down or pause the producer when false |
| `WriteBufferWaterMark` | High/low thresholds for pending outbound bytes in a Channel | Choose thresholds and throttle queues **outside** Netty |
| `channelWritabilityChanged()` | Callback when writable state changes | Resume/throttle sending according to policy |
| `ChannelConfig.setAutoRead(false)` | Stop subsequent automatic reads from the transport | Control inbound demand; remember to re-enable reading or call `read()` at the right time |
| Bounded frame decoder | Prevents buffering abnormally long frames | Choose contract sizes and handle framing errors |
| `IdleStateHandler` | Emits idle events based on configured timeouts | Decide whether to send a heartbeat or close the connection |

Example handler reacting when writability changes:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {
    boolean writable = ctx.channel().isWritable();

    // This is application-implemented policy:
    // writable == false: pause / throttle producer.
    // writable == true: consider resuming producer.
    updateProducerState(ctx.channel(), writable);

    super.channelWritabilityChanged(ctx);
}
~~~

`updateProducerState(...)` is a method the application must implement itself. Watermarks do not automatically stop a Kafka consumer, database stream, or request producer outside Netty. An `isWritable() == true` status also **does not** prove the peer has processed the data; if business confirmation is needed, there must be a protocol-level response.

**Regarding fairness:** because one EventLoop processes many channels, long callbacks or large task volumes can make events from other channels wait for their turn. Systems should measure EventLoop lag, queue lengths, throughput, handler latency, and memory usage; never assume perfectly fair CPU allocation across all channels.

## 9. Testing: What Can EmbeddedChannel Test About EventLoops?

`EmbeddedChannel` helps test handlers, pipelines, `ByteBuf` ownership, and scheduled/queued tasks **without opening real sockets**. For the `EchoHandler` of the server above, the following test verifies that received bytes are echoed back and outbound buffers are properly released:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class SharedEventLoopEchoServerTest {

    @Test
    void echoByteBufVaGiaiPhongBufferOutbound() {
        EmbeddedChannel channel = new EmbeddedChannel(
                new SharedEventLoopEchoServer.EchoHandler());

        try {
            channel.writeInbound(Unpooled.copiedBuffer(
                    "hello", StandardCharsets.UTF_8));

            ByteBuf echoed = channel.readOutbound();
            assertNotNull(echoed);
            try {
                assertEquals("hello",
                        echoed.toString(StandardCharsets.UTF_8));
            } finally {
                echoed.release();
            }

            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

The test above **does not** prove that a `NioEventLoop` can dispatch multiple sockets concurrently, because `EmbeddedChannel` has an in-memory event loop and does not use a real TCP `Selector`. It only verifies handler logic. To directly verify the shared EventLoop structure, an **integration test** is needed that runs a real server with `NioEventLoopGroup(1)`, opens multiple concurrent connections, and asserts that the child channels share the same `eventLoop()` reference. To measure performance or detect blocking callbacks, you must run load/soak tests under representative traffic.

Additional tests can cover `channelInactive()`, write future failures, fragmented reads and coalesced bytes, tasks returning results after the channel has closed, and memory bounds when a peer reads slowly.

## 10. Misconceptions to Avoid

| Misconception | Correct explanation |
| --- | --- |
| "Each Channel has one thread." | Many channels typically share one EventLoop thread. |
| "An EventLoop processes multiple Channels in parallel on the same thread." | Callbacks are processed **interleaved in turns**, not in true parallel on the same thread. |
| "Every Channel must be read on every loop iteration." | I/O is processed only when readiness exists or corresponding active tasks/reads occur. |
| "A channel is bound to one EventLoop, so all data is thread-safe." | Shared state and callbacks from other executors still require concurrency control. |
| "Putting heavy work into `EventLoop.execute` is offloading." | The task still runs on the EventLoop and can block other channels. |
| "`channelReadComplete()` means a full request arrived." | TCP is a byte stream; protocol-level framing is required. |
| "`writeAndFlush` completing means the client finished processing." | A write future is distinct from a business ACK from the peer. |
| "Having watermarks means memory cannot grow." | Application queues, inbound buffers, and in-flight tasks still need bounds. |
| "Adding worker EventLoops indefinitely increases throughput." | CPU, context-switching overhead, business logic, and network can be other bottlenecks. |

### Real-World Scenario: 5,000 TCP Connections

A service periodically receives data from 5,000 devices. Most devices stay silent for many seconds and only occasionally send a binary frame. Netty can use a worker `EventLoopGroup` with a relatively small number of threads to manage thousands of `Channel`s: the EventLoop only processes connections where I/O occurs, after which the decoder assembles frames and hands off business work.

A proper design requires:

- Placing a frame decoder with byte limits instead of treating a single `channelRead()` as one message.
- Keeping processing light and fast on the EventLoop; offloading storage, CPU-heavy signature verification, or blocking database calls to an appropriate executor/async API.
- Setting limits on in-flight requests, timeouts, and queues; throttling producers when outbound is not writable.
- Defining `ByteBuf` ownership when passing it to another task and releasing it at the right time.
- Using TLS/`SslHandler` when the protocol requires encryption, while still configuring certificates, access permissions, and session rules.
- Testing pipeline logic with `EmbeddedChannel`, lifecycle with real socket tests, and measuring connection counts and EventLoop lag as load increases.

**Self-check question:** A server has 2 worker EventLoops and 1,000 child TCP Channels. Will 1,000 `channelRead()` callbacks run concurrently on 1,000 threads? **No.** Under standard configuration, each child channel is bound to one of the two worker EventLoops. I/O callbacks of the many child channels are processed in turns on the two worker threads, unless the application explicitly configures different executors for handlers.

**Takeaway:** An EventLoop serves multiple Channels by **monitoring I/O multiplexing and dispatching callbacks/tasks on the loop's single thread**. Netty manages the Selector/transport, channel registration, pipeline, and outbound I/O. The application must keep handlers short, avoid blocking the EventLoop, manage `ByteBuf`/backpressure, configure framing, and measure real load so that multiple connections can share resources stably.

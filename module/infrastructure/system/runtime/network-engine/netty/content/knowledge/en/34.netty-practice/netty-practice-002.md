# Observing the EventLoop and Event Ordering Across Multiple Connections

This practice belongs to the **Netty Practice** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module. The module helps you build asynchronous network clients and servers with Netty, understand `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports, while sharpening skills in managing `ByteBuf`, reference counting, backpressure, TLS, testing with `EmbeddedChannel`, and avoiding blocking the event loop.

When a Netty server serves multiple clients, each connection has a `Channel`, but not necessarily its own dedicated thread. Netty assigns each channel to an `EventLoop`; one event loop can manage multiple channels and process their events on the same thread. To understand processing order, we need to observe simultaneously **which channel**, **which event loop**, **which thread**, and **which event** are running.

After this lesson, you can:

- Explain the relationship between `EventLoopGroup`, `EventLoop`, and `Channel`.
- Distinguish event ordering within a single channel from ordering across multiple channels.
- Read lifecycle, inbound, and outbound events in `ChannelPipeline`.
- Log events to determine whether multiple connections share an event loop or use different ones.
- Recognize the impact when a handler blocks an event loop thread.

## 1. Relationship Between Channel and EventLoop

An `EventLoopGroup` manages a group of event loops. Each `EventLoop` is a single-threaded event executor: it processes tasks and I/O registered with it. In a normal registration, a `Channel` is bound to exactly one `EventLoop` until the channel is deregistered. Multiple channels can be bound to the same event loop.

```mermaid
flowchart TB
    G[EventLoopGroup] --> L1[EventLoop 1\nthread 1]
    G --> L2[EventLoop 2\nthread 2]
    G --> L3[EventLoop 3\nthread 3]
    L1 --> C1[Channel A]
    L1 --> C2[Channel B]
    L2 --> C3[Channel C]
    L2 --> C4[Channel D]
    L3 --> C5[Channel E]
```

The diagram illustrates how assignments work, not a guarantee that every event loop receives the same number of channels. Event loop selection is performed by the `EventLoopGroup`; the specific selection policy may depend on the group type and Netty version. Observe actual results rather than assuming the first channel always goes to the first loop and the second channel always goes to the second loop.

For a TCP server using `ServerBootstrap`, there are typically two groups:

- **Boss group** manages the server channel, accepting new connections from the listening socket.
- **Worker group** manages the socket channels created for each client after accept.

For example, `new NioEventLoopGroup(1)` for boss and `new NioEventLoopGroup(2)` for worker create one event loop serving accept and two event loops that can handle client connections. Client channels are assigned into the worker group. One worker event loop can handle multiple connections concurrently by alternating between ready I/O events and queued tasks.

The key point to remember is that **a channel owns its own pipeline, while the event loop is where that channel's callbacks execute**. A channel does not have a dedicated thread. If two channels are assigned to the same event loop, their default callbacks run sequentially on the same thread. If they are assigned to two different event loops, their callbacks can run concurrently on two threads.

## 2. Event Ordering Within a Single Channel

For an established TCP connection, lifecycle events typically appear in the following general sequence:

```mermaid
sequenceDiagram
    participant C as Channel
    participant P as ChannelPipeline
    participant H as Handler
    C->>P: channelRegistered
    P->>H: channelRegistered
    C->>P: channelActive
    P->>H: channelActive
    loop Each batch of data read
        C->>P: channelRead(message)
        P->>H: channelRead(message)
        C->>P: channelReadComplete
        P->>H: channelReadComplete
    end
    C->>P: channelInactive
    P->>H: channelInactive
    C->>P: channelUnregistered
    P->>H: channelUnregistered
```

Meaning of the main events:

| Event | Meaning When Observed |
|---|---|
| `channelRegistered` | The channel has been registered with an event loop. Here you can log `channel.eventLoop()`. |
| `channelActive` | The channel is active; for a client socket, the connection is complete. |
| `channelRead` | The pipeline received a message. One read may trigger multiple invocations of this event. |
| `channelReadComplete` | A current read batch has completed. This event does not correspond to a single application message. |
| `channelInactive` | The channel is no longer active, usually because the connection closed. |
| `channelUnregistered` | The channel has been unregistered from the event loop. |
| `exceptionCaught` | An error propagated through the pipeline. The handler must handle or forward the error. |

For an active channel, `channelRegistered` normally precedes `channelActive`. When the channel closes, `channelInactive` normally precedes `channelUnregistered`. `channelRead` invocations may repeat many times throughout the connection; do not assume each application message corresponds to exactly one socket read or one `channelReadComplete`.

Netty executes the default callbacks of the same channel on the event loop to which that channel is registered. Therefore, callbacks do not run concurrently on two different threads for the same channel in a standard pipeline. This makes it easier for handlers to manage per-channel state. However, if you attach a handler with a separate `EventExecutorGroup` using `pipeline.addLast(executorGroup, ...)`, that handler may run on the specified executor; in that case, thread safety and processing order of the handler must be reconsidered.

## 3. Inbound and Outbound Ordering in the Pipeline

A pipeline has two event propagation directions:

- **Inbound** travels from the head of the pipeline toward the tail. Events such as `channelRegistered`, `channelActive`, `channelRead`, and `exceptionCaught` typically travel in this direction.
- **Outbound** travels from the tail of the pipeline toward the head. Operations such as `bind`, `connect`, `write`, `flush`, and `close` travel in the reverse direction.

```mermaid
flowchart LR
    A[Head] -->|Inbound| B[Decoder]
    B --> C[Application Handler]
    C --> D[Tail]
    D -->|Outbound| C
    C --> B
    B --> A
```

For example, when an application handler calls `ctx.writeAndFlush("hello")`, the outbound operation starts from that handler's position in the pipeline and travels backward toward the head. `StringEncoder` can convert the string into a `ByteBuf` before the data reaches the transport. In the inbound direction, `ByteBuf` goes from the head through the frame decoder, string decoder, and then to the application handler.

`write` and `flush` are two distinct steps. `write` puts the message into the pipeline's write stream; `flush` requests pushing written data down to the transport. `writeAndFlush` performs both operations. A write `ChannelFuture` completing indicates that the local write operation finished according to Netty's semantics, not that the remote application has received or processed the message.

Ordering within a single channel can be observed through the pipeline. Across two different channels, Netty guarantees no global ordering. Two connections may have their events interleaved on the same event loop or run concurrently on two different event loops. Therefore, when reading logs across multiple connections, do not infer that a log line appearing earlier on the console means that message was always processed earlier across all channels.

## 4. How EventLoop Processes I/O and Tasks

With the NIO transport, an `NioEventLoop` manages a selector and a task queue. Conceptually, the loop waits for I/O events, processes channels with ready events, and then executes pending or scheduled tasks. Optimization details and the ratio of time spent on I/O versus tasks may vary by Netty version and configuration; applications should not depend on a fixed internal order.

Tasks running on an event loop are not just socket read/write callbacks. They can also include:

- Tasks submitted by the application via `eventLoop.execute(...)`.
- Tasks scheduled via `eventLoop.schedule(...)`.
- Promise/future completion work and associated callbacks.
- Pipeline events triggered by I/O operations.

Because one event loop can serve multiple channels, a thread-blocking handler slows down all channels assigned to that loop. For instance, calling `Thread.sleep`, executing synchronous database queries, reading large files, or performing long computations directly inside `channelRead` can force other connections on the same event loop to wait. If work can block or consume significant CPU, move it to an appropriate executor; once the result is available, submit the channel update back to the channel's executor as needed.

When passing data to another thread, pay attention to `ByteBuf` lifecycle. If the current handler will release the message after the callback, do not keep a `ByteBuf` reference to use on another thread without managing its reference count. You can convert the data to an immutable object like `String` or a DTO before offloading; if you need to transfer the `ByteBuf` itself, you must `retain()` and `release()` it cleanly according to clearly defined ownership.

## 5. Building a Server to Observe Multiple Connections

The example below creates a TCP echo server. The server has one boss event loop and two worker event loops. Each client socket gets its own `EventTraceHandler` to log sequence number, thread, channel ID, and event loop. The trace handler only reads message metadata and forwards the message untouched; it does not read or release `ByteBuf`.

Place the code in a project with a compatible Netty 4.1 dependency:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPromise;
import io.netty.channel.EventLoop;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.CharsetUtil;

import java.time.Instant;
import java.util.concurrent.atomic.AtomicLong;

public final class EventLoopObservationServer {

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            Channel serverChannel = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        channel.pipeline()
                            .addLast("trace", new EventTraceHandler())
                            .addLast("lineFrame", new LineBasedFrameDecoder(8192))
                            .addLast("stringDecoder", new StringDecoder(CharsetUtil.UTF_8))
                            .addLast("stringEncoder", new StringEncoder(CharsetUtil.UTF_8))
                            .addLast("echo", new EchoHandler());
                    }
                })
                .bind(8080)
                .sync()
                .channel();

            System.out.println("Echo server listening on port 8080");
            serverChannel.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class EventTraceHandler extends ChannelDuplexHandler {
        private final AtomicLong sequence = new AtomicLong();

        private void log(ChannelHandlerContext ctx, String event) {
            Channel channel = ctx.channel();
            EventLoop loop = channel.eventLoop();
            String loopName = loop == null ? "not-registered" : loop.toString();
            boolean inEventLoop = loop != null && loop.inEventLoop();

            System.out.printf(
                "%s seq=%d thread=%s channel=%s remote=%s eventLoop=%s inEventLoop=%s event=%s%n",
                Instant.now(),
                sequence.incrementAndGet(),
                Thread.currentThread().getName(),
                channel.id().asShortText(),
                channel.remoteAddress(),
                loopName,
                inEventLoop,
                event
            );
        }

        @Override
        public void channelRegistered(ChannelHandlerContext ctx) throws Exception {
            log(ctx, "channelRegistered");
            ctx.fireChannelRegistered();
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) throws Exception {
            log(ctx, "channelActive");
            ctx.fireChannelActive();
        }

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object message) throws Exception {
            String type = message.getClass().getSimpleName();
            if (message instanceof ByteBuf) {
                type += "(bytes=" + ((ByteBuf) message).readableBytes() + ")";
            }
            log(ctx, "channelRead " + type);
            ctx.fireChannelRead(message);
        }

        @Override
        public void channelReadComplete(ChannelHandlerContext ctx) throws Exception {
            log(ctx, "channelReadComplete");
            ctx.fireChannelReadComplete();
        }

        @Override
        public void write(ChannelHandlerContext ctx, Object message, ChannelPromise promise)
                throws Exception {
            log(ctx, "write " + message.getClass().getSimpleName());
            ctx.write(message, promise);
        }

        @Override
        public void flush(ChannelHandlerContext ctx) throws Exception {
            log(ctx, "flush");
            ctx.flush();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) throws Exception {
            log(ctx, "channelInactive");
            ctx.fireChannelInactive();
        }

        @Override
        public void channelUnregistered(ChannelHandlerContext ctx) throws Exception {
            log(ctx, "channelUnregistered");
            ctx.fireChannelUnregistered();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) throws Exception {
            log(ctx, "exceptionCaught " + cause.getClass().getSimpleName()
                + ": " + cause.getMessage());
            ctx.fireExceptionCaught(cause);
        }
    }

    private static final class EchoHandler extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String message) {
            System.out.printf(
                "APP thread=%s channel=%s message=%s%n",
                Thread.currentThread().getName(),
                ctx.channel().id().asShortText(),
                message
            );
            ctx.writeAndFlush("echo: " + message + "\n");
        }
    }
}
```

Key points in the example:

- `EventTraceHandler` is instantiated per socket channel, so the `sequence` counter is per-connection.
- `channel.eventLoop()` shows the event loop assigned to the channel; `inEventLoop()` shows whether the current callback is running on that event loop.
- `EventTraceHandler` is placed before the decoders so `channelRead` usually sees raw `ByteBuf`. When writing outbound, events travel backward through the pipeline; `StringEncoder` converts the string to a `ByteBuf` before the trace handler logs it.
- `readableBytes()` only reads the number of readable bytes without modifying `readerIndex`. The handler forwards the exact message via `ctx.fireChannelRead(message)` and does not release it.
- `EchoHandler` receives a `String` after the decoder. `SimpleChannelInboundHandler` automatically handles releasing reference-counted inbound messages; in this example the message is already a `String`.

## 6. Running and Creating Multiple Connections

Start `EventLoopObservationServer`. Then open three separate terminals and connect to the same server:

```bash
ncat 127.0.0.1 8080
```

If your machine has `nc` instead of `ncat`, use:

```bash
nc 127.0.0.1 8080
```

In each terminal, send a few lines of text, such as `client-A-1`, `client-B-1`, and `client-C-1`. Each line ends with Enter so `LineBasedFrameDecoder` produces a frame. The server returns the corresponding `echo:` line. On Windows, `ncat` is usually installed with Nmap; on Linux or macOS, `nc` can be used if installed.

Observe the server logs and record the following mapping table. Fill in actual values from your run's logs, because channel assignment depends on the group and configuration in use.

| Connection | Channel ID | Thread | EventLoop |
|---|---|---|---|
| Client A | Value from log | Value from log | Value from log |
| Client B | Value from log | Value from log | Value from log |
| Client C | Value from log | Value from log | Value from log |

If two channels have the same thread/event loop, they share an event loop. Their callbacks will be executed sequentially on that thread. If channels have different threads/event loops, they can be processed concurrently. With two worker event loops and three clients, you may see one loop receiving multiple channels; do not expect each client to be split evenly or assigned in a fixed order.

Close each terminal with Ctrl+C. Look up `channelInactive` and `channelUnregistered` lines by channel ID to observe the connection closing process. The `seq` counter helps read the event order of a single channel even when logs from multiple channels interleave.

## 7. How to Read Logs Accurately

A log line contains the following fields:

| Field | How to Use |
|---|---|
| Timestamp (`Instant`) | Shows the wall-clock time of the log; useful for correlating connections. |
| `seq` | Monotonically increasing sequence number within an `EventTraceHandler`, i.e., within one channel in this example. |
| `thread` | Thread executing the callback. Multiple channels sharing a thread name usually share an event loop. |
| `channel` | Short ID helping group log lines belonging to the same connection. |
| `remote` | Client socket address, helping identify the connection. |
| `eventLoop` | The event loop object assigned to the channel. |
| `inEventLoop` | Result of checking whether the current callback is inside the channel's event loop. |
| `event` | Event name and extra info such as message type or byte count. |

The shortened example below only illustrates the log format; actual thread names, channel IDs, and interleaving order will differ:

```text
12:00:00.100 seq=1 thread=... channel=1a2b event=channelRegistered
12:00:00.101 seq=2 thread=... channel=1a2b event=channelActive
12:00:01.010 seq=3 thread=... channel=1a2b event=channelRead ByteBuf(bytes=12)
12:00:01.011 seq=4 thread=... channel=1a2b event=channelReadComplete
12:00:01.012 seq=5 thread=... channel=1a2b event=write ByteBuf
12:00:01.012 seq=6 thread=... channel=1a2b event=flush
```

Apply three rules when analyzing:

1. **Group by channel ID first.** Read `seq` for each channel to determine local ordering.
2. **Compare thread and event loop next.** Multiple channels having the same thread indicates they share an event loop in a default pipeline.
3. **Do not construct a global order from logs.** Events from two different channels can interleave; two different event loops can run concurrently. Timestamps only aid correlation and do not turn callbacks across multiple channels into a sequential chain guaranteed by Netty.

Additionally, `channelReadComplete` marks the end of a read batch at the transport layer. TCP is a byte stream, so a single read may contain part of a message, one message, or multiple messages. The frame decoder is responsible for splitting the byte stream into frames per the application protocol.

## 8. Experiments to Understand EventLoop Impact

**Experiment A — Two channels on the same event loop.** Open multiple connections until the logs show at least two channels sharing the same thread/event loop. Alternate sending lines from both clients. You will see their callbacks appear on that same thread, while each channel still maintains its own `seq` sequence.

**Experiment B — Two channels on two event loops.** Find two channels with different threads and send continuously from both. Logs may interleave in different ways across runs. This demonstrates that each event loop progresses independently and there is no global order between the two connections.

**Experiment C — Observing a handler blocking the event loop.** In a local test environment, temporarily add `Thread.sleep(2000)` inside `channelRead0` and send a line from one client. If another client is using the same worker event loop, that client's response may be delayed while the handler sleeps. Channels on another event loop generally continue progressing. Remove the sleep snippet after observing; never use such blocking in a real handler.

**Experiment D — Comparing inbound and outbound.** Send a line of text and locate the `channelRead`, `channelReadComplete`, `write`, and `flush` events. The trace handler sits before the decoders so inbound logs are at the byte layer; outbound logs appear after the encoder has converted the string to `ByteBuf`. This helps show how handler placement in the pipeline affects the observed message type.

When blocking work is required, use a dedicated executor. A processing flow pattern can be: copy necessary data into a thread-safe object, submit the blocking task to a worker executor, and then use `ctx.executor().execute(...)` to bring the result-writing operation back to the channel's executor. `ctx.executor()` here is used to return to the channel's executor, not to offload blocking work. If the background task holds a `ByteBuf`, manage `retain()`/`release()` explicitly; a simpler approach is usually converting the necessary content to a `String` or DTO before dispatching.

## 9. Common Observation Pitfalls

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Multiple channels have the same thread | They are assigned to the same event loop; this is normal behavior. | Compare channel ID, thread, and `channel.eventLoop()`. |
| A channel has multiple `channelRead` calls before one `channelReadComplete` | A single read batch can produce multiple messages or frames. | Compare logs at the `ByteBuf` layer with logs after the decoder. |
| Missing `channelActive` | Connection failed, channel closed early, or trace handler was added after the event occurred. | Check connect/bind errors and handler installation position. |
| Log lines from two clients interleave | Multiple channels share a loop or run on different loops. | Group by channel ID; do not infer global order. |
| Another client becomes slow when one client sends data | A handler may be blocking a shared event loop. | Compare event loop mapping and callback execution duration. |
| Missing `write` in trace | The trace handler is not on the outbound path of the write operation, or the operation did not traverse the expected pipeline. | Check where `write` is called and handler order in the pipeline. |

An important note when logging: do not call synchronous operations that can wait for I/O results, such as `future.sync()` or `await()`, on the very event loop executing the callback. Waiting this way can prevent the event loop from continuing to process the events needed to complete the future, leading to hangs or deadlocks. Inside handlers, prefer attaching asynchronous callbacks/listeners and letting the event loop keep running.

## 10. Reinforcement Exercises

1. Run the server with one worker event loop, open three clients, and record their channel IDs and threads. Why can all three connections share a single thread while still being served asynchronously?
2. Change the worker group to `new NioEventLoopGroup(4)`, run multiple times, and compare channel assignments. Which results stay stable, and which can vary?
3. Send multiple consecutive lines over a single connection. Explain why the number of `channelRead` and `channelReadComplete` calls does not necessarily equal the number of lines sent.
4. Describe the path of a `String` message from `EchoHandler` out to the socket and the path of bytes received from the socket to `EchoHandler`.
5. Perform the event loop-blocking handler experiment. Use logs to prove which client is affected and explain the connection to event loop sharing.
6. Add logging for `channelWritabilityChanged` and `channel.isWritable()` state to observe when the write queue crosses watermark thresholds. Why does a healthy event loop still need to control the amount of data written?

You have completed this lesson when you can use logs to map each channel to its event loop/thread, correctly explain event ordering within a channel, distinguish inbound/outbound directions, and pinpoint why a blocking handler can affect multiple connections on the same event loop.

# EventExecutorGroup Attached to a Handler

## 1. Problem: business tasks bottlenecking the EventLoop

In Netty, a `Channel` is registered with an `EventLoop`. The EventLoop handles networking duties such as receiving read/write events, invoking handlers in `ChannelPipeline`, and processing tasks submitted to itself. Many channels can share one EventLoop, so a long-running handler forces other channels on the same thread to wait.

For example, a TCP server receives an order lookup request. Framing and decoding messages are usually fast, but calling synchronous JDBC or an external SDK can take tens to hundreds of milliseconds. If invoked directly in `channelRead()` on the EventLoop, that wait simultaneously delays reads/writes and other network events.

Netty lets you **attach an `EventExecutorGroup` to a handler in the pipeline**:

````java
pipeline.addLast(businessGroup, "businessHandler", new BusinessHandler());
````

When configured this way, Netty shifts callback invocations for **this handler** to an executor belonging to `businessGroup`. Other handlers still run on their assigned executors; attaching a group does not change the EventLoop that owns the socket.

After this lesson, you should be able to explain the thread-switching mechanism, write a pipeline with offloading, choose group sharing scope, recognize queue risks, and manage executor lifecycles.

## 2. Distinguishing EventLoopGroup and EventExecutorGroup

| Component | Role in the example | What work does it run? |
| --- | --- | --- |
| Worker `NioEventLoopGroup` | Manages TCP channels | Receives network events, reads/writes sockets, and runs handlers without a separate executor |
| `EventExecutorGroup` | Interface for an executor group assignable to handlers | Provides executors to execute callbacks of group-attached handlers |
| `DefaultEventExecutorGroup` | An implementation suitable for general processing offload | Consists of multiple single-threaded executors; each context uses the executor chosen for it |
| `ChannelHandlerContext` (`ctx`) | Position of a specific handler in the pipeline | Exposes its executor via `ctx.executor()` and allows propagating events/writing data |

`DefaultEventExecutorGroup` has its own threads, separate from I/O threads. A single group can be **shared across many channels**; there is no need to create one group per connection. Attaching a group to one handler does not automatically move the entire pipeline onto that group.

````mermaid
flowchart LR
    A["TCP socket"] --> B["NioEventLoop<br/>reads data"]
    B --> C["Frame decoder<br/>and String decoder"]
    C -->|"enqueues event"| D["DefaultEventExecutorGroup<br/>BusinessHandler"]
    D -->|"ctx.writeAndFlush(...)"| E["Outbound encoder"]
    E --> F["NioEventLoop<br/>writes to socket"]
````

The arrow transitioning into `BusinessHandler` represents an executor switch. Calling `ctx.writeAndFlush(...)` is safe from the business thread; Netty coordinates the operation through outbound handlers and the I/O thread along the pipeline.

## 3. Attaching the group at the right pipeline position

Common usage in Netty 4.1:

````java
EventExecutorGroup businessGroup = new DefaultEventExecutorGroup(8);

// Inside ChannelInitializer.initChannel(...)
ChannelPipeline p = ch.pipeline();
p.addLast("frameDecoder", frameDecoder);
p.addLast("messageDecoder", messageDecoder);
p.addLast(businessGroup, "businessHandler", new BusinessHandler());
````

The key signature is `addLast(EventExecutorGroup group, String name, ChannelHandler handler)`. Netty picks an `EventExecutor` from the group for the `ChannelHandlerContext` when the handler is added. Callbacks targeting this context run on that executor, so with `DefaultEventExecutorGroup`, they are serialized on a single executor thread.

There are three limits to understand accurately:

1. **Offload scope is only the group-attached handler.** Preceding decoders still run on the EventLoop unless attached to a group. Heavy work placed in a decoder can still block I/O.
2. **Channels share the group's resources.** A single-threaded executor may serve contexts from multiple channels. A long blocking task still slows down other contexts sharing that executor, even though the EventLoop is freed.
3. **Handler ordering does not mean completion ordering of all asynchronous tasks.** Callbacks for the same context are queued and executed sequentially per standard executor semantics. If the handler launches multiple parallel async calls internally, results can complete in a different order.

Do not assume each channel gets its own dedicated business thread, or that all handlers sharing a group always run on the exact same thread.

## 4. Complete example: TCP order lookup

The example below uses a simple protocol: each message consists of a **4-byte big-endian length** followed by UTF-8 payload. A request looks like `GET A100`, and a response looks like `OK A100 CREATED`. A length-field decoder ensures partial, exact, or coalesced TCP reads containing multiple messages are framed properly.

Here `lookupBlocking()` intentionally sleeps 40 ms to **simulate** a synchronous database call. In production systems, replace it with a real repository/SDK with timeouts and concurrency limits, or use asynchronous APIs when possible.

````java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.DefaultEventExecutorGroup;
import io.netty.util.concurrent.EventExecutorGroup;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

public final class BusinessTaskServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();
        EventExecutorGroup businessGroup = new DefaultEventExecutorGroup(8);

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ChannelPipeline p = ch.pipeline();

                        // Inbound: split frames up to 64 KiB then decode UTF-8.
                        p.addLast("frameDecoder",
                            new LengthFieldBasedFrameDecoder(
                                64 * 1024, 0, 4, 0, 4));
                        p.addLast("stringDecoder",
                            new StringDecoder(StandardCharsets.UTF_8));

                        // Outbound flows from handler toward pipeline head:
                        // StringEncoder first, LengthFieldPrepender second.
                        p.addLast("lengthPrepender", new LengthFieldPrepender(4));
                        p.addLast("stringEncoder",
                            new StringEncoder(StandardCharsets.UTF_8));

                        // Only OrderHandler runs on businessGroup.
                        p.addLast(businessGroup, "orderHandler", new OrderHandler());
                    }
                });

            Channel server = bootstrap.bind(8080).sync().channel();
            System.out.println("Listening on TCP port 8080");
            server.closeFuture().sync();
        } finally {
            // Example resource shutdown; production must stop accepting requests
            // and wait for in-flight tasks per shutdown policy.
            businessGroup.shutdownGracefully().syncUninterruptibly();
            workerGroup.shutdownGracefully().syncUninterruptibly();
            bossGroup.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class OrderHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String raw)
                throws Exception {
            // Running on the handler's executor, not the I/O EventLoop.
            assert ctx.executor().inEventLoop();
            assert !ctx.channel().eventLoop().inEventLoop();

            if (!raw.startsWith("GET ")) {
                ctx.writeAndFlush("ERR expected GET <id>");
                return;
            }
            String id = raw.substring(4).trim();
            if (!id.matches("[A-Za-z0-9_-]{1,32}")) {
                ctx.writeAndFlush("ERR invalid id");
                return;
            }

            String status = lookupBlocking(id);
            ctx.writeAndFlush("OK " + id + " " + status);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }

    private static String lookupBlocking(String id)
            throws InterruptedException {
        TimeUnit.MILLISECONDS.sleep(40); // Simulates blocking I/O only for this lesson.
        return "CREATED";
    }
}
````

The example uses Netty 4.1 and Java classes. To test with a client, you must send binary frames with a 4-byte length prefix; sending plain text directly via `telnet` will not match the protocol. For example, the UTF-8 string `GET A100` is 8 bytes long and has the hex prefix `00 00 00 08`. The response `OK A100 CREATED` also gets a 4-byte length prefix added.

**Why are outbound encoders ordered as above?** Calling `ctx.writeAndFlush("OK ...")` in `OrderHandler` traverses outbound handlers located *before* it in the pipeline in reverse: `StringEncoder` converts `String` to `ByteBuf`, then `LengthFieldPrepender` adds the length prefix. Placing or invoking writes at the wrong position can bypass encoding.

**Why is there no `retain()` in the example?** `StringDecoder` has already created an independent `String` object. `SimpleChannelInboundHandler<String>` handles this data type without needing reference-count management like `ByteBuf`.

## 5. Event path and ordering guarantees

For a valid request, the processing chain is:

1. `NioEventLoop` reads bytes from the socket and invokes `LengthFieldBasedFrameDecoder`.
2. `StringDecoder` creates a Java string and forwards it via the inbound pipeline mechanism.
3. When the event reaches `OrderHandler`'s context, Netty enqueues the work onto the executor assigned from `businessGroup`.
4. The business executor invokes `channelRead0()`, waits for the lookup operation, then calls `ctx.writeAndFlush()`.
5. The response data is processed by encoders and handed to the transport to write to the socket.

Inside the handler you can observe:

````java
boolean onHandlerExecutor = ctx.executor().inEventLoop(); // true
boolean onIoEventLoop = ctx.channel().eventLoop().inEventLoop(); // false
````

The method name `inEventLoop()` can be misleading: for `ctx.executor()`, it checks whether execution is on **the thread of the executor bound to the context**, even if that executor does not manage the socket.

With `DefaultEventExecutorGroup`, a context runs callbacks sequentially on its selected executor; two consecutive requests entering the same handler do not run concurrently inside `channelRead0()`. However, one request blocking for 500 ms will force subsequent requests to wait in the queue. With many channels, latency also depends on how contexts are distributed across the group's executors.

If a handler launches a `CompletableFuture` and returns immediately, those futures may complete out of order. When the protocol requires sequential responses, ordering must be managed via request IDs/sequences or serialized processing, rather than relying solely on Netty's callback queuing.

## 6. Combining asynchronous business tasks

If the repository provides a truly async API, there is no need to make a blocking call on `DefaultEventExecutorGroup` just to wait for the result. You can complete on the callback thread and dispatch handler-private state updates back to `ctx.executor()`:

````java
// Inside a handler that has orderService.fetchAsync(id).
orderService.fetchAsync(id).whenComplete((result, error) -> {
    // Callback may run on an arbitrary thread.
    ctx.executor().execute(() -> {
        if (!ctx.channel().isActive()) {
            return;
        }
        if (error != null) {
            ctx.writeAndFlush("ERR lookup failed");
        } else {
            // Also a safe place to update handler-owned state.
            ctx.writeAndFlush("OK " + id + " " + result.status());
        }
    });
});
````

The snippet above illustrates switching back to the right executor; `orderService` and `result.status()` are hypothetical application APIs, not Netty APIs. `writeAndFlush()` itself can be called across threads, but marshaling the callback back to `ctx.executor()` keeps mutable handler data safe. You still must account for cancellation, timeouts, closed channels, and task rejection during shutdown.

Another option is using `ctx.channel().eventLoop().execute(...)` when you specifically need operations belonging to the channel's EventLoop; this is a **different** executor from `ctx.executor()` when the handler has been offloaded. Do not mix both thread types to mutate the same state without synchronization rules.

## 7. Reference counting and message lifecycle

When handling `ByteBuf` or `ByteBufHolder`, memory ownership must be tracked:

| Scenario | Handling approach |
| --- | --- |
| Forwarding message along the pipeline with `ctx.fireChannelRead(msg)` | Transfers ownership to the next handler; do not `release()` early |
| `SimpleChannelInboundHandler<ByteBuf>` finishes in `channelRead0()` | By default Netty auto-releases after callback |
| Retaining `ByteBuf` for an async task continuing **after the callback returns** | `retain()` before handing off, and `release()` exactly once in `finally` when task finishes |
| Converting `ByteBuf` to `String` or an independent DTO before async handling | Can be managed as regular Java objects; still need to bound data size |

**Attaching a group via `pipeline.addLast(group, ...)` does not mean you must manually `retain()` every event.** Netty dispatches the message to the handler as part of the pipeline. The need for `retain`/`release` arises when the application itself holds an extra reference beyond the callback lifetime or shares reference-counted data.

Do not spawn `new Thread(...)` inside `channelRead()` to process a `ByteBuf` while forgetting buffer lifecycles: doing so both loses control over thread counts and easily causes leaks or use-after-free bugs.

## 8. Backpressure: moving work does not eliminate load

`DefaultEventExecutorGroup(8)` only has at most 8 executors processing callbacks at any time. If requests arrive faster than they complete, pending tasks accumulate. With a connection continuously sending messages, the EventLoop can still read and enqueue more events into the group's queue even while `OrderHandler` has not finished prior work.

Operational safeguards usually need to work together:

- **Input limits:** bound frame length, in-flight request count, and connection count; bound business work with explicit rejection/overload policies.
- **Read throttling:** when backlog exceeds a threshold, temporarily pause reads with `channel.config().setAutoRead(false)` and re-enable with `setAutoRead(true)` once load subsides. Ensure a reliable re-enable path, handle connection closes, and avoid permanent stalls.
- **Downstream limits:** configure DB/HTTP timeouts, connection pools, and appropriate circuit breakers; do not let all executors get pinned by hanging calls.
- **Monitor congestion:** measure wait time before entering the handler, execution time, queued task count, in-flight requests, rejection rate, p95/p99 latency, thread count, and memory.
- **Outbound control:** `Channel.isWritable()` and `WriteBufferWaterMark` help detect write pressure; they **do not automatically bound** `businessGroup`'s task queue.

If each synchronous operation waits 40 ms on average, 8 executors can handle roughly 200 operations/second under ideal conditions, before accounting for overhead and latency variance. This is a capacity estimate, not a throughput guarantee. Increasing thread count without bound typically bottlenecks the database, increases context switching, and worsens p99 latency.

## 9. Choosing a strategy by work type

| Work | Appropriate setup | Reason |
| --- | --- | --- |
| Small header checks, light decoding, frame forwarding | Handler on EventLoop | Avoids thread-switching overhead |
| Synchronous JDBC/SDK with noticeable latency | Attach `DefaultEventExecutorGroup` to a dedicated handler, with timeouts and admission control | Avoids holding network threads while waiting on I/O |
| Fully async HTTP/DB client | Use callbacks/futures, avoid `join()` or `get()` on EventLoop | No need for a thread just to wait |
| CPU-heavy computation | Dedicated executor bounded to CPU resources | Isolates compute load from I/O |
| Very long jobs such as report exports or batch work | Move to a monitored job queue/service | Avoids holding pipelines and connections for minutes |

The group should be initialized per server or application component lifecycle and reused across connections. Creating `new DefaultEventExecutorGroup(...)` in `initChannel()` for each client makes thread count grow with connection count and makes shutdown difficult. Similarly, avoid sharing the same **stateful handler instance** across multiple channels unless designed safely (for instance, stateless handlers properly marked `@Sharable`).

Server shutdown must stop accepting new requests, drain or controllably cancel running tasks, close channels, and call `shutdownGracefully()` on both I/O and business groups. Shutting down executors too early can cause async callbacks and outbound responses to be rejected or dropped.

## 10. Common errors and self-verification

| Symptom | Possible cause | Check / fix |
| --- | --- | --- |
| EventLoop still blocked | Heavy work placed before offloaded handler, or `get()`/`join()` inside decoder | Take thread dumps, time each handler, verify `addLast(group, ...)` placement |
| Latency spikes under high traffic | Group queue grows, one executor occupied by slow tasks | Measure queue wait, p99, downstream timeouts, concurrency limits |
| Responses framed incorrectly | Wrong encoder order or writing from wrong context | Verify outbound traversal order and 4-byte length wire format |
| `IllegalReferenceCountException` or memory leak | Using `ByteBuf` after release, missing `retain`/`release` when held async | Check ownership, enable leak detection during testing |
| Abnormally high thread count | Creating a group per channel or spawning threads manually | Count groups/threads and switch to a shared group with clear lifecycle |
| Responses out of order | Multiple independent futures completing at different speeds | Use sequence/request IDs and an ordering policy when required by protocol |

To verify an implementation, run the server on a test port and check:

1. Send two valid frames over the same connection; each frame must decode and return a properly length-prefixed response.
2. Log thread names in the decoder and business handler; the decoder belongs to EventLoop, the business handler belongs to `DefaultEventExecutor`; in the business handler, `ctx.executor().inEventLoop()` is `true`.
3. Trigger a simulated slow query and open additional connections; observe that EventLoop can still read sockets while business backlog grows if the group runs out of executors.
4. Test frames exceeding 64 KiB, mid-flight disconnects, and server shutdown during processing; verify payload limits, cleanup, and shutdown behavior.

`EmbeddedChannel` is useful for testing decoders, encoders, and pipeline logic, but when an external executor is involved, calling `runPendingTasks()` on `EmbeddedChannel` **does not replace** waiting for and verifying `DefaultEventExecutorGroup` execution. Tests involving thread handoffs and concurrency should use bounded synchronization (such as `CountDownLatch`) or integration tests with real channels.

## 11. Self-assessment questions

1. Why can EventLoop-blocking work still exist in `StringDecoder` or earlier handlers even when `businessGroup` is attached to `OrderHandler`?
2. With 10,000 connections, does creating 10,000 `DefaultEventExecutorGroup` instances make sense? What limits does a shared 8-executor group have?
3. How does `ctx.executor()` differ from `ctx.channel().eventLoop()` inside an offloaded handler?
4. When retaining a `ByteBuf` to process after `channelRead0()` returns, what reference-counting operations must be performed?
5. If the database becomes 10x slower, is increasing the executor count enough to solve the problem? Where would you measure and limit load?

**Core takeaway:** `EventExecutorGroup` is a tool to attach an execution boundary to **a handler** in the Netty pipeline. Using it properly lets the EventLoop stay focused on I/O, while you must still manage downstream latency, queues, ordering, memory ownership, and group lifecycle to keep the system stable under load.

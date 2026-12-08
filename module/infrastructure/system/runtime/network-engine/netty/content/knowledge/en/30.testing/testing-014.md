# Testing Resource Leaks Across Repeated Connection Cycles

In a Netty application, a TCP connection working cleanly for a few seconds does not prove that resource lifecycles are managed properly. Bugs often surface only after hundreds or thousands of connect-and-close cycles: open channel counts creep upward, direct memory climbs erratically, `EventLoop` threads linger after shutdown, or `ByteBuf` instances remain with unreleased references.

This lesson constructs ways to test for those leaks in Netty clients and servers. It combines `EmbeddedChannel` handler tests, TCP loopback integration tests, reference count assertions, active-channel tracking, and `ResourceLeakDetector` for diagnostics.

## Learning objectives

After this lesson, you will be able to:

- Distinguish leaks of `ByteBuf`, `Channel`, and `EventLoop` from memory retained by allocators for reuse.
- Write tests verifying `ByteBuf` ownership via `refCnt()` and `release()`.
- Repeat connect, data-exchange, and close cycles to catch lingering resources.
- Shut down servers, channels, and `EventLoopGroup` instances safely even when tests fail.
- Correctly interpret `ResourceLeakDetector` warnings and pooled allocator memory metrics.

## 1. What is a resource leak in Netty?

Netty handles I/O asynchronously. A single connection traverses multiple objects with distinct lifecycles: `Channel`, pipeline handlers, `ByteBuf`, tasks scheduled on the `EventLoop`, and transport-managed resources. If an object is not released or closed on time, the application may run briefly yet degrade after many cycles.

| Resource | Common cause | Signs to check |
|---|---|---|
| `ByteBuf` | Calling `retain()` or `retainedDuplicate()` without a matching `release()`; handler keeping buffer past callback | `refCnt()` stays above 0 after ownership ends; leak detector reports forgotten buffer |
| `Channel` | Failing to close channel on success or error paths; closing client only while forgetting server child channels | Active channel count fails to return to baseline after clients disconnect |
| `EventLoopGroup` | Creating a new group per connection; forgetting `shutdownGracefully()` on service stop or test teardown | I/O threads persist; test process hangs |
| Periodic or delayed tasks | Failing to cancel `ScheduledFuture`; task retaining references to handler, channel, or app objects | Tasks keep firing after channel closed |
| Sockets and TLS resources | Failing to close channel or complete proper close sequence | File descriptors climb, connections linger, or native resources remain unreclaimed |

Do not conclude there is a leak solely because direct memory does not drop immediately after closing channels. `PooledByteBufAllocator` retains arenas and caches for reuse. Memory returned to the pool is not automatically returned to the OS right away. Therefore, distinguish:

- **Still-referenced buffers:** verifiable directly via reference counts in ownership-controlled tests.
- **Unclosed channels:** trackable via active channel sets and `closeFuture()`.
- **Allocator-retained memory:** observe trends over sufficiently long runs; a non-zero metric alone does not prove a leak.
- **Unreferenced but undetected leaks:** the leak detector may report only after garbage collection runs, so warnings need not appear right on the buggy line.

## 2. Principles for designing multi-cycle tests

A solid test models the full resource lifecycle:

1. Initialize `EventLoopGroup` instances and the server.
2. Open a client connection.
3. Exchange data and verify the response.
4. Close the client and wait for the server child channel to observe the close.
5. Repeat enough cycles for cumulative leaks to surface.
6. Verify zero active child channels remain.
7. Close the server and shut down all `EventLoopGroup` instances.

These principles keep results trustworthy:

- **Reuse `EventLoopGroup` across the loop.** One group serves many channels. Creating a new group per client causes the test itself to spawn many threads and skews leak measurements.
- **Wait on async events with bounded timeouts.** Use `sync()`, `get(timeout, unit)`, or wait on a condition with a deadline. Never rely on a fixed `sleep` and assume every channel closed.
- **Count resources on the right side.** Closing the client does not mean the server's child channel has already finished closing at that exact instant.
- **Clean up in `finally`.** Even if assertions or I/O fail, the server, child channels, and `EventLoopGroup` instances must still close.
- **Never block the `EventLoop`.** Test waits run on the test thread. Handlers on the `EventLoop` must not call `sleep()`, await futures synchronously, or run blocking I/O.

## 3. Testing ByteBuf ownership with EmbeddedChannel

`EmbeddedChannel` runs a pipeline in memory without opening real sockets. It is suitable for checking whether handlers retain or release `ByteBuf` according to rules.

Suppose a handler receives a buffer, forwards a duplicate with a retained reference, and lets `SimpleChannelInboundHandler` auto-release the input message:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class RetainedForwardingHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // Forwarded view gets an extra reference.
        // SimpleChannelInboundHandler releases msg after the callback.
        ctx.fireChannelRead(msg.retainedDuplicate());
    }
}
```

The test below invokes the handler repeatedly and verifies the final reference is freed:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class RetainedForwardingHandlerTest {

    @Test
    void releasesRetainedBuffersAcrossManyMessages() {
        EmbeddedChannel channel =
                new EmbeddedChannel(new RetainedForwardingHandler());

        try {
            for (int i = 0; i < 1_000; i++) {
                ByteBuf source =
                        Unpooled.buffer(Integer.BYTES).writeInt(i);

                channel.writeInbound(source);
                ByteBuf forwarded = channel.readInbound();

                try {
                    assertNotNull(forwarded);
                    assertEquals(1, forwarded.refCnt());
                    assertEquals(i, forwarded.readInt());
                } finally {
                    // readInbound() transfers buffer ownership to the test.
                    // The test must release the buffer after use.
                    if (forwarded != null && forwarded.refCnt() > 0) {
                        forwarded.release();
                    }
                }

                // source and forwarded share backing memory.
                // After the handler releases the input and the test releases
                // the forwarded copy, the reference count must be 0.
                assertEquals(0, source.refCnt());
            }
        } finally {
            // Reclaim any messages remaining in inbound/outbound queues.
            channel.finishAndReleaseAll();
        }
    }
}
```

Key details in this test:

- `retainedDuplicate()` creates a view with independent reader/writer indices while incrementing the shared backing memory's reference count.
- `SimpleChannelInboundHandler` auto-releases the input message after `channelRead0()` finishes.
- Calling `readInbound()` pulls the message from the queue, making the test responsible for releasing it.
- `finishAndReleaseAll()` cleans up remaining messages in the channel when the test ends.

If a handler extends `ChannelInboundHandlerAdapter`, Netty does not auto-release its input message. The handler must obey pipeline ownership rules: when forwarding a message as-is, transfer ownership to the next handler; when retaining an extra reference, pair it with a matching release. Never add `release()` mechanically, as doing so can free the buffer before downstream handlers read it.

## 4. Multi-cycle TCP integration tests

Handler tests cannot catch every bug during socket creation and teardown. You need a loopback test running real Netty client and server instances in-process. The test below executes 300 cycles of connecting, sending an integer, receiving the echo, and closing the client.

The example uses JUnit 5 and Netty 4.1. `FixedLengthFrameDecoder` is installed on both sides so the test does not rely on the false assumption that one TCP write always equals one TCP read. TCP is a byte stream; data may be split or coalesced across reads.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.FixedLengthFrameDecoder;
import org.junit.jupiter.api.Test;

import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.time.Duration;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

class RepeatedConnectionResourceTest {

    @Test
    void releasesConnectionResourcesAfterManyCycles() throws Exception {
        int cycles = 300;

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);
        EventLoopGroup clients = new NioEventLoopGroup(1);

        Set<Channel> serverChildren = ConcurrentHashMap.newKeySet();
        Channel server = null;

        try {
            server = new ServerBootstrap()
                    .group(boss, workers)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            serverChildren.add(ch);
                            ch.closeFuture().addListener(
                                    future -> serverChildren.remove(ch));

                            ch.pipeline()
                                    .addLast(new FixedLengthFrameDecoder(
                                            Integer.BYTES))
                                    .addLast(new SimpleChannelInboundHandler<ByteBuf>() {
                                        @Override
                                        protected void channelRead0(
                                                ChannelHandlerContext ctx,
                                                ByteBuf msg) {
                                            // Retain reference for outbound message.
                                            // Handler auto-releases inbound message
                                            // when callback ends.
                                            ctx.writeAndFlush(
                                                    msg.retainedDuplicate());
                                        }
                                    });
                        }
                    })
                    .bind(new InetSocketAddress(
                            InetAddress.getLoopbackAddress(), 0))
                    .sync()
                    .channel();

            InetSocketAddress address =
                    (InetSocketAddress) server.localAddress();

            for (int i = 0; i < cycles; i++) {
                CompletableFuture<Integer> response =
                        new CompletableFuture<>();

                Channel client = new Bootstrap()
                        .group(clients)
                        .channel(NioSocketChannel.class)
                        .option(
                                io.netty.channel.ChannelOption.CONNECT_TIMEOUT_MILLIS,
                                3_000)
                        .handler(new ChannelInitializer<SocketChannel>() {
                            @Override
                            protected void initChannel(SocketChannel ch) {
                                ch.pipeline()
                                        .addLast(new FixedLengthFrameDecoder(
                                                Integer.BYTES))
                                        .addLast(new SimpleChannelInboundHandler<ByteBuf>() {
                                            @Override
                                            protected void channelRead0(
                                                    ChannelHandlerContext ctx,
                                                    ByteBuf msg) {
                                                response.complete(msg.readInt());
                                            }

                                            @Override
                                            public void exceptionCaught(
                                                    ChannelHandlerContext ctx,
                                                    Throwable cause) {
                                                response.completeExceptionally(cause);
                                                ctx.close();
                                            }
                                        });
                            }
                        })
                        .connect(address)
                        .sync()
                        .channel();

                try {
                    // After writeAndFlush, pipeline/transport owns
                    // the outbound ByteBuf.
                    client.writeAndFlush(Unpooled.copyInt(i)).sync();

                    assertEquals(
                            i,
                            response.get(5, TimeUnit.SECONDS).intValue());
                } finally {
                    client.close().sync();
                }
            }

            // All clients closed; wait for server child channels to finish closing.
            assertTrue(
                    awaitEmpty(serverChildren, Duration.ofSeconds(5)),
                    "Server still has active child channels: "
                            + serverChildren.size());
        } finally {
            if (server != null) {
                server.close().syncUninterruptibly();
            }

            // Close any remaining child channels if the test failed midway.
            for (Channel child : serverChildren) {
                child.close().syncUninterruptibly();
            }

            clients.shutdownGracefully(0, 5, TimeUnit.SECONDS)
                    .syncUninterruptibly();
            workers.shutdownGracefully(0, 5, TimeUnit.SECONDS)
                    .syncUninterruptibly();
            boss.shutdownGracefully(0, 5, TimeUnit.SECONDS)
                    .syncUninterruptibly();
        }
    }

    private static boolean awaitEmpty(
            Set<Channel> channels,
            Duration timeout) throws InterruptedException {

        long deadline = System.nanoTime() + timeout.toNanos();

        while (!channels.isEmpty() && System.nanoTime() < deadline) {
            // This runs on the test thread, not the EventLoop.
            Thread.sleep(10);
        }

        return channels.isEmpty();
    }
}
```

This test verifies several critical properties:

- Every connection exchanges data successfully before closing.
- The client channel closes inside `finally` on every cycle.
- The server adds child channels to a tracking set upon initialization and removes them when `closeFuture()` completes.
- After the loop, the test waits with a bounded timeout for the child channel set to empty.
- Whether the test passes or fails, the server and all `EventLoopGroup` instances shut down.

In production, you can use a `ChannelGroup` to manage related channels. The test uses `Set<Channel>` to make child-channel tracking and the verification condition explicit. If the system has multiple channel types or close listeners, track the exact scope owned by the application.

## 5. Using ResourceLeakDetector properly

Netty provides `ResourceLeakDetector` to detect reference-counted objects reclaimed by the garbage collector while their reference counts were never properly released.

You can enable strict checking for a dedicated test run via a JVM system property:

```text
-Dio.netty.leakDetection.level=paranoid
```

Common levels:

| Level | How it works | When to use |
|---|---|---|
| `DISABLED` | Disables leak detection | Only with an explicit operational reason |
| `SIMPLE` | Samples a subset of allocations, low overhead | Normal application runtime |
| `ADVANCED` | Samples and stores recent access traces | Investigation in test or staging environments |
| `PARANOID` | Tracks every allocation in scope | Dedicated investigation test suites willing to pay the overhead |

The leak detector is a diagnostic aid, not a synchronous per-cycle assertion. Warnings can appear late because detection depends on garbage collection. A buffer still held in a collection or object field may never be GC'd for the detector to report. Therefore:

- Use `refCnt()` to assert ownership in controlled tests.
- Use the leak detector to locate allocation sites and access trails for forgotten buffers.
- Inspect logs after tests run; never treat the absence of logs right after a loop as absolute proof against leaks.
- Never enable `PARANOID` globally across production workloads due to significant overhead.
- Because the detector level is global configuration, avoid toggling it across tests running in parallel. Preferably set it on the JVM before the test suite starts.

## 6. Monitoring memory, channels, and threads

Reference counts only answer questions about a specific buffer. A multi-cycle test should monitor additional application-level metrics.

### Active channels

Record active channel counts before and after each batch. For TCP servers, count accepted child channels, not only the listening channel. After all clients close and the server finishes handling close events, child channel counts must return to baseline.

### EventLoops and threads

An `EventLoopGroup` must have a clear lifecycle. When the component owning the group stops, call `shutdownGracefully()` and await its future. If a test creates a new group per cycle, rising thread counts are caused by the test itself rather than a server bug.

Never shut down a shared group after every client. Groups typically outlive individual channels and shut down only when their owning component stops.

### Heap and direct memory

If the application uses `PooledByteBufAllocator`, observe allocator metrics such as `PooledByteBufAllocator.DEFAULT.metric().usedDirectMemory()`. Check which allocator the channel actually uses; the application may configure a dedicated allocator instead of the default singleton.

Never assert that `usedDirectMemory()` equals 0 after closing all connections. The pool can keep allocated chunks. A better evaluation method is:

1. Run a warm-up batch so the allocator and caches stabilize.
2. Record metrics after consecutive batches of equal cycle count.
3. Compare trends across batches.
4. Investigate if memory keeps climbing steadily, channel or thread counts fail to return to baseline, or leak warnings appear.

Allocator metrics should be read alongside reference counts, channel counts, and logs. Never rely on a single memory number to conclude whether a leak exists.

### Sockets and file descriptors

In CI or staging, track process socket/file descriptor counts before and after tests. On supported OSes, inspect them via process tools or OS metrics. Compare only after close operations finish; readings taken immediately after issuing a close reflect transient states.

## 7. Mistakes that skew tests

**Testing only one connection.** One passing connection proves basic flow works, not whether resources accumulate over repetitions. Run many cycles and observe trends.

**Closing only the client.** Server child channels close asynchronously. Track child channel `closeFuture()` and wait with a deadline before drawing conclusions.

**Forgetting to release messages pulled from EmbeddedChannel.** After `readInbound()` or `readOutbound()`, the test owns the message and must release it. `finishAndReleaseAll()` only clears messages still sitting in channel queues.

**Releasing buffers twice.** Once a handler transfers ownership to another handler, never release again unless you retained a separate handle. Calling `release()` at the wrong time triggers `IllegalReferenceCountException`.

**Keeping messages past callbacks without retaining.** `SimpleChannelInboundHandler` auto-releases messages after the callback. To use data later, retain an appropriate reference or copy needed bytes before the callback ends.

**Treating pooled memory metrics as live bytes.** Allocators keep memory for reuse; a non-zero metric does not mean buffers are improperly retained.

**Creating an EventLoopGroup per connection.** This inflates threads, wastes resources, and measures an unrealistic lifecycle. Use shared groups across channels and shut them down at component teardown.

**Blocking the EventLoop for test waits.** Synchronous waits inside handlers can stall I/O and cause tests themselves to time out. Wait only from the test thread or a dedicated coordinator thread.

## 8. Integrating tests into CI

Tests can be structured into three layers with increasing cost:

| Layer | Contents | When to run |
|---|---|---|
| Handler tests | `EmbeddedChannel`, reference counts, message release | Every test run and pull request |
| Integration tests | Loopback server/client, hundreds to thousands of cycles, verify channel close | Every pull request or CI pipeline |
| Soak tests | Long multi-batch runs tracking channels, threads, allocator metrics, and file descriptors | Scheduled runs or pre-release |

Overall flow:

```mermaid
flowchart TD
    A["Initialize EventLoopGroup and server"] --> B["Open client and exchange data"]
    B --> C["Close client"]
    C --> D["Wait for server child channel to close"]
    D --> E{"More cycles?"}
    E -- "Yes" --> B
    E -- "No" --> F["Confirm channels return to baseline"]
    F --> G["Close server and shut down EventLoopGroup"]
    G --> H["Inspect leak logs and correlate metrics"]
```

When a test fails, identify the resource category before fixing:

- If `refCnt()` remains positive, trace `retain()`, `retainedDuplicate()`, `readInbound()`, and ownership handoffs.
- If child channels remain active, trace connection close paths, listeners, and exception handling on both client and server.
- If threads linger, identify what created the `EventLoopGroup` and where `shutdownGracefully()` is called.
- If direct memory climbs, correlate allocator metrics with channel counts, reference counts, and leak logs across batches.

## 9. Practice exercises

1. Replace `retainedDuplicate()` in `RetainedForwardingHandler` by forwarding `msg` without acquiring an extra reference. Analyze why that is unsafe with `SimpleChannelInboundHandler`.
2. Create a handler that intentionally calls `retain()` and omits `release()`. Run tests with leak detection set to `PARANOID`, observe logs, and explain why warnings may appear delayed.
3. Increase TCP cycle count from 300 to 2,000. Record child channel counts after each batch and verify they return to empty.
4. Temporarily remove `client.close().sync()` in the test, observe `awaitEmpty()`, and explain why server child channels remain open.
5. Add an exception-handling branch in the client handler. Ensure the future completes exceptionally, the channel closes, and `EventLoopGroup` still shuts down if the test fails.

## 10. Completion criteria

You have completed the practice when tests can prove that:

- Handlers leave no lingering `ByteBuf` references after processing.
- Repeated consecutive TCP cycles still send and receive data accurately.
- Server child channels close after clients finish.
- The server and `EventLoopGroup` instances shut down even when assertions fail.
- The leak detector reports no forgotten buffers during diagnostic runs.
- Memory metrics are interpreted according to pooling behavior rather than mistaken for live buffer counts.

A trustworthy multi-cycle test combines `ByteBuf`-level ownership assertions, connection-level channel tracking, and application-level `EventLoop` lifecycle management. These three layers of evidence uncover cumulative leaks that single-connection tests routinely miss.

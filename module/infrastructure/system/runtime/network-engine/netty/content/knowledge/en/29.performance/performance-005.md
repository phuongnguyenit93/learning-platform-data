# Batching, Flush, and System Call Count in Netty

## 1. The Performance Problem

A Netty server receives many small TCP frames and returns a response for each frame. If a handler calls `writeAndFlush()` after every response, the application can generate thousands of flush requests per second. With messages of only a few dozen bytes, the overhead of traversing the pipeline, managing buffers, and attempting socket writes can outweigh the payload cost itself. **Batching** allows grouping multiple `write()` calls before calling `flush()` to reduce overhead, though latency, memory, and backpressure must remain under control.

This belongs to the **Performance** chapter in the `RUNTIME_NETWORK_ENGINE_NETTY` module: asynchronous network client/server programming with Netty using `EventLoop`, `Channel`, pipeline handlers, codecs, `ByteBuf`, TCP/UDP transports, backpressure, and `EmbeddedChannel` testing. This knowledge is valuable when building gateways, push messaging systems, brokers, telemetry collectors, and RPC services.

Lesson objectives:

- Distinguish `write`, `flush`, `writeAndFlush`, and when `ChannelFuture` completes.
- Understand why batching *can* reduce syscalls, while one flush does not equal one syscall or one TCP packet.
- Choose batch limits by message count, byte size, and maximum delay while keeping latency within SLA.
- Build a handler that automatically flushes by threshold and timeout, ensuring unsent messages are never stranded indefinitely.
- Test behavior with `EmbeddedChannel` and measure actual performance on the target transport.

## 2. Write, Flush, and the Outbound Buffer

| Operation | What Netty Does | Key Point to Remember |
| --- | --- | --- |
| `ctx.write(msg)` | Sends `msg` through the outbound pipeline and queues it waiting to be flushed | Does not yet instruct Netty to push immediately to the transport |
| `ctx.flush()` | Marks pending data as flushable and asks the transport to attempt writing | May trigger zero syscalls or multiple syscalls depending on conditions |
| `ctx.writeAndFlush(msg)` | Combines the two steps above | Simple for responses needing immediate dispatch; excessive calls can add overhead |

In Netty, outbound handlers are invoked backward toward the head of the pipeline. `ctx.write(msg)` starts from the current context, whereas `channel.write(msg)` starts from the tail of the pipeline. If an encoder or `SslHandler` is present, handler placement can alter what gets batched and when it is converted to bytes.

~~~text
Application / business handler
       | write(A), write(B), write(C)
       v
Outbound handlers / encoder
       |
       v
ChannelOutboundBuffer
   unflushed entries
       |   flush()
       v
   flushed entries
       |   Netty attempts write / writev / send...
       v
Kernel socket send buffer -> network -> peer
~~~

A single `flush()` does not mean bytes have reached the receiving application. When a write's `ChannelFuture` succeeds, that is the outcome of Netty's outbound operation; the peer application may not have received or processed the data yet. If business-level processing guarantees are required, the protocol must provide a separate ACK response or equivalent confirmation mechanism.

**TCP is a byte stream without message boundaries.** Calling `write(A)` and `write(B)` followed by one `flush` does not ensure the receiver always reads two separate frames. It might read `AB` in one read, or split A/B across multiple reads. Use codecs like `LengthFieldPrepender` and `LengthFieldBasedFrameDecoder` to define frame boundaries. With UDP, each `DatagramPacket` remains a separate datagram; flushing multiple datagrams does not merge them into one.

## 3. Relationship Between Batching and Syscall Count

A write operation can incur costs traversing the outbound pipeline, creating or processing `EventLoop` tasks, checking the socket, copying data, updating kernel buffers, and issuing syscalls. Netty can leverage **gathering writes** to send multiple buffers in one syscall such as `writev` on supported transports; actual buffer and byte counts written remain constrained by OS limits, send buffer sizes, and the peer's receive capacity.

Therefore, **flush count does not equal syscall count**:

- One flush can send multiple buffers in a single syscall.
- One flush can require multiple syscalls if data is large or the socket accepts only a partial write.
- One flush may write zero bytes if the socket is congested.
- Netty may coalesce some operations running on the same EventLoop turn; TLS and codecs also change buffer sizes and grouping.

Example calculation for a connection emitting steadily at 10,000 messages/second, 100 bytes per message:

| Strategy | Estimated Flush Requests/sec | Trade-off |
| --- | ---: | --- |
| `writeAndFlush` per message | 10,000 | No deliberate waiting to form batches |
| Flush when 20 messages accumulate | 500 | First message waits roughly 2 ms under steady emission |
| Flush at 20 messages **or** after 5 ms | ~500 under the above assumption | Provides a deadline during sparse traffic periods |

The 10,000/500 figures above are **estimated flush calls**, not actual syscalls or packet counts. If the rate drops to 100 messages/second, a 20-message batch could force the first message to wait nearly 200 ms. Thus a time limit is often just as important as a count limit.

Batching can boost throughput and lower CPU usage, but also keeps `ByteBuf`s in the outbound buffer longer, raising p95/p99 latency and risking large queues if the producer writes faster than the network drains.

## 4. Simple Approach: Flush After a Read Cycle

In a TCP echo service, you can write responses for each received frame and flush only when Netty finishes an inbound read batch (`channelReadComplete`):

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class FlushOnReadCompleteEcho
        extends ChannelInboundHandlerAdapter {

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Transfer message ownership to the outbound write.
        ctx.write(msg);
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        ctx.flush();
        ctx.fireChannelReadComplete();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        ctx.close();
    }
}
~~~

Netty may invoke `channelRead` multiple times before a single `channelReadComplete`. Receiving N messages in the same read cycle produces N `write` calls and one `flush`. When forwarding an inbound `ByteBuf` to outbound via `ctx.write(msg)`, do not `release` the buffer again in the handler; reference count responsibility passes to the outbound pipeline.

`channelReadComplete` marks the boundary of a read cycle, **not** necessarily a business request boundary. This works well for illustrating and optimizing echo, but does not cover servers proactively pushing data without inbound reads. For HTTP, ensure proper request/response and codec handling; never apply raw echoing to HTTP messages.

## 5. Handler Batching by Count, Deadline, and Explicit Flush

When an application sends data continuously without relying on `channelReadComplete`, an outbound handler can decide when to flush. The illustrative implementation below uses **one instance per Channel**, keeps state on that channel's `EventLoop`, and flushes when:

1. `maxMessages` unflushed writes have accumulated.
2. `maxDelayMillis` has elapsed since the batch's first message.
3. `Channel.isWritable()` returns false, pushing pending data to the transport while signaling the producer to apply backpressure.
4. Another handler or caller invokes `flush()` explicitly.

Example for Netty 4.1.x with Java 17:

~~~java
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;

import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class BatchingFlushHandler extends ChannelDuplexHandler {

    private final int maxMessages;
    private final long maxDelayMillis;
    private int pendingMessages;
    private ScheduledFuture<?> flushTask;

    public BatchingFlushHandler(int maxMessages, long maxDelayMillis) {
        if (maxMessages < 1 || maxDelayMillis < 1) {
            throw new IllegalArgumentException("limits must be positive");
        }
        this.maxMessages = maxMessages;
        this.maxDelayMillis = maxDelayMillis;
    }

    @Override
    public void write(ChannelHandlerContext ctx, Object msg,
                      ChannelPromise promise) throws Exception {
        // Preserve caller's promise; pipeline takes ownership of msg.
        ctx.write(msg, promise);
        pendingMessages++;

        if (pendingMessages >= maxMessages || !ctx.channel().isWritable()) {
            flushNow(ctx);
        } else if (flushTask == null) {
            // Deadline starts when the batch receives its first message.
            flushTask = ctx.executor().schedule(() -> {
                flushTask = null;
                if (pendingMessages > 0 && ctx.channel().isActive()) {
                    flushNow(ctx);
                }
            }, maxDelayMillis, TimeUnit.MILLISECONDS);
        }
    }

    @Override
    public void flush(ChannelHandlerContext ctx) throws Exception {
        // Explicit flush requests are always honored.
        flushNow(ctx);
    }

    private void flushNow(ChannelHandlerContext ctx) {
        cancelTimer();
        pendingMessages = 0;
        ctx.flush();
    }

    private void cancelTimer() {
        ScheduledFuture<?> old = flushTask;
        flushTask = null;
        if (old != null) {
            old.cancel(false);
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        cancelTimer();
        pendingMessages = 0;
        super.channelInactive(ctx);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) throws Exception {
        // If removed while channel is still active, flush remaining items.
        if (pendingMessages > 0 && ctx.channel().isActive()) {
            flushNow(ctx);
        } else {
            cancelTimer();
            pendingMessages = 0;
        }
        super.handlerRemoved(ctx);
    }
}
~~~

In a length-prefixed TCP pipeline, this handler can be placed just before the business handler along the inbound order:

~~~java
// Snippet inside ChannelInitializer<SocketChannel>.initChannel:
ch.pipeline()
    .addLast("frameDecoder",
        new io.netty.handler.codec.LengthFieldBasedFrameDecoder(
            64 * 1024, 0, 4, 0, 4))
    .addLast("frameEncoder",
        new io.netty.handler.codec.LengthFieldPrepender(4))
    .addLast("batchFlush", new BatchingFlushHandler(32, 2))
    .addLast("business", new BusinessHandler());
~~~

`BusinessHandler` is an application-defined handler. When it calls `ctx.write(response)`, the outbound event flows backward through `batchFlush` and then `frameEncoder`. The handler above counts messages **before the encoder serializes them to bytes**; if you need an exact cap on total outbound bytes, account on encoded objects or estimate frame sizes separately. When the business handler calls `ctx.writeAndFlush(response)`, the explicit `flush()` triggers the batching handler immediately, so data is **not delayed further**.

`ctx.executor().schedule(...)` only schedules on the EventLoop. Tasks can run late if the EventLoop is overloaded or blocked; `maxDelayMillis` is a target wait, not a real-time guarantee. Never use `Thread.sleep()` to batch messages on an EventLoop. Each channel must have its own handler instance because `pendingMessages` and `flushTask` are per-connection state; do not mark this handler `@Sharable`.

The handler does not keep its own list of `ByteBuf`s, instead forwarding `msg` down the pipeline via `ctx.write`; it must not `release()` again. If the socket closes before writing finishes, pending promises can fail. In production applications, also cap **pending byte count**, maximum frame size, business deadlines, and producer throttling. Counting message count alone is unsafe when individual messages can be huge.

## 6. Batching Must Cooperate with Backpressure

Batching does not solve a producer writing faster than the socket can send. `Channel.isWritable()` reflects writability based on pending outbound data and watermarks. When writable turns false, producers should throttle or pause sending; continuing to generate millions of messages will bloat memory regardless of how often the handler flushes.

Example watermark configuration on `ServerBootstrap`:

~~~java
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;

bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
~~~

The first value is the **low watermark**, and the second is the **high watermark**. You can monitor `channelWritabilityChanged` to notify producers to pause when `!channel.isWritable()` and resume once writable again; depending on the model, toggle `AUTO_READ` to throttle inbound traffic generating responses. Understand that the outbound high watermark is not a hard memory cap; applications must still bound pending work, queues outside Netty, and unprocessed data.

Latency-sensitive payloads such as heartbeats, error notices, urgent RPC responses, or the final message of a transaction should flush immediately or use a priority path. When sending a final message before closing a connection, close after `writeAndFlush()` completes:

~~~java
import io.netty.channel.ChannelFutureListener;

// response was created by the application and ownership transferred to outbound:
ctx.writeAndFlush(response)
   .addListener(ChannelFutureListener.CLOSE);
~~~

Do not close the channel before flushing the final data. Still, a successful `ChannelFuture` does not prove the peer decoded or processed the message; business confirmation requires protocol-level ACKs, retry/idempotency, or application signals.

## 7. Batching, Nagle, TCP_NODELAY, TLS, and UDP

| Mechanism | Layer | Effect | Limitation |
| --- | --- | --- | --- |
| Netty `write/flush` batching | Application / pipeline | Groups outbound ops and controls when writes are attempted | Does not dictate exact syscalls or TCP packets |
| TCP Nagle | TCP stack | May delay small segments while unACKed data is in flight | Does not replace application deadlines |
| `TCP_NODELAY=true` | TCP socket | Disables Nagle to remove one source of small-packet delay | Does not turn every `write` into one packet |
| Gathering write (`writev` when supported) | Transport / syscall | Can transmit multiple buffers in one syscall | Bounded by iovec, byte, socket, and partial-write limits |
| `SslHandler` / TLS record | TLS | Encrypts and frames before writing to socket | Does not maintain a 1–1 ratio between writes, flushes, and TLS records |

A low-latency app may enable `TCP_NODELAY`, yet batching still helps cut overhead even with Nagle disabled. Conversely, enabling Nagle does not replace enforcing application latency deadlines.

With TCP, send buffer sizes, network congestion, and how Netty runs on NIO/epoll/kqueue affect results. With TLS, one Java batch does not necessarily map to one TLS record; measure the real configuration. With UDP, each `DatagramPacket` preserves datagram boundaries, and you must watch MTU and fragmentation risk; never assume flushing multiple datagrams merges them into a single datagram.

## 8. Testing Behavior with EmbeddedChannel

`EmbeddedChannel` simulates the Netty pipeline path and lets you retrieve outbound messages without opening real sockets. The tests below verify two cases: messages waiting until an explicit `flush`, and automatic flushing when three messages arrive.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.embedded.EmbeddedChannel;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class BatchingFlushHandlerTest {

    private static ByteBuf bytes(String data) {
        return Unpooled.copiedBuffer(data, StandardCharsets.UTF_8);
    }

    @Test
    void explicitFlushSendsPendingMessages() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new BatchingFlushHandler(3, 1000));
        try {
            ChannelFuture first = channel.write(bytes("A"));
            ChannelFuture second = channel.write(bytes("B"));

            assertFalse(first.isDone());
            assertFalse(second.isDone());
            assertNull(channel.readOutbound());

            channel.flush();

            assertTrue(first.isSuccess());
            assertTrue(second.isSuccess());
            ByteBuf a = channel.readOutbound();
            ByteBuf b = channel.readOutbound();
            assertNotNull(a);
            assertNotNull(b);
            try {
                assertEquals("A", a.toString(StandardCharsets.UTF_8));
                assertEquals("B", b.toString(StandardCharsets.UTF_8));
            } finally {
                a.release();
                b.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void thresholdFlushesWithoutCallerFlush() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new BatchingFlushHandler(3, 1000));
        try {
            channel.write(bytes("1"));
            channel.write(bytes("2"));
            assertNull(channel.readOutbound());

            channel.write(bytes("3"));  // Reached 3 -> auto-flush.

            for (String expected : new String[]{"1", "2", "3"}) {
                ByteBuf outbound = channel.readOutbound();
                assertNotNull(outbound);
                try {
                    assertEquals(expected,
                        outbound.toString(StandardCharsets.UTF_8));
                } finally {
                    outbound.release();
                }
            }
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

To test timeouts, use time-control/scheduled-task APIs supported by your `EmbeddedChannel` version or an integration test with controlled timing. Avoid calling `Thread.sleep()` and asserting millisecond-exact scheduler firing. Also test closing the channel with pending messages, removing the handler while messages are pending, write failures, and out-of-order completion callbacks.

`EmbeddedChannel` verifies batching behavior and pipeline message ordering, **not** kernel socket buffers, TCP packetization, TLS records, real syscalls, or network congestion. Verify performance gains on the real transport.

## 9. Measuring Performance and Choosing Parameters

Establish a baseline with identical hardware, JVM, Netty version, transport, connection count, message size, TLS settings, `TCP_NODELAY`, workload, and measurement duration. Warm up before recording data, change one variable at a time, and repeat runs to guard against noise. Do not enable debug logging per message during measurements, as logging can dominate CPU.

| Metric | Purpose |
| --- | --- |
| Throughput (messages/s, bytes/s), CPU/EventLoop | Determine whether batching increases capacity or lowers CPU |
| p50, p95, p99 end-to-end latency | Check whether batching wait exceeds SLA |
| Time from `write` to write completion, flush wait time | Separate batching delay from network/peer latency |
| Flushes/s, `write`/`writev`/`sendmsg` syscalls/s, bytes/syscall | Verify the reduced I/O overhead hypothesis |
| Pending outbound bytes, `isWritable`, direct memory | Detect queuing, producer/consumer imbalance, and OOM risk |
| Write errors, disconnects, event-loop lag | Check whether throughput gains hurt stability |

You can use JFR or async-profiler to inspect CPU, allocations, and EventLoop time; an independent load generator for latency; and eBPF or syscall tracing tools on Linux in a lab. Syscall tracing adds overhead too, so do not extrapolate from a single trace. Syscall counts depend on the OS and Netty transport (NIO, epoll, kqueue, and variants).

Initial test matrix:

| Workload Type | Starting Configuration to Test | Watch Closely |
| --- | --- | --- |
| Low-latency RPC | `writeAndFlush` or batch with very short deadline | p99, timeouts, SLA |
| High-rate small message stream | `maxMessages=16–64`, deadline 1–5 ms | Throughput, CPU, pending bytes, p95/p99 |
| Large or highly variable messages | Add byte cap and frame cap alongside message cap | Direct memory, partial writes, writability |
| Bursty/sparse traffic that goes idle | Flush by deadline from the first message | Messages stranded in outbound buffer |
| Congested socket | Pause or throttle producer | Queues, memory, unwritable duration |

These are **reference starting points for experiments**, not fixed optimal values. A batch of 32 messages may be tiny at 40 bytes/message, yet huge at 1 MiB/message. When latency requirements are strict, deadlines and priority flush policies matter more than minimizing flush count.

## 10. Common Operational Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Server calls `write` but client receives no response | Missing flush or message threshold not reached | Always enforce a deadline, flush at transaction end, test with `EmbeddedChannel` |
| Throughput rises, p99 spikes sharply | Batch too large or flush timer too long | Reduce batch/deadline, flush critical responses immediately |
| Direct memory grows continuously | Producer faster than transport; missing byte/queue cap | Cap input, throttle producer when unwritable, monitor pending bytes |
| Syscalls do not drop proportionally to flushes | Netty or kernel already coalesces, TLS, partial writes | Measure actual syscalls and account for transport |
| `IllegalReferenceCountException` | `ByteBuf` released too early or multiple times | Clarify ownership on `write`, audit error paths and callbacks |
| Flushed yet peer has not processed | Data still in kernel/network, or incomplete frame | Check decoder, futures, timeouts, and business ACKs |
| Timers frequently fire late | EventLoop blocked or overloaded | Profile handlers, avoid blocking I/O, scale capacity or shed load |
| Closing channel loses the last message | Calling `close` while messages remain unflushed | Use `writeAndFlush(...).addListener(CLOSE)` and handle failures |

Remember that sometimes **no batching** is the right choice—for example, when each connection sends only one small message and responses must go out immediately. Optimizations should follow profilers, load test data, and business requirements.

## 11. Practice Exercises

1. Build a TCP server with `LengthFieldBasedFrameDecoder` and the echo handler from Section 4. Send 1,000 small frames back-to-back on one connection; count flush calls when using `writeAndFlush` per frame versus flushing on `channelReadComplete`.
2. Extend `BatchingFlushHandler` to bound message count, 64 KiB total bytes, and a 2 ms deadline simultaneously. For non-`ByteBuf` messages, describe how to determine encoded size before adding to the byte cap.
3. Compare three configurations on the same workload: flush per message, batch 16/2 ms, batch 64/5 ms. Report throughput, p95/p99, CPU, direct memory, syscall counts, and justify the final choice.
4. Add backpressure: when `channel.isWritable()` turns false, show where the producer pauses, when sending resumes, and how external queues outside Netty are prevented from growing unbounded.

**Takeaway:** `write` places a message onto the outbound path; `flush` asks Netty to try sending pending data to the transport. Batching can lower overhead across many small messages at the cost of wait time and memory. Good design combines **message/byte thresholds, deadlines, backpressure, tests, and measurements**; never assume one flush equals one syscall.

# Slow Client Experiment and Bounding Outbound Data

In Netty, a successful `write()` call does not mean the client has read the data. When an application generates data faster than the network speed or the client's reading rate, data accumulates in Netty's outbound queue, the OS send buffer, and queues managed by the application itself. Without bounding these queues, a slow client can drive up server memory usage and impact other connections.

This lesson belongs to the `RUNTIME_NETWORK_ENGINE_NETTY` module, focusing on building asynchronous network clients/servers with Netty, understanding `EventLoop`, `Channel`, pipelines, codecs, and TCP/UDP transports. This practice uses those concepts to observe backpressure, bound outbound data, manage `ByteBuf`, and keep the event loop responsive.

After this lesson, you can:

- Explain which queues outbound data passes through and why a slow client causes queues to grow.
- Configure write buffer watermarks and read `Channel.isWritable()` state.
- Pause or throttle the producer when the channel is not writable.
- Bound application-layer queues by byte count and message count.
- Choose a policy when limits are exceeded while properly releasing `ByteBuf`.
- Test queue logic with `EmbeddedChannel` and test TCP backpressure with a slow-reading client.

## 1. Problem Model

Suppose a server broadcasts an event stream to multiple clients. The producer generates 4 MB of data per second, while one client can only read 20 KB per second. The difference does not vanish: data waiting to be sent piles up. One slow connection can retain many `ByteBuf`s, increasing heap/direct memory pressure and adding work for the garbage collector or reference count manager.

Typical data flow:

```mermaid
flowchart LR
    P[Producer / application] --> Q[Application outbound queue]
    Q --> N[Netty ChannelOutboundBuffer]
    N --> K[OS send buffer]
    K --> T[TCP network]
    T --> C[Client reading data]
    N -. isWritable = false .-> B[Pause or throttle producer]
    B -. when writable again .-> Q
```

In this flow, data is held in several places:

| Location | Managed By | Meaning When Client Is Slow |
|---|---|---|
| Application queue | Your code | Can grow unbounded if the producer keeps creating messages before calling Netty. |
| `ChannelOutboundBuffer` | Netty | Holds outbound messages waiting to be written by the transport. Watermarks control the channel's writable state. |
| Socket send buffer | Operating system | Holds TCP data handed to the socket that has not yet been fully sent/ACKed. Size is influenced by OS configuration and tuning. |
| Client buffers | OS and client app | Client may have received data at the TCP layer while the client application cannot process it fast enough. |

Netty's watermarks only track the outbound queue managed by Netty. They are not a total memory limit for a connection, nor do they directly limit the OS send buffer. Therefore, the writable signal must be combined with explicit bounds at the application layer.

## 2. `write()`, `flush()`, and Writable State

`channel.write(message)` puts a message into the outbound pipeline. `flush()` instructs the pipeline to push written messages down to the transport. `writeAndFlush(message)` performs both operations. These calls do not wait for the client to read the message.

Netty uses `WriteBufferWaterMark` with two thresholds:

- **High watermark**: when queued bytes in the outbound buffer exceed the high threshold, the channel transitions to `isWritable() == false`.
- **Low watermark**: when queued bytes drop below the low threshold, the channel can transition back to `isWritable() == true`.

The two thresholds create hysteresis: the channel does not rapidly flip states around a single value. The low watermark must be smaller than the high watermark.

Example server configuration:

```java
ServerBootstrap bootstrap = new ServerBootstrap();

bootstrap
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childOption(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(32 * 1024, 64 * 1024)
    )
    .childOption(ChannelOption.TCP_NODELAY, true)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel channel) {
            channel.pipeline().addLast(new OutboundFlowControlHandler());
        }
    });
```

In the example, the low watermark is 32 KiB and the high watermark is 64 KiB. These are illustrative starting values for experimentation, not optimal settings for every system. With a client `Bootstrap`, use `option(...)`; with `ServerBootstrap`, configure each connection's socket using `childOption(...)`.

You can also experiment with `ChannelOption.SO_SNDBUF` to tune the socket's send buffer, for example:

```java
.childOption(ChannelOption.SO_SNDBUF, 64 * 1024)
```

`SO_SNDBUF` belongs to the OS socket layer. Actual values may be affected by the OS, TCP autotuning, and system limits. Do not use it in place of watermarks or application queue limits.

### Reading the Writable Signal

`Channel.isWritable()` indicates whether Netty currently considers the channel writable. `channelWritabilityChanged` is invoked when this state changes. A handler can use this event to pause the producer and resume sending queued data when the channel becomes writable again.

```java
public final class OutboundFlowControlHandler extends ChannelDuplexHandler {

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) throws Exception {
        Channel channel = ctx.channel();

        if (channel.isWritable()) {
            // Resume draining data from the application queue in batches.
            resumeProducerAndDrainQueue(channel);
        } else {
            // Stop generating or pushing more data for this channel.
            pauseProducer();
        }

        ctx.fireChannelWritabilityChanged();
    }

    private void pauseProducer() {
        // Call the pause API of the corresponding publisher, consumer, or data source.
    }

    private void resumeProducerAndDrainQueue(Channel channel) {
        // Drain queued data; only send while the channel remains writable.
    }
}
```

Producer control methods must be fast and must not block the event loop. If the producer runs on another thread, dispatch the control signal via an appropriate executor. Do not call `Thread.sleep()`, wait on `Future.sync()`, or perform synchronous I/O inside the handler.

**Key point to remember:** watermarks emit a backpressure signal; they do not reject subsequent `write()` calls and do not automatically halt the producer. If the application keeps calling `writeAndFlush()` while `isWritable()` is `false`, the outbound buffer can continue growing.

## 3. Bounding Queues at the Application Layer

A real-world system typically needs a dedicated queue per client. That queue should enforce at least two bounds:

- Total queued bytes, so a few large messages do not consume excessive memory.
- Total queued messages, so many small messages do not create excessive object and management overhead.

At the same time, enforce a maximum size for a single frame/message before inserting it into the queue. Bounding only bytes without bounding message counts still allows thousands of tiny messages to create heavy heap pressure.

The example below is a queue bounded by both bytes and message count. All queue operations must be invoked on the channel's event loop to avoid multi-thread synchronization. `offer()` takes ownership of one `ByteBuf` reference; if the queue rejects the message, it immediately releases that reference.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.util.ReferenceCountUtil;

import java.util.ArrayDeque;

final class BoundedOutboundQueue {

    private static final int MAX_BATCH_MESSAGES = 64;

    private static final class Entry {
        final ByteBuf buffer;
        final int bytes;

        Entry(ByteBuf buffer, int bytes) {
            this.buffer = buffer;
            this.bytes = bytes;
        }
    }

    private final ArrayDeque<Entry> queue = new ArrayDeque<>();
    private final long maxBytes;
    private final int maxMessages;
    private long queuedBytes;

    BoundedOutboundQueue(long maxBytes, int maxMessages) {
        if (maxBytes <= 0 || maxMessages <= 0) {
            throw new IllegalArgumentException("Queue limits must be positive");
        }
        this.maxBytes = maxBytes;
        this.maxMessages = maxMessages;
    }

    // Call only on EventLoop. Method takes ownership of buffer.
    boolean offer(ByteBuf buffer) {
        int size = buffer.readableBytes();

        if (queue.size() >= maxMessages || size > maxBytes - queuedBytes) {
            ReferenceCountUtil.release(buffer);
            return false;
        }

        queue.addLast(new Entry(buffer, size));
        queuedBytes += size;
        return true;
    }

    // Call only on the corresponding channel's EventLoop.
    void drain(Channel channel) {
        if (!channel.eventLoop().inEventLoop()) {
            throw new IllegalStateException("drain must run on the channel EventLoop");
        }

        if (!channel.isActive()) {
            releaseAll();
            return;
        }

        if (!channel.isWritable()) {
            return;
        }

        int sent = 0;
        while (channel.isWritable()
                && !queue.isEmpty()
                && sent < MAX_BATCH_MESSAGES) {
            Entry entry = queue.removeFirst();
            queuedBytes -= entry.bytes;

            channel.write(entry.buffer).addListener(future -> {
                if (!future.isSuccess()) {
                    // Record send failure and apply session close/termination policy.
                }
            });
            sent++;
        }

        if (sent > 0) {
            channel.flush();
        }

        // Do not let a large batch hog the event loop for too long.
        if (!queue.isEmpty() && channel.isWritable()) {
            channel.eventLoop().execute(() -> drain(channel));
        }
    }

    void releaseAll() {
        Entry entry;
        while ((entry = queue.pollFirst()) != null) {
            ReferenceCountUtil.release(entry.buffer);
        }
        queuedBytes = 0;
    }

    long queuedBytes() {
        return queuedBytes;
    }

    int queuedMessages() {
        return queue.size();
    }
}
```

When receiving new data, the handler can push data into the queue and call `drain()`:

```java
if (!outboundQueue.offer(frame)) {
    // offer() already released frame on rejection.
    // Example: close client connection that exceeded its quota.
    channel.close();
} else {
    outboundQueue.drain(channel);
}
```

When the channel transitions from unwritable back to writable, call `drain()` again. When the channel closes, call `releaseAll()` to release all `ByteBuf`s remaining in the queue. In real code, ensure `offer`, `drain`, and `releaseAll` execute sequentially on the proper event loop.

`channel.write()` transfers the message into Netty's outbound pipeline. Once ownership transfers to the pipeline, application code must not release that same reference again. Conversely, buffers still sitting inside the application queue must be released when dropped or when the channel closes. If retaining a reference for use elsewhere, manage `retain()`/`release()` accordingly.

Per-channel limits alone are insufficient for systems with very large connection counts. For example, 10,000 clients with a 256 KiB limit each yields a theoretical budget of roughly 2.5 GiB. Thus, systems often need an additional global outbound budget, connection count caps, and a policy for evicting slow clients.

## 4. Choosing a Policy When a Client Cannot Keep Up

When a queue hits its limit, the application must decide which data to keep and which sessions to terminate. The policy depends on the semantics of the data:

| Data Type | Typically Appropriate Policy | Reason |
|---|---|---|
| Transaction results or messages requiring complete delivery | Pause source; if backpressure is impossible, reject or close session per protocol | Dropping messages can corrupt business state. |
| Latest-state telemetry | Coalesce by key or keep newest value | Older values lose value once a newer reading arrives. |
| High-frequency UI updates | Coalesce, downsample, or drop older frames | The client needs the latest state more than every intermediate state. |
| Large download streams | Split into chunks and only read the next chunk when budget permits | Avoids creating a huge `ByteBuf` and holding all data in memory. |

Never silently drop messages if the protocol or business logic requires complete delivery. When closing a slow client, record metrics and logs with the connection ID, queued bytes, duration spent unwritable, and close reason. Avoid logging entire sensitive payloads.

A bounded queue should have byte limits, message count limits, single-message size limits, and a wait-time limit. If a client stops reading for an extended period, keeping the connection open forever can exhaust the global budget even when individual queues are bounded.

## 5. Backpressure in Proxy Connections

For a server emitting application-generated data, the publisher or producer must be paused when the destination channel is unwritable. For a proxy forwarding data from one socket to another, the signal can be propagated back to the source socket.

Suppose `source` receives data and `downstream` is a slow destination connection. When `downstream` is not writable, pause reading from `source`; when `downstream` becomes writable again, resume reading:

```java
private static void setSourceReadEnabled(Channel source, boolean enabled) {
    source.eventLoop().execute(() -> source.config().setAutoRead(enabled));
}

// Called when downstream changes writable state.
private static void updateProxyBackpressure(Channel source, Channel downstream) {
    setSourceReadEnabled(source, downstream.isWritable());
}
```

In a real handler, place this logic inside `downstream`'s `channelWritabilityChanged` and initialize `source`'s read state when pairing the channels. `AUTO_READ` controls whether Netty automatically reads inbound data from the socket; it does not stop outbound `write()` calls on the channel. Therefore, do not use `source.config().setAutoRead(false)` to handle an application producer actively generating outbound data.

Pausing reads reduces new data entering the proxy, but does not reclaim data already read or queued. Application-layer queue limits are still needed if intermediate buffers exist. Also account for heartbeats, control messages, and protocol timeouts: halting all inbound reads could delay messages needed to keep the session alive.

## 6. Experimenting with a Slow-Reading Client

To observe TCP backpressure, a real socket connection is needed. `EmbeddedChannel` is great for testing handlers and `ByteBuf` management, but it does not simulate OS send buffers, TCP receive windows, network latency, or the reading pace of a real client process.

### 6.1. Creating a Slow-Reading Client

In an integration test, the client can read a small amount of data and pause briefly. The snippet below runs in the test client thread; `Thread.sleep()` here is not on Netty's event loop:

```java
try (Socket socket = new Socket()) {
    socket.setReceiveBufferSize(8 * 1024);
    socket.connect(new InetSocketAddress("127.0.0.1", serverPort));

    InputStream input = socket.getInputStream();
    byte[] chunk = new byte[512];
    int read;

    while ((read = input.read(chunk)) != -1) {
        // Simulate a slow-processing client application.
        Thread.sleep(50);
    }
}
```

Receive buffer size is a hint to the OS, not an exact guarantee of speed or when the channel turns unwritable. Run the test long enough and send a bounded amount of data to observe trends; avoid an infinite loop that could exhaust memory in the test environment.

### 6.2. Generating Bounded Outbound Load

On the server, generate fixed-size frames on an event loop schedule. For example, send a 4 KiB frame every millisecond for a finite count:

```java
long[] sequence = {0};
int[] remaining = {10_000};
Runnable[] sendNext = new Runnable[1];

sendNext[0] = () -> {
    if (!channel.isActive() || remaining[0] == 0) {
        return;
    }
    remaining[0]--;

    ByteBuf frame = channel.alloc().buffer(4 * 1024);
    frame.writeLong(sequence[0]++);
    frame.writeZero(4 * 1024 - Long.BYTES);

    // A baseline run can record isWritable while still sending to observe
    // how the queue changes. Then enable backpressure to compare.
    boolean writable = channel.isWritable();
    recordWritableSample(writable);
    channel.writeAndFlush(frame);

    if (remaining[0] > 0 && channel.isActive()) {
        channel.eventLoop().schedule(sendNext[0], 1, TimeUnit.MILLISECONDS);
    }
};

channel.eventLoop().execute(sendNext[0]);
```

This is an intentional baseline load to observe what happens when a producer ignores the writable signal. The task stops automatically when the channel closes or after sending 10,000 frames. When switching to the backpressure version, push messages into the bounded queue and call `drain()` only when the channel is writable. `recordWritableSample` represents the test harness's metric recording function.

### 6.3. What to Observe

Record the following metrics per channel:

- Number of times `isWritable()` turns `false` and duration spent in that state.
- `bytesBeforeUnwritable()` and `bytesBeforeWritable()` at sampling times.
- Queued bytes and queued message counts in the application queue.
- Messages coalesced, dropped, or rejected; clients closed for exceeding quotas.
- Write failure counts, processing latency, and heap/direct memory usage.
- Event loop latency and response times of other clients.

Do not assert that the queue must hit an exact number at a fixed timestamp. Results depend on the kernel, socket buffers, read rate, frame size, and machine load. The key criteria are that the application queue stays bounded, the producer reacts to backpressure signals, and one slow client does not cause unbounded memory growth.

## 7. Testing Logic with `EmbeddedChannel`

`EmbeddedChannel` is ideal for testing deterministic logic branches:

1. Queue accepts messages when byte and message budgets remain.
2. Queue rejects messages exceeding limits and releases rejected `ByteBuf`s.
3. `drain()` forwards messages to the outbound pipeline and accurately updates queued bytes.
4. `releaseAll()` releases all remaining messages when the channel closes.
5. Handler emits proper pause/resume signals when writable state changes in the test harness.

Example testing byte limit and reference count with JUnit:

```java
@Test
void rejectsMessageWhenByteBudgetIsExceeded() {
    BoundedOutboundQueue queue = new BoundedOutboundQueue(64, 4);

    ByteBuf accepted = Unpooled.buffer(48).writeZero(48);
    ByteBuf rejected = Unpooled.buffer(32).writeZero(32);

    assertTrue(queue.offer(accepted));
    assertFalse(queue.offer(rejected));
    assertEquals(0, rejected.refCnt());
    assertEquals(48, queue.queuedBytes());

    queue.releaseAll();
    assertEquals(0, accepted.refCnt());
    assertEquals(0, queue.queuedBytes());
}
```

The JUnit snippet above tests the queue in isolation on a single thread; when using the queue inside a handler, all operations must run on the channel's event loop. In a full test, create an `EmbeddedChannel`, invoke `drain()` on the channel's event loop, pull messages with `readOutbound()`, and release messages once assertions finish. You can additionally test message count limits using multiple small buffers. To test writable transitions genuinely triggered by TCP, use an integration test with sockets and a slow-reading client; do not extrapolate kernel behavior solely from `EmbeddedChannel`.

## 8. Common Errors and Diagnostics

| Symptom | Possible Cause | Troubleshooting Approach |
|---|---|---|
| `isWritable()` is always `true` | Load is too small, client reads fast enough, frequent flushes, or watermarks set too high | Increase test duration/emission rate, slow client reads, and log queued bytes. |
| Channel stays `unwritable` for a long time | Client stopped reading, network error, or read speed is below emission speed | Apply timeouts, queue limits, and client-closing/coalescing policies. |
| Heap keeps growing even while channel is unwritable | Producer keeps generating data; application queue is unbounded; many channels retain buffers | Inspect queues before Netty, global budget, message sizes, and where references are held. |
| Fast clients also slow down | Event loop is blocked or a handler processes batches for too long | Eliminate blocking I/O, sleep, and synchronous waits; bound batch sizes; offload blocking/heavy CPU work. |
| Direct memory leak or reference count errors | Buffers retained after queue eviction or released wrong number of times | Map ownership of every `ByteBuf`; release on drop/close; never release after handing off to pipeline. |
| Small queues still exhaust memory with many connections | Only per-channel limits exist | Add a global budget, connection limits, and total queued-bytes metrics. |

A successful write future only indicates that the local write operation completed per Netty's transport semantics. It does not prove the client application processed the message. If business logic requires processing confirmation, the protocol must provide application-layer acknowledgements.

## 9. Practice Exercise

Build a server emitting 4 KiB frames to two clients: one fast-reading client and one slow-reading client. Start with 32 KiB low / 64 KiB high watermarks to observe, then adjust based on measurements.

Follow these steps in order:

1. Run a baseline: producer sends on schedule without stopping when `isWritable()` is `false`. Record state transition timestamps, queued data volume, and memory usage.
2. Add a dedicated queue per client, bounded by both bytes and message counts. Pick initial limits of 256 KiB and 256 messages as a starting point for experimentation.
3. Drain only while the channel is writable; handle `channelWritabilityChanged` to resume draining when the channel recovers. Limit messages per batch so the event loop keeps time for other channels.
4. When the queue is full, test two policies tailored to two data types: coalescing latest state for UI-update clients, and closing clients for streams requiring complete delivery.
5. Close a client while data remains in its queue and verify every queued `ByteBuf` is released.
6. Re-run with multiple clients and add a global outbound budget. Compare latency of the fast client before and after adding backpressure.

You are finished when you can prove the application queue never exceeds its limits, slow clients are handled according to the chosen policy, buffers are released on drop/close, and the event loop remains responsive while one connection is congested. Record watermarks, queue limits, producer/consumer rates, and metrics so others can reproduce the experiment.

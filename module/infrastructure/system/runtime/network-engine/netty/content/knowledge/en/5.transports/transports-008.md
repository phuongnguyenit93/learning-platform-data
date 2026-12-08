# Level-Triggered, Edge-Triggered, and Their Implications for Native Transports

## 1. The Problem: Data Remains in the Socket Yet the Server Stops Reading

A TCP client sends 8 KiB of data. The server receives a notification that the socket is **readable**, reads only 4 KiB, and goes back to wait for a new event. If the notification mechanism is **level-triggered (LT)**, the operating system still sees unread data in the socket and will typically keep reporting it readable. If the mechanism is **edge-triggered (ET)**, the program may not receive another notification simply because the old 4 KiB is still sitting in the buffer: without a relevant state transition, waiting for a new event could stall indefinitely.

This difference directly affects the I/O loop design of a multi-connection system. It is also one reason why the **Netty** framework must manage read/write operations, event registration, and scheduling on behalf of business handlers.

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, learners build asynchronous clients/servers with **EventLoop**, **Channel**, **ChannelPipeline**, codecs, and **TCP/UDP** transports, while managing **ByteBuf**, reference counting, backpressure, TLS, and **EmbeddedChannel** tests. This lesson belongs to the **Transport** chapter and focuses on:

- Whether socket **readiness** events are emitted by **state level** or **change edge**.
- Consequences when using native **epoll** on Linux and **kqueue** on macOS/BSD.
- Why non-blocking read/write operations must handle **partial I/O**, **EAGAIN/EWOULDBLOCK**, per-turn work limits, and re-read mechanisms.
- Why **you should not apply raw socket reading rules directly** inside a Netty business handler that receives data through the pipeline.

**Version scope:** Configuration snippets using **EpollMode.EDGE_TRIGGERED / LEVEL_TRIGGERED** in this lesson use **Netty 4.1.x** APIs. In **Netty 4.2.x**, API docs state the epoll transport uses **level-triggered**, while **EpollChannelOption.EPOLL_MODE** is deprecated and no longer changes the mode. This difference can affect behavior; always verify against the exact version deployed.

### Learning Objectives

After studying, you will be able to explain and practice:

1. Distinguishing **readiness**, **message boundaries**, and **completion** of I/O operations.
2. Simulating LT and ET when a socket is only partially read.
3. Writing the rule of **draining available data** for ET at the native layer, while preserving fairness across Channels.
4. Identifying how Netty 4.1 configures epoll mode before a Channel registers with an EventLoop.
5. Choosing an appropriate transport, verifying **AUTO_READ**, backpressure, codecs, and real-socket test results.

## 2. What Is Readiness?

In *non-blocking I/O*, a socket may temporarily be unable to read or write more bytes. Instead of calling **read()** and blocking inside each thread, the EventLoop registers with the OS notification mechanism to learn when an operation can make progress.

- **Read-ready:** the socket can be read without blocking in the usual way; for TCP, this state can appear when bytes await reading, on EOF, or when an error condition needs handling.
- **Write-ready:** the socket is currently able to accept more outgoing data; this does not mean a message has been delivered to the peer.
- **Accept-ready:** a listening socket has a new connection waiting to be accepted; this does not mean a business handler has processed a request.

**A read-ready signal does not mean a complete application message.** TCP is a byte stream; a message may be split across multiple reads or multiple messages may arrive in a single read. UDP preserves boundaries of each received datagram, yet packets can still be dropped or truncated depending on buffer sizes and transport.

In Netty, the **ChannelFuture** returned by **writeAndFlush(...)** represents write completion per pipeline/transport semantics; it is neither read-ready nor a business ACK. The three concepts — **readiness**, **local write completion**, and **peer request processing** — must be kept separate.

## 3. Level-Triggered: Keeps Notifying While the Condition Holds

**Level-triggered (LT)** treats a socket as ready **as long as the readiness condition persists**. For example, while unread bytes remain in the receive buffer, the next I/O wait iteration can report the socket read-ready again even if no new bytes arrived from the network.

~~~text
Suppose the socket has received 8 KiB of data.

Time           Remaining receive buffer     Observed result in LT
----------     ------------------------     ---------------------------
t0             8 KiB                        read-ready
t1             Server reads 4 KiB           4 KiB remains
t2             Server waits for next event  can still receive read-ready
t3             Server reads another 4 KiB   0 KiB remains
t4             Server waits for next event  no longer read-ready from old bytes
~~~

In Linux **epoll**, the default OS-level behavior **without EPOLLET** is LT. You can picture the event dispatcher checking the condition **"is the socket currently readable?"**.

The advantage of LT is easier reasoning when a read loop stops before draining all data: while data remains available, the event source can continue being reported. Conversely, if interest is not managed properly, a socket that is always writable or still has data can appear repeatedly in the ready list.

**LT does not fix application logic lacking framing, does not automatically make handlers thread-safe, and does not provide end-to-end backpressure.** If a handler reads a slice of bytes and assumes it is a whole TCP message, the logic is still broken.

## 4. Edge-Triggered: Focuses on Notifying State Transitions

**Edge-triggered (ET)** focuses on **transitions** in I/O state. With Linux epoll using **EPOLLET**, you cannot rely on bytes still sitting in the buffer to guarantee another read-ready notification.

~~~text
Suppose the socket has received 8 KiB of data.

Time           Remaining receive buffer     Observed result in ET
----------     ------------------------     ---------------------------
t0             8 KiB                        read-ready notification arrives
t1             Server reads 4 KiB           4 KiB remains
t2             Server waits for a new edge  may never be woken up
t3             No new data arrives          old 4 KiB still waits unread
~~~

The common pitfall is a **missed processing opportunity**, not that the OS "deleted" the remaining 4 KiB. The data may still sit in the socket buffer; the application itself went back to waiting for an event that is not guaranteed to arrive.

**A subtle point:** ET **does not mean strictly one notification for the entire time a socket is ready**. The OS may emit additional events in various cases, such as when new bytes arrive. The bug lies in assuming **"if I didn't drain it all, there will definitely be another notification next time."** You must not depend on that.

### Comparison sequence diagram

~~~mermaid
sequenceDiagram
    participant C as Client
    participant K as Kernel socket buffer
    participant L as LT wait loop
    participant E as ET wait loop
    C->>K: Sends 8 KiB
    K-->>L: Read-ready
    L->>K: Read 4 KiB
    Note over K: 4 KiB remains
    K-->>L: Can continue reporting read-ready
    K-->>E: Edge signals read-ready
    E->>K: Read 4 KiB then stop
    Note over E: Waiting for another edge may hang
    Note over K: Remaining 4 KiB stays unread
~~~

The two branches in the diagram are **two separate simulations on the same input data**, not two EventLoops reading the same socket in one real program.

## 5. Crucial Rule for ET: Read/Write Until Progress Stops

When using **EPOLLET** directly on Linux, the reliable pattern is:

1. Set the file descriptor to **non-blocking** mode.
2. When receiving read-ready, keep calling **read/recv** until no more data is available and the call returns **EAGAIN** or **EWOULDBLOCK**, or reaches a terminal state like EOF/error.
3. When data is waiting to be written, keep calling **write/send** until finished or the call returns EAGAIN/EWOULDBLOCK; keep unwritten bytes in a memory-bounded queue.
4. Only return to sleep waiting for the next event once incomplete read/write states are safely handled, or a mechanism remembers and schedules the remaining work.

**EAGAIN/EWOULDBLOCK** normally indicates that a non-blocking operation **cannot complete right now**; by itself it is not a fatal network error. **EINTR** (if encountered in native APIs) may require an appropriate retry. For TCP, **read returning 0** is not **EOF** in Java NIO non-blocking mode; **read returning -1** is the Java NIO convention indicating the read side closed.

### Pseudocode of a native read loop

~~~c
// POSIX/Linux illustration: fd is already in O_NONBLOCK mode.
// Handles EPOLLIN; not code to copy verbatim into Java Netty.
for (;;) {
    ssize_t n = recv(fd, buffer, capacity, 0);

    if (n > 0) {
        process_bytes(buffer, (size_t) n);
        continue;                // More data may still be waiting.
    }
    if (n == 0) {
        handle_peer_eof();       // For TCP: peer closed its write side.
        break;
    }
    if (errno == EINTR) {
        continue;                // Interrupted syscall, retry.
    }
    if (errno == EAGAIN || errno == EWOULDBLOCK) {
        break;                   // Temporarily out of available data.
    }

    handle_socket_error(errno);
    break;
}
~~~

**Do not apply the TCP pseudocode above verbatim to UDP:** with datagram sockets, a payload can be **0 bytes** long and still be a valid datagram; a single **recv** normally receives one datagram. In ET mode, process pending datagrams until hitting the cannot-receive-more condition while respecting datagram size policies. Stopping merely because an empty datagram arrived would be a bug.

### Partial write and write events

Suppose the application wants to write 64 KiB, yet the socket only accepts 12 KiB on the first write. **The remaining 52 KiB must be kept** with the right offset to continue when the socket can write again. In ET, one write-ready notification does not guarantee sending all data in a single syscall.

~~~text
Message to send: [================================] 64 KiB
Write #1:        [======]                            12 KiB
Unsent:                  [==========================] 52 KiB
Next attempt:            continue from offset 12 KiB
~~~

Keeping writable interest enabled continuously when **no data is pending** can cause unnecessary wakeups, especially under LT because sockets are usually writable. In programs using epoll directly, enable write-event interest only when needed and disable/adjust it once flushed; if using Netty's Channel API, let the framework manage this.

### Accept follows a similar rule

A listening socket using EPOLLET may receive multiple pending connections in a single ready notification. The native accept loop must accept connections **until temporarily none remain** (usually signaled by EAGAIN/EWOULDBLOCK) or store state and schedule continuation properly. Accepting only one connection and sleeping for a new edge can leave other connections stranded in the queue.

## 6. The Second Problem: Draining to EAGAIN Can Starve Other Connections

If one client continuously sends data, trying to read "until empty" on that same socket can run too long and monopolize the EventLoop CPU. A server serving many Channels must ensure **fairness**: do not let one busy connection starve the loop.

Two goals must be satisfied simultaneously:

- **Do not abandon data in ET:** when stopping reads before EAGAIN, the EventLoop or framework must **remember the Channel still has work** and schedule continuation itself, or use valid interest-adjustment/re-arm mechanisms.
- **Do not hold the EventLoop too long:** bound time, read iterations, or bytes processed per turn, then yield CPU to other Channels/tasks.

In Netty, these responsibilities belong to the **transport, RecvByteBufAllocator, EventLoop, and read-scheduling mechanisms**. Business handlers usually receive **ByteBuf** or **decoded messages** and do not write epoll_wait/recv loops themselves.

**Do not equate "the handler processed all currently decoded messages" with "the kernel socket was drained to EAGAIN."** Handlers sit at the pipeline layer; the transport underneath received bytes, chose how many reads to perform, and passed inbound events upward per Netty's policies.

## 7. Three Common Netty Transports and Version Differences

| Transport | Environment | Underlying mechanism | What the app must remember |
| --- | --- | --- | --- |
| **NIO transport** | Java/JDK across many OSes | Java NIO **Selector**, SocketChannel, DatagramChannel | Portable; application API has no direct switch for EPOLLET |
| **epoll native** | Linux, when compatible native library exists | Native **epoll**, Linux sockets and I/O ops | LT/ET behavior depends on Netty version and configuration |
| **kqueue native** | Supported macOS/BSD, when compatible native library exists | Native **kqueue/kevent** | Own filter/flag mechanisms like **EV_CLEAR**; not 1:1 identical with EpollMode |

In Java NIO, **Selector** provides a portable abstraction. The JDK may use different kernel mechanisms per platform, yet apps using **NioEventLoopGroup** do not control this directly via **EpollChannelOption.EPOLL_MODE**.

### 7.1. Netty 4.1.x: native epoll defaults to EDGE_TRIGGERED

In the **Netty 4.1.x** API:

- **EpollMode.EDGE_TRIGGERED** corresponds to using **EPOLLET**.
- **EpollMode.LEVEL_TRIGGERED** corresponds to not using **EPOLLET**.
- **EpollChannelConfig** documents the default as **EDGE_TRIGGERED**.
- API docs recommend **LEVEL_TRIGGERED** if you want to use **AUTO_READ=false** or limit messages read per turn with exact documented behavior.
- Channel mode must be configured **before the Channel is registered**; do not arbitrarily change mode after the server is running.

This is especially important when implementing **inbound backpressure**: if pausing reads while data remains in the kernel buffer, do not assume re-enabling reads or waiting for another edge behaves identically to LT across every configuration. Netty has internal logic to manage readiness, yet mode and read-config rules must follow the exact docs for the version in use.

### 7.2. Netty 4.2.x: current docs state epoll is always LEVEL_TRIGGERED

In the **Netty 4.2.x** branch, Javadoc for **EpollChannelConfig** and **EpollChannelOption** states:

- Default is **LEVEL_TRIGGERED**.
- **EpollMode** and **EPOLL_MODE** are deprecated; setting this option no longer changes the mode.

Therefore, do not copy a Netty 4.1 guide saying "switch ET to LT with EPOLL_MODE" over to Netty 4.2 assuming it still affects runtime. **Check the actual version and Javadoc for the exact branch** when using native transport.

### 7.3. kqueue and EV_CLEAR

**kqueue** on BSD/macOS platforms uses event filters (**EVFILT_READ**, **EVFILT_WRITE**) with dedicated flags. **EV_CLEAR** resets event state after the application retrieves the event, sharing some reasoning traits with ET; **EV_ONESHOT** returns once and deregisters. However, exact semantics still depend on the filter and operating system.

Netty's **KQueueEventLoopGroup** manages this beneath **Channel**; Netty 4.1's kqueue API has no **EpollMode.EDGE_TRIGGERED/LEVEL_TRIGGERED** toggle equivalent for the app to flip like epoll. Do not force **EPOLLET** rules rigidly onto **every** kqueue filter.

### 7.4. Native is not automatically faster on every workload

Native transport can benefit from tighter OS integration, dedicated socket options, and reduced overhead. Even so, performance depends on message size, traffic pattern, active Channel count, codecs, TLS, GC, allocators, client speed, and kernel tuning. **Do not conclude "ET is always faster than LT" simply because ET can reduce repeated notifications.**

## 8. Netty 4.1 Example: Selecting Level-Triggered for an Epoll TCP Server

The example below targets **Linux with Netty 4.1.x** and the native epoll module with matching architecture classifier. It explicitly chooses **LEVEL_TRIGGERED** for both the listening Channel and child Channels, then handles a TCP protocol framed with **4-byte big-endian length + payload**.

Thanks to framing, **the handler receives one complete frame** even when transport TCP reads only deliver partial data per turn. Setting a **write buffer watermark** exposes outbound throttling signals, though real deployed systems still need application-level limits on work/memory.

**EpollLevelEchoServer.java**

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.epoll.Epoll;
import io.netty.channel.epoll.EpollChannelOption;
import io.netty.channel.epoll.EpollEventLoopGroup;
import io.netty.channel.epoll.EpollMode;
import io.netty.channel.epoll.EpollServerSocketChannel;
import io.netty.channel.epoll.EpollSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import java.net.InetSocketAddress;

public final class EpollLevelEchoServer {
    static final int MAX_FRAME_BYTES = 16 * 1024 + 4;

    static final class EchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
            // Inbound handler auto-releases msg after callback by default.
            // retain() keeps a reference for the outbound write.
            ctx.writeAndFlush(msg.retain())
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        if (!Epoll.isAvailable()) {
            throw new IllegalStateException(
                "Unable to run native epoll", Epoll.unavailabilityCause());
        }

        EventLoopGroup boss = new EpollEventLoopGroup(1);
        EventLoopGroup workers = new EpollEventLoopGroup();
        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(EpollServerSocketChannel.class)
                // Listening Channel: mode is set before registration.
                .option(EpollChannelOption.EPOLL_MODE,
                    EpollMode.LEVEL_TRIGGERED)
                // Each accepted Channel: also configured before registration.
                .childOption(EpollChannelOption.EPOLL_MODE,
                    EpollMode.LEVEL_TRIGGERED)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024))
                .childHandler(new ChannelInitializer<EpollSocketChannel>() {
                    @Override
                    protected void initChannel(EpollSocketChannel ch) {
                        ch.pipeline()
                            .addLast("frameDecoder",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_FRAME_BYTES, 0, 4, 0, 4))
                            .addLast("frameEncoder",
                                new LengthFieldPrepender(4))
                            .addLast("echo", new EchoHandler());
                    }
                });

            Channel listening = server.bind(
                new InetSocketAddress("127.0.0.1", 9000))
                .sync()
                .channel();
            System.out.println("Epoll LT echo at 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### Explaining easily confused points

1. **`Epoll.isAvailable()`** verifies whether native transport can be used in the current runtime. To run, dependencies must include **`netty-transport-native-epoll`** with the right version and native classifier; adding only Netty NIO core is insufficient.
2. **`.option(...)`** applies to the listening Channel; **`.childOption(...)`** applies to socket Channels after accept. To control mode at both levels in Netty 4.1, set it at both levels as shown.
3. **`EpollMode.LEVEL_TRIGGERED`** must be set before Channel registration. Do not change mode after a Channel becomes active expecting the API to permit it.
4. **`LengthFieldBasedFrameDecoder`** decodes TCP frames via a length field; a frame split across multiple reads does not cause the handler to receive an incomplete message. **`MAX_FRAME_BYTES`** includes the 4-byte header.
5. **`SimpleChannelInboundHandler<ByteBuf>`** auto-releases inbound messages by default. Because echo reuses the same ByteBuf as the reply, **`retain()`** must be called before sending so the outbound pipeline takes over that reference.
6. **`bind(...).sync()`** runs only on the **main thread**, not inside EventLoop handlers. Inside **`channelRead0`**, never call **`sync()/await()`**, synchronous DB queries, or long sleeps.
7. **`WriteBufferWaterMark`** causes **`Channel.isWritable()`** to transition between false/true based on pending write bytes, yet does not cap business-layer queues by itself. It is a signal for the application to throttle producers.

**This example is specific to Netty 4.1.x.** On Netty 4.2.x, remove mode selection via **`EPOLL_MODE`** and use that version's API; per 4.2 Javadoc, epoll operates in LT mode. On Windows or OSes without epoll, use **`NioEventLoopGroup + NioServerSocketChannel`** or a matching supported native transport.

## 9. AUTO_READ, Read Limits, and Backpressure

### 9.1. AUTO_READ controls whether Netty proactively keeps reading

In Netty, **`ChannelConfig.isAutoRead()`** defaults to **`true`**: the framework proactively schedules reads from the Channel. When **`AUTO_READ=false`**, the app can manually trigger reads with **`ctx.read()`** or **`channel.read()`** at appropriate moments.

~~~java
// Illustrative snippet inside a handler; executed on the Channel's EventLoop.
ctx.channel().config().setAutoRead(false);
// ... wait for application processing capacity to recover ...
ctx.channel().config().setAutoRead(true);
~~~

In Netty 4.1 native epoll, Javadoc recommends **`LEVEL_TRIGGERED`** if you want **`AUTO_READ=false`** or per-turn read message limits to behave strictly as documented. Thus, if you want deliberate read throttling, align **mode, version, and read policy**, rather than just toggling AUTO_READ off and assuming another edge will always arrive later.

When switching from true to false, bytes **already in the socket buffer** do not vanish; they can remain waiting in the kernel. However, if the app stalls reading too long, the kernel receive buffer can fill up; TCP applies flow control, whereas UDP may **drop datagrams** when the receive queue overflows. **`AUTO_READ` is not an end-to-end receive congestion switch for every protocol.**

### 9.2. Never block the EventLoop waiting for buffers

This is an anti-pattern:

~~~java
// WRONG: never busy-spin like this inside a ChannelHandler.
while (!ctx.channel().isWritable()) {
    // Busy-wait consumes the EventLoop and starves other Channels.
}
~~~

Instead, observe **`channelWritabilityChanged(...)`**, pause/throttle producers, bound pending bytes/messages, and **actively resume** when writable again. Never create unbounded queues or retain infinite **`ChannelFuture`/`ByteBuf`** objects to "wait until transport is free."

### 9.3. Distinguishing kernel readiness from Netty's isWritable

| Signal | Originating at | What NOT to conclude |
| --- | --- | --- |
| **EPOLLIN / EVFILT_READ** | Kernel notifies read capability | A complete application frame arrived |
| **EPOLLOUT / EVFILT_WRITE** | Kernel notifies write capability | Peer received and processed data |
| **Channel.isWritable()** | Netty based on writability/outbound queue condition | Socket will definitely flush entire payload immediately |
| **ChannelFuture success** | Netty completed an I/O operation | Business ACK received from peer |
| **AUTO_READ=false** | Channel read-throttling config | Data was discarded or upstream stopped sending |

An application needing backpressure must throttle **from the message producer down to the send path**. Toggling OP_WRITE or picking LT/ET addresses only one aspect of the I/O loop; it does not replace bounded queues, timeouts, drop/reject policies, and load measurement.

## 10. Do UDP, TLS, and ByteBuf Depend on LT/ET?

### UDP: one receive equals one datagram, yet multiple datagrams may be waiting

For **`NioDatagramChannel`**, **`EpollDatagramChannel`**, or **`KQueueDatagramChannel`**, Netty delivers received data to the pipeline as **`DatagramPacket`**. One received UDP datagram has its own boundary; two independent datagrams are not automatically merged into one application message.

In native ET, if the queue holds **multiple datagrams**, the read loop must continue processing until no datagrams remain or remember pending work. You cannot assume "I read one datagram so the socket is drained." With UDP, also consider **zero-length datagrams**, truncation when buffers are too small, packet loss, and high sender rates.

### TLS: full decryption requires receiving enough ciphertext

**`SslHandler`** in the pipeline handles TLS encryption/decryption and handshakes. Underneath TLS is still a TCP byte stream; ET/LT is a socket readiness notification mechanism, **not a TLS record boundary mechanism**.

If transport stops reading early without continuing, **`SslHandler`** might not receive enough bytes to decrypt or finish a handshake. In normal Netty applications, however, the framework manages the read loop; business handlers should not directly poke epoll to "push TLS forward."

### ByteBuf: reference counting does not change with LT/ET

Netty's **`ByteBuf`** may use heap/direct memory and uses **reference counting**. Picking ET or LT **does not alter** ownership rules: inbound handlers may auto-release messages; when retaining or passing messages to another task, use **`retain`/`copy`** properly; when finished with ownership, **`release`** exactly once per reference.

Errors such as **Double release**, **`IllegalReferenceCountException`**, or **direct memory leaks** are buffer-management bugs and cannot be cured by switching trigger modes. Memory limits and overload conditions must be handled independently.

## 11. Testing: EmbeddedChannel Tests Pipeline, Real Sockets Test Readiness

**`EmbeddedChannel`** is great for testing **decoders/encoders/handlers** without opening OS sockets. However, it **does not use epoll_wait/kevent** to receive data and thus **does not directly verify LT or ET**. Therefore, distinguish two testing levels.

### 11.1. Unit testing framing with EmbeddedChannel

The JUnit 5 test below sits in the same package as **`EpollLevelEchoServer`** to access **`EchoHandler`**. It verifies that a TCP frame split across multiple inbound byte writes still produces the exact expected reply:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class EpollLevelEchoServerTest {
    @Test
    void splitTcpFrameProducesOneReply() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                EpollLevelEchoServer.MAX_FRAME_BYTES, 0, 4, 0, 4),
            new LengthFieldPrepender(4),
            new EpollLevelEchoServer.EchoHandler());

        ByteBuf reply = null;
        try {
            // Frame declares a 5-byte payload: HELLO.
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {0, 0, 0, 5, 'H'}));
            assertNull(ch.readOutbound()); // Incomplete frame.

            ch.writeInbound(Unpooled.copiedBuffer(
                "ELLO", StandardCharsets.UTF_8));

            reply = ch.readOutbound();
            assertNotNull(reply);
            assertEquals(5, reply.readInt());
            assertEquals("HELLO",
                reply.toString(StandardCharsets.UTF_8));
            assertNull(ch.readOutbound());
        } finally {
            if (reply != null) {
                reply.release(); // Test owns the outbound buffer.
            }
            ch.finishAndReleaseAll();
        }
    }
}
~~~

This test proves **framing and ByteBuf ownership**, not whether a native socket is using LT/ET. Add tests for oversized frames, multiple frames in one read, and decoder errors.

### 11.2. Integration testing on Linux native epoll

To verify real readiness behavior, run the TCP server on **Linux** with the matching Netty version and native library, using real client sockets. A test matrix can include:

| Test case | Action | What to observe |
| --- | --- | --- |
| Burst of many frames | Send many small frames consecutively, possibly coalesced in one send | No lost frames, each frame gets proper reply |
| Split single frame | Send header and payload across multiple sends | Decoder emits message only when enough bytes arrive |
| Pause and resume reading | With a test using AUTO_READ=false, re-enable reading after a delay | No data left stranded forever in socket buffer |
| Slow-reading client | Client stops reading responses for a while | Queues, isWritable, memory, and latency do not grow unbounded |
| Switch LT/ET in Netty 4.1 | Two separate configs at Channel initialization | Behavior matches read policy; do not assume ET is default across all versions |
| TLS handshake | Repeat with SslHandler and TLS client | Handshake succeeds, timeouts handled cleanly |
| Multi-connection | Gradually increase active Channels and traffic rate | P95/p99 latency, CPU, GC, errors, and fairness |

No measurement permits declaring "LT/ET is faster" unconditionally. You need **the same workload**, **the same JVM/config/codecs/TLS**, equivalent kernel environment, warmup, and metrics for **throughput, p95/p99 latency, CPU, GC, memory, retransmits/drops**. With ET, watch especially for **read stalls despite data still in the socket**.

### 11.3. Limits of measuring via application metrics

The count of **`channelRead(...)`** callbacks does not equal the count of kernel **`EPOLLIN`** or **`kevent`** notifications. Netty can perform multiple reads, coalesce/schedule processing, and decoders can emit multiple messages from one ByteBuf. Examining exact kernel events requires transport/kernel instrumentation tools and accounting for the observer effect on performance.

## 12. Common Misconceptions

**"ET means the kernel will only emit strictly one event per connection."** False. Multiple edges/events can occur; the key rule is **never expect another notification for existing un-drained data**.

**"LT guarantees the application never loses data."** False. LT only describes readiness notifications; apps can still have framing bugs, buffer overflows, timeouts, lost UDP datagrams, or premature Channel closes.

**"EAGAIN means the connection failed."** False. In non-blocking operations, it normally indicates no more reading/writing is possible right now, so the EventLoop retries at an appropriate time.

**"Draining to EAGAIN means processing every message in the business handler."** False. The kernel read loop and application-level decoding/processing are two separate layers. Business workload must be bounded to avoid stalling the EventLoop.

**"Using epoll means ET is default in all Netty versions."** False. **Netty 4.1.x** documents default EDGE_TRIGGERED; **Netty 4.2.x** documents epoll LEVEL_TRIGGERED and EPOLL_MODE no longer has any effect.

**"kqueue is just renamed epoll."** False. kqueue has its own filters and flags, such as **EV_CLEAR**; Netty manages native differences at the transport layer.

**"Setting AUTO_READ=false is complete backpressure."** False. You must decide when to re-enable it, bound queues and memory, and understand TCP vs. UDP differences.

**"writeAndFlush succeeding means the peer processed the message."** False. The future reflects local write execution per Netty semantics; business ACKs must be defined separately.

**"ET always achieves higher throughput than LT."** False. Workload, scheduling fairness, allocators, TLS, kernel, JVM, and overload levels determine actual results.

## 13. Exercises and Self-Assessment Questions

### Exercise A — Explain the stalled-read phenomenon

An EPOLLET server receives 10 KiB, reads exactly 4 KiB, and calls **epoll_wait**. No new data arrives.

1. State the status of the remaining 6 KiB.
2. Explain why the server may stay asleep despite data still in the socket.
3. Fix the algorithm by reading until EAGAIN or recording remaining work and self-scheduling.
4. Explain why the fix must consider fairness when one client sends continuously fast.

### Exercise B — Configure Netty 4.1

Create an **EpollServerSocketChannel** server with one boss EventLoop, multiple worker EventLoops, and **EpollMode.LEVEL_TRIGGERED**. Explain where **option** and **childOption** are used. Replace **AUTO_READ** with manual control in a bounded experiment; verify the channel continues reading properly and does not strand data in the socket buffer.

### Exercise C — Distinguish version differences

Read the epoll API docs for **Netty 4.1** and **4.2**. Build a small table comparing **default**, **EpollMode**, **EPOLL_MODE**, and **rules on changing mode after registration**. Explain why optimization configs should not be blindly copied from one Netty branch to another.

### Exercise D — TCP vs. UDP

For TCP, explain why one read may be only part of a frame. For UDP, explain why each datagram has an independent boundary, yet in ET there may be **multiple datagrams waiting** in the socket. State the consequence if a UDP receiver stops after one datagram without continuing.

### Exercise E — Protecting the EventLoop under load

Design a diagram featuring **Channel.isWritable**, bounded queues, **channelWritabilityChanged**, and **ByteBuf.release/retain**. Given a very slow-reading client, explain how to throttle producers and when reads can resume. Explain why **Thread.sleep**, **sync/await**, or busy-spinning must not be used in handlers.

### Short Questions

1. How does **readiness** differ from **ChannelFuture completion**?
2. Can LT notify again when old bytes still sit in the receive buffer?
3. Under ET, when should a non-blocking read loop stop reading?
4. Is **EAGAIN/EWOULDBLOCK** always a fatal error that closes the connection?
5. Why can accepting only one new connection per accept-ready event cause issues under ET?
6. If a server always drains to EAGAIN, what fairness risk can arise?
7. How does Netty 4.1's **EPOLL_MODE** config differ from 4.2?
8. Why can **EmbeddedChannel** not prove kernel-level LT/ET differences?
9. How do **AUTO_READ**, **WriteBufferWaterMark**, and **ChannelFuture** serve three different responsibilities?
10. Why can switching LT/ET not fix ByteBuf reference-counting bugs?

**Completion criterion:** The learner accurately explains that **LT notifies based on persisting state** while **ET does not guarantee re-notification for un-drained data**, understands the requirement for non-blocking reads/writes to proceed until temporarily unable or self-schedule continuation, and applies **native epoll** configuration strictly matching the **Netty version**, while upholding backpressure and EventLoop work-limit principles.

## 14. References

- **Linux man-pages — epoll(7):** https://man7.org/linux/man-pages/man7/epoll.7.html — describes LT/ET, EPOLLET, nonblocking, and EAGAIN.
- **Netty 4.1 — EpollChannelConfig:** https://netty.io/4.1/api/io/netty/channel/epoll/EpollChannelConfig.html — default EDGE_TRIGGERED, recommends LEVEL_TRIGGERED with AUTO_READ=false, and rule to set mode before registration.
- **Netty 4.1 — EpollMode:** https://netty.io/4.1/api/io/netty/channel/epoll/EpollMode.html — EDGE_TRIGGERED and LEVEL_TRIGGERED values.
- **Netty 4.2 — EpollChannelConfig:** https://netty.io/4.2/api/io/netty/channel/epoll/EpollChannelConfig.html — epoll uses LEVEL_TRIGGERED, mode-changing option deprecated/no-op.
- **Netty — Native transports:** https://netty.io/wiki/native-transports.html — choosing epoll/kqueue and native dependencies per platform.
- **Netty 4.1 — KQueueChannelConfig:** https://netty.io/4.1/api/io/netty/channel/kqueue/KQueueChannelConfig.html — native kqueue configuration provided by Netty.
- **FreeBSD — kqueue(2):** https://man.freebsd.org/cgi/man.cgi?query=kqueue&sektion=2 — reference for filters and flags such as EV_CLEAR, EV_ONESHOT.

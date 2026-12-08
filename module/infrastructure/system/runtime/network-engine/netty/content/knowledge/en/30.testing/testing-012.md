# Simulating Slow Networks, Connection Drops, and Slow Readers

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, clients and servers handle asynchronous I/O via `Channel`, `EventLoop`, and pipeline handlers. Tests running solely on loopback often fail to expose bugs that appear when RTT rises, bandwidth drops, connections break mid-flight, or a peer stays connected yet stops reading data.

This lesson constructs ways to test those three scenarios in Netty applications. The objective is verifying that the application bounds memory, reacts properly to I/O errors, frees resources, and throttles send rates when the link cannot keep up. This belongs to the Testing chapter of the module on building asynchronous clients/servers with Netty, covering TCP, UDP, codecs, `ByteBuf` management, and backpressure.

## 1. Distinguishing the three scenarios to simulate

Three scenarios can produce similar symptoms at the application layer—data arrives slowly or stops arriving—yet their root causes and observable signals differ.

| Scenario | What happens | Typical observable signals | What to verify |
|---|---|---|---|
| Slow network | Packets still arrive, but with high latency, low bandwidth, or packet loss | Requests finish late, throughput drops, writes may wait longer | Reasonable timeouts, bounded queues, system keeps making progress |
| Connection drop | Peer closes socket, resets connection, or link breaks | `channelInactive`, `exceptionCaught`, failed writes or timeouts | Proper close and release, accurate error reporting, bounded retries |
| Non-reading receiver | TCP connection stays open, but receiving app stops pulling data from socket | TCP receive window shrinks; sender gradually stalls; outbound data backs up | Backpressure activates, memory does not grow unboundedly, producer pauses |

The diagram below shows the backpressure path when the server pauses reading:

~~~mermaid
flowchart LR
    P[Sender-side producer] --> C[Netty client Channel]
    C --> T[TCP send buffer]
    T --> N[Network link]
    N --> R[Server-side TCP receive buffer]
    R --> S[Server sets autoRead = false]
    S --> R
    R -. "Buffer full, receive window shrinks" .-> N
    N -. "Sender socket drains slower" .-> C
    C --> W["Outbound pending bytes exceed high watermark"]
    W --> E["channelWritabilityChanged"]
    E --> P
~~~

Keep boundaries clear across the three layers:

- TCP regulates the byte stream between the two sockets. When the receiving app stops reading, the receive buffer fills and TCP shrinks or closes the receive window.
- Netty tracks pending outbound data inside `ChannelOutboundBuffer`. When that amount crosses the configured threshold, `Channel.isWritable()` can flip to `false`.
- The application decides whether to pause producers, buffer a bounded amount of work, reject new data, or close the connection.

`Channel.isWritable()` is a signal about Netty's outbound queue, not confirmation that the peer read or processed the message. Likewise, a successful write future does not prove the remote application received and processed the data.

## 2. Choosing the right test layer

No single tool accurately simulates every form of network failure. Choose the test layer according to what you need to prove.

| Layer | Tooling | Suited for testing | Limitations |
|---|---|---|---|
| Handler unit test | `EmbeddedChannel` | Decoders, encoders, state machines, exception handling, producer pause logic | Creates no TCP sockets; does not simulate TCP windows or packet loss |
| Integration test | `ServerBootstrap` and `Bootstrap` over NIO loopback | Connect, close, read pauses, write backlog, `channelInactive` | Buffers and scheduling depend on the OS |
| Network fault test | Toxiproxy or equivalent test proxy | Latency, jitter, bandwidth limits, timeouts, peer resets | Requires managing proxy process and toxic configs |
| OS network test | `tc netem` on Linux | Network-layer delay, jitter, loss, reordering | Needs network privileges; setup varies by environment |

### 2.1. Using EmbeddedChannel for handler logic

`EmbeddedChannel` is useful for checking data flowing through the pipeline without opening sockets:

- Push a `ByteBuf` inbound via `writeInbound` and check output messages.
- Send messages outbound via `writeOutbound` and verify encoded bytes.
- Inject exceptions into the pipeline to verify state transitions or error messages.
- End tests with `finishAndReleaseAll()` to release messages remaining in the channel.

Decoder test skeleton:

~~~java
@Test
void decoderRejectsIncompleteFrame() {
    EmbeddedChannel channel = new EmbeddedChannel(new FrameDecoder());

    try {
        ByteBuf input = Unpooled.buffer();
        input.writeShort(20);
        input.writeByte(1);

        assertFalse(channel.writeInbound(input));
        assertNull(channel.readInbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

This example illustrates test structure only; exact frame conditions must match the application protocol. Never use `EmbeddedChannel` to conclude that TCP backpressure works. `writeInbound` injects messages straight into the pipeline, bypassing OS socket receive buffers and kernel reading. Setting `autoRead=false` in such a test also does not prove the remote peer stopped sending.

### 2.2. Using real sockets to test transport

For TCP, stand up a server and client on `127.0.0.1` using `NioServerSocketChannel` and `NioSocketChannel`. The test can control timing:

1. Server accepts the connection.
2. Server disables auto-reading via `channel.config().setAutoRead(false)`.
3. Client sends data in bounded chunks.
4. Test observes `channelWritabilityChanged` and `isWritable()` state.
5. Server re-enables reading, or test closes the connection to verify cleanup paths.

Real sockets test TCP flow control and channel lifecycles. However, socket buffer sizes may be tuned by the OS; never assert that an exact fixed byte count will always flip a channel to non-writable across every machine.

### 2.3. Using a proxy for repeatable network conditions

Toxiproxy lets you inject bandwidth caps, latency, jitter, timeouts, or resets between client and server. For example, to test request/response under high RTT, add latency in the exact traffic direction the test intends to slow down. If testing both request and response latency, configure both directions.

On Linux, `tc netem` can add delay and packet loss to a test interface. The example below adds 200 ms average delay, 50 ms jitter, and 1% loss on loopback:

~~~bash
sudo tc qdisc add dev lo root netem delay 200ms 50ms loss 1%
~~~

After the test, delete the rule so subsequent runs are unaffected:

~~~bash
sudo tc qdisc del dev lo root
~~~

These commands target Linux and require appropriate privileges. On Windows or CI environments without `tc netem`, use a test proxy or a network emulator managed alongside the test fixture.

## 3. Testing slow networks

"Slow network" should be split into distinct characteristics because each creates different pressure:

- **High latency:** every request/response round trip takes longer, even when total data volume is small.
- **Low bandwidth:** data flows steadily but at a capped rate; outbound queues build up if the producer emits faster than link capacity.
- **Jitter:** transit times vary across packets or requests, creating unstable latency.
- **Packet loss:** TCP must retransmit lost segments; the application typically observes higher completion times rather than receiving a direct "packet lost" event.

A valuable test records both completion times and resource consumption. Checking only whether the final request succeeded misses cases where the system buffers excessive messages in memory while waiting.

### 3.1. Behaviors to verify

For a request/response flow, verify:

- Request deadlines are enforced and return errors when exceeded.
- In-flight request counts and queued bytes stay bounded.
- Producers slow down or pause when the channel becomes non-writable.
- When the network recovers, remaining valid data continues processing.
- An expired request never mistakenly completes another request's callback.
- `ByteBuf` and request-scoped resources are released on both success and timeout paths.

You can use `CONNECT_TIMEOUT_MILLIS` to bound connection establishment. For response waits, use protocol-layer deadlines, or `ReadTimeoutHandler` if the connection contract genuinely requires inbound data within an interval. `WriteTimeoutHandler` helps bound how long a write operation can remain incomplete. `IdleStateHandler` emits idle events so the application decides how to react.

A read timeout does not mean TCP has definitely disconnected. A healthy peer may take longer to compute, or the protocol may not send frequent data. Choose timeouts based on SLAs and the protocol; avoid using an overly aggressive threshold for every request type.

### 3.2. Never block the EventLoop waiting on the network

Never call `Thread.sleep`, `CountDownLatch.await()`, or blocking I/O on a channel's EventLoop. If one handler blocks the event loop, other channels sharing that event loop stop processing I/O, causing the test to create artificial stalls.

In tests, wait on conditions from the test coordinator thread with a finite deadline. In application code, use listeners, futures, or callbacks:

~~~java
channel.writeAndFlush(message).addListener(future -> {
    if (!future.isSuccess()) {
        handleWriteFailure(future.cause());
    }
});
~~~

Listeners normally run on the executor attached to the operation. If subsequent work is CPU-heavy or blocking, offload it to a suitable executor; do not keep the event loop busy.

## 4. Testing connection drops

Do not lump every disconnect mode into one test. At minimum, distinguish these cases:

| Disconnect mode | How to trigger in tests | Expected behavior |
|---|---|---|
| Graceful close | Peer calls `close()` | Remote channel sees EOF and enters inactive state |
| Connection reset | Proxy or peer forcefully resets socket | I/O may fail with an exception; channel closes and resources are freed |
| Silent packet drop | Proxy drops packets or network emulator blackholes traffic | Requests must not hang forever; deadlines or liveness policy trigger |
| Drop mid-write | Close/reset peer while outbound data remains | Pending write futures complete with transport outcome; buffers are released |

### 4.1. Observing the channel lifecycle

Handlers should handle related events consistently:

- `channelInactive` signals the channel is no longer active.
- `exceptionCaught` receives pipeline errors; the handler must decide whether to log, close the channel, or escalate to connection management.
- `ChannelFuture` listeners report the result of connect, write, or close operations.

Do not assume every OS throws the exact same exception class for the same disconnect condition. Tests should assert final state, resource cleanup, and application-level notifications; assert exact exception names only when the platform contract genuinely requires them.

Minimal handler example:

~~~java
final class ConnectionLifecycleHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        notifyConnectionClosed();
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        reportTransportFailure(cause);
        ctx.close();
    }
}
~~~

`notifyConnectionClosed()` and `reportTransportFailure()` represent application logic. They must be safe to call from the event loop, perform no blocking I/O, and never assume a callback runs only once across all layers. If multiple events lead to closing the connection, use idempotent state transitions so requests are not completed or close notifications emitted multiple times.

### 4.2. Testing bounded retries

Retry is an application-layer policy, not an automatic Channel responsibility. When testing reconnects, verify:

- Maximum attempt limits and exponential backoff with jitter to avoid thundering-herd reconnects.
- No waiting by blocking the event loop.
- Old channels and requests tied to old channels are terminated or transitioned cleanly.
- Only safe operations are retried. If the link breaks after sending a command but before receiving a reply, the client may not know whether the server processed it. Non-idempotent operations need idempotency keys or protocol reconciliation.

A successful write future only indicates Netty/transport processed the write per its contract. It does not prove the server read the message, decoded it, or committed business state.

## 5. Testing non-reading receivers and backpressure

This is a critical scenario where the server keeps the TCP connection open while the application stops consuming data—for example, when server processing is overloaded and wants to pause receiving more bytes.

### 5.1. Pausing inbound reads with autoRead

By default, Netty automatically requests reads when a channel is active. When the application needs to pause receiving temporarily, disable auto-read:

~~~java
channel.config().setAutoRead(false);
~~~

Once the processing layer has capacity again, re-enable it:

~~~java
channel.config().setAutoRead(true);
~~~

You can use manual-read mode and call `channel.read()` whenever you want the next read cycle. This policy helps when tying socket reads to processing queue capacity.

`autoRead=false` only stops Netty from actively reading inbound bytes from the socket. It does not automatically stop the sender-side producer. Only when the server's receive buffer fills does TCP apply backpressure to the sender's socket. That is why both ends of the connection must be tested.

### 5.2. Tracking outbound writability

Configure `WriteBufferWaterMark` with two thresholds:

- **High watermark:** when pending outbound bytes exceed this limit, the channel becomes non-writable.
- **Low watermark:** the channel becomes writable again once pending bytes fall below this limit.

Client configuration example:

~~~java
Bootstrap bootstrap = new Bootstrap()
    .group(clientGroup)
    .channel(NioSocketChannel.class)
    .option(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(32 * 1024, 64 * 1024)
    );
~~~

In this example, the low watermark is 32 KiB and the high watermark is 64 KiB. These are illustrative values; choose thresholds based on message sizes, concurrent channel count, and process memory budget.

The producer should stop emitting new writes when the channel becomes non-writable, and resume once writability returns:

~~~java
final class ProducerFlowHandler extends ChannelDuplexHandler {
    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) throws Exception {
        if (ctx.channel().isWritable()) {
            resumeProducer();
        } else {
            pauseProducer();
        }

        ctx.fireChannelWritabilityChanged();
    }
}
~~~

`pauseProducer()` and `resumeProducer()` must throttle the data source or application queue. Do not merely check `isWritable()` and keep pushing unlimited messages into another queue; that only moves memory bloat from Netty into application code.

Producer designs need explicit bounds on message count and total bytes. When hitting the limit, pick a business-appropriate policy: reject new requests, return an overload error, drop droppable data, spool temporarily to storage, or close the connection. No single policy fits every protocol.

### 5.3. Integration test when the server stops reading

The JUnit 5 example below creates a real TCP server on loopback. The server disables `autoRead` inside `initChannel`; the client writes small chunks until the channel flips to non-writable.

~~~java
@Test
void senderBecomesNonWritableWhenPeerStopsReading() throws Exception {
    NioEventLoopGroup boss = new NioEventLoopGroup(1);
    NioEventLoopGroup workers = new NioEventLoopGroup(1);
    NioEventLoopGroup clients = new NioEventLoopGroup(1);

    CountDownLatch accepted = new CountDownLatch(1);
    CountDownLatch becameNonWritable = new CountDownLatch(1);
    AtomicInteger receivedMessages = new AtomicInteger();
    AtomicReference<Channel> serverPeer = new AtomicReference<>();

    Channel server = null;
    Channel client = null;

    try {
        server = new ServerBootstrap()
            .group(boss, workers)
            .channel(NioServerSocketChannel.class)
            .childOption(ChannelOption.SO_RCVBUF, 4 * 1024)
            .childHandler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    // Disable reading before the channel registers and starts reading.
                    ch.config().setAutoRead(false);
                    ch.pipeline().addLast(new ChannelInboundHandlerAdapter() {
                        @Override
                        public void channelActive(ChannelHandlerContext ctx)
                                throws Exception {
                            serverPeer.set(ctx.channel());
                            accepted.countDown();
                            ctx.fireChannelActive();
                        }

                        @Override
                        public void channelRead(
                                ChannelHandlerContext ctx, Object msg) {
                            receivedMessages.incrementAndGet();
                            ReferenceCountUtil.release(msg);
                        }
                    });
                }
            })
            .bind(new InetSocketAddress("127.0.0.1", 0))
            .sync()
            .channel();

        client = new Bootstrap()
            .group(clients)
            .channel(NioSocketChannel.class)
            .option(ChannelOption.SO_SNDBUF, 4 * 1024)
            .option(
                ChannelOption.WRITE_BUFFER_WATER_MARK,
                new WriteBufferWaterMark(16 * 1024, 32 * 1024)
            )
            .handler(new ChannelDuplexHandler() {
                @Override
                public void channelWritabilityChanged(ChannelHandlerContext ctx)
                        throws Exception {
                    if (!ctx.channel().isWritable()) {
                        becameNonWritable.countDown();
                    }
                    ctx.fireChannelWritabilityChanged();
                }
            })
            .connect(server.localAddress())
            .sync()
            .channel();

        assertTrue(accepted.await(3, TimeUnit.SECONDS));

        byte[] chunk = new byte[4 * 1024];

        // Cap total test data to avoid creating an unbounded queue.
        for (int i = 0; i < 2048 && becameNonWritable.getCount() > 0; i++) {
            client.writeAndFlush(Unpooled.wrappedBuffer(chunk.clone()));
        }

        assertTrue(
            becameNonWritable.await(10, TimeUnit.SECONDS),
            "Client did not become non-writable within test timeout"
        );
        assertEquals(0, receivedMessages.get());
    } finally {
        if (client != null) {
            client.close().syncUninterruptibly();
        }

        Channel peer = serverPeer.get();
        if (peer != null) {
            peer.close().syncUninterruptibly();
        }

        if (server != null) {
            server.close().syncUninterruptibly();
        }

        clients.shutdownGracefully().syncUninterruptibly();
        workers.shutdownGracefully().syncUninterruptibly();
        boss.shutdownGracefully().syncUninterruptibly();
    }
}
~~~

This test illustrates how to exert pressure on a TCP socket and observe writability. `SO_SNDBUF` and `SO_RCVBUF` are hints to the OS, not guarantees of exact buffer sizes. Therefore:

- Across different operating systems, you may need to adjust total test data or use a bandwidth-limiting proxy to stabilize conditions.
- Never claim the high watermark equals a TCP threshold or unread peer bytes. It is strictly the outbound queue threshold tracked by Netty.
- Tests must never wait forever. If the condition does not trigger within the deadline, fail with socket configuration and environment details.
- Clean up the client, server child channel, server listening channel, and all event loop groups in `finally`.

To test recovery, re-enable reading on the server via `serverPeer.get().config().setAutoRead(true)`, then verify the client becomes writable again as outbound data drains. Recovery tests should have their own deadline and verify the producer resumes cleanly from where it paused.

### 5.4. Do not confuse inbound pause with outbound backpressure

The two mechanisms are related yet control opposite directions:

| Mechanism | Direction | Purpose |
|---|---|---|
| `setAutoRead(false)` | Inbound on receiving channel | Pauses Netty from reading bytes from the socket |
| `isWritable()` | Outbound on sending channel | Signals Netty's write queue crossed the threshold |
| `WriteBufferWaterMark` | Outbound on sending channel | Defines thresholds for writable/non-writable transitions |
| Application bounded queue | Producer/consumer layer | Bounds total work and memory retained by the application |

A design may pause inbound reads when processing queues fill while simultaneously tracking outbound writability for responses or reverse messages. Test each direction independently as well as when both directions stall simultaneously.

## 6. Managing ByteBuf and resources during failure tests

Slow networks and disconnects often extend message lifetimes longer than expected. That makes reference-counting bugs and queued buffer leaks surface more easily.

- When an inbound handler consumes a `ByteBuf` without forwarding it, the handler must release the buffer.
- When handing a message off to an async queue outside the pipeline, preserve clear ownership; call `retain()` as needed and release exactly once after processing.
- When calling `writeAndFlush(msg)`, outbound message ownership transfers to the pipeline. Never keep accessing or releasing the buffer as if the application still owned it.
- When a channel closes or writes fail, Netty handles releasing messages sitting in its outbound buffer; the application must still release buffers kept in its own queues.
- Tests should cover timeout, exception, cancel, and close paths to catch retained buffers left behind.

Never use an unbounded queue to "wait for the network to recover." If a producer emits faster than transmission rate for long periods, the queue grows until the process runs out of memory. Backpressure only works when channel signals connect to real bounds at the application layer.

## 7. TCP and UDP behave differently

The non-reading-receiver tests above focus on TCP. TCP provides an ordered byte stream, retransmissions, and flow control. When the receiver stops reading, the receive window shrinks and throttles send rate.

UDP has no equivalent flow-control mechanism:

- `DatagramChannel` can keep sending datagrams while the receiver does not read; datagrams are simply dropped when buffers fill.
- `isWritable()` still applies to Netty's local outbound queue, but it does not reflect the peer's capacity to receive datagrams.
- UDP does not automatically retransmit or guarantee order. If a protocol requires confirmation, retries, or rate limiting, the application must define its own ACKs, sequence numbers, timeouts, and drop policies.
- UDP tests should simulate packet loss, reordering, duplication, and receiver overload; never use TCP backpressure results to claim UDP is protected.

## 8. Recommended test matrix

An integration test suite can follow this matrix. Every test needs explicit deadlines, bounded data, and thorough cleanup.

| Scenario | How to inject fault | Key assertions |
|---|---|---|
| High RTT | Proxy adds latency and jitter | Requests stay within deadlines; event loop never blocks |
| Low bandwidth | Proxy caps throughput | Queues stay bounded; producer throttles |
| Packet loss | Proxy or `tc netem` adds loss | Requests finish within deadline; retries do not duplicate business effects |
| Graceful peer close | Server calls `close` | Client sees inactive state and fails pending requests |
| Peer reset | Proxy resets connection | Exceptions handled; channel and buffers cleaned up |
| Blackholed traffic | Proxy drops all traffic | Timeouts fire; requests are not held indefinitely |
| Receiver pauses reads | Server sets `autoRead` to `false` | Client eventually becomes non-writable under pressure |
| Receiver resumes reads | Server enables `autoRead` | Outbound backlog drains and producer resumes |
| Prolonged receiver overload | Keep reads paused past queue limit | Application rejects or handles per overload policy |
| UDP non-reading receiver | Stop consuming datagrams or shrink receive buffer | Packet loss handled per protocol; never assume TCP flow control |

Run handler unit tests frequently, loopback TCP integration tests in CI, and network-fault tests in a dedicated job with a controlled proxy or network environment. Record fault type, direction, delay/bandwidth settings, bytes sent, wait duration, and channel state so failures are reproducible.

## 9. Checklist when writing a network-fault test

Before wrapping up a test, verify:

- The test clearly documents whether it slows client-to-server or server-to-client traffic.
- The test distinguishes latency, bandwidth, packet loss, close, reset, and blackhole modes.
- Every wait enforces a finite deadline.
- No blocking operations occur inside handlers or on the event loop.
- Message count and total bytes generated during the test are bounded.
- Assertions focus on the application contract: request state, queues, channels, retries, and resource release.
- The test does not rely on a fixed socket buffer size or state-transition timing across every OS.
- All channels, proxies, event loop groups, and network rules are cleaned up afterward.
- For UDP, tests verify explicit loss and overload policies rather than extrapolating from TCP.

When these tests run reliably, the engineering team has proof that the Netty client/server handles slow links, broken connections, and non-reading peers without blocking event loops or letting memory queues grow without bound.

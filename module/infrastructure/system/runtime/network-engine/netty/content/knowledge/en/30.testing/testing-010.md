# Integration Testing Over Real Sockets and Dynamically Assigned Ports

Integration testing over real sockets verifies that a Netty application can open sockets, listen for connections, accept clients, and exchange data across the OS network stack. This complements `EmbeddedChannel` handler tests: traffic traverses the real TCP transport, yet runs entirely over the test machine's loopback interface without requiring external servers.

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, this skill ties together `EventLoop`, `Channel`, pipelines, and `ByteBuf` management into a verifiable end-to-end flow. A solid test starts a server, obtains an OS-assigned port, connects a client, verifies received data, and closes all resources even when assertions fail.

## When are real sockets needed?

`EmbeddedChannel` is great for verifying whether a handler transforms messages properly, whether a decoder rejects malformed frames, or whether an encoder emits the right bytes. However, it does not open OS sockets. Consequently, it cannot test issues arising during bind, connect, accept, TCP connection teardown, or coordinating channels across NIO transport.

Use real-socket tests when you need to confirm behaviors such as:

- The server binds to the intended address and port, and clients can connect to it.
- Server-side and client-side pipelines are initialized properly when channels are created.
- Data actually traverses TCP and arrives at the peer.
- Connection failures, channel closes, and `EventLoopGroup` shutdowns do not hang tests or leak threads.
- Transport settings, timeouts, or TLS configurations work in an environment close to production.

Do not replace every `EmbeddedChannel` test with real sockets. Embedded-channel handler tests are generally faster and isolate bugs better; real-socket tests should focus on the boundary between the application and the transport.

## Dynamic port allocation by binding port 0

Avoid hardcoding ports like `8080` in tests. Another process may already occupy that port, multiple tests may run in parallel, or CI may execute multiple builds on the same host. Those scenarios cause flaky failures even when Netty logic is sound.

For TCP sockets, pass port `0` in the bind address to ask the operating system to pick an available port:

```java
InetAddress loopback = InetAddress.getLoopbackAddress();
InetSocketAddress address = new InetSocketAddress(loopback, 0);

Channel serverChannel = serverBootstrap.bind(address).sync().channel();
InetSocketAddress boundAddress =
    (InetSocketAddress) serverChannel.localAddress();
int assignedPort = boundAddress.getPort();
```

Only read `localAddress()` after binding succeeds. At that point, `assignedPort` is the actual port the server socket is listening on; the client can connect to that exact port. Because the server keeps the socket open throughout the test, there is no race window between port discovery and binding.

Avoid creating a `ServerSocket(0)` to probe for a free port, closing it, and then telling Netty to bind that port. Another process can claim the port in the gap between those two steps. Let the Netty channel itself bind port `0`, then read the port from the bound channel.

Bind to loopback, such as `InetAddress.getLoopbackAddress()`, so the test accepts only local connections. Use the same loopback address for server and client; there is no need to expose the server on all interfaces with `0.0.0.0`. Dynamic ports solve port conflicts, while loopback restricts test exposure.

## An end-to-end TCP test

The example below uses JUnit 5 and Netty NIO. The server receives a `ByteBuf` and echoes its contents back to the client. The client sends a byte array and waits for the response within a bounded timeout. The code creates a separate `EventLoopGroup` per role so test resource lifecycles remain explicit.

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
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

import java.io.ByteArrayOutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class NettySocketIntegrationTest {
    private static final byte[] REQUEST =
        "netty-socket-test".getBytes(StandardCharsets.UTF_8);

    private final InetAddress loopback = InetAddress.getLoopbackAddress();

    private EventLoopGroup bossGroup;
    private EventLoopGroup workerGroup;
    private EventLoopGroup clientGroup;
    private Channel serverChannel;

    @BeforeEach
    void startServer() throws Exception {
        bossGroup = new NioEventLoopGroup(1);
        workerGroup = new NioEventLoopGroup(1);

        ServerBootstrap serverBootstrap = new ServerBootstrap()
            .group(bossGroup, workerGroup)
            .channel(NioServerSocketChannel.class)
            .childHandler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel channel) {
                    channel.pipeline().addLast(
                        new SimpleChannelInboundHandler<ByteBuf>() {
                            @Override
                            protected void channelRead0(
                                ChannelHandlerContext context, ByteBuf message) {
                                // This handler auto-releases message after channelRead0.
                                // retainedDuplicate creates a reference owned by outbound write.
                                context.writeAndFlush(message.retainedDuplicate());
                            }
                        }
                    );
                }
            });

        // Port 0 asks the OS to assign an available port.
        serverChannel = serverBootstrap
            .bind(new InetSocketAddress(loopback, 0))
            .sync()
            .channel();
    }

    @AfterEach
    void stopServerAndEventLoops() throws InterruptedException {
        if (serverChannel != null) {
            serverChannel.close().sync();
        }
        shutdown(clientGroup);
        shutdown(workerGroup);
        shutdown(bossGroup);
    }

    private static void shutdown(EventLoopGroup group)
        throws InterruptedException {
        if (group != null) {
            group.shutdownGracefully(0, 5, TimeUnit.SECONDS).sync();
        }
    }

    @Test
    @Timeout(value = 10, unit = TimeUnit.SECONDS)
    void clientReceivesEchoFromRealTcpServer() throws Exception {
        InetSocketAddress boundAddress =
            (InetSocketAddress) serverChannel.localAddress();
        int assignedPort = boundAddress.getPort();
        assertTrue(assignedPort > 0, "OS must assign a valid TCP port");

        CompletableFuture<byte[]> response = new CompletableFuture<>();
        clientGroup = new NioEventLoopGroup(1);

        Channel clientChannel = new Bootstrap()
            .group(clientGroup)
            .channel(NioSocketChannel.class)
            .handler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel channel) {
                    channel.pipeline().addLast(
                        new SimpleChannelInboundHandler<ByteBuf>() {
                            private final ByteArrayOutputStream received =
                                new ByteArrayOutputStream();

                            @Override
                            protected void channelRead0(
                                ChannelHandlerContext context, ByteBuf message) {
                                byte[] chunk = new byte[message.readableBytes()];
                                message.readBytes(chunk);
                                received.write(chunk, 0, chunk.length);

                                // TCP is a byte stream: one write is not guaranteed
                                // to correspond to exactly one channelRead.
                                if (received.size() >= REQUEST.length) {
                                    response.complete(received.toByteArray());
                                }
                            }

                            @Override
                            public void exceptionCaught(
                                ChannelHandlerContext context, Throwable cause) {
                                response.completeExceptionally(cause);
                                context.close();
                            }
                        }
                    );
                }
            })
            .connect(new InetSocketAddress(loopback, assignedPort))
            .sync()
            .channel();

        try {
            // wrappedBuffer transfers ByteBuf ownership to the write operation.
            clientChannel.writeAndFlush(Unpooled.wrappedBuffer(REQUEST.clone()))
                .sync();

            byte[] actual = response.get(5, TimeUnit.SECONDS);
            assertArrayEquals(REQUEST, actual);
        } finally {
            clientChannel.close().sync();
        }
    }
}
```

Key points in this example:

1. The server binds directly to loopback on port `0`, waits for `ChannelFuture` completion, and then reads `serverChannel.localAddress()`.
2. The client connects to the exact assigned port. No fixed port needs to be configured in tests.
3. The server uses `SimpleChannelInboundHandler<ByteBuf>`, so Netty automatically releases the input message after `channelRead0`. `retainedDuplicate()` creates a new reference owned by the outbound write; forwarding `message` without retaining inside an auto-releasing handler could free the buffer before the write finishes.
4. The client accumulates received bytes until the expected length arrives. TCP provides a byte stream; sender `write` boundaries are not guaranteed message boundaries on the receiver.
5. `response.get(5, TimeUnit.SECONDS)` and `@Timeout` enforce wait limits. The test never uses `Thread.sleep()` to guess when data arrives.
6. The client closes in `finally`; the server channel and all three `EventLoopGroup` instances close in `@AfterEach`. Thus, resources are reclaimed even if assertions or connection operations throw.

The `sync()`, `get()`, and latch waits in the example run on the JUnit test thread. Never invoke these blocking calls from handlers or callbacks executing on the event loop: the event loop must stay free to process I/O and callbacks that complete the very operation being awaited.

## Managing lifecycle and avoiding flaky tests

A reliable socket test controls both startup and teardown:

| Phase | What to do | Why |
|---|---|---|
| Setup | Create `EventLoopGroup`, configure `ServerBootstrap`, bind loopback port `0` | Each test gets isolated transport and port |
| Server confirmation | Wait for bind success, read port from `serverChannel.localAddress()` | Client connects only after server is truly listening |
| Connect | Use `Bootstrap` and `NioSocketChannel` to connect to the assigned port | Tests the real TCP path through the OS |
| Data exchange | Send messages, collect response bytes, and apply finite timeouts | Avoids dependence on scheduling timing or TCP fragmentation |
| Cleanup | Close client, server channel, then shut down groups | Prevents socket, event loop, and thread leaks between tests |

Principles to reduce random failures:

- Never use `Thread.sleep()` to wait for server readiness or responses. Use `ChannelFuture`, `CompletableFuture`, `CountDownLatch`, or bounded synchronization primitives.
- Never share an `EventLoopGroup` or mutable stateful handlers across tests running in parallel unless the test design explicitly manages that sharing. Creating handlers inside `ChannelInitializer` gives each channel its own instance.
- Set timeouts on both the test and result waits. When a timeout triggers, cleanup must still close channels and groups.
- Never assume one send produces one receive. For application protocols, explicitly test decoders/encoders and framing such as length fields or delimiters; the echo example accumulates by known length only to illustrate transport behavior.
- Keep tests independent of external networks, DNS, and shared services. Loopback keeps results deterministic without relying on Internet connectivity.
- If tests run in parallel, port `0` gives each server an OS-assigned port. There is no need to scan port ranges or share a fixed port.

If a server accepts multiple clients or tests create connections that are not closed immediately, track child channels with a `ChannelGroup` and close that group during cleanup. Closing the listening channel only stops new connections; it does not replace closing already accepted connections.

## Extending for UDP and TLS

For UDP, dynamic port allocation follows the same rule: bind `NioDatagramChannel` to `new InetSocketAddress(loopback, 0)`, wait for bind completion, and read the port from `channel.localAddress()`. However, UDP transmits discrete datagrams via `DatagramPacket`; tests must assert datagram boundaries and addresses rather than accumulating bytes like a TCP stream. When sending, use the target address obtained from the bound server socket.

If the application uses TLS, a plain TCP test only proves socket connectivity and byte transport. Install `SslHandler` in test pipelines with appropriate test certificates, wait for `handshakeFuture()` to complete with a timeout, and only then send application data. That way, the test verifies both the handshake and post-TLS data flow.

The example above uses Netty's NIO transport (`NioServerSocketChannel`, `NioSocketChannel`). If production uses native transports such as epoll or kqueue, you can add a corresponding integration test group where native libraries are available. Never treat NIO tests as proof covering every native transport.

## Troubleshooting common failures

| Symptom | Common cause | What to check |
|---|---|---|
| Bind failed | Invalid address, group already shut down, or OS error | Inspect `ChannelFuture` cause; confirm group is active and loopback address is supported |
| Client connects to wrong port | Read port before bind completed or accidentally used a hardcoded config port | Only read port from `serverChannel.localAddress()` after `bind().sync()` |
| Test intermittently reports port in use | Test uses a fixed port or probes a port before binding | Bind directly to port `0` inside each test |
| Test times out waiting for response | Server hasn't accepted, pipeline misconfigured, mismatched addresses, or handler didn't respond | Inspect connect future, both pipelines, and exceptions; log local/remote addresses if needed |
| Test passes locally but hangs in CI | Missing timeouts or missing cleanup on test failure | Set finite timeouts and close all channels/groups in `finally` or lifecycle hooks |
| `ByteBuf` leak warnings appear | Handler kept buffer without releasing, or forwarded buffer through auto-releasing handler without retain | Audit ownership at each step; use `retainedDuplicate()` when forwarding from `SimpleChannelInboundHandler` |

When diagnosing failures, log local and remote addresses, `ChannelFuture` status, and exception causes. Never log sensitive payloads merely to make tests easier to debug.

## Completion checklist

- [ ] Server binds loopback on port `0` and publishes the port only after bind succeeds.
- [ ] Client connects using the port read from the active server channel.
- [ ] Test verifies received data against expected contents or bytes, not just connection success.
- [ ] All waits specify timeouts and never block the event loop.
- [ ] `ByteBuf` ownership is properly preserved when handlers read, forward, or write data.
- [ ] Client channel, server channel, and all `EventLoopGroup` instances are closed even when tests fail.
- [ ] Tests do not depend on fixed ports, external services, or `sleep`-based waiting.

When these criteria are met, real-socket tests provide evidence that the Netty configuration works across the OS transport in a repeatable integration scenario. `EmbeddedChannel` tests continue covering individual handlers and codecs in detail; both testing layers complement each other to cover pipeline logic as well as real network connections.

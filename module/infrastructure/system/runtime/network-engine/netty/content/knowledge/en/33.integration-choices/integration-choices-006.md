# Embedding a Netty TCP Server into a Java Application

Netty can run as a TCP server directly inside the Java process serving business logic. The application owns the server lifecycle, while Netty manages sockets, I/O threads, pipelines, and per-connection buffers. This integration style fits when an application needs to expose a dedicated TCP protocol alongside HTTP APIs, or needs low-latency binary communication while sharing the same deployment unit and existing business services.

This lesson builds a TCP server that starts and stops with the application, routes requests from the pipeline to the business layer, handles errors and load pressure, and is testable at both the pipeline and real-socket levels. Examples use Netty 4.1, Java 17, and an illustrative protocol with a 4-byte frame length preceding a UTF-8 body. This protocol is strictly for illustrating integration; real systems must define their own message formats and compatibility rules.

After this lesson, learners will be able to:

- Decide when to embed Netty in the same JVM versus when to split it into a separate service.
- Manage `EventLoopGroup`, the listening `Channel`, and child connections according to the application lifecycle.
- Organize a pipeline with TLS, frame decoders, encoders, and business handlers in the right order.
- Offload potentially blocking work to a bounded executor and return results safely to the EventLoop.
- Combine queue bounds, write buffer watermarks, and demand-based reads to control load.
- Test logic with `EmbeddedChannel` and verify bind, connect, and shutdown over TCP loopback.

## 1. Choosing the Right Integration Style

Embedding Netty means the TCP listener runs in the same process and deployment lifecycle as the Java application. It does not automatically turn a TCP socket into an HTTP endpoint, nor does it replace the web server used by the framework. Both servers can coexist, typically on two separate ports and two distinct protocols.

| Deployment Approach | When Appropriate | Main Trade-off |
|---|---|---|
| Embed Netty in the application | TCP server needs to call business services directly, share configuration, and release together with the app | Resource bugs or TCP server overload can affect other components in the same JVM |
| Run Netty as a separate service | Need independent scaling, deployment, resource limits, or fault isolation | Must manage inter-service communication, internal auth, and operate an extra deployment unit |
| Use an existing HTTP endpoint | Clients and protocols already fit HTTP with no need for a dedicated TCP socket | Cannot meet requirements for custom binary protocols or specialized long-lived TCP connections |

Embed when the benefits of sharing a process outweigh the need for isolation. If the TCP server has a vastly different load profile from HTTP, needs independent scaling, or has different reliability requirements, splitting into a separate process is usually easier to manage. Do not choose embedding merely because creating a `ServerBootstrap` takes few lines; the real cost lies in lifecycle management, resource bounds, and blast radius when one protocol fails.

## 2. Architectural Boundaries Within the Same JVM

A clean design divides responsibilities into four layers:

1. **Application lifecycle** creates configuration, starts the TCP server, publishes readiness, and requests stop when the app shuts down.
2. **Netty transport** owns `EventLoopGroup`, the listening `Channel`, and `Channel` instances representing client connections.
3. **Protocol pipeline** decodes bytes into messages, validates format, dispatches messages to handlers, and encodes responses.
4. **Application service** executes business logic, accesses data stores, or calls other systems. This layer does not need to know about `ByteBuf` or `Channel` without a specific reason.

Typical processing flow:

~~~mermaid
flowchart LR
    C[TCP Client] --> S[ServerSocketChannel]
    S --> E[EventLoop]
    E --> P[TLS and Pipeline]
    P --> D[Decoder and Handler]
    D --> A[Application Service]
    A --> D
    D --> P
    P --> E
    E --> C
~~~

The application should own a Netty server manager object. That object is responsible for creating and releasing resources. Each connection has its own `Channel` and pipeline; stateful per-connection handlers should be instantiated inside `ChannelInitializer`. Shared business services are passed into handlers via constructors or a dependency-injection-managed factory.

Keeping this boundary prevents leaking `ChannelHandlerContext`, `ByteBuf`, or `ChannelFuture` into every business class. The handler translates between the protocol model and service calls; the service returns business results; the handler decides how to send results over the connection.

## 3. Declaring Dependencies and Choosing a Transport

With Maven, use the Netty BOM to lock modules to the same version. Choose a Netty 4.1.x version approved by the project with security updates; never mix different module versions.

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.netty</groupId>
      <artifactId>netty-bom</artifactId>
      <version>${netty.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-transport</artifactId>
  </dependency>
  <dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-codec</artifactId>
  </dependency>
  <dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-handler</artifactId>
  </dependency>
</dependencies>
~~~

The `netty.version` property must be defined in the project's properties or parent POM with a specific version. `netty-transport` provides bootstrap, channels, and event loops; `netty-codec` provides decoders and encoders; `netty-handler` provides handlers such as SSL/TLS. Other dependencies should only be added when actually used by the application.

The examples below use NIO with `NioServerSocketChannel`, running on the JDK without extra native libraries. Netty also offers native transports such as epoll on Linux or kqueue on BSD/macOS. Only choose a native transport when the project manages exact OS and CPU architecture artifacts, tests on target environments, and has an appropriate fallback path. Never let an optional native transport become a hidden startup requirement across all machines.

## 4. Defining Framing Before Writing Handlers

TCP is an ordered byte stream. A single socket read may contain part of a message, exactly one message, or multiple adjacent messages. Read boundaries are not message boundaries. Therefore, business handlers must never assume each `channelRead` event corresponds to one complete request.

The example in this lesson uses this format:

| Component | Rule |
|---|---|
| Header | Unsigned integer per protocol convention, 4 bytes, big-endian |
| Length | Number of bytes in the body, excluding the 4-byte header |
| Body | UTF-8 string in the example |
| Limit | Maximum 64 KiB body |
| Response | Same framing, body prefixed with the string `OK` |

Production protocols must also define versioning, message types, error codes, timeouts, authentication, size limits, and invalid-data handling. Length calculation scope, byte order, charset, and client-server compatibility rules must be agreed upon explicitly. Both sides must adhere to the same protocol contract.

Netty provides `LengthFieldBasedFrameDecoder` to reassemble TCP chunks into frames. With a 4-byte header at offset 0, frame length covering header and body, and stripping the header before passing the body to the next decoder, the configuration is:

~~~java
private static final int LENGTH_FIELD_BYTES = 4;
private static final int MAX_BODY_BYTES = 64 * 1024;
private static final int MAX_FRAME_BYTES =
    LENGTH_FIELD_BYTES + MAX_BODY_BYTES;

new LengthFieldBasedFrameDecoder(
    MAX_FRAME_BYTES,
    0,
    LENGTH_FIELD_BYTES,
    0,
    LENGTH_FIELD_BYTES
);
~~~

The final argument tells the decoder to strip the 4-byte header from the output frame. `MAX_FRAME_BYTES` includes the header. Enforce the limit directly in the decoder so a client cannot send an enormous length and force the server to accumulate unbounded memory. If a protocol uses a different length size, offset, or extended header, recalculate the parameters rather than copying the example verbatim.

## 5. Organizing Inbound and Outbound Pipelines

A pipeline has two processing directions. Inbound events flow from the head of the pipeline to the tail. Outbound events flow backward from the tail toward the head. Handler insertion order therefore directly affects encoding results.

For our illustrative protocol, the pipeline order is:

1. TLS handler if TLS is enabled.
2. `LengthFieldBasedFrameDecoder` to split TCP frames.
3. `StringDecoder` to convert body bytes into UTF-8 strings.
4. `LengthFieldPrepender` to prepend the length header on outbound data.
5. `StringEncoder` to encode strings as UTF-8.
6. Business handler at the end of the pipeline.

When receiving data, TLS decrypts first, the frame decoder splits messages, `StringDecoder` produces strings, and the business handler processes them. When the handler calls `ctx.writeAndFlush` with a string, the outbound flow traverses backward through `StringEncoder`, `LengthFieldPrepender`, TLS, and finally the socket. Thus, encoders are added before the business handler in pipeline registration order.

~~~mermaid
flowchart LR
    subgraph Inbound
      I[Socket] --> T[TLS decode]
      T --> F[Frame decoder]
      F --> S[String decoder]
      S --> H[Business handler]
    end
    subgraph Outbound
      H2[Business handler] --> E[String encoder]
      E --> L[Length prepender]
      L --> T2[TLS encode]
      T2 --> O[Socket]
    end
~~~

If a handler calls `ctx.writeAndFlush`, Netty starts searching for outbound handlers from the current context toward the head of the pipeline. If calling `channel.writeAndFlush`, the search starts from the tail of the pipeline. Choose the API intentionally and verify ordering with a pipeline test; many encoder bugs stem not from the encoder itself, but from handler placement or where the outbound event starts.

Handlers with per-client state should be instantiated inside `ChannelInitializer`. Only mark a handler `@Sharable` when it truly holds no per-connection mutable state and all concurrent dependencies are thread-safe. Never share a handler holding buffers, sequence numbers, or authentication state across channels.

### `ByteBuf` Ownership in the Pipeline

`ByteBuf` is a reference-counted object. When `refCnt` reaches 0, the memory managed by the buffer can be freed or returned to a pool. Handlers must know whether they own a buffer or merely borrow it. `SimpleChannelInboundHandler` automatically releases inbound messages after `channelRead0` returns; therefore, do not store received `ByteBuf` instances in fields or pass them to async tasks after the callback returns without properly retaining them. In the main example, `StringDecoder` converts `ByteBuf` to `String` before the business handler runs, sparing that handler from managing input `ByteBuf` lifecycles.

`ChannelInboundHandlerAdapter` does not automatically release messages. If a handler consumes a `ByteBuf` without forwarding it, it must release the buffer. If calling `fireChannelRead` to pass the message to the next handler, ownership transfers along with the message. When needing a buffer after the callback, call `retain` or create a `retainedDuplicate`; a plain `duplicate` does not increment the reference count. For small payloads, copying into an immutable DTO is usually easier to manage than tracking `ByteBuf` ownership across multiple threads.

## 6. Building a Minimal Embeddable TCP Server

The class below owns two event loop groups: one group accepts connections and another handles I/O for child connections. A single boss event loop usually suffices for a typical TCP server; the worker group uses Netty's default sizing in the example. High-load systems should measure and configure worker counts based on CPU, workload type, and resource limits.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.net.InetSocketAddress;
import java.net.SocketAddress;
import java.nio.charset.StandardCharsets;

public final class NettyTcpServer implements AutoCloseable {
    private static final int LENGTH_FIELD_BYTES = 4;
    private static final int MAX_BODY_BYTES = 64 * 1024;
    private static final int MAX_FRAME_BYTES =
        LENGTH_FIELD_BYTES + MAX_BODY_BYTES;

    private final EventLoopGroup bossGroup = new NioEventLoopGroup(1);
    private final EventLoopGroup workerGroup = new NioEventLoopGroup();

    private volatile Channel serverChannel;
    private boolean closed;

    public synchronized void start(SocketAddress address)
            throws InterruptedException {
        if (closed) {
            throw new IllegalStateException("Server has already been closed");
        }
        if (serverChannel != null) {
            throw new IllegalStateException("Server is already started");
        }

        ServerBootstrap bootstrap = new ServerBootstrap()
            .group(bossGroup, workerGroup)
            .channel(NioServerSocketChannel.class)
            .option(ChannelOption.SO_BACKLOG, 256)
            .childOption(ChannelOption.TCP_NODELAY, true)
            .childOption(ChannelOption.SO_KEEPALIVE, true)
            .childOption(
                ChannelOption.WRITE_BUFFER_WATER_MARK,
                new WriteBufferWaterMark(32 * 1024, 64 * 1024)
            )
            .childHandler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel channel) {
                    channel.pipeline()
                        .addLast(
                            "frameDecoder",
                            new LengthFieldBasedFrameDecoder(
                                MAX_FRAME_BYTES,
                                0,
                                LENGTH_FIELD_BYTES,
                                0,
                                LENGTH_FIELD_BYTES
                            )
                        )
                        .addLast(
                            "stringDecoder",
                            new StringDecoder(StandardCharsets.UTF_8)
                        )
                        .addLast(
                            "lengthEncoder",
                            new LengthFieldPrepender(LENGTH_FIELD_BYTES)
                        )
                        .addLast(
                            "stringEncoder",
                            new StringEncoder(StandardCharsets.UTF_8)
                        )
                        .addLast("requestHandler", new RequestHandler());
                }
            });

        ChannelFuture bindFuture = bootstrap.bind(address);
        try {
            bindFuture.sync();
            serverChannel = bindFuture.channel();
        } catch (InterruptedException exception) {
            bindFuture.cancel(false);
            Thread.currentThread().interrupt();
            close();
            throw exception;
        } catch (RuntimeException exception) {
            bindFuture.channel().close();
            close();
            throw exception;
        }
    }

    public int port() {
        Channel channel = serverChannel;
        if (channel == null || !channel.isActive()) {
            throw new IllegalStateException("Server is not bound");
        }
        return ((InetSocketAddress) channel.localAddress()).getPort();
    }

    @Override
    public synchronized void close() {
        if (closed) {
            return;
        }
        closed = true;

        Channel channel = serverChannel;
        serverChannel = null;
        if (channel != null) {
            channel.close().syncUninterruptibly();
        }

        bossGroup.shutdownGracefully().syncUninterruptibly();
        workerGroup.shutdownGracefully().syncUninterruptibly();
    }

    static final class RequestHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext context,
                String request) {
            String response = "OK " + request.trim();
            context.writeAndFlush(response);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext context,
                Throwable cause) {
            // In real applications, emit structured logs without logging secrets.
            context.close();
        }
    }
}
~~~

Several points in the example must be clearly understood:

- `ServerBootstrap.bind` creates the listening channel. The server channel accepts connections; each client is represented by Netty as a child channel with its own pipeline.
- `SO_BACKLOG` is a hint for the OS pending-connection queue size; effective values depend on OS limits.
- `TCP_NODELAY` disables Nagle's algorithm on child channels, which can reduce latency for small messages while increasing packet count. Measure against your workload.
- `SO_KEEPALIVE` enables OS-level TCP keepalive. It does not replace protocol-level heartbeats or business timeouts.
- `WRITE_BUFFER_WATER_MARK` sets thresholds for the writable state of the outbound buffer. It does not automatically bound all application-created queues.
- `start` calls `sync` to return only after bind succeeds. This is an intentional wait on the application startup thread, never to be called from an EventLoop.
- `close` waits for resource cleanup and must also be called from a lifecycle management thread, never inside a handler or EventLoop.

The `port` method is handy when binding port `0` in tests. In production, ports usually come from configuration. If bind fails—for instance, the port is already taken or the bind address does not exist—`start` throws an exception and shuts down the created event loops. Applications must treat bind failure as a startup failure if the TCP listener is mandatory.

## 7. Integrating the Server into the Application Lifecycle

In a standalone Java program, the manager object can be created at startup and closed via a shutdown hook:

~~~java
import java.net.InetSocketAddress;

public final class Application {
    public static void main(String[] args) throws InterruptedException {
        NettyTcpServer server = new NettyTcpServer();
        server.start(new InetSocketAddress("0.0.0.0", 9000));

        Runtime.getRuntime().addShutdownHook(
            new Thread(server::close, "netty-shutdown")
        );
    }
}
~~~

Binding `0.0.0.0` listens on all IPv4 interfaces on the host. Use it only when that is the deployment intent; if the listener is meant only for local processes or a specific interface, bind a specific address. In containers, configure the bind address and published ports to match the platform's networking.

In a Spring application, a bean implementing `SmartLifecycle` is a suitable integration point. `start` reads configuration, calls `server.start`, and marks running only after bind succeeds. `stop` closes the server and invokes the completion callback only after closing finishes. Choose a `phase` so the TCP server stops before services that handlers still need during draining. If using `@PreDestroy` or `destroyMethod`, ensure the object has a single lifecycle owner and closing is idempotent.

Never start Netty inside a static initializer. That makes initialization order hard to control, makes injecting configuration and dependencies awkward, and can spawn threads before the application context is ready. Likewise, never create a new `EventLoopGroup` per connection; groups are shared across many channels and live for the server's lifetime.

Readiness should transition to ready only after bind succeeds and required dependencies are ready. During shutdown, transition readiness to not-ready before closing the listener so orchestrators have time to stop sending new traffic.

## 8. Bringing Business Services into Handlers

Handlers should keep protocol work concise: validate message structure, check limits, convert data, call services, and send responses. Services can be passed into handler constructors from `ChannelInitializer`. If a service is a singleton accessed by multiple EventLoops, it must support concurrent access or manage synchronization itself.

A simple request handler can invoke a service directly if the operation is genuinely short, non-blocking, and has predictable execution time. JDBC queries, file reads, synchronous HTTP calls, long lock waits, or heavy CPU computations should not run on the EventLoop. One EventLoop typically serves many channels; a blocking operation can stall all channels on that loop.

Example creating an executor with bounded threads and queue:

~~~java
ThreadPoolExecutor businessExecutor = new ThreadPoolExecutor(
    8,
    8,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(512),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

This is an illustrative configuration only. Pool and queue sizes must be based on processing time, connection count, CPU, dependency limits, and latency targets. `AbortPolicy` surfaces overload as `RejectedExecutionException` so the handler can respond gracefully.

For potentially blocking work, offload to the bounded executor:

~~~java
try {
    businessExecutor.execute(() -> {
        final String response;
        try {
            response = applicationService.handle(request);
        } catch (RuntimeException failure) {
            scheduleResponse(context, "ERR");
            return;
        }
        scheduleResponse(context, response);
    });
} catch (RejectedExecutionException overloaded) {
    context.writeAndFlush("BUSY");
}
~~~

`scheduleResponse` dispatches the write back onto the channel's executor:

~~~java
private static void scheduleResponse(
        ChannelHandlerContext context,
        String response) {
    try {
        context.executor().execute(() -> {
            if (context.channel().isActive()) {
                context.writeAndFlush(response);
            }
        });
    } catch (RejectedExecutionException shuttingDown) {
        context.channel().close();
    }
}
~~~

This illustrates the execution flow rather than a complete executor implementation. In production, `businessExecutor` should have bounded threads and queue, a clear rejection policy, recognizable thread names, and a shutdown mechanism. When the executor rejects a task, the handler should reply with an overload error or close the connection per protocol contract. Never use an unbounded queue to mask request arrival rates exceeding processing capacity.

The executor snippets require corresponding `java.util.concurrent` imports, including `ArrayBlockingQueue`, `RejectedExecutionException`, `ThreadPoolExecutor`, and `TimeUnit`.

If work may finish after the client has closed the connection, check whether the channel is still active before writing. If the operation has side effects, a client disconnect does not automatically cancel those side effects; deadlines, idempotency keys, or cancellation mechanisms must be designed at the business layer.

Offloading multiple requests from the same connection onto a shared pool can return responses out of order because tasks finish out of arrival order. If the protocol requires ordering, process sequentially per channel, use sequence numbers with reordering, or require clients to match requests/responses using correlation IDs. Never assume the EventLoop automatically restores order after work is scattered across multiple threads.

## 9. Backpressure and Resource Limits

When a client reads slowly or the server produces responses faster than the network rate, the outbound buffer grows. Netty uses write buffer watermarks to toggle `Channel.isWritable`. Handlers can listen to `channelWritabilityChanged` and throttle new data generation when the channel becomes non-writable.

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext context) {
    if (context.channel().isWritable()) {
        readGate.resume(ReadPauseReason.OUTBOUND_BACKLOG);
    } else {
        readGate.pause(ReadPauseReason.OUTBOUND_BACKLOG);
    }
    context.fireChannelWritabilityChanged();
}
~~~

`readGate` in the example represents the application's read-state coordinator. It needs to aggregate multiple pause reasons, such as outbound backlog, full business executor, draining state, or unavailable dependencies. Only re-enable `AUTO_READ` when every pause reason has cleared. If individual handlers call `setAutoRead(true)` unaware of other handlers' state, one pause reason can accidentally clear another.

`WRITE_BUFFER_WATER_MARK` governs signals based on pending outbound write data. It does not automatically limit `businessExecutor` queues, pending application response lists, or inbound data clients can send. Limits are needed at every layer:

- Frame size and total bytes allowed to accumulate per connection.
- Concurrent in-flight requests per connection and across the whole server.
- Task count and queue capacity of the business executor.
- Pending outbound responses or bytes.
- Processing duration, wait timeouts, and connection lifetimes.

Under rising pressure, the application can pause reading via `AUTO_READ`, call `read` only on demand, cap in-flight requests, reject new requests, or close connections violating limits. Choices must fit the protocol. Never simply grow heap or queue limits: doing so turns brief overload spikes into prolonged out-of-memory failures.

## 10. Adding TLS to the TCP Server

When data traverses untrusted networks, consider TLS to protect confidentiality, integrity, and peer authentication. Netty provides `SslContext` and `SslHandler`. Build `SslContext` when server configuration loads, then create a separate `SslHandler` for each channel because each connection maintains its own handshake state.

~~~java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import java.io.File;
import javax.net.ssl.SSLException;

private static SslContext createSslContext(
        File certificateChainFile,
        File privateKeyFile) throws SSLException {
    return SslContextBuilder
        .forServer(certificateChainFile, privateKeyFile)
        .build();
}

channel.pipeline()
    .addLast("tls", sslContext.newHandler(channel.alloc()))
    .addLast("frameDecoder", new LengthFieldBasedFrameDecoder(
        MAX_FRAME_BYTES, 0, 4, 0, LENGTH_FIELD_BYTES
    ))
    .addLast("stringDecoder", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("lengthEncoder", new LengthFieldPrepender(LENGTH_FIELD_BYTES))
    .addLast("stringEncoder", new StringEncoder(StandardCharsets.UTF_8))
    .addLast("requestHandler", new RequestHandler());
~~~

The TLS handler sits before decoders in pipeline order so inbound bytes are decrypted before framing. Outbound, data flows backward through the pipeline and is encrypted by TLS before hitting the socket. Configure handshake timeouts, TLS versions, cipher suites, client authentication if needed, and certificate policies. Never share a single SSL engine across connections, never log private keys or secrets, and never disable certificate verification just to make tests pass.

TLS handshake is part of the connection lifecycle. You may need to limit concurrent handshakes, handshake timeouts, and connection rates to reduce resource exhaustion risks. When rotating certificates, have a strategy to build a new context and let existing connections terminate per policy; do not assume already-open connections automatically pick up new certificates.

## 11. Connection Management and Graceful Shutdown

Closing the listening channel stops the server from accepting new connections, but does not automatically close already-accepted child channels. If the application requires controlled shutdown, track child channels, mark the system as draining, and wait for in-flight requests within a finite grace window.

`ChannelGroup` can manage the set of child channels:

~~~java
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

private final ChannelGroup childChannels =
    new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

// Inside initChannel:
childChannels.add(channel);
~~~

A realistic shutdown sequence:

1. Transition readiness to not-ready so orchestrators stop sending new connections.
2. Mark the business layer as draining; reject new requests or return a busy code per protocol.
3. Close the server channel to stop accepting new connections.
4. Wait for in-flight request count to drop to 0 within the configured deadline.
5. Close remaining child channels when the deadline expires; send a protocol close message if supported.
6. Stop the business executor once tasks complete or are canceled per policy.
7. Call `shutdownGracefully` on boss and worker `EventLoopGroup` instances, and wait for completion on a lifecycle management thread.

`ChannelGroup` helps find and close remaining connections, but by itself does not know which requests are running or when business work has finished draining. To wait accurately, the application must track active request counts or per-channel task state. Set an overall deadline so an uncooperative client cannot keep the process alive indefinitely.

Closing resources in the right order is crucial. Stopping the business executor before channels stop accepting requests causes handlers to fail with rejections continuously. Stopping `EventLoopGroup` too early leaves completion callbacks with no event loop to send responses. All waiting operations must happen off the EventLoop.

## 12. Testing the Pipeline with `EmbeddedChannel`

`EmbeddedChannel` runs handlers and codecs in memory without opening TCP ports. It fits verifying framing, pipeline order, data conversion, responses, and error handling. The example below uses the same pipeline as the server:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class RequestPipelineTest {
    @Test
    void decodesRequestAndEncodesResponse() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                4 + 64 * 1024, 0, 4, 0, 4
            ),
            new StringDecoder(StandardCharsets.UTF_8),
            new LengthFieldPrepender(4),
            new StringEncoder(StandardCharsets.UTF_8),
            new NettyTcpServer.RequestHandler()
        );

        byte[] body = "xin chao".getBytes(StandardCharsets.UTF_8);
        ByteBuf request = Unpooled.buffer(4 + body.length);
        request.writeInt(body.length);
        request.writeBytes(body);

        try {
            channel.writeInbound(request);

            ByteBuf response = channel.readOutbound();
            assertNotNull(response);
            try {
                int responseLength = response.readInt();
                byte[] responseBody = new byte[responseLength];
                response.readBytes(responseBody);
                assertEquals(
                    "OK xin chao",
                    new String(responseBody, StandardCharsets.UTF_8)
                );
            } finally {
                response.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

`RequestHandler` in tests must be the same handler logic as production or injected via a shared factory. Avoid duplicating a simplified version into tests, which can pass while the real pipeline fails.

Place the test in the same package as `NettyTcpServer` to access the package-private `RequestHandler` in this example; in larger projects, extract the handler into its own class and inject it via a factory.

Expand tests by splitting headers and bodies across multiple `writeInbound` calls to verify fragmented frame handling. Send two consecutive frames in one write to verify the decoder separates multiple messages. Test negative lengths if your protocol uses signed lengths, oversized lengths, empty frames, invalid UTF-8, mid-frame disconnects, and handler exceptions. For `ByteBuf`, always verify who owns each buffer and who releases it.

`EmbeddedChannel` does not test port binding, TCP handshakes, kernel buffers, firewalls, real TLS certificates, or socket-level client disconnects. Add integration tests using port `0` on loopback:

~~~java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

NettyTcpServer server = new NettyTcpServer();
server.start(new InetSocketAddress("127.0.0.1", 0));

try (Socket socket = new Socket("127.0.0.1", server.port())) {
    DataOutputStream output =
        new DataOutputStream(socket.getOutputStream());
    DataInputStream input =
        new DataInputStream(socket.getInputStream());

    byte[] body = "hello".getBytes(StandardCharsets.UTF_8);
    output.writeInt(body.length);
    output.write(body);
    output.flush();

    int responseLength = input.readInt();
    byte[] response = input.readNBytes(responseLength);
    // Verify response equals OK hello.
} finally {
    server.close();
}
~~~

In real test suites, set socket read timeouts so tests cannot hang indefinitely; ensure the server closes inside `finally` or `try-with-resources`. Add tests for bind failure when the port is already occupied, server refusing connections after stop, and child channels closing within the shutdown deadline.

## 13. Observability and Production Operations

A TCP listener may bind successfully yet still fail to serve traffic if the pipeline is broken, the executor is full, or business dependencies are unresponsive. Readiness should therefore reflect the ability to accept requests, not merely JVM existence.

Metrics to track include:

- Bind status, bound address, and listening port.
- Active connections, new connections, close counts, and close reasons.
- Valid frames, oversized frames, malformed messages, and decode errors.
- Business processing latency, executor queue wait time, rejected task counts, and queue depth.
- Transitions to non-writable state, pending outbound bytes, and duration spent non-writable.
- TLS handshake successes/failures, timeouts, and certificate validation errors.
- EventLoop lag, CPU, heap, direct memory, and leaked buffers when leak detection is enabled in appropriate environments.

Logs should include connection ID, event type, error code, and timestamp; avoid logging full payloads when they may contain credentials or personal data. When diagnosing a slow request, separate EventLoop wait time, business executor wait time, dependency call duration, and network write time. A single total latency figure is insufficient to pinpoint bottlenecks.

In containers or orchestrators, configure dedicated TCP ports, network policies, and matching health checks. Readiness must flip when the server binds successfully and when draining starts. Liveness should not fail merely because a transient dependency slows down if restarting the whole process would make matters worse.

## 14. Common Integration Mistakes

| Symptom | Common Cause | Resolution |
|---|---|---|
| Server starts but clients cannot connect | Bound to wrong interface, port not published, or firewall blocking | Check local address, port mappings, routes, and network policies |
| Requests merged or split improperly | Assuming one read equals one message | Add a frame decoder with explicit limits |
| Client sending huge length spikes memory | Decoder lacks frame limit or app buffers unbounded data | Set max frame length and read timeouts |
| Multiple connections slow down on one heavy request | Handler blocks the EventLoop | Offload to a bounded executor and measure EventLoop lag |
| Memory grows when clients read slowly | Unthrottled outbound writes or unbounded application queues | Monitor `isWritable`, watermarks, and bound pending bytes |
| Responses arrive out of order | Multiple requests on one channel offloaded concurrently | Serialize per channel or use correlation IDs |
| App fails to exit after closing context | `EventLoopGroup` or executor not shut down | Identify clear owners and close all resources in lifecycle |
| Encoder failure or missing headers | Wrong pipeline order or wrong write context | Verify inbound/outbound flow with `EmbeddedChannel` |
| Direct memory leaks | `ByteBuf` not released or unbalanced retain | Audit buffer ownership; use leak detection when investigating |
| Shutdown drops in-flight requests | Closing child channels or executor too early | Drain with a deadline before closing connections and executors |

Exceptions such as `ClosedChannelException` can occur when a client disconnects concurrently with the server sending a response. Not every write failure is a system outage; classify errors by channel state and protocol. Conversely, never swallow all exceptions and keep a connection alive in an undefined state.

## 15. Production Readiness Checklist

- [ ] Port, bind address, backlog, worker count, and frame limits come from validated configuration.
- [ ] Protocol explicitly specifies framing, byte order, charset, message types, timeouts, and error codes.
- [ ] Decoder caps size and handlers validate data before invoking business logic.
- [ ] Per-connection handlers are never inadvertently shared; shared services are concurrency-safe.
- [ ] Blocking work is offloaded to a bounded executor with a rejection policy.
- [ ] No blocking `Future` waits, synchronous I/O, or long locks run on the EventLoop.
- [ ] Inbound, outbound, and business queues are bounded; backpressure has a clear resume path.
- [ ] TLS, peer authentication, and certificate management match the deployment environment.
- [ ] Readiness enables only after bind; shutdown stops accepting, drains with a deadline, and closes child channels.
- [ ] `EmbeddedChannel` tests framing and pipeline; integration tests verify sockets, bind, and shutdown.
- [ ] Metrics distinguish EventLoop, executor, dependency, and network time; logs do not leak sensitive payloads.

## 16. Hands-on Exercises

1. Add a message type field to the body and dispatch handlers by message type while keeping outer framing unchanged.
2. Replace `StringDecoder` with a custom decoder returning an immutable message object. Validate required fields and per-field limits.
3. Offload business calls to a `ThreadPoolExecutor` with a bounded queue. When full, return a busy code and measure rejection counts.
4. Implement a read gate supporting multiple pause reasons combining outbound watermarks with business executor overload state.
5. Enable TLS, add a handshake timeout, and write an integration test using test certificates.
6. Track child channels and in-flight requests; simulate shutdown during a slow request to verify bounded draining.
7. Write tests sending one frame split into multiple chunks and multiple frames in one write; verify responses and zero `ByteBuf` leaks.

## 17. Self-Check Questions

**Why can't every `channelRead` be treated as one message?**

Because TCP only provides a byte stream. Packet boundaries, read calls, and application messages do not necessarily align. Framing in the pipeline is required before invoking business handlers.

**Why does a server need two `EventLoopGroup` instances in `ServerBootstrap`?**

The boss group accepts new connections and registers child channels; the worker group handles I/O for child channels. Separating roles keeps accept handling isolated from ongoing I/O work.

**Why shouldn't synchronous JDBC queries run inside `channelRead0`?**

Handlers run on an EventLoop. A slow query can block processing for all channels assigned to that loop. Offload to a bounded executor and dispatch results back to the right channel.

**Does closing the server channel close every client channel?**

No. The server channel is the accepting listener; accepted child channels have their own lifecycles. Draining and closing them requires tracking child channels, such as with `ChannelGroup`.

**Does `WRITE_BUFFER_WATER_MARK` bound total application memory?**

No. It controls writability thresholds based on the channel's outbound buffer. Executor queues, in-flight data, and application-held buffers still need separate bounds.

**Can `EmbeddedChannel` replace real TCP testing?**

No. It tests codecs and handlers in memory. Binding, socket handshakes, real TLS, network policies, timeouts, and peer-disconnect behaviors require proper integration tests.

## 18. References

- [Netty 4.x User Guide](https://netty.io/wiki/user-guide-for-4.x.html) — bootstrap, channel, pipeline models, and client/server examples.
- [ServerBootstrap API](https://netty.io/4.1/api/io/netty/bootstrap/ServerBootstrap.html) — server channel, child handler, and bind configuration.
- [EventLoopGroup API](https://netty.io/4.1/api/io/netty/channel/EventLoopGroup.html) — managing event loop groups and shutdown.
- [ChannelPipeline API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html) — handler ordering and event flow directions.
- [LengthFieldBasedFrameDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html) — splitting frames based on a length field.
- [SslHandler API](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html) — integrating TLS into the pipeline.
- [EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — testing channels and pipelines in memory.

When upgrading Netty, verify APIs against your exact dependency version and re-run both unit and integration tests on the deployed transport. Compiling cleanly does not prove socket settings, TLS, backpressure, or shutdown behave properly under production load.

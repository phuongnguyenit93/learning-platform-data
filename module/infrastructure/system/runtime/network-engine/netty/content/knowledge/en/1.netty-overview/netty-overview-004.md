# How Netty's Network Infrastructure Differs from a Servlet Container

## 1. The Problem: Both Are Network Servers, Yet at Different Abstraction Layers

When building a Java application to serve HTTP requests, we often start with Servlets, Spring MVC, and a **Servlet container** such as Tomcat or Jetty. The container accepts connections, processes HTTP, creates request/response objects, manages the Servlet lifecycle, and dispatches requests to application code. The developer primarily cares about **an HTTP request carrying business meaning**.

**Netty** is an asynchronous, event-driven network programming framework. Netty provides building blocks such as **EventLoop, Channel, ChannelPipeline, handlers, codecs, and ByteBuf** so an application directly handles connections, byte streams, and I/O events. On top of that foundation, you can implement TCP, UDP, HTTP, WebSocket, or a custom binary protocol.

This is the most important distinction:

- A **Servlet container** provides an application runtime following the **Servlet model**, primarily serving HTTP: the application receives requests, produces responses, and uses built-in container mechanisms.
- **Netty** provides **I/O and protocol-processing infrastructure**: the application itself defines which input bytes become which messages, which handlers they pass through, and how responses are sent out.

The two technologies are not equivalent implementations of the same API. Netty can serve as the foundation for HTTP servers or higher-level frameworks, yet **plain Netty is not automatically a Servlet container** and does not out of the box provide the full Servlet API, routing, sessions, security filters, or application-level HTTP utilities.

Within module **RUNTIME_NETWORK_ENGINE_NETTY**, the goal is to understand how to build asynchronous network clients/servers, operate EventLoop and Channel, organize pipelines, use codecs for TCP/UDP, manage ByteBuf, reference counting, backpressure, TLS, and test with EmbeddedChannel. Comparing against a Servlet container helps clarify when direct network-layer control is needed and when an existing HTTP framework should be used.

### Learning Objectives

After this lesson, you should be able to explain:

1. The **API-layer** difference between Servlets and Netty, including the responsibilities the application must assume itself.
2. The difference between **handling HTTP requests** and **handling events on a connection**, without confusing a Servlet container with a one-thread-per-connection model.
3. The role of **EventLoop, Channel, pipeline, codec, and ByteBuf** in a Netty server.
4. Criteria for choosing technology for REST APIs, binary TCP protocols, gateways, long-lived connections, and UDP.

## 2. Where the Two Technologies Sit in the Architecture

~~~text
Servlet-Based Application                        Netty-Based Application
---------------------------------             ---------------------------------
Business controller / Servlet                  Business handler
Filter / Servlet API / HTTP request            Codec / ChannelPipeline
HTTP connector and Servlet container           Channel / EventLoop / Bootstrap
TCP socket / underlying I/O mechanism          TCP, UDP, NIO or native transport
---------------------------------             ---------------------------------
Operating system / network                     Operating system / network
~~~

With Servlets, the container has already parsed HTTP data into an **HttpServletRequest** object and provided **HttpServletResponse** for writing output. For instance, a Servlet handling URL **/hello** does not have to manually split TCP bytes into an HTTP request:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/hello")
public class HelloServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().write("Hello from Servlet");
    }
}
~~~

With Netty, the entry point is usually a **Channel** event: a new connection, incoming data, completed data write, connection close, or an error. If you want to handle HTTP, you explicitly assemble HTTP codecs and appropriate handlers. If you want to handle a binary TCP protocol, you assemble that protocol's frame splitter and decoder. With UDP, you handle datagrams rather than an established TCP stream.

**Do not equate HTTP with Servlet**: HTTP can run on Netty, on a Servlet container, or on other technologies. Servlet is an API model and application environment; Netty is an I/O and protocol-processing toolkit.

## 3. Comparison by Technical Responsibility

| Aspect | Servlet Container | Netty |
| --- | --- | --- |
| Working layer | Request/response model and Servlet lifecycle | Connections, I/O events, buffers, and messages |
| Typical input | Container-parsed HTTP request | ByteBuf, decoded messages, or datagrams |
| Protocols | Primarily provides HTTP service for the Servlet API | TCP, UDP, and protocols built on them; HTTP when codecs/handlers are added |
| Programming model | Servlets/filters, either synchronous or asynchronous | Handlers receiving events via ChannelPipeline |
| I/O scheduling | Container manages connectors and thread pools; supports non-blocking I/O depending on config/API | EventLoop handles I/O and tasks for multiple Channels |
| Framing and decoding | HTTP parsing is typically performed by the container | Application configures framing, codecs, and message limits |
| Data memory | Commonly works with streams, request bodies, and HTTP objects | ByteBuf, with optional direct memory and reference counting |
| Writing and throttling | Container supports write/async mechanisms via API | ChannelFuture, writability state, watermarks, read/write control |
| Application-level utilities | Servlet lifecycle, sessions, filters, listeners; frameworks add routing and security | Must build or integrate routing, authentication, sessions, and application policies yourself |
| Best suited for | Web applications, REST APIs, HTTP CRUD, Servlet ecosystem | Custom protocol servers, gateways, proxies, long-lived connections, custom TCP/UDP |

A misleading conclusion is that "a Servlet container always creates one thread per connection, whereas Netty does not." That is **incorrect**. Modern containers can use NIO, selectors, thread pools, and support **Servlet async/non-blocking I/O**. In a typical synchronous Servlet application, **a worker thread may be occupied for the duration of handling a request**, but there is not necessarily a dedicated permanent thread per TCP connection. What should be evaluated are the **APIs, I/O control, processing structure, and protocol implementation cost**, not just thread counts.

## 4. Processing Flow Inside Netty

The foundational components relate as follows:

~~~mermaid
flowchart TD
    Client["Client sends bytes / datagrams"] --> Socket["Socket / Channel"]
    Socket --> Loop["EventLoop: receives and dispatches I/O events"]
    Loop --> Pipe["ChannelPipeline"]
    Pipe --> Decode["Framing / Decoder"]
    Decode --> Handler["Business logic handler"]
    Handler --> Encode["Encoder / Outbound handler"]
    Encode --> Socket
~~~

### 4.1. Bootstrap and Channel

**ServerBootstrap** configures a TCP server: EventLoop groups, listening Channel type, socket options, and how to initialize pipelines for new connections. **Bootstrap** is typically used for clients or other Channels, such as UDP. **Channel** represents an I/O entity: a TCP socket, listening socket, or datagram channel. Operations such as bind, connect, write, and close typically return a **ChannelFuture** indicating the asynchronous outcome.

In a TCP server using the two-group model:

- The **Boss group** accepts new connections.
- The **Worker group** handles I/O events for accepted connections.

This is a common arrangement, not a rule that every Netty application must have two separate groups.

### 4.2. EventLoop: Many Channels Share One Event-Processing Thread

Each Channel is registered with an **EventLoop**; while the Channel remains registered, normal pipeline I/O callbacks execute on that EventLoop's schedule. One EventLoop can serve **multiple Channels**. Hence, a large number of connections waiting for data does not require a corresponding number of threads.

Typical event flow:

1. EventLoop receives a signal that a Channel has readable data.
2. Netty passes the data into the pipeline and invokes inbound handlers.
3. Handlers decode the message, execute fast logic, and schedule writing the response.
4. EventLoop moves on to serve other Channels and tasks.

**Do not run long-blocking tasks on the EventLoop.** For example, a synchronous JDBC call, reading a large file, a synchronous HTTP call, waiting on a lock, or lengthy CPU computation will delay other Channels on the same EventLoop. Appropriate work can be offloaded to a bounded executor/worker pool or handled via asynchronous APIs, with results dispatched back to the Channel's processing thread. Offloading requires managing ordering, timeouts, pending task limits, and buffer lifecycles.

### 4.3. ChannelPipeline and Two Propagation Directions

**ChannelPipeline** is the sequence of handlers attached to a Channel. Inbound handlers generally process data read from the socket through decoders to application logic; outbound handlers handle write operations heading toward the socket. Handler position and type determine whether it receives an event.

~~~text
Inbound (read):   socket -> frame decoder -> message decoder -> business handler
Outbound (write): business handler -> message encoder -> frame encoder -> socket
~~~

An inbound handler can forward events to the next handler using the corresponding methods on **ChannelHandlerContext**. When writing via **ctx.writeAndFlush(...)**, outbound handlers are searched from the current context's position toward the head of the pipeline. When writing via **channel.writeAndFlush(...)**, the outbound search starts from the tail of the pipeline. Therefore **the placement order of outbound encoders matters**; do not assume a handler list is always traversed left-to-right in both directions.

### 4.4. ByteBuf and Data Ownership

Netty uses **ByteBuf** for binary data, with separate **readerIndex** and **writerIndex** for efficient reads/writes. Buffers may use heap or direct memory; depending on allocation, many ByteBufs use **reference counting**:

- A buffer with a positive reference count is still owned and valid to use.
- **retain()** increments the reference count when transferring ownership elsewhere.
- **release()** decrements the reference count; once it hits 0, the buffer's memory must no longer be accessed.
- Some handlers, such as **SimpleChannelInboundHandler**, auto-release inbound messages after the callback by default.

Avoid two opposite bugs: **forgetting to release** causing direct memory leaks, and **releasing too early** causing buffer-access errors. When passing a ByteBuf from inbound to outbound where the inbound handler auto-releases, retain an extra reference before writing. Ownership cannot be inferred merely from having a Java variable pointing to the buffer.

## 5. Example: Netty TCP Echo Server with Length Framing

The example below illustrates what an application must configure itself when working at the Netty layer. The test protocol is TCP where each frame consists of:

~~~text
+---------------------------+------------------------------+
| 4-byte length (big-endian)| N bytes of UTF-8 data        |
+---------------------------+------------------------------+
~~~

TCP is a **byte stream** that does not preserve send boundaries. A single read may return half a frame or multiple frames concatenated. **LengthFieldBasedFrameDecoder** waits for sufficient data and extracts frames by length, avoiding issues commonly called "TCP packet sticking/splitting." **LengthFieldPrepender** prepends the length field when sending responses.

To run the example, add the appropriate Netty dependencies to a Java project; in small practice exercises you can use **io.netty:netty-all** from a single project-managed Netty 4.1.x version. The example below uses Java and the Netty 4.1.x API:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

public final class FramedEchoServer {
    // Limit total frame size, including the 4-byte length field.
    static final int MAX_FRAME_BYTES = 1024 * 1024;

    public static final class EchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
            // SimpleChannelInboundHandler auto-releases msg after the callback.
            // retain() keeps an extra reference for the outbound pipeline to own.
            ctx.writeAndFlush(msg.retain());
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap();
            bootstrap.group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            // Read 4-byte length; strip the 4-byte header from payload.
                            .addLast("frameDecoder",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_FRAME_BYTES, 0, 4, 0, 4))
                            // Write 4-byte length before response payload.
                            .addLast("frameEncoder",
                                new LengthFieldPrepender(4))
                            .addLast("echo", new EchoHandler());
                    }
                });

            ChannelFuture bound = bootstrap.bind(9000).sync();
            System.out.println("TCP echo server listening on port 9000");
            bound.channel().closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

Key details to read accurately in the example:

1. **NioServerSocketChannel** selects the Java NIO-based TCP server transport; native transports like epoll/kqueue are alternatives on supported environments.
2. **ChannelInitializer** creates a separate pipeline for each new connection. A fresh **EchoHandler** is created per Channel, avoiding accidental shared state across connections.
3. **LengthFieldBasedFrameDecoder** handles framing; a real application also needs to validate data and handle malformed, oversized, or nonsensical length headers.
4. **LengthFieldPrepender** is an outbound handler; it is placed ahead of **EchoHandler** so **ctx.writeAndFlush(...)** passes through this encoder.
5. **msg.retain()** is required when echoing this same buffer because **SimpleChannelInboundHandler** auto-releases inbound ByteBufs by default. Do not add retain mechanically everywhere.
6. **bind(...).sync()** and **closeFuture().sync()** block the **main thread** to start/await the server; they are not blocking calls inside an EventLoop callback.

This is a **demo echo server illustrating protocol framing**, not an HTTP server and not a production server. Do not expose port 9000 publicly without adding resource limits, authentication, or access controls appropriate to the deployment context.

### Why Does a Servlet Application Not Need to Write an HTTP Frame Splitter?

When handling a request in **doGet**, the Servlet container has already accepted the socket, parsed the HTTP start-line/headers/body, and created request/response objects. Netty also provides codecs like **HttpServerCodec** and **HttpObjectAggregator** to assist with similar steps at the HTTP protocol layer, yet an application using plain Netty must still organize handlers itself for routing, error handling, body limits, keep-alive connections, authentication, and required HTTP rules. **HttpObjectAggregator** has a configurable size limit; you should not aggregate unbounded bodies in memory.

## 6. Testing Protocols Without Opening Real Sockets

Netty provides **EmbeddedChannel** to run pipelines in memory. This differs from Servlet-level HTTP testing: you can feed ByteBufs directly into the pipeline, observe outbound ByteBufs, and verify framing as well as release behavior.

The JUnit 5 example below tests the **EchoHandler** from the server above:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class FramedEchoServerTest {
    @Test
    void echoPreservesPayloadAndAddsLengthPrefix() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                FramedEchoServer.MAX_FRAME_BYTES, 0, 4, 0, 4),
            new LengthFieldPrepender(4),
            new FramedEchoServer.EchoHandler()
        );

        ByteBuf request = Unpooled.buffer()
            .writeInt(4)
            .writeBytes("PING".getBytes(StandardCharsets.UTF_8));
        ByteBuf response = null;

        try {
            channel.writeInbound(request); // Handler consumes inbound frame.
            response = channel.readOutbound();
            assertNotNull(response);
            assertEquals(4, response.readInt());
            assertEquals("PING", response.toString(StandardCharsets.UTF_8));
        } finally {
            if (response != null) {
                response.release(); // Test owns the buffer retrieved from readOutbound.
            }
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Real-world testing should also include **frames split across multiple writes**, **two frames in a single read**, **oversized lengths**, **mid-stream disconnects**, and **malformed messages**. EmbeddedChannel is well suited for testing handlers/codecs; real-socket integration tests are still needed to verify transport, timeouts, TLS, and behavior under load.

## 7. Netty Capabilities You Must Design Yourself at the Network Layer

### 7.1. Backpressure and Memory Limits

Asynchronous writes **do not mean data has reached the receiving machine**. Calling **writeAndFlush** queues and pushes data through the pipeline/transport; the **ChannelFuture** of the write reflects the write outcome under Netty semantics, not confirmation that the remote application has processed it.

If a client reads slowly, buffers awaiting transmission can grow. A Netty application needs to consider:

- Observing **channel.isWritable()** and **channelWritabilityChanged**.
- Setting an appropriate **WriteBufferWaterMark** to detect write queue pressure.
- Bounding frame sizes, concurrent requests, and data held in memory.
- When applying **AUTO_READ = false** to pause reading, ensuring a mechanism exists to resume reading and avoid permanent stalls.
- Defining explicit overload policies: bounded waiting, rejection, producer throttling, or closing connections if necessary.

Backpressure must span **end-to-end** from message generation down to socket writes; merely checking writability while continuing to generate unbounded data will not eliminate out-of-memory risks.

### 7.2. TLS

Netty uses **SslHandler** (typically created from an **SslContext**) to encrypt/decrypt TLS in the pipeline. On a TCP server, the TLS handler is normally placed before application codecs and content-reading handlers so ciphertext bytes are decrypted prior to protocol processing. When writing a client, configure certificate validation, hostname verification, and appropriate TLS policies; avoid disabling certificate checks as a shortcut around connection errors.

Servlet containers can also configure HTTPS at the connector or sit behind a TLS-terminating reverse proxy. The difference is that Netty gives the application direct control over the TLS handler's position in the pipeline, whereas containers typically encapsulate those details in server configuration.

### 7.3. TCP, UDP, and HTTP Are Not the Same

**TCP** provides ordered bytes and delivery guarantees via TCP mechanisms, yet **has no message boundaries**; framing must be designed. **UDP** transmits discrete datagrams that can be lost, duplicated, or reordered; Netty commonly uses **NioDatagramChannel** with handlers receiving **DatagramPacket**. UDP applications determine themselves how to handle packet loss and request/response correlation if the protocol needs it. **HTTP** already defines request/response semantics, headers, status codes, and many other rules: using Netty to implement HTTP does not make those requirements disappear.

### 7.4. Observability and Operations

At the Netty level, you should monitor open Channels, connection creation/closing rates, read/write throughput, handler latency, pending tasks, writability state, decoder errors, timeouts, TLS handshakes, and signs of ByteBuf leaks. For Servlets, many HTTP metrics (request count, status codes, latency, thread pools) are often already provided by the container/framework and integrated observability libraries. Using Netty directly typically requires proactively designing these metrics and operational hooks.

## 8. When to Choose Netty, When to Choose a Servlet Container?

| Scenario | Reasonable Starting Choice | Reason |
| --- | --- | --- |
| Admin REST APIs, CRUD, standard HTTP web apps | Servlet container with HTTP framework | Built-in request/response, routing, middleware, error handling, and ecosystem integrations |
| TCP server using a custom binary protocol with custom frames and codecs | Netty | Direct control over Channel, framing, handlers, and memory |
| Gateways/proxies with very many long-lived connections and I/O throttling needs | Consider Netty and Netty-based frameworks | Pipeline and event model suit high connection counts, though real load must be measured |
| UDP servers or datagram-ingesting systems | Netty or suitable networking library | Servlet HTTP API is not a natural fit for UDP |
| HTTP APIs with streaming, WebSockets, high connection counts | Evaluate both modern containers and Netty-based stacks | Both ecosystems support async processing; choice depends on framework and specific requirements |
| Applications with complex synchronous JDBC business logic | Servlet or appropriate thread-orchestration layer; if using Netty, must offload | Avoid holding EventLoops during blocking operations |

**There is no rule that "Netty is always faster than a Servlet container."** Outcomes depend on protocol, message size and distribution, idle connection count, business processing time, slow clients, GC, socket tuning, memory limits, and host hardware. A meaningful benchmark must keep workloads identical, measure throughput alongside p95/p99 latency, CPU, memory, and errors under increasing load. Comparing a minimal TCP echo server against a full HTTP server with authentication, parsing, and logging is an apples-to-oranges comparison.

In practice, layers can be **combined**: business applications use an HTTP framework; a gateway component uses Netty; or a web/reactive framework uses Netty as its underlying transport. Choosing a transport does not have to dictate the entire business architecture.

## 9. Common Misconceptions

**"Netty is a drop-in Servlet container replacement for Tomcat."** False. Netty provides its own networking API and infrastructure; getting Servlet behavior requires a Servlet API implementation layer, which is not present out of the box.

**"Servlets always block; Netty is always non-blocking everywhere."** False. Servlets support async processing and non-blocking I/O; in Netty, user code can still make blocking calls that stall the EventLoop.

**"Each channelRead call receives exactly one TCP message."** False. TCP is a byte stream; framing and size limits are needed before decoding.

**"With Java GC, you don't need to worry about releasing ByteBufs."** False. ByteBuf uses reference counting, which is especially critical for direct memory; buffer ownership rules must be followed.

**"writeAndFlush succeeding means the peer has finished processing the request."** False. Applications need protocol-level acknowledgments to confirm receiver-side processing.

**"Many connections means Netty is always more efficient."** Not necessarily. The choice must depend on workload, operational requirements, team expertise, and comparable benchmarks.

## 10. Reasoning Exercises and Self-Check

**Scenario A — Account Management REST Service.** The system receives JSON over HTTPS, uses sessions/authorization, queries a database, and exports HTTP metrics. List the features a container/framework already provides, then list components that would need to be added if using plain Netty. Expected items: HTTP codec, routing, validation, error handling, authentication/authorization, TLS, payload limits, and observability.

**Scenario B — Telemetry TCP Server.** 50,000 devices maintain connections and send variable-length binary messages. Design a length-prefixed frame; describe how the EventLoop receives data, how the decoder handles an incomplete frame, how the business handler processes the message, and how to avoid blocking the EventLoop. Re-evaluate actual load via benchmarks rather than extrapolating solely from connection count.

**Scenario C — Slow Client.** The server produces data faster than the client reads. Explain how Channel writability/watermarks, pausing reads, bounding queues, and overload policies coordinate to keep memory stable.

**Short questions:**

1. Why do Servlet controllers typically not need to write a TCP frame decoder?
2. In Netty, how can one EventLoop handle multiple Channels, and what happens if a handler invokes a 3-second blocking task?
3. Distinguish **ByteBuf.release()** from JVM garbage collection.
4. Why does the EchoHandler example need **retain()** before **writeAndFlush(...)**?
5. How does Netty's handling of UDP differ from TCP in terms of received data units?

**Self-evaluation criteria:** an adequate answer must distinguish **protocol vs. application responsibilities**, accurately describe the **event-driven I/O model**, and identify the three key risk areas when using Netty directly: **blocking the EventLoop**, **incorrect ByteBuf ownership**, and **missing backpressure/framing**.

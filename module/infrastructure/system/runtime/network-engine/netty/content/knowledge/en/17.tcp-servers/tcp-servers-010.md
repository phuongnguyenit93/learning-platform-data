# Separating Business Logic from Socket Management

> **Chapter: TCP server**  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — build asynchronous network clients/servers with Netty, understand `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports; manage `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoid blocking the event loop.  
> **Objective:** After this lesson, you can design a TCP server where **Netty handles connections, byte streams, codecs, and I/O**, while the **business service handles business rules**. Both sides communicate via immutable Java objects and clear contracts; business logic can be tested without opening a socket.

## 1. Why Separate These Two Responsibilities?

An initial TCP server example often puts everything into `channelRead0`:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf input) {

    // Poor organization: parsing, database, business logic, and response
    // all sit inside one Netty-dependent handler.
    int length = input.readInt();
    String operation = readOperation(input, length);

    User user = jdbcRepository.findUser(operation); // Blocking I/O!
    boolean allowed = user != null && user.isEnabled();

    ByteBuf reply = ctx.alloc().buffer();
    reply.writeBoolean(allowed);
    ctx.writeAndFlush(reply);
}
~~~

This is an **anti-pattern example**, not a complete program: `readOperation`, `User`, and `jdbcRepository` merely illustrate parts mixed together. It has several problems:

- Business rules are tightly coupled to `ByteBuf` and `ChannelHandlerContext`.
- Every business unit test must spin up a pipeline/Channel or mock Netty.
- Replacing TCP with HTTP, gRPC, or a job queue forces duplicating logic.
- Blocking JDBC/HTTP on the EventLoop can stall multiple connections.
- Parser, domain errors, transport errors, and buffer cleanup tangle in the same function.
- Hard to enforce size caps, correlation IDs, timeouts, and security at the right layers.
- Stateful handlers can easily be mis-reused across multiple Channels.

**Principle:** Only the transport adapter knows about sockets/Channels/ByteBufs. The business service processes data the application understands, without needing to know whether data came from TCP or a test.

### 1.1. The Goal Is Not Creating Many Classes

Separating responsibilities helps when boundaries reflect things that can change **independently**. A small server may still only need:

- `BusinessService`: pure Java business rules;
- `WireProtocol`: converts protocol text into requests/responses;
- `NettyHandler`: receives decoded requests, invokes the service, sends responses;
- `ServerBootstrap`: binds the socket, builds the pipeline, and handles shutdown.

You do not need to bring Spring, databases, or microservices into a Netty lesson to prove layering.

## 2. Dependency Model Pointing the Right Way

~~~mermaid
flowchart LR
    C["TCP client"] --> T["Netty transport / pipeline"]
    T --> P["Protocol adapter"]
    P --> A["Application handler"]
    A --> S["BusinessService interface"]
    S --> D["Business logic / domain"]
    D --> S
    S --> A
    A --> P
    P --> T
    T --> C
~~~

The diagram depicts **execution flow**. In terms of **source code dependencies**, the domain and service contract do not import Netty:

~~~text
transport.netty  ----> application.contract
       │                       ▲
       ├----> protocol --------┤
       │                       │
       └----> application.impl ┘

application.contract:
    BusinessRequest, BusinessReply, BusinessService

application.impl:
    DefaultBusinessService

protocol:
    WireProtocol.parse / WireProtocol.format

transport.netty:
    ServerBootstrap, ChannelInitializer, codecs, handler
~~~

You can organize packages like this; separate build modules are not strictly required.

| Layer | Allowed to know | Should not know |
|---|---|---|
| TCP transport | Socket, Channel, EventLoop, Future, TLS, writability | How business rules are computed |
| Framing/codec | Header length, charset, message boundaries, `ByteBuf` ownership | Repositories or business policies |
| Protocol adapter | Wire layout: `id|command|payload`, malformed errors | EventLoop, socket lifecycle |
| Application handler | Calling service, bounding in-flight, sending responses, mapping errors | Business computation details |
| Business service | DTOs, business rules, business dependencies | Netty `ChannelHandlerContext`, `ByteBuf`, IP/port, flush |

**Key direction:** The domain can run and be tested inside the JVM without creating a single `EventLoopGroup`.

## 3. Define the Application Contract First

We use a sample protocol to connect the layers cleanly.

### 3.1. Wire Format

Each TCP frame is encoded as:

~~~text
[4-byte unsigned payload length, big-endian][UTF-8 payload]
~~~

The request payload is a string:

~~~text
requestId|COMMAND|body
~~~

Examples:

~~~text
17|UPPER|Xin chào Netty
18|COUNT|A🙂B
19|ECHO|xin|chao
~~~

Where:

- `requestId` is an ASCII decimal positive integer for correlation;
- `COMMAND` is an uppercase ASCII token with bounded length;
- `body` is the remainder of the payload, **which may contain `|` characters**;
- Responses use `requestId|STATUS|body`;
- `STATUS` is `OK`, `BAD_COMMAND`, `OVERLOADED`, or `FAILED` in the example;
- UTF-8 payload is at most 8192 bytes; the server checks before decoding into a String.

**Note:** The sample protocol has no authentication and does not treat `requestId` as proof of identity. In production, authorization must rely on an authenticated session/identity, never trusting a client-supplied `requestId`.

### 3.2. Immutable Java DTOs Without Netty

Java 11 does not have official records; we use immutable classes so examples run on Java 11:

~~~java
// BusinessRequest.java
public final class BusinessRequest {
    private final long id;
    private final String command;
    private final String body;

    public BusinessRequest(long id, String command, String body) {
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }
        this.id = id;
        this.command = java.util.Objects.requireNonNull(command);
        this.body = java.util.Objects.requireNonNull(body);
    }

    public long id() {
        return id;
    }

    public String command() {
        return command;
    }

    public String body() {
        return body;
    }
}
~~~

~~~java
// BusinessReply.java
public final class BusinessReply {
    private final long id;
    private final String status;
    private final String body;

    private BusinessReply(long id, String status, String body) {
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }
        if (!status.matches("[A-Z_]{1,24}")) {
            throw new IllegalArgumentException("invalid status");
        }
        this.id = id;
        this.status = status;
        this.body = java.util.Objects.requireNonNull(body);
    }

    public static BusinessReply of(
            long id, String status, String body) {
        return new BusinessReply(id, status, body);
    }

    public long id() {
        return id;
    }

    public String status() {
        return status;
    }

    public String body() {
        return body;
    }
}
~~~

DTOs hold only primitives and immutable Strings; they require no `retain()/release()`, hold no `Channel`, and have no I/O thread dependencies. Constructors and validation can be tested with plain JUnit.

### 3.3. Transport-Independent BusinessService

~~~java
// BusinessService.java
import java.util.concurrent.CompletionStage;

public interface BusinessService {
    CompletionStage<BusinessReply> handle(BusinessRequest request);
}
~~~

Returning `CompletionStage` instead of `ChannelFuture` is intentional:

- The service does not import Netty;
- The adapter does not need to know how the service computes internally;
- The service can return immediately, via an async database, or via an executor;
- The caller (Netty adapter) decides where and how to send the response;
- A fake service can be plugged into `EmbeddedChannel` tests.

This does not force every service to be asynchronous. For short business logic, a service can return `CompletableFuture.completedFuture(...)`.

## 4. Pure Java Business Logic

A minimal service implements three commands:

- `ECHO`: returns the body unchanged;
- `UPPER`: uppercases using `Locale.ROOT`;
- `COUNT`: counts Unicode code points of the body (not bytes);
- Other commands: returns `BAD_COMMAND`.

~~~java
// DefaultBusinessService.java
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

public final class DefaultBusinessService implements BusinessService {
    @Override
    public CompletionStage<BusinessReply> handle(
            BusinessRequest request) {

        final BusinessReply reply;

        switch (request.command()) {
            case "ECHO":
                reply = BusinessReply.of(
                    request.id(), "OK", request.body());
                break;

            case "UPPER":
                reply = BusinessReply.of(
                    request.id(), "OK",
                    request.body().toUpperCase(Locale.ROOT));
                break;

            case "COUNT":
                int count = request.body().codePointCount(
                    0, request.body().length());
                reply = BusinessReply.of(
                    request.id(), "OK", Integer.toString(count));
                break;

            default:
                reply = BusinessReply.of(
                    request.id(), "BAD_COMMAND", "unknown-command");
                break;
        }

        return CompletableFuture.completedFuture(reply);
    }
}
~~~

This service does not import `io.netty.*`, and does not know whether the request came from TCP or HTTP. The same service can be called from unit tests, a command-line app, or another adapter.

### 4.1. Why Not Call ctx.writeAndFlush Inside the Service?

If the service calls `ctx.writeAndFlush`:

- The service must accept `ChannelHandlerContext`;
- Unit tests must spin up Netty;
- Timeouts/channel disconnects get scattered across multiple places;
- Changing wire format or transport forces modifying business code.

The service should only return `BusinessReply` or signal business errors via the contract. **The adapter itself** is responsible for encoding/sending the response.

### 4.2. Business Errors and Protocol Errors Are Not the Same

| Error type | Example | Detection layer | Reaction |
|---|---|---|---|
| Malformed wire | Missing two `|` delimiters or invalid id | Protocol decoder | Close connection or report bad-request per protocol |
| Valid request, unsupported command | `NO_SUCH_COMMAND` | BusinessService | Reply `BAD_COMMAND` |
| Business dependency failure | Database timeout | BusinessService/adapter | Reply safe `FAILED` or close connection |
| Oversized frame | Header length > max | Framing codec | Reject before business logic |
| Outbound write failure | Peer closed socket | Netty transport | Close/cleanup per Channel lifecycle |

Do not bring `IOException` or `ChannelFuture` into the business domain merely to report "could not send bytes."

## 5. Protocol Adapter: Parse and Format Without Touching Sockets

`WireProtocol` converts a **framed wire String** into a DTO and vice versa. It knows nothing about Netty, sockets, or in-flight counters.

~~~java
// WireProtocol.java
public final class WireProtocol {
    private WireProtocol() {}

    public static BusinessRequest parseRequest(String wire) {
        if (wire == null) {
            throw new IllegalArgumentException("null request");
        }

        int first = wire.indexOf('|');
        int second = first < 0 ? -1 : wire.indexOf('|', first + 1);

        if (first < 1 || first > 19
                || second <= first + 1) {
            throw new IllegalArgumentException("bad request shape");
        }

        String idText = wire.substring(0, first);

        // Accept only ASCII digits and reject +/- signs.
        for (int i = 0; i < idText.length(); i++) {
            char c = idText.charAt(i);
            if (c < '0' || c > '9') {
                throw new IllegalArgumentException("bad id");
            }
        }

        final long id;
        try {
            id = Long.parseLong(idText);
        } catch (NumberFormatException bad) {
            throw new IllegalArgumentException("id overflow", bad);
        }
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }

        String command = wire.substring(first + 1, second);
        if (!command.matches("[A-Z_]{1,16}")) {
            throw new IllegalArgumentException("bad command token");
        }

        // | inside body is valid: only the first two are separators.
        String body = wire.substring(second + 1);
        return new BusinessRequest(id, command, body);
    }

    public static String formatReply(BusinessReply reply) {
        java.util.Objects.requireNonNull(reply);
        return reply.id() + "|" + reply.status() + "|" + reply.body();
    }
}
~~~

### 5.1. Why Parse Only Two Delimiters?

Suppose the request is:

~~~text
12|ECHO|hello|netty
~~~

Using `String.split("\\|")` without a limit would split the body into two fields. The parser above locates the first two delimiters; the body remains intact as `"hello|netty"`. This protocol requires no escaping of `|` inside the body.

### 5.2. Parser Performs No I/O

`WireProtocol` does not:

- Read sockets or call `readBytes`;
- Allocate/release `ByteBuf`s;
- Call databases or business services;
- Call `ctx.fireChannelRead`;
- Wait on threads, EventLoops, or Futures.

It is a pure conversion function that can be unit-tested directly, including malformed inputs and boundary lengths.

### 5.3. Strict UTF-8 and Unicode Normalization Are Separate Decisions

`StringDecoder(StandardCharsets.UTF_8)` is convenient, though its handling of malformed input depends on the codec policy. If the protocol requires rejecting invalid UTF-8 bytes, use a `CharsetDecoder` configured with `CodingErrorAction.REPORT` or an equivalent decoder before parsing.

Do not automatically trim/lowercase/normalize the body inside the transport adapter unless specified by the protocol/application: normalized strings can break signatures, identifiers, or user data.

## 6. Netty Adapters: Converting ByteBuf and String to DTOs

We split the protocol part from business logic into two handlers:

- `RequestDecoder`: receives `String` from `StringDecoder`, calls `WireProtocol.parseRequest`, and emits `BusinessRequest`;
- `ReplyEncoder`: receives `BusinessReply`, calls `WireProtocol.formatReply`, bounds UTF-8 bytes, and emits `String`.

~~~java
// RequestDecoder.java
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.util.List;

public final class RequestDecoder
        extends MessageToMessageDecoder<String> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            String wire,
            List<Object> out) {
        try {
            out.add(WireProtocol.parseRequest(wire));
        } catch (IllegalArgumentException malformed) {
            throw new CorruptedFrameException(
                "Invalid request syntax", malformed
            );
        }
    }
}
~~~

~~~java
// ReplyEncoder.java
import io.netty.buffer.ByteBufUtil;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToMessageEncoder;
import io.netty.handler.codec.TooLongFrameException;

import java.util.List;

public final class ReplyEncoder
        extends MessageToMessageEncoder<BusinessReply> {

    private final int maxPayloadBytes;

    public ReplyEncoder(int maxPayloadBytes) {
        if (maxPayloadBytes <= 0) {
            throw new IllegalArgumentException("invalid max size");
        }
        this.maxPayloadBytes = maxPayloadBytes;
    }

    @Override
    protected void encode(
            ChannelHandlerContext ctx,
            BusinessReply reply,
            List<Object> out) {

        String wire = WireProtocol.formatReply(reply);

        // Length-prefix counts UTF-8 bytes, not String.length().
        if (ByteBufUtil.utf8Bytes(wire) > maxPayloadBytes) {
            throw new TooLongFrameException(
                "Outbound reply exceeds max payload");
        }

        out.add(wire); // StringEncoder then turns String into ByteBuf.
    }
}
~~~

### 6.1. Why Still Use StringEncoder/StringDecoder?

This is division of responsibility:

| Component | Input | Output |
|---|---|---|
| `LengthFieldBasedFrameDecoder` | TCP ByteBuf stream | One valid payload `ByteBuf` |
| `StringDecoder(UTF_8)` | Payload ByteBuf | String |
| `RequestDecoder` | String | BusinessRequest |
| `BusinessService` | BusinessRequest | CompletionStage BusinessReply |
| `ReplyEncoder` | BusinessReply | Wire String |
| `StringEncoder(UTF_8)` | Wire String | ByteBuf |
| `LengthFieldPrepender(4)` | ByteBuf | Length-prefixed outbound bytes |

Every layer has an explicit contract. Switching from text to protobuf swaps out codecs/protocol adapters without modifying the business service, provided DTOs and the business contract stay unchanged.

### 6.2. Avoid Accidental Double Auto-Release

`MessageToMessageDecoder` and `MessageToMessageEncoder` manage reference-counted inputs of the types they handle. Here the input to `RequestDecoder` is `String`, and to `ReplyEncoder` is `BusinessReply`, neither of which is reference-counted. Inbound ByteBufs are handled by `StringDecoder` per codec contract; outbound ByteBufs belong to the pipeline after `write`.

If writing a decoder that forwards the `ByteBuf` input itself, check auto-release/`retain()`. Never put a `ByteBuf` into a business DTO and forget to release it if an async task is canceled.

## 7. Thin Application Handler: Coordinate Only, No Business Computation

`ApplicationHandler` only receives `BusinessRequest`, calls `BusinessService`, and sends `BusinessReply`. It holds **per-connection state**: the count of currently processing requests (`inFlight`). Never share the same handler instance across multiple child Channels.

### 7.1. Asynchronous Illustration with CompletionStage

~~~java
// ApplicationHandler.java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.Objects;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;

public final class ApplicationHandler
        extends SimpleChannelInboundHandler<BusinessRequest> {

    private final BusinessService service;
    private final int maxInFlight;

    // Only callbacks on the owner EventLoop modify this field.
    private int inFlight;

    public ApplicationHandler(BusinessService service, int maxInFlight) {
        this.service = Objects.requireNonNull(service);
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be > 0");
        }
        this.maxInFlight = maxInFlight;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            BusinessRequest request) {

        if (inFlight >= maxInFlight) {
            // Do not submit more requests to the service.
            // Return a small error and close to avoid endless OVERLOADED spam.
            ctx.writeAndFlush(BusinessReply.of(
                request.id(), "OVERLOADED", "too-many-requests"))
               .addListener(ChannelFutureListener.CLOSE);
            return;
        }

        inFlight++;

        final CompletionStage<BusinessReply> work;
        try {
            work = Objects.requireNonNull(
                service.handle(request), "service returned null stage");
        } catch (RuntimeException failure) {
            inFlight--;
            writeFailure(ctx, request.id());
            return;
        }

        // Completion can arrive from any worker thread.
        work.whenComplete((reply, failure) -> {
            try {
                // Always return to the Channel's EventLoop to update state
                // and send the response, even if the future completed immediately.
                ctx.executor().execute(() -> {
                    inFlight--;

                    if (!ctx.channel().isActive()) {
                        // Peer disconnected; do not write response to stale Channel.
                        return;
                    }

                    BusinessReply response;
                    if (failure != null
                            || reply == null
                            || reply.id() != request.id()) {
                        response = BusinessReply.of(
                            request.id(), "FAILED", "internal-error");
                    } else {
                        response = reply;
                    }

                    ctx.writeAndFlush(response)
                       .addListener(
                           ChannelFutureListener.CLOSE_ON_FAILURE);
                });
            } catch (RejectedExecutionException shuttingDown) {
                // EventLoop stopped accepting tasks: Channel is shutting down.
                // No ByteBuf is captured in this closure.
                // Production must still clean up/cancel service resources.
            }
        });
    }

    private static void writeFailure(
            ChannelHandlerContext ctx, long id) {
        ctx.writeAndFlush(
            BusinessReply.of(id, "FAILED", "internal-error"))
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Wire/framing error: domain should not manipulate sockets.
        // Production: record bounded metrics/logs, do not log payloads.
        ctx.close();
    }
}
~~~

**Layering preserved:** the business service knows nothing about `ctx` or sockets. Only the adapter translates domain replies into outbound writes and decides to close the Channel on protocol/transport errors.

### 7.2. Why Return to ctx.executor()?

`CompletionStage.whenComplete` can run immediately on the caller thread if the Future is already completed, or on a database/worker thread when the Future completes. Never assume the callback always runs on the EventLoop.

When updating `inFlight` (per-Channel state) and issuing outbound writes ordered consistently with Channel events, dispatch the task back to `ctx.executor()`. Calling `execute` does not wait synchronously, so it does not block the EventLoop.

### 7.3. Distinguish Adapter State from Business State

`inFlight` is **transport/application admission coordination state**, not a business rule like "whether an account has purchase permissions." Limiting pending requests belongs to the server adapter/configuration. Computing UPPER/ECHO/COUNT belongs in `BusinessService`.

### 7.4. Correlation IDs and Response Ordering

If two requests `7|...` and `8|...` run asynchronously, response `8` can finish before `7`. The demo puts the request ID in the reply so the client can correlate them. If the protocol mandates responses in receive order, implement a per-Channel ordered-response queue or serialize execution; never assume `CompletionStage` completes in submission order.

### 7.5. Limitations and Missing Pieces

This is educational code, not a production lifecycle manager. `inFlight` decrements when the Future completes on the EventLoop; if the Channel closes before completion, the task may continue running and holding application resources. Real systems need cancellation/deadlines, tracking active requests, and cleanup in `channelInactive`. Once the EventLoop stops accepting tasks, mutating `inFlight` from a worker thread is unsafe; the Channel/handler is already closed and its state discarded.

Specifically, `maxInFlight` bounds requests per **single** Channel, but does not cap total queues of a shared service. The async business layer needs server-wide queues/budgets.

## 8. ServerBootstrap Only Assembles and Manages Transport

`ServerBootstrap` does not understand business logic. It binds addresses, configures boss/worker, child options, and the pipeline, injecting a `BusinessService` instance via the handler constructor.

### 8.1. Complete Server for the Example

Save each Java snippet as a file in the same package (or default package as in the examples). The code below assumes `BusinessRequest`, `BusinessReply`, `WireProtocol`, `BusinessService`, `DefaultBusinessService`, `RequestDecoder`, `ReplyEncoder`, and `ApplicationHandler` from earlier sections exist.

~~~java
// TcpServerMain.java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.nio.charset.StandardCharsets;

public final class TcpServerMain {
    private static final String HOST = "127.0.0.1";
    private static final int PORT = 9000;
    private static final int MAX_PAYLOAD_BYTES = 8192;
    private static final int MAX_IN_FLIGHT = 32;

    private static final ChannelGroup CHILDREN =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

    public static void main(String[] args) throws InterruptedException {
        // Business service is created/injected independently of Netty.
        final BusinessService service = new DefaultBusinessService();

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);
        Channel listener = null;

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        CHILDREN.add(child);

                        child.pipeline()
                            // Inbound: TCP bytes -> frame.
                            .addLast("frameIn",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_PAYLOAD_BYTES + 4,
                                    0, 4, 0, 4))
                            // Outbound: ByteBuf -> length-prefixed.
                            .addLast("frameOut",
                                new LengthFieldPrepender(4))
                            // Inbound: ByteBuf -> String.
                            .addLast("stringIn",
                                new StringDecoder(StandardCharsets.UTF_8))
                            // Outbound: String -> ByteBuf.
                            .addLast("stringOut",
                                new StringEncoder(StandardCharsets.UTF_8))
                            // Outbound: BusinessReply -> String.
                            .addLast("replyOut",
                                new ReplyEncoder(MAX_PAYLOAD_BYTES))
                            // Inbound: String -> BusinessRequest.
                            .addLast("requestIn", new RequestDecoder())
                            // Handler per Channel; service can be shared
                            // if the implementation is thread-safe.
                            .addLast("application",
                                new ApplicationHandler(
                                    service, MAX_IN_FLIGHT));
                    }
                });

            listener = bootstrap.bind(HOST, PORT).sync().channel();
            System.out.println("Listening: " + listener.localAddress());

            // Main thread may wait; EventLoop callbacks must never sync().
            listener.closeFuture().sync();
        } finally {
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }

            CHILDREN.close().awaitUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();

            // If service has its own executor/connection pool:
            // drain and close them according to application lifecycle.
        }
    }
}
~~~

### 8.2. Exact Inbound Path

~~~text
Client TCP bytes
  → frameIn: LengthFieldBasedFrameDecoder
      enforces max 8192+4, accumulates incomplete bytes
  → stringIn: StringDecoder(UTF-8)
      ByteBuf payload -> String
  → requestIn: RequestDecoder
      wire String -> BusinessRequest
  → application: ApplicationHandler
      calls BusinessService.handle(request)
~~~

`LengthFieldBasedFrameDecoder` emits **0..N frames** from one input chunk. The business service never sees TCP fragmentation/coalescing.

### 8.3. Exact Outbound Path

~~~text
ApplicationHandler.ctx.writeAndFlush(BusinessReply)
  → replyOut: ReplyEncoder
      BusinessReply -> wire String, checks max byte length
  → stringOut: StringEncoder(UTF-8)
      String -> ByteBuf
  → frameOut: LengthFieldPrepender(4)
      prepends 4-byte length header
  → Netty transport -> TCP socket
~~~

Because outbound flows **from tail to head**, registering `frameOut`, `stringOut`, `replyOut`, `requestIn`, `application` in that order is deliberate. `requestIn` is an inbound handler, so outbound events pass right through it untouched.

Do not swap `stringOut` and `frameOut`: the prepender must receive a `ByteBuf` from `StringEncoder`, not a raw `String`.

### 8.4. Parent Channel Differs from Child Channels

- Listening `NioServerSocketChannel` handles accepts.
- Each child `SocketChannel` has its own pipeline and is bound to a worker EventLoop.
- `CHILDREN` tracks accepted connections for shutdown; it holds no business logic.
- Closing the listener stops new connections without closing existing child Channels automatically.
- The demo waits on listener close on main; production apps need shutdown signals, drain deadlines, and closing service executors.

## 9. Separating I/O and Business Still Requires Handling Ownership

Important principle: **BusinessService never receives a ByteBuf**. The adapter layer converts data into immutable DTOs before the request leaves the Netty callback.

### 9.1. Correct Boundary

~~~text
ByteBuf network input
  → LengthFieldBasedFrameDecoder
  → StringDecoder
  → RequestDecoder
  → BusinessRequest (not reference-counted)
  → BusinessService
~~~

`StringDecoder` handles input ByteBufs per codec contract, passing no ByteBuf into business objects. The service handles Strings/primitives so it needs no `retain/release`.

### 9.2. Wrong Boundary

~~~java
public CompletionStage<BusinessReply> handle(
        ByteBuf inbound,
        ChannelHandlerContext ctx) {

    return CompletableFuture.supplyAsync(() -> {
        // WRONG: inbound may auto-release before the worker runs.
        int command = inbound.readInt();
        // Domain becomes coupled to Netty/transport.
        ...
    });
}
~~~

This is an anti-pattern. If keeping a ByteBuf across callbacks, you must copy/retain with explicit ownership and cleanup; however, for this problem class it is better to parse into immutable DTOs right in the pipeline.

### 9.3. Failed Outbound Futures Do Not Return Buffers to Caller

Calling `ctx.writeAndFlush(reply)` hands the message to the outbound pipeline; the encoder allocates a `ByteBuf` and the pipeline/transport manages its lifecycle. Handler listeners only inspect `ChannelFuture`, never releasing buffers produced by the encoder.

If a custom encoder drops a message instead of forwarding it, that encoder must handle cleanup/promise failure per codec contract. Never double-free from the business layer.

## 10. Async Business, Bounded Queues, and EventLoop

Separating the service from Netty **does not automatically** make it non-blocking. Implementing `handle` with a synchronous JDBC call before returning `completedFuture` still runs the JDBC call **directly on the EventLoop** before the Future is returned.

### 10.1. Wrong Pattern: completedFuture After Blocking Work

~~~java
@Override
public CompletionStage<BusinessReply> handle(BusinessRequest req) {
    Row row = blockingJdbcQuery(req.body()); // Runs on calling thread!
    return CompletableFuture.completedFuture(
        BusinessReply.of(req.id(), "OK", row.value()));
}
~~~

`CompletableFuture.completedFuture` does not turn work that happened before it into asynchronous work.

### 10.2. Offload Pattern with a Bounded Queue

~~~java
// ExampleBlockingBusinessService.java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;

public final class ExampleBlockingBusinessService
        implements BusinessService {

    private final ExecutorService businessPool;
    private final BlockingRepository repository;

    public ExampleBlockingBusinessService(
            ExecutorService businessPool,
            BlockingRepository repository) {
        this.businessPool = Objects.requireNonNull(businessPool);
        this.repository = Objects.requireNonNull(repository);
    }

    @Override
    public CompletionStage<BusinessReply> handle(
            BusinessRequest request) {

        // supplyAsync returns immediately; blocking code runs on worker pool.
        return CompletableFuture.supplyAsync(() -> {
            String value = repository.load(request.body());
            return BusinessReply.of(request.id(), "OK", value);
        }, businessPool);
    }
}
~~~

`BlockingRepository` represents an application-defined business interface:

~~~java
public interface BlockingRepository {
    String load(String key);
}
~~~

### 10.3. Creating a Bounded Pool Instead of an Unbounded Queue

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor pool = new ThreadPoolExecutor(
    4,
    4,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(256),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

`AbortPolicy` rejects task submissions when the pool is overloaded. The application handler catches synchronous exceptions from invoking the service and returns `FAILED` in the demo; production can define a dedicated overload error contract.

**Avoid `CallerRunsPolicy` for blocking work on the EventLoop path**: when the queue is full, that policy executes the task on the calling thread—the EventLoop—defeating the offload.

### 10.4. CompletableFuture Is Not a Comprehensive Cancellation Mechanism

If a request times out or the Channel becomes inactive, canceling the Future does not guarantee an ongoing blocking database/HTTP call is interrupted. Repositories/drivers need their own timeouts; the service must know when a task is allowed to proceed; the executor must clean up queues on shutdown.

The transport layer decides which Channel a request still belongs to, while the service manages cleaning up business resources. Do not pass `ChannelHandlerContext` deep into repositories just to cancel work.

## 11. Backpressure Lives in the Adapter, Not Business Rules

The business service can produce data faster than clients consume it. The transport adapter knows about:

- `Channel.isWritable()`;
- `channelWritabilityChanged()`;
- `WRITE_BUFFER_WATER_MARK`;
- `AUTO_READ`;
- Pending writes and in-flight requests on the connection.

The business service **should not** check `isWritable()`: that is socket state.

### 11.1. Layers Must Have Independent Limits

| Layer | Sample limit | Responsible owner |
|---|---|---|
| Inbound frame | 8192 bytes | Framing codec |
| Request syntax | Valid id and command | Protocol adapter |
| In-flight per Channel | 32 requests | ApplicationHandler |
| Worker queue | 256 tasks | Business executor |
| Response frame | 8192 bytes | ReplyEncoder |
| Pending outbound bytes | Watermarks | Netty transport |
| Global concurrency | Per server capacity | Application admission controller |
| Business deadline | Per SLA | Service/use-case orchestration |

A per-Channel `maxInFlight` is not enough when thousands of Channels all hit their limits. Global/tenant quotas and monitoring are also required, configured clearly by owner.

### 11.2. Pausing Reads Under Overload

A production implementation can disable `AUTO_READ` when application backlogs hit a threshold and re-enable it once drained:

~~~java
ctx.channel().config().setAutoRead(false);
// Once backlog subsides on the same EventLoop:
ctx.channel().config().setAutoRead(true);
~~~

Those two lines are a conceptual illustration—**never put them back-to-back unconditionally**. Read-controlling components must share a single owner and watermarks, preventing handler A from pausing while handler B resumes prematurely.

The demo sends an `OVERLOADED` reply and closes the connection when `maxInFlight` is exceeded, stopping a peer flooding requests from pushing endless error responses onto the outbound queue.

### 11.3. Outbound Errors Do Not Turn Into Business Failures

If a write Future fails due to client disconnect, do not change the `BusinessService` outcome to "business failed" or retry business side effects. A request may have succeeded while its response failed to reach the client.

For exactly-once/idempotency semantics, use request IDs, idempotency keys, and transaction semantics at the business layer, rather than inferring them from `writeAndFlush` succeeding.

## 12. Error Mapping Along Boundaries

| Event | Where handled | Suggested behavior |
|---|---|---|
| Header length exceeds max | Frame decoder / `exceptionCaught` | Close child Channel |
| Malformed UTF-8 (strict protocol) | Text decoder | Report protocol violation |
| String fails `id|command|body` | RequestDecoder | `CorruptedFrameException`, close child |
| Unsupported command | BusinessService | `BusinessReply(BAD_COMMAND)` |
| Business operation failed | Service/ApplicationHandler | `FAILED` with safe message |
| Exceeded in-flight | ApplicationHandler | `OVERLOADED` and close after flush |
| Cannot encode response | ReplyEncoder / write Future | Fail write, close or policy |
| Client disconnect | Channel lifecycle | Drop write, cancel request if possible |
| Server shutdown | Bootstrap/lifecycle owner | Drain, close children and executor |

### 12.1. Do Not Return Stack Traces to Clients

Internal errors can expose SQL, secrets, or deployment internals. Wire responses should only return safe codes like `FAILED|internal-error`. Detailed causes belong in logs/traces per policy, never embedded in client payloads.

### 12.2. Do Not Close the Listener Because of One Malformed Request

Bad input from one client normally only requires closing that **child Channel**. The listening Channel continues accepting other clients. Only server-wide infrastructure failures warrant stopping the listener.

## 13. Lifecycle: Transport Closure Does Not Mean Tasks Have Stopped

A connection goes through events:

~~~text
REGISTERED → ACTIVE → READ/WRITE → INACTIVE → UNREGISTERED
~~~

`ChannelPipeline` can receive `channelInactive`, `exceptionCaught`, and Future completions. The business service should not directly override these callbacks.

### 13.1. What Happens When a Client Closes Mid-Request?

- Netty closes or transitions the child Channel to inactive;
- The frame decoder handles/releases cumulation per lifecycle;
- The per-Channel handler must not send new responses;
- Already-submitted business tasks may still be running;
- The service and admission controller must finish/cancel per contract;
- Metrics record the disconnect independently from business outcomes.

If the application supports request cancellation, design a cancelable handle/application token and pass that **cancellation token** across the interface; never pass the `Channel` into the domain.

### 13.2. Graceful Shutdown Needs Two Groups of Resources

**Transport resources:** listener, child Channels, boss/worker EventLoopGroups, pipeline state.

**Application resources:** business executor, database pools, request leases, timers, external connections.

A sensible sequence:

1. Put the server into draining state, stop accepting new requests;
2. Close the listening Channel;
3. Wait for in-flight work up to a finite deadline;
4. Close remaining child Channels;
5. Cancel/clean up unfinished or queue-evicted tasks;
6. Shut down the business executor/repositories;
7. Shut down EventLoopGroups and check for errors.

`TcpServerMain` above illustrates closing listener/children/EventLoops; the demo service owns no pool so no extra shutdown step was needed. If switching to a blocking service, the application lifecycle itself must drain/close the pool at the right time.

## 14. Testing Business Logic Without Sockets

The biggest benefit of separation is **testing business rules independently**. No `EmbeddedChannel`, TCP port, EventLoop, or `ByteBuf` is needed.

~~~java
// DefaultBusinessServiceTest.java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class DefaultBusinessServiceTest {
    private final BusinessService service =
        new DefaultBusinessService();

    @Test
    void uppercasesVietnameseText() {
        BusinessRequest request =
            new BusinessRequest(7, "UPPER", "xin chào");

        BusinessReply reply = service.handle(request)
            .toCompletableFuture().join();

        assertEquals(7, reply.id());
        assertEquals("OK", reply.status());
        assertEquals("XIN CHÀO", reply.body());
    }

    @Test
    void countsUnicodeCodePointsNotUtf8Bytes() {
        BusinessRequest request =
            new BusinessRequest(8, "COUNT", "A🙂B");

        BusinessReply reply = service.handle(request)
            .toCompletableFuture().join();

        assertEquals("OK", reply.status());
        assertEquals("3", reply.body());
    }

    @Test
    void reportsUnknownCommandWithoutNetty() {
        BusinessReply reply = service.handle(
            new BusinessRequest(9, "OTHER", "anything"))
            .toCompletableFuture().join();

        assertEquals("BAD_COMMAND", reply.status());
    }
}
~~~

These tests are fast, deterministic, and easy to run by the thousands since no I/O is involved. They verify business semantics, not wire framing.

### 14.1. Testing the Protocol Parser Independently

~~~java
// WireProtocolTest.java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class WireProtocolTest {
    @Test
    void keepsPipeCharactersInsideBody() {
        BusinessRequest request =
            WireProtocol.parseRequest("12|ECHO|hello|netty");

        assertEquals(12, request.id());
        assertEquals("ECHO", request.command());
        assertEquals("hello|netty", request.body());
    }

    @Test
    void rejectsMalformedAndOverflowingIds() {
        assertThrows(IllegalArgumentException.class,
            () -> WireProtocol.parseRequest("abc|ECHO|x"));

        assertThrows(IllegalArgumentException.class,
            () -> WireProtocol.parseRequest(
                "9999999999999999999|ECHO|x"));

        assertThrows(IllegalArgumentException.class,
            () -> WireProtocol.parseRequest("0|ECHO|x"));
    }

    @Test
    void serializesReplyWithoutSocket() {
        BusinessReply reply =
            BusinessReply.of(42, "OK", "done");

        assertEquals("42|OK|done",
            WireProtocol.formatReply(reply));
    }
}
~~~

**Test boundary:** the parser processes wire Strings and need not test TCP fragmentation here. Fragmentation belongs to the frame decoder and must be tested in adapter/pipeline tests.

## 15. EmbeddedChannel Testing the Full Conversion Path

`EmbeddedChannel` lets you assemble a server-like pipeline without opening sockets. A fake `BusinessService` returns replies immediately to test all adapters together.

### 15.1. Testing Two Requests in One Input Chunk

~~~java
// SeparatedTcpPipelineTest.java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;

import static org.junit.jupiter.api.Assertions.*;

final class SeparatedTcpPipelineTest {
    private static final int MAX = 8192;

    private static EmbeddedChannel channel(BusinessService service) {
        return new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                MAX + 4, 0, 4, 0, 4),
            new LengthFieldPrepender(4),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new ReplyEncoder(MAX),
            new RequestDecoder(),
            new ApplicationHandler(service, 32)
        );
    }

    private static void appendRequest(ByteBuf dst, String wire) {
        byte[] data = wire.getBytes(StandardCharsets.UTF_8);
        dst.writeInt(data.length);
        dst.writeBytes(data);
    }

    @Test
    void decodesAndRespondsWithoutRealSocket() {
        List<BusinessRequest> seen = new ArrayList<>();

        BusinessService fake = request -> {
            seen.add(request);
            return CompletableFuture.completedFuture(
                BusinessReply.of(request.id(), "OK", request.body())
            );
        };

        EmbeddedChannel ch = channel(fake);
        ByteBuf incoming = Unpooled.buffer();
        ByteBuf output = Unpooled.buffer();

        appendRequest(incoming, "11|ECHO|hello");
        appendRequest(incoming, "12|ECHO|hello|netty");

        try {
            ch.writeInbound(incoming);
            ch.runPendingTasks();

            assertEquals(2, seen.size());
            assertEquals(11, seen.get(0).id());
            assertEquals(12, seen.get(1).id());

            // LengthFieldPrepender may emit header and body
            // as separate ByteBufs, not one buffer per response.
            ByteBuf part;
            while ((part = ch.readOutbound()) != null) {
                try {
                    output.writeBytes(
                        part, part.readerIndex(), part.readableBytes());
                } finally {
                    part.release(); // Test receives ownership via readOutbound.
                }
            }

            List<String> replies = new ArrayList<>();
            while (output.isReadable()) {
                assertTrue(output.readableBytes() >= 4);
                long length = output.readUnsignedInt();
                assertTrue(length <= MAX);
                assertTrue(length <= output.readableBytes());

                replies.add(output.readCharSequence(
                    (int) length, StandardCharsets.UTF_8).toString());
            }

            assertEquals(
                List.of("11|OK|hello", "12|OK|hello|netty"),
                replies
            );
        } finally {
            output.release();
            ch.finishAndReleaseAll();
        }
    }
}
~~~

### 15.2. What Was Tested?

This test uses **one** inbound `ByteBuf` holding two frames:

- `LengthFieldBasedFrameDecoder` separates two payloads;
- `StringDecoder` produces two Strings;
- `RequestDecoder` produces two `BusinessRequest`s;
- The fake service receives two requests;
- `ApplicationHandler` sends two `BusinessReply` objects;
- `ReplyEncoder`, `StringEncoder`, and `LengthFieldPrepender` build valid wire responses;
- The test releases outbound ByteBufs handed out by `readOutbound`.

This is pipeline-level integration testing, though it does not test real kernel/socket behavior.

### 15.3. Testing an Incomplete CompletionStage

To prove the adapter does not block and sends responses only after the service completes:

~~~java
@Test
void sendsResponseOnlyAfterAsyncServiceCompletes() {
    java.util.concurrent.CompletableFuture<BusinessReply> pending =
        new java.util.concurrent.CompletableFuture<>();

    BusinessService fake = request -> pending;
    EmbeddedChannel ch = channel(fake);

    ByteBuf incoming = Unpooled.buffer();
    appendRequest(incoming, "21|ECHO|later");

    try {
        ch.writeInbound(incoming);
        ch.runPendingTasks();
        assertNull(ch.readOutbound());

        pending.complete(
            BusinessReply.of(21, "OK", "later"));
        ch.runPendingTasks();

        // Response may consist of separate header and payload ByteBufs.
        ByteBuf first = ch.readOutbound();
        assertNotNull(first);
        try {
            assertTrue(first.isReadable());
        } finally {
            first.release();
        }

        // finishAndReleaseAll cleans up any remaining outbound buffers.
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

Key takeaway: while the Future is incomplete, the handler never blocks waiting. Once completed, the event is dispatched to the Channel's executor and outbound data appears.

### 15.4. Testing Protocol Violations

Use `EmbeddedChannel` to send a frame with length > max and verify the framing decoder rejects before business logic; send a String missing separators to verify `RequestDecoder` throws `CorruptedFrameException` and the business service is not invoked. In the demo pipeline, `ApplicationHandler.exceptionCaught(ctx, cause)` handles exceptions by **closing the child Channel**, so the right test asserts the Channel is inactive rather than requiring `writeInbound` to throw outward:

~~~java
@Test
void malformedRequestClosesChannelWithoutCallingService() {
    java.util.concurrent.atomic.AtomicInteger calls =
        new java.util.concurrent.atomic.AtomicInteger();

    BusinessService fake = req -> {
        calls.incrementAndGet();
        return java.util.concurrent.CompletableFuture.completedFuture(
            BusinessReply.of(req.id(), "OK", "unexpected"));
    };

    EmbeddedChannel ch = channel(fake);
    ByteBuf bad = Unpooled.buffer();
    appendRequest(bad, "bad-protocol");

    try {
        ch.writeInbound(bad);
        ch.runPendingTasks();
        assertEquals(0, calls.get());
        assertFalse(ch.isActive());
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

When testing errors, pick *one* contract matching the actual error handler: throw, fail Future, close Channel, or error reply. Do not force every layer to do all four.

## 16. TCP Probe Client to Verify Real Boundaries

To test wire format over TCP loopback, use a Java Socket:

~~~java
// TcpProbe.java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class TcpProbe {
    private static void writeFrame(
            DataOutputStream out, String text) throws Exception {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    private static String readFrame(
            DataInputStream in) throws Exception {
        int bytes = in.readInt();
        if (bytes < 1 || bytes > 8192) {
            throw new IllegalStateException("Invalid response length");
        }

        byte[] payload = new byte[bytes];
        in.readFully(payload);
        return new String(payload, StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            socket.setSoTimeout(3000);

            DataOutputStream out =
                new DataOutputStream(socket.getOutputStream());
            DataInputStream in =
                new DataInputStream(socket.getInputStream());

            writeFrame(out, "1|UPPER|xin chào");
            writeFrame(out, "2|ECHO|hello|netty");
            out.flush();

            System.out.println(readFrame(in));
            System.out.println(readFrame(in));
        }
    }
}
~~~

Expected semantic output:

~~~text
1|OK|XIN CHÀO
2|OK|hello|netty
~~~

The client reads by length-prefix; do not assume one `InputStream.read` equals one response. `DataOutputStream.writeUTF` uses modified UTF-8 and its own length format, which is **not** equivalent to the defined protocol.

### 16.1. Unit Tests and Integration Tests Verify Different Things

| Test type | Socket-free? | Verifies |
|---|---|---|
| BusinessService test | Yes | Business rules, outputs, errors |
| WireProtocol test | Yes | Parsing/formatting, malformed/overflow |
| EmbeddedChannel test | Yes | Codecs, Channel handlers, framing, Futures, and ownership |
| TCP loopback integration | No | Bind/accept, kernel TCP, byte stream, client disconnect |
| TLS integration | No | `SslHandler`, certs/trust, handshake, and post-decrypt framing |
| Load/fault test | No | Backpressure, slow clients, timeouts, graceful shutdown |

A test covering only the service does not guarantee TCP framing works. Conversely, a passing socket test does not prove all business rules are right.

## 17. When to Extract Repositories, Authorization, and Use Cases?

As the program grows, the service can use interfaces:

~~~java
public interface UserRepository {
    java.util.concurrent.CompletionStage<User> load(long userId);
}

public interface PermissionChecker {
    boolean canAccess(User user, Resource resource);
}
~~~

`User` and `Resource` are domain models. Repository implementations may use JDBC or async database clients, yet **BusinessService** depends only on the contracts, never receiving `ChannelHandlerContext`.

### 17.1. Do Not Turn Transport Identity into Domain Identity

`ctx.channel().remoteAddress()` describes a TCP endpoint, not proof of user identity. NAT, proxies, load balancers, or reconnects mean IP/port is not a trustworthy principal. When business logic needs authorization, the adapter should take identity from verified TLS client auth or application auth and pass a contract-defined `AuthenticatedPrincipal` object—never treating remote IP as a user ID.

### 17.2. Do Not Put ChannelId into Business Transactions

`ChannelId` is great for logging/tracing and connection lifecycle management. It is not a business transaction ID and does not replace an idempotency key. Wire correlation IDs match responses to requests; deduplicating repeated side effects must be handled by business contracts/transactions.

### 17.3. Separating to Swap Transport Does Not Mean Neglecting Netty

Keeping business logic independent does not mean forgetting network security. TLS handshakes, max frame caps, read timeouts, write failures, backpressure, and buffer lifecycles remain mandatory responsibilities of the Netty adapter.

## 18. Code Review: Signs Sockets Are Leaking into Business Logic

| Design smell | Risk | Improvement |
|---|---|---|
| Service method takes `ChannelHandlerContext` | Domain coupled to Netty | Replace with immutable request/context needed |
| Repository returns `ByteBuf` | Leaks ownership outside transport | Switch to transport-independent domain DTO/bytes with contract |
| Handler contains deep business `if/else` trees | Hard to unit-test and reuse | Move into `BusinessService` |
| Handler calls blocking JDBC | Blocks EventLoop | Async driver or bounded worker pool |
| Service calls `ctx.writeAndFlush` | Transport side effects leak into use cases | Return `BusinessReply` |
| Business logic reads length fields directly | Duplicated parsers, missing size caps | Framing decoder before service |
| Domain throws `TooLongFrameException` | Domain coupled to codec | Dedicated domain validation exceptions/responses |
| `@Sharable` on handler holding `inFlight` | Mixed state across Channels | Per-child handler or synchronized state |
| Service uses `ChannelId` as user identity | Broken authentication | Pass verified authenticated principal |
| Future callback mutates per-Channel fields from pool thread | Race condition | Dispatch back to `ctx.executor()` |
| Async tasks not canceled on `channelInactive` | Work lingers too long | Deadlines, cancellation tokens, cleanup |
| Unbounded queues | OOM on client bursts | Per-Channel/global budgets, reject/backpressure |
| Business tests require opening TCP ports | Overly tight coupling | Pure service tests, protocol tests |

### 18.1. Call-Site Review Checklist

When seeing `ctx.fireChannelRead`, ask: which decoders ran on the message, and who will release it?

When seeing `ctx.writeAndFlush`, ask: does the message match what outbound encoders expect, and how are write failures handled?

When seeing `CompletionStage.whenComplete`, ask: which thread runs the callback, and does it touch Channel state?

When seeing business code call JDBC, ask: is it running on an EventLoop, and is the queue bounded?

When seeing a parser read a length field, ask: is it validated before casting/allocating, and is the whole frame bounded?

## 19. Practical Exercises

### Exercise 1 — Draw Boundaries

Take a handler that parses ByteBufs, calls a database, and writes responses. Split it into transport, codec, protocol, application handler, and service. Specify which Java dependencies are allowed across each boundary.

### Exercise 2 — Reuse the Service Across Two Adapters

Write a `BusinessService` for the `UPPER` command and invoke it from both a Netty TCP adapter and a command-line adapter. Prove no Netty imports exist in the service.

### Exercise 3 — Safe Request Parsing

Write a parser for `id|command|body`. Test id `0`, id above `Long.MAX_VALUE`, commands with invalid characters, and bodies containing multiple `|` characters. Ensure syntax errors never reach the service.

### Exercise 4 — Trace Outbound Order

Given `ReplyEncoder`, `StringEncoder`, and `LengthFieldPrepender`, state the `addLast` order and actual execution order from `ctx.writeAndFlush(BusinessReply)` down to the socket.

### Exercise 5 — Completing Futures from Another Thread

A service completes a `CompletionStage` on a database driver thread. Why not decrement `inFlight` directly there? Use `ctx.executor().execute(...)` and describe the shutdown path when the executor rejects the task.

### Exercise 6 — Response Ordering

Two requests `id=10` and `id=11` arrive on the same Channel. The service finishes `id=11` faster. Design a client using correlation IDs; if the protocol requires strict ordering, describe how to implement a per-Channel serial queue or ordered completion.

### Exercise 7 — Multi-Tier Backpressure

Per-Channel cap is 32 requests, the server has 1,000 connections, and the executor queue is 256. Why is global admission control still needed? Propose how to react when `Channel.isWritable()==false`.

### Exercise 8 — ByteBuf Ownership

Identify the owner of inbound ByteBufs through framing/`StringDecoder` and outbound ByteBufs after `StringEncoder`/`LengthFieldPrepender`. Why should inbound ByteBufs not be passed straight into the business service?

### Exercise 9 — Testing Malformed Input and channelInactive

Write `EmbeddedChannel` tests for malformed syntax, oversized frames, and Channel closing before the service Future completes. Assert the service is never called on malformed requests, and no writes occur after the Channel becomes inactive.

### Exercise 10 — Graceful Shutdown

Design the sequence to close the listener, drain in-flight requests, close child Channels, cancel tasks/leases, and shut down EventLoopGroups. Distinguish transport lifecycle duties from business resource duties.

### Exercise 11 — Authentication Boundary

Add an `AuthenticatedPrincipal` object created by the adapter post-authentication. Pass the principal into the application request context, never using `remoteAddress` as identity. Test that unauthenticated requests never reach protected services.

### Exercise 12 — Swapping Transport

Keep `BusinessService` untouched while swapping the text wire protocol for protobuf (or HTTP) in the adapter. Identify which files must change and which business tests remain untouched.

## 20. Pre-Delivery TCP Server Checklist

- [ ] Business service imports no `io.netty.*` classes.
- [ ] Business DTOs are Java objects with clear ownership, preferably immutable.
- [ ] Protocol parsing/formatting is socket-independent and unit-tested.
- [ ] Netty adapter handles only I/O, pipeline, admission, error mapping, and lifecycle.
- [ ] Framing sits before String/JSON/protobuf decoders.
- [ ] Inbound frame size/charset/malformed policies are bounded.
- [ ] Outbound ReplyEncoder/StringEncoder/LengthFieldPrepender are in the right direction.
- [ ] Never use `String.length()` as UTF-8 byte count.
- [ ] Business code never calls `ctx.writeAndFlush` directly.
- [ ] Never hold `ByteBuf` inside business Futures/queues without explicit ownership/cleanup.
- [ ] Per-Channel handlers are never `@Sharable` when holding mutable state.
- [ ] `CompletionStage` may complete on another thread; Channel state is accessed on the owner EventLoop.
- [ ] No blocking I/O inside `channelRead0`; worker pools use bounded queues.
- [ ] Per-Channel/global limits, backpressure, and write failure handling are present.
- [ ] Deadlines/cancellation/cleanup exist when peers disconnect.
- [ ] Correlation IDs are separate from authentication and idempotency keys.
- [ ] Business errors map to safe responses; protocol errors never leak payloads.
- [ ] Separate unit tests cover business logic, parsers, and EmbeddedChannel pipelines.
- [ ] Real TCP/TLS integration tests verify accept, fragmentation, disconnects, and shutdown.
- [ ] Shutdown releases both Netty resources and application resources.

**Conclusion:** Separating business logic from socket management is more than moving a few lines out of `channelRead0` into another class. It means designing a **boundary with explicit data and ownership**: Netty manages accept/read/write, framing, codecs, backpressure, and Channel lifecycle; protocol adapters turn wire formats into DTOs; business services execute application rules without depending on Netty. Consequently, the same service can be directly tested, reused across transports, and safely operated under asynchronous requests, network errors, and heavy load.

# Transport, Codec, and Application Protocol Logic

> **Chapter:** Netty Architecture  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients/servers with Netty; understanding EventLoop, Channel, pipeline handlers, codecs, TCP/UDP transports, ByteBuf, reference counting, backpressure, TLS, and EmbeddedChannel testing.

A server can connect cleanly, read bytes, and still mishandle requests. The root cause is often mixing three responsibilities: **transport** moves bytes across the network; **codec** turns bytes into structured messages and vice versa; **application protocol logic** decides whether a message is valid, what it means, and how to reply.

Netty provides abstractions to separate these three concerns. Understanding their boundaries helps swap transports, reuse codecs, test business logic independently, bound memory, and avoid blocking the EventLoop.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish the roles of **transport**, **framing/codec**, and **application protocol logic** in a Netty service.
2. Trace data from the socket through `Channel`, `EventLoop`, `ChannelPipeline`, inbound/outbound handlers, and back to the socket.
3. Choose the right TCP message framing for a protocol: delimiter, length-prefix, fixed-length, or stateful parser.
4. Place encoders and decoders properly so `ctx.writeAndFlush(...)` produces bytes matching the wire protocol.
5. Build a Netty 4.x TCP server demonstrating a length-prefixed protocol with transport, codec, and business handlers separated.
6. Write `EmbeddedChannel` tests for fragmented messages and replies while recognizing the limits of socketless testing.
7. Identify risks: `ByteBuf` leaks, misframing, handlers blocking the EventLoop, uncontrolled backpressure, TLS errors, and confusing TCP with UDP.

## 2. Three Processing Layers: Which Question Does Each Layer Answer?

Consider a system receiving a `PING` command from a client and replying `PONG`. Over the network, the two sides do not transmit Java `String` objects directly. They must agree on a **wire protocol**: a sequence of bytes following an agreed format.

```mermaid
flowchart LR
    A["Client TCP socket"] --> T["Transport: Channel / EventLoop"]
    T --> F["Framing decoder: byte stream → frame"]
    F --> D["Message decoder: frame → command"]
    D --> B["Protocol logic: PING → PONG"]
    B --> E["Message encoder: response → bytes"]
    E --> L["Framing encoder: add length prefix"]
    L --> T
```

| Layer | Primary Question | Typical Netty Components | Should Not Be Responsible For |
| --- | --- | --- | --- |
| **Transport** | How do bytes arrive/leave, and how do connections open/close? | `NioSocketChannel`, `NioServerSocketChannel`, `DatagramChannel`, `EventLoopGroup`, `ChannelFuture` | Knowing `PING` is a business command |
| **Codec** | Which byte sequence forms a complete message; what type represents it? | `ByteToMessageDecoder`, `MessageToMessageDecoder`, `MessageToByteEncoder`, `LengthFieldBasedFrameDecoder`, `StringDecoder`, `LengthFieldPrepender` | Calling databases, deciding authorization, or business outcomes |
| **Application protocol logic** | Is the message valid, authorized, and what should the reply be? | `SimpleChannelInboundHandler<T>`, business services, per-session state machines | Manually splitting TCP byte streams or calling low-level socket APIs |

These three layers represent a **design separation of responsibilities**, not necessarily three processes or three threads. One `ChannelPipeline` can hold multiple handlers across the codec and application layers.

### Two Easily Confused Concepts

- **Codec** (*encoder/decoder*) defines how data is **represented and decoded**—for example, encoding `String` as UTF-8 or adding a length field.
- **Application protocol** defines message **semantics**—for example, `PING` means a liveness check whose reply must be `PONG`; unknown commands must return `ERR`.

A complete protocol must define both **wire format** and **semantics**. Separating data representation from business processing lets one side evolve with minimal impact on the other.

## 3. Transport: Channel, EventLoop, and Socket

In Netty, the transport interfaces with the operating system and specific I/O channel types:

- `NioServerSocketChannel`: Java NIO TCP server channel for **listening and accepting** connections.
- `NioSocketChannel`: TCP channel for **a single** client/server connection.
- `NioDatagramChannel`: Java NIO UDP channel, receiving/sending bounded datagrams.
- Native transports such as epoll or kqueue can be used where libraries, OS platforms, and Netty versions match. Channel classes and `EventLoopGroup` implementations must match the transport.

**Transport does not dictate business protocol.** A `NioSocketChannel` can carry text commands, binary payloads, JSON, or custom protocols. Conversely, the same command/response structure can be reused across other transports, adjusting framing/addressing/lifecycle accordingly.

### What Role Does EventLoop Play?

In a common TCP server configuration:

1. `ServerBootstrap` creates the server channel and configures a boss `EventLoopGroup` to accept connections.
2. Each accepted connection is represented by a child `SocketChannel`, normally registered with a worker `EventLoop`.
3. The worker EventLoop monitors I/O readiness, reads/writes via transport, and fires events through the child Channel's `ChannelPipeline`.
4. One EventLoop typically serves **multiple Channels**, so handlers must stay brief and never block with `Thread.sleep()`, blocking DB queries, or waiting on futures with `sync()` on that EventLoop.

```text
Boss EventLoop ── accept ──> child SocketChannel A ──┐
                                                   ├─ worker EventLoop #1
                               child SocketChannel B ──┘
                               child SocketChannel C ─── worker EventLoop #2

Each child Channel has its own ChannelPipeline.
```

The boss/worker arrangement does not require a dedicated thread per client. However, state shared across multiple handlers or off-EventLoop tasks still requires proper synchronization.

### TCP Is a Byte Stream, Not a Sequence of Messages

Suppose a client writes two messages back-to-back:

```text
write("PING")
write("ECHO hi")
```

The server might read `"PINGECHO hi"` in a single read, or `"PI"` followed by `"NGECHO hi"`. TCP preserves byte order but **does not preserve write boundaries**. The transport cannot know where `PING` ends without a **framing rule**.

Therefore, **never parse commands directly inside a handler from a raw `ByteBuf` assuming each `channelRead` equals one command**.

## 4. Codec: From Byte Stream to Complete Message

For TCP, decoding is typically split into two steps:

1. **Frame decoder** reads/accumulates bytes to extract individual **message frames** with well-defined boundaries.
2. **Message decoder** transforms the frame payload into a data type the business layer understands (`String`, DTO, binary object...).

On the outbound side, the process reverses:

1. **Message encoder** serializes the application reply into payload bytes.
2. **Frame encoder** prepends headers/delimiters/lengths to satisfy the wire protocol.

Common framing techniques:

| Framing | Idea | Example Netty Handler | Limits / Points to Watch |
| --- | --- | --- | --- |
| Delimiter-based | Message ends with `\n` | `LineBasedFrameDecoder`, `DelimiterBasedFrameDecoder` | Disallows unescaped delimiters inside payloads; needs max frame length |
| Length field | Header encodes payload byte count | `LengthFieldBasedFrameDecoder`, `LengthFieldPrepender` | Agree on byte order, field width, max length, whether header is included |
| Fixed length | Every message is exactly N bytes | `FixedLengthFrameDecoder` | Suitable only for fixed-size messages |
| Protocol parser | Custom header parsing, state machine, and body reading | Custom `ByteToMessageDecoder` | Must handle partial bytes, memory limits, and malformed formats |

### Example Wire Protocol Using a Length Prefix

Let us pick a learning protocol with this format:

```text
+------------------------+------------------------------+
| Length (4 bytes,uint32)| Payload (Length bytes, UTF-8)|
+------------------------+------------------------------+
     network byte order          "PING" / "ECHO hello"
```

Conventions:

- `Length` is **4 bytes, big-endian**, recording **the payload byte count**, excluding the 4-byte header.
- Payload is a UTF-8 string of length 0 to **65,536 bytes**.
- One TCP connection can carry multiple sequential frames. No newline delimiter is needed.
- Valid commands: `PING` or `ECHO <text>`.
- Replies: `PONG` for `PING`, `<text>` for `ECHO <text>`, `ERR unknown_command` for unrecognized commands.
- This is an illustrative protocol without authentication, versioning, request IDs, or request multiplexing.

For example, `PING` encodes as:

```text
Header length=4: 00 00 00 04
Payload "PING":  50 49 4E 47

Wire bytes: 00 00 00 04 50 49 4E 47
```

This protocol clearly exposes the roles of the **frame decoder**, **string decoder**, and **command-handling handler**.

### How Does the Decoder Handle TCP Fragmentation?

If bytes arrive in two reads:

```text
Read 1: 00 00
Read 2: 00 04 50 49 4E 47
```

`LengthFieldBasedFrameDecoder` buffers the incomplete header, waits for all 4 length bytes and 4 payload bytes, and only then emits **one payload `ByteBuf`**. `StringDecoder` then produces a `String` `"PING"`. The business handler does not have to write a state machine for TCP fragments.

Usage:

```java
new LengthFieldBasedFrameDecoder(
    64 * 1024 + 4, // Maximum total frame size: header + payload
    0,             // Length field starts at offset 0
    4,             // 4 bytes representing length
    0,             // Length field counts payload only
    4              // Strip 4 header bytes from emitted frame
)
```

The decoder uses big-endian byte order by default. If a client sends an invalid length or exceeds max frame size, handle the exception and close the connection per policy. **An inbound limit does not automatically bound outbound writes**, and a frame limit does not replace total memory or connection quotas.

### Unicode Payloads and Byte-Based Limits

`Length` counts **UTF-8 bytes**, not Java character count. A single Unicode character can occupy multiple bytes. Writing a custom encoder that uses `message.length()` instead of encoded byte count produces wrong headers.

In the example below, `StringEncoder(StandardCharsets.UTF_8)` produces bytes first, and then `LengthFieldPrepender(4)` measures those bytes and adds the header. Thus length is computed over the encoded payload. For protocols requiring **rejection of invalid UTF-8**, configure a strict decoder (such as a `CharsetDecoder` with `CodingErrorAction.REPORT`) rather than accepting replacement-character defaults.

## 5. Application Protocol Logic: Deciding Meaning Without Touching Socket Details

Once `"PING"` is received, the application layer decides to reply `"PONG"`. This logic needs no knowledge of whether bytes arrived via NIO TCP, epoll, or how many reads occurred.

Example rules:

| Decoded Request | Business Action | Pre-Encode Response |
| --- | --- | --- |
| `PING` | Confirm server responsiveness | `PONG` |
| `ECHO xin chào` | Extract substring after `ECHO ` | `xin chào` |
| `ECHO ` | Reply with empty string | `""` (frame with 0-byte payload) |
| `UNKNOWN` | Unsupported command | `ERR unknown_command` |

In real systems, this logic layer may also handle **authentication, authorization, session management, request IDs, timeouts, version checks, and error codes**. Those rules belong in the application protocol or business layer—never stuffed into a frame decoder meant only for byte boundaries.

Further separate responsibilities:

- **Transport configuration:** choose `ServerBootstrap`, `Channel`, `EventLoopGroup`, socket options.
- **Protocol pipeline:** instantiate decoders/encoders and handlers.
- **Protocol handler:** validate commands, coordinate service calls, produce replies.
- **Domain service:** process data and business rules independent of Netty; use async APIs when slow I/O is involved.

For complex protocols, define typed messages like `PingRequest`, `EchoRequest`, and `ProtocolResponse` instead of `String`; codecs parse/serialize DTOs, and handlers work solely with valid typed messages.

## 6. Inbound/Outbound Directions in ChannelPipeline

Handler order is part of the design. For our length-prefixed protocol, each TCP child Channel pipeline adds handlers in this order:

```text
HEAD
  |
  v
[LengthFieldBasedFrameDecoder]  inbound: TCP bytes → payload ByteBuf
  |
  v
[StringDecoder]                 inbound: payload ByteBuf → String
  |
  v
[LengthFieldPrepender]          outbound: payload ByteBuf → framed ByteBuf
  |
  v
[StringEncoder]                 outbound: String → payload ByteBuf
  |
  v
[ProtocolHandler]               inbound: handle String, writeAndFlush(response)
  |
  v
TAIL
```

**Inbound** traverses from `HEAD` to `TAIL`, invoking matching inbound handlers; **outbound** walks backward from the operation call site toward `HEAD`, invoking matching outbound handlers.

When `ProtocolHandler` calls `ctx.writeAndFlush("PONG")`, the outbound event **starts from that handler's own context and walks backward**:

```mermaid
flowchart LR
    B["ProtocolHandler: String PONG"] --> E["StringEncoder: 50 4F 4E 47"]
    E --> L["LengthFieldPrepender: 00 00 00 04 + payload"]
    L --> T["HEAD / transport: write TCP bytes"]
```

This is why `StringEncoder` is added **before** `ProtocolHandler` in the pipeline declaration order. Placing `StringEncoder` after `ProtocolHandler` while calling `ctx.writeAndFlush(...)` from `ProtocolHandler` causes the outbound write to **bypass that encoder**.

Additionally:

- `ctx.writeAndFlush(...)` looks for outbound handlers starting **preceding the current context**.
- `ctx.channel().writeAndFlush(...)` starts from the **TAIL of the entire pipeline**.
- Be consistent with encoder placement and outbound call sites; understand traversal before reordering handlers.
- A `ChannelInboundHandler` does not automatically intercept outbound `write` calls and vice versa. `ChannelDuplexHandler` can handle both directions.

## 7. Complete Example: Netty TCP Server with 3 Responsibility Layers

The Java/Netty **4.x** example below implements the protocol defined in Section 4. Place everything in `LengthPrefixedProtocolServer.java`. The project needs Netty 4.x dependencies and a compatible Java version.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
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

import java.nio.charset.StandardCharsets;

public final class LengthPrefixedProtocolServer {
    private static final int PORT = 9000;
    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;

    public static void main(String[] args) throws InterruptedException {
        // 1) TRANSPORT: TCP server and EventLoops.
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024))
                .childHandler(new ProtocolPipelineInitializer());

            Channel server = bootstrap.bind(PORT).sync().channel();
            System.out.println("Listening on TCP port " + PORT);
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    // 2) CODEC: builds an independent pipeline for each child SocketChannel.
    private static final class ProtocolPipelineInitializer
            extends ChannelInitializer<SocketChannel> {

        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline()
                .addLast("frameDecoder",
                    new LengthFieldBasedFrameDecoder(
                        MAX_PAYLOAD_BYTES + 4, 0, 4, 0, 4))
                .addLast("messageDecoder",
                    new StringDecoder(StandardCharsets.UTF_8))
                .addLast("frameEncoder",
                    new LengthFieldPrepender(4))
                .addLast("messageEncoder",
                    new StringEncoder(StandardCharsets.UTF_8))
                .addLast("protocol",
                    new ProtocolHandler());
        }
    }

    // 3) PROTOCOL LOGIC: handles only complete decoded messages.
    public static final class ProtocolHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String command) {
            final String response;

            if (command.equals("PING")) {
                response = "PONG";
            } else if (command.startsWith("ECHO ")) {
                response = command.substring("ECHO ".length());
            } else {
                response = "ERR unknown_command";
            }

            ctx.writeAndFlush(response)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // In production, use a logger and structured error handling.
            cause.printStackTrace();
            ctx.close();
        }
    }
}
```

### Reading the Code by Responsibility

**Transport:**

- `ServerBootstrap` opens the TCP server; boss accepts connections, workers serve child channels.
- `NioServerSocketChannel` is the server socket; `SocketChannel` in `ChannelInitializer` represents **one** incoming client connection.
- `SO_BACKLOG` relates to the OS accept queue on the server; `TCP_NODELAY` applies to child sockets. These are socket options and do not define the message protocol.
- `bind(...).sync()` and `closeFuture().sync()` sit in `main`, never inside EventLoop callbacks. Never call `sync()`/`await()` inside a handler to wait on that Channel's own writes.
- The `finally` block shuts down the EventLoop groups when the server exits.

**Codec:**

- `LengthFieldBasedFrameDecoder` reassembles TCP fragments and strips the 4-byte length from inbound frames, emitting payload `ByteBuf` instances.
- `StringDecoder` converts payload `ByteBuf` to UTF-8 `String`.
- `StringEncoder` converts reply `String` to UTF-8 bytes.
- `LengthFieldPrepender` prepends the 4-byte length of the **encoded payload** before going to the socket.
- The codec has zero knowledge of what `PING` means.

**Protocol handler:**

- `SimpleChannelInboundHandler<String>` receives only decoded strings.
- `channelRead0` interprets the command and constructs a `String` response.
- `ctx.writeAndFlush(...)` sends the outbound response back through the two encoders preceding the handler.
- `ChannelFutureListener.CLOSE_ON_FAILURE` handles write failures by closing the Channel.
- `exceptionCaught` closes the connection when an error reaches the handler. A production application should classify protocol, I/O, security, and timeout errors and emit metrics per policy.

**Why bound frame size?** Because a client can send a header declaring an enormous payload or trickle bytes very slowly. `MAX_PAYLOAD_BYTES` prevents buffering a single frame past the limit; idle timeouts, connection limits, queue caps, rate limits, and resource quotas are still required at other layers. `WriteBufferWaterMark` only signals writability; it does not stop producers automatically.

### Tracing a PING Request

```text
Client writes:  00 00 00 04 50 49 4E 47

Kernel TCP receive buffer (server)
        ↓
NioSocketChannel / worker EventLoop reads bytes
        ↓
LengthFieldBasedFrameDecoder → ByteBuf("PING")
        ↓
StringDecoder → String("PING")
        ↓
ProtocolHandler → response String("PONG")
        ↓ (ctx.writeAndFlush)
StringEncoder → ByteBuf(50 4F 4E 47)
        ↓
LengthFieldPrepender → ByteBuf(00 00 00 04 50 4F 4E 47)
        ↓
Netty outbound / kernel TCP send buffer / network
        ↓
Client receives one frame: length 4, payload "PONG"
```

Do not assume there is exactly one server `read` or one TCP packet for the entire frame: that is a kernel/transport detail outside the protocol contract.

### Self-Testing Client in Another Language

A TCP client interacting with this server can follow this algorithm:

```text
send_message(s):
    payload = encode_utf8(s)
    assert len(payload) <= 65536
    send_all(to_uint32_big_endian(len(payload)) + payload)

receive_message():
    header = read_exactly(4)
    length = uint32_big_endian(header)
    assert 0 <= length <= 65536
    payload = read_exactly(length)
    return decode_utf8(payload)
```

Here `send_all` and `read_exactly` must handle partial writes/reads and EOF; calling `recv(4)` once **does not guarantee** reading four bytes. The test client should close connections and free resources cleanly when finished.

## 8. What Changes When Swapping Codecs or Transports?

### Switching Wire Protocol to Text Lines

Suppose clients send `PING\n` instead of a 4-byte header:

- Inbound: replace `LengthFieldBasedFrameDecoder` with `LineBasedFrameDecoder(maxLength)`.
- Outbound: replace `LengthFieldPrepender` with an encoder/logic appending `\n` per protocol.
- `StringDecoder` and the `PING`/`ECHO` handling logic stay nearly untouched.
- Codec tests must be updated for the new boundaries.

**Never** switch the inbound decoder to `LineBasedFrameDecoder` while forgetting to update the outbound encoder; the two endpoints would speak incompatible formats.

### Switching from Java NIO TCP to Native epoll/kqueue

Most of the `ChannelPipeline`/`ProtocolHandler` can stay intact because the new transport still provides a **TCP byte stream**. However, configure the matching native `EventLoopGroup`/`ServerSocketChannel`, verify native library availability, and benchmark on the target OS. Never mix NIO groups with incompatible native channel types.

### Moving to UDP

UDP already has transport-level **datagram** boundaries, typically using `DatagramChannel` with `DatagramPacket` and source/destination addresses. There is no accepted child TCP `SocketChannel` per client, nor a TCP byte stream to feed directly into `LengthFieldBasedFrameDecoder`.

Command semantics like `PING → PONG` can still be reused, but:

- Transport layer must send/receive datagrams and endpoint addresses.
- Codecs extract payloads from `DatagramPacket`; TCP length-prefixing may be unnecessary.
- Application protocol must handle datagram size limits, packet loss, duplication, reordering, and request IDs/timeouts/retries if reliability is required.

**Reusing business semantics does not mean reusing the exact same transport/codec pipeline.**

## 9. Where Does TLS Fit in the Architecture?

TLS is a **communication protection layer** sitting between the TCP transport and application protocol codecs. In a Netty server, `SslHandler` is typically added at the start of each TCP child Channel's pipeline so that:

```text
Inbound:
TCP encrypted bytes → SslHandler (TLS decryption)
                   → Frame decoder → Message decoder → Logic

Outbound:
Logic → Message encoder → Frame encoder
      → SslHandler (TLS encryption) → TCP socket
```

`SslHandler` does not interpret `PING` or `ECHO`. It manages the handshake, TLS record encryption/decryption, and TLS session state. Real deployments require configuring `SslContext`, certificates/keys, peer verification policies when needed, and handling handshake failures; merely adding a handler named `SslHandler` is not enough.

**Two important constraints:**

1. Application byte count differs from transport byte count because TLS adds overhead and splits records.
2. Never allow handlers to process plaintext as if the handshake succeeded when the protocol requires authenticated sessions first. Handle handshake errors and close connections per policy.

If multiple protocols are negotiated over TLS, ALPN and dynamic pipeline adjustment based on the negotiated protocol may be needed. That is a protocol-level decision beyond the unencrypted TCP example above.

## 10. ByteBuf and Data Ownership Across Layers

`ByteBuf` is Netty's key binary buffer type with read/write indices, pooled/direct memory support, and typically **reference counting**. Clean architecture means every layer knows **when it still owns the data**.

In the example pipeline:

1. Transport supplies inbound bytes via `ByteBuf`.
2. `LengthFieldBasedFrameDecoder` accumulates/slices frames; `StringDecoder` consumes the payload `ByteBuf` and produces a `String`. Codecs release buffers they consume per handler contracts.
3. `ProtocolHandler` receives only `String`, so it holds no reference to inbound `ByteBuf` objects.
4. `StringEncoder` creates outbound buffers and `LengthFieldPrepender` wraps frames; Netty manages buffers handed over to `write`.

For custom handlers, adhere to these rules:

| Scenario | Ownership Rule |
| --- | --- |
| Handler receives `ByteBuf`, **consumes** it, does not forward | Release once finished, e.g. via `ReferenceCountUtil.release(msg)` |
| Handler calls `ctx.fireChannelRead(msg)` | Transfers responsibility to the next handler; do not release early |
| `SimpleChannelInboundHandler<ByteBuf>` with default `autoRelease=true` | Avoid releasing again; do not keep buffer past callback without `retain`/copy |
| Holding buffer for async processing | Use `retain()` and balance with `release()`, or copy into independent data |
| Using `slice()`/`duplicate()` | Usually share backing memory/ref count; do not assume independent ownership |
| Encoder allocates `ByteBuf` and passes ownership to Netty | Do not manually release after write once Netty takes ownership; handle synchronous failure paths separately |

Example handler consuming `ByteBuf` locally:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (!(msg instanceof ByteBuf)) {
        ctx.fireChannelRead(msg);
        return;
    }

    try {
        ByteBuf bytes = (ByteBuf) msg;
        inspect(bytes); // Process synchronously without holding ByteBuf past callback.
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
```

This snippet needs `import io.netty.buffer.ByteBuf` and `import io.netty.util.ReferenceCountUtil`, plus an application-defined `inspect(ByteBuf)`. Do not manually release inside `SimpleChannelInboundHandler<ByteBuf>` when default auto-release is active.

**ByteBuf leaks** can raise direct memory even when Java heap stays flat. **Double releases** or keeping buffers past auto-release cause errors accessing freed resources. Separating ownership cleanly between decoders and business logic simplifies preventing these bugs.

## 11. Backpressure: When Codecs and Logic Produce Faster Than Transport Can Send

Transport writes can slow down due to slow-reading peers, TCP windows, network congestion, or temporarily non-writable sockets. If handlers continuously generate replies, Netty's outbound buffer and application queues can grow.

Common signals:

- `Channel.isWritable()`: Channel writability status per Netty's mechanism, including outbound watermarks and related writability bits; **not a peer ACK**.
- `ChannelOption.WRITE_BUFFER_WATER_MARK`: high/low watermark pair for pending outbound bytes in Netty.
- `channelWritabilityChanged(...)`: event fired when writable state changes.
- `ChannelFuture` of `writeAndFlush(...)`: reports transport write success/failure, **not proof that the peer application received/processed it**.
- `ChannelOption.AUTO_READ`: controls Netty automatic reads when applying upstream backpressure policies; requires a clear resume mechanism.

Example strategy for a producer supporting pause/resume:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        producer.resumeLimitedBatch();
    } else {
        producer.pause();
    }
    ctx.fireChannelWritabilityChanged();
}
```

This is **pseudocode**; `producer` must be defined by the application. Calling `pause` only works if the producer actually stops generating/sending data. Adding watermarks to the bootstrap **does not automatically bound** queues outside Netty. Once writable again, emit only a bounded batch per turn so the EventLoop is not tied up in a long loop.

### Never Run Blocking Business I/O on the EventLoop

A handler may call a database, HTTP client, filesystem, or business service. If that call blocks, the Netty EventLoop is stalled, affecting multiple Channels.

Two common choices:

1. Prefer genuinely asynchronous clients/services; handle results in resource-bounded callbacks.
2. If no async API exists, offload blocking tasks to a dedicated executor with bounded threads and queues. Dispatch Channel operations back to its EventLoop when needed to preserve state/ordering.

Conceptual example (not a standalone runnable program):

```java
CompletableFuture
    .supplyAsync(() -> blockingService.process(request), businessExecutor)
    .whenComplete((result, error) -> ctx.executor().execute(() -> {
        if (!ctx.channel().isActive()) {
            return;
        }
        if (error != null) {
            ctx.close();
        } else {
            ctx.writeAndFlush(result);
        }
    }));
```

`blockingService`, `businessExecutor`, `request`, and `result` must be provided by the application. Avoid unbounded queues, preserve request/response ordering when required by the protocol, and never pass an auto-released `ByteBuf` to another thread without proper copy or retain.

## 12. Testing Codecs and Logic Independently with EmbeddedChannel

`EmbeddedChannel` runs a pipeline in memory to test framing, decoding, handler logic, and reply encoding **without opening a real TCP socket**. Using the Section 7 example, you can verify a `PING` frame split across two reads produces **exactly one** `PONG` reply.

Java example with Netty 4.x and JUnit Jupiter:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class LengthPrefixedProtocolServerTest {
    @Test
    void fragmentedPingBecomesOnePongFrame() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                64 * 1024 + 4, 0, 4, 0, 4),
            new StringDecoder(StandardCharsets.UTF_8),
            new LengthFieldPrepender(4),
            new StringEncoder(StandardCharsets.UTF_8),
            new LengthPrefixedProtocolServer.ProtocolHandler()
        );

        try {
            // Only the first 2 bytes of the length field.
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[]{0, 0}));
            assertNull(ch.readOutbound());

            // Remaining 2 length bytes + 4-byte "PING" payload.
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[]{0, 4, 'P', 'I', 'N', 'G'}));

            ByteBuf response = ch.readOutbound();
            assertNotNull(response);
            try {
                assertEquals(4, response.readInt());
                assertEquals("PONG", response.toString(
                    response.readerIndex(),
                    response.readableBytes(),
                    StandardCharsets.UTF_8));
            } finally {
                response.release();
            }

            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

This test highlights three points:

1. The frame decoder emits nothing while the length header is incomplete.
2. Once sufficient bytes arrive, `StringDecoder` and the business handler run once for `PING`.
3. Outbound traverses both `StringEncoder` and `LengthFieldPrepender`, producing a **4-byte length header** and `PONG` payload.

**Managing ByteBuf in tests:** `writeInbound` hands the buffer over to the pipeline; when `readOutbound` returns a `ByteBuf`, the test is responsible for releasing it. `finishAndReleaseAll()` cleans up remaining items inside `EmbeddedChannel` afterward.

### What Additional Cases Should Be Tested?

| Category | Recommended Tests | Layer Tested |
| --- | --- | --- |
| Fragmentation | Header split across 2–3 chunks; body split across multiple chunks | Frame decoder |
| Coalescing | Two frames back-to-back in a single `ByteBuf` | Frame decoder and handler |
| Bad framing | Length exceeding 64 KiB, invalid header, EOF mid-frame | Decoder, exception policy |
| Messages | `PING`, `ECHO xin chào`, `ECHO `, unsupported command | Protocol handler |
| Charset | Multi-byte Unicode strings; invalid UTF-8 if rejection policy applies | Message codec |
| Outbound | Reading 4-byte header and decoding payload | `StringEncoder` + `LengthFieldPrepender` |
| Ownership | No buffer leaks on success or failure paths | Decoder/handler |
| Async | Handler invokes async service, client disconnects before result returns | Protocol handler, lifecycle |

`EmbeddedChannel` **does not verify** how real TCP fragments packets, kernel socket writability, epoll/kqueue behavior, live TLS handshakes over the network, or slow-peer backpressure. Those require integration tests using real clients/servers.

## 13. Integration Testing and Production Observability

When running a real TCP server, test at least:

1. **Compatible client:** sends length-prefixed requests and reads responses with `read_exactly`; verifies both sides agree on big-endian, byte-based lengths, and charset.
2. **Disconnects:** client disconnects mid-header/mid-body; server cleans up sessions without leaking resources.
3. **Malformed frames:** client declares an oversized length; server avoids unbounded buffer allocation and applies error policy.
4. **Slow client:** slow-reading client; measure pending outbound bytes, `isWritable()`, latency, and connection count to verify producers are throttled.
5. **Multiple clients:** never share handlers with mutable state fields across Channels without thread-safe design.
6. **TLS:** when TLS is enabled, verify handshakes, certificates, pipeline ordering, and application frames after TLS establishment.
7. **Performance:** measure throughput, p95/p99 latency, heap/direct memory, queue lengths, EventLoop task lag, and decode/encode errors.

When diagnosing an incident, ask questions layer by layer. For example:

| Symptom | Where to Check First |
| --- | --- |
| Client fails to connect | Transport: listen/bind, socket, port, backlog, firewall/TLS |
| Connected, yet no messages reach the handler | Codec: incomplete frame, wrong length, decoder order, charset |
| Command decoded properly yet wrong reply | Protocol logic: parsing, validation, session state, business rules |
| Server writes `String` yet client sees wire format error | Outbound encoder: missing `StringEncoder`/`LengthFieldPrepender` or wrong order |
| RAM/direct memory grows | `ByteBuf` ownership, frame limits, app queues, outbound backlog |
| Multiple connections slow together | Blocking handler, EventLoop saturation, downstream service, backpressure |
| `EmbeddedChannel` PASS yet real client fails | OS/TCP/TLS/transport differences, concurrency, or socket I/O |

A single fault can span layers: a client sending a wrong header can leave the codec waiting indefinitely while business logic sees "no commands arriving." The first diagnostic step is confirming **whether bytes actually arrived at the Channel**, then **whether a frame completed**, and finally **whether business logic processed the message accurately**.

## 14. Common Mistakes

| Mistake | Why It Is Wrong | Remedy |
| --- | --- | --- |
| Treating one `channelRead` as one TCP request | TCP does not preserve message boundaries | Pick explicit framing and a bounded decoder |
| Treating `Channel` as a business layer | Channel models I/O transport, unaware of commands | Use separate handlers/DTOs/services |
| Calling databases inside `ByteToMessageDecoder` | Codecs should only parse and validate format | Call services in logic handlers and offload/use async when needed |
| Placing `StringEncoder` after the business handler while calling `ctx.writeAndFlush(String)` | Outbound walks backward from context, skipping encoders placed after it | Place encoders before the context issuing writes |
| Using `payload.length()` for length headers | Character count can differ from UTF-8 byte count | Compute length after encoding |
| No frame length limit | Faulty/malicious clients can exhaust memory | Max frame size, timeouts, rate limits, connection limits |
| Using a `ByteBuf` and forwarding after release | `ByteBuf` may no longer be valid | Define explicit ownership |
| Sharing a mutable stateful handler without synchronization | Mixes state across connections | Per-Channel instances, channel attributes, or proper synchronization |
| Assuming `writeAndFlush` success means the peer processed it | Write future does not equal application-layer ACK | Design ACKs/request IDs if required |
| Seeing `isWritable() == false` yet producing endlessly | Netty watermarks only provide a signal | Pause producers, bound queues and batches |
| Treating `EmbeddedChannel` as a kernel TCP test | `EmbeddedChannel` runs logic in memory only | Add integration tests with real sockets |

## 15. Self-Practice Exercises

### Exercise 1 — Tracing a Message Path

Given the frame `00 00 00 04 50 49 4E 47`, write down the exact value/data type at each step:

1. TCP transport delivers data to the decoder.
2. What frame does `LengthFieldBasedFrameDecoder` extract?
3. What object does `StringDecoder` pass to the protocol handler?
4. What reply message does the protocol handler send?
5. What byte sequence do `StringEncoder` and `LengthFieldPrepender` produce?

Explain why the result remains identical if TCP splits those bytes across three reads.

### Exercise 2 — Swapping the Protocol While Keeping Business Logic

Replace length-prefixing with a newline-delimited protocol. Identify which handlers/encoders must change and which can stay. Write a test sending two lines inside a single `ByteBuf`. Note that the `\n` delimiter must appear in **both directions**.

### Exercise 3 — Adding Version and Request ID

Design messages `REQUEST <id> <command>` and responses `RESPONSE <id> <result>`. Specify:

- Are version and request ID parsed in the codec or the protocol handler?
- With multiple requests processing asynchronously, how are responses matched to the right ID?
- If response ordering must be preserved, what extra mechanism is required?
- If a client sends a valid frame for an unauthorized command, which layer returns the error?

### Review Questions

1. How do transport and codec differ in responsibility?
2. Why should `LengthFieldBasedFrameDecoder` not invoke business services?
3. When calling `ctx.writeAndFlush("PONG")` in the last handler, why must `StringEncoder` precede it?
4. Why must a length prefix count bytes rather than Java `String.length()`?
5. Which components change when moving from NIO TCP to UDP?
6. Why does TLS precede the application frame decoder on the inbound path?
7. What does `SimpleChannelInboundHandler<ByteBuf>` do by default with reference-counted messages?
8. Does Netty backpressure automatically stop application queues?
9. Why is `EmbeddedChannel` great for testing codecs yet insufficient to prove network integration?
10. How can you distinguish transport, framing, and business errors in practice?

## 16. Key Takeaways

**Transport** moves bytes between the application and the network via `Channel`/`EventLoop`. **Codec** establishes frame boundaries and converts between bytes and typed messages. **Application protocol logic** enforces semantics, authorization, state, and replies. Netty connects these responsibilities through **`ChannelPipeline`**, where inbound and outbound travel in opposite directions. Cleanly separating these three layers enables reuse, independent testing, and scaling asynchronous clients/servers; running reliably also demands capping frame sizes, guarding `ByteBuf` ownership, enforcing backpressure, ordering TLS properly, and never blocking the EventLoop.

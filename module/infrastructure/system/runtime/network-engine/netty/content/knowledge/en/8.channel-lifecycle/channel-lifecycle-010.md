# Half-Closure and Handling Ended Input

In the **Channel and Lifecycle** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module, a TCP connection can **stop transmitting data in one direction while continuing to transmit in the other**. That phenomenon is called **TCP half-close** (*half-closure*). When writing asynchronous clients/servers with Netty, you must distinguish **input has ended** from **the entire Channel has closed**: these two situations do not mean the same thing and should not be handled with the same callback.

For example, a client sends an entire dataset, signals that it will send no more bytes, yet **still wants to wait for the server to compute and return a result**. TCP supports this workflow by closing only the send direction. The server can receive notice that input ended, finish processing already-read data, write the reply, and only close the connection entirely after sending finishes.

This lesson focuses on `ChannelOption.ALLOW_HALF_CLOSURE`, `ChannelInputShutdownEvent`, TCP FIN, inbound/outbound processing order, Java/Netty 4.x examples, and deadline and resource management. Principles regarding `EventLoop`, `ChannelPipeline`, codecs, `ByteBuf`, reference counting, backpressure, TLS, and `EmbeddedChannel` continue to apply when using half-close.

## 1. Learning Objectives

After studying, you can:

1. Explain the difference between **closing the send direction**, **closing the receive direction**, and **closing the entire TCP connection**.
2. Describe the relationship between TCP FIN, Java EOF, and Netty's `ChannelInputShutdownEvent`.
3. Know why Netty typically closes the Channel upon encountering EOF when half-closure is **not enabled**.
4. Configure `ALLOW_HALF_CLOSURE` properly on accepted child Channels, listen for the input-ended event, and send a reply after receiving FIN.
5. Distinguish `channelReadComplete`, `channelInactive`, `isActive`, and input-shutdown events.
6. Design framing, timeouts, quotas, backpressure, and `ByteBuf` release for data sessions terminated by EOF.
7. Test half-close with real TCP sockets; understand the limits of testing handlers with `EmbeddedChannel`.

## 2. TCP Has Two Independent Data Directions

TCP is a **full-duplex** connection: both sides can send and receive data concurrently. One side can stop **sending** without stopping **receiving**. In classic Java, `Socket.shutdownOutput()` closes the send direction; `Socket.shutdownInput()` closes the receive direction; and `Socket.close()` closes the entire socket.

Suppose a client finished sending its complete request:

```mermaid
sequenceDiagram
    participant C as TCP Client
    participant S as Netty TCP Server
    C->>S: Request data (multiple chunks)
    C->>S: TCP FIN (no more sending)
    Note over C: Client's send direction is closed
    Note over S: Input from client to server ended
    S->>S: Process received data
    S-->>C: Response
    S-->>C: FIN / close send direction
    Note over C: Client reads response then hits EOF
```

**FIN only signals the end of the byte stream in one direction.** If the client sends FIN to the server, the **client -> server** direction ends; the **server -> client** direction can still transmit data. FIN is ordered within the TCP byte stream, so the receiver only observes the end of the data stream after reading all bytes sent prior to FIN.

| Client action | Client -> server direction | Server -> client direction | Typical outcome |
| --- | --- | --- | --- |
| Client stays normally connected | Can send | Can receive | Bidirectional communication |
| Client calls `shutdownOutput()` | Sends no more application bytes | Can still receive | Server sees EOF on read side, can keep replying |
| Client calls `shutdownInput()` | Can still send | Client stops reading at application level | Does not signal the server that client finished sending |
| Client calls `close()` | Terminated | Terminated | Entire client socket closes; can no longer wait for response |
| Connection reset / error | Unreliable | Unreliable | May receive exception/reset rather than graceful EOF |

**Distinguishing FIN from RST:** FIN expresses an orderly end of the byte stream in the send direction; TCP RST indicates the connection was reset. In Java, reading after FIN usually returns `-1` once all data is consumed; a reset can throw `IOException`/`SocketException`. Never treat every IOException as "the client finished sending a valid request."

### 2.1. Half-Close Is a TCP-Layer State, Not a Rule for Every Protocol

TCP supports half-close, yet some application protocols or libraries choose to close the whole connection upon seeing EOF. For instance, HTTP/1.1 typically determines body boundaries via `Content-Length` or chunked framing; WebSocket has a protocol-level closing handshake; TLS uses a security-session closing mechanism such as `close_notify`. **Do not automatically use TCP FIN as the end marker for every HTTP request or TLS session.**

Half-close is useful when designing **custom TCP protocols** where the sender may declare "all input has been sent" and the receiver responds afterward. This scenario must be explicitly specified in the protocol contract.

## 3. EOF, Input Shutdown, and Closing the Entire Channel in Netty

When reading a TCP socket, Netty can encounter **EOF** after the peer sent FIN and all preceding bytes have been consumed. How Netty reacts depends on the Channel's configuration.

### 3.1. Default Behavior: Fully Closing the Channel

In standard Netty 4.x socket transports, if `ALLOW_HALF_CLOSURE` is **not enabled**, upon receiving EOF from the peer, Netty typically closes the Channel. The pipeline can receive `channelInactive()` followed by the corresponding deregistration event. Applications should not depend on an opportunity to write new responses **after** EOF under this configuration.

```text
Client sends FIN
    ↓
Netty reads to EOF
    ↓
ALLOW_HALF_CLOSURE = false
    ↓
Netty closes Channel
    ↓
channelInactive / session cleanup
```

This behavior suits many applications that treat EOF as the end of the entire session with no more data to send. However, if a protocol requires "finish sending request, then wait for response," closing the entire Channel prematurely can forfeit the chance to reply.

### 3.2. Enabling Half-Close: Stop Only Input

Enable the option on **accepted TCP child Channels**:

```java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childOption(ChannelOption.ALLOW_HALF_CLOSURE, true)
    .childHandler(childInitializer);
```

This is an illustrative configuration snippet; `bossGroup`, `workerGroup`, and `childInitializer` are created in the complete example below.

When the child socket's input shuts down, Netty can emit **`ChannelInputShutdownEvent.INSTANCE`** into the pipeline via `userEventTriggered(...)` instead of closing the whole Channel immediately. Output remains usable to return data. The application must actively decide when to send the final response, close the write side, or close the whole connection.

```mermaid
flowchart TD
    A["TCP child Channel active"] --> B{"Netty reads EOF?"}
    B -->|No| C["channelRead, codec, business handler"]
    C --> A
    B -->|Yes| D{"ALLOW_HALF_CLOSURE?"}
    D -->|false| E["Close Channel<br/>channelInactive"]
    D -->|true| F["Input shutdown<br/>ChannelInputShutdownEvent"]
    F --> G["No more new input expected<br/>can still send outbound"]
    G --> H["Finish processing and reply"]
    H --> I["Close output or close whole Channel"]
```

**Important note:** `ALLOW_HALF_CLOSURE` belongs to **accepted socket Channels**, so in `ServerBootstrap` use `childOption(...)`, not just `option(...)` on the parent `NioServerSocketChannel`. On a TCP client using `Bootstrap`, the option is applied to the client Channel itself via `option(...)`.

Depending on transport, OS, and error conditions, not every disconnection turns cleanly into an input-shutdown event. If the socket resets or closes with an error, execution may enter `exceptionCaught`/`channelInactive` instead of the half-close path.

### 3.3. Which Event Represents What?

| Signal | Meaning | Is it input EOF? |
| --- | --- | --- |
| `channelRead(msg)` | Pipeline received a message or codec-processed fragment | **No** |
| `channelReadComplete()` | Completed one read pass on the Channel | **No**; peer can keep sending |
| `ChannelInputShutdownEvent` | Netty reports the Channel's input direction shut down | **Can be the EOF handling signal** when half-closure is enabled |
| `channelInactive()` | Channel is no longer active | **Not equivalent** to closing just half the connection |
| `channelUnregistered()` | Channel is no longer registered on an EventLoop | **No** |
| `writeAndFlush` `ChannelFuture` | Result of an asynchronous write operation | **No**; does not confirm peer processing |
| `SslHandshakeCompletionEvent` | Result of TLS handshake | **No**; a separate security-layer event |

With half-closure, input has stopped yet the Channel may remain `isOpen() == true` and `isActive() == true` depending on implementation. Thus **never use `isActive()` alone to decide "can we still read more?"** To query per-direction state on a half-close-capable Channel, Netty provides `DuplexChannel` APIs such as `isInputShutdown()` and `isOutputShutdown()`. In business logic, an "EOF received" flag updated by the proper event is also frequently helpful.

## 4. Designing a Protocol Whose Input Ends with EOF

Two boundary layers must be distinguished:

1. **Message boundary**: where does a single request or frame end? Can use length-prefix or newline.
2. **Whole-session input boundary**: will the client send any more messages? FIN can be defined as terminating the request sequence.

Simple protocol example:

```text
Client sends:
  apple\n
  banana\n
  cherry\n
  TCP FIN

Server sends:
  echo: apple\n
  echo: banana\n
  echo: cherry\n
  total=3\n
  (closes connection)
```

In the example, each newline marks the **end of one frame**, while FIN marks **no more frames**. The server can echo each line as it arrives, then send the summary `total=3` when seeing EOF. If the client sends an incomplete line lacking a newline and then sends FIN, the server must have an explicit policy: reject the unterminated frame, or specify that the last line may terminate on EOF with a special codec.

Do not assume `LineBasedFrameDecoder` automatically emits whatever remains in the buffer as a valid frame on EOF. If the protocol must handle trailing partial data, design an appropriate decoder and `decodeLast`/EOF handling, or pick framing whose terminal state can be checked cleanly.

### 4.1. Why Not Rely on `channelReadComplete`?

One TCP read can receive a partial frame or multiple frames. `channelReadComplete()` only reflects a **read batch**, not that the other side closed its send direction. The client might continue sending seconds later, so finalizing requests inside `channelReadComplete` risks processing incomplete input.

Conversely, an EOF event indicates the sender signaled the end of its corresponding data stream. However, EOF **does not replace** verifying frame integrity: the server must ensure no partial frames or stray trailing bytes violating the protocol remain.

## 5. Netty 4.x Example: Echo Then Summarize After Input Shutdown

The program below is a **TCP server** using Java NIO, binding only `127.0.0.1:9094`. Each client gets a pipeline with a line-based frame decoder, UTF-8 decoder/encoder, and a handler holding a per-session counter. Enabling `ALLOW_HALF_CLOSURE` ensures that when the client sends FIN, the server **does not close the Channel immediately**, instead sending a summary line and proactively closing after the write completes.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.ChannelInputShutdownEvent;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class HalfCloseEchoServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                // Important: applies to accepted TCP child sockets.
                .childOption(ChannelOption.ALLOW_HALF_CLOSURE, true)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame", new LineBasedFrameDecoder(4096))
                            .addLast("decode", new StringDecoder(
                                StandardCharsets.UTF_8))
                            .addLast("encode", new StringEncoder(
                                StandardCharsets.UTF_8))
                            .addLast("session", new SessionHandler());
                    }
                })
                .bind("127.0.0.1", 9094)
                .sync()      // Called on main thread, not EventLoop.
                .channel();

            System.out.println("Listening on 127.0.0.1:9094");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class SessionHandler
            extends SimpleChannelInboundHandler<String> {
        private int receivedLines;
        private boolean inputEnded;

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String line) {
            if (inputEnded) {
                // Guard logic against unexpected data after EOF.
                return;
            }

            receivedLines++;
            ctx.writeAndFlush("echo: " + line + "\n")
                .addListener(
                    ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
        }

        @Override
        public void userEventTriggered(
                ChannelHandlerContext ctx, Object event)
                throws Exception {
            if (event == ChannelInputShutdownEvent.INSTANCE) {
                if (inputEnded) {
                    return; // Guard against duplicate event handling.
                }

                inputEnded = true;
                System.out.println("Input ended for " + ctx.channel().id());

                // Input is finished, yet outbound response path stays usable.
                ctx.writeAndFlush("total=" + receivedLines + "\n")
                    .addListener(ChannelFutureListener.CLOSE);
                return;
            }

            super.userEventTriggered(ctx, event);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            System.out.println("Fully inactive: " + ctx.channel().id());
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Connection error: " + cause);
            ctx.close();
        }
    }
}
```

**Reading the code by key points:**

1. `.childOption(ChannelOption.ALLOW_HALF_CLOSURE, true)` enables half-close on accepted TCP sockets. The parent ServerChannel solely listens/accepts.
2. `LineBasedFrameDecoder(4096)` limits logical line length; `StringDecoder`/`StringEncoder` handle UTF-8 conversion. The business handler receives `String` without operating directly on inbound `ByteBuf`s.
3. `channelRead0` runs once a valid frame arrives, increments the counter, and echoes it back.
4. `userEventTriggered` receives `ChannelInputShutdownEvent.INSTANCE` when Netty reports input shutdown. This is the point to **summarize all input**, distinct from `channelReadComplete`.
5. `ctx.writeAndFlush("total=...")` sends the final reply. `ChannelFutureListener.CLOSE` asks to close the Channel **after this write's future finishes**. Because writes are queued onto outbound in order on the same EventLoop, we avoid closing prematurely right inside the EOF callback.
6. `channelInactive` occurs when the connection ceases to be active, whereas the earlier input shutdown only terminated one direction of TCP. The two situations have distinct cleanup logic.

**Scope of the example:** The protocol is line-based TCP and assumes the client sends **complete, newline-terminated** lines before FIN. The code lacks total per-session line/byte caps, timeouts, authentication, TLS, retries, outbound throttling for slow-reading clients, and a policy for incomplete trailing frames. A production deployment must add those protections.

**Do not misunderstand completion:** `writeAndFlush`'s listener reports write status at the Netty layer; it does not prove the remote application read or recorded `total=...`. If business confirmation is required, define an application-protocol ACK before ending the session.

## 6. Java Client: Stop Sending Yet Continue Reading

To test **true half-close**, do not simply call `socket.close()` after sending the request: closing the whole socket prevents the client from reading responses. Use `shutdownOutput()` to end the send direction while keeping the receive direction open.

Client using standard Java, without needing Netty:

```java
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class HalfCloseClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9094)) {
            socket.setSoTimeout(5_000);

            OutputStream out = socket.getOutputStream();
            byte[] request = ("apple\n" + "banana\n" + "cherry\n")
                .getBytes(StandardCharsets.UTF_8);

            out.write(request);
            out.flush();

            // Send FIN on client -> server direction after written data.
            socket.shutdownOutput();

            // Server -> client direction can still receive data.
            InputStream in = socket.getInputStream();
            ByteArrayOutputStream response = new ByteArrayOutputStream();
            byte[] buffer = new byte[1024];

            int n;
            while ((n = in.read(buffer)) != -1) {
                response.write(buffer, 0, n);
            }

            System.out.print(response.toString(
                StandardCharsets.UTF_8.name()));
        }
    }
}
```

When server and client run normally, the output can be:

```text
echo: apple
echo: banana
echo: cherry
total=3
```

Echo replies may already have been written by the server before the client sent FIN; `shutdownOutput()` simply announces no further data on the send stream. Client `read()` terminates with `-1` once the server closes its send direction and all bytes preceding FIN are read.

`socket.setSoTimeout(5_000)` only bounds the wait time of **read operations** on the socket. It is not a total session deadline, a timeout on writes, or a guarantee the server finishes within 5 seconds from start. If the server hangs or fails to finish the response, the client may get `SocketTimeoutException` instead of EOF.

### 6.1. Why Use a Real Client Instead of Invoking Handlers Directly?

Half-close is behavior of **TCP sockets and the kernel**. `EmbeddedChannel` can test handler logic upon receiving a user event, yet cannot prove the OS sent FIN or that Netty transport translated it into the event properly. Integration testing with `Socket.shutdownOutput()` verifies the **path from FIN -> Netty input shutdown -> outbound response**.

In labs, you can observe using a text TCP client capable of sending EOF on the **send stream** while keeping the socket open for replies. Never assume all `nc` programs behave identically on Ctrl+D: behavior depends on the `nc` variant and stdin mode, making the Java client above a more controlled test.

## 7. Server Can Also Proactively Close Only Its Send Direction

Half-close is not only for clients. If a server wants to announce **no more responses will be sent** while still letting the client send data, the server can also close just its outbound direction using the corresponding API on duplex-capable Channels (`DuplexChannel`).

Conceptual example:

```java
// Illustrative snippet inside a TCP handler.
// Use only when Channel implements DuplexChannel and the protocol allows it.
DuplexChannel duplex = (DuplexChannel) ctx.channel();

ctx.writeAndFlush("last response\n").addListener(future -> {
    if (future.isSuccess()) {
        duplex.shutdownOutput().addListener(shutdown -> {
            if (!shutdown.isSuccess()) {
                ctx.close();
            }
        });
    } else {
        ctx.close();
    }
});
```

Import `io.netty.channel.socket.DuplexChannel` and build a complete lifecycle-handling policy. `shutdownOutput()` is an asynchronous operation in Netty, distinct from `Channel.close()` which closes the entire Channel. After the server closes its send direction, the client reads EOF while the server **can still receive** data per protocol design and socket state.

However, never apply half-close arbitrarily when a protocol dictates closing the full session, especially over TLS or HTTP/WebSocket. Continuing to read after closing outbound also requires deadlines and quotas to prevent holding resources indefinitely.

## 8. Channel States During Half-Close

The four states `open`, `registered`, `active`, and `writable` reflect different aspects of a Channel. **None of those flags alone tells you accurately whether input has ended.**

| Point in time | `isOpen()` | `isRegistered()` | `isActive()` | Input / Output |
| --- | --- | --- | --- | --- |
| TCP child just became active | Typically true | Typically true | Typically true | Both directions operating |
| After receiving FIN with half-close allowed | May remain true | Typically true | May remain true | Input shut down; output still active |
| While sending final reply | May remain true | Typically true | May remain true | No more input read; outbound still writing |
| After closing completely | False | Typically false | False | Channel no longer usable |

Values describe **typical scenarios** of a TCP Channel, not fixed snapshot guarantees across every transport, thread, and instant. `isWritable()` is omitted from the table because it also depends on **write buffers, watermarks, and flow control**: input shutting down does not automatically make outbound `unwritable`, and writable outbound does not guarantee unbounded writes.

### 8.1. Do Not Confuse Input Shutdown with Inactive

When `ALLOW_HALF_CLOSURE=true`, the following can happen:

```text
channelActive
    │
    ├── channelRead(frame 1)
    ├── channelRead(frame 2)
    │
    ├── userEventTriggered(ChannelInputShutdownEvent)
    │        │
    │        └── finish logic, writeAndFlush(response)
    │
    ├── close after final reply
    │
    ├── channelInactive
    └── channelUnregistered
```

This is a **common flow**, not an immutable callback order across all transports/versions. When exceptions, resets, early closes, or custom pipeline-altering handlers occur, callbacks may differ.

`channelReadComplete` may appear between read events; never substitute it for `ChannelInputShutdownEvent`. Also avoid writing a handler that only cleans up in `channelInactive` if the protocol must perform **summarization after EOF**.

### 8.2. What Must Handlers with Custom Executors Watch Out For?

In the default pipeline, `userEventTriggered` and `channelRead` of the same child Channel normally run on the Channel's EventLoop, so per-connection fields `inputEnded` and `receivedLines` can be updated sequentially.

If a handler is registered with a separate `EventExecutorGroup`, callbacks may execute on `ctx.executor()` instead of the I/O EventLoop. If external business threads also access the same state, designate a single **state-owning executor** or apply synchronization. Never assume "Channel state" is automatically thread-safe across all access paths.

## 9. Framing: EOF Cannot Rescue an Incomplete Frame

TCP does not preserve message boundaries; this is a common source of bugs in half-close protocols.

### 9.1. Length-Prefix Example

A protocol may use **4-byte length + N-byte payload**, repeated multiple times before FIN:

```text
[Length=5][hello][Length=5][world][FIN]
```

When FIN arrives, the server must determine:

- Was the full header read?
- If the header specifies N bytes, were all N bytes received?
- Are there leftover bytes not belonging to a valid frame?
- Did total frames/bytes exceed quota?

If FIN arrives mid-frame, that is a **truncated request**, never to be treated as a complete frame merely because the stream ended. Decoders may need to handle EOF via `decodeLast`, remaining-byte checks, and corresponding policies. Some built-in decoders raise errors; custom application logic must check explicitly. Never claim checking `channelInactive` alone catches every malformed frame.

### 9.2. Defining "End of Input" in the Protocol

Not every protocol should use EOF as the request completion marker:

| Protocol / scenario | Message boundary | Role of half-close |
| --- | --- | --- |
| Simple TCP line protocol | Newline | FIN can mark the end of the line sequence |
| Length-prefixed TCP | Length field | FIN is valid only when no partial frame remains |
| Single-stream byte upload to EOF | EOF per application contract | Client can call `shutdownOutput` and await result |
| HTTP/1.1 | `Content-Length`/chunked or corresponding RFC rules | Do not arbitrarily treat FIN as body completion |
| WebSocket | Frames and Close control frame | Never substitute TCP half-close for protocol close handshake |
| TLS | TLS records and `close_notify` | Requires security layer's own close rules |

Relying on EOF to determine request completion also carries the risk that a client never sends FIN. Therefore, the protocol must enforce **deadlines** and potentially limit total upload duration.

## 10. Timeouts, Backpressure, and Resource Limits

A server with half-close enabled can encounter two forms of resource retention:

1. **Client never ends input:** sends a little data and goes silent, or trickles bytes to evade read-idle timeouts.
2. **Server received FIN yet peer reads response very slowly:** outbound data piles up in the write buffer while the Channel stays open waiting to finish sending.

Recommended limits:

| Stage | Risk | Mitigation |
| --- | --- | --- |
| Before FIN | Client sends unbounded data | Total byte/frame quota, maximum frame size, rate limit |
| Before FIN | Client goes idle or "trickles" bytes | Read idle timeout **and** total session deadline |
| On input shutdown | Truncated request or trailing garbage | Validate decoder state and protocol constraints |
| After FIN, computing result | Slow business task | Processing deadline, bounded executor, cancellation |
| After FIN, writing | Slow-reading client, write buffer grows | `isWritable`, watermarks, outbound limits, and write timeout |
| On error / close | Tasks, timers, `ByteBuf`s held outside pipeline | Controlled cancellation, cleanup, balanced `retain()/release()` |

**Never block the EventLoop waiting for FIN:** Avoid `while (!inputEnded) Thread.sleep(...)` or `future.sync()` inside handlers. Input termination must be handled event-driven; if post-FIN processing is blocking/CPU-heavy, offload to a bounded business executor and return to the EventLoop to update state/write replies.

### 10.1. Writability Speaks Only to Outbound

While waiting to send replies, `ctx.channel().isWritable()` reflects the ability to accept more messages under Netty's rules, including write-buffer watermarks. If false, the application should **throttle or pause outbound production** rather than queueing responses unboundedly.

`channelWritabilityChanged` can help resume producers once buffer pressure drops. `setAutoRead(false)` only controls automatic inbound reads; **once input has already shut down**, disabling reads does nothing to solve a peer reading responses too slowly. Appropriate write timeouts and outbound quotas are what matter here.

### 10.2. ByteBuf and Reference Counting

The `SessionHandler` example uses `String`, so it does not manually release codec-processed inbound ByteBufs. Yet for handlers receiving `ByteBuf` directly, ownership is crucial:

- `SimpleChannelInboundHandler<ByteBuf>` normally auto-releases the inbound reference when `channelRead0` ends.
- To use a buffer **after** input shutdown and after earlier callbacks, copy the data or `retain()`/`release()` exactly once for the extra retained reference.
- When sending a buffer outbound, know whether ownership passed to the pipeline; never prematurely free a buffer Netty still needs to write.
- When the Channel closes, timers cancel, business tasks fail, or futures invalidate, still clean up all application-held buffers.

**Half-close does not automatically manage resources outside the pipeline.** It only keeps one transmission direction open; all application queues, scheduled tasks, and buffers still need clear lifecycles.

## 11. TLS and Closing Secure Sessions

Half-closure at TCP **does not mean** TLS terminated according to protocol. With TLS, the security layer uses `close_notify` and enforces rules on trailing data, closing order, and authenticating stream termination. Abruptly closing a TCP direction without adhering to TLS rules can make the receiver treat data as truncated.

If an upload-then-reply protocol must run over TLS, prefer an **application-level end marker** (length, terminating frame, `END` command, etc.) and proper TLS closure per `SslHandler`/runtime, rather than blindly applying TCP socket `shutdownOutput()`.

Things to verify include: whether TLS handshake completed before processing requests, what application-level body-end signal is used, whether `SslHandler` is positioned properly in the child pipeline, and whether session teardown has appropriate cleanup/timeouts.

## 12. Testing: EmbeddedChannel and Real TCP

### 12.1. Unit Testing EOF Logic with EmbeddedChannel

`EmbeddedChannel` is great for testing handlers when **an input-shutdown user event is fired**. It needs no TCP ports, so it is fast and deterministically tests:

1. Sending two inbound messages into `SessionHandler` and verifying two echoes.
2. Firing `ChannelInputShutdownEvent.INSTANCE` into the pipeline.
3. Verifying the handler writes `total=2` and requests closing the Channel after the final write.
4. Checking that the event does not re-increment the counter and all outbound `ByteBuf`s are released.

Test skeleton example:

```java
EmbeddedChannel ch = new EmbeddedChannel(
    new StringEncoder(StandardCharsets.UTF_8),
    new SessionHandler()
);

try {
    ch.writeInbound("one");
    ch.writeInbound("two");

    // Simulate the event emitted by transport after EOF.
    ch.pipeline().fireUserEventTriggered(
        ChannelInputShutdownEvent.INSTANCE);

    ch.runPendingTasks();

    // Read outbound ByteBufs, decode/assert "echo: one", "echo: two",
    // "total=2"; release each ByteBuf from readOutbound().
} finally {
    ch.finishAndReleaseAll();
}
```

This is an **illustrative skeleton**, assuming `SessionHandler` from the server example is accessible to the test, requiring Netty imports plus assertions and code to release retrieved `ByteBuf`s. This unit test does not verify actual FIN on sockets, transport timing, or reset behavior.

### 12.2. TCP Half-Close Integration Tests

Use a real loopback server and a client calling `shutdownOutput()`. Cases to include:

| Test case | Action | Expected result |
| --- | --- | --- |
| Client sends complete lines and FIN | Send `a\nb\n`, `shutdownOutput()`, keep reading | Server echoes both lines, sends `total=2`, then closes |
| Client closes whole socket | Send request then call `close()` | Do not expect client to read reply; server cleans up session |
| `ALLOW_HALF_CLOSURE` disabled | Keep default server settings | Do not expect post-EOF response from the same pipeline as half-close mode |
| Client never sends FIN | Send partial data then go silent | Idle/deadline policy ends session without hanging forever |
| Frame missing newline | Send `abc` then FIN | Detect/apply policy for incomplete frame; do not treat as success |
| Client reads response very slowly | Send valid data, half-close, then stall reads | Write buffer, quota, and write timeout remain controlled |
| Mid-stream reset | Client resets connection | Handle error/cleanup; do not expect input-shutdown event |
| TLS | Follow security protocol | Never rely solely on FIN as proof of valid TLS close |

In automated integration tests, bind port `0` and retrieve the actual local address to prevent port collisions; close all Channels/EventLoopGroups in `finally` and use timeouts so tests do not hang.

**Distinguishing evidence:** `EmbeddedChannel` unit tests prove the handler reacts properly when the event arrives; real-socket integration tests prove the transport/OS and Netty actually emit the event as expected.

## 13. Common Mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Using `close()` instead of `shutdownOutput()` on client | Client loses ability to keep reading responses | Close only the send direction and keep the input stream |
| Waiting for `channelInactive()` to summarize requests after FIN | With half-close, Channel may stay active; summary runs late or never | Handle `ChannelInputShutdownEvent` |
| Treating `channelReadComplete()` as EOF | Summarizing prematurely while client is still sending | Distinguish read batch from input shutdown |
| Not enabling `ALLOW_HALF_CLOSURE` on child Channel | Netty may close completely on EOF | Apply `childOption(...)` at the right level |
| Treating EOF as certification the final frame is valid | Accepts truncated data | Check framing/decoder state and policy |
| Checking only `isActive()` before reading | Does not reflect input-only shutdown | Track input-shutdown event/flag |
| Closing Channel right after `writeAndFlush` without awaiting result | May close before write completes | Use appropriate `ChannelFutureListener` |
| Allowing silent or trickling clients indefinitely | Ties up sockets, tasks, memory | Idle timeout, total deadline, byte/frame quota |
| Ignoring slow response-reading peers | Write buffer grows, memory pressure | Watermarks, `isWritable`, write timeout, data limits |
| Retaining inbound `ByteBuf` past callback without retain | Use-after-release / `IllegalReferenceCountException` | Copy or retain/release per ownership |
| Applying TCP half-close blindly under TLS | Can violate secure close protocol | Use application framing + TLS closure workflow |
| Doing blocking post-FIN work on EventLoop | Multiple connections lag together | Bounded offload, asynchronous callbacks |

## 14. Practice Exercises

**Exercise 1 — Compare Both Termination Modes.** Run `HalfCloseEchoServer` and `HalfCloseClient`. Log `channelRead0`, `ChannelInputShutdownEvent`, and `channelInactive`. Replace `shutdownOutput()` with `close()` in the client and explain the difference in receiving `total=3`.

**Exercise 2 — Toggle Half-Close.** Remove `childOption(ALLOW_HALF_CLOSURE, true)` from the test server. Record what happens when the client sends FIN. Why can `channelInactive` not replace "input finished yet reply still needs to be sent"?

**Exercise 3 — Partial Frame.** Modify the client to send `hello` **without a newline**, then FIN. Observe whether `LineBasedFrameDecoder` emits a complete application line. Build a decoder or policy returning "incomplete frame" instead of treating truncated data as success.

**Exercise 4 — Deadline.** Add limits on total bytes and maximum elapsed time from connection open to input shutdown. Test a client sending one byte every few seconds to evade idle timeout. Why is a total session deadline needed alongside read-idle timeout?

**Exercise 5 — Large Response.** After EOF, have the server produce a response large enough to expose a slow-reading peer. Monitor `isWritable()`, watermarks, and pending message counts. Design a bounded producer instead of dumping the entire output into the write buffer.

**Exercise 6 — Close Only Server Send Direction.** In a permitting protocol, send the final reply and call `DuplexChannel.shutdownOutput()` instead of closing completely. Write a test confirming the client receives EOF while the server can still process the open input direction per policy.

**Exercise 7 — Resource Management.** Offload post-FIN processing to a bounded business executor. Describe `ByteBuf` ownership, timeouts, cancellation on Channel closure, late-result handling, and outbound completion via listeners.

### Self-Check Questions

1. When a client calls `shutdownOutput()`, can it still read responses?
2. Does TCP FIN close one direction or the entire connection?
3. In Netty, which callback lets a handler distinguish "input ended" from "Channel inactive" when half-closure is enabled?
4. Why is `channelReadComplete()` not an EOF signal?
5. Why must `ALLOW_HALF_CLOSURE` on a TCP server be configured with `childOption(...)`?
6. Does `isActive() == true` guarantee the Channel's input is still open?
7. Why is EOF not enough to assert a length-prefixed frame is valid?
8. Why does `writeAndFlush` return a Future, yet that Future cannot replace a business ACK?
9. When a client never sends FIN, what limits are needed?
10. Can TCP half-close be applied directly to TLS/WebSocket/HTTP without considering protocol framing?

**Conclusion:** In Netty, **input ended** and **connection fully closed** are two distinct milestones. With TCP half-close allowed, the server can receive `ChannelInputShutdownEvent`, complete processing, and **continue sending replies on the outbound direction**. Sound design requires valid framing, timeouts/quotas, never blocking the EventLoop, preserving `ByteBuf` lifecycles, and closing the Channel only after handling outbound per protocol policy.

## References

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — ChannelOption](https://netty.io/4.1/api/io/netty/channel/ChannelOption.html)
- [Netty 4.1 API — ChannelInputShutdownEvent](https://netty.io/4.1/api/io/netty/channel/socket/ChannelInputShutdownEvent.html)
- [Netty 4.1 API — DuplexChannel](https://netty.io/4.1/api/io/netty/channel/socket/DuplexChannel.html)
- [Netty 4.1 API — ChannelFutureListener](https://netty.io/4.1/api/io/netty/channel/ChannelFutureListener.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
- [Java SE 21 — Socket](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/Socket.html)

# TCP Connections, Half-Close, and Full Close

TCP creates a **bidirectional** connection between two socket endpoints, typically identified by the IP address and port pair on each side. Once established, both client and server can **send and receive concurrently** over the same connection. Understanding connection establishment, one-way termination via FIN, and full connection closure helps Netty developers design `Channel` lifecycles properly, handle EOF, avoid losing responses, and prevent sockets from lingering indefinitely.

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, this material underpins building asynchronous clients/servers with `EventLoop`, `Channel`, and pipeline handlers; it also relates directly to `ByteBuf` management, backpressure, TLS, and `EmbeddedChannel` testing.

## 1. How Does a TCP Connection Start?

TCP is a **connection-oriented** protocol. Typically, a three-way handshake takes place before the application exchanges data:

~~~text
Client                                   Server
CLOSED                                   LISTEN
   |                                        |
   |  SYN, seq=x                            |
   |--------------------------------------->|
   |                         SYN+ACK, seq=y, ack=x+1
   |<---------------------------------------|
   |  ACK, ack=y+1                          |
   |--------------------------------------->|
ESTABLISHED                             ESTABLISHED
   |                                        |
   |<--------- Two-way byte stream -------->|
~~~

- **Server** creates a listening socket via `bind`/`listen`; each new connection is `accept`ed into a separate socket.
- **Client** calls `connect` to the server's address/port; once the TCP handshake finishes, the connection enters the `ESTABLISHED` state.
- **TCP preserves byte order in each direction**, but does not preserve boundaries between application `write` calls. Each direction is an independent byte stream.

In Netty, `ServerBootstrap.bind(...)` starts the listening endpoint, while `Bootstrap.connect(...)` creates a client connection. These operations return a `ChannelFuture`; register a listener to observe success or failure. **A successful TCP connection does not mean the application is authenticated, has completed a TLS handshake, or is ready for business processing.** Those steps must be tracked separately.

## 2. A TCP Connection Has Two Independent Directions

Think of a TCP connection as **two byte streams** running in parallel:

~~~text
                     TCP CONNECTION
                 ┌────────────────────┐
Client           │                    │           Server
  write() ───────┼──── byte A → B ────┼───────> read()
  read()  <──────┼──── byte B → A ────┼──────── write()
                 │                    │
                 └────────────────────┘
~~~

The client can stop sending while still waiting for the server's response. The server can read the entire request before sending a long response. Because the two directions are independent, you must clearly distinguish **stopping writes on one side** from **closing the entire connection**.

| Action | Client → Server direction | Server → Client direction | Meaning |
| --- | --- | --- | --- |
| Connection open | Can send | Can send | Normal full-duplex state |
| Client `shutdownOutput()` | Client finished sending | Server can still send | Client closes **one write direction**; server sees EOF after reading all bytes before FIN |
| Server also finishes writing | No more sends | No more sends | Both directions end in an orderly fashion |
| One side closes `Channel` completely | That side stops sending | That side stops receiving | Socket/transport on that side is closed; behavior for remaining buffered data depends on close method and OS state |
| RST from TCP | Exchange interrupted | Exchange interrupted | Connection aborted abruptly without normal FIN termination sequence |

A `writeAndFlush()` call **does not** mean "finished sending everything for the entire connection." Conversely, `channelReadComplete()` only indicates one Netty read cycle has finished, **not** EOF.

## 3. Closing One Direction (TCP Half-Close) with FIN

TCP supports **half-close**: one endpoint sends a FIN to signal "I will not send any more bytes in this direction." The FIN is sequenced after all previously sent bytes in the same stream. The receiver reads all data preceding the FIN and then observes **EOF** on the inbound direction; that receiver can still send data in the opposite direction.

For example, a client sends a request, signals the end of the request via half-close, and then continues receiving the response:

~~~text
Client                                      Server
  |                                           |
  |-------- request bytes ------------------->|  read request
  |-------- FIN (shutdownOutput) ------------>|  receive inbound EOF
  |                                           |  process request
  |<---------------- response bytes ----------|  can still write
  |<---------------- FIN ---------------------|  server finishes writing
  |                                           |
Client reads until EOF, then connection is released
~~~

Here, **FIN does not mean the entire connection closes immediately**. The client can no longer send application bytes outbound, but can still receive the response. This pattern works for protocols of the form "**one request terminated by EOF, one response then close**."

Points to remember:

1. Sending FIN operates on the **local write direction**. Calling `shutdownOutput()` on the client does not mean `shutdownInput()` on the server happens instantaneously at call time; the FIN must reach the peer and be processed by TCP.
2. Once `shutdownOutput()` succeeds, **do not write further** on that same direction. If you need multiple requests/responses over one connection, choose framing (length-prefix, delimiter, etc.) instead of using EOF as the boundary for each request.
3. FIN is sent in order after queued bytes; however, ensure asynchronous writes have completed/flushed before triggering an application-level half-close.
4. Receiving FIN from a peer only means **the peer has no more data to send in that direction**. It does not prove the peer has read the full response sent in the opposite direction.
5. If one side never sends FIN or closes the remaining direction, resources can be held indefinitely. Applications need session termination policies and appropriate timeouts.

### TCP States Related to FIN

A typical orderly connection close goes through states like these (assuming the client initiates close first):

| Side | Some states | Explanation |
| --- | --- | --- |
| Client | `FIN_WAIT_1` → `FIN_WAIT_2` | Sent FIN; waiting for ACK of FIN, then waiting for server's FIN |
| Server | `CLOSE_WAIT` | Received client's FIN; OS waits for application to close the remaining write direction |
| Server | `LAST_ACK` | Server sent FIN; waiting for client's final ACK |
| Client | `TIME_WAIT` | After receiving FIN and ACKing it, stays in this state briefly to handle stale segments/duplicate ACKs |

This is a **typical sequence**, not the only state path: TCP also supports simultaneous close and other branches. `TIME_WAIT` is normally expected on the side that initiated the close; conversely, many sockets lingering in `CLOSE_WAIT` often suggests the application observed the peer closing input but failed to close its own side of the socket.

## 4. How Do Full Connection Close and RST Differ from FIN?

At the TCP level, both directions close cleanly when **each direction sends a FIN**. At the application level, a "close socket" command prevents the local resource from reading or writing further. These two perspectives are related, but you cannot equate each TCP state-machine step one-to-one with a single Netty callback.

- **Application-level graceful close:** Send the final response, wait for write/flush to complete, then close the `Channel`. A common pattern is `ctx.writeAndFlush(response).addListener(ChannelFutureListener.CLOSE)`.
- **Half-close:** Call only `shutdownOutput()` to signal end of outgoing bytes while continuing to receive.
- **Abrupt termination:** Either peer or the network can abort the connection so the peer gets RST or an I/O error. Do not expect buffered responses to be delivered in this situation.

RST is generally treated as an abrupt close signal; never rely on it to mark message boundaries. Similarly, a successful `writeAndFlush()` reflects only the Netty/transport write outcome, **not** confirmation that the peer processed the business payload. To confirm business processing, you need an **application-layer** response/ACK.

## 5. Mapping to Netty APIs

In Netty 4.x, `io.netty.channel.socket.SocketChannel` supports bidirectional operations via the `DuplexChannel` interface. Related APIs:

| Netty API / event | When to use | Notes |
| --- | --- | --- |
| `channel.writeAndFlush(msg)` | Send data and flush outbound | Returns `ChannelFuture`; handle write failures |
| `socketChannel.shutdownOutput()` | Actively close write direction via half-close | Do not write afterward; can still receive |
| `socketChannel.shutdownInput()` | Actively stop local read direction | Different from the **peer** sending FIN; not how you signal end-of-request to peer |
| `channel.close()` | Close transport/Channel in both directions | Once closed, application cannot read or write further |
| `channel.closeFuture()` | Observe when Channel finishes closing | Not a per-direction shutdown signal |
| `ChannelOption.ALLOW_HALF_CLOSURE` | Allow handling inbound EOF without auto-closing the whole Channel | Must be enabled on the receiving socket to keep sending after peer FIN |
| `ChannelInputShutdownEvent` | Notification that input shut down when half-closure is enabled | Delivered via `userEventTriggered(...)` |
| `channelInactive(...)` | Channel is no longer active | Distinct from the half-closed input event |
| `exceptionCaught(...)` | Handle read/write, decoding, and other errors | Requires appropriate close and logging policy |

**Crucial Netty detail:** On many Netty TCP transports, `ALLOW_HALF_CLOSURE` is disabled by default. When a peer sends FIN, Netty may close the entire `Channel` instead of keeping the write direction open. If your protocol uses FIN to terminate a request while the server must still send a response, enable `ChannelOption.ALLOW_HALF_CLOSURE` on the server's **child channel**.

### Receiving Peer FIN via `userEventTriggered`

Example server for a simple protocol: **client sends up to 64 KiB of UTF-8, half-closes its write side, server replies `ACK: ...` and then closes the connection**. The server collects bytes until EOF. This only makes sense when the protocol allows strictly **one request per connection** and uses EOF as the terminator.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.ChannelInputShutdownEvent;

import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;

public final class EofRequestHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private static final int MAX_REQUEST_BYTES = 64 * 1024;
    private final ByteArrayOutputStream request = new ByteArrayOutputStream();
    private boolean responded;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf chunk) {
        int bytes = chunk.readableBytes();

        // Check before allocating/copying to prevent unbounded requests.
        if (bytes > MAX_REQUEST_BYTES - request.size()) {
            ctx.close();
            return;
        }

        byte[] part = new byte[bytes];
        chunk.readBytes(part);
        request.write(part, 0, part.length);
        // SimpleChannelInboundHandler automatically releases the input ByteBuf.
    }

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object evt)
            throws Exception {
        if (evt == ChannelInputShutdownEvent.INSTANCE && !responded) {
            responded = true;
            String input = new String(request.toByteArray(),
                    StandardCharsets.UTF_8);
            ByteBuf reply = Unpooled.copiedBuffer(
                    "ACK: " + input, StandardCharsets.UTF_8);

            // Flush reply before closing the entire connection on the server.
            ctx.writeAndFlush(reply).addListener(ChannelFutureListener.CLOSE);
            return;
        }
        super.userEventTriggered(ctx, evt);
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        // Real projects need controlled logging.
        ctx.close();
    }
}
~~~

The server configuration below belongs in the server startup method, with `bossGroup`, `workerGroup`, and `port` already created in scope:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

// Inside the server's ServerBootstrap configuration:
// bossGroup and workerGroup are already created and managed by server lifecycle.
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childOption(ChannelOption.ALLOW_HALF_CLOSURE, true)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new EofRequestHandler());
        }
    });
// server.bind(port).addListener(...);
~~~

`EofRequestHandler` lives in its own Java file; the `ServerBootstrap` snippet illustrates where to enable half-closure for each accepted connection.

**Lifecycle explanation:** Netty delivers incoming `ByteBuf` chunks to `channelRead0`; the handler stores contents in a size-bounded buffer. When the client half-closes its write side, `ChannelInputShutdownEvent` signals that inbound bytes have ended. Only then does the server build its response, and closes the `Channel` once the write/flush finishes. Without `ALLOW_HALF_CLOSURE` enabled, the server might close prematurely and miss the intended response path.

This is a teaching example for **EOF framing**, so do not apply it directly to protocols with multiple requests per socket or unbounded payloads. For real systems, prefer frame decoders for length-prefix/delimiter framing, apply read timeouts, and define policies for connections that never send FIN.

### Client Sends Request Then Half-Closes Write Side

Once connected with an active `SocketChannel`, the client can write the request, wait for write/flush to complete, and then call `shutdownOutput()`. This call **does not block the EventLoop**:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.socket.SocketChannel;

import java.nio.charset.StandardCharsets;

public final class HalfCloseClient {
    public static void sendOneRequest(SocketChannel channel, String request) {
        ByteBuf payload = Unpooled.copiedBuffer(
                request, StandardCharsets.UTF_8);

        channel.writeAndFlush(payload)
            .addListener((ChannelFutureListener) writeFuture -> {
                if (!writeFuture.isSuccess()) {
                    channel.close();
                    return;
                }

                // Send no more bytes, while still reading the server's response.
                channel.shutdownOutput().addListener(
                    (ChannelFutureListener) halfCloseFuture -> {
                        if (!halfCloseFuture.isSuccess()) {
                            channel.close();
                        }
                    });
            });
    }
}
~~~

The client must **keep reading** the response (e.g., with a dedicated inbound handler). Because the server in the previous example closes the entire connection after sending the reply, the client can accumulate the response until EOF. If the protocol uses a length prefix, wait for the **complete response frame** rather than waiting for the socket to close.

Chaining "`writeAndFlush` completes → `shutdownOutput`" ensures the logic does not send FIN before the intended write finishes. There is no need to call `sync()` or `await()` inside callbacks or on the EventLoop.

## 6. Testing Half-Close Events with `EmbeddedChannel`

`EmbeddedChannel` is well suited to testing **pipeline logic** without starting a real TCP server. You can simulate request data arriving in multiple chunks, then fire the input shutdown event:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.channel.socket.ChannelInputShutdownEvent;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class EofRequestHandlerTest {
    @Test
    void chiTraLoiSauKhiNhanHetByteVaInputShutdown() {
        EmbeddedChannel channel = new EmbeddedChannel(new EofRequestHandler());
        try {
            assertFalse(channel.writeInbound(
                    Unpooled.copiedBuffer("xin ", StandardCharsets.UTF_8)));
            assertFalse(channel.writeInbound(
                    Unpooled.copiedBuffer("chào", StandardCharsets.UTF_8)));
            assertNull(channel.readOutbound());

            channel.pipeline().fireUserEventTriggered(
                    ChannelInputShutdownEvent.INSTANCE);

            ByteBuf reply = channel.readOutbound();
            assertNotNull(reply);
            try {
                assertEquals("ACK: xin chào",
                        reply.toString(StandardCharsets.UTF_8));
            } finally {
                reply.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test only proves **the handler reacts correctly when given the event**. It does not simulate the full TCP state machine or verify that `ALLOW_HALF_CLOSURE` on a real socket is configured properly. Therefore, to verify end-to-end behavior, add integration tests with a real Netty client/server pair: the client writes the request, calls `shutdownOutput()`, reads the response, and observes `closeFuture()` completing.

Additional scenarios to test: oversized request; peer disconnects before sending full data; client waits for response while server never finishes; write failure returning a failed future; UTF-8 data split mid-multi-byte character; both sides initiating close nearly simultaneously.

## 7. Common Misconceptions and Risks

1. **Confusing EOF with the end of a read cycle.** `channelReadComplete()` is not FIN; only the input shutdown event (or an EOF read result at the socket API) represents end-of-inbound.
2. **Closing the server immediately upon seeing the client's FIN.** In protocols where the client half-closes to end a request, the server still needs to send its response; configure `ALLOW_HALF_CLOSURE` and handle `ChannelInputShutdownEvent`.
3. **Calling `close()` before the response finishes flushing.** Use `writeAndFlush(...).addListener(ChannelFutureListener.CLOSE)` to sequence sending before closing.
4. **Waiting for EOF in multi-request-per-connection protocols.** EOF only occurs when the sender permanently stops sending in that direction. Long-lived protocols must have their own framing.
5. **Missing limits and timeouts.** A peer can hold a connection open while sending very slowly, or flood buffers. Enforce size limits, read/idle timeouts, and backpressure controls.
6. **Blocking the EventLoop while waiting for FIN or writes.** Never call `Thread.sleep()`, `Future.sync()`, long synchronous queries, or wait loops inside handlers. Use events and listeners, and offload slow work to an appropriate executor.
7. **Misreading `ChannelFuture` signals.** A successful write does not prove the peer received and processed the payload. Confirmation requires an application-layer ACK.
8. **Ignoring `ByteBuf` ownership.** `SimpleChannelInboundHandler` auto-releases the input buffer; if you must retain a `ByteBuf` for asynchronous work, manage balanced `retain()/release()`. The example copies data into a bounded `byte[]`.
9. **Equating TCP FIN with TLS session shutdown.** With `SslHandler`, clean TLS termination also involves `close_notify`. Do not assume a TCP FIN completely replaces TLS shutdown procedures.
10. **Mistaking `TIME_WAIT` for a resource leak.** `TIME_WAIT` is a normal part of TCP. Conversely, prolonged `CLOSE_WAIT` can indicate the application failed to close its socket after receiving FIN.

## 8. Choosing the Right Termination Strategy per Protocol

| Scenario | Appropriate approach |
| --- | --- |
| One-shot file transfer, receiver reads to the end | EOF/half-close can mark end of content; agree on response direction |
| One-off request/response on a short-lived connection | Half-close can mark end of request; server sends response then closes |
| Multiple requests/responses over one TCP connection | Use explicit length-prefix/delimiter/framing; do not rely on EOF per request |
| Long-lived session with bidirectional active messaging | Keep full-duplex open, use heartbeats/idle timeouts, backpressure, and session close rules |
| TLS-secured connection | Distinguish TCP stream closure from TLS shutdown procedures, letting `SslHandler` coordinate properly |
| UDP | No byte-stream connection or FIN/TCP half-close; data arrives as datagrams |

**Thought exercise:** A client sends a `REPORT` command and calls `shutdownOutput()`. The server receives the bytes and FIN, takes 500 ms to compute the report, and then writes data back to the client. Can the server still write? **Yes**, because FIN only ends the client → server direction. The conditions are that the server keeps its write direction open, Netty has half-closure configured properly, and the server has not closed the entire `Channel` before replying.

**Key takeaway:** TCP is a full-duplex connection. `shutdownOutput()` terminates **one direction**, `Channel.close()` terminates **both directions from the application's perspective**, while FIN and RST are TCP-layer signals with distinct semantics. When writing Netty applications, choose clearly when to send the final response, when to half-close, when to full-close, and how to handle EOF in the pipeline.

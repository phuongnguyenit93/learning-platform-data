# Write Success and the Limits of Inference About the Receiver

## 1. Problem Statement: At Which Layer Does a Successful Write Succeed?

A Netty server replies to a client with:

```java
ctx.writeAndFlush(response)
   .addListener(future -> {
       if (future.isSuccess()) {
           // Success at which layer?
       }
   });
```

Many design bugs begin when an application interprets `future.isSuccess()` as **"the client has received and processed the response"**. Those two statements are not equivalent.

In the **Futures and Promises** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module, we explore how Netty builds asynchronous network clients and servers through `Channel`, `EventLoop`, and `ChannelPipeline`. This knowledge is tightly connected to TCP/UDP, codecs, `ByteBuf`, reference counting, backpressure, TLS, and `EmbeddedChannel` testing.

A write operation can complete successfully in terms of **local I/O**, yet still provide no proof that the peer has read the bytes, parsed the message, executed business logic, or persisted the data durably. When designing a protocol, you must separate **Netty's write outcome** from **business confirmation (application acknowledgment / ACK)**.

After this lesson, you will be able to:

- Correctly interpret the `ChannelFuture` of `write()`, `writeAndFlush()`, and `close()`.
- Distinguish writing into the outbound pipeline, local write completion, OS-level TCP acknowledgment, and application-layer ACK.
- Understand why TCP, UDP, and TLS have different inference boundaries.
- Design request IDs, timeouts, retry/idempotency, and the *unknown outcome* state.
- Maintain proper `ByteBuf` ownership and handle backpressure when a peer reads slowly.
- Independently test **write future** and **business ACK** using `EmbeddedChannel`.

## 2. Different Milestones Along a Response's Journey

Suppose the server needs to send the message `PAYMENT_OK` to a client. The conceptual journey spans multiple layers:

```mermaid
flowchart LR
    A["Business handler<br/>creates response"] --> B["ChannelPipeline<br/>encoder / TLS"]
    B --> C["Netty<br/>outbound buffer"]
    C --> D["Socket API / kernel<br/>sender side"]
    D --> E["Network and TCP/IP<br/>receiver side"]
    E --> F["Client application<br/>read / decode"]
    F --> G["Business processing<br/>and commit"]
    G --> H["Application ACK<br/>if protocol defines one"]
```

Let us distinguish the milestones:

| Milestone | What Has Happened | What Can Be Concluded? |
| --- | --- | --- |
| **M0 – Create response** | Handler constructs a `String`, POJO, or `ByteBuf`. | The application has data it wants to send; no write result yet. |
| **M1 – Call write** | `ctx.write(msg)` / `channel.write(msg)` returns a `ChannelFuture`. | Netty has been asked to write; the future may **not be completed yet**. |
| **M2 – Outbound processing** | Message passes through encoders, interceptors, `SslHandler`, and write queues. | Must wait on the future to know whether the operation succeeds; the codec can fail. |
| **M3 – Write future success** | Netty completes the write operation per the Channel/transport contract. | **Local** write succeeded according to Netty; does not prove the remote application received it. |
| **M4 – Remote TCP stack** | With TCP, bytes may be acknowledged at the transport level by the receiver's TCP stack. | Does not mean the client process has read/parsed/committed the bytes. |
| **M5 – Application receive** | The client reads the full frame, decodes it, and receives the response in application logic. | Can only be confirmed as read if the client sends an appropriate confirmation. |
| **M6 – Application processed** | The client executed the action/committed per the business contract. | Known only from a **well-defined ACK**, never inferred from a Netty write. |

**M3 does not imply M4, M5, or M6.** Even though under normal conditions TCP will attempt to deliver data reliably and in order, a successful `ChannelFuture` is not a certificate for the receiving-side layers.

It is also important to understand that M4 is a **TCP transport event**, typically not exposed by the `ChannelFuture` API as an independent signal per application message. In particular, a kernel TCP ACK is a completely different mechanism from a business ACK sent by the receiving program.

### 2.1. Examples of Seemingly Contradictory Outcomes That Can Easily Happen

- The server finishes writing the response at the socket layer and the future succeeds; the client is killed before reading the response.
- The client kernel has received the bytes, but the decoding thread is blocked by another task.
- The client decoded the message, but an authorization check failed, so it did not apply the change.
- The client committed the data, but the **returning ACK was lost**, leaving the server unaware of the outcome.
- The server sends a UDP datagram and the write future succeeds, but the datagram is dropped on the network.
- The server writes bytes through `SslHandler` successfully, yet there is no proof the client application parsed or accepted the content.

Therefore, logging `WRITE_SUCCESS`, `RECEIVED`, and `COMMITTED` must be **distinct events**, not collapsed into a single counter.

## 3. ChannelFuture Represents the Result of a Netty Operation

### 3.1. Do Not Confuse a Future with Data Returned by the Peer

Many methods on `Channel` and `Bootstrap` return a `ChannelFuture`:

- `bootstrap.connect(remote)`: result of **establishing the local TCP connection**, not a request ACK.
- `serverBootstrap.bind(local)`: result of bind/listen, not a result that clients have connected.
- `channel.write(msg)`: result of writing the message through the pipeline, usually requiring a flush.
- `channel.writeAndFlush(msg)`: result of write combined with flush.
- `channel.close()`: result of closing the Channel on the local side.
- `channel.closeFuture()`: completes when the Channel closes; **does not represent completion of a request**.

`ChannelFuture` has states such as pending, completed successfully, completed with failure, or cancelled. Common checks:

| API | Meaning |
| --- | --- |
| `future.isDone()` | Future is in a terminal state (success/failure/cancel). |
| `future.isSuccess()` | The future's operation succeeded. |
| `future.cause()` | Failure reason, when present. |
| `future.isCancelled()` | Future was cancelled. |
| `future.addListener(listener)` | Registers a callback when the future completes; does not block the caller. |
| `future.channel()` | The Channel associated with the future. |
| `future.sync()/await()` | **Blocking wait**; do not use inside a handler running on an EventLoop. |

A successful `ChannelFuture` **does not contain the client's business response**. If the client sends an `ACK|requestId` message, it arrives as **a new inbound message**, requiring the corresponding decoder and handler to process it.

### 3.2. Correct Pattern for Handling a Write Future

```java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;

ChannelFuture written = ctx.writeAndFlush(response);

written.addListener(future -> {
    if (future.isSuccess()) {
        // Increment write_success_total: local write completed.
        // DO NOT increment business_ack_total here.
    } else {
        Throwable cause = future.cause();
        // Increment write_failure_total, log in a controlled way,
        // handle close/retry per protocol and ownership.
        ctx.close();
    }
});
```

In this snippet, `response` is an object supported by an outbound encoder, such as a `String` followed by `StringEncoder` or a `ByteBuf` directly. Note that the listener may be invoked if the future is already done at registration time; the callback must be short, may run on the EventLoop, and must not call blocking JDBC or `Thread.sleep()`.

**Do not infer:** `future.isSuccess() == true` is **not** `peerAck == true`.

### 3.3. Local Failure Does Not Describe the Entire Remote State

When a write future fails, the application knows Netty's write operation **did not complete successfully**. In a system with multiple writes, the peer may already have received earlier frames or part of the stream; how much the remote side executed business-wise must be determined by the protocol. Do not automatically assume "the write failed so the peer definitely processed nothing," especially in multi-message flows, reconnects, and retries.

## 4. write, flush, and writeAndFlush: Correlation with Future Completion Time

### 4.1. write Does Not Mean flush

```java
ChannelFuture a = ctx.write(firstMessage);
ChannelFuture b = ctx.write(secondMessage);

// After two writes, the data may still be waiting to be flushed.
ctx.flush();
```

`write(msg)` places the message into the outbound path per Netty's contract, but **does not automatically trigger a flush**. `flush()` pushes pending outbound writes to the appropriate write layer. `writeAndFlush(msg)` combines both operations.

In certain contexts, the future from `write(msg)` will not complete successfully until the actual flush/write path processes the message. Do not treat the fact that `write(...)` **returned a future object** as proof that the data has been sent.

Table:

| Call | Generates Write Event | Actively Flushes | Is It a Peer ACK? |
| --- | --- | --- | --- |
| `ctx.write(msg)` | Yes, starting before current context toward HEAD. | No. | No. |
| `ctx.flush()` | Does not write a new message. | Yes, from current context toward HEAD. | No. |
| `ctx.writeAndFlush(msg)` | Yes. | Yes. | No. |
| `channel.write(msg)` | Yes, starting from TAIL. | No. | No. |
| `channel.writeAndFlush(msg)` | Yes. | Yes. | No. |

### 4.2. Handler and Codec Order Still Affects Write Outcomes

A typical pipeline for a TCP length-prefixed protocol:

```text
HEAD
  SslHandler                    (if TLS is enabled)
  LengthFieldBasedFrameDecoder (inbound)
  StringDecoder                (inbound)
  LengthFieldPrepender         (outbound)
  StringEncoder                (outbound)
  BusinessHandler              (inbound: produces String response)
TAIL
```

When `BusinessHandler` calls `ctx.writeAndFlush("ACK|42")`, the message travels **backward toward HEAD** through `StringEncoder`, `LengthFieldPrepender`, and `SslHandler` before reaching the transport.

If an encoder is placed **toward TAIL** relative to the context calling `ctx.writeAndFlush`, the encoder may be bypassed, causing the write to fail due to a type mismatch or sending data in an unintended protocol format. Unlike `ctx.write`, `channel.write` originates from TAIL. **Write success is the result of whichever write path actually ran**, not a check that the application passed through every handler required for business and security.

### 4.3. Batching Optimizes Throughput but Latency Must Be Measured

Multiple writes followed by a single flush can reduce overhead for some workloads, but it increases the time data waits in the outbound buffer. A response whose flush is delayed can trigger a client-side timeout even though the server already called `write(msg)`. To decide on batching, measure throughput, p95/p99, pending bytes, slow-receiver behavior, and flush counts; do not simply assume "fewer flushes is always better."

## 5. TCP Write Success Differs from TCP ACK and Application ACK

### 5.1. TCP Delivers Bytes Reliably, but a Future Is Not an Application Receipt

When a TCP socket write succeeds according to Netty, the data has typically been handed off to the OS socket write mechanism on the sender side per the Channel contract. The OS continues to handle transmission, retransmission, and congestion control for the byte stream.

TCP provides an **ordered** byte stream with packet loss detection and retransmission when recovery is possible. However:

- TCP does not preserve boundaries between `writeAndFlush()` calls. Two sends may be read together by the client; one message may be split across multiple reads.
- A TCP ACK in the receiver's kernel, even if observed at the network layer, only concerns **data received by the TCP stack**; it does not mean the application called `read()`.
- A client may read and decode a frame yet decide to **reject** it due to signature, version, authorization, or business rules.
- A server may crash after writing the response locally but before the client processes it.

Example:

```mermaid
sequenceDiagram
    participant S as Netty server
    participant K as Kernel/network TCP
    participant C as Client application
    S->>K: writeAndFlush(RESP)
    K-->>S: Netty write future success
    Note over S: Only local write success is known
    K->>C: TCP bytes may arrive later
    C->>C: Decode / validate / process
    C-->>S: Application ACK if protocol defines one
    Note over S: Only ACK carries defined application semantics
```

The diagram illustrates **logical** ordering; write callbacks and actual kernel/network transport timing may differ. Do not infer a distinct TCP ACK event from a Netty future.

### 5.2. Business Confirmation Levels Must Be Named Clearly

| Confirmation Type | Meaning That Should Be Defined | What Is Not Yet Guaranteed |
| --- | --- | --- |
| `RECEIVED` | Application received and decoded the request. | May not have validated or executed business logic yet. |
| `VALIDATED` | Request passed relevant input/authorization checks. | May not have committed changes yet. |
| `ACCEPTED` | Enqueued into a queue/task per policy. | Queue may exist only in RAM. |
| `PROCESSED` | Executed the defined processing. | Does not automatically imply durability if result is not committed. |
| `COMMITTED` | State has been committed per transaction/durability contract. | Sending peer may **not receive the ACK** due to return-path failure. |

If the server only validates and then sends `ACK|id|accepted`, the documentation must not claim "ACK means durably persisted." If you want an ACK after a durable commit, actually wait for the transaction/outbox commit to complete and enforce a consistent idempotency rule.

### 5.3. Why Is TCP Keepalive Not a Request ACK?

TCP keepalive helps detect certain dead connections according to OS configuration; it does not prove a specific request was processed. Similarly, `Channel.isActive()`, `isOpen()`, or `isWritable()` only reflect channel state from Netty/transport's perspective and do not replace ACKs and request IDs.

## 6. With UDP, Write Success Has Even Broader Limits

UDP sends independent datagrams; it does not provide the same reliable retransmission/ordering mechanisms as TCP. For a `DatagramChannel`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.socket.DatagramPacket;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

// Inside a handler with valid ctx and recipient:
InetSocketAddress recipient =
    new InetSocketAddress("127.0.0.1", 9000);

ByteBuf payload = ctx.alloc().buffer();
payload.writeCharSequence("PING|abc", StandardCharsets.UTF_8);

ctx.writeAndFlush(new DatagramPacket(payload, recipient))
   .addListener(future -> {
       if (future.isSuccess()) {
           // OS/Netty accepted sending the datagram locally.
           // Does NOT mean the peer received PING.
       } else {
           ctx.close();
       }
   });
```

With UDP, write success usually only indicates that sending the datagram via the local socket API succeeded. The datagram can still be dropped by the network, a firewall, a full receiver buffer, TTL expiration, an offline peer, or other reasons. There is no "default UDP ACK."

| Outcome | TCP | UDP |
| --- | --- | --- |
| Write future success | Local write completed per Channel/transport. | Local datagram send operation completed. |
| Guarantees receiving application processed? | **No.** | **No.** |
| Message boundaries | Requires application-layer framing. | Preserves datagram boundaries, but datagrams may be lost/dropped. |
| Built-in transport delivery/ordering | TCP handles ordered stream and retransmission when possible. | No delivery or ordering guarantees. |
| Want to know peer processed request | Needs application ACK/response. | Needs application ACK/response, plus retry/loss policy if required. |

A UDP endpoint can call `connect()` to bind a default peer, but that **is not a TCP handshake or a check that the peer exists**. A successful `connect()` future with UDP likewise does not mean the UDP server received any message.

## 7. TLS and Codec Layers Do Not Turn a Write Future into a Business ACK

### 7.1. TLS Authenticates/Protects the Channel, Not Business Commits

With TCP+TLS, `SslHandler` is placed near HEAD to encrypt outbound and decrypt inbound traffic. When the business handler calls `writeAndFlush()`, data may be encoded and passed through TLS before reaching the socket.

**Two different futures:**

- `SslHandler.handshakeFuture()`: reports the **TLS handshake** result.
- `ChannelFuture` of `writeAndFlush(applicationMessage)`: reports the **write operation** result.

A successful handshake can provide a properly configured TLS channel; it does not mean a request has been sent or an ACK received. Write success over TLS also does not mean the peer application has decrypted/processed the message or committed anything.

In applications requiring TLS verification, the client must verify certificates and hostnames according to policy; the server needs a valid certificate/private key and client authentication if required by the protocol. Never disable certificate checks to reduce latency and treat that as a "successful write optimization."

### 7.2. HTTP Status Codes Are Application ACKs, but Semantics Depend on the Endpoint

For example, HTTP/1.1 running on Netty:

- Successful `writeAndFlush(httpResponse)` on the server **does not prove the HTTP client read the response**.
- An HTTP client receiving status `200 OK` can interpret that the endpoint processed the request per the API contract.
- However, `200 OK` or `202 Accepted` **does not automatically confirm durability or that background tasks finished**; this must be explicitly defined in the API.
- If the response is lost after the server commits the transaction, a client timeout followed by a retry can cause duplicate execution.

WebSocket is similar: sending a text/binary frame with a successful Netty write future is not a WebSocket application ACK. If you need "message consumed," you must define an explicit ACK message with its own correlation ID.

## 8. Designing Application ACKs: IDs, States, Deadlines, and Uncertain Outcomes

### 8.1. A Minimal Protocol with Correlation IDs

Let us design an example protocol using TCP framing `[4-byte length][UTF-8 payload]`. Logical contents:

```text
Client -> Server:
    REQ|requestId|payload

Server -> Client:
    ACK|requestId|accepted
    ERR|requestId|reason
```

Example:

```text
REQ|r-2026-00042|create-report
ACK|r-2026-00042|accepted
```

In this lesson, `accepted` only means **the server validated and accepted the request in demo logic**. It **does not** claim the request was durably persisted, report generation completed, or state was replicated across nodes. Achieving those meanings requires real execution/commit steps and corresponding responses.

Required design components:

1. **Request ID unique within a defined scope:** sufficient to match responses with pending requests; prevent duplicate IDs and constrain length/characters.
2. **Clear business states:** `ACCEPTED`, `PROCESSED`, or `COMMITTED` must have an explicit contract.
3. **Deadline/timeout:** the client must not hold a pending future indefinitely.
4. **In-flight limit:** the total number of requests awaiting ACKs must be bounded.
5. **Connection lifecycle:** when the channel closes or TLS handshake fails, terminate/transition pending requests in a controlled manner.
6. **Retry policy:** only retry according to idempotency, with backoff and jitter.
7. **Deduplication:** for state-mutating operations, the server needs a mechanism to record processed request identifiers; if guarantees must survive restarts, dedupe data must be sufficiently durable.
8. **Observability:** separate local write success metrics from ACK received/processed and timeout metrics.

### 8.2. Three Outcomes That Should Not Be Collapsed into One Boolean

| Scenario | Write Future | Application ACK | Conclusion |
| --- | --- | --- | --- |
| Local write fails | Failed | None yet | No execution confirmation; handle error, do not assume retry is safe for every operation. |
| Local write succeeds, ACK arrives on time | Success | Received | Evidence that the peer performed **the level of work represented by the ACK**. |
| Local write succeeds, ACK times out | Success | Unknown | **Unknown outcome:** peer may not have received it, may have received it, processed it, or committed it with a lost ACK. |
| Local write succeeds then channel closes | Success | Missing/late | Cannot infer from close whether the business action failed or succeeded. |
| ACK received but ACK code does not promise durability | Success/irrelevant | `ACCEPTED` | Must not be interpreted as `COMMITTED`. |

**Timeout is not proof that "the server did nothing."** For example, a transfer command is committed, but the response is lost. If the client resends the command with a new ID, the money could be transferred twice. Retries require idempotency keys and proper deduplication/transaction design.

### 8.3. ACKs Can Also Be Lost

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant DB as Durable storage
    C->>S: REQ|r42|update
    Note over C: write future may succeed
    S->>DB: Commit change for r42
    DB-->>S: Commit success
    S-->>C: ACK|r42|committed (lost)
    Note over C: Deadline expires: outcome unknown
    C->>S: Retry with same requestId r42
    S->>DB: Look up dedupe / saved result
    DB-->>S: r42 already committed
    S-->>C: ACK|r42|committed
```

This is a **design pattern**, not an automatic guarantee provided by Netty/TCP. For safe resends, the server must persist idempotency results durably enough and bind the business operation with the dedupe record atomically or via an appropriately consistent workflow. Otherwise, retrying with the same ID is still insufficient to prevent duplicate effects.

## 9. Netty Server Example: ACK After Performing the Defined Work

To focus on write vs. ACK, the following TCP server example only **validates and accepts the message in memory**, then sends `ACK|requestId|accepted`. It has no database or durable commit; hence the ACK makes no claim beyond that level.

Pipeline used:

- `LengthFieldBasedFrameDecoder`: reads a complete frame, stripping the 4-byte length header.
- `StringDecoder(UTF-8)`: turns the payload `ByteBuf` into a `String`.
- `LengthFieldPrepender(4)` and `StringEncoder`: encodes outbound responses.
- `SimpleChannelInboundHandler<String>`: handles requests without blocking.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class AckDemoServer {

    private static final int MAX_PAYLOAD = 65_536;

    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup workers = new NioEventLoopGroup(2);
        Channel listening = null;

        try {
            listening = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LengthFieldBasedFrameDecoder(
                                MAX_PAYLOAD + 4, 0, 4, 0, 4));
                        ch.pipeline().addLast(
                            new StringDecoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(new LengthFieldPrepender(4));
                        ch.pipeline().addLast(
                            new StringEncoder(StandardCharsets.UTF_8));

                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String text) {
                                    String[] parts = text.split("\\|", 3);

                                    if (parts.length != 3
                                            || !"REQ".equals(parts[0])
                                            || !parts[1].matches(
                                                  "[A-Za-z0-9_-]{1,64}")) {
                                        // Invalid input, avoid emitting
                                        // a misleading ACK.
                                        ctx.close();
                                        return;
                                    }

                                    String requestId = parts[1];
                                    String payload = parts[2];

                                    // Demo: local validation/accept only,
                                    // NO durable processing.
                                    boolean accepted =
                                        !payload.isEmpty()
                                        && payload.length() <= 32_768;

                                    String response = accepted
                                        ? "ACK|" + requestId + "|accepted"
                                        : "ERR|" + requestId + "|invalid";

                                    ctx.writeAndFlush(response)
                                       .addListener(future -> {
                                           if (future.isSuccess()) {
                                               // Record WRITE_SUCCESS only.
                                               // Unknown whether client received.
                                           } else {
                                               ctx.close();
                                           }
                                       });
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    // Use bounded logging in real apps.
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            }
                        );
                    }
                })
                .bind("127.0.0.1", 9090)
                .sync().channel(); // Only main thread may block.

            listening.closeFuture().sync();
        } finally {
            if (listening != null) listening.close().sync();
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

**Demo limitations:**

- No TLS, authentication, authorization, idempotency store, rate limiting, heartbeat, or full overload handling yet.
- `accepted` is only validation in the handler; it **does not** guarantee durable persistence or effective business execution.
- The server may write the ACK locally and succeed, only for the client to disconnect before reading it; the write listener **does not** indicate the response reached the client.
- `payload.length()` counts Java String UTF-16 code units, unlike UTF-8 bytes; the frame decoder bounds inbound bytes, but production also needs clear size limits for both payload bytes and outbound traffic.
- `split("\\|", 3)` preserves `|` inside the payload; if a real protocol must allow binary data or escaped characters, use a stricter schema/codec rather than manual string splitting.
- `sync()` is only on the main thread waiting for startup/shutdown; never call it inside an EventLoop callback.

## 10. Client Example: Separating Write Future and Application ACK with a Pending Map

### 10.1. Another Future Must Represent the Business ACK

For the client application to know the server sent an ACK matching a request ID, it needs **pending state**, not just the Netty write future. Model:

```text
request(id)
    │
    ├── writeAndFlush(REQ|id|payload)
    │       └── ChannelFuture: local WRITE_SUCCESS / WRITE_FAILURE
    │
    └── CompletableFuture<String> pendingAck
            ├── ACK|id|accepted  → complete("accepted")
            ├── ERR|id|reason    → completeExceptionally(...)
            ├── timeout          → completeExceptionally(TimeoutException)
            └── channelInactive  → completeExceptionally(...)
```

**Important:** the two futures are distinct because they track **two different events**.

### 10.2. ACK-Tracking Handler with a Bounded Pending Request Count

The example below assumes the client pipeline already has framing and `StringDecoder/StringEncoder` matching the server. All mutations to `pending` are dispatched onto the context's executor to keep per-Channel state consistent.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class AckClientHandler
        extends SimpleChannelInboundHandler<String> {

    private static final int MAX_PENDING = 1024;
    private static final long ACK_TIMEOUT_MILLIS = 3000;

    private static final class Pending {
        final CompletableFuture<String> reply;
        final ScheduledFuture<?> timer;

        Pending(CompletableFuture<String> reply,
                ScheduledFuture<?> timer) {
            this.reply = reply;
            this.timer = timer;
        }
    }

    private final Map<String, Pending> pending = new HashMap<>();
    private volatile ChannelHandlerContext context;

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        this.context = ctx;
    }

    // Call only after the handler has been added to a Channel.
    // id must be unique among in-flight requests on this Channel.
    public CompletableFuture<String> request(
            String id, String payload) {
        CompletableFuture<String> result = new CompletableFuture<>();
        ChannelHandlerContext ctx = context;

        if (ctx == null) {
            result.completeExceptionally(
                new IllegalStateException("handler not added"));
            return result;
        }

        try {
            ctx.executor().execute(() -> {
                if (!ctx.channel().isActive()) {
                    result.completeExceptionally(
                        new IllegalStateException("channel inactive"));
                    return;
                }

                if (id == null
                        || !id.matches("[A-Za-z0-9_-]{1,64}")
                        || payload == null
                        || pending.size() >= MAX_PENDING
                        || pending.containsKey(id)) {
                    result.completeExceptionally(
                        new IllegalArgumentException(
                            "invalid request or limit exceeded"));
                    return;
                }

                ScheduledFuture<?> timer = ctx.executor().schedule(() -> {
                    Pending expired = pending.remove(id);
                    if (expired != null) {
                        expired.reply.completeExceptionally(
                            new TimeoutException("ACK deadline exceeded"));
                    }
                }, ACK_TIMEOUT_MILLIS, TimeUnit.MILLISECONDS);

                Pending item = new Pending(result, timer);
                pending.put(id, item);

                // Write future IS DIFFERENT from the application ACK future.
                ctx.writeAndFlush("REQ|" + id + "|" + payload)
                   .addListener(write -> {
                       if (!write.isSuccess()) {
                           Pending removed = pending.remove(id);
                           if (removed != null) {
                               removed.timer.cancel(false);
                               Throwable cause = write.cause();
                               removed.reply.completeExceptionally(
                                   cause != null ? cause
                                       : new IllegalStateException(
                                           "write cancelled"));
                           }
                       }
                   });
            });
        } catch (RejectedExecutionException shuttingDown) {
            result.completeExceptionally(shuttingDown);
        }

        return result;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String message) {
        String[] parts = message.split("\\|", 3);
        if (parts.length != 3) {
            return; // Production should log/track protocol errors boundedly.
        }

        String kind = parts[0];
        String id = parts[1];
        if (!"ACK".equals(kind) && !"ERR".equals(kind)) {
            return;
        }

        Pending item = pending.remove(id);
        if (item == null) {
            // Late ACK, unknown ID, or already timed out.
            return;
        }

        item.timer.cancel(false);
        if ("ACK".equals(kind)) {
            item.reply.complete(parts[2]);
        } else {
            item.reply.completeExceptionally(
                new IllegalStateException("remote error: " + parts[2]));
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        for (Pending item : pending.values()) {
            item.timer.cancel(false);
            item.reply.completeExceptionally(
                new IllegalStateException("channel closed before ACK"));
        }
        pending.clear();
        ctx.fireChannelInactive();
    }
}
```

Limitations to address before going to production:

1. **This is a teaching example, not a complete production client.** It needs connection/closing with its own lifecycle, TLS readiness, authentication, input limits, conditional retry, and logging/metrics.
2. `pending` is bounded **per Channel**, not across the entire process or per tenant; multi-connection systems need additional quotas.
3. `result.complete(...)` can trigger `CompletableFuture` callbacks synchronously on the EventLoop. API callers should use `whenCompleteAsync(..., boundedBusinessExecutor)` when callbacks do heavy work; never run blocking JDBC inside this callback.
4. When an ACK times out, the outcome must be treated as **unknown**, not "server did not process." If the client retries, idempotency and duplicate request ID handling are required.
5. Keeping IDs short, validating payloads, and protecting protocol parsing from malicious input remain critical.
6. When multiple requests are processed concurrently, ACKs may arrive out of send order: the request ID map solves correlation, not business ordering.
7. `write.isSuccess()` does not complete `result`; **only an inbound ACK/ERR completes it with application semantics**, or failure/timeout/close marks the outcome failed/unknown.

### 10.3. Initializing a Compatible Pipeline for the Client

Inside `Bootstrap`'s `ChannelInitializer<SocketChannel>`:

```java
AckClientHandler tracker = new AckClientHandler();

ch.pipeline().addLast(
    new LengthFieldBasedFrameDecoder(65_540, 0, 4, 0, 4));
ch.pipeline().addLast(
    new StringDecoder(StandardCharsets.UTF_8));
ch.pipeline().addLast(new LengthFieldPrepender(4));
ch.pipeline().addLast(
    new StringEncoder(StandardCharsets.UTF_8));
ch.pipeline().addLast(tracker);

// After the Channel is active and, if TLS is used, handshake succeeds:
CompletableFuture<String> appAck =
    tracker.request("r42", "create-report");

appAck.whenCompleteAsync((status, error) -> {
    if (error == null) {
        // Only know the ACK status per contract.
    } else {
        // Investigate failed/unknown and retry per idempotency.
    }
}, boundedBusinessExecutor);
```

This is a **wiring snippet**: the variables `ch`, `boundedBusinessExecutor`, and the timing of calling `request` are provided by the application. Do not call `request()` inside `initChannel()` before the connection is active; the send callback will fail when the channel is inactive.

## 11. ChannelPromise: Who Is Responsible for Completing the Future in an Outbound Handler?

### 11.1. Future for Observing, Promise for Completing

In Netty, `ChannelFuture` represents the result of an operation; `ChannelPromise` extends the future with the ability to **mark success/failure**. A custom outbound handler receives `ChannelPromise promise` in its callback:

```java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg, ChannelPromise promise) {
    // ...
}
```

An important rule:

- If **forwarding the message**, call `ctx.write(msg, promise)` to pass along the same promise so earlier handlers and the transport can complete it appropriately.
- If **actively dropping the message**, the handler must release any reference-counted object it still owns and complete/fail the promise per contract, rather than leaving the future hanging.
- If **processing asynchronously internally**, manage ownership and completion accurately, avoiding completing the promise early before the real work finishes.
- **Do not** call `ctx.channel().write(msg)` inside outbound `write` itself to forward: that operation starts from TAIL, can re-enter the same handler, and breaks the original promise.

### 11.2. Example Blocking an Oversized Outbound Payload

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;

public final class OutboundLimitHandler
        extends ChannelOutboundHandlerAdapter {

    private static final int MAX_BYTES = 64 * 1024;

    @Override
    public void write(ChannelHandlerContext ctx,
                      Object msg, ChannelPromise promise) {
        if (msg instanceof ByteBuf
                && ((ByteBuf) msg).readableBytes() > MAX_BYTES) {
            // Handler kept the message and does not forward it.
            ReferenceCountUtil.release(msg);
            promise.tryFailure(
                new IllegalArgumentException("payload too large"));
            return;
        }

        // Let upstream encoder/transport process and complete the promise.
        ctx.write(msg, promise);
    }
}
```

If this handler is placed **after StringEncoder** on the outbound path, it may receive a `String` instead of a `ByteBuf`; the `instanceof ByteBuf` check would not guard the final payload. Order the pipeline properly and test the **message type at the inspection point**.

### 11.3. Write Results from Multiple Outbound Messages

An encoder can transform one message into multiple outbound `ByteBuf`s (for instance, a length header and a payload). Netty has promise coordination mechanisms for properly designed encoder paths; if you write a custom outbound handler splitting one write into multiple writes, ensure the original promise **only completes per contract after all required parts are handled**. Do not call `promise.setSuccess()` immediately after enqueuing just one part while ignoring failures of the remaining parts.

Yet even when all constituent messages are written successfully, **an application ACK still cannot be inferred**.

## 12. ByteBuf Ownership: Future Success Does Not Replace Proper Release

### 12.1. Who Owns the Outbound Buffer?

A newly allocated `ByteBuf` normally has `refCnt() == 1`. When the application **transfers ownership** of the buffer into an outbound call accepted by Netty, the pipeline/transport becomes responsible for releasing it per contract after processing. Do not release the same reference immediately after `writeAndFlush(buf)`.

```java
ByteBuf buf = ctx.alloc().buffer();
buf.writeBytes(new byte[] { 1, 2, 3 });

ctx.writeAndFlush(buf).addListener(future -> {
    if (!future.isSuccess()) {
        // Log/record metrics for error handling.
    }
});

// DO NOT call buf.release() here: outbound ownership was transferred.
// DO NOT retain indefinitely just to wait for peer receipt.
```

If the application allocates a buffer and an exception occurs **before transferring ownership validly**, it must clean up the buffer it still owns per that code path's contract. If an outbound handler actively drops a message, it must handle release and promise failure as in section 11.2.

### 12.2. Echoing an Inbound Buffer: Auto-Release and Retain

`SimpleChannelInboundHandler<ByteBuf>` by default auto-releases the inbound message after `channelRead0()`. If echoing the same memory region:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class EchoBytes
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf input) {
        // Retain an extra reference for outbound.
        ctx.writeAndFlush(input.retain());
        // Original input reference is auto-released by parent handler.
    }
}
```

Do not call `ctx.writeAndFlush(input)` without retaining if the callback will auto-release `input` before outbound actually uses the reference. At the same time, do not call release a second time after retaining in the default handler. When passing a `ByteBuf` to an asynchronous executor, use a copy or `retain`/`retainedDuplicate` paired with explicit release on both failure and rejection branches.

### 12.3. Do Not Hold Onto a ByteBuf Waiting for an ACK Unnecessarily

To track an application ACK, you normally only need to keep **the request ID, deadline, retry/idempotency metadata, and logical state**. You do not need to keep the original direct `ByteBuf` that was sent until the peer replies. Holding buffers too long because of confusing write future with ACK can cause:

- Direct memory growth and inability of the pool to reuse memory regions.
- Increased GC pressure or leaks if retained without releasing.
- Large backlogs when peers are slow, even though the outbound socket completed each write.
- Difficulty handling timeouts and shutdown.

When retries are needed, you can store the **payload as a domain object or bounded immutable `byte[]`**, obeying memory policy, and re-encode into a fresh `ByteBuf`. Do not hold reference-counted buffers indefinitely simply because you are "waiting for an ACK."

## 13. Backpressure and Outbound Queues: Writes Succeed Yet the System Overloads

### 13.1. Pending Writes Do Not Mean the Remote Side Is Reading Fast Enough

If a peer reads very slowly, the outbound buffer in Netty/the kernel can build up. The Channel can transition to `isWritable() == false` when pending outbound bytes exceed `WriteBufferWaterMark`:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024));
```

Simply setting a watermark **does not automatically stop** the application from calling `writeAndFlush()` thousands more times. You must act on `channelWritabilityChanged()` signals and enforce throttling/bounded queues, in-flight request limits, timeouts, and slow-consumer handling.

A system must never mark all requests as "successfully delivered" just because each individual write future eventually succeeded. It also needs separate metrics for ACKs, retries, timeouts, and responses unconfirmed by the peer application.

### 13.2. Two Different Kinds of Backlog

| Backlog | Where Does It Live? | Solution |
| --- | --- | --- |
| **Outbound pending writes** | Netty Channel outbound buffer/kernel socket. | `isWritable()`, watermarks, producer limits, and timeouts. |
| **Application pending ACKs** | Map/queue of request IDs awaiting peer responses. | `MAX_PENDING`, deadlines, retry/idempotency, cleanup on close. |
| **Business executor queue** | Pool running heavy JDBC/SDK/CPU work. | Bounded worker queue, admission control, and circuit breaker. |

These three backlogs can coexist and grow for different reasons. `WRITE_BUFFER_WATER_MARK` does not bound the pending ACK map, nor does bounding the pending ACK map ensure outbound memory won't balloon if responses are very large.

### 13.3. Never Solve writable=false with Sleep

`Thread.sleep()`, `Future.get()`, or `ChannelFuture.sync()` inside an `EventLoop` callback blocks I/O for multiple Channels on the same loop and can worsen the backlog. Wait for writability using lightweight callbacks/scheduling, never by blocking the I/O thread.

## 14. Observability: Name Metrics After What Was Actually Measured

Metrics that should be kept distinct:

| Metric | What Does It Measure? | Must Not Be Interpreted As |
| --- | --- | --- |
| `outbound_write_attempt_total` | Number of times the application attempted to write. | Number of messages that reached the peer. |
| `outbound_write_success_total` | Write futures completed successfully. | Number of requests processed by the peer. |
| `outbound_write_failure_total` | Write futures that failed. | Number of requests guaranteed never to have affected the peer. |
| `application_ack_received_total` | Number of valid ACKs received matching a request ID. | Number of durable commits if the ACK only means accepted. |
| `application_ack_timeout_total` | Number of deadlines expired without an ACK. | Number of requests guaranteed failed on the remote side. |
| `pending_ack_count` | Number of requests still awaiting a logical outcome. | Size of the Netty outbound queue. |
| `outbound_pending_bytes` | Bytes pending write at the Netty layer per available metric. | Bytes unread by the remote side. |
| `channel_non_writable_events_total` | Number of times backpressure signals were received. | Number of lost packets. |

Also measure **success throughput** and p50/p95/p99 latency on the client **from sending the request to receiving an ACK with the desired semantics**, as well as retry counts, duplicate requests, connection resets, direct memory, heap, queue depth, and event loop lag. For protocols without ACKs, explicitly label "send completed" metrics as **local-layer send**, never "delivered."

An example: 10,000 write successes/s, but only 8,500 application ACKs/s. That is not enough data to conclude 15% packet loss: some may still be pending, ACKs delayed, timed out, rejected by the server, or unread/unparsed by the client. You need time windows, request IDs, deadlines, and terminal request states to classify accurately.

## 15. Testing with EmbeddedChannel: Local Write Success ≠ Business ACK

`EmbeddedChannel` runs the pipeline in memory; it is especially suited to testing **the write path and futures** independently of **inbound ACKs**. There is no real TCP socket, so do not use it to infer retransmission, kernel TCP ACKs, NIC latency, or UDP packet loss.

### 15.1. Test: Write Completes Before Any ACK Arrives

```java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

public class AckIsNotWriteFutureTest {

    @Test
    void localWriteSuccessDoesNotCompleteApplicationAck() {
        CompletableFuture<String> appAck = new CompletableFuture<>();

        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String text) {
                    if ("ACK|r42|accepted".equals(text)) {
                        appAck.complete("accepted");
                    }
                }
            }
        );

        try {
            ChannelFuture localWrite =
                channel.writeAndFlush("REQ|r42|hello");
            channel.runPendingTasks();

            assertTrue(localWrite.isSuccess()); // Local embedded write.
            assertFalse(appAck.isDone());       // No inbound ACK yet.
            assertEquals("REQ|r42|hello", channel.readOutbound());

            // Only finishes when inbound receives the matching ACK.
            channel.writeInbound("ACK|r42|accepted");
            assertTrue(appAck.isDone());
            assertEquals("accepted", appAck.join());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

**Explanation:** `EmbeddedChannel.writeAndFlush` here completes the outbound operation **in memory**; no client receives socket bytes outside the test scope. The `appAck` outcome is a separate future, completed only when the inbound handler receives the matching ACK message. This is evidence of **the code's contract**, not a benchmark or proof of TCP delivery.

### 15.2. Test: Outbound Handler Can Fail the Promise

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class FailedWritePromiseTest {

    @Test
    void failedWriteCompletesPromiseAndReleasesMessage() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new ChannelOutboundHandlerAdapter() {
                @Override
                public void write(ChannelHandlerContext ctx,
                                  Object msg,
                                  ChannelPromise promise) {
                    ReferenceCountUtil.release(msg);
                    promise.tryFailure(
                        new IOException("simulated outbound failure"));
                }
            }
        );

        ByteBuf payload = Unpooled.copiedBuffer(
            "hello", StandardCharsets.UTF_8);

        try {
            ChannelFuture written = channel.writeAndFlush(payload);
            channel.runPendingTasks();

            assertTrue(written.isDone());
            assertFalse(written.isSuccess());
            assertNotNull(written.cause());
            assertEquals(0, payload.refCnt()); // Handler released it.
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

The test intentionally blocks an outbound message. Because the handler does not forward it, it must **release the reference-counted input** and **fail the promise**; never leave the future hanging. In production, write errors must also be handled via metrics, cleanup, and retry policy.

### 15.3. Additional Tests Worth Writing

1. `write(msg)` without flushing, then flush and observe the future/queue per implementation.
2. Server sent the ACK, but the client does not process inbound before the deadline.
3. Client receives an ACK with the wrong request ID, duplicate ACK, or an ACK arriving after timeout.
4. TCP connection closes before ACK; all pending requests are cleaned up.
5. Server commits successfully, but the ACK response is lost; retry with the same idempotency key produces no duplicate effect.
6. Slow-reading peer, `isWritable()` toggles state, and producer throttles properly.
7. `SimpleChannelInboundHandler<ByteBuf>` echoes with `retain`, and receiver/test releases properly.
8. TLS handshake failure/success and writing application data at the valid time.
9. UDP datagram loss, delay, or reordering in a protocol simulation test.
10. Outbound encoder produces multiple `ByteBuf`s; the original message's future still completes per contract without leaks.

Real **TCP/UDP socket integration tests** are required to observe connection closure, timeouts, TLS, and actual network/OS behavior; `EmbeddedChannel` does not prove the system will deliver data reliably over an unstable network.

## 16. Common Implementation Mistakes

| Mistake | Why Is It Wrong? | Fix |
| --- | --- | --- |
| Incrementing `business_success_total` when `writeFuture.isSuccess()` | Only knows local write finished. | Increment business metric after an ACK with the right semantics. |
| Calling `writeAndFlush()` then immediately closing the channel and assuming data arrived | Close may occur while bytes are pending; write success still means no business ACK. | At least close after write future if contract requires; use ACK/deadline for business confirmation. |
| Using kernel TCP ACK in place of application ACK | TCP ACK knows nothing of application logic/commits. | Design an ACK with request ID and status. |
| Recording UDP write success as delivered | UDP can drop packets silently without the sender knowing. | Protocol-level ACK/timeout/loss metrics. |
| ACK=accepted while documentation claims durable | Server has not durably committed data. | Name states accurately; ACK after commit if truly required. |
| Timing out and retrying a non-idempotent operation with a new ID | Remote side may have committed before ACK was lost. | Idempotency key, durable dedupe, and unknown-outcome investigation. |
| `ChannelFuture.sync()` inside a handler | EventLoop gets blocked or deadlock is detected. | `addListener()`/callbacks, bounded worker for blocking work. |
| Outbound handler drops a message without failing the promise | Caller may wait on the future forever. | Release handler-owned input and complete/fail the promise. |
| `ctx.channel().write()` inside outbound `write()` | Restarts from TAIL and can re-enter the same handler. | `ctx.write(msg, promise)`. |
| Releasing `ByteBuf` right after `writeAndFlush(buf)` | Pipeline already took ownership; risk of use-after-release. | Do not release the same reference; let the owner release. |
| Retaining buffer until ACK without bounding pending count | Increases direct memory/leaks when peer is slow. | Keep bounded metadata/payload and re-encode on retry. |
| Only setting `WriteBufferWaterMark` and continuing unbounded writes | Watermark is a signal, not a hard block on writes. | Admission control, bounded queues, timeouts, and throttling. |
| Treating `channel.isActive()` as healthy peer | Transport state does not verify the application. | Heartbeats/application ACKs and contract-compliant state machine. |
| Failing to handle duplicate or late ACKs | Pending state can complete repeatedly or leak memory. | Correlation, atomic pending removal, and single cleanup. |

## 17. Practice Exercises and Self-Check Questions

### 17.1. Exercise A – Analyzing Success Milestones

Draw a timeline for a TCP request:

1. Client builds `REQ|id|payload`.
2. Client calls `writeAndFlush`, receives `ChannelFuture`.
3. Client receives write success.
4. Server receives and decodes the frame.
5. Server writes to DB.
6. Server sends `ACK|id|committed`.
7. Client receives ACK.

At each milestone, write down **what is known for sure** and **what cannot yet be concluded**. Try removing step 7 (ACK lost) and explain why you cannot assume the request was not committed.

### 17.2. Exercise B – Separating Two Futures

Use `EmbeddedChannel` to create a local write `ChannelFuture` and a `CompletableFuture` for the ACK. Let the write complete with success, but emit no inbound ACK: verify the ACK future stays pending; then emit an ACK with the matching ID to complete it. Try emitting an ACK with the wrong ID and a timeout to ensure correlation logic does not yield false success.

### 17.3. Exercise C – Retry/Idempotency

Design an API `createOrder(idempotencyKey, payload)` with these requirements:

- Server stores key and result under a transactionally sound contract.
- Client retries with the same key on timeout without creating duplicate orders.
- Lost ACK and client reconnect scenarios are handled.
- `ACCEPTED`/`COMMITTED` states are defined and monitored separately.

Write a state table for the request: `NEW → SENT → ACKED/FAILED/UNKNOWN`; explain when retrying is allowed and when querying business status is required.

### 17.4. Exercise D – Backpressure and TLS

Take a slow-reading TCP+TLS client. Observe `pending outbound bytes`, `isWritable()`, write future success/failure, and ACK arrival time. Keep TLS, codec, and payload settings identical across runs. Add a bounded pending request map; compare p99, errors/timeouts, and direct memory. Explain why **write future success/s is not business success/s**.

### 17.5. Self-Check Questions

1. Exactly which layer does `ChannelFuture.isSuccess()` of `writeAndFlush` confirm?
2. Why does a kernel TCP ACK not prove the receiving application invoked processing logic?
3. If the client times out after the server commits, is the business outcome failed or unknown?
4. Why must an `accepted` ACK never be interpreted as `committed`?
5. How does `write(msg)` differ from `writeAndFlush(msg)`? Does `write` returning a Future mean the data was sent?
6. In what capability do `ChannelFuture` and `ChannelPromise` differ?
7. What should an outbound handler do with the promise if it intentionally drops a `ByteBuf`?
8. Why can calling `ctx.channel().write(msg)` inside an outbound callback cause a loop?
9. When a UDP write succeeds, can you know the peer received the datagram?
10. Is `SslHandler.handshakeFuture()` equivalent to an ACK for a business message?
11. Does completion of `Channel.closeFuture()` confirm the peer finished processing requests?
12. How do you design request IDs, deadlines, and pending state cleanup when a channel closes?
13. Why should you retain metadata rather than retaining a `ByteBuf` indefinitely while awaiting an ACK?
14. Does `WriteBufferWaterMark` bound the application's pending ACK map?
15. Why does `EmbeddedChannel` prove two futures are independent yet fail to simulate real TCP ACKs?
16. When choosing to retry an operation with side effects, which mechanisms reduce the risk of duplicate execution?

**Conclusion:** The success of `writeAndFlush()` means Netty **completed the local write operation per the Channel and transport contract**, not that the peer received, understood, processed, or committed the data. TCP, UDP, and TLS do not automatically turn a write future into an application ACK. If the business logic needs confirmation, design an **ACK with request IDs, clear states, deadlines, and idempotency**, while properly managing `ChannelPromise`, `ByteBuf`, the EventLoop, and backpressure. Only when these layers of success are kept distinct will metrics, retries, and error handling reflect the actual reality of the networked system.

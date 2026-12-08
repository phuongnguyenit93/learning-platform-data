# Timeouts, Connection Errors, and Unknown Outcomes

> **Chapter:** Networking Fundamentals  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Context:** Asynchronous clients/servers using Netty, specifically TCP, EventLoop, Channel, pipeline, ChannelFuture, and error-handling policies.

A network application can send a request successfully yet receive no response. That **is not enough to conclude the request failed**: the server may never have seen the request, may still be processing it, may have finished processing with the reply lost, or the connection may have dropped mid-flight. This is a fundamental problem in distributed systems design, and it surfaces directly in Netty applications.

This lesson explains how to scope timeouts properly, observe connection errors, and distinguish **confirmed outcomes** from **unknown outcomes**. This knowledge supports building Netty clients/servers using EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; it also ties into ByteBuf, backpressure, TLS, EmbeddedChannel, and the rule against blocking the EventLoop.

## 1. A Timeout Is a Wait Limit, Not a Business Conclusion

A timeout expresses that **an expected condition was not observed before the deadline**. It does not prove the peer failed to execute the operation.

For example: a client sends a command to transfer 1,000,000 VND, the server commits the transaction and sends a reply. The reply is lost because the link drops right after the server commits. The client hits its wait limit and reports a timeout. If the client immediately resends the command as a brand-new transaction, the user may be charged twice.

Distinguish three state groups:

| State | What evidence exists? | Typical action |
| --- | --- | --- |
| **Confirmed SUCCESS** | Received a valid success response matching the request ID | Return result, record confirmation |
| **Confirmed FAILURE** | Received a meaningful failure response from the processor, or know for certain the request was never sent on this attempt | Classify error and decide whether to retry |
| **UNKNOWN outcome** | No final confirmation; the request may have arrived or already been executed | Query status using the request ID, or safely retry with an idempotency key |

Never lump all three into a single generic exception and blindly auto-retry. Keep separate records for **transport error**, **progress state**, **final business state**, and **confidence level** of the conclusion.

## 2. Multiple Timeouts Exist Within a Single Connection

An API call can pass through DNS lookup, TCP handshake, TLS handshake, writing the request, waiting for the response, and decoding the message. Each stage has distinct time limits and observation mechanisms.

| Timeout type | What it bounds | Netty approach | Do not infer |
| --- | --- | --- | --- |
| **DNS/resolve timeout** | Hostname resolution time, if applicable | Include within overall deadline, manage resolver per implementation | TCP is connected |
| **Connect timeout** | Time to establish TCP connection | **ChannelOption.CONNECT_TIMEOUT_MILLIS** and **connectFuture** result | App server received or processed a request |
| **TLS handshake timeout** | Time to finish TLS handshake | **SslHandler** configured with handshake timeout and handshake future | App protocol is authenticated/business-ready |
| **Write timeout** | Time Netty's outbound write remains incomplete | **WriteTimeoutHandler** when policy requires | Peer read or committed the data |
| **Read timeout** | Period with no inbound data observed | **ReadTimeoutHandler** | A specific request failed; other traffic can reset the read timer |
| **Idle timeout** | Time Channel sees no reads, writes, or both | **IdleStateHandler**, handle **IdleStateEvent** per policy | Connection is definitely dead |
| **Request/response deadline** | Total time a single request may wait for its final reply | Schedule per-request timer via **EventLoop.schedule** | Request was not executed if deadline expires |
| **TCP keepalive / retransmission** | Detecting certain dead-connection cases at TCP layer | Socket options and OS mechanisms | Application-level response SLA |

**Connect timeout** generally covers only TCP setup, not necessarily DNS, TLS, and queue time. **ReadTimeoutHandler** bounds Channel silence, whereas **request deadline** bounds one specific request; those two differ significantly on connections carrying multiple concurrent requests.

In Netty 4.1, **ReadTimeoutHandler** and **WriteTimeoutHandler** by default throw a timeout exception and close the Channel on timeout. **IdleStateHandler** emits an idle event for downstream handlers to decide whether to send a heartbeat, log, or close the channel. When you need to handle timeouts while keeping a connection alive, pick and configure handlers matching the behavior you actually want.

### Example of a Time Budget

An operation with an end-to-end deadline of 2,000 ms spends part of its budget on DNS, connect, TLS, writing, and waiting for the result. If DNS takes 400 ms and connect takes 600 ms, at most 1,000 ms remains for the remaining stages; do not **re-grant** a fresh 2,000 ms to each hop if the contract states the whole operation must finish within 2,000 ms.

Tracking an *absolute deadline* using a monotonic clock (such as **System.nanoTime()** within a single process) prevents timeout creep across retries. When propagating deadlines across machines, account for clock skew; typically pass **remaining duration** and capping policies rather than assuming perfectly synchronized clocks. Timers scheduled on an EventLoop may fire late if the EventLoop is overloaded; the 2,000 ms mark is a policy limit, not a millisecond-exact execution guarantee.

## 3. Failure Points in a Request Lifecycle

A TCP request passes through several state zones, each permitting different conclusions:

~~~mermaid
flowchart TD
    A[Not connected] --> B{Connect succeeded?}
    B -- No --> C[Request not sent on this connection]
    B -- Yes --> D[Encode and call writeAndFlush]
    D --> E{Valid final reply received?}
    E -- Success --> F[Confirmed SUCCESS]
    E -- Business failure --> G[Confirmed FAILURE]
    E -- Timeout / disconnect --> H[UNKNOWN: reconciliation needed]
    D --> I{Write/Channel error?}
    I -- Yes, does not prove unreceived --> H
~~~

The **writeAndFlush → reply** arrow spans an extended process; a write failure can occur after many bytes were already accepted by the OS or sent onto the wire. Thus, for operations with side effects, treat write failures occurring after initiating the send as **potentially unknown** unless stronger evidence exists.

### Situations to Distinguish

1. **Connect fails before sending the request.** For example, the host refuses the TCP port or connect times out. If this is a fresh channel and the app has not yet called write for the request, that request **was not sent on this channel**. Reconnecting per policy is safe for that attempt.
2. **WriteFuture reports success.** Netty's outbound operation completed per transport semantics; this is **not** confirmation that the server read the bytes, decoded the message, or committed the transaction.
3. **WriteFuture fails after requesting a write.** An error may occur while pushing bytes to the network. Never automatically assume the server never saw the request.
4. **Read timeout after sending.** No reply arrived in time; the server may be slow, the network may have dropped packets, the reply may be lost, or the client itself may be lagging.
5. **Channel closes unexpectedly.** The client may observe **channelInactive** or an I/O exception. TCP FIN/RST does not tell whether the business command was executed.
6. **Valid reply arrives with matching correlation ID.** This is the client's strongest evidence of an application outcome; exact confidence still depends on the protocol's reply definition (e.g., an ACK meaning "queued" differs from an ACK meaning "committed").

A TCP error is information about the **transport path**. The outcome of an operation like "debit funds", "create order", or "publish event" is **business** information. Both must be modeled separately.

## 4. What Signals Does Netty Provide?

### 4.1. `ChannelFuture` Is a Local I/O Operation Result

Operations such as **connect**, **bind**, **writeAndFlush**, and **close** typically return a **ChannelFuture**. Register a listener to handle completion:

~~~java
ChannelFuture connectFuture = bootstrap.connect("127.0.0.1", 9000);
connectFuture.addListener((ChannelFutureListener) future -> {
    if (future.isSuccess()) {
        Channel channel = future.channel();
        // Connection ready; proceed with application protocol.
    } else {
        Throwable cause = future.cause();
        // Classify connect error; request was not sent on this Channel.
    }
});
~~~

**future.isSuccess()** above means the connect operation finished successfully; it does not say the server is ready for business requests. For writes, a successful future is likewise not an application ACK. To learn the processing result, you need an **application-layer reply**, typically tied to a request ID.

### 4.2. Handlers Observing Channel State

- **channelActive**: connection/Channel is active; start protocol exchange when appropriate.
- **channelInactive**: channel is no longer active; resolve all pending requests according to current certainty.
- **exceptionCaught**: observes exceptions propagated down the pipeline; log root causes and run cleanup/close policies.
- **userEventTriggered**: can receive **IdleStateEvent**; per-request timeouts usually use dedicated timers.
- **channelWritabilityChanged**: observes backpressure; an unwritable channel warns of outbound queue buildup.

Not every error arrives through **exceptionCaught**. **Connect** errors also live on the connect future; **write** errors must be checked on the write future; custom scheduled timers need their own handling path. Each error class must be observed at the right place so nothing is missed.

### 4.3. TCP Byte Stream vs. Message Framing

TCP is a **byte stream** and does not preserve request boundaries. A client may send one message with multiple writes and the server read it in multiple chunks, or multiple messages may merge in one read. Use a framing codec, such as **LineBasedFrameDecoder** or **LengthFieldBasedFrameDecoder**, before matching responses to requests.

With UDP, datagrams have packet boundaries, yet packets can be lost, duplicated, or reordered. A timeout waiting for a UDP reply also yields an UNKNOWN state if the protocol lacks ACKs and deduplication rules.

## 5. Netty Example: A Request with a Deadline and an UNKNOWN Outcome

Suppose a server communicates over TCP using an illustrative line protocol:

~~~text
Client -> REQ|<requestId>|<operation>\n
Server -> RESP|<requestId>|<result>\n
~~~

**requestId** correlates replies to requests; for commands with side effects, the server must use that requestId (or a dedicated idempotency key) to prevent duplicate execution. This example illustrates a **Netty 4.1.x client**; the server must actually speak the format above. Because the payload uses a delimiter character, this illustrative code suits only controlled inputs; real systems should use an explicit schema, escaping, or a binary codec.

In systems with retries and multiplexing, separate the **correlation ID** for each transmission attempt from the stable **idempotency key** representing the business intent. The minimal sample below uses a single requestId for clarity; never reuse the same ID on the same Channel after a timeout because a late reply could arrive and get mismatched with the new attempt.

The client tracks pending requests inside **one Channel's** handler. All mutations of the pending map are routed onto the **same EventLoop** to avoid state races. Never call **sync()**, **await()**, or **Thread.sleep()** inside callbacks.

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.*;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;
import io.netty.handler.timeout.IdleStateHandler;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class TimeoutAwareNettyClient {
    static final class UnknownOutcomeException extends RuntimeException {
        UnknownOutcomeException(String message) {
            super(message);
        }
    }

    // Each ClientHandler belongs to strictly one Channel.
    static final class ClientHandler extends SimpleChannelInboundHandler<String> {
        private static final class Pending {
            final CompletableFuture<String> result;
            ScheduledFuture<?> timer;

            Pending(CompletableFuture<String> result) {
                this.result = result;
            }
        }

        private final Map<String, Pending> pending = new HashMap<>();

        CompletableFuture<String> send(
                Channel channel, String requestId, String operation,
                long timeoutMillis) {

            CompletableFuture<String> result = new CompletableFuture<>();
            if (timeoutMillis <= 0) {
                result.completeExceptionally(
                    new IllegalArgumentException("timeoutMillis must be > 0"));
                return result;
            }

            channel.eventLoop().execute(() -> {
                if (!channel.isActive()) {
                    // Request not written to this channel.
                    result.completeExceptionally(
                        new IllegalStateException("Channel not active"));
                    return;
                }
                if (pending.containsKey(requestId)) {
                    result.completeExceptionally(
                        new IllegalArgumentException("requestId already in use"));
                    return;
                }

                Pending entry = new Pending(result);
                pending.put(requestId, entry);

                entry.timer = channel.eventLoop().schedule(
                    () -> finishUnknown(requestId, "Response deadline exceeded"),
                    timeoutMillis, TimeUnit.MILLISECONDS);

                channel.writeAndFlush(
                    "REQ|" + requestId + "|" + operation + "\n"
                ).addListener((ChannelFutureListener) future -> {
                    if (!future.isSuccess()) {
                        // Write error is NOT enough to prove server never processed it.
                        finishUnknown(requestId, "WriteFuture failed: "
                            + future.cause());
                    }
                });
            });
            return result;
        }

        private void finishUnknown(String requestId, String reason) {
            Pending entry = pending.remove(requestId);
            if (entry != null) {
                entry.timer.cancel(false);
                entry.result.completeExceptionally(
                    new UnknownOutcomeException(reason));
            }
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String frame) {
            // Reply format RESP|id|result, decoder already stripped line ending.
            if (!frame.startsWith("RESP|")) {
                return; // Real systems need a policy for invalid frames.
            }
            int separator = frame.indexOf('|', 5);
            if (separator < 0) {
                return;
            }
            String requestId = frame.substring(5, separator);
            String value = frame.substring(separator + 1);

            Pending entry = pending.remove(requestId);
            if (entry != null) {
                entry.timer.cancel(false);
                entry.result.complete(value);
            }
            // Late reply or no longer pending: ignore/record metric.
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            for (String id : new ArrayList<>(pending.keySet())) {
                finishUnknown(id, "Connection closed before reply arrived");
            }
            ctx.fireChannelInactive();
        }

        @Override
        public void userEventTriggered(ChannelHandlerContext ctx, Object event) {
            if (event instanceof IdleStateEvent) {
                IdleStateEvent idle = (IdleStateEvent) event;
                if (idle.state() == IdleState.READER_IDLE) {
                    System.err.println("No recent inbound data");
                    // App could send a heartbeat or close proactively.
                }
            }
            ctx.fireUserEventTriggered(event);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close(); // channelInactive will fail all pending requests.
        }
    }

    public static void main(String[] args) {
        EventLoopGroup group = new NioEventLoopGroup(1);
        ClientHandler handler = new ClientHandler();

        Bootstrap client = new Bootstrap()
            .group(group)
            .channel(NioSocketChannel.class)
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
            .handler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    ch.pipeline()
                        .addLast(new LineBasedFrameDecoder(8192))
                        .addLast(new StringDecoder(StandardCharsets.UTF_8))
                        .addLast(new StringEncoder(StandardCharsets.UTF_8))
                        .addLast(new IdleStateHandler(
                            15, 0, 0, TimeUnit.SECONDS))
                        .addLast(handler);
                }
            });

        client.connect("127.0.0.1", 9000)
            .addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    System.err.println("Connect failed: " + future.cause());
                    group.shutdownGracefully();
                    return;
                }

                Channel ch = future.channel();
                String id = UUID.randomUUID().toString();
                handler.send(ch, id, "GET_ACCOUNT", 2000)
                    .whenComplete((reply, error) -> {
                        if (error instanceof UnknownOutcomeException) {
                            System.err.println("UNKNOWN, reconciliation needed: " + error);
                        } else if (error != null) {
                            System.err.println("Local error before send: " + error);
                        } else {
                            System.out.println("Reply: " + reply);
                        }
                        ch.close();
                        group.shutdownGracefully();
                    });
            });
    }
}
~~~

### Analyzing Design Decisions in the Code

1. **CONNECT_TIMEOUT_MILLIS** guards TCP setup. The connect future is checked separately; an error before sending a request on this channel does not mean a previous request failed.
2. **LineBasedFrameDecoder** ensures the handler sees one complete line response rather than arbitrary byte chunks. The 8,192-byte limit protects against oversized frames.
3. **IdleStateHandler** only notifies after 15 seconds with no inbound traffic; the **2-second deadline** in **send** decides whether this specific request timed out.
4. **EventLoop.schedule** together with the **pending** map ties requestId to its timer and result future. If the reply arrives on time, cancel the timer and complete the future; if the timeout fires first, mark UNKNOWN.
5. **channelInactive** resolves every remaining pending request; a subsequent reconnect requires dedicated recovery/reconciliation logic.
6. **WriteFuture** is observed via listener without blocking the EventLoop. On failure, the code reports UNKNOWN because whether the server saw any bytes is unproven.
7. A response arriving after the deadline does not overwrite an already-timed-out request. Real systems may log late replies for reconciliation, under a clear contract with the caller.

In this code, the 2-second mark starts when the request is registered on the EventLoop after connecting. If an end-to-end SLA applies (covering DNS, TCP connect, and TLS), the caller must compute the deadline before connecting and pass remaining time down to each stage.

This pattern focuses on **timeout classification and asynchrony**. It does not yet cover caller cancellation, bounded queues, reconnects, multi-Channel routing, authorization, anti-spoofing, TLS, or shutting down cleanly if the event executor is already terminated. **Do not use this code verbatim for financial transactions**; pair it with server idempotency and durable confirmation protocols.

## 6. How to Retry Without Triggering Side Effects Twice

When a request enters UNKNOWN, retrying is not automatically safe. Classify the operation:

| Example operation | Property | Typical suitable strategy |
| --- | --- | --- |
| Read balance or fetch config | Usually side-effect-free query | Bounded retries on transient errors; consider consistency requirements |
| Write an absolute target value | Can be made idempotent by target state | Retry with same condition/version or request ID |
| Increment a counter by one | Not idempotent if replayed raw | Use an operation ID and server-side deduplication |
| Create order, transfer money, send email | Has side effects; naive retry creates duplicates | Durable idempotency key + status query / reconciliation |
| Message processing in strict-order systems | May depend on prior operations | Order recovery, sequence numbers, and session state |

**Idempotency** means repeating the same request with the same key causes no additional side effects beyond one execution per the contract. An idempotency key only works if the server actually enforces deduplication. A common design:

1. The client generates a unique **requestId** for the *business intent*, persisting it when needed; it keeps the same key across retries of that intent.
2. The server checks the key in a datastore with a uniqueness constraint; if already finished, it returns the stored result instead of executing again.
3. If the key is still in progress, the server returns an in-progress status or lets the client query later; concurrent duplicate arrivals must have defined behavior.
4. Recording the key, outcome state, and side effects should be coordinated atomically when possible (e.g., within the same transaction), or use durable recovery workflows when crossing external systems.
5. The idempotency store needs a **TTL/retention** long enough to outlive retry windows; expiring keys early risks re-executing an old operation.

~~~mermaid
sequenceDiagram
    participant C as Netty Client
    participant S as Server
    participant D as State Store
    C->>S: REQ(id=abc, create order)
    S->>D: Save abc and order (transaction)
    D-->>S: Commit succeeded
    S--xC: RESP(id=abc, order created) lost
    Note over C: Deadline expires: UNKNOWN
    C->>S: Query status abc / retry with abc
    S->>D: Look up abc
    D-->>S: Completed; orderId=42
    S-->>C: Stored result; orderId=42
~~~

This illustrates an implementation with durable result lookup. The protocol in the previous section only had REQ/RESP; practical reconciliation requires **defining a GET_STATUS operation** or equivalent status API. Business-level "exactly once" does not emerge just because Netty's write succeeded or TCP delivers ordered bytes.

### Backoff, Retry Caps, and Circuit Breakers

For retryable errors, enforce a **max attempt count**, **overall deadline**, **exponential backoff with jitter**, and the ability to **stop retrying** when downstream is overloaded. For instance, randomized delays around 100 ms, 200 ms, and 400 ms reduce the risk of synchronized retry storms across clients.

Never retry inside **exceptionCaught** in a tight loop. Use a scheduler or dedicated retry component; check the overall deadline before each attempt. If outbound queues are backed up and **Channel.isWritable()** is false, firing more duplicate requests increases memory pressure and cascading timeouts. Never auto-retry commands with side effects unless deduplication exists or the user is guided to check status first.

## 7. Connection Errors and Channel Lifecycle Management

### TCP FIN, RST, and Half-Open Connections

- **FIN** indicates normal closure of one TCP transmission direction; the application must manage Channel lifecycle and resolve/clean up pending requests.
- **RST** indicates an aborted/reset connection; it may surface as read/write exceptions or Channel closure, without telling what the remote app already executed.
- **Half-open connection** occurs when one side loses connectivity without the other noticing (e.g., power loss or cable cut). TCP **SO_KEEPALIVE** can help detect this under certain conditions, but default OS intervals are usually far too long for short API SLAs.
- **Application heartbeats** verify session liveness, though a heartbeat reply does not prove any specific business request committed.

With TLS, handshake failures must be classified before sending application data, and mid-session SSL/TLS errors can likewise leave pending requests UNKNOWN. Place **SslHandler** in the right pipeline position for encryption/decryption, enforce handshake deadlines, and avoid blocking I/O in callbacks.

### Table of Typical Signal Handling

| Signal | Where observed? | Safe interpretation |
| --- | --- | --- |
| Connect refused or connect timeout | Connect future listener | No request was sent on this failed connection attempt |
| Write future failed | Write future listener | Inspect transport error; if a side-effecting command was written, treat as potentially UNKNOWN |
| ReadTimeoutException | Pipeline when using ReadTimeoutHandler | Channel idle past threshold; insufficient to determine request outcome |
| WriteTimeoutException | Pipeline when using WriteTimeoutHandler | Write did not complete in time; insufficient to know whether peer received partial data |
| IdleStateEvent | userEventTriggered | Channel idle per watch condition; app decides heartbeat/close |
| channelInactive | Inbound handler | Clean up Channel state; reclassify all pending requests |
| Valid response matching requestId | Inbound handler after codec | Complete request per application reply semantics |

Always inspect the actual **cause** on error: connection lost, connection refused, local close, decoder error, timeout, or handshake error each call for different investigations. However, **an exception message is never proof of server commit state**.

## 8. Managing Memory and Latency Under High Load

Widespread timeouts can originate on the client itself: blocked EventLoops, long work queues, full outbound buffers, or large GC pauses. Blindly raising timeouts can mask the root bug.

In Netty:

- Never call **Future.sync()/await()**, synchronous database queries, **Thread.sleep()**, or heavy CPU work on an EventLoop; offload blocking tasks to a bounded executor and return results asynchronously.
- For reference-counted **ByteBuf**s, track buffer ownership after writes or forwarding. Never access a ByteBuf after **release()**; if retaining beyond **SimpleChannelInboundHandler**'s callback, manage **retain()/release()** or copy appropriately.
- Use **WriteBufferWaterMark**, **channelWritabilityChanged**, and **Channel.isWritable()** to throttle message generation. Request deadlines should include queue wait time if the SLA covers end-to-end.
- Bound pending request maps, frame sizes, and connection counts. If pending maps or queues grow unboundedly, a slow peer can trigger out-of-memory failures.
- Attach correlation IDs to client/server logs, separating **connect latency**, **write latency**, **response latency**, **timeout count**, **in-flight count**, **late response count**, **retry count**, and **unknown outcome count**.

The EventLoop's ability to handle many connections only holds when callbacks stay short and pending work is bounded.

## 9. Testing Failures and Unknown Outcomes

Do not test only "connect succeeds and reply arrives"—deliberately inject failures:

| Test scenario | Expected client result | What to verify |
| --- | --- | --- |
| Server not listening on connect | Connect future fails | No pending request created and no unintended business retries |
| Server listening but never replies | Request deadline expires → UNKNOWN | Timer frees pending entry; EventLoop continues serving other Channels |
| Server executes then drops reply | UNKNOWN then status lookup succeeds | Retrying with same idempotency key causes no new side effect |
| Reply arrives after deadline | Timeout state returned to caller preserved | Future not completed twice; late-response metric recorded |
| Server closes socket while pending | channelInactive → UNKNOWN | All pending entries resolved/cleaned up |
| Multiple requests on same connection, replies out of order | Each request matches its own reply | No reliance on send order when protocol allows multiplexing |
| Client sends fast, server reads slowly | Outbound queue grows and writability flips | Backpressure policy and memory caps engage |
| Handler task blocks EventLoop | Deadlines/latencies spike abnormally | Detected and blocking work moved to executor |

**EmbeddedChannel** works well for verifying handlers, codecs, `ByteBuf` releases, and responses to inbound/outbound events in memory. For timers, control simulated time and scheduled tasks using appropriate testing APIs. To test real TCP connects, disconnects, TLS, and end-to-end backpressure, add integration tests with a real server or fault-injection environment.

### Self-Assessment Questions

1. What do **connectFuture.isSuccess()** and **writeFuture.isSuccess()** confirm? What do they fail to confirm?
2. A server committed a transaction, yet the reply was lost. Why must the client label the error UNKNOWN?
3. On a connection with multiple concurrent requests, why doesn't **ReadTimeoutHandler** replace per-requestId deadlines?
4. When a client retries with the same idempotency key, what storage and synchronization rules does the server need to prevent duplicate execution?
5. If an EventLoop is blocked for 5 seconds, will a 2-second timer still fire on time? Which metrics should be monitored?
6. With UDP, what changes regarding detecting lost, duplicate, and out-of-order packets?

**Key takeaway:** A timeout only tells you **confirmation was missing within the allotted time**. TCP errors, `ChannelFuture`, and timeout handlers help observe the transport, whereas business outcomes must be proven via protocol replies, correlation IDs, idempotency, and reconciliation mechanisms. Without sufficient proof, keep the state as **UNKNOWN** and recover safely per policy.

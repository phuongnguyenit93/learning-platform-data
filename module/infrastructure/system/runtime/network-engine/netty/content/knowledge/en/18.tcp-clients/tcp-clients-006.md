# Response Correlation and Handling Orphaned Responses

> **Chapter: TCP client**  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — build asynchronous network clients/servers with Netty; understand `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP; manage `ByteBuf`, reference counting, backpressure, TLS, and testing with `EmbeddedChannel`.  
> **Focus:** A TCP client sending multiple requests on the same connection must match every response to the exact waiting caller—even when responses **arrive out of send order**, arrive after timeout/cancellation, are duplicated, or appear across reconnects. Never let a late response mistakenly complete a new request, retain Futures indefinitely, or stall the EventLoop.

## 1. The Problem: Multiple Requests, One TCP Connection

TCP guarantees **byte** ordering on a connection, yet that does not mean a server always finishes processing requests in arrival order. A server can emit responses in a different order if it processes requests concurrently.

Example client sends:

~~~text
T0: send request #101 (slow query)
T1: send request #102 (fast query)
T2: receive response #102
T3: timeout request #101
T4: receive response #101 (too late)
~~~

If the client matches responses to "the first request in a queue", it may hand #102's result to the caller waiting on #101. If it keeps #101 in the map after timeout, memory can grow without bound. If it reuses ID #101 for another request, the late response can be delivered **to the wrong caller**.

The proper model attaches a **correlation ID** to each request, which the server echoes back in the response:

~~~mermaid
sequenceDiagram
    participant A as Caller A
    participant C as Netty TCP Client
    participant S as TCP Server
    participant B as Caller B
    A->>C: send() creates ID 101, Future A
    C->>S: 101|ECHO|slow
    B->>C: send() creates ID 102, Future B
    C->>S: 102|ECHO|fast
    S-->>C: 102|OK|fast
    C-->>B: Complete Future B
    Note over C: Timeout ID 101; remove pending
    C-->>A: Future A fails due to timeout
    S-->>C: 101|OK|slow
    Note over C: No waiter left for ID 101
    Note over C: Ignore or handle per policy, DO NOT reassign
~~~

**Key rule:** Responses are matched by ID, **not** by `channelRead` order, TCP read counts, or `ChannelFuture` ordering.

## 2. Why Isn't TCP Ordering Enough?

TCP only guarantees bytes sent on the same connection arrive in the exact order sent. Distinguish three orders:

| Order | Determined By | Always Identical? |
|---|---|---|
| Order requests are written to stream by client | Client and actual write sequence | Does not determine completion order |
| Order server finishes processing requests | Executors/business services | Can differ from request order |
| Order responses are written to stream by server | Server application | Can differ from request order if protocol allows |

If a protocol **mandates FIFO responses**, the server must preserve that order or allow only one outstanding request. When a protocol allows multiplexing, the client needs correlation IDs.

### 2.1. TCP Framing Differs from Correlation

Framing answers:

> "Where are the boundaries of a message?"

Correlation answers:

> "Which request does this response belong to, and is anyone still waiting for it?"

Example response bytes on the wire:

~~~text
[4-byte length][101|OK|done]
~~~

`LengthFieldBasedFrameDecoder` extracts payload `101|OK|done`, `StringDecoder` turns bytes into a String, and then the **correlator** parses ID 101 and looks up the waiting request.

Without framing, one `channelRead` may contain half a response or multiple responses. With framing but without correlation, a client can still assign a response to the wrong Future when the server replies out of order.

## 3. Sample Protocol Contract

This lesson uses a text protocol to highlight IDs and ownership. Over TCP:

~~~text
Frame = [4-byte payload length, big-endian][UTF-8 payload]
Max payload: 8192 bytes
~~~

Request payload:

~~~text
requestId|COMMAND|body
~~~

Response payload:

~~~text
requestId|STATUS|body
~~~

Example:

~~~text
Request:  42|ECHO|xin chào
Response: 42|OK|xin chào
~~~

Rules:

- `requestId` is a positive ASCII decimal integer, at most 19 digits, fitting within Java's signed `long`.
- `COMMAND` is an uppercase token such as `ECHO`, `LOOKUP`.
- `STATUS` is an uppercase token such as `OK`, `FAILED`, `NOT_FOUND`.
- `body` may contain `|`; only the first two delimiters define the text header.
- The length header counts **UTF-8 bytes**, not `String.length()`.
- Each response to a request must carry back the **exact ID** sent by the client.
- If the protocol supports server push, it must define a separate namespace/message type; never treat push messages as responses.

This is an illustrative protocol with **no** authentication, version negotiation, or checksums. In real systems, also define TLS, limits, and explicit protocol policies.

### 3.1. Correlation IDs Are Not Authentication

IDs match responses and measure durations, but do not prove access rights. Never use request IDs or IP addresses as user identities; authorization belongs to an authenticated layer.

### 3.2. Over What Timespan Must IDs Be Unique?

At minimum, IDs must be unique among **currently pending** requests on the same connection. To eliminate any risk of assigning a late response to a new request, a stronger policy is:

- IDs **increase monotonically without reuse** across a connection's entire lifetime;
- When IDs approach overflow, **stop sending/reconnect** instead of wrapping back to 1;
- Each reconnect creates a new correlator and a new pending map;
- If protocols/gateways can route responses across sessions, include `sessionId/epoch` in the wire contract to separate connection generations.

Using `System.currentTimeMillis()` as an ID or wrapping modulo a small number does not guarantee uniqueness.

## 4. The Pending Table: Who Is Waiting for a Response?

A client typically keeps:

~~~text
Map<requestId, PendingRequest>

PendingRequest:
    CompletableFuture<Reply> result
    scheduled timeout task
    (optionally deadline, trace, admission lease)
~~~

Send flow:

1. Caller invokes `send(command, body, timeout)`.
2. Client verifies Channel is active, payload length, and in-flight quota.
3. Allocate a fresh non-colliding ID.
4. Put an entry into the pending table **before writing to the socket**.
5. Schedule timeout.
6. Encode and write request with ID.
7. When response arrives, parse ID → look up entry → remove → cancel timer → complete the right Future.

**Why register pending before writing?** With a fast loopback server, the reply can arrive almost immediately. Writing first and adding pending afterward lets the inbound handler see a valid response with no waiter found.

### 4.1. Request State Machine

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> PENDING: Admitted, given ID and timer
    QUEUED --> TERMINAL: Cancel / deadline before send
    PENDING --> SUCCEEDED: Response matching ID
    PENDING --> TIMED_OUT: Deadline expired
    PENDING --> CANCELLED: Caller cancel
    PENDING --> FAILED: Write error / channel inactive
    SUCCEEDED --> [*]
    TIMED_OUT --> [*]
    CANCELLED --> [*]
    FAILED --> [*]
    TERMINAL --> [*]
~~~

Invariant: each request transitions to **one terminal state**. If a timeout and response arrive nearly simultaneously, whichever removes the entry from the map first determines the final outcome.

### 4.2. Scenario Handling Table

| Event | Still in Pending? | Action |
|---|---|---|
| Response matching ID, before timeout | Yes | Remove, cancel timer, complete Future |
| Response with unknown ID | No | Unmatched metric, drop or close per policy |
| Response after timeout | No | Never complete a new Future; treat as orphan |
| Response after caller cancel | No | Never resurrect cancelled request |
| Duplicate response for completed ID | No | Duplicate/unmatched; never complete twice |
| Write failure | Possibly | Remove, cancel timer, fail matching Future |
| Channel closes | Many entries | Fail all pending, cancel timers |
| Reused ID | May mismatch | **Design to avoid reuse**, never rely on luck |

## 5. Why Use EventLoop Confinement?

`channelRead0`, `channelInactive`, write listeners, and scheduled timeout tasks on a Channel can all run on the Channel's EventLoop. We adopt the model:

> **All reads/writes to `pending`, ID increments, and correlation counter updates run on the Channel's own EventLoop.**

This lets us use a plain `HashMap` instead of juggling locks:

~~~text
Caller thread A ─┐
Caller thread B ─┼→ ctx.executor().execute(...) → Channel EventLoop
Caller thread C ─┘                                 │
                                    HashMap pending, nextId
                                    │       │       │
                            write callback timeout inbound
                                    └── same EventLoop ──┘
~~~

This does **not** force `CompletableFuture` to run user callbacks only on the EventLoop. Users can call `cancel()` from any thread, and completion callbacks run on whichever thread completes the Future. Hence all external map operations must be submitted onto the EventLoop.

### 5.1. Danger of Completing CompletableFuture on the EventLoop

`CompletableFuture.complete(...)` can execute callers' **non-async** `thenApply`/`whenComplete` callbacks directly on the completing thread—the EventLoop. If user callbacks perform blocking JDBC or heavy CPU work, the correlator itself stalls all I/O.

Callers should write:

~~~java
client.send("ECHO", "hello", Duration.ofSeconds(2))
    .whenCompleteAsync((reply, error) -> {
        // Application work, never running on Netty EventLoop.
        consumeOnApplicationExecutor(reply, error);
    }, applicationCallbackExecutor);
~~~

`applicationCallbackExecutor` must be managed, have a bounded queue, and handle rejections per contract. A stricter production design exposes callback APIs that the adapter dispatches onto a private executor rather than letting callers attach arbitrary synchronous callbacks.

**Never call** `future.get()`, `join()`, or `sync()` inside `channelRead0` or EventLoop callbacks to await business responses.

## 6. Pure-Java Wire Codec for Responses

Before designing the handler, separate wire parsing from Channel management.

~~~java
// Reply.java
import java.util.Objects;

public final class Reply {
    private final long id;
    private final String status;
    private final String body;

    public Reply(long id, String status, String body) {
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }
        this.id = id;
        this.status = Objects.requireNonNull(status);
        this.body = Objects.requireNonNull(body);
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

~~~java
// ReplyWire.java
public final class ReplyWire {
    private ReplyWire() {}

    public static Reply parse(String wire) {
        if (wire == null) {
            throw new IllegalArgumentException("null response");
        }

        int a = wire.indexOf('|');
        int b = a < 0 ? -1 : wire.indexOf('|', a + 1);

        if (a < 1 || a > 19 || b <= a + 1) {
            throw new IllegalArgumentException("bad response shape");
        }

        String idText = wire.substring(0, a);
        for (int i = 0; i < idText.length(); i++) {
            char c = idText.charAt(i);
            if (c < '0' || c > '9') {
                throw new IllegalArgumentException("non-decimal id");
            }
        }

        final long id;
        try {
            id = Long.parseLong(idText);
        } catch (NumberFormatException overflow) {
            throw new IllegalArgumentException("id overflow", overflow);
        }
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }

        String status = wire.substring(a + 1, b);
        if (!status.matches("[A-Z_]{1,24}")) {
            throw new IllegalArgumentException("bad status");
        }

        return new Reply(id, status, wire.substring(b + 1));
    }
}
~~~

### 6.1. Validating ID and Status Fields

The parser bounds ID length and accepts only ASCII decimals rather than arbitrarily parsing multi-million-character strings. The framing decoder caps total payload size, yet key fields still need explicit validation.

The `body` preserves everything after the second delimiter, including extra `|` characters—e.g., `77|OK|a|b|c` yields `body() == "a|b|c"`.

### 6.2. The Correlator Does Not Interpret Business Logic in the Body

The correlator only checks `requestId` and protocol-valid response syntax. What `status == NOT_FOUND` means belongs to the application contract; the caller or service adapter decides whether to treat it as success or a business error. Never use `status` as a lookup key in the pending map.

## 7. ResponseCorrelationHandler: Complete Sample Implementation

This handler manages **one** TCP Channel using Netty 4.1.x, Java 11+. It includes:

- Pending table keyed by request ID;
- Monotonically increasing IDs never reused within the connection;
- In-flight quota;
- Timeouts measured with `System.nanoTime()` from API call time;
- `ChannelFuture` write failure handling;
- Caller-thread cancellation dispatched onto the EventLoop;
- Out-of-order, duplicate, and orphan responses;
- Cleanup on Channel inactive or handler removed.

Place this handler at the tail of the child/client pipeline so inbound messages are Strings and outbound writes start from the business context.

~~~java
// ResponseCorrelationHandler.java
import io.netty.buffer.ByteBufUtil;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.nio.channels.ClosedChannelException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class ResponseCorrelationHandler
        extends SimpleChannelInboundHandler<String> {

    private static final int MAX_PAYLOAD_BYTES = 8192;
    private static final Duration MAX_TIMEOUT =
        Duration.ofSeconds(60);

    private static final class Pending {
        final CompletableFuture<Reply> result;
        ScheduledFuture<?> timeout;

        Pending(CompletableFuture<Reply> result) {
            this.result = result;
        }
    }

    private final Map<Long, Pending> pending = new HashMap<>();
    private final int maxInFlight;

    // Access nextId and pending only on owner EventLoop.
    private long nextId = 1;
    private long unmatchedResponses;

    private volatile ChannelHandlerContext context;

    public ResponseCorrelationHandler(int maxInFlight) {
        if (maxInFlight < 1) {
            throw new IllegalArgumentException("maxInFlight must be >= 1");
        }
        this.maxInFlight = maxInFlight;
    }

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        this.context = ctx;
    }

    /**
     * Thread-safe API callable from outside the EventLoop.
     * Future completes asynchronously or fails with cause.
     */
    public CompletableFuture<Reply> send(
            String command, String body, Duration timeout) {

        CompletableFuture<Reply> result = new CompletableFuture<>();

        final long timeoutNanos;
        try {
            Objects.requireNonNull(command, "command");
            Objects.requireNonNull(body, "body");
            Objects.requireNonNull(timeout, "timeout");

            if (!command.matches("[A-Z_]{1,16}")) {
                throw new IllegalArgumentException("invalid command");
            }
            if (timeout.isZero() || timeout.isNegative()
                    || timeout.compareTo(MAX_TIMEOUT) > 0) {
                throw new IllegalArgumentException("invalid timeout");
            }
            timeoutNanos = timeout.toNanos();
        } catch (RuntimeException invalid) {
            result.completeExceptionally(invalid);
            return result;
        }

        // Start deadline before enqueueing onto the EventLoop.
        final long started = System.nanoTime();
        ChannelHandlerContext ctx = context;

        if (ctx == null) {
            result.completeExceptionally(
                new IllegalStateException("Channel handler not ready"));
            return result;
        }

        try {
            ctx.executor().execute(
                () -> sendOnEventLoop(
                    ctx, command, body, timeoutNanos, started, result));
        } catch (RejectedExecutionException shuttingDown) {
            result.completeExceptionally(shuttingDown);
        }

        return result;
    }

    private void sendOnEventLoop(
            ChannelHandlerContext ctx,
            String command,
            String body,
            long timeoutNanos,
            long started,
            CompletableFuture<Reply> result) {

        // Caller may have cancelled before the task executed.
        if (result.isDone()) {
            return;
        }

        long remaining = timeoutNanos - (System.nanoTime() - started);
        if (remaining <= 0) {
            result.completeExceptionally(
                new TimeoutException("expired before write"));
            return;
        }

        if (!ctx.channel().isActive()) {
            result.completeExceptionally(new ClosedChannelException());
            return;
        }

        if (pending.size() >= maxInFlight) {
            result.completeExceptionally(
                new RejectedExecutionException(
                    "too many in-flight requests"));
            return;
        }

        // Never reuse IDs within Channel lifetime.
        if (nextId <= 0) {
            result.completeExceptionally(
                new IllegalStateException(
                    "request ID exhausted; reconnect required"));
            return;
        }
        long id = nextId++;
        String wire = id + "|" + command + "|" + body;

        // Validate UTF-8 bytes, not String.length().
        if (ByteBufUtil.utf8Bytes(wire) > MAX_PAYLOAD_BYTES) {
            result.completeExceptionally(
                new IllegalArgumentException("request frame too large"));
            return;
        }

        Pending entry = new Pending(result);

        // Register pending BEFORE write.
        pending.put(id, entry);

        try {
            entry.timeout = ctx.executor().schedule(
                () -> failPending(
                    id, new TimeoutException("request " + id + " timed out")),
                remaining,
                TimeUnit.NANOSECONDS
            );

            // cancel() can be invoked from any caller thread.
            // Never touch HashMap directly inside that callback.
            result.whenComplete((ignored, error) -> {
                if (result.isCancelled()) {
                    try {
                        ctx.executor().execute(
                            () -> removeIfSame(id, entry));
                    } catch (RejectedExecutionException shuttingDown) {
                        // Channel is shutting down; channelInactive/
                        // handlerRemoved cleans up pending entries per lifecycle.
                    }
                }
            });

            if (result.isCancelled()) {
                removeIfSame(id, entry);
                return;
            }

            ctx.writeAndFlush(wire)
               .addListener((ChannelFutureListener) future -> {
                   if (!future.isSuccess()) {
                       Throwable why = future.cause() != null
                           ? future.cause()
                           : new ClosedChannelException();
                       failPending(id, why);
                   }
               });

        } catch (RuntimeException submissionFailure) {
            failPending(id, submissionFailure);
        }
    }

    private void removeIfSame(long id, Pending expected) {
        if (pending.get(id) != expected) {
            return;
        }
        pending.remove(id);
        cancelTimer(expected);
        // Caller already cancelled CompletableFuture; do not re-complete.
    }

    private void failPending(long id, Throwable failure) {
        Pending entry = pending.remove(id);
        if (entry == null) {
            // Response may have won, or already timed out/cancelled.
            return;
        }
        cancelTimer(entry);
        entry.result.completeExceptionally(failure);
    }

    private static void cancelTimer(Pending entry) {
        if (entry.timeout != null) {
            entry.timeout.cancel(false);
        }
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String wire) {

        final Reply reply;
        try {
            reply = ReplyWire.parse(wire);
        } catch (IllegalArgumentException malformed) {
            // Protocol violation: never guess IDs or assign
            // a malformed response to an arbitrary caller.
            ctx.close();
            return;
        }

        Pending entry = pending.remove(reply.id());
        if (entry == null) {
            // No waiter: timed out/cancelled/duplicate/unknown ID.
            unmatchedResponses++;
            // Demo policy: drop and count. May close past a threshold
            // if protocol is strict or attack is suspected.
            return;
        }

        cancelTimer(entry);
        entry.result.complete(reply);
    }

    private void failAll(Throwable reason) {
        if (pending.isEmpty()) {
            return;
        }
        ArrayList<Pending> abandoned =
            new ArrayList<>(pending.values());
        pending.clear();

        for (Pending entry : abandoned) {
            cancelTimer(entry);
            entry.result.completeExceptionally(reason);
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        failAll(new ClosedChannelException());
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        this.context = null;
        failAll(new IllegalStateException("correlator removed"));
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        failAll(cause);
        ctx.close();
    }

    /**
     * Call only from owner EventLoop; for diagnostics/unit tests.
     */
    public int pendingCountOnEventLoop() {
        return pending.size();
    }

    public long unmatchedCountOnEventLoop() {
        return unmatchedResponses;
    }
}
~~~

### 7.1. Why Is Pending Added Before ctx.writeAndFlush?

If the server responds very fast, the response may arrive immediately after the outbound request is written. The map must hold the ID before `writeAndFlush`; otherwise the response becomes unmatched even though the server had no error.

### 7.2. Why Compute the Deadline From send() Rather Than Only From Write?

If the EventLoop is busy, the send task can sit in the queue briefly. Starting the timeout only after the task starts running lets the client exceed the caller's expected deadline.

The sample captures `System.nanoTime()` when the API is called, then computes `remaining` on the EventLoop. If the deadline already expired before admission, the Future fails **without writing to the socket**. `System.nanoTime` is a clock for **elapsed intervals**, never for generating request IDs.

### 7.3. Why Use One HashMap on the EventLoop?

All removal paths:

- Response matching ID;
- Timeout timer;
- Cancellation;
- Write failure;
- Channel inactive;
- Handler removed;

are routed onto the EventLoop. They do not contend for `HashMap` locks. Thus, if a timeout runs before the response, the response simply sees a missing ID. If the response wins, the timer is cancelled and any late timer callback finds no entry to fail.

### 7.4. Cancellation Does Not Recall an Already-Sent Request

`CompletableFuture.cancel(...)` tells the caller not to wait anymore and makes the correlator drop the entry. If bytes already hit the socket, the server **can still process them and produce side effects**. Stopping server execution requires a dedicated `CANCEL|requestId` message and server contract; even then, cancellation is best-effort and cannot guarantee rolling back committed business work.

### 7.5. Why Not Unconditionally Use ConcurrentHashMap?

`ConcurrentHashMap` makes single map operations thread-safe, but does not enforce atomicity across:

~~~text
Register pending
  + schedule timer
  + write Future
  + cancel
  + response
  + cleanup
~~~

You need an **owner** to decide atomic lifecycle transitions. EventLoop confinement is the natural choice for a single Channel. If a design uses a concurrent map instead, you must still specify exact `remove(id, expected)` semantics and define who wins when timeout/cancel/response contend.

### 7.6. Limitations of the Example

This code demonstrates ownership and correlation. A production implementation also needs retry policies, low-cardinality metrics, callback executor controls, byte-based traffic quotas, tracing, executor shutdown tests, and strict orphan policies. Each Channel needs **a fresh correlator instance**; a handler holding `pending` must never be marked `@Sharable` or reused across Channels.

## 8. Complete TCP Client Bootstrap

The client connects to a server supporting the same wire protocol. In Netty, `Bootstrap` is for clients and `ServerBootstrap` is for servers.

~~~java
// CorrelatedTcpClientDemo.java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class CorrelatedTcpClientDemo {
    private static final int MAX_PAYLOAD = 8192;

    public static void main(String[] args) throws Exception {
        EventLoopGroup group = new NioEventLoopGroup(1);
        ResponseCorrelationHandler correlator =
            new ResponseCorrelationHandler(128);

        Channel channel = null;
        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
                .option(ChannelOption.TCP_NODELAY, true)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frameIn",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_PAYLOAD + 4, 0, 4, 0, 4))
                            .addLast("frameOut",
                                new LengthFieldPrepender(4))
                            .addLast("stringIn",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("stringOut",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("correlator", correlator);
                    }
                });

            // Wait for connection on main thread, not EventLoop.
            channel = bootstrap.connect("127.0.0.1", 9000)
                .sync().channel();

            CompletableFuture<Reply> first = correlator.send(
                "ECHO", "slow", Duration.ofSeconds(2));
            CompletableFuture<Reply> second = correlator.send(
                "ECHO", "fast", Duration.ofSeconds(2));

            // Wait on MAIN; never call join/get in channelRead0.
            CompletableFuture.allOf(first, second)
                .get(5, TimeUnit.SECONDS);

            System.out.println(first.getNow(null).body());
            System.out.println(second.getNow(null).body());

        } finally {
            if (channel != null) {
                channel.close().syncUninterruptibly();
            }
            group.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### 8.1. Inbound Pipeline

~~~text
TCP socket bytes
  → LengthFieldBasedFrameDecoder:
      complete frame -> payload ByteBuf, incomplete -> keep cumulation
  → StringDecoder(UTF-8):
      payload ByteBuf -> String
  → ResponseCorrelationHandler:
      parse id -> pending.get/remove -> caller's Future
~~~

### 8.2. Outbound Pipeline

~~~text
Correlator.ctx.writeAndFlush("id|COMMAND|body")
  → StringEncoder(UTF-8): String -> ByteBuf
  → LengthFieldPrepender(4): prepend length bytes
  → NioSocketChannel transport
~~~

In `addLast`, `frameOut` sits **before** `stringOut` because outbound travels from context toward head; `StringEncoder` must run before `LengthFieldPrepender`.

### 8.3. Do Not Depend on TCP Read Counts

The server may send three responses in one write or split one response across many writes. `LengthFieldBasedFrameDecoder` handles the byte stream and emits each complete String. The correlator matches **each String by its ID**, never by `channelRead` counts.

### 8.4. Demo Requires a Protocol-Compatible Server

The client code assumes a server at `127.0.0.1:9000` accepting `id|COMMAND|body` and returning `id|STATUS|body` inside 4-byte length-prefixed frames. Do not connect to a different protocol server expecting payloads to decode properly.

## 9. What Is an Orphaned Response?

A response is considered **unmatched/orphan** when it has valid framing/wire syntax yet has no `pending` entry for its ID.

Several causes exist:

1. The request already timed out before the reply arrived.
2. The caller already cancelled the Future.
3. The response was already received once and the server sent a duplicate.
4. The server sent an ID that never existed on the connection.
5. The client already cleaned up the entry due to write failure.
6. A server bug returned the wrong ID in the response.
7. It is a server push, yet the protocol fails to distinguish pushes from responses.
8. A connection/proxy/gateway mixed up sessions or reused IDs.

**Subtlety:** Observing `pending.get(id) == null` is **not enough evidence** to conclude it is definitely a "late response". It could also be an invalid ID or duplicate. Finer classification requires retaining metadata about recently finished IDs.

### 9.1. Policy on Receiving Unmatched Responses

| Policy | When Appropriate | Trade-off |
|---|---|---|
| Drop + metric | Late responses are permitted by contract | Does not immediately catch some protocol bugs |
| Bounded tombstones + metric | Need to distinguish timeout/cancel/duplicate briefly | Adds memory/TTL management |
| Close Channel if ID was never issued | Strict protocol, risk of injection/misalignment | May close valid connections over late responses if misclassified |
| Close past unmatched rate threshold | Want to limit misbehaving peers | Requires rate/window policy and false-positive control |
| Separate server push dispatch | Protocol supports unsolicited events | Needs independent message type/namespace |

The example uses **drop + unmatched counter**. In high-security contexts, decide explicitly whether unmatched responses are tolerated or treated as protocol violations.

### 9.2. Bounded Tombstones to Classify Late vs. Duplicate

A system may keep:

~~~text
recentTerminalIds:
    ID 101 -> TIMED_OUT, expiresAt=t+30s
    ID 102 -> COMPLETED, expiresAt=t+30s
    ID 103 -> CANCELLED, expiresAt=t+30s
~~~

If response 101 arrives: we know it's late. If response 102 arrives again: we know it's a duplicate. If response 999 was never issued: suspect protocol violation.

However, this cache needs **max entries, TTL, and eviction**; never retain all historical IDs endlessly, or diagnostic tracking becomes a memory leak.

### 9.3. Never Route Orphans to the "Next Waiting" Queue

A wrong approach:

~~~java
// WRONG for protocols allowing out-of-order replies.
CompletableFuture<Reply> first = waitingQueue.poll();
first.complete(incomingReply);
~~~

If the first request timed out without removing its entry, or the server processed out of order, FIFO matching breaks. Even if a reply has a valid ID, it may complete only the Future **with the same ID**.

## 10. Race Condition: Response, Timeout, and Cancel Simultaneously

Three events can compete:

~~~text
              ┌─ Response arrives: 101|OK|done
pending[101] ─┼─ Timeout at deadline
              └─ Caller.cancel()
~~~

### 10.1. One EventLoop as Arbitrator

Every event is dispatched to the EventLoop. The EventLoop executes removal operations sequentially:

~~~java
Pending p = pending.remove(id);
if (p == null) {
    // Another event already won; do not complete twice.
    return;
}
~~~

If response wins: Future succeeds, timer cancelled. If timeout wins: Future fails with timeout, later response counted as orphan. If cancel wins: Future is already cancelled, entry and timer cleaned up. When a late write failure arrives, the handler sees the ID absent from the map and does not overwrite the outcome.

### 10.2. Cancellation Does Not Guarantee Stopping an In-Progress Write

A caller can cancel just as `sendOnEventLoop` prepares `writeAndFlush`. Checking `result.isCancelled()` reduces unnecessary sends, yet a tiny window remains between the check and handing off to Netty. Once bytes are sent, caller cancellation cannot recall server work.

The right mindset is treating cancellation as **stopping local waiting**, while remote cancellation requires a separate protocol message and remains best-effort.

### 10.3. Timeout Does Not Prove Server Failure

A timeout can occur because:

- Server has not processed yet;
- Server is taking a long time;
- Server already committed but hasn't written the response;
- Response is delayed on the network;
- Client EventLoop is overloaded;
- Client received bytes but hasn't decoded them yet;
- Local deadline was too tight.

Hence, **never unconditionally retry operations with side effects**. Clients need idempotency keys and application-level retry policies.

### 10.4. Counting Error Outcomes by Cause

Metrics should be separated:

- `request_timeout_total`;
- `request_cancel_total`;
- `request_write_failed_total`;
- `pending_on_disconnect_total`;
- `response_unmatched_total`;
- `response_malformed_total`;
- `pending_requests_current`.

Never attach `requestId` as a metric label, as cardinality grows unbounded.

## 11. Write Future Differs from Response Future

When sending a request, there are two Futures with different meanings:

| Future | Source | What Success Means |
|---|---|---|
| `ChannelFuture` from `writeAndFlush` | Netty outbound | Write finished per Netty's I/O contract |
| `CompletableFuture<Reply>` of request | Client correlator | Matching response for request ID received before deadline |

`writeAndFlush` success **does not prove** the server processed the request, let alone committed a business transaction. Conversely, a failed write Future still may not tell you precisely how many bytes the peer received before the connection broke.

### 11.1. Handling Write Failures

If the write Future fails:

1. Look up the pending entry by ID;
2. Remove the entry if still present;
3. Cancel timeout;
4. Call `completeExceptionally` on that specific request Future;
5. Do not fail other requests if they remain valid—unless the Channel also closes.

If the Channel becomes inactive, clean up **all** pending entries because no valid responses can arrive on that connection anymore.

### 11.2. A Response Can Arrive Before the Write Completion Callback

On very fast paths, the response callback can run right around write completion. Because the pending entry was registered beforehand, the response still locates the right Future. Any later write failure listener sees the entry gone and will not overwrite the completed result.

The principle is **first terminal event wins** per correlator policy, rather than every callback trying to force `complete(...)`.

## 12. Disconnect, Reconnect, and Connection Generations

When a Channel becomes inactive:

~~~text
ChannelInactive
  → failAll(new ClosedChannelException())
  → cancel all scheduled timers
  → clear pending map
  → release app-owned resources if any
  → close/reconnect per external policy
~~~

### 12.1. Never Blindly Migrate Pending Entries to a New Connection

A request that wrote part or all of its bytes onto an old connection has an **unknown** status from the client's perspective. Blindly moving the same Future onto a new Channel and resending can cause the server to execute side effects twice.

Proper policy depends on command type:

- **Read-only/idempotent:** can retry within overall deadline and retry budget.
- **Side-effecting:** safe to retry only if the server supports idempotency keys/deduplication per contract.
- **Indeterminate state:** return an ambiguous outcome error to the caller or let the caller query status via another API.

### 12.2. Epoch/Session Tokens

Per connection, you can assign:

~~~text
connectionEpoch = random/session-unique identifier
requestId = monotonically increasing within epoch
correlation key = (connectionEpoch, requestId)
~~~

In standard point-to-point TCP client/server setups, stale responses on a closed Channel cannot enter a new Channel. However, with proxies, multiplexing, retry gateways, rebinds, or session-routed protocols, epochs prevent misrouting results from an older generation.

If the wire contract supports epochs, the server must echo both epoch and ID. Do not attach an epoch solely in client memory while omitting it on the wire and assuming all misrouting is prevented.

### 12.3. Never Generate IDs Using Short Timestamps

IDs like `System.currentTimeMillis() % 10000` repeat frequently. Under high load, two requests can share a timestamp; after timeouts, late responses easily collide with new IDs. Keeping a per-session counter and stopping before overflow is simpler.

## 13. Server Push, Streaming, and Multiple Responses per Request

The `one request → one terminal response` design is a choice for **this lesson's protocol**. For server push or streaming:

- Add message types: `RESPONSE`, `EVENT`, `CHUNK`, `END`;
- The correlator must know which response is terminal;
- One request can yield multiple chunks before finishing;
- Flow control, cancellation, and quotas become more complex;
- Never complete the Future upon the first chunk if the contract requires the full stream.

Example:

~~~text
101|CHUNK|part-1
101|CHUNK|part-2
101|END|
~~~

A single `CompletableFuture<Reply>` cannot represent unbounded streaming results. Use a `Publisher/Subscriber` or streaming API with backpressure and a dedicated state machine.

**Never** treat every message lacking a pending ID as "junk" if the protocol defines server push; classify message type **before** querying the pending map.

## 14. Bounded In-Flight, Timeouts, and Backpressure

The correlation map is a logical queue of waiting requests. Leaving it unbounded builds pressure on the heap, timeout tasks, and buffers whenever the server slows down.

### 14.1. Bounds to Enforce

| Bound | Risk If Missing | Owner |
|---|---|---|
| Maximum frame payload | Huge inbound payloads | Frame decoder |
| Maximum in-flight per Channel | `pending` grows forever | Correlator |
| Total requests across client pool | N Channels accumulate too much | Client pool/admission controller |
| Request timeout/deadline | Futures wait forever | Correlator/application |
| Outbound write buffer watermarks | Slow remote reader | Netty Channel |
| Callback executor queue | User callbacks stall EventLoop | Client API/application |
| Retry budget | Retry storm during outages | Application retry layer |
| Tombstone cache limit | Diagnostic history leaks memory | Metrics/correlator |

### 14.2. In-Flight Quota Does Not Replace Outbound Quota

An 8 KiB payload limit with 128 in-flight still allows >1 MiB of queued data on a single connection when sending continuously. `Channel.isWritable()` reflects outbound pending bytes against watermarks, while application queues must also be bounded separately.

Example:

~~~java
if (!channel.isWritable()) {
    // Reject or defer sending per bounded queue/admission policy.
}
~~~

Never use `Thread.sleep` or synchronous Future waits to wait for the Channel to become writable; that blocks the EventLoop.

### 14.3. Do Not Flood an Overloaded EventLoop with Retries

When many pending requests time out together, automatic retries can create an even larger burst of writes. Use jitter, exponential backoff, retry caps, global rate limits, and circuit breakers where appropriate. Retry policy belongs in application/client orchestration, not pure ID matching logic.

## 15. ByteBuf Ownership: The Correlator Should Receive DTOs/Strings

Recommended pipeline:

~~~text
TCP ByteBuf
  → LengthFieldBasedFrameDecoder
  → StringDecoder
  → ResponseCorrelationHandler (Reply parser)
  → CompletableFuture<Reply>
~~~

`StringDecoder` decodes the ByteBuf and handles input release per codec contract. The correlator receives `String` and parses it into an immutable `Reply`, avoiding holding `ByteBuf`s across timeouts/retries. Outbound goes from String through `StringEncoder` and `LengthFieldPrepender`; after `ctx.writeAndFlush`, Netty manages the outbound buffer.

### 15.1. If a Binary Protocol Must Retain ByteBufs

If responses must be processed asynchronously while the decoder emits `ByteBuf`:

- `SimpleChannelInboundHandler<ByteBuf>` auto-releases after the callback by default;
- Do not store `msg` in the Future without `retain`/copy;
- Preferably parse metadata/body into an immutable object when payloads are small enough;
- If keeping a retained buffer, tie it to a Pending lease and release it across success, timeout, cancel, write failure, and Channel close;
- `retainedSlice/retainedDuplicate` extends lifetime without copying bytes and is not automatically thread-safe;
- Never re-release messages already handed off via `writeAndFlush`.

Each lifecycle tracks two resources: the **request Future** and the **buffer/queue lease**. Removing a Future from the map does not free pooled memory if the application still holds separate buffers.

## 16. Simulating an Out-of-Order Server

To observe out-of-order behavior with a test Netty server, the business handler can delay each request differently:

~~~java
// Illustrates a handler for a mock server using matching frame/text codecs.
public final class ReorderingEchoHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String request) {

        int first = request.indexOf('|');
        int second = first < 0 ? -1
            : request.indexOf('|', first + 1);

        if (first < 1 || second < 0) {
            ctx.close();
            return;
        }

        String id = request.substring(0, first);
        String body = request.substring(second + 1);
        long delayMs = "slow".equals(body) ? 150 : 10;

        ctx.executor().schedule(() -> {
            if (ctx.channel().isActive()) {
                ctx.writeAndFlush(id + "|OK|" + body);
            }
        }, delayMs, TimeUnit.MILLISECONDS);
    }
}
~~~

This is an educational mock handler: import `SimpleChannelInboundHandler`, `ChannelHandlerContext`, and `TimeUnit` from Netty/Java, place it after the frame decoder and `StringDecoder`, and place `LengthFieldPrepender`/`StringEncoder` before it on the outbound path.

Receiving `1|ECHO|slow` before `2|ECHO|fast`, the server can reply `2|OK|fast` first. The client still completes the right Futures by response ID.

### 16.1. Scheduler Is Not for Blocking Work

The example uses `EventLoop.schedule` solely to delay a lightweight callback. Never put blocking database queries inside scheduled callbacks. Use an async service or bounded worker executor when business logic is genuinely slow.

## 17. Unit Testing ReplyWire Before Opening a Channel

Separating the parser allows checking content errors without Netty:

~~~java
// ReplyWireTest.java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class ReplyWireTest {
    @Test
    void preservesBodyContainingPipe() {
        Reply r = ReplyWire.parse("42|OK|hello|netty");
        assertEquals(42, r.id());
        assertEquals("OK", r.status());
        assertEquals("hello|netty", r.body());
    }

    @Test
    void rejectsInvalidAndOverflowingIds() {
        assertThrows(IllegalArgumentException.class,
            () -> ReplyWire.parse("abc|OK|x"));
        assertThrows(IllegalArgumentException.class,
            () -> ReplyWire.parse("0|OK|x"));
        assertThrows(IllegalArgumentException.class,
            () -> ReplyWire.parse(
                "9999999999999999999|OK|x"));
    }

    @Test
    void rejectsMissingStatusSeparator() {
        assertThrows(IllegalArgumentException.class,
            () -> ReplyWire.parse("42|OK"));
    }

    @Test
    void allowsEmptyResponseBody() {
        Reply r = ReplyWire.parse("7|OK|");
        assertEquals("", r.body());
    }
}
~~~

**Note:** These tests check only String wire formatting, not TCP framing. Byte fragmentation/coalescing is tested in `EmbeddedChannel` with the decoder.

## 18. EmbeddedChannel Testing for Correlation and Orphans

`EmbeddedChannel` runs the pipeline without real sockets. We must test **out-of-order responses**, timeouts, cancellations, disconnects, malformed responses, duplicates, and multi-frame reads.

### 18.1. Helper to Build a Realistic Client Pipeline

~~~java
// CorrelatorEmbeddedTest.java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

final class CorrelatorEmbeddedTest {
    private static final int MAX = 8192;

    private static EmbeddedChannel channel(
            ResponseCorrelationHandler handler) {
        return new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                MAX + 4, 0, 4, 0, 4),
            new LengthFieldPrepender(4),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            handler
        );
    }

    private static ByteBuf wire(String response) {
        byte[] b = response.getBytes(StandardCharsets.UTF_8);
        ByteBuf out = Unpooled.buffer(4 + b.length);
        out.writeInt(b.length);
        out.writeBytes(b);
        return out;
    }

    private static List<Long> takeWrittenIds(EmbeddedChannel channel) {
        // LengthFieldPrepender may emit two ByteBufs
        // (header and payload) for each request.
        ByteBuf joined = Unpooled.buffer();
        try {
            ByteBuf part;
            while ((part = channel.readOutbound()) != null) {
                try {
                    joined.writeBytes(
                        part, part.readerIndex(), part.readableBytes());
                } finally {
                    part.release();
                }
            }

            List<Long> ids = new ArrayList<>();
            while (joined.isReadable()) {
                assertTrue(joined.readableBytes() >= 4);
                int length = joined.readInt();
                assertTrue(length > 0 && length <= MAX);
                assertTrue(joined.readableBytes() >= length);

                String request = joined.readCharSequence(
                    length, StandardCharsets.UTF_8).toString();

                int sep = request.indexOf('|');
                assertTrue(sep > 0);
                ids.add(Long.parseLong(request.substring(0, sep)));
            }
            return ids;
        } finally {
            joined.release();
        }
    }

    @Test
    void outOfOrderRepliesCompleteTheirOwnFutures() {
        ResponseCorrelationHandler handler =
            new ResponseCorrelationHandler(8);
        EmbeddedChannel ch = channel(handler);

        try {
            CompletableFuture<Reply> slow = handler.send(
                "ECHO", "slow", Duration.ofSeconds(5));
            CompletableFuture<Reply> fast = handler.send(
                "ECHO", "fast", Duration.ofSeconds(5));
            ch.runPendingTasks();

            List<Long> ids = takeWrittenIds(ch);
            assertEquals(2, ids.size());
            assertNotEquals(ids.get(0), ids.get(1));

            // Second response arrives first.
            ch.writeInbound(wire(ids.get(1) + "|OK|fast"));
            ch.writeInbound(wire(ids.get(0) + "|OK|slow"));

            assertEquals("fast", fast.join().body());
            assertEquals("slow", slow.join().body());
            assertEquals(0, handler.pendingCountOnEventLoop());
            assertEquals(0, handler.unmatchedCountOnEventLoop());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void lateReplyAfterTimeoutIsUnmatched() {
        ResponseCorrelationHandler handler =
            new ResponseCorrelationHandler(8);
        EmbeddedChannel ch = channel(handler);

        try {
            CompletableFuture<Reply> waiting = handler.send(
                "ECHO", "slow", Duration.ofSeconds(5));
            ch.runPendingTasks();

            long id = takeWrittenIds(ch).get(0);

            // EmbeddedChannel supports test clock for scheduled tasks.
            ch.advanceTimeBy(6, TimeUnit.SECONDS);
            ch.runScheduledPendingTasks();
            ch.runPendingTasks();

            assertTrue(waiting.isCompletedExceptionally());
            assertEquals(0, handler.pendingCountOnEventLoop());

            // Orphan reply must never revive the old Future.
            ch.writeInbound(wire(id + "|OK|late"));
            assertEquals(1, handler.unmatchedCountOnEventLoop());
            assertTrue(waiting.isCompletedExceptionally());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void callerCancellationReleasesPendingEntry() {
        ResponseCorrelationHandler handler =
            new ResponseCorrelationHandler(8);
        EmbeddedChannel ch = channel(handler);

        try {
            CompletableFuture<Reply> waiting = handler.send(
                "ECHO", "cancel-me", Duration.ofSeconds(5));
            ch.runPendingTasks();

            long id = takeWrittenIds(ch).get(0);
            assertEquals(1, handler.pendingCountOnEventLoop());

            assertTrue(waiting.cancel(false));
            ch.runPendingTasks();

            assertEquals(0, handler.pendingCountOnEventLoop());
            ch.writeInbound(wire(id + "|OK|too-late"));
            assertEquals(1, handler.unmatchedCountOnEventLoop());
            assertTrue(waiting.isCancelled());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void disconnectFailsEveryOutstandingRequest() {
        ResponseCorrelationHandler handler =
            new ResponseCorrelationHandler(8);
        EmbeddedChannel ch = channel(handler);

        try {
            CompletableFuture<Reply> a = handler.send(
                "ECHO", "a", Duration.ofSeconds(5));
            CompletableFuture<Reply> b = handler.send(
                "ECHO", "b", Duration.ofSeconds(5));
            ch.runPendingTasks();

            takeWrittenIds(ch); // Release outbound test buffers.
            assertEquals(2, handler.pendingCountOnEventLoop());

            ch.close();
            ch.runPendingTasks();

            assertTrue(a.isCompletedExceptionally());
            assertTrue(b.isCompletedExceptionally());
            assertEquals(0, handler.pendingCountOnEventLoop());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void unknownIdNeverCompletesAnotherFuture() {
        ResponseCorrelationHandler handler =
            new ResponseCorrelationHandler(8);
        EmbeddedChannel ch = channel(handler);

        try {
            CompletableFuture<Reply> waiting = handler.send(
                "ECHO", "wanted", Duration.ofSeconds(5));
            ch.runPendingTasks();

            long id = takeWrittenIds(ch).get(0);
            ch.writeInbound(wire((id + 1000) + "|OK|intruder"));

            assertFalse(waiting.isDone());
            assertEquals(1, handler.unmatchedCountOnEventLoop());

            ch.writeInbound(wire(id + "|OK|wanted"));
            assertEquals("wanted", waiting.join().body());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void malformedReplyClosesChannelAndFailsPending() {
        ResponseCorrelationHandler handler =
            new ResponseCorrelationHandler(8);
        EmbeddedChannel ch = channel(handler);

        try {
            CompletableFuture<Reply> waiting = handler.send(
                "ECHO", "x", Duration.ofSeconds(5));
            ch.runPendingTasks();
            takeWrittenIds(ch);

            ch.writeInbound(wire("not-a-valid-reply"));
            ch.runPendingTasks();

            assertFalse(ch.isActive());
            assertTrue(waiting.isCompletedExceptionally());
            assertEquals(0, handler.pendingCountOnEventLoop());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

### 18.2. Why Drain Outbound Bytes in Tests?

`LengthFieldPrepender` can emit header and payload as **separate ByteBufs**. Nor does TCP guarantee one frame equals one packet. Helper `takeWrittenIds` concatenates bytes in order, reads the length-prefix, and parses IDs. Each `readOutbound()` transfers buffer ownership to the test; the helper releases each part and the `joined` buffer.

### 18.3. Virtual Time Testing Instead of Sleep

`EmbeddedChannel.advanceTimeBy(...)` (on 4.1.x versions supporting this API) advances the scheduled-task clock to test timeouts without `Thread.sleep`. On environments using other versions, use the scheduler control mechanism appropriate for that version; never turn unit tests into flaky real-time sleep tests.

### 18.4. Testing Multiple Responses in One Chunk

To test TCP coalescing, create two response frames and write them into the same `ByteBuf`:

~~~java
ByteBuf combined = Unpooled.buffer();
ByteBuf first = wire(id1 + "|OK|first");
ByteBuf second = wire(id2 + "|OK|second");

try {
    combined.writeBytes(first);
    combined.writeBytes(second);
} finally {
    first.release();
    second.release();
}

// Hand ownership of combined to pipeline; do not release again.
ch.writeInbound(combined);
~~~

The framing decoder emits two Strings; the correlator completes the two exact Futures. Never test only one response per `writeInbound`, because real TCP coalesces and fragments arbitrarily.

### 18.5. Additional Production Tests Needed

- Timeout racing closely with response: guarantee only one terminal outcome;
- Cancellation between pending registration and write;
- Write Future failing simultaneously with timeout;
- `handlerRemoved` while Channel is still active;
- Reconnect: old correlator never completes Futures on a new Channel;
- Request ID near `Long.MAX_VALUE`: no wrapping/reuse;
- Exceeding `maxInFlight`: new requests fail fast without lingering in pending;
- Outbound payload > 8192 UTF-8 bytes: fails before write;
- Duplicated response: orphan counter increments, never completes twice;
- EmbeddedChannel inbound fragmented header/payload;
- User callbacks running on separate executor without blocking EventLoop;
- Real socket/TLS integration, slow readers, dropped connections, and circuit breakers.

## 19. Observability, Troubleshooting, and Postmortems

| Symptom | Likely Cause | Where to Check |
|---|---|---|
| Future A receives B's body | FIFO matching instead of request IDs | Correlation ID echo and pending map |
| Pending map grows monotonically | Forgot removal on timeout/cancel/disconnect | Terminal cleanup on every branch |
| Late response after timeout resolves new request | Reused IDs too early | Never reuse IDs within a session |
| Future never finishes despite write success | Confused write success with business reply | Timeouts + response parsing + IDs |
| Client loses replies when server responds out of order | Assumed FIFO | Out-of-order tests |
| Orphan count spikes | Slow server, tight timeouts, duplicates, or protocol bugs | Tombstone breakdown/rates, latency |
| EventLoop lags when responses arrive | Heavy `thenApply` ran inline on completing thread | `thenApplyAsync` with bounded executor |
| Reconnect causes double execution | Retried uncertain outcomes | Idempotency keys, dedup, retry budget |
| Unknown ID constantly closes sockets | Overly strict policy on late responses | Separate late vs. unknown, bounded history |
| Requests time out prematurely | Deadline ignores queueing or is too short | Monotonic deadline, queue-lag metrics |
| `IllegalReferenceCountException` | Retained ByteBuf used past lifetime | Parse DTOs/copy, audit auto-release |
| `TooLongFrameException` | Length exceeds limit or parser layout mismatch | MaxFrameLength, byte order, and header |
| In-flight quota constantly full | Slow downstream or pending leak | p95 latency, cleanup, backpressure |
| Client reads reply stream slowly | Pending response queue grows | Channel writability, watermarks |

### 19.1. Valuable Metrics

Track pending request count, timeout rate, send-to-response latency, unmatched response count, write errors, disconnect counts, and EventLoop lag. Separate `matchedResponseLatency` from `writeCompletionLatency`.

Never use request IDs, full payloads, or high-cardinality remote addresses as metric labels. Log details selectively with sampling/rate limits and omit raw credentials/PII.

### 19.2. Tracing Without Breaking Correlation

Trace/span IDs can travel in application context, but cannot replace wire-protocol request IDs. Correlation IDs match Futures, trace IDs serve observability, and idempotency keys ensure retry safety. All three serve distinct roles and can coexist.

## 20. Hands-on Exercises

### Exercise 1 — Trace Two Out-of-Order Requests

The client sends ID 21 then ID 22. The server returns 22 before 21. Sketch the pending map before/after each response and determine which Future completes.

### Exercise 2 — Timeout Then Late Response

ID 42 expires at T=100 ms, and the server replies at T=150 ms. Describe entry removal, timer cancellation, Future outcome, metrics, and why ID 42 must not be reissued to a new request.

### Exercise 3 — Cancellation Race

The caller cancels right as Netty prepares to write. Diagram three cases: not yet sent, handed to outbound, and already processed by the server. Explain why `cancel()` does not undo side effects.

### Exercise 4 — Write a ResponseWire Parser

Test `0|OK|x`, `abc|OK|x`, numbers exceeding `Long.MAX_VALUE`, `99|bad-status|x`, and `88|OK|body|with|pipes`. Determine valid inputs and rejection reasons.

### Exercise 5 — Designing Terminal States

List every branch that must remove a pending entry: success, timeout, cancel, write failure, disconnect, and handler removal. Explain why each branch must cancel timers or release quotas.

### Exercise 6 — Adding Bounded Tombstones

Design a cache of 10,000 recently completed IDs with a 30-second TTL to distinguish late vs. duplicate vs. truly unknown responses. Specify eviction, memory cap, and metrics without slowing down the EventLoop.

### Exercise 7 — Request ID Near Overflow

Suppose `nextId = Long.MAX_VALUE - 1`. Compute the next two issued IDs and when the client must reject requests/reconnect. Explain why wrapping back to 1 on the old connection is unsafe.

### Exercise 8 — Reconnect and Side Effects

A `TRANSFER` request was sent, then the Channel dropped before the response. The client doesn't know whether the server committed. Propose an idempotency key, retry budget, and status query API to prevent double execution.

### Exercise 9 — CompletionStage and EventLoop

A caller attaches `future.thenApply(reply -> blockingJdbc(reply))`. Explain which thread can run that callback and fix it with `thenApplyAsync(..., boundedExecutor)`. If the callback executor is full, what should happen so the EventLoop isn't blocked?

### Exercise 10 — Bounded Client Pool

Each Channel permits 128 in-flight requests across a 50-Channel pool. Calculate the theoretical maximum total pending; explain why global quotas, timeouts, and pending outbound byte controls are still needed.

### Exercise 11 — EmbeddedChannel Tests

Write unit tests for: out-of-order replies, duplicate reply, unknown ID, timeout, cancellation, disconnect, malformed reply, two responses coalesced in one TCP chunk, and a header split across chunks.

### Exercise 12 — Streaming Protocol

Extend the frame format with `TYPE` values `CHUNK` or `END`. Explain why `CompletableFuture<Reply>` suffices only for a single terminal response and why a Publisher/stream API is required when one request yields multiple responses.

## 21. Checklist and Conclusion

- [ ] Protocol defines clear request/response IDs, echoed accurately by the server.
- [ ] TCP framing is distinguished from message correlation.
- [ ] Responses are not matched FIFO when the server can reply out of order.
- [ ] `pending` is registered **before** outbound writes.
- [ ] IDs are unique and never reused within a connection's lifetime.
- [ ] IDs never wrap on overflow; reconnect/change epoch per protocol.
- [ ] Per-Channel maps, timers, and state are confined to the EventLoop.
- [ ] Every request has a deadline/timeout and in-flight quota.
- [ ] Matching responses remove the entry, cancel the timer, then complete the Future.
- [ ] Timeout/cancel/write failure/disconnect all clean up pending entries.
- [ ] Orphan/late/duplicate/unknown responses are handled per defined policy.
- [ ] Never complete a new request with a response for an already-terminated ID.
- [ ] Caller cancellation is never treated as remote transaction rollback.
- [ ] Write Future success is distinguished from business response success.
- [ ] Never retry side effects under uncertain outcomes without idempotency.
- [ ] Heavy Future callbacks never run directly on the EventLoop.
- [ ] `LengthFieldBasedFrameDecoder`, charset, and max payload are configured properly.
- [ ] Never retain `ByteBuf`s in pending without explicit retain/copy/cleanup.
- [ ] Callback queues, pending maps, retries, and outbound bytes are all bounded.
- [ ] Unit tests for parser and `EmbeddedChannel` cover out-of-order, timeout, cancel, and disconnect.
- [ ] Real TCP/TLS integration tests cover reconnects and delayed responses.

**Conclusion:** An asynchronous TCP client must manage **two separate lifecycles**: the Channel/socket lifecycle and the lifecycle of each request awaiting a response. Correlation IDs plus a pending table accurately pair responses even when the server returns results out of order. When a request times out, is cancelled, or the Channel closes, the client must delete the entry and release resources; any response arriving late becomes **unmatched** and must never be reused to complete a new Future. EventLoop confinement, timeout deadlines, non-reused IDs, bounded in-flight counts, proper callback executors, and `EmbeddedChannel` testing form the foundation for accurately handling orphaned responses.

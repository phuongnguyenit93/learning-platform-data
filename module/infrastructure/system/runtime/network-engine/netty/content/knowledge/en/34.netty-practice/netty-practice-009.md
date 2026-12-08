# Adding Heartbeats, Reconnect, and Pending Request Handling

In a Netty application, a successful `connect()` call only confirms that a TCP connection was established at a single moment. Afterward, the network can drop packets, devices can switch networks, the server can restart, or a TCP connection can enter a half-open state. At the application layer, these situations typically manifest as requests without responses, write failures, or a connection that still appears open even though the other side can no longer process traffic.

This lesson builds three cooperating parts:

- **Heartbeat** exchanging application-layer Ping/Pong messages to verify the peer is still responsive.
- **Reconnect** restoring connections on a schedule with backoff and jitter, avoiding a connection storm when the server encounters issues.
- **Pending requests** storing result futures by request ID, setting timeouts, and completing properly upon receiving responses, write failures, or disconnects.

The examples use Netty 4.x and Java. `Ping`, `Pong`, `RequestFrame`, `ResponseFrame`, `MessageDecoder`, and `MessageEncoder` represent application protocol message types and codecs; framing and payload serialization must be implemented to fit the actual protocol.

## 1. Identifying State to Manage

TCP provides a reliable byte stream within a connection's lifetime, but does not by itself verify that the process on the other end is still executing business logic. Several cases must be distinguished:

| Situation | Observable Signal | How to Handle |
|---|---|---|
| Peer is alive but sends little data | No inbound message for an interval | Send Ping and wait for Pong |
| Network link severed or peer crashed | No Pong, reader idle, or write failure | Close channel and initiate reconnect |
| Server is restarting | Connection closed or connect fails | Retry with backoff and jitter |
| Request sent but response lost | Request future remains incomplete | Time out and complete future with an error |
| Response arrives after timeout | Request ID no longer in pending map | Ignore or log expired response |
| Client disconnects with pending requests | Multiple futures remain incomplete | Fail all pending requests on the old channel |

A client can model connection lifecycle using the following states:

```mermaid
stateDiagram-v2
    [*] --> DISCONNECTED
    DISCONNECTED --> CONNECTING: start / retry
    CONNECTING --> CONNECTED: TCP connect succeeds
    CONNECTING --> DISCONNECTED: connect fails
    CONNECTED --> DISCONNECTED: channelInactive / heartbeat timeout
    CONNECTED --> STOPPED: stop
    DISCONNECTED --> STOPPED: stop
    STOPPED --> [*]
```

State transitions must be guarded so concurrent events do not initiate multiple connections. In Netty, callbacks for a channel normally run on that channel's EventLoop. You can leverage this property for per-channel state; state shared across multiple EventLoops must use synchronization mechanisms such as `AtomicBoolean`, `AtomicInteger`, or `volatile`.

## 2. Designing Application-Layer Heartbeats

### TCP Keepalive vs Application Heartbeat

`ChannelOption.SO_KEEPALIVE` enables OS-level TCP keepalive. This mechanism is useful for detecting certain dead connections, but intervals and detection behavior depend on OS settings. It is usually unsuitable as a fast business-level liveness signal.

Application heartbeats use protocol messages, for example:

- Client sends `Ping(sequence)`.
- Server receives Ping and returns `Pong(sequence)`.
- Client only treats a Pong with the matching sequence as the reply to the pending Ping.
- If the deadline expires without receiving the matching Pong, the client closes the channel. `channelInactive` triggers the reconnect flow.

The sequence distinguishes a current Pong from a stale, late-arriving Pong. If the protocol already has a message ID or correlation ID, that format can be reused.

Heartbeats must be encoded and decoded like any other message. Both sides must agree on message types, sequence representation, frame size limits, and handling of invalid messages. Do not use arbitrary text strings if the protocol uses typed binary frames.

### Configuring the Pipeline with IdleStateHandler

`IdleStateHandler` emits an `IdleStateEvent` when a channel has no read or write activity for a configured duration. The example below sends a Ping after 15 seconds without writes and closes the channel if no data arrives for 45 seconds:

```java
ChannelPipeline pipeline = channel.pipeline();
pipeline.addLast("idle", new IdleStateHandler(
        45,  // reader idle: no data received for 45 seconds
        15,  // writer idle: no data written for 15 seconds
        0,   // all-idle disabled
        TimeUnit.SECONDS
));
pipeline.addLast("frameDecoder",
        new LengthFieldBasedFrameDecoder(1_048_576, 0, 4, 0, 4));
pipeline.addLast("messageDecoder", new MessageDecoder());
pipeline.addLast("messageEncoder", new MessageEncoder());
pipeline.addLast("heartbeat", new HeartbeatHandler(10));
pipeline.addLast("responses", new ResponseHandler(pendingRequests));
```

Pipeline ordering matters in both directions. Inbound events travel from head to tail: idle handler, decoders, heartbeat handler, then response handler. Outbound writes travel in reverse; when `HeartbeatHandler` calls `ctx.writeAndFlush(...)`, Netty looks for encoders positioned ahead of that handler.

The numbers 15, 45, and 10 seconds are purely illustrative. Choose them based on network latency, normal message frequency, maximum processing time, and failure detection requirements. Reader idle is only suitable if the protocol guarantees the peer sends some message within that window, such as Pong. If a server can legitimately stay silent longer, rely on the Pong deadline instead of closing the connection solely on reader idle.

### HeartbeatHandler

The handler below permits only one unacknowledged Ping at a time. It replies to Pings sent by the peer, accepts Pongs matching the sequence, and closes the channel if Pong does not arrive by the deadline.

```java
public final class HeartbeatHandler extends ChannelDuplexHandler {
    private final long pongTimeoutSeconds;

    // This handler is created per channel; fields are accessed
    // on the channel's EventLoop.
    private long nextSequence;
    private long outstandingSequence = -1L;
    private ScheduledFuture<?> pongTimeout;

    public HeartbeatHandler(long pongTimeoutSeconds) {
        if (pongTimeoutSeconds <= 0) {
            throw new IllegalArgumentException("pongTimeoutSeconds must be positive");
        }
        this.pongTimeoutSeconds = pongTimeoutSeconds;
    }

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object evt)
            throws Exception {
        if (evt instanceof IdleStateEvent) {
            IdleState state = ((IdleStateEvent) evt).state();

            if (state == IdleState.WRITER_IDLE) {
                sendPing(ctx);
                return;
            }

            if (state == IdleState.READER_IDLE) {
                ctx.close();
                return;
            }
        }

        ctx.fireUserEventTriggered(evt);
    }

    private void sendPing(ChannelHandlerContext ctx) {
        // Previous Ping has not been acknowledged yet. Its deadline will close the channel.
        if (outstandingSequence != -1L) {
            return;
        }

        final long sequence = ++nextSequence;
        outstandingSequence = sequence;

        ctx.writeAndFlush(new Ping(sequence)).addListener(future -> {
            if (!future.isSuccess()) {
                ctx.close();
            }
        });

        pongTimeout = ctx.executor().schedule(() -> {
            if (outstandingSequence == sequence) {
                ctx.close();
            }
        }, pongTimeoutSeconds, TimeUnit.SECONDS);
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg)
            throws Exception {
        if (msg instanceof Ping) {
            Ping ping = (Ping) msg;
            ctx.writeAndFlush(new Pong(ping.sequence()));
            return;
        }

        if (msg instanceof Pong) {
            Pong pong = (Pong) msg;
            if (pong.sequence() == outstandingSequence) {
                outstandingSequence = -1L;
                cancelPongTimeout();
            }
            // Stale or mismatched Pongs must not pass through as business responses.
            return;
        }

        ctx.fireChannelRead(msg);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        cancelPongTimeout();
        outstandingSequence = -1L;
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) throws Exception {
        cancelPongTimeout();
        super.handlerRemoved(ctx);
    }

    private void cancelPongTimeout() {
        if (pongTimeout != null) {
            pongTimeout.cancel(false);
            pongTimeout = null;
        }
    }
}
```

`ctx.executor().schedule(...)` schedules onto the EventLoop, so the timeout callback and the handler's inbound callbacks are serialized on the same EventLoop. There is no need to spawn a separate thread per heartbeat. When the channel closes or the handler is removed, the timeout must be cancelled to avoid holding unnecessary references.

In the example, Ping/Pong are message objects that do not retain `ByteBuf`. If your protocol uses `ByteBuf` or reference-counted messages, enforce ownership and call `release()` on time. You can use `SimpleChannelInboundHandler` for consuming handlers so Netty automatically releases received messages per that class's contract.

## 3. Controlled Automatic Reconnect

### Why Backoff and Jitter Are Needed

If thousands of clients lose connectivity simultaneously and all retry after exactly one second, a newly restarted server can be hit by a massive wave of simultaneous connections. This is a retry storm.

Exponential backoff increases the wait time after each failure, e.g., 1, 2, 4, 8 seconds, capped at 30 seconds. Jitter adds randomness so clients do not retry in lockstep.

| Attempt | Base Backoff | Example Wait Interval with Jitter |
|---:|---:|---:|
| 1 | 1 second | 0.5–1 second |
| 2 | 2 seconds | 1–2 seconds |
| 3 | 4 seconds | 2–4 seconds |
| 4 | 8 seconds | 4–8 seconds |
| Subsequent | Max 30 seconds | 15–30 seconds |

Once the connection remains stable long enough, reset the retry counter. Do not reset immediately upon TCP connect success because a connection can repeatedly open and close within a few milliseconds.

### ReconnectController

A controller can be shared across channels if annotated with `@ChannelHandler.Sharable` and all shared state is thread-safe. The example below creates `Bootstrap` once, builds a fresh pipeline per channel, and uses the controller itself to receive `channelActive`/`channelInactive`.

```java
@ChannelHandler.Sharable
public final class ReconnectController extends ChannelInboundHandlerAdapter {
    private static final long INITIAL_DELAY_MS = 1_000L;
    private static final long MAX_DELAY_MS = 30_000L;
    private static final long STABLE_PERIOD_SECONDS = 30L;

    private final EventLoopGroup group;
    private final String host;
    private final int port;
    private final Bootstrap bootstrap;

    private final AtomicBoolean running = new AtomicBoolean();
    private final AtomicBoolean connecting = new AtomicBoolean();
    private final AtomicBoolean retryScheduled = new AtomicBoolean();
    private final AtomicInteger attempts = new AtomicInteger();

    private volatile Channel channel;
    private volatile ScheduledFuture<?> retryTask;

    public ReconnectController(
            EventLoopGroup group,
            String host,
            int port,
            PendingRequests pendingRequests) {
        this.group = group;
        this.host = host;
        this.port = port;

        this.bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.TCP_NODELAY, true)
                .option(ChannelOption.SO_KEEPALIVE, true)
                .option(ChannelOption.WRITE_BUFFER_WATER_MARK,
                        new WriteBufferWaterMark(32 * 1024, 128 * 1024))
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ChannelPipeline pipeline = ch.pipeline();
                        pipeline.addLast("reconnect", ReconnectController.this);
                        pipeline.addLast("idle", new IdleStateHandler(
                                45, 15, 0, TimeUnit.SECONDS));
                        pipeline.addLast("frameDecoder",
                                new LengthFieldBasedFrameDecoder(
                                        1_048_576, 0, 4, 0, 4));
                        pipeline.addLast("messageDecoder", new MessageDecoder());
                        pipeline.addLast("messageEncoder", new MessageEncoder());
                        pipeline.addLast("heartbeat", new HeartbeatHandler(10));
                        pipeline.addLast("responses",
                                new ResponseHandler(pendingRequests));
                    }
                });
    }

    public void start() {
        if (running.compareAndSet(false, true)) {
            connect();
        }
    }

    private void connect() {
        Channel current = channel;
        if (!running.get()
                || (current != null && current.isActive())
                || !connecting.compareAndSet(false, true)) {
            return;
        }

        bootstrap.connect(host, port).addListener((ChannelFutureListener) future -> {
            connecting.set(false);

            if (!running.get()) {
                if (future.isSuccess()) {
                    future.channel().close();
                }
                return;
            }

            if (!future.isSuccess()) {
                scheduleReconnect();
            }
            // On success, channelActive() updates the current channel.
        });
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        Channel connected = ctx.channel();
        channel = connected;

        connected.eventLoop().schedule(() -> {
            if (connected.isActive()) {
                attempts.set(0);
            }
        }, STABLE_PERIOD_SECONDS, TimeUnit.SECONDS);

        ctx.fireChannelActive();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        if (channel == ctx.channel()) {
            channel = null;
        }

        ctx.fireChannelInactive();
        scheduleReconnect();
    }

    private void scheduleReconnect() {
        Channel current = channel;
        if (!running.get()
                || (current != null && current.isActive())
                || !retryScheduled.compareAndSet(false, true)) {
            return;
        }

        int exponent = Math.min(attempts.getAndIncrement(), 10);
        long baseDelay = Math.min(
                MAX_DELAY_MS, INITIAL_DELAY_MS * (1L << exponent));
        long delay = ThreadLocalRandom.current().nextLong(
                Math.max(1L, baseDelay / 2L), baseDelay + 1L);

        retryTask = group.next().schedule(() -> {
            retryScheduled.set(false);
            connect();
        }, delay, TimeUnit.MILLISECONDS);
    }

    public void stop() {
        running.set(false);

        ScheduledFuture<?> scheduled = retryTask;
        if (scheduled != null) {
            scheduled.cancel(false);
        }
        retryScheduled.set(false);

        Channel current = channel;
        if (current != null) {
            current.close();
        }
        // The owner of EventLoopGroup calls shutdownGracefully() when the application stops.
    }
}
```

The controller should be instantiated once per logical client. Because the controller is added to multiple channels' pipelines, `@ChannelHandler.Sharable` is mandatory; shared fields are protected using atomics or `volatile`. Handlers like `HeartbeatHandler` and `ResponseHandler` are instantiated fresh per channel because they hold connection-specific state.

Points to note:

- `connecting` prevents multiple concurrent connect calls.
- `retryScheduled` ensures only one retry is scheduled at a time.
- `channelInactive` detects that the current channel has closed, including closes caused by heartbeat timeout.
- Once `stop()` sets `running=false`, late callbacks must not open a new connection.
- `EventLoopGroup` typically has an application-level lifecycle. Only call `shutdownGracefully()` where the group is truly owned, after the client and its channels have stopped.

If using TLS, add `SslHandler` to the pipeline before the application protocol decoder/encoder. Only mark the connection ready to send requests after the TLS handshake succeeds; TCP connect succeeding does not mean the TLS session is ready.

## 4. Managing Pending Requests with Request IDs

### Correlating Requests and Responses

When multiple requests are sent concurrently on the same channel, completion order cannot be relied upon to match responses. Each request needs a unique ID and the response must carry back that ID.

```mermaid
sequenceDiagram
    participant App as Application
    participant Client as Netty client
    participant Server as Netty server
    App->>Client: request(id=42)
    Client->>Client: pending[42] = Promise
    Client->>Server: RequestFrame(42)
    Server-->>Client: ResponseFrame(42)
    Client->>Client: remove pending[42]
    Client-->>App: complete Promise
```

The pending map can be a `ConcurrentHashMap<Long, Pending>`. Each entry holds a `CompletableFuture` and a timeout task. Entries must be removed along every termination path: response arrival, timeout, write failure, or channel close.

### Bounded PendingRequests

The example below bounds concurrent requests using a `Semaphore`. When the channel is inactive, unwritable, or pending requests are full, the call is rejected immediately to apply application-layer backpressure.

```java
public final class PendingRequests {
    private final ConcurrentMap<Long, Pending> pending =
            new ConcurrentHashMap<>();
    private final AtomicLong nextId = new AtomicLong();
    private final Semaphore capacity;

    public PendingRequests(int maxPending) {
        if (maxPending <= 0) {
            throw new IllegalArgumentException("maxPending must be positive");
        }
        this.capacity = new Semaphore(maxPending);
    }

    public CompletableFuture<ResponseFrame> send(
            Channel channel,
            byte[] payload,
            Duration timeout) {
        if (timeout.isZero() || timeout.isNegative()) {
            return failedFuture(new IllegalArgumentException(
                    "timeout must be positive"));
        }
        if (channel == null || !channel.isActive()) {
            return failedFuture(new ClosedChannelException());
        }
        if (!channel.isWritable()) {
            return failedFuture(new RejectedExecutionException(
                    "Channel is exceeding write buffer thresholds"));
        }
        if (!capacity.tryAcquire()) {
            return failedFuture(new RejectedExecutionException(
                    "Pending request limit reached"));
        }

        long requestId = nextId.incrementAndGet();
        Pending entry = new Pending();
        pending.put(requestId, entry);

        byte[] body = Arrays.copyOf(payload, payload.length);
        try {
            channel.eventLoop().execute(() -> {
                // EventLoop serializes deadline scheduling and request writing.
                // If the channel already closed or failAll() removed the entry,
                // do not send a request from an invalidated operation.
                if (pending.get(requestId) != entry) {
                    return;
                }
                if (!channel.isActive()) {
                    fail(requestId, entry, new ClosedChannelException());
                    return;
                }
                if (!channel.isWritable()) {
                    fail(requestId, entry, new RejectedExecutionException(
                            "Channel is no longer writable"));
                    return;
                }

                entry.timeoutTask = channel.eventLoop().schedule(
                        () -> fail(requestId, entry,
                                new TimeoutException(
                                        "Request timed out: " + requestId)),
                        timeout.toNanos(),
                        TimeUnit.NANOSECONDS);

                channel.writeAndFlush(new RequestFrame(requestId, body))
                        .addListener((ChannelFutureListener) future -> {
                            if (!future.isSuccess()) {
                                fail(requestId, entry, future.cause());
                            }
                        });
            });
        } catch (RejectedExecutionException error) {
            fail(requestId, entry, error);
        }

        return entry.promise;
    }

    public void complete(ResponseFrame response) {
        Pending entry = pending.remove(response.requestId());
        if (entry == null) {
            // Response may arrive after timeout or after channel close.
            return;
        }

        entry.cancelTimeout();
        capacity.release();
        entry.promise.complete(response);
    }

    public void failAll(Throwable cause) {
        pending.forEach((requestId, entry) -> fail(requestId, entry, cause));
    }

    private void fail(long requestId, Pending entry, Throwable cause) {
        // Only the thread winning remove may release capacity and complete.
        if (pending.remove(requestId, entry)) {
            entry.cancelTimeout();
            capacity.release();
            entry.promise.completeExceptionally(cause);
        }
    }

    private static <T> CompletableFuture<T> failedFuture(Throwable cause) {
        CompletableFuture<T> future = new CompletableFuture<>();
        future.completeExceptionally(cause);
        return future;
    }

    private static final class Pending {
        private final CompletableFuture<ResponseFrame> promise =
                new CompletableFuture<>();
        private volatile ScheduledFuture<?> timeoutTask;

        private void cancelTimeout() {
            ScheduledFuture<?> task = timeoutTask;
            if (task != null) {
                task.cancel(false);
            }
        }
    }
}
```

`ResponseHandler` forwards decoded responses to the pending map and fails remaining requests when the channel closes:

```java
public final class ResponseHandler
        extends SimpleChannelInboundHandler<ResponseFrame> {
    private final PendingRequests pendingRequests;

    public ResponseHandler(PendingRequests pendingRequests) {
        this.pendingRequests = pendingRequests;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            ResponseFrame response) {
        pendingRequests.complete(response);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        pendingRequests.failAll(new ClosedChannelException());
        ctx.fireChannelInactive();
    }
}
```

`SimpleChannelInboundHandler<ResponseFrame>` only consumes responses of the matching type; other inbound messages are forwarded per Netty's mechanism. If `ResponseFrame` contains reference-counted data, this handler also helps release the message after `channelRead0` completes. Clearly define ownership if the response is passed to other code to keep beyond the callback.

Several important principles:

1. Register the pending entry before sending the request so fast responses still find the entry.
2. Every exit path must remove the entry and cancel the timeout. `remove(key, value)` guarantees only one racing path wins and releases the semaphore once.
3. When the channel closes, fail all requests tied to that channel. Do not leave futures hanging indefinitely.
4. A response with no matching request ID is expired, duplicate, or invalid; record appropriate logs/metrics and ignore it.
5. Limit both pending request counts and payload sizes. A semaphore only bounds count; if payloads vary widely in size, add a total byte limit as well.

## 5. Combining Reconnect with Pending Requests

When the old channel closes, the controller schedules a new connection. `ResponseHandler.channelInactive()` simultaneously fails pending requests on the old channel with `ClosedChannelException`. Once the new connection is active, the application can send new requests over the new channel.

Do not automatically resend every request that did not receive a response. If the client sent the request to the server, the server may have already executed the business logic while the response was lost in transit. Resending an order-creation or debit operation can execute the business logic twice.

Three common policies:

| Policy | How It Works | Suitable When |
|---|---|---|
| Fail fast | On channel close, complete requests with error; caller decides whether to retry | Safe default; business logic decides |
| Retry idempotent requests | Resend request with a stable idempotency key; server caches results by key | Server supports deduplication |
| Bounded queue | Hold new requests in a bounded queue while disconnected; send when channel is ready | Waiting is acceptable and an explicit deadline exists |

If retrying across reconnects is needed, use a business-level idempotency key and require the server to retain processing records for a sufficient window. Request ID only pairs responses within one communication stream; it does not by itself provide exactly-once guarantees.

With queues, bound item count, total byte capacity, and request lifetime. When the client stops, the queue fills, or a deadline expires, complete the corresponding future with an error and release the payload. Do not push requests into an unbounded queue to hide a slow server.

## 6. Backpressure and Resource Limits

Heartbeats and reconnect keep connections alive, but do not stop the client from sending more data than the peer can handle. Backpressure must be coordinated at both the Netty layer and the application layer.

- Configure `WriteBufferWaterMark(low, high)` to set write buffer thresholds. When outbound queued data exceeds the high watermark, `channel.isWritable()` becomes `false`; when it falls below the low watermark, the channel can become writable again.
- When the channel is not writable, pause the producer or reject new requests according to policy. If queuing, use a bounded queue.
- Limit pending requests using a semaphore or atomic counter; additionally bound frame and payload sizes.
- Observe `channelWritabilityChanged` to resume draining queues when the channel becomes writable again.
- Do not block the EventLoop with `Future.get()`, `CompletableFuture.join()`, synchronous I/O, `Thread.sleep()`, or heavy CPU processing. Offload blocking work to a dedicated executor and return to the EventLoop when writing responses.

Example handler observing writability changes:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {
    if (!ctx.channel().isWritable()) {
        // Pause producer or stop draining the queue.
    } else {
        // Resume sending items waiting in the bounded queue.
    }
    ctx.fireChannelWritabilityChanged();
}
```

Do not use `isWritable()` as an absolute synchronization lock. State can change immediately after checking. Write futures must still be monitored for errors, and application queues must still carry independent limits.

## 7. Testing Success and Failure Paths

`EmbeddedChannel` is useful for testing handlers without opening real sockets. The following behaviors can be tested:

| Component | Test | Expected Result |
|---|---|---|
| Heartbeat | Send inbound `Ping(7)` | Outbound has `Pong(7)` |
| Heartbeat | Send `Pong` with pending sequence | Deadline cancelled, channel stays active |
| Heartbeat | Trigger `WRITER_IDLE` | Handler sends Ping |
| Heartbeat | No Pong before deadline | Channel closes |
| Pending requests | Send `ResponseFrame` with matching ID | Corresponding future completes successfully |
| Pending requests | Timeout fires before response | Future completes with `TimeoutException`; entry removed |
| Pending requests | Send response after timeout | Future not completed again, entry not retained |
| Pending requests | Channel inactive | All remaining futures fail with error |
| Reconnect | Consecutive connect failures | Only one retry scheduled; delay grows and stays capped |
| Reconnect | Call `stop()` while waiting for retry | Retry cancelled or late callback opens no connection |

Example testing Ping/Pong with `EmbeddedChannel`:

```java
EmbeddedChannel channel = new EmbeddedChannel(new HeartbeatHandler(10));

channel.writeInbound(new Ping(7));

Pong pong = channel.readOutbound();
assertEquals(7L, pong.sequence());

channel.finishAndReleaseAll();
```

For timeouts and retries, inject a clock/scheduler abstraction or use `EmbeddedChannel`'s scheduled-task execution capability for deterministic time testing. Avoid writing tests relying on long `Thread.sleep()` calls because they are slow and flaky on CI.

Beyond unit tests, add integration tests with a local Netty server to simulate the server closing sockets, withholding Pongs, returning late responses, and restarting after a pause. Verify that the client maintains at most one active connection, the pending map returns to empty after every error path, and reconnect does not run after the client has stopped.

## 8. Operational Observability

Emit structured logs and metrics for the following events:

- Connect successes/failures, reconnect counts, and retry wait durations.
- Ping send timestamps, Pong receipts, Pong timeouts, and Ping/Pong latency.
- Active channels, reconnecting channels, and continuous connection uptime.
- Current pending request count, request timeouts, write failures, unmatched ID responses, and requests rejected due to limits.
- Writable state, outbound byte counts if tracked by the app, and queue item counts.

Do not log sensitive payloads or entire request bodies merely for connection diagnostics. Use connection IDs, sanitized request IDs, message types, and timestamps to correlate logs between client and server.

## 9. Implementation Workflow

1. Define Ping/Pong and request ID format in the protocol; ensure decoder/encoder handle these messages.
2. Add `IdleStateHandler` and `HeartbeatHandler`; test Ping/Pong, reader idle, and Pong timeout.
3. Add `ReconnectController` with a single `Bootstrap`, one connect at a time, backoff, jitter, and a stop mechanism.
4. Add pending map, per-request timeouts, concurrency limits, and response matching by request ID.
5. On channel inactive, fail pending requests of the old channel; only retry business operations when an idempotency key and clear policy exist.
6. Add write buffer watermarks, payload/queue limits, and metrics to observe backpressure.
7. Test server disconnects, missing Pongs, late responses, connect failures, and client shutdown.

A solid implementation ensures each request completes only once, each channel has at most one active reconnect loop, every timeout is cancelled when no longer needed, and the EventLoop can always continue processing I/O. These are the conditions enabling heartbeats, reconnect, and pending requests to cooperate reliably in a long-lived Netty client.

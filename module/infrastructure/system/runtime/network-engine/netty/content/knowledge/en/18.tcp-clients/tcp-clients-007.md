# Per-Request Timeouts on a Shared Connection

## 1. Scenario: One TCP Channel Handling Multiple Requests

A Netty TCP client sends three concurrent requests over a single connection:

```text
t=0 ms     → REQUEST id=101, GET_STATUS, timeout=100 ms
t=5 ms     → REQUEST id=102, GET_REPORT, timeout=2000 ms
t=10 ms    → REQUEST id=103, PING, timeout=500 ms

t=30 ms    ← RESPONSE id=103, PONG
t=100 ms   → REQUEST id=101 expires
t=600 ms   ← RESPONSE id=101, STATUS (arrives late)
t=850 ms   ← RESPONSE id=102, REPORT
```

Correct outcome: requests 103 and 102 succeed; request 101 times out, its late response is ignored; **the entire Channel must not be closed just because one request is slow** if the connection itself remains healthy.

TCP is a full-duplex byte stream. One connection can carry interleaved requests and responses, yet TCP itself knows nothing about message boundaries, request IDs, or deadlines. The application must define the protocol and track the state.

The lesson **"Per-Request Timeouts on a Shared Connection"** belongs to the **TCP client** chapter of module **RUNTIME_NETWORK_ENGINE_NETTY**. Its contents align with building asynchronous clients/servers with Netty; understanding EventLoop, Channel, handlers/pipelines, codecs, and TCP/UDP transports; managing ByteBuf, reference counting, backpressure, and TLS; using EmbeddedChannel for testing; and avoiding EventLoop blocking.

**Objectives:** manage independent timeouts keyed by request ID; resolve races among responses, timeouts, cancellations, and write failures; clean up when the Channel closes; and enforce quotas/backpressure and safe retries.

## 2. Distinguishing Types of Timeouts

| Type | Monitors | Scope | Tied to Request ID? |
| --- | --- | --- | --- |
| `CONNECT_TIMEOUT_MILLIS` | TCP connection establishment | One connect attempt | No |
| TLS handshake timeout | TLS handshake | One session | No |
| `ReadTimeoutHandler` | Duration Channel receives no inbound reads | One Channel | No |
| `IdleStateHandler` | Read/write/all idle duration | One Channel | No |
| Per-request timeout | Response deadline for a single request | One request | **Yes** |
| Operation deadline | Total business duration across attempts | One operation | Per operation |
| Write timeout | Write fails to complete within limit | One write | Not automatic |

For instance, suppose the server sends a heartbeat every second. `ReadTimeoutHandler` reports no error because inbound data keeps arriving; meanwhile `GET_REPORT` may have waited 30 seconds and needs its own timeout.

TCP connect success does not imply TLS handshake, authentication, or request–response success. Write future success does not confirm the server processed the business request either.

## 3. Why Multiplexing Requires Request IDs

A server can process requests asynchronously and return results in a different order than received:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request id=11 (slow)
    C->>S: Request id=12 (fast)
    C->>S: Request id=13 (medium)
    S-->>C: Response id=12
    S-->>C: Response id=13
    S-->>C: Response id=11
```

TCP preserves byte ordering on a connection, not completion times of business tasks. If a client matches responses strictly by FIFO order, results can be assigned to the wrong caller.

A pending map is required:

```text
requestId → {
    Promise<Response>,
    ScheduledFuture<?> timeoutTask,
    deadline,
    metadata for metrics/tracing
}
```

Each response carries the request ID for exact lookup. Any server push message must have its own type/field; never treat every inbound message as the reply to the oldest request.

### 3.1. ID Uniqueness Scope

Simple solution: each Channel maintains an incrementing request ID generator that never reuses IDs during the connection's lifetime. When correlating across reconnects or multiple Channels, use a key combining connection/session epoch and request ID, or a protocol-defined global ID.

Never reuse an ID right after a timeout. A delayed old response could arrive later and falsely complete a new request's promise.

### 3.2. Request IDs Are Not Idempotency Keys

Request IDs match responses; idempotency keys allow the server to deduplicate business side effects across retries. Trace IDs serve observability. These three serve distinct purposes, even if a system designs combined identifiers under a clear contract.

## 4. Lifecycle of a Single Request

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Pending: Registered ID and deadline
    Created --> Failed: Invalid/overload
    Pending --> Succeeded: Matching ID response
    Pending --> TimedOut: Deadline expired
    Pending --> Failed: Write/Channel failure
    Pending --> Cancelled: Caller cancel
    Succeeded --> [*]
    TimedOut --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

A request must terminate **only once**. Execution rules:

1. Find and **remove the pending entry** first.
2. Cancel the timeout task when response/failure/cancellation wins.
3. Complete the promise using `trySuccess`/`tryFailure` to tolerate legitimate races.
4. A late timeout callback finding no entry becomes a no-op.
5. A response arriving after timeout is counted as late/unexpected and never revives the promise.
6. `channelInactive`/`handlerRemoved` must terminate all remaining pending entries.

Never call `setSuccess`/`setFailure` blindly across racing callbacks: doing so can throw `IllegalStateException` once the promise is already completed.

## 5. When Does a Request Timeout Start?

A number like 500 ms is incomplete without specifying the starting point.

- **From when the caller invokes the API:** includes waiting for EventLoop scheduling, queueing, encoding/writing, and awaiting the response. Usually aligns with caller SLAs.
- **From when the handler receives the request:** excludes scheduling delay before the handler, requiring separate queue metrics.
- **From when the write completes:** ignores sending/queueing time, potentially masking backlogs.

This lesson chooses **from when the caller invokes the API**, so queue overload does not silently stretch deadlines.

```java
long startedNanos = System.nanoTime();
long budgetNanos = TimeUnit.MILLISECONDS.toNanos(500L);

long remainingNanos =
    budgetNanos - (System.nanoTime() - startedNanos);

if (remainingNanos <= 0) {
    // Do not send an already-expired request.
}
```

Use `System.nanoTime` to measure durations. Wall-clock time can jump due to NTP or manual adjustments, making wall-clock differences unsuitable for timeouts.

Timers can fire late if the EventLoop is busy; a deadline is a timing policy rather than a nanosecond-exact callback guarantee.

## 6. Scheduling Timers on the EventLoop

Netty supports scheduling a task per request via `EventExecutor`/`EventLoop`:

```java
ScheduledFuture<?> timer = ctx.executor().schedule(
    () -> onRequestTimeout(requestId),
    remainingNanos,
    TimeUnit.NANOSECONDS
);
```

Never spawn a dedicated `Thread` per request and call sleep. The EventLoop multiplexes scheduling numerous tasks alongside handling inbound callbacks.

If the entire pending map is accessed solely from the **Channel's own EventLoop**, a plain `HashMap` needs no locks:

- Response callbacks run on the EventLoop.
- Timeout callbacks are scheduled on the same EventLoop.
- Callers on other threads submit a Runnable to the EventLoop.
- Channel lifecycle callbacks clean up state on the same EventLoop.

Cancel the timer when an entry terminates:

```java
timer.cancel(false);
```

However, `cancel(false)` may not stop a callback that has already started running. Therefore the timeout callback must still check the map and verify ownership.

## 7. Example Protocol: Length-Prefix, Request ID, and Response

To illustrate, we use a compact wire protocol over TCP:

```text
[4-byte big-endian payload length][UTF-8 payload]

Client → Server: REQ|101|GET_STATUS
Client → Server: REQ|102|GET_REPORT

Server → Client: RES|102|REPORT:OK
Server → Client: RES|101|STATUS:ONLINE
```

The first two delimiters separate message kind and request ID; the remainder is the body. The body may contain `|` since the decoder only splits on the first two delimiters. Production requires versioning, payload limits, and stricter schemas/grammars.

Java 17 records:

```java
public record Request(long requestId, String body) {}

public record Response(long requestId, String body) {}
```

These records contain only primitives/Strings; they own no `ByteBuf`, so business handlers do not need to release decoded payloads.

### 7.1. ResponseDecoder

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.DecoderException;
import io.netty.handler.codec.MessageToMessageDecoder;
import java.util.List;

public final class ResponseDecoder
        extends MessageToMessageDecoder<String> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            String wire,
            List<Object> out) {
        int first = wire.indexOf('|');
        int second = first < 0 ? -1 : wire.indexOf('|', first + 1);

        if (first < 0 || second < 0
                || !"RES".equals(wire.substring(0, first))) {
            throw new DecoderException("Malformed response envelope");
        }

        final long id;
        try {
            id = Long.parseLong(wire.substring(first + 1, second));
        } catch (NumberFormatException error) {
            throw new DecoderException("Invalid response requestId", error);
        }

        if (id <= 0) {
            throw new DecoderException("requestId must be positive");
        }

        out.add(new Response(id, wire.substring(second + 1)));
    }
}
```

`MessageToMessageDecoder` auto-releases accepted `ReferenceCounted` inputs; here the String input is not reference-counted.

### 7.2. RequestEncoder

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.MessageToMessageEncoder;
import java.nio.charset.StandardCharsets;
import java.util.List;

public final class RequestEncoder
        extends MessageToMessageEncoder<Request> {

    private static final int MAX_WIRE_BYTES = 16 * 1024;

    @Override
    protected void encode(
            ChannelHandlerContext ctx,
            Request request,
            List<Object> out) {

        if (request.requestId() <= 0 || request.body() == null) {
            throw new EncoderException("Invalid request");
        }

        String wire = "REQ|" + request.requestId() + "|" + request.body();
        if (wire.getBytes(StandardCharsets.UTF_8).length > MAX_WIRE_BYTES) {
            throw new EncoderException("Request payload too large");
        }

        out.add(wire);
        // StringEncoder converts the String into a ByteBuf downstream.
    }
}
```

The example enforces the limit on **UTF-8 bytes**, not `String.length()`. Measuring byte length and then encoding via `StringEncoder` can allocate a second copy; optimize only after benchmarking and while preserving ownership.

## 8. Designing RequestTracker per Channel

Each Channel needs its own tracker:

- `nextRequestId`: monotonically increasing, never reused.
- `pending`: `Map<Long, Pending>`.
- `timeoutTask`: individual `ScheduledFuture` per entry.
- `promise`: asynchronous result for the caller.
- `MAX_PENDING`: maximum quota.
- cleanup after response, timeout, cancel, write failure, `channelInactive`, and `handlerRemoved`.

Never use a static shared pending map across all clients unless keyed properly by session/connection.

### 8.1. Map Entry

```java
private static final class Pending {
    final Promise<Response> promise;
    final ScheduledFuture<?> timer;

    Pending(Promise<Response> promise, ScheduledFuture<?> timer) {
        this.promise = promise;
        this.timer = timer;
    }
}
```

An entry does not need to store the full request body unless business logic demands it; retaining large payloads in the map causes memory pressure.

## 9. RequestTracker: Implementing One Request, One Timer

This code assumes the `Request`, `Response`, and codec classes above, using Netty 4.x and Java 17+. Tracker state belongs to the **Channel's EventLoop**.

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.Promise;
import io.netty.util.concurrent.ScheduledFuture;

import java.nio.channels.ClosedChannelException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class RequestTracker
        extends SimpleChannelInboundHandler<Response> {

    private static final int MAX_PENDING = 128;
    private static final long MAX_TIMEOUT_MS = 300_000L;

    private static final class Pending {
        final Promise<Response> promise;
        final ScheduledFuture<?> timer;

        Pending(Promise<Response> promise, ScheduledFuture<?> timer) {
            this.promise = promise;
            this.timer = timer;
        }
    }

    private final Map<Long, Pending> pending = new HashMap<>();
    private ChannelHandlerContext ctx;
    private long nextId = 1L;
    private long unexpectedCount;

    @Override
    public void handlerAdded(ChannelHandlerContext context) {
        this.ctx = context;
    }

    public Future<Response> request(
            Channel channel, String body, long timeoutMs) {

        Promise<Response> promise = channel.eventLoop().newPromise();

        if (body == null || timeoutMs <= 0 || timeoutMs > MAX_TIMEOUT_MS) {
            promise.tryFailure(
                new IllegalArgumentException("Invalid request/timeout"));
            return promise;
        }

        long startedNanos = System.nanoTime();
        Runnable action = () ->
            startOnLoop(channel, body, timeoutMs, startedNanos, promise);

        try {
            if (channel.eventLoop().inEventLoop()) {
                action.run();
            } else {
                channel.eventLoop().execute(action);
            }
        } catch (RejectedExecutionException error) {
            promise.tryFailure(error);
        }

        return promise;
    }

    private void startOnLoop(
            Channel channel,
            String body,
            long timeoutMs,
            long startedNanos,
            Promise<Response> promise) {

        if (promise.isDone()) {
            return; // Caller may have cancelled before entering EventLoop.
        }

        if (ctx == null || ctx.channel() != channel
                || !channel.isActive()) {
            promise.tryFailure(new ClosedChannelException());
            return;
        }

        long budget = TimeUnit.MILLISECONDS.toNanos(timeoutMs);
        long remaining = budget - (System.nanoTime() - startedNanos);
        if (remaining <= 0) {
            promise.tryFailure(
                new TimeoutException("Expired before sending"));
            return;
        }

        if (pending.size() >= MAX_PENDING) {
            promise.tryFailure(
                new RejectedExecutionException("Pending quota exceeded"));
            return;
        }

        if (nextId <= 0 || nextId == Long.MAX_VALUE) {
            promise.tryFailure(
                new IllegalStateException("Request ID exhausted"));
            return;
        }

        final long id = nextId++;
        final ScheduledFuture<?> timer;

        try {
            timer = channel.eventLoop().schedule(
                () -> onTimeout(id),
                remaining, TimeUnit.NANOSECONDS);
        } catch (RejectedExecutionException error) {
            promise.tryFailure(error);
            return;
        }

        pending.put(id, new Pending(promise, timer));

        promise.addListener(done -> {
            if (done.isCancelled()) {
                Runnable cleanup = () -> cancelPending(id, promise);

                if (channel.eventLoop().inEventLoop()) {
                    cleanup.run();
                } else {
                    try {
                        channel.eventLoop().execute(cleanup);
                    } catch (RejectedExecutionException ignored) {
                        // Shutdown path requires lifecycle manager cleanup.
                    }
                }
            }
        });

        if (promise.isDone()) {
            cancelPending(id, promise);
            return;
        }

        try {
            ChannelFuture write =
                ctx.writeAndFlush(new Request(id, body));

            write.addListener(result -> {
                if (!result.isSuccess()) {
                    failOne(id, result.cause());
                }
            });
        } catch (RuntimeException error) {
            failOne(id, error);
        }
    }

    private void onTimeout(long id) {
        Pending entry = pending.remove(id);
        if (entry == null) {
            return;
        }

        entry.timer.cancel(false);
        entry.promise.tryFailure(
            new TimeoutException("requestId=" + id + " expired"));
    }

    private void failOne(long id, Throwable cause) {
        Pending entry = pending.remove(id);
        if (entry == null) {
            return;
        }

        entry.timer.cancel(false);
        entry.promise.tryFailure(
            cause != null ? cause :
            new IllegalStateException("Unknown write failure"));
    }

    private void cancelPending(
            long id, Promise<Response> expected) {
        Pending entry = pending.get(id);
        if (entry != null && entry.promise == expected) {
            pending.remove(id);
            entry.timer.cancel(false);
        }
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext context, Response response) {

        Pending entry = pending.remove(response.requestId());
        if (entry == null) {
            // Late, duplicate, or unknown response.
            unexpectedCount++;
            return;
        }

        entry.timer.cancel(false);
        entry.promise.trySuccess(response);
    }

    private void failAll(Throwable cause) {
        ArrayList<Pending> copy =
            new ArrayList<>(pending.values());
        pending.clear();

        for (Pending entry : copy) {
            entry.timer.cancel(false);
            entry.promise.tryFailure(cause);
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext context)
            throws Exception {
        failAll(new ClosedChannelException());
        super.channelInactive(context);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext context)
            throws Exception {
        failAll(new ClosedChannelException());
        ctx = null;
        super.handlerRemoved(context);
    }

    public long unexpectedResponses() {
        // Read only on owning EventLoop or corresponding test harness.
        return unexpectedCount;
    }
}
```

### 9.1. Key Design Points to Preserve

1. Callers can invoke `request` from any thread; all pending map mutations are dispatched to the EventLoop.
2. The deadline starts at API invocation and remaining time is computed once on the EventLoop.
3. Timers and promises belong to individual request IDs.
4. `MAX_PENDING` prevents unbounded map and scheduled task growth.
5. Responses are matched by ID, independent of arrival order.
6. One request timing out does not close the entire Channel.
7. Write failure only fails its matching entry; `channelInactive` handles things if the transport actually closes.
8. Cancellation cleans up the map without guaranteeing server stop.
9. Handler removal / Channel inactive fails all pending promises.
10. Because the handler holds state, **it must never be annotated `@Sharable`**.

### 9.2. Boundaries of the Sample Code

This is an educational scaffold. Production clients also need pool-wide quotas, handling callbacks rejected during shutdown, codec failures, cancelling requests while writes are pending, versioning/authorization, tracing, replay, and reconnects. If `request()` can be called before the connection is READY, define explicit rejection or a separate bounded queue and include that queueing time in the overall deadline.

## 10. Assembling the Two-Way Pipeline

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class ClientPipeline
        extends ChannelInitializer<SocketChannel> {

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(
            new LengthFieldBasedFrameDecoder(
                65_540, 0, 4, 0, 4),
            new LengthFieldPrepender(4),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new ResponseDecoder(),
            new RequestEncoder(),
            new RequestTracker()
        );
    }
}
```

Inbound (HEAD → TAIL):

```text
TCP byte stream
  → LengthFieldBasedFrameDecoder
  → StringDecoder
  → ResponseDecoder
  → RequestTracker
```

Outbound from `ctx.writeAndFlush(Request)` inside tracker (flows backward toward HEAD):

```text
Request
  → RequestEncoder (String)
  → StringEncoder (ByteBuf)
  → LengthFieldPrepender (4-byte length + payload)
  → TCP socket
```

Place `LengthFieldPrepender` **before** `StringEncoder` in the `addLast` list so outbound data passes backward through `StringEncoder` first and then hits the prepender.

### 10.1. Response Frames Do Not Equal Socket Reads

Two responses can arrive in a single read, or one response can span multiple reads. The length-prefix decoder isolates complete frames before parsing request IDs.

### 10.2. Error Responses Still Need Correlation

If the server returns a business error:

```text
ERR|101|NOT_FOUND
```

Extend the decoder/envelope to parse `ERR`, match by request ID, and fail only that matching promise with a business error. The minimal `ResponseDecoder` above handles only `RES`; production should not collapse all business errors into a generic Channel exception.

## 11. Bootstrap and Calling the Async API

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelOption;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.util.concurrent.Future;

public final class ClientMain {
    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup group = new NioEventLoopGroup(1);

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
                .handler(new ClientPipeline());

            ChannelFuture connect =
                bootstrap.connect("127.0.0.1", 9000);

            connect.addListener(result -> {
                if (!result.isSuccess()) {
                    System.err.println(
                        "Connect failed: " + result.cause());
                    return;
                }

                RequestTracker tracker =
                    result.channel().pipeline().get(RequestTracker.class);

                Future<Response> shortRequest =
                    tracker.request(result.channel(), "PING", 500);
                Future<Response> longRequest =
                    tracker.request(result.channel(), "GET_STATUS", 2_000);

                shortRequest.addListener(done ->
                    report("PING", done));
                longRequest.addListener(done ->
                    report("STATUS", done));
            });

            // Main thread may wait; never block on EventLoop.
            connect.channel().closeFuture().sync();
        } finally {
            group.shutdownGracefully().sync();
        }
    }

    private static void report(
            String name, Future<Response> future) {
        if (future.isSuccess()) {
            System.out.println(name + ": " + future.getNow());
        } else if (future.isCancelled()) {
            System.out.println(name + ": cancelled");
        } else {
            System.err.println(name + ": " + future.cause());
        }
    }
}
```

Netty Future listeners execute asynchronously; never call blocking `get()`/`sync()` inside handlers, as that can stall the very EventLoop needed to process the awaited responses.

With TLS, allow requests only after `SslHandler.handshakeFuture` and authentication/protocol negotiation succeed per readiness contract.

## 12. Four Critical Races

### 12.1. Response Beats Timeout

```text
pending[55] exists
→ Response(55) arrives
→ remove(55)
→ cancel timer
→ promise.trySuccess
→ late timeout callback runs: entry missing, no-op
```

### 12.2. Timeout Beats Response

```text
pending[55] exists
→ onTimeout(55)
→ remove(55)
→ promise.tryFailure(TimeoutException)
→ Response(55) arrives later
→ no pending[55], increment unexpectedResponses
```

### 12.3. Write Failure Races with Timeout

If write future fails first, `failOne` removes the entry before the timeout callback runs. If timeout wins first, the later write listener leaves the result unchanged.

A client SDK may choose to prioritize transport errors when two events happen closely together, provided it defines that policy explicitly. This example adopts *first terminal outcome wins*.

### 12.4. Caller Cancellation

Caller calls `future.cancel(false)`. Cleanup removes the entry and cancels the timer. If the request was already sent, the server may still process it; local cancellation is **not** an application-level `CANCEL`.

If the protocol supports `CANCEL`, it needs a request ID and rules for handling races against commits or already-sent responses.

## 13. Should One Request Timeout Close the Channel?

**By default, no:** closing the Channel fails all other still-valid requests.

```text
request A timeout=100 ms
request B timeout=5000 ms

A expires:
  Right: fail A, B continues.
  Wrong: automatically close socket, failing B too.
```

Still, there are valid reasons to evict a connection:

- Many consecutive requests time out, indicating an unhealthy peer.
- Prolonged heartbeat/read inactivity.
- Framing/codec desynchronization.
- TLS/authentication failure.
- Outbound pending bytes exceeding limits.
- Server sends protocol-invalid data or the session is no longer trustworthy.

**Request timeouts** and **connection health** are two policy layers. Request timeouts can feed signals into a circuit breaker without equating to a connection failure.

## 14. Overall Operation Deadline and Retries

An operation may retry across different Channels:

```text
Operation deadline: 3000 ms
Attempt #1: request timeout after 500 ms
Backoff: 200 ms
Attempt #2: request timeout after 800 ms
Backoff: 500 ms
Attempt #3: may use only the remaining budget
```

Do not grant a fresh 3000 ms on every attempt and accidentally blow past the SLA. Record a monotonic timestamp from the start of the operation:

```java
long opStarted = System.nanoTime();
long opBudget = TimeUnit.SECONDS.toNanos(3);

// Before each retry:
long remaining = opBudget - (System.nanoTime() - opStarted);
if (remaining <= 0) {
    // Stop retrying.
}
```

Per-attempt timeouts should be less than or equal to the remaining budget after accounting for connect/TLS/backoff. Idempotency keys can stay constant across retries of the same business operation; request IDs are typically freshly allocated per connection/attempt.

## 15. ID Reuse and Late Responses

A dangerous race:

```text
t=0    send request A id=7
t=100  A times out
t=110  reuse id=7 for B
t=120  old response for A arrives with id=7
```

If the pending map already holds B under key 7, B can be falsely completed.

Prevention:

- Never reuse IDs over the Channel's lifetime.
- When the ID space nears exhaustion, fail/rotate sessions per policy instead of wrapping.
- Include connection epoch/session tokens when messages can traverse multiple connections.
- Never feed raw responses from an old Channel into a new Channel's tracker.
- If the ID space must be small, use tombstones/cooldowns and collision-prevention protocols, which add complexity.

## 16. ChannelInactive and handlerRemoved

Once a Channel closes, no further pending responses can arrive over that connection. You must:

1. Copy the list of waiting pending entries.
2. Clear the map before notifying callers.
3. Cancel each timer.
4. Fail each promise with `ClosedChannelException` or a specific close error.
5. Clean up application-owned queues/retained buffers.
6. Record end-of-session metrics per policy.

A handler can also be removed while the Channel remains active; if the tracker is removed, its pending map can no longer receive responses, so it must `failAll` as well. Never shut down the `EventLoopGroup` just because one Channel or request failed: the group may be serving other Channels.

## 17. ByteBuf Ownership and Memory Leaks

In this lesson, `Request`/`Response` are plain Java objects wrapping Strings; framing/codecs create ByteBufs and manage ownership in the pipeline.

If a client retains ByteBufs for retries:

- Never retain a ByteBuf already released to `refCnt == 0`.
- If the buffer has not been handed to Netty, the application remains responsible for releasing it on timeout/cancel.
- Once a buffer is passed to `writeAndFlush`, never re-release it just because the caller timed out; outbound pipeline owns it per contract.
- If retaining `retainedSlice`/copies in a separate queue, clean them up on every success/failure/cancel/close branch.
- For request retries, consider re-serializing from immutable business objects rather than holding pooled buffers for long periods.

Larger pending maps hold more promises, timers, captured lambdas, and metadata. Even without ByteBuf leaks, an unbounded map can trigger `OutOfMemoryError`.

## 18. Backpressure, Write Watermarks, and Quotas

Capping `MAX_PENDING` per Channel is insufficient if producers write faster than the socket/server can consume.

Monitor:

- Pending request count.
- Pending outbound bytes.
- Channel writability.
- Non-terminal write futures count.
- EventLoop lag and timer queue depth.
- Total outstanding requests across the entire connection pool.

Example:

```java
bootstrap.option(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
```

When `channel.isWritable()` returns false, the application can reject new requests, pause producers, or use a bounded queue whose deadlines do not reset. Never block the EventLoop waiting for writability.

Per-request timers work well under bounded concurrency; millions of scheduled tasks still stress memory and CPU. Enforce quotas both per Channel and service-wide.

## 19. Connection Pools, Reconnects, and TLS

### 19.1. One Tracker per Channel

```text
Channel A: requestId=1 → Promise A1
Channel A: requestId=2 → Promise A2

Channel B: requestId=1 → Promise B1
Channel B: requestId=2 → Promise B2
```

ID 1 on Channel A is not ID 1 on Channel B. Every pipeline must instantiate its own tracker. If using a client-wide tracker, keys must include session/connection identity or protocol-wide global IDs.

### 19.2. Reconnect Does Not Revive Old Session Pending Entries

When Channel A closes, fail all of A's pending attempts. The higher-level operation layer decides whether to retry on Channel B after backoff; never silently move old promises/IDs onto another tracker unless the protocol supports it.

### 19.3. TLS Readiness

TCP connect success is not enough to send confidential requests. Wait for TLS handshake, authentication, and protocol negotiation. If the API accepts requests before READY, the app must reject or maintain a bounded queue and count wait time toward the operation deadline.

### 19.4. Client and Server Must Align on Timeout Semantics

The client sets a response deadline, while the server may enforce its own processing timeout. A server reply arriving past the client's deadline is treated as late even if the server considers the task successful. Cancellation/idempotency protocols must account for this gap.

## 20. Testing with EmbeddedChannel

`EmbeddedChannel` tests codecs, correlation, scheduled timeouts, and cleanup without real sockets. It does not fully simulate DNS/TCP connects, packet loss, congestion, or networked TLS handshakes.

### 20.1. Fixture for Building and Reading Length-Prefixed Frames

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

final class TestWire {
    static EmbeddedChannel open(RequestTracker tracker) {
        return new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(65_540, 0, 4, 0, 4),
            new LengthFieldPrepender(4),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new ResponseDecoder(),
            new RequestEncoder(),
            tracker
        );
    }

    static ByteBuf inbound(String text) {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        return Unpooled.buffer(4 + bytes.length)
            .writeInt(bytes.length)
            .writeBytes(bytes);
    }

    static String outboundText(ByteBuf buffer) {
        int length = buffer.readInt();
        if (length < 0 || length != buffer.readableBytes()) {
            throw new AssertionError("Unexpected frame length");
        }

        byte[] bytes = new byte[length];
        buffer.readBytes(bytes);
        return new String(bytes, StandardCharsets.UTF_8);
    }

    private TestWire() {}
}
```

When a test passes a buffer to `writeInbound`, it transfers ownership to the pipeline. When a test retrieves a `ByteBuf` via `readOutbound`, the test becomes the consumer and must release it after assertions.

### 20.2. Matching Responses When Server Replies Out of Order

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.concurrent.Future;
import org.junit.jupiter.api.Test;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import static org.junit.jupiter.api.Assertions.*;

class RequestTrackerTest {
    @Test
    void responsesMayArriveOutOfOrder() {
        RequestTracker tracker = new RequestTracker();
        EmbeddedChannel ch = TestWire.open(tracker);

        try {
            Future<Response> first =
                tracker.request(ch, "SLOW", 10_000);
            Future<Response> second =
                tracker.request(ch, "FAST", 10_000);

            ByteBuf out1 = ch.readOutbound();
            ByteBuf out2 = ch.readOutbound();
            assertNotNull(out1);
            assertNotNull(out2);

            try {
                assertEquals("REQ|1|SLOW",
                    TestWire.outboundText(out1));
                assertEquals("REQ|2|FAST",
                    TestWire.outboundText(out2));
            } finally {
                out1.release();
                out2.release();
            }

            assertFalse(ch.writeInbound(
                TestWire.inbound("RES|2|fast-result")));
            assertTrue(second.isSuccess());
            assertFalse(first.isDone());

            assertFalse(ch.writeInbound(
                TestWire.inbound("RES|1|slow-result")));
            assertTrue(first.isSuccess());
            assertEquals("slow-result", first.getNow().body());
            assertEquals("fast-result", second.getNow().body());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void timeoutAffectsOnlyItsOwnPromise() {
        RequestTracker tracker = new RequestTracker();
        EmbeddedChannel ch = TestWire.open(tracker);

        try {
            Future<Response> shortDeadline =
                tracker.request(ch, "A", 100);
            Future<Response> longDeadline =
                tracker.request(ch, "B", 5_000);

            ByteBuf out1 = ch.readOutbound();
            ByteBuf out2 = ch.readOutbound();
            assertNotNull(out1);
            assertNotNull(out2);
            out1.release();
            out2.release();

            // On Netty 4.1 versions supporting the virtual-time API:
            ch.advanceTimeBy(150, TimeUnit.MILLISECONDS);
            ch.runScheduledPendingTasks();

            assertTrue(shortDeadline.isDone());
            assertTrue(shortDeadline.cause() instanceof TimeoutException);
            assertFalse(longDeadline.isDone());
            assertTrue(ch.isActive());

            assertFalse(ch.writeInbound(
                TestWire.inbound("RES|2|success")));
            assertTrue(longDeadline.isSuccess());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

In certain Netty 4.1 versions, `EmbeddedChannel.advanceTimeBy(...)` advances simulated time. If unavailable in your version, substitute an appropriate fake clock/scheduler; never rely on exact millisecond sleeps in tests. Verify your version and scheduler implementation in practice.

### 20.3. Late Responses Must Not Be Assigned to Another Request

These test methods can be added to `RequestTrackerTest` above:

```java
@Test
void cancelledRequestDoesNotCaptureLateResponse() {
    RequestTracker tracker = new RequestTracker();
    EmbeddedChannel ch = TestWire.open(tracker);

    try {
        Future<Response> old =
            tracker.request(ch, "OLD", 10_000);
        Future<Response> current =
            tracker.request(ch, "CURRENT", 10_000);

        ByteBuf a = ch.readOutbound();
        ByteBuf b = ch.readOutbound();
        assertNotNull(a);
        assertNotNull(b);
        a.release();
        b.release();

        assertTrue(old.cancel(false));
        ch.runPendingTasks();

        assertFalse(ch.writeInbound(TestWire.inbound("RES|1|late")));
        assertEquals(1L, tracker.unexpectedResponses());
        assertFalse(current.isDone());

        assertFalse(ch.writeInbound(TestWire.inbound("RES|2|current")));
        assertTrue(current.isSuccess());
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

The test uses cancellation to leave a terminated entry; responses arriving after cancellation or after timeout must never complete another promise.

### 20.4. Closing the Channel Must Fail All Unfinished Requests

```java
@Test
void closeCompletesAllPendingAsFailure() {
    RequestTracker tracker = new RequestTracker();
    EmbeddedChannel ch = TestWire.open(tracker);

    try {
        Future<Response> a = tracker.request(ch, "A", 5_000);
        Future<Response> b = tracker.request(ch, "B", 5_000);

        ch.close();
        ch.runPendingTasks();

        assertTrue(a.isDone());
        assertTrue(b.isDone());
        assertFalse(a.isSuccess());
        assertFalse(b.isSuccess());
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

Here `finishAndReleaseAll` cleans up remaining outputs in `EmbeddedChannel`. Real tests should also verify `cause()`, `handlerRemoved`, cancelled timers, and zero leaked retained messages.

### 20.5. Testing Timeout From Caller Invocation Time

Add a test where `request` is called from another thread while the EventLoop task waits before executing. If the deadline expires before the EventLoop picks up the task, the request must fail without emitting outbound bytes. Inject a monotonic clock and a time-controllable executor rather than blocking the EventLoop with sleep.

## 21. Races, Concurrency, and Cancellation

Even though each Channel has one EventLoop, callers can run on other threads, completion listeners can submit more requests, and shutdown can coincide with timeouts.

Key rules:

- **Only the owning EventLoop** mutates the pending map.
- External request APIs schedule tasks instead of mutating `HashMap` directly.
- Check `promise.isDone()` before sending to avoid transmitting already-cancelled requests.
- Completion/cancel callbacks remove the pending entry only if the promise matches.
- Timer callbacks must check the map because `cancel(false)` cannot stop an already-running callback.
- Never reuse request IDs; prevent late callbacks from affecting new requests.
- Never run blocking logic inside response listeners, timers, or handlers.
- On executor shutdown, fail pending entries and reject new requests per lifecycle policy.

### 21.1. When Write Failure Coincides with Response

If `writeFuture` failure and a timeout callback contend, whichever removes the entry first determines the outcome. If a valid response already arrived, subsequent completion callbacks must not flip the result. This is the *first terminal outcome wins* policy.

### 21.2. Do Not Use synchronized to Patch a Broken Design

Locking around a `HashMap` eliminates data races without solving ordering, lifecycle, timeout deadlines, or reentrancy. Confining state to the EventLoop keeps the model simpler and easier to test.

### 21.3. Timeout Cannot Delete Work Already Reached by the Server

Caller cancellation only stops client-side waiting. If business logic demands remote cancellation, add a `CANCEL` message with request ID and specify how to handle races when the server already committed, a response is in flight, or `CANCEL` arrives too late.

## 22. Observability: Measure per Request, Not Just per Socket

| Metric | Meaning |
| --- | --- |
| `tcp_client_requests_started_total` | Requests accepted |
| `tcp_client_request_outcomes_total` | Success/business error/timeout/cancel/write failure |
| `tcp_client_request_duration_seconds` | From API invocation to terminal outcome |
| `tcp_client_pending_requests` | Pending entry count |
| `tcp_client_unexpected_responses_total` | Late, duplicate, and unknown responses |
| `tcp_client_outbound_pending_bytes` | Bytes waiting to be written |
| `tcp_client_request_rejected_total` | Quota exceeded or not READY |
| `tcp_client_connections_active` | Active Channels |
| `tcp_client_connection_closes_total` | Connection close reasons |
| `event_loop_lag_seconds` | EventLoop delay, which can delay timers |

Use low-cardinality labels like request type, endpoint group, or outcome. Never place request IDs, tokens, payloads, or raw exception messages into metric labels. Logs and traces may include correlation IDs per security policy.

Diagnostic guide:

- Only `GET_REPORT` times out → inspect the handler or dependency processing `REPORT`.
- All requests on a Channel time out → inspect peer, network, writability, and EventLoop lag.
- Heartbeats arrive yet requests stall → `ReadTimeoutHandler` cannot replace per-request deadlines.
- Outbound pending grows before timeouts → inspect backpressure and slow server consumption.
- Unexpected responses spike → overly short deadlines, slow server replies, duplicates, or correlation bugs.
- Pending does not drop to 0 after close → missing lifecycle cleanup.

## 23. Retrying and Idempotency for Side-Effecting Operations

Example client send:

```text
CREATE_ORDER requestId=12
idempotencyKey=order-create-abc
```

The server might commit the order while the response arrives past deadline. If the client retries as a brand-new operation with a different key, it can create a duplicate order.

Safe policy:

1. Maintain an overall operation deadline.
2. Distinguish read-only requests from side-effecting requests.
3. Retry the same operation with a stable idempotency key if the server supports it.
4. Allocate a fresh request ID per attempt as needed.
5. Exponential backoff/jitter with a retry budget.
6. Never retry once no deadline budget remains.
7. Never blindly retry all pending requests after `channelInactive`.

Separation of responsibilities:

| Component | Responsibility |
| --- | --- |
| `RequestTracker` | Single attempt: correlation, timers, promises, cleanup |
| `ConnectionManager` | TCP/TLS, readiness, health, Channel pool, reconnect |
| `OperationClient` | Overall deadline, idempotency, retries, business semantics |

A tracker cannot safely decide to retry `CREATE_ORDER` because it has no knowledge of whether the server already committed.

## 24. Common Implementation Mistakes

**Mistake 1 — Using ReadTimeoutHandler to time out individual requests.** Heartbeats or other responses keep the Channel non-idle.

**Mistake 2 — Using a single timer for the entire Channel.** Requests have distinct deadlines.

**Mistake 3 — Matching responses FIFO.** Asynchronous servers can respond out of order.

**Mistake 4 — Mutating the pending HashMap from multiple threads.** Confine to the EventLoop or synchronize intentionally.

**Mistake 5 — Closing the Channel as soon as one request times out.** Breaks other still-valid requests.

**Mistake 6 — Not removing pending entries after success.** Leaks timers and promises.

**Mistake 7 — Forgetting to cancel timers on response.** Causes wasted callbacks and double-completion risks.

**Mistake 8 — Calling setSuccess/setFailure blindly in races.** Use `trySuccess`/`tryFailure` and remove-before-complete.

**Mistake 9 — Reusing request IDs after timeout.** Old responses can complete new requests.

**Mistake 10 — Resetting the timeout once the request finally gets scheduled on the EventLoop.** Hides queueing delay from the SLA.

**Mistake 11 — Not calling failAll on Channel close or handler removal.** Callers can hang.

**Mistake 12 — Treating local cancellation as remote rollback.** Requires a `CANCEL` protocol.

**Mistake 13 — Omitting MAX_PENDING or global quotas.** Causes OOM even with zero ByteBuf leaks.

**Mistake 14 — Blocking the EventLoop to wait on futures.** Delays the very responses and timers you are waiting for.

**Mistake 15 — Retrying side-effecting operations without idempotency.** Can duplicate data.

**Mistake 16 — Mixing TLS/connect timeouts with request deadlines.** They govern separate phases.

**Mistake 17 — Sharing a single static tracker across multiple Channels.** Causes collisions and wrong-scope cleanup.

**Mistake 18 — Logging sensitive payloads for diagnostics.** Log trace IDs and error categories instead of tokens or private data.

## 25. Self-Check Questions and Exercises

1. Why cannot `ReadTimeoutHandler` replace per-request timeouts?
2. TCP preserves byte order; why can responses still arrive out of request order?
3. Over what scope must a request ID be unique?
4. How do request IDs and idempotency keys differ?
5. What terminal outcomes can a pending Promise have?
6. Why remove the pending entry before completing the promise?
7. How does a deadline starting at API invocation differ from one starting at write success?
8. Why is `System.nanoTime` suitable for timeouts?
9. Why must timer callbacks still check the map even after `cancel(false)`?
10. Does caller cancellation after write force the server to stop?
11. When a request times out, when should you keep vs. close the Channel?
12. How do you prevent old responses from completing a reused request ID?
13. What must `channelInactive` clean up?
14. Must `handlerRemoved` also fail pending entries?
15. Why is the `MAX_PENDING` quota important even for tiny requests?
16. How does TLS readiness affect the overall operation deadline?
17. How should a multi-Channel connection pool organize pending maps?
18. Should a new retry attempt reset the overall operation deadline?
19. Which scenarios can `EmbeddedChannel` test?
20. Which cases require socket/TLS integration tests?

**Exercise A — Multiplex:** send three requests, return responses in order 3–1–2, and verify all three promises match properly.

**Exercise B — Independent deadlines:** one request has a 100 ms timeout and another has a 5-second timeout; only the first fails.

**Exercise C — Races:** simulate timeout, response, and cancellation happening closely together; ensure no double-completion.

**Exercise D — Cleanup:** close a Channel holding five pending requests; verify all promises finish and timers are cancelled.

**Exercise E — Quota:** send more than 128 pending requests and verify excess requests are rejected fast without unbounded accumulation.

**Exercise F — Idempotency:** `CREATE_ORDER` committed yet its response arrived late; retry with the same idempotency key and a fresh request ID, verifying no duplicate order is created.

## 26. Key Takeaways

**Per-request timeouts on a shared TCP connection require individual request IDs, pending entries, promises, and deadlines.** Connect timeouts, TLS handshake timeouts, and Channel read idle handlers do not replace per-request business timeouts. In Netty, manage maps and timers on the owning EventLoop using monotonic clocks, `ScheduledFuture`, remove-before-complete, and `trySuccess`/`tryFailure` to handle races cleanly. Late responses must be ignored; healthy other requests keep running. On write failures, cancellations, `handlerRemoved`, or `channelInactive`, perform complete cleanup; on retries, enforce overall operation deadlines and idempotency contracts. Separating **request lifecycles** from **connection lifecycles** is foundational to building safe multiplexed Netty TCP clients free of memory leaks and backpressure issues.

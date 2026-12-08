# Tracking Pending Request State While Awaiting Responses

In the **TCP client** chapter of module **RUNTIME_NETWORK_ENGINE_NETTY**, an asynchronous client cannot assume that right after calling `writeAndFlush(request)`, the corresponding reply will immediately appear in the same call. A TCP `Channel` may have multiple concurrent requests waiting; responses arrive later, may be processed asynchronously, may arrive out of order depending on the application protocol, or may never arrive due to timeouts, connection closure, or server failures.

The problem to solve is **tracking pending requests**: when sending a request, the client creates a temporary record holding a **request ID**, an object representing the result, a deadline, and the metadata needed to complete or fail the request. When a response arrives, the client uses the request ID to look up the right record; when a timeout fires or the Channel closes, the client frees the record, fails the result with an error, and avoids holding state indefinitely.

Imagine a client sending three requests back-to-back:

```text
send request #101: fetch profile
send request #102: check inventory
send request #103: check permissions
```

Responses might complete in the order `#103`, `#101`, `#102` if the server processes concurrently and the protocol allows multiple in-flight requests. Relying on a single `lastRequest` variable or a FIFO queue assuming responses always arrive in order can misroute results. A `pendingById` map identifies which request owns each response.

> **Principle:** The `ChannelFuture` from `writeAndFlush` reports the outcome of the write operation, **not** the business outcome of the request. A request/response protocol requires **a dedicated future or promise**, completed by a response with a matching correlation ID, a timeout, a write failure, or connection closure.

This lesson connects to the goals of **RUNTIME_NETWORK_ENGINE_NETTY**: building asynchronous network clients/servers, understanding EventLoop, Channel, codecs, reference counting, backpressure, and TLS; testing with `EmbeddedChannel`; and strictly avoiding blocking waits on the EventLoop.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why pending requests must be tracked in a TCP client with multiple asynchronous operations.
2. Design a wire protocol with request IDs and response types to match results accurately.
3. Distinguish write completion, response completion, timeouts, and cancellation.
4. Build a `Map<requestId, PendingRequest>` with a clear lifetime per Channel.
5. Register pending entries before writing, schedule deadlines, remove entries on response/error/timeout, and handle close.
6. Handle late responses, missing IDs, duplicate IDs, malformed responses, and ID wraparound.
7. Bound pending request counts, memory usage, and tasks queued onto the EventLoop to prevent overload.
8. Use the EventLoop to serialize map updates without blocking I/O.
9. Avoid retaining inbound `ByteBuf`s past handler auto-release; keep only needed application data.
10. Write a Netty 4.1.x TCP client/server and test it with `EmbeddedChannel`, including out-of-order responses.

## 2. Why Isn't the Write Future Enough to Know a Request Finished?

Netty returns a `ChannelFuture` when code calls `channel.writeAndFlush(outbound)`.

```java
ChannelFuture writeFuture = channel.writeAndFlush(outbound);

writeFuture.addListener(done -> {
    if (done.isSuccess()) {
        System.out.println("Write completed");
    } else {
        System.err.println("Write failed: " + done.cause());
    }
});
```

Write success does not mean the server has:

- Received the full frame and decoded the message.
- Authenticated the request.
- Executed business logic or committed a transaction.
- Constructed a response.
- Sent the response back.
- Ensured the response was processed by the client.

Similarly, write failure shows the write path errored, yet does not always prove the server never processed the request if the connection broke after partial or complete bytes left the socket. For operations with side effects, use an **idempotency key** or a status query mechanism when retrying.

### 2.1. Two Different Lifecycles

```mermaid
sequenceDiagram
    participant Caller as Caller
    participant Client as Netty Client
    participant Server as TCP Server

    Caller->>Client: request(payload)
    Client->>Client: reserve slot, put pending[id]
    Client->>Server: writeAndFlush(frame[id])
    Note over Client: Write ChannelFuture completes
    Server->>Server: process business logic
    Server-->>Client: response[id]
    Client->>Client: remove pending[id], cancel deadline
    Client-->>Caller: requestFuture completed
```

A request future being `PENDING` while the write future is already `SUCCESS` is completely normal.

### 2.2. Reasons Pending Entries Fail to Disappear on Their Own

- Server never responds or responds too slowly.
- Server returns a response with the wrong ID.
- Corrupted frame / decoder fails to parse response.
- Connection closes without the client failing waiting requests.
- Caller cancels the request, yet map retains the future and timer.
- Client reconnects while retaining pending entries from the old Channel.
- Response arrives past deadline, leaving no valid waiting request.
- Blocked business callback slows the EventLoop from processing responses and timeouts.

Without cleanup and quotas, the pending map can grow until OOM even when Netty buffers are released properly.

## 3. Designing a Wire Protocol with Correlation IDs

Examples throughout this lesson use a binary format:

```text
+---------------------+------------------+----------+----------------+
| length: 4 B         | requestId: 4 B   | kind: 1 B| UTF-8 body      |
+---------------------+------------------+----------+----------------+
  big-endian              big-endian

length = 4 + 1 + body.length
Total frame on wire = 4 + length
```

Conventions:

- `requestId` is a positive 32-bit integer allocated by the client, **unique within a Channel session**.
- `kind = 1`: request from client to server.
- `kind = 2`: success response.
- `kind = 3`: error response.
- `body` is a UTF-8 payload, capped at 4096 bytes in the demo.
- `length` is the byte count **after the length field**: 4-byte ID + 1-byte kind + payload.

### 3.1. Byte Example

Request ID = 7, kind = 1, body = `PING` (4 bytes):

```text
00 00 00 09   00 00 00 07   01   50 49 4E 47
| length=9 |  | id = 7   | |K|  | P  I  N  G|
```

Total frame length: `4 + 9 = 13` bytes. Server replies:

```text
00 00 00 09   00 00 00 07   02   50 4F 4E 47
| length=9 |  | id = 7   | |K|  | P  O  N  G|
```

The client receives response ID 7 and looks up `pendingById.get(7)`. It never uses "the most recently sent request" to guess who owns a response.

### 3.2. Choosing Uniqueness Scope for Request IDs

| Scope | How to Guarantee | Notes |
| --- | --- | --- |
| Single Channel/connection | Incrementing counter, never colliding among live requests | Standard for TCP request/response |
| Across reconnects | Combine with connection/session ID or UUID if required by protocol | ID 7 on a new Channel is not ID 7 from an old session |
| Multiple client instances | ID + client identity/session identity | Useful for tracing and routing |
| Business systems with retries | Idempotency key stable across retries | Distinct from correlation ID used solely to match responses |

**A correlation ID does not automatically make a request idempotent.** The ID identifies which in-channel request a response belongs to; an idempotency key controls side effects when re-executing business logic.

### 3.3. Protocols That Do Not Support Multiple In-Flight Requests

If a server guarantees one request at a time and returns no response ID, the client can hold one pending slot and await the response before sending the next. Still, you must **enforce that contract** with timeouts and close policies. Never rely on FIFO queues when the server might respond out of order or emit unsolicited events.

## 4. Structure of a PendingRequest

A pending record should store **only the minimum required**:

| Field | Meaning | Lifecycle |
| --- | --- | --- |
| `requestId` | Key for matching responses | From ID allocation until request ends |
| `future/promise` | Returns async result to caller | Completed once |
| `timeoutTask` | Cancels wait on deadline | Cancelled on response/error/cancel |
| `createdAt/deadline` | Measures latency and sets timeout | Per metrics needs |
| `operation/expectedKind` | Validates response per protocol | Prevents mismatched reply types |
| `requestBody` or metadata | Only if needed for safe retry/tracing | Avoid holding large payloads needlessly |
| `reservationToken` | Quota granted to the pending entry | Released exactly once |

Do not store direct references to inbound `ByteBuf`s if business logic only needs a parsed String or small DTO. `SimpleChannelInboundHandler<ByteBuf>` auto-releases buffers after `channelRead0`; keeping references without `retain`/copy causes use-after-release, while retaining indefinitely prevents direct memory from returning to the allocator.

### 4.1. Terminal States

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> PENDING: registered and request written
    QUEUED --> CANCELLED: cancelled before write
    PENDING --> COMPLETED: response with matching ID
    PENDING --> REMOTE_ERROR: response type ERR
    PENDING --> TIMED_OUT: deadline
    PENDING --> CANCELLED: caller cancel
    PENDING --> WRITE_FAILED: ChannelFuture failure
    PENDING --> CONNECTION_CLOSED: channelInactive
    COMPLETED --> [*]
    REMOTE_ERROR --> [*]
    TIMED_OUT --> [*]
    CANCELLED --> [*]
    WRITE_FAILED --> [*]
    CONNECTION_CLOSED --> [*]
```

Each request must terminate **exactly once**. A response and a timeout can occur very close together; the system must pick one winner, and the loser must never release quota a second time.

## 5. Per-Channel Map and EventLoop Ownership

A typical structure:

```java
private final Map<Integer, PendingRequest> pendingById =
    new HashMap<>();
```

If all map insertions/removals/lookups run on the **Channel's EventLoop**, a plain `HashMap` suffices for per-connection state. External threads must never call `pendingById.put` or `remove` directly.

```java
channel.eventLoop().execute(() -> {
    // Access map and Channel state only here.
    registerAndSendRequest(...);
});
```

Inbound handlers, timeout tasks, and write Future listeners on a Channel normally execute on the Channel's executor as well. Because `CompletableFuture` callbacks can fire on arbitrary threads, always **dispatch map mutations back to the EventLoop**.

### 5.1. Why Not Always Use ConcurrentHashMap?

`ConcurrentHashMap` can mask ownership bugs without making the multi-step sequence "check slot → allocate ID → put map → schedule timer → write" atomic. Serializing these steps on the EventLoop simplifies reasoning.

Conversely, if an architecture forces multiple threads to mutate the pending map directly, synchronization must cover the combined invariants—not just the Map type.

### 5.2. Pending State Must Belong to the Right Session

Each connection can have a fresh handler and map:

```text
Connection A:
  pendingById: {1, 2, 3}

Connection A disconnects:
  failAll + clear map

Connection B (reconnect):
  pendingById: {}  // New session.
```

Never carry A's pending entries onto B to "keep waiting" unless the protocol explicitly supports session resumption. A response from an old session must not complete a future belonging to a new session.

## 6. Register Before Write, Remove on Completion

A safe flow:

1. Check Channel is active and request is valid.
2. Check **pending slot limit** and memory budget.
3. Allocate a request ID never reused in the same session.
4. Create `PendingRequest` and deadline task.
5. Insert record into `pendingById` **before calling write**.
6. Encode frame and call `writeAndFlush`.
7. Monitor write failure to fail the pending entry.
8. On response: look up by ID, remove, cancel timer, return permit, complete future.
9. On timeout/cancel/close: remove, cancel timer, return permit, complete future exceptionally unless already cancelled by caller.

Why does step 5 precede step 6? With a fast server or `EmbeddedChannel`, the response handler may execute before the client finishes registering the request if you write first and insert into the map afterward. In that case, the response appears orphaned.

### 6.1. "Remove Before Complete" Ordering Matters

Logic example:

```java
PendingRequest p = pendingById.remove(responseId);
if (p == null) {
    // Late, duplicate, unsolicited, or invalid ID.
    return;
}

p.timeoutTask.cancel(false);
releasePendingSlot();
p.result.complete(decodedResponse);
```

Removing, cancelling the deadline, and releasing the slot **before completing** keeps invariants easy to uphold. `CompletableFuture.complete` may invoke user callbacks synchronously on the completing thread; that callback could send a new request or read metrics. Avoid leaving the completed entry in the map while user callbacks run.

**Important note:** Callbacks attached via `thenApply(...)` or `whenComplete(...)` can execute on the EventLoop, so never perform blocking I/O inside them. Use `thenApplyAsync(..., boundedBusinessExecutor)` for heavy work.

## 7. Timeouts: Never Wait Indefinitely for Responses

Each request needs an operation-appropriate timeout. In Netty, schedule it via the EventLoop:

```java
ScheduledFuture<?> timeoutTask =
    ctx.executor().schedule(
        () -> failPending(
            requestId,
            new TimeoutException("Response deadline exceeded")),
        2,
        TimeUnit.SECONDS);
```

Scheduled timers are not hard real-time deadlines: if the EventLoop is blocked, the timeout callback is delayed too. Therefore avoid `Thread.sleep()`, `Future.get()`, blocking JDBC, or heavy CPU work inside Channel handlers.

### 7.1. What Does Timeout Mean?

A client timeout means **the client stopped waiting for the result at that deadline**; it does not prove the server never executed the request. The server may have committed the operation while the response was lost or delayed.

| Scenario | Client State | Possible Server State |
| --- | --- | --- |
| Request failed before transport write | Write failed | Never saw request or saw partial data, depending on error |
| Write succeeded, no response arrived | Timed out | Unprocessed, in progress, or already processed |
| Response arrived after timeout | Late reply, no longer pending | Server may have just completed |
| Caller cancelled future | No longer waiting | Server may still be processing |

For operations with side effects like money transfers or placing orders, retries must use idempotency keys and server-stored outcomes. Never blindly auto-retry every timeout.

### 7.2. Late Responses

A sound design:

```text
t=0     send requestId=100
t=2s    deadline -> remove pending[100], complete TimeoutException
t=3s    response(requestId=100) arrives
        -> no pending[100], drop and increment late-response metric
```

Using monotonically increasing IDs that are never reused within the same connection ensures a late response can never be misassigned to a new request. Reusing request IDs requires a sufficiently safe cooldown or explicit session epochs, especially across retries and reconnects.

### 7.3. Cancelling Timeout Tasks

When a response arrives or a request is cancelled, call `timeoutTask.cancel(false)` and drop the pending reference. Forgetting to cancel deadlines lets thousands of unneeded timers linger until expiration, retaining objects and request state longer than necessary.

## 8. Cancellation Stops Local Waiting, Not Server Execution

A caller can do:

```java
CompletableFuture<String> result = client.request(
    "LOOKUP item-42", Duration.ofSeconds(2));

result.cancel(false);
```

Directly, this means the caller no longer wants the result on this future. It does **not** recall bytes already written to TCP or guarantee the server stopped executing.

To cancel on the server, the protocol needs an explicit message like `CANCEL(requestId)`, authorization rules, and idempotent cancellation. Even when the server receives CANCEL, committed operations generally cannot roll back.

### 8.1. Cancellation Can Run on Another Thread

`CompletableFuture.cancel` may be called from a UI thread, HTTP thread, or another scheduler. Therefore handlers should:

- Attach a listener observing future cancellation.
- Dispatch pending removal onto `channel.eventLoop()`.
- Cancel the deadline and release quota exactly once.
- Never mutate the map directly from caller threads.
- Never reuse the request ID after cancellation in the same session.

### 8.2. Cancelling Before the EventLoop Registers the Entry

A caller might call `request()` and cancel immediately while the send task is still sitting in the EventLoop queue. The send task should check `future.isDone()` before allocating an ID, encoding, or writing. It must also release the reserved admission slot, otherwise quota leaks even though nothing hit the wire.

### 8.3. Cancelling After the Request Was Sent

If the cancellation callback runs after `writeAndFlush`, the client can remove the pending entry, though it **cannot reliably stop the request**. When the server returns a late response, the client drops it and avoids completing any other future.

## 9. Write Failure, Framing Failure, and Channel Close

A request/response system must distinguish:

| Event | Action on Pending Map |
| --- | --- |
| Write Future succeeds | **Do not remove pending**; keep awaiting response |
| Write Future fails | Fail associated request; typically close and fail entire Channel |
| Response type OK, valid ID | Remove, cancel timer, complete success |
| Response type ERR, valid ID | Remove, cancel timer, complete remote error |
| Response with no waiting ID | Late/duplicate/unsolicited; ignore or increment violation counter |
| Corrupted response framing | Stream untrustworthy; fail all and close |
| TLS record/handshake error | Fail all and close |
| `channelInactive` | Fail all remaining pending entries and clear map |
| Caller cancel | Remove and release quota, drop late response |
| Timeout | Remove and complete TimeoutException |

### 9.1. Fail All When Connection Becomes Unusable

Once a Channel is broken, pending entries on it cannot wait forever:

```java
List<PendingRequest> snapshot =
    new ArrayList<>(pendingById.values());
pendingById.clear();

for (PendingRequest p : snapshot) {
    p.deadline.cancel(false);
    releasePendingSlot();
    p.result.completeExceptionally(
        new ClosedChannelException());
}
```

Take a snapshot and clear the map **before completing futures** so user callbacks running inline on the EventLoop cannot mutate the map mid-iteration. This is illustrative; `releasePendingSlot` belongs to application admission control.

### 9.2. Do Not Fail All Requests When Only One Fails

An `ERR NOT_FOUND` response for request ID 22 normally fails only request 22 without ruining the Channel. Conversely, `SSLException` or malformed framing compromises the entire session and warrants failing all pending entries.

### 9.3. Connection Close Can Arrive Before the Write Listener

Netty may emit multiple events closely together. `channelInactive` and the write failure listener can both race to fail a pending entry. Idempotent removal/cleanup logic must ensure only one branch releases quota; the other sees the ID is absent and exits.

## 10. Bounding Pending Requests and TCP Client Memory

An unbounded pending map can crash a client even when the server works properly but runs slowly.

For example, 10,000 connections each holding 200 pending records:

```text
10,000 × 200 = 2,000,000 pending records
```

Each record also holds a future, timeout task, correlation ID, callbacks, and potentially the request body. Even a few hundred bytes of metadata per record builds a huge footprint; retaining multi-KiB `ByteBuf`s grows memory far faster.

### 10.1. Quotas to Combine

| Quota | Protects Against |
| --- | --- |
| `maxPendingRequestsPerChannel` | Unbounded future/timer/map growth |
| `maxRequestBodyBytes` | Oversized individual requests |
| `maxResponseFrameLength` | Decoder cumulation and inbound memory spikes |
| `maxQueuedSubmissions` | Tasks queued in EventLoop before pending registration |
| `maxPendingOutboundBytes` | Slow peer/server, outbound write queue |
| `requestDeadline` | Requests holding slots forever |
| `maxConnections` | Many small connections exhausting memory/FDs |
| `maxGlobalPendingRequests/Bytes` | Multiple client instances surging together |
| `reconnectRateLimit` | Preventing reconnect storms |

`Channel.isWritable()` is an outbound backpressure signal, not a total counter of pending response state. `WriteBufferWaterMark` **does not prevent** applications from calling `writeAndFlush` more. Always enforce application quotas.

### 10.2. Bounding Right Before the EventLoop Queue

If the application accepts 1 million `client.request()` calls from multiple threads and *only then* checks `pending.size()` inside the EventLoop, 1 million Runnables have already been enqueued; the client can still run out of memory.

Solution: an **atomic admission permit** right at the API boundary:

```java
private final AtomicInteger accepted = new AtomicInteger();

boolean tryAcquire(int max) {
    for (;;) {
        int current = accepted.get();
        if (current >= max) return false;
        if (accepted.compareAndSet(current, current + 1)) {
            return true;
        }
    }
}
```

The permit must be released when a send is rejected **or** when the pending entry terminates. In particular, caller cancellation before the task runs must also have a path to return the permit. The demo in Section 12 uses a counter like this per connection.

### 10.3. Timeouts Do Not Replace Capacity Limits

With `maxPending = 10,000` and a 30-second timeout, 10,000 pending entries can still sit in memory for a long time. Setting a 50 ms timeout when the server normally takes 200 ms causes false expirations and retry storms. Size quotas and timeouts using SLAs, latency distributions, total throughput, and real resources—never guesswork.

## 11. Request/Response Pipeline Design

The example client uses:

```text
Outbound:
RequestTracker
  → ByteBuf containing length + requestId + kind + body
  → TCP socket

Inbound:
TCP bytes
  → LengthFieldBasedFrameDecoder
  → RequestTracker (SimpleChannelInboundHandler<ByteBuf>)
  → PendingRequest completed by requestId
```

The client encodes outbound `ByteBuf`s directly so the example stays focused on state tracking. Larger systems can separate `MessageToByteEncoder` and `ByteToMessageDecoder` to formalize request/response schemas.

### 11.1. Why Must the Decoder Precede RequestTracker?

TCP does not guarantee one read holds one response. The length-field decoder waits for a complete frame, strips the 4-byte length, and forwards a `ByteBuf` containing:

```text
[requestId: 4 B][kind: 1 B][payload]
```

The tracker verifies at least 5 readable bytes before reading ID/kind, validates kind, and looks up the ID in the map. Never read IDs directly from raw TCP chunks without framing.

### 11.2. Inbound ByteBuf Release Responsibility

`SimpleChannelInboundHandler<ByteBuf>` auto-releases inbound messages after `channelRead0`. The tracker should decode the body into a `String` or DTO and complete the future, rather than storing `ByteBuf` in the map.

If a `ByteBuf` must be returned to the caller, transfer ownership explicitly: `retain`/`copy` before the handler returns, with the caller responsible for release and handling cancellation paths. Using `CompletableFuture<ByteBuf>` without defining an owner easily causes leaks or use-after-release bugs.

## 12. Complete Example: TCP Client with Pending Map, Deadlines, and Cancellation

The Java + Netty 4.1 example below supports multiple requests on one Channel; responses are matched by ID regardless of arrival order. Features:

- IDs 1..`Integer.MAX_VALUE`, **never reused within the same Channel**; when exhausted, require a new session.
- At most 32 API-accepted unfinished requests, including tasks waiting in the EventLoop queue.
- Request/response payloads capped at 4096 UTF-8 bytes.
- Per-request timeout using `EventLoop.schedule`.
- Caller-thread cancellation handled by dispatching onto the EventLoop.
- No inbound buffers retained in the pending map.
- Fail-all on framing/transport errors or Channel inactive.
- Early rejection when Channel is inactive/unwritable or ID/session is invalid.

This is an educational example highlighting ownership and pending lifecycles. Production requires service-wide quotas, telemetry, TLS, retries/idempotency, and SLA-aligned admission policies.

### 12.1. `CorrelatedTcpClient.java` Source

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

import java.io.IOException;
import java.nio.channels.ClosedChannelException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

public final class CorrelatedTcpClient implements AutoCloseable {
    static final int MAX_BODY = 4096;
    static final int META_BYTES = 5; // requestId(4) + kind(1)
    static final int MAX_FRAME = 4 + META_BYTES + MAX_BODY;

    static final int REQUEST = 1;
    static final int RESPONSE_OK = 2;
    static final int RESPONSE_ERROR = 3;

    private final NioEventLoopGroup io = new NioEventLoopGroup(1);
    private final ResponseTracker tracker = new ResponseTracker();
    private volatile Channel channel;

    public void connect(String host, int port)
            throws InterruptedException {
        if (channel != null) {
            throw new IllegalStateException(
                "One client instance owns one connection");
        }

        Channel ch = new Bootstrap()
            .group(io)
            .channel(NioSocketChannel.class)
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5000)
            .option(ChannelOption.WRITE_BUFFER_WATER_MARK,
                new WriteBufferWaterMark(
                    16 * 1024, 64 * 1024))
            .handler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    ch.pipeline()
                        .addLast("framing",
                            new LengthFieldBasedFrameDecoder(
                                MAX_FRAME, 0, 4, 0, 4, true))
                        .addLast("tracker", tracker);
                }
            })
            .connect(host, port)
            .sync() // Call only from main/outside EventLoop.
            .channel();

        channel = ch;
    }

    public CompletableFuture<String> request(
            String body, Duration timeout) {
        Channel ch = channel;
        if (ch == null) {
            CompletableFuture<String> failed =
                new CompletableFuture<>();
            failed.completeExceptionally(
                new IllegalStateException("Not connected"));
            return failed;
        }
        return tracker.request(ch, body, timeout);
    }

    @Override
    public void close() {
        Channel ch = channel;
        if (ch != null) {
            ch.close().syncUninterruptibly();
        }
        io.shutdownGracefully().syncUninterruptibly();
    }

    // Each tracker instance belongs to exactly one Channel.
    static final class ResponseTracker
            extends SimpleChannelInboundHandler<ByteBuf> {
        private static final int MAX_PENDING = 32;
        private static final int MAX_UNMATCHED = 8;

        private final Map<Integer, Pending> pending =
            new HashMap<>();
        // Atomic permit includes tasks enqueued before map insertion.
        private final AtomicInteger accepted =
            new AtomicInteger();

        // Mutated only on the Channel's EventLoop.
        private long nextRequestId = 1;
        private int unmatchedResponses;
        private boolean closing;

        CompletableFuture<String> request(
                Channel ch, String body, Duration timeout) {
            CompletableFuture<String> answer =
                new CompletableFuture<>();

            if (body == null || timeout == null
                    || timeout.isZero() || timeout.isNegative()) {
                answer.completeExceptionally(
                    new IllegalArgumentException(
                        "Body/timeout must be valid"));
                return answer;
            }

            // Reject oversized input before creating an EventLoop task.
            // Exact UTF-8 byte count is still verified at encode time.
            if (body.length() > MAX_BODY) {
                answer.completeExceptionally(
                    new IllegalArgumentException(
                        "Request text too long"));
                return answer;
            }

            final long timeoutNanos;
            try {
                timeoutNanos = timeout.toNanos();
            } catch (ArithmeticException tooLarge) {
                answer.completeExceptionally(tooLarge);
                return answer;
            }

            // Quota checked on caller thread BEFORE enqueueing to EventLoop.
            if (!tryAcquireSlot()) {
                answer.completeExceptionally(
                    new RejectedExecutionException(
                        "Too many pending requests"));
                return answer;
            }

            Runnable submit =
                () -> submitOnEventLoop(
                    ch, body, timeoutNanos, answer);

            try {
                if (ch.eventLoop().inEventLoop()) {
                    submit.run();
                } else {
                    ch.eventLoop().execute(submit);
                }
            } catch (RejectedExecutionException stopped) {
                // Request not yet registered; return permit.
                accepted.decrementAndGet();
                answer.completeExceptionally(stopped);
            }
            return answer;
        }

        private boolean tryAcquireSlot() {
            for (;;) {
                int current = accepted.get();
                if (current >= MAX_PENDING) {
                    return false;
                }
                if (accepted.compareAndSet(
                        current, current + 1)) {
                    return true;
                }
            }
        }

        private void failBeforeRegistration(
                CompletableFuture<String> answer,
                Throwable cause) {
            accepted.decrementAndGet();
            answer.completeExceptionally(cause);
        }

        private void submitOnEventLoop(
                Channel ch, String body, long timeoutNanos,
                CompletableFuture<String> answer) {
            // Caller may have cancelled before the task ran.
            if (answer.isDone()) {
                accepted.decrementAndGet();
                return;
            }
            if (closing || !ch.isActive()) {
                failBeforeRegistration(
                    answer, new ClosedChannelException());
                return;
            }
            if (!ch.isWritable()) {
                failBeforeRegistration(answer,
                    new RejectedExecutionException(
                        "Outbound channel is not writable"));
                return;
            }

            byte[] bytes =
                body.getBytes(StandardCharsets.UTF_8);
            if (bytes.length > MAX_BODY) {
                failBeforeRegistration(answer,
                    new IllegalArgumentException(
                        "Request payload too large"));
                return;
            }
            if (nextRequestId > Integer.MAX_VALUE) {
                // Never wrap IDs in the same session: avoids
                // late responses colliding with new requests.
                failBeforeRegistration(answer,
                    new IllegalStateException(
                        "Request IDs exhausted; reconnect"));
                return;
            }

            final int requestId = (int) nextRequestId++;

            // schedule runs on EventLoop; on Channel close,
            // channelInactive cleans up pending entries and cancels timers.
            final ScheduledFuture<?> deadline;
            try {
                deadline = ch.eventLoop().schedule(
                    () -> failOne(requestId,
                        new TimeoutException(
                            "Request " + requestId + " timed out")),
                    timeoutNanos,
                    TimeUnit.NANOSECONDS);
            } catch (RejectedExecutionException stopped) {
                failBeforeRegistration(answer, stopped);
                return;
            }

            pending.put(requestId, new Pending(answer, deadline));

            // Cancellation can originate on any caller thread.
            answer.whenComplete((value, error) -> {
                if (!answer.isCancelled()) {
                    return;
                }
                Runnable remove = () -> cancelOne(requestId);
                try {
                    if (ch.eventLoop().inEventLoop()) {
                        remove.run();
                    } else {
                        ch.eventLoop().execute(remove);
                    }
                } catch (RejectedExecutionException stopped) {
                    // If Channel is closed, channelInactive/failAll
                    // handles remaining cleanup.
                }
            });

            // Caller cancelled right after put: dispatch removal,
            // do not reuse this ID.
            if (answer.isCancelled()) {
                cancelOne(requestId);
                return;
            }

            ByteBuf outbound = null;
            try {
                int total = 4 + META_BYTES + bytes.length;
                outbound = ch.alloc().buffer(total, total);
                outbound.writeInt(META_BYTES + bytes.length);
                outbound.writeInt(requestId);
                outbound.writeByte(REQUEST);
                outbound.writeBytes(bytes);
            } catch (RuntimeException encodeFailure) {
                if (outbound != null) {
                    outbound.release();
                }
                failOne(requestId, encodeFailure);
                return;
            }

            // ByteBuf ownership transfers to outbound pipeline.
            // ChannelFuture reports write completion, NOT whether
            // the server processed the request.
            ChannelFuture write = ch.writeAndFlush(outbound);
            write.addListener(done -> {
                if (!done.isSuccess()) {
                    failAll(new IOException(
                        "TCP request write failed",
                        done.cause()));
                    done.channel().close();
                }
            });
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf frame) {
            if (frame.readableBytes() < META_BYTES) {
                fatalProtocolError(ctx,
                    "Response shorter than header");
                return;
            }

            int responseId = frame.readInt();
            int kind = frame.readUnsignedByte();

            if (responseId <= 0
                    || (kind != RESPONSE_OK
                        && kind != RESPONSE_ERROR)) {
                fatalProtocolError(ctx,
                    "Bad response ID or type");
                return;
            }
            if (frame.readableBytes() > MAX_BODY) {
                fatalProtocolError(ctx,
                    "Response payload too large");
                return;
            }

            Pending p = pending.remove(responseId);
            if (p == null) {
                // Late, duplicated, or unsolicited response.
                unmatchedResponses++;
                if (unmatchedResponses >= MAX_UNMATCHED) {
                    fatalProtocolError(ctx,
                        "Too many unmatched responses");
                }
                return;
            }

            p.deadline.cancel(false);
            accepted.decrementAndGet();

            String body = frame.toString(
                frame.readerIndex(),
                frame.readableBytes(),
                StandardCharsets.UTF_8);

            // Complete result after cleanup. Caller callbacks
            // must not block on this EventLoop.
            if (kind == RESPONSE_OK) {
                p.answer.complete(body);
            } else {
                p.answer.completeExceptionally(
                    new RemoteRequestException(body));
            }
        }

        private void cancelOne(int id) {
            Pending p = pending.remove(id);
            if (p == null) {
                return; // Already completed/timed out/closed.
            }
            p.deadline.cancel(false);
            accepted.decrementAndGet();
            // Future is already in cancelled state.
        }

        private void failOne(int id, Throwable cause) {
            Pending p = pending.remove(id);
            if (p == null) {
                return;
            }
            p.deadline.cancel(false);
            accepted.decrementAndGet();
            p.answer.completeExceptionally(cause);
        }

        private void failAll(Throwable cause) {
            // Prevent reentrant callbacks from sending new requests
            // on a failing/closing Channel.
            closing = true;
            // Clear before completing: user callbacks may try
            // sending new requests immediately on the EventLoop.
            ArrayList<Pending> snapshot =
                new ArrayList<>(pending.values());
            pending.clear();

            for (Pending p : snapshot) {
                p.deadline.cancel(false);
                accepted.decrementAndGet();
                p.answer.completeExceptionally(cause);
            }
        }

        private void fatalProtocolError(
                ChannelHandlerContext ctx, String message) {
            failAll(new IOException(message));
            ctx.close();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            failAll(new ClosedChannelException());
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            failAll(cause);
            ctx.close();
        }

        private static final class Pending {
            final CompletableFuture<String> answer;
            final ScheduledFuture<?> deadline;

            Pending(CompletableFuture<String> answer,
                    ScheduledFuture<?> deadline) {
                this.answer = answer;
                this.deadline = deadline;
            }
        }
    }

    public static final class RemoteRequestException
            extends RuntimeException {
        RemoteRequestException(String message) {
            super(message);
        }
    }

    public static void main(String[] args) throws Exception {
        try (CorrelatedTcpClient client =
                new CorrelatedTcpClient()) {
            client.connect("127.0.0.1", 9104);

            CompletableFuture<String> first =
                client.request(
                    "hello", Duration.ofSeconds(3));
            CompletableFuture<String> second =
                client.request(
                    "world", Duration.ofSeconds(3));
            CompletableFuture<String> third =
                client.request(
                    "FAIL", Duration.ofSeconds(3));

            // Wait on main thread; NEVER call join/get on EventLoop.
            CompletableFuture.allOf(
                first.handle((v, e) -> null),
                second.handle((v, e) -> null),
                third.handle((v, e) -> null)
            ).join();

            System.out.println("first=" + first.join());
            System.out.println("second=" + second.join());
            try {
                third.join();
            } catch (java.util.concurrent.CompletionException error) {
                System.out.println("third failed: "
                    + error.getCause().getClass().getSimpleName());
            }
        }
    }
}
```

### 12.2. Constraints Explained in the Code

1. `accepted` is a **per-client/Channel** permit covering requests queued on the EventLoop and requests already in the map. Callers are rejected before enqueueing another Runnable once 32 is reached.
2. `pending` is a `HashMap` accessed solely by the EventLoop, so no per-operation locks are needed.
3. `nextRequestId` is a `long` while wire IDs are positive `int`s. Upon reaching the limit, the demo requires reconnecting rather than reusing IDs and miscorrelating late replies.
4. `pending.put` happens **before** `writeAndFlush`.
5. Deadlines and cancellations both schedule removal through the EventLoop; the losing branch sees the ID missing from the map and does not decrement the permit twice.
6. `channelInactive` fails all pending entries, cancels all deadlines, and completes results with a transport error.
7. Unknown `responseId`s are dropped and counted as violations; never complete the "first future" just because an ID was wrong.
8. `writeFuture.isSuccess()` reflects only the write path. Request futures complete only upon receiving a response with a matching ID.
9. Inbound `ByteBuf`s are auto-released by `SimpleChannelInboundHandler`; the tracker extracts the String before the callback ends.
10. `CompletableFuture` allows caller cancellation; cancellation only clears local pending state and does not send a CANCEL to the server.
11. `channel.isWritable()` signals backpressure when outbound pressure is high; it **does not automatically bound** all queued data or application memory.
12. If a user callback attached to the future blocks, the EventLoop suffers; callers must use async continuations on an appropriate executor.

**Example scope:** this demo focuses on pending state and does not replace production error-recovery for rare failures (e.g., fatal allocation failures, forced shutdown before `channelInactive` finishes). Do not mark `ResponseTracker` with `@Sharable` since it holds mutable state.

### 12.3. Changes Needed in Production Systems

- Enforce **deadlines from the moment the caller invokes the API**, not just when the send task starts, if EventLoop queueing time counts toward the SLA.
- Bound **total request byte budgets** across the client/service, not just pending counts.
- Add admission limits per tenant/backend endpoint.
- Use a `ConnectionManager` for reconnects, handshakes, and draining; each connection gets a new tracker.
- Define per-operation retry policies and idempotency semantics.
- Ensure heavy user callbacks never run on the EventLoop; complete results via a bounded completion executor.
- For complex shutdown lifecycles, define an owner for queued unexecuted submissions if the EventLoop stops abruptly; relying solely on `channelInactive` can be insufficient on forced shutdown.
- For hard guarantees of resource release when synchronous outbound handlers throw unusually, audit ownership carefully on write throws and add fault-injection tests.
- Emit metrics for pending counts, timeout rates, unmatched responses, write failures, and deadline ages.

## 13. Minimal Netty Server Returning Matching Request IDs

To test the client, the server must echo each request's correlation ID. The server below uses the same wire format and `LengthFieldBasedFrameDecoder`. It accepts `kind=1`; if the body is `PING`, it replies `PONG`; if `FAIL`, it returns an ERROR response; otherwise it echoes the body. Response bodies never exceed request bodies in these cases.

### 13.1. `CorrelatedTcpServer.java` Source

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

import java.nio.charset.StandardCharsets;

public final class CorrelatedTcpServer {
    private static final int MAX_BODY = 4096;
    private static final int META_BYTES = 5;
    private static final int MAX_FRAME = 4 + META_BYTES + MAX_BODY;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("framing",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_FRAME, 0, 4, 0, 4, true))
                            .addLast("commands",
                                new ServerHandler());
                    }
                })
                .bind("127.0.0.1", 9104)
                .sync() // Main thread; never wait on EventLoop.
                .channel();

            System.out.println("Listening on 127.0.0.1:9104");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class ServerHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf frame) {
            if (frame.readableBytes() < META_BYTES) {
                ctx.close();
                return;
            }

            int requestId = frame.readInt();
            int kind = frame.readUnsignedByte();

            if (requestId <= 0 || kind != 1
                    || frame.readableBytes() > MAX_BODY) {
                ctx.close();
                return;
            }

            String command = frame.toString(
                frame.readerIndex(), frame.readableBytes(),
                StandardCharsets.UTF_8);

            final int responseKind;
            final String responseBody;

            if ("PING".equals(command)) {
                responseKind = 2;
                responseBody = "PONG";
            } else if ("FAIL".equals(command)) {
                responseKind = 3;
                responseBody = "BAD_INPUT";
            } else {
                responseKind = 2;
                responseBody = command;
            }

            byte[] response =
                responseBody.getBytes(StandardCharsets.UTF_8);
            ByteBuf out = ctx.alloc().buffer(
                4 + META_BYTES + response.length);
            out.writeInt(META_BYTES + response.length);
            out.writeInt(requestId);
            out.writeByte(responseKind);
            out.writeBytes(response);

            // Netty outbound pipeline owns out from here.
            ctx.writeAndFlush(out)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println(
                "Server protocol error: "
                    + cause.getClass().getSimpleName());
            ctx.close();
        }
    }
}
```

The demo server processes quickly and generally replies in inbound order. That is **no excuse for the client to drop correlation IDs**: production servers may offload requests and finish out of order. `EmbeddedChannel` in Section 14 intentionally sends responses out of order to test the invariant.

### 13.2. Running the Demo

With compiled classes and the matching Netty dependency on the classpath:

1. Start `CorrelatedTcpServer` on loopback `127.0.0.1:9104`.
2. Run `CorrelatedTcpClient`.
3. The client sends `hello`, `world`, and `FAIL` nearly back-to-back.
4. The server echoes `hello` and `world` by request ID; `FAIL` returns an ERROR response.
5. The client prints the results of the first two requests and a `RemoteRequestException` error for the third.

Expected output:

```text
first=hello
second=world
third failed: RemoteRequestException
```

`CompletableFuture.allOf(...)` on main is combined with `handle` to wait for both success and remote error cases. Never call `join()` inside `channelRead0` or EventLoop callbacks; blocking waits belong only on the demo main thread.

## 14. Testing with EmbeddedChannel

`EmbeddedChannel` feeds responses directly into the decoder/tracker without opening real sockets, making it easy to verify ID logic, cleanup, and cancellation. It does not fully simulate TCP retransmissions, kernel buffering, TLS handshakes, or real reconnects.

### 14.1. Out-of-Order Response Test

The test below uses `CorrelatedTcpClient.ResponseTracker` (place the test class in the same package to access the non-`public` nested class). For each request, the test reads the encoded outbound `ByteBuf`, extracts the request ID right after the 4-byte length, and releases the buffer. It then injects the **second response first**.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public final class PendingRequestEmbeddedTest {
    private static final int MAX_FRAME = 4 + 5 + 4096;

    private static int takeRequestId(EmbeddedChannel ch) {
        ByteBuf sent = ch.readOutbound();
        if (sent == null) {
            throw new AssertionError("Missing outbound request");
        }
        try {
            return sent.getInt(sent.readerIndex() + 4);
        } finally {
            sent.release(); // Test receives ownership from readOutbound.
        }
    }

    private static ByteBuf response(
            int id, int kind, String body) {
        byte[] data = body.getBytes(StandardCharsets.UTF_8);
        ByteBuf out = Unpooled.buffer(4 + 5 + data.length);
        out.writeInt(5 + data.length);
        out.writeInt(id);
        out.writeByte(kind);
        out.writeBytes(data);
        return out;
    }

    private static void check(
            boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        CorrelatedTcpClient.ResponseTracker tracker =
            new CorrelatedTcpClient.ResponseTracker();

        EmbeddedChannel ch = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                MAX_FRAME, 0, 4, 0, 4, true),
            tracker);

        try {
            CompletableFuture<String> first =
                tracker.request(
                    ch, "alpha", Duration.ofSeconds(3));
            CompletableFuture<String> second =
                tracker.request(
                    ch, "beta", Duration.ofSeconds(3));

            ch.runPendingTasks();
            int firstId = takeRequestId(ch);
            int secondId = takeRequestId(ch);

            check(firstId != secondId,
                "Request IDs must differ");
            check(!first.isDone() && !second.isDone(),
                "Write completion is not response completion");

            // Second response arrives first.
            ch.writeInbound(
                response(secondId, 2, "BETA"));
            check("BETA".equals(second.join()),
                "Wrong second result");
            check(!first.isDone(),
                "First request must still be pending");

            ch.writeInbound(
                response(firstId, 2, "ALPHA"));
            check("ALPHA".equals(first.join()),
                "Wrong first result");

            // Cancellation: local future completes; late response
            // must never complete another request.
            CompletableFuture<String> cancelled =
                tracker.request(
                    ch, "cancel", Duration.ofSeconds(3));
            int cancelledId = takeRequestId(ch);
            cancelled.cancel(false);
            ch.runPendingTasks();

            ch.writeInbound(
                response(cancelledId, 2, "TOO_LATE"));
            check(cancelled.isCancelled(),
                "Cancelled future was unexpectedly completed");

            // Closing the Channel must fail all remaining pending entries.
            CompletableFuture<String> waiting =
                tracker.request(
                    ch, "waiting", Duration.ofSeconds(3));
            takeRequestId(ch);
            ch.close();
            ch.runPendingTasks();

            check(waiting.isCompletedExceptionally(),
                "Closing Channel must fail pending requests");
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

**What is proven:**

- Two requests on the same Channel receive distinct IDs.
- Write completion leaves request futures pending.
- Out-of-order responses complete their exact matching futures by ID.
- Cancellation prevents late responses from being assigned to other requests.
- Channel close fails remaining waiting requests.
- The test releases every outbound `ByteBuf` read via `readOutbound`.

### 14.2. Testing Remote Error Responses

Inject a `kind=3` response for a waiting ID. Verify the future completes exceptionally with `RemoteRequestException`, the pending slot is freed, and the Channel does not close itself over a single business error.

### 14.3. Testing Timeouts with a Controlled Clock

Set a short deadline and use the scheduled-task clock mechanism supported by your `EmbeddedChannel` version; call `runScheduledPendingTasks()` after virtual or controlled time advances. Verify:

- The future fails with `TimeoutException`.
- The deadline is cleared and the pending entry is removed.
- A response arriving after timeout is ignored and never completes the future a second time.
- Multiple timeouts never drive the permit counter negative.
- The EventLoop never blocks waiting for timeouts.

Avoid using arbitrary `Thread.sleep` calls that create flaky timing tests. Integrate a test harness/scheduler appropriate to your actual Netty version.

### 14.4. Testing Permits Right at the API Boundary

An important test: invoke `request` repeatedly from a caller thread before the EventLoop drains pending tasks. The 33rd request must be rejected immediately when `MAX_PENDING = 32`, rather than enqueueing more tasks onto the EventLoop. Cancelling an unregistered request must still release a permit once the EventLoop runs cleanup so subsequent requests succeed.

### 14.5. Fault-Path Test Matrix

| Scenario | Behavior to Assert |
| --- | --- |
| 1 successful request | Matching ID, future completes once |
| 2 out-of-order responses | Futures never mismatched |
| Application error response | Only the matching request fails |
| Duplicate ID after completion | Ignored/counted, no double-release |
| ID absent from map | Never completes another pending request |
| Truncated response header | Fatal protocol error, fail all |
| Invalid response type | Fail all, close |
| Response exceeds max frame | Decoder exception, fail all |
| Write Future fails | Pending does not linger forever, Channel may close |
| Timeout | Remove, cancel timer, return slot |
| Cancel before send task runs | No write, return admission permit |
| Cancel after write | Remove pending, late reply never mismatches |
| Channel inactive | All pending fail, timers cancelled |
| Response arrives after close | No state recreated or written |
| Caller fires 33 concurrent requests | Admission rejects, no unbounded queueing |
| Payload > 4096 B | Reject without allocating oversized frame |
| Request ID near overflow | Never wraps ID within session |
| Reconnect | Fresh tracker, old map never reused |
| TLS handshake failure | Fail pending, never send plaintext app response |
| Blocking user callback | Dispatch callbacks to separate executor, EventLoop stays responsive |

## 15. Queues, Backpressure, and Client-Wide Limits

The pending map is one memory consumer, not the only one. A TCP client can also hold:

- Unflushed outbound `ByteBuf`s.
- Cumulative data inside `LengthFieldBasedFrameDecoder`.
- TLS handshake/record buffers.
- Future callbacks, timers, or listeners.
- EventLoop task queues fed by external threads calling `execute`.
- Business executor queues and result objects.

### 15.1. Per-Channel Limits Are Not Global Limits

If an application holds 200 client connections allowing 32 pending entries each, up to 6,400 pending records can coexist. At up to 4 KiB per request payload, retained payload volume along processing paths can be substantial; never treat `32` as an application-wide limit.

Maintain two tiers:

```text
Per connection:
  maxPending
  maxFrame
  maxOutboundPendingBytes
  requestTimeout
  reconnectBackoff

Client service:
  maxConnections
  maxTotalPending
  maxInFlightRequestBytes
  maxCompletionQueue
  rateLimitPerEndpoint/Tenant
  memoryHeadroom
```

When global quota is exhausted, the API should fail fast with a clear exception or use a bounded queue with deadlines instead of issuing unbounded writes.

### 15.2. Slow Responses Can Trigger Cascading Effects

When the server slows down:

1. Pending count climbs.
2. Timer and callback object counts grow.
3. Outbound buffers may swell as the client keeps sending.
4. Many requests time out simultaneously.
5. Unthrottled retries amplify load.
6. Continuous reconnects overload the system further.

Proper pending management must pair with **circuit breakers, retry budgets, backoff with jitter, and idempotency**. Never treat timeouts as a signal to always retry immediately.

### 15.3. Stopping Reads Does Not Replace Map Cleanup

`channel.config().setAutoRead(false)` slows inbound reads, but does not delete pending futures, cancel timers, or return quotas. For a TCP client, leaving reads disabled too long blocks responses from arriving, causing those very pending entries to expire. Only apply read backpressure when you understand data flow and have a clear resume condition.

## 16. Reconnect, Retry, and Uncertain State

### 16.1. Why Not "Migrate" Pending Entries to a New Channel?

Connection A drops. The client opens Connection B. Request #5 on A was written but has no response yet. Moving A's future onto B to keep waiting fails because the server on B knows nothing about that request unless the protocol supports session resumption. Another #5 on B might belong to a brand-new request.

Generally safe rules:

1. When A becomes inactive, fail all of A's pending entries.
2. Create a fresh `ResponseTracker` for B with a new map and ID space.
3. Let the caller/application decide which requests to retry.
4. Retrying requests with side effects requires idempotency keys or reliable transaction status checks.
5. Never reuse outbound ByteBufs whose ownership was already handed to the old Channel.

### 16.2. The "Unknown Whether Executed" Failure

If an order-creation request is sent and the connection drops before a response arrives, the client cannot tell whether the server committed. You cannot distinguish the two via `ChannelFuture` alone:

```text
Client write success
  → server may commit
  → response lost / connection reset
  → client sees timeout
```

The application needs an operation key and a result-lookup API. Enable automatic retries only when the operation is defined as idempotent or the server enforces deduplication.

### 16.3. Limiting Reconnect Storms

After a disconnect, never have thousands of clients reconnect immediately in lockstep. Apply exponential backoff with jitter, total attempt caps, and circuit breakers. Reconnect attempts need their own deadlines; pending requests from the old session never resurrect automatically.

## 17. TLS, Protocol Errors, and Request ID Security

`SslHandler` should sit before the framing decoder on the inbound path:

```text
Inbound:  TCP → SslHandler → LengthFieldBasedFrameDecoder → ResponseTracker
Outbound: ResponseTracker → SslHandler → TCP
```

If the TLS handshake fails, no valid application response can exist; all associated pending entries must fail. If a TLS record is corrupted, the connection cannot safely continue just because the pending map still holds entries. Close and clean up.

### 17.1. Request IDs Are Not Authentication Tokens

Attackers or rogue servers can guess IDs; thus request IDs are **not security tokens**. Authenticate peers and protect the channel with TLS when needed, and validate response formats and authorization per protocol.

If a server sends an unknown ID or invalid kind, the client must never use that response to complete the "most recent" request. Even when a response ID is valid, if its contents fail type/version/schema validation for the operation, reject it before completing the future.

### 17.2. Do Not Log Sensitive Data

Useful logs: validated request ID, operation name, connection/session ID, outcome (success/timeout/write failure), elapsed time, and response code. Avoid logging raw payloads, tokens, credentials, personal data, or TLS secrets. Keep metric label cardinality low; never use individual request IDs as metric labels.

## 18. Observability and SLOs for Pending Requests

Practical metrics:

| Metric | Purpose |
| --- | --- |
| `pending_requests` gauge | Current pending count |
| `pending_submissions` gauge | API-accepted requests not yet in the map |
| `request_duration_seconds` histogram | End-to-end latency from caller to response |
| `request_timeout_total` | Rate of deadline expirations |
| `request_cancel_total` | Count of caller cancellations |
| `unmatched_responses_total` | Late, duplicate, or unsolicited responses |
| `request_write_failures_total` | Outbound errors |
| `connection_close_with_pending_total` | Closes occurring with active work |
| `request_admission_rejected_total` | Quota/capacity pressure |
| `outbound_unwritable_duration` | Slow peer/server backpressure |
| `eventloop_queue_delay` | Congested task queues or EventLoop blocking |
| `reconnect_attempt_total` | Reconnect rate |

Distinguish three latency segments:

- **Caller-to-submit**: waiting for admission/dispatch onto the EventLoop.
- **Submit-to-write completion**: outbound write path.
- **Write-to-response**: server processing + network + decoding.

Measuring only from `channelRead0` back to the client callback hides time requests spent queued before transmission. SLOs should start when the caller actually requests the operation.

### 18.1. Testable Invariants

```text
0 <= accepted <= MAX_PENDING

pendingById.size() <= accepted

No duplicate IDs exist in pendingById.

After Channel inactive and all queued submissions have drained:
  pendingById.isEmpty()
  accepted == 0

Each request:
  has exactly one terminal outcome
  has its deadline cancelled or executed
  releases its permit exactly once
```

If `accepted` turns negative, a permit was likely released on both cancellation and response/timeout. If `accepted` stays elevated after Channel close, queued submissions may not have run or cleanup is missing. Test forced shutdowns as well, not just normal close paths.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using ChannelFuture as response future | Write success confused with business success | Dedicated request future |
| Keeping only a single `lastRequest` variable | Mismatched replies under concurrency | Correlation ID + pending map |
| Writing before inserting into map | Fast responses get lost | Register pending before write |
| Accessing HashMap from multiple threads | Races/corruption | EventLoop ownership or proper synchronization |
| Reusing request ID right after timeout | Late response completes new request | Monotonic IDs per session, no reuse |
| No timeout | Pending map grows forever | Scheduled deadlines + cleanup |
| Not cancelling timer on response | Unnecessary timers/objects retained | Cancel timer on completion |
| Cancelling future without removing from map | Permit/timer leak | Dispatch cancel cleanup to EventLoop |
| Releasing quota in two branches | Negative counters and broken admission | Idempotent remove/owner |
| Not failing pending on Channel inactive | Callers hang forever | FailAll + cancel deadlines |
| Retrying every timeout immediately | Duplicate side effects / retry storm | Idempotency + backoff |
| Storing inbound ByteBuf in future | Use-after-release or memory retention | Copy/convert or explicit ownership |
| Blocking user callback on EventLoop | Delays I/O and timeouts | Completion executor for heavy callbacks |
| Bounding pending map only inside EventLoop | Pre-EventLoop submission queue stays unbounded | Enforce permits at API boundary |
| Treating `isWritable` as memory quota | Pending state/inbound still grows | Per-Channel/global caps |
| Carrying pending across reconnect Channels | Session/correlation confusion | Fail old session, create new tracker |
| Ignoring all unsolicited responses | Peer can flood endlessly | Metrics + violation threshold |
| Logging raw requests/responses | Sensitive data exposure | Controlled metadata |
| Testing only in-order responses | Correlation bugs stay hidden | Deliberately reorder responses |
| Skipping cancel/close tests | Timer/permit leaks | Fault-path tests |

## 20. Hands-on Exercises

**Exercise 1 — Two Types of Futures.** Write a client that sends a request and prints timestamps when the write Future completes and when the request Future completes. Explain why those two timestamps need not match.

**Exercise 2 — Correlation.** Use a `requestId` map for three requests and intentionally return responses in order 3, 1, 2. Verify each future receives its exact matching payload.

**Exercise 3 — Register-Before-Write.** Intentionally move `pending.put` after `writeAndFlush` in an `EmbeddedChannel` test with a handler that replies immediately. Observe and explain the race, then fix it.

**Exercise 4 — Timeout.** Set a short deadline and send no response. Assert `TimeoutException`, map entry removal, timer non-retention, and permit release.

**Exercise 5 — Late Response.** After timeout, send a response with the same ID. Confirm the timed-out future stays failed and other pending entries are unaffected.

**Exercise 6 — Cancellation.** Cancel a future before the EventLoop runs the submit task; test that no outbound frame is emitted and the permit is returned. Repeat with cancellation after the frame was sent.

**Exercise 7 — Write Failure.** Create an outbound handler that deliberately fails the write promise. Verify the pending entry does not hang and the Channel/futures clean up per policy.

**Exercise 8 — Mid-Flight Disconnect.** Create 10 pending entries and close the Channel. Assert all complete exceptionally and no active timeout tasks remain.

**Exercise 9 — Bounded Pending.** Fire 33 requests when the cap is 32. Assert the 33rd request is rejected **before enqueueing**. After one response arrives, assert a new request can be sent.

**Exercise 10 — ByteBuf Ownership.** Replace String responses with `ByteBuf`. Define who must release on caller success, cancel, timeout, and consumer exception; verify with the leak detector.

**Exercise 11 — Error Response.** Use `kind=3` to fail one future with `RemoteRequestException` without failing other requests.

**Exercise 12 — Duplicate ID.** Inject two responses with the same ID; the first completes the future, the second increments the unmatched counter without completing again or decrementing permits twice.

**Exercise 13 — ID Exhaustion.** Initialize the counter near `Integer.MAX_VALUE` in a test, send the final request, and verify the session refuses to wrap back to previously used IDs.

**Exercise 14 — Reconnect.** Close Channel A and create Channel B with a fresh tracker. Verify A's pending requests fail and B's responses never get attached to A's futures.

**Exercise 15 — Idempotency.** Design an order-creation request with a per-session correlation ID and a retry-stable idempotency key; describe the case where the server commits but the response is lost.

**Exercise 16 — Backpressure.** When the Channel becomes unwritable, try sending more; the app should reject/pause per policy without unbounded queueing.

**Exercise 17 — TLS.** Place `SslHandler` before the framing decoder; simulate handshake failure and confirm pending requests do not wait forever.

**Exercise 18 — Metrics.** Measure `pending_requests`, timeout rate, unmatched response count, and caller-to-response latency. Explain which signals pinpoint slow servers, blocked event loops, or protocol bugs.

### Self-Check Questions

1. Why cannot a write `ChannelFuture` replace a request future?
2. Why is a request ID required when multiple requests wait on one Channel?
3. On which executor/thread should the pending map be updated?
4. Why must pending entries be registered **before** writing?
5. Why remove pending entries before completing their futures?
6. Does a timeout prove the server did not process the request?
7. Does cancelling a `CompletableFuture` send a cancellation to the server?
8. Why must late responses never be matched to a new request?
9. How do you prevent request ID reuse within the same session?
10. When a Channel goes inactive, what must happen to all pending entries?
11. Does a write failure affect one request or the whole Channel?
12. Why can `CompletableFuture.thenApply` block the EventLoop?
13. Why is capping map size alone insufficient to bound pre-EventLoop task queues?
14. Which resource does `isWritable()` protect, and which does it not?
15. Why shouldn't pending entries carry over from an old connection to a new one?
16. How do correlation IDs and idempotency keys differ in role?
17. Why must an invalid response `kind` be treated as a protocol error?
18. When inbound ByteBufs auto-release, may a caller access the buffer after the callback?
19. How can `EmbeddedChannel` test out-of-order responses?
20. Which metrics reveal pending request leaks or timeout storms?

**Conclusion:** Tracking pending requests awaiting responses is core to asynchronous TCP clients using pipelining or concurrent in-flight requests. A client needs a **request ID** map, a dedicated application result future, clear deadlines and cancellation, cleanup on write failure/Channel close, and quotas preventing unbounded growth. In Netty, confine per-Channel state to its EventLoop, register before write, remove before complete, and test out-of-order replies, late replies, cancellations, and reconnects. For operations with side effects, a timeout only means the client did not receive a result in time; retries must rely on idempotency rather than trusting write future completion.

## References

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html)
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html)
- [Netty 4.1 API — EventLoop](https://netty.io/4.1/api/io/netty/channel/EventLoop.html)
- [Netty 4.1 API — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html)
- [Netty 4.1 API — LengthFieldBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
- [Java SE 21 — CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Java SE 21 — ScheduledFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ScheduledFuture.html)
- [Java SE 21 — AtomicInteger](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html)

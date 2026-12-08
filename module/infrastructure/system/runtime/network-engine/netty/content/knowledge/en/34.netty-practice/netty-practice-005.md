# Building Request–Response with Correlation IDs and Timeouts

On a single Netty connection, a client can send multiple requests without waiting for the response to the previous one. This approach leverages asynchronous I/O and allows multiple operations to progress concurrently on one `Channel`. In return, responses may arrive out of send order. The client needs a correlation ID to identify which response belongs to which request, along with a timeout mechanism to release operations that receive no reply.

This practice builds a small request–response protocol over TCP. Each message carries a `requestId`; the client stores in-flight requests in a `pending` table; responses, write failures, timeouts, or channel closure complete the corresponding `CompletableFuture`. The examples use Netty 4.1 APIs and Java 17; minor syntax adjustments can be made if the project uses another Java version.

## 1. Objectives and Problem to Solve

Suppose a client sends three commands over the same connection:

```text
Client                         Server
  |--- request #101: A ---------->|
  |--- request #102: B ---------->|
  |--- request #103: C ---------->|
  |<-- response #102: result B ---|
  |<-- response #103: result C ---|
  |<-- response #101: result A ---|
```

Response order depends on processing time, work queues, and server load. If the client merely pairs responses by arrival order, result B could mistakenly be returned for call A. Waiting for each response before sending the next request avoids pairing errors but reduces concurrency.

Each request therefore needs a unique identifier within the scope of the connection. The server must copy that identifier into the corresponding response. The client looks up the identifier in its table of pending operations to complete the right future.

After this lesson, you can:

- Design request, response, and error messages carrying a `requestId`.
- Separate TCP framing from application messages using a length prefix and codecs.
- Manage a per-channel table of pending requests.
- Schedule timeouts on the `EventLoop`, handle late responses, and handle connection closure errors.
- Test out-of-order responses and timeouts using `EmbeddedChannel`.

## 2. Minimal Protocol Design

TCP is a byte stream and does not preserve boundaries between `write` calls. One read may receive a partial message, multiple messages, or data merged from several writes. Therefore, before decoding application messages, we must establish frame boundaries.

In the example, each frame has the structure:

| Field | Size | Meaning |
|---|---:|---|
| `length` | 4 bytes | Length of the following payload, in bytes |
| `type` | 1 byte | `1` = request, `2` = response, `3` = error |
| `requestId` | 8 bytes | 64-bit integer correlation ID |
| `body` | Remainder | UTF-8 content of the message |

Minimum payload length is 9 bytes. This example uses an incrementing positive `long` for `requestId`; the identifier only needs to be unique within a single client connection. If requests must be correlated across multiple connections, multiple processes, or traced across services, use a broader identifier such as UUID or combine a connection ID with a sequence number.

All three message types share the same structure. The server receives `REQUEST` and returns `RESPONSE` or `ERROR` with the exact `requestId` received. A correlation ID is not an authentication token, not an idempotency key, and does not replace access control checks.

### Exchange Model

```mermaid
sequenceDiagram
    participant App as Client Application
    participant Client as ClientRequestHandler
    participant Server as Server Handler
    App->>Client: request(body, timeout)
    Client->>Client: allocate requestId, register pending
    Client->>Server: REQUEST(requestId, body)
    Server->>Server: process request
    Server-->>Client: RESPONSE or ERROR with same requestId
    Client->>Client: look up pending, cancel timer
    Client-->>App: complete CompletableFuture
```

## 3. Defining Messages and Codecs

The message object holds decoded data in Java form. It does not retain a `ByteBuf`, so handlers can read its fields without managing buffer reference counts.

The Java snippets in this lesson use the following base imports; tests use JUnit 5:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.*;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.*;
import io.netty.util.concurrent.ScheduledFuture;

import java.nio.channels.ClosedChannelException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.*;
import java.util.concurrent.*;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
```

```java
enum MessageType {
    REQUEST(1), RESPONSE(2), ERROR(3);

    private final int code;

    MessageType(int code) {
        this.code = code;
    }

    int code() {
        return code;
    }

    static MessageType fromCode(int code) {
        for (MessageType type : values()) {
            if (type.code == code) {
                return type;
            }
        }
        throw new CorruptedFrameException("Unknown message type: " + code);
    }
}

final class WireMessage {
    private final MessageType type;
    private final long requestId;
    private final String body;

    private WireMessage(MessageType type, long requestId, String body) {
        this.type = Objects.requireNonNull(type, "type");
        if (requestId <= 0) {
            throw new IllegalArgumentException("requestId must be positive");
        }
        this.requestId = requestId;
        this.body = Objects.requireNonNull(body, "body");
    }

    static WireMessage request(long id, String body) {
        return new WireMessage(MessageType.REQUEST, id, body);
    }

    static WireMessage response(long id, String body) {
        return new WireMessage(MessageType.RESPONSE, id, body);
    }

    static WireMessage error(long id, String body) {
        return new WireMessage(MessageType.ERROR, id, body);
    }

    static WireMessage decoded(MessageType type, long id, String body) {
        return new WireMessage(type, id, body);
    }

    MessageType type() { return type; }
    long requestId() { return requestId; }
    String body() { return body; }
}
```

The decoder receives a complete frame from `LengthFieldBasedFrameDecoder`. If the frame lacks enough bytes for `type` and `requestId`, it is treated as malformed data. The encoder writes the payload; `LengthFieldPrepender` prepends the frame length.

```java
final class WireMessageDecoder extends ByteToMessageDecoder {
    @Override
    protected void decode(ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {
        if (in.readableBytes() < 9) {
            throw new CorruptedFrameException("Frame is shorter than its header");
        }

        int typeCode = in.readUnsignedByte();
        long requestId = in.readLong();
        String body = in.readCharSequence(
                in.readableBytes(), StandardCharsets.UTF_8).toString();

        out.add(WireMessage.decoded(
                MessageType.fromCode(typeCode), requestId, body));
    }
}

final class WireMessageEncoder extends MessageToByteEncoder<WireMessage> {
    @Override
    protected void encode(ChannelHandlerContext ctx, WireMessage message, ByteBuf out) {
        out.writeByte(message.type().code());
        out.writeLong(message.requestId());
        out.writeCharSequence(message.body(), StandardCharsets.UTF_8);
    }
}
```

Pipeline configuration for client or server:

```java
static final int MAX_FRAME_LENGTH = 1_048_576; // 1 MiB, including length field

static void addWireCodec(ChannelPipeline pipeline) {
    pipeline.addLast("frameDecoder",
            new LengthFieldBasedFrameDecoder(MAX_FRAME_LENGTH, 0, 4, 0, 4));
    pipeline.addLast("frameEncoder", new LengthFieldPrepender(4));
    pipeline.addLast("messageDecoder", new WireMessageDecoder());
    pipeline.addLast("messageEncoder", new WireMessageEncoder());
}
```

Inbound events travel from the head of the pipeline to the tail: the frame decoder splits frames, the message decoder builds `WireMessage`, and the application handler processes it. Outbound writes travel in reverse: the message encoder serializes the payload first, and the frame encoder adds the length prefix afterward. Frame limits must match the actual protocol and resources; do not increase the limit arbitrarily because a peer could send very large frames.

## 4. Client Management of Pending Requests

Each `ClientRequestHandler` is created specifically for one channel. The `pending` map is a `HashMap` because all reads, writes, and removals on the map execute on that channel's `EventLoop`. The `request` method can be called from an application thread; it offloads registration and sending onto the EventLoop to prevent concurrent map access.

A pending entry holds the future and the timer. When receiving a response, the handler removes the entry from the map before completing the future. On timeout, the handler also removes the entry before failing it. Thus, a competing response and timeout produce a single outcome: whichever event runs first on the EventLoop wins.

```java
final class ClientRequestHandler extends SimpleChannelInboundHandler<WireMessage> {
    private final Map<Long, PendingRequest> pending = new HashMap<>();
    private volatile ChannelHandlerContext ctx;
    private long nextRequestId = 1L;

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        this.ctx = ctx;
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        failAll(new ClosedChannelException());
        this.ctx = null;
    }

    public CompletableFuture<String> request(String body, Duration timeout) {
        Objects.requireNonNull(body, "body");
        Objects.requireNonNull(timeout, "timeout");

        CompletableFuture<String> result = new CompletableFuture<>();
        if (timeout.isZero() || timeout.isNegative()) {
            result.completeExceptionally(
                    new IllegalArgumentException("timeout must be positive"));
            return result;
        }

        final long timeoutNanos;
        try {
            timeoutNanos = timeout.toNanos();
        } catch (ArithmeticException tooLarge) {
            result.completeExceptionally(tooLarge);
            return result;
        }

        ChannelHandlerContext current = ctx;
        if (current == null) {
            result.completeExceptionally(
                    new IllegalStateException("handler is not installed"));
            return result;
        }

        try {
            current.executor().execute(() -> {
                if (result.isCancelled()) {
                    return;
                }
                if (ctx != current || !current.channel().isActive()) {
                    result.completeExceptionally(new ClosedChannelException());
                    return;
                }
                if (nextRequestId == Long.MAX_VALUE) {
                    result.completeExceptionally(
                            new IllegalStateException("requestId space exhausted"));
                    return;
                }

                long id = nextRequestId++;
                PendingRequest entry = new PendingRequest(result);
                pending.put(id, entry);

                entry.timeoutTask = current.executor().schedule(() -> {
                    PendingRequest expired = pending.remove(id);
                    if (expired != null) {
                        expired.fail(new TimeoutException(
                                "Request " + id + " timed out"));
                    }
                }, timeoutNanos, TimeUnit.NANOSECONDS);

                current.writeAndFlush(WireMessage.request(id, body))
                        .addListener((ChannelFutureListener) write -> {
                            if (!write.isSuccess()) {
                                PendingRequest failed = pending.remove(id);
                                if (failed != null) {
                                    failed.fail(write.cause());
                                }
                            }
                        });
            });
        } catch (RejectedExecutionException rejected) {
            result.completeExceptionally(rejected);
        }

        return result;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, WireMessage message) {
        if (message.type() == MessageType.REQUEST) {
            throw new CorruptedFrameException("Client received a REQUEST message");
        }

        PendingRequest entry = pending.remove(message.requestId());
        if (entry == null) {
            // Late response, duplicate response, or non-existent requestId.
            // Production should record bounded metrics/logs to monitor this case.
            return;
        }

        if (message.type() == MessageType.RESPONSE) {
            entry.complete(message.body());
        } else {
            entry.fail(new RemoteCallException(message.body()));
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        failAll(new ClosedChannelException());
        super.channelInactive(ctx);
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        failAll(cause);
        ctx.close();
    }

    private void failAll(Throwable cause) {
        for (PendingRequest entry : pending.values()) {
            entry.fail(cause);
        }
        pending.clear();
    }

    private static final class PendingRequest {
        private final CompletableFuture<String> future;
        private ScheduledFuture<?> timeoutTask;

        private PendingRequest(CompletableFuture<String> future) {
            this.future = future;
        }

        private void complete(String value) {
            cancelTimeout();
            future.complete(value);
        }

        private void fail(Throwable cause) {
            cancelTimeout();
            future.completeExceptionally(cause);
        }

        private void cancelTimeout() {
            if (timeoutTask != null) {
                timeoutTask.cancel(false);
            }
        }
    }
}

final class RemoteCallException extends RuntimeException {
    RemoteCallException(String message) {
        super(message);
    }
}
```

Key points in the `request` flow:

1. Create the future and validate the timeout before scheduling work onto the EventLoop.
2. On the EventLoop, verify the channel is still active and allocate `requestId`.
3. Insert the entry into `pending` before calling `writeAndFlush`. If the server replies very fast, the entry already exists to receive the response.
4. Schedule the timer on the channel's own executor. Upon expiration, the timer removes the entry and completes the future with `TimeoutException`.
5. If the write fails, the listener removes the entry, cancels the timer, and completes the future with the write failure cause.

Do not use `ConcurrentHashMap` to mask wrong-thread access. In this design, `channelRead0`, the timer, the write listener, and request registration all run on the same EventLoop. If another part of the code accesses `pending` directly from an application thread, that assumption no longer holds and the design must change.

`requestId` increments within the scope of the handler. When the channel closes, all remaining pending futures receive `ClosedChannelException`; when establishing a new connection, create a new handler and a new pending table. Do not leave requests from an old connection hanging indefinitely after reconnecting.

## 5. The Server Must Preserve the Correlation ID

The server reads `requestId` from the request and uses that exact value when constructing the response. Synchronous echo example:

```java
final class EchoRequestHandler extends SimpleChannelInboundHandler<WireMessage> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, WireMessage request) {
        if (request.type() != MessageType.REQUEST) {
            throw new CorruptedFrameException("Server expected REQUEST");
        }

        String reply = "received: " + request.body();
        ctx.writeAndFlush(WireMessage.response(request.requestId(), reply));
    }
}
```

In a real server, business processing may be asynchronous. When so, copy required fields before leaving `channelRead0`, because `SimpleChannelInboundHandler` automatically releases the message after the callback finishes. Do not keep a `ByteBuf` or message reference for use in an asynchronous callback without actively managing its reference count.

```java
interface BusinessService {
    CompletionStage<String> handle(String requestBody);
}

final class AsyncRequestHandler extends SimpleChannelInboundHandler<WireMessage> {
    private final BusinessService service;

    AsyncRequestHandler(BusinessService service) {
        this.service = service;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, WireMessage request) {
        if (request.type() != MessageType.REQUEST) {
            throw new CorruptedFrameException("Server expected REQUEST");
        }

        long requestId = request.requestId();
        String body = request.body();

        service.handle(body).whenComplete((reply, error) -> {
            Runnable writeResponse = () -> {
                if (!ctx.channel().isActive()) {
                    return;
                }

                WireMessage response = error == null
                        ? WireMessage.response(requestId, reply == null ? "" : reply)
                        : WireMessage.error(requestId, "REQUEST_FAILED");
                ctx.writeAndFlush(response);
            };

            try {
                // CompletionStage may complete on an arbitrary thread.
                // Dispatch the write operation back to the channel's EventLoop.
                ctx.executor().execute(writeResponse);
            } catch (RejectedExecutionException shuttingDown) {
                // EventLoop has stopped; channel no longer has a safe place to write the response.
            }
        });
    }
}
```

In production systems, map internal errors to stable public error codes; avoid sending stack traces, SQL statements, internal paths, or sensitive information back to clients. If business logic can block or consume substantial CPU, offload it to a suitable executor. Do not call `Future.get()`, `CompletableFuture.join()`, synchronous queries, or blocking I/O on the EventLoop.

## 6. Calling the Client and Understanding Timeouts

Once connected and `ClientRequestHandler` is installed in the pipeline, the application can send multiple requests without waiting for each future:

```java
ClientRequestHandler requests =
        channel.pipeline().get(ClientRequestHandler.class);

CompletableFuture<String> userFuture =
        requests.request("load-user:42", Duration.ofSeconds(2));
CompletableFuture<String> orderFuture =
        requests.request("load-orders:42", Duration.ofSeconds(5));

userFuture.whenCompleteAsync((value, error) -> {
    if (error != null) {
        // Handle error on application executor.
        return;
    }
    System.out.println("user = " + value);
}, applicationExecutor);
```

The timeout in this example starts when the request is registered on the EventLoop, right before sending. Thus, it covers write queuing time, network transmission, server-side processing, and receiving the response. This is a client-side deadline; the timeout does not automatically stop work the server is executing. If the server needs to cancel work when the client gives up, the protocol must include a `CANCEL` message and the server must support safe cancellation.

When a timeout occurs, the entry is removed from `pending`. If the response arrives afterward, the handler finds no `requestId` and ignores the response. This situation should be measured with metrics or bounded logs, because a high rate of late responses can indicate overly short timeouts, an overloaded server, or an unstable network.

`CompletableFuture` is completed on the EventLoop in the response, timeout, and channel-close branches. Callbacks without the `Async` suffix may run directly on the thread completing the future. Therefore, callbacks should only do brief, non-blocking work; use `whenCompleteAsync`, `thenApplyAsync`, or an application executor for heavy work.

If the application permits calling `future.cancel`, add a cancellation path to remove the entry and timer on the EventLoop. Otherwise, the entry stays around until a response or timeout occurs. Cancelling the client-side future also does not imply the server has stopped processing.

## 7. Testing with EmbeddedChannel

`EmbeddedChannel` runs the pipeline in memory without opening real sockets. We verify two core properties: the codec preserves `requestId`, and the client matches the right responses even when the server replies out of order.

### Testing Codec and Frame Boundaries

```java
@Test
void codecPreservesRequestIdAndBody() {
    EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(1_048_576, 0, 4, 0, 4),
            new LengthFieldPrepender(4),
            new WireMessageDecoder(),
            new WireMessageEncoder());

    WireMessage expected = WireMessage.request(71L, "hello netty");
    assertTrue(channel.writeOutbound(expected));

    ByteBuf frame = channel.readOutbound();
    assertTrue(channel.writeInbound(frame));
    WireMessage actual = channel.readInbound();

    assertEquals(expected.type(), actual.type());
    assertEquals(expected.requestId(), actual.requestId());
    assertEquals(expected.body(), actual.body());
    channel.finishAndReleaseAll();
}
```

### Testing Out-of-Order Responses

```java
@Test
void responsesAreMatchedByRequestId() {
    ClientRequestHandler handler = new ClientRequestHandler();
    EmbeddedChannel channel = new EmbeddedChannel(handler);

    CompletableFuture<String> first =
            handler.request("first", Duration.ofSeconds(5));
    CompletableFuture<String> second =
            handler.request("second", Duration.ofSeconds(5));

    channel.runPendingTasks();
    WireMessage firstRequest = channel.readOutbound();
    WireMessage secondRequest = channel.readOutbound();

    // Server responds to the second request before the first request.
    channel.writeInbound(WireMessage.response(secondRequest.requestId(), "reply-2"));
    channel.writeInbound(WireMessage.response(firstRequest.requestId(), "reply-1"));

    assertEquals("reply-1", first.join());
    assertEquals("reply-2", second.join());
    channel.finishAndReleaseAll();
}
```

### Testing Timeout and Late Response

```java
@Test
void timeoutFailsFutureAndLateResponseIsIgnored() {
    ClientRequestHandler handler = new ClientRequestHandler();
    EmbeddedChannel channel = new EmbeddedChannel(handler);

    CompletableFuture<String> result =
            handler.request("slow operation", Duration.ofMillis(10));
    channel.runPendingTasks();
    WireMessage request = channel.readOutbound();

    channel.advanceTimeBy(11, TimeUnit.MILLISECONDS);
    channel.runScheduledPendingTasks();

    CompletionException failure =
            assertThrows(CompletionException.class, result::join);
    assertTrue(failure.getCause() instanceof TimeoutException);

    // This response no longer has a pending entry so it is not completed again.
    channel.writeInbound(WireMessage.response(request.requestId(), "too late"));
    assertTrue(result.isCompletedExceptionally());
    channel.finishAndReleaseAll();
}
```

When running tests, use the exact Netty version declared by the project; `EmbeddedChannel` time-control APIs may differ in older versions. Beyond the three cases above, add tests for the server returning `ERROR`, write failures, channel closure with multiple pending requests, frames missing headers, and frames exceeding `MAX_FRAME_LENGTH`.

## 8. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Matching responses by arrival order | Wrong result returned when responses arrive out of order | Look up by `requestId` |
| Registering pending after sending | A fast response may arrive before the entry exists | Insert the entry into the map before `writeAndFlush` |
| Not removing entry on timeout | Pending table grows and retains unnecessary futures | Remove entry in timer and cancel timer on all completion branches |
| Not handling `channelInactive` | Futures hang until timeout despite lost connection | Fail all pending entries with channel closed error |
| Sharing one stateful handler across multiple channels | Requests on different connections may collide or run on wrong EventLoop | Create a dedicated handler per channel; do not mark `@Sharable` |
| Accessing `HashMap` from application threads | Race conditions and data structure corruption | Dispatch all map operations to the EventLoop |
| Blocking EventLoop waiting for a future | Slows down reads/writes, timers, and all channels on that EventLoop | Use asynchronous APIs and application executors |
| Ignoring unrecognized responses without measurement | Hard to detect late, duplicate, or malformed responses | Record bounded metrics/logs, avoiding unbounded logging |
| Retrying with a new request without considering idempotency | Business operation may execute twice if first attempt succeeded | Design an idempotency key at the business layer |

A timeout only bounds how long the client waits. It does not prove the server failed to execute the operation. For example, a client sends a payment command, times out, and retries; the server may have already processed the first command while its response was delayed. For operations that create data or execute transactions, use a stable business-intent idempotency key and server-side deduplication.

## 9. Load Limiting and Operations

Correlation IDs and timeouts solve response pairing and finishing pending calls, but do not by themselves limit concurrent requests. If a producer sends faster than the server can process, `pending` can still grow very large. Set an in-flight request limit per channel or per client, reject/apply backpressure when the threshold is reached, and monitor the following metrics:

- Current entry count in `pending` and peak concurrent requests.
- Rate of timeouts, write errors, server errors, and responses with no pending entry.
- Latency from request registration to response receipt, by percentile.
- Number of channel closes while requests are still pending.
- Frame sizes, rejected frame counts, and memory usage.

Using `Channel.isWritable()` and outbound buffer watermarks, you can pause producers or throttle send rates. Do not treat `isWritable()` as a limit on requests awaiting responses: the outbound buffer may have already flushed while the server is still processing many requests. These two limits must be tracked separately.

If retries are needed, set an overall deadline for the entire operation and bound the number of attempts. Each send on the same connection can use a new request ID; the business-layer idempotency key stays the same for a single intent. Avoid infinite retries or retrying all errors identically: validation errors should not be retried, whereas connection errors may leave processing outcomes uncertain.

In deployments with TLS, the correlation ID still lives in the application payload and is protected by TLS in transit. TLS does not replace application-layer authentication, authorization checks, or frame size limits. For public protocols, authenticate peers, bound body sizes, validate inputs, and only return standardized errors.

## 10. Practice Exercises

1. Extend `WireMessage` to include a `deadlineEpochMillis` or remaining time field. Compare the pros and cons of an absolute deadline versus a timeout measured from client send time.
2. Add a limit of 100 in-flight requests per channel. When reached, return `TooManyRequestsException` or queue with a bound; do not let the queue grow unbounded.
3. Add a `CANCEL` message. When the client cancels a future or hits a timeout, the server looks up the work by `requestId` and attempts cancellation if supported by the business logic.
4. Write a test where the channel closes with at least two pending requests and verify both futures complete with `ClosedChannelException`.
5. Simulate the server taking longer than the timeout to process a request, then returning a response. Verify the client ignores the late response and metrics reflect the event.
6. Add an idempotency key for an update operation with side effects, then test that two requests with the same key produce only one business outcome.

When complete, you should be able to explain why the request ID must be echoed in the response, why pending entries must be registered before sending, and why every completion branch must remove the entry along with its timer. These are the three foundational conditions for a Netty client to handle multiple asynchronous requests on the same channel while accurately pairing results and freeing resources on timeouts or connection errors.

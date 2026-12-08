# Cleaning Up Pending Requests When a Channel Closes

## 1. Why Is Closing the TCP Channel Not Enough to End Requests?

A Netty TCP client can send multiple requests over a single connection and receive responses asynchronously. To return outcomes to the right callers, it typically maintains a table of waiting requests (*pending requests*):

~~~text
TCP client Channel
    |
    +-- pending[101] -> Promise A
    +-- pending[102] -> Promise B
    +-- pending[103] -> Promise C
    |
    +-- outbound writes
    +-- response decoder
    +-- EventLoop
~~~

Suppose the server replied to request 101, and then the TCP connection resets while 102 and 103 are still waiting. If code merely closes the socket:

- The two remaining Promises can hang forever, even though no reply can ever arrive on the dead connection.
- The map keeps holding callbacks, timers, request metadata, and potentially retained `ByteBuf`s.
- Late timers and write callbacks may attempt to terminate an already-abandoned request.
- The client might reconnect and accidentally reuse request IDs, letting callbacks from the old session disrupt the new session.
- Direct memory or pending request counts can climb across repeated disconnects.

In module **RUNTIME_NETWORK_ENGINE_NETTY**, this topic sits in the **TCP client** chapter, linking `Bootstrap`, `Channel`, `EventLoop`, pipelines, codecs/framing, `Future`/`Promise`, reference counting, backpressure, and TLS.

**Core principle:** when a Channel closes or can no longer receive responses, every pending request tied to that Channel must be terminated in a controlled manner. The code owning the registry must remove entries, cancel timers, complete Promises, and release application-owned resources cleanly.

This differs from Netty automatically completing a write's `ChannelFuture`. An application-created `Promise<Reply>` **awaiting a server reply** does not automatically fail simply because the socket closed.

## 2. Three Commonly Confused Futures

| Future | Represents | When Does It Complete? |
| --- | --- | --- |
| `connectFuture` | TCP connection establishment result | Connect succeeds or fails |
| `writeFuture` | Outbound write operation result | Netty write succeeds or fails |
| `requestPromise` | Business outcome for a request ID | Reply received, timeout, caller cancel, or error like channel close |

~~~text
connect()
   |
   +--> connectFuture SUCCESS
             |
             v
         write(request #7)
             |
             +--> writeFuture SUCCESS  (not the reply yet)
                         |
                         v
              await reply with requestId=7
                         |
                   +-----+------+
                   |            |
                 reply        channel close
                   |            |
                   v            v
             Promise success  Promise failure
~~~

Write success does not prove the server executed business logic. Conversely, write failure or channel close **does not necessarily** prove the server skipped side effects: the connection may have dropped right after the server processed the request and before the client received the reply.

### Important Lifecycle Signals

- `channelActive()`: transport channel activated.
- `channelInactive()`: channel is no longer active; usually the primary trigger to clean up per-channel pending requests.
- `handlerRemoved()`: handler removed from pipeline while pending entries may exist.
- `exceptionCaught()`: pipeline error, which may trigger closing and failing requests.
- `channel.closeFuture()`: external observers watching when the channel closes.
- `SslHandler.handshakeFuture()`: TLS handshake result, not a business reply.

Do not build multiple uncoordinated cleanup paths across `exceptionCaught()`, `channelInactive()`, and `closeFuture()`. All three events can fire for a single failure.

## 3. Lifecycle Model of a Pending Request

~~~text
NEW
 |
 v
REGISTERED --> SENT/WAITING ---------> SUCCEEDED
   |              |
   |              +-- timeout --------> TIMED_OUT
   |              +-- caller cancel --> CANCELLED
   |              +-- write failure -> FAILED
   |              +-- channel close -> FAILED_CLOSED
   |
   +-- cannot write/register -------> FAILED

Every terminal state must:
  remove the right pending entry
  cancel the timeout
  release references owned by the entry (if any)
  complete Promise or preserve caller cancellation
~~~

A Pending record typically contains:

| Field | Role | Cleanup |
| --- | --- | --- |
| `requestId` | Pairs reply with caller | Remove key from registry |
| `Promise<Reply>` | Final outcome for caller | Succeed, fail, or stay cancelled |
| Scheduled timeout | Bounds wait duration | `cancel(false)` |
| Metadata | Operation, deadline, trace | Drop references on finish |
| Retained `ByteBuf` (if any) | Private payload for retry/processing | `release()` once for Pending's owned reference |
| Token/generation | Guards against stale callbacks hitting new requests | Verify identity before cleanup |

### Six Invariants to Uphold

1. Each request ID has **at most one active Pending** within a connection's scope.
2. **Only one completion branch wins**: reply, timeout, cancellation, write failure, or close.
3. Remove Pending from the map **before** triggering Promise listeners.
4. Cancel timers upon termination so requests aren't retained and unnecessary callbacks don't run.
5. Every retained reference owned by Pending must be released **exactly once**, never releasing references owned by the outbound pipeline or workers.
6. Once the client begins closing, stop accepting new requests into the old Channel's registry.

If the handler receives a reply after timeout, `pending.get(requestId)` returns nothing; drop or count the reply—never complete a different Promise.

## 4. Per-Channel Registry and EventLoop Confinement

A clean, provable model gives each TCP client Channel its own Pending handler and runs all map mutations on **that Channel's owning EventLoop**:

~~~java
private final Map<Long, Pending> pending = new HashMap<>();
~~~

When a caller on another thread wants to send a request, it schedules a task onto `channel.eventLoop()` or `ctx.executor()`. Similarly, timeout tasks, write failure listeners, and response handlers all update the map serially on that executor.

This avoids coordinating multi-step operations over a `ConcurrentHashMap`. A thread-safe map alone does not make the combined sequence "lookup entry → remove → cancel timer → release → complete Promise" atomic.

### Why Compare Pending Object Identity Too?

Looking up solely by ID can be risky if IDs are ever reused or a callback captures an older ID:

~~~text
Old request id=5 ---- timeout callback still queued
            |
            +-- old request completes, removed
            |
New request id=5 ---- inserted into map
            |
Old timeout fires ---- if it just calls remove(5): deletes NEW request!
~~~

A defensive guard:

~~~java
if (pending.get(operation.id) != operation) {
    return; // This is no longer the active request.
}
pending.remove(operation.id);
~~~

Our main example never reuses IDs within the same connection; adding the identity guard still makes racing completion branches easier to reason about. On reconnect, instantiate a fresh registry/handler and treat connection generation as part of logical identity.

## 5. TCP Client Pipeline: Framing, Reply DTO, and Pending Handler

Suppose the demo protocol uses:

~~~text
+----------------------+----------------------+----------------+
| length: 4 bytes      | requestId: 8 bytes   | UTF-8 body     |
+----------------------+----------------------+----------------+

length = 8 + UTF-8 byte count
byte order = big-endian
max body = 4096 bytes
max frame = 4108 bytes
~~~

TCP data can arrive fragmented or coalesced, so framing must decode before correlating responses in the Pending map.

~~~text
TCP inbound
  -> LengthFieldBasedFrameDecoder
  -> ReplyDecoder (ByteBuf frame -> ReplyPacket)
  -> PendingTcpClientHandler (requestId -> Promise)

TCP outbound
  <- RequestEncoder (RequestPacket -> ByteBuf)
  <- PendingTcpClientHandler.send()
~~~

Never equate one `channelRead()` with one reply; TCP delivers a raw byte stream. `LengthFieldBasedFrameDecoder` ensures the downstream handler receives complete frames.

### Two Simple Immutable DTOs

~~~java
final class RequestPacket {
    final long id;
    final String body;

    RequestPacket(long id, String body) {
        this.id = id;
        this.body = body;
    }
}

final class ReplyPacket {
    final long id;
    final String body;

    ReplyPacket(long id, String body) {
        this.id = id;
        this.body = body;
    }
}
~~~

These are plain Java DTOs, not reference-counted. Copying data into Strings avoids forcing caller Futures to retain pooled decoder ByteBufs.

## 6. Sample Codecs for Netty 4.x

### RequestEncoder: Write Length, ID, Then Payload

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.MessageToByteEncoder;
import java.nio.charset.StandardCharsets;

final class RequestEncoder extends MessageToByteEncoder<RequestPacket> {
    static final int MAX_BODY_BYTES = 4096;

    @Override
    protected void encode(
            ChannelHandlerContext ctx, RequestPacket msg, ByteBuf out) {

        byte[] bytes = msg.body.getBytes(StandardCharsets.UTF_8);
        if (bytes.length > MAX_BODY_BYTES) {
            throw new EncoderException("Request body too large");
        }

        out.writeInt(Long.BYTES + bytes.length);
        out.writeLong(msg.id);
        out.writeBytes(bytes);
    }
}
~~~

### ReplyDecoder: Convert One ByteBuf Frame into ReplyPacket

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.MessageToMessageDecoder;
import java.nio.charset.StandardCharsets;
import java.util.List;

final class ReplyDecoder extends MessageToMessageDecoder<ByteBuf> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf frame, List<Object> out) {

        if (frame.readableBytes() < Long.BYTES) {
            throw new CorruptedFrameException("Missing requestId");
        }

        long id = frame.readLong();
        if (id <= 0) {
            throw new CorruptedFrameException("Invalid requestId");
        }

        String body = frame.toString(
            frame.readerIndex(), frame.readableBytes(),
            StandardCharsets.UTF_8);
        out.add(new ReplyPacket(id, body));
        // MessageToMessageDecoder auto-releases input ByteBuf.
    }
}
~~~

`ReplyDecoder` copies into a String so ByteBuf ownership does not leak to callers. If a decoder instead emits a `ByteBufHolder` or retained slice, the Pending handler must define explicit release rules whenever responses have no recipient.

**Example scope:** this is an educational protocol omitting authentication, checksums, message types, version negotiation, and retries. Add those per real application protocol specs.

## 7. PendingTcpClientHandler: Implementing a Per-Channel Registry

This is the core code of the lesson. The handler accepts decoded `ReplyPacket`s, registers each outbound request in the Map, tracks timeouts, and fails all entries when the Channel becomes inactive. Callers can invoke `send()` from outside the EventLoop: the code schedules map mutations and writes onto the Channel's executor.

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.Promise;

import java.nio.channels.ClosedChannelException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class PendingTcpClientHandler
        extends SimpleChannelInboundHandler<ReplyPacket> {

    private static final class Pending {
        final long id;
        final Promise<ReplyPacket> result;
        ScheduledFuture<?> timer;

        Pending(long id, Promise<ReplyPacket> result) {
            this.id = id;
            this.result = result;
        }

        void cancelTimer() {
            if (timer != null) {
                timer.cancel(false);
                timer = null;
            }
        }
    }

    private final Map<Long, Pending> pending = new HashMap<>();
    private final int maxInflight;
    private volatile ChannelHandlerContext context;

    // Only tasks on the channel's EventLoop may mutate these fields.
    private long nextId;
    private boolean stopped;

    public PendingTcpClientHandler(int maxInflight) {
        if (maxInflight <= 0) {
            throw new IllegalArgumentException("maxInflight must be > 0");
        }
        this.maxInflight = maxInflight;
    }

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        context = ctx;
    }

    /**
     * Returns the response Netty Future, NOT the write ChannelFuture.
     * Callers must never call sync()/await() on the I/O EventLoop.
     */
    public Future<ReplyPacket> send(String body, long timeoutMillis) {
        ChannelHandlerContext ctx = context;
        if (ctx == null) {
            throw new IllegalStateException("Handler not installed");
        }

        Promise<ReplyPacket> completion = ctx.executor().newPromise();
        if (body == null || timeoutMillis <= 0) {
            completion.tryFailure(new IllegalArgumentException(
                "body must be non-null; timeout must be positive"));
            return completion;
        }

        Runnable task =
            () -> registerAndWrite(ctx, body, timeoutMillis, completion);

        if (ctx.executor().inEventLoop()) {
            task.run();
        } else {
            try {
                ctx.executor().execute(task);
            } catch (RejectedExecutionException stoppedExecutor) {
                // Pending not registered yet and no outbound ByteBuf created.
                completion.tryFailure(stoppedExecutor);
            }
        }

        return completion;
    }

    private void registerAndWrite(
            ChannelHandlerContext ctx,
            String body,
            long timeoutMillis,
            Promise<ReplyPacket> completion) {

        // Caller may have cancelled while task sat in EventLoop queue.
        if (completion.isDone()) {
            return;
        }

        if (stopped || context != ctx || !ctx.channel().isActive()) {
            completion.tryFailure(new ClosedChannelException());
            return;
        }

        if (pending.size() >= maxInflight) {
            completion.tryFailure(
                new RejectedExecutionException("In-flight limit reached"));
            return;
        }

        if (nextId == Long.MAX_VALUE) {
            completion.tryFailure(
                new IllegalStateException("Request ID exhausted"));
            return;
        }

        Pending operation = new Pending(++nextId, completion);
        pending.put(operation.id, operation);

        try {
            operation.timer = ctx.executor().schedule(
                () -> failIfCurrent(operation,
                    new TimeoutException("Request " + operation.id +
                        " timed out")),
                timeoutMillis, TimeUnit.MILLISECONDS);
        } catch (RejectedExecutionException stoppedExecutor) {
            failIfCurrent(operation, stoppedExecutor);
            return;
        }

        // Caller cancels Promise: clean entry/timer on same EventLoop.
        completion.addListener(future -> {
            if (!future.isCancelled()) {
                return;
            }

            if (ctx.executor().inEventLoop()) {
                removeIfCurrent(operation);
            } else {
                try {
                    ctx.executor().execute(
                        () -> removeIfCurrent(operation));
                } catch (RejectedExecutionException ignored) {
                    // Close/handlerRemoved provides fallback cleanup;
                    // during shutdown, close Channel before executor.
                }
            }
        });

        // Cancellation could occur between registration and write.
        if (completion.isDone()) {
            removeIfCurrent(operation);
            return;
        }

        try {
            ChannelFuture writeFuture = ctx.writeAndFlush(
                new RequestPacket(operation.id, body));

            writeFuture.addListener(future -> {
                if (future.isSuccess()) {
                    return; // Write OK, still awaiting reply.
                }

                Throwable cause = future.cause();
                if (cause == null) {
                    cause = new IllegalStateException("Write failed");
                }
                final Throwable failure = cause;

                if (ctx.executor().inEventLoop()) {
                    failIfCurrent(operation, failure);
                } else {
                    try {
                        ctx.executor().execute(
                            () -> failIfCurrent(operation, failure));
                    } catch (RejectedExecutionException ignored) {
                        // Shutdown/close path cleans up registry.
                    }
                }
            });
        } catch (RuntimeException writeError) {
            // RequestPacket is a plain DTO holding no separate ByteBuf.
            failIfCurrent(operation, writeError);
        }
    }

    // Runs only on EventLoop.
    private void removeIfCurrent(Pending operation) {
        if (pending.get(operation.id) != operation) {
            return;
        }

        pending.remove(operation.id);
        operation.cancelTimer();
    }

    // Runs only on EventLoop.
    private void failIfCurrent(Pending operation, Throwable cause) {
        if (pending.get(operation.id) != operation) {
            return;
        }

        removeIfCurrent(operation);
        operation.result.tryFailure(cause);
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ReplyPacket reply) {

        Pending operation = pending.remove(reply.id);
        if (operation == null) {
            // Late, duplicate, unsolicited, or mismatched ID reply.
            // Count metric and drop; never complete another Promise.
            return;
        }

        operation.cancelTimer();
        operation.result.trySuccess(reply);
    }

    private void failAll(Throwable cause) {
        stopped = true;

        // Clear before triggering any Promise listeners.
        List<Pending> snapshot = new ArrayList<>(pending.values());
        pending.clear();

        for (Pending operation : snapshot) {
            operation.cancelTimer();
            operation.result.tryFailure(cause);
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        failAll(new ClosedChannelException());
        super.channelInactive(ctx);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx)
            throws Exception {
        failAll(new ClosedChannelException());
        context = null;
        super.handlerRemoved(ctx);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        failAll(cause);
        ctx.close();
    }

    // Call only on EventLoop, or in tests without concurrent I/O.
    public int pendingCount() {
        return pending.size();
    }
}
~~~

### Reading the Handler's Logic

| Method | Path | Effect |
| --- | --- | --- |
| `send()` | Caller API | Creates Promise and dispatches registration onto EventLoop |
| `registerAndWrite()` | EventLoop | Checks quota/active, allocates ID, registers, schedules timer, writes |
| `channelRead0()` | Inbound response | Removes Pending, cancels timer, completes success |
| `failIfCurrent()` | Timeout or write failure | Terminates entry only if still current |
| `removeIfCurrent()` | Caller cancellation | Removes entry and timer without overwriting cancelled state |
| `failAll()` | Channel close, fatal error, handler removal | Clears registry; fails all unfinished requests |
| `channelInactive()` | TCP Channel inactive | Fail-all, then forwards lifecycle |
| `handlerRemoved()` | Handler swapped/removed from pipeline | Cleans Pending even while Channel remains open |

**Thread scope:** methods mutating the map must run on the Channel's executor. `context` is declared `volatile` so external caller threads see the installed context; that does **not** make the Map concurrent.

**Ownership scope:** code uses `RequestPacket` and `ReplyPacket` as immutable DTOs by convention, so Pending needs no buffer release. If modified to store `ByteBuf`/holders, add reference cleanup to every terminal path.

## 8. Why Clear the Map Before Failing Promises?

Wrong cleanup ordering introduces reentrancy bugs:

~~~java
// Avoid: Promise listener may inspect registry while
// stale entries are still sitting in the map.
for (Pending operation : pending.values()) {
    operation.result.tryFailure(new ClosedChannelException());
}
pending.clear();
~~~

Safer pattern:

~~~java
List<Pending> snapshot = new ArrayList<>(pending.values());
pending.clear();

for (Pending operation : snapshot) {
    operation.cancelTimer();
    operation.result.tryFailure(new ClosedChannelException());
}
~~~

If Promise A's listener runs inline and queries `pendingCount()`, it sees an empty map. If that listener tries sending a new request on the closed Channel, `stopped` or `isActive()` rejects registration.

### Repeated Cleanup Must Be Safe

A single error can trigger a chain:

~~~text
exceptionCaught()
   -> failAll(error)
   -> ctx.close()
   -> channelInactive()
   -> failAll(ClosedChannelException)
   -> handlerRemoved()
   -> failAll(ClosedChannelException)
~~~

Because of snapshotting and `pending.clear()` on the first call, subsequent calls find zero Pending entries left to fail again. `tryFailure()` also avoids throwing if a Promise is already completed/cancelled. Still, that does not replace cancelling timers and releasing owned references properly.

If each Pending holds a retained ByteBuf, centralize cleanup in one helper invoked **only after removing the entry from the registry**. Never release buffers directly in both `exceptionCaught()` and `channelInactive()` across two uncoordinated paths.

## 9. Race: Response, Timeout, Cancel, and Close Arriving Together

Because Pending mutations serialize on the EventLoop, behavior depends on which task executes first.

~~~text
EventLoop queue: [reply #17] [channelInactive] [timeout #17]

Reply #17:
  pending.remove(17) -> promise.trySuccess(reply)
channelInactive:
  failAll() -> fails only remaining entries
Timeout #17:
  pending.get(17) == null -> ignored
~~~

Or:

~~~text
EventLoop queue: [channelInactive] [reply #17] [timeout #17]

channelInactive:
  pending.clear(); promise.tryFailure(ClosedChannelException)
Reply #17:
  no pending -> ignored
Timeout #17:
  identity guard mismatch -> ignored
~~~

Note `Promise.cancel(false)` can be called from another thread and complete the Future at any instant. The cancellation listener only schedules map removal onto the EventLoop; every other branch must use `trySuccess()`/`tryFailure()` and tolerate returning `false` if the caller already cancelled.

### Cancellation Does Not Mean the Server Cancelled

~~~java
Future<ReplyPacket> result = clientHandler.send("charge", 5000);
result.cancel(false);
~~~

The local Future becomes cancelled. If the request already hit the socket, the server can still process the `charge` command. To ask the server to stop, the protocol needs an explicit message like `CANCEL(requestId)`; even then, cancellation may arrive after the server finishes.

Never assume a request had no side effects just because the client cancelled or disconnected.

## 10. Write Failure Is Not a Connection-Wide Response Failure

If an outbound write fails, Netty fails that write's `ChannelFuture`. The Pending handler must fail **that specific request**:

~~~java
ChannelFuture write = ctx.writeAndFlush(
    new RequestPacket(operation.id, body));

write.addListener(f -> {
    if (!f.isSuccess()) {
        failIfCurrent(operation, f.cause());
    }
});
~~~

In the full example, the listener dispatches registry updates back to the EventLoop when needed. Write errors can stem from encoder rejection, a closed Channel, transport errors, or an outbound handler rejecting the message.

**Write success must never mark the request Promise successful.** The client must still wait for the application response or deadline. Treating `ChannelFuture.isSuccess()` as request success falsely succeeds even when the server never answers.

### Does a Failed Write Always Mean the Server Did Nothing?

No. TCP provides no confirmation of whether the server **executed business side effects**. A packet may reach and be processed by the server right before the client sees a connection reset.

Hence `ClosedChannelException` or `IOException` **does not automatically make unlimited retries safe**. Non-idempotent operations (creating orders, charging accounts, writing audit logs) need idempotency keys and server-side deduplication policies.

### If an Outbound Handler Drops a Message Itself

A `ChannelOutboundHandlerAdapter.write(...)` deciding to drop a message must fail the `ChannelPromise` and release the message if it is reference-counted and the handler took ownership:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx, Object msg,
        ChannelPromise promise) {
    if (overloaded()) {
        ReferenceCountUtil.release(msg);
        promise.tryFailure(
            new RejectedExecutionException("Client outbound overloaded"));
        return;
    }
    ctx.write(msg, promise);
}
~~~

`overloaded()` and the admission policy are application-defined. Dropping without failing the promise leaves the Pending handler unaware the write failed.

## 11. Pending Retaining ByteBufs: Release Only Your Own Reference

In the main example, Pending holds only the Promise, ID, and timer. For binary protocols, the registry might hold payloads for retries or re-encoding. Separate the two ownerships:

~~~text
              request ByteBuf allocated
                      |
            +---------+---------+
            |                   |
  outbound pipeline        pending registry
   owns write ref           owns retained/copied ref
            |                   |
 Netty/handler releases    response / failure / timeout / cancel / close
                                |
                           release owned ref
~~~

**Never re-release the original ByteBuf handed to `ctx.writeAndFlush()`** just because the request Promise failed. The pipeline manages received outbound messages. If Pending needs its own copy, acquire a separate reference before handing off outbound.

### Example Pending Class with a Retained Snapshot

~~~java
final class PendingBinary {
    final Promise<ReplyPacket> result;
    final ByteBuf savedPayload;
    ScheduledFuture<?> timeout;

    PendingBinary(Promise<ReplyPacket> result, ByteBuf original) {
        this.result = result;
        // Acquire an extra reference for the registry.
        this.savedPayload = original.retainedDuplicate();
    }

    void cleanupOwnedResources() {
        if (timeout != null) {
            timeout.cancel(false);
            timeout = null;
        }
        savedPayload.release();
    }
}
~~~

This is an **ownership skeleton**, not a drop-in replacement for the handler example. Call `cleanupOwnedResources()` once and only once after removing the entry from the map. `retainedDuplicate()` shares backing storage with `original`; never mutate shared data after passing to outbound. If multiple threads might read/write concurrently, copy into an immutable DTO instead.

### If a Future Directly Returns a ByteBuf

Suppose an inbound decoder emits a retained `ByteBuf` into `SimpleChannelInboundHandler<ByteBuf>`. By default, this class auto-releases the input after the callback. Never do this:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf response) {
    operation.result.trySuccess(response); // WRONG without retain/copy.
    // Callback returns, framework auto-releases response.
}
~~~

If the caller needs the response after the callback, pass a dedicated retained reference or copy, and document **caller responsibility for release**. For small payloads, converting to an independent DTO/String like `ReplyPacket` prevents bugs.

### Workers Owning Separate References

If data is `retain()`ed for an async worker, closing the Channel does not stop the worker. The worker must release its own reference in `finally`. Handler cleanup must never release the **final reference held by an active worker** without explicit ownership/synchronization contracts.

## 12. Timeouts and Late Callbacks

Per-request timeouts handle silent servers while the TCP socket stays active. Schedule a deadline right after registering Pending:

~~~java
operation.timer = ctx.executor().schedule(
    () -> failIfCurrent(
        operation,
        new TimeoutException("Response deadline exceeded")),
    timeoutMillis,
    TimeUnit.MILLISECONDS);
~~~

If the response arrives before deadline, Pending is removed and the timer is cancelled. If the timeout fires first, the Promise fails, the registry drops the entry, and any late response is ignored.

Do not leave cancelled operations sitting in the `Map` until timeout expires; doing so lets cancelled Futures consume quota and retain resources. Cancellation listeners must remove entries as soon as the EventLoop processes cancellation.

### Why Doesn't timer.cancel(false) Eliminate Every Race?

`cancel(false)` requests cancellation if the timer has not yet fired. A timeout callback might already be queued or running. Hence the callback **still needs the identity guard**; never treat timer cancellation as sole proof that cleanup won't run again.

### Per-Request Deadline vs. Reader Idle Timeout

- **Request deadline:** a specific request received no response within its allowed duration.
- **Reader idle:** no inbound bytes arrived on the channel within a configured window.
- **Connect timeout:** failed to establish TCP connection.
- **TLS handshake timeout:** TLS did not finish.
- **Application session timeout:** an open session is no longer valid.

A channel continuously receiving heartbeats can still have business requests waiting past their deadlines. Never replace per-request timeouts with `IdleStateHandler`.

## 13. Reconnect: Never Migrate an Old Channel's Pending Entries to a New Channel

When a TCP connection drops, a connection manager may open a new Channel. Each new Channel must get its own Pending registry and handler:

~~~text
Generation 1
  Channel A
  pending {id=1, id=2, id=3}
        |
        +-- channelInactive() -> fail 1,2,3
        |
        v
Generation 2
  Channel B
  pending {id=1, id=2,...}  // NEW registry
~~~

Reusing request ID numbers between two Channels isn't inherently broken when IDs are scoped per connection. What's dangerous is letting an old callback from Channel A look up or mutate Channel B's map.

### Distinguish Three Types of Identifiers

| Identifier | Used To |
| --- | --- |
| `requestId` | Match a response to a request within one protocol session |
| Connection generation/epoch | Distinguish lifecycles across Channels |
| Idempotency key | Mitigate duplicate side effects across retries/reconnects |

The retry layer may issue new requests on Channel B, governed by business rules: is retry allowed, how many attempts, overall deadline, and server deduplication support?

**Never automatically retry every Pending failed due to closed channel.** If the server executed the operation and the reply was lost in transit, retrying without an idempotency key causes duplicate side effects.

### Callbacks From Old Sessions

A backend task, timer, or write listener from Channel A may fire after B becomes active. It must touch only A's owner/token and never publish results into B's pending registry unless the retry layer established a controlled new mapping.

If using a global map instead of per-channel handlers, keys must distinguish connection generation plus request ID, and all entries for an old generation must be purged on close.

## 14. Backpressure: Cleanup on Close Does Not Replace Limits While Open

Even when every Pending cleans up properly on close, a slow server can cause waiting requests to swell enormously:

~~~text
1000 requests/second
  x 10 seconds unresponsive backend
  = ~10,000 live Pending entries
~~~

Each Pending holds a Promise, timer, metadata, and possibly payloads. Memory can spike dramatically even with zero post-close leaks.

Enforce **at least two types of bounds**:

| Limit | Protects |
| --- | --- |
| `maxInflight` | Count of requests awaiting replies plus Promises/timers/metadata |
| `Channel.isWritable()`, write watermarks | Outbound byte volume queued on the Channel |

`isWritable()` reflects outbound buffer pressure, not all unfinished backend requests. Outbound queues can be empty while the pending map is packed because the server accepted all requests and is processing slowly.

A fail-fast policy:

~~~java
if (pending.size() >= maxInflight) {
    completion.tryFailure(
        new RejectedExecutionException("Too many in-flight requests"));
    return;
}

if (!ctx.channel().isWritable()) {
    completion.tryFailure(
        new RejectedExecutionException("Outbound not writable"));
    return;
}
~~~

Add the `isWritable()` check before registering/writing if your app enforces fail-fast; the main code sample demonstrates the pending count cap, while writability checks are an extension policy.

### Where Does the Pre-Connect Waiting Queue Live?

If callers can submit requests before READY, the connection manager may hold a bounded pre-connect queue. That queue **does not live inside the handler's pending map**, since no Channel exists to write to yet.

On connect failure, shutdown, or client disablement, the connection manager must also fail/cancel all Futures in that waiting queue, cancel timers, and release queue-owned payloads.

No `channelInactive()` callback can automatically discover queues owned by external layers.

## 15. Never Block the EventLoop During Cleanup

Doing this on an I/O EventLoop is wrong:

~~~java
@Override
public void channelInactive(ChannelHandlerContext ctx)
        throws Exception {
    for (Pending p : pending.values()) {
        p.result.awaitUninterruptibly(); // WRONG: waits for replies that can never arrive.
    }
    super.channelInactive(ctx);
}
~~~

The connection is closed, so waiting for replies inside the close callback hangs the EventLoop—disrupting every other connection managed by that EventLoop.

The right approach is fast **failure completion**:

~~~java
List<Pending> snapshot = new ArrayList<>(pending.values());
pending.clear();

for (Pending p : snapshot) {
    p.cancelTimer();
    p.result.tryFailure(new ClosedChannelException());
}
~~~

Future listeners must likewise never run JDBC, blocking HTTP, file I/O, or heavy CPU work on the EventLoop. Offload heavy work to a bounded worker executor, and when that executor rejects tasks, release any caller-owned resources.

### Bulk Cleanup Can Still Take Time

If a Channel holds hundreds of thousands of Pending entries, copying a snapshot and failing all of them on the EventLoop causes lag. That is another reason to enforce bounded `maxInflight`, payload caps, and deadlines. If designing batched cleanup, ensure the Channel is stopped, reject new registrations, and maintain clear ownership over not-yet-failed entries.

## 16. Half-Close, TLS, and Non-Immediate Transport Failures

### TCP Half-Close

TCP can close input and output independently. If half-closure is enabled, the peer closing its write side prevents the client from receiving new replies even before the Channel becomes fully inactive.

Depending on the protocol, clients can handle `ChannelInputShutdownEvent` to fail Pending entries immediately when the read side closes, instead of waiting for `channelInactive()`. If the protocol assigns special semantics to half-close, specify clearly which requests may still complete.

### TLS

With TLS, `SslHandler.handshakeFuture()` must complete and verify the peer before sending confidential messages. TCP `channelActive()` does not mean TLS and application protocols are ready.

If handshake fails, close the Channel and clean up both the pending map and any external waiting queues. When TLS closes while awaiting responses, `SslHandler` does not fail application Promises automatically; the pending registry's owner remains responsible.

### Silent Network Drops

Peer power loss or severed paths may not trigger `channelInactive()` right away. Thus per-request deadlines remain mandatory to avoid hanging Futures forever. Heartbeats, reader idle handlers, and TCP keepalive help detect dead connections, yet never replace per-request timeouts.

## 17. Bootstrap: Create Requests Only When Connection Is Ready

A TCP client connects via `Bootstrap`:

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

Bootstrap bootstrap = new Bootstrap()
    .group(clientEventLoopGroup)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
    .option(ChannelOption.TCP_NODELAY, true)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline()
                .addLast("frame", new LengthFieldBasedFrameDecoder(
                    4108, 0, 4, 0, 4))
                .addLast("reply", new ReplyDecoder())
                .addLast("requestEncoder", new RequestEncoder())
                .addLast("pending", new PendingTcpClientHandler(256));
        }
    });

bootstrap.connect(host, port).addListener(future -> {
    if (!future.isSuccess()) {
        // Connection manager handles connect failure and backoff.
        recordConnectFailure(future.cause());
    }
});
~~~

`clientEventLoopGroup`, `host`, `port`, and `recordConnectFailure()` are application-provided. The limit `4108` equals **4-byte length header + 8-byte requestId + 4096-byte max payload**. The decoder strips the 4-byte length before passing the remainder to `ReplyDecoder`.

Outbound handler ordering matters too: `ctx.writeAndFlush(RequestPacket)` from the Pending handler flows backward toward HEAD through `RequestEncoder`, which encodes `RequestPacket` into a `ByteBuf`.

A connection manager may track states:

~~~text
DISCONNECTED -> CONNECTING -> TLS_HANDSHAKING -> READY -> CLOSING
      ^                                                 |
      +-------------------------------------------------+
~~~

Allow new sends into Pending only when `READY`. If queueing before `READY`, use a separate bounded waiting queue with its own owner cleanup and deadlines.

**A failed connect future does not necessarily imply any Pending entries were registered.** When connect fails, the manager fails Futures sitting in the waiting queue; once a Channel is active and later closes, the Pending handler cleans up already-submitted requests.

### Graceful Shutdown

Recommended sequence:

1. Stop admitting new requests.
2. If draining, await in-flight requests up to a bounded deadline.
3. Close the TCP Channel so `channelInactive()` fails remaining Pending entries.
4. Clean up connect/retry waiting queues owned by the connection manager.
5. Shut down `EventLoopGroup` and worker executors in proper order.

~~~java
// Run from lifecycle thread; NEVER block on an I/O EventLoop.
channel.close().syncUninterruptibly();
clientEventLoopGroup.shutdownGracefully().syncUninterruptibly();
~~~

Never shut down `EventLoopGroup` before closing Channels and expect cleanup callbacks to keep scheduling successfully.

## 18. EmbeddedChannel: Testing Fail-All on Channel Close

`EmbeddedChannel` simulates the pipeline in memory. We can inject `ReplyPacket`s directly into the handler and read outbound `RequestPacket`s without a real server or socket.

The test suite below uses the DTOs and `PendingTcpClientHandler` presented earlier. It is a standalone Java program; in a project, convert it into JUnit tests.

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.concurrent.Future;
import java.nio.channels.ClosedChannelException;

public final class PendingClientCloseCheck {

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static RequestPacket takeRequest(EmbeddedChannel channel) {
        channel.runPendingTasks();
        RequestPacket outbound = channel.readOutbound();
        check(outbound != null, "Expected outbound request");
        return outbound;
    }

    private static void closeFailsAll() {
        PendingTcpClientHandler handler = new PendingTcpClientHandler(8);
        EmbeddedChannel channel = new EmbeddedChannel(handler);

        try {
            Future<ReplyPacket> first = handler.send("A", 10000);
            Future<ReplyPacket> second = handler.send("B", 10000);

            RequestPacket requestA = takeRequest(channel);
            RequestPacket requestB = takeRequest(channel);
            check(requestA.id != requestB.id, "Duplicate request IDs");
            check(handler.pendingCount() == 2, "Expected two Pending");

            channel.close();
            channel.runPendingTasks();

            check(handler.pendingCount() == 0,
                "Close must clear registry");
            check(first.isDone() && !first.isSuccess(),
                "First request should fail");
            check(second.isDone() && !second.isSuccess(),
                "Second request should fail");
            check(first.cause() instanceof ClosedChannelException,
                "Wrong failure type for first");
            check(second.cause() instanceof ClosedChannelException,
                "Wrong failure type for second");

            // Repeated cleanup causes no double completion or leak.
            channel.close();
            channel.runPendingTasks();
            check(handler.pendingCount() == 0,
                "Cleanup must be idempotent");
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    private static void successThenClose() {
        PendingTcpClientHandler handler = new PendingTcpClientHandler(8);
        EmbeddedChannel channel = new EmbeddedChannel(handler);

        try {
            Future<ReplyPacket> first = handler.send("one", 10000);
            Future<ReplyPacket> second = handler.send("two", 10000);

            RequestPacket requestOne = takeRequest(channel);
            takeRequest(channel); // Second request still awaits reply.

            channel.writeInbound(new ReplyPacket(requestOne.id, "OK"));
            channel.runPendingTasks();

            check(first.isSuccess(), "First request should succeed");
            check(handler.pendingCount() == 1,
                "Only second request should be pending");

            channel.close();
            channel.runPendingTasks();

            check(first.isSuccess(),
                "Close must not overwrite completed success");
            check(second.isDone() && !second.isSuccess(),
                "Second request should fail on close");
            check(handler.pendingCount() == 0,
                "No pending after close");
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    private static void cancelThenLateReply() {
        PendingTcpClientHandler handler = new PendingTcpClientHandler(8);
        EmbeddedChannel channel = new EmbeddedChannel(handler);

        try {
            Future<ReplyPacket> result = handler.send("cancel-me", 10000);
            RequestPacket request = takeRequest(channel);

            check(result.cancel(false), "Cancel should succeed");
            channel.runPendingTasks();
            check(handler.pendingCount() == 0,
                "Canceled request still in map");

            // Simulate late reply callback while Channel is still active.
            channel.writeInbound(new ReplyPacket(request.id, "TOO_LATE"));
            channel.runPendingTasks();

            check(result.isCancelled(),
                "Late reply must not complete canceled Promise");
            check(handler.pendingCount() == 0,
                "Late reply must not resurrect Pending");
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        closeFailsAll();
        successThenClose();
        cancelThenLateReply();
        System.out.println("PASS: close / success / cancellation");
    }
}
~~~

### Verified Invariants

| Case | Outcome |
| --- | --- |
| Two requests pending then close | Both fail, map empty |
| One response succeeds before close | Success preserved, remaining waiting request fails |
| Cancel followed by late response | Future stays cancelled, Pending not recreated |
| Close called twice | Cleanup is idempotent |
| Two consecutive requests | Distinct IDs, never cross-completed |

The test uses plain DTOs `RequestPacket` and `ReplyPacket`, requiring no buffer releases. If replaced by `ByteBuf`s in tests, `EmbeddedChannel.readOutbound()` or `readInbound()` transfers ownership to the test, which must release read buffers.

**Limitations:** `EmbeddedChannel` does not fully simulate TCP FIN/RST, kernel send buffers, TLS handshakes, or silent disconnects. Supplement with loopback integration and fault-injection tests.

## 19. Testing Write Failure, Timeout, and Handler Removal

A mock outbound handler failing writes can be placed **toward HEAD** relative to the Pending handler:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;
import java.io.IOException;

final class FailingWriter extends ChannelOutboundHandlerAdapter {
    @Override
    public void write(
            ChannelHandlerContext ctx, Object msg,
            ChannelPromise promise) {

        // Not forwarding message: outbound handler owns release.
        ReferenceCountUtil.release(msg);
        promise.tryFailure(new IOException("synthetic write failure"));
    }
}
~~~

With `new EmbeddedChannel(new FailingWriter(), handler)`, requests travel backward from Pending handler through `FailingWriter`. Verify the request Future fails immediately and the registry drops the entry instead of waiting for timeout.

### Abnormal Paths to Cover

| Scenario | Outcome to Prove |
| --- | --- |
| Write failure before response | Only matching Pending fails, timer cancelled |
| Close before response | All unfinished Pending fail |
| Response before close | Success not overwritten |
| Timeout before response | Late reply ignored |
| Timeout task runs after close | Identity guard prevents double cleanup |
| Caller cancels before register task runs | No Pending added after cancel |
| Caller cancels after write | Pending removed, do not assume server stopped |
| Handler removed | Fail-all even if Channel remains active |
| `exceptionCaught` then `channelInactive` | Never fail/release twice |
| Reconnect after close | Independent fresh registry |
| Late worker callback | Never reuses old Channel |
| Pipeline decoder returns `ByteBufHolder` | Auto-release or valid retained view ensured |
| Pending holds private ByteBuf | Pending's reference released on all paths |
| Channel TLS handshake fails | Pending/queues cleaned by owner |
| `maxInflight` quota | Fail-fast/bounded queue, zero unbounded growth |

For timeout tests, use a test scheduler/virtual clock or `EmbeddedChannel`'s scheduled-task API matching your Netty version. Avoid `Thread.sleep()` inside handlers or EventLoops to "wait for timeouts". Add socket integration tests sending multiple requests and closing the peer midway after partial responses.

## 20. Production Observability and Troubleshooting

When the Pending registry fails to return to 0 after disconnects, rely on metrics rather than inspecting heap dumps alone.

| Metric | Question Answered |
| --- | --- |
| `pending_requests` per Channel | Are any entries lingering after close? |
| `pending_age_ms` | Do entries outlive their deadlines? |
| Success/failure/timeout/cancel counts | Breakdown of terminal outcomes |
| `failed_on_close_total` | How many requests are cleaned up per close? |
| Late/unknown response count | Are replies arriving after timeout/cancel? |
| Connect failure / reconnect count | Is the client flapping nonstop? |
| Write failure / encoder errors | Outbound bugs or transport errors? |
| Outbound pending bytes, `isWritable()` | Is backpressure occurring? |
| EventLoop lag | Are listeners/blocking work delaying cleanup? |
| Direct memory, leak detector | Are retained buffers going unreleased? |

Never place individual request IDs, tokens, or private payloads into high-cardinality metric labels; keep controlled correlation IDs in traces/logs.

### A Diagnostic Procedure

1. Start from a request Promise that remained unfinished after `channelInactive()`.
2. Determine whether that Pending lived in the handler map or the connection manager's waiting queue.
3. Audit every `retain()`, timer creation, callback registration, and ownership transfer.
4. Confirm timers are cancelled and map entries removed **before** completing Promises.
5. Identify which close/exception/handler-removal events fired and whether duplicate cleanup occurred.
6. Correlate write futures, response correlation IDs, timeouts, and connection generations.
7. Use `EmbeddedChannel` to trigger close while multiple Pending entries wait; add real socket tests.
8. Distinguish pooled direct memory kept by the allocator for reuse from genuinely leaked references.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Closing Channel while forgetting app Promises | Callers hang forever | Fail-all Pending in lifecycle handler |
| Failing only the most recent request | Other requests stay stuck | Snapshot and clear entire registry |
| Completing request on `writeFuture` success | False success before reply | Separate write future from reply future |
| Clearing map after calling Promise listeners | Reentrancy sees stale state | Clear map before completion |
| Independent cleanup in `closeFuture` and `channelInactive` | Double release or double completion | Single cleanup owner with guard |
| Sharing map across reconnects | Old callbacks corrupt new requests | Per-channel handler / generation |
| Timeout removing solely by `requestId` | Stale callback deletes newer entry | Compare Pending identity/token |
| Caller cancels yet map keeps entry | Memory/timer leak | Cancellation listener cleans up on EventLoop |
| Using `ConcurrentHashMap` with no state machine | Races across multi-step cleanup | EventLoop confinement or true atomic transitions |
| Re-releasing outbound ByteBuf inside fail-all | Double release / use-after-release | Release only references owned by Pending |
| Returning auto-released ByteBuf via Future | Caller reads freed buffer | Copy or retain with clear ownership |
| Shutting down EventLoop before closing Channel | Cleanup tasks get rejected | Close Channels first, shut down after |
| Assuming disconnect means server didn't run it | Retries duplicate side effects | Idempotency keys / server dedup |
| No timeout | Silent network drops hang Promises forever | Per-request deadlines |
| No `maxInflight` | OOM despite clean close handling | Cap requests, queues, outbound bytes |
| Blocking EventLoop awaiting Promises | Deadlock/lag across all Channels | Async listeners and non-blocking cleanup |

## 22. Applied Exercises

**Scenario:** A Netty TCP client sends 2,000 requests/s, each with a Promise and 3-second deadline. The server slows down; the connection resets with 800 Pending remaining. The connection manager reconnects and may retry certain requests.

1. **Does a Channel reset automatically fail the 800 business Promises?** No. The handler must fail all Pending entries tied to the closed Channel.
2. **Why must `pending.clear()` run before `tryFailure()`?** Future listeners can inspect the registry or start follow-up operations; state cleanup must come first.
3. **Does a request that already succeeded before close get flipped to failed?** No. Its entry already left the map and its Promise already completed.
4. **What must a timeout arriving after close do?** Check identity; if the entry is no longer current, ignore it.
5. **Can a caller cancelling from another thread mutate the HashMap directly?** Not under EventLoop confinement; schedule removal onto the EventLoop.
6. **After reconnecting, should you reuse the old Pending map?** No. Create a fresh registry; higher-level retries follow their own policy.
7. **Why not retry every request failed with `ClosedChannelException`?** The server may have already executed side effects with the reply lost in transit.
8. **Is write future success enough to complete the request Promise?** No. Wait for a reply with a matching correlation ID.
9. **If Pending holds a retained ByteBuf, must it release it on close?** Yes, for the reference Pending owns—never releasing the pipeline's or worker's reference.
10. **What if TCP stays active while the server stops replying?** Per-request timeouts must terminate Pending entries without waiting for `channelInactive`.
11. **What if the outbound buffer is empty yet the pending map is full?** The server may be processing very slowly; a separate `maxInflight` limit is required.
12. **What if a reply arrives after caller cancellation?** Do not re-complete the Promise; drop it and release response data if reference-counted.

### Pre-Production TCP Client Checklist

- [ ] Each Channel/connection generation has its own Pending registry.
- [ ] Request IDs are unique in scope with clear deadlines and correlation.
- [ ] Pending is registered before writing so fast replies are never missed.
- [ ] All Map mutations run on the EventLoop or a proven atomic state machine.
- [ ] Write failures fail the matching Pending; write success is not reply success.
- [ ] Matching responses remove the entry and cancel timers before completing Promises.
- [ ] Caller cancellation also removes entries and cancels deadlines.
- [ ] `channelInactive()` fails all, clears map, and releases owned buffers.
- [ ] `handlerRemoved()` also cleans up if a handler is removed mid-session.
- [ ] Cleanup is idempotent when exceptions, closes, and handler removals overlap.
- [ ] Late timers/callbacks verify identity tokens so new entries are untouched.
- [ ] Outbound ByteBufs and Pending buffers maintain separate owners/references.
- [ ] Connection manager cleans up pre-connect/retry queues outside handlers.
- [ ] In-flight limits, bounded queues, and outbound backpressure are enforced.
- [ ] No blocking on I/O EventLoops inside listeners or cleanup.
- [ ] Graceful shutdown closes Channels before stopping `EventLoopGroup`.
- [ ] Retries enforce idempotency keys and overall deadlines where business logic requires.
- [ ] Tested via `EmbeddedChannel`, fault injection, and real socket/TLS tests.

**Key takeaway:** when a **Channel closes**, waiting requests must reach a terminal outcome—typically `ClosedChannelException` or an equivalent shutdown error. Scope Pending registries per TCP Channel, clear registries and cancel timers before completing Promises, release only application-owned references, and discard late callbacks. This ensures an asynchronous Netty TCP client never hangs Futures, leaks resources, or stalls the EventLoop.

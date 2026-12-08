# Handling Client Disconnects While the Server Is Writing

> **Chapter:** TCP server  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — build asynchronous network clients/servers with Netty, understand EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; manage ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel testing, and avoid blocking the EventLoop.

A client can close its socket at any moment: before the server receives the request, while the server is generating the response, while data sits in the outbound buffer, or right after a write Future reports success. Consequently, a server cannot assume that **a Channel that was active when writing started will still be active when writing finishes**.

In Netty, the right way to handle this coordinates three signals: **Channel lifecycle events**, **each write's `ChannelFuture` outcome**, and **where buffer ownership currently resides**. `channelInactive()` signals that the Channel has closed; the write Future reports whether a Netty-managed write succeeded or failed; and any application-managed queue must be cleaned up by the application itself when the client leaves.

This lesson moves from TCP FIN/RST and half-close to the race condition between checking `isActive()` and writing data, then builds a handler with a bounded queue, backpressure pausing, and proper buffer release when a client closes the connection.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish FIN, RST, half-close, and silent network drops that have not been detected yet.
2. Explain why `channel.isActive()` is only a point-in-time snapshot and does not guarantee the next write will succeed.
3. Monitor the `ChannelFuture` of `write()/writeAndFlush()` and handle write failures asynchronously.
4. Distinguish `channelInactive()`, `exceptionCaught()`, and half-close events.
5. Understand how Netty handles pending writes when a Channel closes.
6. Distinguish a `ByteBuf` already handed off to the outbound pipeline from buffers still sitting in an application-managed queue.
7. Stop producers, cancel pending work, and release queues when a client disconnects.
8. Combine write watermarks, `isWritable()`, and `channelWritabilityChanged()` to bound outbound backlogs.
9. Test cleanup with `EmbeddedChannel` and verify real TCP behavior with integration tests.
10. Design metrics/logs sufficient to distinguish normal client disconnects from write failures and system errors.

## 2. At Which Moments Can a Client Close the Connection?

A response can pass through several stages:

~~~text
Server receives request
    |
    v
Generate response / read data / produce chunks
    |
    v
Submit ByteBuf to outbound pipeline
    |
    v
Netty writes to socket and kernel send buffer
    |
    v
TCP transmits data across the network
    |
    v
Client receives bytes and processes at application layer
~~~

A client can close the connection at any point in this chain. Each point produces different symptoms:

| When client closes | What the server can observe | What the server must do |
| --- | --- | --- |
| Before request arrives | Possibly no child Channel or incomplete request. | Clean up connection state when Channel closes. |
| While server is processing request | `channelInactive()` may arrive while worker is still running. | Request stopping work, discard late results. |
| While response is in application queue | Channel inactive or writes no longer permitted. | Release unhanded-off buffers. |
| After `writeAndFlush()` was called | Write Future may succeed or fail depending on timing/kernel. | Observe Future; do not double-release handed-off buffers. |
| After write Future succeeds | Client may close before client app reads/processes response. | Do not treat write success as business ACK. |
| Silent network loss | Server may not yet know the client vanished. | Use timeouts, heartbeats, or TCP keepalive as needed. |

**No single callback reports every client closure at the exact physical instant the client's socket disappears.** TCP and the OS need time to detect it; once Netty is notified, Channel lifecycle and write Futures reflect the state observable at the server.

## 3. FIN, RST, and Half-Close in TCP

### FIN — Peer Closes Its Sending Side

FIN signals that the peer will send no further bytes in that direction. Because TCP is full-duplex, closing one sending direction does not necessarily mean the reverse direction is immediately closed.

For example, a client calling `shutdownOutput()`:

~~~text
Client -- FIN --> Server
Client <-- response -- Server
~~~

The client has signaled no more new requests, yet can keep reading the response. This is a valid TCP **half-close**.

If the client calls `Socket.close()` completely, the application normally stops reading responses; however, how TCP/OS manifests this and when the server detects it depend on socket state and in-flight data.

### RST — Connection Reset

RST signals the connection was reset. The server may see errors such as `Connection reset`, `Connection reset by peer`, or a corresponding I/O cause. RST usually causes ongoing reads/writes to fail faster than FIN, though exact exception details depend on OS, transport, and timing.

### Network Drop Without FIN/RST

If the client loses power, traffic hits a blackhole, or a route breaks, the server may receive neither FIN nor RST. The Channel may still appear active for some time. In such cases, rely on read timeouts, application-layer heartbeats, or appropriate TCP keepalive.

| Signal | Meaning | Guaranteed immediate detection? |
| --- | --- | --- |
| FIN | Peer closed its sending side. | No; server detects when TCP receives FIN. |
| RST | Connection was reset. | No; RST must reach the server. |
| `channelInactive()` | Netty transitioned Channel to inactive/closed. | Server-side lifecycle event, not exact timestamp of client close. |
| Write Future failure | Netty-managed write operation failed. | Appears only when write failure is detected. |
| Heartbeat/timeout | Application infers peer stopped responding on time. | Depends on deadlines and heartbeat policy. |

### Half-Close in Netty

For TCP socket Channels, `ChannelOption.ALLOW_HALF_CLOSURE` allows the Channel to stay open after the peer closes its sending side. When enabled, the pipeline may receive `ChannelInputShutdownEvent`; after remaining buffered data is read, it may receive `ChannelInputShutdownReadComplete`.

If half-closure is not enabled, remote input shutdown normally closes the Channel per default transport behavior. If enabled, the application must decide whether writing responses is still permitted and when to close the Channel completely. Never leave half-closed connections open indefinitely.

Example child option configuration:

~~~java
ServerBootstrap bootstrap = new ServerBootstrap()
    .childOption(ChannelOption.ALLOW_HALF_CLOSURE, true);
~~~

Enable this only when the protocol requires request/response flows where the client closes its write side while still awaiting the response. When a client closes completely and stops reading, half-close will not magically deliver responses to the client application.

## 4. Why Does isActive() Not Guarantee a Write Will Succeed?

The following pattern is unsafe:

~~~java
if (ctx.channel().isActive()) {
    ctx.writeAndFlush(response);
}
~~~

Between checking `isActive()` and calling write, the peer can close the connection; the EventLoop may also process a close event before the write is flushed. Conversely, the Channel may remain active when the server has not yet detected that the peer vanished.

`isActive()` is useful to **skip obviously pointless work**, not as an atomic check paired with write. Issue writes along the normal flow and observe the `ChannelFuture`:

~~~java
ChannelFuture writeFuture = ctx.writeAndFlush(response);
writeFuture.addListener(future -> {
    if (future.isSuccess()) {
        // Netty completed the write per transport contract.
    } else {
        Throwable cause = future.cause();
        // Record metrics/logs and apply error policy.
    }
});
~~~

The write Future is the most reliable outcome for that **specific write operation** tracked by Netty. It does not prove the peer read the bytes, parsed the request, or committed business data.

## 5. Write Success Is Not an Application ACK

When `writeAndFlush()` reports success, Netty has finished writing per the Channel/transport contract. For TCP, this generally corresponds to bytes being accepted by the local/kernel send path, not confirmation from client-side code.

Example:

1. Server writes `PAYMENT_OK\n`.
2. Write Future succeeds because data passed into the local send path.
3. Client resets the connection before the client app reads that line.
4. Server cannot conclude the client received and displayed `PAYMENT_OK`.

If business logic needs confirmation that the client processed a response, the protocol needs its own ACK/correlation ID:

~~~text
Server -> Client: RESULT requestId=42 status=OK
Client -> Server: ACK requestId=42
~~~

ACKs also require timeouts, retries, and idempotency policies. Do not use `ChannelFuture.isSuccess()` in place of a business-level ACK.

## 6. Write Future Failures: Handling at the Exact Write Operation

Every `write()` or `writeAndFlush()` returns a `ChannelFuture`. If the Channel closes while messages are pending, corresponding Futures may fail with causes such as:

- `ClosedChannelException` when the Channel is already closed.
- `IOException` or transport-specific exceptions when the socket cannot write.
- `Connection reset` / `Broken pipe` depending on OS, TCP state, and detection timing.

Do not depend on exact exception message strings across operating systems. Rely on `future.isSuccess()` and `future.cause()`, record the error category and Channel state, and apply your policy.

`ChannelOption.AUTO_CLOSE` defaults to `true` in Netty 4.2: the Channel closes automatically when a write failure occurs. If an application explicitly disables this option, it must decide itself whether the Channel can continue or must close after write failures. Regardless of default, listeners are still needed to record Future failures and clean up application-owned state/queues.

~~~java
ChannelFuture write = ctx.writeAndFlush(response);
write.addListener(future -> {
    if (!future.isSuccess()) {
        Throwable cause = future.cause();
        metrics.incrementWriteFailure();
        logger.debug("Write failed for {}: {}",
            future.channel().id(), cause.toString());
        future.channel().close();
    }
});
~~~

`metrics` and `logger` are application components. This example chooses to close the Channel on write failure; real systems can classify errors, tone down logs for routine disconnects, and alert only on anomalies. Do not log full stack traces at ERROR level for every client socket closure, as disconnects can be normal behavior.

**One write Future per write:** if the server sends 10 chunks, track all 10 Futures or aggregate completion across the response. One succeeding Future does not substitute for the outcomes of other writes.

## 7. Which ByteBufs Does Netty Clean Up, and Which Must the Application Clean Up?

This is the most important ownership boundary when a client closes mid-write:

~~~text
Application allocates ByteBuf
       |
       v
Application's own queue
       |  ownership: application
       |
       +-- client closes / request canceled / queue drops
       |       |
       |       +--> application releases unhanded-off buffers
       |
       +-- ctx.writeAndFlush(buf)
               |
               v
         Outbound pipeline / ChannelOutboundBuffer
               |  ownership: Netty
               |
               +-- write succeeds → Netty releases per lifecycle
               |
               +-- Channel closes / write fails → Netty handles pending
                   messages and completes corresponding Promises
~~~

When calling `ctx.writeAndFlush(buf)`, the application transfers that reference to the outbound pipeline. After handoff:

- Do not call `buf.release()` inside the write listener, even if the Future fails.
- Do not keep or mutate the buffer handed over to Netty.
- If a separate copy is needed for audit/retry, copy or retain **before** handoff and manage that separate reference.
- Buffers still inside an application-managed queue remain the application's responsibility; they must be released on client close, handler removal, queue overflow, or task cancellation.

Netty manages messages already accepted into the outbound buffer, even if the Channel closes before writing finishes. The application must never re-release a handed-off reference just because it received `channelInactive()` or a write failure; doing so causes double-releases.

`ChannelOutboundBuffer` is an internal transport structure holding pending outbound writes. Applications should use `ChannelFuture`, `Channel.isWritable()`, and lifecycle handlers, never manipulating this internal structure directly.

## 8. channelInactive and exceptionCaught Have Different Roles

`channelInactive()` is the lifecycle event reporting that the Channel has transitioned to inactive. This is the right place to clean up **connection-scoped state**:

- Mark the producer so no more responses are generated.
- Cancel workers/tasks that can still be stopped.
- Release ByteBufs remaining in application queues.
- Clear request registries, timers, and correlation state belonging to the Channel.
- Record metrics for closed connections and dropped buffers/requests.

`exceptionCaught()` receives exceptions propagated through the pipeline to the handler. Exceptions may occur before the Channel becomes inactive; handlers need to classify errors, close the Channel per policy, and clean up state. Not every disconnect necessarily passes through a business-meaningful exception callback.

~~~java
@Override
public void channelInactive(ChannelHandlerContext ctx) {
    stopProducing();
    releaseApplicationQueue();
    ctx.fireChannelInactive();
}

@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    recordFailure(cause);
    stopProducing();
    releaseApplicationQueue();
    ctx.close();
}
~~~

`stopProducing()`, `releaseApplicationQueue()`, and `recordFailure()` are application logic. In real handlers, cleanup should be idempotent because multiple termination paths can request stopping concurrently. With `SimpleChannelInboundHandler`, do not confuse auto-release of inbound messages with a handler-allocated ByteBuf queue.

## 9. Half-Close Events and Deciding Whether to Keep Writing

When `ALLOW_HALF_CLOSURE=true` is configured, a peer can send FIN on its sending side while keeping its receiving side open for responses. In that case, `channelInactive()` may not occur immediately upon input shutdown; the pipeline may receive `ChannelInputShutdownEvent`.

Example handling the event:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.socket.ChannelInputShutdownEvent;

@Override
public void userEventTriggered(ChannelHandlerContext ctx, Object event) {
    if (event == ChannelInputShutdownEvent.INSTANCE) {
        // Peer closed its sending side.
        // Can stop parsing new requests and finish the final response.
        finishRequestSide(ctx);
        return;
    }
    ctx.fireUserEventTriggered(event);
}
~~~

`finishRequestSide(ctx)` is application logic. It can finish the final response if the protocol permits, then close the Channel once outbound responses complete or the deadline expires. Do not keep waiting for new requests from a peer that sent FIN.

If half-closure is disabled, remote input shutdown normally closes the Channel and `channelInactive()` cleans up the connection. When a client closes completely, the server should not keep the socket open just to attempt further writes.

## 10. Race Condition: Write, Close, and Callbacks

Three events can occur close together:

1. Producer prepares a response.
2. Client closes the connection.
3. EventLoop receives the close/error event and invokes `channelInactive()`.
4. Producer still attempts to send the response.
5. Write Future fails—or succeeds if the data was already accepted before close was detected.

~~~mermaid
sequenceDiagram
    participant Worker as Response producer
    participant Loop as Netty EventLoop
    participant Client
    Worker->>Loop: submit response
    Client->>Loop: OS reports FIN/RST
    Loop->>Loop: channelInactive / close
    Loop->>Loop: process write if still pending
    Loop-->>Worker: write Future completes/fails
    Note over Worker,Loop: Do not rely on isActive() snapshot
~~~

### Rules to Reduce Races

- Mutate a Channel's state on that Channel's EventLoop whenever possible.
- Workers should produce independent data (e.g., `byte[]`), then post results back to `ctx.executor()`.
- On the EventLoop, check state and Channel active before **starting handoff**; still handle write Future failures.
- `channelInactive()` marks stopped, cancels producers, and releases unhanded-off queues.
- Write listeners do not release handed-off messages; Netty owns those references.
- Never wait on workers with `sync()/get()` inside the EventLoop.

`isActive()` is a useful check to drop late work, yet **cannot lock the remote peer**. Final outcomes must still be determined by write Futures and protocol ACKs if business confirmation is required.

## 11. Example Handler: Bounded Queue and Cleanup on Client Close

The handler below illustrates a multi-chunk response. The application queue holds at most 8 buffers; the handler only hands buffers off outbound while the Channel is active and writable. When the Channel closes, it releases the unhanded-off portion of the queue. Buffers already passed to `writeAndFlush()` belong to the outbound pipeline and are never released again by the handler.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.ChannelInputShutdownEvent;

import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.Queue;

final class BoundedChunkWriter extends SimpleChannelInboundHandler<String> {
    private static final int MAX_CHUNKS = 8;

    // Access this queue/state only on the Channel's EventLoop.
    private final Queue<ByteBuf> pending = new ArrayDeque<>();
    private boolean closed;
    private boolean responseInProgress;
    private boolean inputShutdown;
    private int writesInFlight;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        if (closed || inputShutdown || !ctx.channel().isActive()) {
            return;
        }
        // Demo permits only one response at a time on a connection.
        if (responseInProgress) {
            ctx.close();
            return;
        }

        responseInProgress = true;
        for (int i = 0; i < MAX_CHUNKS; i++) {
            ByteBuf chunk = ctx.alloc().buffer();
            try {
                chunk.writeCharSequence(
                    request + ":chunk-" + i + "\n",
                    StandardCharsets.UTF_8);
                pending.add(chunk); // App retains ownership until write.
            } catch (RuntimeException | Error failure) {
                chunk.release();
                releasePending();
                responseInProgress = false;
                throw failure;
            }
        }
        drain(ctx);
    }

    private void drain(ChannelHandlerContext ctx) {
        if (closed) {
            return;
        }
        if (!ctx.channel().isActive()) {
            stopAndReleasePending();
            return;
        }

        while (!closed && ctx.channel().isActive()
                && ctx.channel().isWritable()) {
            ByteBuf next = pending.poll();
            if (next == null) {
                finishResponseIfDrained(ctx);
                return;
            }

            writesInFlight++;
            ChannelFuture write = ctx.writeAndFlush(next);
            write.addListener(future -> {
                writesInFlight--;
                if (!future.isSuccess()) {
                    // next is already handed off; do not release next here.
                    stopAndReleasePending();
                    ctx.close();
                    return;
                }
                finishResponseIfDrained(ctx);
            });
        }
        // Channel became unwritable: keep remainder in bounded app queue.
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) {
        if (ctx.channel().isWritable()) {
            drain(ctx);
        }
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        stopAndReleasePending();
        ctx.fireChannelInactive();
    }

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object event) {
        if (event == ChannelInputShutdownEvent.INSTANCE) {
            inputShutdown = true;
            finishResponseIfDrained(ctx);
            return;
        }
        ctx.fireUserEventTriggered(event);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        stopAndReleasePending();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        stopAndReleasePending();
        ctx.close();
    }

    private void stopAndReleasePending() {
        closed = true;
        responseInProgress = false;
        releasePending();
    }

    private void finishResponseIfDrained(ChannelHandlerContext ctx) {
        if (pending.isEmpty() && writesInFlight == 0) {
            responseInProgress = false;
            if (inputShutdown && ctx.channel().isActive()) {
                ctx.close(); // Final response sent after half-close.
            }
        }
    }

    private void releasePending() {
        ByteBuf buffer;
        while ((buffer = pending.poll()) != null) {
            buffer.release(); // Release only unhanded-off buffers.
        }
    }

    int pendingChunkCount() {
        return pending.size();
    }
}
~~~

### Why Does This Handler Handle Disconnects Correctly?

1. `pending` holds only buffers still owned by the handler. Upon polling a buffer and calling `ctx.writeAndFlush(next)`, ownership moves to Netty.
2. If the Channel becomes unwritable, the `drain` loop stops and keeps remaining buffers in the bounded queue.
3. When the client closes, `channelInactive()` invokes `stopAndReleasePending()` to release the unsent queue portion.
4. If any write Future fails, the handler stops the producer, cleans up the remaining queue, and closes the Channel.
5. The write listener **does not release `next`** because that buffer was handed off. Netty manages accepted buffers even when the Channel closes while writes are pending.
6. `writesInFlight` prevents the handler from treating the response as done just because the queue emptied while the last write Future is still pending.

This is a demo handler for **one simple response, one request at a time**. If the client sends a second request before the first finishes, the handler closes the connection to maintain clear bounds. Production can use request IDs and per-response queues, but must enforce a cap on total pending bytes.

**Important limitation:** the queue bounds only buffers still on the application side. Once the handler hands off multiple buffers, outbound pending bytes can still climb up to the write watermark; therefore, limit chunk size, total response size, and concurrent responses.

## 12. Configuring Write Watermarks and Reacting to Backpressure

Netty tracks pending outbound bytes on a Channel. Exceeding the high watermark can transition the Channel to `isWritable()==false`; dropping below the low watermark makes it writable again and fires `channelWritabilityChanged()`.

~~~java
ServerBootstrap bootstrap = new ServerBootstrap()
    .childOption(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(16 * 1024, 32 * 1024));
~~~

The example sets a 16 KiB low watermark and 32 KiB high watermark. These are illustrative values; size them based on throughput, chunk size, connection count, and memory budget.

Combine this configuration with the pipeline handler:

~~~java
ServerBootstrap bootstrap = new ServerBootstrap()
    .childOption(ChannelOption.ALLOW_HALF_CLOSURE, true)
    .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(16 * 1024, 32 * 1024))
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline()
                .addLast(new LineBasedFrameDecoder(8192))
                .addLast(new StringDecoder(StandardCharsets.UTF_8))
                .addLast(new BoundedChunkWriter());
        }
    });
~~~

This covers the child pipeline configuration; the server still needs boss/worker groups, Channel class, and bind as shown in the basic TCP server lesson. With half-closure enabled, `BoundedChunkWriter` receives `ChannelInputShutdownEvent`, stops accepting new requests, and closes the Channel after the final response drains all write Futures. If the protocol does not need half-close, omit that child option and let remote input shutdown close the Channel by default.

| State | Producer action |
| --- | --- |
| `channel.isWritable()==true` | Can drain more from queue within bounds. |
| `channel.isWritable()==false` | Pause submitting new buffers; keep queue bounded or stop generating responses. |
| `channelWritabilityChanged()` reports writable | Resume draining remaining queued items. |
| Channel inactive | Stop producer and release unhanded-off queue. |
| `ChannelInputShutdownEvent` | Peer closed sending side; finish final response if half-close is enabled. |
| Application queue hits cap | Reject request, slow down producer, or close Channel per protocol; release dropped buffers. |

**Watermarks are not a hard memory cap.** A drain loop can hand off several writes before unwritable status is observed; custom queues, TLS buffers, decoder cumulation, and worker payloads also sit outside outbound watermark accounting. Bound both application queues and concurrent responses.

## 13. Asynchronous Workers: Stopping Computation and Dropping Late Results

If building a response requires database queries, file reads, or heavy compute, do not run that work on the EventLoop. When a client closes mid-flight:

1. `channelInactive()` marks the connection as stopped.
2. Cancel the worker Future if the task is still cancelable.
3. Workers should check interruption/cancellation tokens at safe points.
4. If the worker still finishes, it posts raw data back to the EventLoop; the EventLoop checks Channel active before allocating and handing off a `ByteBuf`.
5. If the EventLoop has shut down and rejects the callback, intermediate data should be a non-reference-counted Java object so no ByteBuf cleanup is needed.

Condensed coordination pattern:

~~~java
final class AsyncResponseHandler extends SimpleChannelInboundHandler<String> {
    private final ExecutorService workers; // Bounded executor owned by the service.
    private Future<?> currentTask;
    private boolean closed; // Read/write only on the Channel's EventLoop.
    private boolean taskInProgress;

    AsyncResponseHandler(ExecutorService workers) {
        this.workers = workers;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        if (closed) return;
        if (taskInProgress) {
            ctx.close(); // Demo handles only one request at a time.
            return;
        }
        taskInProgress = true;
        try {
            currentTask = workers.submit(() -> {
                byte[] result;
                try {
                    result = computeResponse(request); // Worker code.
                } catch (RuntimeException failure) {
                    postFailure(ctx, failure);
                    return;
                }

                try {
                    ctx.executor().execute(() -> {
                        taskInProgress = false;
                        if (closed || !ctx.channel().isActive()) {
                            return; // Result arrived late: do not allocate ByteBuf.
                        }
                        ByteBuf response = ctx.alloc().buffer(result.length);
                        try {
                            response.writeBytes(result);
                        } catch (RuntimeException | Error prepareFailure) {
                            response.release(); // Not yet handed off outbound.
                            throw prepareFailure;
                        }
                        ctx.writeAndFlush(response).addListener(f -> {
                            if (!f.isSuccess()) ctx.close();
                        });
                    });
                } catch (RejectedExecutionException shuttingDown) {
                    // result is byte[]; no ByteBuf reference to release.
                }
            });
        } catch (RejectedExecutionException overloaded) {
            taskInProgress = false;
            ctx.close(); // Or return BUSY per protocol.
        }
    }

    private void postFailure(ChannelHandlerContext ctx, RuntimeException failure) {
        try {
            ctx.executor().execute(() -> {
                taskInProgress = false;
                if (!closed && ctx.channel().isActive()) {
                    ctx.fireExceptionCaught(failure);
                }
            });
        } catch (RejectedExecutionException shuttingDown) {
            // EventLoop already stopped.
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        closed = true;
        taskInProgress = false;
        Future<?> task = currentTask;
        if (task != null) task.cancel(true);
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        closed = true;
        taskInProgress = false;
        Future<?> task = currentTask;
        if (task != null) task.cancel(true);
    }

    private static byte[] computeResponse(String request) {
        // Placeholder for application CPU/I/O work.
        return ("OK:" + request + "\n").getBytes(StandardCharsets.UTF_8);
    }
}
~~~

This example is a coordination skeleton: add imports for `ByteBuf`, `ChannelHandlerContext`, `SimpleChannelInboundHandler`, `ExecutorService`, `Future`, `RejectedExecutionException`, and `StandardCharsets` when integrating. `computeResponse()` must enforce timeouts for blocking APIs and cooperate with interruption if early stopping is desired.

**There is no guarantee `cancel(true)` stops work immediately.** Tasks may be running inside libraries that ignore interrupts or may have already committed side effects. For safe retries, use idempotency keys/correlation IDs. This pattern intentionally keeps `byte[]` rather than `ByteBuf` in the worker; if workers must hold reference-counted buffers, dedicated cleanup is required even when tasks are canceled before starting.

`handlerRemoved()` also cancels the task because a handler can be removed from the pipeline while the Channel stays active. Once removed, worker callbacks must not continue writing via the stale handler context.

## 14. Queue Cleanup: Do Not Release Already-Handed-Off Buffers

Two lists are often confused:

| Where is the buffer? | Owner | Action on client close |
| --- | --- | --- |
| Handler's `ArrayDeque<ByteBuf>`, not yet written | Handler/application | Poll each buffer and `release()`. |
| Worker/application queue not yet submitted to Channel | Application/task owner | Cancel tasks and release each retained buffer. |
| Already passed to `ctx.writeAndFlush(buf)` | Outbound pipeline/Netty | Do not release again; observe Future. |
| `ByteBuf` additionally retained for audit or retry | Application holding extra reference | Release extra reference per audit/retry lifecycle. |
| `ByteBuf` inside decoder cumulation | Decoder/framework | Do not manually release decoder internal buffers. |

A common mistake is writing:

~~~java
@Override
public void channelInactive(ChannelHandlerContext ctx) {
    for (ByteBuf buf : allResponses) {
        buf.release(); // WRONG if the list still contains already-written buffers.
    }
}
~~~

If `allResponses` still holds Java references to buffers already handed to Netty, this loop releases references the handler no longer owns. Remove a buffer from the application queue **at the exact handoff point**; only unsent queues should be cleaned up in `channelInactive()`.

If you want to track pending writes, store Futures/separate metadata—never keep the same `ByteBuf` as if the application still owned it. Future listeners can update metrics/request state, but must not release handed-off outbound messages.

## 15. Does Write Failure Automatically Call exceptionCaught?

Do not rely on `exceptionCaught()` to observe all write errors. A write Future can fail and deliver `cause()` to its listener without following the same propagation path as exceptions thrown during `channelRead()`.

Therefore, for every important write:

- Attach a listener to inspect `isSuccess()`/`cause()`.
- Record write failure metrics and classify disconnects.
- Close the Channel if the protocol cannot proceed.
- Clean up your own application queues.
- Never await Futures synchronously on the EventLoop.

`exceptionCaught()` remains necessary for pipeline/read/decode errors or exceptions thrown by handlers. Both mechanisms complement each other; neither replaces the other.

## 16. EmbeddedChannel: Testing Remaining Queue Release on Close

You can force the Channel to become unwritable via low write watermarks, causing the handler to keep some chunks in the application queue. Then close the Channel and verify the queue is cleared:

~~~java
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.embedded.EmbeddedChannel;

public final class DisconnectQueueTest {
    public static void main(String[] args) {
        BoundedChunkWriter handler = new BoundedChunkWriter();
        EmbeddedChannel channel = new EmbeddedChannel(handler);
        try {
            // Very low watermarks so drain pauses after initial writes.
            channel.config().setWriteBufferWaterMark(
                new WriteBufferWaterMark(0, 1));

            channel.writeInbound("REPORT");
            if (handler.pendingChunkCount() == 0) {
                throw new AssertionError(
                    "Test requires chunks remaining in application queue");
            }

            channel.close(); // Triggers channelInactive.
            if (handler.pendingChunkCount() != 0) {
                throw new AssertionError(
                    "Application queue must be released when Channel closes");
            }
        } finally {
            channel.finishAndReleaseAll();
        }
        System.out.println("Disconnect queue cleanup: PASS");
    }
}
~~~

`finishAndReleaseAll()` cleans up outbound messages remaining in EmbeddedChannel's internal queues. Buffers already transferred by the handler to the outbound pipeline belong to Netty; buffers left in the `pending` queue are released by the handler during `channelInactive()`.

**Limitation:** this test verifies handler lifecycle and ownership. It does not simulate real TCP FIN/RST, kernel send buffers, retransmissions, or `Broken pipe` errors on a specific OS.

## 17. EmbeddedChannel: Simulating Rejected Writes

You can add a test-only outbound handler that rejects writes to verify the handler handles write Future failures and cleans up the rest of the queue:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;
import java.io.IOException;

final class RejectWrites extends ChannelOutboundHandlerAdapter {
    @Override
    public void write(ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
        ReferenceCountUtil.release(msg); // This handler rejects and cleans up.
        promise.tryFailure(new IOException("Simulated peer disconnect"));
    }
}
~~~

Place `RejectWrites` **before** `BoundedChunkWriter` in the pipeline so outbound events from the writer pass through the rejecting handler on their way toward HEAD. Because the rejecting handler does not forward the message, it owns the message and must release it and fail the Promise. `BoundedChunkWriter`'s listener will observe the failure, clear the remaining queue, and close the Channel.

This test verifies pipeline-level reaction to write failures. It does not prove real Netty transports emit the exact same exception class or at the exact same timing when a remote peer closes.

~~~java
import io.netty.channel.embedded.EmbeddedChannel;

public final class RejectedWriteCleanupTest {
    public static void main(String[] args) {
        BoundedChunkWriter writer = new BoundedChunkWriter();
        EmbeddedChannel channel = new EmbeddedChannel(
            new RejectWrites(), writer);
        try {
            channel.writeInbound("REPORT");
            channel.runPendingTasks();
            if (writer.pendingChunkCount() != 0) {
                throw new AssertionError(
                    "Write failure must clean up remaining queue");
            }
            if (channel.isActive()) {
                throw new AssertionError(
                    "Handler policy must close Channel after write failure");
            }
        } finally {
            channel.finishAndReleaseAll();
        }
        System.out.println("Rejected write cleanup: PASS");
    }
}
~~~

## 18. Integration Tests with Real TCP Sockets

`EmbeddedChannel` tests pipeline logic, yet only a TCP integration test observes real FIN/RST and OS socket errors. Two useful scenarios:

### Scenario A — Intentional Half-Close

Client sends a request, calls `shutdownOutput()` to send FIN on the sending side, and still reads the response:

~~~java
try (Socket client = new Socket("127.0.0.1", port)) {
    client.setSoTimeout(3000);
    client.getOutputStream().write("REPORT\n".getBytes(StandardCharsets.UTF_8));
    client.getOutputStream().flush();
    client.shutdownOutput();

    // Server -> client direction can still be read after half-close.
    byte[] response = client.getInputStream().readAllBytes();
    System.out.println(new String(response, StandardCharsets.UTF_8));
}
~~~

This scenario only works as designed if the server enables half-closure and finishes the response after input shutdown; if the server uses the default behavior of closing the Channel on remote input shutdown, the client will not receive the response. In real tests, bound read duration to prevent hangs.

### Scenario B — Client Closes Completely or Resets

Client sends a request triggering a large response and then closes the socket immediately:

~~~java
Socket client = new Socket("127.0.0.1", port);
client.getOutputStream().write("LARGE_REPORT\n".getBytes(StandardCharsets.UTF_8));
client.getOutputStream().flush();
client.setSoLinger(true, 0); // Requests RST on close; OS-dependent.
client.close();
~~~

`SO_LINGER(true, 0)` typically requests a TCP reset instead of a graceful close, though exact behavior depends on the OS and socket state. This is a best-effort test setup, not a guarantee that the server always receives the exact same exception.

In integration tests:

1. Enable metrics for write success/failure counts and `channelInactive` counts.
2. Produce a sufficiently large response or send many chunks to increase the chance of pending writes.
3. Close the client before reading the entire response.
4. Wait with a deadline for the server to observe disconnect/write failure.
5. Verify the application queue returns to 0, workers/tasks stop or finish, and there are no ByteBuf leaks.
6. Repeat many times under load to catch races; one passing run does not prove all timings are covered.

Do not assert that an RST test must always throw `Broken pipe`. Linux, Windows, macOS, and kernel versions may report different errors or detect failure only on the subsequent write.

## 19. Logging and Metrics When Clients Disconnect Mid-Write

Clients closing connections is a normal event in networked systems. Logging every disconnect as ERROR with a full stack trace inflates log volume without aiding diagnostics.

Useful metrics:

| Metric | Meaning |
| --- | --- |
| Active child Channels | Number of connections currently served by the server. |
| Channel inactive count | Number of connections closed over time. |
| Write success/failure count | Outcomes of Netty-managed outbound writes. |
| Write failure cause class | Cause groups such as closed channel or I/O error. |
| Pending application queue bytes/chunks | Data still owned by the application, not yet handed off. |
| Outbound pending bytes / writable state | Write pressure in the Channel outbound buffer. |
| Worker tasks cancelled / still running after close | Work continuing after the peer departed. |
| Response abandoned bytes | Volume of responses dropped due to disconnect. |
| Disconnect-to-cleanup duration | Time from Channel inactive until state/queues are cleared. |

### Log Level Classification

- **DEBUG/INFO:** normal client close, peer reset, client timeout, or expected user cancellation.
- **WARN:** unusual spike in write failures, many clients resetting simultaneously, sustained queue drops.
- **ERROR:** system errors such as allocator failures, violated ownership invariants, configuration errors, or unexpected exceptions.

Do not put sensitive payloads, tokens, or personal data into logs merely to identify a client disconnect. Channel ID, privacy-compliant remote address, request ID, and exception class are enough for most cases.

## 20. Common Pitfalls and Remedies

| Symptom | Cause | Remedy |
| --- | --- | --- |
| `isActive()==true` yet write still fails | Peer closed after check or OS has not reported status yet. | Handle write Future; never treat `isActive` as a guarantee. |
| `writeFuture.isSuccess()` yet client never processed response | Write success is not an application ACK. | Add ACK/correlation ID when business confirmation is needed. |
| `ClosedChannelException` on write | Channel closed before or during write. | Stop producer, clear unhanded-off queue. |
| `Connection reset` or `Broken pipe` | Peer reset/closed and socket layer detected it. | Classify disconnect; do not rely on exact exception string. |
| ByteBuf leak after disconnect | Buffers remained in application queue or worker closures. | Clean queues in `channelInactive`, `handlerRemoved`, cancel, and rejection paths. |
| Double-release after write failure | Listener released a buffer already handed to Netty. | Never release messages in write listeners; outbound pipeline owns them. |
| Queue keeps growing on slow-reading client | Producer ignores writability or queue is unbounded. | Pause drain when unwritable, bound queues and concurrent responses. |
| Worker keeps running after client close | Task not canceled or task ignores interruption. | `cancel(true)`, tokens, timeouts, and interruption checks. |
| Worker posts result after Channel close | Callback enqueued around close timing. | Check state and `isActive()` on EventLoop before creating/writing buffer. |
| Half-close treated as full disconnect | `ALLOW_HALF_CLOSURE` disabled or input shutdown event unhandled. | Choose explicit semantics; enable half-close only if protocol needs it. |
| Closing Channel drops final response | Closed before write completed or client closed its receive side. | Use response completion/deadline policies; do not expect sending after full close. |
| `channelInactive` missing when network cable unplugged | TCP has not detected silent link loss. | Timeouts, heartbeats, or keepalive as required. |
| ERROR logs spike when users close tabs | Normal disconnects treated as system errors. | Lower log level and track metrics by cause. |
| Queue cleanup runs only in task `finally` | Task canceled before starting so `finally` never runs. | Clean up queued tasks at queue management layer; do not rely solely on task body. |

## 21. Practical Exercises

1. **Write after close:** create an `EmbeddedChannel`, close the Channel, then call write. Observe the Future and `cause()`; do not assume the same exception across all transports.
2. **Queue cleanup:** run `DisconnectQueueTest`, verify `pendingChunkCount()` drops to 0 after `channelInactive()`.
3. **Write rejection:** run `RejectedWriteCleanupTest`, verify the handler observes Future failure, clears the queue, and closes the Channel.
4. **Ownership:** deliberately modify code to release the buffer in the write listener; observe double-release/leak detector errors, then restore the proper contract.
5. **Backpressure:** lower `WRITE_BUFFER_WATER_MARK`, send many chunks, and verify draining pauses when Channel becomes unwritable and resumes when writable.
6. **FIN half-close:** write a client that sends a request then calls `shutdownOutput()`, reading the response; test with `ALLOW_HALF_CLOSURE` enabled and disabled.
7. **RST:** try `setSoLinger(true,0)` after sending a large request; observe write Futures, `channelInactive`, and exception causes on your OS.
8. **Worker cancel:** offload multi-step work, close the client mid-flight, verify cancellation tokens/interruption are observed and no late response ByteBuf is allocated.
9. **Late result:** make a worker complete right around the close event; verify the callback back on the EventLoop drops the result if the Channel is already inactive.
10. **Queue limit:** send requests faster than write capacity; cap total pending bytes and verify BUSY/drop/close policy.
11. **Metrics:** record write failures, disconnects, queue bytes, and cleanup latency; separate routine client resets from server errors.
12. **TLS:** close a client mid-large TLS response; track write Futures and clean up both application queues and pending TLS writes.

## 22. Self-Assessment Questions

1. **Does `channel.isActive()` guarantee the next write succeeds?** No; state can change immediately after checking.
2. **Does a succeeding write Future prove the client read the response?** No; an application ACK is needed if business confirmation is required.
3. **Does FIN always close both TCP directions immediately?** No; FIN closes the peer's sending side; TCP supports half-close.
4. **How does RST usually manifest?** A reset/I/O error on read or write; exact exception depends on OS and timing.
5. **What should `channelInactive()` clean up?** Connection state, producers/tasks, and buffers remaining in application-owned queues.
6. **After `ctx.writeAndFlush(buf)`, should `buf` be released in `channelInactive()`?** No; the handed-off reference belongs to the outbound pipeline.
7. **How does Netty handle pending outbound messages when a Channel closes?** The outbound buffer completes/fails corresponding Promises and cleans up messages it owns.
8. **If buffers remain in an application queue when the Channel closes, who releases them?** The application/handler owning the queue.
9. **Does write failure always invoke `exceptionCaught()`?** Do not rely on it; observe a dedicated Future listener.
10. **Are watermarks a hard cap on total connection memory?** No; application queues, TLS, decoders, and worker payloads sit outside watermarks.
11. **When should `ALLOW_HALF_CLOSURE` be used?** When the protocol requires the peer to close its sending side while still reading responses from the server.
12. **Does `cancel(true)` stop a worker immediately?** No; tasks and libraries must cooperate with interruption/cancellation.
13. **Why should workers build `byte[]` and post back to the EventLoop?** To avoid holding ByteBufs across cancellation/queues and only allocate buffers if the Channel is still usable.
14. **Why are bounded queues needed?** Slow-reading clients or disconnects can cause responses to pile up and consume unbounded memory.
15. **How do you know a client processed a response?** Protocol ACK/correlation ID, not the write Future.

**Completion criteria:** You can handle disconnects mid-write, observe write Futures, distinguish FIN/RST/half-close, clean up application queues without double-releasing handed-off buffers, stop workers, honor backpressure, and write tests proving cleanup on Channel close or rejected writes.

## 23. Official References

- [Netty 4.2 — `Channel`](https://netty.io/4.2/api/io/netty/channel/Channel.html): active, writable, close state, and lifecycle.
- [Netty 4.2 — `ChannelFuture`](https://netty.io/4.2/api/io/netty/channel/ChannelFuture.html): asynchronous results of bind, write, and close.
- [Netty 4.2 — `ChannelOutboundBuffer`](https://netty.io/4.2/api/io/netty/channel/ChannelOutboundBuffer.html): managing pending outbound messages and write state.
- [Netty 4.2 — `ChannelOption`](https://netty.io/4.2/api/io/netty/channel/ChannelOption.html): `ALLOW_HALF_CLOSURE`, write buffer watermarks, and socket options.
- [Netty 4.2 — `DuplexChannelConfig`](https://netty.io/4.2/api/io/netty/channel/socket/DuplexChannelConfig.html): semantics of half-closure and `AUTO_CLOSE` on write failure.
- [Netty 4.2 — `SocketChannelConfig`](https://netty.io/4.2/api/io/netty/channel/socket/SocketChannelConfig.html): TCP socket configuration per child Channel.
- [Netty 4.2 — `ChannelInputShutdownEvent`](https://netty.io/4.2/api/io/netty/channel/socket/ChannelInputShutdownEvent.html): input-side shutdown event when using half-closure.
- [Netty 4.2 — `ChannelInputShutdownReadComplete`](https://netty.io/4.2/api/io/netty/channel/socket/ChannelInputShutdownReadComplete.html): notification after reading remaining inbound data following input shutdown.
- [Netty 4.2 — `ChannelHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelHandler.html) and [`ChannelHandlerContext`](https://netty.io/4.2/api/io/netty/channel/ChannelHandlerContext.html): lifecycle callbacks, writes, and event propagation.
- [Netty 4.2 — `ByteBuf`](https://netty.io/4.2/api/io/netty/buffer/ByteBuf.html) and [`ReferenceCounted`](https://netty.io/4.2/api/io/netty/util/ReferenceCounted.html): ownership, retain, and release.
- [Netty 4.2 — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html): testing pipelines and cleanup in memory.

> **Remember:** When a client closes mid-write, let the **write Future** report the write outcome, use **`channelInactive()`** to clean up connection state, and release **only those ByteBufs the application still owns**. Buffers already handed off to the outbound pipeline belong to Netty; write success is also not a business-level ACK.

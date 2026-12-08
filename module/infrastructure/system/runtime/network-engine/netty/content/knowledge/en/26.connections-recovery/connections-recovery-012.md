# Cleaning Up Timers and Callbacks When Closing a Session

## 1. Why Closing a Socket Still Does Not End a Session

In Netty, each `Channel` represents a connection or I/O endpoint. When a connection closes, Netty terminates the channel's activity, yet work **registered by the application** does not automatically vanish under the same rules. A timer (`ScheduledFuture`), a callback for a request awaiting a reply, a `Future` listener, or an external service call may still be pending or complete after the old session is no longer valid.

Consider a TCP client sending a transaction-status query:

1. The client sends `REQ 17 STATUS` and sets a 5-second timeout.
2. The network disconnects; `channelInactive()` is called.
3. The client opens a new `Channel` and sends request ID 17 for the new session.
4. A callback or timeout from the **old session** fires late.

Without lifecycle management, the old callback can write onto the new channel, corrupt the result of the new request, trigger a second reconnect, or retain references to closed session objects.

The goal of this lesson in the **Connections and Recovery** chapter is to scope resources per session, clean them up once when the session ends, and let late callbacks exit safely. These techniques are essential for asynchronous clients/servers built with Netty, `EventLoop`, `ChannelPipeline`, heartbeats, timeouts, and reconnect mechanisms.

## 2. Resources That Need Clear Ownership

Not every resource needs `cancel()`. Identify **who creates**, **who owns**, and the **termination condition** for each resource type.

| Resource | Typically Created At | Cleanup on Session Close |
| --- | --- | --- |
| Application-created heartbeat or idle-check timer | `ctx.executor().scheduleAtFixedRate(...)` | `cancel(false)` and clear reference |
| PONG wait timer or single-request timeout | `ctx.executor().schedule(...)` | Cancel timer, mark request no longer pending |
| Table of requests awaiting results | `Map<requestId, Pending>` | Remove each entry, fail `Promise` with session-closed error |
| Application-attached listener on `ChannelFuture` | `writeFuture.addListener(listener)` | `removeListener(listener)` if no longer needed and handle is retained |
| Callbacks of `CompletableFuture`/HTTP/DB clients | External async APIs | Cancel if API supports it; block late results with session checks |
| Reference-counted buffer retained additionally by app | `ByteBuf.retain()` or `retainedDuplicate()` | `release()` once after the retaining holder finishes using it |
| `closeFuture` listener used for reconnecting | Connection manager component | Run once per owner; check stop flag and current session |
| Shared `EventLoopGroup` across many channels | Initialized at server/client level | Shut down in app lifecycle, **never shut down per channel** |

Note: Netty manages many internal timers of handlers such as `IdleStateHandler` along the handler/channel lifecycle. The table above focuses on **timers and callbacks registered by application code**. Never assume `channel.close()` cancels custom `ScheduledFuture` instances or properly completes application-created business `Promise`s.

## 3. Lifecycle Milestones and Cleanup Locations

Commonly used lifecycle callbacks:

- `channelActive(ctx)`: channel is active; start session-bound work such as heartbeats or request registration.
- `channelInactive(ctx)`: channel is no longer active; proper place to release state of the closing session.
- `handlerRemoved(ctx)`: handler was removed from the pipeline; must clean up even if the channel remains active.
- `exceptionCaught(ctx, cause)`: record cause and usually close the channel; may begin cleanup immediately rather than waiting for another callback.
- `channel.closeFuture()`: notifies when channel closing completes; useful for a **connection manager** deciding to reconnect or terminate the app.

You cannot rely solely on `exceptionCaught()`: a normal close may bypass it. Nor should you wait on `handlerRemoved()` for every case, as the handler may remain in a closed channel's pipeline.

The practical rule is having `channelInactive()`, `handlerRemoved()`, and error paths all call an **idempotent** `cleanup(...)` method—calling it multiple times still performs cleanup only once.

```mermaid
flowchart TD
    A["Channel active"] --> B["Heartbeats / timeouts / pending requests"]
    B --> C{"Termination reason"}
    C -->|"Peer closed, disconnect"| D["channelInactive"]
    C -->|"Handler removed"| E["handlerRemoved"]
    C -->|"App/pipeline error"| F["exceptionCaught → close"]
    D --> G["cleanupOnce()"]
    E --> G
    F --> G
    G --> H["Mark session closed"]
    H --> I["Cancel timers, remove listeners, fail pending"]
    I --> J["Drop references to session resources"]
    J --> K["Late callbacks check closed/epoch"]
    K --> L["No impact on new session"]
```

In a standard Netty setup, callbacks for one handler are serialized by `ChannelHandlerContext`'s executor. Therefore, keep mutations to `Map`, the `closed` flag, and handler timers **on the same `ctx.executor()`**. When a handler has a separate `EventExecutorGroup`, `ctx.executor()` may differ from `ctx.channel().eventLoop()`; never mutate handler state arbitrarily from both threads.

## 4. Safe Cleanup Rules

A reliable sequence typically includes:

1. **Mark the session closed first** so new or late callbacks spawn no further work.
2. **Cancel periodic and deadline timers** via `cancel(false)` and null out references.
3. **Remove unneeded custom listeners** if the application still holds the future and registered listener.
4. **Complete pending `Promise`s** with `tryFailure(...)` instead of leaving callers waiting forever.
5. **Release owned resources** such as `retain()`ed buffers, subscriptions, and external task handles per API contracts.
6. **Never update a new session from an old callback**; verify channel identity or generation/epoch before acting.

Order matters: set `closed=true` before failing `Promise`s because `Promise` listeners may run immediately or get queued onto the executor, causing application code to call back into the handler. `trySuccess/tryFailure` are also safer than `setSuccess/setFailure` during cleanup paths that might race with another callback completing first.

`cancel(false)` tells the scheduler not to run the task if still cancellable; it **does not guarantee** interrupting an already-running task or undoing side effects. Never default to `cancel(true)` to interrupt an EventLoop: interrupting a shared thread causes unpredictable consequences and does not replace cooperative cancellation.

## 5. Complete Example: Managing Per-Session Heartbeats and Request Timeouts

The example uses Netty 4.1 with a UTF-8 line-based TCP protocol. A compatible peer must understand:

```text
PING 42
PONG 42
REQ 7 STATUS
RES 7 OK
```

Each line ends with `\n` on the wire. `LineBasedFrameDecoder` splits lines before delivering to the handler. The example creates **one `SessionCleanupHandler` per channel**; never share one instance holding `Map` and timers across multiple connections.

```java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.Promise;
import io.netty.util.concurrent.ScheduledFuture;

import java.nio.channels.ClosedChannelException;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CancellationException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class SessionCleanupHandler
        extends SimpleChannelInboundHandler<String> {

    // Fields accessed only on context's executor.
    private final Map<Long, Pending> requests = new HashMap<>();
    private long requestSeq;
    private long pingSeq;
    private long waitingPing = -1;
    private boolean closed = true;

    private ScheduledFuture<?> heartbeatTicker;
    private ScheduledFuture<?> pongDeadline;
    private ChannelFuture pingWrite;
    private ChannelFutureListener pingWriteListener;

    public static ChannelInitializer<SocketChannel> initializer() {
        return new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel ch) {
                ch.pipeline().addLast("frame", new LineBasedFrameDecoder(4096));
                ch.pipeline().addLast("decode",
                    new StringDecoder(StandardCharsets.UTF_8));
                ch.pipeline().addLast("encode",
                    new StringEncoder(StandardCharsets.UTF_8));
                ch.pipeline().addLast("session", new SessionCleanupHandler());
            }
        };
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        closed = false;

        // One periodic task per session; never schedule another on each tick.
        heartbeatTicker = ctx.executor().scheduleAtFixedRate(
            () -> sendPingIfNeeded(ctx), 20, 20, TimeUnit.SECONDS);

        // Illustrate a business request with its own deadline.
        request(ctx, "STATUS").addListener(done -> {
            if (done.isSuccess()) {
                System.out.println("Initial status: " + done.getNow());
            } else if (!done.isCancelled()) {
                System.err.println("Status request failed: " + done.cause());
            }
        });

        ctx.fireChannelActive();
    }

    // Call only on ctx.executor(); callers from other threads must dispatch here.
    private Future<String> request(ChannelHandlerContext ctx, String command) {
        Promise<String> response = ctx.executor().newPromise();
        if (closed || !ctx.channel().isActive()) {
            response.tryFailure(new ClosedChannelException());
            return response;
        }
        if (requests.size() >= 128) {
            response.tryFailure(new IllegalStateException("Too many requests"));
            return response;
        }

        long id = ++requestSeq;
        Pending pending = new Pending(response);
        requests.put(id, pending);

        pending.deadline = ctx.executor().schedule(
            () -> completeRequest(
                id, null, new TimeoutException("Request timeout: " + id)),
            5, TimeUnit.SECONDS);

        pending.writeFuture = ctx.writeAndFlush(
            "REQ " + id + " " + command + "\n");
        pending.writeListener = (ChannelFutureListener) done -> {
            if (!done.isSuccess()) {
                Throwable cause = done.cause() != null
                    ? done.cause()
                    : new CancellationException("Request write cancelled");
                completeRequest(id, null, cause);
            }
        };
        pending.writeFuture.addListener(pending.writeListener);

        // If caller cancels Promise, cancel deadline and remove entry.
        response.addListener(done -> {
            if (done.isCancelled()) {
                Pending abandoned = requests.remove(id);
                if (abandoned != null) {
                    stopPending(abandoned);
                }
            }
        });
        return response;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String line) {
        String[] parts = line.split(" ", 3);
        if (parts.length == 2 && "PING".equals(parts[0])) {
            if (parts[1].matches("[0-9]{1,18}")) {
                ctx.writeAndFlush("PONG " + parts[1] + "\n");
            } else {
                ctx.close();
            }
            return;
        }

        if (parts.length == 2 && "PONG".equals(parts[0])) {
            if (!closed && waitingPing >= 0
                    && parts[1].equals(Long.toString(waitingPing))) {
                stopPing();
            }
            return;
        }

        if (parts.length == 3 && "RES".equals(parts[0])) {
            try {
                long id = Long.parseLong(parts[1]);
                completeRequest(id, parts[2], null);
            } catch (NumberFormatException malformed) {
                ctx.close();
            }
            return;
        }

        // Messages outside the sample protocol are ignored.
    }

    private void sendPingIfNeeded(ChannelHandlerContext ctx) {
        if (closed || waitingPing != -1 || !ctx.channel().isActive()) {
            return;
        }
        final long id = ++pingSeq;
        waitingPing = id;

        pongDeadline = ctx.executor().schedule(() -> {
            if (!closed && waitingPing == id) {
                cleanup(new TimeoutException("PONG timeout: " + id));
                ctx.close();
            }
        }, 8, TimeUnit.SECONDS);

        pingWrite = ctx.writeAndFlush("PING " + id + "\n");
        pingWriteListener = (ChannelFutureListener) done -> {
            if (!done.isSuccess() && !closed) {
                Throwable cause = done.cause() != null
                    ? done.cause()
                    : new CancellationException("PING write cancelled");
                cleanup(cause);
                ctx.close();
            }
        };
        pingWrite.addListener(pingWriteListener);
    }

    private void completeRequest(long id, String value, Throwable error) {
        Pending pending = requests.remove(id);
        if (pending == null) {
            return; // Response, timeout, or request callback already finished.
        }
        stopPending(pending);
        if (error == null) {
            pending.response.trySuccess(value);
        } else {
            pending.response.tryFailure(error);
        }
    }

    private void stopPending(Pending pending) {
        if (pending.deadline != null) {
            pending.deadline.cancel(false);
            pending.deadline = null;
        }
        if (pending.writeFuture != null && pending.writeListener != null) {
            pending.writeFuture.removeListener(pending.writeListener);
            pending.writeListener = null;
            pending.writeFuture = null;
        }
    }

    private void stopPing() {
        waitingPing = -1;
        if (pongDeadline != null) {
            pongDeadline.cancel(false);
            pongDeadline = null;
        }
        if (pingWrite != null && pingWriteListener != null) {
            pingWrite.removeListener(pingWriteListener);
        }
        pingWrite = null;
        pingWriteListener = null;
    }

    private void cleanup(Throwable reason) {
        if (closed) {
            return; // May be invoked from multiple lifecycle callbacks.
        }
        closed = true; // Block new callbacks/tasks before completing Promises.

        if (heartbeatTicker != null) {
            heartbeatTicker.cancel(false);
            heartbeatTicker = null;
        }
        stopPing();

        for (Pending pending : requests.values()) {
            stopPending(pending);
            pending.response.tryFailure(reason);
        }
        requests.clear();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cleanup(new ClosedChannelException());
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        cleanup(new IllegalStateException("Session handler removed"));
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        cleanup(cause);
        ctx.close();
    }

    private static final class Pending {
        final Promise<String> response;
        ScheduledFuture<?> deadline;
        ChannelFuture writeFuture;
        ChannelFutureListener writeListener;

        Pending(Promise<String> response) {
            this.response = response;
        }
    }
}
```

The example is a complete handler for a pipeline and must be attached to an appropriate application `Bootstrap` or `ServerBootstrap`. It does not build a server answering `REQ`: a test peer must reply `RES <id> <value>` and `PONG <id>`. You can test it against a test server speaking the same protocol.

The key point is that **every request owns its own deadline and write listener**. On `RES`, timeout, write failure, or channel close, `completeRequest()`/`cleanup()` removes the entry, cancels the deadline, detaches the listener, and completes the promise exactly once. When a peer sends a late reply, `requests.remove(id)` returns `null` and the handler ignores it, preventing any second completion.

`ctx.executor()` in the example is the channel's EventLoop because the handler is added directly without a dedicated `EventExecutorGroup`. If the handler is offloaded via `pipeline.addLast(group, "session", handler)`, future callbacks running on another executor must be marshaled back to `ctx.executor().execute(...)` before reading/writing `requests` or other mutable fields; never assume a `ChannelFutureListener` always runs on the offloaded handler thread.

## 6. Distinguishing Task Cancellation, Listener Removal, and Promise Completion

These three operations solve three different problems:

```java
// Cancel a scheduled task and drop the handle.
ScheduledFuture<?> timer = ctx.executor().schedule(
    () -> onDeadline(), 5, TimeUnit.SECONDS);
timer.cancel(false);

// Detach a callback registered on an existing Future.
ChannelFuture write = ctx.writeAndFlush(data);
ChannelFutureListener listener = future -> onWriteDone(future);
write.addListener(listener);
write.removeListener(listener);

// Wake a caller awaiting a business result when the session closes.
Promise<String> response = ctx.executor().newPromise();
response.tryFailure(new ClosedChannelException());
```

These are **three independent illustrative snippets**, not a standalone compilable block because `ctx`, `onDeadline`, `data`, and `onWriteDone` represent application components.

- Cancelling a timer does not automatically fail a pending `Promise`. If a caller only holds an incomplete promise, they could wait forever.
- Removing a `FutureListener` only prevents **that callback** from running later if removal takes effect in time; it does not cancel the I/O operation or undo a write that already happened.
- `tryFailure()` finishes the caller's wait, yet does not cancel associated tasks or network operations. Promise listeners may still fire even after the channel closes; listeners must handle an unusable session.
- `Future.cancel(false)` returns a `boolean` indicating whether cancellation was accepted; that does not mean all underlying resources stopped immediately. Follow the contract of the library in use.

When request completion, timer expiration, and channel close race together, removing from the map (`remove(...)`) first and calling `trySuccess/tryFailure` afterward prevents duplicate completions. When state is handled solely on one executor, arriving events sequentially observe whether the entry still exists or was already removed.

## 7. Late Callbacks After Reconnect: Session Identity Matters More Than Request ID

Not every callback runs on the channel's executor. For instance, an async HTTP API or `CompletableFuture` may invoke callbacks on another thread after the old channel closed and a new channel was created.

A safe approach is assigning an **epoch/generation** to each connection attempt. Before an external callback writes a result, it must return to the executor managing session state and verify both the epoch and the exact channel.

```java
// Illustrates connection manager logic; not a built-in Netty API.
long capturedEpoch = connectionEpoch;
Channel capturedChannel = activeChannel;

service.fetchAsync(requestKey).whenComplete((result, error) -> {
    try {
        managerExecutor.execute(() -> {
            if (capturedEpoch != connectionEpoch
                    || capturedChannel != activeChannel
                    || !capturedChannel.isActive()) {
                return; // Result from old session; do not affect new session.
            }

            if (error != null) {
                failCurrentRequest(error);
            } else {
                deliverToCurrentSession(result);
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException stopping) {
        // Executor shutting down; handle external resources per API contract,
        // never write back into an ended session.
    }
});
```

Names like `connectionEpoch`, `activeChannel`, `managerExecutor`, `service`, and the business functions here are hypothetical components. **Every read/write of epoch and activeChannel must be serialized or consistently synchronized**; the snippet assumes all accesses to manager state happen on `managerExecutor`, except the snapshot itself was captured on that executor.

Checking `channel.isActive()` alone is insufficient: a new channel may also be active while the old channel's callback runs. Checking request ID alone is insufficient because IDs can be reused across sessions. Epoch and channel identity act as the fence preventing old callbacks from mutating new state.

A `closeFuture().addListener(...)` registered by the **connection manager** to schedule reconnects is one case where the listener must be allowed to fire when the channel closes. Inside that callback, check the `running` flag, epoch, and managed channel to avoid reconnecting after shutdown or spawning duplicate reconnects. Never prematurely remove the single reconnect listener before it handles the close event.

## 8. External Async APIs and `ByteBuf` Memory

When a session closes, `CompletableFuture.cancel(...)` or an external service's `Future.cancel(...)` may fail to stop an already-running task, so the task can still finish. Proper handling has **two parts**:

1. Signal cancellation, unsubscribe, or release handles when the API supports it.
2. Guard callbacks with session and resource checks so late completions cannot mutate a closed session.

With reference-counted Netty data, a common bug is holding a `ByteBuf` past the `channelRead0()` callback without managing its lifecycle:

```java
// Inside SimpleChannelInboundHandler<ByteBuf> with autoRelease=true:
ByteBuf retained = msg.retain(); // Keep exactly one extra reference.

try {
    externalOperation(retained).whenComplete((value, error) -> {
        try {
            // Use result only if session is still valid.
            // Never automatically write to old channel from external thread.
            handleCompletionIfSessionValid(value, error);
        } finally {
            retained.release(); // Release the exact reference retained above.
        }
    });
} catch (RuntimeException submissionFailed) {
    retained.release(); // Callback was never registered.
    throw submissionFailed;
}
```

The snippet illustrates the ownership contract; `externalOperation` and `handleCompletionIfSessionValid` are hypothetical APIs. If `externalOperation` can **both register the callback and throw an exception**, never release in both paths; clarify the API contract to avoid double-release. In real async workflows, it is often safer and easier to copy needed data into a bounded DTO or `byte[]` before returning from the Netty callback.

Crucial point: **session cleanup must not blindly `release()` a buffer that an async task is still reading**. Every `retain()` reference must have an owner that releases it once—including on error, cancellation, and late callback paths. Never read/write a `ByteBuf`'s mutable memory concurrently across threads without explicit synchronization.

## 9. Phased Cleanup During Shutdown

When shutting down the whole client/server, distinguish cleaning up one session from shutting down shared infrastructure:

| Phase | Action |
| --- | --- |
| Start stopping | Set `running=false` on connection manager; stop creating new requests and reconnects |
| Close channels | Call `close()` then handle `channelInactive()` or `closeFuture` per responsibility |
| Clean sessions | Cancel heartbeats, timeouts, app listeners; fail pending; release session-owned buffers |
| Handle external async tasks | Request cancellation or wait with timeout per service contract; fence old callbacks |
| Stop infrastructure | Call `shutdownGracefully()` on `EventLoopGroup` and shared executors; await completion on management thread |

Never call `closeFuture().sync()`, `shutdownGracefully().sync()`, or `CompletableFuture.join()` inside an EventLoop callback: synchronous waiting can deadlock or stall I/O. Coordinate closing asynchronously and await completion only on a management thread outside the EventLoop.

`Channel.close()` is asynchronous; do not assume all resources are already freed the instant the method returns. If the protocol requires sending a `GOODBYE` frame or finishing TLS shutdown, code the flush/close sequence with an appropriate timeout instead of holding a closing session forever.

## 10. Testing Scenarios Prone to Leaks and Wrong Callbacks

Test both happy paths and races among replies, timeouts, and disconnects:

| Scenario | Expected Outcome |
| --- | --- |
| `RES` arrives before deadline | Promise succeeds once; entry and timer are cancelled/removed |
| Timeout fires before `RES` | Promise fails once; late `RES` is ignored |
| Peer closes with multiple pending requests | All pending fail; map empty; session heartbeats and deadlines gone |
| `channelInactive()` then `handlerRemoved()` | `cleanup()` is idempotent; no double-release/double-fail |
| Write listener fires after cleanup | Does not revive request or trigger duplicate reconnect |
| Session A HTTP/DB callback arrives after session B starts | A's result is ignored; nothing written to B |
| Caller cancels pending Promise | Removes entry and matching deadline |
| Shutdown while retry timer is pending | No new channels created after `running=false` |
| Handler uses a dedicated `DefaultEventExecutorGroup` | All map/timer updates are marshaled to the right `ctx.executor()` |
| Retained `ByteBuf` passed to async work | Exactly one release per retain, including errors and closes |

`EmbeddedChannel` supports testing pipeline interactions, `channelInactive()`, `handlerRemoved()`, and late replies. For timers running on the `EventLoop`, you can call `runPendingTasks()` and `runScheduledPendingTasks()` as appropriate. However, **never assume those calls advance wall-clock time by themselves**; timeout tests need clock control or bounded waits in the test environment. If a handler uses an external executor, running `EmbeddedChannel`'s pending tasks does not run tasks on that external executor.

Useful operational metrics: pending requests per channel, pending timers after close, callbacks rejected due to stale epoch, timeout rate, request duration, `channelInactive` count, abnormal listener/Promise states, event-loop lag, and `ResourceLeakDetector` leak reports. Include `ChannelId`, request ID, and epoch in logs; keep tokens and sensitive data out of logs.

## 11. Common Mistakes

| Error-Prone Pattern | Harm | Fix |
| --- | --- | --- |
| Calling `scheduleAtFixedRate` on every PING without cancelling old ones | Multiple parallel heartbeats, rising load and memory | One periodic task per session, cancelled on cleanup |
| Closing channel while leaving `Promise`s untouched | Callers wait until timeout or forever | Fail all pending when session ends |
| Using only `exceptionCaught()` for cleanup | Misses normal closes and handler removal | Use `channelInactive()`, `handlerRemoved()`, and idempotent cleanup |
| Calling `setSuccess()` when response and timeout race | Can throw `IllegalStateException` on double completion | Remove entry first; use `trySuccess/tryFailure` |
| Old callback reads global `currentChannel` and writes directly | Old session results leak into new session | Capture channel/epoch and verify on executor |
| Calling `cancel(true)` everywhere on EventLoop | Relies on interrupts destabilizing shared threads | `cancel(false)` and cooperative shutdown |
| Calling `sync()/join()` inside handlers | Stalls EventLoop or deadlocks | Switch to non-blocking listeners/callbacks |
| Releasing `ByteBuf` in both cleanup and async callback | Double-release, `IllegalReferenceCountException` | Clear ownership, release once |

## 12. Self-Assessment Questions

1. Why is `Channel.close()` not enough to terminate all application timers and callbacks?
2. A request times out right as its response arrives: in what order should entry removal, timer cancellation, and Promise completion occur?
3. Why must both `channelInactive()` and `handlerRemoved()` be handled, and why must `cleanup()` be idempotent?
4. How do `cancel(false)`, `removeListener(...)`, and `tryFailure(...)` differ?
5. After reconnecting, why must a callback with a valid request ID still check channel/epoch?
6. If an async task using `ByteBuf.retain()` has not finished when the channel closes, who is responsible for calling `release()`?

**Core takeaway:** A Netty session is truly clean only when the application handles **timers, pending requests, listeners, late callbacks, and memory ownership**. Scope resources to the right session, clean up once on the right executor, and use channel/epoch identity to keep old-session work from interfering with connection recovery.

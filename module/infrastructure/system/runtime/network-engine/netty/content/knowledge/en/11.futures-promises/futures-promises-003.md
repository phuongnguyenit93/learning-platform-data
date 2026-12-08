# Listeners, Callbacks, and Inspecting Failure Causes

> **Chapter: Futures and Promises**  
> **Scope:** Within the `RUNTIME_NETWORK_ENGINE_NETTY` module, many network operations such as `bind`, `connect`, `writeAndFlush`, and `close` complete asynchronously. This lesson guides you through registering listeners/callbacks, reading Future outcomes, distinguishing failure from cancellation, using Promises with proper ownership, keeping the `EventLoop` unblocked, and testing success/failure paths. The principles apply to TCP/UDP, `ChannelPipeline`, codecs, `ByteBuf`, TLS, and backpressure.

## 1. Problem: Calling an Operation Does Not Mean It Has Completed

Consider a TCP client:

~~~java
ChannelFuture future = bootstrap.connect("127.0.0.1", 9000);
~~~

This call **asks** Netty to connect and immediately returns a `ChannelFuture`. At the moment it returns, the connection may still be pending, may have already succeeded, may have failed, or may have been cancelled. The program must not conclude "connected" merely because no exception was thrown right when calling `connect`.

Similarly:

~~~java
ChannelFuture writeFuture = channel.writeAndFlush(message);
~~~

`writeAndFlush` does not return an ACK from the remote application. It returns an object used to observe **the result of the write operation per the Netty/transport contract**. To know whether the remote business logic processed it, you must design a protocol-layer ACK/response.

**The right way to think about it:**

1. Initiate the asynchronous operation.
2. Keep the Future handle to observe the outcome.
3. Register a listener invoked when the operation completes.
4. Inside the callback, distinguish success, cancellation, and failure.
5. Inspect `cause()` on the failure path; classify it and decide on retry, close, metric recording, or reporting the error to the caller.
6. Do not block the I/O EventLoop waiting for the Future to finish.

~~~mermaid
flowchart TD
    A["Initiate bind/connect/write/close"] --> B["Receive ChannelFuture"]
    B --> C["Register addListener(...)"]
    C --> D{"Future completed?"}
    D -->|No| E["Netty handles I/O, calling thread continues"]
    E --> D
    D -->|Yes| F{"isSuccess()?"}
    F -->|Yes| G["Handle success, non-blocking"]
    F -->|No| H{"isCancelled()?"}
    H -->|Yes| I["Handle cancellation per policy"]
    H -->|No| J["Read cause(), classify error"]
    J --> K["Metrics / cleanup / controlled retry"]
~~~

## 2. ChannelFuture, Future, ChannelPromise, and Promise

Netty has its own Future/Promise system in the `io.netty.channel` and `io.netty.util.concurrent` packages.

| Object | Purpose | Who Usually Owns It? |
|---|---|---|
| `io.netty.util.concurrent.Future<V>` | Observe an asynchronous result of type `V` using listeners, `isSuccess()`, `cause()` | Caller / observing component |
| `io.netty.util.concurrent.Promise<V>` | Both a Future and authorized to complete via `trySuccess`/`tryFailure` | Component performing the work |
| `io.netty.channel.ChannelFuture` | Future of a `Channel`-related operation, with `channel()` | Caller of `bind/connect/write/close` |
| `io.netty.channel.ChannelPromise` | Promise for a Channel operation; passed through outbound handlers | Netty, custom outbound handler when managing the operation |
| `ChannelFutureListener` | Listener specialized for `ChannelFuture` | Code handling connect/write/close |
| `GenericFutureListener` | General listener for Netty Futures | Code handling value-bearing Futures |
| `java.util.concurrent.Future<V>` | JDK Future | JDK concurrency APIs; **does not have** Netty `addListener` by default |

### 2.1. Future Is the Observation Side; Promise Is the Completion Side

A Future answers:

- Is it finished? `isDone()`.
- Did it succeed? `isSuccess()`.
- Was it cancelled? `isCancelled()`.
- If it failed, what was the cause? `cause()`.
- Are there listeners to run after completion? `addListener(...)`.

A Promise adds methods for the **implementing side**:

~~~java
Promise<String> promise = ctx.executor().newPromise();

promise.trySuccess("ready");
// Or on the error path:
promise.tryFailure(new IllegalStateException("not ready"));
~~~

This illustrates the API and does **not** mean calling both `trySuccess` and `tryFailure` as two steps of one job. A Promise has **one** final outcome: success, failure, or cancellation. `trySuccess`/`tryFailure` return a boolean when attempting completion; a second completion attempt is rejected.

Key distinction: caller code normally receives a Future and **has no authority to declare that I/O succeeded**. Never cast a `ChannelFuture` received from `writeAndFlush` into a Promise and call `setSuccess` yourself just to trigger business logic.

### 2.2. Do Not Mechanically Mix Netty Future with CompletableFuture

Netty Future has `addListener(...)` and an executor tied to completion notifications. JDK `CompletableFuture` has combinators such as `thenApply`, `whenComplete`, and `handle`. They belong to two different API families:

~~~text
Netty: io.netty.util.concurrent.Future<T>
JDK:   java.util.concurrent.Future<T>
JDK:   java.util.concurrent.CompletableFuture<T>
~~~

When bridging them, you must explicitly forward results/errors, choose the executor for callbacks, and handle cancellation/timeouts. Do not assume `CompletableFuture.whenComplete` automatically runs on the I/O EventLoop or that `ChannelFuture` automatically participates in a `thenCompose` chain.

## 3. Reading Future State Properly

A Future can be pending, succeeded, failed, or cancelled.

| Logical State | `isDone()` | `isSuccess()` | `isCancelled()` | `cause()` |
|---|---|---|---|---|
| Pending | `false` | `false` | `false` | No final failure cause yet |
| Success | `true` | `true` | `false` | Typically `null` |
| Failure | `true` | `false` | `false` | Failure cause for diagnostics |
| Cancelled | `true` | `false` | `true` | Should not be treated as a normal failure cause |

When a listener is notified of completion, the Future is already done; there is no need to write a polling loop checking `isDone()`.

Clear three-branch handling pattern:

~~~java
future.addListener((ChannelFuture completed) -> {
    if (completed.isSuccess()) {
        onSuccess(completed.channel());
        return;
    }

    if (completed.isCancelled()) {
        onCancelled();
        return;
    }

    Throwable cause = completed.cause();
    onFailure(cause);
});
~~~

`onSuccess`, `onCancelled`, and `onFailure` are application methods to be defined. Do not call `cause().getMessage()` before verifying failure: a successful or pending Future may return `null`. On the error branch, preserve the **exception type and cause chain**, rather than logging only a short message and losing details.

### 3.1. isDone Does Not Mean Success

Wrong:

~~~java
if (future.isDone()) {
    // Wrong: it may have failed or been cancelled.
    sendApplicationRequest();
}
~~~

Right:

~~~java
future.addListener((ChannelFuture f) -> {
    if (f.isSuccess()) {
        sendApplicationRequest();
    } else if (f.isCancelled()) {
        recordCancelled();
    } else {
        handleFailure(f.cause());
    }
});
~~~

These functions are application examples. Sending data must use the **actually connected Channel** and respect TLS/auth readiness, not rely solely on the connect future if security handshake steps remain.

### 3.2. You Can Call addListener After the Future Has Completed

`addListener` does not require registering **before** completion time; if the Future is already done, Netty still schedules the listener notification via its executor mechanism. However, **do not assume the callback is always invoked immediately on the registering thread** or always deferred by one tick. Callback design must tolerate completion happening very fast.

A listener may execute before code following `addListener` finishes mutating other state if executor conditions allow; therefore initialize state needed by the callback **before registering the listener**, or use explicit synchronization/owner-executor discipline.

## 4. Writing Listeners and Callbacks Correctly

### 4.1. ChannelFutureListener

~~~java
ChannelFuture future = channel.writeAndFlush("HELLO\n");

future.addListener((ChannelFuture completed) -> {
    if (completed.isSuccess()) {
        writeSuccessCounter.increment();
    } else if (completed.isCancelled()) {
        writeCancelledCounter.increment();
    } else {
        writeFailureCounter.increment();
        Throwable error = completed.cause();
        classifyWriteFailure(error);
        completed.channel().close();
    }
});
~~~

The example assumes the counters and `classifyWriteFailure` belong to the application. Shared counters must use appropriate concurrency primitives, such as `LongAdder`, if multiple EventLoops update them.

Netty offers convenience listeners such as:

~~~java
channel.writeAndFlush("OK\n")
    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
~~~

`CLOSE_ON_FAILURE` closes the Channel if the operation fails. It is concise, but **does not replace recording metrics or diagnosing `cause()`** when production needs to understand why errors happened.

### 4.2. GenericFutureListener with Non-Channel Results

Suppose the application has an asynchronous Future returning a String:

~~~java
Promise<String> operation = ctx.executor().newPromise();

operation.addListener(completed -> {
    if (completed.isSuccess()) {
        String value = operation.getNow();
        consumeValue(value);
    } else if (completed.isCancelled()) {
        onCancelled();
    } else {
        onFailure(completed.cause());
    }
});
~~~

`getNow()` reads the result **without blocking**. On the success branch, the result can be `null` if the Promise was completed with `null`, so if you need to distinguish "no result yet" from "succeeded with null result," rely on `isSuccess()` rather than merely checking `getNow() != null`.

### 4.3. Which Thread Can a Listener Execute On?

For a typical I/O ChannelFuture, listener notification is tied to the executor/EventLoop associated with the Channel. Netty also allows creating Futures/Promises with a different executor. Therefore, **never make a specific thread name or incidental callback order part of the business contract**.

Safety rules:

- Keep listeners **short and non-blocking**. If running on an EventLoop, it shares time with many Channels.
- Do not perform synchronous JDBC, `Thread.sleep(...)`, `Future.get()`, or very heavy CPU work inside an I/O listener.
- When an external library callback runs on another thread, update EventLoop-owned state via `channel.eventLoop().execute(...)` or the handler's executor.
- A handler added with its own `DefaultEventExecutorGroup` may receive callbacks on that separate executor. Identify the state's owner instead of assuming all callbacks share the same I/O thread.
- Handle exceptions inside callbacks. An exception thrown from a listener **does not** automatically flip the original Future from success to failure or retry the operation.

### 4.4. Registering Multiple Listeners

~~~java
ChannelFuture write = channel.writeAndFlush(response);

write.addListener((ChannelFuture f) -> updateWriteMetrics(f));
write.addListener((ChannelFuture f) -> notifyApplication(f));
~~~

Both listeners observe **the exact same result**. Although Netty manages listener notification, you should not design correctness to depend on the exact ordering between multiple callbacks or on one callback blocking another. If you have dependent actions, combine them into one short listener or model them as an explicit state machine.

## 5. Inspecting Failure Causes with cause()

A listener that only logs `"future failed"` gives no clue where the failure occurred. You must inspect:

1. **Which operation failed?** `bind`, `connect`, `write`, `close`, TLS handshake, or application?
2. **Which Channel?** Local/remote addresses, transport type, connection ID (avoid leaking sensitive data).
3. **What are the root exception type and cause chain?**
4. **Is the error retryable?** Transient errors differ from configuration or protocol errors.
5. **What cleanup is required?** Channel, timeouts, pending requests, `ByteBuf`, quotas, and metrics.

Example classifier that does not depend on message strings:

~~~java
import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.nio.channels.ClosedChannelException;
import java.util.concurrent.TimeoutException;

static String classify(Throwable error) {
    if (error == null) {
        return "unknown";
    }
    if (error instanceof ConnectException) {
        return "connection-refused-or-unreachable";
    }
    if (error instanceof ClosedChannelException) {
        return "channel-closed";
    }
    if (error instanceof SocketTimeoutException
            || error instanceof TimeoutException) {
        return "timeout";
    }
    return error.getClass().getSimpleName();
}
~~~

This is an **illustrative** classifier, not an exhaustive catalog of Netty exceptions. `ConnectException` occurs in various circumstances; examine the message/cause and network diagnostics before deciding to retry. Netty timeouts also include handler-specific types such as `ReadTimeoutException`, and several do not inherit from the JDK exceptions above.

### 5.1. Common Scenarios Table

| Operation | Error / Symptom | What to Check | Suggested Reaction |
|---|---|---|---|
| `bind` | `BindException`, address/port unavailable | Port already in use, bind permissions, address, transport | Fail startup; do not report service ready |
| `connect` | `ConnectException` | Is server listening, firewall, DNS/route, port | Log cause; retry if policy permits |
| `connect` | Timeout | `CONNECT_TIMEOUT_MILLIS`, network/downstream, address | Backoff, bounded retries; no infinite loop |
| `writeAndFlush` | `ClosedChannelException` or I/O error | Channel closed/peer reset, outbound pressure | Drop/fail request, clean up |
| TLS handshake | `SSLException` or handshake future failure | Trust store, certificate, hostname, TLS version, timeouts | Disallow business traffic before TLS-ready |
| Decoder | `DecoderException`, oversized frame | Invalid data or wrong codec configuration | Close faulty child, do not stop listener |
| Custom Promise | `IllegalStateException`, business error | State preconditions, task fail/rejected | Fail Promise with contextual error |
| EventLoop shutdown | Task submission rejected | Shutdown lifecycle, executor state | Stop enqueuing work, clean up locally |

**Important:** the table lists errors to consider; Netty/transport APIs and when the error is detected determine where the exception is reported. A TLS error might arrive via `SslHandler.handshakeFuture()` or `exceptionCaught` on the pipeline, rather than from the TCP connect Future.

### 5.2. Preserve the Root Cause; Do Not Create a Brand-New Error That Hides the Source

Wrong:

~~~java
promise.tryFailure(new RuntimeException("Request failed"));
~~~

when a detailed `Throwable original` already exists. Better:

~~~java
promise.tryFailure(
    new IllegalStateException("Unable to produce response", original)
);
~~~

At the same time, avoid returning raw stack traces or internal file paths to clients. Store full diagnostics in server-side logs/telemetry, while clients receive normalized protocol errors free of secrets.

## 6. Scenario 1: Server Bind and Failure-Checking Listener

`ServerBootstrap.bind(...)` returns a `ChannelFuture`. The application should signal readiness only when it **succeeds**.

~~~java
ChannelFuture bindFuture =
    serverBootstrap.bind("127.0.0.1", 9000);

bindFuture.addListener((ChannelFuture completed) -> {
    if (completed.isSuccess()) {
        // Mark listener bound; TLS/client auth are separate concerns.
        onServerBound(completed.channel().localAddress());
    } else if (completed.isCancelled()) {
        onBindCancelled();
    } else {
        onStartupFailure(completed.cause());
    }
});
~~~

`onServerBound`, `onBindCancelled`, and `onStartupFailure` belong to the application. On startup failure, close the created `EventLoopGroup`s along the proper cleanup path. Never mark health/readiness as "healthy" merely because the bind request was submitted.

### 6.1. sync on Main Thread vs. sync Inside a Handler

A console application can use:

~~~java
try {
    Channel listener = serverBootstrap.bind(9000).sync().channel();
    listener.closeFuture().sync();
} finally {
    bossGroup.shutdownGracefully().syncUninterruptibly();
    workerGroup.shutdownGracefully().syncUninterruptibly();
}
~~~

This **blocks the main thread** to manage process lifecycle. It does not contradict Netty's async nature, because the I/O EventLoops continue running. However, you **must never** call `sync()` inside a handler or listener that depends on that same EventLoop to perform the operation.

If the application is managed by a framework, manage lifecycle via the framework's callbacks/futures instead of arbitrarily blocking a management thread.

## 7. Scenario 2: TCP Client Connect and Retry Path

A TCP connection can be refused immediately, time out, or succeed and close moments later. Outcome handling must be separated from the reconnect policy.

~~~java
ChannelFuture connection =
    bootstrap.connect("127.0.0.1", 9000);

connection.addListener((ChannelFuture completed) -> {
    if (completed.isSuccess()) {
        Channel ch = completed.channel();
        // TCP active; if TLS/auth is used, wait for separate ready milestone.
        onTcpConnected(ch);
        return;
    }

    Throwable cause = completed.cause();

    if (completed.isCancelled()) {
        onAttemptCancelled();
    } else {
        onConnectFailure(cause);
    }

    completed.channel().close();
});
~~~

**Do not use the failure callback to call `bootstrap.connect(...)` continuously without delay**. When a server is down, thousands of clients can cause a reconnect storm. Use exponential backoff + jitter, a retry budget, and a coordinator owning the `CONNECTING/BACKING_OFF/CONNECTED/STOPPING` state.

### 7.1. Connect Future Differs from closeFuture

- The `connect(...)` Future indicates how the **connection attempt** completed.
- `channel.closeFuture()` indicates that the Channel **has closed**.

A TCP Channel can connect successfully and close a few milliseconds later. Thus both the connect-success callback and the close callback can run within a single Channel's lifetime.

~~~java
connection.addListener((ChannelFuture f) -> {
    if (!f.isSuccess()) {
        handleConnectError(f.cause());
        return;
    }

    Channel ch = f.channel();
    ch.closeFuture().addListener((ChannelFuture closed) -> {
        // This is a lifecycle notification; do not infer the close reason
        // solely from closed.isSuccess().
        onDisconnected(ch);
    });
});
~~~

`closeFuture` normally completes with success once the Channel has closed, **even when the reason for closing was a network error**. Do not rely on `closeFuture.cause()` as a standalone source to tell "peer reset," "idle timeout," or "server shutdown." To classify close reasons, record events/errors from the relevant paths into the session/state.

### 7.2. Prevent Two Branches from Both Scheduling Retries

If both the connect-failure listener and `channelInactive` call `scheduleReconnect()`, a single failed attempt can trigger two retries. Have a single coordinator or CAS state transition so each disconnect/attempt schedules **at most one** valid reconnect.

## 8. Scenario 3: Listener for writeAndFlush and Errors When a Client Reads Slowly

A request-handling handler should send responses asynchronously:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, String request) {
    ChannelFuture write = ctx.writeAndFlush("PONG\n");

    write.addListener((ChannelFuture completed) -> {
        if (completed.isSuccess()) {
            writesSucceeded.increment();
            return;
        }

        if (completed.isCancelled()) {
            writesCancelled.increment();
        } else {
            writesFailed.increment();
            recordWriteFailure(completed.cause());
        }

        completed.channel().close();
    });
}
~~~

The illustrative counters and error-recording function must be declared by the application; the listener should be lightweight and thread-safe.

### 8.1. Write Success Does Not Mean Peer Receipt and Processing

Suppose the server writes a response and the Future reports success. That does not prove the client has:

- Read all bytes from the TCP socket;
- Parsed the frame/codec properly;
- Verified signatures/integrity at the application layer;
- Written the information to a database;
- Sent a business ACK.

If the protocol requires confirmation, store the request ID, track a deadline, and mark "processed" only when a matching ACK arrives. Retries can cause duplicate execution if the client processed the request but the ACK was lost; idempotency keys or duplicate handling are required.

### 8.2. Write Failure Must Be Paired with Backpressure Policy

Write failures can occur when a Channel closes or the transport encounters an error. However, **do not wait until write failure to consider overload**: data can pile up in the outbound buffer when a client reads slowly, well before the future fails.

`Channel.isWritable()` and `channelWritabilityChanged(...)` signal watermark crossings; the application must also enforce its own queue bounds:

~~~java
if (!ctx.channel().isWritable()) {
    // Do not produce unbounded responses/ByteBufs.
    rejectOrDeferWithBoundedQueue(ctx.channel(), request);
    return;
}

ctx.writeAndFlush(encodeResponse(request))
   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
~~~

`rejectOrDeferWithBoundedQueue` and `encodeResponse` are application-defined. If the input source is paused with `setAutoRead(false)`, design an explicit condition to re-enable reading; never apply it blindly, as some protocols deadlock when reading stops.

## 9. ByteBuf and Ownership on Success/Failure Branches

A Future tracking a write outcome **does not remove the responsibility for managing `ByteBuf`**.

**Wrong** example:

~~~java
ByteBuf buf = ctx.alloc().buffer();
buf.writeBytes(payload);

ctx.writeAndFlush(buf);
buf.release(); // May cause Netty to use already-released memory.
~~~

When handing a `ByteBuf` to `writeAndFlush`, Netty/the outbound pipeline normally owns processing and releasing the buffer when no longer needed. **Never release immediately after the API returns the Future**.

Basic example:

~~~java
ByteBuf buf = ctx.alloc().buffer(payload.length);
buf.writeBytes(payload);

ChannelFuture write = ctx.writeAndFlush(buf);
write.addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

// Do not call buf.release() after handing off ownership.
~~~

If an outbound handler **intentionally drops a message**, it must handle ownership itself:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx,
        Object msg,
        ChannelPromise promise) throws Exception {

    if (shouldReject(msg)) {
        ReferenceCountUtil.release(msg);
        promise.tryFailure(
            new IllegalStateException("Outbound quota exceeded")
        );
        return;
    }

    ctx.write(msg, promise); // Handed off, do not release again.
}
~~~

`shouldReject` is an application method; `ReferenceCountUtil` belongs to `io.netty.util`. The snippet specifically shows **drop + release + promise failure** together, avoiding hanging futures or leaks. Custom encoders extending `MessageToMessageEncoder`/`MessageToByteEncoder` follow their base class's release contract; read it carefully before releasing inputs.

### 9.1. What If a Callback Needs to Read Data After the Write?

If a listener needs to inspect the payload after handing it to Netty, do not keep a reference you no longer own. Hold **a separate reference** or an immutable copy:

~~~java
ByteBuf original = ctx.alloc().buffer(payload.length);
original.writeBytes(payload);

ByteBuf retained = original.retainedDuplicate();
ChannelFuture future = ctx.writeAndFlush(original);

future.addListener((ChannelFuture completed) -> {
    try {
        recordBytes(completed.isSuccess(), retained.readableBytes());
    } finally {
        retained.release();
    }
});
~~~

`retainedDuplicate()` increments the reference count while sharing the underlying memory; it **does not** copy data independently. For telemetry that only needs the byte count, capture the integer size **before writing** to avoid keeping a `ByteBuf` alive longer than necessary.

### 9.2. Offloading Work Asynchronously

If input arrives via `SimpleChannelInboundHandler<ByteBuf>` and a callback will process it later, the default handler normally auto-releases the inbound message after `channelRead0`. To use it on another thread, copy the payload or retain it properly before the callback finishes.

A Promise completing with failure or cancellation does not automatically free every `ByteBuf` sitting in **the application's own queue**. Whoever owns the queue must release messages it still owns upon timeout, cancellation, or channel closure.

## 10. Creating a Promise for an Asynchronous Business Task

Not every operation comes with a `ChannelFuture`. Suppose a service receives a TCP message and must invoke a **blocking** API on a separate pool. You can create a `Promise<String>` to represent the business outcome, separate from the write future for sending the response.

Conceptual pattern (Java 11+, Netty 4.1.x):

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.util.concurrent.Promise;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.RejectedExecutionException;

public final class AsyncBusinessBridge {
    private final ExecutorService workers;

    public AsyncBusinessBridge(ExecutorService workers) {
        this.workers = workers;
    }

    public void handle(ChannelHandlerContext ctx, String request) {
        // Promise uses the handler's executor: Netty will notify listeners
        // through that executor.
        Promise<String> result = ctx.executor().newPromise();
        Channel channel = ctx.channel();

        result.addListener(done -> {
            if (!channel.isActive()) {
                return; // Drop result for a closed connection.
            }

            if (done.isSuccess()) {
                String reply = result.getNow();
                channel.writeAndFlush(reply + "\n");
            } else if (done.isCancelled()) {
                channel.close();
            } else {
                // Do not expose internal exceptions to the client.
                recordFailure(done.cause());
                channel.writeAndFlush("ERROR\n");
            }
        });

        try {
            workers.execute(() -> {
                try {
                    // May block, but is running on the worker pool.
                    String reply = performBlockingLookup(request);
                    result.trySuccess(reply);
                } catch (Throwable failure) {
                    result.tryFailure(failure);
                }
            });
        } catch (RejectedExecutionException overloaded) {
            result.tryFailure(overloaded);
        }
    }

    private String performBlockingLookup(String request) {
        // Simulated blocking API; replace with actual client/DB.
        return request.toUpperCase();
    }

    private void recordFailure(Throwable failure) {
        // Controlled metrics/logging without blocking the EventLoop.
    }
}
~~~

**Explanation:**

- `workers` is a business executor, **not** an I/O EventLoop group; in production use a pool with a bounded queue, timeouts, and an explicit shutdown path.
- Input is an already-decoded immutable `String`. If using `ByteBuf`, handle ownership before offloading.
- Creating the `Promise` via `ctx.executor().newPromise()` binds it to the executor used for the handler. Listeners mutating state or writing output must respect the application's owner-executor rules.
- `trySuccess/tryFailure` allows only one completion to win; when a concurrent timeout also fires, the losing branch must accept `try...` returning `false`.
- The example catches `Throwable` to ensure the worker does not miss completion, though production code should classify critical JVM errors, avoid swallowing fatal system errors, and manage shutdown policies properly.
- `channel.isActive()` is one guard; if a Channel hosts multiple business sessions over time, also verify **session/request identity** so responses are never sent for a superseded session.
- Business completion and write completion **are two distinct futures**. If you need to ensure the write completed, attach a listener to `channel.writeAndFlush(...)` as well.

### 10.1. When Do You Not Need to Create a Custom Promise?

If an API you call already returns a Future supporting listeners, usually attach a listener directly instead of wrapping it just for the sake of wrapping. A custom Promise is useful when **you are responsible for completing** an operation your application created or when combining multiple result sources.

Do not overuse Promises to turn every tiny synchronous call inside the EventLoop into a Future object: it adds complexity without providing real asynchrony.

## 11. Timeout and Cancellation: Must Be Designed Explicitly

An async operation can run too long. A Netty Future is not an automatic kill switch for everything underneath.

### 11.1. Application-Layer Timeout

You can pair a Promise with a deadline:

~~~java
Promise<String> result = ctx.executor().newPromise();

ScheduledFuture<?> timeout = ctx.executor().schedule(
    () -> result.tryFailure(new TimeoutException("Request timed out")),
    2, TimeUnit.SECONDS
);

result.addListener(done -> {
    timeout.cancel(false);

    if (done.isSuccess()) {
        // Use result.getNow() without blocking.
    } else {
        // Diagnose timeout/failure/cancel per policy.
    }
});
~~~

`ScheduledFuture` and `TimeUnit` come from `java.util.concurrent`; `Promise` comes from Netty. `TimeoutException` is also a JDK class. Merely failing the Promise on timeout **does not automatically cancel** the underlying DB query or socket, does not release queued buffers, and does not guarantee external tasks stop.

When the real work later finishes, `trySuccess` may return `false` because the Promise already timed out. You must handle late results and associated resources yourself.

### 11.2. cancel() Is Not Rollback

`future.cancel(...)` can request cancellation of a task if the Future type permits it, but:

- It does not guarantee already-written bytes are pulled back from the kernel or unseen by the peer.
- It does not guarantee a blocking task inside an external library stops.
- It does not reverse side effects, such as a record already written to a database.
- It does not replace protocol ACKs, idempotency keys, or application cancellation tokens.

For Channel I/O, many operations reach states where they are no longer cancellable past a certain point; always check the return value of `cancel` and the final state rather than assuming.

### 11.3. Do Not Retry Without Understanding Idempotency

A failed write Future **does not always prove the remote application never processed the request**. Automatically retrying a money transfer or order write without an idempotency key risks duplicate execution. A retry policy must distinguish:

1. Connection was not yet established;
2. Writing had not begun;
3. Part or all of a frame may have been sent;
4. Business ACK was already received;
5. Request state is indeterminate.

## 12. TLS Handshake and Listeners: TCP Connect Success Is Not Enough

When using `SslHandler` in a pipeline, TCP connect Future success only proves the **TCP connection** was established. The TLS handshake has its own Future:

~~~java
SslHandler ssl = ctx.pipeline().get(SslHandler.class);

if (ssl != null) {
    ssl.handshakeFuture().addListener(done -> {
        if (done.isSuccess()) {
            // TLS ready; proceed with application-level auth.
            onTlsReady(ctx.channel());
        } else {
            recordTlsFailure(done.cause());
            ctx.close();
        }
    });
}
~~~

`onTlsReady` and `recordTlsFailure` are illustrative methods. Register the listener once `SslHandler` has been properly added to the pipeline; some protocols have different handshake timing for client/server or StartTLS. Never send sensitive data based solely on `channelActive` or TCP connect success.

A TLS handshake failure may be emitted by Netty both via `SslHandshakeCompletionEvent` in `userEventTriggered` and via `handshakeFuture()`. These signals can correspond to the same failure; do not double-count them as two failed sessions for a single handshake.

## 13. TCP Server Example: Tracking Write Failures per Channel

The following Netty 4.1.x and Java 11+ example uses a UTF-8 line-based pipeline. Each client sends a line, and the server replies. When a write fails, the listener records a metric and closes the **failing child Channel**, without stopping the parent listener.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.LongAdder;

public final class FutureAwareEchoServer {
    private static final int PORT = 9000;

    private static final LongAdder WRITES_OK = new LongAdder();
    private static final LongAdder WRITES_FAILED = new LongAdder();
    private static final LongAdder CONNECTIONS_CLOSED = new LongAdder();

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        child.closeFuture().addListener(
                            (ChannelFuture f) -> CONNECTIONS_CLOSED.increment()
                        );

                        child.pipeline()
                            .addLast(new LineBasedFrameDecoder(4096))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String line) {

                                    ChannelFuture write =
                                        ctx.writeAndFlush(
                                            "echo: " + line + "\n"
                                        );

                                    write.addListener((ChannelFuture done) -> {
                                        if (done.isSuccess()) {
                                            WRITES_OK.increment();
                                            return;
                                        }

                                        WRITES_FAILED.increment();

                                        if (!done.isCancelled()) {
                                            Throwable cause = done.cause();
                                            // Production: bounded cause logging/metrics,
                                            // do not log payload.
                                            if (cause != null) {
                                                recordFailureType(cause);
                                            }
                                        }

                                        done.channel().close();
                                    });
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    // A single child error must not close the listener.
                                    recordFailureType(cause);
                                    ctx.close();
                                }
                            });
                    }
                });

            ChannelFuture bind = bootstrap.bind("127.0.0.1", PORT);

            // main thread may use sync() to manage startup.
            Channel listening = bind.sync().channel();

            System.out.println("Listening at " + listening.localAddress());
            listening.closeFuture().sync();

        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();

            // Print only from the management thread after stopping loops.
            System.out.println(
                "writeOk=" + WRITES_OK.sum()
                + ", writeFailed=" + WRITES_FAILED.sum()
                + ", connectionsClosed=" + CONNECTIONS_CLOSED.sum()
            );
        }
    }

    private static void recordFailureType(Throwable cause) {
        // Demo example: update metrics grouped by exception class.
        // Do not perform synchronous logging or dump large stack traces on EventLoop.
    }
}
~~~

### 13.1. Processing Flow in the Example

1. `ServerBootstrap.bind(...)` creates a Future for the listener; `sync()` is called only from the main thread.
2. Each accepted child gets its own pipeline and a listener attached to `child.closeFuture()`.
3. `LineBasedFrameDecoder` limits frames to 4096 bytes so TCP fragmentation is not confused with message boundaries.
4. The handler receives a String and calls `writeAndFlush` without calling `sync()`.
5. The write Future's listener distinguishes success from failure/cancel, updates metrics, and closes the failing child.
6. Child errors are classified via `exceptionCaught` or the appropriate listener; they **do not** by default shut down the entire server.
7. When a child closes, the closeFuture listener increments the closed-connection count. Do not infer the close reason from this Future alone.

### 13.2. Relationship to the Pipeline and ChannelPromise

In the example, the business handler calls `ctx.writeAndFlush(...)`. Because outbound flows toward head starting **before the current context**, `StringEncoder` must be added **before the business handler** in the pipeline. If a custom outbound handler rejects a String/`ByteBuf` without forwarding or failing the Promise, the write Future listener may never be notified.

### 13.3. Additions Needed for Production

- Track child channels to drain/close them during graceful shutdown; closing the listener does not guarantee children have finished sending responses.
- Connection limits, authentication/TLS, idle timeouts, `ByteBuf` ownership, and memory quotas.
- Check `channel.isWritable()`, queue length, and high/low watermarks to detect slow-reading clients.
- Use non-blocking metrics/logging to avoid introducing latency in listeners.
- For protocols needing business ACKs, track request IDs and separate timeouts.
- Run real integration tests covering connect, malformed frames, mid-stream client close, slow readers, and TLS failures.

## 14. Testing Listeners and cause() with EmbeddedChannel

`EmbeddedChannel` simulates a Netty pipeline without opening real sockets. It is ideal for verifying that a custom outbound handler **succeeds, rejects messages, completes Promises, and releases ByteBufs**.

### 14.1. Success Test

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

final class FutureSuccessTest {
    @Test
    void successfulWriteNotifiesListener() {
        EmbeddedChannel channel = new EmbeddedChannel();
        AtomicInteger notifications = new AtomicInteger();

        try {
            ChannelFuture write = channel.writeAndFlush("hello");

            write.addListener((ChannelFuture done) -> {
                if (done.isSuccess()) {
                    notifications.incrementAndGet();
                }
            });

            channel.runPendingTasks();

            assertTrue(write.isDone());
            assertTrue(write.isSuccess());
            assertEquals(1, notifications.get());
            assertEquals("hello", channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

`EmbeddedChannel` stores outbound messages in a test queue. Future success here only verifies **the simulated processing path**, not that bytes crossed the kernel TCP stack or were received by a peer.

### 14.2. Failure Test and Checking cause

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

final class FutureFailureTest {
    @Test
    void failedWriteNotifiesCauseAndReleasesBuffer() {
        IllegalStateException expected =
            new IllegalStateException("quota exceeded");

        ChannelOutboundHandlerAdapter reject =
            new ChannelOutboundHandlerAdapter() {
                @Override
                public void write(
                        ChannelHandlerContext ctx,
                        Object msg,
                        ChannelPromise promise) {
                    ReferenceCountUtil.release(msg);
                    promise.tryFailure(expected);
                }
            };

        EmbeddedChannel channel = new EmbeddedChannel(reject);
        AtomicReference<Throwable> observed = new AtomicReference<>();

        ByteBuf input = Unpooled.wrappedBuffer(new byte[] {1, 2, 3});

        try {
            ChannelFuture write = channel.writeAndFlush(input);

            write.addListener((ChannelFuture done) -> {
                if (!done.isSuccess() && !done.isCancelled()) {
                    observed.set(done.cause());
                }
            });

            channel.runPendingTasks();

            assertTrue(write.isDone());
            assertFalse(write.isSuccess());
            assertFalse(write.isCancelled());
            assertSame(expected, observed.get());
            assertEquals(0, input.refCnt());
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test intentionally **does not forward** the message; the handler releases the buffer itself and calls `promise.tryFailure(expected)`. The caller observes the **exact same exception object** in `cause()`. Omitting `promise.tryFailure` would leave the listener without completion; omitting the release would leak the `ByteBuf` on the rejection path.

### 14.3. What EmbeddedChannel Does Not Prove

`EmbeddedChannel` does not replace integration tests for:

- Real-socket TCP connect/bind;
- DNS, routing, and kernel send buffers;
- Socket resets and peer disconnects;
- End-to-end TLS handshakes;
- Slow readers, reconnect storms, and real backpressure;
- Multi-EventLoop thread scheduling in production.

Use simulated tests to verify **callback logic**, and loopback integration tests to verify real connections and timeouts/retries.

## 15. Observability: Know Which Operation Failed, Not Just That an Error Occurred

A production Netty service needs to identify failed Futures by **operation and cause group**, rather than merely counting total errors.

| Metric / Log Field | Practical Value |
|---|---|
| `operation=bind/connect/write/close/tls-handshake` | Distinguishes startup, I/O, and security layers |
| `outcome=success/failure/cancelled` | Avoids collapsing cancellations into network errors |
| `exceptionClass` or error group | Tracks timeouts, connection refused, closed, protocol errors |
| Transport (`nio/epoll/kqueue`) | Pinpoints runtime-environment-specific issues |
| Future completion latency | Detects slow connects/writes or queue backlogs |
| `Channel.isWritable()` / pending bytes | Observes outbound backpressure |
| TCP connections / reconnect attempts | Detects retry storms or connection drops |
| TLS handshake failures | Separates TCP success from security failure |

Do not use `ChannelId`, request ID, or per-client IP as labels on every metric series: cardinality can explode. Use those identifiers in controlled logs when tracing is needed, and never log tokens, secret payloads, or raw credentials.

### 15.1. Avoid Duplicate Metrics

A write error may show up in a write Future listener and again in `exceptionCaught`. When a metric must count "one request failed exactly once," attach request/operation state or an idempotent completion guard rather than blindly incrementing the same counter in every callback.

### 15.2. Preserve the Root Cause Chain

In internal logs, record the exception name and linked causes. For instance, `DecoderException` may wrap a specific parse error; `SSLException` may wrap a certificate error. When returning errors to clients, normalize error codes at the protocol layer instead of printing stack traces to users.

## 16. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "`writeAndFlush` returned, so the send succeeded." | Must observe `ChannelFuture`; success still does not mean a business ACK. |
| "`isDone() == true` means success." | Done covers success, failure, and cancellation. |
| "`cause()` always holds an exception." | Use on the failure branch; success/pending have no failure cause. |
| "If the Future is already done, `addListener` won't run." | Late-registered listeners are still notified via the executor. |
| "Listeners always run on the thread that called `addListener`." | Execution depends on the executor/Netty; do not assume a thread arbitrarily. |
| "Callbacks are a convenient place to wait on JDBC." | Blocking inside callbacks/EventLoops stalls multiple Channels. |
| "`closeFuture` tells you why the socket closed." | Mainly a closure signal; errors/close reasons must be recorded elsewhere. |
| "TCP connect success = TLS handshake success." | TLS has its own Future/events. |
| "`cancel()` retracts an already-sent request." | Does not guarantee undoing side effects or already-transmitted bytes. |
| "A Promise can call `setSuccess` multiple times." | One terminal outcome; use `trySuccess/tryFailure` and check when racing. |
| "Future failure automatically frees all queues and ByteBufs." | The application must manage resources it owns. |
| "`sync()` waits just a tiny bit, so calling it in a handler is fine." | Can deadlock or be rejected by Netty. |
| "Every failure should be retried immediately." | Must classify errors, apply backoff, and consider idempotency. |

## 17. Applied Exercises

### Exercise 1 — States and Cause

A `ChannelFuture` is successively in pending, success, cancelled, and failed states. Fill in the expected values of `isDone`, `isSuccess`, and `isCancelled`, and determine when `cause()` is valid for diagnostics. Explain why checking only `isDone()` is wrong.

### Exercise 2 — Fixing a Handler That Blocks the EventLoop

Snippet:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request)
        throws Exception {
    ctx.writeAndFlush(process(request)).sync();
}
~~~

Identify at least two issues (e.g., blocking `process` and `sync` inside the callback). Show how to replace them with short processing, an asynchronous listener, or offloading to an executor with a bounded queue.

### Exercise 3 — Connection Failure and Reconnect

A client connects to a server whose TCP port is down. Design logic with `ChannelFutureListener`: log the error, distinguish cancellation, close the old attempt Channel, schedule a retry with exponential backoff/jitter, and stop retrying on shutdown. Explain how to avoid scheduling twice from both connect failure and `channelInactive`.

### Exercise 4 — Distinguishing Two Completion Layers

A service sends an order-creation request and `writeFuture.isSuccess() == true`. Afterward, the connection drops before the client receives a business ACK. Explain why you cannot conclude the order was not processed; propose correlation IDs, idempotency keys, retries, and timeouts.

### Exercise 5 — Custom Outbound Handler

Write a `ChannelOutboundHandlerAdapter` that rejects messages exceeding a quota. The handler must:

1. Check the quota condition.
2. Release `ByteBuf` if dropping it.
3. Call `promise.tryFailure(...)` on the reject branch.
4. Call `ctx.write(msg, promise)` on the valid branch.
5. Never call `setSuccess` early and never release forwarded messages.

Use `EmbeddedChannel` to verify the listener sees the right cause and no buffers leak.

### Exercise 6 — Promise and Timeout Race

Two tasks race to complete a `Promise<String>`: a worker pool returns success and a timer reports timeout. Prove that only one of `trySuccess/tryFailure` can win; design cleanup for late results and timer cancellation when a result arrives.

### Exercise 7 — TLS Handshake

A TCP client connects successfully, but the server certificate is invalid. Describe the states of `connectFuture`, `SslHandler.handshakeFuture()`, `channelActive`, and how to avoid processing business messages before the handshake succeeds.

### Exercise 8 — Operational Error Table

For `BindException`, `ConnectException`, `ClosedChannelException`, `DecoderException`, and `SSLException`, indicate the operation/layer to observe, signals to capture, which errors may be retried, and which must fail fast. Do not answer "all IOExceptions are retryable" without considering the protocol and side effects.

## 18. Checklist for Production Netty

- [ ] Distinguish Futures used for observation from Promises used for completion.
- [ ] For `bind/connect/write/close`, keep the Future and attach listeners as needed.
- [ ] Check `isSuccess`, `isCancelled`, and `cause` in a sound order.
- [ ] Do not use `isDone` as the condition for connection success.
- [ ] Never call blocking `sync/await/get` inside an I/O EventLoop or a callback depending on it.
- [ ] Keep listeners short; offload heavy/synchronous work to a bounded executor.
- [ ] Handle connect failure separately from `closeFuture` of an already-connected Channel.
- [ ] Never infer from TCP connect success that TLS or auth is complete.
- [ ] Never complete a `ChannelPromise` yourself while Netty is handling the operation.
- [ ] Custom outbound handlers must forward or fail the Promise and release messages when dropping.
- [ ] Never release a `ByteBuf` already handed off to `writeAndFlush`.
- [ ] Have timeout/cancellation policies, handle late results, and avoid non-idempotent retries.
- [ ] Enforce backpressure, watermarks, bounded queues, and metrics by operation/cause.
- [ ] Test both Future success and failure with `EmbeddedChannel`, and test real sockets/TLS with integration tests.

**Conclusion:** Listeners and callbacks turn Netty Futures into a **non-blocking** I/O result observation mechanism. `ChannelFuture` tells you whether the operation succeeded, failed, or was cancelled; `cause()` enables diagnosing actual errors, while `ChannelPromise`/`Promise` should only be completed by the component responsible for the operation. Sound design also requires short callbacks on the `EventLoop`, proper `ByteBuf` and queue ownership, separating TCP/TLS/business readiness, and thoroughly testing failure paths before deployment.

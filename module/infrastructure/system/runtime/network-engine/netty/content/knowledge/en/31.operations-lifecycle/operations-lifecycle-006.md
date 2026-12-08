# Closing a Channel and Resolving Pending Promises

In Netty, a `Channel` represents a connection or a network endpoint. When an application closes a `Channel`, pending I/O operations may finish successfully, fail, or be canceled because the transport is no longer active. If the application merely calls `close()` without managing these outcomes, requests can be left dangling, business Promises can wait forever, and resources may fail to be released.

This lesson explains the `Channel` closing lifecycle, how Netty completes I/O-related `ChannelFuture`s, how to handle application-created Promises, and how to implement bounded shutdown. It is part of operations and lifecycle in the `RUNTIME_NETWORK_ENGINE_NETTY` module, where clients and servers must stop connections cleanly while keeping EventLoops unblocked.

## Objectives

After this lesson, you will be able to:

- Distinguish `Channel.close()`, `Channel.closeFuture()`, and lifecycle events in the pipeline.
- Explain what happens to pending writes when a Channel is closed.
- Identify Promises managed by Netty versus Promises managed by the application.
- Complete Promises safely when I/O operations and close events happen concurrently.
- Design a procedure to stop accepting work, await writes for a bounded duration, and then close the Channel.
- Avoid deadlocks and avoid blocking the EventLoop during shutdown.

## 1. Closing a Channel Is an Asynchronous State Transition

A Channel typically moves through states of being registered with an EventLoop, active, and inactive. For a TCP connection, a Channel usually becomes active after the connection is established or after the server accepts the connection. When the transport closes, the Channel ceases to be active; afterward the Channel may be deregistered from the EventLoop.

These states carry different meanings:

| State or API | Meaning |
|---|---|
| `isOpen()` | The Channel has not been closed at the transport level. |
| `isActive()` | The Channel is active as defined by the transport. For TCP, this usually corresponds to an established connection. |
| `isRegistered()` | The Channel is currently registered with an EventLoop. |
| `close()` | Requests Netty to close the Channel and returns a `ChannelFuture` to track the close operation's outcome. |
| `closeFuture()` | Lifecycle future that completes only once the Channel has actually closed; suitable for observing closure from anywhere in the application. |

Do not use a one-off check of `isOpen()` or `isActive()` as a guarantee that the next operation will succeed. State can change right after the check, especially when multiple threads concurrently send data or request Channel closure. The final outcome of an operation must be read from its corresponding Future.

For example, `close()` does not mean the calling thread waited until the socket finished closing:

```java
ChannelFuture closeOperation = channel.close();

closeOperation.addListener(future -> {
    if (future.isSuccess()) {
        System.out.println("Channel closed");
    } else {
        System.err.println("Failed to close Channel: " + future.cause());
    }
});
```

The listener is invoked once the close operation completes. This keeps the calling thread from waiting synchronously.

## 2. Distinguishing Futures and Lifecycle Events

Netty uses Futures and Promises to represent results of asynchronous operations. A Future lets you observe a result; a Promise is a Future that its owner can complete via `setSuccess`, `trySuccess`, `setFailure`, or `tryFailure`.

| Component | Role When Closing a Channel |
|---|---|
| `ChannelFuture` | Tracks an operation tied to a Channel, such as `close()`, `writeAndFlush()`, or `connect()`. |
| `ChannelPromise` | Promise tied to a Channel, typically used by the pipeline and transport to report I/O results. |
| `Promise<T>` | General-purpose Promise for business results or application-managed work. |
| `channel.closeFuture()` | Notifies once that the Channel has closed, even when closure was initiated by another component. |
| `channelInactive()` | Pipeline event notifying that the Channel is no longer active. |
| `channelUnregistered()` | Pipeline event notifying that the Channel has been deregistered from its EventLoop. |

`closeFuture()` and the Future returned from `close()` are related but express two different intents. The Future from `close()` tracks a specific close request. `closeFuture()` is a lifecycle signal for other components to subscribe to the Channel closing, even if a peer, transport, or another management component initiated the close.

Handlers can use `channelInactive()` to stop connection-bound activities, clear session state, or notify the application layer. `channelUnregistered()` reflects the Channel leaving the EventLoop. Do not treat these two events as drop-in replacements for `closeFuture()`: pipeline events suit logic inside the pipeline, whereas Futures suit lifecycle-management components outside the pipeline.

## 3. What Happens to Pending Operations?

### 3.1. Pending Writes

When calling `write()` or `writeAndFlush()`, Netty returns a `ChannelFuture`. The Future's result indicates whether the write succeeded or failed on Netty's side. Data may be sitting in the outbound buffer, waiting for transport write, or already handed to the OS.

If the Channel closes before a write completes, Netty fails pending write operations that the transport can no longer continue processing. A common cause is `ClosedChannelException`; depending on the transport and timing of the error, the specific cause may vary. Therefore, every important write needs a listener handling both success and failure branches.

```java
ChannelFuture writeFuture = channel.writeAndFlush(message);

writeFuture.addListener(future -> {
    if (future.isSuccess()) {
        System.out.println("Data was written via transport");
    } else {
        Throwable cause = future.cause();
        System.err.println("Could not complete write: " + cause);
    }
});
```

A write that has already completed successfully will not be retroactively flipped to failure just because the Channel closes afterward. However, a successful write does not prove the application on the other end received, decoded, or processed the message. For protocols needing application-level processing guarantees, use protocol responses or acknowledgements.

### 3.2. Other I/O Operations

Other asynchronous operations such as connect and bind have their own Futures. For `writeAndFlush()`, the returned Future tracks writing data through the pipeline and transport; the standalone `flush()` method only requests pushing already-written data down to the next layer and does not return a Future. When a Channel or transport can no longer perform an I/O operation, its corresponding Future reports failure. The caller must handle the result instead of assuming the request succeeded just because the method returned normally.

### 3.3. Application-Created Promises

Netty can complete Promises belonging to operations Netty manages. Netty does not automatically know the meaning of a business Promise created by the application, so closing a Channel does not automatically complete every such Promise.

For example, a request waiting for a response may hold a `Promise<Response>`. If the Channel closes before the response arrives, this Promise remains pending unless the application actively completes it. This is a common cause of requests hanging indefinitely or retaining references to closed sessions.

A business Promise can be linked to `closeFuture()`:

```java
import io.netty.channel.Channel;
import io.netty.util.concurrent.Promise;

import java.nio.channels.ClosedChannelException;

static Promise<String> newPendingOperation(Channel channel) {
    Promise<String> result = channel.eventLoop().newPromise();

    channel.closeFuture().addListener(ignored ->
        result.tryFailure(new ClosedChannelException())
    );

    return result;
}
```

When the business operation receives a result, it calls `result.trySuccess(value)` or `result.tryFailure(cause)`. If the Channel closes first, the listener attempts to fail the Promise. Both paths can execute nearly simultaneously, so use `trySuccess` and `tryFailure` so only one branch wins the completion race. Using `setSuccess` or `setFailure` in situations where completion may be attempted multiple times can cause the second attempt to throw because the Promise is already complete.

The Channel close listener is only one completion path. The application still needs to define clearly who owns the Promise, which timeout branch handles it, which response branch handles it, and where related resources are released. If the Promise represents a cancelable operation, clarify whether closing the Channel cancels the operation or merely prevents further sending/receiving on that connection.

## 4. Managing the Race Between Write and Close

A common bug occurs when a sending thread checks `channel.isActive()`, and then another thread closes the Channel before the write executes. Checking state beforehand does not eliminate this race.

```java
// Checking state provides no guarantee for the subsequent write call.
if (channel.isActive()) {
    channel.writeAndFlush(message);
}
```

A more reliable design is serializing send decisions and shutdown initiation on the Channel's EventLoop. For instance, a handler can transition state from `OPEN` to `CLOSING` on the EventLoop; every send request is also submitted to the same EventLoop and accepted only while state remains `OPEN`. Thus, the order between accepting a write and starting closure is strictly determined.

A simple state model:

```text
OPEN
  | start shutdown, stop accepting new writes
  v
CLOSING
  | writes drained or deadline expired
  v
CLOSED
```

In the `CLOSING` state, the sending layer must reject new requests or return an explicit error to the caller. If a message was allocated and ownership has not yet transferred to the pipeline, the rejection path must release the message per reference-counting rules. Once `write()` is called and the message is handed to the pipeline, adhere to Netty's ownership rules and do not release it an extra time if the pipeline has assumed ownership.

`closeFuture()` can complete before or after a business component receives its own callback. Therefore, listeners must be idempotent: cleaning up sessions, canceling timers, or completing Promises must not fail if the same cleanup path is invoked from multiple events.

## 5. Immediate Close vs. Controlled Close

Immediate close fits when a connection has errored, violated protocol, or requires emergency termination. In that case, the application calls `close()` and handles the failed Futures.

Controlled shutdown fits when the server must stop accepting new requests while wanting already-accepted writes to finish. The procedure typically consists of:

1. Transition application state to `CLOSING` and stop accepting new requests or writes.
2. If the protocol has a session-termination message, send it and track the write Future.
3. Wait for pending writes to complete within a bounded deadline.
4. Once all writes finish, close the Channel. If the deadline expires, close the Channel to release the transport and accept that remaining operations fail.
5. Use `closeFuture()` or the close operation's Future to confirm the Channel lifecycle has ended, and only then clean up session state and continue shutting down shared resources.

A deadline is necessary because a peer may stop reading, the network may fail, or an operation may not finish within an application-acceptable window. Waiting forever lets a single Channel's shutdown pin threads, buffers, and resources for the entire service.

## 6. Example: Wait for Writes with a Deadline Then Close Channel

The example below accepts a stable snapshot of already-accepted write `ChannelFuture`s. Before calling this method, the application must stop submitting new writes to the Channel. Coordination runs on the EventLoop so ordering between waiting and closing remains consistent.

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.EventLoop;
import io.netty.util.concurrent.Promise;
import io.netty.util.concurrent.PromiseCombiner;

import java.util.ArrayList;
import java.util.Collection;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

static void closeAfterPendingWrites(
        Channel channel,
        Collection<ChannelFuture> pendingWrites,
        long timeout,
        TimeUnit unit) {

    EventLoop loop = channel.eventLoop();

    Runnable beginClose = () -> {
        if (!channel.isOpen()) {
            channel.close();
            return;
        }

        Promise<Void> allWrites = loop.newPromise();
        PromiseCombiner combiner = new PromiseCombiner(loop);

        // pendingWrites must be a stable collection while snapshotting.
        for (ChannelFuture write : new ArrayList<>(pendingWrites)) {
            combiner.add(write);
        }
        combiner.finish(allWrites);

        ScheduledFuture<?> deadline = loop.schedule(
            () -> channel.close(), timeout, unit);

        allWrites.addListener(done -> {
            deadline.cancel(false);

            if (!done.isSuccess()) {
                System.err.println(
                    "A write failed during shutdown: " + done.cause());
            }

            // Close both when drain succeeds and when a write fails.
            channel.close();
        });
    };

    if (loop.inEventLoop()) {
        beginClose.run();
    } else {
        loop.execute(beginClose);
    }
}
```

`PromiseCombiner` aggregates the results of write Futures into one composite Promise. When all Futures finish, the listener cancels the deadline and closes the Channel. If the deadline fires first, the Channel is closed immediately; pending writes afterward will be failed by Netty if the transport cannot proceed. The aggregate listener may still run later and call `close()` again; closing logic must tolerate repeated calls.

This example assumes `pendingWrites` contains only writes accepted prior to transitioning to `CLOSING`, and that the collection is not concurrently modified while snapshotting. In production applications, maintain the write list on the EventLoop or take the snapshot right at shutdown coordination. If producers keep sending new writes after the snapshot is taken, those writes are not part of the drained set.

For protocols with a closing message, include the closing message's Future in the drain procedure only after preceding messages have been queued in proper protocol order. For protocols requiring processing confirmation from the peer, await the business acknowledgement with its own deadline; the write Future only reflects local write outcome.

## 7. Tracking Closed Channels

A session-management component can register a listener on `closeFuture()` as soon as a Channel is created or inserted into a registry:

```java
channel.closeFuture().addListener(ignored -> {
    sessionRegistry.remove(channel.id());
    cancelSessionTimers(channel.id());
    failPendingRequests(channel.id(), new ClosedChannelException());
});
```

This snippet illustrates common responsibilities: removing the session from the registry, canceling timers, and failing pending requests. Business helpers must be safe when called multiple times and must not block the EventLoop. If cleanup requires accessing a database or external service, offload potentially blocking work to an appropriate executor; the EventLoop should only perform fast coordination.

When managing multiple Channels, `ChannelGroup` provides a way to close a group of Channels and observe the combined result via `ChannelGroupFuture`. This is a helpful choice for servers managing multiple clients, though it still must coordinate with application state to stop accepting new requests and complete business Promises.

## 8. Mistakes to Avoid

| Practice | Problem | Remedy |
|---|---|---|
| Calling `close().sync()` inside a handler or EventLoop | The I/O thread may wait on work that the very same EventLoop must execute, causing deadlock or stalls. | Use listeners; wait synchronously only from an external coordinating thread when truly needed. |
| Checking `isActive()` only and assuming write will succeed | The Channel can close right after the check. | Handle the write Future and serialize send/close decisions. |
| Not completing business Promises when Channel closes | Callers wait forever and retain resources. | Tie Promises to `closeFuture()`, timeouts, or explicit cancellation mechanisms. |
| Treating write success as peer having processed data | Write Future is not an application-level acknowledgement. | Use protocol responses when processing confirmation is required. |
| Waiting for drain without a deadline | Shutdown can drag on indefinitely. | Set a deadline and close the Channel on expiration. |
| Cleaning up session from multiple listeners without idempotency | May remove or release the same resource multiple times. | Use lifecycle states and `try...` operations or ownership checks. |
| Running blocking I/O in listeners | EventLoop is occupied, affecting other Channels sharing the EventLoop. | Offload blocking work to a dedicated executor. |

Never call `await()`, `sync()`, or similar blocking operations from an EventLoop. Future listeners can run on the EventLoop, so listener bodies must also stay short and never wait on another Future that needs the same EventLoop to complete.

## 9. Testing Closing Behavior

`EmbeddedChannel` is useful for testing pipeline and lifecycle logic without opening real sockets. Tests should cover at least these cases:

- Close Channel with no pending writes; verify `closeFuture()` completes.
- Close Channel while a write has not completed; verify the caller receives failure or a final result matching the write's state.
- Create a custom business Promise, close the Channel, and verify the Promise completes only when application logic linking it to `closeFuture()` executes.
- Trigger a business response and a close event close together; verify only one outcome wins and cleanup callbacks do not run destructively twice.
- Test drain deadline: when write Futures finish before the deadline, the timer is canceled; when the deadline arrives first, the Channel is closed.
- Verify no listener calls `sync()` or runs blocking work on the EventLoop.

When testing reference-counted messages, assert `refCnt()` and ensure messages are released exactly once across every branch, including when writes are rejected because the Channel is closed. After each `EmbeddedChannel` test, release any remaining outbound messages using proper test cleanup so other tests are not polluted.

## 10. Practice Exercises

1. Write a handler with states `OPEN`, `CLOSING`, `CLOSED`. Upon receiving a shutdown command, the handler transitions to `CLOSING` on the EventLoop and rejects new writes.
2. Create one Promise per request awaiting response. When `closeFuture()` completes, fail all still-pending Promises with an appropriate connection-closed cause.
3. Track Futures from `writeAndFlush()`. Implement bounded shutdown and log separately writes that failed before the deadline versus writes failed due to the Channel closing at deadline expiration.
4. Write a test for the race between response arrival and Channel closure. Prove the Promise completes only once and the registry no longer contains the session after the Channel closes.
5. For a protocol with acknowledgements, compare when the write Future succeeds versus when the acknowledgement arrives. Explain why these two signals cannot substitute for one another.

## Conclusion

Closing a Channel affects all I/O operations still attached to the transport, yet does not automatically resolve all application-level business work. Track individual operation Futures, link custom Promises to Channel lifecycle, serialize sends and shutdown on the EventLoop, and set deadlines for drain procedures. Doing so allows applications to stop connections cleanly, release pending requests, and keep the EventLoop free to serve remaining active Channels.

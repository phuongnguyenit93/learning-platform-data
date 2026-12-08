# Never Wait on a Future from the Very EventLoop That Must Complete It

## 1. One Waiting Line Can Stall Every Connection

Netty lets you send data, connect, close a channel, or perform asynchronous work and receive a `Future` representing the outcome. Seeing that a future has `sync()` or `await()` methods, beginners sometimes write:

```java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    ChannelFuture result = ctx.writeAndFlush("HELLO\n");
    result.syncUninterruptibly(); // WRONG: running on the EventLoop.
    ctx.fireChannelActive();
}
```

The issue is not calling `writeAndFlush`, but performing a **synchronous wait inside an event loop callback**. Completing the write may require that very event loop to continue processing outbound I/O, socket events, and future notifications. If the event loop is blocked waiting for that outcome, the work needed to make the outcome complete may never run.

Several Netty Future/Promise APIs perform a check and can throw `BlockingOperationException` to warn of deadlock. However, not every wait has such a guard—especially when using `CompletableFuture.join()`, `CountDownLatch.await()`, or `Thread.sleep()`. In those cases, the program can genuinely hang or make other connections on the same event loop mysteriously slow.

**Core rule: Never perform a blocking wait on an EventLoop if the Future may require that EventLoop to complete.** In practice, avoid all blocking waits on I/O event loops, even when the future is completed from another thread, because waiting still delays the other channels and timers served by that event loop.

Within the `RUNTIME_NETWORK_ENGINE_NETTY` module, this principle connects directly to `Channel`, `ChannelPipeline`, `Bootstrap`, codecs, `ByteBuf`, reference counting, backpressure, TCP/UDP, TLS, and `EmbeddedChannel` testing. The goal is not only avoiding deadlock, but knowing how to **turn waiting into callbacks/continuations**, handle success–failure–timeout, and manage resource lifecycles when a channel closes.

## 2. EventLoop Works on an Event-Driven Model

One `EventLoop` typically coordinates many channels. On a standard event loop, I/O callbacks and queued tasks execute sequentially. One callback must finish before the event loop can serve the next item of work.

```mermaid
flowchart TB
    L["EventLoop thread"]
    A["channelRead for Channel A"]
    B["Task completing A's Future"]
    C["channelRead for Channel B"]
    D["Timeout timer for Channel C"]
    W["A calls future.sync()/await()<br/>waiting for B to complete"]
    X["B cannot run because EventLoop is stuck in A"]
    L --> A
    A --> W
    W --> X
    X -. "EventLoop never returns to queue" .-> B
    L -. "Also delayed or stalled" .-> C
    L -. "Also delayed or stalled" .-> D
```

If task B must run on the same event loop to complete the future, A waiting on B creates a **circular dependency**:

```text
Callback A is holding EventLoop
   -> A waits for Future F
      -> F only completes when EventLoop runs task B
         -> EventLoop must wait for A to return control before running B
            -> DEADLOCK
```

Even if B will run on another executor, waiting from A still blocks the event loop from handling I/O for A and other channels. Therefore, instead of asking "will this wait deadlock?", ask **"is there a way to receive the result when ready without holding the EventLoop?"**.

### 2.1. A Channel Usually Binds to One EventLoop

In Netty, a channel is usually registered to one event loop, and channel operations are dispatched through it. One event loop can serve multiple channels; it is not a dedicated thread per client.

Callbacks such as `channelActive`, `channelRead`, `channelReadComplete`, and `channelInactive` normally run on the corresponding context's executor. If the pipeline assigns a dedicated `EventExecutorGroup` to a handler, `ctx.executor()` can differ from `ctx.channel().eventLoop()`. That makes analyzing **who completes the future** all the more important.

### 2.2. Waiting and Registering a Callback Are Two Different Actions

| Action | Does the EventLoop Regain Control Immediately? | Typical Scenario |
| --- | --- | --- |
| `future.sync()` | **No** if future is not yet complete | Waiting on a coordinator thread outside the event loop |
| `future.await()` | **No** if future is not yet complete | Controlled waiting on a thread not serving I/O |
| `future.get()` | **No** if future is not yet complete | Avoid inside Netty callbacks |
| `future.addListener(...)` | **Yes**, registration does not block | Handling async I/O inside handlers |
| `future.isDone()` / `isSuccess()` | **Yes**, reads current state only | Instantaneous observation, does not wait for completion |
| `ctx.executor().execute(task)` | Usually **yes**, enqueues task onto executor | Marshaling state updates onto the owning executor |
| `CompletableFuture.thenApply(...)` / `whenComplete(...)` | Registration itself does not wait | Composing async work; must know which thread runs the callback |

A call to `isDone()` returning false does not mean you should immediately call `await()` next. In an event-driven model, **registering a listener and returning control** is the right direction.

## 3. What Are Netty Future, Promise, and ChannelFuture?

There are three types to understand properly:

- `io.netty.util.concurrent.Future<V>`: represents the result of async work, allowing observation of state, error, value, and listener registration.
- `io.netty.util.concurrent.Promise<V>`: a Future **that can be completed by the result producer** via `setSuccess/trySuccess` or `setFailure/tryFailure`.
- `io.netty.channel.ChannelFuture`: Future tied to a channel operation such as `bind`, `connect`, `write`, or `close`. It provides a reference to the channel and reports task completion on Netty's side.

`ChannelPromise` is the promise variant for channel operations. In many outbound APIs, Netty supplies the future/promise automatically so the caller does not have to create one manually.

| API | Purpose | Blocks Waiting? |
| --- | --- | --- |
| `future.addListener(listener)` | Registers logic to run when future completes | No |
| `future.isDone()` | Checks whether terminal state is reached | No |
| `future.isSuccess()` | Checks whether it succeeded | No |
| `future.cause()` | Reads failure cause if any | No |
| `future.getNow()` | Fetches current result without waiting | No; returns null if not ready yet |
| `future.sync()` | Waits for completion, then reflects failure per contract | **Yes** |
| `future.await()` | Waits for completion, does not replace checking success | **Yes** |
| `future.await(timeout)` | Waits up to a bounded duration | **Yes**, albeit bounded |
| `promise.trySuccess(value)` | Attempts to mark success | Non-blocking; returns false if already terminal |
| `promise.tryFailure(cause)` | Attempts to mark failure | Non-blocking; returns false if already terminal |

Netty's `Future<V>` is not identical to traditional `java.util.concurrent.Future<V>`: Netty adds listeners and non-blocking observation APIs. Even so, it includes waiting methods that must only be called from the right thread.

### 3.1. Future Only Observes; Promise Decides Completion

```java
import io.netty.util.concurrent.Promise;

// A Promise can be created on the executor managing the Channel/handler.
Promise<String> result = ctx.executor().newPromise();

result.addListener(future -> {
    if (future.isSuccess()) {
        String value = (String) future.getNow();
        System.out.println("Result = " + value);
    } else {
        System.err.println("Operation failed: " + future.cause());
    }
});

// When the producer actually has the result:
result.trySuccess("READY");
```

This snippet merely illustrates both sides of a Promise. In a real application, calling `trySuccess` comes from another I/O event, timeout, or worker callback, not necessarily right after registering the listener.

`Promise` is **not a way to "automatically run work."** Calling `newPromise()` does not schedule any task to produce a result; if nobody completes the promise, the future remains pending forever.

### 3.2. ChannelFuture Result Is Not a Business ACK

When code calls:

```java
ChannelFuture writeFuture =
    ctx.writeAndFlush("PAYMENT REQUEST\n");
```

If the future succeeds, Netty reports that the **local** write operation completed per its contract. That **does not prove** the remote side received, decoded, executed the transaction, or wrote to a database.

To know the server processed the request, the protocol needs a dedicated response/ACK, typically tied to a `requestId` and deadline. **Never turn a write future into a business success signal.**

## 4. Counterexample: Enqueuing a Task and Waiting on That Very Task

This is the clearest deadlock case:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    Promise<String> promise = ctx.executor().newPromise();

    // Task only runs once the executor gets a chance to drain its queue.
    ctx.executor().execute(() -> promise.trySuccess("OK"));

    // WRONG: callback is holding execution on that exact executor.
    promise.syncUninterruptibly();

    // Cannot rely on the next line ever executing.
    System.out.println("result=" + promise.getNow());

    ctx.fireChannelRead(msg);
}
```

When `channelRead` is running on `ctx.executor()`, a new task queued on that same executor cannot start until the current callback finishes. Yet the callback is waiting for that task's result.

In many Netty Future/Promise implementations, the wait detects `executor.inEventLoop()` and throws `BlockingOperationException` rather than hanging forever. That is a **protective guardrail**, not a reason to attempt waiting in production.

**Correct way:**

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    Promise<String> promise = ctx.executor().newPromise();

    promise.addListener(future -> {
        if (future.isSuccess()) {
            System.out.println("result=" + future.getNow());
        } else {
            ctx.fireExceptionCaught(future.cause());
        }
    });

    ctx.executor().execute(() -> promise.trySuccess("OK"));

    // Current callback finishes; executor gets to run the completion task.
    ctx.fireChannelRead(msg);
}
```

This only demonstrates the mechanism; if no real async work is needed, handling directly inside the callback is simpler. What matters is that **the future completes via a task, with no blocking wait holding the executor**.

### 4.1. Why Do Some sync Calls "Work"?

If the future **has already completed before** `sync()` is called, the wait can return immediately. A demo might happen to pass because writes are small or the connection state is favorable. Under slow networks, large outbound queues, or a busy event loop, the future may still be pending and that exact line becomes a severe bug.

Never write applications assuming "the future usually completes immediately" or "it works on dev so it will work in production."

## 5. Other Unsafe Ways to Wait

`ChannelFuture.sync()` is not the only hazard. Inside an event loop callback, avoid all of the following unless the result is guaranteed ready:

```java
// Counterexamples inside an EventLoop callback:
future.await();
future.awaitUninterruptibly();
future.sync();
future.syncUninterruptibly();
future.get();                   // Java Future can also block
completableFuture.join();       // CompletableFuture can block
latch.await();                  // Blocks thread
Thread.sleep(1000);             // Blocks thread without even a Future
while (!future.isDone()) { }    // Busy spin, starves completion task
```

Overloads with timeouts:

```java
future.await(5, TimeUnit.SECONDS);
latch.await(5, TimeUnit.SECONDS);
```

still **block the event loop while waiting**. A timeout does not make a blocking wait non-blocking; it merely caps how long it blocks in certain cases.

### 5.1. Netty Can Warn via BlockingOperationException

In several Netty Future/Promise mechanisms, waiting methods check whether the current thread is the executor expected to complete the future. When a hazard is detected, Netty can throw:

```text
io.netty.util.concurrent.BlockingOperationException
```

Treat this as an **execution-thread design bug**. Do not "fix" it by catching the exception and calling `await()` again, switching to `get()`, or switching to `CompletableFuture.join()`. Those approaches only remove the warning guardrail.

With Java `CompletableFuture` or ordinary synchronization primitives, there may be **no** deadlock detection tied to the EventLoop. Thus the absence of an exception proves nothing about code safety.

## 6. Correct Patterns: Using Listeners for bind, connect, and write

### 6.1. Asynchronous TCP Client Connect

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;

Bootstrap client = /* pre-configured bootstrap */;
ChannelFuture connectFuture = client.connect("127.0.0.1", 9000);

connectFuture.addListener((ChannelFutureListener) future -> {
    if (!future.isSuccess()) {
        System.err.println("Cannot connect: " + future.cause());
        return;
    }

    // Only use the channel after connection succeeds.
    future.channel().writeAndFlush(outboundMessage)
        .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
});
```

`outboundMessage` in the snippet is a message valid for the pipeline's encoder. If it is a reference-counted `ByteBuf`, decide its owner and release it if the connection fails or the request is cancelled **before submitting the message outbound**.

`connect()` returns a future; the callback processes the result later without keeping the coordinating thread blocked.

### 6.2. Sending Responses in an Inbound Handler

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, String command) {

    String response = "ACK:" + command + "\n";

    ctx.writeAndFlush(response).addListener(future -> {
        if (!future.isSuccess()) {
            System.err.println("Write failed: " + future.cause());
            ctx.close();
        }
    });
    // Return control immediately, no sync/await.
}
```

Write listeners are usually processed on the future/channel's executor mechanism. Keep the callback short; never perform synchronous database queries, wait on other futures, or run CPU-bound loops inside the listener.

**Do not assume the listener is always invoked at a distinct future moment.** If the future has already completed, Netty may notify the listener very early via its executor mechanism; code must be safe whether the result arrives immediately or later.

### 6.3. Starting the Server: Waiting on the Main Thread Can Be Valid

In console applications, this pattern is common:

```java
EventLoopGroup boss = new NioEventLoopGroup(1);
EventLoopGroup workers = new NioEventLoopGroup();
try {
    Channel listener = new ServerBootstrap()
        .group(boss, workers)
        .channel(NioServerSocketChannel.class)
        .childHandler(serverInitializer)
        .bind(9000)
        .sync()          // Main thread waits for bind, NOT the EventLoop.
        .channel();

    listener.closeFuture().sync(); // Main waits for server close.
} finally {
    boss.shutdownGracefully();
    workers.shutdownGracefully();
}
```

The snippet assumes valid imports and `serverInitializer`. It illustrates **which thread is calling the wait**, not that `sync()` is banned everywhere. When `main` or a non-event-loop management thread needs to await future completion, waiting can suit startup/shutdown.

In frameworks with their own lifecycle threads, attaching listeners is usually better than arbitrarily blocking a startup thread. Never use `main`'s `.sync()` pattern to justify calling `.sync()` inside `channelRead0`.

## 7. Complete TCP Server Example: Non-Blocking Write Future Handling

This example uses Netty 4.x, TCP NIO, and a **one UTF-8 line per command** protocol. Each request gets a response, yet no handler blocks on a future.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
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

public final class NonBlockingEchoServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LineBasedFrameDecoder(8192),
                            new StringDecoder(StandardCharsets.UTF_8),
                            new StringEncoder(StandardCharsets.UTF_8),
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String message) {
                                    ctx.writeAndFlush("ECHO:" + message + "\n")
                                       .addListener((ChannelFutureListener) future -> {
                                           if (!future.isSuccess()) {
                                               System.err.println(
                                                   "write error: " + future.cause());
                                               future.channel().close();
                                           }
                                       });
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Listening on port 9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully();
            workers.shutdownGracefully();
        }
    }
}
```

Using a TCP client that sends line-delimited text such as `PING\n`, the server replies:

```text
ECHO:PING
```

**Why does this code avoid deadlock?** `channelRead0` does not call `sync/await/get/join`. It sends the response, registers a listener to handle write errors, and promptly returns control to the event loop. Netty can keep performing outbound I/O, serving multiple connections, and completing write futures.

The example still needs frame limits, backpressure, proper timeouts, and TLS in production when handling sensitive data. Non-blocking is a **necessary condition**, not a guarantee that the server stays healthy under slow-reading clients.

## 8. Promise: Who Completes, Who Observes?

When an application wants to represent a business operation spanning multiple callbacks—such as a request–response with a correlation ID—it can create a `Promise<T>`.

A key principle to remember: **the component owning the state decides the final outcome; consumers only register listeners**.

```mermaid
sequenceDiagram
    participant H as Handler / EventLoop
    participant P as Promise
    participant R as Remote peer / external worker
    H->>P: Create Promise and register listener
    H->>R: Send asynchronous request
    Note over H: Callback returns immediately; no await
    R-->>H: Result or error
    H->>P: trySuccess or tryFailure
    P-->>H: Listener notified
    H->>H: Update state / send next response
```

Rules to protect Promises:

1. **Do not block waiting on the event loop.** Register `addListener(...)` or compose async callbacks.
2. **A Promise completes only once.** `trySuccess/tryFailure` returns false once terminal. When timeout and response arrive concurrently, use `try...` rather than assuming every completion is first.
3. **Do not complete two different outcomes for the same request.** Manage pending state with clear ownership.
4. **Do not leave promises pending forever.** Fail on timeout, channel inactive, shutdown, executor rejection, or request cancellation.
5. **Do not retain resources unboundedly through listeners.** Lambdas capturing context, payloads, tokens, or ByteBufs must have appropriate lifecycles.

### 8.1. Example Promise Receiving a Result from a Scheduled Task

```java
import io.netty.util.concurrent.Promise;
import java.util.concurrent.TimeUnit;

Promise<String> result = ctx.executor().newPromise();

result.addListener(done -> {
    if (done.isSuccess()) {
        ctx.writeAndFlush("RESULT:" + done.getNow() + "\n")
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    } else {
        ctx.fireExceptionCaught(done.cause());
    }
});

ctx.executor().schedule(
    () -> result.trySuccess("READY"),
    100,
    TimeUnit.MILLISECONDS
);

// Do not call result.sync(), result.await(), or result.get() here.
```

Here, the very executor used to schedule the delay completes the promise after the delay. Blocking inside the callback before the task runs would create a circular dependency; using a listener frees the event loop to run the task on schedule.

Note: if the channel closes before the timer fires, the application must cancel the timer or check lifecycle before writing, while failing/cancelling the promise per policy. The example intentionally focuses on the event-driven pattern rather than full lifecycle management.

## 9. Timeouts and Races Between Response, Error, and Cancellation

An RPC client may set a 5-second deadline for request ID 42. Three events can arrive close together: a successful response, a timeout, or channel closure.

```text
Request #42 -> PENDING
   |                    |                     |
   v                    v                     v
Response               Timeout              Channel inactive
   |                    |                     |
   └────────────┬───────┴─────────────────────┘
                v
      Only one branch claims completion authority
                v
           Promise terminal
```

Do not rely solely on `timeoutTask.cancel(false)`. If the timeout callback was already picked up to run, cancellation cannot undo the effects it already performed. Request state needs clear terminal transitions.

### 9.1. Example Managing Pending Requests on One EventLoop

The following class keeps pending requests by ID. Its methods are invoked on a single owning executor to avoid multiple threads mutating the `HashMap`.

```java
import io.netty.util.concurrent.EventExecutor;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.Promise;
import io.netty.util.concurrent.ScheduledFuture;

import java.nio.channels.ClosedChannelException;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class PendingResponses {
    private final EventExecutor owner;
    private final Map<Long, Pending> pending = new HashMap<>();

    public PendingResponses(EventExecutor owner) {
        this.owner = owner;
    }

    public Future<String> register(long id, long timeoutMillis) {
        requireOwner();
        if (timeoutMillis <= 0 || pending.containsKey(id)) {
            throw new IllegalArgumentException("Invalid timeout or duplicate id");
        }

        Pending entry = new Pending(owner.newPromise());
        pending.put(id, entry);

        try {
            entry.timeout = owner.schedule(() -> {
                // Whichever branch removes the entry first claims completion.
                if (pending.remove(id, entry)) {
                    entry.result.tryFailure(
                        new TimeoutException("Request " + id + " timed out"));
                }
            }, timeoutMillis, TimeUnit.MILLISECONDS);
        } catch (RejectedExecutionException rejected) {
            pending.remove(id, entry);
            entry.result.tryFailure(rejected);
        }

        entry.result.addListener(done -> {
            if (entry.timeout != null) {
                entry.timeout.cancel(false);
            }
        });

        return entry.result;
    }

    public boolean receive(long id, String reply) {
        requireOwner();
        Pending entry = pending.remove(id);
        if (entry == null) {
            return false; // Already timed out, channel closed, or unknown ID.
        }
        return entry.result.trySuccess(reply);
    }

    public boolean fail(long id, Throwable cause) {
        requireOwner();
        Pending entry = pending.remove(id);
        if (entry == null) {
            return false;
        }
        return entry.result.tryFailure(cause);
    }

    public void closeAll() {
        requireOwner();
        for (Pending entry : pending.values()) {
            entry.timeout.cancel(false);
            entry.result.tryFailure(new ClosedChannelException());
        }
        pending.clear();
    }

    private void requireOwner() {
        if (!owner.inEventLoop()) {
            throw new IllegalStateException("Use owner EventExecutor");
        }
    }

    private static final class Pending {
        final Promise<String> result;
        ScheduledFuture<?> timeout;

        Pending(Promise<String> result) {
            this.result = result;
        }
    }
}
```

**Key points of the example:**

- `register()` returns a **Future**, not exposing the `Promise` for arbitrary external completion. Only the tracker owns completion.
- The timeout callback, `receive()`, `fail()`, and `closeAll()` all run on the same executor, so entry removal gives a consistent terminal order.
- `trySuccess`/`tryFailure` prevent exceptions if another branch already completed it.
- The result listener cancels the timer when no longer needed; if a timeout has already occurred, cancelling the running timer does not flip timeout into success.
- When the channel closes, the caller must actually invoke `closeAll()` from the corresponding context, e.g. in `channelInactive`. Merely instantiating the class does not attach it to lifecycle events.
- Real applications should also bound pending request count, avoid reusing IDs too soon, verify response IDs, and handle late responses.

### 9.2. Proper Call Flow

Suppose the handler has a `PendingResponses tracker` created for **one channel**, with callbacks running on the owner executor:

```java
Future<String> reply = tracker.register(requestId, 5000);

reply.addListener(done -> {
    if (done.isSuccess()) {
        String payload = (String) done.getNow();
        // Do only short work; no await or blocking.
        handleResponse(payload);
    } else {
        handleFailure(done.cause());
    }
});

// Send request asynchronously without waiting on write Future.
ChannelFuture sent = ctx.writeAndFlush(encodeRequest(requestId));

sent.addListener(write -> {
    if (!write.isSuccess()) {
        // ChannelFuture listeners typically use the channel's event loop;
        // if owner executor differs, marshal back to owner.
        tracker.fail(requestId, write.cause());
    }
});

// When decoder receives valid reply with matching requestId:
// tracker.receive(requestId, decodedPayload);

// In channelInactive:
// tracker.closeAll();
```

`handleResponse`, `handleFailure`, `encodeRequest`, and `decodedPayload` are application-defined; this is a **workflow excerpt**, not a complete RPC program. If the tracker is owned by a `ctx.executor()` distinct from the channel event loop, the write listener must dispatch via `owner.execute(...)` rather than mutating the tracker directly.

**Write future and response future are two different futures.** Write future reports local write completion; `reply` succeeds only when a valid response arrives from the peer.

### 9.3. Timeout Does Not Mean the Remote Operation Was Cancelled

On timeout, the peer may still process the request or may already have committed business changes. `tryFailure(new TimeoutException(...))` only changes the waiting state **on the client**. If retrying automatically, you need an overall deadline and idempotency/correlation IDs to avoid doubling side effects.

For a `ByteBuf` kept for a pending request, track when ownership transferred into `writeAndFlush`; never release the same buffer on timeout after Netty took ownership. If retaining a separate copy for retries, free it once the request reaches a terminal state.

## 10. CompletableFuture and Blocking Work Outside the EventLoop

A practical problem: a handler needs to query a database using synchronous JDBC. Doing this stalls the entire event loop:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String key) {
    String value = jdbcRepository.findByKey(key); // WRONG if blocking.
    ctx.writeAndFlush(value + "\n");
}
```

It is equally wrong to use an async API and immediately call **join** on the event loop:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String key) {
    String value = CompletableFuture
        .supplyAsync(() -> jdbcRepository.findByKey(key), ioPool)
        .join(); // WRONG: still blocks on the EventLoop.
    ctx.writeAndFlush(value + "\n");
}
```

Here the work was handed to a thread pool, yet the event loop stays blocked waiting for the result. With `CompletableFuture.join()`, Netty does not necessarily detect the block to throw `BlockingOperationException`.

### 10.1. Offload and Marshal the Result Back to the Owning Executor

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class AsyncLookupHandler
        extends SimpleChannelInboundHandler<String> {

    private final Executor blockingIoPool;
    private final LookupRepository repository;

    public AsyncLookupHandler(
            Executor blockingIoPool,
            LookupRepository repository) {
        this.blockingIoPool = blockingIoPool;
        this.repository = repository;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String key) {
        // Pass only immutable String to thread pool, do not retain inbound ByteBuf.
        CompletableFuture<String> query;
        try {
            query = CompletableFuture.supplyAsync(
                () -> repository.findBlocking(key),
                blockingIoPool
            );
        } catch (RejectedExecutionException rejected) {
            ctx.fireExceptionCaught(rejected);
            return;
        }

        query.whenComplete((value, failure) -> {
            // Callback may arrive from another thread; marshal to owner executor.
            try {
                ctx.executor().execute(() -> {
                    if (!ctx.channel().isActive()) {
                        return; // Connection closed, drop late result.
                    }

                    if (failure != null) {
                        ctx.fireExceptionCaught(failure);
                        return;
                    }

                    ctx.writeAndFlush(value + "\n")
                       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                });
            } catch (RejectedExecutionException shuttingDown) {
                // Service shutting down: log/metrics and cleanup at management layer.
                // Do not wait for executor restart inside this callback.
            }
        });
    }

    public interface LookupRepository {
        String findBlocking(String key);
    }
}
```

**Lifecycle requirements for a real application:**

- `blockingIoPool` is an application-managed executor with bounded size and queue; never create a new thread pool per connection.
- The result may arrive after a timeout or after `channelInactive`. If the business operation has a deadline, use request state or a cancellation token to prevent late responses.
- If the inbound message is a `ByteBuf` instead of a `String`, do not pass its reference to another thread when the handler will auto-release it. Copy or retain and release in a controlled manner.
- Offloading **does not by itself solve** overload: enforce task quotas, bound outstanding work, and combine with backpressure.
- If the executor rejects tasks or is shutting down, define a policy to fail the request and free resources; the snippet above only illustrates the callback branch.

### 10.2. CompletableFuture's Thread Is Not the EventLoop by Default

`thenApply`, `whenComplete`, and callbacks without the `Async` suffix may run on the thread completing the future or the registering thread if the future already has a result. With `thenApplyAsync` variants, work is dispatched to the specified executor or the default executor.

Therefore, **never mutate per-channel state directly from an arbitrary callback thread**. When updating pipeline, session, or event-loop-owned pending maps or writing a response, marshal back to `ctx.executor()` or `channel.eventLoop()` as appropriate. Also never call `ctx.executor().execute(...)` unboundedly when downstream is slow or the channel has closed.

## 11. Cancellation, Shutdown, and Still-Pending Futures

Cancelling a future, closing a channel, and shutting down an event loop are related yet **not identical** operations.

| Operation | Effect to Understand | Must Not Assume |
| --- | --- | --- |
| `scheduled.cancel(false)` | Requests cancelling a timer that has not yet run / next run | That an already-started action is undone |
| `promise.tryFailure(cause)` | Terminates one operation's promise | That a request sent over the network was retracted |
| `channel.close()` | Starts closing the channel | That the peer received all pending bytes |
| `group.shutdownGracefully()` | Starts stopping the group's executors | That all pending business requests completed on their own |
| `future.cancel(...)` | Requests cancelling the future if supported | That all underlying system work stopped immediately |

### 11.1. If a Channel Closes Before the Promise Completes

Suppose a handler holds several requests awaiting responses. In `channelInactive`, fail/complete remaining pending requests per policy, cancel their timeout tasks, and clear the map. Never leave other threads or callbacks waiting forever.

```java
@Override
public void channelInactive(ChannelHandlerContext ctx) {
    pendingResponses.closeAll();
    ctx.fireChannelInactive();
}
```

If a result callback from a worker pool arrives late, it must check that the channel is still active and the request is still pending—never write to a new channel or re-complete an old promise.

### 11.2. Never Wait for Shutdown from the Very Event Loop Being Shut Down

An event loop callback must never do:

```java
group.shutdownGracefully().syncUninterruptibly(); // WRONG inside EventLoop.
```

Shutting down requires the event loop to finish work and terminate; waiting on shutdown inside that same event loop can deadlock. Instead, initiate shutdown and register a listener if you want to observe completion:

```java
group.shutdownGracefully().addListener(future -> {
    if (!future.isSuccess()) {
        System.err.println("Shutdown failed: " + future.cause());
    }
});
```

On a coordinator thread **outside** the group, waiting on the shutdown future can be appropriate if you must ensure the process stopped before exiting. If the application has multiple groups or pools, design shutdown ordering and I/O draining deliberately.

## 12. Backpressure, ByteBuf, and TLS: When a Future Has Not Completed Yet

On a TCP connection with a slow-reading client, `ctx.writeAndFlush(msg)` may return an incomplete future because data is still pending. **Waiting on the future via `sync()` inside a handler does not make the write finish faster**; it steals the event loop time needed to perform the write.

Instead:

- Observe `channel.isWritable()` and `channelWritabilityChanged()`.
- Use `WRITE_BUFFER_WATER_MARK` to get signals about Netty pending-write pressure.
- Limit uncompleted messages and bytes per channel; slow down or stop the producer when over quota.
- Attach a listener to the future to update pending counters, handle errors, and clean up requests.
- Do not keep using a `ByteBuf` after transferring ownership to the outbound path, unless explicitly retaining/copying with matching releases.

Example:

```java
ByteBuf outgoing = ctx.alloc().buffer();
outgoing.writeBytes(new byte[]{1, 2, 3});

ctx.writeAndFlush(outgoing).addListener(future -> {
    if (!future.isSuccess()) {
        System.err.println("write failed: " + future.cause());
        ctx.close();
    }
});

// Do NOT call outgoing.release() here after transferring ownership to Netty.
// Do NOT call future.sync() to wait for the buffer to be written.
```

If `SimpleChannelInboundHandler<ByteBuf>` wants to echo an inbound buffer, properly call `retain()`/`retainedDuplicate()` before the callback auto-releases the message. A listener does not turn an already-released buffer back into a valid one.

### TLS and Distinct Futures

With `SslHandler`, the future for **TLS handshake** and the future for **writing a message** are two outcomes with different meanings. On a TLS client, verify handshake success and certificate/hostname checks per policy; a successful write future does not prove handshake or application authentication succeeded.

Even with TLS in the pipeline, never call `handshakeFuture().sync()` from the event loop; use a listener:

```java
SslHandler ssl = ctx.pipeline().get(SslHandler.class);
if (ssl != null) {
    ssl.handshakeFuture().addListener(future -> {
        if (!future.isSuccess()) {
            ctx.close();
        }
    });
}
```

Illustrative code. When application data must be sent **only after handshake succeeds**, place the send action inside the success listener and handle timeouts/failures; never use a `sleep()` to "wait for TLS to settle."

## 13. TCP and UDP: Future Success Is Not Remote Confirmation

With TCP, `writeAndFlush`'s `ChannelFuture` reflects the local write operation, not a peer application response.

With UDP, `writeAndFlush(DatagramPacket)` returns a future that also observes only the local datagram send operation. UDP **has no delivery guarantee**, and a sent datagram can still be lost, duplicated, or arrive out of order.

Consequently, both TCP and UDP may need a **separate Promise for application ACKs** if the protocol demands processing confirmation. Especially with UDP, retries and timers must not be confused with Netty's write future.

| Event | TCP | UDP |
| --- | --- | --- |
| Write future succeeds | Local write completed per Netty | Local datagram send completed per Netty |
| Transport message boundaries | No; byte stream | Yes; per datagram |
| Remote processed business logic | Conclude only with matching response/ACK | Same |
| Can you block-wait on the EventLoop? | **No** | **No** |
| When an ACK deadline is needed | Per-request Promise/state | Per-datagram or transaction Promise/state |

## 14. Testing Without Blocking the EventLoop Using EmbeddedChannel

A test can prove listener logic runs after a task completes **without calling `sync()`/`await()`**. Do not write a test that "intentionally deadlocks for real" and hangs the test runner; instead verify coordination via the task queue and futures.

### 14.1. Non-Blocking Promise Completion Test

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.concurrent.Promise;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

class PromiseEventLoopTest {
    @Test
    void listenerObservesResultAfterEventLoopRunsTask() {
        EmbeddedChannel channel = new EmbeddedChannel();
        AtomicReference<String> observed = new AtomicReference<>();

        try {
            Promise<String> promise = channel.eventLoop().newPromise();

            promise.addListener(done -> {
                if (done.isSuccess()) {
                    observed.set((String) done.getNow());
                }
            });

            channel.eventLoop().execute(
                () -> promise.trySuccess("READY"));

            // Do not call promise.sync()/await()/get() on the EventLoop.
            channel.runPendingTasks();

            assertTrue(promise.isSuccess());
            assertEquals("READY", observed.get());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

In the example, `runPendingTasks()` is an `EmbeddedChannel` helper API to drive task execution in tests; it is **not a blocking wait to put into production handlers**.

### 14.2. Testing Promise Failure with a Listener

```java
@Test
void listenerObservesFailureWithoutAwait() {
    EmbeddedChannel channel = new EmbeddedChannel();
    AtomicReference<Throwable> failure = new AtomicReference<>();

    try {
        Promise<String> promise = channel.eventLoop().newPromise();
        promise.addListener(done -> {
            if (!done.isSuccess()) {
                failure.set(done.cause());
            }
        });

        IllegalStateException expected =
            new IllegalStateException("demo failure");

        channel.eventLoop().execute(
            () -> promise.tryFailure(expected));

        channel.runPendingTasks();

        assertTrue(promise.isDone());
        assertFalse(promise.isSuccess());
        assertSame(expected, failure.get());
    } finally {
        channel.finishAndReleaseAll();
    }
}
```

The second snippet is an additional method in the same test class, using the imports from the previous example.

### 14.3. Testing Inbound and Outbound with Listeners

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

import static org.junit.jupiter.api.Assertions.*;

class NonBlockingWriteTest {
    @Test
    void writeFutureUsesListenerWithoutSync() {
        AtomicBoolean writeCompleted = new AtomicBoolean();

        EmbeddedChannel channel = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new ChannelInboundHandlerAdapter() {
                @Override
                public void channelRead(
                        ChannelHandlerContext ctx, Object msg) {
                    ctx.writeAndFlush("ACK\n").addListener(done -> {
                        if (done.isSuccess()) {
                            writeCompleted.set(true);
                        }
                    });
                    ctx.fireChannelRead(msg);
                }
            }
        );

        try {
            channel.writeInbound("PING");
            channel.runPendingTasks();

            ByteBuf outbound = channel.readOutbound();
            try {
                assertNotNull(outbound);
                assertEquals("ACK\n",
                    outbound.toString(StandardCharsets.UTF_8));
                assertTrue(writeCompleted.get());
            } finally {
                if (outbound != null) {
                    outbound.release();
                }
            }

            // Inbound message was forwarded so the test reads it to consume.
            assertEquals("PING", channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

This test verifies the pipeline and future listener; **it does not prove the kernel TCP socket sent or received in time**. For TLS, backpressure, and real networks, separate integration and load tests are required.

### 14.4. Recommended Test Matrix

| Scenario | Expectation |
| --- | --- |
| Promise completed by task on same EventLoop | Listener observes result, no blocking |
| Promise fails | Listener receives `cause()`, request does not hang |
| Response arrives before timeout | Only success; timeout cancelled/no effect |
| Timeout fires before response | Only failure; late response properly ignored |
| Channel closes while pending | All requests fail/cancel per policy |
| Write future fails | Listener handles error and frees resources |
| External executor returns result after channel close | Does not write to old channel or revive session |
| External executor rejects task | No promise, queue, or ByteBuf leak |
| Slow-reading client | Does not block event loop, pending writes bounded |
| Multiple Channels on one EventLoop | One slow request does not stall another channel's callbacks |
| TLS handshake fails | Listener receives error, no business data sent in invalid state |
| UDP datagram send succeeds | Not equated with peer ACK |

## 15. Diagnosing BlockingOperationException and Event-Loop Starvation

When stack traces show `BlockingOperationException` or requests freeze after `channelRead`, inspect call paths for:

- `ChannelFuture.sync()`, `await()`, `get()` inside a handler or listener.
- `Promise.syncUninterruptibly()` when the producer also runs on the same executor.
- `CompletableFuture.join()`, `FutureTask.get()`, `CountDownLatch.await()`, `Thread.sleep()`.
- Code calling synchronous JDBC/HTTP or holding long locks.
- Busy spinning on `isDone()` until a future finishes.
- Callbacks calling `shutdownGracefully().sync()` from the very event loop needing shutdown.

### 15.1. A Systematic Investigation Method

1. **Identify the held thread:** log thread name, channel ID, and running callback, without logging sensitive payloads.
2. **Identify who owns the Future:** bind/connect/write/TLS future, business Promise, or another executor's future?
3. **Identify who completes it:** current event loop, another event loop, worker pool, or peer callback?
4. **Draw the dependency:** if the callback holds EventLoop A yet the result requires a task also running on A, that is a waiting cycle.
5. **Replace waiting with listeners:** check success/failure/timeout branches and cleanup logic.
6. **Measure event-loop lag:** monitor callback duration, queue delay, pending task count, and actual timeout latencies.
7. **Test many connections:** simulate slow peers, late requests, mid-flight channel closes, and executor rejections.

Useful logging inside a handler:

```java
boolean onOwnerExecutor = ctx.executor().inEventLoop();
System.out.println("handler executor thread=" +
    Thread.currentThread().getName() +
    ", inEventLoop=" + onOwnerExecutor);
```

This is a contextual check; it is **not** a workaround to bypass deadlock by calling `sync()` whenever `inEventLoop()` is false. The current thread may still be serving other critical requests or resources and be unsuitable to block.

### 15.2. Never "Fix" by Spawning a New Thread per Request

Spawning a thread just to wait on a Future and report back may avoid blocking the event loop immediately, yet it consumes excessive threads and stack memory and becomes uncontrollable under high request rates. Prefer continuations/listeners. If integrating a blocking library is unavoidable, use a **managed, bounded** executor paired with timeout, backpressure, and shutdown policies.

## 16. Design Principles for Code Review

| Review Question | Good Design |
| --- | --- |
| Does the callback call `sync/await/get/join`? | No blocking waits on the EventLoop |
| Which executor completes the Future? | Clear owner, no circular waiting |
| Are both failure and cancellation handled? | Yes, not just the success branch |
| Does the request have a deadline and cleanup? | Timeout/close handling and a single terminal state |
| Does the listener perform blocking work? | No; short callback, heavy work offloaded to suitable executor |
| Does a worker-pool callback mutate channel/session directly? | Marshals back to owner executor and checks session validity |
| Is a write future mistaken for an ACK? | Distinguishes local write outcome from business response |
| Is a `ByteBuf` held across an async boundary? | Explicit retain/copy/release/ownership |
| How does the producer react when the channel is not writable? | Quotas, backpressure, and overload policy |
| What happens to pending Promises when the channel closes? | Fail/cancel, free timers and resources |
| Are completion order and timeout races tested? | Tests both success-before-timeout and timeout-before-success |

### Four Concise Rules

1. **The EventLoop handles events; it does not sit waiting on Futures.**
2. **Listeners/continuations process outcomes; Promises represent single-shot completion state.**
3. **Blocking tasks run on an appropriate executor; results return to the owner executor within lifecycle bounds.**
4. **A write future is not an ACK; timeouts/cancellations do not erase effects that already occurred on the peer.**

## 17. Self-Check Questions and Exercises

1. Why can calling `promise.sync()` right after `ctx.executor().execute(() -> promise.trySuccess(...))` inside the same `channelRead` deadlock?
2. What does `BlockingOperationException` prove, and why does switching to `CompletableFuture.join()` fail to fix the design flaw?
3. How does `future.isDone()` differ from `future.await()`?
4. In a TCP server, when is `bootstrap.bind(...).sync()` reasonable and when is it dangerous?
5. Why does a successful write future not prove the server processed the request?
6. If a Promise times out at the same time a response arrives, should you call `setSuccess` or `trySuccess`? How should pending state be structured?
7. If a `CompletableFuture.whenComplete` callback runs on a worker thread, what must you do before modifying channel session state?
8. In `SimpleChannelInboundHandler<ByteBuf>`, why shouldn't you pass the inbound buffer directly through `CompletableFuture` without retaining/copying?
9. When a handler needs blocking JDBC, why is `supplyAsync(...).join()` still unsafe?
10. If the peer reads slowly and the write future is incomplete, why does calling `sync()` make things worse?
11. On channel inactive, how should a Promise tracker handle timers and still-pending requests?
12. Why does a Promise completing with failure on the client not mean the server-side transaction rolled back?
13. When shutting down a group, should you call `shutdownGracefully().syncUninterruptibly()` from a callback belonging to that very group? Why or why not?
14. What can an `EmbeddedChannel` test verify about listeners and task queues, and what still requires socket integration tests?
15. For a UDP request with an application-defined ACK, why shouldn't you use the `writeAndFlush(DatagramPacket)` future as the transaction completion Future?

**Practice:** create an `EmbeddedChannel` with a handler that receives `PING`, schedules a task to complete a Promise, and registers a listener to send `PONG` without calling any blocking wait method inside the handler. Write tests for the success branch, failure branch, and channel closing before the task finishes. Next, add a request-ID tracker with timeouts; run tests for both orders—*response before timeout* and *timeout before response*—verifying only one terminal outcome occurs. Finally, integrate a simulated blocking repository on a bounded executor, marshal results back to the event loop, and test executor overload and slow-reading clients.

## 18. Key Takeaways

**Never wait on a Future with a blocking operation on the very EventLoop that must run the work to complete that Future.** A single `sync/await/get/join` can deprive the event loop of the chance to run essential I/O, tasks, timers, or callbacks; Netty may detect this and raise `BlockingOperationException`, whereas other wait mechanisms can hang outright. Inside handlers, use `addListener`, single-completion Promises, stateful timeouts, and asynchronous continuations. When integrating blocking operations, offload them to a bounded executor and return results to the proper owner executor. Always distinguish Futures for write/bind/connect from business ACKs, and manage `ByteBuf`, backpressure, and cleanup on channel closure. Handling results properly **without occupying the EventLoop** is the foundation for a Netty server serving many connections reliably.

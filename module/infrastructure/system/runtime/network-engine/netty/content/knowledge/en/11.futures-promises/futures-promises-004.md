# sync, await, and the Impact of Synchronous Waiting

In the **`RUNTIME_NETWORK_ENGINE_NETTY`** module, we learn how to build asynchronous network clients and servers with Netty, understanding `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports; practicing `ByteBuf` management, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and **avoiding blocking the event loop**. The **Futures and Promises** chapter explains how an application knows whether an I/O operation has completed.

This lesson focuses on two easily misused methods: **`sync()` and `await()`**. They allow a thread to **wait** for a `Future` to complete, yet when used inside Netty I/O callbacks, that wait can stall the system or cause a deadlock. To design asynchronous systems properly, we must clearly understand the difference between **initiating an operation**, **waiting for completion**, **observing the outcome**, and **continuing work without blocking**.

> **Core Principle:** `sync()`/`await()` can make sense at a `main` boundary, inside a test, or on a coordinator thread permitted to wait. Inside callbacks running on an `EventLoop`, prefer `addListener(...)`, asynchronous tasks, and state machines. **An API returning a Future does not mean the application is allowed to wait on that Future from any thread.**

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `io.netty.util.concurrent.Future<V>`, `Promise<V>`, `ChannelFuture`, and `ChannelPromise` in Netty.
2. Accurately explain `sync()`, `await()`, `syncUninterruptibly()`, and `awaitUninterruptibly()`.
3. Understand that `await(timeout)` returns **whether it has completed**, not whether I/O succeeded, and that a wait timeout **does not automatically cancel** the operation.
4. Handle failure/cancellation via `isDone()`, `isSuccess()`, `cause()`, and listeners.
5. Identify the risk of starvation/deadlock if waiting for a Future on the very EventLoop needed to complete it.
6. Write a Netty NIO server/client with controlled startup waiting in `main`, without blocking handlers.
7. Replace synchronous waits in handlers with callback-based `ChannelFutureListener` and `Promise`.
8. Design timeouts, shutdown, retries, backpressure, TLS handshakes, and `EmbeddedChannel` tests without losing `ByteBuf` ownership.

## 2. Future and Promise Are Not Two Names for the Same Thing

**`Future<V>`** represents the outcome of a piece of work that may be **pending**, **succeeded**, **failed**, or **cancelled**. Consumers of a Future care about the state and result of the work.

**`Promise<V>`** extends Future while providing APIs for the **owner of the work** to actively signal the outcome, such as `trySuccess(value)` or `tryFailure(cause)`. This makes it possible to combine multiple asynchronous events into a single outcome.

In Netty:

| Type | Tied to What Work? | Who Completes It? |
|---|---|---|
| `Future<V>` | General asynchronous task returning a value of type `V` | An Executor or a corresponding `Promise<V>` |
| `Promise<V>` | Future that can be completed via producer APIs | The component holding authority over success/failure |
| `ChannelFuture` | Outcome of a Channel-related operation like `bind`, `connect`, `write`, `close` | Netty transport/pipeline |
| `ChannelPromise` | Promise bound to a Channel, commonly used in outbound operations | Handler/transport upon completing the operation |

```mermaid
flowchart LR
    A["Netty API / producer"] --> B["Asynchronous operation"]
    B --> C["Future: pending"]
    C --> D["success"]
    C --> E["failure"]
    C --> F["cancelled (if permitted)"]
    C -. "addListener" .-> G["Callback on completion"]
    H["Promise: trySuccess / tryFailure"] -. "completes" .-> C
```

**A Future does not guarantee the operation will succeed.** A call to `bootstrap.connect(...)` may immediately return a valid `ChannelFuture`, only for the Future to complete later with `ConnectException` or `ConnectTimeoutException`. Conversely, `writeAndFlush(...)` may succeed at the Netty layer while the peer has not yet processed the message at the application layer.

### Asynchronous I/O Operation Does Not Equal Business Response

Suppose a client runs:

```java
ChannelFuture writeFuture = channel.writeAndFlush(message);
```

When `writeFuture.isSuccess() == true`, Netty has completed the write operation per the transport/pipeline contract. That **does not prove** the server read, decoded, authenticated, or committed the business action. If the application needs certainty that the peer processed it, design a correlated ACK/response using a request ID and a separate **business-layer** Future/Promise.

## 3. Key Netty Future API Table

| API | Question Answered | Caution |
|---|---|---|
| `isDone()` | Has the work reached a terminal state? | `true` can mean success, failure, or cancellation |
| `isSuccess()` | Did the work succeed? | `false` when pending or failed |
| `cause()` | What is the failure cause? | Interpret only together with `isDone()/isSuccess()`; does not replace checking cancellation |
| `isCancelled()` | Was the Future cancelled? | Not all I/O operations can be cancelled at every point |
| `getNow()` | Can a result be read immediately without blocking? | Value may be `null`; do not use it in place of `isSuccess()` |
| `addListener(...)` | Register a callback when Future completes | Callback must be short, avoid blocking, and handle exceptions |
| `removeListener(...)` | Unregister a listener if still applicable | Does not cancel the operation itself |
| `await()` | Wait **until** Future completes | Blocks calling thread; may throw `InterruptedException` |
| `await(timeout, unit)` | Wait up to a duration | Returns boolean **completed**, does not indicate success |
| `sync()` | Wait for completion and propagate failure if the operation failed | Blocks thread; must not be used on an EventLoop the Future depends on |
| `awaitUninterruptibly()` | Wait for completion without exiting on interrupt while waiting | May delay shutdown; do not use as default |
| `syncUninterruptibly()` | Wait and propagate failure without exiting on interrupt | May prolong blocking; use only with clear justification |

`ChannelFuture` returns the Channel-bound Future type, so chains such as `bootstrap.bind(...).sync().channel()` often appear in Netty examples. That is **intentional synchronous startup code** on the `main` thread; it is not a pattern to copy verbatim into `channelRead(...)`.

## 4. `sync()`: Wait and Propagate Failure Causes

`future.sync()` has two main behaviors:

1. **Blocks** the calling thread until the Future completes.
2. If the task fails, Netty **propagates the failure cause** to the caller per the Future exception contract; if it succeeds, the call returns the Future.

Example for a TCP server in the startup thread:

```java
ChannelFuture bindFuture = serverBootstrap.bind("127.0.0.1", 8080);

// Use only on main / a dedicated management thread.
Channel listener = bindFuture.sync().channel();
System.out.println("Server listening: " + listener.localAddress());
```

If the port is already in use, `sync()` does not return as if successful; it reports the error. The caller needs a `try/finally` block to close resources it owns, even when binding fails.

### sync Is Not What Produces the Result

Wrong mental model:

```text
bind() -> server is already running -> sync() is just for logging
```

Right:

```text
bind() -> returns a ChannelFuture, bind may still be pending
sync() -> current thread waits for outcome:
          - success => continue
          - failure => exception reporting the cause
```

If an application needs **conditional startup**, waiting on `main` can make the startup flow readable. But if the code is inside an EventLoop callback, waiting synchronously can prevent the EventLoop itself from running bind/connect/write/close or serving other Channels.

### sync Does Not Return a Business Value

For `ChannelFuture`, `sync()` does not produce a server response. For example, `channel.writeAndFlush(request).sync()` only waits for the write to complete. It **does not wait** for the peer to return a response, nor does it **automatically wait** for a TLS handshake or business ACK.

## 5. `await()`: Wait Without Automatically Throwing Operation Errors

`await()` waits for the Future to complete, with an **important difference from `sync()`**: if the work fails, `await()` does not automatically rethrow `cause()` like `sync()`. The application must **check the status itself**.

```java
ChannelFuture connectFuture =
    bootstrap.connect("127.0.0.1", 8080);

// Wait only on main / a thread permitted to block.
connectFuture.await();

if (connectFuture.isSuccess()) {
    Channel channel = connectFuture.channel();
    System.out.println("TCP connected: " + channel.remoteAddress());
} else if (connectFuture.isCancelled()) {
    System.err.println("Connect was cancelled");
} else {
    System.err.println("Connect failed: " + connectFuture.cause());
}
```

If you skip checking `isSuccess()` and immediately send data, the code may operate on an inactive Channel. This often happens when a developer switches from `sync()` to `await()` while keeping the mindset "no exception thrown means success."

### Quick Comparison

| Situation | `sync()` | `await()` |
|---|---|---|
| Future still pending | Blocks thread until complete | Blocks thread until complete |
| Future succeeded | Returns Future | Returns Future |
| Future failed | Propagates failure cause | Returns Future; **must inspect `isSuccess()/cause()`** |
| Waiting thread interrupted | Interruptible variant may throw `InterruptedException` | Interruptible variant may throw `InterruptedException` |
| Allowed inside an EventLoop to wait for an operation completing on that loop? | **No** | **No** |
| Blocks when Future is already complete? | No further wait needed, but listeners remain preferable for callback structure | No further wait needed, but listeners remain preferable |

In reality, both **are synchronous blocking wait APIs**. The name `await` sounds "async," yet it is unlike `await` in coroutine-based languages. In Java Netty, `Future.await()` **blocks the current thread** until completion or until the timeout/interrupt condition of the corresponding overload occurs.

## 6. `await(timeout)` and the Big Trap: true Does Not Mean Success

Netty has the overload `await(long timeout, TimeUnit unit)`, returning a boolean:

- `true`: the Future **completed** within the wait window, even if it completed **with failure or cancellation**.
- `false`: the Future had **not completed** when the wait expired.
- The call **does not cancel** the I/O and **does not turn** the Future into a failure simply because the calling thread ran out of wait time.

Correct example:

```java
ChannelFuture connectFuture =
    bootstrap.connect("192.0.2.10", 443);

boolean completed = connectFuture.await(2, TimeUnit.SECONDS);

if (!completed) {
    System.err.println("Local wait budget exhausted");

    // connectFuture may STILL be pending.
    // Choose cancel/close per policy; do not leave an orphan task.
    connectFuture.channel().close();
} else if (connectFuture.isSuccess()) {
    System.out.println("Connected");
} else if (connectFuture.isCancelled()) {
    System.err.println("Cancelled");
} else {
    System.err.println("Failed: " + connectFuture.cause());
}
```

The address `192.0.2.10` belongs to the documentation IP range; the snippet **illustrates how to check outcomes** and does not require external network connectivity while studying.

**Still run this wait only on a thread permitted to block.** To set a deadline inside an EventLoop, use a scheduled task + future listener, never `await(timeout)` in a handler.

### Wait Timeout, Connect Timeout, and Business Timeout Are Three Different Things

| Mechanism | What Does It Measure? | Does It Automatically Stop the Operation? |
|---|---|---|
| `future.await(2, SECONDS)` | Calling thread waits at most 2 seconds to see if Future completes | **No**, only the local wait expires |
| `ChannelOption.CONNECT_TIMEOUT_MILLIS` | Limits TCP connection time per Netty transport | On expiry Netty reports connect failure via its mechanism |
| `SslHandler` handshake timeout/future | Did TLS handshake complete or error? | Per TLS handler policy |
| Application response timeout | Request sent but business response not yet received | Application must mark request timed out and clean up |
| Overall deadline | Total time budget for DNS + TCP + TLS + request | Needs coordinated propagation/cancellation across stages |

Suppose `await(2s)` returns `false`, yet immediately afterward Netty connects successfully. Without close/cancel/generation-check logic, the application can leak an **unmanaged** connection. Conversely, calling `cancel()` alone without checking its result is insufficient: cancellation is not guaranteed to be available in every operation state.

### Race When Timeout and Completion Arrive Close Together

This can happen:

```text
t = 2000ms    await(timeout) returns false
t = 2001ms    connect Future succeeds on EventLoop
t = 2002ms    another thread requests close
```

Therefore, a timeout should transition the state machine to `TIMED_OUT`, cancel/close the appropriate Channel, and make the callback **check current state** before using the connection. Old operations need an ID/generation so they cannot interfere with a new reconnect attempt.

## 7. `syncUninterruptibly()` and `awaitUninterruptibly()`

The `Uninterruptibly` variants wait for completion **without exiting the wait merely because the thread is interrupted**. They can be useful in certain controlled shutdown/cleanup sections, yet they also make the application slower to react to stop requests.

| API | Blocks? | Propagates Operation Error? | Can Wait Until Completion Even If Interrupted? |
|---|---|---|---|
| `sync()` | Yes | Yes | No, may throw `InterruptedException` |
| `await()` | Yes | No | No, may throw `InterruptedException` |
| `syncUninterruptibly()` | Yes | Yes | Yes |
| `awaitUninterruptibly()` | Yes | No | Yes |

Do not use `Uninterruptibly` as a "fix" for every `InterruptedException`. When an application thread is asked to stop, interruption is an important control signal; code should normally **react**, restore the interrupt status if catching without rethrowing, or follow the shutdown policy.

```java
try {
    future.await(); // On a thread permitted to wait.
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    // Cancel or hand off cleanup per application policy.
    return;
}
```

This snippet is an excerpt inside a `void`-returning method where `future` was already declared. Do not use this wait inside an EventLoop handler, whether interruptible or uninterruptible.

## 8. Why Is Waiting Inside an EventLoop Dangerous?

In Netty NIO, each `EventLoop` executes I/O callbacks and queued tasks on its thread. One EventLoop can serve **multiple Channels**. If a callback blocks its thread, all Channels sharing that EventLoop are delayed.

```mermaid
sequenceDiagram
    participant C as TCP Channel A
    participant E as EventLoop #1
    participant F as ChannelFuture
    participant B as TCP Channel B
    C->>E: channelRead(A)
    E->>F: writeAndFlush(response)
    E->>F: sync() / await() waits for completion
    Note over E,F: EventLoop is blocked, unable to process needed I/O/tasks
    B->>E: channelRead(B) waiting to be handled
    Note over E,B: B's callbacks are delayed
```

If the Future being waited on **must complete via work running on that exact EventLoop**, a circular dependency forms:

```text
Callback A is occupying EventLoop
   -> A waits on Future F
      -> F only completes when EventLoop runs task B
         -> EventLoop must wait for A to return control before running B
            -> DEADLOCK
```

Even when B will run on another executor, waiting from A still blocks the event loop from processing I/O for A and other Channels. Instead of asking "will this wait deadlock?", ask **"is there a way to receive the result when ready without occupying the EventLoop?"**.

### Blocking the EventLoop Can Happen Even Without Calling sync/await

`Thread.sleep(...)`, Java `Future.get(...)`, synchronous REST/DB calls, `CountDownLatch.await(...)`, long-held locks, or heavy CPU work inside handlers can all cause starvation. Whether the Future is Netty or `CompletableFuture`, always examine **which thread is waiting** and **where the work completes**.

**There is no guarantee a pipeline write callback only affects its own Channel.** If the EventLoop is blocked, other Channels sharing that thread must also wait their turn.

## 9. Anti-Pattern: sync/await Inside channelRead

The following snippet looks simple, yet it is **architecturally wrong**:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // DO NOT COPY as production code:
    ChannelFuture written = ctx.writeAndFlush(msg);

    try {
        written.sync(); // Blocks the EventLoop if write Future is not done yet.
        System.out.println("Write done");
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        ctx.close();
    }
}
```

The handler extends `ChannelInboundHandlerAdapter`, so calling `writeAndFlush(msg)` transfers message ownership to the outbound pipeline. The example is wrong **because of the blocking wait**, not because it necessarily lacks a `release` on the success path. On write failure, ownership still depends on the pipeline; do not manually `release` the same message after handing it off.

**Fixed with a listener:**

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ChannelFuture written = ctx.writeAndFlush(msg);

    written.addListener((ChannelFutureListener) result -> {
        if (!result.isSuccess()) {
            System.err.println("Write failure: " + result.cause());
            result.channel().close();
        }
    });

    // Returns immediately; EventLoop continues serving other events.
}
```

Key differences:

- `writeAndFlush(...)` does not force the current thread to wait on the transport.
- `addListener(...)` only registers logic to run **when the Future completes**.
- The listener must execute quickly, avoiding `Thread.sleep`, blocking database calls, or calling `sync()` on another Future that needs the same EventLoop.
- If you need to report completion to a business Future, use a `Promise`/state machine instead of blocking the handler.

### Callbacks Must Also Handle Errors

Do not write:

```java
written.addListener(result -> {
    // Assuming everything went fine -> wrong.
    replyToCaller();
});
```

If the Future failed, `replyToCaller()` may falsely report success. Always check `result.isSuccess()` or pass `cause()` to the application according to policy. `replyToCaller` above is an illustrative application-defined method.

## 10. When Is `sync()` Reasonable to Use?

There are places **intentionally synchronous** to start up or tear down resources from a thread permitted to wait. For example:

```java
public static void main(String[] args) throws InterruptedException {
    EventLoopGroup boss = new NioEventLoopGroup(1);
    EventLoopGroup workers = new NioEventLoopGroup();

    try {
        Channel listener = new ServerBootstrap()
            .group(boss, workers)
            .channel(NioServerSocketChannel.class)
            .childHandler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    ch.pipeline().addLast(new MyServerHandler());
                }
            })
            .bind("127.0.0.1", 8080)
            .sync()             // In main, before using listener.
            .channel();

        listener.closeFuture().sync(); // main waits for stop request.
    } finally {
        workers.shutdownGracefully().syncUninterruptibly();
        boss.shutdownGracefully().syncUninterruptibly();
    }
}
```

`MyServerHandler` is an application-provided handler. The example shows **permissible wait sites**, not a complete server, and has no shutdown signal; stopping the program requires a mechanism to close the listener.

### Conditions for a Reasonable Synchronous Wait

1. The calling thread is **not** an EventLoop required to serve that Future.
2. The reason to wait is clear: startup barrier, integration test, or main shutdown.
3. Error handling is present when `sync()` throws, or `isSuccess()/cause()` is checked after `await()`.
4. Each stage has an appropriate time budget; do not wait indefinitely when business logic needs a deadline.
5. Ownership of `Channel`, `EventLoopGroup`, and tasks is managed if the Future fails.
6. Other Channels sharing the group are not shut down just because a single connection failed.

**Do not turn the `main` example into a handler.** `listener.closeFuture().sync()` keeps the server process alive by waiting **from main**; moving it into `channelActive(...)` risks blocking the EventLoop.

## 11. Complete Example: sync and await in the Right Places for TCP Echo

The following example uses the **Netty 4.1.x** API and Java NIO transport. All synchronous waits reside in `main`; handlers use `ChannelFutureListener`. The program creates a TCP server and a TCP client on loopback in the same JVM.

Protocol: each message is a UTF-8 line terminated by `\n`. `LineBasedFrameDecoder` recovers message boundaries; `StringDecoder`/`StringEncoder` convert between bytes and strings. The Echo server replies `echo: hello`.

Create `SyncAwaitEchoDemo.java`:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.CharsetUtil;

import java.net.InetSocketAddress;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class SyncAwaitEchoDemo {
    private SyncAwaitEchoDemo() {}

    private static void addCodec(SocketChannel channel) {
        channel.pipeline()
            .addLast(new LineBasedFrameDecoder(256))
            .addLast(new StringDecoder(CharsetUtil.UTF_8))
            .addLast(new StringEncoder(CharsetUtil.UTF_8));
    }

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup serverWorkers = new NioEventLoopGroup(1);
        EventLoopGroup clientWorkers = new NioEventLoopGroup(1);

        Channel listener = null;
        Channel client = null;
        CountDownLatch gotReply = new CountDownLatch(1);

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, serverWorkers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        addCodec(ch);
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String msg) {
                                    ctx.writeAndFlush("echo: " + msg + "\n")
                                        .addListener((ChannelFutureListener) f -> {
                                            if (!f.isSuccess()) {
                                                f.channel().close();
                                            }
                                        });
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable error) {
                                    System.err.println("Server error: " + error);
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            // sync(): in main; throws on bind failure.
            listener = server.bind("127.0.0.1", 0)
                .sync()
                .channel();

            int port = ((InetSocketAddress)
                listener.localAddress()).getPort();
            System.out.println("Server port=" + port);

            Bootstrap bootstrap = new Bootstrap()
                .group(clientWorkers)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        addCodec(ch);
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String reply) {
                                    System.out.println("Client got: " + reply);
                                    gotReply.countDown();
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable error) {
                                    System.err.println("Client error: " + error);
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            // await(): wait only in main, must check success/failure manually.
            ChannelFuture connected =
                bootstrap.connect("127.0.0.1", port);
            connected.await();

            if (!connected.isSuccess()) {
                throw new IllegalStateException(
                    "TCP connect failed", connected.cause()
                );
            }
            client = connected.channel();

            // sync(): waits for write completion from main, NOT business ACK.
            client.writeAndFlush("hello\n").sync();

            // CountDownLatch used in main to demo waiting for business response.
            if (!gotReply.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("No echo reply in time");
            }
        } finally {
            if (client != null) {
                client.close().syncUninterruptibly();
            }
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            clientWorkers.shutdownGracefully().syncUninterruptibly();
            serverWorkers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }
}
```

Illustrative output:

```text
Server port=49153
Client got: echo: hello
```

The OS-assigned ephemeral port will vary across runs.

**Why is this demo correct about where it waits?**

- `bind(...).sync()` and `connectFuture.await()` run in **`main`**, not inside Channel handlers.
- After `await()`, the program **checks `connected.isSuccess()`** and throws a clear error if connect failed.
- `client.writeAndFlush(...).sync()` in `main` waits for write completion; the **application response** is awaited separately via `CountDownLatch`.
- All `channelRead0` and `exceptionCaught` methods call **no** blocking APIs.
- `StringEncoder` precedes the business handler so `ctx.writeAndFlush(String)` passes through the outbound encoder in the right direction.
- Each accepted TCP child gets its own pipeline/handlers. This is not an unbounded send example, so producer backpressure for high-load streams is not implemented here.
- `finally` closes client, listener, and groups. Closing active server children in real applications needs its own shutdown policy if the program holds long-lived clients.

**Limitations:** this program is for learning and omits TLS, authentication, per-request timeouts, malformed peer frames, or ACK durability. A production integration requires a full connection manager and lifecycle.

## 12. Replacing Blocking with Listeners in Real Applications

A client service may need to connect to a remote endpoint, send a message, and return the result to its caller. Asynchronous structure:

```java
ChannelFuture connected = bootstrap.connect(host, port);

connected.addListener((ChannelFutureListener) connectResult -> {
    if (!connectResult.isSuccess()) {
        reportConnectFailure(connectResult.cause());
        connectResult.channel().close();
        return;
    }

    Channel channel = connectResult.channel();

    ChannelFuture written = channel.writeAndFlush(outboundMessage);
    written.addListener((ChannelFutureListener) writeResult -> {
        if (writeResult.isSuccess()) {
            onWriteAcceptedByTransport(channel);
        } else {
            onWriteFailed(writeResult.cause());
            channel.close();
        }
    });
});
```

`bootstrap`, `host`, `port`, `outboundMessage`, `reportConnectFailure`, `onWriteAcceptedByTransport`, and `onWriteFailed` are application-defined variables/methods; this is an excerpt illustrating flow, **not a complete Java class**.

**Note on `outboundMessage` ownership:** if the message is a `ByteBuf`, calling `writeAndFlush(...)` transfers ownership to the outbound pipeline. When connect fails **before writing**, the buffer may still belong to the application and must be released if no longer used. Never both hand the buffer to the pipeline and release that same reference yourself.

### Where Are Listeners Invoked?

`ChannelFutureListener` is dispatched by Netty according to the executor associated with the Future/Channel. Do not assume callbacks always run on the `main` thread that registered the listener. And although Netty runs listeners in their proper execution context, **do not assume callbacks from different kinds of Futures all share the same executor**.

When a listener updates mutable state belonging to a handler assigned its own `EventExecutorGroup`, use **`ctx.executor().execute(...)`** to marshal the update to the designed owner context. If the state belongs to the Channel's EventLoop, use **`channel.eventLoop().execute(...)`** while the Channel is registered and the group is active.

### Avoid Overly Long Callbacks

`addListener(...)` solves **blocking waits**, not slow work inside the callback itself. If the callback runs a long blocking DB query, the EventLoop is still occupied. Offload blocking work to an appropriate executor with a **bounded queue**, and transfer immutable results back to the owner executor upon completion.

## 13. Using Promise to Represent Business Results Instead of Waiting on a Write Future

Suppose you must handle a request across multiple async steps: send a message, wait for a response matching a request ID, and time out if none arrives. The write's `ChannelFuture` alone is insufficient. A `Promise<Response>` (or equivalent abstraction) can represent the **business result**.

### Producer Completes, Consumer Registers a Listener

Minimal example with `Promise<String>` on an `EventExecutor`:

```java
// This snippet runs on an existing EventExecutor.
Promise<String> response = ctx.executor().newPromise();

response.addListener(done -> {
    if (done.isSuccess()) {
        System.out.println("Business result: " + done.getNow());
    } else if (done.isCancelled()) {
        System.out.println("Business operation cancelled");
    } else {
        System.err.println("Business error: " + done.cause());
    }
});

// Later, when business processing finishes, e.g. in an appropriate callback:
boolean accepted = response.trySuccess("ACK request-42");
// If the Promise already timed out/cancelled earlier, accepted may be false.
```

Requires importing `io.netty.util.concurrent.Promise`; `ctx` is an existing `ChannelHandlerContext`. In real code, completion must be serialized with request state and verify that the response actually matches the request ID, rather than marking success just because the write future succeeded.

### `setSuccess` vs. `trySuccess`

| Promise API | Behavior When Promise Is Pending | When Promise Is Already Completed |
|---|---|---|
| `setSuccess(value)` | Marks success | May throw `IllegalStateException` if already completed |
| `trySuccess(value)` | Marks success, returns `true` | Returns `false`, does not overwrite result |
| `setFailure(cause)` | Marks failure | May throw if already completed |
| `tryFailure(cause)` | Marks failure, returns `true` | Returns `false` |
| `setUncancellable()` | Prevents cancellation per contract where appropriate | Does not replace application state machines/timeouts |

In systems with races between timeout and response, `trySuccess`/`tryFailure` ensures **an operation has only one terminal outcome**. However, a Promise only decides the **terminal state** of the Future; it **does not automatically cancel** still-running DB/HTTP/worker jobs and does not automatically clean up held `ByteBuf`s or request maps.

### Promises and Pending Requests

Common architecture:

```text
Client request:
    requestId = nextId
    pending[requestId] = Promise<Response>
    write requestId + payload
    schedule response timeout

On inbound response:
    read requestId
    remove pending[requestId]
    trySuccess(response)

On timeout:
    remove pending[requestId]
    tryFailure(timeout)

On channelInactive:
    fail all pending promises
    release owned buffers
    clear state
```

**Ownership of `pending` must be clear:** if the map belongs to the Channel EventLoop, both the timeout task and the inbound handler must mutate the map on the same executor; callbacks from worker pools must dispatch commands back to the owner. A completed Promise does not itself prove the remote client is still alive, and a timeout cannot turn a late result into a valid reply.

## 14. Scheduled Timeout Without Blocking the EventLoop

Instead of calling `await(5, TimeUnit.SECONDS)` inside a handler, use a scheduled task and a Promise:

```java
Promise<String> reply = ctx.executor().newPromise();

ScheduledFuture<?> timeoutTask = ctx.executor().schedule(
    () -> reply.tryFailure(
        new TimeoutException("Reply not received within deadline")
    ),
    5,
    TimeUnit.SECONDS
);

reply.addListener(completed -> {
    timeoutTask.cancel(false);

    if (completed.isSuccess()) {
        sendResultToCaller(completed.getNow());
    } else {
        handleFailure(completed.cause());
    }
});

// Later, when the handler receives the matching correlated response:
reply.trySuccess("response-for-request");
```

Requires importing `Promise`, `ScheduledFuture`, `TimeoutException`, `TimeUnit`; `sendResultToCaller` and `handleFailure` are illustrative application methods. This snippet demonstrates the **deadline mechanism** and omits the request ID registry, in-flight limit, close handling, and real cancellation.

Points to distinguish:

- `schedule(...)` **does not** block the EventLoop for 5 seconds; it schedules a `Runnable` to execute after the appropriate delay.
- If `reply` finishes earlier, the listener **cancels the timeout task** to avoid redundant work.
- If the timeout wins the race, `tryFailure` sets the failed state. A late response calling `trySuccess` will receive `false`.
- If the response arrives in time, `trySuccess` wins; the timeout afterward cannot overwrite the outcome.
- Even after the Promise fails, the network or worker operation may still be running; the manager must decide on close/cancel and cleanup according to ownership.

### Do Not Queue Responses Unboundedly

If every request creates a Promise, a timeout task, and holds a `ByteBuf`, a client can exhaust memory even **without** blocking the EventLoop. Bound in-flight count, pending bytes, request lifetime, and enforce drop/close/backpressure policies.

## 15. Write Future, Backpressure, and the Meaning of "Write Done"

`write(...)`, `flush()`, and `writeAndFlush(...)` are not the same:

- `write(msg)` puts the message into the outbound pipeline without **necessarily flushing**.
- `flush()` requests pushing pending writes through the transport as currently possible.
- `writeAndFlush(msg)` performs both operations.
- `ChannelFuture` reports the result of the **write operation**, not proof that the peer processed it.

An example avoiding waiting:

```java
channel.write(first);
channel.write(second);

ChannelFuture last = channel.writeAndFlush(third);
last.addListener((ChannelFutureListener) written -> {
    if (!written.isSuccess()) {
        System.err.println("Write error: " + written.cause());
        written.channel().close();
    }
});
```

`first`, `second`, and `third` are pipeline-compatible messages created by the application; if they are `ByteBuf`s, ownership transfers on each write call.

### Why Not Use sync() to Solve a Slow-Reading Client?

If the producer generates data faster than the network or peer reads:

```text
producer -> application queue -> Netty outbound pending -> OS socket -> peer
```

Waiting on `writeFuture.sync()` in the EventLoop does not fix the root cause. It impedes I/O and can deadlock. Instead use:

- `channel.isWritable()` and `channelWritabilityChanged(...)` to pause/resume the producer.
- `WRITE_BUFFER_WATER_MARK` to receive signals when pending outbound grows.
- Queue/in-flight/byte limits, smaller batches, and timeout/write-failure monitoring.
- In a TCP proxy, throttle the corresponding inbound source instead of pausing only the final stage while upstream queues keep growing.

**`isWritable() == false` does not automatically forbid every `write`.** Producers must actively throttle, and writability is not a hard cap over all application, TLS, and kernel buffers.

### Managing ByteBuf on Write Failure

Once a `ByteBuf` is handed to the outbound pipeline, Netty/the pipeline is responsible for releasing it per the message ownership contract. Do not automatically release the buffer again inside a failure listener by default. However, `ByteBuf`s **still sitting in an application queue because write was not called yet** must be released by the application on timeout/cancel/close.

In particular, when using `SimpleChannelInboundHandler<ByteBuf>`, inbound buffers are auto-released after `channelRead0` by default. When passing data to an async worker, copy or retain before the callback returns, and release symmetrically. Never place `await()` in a handler trying to "extend buffer lifetime": that is both blocking and the wrong ownership model.

## 16. TLS, DNS, and Different Future Stages

A production client may go through:

```mermaid
sequenceDiagram
    participant App as Client
    participant DNS as Resolver
    participant TCP as TCP Channel
    participant TLS as SslHandler
    participant Peer as Remote application
    App->>DNS: resolve hostname
    DNS-->>App: IP / failure
    App->>TCP: connect
    TCP-->>App: ChannelFuture success/failure
    App->>TLS: handshake
    TLS-->>App: handshakeFuture success/failure
    App->>Peer: send request
    Peer-->>App: application response/ACK
```

Calling `bootstrap.connect(...).sync()` waits only for the **connect Future**. It **does not ensure** DNS/TLS/request all finish within a single total deadline:

- DNS has its own resolution/cache/timeout mechanisms; lookup time should not be assumed wholly bounded by `CONNECT_TIMEOUT_MILLIS`.
- TLS requires `SslHandler` and observing `handshakeFuture()`/corresponding events. TCP `channelActive` does not mean TLS is ready per application policy.
- If the peer takes a while to reply, separate request timeout/ACK tracking is needed.
- When a system has a 10-second total budget, propagate remaining time across stages and handle cancellation/late callbacks, instead of giving every future its own 10-second timeout and blowing the deadline.

**Never use `sync()` to wait for the handshake inside an EventLoop callback.** Add a listener to the TLS handshake future, allow business traffic only after the handshake and required verification finish, and never disable certificate/hostname verification to avoid errors.

## 17. Cancellation, Shutdown, and Still-Pending Futures

A Future can be cancelled **if the operation permits**, yet three confusions must be avoided:

1. `cancel()` is not a command guaranteeing connections/workers stop immediately at every point.
2. An expired `await(timeout)` **does not automatically call `cancel()`**.
3. Cancelling a Future does not automatically free application resources, timers, pending request maps, or buffers outside Netty.

### When a Channel Closes Before a Write Future Completes

A pending write may transition to failure when the Channel closes. The listener must handle the failure and notify the request tracker if any; never leave business Promises stuck pending indefinitely.

```java
ChannelFuture writeFuture = channel.writeAndFlush(outbound);

writeFuture.addListener((ChannelFutureListener) result -> {
    if (!result.isSuccess()) {
        notifyPendingRequestFailure(result.cause());
    }
});
```

`notifyPendingRequestFailure` is an illustrative business function and should run on the executor owning the state. When the listener sees failure, the application protocol must still decide whether to retry the request; retrying writes does not itself guarantee exactly-once execution.

### Shutting Down EventLoopGroup

`group.shutdownGracefully()` returns a Future for stopping the group; its completion should be observed. Calling shutdown on a group **shared** by multiple Channels just because one connection failed will affect all other Channels. And never call `shutdownGracefully().sync()` from the very EventLoop thread that shutdown must terminate.

Pattern on the `main` thread:

```java
try {
    // Application startup and coordination.
} finally {
    group.shutdownGracefully().syncUninterruptibly();
}
```

If triggering shutdown from an EventLoop callback, request shutdown **asynchronously**, attach a listener, and let an independent owner/coordinator manage completion reporting instead of blocking the EventLoop.

## 18. Testing Futures/Promises with EmbeddedChannel

`EmbeddedChannel` runs a simulated pipeline and event loop in memory; it is useful for testing handler state/results, listeners, and promises, yet **does not fully simulate TCP connect/accept, Java NIO Selectors, OS buffers, or real networks**.

### Checking Success/Failure Without sync on the EventLoop

The example below creates a `ChannelPromise`, registers a listener, and intentionally completes it with an error:

```java
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;

import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;

public final class PromiseOutcomeCheck {
    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel();
        AtomicInteger notified = new AtomicInteger();

        try {
            ChannelPromise promise = channel.newPromise();

            promise.addListener(future -> {
                if (!future.isSuccess() &&
                        future.cause() instanceof IOException) {
                    notified.incrementAndGet();
                }
            });

            boolean first = promise.tryFailure(
                new IOException("simulated outbound failure")
            );
            boolean second = promise.trySuccess();

            channel.runPendingTasks();

            if (!first || second || !promise.isDone() ||
                    promise.isSuccess() || notified.get() != 1) {
                throw new AssertionError("Unexpected Promise behavior");
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

This test verifies that a Promise accepts only **one terminal outcome** and notifies its listener. It does not prove how a real TCP connection fails. Do not try to induce an actual deadlock in CI just to prove `sync()` is dangerous; it is better to test that your design has **no blocking calls in handlers**.

### Testing the Difference Between Completed and Success

```java
// After creating a valid simulated Future/Promise:
Promise<String> pending = executor.newPromise();

pending.setFailure(new IllegalStateException("simulated error"));

boolean done = pending.await(10, TimeUnit.MILLISECONDS);
if (!done || pending.isSuccess() ||
        !(pending.cause() instanceof IllegalStateException)) {
    throw new AssertionError("await completion != operation success");
}
```

`executor` is an `EventExecutor` created by the test and **shut down after the test**. Here the Future was already completed before `await`, so the call did not need to wait; do not use this `await` inside a real EventLoop handler.

**Integration tests are still needed:** successful bind / port in use, connect refused, connect timeout in a controlled network test, TLS handshake failure, early server close, write failure, and response timeout. For TCP timeouts, do not pick a random external IP and assert the result is always a timeout; the OS/firewall may immediately report connection refused or no route.

## 19. Production Diagnostics and Observability

When a Netty system appears to "hang" or latency spikes, inspect:

| Metric or Log | Meaning |
|---|---|
| EventLoop task delay / event processing lag | Are callbacks blocked or running too long? |
| Thread dumps at `sync()/await()/get()` | Is something waiting inside an EventLoop or worker pool? |
| `BlockingOperationException` | Sign of waiting on the wrong executor |
| `ChannelFuture.cause()` on bind/connect/write | Actual transport/pipeline failure |
| Pending request/promise count | Are operations left uncompleted on close/timeout? |
| Phase start-to-completion times | Distinguish DNS, TCP, TLS, write, and response |
| Remaining scheduled timers | Are timeout tasks cancelled when requests finish? |
| `Channel.isWritable()` and pending bytes | Are producers ignoring backpressure? |
| Active/inactive Channels, connect retries | Reconnect storms or socket leaks? |
| Buffer leaks and heap/direct memory | Are queues/`ByteBuf`s released on failures? |

Logs should include `operation`, `phase`, `channel.id()`, remote endpoint, attempt/generation ID, elapsed time, failure class, and correlation/request ID. Never log passwords, tokens, or sensitive payloads. Do not use `ChannelId` as a per-connection metric label when Channel counts are very high, as cardinality can grow uncontrollably.

### A Systematic Investigation Process

```text
1. Identify whether an EventLoop thread is busy/waiting.
2. Inspect stack traces: sync, await, get, sleep, blocking DB?
3. Find which Future the thread waits on and which executor must complete it.
4. Check for a circular dependency on the same EventLoop or handler executor.
5. Replace blocking waits with listeners/scheduled state machines.
6. Test errors, timeouts, closes, and overload across many Channels.
7. Monitor EventLoop lag + pending queues after the fix.
```

**Never just add more EventLoop threads** to mask a blocking handler. An improper wait remains dangerous for whichever Channels are assigned to that thread and can still deadlock on that loop.

## 20. Common Anti-Patterns

| Mistake | Consequence | Fix |
|---|---|---|
| `channel.writeAndFlush(msg).sync()` in `channelRead` | Can block EventLoop/deadlock | Use listener and return early from callback |
| `future.await()` and assuming success | Future can fail without throwing cause | Check `isSuccess()/cause()/isCancelled()` |
| `await(timeout) == true` interpreted as I/O success | True only means completed | Inspect outcome after completion |
| `await(timeout) == false` and abandoning the operation | Connection/task may finish late, leaking resources | Close/cancel, generation check, and cleanup |
| `syncUninterruptibly()` on the EventLoop | Blocks EventLoop and hinders shutdown response | Avoid all blocking inside callbacks |
| `Thread.sleep` to wait for TCP writable | Blocks I/O, does not restore throughput | `channelWritabilityChanged`, producer pause/resume |
| Using write future as a business ACK | Reports success at the wrong layer | Response Promise with correlation ID |
| Not checking failure in listener | Swallows errors, pending requests wait forever | Check outcome, fail promise, and close when needed |
| Calling `getNow()` on pending future and treating `null` as error | Confuses pending with null result | Check `isDone()/isSuccess()` |
| `Promise.setSuccess` in timeout/response race | May throw if already completed | `trySuccess/tryFailure` and explicit cleanup |
| Creating unbounded timers/Promises per request | Queue/memory growth, OOM | In-flight quota, deadlines, and byte limits |
| Shutting down shared `EventLoopGroup` on one connect error | Other Channels lose I/O capability | Let group owner manage lifecycle |
| Holding `ByteBuf` after callback without retain/copy | Use-after-release or leak | Clear ownership, release on proper branch |
| Promise callback runs on worker and mutates EventLoop state | Data race/wrong ordering | Marshal completion back to owner executor |
| TLS enabled yet only awaiting TCP connect | Using unverified/unhandshaked connection | Observe handshake Future with separate deadline |
| Retrying request after timeout without idempotency | Server may execute twice | Request ID, idempotency key, status check |

## 21. Practice Exercises

### Exercise A — Changing sync to await

In `SyncAwaitEchoDemo`, replace `server.bind(...).sync()` with `await()` on the `main` thread. Write all three branches: success, failure, and cancellation. Demonstrate why you cannot simply call `await()` and immediately announce the server is ready.

### Exercise B — Adding a Controlled Wait Timeout

For `bootstrap.connect(...)`, use `await(1, TimeUnit.SECONDS)` in an integration test on an independent thread. If the wait expires, request closing the Channel and ensure listeners do not use a late-arriving Channel. Compare with `CONNECT_TIMEOUT_MILLIS`. Do not test timeouts by blocking inside an EventLoop.

### Exercise C — Converting a Handler to Listeners

Starting from the anti-pattern in Section 9, remove `sync()` from `channelRead` and register a listener handling success/failure. Then build a server sending many small responses; observe that the EventLoop can continue serving other Channels.

### Exercise D — Promise for Business ACK

Design a request-response protocol with `requestId`. When sending a request, create a `Promise<Response>`, store it in a pending map, and schedule a deadline. On receiving a response with matching ID, complete the Promise and cancel the timer; on `channelInactive`, fail all pending entries. Verify a response arriving after timeout cannot succeed the operation a second time.

### Exercise E — High Load and Backpressure

Create a producer continuously sending data to a slow-reading server. Instead of calling `writeFuture.sync()` after each message, use byte/in-flight quotas, `isWritable()`, and writability events to throttle. Monitor queue size, throughput, EventLoop lag, and memory.

### Exercise F — TLS, Reconnect, and Shutdown

Design a state machine `RESOLVING → CONNECTING → TLS_HANDSHAKING → READY → CLOSING`. Each stage has its own Future/timeout plus an overall deadline. When a stage fails, close the Channel and decide whether retry is permitted; on shutdown, cancel timers and stop spawning new connects.

### Self-Check Questions

1. **What is the most important difference between `sync()` and `await()`?** `sync` waits and propagates operation errors; `await` waits but requires you to inspect the outcome manually.
2. **Does `await(3s)` returning `true` mean connect succeeded?** No. It only indicates the Future completed.
3. **Does `await(3s)` returning `false` automatically cancel connect?** No.
4. **Is `sync()` inside `channelRead(...)` acceptable if the Future is "usually fast"?** Not safe; the Future may be pending and depend on that EventLoop to finish.
5. **Should Netty's `BlockingOperationException` be handled by disabling deadlock checks?** No. Remove the blocking wait from the wrong execution context.
6. **Does write future success mean the server committed the message?** No. Separate business confirmation is required.
7. **Should you use `trySuccess` when a response races with a timeout?** Yes, because only one branch may complete the Promise; cleanup is still required.
8. **Does a Promise automatically cancel a worker job after timing out?** No. The application must manage tasks and resources.
9. **Is `syncUninterruptibly` any safer on an EventLoop than `sync`?** No, it still blocks the thread.
10. **Can `EmbeddedChannel` test real TCP network timeouts?** No; socket integration tests and a controlled network environment are required.

## 22. Pre-Use Checklist for sync/await

- [ ] Is the calling thread the EventLoop or handler executor that must complete the Future? If yes, **do not wait**.
- [ ] Do I truly need to wait at startup/test/main, or can I use `addListener`?
- [ ] Did I distinguish `isDone` from `isSuccess`, and cancellation from failure?
- [ ] Am I confusing `await(timeout)` with a connect/response timeout?
- [ ] On timeout, are late completion/cancellation/close handled by a state machine?
- [ ] Does the awaited Future belong to TCP connect, write, TLS handshake, or a business ACK?
- [ ] If the operation fails, which `Channel`, timers, Promises, and `ByteBuf`s must be cleaned up?
- [ ] Could shutdown affect other Channels sharing the same `EventLoopGroup`?
- [ ] Do callbacks invoke blocking I/O or mutate state belonging to another executor?
- [ ] Are pending queues/tasks and buffers **bounded** when a peer is slow or disconnects?

## 23. Summary

**Both `sync()` and `await()` wait synchronously**, yet **`sync()` also propagates the operation's error**, whereas **`await()` only waits and requires you to inspect the state yourself**. The `await(timeout)` overload reports **whether the Future has completed**, not success, and does not stop I/O when the wait expires.

In Netty, prefer **Future listeners, Promises, scheduled timeouts, and state machines** inside handlers/`EventLoop`s. Use blocking waits only at controlled boundaries such as `main` or integration tests, always ensuring cleanup. Keep **TCP connect, TLS handshake, write completion, and business confirmation** distinct, manage `ByteBuf` ownership along with backpressure, and test success, failure, timeout, close, and late callbacks. That is how you leverage Netty's asynchronous clients and servers without sacrificing stability over a single misplaced `sync()` or `await()`.

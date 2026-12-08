# Cancelling Futures and Limits on Operations That Have Already Started

In the **Futures and Promises** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module, an easily misunderstood issue is: **calling `cancel()` on a Future does not mean the physical task has definitely stopped**. When building asynchronous network clients and servers with Netty, a `Future` may represent an I/O operation's outcome, a `Promise` may be managed by the application, or a `ScheduledFuture` may represent a task awaiting a timer. All three can involve cancellation, yet **their actual effects and ability to interrupt already-started work differ**.

For example, a user cancels a request right after the client sends TCP data. The application can mark the request cancelled and discard any subsequent response, yet **it cannot guarantee retracting bytes already in the kernel, across the network, or already processed by the server**. Likewise, cancelling a Promise while a database task is running **does not automatically roll back the transaction**.

> **Core principle:** Cancelling a Future is primarily a **request to change completion state or stop work that is still cancellable**. To genuinely stop tasks, reclaim resources, avoid writing late responses, and maintain business consistency, you must design a **cancellation protocol** for each layer.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `io.netty.util.concurrent.Future`, `Promise`, `ChannelFuture`, `ChannelPromise`, and `ScheduledFuture`.
2. Correctly interpret the outcomes of `cancel(boolean)`, `isCancelled()`, `isDone()`, `isSuccess()`, and `cause()`.
3. Explain why `cancel()` returning `true` is not proof that the I/O operation was retracted or external work stopped.
4. State the meaning of the **uncancellable** state, especially for Channel operations that have entered a stage where Promise cancellation is disallowed.
5. Structure cancellation for scheduled tasks, request timeouts, executor jobs, and cleanup on `channelInactive`.
6. Avoid races between **completion**, **cancellation**, and **timeout**, without calling `sync()`/`await()` on the EventLoop.
7. Build a TCP server illustrating `Promise.trySuccess(...)` vs. `cancel(false)`, and test it using `EmbeddedChannel`.
8. Apply safe cancellation principles to `ByteBuf`, backpressure, TLS, request idempotency, and operations with side effects.

## 2. Map of Future Types in Netty

In Netty 4.x, several concepts carry the name "Future" yet cannot be used interchangeably without care.

| Type | Meaning / Object | Who Normally Completes It? | What to Understand About Cancellation |
| --- | --- | --- | --- |
| `io.netty.util.concurrent.Future<V>` | Netty-style async result supporting listeners and status queries | Executor/framework or Promise owner | `cancel(...)` acts strictly per the implementation's contract |
| `io.netty.util.concurrent.Promise<V>` | Future **completable** via `setSuccess/trySuccess/setFailure/tryFailure` | Component that created/manages the Promise | Can be cancelled if state permits; cannot transition to success afterward |
| `ChannelFuture` | Future for a Channel I/O operation like bind/connect/write/close | Netty transport/pipeline | Cancellability depends on operation and stage; not a pledge to undo completed I/O |
| `ChannelPromise` | Promise tied to a Channel operation | Netty or outbound handlers | May be marked **uncancellable** once I/O begins |
| `io.netty.util.concurrent.ScheduledFuture<V>` | Future of a task scheduled on a Netty executor | EventExecutor when due / running task | Cancelling helps while still queued; does not undo side effects already run |
| `java.util.concurrent.Future<V>` | JDK Future interface | ExecutorService / task implementation | `cancel(true)` may try interrupting the worker, without guaranteeing cooperative stop |
| `CompletableFuture<V>` | JDK completion stage | Caller or dependency completion | `cancel(true)` is not an automatic interrupt/abort mechanism for underlying work |

**Specifically:** `Promise` is not equivalent to `FutureTask`. A Promise is a **result-recording object**, not a running thread or interruptible computation itself. When a Promise is cancelled, the underlying task only stops if the application **explicitly wired** Promise cancellation to that task.

### 2.1. Distinguishing Completion from Side Effects

```mermaid
flowchart TD
    USER["Client / caller wants to cancel"] --> P["Future / Promise"]
    P -->|"cancel succeeds"| C["Completion state: CANCELLED"]
    P -->|"cancel fails"| X["Already completed or uncancellable"]
    C --> TASK["Actual task: timer / DB / socket / remote service"]
    TASK -->|"Only with dedicated stop mechanism"| STOP["Stop remaining stoppable work"]
    TASK -->|"Bytes sent / DB written / partially executed"| EFFECT["Side effects may still exist"]
```

The arrow from `CANCELLED` to "actual task" is a requirement **the application must implement**, not an automatic guarantee provided by every Future. That the client no longer wants the result is one thing; whether the server can stop processing and roll back is another.

## 3. What Does `cancel(boolean)` Actually Report?

Netty's Future interface inherits `cancel(boolean mayInterruptIfRunning)` from `java.util.concurrent.Future`.

```java
boolean accepted = future.cancel(false);

boolean done = future.isDone();
boolean cancelled = future.isCancelled();
boolean success = future.isSuccess();
Throwable cause = future.cause();
```

This is an illustrative snippet assuming `future` is a valid Netty `Future<?>`.

In common Netty Promise implementations:

- `cancel(false)` returns **`true`** when the Future/Promise transitions to the **cancelled** state successfully.
- `cancel(...)` returns **`false`** if it cannot be cancelled—for example, already completed, already cancelled earlier, or marked **uncancellable**.
- `isDone()` is `true` when the Future is in any terminal state, including success, failure, and cancellation.
- `isCancelled()` distinguishes cancellation from ordinary failures.
- `isSuccess()` is `false` for a cancelled Future.
- `cause()` on a cancelled Netty Promise is typically a `CancellationException`; when a Future completes successfully, `cause()` is typically `null`.

**Never use `isDone()` as a synonym for "succeeded."** A `done` Future can be failed or cancelled.

### 3.1. Meaning of the `mayInterruptIfRunning` Parameter

The parameter name leads learners to assume passing `true` will "stop the running thread." That is **not true for every Future type**.

- For `FutureTask` or certain `ExecutorService` tasks, `cancel(true)` may **request an interrupt** on the executing thread if the task is running. The task must cooperate to stop early; a blocking call that ignores interrupts can keep running.
- For **Netty DefaultPromise**, `cancel(boolean)` is a Promise state transition; the interrupt flag **does not turn a Promise into a controller for a business thread**.
- For `ChannelFuture`, never pass `cancel(true)` hoping to interrupt an **EventLoop thread**: an EventLoop can serve many Channels, and interrupting an I/O thread does not cleanly resolve running work anyway.
- For `CompletableFuture`, the interrupt parameter does not have the effect people often expect from `FutureTask`.

Hence we choose `false` in Promise/Netty scheduling cancellation examples to express "do not request thread interruption," **while still designing cleanup and discarding late results**.

### 3.2. Simple Promise State Example

```java
import io.netty.util.concurrent.Promise;
import io.netty.channel.EventLoop;

EventLoop loop = channel.eventLoop();
Promise<String> promise = loop.newPromise();

boolean first = promise.cancel(false);
boolean second = promise.cancel(false);
boolean completed = promise.trySuccess("too late");

System.out.println(first);               // true
System.out.println(second);              // false
System.out.println(completed);           // false
System.out.println(promise.isDone());    // true
System.out.println(promise.isCancelled());// true
System.out.println(promise.isSuccess()); // false
```

This snippet assumes `channel` is registered to an EventLoop and the newly created Promise is neither terminal nor uncancellable. Only the **first successful terminal state transition** is accepted. `trySuccess(...)` returns `false` instead of throwing an exception when the Promise is already cancelled.

Calling `setSuccess(...)`/`setFailure(...)` after cancellation normally throws `IllegalStateException` for trying to re-complete a terminated Future. In code with timeout/cancel/completion races, prefer `trySuccess(...)` or `tryFailure(...)` and check the return value.

## 4. The Uncancellable State: Not Every Future Permits Cancellation

`Promise.setUncancellable()` transitions a Promise into a state **disallowing cancellation** while **not yet completing** with success/failure. This is useful once an operation has begun and the framework must protect resource invariants.

```java
Promise<String> promise = eventLoop.newPromise();

boolean protectedState = promise.setUncancellable();
boolean cancelAccepted = promise.cancel(false);
boolean doneBeforeResult = promise.isDone();

promise.trySuccess("completed");
```

For a freshly created, uncancelled Promise:

| Observation | Expected Result |
| --- | --- |
| `setUncancellable()` | `true` |
| `cancel(false)` afterward | `false` |
| `isDone()` before result arrives | `false` |
| `trySuccess(...)` or `tryFailure(...)` | Can still complete with the actual outcome |

**Uncancellable does not mean the task runs faster or will succeed.** It only disallows transitioning to cancelled; the operation can still fail and complete with `cause()`.

### 4.1. Why Might Netty Need Uncancellable on ChannelPromise?

Some I/O operations enter a phase where the framework has already taken over handling the message/socket, mutated internal queues, or transferred `ByteBuf` ownership. In those stages, a Promise may be marked uncancellable so callers do not mistakenly think they can "pull" the operation out of the pipeline without cleanup.

For instance, on an outbound write, Netty may already hold the buffer and be trying to send it; flipping the Promise to cancelled at the caller's whim would conflict with buffer release responsibility and reporting the true outcome. Therefore, **never design application APIs assuming `ChannelFuture.cancel(...)` will return true**.

Crucial conclusion: `cancel() == false` **does not** prove the operation succeeded. It may be **still incomplete yet no longer cancellable**. If you must release a connection or discard results, continue observing the Future via listeners and perform cleanup per operation type.

## 5. Two Races: Completion and Cancellation

In asynchronous systems, at least three events can arrive close together:

1. Work completes: `promise.trySuccess(result)` or `tryFailure(cause)`.
2. User cancels: `promise.cancel(false)`.
3. Deadline timer expires: timeout callback cancels the request or reports failure.

Without coordination, you could send a response twice, access a released `ByteBuf`, or apply a business result even after the request expired.

```mermaid
sequenceDiagram
    participant IO as EventLoop / request
    participant JOB as Business task
    participant TIMER as Deadline timer
    participant P as Promise
    IO->>P: Create Promise
    JOB-->>P: trySuccess(result)
    TIMER-->>P: cancel(false)
    alt Success wins the race
        P-->>IO: isSuccess() = true
        Note over IO: Subsequent timer cancel cannot change outcome
    else Cancel wins the race
        P-->>IO: isCancelled() = true
        Note over IO: Late trySuccess returns false
    end
```

**A Promise has only one terminal state.** Yet completion state does not undo side effects: if a task already sent an email or committed to the DB before calling `trySuccess()`, even if cancellation wins the Promise completion race, the side effect may already have occurred.

### 5.1. Do Not Write Unsynchronized Check-Then-Act Code

```java
// Insufficient to handle a race across two executors:
if (!promise.isDone()) {
    promise.setSuccess(value);
}
```

Between `isDone()` and `setSuccess()`, another thread may call `cancel()`. If the Promise already terminated, `setSuccess()` can throw an error.

Use an **atomic terminal transition** on the Future state:

```java
if (!promise.trySuccess(value)) {
    // Request was already cancelled/failed/completed: late result.
    // Clean up any resources owned by value if needed.
}
```

Similarly, for errors:

```java
if (!promise.tryFailure(error)) {
    // Promise already terminated earlier; do not attempt second completion.
}
```

This resolves races over **Promise state**, yet does not automatically resolve races over external business state. Choose **one executor owning the Channel/request state**, or use synchronization and clear state-transition rules.

### 5.2. When Can a Listener Run?

With Netty Futures, `addListener(...)` is notified when the Future completes; if the Future already finished before the listener was attached, the listener is still notified via Netty's executor mechanism.

**Never rely on assuming a listener always runs inline right inside `cancel()`, or always runs on a specific thread regardless of implementation.** When mutating EventLoop-owned session state, use the appropriate executor and design idempotent cleanup. Never hold long locks in listeners and never call `sync()` waiting on that same executor.

## 6. Cancelling ScheduledFuture: Before Execution vs. After Execution

A scheduled task is the closest match to the intuition "cancelling means it won't run" **while it is still pending**.

```java
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

ScheduledFuture<?> reminder = ctx.executor().schedule(
    () -> System.out.println("Deadline reached"),
    10, TimeUnit.SECONDS);

// When the request finishes early:
boolean cancelled = reminder.cancel(false);
```

If `reminder` is still queued and cancellation succeeds, the callback need not run. Yet if its deadline just arrived and the task already started or finished, `cancel()` cannot **turn back already-executed lines of code**. Exact behavior of the cancel result depends on the implementation and race timing.

In particular, a scheduled task submitted to an `EventLoop` **must never perform long blocking work**. If a timer fires and blocks waiting on a socket or synchronous DB, calling `cancel(false)` from elsewhere will not make that blocking call non-blocking.

### 6.1. Cancelling a Promise Does Not Automatically Cancel a ScheduledFuture

Consider:

```java
Promise<String> request = ctx.executor().newPromise();

ScheduledFuture<?> job = ctx.executor().schedule(
    () -> request.trySuccess("done"),
    5, TimeUnit.SECONDS);

// Caller only cancels the Promise:
request.cancel(false);
```

The `request` Promise transitions to cancelled, yet `job` remains **an independent scheduled task**. Five seconds later, the executor may still run the callback, call `trySuccess`, and receive `false`. If `job` captures the Channel/context, it also holds an unnecessary reference during the wait window.

Therefore link cancellation at both levels:

```java
if (request.cancel(false)) {
    job.cancel(false);
}
```

When a result arrives first, cancel unneeded timers too; when the Channel closes, clean up all handles. In architectures with cancellation calls from multiple threads, centralize cleanup into a single request listener/owner so timeout, user cancel, and inactive paths never miss anything.

### 6.2. A Timer Is Not an Exact Absolute Deadline

`schedule(task, 3, SECONDS)` schedules the callback after a relative delay, yet **does not guarantee millisecond precision** if the EventLoop is busy. An expired timeout task can be delayed because another `channelRead` callback ran long. To enforce business time budgets, store a **monotonic-clock deadline** and re-check it at key completion points.

Actual I/O wait time, queue wait time, and executor processing time differ; overall request deadlines must cover all phases. `IdleStateHandler` is useful for detecting read/write idleness, yet **idle timeout differs from request deadline**, and `IdleStateEvent` does not itself cancel business work.

## 7. Cancelling ChannelFuture: Do Not Treat connect/write/bind Like Pure Java Tasks

`ChannelFuture` represents the outcome of a Channel operation. Different operations have different resource impacts:

| Operation | Typical Future | Why Is Cancellation Non-Trivial? |
| --- | --- | --- |
| `Bootstrap.connect(...)` | Connect `ChannelFuture` | Socket may be registering, connecting, or already connected; may need to close Channel |
| `ServerBootstrap.bind(...)` | Bind `ChannelFuture` | Server socket may already be bound/listening; stopping server requires actual `close()` |
| `channel.writeAndFlush(msg)` | Write `ChannelFuture` | Message may already be in outbound buffer, kernel, or on the wire |
| `channel.close()` | Close `ChannelFuture` | Close is a cleanup operation that must finish; do not rely on cancelling a close Future |
| `SslHandler.handshakeFuture()` | TLS handshake Future | Cancelling handshake observation does not make TLS safe or close the socket |

Distinguish among:

- **Cancelling caller interest:** caller no longer wants the response and ignores late callbacks.
- **Cancelling a pending Netty task:** if the Future/task permits, unstarted work may be prevented from running.
- **Stopping active resources:** closing the Channel, stopping producers, halting reads/writes, or coordinating protocol shutdown.
- **Undoing remote side effects:** usually **impossible via `cancel()` alone**.

### 7.1. You Cannot "Retract" a TCP Write That Has Started

Example:

```java
ChannelFuture write = channel.writeAndFlush(message);

// Do not design business logic depending on:
// boolean stoppedNetworkSend = write.cancel(false);
```

`writeAndFlush` transferred message ownership to the pipeline per Netty's contract when accepted; never call `release()` on the buffer yourself just because the caller wants to cancel. If `ChannelFuture` is uncancellable, `cancel(false)` returns false; even if the Future transitions to cancelled, that **does not prove the kernel or peer never received bytes**.

On a TCP stream, bytes may already be framed, coalesced with another write, or partially transmitted. There is no generic "retract exactly request X" at the TCP layer once bytes enter the network. To cancel a business request, the protocol needs a **request ID + CANCEL command**, or the server discards the response once the request is obsolete; yet even a CANCEL command may arrive **after** the server has already finished.

### 7.2. Connection Timeout Must Close and Discard Late Outcomes

Illustrative pattern:

```java
import io.netty.channel.ChannelFuture;
import io.netty.channel.EventLoopGroup;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

// Assumes bootstrap and group are already configured/initialized.
AtomicBoolean timedOut = new AtomicBoolean();
ChannelFuture connectFuture = bootstrap.connect(host, port);

ScheduledFuture<?> watchdog = group.next().schedule(() -> {
    if (!connectFuture.isDone()) {
        timedOut.set(true);
        connectFuture.cancel(false);   // Best effort: may return false.
        connectFuture.channel().close(); // Stop using this Channel.
    }
}, 3, TimeUnit.SECONDS);

connectFuture.addListener(result -> {
    watchdog.cancel(false);

    if (timedOut.get()) {
        result.channel().close();       // Do not use late connection.
        return;
    }

    if (!result.isSuccess()) {
        result.channel().close();
        // Report connect error per application contract.
        return;
    }

    // Connected, yet still check business deadline
    // if strict time budgets are required.
    // startProtocol(result.channel());
});
```

This is a **concept-focused pattern**; add application-level close/timeout policy, `Bootstrap` imports, and guard against a shut-down `EventLoopGroup`. Timeout and completion callbacks may run on two different EventLoops, so `AtomicBoolean` only partially resolves flag races. If you need **strictly ordered deadline decisions**, dispatch both state transitions onto **the single executor owning the request** and check monotonic timestamps inside the listener.

Even with the pattern above, remember **cancelling a connect Future is not guaranteed at every stage**. Closing the Channel and refusing to use late connections is a clearer cleanup policy. When Netty's `ChannelOption.CONNECT_TIMEOUT_MILLIS` applies, configure it to bound the connect phase itself; overall application deadlines still must be designed independently.

## 8. Cancelling Work on Business Executors: Interrupts and Cooperative Cancellation

Blocking JDBC, long CPU computation, or `Future.get()` should not run inside a Netty EventLoop. Typically a **bounded business executor** handles heavy work and posts results back to the Channel asynchronously.

When a user cancels a request, you can call `java.util.concurrent.Future.cancel(true)` on the handle returned by `ExecutorService.submit(...)`; however:

- If the task **has not started**, the executor can prevent it from starting.
- If the task **is running**, interrupt is only a **signal**. Code must check interrupted status or blocking calls must support interruption to exit early.
- A JDBC/HTTP/native library call may not respond to interrupts promptly or may still commit side effects.
- The Future may report cancelled while a worker keeps running already-started code.
- If the task is a remote call, you **need a remote cancel protocol** or must tolerate late results; local interrupt is not remote rollback.

### 8.1. Cooperative Cancellation Token Example

```java
import java.util.concurrent.Future;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.atomic.AtomicBoolean;

// Assumes businessPool is a bounded ExecutorService.
AtomicBoolean stopRequested = new AtomicBoolean(false);

Future<?> task = businessPool.submit(() -> {
    for (int i = 0; i < 1000; i++) {
        if (stopRequested.get()
                || Thread.currentThread().isInterrupted()) {
            return; // Cooperatively stop at a safe checkpoint.
        }
        doOneSmallUnitOfWork(i);
    }
});

// When caller no longer needs the result:
stopRequested.set(true);
task.cancel(true); // Attempts interrupt; does not guarantee work stopped.
```

This is a **conceptual pattern**; define `doOneSmallUnitOfWork` and exception/cleanup policies. For transactions with side effects, cancellation checkpoints must sit where stopping preserves invariants. Never cancel midway through a transaction without a rollback/commit or compensation strategy.

### 8.2. Never Interrupt the EventLoop to Cancel One Request

An `EventLoop` can serve thousands of Channels. One cancelled request must **never** indirectly interrupt the I/O worker thread just to stop that single request's work. Keep EventLoop callbacks short, offload blocking work to a separate executor, and implement explicit cancellation tokens/handles.

Once a `channelRead` callback is running on the EventLoop, other callbacks on that EventLoop wait until it returns. No `cancel(true)` can safely "yank back" a blocking application callback holding an I/O thread without impacting other Channels.

## 9. Complete Example: Promise, Timeout, and CANCEL Command on a TCP Server

The following Netty 4.x example demonstrates **cancelling a logical request**, not tearing down the TCP socket:

- Client sends `FAST\n`; server replies `ACCEPTED FAST\n` and expects to emit `RESULT FAST\n` after 1 second.
- Client sends `SLOW\n`; server replies `ACCEPTED SLOW\n`, while simulated processing takes 6 seconds; a **3-second deadline** cancels the request.
- Client sends `CANCEL\n` while a request is pending: server tries cancelling the Promise, cancels the scheduled task, and replies `CANCELLED\n`.
- If the work finishes before cancellation arrives: the request is already terminal; cancellation does not retract the completed result.
- When the Channel closes, the server cancels remaining handles and avoids sending late responses.

Each Channel allows **one pending request at a time** in the demo to keep ownership clear. The example uses `schedule` to simulate work, **without** blocking the EventLoop. In real systems, slow work lives on a bounded business pool; cancellation principles must extend to real tasks and downstream resources.

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> PENDING: FAST / SLOW
    PENDING --> DONE: trySuccess wins
    PENDING --> CANCELLED: cancel(false) wins
    PENDING --> CANCELLED: deadline expires
    PENDING --> CLOSED: channelInactive
    DONE --> IDLE: callback cleans handles
    CANCELLED --> IDLE: callback cleans handles
    IDLE --> CLOSED: channelInactive
```

### 9.1. Netty Java Code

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
import io.netty.util.concurrent.Promise;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class RequestCancellationServer {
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
                            .addLast("frame",
                                new LineBasedFrameDecoder(1024))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("request",
                                new RequestHandler());
                    }
                })
                .bind("127.0.0.1", 9097)
                .sync()   // Wait only on main thread.
                .channel();

            System.out.println("Listening on 127.0.0.1:9097");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class Job {
        final Promise<String> promise;
        ScheduledFuture<?> work;
        ScheduledFuture<?> timeout;
        String cancelReason = "CANCELLED";

        Job(Promise<String> promise) {
            this.promise = promise;
        }

        void cancelTimers() {
            if (work != null) {
                work.cancel(false);
            }
            if (timeout != null) {
                timeout.cancel(false);
            }
        }
    }

    private static final class RequestHandler
            extends SimpleChannelInboundHandler<String> {
        // State accessed only from child Channel's default executor.
        private Job current;

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String command) {
            if ("CANCEL".equals(command)) {
                cancelCurrent(ctx);
            } else if ("FAST".equals(command) || "SLOW".equals(command)) {
                beginRequest(ctx, command);
            } else {
                send(ctx, "ERR expected FAST, SLOW or CANCEL\n");
            }
        }

        private void beginRequest(
                ChannelHandlerContext ctx, String command) {
            if (current != null) {
                send(ctx, "BUSY one request at a time\n");
                return;
            }

            Job job = new Job(ctx.executor().newPromise());
            current = job;
            long workDelay = "SLOW".equals(command) ? 6 : 1;

            try {
                // Only simulates delayed result; does not block EventLoop.
                job.work = ctx.executor().schedule(
                    () -> job.promise.trySuccess(
                        "RESULT " + command),
                    workDelay, TimeUnit.SECONDS);

                job.timeout = ctx.executor().schedule(() -> {
                    job.cancelReason = "TIMEOUT";
                    job.promise.cancel(false);
                }, 3, TimeUnit.SECONDS);
            } catch (RejectedExecutionException rejected) {
                job.cancelTimers();
                current = null;
                job.promise.tryFailure(rejected);
                ctx.close();
                return;
            }

            job.promise.addListener(future -> {
                // Regardless of success/cancel/failure, clean up both timers.
                job.cancelTimers();
                if (current == job) {
                    current = null;
                }
                if (!ctx.channel().isActive()) {
                    return; // Never send late response after Channel close.
                }

                if (future.isSuccess()) {
                    send(ctx, job.promise.getNow() + "\n");
                } else if (future.isCancelled()) {
                    send(ctx, job.cancelReason + "\n");
                } else {
                    send(ctx, "ERR processing failed\n");
                }
            });

            send(ctx, "ACCEPTED " + command + "\n");
        }

        private void cancelCurrent(ChannelHandlerContext ctx) {
            Job job = current;
            if (job == null) {
                send(ctx, "NO_PENDING\n");
                return;
            }

            job.cancelReason = "CANCELLED";
            if (!job.promise.cancel(false)) {
                // Promise may have just completed or disallowed cancel.
                send(ctx, "TOO_LATE\n");
            }
            // Listener cleans up job.work and job.timeout when cancel wins.
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            Job job = current;
            current = null;
            if (job != null) {
                job.cancelReason = "CLOSED";
                job.promise.cancel(false);
                job.cancelTimers();
            }
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Channel error: " + cause);
            ctx.close();
        }

        private static void send(
                ChannelHandlerContext ctx, String response) {
            ctx.writeAndFlush(response).addListener(
                ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
        }
    }
}
```

### 9.2. Explaining the Cancellation Mechanism

- `Job.promise` holds the completion state of the logical request. `Job.work` is the handle of the **scheduled result-producing task**. `Job.timeout` is the handle of the **deadline watchdog task**. These three objects are related in business logic yet distinct.
- `job.promise.cancel(false)` can win the completion race; the listener handles the cancelled state and invokes `cancelTimers()` so pending work/timeout tasks do not keep running unnecessarily.
- The work task uses `trySuccess`, not `setSuccess`, so if the Promise was already cancelled, a late completion does not throw a double-completion error.
- If `FAST` finishes after 1 second, the listener cancels the 3-second deadline timer. For `SLOW`, the 3-second deadline wins before work at 6 seconds, producing `TIMEOUT`.
- `channelInactive` cleans up regardless of whether the client sent `CANCEL`. The listener checks `isActive` to avoid replying on a closed Channel.
- Every access to `current`, `Job`, and timers in the demo runs on the **handler's default executor**, normally the child Channel's worker EventLoop; hence no `synchronized` is needed for this internal state.
- No `sleep`, `sync`, or `await` is called inside the handler. `writeAndFlush` calls attach error listeners rather than blocking the I/O thread.

**Example limitations:** The timer completes almost instantaneously once triggered, so it does not illustrate an already-running DB query in a pool. When real work has started with side effects, `cancelTimers()` can only drop what hasn't started yet; you must apply cancellation tokens, downstream timeouts, or discard late results. The demo lacks TLS, authentication, error quotas, slow-client backpressure, or request IDs for concurrent requests.

### 9.3. Testing with a TCP Text Client

Run the server with compatible Netty 4.x dependencies. If `nc` is available:

```bash
nc 127.0.0.1 9097
FAST
```

Expected output:

```text
ACCEPTED FAST
RESULT FAST
```

Open another connection and send `SLOW`:

```text
SLOW
ACCEPTED SLOW
TIMEOUT
```

Or send `CANCEL` before the work timer finishes:

```text
SLOW
CANCEL
ACCEPTED SLOW
CANCELLED
```

These are **illustrative** sequences under normal timing. `ACCEPTED` is normally sent immediately; other lines depend on EventLoop scheduling and input timing. If `CANCEL` arrives after completion, the server may send `RESULT` followed by `NO_PENDING`, or in a very tight race `TOO_LATE`. **Never assume cancellation always wins just because the user clicked cancel before seeing the response.**

## 10. Cancellation and ByteBuf Ownership

This is an important Netty trap: cancellation can occur **after an inbound buffer has been read** and **before an off-EventLoop task uses it**, or **while an outbound buffer is being written**.

### 10.1. Inbound ByteBuf Is Auto-Released

`SimpleChannelInboundHandler<ByteBuf>` by default releases inbound references after `channelRead0`. Dangerous code:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf input) {
    ctx.executor().schedule(
        () -> use(input), 1, TimeUnit.SECONDS);
}
```

By the time the timer fires, `input` may already have been released. Holding a `ScheduledFuture` and cancelling when needed **does not fix broken ownership**: if the task runs earlier or is cancelled late, the bug still strikes.

### 10.2. Retaining a Reference with Cleanup Even When Task Never Runs

```java
// Illustrative code inside handler, assuming use(...) only reads.
// On task rejection path, must release immediately.
ByteBuf retained = input.retainedDuplicate();
try {
    ScheduledFuture<?> task = ctx.executor().schedule(() -> {
        try {
            use(retained);
        } finally {
            retained.release();
        }
    }, 1, TimeUnit.SECONDS);

    // If cancelled before the Runnable executes, the finally block inside
    // Runnable WILL NOT run. A separate owner/cleanup path is required.
    // Never just call task.cancel(false) and forget retained.
} catch (RejectedExecutionException rejected) {
    retained.release();
    throw rejected;
}
```

**This snippet intentionally highlights the problem rather than offering a complete ownership solution.** If the task is cancelled before running, the `finally` inside the Runnable never executes; retaining a buffer without releasing it on the cancel path causes a leak.

A more robust solution encapsulates single-transfer state in an object with **exactly-once release**, or copies small/immutable data and drops the `ByteBuf` dependency inside scheduled tasks.

### 10.3. Exactly-Once Release Pattern at the Termination Point

```java
// Pattern for a buffer not yet transferred to the outbound pipeline.
// All state/release operations are serialized on the same EventLoop.
final class PendingPayload {
    private ByteBuf buffer;

    PendingPayload(ByteBuf buffer) {
        this.buffer = buffer.retain();
    }

    void consume() {
        if (buffer == null) {
            return;
        }
        // Only use buffer within the scope of this method.
        useBuffer(buffer);
        cleanup();
    }

    void cancel() {
        cleanup();
    }

    void cleanup() {
        if (buffer != null) {
            ByteBuf old = buffer;
            buffer = null;
            old.release();
        }
    }

    private void useBuffer(ByteBuf buf) {
        // Application-specific: read-only, does not transfer ownership.
        System.out.println(buf.readableBytes());
    }
}
```

This example assumes methods execute sequentially on **the same executor** and `useBuffer` does not throw or callers invoke `cleanup()` in `try/finally`. If multiple threads call `cancel()/consume()` concurrently, this sample **is not thread-safe**; serialize via the EventLoop or use an atomic state machine with clear ownership. Once a buffer enters the outbound pipeline, **never release** Netty's owned reference yourself.

For simple messages, prefer extracting content into an immutable object before submitting the job. That significantly reduces reference-counting mistakes.

## 11. Cancelling Futures Does Not Replace Backpressure and Resource Protection

An application with thousands of Channels where each Channel creates many Futures can accumulate:

- Tasks queued in EventLoop queues or business executors.
- ScheduledFutures awaiting deadlines.
- Closures holding Channels, buffers, request contexts, and other references.
- Outbound write buffers if peers read slowly.
- Downstream tasks still running despite caller cancellation.

If you blindly create tasks and only "cancel under overload," resources have already spiked before cancellation runs. Sound design **bounds work upfront**.

| Load Source | Symptom | Required Mechanism |
| --- | --- | --- |
| Too many running requests | In-flight exceeds limits, latency rises | Per-Channel/user quotas, bounded queues, early rejection |
| Uncancelled timers | Growing scheduled tasks and closures | Keep handles; cancel on success/failure/cancel/close |
| Overloaded business pool | Rejections, deep queues, missed deadlines | Bounded executor, circuit breaker, load shedding |
| Slow-reading peer | `isWritable() == false`, growing write buffers | Backpressure and `channelWritabilityChanged` |
| Cancelled request still sends response | Late results, duplicate messages | State machine, check terminal/request ID before writing |
| Running task still holds buffer | Direct memory grows despite cancelled Future | Cooperative cancellation, exactly-once cleanup |
| Blocked EventLoop | Timeouts and cancellations delayed | Short callbacks; offload blocking work |

**`isWritable()` is an outbound signal, not a count of cancellable Futures.** If many results are already queued to write, bound both write buffers and business queues. Pausing reads with `setAutoRead(false)` can be part of flow control, provided a resume condition exists and coordinates with other handlers.

## 12. Setting Policies for Timeouts, Cancellations, and Late Results

Separate three decisions:

1. **Caller no longer cares:** stop waiting on the Future, cancel request state.
2. **Work that can still stop:** cancel unstarted timers, flip cancellation token, cancel executor tasks, send protocol-level cancel command if supported.
3. **Side effects that already occurred:** decide whether to keep, compensate, confirm, or perform idempotent retry; never assume cancel rolls back.

**Payment** example: if a Future times out after the system sends a debit command, cancelling the local Future does not justify concluding "the account was not debited." You need **idempotency keys**, server-side transaction state, and lookup/reconciliation to determine the true outcome.

**Audit logging** example: if a client disconnects, certain audit tasks already begun may need to complete independently of the request to preserve traceability; cancellation should only stop unnecessary work, never wipe mandatory compliance tasks.

**Read-only query** example: if the client cancelled, you can discard the result, attempt driver/DB query cancellation, and release buffers; yet the remote task may still run until its timeout or driver abort completes.

### 12.1. Idempotency and Request IDs

If a TCP protocol multiplexes multiple requests on one connection, attach **request IDs** to target cancellations accurately:

```text
REQUEST 42 GET_REPORT
REQUEST 43 GET_REPORT
CANCEL 42
RESULT 43 ...
CANCEL_ACK 42 ...
```

The command `CANCEL 42` is meaningful only when the server maintains an in-flight table by request ID, enforces cancellation authorization, defines policy when work already completed, and prevents duplicate execution. TCP preserves byte order in one direction, yet business completion across multiple requests can happen **out of start order**. Closing a TCP channel also does not prove every downstream task spawned by that channel has stopped.

### 12.2. Handling CancellationException

`CancellationException` is a terminal Future outcome. Do not log it as an unexpected server error for every user-initiated cancel; classify outcomes cleanly:

```java
promise.addListener(future -> {
    if (future.isCancelled()) {
        metricsCancellationRequested();
    } else if (future.isSuccess()) {
        metricsCompleted();
    } else {
        metricsFailed(future.cause());
    }
});
```

This snippet assumes application-defined metric functions. A cancellation **does not** prove the worker stopped, so separate `requests_cancelled` from `workers_stopped_cooperatively` or `late_results_dropped`. Keep metric label cardinality low; never use raw request IDs/tokens as metric labels.

## 13. Testing Cancellation with EmbeddedChannel

`EmbeddedChannel` lets you test handlers, Futures, and pending tasks without real sockets. For the demo server, you can make `RequestHandler` package-private for unit testing.

### 13.1. Testing Cancellation Before the Task Runs

Build a pipeline with `StringEncoder` and the handler, send `"SLOW"` then `"CANCEL"` into the same `EmbeddedChannel`. Because `SLOW` schedules its task six seconds out, cancel handles the request before the scheduled work runs.

Test skeleton:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

// Inside the same package/test with access to RequestHandler.
EmbeddedChannel channel = new EmbeddedChannel(
    new StringEncoder(StandardCharsets.UTF_8),
    new RequestHandler()
);

try {
    channel.writeInbound("SLOW");
    channel.writeInbound("CANCEL");
    channel.runPendingTasks();

    // Read outbound ByteBufs and assert:
    // "ACCEPTED SLOW\n", then "CANCELLED\n".
    // Release every ByteBuf returned by readOutbound().
} finally {
    channel.finishAndReleaseAll();
}
```

**This is an illustrative skeleton, not a copy-paste runnable standalone test** because `RequestHandler` in the server example is a private nested class that must be exposed/extracted and paired with assertions. Never use `Thread.sleep(6000)` in a unit test to "wait" for a cancelled task; inspect scheduled/pending tasks via `EmbeddedChannel` APIs for your Netty version instead.

### 13.2. Testing Promise State

Simple TCP-free example:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.concurrent.Promise;

public final class PromiseCancellationTest {
    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel();

        try {
            Promise<String> promise = channel.eventLoop().newPromise();

            if (!promise.cancel(false)) {
                throw new AssertionError("First cancel should succeed");
            }
            if (!promise.isDone() || !promise.isCancelled()) {
                throw new AssertionError("Not in cancelled state");
            }
            if (promise.trySuccess("late result")) {
                throw new AssertionError("Cancelled promise completed twice");
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

This test only proves **Promise state transitions**, not cancelling a running task or retracting a TCP write.

### 13.3. Testing Already-Started Work

With a dedicated business executor, create a task with checkpoints and synchronize the test using latches (never busy loops) to be sure the task entered a given block. Once started, call cancel and verify:

- The Future may transition to cancelled per implementation.
- The task may not stop immediately or may already have produced side effects.
- Only once the task cooperates with the cancellation token/interrupt or its callback finishes can you confirm it actually stopped.
- Late results are not written to a closed/cancelled Channel.
- Buffers created by late results are still released.

This is an **integration/concurrency test**; never treat single-threaded `EmbeddedChannel` execution as proof against all cross-thread races.

## 14. Production Diagnostics and Monitoring

| Symptom | Possible Cause | Evidence to Collect |
| --- | --- | --- |
| `cancel(false)` returns false | Future already terminal or uncancellable | `isDone`, `isSuccess`, `isCancelled`, `cause`, and operation state |
| Future cancelled yet DB still processing | Promise only recorded cancellation, sent no stop signal | Driver cancel support, interrupt handling, query execution logs |
| Timed out yet result still appeared | Completion won earlier or timeout callback ran late | Deadline timestamps, `trySuccess/cancel` order, EventLoop lag |
| Channel closed yet tasks keep running | Timers/queues uncancelled or business work uncooperative | Pending tasks, executor queue, Channel lifecycle logs |
| Response still sent after cancel | Completion callback did not check terminal state | Request ID/state machine, listener path |
| Direct memory grows | Buffer retained without release on cancel/reject | Resource leak detector, cancellation cleanup traces |
| High CPU from many cancelled timers | Excessive scheduled tasks, incomplete cleanup | Timers created/cancelled, task queue size, scheduling latency |
| Write Future cancelled yet peer got bytes | I/O was already queued/flushed/transmitted | Socket-level tracing, application ACKs, response sequences |
| `cancel(true)` does not stop worker | Task ignores interrupts or Future implementation ignores flag | Thread dumps, stack traces, checkpoint logs |

Useful metrics: cancel requested/accepted rate, timeout count, late results dropped, workers still running after cancel, request completion latency, event-loop lag, pending tasks, retained buffer lifetime, and outbound writability. Never use `isCancelled()` alone as a measure of "how much CPU or I/O was saved."

## 15. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| "`cancel(true)` always stops the task" | Interruption depends on implementation and task cooperation |
| "Cancelling a Promise equals cancelling the real work" | Promise manages outcome state; tasks need separate handles/cancellation tokens |
| "`cancel(false) == true` means TCP sent no bytes" | Cannot infer socket/kernel/peer state from Future state |
| "`cancel(false) == false` means the operation succeeded" | Future may be failed, done, or **uncancellable while still incomplete** |
| "`isDone()` means success" | Done includes success, failure, and cancellation |
| "After cancel you can still call `setSuccess()` to supply a result" | A terminal Promise cannot complete a second time |
| "Using `isDone` then `setSuccess` is race-free" | Check-then-act is non-atomic across multiple threads |
| "Cancelling a timer always stops a running callback" | Cancel cannot undo already-executed code; long tasks need separate policies |
| "Cancelling the connect Future suffices to free the socket" | Must close/clean up Channel per lifecycle and handle late results |
| "Cancelling a write Future rolls back sent data" | Outbound bytes may already have been handled by Netty/kernel/peer |
| "`Channel.isWritable()` indicates whether a request can be cancelled" | Writability is an outbound flow-control signal |
| "Client disconnect automatically stops all DB queries" | Downstream tasks need dedicated cancellation/deadlines |
| "Closing a Channel releases every buffer I am holding" | Application-owned `ByteBuf`s must be released on every branch |
| "Just sleep waiting for cancel to finish inside the EventLoop" | Blocking the EventLoop delays I/O, timeouts, and cleanup |

## 16. Practice Exercises

**Exercise 1 — Promise terminal state.** Create a `Promise<String>` and call `cancel(false)` before `trySuccess`. Record `isDone`, `isCancelled`, `isSuccess`, and the `trySuccess` return value. Repeat with `trySuccess` winning first.

**Exercise 2 — Uncancellable.** Call `setUncancellable()` before `cancel(false)`. Explain why `cancel` fails even though `isDone() == false`. Then complete the Promise with `trySuccess` or `tryFailure`.

**Exercise 3 — Cancelling a timer.** Create a `ScheduledFuture` with a 5-second delay, cancel it before it runs, and verify the callback never executes. Contrast with when the callback has partially executed; why does cancel not undo side effects?

**Exercise 4 — Cancelling a logical request.** Run `RequestCancellationServer`, send `SLOW` and then `CANCEL`. Verify the TCP connection stays active, the reply is `CANCELLED`, and you can send `FAST` on the **same connection** afterward.

**Exercise 5 — Deadline.** Send `SLOW` without sending `CANCEL`. Verify the server returns `TIMEOUT` without waiting the full 6 seconds. Explain why a cancelled timer may still leave resource cleanup needed if a real worker had started.

**Exercise 6 — Connect cancellation.** Write a client using `Bootstrap.connect` with a timeout. Attempt calling `connectFuture.cancel(false)` while connect is pending, log the outcome, and ensure every timeout/failure/late-success path closes the Channel when appropriate. Do not assume cancellation always succeeds.

**Exercise 7 — Business executor.** Use a bounded `ExecutorService` for a task simulating blocking reads while checking the interrupted flag. Compare `task.cancel(false)`, `task.cancel(true)`, and a cancellation token, noting completion state vs. the worker actually stopping.

**Exercise 8 — ByteBuf retention.** Design a scheduled task using a `retain()`ed `ByteBuf`. Test three paths: task runs, task is cancelled before running, executor rejects task. Prove every path releases the reference exactly once.

**Exercise 9 — Late results.** Have a business task finish **after** the Channel closes. Verify there is no `writeAndFlush` onto the old Channel and the result/buffer is cleaned up. Create a deterministic race using latches instead of sleeping.

**Exercise 10 — CANCEL protocol.** Design a protocol with request IDs and a cancel command. Distinguish `CANCEL_ACK` meaning the server *received the cancel request* from `CANCELLED_FINAL` meaning the actual work stopped; define the policy if the result already committed before cancel arrived.

### Self-Assessment Questions

1. What state does `Promise.cancel(false)` affect?
2. Does `isDone()` mean `isSuccess()`?
3. Why does `cancel(false) == false` not prove the operation completed?
4. How does `setUncancellable()` differ from `setSuccess()`?
5. Why is `trySuccess(...)` needed when completion races with cancellation?
6. Does cancelling a Netty Promise automatically cancel an already-scheduled `ScheduledFuture`?
7. Does `cancel(true)` guarantee interrupting a callback running on a Netty EventLoop?
8. Once `writeAndFlush` has started, can cancel "retract" already-sent bytes?
9. Why should you close the Channel after a connect timeout rather than trusting only the Future cancel outcome?
10. Who releases a `retain()`ed `ByteBuf` if a task is cancelled before running?
11. If the client closes the connection while a DB query is running, what cleanup steps are needed?
12. Should a response arriving after the deadline still be sent? Who decides?
13. How do `IdleStateEvent`, request deadline, and cancellation token differ?
14. In a payment system, why does cancelling a Future not prove the transaction rolled back?

**Technical conclusion:** `cancel()` resolves **completion state** and in some cases can prevent **unstarted work**. Once I/O, callbacks, or business tasks are running, however, cancellation has no universal power to interrupt, retract bytes, undo side effects, or free resources. Safe Netty design combines **Future/Promise terminal state + task handles/cancellation tokens + deadlines + Channel lifecycle + ByteBuf ownership**, with races resolved via `trySuccess/tryFailure`, listeners, and one clear owner per request.

## References

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — Future](https://netty.io/4.1/api/io/netty/util/concurrent/Future.html)
- [Netty 4.1 API — Promise](https://netty.io/4.1/api/io/netty/util/concurrent/Promise.html)
- [Netty 4.1 API — DefaultPromise](https://netty.io/4.1/api/io/netty/util/concurrent/DefaultPromise.html)
- [Netty 4.1 API — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html)
- [Netty 4.1 API — ChannelPromise](https://netty.io/4.1/api/io/netty/channel/ChannelPromise.html)
- [Netty 4.1 API — ScheduledFuture](https://netty.io/4.1/api/io/netty/util/concurrent/ScheduledFuture.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Java SE 21 — Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html)
- [Java SE 21 — CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)

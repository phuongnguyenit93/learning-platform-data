# I/O Events, Task Queues, and Scheduled Tasks

In the **EventLoop** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module, the three common categories of work on an EventLoop thread are **I/O events**, **queued tasks**, and **scheduled tasks**. Understanding how they interact helps you build asynchronous clients and servers with Netty, handle `Channel` and pipeline handlers properly, implement timeouts and heartbeats, control backpressure, and avoid stalling multiple connections because of a single slow callback.

A Netty `EventLoop` participates in monitoring I/O for the `Channel`s registered to it while also implementing the executor interface to run `Runnable`s and timed tasks. **An EventLoop can serve multiple Channels, yet work running on that EventLoop thread cannot yield that same thread concurrently.** Therefore, "short and non-blocking" tasks are an architectural requirement, not merely an optimization tip.

## 1. Learning Objectives and Mental Model

After this lesson, learners will be able to:

1. Give examples of Channel I/O events and distinguish them from an application-submitted `Runnable` in the executor.
2. Explain `eventLoop.execute(...)`, `eventLoop.schedule(...)`, and periodic variants.
3. Identify where pipeline callbacks, the task queue, and timers execute under default Netty configuration.
4. Analyze why long tasks slow down I/O and why timers are not real-time clocks with absolute precision.
5. Write a TCP server that handles inbound messages, delayed tasks, and a heartbeat that cancels when the Channel closes.
6. Test and diagnose EventLoop tasks while avoiding issues with `ByteBuf`, thread safety, and backpressure.

In Netty 4.x, `EventLoop` extends `EventExecutor`. An EventLoop is associated with registered Channels; default handlers in a `ChannelPipeline` typically use that same EventLoop to receive events. The NIO transport may use a `Selector` to detect readiness across multiple sockets. Epoll/kqueue use different OS-level mechanisms while still providing the EventLoop abstraction and similar task/timer APIs.

```mermaid
flowchart TB
    OS["Socket / OS I/O mechanism"] --> IO["I/O ready events"]
    PRODUCER["Application, other threads, Netty internals"] --> TASK["Task queue: execute(Runnable)"]
    CLOCK["Due time reached"] --> SCHED["Scheduled tasks: schedule(...)"]
    IO --> LOOP["Single EventLoop thread"]
    TASK --> LOOP
    SCHED --> LOOP
    LOOP --> PIPE["ChannelPipeline / handler callbacks"]
    LOOP --> APP["Short application work"]
    LOOP --> TIMER["Timeout / heartbeat callbacks"]
```

The diagram shows **three sources of work** converging on a single executor, without promising a rigid processing order among I/O, regular tasks, and due scheduled tasks. Specific scheduling decisions depend on the Netty implementation, I/O conditions, task counts, and callback execution times.

## 2. I/O Events: A Channel Has Work to Process

### 2.1. From Network Data to Pipeline Callbacks

In Java NIO, a selector helps the EventLoop identify sockets that are **capable** of performing I/O operations such as reading, writing, accepting connections, or completing a connect. "Ready" does not mean an application message is complete, nor does it guarantee a subsequent operation will handle all data the application expects.

For a TCP server, the typical sequence is:

```mermaid
sequenceDiagram
    participant CL as TCP Client
    participant OS as Socket / transport
    participant EL as Netty EventLoop
    participant PL as ChannelPipeline
    CL->>OS: TCP connect
    OS->>EL: accept event / register child Channel
    EL->>PL: channelRegistered, channelActive
    CL->>OS: Send bytes
    OS-->>EL: Socket has data to read
    EL->>PL: channelRead(ByteBuf / message)
    EL->>PL: channelReadComplete
    PL->>EL: writeAndFlush(response)
    EL->>OS: Write data to socket when possible
    OS-->>CL: Response bytes
```

Several callbacks must be understood accurately:

| Callback / event | When does it typically occur? | What must **not** be inferred |
| --- | --- | --- |
| `channelRegistered` | The Channel is registered with an EventLoop | Does not mean the connection is active |
| `channelActive` | The Channel becomes active | Does not guarantee the peer has sent any message |
| `channelRead` | Netty passes an inbound message through the pipeline | Does not mean one TCP packet equals one request |
| `channelReadComplete` | A read processing turn has completed | Does not mean EOF or end of a frame |
| `channelWritabilityChanged` | The Channel's writable state changed | Not confirmation that the peer received/read the data |
| `channelInactive` | The Channel is no longer active | Does not mean custom application tasks were automatically cancelled |
| `exceptionCaught` | An exception is propagated through the pipeline | Not every I/O error necessarily passes through a single handler |

Netty reads the socket and feeds data into the `ChannelPipeline`. With TCP, bytes may be coalesced or split differently than the sender's `write()` calls. Therefore, for handlers to receive properly delimited requests, you must include codecs/framing such as `LineBasedFrameDecoder` or `LengthFieldBasedFrameDecoder`.

### 2.2. I/O Events Do Not Mean Creating New Threads

When ten Channels have data at the same time, the EventLoop may service multiple events across subsequent loop iterations. Netty **does not create a new platform thread for each `channelRead`**. Default callbacks for Channels sharing an EventLoop are serviced sequentially by that EventLoop thread.

For example: Channels A, B, and C share an EventLoop. If A's `channelRead` takes 300 ms, callbacks for B and C may have to wait even though their bytes have already arrived at the socket. The same applies to `execute` tasks and due timers on the same EventLoop.

**Scoped sequentiality:** If a handler is registered with a separate `EventExecutorGroup`, `ctx.executor()` may differ from `ctx.channel().eventLoop()`. In that case, the handler's callbacks can run on that separate executor; do not claim that every handler in every pipeline always runs on the I/O thread. The examples below use the default configuration unless noted otherwise.

## 3. Task Queue: `execute(Runnable)`

`EventLoop` exposes the executor API. Applications can enqueue work for the EventLoop to run when its turn arrives:

```java
EventLoop ioLoop = ctx.channel().eventLoop();

ioLoop.execute(() -> {
    // Runs on the Channel's EventLoop when the task is serviced.
    if (ctx.channel().isActive()) {
        ctx.writeAndFlush("queued response\n");
    }
});
```

Here `ctx` is a valid `ChannelHandlerContext` and the pipeline already has an outbound encoder for `String`. The task merely writes a short message and checks whether the Channel is active.

Key points:

- `execute(...)` **submits work to the executor**; it does not create a new thread and does not run work in parallel on the same EventLoop.
- Tasks can be submitted from **another thread**. If a task must mutate state owned by the EventLoop, centralizing state updates inside EventLoop callbacks avoids races.
- A successful `execute` call means the task was accepted for execution under the executor contract; **it does not guarantee the task has finished before the method returns**.
- Tasks may be rejected when the executor is shutting down or unable to accept work. Applications must design lifecycle handling and rejection handling for when this occurs.
- If a task throws an exception itself, exception handling policy belongs to the executor/code running the task; never assume exceptions thrown in a `Runnable` always reach a specific handler's `exceptionCaught`.

### 3.1. When to Use `ctx.executor()` Instead of `channel.eventLoop()`?

`ctx.executor()` is the executor bound to the **handler context**; `channel.eventLoop()` is the executor servicing **Channel I/O**.

```java
boolean isIoThread = ctx.channel().eventLoop().inEventLoop();
boolean isHandlerThread = ctx.executor().inEventLoop();
```

| Case | Appropriate executor | Reason |
| --- | --- | --- |
| Default pipeline, lightweight Channel state update | `channel.eventLoop()` or `ctx.executor()` | Usually the same EventLoop |
| Handler offloaded via `DefaultEventExecutorGroup` | `ctx.executor()` for handler-private state | Keeps handler logic running on its registered executor |
| Must ensure operations on state owned solely by the I/O EventLoop | `channel.eventLoop()` | Does not assume the handler's executor is also the I/O thread |
| Must run blocking JDBC / heavy CPU work | Separate bounded business executor | Calling `execute()` on **the EventLoop itself** still stalls I/O |

Never call `eventLoop.execute(() -> Thread.sleep(1000))` and think you have "offloaded" it. The `Runnable` still runs on the same EventLoop thread and will block multiple Channels for the duration of the sleep.

### 3.2. Ordering: What Is Guaranteed and What Is Not?

Callbacks and tasks running on **the same single-threaded executor** will not overlap across two threads of that executor itself. This is an essential foundation for managing per-Channel state.

However, do not stretch this into overly broad claims:

- `execute` tasks submitted sequentially by one thread enter the queue in submission order, but tasks may interleave with I/O or scheduled tasks according to the implementation's strategy.
- When **multiple threads** submit tasks concurrently, the application must not assume business order unless it provides its own sequence or serialization mechanism.
- A due timer is not promised to run **before** every other I/O callback or at an exact chosen nanosecond.
- Calling `writeAndFlush` from multiple threads does not mean data hits the socket in "source-thread timestamp order" as desired by the application. When required, funnel all state mutations and message ordering through a single owner.

Example of two tasks updating the same counter on the EventLoop:

```java
final class SessionState {
    long nextSequence;
}

// Example assumes sessionState is accessed only on ioLoop.
ioLoop.execute(() -> sessionState.nextSequence++);
ioLoop.execute(() -> sessionState.nextSequence++);
```

If both submissions happen sequentially from the same place, executor callbacks do not concurrently contend on `nextSequence`. However, if another thread reads the variable directly, or multiple different EventLoops use that state, data races and visibility hazards remain. **Thread confinement** holds only when every access path truly stays within the same executor scope.

## 4. Scheduled Tasks: `schedule(...)` and Periodic Tasks

EventLoop supports scheduling, commonly used for timeouts, heartbeats, retry delays, health checks, or lightweight maintenance:

```java
ScheduledFuture<?> future = ctx.executor().schedule(
    () -> {
        if (ctx.channel().isActive()) {
            ctx.writeAndFlush("timeout check\n");
        }
    },
    2, TimeUnit.SECONDS
);
```

`ScheduledFuture<?>` belongs to `java.util.concurrent`, as does `TimeUnit`. `schedule(..., 2, SECONDS)` requests **no execution before the relative delay** under standard scheduling contracts; it **does not** guarantee the callback runs at exactly 2,000 ms. When the EventLoop is busy, actual execution may occur later.

### 4.1. Three Common Approaches

| API | Meaning | Scenario |
| --- | --- | --- |
| `schedule(task, delay, unit)` | Runs once after the specified delay | Single request timeout, retry backoff |
| `scheduleAtFixedRate(task, initialDelay, period, unit)` | Periodic schedule targeting fixed-rate cadence marks | Periodic checks/heartbeats at an expected cadence |
| `scheduleWithFixedDelay(task, initialDelay, delay, unit)` | Schedules next run based on when the previous run finished plus delay | Lightweight maintenance, spacing out polling after each run |

Neither periodic task type creates concurrent executions of **the same periodic task** on a single-threaded EventLoop. If one run takes long, the next may arrive late; never assume the system can "make up lost time" without impacting other work.

**Do not create unbounded infinite recurring tasks:** If a timeout/retry callback keeps scheduling new tasks without limits, the number of scheduled tasks and state retained in closures can grow steadily. Hold a cancellable `ScheduledFuture` handle and cancel it when no longer needed.

### 4.2. Cancelling Timers Is Part of the Channel Lifecycle

`ScheduledFuture.cancel(false)` requests cancellation of unstarted executions under the Future contract. `false` means do not request interrupting an already-running thread. Because timers and `channelInactive` callbacks typically share the same executor in a default pipeline, tying them to the Channel lifecycle reduces races; however, if different executors are involved or the task has already begun, you still must check state before acting on the result.

Typical example:

```java
private ScheduledFuture<?> heartbeat;

@Override
public void channelActive(ChannelHandlerContext ctx) {
    heartbeat = ctx.executor().scheduleAtFixedRate(
        () -> {
            if (ctx.channel().isActive()) {
                ctx.writeAndFlush("ping\n");
            }
        },
        5, 5, TimeUnit.SECONDS);
    ctx.fireChannelActive();
}

@Override
public void channelInactive(ChannelHandlerContext ctx) {
    if (heartbeat != null) {
        heartbeat.cancel(false);
        heartbeat = null;
    }
    ctx.fireChannelInactive();
}
```

This snippet is **part of a handler**, assuming `StringEncoder` is already in the pipeline and `ScheduledFuture` and `TimeUnit` are imported. The heartbeat here is an **illustrative text protocol**, not TCP keepalive packets or HTTP/2 PINGs. In production, you must define ping/pong formats, liveness criteria, timeouts, send quotas, and slow-connection handling.

### 4.3. Deadlines and Idle Timeouts Are Different

- **Idle timeout:** close or warn when a Channel has no read/write activity for a period. `IdleStateHandler` can be used.
- **Request deadline:** a single request must complete within an overall allowed time even if trickle data keeps arriving; bind a timer to the request/operation.
- **Retry delay:** schedule a retry after failure; must cap attempt counts, total duration, and add backoff/jitter when many clients may retry together.
- **Heartbeat:** periodically send a liveness signal and check responses per protocol; a timer sending pings **does not prove by itself** that the remote peer is alive.

If you only need to detect **a Channel with no inbound data** for a given interval, using a built-in handler is usually clearer than managing multiple `ScheduledFuture`s manually:

```java
ch.pipeline()
  .addLast("idle", new IdleStateHandler(
      30, 0, 0, TimeUnit.SECONDS))
  .addLast("idle-action", new ChannelInboundHandlerAdapter() {
      @Override
      public void userEventTriggered(
              ChannelHandlerContext ctx, Object evt)
              throws Exception {
          if (evt instanceof IdleStateEvent
                  && ((IdleStateEvent) evt).state()
                      == IdleState.READER_IDLE) {
              ctx.close();
          } else {
              super.userEventTriggered(ctx, evt);
          }
      }
  });
```

You need to import the classes from `io.netty.handler.timeout` and `ChannelInboundHandlerAdapter`. The timeout here is based on **time without read data events** at that handler layer; it does not solve all business slowdowns or trickle requests. Place `IdleStateHandler` at the pipeline position matching the activity criteria the application needs to measure.

## 5. Complete Example: I/O, Task Queue, and Timers on One TCP Server

The following program uses **Netty 4.x**, opens a TCP server at `127.0.0.1:9003`, and treats each text line as a request. It demonstrates all three kinds of work:

1. Upon receiving a text line, `channelRead0` is triggered via I/O and the pipeline.
2. A `Runnable` is submitted to `ctx.executor().execute(...)` to write the response.
3. A periodic timer emits heartbeats, and a one-shot timer sends a delayed notice after the most recent request.

The code uses a fresh handler per Channel and cancels scheduled tasks when the Channel goes inactive. Tasks are very short; the example performs no JDBC, blocking file I/O, or long computation on the EventLoop.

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
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class EventLoopWorkDemo {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup worker = new NioEventLoopGroup(2);

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, worker)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame", new LineBasedFrameDecoder(4096))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("handler", new WorkHandler());
                    }
                });

            Channel server = bootstrap.bind("127.0.0.1", 9003)
                .sync()        // Wait on main, not in an EventLoop callback.
                .channel();

            System.out.println("Listening on 127.0.0.1:9003");
            server.closeFuture().sync();
        } finally {
            worker.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class WorkHandler
            extends SimpleChannelInboundHandler<String> {

        private ScheduledFuture<?> heartbeat;
        private ScheduledFuture<?> lastDelay;

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            trace("ACTIVE", ctx);

            // Periodically schedule short work on the handler's executor.
            heartbeat = ctx.executor().scheduleAtFixedRate(() -> {
                if (ctx.channel().isActive()) {
                    trace("HEARTBEAT", ctx);
                    ctx.writeAndFlush("heartbeat\n")
                        .addListener(
                            ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
                }
            }, 5, 5, TimeUnit.SECONDS);

            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String message) {
            trace("IO READ: " + message, ctx);

            // Demonstrates task queue; in production you could write directly
            // since this callback already runs on the right EventLoop.
            ctx.executor().execute(() -> {
                if (ctx.channel().isActive()) {
                    trace("QUEUED TASK", ctx);
                    ctx.writeAndFlush("echo: " + message + "\n")
                        .addListener(
                            ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
                }
            });

            // Keep only one "notice for most recent request" timer.
            if (lastDelay != null) {
                lastDelay.cancel(false);
            }
            lastDelay = ctx.executor().schedule(() -> {
                if (ctx.channel().isActive()) {
                    trace("DELAYED TASK", ctx);
                    ctx.writeAndFlush("after 200ms: " + message + "\n")
                        .addListener(
                            ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
                }
            }, 200, TimeUnit.MILLISECONDS);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            if (heartbeat != null) {
                heartbeat.cancel(false);
                heartbeat = null;
            }
            if (lastDelay != null) {
                lastDelay.cancel(false);
                lastDelay = null;
            }
            trace("INACTIVE", ctx);
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }

        private static void trace(
                String label, ChannelHandlerContext ctx) {
            System.out.printf("%-18s channel=%s thread=%s inIoLoop=%s%n",
                label,
                ctx.channel().id().asShortText(),
                Thread.currentThread().getName(),
                ctx.channel().eventLoop().inEventLoop());
        }
    }
}
```

The example requires compatible Netty dependencies (such as `netty-all` or the corresponding Netty modules in the build). All class names used belong to Netty 4.x and standard JDK packages.

If the environment has the `nc` TCP text client:

```bash
nc 127.0.0.1 9003
hello
world
```

Expected response when sending `hello` (display order between heartbeats and other messages depends on send timing):

```text
echo: hello
after 200ms: hello
heartbeat
```

**How to interpret the behavior:**

- `IO READ` is logged when a complete line passes through `LineBasedFrameDecoder` and `StringDecoder`.
- `QUEUED TASK` runs when the EventLoop services the Runnable. Calling `execute` **does not** increase the number of I/O threads.
- `DELAYED TASK` may appear **after around 200 ms or later**. If the client sends a new line before the previous timer runs, `cancel(false)` requests cancelling the prior delayed task; only the latest timer is kept.
- `HEARTBEAT` appears at an expected 5-second cadence, not as an exact high-precision clock. When the Channel closes, `channelInactive` cancels the heartbeat timer and any remaining timer.
- Because the handler uses the default executor, logs across all three work types for the same Channel typically show `inIoLoop=true` and the same worker thread name.
- `ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE` propagates write failures as exception events in the pipeline so `exceptionCaught` can close the connection.

**Model limitations:** The server uses a simple line protocol without total connection limits, TLS, authentication, outbound quotas, or pong tracking. A peer sending rapidly can generate many tasks and writes; the demo cancels the old timer, but read/write rate control is still needed in production.

## 6. Timeline: I/O and Tasks Have No Absolute Order

Suppose a Channel sends a line around the same time a heartbeat becomes due. There are two kinds of work:

```text
Time                       t0        t1           t2
                            │         │            │
Socket:                  [bytes arrive] │          │
Task queue:                 │     [echo Runnable]  │
Timer:                      │         │      [heartbeat due]
                            ▼         ▼            ▼
EventLoop:             channelRead  queued task   heartbeat
```

This is **one possible execution schedule**. If the EventLoop is busy, the heartbeat may run before or after other tasks depending on when they were submitted and the scheduling mechanism. Do not infer from the figure's order that Netty always promises to process I/O before the task queue, or the task queue before timers.

Some practical design principles:

1. If two operations **must be ordered**, place them in the same explicitly ordered logic, or maintain sequence numbers and completion conditions rather than inferring order from external events.
2. If a timer serves a request timeout, check the request's state **at the moment the timer runs**; the request may already be completed, cancelled, or the Channel closed.
3. If a reply is sent from the result of an external pool, define **who owns state, who guarantees order, and who releases buffers** when completion occurs.
4. Long callbacks slow down all work groups on the same executor; increasing timeouts may hide symptoms without fixing the root bottleneck.

## 7. Why Does a Blocking Task Affect Both I/O and Timers?

Suppose a worker EventLoop serves 2,000 Channels. A Channel's handler executes `Thread.sleep(500)`, `Future.get()`, blocking JDBC, or 500 ms of continuous CPU work.

```mermaid
sequenceDiagram
    participant A as Channel A
    participant EL as Single EventLoop thread
    participant B as Channel B
    participant TIMER as Timer on EventLoop
    A->>EL: channelRead: starts blocking for 500 ms
    Note over EL: EventLoop is occupied
    B-->>EL: Bytes arrived at socket, need reading
    TIMER-->>EL: Scheduled task due
    EL->>EL: Blocking call returns
    EL->>B: Read and run pipeline when its turn comes
    EL->>TIMER: Run timer late
```

Visible effects can include higher request latency, delayed heartbeats, late timeouts, slower write completions, and growing task queues. **You cannot fix the issue by calling `ctx.executor().execute(() -> blockingCall())`** if `ctx.executor()` is still the EventLoop.

### 7.1. How to Isolate Slow Work

A typical design:

```text
EventLoop
  receive data → decode frame → check quota
                             │
                             ▼
                 bounded business executor
                  blocking JDBC / heavy CPU
                             │
                      completion callback
                             │
                             ▼
           route state update back to EventLoop if needed
                             │
                       writeAndFlush
```

The business executor needs bounded worker counts, bounded pending tasks, and a rejection policy. A pool with an unbounded queue can turn "EventLoop blocking" into "memory/latency flooding." When a Channel closes or a request times out, you must define how to discard stale results, decrement in-flight counts, and release buffers.

A **partial sample pattern**, assuming `businessPool` is an already-bounded `Executor`, and `legacyService` and `request` exist externally:

```java
// Called while on the EventLoop:
try {
    CompletableFuture
        .supplyAsync(() -> legacyService.query(request), businessPool)
        .whenComplete((result, error) -> {
            // Callback may run on businessPool.
            ctx.executor().execute(() -> {
                if (!ctx.channel().isActive()) {
                    return;
                }
                if (error != null) {
                    ctx.fireExceptionCaught(error);
                } else {
                    ctx.writeAndFlush(encodeResult(result));
                }
            });
        });
} catch (RejectedExecutionException overloaded) {
    // Apply overload policy: return error / close / pause reads...
}
```

This is **not a complete copy-pasteable Java example**: it needs imports, result type definitions, timeouts/cancellations, and data ownership guarantees. If `result` is a `ByteBuf` or an outbound message with reference-counted resources, you must handle Channel close, error, or rejection paths to avoid leaks.

Another option is assigning a handler to a `DefaultEventExecutorGroup` when adding it to the pipeline, though those threads are still finite and the handler's callbacks will run on `ctx.executor()`, different from the I/O EventLoop. Offload only the work that needs offloading, and measure load before moving an entire pipeline to another executor.

## 8. Task Counts, Fairness, and Backpressure

The EventLoop must service both Channel I/O and tasks/timers. Therefore **the EventLoop's task queue is also a source of resource pressure**. An application that continuously enqueues Runnables faster than the EventLoop executes them will accumulate work, pin references to messages/Channels, and increase latency.

| Source of pressure | Symptom | Throttling / mitigation |
| --- | --- | --- |
| Inbound from one client too fast | CPU-heavy decoding handlers, other Channels delayed | Frame limits, per-client quotas, controlled read pausing |
| Outbound when peer reads slowly | Write buffer grows, `isWritable()` turns false | Monitor `channelWritabilityChanged`, slow down message production |
| Too many `execute(...)` tasks | Long queue, rising tail latency, many retained closures | Bound task/in-flight counts, batch tasks reasonably, controlled rejection |
| `schedule(...)` creating uncancelled tasks | Timers retain references, memory and callback counts grow | Cancel `ScheduledFuture` with lifecycle; avoid duplicate scheduling |
| Timer callback doing heavy work | Missed heartbeat cadence, delayed I/O | Timers should only check/dispatch short work; offload heavy work |
| Business executor saturated | Slow completions, app accumulates pending requests | Bounded queues, timeouts, circuit breakers, and load shedding |

### 8.1. Backpressure at the Socket and Application Layers

Netty provides throttling tools:

- `channel.isWritable()` reflects writability according to write buffer/watermark mechanics; it **does not** guarantee the peer has read the data.
- `channelWritabilityChanged()` signals changes in writability; it can be used to pause sources generating outbound messages.
- `channel.config().setAutoRead(false)` can stop automatically issuing read operations; re-enable it or call `read()` explicitly when ready. It does not make bytes already sent on the wire or in kernel buffers vanish immediately.
- For Reactive Streams at the Reactor Netty/WebFlux layer, demand signals such as `request(n)` help throttle publishers; that does not replace socket quotas, buffer limits, or request deadlines.

Avoid both extremes: letting the EventLoop process unbounded volume, or turning off `autoRead` and never re-enabling it. Always define the condition to return to normal reading and guard against the Channel closing while work is pending.

### 8.2. Is `setIoRatio(...)` a Magic Button?

Some EventLoop implementations like `NioEventLoop` in Netty 4.x have an I/O vs. task time-allocation mechanism, and `NioEventLoopGroup` exposes related settings like `setIoRatio(...)`. This is an implementation/scheduling parameter; **it does not turn a blocking callback into an asynchronous one**, does not guarantee strict fairness across Channels, and does not replace task/queue limits.

If tuning is genuinely needed, first measure event-loop lag, tail latency, CPU, Channel count, queue depth, idle ratio, and handler durations. Only change parameters after identifying the bottleneck and testing with the exact transport and version.

## 9. Lifecycle and Error Handling of Tasks and Timers

An EventLoop has a lifecycle. During shutdown, the executor may reject new work or stop servicing tasks per Netty's shutdown policy. Every task serving a Channel should specify:

1. **Creation:** does the task start at `channelActive`, when reading a request, or after connection authentication?
2. **Ownership:** does the task belong to the Channel, to a request, or to a global service?
3. **Termination condition:** single execution, timeout, request completion, Channel inactive, or service shutdown?
4. **Cancellation:** keep the `ScheduledFuture` reference and call `cancel(false)` when no longer needed; avoid continuing to run on a closed Channel.
5. **Errors:** a Runnable throwing an exception does not automatically become an inbound handler message; wrap errors, log, update metrics, and define appropriate close/retry policies.
6. **Resources:** any message/`ByteBuf` kept across callback or queue boundaries must have a clear `retain()`/`release()` contract.

### 9.1. The `ByteBuf` Trap When Moving Work to the Task Queue

`SimpleChannelInboundHandler<ByteBuf>` normally auto-releases the inbound reference after `channelRead0` finishes. Incorrect code:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf input) {
    ctx.executor().execute(() -> {
        // WRONG: input may already be auto-released before the task runs.
        consume(input);
    });
}
```

You can replace this by **copying the needed data immediately in the callback** and passing an independent structure to the task. If you must retain the buffer, apply reference counting across the full lifecycle:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf input) {
    ByteBuf retained = input.retainedDuplicate();
    try {
        ctx.executor().execute(() -> {
            try {
                consume(retained);
            } finally {
                retained.release();
            }
        });
    } catch (RejectedExecutionException reject) {
        retained.release();  // Task was not accepted; reclaim it ourselves.
        throw reject;
    }
}
```

This is an illustrative handler snippet assuming `consume(...)` only reads or respects ownership of `retained` and does not `release` the passed reference itself. `retainedDuplicate()` creates a view with an extra retained reference **without copying the byte contents**; do not mutate the underlying data concurrently. If an independent snapshot is needed, consider `copy()` and release that independent reference under the same principle. Every outbound transfer, request cancellation, or executor rejection path must have a matching release path.

## 10. Testing Task/Timer Behavior with EmbeddedChannel

`EmbeddedChannel` lets you exercise a pipeline without opening real TCP sockets. Methods `runPendingTasks()` and `runScheduledPendingTasks()` help drive tasks on the simulated executor. You should not use `Thread.sleep(...)` in unit tests to wait on controllable timers.

Simple example testing the task queue and a zero-delay timer:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class EventLoopTasksTestExample {
    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel();
        AtomicInteger count = new AtomicInteger();

        try {
            channel.eventLoop().execute(count::incrementAndGet);
            channel.runPendingTasks();
            if (count.get() != 1) {
                throw new AssertionError("Queued task did not run");
            }

            channel.eventLoop().schedule(
                count::incrementAndGet, 0, TimeUnit.MILLISECONDS);
            channel.runScheduledPendingTasks();
            if (count.get() != 2) {
                throw new AssertionError("Scheduled task did not run");
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

In `EmbeddedChannel` versions supporting simulated time control, you can use that API to test actual delayed tasks without relying on `sleep`. The test above only verifies a 0-delay task and **does not prove 200 ms or 5 s timing accuracy**.

For a handler holding `ScheduledFuture`s like `WorkHandler`, also test: two consecutive requests cancelling the old timer, closing the Channel cancelling the heartbeat, and no outbound writes after the Channel becomes inactive. `EmbeddedChannel` primarily tests callback logic; NIO/epoll/kqueue selection, sockets, TLS, cross-executor races, and real backpressure require separate integration tests.

## 11. Observability and Diagnostics

When latency rises even though overall CPU is low, inspect **each EventLoop thread** and the interplay among I/O callbacks, tasks, and timers:

| Symptom | Likely cause | Evidence to collect |
| --- | --- | --- |
| Multiple Channels slow down together on one worker | Blocking handler or long CPU work | Thread dumps, stack profiling, callback durations |
| Heartbeat is due but runs late | Busy EventLoop or long task queue | EventLoop lag, scheduled vs. actual timestamps, queue metrics |
| Outbound memory grows | Slow-reading peer, uncontrolled writes | `isWritable`, write-buffer watermarks, memory allocator metrics |
| Task/timer counts grow continuously | Duplicate scheduling, missing close cancellation | Active scheduled operation counts, Channel active/inactive, heap references |
| Missing callbacks after shutdown | Tasks cancelled/rejected by executor lifecycle | Shutdown logs, rejections, group state |
| Reply ordering errors | Completions from multiple workers or unclear submit order | Per-Channel sequence numbers, enqueue/dequeue logs |
| `IllegalReferenceCountException` errors | `ByteBuf` used after release or double-released | Resource leak detection, ownership traces, cancel/error paths |

You can measure **event-loop lag** with a very lightweight `schedule` task: record `System.nanoTime()` when scheduling, then capture the actual time when the callback executes to estimate delay past the expected deadline. However, the measurement itself creates tasks, so run it at an appropriate frequency and avoid "measuring load" with thousands of timers per Channel.

There is no single callback duration that is "safe for all applications." A task of a few milliseconds may already be too long if the EventLoop serves many latency-sensitive connections; conversely, processing a small frame in microseconds may be normal. Set budgets based on SLOs, throughput, and real measurements.

## 12. Misconceptions to Avoid

| Misconception | Accurate understanding |
| --- | --- |
| "Every I/O event spawns a thread" | An EventLoop serves multiple Channels using a small number of threads |
| "`execute` means run in parallel" | The task is placed on the executor; on the same EventLoop it does not run in parallel with other callbacks of that same thread |
| "`schedule` creates a thread that sleeps waiting" | Scheduled tasks are managed by the executor/timer and serviced when due, without requiring a separate sleeping thread per timer |
| "A 200 ms timer will run at exactly 200 ms" | A busy EventLoop can delay callbacks |
| "I/O is always processed before tasks" | There is no strict universal ordering guarantee across work sources |
| "Putting blocking JDBC inside `execute` offloads it" | The task still blocks if submitted to the same I/O EventLoop |
| "Custom tasks disappear automatically when a Channel closes" | The application must manage `ScheduledFuture`/request lifecycles and perform controlled cancellation |
| "Thread-safe Channel APIs protect all application fields" | State shared across executors still needs confinement or synchronization |
| "Successful `writeAndFlush` means the peer finished processing" | The future reports the result at the Netty layer; business confirmation requires an application acknowledgment |
| "Native epoll fixes blocking handlers" | Transport choice does not make blocking work non-blocking |

## 13. Hands-on Exercises

1. **Observe the three work sources:** Run `EventLoopWorkDemo`, open three TCP clients, and send requests at different times. Record `IO READ`, `QUEUED TASK`, `DELAYED TASK`, `HEARTBEAT`, and `thread` logs. When two Channels share an EventLoop, do they share the worker thread?
2. **Latest timer:** Send `one` and `two` less than 200 ms apart. Explain why `one`'s timer may be cancelled leaving only the delayed response for `two`. What if `one`'s timer already executed before cancellation?
3. **Blocking:** Only in a test environment, add `Thread.sleep(500)` inside a `channelRead0` callback and observe delayed timers and responses on another Channel. Remove the blocking call after measuring.
4. **Offloading:** Replace the blocking call with a bounded business executor. Trace where messages go from EventLoop to pool and where completions return to the EventLoop; identify who manages timeouts, cancellation, ordering, and buffers.
5. **Idle timeout:** Replace the custom heartbeat timer with `IdleStateHandler` in the pipeline. Test both silent clients and continuously sending clients; distinguish **read idle** from an overall request deadline.
6. **ByteBuf:** Write a unit test for a handler that receives a `ByteBuf` and schedules work. Intentionally omit `retain()` to observe the use-after-free hazard, then fix it by copying data or retaining with a matching `release`; ensure the test releases all resources.
7. **Backpressure:** Build an outbound producer that sends faster than the peer can receive. Monitor `isWritable()` and implement a pause-sending policy; explain why both the task queue and write buffer need bounds.

Answer the final three questions yourself: **Who generates I/O events? Who decides when a `Runnable` executes? Who is responsible for cancelling a completed request's timer?** The answers respectively are **the transport/Channel with its EventLoop**, **the EventLoop's executor and scheduling mechanism**, and **the application/handler code owning the task**. When all three types of work share one EventLoop, the most important rules are to keep callbacks short, avoid blocking, and manage lifecycles and load with bounds.

## References

- [Netty 4.x User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — EventLoop](https://netty.io/4.1/api/io/netty/channel/EventLoop.html)
- [Netty 4.1 API — EventExecutor](https://netty.io/4.1/api/io/netty/util/concurrent/EventExecutor.html)
- [Netty 4.1 API — NioEventLoopGroup](https://netty.io/4.1/api/io/netty/channel/nio/NioEventLoopGroup.html)
- [Netty 4.1 API — ChannelHandlerContext](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html)
- [Netty 4.1 API — IdleStateHandler](https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)

# Submitting Work to an EventLoop from Another Thread

> **Chapter:** EventLoop  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous clients and servers with Netty, understanding `EventLoop`, `Channel`, pipelines/handlers, codecs, TCP/UDP transports, `ByteBuf`, reference counting, backpressure, TLS, and `EmbeddedChannel` testing. This lesson focuses on **routing work from other threads back to the executor owning the Channel/handler**, without blocking the I/O processing loop.

Suppose a Netty TCP server receives a command, offloads heavy work to a business processing pool, and then sends the result over the socket. The work finishes on a **worker thread**, whereas I/O events and connection-private state are normally handled on the **EventLoop**. If session state is mutated haphazardly from both places, the application quickly runs into race conditions, out-of-order replies, or writes to closed Channels.

The deliberate approach is: **offload blocking work off the EventLoop, then schedule the step that touches connection state back onto the appropriate executor**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why an `EventLoop` typically serves multiple `Channel`s and why its thread must not be held for blocking work.
2. Distinguish `channel.eventLoop()`, `ctx.executor()`, `EventLoopGroup.next()`, and `EventExecutorGroup` when submitting tasks.
3. Use `execute(...)` to enqueue work from other threads; use `schedule(...)` or `scheduleAtFixedRate(...)` for timed tasks.
4. Design the path from `channelRead0` → business executor → EventLoop → `writeAndFlush` with Channel lifecycle checks.
5. Distinguish **thread confinement** from **thread safety**, and understand ordering limits across multiple asynchronous completions.
6. Manage `ByteBuf` ownership, queue bounds, `RejectedExecutionException`, and backpressure across thread transitions.
7. Write a Netty 4.x TCP example and test task-posting logic with `EmbeddedChannel`.

## 2. Why Do We Need to Submit Work from Another Thread?

Netty follows an event-driven model: an `EventLoop` group processes I/O events and tasks associated with registered `Channel`s. In standard NIO TCP setups, a child `SocketChannel` is usually bound to **one EventLoop** for the duration of its registration; that EventLoop can serve **many** Channels.

```mermaid
flowchart LR
    C1["Channel A"] --> EL["Worker EventLoop #1"]
    C2["Channel B"] --> EL
    C3["Channel C"] --> EL
    EL --> P["Pipeline callbacks / I/O events"]
    P --> W["Blocking worker pool"]
    W -->|submit completion| EL
```

If a handler on an EventLoop calls `Thread.sleep(500)`, a 500 ms synchronous JDBC query, or `Future.get()` to wait for a result, **other Channels sharing that EventLoop may have to wait too**. Moving slow work to another executor lets the EventLoop return to servicing sockets.

However, once the worker returns, the application often needs to perform Channel-scoped steps: check whether the connection is still alive, update session state, write a response, finish the request, or resume reading. Rather than letting workers touch all state directly, you can **post a `Runnable` back to the executor owning that state**.

Sequence example:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Netty EventLoop
    participant P as Business worker pool
    C->>E: TCP request
    E->>E: Frame decode → command
    E->>P: Submit slow business task
    Note over E: EventLoop continues I/O for other Channels
    P-->>P: Business result
    P->>E: execute(() → handle completion)
    E->>E: Check Channel is still active
    E->>E: Update session / write response
    E-->>C: TCP response
```

The arrow from worker back to EventLoop is **enqueuing a task**, not a synchronous call waiting for the EventLoop to finish executing it.

## 3. Where Can Tasks Be Submitted?

### 3.1. `channel.eventLoop()` — The EventLoop Bound to the Channel

Once a `Channel` is registered, `channel.eventLoop()` returns the `EventLoop` serving that Channel. Submitting a task:

```java
EventLoop loop = channel.eventLoop();

loop.execute(() -> {
    // Executed by the Channel's EventLoop.
    if (channel.isActive()) {
        channel.writeAndFlush(message);
    }
});
```

This clearly expresses the intent to **return to the Channel's I/O thread**. The example assumes `channel` is registered and `message` has valid ownership. `execute` enqueues the task for execution; it **does not promise the task has finished when the method returns**.

### 3.2. `ctx.executor()` — The Executor Bound to the Handler Context

`ChannelHandlerContext` has an `EventExecutor` returned by `ctx.executor()`. When a handler is added normally via `pipeline.addLast(handler)`, this executor is usually the Channel's EventLoop. However, Netty lets you attach a handler to a separate `EventExecutorGroup`:

```java
pipeline.addLast(businessGroup, "business", businessHandler);
```

In that case, `ctx.executor()` can be an **executor belonging to `businessGroup`**, distinct from `channel.eventLoop()`.

This matters greatly:

- To act on the **Channel's EventLoop**, pick `channel.eventLoop()`.
- To continue work on the **same executor running a handler's callbacks**, usually pick `ctx.executor()`.
- When a handler has private state and is attached to a custom executor, posting results to `channel.eventLoop()` does not automatically serialize with that handler's callbacks on the other executor.

Do not treat `ctx.executor()` and `channel.eventLoop()` as always synonymous. Know which executor each pipeline handler uses.

### 3.3. `eventLoopGroup.next()` Does Not Mean "The Current Channel's EventLoop"

`EventLoopGroup.next()` picks an `EventLoop` from the group for registering Channels or submitting general work. It **does not guarantee** returning the EventLoop managing a specific Channel.

```java
EventLoop arbitrary = workerGroup.next(); // May be a different loop.
EventLoop owner = channel.eventLoop();     // Loop bound to this Channel.
```

When updating Channel state under thread-confinement rules, use `owner` or the handler executor designed to own that state. Never pick an arbitrary EventLoop just because it belongs to the same group.

### Executor Selection Table

| Scenario | Appropriate target | Reason |
| --- | --- | --- |
| Task touching Channel-private state on the I/O loop | `channel.eventLoop()` | Targets the exact owning loop |
| Continuing callbacks of a handler with a custom executor | `ctx.executor()` | Keeps the same executor as the handler callbacks |
| Blocking JDBC/HTTP/file work | Dedicated bounded executor | Avoids holding the EventLoop |
| Work not bound to a specific Channel | Business executor or deliberately chosen group | No Channel affinity needed |
| Scheduling a timeout bound to a Channel | `ctx.executor().schedule(...)` or `channel.eventLoop().schedule(...)` per ownership | Timer callback runs on the chosen executor |

## 4. How Does `execute(...)` Work?

`EventLoop`/`EventExecutor` supports `execute(Runnable)`. When called from another thread, the executor puts the task into a thread-safe queue; the EventLoop polls and runs tasks alongside its I/O and task schedule.

```text
Business thread                         Channel EventLoop
----------------------------------      -------------------------------
create immutable result
loop.execute(task)
  └── enqueue task -------------------> task queue
return to business thread               process I/O / other tasks
                                        take task
                                        update Channel/session state
                                        write response
```

Points to remember:

1. **`execute` does not wait for the result.** It only asks the executor to accept the task; if the executor is shutting down, the call may be rejected.
2. **Tasks have no fixed completion latency.** The EventLoop also handles I/O and other tasks. Do not treat it as a real-time scheduler.
3. **Keep tasks small and non-blocking.** Moving a `Thread.sleep` onto the EventLoop via `execute` leaves the blocking bug intact.
4. **No new thread is created per task.** Calling `execute` delegates to the existing executor, not `new Thread(...)`.
5. **Objects crossing thread boundaries need clear ownership.** Prefer decoded immutable data such as `String` or immutable DTOs instead of holding a `ByteBuf` about to be auto-released.
6. **Never call `Future.get()` on the EventLoop to wait on a task you just posted.** That can deadlock or stall I/O.

### What Does `inEventLoop()` Help With?

`EventLoop.inEventLoop()` indicates whether code is currently running on the queried EventLoop's thread. Use it to verify assumptions:

```java
EventLoop owner = channel.eventLoop();

if (owner.inEventLoop()) {
    updateChannelState();    // Already on the right thread.
} else {
    owner.execute(this::updateChannelState);
}
```

This snippet assumes `updateChannelState` is an application-defined method and that the state **genuinely belongs to the Channel's EventLoop**. Some systems intentionally enqueue unconditionally to avoid reentrancy and unify ordering; choosing direct execution vs. enqueuing must follow the handler's contract.

`inEventLoop()` is also useful in test environments to catch code accidentally running on a worker thread.

## 5. Minimal Example: Worker Returning Results to the Right EventLoop

Suppose an async callback runs on a thread outside Netty and yields a `String` result:

```java
void onBusinessResult(ChannelHandlerContext ctx, String result) {
    EventLoop owner = ctx.channel().eventLoop();
    try {
        owner.execute(() -> {
            // Connection may have closed while the task waited.
            if (!ctx.channel().isActive()) {
                return;
            }
            ctx.writeAndFlush(result + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        });
    } catch (RejectedExecutionException stopped) {
        // EventLoop may be shutting down. Record metrics/cancel task per policy.
        // Do not loop infinitely or block here "waiting for the loop to come back."
    }
}
```

Key imports:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.EventLoop;
import java.util.concurrent.RejectedExecutionException;
```

**Meaning of each step:**

- `owner.execute(...)` is the thread-transition boundary; the worker does not wait for the write to complete.
- Check `isActive()` **inside the task**, since the connection could close after the task is enqueued.
- `ctx.writeAndFlush(...)` traverses the outbound pipeline; encoders must be positioned in the right order.
- The listener runs when the write succeeds or fails in Netty; **success does not prove the peer processed** the result.
- `RejectedExecutionException` must be caught, especially during shutdown or executor rejection. Release any resources the worker still owns, if applicable.
- `String` here does not use reference counting; if switched to `ByteBuf`, you must release it when the Channel closes or submission is rejected.

If the handler uses a custom executor, revisit Section 3.2 before choosing the owner: handler state may belong to `ctx.executor()`, while the EventLoop manages Channel I/O.

## 6. Netty 4.x TCP Example: Offloading Slow Work and Returning to the EventLoop

The following example can live in a single file `OffloadedCommandServer.java`. The server treats **each UTF-8 line as one request**, offloads simulated blocking work to a bounded-queue pool, and posts response writing back to the handler's executor. The example's pipeline **does not attach a custom `EventExecutorGroup`**, so `ctx.executor()` is the child Channel's EventLoop.

This code is designed to illustrate thread boundaries and basic overload handling; it does not yet enforce response ordering across multiple concurrent requests on one connection.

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
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class OffloadedCommandServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        // Bounded business pool: prevents unbounded queue memory growth.
        ThreadPoolExecutor businessPool = new ThreadPoolExecutor(
            4,
            4,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(128),
            new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(8192))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new CommandHandler(businessPool));
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Listening on TCP port 9000");
            server.closeFuture().sync();
        } finally {
            // Brief wait on main thread; do not block EventLoop callbacks.
            businessPool.shutdown();
            if (!businessPool.awaitTermination(10, TimeUnit.SECONDS)) {
                businessPool.shutdownNow();
            }
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    // One handler instance per Channel; no shared mutable state.
    public static final class CommandHandler
            extends SimpleChannelInboundHandler<String> {
        private final ThreadPoolExecutor businessPool;

        public CommandHandler(ThreadPoolExecutor businessPool) {
            this.businessPool = businessPool;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String command) {
            // command is an independent String; no inbound ByteBuf retained.
            try {
                CompletableFuture
                    .supplyAsync(() -> blockingWork(command), businessPool)
                    .whenComplete((result, failure) -> {
                        // Completion callback may run on any thread.
                        try {
                            ctx.executor().execute(() -> {
                                // In default pipeline: ctx.executor()
                                // is this Channel's EventLoop.
                                if (!ctx.channel().isActive()) {
                                    return;
                                }

                                String response = failure == null
                                    ? result
                                    : "ERR processing_failed";

                                ctx.writeAndFlush(response + "\n")
                                   .addListener(
                                       ChannelFutureListener.CLOSE_ON_FAILURE);
                            });
                        } catch (RejectedExecutionException stopped) {
                            // EventLoop may have stopped when job finished.
                            // String needs no release; log/metric here.
                        }
                    });
            } catch (RejectedExecutionException overloaded) {
                // Pool is full. Reply directly on the handler's EventLoop.
                ctx.writeAndFlush("ERR server_busy\n")
                   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            }
        }

        private static String blockingWork(String command) {
            // SIMULATES blocking I/O latency; never call on the EventLoop.
            try {
                Thread.sleep(50);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(
                    "Business task interrupted", interrupted);
            }

            if (command.equals("PING")) {
                return "PONG";
            }
            if (command.startsWith("ECHO ")) {
                return command.substring("ECHO ".length());
            }
            return "ERR unknown_command";
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }
}
```

### Reading the Example Chronologically

1. **Receive request:** TCP transport reads bytes, `LineBasedFrameDecoder` splits messages on `\n`, `StringDecoder` yields a `String`. `channelRead0` is running on the EventLoop.
2. **Handoff:** `CompletableFuture.supplyAsync(..., businessPool)` queues `blockingWork` into the separate pool. `channelRead0` returns promptly so the EventLoop can serve other Channels.
3. **Process on worker:** `blockingWork` simulates slow I/O with `Thread.sleep`, **strictly inside the business pool**. In real applications, replace with actual business services; prefer async APIs when available.
4. **Receive completion:** `whenComplete` may run on a worker or a completing thread; if the future is already complete when the callback is registered, it can even run immediately on the registering thread. Therefore **never assume `whenComplete`'s thread is the EventLoop**.
5. **Return result to handler's owning executor:** `ctx.executor().execute(...)` enqueues the Channel check and response write onto the designated executor—in this example, the Channel's EventLoop.
6. **Write through pipeline:** `StringEncoder` precedes `CommandHandler`, so outbound `ctx.writeAndFlush(String)` is encoded to UTF-8 before hitting the socket. The trailing `\n` helps the client delimit messages.
7. **Clean up resources:** When the server shuts down, `businessPool` is shut down first, followed by EventLoopGroups. Never call `awaitTermination` or `sync()` inside EventLoop callbacks.

### Limitations to State Clearly

- `Thread.sleep(50)` is a blocking simulation, **not a business processing technique**.
- The pool has a global queue limit, yet **no per-Channel in-flight limit**. One fast-sending client can fill the pool and affect other clients.
- Requests run concurrently; **responses can return out of request order**. If the protocol requires ordered replies, serialize processing/writing or use a bounded reorder buffer (see Section 8).
- The example replies `ERR server_busy` when the pool rejects, without implementing rate limits, timeouts, circuit breakers, metrics, or full graceful connection draining.
- If worker tasks are still running during server shutdown, callbacks posting results back to the EventLoop can be rejected; production applications need unified cancellation, cleanup, and shutdown policies.
- Do not call `ctx.executor().execute(...)` mechanically for **trivial computations**; if code is already on the right executor, an extra queue hop may be unnecessary.

## 7. Can `writeAndFlush` Be Called Directly from a Worker?

Netty's write APIs are designed to be callable from other threads; Netty normally dispatches the operation to the pipeline/Channel's appropriate executor. Thus the following can work:

```java
// Callback running on a worker thread:
ctx.channel().writeAndFlush("PONG\n");
```

However, **being able to call write APIs from another thread** does not grant **permission to mutate arbitrary handler state from that thread**.

For instance, a handler storing `pendingRequestCount` or `lastResponseId` and updating it from both `channelRead0` and worker callbacks risks race conditions. Writing directly via `channel.writeAndFlush` also starts outbound traversal from the **tail of the pipeline**, unlike `ctx.writeAndFlush` which starts from the context. The two can traverse different outbound handlers depending on the pipeline.

When you need to control **Channel-private state**, outbound decisions, timeouts, and ordering within one unified logic flow, posting completions back to the state-owning executor makes the code far easier to reason about.

### Thread Confinement Is Not Absolute Thread Safety

Sequential processing of a Channel on its EventLoop avoids contention **only if every access to that state actually happens on that same executor**. The rule does not protect:

- Mutable singletons shared across multiple Channels/EventLoops.
- A handler bound to a custom `EventExecutorGroup` whose state is mutated from a different EventLoop.
- `CompletableFuture` callbacks or third-party library timers running on their own threads.
- Mutable data passed to a worker while the handler keeps mutating it.
- Task scheduling after the Channel closes or the executor stops.

State shared across multiple Channels still requires thread-safe design, key-based partitioning, or clear ownership rules.

## 8. Execution Order: What Does FIFO Mean, and What Does It Not Mean?

Suppose the server receives two requests on the same Channel:

```text
EventLoop receives A → dispatches A to worker
EventLoop receives B → dispatches B to worker

Worker B finishes first → posts completion(B)
Worker A finishes later → posts completion(A)
```

When two workers post tasks in completion order, the EventLoop can process **completion B before A**. Even though the executor dequeues tasks in enqueue order, that **does not guarantee results return in request order**.

### Different Levels of Guarantees

| Situation | What you can rely on | What you must not infer |
| --- | --- | --- |
| Same thread enqueues A then B to the same executor | Standard EventLoop queues preserve enqueue order A before B | That A and B finished running before `execute` returned |
| Two workers concurrently enqueue results | Executor orders them by actual task acceptance order | That enqueue order reflects original request order |
| Two offloaded requests run in parallel | Each task can complete independently | That responses automatically match request order |
| `writeAndFlush` called from multiple threads | Netty coordinates outbound writes in acceptance order | That two racing workers preserve intended business order |
| Task scheduled via `schedule` | Runs when due and the executor gets a turn | Exact execution down to the millisecond |

### If the Protocol Requires Preserving Response Order

Several options exist:

1. **Process one request at a time per Channel**: dispatch the next request to a worker only after the previous finishes. Easy to keep ordered, but causes head-of-line blocking.
2. **Include a request ID in the protocol**: allow out-of-order completions; the client matches results by ID.
3. **Reorder at the Channel**: assign each request a sequence number upon entering the EventLoop; post completions back to the same executor, store results in a bounded map, and flush consecutively starting from the lowest unsent sequence.

Conceptual example of the third option, running **all of the code below on the same executor owning the Channel**:

```java
// Per-Channel handler fields: nextSubmitted, nextToSend, completedMap.
// completedMap and both counters are accessed ONLY on the handler's executor.

long sequence = nextSubmitted++; // On receiving request, before offloading.

// When worker completes:
ctx.executor().execute(() -> {
    completedMap.put(sequence, response);

    while (completedMap.containsKey(nextToSend)) {
        String next = completedMap.remove(nextToSend);
        ctx.write(next + "\n");
        nextToSend++;
    }

    ctx.flush();
});
```

This is **integration pseudocode**, not a standalone compilable class: fields, queue caps, timeouts, and exception handling must be implemented. **Reordering can pin completed results** if an early request stalls, so cap both in-flight requests and map capacity; never let one connection accumulate unboundedly.

## 9. `schedule(...)`: Deferring Tasks Without Blocking the EventLoop

`EventExecutor` supports delayed and periodic tasks. If you need a 5-second timeout, instead of `Thread.sleep(5000)` in a handler, use:

```java
ScheduledFuture<?> timeout = ctx.executor().schedule(() -> {
    if (ctx.channel().isActive()) {
        ctx.close();
    }
}, 5, TimeUnit.SECONDS);

// If the request finishes before the deadline:
timeout.cancel(false);
```

Imports:

```java
import io.netty.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
```

In a default handler, the timeout callback runs on the Channel's EventLoop. It does not occupy the EventLoop during the 5-second wait; the executor only runs the callback when its turn arrives.

**Timeout design notes:**

- Scope timeouts properly: connect, request, handshake, read/write idle, and business timeouts are distinct concepts.
- Cancel timeouts when requests complete and when the Channel closes to limit lingering tasks.
- Verify state/request ID inside the callback before closing the Channel; if an old request's timer fires late, it must not accidentally close a session handling a newer request.
- `schedule` does not guarantee nanosecond precision; callbacks can fire late when the EventLoop is overloaded.
- `scheduleAtFixedRate(...)` and `scheduleWithFixedDelay(...)` suit periodic tasks, provided callbacks stay short, have stop/cancellation policies, and do not crowd out I/O.
- If a periodic task needs heavy work, the timer should only trigger an offload, **never run heavy work on the EventLoop**.

## 10. `ByteBuf` Crossing Thread Boundaries: Avoiding Use-After-Release and Leaks

Netty typically delivers inbound bytes in **reference-counted** `ByteBuf`s. With `SimpleChannelInboundHandler<ByteBuf>`, the message is auto-released by default after `channelRead0`. If you hand that buffer to a worker and return immediately, the worker may access **an already-released buffer**.

### 10.1. Simplest Safe Approach: Copy Data into an Independent Object

If frames are relatively small, parse `ByteBuf` into a `String`, immutable DTO, or copy into a `byte[]` before offloading.

```java
// Example inside channelRead0 of SimpleChannelInboundHandler<ByteBuf>:
byte[] payload = new byte[msg.readableBytes()];
msg.getBytes(msg.readerIndex(), payload);

// payload is an independent array; worker can use it after the callback returns.
// Do not mutate payload concurrently from EventLoop and worker.
businessExecutor.execute(() -> process(payload));
```

`businessExecutor` and `process` are application-defined. If submission is rejected, handle the rejection branch per policy. Even after copying, never mutate the same `byte[]` across two threads without synchronization rules.

### 10.2. If You Must Keep the `ByteBuf`: Ownership Must Be Explicit

In some high-throughput data-transfer apps, copying can be expensive. You can call `retain()`/`retainedDuplicate()` to extend buffer lifetime, provided you release the exact matching count and handle worker-pool rejections.

```java
// Snippet inside SimpleChannelInboundHandler<ByteBuf>:
ByteBuf retained = msg.retainedDuplicate();

try {
    businessExecutor.execute(() -> {
        try {
            consumeReadOnly(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    retained.release();
    handleOverload();
}

// SimpleChannelInboundHandler continues to auto-release the original msg.
```

`consumeReadOnly` and `handleOverload` are illustrative functions. `retainedDuplicate()` has independent reader/writer indices yet **shares backing memory**; never mutate backing data concurrently from multiple threads. If passing a buffer to a Netty outbound API, **ownership may transfer onward** and must not be released again along the same handoff path. Always check the ownership contract of each decoder/encoder and handler.

### 10.3. What Can Be Pinned Inside a Task Queue?

A `Runnable`/lambda occupies more than its code footprint. It can also capture:

- Large `ByteBuf`s or `byte[]` arrays;
- `ChannelHandlerContext` / Channel / session objects;
- Request DTOs, trace contexts, or service references;
- Futures and callback chains.

If a queue holds tens of thousands of waiting tasks, captured objects can pin substantial memory even when tasks are created very quickly. **Bounding queues, task sizes, and in-flight requests** is mandatory when transferring work across threads.

## 11. Backpressure in Three Places: Inbound, Business Pool, and Outbound

Posting tasks back to the EventLoop properly is not enough to avoid overload. A single request may traverse three queues:

```mermaid
flowchart LR
    T["TCP input / decoder"] --> A["Business executor queue"]
    A --> E["EventLoop task queue"]
    E --> O["Netty outbound queue"]
    O --> K["Kernel send buffer / TCP peer"]
```

| Bottleneck | Symptom | Throttling to consider |
| --- | --- | --- |
| Inbound arrives too fast | Many unprocessed requests, rising allocations | Request/connection limits, rate limits, pause/resume reading |
| Business pool full | `RejectedExecutionException`, high queue wait | Bounded executor, overload replies, timeouts, shed source load |
| Completions flood back to EventLoop | EventLoop task latency rises | Controlled batching of small completions, in-flight caps |
| Netty outbound full | `channel.isWritable() == false`, pending bytes rise | Throttle replies/producers, monitor watermarks |
| Client reads slowly | TCP send buffer drains slowly, RTT/queues grow | End-to-end backpressure, cap response sizes |

### Distinguishing Three Kinds of "Capacity to Accept"

- **The pool having room** does not mean the Channel has room to write.
- **The EventLoop accepting `execute`** does not mean the task will run immediately.
- **`isWritable() == true`** primarily reflects Netty's writability state at that moment, not proof that the client received or processed data.

When a producer can emit bursts of data, check `isWritable()` and react to `channelWritabilityChanged`. `WRITE_BUFFER_WATER_MARK` provides signals, **not automatic producer throttling**.

For request/response flows, `AUTO_READ=false` can push pressure back to the TCP receive window, provided an event/plan exists to re-enable reading. Stopping reads while waiting for the next request needed to complete a workflow can create an application-level deadlock.

## 12. Shutdown, Cancellation, and Rejected Tasks

Between when a worker takes a request and when it posts completion:

1. The client may close the connection.
2. The handler may be removed from the pipeline.
3. A timeout may have already fired.
4. The EventLoop or custom executor may have shut down.
5. The worker pool may reject additional tasks.
6. The system may be draining existing connections for a deployment.

Therefore **never treat enqueuing as a guarantee the task will actually run**.

### Handling Rules

- **Before submitting to the business pool:** check in-flight quotas; if the pool rejects, return a clear error or close per protocol.
- **After the worker finishes:** wrap `execute(...)` with `RejectedExecutionException` handling.
- **When the task actually runs:** check `channel.isActive()`, whether the session/request is still valid, and the deadline. Send only if policy permits.
- **When the Channel closes:** cancel timeouts, mark requests obsolete, release any owned ByteBufs, and cancel work if the service supports it.
- **On application shutdown:** stop accepting new requests, drain/cancel bounded work, and shut down business pools and EventLoopGroups in proper order. Never block the EventLoop waiting for pools to terminate.
- **When a completion is discarded:** still release buffers, permits/semaphores, or external Channel resources; never just `return` and leak resources.

### `Future.cancel(...)` Is No Silver Bullet

Cancelling a future does not guarantee running work stops immediately. Blocking operations may not support interruption, or the result may have already been posted to the EventLoop. Design idempotency, deadline/request-ID checks, and cleanup in late-completion branches.

### Avoiding Race Conditions with Lifecycle Tokens

One technique is attaching a **request ID** or **generation token** to each session. The worker carries the immutable token; when completion reaches the Channel-owning executor, verify the token still matches the active session/request before mutating state. This is especially important for protocols supporting re-authentication, reconnects, or concurrent requests.

## 13. `EmbeddedChannel`: Testing Posted Tasks and Pipeline Writes

`EmbeddedChannel` lets you test handlers and pipelines without opening TCP sockets. It supports running pending tasks, making it useful for testing callbacks that are enqueued instead of run immediately.

### Testing Another Thread Posting a Task into the Simulated Event Loop

JUnit Jupiter + Netty 4.x example:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

class EventLoopPostingTest {
    @Test
    void postedResponseIsEncodedAfterPendingTasksRun()
            throws InterruptedException {
        EmbeddedChannel ch = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8)
        );

        AtomicReference<Throwable> workerFailure = new AtomicReference<>();

        try {
            Thread worker = new Thread(() -> {
                try {
                    ch.eventLoop().execute(
                        () -> ch.writeAndFlush("PONG\n")
                    );
                } catch (Throwable failure) {
                    workerFailure.set(failure);
                }
            }, "test-business-worker");

            worker.start();
            worker.join();

            assertNull(workerFailure.get());

            // Run Runnables posted to EmbeddedEventLoop.
            ch.runPendingTasks();

            ByteBuf response = ch.readOutbound();
            try {
                assertNotNull(response);
                assertEquals("PONG\n",
                    response.toString(StandardCharsets.UTF_8));
            } finally {
                if (response != null) {
                    response.release();
                }
            }

            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

What this test proves:

- Another thread can post a task to `EmbeddedChannel`'s executor.
- When the test explicitly runs pending tasks, the task calls `writeAndFlush` and data passes through the outbound `StringEncoder`.
- The `ByteBuf` read from outbound is owned by the test and must be released.

**Limitations:** `EmbeddedChannel` creates no real TCP sockets, does not assert production-like multi-thread concurrency, and does not measure selector/epoll, CPU scheduling, TCP backpressure, or external provider callback ordering. Real testing needs integration tests with real client/server networking and controlled executors.

### Additional Test Cases to Cover

| Case | What to verify |
| --- | --- |
| Worker callback finishes after Channel closes | No late response written, no buffer leaks |
| Worker pool rejects task | Returns `ERR server_busy` or clear error policy |
| EventLoop rejects tasks during shutdown | Catch rejection, clean up resources |
| Two requests finish out of order | Preserves protocol semantics (request IDs or reordering) |
| Request times out before completion | Does not update state or close the wrong session |
| Handler uses a custom `EventExecutorGroup` | Completions route back to the executor truly owning handler state |
| Inbound is an auto-released `ByteBuf` | Worker never reads buffer after release |
| Slow-reading client | No unbounded growth in business/EventLoop/outbound queues |

## 14. Common Mistakes When Dispatching Work Across Threads

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling blocking JDBC on the EventLoop | Many Channels sharing that loop slow down | Offload blocking work to a bounded pool or use async clients |
| Using `workerGroup.next()` to update an arbitrary Channel | Task can run on a different EventLoop | Use `channel.eventLoop()` or `ctx.executor()` matching ownership |
| Assuming `ctx.executor()` is always the Channel EventLoop | Fails when a handler uses a custom `EventExecutorGroup` | Check the executor attached to the context |
| Calling `execute` and immediately assuming the task completed | Races and premature state reads | Use explicit completions/futures or callbacks on the executor |
| Completion B finishes before A while assuming business FIFO | Out-of-order replies | Request IDs, serial execution, or bounded reordering |
| Capturing an auto-released `ByteBuf` for a worker | Use-after-release | Copy to independent data or explicit retain/release |
| Unbounded offload queue | Heap/direct memory growth, queue latency | Bounded executor, in-flight limits, overload policy |
| Not checking Channel state when task runs | Writes to closed Channels; processes expired requests | Check active/session/deadline inside the callback |
| Ignoring `RejectedExecutionException` | Dropped responses or leaked permits/buffers | Handle both worker submit and loop postback |
| Calling `Thread.sleep` in a task posted back to the EventLoop | Still blocks the EventLoop without fixing anything | Use `schedule` or offload |
| Calling `get()`/`join()` directly on the EventLoop | Deadlock or I/O stall | Continue with asynchronous callbacks |
| Assuming a successful write future means client processed it | Premature business confirmation | Design application ACKs if required |

## 15. Hands-on Exercises

### Exercise A — Tracing Thread Ownership Yourself

A Channel is registered with `EventLoop#2`, handler `H` is added via `pipeline.addLast(H)`, and the worker pool finishes computation on thread `business-3`. Describe:

1. Where does `channelRead0` run?
2. Is `CompletableFuture.whenComplete` guaranteed to run on `business-3`?
3. Where does `ctx.executor().execute(...)` route the completion?
4. If H was added via `pipeline.addLast(customGroup, H)`, what changes?
5. Why can `workerEventLoopGroup.next()` not replace `channel.eventLoop()` for thread affinity?

### Exercise B — Handling Out-of-Order Responses

Modify `OffloadedCommandServer` to support two requests:

```text
SLOW
FAST
```

Make `SLOW` take longer than `FAST` in the business pool. Compare:

- A protocol allowing out-of-order responses with request IDs.
- A protocol mandating strict request/response order.
- Memory and latency impact of holding `FAST` waiting on `SLOW`.

Add a per-Channel maximum in-flight request limit and observe behavior when exceeded.

### Exercise C — Preventing Leaks on Shutdown Paths

Write a test where a worker holds a retained `ByteBuf`, yet before posting completion the Channel closes or the executor rejects. Verify buffers and permits are released even when the response is discarded. Then switch to copying to `byte[]` and compare ownership complexity.

### Exercise D — Timeouts Without `sleep` on the EventLoop

Use `ctx.executor().schedule(...)` to set a request timeout. When the worker finishes early, cancel the timer. When a result arrives late, use a token/request ID to discard the response. Write tests covering timeout and completed-before-timeout under controlled scheduling.

### Review Questions

1. How does `EventLoop.execute` differ from `new Thread(...).start()`?
2. When can `channel.eventLoop()` and `ctx.executor()` differ?
3. Why does `EventLoopGroup.next()` not guarantee landing on the right Channel owner?
4. Why does `whenComplete` not automatically guarantee the callback runs on the EventLoop?
5. When is posting a new task unnecessary because you are already on the right executor?
6. Under what conditions can `execute` be rejected?
7. Does task-queue FIFO guarantee response order for two parallel business tasks?
8. If holding a `ByteBuf` past `SimpleChannelInboundHandler`, what must you do?
9. Which part of backpressure does `Channel.isWritable()` address, and what other queues must still be bounded?
10. What does `EmbeddedChannel.runPendingTasks()` verify, and what does it not verify?

## 16. Takeaways

In Netty, **a Channel has an EventLoop processing its I/O**, and each handler context has an executor dispatching its callbacks. When heavy work completes on another thread, **post connection-state handling back to the state-owning executor** using `execute(...)` or `schedule(...)`, keep tasks short, and re-check Channel lifecycle when the task executes. Offloading work to workers must go hand in hand with **queue/in-flight limits**, `ByteBuf` ownership, shutdown/rejection handling, timeouts, and **response-ordering** design. The goal is letting the EventLoop keep servicing many connections stably while business logic remains scalable and testable.

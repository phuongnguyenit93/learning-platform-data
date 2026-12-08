# EventLoop and the Execution Scope of Channel Work

In the **Netty Architecture** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module, understanding `EventLoop` properly is essential for building asynchronous TCP/UDP clients/servers and safely using `Channel`, `ChannelPipeline`, codecs, `ByteBuf`, backpressure, or TLS. The central question of this lesson is: **Which EventLoop manages a Channel, which tasks run where, and what happens if a task occupies the thread for too long?**

Netty uses a **finite number of EventLoop threads** to serve many connections. Once registered with an EventLoop, a Channel normally has its I/O and pipeline events processed on that EventLoop. **One Channel does not mean one thread**; many Channels can share a single EventLoop. This rule allows programming around sequential events per Channel, but it also means blocking an EventLoop affects multiple connections.

## 1. Learning Objectives and Terminology

After this lesson, learners can:

1. Distinguish between `EventLoopGroup`, `EventLoop`, `Channel`, `ChannelPipeline`, `ChannelHandler`, and `EventExecutor`.
2. Explain Channel registration with an EventLoop, Channel–EventLoop mapping, and why multiple Channels share one I/O thread.
3. Identify where `channelActive()`, `channelRead()`, `writeAndFlush()`, Future callbacks, `execute()` tasks, and `schedule()` tasks run.
4. Distinguish between the **Channel EventLoop** and an **executor assigned specifically to a handler**.
5. Know when per-Channel state can be accessed without locks, when synchronization is needed, and when work must be offloaded from the EventLoop.
6. Recognize the harm of blocking calls, overly long CPU processing, unbounded queues, and incorrect `ByteBuf` lifecycle usage.

| Component | Function | Important Scope |
| --- | --- | --- |
| `EventLoopGroup` | Group of EventLoops to register and manage Channels | A group can contain multiple EventLoops; servers typically use a boss group and a worker group |
| `EventLoop` | Executor tied to I/O processing that also executes tasks/timers | One EventLoop can serve many Channels |
| `Channel` | Represents a TCP connection, server socket, or endpoint/datagram channel | A Channel is registered with an EventLoop to perform I/O |
| `ChannelPipeline` | Chain of handlers processing inbound and outbound events | Bound to **one Channel** |
| `ChannelHandler` | Logic that receives/processes events or transforms data | By default runs on the pipeline context's executor; can be assigned a different executor |
| `ChannelHandlerContext` | Context of a handler in the pipeline | Provides `executor()`, `channel()`, `fireChannelRead()`, `writeAndFlush()`, etc. |
| `EventExecutorGroup` | Executor group that can supply a dedicated executor for a handler | Used to separate tasks from the I/O EventLoop, with appropriate bounds and trade-offs |

**An EventLoop is not just an application-written "while loop."** In Netty, it is an executor capable of accepting and running tasks, scheduling timers, and integrating with the transport's I/O mechanism, such as a NIO Selector for `NioEventLoop`.

## 2. How Is a Channel Bound to an EventLoop?

### 2.1. Mapping Multiple Channels to One EventLoop

```mermaid
flowchart TB
    G["Worker EventLoopGroup"] --> E1["EventLoop 1<br/>one thread executing I/O and tasks"]
    G --> E2["EventLoop 2<br/>one thread executing I/O and tasks"]
    E1 --> C1["Channel A"]
    E1 --> C2["Channel B"]
    E1 --> C3["Channel C"]
    E2 --> C4["Channel D"]
    E2 --> C5["Channel E"]
    C1 --> P1["Pipeline A"]
    C2 --> P2["Pipeline B"]
    C4 --> P4["Pipeline D"]
```

What to read accurately from the diagram:

- **`EventLoopGroup` is the collection**, while each **`EventLoop` is the execution unit**. The number of EventLoops and selection policy depend on how the group/transport is created and configured.
- Each **Channel has its own pipeline**. Channels sharing an EventLoop do not thereby share pipelines, sockets, or session state.
- Many Channels can **share a single EventLoop thread**. The EventLoop sequentially runs ready callbacks and tasks; it does not need to spawn a thread blocked on `read()` for every connection as in traditional blocking I/O models.
- For a registered Channel, `channel.eventLoop()` tells you which EventLoop manages the Channel at that time. Do not call this API before a Channel is registered and assume a valid EventLoop is always present.

During a connection's normal lifecycle, the Channel maintains **affinity** with its registered EventLoop until closed or deregistered. Netty does not automatically migrate active Channels to another EventLoop merely because one EventLoop is busy. Re-registering after deregistration is a distinct scenario that must obey transport and Channel lifecycle contracts; **migrating EventLoops mid-flight must not be treated as a routine load-balancing mechanism**.

### 2.2. Boss Group and Worker Group in a TCP Server

A common Netty TCP server configuration uses two groups:

```mermaid
flowchart LR
    L["New TCP client"] --> S["ServerChannel<br/>registered with boss EventLoop"]
    S -->|"accept"| A["New SocketChannel"]
    A --> W["Worker EventLoopGroup<br/>chooses one worker EventLoop"]
    W --> C["Register child Channel"]
    C --> P["Run child Channel pipeline"]
```

- **Boss EventLoop** typically monitors the server socket and accepts new connections.
- **Worker EventLoop** handles I/O for accepted connections, such as reading bytes, writing bytes, pipeline events, and child Channel tasks.
- `ServerBootstrap.group(bossGroup, workerGroup)` defines both roles; `.childHandler(...)` configures the pipeline of child Channels.
- In a Netty client, `Bootstrap` also registers the client Channel onto an EventLoop belonging to the configured group; there is no requirement for every application to have two groups.

Do not equate "boss handles accept" with "one boss per worker." One boss can accept many connections, and one worker can manage many Channels. The number of EventLoops is an architectural parameter chosen based on workload and real observation, not derived directly from connection count.

## 3. What Kinds of Work Does an EventLoop Execute?

An EventLoop for the NIO transport performs interrelated jobs:

1. **Detecting I/O readiness:** monitors registered Channels and dispatches read/write/connect events to the corresponding handlers.
2. **Invoking pipeline processing:** triggers events like `channelRegistered`, `channelActive`, `channelRead`, `channelReadComplete`, `channelInactive`, and parts of outbound behavior like write/flush when reaching the needed executor.
3. **Executing queued tasks:** e.g., `eventLoop.execute(runnable)` or internal tasks pushed onto the EventLoop when a Channel method is called from another thread.
4. **Running scheduled tasks:** `eventLoop.schedule(...)`, Channel-related timers, deadlines, or periodic tasks.
5. **Updating connection state:** completing/closing the Channel, notifying futures, and handling lifecycle-driven I/O changes.

```text
               EventLoop thread
                      │
           ┌──────────┴──────────┐
           │                     │
    I/O ready events       Task / timer queues
           │                     │
   Pipeline callbacks       execute / schedule
           │                     │
           └──────────┬──────────┘
                      │
           Executed sequentially on
          that EventLoop's thread
```

This diagram is a conceptual model. **Do not** interpret it as an absolute ordering guarantee across all I/O callbacks, regular tasks, and scheduled tasks. Netty has work-selection/execution strategies depending on the implementation; actual scheduling is also influenced by I/O readiness, callback execution duration, and queued task counts.

### 3.1. Sequential Execution Does Not Mean the Entire Server Runs Sequentially

When a Channel's handlers use the default EventLoop, its callbacks generally do not execute concurrently across multiple I/O threads. Consequently, per-Channel state accessed **only from that EventLoop** can be updated sequentially without locks between callbacks sharing the same executor.

However:

- **Channel A and Channel B on the same EventLoop** do not run on two separate threads; a long callback in A makes B wait.
- **Channel C on a different EventLoop** can be processed concurrently on another thread.
- **Two handlers with different executors** in the same pipeline can introduce a thread boundary when events pass between them.
- **Application-spawned threads / `CompletableFuture` / schedulers** may access Channel state from outside the EventLoop. In that case, you can no longer assume all accesses are serialized on one thread.

Therefore, the accurate statement is: **callbacks sharing the same `EventExecutor` are serialized on that executor**, rather than "any code touching a Channel automatically runs on the EventLoop."

### 3.2. What Is `inEventLoop()` Used For?

The API lets you check whether the current thread belongs to an executor:

```java
EventLoop ioLoop = ctx.channel().eventLoop();

boolean onIoLoop = ioLoop.inEventLoop();
boolean onHandlerExecutor = ctx.executor().inEventLoop();
```

In a pipeline **without a dedicated handler executor**, both results are typically `true` inside a handler callback. If a handler is assigned a separate `EventExecutorGroup`, `ctx.executor()` is the handler's executor, which **may differ** from `ctx.channel().eventLoop()`:

| Callback Context | `channel.eventLoop().inEventLoop()` | `ctx.executor().inEventLoop()` |
| --- | --- | --- |
| Default handler running on I/O EventLoop | `true` | `true` |
| Offloaded handler running on dedicated executor | Usually `false` | `true` |
| Arbitrary business thread reading both properties | Usually `false` | Usually `false` |

The table only illustrates common cases. Do not rely on thread names to verify correct execution placement; inspect the actual executor and design state-access boundaries explicitly.

## 4. Channel Lifecycle and Handler Execution Timing

For a TCP connection after being accepted, common milestones are:

```mermaid
sequenceDiagram
    participant B as Boss EventLoop
    participant W as Worker EventLoop
    participant C as Child Channel
    participant P as Child Pipeline
    B->>C: accept creates child Channel
    B->>W: register child Channel
    W->>P: channelRegistered
    W->>P: channelActive (when connection is active)
    loop Each data batch
        W->>P: channelRead(message)
        W->>P: channelReadComplete
        P->>W: write / flush (if replying)
    end
    W->>P: channelInactive (when connection becomes inactive)
    W->>P: channelUnregistered (after deregistration)
```

This is a **general sequence** when handlers use the default EventLoop; details can depend on transport, TLS, executor assignment, and close operations. Do not use a specific callback as a guarantee that the peer has read data written in a previous turn.

Milestones worth remembering:

- `ChannelInitializer.initChannel(...)` builds the pipeline for the Channel; initialization setup is not the place for blocking I/O.
- `channelRegistered` means the Channel has been registered with an EventLoop; it **does not mean** the TCP connection is active yet.
- `channelActive` signals the Channel has entered the active state; for a TCP client this can occur after connecting succeeds, and for an accepted child after initialization/registration.
- `channelRead` receives a message object (often a `ByteBuf` or decoded message), with no guarantee that one callback corresponds to one TCP packet or one application message.
- `channelReadComplete` signals the end of a read batch, not that the sender has finished a frame/request.
- `channelInactive` and `channelUnregistered` have different meanings: the Channel is no longer active versus no longer registered on the EventLoop.

If a handler is long and blocks inside `channelRead`, the EventLoop delays not only other read events, but also write completions, scheduled tasks, and timers for other Channels sharing that EventLoop.

## 5. TCP Server Example: Observing Each Channel's EventLoop

The following program uses **Netty 4.x**, starting only on `127.0.0.1:9001` for practice. It receives newline-terminated text lines, replies with `echo: <message>`, and prints the EventLoop/thread handling them. To make sharing visible, we use **two worker EventLoops**; connecting more clients than workers forces them to share an EventLoop.

Note: this example demonstrates thread affinity, not a production-ready protocol. A client is capped at 4 KiB per line by the decoder; real-world operation requires adding TLS if exposed over external networks, connection limits, timeouts, and monitoring.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoop;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

public final class EventLoopScopeServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("framer", new LineBasedFrameDecoder(4096))
                            .addLast("decoder", new StringDecoder(
                                StandardCharsets.UTF_8))
                            .addLast("encoder", new StringEncoder(
                                StandardCharsets.UTF_8))
                            .addLast("handler", new TraceHandler());
                    }
                });

            Channel server = bootstrap.bind("127.0.0.1", 9001)
                .sync()      // Wait only on the main thread.
                .channel();

            System.out.println("Listening on 127.0.0.1:9001");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class TraceHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            show("ACTIVE", ctx);
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String message) {
            show("READ: " + message, ctx);

            // Run a short task on the Channel's own EventLoop.
            EventLoop ioLoop = ctx.channel().eventLoop();
            ioLoop.execute(() -> {
                if (ctx.channel().isActive()) {
                    ctx.writeAndFlush("echo: " + message + "\n");
                }
            });

            // Timer runs on the same EventLoop when its turn comes.
            ioLoop.schedule(() -> show("TIMER", ctx),
                200, TimeUnit.MILLISECONDS);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }

        private static void show(
                String event, ChannelHandlerContext ctx) {
            EventLoop ioLoop = ctx.channel().eventLoop();
            System.out.printf(
                "%-15s channel=%s, thread=%s, onIoLoop=%s%n",
                event,
                ctx.channel().id().asShortText(),
                Thread.currentThread().getName(),
                ioLoop.inEventLoop());
        }
    }
}
```

Use a terminal supporting a TCP text client to connect, for example on systems with `nc`:

```bash
nc 127.0.0.1 9001
hello
another line
```

Each typed line followed by Enter forms a frame. The server replies `echo: hello` and `echo: another line` (the TCP client may also display local echo depending on the program). Open multiple client terminals and observe the thread names: multiple Channels can show the **same worker thread name**. With only two worker EventLoops, you should not expect each client to get its own dedicated thread.

**What the example proves:**

- `channelActive` and `channelRead0` use the EventLoop registered for the Channel when no separate `EventExecutorGroup` is assigned.
- `eventLoop.execute(...)` places short work onto the Channel's executor. Calling `execute` **does not create a new thread** and does not make the task run in parallel with other callbacks on the same EventLoop.
- `eventLoop.schedule(...)` also uses the EventLoop; the timer runs only when the EventLoop has time to serve it, so actual delay can exceed 200 ms if the EventLoop is busy.
- `SimpleChannelInboundHandler<String>` receives messages already decoded into `String`. Here there is no manual `ByteBuf` management; in handlers directly receiving `ByteBuf`, reference counting and ownership rules become critical.
- `.sync()` is used only on the **main thread** to start up and wait for server shutdown. Never put `sync()` inside `channelRead0` or EventLoop callbacks.

**Subtlety about ordering:** In the example, the reply is pushed onto the task queue with `ioLoop.execute`. This illustrates the queue mechanism rather than offering any clear benefit for a short echo write already running on the EventLoop. In real applications, you can call `ctx.writeAndFlush("echo: " + message + "\n")` directly. Do not infer that queueing tasks guarantees absolute ordering across callbacks, tasks submitted from other threads, and timers.

## 6. Where Do Calls from Other Threads to a Channel Go?

In practice, incoming data is not the only source of work. A business task or callback from another service may also want to send data over a Channel. Netty provides asynchronous Channel APIs, and when an operation must run on the right executor, the framework can **hand off execution through the relevant executor's queue**.

Example from a thread outside the EventLoop:

```java
// "ctx" is a still-valid ChannelHandlerContext.
// This code runs on a business thread.
String reply = "completed\n";

ctx.channel().eventLoop().execute(() -> {
    if (ctx.channel().isActive()) {
        ctx.writeAndFlush(reply);
    }
});
```

With an immutable `String`, the reply value can be passed across thread boundaries safely in this example. If passing a `ByteBuf`, you must determine **who still owns the buffer, whether `retain()` or a copy is needed, and when to `release()`**. Never retain a reference to an inbound buffer that was already auto-released by a handler and read it in a later task.

### 6.1. Thread-Safe APIs Do Not Automatically Make Your Own Code Thread-Safe

While many Channel operations such as `writeAndFlush(...)` can be called from different threads via Netty's mechanisms, that **does not** guarantee that mutable state created by the application is protected, or that concurrent writes from multiple threads will follow the desired protocol order.

Suppose two threads simultaneously send frames A and B. The actual order in which tasks enter the executor may differ from business expectations unless the application serializes the command source itself. Protocols requiring ordering must have an appropriate sequencing/queueing mechanism at a single point of ownership.

If a `nextSequence` variable is read/written across multiple threads, you cannot rely on "this is Channel state" to skip synchronization. A clean approach is to route **all updates to this variable** onto the same EventLoop:

```java
// Only update sessionState inside tasks running on ioLoop.
ioLoop.execute(() -> {
    sessionState.nextSequence++;
    // Use state owned by ioLoop here.
});
```

This example assumes `ioLoop` is the Channel's EventLoop and `sessionState` is private state created beforehand. State shared across multiple Channels/handlers requires an appropriate ownership or synchronization design.

### 6.2. Futures and Completion Callbacks

`Channel.writeAndFlush(...)` returns a `ChannelFuture`. The future reports **the outcome of the asynchronous operation inside Netty**, not a promise that the remote application has read or processed the data. Knowing that business logic completed on the other end requires an acknowledgment mechanism in the application protocol.

```java
ctx.writeAndFlush("response\n").addListener(future -> {
    if (!future.isSuccess()) {
        Throwable error = future.cause();
        System.err.println("Write failed: " + error);
        future.channel().close();
    }
});
```

Listeners are usually notified through the executor attached to the Future/Channel; do not assume every listener from every external library always runs on the Channel's EventLoop. Verify the execution context whenever callbacks update shared state.

**Do not call `future.sync()` or `future.await()` from an EventLoop to wait on an operation that needs that same EventLoop to complete.** Doing so can cause a deadlock or trigger Netty's blocking detector. Instead, use listeners or continue work reactively on events.

## 7. An Important Boundary: A Dedicated Executor for One Handler

By default, handlers in a Channel's pipeline run on the pipeline context's executor bound to the I/O EventLoop. Netty also lets you register a handler with a different `EventExecutorGroup`:

```java
import io.netty.util.concurrent.DefaultEventExecutorGroup;
import io.netty.util.concurrent.EventExecutorGroup;

// Created at server startup; reused across Channels.
EventExecutorGroup businessGroup = new DefaultEventExecutorGroup(4);

// Inside ChannelInitializer.initChannel(SocketChannel ch):
ch.pipeline()
    .addLast("framer", new LineBasedFrameDecoder(4096))
    .addLast("decoder", new StringDecoder(
        StandardCharsets.UTF_8))
    .addLast("encoder", new StringEncoder(
        StandardCharsets.UTF_8))
    .addLast(businessGroup, "business", new BusinessHandler());

// On server shutdown, shut down businessGroup cleanly.
```

This snippet illustrates part of a pipeline; classes/imports for `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder`, `BusinessHandler`, and `StandardCharsets` must be defined/imported as in the complete example.

When an inbound event passes through the decoding handlers and reaches `business`, Netty can switch execution to the executor supplied by `businessGroup` for that context. Thus, logic inside `BusinessHandler` runs on the **handler's executor**, typically a different thread from the Channel's I/O thread. This is a critical distinction:

```text
     Channel I/O EventLoop
                │
           framer/decoder
                │
       cross thread boundary
                ▼
    businessGroup EventExecutor
                │
       BusinessHandler callback
                │
       outbound/write via pipeline
                ▼
     Channel I/O EventLoop
       when I/O execution is needed
```

**Benefits:** Prevents business handler work from directly occupying the I/O EventLoop. Each `EventExecutor` in the group may serve multiple handlers/Channels, so duration and workload still must be managed.

**Limitations and trade-offs:**

- Separating the executor **does not turn a blocking operation into a non-blocking one**. It only shifts the wait onto a different execution resource.
- If a handler blocks for a long time, the worker thread in `businessGroup` is held, slowing down other handlers sharing that executor.
- Rapidly growing task queues can increase latency and memory usage; do not allow unbounded queues or unbounded parallelism.
- Events are serialized within the same handler context's executor by default, which **does not mean** every handler in the pipeline or every Channel uses the same thread.
- If you launch independent asynchronous commands whose results can finish out of order, you must restore order at the business layer if the protocol requires it.
- On server shutdown, manage the lifecycle of `businessGroup` alongside boss/worker groups; e.g., `businessGroup.shutdownGracefully()` when stopping acceptance and processing of new work.

Inside an offloaded `BusinessHandler.channelRead0`, `ctx.executor().inEventLoop()` can be `true` (running on the handler's own executor) while `ctx.channel().eventLoop().inEventLoop()` is usually `false`. Therefore, the method name `inEventLoop()` must be understood relative to **the executor being queried**.

### 7.1. How to Choose Where Long Work Runs

| Task | Suitable Location | Reason |
| --- | --- | --- |
| Decoding small frames, lightweight connection state updates | Default EventLoop/pipeline | Short execution keeps read/write flow responsive |
| Header checks, simple routing, small value processing | Usually directly on the EventLoop | Low thread-switching overhead; must measure under rising load |
| Blocking JDBC/JPA calls, blocking file access, slow legacy APIs | Bounded business executor or replace with non-blocking API | Avoids occupying the EventLoop and controls concurrency |
| Heavy encryption/CPU work on large payloads | Bounded CPU pool or separated worker design | Prevents one Channel from monopolizing the EventLoop |
| Writing to Channel after receiving results from an external pool | Asynchronous Channel API / bounce back to EventLoop when touching state | Preserves ownership boundaries and business ordering |
| Short timers, timeouts, lightweight heartbeats | `eventLoop.schedule(...)` or Netty timeout handlers | Timers need no dedicated waiting thread; callbacks must be fast |
| Heavy heartbeats/scans across all connections | Load-spread design and per-tick limits | Avoids heavy scans over all Channels on a single EventLoop |

No single fixed time threshold applies to all handlers. Latency budgets, request rates, payload sizes, and the number of Channels per EventLoop determine the appropriate processing budget.

## 8. Why Must Blocking the EventLoop Be Strictly Avoided?

Suppose EventLoop 1 manages 3,000 connections, and Channel A calls a blocking method that waits **500 ms** right inside `channelRead()`:

```mermaid
sequenceDiagram
    participant A as Channel A
    participant E as EventLoop 1
    participant B as Channel B
    participant T as Timer C
    A->>E: channelRead (starts blocking work)
    Note over E: Blocked for 500 ms
    B-->>E: Data ready to read (must wait)
    T-->>E: Timer due (must wait)
    E->>A: Blocking call returns
    E->>B: Processes read once served
    E->>T: Timer executes late
```

Symptoms can appear across multiple metrics simultaneously: rising p95/p99 latency, delayed heartbeat processing, inaccurate timeout firing, slow writes/flushes, long task queues, and unresponsiveness across many Channels on the same EventLoop. Channel B itself made no blocking call, yet still suffers from sharing the execution resource.

Examples to avoid **on the I/O EventLoop**:

```java
Thread.sleep(500);              // Blocks the thread.
someFuture.get();               // Waits synchronously for result.
legacyJdbcCall();               // May block waiting on database.
Files.readAllBytes(largePath);  // Synchronous file I/O.
heavyCompression(payload);      // Long CPU work occupying EventLoop.
ctx.writeAndFlush(data).sync(); // Waits on future on the EventLoop.
```

Here `someFuture`, `legacyJdbcCall`, `largePath`, `heavyCompression`, and `data` are illustrative placeholders, not a standalone program. Do not assume wrapping these calls in `execute(...)` on the **same** EventLoop solves the problem: they still execute on that exact same EventLoop.

### 8.1. Offloading While Still Controlling Load

If the system needs blocking operations, offload work to a separate executor with controlled concurrency and queue bounds. Example design:

```text
Netty EventLoop:
  decode/validate frame (fast)
       │
       ├─ check quota / inflight limit
       │
       └─ submit work to bounded business executor
                │
                └─ blocking call / expensive computation
                              │
                              ▼
                        completion
                              │
                 dispatch result back to EventLoop
                              │
                   check Channel active
                              │
                     writeAndFlush
```

Explicitly define **in-flight work limits**, **queued work limits**, **timeouts**, **cancellation when the Channel closes**, and **how to restore message ordering** (if needed). Offloading blocking tasks to a pool does not prevent resource exhaustion if the server continues accepting unbounded tasks.

If the application uses `DefaultEventExecutorGroup`, remember that executor still has a finite thread count; backpressure/quota design at the receiving layer remains indispensable. If using a separate executor with `CompletableFuture`, route all session state updates back to the executor owning that state, or apply explicit synchronization.

## 9. EventLoop, Channel State, and Thread Safety

### 9.1. Per-Channel State

A fresh handler created **per Channel** can hold decoding state or private counters:

```java
final class CounterHandler
        extends SimpleChannelInboundHandler<String> {
    private long messagesSeen;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String message) {
        messagesSeen++; // Safe when accessed sequentially on the same executor
                        // and each Channel has its own instance.
        ctx.writeAndFlush("count=" + messagesSeen + "\n");
    }
}
```

In `ChannelInitializer`, use `new CounterHandler()` for each pipeline. As long as all callbacks and reads/writes on `messagesSeen` happen on **one `EventExecutor`**, there is no concurrent access to that variable, so no lock is needed solely to protect increments on that handler.

However, a counter inside a handler shared server-wide can be accessed concurrently by multiple EventLoops. For instance, a handler annotated with `@ChannelHandler.Sharable` to be reused across Channels must be designed to be thread-safe if it maintains shared state. `@Sharable` declares shareability; **it does not automatically make state safe**.

Another option for storing per-connection data is `Channel.attr(AttributeKey<T>)`. Data attached to a Channel has connection scope, though that **does not automatically synchronize multi-step operations on mutable values** if accessed from multiple threads.

### 9.2. Do Not Use ThreadLocal Instead of Channel State

One EventLoop thread can serve many Channels; therefore a `ThreadLocal` storing "current client" data can leak across multiple Channels sharing that thread if not managed carefully. For session state, prefer per-Channel handler fields or `Channel.attr(...)` rather than assuming one thread equals one connection.

### 9.3. Be Careful with ByteBuf and Deferred Callbacks

Consider a `SimpleChannelInboundHandler<ByteBuf>` receiving an inbound `ByteBuf`. By default this handler auto-releases the reference when `channelRead0` finishes. Capturing the buffer and using it in `eventLoop.execute(...)` or another executor **after the callback returns** is a use-after-release bug unless ownership is properly handled.

Safe approaches to consider:

1. **Process the bytes immediately inside the callback** and pass only an independent data type (such as a `String` or properly copied new byte array) to later work.
2. If you must keep the buffer, **call `retain()` before the callback ends** and **call `release()` once for that retained reference** when the later task finishes, including on error/cancellation paths.
3. When sending a `ByteBuf` outbound, be clear on whether ownership transferred to the pipeline or the application still owns it; do not release it before Netty finishes using it.
4. Avoid exposing a mutable buffer to multiple threads. Reference counting manages memory lifetime; **it does not make concurrent access to buffer contents thread-safe**.

This is why EventLoop architecture is always paired with **ByteBuf ownership** and **reference counting** in Netty knowledge.

## 10. Backpressure and Fairness Across Channels

An EventLoop stays fast only when its assigned tasks are brief and workload volume is bounded. A single Channel sending too much data can monopolize CPU via decoding/handlers, generate excessive outbound messages, or bloat write buffers. Both inbound and outbound controls are needed:

- **Outbound:** use `Channel.isWritable()` and the `channelWritabilityChanged()` event to observe write-buffer pressure; configure an appropriate `WriteBufferWaterMark` and throttle the data producer. `isWritable()` reflects writability against Netty's buffer thresholds—it does not promise the socket has flushed everything or that the peer is keeping up.
- **Inbound:** `ChannelConfig.setAutoRead(false)` can pause automatic reads; call `channel.read()` or re-enable `autoRead` when ready. Pausing reads does not discard data already in transit from the peer; kernel/socket buffers and application limits still apply.
- **Task queues:** do not push millions of `Runnable` tasks into `eventLoop.execute(...)` expecting the EventLoop to throttle itself. Enforce in-flight limits, intake rates, queue capacities, and rejection policies.
- **Periodic tasks:** avoid heavy scans/reports inside a timer callback on the EventLoop; split them up or offload heavy work elsewhere.

```text
Unbounded:
Inbound messages → long handler → EventLoop queue grows → latency rises
                                      │
                                 timers delayed
                                      │
                             many Channels affected

Throttled:
Inbound / quota → short handler → bounded work → controlled results/writes
```

**Fairness** does not mean every Channel is promised an equal CPU slice. Applications must keep handlers short and prevent one Channel's data source from flooding tasks/flushes, while measuring and capping load—because the EventLoop cannot automatically fix blocking business logic.

## 11. Observability, Diagnostics, and Testing Execution Scope

When checking whether a system uses EventLoops as intended, separate symptoms from causes:

| Symptom | Possible Cause to Investigate | How to Verify |
| --- | --- | --- |
| Many connections lag together, one worker's CPU is high | Heavy handler / long processing loop | Thread dumps, per-EventLoop thread profiling, handler timing |
| Many requests waiting despite low CPU | Blocking call / JDBC / Future wait on EventLoop or pool exhaustion | Thread dumps, executor metrics, queue depth, in-flight count |
| Timers/heartbeats delayed | EventLoop occupied by callbacks or long task queue | Log timer execution timestamps, measure event loop lag |
| Memory grows when downstream is slow | Outbound buffer/queue or inbound aggregation buildup | ByteBuf leak detection, write buffer size, queues, connection count |
| Messages arrive out of order | Multiple threads writing, parallel offloading, or async processing | Log per-Channel sequence numbers, verify serialization points |
| Races despite "one EventLoop per Channel" | Shared handler/global state or off-EventLoop threads | Check `@Sharable`, `Channel.attr`, `ctx.executor()`, external callbacks |

### 11.1. Testing Handlers with EmbeddedChannel

`EmbeddedChannel` lets you test pipeline logic without opening real sockets:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

EmbeddedChannel channel = new EmbeddedChannel(
    new StringEncoder(StandardCharsets.UTF_8),
    new CounterHandler()
);

channel.writeInbound("first");
channel.runPendingTasks();

Object outbound = channel.readOutbound();
// Inspect outbound (here a ByteBuf produced by StringEncoder).
// When using ByteBuf, the test must release the reference after inspection.

channel.finishAndReleaseAll();
```

This snippet only illustrates the testing approach without specific assertions. `EmbeddedChannel` includes a simulated executor to drive pending and scheduled tasks; `runPendingTasks()` and `runScheduledPendingTasks()` help test scheduled callbacks. When testing code involving `DefaultEventExecutorGroup` or external threads, you must manage their lifecycles and coordinate executors accordingly; an `EmbeddedChannel` unit test alone does not replace race, load, TLS, or real-socket I/O testing.

From this example, you can build tests asserting the first message returns `count=1` and the second returns `count=2`, verifying the handler responds in order. Remember to release outbound `ByteBuf` objects in tests to avoid false leak findings.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Each Channel has its own dedicated thread" | Multiple Channels are typically registered on the same EventLoop thread |
| "An EventLoop only runs I/O" | An EventLoop also executes tasks, timers, and Channel-related work |
| "Adding `execute()` moves heavy work to another thread" | `channel.eventLoop().execute` still runs on the Channel's own EventLoop |
| "Every ChannelHandler always runs on the Channel EventLoop" | A handler assigned a separate `EventExecutorGroup` runs on that handler's executor |
| "EventLoop count scales with client count" | EventLoop count is fixed by group/transport configuration, not added per client |
| "A Channel always has an EventLoop from object creation" | Before registration, a Channel may not yet have a valid EventLoop |
| "Single-threaded EventLoop protects all state variables" | Safe only for state accessed sequentially from the same executor; shared/off-thread state needs separate handling |
| "Future completion means the peer processed the message" | I/O futures report Netty-layer operation results; business ACKs are separate |
| "A 200 ms timer is guaranteed to run at exactly 200 ms" | A busy EventLoop can delay timers |
| "Adding more workers always increases throughput" | Depends on CPU, I/O load, handlers, contention, connection count, and backlog; must be measured |

## 13. Practical Exercises

1. **Observe mapping:** Run `EventLoopScopeServer` with two worker EventLoops and open six TCP clients. Record `channelId` and thread name from each `ACTIVE`/`READ` event. How many Channels share one thread? Does the same Channel ever switch threads during normal operation?
2. **Demonstrate the harm of blocking:** In a test environment, add `Thread.sleep(500)` inside `channelRead0` for one Channel. Send messages from clients sharing the same worker; measure latency before and after. Restore non-blocking code once finished.
3. **Distinguish the two executors:** Register the business handler with `DefaultEventExecutorGroup`, and print `ctx.executor().inEventLoop()` and `ctx.channel().eventLoop().inEventLoop()` inside the handler. Explain why the two values can differ.
4. **Control timers:** Schedule two `schedule(...)` tasks on the same EventLoop, then introduce a handler with heavy CPU work. Observe when the timers actually fire. Derive guidelines for heartbeats/timeouts.
5. **Protect ByteBuf:** Replace `StringDecoder` with a handler receiving `ByteBuf`. Design a deferred task running after the callback and explicitly document who calls `retain()` and who calls `release()` across success, failure, and cancellation paths; test with `EmbeddedChannel`.
6. **Design backpressure:** Suppose a client sends very fast while processing requires a blocking API call. Draw the two queues: Channel inbound/throttling and bounded business executor; define rejection thresholds, measure event loop lag, and choose how to preserve response ordering.

Final self-check: **The Channel's EventLoop answers "who is responsible for serving I/O for this Channel?", while `ctx.executor()` answers "which executor runs this specific handler's callbacks?"**. In a default pipeline, the answer is usually the same EventLoop; when offloading, they can differ. Clearly distinguishing these two execution scopes is the foundation for preserving per-Channel serialization while avoiding blocking the EventLoop.

## References

- [Netty 4.x User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [EventLoop — Netty API](https://netty.io/4.1/api/io/netty/channel/EventLoop.html)
- [EventLoopGroup — Netty API](https://netty.io/4.1/api/io/netty/channel/EventLoopGroup.html)
- [ChannelHandlerContext — Netty API](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html)
- [ChannelPipeline — Netty API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html)
- [DefaultEventExecutorGroup — Netty API](https://netty.io/4.1/api/io/netty/util/concurrent/DefaultEventExecutorGroup.html)
- [Netty Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)

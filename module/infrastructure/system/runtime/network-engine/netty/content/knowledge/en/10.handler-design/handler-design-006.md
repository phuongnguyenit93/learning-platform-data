# Thread Safety When Handlers Are Invoked Across Multiple Executors

In module **`RUNTIME_NETWORK_ENGINE_NETTY`**, we build asynchronous network clients and servers with Netty, understand `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports, and practice managing `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding blocking the event loop. The **Handler Design** chapter raises a critical question: **when a handler executes on an EventLoop, a separate `EventExecutorGroup`, or offloads work to a thread pool, who is allowed to read/write state and how do we keep results in order?**

Many Netty applications use few locks inside handlers yet remain safe, because callbacks on a single EventLoop execute sequentially. However, this **does not mean every handler always runs on the same thread, every object in a pipeline is thread-safe, or offloading to another executor preserves completion order**. A handler can be shared across multiple Channels; a single Channel can have handlers running on an executor different from the EventLoop; async task callbacks can return after the Channel has closed. We must establish explicit state-ownership boundaries.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between `channel.eventLoop()`, `ctx.executor()`, `DefaultEventExecutorGroup`, and application-managed thread pools.
2. Identify when handler state can be accessed sequentially vs. when there is risk of data races, visibility bugs, or lost updates.
3. Choose appropriately between per-Channel handler instances, stateless `@Sharable` handlers, immutable objects, and synchronized shared state.
4. Dispatch results from external executors back to the state-owning executor via `execute(...)` without blocking the EventLoop.
5. Distinguish TCP byte order, callback order, task-enqueue order, and async completion order.
6. Manage `ByteBuf`/reference counting safely when passing data to worker pools, including on errors and connection closes.
7. Design queue/in-flight limits and backpressure so thread safety does not come at the cost of memory leaks.
8. Build a Netty TCP demo that processes work off the EventLoop yet writes responses in request order, and test it with `EmbeddedChannel`.

## 2. Why Are Handlers Prone to Concurrency Bugs?

A pipeline can contain decoders, auth handlers, business handlers, encoders, `SslHandler`, and loggers. If each handler mutates only its own private state in sequential callbacks, reasoning is straightforward. Problems appear when **the same object or state** is accessed from multiple execution contexts.

Typical scenarios:

- Sharing **one handler instance** containing an `int counter` field across connections on multiple EventLoops.
- Calling an async API in `channelRead(...)` whose callback runs on a thread pool and mutates Channel state directly.
- Placing a business handler on `DefaultEventExecutorGroup` while upstream/downstream handlers remain on the Channel EventLoop, and both mutate a shared `ConnectionContext`.
- Holding a `ByteBuf` from `SimpleChannelInboundHandler.channelRead0(...)` and using it after the callback returns and releases the buffer.
- Multiple producers from different threads calling `writeAndFlush(...)` while implicitly assuming call initiation order equals wire message order.
- During disconnect and reconnect, a late callback from the old Channel deletes state or writes responses to the new Channel.

Whenever you encounter a "happens only occasionally" bug, identify **which Channel**, **which handler instance**, **which executor**, and **which state** is being touched, rather than hastily wrapping everything in `synchronized`.

## 3. Netty's Default Execution Model

With the standard Java NIO transport, `NioEventLoopGroup` manages `NioEventLoop` instances. Each registered Channel is assigned to one EventLoop; one EventLoop can manage multiple Channels. Under default pipeline configuration, callbacks for handlers without custom executors run on the Channel's EventLoop.

```mermaid
flowchart TB
    Group["NioEventLoopGroup"]
    E1["EventLoop #1<br/>single thread processing sequentially"]
    E2["EventLoop #2<br/>single thread processing sequentially"]
    A["Channel A / pipeline A"]
    B["Channel B / pipeline B"]
    C["Channel C / pipeline C"]
    Group --> E1
    Group --> E2
    E1 --> A
    E1 --> B
    E2 --> C
```

**Helpful guarantee:** two callbacks running **on the same EventLoop** do not execute concurrently on two threads of that EventLoop. State mutated solely on that EventLoop can follow a *thread-confinement* model, typically needing no internal locks for simple updates.

**Limits of that guarantee:**

- One EventLoop serves multiple Channels; a slow handler delays all other Channels on the loop.
- Two Channels can sit on two different EventLoops, so their callbacks can run concurrently.
- Reusing the same handler object across Channels is not automatically safe: different Channels can invoke it in parallel.
- A handler assigned a separate executor may not run on the Channel EventLoop.
- Other threads can invoke Channel APIs; Netty serializes I/O, **not arbitrary business objects** stored in handlers or attributes.

### Checking the Active Execution Context

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object message) {
    System.out.println(
        "On channel EventLoop = " +
        ctx.channel().eventLoop().inEventLoop()
    );
    System.out.println(
        "On this handler executor = " +
        ctx.executor().inEventLoop()
    );

    ctx.fireChannelRead(message);
}
```

In a default NIO pipeline, both are typically `true`. If a handler is attached to a `DefaultEventExecutorGroup`, `ctx.executor().inEventLoop()` can be `true` while `channel.eventLoop().inEventLoop()` is `false`.

Inspect `Thread.currentThread().getName()` only for logging; **never use thread names as a mechanism to assert the right executor**, since thread names can vary.

## 4. EventLoop vs. a Handler's Executor

`ChannelHandlerContext` represents a handler's position in a pipeline and exposes `ctx.executor()`. With `pipeline.addLast(handler)`, the handler's executor is usually the Channel EventLoop. However, you can specify a separate executor group:

```java
EventExecutorGroup offloadGroup = new DefaultEventExecutorGroup(4);

// Inside ChannelInitializer:
ch.pipeline()
    .addLast("decoder", new LineBasedFrameDecoder(1024))
    .addLast("stringDecoder", new StringDecoder(StandardCharsets.UTF_8))
    .addLast(offloadGroup, "business", new BusinessHandler());
```

`BusinessHandler` here is an illustrative application class. `offloadGroup` should be created by the server-owning component, reused appropriately, and shut down on application exit. Never create a new thread group per message.

Pipeline diagram mixing executors:

```mermaid
flowchart LR
    IO["Channel EventLoop<br/>transport/read"]
    D["Decoder<br/>EventLoop"]
    Q["Event queue to separate executor"]
    H["BusinessHandler<br/>DefaultEventExecutorGroup"]
    R["Outbound/transport<br/>Channel EventLoop"]
    IO --> D --> Q --> H --> R
```

| Component | Typical executor | Responsibility |
|---|---|---|
| `channel.eventLoop()` | EventLoop bound to Channel | I/O, registration, Channel tasks |
| `ctx.executor()` | EventExecutor bound to **handler context** | Callbacks and tasks for that context |
| `DefaultEventExecutorGroup` | Dedicated EventExecutor group | Runs handlers explicitly bound to the group |
| Application `ExecutorService` | Application-managed thread pool | CPU/blocking work outside pipeline, when bounded |
| `CompletableFuture` callbacks | Depends on callback form and supplied executor | Not the Channel EventLoop by default |

**A Channel still has one transport EventLoop** even when some handlers run on other executors. Therefore never claim "every handler on a Channel always runs on the same thread."

### Do Handler Events in DefaultEventExecutorGroup Stay Ordered?

When using `DefaultEventExecutorGroup` in the usual configuration, Netty picks an executor for the handler context and serializes events dispatched to that context. This preserves the order of **events entering that specific handler context** as emitted by the pipeline.

However, it does **not guarantee** that:

- `CompletableFuture`/DB/HTTP results initiated by the handler will complete in request order.
- Two handlers on two different executors can safely mutate the same mutable object without coordination.
- Two Channels sharing a `@Sharable` handler are invoked sequentially across Channels.
- An `UnorderedThreadPoolEventExecutor` or any executor lacking `DefaultEventExecutorGroup`'s sequential contract will preserve protocol-required ordering.

Whenever choosing a custom executor, inspect **that executor's ordering contract** and enforce ordering at the application layer if required.

## 5. Thread Confinement: One Owner for State

The simplest way to prevent data races is agreeing that **every read/write of a mutable Channel-owned object runs on the same execution context**.

Example state inside a per-Channel handler:

```java
public final class PerChannelCounter
        extends SimpleChannelInboundHandler<String> {

    private long messages; // This instance belongs to only one Channel.

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String value) {
        messages++;
        System.out.printf("channel=%s count=%d value=%s%n",
            ctx.channel().id().asShortText(), messages, value);
    }
}
```

When `new PerChannelCounter()` is created in `ChannelInitializer.initChannel(...)` for **each child Channel**, and state is mutated only by callbacks on that same context, `messages++` experiences no contention across callbacks of that instance.

Conversely:

```java
// WRONG: one mutable handler instance reused for every Channel.
PerChannelCounter oneHandler = new PerChannelCounter();

serverBootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(oneHandler);
    }
});
```

Beyond data races, Netty forbids adding a handler to multiple pipelines unless properly designed as `@Sharable`. So the fix is not simply "slap `@Sharable` on it", but **creating a new handler per Channel** or redesigning it to be truly stateless/thread-safe.

### State in Channel Attributes

`channel.attr(AttributeKey<T>)` stores per-Channel metadata:

```java
static final AttributeKey<ConnectionState> STATE_KEY =
    AttributeKey.valueOf("lesson.netty.handler.connection-state");

// In channelActive of a handler:
ctx.channel().attr(STATE_KEY).set(new ConnectionState());

// In another callback on the same Channel:
ConnectionState state = ctx.channel().attr(STATE_KEY).get();
```

The same key works across many Channels, while **the value slot belongs to each Channel**. However, storing **the same `ConnectionState` object** into multiple Channels' attributes still shares mutable state.

Operations like `Attribute.compareAndSet` and `getAndSet` are atomic only on **the slot's reference value**; they do not make fields inside `ConnectionState` safe for concurrent multi-threaded mutation.

## 6. Data Races, Visibility, and Lost Updates

A simple example:

```java
private int counter;

// Thread A:
counter++;

// Thread B:
counter++;
```

`counter++` consists of read, increment, and write. Two threads can read the same initial value and both write back, causing a **lost update**.

Furthermore, if one thread writes a field while another reads it without an appropriate *happens-before* relationship, the Java Memory Model does not guarantee the reader sees the updated value as intended.

Synchronization techniques are not arbitrarily interchangeable:

| Technique | When to use | Limitations |
|---|---|---|
| **Thread confinement** | Per-Channel state touched only on one EventLoop/executor | Must route any off-thread mutations back as commands to the owner |
| **Immutable messages/DTOs** | Passing data across executors without further mutation | Objects holding references to mutable collections may still not be truly immutable |
| `volatile` | Simple flags/states needing cross-thread visibility | Does not make `counter++` atomic |
| `AtomicInteger` / `AtomicLong` | Shared counters or simple atomic updates | Does not preserve compound invariants across multiple fields |
| `synchronized` / `Lock` | Genuinely shared state requiring multi-step atomicity | Never hold locks long or block on I/O inside an EventLoop |
| **Actor/queue/owner executor** | Many sources sending commands to one serializer | Must bound queues and handle errors and shutdown |
| DB transactions / distributed coordination | Invariants spanning multiple processes/nodes | Cannot be solved with JVM locks or EventLoops |

Example server-wide metric:

```java
private static final AtomicLong TOTAL_MESSAGES = new AtomicLong();

// Can be called concurrently by multiple Channels.
TOTAL_MESSAGES.incrementAndGet();
```

Atomic counters fit simple metrics. If you need invariants like "non-negative balance and consistent sum across two accounts", separate `AtomicLong` fields are insufficient; you need proper transactional/coordinated updates.

**Rule of thumb:** before adding locks, ask "can we redesign so only one executor owns this state?" When feasible, that approach is usually easier to review and far less likely to block an EventLoop.

## 7. `@Sharable` Is the Author's Contract, Not an Automatic Lock

Netty lets you mark a handler as reusable across multiple pipelines via `@ChannelHandler.Sharable` (often imported as `@Sharable`).

A typical stateless handler:

```java
import io.netty.channel.ChannelHandler.Sharable;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

@Sharable
public final class StatelessLoggingHandler
        extends ChannelInboundHandlerAdapter {

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        System.out.println("Connected: " +
            ctx.channel().id().asShortText());
        ctx.fireChannelActive();
    }
}
```

This handler has no mutable instance fields; it only reads information from the current Channel. It is a genuinely sharable design.

Conversely, this is unsafe:

```java
@Sharable
public final class UnsafeSharedCounter
        extends ChannelInboundHandlerAdapter {

    private long count;

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        count++; // Two Channels on different EventLoops may call concurrently!
        ctx.fireChannelRead(msg);
    }
}
```

Adding `@Sharable` **does not make `count++` thread-safe**. If you truly want a global message count, use `AtomicLong` or an independent aggregator; if you want **per-client** counts, keep the counter in a dedicated handler or per-Channel attribute.

### Decision Checklist for `@Sharable`

1. Does the handler hold zero mutable instance state, or is all shared mutable state properly synchronized?
2. Could the handler store `ByteBuf`/`ChannelHandlerContext`/`Channel` of one client in a field and have another client overwrite it?
3. Can callbacks execute concurrently from multiple Channels on different EventLoops?
4. If the handler holds a shared cache, is it bounded, thread-safe by contract, and properly cleaned up?
5. Are any per-connection resources held inside a singleton?

Whenever uncertain, **creating a fresh handler instance per Channel** is the safer choice.

## 8. Offloading from EventLoop to a Worker Pool and Returning

A common pattern:

```mermaid
sequenceDiagram
    participant C as TCP Channel
    participant E as EventLoop
    participant P as Bounded worker pool
    C->>E: channelRead(request)
    E->>E: validate, assign requestId, check quota
    E->>P: submit immutable snapshot
    E-->>C: continue serving I/O
    P->>P: compute / blocking API
    P-->>E: execute(result command)
    E->>E: check active/generation, update state
    E->>C: writeAndFlush(response)
```

Key points:

- **Before offloading**, extract all needed data; if inbound is a reference-counted `ByteBuf`, copy or `retain` properly.
- **Worker threads** work on an independent snapshot and never mutate handler state, mutable `Channel.attr(...)` objects, or codec state directly.
- **Upon completion**, post a command/immutable result back to the **state-owning executor**, e.g., `ctx.executor().execute(...)` if that handler context owns the state, or `channel.eventLoop().execute(...)` if state belongs to the Channel EventLoop.
- **Check lifecycle**: the Channel may have closed, the request timed out, or the user logged out/reconnected while the worker was running.
- **Never use unbounded executors**: queues and active tasks must have quotas, rejection policies, deadlines, and cancellation.
- **Never wait on futures with `sync()`/`await()` on the EventLoop**. Worker pools may block when genuinely necessary, yet must still avoid unbounded locks or waits.

Pseudocode illustrating state ownership:

```java
// Inside handler running on Channel EventLoop:
long requestId = nextRequestId++;
byte[] inputCopy = copyInputSafely(message);

try {
    boundedPool.execute(() -> {
        Result result = computeWithoutTouchingChannelState(inputCopy);

        // Completion returns to one consistent owning executor.
        ctx.channel().eventLoop().execute(() -> {
            if (!ctx.channel().isActive()) {
                return;
            }
            if (!requestIsStillCurrent(requestId)) {
                return;
            }

            applyResultAndWrite(ctx, requestId, result);
        });
    });
} catch (RejectedExecutionException overloaded) {
    rejectOrCloseConnection(ctx, overloaded);
}
```

`copyInputSafely`, `computeWithoutTouchingChannelState`, `requestIsStillCurrent`, `applyResultAndWrite`, and `rejectOrCloseConnection` are **illustrative application APIs**. Do not treat this snippet as a standalone Java class. Real code must also handle computation exceptions, executor shutdown, task cancellation, and cleanup.

### Should You Use ctx.executor() or channel.eventLoop()?

**There is no one-size-fits-all answer.** Choose **the owner of the state**.

- If the handler is not offloaded and state is mutated only within it, both executors are typically identical.
- If the handler was added with `pipeline.addLast(offloadGroup, handler)`, `ctx.executor()` is the handler's dedicated executor while `channel.eventLoop()` drives I/O. If state belongs to the handler executor, dispatch completions to **`ctx.executor()`**.
- If multiple handlers share state on a Channel by convention under the EventLoop, **never** mutate that state directly from an offloaded handler; dispatch via `channel.eventLoop().execute(...)` or consistent message/callback interfaces.

What matters is that **each mutable state object has a single allowed mutation point** (or a complete synchronization strategy), not habit-driven method selection.

## 9. Callback Order Differs from Task Completion Order

Suppose a client sends request A then B on the same TCP connection:

```text
TCP stream:               A then B
Decoder emits frames:     A then B (with proper framing)
Business handler:         starts A, starts B
Thread pool:              B may finish before A
Completion callbacks:     B then A
Immediate writes:         B then A
```

TCP **preserves byte order per connection**, not application response order. The EventLoop serializes callbacks, yet **does not reorder** tasks that finish out of order.

Some protocols permit out-of-order responses using **correlation IDs**; others strictly require responses in request order. If ordering is required, implement a sequencer/bounded reorder buffer or serialize execution.

| Business requirement | Approach | Trade-offs |
|---|---|---|
| Out-of-order responses allowed | Attach request IDs; client correlates replies by ID | More complex protocol; needs timeout/duplicate handling |
| Must reply in request order | Assign sequence on arrival; buffer results until prior sequences complete | Prone to head-of-line blocking |
| Strict sequential processing required | Limit each Channel to one in-flight request | Lower concurrency |
| Ordering across **multiple Channels** | Partition owner, business-layer sequencer/transaction | Added complexity; never provided by EventLoop alone |

**Reorder buffers must be bounded:** if request #1 stalls, results 2…N cannot sit in RAM forever. Enforce in-flight/byte caps and deadlines.

## 10. ByteBuf Across Threads: Ownership and Reference Counting

Netty `ByteBuf` instances can use direct/pooled memory and reference counting. Thread safety and memory lifetime are **two separate requirements**: even on a single thread you can read after release; conversely, maintaining valid reference counts does not make concurrent reader/writer index edits from two threads safe.

### Wrong: Retaining Auto-Released Messages Past channelRead0

```java
// Inside SimpleChannelInboundHandler<ByteBuf>.
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    workerPool.execute(() -> {
        // WRONG: msg may already be released right after this callback returns.
        process(msg);
    });
}
```

`SimpleChannelInboundHandler<ByteBuf>` defaults to `autoRelease=true`; once `channelRead0` returns, the handler automatically releases the accepted inbound message. The worker can hit `IllegalReferenceCountException` or read freed memory.

### Approach 1 — Copy to an Application-Owned Object

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    byte[] snapshot = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), snapshot);

    try {
        workerPool.execute(() -> {
            Result result = process(snapshot);

            ctx.executor().execute(() -> {
                if (ctx.channel().isActive()) {
                    handleResult(ctx, result);
                }
            });
        });
    } catch (RejectedExecutionException overloaded) {
        ctx.close();
    }
}
```

`Result`, `process`, and `handleResult` are illustrative application components. `byte[]` is an independent snapshot decoupled from Netty's reference count, making cross-executor handoff simple. **However, copying consumes RAM:** enforce message size caps and limit the number of active tasks holding snapshots.

### Approach 2 — Explicit Retain and Release

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf held = msg.retainedDuplicate(); // Acquire an extra reference.

    try {
        workerPool.execute(() -> {
            try {
                // Read-only access while the worker owns this reference.
                processWithoutMutatingSharedIndexes(held);
            } finally {
                held.release(); // Balance retain on both success and failure.
            }
        });
    } catch (RejectedExecutionException overloaded) {
        held.release(); // Task never took ownership.
        ctx.close();
    }
}
```

`processWithoutMutatingSharedIndexes` is an illustrative application function. `retainedDuplicate()` provides independent indices while **potentially sharing underlying memory** with the original buffer. If another party can mutate those bytes, it is not an immutable snapshot; either copy or enforce non-mutating ownership rules.

For `write/flush`, once ownership is handed over to the outbound pipeline, **never unconditionally release the same reference again**. On Channel close, buffers **still queued in application structures** must be freed by your cleanup policy—do not expect Netty to free queues it does not own.

## 11. Complete Example: TCP Handler Offloading Work While Replying in Order

This example demonstrates a **dedicated worker pool** instead of putting the entire handler on `DefaultEventExecutorGroup`: all per-connection state stays on the Channel EventLoop, simulated slow work runs on a bounded pool, and completions return to the EventLoop to flush sequentially by sequence number.

**Demo protocol:** each request is a UTF-8 line (`slow`, `fast`, `medium`). The server may finish tasks in **fast → medium → slow** order, yet replies on a connection are emitted in **seq=1 → seq=2 → seq=3** order.

The code uses the **Netty 4.1.x** API and runs in any project with Netty dependencies. Create `HandlerThreadSafetyDemo.java`:

```java
import io.netty.bootstrap.Bootstrap;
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
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.CharsetUtil;

import java.net.InetSocketAddress;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class HandlerThreadSafetyDemo {
    private HandlerThreadSafetyDemo() {}

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup ioWorkers = new NioEventLoopGroup(2);
        EventLoopGroup clients = new NioEventLoopGroup(1);

        // Bounded: 2 worker threads and at most 16 queued tasks.
        ThreadPoolExecutor blockingPool = new ThreadPoolExecutor(
            2, 2, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(16),
            new ThreadPoolExecutor.AbortPolicy()
        );

        CountDownLatch replies = new CountDownLatch(3);
        Channel listener = null;
        Channel client = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, ioWorkers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(128))
                            .addLast(new StringDecoder(CharsetUtil.UTF_8))
                            .addLast(new StringEncoder(CharsetUtil.UTF_8))
                            // Each child Channel gets its own handler/state.
                            .addLast(new OrderedReplyHandler(blockingPool));
                    }
                });

            listener = server.bind("127.0.0.1", 0).sync().channel();
            int port = ((InetSocketAddress)
                listener.localAddress()).getPort();

            Bootstrap clientBootstrap = new Bootstrap()
                .group(clients)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(128))
                            .addLast(new StringDecoder(CharsetUtil.UTF_8))
                            .addLast(new StringEncoder(CharsetUtil.UTF_8))
                            .addLast(new PrintReplyHandler(replies));
                    }
                });

            client = clientBootstrap.connect("127.0.0.1", port)
                .sync()
                .channel();

            // TCP byte stream; decoder emits three frames in order.
            client.writeAndFlush("slow\nfast\nmedium\n").sync();

            // Wait only on main, NEVER inside an EventLoop.
            if (!replies.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Did not receive all three responses"
                );
            }
        } finally {
            if (client != null) {
                client.close().syncUninterruptibly();
            }
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }

            blockingPool.shutdownNow();
            blockingPool.awaitTermination(5, TimeUnit.SECONDS);

            clients.shutdownGracefully().syncUninterruptibly();
            ioWorkers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class OrderedReplyHandler
            extends SimpleChannelInboundHandler<String> {
        private static final int MAX_IN_FLIGHT = 8;
        private final ThreadPoolExecutor pool;

        // ONLY mutated from the Channel EventLoop.
        private final Map<Long, String> completed = new HashMap<>();
        private long nextAssigned = 1;
        private long nextToWrite = 1;
        private int inFlight;

        OrderedReplyHandler(ThreadPoolExecutor pool) {
            this.pool = pool;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String request) {
            // Runs on the Channel EventLoop in this configuration.
            if (!ctx.channel().isActive()) {
                return;
            }

            if (inFlight >= MAX_IN_FLIGHT ||
                    !ctx.channel().isWritable()) {
                System.err.println("Overloaded channel " +
                    ctx.channel().id().asShortText());
                ctx.close(); // Demo policy: close on overload.
                return;
            }

            final long sequence = nextAssigned++;
            inFlight++;

            try {
                // request is an immutable String; no inbound ByteBuf held.
                pool.execute(() -> {
                    String result;
                    try {
                        long delay = "slow".equals(request) ? 200 :
                            "medium".equals(request) ? 80 : 20;
                        // Sleep ONLY on WORKER POOL to simulate latency.
                        TimeUnit.MILLISECONDS.sleep(delay);
                        result = request.toUpperCase(java.util.Locale.ROOT);
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        result = "INTERRUPTED";
                    } catch (RuntimeException error) {
                        result = "ERROR";
                    }

                    final String response = result;
                    try {
                        // Return to owner EventLoop before mutating state.
                        ctx.channel().eventLoop().execute(() ->
                            onCompleted(ctx, sequence, response)
                        );
                    } catch (RejectedExecutionException stopping) {
                        // EventLoop shutting down; no ByteBuf retained.
                    }
                });
            } catch (RejectedExecutionException overloaded) {
                // Shared pool full: never block the EventLoop.
                ctx.close();
            }
        }

        private void onCompleted(ChannelHandlerContext ctx,
                                 long sequence,
                                 String response) {
            // Runs solely on owner EventLoop.
            if (!ctx.channel().isActive()) {
                return;
            }

            completed.put(sequence, response);

            boolean wrote = false;
            while (completed.containsKey(nextToWrite)) {
                String ready = completed.remove(nextToWrite);
                ctx.write("seq=" + nextToWrite + " " + ready + "\n")
                    .addListener(
                        ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE
                    );
                nextToWrite++;
                inFlight--;
                wrote = true;
            }
            if (wrote) {
                ctx.flush(); // Coalesce flush across consecutive ready results.
            }
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            // Unfinished workers may return after Channel closes;
            // onCompleted checks isActive() before touching state.
            completed.clear();
            inFlight = 0;
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Server child failed: " + cause);
            ctx.close();
        }
    }

    private static final class PrintReplyHandler
            extends SimpleChannelInboundHandler<String> {
        private final CountDownLatch received;

        PrintReplyHandler(CountDownLatch received) {
            this.received = received;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String response) {
            System.out.println("Client got: " + response);
            received.countDown();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Client failed: " + cause);
            ctx.close();
        }
    }
}
```

Illustrative output:

```text
Client got: seq=1 SLOW
Client got: seq=2 FAST
Client got: seq=3 MEDIUM
```

**Why is this demo safer than mutating state directly on worker threads?**

1. `nextAssigned`, `nextToWrite`, `inFlight`, and `completed` are mutable state **belonging to one per-Channel handler instance**. Only callbacks on the EventLoop touch them.
2. The worker pool receives an immutable `String request`; it never holds an auto-released `ByteBuf`.
3. The worker **never mutates** maps or counters; it posts a command carrying `sequence` and `response` back to `channel.eventLoop()`.
4. `onCompleted` proceeds only if the Channel is active. If a job returns late after close, state is already cleared and no response is emitted.
5. `MAX_IN_FLIGHT` limits working/reordering requests per **Channel**; `ArrayBlockingQueue` bounds the shared worker pool backlog. On overload, the demo **closes the connection** instead of queuing unboundedly.
6. Responses enter outbound strictly by sequence even though workers finish out of order. TCP preserves **ordered byte streaming**, and the client's `LineBasedFrameDecoder` restores line boundaries.
7. `TimeUnit.MILLISECONDS.sleep(...)` runs only in the simulated worker pool, **never inside an EventLoop callback**.

**Important limitations:** This demo teaches **ownership/ordering**, not a complete overload/retry implementation. Production systems also need **byte** limits beyond in-flight counts, per-request timeouts, task cancellation handling, write failure handling, compute error policies, proper logging/metrics, and pausing producers/`AUTO_READ` rather than closing immediately. Decrementing `inFlight` upon enqueueing an outbound response does **not** mean the peer processed it; also monitor `isWritable()` and downstream buffers.

## 12. Directly Offloading a Handler with DefaultEventExecutorGroup

Another design option is placing **all callbacks of a business handler** on an ordered executor group:

```java
EventExecutorGroup businessExecutors =
    new DefaultEventExecutorGroup(4);

// Inside ServerBootstrap.childHandler -> ChannelInitializer:
ch.pipeline()
    .addLast("frameDecoder", new LineBasedFrameDecoder(1024))
    .addLast("stringDecoder", new StringDecoder(CharsetUtil.UTF_8))
    .addLast(businessExecutors, "businessHandler",
             new BusinessHandler());
```

Advantages:

- The business handler gets its own execution context instead of running its processing directly on the Channel EventLoop.
- Callbacks routed into the handler context are dispatched by Netty on its assigned executor; with standard `DefaultEventExecutorGroup`, events on **the same context** execute sequentially.
- Works for certain existing blocking APIs when thread counts and queues are properly sized.

However, avoid common misconceptions:

- **It is not one worker thread per Channel**; executor groups serve multiple handlers/Channels, so long callbacks slow down other contexts sharing that executor.
- `ctx.executor()` in the offloaded handler **is not necessarily** `ctx.channel().eventLoop()`.
- Upstream/downstream handlers in the pipeline may execute on a different executor. Do not share mutable state directly across them.
- If the handler calls `CompletableFuture.supplyAsync(...)`, results can still complete out of order; `DefaultEventExecutorGroup` does not preserve ordering of child async work.
- Executor task queues and memory must be bounded. Never simply raise thread counts to mask overload.
- Shut down `businessExecutors` properly **after Channels no longer need it**, without blocking an EventLoop waiting on shutdown futures.

### Do Not Accidentally Mix Offloaded Handler State with EventLoop State

Broken pattern:

```text
Decoder (Channel EventLoop) -> BusinessHandler (DefaultEventExecutorGroup)
                                  |
                                  +-- mutates ConnectionContext.sharedCounter
EventLoop timer callback ---------+-- also mutates sharedCounter
```

Without serialization or synchronization, this is a data race. Two fixes:

1. **State owned by business executor:** both timer callbacks and other tasks dispatch commands to `ctx.executor()`.
2. **State owned by Channel EventLoop:** the business handler produces immutable results/commands and posts them to `channel.eventLoop().execute(...)` to mutate state.

Pick one model, document it in the handler design, and follow it consistently. On shutdown/cancel, prevent late tasks from mutating invalidated state objects.

## 13. Backpressure Across Multiple Executors

Adding a thread pool does not slow down producers. If data arrives faster than workers process it, you merely move the bottleneck from the EventLoop to the **worker queue**.

```mermaid
flowchart LR
    A["TCP client sending continuously"] --> B["Netty EventLoop"]
    B --> C["Worker queue<br/>must be bounded"]
    C --> D["Blocking/CPU workers"]
    D --> E["Completion queue back to EventLoop"]
    E --> F["Netty outbound buffer<br/>isWritable()"]
    F --> G["TCP client reading"]
```

Every handoff between stages can buffer data. A practical design requires:

- **Per-Channel in-flight caps:** stop one connection from monopolizing the worker pool.
- **Bounded worker queues:** when `execute(...)` rejects, react deliberately (return error, pause source, close connection, or shed load).
- **Pending response byte limits:** large responses must not exhaust direct memory or heap.
- **Outbound signals:** inspect `channel.isWritable()`, and use `channelWritabilityChanged` to wake producers.
- **Inbound throttling:** if requests come from the socket, toggle `AUTO_READ`/`read()` by policy; re-enable reliably and remember the kernel still buffers bytes.
- **Deadlines and cancellation:** work finishing too late may no longer be sendable; clean up snapshots/`ByteBuf`s.
- **System-wide quotas:** Channel counts, total tasks, connection rates, and memory budgets.

**`isWritable() == false` does not block `write` automatically.** `WRITE_BUFFER_WATER_MARK` is an advisory signal on Netty's pending outbound bytes, not a hard ceiling across all queues/TLS/kernel buffers. A producer that keeps writing grows memory even though writes are asynchronous.

### A Subtle Design Flaw: Blocking the EventLoop to Feed the Pool

```java
// Do not use an unbounded queue while staring only at worker thread count.
// Also do not block the EventLoop waiting for space in the worker queue.
workerPool.execute(blockingTask);
```

With a bounded queue and `AbortPolicy`, `execute` fails fast with `RejectedExecutionException`. That is the trigger to enforce overload policy. Never "fix" it by calling blocking `queue.put(...)` on the EventLoop: the EventLoop itself must stay free to drain old data, flush replies, and recover from load.

## 14. Callbacks, ChannelFuture, and Connection Lifecycles

Even with sequential state processing, a Channel can close while work is in flight:

```text
t0: Channel A receives request 17
t1: EventLoop submits task 17 to worker pool
t2: Client disconnects; channelInactive cleans up A's state
t3: Client reconnects -> Channel B, new session/new generation
t4: Task 17 finishes late
```

If the callback at t4 writes to "the user's current Channel" without checking session/generation, the old request's reply goes to the wrong connection. You must:

- Capture the **Channel or generation** associated with the original request and verify validity.
- Never redirect stale responses to a new Channel solely by user ID. If replay is desired, build proper request IDs, timeouts, idempotency, and authentication.
- Clean up state, timers, subscriptions, and queues on `channelInactive`, `closeFuture()`, or request deadlines in an **idempotent** workflow.
- Never treat `writeFuture.isSuccess()` as proof the peer read, processed, or committed a request; use application-level ACKs if needed.

### Which Executor Runs ChannelFuture Listeners?

Netty futures/promises bind to their associated executor; callbacks do not run on an arbitrary thread of your choice. `CompletableFuture.whenComplete(...)` follows different rules and may run on the completing thread or caller thread; `whenCompleteAsync(...)` uses the configured executor.

**Do not infer from "future" in an API name that callbacks automatically run on your state's owning EventLoop.** If a callback touches mutable state, dispatch it to the designed owner executor. If Netty already invokes the callback on that exact executor, avoid redundant re-enqueueing while maintaining consistent state/ordering rules.

Pattern example:

```java
writeFuture.addListener((ChannelFutureListener) result -> {
    if (!result.isSuccess()) {
        Channel channel = result.channel();
        channel.eventLoop().execute(() -> {
            // Owns connection state by design.
            markWriteFailedAndClose(channel, result.cause());
        });
    }
});
```

`markWriteFailedAndClose` is an illustrative application function. Rely on `eventLoop()` only after the Channel is registered and while the executor is active; during shutdown, `execute` can reject tasks and must be handled.

## 15. How TLS, Codecs, TCP, and UDP Impact Thread Safety

### Codecs

`ByteToMessageDecoder` typically holds **cumulative state** per byte stream and must never be arbitrarily shared across Channels. Over TCP, `channelRead` calls can deliver partial frames or multiple frames; the decoder reassembles bytes per protocol. Sharing a stateful decoder across Channels corrupts protocol data across connections.

In `ChannelInitializer`, instantiate stateful decoders/encoders/handlers **separately per Channel** unless a class explicitly documents and upholds safe sharing:

```java
@Override
protected void initChannel(SocketChannel ch) {
    ch.pipeline()
        .addLast(new LengthFieldBasedFrameDecoder(
            1024 * 1024, 0, 4, 0, 4
        ))
        .addLast(new BusinessHandler()); // Separate instance per Channel.
}
```

`LengthFieldBasedFrameDecoder` takes `maxFrameLength, lengthFieldOffset, lengthFieldLength, lengthAdjustment, initialBytesToStrip`; the snippet assumes a matching 4-byte length header. Framing correctness always depends on the protocol specification.

### TLS

`SslHandler` keeps per-connection TLS/handshake state and buffers; install a **fresh `SslHandler` per Channel** from the appropriate `SslContext`. `SslContext` may be reused per its API contract; never share **one `SslHandler` instance** across connections.

TCP `channelActive` does not mean the TLS handshake has finished. When off-loop tasks depend on TLS authentication status, observe handshake futures/events properly and deliver results back to the owning context.

### TCP and UDP

- **TCP server:** each accepted child normally has its own pipeline, handler state, and EventLoop. Multiple children can share **the same EventLoop**, yet remain distinct Channels.
- **UDP:** a single `NioDatagramChannel` typically receives datagrams from many peers. Keeping a `lastUser` or `currentSession` field and overwriting it from `packet.sender()` mixes peer state even though callbacks on one EventLoop execute sequentially.
- For UDP, design per-peer/per-token application sessions with bounded entry counts, TTLs, and authentication; source IP:port alone does not prove identity.

**Logic bugs can exist even with zero data races.** For example, a UDP handler updating `currentPeer` sequentially yet using it when replying to a late async task can still send the response to the wrong peer.

## 16. Testing with EmbeddedChannel

`EmbeddedChannel` executes a pipeline without opening TCP sockets, making it suited for checking per-Channel state, framing, event handling, and message ownership.

### Self-Contained Example: Dedicated Handler Instances Isolate Counters

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;

public final class PerChannelStateCheck {
    private static final class CountHandler
            extends SimpleChannelInboundHandler<String> {

        private int count; // Each EmbeddedChannel gets its own instance.

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String value) {
            count++;
            ctx.writeAndFlush("count=" + count);
        }
    }

    public static void main(String[] args) {
        EmbeddedChannel a = new EmbeddedChannel(new CountHandler());
        EmbeddedChannel b = new EmbeddedChannel(new CountHandler());

        try {
            a.writeInbound("A1", "A2");
            b.writeInbound("B1");

            String a1 = a.readOutbound();
            String a2 = a.readOutbound();
            String b1 = b.readOutbound();

            if (!"count=1".equals(a1)
                    || !"count=2".equals(a2)
                    || !"count=1".equals(b1)) {
                throw new AssertionError(
                    "Per-channel counter was not isolated"
                );
            }
        } finally {
            a.finishAndReleaseAll();
            b.finishAndReleaseAll();
        }
    }
}
```

Here `EmbeddedChannel` keeps outbound `String`s directly for inspection; over real TCP sockets, an encoder must convert `String` to `ByteBuf`. `EmbeddedChannel` does not simulate Java NIO Selectors, OS buffers, network latency, or real thread contention.

### How Do We Test Races and Ordering?

| Test type | What it verifies | Limitations |
|---|---|---|
| Single `EmbeddedChannel` | Message processing logic, state, pipeline, releases | Runs deterministically; does not prove thread safety under concurrent access |
| Multiple `EmbeddedChannel`s | Per-channel state does not mix | Does not create real multi-threading or real networking |
| Unit tests with fake/manual executors | Out-of-order A/B completions, timeouts/closes | Requires explicit task ordering control |
| Multi-client Netty TCP integration test | Real multiple EventLoops, real pipelines and callbacks | Timing depends on OS/JDK/CI |
| Stress test with worker pool | Queue limits, shutdown races, shared-handler concurrency | Passing one run does not mathematically prove "zero races" |
| Leak detection/tooling | `ByteBuf` management and direct memory leaks | Requires proper setup/interpretation; never replaces ownership code review |

To genuinely uncover races, **force interleaved schedules**: two clients, two EventLoops, workers returning completions in reverse order, mid-flight Channel closes, pool rejections when full, future cancellations, and reconnects. Never rely on `Thread.sleep` as a synchronization proof or assume logs always print in one fixed order.

## 17. Production Diagnostics

When state is corrupted or responses go to the "wrong client", log enough context to answer:

- `Channel.id()` and Channel type; `localAddress()`/`remoteAddress()` where permitted.
- Handler name/context, `ctx.executor()`, `channel.eventLoop()`, and thread name when needed.
- Request ID, sequence number, session generation/connection attempt.
- State transitions: accepted, authenticated, work started, work completed, timeout, inactive, close.
- Queue depth, in-flight count, rejection counts, worker processing time, pending outbound bytes/writability state.
- `ByteBuf` counts still owned by the application and release timing.
- `RejectedExecutionException` counts, write failures, canceled tasks, and late completions.

Never use `ChannelId` as a user identifier or authentication key. Never use `ChannelId` as a **per-connection metric label** in high-connection systems because label cardinality will explode; keep it in logs/traces instead. Never log raw tokens, passwords, or sensitive payloads.

A quick diagnostic flowchart:

```mermaid
flowchart TD
    A["Corrupted state / out-of-order response"] --> B{"State touched by multiple contexts?"}
    B -- "Yes" --> C["Assign owner executor or explicit synchronization"]
    B -- "No" --> D{"Async results completing out of order?"}
    D -- "Yes" --> E["Correlation ID or sequence-based reordering"]
    D -- "No" --> F{"Released ByteBuf / stale callback?"}
    F -- "Yes" --> G["Proper copy/retain, check active/generation"]
    F -- "No" --> H["Check protocol framing, TLS, and write failures"]
```

## 18. Anti-Patterns and Fixes

| Anti-pattern | Risk | Better approach |
|---|---|---|
| `@Sharable` on handler with unsynchronized mutable fields | Races and cross-Channel state mixing | Per-Channel handler or genuinely synchronized state |
| Assuming all handlers on a Channel share one EventLoop | Fails when `DefaultEventExecutorGroup` is used | Check `ctx.executor()`, identify state owner |
| Worker thread mutates `ConnectionState` alongside EventLoop | Data races, visibility bugs, lost updates | Post immutable result back to owner executor |
| `volatile int count` with `count++` across threads | Lost updates despite improved visibility | `AtomicInteger` or proper confinement/locking |
| Calling `future.sync()` or blocking DB inside EventLoop | Stalls I/O for many Channels | Listeners or bounded offloading |
| Async offload while assuming in-order replies | Response B can finish before A | Correlation IDs or bounded reordering |
| Passing `ByteBuf` to worker without retain/copy | Use-after-release | Copy or retain/release with explicit ownership |
| Sharing a `ByteBuf` while mutating `readerIndex` concurrently | Buffer state data race | Separate views/indices or copy, avoid concurrent writes |
| Unbounded `ExecutorService` queue | OOM under load spikes | Bounded queue, rejection, and backpressure |
| `queue.put` blocking EventLoop waiting for capacity | Stalls EventLoop | Non-blocking rejection/source pausing |
| Raising worker thread count without load measurements | Scheduler/CPU contention and latency spikes | Benchmark realistic workloads and resource budgets |
| Reconnect where stale callback writes to new Channel | Cross-session response leak | Channel generation/epoch and request IDs |
| Never shutting down custom `EventExecutorGroup` | Thread/resource leaks | Owner manages lifecycle and shutdown |
| Unbounded shared cache inside a handler | Memory growth affecting all connections | Bounded cache with clear concurrent contract |
| Treating `writeFuture` success as peer ACK | Wrong delivery semantics | Application-level ACKs where needed |

## 19. Reinforcement Exercises

### Exercise A — Make a Handler Stateless or Per-Channel

Given a handler with `long count` added to every child Channel, implement two versions: create a fresh instance in `ChannelInitializer`; or use a `@Sharable` handler with a server-wide `AtomicLong` total while keeping per-Channel counts in attributes. Explain why the two counters mean different things.

### Exercise B — Changing Executors

Bind a `DefaultEventExecutorGroup` to one handler in a TCP Echo pipeline. Print `ctx.executor().inEventLoop()` and `ctx.channel().eventLoop().inEventLoop()`, and compare with non-offloaded upstream/downstream handlers. Prove code must not assume everything runs on one thread.

### Exercise C — Out-of-Order Completions

Start from `HandlerThreadSafetyDemo` and remove the reorder map to observe response B arriving before A. Then choose one policy: allow out-of-order replies with request IDs, or enforce in-order replies by sequence. Explain head-of-line blocking impact and buffer limits.

### Exercise D — ByteBuf and Cancellation

Convert the demo to binary `ByteBuf` requests. Implement both the copy version and the `retainedDuplicate` version; test worker success, worker exception, pool rejection, and Channel closing before completion. Verify zero double-releases or leaks, and bounded snapshot memory.

### Exercise E — Cross-Executor Backpressure

Reduce the pool queue to 1 and add fast-sending clients. Enforce an overload policy (e.g., closing the Channel or replying `BUSY` per protocol) instead of blocking the EventLoop. Measure rejections, in-flight counts, and latency of non-overloaded connections.

### Exercise F — Session Generation

Have Channel A start a request, then close and reconnect as Channel B. Simulate A's completion arriving after B connects; implement generation/deadline checks so stale results never hit the new session.

### Self-Check Questions

1. **If an EventLoop serializes callbacks for a Channel, is the handler always thread-safe?** No; handlers may use other executors, share objects across Channels, or offload asynchronously.
2. **Does `@Sharable` automatically synchronize mutable state?** No; the annotation only declares the contract that the handler may be attached to multiple pipelines.
3. **Is `ctx.executor()` always equal to `channel.eventLoop()`?** No, not when a handler has a separate executor attached.
4. **Does `volatile` make `count++` atomic?** No; atomic classes, locks, or confinement are needed.
5. **Can an inbound `ByteBuf` from `SimpleChannelInboundHandler` be kept untouched in a worker past the callback?** No, not without copying or retaining with explicit lifecycle management.
6. **Does posting completions from a worker back to the EventLoop automatically restore request order?** No; completions can enqueue out of order, requiring correlation or reordering if the protocol mandates order.
7. **Does an unbounded worker queue prevent EventLoop blocking safely?** It avoids immediate blocking yet causes memory buildup, rising latency, and OOM.
8. **Does closing a Channel automatically cancel running worker tasks?** No; the application must implement cancellation, stale-result checks, and cleanup.
9. **Does TCP preserve message boundaries automatically?** No; framing/codecs are required to reason about message order.
10. **When should you use `AtomicLong`?** When a genuinely shared atomic counter is updated across threads; it does not replace transactional design for multi-field invariants.

## 20. Safe Handler Design Checklist

Before shipping a Netty handler into production, verify:

- [ ] **State scope clear:** per-Channel, per-handler, per-session, or server-wide?
- [ ] **Owner clear:** Channel EventLoop, handler `ctx.executor()`, actor, or synchronized/transactional?
- [ ] **No false `@Sharable` assumptions:** can any mutable field be touched by multiple Channels?
- [ ] **Executor boundaries clear:** data handed to workers is immutable/copied or retained with clear ownership; results return to the proper owner.
- [ ] **Ordering clear:** does the protocol permit out-of-order replies or require a sequencer/reorderer?
- [ ] **Bounded queues:** limits on worker tasks, per-Channel in-flight work, pending response bytes, and total memory.
- [ ] **Failure paths complete:** submission rejection, worker errors, executor shutdown, write failures, timeouts, cancellations, and closes.
- [ ] **No EventLoop blocking:** no `sync()/await()/Thread.sleep()` or blocking I/O inside callbacks.
- [ ] **Idempotent cleanup:** timers, tasks, subscriptions, queues, `ByteBuf`s, and session mappings freed cleanly.
- [ ] **Multi-context testing:** run multi-Channel stress/integration tests, inject reversed completions, and test shutdown races.

## 21. Summary

**Thread safety in Netty is a problem of state ownership and execution order, not merely sprinkling `synchronized`.** One EventLoop may run callbacks sequentially across many Channels, yet a `@Sharable` handler, a custom `EventExecutorGroup`, or a worker pool introduces multiple execution contexts touching shared data.

When designing a handler, explicitly specify **which Channel/session owns each piece of state, which executor may mutate it, which messages transfer ownership, which completions remain valid, what order the protocol requires, and where queues are bounded**. Combining confinement, immutable messages, dispatching callbacks back to the proper executor, `ByteBuf`/reference-count discipline, backpressure, and testing with both `EmbeddedChannel` and real TCP ensures asynchronous Netty systems avoid races, memory leaks, and misordered replies without blocking the event loop.

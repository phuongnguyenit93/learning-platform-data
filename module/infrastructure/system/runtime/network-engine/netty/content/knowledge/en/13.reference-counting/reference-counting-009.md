# Passing Buffers to Asynchronous Tasks

> **Chapter:** Reference Management  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients and servers with Netty, understanding EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; managing `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding blocking the EventLoop.

Suppose a Netty server receives a TCP frame, offloads data processing to a thread pool, and writes a response when the task completes. The inbound handler has already returned, yet the worker may not have run yet because the queue is busy. If you pass a raw `ByteBuf` reference from the handler to the worker without managing ownership, the worker may read a **released buffer or recycled memory**.

With Netty's `ByteBuf`, "having a Java variable pointing to the object" **does not mean still having permission to access the bytes**. Data usually carries a **reference count (`refCnt`)** whose lifetime depends on retaining/releasing references via `retain()`, `release()`, and pipeline ownership handoffs.

This lesson focuses on the **buffer handoff boundary from the EventLoop to an asynchronous task**: when to `retain`, when to `copy`, who releases in each success/failure branch, and how to write tests so neither direct memory leaks nor use-after-free occurs.

## 1. Learning objectives

After this lesson, you can:

1. Explain `ReferenceCounted`, `refCnt()`, `retain()`, and `release()` in the context of Netty `ByteBuf`.
2. Identify the bug when passing `ByteBuf` directly from `SimpleChannelInboundHandler<ByteBuf>` to a worker thread.
3. Distinguish **adding a reference (`retain`)**, **a view with its own reference (`retainedSlice`/`retainedDuplicate`)**, and **copying independent bytes (`copy`)**.
4. Clearly define input ownership, post-submit ownership, rejection, cancellation, Channel closure, and shutdown branches.
5. Write a Netty 4.x handler using a bounded worker pool that retains and releases `ByteBuf` the exact right number of times.
6. Return results from the worker back to the executor owning the handler/Channel without blocking the EventLoop.
7. Ensure a `ByteBuf` is never concurrently written/mutated across multiple threads without synchronization/ownership rules.
8. Manage the difference between releasing when **a worker finishes processing** and releasing when **Netty outbound accepts ownership**.
9. Design cancellation/cleanup for tasks enqueued but not yet run, especially when `shutdownNow()` returns pending `Runnable`s.
10. Test `refCnt` lifecycles, rejection branches, shutdown, and responses with `EmbeddedChannel`; understand the limits of the test.

## 2. Why is handing work to another thread error-prone?

In a Netty TCP server, an `EventLoop` usually serves many connections. The `channelRead0` callback must finish quickly so the EventLoop can continue other I/O. If a request must call a synchronous database, process slow files, or run long CPU calculations, you can offload the work to a separate executor with bounded threads and queue.

```mermaid
sequenceDiagram
    participant C as TCP Client
    participant E as Netty EventLoop
    participant H as Inbound handler
    participant Q as Bounded worker queue
    participant W as Business worker
    C->>E: Send bytes
    E->>H: channelRead0(ByteBuf)
    H->>Q: Submit job holding reference
    H-->>E: channelRead0 returns
    Note over H,E: Input may auto-release here
    Q->>W: Worker runs later
    W->>W: Read bytes
    W->>E: Post completion
    E-->>C: Outbound response
```

The danger point is **when the callback has returned yet the worker has not read the buffer**. A broken example:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    workerExecutor.execute(() -> {
        inspect(msg); // WRONG if msg no longer has a valid reference.
    });
    // SimpleChannelInboundHandler<ByteBuf> auto-releases msg by default.
}
```

A single run on a developer machine might pass by luck when the worker executes extremely fast; under load, queue delay exposes the risk. Do not "fix" this with `Thread.sleep`, waiting on `Future.get()`, or forcing the worker to run synchronously on the EventLoop: those defeat asynchronous execution.

**Principle:** Before the callback finishes, **you must guarantee the job holds valid ownership for the entire duration it may use the bytes**. There are two main approaches: retain an extra reference or create an independent copy.

## 3. RefCnt is a lifecycle contract, not Java GC

`ByteBuf` typically implements the `ReferenceCounted` interface:

- `refCnt()`: current number of references counted for the managed memory.
- `retain()`: increments the reference count to keep the memory alive for an additional owner.
- `release()`: decrements the reference count; when it reaches 0, the memory can be freed or returned to the pool.
- `touch(hint)`: attaches a hint for leak tracking in implementations that support it, without replacing retain/release.

Illustrative model:

```text
When inbound owns buffer:
    ByteBuf refCnt = 1

Handler wants to hand off to worker:
    retain()  -> refCnt = 2
    submit(worker)

Handler finishes callback:
    autoRelease -> refCnt = 1  (worker still holds 1 reference)

Worker finishes using it:
    release() -> refCnt = 0  (buffer lifecycle ends)
```

The diagram depicts a standard buffer with one independent initial reference. For derived/pooled buffers, inspecting `refCnt` across wrappers has implementation-specific details, yet **reference counts and ownerships must balance**.

### Two opposing bugs

- **Use-after-release / `IllegalReferenceCountException`:** using the byte region after the final reference was released, or double-releasing.
- **Leak:** failing to release a held reference, preventing the memory region from being reclaimed/reused.

`release()` is **not** an operation that wipes sensitive contents from RAM; with pooled memory, bytes may remain in a recycled allocation block. If secrets must be zeroized, apply a dedicated sensitive-data policy.

### `retain()` does not freeze contents

Reference counting guarantees **lifetime**, not **immutability** or **thread safety**. If two valid owners concurrently modify backing bytes, a race still occurs. For a read-only worker, guarantee that no other owner overwrites contents while the worker reads; if that cannot be guaranteed, create a `copy()` snapshot.

## 4. Who owns the inbound ByteBuf?

### 4.1. `SimpleChannelInboundHandler<ByteBuf>` auto-releases

`SimpleChannelInboundHandler<I>` defaults to freeing messages it **accepts to process** after `channelRead0` completes. Example:

```java
public final class FrameHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        processSynchronously(msg);
        // Do not manually release msg here; base handler auto-releases.
    }
}
```

If you need to keep the input past the callback, `msg.retain()` or `msg.copy()` **must happen while the buffer is still valid**.

### 4.2. `ChannelInboundHandlerAdapter` has no such auto-release

A custom handler:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (msg instanceof ByteBuf) {
        try {
            process((ByteBuf) msg);
        } finally {
            ReferenceCountUtil.release(msg);
        }
        return; // Consumed, do not forward.
    }

    ctx.fireChannelRead(msg); // Does not own other message types.
}
```

This example uses `io.netty.util.ReferenceCountUtil` and assumes `process` is synchronous and does not retain the input. If forwarding via `ctx.fireChannelRead(msg)`, the handler **must not release** the message already handed to the next handler.

### 4.3. Decoders and encoders have their own contracts

`ByteToMessageDecoder` maintains cumulation state for incomplete frames; `MessageToMessageDecoder<ByteBuf>` handles type-matching messages and usually frees inputs per its base-class contract. Do not release additionally just because your code turns a frame into a DTO.

An inbound `ByteBuf` may be a `slice` or buffer created by a decoder; do not assume it is an isolated Java array. Retaining it may keep a large backing allocation alive longer. Understand ownership scope before optimizing for zero-copy.

## 5. Handoff rules: every reference must have an owner

A practical table:

| Moment | Party holding rights | What to do |
| --- | --- | --- |
| Transport/decoder emits a frame | Receiving pipeline/handler | Decide who consumes and who releases input |
| Handler prepares to offload same bytes | Handler | `retain` or create a `copy` snapshot |
| Executor accepts job | Worker task | Takes ownership of prepared reference/copy |
| Handler callback ends | Base handler if autoRelease | Releases initial inbound reference |
| Worker uses data | Worker task | Access only while reference is valid; avoid concurrent mutation |
| Worker finishes | Worker task | Release reference/copy in `finally` |
| Executor rejects submission | Handler (not handed off) | Release reference/copy immediately |
| Task sits in queue then cancelled | Task/queue owner | Release resources of unrun task |
| Channel closes before completion | Task may still be running | Clean up buffer regardless of whether response is still needed |
| Response handed off to outbound | Netty outbound | Do not release message after successful ownership transfer |

Never use `refCnt()` as a counter of active requests or connected users. It is the **reference count per the memory region contract**, and views can share the same region.

### Ownership diagram for retain

```mermaid
flowchart TB
    A["Inbound ByteBuf refCnt=1"] --> B["Handler calls retain()"]
    B --> C["refCnt=2"]
    C --> D{"Executor accepts job?"}
    D -->|Yes| E["Callback returns → base releases, refCnt=1"]
    E --> F["Worker reads bytes"]
    F --> G["finally releases, refCnt=0"]
    D -->|No| H["Handler releases retained share"]
    H --> I["Callback returns → base releases, refCnt=0"]
```

Across exception, cancel, and shutdown branches, trace the path to the final release of **every** retained reference.

## 6. Approach 1 — `retain()` so the worker uses the original buffer

When the worker only reads and there are no concurrent writers, retaining a reference avoids copying the payload:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    // Create an extra ownership for the job.
    final ByteBuf owned = msg.retain();

    try {
        workerExecutor.execute(() -> {
            try {
                processReadOnly(owned);
            } finally {
                owned.release();
            }
        });
    } catch (RejectedExecutionException rejected) {
        // Job was not accepted; handler still owns the retained share.
        owned.release();
        rejectOverload(ctx);
    }

    // SimpleChannelInboundHandler will auto-release original msg.
}
```

`workerExecutor`, `processReadOnly`, and `rejectOverload` are application-defined components. This pattern **assumes the executor uses `AbortPolicy` or rejects before accepting the job**. Never use `CallerRunsPolicy` for blocking work in `channelRead0`, because it can execute straight on the EventLoop and stall I/O.

### Pros

- No need to copy the entire payload.
- Suitable for large payloads when workers are read-only and ownership/lifetime are controlled.
- Can leverage direct/pooled ByteBufs and read via indexed getters.

### Cons

- Worker keeps the **source memory** alive until released.
- If the buffer is a view over a large backing region, retaining a small frame can pin the whole allocation.
- Does not guarantee an unchanged snapshot if another owner mutates bytes.
- Shutdown/cancellation of the worker queue is more complex because each task owning a reference must release it.

**Do not manually call `msg.release()` at the end of `channelRead0` if the base handler already auto-releases.** The release inside the worker is for the reference **created by `retain()`**; it is not a second release of the initial reference.

## 7. Approach 2 — `copy()` so the worker gets an independent snapshot

When data must not be altered by aliases of the source, use:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    final ByteBuf snapshot = msg.copy();

    try {
        workerExecutor.execute(() -> {
            try {
                processReadOnly(snapshot);
            } finally {
                snapshot.release(); // Release independent copy.
            }
        });
    } catch (RejectedExecutionException rejected) {
        snapshot.release(); // Worker did not accept ownership.
        rejectOverload(ctx);
    }

    // Original input is still auto-released by SimpleChannelInboundHandler.
}
```

Unlike `retain`:

- `copy()` creates an **independent byte region**, normally starting at `refCnt()==1` for a standard copy.
- Releasing the source does not invalidate the copy.
- Mutations on the source do not alter the copy's bytes, and vice versa.
- Incurs O(N) allocation + copy cost; tens of thousands of queued snapshots can still exhaust memory.

### Copying to `byte[]` can be even simpler

If the worker is an ordinary Java library that does not need the `ByteBuf` API:

```java
byte[] payload = new byte[msg.readableBytes()];
msg.getBytes(msg.readerIndex(), payload);

try {
    workerExecutor.execute(() -> process(payload));
} catch (RejectedExecutionException rejected) {
    rejectOverload(ctx);
}
```

An independent `byte[]` needs no `release()` since GC manages it, yet **it is still mutable**. Do not mutate the array concurrently across threads. Both buffer copies and array copies require queue/in-flight limits to avoid holding memory too long.

## 8. `slice`, `duplicate`, and their retained variants

`slice()`/`duplicate()` **do not copy bytes**. They create a view sharing storage; read/write indices can be separate, yet contents remain aliased.

| API | Are bytes independent? | What to watch when offloading |
| --- | --- | --- |
| `msg.retain()` | No | Retains an extra reference to same region; does not prevent mutation |
| `msg.slice(index,len)` | No | Adds no lifetime right; cannot be used after source release without proper retain |
| `msg.retainedSlice(index,len)` | No | Retained view, needs release; may pin a large backing buffer |
| `msg.duplicate()` | No | Shares contents; separate indices, lifetime not automatically independent |
| `msg.retainedDuplicate()` | No | Extends lifetime of shared region; still sees byte mutations |
| `msg.copy()` | **Yes** | New region, independent lifecycle; must release the copy |
| `msg.copy(index,len)` | **Yes** | Snapshot of the specified range only |
| `getBytes(index, byte[])` | Yes if separate `byte[]` | Does not advance `readerIndex`; array managed by GC |

Example of a frame containing header and payload:

```java
int payloadOffset = msg.readerIndex() + 4;
int payloadLen = msg.readableBytes() - 4;

ByteBuf view = msg.retainedSlice(payloadOffset, payloadLen);
// Worker takes ownership of view if submitted successfully.
// After use: view.release().
```

This is a **view-creation** example assuming `msg.readableBytes() >= 4` and valid header length were already checked. Never treat a retained view as an immutable copy. If other code may mutate bytes on the source, choose `copy()` or enforce a single owner.

### Two kinds of "independence" to keep separate

- **Lifetime independence in usage rights:** `retain` protects data from being reclaimed while the reference remains valid.
- **Content independence:** `copy` allocates storage not aliased with the source.

`retain` satisfies the first requirement; `copy` satisfies both keeping data past the callback and avoiding content aliasing. Even a copy still needs one owner and a rule forbidding concurrent edits by multiple threads sharing **that copy itself**.

## 9. Real-world problem: bounded worker pool and callback to EventLoop

The example below builds a Netty 4.x server receiving UTF-8 byte lines. Each frame ends with `\n`, and `LineBasedFrameDecoder` emits the payload `ByteBuf` stripped of the delimiter. The server computes the **sum of unsigned byte values in the frame** in a business pool and returns `SUM:<number>\n` via `StringEncoder`.

The primary focus is not the checksum algorithm, but the **ownership contract of `ByteBuf` when offloading**. The worker reads using `getUnsignedByte(index)` (without advancing `readerIndex`) and calls `release()` in `finally`. Upon finishing, the worker **posts the result back to `ctx.executor()`**; the handler only writes the response if the Channel is still active.

Each child Channel gets a fresh handler with an in-flight request limit; the worker executor has bounded thread count and queue capacity. `AbortPolicy` rejects immediately instead of running blocking jobs on the EventLoop.

### 9.1. Complete Netty 4.x server example

Save as `AsyncRetainedBufferServer.java` in a project with Netty 4.x. Uses Java 8+.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class AsyncRetainedBufferServer {
    private static final int MAX_FRAME_BYTES = 4096;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup ioWorkers = new NioEventLoopGroup();

        ThreadPoolExecutor businessPool = new ThreadPoolExecutor(
            2, 2, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(256),
            new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, ioWorkers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installChildPipeline(ch.pipeline(), businessPool);
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Async buffer server on TCP port 9000");
            server.closeFuture().sync();
        } finally {
            // Begin graceful shutdown from main thread, do not block EventLoop.
            businessPool.shutdown();

            if (!businessPool.awaitTermination(10, TimeUnit.SECONDS)) {
                // shutdownNow returns Runnables still WAITING in the queue.
                // These tasks retained ByteBufs and will never run.
                List<Runnable> abandoned = businessPool.shutdownNow();
                for (Runnable task : abandoned) {
                    if (task instanceof BufferJob) {
                        ((BufferJob) task).abandon();
                    }
                }
                businessPool.awaitTermination(5, TimeUnit.SECONDS);
            }

            boss.shutdownGracefully().sync();
            ioWorkers.shutdownGracefully().sync();
        }
    }

    // Shared configuration for reuse in EmbeddedChannel tests.
    static void installChildPipeline(ChannelPipeline p,
                                     Executor businessExecutor) {
        p.addLast("frame", new LineBasedFrameDecoder(MAX_FRAME_BYTES))
         .addLast("responseEncoder",
                  new StringEncoder(StandardCharsets.UTF_8))
         .addLast("business",
                  new RetainedChecksumHandler(businessExecutor));
    }

    // One instance per Channel; inFlight is mutated only on ctx.executor().
    static final class RetainedChecksumHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        private static final int MAX_IN_FLIGHT = 8;
        private final Executor businessExecutor;
        private int inFlight;

        RetainedChecksumHandler(Executor businessExecutor) {
            this.businessExecutor = businessExecutor;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    ByteBuf frame) {
            if (inFlight >= MAX_IN_FLIGHT) {
                ctx.writeAndFlush("ERR busy\n")
                   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                return; // Base handler auto-releases frame.
            }

            // Only this handler/EventLoop increments counter and creates reference.
            inFlight++;
            ByteBuf workerOwned = frame.retain();
            BufferJob job = new BufferJob(ctx, this, workerOwned);

            try {
                businessExecutor.execute(job);
            } catch (RejectedExecutionException saturated) {
                // AbortPolicy: not enqueued. Return ownership.
                job.abandon();
                if (ctx.channel().isActive()) {
                    ctx.writeAndFlush("ERR busy\n")
                       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                }
            }
            // Base SimpleChannelInboundHandler releases original frame.
            // Job holds its separate workerOwned reference.
        }

        // Invoked only on the executor owning handler state.
        void onJobFinished(ChannelHandlerContext ctx, String reply) {
            if (inFlight > 0) {
                inFlight--;
            }

            if (reply != null
                    && ctx.channel().isActive()
                    && !ctx.isRemoved()) {
                ctx.writeAndFlush(reply)
                   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            }
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Child failure: " + cause);
            ctx.close();
        }
    }

    // A task can either run OR be abandoned, never both.
    // AtomicBoolean prevents double-release when shutdown/cancel race.
    static final class BufferJob implements Runnable {
        private final ChannelHandlerContext ctx;
        private final RetainedChecksumHandler handler;
        private final ByteBuf owned;
        private final AtomicBoolean claimed = new AtomicBoolean();

        BufferJob(ChannelHandlerContext ctx,
                  RetainedChecksumHandler handler,
                  ByteBuf owned) {
            this.ctx = ctx;
            this.handler = handler;
            this.owned = owned;
        }

        @Override
        public void run() {
            if (!claimed.compareAndSet(false, true)) {
                return; // Already abandoned earlier.
            }

            String reply = null;
            try {
                long sum = 0;
                int start = owned.readerIndex();
                int size = owned.readableBytes();

                // Read only; do not alter buffer bytes or readerIndex.
                for (int i = 0; i < size; i++) {
                    sum += owned.getUnsignedByte(start + i);
                }

                reply = "SUM:" + sum + "\n";
            } catch (RuntimeException failure) {
                reply = "ERR processing_failed\n";
            } finally {
                // Release the reference worker received from retain().
                // Even on Throwables beyond RuntimeException, cleanup runs.
                owned.release();
                postCompletion(reply);
            }
        }

        // Used for rejected/unrun tasks after shutdownNow.
        void abandon() {
            if (claimed.compareAndSet(false, true)) {
                owned.release();
                postCompletion(null); // Do not send reply for abandoned job.
            }
        }

        private void postCompletion(String reply) {
            try {
                ctx.executor().execute(
                    () -> handler.onJobFinished(ctx, reply));
            } catch (RejectedExecutionException stopping) {
                // Executor already shut down; ByteBuf already released.
                // Per-Channel state is no longer in use.
            }
        }
    }
}
```

### 9.2. Reading the example by owner

1. `LineBasedFrameDecoder` receives TCP bytes and extracts a complete frame into `ByteBuf`.
2. `RetainedChecksumHandler.channelRead0` executes on the child handler's executor (normally the EventLoop).
3. If `inFlight` hits the cap, the handler replies `ERR busy`, retains no extra reference, and the base handler auto-releases the frame.
4. If quota permits, `frame.retain()` is called before submitting. Now there is a reference dedicated to the job.
5. If the executor accepts, the job owns that reference; the callback returns, the base handler releases **the initial inbound reference**, and the job can still read.
6. If the executor rejects, `job.abandon()` releases the newly retained reference and posts completion to decrement `inFlight`; the base handler still releases the initial input.
7. The worker only reads bytes via indexed getters and builds a response `String`.
8. Whether the worker succeeds or throws, `finally` releases the job's reference and posts the result to `ctx.executor()`.
9. The completion callback decrements `inFlight`, writing only if the child is still active and the context has not been removed.
10. The `String` response travels backward through `StringEncoder` into TCP bytes; there is no separate ByteBuf the handler must release after writing.

**Important limitation:** The example uses `retain` and assumes a read-only worker; it assumes no other component modifies backing bytes while the job runs. If the payload could be mutated, or an immutable snapshot is needed, replace `frame.retain()` with `frame.copy()` while keeping the same cleanup principle of **one owner per copy**.

### 9.3. Why not call `release` in the handler after enqueueing?

Suppose the incoming input has `refCnt=1`:

```text
frame.retain():             2
callback returns:
  SimpleChannelInboundHandler autoRelease: 1
worker done:
  owned.release():          0
```

If the handler adds `frame.release()` after enqueueing, and then the base handler also auto-releases, the worker may encounter an unreferenced buffer. Do not fix this by needlessly retaining twice; fix **the ownership table**.

### 9.4. Why must `shutdownNow()` process queued tasks?

`ThreadPoolExecutor.shutdownNow()` attempts to interrupt running tasks and returns the `Runnable`s remaining in the queue **that have not started executing**. If each queued `Runnable` holds a retained `ByteBuf`, those references will leak if the returned task list is simply discarded.

The example provides `BufferJob.abandon()` to release ownership held by those queued tasks. `AtomicBoolean claimed` guarantees a job is claimed either to run **or** to be abandoned. Running workers clean up via `run()`'s `finally`; `shutdownNow` does not automatically release buffers of already-started workers.

Production also needs cancellation tokens/deadlines, handling workers that ignore interruption, metrics on dropped tasks, closing/draining connections, and shutting down the `EventLoopGroup` after completions are processed or intentionally discarded. This is a demo shutdown policy, not a zero-loss drain guarantee.

**Detail to watch:** The example calls `execute(new BufferJob(...))`, so the queued `Runnable`s are `BufferJob` instances themselves. If switched to `submit(...)`, the executor may wrap the job in a `FutureTask`; in that case you cannot simply check `instanceof BufferJob` on the list returned by `shutdownNow()` and assume cleanup succeeded. Design a task/cancellation class with explicit ownership or a resource registry to release wrapped jobs as well.

## 10. Do not equate `retain` with multithreaded synchronization

A retained `ByteBuf` remains a **mutable** data object. If a worker reads while another handler calls `setByte` on the same backing memory, a race occurs. Reference counts themselves are safe for managing lifetime per Netty's contract; **they do not make buffer reads/writes atomic or immutable**.

### Wrong example despite retaining

```java
ByteBuf shared = msg.retain();

workerExecutor.execute(() -> {
    try {
        verifySignature(shared); // Worker is reading.
    } finally {
        shared.release();
    }
});

// Another owner mutates msg while worker reads:
msg.setByte(msg.readerIndex(), 0); // Can corrupt the result.
```

Never assume `retain()` creates a copy or a "snapshot" protecting against overwrites.

### Correct approaches by contract

- **Transfer ownership and promise not to modify:** After submission, the previous owner no longer accesses/mutates bytes; the worker reads and then releases.
- **`copy()` snapshot:** Worker gets independent data, convenient when other owners still mutate the source.
- **Immutable DTO:** Parse data into a `String` or immutable object before offloading, so the worker does not need to hold a `ByteBuf`.
- **Read-only shared view:** Multiple threads may read only if no party mutates contents or releases prematurely.
- **Synchronization:** Only use if data structures/algorithms truly require it; avoid holding locks that block the EventLoop over a simple mutable buffer.

`asReadOnly()` restricts writes **through one view**, not blocking another alias from writing to the backing region. If point-in-time data stability is needed, use `copy()` or design exclusive ownership.

## 11. Async results returning to EventLoop: do not forget Channel lifecycle

After a worker finishes, we usually want to write a response. Worker callbacks may execute on a non-EventLoop thread; per-Channel/handler state should be updated on the executor that owns it:

```java
void onWorkerFinished(ChannelHandlerContext ctx, String reply) {
    try {
        ctx.executor().execute(() -> {
            if (!ctx.channel().isActive() || ctx.isRemoved()) {
                return;
            }
            ctx.writeAndFlush(reply)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        });
    } catch (RejectedExecutionException shutdown) {
        // EventExecutor may already have shut down.
        // Do not hold a ByteBuf in the callback without releasing.
    }
}
```

`ctx.executor()` usually equals `channel.eventLoop()` when the handler is added via `pipeline.addLast(handler)`; if the handler uses a custom `EventExecutorGroup`, the two values can differ. Always update mutable state on **the executor actually owning the handler**, never picking an arbitrary `EventLoopGroup.next()`.

### Remember to separate the two ownerships

**Input buffer:** The worker releases it once **no longer reading bytes**, regardless of whether the Channel is alive or dead.

**Output buffer:** If the job allocates a response `ByteBuf`, the worker or EventLoop owns it until **handing it off** to Netty outbound. Once `ctx.writeAndFlush(output)` is accepted by Netty, ownership transfers to the pipeline; do not release again on that path. If the connection already closed or posting completion was rejected **before handoff**, the application must release the output buffer it still owns.

### Using String/DTO pattern reduces risk

The main example computes a `String`, releases the input, and only then posts completion. If the EventLoop rejects the task, no `ByteBuf` remains to clean up. This is usually easier to reason about than capturing an input `ByteBuf` in a completion lambda and continuing to hold the reference until the write finishes.

## 12. `ChannelFuture`, `ChannelPromise`, and outbound ownership

`ctx.writeAndFlush(ByteBuf)` returns a `ChannelFuture`. The future tells whether Netty's write operation succeeded or failed; it **does not guarantee the peer read or processed the message**.

```java
ByteBuf response = ctx.alloc().buffer(8);
response.writeLong(42L);

// Handed response ownership to outbound pipeline.
ctx.writeAndFlush(response)
   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

// DO NOT call response.release() right after the call above.
```

Listeners can record metrics or fail/close connections; never use them to release an already-handed-over reference when the pipeline/transport is the owner.

### When you intentionally keep a separate reference

If the application calls `retain()` for **its own independent reference** to use after writing, it remains responsible for releasing that reference when done. Count retains/releases explicitly; do not use a listener to guess shared ownership and release arbitrarily.

### Promise when an outbound handler intercepts

An outbound handler that actively **swallows/rejects** a `ByteBuf` must release the message it owns and fail the `ChannelPromise`. An observing handler must forward `ctx.write(msg, promise)` unchanged. Never mark success before transport completes or drop the message leaving the future hanging.

Retaining input for worker processing and completing an outbound promise are **two separate lifecycles**. If the worker already released the input after decoding into a DTO, an incomplete response write future has no reason to keep the input buffer alive.

## 13. Rejection, timeout, cancellation, and disconnect

Offloading bugs usually surface on **abnormal branches**, not the happy path.

### 13.1. Executor rejects before accepting job

If `execute` throws `RejectedExecutionException` under `AbortPolicy`, the job never received ownership. The handler must release the reference it just retained/copied. If forgotten, even though the client gets no response, direct memory can still grow.

### 13.2. Job enqueued but not yet run

If a job is removed from the queue, a future is cancelled before the job starts, or `shutdownNow()` returns queued tasks, **`run()` will not be invoked so `finally` inside `run` never executes**. There must be a cleanup path for resources held by the job. With `FutureTask`/`CompletableFuture`, never assume `cancel()` acts as a buffer-release callback; design a dedicated cancellation-aware task.

### 13.3. Job already running when cancelled

Cancellation does not guarantee the worker stops immediately, especially for blocking I/O that ignores interruption. The buffer must be released in `finally` when the worker actually finishes using it, **never** released early from the cancelling thread while the worker is still reading.

### 13.4. Channel closes before worker finishes

A `channelInactive` event does not automatically clear the `refCnt` of a buffer retained by a worker. The worker must still release its reference properly; completion should check `isActive()`/request deadline and drop stale responses.

### 13.5. EventLoop rejects completion

During executor shutdown, `ctx.executor().execute(...)` can throw `RejectedExecutionException`. If the job only captures a `String` result, cleanup is simple; if it captures an owned `ByteBuf`, the rejection branch must release it.

### Responsibility matrix

| Scenario | Who releases the retained buffer? | What should the response do? |
| --- | --- | --- |
| Submit succeeds, worker completes | Worker in `finally` | Post to EventLoop and write if Channel is valid |
| Submit rejected | Handler/task not handed off | Return overload or close per protocol |
| Unrun job cancelled from queue | Queue/task cancellation path | Send no response; clean up permit and buffer |
| Running job interrupted | Worker when truly done using buffer | Drop or write error per deadline if still connected |
| Channel closes | Worker/owner of buffer still releases | Do not send stale response |
| Completion executor shut down | Buffer already released before post, or callback cleans up output | Do not attempt write to shut-down Channel |
| Handler removed | Task completes/cleans up normally | Do not use removed context to write |

## 14. Backpressure: valid references can still exhaust memory

Correct reference counting ensures buffers are not prematurely released, **yet does not prevent queues from holding too many buffers**.

Suppose each frame is 4 KiB and 20,000 jobs wait for workers; nominal payload alone is about 80,000 KiB (~78 MiB), not counting objects, queues, allocators, and potentially larger backing regions. When using `retainedSlice` from large cumulations, memory retention can be even higher.

```mermaid
flowchart LR
    T["TCP inbound"] --> F["Frame decoder"]
    F --> R["retain()/copy()"]
    R --> Q["Business executor queue"]
    Q --> W["Workers"]
    W --> E["EventLoop completion"]
    E --> O["Outbound buffer"]
    O --> C["Slow client"]
```

Required limits:

1. **Max frame length**: reject oversized messages before creating jobs.
2. **Per-Channel/user max in-flight**: curb impact of a client sending bursts of requests.
3. **Bounded global executor queue**: prevent unbounded queued references.
4. **Memory budget**: capping **total bytes** often matters more than task count.
5. **Deadlines/timeouts**: avoid holding buffers indefinitely when a dependency hangs.
6. **Inbound backpressure**: pause `AUTO_READ` or only call `read()` while quota allows, remembering one read cycle can emit multiple frames.
7. **Outbound backpressure**: monitor `Channel.isWritable()`/`WRITE_BUFFER_WATER_MARK`, throttle producers, and never treat write future success as an application ACK.
8. **Metrics**: ref-count leaks, job queue wait, in-flight bytes, rejected tasks, p95/p99 latency, direct memory.

A **256-task** limit in the example is purely illustrative; real limits must be sized from frame sizes, memory, and worker durations.

## 15. `EmbeddedChannel`: testing retained buffers living past callbacks

`EmbeddedChannel` lets you test handlers/pipelines in memory. Instead of spawning real threads and calling `Thread.sleep()` to wait, you can use a deterministic mock executor that merely **queues `Runnable`s** to control the exact moment a job runs.

Place the following tests in the same package as `AsyncRetainedBufferServer`; requires Netty 4.x + JUnit Jupiter.

### 15.1. Executor that runs tasks on demand

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.concurrent.Executor;

final class QueuedExecutor implements Executor {
    final Deque<Runnable> jobs = new ArrayDeque<>();

    @Override
    public void execute(Runnable task) {
        jobs.addLast(task); // Does not run immediately.
    }

    Runnable takeNext() {
        return jobs.removeFirst();
    }
}
```

This executor is only for single-threaded tests; it does not provide queue thread safety or simulate a production scheduler.

### 15.2. Testing source auto-released while job retains buffer

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class AsyncRetainedBufferServerTest {
    @Test
    void retainedInputSurvivesHandlerCallbackAndIsReleased() {
        QueuedExecutor queue = new QueuedExecutor();
        EmbeddedChannel channel = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new AsyncRetainedBufferServer.RetainedChecksumHandler(queue)
        );

        ByteBuf input = Unpooled.copiedBuffer(
            "ABC", StandardCharsets.US_ASCII);

        try {
            channel.writeInbound(input);

            // Handler returned; base auto-released inbound reference.
            // Yet job still holds one reference from retain().
            assertEquals(1, input.refCnt());
            assertNull(channel.readOutbound());

            // Run job deterministically, no real network/threads needed.
            queue.takeNext().run();
            channel.runPendingTasks();

            // Worker released the reference it held.
            assertEquals(0, input.refCnt());

            ByteBuf response = channel.readOutbound();
            try {
                assertNotNull(response);
                // 'A'=65, 'B'=66, 'C'=67 => sum 198.
                assertEquals("SUM:198\n",
                    response.toString(StandardCharsets.UTF_8));
            } finally {
                if (response != null) {
                    response.release();
                }
            }
            assertNull(channel.readOutbound());
        } finally {
            // Do not release input again once refCnt reached 0.
            channel.finishAndReleaseAll();
        }
    }
}
```

The test uses a raw `ByteBuf` instead of a frame decoder to isolate business handler ownership. In the real server, `LineBasedFrameDecoder` precedes the handler; if you modify the test pipeline, remember a decoder may emit a view/buffer different from the initial input.

### 15.3. Testing executor rejection releasing the buffer

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

import static org.junit.jupiter.api.Assertions.*;

class RejectedBufferJobTest {
    @Test
    void rejectionReleasesRetainedReference() {
        Executor rejectAll = task -> {
            throw new RejectedExecutionException("full");
        };

        EmbeddedChannel ch = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new AsyncRetainedBufferServer.RetainedChecksumHandler(rejectAll)
        );

        ByteBuf input = Unpooled.copiedBuffer(
            "X", StandardCharsets.US_ASCII);

        try {
            ch.writeInbound(input);
            ch.runPendingTasks();

            // Abandon released retained reference and base released input.
            assertEquals(0, input.refCnt());

            ByteBuf response = ch.readOutbound();
            try {
                assertNotNull(response);
                assertEquals("ERR busy\n",
                    response.toString(StandardCharsets.UTF_8));
            } finally {
                if (response != null) {
                    response.release();
                }
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

This test guarantees the `RejectedExecutionException` branch does not leave behind a worker reference that will never run.

### 15.4. Testing a job abandoned before execution

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class AbandonedBufferJobTest {
    @Test
    void discardedQueuedJobReleasesExactlyOnce() {
        QueuedExecutor queue = new QueuedExecutor();
        EmbeddedChannel ch = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new AsyncRetainedBufferServer.RetainedChecksumHandler(queue)
        );

        ByteBuf input = Unpooled.copiedBuffer(
            "ABC", StandardCharsets.US_ASCII);

        try {
            ch.writeInbound(input);
            Runnable queued = queue.takeNext();
            assertEquals(1, input.refCnt());

            AsyncRetainedBufferServer.BufferJob task =
                (AsyncRetainedBufferServer.BufferJob) queued;

            task.abandon();
            task.run(); // Already abandoned: no-op, no double-release.
            ch.runPendingTasks();

            assertEquals(0, input.refCnt());
            assertNull(ch.readOutbound()); // Cancelled job emits no response.
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

This test focuses on ownership when **a job has not yet been run**; it can be extended to test multiple tasks with `shutdownNow`, a running job interrupted, or connection closure before completion.

### What does EmbeddedChannel not prove?

- No TCP sockets, kernel send/receive buffers, epoll/kqueue, or real selector interactions.
- Does not fully verify concurrent scheduling or timing races between workers and close in production.
- Does not measure throughput, CPU, or GC/direct memory when thousands of jobs hold references.
- Does not test real TLS handshakes or UDP packet loss.
- Cannot replace integration tests with real TCP clients/servers when verifying backpressure, disconnects, and shutdown.

## 16. Using `CompletableFuture` and third-party library callbacks

Not every task is submitted via `ThreadPoolExecutor.execute`. You might use `CompletableFuture` or an async database/HTTP client API.

**Wrong** example:

```java
CompletableFuture.supplyAsync(() -> process(msg))
    .whenComplete((result, error) -> writeResponse(ctx, result));
// If msg already auto-released, the future may access a corrupted buffer.
```

Ownership-correct pattern:

```java
ByteBuf snapshot = msg.copy();

try {
    CompletableFuture.supplyAsync(() -> {
        try {
            return process(snapshot);
        } finally {
            snapshot.release();
        }
    }, boundedExecutor).whenComplete((result, failure) -> {
        postResultToOwnerExecutor(ctx, result, failure);
    });
} catch (RejectedExecutionException rejected) {
    snapshot.release();
    rejectOverload(ctx);
}
```

`process`, `postResultToOwnerExecutor`, and `rejectOverload` are illustrative components; the code still needs handling for futures/tasks **cancelled before running** or executor shutdown preventing execution. `whenComplete` does not automatically keep the input `ByteBuf` alive. Callbacks may run on the worker or completing thread, **not always on the EventLoop**.

With async APIs accepting request DTOs, the easiest approach is usually decoding/copying input into a separate DTO before calling the service and never capturing the original `ByteBuf`. Adding timeouts/cancellation must also include resource cleanup, not merely marking the future cancelled.

## 17. Debugging leaks, use-after-release, and quality control

### Common symptoms

| Symptom | Likely cause | How to investigate |
| --- | --- | --- |
| `IllegalReferenceCountException: refCnt: 0` in worker | Did not retain/copy input past callback | Check auto-release contract and submission timing |
| `refCnt` stays > 0 after test | Forgot to release job/copy or unrun task discarded | Inspect every reject/cancel/shutdown branch |
| Direct memory climbs while heap stays flat | Pooled/direct buffers still retained | Monitor queues, in-flight bytes, leak detection |
| Worker data "changes" unexpectedly | Shared backing bytes mutated | Check retain/view vs copy and thread ownership |
| Bug appears only under high load | Queue delay exposes race/lifetime bug | Use a controllable executor in tests |
| Server stops reading even after jobs finish | In-flight permit not returned or forgot to resume | Check completion callback posted to EventLoop |
| Client disconnects yet many buffers remain | Pending tasks not cancelled/drained | Track task ownership on `channelInactive` |
| Running `shutdownNow` spikes memory | Dropped queued jobs never ran `finally` | Release resources of returned `Runnable`s |
| Worker releases input after `ctx.writeAndFlush(input)` | Already handed off outbound, double-release | Do not release after ownership transfer |
| Leak detector stays silent yet OOM occurs | Tasks hold valid references for too long | Bound queues/bytes and enforce timeouts |

### Netty's leak detection

Netty includes `ResourceLeakDetector` to help find reference-counted objects dropped without release. In test environments, consider `ADVANCED` or `PARANOID` levels as needed; higher levels incur greater overhead. Never enable heavy logging/leak detection under production load without measuring impact.

Debugging tips:

- Count `retain`/`release` along ownership paths, not relying on "variable went out of scope."
- Write unit tests with an executor **that does not run jobs immediately** to force the callback to return before the worker.
- Check `refCnt()` before and after, yet **never read buffer contents when `refCnt==0`**.
- Monitor allocator stats, heap/direct memory, queue wait, and dropped task counts.
- Use `touch("queued for business")` at suitable points if leak tracking supports recording hints.
- When using `ByteToMessageDecoder` or retained views, trace backing/cumulation references rather than looking only at wrapper objects.
- Prefer owner-based cleanup designs rather than trying to patch with scattered releases.

### Distinguishing leaks from retention

**Leak:** A reference that ought to have been released was forgotten.

**Valid yet excessive retention:** Buffers are still legitimately held by queued tasks; `refCnt` is accurate, yet deep queues hold too much memory. Both can cause OOM, yet their fixes differ: leaks need balanced releases; retention needs caps, timeouts, and backpressure.

## 18. TLS, UDP, and sensitive data

### TLS over TCP

`SslHandler` handles handshakes and encryption/decryption; application handlers normally receive **plaintext ByteBufs** after TLS and framing. If retaining a buffer for worker processing, the worker owns that plaintext data. If copying a snapshot, the copy may hold tokens, passwords, or sensitive contents.

- Do not log payloads arbitrarily.
- Do not let telemetry/audit queues hold snapshots unboundedly.
- Properly releasing a buffer does not zeroize sensitive bytes.
- TLS records do not align with application frames; still use a frame decoder.
- When handshakes fail or Channels close, already-offloaded jobs still need reference cleanup.

### UDP `DatagramPacket`

Netty UDP typically uses `DatagramChannel`, where inbound messages are `DatagramPacket`s holding a `ByteBuf` content and address metadata. If a worker needs to keep the payload:

```java
DatagramPacket packet = ...; // Inbound message.
ByteBuf independent = packet.content().copy();
// Store sender/recipient separately if worker needs address info.
```

`copy` keeps bytes independent without copying full address metadata or creating a new datagram packet. If keeping `packet.retain()`, the worker owns a reference-counted message and must release the packet properly when done. Never release both a transferred packet and the content it manages as two independent references without retaining extra ownership.

UDP has no TCP receive-window flow control; when reading too slowly, datagrams can be dropped. Worker queues should have explicit caps and overload policies.

## 19. Common mistakes and fixes

1. **"Having a Java variable pointing to a ByteBuf means the bytes are alive."** False: once `refCnt` hits 0, access rights end.
2. **"SimpleChannelInboundHandler does not release input."** False for type-matching messages with default autoRelease.
3. **"After calling `retain`, you can release immediately on any thread."** False: the reference must remain alive until the final owner genuinely finishes using it.
4. **"`retain()` makes a buffer immutable."** False: it only extends lifetime, not preventing mutation.
5. **"`retainedSlice` is a copy."** False: it shares backing bytes.
6. **"Right after submitting the job, release the retained reference in the handler."** False: the job needs that reference until it finishes.
7. **"If the executor rejects, the job will still run `finally`."** False: the job never ran so the handler must clean up.
8. **"`shutdownNow()` releases ByteBufs in discarded `Runnable`s."** False: you must handle the returned queued tasks.
9. **"Cancelling a future lets you release input immediately, even while a worker is reading."** False: avoid use-after-release.
10. **"Closing the Channel automatically releases every ByteBuf in business queues."** False: queues/application hold their own ownership.
11. **"`ByteBuf.copy()` needs no release."** False: copies still typically use reference counting.
12. **"No leak detector warning means no memory problem."** False: valid retention can still be too large.
13. **"Setting `AUTO_READ=false` guarantees a hard limit of one request."** False: a single read cycle can emit multiple messages.
14. **"Calling `EventLoop.execute` to run blocking JDBC."** False: still blocks the EventLoop; a separate worker pool is needed.
15. **"The worker may mutate any handler state because it owns the ByteBuf."** False: buffer ownership and Channel state are separate concerns.
16. **"Forward ByteBuf outbound then release in worker just to be safe."** False if ownership transferred to Netty.
17. **"Write future success means the client processed the request."** False: an application ACK is needed if required.
18. **"If the happy path doesn't leak, cancellation must also be safe."** False: every async branch must be tested.
19. **"Retaining a small view has no large memory impact."** False: it can pin a huge backing allocation.
20. **"Direct ByteBufs are thread-safe."** False: memory location does not decide concurrent mutation safety.

## 20. Hands-on exercises

### Exercise A — Build a point-in-time refCnt table

A `SimpleChannelInboundHandler<ByteBuf>` receives `msg` with `refCnt=1`, calls `msg.retain()`, and submits to a worker. Write down `refCnt` after:

1. Retain;
2. Handler return/auto-release;
3. Worker start;
4. Worker release.

Explain what changes if the executor rejects before enqueueing.

### Exercise B — Comparing retain and copy

Given an initial `ByteBuf` holding `"HELLO"`, create one `retain()` reference and one `copy()`. While still valid, mutate one byte in the original and observe:

- What does the retained reference see?
- What does the copied snapshot see?
- Who releases each reference?
- If the original holds 1 MiB yet the worker only needs 16 bytes, which choice avoids pinning the backing allocation?

### Exercise C — Testing an unrun queue

Using `QueuedExecutor` from section 15, submit one job and **do not run it immediately**. Verify `refCnt=1` after callback auto-release. Call `abandon()` and verify `refCnt` returns to 0, then call `run()` to prove no double-release occurs.

### Exercise D — Adding an in-flight total-bytes limit

Extend `RetainedChecksumHandler` with a memory budget, rather than only counting requests. With varying payload sizes, cap the total `readableBytes` of jobs held in the worker queue. When a job finishes/rejects/cancels, return the exact byte count. Ensure all state updates run on the owner executor.

### Exercise E — Completing shutdown

Simulate three jobs: one running, two queued. Call `shutdownNow`; use the returned list of `Runnable`s to abandon the two unrun jobs. Confirm the running worker releases in `finally` upon completing or being interrupted, and queued jobs never leak memory.

### Exercise F — Connection closing mid-processing

Using `EmbeddedChannel`, submit a job holding a retained buffer and close the Channel before the job runs; then run the job. Verify no response is written, the reference is released, and in-flight count does not stay elevated. Add a real TCP integration test for slow disconnects.

### Exercise G — TLS and sensitive data

Design a `SslHandler → framing → protocol → business` pipeline. A worker needs to verify a token. Compare passing plaintext `ByteBuf`, `copy()`, a separate byte array, and a DTO containing only required fields. Define appropriate logging, retention, and cleanup policies.

### Review questions

1. Why doesn't Java GC guarantee a ref-counted `ByteBuf` stays usable?
2. What do `retain()` and `release()` do to `refCnt`?
3. When does `SimpleChannelInboundHandler<ByteBuf>` auto-release?
4. How must a worker reading a buffer past the callback hold ownership?
5. Does `retain()` create a copy of bytes?
6. How does `retainedSlice()` differ from `copy(index,len)`?
7. Why can calling `msg.release()` at the end of a handler after retaining for a worker be wrong?
8. What must be done when `ThreadPoolExecutor.execute(...)` rejects?
9. Why can `shutdownNow()` leak queued `ByteBuf` jobs?
10. How do you avoid releasing a buffer while a worker is still using it?
11. Why must a job completing after Channel closure still release its input?
12. When should completion be posted back to `ctx.executor()`?
13. If the result is a `ByteBuf`, who releases after calling `ctx.writeAndFlush(output)`?
14. Does `ByteBuf.copy()` need to be released?
15. Why can a small retained slice hold onto large backing memory?
16. Which leak/timing cases can `EmbeddedChannel` test, and where is a real TCP integration test still required?
17. Does `AUTO_READ=false` automatically enforce a hard limit of one request?
18. If a business callback throws an exception, where should buffer cleanup live?
19. What extra policies does a TLS plaintext snapshot require?
20. Is an accurate reference count enough to prevent OOM when a queue grows too deep?

## 21. Key takeaways

**Passing a `ByteBuf` to an asynchronous task transfers data ownership across time and thread boundaries.** Before an inbound handler returns, you must **`retain()` or create a `copy()`/`byte[]` snapshot** if the worker needs the data later. With `retain`, the worker's reference is released **once when the worker is truly done using it**; with `copy`, the copy has its own lifecycle and must also be released. If submission is rejected or a queued job is cancelled before running, the task's owner must clean up because `finally` inside `run` will not execute. Channel closure, timeouts, and shutdown do not waive release responsibility. Post completions back to the executor owning the Channel/handler, bound request counts and queued bytes, handle backpressure, and test success/reject/cancel/close with `EmbeddedChannel` complemented by real TCP/TLS integration tests.

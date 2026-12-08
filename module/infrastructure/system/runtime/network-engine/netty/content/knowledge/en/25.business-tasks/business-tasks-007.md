# ByteBuf Ownership Across Thread Boundaries

> **Chapter:** Business Tasks  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients/servers with Netty, understanding `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP; managing `ByteBuf`, reference counting, backpressure, TLS, testing with `EmbeddedChannel`, and avoiding event-loop blocking.  
> **Focus:** When transferring data from Netty's `EventLoop` to a business worker, design **ownership and release timing for `ByteBuf`**; while avoiding unsafe concurrent access or unbounded buffer accumulation.

## 1. Problem: request still processing after the handler returns

Suppose a TCP server receives a binary frame. Netty reads the socket and delivers a `ByteBuf` to `channelRead0()`. To avoid blocking the `EventLoop`, the developer offloads frame parsing or business service calls to a worker thread. The worker runs after `channelRead0()` has already returned.

If the handler extends `SimpleChannelInboundHandler<ByteBuf>` with `autoRelease=true` (the default), Netty **automatically calls release** on the processed message once `channelRead0()` returns. The worker still tries to read an already-released object, causing `IllegalReferenceCountException`, corrupted data, or hard-to-reproduce bugs when pooled memory is reused.

Dangerous example:

```java
// WRONG: SimpleChannelInboundHandler auto-releases msg after channelRead0().
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    workerPool.execute(() -> {
        // Worker may run after msg.refCnt() has dropped to 0.
        int opcode = msg.readUnsignedByte();
        handle(opcode);
    });
}
```

This bug cannot be fixed by making the worker run faster or merely adding `synchronized` around `msg`. The core issue is **memory lifetime** and **who is permitted to use it**.

**Learning objectives:** after this lesson, learners can distinguish lifetime, ownership, and thread safety; understand `retain()` / `release()`; choose between copying or transferring ownership; write offload code with cleanup on every exit path; recognize memory leaks and use-after-release; and test behavior under concurrency, rejection, and Channel close.

## 2. Three distinct concepts: lifetime, ownership, thread confinement

| Concept | Question to answer | Illustration |
| --- | --- | --- |
| **Lifetime** | How long does the data remain valid? | `refCnt() > 0` before reading; at 0 it must not be used |
| **Ownership** | Who is obligated to release the held reference? | Handler, queue, worker, or outbound component |
| **Thread confinement** | Which thread is currently permitted to read/write the buffer/state? | `EventLoop` receives inbound; worker processes handed-off data |

`Reference counting` manages **memory lifetime**, not making `ByteBuf` a thread-safe data structure. Many `ByteBuf` instances carry indices like `readerIndex` and `writerIndex` and may view the same memory region. When two threads concurrently read/write or mutate indices on the same object without a protocol, `retain()` does not prevent data races.

A simple, auditable ownership protocol:

1. When a component **receives** a reference-counted message that it owns, it must either transfer ownership onward or release it exactly once.
2. If two components need to hold a message **concurrently**, create an additional share of ownership via the appropriate retaining mechanism, and release each share correspondingly.
3. When starting an offload, define the **handoff point** clearly. Afterward, the previous owner stops accessing data the worker may use.
4. If enqueueing is rejected, no worker took ownership; the enqueueing side must clean up the retained reference.
5. Closing the Channel does not automatically free tasks and buffers held by the application. Design cleanup for cancellation, pool shutdown, and failed callbacks.

### 2.1. How does `ByteBuf` use reference counting?

A `ByteBuf` typically starts with a usable reference count, usually 1 for a newly allocated buffer. Calling `retain()` acquires an additional reference share; calling `release()` gives one back. When reference count reaches 0, operations on that memory region become invalid. With pooled buffers, the memory may be recycled.

```java
ByteBuf buf = alloc.buffer(16);
try {
    buf.writeInt(42);
    // buf.refCnt() is typically 1.
    buf.retain();  // Acquire an additional ownership share to be released.
    try {
        use(buf);
    } finally {
        buf.release(); // Return additional ownership share.
    }
} finally {
    buf.release();     // Return initial ownership share.
}
```

The snippet above illustrates balancing reference counts. **Do not assume `refCnt` always equals a specific hardcoded number across all wrapper/derived buffers.** Rely on the API contract you use and the rule that every ownership share must be returned.

If a component calls `release()` too few times, memory stays alive and can leak. If it releases too many times or uses after release, the application can throw `IllegalReferenceCountException` and corrupt data.

### 2.2. Differences between `SimpleChannelInboundHandler` and `ChannelInboundHandlerAdapter`

`SimpleChannelInboundHandler<ByteBuf>` by default auto-releases the accepted message after `channelRead0()` ends. Therefore, retain outside the callback only if you explicitly acquire extra lifetime.

```java
// Auto-release handler:
final class AutoHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // Use synchronously inside callback only; do not manually release msg here.
        consumeNow(msg);
    }
}
```

With `ChannelInboundHandlerAdapter`, Netty does not auto-release a `ByteBuf` merely because `channelRead()` returns. If the handler consumes the message, it must call `release()` at the end; if it forwards to the next handler via `ctx.fireChannelRead(msg)`, ownership moves down the pipeline and the current handler must not release prematurely.

```java
// Handler managing release manually when consuming ByteBuf.
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        if (msg instanceof ByteBuf) {
            consumeNow((ByteBuf) msg);
        } else {
            ctx.fireChannelRead(msg); // Transfer ownership onward.
            return;
        }
    } finally {
        if (msg instanceof ByteBuf) {
            ((ByteBuf) msg).release();
        }
    }
}
```

**Do not** call `ctx.fireChannelRead(msg)` and then release `msg` while downstream still owns and needs to process it. If a handler must both use a buffer independently and forward it, design explicit ownership sharing.

## 3. Ways to transfer data to business workers

| Approach | Memory and lifetime | When suitable | Notes |
| --- | --- | --- | --- |
| **Copy data** into `byte[]`/DTO | Worker owns an independent copy; no `ByteBuf.release()` needed | Small/medium payloads; passing to non-Netty libraries | Copy/heap cost; must bound size |
| **`retainedDuplicate()`** | Creates a view over same underlying bytes with lifetime kept for worker | Large payloads, read-only processing, avoiding copies | Do not mutate underlying bytes concurrently; worker calls `release()` |
| **`retainedSlice()` / `readRetainedSlice()`** | Retains a selected byte slice | Only part of the frame is needed | Lifetime is kept, though backing storage can still be shared |
| **Transfer ownership intact** | Receiver is responsible for final `release()` | Custom pipelines with explicit manual ownership | Auto-release handlers must be configured/structured accordingly |
| **Plain `duplicate()` / `slice()`** | View sharing memory without adding ownership lifetime | Synchronous handling within live scope | Never use as a solution to "keep alive" past an auto-release handler |

**Copy and retain solve two different problems.** Copying yields independent content, whereas retaining extends the lifetime of the same storage. If workers only read, a retained view fits when no other thread writes to that storage. If the producer keeps mutating the buffer, copying into immutable data is easier to prove safe.

### 3.1. Option A — copy into `byte[]`

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    // ByteBufUtil.getBytes() returns an independent copy.
    byte[] payload = ByteBufUtil.getBytes(
            msg, msg.readerIndex(), msg.readableBytes(), true);

    // Use a bounded queue. If rejected, byte[] is reclaimed by GC.
    try {
        workerPool.execute(() -> processPayload(payload));
    } catch (RejectedExecutionException rejected) {
        rejectAndClose(ctx);
    }
    // Handler auto-releases msg when callback exits.
}
```

With a copied payload, the worker never calls `release()` on `msg`. However, copying still consumes memory; an unbounded queue of large `byte[]` arrays can still trigger `OutOfMemoryError`.

### 3.2. Option B — `retainedDuplicate()`

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf ownedByWorker = msg.retainedDuplicate();
    try {
        workerPool.execute(() -> {
            try {
                processReadOnly(ownedByWorker);
            } finally {
                ownedByWorker.release(); // Worker returns ownership share.
            }
        });
    } catch (RejectedExecutionException rejected) {
        // No worker took the task: enqueueing side must release.
        ownedByWorker.release();
        rejectAndClose(ctx);
    }
    // Netty auto-releases inbound ownership share of msg.
}
```

Pitfall to avoid: `msg.duplicate()` only creates a view; it **does not** substitute for `msg.retainedDuplicate()` when extending lifetime past `channelRead0()`. Similarly, `readSlice()` is not `readRetainedSlice()`.

### 3.3. Concurrency safety rules

- Only one thread may mutate indices of the same `ByteBuf` at a time, unless an explicit synchronization protocol exists.
- Never write back to backing memory being read by multiple threads via retained views; reference counting does not prevent content mutation.
- Never cache a raw `ByteBuffer` obtained from `nioBuffer()` as if it were an independent copy. That view may depend on the underlying `ByteBuf`'s lifetime.
- When business logic only needs a command code, metadata, or a few fields, **parse into an immutable DTO on the EventLoop** and pass the DTO to the worker instead of retaining the entire frame.
- Never mutate `readerIndex` on an object another thread is using. Use `getXxx(index)` for index-preserving reads, or separate views/indices with managed lifetimes.
- Prove safety via an **ownership + concurrency contract**, not merely by checking `refCnt() > 0` at a point in time.

## 4. Standard handoff flow: who releases on success and failure paths?

```mermaid
sequenceDiagram
    participant IO as Netty EventLoop
    participant Q as Bounded worker pool
    participant W as Business worker
    IO->>IO: Receive ByteBuf in channelRead0
    IO->>IO: owned = msg.retainedDuplicate()
    IO->>Q: execute(task(owned))
    alt Task accepted
        Note over IO: SimpleChannelInboundHandler auto-releases msg
        Q->>W: Run task
        W->>W: Read owned, compute result
        W->>IO: Schedule sending response
        W->>W: finally owned.release()
    else Queue full / pool shutdown
        Q-->>IO: RejectedExecutionException
        IO->>IO: owned.release()
        IO->>IO: Reply error / close Channel
        Note over IO: Handler still auto-releases msg
    end
```

Write the contract explicitly:

- **Before `execute()`:** the handler owns the newly retained share.
- **Once `execute()` returns normally:** the worker task owns the newly retained share, even while waiting in the queue; the handler must not release it.
- **When `execute()` throws `RejectedExecutionException`:** the task was not accepted; the handler releases the newly retained share.
- **When the worker finishes or throws:** the `finally` block releases the worker's retained share.
- **When the Channel closes:** do not assume `refCnt` was returned. Already-enqueued tasks still need to finish cleanup or be cancelled via a mechanism that performs matching cleanup.
- **When scheduling the response callback fails:** returning buffer ownership **must still happen**; never make cleanup depend on callback scheduling succeeding.

A very useful check is drawing an "ownership ledger" for every reference:

| Path | Original inbound ownership | Retained ownership | Outcome |
| --- | --- | --- | --- |
| Synchronous handling, no offload | Handler auto-release | None | Balanced |
| Enqueue succeeds | Handler auto-release | Worker `finally release` | Balanced |
| Enqueue rejected | Handler auto-release | Handler releases in catch block | Balanced |
| Worker throws exception | Handler auto-release | Worker `finally release` | Balanced |
| Channel closes before worker finishes | Handler auto-release | Worker still releases on finish | No response sent; no leak |
| Task pulled from queue and cancelled | Handler auto-release | Cancelling component must release | Must be explicitly designed |
| Both worker and handler release retained share | Handler auto-release | Double release | **Bug** |
| Neither side releases retained share | Handler auto-release | Reference held forever | **Leak** |

## 5. Runnable example: Netty server passing ByteBuf to a bounded worker pool

Example uses **Netty 4.1.x, JDK 17**. The protocol is a TCP frame with a **4-byte big-endian length** followed by UTF-8 data. Client sends a frame, server uppercases it on a business worker, and returns a length-prefixed response. Because this lesson focuses on ownership, the worker simulates light CPU work and keeps the payload read-only; the code does not rely on HTTP frameworks or external message queues.

The server uses `LengthFieldBasedFrameDecoder` to split frames; `StringEncoder` and `LengthFieldPrepender` build responses. `SimpleChannelInboundHandler<ByteBuf>` still auto-releases inbound frames, so `retainedDuplicate()` is required before enqueueing.

```text
TCP Socket
  -> LengthFieldBasedFrameDecoder
  -> HandoffHandler<ByteBuf> [EventLoop]
       |  retainedDuplicate() + execute()
       v
     ThreadPoolExecutor [worker] -> compute result (String)
       |  schedule response on EventLoop
       v
     StringEncoder -> LengthFieldPrepender -> TCP socket
```

### 5.1. Server code

Create `ByteBufHandoffServer.java`:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufUtil;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class ByteBufHandoffServer {
    private static final int PORT = 9007;
    private static final int MAX_FRAME_BYTES = 16 * 1024;

    // Set limit: 4 running tasks + 32 tasks in queue.
    // AbortPolicy avoids running blocking code right on the EventLoop.
    private static final ThreadPoolExecutor BUSINESS =
            new ThreadPoolExecutor(
                    4, 4, 0L, TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(32),
                    new ThreadPoolExecutor.AbortPolicy());

    public static void main(String[] args) throws Exception {
        NioEventLoopGroup accept = new NioEventLoopGroup(1);
        NioEventLoopGroup io = new NioEventLoopGroup();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                    .group(accept, io)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ch.pipeline()
                                    .addLast("frameDecoder",
                                            new LengthFieldBasedFrameDecoder(
                                                    MAX_FRAME_BYTES,
                                                    0, 4, 0, 4))
                                    // Outbound flows backward toward socket.
                                    // StringEncoder must run before prepender.
                                    .addLast("lengthPrepender",
                                            new LengthFieldPrepender(4))
                                    .addLast("responseEncoder",
                                            new StringEncoder(
                                                    StandardCharsets.UTF_8))
                                    .addLast("business",
                                            new HandoffHandler(BUSINESS));
                        }
                    });

            Channel server = bootstrap.bind(PORT).sync().channel();
            System.out.println("ByteBuf handoff server on :" + PORT);
            server.closeFuture().sync();
        } finally {
            // This is main thread, not running inside EventLoop.
            // Give accepted tasks a chance to release buffers.
            BUSINESS.shutdown();
            if (!BUSINESS.awaitTermination(30, TimeUnit.SECONDS)) {
                System.err.println("Business tasks still running at shutdown");
            }
            accept.shutdownGracefully().syncUninterruptibly();
            io.shutdownGracefully().syncUninterruptibly();
        }
    }

    // Each child Channel gets a separate handler instance.
    private static final class HandoffHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        private final ThreadPoolExecutor workers;

        HandoffHandler(ThreadPoolExecutor workers) {
            this.workers = workers;
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf frame) {
            // Ensure lifetime for worker; share bytes read-only.
            final ByteBuf owned = frame.retainedDuplicate();

            try {
                workers.execute(() -> {
                    try {
                        String response = processFrame(owned);

                        // ctx.executor() in this pipeline is the EventLoop.
                        try {
                            ctx.executor().execute(() -> {
                                if (ctx.channel().isActive()) {
                                    ctx.writeAndFlush(response)
                                            .addListener(
                                                ChannelFutureListener
                                                        .CLOSE_ON_FAILURE);
                                }
                                // Channel closed: drop response, do not touch owned.
                            });
                        } catch (RejectedExecutionException eventLoopClosed) {
                            // Netty shutting down; finally still releases.
                        }
                    } catch (Exception businessFailure) {
                        try {
                            ctx.executor().execute(ctx::close);
                        } catch (RejectedExecutionException eventLoopClosed) {
                            // Callback cannot run; finally still releases.
                        }
                    } finally {
                        // Only worker returns ownership acquired via retain.
                        owned.release();
                    }
                });
            } catch (RejectedExecutionException poolFull) {
                // Task not accepted. Worker will not release.
                owned.release();
                // Demo protocol: send short error then close to shed load.
                ctx.writeAndFlush("BUSY")
                        .addListener(ChannelFutureListener.CLOSE);
            }
            // On return: SimpleChannelInboundHandler auto-releases frame.
        }

        private static String processFrame(ByteBuf owned) {
            // Only worker reads owned; no thread writes to these bytes.
            byte[] bytes = ByteBufUtil.getBytes(
                    owned, owned.readerIndex(), owned.readableBytes(), true);
            String text = new String(bytes, StandardCharsets.UTF_8);
            return "OK:" + text.toUpperCase(Locale.ROOT);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Transport or protocol failed: " + cause);
            ctx.close();
        }
    }
}
```

**Note on outbound order:** When the handler calls `ctx.writeAndFlush(String)`, outbound traverses the pipeline backward: `StringEncoder` converts `String` to bytes; `LengthFieldPrepender` prepends 4 length bytes; then it reaches the transport. Placing these handlers in the wrong order or calling `writeAndFlush()` from a different context in the pipeline can change which outbound handlers run.

**`owned` lifetime does not depend on response:** The worker copies needed bytes, computes a `String`, and schedules the response callback. The worker calls `owned.release()` in `finally`; the callback holds no `ByteBuf`. This decouples ownership between business computation and socket writing.

**Remaining limitations of the demo:** only a server-wide bounded queue exists; one client sending many frames can fill all pool slots. Production systems need per-Channel and per-tenant quotas, timeouts, and byte budgets for pending data. Accepted tasks not yet running still hold `owned` even if the client has closed; when cancelling from the queue is required, add a cleanup mechanism for cancelled tasks.

### 5.2. Testing a request using the length-prefixed protocol

Once the server runs on port 9007, a small Java client can send one frame and read the response. This is a standalone example; a Netty client is not needed to demonstrate the byte format:

```java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class HandoffDemoClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9007);
             DataOutputStream out =
                     new DataOutputStream(socket.getOutputStream());
             DataInputStream in =
                     new DataInputStream(socket.getInputStream())) {
            byte[] payload = "netty".getBytes(StandardCharsets.UTF_8);
            out.writeInt(payload.length);  // 4-byte big-endian length.
            out.write(payload);
            out.flush();

            int length = in.readInt();
            if (length < 0 || length > 16 * 1024) {
                throw new IllegalStateException("Unexpected response length");
            }
            byte[] response = new byte[length];
            in.readFully(response);
            System.out.println(
                    new String(response, StandardCharsets.UTF_8));
            // Expected: OK:NETTY
        }
    }
}
```

The server does not retain any `ByteBuf` after the worker releases it. The client needs no knowledge of Netty reference counting, because via a standard `Socket` it simply reads data into a `byte[]`.

### 5.3. Why does the code use a worker thread yet avoid calling Channel directly from the worker?

Many `Channel.writeAndFlush` operations are designed by Netty to be callable from other threads and marshal work onto the `EventLoop`. However, **returning callbacks to `ctx.executor()` before mutating handler state or ordering responses** makes reasoning simpler and avoids touching state protected solely by thread confinement.

In this example, `ctx.executor()` is the Channel's `EventLoop` because the handler has no separate `EventExecutorGroup`. In another pipeline, `ctx.executor()` might be the handler's executor; understand that clearly before relying on it for thread coordination.

If responses must match **request order**, running multiple workers can finish results out of order. Use request IDs or per-Channel serial processing; never infer from ordered TCP that multiple business tasks complete in order.

## 6. Failure paths, cancellation, and cleanup responsibilities

The happy path is easy to write; leaks usually hide on rare paths.

### 6.1. Enqueue rejected

With `ThreadPoolExecutor` using `ArrayBlockingQueue` and `AbortPolicy`, `execute()` can throw `RejectedExecutionException` when the queue is full or the pool is shutting down. The retained buffer share was created **before** calling `execute`, so on rejection it must be released immediately.

Do not blindly use `CallerRunsPolicy`: if `execute()` is called from a Netty `EventLoop` when the pool is full, that policy runs business logic right on the `EventLoop` and stalls every Channel sharing that loop.

### 6.2. Worker throws an exception

`finally` must release ownership even if parsing or business logic throws an error. Never put `release()` only after `processFrame()`, because that line may never execute.

```java
ByteBuf owned = inbound.retainedDuplicate();
try {
    pool.execute(() -> {
        try {
            parseAndProcess(owned);
        } finally {
            owned.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    owned.release(); // Not accepted by worker.
}
```

### 6.3. Channel closes while task is running

Closing the Channel does not automatically stop tasks in the worker pool. If a task holds a `ByteBuf`, it must release upon completion or genuine cancellation. In the demo, the worker still finishes and releases, after which the callback checks the Channel is closed and drops the response.

To stop early, pass a cancellation token and place sensible check points in the worker. **Never release a buffer currently being read by a worker** from `channelInactive()`: doing so creates a race and use-after-release. "Immediate cleanup" is safe only once it is proven the worker is no longer touching the buffer.

### 6.4. Task removed from queue before running

This is an easily missed path. Calling `shutdownNow()` or cancelling queued tasks can pull tasks out so they **never run `finally`**, leaking retained buffers. For jobs carrying ownership, design a wrapper:

```java
final class OwnedJob implements Runnable {
    private final ByteBuf owned;
    private final AtomicBoolean finished = new AtomicBoolean();

    OwnedJob(ByteBuf owned) {
        this.owned = owned;
    }

    @Override
    public void run() {
        // Under a design where only one worker runs the job once,
        // doWork may use owned in try; finally cleans up.
        try {
            doWork(owned);
        } finally {
            releaseIfUnclaimed();
        }
    }

    // Call only from cancellation logic verified that job HAS NOT started.
    void cancelQueuedJob() {
        releaseIfUnclaimed();
    }

    private void releaseIfUnclaimed() {
        if (finished.compareAndSet(false, true)) {
            owned.release();
        }
    }
}
```

**This is only an ownership illustration**, not a complete cancellation mechanism. `AtomicBoolean` stops a single `release()` from firing twice, yet **is insufficient** to ensure `cancelQueuedJob()` is safe if a worker has already begun reading `owned`. You need job states like `QUEUED → RUNNING → DONE`, atomic state transitions, or executor synchronization/cancellation so only unstarted jobs can be cancelled by the queue owner; running jobs must release themselves after they stop accessing the buffer.

A production shutdown flow should: stop accepting new requests, let queued/running tasks finish within a deadline, cancel remaining queued tasks **while releasing ownership**, and then close `EventLoopGroup`s and related resources. When using a pool with `Future.cancel()`, also determine exactly what happens to unstarted versus running tasks.

### 6.5. Callback fails to schedule during EventLoop shutdown

Cases occur where a worker completes yet `ctx.executor().execute(...)` is rejected because the EventLoop stopped. Never place `owned`'s release inside the response-sending callback; if the callback fails to run, the buffer leaks. Separate them as in the example: the worker releases in `finally`, while the callback carries only independent result data and checks `channel.isActive()`.

### 6.6. Outbound ByteBuf also has ownership

If replacing `StringEncoder` with manual `ByteBuf` response allocation:

```java
ByteBuf outbound = ctx.alloc().buffer();
outbound.writeInt(200);
ctx.writeAndFlush(outbound);
```

When calling `writeAndFlush(outbound)` normally and the message enters the pipeline, **outbound ownership transfers to Netty**. Do not release `outbound` right after writing, and do not release it again in a write-future listener; Netty owns message handling along the pipeline, including write failures under its contract.

If you allocate an outbound buffer and an error occurs **before handoff**, your code still must release it. When writing custom decoders/encoders, read each handler's contract to know who owns the message.

## 7. Calculating costs accurately and backpressure

Handing off to workers keeps `EventLoop` unblocked by business logic, yet a long queue can hold hundreds or thousands of retained `ByteBuf`s. Buffers allocated in direct memory or by a pooled allocator can raise memory pressure even when heap usage does not show the full picture.

**Enforce limits along two axes simultaneously:**

- **Pending/running request count:** bounded queue, worker limit, global/per-Channel in-flight quotas.
- **Retained byte count:** frame size limit, total queued payload bytes, outbound response bytes, and timeouts for slow requests.

Example: 32 queued tasks, each holding a 16 KiB frame, already hold ~512 KiB of payload content, excluding allocator overhead, objects, running tasks, or responses. If real frames are much larger, the same queue count can consume hundreds of MB. Bounding by task count alone **is not enough** when payload sizes vary widely.

You can call `channel.config().setAutoRead(false)` when pending work hits a high watermark, then resume below a low watermark. Disabling `autoRead` does not discard frames already in the pipeline and does not free buffers held by queued tasks; hard admission checks remain mandatory. `Channel.isWritable()` reflects outbound write buffer pressure, **not** the business queue directly. When responses stall because a client stops reading, keep the in-flight budget occupied until the request actually terminates.

The same principles apply when TLS is in the pipeline: `SslHandler` decrypts bytes before passing them to application handlers; data handed to workers is plaintext `ByteBuf` after the frame decoder. Having TLS present does not alter `retain`/`release` rules across thread boundaries.

## 8. Properly testing ownership and finding leaks

### 8.1. Minimum test cases

| Case | Scenario | What to prove |
| --- | --- | --- |
| Normal execution | Worker accepted and returned response | No leak and no double release |
| Queue full | Pool rejects enqueue | Retained share from `retainedDuplicate()` is released in catch block |
| Worker throws error | Parser or business failure | `finally` releases; Channel closed/error reported appropriately |
| Client closes early | Channel inactive before callback | No response written to closed Channel; worker still releases |
| EventLoop shutdown | Cannot schedule callback | Ownership returned even if callback never runs |
| Queued task cancelled | Worker never runs | Dedicated cancel path releases exactly once |
| Multiple tasks on one Channel | Out-of-order completion | No cross-thread read/write on one `ByteBuf`; correlation/ordering handled |
| Large payloads | Frames near limit | Queue capacity and byte budgets are never exceeded |
| Retain then use after release | Deliberately simulated bug in test | Detects `IllegalReferenceCountException` or lifetime violation |

### 8.2. Using `EmbeddedChannel` within its proper scope

`EmbeddedChannel` is helpful for testing inbound handler reception and synchronous pipeline behavior, such as auto-release when `SimpleChannelInboundHandler` finishes. However, when running real workers via an executor, control enqueue/execute/release timing using a controllable executor or write integration tests; calling `writeInbound()` alone does not prove asynchronous tasks finished.

Small test example for auto-release semantics:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.embedded.EmbeddedChannel;

// Illustration inside a test method, not a server program.
ByteBuf input = Unpooled.buffer().writeByte(7);
EmbeddedChannel ch = new EmbeddedChannel(
        new SimpleChannelInboundHandler<ByteBuf>() {
            @Override
            protected void channelRead0(
                    ChannelHandlerContext ctx, ByteBuf msg) {
                if (msg.readUnsignedByte() != 7) {
                    throw new AssertionError("Unexpected byte");
                }
            }
        });
ch.writeInbound(input);
if (input.refCnt() != 0) {
    throw new AssertionError("Inbound ownership was not released");
}
ch.finishAndReleaseAll();
```

This example verifies only *one* synchronous case. For offloading, add tests where the executor throws `RejectedExecutionException`, verify reference counts after workers run `finally`, and confirm cancelled queued tasks release ownership. Do not run these tests during STEP 4; this is guidance for hands-on practice and subsequent QA.

### 8.3. Leak detector and operational evidence

In test/staging environments, set Netty's leak detection level appropriately via properties such as `io.netty.leakDetection.level=paranoid` to investigate tricky bugs, while monitoring direct memory, pending tasks, queue depth, and rejection counts. Deep tracking carries overhead, so do not leave it enabled everywhere by default in production.

When analyzing a leak, trace:

1. Every place calling `retain()`, `retainedDuplicate()`, or `retainedSlice()`.
2. Every exit path from there: worker success, exception, rejection, cancellation, timeout, Channel inactive, pool shutdown.
3. Objects keeping references over time: lambdas in queues, caches, contexts, pending `Promise`s, or callbacks.
4. Whether any path releases twice or keeps using a buffer after handing off ownership.
5. Retained data volume: buffer count and byte count, not merely `refCnt()` at one instant.

Using clear variable names (such as `ownedByWorker`, `retained`) and comments like "caller releases on rejection; worker releases in finally" speeds up code reviews. Never assume GC will reclaim pooled/direct memory on time when reference counting is misused.

## 9. Common bugs when handing off ByteBuf

| Symptom | Common cause | Fix |
| --- | --- | --- |
| `IllegalReferenceCountException: refCnt: 0` | Worker used `msg` after auto-release | Copy data or call `retainedDuplicate()` before handoff |
| Leak under high load | Queue holds retained buffers unboundedly | Bounded queue, byte limits, and release on reject |
| Leak on `shutdownNow()` | Queued tasks cancelled so `finally` never runs | Drain/cancel queued jobs with ownership cleanup |
| Mysterious data corruption | Multiple threads mutate shared underlying bytes | Copy or enforce read-only/thread confinement |
| `readerIndex` shifts unexpectedly | Sharing the same `ByteBuf` object across threads | Separate views/indices or transfer ownership cleanly |
| Double release | Both handler and worker return the same ownership share | Write an ownership ledger; each retain released once |
| No leak yet wrong requests | Data races or out-of-order response completion | Verify thread confinement and correlation IDs |
| EventLoop stalls | `CallerRunsPolicy` when pool full or blocking worker code in handler | Controlled abort/reject, offload in the right place |
| `ByteBuf` touched after `writeAndFlush` | Caller still accesses outbound message handed to Netty | Never access/release outbound after handoff |
| Missing response after socket close | Callback ran late on inactive Channel | Check active, skip send, keep cleanup in worker |

## 10. Practice exercises

### Exercise 1 — Ownership ledger analysis

With `SimpleChannelInboundHandler<ByteBuf>`, a handler calls `msg.retainedDuplicate()` then `executor.execute(task)`. Draw a table showing who owns each reference share after every step across three scenarios: enqueue succeeds, enqueue is rejected, and worker throws an exception. Point out every mandatory `release()` site.

### Exercise 2 — Choosing copy vs. retain

A server receives 256-byte or 2 MiB frames; workers only read them and call a library requiring `byte[]`. Compare copying straight into `byte[]` versus passing retained `ByteBuf` through the queue and copying in the worker, evaluating memory footprint, lifetime, queue size, timeouts, and leak risk. Propose an architecture fitting both payload sizes.

### Exercise 3 — Safe task cancellation

Design `OwnedJob` with states `QUEUED`, `RUNNING`, `DONE`, and `CANCELLED` so the controller only releases when the task is still queued. If the job has already started, the worker must return ownership. Specify the atomic state transition and test the race between cancel and run.

### Exercise 4 — Pipeline ownership handoff

With `ChannelInboundHandlerAdapter`, fix code that calls both `ctx.fireChannelRead(msg)` and `msg.release()`, so downstream receives a live reference. Then let the handler keep an independent copy to log metadata outside the callback and explain why matching releases are needed.

### Exercise 5 — Load and leak testing

Spin up 100 clients sending frames simultaneously to the demo server, lower queue capacity to 2 to trigger rejections; measure queue depth, direct memory, and `BUSY` responses. Verify every retained buffer is freed on both success and reject paths and that the server recovers after the burst.

**Key takeaway:** Handing a `ByteBuf` across a thread boundary is **handing over responsibility for lifetime and data access**. Copy when you need independent data; use `retainedDuplicate()` or an equivalent ownership protocol when keeping bytes past a callback; always release at the rightful owner, covering rejection, cancellation, and shutdown. In Netty, making that explicit enables safe business offloading without use-after-release, data races, or direct-memory leaks.

# Never Access a ByteBuf After Its Ownership Has Ended

> **Chapter: ByteBuf**  
> **Context:** Module `RUNTIME_NETWORK_ENGINE_NETTY` guides building asynchronous TCP/UDP clients and servers with Netty using `EventLoop`, `ChannelPipeline`, codecs, reference counting, backpressure, and TLS. This lesson focuses on the **`ByteBuf` ownership lifecycle**: when you may read/write a buffer, when you must hand it off, when you must `release()`, and why you must never access it after your ownership ends—even if `refCnt()` has not yet reached 0.

## 1. The Problem: Holding a Java Variable Does Not Mean You Still Own the Buffer

Suppose a handler allocates a `ByteBuf` to reply to a client:

~~~java
ByteBuf response = ctx.alloc().buffer();
response.writeBytes(new byte[] {1, 2, 3});
ctx.writeAndFlush(response);

// Wrong: response has already been handed off to the outbound pipeline.
int first = response.getUnsignedByte(0);
~~~

On the last line, the `response` variable still exists and Java allows calling methods on it. However, **logical ownership transferred to Netty** at `writeAndFlush(response)`. Netty may have already written and released the buffer, or another handler may be reading or transforming it. Consequently, that final call can throw `IllegalReferenceCountException`, read mutated bytes, or introduce a hard-to-reproduce race condition.

A similar bug occurs on the inbound side:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    backgroundPool.execute(() -> parse(msg)); // Wrong.
}
~~~

If the handler extends `SimpleChannelInboundHandler<ByteBuf>` with its default `autoRelease=true`, Netty releases the message after `channelRead0` returns. The pooled task may run **after** that point and touch an already-freed `ByteBuf`.

**Rule of this lesson:**

> Only access a `ByteBuf` while **you hold a valid reference claim**, understand who is permitted to mutate content/indices, and commit to returning that claim on time. Once you have handed off or released your final claim, never access the buffer via the old reference again.

This applies even if in a test environment it "happens to still read fine" because the reference count has not hit 0 yet or pooled memory has not yet been overwritten.

## 2. Distinguishing Two Concepts: Reference Count vs. Ownership

Netty's `ByteBuf` implements `ReferenceCounted`. Core methods:

- `refCnt()`: observes how many references currently keep the resource alive;
- `retain()` / `retain(int)`: increments the reference count;
- `release()` / `release(int)`: decrements the reference count; at 0, the resource is eligible to be freed or returned to the pool;
- `touch(...)`: attaches tracking hints for leak detection where applicable.

Yet **reference counting is the lifecycle enforcement mechanism**, whereas **ownership is the rule of who may use and who must clean up**. The two are related, not identical.

### 2.1. Four Common States

| Situation | May you still use the buffer? | Are you still responsible for `release`? |
|---|---|---|
| You just created a `ByteBuf` and have not handed it off | Yes, while holding a valid reference | Yes, unless ownership is transferred |
| You forwarded the buffer downstream via `ctx.fireChannelRead(msg)` | Do not use the old reference after handoff | Downstream / framework is responsible per contract |
| You sent the buffer via `ctx.writeAndFlush(buf)` | Do not use the handed-off reference | Outbound pipeline / transport owns the transferred claim |
| You created `retainedDuplicate()` for an independent claim | Can use **your own view**, without violating concurrency/shared-data rules | Yes: must release the retained view once |
| You called `release()` on your sole claim | No | Do not release again |
| `refCnt() > 0`, yet your claim was handed off | **No** | Do not release on behalf of the new owner |

**Rule:** `refCnt() > 0` only means *some* reference currently keeps the resource alive. It **does not restore ownership** to someone who already handed off the buffer. Moreover, if `refCnt() == 0`, never touch the buffer or try to salvage it with `retain()`; it is already too late.

### 2.2. Initial Reference Count

Most allocator-created `ByteBuf` instances start with `refCnt() == 1`:

~~~java
ByteBuf buf = Unpooled.buffer(8);
try {
    System.out.println(buf.refCnt()); // Usually 1.
    buf.writeInt(42);
} finally {
    buf.release();
}
// Do not subsequently call buf.readInt(), buf.capacity(), or buf.retain().
~~~

Lines after `finally` must never touch `buf`, even if the developer "just wants a debug read". For pooled/native resources, the memory may already be recycled; on other buffers, Netty may detect `refCnt == 0` and throw. **Never rely on a specific exception type as a security boundary**; the ownership contract must be right by design.

### 2.3. Ownership Is Not Java GC Memory Ownership

A `ByteBuf` wrapper object can still sit on the heap—referenced by a closure or collection—while its underlying storage has already been freed. Netty uses reference counting to reclaim resources before GC collects the Java wrapper.

Therefore:

~~~text
Having a Java variable pointing to ByteBuf  ≠  having authority to use ByteBuf
refCnt() > 0                               ≠  current code still holds ownership
No exception observed                      ≠  correct code
clear() or index reset                     ≠  release() resource
Channel closed                             ≠  every application-held queue is drained
~~~

## 3. Single-Claim Handoff Model: Create → Use → Transfer or Release

A practical mental model is treating each `ByteBuf` claim as a token **transferred at most once**. Every control-flow branch must route that claim to one of two destinations:

1. **Valid handoff** to the next handler, outbound pipeline, another task, or a component contracted to accept ownership;
2. **Release** if the current component finishes using it without handing it off.

~~~mermaid
flowchart TD
    A["Receive ByteBuf ownership"] --> B{"Need to use locally?"}
    B -->|Yes| C["Read/parse/transform within valid lifetime"]
    B -->|No| D["Forward or drop"]
    C --> E{"Where does result go?"}
    E -->|Handoff| F["fireChannelRead / writeAndFlush / ownership-taking queue"]
    E -->|No handoff| G["release own claim"]
    D -->|Forward| F
    D -->|Drop| G
    F --> H["Do not touch handed-off reference"]
    G --> I["Do not access after release"]
~~~

If you need both to hand off and to continue using data, **create an independent claim before handing off** via a retained view or data copy; never sneak reads on the same reference post-handoff.

### 3.1. Quick Decision Table

| What do you want to do? | Right approach |
|---|---|
| Parse synchronously in callback and discard message | Use in callback; rely on auto-release or manual release depending on handler |
| Pass message as-is to next inbound handler | `ctx.fireChannelRead(msg)` and do not release afterward |
| Drop message inside `ChannelInboundHandlerAdapter` | `ReferenceCountUtil.release(msg)` |
| Send a `ByteBuf` outbound | `ctx.writeAndFlush(buf)`; never access or release the handed-off buffer |
| Send an inbound `ByteBuf` outbound from `SimpleChannelInboundHandler` | `msg.retain()` or create a retained view/copy before writing because auto-release will run |
| Hand buffer off to a worker thread | Transfer explicit ownership or create a retained view/copy; worker releases in `finally` |
| Only need byte count for metrics after write | Read `readableBytes()` **before** write, store into an `int`/`long`, do not keep `ByteBuf` |
| Keep a slice after parent may release | `retainedSlice` / `readRetainedSlice` or `copy` and release on schedule |

**Boundary:** writing correct code requires knowing the exact contract of the API you extend. `SimpleChannelInboundHandler`, `ChannelInboundHandlerAdapter`, and `ByteToMessageDecoder` manage messages differently; you cannot blindly put `release()` everywhere.

## 4. SimpleChannelInboundHandler: Auto-Release at Callback End

`SimpleChannelInboundHandler<I>` is commonly used when a handler **consumes** a specific message type. By default `autoRelease=true`: once `channelRead0` completes for a matching message, Netty releases that message.

### 4.1. Right: Synchronous Processing Inside Callback

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class ReadOnlyHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {

        int length = msg.readableBytes();
        if (length < 4) {
            ctx.close();
            return; // auto-release still executes.
        }

        int command = msg.getInt(msg.readerIndex());

        // Keep only primitive copies of needed values.
        onCommand(command, length);
    }

    private void onCommand(int command, int length) {
        // Does not retain msg reference.
    }
}
~~~

Do not manually call `msg.release()` at the end of `channelRead0` because the handler auto-releases by default. Adding `msg.release()` causes the framework to release a **second time** on exit, triggering `IllegalReferenceCountException` or ownership corruption.

### 4.2. Wrong: Storing the Reference in a Field for Later Use

~~~java
public final class BrokenHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private ByteBuf lastMessage;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {

        lastMessage = msg; // Wrong without retain/copy and lifetime cleanup.
    }

    public int inspectLater() {
        return lastMessage.readableBytes(); // May be use-after-release.
    }
}
~~~

Storing a `ByteBuf` in a field, `Map`, queue, callback, lambda, or `CompletableFuture` **does not increment its reference count**. Holding a variable reference does not override the auto-release contract.

### 4.3. Right: Copy Payload to byte[] When Needed Outside Callback

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    int size = msg.readableBytes();

    if (size > 4096) {
        ctx.close();
        return;
    }

    byte[] safeCopy = new byte[size];
    msg.getBytes(msg.readerIndex(), safeCopy);

    // Only safeCopy travels to downstream processing.
    submitBusinessTask(safeCopy);
}
~~~

`getBytes(index, destination)` does not modify `readerIndex`. `safeCopy` is a Java array independent of `ByteBuf` storage; even after the handler auto-releases `msg`, subsequent tasks can safely read the array. Note that arrays themselves are mutable; across multiple threads, assign single ownership or use immutable data objects.

**The trade-off for simplicity is one copy.** For small/sensitive payloads and long-lived worker queues, copying is usually far less risky than pinning pooled/direct `ByteBuf` instances in queues.

### 4.4. What If You Disable autoRelease?

`SimpleChannelInboundHandler` has a constructor accepting `autoRelease=false`. Doing so makes you **solely responsible for releasing** the message on every path, or transferring ownership cleanly. Never disable auto-release just to "silence errors", as every early return or error branch becomes a leak hazard.

Pattern when genuinely owning input:

~~~java
public final class ManualReleaseHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    public ManualReleaseHandler() {
        super(false);
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {
        try {
            int length = msg.readableBytes();
            handleLength(length);
        } finally {
            msg.release();
        }
    }

    private void handleLength(int length) {
        // Does not keep msg.
    }
}
~~~

Use only when you fully understand your Netty version's constructor/contract and ensure `msg` is never forwarded along a released branch. In typical code, keeping default auto-release is simpler.

## 5. ChannelInboundHandlerAdapter: Managing Release Manually When Consuming

`ChannelInboundHandlerAdapter` does not auto-release messages in `channelRead` like `SimpleChannelInboundHandler`. You have three choices and must execute **exactly one** on every branch.

### 5.1. Consume and Release

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

public final class DropInvalidMessageHandler
        extends ChannelInboundHandlerAdapter {

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        try {
            validateAndCount(msg);
        } finally {
            ReferenceCountUtil.release(msg);
        }
    }

    private void validateAndCount(Object msg) {
        // Handles locally; never forwards msg to another handler.
    }
}
~~~

`ReferenceCountUtil.release(msg)` releases if `msg` implements `ReferenceCounted`; for non-reference-counted types, it safely no-ops without hard-casting to `ByteBuf`.

### 5.2. Forward Without Releasing

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg); // Ownership transfers downstream.
    // Do not call ReferenceCountUtil.release(msg) here.
}
~~~

Here the handler **forwards**, rather than consumes. Never wrap `fireChannelRead(msg)` in an unconditional `finally { release(msg); }`: you would free a buffer already transferred downstream.

### 5.3. Mid-Way Errors: Distinguish Before vs. After Handoff

A handler may validate first and forward only if valid:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (!isValid(msg)) {
        ReferenceCountUtil.release(msg);
        ctx.close();
        return;
    }

    ctx.fireChannelRead(msg); // Ownership transferred; do not touch msg again.
}
~~~

`isValid` is an application helper. Complex code might throw **before** forwarding or submitting an async task; ensure un-transferred branches release properly. Once forwarded, **never catch and release again** if a downstream handler throws after ownership transferred. You can track a boolean flag for "handed off", provided it sits at the true boundary rather than guessing from exception types.

### 5.4. Outbound Has Its Own Ownership Boundary

An inbound handler can call `ctx.writeAndFlush(...)` to send responses. **Inbound message ownership** and **outbound message ownership** are separate. If the exact same `ByteBuf` moves from inbound to outbound, respect the inbound handler's auto-release or retain rules before writing.

## 6. Forwarding Down Pipeline: Never Touch Object After fireChannelRead

Suppose a server has two handlers:

~~~text
HEAD → Decoder → Validator → Business → TAIL
~~~

`Validator` receives `ByteBuf`, checks validity, and calls `ctx.fireChannelRead(msg)`. From that moment, `Business` owns processing or releasing it.

Wrong code:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);

    // Wrong: downstream may have already released the message.
    int size = ((ByteBuf) msg).readableBytes();
    metrics.add(size);
}
~~~

Right code:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    int size = ((ByteBuf) msg).readableBytes();
    ctx.fireChannelRead(msg);

    // Uses only the integer captured prior to handoff.
    metrics.add(size);
}
~~~

`metrics` is an application accumulator. This is a crisp **ownership** lesson: correct code never depends on whether downstream releases synchronously or asynchronously.

If an audit copy is needed for later processing, copy or create a retained view **before** forwarding, and clean up the audit claim separately.

### 6.1. @Sharable Does Not Make a ByteBuf Safe to Share

A `@Sharable` handler can be attached to multiple Channels, yet that **does not make `ByteBuf` immutable or thread-safe**. Never store client A's inbound buffer in a shared field read by client B's callback. Parser state, cursors, and reference ownership remain scoped per Channel/message.

## 7. Outbound: After writeAndFlush, Ownership Has Already Transferred

Here is the single biggest write-side bug:

~~~java
ByteBuf response = ctx.alloc().buffer(4);
response.writeInt(123);

ChannelFuture future = ctx.writeAndFlush(response);

// Wrong even if future has not yet completed:
response.setInt(0, 456);
response.release();
~~~

**Immediately upon calling `writeAndFlush(response)`, code must treat `response` as handed off.** Never mutate contents, alter `readerIndex`/`writerIndex`, release on Netty's behalf, or reuse the old reference for anything else.

### 7.1. Right: Capture Metrics Before Handoff

~~~java
ByteBuf response = ctx.alloc().buffer();
response.writeInt(123);
response.writeBytes(payload);

int bytesSubmitted = response.readableBytes();

ctx.writeAndFlush(response).addListener(done -> {
    if (done.isSuccess()) {
        recordWrite(bytesSubmitted);
    } else {
        recordWriteFailure(done.cause(), bytesSubmitted);
    }
});
~~~

`recordWrite`/`recordWriteFailure` are application helpers. The listener uses the primitive `bytesSubmitted`, **never touching `response` again**. A successful future means Netty finished the write per its contract, **not** that the remote application read and processed the frame.

### 7.2. Right: Create Independent Data If Bytes Are Needed Post-Write

~~~java
ByteBuf response = ctx.alloc().buffer(payload.length);
response.writeBytes(payload);

// Create independent data prior to ownership transfer.
byte[] auditCopy = new byte[response.readableBytes()];
response.getBytes(response.readerIndex(), auditCopy);

ctx.writeAndFlush(response).addListener(future -> {
    auditResult(future.isSuccess(), auditCopy);
});
~~~

If auditing only needs a digest or byte count, computing that **small value** prior to writing beats retaining the full payload. Never log secrets, tokens, or TLS plaintext, which creates information-leak risks.

### 7.3. Right When Retaining an Independent Reference Claim

~~~java
ByteBuf response = ctx.alloc().buffer();
response.writeBytes(payload);

// Retained view holds its own reference claim and indices,
// yet still shares backing data with response.
ByteBuf retained = response.retainedDuplicate();

try {
    ChannelFuture write = ctx.writeAndFlush(response);

    write.addListener(done -> {
        try {
            // Only read retained when backing bytes are not mutated concurrently.
            recordWrite(done.isSuccess(), retained.readableBytes());
        } finally {
            retained.release();
        }
    });
} catch (Throwable beforeHandoff) {
    // If the call throws synchronously before accepting handoff,
    // determine actual framework contract/ownership before cleanup.
    // Never blindly release a message already accepted.
    retained.release();
    throw beforeHandoff;
}
~~~

In practice, when only byte count is needed, save an `int` before writing instead of retaining a view for the listener. This snippet illustrates holding a **separate retained claim**. Synchronous exception paths must align with the framework's contract; never assume from a generic `Throwable` that Netty definitely did not take outbound ownership.

**Shared-data warning:** `retainedDuplicate()` does not copy bytes. If an outbound encoder or another thread mutates the backing memory while the listener reads, a valid reference count **alone is not enough** to ensure accurate reads. For concurrent safety, use `copy()` or extract an immutable snapshot.

### 7.4. Never Double-Release When Write Fails

A `ChannelFuture` reporting write failure does not mean the caller regains ownership of the handed-off buffer. The outbound pipeline/Netty handles releasing the message per contract. Therefore:

~~~java
ByteBuf buf = makeResponse();

ctx.writeAndFlush(buf).addListener(future -> {
    if (!future.isSuccess()) {
        // Wrong: buf.release();  // May double-release.
        future.channel().close();
    }
});
~~~

The right action is handling the **Future outcome**, metrics, and Channel lifecycle—never touching the handed-off buffer. If the application maintains its own un-submitted queue, it must release buffers **still sitting in its own queue**.

## 8. SimpleChannelInboundHandler Forwarding ByteBuf Outbound

A subtle scenario: a handler extends `SimpleChannelInboundHandler<ByteBuf>` and wants to echo the exact received bytes.

**Wrong:**

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    ctx.writeAndFlush(msg);
    // After callback, SimpleChannelInboundHandler auto-releases msg.
    // Outbound may still need it: use-after-release / double-release.
}
~~~

**Right when genuinely sending the same data:**

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    ctx.writeAndFlush(msg.retain())
       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

    // One claim returned by auto-release, one claim handed outbound.
    // Do not release msg manually again.
}
~~~

`msg.retain()` increments the reference count so outbound holds its own claim after auto-release drops the inbound claim. Still, this is the **same `ByteBuf`**, potentially sharing indices; code after writing must not touch the handed-off reference.

To preserve independent read/write positions across both sides, consider:

~~~java
ByteBuf outboundView = msg.retainedDuplicate();
ctx.writeAndFlush(outboundView)
   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
~~~

Never call `outboundView.release()` after writing, since that view's claim was transferred. Auto-release still reclaims `msg`'s inbound claim. To guarantee data cannot be altered by another party, use `copy()` and hand off the copy with independent ownership.

**Especially with codecs:** if inbound `msg` is part of a cumulation buffer or packet content, check the message type's contract. Never assume the same raw `ByteBuf` written unchanged matches outbound pipeline framing/TLS expectations.

## 9. slice, readSlice, duplicate: Views Do Not Grant Extra Lifetime

Netty can create shared-memory views:

| API | Shares backing data? | View read/write indices | Auto-increments reference count? | Ownership consequence |
|---|---|---|---|---|
| `slice(index, length)` | Yes | Relative to slice | No | Parent's final release can invalidate view |
| `readSlice(length)` | Yes | Separate view; advances source reader | No | Do not pass out past source release without retaining |
| `duplicate()` | Yes | Independent view indices | No | Creates no new lifetime |
| `retainedSlice(index, length)` | Yes | Separate view | Yes | Must release the retained claim |
| `readRetainedSlice(length)` | Yes | Separate view; advances source reader | Yes | Must release the retained claim |
| `retainedDuplicate()` | Yes | Separate view | Yes | Must release the retained claim |
| `copy()` | No | New independent buffer | Not a shared retain; creates distinct buffer | Must release copied buffer when done |

### 9.1. Wrong: Keeping readSlice After Source Message Auto-Releases

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    ByteBuf header = msg.readSlice(4);
    saveForLater(header); // Wrong if used after callback.
}
~~~

`readSlice(4)` shares memory with `msg` yet **does not increment `refCnt`**. Once the callback ends and `msg` auto-releases, `header`'s backing memory may become invalid.

### 9.2. Right: readRetainedSlice When Longer Lifetime Is Needed

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    if (msg.readableBytes() < 4) {
        ctx.close();
        return;
    }

    ByteBuf header = msg.readRetainedSlice(4);

    try {
        // Receiving component owns header and must release when done.
        submitOwnedHeader(header);
    } catch (RejectedExecutionException rejected) {
        header.release(); // Handoff failed → we must release.
        ctx.close();
    }
}
~~~

Here `submitOwnedHeader` is an application API that must define an unambiguous contract: **returning normally means it took ownership**, whereas rejecting before acceptance leaves cleanup to the caller. If an API could both take ownership and throw, redesign the handoff protocol—never rely on a broad `catch` to guess.

### 9.3. retained Is Not copy

Consider:

~~~java
ByteBuf parent = Unpooled.buffer(8);
parent.writeInt(0x01020304);

ByteBuf child = parent.retainedSlice(0, 4);
~~~

`child` and `parent` observe the same backing bytes. `child` holds a valid reference even after `parent` releases **its parent claim**, yet if another owner overwrites the backing bytes, `child` observes those mutations too.

Watch **thread safety**:

- `retain()` guarantees reference lifetime, **not** concurrent reads/writes of `readerIndex`, `writerIndex`, or content;
- `retainedDuplicate()` has separate indices yet still shares backing bytes;
- Never read/write the same mutable memory across threads without synchronization rules;
- To hand immutable data to long-running workers, copy into `byte[]`, an immutable object, or `ByteBuf.copy()` with exclusive ownership.

## 10. Handing Off to Worker Threads: Both Lifetime and Concurrency Must Be Right

When offloading blocking/CPU-heavy work to an executor, two **independent** problems arise:

1. **Lifetime:** the `ByteBuf` must stay alive long enough and be released by the right owner.
2. **Concurrency:** across multiple threads, prevent concurrent mutation of shared cursors/contents or transfer exclusive ownership to a single worker.

### 10.1. Pattern A — Copy Before Offloading

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    int size = msg.readableBytes();

    if (size > MAX_MESSAGE_SIZE) {
        ctx.close();
        return;
    }

    byte[] snapshot = new byte[size];
    msg.getBytes(msg.readerIndex(), snapshot);

    Channel ch = ctx.channel();

    try {
        businessPool.execute(() -> {
            String response = doWork(snapshot);

            try {
                ch.eventLoop().execute(() -> {
                    if (ch.isActive()) {
                        ch.writeAndFlush(response + "\n");
                    }
                });
            } catch (RejectedExecutionException stopping) {
                // Loop shutting down; drop response, update metrics.
            }
        });
    } catch (RejectedExecutionException overloaded) {
        ctx.close(); // Can apply a finer rejection policy.
    }
}
~~~

`MAX_MESSAGE_SIZE`, `businessPool`, and `doWork` are application components. Because the worker holds only `byte[] snapshot`, `SimpleChannelInboundHandler` auto-releasing `msg` never causes the worker to read a freed buffer.

Ensure bounded queues, timeouts, and error handling for `doWork`. If the protocol requires ordered responses, offloading multiple requests needs sequence/correlation IDs because workers can finish out of TCP arrival order.

### 10.2. Pattern B — Retain and Transfer Exclusive Ownership to Worker

When avoiding copies (e.g., large frames and fast workers), you can hand off a **retained view**:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    ByteBuf ownedByWorker = msg.retainedDuplicate();

    try {
        businessPool.execute(() -> {
            try {
                // Worker is the sole owner of this view.
                parseReadonly(ownedByWorker);
            } finally {
                ownedByWorker.release();
            }
        });
        // After execute succeeds, never touch ownedByWorker in handler.
    } catch (RejectedExecutionException overloaded) {
        // Worker did not accept task; handler reclaims view.
        ownedByWorker.release();
        ctx.close();
    }
}
~~~

Conditions for Pattern B to be correct:

- `businessPool` must uphold a clear contract: `execute` returning normally means the task was accepted and will run **or be cancelled with cleanup**. Shutdown methods like `shutdownNow()` can return unstarted tasks; the application must release buffers held by cancelled tasks.
- The worker only reads or exclusively owns the view for its permitted duration; never let the EventLoop callback and worker mutate backing data concurrently.
- `parseReadonly` must not retain references past task completion.
- The view is released inside `finally` on both success and error paths.
- If enqueueing is rejected, the handler immediately releases the view claim.
- Input `msg` continues to be auto-released by `SimpleChannelInboundHandler` after the callback; the worker holds a separate claim via `retainedDuplicate()`.

### 10.3. Pattern B Requires Care Around Task Cancellation

A queued task removed before starting (cancel/shutdown) **never runs its `finally` block**. Therefore, in multi-connection systems, wrap buffers in a task object with idempotent cleanup, or simply copy into application data when queue/cancellation handling is hard to enforce.

Never argue "I retained it so it cannot leak": `retain()` **creates an additional obligation to release**, and that obligation persists even when a task never runs.

## 11. Complete Java Example: Server Copying Inbound Before Offload

This example uses Netty 4.1.x and Java 11+, listens on `127.0.0.1:9000`, receives TCP lines up to 4096 bytes, and generates responses in a bounded-queue pool. Each line is **copied into a `byte[]` inside the callback**, so the worker never holds a `ByteBuf` past callback lifetime.

This is a clean choice for learning ownership: a dedicated copy exists and no reference-counted buffer crosses the I/O thread → worker pool boundary.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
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
import io.netty.handler.codec.string.StringEncoder;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class SafeByteBufOwnershipServer {
    private static final int MAX_LINE_BYTES = 4096;

    private static final ThreadPoolExecutor BUSINESS =
        new ThreadPoolExecutor(
            2, 2,
            0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(128),
            new ThreadPoolExecutor.AbortPolicy()
        );

    private static final ChannelGroup CLIENTS =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

    private static final class SafeInboundHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            CLIENTS.add(ctx.channel());
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf msg) {

            // This ByteBuf belongs only to the current inbound callback.
            // Once callback returns, auto-release runs.
            int size = msg.readableBytes();
            byte[] snapshot = new byte[size];
            msg.getBytes(msg.readerIndex(), snapshot);

            Channel channel = ctx.channel();

            try {
                BUSINESS.execute(() -> {
                    // Operate on the copy; never retain msg.
                    String request = new String(
                        snapshot, StandardCharsets.UTF_8
                    );
                    String response =
                        request.toUpperCase(Locale.ROOT) + "\n";

                    try {
                        channel.eventLoop().execute(() -> {
                            if (!channel.isActive()) {
                                return; // Client already disconnected.
                            }

                            channel.writeAndFlush(response)
                                .addListener(
                                    ChannelFutureListener.CLOSE_ON_FAILURE
                                );
                        });
                    } catch (RejectedExecutionException stopping) {
                        // EventLoop no longer accepting tasks; drop response.
                    }
                });
            } catch (RejectedExecutionException overloaded) {
                // Could reply busy per protocol; demo closes child.
                channel.close();
            }
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable error) {
            // Production: controlled metrics/logging.
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);
        Channel listener = null;

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(MAX_LINE_BYTES))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("inbound",
                                new SafeInboundHandler());
                    }
                });

            listener = bootstrap.bind("127.0.0.1", 9000)
                .sync().channel();

            System.out.println("Listening: " + listener.localAddress());
            listener.closeFuture().sync();
        } finally {
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }

            CLIENTS.close().awaitUninterruptibly();

            BUSINESS.shutdown();
            // Demo: await pool on main thread; production needs deadline.
            if (!BUSINESS.awaitTermination(5, TimeUnit.SECONDS)) {
                BUSINESS.shutdownNow();
            }

            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### 11.1. Why Does This Example Avoid Use-After-Release?

1. `LineBasedFrameDecoder` produces a `ByteBuf` for each complete line; the inbound handler receives it.
2. `SimpleChannelInboundHandler<ByteBuf>` **auto-releases** the inbound message when the callback ends.
3. Prior to that, the code calls `msg.getBytes(...)` to build an independent `byte[] snapshot`.
4. The worker pool processes only `snapshot`, holding no `msg` reference.
5. The worker's response is a `String`; the EventLoop callback calls `channel.writeAndFlush(response)` and never mutates the `String`.
6. `StringEncoder` converts the `String` into an outbound `ByteBuf`, and Netty manages ownership along the write path.

Thus, the worker does not depend on the inbound buffer's reference count. This example avoids buffer ownership errors, though it does **not** guarantee response ordering when tasks complete at different speeds or idempotent database transactions.

### 11.2. Cleanup, Timeouts, and Limits

- The pool has a queue of at most 128 pending tasks. When full, `RejectedExecutionException` triggers closing the child Channel (demo policy).
- When a client disconnects, late responses are skipped via `channel.isActive()`. If a single Channel multiplexes multiple **business sessions**, check session/request identity, not just `isActive`.
- On shutdown, the demo closes children first before stopping the pool and EventLoopGroups. A production server needs **bounded draining** and an unstarted-task policy.
- `shutdownNow()` attempts to stop/discard unstarted tasks; because the example uses Java array snapshots, unstarted tasks leak no reference-counted buffers. If tasks hold retained `ByteBuf`s, actively release buffers in cancelled tasks.
- `awaitTermination` runs on `main`, never inside an I/O EventLoop; never wait synchronously in handlers.
- Real deployments may also need TLS, authentication, backpressure, timeouts, memory quotas, and metrics; this lesson focuses on ownership.

### 11.3. Why Not Have the Worker Allocate a ByteBuf and Keep Holding It?

If a worker creates a `ByteBuf` and calls `channel.writeAndFlush(buf)`, buffer ownership transfers to the outbound pipeline at write time. Worker code **must not mutate, read, or release** that buffer after handoff. Returning a `String` keeps learners focused on inbound use-after-release.

## 12. DatagramPacket, ByteBufHolder, and Buffers "Hidden Inside Messages"

In UDP, handlers usually receive a `DatagramPacket` rather than a bare `ByteBuf`. `DatagramPacket` is a `ByteBufHolder`, wrapping a `content()` `ByteBuf` that participates in reference counting.

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, DatagramPacket packet) {

    ByteBuf content = packet.content();
    byte[] bytes = new byte[content.readableBytes()];
    content.getBytes(content.readerIndex(), bytes);

    InetSocketAddress sender = packet.sender();
    queueImmutableDatagram(sender, bytes);
}
~~~

This snippet assumes the handler extends `SimpleChannelInboundHandler<DatagramPacket>` with default auto-release; import `DatagramPacket` and `InetSocketAddress`. Never push `packet` or `packet.content()` directly onto a queue for post-callback use, because auto-releasing the holder frees the content.

### 12.1. Retaining DatagramPacket When Forwarding Is Needed

If you need to forward the entire packet to another handler:

- In `ChannelInboundHandlerAdapter`, call `ctx.fireChannelRead(packet)` and do not release after forwarding.
- In `SimpleChannelInboundHandler<DatagramPacket>`, if passing the packet itself outside the callback, retain dedicated ownership (e.g., `retain()`/`retainedDuplicate()` where API fits), and the recipient must release it.
- When replying over UDP, allocate a fresh outbound `DatagramPacket` with application-owned content and hand it to `writeAndFlush`; never release the outbound buffer right after writing.

`ByteBufHolder` also appears in HTTP/WebSocket messages and custom codecs. **Never ignore reference counting just because a message's static type is not `ByteBuf`.**

### 12.2. TCP Decoders and TLS Also Have Ownership Rules

`ByteToMessageDecoder` normally manages cumulation and input fragments itself. When a decoder creates a frame via `readRetainedSlice(...)` and calls `out.add(frame)`, frame ownership transfers downstream; the decoder does not release emitted frames itself.

`SslHandler` manages buffers for encryption/decryption and handshakes per its handler contract; applications must never manipulate reference counts of those internal buffers. When writing custom TLS/codec handlers, know precisely which objects you created and which the framework manages.

## 13. Exception, Cancellation, and Shutdown Paths That Commonly Leak

Memory bugs do not only happen on the happy path:

| Situation | Mistake | Right cleanup contract |
|---|---|---|
| Worker queue rejects retained buffer | Ignoring enqueue failure | Caller releases un-transferred claim |
| Worker runs and `parse` throws | Missing `finally` | Worker releases its claim in `finally` |
| Worker task cancelled before starting | Assuming task `finally` will run | Owner tracking cancelled tasks must release |
| Channel closes before Future finishes | Callback reads already-written `ByteBuf` | Capture metadata / retain separately before handoff; never use old reference |
| Outbound handler drops message | Neither releasing nor failing promise | `ReferenceCountUtil.release(msg)` + `promise.tryFailure(...)` |
| Outbound handler forwards message | Releasing in `finally` | Never release claim transferred via `ctx.write` |
| Decoder emits frame via retained slice | Both `out.add(frame)` and `frame.release()` | Downstream receives claim and releases later |
| Decoder errors before handoff | Forgetting to release self-allocated buffer | Release buffers still owned by decoder |
| Client reconnects | Old registry retains buffer/session | Remove per-Channel state cleanly, release once |
| Server shuts down | Only closing listener | Drain/close children, queues, timers, executors, and owned resources |

### 13.1. Never Rely on try/finally Mechanically

Wrong:

~~~java
ByteBuf buf = ctx.alloc().buffer();
try {
    prepare(buf);
    ctx.writeAndFlush(buf);
} finally {
    buf.release(); // May double-release after handoff.
}
~~~

Right—separate the two phases:

~~~java
ByteBuf buf = ctx.alloc().buffer();
boolean handedOff = false;

try {
    prepare(buf); // May throw while caller still owns buffer.
    ctx.writeAndFlush(buf);
    handedOff = true;
} finally {
    if (!handedOff) {
        // Release only when certain ownership was not transferred.
        // If an API can throw after taking ownership, follow the
        // API contract rather than guessing from exceptions.
        buf.release();
    }
}
~~~

This pattern **illustrates ownership transfer**; whether `handedOff` is accurate depends on whether the invoked API guarantees a crisp ownership boundary. If an API might both accept ownership and throw synchronously, wrap it with an explicit accept/reject interface or redesign instead of releasing by guesswork.

### 13.2. Be Careful With Rejected Handler Chains

A custom outbound handler may reject writes due to a quota:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx,
        Object msg,
        ChannelPromise promise) {

    if (tooManyPendingBytes(msg)) {
        ReferenceCountUtil.release(msg);
        promise.tryFailure(
            new IllegalStateException("Outbound quota exceeded")
        );
        return;
    }

    ctx.write(msg, promise);
}
~~~

On the reject branch, the handler holds `msg` and must release it. On the forward branch, it transferred ownership to the next handler; do not release again. Never call `setSuccess` before the transport finishes writing.

## 14. Testing Use-After-Release and Ownership with EmbeddedChannel

`EmbeddedChannel` runs handlers/pipelines in a simulated environment to verify releases and reference counts without opening TCP sockets. Examples below use JUnit 5 and Netty 4.1.x.

### 14.1. Test 1 — Auto-Release After channelRead0

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

final class AutoReleaseTest {
    @Test
    void simpleInboundHandlerReleasesConsumedBuffer() {
        AtomicInteger observedBytes = new AtomicInteger();

        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    observedBytes.set(msg.readableBytes());
                    // Does not keep ByteBuf past callback.
                }
            }
        );

        ByteBuf input =
            Unpooled.wrappedBuffer(new byte[] {1, 2, 3, 4});

        try {
            channel.writeInbound(input);

            assertEquals(4, observedBytes.get());
            assertEquals(0, input.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

The test shows the handler consumes the inbound message and `autoRelease` frees the reference. That does not mean you should attempt `input.readByte()` after asserting `refCnt == 0`.

### 14.2. Test 2 — Retained View Survives Source Release

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class RetainedViewTest {
    @Test
    void retainedSliceOwnsAnAdditionalReference() {
        ByteBuf original =
            Unpooled.wrappedBuffer(new byte[] {10, 20, 30, 40});

        ByteBuf view = original.retainedSlice(1, 2);

        assertEquals(2, original.refCnt());

        // Drop original's claim; view still holds one claim.
        original.release();

        try {
            assertEquals(1, view.refCnt());
            assertEquals(2, view.readableBytes());
            assertEquals(20, view.readUnsignedByte());
            assertEquals(30, view.readUnsignedByte());
        } finally {
            view.release();
        }

        assertEquals(0, view.refCnt());

        // DO NOT touch view or original after release.
    }
}
~~~

The shared reference count starts at 1, becomes 2 after `retainedSlice`, drops to 1 when `original` releases, and hits 0 after `view` releases. The test illustrates **lifetime**, never encouraging accessing `original` after releasing its claim.

### 14.3. Test 3 — Handler Retains an Independent Claim Past Callback

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class RetainAcrossCallbackTest {
    static final class CapturingHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        ByteBuf retained;

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf msg) {
            retained = msg.retainedDuplicate();
        }
    }

    @Test
    void separatelyRetainedViewSurvivesAutoRelease() {
        CapturingHandler handler = new CapturingHandler();
        EmbeddedChannel channel = new EmbeddedChannel(handler);

        ByteBuf input =
            Unpooled.wrappedBuffer(new byte[] {7, 8, 9});

        try {
            channel.writeInbound(input);

            // Auto-release drops one claim; handler holds the remaining one.
            assertEquals(1, handler.retained.refCnt());
            assertEquals(7, handler.retained.readUnsignedByte());
            assertEquals(8, handler.retained.readUnsignedByte());
            assertEquals(9, handler.retained.readUnsignedByte());
        } finally {
            if (handler.retained != null) {
                handler.retained.release();
                handler.retained = null;
            }
            channel.finishAndReleaseAll();
        }

        assertEquals(0, input.refCnt());
    }
}
~~~

In production code, never store retained buffers in a handler field shared across Channels; use per-Channel state or tasks with explicit ownership/cancel policies. This test checks only view lifetimes. If a field retains buffers across multiple reads, release the prior view before replacing it or use a dedicated queue/owner.

### 14.4. Test 4 — Outbound Buffer Does Not Belong to Caller

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class OutboundOwnershipTest {
    @Test
    void testOwnsBufferOnlyAfterReadingOutboundQueue() {
        EmbeddedChannel channel = new EmbeddedChannel();

        try {
            ByteBuf source =
                Unpooled.wrappedBuffer(new byte[] {4, 5, 6});

            channel.writeOutbound(source);

            // Do not touch source after handoff.
            ByteBuf received = channel.readOutbound();

            try {
                // readOutbound transfers buffer from queue to test.
                assertNotNull(received);
                assertEquals(3, received.readableBytes());
                assertEquals(4, received.readUnsignedByte());
            } finally {
                if (received != null) {
                    received.release();
                }
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

`EmbeddedChannel` may keep the exact original object in its outbound queue. When `readOutbound()` returns it, the test **receives ownership** of that object—establishing the new boundary where reading and releasing are allowed. Two variables referencing the same object never permit touching it at arbitrary times.

### 14.5. Failure Tests Must Not Become Production Contracts

You can write tests expecting `IllegalReferenceCountException` after `release()` to illustrate Netty catching bad reference counts on a given implementation. Yet **never design production code relying on that exception always firing**: certain operations do not check `refCnt` at every step, and pooled memory may simply be reused. Primary test assertions should validate release counts, ownership, and message outputs prior to release.

## 15. Distinguishing Use-After-Release From Related Bugs

| Symptom | Possible cause | Investigation path |
|---|---|---|
| `IllegalReferenceCountException: refCnt: 0` | Access after release or over-releasing | Inspect auto-release, forward, `writeAndFlush`, and duplicate paths |
| `refCnt()` never reaches 0 after work finishes | Leak from retained buffer missing release | Audit every `retain()/retained*()` and cancel/shutdown paths |
| Payload occasionally mutates | Two owners mutating shared content or pooled memory reuse | Check `slice/duplicate`, thread ownership, release timing |
| Worker reads wrong data under load | Offloaded `msg` auto-released after callback | Copy payload or retain + release in worker |
| Writing response sends client corrupt frame | Mutated `ByteBuf` after `writeAndFlush` | Build immutable payload before handoff |
| Memory keeps growing after Channel closes | Custom queue/task/timer still holds `ByteBuf` | Audit pending tasks/queues, owner cleanup |
| Handler works sometimes, crashes other times | Ownership or `refCnt` race | Write concurrency tests, trace ownership handoffs |
| Bugs appear after adding a new codec | New handler released forwarded input or forgot to retain | Check `MessageTo*Encoder/Decoder` contracts |
| Only reproduces on direct/pooled buffers | Shorter lifetime or memory reuse exposes bug | Run leak detection and ownership tests |
| Auto-release drops `refCnt` to 0 prematurely | Kept message past callback without own claim | Use `retainedDuplicate`, `copy`, or data snapshot |

### 15.1. Use Leak Detector to Spot Leaks, Not to Substitute for Ownership

Netty provides `ResourceLeakDetector`. In development/test environments, raise the detection level (e.g., `ADVANCED` or `PARANOID` within acceptable overhead). Higher levels consume more CPU and memory; never leave expensive levels on in high-load production without measuring impact.

You can configure via API:

~~~java
ResourceLeakDetector.setLevel(
    ResourceLeakDetector.Level.ADVANCED
);
~~~

Import `io.netty.util.ResourceLeakDetector`. Set at startup before workloads allocate many buffers. You do not need this everywhere; combine leak detection with unit/integration tests and direct memory metrics.

**Limitation:** the leak detector helps locate **unreleased** memory, yet does not guarantee detecting every **access after losing ownership** while `refCnt` remains positive. Ownership is a design discipline enforced through code reviews and testing, not just leak warnings.

### 15.2. Never Use safeRelease to Mask Bugs

`ReferenceCountUtil.safeRelease(...)` can be helpful in defensive cleanup paths because it suppresses/logs release errors, yet it **never replaces** knowing who holds ownership. If code needs `safeRelease` everywhere just to "avoid crashing", its ownership contracts are broken.

### 15.3. Observe Without Retaining Data Too Long

Measure:

- Pending requests/frames and per-Channel queue depth;
- Application-managed `ByteBuf` counts or queued bytes;
- Async tasks accepted, rejected, and cancelled;
- Error counts: `IllegalReferenceCountException`, decoder errors, write failures;
- Direct memory usage, allocator pressure, pending outbound bytes;
- Retained buffer hold durations and cleanup-path ratios.

Never log sensitive payloads just to debug `refCnt`. If ownership tracing is needed, log lightweight **ownership events** (create, retain, handoff, release) with minimal metadata; avoid blocking logging I/O on the EventLoop.

## 16. Code Review Checklist: Pinpointing the Responsible Owner

A reviewer can trace each ownership transition:

| Point in code | Question to answer |
|---|---|
| `ctx.alloc().buffer(...)` | Who releases if the method fails before writing? |
| `channelRead0(ctx,msg)` | Does the handler auto-release? Is `msg` retained past callback? |
| `ctx.fireChannelRead(msg)` | Does any code touch `msg` after forwarding? |
| `ctx.writeAndFlush(buf)` | Is `buf.release()`, mutation, or metadata read called post-handoff? |
| `msg.retain()` / `retainedDuplicate()` | Who owns the new claim and where is it released, including on cancel? |
| `slice/readSlice/duplicate` | Does the view hold its own lifetime? Could parent release first? |
| `businessPool.execute(task)` | Released on rejection? What about unstarted tasks on shutdown? |
| `channelInactive` | Are queues/timers/retained buffers cleaned up idempotently? |
| `ByteToMessageDecoder.out.add(frame)` | Does the decoder avoid releasing an emitted frame itself? |
| `DatagramPacket.content()` | Is `content()` retained after packet auto-releases? |
| Custom outbound handler | On drop, does it fail the promise and release the message? |
| Multi-threaded operations | Is data ownership clear with zero concurrent shared mutation? |

From this, establish team coding conventions:

1. **Whoever creates or receives a claim must release it, unless ownership transfers cleanly.**
2. **Once handed off, treat the old reference as unusable.**
3. **To keep data, create a new claim prior to handoff; to isolate data, copy.**
4. **Every error, timeout, cancel, disconnect, and shutdown path must include cleanup.**
5. **Never use `refCnt() > 0` to justify violating ownership.**

## 17. Practice Exercises

### Exercise 1 — Identify Who Releases

For each scenario, record **before owner**, **after owner**, and **who releases**:

1. `Unpooled.buffer()` used internally in a method and discarded before returning.
2. `ctx.fireChannelRead(msg)` from `ChannelInboundHandlerAdapter`.
3. `ctx.writeAndFlush(buf)` after the application builds a buffer.
4. `msg.retainedDuplicate()` before dispatching the view to a worker.
5. `SimpleChannelInboundHandler<ByteBuf>` finishing `channelRead0`.
6. `DatagramPacket` received inside an auto-releasing handler.
7. `EmbeddedChannel.readOutbound()` returning a buffer to a test.

### Exercise 2 — Fix Post-Release Callback Access

Given:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    pool.execute(() -> {
        int command = msg.readInt();
        process(command);
    });
}
~~~

Fix this in two ways: (a) read/copy primitive values before offloading, (b) create a retained view and release inside the task. Describe how rejections and shutdown task cancellations are handled.

### Exercise 3 — Spot the Double-Release Bug

Given:

~~~java
ByteBuf buf = ctx.alloc().buffer();
try {
    buf.writeBytes(payload);
    ctx.writeAndFlush(buf);
} finally {
    buf.release();
}
~~~

Explain why `finally` is not always right. Redesign with an auditable ownership boundary and write a test verifying the buffer is not double-released.

### Exercise 4 — RetainedSlice and Data Independence

A parent buffer holds `[10, 20, 30, 40]`. Take `slice(1, 2)`, `retainedSlice(1, 2)`, and `copy(1, 2)`. Compare:

- Changing the view's `readerIndex`;
- Releasing the parent's claim;
- Another owner mutating the parent's second byte;
- Release responsibility for each object.

Explain why `retainedSlice` prevents premature release yet does not produce immutable content.

### Exercise 5 — Echoing Inbound ByteBuf

A `SimpleChannelInboundHandler<ByteBuf>` wants to write the exact input back to the socket. Write the right version using `msg.retain()` or `msg.retainedDuplicate()`; explain why `ctx.writeAndFlush(msg)` without retaining can break under auto-release.

### Exercise 6 — UDP Packet Holder

A handler receives `DatagramPacket` and wants to send the payload to an analytics pool. Write how to build a `byte[] snapshot` along with the sender address without keeping `packet` or `packet.content()` past the callback. Explain how to avoid replying to datagrams with unverified source addresses.

### Exercise 7 — Worker Task Cancelled Before Running

Design a task wrapper holding a retained `ByteBuf`. The task is queued, then cancelled during shutdown without ever executing `finally`. Describe how to manage ownership to release the resource **exactly once**, using atomic state or a queue API with explicit cleanup callbacks.

### Exercise 8 — Test Multiple Failure Paths

Write a JUnit/`EmbeddedChannel` test suite covering:

- Auto-release after `channelRead0`;
- Retained view surviving parent release;
- Outbound transfer not released by caller;
- Outbound handler dropping message and failing `ChannelPromise`;
- Worker enqueue rejection releasing buffer;
- Cancelled queue still releasing buffer;
- Channel closing while task is pending without touching dead session;
- Leak detection at an appropriate test level.

**Note:** `EmbeddedChannel` tests ownership/pipelines, not real sockets, TLS, slow readers, or production backpressure.

## 18. Self-Assessment Checklist and Conclusion

- [ ] Distinguish **Java references**, **reference counts**, and **logical ownership**.
- [ ] Never access a buffer after `release()` or after handing it off to another component.
- [ ] Never assume "`refCnt() > 0` means anyone can use it".
- [ ] Know `SimpleChannelInboundHandler` auto-releases received messages by default.
- [ ] In `ChannelInboundHandlerAdapter`, choose **forward or release**, never both.
- [ ] Never mutate, read, or release buffers already sent via `writeAndFlush`.
- [ ] When data is needed post-handoff, snapshot beforehand or create an independent claim.
- [ ] Understand `slice`/`duplicate` do not increment `refCnt`; `retainedSlice`/`retainedDuplicate` carry a release obligation.
- [ ] Understand `retain` protects lifetime, **not** thread safety or content immutability.
- [ ] Never send `ByteBuf` to pools/timers/queues without owner/cancel/cleanup contracts.
- [ ] Recognize both `ByteBuf` and `ByteBufHolder` (such as `DatagramPacket`) in auto-release.
- [ ] Clean up on failures, rejected executions, timeouts, cancellations, disconnects, and shutdowns.
- [ ] Use `EmbeddedChannel` to test transfers/releases and real socket tests where needed.
- [ ] Never use leak detectors or `safeRelease` to cover up ownership bugs.
- [ ] Keep all callbacks short on the `EventLoop` and apply backpressure where needed.

**Conclusion:** Safety with `ByteBuf` is not just "remembering to call `release()`"—it is **managing ownership boundaries**. Once code calls `fireChannelRead`, `writeAndFlush`, or transfers a buffer to another owner, **never use the old reference again**. When data must be retained, create a retained view with clear release obligations or an independent copy. A sound design covers success, error, timeout, cancellation, and shutdown paths, because use-after-release and leaks hide precisely along those rare paths.

# Releasing Data on Error, Cancellation, and Connection Close Branches

## 1. The problem: happy path works while error paths still leak memory

A Netty application may behave normally when clients send valid requests, yet after repeated timeouts, cancelled requests, or abrupt disconnects, **direct memory** climbs steadily. A typical culprit is a `ByteBuf` retained via `retain()` for asynchronous work that fails to call `release()` when the work fails.

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, the **Reference Management** chapter helps build asynchronous clients and servers using `EventLoop`, `Channel`, pipelines, TCP/UDP codecs, TLS, and backpressure without leaking resources. This lesson centers on the question:

> **Who must release data when an operation ends in success, error, cancellation, timeout, connection close, or a callback returning too late?**

This is not merely remembering to call `release()`. You need to know **who owns the reference at each moment**, whether ownership has been transferred to another handler, and what happens when multiple completion events race to clean up the same resource.

### Possible outcomes

~~~text
        Channel receives ByteBuf
                 |
                 v
         Handler inspects
                 |
        +--------+---------+
        |                  |
      Reject              Accept
        |                  |
     Release?           Async handoff
                           |
                  +--------+---------+---------+---------+
                  |        |         |         |         |
               Success   Failure  Timeout   Cancel   Channel close
                  |        |         |         |         |
                  +--------+---------+---------+---------+
                           |
                    Cleanup exactly once
                           |
                    Leave no extra refs
~~~

"Exactly once" here means **each reference held by an owner must be released exactly once**, not that the whole system calls `release()` only once. If three valid references were created, three corresponding releases may be required.

## 2. Reference counting in Netty: a minimal model

Many Netty data-bearing objects implement `ReferenceCounted`, notably `ByteBuf` and holders like `DatagramPacket`. Key APIs:

| API | Effect |
| --- | --- |
| `refCnt()` | Checks remaining references per the object's model |
| `retain()` | Increments reference count to retain additional usage rights |
| `retain(n)` | Increments by `n` references |
| `release()` | Decrements one reference; may free storage when reaching 0 |
| `release(n)` | Decrements `n` references |
| `retainedSlice(...)` | Creates a memory-sharing view with a valid reference |
| `retainedDuplicate()` | Creates a view with separate indices and a valid retained reference |
| `copy()` | Copies data into an independent buffer |
| `touch(hint)` | Attaches a hint for resource leak diagnostics if tracking supports it |

A new `ByteBuf` normally has `refCnt() == 1`. Example:

~~~java
ByteBuf buf = Unpooled.copiedBuffer(
    "PING", StandardCharsets.UTF_8);

System.out.println(buf.refCnt()); // Usually 1.

buf.retain();
System.out.println(buf.refCnt()); // 2.

buf.release();
System.out.println(buf.refCnt()); // 1.

buf.release();
System.out.println(buf.refCnt()); // 0: final reference has been released.
~~~

**Do not read, write, or invoke content-dependent methods after `refCnt` reaches 0.** Netty may throw `IllegalReferenceCountException`; with pooled direct memory, using stale memory can produce even harder-to-diagnose bugs.

### Two opposing bugs

- **Leak:** an extra reference was acquired via `retain()`, yet one processing branch failed to call `release()`.
- **Use-after-release / double release:** one party frees a reference already transferred to another, or tries to decrement `refCnt` further after reaching 0.

**GC does not replace the ownership contract.** Some buffers use Netty-managed direct/pooled memory; waiting for Java GC is not a strategy for timely reference release.

### Heap, direct, and pooled must all honor ownership

Reference counting is not exclusively for `PooledDirectByteBuf`. An unpooled or heap `ByteBuf` also has a lifecycle contract. Never write logic such as "only release if `isDirect()`" or "only release if using a pooled allocator."

## 3. Handoff rules: create, forward, retain, and consume

There are four basic scenarios:

| Scenario | Owner after operation | Who releases? |
| --- | --- | --- |
| Handler creates new `ByteBuf`, not sent yet | Handler/caller | Handler/caller |
| Handler forwards inbound `msg` via `ctx.fireChannelRead(msg)` | Downstream | Receiving downstream handler per contract |
| Handler passes outbound `buf` to `ctx.writeAndFlush(buf)` | Outbound pipeline after taking ownership | Pipeline/transport or consuming outbound handler |
| Handler needs input past callback | Handler/worker must hold its own reference | Owner of the `retain()`ed/copied reference |

Picture each reference as an **ownership card**. Handing the card downstream means upstream must no longer cancel that card; to continue using it independently, you need a new card or a separate copy.

~~~text
T0: Handler A receives ByteBuf (ownership A)
          |
          +-- fireChannelRead(msg) --> B receives ownership
          |                             A no longer releases
          |
          +-- retain() ------------> A has 1 more valid reference
                                        |
                                      worker
                                        |
                                      release()
~~~

Never treat a Java variable still in scope as proof that the caller still owns the buffer. **Object references** and **reference count ownership** are two distinct concepts.

## 4. Adapters and SimpleChannelInboundHandler have different contracts

### 4.1. ChannelInboundHandlerAdapter: you are responsible

When overriding `channelRead()` in `ChannelInboundHandlerAdapter`, decide clearly whether to forward or consume:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (allowed(msg)) {
        ctx.fireChannelRead(msg); // Transfer rights downstream.
        return;
    }

    // Not forwarding: this handler must release if it owns it.
    ReferenceCountUtil.release(msg);
}
~~~

`allowed(...)` is an application-defined function. `ReferenceCountUtil.release(Object)` decrements references on `ReferenceCounted` objects, while non-reference-counted objects require no release under this mechanism.

**Do not do this:**

~~~java
ctx.fireChannelRead(msg);
ReferenceCountUtil.release(msg); // WRONG: forwarded and still released.
~~~

Downstream may receive a `ByteBuf` with an invalid refcount or freed mid-processing.

### 4.2. SimpleChannelInboundHandler: default auto-release

`SimpleChannelInboundHandler<ByteBuf>` defaults to **auto-releasing accepted messages** after `channelRead0()` returns, even when the callback exits abnormally via the class's handling flow.

~~~java
final class DropHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {
        // Consume: do not forward.
        recordSize(msg.readableBytes());
        // Do not call msg.release() again: autoRelease is enabled.
    }
}
~~~

If you want to forward that exact buffer:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.fireChannelRead(msg.retain());

    // SimpleChannelInboundHandler's auto-release will decrement
    // the current callback's reference. Downstream retains a valid ref.
}
~~~

Or use constructor `SimpleChannelInboundHandler<ByteBuf>(false)` and **design all reference transfers/releases yourself**, making sure never to forget cleanup on any error branch.

**Important:** `SimpleChannelInboundHandler<I>` only auto-releases messages it accepts per `I`. Non-matching message types are forwarded by its own mechanism rather than arbitrarily discarded.

## 5. Ownership diagram when offloading work to a worker

A handler often wants to separate CPU-heavy or blocking I/O work from the EventLoop:

~~~text
I/O EventLoop
    |
    +-- channelRead0(msg refCnt=1)
           |
           +-- retainedDuplicate() -> refCnt=2
           |                              |
           |                              v
           |                         Worker / pending request
           |
           +-- callback ends
                  |
                  +-- SimpleChannelInboundHandler autoRelease
                         refCnt=1 (worker still retains usage rights)

Worker finishes / fails / times out / cancelled
    |
    +-- release retained view
           refCnt=0, memory eligible to be reclaimed
~~~

This pattern is only valid when the worker actually accepts and owns the new reference. If `Executor.execute(...)` rejects, you must release immediately on the **failed-handoff** branch.

### Choosing copy or retain?

| Option | Advantage | What must be controlled |
| --- | --- | --- |
| `buf.retain()` | Zero copy, uses same ByteBuf object and indices | Do not share reader/writer indices across uncoordinated threads |
| `buf.retainedDuplicate()` | No content copy, view indices are independent | Still shares backing bytes and reference counting |
| `buf.retainedSlice(...)` | View covers only needed byte region | May keep the entire large underlying allocation alive |
| `buf.copy()` | Independent memory/refcount | Copy overhead and must release the copy |
| Copy to `byte[]` or immutable DTO | Easy to pass between threads, independent of ByteBuf | Data allocation/copying |

**A retained view is not thread-safe by default.** Two threads must not concurrently modify shared byte regions without coordination. For small, self-contained business tasks, an immutable DTO is often the simplest way to avoid ownership bugs.

## 6. Error branch inside the handler: release even if validation throws

Suppose a handler using `ChannelInboundHandlerAdapter` must validate a `ByteBuf` and forward it if valid:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    boolean handedOff = false;
    try {
        validate(msg);            // May throw.
        handedOff = true;         // From here responsibility passes downstream.
        ctx.fireChannelRead(msg);
    } finally {
        if (!handedOff) {
            ReferenceCountUtil.release(msg);
        }
    }
}
~~~

This is an **illustrative pattern for the ownership handoff point**, not a complete protocol validator. If downstream runs synchronously and throws an exception, upstream **must not** release an already-handed-over message again. `exceptionCaught` logic in the pipeline must determine the error policy, send an error response, or close the connection.

For an auto-releasing `SimpleChannelInboundHandler<ByteBuf>`, wrapping `channelRead0()` in `try/finally { msg.release(); }` is usually **wrong**, because it will double-release when the parent class finishes the callback.

### Do not hide bugs with safeRelease()

`ReferenceCountUtil.safeRelease(msg)` can be helpful in best-effort cleanup when the application does not want one release error to mask remaining resource cleanup, depending on design. Yet do not abuse it to "fix" double releases: swallowing warnings does not make ownership right.

Prefer code with **clear owners and a provable single release path**, then use leak detection/tests to catch discrepancies.

## 7. Executor task rejection branch: keep ownership with the right party

Common mistake:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf held = msg.retainedDuplicate();
    workerPool.execute(() -> process(held)); // May reject.
    // If rejected, no worker will ever release held.
}
~~~

Handling must cover success, error, and rejection:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf held = msg.retainedDuplicate();

    try {
        workerPool.execute(() -> {
            try {
                processBlocking(held);
            } catch (Exception error) {
                reportWorkerFailure(error);
            } finally {
                held.release(); // Reference owned by worker.
            }
        });
        // execute succeeded: held handed off to task.
    } catch (RejectedExecutionException rejected) {
        held.release();         // Task did not receive the reference.
        ctx.close();            // An illustrative load-shedding policy.
    }
}
~~~

This is a **code skeleton**: `workerPool`, `processBlocking()`, and `reportWorkerFailure()` are supplied by the application. In real systems, distinguish executors that run tasks on the caller thread (such as `CallerRunsPolicy`) from executors with rejection policies. `CallerRunsPolicy` is dangerous when the caller is an I/O EventLoop, because blocking work can run straight back on the loop.

### What if the worker already started and the client disconnects?

Calling `channel.close()` **does not automatically free** a reference the worker already accepted. The worker must release in `finally` even when no reply can be sent anymore.

If work cancellation is needed, enforce an explicit policy: signal cancellation, let the task check cancellation state, or let the task finish and clean up. Never release immediately on channel close while the worker could still read the same reference without proper ownership/synchronization.

## 8. Timeout and cancellation branches: future completion does not mean the buffer is freed

A `Future`/`Promise` can finish via success, failure, timeout, or cancellation. Those signals **do not automatically destroy Java variables and references** held by application code.

~~~text
Pending request
  |
  +-- Future success ------+
  +-- Future failure ------+
  +-- Timeout -------------+--> completion winner
  +-- Caller cancel -------+      |
  +-- Channel inactive ----+      v
                              cleanup exactly once
                               |
                       late callback? Ignore safely
~~~

Two critical milestones:

1. **Completing the Future**: decides the final outcome observed by the caller.
2. **Releasing resources**: cancels timers, removes registry entries, and releases references/frees payloads across all branches.

With an application-owned `Promise`, callbacks may race to report results via `trySuccess()` and `tryFailure()`:

~~~java
// Two snippets illustrating two competing callbacks for the same operation.
if (completion.tryFailure(new TimeoutException("deadline exceeded"))) {
    markOperationTimedOut();  // Timeout branch wins completion.
}

if (completion.trySuccess(null)) {
    markOperationSuccessful(); // Success branch wins completion.
}
~~~

`completion`, `markOperationTimedOut()`, and `markOperationSuccessful()` are application-defined. Only one branch can win; **completing the Promise does not automatically release the ByteBuf**. Cleanup must belong to an explicit state machine/owner and must not release a reference the worker is still using.

A backend callback may return **after a timeout has already won**. If it still holds its own retained `ByteBuf`, it must still release that reference. If it held no separate reference and accessed a buffer belonging to already-cleaned-up state, that is a use-after-release bug.

### Do not rely on a plain boolean when threads race

If timeout callbacks and worker callbacks truly run concurrently, an unsynchronized `boolean cleaned` variable is insufficient. Two main patterns exist:

- **EventLoop confinement:** route all pending/cancel/close state updates onto **a single executor** of the channel; use tokens/identity to detect stale callbacks.
- **Atomic state machine:** use `AtomicBoolean.compareAndSet(false, true)` or `AtomicReference<State>` so only one branch performs cleanup, and define handoff points so no other party is still using the data.

Avoid half-baked hybrids of both models: adding `AtomicBoolean` alone does not make concurrent multi-thread reads/writes on a `ByteBuf` safe.

## 9. A per-connection state machine model

Suppose each TCP channel allows only **one in-flight request**. We define:

~~~text
IDLE
  |
  +-- receive ByteBuf --> PENDING(token, retained view)
                              |
              +---------------+---------------+----------------+
              |               |               |                |
           SUCCESS         FAILURE          CANCEL           CLOSED
              |               |               |                |
              +---------------+---------------+----------------+
                              |
                      release pending view
                              |
                            IDLE*
                    (*except CLOSED connection)
~~~

When a late callback completes:

- If the token is no longer the current pending operation, **do not touch the buffer or send a reply**.
- If the token is still current, clear pending to null **before** releasing.
- If the channel is already inactive, emit no new reply.
- If a new request arrived after a cancellation, the old request's callback **must never mistakenly complete the new request**.

Token identity solves an often-overlooked trap: checking `pending != null` alone is insufficient if an old callback returns after a new request has already created a new pending operation.

### Why release-before-visibility?

When executing on a single EventLoop, short state transitions are serialized. Setting `pending = null` before cleanup lets subsequent callbacks see that the state has left pending, reducing the risk of double cleanup.

If cleanup can throw exceptions, put `release` in `finally` per ownership and log errors clearly. Never let an exception in a callback leave pending state stuck forever.

## 10. Netty 4.x example: holding a buffer and releasing across all outcomes

The example below is a standalone handler for **testing ownership decisions**. It accepts a `ByteBuf` and creates a `retainedDuplicate()` for the pending request; only one success, failure, or cancel result is processed. When the client closes or the handler is removed, any still-held data is released.

So tests produce deterministic outcomes without relying on OS timing, completion callbacks are invoked **manually**. In a real server, an async backend invokes the callback and the application dispatches state updates back to the channel's executor.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.nio.charset.StandardCharsets;

public final class PendingBytesHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    public enum Outcome {
        SUCCESS, FAILURE, CANCEL
    }

    public static final class Operation {
        private final ByteBuf retained;

        private Operation(ByteBuf retained) {
            this.retained = retained;
        }
    }

    private ChannelHandlerContext context;
    private Operation pending;

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        context = ctx;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf incoming) {

        if (pending != null) {
            // Allow only one pending request per connection.
            // incoming is auto-released by SimpleChannelInboundHandler.
            ctx.writeAndFlush(Unpooled.copiedBuffer(
                "BUSY\n", StandardCharsets.UTF_8));
            return;
        }

        if (!incoming.isReadable()) {
            // Consume; auto-release inbound buffer when callback ends.
            return;
        }

        // One reference for pending operation, outliving callback.
        pending = new Operation(incoming.retainedDuplicate());
        // Base class auto-releases initial inbound reference.
    }

    // Call methods below only on the executor managing Channel state.
    public Operation current() {
        return pending;
    }

    public void finish(Operation token, Outcome result) {
        if (token == null || pending != token) {
            // Late callback; operation was cancelled/closed/replaced.
            return;
        }

        pending = null; // This branch claims completion and cleanup rights.
        try {
            ChannelHandlerContext ctx = context;
            if (ctx == null || !ctx.channel().isActive()) {
                return;
            }
            if (result == Outcome.CANCEL) {
                return; // Send no response when caller cancelled.
            }

            String reply = result == Outcome.SUCCESS
                ? "OK:" + token.retained.readableBytes() + "\n"
                : "ERROR\n";

            ctx.writeAndFlush(Unpooled.copiedBuffer(
                    reply, StandardCharsets.UTF_8))
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        } finally {
            // Release reference owned by Operation, even if
            // building/writing the response fails.
            token.retained.release();
        }
    }

    private void discardPending() {
        Operation old = pending;
        pending = null;

        if (old != null) {
            old.retained.release();
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        discardPending(); // Connection no longer uses pending data.
        super.channelInactive(ctx); // Forward lifecycle event.
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        discardPending(); // Handler removed while connection still active.
        context = null;
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        discardPending(); // Error branch in pipeline.
        ctx.close();
    }
}
~~~

### Intentional design properties

- `SimpleChannelInboundHandler<ByteBuf>` auto-releases **the initial inbound reference** after `channelRead0()`.
- `incoming.retainedDuplicate()` grants ownership of a new reference to `Operation`, with independent indices yet shared bytes.
- `pending` is held **in a per-channel handler**, not a `static` variable shared across connections.
- `finish(token, ...)` compares **identity** so an old callback cannot accidentally complete a new request.
- `pending = null` before `release()` ensures any subsequent branch sees the operation is no longer pending.
- `CANCEL` sends no response, yet still releases.
- `channelInactive()` and `handlerRemoved()` both invoke cleanup; clearing `pending` first makes this cleanup path **idempotent at handler state level**.
- `exceptionCaught()` applies a connection-closing policy; it does not attempt to reuse cleaned-up buffers.
- Outbound response is a new `ByteBuf`; after `writeAndFlush()`, ownership belongs to the outbound pipeline, never released directly in the handler.

**Pattern limitation:** `current()` and `finish()` calls are assumed to run sequentially on the channel's executor. This is **not** a class for receiving direct multi-threaded backend callbacks. If a worker needs to read the payload, the worker must own its own reference or use a copy; never merely capture `token` and read `token.retained` after `finish()` has released it.

### Dispatching worker results back to the EventLoop

In a real application, when a callback runs on a non-EventLoop thread, dispatch state updates back to the executor:

~~~java
// When receiving request, capture the exact request's Operation token:
PendingBytesHandler.Operation token = handler.current();

// When backend returns result from worker thread:
try {
    channel.eventLoop().execute(() -> {
        handler.finish(token, PendingBytesHandler.Outcome.SUCCESS);
    });
} catch (RejectedExecutionException stopped) {
    // EventLoop is shutting down.
    // Handler must have cleanup paths on inactive/remove;
    // if worker owns separate resources, worker must still release.
}
~~~

This is an integration skeleton. `handler`, `channel`, and `token` must be managed in a real service, and reading `token` must happen in valid synchronization order. A callback rejected due to executor shutdown is not proof the worker freed all references it held.

## 11. EmbeddedChannel: verifying success, failure, cancel, and close

`EmbeddedChannel` lets you inject messages into the pipeline and verify refcounts and replies without depending on real networking. The test below uses `PendingBytesHandler` from above.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;

import java.nio.charset.StandardCharsets;

public final class ReferenceCountingBranchesCheck {

    private static void verify(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    private static void expectOutbound(
            EmbeddedChannel ch, String expected) {
        ByteBuf out = ch.readOutbound();
        verify(out != null, "Missing outbound " + expected);

        try {
            String actual = out.toString(StandardCharsets.UTF_8);
            verify(expected.equals(actual),
                "Expected " + expected + ", got " + actual);
        } finally {
            out.release(); // Test owns the read outbound buffer.
        }
    }

    private static void expectNoOutbound(EmbeddedChannel ch) {
        Object unexpected = ch.readOutbound();
        if (unexpected != null) {
            io.netty.util.ReferenceCountUtil.release(unexpected);
            throw new AssertionError("Unexpected outbound message");
        }
    }

    private static void runOutcome(
            PendingBytesHandler.Outcome outcome, String reply) {

        PendingBytesHandler handler = new PendingBytesHandler();
        EmbeddedChannel ch = new EmbeddedChannel(handler);

        try {
            ByteBuf inbound = Unpooled.copiedBuffer(
                "DATA", StandardCharsets.UTF_8);

            ch.writeInbound(inbound);
            PendingBytesHandler.Operation token = handler.current();
            verify(token != null, "Pending operation missing");

            // Initial autoRelease: 2 -> 1;
            // pending's retained view keeps memory alive.
            verify(inbound.refCnt() == 1,
                "Expected one retained reference");

            handler.finish(token, outcome);
            verify(inbound.refCnt() == 0,
                "Pending reference was not released");

            if (reply == null) {
                expectNoOutbound(ch);
            } else {
                expectOutbound(ch, reply);
            }

            // Late callback must not double-release buffer.
            handler.finish(token, outcome);
            verify(inbound.refCnt() == 0,
                "Late completion touched released data");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    private static void testClose() {
        PendingBytesHandler handler = new PendingBytesHandler();
        EmbeddedChannel ch = new EmbeddedChannel(handler);

        try {
            ByteBuf inbound = Unpooled.copiedBuffer(
                "CLOSE", StandardCharsets.UTF_8);
            ch.writeInbound(inbound);
            PendingBytesHandler.Operation token = handler.current();

            ch.close();
            ch.runPendingTasks();

            verify(inbound.refCnt() == 0,
                "channelInactive did not release pending buffer");

            // Backend callback arrives after channel closed.
            handler.finish(token, PendingBytesHandler.Outcome.SUCCESS);
            expectNoOutbound(ch);
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    private static void testBusy() {
        PendingBytesHandler handler = new PendingBytesHandler();
        EmbeddedChannel ch = new EmbeddedChannel(handler);

        try {
            ByteBuf first = Unpooled.copiedBuffer(
                "ONE", StandardCharsets.UTF_8);
            ByteBuf second = Unpooled.copiedBuffer(
                "TWO", StandardCharsets.UTF_8);

            ch.writeInbound(first);
            PendingBytesHandler.Operation token = handler.current();
            ch.writeInbound(second); // Pending busy so rejected.

            verify(second.refCnt() == 0,
                "Rejected inbound buffer leaked");
            expectOutbound(ch, "BUSY\n");

            handler.finish(token, PendingBytesHandler.Outcome.CANCEL);
            verify(first.refCnt() == 0,
                "First pending buffer leaked");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    private static void testHandlerRemoved() {
        PendingBytesHandler handler = new PendingBytesHandler();
        EmbeddedChannel ch = new EmbeddedChannel(handler);

        try {
            ByteBuf inbound = Unpooled.copiedBuffer(
                "REMOVE", StandardCharsets.UTF_8);
            ch.writeInbound(inbound);
            PendingBytesHandler.Operation token = handler.current();

            ch.pipeline().remove(handler);
            verify(inbound.refCnt() == 0,
                "handlerRemoved did not release pending buffer");

            // Stale callback must be a no-op.
            handler.finish(token, PendingBytesHandler.Outcome.SUCCESS);
            expectNoOutbound(ch);
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        runOutcome(PendingBytesHandler.Outcome.SUCCESS, "OK:4\n");
        runOutcome(PendingBytesHandler.Outcome.FAILURE, "ERROR\n");
        runOutcome(PendingBytesHandler.Outcome.CANCEL, null);

        testClose();
        testBusy();
        testHandlerRemoved();

        System.out.println("PASS: all reference ownership branches");
    }
}
~~~

### How to read refcount in tests

Before passing input into the handler, `inbound.refCnt()` is typically 1. When creating `retainedDuplicate()`, the shared refcount increases to 2; after `SimpleChannelInboundHandler` auto-releases the initial reference, refcount is 1. When the completion branch calls `token.retained.release()`, refcount drops to 0.

At `inbound.refCnt() == 1`, the test uses it only to **observe refcount**, never treating the `inbound` variable as still having permission to read/modify content after handing it to the pipeline.

The test constructs isolated cases to catch leaks and double-releases:

| Test | Path | Required result |
| --- | --- | --- |
| SUCCESS | Keep view → reply OK → release | `refCnt == 0`, exactly one reply |
| FAILURE | Keep view → reply ERROR → release | `refCnt == 0`, exactly one reply |
| CANCEL | Keep view → no reply → release | `refCnt == 0`, no outbound |
| CLOSE | Channel inactive before callback | Buffer released, late callback is a no-op |
| BUSY | One request pending, second input rejected | Rejected input auto-released |
| HANDLER REMOVED | Handler removed while holding pending | Resource cleaned up, late callback safe |

**Limitations:** `EmbeddedChannel` checks logic in memory and does not verify TCP FIN/RST behavior, TLS handshakes, scheduling under load, or real concurrent worker threads. Real production needs socket integration tests, stress tests, leak detector runs, and race-condition tests.

## 12. When timeout and completion callback collide: safe cleanup

In the example above, `finish(token, ...)` is called sequentially on the EventLoop. You can also model timeout as a task on the same executor:

~~~java
ScheduledFuture<?> deadline = channel.eventLoop().schedule(
    () -> handler.finish(
        token, PendingBytesHandler.Outcome.CANCEL),
    500, TimeUnit.MILLISECONDS);
~~~

When the backend yields a result:

~~~java
channel.eventLoop().execute(() -> {
    deadline.cancel(false);
    handler.finish(token, PendingBytesHandler.Outcome.SUCCESS);
});
~~~

If the timeout task runs first, it clears pending and releases; the later success callback sees a stale token and does nothing. If success runs first, it cancels the timer and releases; the late timeout (if already queued) also does nothing.

This is an **integration skeleton** with `ScheduledFuture`, `TimeUnit`, and service fields. Production must handle the EventLoop rejecting tasks during shutdown and ensure backend callbacks clean up any data they own separately.

### Distinguishing cancelling an operation from cancelling a running task

- **Cancelling the result token:** no longer allows generating a response from that request.
- **Cancelling the task Future:** asks the executor to cancel if possible, yet an already-running task may not stop immediately.
- **Releasing the ByteBuf:** safe only when no party is using that reference contrary to ownership.

If a worker is still reading a retained view, never let the EventLoop release **the last reference the worker relies on**. The worker must hold its own ref and release it separately or follow ordered handoff/cleanup; a `cancelled` flag does not protect memory by itself.

## 13. Closing connections: channelInactive, closeFuture, and shutdown

`channel.close()` requests closing the Channel; `channel.closeFuture()` notifies when the Channel closes. Neither operation **automatically frees** `ByteBuf`s retained independently by the application outside the pipeline.

Suppose an application has:

~~~text
Netty Channel
   |
   +-- Outbound pending writes       -> Netty manages accepted messages
   |
   +-- Application pending Map       -> Application owns retained buffers
   |
   +-- Running worker task           -> Worker owns separate retained/copy
   |
   +-- Scheduled timeout             -> Application must cancel when done
~~~

When the Channel closes, categorize resources:

- **Pipeline-owned inbound/outbound:** Netty/corresponding handler handles per contract.
- **Application-held in `Map<requestId, Pending>`:** the Map's owner must remove entries and release held refs.
- **Worker holding a separate reference:** worker releases in `finally` or via a safe cancellation mechanism.
- **Timer:** cancel timers to avoid unnecessary callbacks, and guard late callbacks with tokens/state.
- **Session metadata:** clean up per connection lifecycle to avoid reusing state for a new client.

### Choosing a single source of truth for resource cleanup

Typically:

- `channelInactive()` is convenient for per-connection handler cleanup.
- `handlerRemoved()` handles cases where a handler is swapped/removed while the connection stays alive.
- A listener on `closeFuture()` fits external monitoring (registries, metrics, supervisors).
- `ChannelGroup.close()` helps close a group of channels, **not replacing Map cleanup or worker-owned buffers**.

If the same resource could be cleaned up in `channelInactive()`, `handlerRemoved()`, and timeout callbacks, ensure **idempotent cleanup**. Never decrement an active-connection gauge twice or release a reference twice just because two lifecycle callbacks fired.

### Server listening Channel differs from child Channels

`serverChannel.closeFuture()` reports that the listener stopped; it does not mean all TCP child connections or worker tasks have finished. A controlled shutdown sequence usually follows:

1. Stop accepting new connections.
2. Stop accepting new requests or apply admission control.
3. Drain in-flight requests within a deadline.
4. Cancel/abort remaining requests; clean up retained buffers via their proper owners.
5. Close remaining child channels.
6. Shut down worker executors and Netty `EventLoopGroup` in the proper order.

Do not wait on `closeFuture().sync()` inside the I/O EventLoop itself; use listeners or a lifecycle management thread.

## 14. Outbound write failure: who owns the sent buffer?

A common case:

~~~java
ByteBuf response = Unpooled.copiedBuffer(
    "PONG\n", StandardCharsets.UTF_8);

ChannelFuture write = ctx.writeAndFlush(response);

write.addListener((ChannelFutureListener) f -> {
    if (!f.isSuccess()) {
        recordWriteFailure(f.cause());
    }
});
~~~

Once `writeAndFlush(response)` accepts the message per normal contract, **ownership transfers to the outbound pipeline**. The caller must not release `response` immediately after the call, nor automatically release again inside a failure listener; Netty or an outbound handler takes the corresponding responsibility.

**Still manage the unhanded branch:** if the application creates a buffer and decides not to send it due to timeout, closed channel, or missing permissions, the caller still owns the buffer and must release it.

~~~java
ByteBuf response = makeResponse();

if (!ctx.channel().isActive()) {
    response.release(); // Not yet transferred to outbound pipeline.
    return;
}

ctx.writeAndFlush(response); // Ownership transferred per write contract.
~~~

`makeResponse()` is an application function; real code must handle exceptions before the ownership transfer point per API contract and never release twice if the send operation already accepted the message.

### If an outbound handler actively rejects a message

When overriding `ChannelOutboundHandlerAdapter.write(...)`, the handler must handle **both** the message and `ChannelPromise`:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx, Object msg,
        ChannelPromise promise) {

    if (shouldReject(msg)) {
        ReferenceCountUtil.release(msg);
        promise.tryFailure(
            new IllegalStateException("Outbound rejected"));
        return;
    }

    ctx.write(msg, promise); // Transfer rights + same promise.
}
~~~

`shouldReject(...)` is an application policy. Blocking a message without releasing causes a leak; failing to complete the promise leaves the caller waiting forever. Never set a fake `promise.setSuccess()` when a message is rejected.

## 15. CompositeByteBuf, ByteBufHolder, and DatagramPacket

More than just a single `ByteBuf` requires reference management.

### CompositeByteBuf

`CompositeByteBuf` groups multiple components. When `addComponents(...)` **takes ownership** of components, the composite is responsible for releasing them over its lifecycle.

~~~java
ByteBuf header = Unpooled.buffer(4).writeInt(3);
ByteBuf body = Unpooled.copiedBuffer("abc", StandardCharsets.US_ASCII);

CompositeByteBuf composite = Unpooled.compositeBuffer(2);
composite.addComponents(true, header, body);

// DO NOT release header and body separately after successful handoff.
composite.release(); // Releases components owned by composite.
~~~

If the composite was passed into the outbound pipeline, the caller must not release the composite immediately afterward either. To keep a component independently, create a retained view/copy with explicit ownership beforehand.

### ByteBufHolder and UDP DatagramPacket

Netty's `DatagramPacket` is a holder containing `ByteBuf content()` and sender/recipient info. When an auto-releasing `SimpleChannelInboundHandler<DatagramPacket>` receives a packet, **the packet is released after the callback**, including its content reference per holder mechanics.

Do not pass `packet.content()` into a worker hoping the holder stays alive:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, DatagramPacket packet) {
    ByteBuf copiedPayload = packet.content().copy();
    java.net.InetSocketAddress sender = packet.sender();

    try {
        // Application takes ownership of the copy.
        workerPool.execute(() -> {
            try {
                processDatagram(copiedPayload, sender);
            } finally {
                copiedPayload.release();
            }
        });
    } catch (RejectedExecutionException rejected) {
        copiedPayload.release();
    }
}
~~~

**Note on example:** this is an illustrative skeleton. The `sender` address was **extracted before scheduling**, so the worker never needs to touch `packet` after it auto-releases. If the project needs datagram contents past the callback, copy/retain for the worker with explicit rules.

TLS `SslHandler` also manages internal buffers, yet does not free `ByteBuf`s retained separately by business code. Never treat TLS close as a signal that "all buffers in the app have been freed."

## 16. Leak detector and finding bugs on abnormal paths

Netty provides **ResourceLeakDetector** to detect certain buffers not released per their lifecycle. You can raise the check level in appropriate **test/diagnostic environments** (e.g., via Netty's leak detection settings) and use `touch(hint)` to clarify ownership flow.

~~~java
ByteBuf held = incoming.retainedDuplicate();
held.touch("queued for async request");

// After valid completion:
held.release();
~~~

Keep in mind:

- The leak detector may sample depending on configuration; **seeing no warnings does not mean zero leaks**.
- Detailed tracking levels carry overhead; never enable heavy levels without weighing load.
- `touch()` aids diagnostics; it **does not** increment/decrement refcount and does not replace release.
- `refCnt()` is a useful observation tool in unit tests; production should not build all ownership around polling refcounts of objects owned by others.
- An `IllegalReferenceCountException` is a signal to investigate **double release or use-after-release**, not something to catch and ignore.

### Tips for narrowing down memory growth after timeouts

1. Identify the request/endpoint type and timeout or cancel branch.
2. Locate where `ByteBuf` is created or `retain()/retainedSlice()/retainedDuplicate()` is called.
3. Locate handoffs: `fireChannelRead()`, `writeAndFlush()`, worker tasks, queues, `CompositeByteBuf.addComponents()`.
4. Tabulate each owner and exit path.
5. Inspect `channelInactive()`, `handlerRemoved()`, Future failures, and `RejectedExecutionException`.
6. Add tests intentionally triggering errors/cancels/closes and assert final refcounts.
7. Cross-check direct memory, pending request count, event-loop lag, worker queues, and outbound backlog.

Do not conclude "Netty leaks by itself" merely because direct memory is high: pooled allocators hold memory for reuse. Distinguish **allocations kept in pools** from **forgotten references** via test evidence and matching metrics.

## 17. Backpressure: proper releasing is still not enough when pending counts grow too large

A system can have **zero leaks** and still run out of memory because too many valid requests are waiting:

~~~text
20,000 inbound requests/second
        |
        +-- each request retains 64 KiB
        |
        +-- backend processes slowly at 5 seconds
        |
        v
~100,000 pending requests * 64 KiB
= roughly 6.1 GiB in temporarily held payloads alone
~~~

This is an illustrative arithmetic example, excluding object overhead, duplication, queues, and allocator overhead.

Coordinate:

- Per-channel and global **in-flight request** limits.
- Worker executors with bounded queues; reject early when full and release unhanded inputs.
- Timeouts/deadlines so requests are not held forever.
- Frame size caps via `LineBasedFrameDecoder`, `LengthFieldBasedFrameDecoder`, or appropriate codecs.
- `Channel.isWritable()` and `channelWritabilityChanged()` for outbound pressure.
- `channel.config().setAutoRead(false)` when needing to stop receiving more data, with a clear condition to re-enable reading.
- Monitoring direct memory, retained buffer counts, queue wait, throughput, and EventLoop lag.

`Channel.isWritable()` **does not measure pending business tasks**. A server with a tiny outbound queue can still hold gigabytes of payloads in a worker queue. Therefore, business limits independent of channel watermarks are essential.

## 18. Test matrix for error, cancellation, and connection close

| Scenario | Invariant to verify |
| --- | --- |
| Validator rejects input in adapter | Message is released, does not proceed down pipeline |
| `SimpleChannelInboundHandler` consumes | Input is not double-released |
| Adapter forwards same `ByteBuf` | Downstream receives valid reference, upstream does not release again |
| `SimpleChannelInboundHandler` forwards | Uses appropriate `retain`, downstream does not suffer use-after-release |
| Worker `execute` accepted | Worker/new owner releases in `finally` |
| Worker `execute` rejected | Caller releases unhanded reference |
| Business callback succeeds | Pending cleaned up, reply accurate, released once |
| Business callback fails | Pending cleaned up, clear error policy, released once |
| Timeout wins before backend | No late reply sent, no double-release |
| Caller cancels | Buffer not held indefinitely in Map/queue |
| Channel inactive while pending | Per-connection cleanup, no orphaned retained views |
| Handler removed/replaced | Handler-owned resources cleaned up |
| Old callback arrives after new request | Stale token does not mistakenly complete new request |
| Outbound write fails | Do not re-release message already handed to Netty |
| Outbound handler rejects | Releases message + fails promise |
| `CompositeByteBuf` aborted before send | Releases composite, does not separately release handed-over components |
| `DatagramPacket` dropped | Content/holder auto-released or released per ownership |
| TLS/channel shutdown | App pending data cleaned up independently of TLS internal buffers |
| Two workers accessing one retained view | No races on mutable content/indices; use copy/coordination |

**EmbeddedChannel** checks reference-counting logic and pipeline state in memory. To evaluate real peer disconnects, TCP FIN/RST, TLS, write failures, or backpressure, real socket tests and load tests are required; never treat a single passing unit test as full proof of operational behavior.

## 19. Recurring mistakes in production code

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Using `SimpleChannelInboundHandler<ByteBuf>` and releasing manually in callback | Double release | Understand handler autoRelease |
| Forwarding `ByteBuf` from adapter and also releasing | Downstream sees invalid buffer | Transfer ownership once |
| Retaining for async work yet forgetting error branches | Long-term leak | `finally`/cleanup on every completion path |
| Ignoring `RejectedExecutionException` | Unhanded reference has nobody to release | Release immediately on reject branch |
| Calling `Future.cancel()` assuming buffer is freed | Leak or worker uses cancelled ref | Cooperative cancellation + clear ownership |
| Releasing worker-read ref on Channel close | Use-after-release | Give each worker its own ref or coordinate completion |
| Cleaning up same pending in both timeout and close without guard | Double release | EventLoop confinement/token or atomic state |
| Late callback completes next request | Wrong response, corruption | Per-operation token/generation |
| Holding `ByteBuf` in Map without removing on timeout | Leak/direct memory retention | Remove + release via state machine |
| Sending outbound then releasing immediately in caller | Buffer may not be written by Netty yet | Transfer rights to pipeline |
| Releasing handed-over buffer again when write fails | Double release | Only release unhanded items |
| Outbound handler drops without failing promise | Caller future may hang | Release + complete promise |
| Adding into Composite then releasing individual components | Double release | Composite owns the components |
| Holding small `retainedSlice()` of huge buffer long term | Can pin huge backing storage | Consider copying the small slice |
| Using `safeRelease()` to mask all errors | Hard to spot wrong ownership | Fix state machine and write tests |
| Testing only the happy path | Leaks typically appear on fail/cancel/close | Fault injection across all exit paths |
| Unbounded pending count | OOM even when every ref is released on time | Backpressure, queue caps, and deadlines |

## 20. Applied exercises

**Scenario:** a Netty TCP gateway receives 64 KiB payloads. The handler creates `retainedDuplicate()` and forwards to a business processing pool. Clients can send multiple requests, time out after 500 ms, or disconnect before the worker finishes.

1. **Why not keep the inbound `ByteBuf` directly from `SimpleChannelInboundHandler`?** Because the handler auto-releases after the callback by default; keeping it later requires copy/retain per ownership.
2. **If the pool is full and `execute()` throws `RejectedExecutionException`, who releases the retained view?** The calling thread/caller still owns it because handoff failed, so it must release immediately.
3. **If a timeout happens while the worker is reading, may you release the reference the worker is using?** No. The worker needs its own reference and releases after stopping/finishing; timeout only decides the application result per policy.
4. **If the worker result arrives after the channel closed, how do you handle it?** Do not write to the closed channel; still clean up all dedicated buffers/tasks and discard the stale callback based on its token.
5. **If an old callback arrives while the next request is pending, is checking `pending != null` enough?** No. You must compare token/identity or generation.
6. **If writing the reply fails, may you re-release the buffer already passed to Netty?** Not by default. Outbound ownership was handed to the pipeline; the write listener only handles error logging/closing policies.
7. **With UDP `DatagramPacket`, may you keep `packet.content()` without retaining/copying after `channelRead0()`?** No when the handler auto-releases the packet; the payload needs a valid reference or copy.
8. **If a composite has two components and the composite was released, should you release the two components again?** No, once the composite successfully took ownership.
9. **A test sees `refCnt() == 0` after success yet never tests timeouts: has it proved there are no leaks?** Not yet. You must test failure, cancel, close, reject, stale callback, and race branches.
10. **If every request releases properly at the end yet the system still OOMs when the backend slows down, why?** Because pending/in-flight counts grew too large, not necessarily a leak. Limits, timeouts, and backpressure are needed.

### Pre-production checklist

- [ ] For every `ByteBuf`/`ByteBufHolder`, you know who owns the reference at every stage.
- [ ] `ChannelInboundHandlerAdapter` is distinguished from `SimpleChannelInboundHandler` auto-release.
- [ ] Never both forward and release the same reference; never double-release.
- [ ] For async tasks, copy/retain is explicitly chosen and executor rejection is handled.
- [ ] Cleanup exists for business success/failure, timeout, cancel, `channelInactive`, and `handlerRemoved`.
- [ ] Tokens/state exist so late callbacks never mistakenly complete new requests.
- [ ] Every worker owning its own reference releases in `finally` even if the client disconnected.
- [ ] Outbound buffers are not re-released after transferring ownership to Netty.
- [ ] If an outbound handler drops a message, it releases it and completes `ChannelPromise` properly.
- [ ] If `CompositeByteBuf` takes component ownership, components are not separately released afterward.
- [ ] Limits exist for in-flight requests, queues, frame sizes, outbound watermarks, and deadlines.
- [ ] `EmbeddedChannel` unit tests cover error/cancel/close paths, supplemented by socket tests and leak detection as needed.

**Key takeaway:** managing reference counting in Netty is **designing the path of ownership**, not merely placing `release()` at the end of a method. Every `retain()` must have a party responsible for releasing; every `fireChannelRead()` or `writeAndFlush()` must define a handoff point; every error, cancel, timeout, and connection close branch must clean up **without destroying data still used by another party**. Combining state machines, tokens for late callbacks, refcount tests, and backpressure keeps systems free from both memory leaks and use-after-release.

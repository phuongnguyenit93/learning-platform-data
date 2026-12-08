# ChannelPromise and Completion Authority

> **Chapter:** Futures and Promises  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Focus:** Understanding who is permitted to complete a ChannelPromise, how to pass promises through outbound handlers, and preventing lost completion signals during asynchronous writes.

In Netty, calling **Channel.writeAndFlush(message)** does not force the current thread to wait until the write operation finishes. The call immediately returns a **ChannelFuture** for the caller to observe the outcome. On the implementation side of the operation, Netty uses **ChannelPromise** to record **success, failure, or cancellation** for that very operation.

The tricky part is not merely knowing how to call **setSuccess()** or **setFailure()**, but **determining who owns completion authority**. An outbound handler that only observes or transforms a message must pass the exact same promise down to the preceding handler. If a handler rejects the message, it must terminate the promise with the appropriate outcome. If one operation splits into multiple writes, the caller's promise must represent the aggregated result rather than reporting success immediately upon queuing.

This lesson belongs to **RUNTIME_NETWORK_ENGINE_NETTY**, supporting asynchronous network client/server development with **EventLoop**, **ChannelPipeline**, handlers, codecs, and TCP/UDP. Future/Promise principles connect directly to **ByteBuf/reference counting** management, **backpressure**, **TLS**, **EmbeddedChannel** testing, and avoiding EventLoop blocking.

**After this lesson, learners should be able to:**

1. Distinguish **ChannelFuture**, **ChannelPromise**, **Promise<Void>**, and **ChannelFutureListener**.
2. Explain the meaning of **isDone**, **isSuccess**, **cause**, and **isCancelled**.
3. Identify the **owner of completion** at each layer: caller, outbound handler, transport.
4. Forward the **same ChannelPromise** when not changing the write contract.
5. Complete the promise when rejecting/consuming a message, properly handling **ByteBuf ownership**.
6. Aggregate multiple writes without completing the original promise too early.
7. Test success/failure/cancellation paths using **EmbeddedChannel**.

## 1. Why Does Asynchronous I/O Need Two Sides of an Outcome?

A TCP write command may still be unfinished when the **write** method returns. Data may have to wait for the EventLoop, pass through several encoders, sit in the outbound buffer, and then be gradually written by the transport.

~~~mermaid
sequenceDiagram
    participant Caller as Caller / application
    participant Pipeline as Outbound pipeline
    participant Transport as Netty transport
    Caller->>Pipeline: writeAndFlush(message)
    Pipeline-->>Caller: ChannelFuture
    Pipeline->>Transport: write(message, promise)
    Note over Transport: Asynchronous: queue, write, flush
    Transport-->>Pipeline: Completes promise with success/failure
    Pipeline-->>Caller: Future listener receives outcome
~~~

The two objects represent **two corresponding authorities**:

- **ChannelFuture:** the observation side can inspect state, register listeners, or wait if on a thread permitted to wait. It **does not** expose APIs for the application to arbitrarily alter the outcome of an I/O operation.
- **ChannelPromise:** a **completable** Future passed to the layer performing the operation or responsible for deciding its outcome. It adds methods such as **setSuccess**, **trySuccess**, **setFailure**, and **tryFailure**.

A ChannelPromise **is also a ChannelFuture**, so you can register listeners and query status on the promise itself. The design point is **separating observation authority from state-mutation authority**, not two separate processes.

## 2. ChannelFuture, ChannelPromise, and Promise<Void>

Core APIs in Netty 4.1.x:

| API | Role | Example |
| --- | --- | --- |
| **io.netty.channel.ChannelFuture** | Future tied to a Channel operation; observes completion status | Future from **bind**, **connect**, **writeAndFlush**, **close** |
| **io.netty.channel.ChannelPromise** | ChannelFuture with authority to control completion state; also a **Promise<Void>** | Promise passed into **ChannelOutboundHandler.write** |
| **io.netty.util.concurrent.Promise<V>** | General Promise with result type **V** | **DefaultPromise<Result>** for an async task outside Channel |
| **ChannelFutureListener** | Callback invoked when a ChannelFuture completes | Recording metrics, handling write failure, closing Channel |
| **ChannelProgressivePromise** | Promise for operations reporting progress where supported by API | Tracking progress of certain long-running operations |

**ChannelPromise represents a Void-typed result**: a write operation can succeed or fail, but it does not itself return a business reply from the peer. For an application request expecting response data, you need an additional mechanism such as a **requestId → Promise<Response>** or **CompletableFuture<Response>** map bound to the inbound handler.

### Outcome States

~~~text
             PENDING
            /   |    \
           v    v     v
        SUCCESS FAILURE CANCELLED
          (outcome is final, cannot complete a second time)
~~~

| Check | Meaning |
| --- | --- |
| **future.isDone()** | Completed along one of the terminal branches; does not equate to success |
| **future.isSuccess()** | Completed successfully |
| **future.cause()** | Cause when the operation failed; inspect status before reading |
| **future.isCancelled()** | Future transitioned to cancelled state |
| **future.isCancellable()** | Whether it can still be cancelled at check time |
| **future.await(...)** | Waits for Future completion; may block the thread |
| **future.sync()** | Waits and rethrows the operation error if failed; may also block |

Example of non-blocking result observation:

~~~java
ChannelFuture future = channel.writeAndFlush("HELLO\n");

future.addListener((ChannelFutureListener) completed -> {
    if (completed.isSuccess()) {
        System.out.println("Netty completed the write operation");
    } else if (completed.isCancelled()) {
        System.err.println("Future was cancelled");
    } else {
        System.err.println("Write failed: " + completed.cause());
    }
});
~~~

A Future with **isDone() == true** may be on the failure or cancelled branch. Never write logic like **if (future.isDone()) { success(); }**.

### How Does Netty Promise Differ from java.util.concurrent.CompletableFuture?

**ChannelFuture/ChannelPromise** are bound to a Channel and Netty's executor model, typically used in **ChannelPipeline**. **CompletableFuture<T>** belongs to the Java standard library, convenient for chaining tasks and typed business results of type T. They cannot be swapped directly without adapting state transitions and executor rules. A **CompletableFuture.whenComplete** callback may run on the completer's thread; if it mutates state owned exclusively by the EventLoop, it must dispatch to the appropriate executor.

## 3. Completion Authority: Who May Call setSuccess/setFailure?

**Core rule:** Along a processing branch, there must be **one authoritative completion path**. Other layers may **observe** or **forward** the promise, yet must never declare success themselves before the actually responsible layer resolves the outcome.

A typical write example:

~~~text
Application (observes ChannelFuture)
        |
        | channel.writeAndFlush(msg)
        v
OutboundHandler A (observes/logs)
        |
        | ctx.write(msg, samePromise)
        v
Encoder B (transforms msg)
        |
        | ctx.write(encoded, samePromise)
        v
Head / transport (performs write)
        |
        +-- completes promise after write succeeds/fails
~~~

| Subject | Responsibility | Should It Complete the Promise Itself? |
| --- | --- | --- |
| **Application caller** | Sends message, listens to future, handles outcome | **No** when Netty is executing the write |
| **Logging/metrics-only handler** | Observes and forwards | **No**; passes the same promise |
| **Encoder converting one message to one outbound message** | Transforms, forwards, releases input per codec contract | Usually **no** self-reported success; lets downstream complete |
| **Handler rejecting request before write** | Stops command from proceeding, releases still-owned message | **Yes:** completes with appropriate failure |
| **Handler intentionally consuming/dropping per contract** | Decides to terminate the operation here | **Yes:** success or failure per contract, do not leave pending |
| **Handler splitting one message into multiple writes** | Creates multiple child futures and aggregates results | **Authorized to complete aggregate**, only after required results are known |
| **Transport/final handler performing I/O** | Writes to outbound buffer/OS per contract | Normal place where standard write promises are completed |

**There is no "auto-complete fallback" if a handler swallows a write command.** A handler overriding **write(...)** that neither forwards nor completes the promise leaves the caller's Future hanging, preventing callbacks from running, causing false timeouts, and leaving pending resources uncleaned.

### Do Not Report Success Immediately Upon Enqueuing

~~~java
// WRONG: write callback has not gone through transport yet, but reports early success.
@Override
public void write(ChannelHandlerContext ctx, Object msg,
                  ChannelPromise promise) {
    promise.setSuccess();         // Reports success too early.
    ctx.write(msg, promise);      // Downstream will be unable to complete again.
}
~~~

The buggy code can make the caller believe the write succeeded even if the encoder or transport fails afterward. The second completion attempt may throw an error or be rejected, breaking all error handling.

**Correct code for a forwarding handler:**

~~~java
@Override
public void write(ChannelHandlerContext ctx, Object msg,
                  ChannelPromise promise) {
    ctx.write(msg, promise);      // Do not complete in a layer that does not own the outcome.
}
~~~

### Do Not Create a New Promise and Abandon the Original Promise

~~~java
// WRONG: creates a different future while the caller is still waiting on originalPromise.
@Override
public void write(ChannelHandlerContext ctx, Object msg,
                  ChannelPromise originalPromise) {
    ctx.write(msg, ctx.newPromise()); // originalPromise stays pending.
}
~~~

If child promises are needed for a complex operation, you must **link child outcomes back to originalPromise** per an aggregation policy (see section 8). For a normal forwarded write, passing **the same promise you received** is simplest and exact.

## 4. setSuccess/trySuccess and setFailure/tryFailure

ChannelPromise has completion methods used for different purposes:

| Method | If Promise Is Still Pending | If Promise Is Already Completed |
| --- | --- | --- |
| **promise.setSuccess()** | Records success, triggers listeners | Throws **IllegalStateException** |
| **promise.trySuccess()** | Records success, returns **true** | Returns **false**, does not overwrite |
| **promise.setFailure(cause)** | Records failure, triggers listeners | Throws **IllegalStateException** |
| **promise.tryFailure(cause)** | Records failure, returns **true** | Returns **false**, does not overwrite |

Variants taking a Void or generic argument exist in the Promise API. For **ChannelPromise**, parameterless **setSuccess()/trySuccess()** is normally used when the contract specifies a Void outcome.

~~~java
ChannelPromise promise = channel.newPromise();

boolean first = promise.tryFailure(
    new IllegalStateException("validation failed"));
boolean second = promise.trySuccess();

System.out.println(first);  // true
System.out.println(second); // false: failure was already finalized.
~~~

This example illustrates a **Promise not yet submitted to a write command**. It only tests completion mechanics; never use it to alter the outcome of an actual Future owned by the transport.

### Why Use tryFailure in Competing Callbacks?

A request may have multiple completion paths:
- I/O result returns successfully.
- Application timeout fires first.
- Channel closes.
- User cancels the request.

These branches can occur nearly simultaneously. Using **trySuccess/tryFailure** on a Promise **actually owned by the application** lets the first branch finalize state; the remaining branch sees **false** and does not error out from double completion. **However, this does not automatically cancel still-running I/O tasks**: the application must still clean up pending maps, timers, and per-branch resources.

**Distinction:** A Promise is a **single terminal transition** gate, not a transaction or synchronization mechanism for the entire business process. Finalizing a result once does not mean only one callback/task is allowed to execute in the rest of the program.

## 5. Forwarding ChannelPromise Properly in ChannelPipeline

Suppose a pipeline is ordered from Head to Tail:

~~~text
HEAD / transport
    -> StringEncoder          (outbound, String -> ByteBuf)
    -> WriteMetricsHandler    (outbound, measures duration/errors)
    -> LimitOutboundHandler   (outbound, rejects oversized messages)
    -> BusinessHandler        (inbound, calls ctx.writeAndFlush)
TAIL
~~~

When **BusinessHandler** calls **ctx.writeAndFlush(String)**, outbound flows backward through LimitOutboundHandler, WriteMetricsHandler, StringEncoder, and finally the transport. At every layer, **ChannelPromise belongs to the same logical operation**.

### Observing-Only Handler: Keep the Same Promise

~~~java
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;

final class WriteMetricsHandler extends ChannelDuplexHandler {
    @Override
    public void write(ChannelHandlerContext ctx,
                      Object msg, ChannelPromise promise) {
        long startNanos = System.nanoTime();

        // Register observer only; do not complete the promise yourself.
        // Void promises do not support listeners in the normal way.
        if (!promise.isVoid()) {
            promise.addListener((ChannelFutureListener) future -> {
                long elapsedNanos = System.nanoTime() - startNanos;
                if (future.isSuccess()) {
                    System.out.println("Write complete in ns=" + elapsedNanos);
                } else {
                    System.err.println("Write failed in ns=" + elapsedNanos
                        + ", cause=" + future.cause());
                }
            });
        }

        // Forward the exact msg + exact promise toward Head.
        ctx.write(msg, promise);
    }
}
~~~

**Notes:**
- **ctx.write(msg, promise)** passes the operation to the outbound handler preceding the current context.
- **ctx.channel().write(msg)** restarts from Tail, potentially re-entering this same handler and causing loops or duplicate writes.
- **ChannelPromise.addListener** does not change completion ownership; it is a status observation mechanism.
- **write(...)** and **flush(...)** are two distinct operations. In a handler overriding **write**, normally just forward write. **flush** is propagated along the outbound pipeline when the caller invokes writeAndFlush.

A common mistake is calling **promise.setSuccess()** to indicate "metrics were recorded." That prematurely completes the Future of the **network write command**, subverting the promise's meaning. Whether metrics succeeded is a separate concern and must never hijack network write completion.

### Handler Transforming One Message into One Message

When an encoder receives a String and produces a corresponding ByteBuf, the rule remains **pass the same promise** toward the transport; there is no need to allocate an independent Promise if the outbound operation does not change in multiplicity or outcome semantics.

~~~java
// Example handler responsible for transforming String into a ByteBuf.
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg, ChannelPromise promise) {
    if (!(msg instanceof String)) {
        ctx.write(msg, promise);
        return;
    }

    // Production code must apply exception and buffer-ownership rules
    // at each step, as standard Netty encoders do.
    ByteBuf encoded = io.netty.buffer.Unpooled.copiedBuffer(
        (String) msg, java.nio.charset.StandardCharsets.UTF_8);

    ctx.write(encoded, promise); // Outbound receives ownership of encoded.
}
~~~

This snippet illustrates a single-message transformation path; for production encoders, prefer **MessageToByteEncoder/MessageToMessageEncoder** and enforce data size limits. If an exception happens after allocating yet before handing off the ByteBuf, release the buffer still owned by the handler; once handed off successfully, never release that same reference yourself.

### Rejecting a Message: Do Not Forward, Yet Always Complete the Promise

If an outbound handler's validator detects an invalid message, it **owns the branch terminating the operation here**. Two actions are required:

1. **Release** the message if it is a reference-counted object the handler received and decided not to forward.
2. **Complete the Promise with failure**, clearly reporting that this write was not accepted.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;

final class LimitOutboundHandler extends ChannelOutboundHandlerAdapter {
    private final int maxChars;

    LimitOutboundHandler(int maxChars) {
        this.maxChars = maxChars;
    }

    @Override
    public void write(ChannelHandlerContext ctx,
                      Object msg, ChannelPromise promise) {
        if (msg instanceof String
                && ((String) msg).length() > maxChars) {
            ReferenceCountUtil.release(msg); // No-op for String.
            promise.tryFailure(new IllegalArgumentException(
                "Outbound message exceeds maxChars=" + maxChars));
            return; // Do not forward to encoder/transport.
        }
        ctx.write(msg, promise);
    }
}
~~~

In this snippet, **String** is not reference-counted so release is a no-op. Nonetheless, calling **ReferenceCountUtil.release(msg)** demonstrates an obligatory rule if the validator later rejects a ByteBuf or another **ReferenceCounted** object.

**Caution on limit definitions:** **String.length()** counts UTF-16 code units, not UTF-8 bytes sent over the wire. If the policy is "at most N bytes," measure length **after encoding** or enforce the byte limit at the codec step. When a validator rejects data due to a business rule, supply an appropriate cause without losing the caller's promise.

### Never "Drop Silently"

~~~java
// WRONG: both leaks ByteBuf if msg is reference-counted,
// and risks leaving the caller's ChannelFuture unfinished forever.
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg, ChannelPromise promise) {
    if (shouldDrop(msg)) {
        return;
    }
    ctx.write(msg, promise);
}
~~~

If business requirements genuinely permit "drop and treat as handled," the handler must **release the still-owned message** and **complete success per the published contract**. Yet **never report success for a message the caller expects to be written to the socket**. When dropping means rejecting, use **failure**.

## 6. ChannelPromise Ownership Is Tied to Message Ownership

Inside an outbound handler, Netty passes you both:
- **msg:** the object to write; possibly a String, ByteBuf, DatagramPacket, or application-defined message.
- **promise:** the outcome state the caller is watching.

When you **forward** via **ctx.write(msg, promise)**, you normally **hand over both message processing responsibility and completion authority** to preceding layers. When you **hold it for asynchronous execution**, you must keep the message valid and ensure the promise completes on all paths: success, failure, timeout, Channel close, and executor rejection.

| Processing Branch | Message Ownership | Promise Ownership |
| --- | --- | --- |
| Normal forward | Transferred downstream | Downstream/transport completes |
| Blocked due to validation failure | Handler releases if needed | Handler calls **tryFailure** |
| Intentionally consumed per contract | Handler releases or retains validly | Handler completes based on actual processing result |
| Dispatched to another worker | Retain/copy/hold per contract | Worker or coordinator returns result to proper owner to complete |
| Split into multiple writes | Each child write owns an appropriate message | Original promise completes based on aggregate |
| Channel closes while pending | Must release messages still owned by handler | Complete failure/cancel per policy and clean up pending state |

### ByteBuf Must Never Be Double-Released

A ByteBuf uses **reference counting**. If a handler only forwards:

~~~java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg, ChannelPromise promise) {
    ctx.write(msg, promise);
    // Do not call ReferenceCountUtil.release(msg) here:
    // ownership was transferred into the outbound pipeline.
}
~~~

If a handler rejects a ByteBuf:

~~~java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg, ChannelPromise promise) {
    if (isInvalid(msg)) {
        ReferenceCountUtil.release(msg);
        promise.tryFailure(
            new IllegalArgumentException("Invalid payload"));
        return;
    }
    ctx.write(msg, promise);
}
~~~

**isInvalid** here is an application-provided validation method. Transfer or release must be decided accurately; never touch the buffer after handing it outbound. When a write Future reports failure, do not release a buffer already under the transport's responsibility unless an API of yours explicitly retains ownership.

### Do Not Hold msg Indefinitely When Writes Are Delayed

For example, a handler waits for TLS establishment or write readiness before forwarding data. If it queues **ByteBuf + ChannelPromise**, the handler must:

- Bound queue byte size and element count.
- If the Channel closes, fail/cancel the promises and release every ByteBuf still in the queue.
- Never forward an already-released message.
- Ensure that when **handlerRemoved** or **channelInactive** occurs, held Promises are not left hanging.
- Never confuse **SSL handshake** outcome with **write** outcome. Handshake success is only a precondition to start sending, not proof the message finished writing.

**Backpressure** is not solved automatically just by having a ChannelPromise: you must monitor **Channel.isWritable()**, **channelWritabilityChanged**, and **WriteBufferWaterMark**, limit in-flight work, and pause producers when needed.

## 7. Different Result Layers: Enqueue, Write, and Business Confirmation

A common source of bugs is using one promise to represent **multiple events with distinct meanings**.

~~~text
Application sends request
    |
    +-- [A] Request accepted/enqueued by application
    |
    +-- [B] Netty completes write/flush per transport contract
    |
    +-- [C] Peer received and read data
    |
    +-- [D] Peer processed/committed business logic
    |
    +-- [E] Peer sent response/ACK, client finished decoding
~~~

A write operation's **ChannelPromise** corresponds to **[B]**, and does not confirm [C], [D], or [E]. Even a TCP ACK, when present, does not mean the application committed data. Even if Netty's write succeeds, a network outage right afterward can leave the peer's side-effect state **indeterminate** to the client.

Order-placement client example:

~~~text
writeFuture SUCCESS
  ≠ Order was created
  ≠ Server definitely did/didn't commit
  ≠ Client will receive a response

requestResponseFuture SUCCESS
  = Application received and processed a response matching requestId
  (though verification level and business semantics still depend on protocol)
~~~

A safe design should include:
- **writeFuture** to track the outbound operation.
- **requestId / correlationId** to match responses.
- **idempotency key** for side-effecting operations to prevent duplicate execution.
- **request timeout** and a reconciliation mechanism for indeterminate outcomes.
- A separate **Promise<Response>** or CompletableFuture<Response> for the business result.

**Never "promote" a write promise into business confirmation** by calling setSuccess from a business handler immediately after enqueuing. That alters the outcome's meaning and misleads callers.

## 8. One Message Split into Multiple Writes: PromiseCombiner

An outbound handler can turn one message into **multiple writes**. For example, a large payload is split into two consecutive byte chunks before reaching the transport. In that case:

- **Never pass the same incomplete ChannelPromise to both ctx.write calls**, because the two operations can complete separately and race over the same outcome.
- **Never report originalPromise success after the first write**, because the second chunk might fail.
- Create **child Futures/Promises** for each write, then complete **originalPromise** once the aggregated outcome is known.

Netty provides **io.netty.util.concurrent.PromiseCombiner** to aggregate multiple Futures into one Promise, per the appropriate API version.

~~~java
// Illustrating inside a ChannelOutboundHandler.write(...):
// first, second are two valid ByteBufs newly created and owned by the handler.
// originalPromise is the ChannelPromise received from upstream.
PromiseCombiner combiner = new PromiseCombiner(ctx.executor());

combiner.add(ctx.write(first));
combiner.add(ctx.write(second));

// Must call finish after all child futures have been added.
// PromiseCombiner completes originalPromise based on the child futures.
combiner.finish(originalPromise);
~~~

**Note:** This snippet sits inside **write(ctx, msg, originalPromise)** and is not a standalone program. You must import **io.netty.util.concurrent.PromiseCombiner**, ensure two valid ByteBufs are created/sent, and handle exceptions during allocation/handoff. **PromiseCombiner** has executor constraints; perform `add`/`finish` calls from the executor required by the combiner, typically **ctx.executor()** when the handler is invoked on it.

If one child write succeeds while the other fails, the aggregate Future normally finishes with failure **once all children have been tracked per the combiner's contract**. This **does not guarantee the peer did not receive the already-written part**. The protocol needs framing/sequencing and partial-transmission handling if message atomicity matters.

### Distinguishing Two Ways of Splitting Data

**Splitting one logical message into multiple outbound ByteBufs:** use child writes and one aggregate Promise if the caller wants a single outcome.

**Placing multiple independent messages into the outbound buffer:** each message gets its **own ChannelFuture**; you can call write multiple times and then flush once to batch the writes. Never share one Promise across independent business messages if the caller needs per-message outcomes.

~~~java
// Two independent operations, each observed by its own Future.
ChannelFuture first = channel.write("A\n");
ChannelFuture second = channel.write("B\n");
channel.flush();

first.addListener((ChannelFutureListener) f -> {
    if (!f.isSuccess()) System.err.println("A failed: " + f.cause());
});
second.addListener((ChannelFutureListener) f -> {
    if (!f.isSuccess()) System.err.println("B failed: " + f.cause());
});
~~~

The two writes are issued in call order from **the same thread in this design**. If multiple producer threads write concurrently, actual queue order depends on contention; applications with strict business ordering requirements need explicit coordination.

## 9. Cancellation and voidPromise: Cases Not to Confuse

### Cancelling a Future Does Not Retract Already-Sent Bytes

**ChannelPromise** has a cancelled state. Cancelling a Future can be observed by Netty to avoid starting an unexecuted step, yet it **does not guarantee data already queued/written to the transport or sent to the peer is retracted**.

In an application with a request deadline:
- Expiry can complete the request's **Promise<Response>** with timeout.
- If the write has not started and a safe removal mechanism exists, the application may attempt to cancel the operation.
- If bytes were already sent, business state may be UNKNOWN; reconcile instead of concluding "cancel succeeded means server did not process it."
- If another thread already completed the Promise first, **tryFailure** or **cancel** can no longer change the outcome.

**Never reuse a cancelled/failed ChannelPromise for a new write.** Each operation requires its own Future/Promise and ownership.

### What Is voidPromise?

Netty has **ctx.voidPromise()** or **channel.voidPromise()** for when the caller **intentionally skips tracking outcomes via a Future**. A void promise does not provide normal completion tracking for registering listeners or awaiting completion like a standard ChannelPromise.

~~~java
// Used intentionally on an appropriately designed fire-and-forget path.
ctx.writeAndFlush(message, ctx.voidPromise());
~~~

**Do not use voidPromise** if:
- You need to know whether the write succeeded or failed.
- You need to complete a caller's request Future.
- You need accurate failure detection to close the Channel, retry, or release pending state.
- An upstream promise is waiting that the handler must propagate.

Void promises have their own error reporting behavior depending on how Netty handles them, yet they are **no substitute for a reliable Future with listeners and `cause()`**. Default to standard Future/Promise; consider voidPromise only after measuring overhead and establishing an alternative error-observation strategy.

An outbound handler intending to observe a promise with **addListener** must check **promise.isVoid()** first; never try to attach a listener to a void promise. Additionally, when using **PromiseCombiner**, aggregate into a **normal completable promise**, never a void promise.

## 10. Java Netty Example: Observing and Rejecting Outbound Safely

The TCP echo server example below uses **Netty 4.1.x** and a UTF-8 line protocol. Each response passes through two outbound handlers:

1. **LimitOutboundHandler** checks String length before sending; if out of bounds, releases the message if needed and calls **promise.tryFailure**.
2. **WriteMetricsHandler** attaches a listener to the **same promise** to record outcomes; it does not complete the promise itself.
3. **StringEncoder** converts Strings to ByteBufs; the transport resolves write completion normally.

### Runnable Server Code

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.ReferenceCountUtil;

import java.nio.charset.StandardCharsets;

public final class ChannelPromiseEchoServer {
    static final class WriteMetricsHandler
            extends ChannelOutboundHandlerAdapter {
        @Override
        public void write(ChannelHandlerContext ctx, Object msg,
                          ChannelPromise promise) {
            long startedAt = System.nanoTime();

            // Listener only observes, does not interfere with completion.
            if (!promise.isVoid()) {
                promise.addListener((ChannelFutureListener) future -> {
                    long elapsed = System.nanoTime() - startedAt;
                    if (future.isSuccess()) {
                        System.out.println("write OK, elapsedNs=" + elapsed);
                    } else {
                        System.err.println("write FAILED: " + future.cause());
                    }
                });
            }

            ctx.write(msg, promise); // Same promise toward Head.
        }
    }

    static final class LimitOutboundHandler
            extends ChannelOutboundHandlerAdapter {
        private final int maxChars;

        LimitOutboundHandler(int maxChars) {
            this.maxChars = maxChars;
        }

        @Override
        public void write(ChannelHandlerContext ctx, Object msg,
                          ChannelPromise promise) {
            if (msg instanceof String
                    && ((String) msg).length() > maxChars) {
                ReferenceCountUtil.release(msg);
                promise.tryFailure(new IllegalArgumentException(
                    "Response longer than " + maxChars + " characters"));
                return;
            }
            ctx.write(msg, promise);
        }
    }

    static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String request) {
            ctx.writeAndFlush("echo: " + request + "\n")
               .addListener((ChannelFutureListener) future -> {
                   if (!future.isSuccess()) {
                       System.err.println(
                           "Response write failed: " + future.cause());
                       // Depending on policy, may close the Channel.
                       future.channel().close();
                   }
               });
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Inbound error: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(2048))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("metrics", new WriteMetricsHandler())
                            .addLast("limit", new LimitOutboundHandler(128))
                            .addLast("echo", new EchoHandler());
                    }
                });

            // sync() only on the startup main thread.
            Channel server = bootstrap.bind("127.0.0.1", 8080)
                                      .sync().channel();
            System.out.println("Echo server on 127.0.0.1:8080");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

For the exercise, use Netty modules at a single maintained **4.1.x** version or the **io.netty:netty-all** dependency from a maintained 4.1.x release. Open another terminal and run **nc 127.0.0.1 8080** (if netcat is available), type **xin chao**, and press Enter. Expected result: **echo: xin chao**.

If you send a line making the response longer than 128 characters, **LimitOutboundHandler** rejects the write. **EchoHandler** observes the future failure and closes the connection per the example's policy. Because LimitOutboundHandler stands **after** WriteMetricsHandler in inbound pipeline order, outbound from EchoHandler goes through **limit before metrics**; a request rejected at limit means **WriteMetricsHandler does not see this write**. EchoHandler still sees the failure thanks to the Future of the write call itself.

**An important detail:** The fact that a metrics handler does not see an operation does not mean the caller's Future was lost. The Promise was completed with failure by **LimitOutboundHandler**, so the caller/listener still receives the outcome.

### Outbound Path Analysis

~~~text
HEAD (socket)
   -> StringEncoder
   -> WriteMetricsHandler
   -> LimitOutboundHandler
   -> EchoHandler
TAIL

EchoHandler.ctx.writeAndFlush(String)
   |
   v
LimitOutboundHandler.write
   |-- too long -> release msg -> promise.tryFailure(error) -> STOP
   |
   +-- valid -> ctx.write(msg, samePromise)
                  |
                  v
             WriteMetricsHandler.write
                  |-- promise.addListener(...)
                  +-- ctx.write(msg, samePromise)
                          |
                          v
                    StringEncoder -> ByteBuf -> transport
                                               |
                                               +-- complete promise
~~~

No new promise is created, and **setSuccess** is never called in metrics or limit after forwarding. The pipeline naturally delivers the completion of the same ChannelPromise to all registered listeners.

## 11. Testing ChannelPromise with EmbeddedChannel

**EmbeddedChannel** lets you inspect outbound messages, Future completion, and post-encoder data types in memory. The tests below use **JUnit 5** alongside **LimitOutboundHandler** from Section 10. Place the test in the same package as the server class or adjust visibility accordingly.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.*;

class ChannelPromiseTest {
    @Test
    void successfulWriteCompletesPromiseAndEncodesByteBuf() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new ChannelPromiseEchoServer.LimitOutboundHandler(8)
        );

        try {
            ChannelPromise promise = channel.newPromise();

            // Outbound from Tail through LimitOutboundHandler then StringEncoder.
            channel.writeAndFlush("OK\n", promise);
            channel.runPendingTasks();

            assertTrue(promise.isDone());
            assertTrue(promise.isSuccess());
            assertNull(promise.cause());

            ByteBuf encoded = channel.readOutbound();
            assertNotNull(encoded);
            try {
                assertEquals("OK\n",
                    encoded.toString(StandardCharsets.UTF_8));
            } finally {
                // Test takes ownership of ByteBuf and must release it.
                encoded.release();
            }
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void validationFailureCompletesPromiseWithoutOutboundLeak() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new ChannelPromiseEchoServer.LimitOutboundHandler(8)
        );

        try {
            ChannelPromise promise = channel.newPromise();
            channel.writeAndFlush("TOO-LONG\n", promise);
            channel.runPendingTasks();

            assertTrue(promise.isDone());
            assertFalse(promise.isSuccess());
            assertFalse(promise.isCancelled());
            assertInstanceOf(IllegalArgumentException.class,
                promise.cause());
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void promiseOnlyAcceptsOneTerminalOutcome() {
        EmbeddedChannel channel = new EmbeddedChannel();
        try {
            ChannelPromise promise = channel.newPromise();
            assertTrue(promise.tryFailure(
                new IllegalStateException("first")));
            assertFalse(promise.trySuccess());
            assertTrue(promise.isDone());
            assertFalse(promise.isSuccess());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Meaning:**
- Valid write: Future succeeds, output is a **ByteBuf** encoded by StringEncoder, and the test releases it.
- Rejected write: **LimitOutboundHandler** does not forward yet still completes the Future with failure; no outbound ByteBuf is left stranded in the queue.
- Promise completed twice: the first branch wins; the second returns false without overwriting.
- **EmbeddedChannel** verifies pipeline logic, not real TCP sockets, kernel backpressure, or when data reaches a peer.

**JUnit compatibility:** **assertInstanceOf** is available in modern JUnit Jupiter versions; if your test environment uses an older JUnit, replace it with **assertTrue(promise.cause() instanceof IllegalArgumentException)**.

### Dedicated Test for a Handler That Drops the Promise

In a diagnostic test, you can create a **ChannelOutboundHandlerAdapter** that intentionally consumes a message without completing the Promise. After calling write, **isDone()** stays false even though the caller expects an outcome. This test demonstrates a handler broken in **completion ownership**; never ship such a handler to production.

For **ByteBuf** messages, even an intentional failure test must release the object if the handler consumed it, avoiding turning a hanging-promise test into an unintended memory-leak test.

## 12. One Request Has Two Futures: Write and Response

When a client communicates asynchronously, a **ChannelFuture** to know the write result and a **Promise<Response>** to know the server's reply can coexist. This separates outcome responsibilities by layer.

~~~mermaid
sequenceDiagram
    participant Client as Client app
    participant Channel as Netty Channel
    participant Server as Remote server
    Client->>Channel: writeAndFlush(request)
    Channel-->>Client: ChannelFuture
    Note over Client: Watch for write failure
    Channel->>Server: request bytes
    Server-->>Channel: response with correlationId
    Channel-->>Client: inbound handler completes Promise<Response>
~~~

Illustrative Netty Promise sketch for a business outcome:

~~~java
// Inside client handler, assuming all accesses to pending map run
// on the handler's executor. requestId is unique per session.
Promise<String> responsePromise = ctx.executor().newPromise();
pending.put(requestId, responsePromise);

ScheduledFuture<?> timeout = ctx.executor().schedule(() -> {
    Promise<String> waiting = pending.remove(requestId);
    if (waiting != null) {
        waiting.tryFailure(new TimeoutException(
            "No response received before deadline"));
    }
}, 3, TimeUnit.SECONDS);

// Cancel timer when responsePromise completes via any branch.
responsePromise.addListener(done -> timeout.cancel(false));

ChannelFuture writeFuture =
    ctx.writeAndFlush(encodeRequest(requestId, payload));
writeFuture.addListener((ChannelFutureListener) f -> {
    if (!f.isSuccess()) {
        Promise<String> waiting = pending.remove(requestId);
        if (waiting != null) {
            waiting.tryFailure(f.cause());
        }
    }
});

// In inbound callback once response is decoded and requestId verified:
// Promise<String> waiting = pending.remove(responseId);
// if (waiting != null) waiting.trySuccess(responseBody);
~~~

**This is a handler-level sketch, not a complete program.** Names **pending**, **requestId**, **payload**, **encodeRequest**, **responseId**, and **responseBody** are supplied by the application. If the response arrives from a handler on a different executor, marshal operations on **pending map** back to the right executor. If **ctx.writeAndFlush** can throw synchronously before returning a Future, the corresponding cleanup path must also complete Promise<Response> and remove the pending entry.

**Important:** When write fails or times out, do not automatically conclude the server never received or executed the request. For example, in an order-creation transaction, use an **idempotency key** for safe retries and a **status lookup API** to reconcile indeterminate outcomes.

**Where to place timeouts?** Write timeouts guard an outbound path taking too long; **request deadlines** measure waiting for a business response. They measure different things and should not replace each other.

## 13. Common Errors and How to Fix Them

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| ChannelFuture stays pending forever | Outbound handler swallowed write without forwarding/completing | Explicitly forward or complete with success/failure |
| Caller sees success too early | Handler called setSuccess before transport handled it | Never self-complete when just forwarding; pass same promise |
| IllegalStateException on setSuccess | Promise already completed on another branch | Audit ownership; use trySuccess/tryFailure when races are valid |
| Original future hangs even though downstream wrote | Handler created ctx.newPromise and abandoned original promise | Forward same promise, or bridge/aggregate child futures |
| Two-chunk write gives caller success after first chunk | Same promise misused or early self-success | Create child futures, aggregate with PromiseCombiner |
| ByteBuf double-released | Forwarded and also released, or released again in error listener | Identify exact ownership transfer point |
| Direct memory grows when validator rejects | Handler did not forward yet forgot to release ReferenceCounted msg | ReferenceCountUtil.release when consuming/dropping |
| Write skips encoder | Encoder placed after ctx.write location or called from wrong point | Trace outbound TAIL→HEAD, fix handler ordering |
| Handler calls ctx.channel().write inside write override | Path restarts from Tail, risking infinite loop | Use ctx.write(msg, promise) to move toward Head |
| Write error missing in exceptionCaught | Only watching pipeline exceptions | Observe write Future separately |
| isDone() mistaken for success | Confusing terminal state with success | Check isSuccess/cause/isCancelled |
| Cancelled future assumed to mean data unsent | Cancellation does not undo already-sent TCP | Use ACKs, idempotency, and reconciliation |
| voidPromise removes diagnostics | Used fire-and-forget on critical path | Use ChannelFuture/ChannelPromise with listeners |
| Multiple producers cause out-of-order writes | Race across external threads | Serialize emissions or use sequence IDs |
| Handler blocks EventLoop inside listener | Called sync/get, DB, or heavy synchronous logging | Offload boundedly and never block I/O executor |
| Channel closed yet pending app Promise never completes | Forgot to clean map/timers in channelInactive | tryFailure/cleanup all pending requests per contract |

## 14. Design Checklist and Practice Exercises

**Checklist when implementing ChannelOutboundHandler:**

1. Does the handler **forward** the message or **terminate the operation** here? Are both paths clearly separated?
2. When forwarding, does it use **ctx.write(msg, originalPromise)** instead of creating a new promise or calling Channel.write from Tail?
3. When rejecting/dropping, does it **release the message** still owned by the handler and **complete the promise** with the right outcome?
4. Are there **double-completion** scenarios from timeout/close/response or late callbacks? When should trySuccess/tryFailure be used?
5. If turning one message into multiple writes, does originalPromise reflect **all** child writes?
6. Is **write Future** mistakenly treated as proof the server committed business logic?
7. Is **ByteBuf ownership** clear across workers, encoders, TLS, and transport?
8. Are Future listeners fast, non-blocking, and free of assumptions about a fixed caller thread?
9. Are queue bounds, pending message limits, timeouts, and backpressure in place?
10. Are success, validation failure, Channel closure, and request timeout all tested?

**Exercises:**

1. Compare **ChannelFuture** and **ChannelPromise**. Why does the caller normally only need observation capability?
2. An outbound handler only logs, then calls **promise.setSuccess()** and **ctx.write(msg,promise)**. Identify two logic bugs.
3. A handler creates **ctx.newPromise()** to forward while dropping originalPromise. What will the caller observe? How do you fix it?
4. Write a handler rejecting ByteBufs larger than 4096 bytes, guaranteeing single release and failure completion.
5. Add **WriteMetricsHandler** to an EmbeddedChannel test. Observe the metric callback count and the failure path.
6. Produce two child writes from one String, using **PromiseCombiner** to complete originalPromise. Try simulating one child write failing.
7. Explain why a successful write Future does not prove an "order creation" request committed.
8. Compare **ChannelPromise.setFailure** and **tryFailure** when timeout and Channel close happen close together.
9. When a producer outside the EventLoop calls **channel.writeAndFlush**, what determines the listener thread? Why must blocking **sync()** not be called inside the listener?
10. Design a **requestId → Promise<Response>** map with deadlines, channelInactive cleanup, idempotency keys, and protection against requestId reuse.
11. A client fails the TLS handshake. Distinguish failures of the handshake Future, write Future, and response Future.
12. Write an EmbeddedChannel test that catches an outbound handler forgetting to forward the promise, then fix it so all paths complete.

**Key takeaway:** **ChannelFuture is observation authority; ChannelPromise is completion authority**. Every outbound operation needs one reliable completion path. A forwarding-only handler must pass **the same promise**, a rejecting handler must release the message and report failure, and a handler splitting writes must aggregate child futures before completing the original promise. **Promise completion does not mean the peer executed business logic**: always separate write results from response results, keep the EventLoop unblocked, and test error paths so Futures never hang and ByteBufs never leak.

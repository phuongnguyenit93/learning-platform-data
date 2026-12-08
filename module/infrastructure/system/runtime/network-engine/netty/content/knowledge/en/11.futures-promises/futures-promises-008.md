# Combining Multiple Asynchronous Operations and Handling Errors

## 1. One Request May Require Multiple Asynchronous Outcomes

In Netty, a single operation such as `connect()`, `writeAndFlush()`, or a TLS handshake is often not the entire work of a request. A gateway may need to authenticate, query data from two services, aggregate the results, write a response, and handle the possibility of any stage failing or timing out.

~~~text
Client -> Netty ChannelPipeline -> Handler
                                    |
                                    +-- User Service (async) ------+
                                    |                              |
                                    +-- Permission Service (async) +--> combine
                                                                       |
                                                       +---------------+------------+
                                                       |                            |
                                                   Success                        Failure
                                                       |                            |
                                                 Encode + write               Error policy
                                                       |                            |
                                                ChannelFuture                  Respond / close
~~~

**Asynchronous composition** expresses completion relationships between operations *without holding a thread waiting*. When one operation depends on the previous one's output, use a **sequential chain**. When multiple operations are independent, run them concurrently and **fan-in their results**.

This lesson belongs to the **Futures and Promises** chapter of **RUNTIME_NETWORK_ENGINE_NETTY**. It ties together TCP/UDP client/server design, `EventLoop`, `Channel`, pipeline/codecs, TLS, `ByteBuf` management, backpressure, and `EmbeddedChannel` testing. A sound asynchronous design must answer four questions:

1. Which operation must finish before the next can begin?
2. When is the overall job considered successful?
3. How are errors, cancellations, and timeouts propagated, recorded, and cleaned up?
4. Where do callbacks execute so the I/O EventLoop never stalls?

## 2. Distinguishing Future, Promise, and ChannelFuture

Netty 4.x provides these abstractions:

| Type | Purpose | Example |
| --- | --- | --- |
| `io.netty.util.concurrent.Future<V>` | Observe pending/completed results, failures, and cancellation | A task running on an EventExecutor |
| `io.netty.util.concurrent.Promise<V>` | A Future with APIs to **set the outcome** | Aggregating two service calls |
| `ChannelFuture` | Future for a Channel operation; success type is usually `Void` | `connect()`, `bind()`, `writeAndFlush()`, `close()` |
| `ChannelPromise` | Channel Future that also allows reporting success/failure | Aggregate future for a sequence of writes |
| Java `CompletableFuture<V>` | Combine outcomes of Java tasks or async services | `allOf()`, `thenCompose()`, `whenComplete()` |
| Netty `PromiseCombiner` | Aggregate multiple Netty Futures into one Promise | Two write operations must both succeed |

**Future is observation authority; Promise is completion authority.** Netty returns a Future to the caller while owning when the actual network operation finishes. The application must never force success on a `ChannelFuture` controlled by Netty.

~~~java
// Caller observes outcome.
ChannelFuture connected = bootstrap.connect("127.0.0.1", 9000);

// When building a custom composite operation, the application owns the Promise.
ChannelPromise total = channel.newPromise();

// Example Promise with a String result, bound to an EventExecutor:
Promise<String> task = eventLoop.newPromise();
~~~

`ChannelPromise` fits representing a chain of Channel operations; general `Promise<V>` fits when the result has a business value of type V. Do not force every business operation to use `ChannelPromise` if it does not truly represent a channel operation.

## 3. Terminal States and Listeners

A Future has four logical states:

~~~text
                   PENDING
                 /    |    \
                v     v     v
             SUCCESS FAILURE CANCELLED
                 \     |     /
                  TERMINAL
           (cannot complete a second time)
~~~

| API | How It Is Used |
| --- | --- |
| `isDone()` | Completed in one of the three terminal outcomes |
| `isSuccess()` | Completed successfully |
| `isCancelled()` | Cancelled |
| `cause()` | Failure cause if any |
| `addListener(...)` | Notified when the Future finishes |
| `promise.setSuccess(value)` | Completes with success; may throw if already finished |
| `promise.trySuccess(value)` | Attempts success; returns `false` if already resolved |
| `promise.setFailure(cause)` | Completes with failure; may throw if already finished |
| `promise.tryFailure(cause)` | Attempts failure; use when branches may race |

Never treat `cause() == null` as proof of success if the Future is still pending or was cancelled. Check the proper state methods.

Example tracking a write operation:

~~~java
ChannelFuture write = channel.writeAndFlush("PONG\n");

write.addListener((ChannelFutureListener) done -> {
    if (done.isSuccess()) {
        recordWriteSuccess();
    } else if (done.isCancelled()) {
        recordWriteCancellation();
    } else {
        recordWriteFailure(done.cause());
    }
});
~~~

The `record...()` methods belong to the application and must be short and non-blocking. Netty notifies listeners even if the Future completed before the listener was attached.

**Write future success does not mean the peer application read, persisted, or processed the data.** If business confirmation is required, the protocol must have its own response/acknowledgment.

## 4. Why Must You Never Wait on a Future on the EventLoop?

Netty callbacks normally run on the EventLoop or the executor assigned to the handler/channel. Calling `sync()`, `await()`, or `get()` to wait for an incomplete Future inside a handler can hold up the I/O-coordinating thread itself.

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, String msg) throws Exception {

    ChannelFuture f = ctx.writeAndFlush("ACK\n");
    f.sync();   // WRONG: risks blocking the EventLoop / deadlock.
    nextStep();
}
~~~

Replace with:

~~~java
ctx.writeAndFlush("ACK\n")
    .addListener((ChannelFutureListener) result -> {
        if (result.isSuccess()) {
            smallNonBlockingNextStep();
        } else {
            handleError(result.cause());
        }
    });
~~~

If a callback makes synchronous JDBC calls, blocking RPCs, `Thread.sleep()`, `Future.get()`, or CPU-heavy work, the system can still stall even though it "used a listener."

Improper `sync()`/`await()` calls can cause Netty to throw `BlockingOperationException`; never rely on that exception as your sole safeguard. Use async composition APIs or a dedicated executor for blocking work.

**Practical exception:** the `main` thread may call `bootstrap.bind(port).sync()` to confirm startup and then `serverChannel.closeFuture().sync()` to wait until the application stops. That is a lifecycle management thread, not an I/O EventLoop.

## 5. Sequential Chaining: Write B Only After A Succeeds

Suppose a server must send `WELCOME\n` and only send `READY\n` **after Netty reports that writing WELCOME succeeded**:

~~~text
write WELCOME
      |
      +-- failed/cancelled --> combined failed/cancelled
      |
      +-- success ---------> write READY
                                   |
                             +-----+-------+
                             |             |
                           success       failure
                             |             |
                         combined OK   combined error
~~~

This is **sequencing**, distinct from issuing two consecutive writes without checking the first one's outcome.

### Complete Code: Two Sequential Writes

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelPromise;

public final class SequentialWrites {

    public static ChannelFuture welcomeThenReady(Channel channel) {
        ChannelPromise combined = channel.newPromise();

        ChannelFuture first = channel.writeAndFlush("WELCOME\n");
        first.addListener((ChannelFutureListener) firstDone -> {
            if (!firstDone.isSuccess()) {
                if (firstDone.isCancelled()) {
                    combined.cancel(false);
                } else {
                    combined.tryFailure(firstDone.cause());
                }
                return;
            }

            // If caller already cancelled composite, do not start next step.
            if (combined.isDone()) {
                return;
            }

            ChannelFuture second = channel.writeAndFlush("READY\n");
            second.addListener((ChannelFutureListener) secondDone -> {
                if (secondDone.isSuccess()) {
                    combined.trySuccess();
                } else if (secondDone.isCancelled()) {
                    combined.cancel(false);
                } else {
                    combined.tryFailure(secondDone.cause());
                }
            });
        });
        return combined;
    }
}
~~~

This method writes outbound `String`s, so the channel's pipeline must contain a compatible `StringEncoder`. Calling `channel.writeAndFlush(...)` starts outbound from TAIL; the message passes through outbound encoders toward HEAD.

Properties to interpret accurately:

- If the first write fails, **the second write is never initiated**.
- If the second write fails, the composite fails, yet **the bytes from the first write may already have been sent**.
- If the caller cancels the composite while the first write is in flight, cancellation does not retract already-sent bytes; the example checks `isDone()` before starting the next stage.
- There is no atomic transaction spanning the two writes, and two Netty Futures alone do not prove the client processed either message.

If the protocol requires closing the connection when the composite fails:

~~~java
SequentialWrites.welcomeThenReady(channel)
    .addListener((ChannelFutureListener) done -> {
        if (!done.isSuccess()) {
            recordOperationFailure(done);
            done.channel().close();
        }
    });
~~~

`recordOperationFailure(...)` is an application hook. Closing on error is a protocol **policy**; not every business error requires closing the channel.

## 6. Fan-Out / Fan-In: Aggregating Multiple Netty Futures

For **independent** operations, the application can launch both and aggregate their outcomes:

~~~text
           +--> Future A --+
START -----+               +--> Aggregate Future
           +--> Future B --+
~~~

An aggregate Future usually represents "**all succeeded**" or "**any branch failed**," and you must define completion conditions and effects on still-running branches.

### PromiseCombiner for Two Write Operations

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;
import io.netty.util.concurrent.PromiseCombiner;

public final class CombinedWrites {

    public static ChannelFuture writeBoth(ChannelHandlerContext ctx) {
        // Called from a normal handler on the channel's proper EventLoop.
        ChannelPromise result = ctx.newPromise();
        PromiseCombiner combiner =
            new PromiseCombiner(ctx.executor());

        ChannelFuture partOne = ctx.write("PART-1\n");
        ChannelFuture partTwo = ctx.write("PART-2\n");

        combiner.add(partOne);
        combiner.add(partTwo);
        combiner.finish(result);
        ctx.flush();
        return result;
    }
}
~~~

Precondition: the pipeline has a `StringEncoder` toward HEAD from the calling context. `PromiseCombiner` collects the added futures; configuring the combiner must happen in the appropriate executor context—never call `add()`/`finish()` concurrently from multiple threads. Never add more Futures after `finish()`.

**Two writes on the same channel have their outcomes aggregated; it does not mean they run in parallel on the TCP wire.** Netty preserves byte order over the connection; the composite reports success after both writes complete successfully. If one write fails, the composite fails once the constituent futures settle per combiner behavior.

When broadcasting a message across **multiple channels**, `ChannelGroup` and `ChannelGroupFuture` may fit better, as different channels can belong to different EventLoops.

### PromiseCombiner Does Not Provide Rollback

If one branch finishes sending and the other fails, data already written to the wire does not vanish. For operations with side effects such as debiting funds or mutating state, you need application-level transactions/compensation or idempotency. Never use aggregate success/failure to imply system-wide atomicity.

## 7. Combining Two Async Services with CompletableFuture

At the business layer, a gateway may invoke two independent APIs and return a response only when both succeed. Java's `CompletableFuture.allOf(...)` fits this case.

Below is a **handler skeleton** using two genuinely async services and application DTO types:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, String request) {

    CompletableFuture<UserInfo> userFuture =
        userService.findAsync(request);

    CompletableFuture<Permissions> permissionFuture =
        permissionService.lookupAsync(request);

    CompletableFuture<Void> joined =
        CompletableFuture.allOf(userFuture, permissionFuture);

    joined.whenComplete((ignored, failure) -> {
        try {
            // Backend callback may run on a backend thread.
            // Dispatch short connection update/write back to Netty EventLoop.
            ctx.channel().eventLoop().execute(() -> {
                if (!ctx.channel().isActive()) {
                    return;
                }

                if (failure != null) {
                    ctx.writeAndFlush("ERROR\n");
                    return;
                }

                // Only read values in the successful allOf branch.
                // getNow does not wait on an incomplete future.
                UserInfo user = userFuture.getNow(null);
                Permissions permissions = permissionFuture.getNow(null);

                String response =
                    formatResponse(user, permissions) + "\n";
                ctx.writeAndFlush(response);
            });
        } catch (RejectedExecutionException shutdown) {
            recordRejectedCallback(shutdown);
        }
    });
}
~~~

`UserInfo`, `Permissions`, `userService`, `permissionService`, `formatResponse()`, and `recordRejectedCallback()` are application-defined. The snippet needs standard Java imports, and the pipeline must encode outbound Strings.

Key points:

- Both services must be genuinely async/non-blocking from the caller thread's perspective. A method returning `CompletableFuture` that blocks before returning the future **still blocks the EventLoop**.
- `allOf()` waits for all futures to complete; if any branch finishes exceptionally, `joined` also finishes exceptionally. It does not automatically roll back or cancel remaining branches.
- `whenComplete()` can execute on whichever thread completed the future, not necessarily the Netty EventLoop.
- If two backends finish out of request order, the application needs correlation IDs or an ordering coordinator per protocol.
- The response write future should still be observed if the application needs to handle write errors.

### When Composing by Dependency

If Permission Service **needs the user ID from User Service**, you cannot call them independently on the request and hope it works. Use sequential composition:

~~~java
CompletableFuture<Result> operation =
    userService.findAsync(request)
        .thenCompose(user ->
            permissionService.lookupByUserAsync(user.id())
                .thenApply(permissions ->
                    buildResult(user, permissions)));
~~~

`thenCompose()` flattens dependent futures, unlike blocking with `join()`. If `buildResult()` is CPU-heavy, specify an appropriate executor (such as `thenApplyAsync(..., cpuPool)`) rather than letting it run on the event loop by default.

## 8. Propagating Errors Without Losing the Root Cause

An operation chain can fail at several layers:

| Step | Example Error | Typical Reaction |
| --- | --- | --- |
| Connect/bind | Connection refused, port in use | Report network/startup error, conditional retry |
| TLS handshake | Invalid certificate, handshake timeout | Reject/close channel, never fall back to plaintext arbitrarily |
| Framing/codec | Oversized frame, invalid schema | Return protocol error or close per policy |
| Authentication | Invalid/expired token | Return auth error, block business execution |
| Async DB/RPC | Timeout, server error, open circuit breaker | Propagate failure, bounded retry if idempotent |
| Worker executor | Queue full, task rejected | Admission control, return BUSY or shed load per policy |
| Write | Channel inactive, outbound error | Record metric, close/clean up connection when appropriate |
| Client disconnect | Nowhere to send response | Cancel work if possible, clean up ownership |

Do not collapse everything into `new RuntimeException("failed")` and lose the original stack/cause. When failing a composite promise, pass `future.cause()` if valid, or wrap it with context while preserving the cause.

~~~java
if (step.isSuccess()) {
    combined.trySuccess();
} else if (step.isCancelled()) {
    combined.cancel(false);
} else {
    combined.tryFailure(step.cause());
}
~~~

Use this pattern only inside the listener of a completed Future. `trySuccess()`/`tryFailure()` are essential when timeouts, backend results, and client disconnects can arrive close together: only one branch wins completion. Losing branches remain responsible for cleaning up resources they hold.

**Never automatically retry immediately when write reports failure:** the peer may already have received part of the data. For side-effecting operations, use request IDs, idempotency, and separate confirmation.

## 9. Overall Timeout and Deadline Across Multiple Stages

A composite operation should define an **end-to-end deadline** instead of summing per-step timeouts unboundedly:

~~~text
request accepted                         deadline 500 ms
       |---------------------------------------|
          auth       query A/B       write
             \_______________________/
                   shared budget
~~~

Common timeouts:

- `ChannelOption.CONNECT_TIMEOUT_MILLIS` for the client connect phase.
- `SslHandler.handshakeFuture()` with handshake timeout when using TLS.
- `ReadTimeoutHandler`/`IdleStateHandler` for read/idle per application rules.
- `WriteTimeoutHandler` for detecting abnormally slow writes.
- **Business deadline** covering auth → RPC → response, usually coordinated manually.

A timeout marks that work exceeded its budget; **it does not mean side effects were rolled back**.

### Example Race Between Write and Deadline

The Java snippet below returns a composite `ChannelFuture`, failing when the deadline wins; in this example, the server closes the channel on timeout:

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelPromise;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class TimedWrite {

    public static ChannelFuture writeWithDeadline(
            Channel ch, Object message, long timeoutMillis) {

        ChannelPromise result = ch.newPromise();
        ChannelFuture write = ch.writeAndFlush(message);

        ScheduledFuture<?> timer = ch.eventLoop().schedule(() -> {
            if (result.tryFailure(
                    new TimeoutException("Write deadline exceeded"))) {
                ch.close(); // Policy of this example.
            }
        }, timeoutMillis, TimeUnit.MILLISECONDS);

        write.addListener((ChannelFutureListener) completed -> {
            timer.cancel(false);

            if (completed.isSuccess()) {
                result.trySuccess();
            } else if (completed.isCancelled()) {
                result.cancel(false);
            } else {
                result.tryFailure(completed.cause());
            }
        });
        return result;
    }
}
~~~

**Limitations of the example:** assumes the channel is registered to an active event loop and `schedule()` is not rejected. Production code must handle `RejectedExecutionException` on shutdown, validate timeouts, and cancel the timer if the caller cancels the promise when needed. A timeout cannot guarantee preventing the peer from receiving partial data.

Never let a timeout "report success" merely because no exception was observed; bind completion to the true status.

## 10. Cancellation Is Not Network Retraction or Rollback

`future.cancel(false)` can transition a cancellable Future to cancelled. Yet cancelling a Future **does not guarantee**:

- Pulling already-sent bytes back from a TCP socket.
- Retracting a UDP datagram already dispatched.
- Aborting an RPC that already reached the backend.
- Stopping blocking JDBC on a worker thread immediately.
- Automatically releasing `ByteBuf`s held separately by the application.

Therefore use **cooperative cancellation**:

1. When a request cancels/times out, mark the composite outcome as no longer needing a response.
2. Do not start subsequent stages once the promise is already completed/cancelled.
3. Ask the backend to cancel where supported and appropriate.
4. Ensure each stage cleans up its own resources even when its result is discarded.
5. Avoid writing responses to a closed channel.
6. Record already-applied outcomes if side effects require tracking.

An async pipeline must separate **application protocol state** from Future state. For instance, a money-transfer network Future being cancelled does not prove the backend transfer did not happen.

## 11. Separating Business Outcomes from Write Outcomes

Do not use a single promise with a vague "request done" meaning. Separate the milestones:

~~~text
queryFuture success:
   backend returned data

writeFuture success:
   write operation through Netty/transport completed

ackFuture success:
   peer sent a valid ACK for the corresponding request ID
~~~

These three milestones are distinct. A response may be written successfully yet the client disconnects before sending an ACK. Conversely, a business callback may arrive after the channel closed; at that point, do not write a response anymore.

If a protocol allows multiple in-flight requests on one TCP Channel, async results may finish **out of request-arrival order**. When ordered responses are required, use correlation IDs or a bounded reordering buffer. If out-of-order replies are permitted, the client must match responses to requests.

Using `channel.eventLoop().execute(...)` for short state updates and writes clarifies thread ordering; do not move heavy JDBC or CPU work onto the event loop just for "safety."

## 12. ByteBuf and Ownership When Chaining Multiple Futures

Chaining Futures does not automatically manage `ByteBuf` reference counts. For instance, an outbound buffer allocated ahead of time for a later step will leak if an earlier step fails and never uses it:

~~~java
ByteBuf next = Unpooled.copiedBuffer(
    "READY\n", StandardCharsets.UTF_8);

channel.writeAndFlush(first).addListener(done -> {
    if (!done.isSuccess()) {
        // If next was not handed to Netty yet, caller still owns it:
        next.release();
        return;
    }
    channel.writeAndFlush(next); // Transfer ownership.
});
~~~

This is an **illustrative skeleton**; ensure `first` also has clear ownership and handle listener/write anomalies. An easier-to-control approach: **allocate the next stage's ByteBuf only when that stage actually begins**.

| Situation | Who Must Release? |
| --- | --- |
| Inbound `SimpleChannelInboundHandler<ByteBuf>` default autoRelease | Handler/framework auto-releases after callback; copy/retain to keep longer |
| Handler holds retained duplicate for worker | Worker / new reference owner must release in `finally` |
| ByteBuf created but not yet written and stage cancelled | Caller still owns it and must release |
| ByteBuf handed to outbound pipeline | Follow outbound ownership contract; never double-release |
| Aggregate failure when branch A finished and branch B hangs | Clean up/cancel held results sensibly to avoid unbounded memory |
| Test reads ByteBuf from `EmbeddedChannel.readOutbound()` | Test receives ownership and must release |

With UDP, `DatagramPacket` also has reference-counted content. Do not drop sender/recipient details when converting to DTOs or retrying.

## 13. Backpressure: Pending Futures Are Also Load

An async API can launch requests rapidly while a backend is slow. If every request spawns two RPCs and 20,000 new requests arrive per second, the system may retain vast numbers of callbacks, buffers, and pending state objects.

Necessary limits:

- **In-flight limit** per channel and service-wide.
- **Bounded queue** for any executor required to run blocking JDBC/HTTP.
- **Timeout/deadline** to reclaim stalled state.
- **Admission control** when worker queues fill; do not spawn unbounded requests.
- **Outbound watermarks** via `Channel.isWritable()` / `channelWritabilityChanged()`.
- **Inbound limits** via frame decoders, `autoRead`, and business quotas.

`Channel.isWritable()` reflects pending outbound byte pressure; it **does not** measure queued RPC/DB tasks. Alongside writability, monitor pending Future counts, queue wait times, heap/direct memory, and EventLoop lag.

**CallerRunsPolicy trap:** when a worker pool fills up, the EventLoop calling `execute()` may end up running the blocking task itself. Use an explicit rejection policy and return BUSY or shed load instead of accidentally blocking the I/O thread.

## 14. TLS, TCP/UDP, and Future Semantics

### TLS Handshake

For TCP with TLS, `SslHandler.handshakeFuture()` signals the TLS phase. Never treat `channel.isActive()` as proof the handshake succeeded. If the handshake fails, transition the operation chain to failure and clean up; never arbitrarily fall back to plaintext when security policy mandates TLS.

~~~text
TCP connect future
       |
       v
TLS handshake future
       |
       +-- success -> application protocol
       +-- failure -> close / report / cleanup
~~~

### TCP Framing

TCP provides a **byte stream**, not request boundaries. `LineBasedFrameDecoder` or `LengthFieldBasedFrameDecoder` must precede handlers as required by the protocol. Write future success does not ensure the peer decoded the message if encoding/framing is misconfigured.

### UDP

The Future for sending a `DatagramPacket` is not delivery confirmation. UDP does not guarantee delivery, ordering, or retransmission. A business future awaiting a UDP ACK must be completed explicitly by the application based on reply messages, timeouts, request IDs, and retry/deduplication policies.

## 15. EmbeddedChannel: Testing Success and Failure Paths of a Chain

`EmbeddedChannel` lets you build an in-memory pipeline and test outputs, listener reactions, and failure paths without real sockets.

Below is a standalone test reusing `SequentialWrites.welcomeThenReady(...)` from Section 5. An outbound handler injects a failure to prove the second stage never starts when the first write fails.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.ReferenceCountUtil;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

public final class SequentialWritesCheck {

    private static void assertOutbound(
            EmbeddedChannel ch, String expected) {
        ByteBuf buf = ch.readOutbound();
        if (buf == null) {
            throw new AssertionError("Missing outbound " + expected);
        }
        try {
            String actual = buf.toString(StandardCharsets.UTF_8);
            if (!expected.equals(actual)) {
                throw new AssertionError(
                    "Expected " + expected + ", got " + actual);
            }
        } finally {
            buf.release(); // Test owns the read ByteBuf.
        }
    }

    static final class RejectWrites
            extends ChannelOutboundHandlerAdapter {
        @Override
        public void write(ChannelHandlerContext ctx,
                Object msg, ChannelPromise promise) {
            // Consume outbound message and report failure explicitly.
            ReferenceCountUtil.release(msg);
            promise.tryFailure(new IOException("forced write failure"));
        }
    }

    public static void main(String[] args) {
        EmbeddedChannel ok = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8));
        try {
            ChannelFuture combined =
                SequentialWrites.welcomeThenReady(ok);
            ok.runPendingTasks();

            if (!combined.isSuccess()) {
                throw new AssertionError(
                    "Composite should succeed", combined.cause());
            }
            assertOutbound(ok, "WELCOME\n");
            assertOutbound(ok, "READY\n");
            if (ok.readOutbound() != null) {
                throw new AssertionError("Unexpected extra write");
            }
        } finally {
            ok.finishAndReleaseAll();
        }

        EmbeddedChannel failed = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new RejectWrites());

        try {
            ChannelFuture combined =
                SequentialWrites.welcomeThenReady(failed);
            failed.runPendingTasks();

            if (combined.isSuccess() || combined.cause() == null) {
                throw new AssertionError("Composite should fail");
            }
            if (failed.readOutbound() != null) {
                throw new AssertionError("Rejected write escaped");
            }
        } finally {
            failed.finishAndReleaseAll();
        }

        System.out.println("PASS: success and failure paths");
    }
}
~~~

Points to note:

- `RejectWrites` sits closer to TAIL than `StringEncoder`, so outbound traveling from TAIL hits it first and gets rejected.
- When an outbound handler **consumes** a message itself, it must release it if reference-counted and complete `ChannelPromise` with failure; never abandon the promise and leave the caller waiting forever.
- The test releases every `ByteBuf` pulled via `readOutbound()`.
- The test verifies callback and pipeline logic in memory; it **does not** prove kernel TCP, real TLS handshakes, or production throughput.

## 16. Test Matrix for Multiple Asynchronous Operations

| Test | Expected Result |
| --- | --- |
| Both dependent writes succeed | Composite succeeds; correct message order and count |
| First write fails | Composite fails; second write is never started |
| Second write fails | Composite fails; do not assume first write rolled back |
| Caller cancels before next stage | Next stage is not started once cancellation is observed |
| Timeout and write completion arrive close together | Single terminal outcome; no double completion |
| RPC branch A fails while B is still running | Clear failure policy; B cancelled/cleaned up appropriately |
| Channel closes before backend returns | Never write response to closed channel; no leaks |
| Worker pool rejects task | Does not block EventLoop; appropriate rejection/load-shed response |
| `ByteBuf` payload allocated for unexecuted stage | Caller-held buffer is released |
| `PromiseCombiner` has one failing branch | Composite reflects failure; does not roll back written branch |
| TLS handshake fails | Does not process payloads as an authenticated connection |
| Write succeeds yet application ACK is missing | Do not falsely mark business request successful |
| UDP send succeeds yet datagram is lost | Deadline/ACK/retry if protocol requires |
| Two backends return results out of order | Response obeys protocol correlation/ordering |

### Integration Testing

To verify the full path, spin up a Netty TCP server on `127.0.0.1:0` for an OS-assigned ephemeral port, connect a real client, and verify connect, TLS if applicable, writes, responses/ACKs, closes, timeouts, and backpressure under load. When testing deadlines, do not demand millisecond precision from JVM timers; assert within tolerances and block only on the **test thread**, never the I/O EventLoop.

## 17. Common Pitfalls

| Wrong Practice | Consequence | Right Practice |
| --- | --- | --- |
| `sync()`/`await()` inside handler | Stalls EventLoop or deadlocks | Listeners/composition |
| `CompletableFuture.join()` right after async call | Turns async API into blocking | `thenCompose()`/`allOf()`/`whenComplete()` |
| Calling `promise.setSuccess()` right after `writeAndFlush()` | Reports success before write completes | Observe the write future |
| Ignoring `cause()` of failed stage | Loses root cause, hard to diagnose | Propagate contextualized errors |
| Two callbacks both calling `setSuccess()`/`setFailure()` | Double-completion error | Use `trySuccess()`/`tryFailure()` |
| Assuming cancelling Future retracts written bytes | Duplicate or wrong side effects | Application-level ACK/idempotency |
| Timing out and abandoning workers | Leaks, wasted tasks | Cooperative cancellation and cleanup |
| Treating `PromiseCombiner` as a transaction | Data may already be on the wire before failure | Separate business atomicity |
| Using `PromiseCombiner` across uncoordinated executors | Hard-to-control races/ordering | Coordinate on the appropriate single executor |
| Holding `ByteBuf` across unbounded Futures | Direct memory growth | Explicit ownership and memory budgets |
| Running blocking JDBC in a listener | EventLoop stalls | Offload to bounded pool |
| Treating write future success as peer ACK | Reports success with wrong semantics | Messages/ACKs with correlation IDs |
| Leaving in-flight RPC/future counts unbounded | Unbounded backlog and RAM growth | Admission control, deadlines |
| Writing out-of-order RPC completions blindly | Violates protocols requiring ordering | Reorder buffer / correlation IDs |
| Testing only the happy path | Misses race, timeout, and release bugs | Fault injection and test all branches |

## 18. Scenario Exercise

**Scenario:** A Netty gateway receives `GET_PROFILE` over TCP. It requires User Service and Permission Service, with a 500 ms SLA. The client may disconnect while both services are running.

1. **When can you fan out?** When the two services are independent; if permission lookup needs the user ID, chain with `thenCompose()`.
2. **Should you wait with `get(500, MILLISECONDS)` inside `channelRead0()`?** No. That can block the EventLoop.
3. **If one branch fails early while the other is still running, what should you do?** Define the completion rule, trigger best-effort cancellation, and clean up the other branch's result/resources.
4. **If timeout and success arrive nearly simultaneously, how do you ensure only one outcome is reported?** Use single-shot promise completion via `trySuccess()`/`tryFailure()` or an equivalent state machine.
5. **Does the Channel's `closeFuture` automatically cancel RPCs?** No. The application must coordinate cancellation and state cleanup on lifecycle events.
6. **If the write Future succeeds, has the client processed the profile?** Not proven. Needs a business ACK if required.
7. **If a retained `ByteBuf` is held while awaiting Permission Service, who releases it?** The component owning that reference must release it on success/failure/timeout/cancel.
8. **If permission fails after user service already performed a side effect, does failing the promise undo that side effect?** No. Needs idempotency/compensation or business-defined transactions.
9. **If using a thread pool for JDBC with an unbounded queue, is overload solved?** No. You need in-flight limits, bounded queues, timeouts, and rejection handling.
10. **If replacing TCP with UDP, does write future prove the peer received the datagram?** No. UDP guarantees neither delivery nor ordering.

### Checklist When Designing Futures/Promises

- [ ] Every Future has a clear completion meaning (connect, TLS, business, write, ACK).
- [ ] No blocking waits on the EventLoop via `sync()`, `await()`, `get()`, or `join()`.
- [ ] Sequential chaining used for dependencies, fan-out/fan-in for independent tasks.
- [ ] Composite success reported only when every precondition is verified.
- [ ] Failure causes propagated; failure, cancellation, and timeout distinguished.
- [ ] Try-complete APIs used wherever callbacks can race to finish.
- [ ] Overall deadline and cleanup for timers, worker tasks, and buffered results.
- [ ] Never assume cancel/timeout rolls back I/O or business side effects.
- [ ] Clear `ByteBuf` ownership across every success and error branch.
- [ ] In-flight limits, bounded worker queues, backpressure, and EventLoop lag metrics.
- [ ] Tests for success, per-stage failures, cancellation, timeouts, peer disconnect, and races.
- [ ] Verified with `EmbeddedChannel` plus real-socket tests when transport/TLS confirmation is needed.

**Key takeaway:** `Future` lets you **observe** an async operation's outcome; `Promise` lets you **complete** a composite operation coordinated by your application. Combining them safely in Netty requires explicit dependency order, success conditions, error policies, and deadlines while keeping the EventLoop unblocked. Future success does not guarantee a business ACK, cancellation does not roll back sent data, and aggregate failures do not replace `ByteBuf` cleanup or backpressure control.

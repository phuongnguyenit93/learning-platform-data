# Testing Retain and Release Across All Termination Paths

In Netty, `ByteBuf` and many other messages use reference counting. This mechanism enables Netty to reuse memory efficiently, while also making memory ownership part of network processing logic. A handler might work properly on the happy path yet leak memory when a channel closes, a background task is rejected, a promise fails, or processing throws an exception.

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, we build asynchronous network clients/servers with Netty, working with `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports. Therefore, retain/release testing must model ownership handoffs across the pipeline and every termination path of asynchronous work. The goal is proving each reference is released exactly once, after the last consumer finishes using the data.

## 1. Reference counting and ownership model

An object implementing `ReferenceCounted` carries a reference count. A new `ByteBuf` typically starts with `refCnt() == 1`.

- `retain()` increments the count, representing another piece of work or component holding usage rights to the object.
- `release()` decrements the count. When the count hits `0`, Netty frees the backing resource. It returns `true` if that call freed the object.
- Calling `release()` more times than active references causes `IllegalReferenceCountException`. This usually indicates a double release or using an object after transferring ownership.
- `ReferenceCountUtil.release(msg)` works generically on reference-counted messages. `safeRelease` suppresses exceptions during release; use it only during cleanup when you do not want a cleanup failure to mask an original exception.

More important than API call counts is **who owns each reference**. When a handler receives a message, it must choose one of three actions: consume and release, transfer ownership to the next handler, or retain an extra reference for later use.

| Operation | Memory relationship | Obligation to test |
|---|---|---|
| `buf.copy()` | Allocates independent memory with its own count | Release the copy separately; the original is unaffected |
| `buf.slice()` / `readSlice()` | Shares backing memory and count with original buffer without incrementing | Do not use the slice after the original buffer's reference expires |
| `buf.retainedSlice()` / `readRetainedSlice()` | Shares backing memory while incrementing the count | Release the extra reference when finished with the slice |
| `buf.duplicate()` | Shares data and count without incrementing | Do not treat duplicate as independent ownership |
| `buf.retainedDuplicate()` | Shares data and increments count | Release the duplicate's reference |

`ByteBufHolder` can also hold an inner `ByteBuf` and typically delegates reference counting to that content. When working with holders, verify ownership of the whole message rather than looking only at `content()`.

## 2. Ownership transfer rules in the pipeline

With `ChannelInboundHandlerAdapter`, when a handler receives a reference-counted message, it must explicitly take one of these options:

1. **Forward:** call `ctx.fireChannelRead(msg)`. Ownership of the current reference transfers to the next handler; the current handler does not release it.
2. **Consume or drop:** do not forward the message and release the reference owned by the handler.
3. **Retain for later processing:** call `retain()` before forwarding or giving up the current ownership. The retained reference must have a corresponding release when the work succeeds, fails, is canceled, or is discarded.

For outbound messages, calling `ctx.write(msg, promise)` or `channel.writeAndFlush(msg)` transfers message ownership into the outbound pipeline. Once transferred, the caller must not release the message again simply because the write future failed. If the application called `retain()` to keep a separate handle, it must release that extra reference according to its own lifecycle.

An outbound handler that intercepts a message without calling `ctx.write` must release the dropped message and complete the promise with an appropriate status. If the handler forwards the message, it transfers ownership to the next outbound handler and does not release that reference.

### Handlers with auto-release

`SimpleChannelInboundHandler` automatically releases the message after `channelRead0` finishes by default. To keep the message past the callback, call `retain()` first. When forwarding the same message from `channelRead0`, increment the reference count before calling `ctx.fireChannelRead(msg)` so the handler's auto-release does not free the message before the downstream handler uses it.

Codecs such as `MessageToMessageDecoder` and `MessageToMessageEncoder` also have specific input-message management rules. Read the base class contract before manually releasing messages in a codec. With `ByteToMessageDecoder`, Netty manages the input cumulation buffer; decoders must not arbitrarily release framework-managed input buffers. If an output retains slices from the cumulation buffer, produce outputs with proper ownership (such as retained slices) and test output lifecycles.

## 3. List every termination path before writing tests

A test covering only the happy path is insufficient to prove safe memory management. For every `retain()` call, list every path that can end the reference's lifecycle.

| Termination path | Common scenario | Behavior to verify |
|---|---|---|
| Normal completion | Finished parsing, logging, or processing | Release held reference in `finally` or an explicit completion point |
| Dropped message | Invalid format, unauthorized, no longer needed | Release message if the handler does not forward it |
| Forwarded | Next handler continues processing | Current handler does not release the transferred reference |
| Synchronous exception | Parsing or task preparation throws | Any un-transferred reference must be released |
| Rejected async task | Executor/EventLoop rejects the task | Release the reference retained for the rejected task |
| Async task completes or fails | Callback finishes normally or throws | Release inside the callback's `finally` |
| Task cancellation or timeout | Task canceled before running or expires | Cancellation path releases only if the task is guaranteed never to touch the buffer again |
| Channel closed or handler removed | Client disconnects, server shuts down, pipeline changes | Clean up buffers sitting in queues or pending state |
| Outbound write failure | Channel closes mid-write, transport error | Distinguish the reference passed to the pipeline from extra references held by the app |
| Multiple consumers | Fan-out of the same payload to multiple branches | Each branch gets its own reference or independent copy |

Pay special attention to queues holding `ByteBuf` instances, retry buffers, pending batches, future listeners, and scheduled tasks. These paths often bypass normal processing callbacks when a channel closes or an executor stops.

## 4. Pattern for retaining buffers across async work

The example below illustrates a handler that retains an extra reference for background inspection while forwarding the original reference to the next handler. The executor is assumed to follow standard contract: if it throws `RejectedExecutionException`, the task was not accepted.

```java
final class AsyncInspectHandler extends ChannelInboundHandlerAdapter {
    private final Executor executor;

    AsyncInspectHandler(Executor executor) {
        this.executor = executor;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (!(msg instanceof ByteBuf buf)) {
            ctx.fireChannelRead(msg);
            return;
        }

        ByteBuf retained = buf.retain();
        try {
            executor.execute(() -> {
                try {
                    inspect(retained);
                } finally {
                    retained.release();
                }
            });
        } catch (RejectedExecutionException rejected) {
            // Executor did not accept the task: release the reference reserved for it.
            retained.release();
            // This handler does not forward the message on the rejected branch.
            ReferenceCountUtil.release(msg);
            ctx.fireExceptionCaught(rejected);
            return;
        }

        // Original reference is forwarded to the next handler.
        ctx.fireChannelRead(msg);
    }

    private void inspect(ByteBuf buf) {
        // Read data only while the retained reference remains valid.
    }
}
```

In this example, the two references have different owners. The branch accepted by the executor releases its reference in `finally`; the pipeline receives the original reference. If the executor rejects, the handler releases both the extra reference and the original message because the message was not forwarded.

If the system supports canceling queued tasks, track task state carefully so only one final path releases the reference. Only release on cancellation once guaranteed the callback will not run or access the buffer anymore. If the callback can still run concurrently, releasing from the cancellation path can cause use-after-release. For handler-managed queues, restrict enqueue/dequeue and cleanup operations to the same `EventLoop` to avoid ownership races.

## 5. Testing with EmbeddedChannel

`EmbeddedChannel` lets you run pipelines in memory, send inbound/outbound messages, and inspect results without opening real sockets. It is the right tool for verifying handler-level ownership.

A test should verify both sides of a transfer:

- Before a message is forwarded, verify the handler retained or released properly per branch.
- After reading a message from `readInbound()` or `readOutbound()`, the test owns the extracted message and must release it.
- Call `finishAndReleaseAll()` in cleanup to free messages still sitting in channel queues.

### 5.1. Dropped messages must be released

```java
final class RejectInboundHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        ReferenceCountUtil.release(msg);
    }
}

class RejectInboundHandlerTest {
    @Test
    void releasesRejectedBuffer() {
        EmbeddedChannel channel = new EmbeddedChannel(new RejectInboundHandler());
        ByteBuf input = Unpooled.buffer().writeByte(7);

        try {
            assertFalse(channel.writeInbound(input));
            assertEquals(0, input.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

The handler does not forward the message, so it must release the input reference. The test verifies the reference count drops to `0` right after handling. If the handler forgets to release, the test catches it immediately without waiting for the leak detector.

### 5.2. Forwarding transfers ownership to the consumer

```java
class ForwardInboundTest {
    @Test
    void forwardedBufferIsReleasedByNextOwner() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new ChannelInboundHandlerAdapter() {
                @Override
                public void channelRead(ChannelHandlerContext ctx, Object msg) {
                    ctx.fireChannelRead(msg);
                }
            }
        );
        ByteBuf input = Unpooled.buffer().writeByte(9);

        try {
            assertTrue(channel.writeInbound(input));
            ByteBuf received = channel.readInbound();
            assertSame(input, received);
            assertEquals(1, received.refCnt());

            received.release();
            assertEquals(0, input.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

A forwarding handler must not release the message. After `readInbound()`, the test receives ownership of the message and releases it. If the handler both forwarded and released, the test would fail with an exhausted reference or an unexpected count.

### 5.3. Retained references must be cleaned up on channel close

The following handler retains one reference in a queue and forwards the original reference down the pipeline. When the channel goes inactive or the handler is removed, the queue must be drained.

```java
final class HoldingHandler extends ChannelInboundHandlerAdapter {
    private final Queue<ByteBuf> held = new ArrayDeque<>();

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf buf) {
            held.add(buf.retain());
        }
        ctx.fireChannelRead(msg);
    }

    private void releaseHeld() {
        ByteBuf buf;
        while ((buf = held.poll()) != null) {
            buf.release();
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        releaseHeld();
        super.channelInactive(ctx);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) throws Exception {
        releaseHeld();
        super.handlerRemoved(ctx);
    }
}

class HoldingHandlerTest {
    @Test
    void releasesPendingReferenceWhenChannelCloses() {
        HoldingHandler handler = new HoldingHandler();
        EmbeddedChannel channel = new EmbeddedChannel(handler);
        ByteBuf input = Unpooled.buffer().writeByte(11);

        try {
            assertTrue(channel.writeInbound(input));
            ByteBuf forwarded = channel.readInbound();
            assertSame(input, forwarded);
            assertEquals(2, input.refCnt());

            // Test owns the original reference pulled from the inbound queue.
            forwarded.release();
            assertEquals(1, input.refCnt());

            channel.close();
            channel.runPendingTasks();
            assertEquals(0, input.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

After `retain()`, the count is `2`: one reference forwarded, one sitting in the handler's queue. The test releases the reference read from the inbound queue; when the channel closes, `channelInactive` releases the remaining reference. `releaseHeld()` is also called upon handler removal to prevent leaks if the pipeline changes before the channel closes. In production applications, access to this queue must follow clear synchronization rules, usually on the channel's EventLoop.

### 5.4. Outbound handlers dropping messages must complete promises

```java
final class RejectOutboundHandler extends ChannelOutboundHandlerAdapter {
    @Override
    public void write(ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
        ReferenceCountUtil.release(msg);
        promise.setFailure(new IllegalStateException("outbound message rejected"));
    }
}

class RejectOutboundHandlerTest {
    @Test
    void releasesRejectedOutboundBufferAndFailsPromise() {
        EmbeddedChannel channel = new EmbeddedChannel(new RejectOutboundHandler());
        ByteBuf output = Unpooled.buffer().writeByte(13);

        try {
            ChannelFuture future = channel.writeAndFlush(output);
            assertFalse(future.isSuccess());
            assertEquals(0, output.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

The outbound handler accepted the message but decided not to forward it, so it releases the message and marks the promise failed. For handlers forwarding via `ctx.write(msg, promise)`, ownership passes down the pipeline; never release the message again after the future finishes, even if the future fails.

## 6. Testing slice, duplicate, and copy

Views sharing backing memory often cause bugs because they look like independent buffers. Write dedicated tests for the specific APIs your codec or handler uses.

```java
@Test
void retainedSliceOwnsAnAdditionalReference() {
    ByteBuf parent = Unpooled.buffer().writeBytes(new byte[] {1, 2, 3, 4});
    ByteBuf slice = parent.readRetainedSlice(2);

    assertEquals(2, parent.refCnt());
    slice.release();
    assertEquals(1, parent.refCnt());

    parent.release();
    assertEquals(0, parent.refCnt());
}

@Test
void copyHasAnIndependentReferenceCount() {
    ByteBuf original = Unpooled.buffer().writeByte(5);
    ByteBuf copy = original.copy();

    assertEquals(1, original.refCnt());
    assertEquals(1, copy.refCnt());

    copy.release();
    assertEquals(1, original.refCnt());
    original.release();
}
```

With non-retained `slice()` or `duplicate()`, do not assume the view can be released as a separate reference. They share their lifecycle with the source buffer. Conversely, `retainedSlice()` and `retainedDuplicate()` create an additional reference that must be released. `copy()` allocates independent memory, allowing the two buffers to be freed separately.

## 7. Testing exceptions and task rejection

Around every `retain()`, structure the usage block to guarantee cleanup. For instance, when processing callbacks may throw:

```java
ByteBuf retained = input.retain();
try {
    process(retained);
} finally {
    retained.release();
}
```

When submitting work to an executor, handle the case where the executor rejects the task before accepting it:

```java
ByteBuf retained = input.retain();
try {
    executor.execute(() -> {
        try {
            process(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    retained.release();
    throw rejected;
}
```

Tests should use a test executor supporting both behaviors: accepting and running tasks, or throwing `RejectedExecutionException` immediately upon submission. On the accepted branch, verify the reference stays valid during the callback and returns to the right count afterward, even when `process` throws. On the rejected branch, verify the extra reference is released while the original reference still belongs to the caller. The caller must then release or transfer the original reference per its contract.

This snippet assumes the executor only throws `RejectedExecutionException` when it has not accepted the task. If using a custom executor that runs callbacks inline during `execute`, ensure exceptions from the callback are not mistaken for submission rejections; design task state and cleanup sites to match the exact executor contract. For tasks cancelable after queuing, also test pre-run cancellation, timeouts, and shutdown. The cancellation path may only release once guaranteed the callback will no longer touch the buffer.

## 8. Testing write futures and disconnects

Outbound writes typically have two distinct points: when the application hands the message to the pipeline and when the future reports the write outcome. Calling `writeAndFlush` already transfers ownership of that reference. A failed future does not automatically return ownership to the caller.

If the application needs to keep data for retries or auditing after a write, create a copy or call `retain()` before passing the message into the pipeline. Bind the lifecycle of that extra reference to the future completion callback, releasing it on both success and failure. When retrying, each submission into the pipeline must have its own ownership handle; never reuse a buffer already freed by the transport.

Test at least these cases: successful write; write failed due to closed channel; channel closed before flush; scheduled retry; rejected retry; and cleanup on client disconnect. In every case, distinguish messages transferred to the pipeline from copies or extra references kept by the application. Never release the same reference in both the future callback and `channelInactive`.

## 9. Testing fan-out and multiple consumers

When one payload is sent to multiple consumers, a single reference cannot be independently released by every consumer. Two common options exist:

- Create a `copy()` per branch if each consumer needs an independent lifecycle and backing memory.
- Create one extra reference per branch via `retainedDuplicate()` or `retain()` if branches only read the same data and can share the underlying lifecycle.

Tests should complete consumers in varying orders, including one consumer failing or canceling. The count must only reach `0` after the last consumer releases its reference. If a consumer is skipped due to a routing error, the dispatch path must still release the reference allocated for that consumer.

## 10. Leak detector and supporting tools

Netty includes `ResourceLeakDetector` to detect cases where allocated objects are not released. When running dedicated test suites, you can enable strict checking via a JVM argument:

```text
-Dio.netty.leakDetection.level=paranoid
```

Common levels are `DISABLED`, `SIMPLE`, `ADVANCED`, and `PARANOID`. Higher levels help catch leaks in tests at the cost of tracking overhead; do not enable them by default across all production workloads. If configuring via `ResourceLeakDetector.setLevel(...)`, keep in mind it is a global setting and can affect tests running in parallel.

`ByteBuf.touch("processing request X")` can attach hints to leak traces showing where a buffer passed through. The leak detector is an extra safety net, not a replacement for `refCnt()` assertions in tests. A test may finish before the detector reports a leak or fail to hit the exact allocation sampling; therefore, assert counts directly on every branch.

## 11. Test suite design checklist

For each handler, decoder, encoder, or component holding buffers, verify:

- [ ] Identify who owns each reference entering and leaving the component.
- [ ] Test forwarded, consumed, and dropped branches.
- [ ] Test exceptions before and after `retain`.
- [ ] Test tasks accepted, completed, failed, rejected, and canceled.
- [ ] Test channel close, handler removal, timeouts, and executor shutdown when holding pending state.
- [ ] Test write futures succeeding and failing; never double-release messages already passed to the outbound pipeline.
- [ ] Test slice/duplicate/copy matching the exact API used.
- [ ] Test multiple consumers completing in different orders.
- [ ] Release every message pulled by tests via `readInbound()` or `readOutbound()`.
- [ ] Call `finishAndReleaseAll()` during `EmbeddedChannel` cleanup.
- [ ] Enable the leak detector in an appropriate test group while keeping `refCnt()` assertions as primary checks.

Do not merely assert `refCnt() == 0` at the end of a large test. Assert right after every key ownership handoff to pinpoint exactly which handler or branch mismanaged the count. When tests involve multiple references, document the expected reference count after each `retain`, forward, and `release`.

## 12. Common bugs and how to recognize them

| Symptom | Possible cause | Investigation path |
|---|---|---|
| `IllegalReferenceCountException` when reading buffer | Upstream handler released after forwarding, or consumer accessed buffer after auto-release callback | Audit handoff points; check `SimpleChannelInboundHandler` and auto-releasing codecs |
| Leak appears only on disconnect | Buffer remained in a queue or pending callback was not cleaned up when channel closed | Check `channelInactive`, `handlerRemoved`, timeouts, and shutdown |
| Leak when executor is busy | Task rejected, but retained reference was not released | Test `RejectedExecutionException` and executor shutdown paths |
| Double release after write failure | Caller re-released message already transferred to outbound pipeline | Separate pipeline references from extra app-held references |
| Tests pass individually but fail in parallel | Global leak detector settings or shared buffers/handlers across tests | Isolate fixtures; avoid sharing ref-counted objects and global config in suites |
| Intermittent leak, hard to trace | Relying solely on leak detector logs or missing ownership breadcrumbs | Add step-by-step `refCnt` assertions and `touch()` at handoffs |

When a bug surfaces, do not blindly add `release()` at the first place an exception appears. First determine which references still belong to the current component, which transferred to the pipeline, and how many consumers hold handles. Then fix the missing termination path or duplicate release.

## 13. Practical conclusion

A solid retain/release test suite documents the lifecycle of every reference from message arrival until the final consumer finishes. `EmbeddedChannel` exercises pipeline behavior, `refCnt()` assertions verify outcomes right at each handoff, and `ResourceLeakDetector` helps uncover hard-to-reproduce leaks. By combining tests for success, exceptions, rejections, cancellations, write failures, and disconnects, you catch memory management bugs in asynchronous Netty clients/servers early before they turn into long-lived leaks or use-after-release errors in production.

# Reproducing a ByteBuf Leak and Fixing Ownership

## 1. Practice Objectives

In this lesson, we build a small Netty pipeline to intentionally leak a ByteBuf reference, observe the reference count, pinpoint where a handler lost ownership, and fix it using proper handoff or timely release rules. We then examine synchronous consumption, pipeline forwarding, and handing off work to an asynchronous executor.

By the end of this lesson, you can:

- Explain the lifecycle of a ByteBuf and the meaning of refCnt.
- Distinguish a leak caused by missing a release, a use-after-free bug, and a double-release bug.
- Identify which handler owns a message after each fireChannelRead or write call.
- Choose appropriately between release, retain, retainedSlice, retainedDuplicate, and copy.
- Handle ByteBuf safely when using ChannelInboundHandlerAdapter, SimpleChannelInboundHandler, and ByteToMessageDecoder.
- Write deterministic regression tests with EmbeddedChannel to catch ownership bugs.
- Use ResourceLeakDetector and touch trails to investigate leaks in development environments.

The examples assume Java 17 or higher, Netty 4.1, and JUnit 5. API names may vary slightly across Netty releases; verify against the version used in your project.

## 2. Context: A Handler Receives Data and Queues It

Suppose a server receives a binary frame. A handler needs to inspect the first few bytes, then pass the data to a background task for analysis or storage. If the handler keeps the ByteBuf after the processing method exits, we must explicitly decide who is responsible for freeing the memory.

A common bug that looks harmless:

~~~java
public final class CaptureHandler extends ChannelInboundHandlerAdapter {
    private ByteBuf lastMessage;

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            lastMessage = (ByteBuf) msg;
            return;
        }

        ctx.fireChannelRead(msg);
    }
}
~~~

The handler pulled the message out of the pipeline without forwarding it to the next handler and without releasing it. The message still has refCnt equal to 1, so the memory is never reclaimed. If each connection or request retains one more buffer like this, native memory usage can steadily climb even while the Java heap looks healthy.

Another bug that looks similar but is fundamentally different: the handler submits the ByteBuf to an executor, returns immediately, and the pipeline frees the buffer before the background task finishes reading it. That case is use-after-free or accessing recycled memory. We will reproduce and fix these two scenarios separately.

## 3. Lifecycle Model and Reference Count

ByteBuf is an abstraction over a region of byte data. For reference-counted buffers, Netty tracks live references via refCnt.

~~~java
ByteBuf buffer = Unpooled.buffer();

assert buffer.refCnt() == 1;

buffer.retain();
assert buffer.refCnt() == 2;

buffer.release();
assert buffer.refCnt() == 1;

boolean deallocated = buffer.release();
assert deallocated;
assert buffer.refCnt() == 0;
~~~

Points to remember:

1. A newly allocated buffer typically starts with refCnt equal to 1.
2. retain increments the reference count. Every successful retain must have a matching release.
3. release decrements the reference count. When refCnt reaches 0, the buffer is deallocated or returned to the allocator for reuse.
4. Once refCnt is 0, you must not read, write, slice, or pass that buffer anywhere else.
5. release returns true when that call deallocates the buffer; false means references still remain.

With a pooled allocator, releasing does not necessarily return memory directly to the operating system. Memory may stay in the pool for reallocation. Thus, process direct memory metrics do not always drop immediately when refCnt hits 0. What must be guaranteed first is that no logical reference is left behind.

Ownership can be visualized as follows:

~~~mermaid
flowchart TD
    A["Buffer created or received"] --> B["One party currently owns it"]
    B --> C{"What does the handler do?"}
    C -->|"Consume"| D["Finish reading and release"]
    C -->|"Forward"| E["fireChannelRead / write"]
    C -->|"Keep extra reference"| F["retain / retained view"]
    F --> G["New recipient is responsible for release"]
    E --> H["Next handler or transport takes ownership"]
    D --> I["refCnt hits 0 when all references finish"]
    G --> I
~~~

Rule of thumb: for every path a message can take, you must be able to identify who currently owns it and who will perform the final release.

## 4. Distinguishing Three Common Error Categories

| Error Category | What Happens | Common Symptoms |
|---|---|---|
| Reference leak | Handler consumes message without releasing, or retains and forgets to release | Memory grows over time; leak detector reports unclosed resources |
| Use-after-free | One party uses buffer after the owner already released it | IllegalReferenceCountException, corrupted data, or hard-to-reproduce bugs |
| Double release | Two parties both think they are the final owner | Negative refCnt or IllegalReferenceCountException on decrement |

Do not lump every ByteBuf bug into "memory leak." The fix depends on the error category:

- Leak: find where a processing branch exits without releasing or transferring ownership.
- Use-after-free: retain an extra reference before handing off to a longer-lived task, or copy the data.
- Double release: establish a single owner per reference and remove redundant releases.

## 5. Ownership Rules in the Inbound Pipeline

When a reference-counted message enters the pipeline, the handler receives authority to handle the message when the callback runs. The handler must choose one of three options.

| Handler Intent | Action | Who Is Responsible for Release? |
|---|---|---|
| Finish reading and discard message | Call release on every exit branch | Current handler |
| Do not consume, forward message | Call ctx.fireChannelRead(msg) | Downstream handler |
| Keep message beyond callback | retain or create retained view before callback ends | Holder of the new reference |

A handler that only inspects data and forwards it typically looks like:

~~~java
public final class LoggingHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            ByteBuf buffer = (ByteBuf) msg;
            System.out.println("readableBytes=" + buffer.readableBytes());
        }

        // Ownership is transferred to the next handler.
        ctx.fireChannelRead(msg);
    }
}
~~~

Do not release the message after forwarding it. A downstream handler may consume and release the message; releasing again in the current handler can drop refCnt to 0 prematurely.

Conversely, if the handler decides not to forward, it must release the message it received. Do not leave the message sitting in a field merely to inspect it later; retaining it means designing a clear lifecycle and release point.

## 6. Reproducing a Leak with an Intentionally Buggy Handler

We create a handler that receives a ByteBuf, stores the reference in a field, and returns from the callback without forwarding or releasing. The snippet below is solely for reproducing the bug in this practice.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class LeakyCaptureHandler extends ChannelInboundHandlerAdapter {
    private ByteBuf captured;

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            captured = (ByteBuf) msg;

            // BUG: handler consumed the message without releasing it.
            // Message was not forwarded either.
            return;
        }

        ctx.fireChannelRead(msg);
    }

    public ByteBuf captured() {
        return captured;
    }

    // Only for cleanup in tests so the test itself does not leak.
    public void releaseCaptured() {
        ByteBuf value = captured;
        captured = null;

        if (value != null) {
            value.release();
        }
    }
}
~~~

We use EmbeddedChannel to drive the pipeline without opening a real socket:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;

class LeakyCaptureHandlerTest {
    @Test
    void swallowedBufferKeepsAnUnreleasedReference() {
        ByteBuf inbound =
                Unpooled.copiedBuffer("hello", StandardCharsets.UTF_8);

        LeakyCaptureHandler handler = new LeakyCaptureHandler();
        EmbeddedChannel channel = new EmbeddedChannel(handler);
        boolean channelFinished = false;

        try {
            channel.writeInbound(inbound);

            assertSame(inbound, handler.captured());
            assertEquals(1, inbound.refCnt());

            channel.finishAndReleaseAll();
            channelFinished = true;
            // Channel has finished, yet the handler still holds an abandoned reference.
            assertEquals(1, inbound.refCnt());
        } finally {
            // Cleanup for the test. This is not a production fix.
            handler.releaseCaptured();
            if (!channelFinished) {
                channel.finishAndReleaseAll();
            }
        }

        assertEquals(0, inbound.refCnt());
    }
}
~~~

The critical result is that refCnt remains 1 after the handler exits the callback. EmbeddedChannel cannot automatically free a message that a handler pulled out of the pipeline and kept in a field. If a handler stores messages in an unbounded collection, unreleased references accumulate.

In the test, we call releaseCaptured in finally so the test itself does not cause a leak. If this cleanup were omitted, the test would also leave an unreleased reference behind.

## 7. Fixing the Bug When a Handler Consumes Messages

If a handler merely reads data and discards it, release inside finally so both normal paths and exception paths clean up.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

public final class ConsumingHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        try {
            if (msg instanceof ByteBuf) {
                ByteBuf buffer = (ByteBuf) msg;
                inspect(buffer);
            } else {
                processOtherMessage(msg);
            }
        } finally {
            // Handler consumes the message, so the handler releases it.
            ReferenceCountUtil.release(msg);
        }
    }

    private void inspect(ByteBuf buffer) {
        int length = buffer.readableBytes();
        System.out.println("received " + length + " bytes");
    }

    private void processOtherMessage(Object msg) {
        System.out.println("received " + msg.getClass().getSimpleName());
    }
}
~~~

ReferenceCountUtil.release is safe for messages that do not implement ReferenceCounted: in that case it is a no-op. This is helpful when a handler accepts multiple message types. If a handler only receives ByteBuf, buffer.release can be called directly.

Points to verify when applying this:

- The handler truly consumes the message and does not call fireChannelRead.
- There is no early return bypassing finally.
- No other place releases again for the same ownership.
- If inspect throws an exception, finally still releases the message.
- If the handler forwards the message, do not use the release pattern above on the forwarded branch.

Do not place a single blanket release at the end of a handler that has diverging ownership branches. Make explicit which branch consumes and which branch transfers ownership.

## 8. Regression Test for the Fixed Handler

We verify that the buffer is released immediately after the handler consumes the message:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ConsumingHandlerTest {
    @Test
    void consumedBufferIsReleased() {
        ByteBuf inbound =
                Unpooled.copiedBuffer("hello", StandardCharsets.UTF_8);
        EmbeddedChannel channel = new EmbeddedChannel(new ConsumingHandler());

        try {
            channel.writeInbound(inbound);

            assertEquals(0, inbound.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test verifies the ownership contract at the pipeline level. It does not need to inspect process direct memory because the allocator may retain memory in its pool after the buffer is released.

An additional test should feed a non-ByteBuf message to verify the handler still properly handles other message types it supports. If the handler can throw exceptions while parsing data, add a test for the exception branch to ensure finally still runs.

## 9. When Only Observing and Forwarding

A handler that observes a message and wants to keep the pipeline running must forward the message exactly once:

~~~java
public final class MetricsHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            ByteBuf buffer = (ByteBuf) msg;
            recordSize(buffer.readableBytes());
        }

        // Transfer ownership to the next handler.
        ctx.fireChannelRead(msg);
    }

    private void recordSize(int size) {
        System.out.println("payloadBytes=" + size);
    }
}
~~~

This handler does not release the message. Downstream handlers decide whether to consume, forward, or retain it.

An easy mistake to make is calling both ctx.fireChannelRead(msg) and ReferenceCountUtil.release(msg) in finally. In that case, the downstream handler could receive a buffer whose refCnt is already 0. If you need to log content after forwarding, capture the necessary immutable values beforehand, such as byte count or a small byte[] copy. Never retain an unretained ByteBuf reference for use after the callback.

## 10. Handing Off to an Asynchronous Executor

Netty callbacks normally run on an EventLoop. If a handler needs slow CPU or I/O processing on another executor, the background task must not directly use the ByteBuf after the callback exits.

There are two options:

1. Retain an extra reference via retainedDuplicate or retain, and have the background task release it upon completion.
2. Copy the required portion of data into independent memory, and have the background task work on the copy.

The following buggy example passes the message directly to a background task:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    executor.execute(() -> process(msg)); // BUG: msg may already be released
}
~~~

With SimpleChannelInboundHandler, the inbound message is automatically released after channelRead0 finishes if autoRelease is enabled, which is the common default. If the executor runs the task after that point, the task reads a buffer past its lifecycle. Therefore, the background task needs its own reference.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class AsyncByteBufHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private final Executor executor;

    public AsyncByteBufHandler(Executor executor) {
        this.executor = executor;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            ByteBuf msg) {

        // Increment refCnt and create a view with independent readerIndex/writerIndex.
        // Underlying byte storage is still shared with msg.
        ByteBuf taskBuffer = msg.retainedDuplicate();

        try {
            executor.execute(() -> {
                try {
                    process(taskBuffer);
                } finally {
                    // The background task owns the retained reference.
                    taskBuffer.release();
                }
            });
        } catch (RejectedExecutionException rejected) {
            // Task was not accepted into queue, so nobody else
            // is responsible for releasing this reference.
            taskBuffer.release();
            ctx.fireExceptionCaught(rejected);
        }

        // When channelRead0 finishes, SimpleChannelInboundHandler
        // auto-releases the original msg. taskBuffer still holds a separate reference.
    }

    private void process(ByteBuf buffer) {
        int length = buffer.readableBytes();
        System.out.println("background processing " + length + " bytes");
    }
}
~~~

Ownership contract in the example:

- The pipeline passes the original message into SimpleChannelInboundHandler.
- retainedDuplicate creates an additional reference for the background task.
- When channelRead0 exits, SimpleChannelInboundHandler releases the original message.
- If the executor accepts the task, the background task releases taskBuffer in finally.
- If the executor rejects the task, the handler immediately releases taskBuffer in the RejectedExecutionException branch.

If retainedDuplicate is omitted and msg is passed into the lambda, SimpleChannelInboundHandler may release msg as soon as the callback finishes. The background task would then read an already-freed buffer.

If using ChannelInboundHandlerAdapter instead of SimpleChannelInboundHandler, the handler does not auto-release messages. In that case, you must separately determine whether the original message will be forwarded or released. Do not copy ownership patterns verbatim between these two handler types without accounting for auto-release.

### 10.1. The Executor Must Be Bounded

Offloading to an executor does not automatically solve backpressure. An unbounded queue can retain thousands of retained ByteBufs, causing memory to spike when intake exceeds processing speed.

Example configuring an executor with a bounded queue:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2,
        2,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(256),
        new ThreadPoolExecutor.AbortPolicy()
);
~~~

When the queue is full, AbortPolicy throws RejectedExecutionException. The handler must handle the rejection branch and release the retained reference, as shown above. You can alter the rejection policy per system requirements, but a buffer must never be abandoned when a task is rejected.

When shutting down the executor, also account for tasks sitting in the queue that have not yet run. If the application cancels those tasks, each cancelled task must still release the ByteBuf it owns. A safe implementation wraps the buffer inside a Runnable with an idempotent cleanup method while ensuring only one execution path can release. Do not clear the queue and discard Runnables without cleaning up their resources.

Do not create a new executor per message or per channel without clear justification. Manage executors at the service lifecycle level and monitor queue depth, rejected task counts, and processing duration.

## 11. How retainedDuplicate, retainedSlice, and copy Differ

ByteBuf view APIs are easy to confuse. A view can share memory with the original buffer without incrementing the reference count.

| API | Shares Memory? | Increments refCnt? | Read/Write Indices |
|---|---|---|---|
| duplicate() | Yes | No | Independent |
| retainedDuplicate() | Yes | Yes | Independent |
| slice() | Yes | No | View of selected region |
| retainedSlice() | Yes | Yes | View of selected region |
| readSlice(length) | Yes | No | Advances original buffer's readerIndex |
| readRetainedSlice(length) | Yes | Yes | Advances original buffer's readerIndex |
| copy() | No | New buffer with its own refCnt | Independent |

Example:

~~~java
ByteBuf original = Unpooled.copiedBuffer(
        "abcdef",
        StandardCharsets.UTF_8
);

ByteBuf plainView = original.slice(0, 3);
ByteBuf retainedView = original.retainedSlice(0, 3);
ByteBuf independentCopy = original.copy();

assert original.refCnt() == 2; // original + retainedView
assert plainView.refCnt() == 2;
assert retainedView.refCnt() == 2;
assert independentCopy.refCnt() == 1;

retainedView.release();
assert original.refCnt() == 1;

original.release();
assert independentCopy.refCnt() == 1;

independentCopy.release();
~~~

plainView has no independent reference count. It is only valid while the original backing memory remains alive. If the original buffer is released before the recipient uses plainView, the view is no longer safe.

retainedView holds an extra reference. The recipient can use it after the original owner releases the base buffer, but must release retainedView when finished.

copy allocates its own data region. It incurs copy overhead, but fits when a background task may run long, when original data may be mutated, or when the lifetimes of both sides must be decoupled.

### 11.1. Choosing retainedDuplicate vs copy

Use retainedDuplicate when:

- The original data will not be modified while the recipient reads it.
- You want to avoid copying large payloads.
- You can clearly manage when the background task finishes and releases.
- The background task only needs a view with independent readerIndex/writerIndex.

Use copy when:

- The recipient might modify bytes.
- The original buffer may be reused or concurrently modified.
- Data must live independently of the pipeline.
- Processing time is unpredictable and you want clean ownership isolation, accepting the memory cost.

retainedDuplicate does not create an immutable snapshot. It merely keeps the backing memory alive longer and provides separate indices. If another handler writes into the same memory region, the background task may still observe those changes. Do not use retainedDuplicate as a data synchronization mechanism.

## 12. SimpleChannelInboundHandler and Auto-Release

SimpleChannelInboundHandler releases inbound messages after channelRead0 completes when autoRelease is enabled. This is convenient for consuming handlers:

~~~java
public final class DigestHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            ByteBuf msg) {

        calculateDigest(msg);
        // No need to manually release msg.
        // The base class releases it after the method returns.
    }

    private void calculateDigest(ByteBuf msg) {
        System.out.println(msg.readableBytes());
    }
}
~~~

Do not call msg.release in this example while autoRelease remains enabled. Doing so can cause a double release.

If you want to forward the intact message from a SimpleChannelInboundHandler to the next handler, retain before forwarding because the base class releases the original message when the callback finishes:

~~~java
public final class RetainingForwarder
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            ByteBuf msg) {

        ctx.fireChannelRead(msg.retain());
    }
}
~~~

Calling retain adds an extra reference for the downstream handler. When channelRead0 exits, the base class releases the initial reference; the downstream handler receives the remaining reference and becomes responsible for it.

Another option is setting autoRelease=false via the appropriate SimpleChannelInboundHandler constructor. Then the handler takes direct responsibility for releasing the message. Only use this when ownership is unmistakable across all branches and thoroughly tested.

## 13. ByteToMessageDecoder Has Specific Rules for Cumulation

ByteToMessageDecoder holds unprocessed inbound bytes in a cumulation buffer. Netty manages the lifecycle of cumulation. Inside decode, do not manually release the `in` parameter.

If the decoder needs to emit a frame that is a view of cumulation, use a retained view so the frame has its own reference while the decoder continues managing or releasing cumulation.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.util.List;

public final class LengthFieldDecoder extends ByteToMessageDecoder {
    private static final int MAX_FRAME_LENGTH = 1024 * 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        if (in.readableBytes() < Integer.BYTES) {
            return;
        }

        in.markReaderIndex();
        int frameLength = in.readInt();

        if (frameLength <= 0 || frameLength > MAX_FRAME_LENGTH) {
            throw new CorruptedFrameException(
                    "Invalid frame length: " + frameLength
            );
        }

        if (in.readableBytes() < frameLength) {
            in.resetReaderIndex();
            return;
        }

        // Frame is emitted to the pipeline and owns an independent reference.
        out.add(in.readRetainedSlice(frameLength));
    }
}
~~~

This example specifies that frames must have a payload larger than 0. If the protocol allows empty frames, handle the zero-length case separately and ensure the decoder still advances readerIndex; do not repeatedly emit zero-length retained slices.

Here:

- The decoder does not release `in` because ByteToMessageDecoder manages cumulation.
- When header or payload bytes are insufficient, the decoder keeps the data so the next read can continue.
- readRetainedSlice increments refCnt for the frame added to `out`.
- Downstream handlers receive the frame and must obey normal inbound ownership rules.

If readRetainedSlice were replaced with readSlice, the output frame would lack its own reference. When cumulation is compacted or released, the frame could lose valid memory. If using readBytes to allocate a new buffer, understand which copy the API allocates and who owns the new buffer.

Do not store the `in` parameter in a field for processing after decode exits. If you need to keep data, explicitly create a retained view or copy.

## 14. Ownership in the Outbound Pipeline

Ownership rules also apply to outbound messages. When calling write or writeAndFlush, the message is handed over to the outbound pipeline. Afterward, the caller must not continue reading or releasing the message as if it still owned it.

~~~java
ByteBuf response = ctx.alloc().buffer();
response.writeInt(200);
response.writeBytes(payload);

// Ownership of response is transferred into the outbound pipeline.
ctx.writeAndFlush(response);
~~~

If a custom outbound handler forwards the message, it calls ctx.write(msg, promise) and lets the next handler manage it. If the handler decides to drop the message, it must release that message and complete the promise appropriately. If creating a copy or retained view to keep, manage the corresponding reference.

~~~java
public final class OutboundAuditHandler extends ChannelOutboundHandlerAdapter {
    @Override
    public void write(
            ChannelHandlerContext ctx,
            Object msg,
            ChannelPromise promise) {

        if (msg instanceof ByteBuf) {
            ByteBuf buffer = (ByteBuf) msg;
            System.out.println("outboundBytes=" + buffer.readableBytes());
        }

        // Transfer ownership to the next outbound handler.
        ctx.write(msg, promise);
    }
}
~~~

With MessageToByteEncoder, the encoder manages the accepted input message per the encoder class contract and releases the input message after encoding. Do not release the input message again in the caller simply because encoding finished. Consult documentation for any custom encoder if it defines special ownership behavior.

## 15. Cleanup on Exceptions and Task Rejection

Leaks appear on error paths more often than on happy paths. Check the following places:

- Payload parsing fails before forwarding.
- Executor rejects a task due to a full queue or shutdown.
- Channel closes while a task is waiting.
- Task is cancelled during service shutdown.
- Outbound write fails or a handler drops the message.
- An early return bypasses the release statement.

For handlers that consume messages synchronously, finally is a straightforward way to guarantee release:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        validateAndConsume(msg);
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
~~~

Only use this pattern when the handler always consumes the message. If any branch calls ctx.fireChannelRead(msg), that branch has already transferred ownership; do not release in finally.

For background tasks, every retain requires a matching release path. Treat task submission as a handoff point that can fail: if submission fails, the current side must still release; if submission succeeds, the task becomes the owner and must release upon completion or cancellation.

ReferenceCountUtil.safeRelease is occasionally useful for best-effort cleanup while handling another error. Do not use safeRelease to hide ordinary ownership bugs. It can mask an extra release that should have been caught in tests.

## 16. Using EmbeddedChannel to Test Ownership Branches

EmbeddedChannel enables testing handlers without sockets. It is especially well suited for verifying:

- Consuming handlers release messages.
- Forwarding handlers do not release prematurely.
- Handlers retaining views for async processing.
- Decoders emitting frames with independent references.
- Exception and rejection paths leaving no dangling references.

Example testing async handoff with a mock executor that runs tasks on demand:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;

import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.Queue;
import java.util.concurrent.Executor;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AsyncByteBufHandlerTest {
    @Test
    void retainedBufferLivesUntilBackgroundTaskCompletes() {
        Queue<Runnable> pending = new ArrayDeque<>();
        Executor manualExecutor = pending::add;

        ByteBuf inbound =
                Unpooled.copiedBuffer("hello", StandardCharsets.UTF_8);
        EmbeddedChannel channel =
                new EmbeddedChannel(new AsyncByteBufHandler(manualExecutor));

        try {
            channel.writeInbound(inbound);

            // SimpleChannelInboundHandler already released the original reference.
            // The retainedDuplicate reference is still held by the task.
            assertEquals(1, inbound.refCnt());
            assertEquals(1, pending.size());

            pending.remove().run();

            // Task releases its retained reference in finally.
            assertEquals(0, inbound.refCnt());
        } finally {
            // If the test fails before the task runs, clean up tasks and buffers.
            while (!pending.isEmpty()) {
                pending.remove().run();
            }
            channel.finishAndReleaseAll();
        }
    }
}
~~~

The mock executor avoids Thread.sleep or real thread timing dependencies. We explicitly run the task to verify the reference stays alive before processing and drops to 0 afterward.

When testing rejection branches, create an Executor that always throws RejectedExecutionException. After writing inbound, verify the retained reference was released and the exception propagated per pipeline policy. When testing exceptions stored in EmbeddedChannel, read exceptions using EmbeddedChannel's mechanism and complete test cleanup in finally.

For pipelines with multiple handlers, write tests covering handler ordering too. An upstream handler may have retained or released before the handler under test receives the message.

## 17. Diagnosing with ResourceLeakDetector

Netty includes ResourceLeakDetector to detect allocated resources that are not properly closed. A high detection level can be enabled in tests or development environments:

~~~text
-Dio.netty.leakDetection.level=paranoid
~~~

Common levels:

| Level | Behavior | When to Use |
|---|---|---|
| DISABLED | Disables checking | Only after thoroughly evaluating impact |
| SIMPLE | Low-overhead sampling checks | Standard runtime environments |
| ADVANCED | Records recent access trails | Controlled investigation |
| PARANOID | Tracks every allocation with high overhead | Tests or short-term debugging |

The level can be set with ResourceLeakDetector.setLevel before creating buffers to track. When configuring via system property, set it at JVM startup to avoid class initialization order dependencies.

To add clues about where a buffer changes hands, call touch:

~~~java
ByteBuf retained = msg.retainedDuplicate();
retained.touch("queued for background persistence");
~~~

Touch trails make leak reports easier to read, though they do not replace release. Nor does the leak detector replace refCnt tests. Leak detection relies on resource tracking and when objects become unreachable; thus logs may appear later than the buggy operation itself.

When receiving a leak report:

1. Read the allocation trace to find where the ByteBuf was created.
2. Read the access records to see where the buffer was last used or touched.
3. Trace the pipeline and async branches from the allocation site.
4. Note the current owner at each handoff point.
5. Verify every exit branch either releases or transfers ownership.
6. Write an EmbeddedChannel regression test to prevent the bug from returning.

Do not call System.gc in tests to try forcing the leak detector to report errors. Tests relying on GC are flaky and behave differently between CI runners and developer machines.

## 18. Ownership Map for a Real Pipeline

Consider the following pipeline:

~~~mermaid
flowchart LR
    A["Socket / transport"] --> B["Frame decoder"]
    B --> C["Metrics handler"]
    C --> D["Async persistence handler"]
    D --> E["Business handler"]
    E --> F["Response encoder"]
    F --> G["Outbound transport"]
~~~

Ownership transfers as follows:

| Step | Handler | Action | Ownership State |
|---|---|---|---|
| 1 | Frame decoder | readRetainedSlice and emit frame | Frame holds a reference passed into the pipeline |
| 2 | Metrics handler | Read size, fireChannelRead | Forwards message untouched, no release |
| 3 | Async persistence handler | retainedDuplicate then submit task | Task holds one reference; original message continues |
| 4 | Business handler | Consume message with SimpleChannelInboundHandler | Base class releases original message after callback |
| 5 | Persistence task | Read retained view then release in finally | Task ends ownership of its own reference |
| 6 | Response encoder | Create outbound ByteBuf and pass via write | Outbound pipeline owns response |

A frame may have multiple concurrent references, but each reference must have a clear owner. Never leave vague comments like "Netty will auto-release" or "downstream handler will handle it." Pinpoint the exact handler, task, or encoder performing that release.

## 19. Anti-Patterns to Eliminate

**Keeping ByteBuf in a field without a release process**

If you must store buffers in a field or collection, enforce count limits, lifetime bounds, handling on channel close, and cleanup on service shutdown. Usually, copying to a byte[] or immutable data object is simpler.

**Submitting raw ByteBuf to an executor**

If the handler auto-releases the message when the callback finishes, the background task receives an invalid reference. Retain or copy before submitting.

**Using slice as if it were a copy**

slice and duplicate share backing memory without incrementing refCnt. If the view must outlive the original owner, use retainedSlice/retainedDuplicate or copy.

**Releasing after forwarding**

After fireChannelRead or write, the message has already been handed off. Releasing again in the old handler can break the new handler.

**Releasing a SimpleChannelInboundHandler message twice**

With default autoRelease, the base class already releases after channelRead0. Only release manually if the handler's configuration and ownership require it.

**Ignoring the executor rejection branch**

If you retained before submitting, but the executor rejects and nobody releases, the buffer leaks. Handling RejectedExecutionException is part of the ownership contract.

**Using an unbounded queue to hold buffers**

Each queue element can hold a large memory region. Unbounded queues turn slow processing into unbounded memory growth. Use bounded queues, measure queue depth, and enforce rejection or backpressure policies.

**Using safeRelease to mask bugs**

If refCnt is already 0 when code releases, that is a logic bug to fix. Swallowing exceptions just makes bugs harder to detect.

## 20. Investigation Workflow for Abnormal Memory Growth

When seeing direct memory climb, investigate in order:

1. Confirm whether it is a steady upward trend or simply the allocator holding memory in pools.
2. Monitor connection counts, active requests, queue depth, and payload sizes.
3. Enable leak detection at an appropriate level in an environment that can tolerate the overhead.
4. Add touch calls where ownership moves into queues or background tasks.
5. Check which handlers consume messages without releasing.
6. Check whether retain, retainedSlice, and retainedDuplicate have matching releases.
7. Check whether queued items are cleaned up on timeout, channel close, or shutdown.
8. Use EmbeddedChannel to build tests for each error branch.
9. Run bounded load and observe the trend after active request counts return to low levels.

A useful signal is comparing retained buffer counts with actually running tasks. If tasks have finished yet refCnt remains > 0, an owner was forgotten somewhere. If queues grow alongside direct memory, the issue may be backpressure or slow background tasks, even if all references are eventually released.

## 21. Pre-Merge Checklist for ByteBuf-Handling Handlers

- [ ] Every inbound branch clearly specifies whether it consumes or forwards the message.
- [ ] Consuming handlers release on both success and exception paths.
- [ ] Forwarding handlers call fireChannelRead exactly once and do not release that message.
- [ ] SimpleChannelInboundHandler is checked against its autoRelease configuration.
- [ ] Every retain has a matching release.
- [ ] Every retained view is released after use.
- [ ] Unretained slices or duplicates are never used beyond the base buffer's lifetime.
- [ ] Data shared across threads is not unexpectedly mutated concurrently.
- [ ] Executors have bounded queues and handle rejections.
- [ ] Tasks cancelled during shutdown still clean up received ByteBufs.
- [ ] Outbound messages are handed off exactly once.
- [ ] EmbeddedChannel tests verify refCnt at critical points.
- [ ] Leak detector is enabled when debugging leaks in development environments.

## 22. Self-Practice Exercises

### Exercise 1: Find the Leak in a Consuming Handler

Create a ChannelInboundHandlerAdapter that receives a ByteBuf, reads a few bytes, and returns. Write a test checking refCnt after writeInbound. Fix the handler to release properly even when the data-reading method throws an exception.

**Completion criteria:** initial test demonstrates refCnt remains positive; post-fix test verifies refCnt drops to 0.

### Exercise 2: Create a Use-After-Free Bug

Using SimpleChannelInboundHandler<ByteBuf>, submit a Runnable that directly reads msg and then return from channelRead0. Control the executor so the task runs after the callback. Observe the failure when the task accesses the auto-released buffer.

Fix it with retainedDuplicate and release in the task's finally block. Then try replacing retainedDuplicate with copy and compare cost and ownership.

**Completion criteria:** task only reads the buffer while the reference is alive; all accepted/rejected branches release properly.

### Exercise 3: Analyze retainedSlice in a Decoder

Write a decoder reading length-prefixed frames. Try emitting frames with readSlice, then switch to readRetainedSlice. Check frame ownership after the decoder keeps receiving data or cumulation is freed.

**Completion criteria:** emitted frames can be safely used by downstream handlers; cumulation parameter is never released inside decode.

### Exercise 4: Test Shutdown

Create an executor with a bounded queue, submit multiple retained ByteBufs, and shut down while tasks are still queued. Design a cleanup mechanism for unexecuted tasks and verify no reference is left behind.

**Completion criteria:** after completing or cancelling all tasks, refCnt of each buffer returns to 0.

## 23. Self-Assessment Questions

1. Why can a handler storing a ByteBuf in a field and returning cause a memory leak?
2. What happens if you call fireChannelRead(msg) and then release msg immediately afterward?
3. Why can SimpleChannelInboundHandler cause use-after-free when passing msg directly to an executor?
4. How does retainedDuplicate differ from duplicate?
5. When is copy safer than retainedDuplicate?
6. Why is readRetainedSlice usually suitable when a decoder emits frames backed by cumulation?
7. If an executor rejects a task after a buffer was retained, who must release it?
8. Why does the leak detector not replace refCnt tests?
9. Why can direct memory remain high even after all ByteBufs have been released?
10. How do you ensure tasks cancelled during shutdown still release buffers?

## 24. Practice Conclusion

A ByteBuf does not automatically vanish when a handler exits. Its lifecycle depends on reference counts and ownership transfers. When a handler consumes a message, it releases it. When a handler forwards it, it transfers ownership and does not release. When keeping data across callbacks or threads, it retains or copies, then releases right when the recipient finishes.

Use refCnt and EmbeddedChannel to verify those contracts in tests. When investigating live environments, combine ResourceLeakDetector, touch trails, queue metrics, and pipeline traces to pinpoint exactly where ownership was dropped.

## API Documentation to Consult

- Netty API: ByteBuf — read/write operations, slice, duplicate, retain, and release.
- Netty API: ReferenceCounted and ReferenceCountUtil — reference counting contracts.
- Netty API: SimpleChannelInboundHandler — auto-release behavior.
- Netty API: ByteToMessageDecoder — cumulation management and emitting decoded messages.
- Netty API: EmbeddedChannel — testing pipelines in memory.
- Netty API: ResourceLeakDetector — configuring and investigating resource leaks.

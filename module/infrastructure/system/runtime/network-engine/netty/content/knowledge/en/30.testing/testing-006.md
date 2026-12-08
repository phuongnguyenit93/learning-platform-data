# Testing Future Results, Write Failures, and Channel Close

In Netty, network operations such as connecting, writing data, and closing connections usually complete asynchronously. Calls return a ChannelFuture so the application knows whether the operation has finished, whether it succeeded or failed, and what caused an error. Simply calling `writeAndFlush()` and ignoring the Future can cause a program to silently miss write errors, continue sending data over a broken connection, or release resources at the wrong time.

This lesson focuses on three tasks: observing write operation outcomes, testing failure branches, and verifying the Channel close lifecycle. The examples use Java, Netty, and JUnit 5; the pipeline tests use EmbeddedChannel so no real sockets need to be opened.

## 1. Objectives and scope

After this lesson, you will be able to:

- Distinguish ChannelFuture, ChannelPromise, write operations, and Channel close events.
- Register listeners to handle successful or failed write outcomes.
- Inspect error causes via `cause()` and choose an appropriate handling policy.
- Distinguish the Future returned by `close()` from `closeFuture()`, which tracks when the Channel actually closes.
- Use EmbeddedChannel to test successful writes, failed writes, and Channel closing.
- Avoid blocking the EventLoop when awaiting Futures, while verifying proper ByteBuf release.

This topic belongs to the testing section of the Netty module. It complements building asynchronous clients/servers, structuring ChannelPipelines, handling ByteBufs, and controlling write flow when a Channel is no longer able to accept more data.

## 2. What does ChannelFuture represent?

Calls such as `connect()`, `writeAndFlush()`, or `close()` do not necessarily complete immediately when the method returns. Netty returns a ChannelFuture bound to the Channel to report the result later.

Commonly checked states and methods:

| Component | Meaning |
|---|---|
| `isDone()` | The operation has finished, whether successfully or with failure |
| `isSuccess()` | The operation finished successfully |
| `cause()` | The failure cause if the operation failed; typically `null` if succeeded or incomplete |
| `addListener(...)` | Registers a callback to run when the Future completes |
| `await(...)` | Waits with a time limit; does not rethrow the Future's failure cause |
| `sync()` | Waits for completion and rethrows the cause if the operation failed |

Do not infer success from `isDone()` alone: a failed Future is also done. The standard checking pattern is waiting for the Future to finish, then branching on `isSuccess()` and inspecting `cause()` if needed.

### 2.1. ChannelFuture and ChannelPromise

**ChannelFuture** is the read-only interface for observing the result of an asynchronous operation. Most application code receives a Future from Channel methods and registers listeners.

**ChannelPromise** is a writable Future that can be completed by the component performing the operation. It commonly appears in handler methods such as `write(...)` on a ChannelOutboundHandler. The handler either forwards the message down the pipeline along with the Promise, or, if handling the message itself, completes the Promise with success or failure.

Example of an outbound handler forwarding the operation:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx,
        Object msg,
        ChannelPromise promise) {
    ctx.write(msg, promise);
}
~~~

When a handler does not forward the operation and instead decides to fail it, it must release the message if it owns it and complete the Promise:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx,
        Object msg,
        ChannelPromise promise) {
    ReferenceCountUtil.release(msg);
    promise.tryFailure(new IOException("Unable to write message"));
}
~~~

`tryFailure(...)` is useful when attempting to fail a Promise without throwing if it has already been completed. In real handlers, ensure every execution path forwards or completes the Promise so Futures never hang indefinitely.

### 2.2. Writing and flushing

`write(msg)` places a message into the outbound write stream. It may not be pushed out until the pipeline calls `flush()`. `writeAndFlush(msg)` combines both steps, making it convenient for sending standalone messages.

~~~java
ChannelFuture future = channel.writeAndFlush(message);
~~~

The returned Future reflects the outcome of the local write operation. A successful Future does not prove that the remote application received, decoded, or processed the message. Over TCP, the data may have only been accepted into the OS send buffer. Over UDP, local send completion likewise does not confirm the datagram reached its destination.

If business logic needs confirmation that the remote peer processed the message, the application protocol must provide explicit acknowledgment—such as an ACK carrying a message ID or a matching response. Never treat a successful write Future as a business acknowledgment.

## 3. Handling write results in applications

Listeners are the right way to handle asynchronous operations. Register the listener immediately after calling the operation so even very fast completions are handled.

~~~java
ChannelFuture future = channel.writeAndFlush(message);

future.addListener((ChannelFutureListener) result -> {
    if (result.isSuccess()) {
        log.debug("Write succeeded on channel {}", result.channel().id());
        return;
    }

    Throwable cause = result.cause();
    log.warn(
        "Write failed on channel {}",
        result.channel().id(),
        cause
    );

    // Apply the application's error policy here.
});
~~~

The snippet assumes the application has a configured logger. In the listener, log enough context for tracing—such as Channel ID, remote address, message ID, and error cause. Avoid logging sensitive message contents.

### 3.1. Causes of write failures

Common scenarios include:

- The Channel was already closed before the write ran.
- The TCP connection was reset or the socket encountered an I/O error.
- A pipeline handler rejected the message or threw an exception.
- An encoding, validation, or message transformation error occurred in the outbound pipeline.
- The transport could no longer write data.

The application should decide what to do based on the cause and session state. It may drop the message, mark the session failed, retry under a bounded policy, or close the Channel. Never blindly retry every failure: retries can produce duplicate messages if the protocol lacks idempotency or message IDs.

### 3.2. When should the Channel be closed?

Netty provides a built-in listener to close the Channel when a Future fails:

~~~java
channel.writeAndFlush(message)
       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
~~~

This is a concise option when application policy dictates that a failure on this operation renders the connection unusable. If you need to log, update session state, or classify errors, use a custom listener and close the Channel explicitly.

Not every write failure requires closing the connection. For example, a handler may reject a malformed message before any bytes hit the transport while the Channel itself remains usable. The policy must match the protocol and the stage where the failure occurred.

### 3.3. Listeners execute on the EventLoop

ChannelFuture listeners are normally executed by the EventExecutor attached to the Channel, usually that Channel's EventLoop. Therefore, callbacks must be short and non-blocking:

- Do not call `sync()` or `await()` to wait on another operation inside the EventLoop.
- Do not perform synchronous network calls, large file reads, or heavy CPU processing inside the callback.
- Do not use `Thread.sleep()` to delay processing.
- If heavy work is needed, offload it to an appropriate executor; when returning to write to the Channel, intentionally preserve message ordering and session state.

Waiting on a Future on the EventLoop can prevent that very EventLoop from performing the I/O required for the Future to complete. The result can be a deadlock or stalling every Channel sharing that EventLoop.

## 4. Testing Channel close

Distinguish two similarly named APIs:

| API | Role |
|---|---|
| `channel.close()` | Requests closing the Channel and returns the Future for the close operation |
| `channel.closeFuture()` | Returns the Future that completes when the Channel has actually closed |

You can register a listener on `closeFuture()` right after creating a Channel to track its entire lifecycle:

~~~java
channel.closeFuture().addListener(closed -> {
    log.info("Channel {} closed", channel.id());
});
~~~

To actively close and inspect the outcome of the close request:

~~~java
ChannelFuture closeResult = channel.close();

closeResult.addListener(result -> {
    if (result.isSuccess()) {
        log.debug("Channel close request completed");
    } else {
        log.warn("Failed to close Channel", result.cause());
    }
});
~~~

`closeFuture()` is useful when multiple components need to know when a connection ends—for example, to clean up session state or cancel work tied to the Channel. Listeners can be registered before or after the Channel closes; if the Future is already complete, Netty still notifies the listener.

Never call `closeFuture().sync()` inside a handler or listener running on the EventLoop. In asynchronous application code, register a listener. In tests, wait only from the test thread with an explicit timeout.

## 5. Testing with EmbeddedChannel

`EmbeddedChannel` provides an embedded in-memory Channel that lets you push messages through the pipeline and check outcomes without starting a server or opening real network ports. It is well-suited for testing handler logic, Futures, and resource management at the pipeline level.

`EmbeddedChannel` does not fully simulate OS, TCP, UDP, or real network errors. Scenarios such as peer connection resets, network timeouts, and TLS behavior over real transport require complementary integration tests.

### 5.1. Testing a successful write

When a write succeeds, the Future must complete with `isSuccess() == true`. Outbound messages can be pulled from `EmbeddedChannel` to assert their contents.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.CharsetUtil;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ChannelFutureTest {

    @Test
    void writeAndFlushCompletesSuccessfully() {
        EmbeddedChannel channel = new EmbeddedChannel();

        try {
            ByteBuf message =
                Unpooled.copiedBuffer("ping", CharsetUtil.UTF_8);

            ChannelFuture future = channel.writeAndFlush(message);
            channel.runPendingTasks();

            assertTrue(future.isDone());
            assertTrue(future.isSuccess());

            ByteBuf outbound = channel.readOutbound();
            assertNotNull(outbound);
            try {
                assertEquals("ping", outbound.toString(CharsetUtil.UTF_8));
            } finally {
                outbound.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Because the test retrieves the `ByteBuf` from the outbound queue, the test is responsible for releasing that buffer. `finishAndReleaseAll()` cleans up remaining messages in `EmbeddedChannel` and closes the Channel so the test leaves no reference-counted leaks.

### 5.2. Creating an outbound handler to simulate write failures

To test failure paths deterministically, install an outbound handler that explicitly fails the Promise. The handler below consumes the message, releases it, and marks the Promise as failed.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;

import java.io.IOException;

final class FailingOutboundHandler extends ChannelOutboundHandlerAdapter {

    @Override
    public void write(
            ChannelHandlerContext ctx,
            Object msg,
            ChannelPromise promise) {
        ReferenceCountUtil.release(msg);
        promise.tryFailure(new IOException("Simulated write failure"));
    }
}
~~~

This handler does not call `ctx.write(...)` because it terminates the operation itself. Therefore, it must release the message it took ownership of. If a handler forwards the message via `ctx.write(msg, promise)`, it must not release that message locally.

### 5.3. Testing a failed Future and its cause

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.CharsetUtil;
import java.io.IOException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class FailedWriteTest {

    @Test
    void failedWriteCompletesFutureWithCause() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new FailingOutboundHandler());

        try {
            ChannelFuture future = channel.writeAndFlush(
                Unpooled.copiedBuffer("payload", CharsetUtil.UTF_8)
            );
            channel.runPendingTasks();

            assertTrue(future.isDone());
            assertFalse(future.isSuccess());
            assertNotNull(future.cause());
            assertTrue(future.cause() instanceof IOException);
            assertEquals(
                "Simulated write failure",
                future.cause().getMessage()
            );
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test verifies three separate facts: the operation finished, it failed, and the Future preserved the failure cause. Checking `isDone()` alone would miss the difference between success and failure.

### 5.4. Testing Channel close

You can observe `closeFuture()` and inspect the Future returned by `close()`:

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicBoolean;

import static org.junit.jupiter.api.Assertions.*;

class ChannelCloseTest {

    @Test
    void closeCompletesCloseFuture() {
        EmbeddedChannel channel = new EmbeddedChannel();
        AtomicBoolean closeNotified = new AtomicBoolean(false);

        try {
            channel.closeFuture().addListener(
                future -> closeNotified.set(true)
            );

            ChannelFuture closeResult = channel.close();
            channel.runPendingTasks();

            assertTrue(closeResult.isDone());
            assertTrue(closeResult.isSuccess());
            assertTrue(channel.closeFuture().isDone());
            assertTrue(closeNotified.get());
            assertFalse(channel.isOpen());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

The test verifies that the close request completed, `closeFuture()` was notified, and the Channel is no longer open. In real applications, `closeFuture()` listeners clean up session resources; embedded tests verify listener registration and reaction logic when the Channel terminates.

### 5.5. Testing writing after the Channel has closed

Another essential test case is attempting to write after the Channel closes. The Future must report failure, and the message must be released according to Netty's ownership rules.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.CharsetUtil;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class WriteAfterCloseTest {

    @Test
    void writeAfterCloseFails() {
        EmbeddedChannel channel = new EmbeddedChannel();

        try {
            channel.close();
            channel.runPendingTasks();

            ChannelFuture future = channel.writeAndFlush(
                Unpooled.copiedBuffer("late", CharsetUtil.UTF_8)
            );
            channel.runPendingTasks();

            assertTrue(future.isDone());
            assertFalse(future.isSuccess());
            assertNotNull(future.cause());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Do not couple this test to a specific error message string unless the test actually needs to verify the exception type. What matters is that writing after close does not report success. If the application relies on a specific exception type like `ClosedChannelException`, test that type in a dedicated test and pin the Netty version used in the project.

## 6. Waiting for Futures in integration tests

In tests using Bootstrap and real sockets, a Future may not be done the instant the method returns. Do not immediately read `isSuccess()` and conclude the operation failed. Wait with a timeout from the test thread:

~~~java
import java.util.concurrent.TimeUnit;

boolean completed = future.await(3, TimeUnit.SECONDS);

assertTrue(completed, "Future did not complete within test timeout");
assertTrue(
    future.isSuccess(),
    () -> "Operation failed: " + future.cause()
);
~~~

`await(timeout, unit)` returns a boolean indicating whether the Future finished within the time limit. It does not throw the Future's failure cause. If you use `sync()` in tests, be prepared to handle the exception thrown when a Future fails.

Wait only from the test thread or a coordinator thread that is not the Channel's EventLoop. Never place such blocking waits inside `channelRead()`, `write()`, or listeners running on the EventLoop. For callback-based tests, you can use a `CountDownLatch` or a test framework synchronization primitive, always with a timeout so tests never hang forever.

## 7. Write Futures and backpressure

A single write's Future answers the question: what outcome did that write operation finish with? It does not replace Netty's backpressure mechanism.

As outbound data grows, a Channel may become unwritable upon crossing `WriteBufferWaterMark` thresholds. The application must observe `channel.isWritable()` or handle `channelWritabilityChanged()` to pause and resume producers:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (!ctx.channel().isWritable()) {
        pauseProducingMessages();
    } else {
        resumeProducingMessages();
    }

    ctx.fireChannelWritabilityChanged();
}
~~~

The two producer control methods in the example represent application logic. When the producer resumes, the application must still handle write Future results and enforce queue bounds. Registering listeners on every message while continuing to produce unbounded data will still cause excessive memory growth.

## 8. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `writeAndFlush()` and ignoring the Future | Write errors go unhandled and unlogged | Register a listener and inspect `cause()` |
| Checking only `isDone()` | Confuses failed operations with successful ones | Check `isSuccess()` after completion |
| Calling `sync()` on the EventLoop | Blocks I/O processing, risking deadlock | Use asynchronous listeners |
| Assuming write success means peer processed data | Loses business-level confirmation | Use protocol-level ACKs or responses |
| Closing the Channel on every write error | May drop a connection that is still usable | Classify the cause and apply an appropriate policy |
| Handler consumes `ByteBuf` without releasing | Reference-counted memory leak | Release when the handler ends its ownership |
| Releasing `ByteBuf` after handing ownership to pipeline | Can cause reference count errors | Follow ownership transfer rules |
| Using `Thread.sleep()` to wait for I/O in tests | Slow and flaky tests | Wait on Futures or callbacks with timeouts |
| Relying solely on `EmbeddedChannel` for real-network conclusions | Misses transport and OS-level bugs | Add integration tests |

### 8.1. ByteBuf ownership rules during writes

When passing a message into the outbound pipeline, the application transfers responsibility for that message to the pipeline per Netty's contract. After handing it over, never arbitrarily release the same reference on the caller side. If a custom handler receives a message and does not forward it, that handler must release the message when finished.

In tests, messages retrieved via `readOutbound()` or `readInbound()` become resources the test must manage. Release them after assertions, or use `finishAndReleaseAll()` to clean up messages remaining inside `EmbeddedChannel`.

## 9. General processing flow

~~~mermaid
flowchart TD
    A["Call writeAndFlush(message)"] --> B["Receive ChannelFuture"]
    B --> C["Register listener"]
    C --> D{"Future succeeded?"}
    D -->|Yes| E["Record local operation completed"]
    D -->|No| F["Read cause() and log"]
    F --> G{"Session policy"}
    G -->|Can continue| H["Handle or controlled retry"]
    G -->|Connection unusable| I["Close Channel"]
    I --> J["closeFuture() notifies Channel closed"]
    E --> K["Wait for ACK if business requires"]
~~~

This flow separates three levels of outcome: the write operation's Future, the decision to keep or close the connection, and confirmation at the application protocol layer. That prevents confusing local write completion with business processing at the peer.

## 10. Checklist for reviews and writing tests

Before finishing Future handling, verify:

- [ ] Every critical write operation has a failure-handling path.
- [ ] Callbacks check `isSuccess()` and read `cause()` when needed.
- [ ] Retry policies are bounded and do not create unintended duplicate messages.
- [ ] Closing the Channel matches the error type and session state.
- [ ] `closeFuture()` is used to track when the Channel actually closes.
- [ ] No synchronous waiting occurs on the EventLoop.
- [ ] Handlers obey `ByteBuf` ownership and reference counting rules.
- [ ] Tests cover successful writes, failed writes, Channel close, and writes after close.
- [ ] Asynchronous tests have timeouts and always clean up `EmbeddedChannel`.
- [ ] Integration tests verify behaviors that depend on real transport.
- [ ] If business logic requires peer processing confirmation, the protocol has an explicit ACK or response.

## 11. Conclusion

ChannelFuture is the observation point for asynchronous operation outcomes in Netty. Handling Futures thoroughly helps applications catch write errors, choose retry or connection-close policies, and clean up resources on time. Combining non-blocking listeners, `closeFuture()`, and `EmbeddedChannel` enables clear testing of critical branches. For behavior that depends on real networks, add integration tests and application-protocol confirmations.

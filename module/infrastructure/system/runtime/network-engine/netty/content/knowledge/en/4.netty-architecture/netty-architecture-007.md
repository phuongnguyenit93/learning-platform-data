# ChannelFuture, ChannelPromise, and Asynchronous Results

## 1. The Problem: Calling a Network Operation Does Not Mean It Has Completed

Suppose a TCP client uses Netty to connect to a server and then send a message:

~~~java
ChannelFuture connected = bootstrap.connect("127.0.0.1", 9000);
~~~

When **connect(...)** returns, the connection may **still be establishing**. Calling **channel.writeAndFlush(...)** to send data also returns a **ChannelFuture**: Netty may need to wait on the EventLoop, pipeline, and socket to process the write.

This raises three questions:

1. How do we know whether an operation **has finished**, **succeeded**, or **failed**?
2. How do we handle results **without blocking an EventLoop** serving multiple Channels?
3. When building a custom outbound handler, who has the right to **mark a write operation as succeeded or failed**?

Netty solves this with two related concepts:

- **ChannelFuture**: an object for **observing the outcome** of an asynchronous operation bound to a Channel.
- **ChannelPromise**: a `ChannelFuture` with the added ability to **complete the outcome**; the component executing the operation can report success/failure through the promise.

In the **Netty Architecture** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module, these two objects connect components already studied such as **EventLoop**, **Channel**, **ChannelPipeline**, handlers, codecs, and TCP/UDP transports. Understanding them also supports managing **ByteBuf**, backpressure, TLS, **EmbeddedChannel** testing, and avoiding blocking calls inside the EventLoop.

### Learning Objectives

By the end of this lesson, you can:

1. Distinguish **ChannelFuture**, **ChannelPromise**, and business-layer futures.
2. Use **addListener**, **isSuccess**, and **cause** to handle success/failure without blocking threads.
3. Distinguish **sync()**, **await()**, and listeners; know when **blocking waits are forbidden**.
4. Implement outbound handlers using **ChannelPromise** properly, avoiding double completion or swallowed error signals.
5. Test write success/failure using **EmbeddedChannel** and understand the limits of "write succeeded."

## 2. Future and Promise in Netty Architecture

In the Netty 4.1.x API, asynchronous result types build on **io.netty.util.concurrent.Future** and **Promise**, extending **java.util.concurrent.Future** with listener support.

~~~text
java.util.concurrent.Future<V>
             |
             v
io.netty.util.concurrent.Future<V>
             |                ^
             |                |
             |         Promise<V> (allows completion)
             |                ^
             v                |
ChannelFuture  <--------- ChannelPromise
 (Future<Void>)          (Future<Void> + Promise<Void>)
~~~

This diagram is conceptual: **ChannelFuture** extends `Future` for Channel operations, while **ChannelPromise** is simultaneously a **ChannelFuture** and a **Promise<Void>**. The success value of a typical `ChannelFuture` is **Void**; it indicates completion status rather than returning how many bytes the peer read.

| Feature | ChannelFuture | ChannelPromise |
| --- | --- | --- |
| Primary purpose | Observe an in-flight operation and its outcome | Observe **and** allow the executor to complete the outcome |
| Has **channel()** | Yes | Yes |
| Has **addListener(...)** | Yes | Yes |
| Has **isDone/isSuccess/cause** | Yes | Yes |
| Has **setSuccess()/setFailure(...)** | Not via this interface | Yes |
| Where it typically appears | Result of **bind/connect/write/close** returned to callers | Parameter of **write(ctx, msg, promise)** in outbound pipelines, or created by async operation authors |
| Who is responsible for completion? | Internal component executing the operation, not the observer | Component that **owns** the operation and promise |

A practical mental model:

~~~text
Caller: "Please write this message" ----------> Netty outbound pipeline / transport
       |                                           |
       | receives ChannelFuture                    | completes operation
       |                                           v
       +-------- reads status <--------------- ChannelPromise
                 or listener                   success / failure
~~~

**A promise is not a status variable for any handler to arbitrarily mark successful.** It is the authority and responsibility of whichever component actually completes the operation. If a handler simply forwards a write call to the next handler, it must **forward the promise**, letting downstream layers complete it when appropriate.

## 3. States of a ChannelFuture

An asynchronous operation normally starts **pending**, then transitions to **one of the terminal states**:

~~~mermaid
stateDiagram-v2
    [*] --> Pending: operation requested
    Pending --> Success: completed successfully
    Pending --> Failure: completed with Throwable
    Pending --> Cancelled: cancellation accepted
    Success --> [*]
    Failure --> [*]
    Cancelled --> [*]
~~~

Observation APIs:

| Method | Meaning | Caveat |
| --- | --- | --- |
| **isDone()** | Operation reached a terminal state | Includes success, failure, or cancellation |
| **isSuccess()** | Completed successfully | Returns true only after successful completion |
| **cause()** | Failure cause if failed with an exception | Never read `cause` assuming it is always non-null |
| **isCancelled()** | Terminated due to cancellation | Not every Future/operation is cancellable |
| **channel()** | Channel associated with the operation | Even on a failed future, usable to identify the Channel to handle |
| **addListener(...)** | Registers callback when future finishes | Ideal for handling outcomes without blocking the EventLoop |

Example reading a future's status **once certain it has completed**:

~~~java
if (future.isSuccess()) {
    System.out.println("Netty operation succeeded");
} else if (future.isCancelled()) {
    System.out.println("Operation cancelled");
} else {
    System.err.println("Failed: " + future.cause());
}
~~~

Never infer that **!isSuccess()** always means **failed**: a **pending** future also returns false. When inspecting via polling, check **isDone()** first; in practice, listeners are clearer.

### Listener Registered Before or After Completion

If **addListener** is called while the future is pending, the listener is notified upon completion. If registered after the future already finished, Netty still arranges for the listener to be invoked. Do not write logic assuming the callback is guaranteed to run **synchronously** on the call stack of `addListener`.

## 4. Reading Asynchronous Results with ChannelFutureListener

This is the standard pattern for network operations in Netty:

~~~java
ChannelFuture writeFuture = channel.writeAndFlush(message);

writeFuture.addListener((io.netty.channel.ChannelFutureListener) completed -> {
    if (completed.isSuccess()) {
        System.out.println("Write to Netty transport succeeded");
    } else {
        Throwable cause = completed.cause();
        System.err.println("Write failed: " + cause);
        completed.channel().close();
    }
});
~~~

**ChannelFutureListener** receives a `ChannelFuture` in its **operationComplete(...)** callback. No polling **isDone()** in a **while** loop, and no spawning extra threads just to wait for writes to finish.

Built-in convenience listeners include:

- **ChannelFutureListener.CLOSE**: closes the Channel when the operation finishes, whether success or failure.
- **ChannelFutureListener.CLOSE_ON_FAILURE**: closes the Channel if the operation fails.
- **ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE**: turns write failures into exception events in the pipeline.

Built-in listeners are handy tools; choose them based on your **protocol's error policy**. Not every failed write should close the entire connection, and sometimes logging an error alone is insufficient.

### Where Do Listeners Run?

`ChannelFuture` listeners are invoked by Netty via the **executor bound to the promise/future**, normally the **Channel's EventLoop**. Therefore callbacks must be **fast**, avoiding synchronous database queries, blocking HTTP calls, sleeping, or long CPU computations. Completion can occur at varying times; do not rely on implicit execution ordering between listeners and other operations without explicit constraints.

If heavy business processing is needed after a write finishes, dispatch that work to a suitable executor with **bounded threads and queues**. When returning to access Channel or handler state, use Netty's safe dispatching mechanism when needed, such as **channel.eventLoop().execute(...)**. Never treat listeners as free venues for blocking tasks.

## 5. sync(), await(), and Why Not to Block the EventLoop

Netty supports blocking waits for completion. Distinguish three patterns:

| Usage | Mechanism | Error Handling | Suitable For |
| --- | --- | --- | --- |
| **addListener(...)** | Callback on future completion, non-blocking to caller | Check **isSuccess()/cause()** | Handlers and asynchronous execution paths |
| **sync()** | Blocks caller until done | Failures are rethrown as the appropriate exception | Startup/shutdown on the **main thread**, CLI tools, some tests |
| **await()** | Blocks caller until done | **Does not automatically rethrow** operation failure cause; must check manually | When blocking is justified and status is checked explicitly |

Example using **sync()** when starting a TCP server on the main thread:

~~~java
ChannelFuture bindFuture = serverBootstrap.bind(9000);
bindFuture.sync(); // main thread waits for bind to finish; bind errors are thrown.
Channel serverChannel = bindFuture.channel();

// main thread continues waiting for server shutdown:
serverChannel.closeFuture().sync();
~~~

Example using **await()** on a thread allowed to block:

~~~java
ChannelFuture future = bootstrap.connect("127.0.0.1", 9000);
future.await();
if (!future.isSuccess()) {
    throw new IllegalStateException("Unable to connect", future.cause());
}
~~~

**Never call `sync()`, `await()`, `get()`, or similar blocking waits inside an EventLoop while waiting on a future belonging to that same EventLoop.** This easily deadlocks: the blocked EventLoop cannot process the events required for the future to complete. Netty detects some dangerous waits and throws **BlockingOperationException**, yet detection does not replace non-blocking design responsibility.

~~~java
// WRONG: callback runs on the EventLoop.
@Override
public void channelRead(
        io.netty.channel.ChannelHandlerContext ctx, Object msg) {
    ctx.writeAndFlush(msg).syncUninterruptibly(); // Can deadlock/error.
}
~~~

The proper pattern is attaching a listener and returning control to the EventLoop:

~~~java
// Illustrates when msg ownership has been transferred to the write call.
@Override
public void channelRead(
        io.netty.channel.ChannelHandlerContext ctx, Object msg) {
    ctx.writeAndFlush(msg)
       .addListener(io.netty.channel.ChannelFutureListener.CLOSE_ON_FAILURE);
}
~~~

**Note on ByteBuf:** the forwarding pattern above works when the handler **transfers ownership** of the message to the outbound pipeline; do not continue using or releasing the message immediately afterward without its own reference count. If an inbound handler auto-releases, apply **retain/copy** appropriately. In practice, prefer handlers with explicit ownership contracts.

### await(timeout) Differs from Business Timeouts

**future.await(timeoutMillis)** returns whether the future **completed within the wait window**; if timed out, the future may **still be running**. Timing out on the wait call **does not automatically cancel** the operation or complete the promise.

~~~java
boolean finished = future.await(2_000); // Only on a thread allowed to block.
if (!finished) {
    // Operation may still complete after this point.
    System.err.println("Waited more than 2 seconds");
} else if (!future.isSuccess()) {
    System.err.println("Error: " + future.cause());
}
~~~

In asynchronous code, use **EventLoop** timers or appropriate timeout handlers and clearly define what happens when a deadline expires. Calling **ChannelFuture.cancel(...)** does not guarantee every network operation can be aborted, nor can it retract data the peer already received or business work already executed.

## 6. Which Netty Operations Return ChannelFuture?

| Operation | What Does the Future Reflect? | What the Future Does **Not** Guarantee |
| --- | --- | --- |
| **bootstrap.connect(...)** | Transport-level connection setup outcome | Peer authenticated identity, application logic ready |
| **serverBootstrap.bind(...)** | Address/port binding outcome | Application can serve every request or survive load limits |
| **channel.write(msg)** | Write operation queued and completed through pipeline/transport | Flushed immediately; remote app received it |
| **channel.writeAndFlush(msg)** | Write/flush outcome through pipeline and transport | Business ACK received or data processed by remote app |
| **channel.close()** | Outcome of Channel close request | Peer finished business transaction prior to closing |
| **channel.closeFuture()** | Signal that the Channel **has closed** | Whether any specific earlier write succeeded |

### write(...) and flush() Are Related but Distinct Operations

Netty lets you batch multiple writes before flushing:

~~~java
ChannelFuture first = channel.write(firstMessage);
ChannelFuture second = channel.write(secondMessage);
channel.flush();

first.addListener((io.netty.channel.ChannelFutureListener) f -> {
    if (!f.isSuccess()) {
        System.err.println("first write failed: " + f.cause());
    }
});
second.addListener((io.netty.channel.ChannelFutureListener) f -> {
    if (!f.isSuccess()) {
        System.err.println("second write failed: " + f.cause());
    }
});
~~~

**channel.write(...)** can return a pending future with the message staying in the outbound queue until flushed. **channel.flush()** does not return a `ChannelFuture` of its own; observe **each individual write's future**. A write call can fail early, so do not claim every future waits until flush to complete.

**ctx.writeAndFlush(...)** starts its outbound journey **from the current ChannelHandlerContext position**; **channel.writeAndFlush(...)** starts from the pipeline tail. This difference determines which outbound handlers see the message and thus which handler receives the **ChannelPromise**.

## 7. Success at Which Layer? Distinguishing Write, TLS, and Application ACK

When a **writeAndFlush ChannelFuture succeeds**, we know the **Netty/transport write** operation completed successfully. For TCP, this generally corresponds to data being handed off from Netty's write queue to the local I/O subsystem. It **does not prove**:

- The receiving host is still up and read the payload.
- The receiver's decoder parsed a complete frame.
- The receiving application persisted to a database or processed business logic.
- The receiver sent back a business ACK.

~~~mermaid
sequenceDiagram
    participant A as Netty Client
    participant O as Local transport
    participant B as Netty Server
    participant D as Business service
    A->>O: writeAndFlush(request)
    O-->>A: ChannelFuture write success
    Note over A: Local I/O completion only
    O->>B: bytes over network (may lag/fail)
    B->>D: decode and process request
    D-->>B: business result
    B-->>A: response / application ACK
    Note over A: ACK is another message to parse and correlate
~~~

**For UDP**, a succeeded write future means even less about datagram arrival: UDP provides neither ACKs nor retransmissions like TCP.

**For TLS**, Netty uses **SslHandler** with a dedicated future for the TLS handshake (**handshakeFuture()**). Success of the **TCP connectFuture** does not equal **TLS handshake success**. Likewise, a succeeded write future does not replace certificate verification or business confirmation. Each layer has its own completion event.

For example, a payment application needing to know a "transaction was recorded" must wait for an application response/ACK carrying a **request ID or transaction ID** and handle idempotency; it cannot treat **ChannelFuture.isSuccess()** as proof that money was transferred.

## 8. ChannelPromise: Who Sets the Outcome and When?

A **ChannelPromise** can be created via **channel.newPromise()**. It is used when an operation needs a completion object controlled by the implementer. Two main method pairs:

~~~java
ChannelPromise promise = channel.newPromise();

// Implementer side, on success branch:
promise.setSuccess();
// Or to avoid exceptions if the promise might already be completed:
boolean markedSuccess = promise.trySuccess();

// On failure branch (only one branch may terminate the promise):
// promise.setFailure(cause);
// boolean markedFailure = promise.tryFailure(cause);
~~~

This snippet **only illustrates the API**, not code executing success and failure back-to-back. In real execution, **only one final outcome** is permitted to win. **setSuccess/setFailure** throws an exception if already completed; **trySuccess/tryFailure** returns **false** if it can no longer be completed.

### Why ChannelPromise Appears in Outbound Handlers

When an outbound handler receives a write request, Netty calls:

~~~java
void write(
    ChannelHandlerContext ctx,
    Object msg,
    ChannelPromise promise
) throws Exception;
~~~

The handler has three main choices:

1. **Forward the write:** call **ctx.write(msg, promise)**, leaving downstream handlers and the transport responsible for completing the **original promise**.
2. **Reject before writing:** release ownership of **msg** if needed, then call **promise.tryFailure(cause)**.
3. **Perform replacement async work itself:** complete the promise only when the real work finishes; ensure every success, failure, and cancellation path is handled without losing or duplicating ownership.

**Do not do this:**

~~~java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) {
    ctx.write(msg, promise);
    promise.setSuccess(); // WRONG: transport may not have finished writing.
}
~~~

After **ctx.write(msg, promise)**, the promise was handed to the next layer. Marking success immediately here produces **false success** and masks subsequent write failures.

### How a Caller-Supplied Promise Differs from a Returned Future

When the application calls **channel.writeAndFlush(message)**, Netty allocates/manages completion and returns a `ChannelFuture`. The application can also supply its own promise:

~~~java
ChannelPromise supplied = channel.newPromise();
channel.writeAndFlush(message, supplied);

supplied.addListener((io.netty.channel.ChannelFutureListener) done -> {
    if (!done.isSuccess()) {
        System.err.println("Write failed: " + done.cause());
    }
});
~~~

Here the caller **created the promise**, yet **must not call `setSuccess` right after `writeAndFlush`**: completion authority belongs to the pipeline/transport executing the write. Common reasons to supply a promise manually involve coordinating with handler/framework logic, not forcing the operation to "succeed."

## 9. Complete Example: Writing Replies While Preserving ChannelPromise

The example below is a TCP line server using Netty 4.1.x. Each newline-terminated UTF-8 line forms a request. The server replies **ACK:** plus the line content. An outbound handler named **MaxUtf8Reply** checks reply size; if oversized, it **explicitly fails the promise** so the business handler receives the error via `ChannelFutureListener`.

Add compatible Netty 4.1.x dependencies to your Java project (e.g., **io.netty:netty-all** in a small lab) and place the code in **PromiseDemoServer.java**:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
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

public final class PromiseDemoServer {
    static final int MAX_INBOUND_LINE = 256;
    static final int MAX_OUTBOUND_BYTES = 128;

    static final class MaxUtf8Reply extends ChannelOutboundHandlerAdapter {
        private final int limit;

        MaxUtf8Reply(int limit) {
            this.limit = limit;
        }

        @Override
        public void write(ChannelHandlerContext ctx,
                          Object msg,
                          ChannelPromise promise) {
            if (msg instanceof String) {
                int bytes = ((String) msg)
                    .getBytes(StandardCharsets.UTF_8).length;
                if (bytes > limit) {
                    // Handler swallows msg, so handle ownership.
                    // release(String) is a no-op; good habit when generic.
                    ReferenceCountUtil.release(msg);
                    promise.tryFailure(new IllegalArgumentException(
                        "Outbound payload exceeds limit of " + limit + " bytes"));
                    return;
                }
            }

            // Do not call setSuccess(): preceding layer/transport
            // will complete the promise properly once written.
            ctx.write(msg, promise);
        }
    }

    static final class ReplyHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String request) {
            ChannelFuture sent =
                ctx.writeAndFlush("ACK:" + request + "\n");

            sent.addListener((ChannelFutureListener) done -> {
                if (!done.isSuccess()) {
                    System.err.println(
                        "Failed to send ACK: " + done.cause());
                    done.channel().close();
                }
            });
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("line",
                                new LineBasedFrameDecoder(MAX_INBOUND_LINE))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            // Place guard closer to ReplyHandler than encoder:
                            // outbound goes ReplyHandler -> guard -> encoder.
                            .addLast("guard",
                                new MaxUtf8Reply(MAX_OUTBOUND_BYTES))
                            .addLast("reply", new ReplyHandler());
                    }
                });

            // Bind loopback only for easy local practice.
            ChannelFuture bound = server.bind("127.0.0.1", 9000);
            bound.sync(); // Main thread is allowed to wait on bind result.

            Channel listening = bound.channel();
            System.out.println("Listening: 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### Tracing the Path of One Write

Suppose the client sends **ping\n**:

~~~text
TCP bytes
   |
   v
LineBasedFrameDecoder
   |
StringDecoder -> "ping"
   |
ReplyHandler: ctx.writeAndFlush("ACK:ping\n")
   |
   | ChannelFuture returned to ReplyHandler
   v
MaxUtf8Reply: checks 9 bytes, forwards ctx.write(msg, promise)
   |
StringEncoder: String -> UTF-8 ByteBuf
   |
Transport: performs write
   |
   +-- SUCCESS -----------> Promise success -> listener invoked
   |
   +-- FAILURE -----------> Promise failure -> listener logs and closes
~~~

If the outbound `String` exceeds **128 bytes**, **MaxUtf8Reply** blocks it right before the encoder, calls **tryFailure**, and does not pass it down to the transport. The listener attached to the `ChannelFuture` in **ReplyHandler** receives the failure because **the same promise flows throughout** the outbound pipeline.

Key point on **handler order**: a **ctx.writeAndFlush(...)** issued from `ReplyHandler` travels backward toward the pipeline head. Thus the guard is placed **after `StringEncoder` in the `addLast` list** so it inspects the **String before `StringEncoder` converts it to `ByteBuf`**. Reversing the order makes the guard only see a `ByteBuf` or miss the write.

This server demonstrates protocol and promise mechanics; it does not provide TLS, authentication, rate limiting, idle timeouts, or public-Internet deployment hardening.

## 10. Testing Success/Failure with EmbeddedChannel

**EmbeddedChannel** executes the pipeline in memory and verifies that **the promise completes properly** without binding a real socket. The JUnit 5 test below assumes **PromiseDemoServer** and the test class are in the same package:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class PromiseDemoServerTest {
    @Test
    void writableMessageCompletesAndEncodes() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new PromiseDemoServer.MaxUtf8Reply(8)
        );
        ByteBuf output = null;

        try {
            ChannelPromise promise = channel.newPromise();
            channel.writeAndFlush("OK\n", promise);
            channel.runPendingTasks();

            assertTrue(promise.isDone());
            assertTrue(promise.isSuccess());
            assertNull(promise.cause());

            output = channel.readOutbound();
            assertNotNull(output);
            assertEquals("OK\n",
                output.toString(StandardCharsets.UTF_8));
        } finally {
            if (output != null) {
                output.release();
            }
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void oversizedMessageFailsOriginalPromise() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new PromiseDemoServer.MaxUtf8Reply(8)
        );

        try {
            ChannelPromise promise = channel.newPromise();
            channel.writeAndFlush("123456789", promise);
            channel.runPendingTasks();

            assertTrue(promise.isDone());
            assertFalse(promise.isSuccess());
            assertTrue(promise.cause() instanceof IllegalArgumentException);
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Test explanation:**

- In the valid case, the outbound guard forwards the **original promise**, the encoder creates a `ByteBuf`, and `EmbeddedChannel` writes it outbound. The test reads the `ByteBuf` and **releases()** it after inspection.
- In the oversized case, the guard rejects it directly, reporting the failure on the **original promise**; no outbound `ByteBuf` is produced.
- **runPendingTasks()** drives any scheduled tasks queued inside `EmbeddedChannel` when needed.
- Both tests focus on **pipeline logic**, not proving real TCP transmission success. Add real socket integration tests covering timeouts, slow clients, and connection-close paths before operating in production.

### Why Must Tests Care About Ownership?

When **channel.writeAndFlush(ByteBuf)** accepts ownership of an outbound `ByteBuf`, the application must not manually call **release()** right after the call just because the future is still pending. Netty/the pipeline is responsible for releasing the message appropriately upon write completion or failure. When a test calls **readOutbound()** on `EmbeddedChannel`, **the test takes ownership of the returned `ByteBuf`** and must release it.

In a handler that **swallows a message** (does not forward), the handler must release a reference-counted object if it owns it, and then report failure or success on the promise accordingly. Receiving only **String** makes release a no-op, yet stating the ownership rule clearly prevents direct memory leaks if switched to **ByteBuf**.

## 11. Coordinating Multiple Operations and Managing Lifecycle

### 11.1. Connect First, Then Write

A common mistake is grabbing the Channel from `connectFuture` and sending immediately while the future is still pending. The clean pattern puts the next step inside the connect listener:

~~~java
// Assumes bootstrap already configured group, Channel class, and pipeline.
ChannelFuture connecting = bootstrap.connect("127.0.0.1", 9000);

connecting.addListener((io.netty.channel.ChannelFutureListener) connected -> {
    if (!connected.isSuccess()) {
        System.err.println("Connect failed: " + connected.cause());
        return;
    }

    io.netty.channel.Channel channel = connected.channel();
    ChannelFuture sent = channel.writeAndFlush(
        io.netty.buffer.Unpooled.copiedBuffer(
            "PING\n", java.nio.charset.StandardCharsets.UTF_8));

    sent.addListener((io.netty.channel.ChannelFutureListener) done -> {
        if (!done.isSuccess()) {
            System.err.println("Write failed: " + done.cause());
            done.channel().close();
        }
    });
});
~~~

This snippet illustrates **dependency ordering**; it omits `Bootstrap`/`EventLoopGroup` lifecycle and client codecs. Never shut down `EventLoopGroup` immediately after registering the listener while the connection still needs to operate.

### 11.2. Multiple Futures Do Not Form an Atomic Transaction

Suppose an application must write two messages **A** and **B**. Those two write operations have two separate outcomes; A succeeding does not guarantee B succeeds, and B failing does not automatically "roll back" A from the peer. For protocols needing atomicity or transactional confirmation, design **transaction IDs, ACKs, retries, and idempotency** at the application layer.

**ChannelFuture** is an **I/O operation completion mechanism**, not a distributed transaction manager.

### 11.3. Bridging from Netty Future to CompletableFuture

When integrating with libraries using **CompletableFuture**, write a result adapter:

~~~java
java.util.concurrent.CompletableFuture<Void> completion =
    new java.util.concurrent.CompletableFuture<>();

ChannelFuture write = channel.writeAndFlush(message);
write.addListener((io.netty.channel.ChannelFutureListener) done -> {
    if (done.isSuccess()) {
        completion.complete(null);
    } else if (done.isCancelled()) {
        completion.cancel(false);
    } else {
        completion.completeExceptionally(done.cause());
    }
});
~~~

This adapter only bridges **observed completion**. Cancelling the **CompletableFuture** does not automatically cancel the Netty operation, and successful completion still means only **write-layer success**. If chained **thenApply/whenComplete** steps perform heavy work, choose an explicit executor and avoid accidentally pulling blocking work onto the EventLoop.

### 11.4. Deadlines and Cancellation

Asynchronous operations can also stall longer than desired. When setting deadlines, identify precisely **which operation is being timed out**:

- **Connect timeout:** caps connection establishment time, usually configured via **ChannelOption.CONNECT_TIMEOUT_MILLIS** on clients.
- **Write timeout:** caps a stalled write operation, using **WriteTimeoutHandler** where appropriate in the pipeline.
- **Read/idle timeout:** limits idle connections via **ReadTimeoutHandler/IdleStateHandler** as appropriate.
- **Application request timeout:** waits for a **business response** matching a request ID; the application must complete the business promise/future when the response arrives or expires.
- **TLS handshake timeout:** monitor **SslHandler.handshakeFuture()** specifically and configure TLS timeouts.

A write-layer timeout does not prove the peer received nothing. When retrying, clarify idempotency and the uncertain outcome of the prior attempt.

## 12. Combining Future/Promise with Backpressure

Writing asynchronously **avoids blocking the EventLoop**, yet it does not stop an application from producing data faster than the socket can send.

~~~mermaid
flowchart TD
    A["Application creates message"] --> B{"channel.isWritable()?"}
    B -->|Yes| C["write / flush"]
    C --> D["ChannelFuture pending"]
    D --> E{"Completed?"}
    E -->|Success| F["Update local write metrics"]
    E -->|Failure| G["Log / retry policy / close"]
    B -->|No| H["Throttle producer / bounded wait / reject"]
    H --> I["channelWritabilityChanged: re-evaluate"]
~~~

**Channel.isWritable()** and **WriteBufferWaterMark** report the Channel's write-queue status against configured thresholds. They **do not guarantee** the next write will succeed, nor are they peer ACKs.

Important principles:

1. **Never create unbounded ChannelFutures and retain them all in a List.** Every message and callback holds resources; unbounded outstanding work bloats heap/direct memory.
2. **Cap pending message/byte counts.** Combine watermarks with application-level bounds and producer throttling.
3. **Observe real failures.** Attach listeners or define error policies; never call `writeAndFlush` and ignore outcomes for critical operations.
4. **Never block waiting for writability.** Use **channelWritabilityChanged** or bounded queues; avoid **while (!channel.isWritable())** spinning on the EventLoop.
5. **Release ByteBuf per ownership contracts.** Code creating a message may keep an extra reference only if properly **retained**; never hand a message to the pipeline and release it early.

When multiple Channels share an EventLoop, one blocking listener or handler impacts **every Channel** served by that EventLoop. Proper Future/Promise practice is therefore not just writing listeners—it also means **keeping callbacks short and enforcing backpressure**.

## 13. Diagnosing Common Errors

| Symptom | Likely Cause | Remedy |
| --- | --- | --- |
| EventLoop hangs or throws **BlockingOperationException** | Called **sync/await/get** inside a callback | Use **addListener**, offload blocking work |
| Future has **isSuccess() == false** while **cause() == null** | Future is still pending | Check **isDone()**, wait via listener |
| Write listener reports success but client gets no reply | Write success confirms local I/O only | Require application response/ACK, timeouts, correlation |
| Handler writes yet future never completes | Handler swallowed msg without completing promise, or write not flushed | Forward **ctx.write(msg, promise)**; flush and handle all branches |
| Unexpected failure or **IllegalStateException** when setting result | Promise completed twice | Identify sole owner; use **trySuccess/tryFailure** where appropriate |
| Direct memory spikes with many pending writes | Poor backpressure, wrong `ByteBuf` ownership | Bound queues, check watermarks, retain/release properly |
| Promise succeeds before transport writes | Handler called **setSuccess** right after **ctx.write** | Remove premature `setSuccess`, forward promise to transport |
| Connect future succeeds yet TLS fails | TCP and TLS are two separate phases | Monitor **SslHandler.handshakeFuture()** separately |

### Distinguishing Netty Futures from Business Promises

An application can maintain its own **Promise<Response>** (or **CompletableFuture<Response>**) for a request expecting a peer response. That promise is completed when **the decoder receives a response matching the correlation ID**, not when `writeFuture` succeeds. If the peer returns a business error, the application promise can fail even though `writeFuture` succeeded.

An application can simultaneously track:

~~~text
connectFuture   -> TCP connection established
tlsFuture       -> TLS handshake complete
writeFuture     -> local transport write complete
responseFuture  -> received and validated application response
businessFuture  -> local business transaction complete
~~~

These futures have **different owners, lifetimes, outcomes, and error policies**. Separating these boundaries is foundational to building reliable protocols.

## 14. Practice Exercises

### Exercise A — Observing Pending, Success, and Failure

Use **EmbeddedChannel** from Section 10. Create a **ChannelPromise** before calling **writeAndFlush**, and log **isDone/isSuccess** before and after the call. Verify:

- Message **"OK\n"** produces an outbound `ByteBuf` and succeeds the promise.
- Message **"123456789"** exceeds the 8-byte limit, produces no outbound `ByteBuf`, and fails the promise.
- Attach **addListener** both before the operation and after completion; confirm both receive the final outcome without busy-waiting.

### Exercise B — Fixing a Broken Handler

An outbound handler does this:

~~~java
@Override
public void write(ChannelHandlerContext ctx, Object msg,
                  ChannelPromise promise) {
    ctx.write(msg, promise);
    promise.trySuccess();
}
~~~

Explain why this logic is dangerous even though **trySuccess()** does not throw when the promise already completed. Fix it by **forwarding the original promise** without marking completion prematurely, and add tests for cases where a decoder/encoder or transport fails.

### Exercise C — Distinguishing Local Write from ACK

Design a **requestId + payload** request. The client writes the request and monitors **writeFuture**; the server processes and returns a response with the matching **requestId**. Draw the sequence when **writeFuture succeeds but the response is lost**, and propose timeouts/retries and an idempotency policy.

### Exercise D — Overload Protection

Suppose a server generates 50,000 responses per second while some clients read only 100 responses per second. Design a per-Channel cap on pending bytes using **isWritable**, **WriteBufferWaterMark**, **channelWritabilityChanged**, and an appropriate drop/reject mechanism. Do not use `sync/await` to "wait for room" on the EventLoop.

### Self-Assessment Questions

1. What capability does **ChannelPromise** add beyond **ChannelFuture**? Who should call **setFailure**?
2. When is **isDone() == true** yet **isSuccess() == false**?
3. Why does **!isSuccess()** not prove by itself that an operation failed?
4. How does **sync()** differ from **await()** regarding failure cause propagation?
5. When an outbound handler calls **ctx.write(msg, promise)**, why must it not immediately call **promise.setSuccess()**?
6. Does a succeeded write **ChannelFuture** prove the remote application processed the data? Why or why not?
7. In a pipeline containing both `StringEncoder` and a guard checking `String`, in what order must they be placed so the guard receives `String` on writes from the business handler?
8. When passing a `ByteBuf` to an async write, what are the ownership and reference counting rules?
9. Can **TLS handshake future**, **write future**, and **response future** have three different outcomes?
10. Why must **ChannelFuture listeners** be paired with **backpressure** under high load?

**Completion criteria:** Learners handle Netty operation outcomes using listeners without blocking the EventLoop, pass and complete **ChannelPromise** with proper ownership in outbound pipelines, test both success and failure branches with **EmbeddedChannel**, and clearly distinguish **local write completion** from **peer business acknowledgment**.

### Reference APIs

- **Netty 4.1 API:** **ChannelFuture**, **ChannelFutureListener**, **ChannelPromise**, **Channel**, **ChannelHandlerContext**.
- **Netty 4.1 API:** **ChannelOutboundHandlerAdapter**, **DefaultChannelPromise**, **EmbeddedChannel**, **ReferenceCountUtil**.
- **Netty 4.1 API:** **WriteBufferWaterMark**, **SslHandler**, **WriteTimeoutHandler**.

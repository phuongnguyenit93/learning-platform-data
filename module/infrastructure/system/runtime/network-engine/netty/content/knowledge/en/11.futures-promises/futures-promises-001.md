# What ChannelFuture Represents in Network Operations

## 1. Returning from a Call Does Not Mean the Network Operation Has Completed

Suppose a Netty client executes:

~~~java
ChannelFuture connecting = bootstrap.connect("127.0.0.1", 9000);
~~~

The **connecting** variable is not an immediate boolean result. The **connect(...)** call typically returns quickly, while the TCP handshake or registering the Channel with the EventLoop may still be in progress. The caller needs a way to **track the state and receive a notification when the outcome is ready** without blocking the thread.

Similarly:

~~~java
ChannelFuture written = channel.writeAndFlush(message);
~~~

When the method returns, the message may still be waiting for a codec, an outbound handler, the EventLoop, or the transport to write it. Even when **written** completes successfully, that **does not prove the receiving peer has processed the business logic**.

**ChannelFuture is an object representing the asynchronous completion state of a Channel-bound operation**, such as **bind, connect, write, or close**. It enables the caller to receive the success/failure/cancellation outcome within the scope of that operation, rather than providing an application-layer acknowledgment mechanism by itself.

This lesson belongs to the **Futures and Promises** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module. Learners will connect this knowledge with **EventLoop**, **Channel**, **ChannelPipeline**, codecs, TCP/UDP transports, **ByteBuf** management and reference counting, backpressure, TLS, and **EmbeddedChannel** testing without blocking the event loop.

### Objectives

After this lesson, you will be able to:

1. Clearly state **which operation** a ChannelFuture is tracking, at **which layer**, and the **boundaries of its outcome**.
2. Distinguish **pending, success, failure, and cancellation** using the Netty API.
3. Use **ChannelFutureListener** instead of blocking when handling outcomes on the EventLoop.
4. Understand the role of **ChannelPromise** in completing outbound operations.
5. Distinguish the success of **connect/write/close**, the TLS handshake, and the application response.
6. Test write operation outcomes and ByteBuf ownership using EmbeddedChannel.

## 2. A Future Is the Outcome of *One Specific Operation*

### 2.1. Timeline of an Operation

~~~mermaid
sequenceDiagram
    participant A as Application
    participant E as EventLoop and Pipeline
    participant T as Local transport
    participant P as Peer
    A->>E: writeAndFlush(message)
    E-->>A: ChannelFuture (may be pending)
    E->>T: encode / write / flush
    T-->>E: Local completion or failure
    E-->>A: Future completes, invokes listener
    T-->>P: TCP/UDP delivery depending on network
    Note over A,P: Future does not itself confirm peer processed message
~~~

A typical sequence consists of:

- **T0 — Caller requests the operation:** calls bind/connect/write/close.
- **T1 — Caller receives ChannelFuture:** obtains an observable handle; the operation may or may not have completed yet.
- **T2 — Netty completes the operation:** the Future transitions to a terminal state; listeners are notified.
- **T3 — Peer receives and processes (if applicable):** this is a remote protocol step, **outside the default contract of writeFuture**.

An operation may finish very quickly, even before the caller manages to register a listener. This is valid: a Future is not required to remain in the pending state for any minimum duration.

### 2.2. Same Name Future, Different Scope of Success

| Netty Operation | A Successful Future Indicates | Does Not Guarantee |
| --- | --- | --- |
| **ServerBootstrap.bind(...)** | The listening Channel bound the address/port | That any client has connected, requests are served, or load limits are handled |
| **Bootstrap.connect(...)** | The connection completed at the transport level | That the TLS handshake succeeded or the peer processed a command |
| **Channel.write(msg)** | The write operation completed through the pipeline/transport when Future succeeds | That data was flushed immediately on call or the remote app read it |
| **Channel.writeAndFlush(msg)** | Writing and flushing completed according to Netty semantics | That there is a business ACK from the peer |
| **Channel.close()** | The request to close the Channel completed | That all prior data was processed by the peer |
| **Channel.closeFuture()** | Future tracking when **this Channel closes** | That a particular write succeeded or the entire transaction completed |

Note the difference between **close()** and **closeFuture()**: one method **requests closing**, while the other **observes the close event**. You can obtain closeFuture very early and attach a listener to know when the Channel reaches the end of its lifecycle.

### 2.3. Which Channel Is the Future Attached To?

**ChannelFuture.channel()** returns the associated Channel. For a bindFuture, that is usually the listening parent **ServerChannel**. For a TCP client's connectFuture, that is the **SocketChannel** on which the client is establishing the connection. For a writeFuture returned inside a server business handler, that is the **accepted child Channel** sending the response.

~~~java
ChannelFuture future = bootstrap.connect("127.0.0.1", 9000);
future.addListener((io.netty.channel.ChannelFutureListener) done -> {
    if (done.isSuccess()) {
        System.out.println("Connected: " + done.channel().remoteAddress());
    } else {
        System.err.println("Connect failed: " + done.cause());
        done.channel().close();
    }
});
~~~

This snippet is a callback example; **bootstrap** must already have its EventLoopGroup, Channel type, and initializer configured beforehand.

## 3. States and Observation Methods

In Netty 4.1.x, **ChannelFuture** extends **io.netty.util.concurrent.Future<Void>**. The success result type is **Void**: the Future object primarily carries **completion state**, not a response payload or the number of bytes received by the remote application.

~~~mermaid
stateDiagram-v2
    [*] --> Pending: operation starts
    Pending --> Success: completed successfully
    Pending --> Failure: completed with error
    Pending --> Cancelled: cancellation accepted
    Success --> [*]
    Failure --> [*]
    Cancelled --> [*]
~~~

| API | Meaning | Pitfall to Avoid |
| --- | --- | --- |
| **isDone()** | Future has terminated (success/failure/cancel) | Being done **does not equal** success |
| **isSuccess()** | Succeeded upon completion | Pending also returns false |
| **isCancelled()** | Cancelled successfully | Not every operation is cancellable |
| **cause()** | The cause if an error occurred | May be null if pending or success |
| **channel()** | Associated Channel | Does not itself provide a business result |
| **addListener(...)** | Register a callback on completion | Does not require the caller to wait blocking |
| **sync()/await()** | Wait for state by blocking the caller | Dangerous on the EventLoop |

**Common mistake:** seeing **isSuccess() == false** and immediately concluding the operation failed. A Future that is still running also has isSuccess equal to false. If you must inspect state without using a listener:

~~~java
if (!future.isDone()) {
    System.out.println("Pending");
} else if (future.isSuccess()) {
    System.out.println("Success");
} else if (future.isCancelled()) {
    System.out.println("Cancelled");
} else {
    System.err.println("Failure: " + future.cause());
}
~~~

Do not poll in a **while (!future.isDone())** loop that consumes CPU on the EventLoop. Doing so can starve the EventLoop itself of the chance to process the work needed for the Future to finish.

### Listeners Registered After Completion Still Work

**addListener(...)** can be registered before **or after** the Future has completed. When the result is available, the listener is still notified through Netty's executor mechanism. There is no need to write your own "check isDone then register" logic to avoid missing a callback.

At the same time, do not assume the callback **always runs immediately** on the call stack of addListener: the executor and scheduling may differ.

## 4. ChannelFutureListener: Non-Blocking Result Handling

A common pattern when writing a response:

~~~java
ChannelFuture sent = ctx.writeAndFlush(response);
sent.addListener((io.netty.channel.ChannelFutureListener) done -> {
    if (done.isSuccess()) {
        System.out.println("Local write completed");
    } else {
        System.err.println("Write failed: " + done.cause());
        done.channel().close();
    }
});
~~~

In this example, success means Netty's **local write completion**; it is not confirmation that the peer has read, decoded, persisted the data, or executed business logic.

Netty provides built-in listeners:

- **ChannelFutureListener.CLOSE**: closes the Channel after the Future completes.
- **ChannelFutureListener.CLOSE_ON_FAILURE**: closes when the operation does not succeed.
- **ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE**: forwards the error into the pipeline when the operation fails.

~~~java
ctx.writeAndFlush("PONG\n")
   .addListener(io.netty.channel.ChannelFutureListener.CLOSE_ON_FAILURE);
~~~

Use CLOSE_ON_FAILURE only when it fits your protocol policy; not every write error should trigger a retry or shut down the entire service.

### Where Does the Listener Run?

A ChannelFuture's listener is usually executed by Netty via the **executor bound to the Future/Promise**, typically the **Channel's EventLoop**. Therefore, the listener must be **short** and must not perform **blocking JDBC**, synchronous HTTP, **Thread.sleep**, or overly long CPU work.

One worker EventLoop can serve many child Channels; a blocking listener on Channel A can delay other Channels sharing the same EventLoop. If heavy business logic is needed, offload it to a separate executor with a **bounded thread count and queue**, then handle the result and ownership safely.

## 5. sync(), await(), and Scope of Use

Code does not always have to be completely asynchronous everywhere. On the **main thread** in a demo program, waiting for bind/connect or shutdown with **sync()** can be reasonable. Inside an EventLoop callback, waiting on a Future belonging to that same loop easily causes a deadlock.

| Approach | Blocks Caller? | When the Operation Errors |
| --- | --- | --- |
| **addListener(...)** | Non-blocking | Listener reads isSuccess/cause |
| **sync()** | Yes | Rethrows the operation failure cause per Netty API |
| **syncUninterruptibly()** | Yes, does not exit on InterruptedException | Still reflects the operation error |
| **await()** | Yes | Does not automatically rethrow the error cause; must inspect |
| **await(timeout)** | Yes, until done or wait expires | Expiration does not automatically cancel the operation |

Valid example on the main thread:

~~~java
ChannelFuture bound = serverBootstrap.bind(9000);
bound.sync(); // Main thread waits and receives bind error if any.
Channel listening = bound.channel();
listening.closeFuture().sync();
~~~

**Wrong** example inside a callback on the EventLoop:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request)
        throws Exception {
    // Can deadlock: EventLoop must keep running for the write to complete.
    ctx.writeAndFlush("OK\n").sync();
}
~~~

Correct version:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request) {
    ctx.writeAndFlush("OK\n")
       .addListener(io.netty.channel.ChannelFutureListener.CLOSE_ON_FAILURE);
}
~~~

Netty can detect certain dangerous waits and throw **BlockingOperationException**. Do not treat that detection mechanism as a guarantee that all deadlocks will be prevented.

### Wait Timeout Is Not an Operation Deadline

~~~java
// Only use on a thread allowed to block.
boolean completed = future.await(2000);
if (!completed) {
    System.out.println("Wait timed out; Future may still be pending");
} else if (!future.isSuccess()) {
    System.out.println("Completed unsuccessfully: " + future.cause());
}
~~~

**await(timeout)** limits **how long the caller waits**. It does not configure a **connect timeout**, **write timeout**, or **application response timeout**; after the wait expires, the Future may still complete at any time.

## 6. write and flush: Which Operation Does the Result Belong To?

Netty separates **write(...)** from **flush()**:

1. **write(msg)** sends the message through the outbound pipeline and may queue it unflushed.
2. **flush()** requests pushing pending writes toward the transport.
3. **writeAndFlush(msg)** combines both steps.

~~~java
ChannelFuture a = channel.write(messageA);
ChannelFuture b = channel.write(messageB);
channel.flush();

a.addListener((io.netty.channel.ChannelFutureListener) done -> {
    if (!done.isSuccess()) {
        System.err.println("A failed: " + done.cause());
    }
});
b.addListener((io.netty.channel.ChannelFutureListener) done -> {
    if (!done.isSuccess()) {
        System.err.println("B failed: " + done.cause());
    }
});
~~~

**flush() does not itself return a ChannelFuture representing the entire batch**. The caller observes the future of each individual write. A write can also be rejected or fail early before flush, so do not assume all futures remain pending until flush.

With TCP, a single write call may be handled by multiple writes to the socket. Netty manages queues and partial writes; **writeFuture success does not mean an application ACK has been received from the server**. With UDP, a successful write likewise does not make datagrams reliable.

### ctx.writeAndFlush Differs from channel.writeAndFlush

**channel.writeAndFlush(...)** starts traversing outbound from **TailContext** toward HeadContext. **ctx.writeAndFlush(...)** starts from the **current ChannelHandlerContext** position, looking for outbound handlers ahead of it.

~~~text
HEAD -> Encoder(out) -> Business(in) -> Audit(out) -> TAIL
~~~

- Business calls **ctx.writeAndFlush(msg)**: goes through Encoder, and **skips Audit** behind it.
- Caller calls **channel.writeAndFlush(msg)**: starts from Tail, so it goes through Audit and then Encoder.

The starting point determines which handlers process the message and promise. No Future tracks a handler that **is not on the outbound path executed**.

## 7. TCP, TLS, and Application Success Are Three Separate Stages

A request-response over TLS may consist of:

~~~mermaid
flowchart TD
    A["TCP connectFuture success"] --> B["TCP connection established"]
    B --> C["SslHandler.handshakeFuture success"]
    C --> D["TLS ready per policy"]
    D --> E["writeFuture success"]
    E --> F["Peer receives, decodes, and processes"]
    F --> G["Application Response/ACK"]
~~~

The diagram shows the **ideal success branch**. Each step has its own deadline and failure modes.

| Outcome | Confirming Subject | Cannot Be Inferred |
| --- | --- | --- |
| **TCP connectFuture** | Netty transport | That TLS, authentication, or business protocol is ready |
| **SslHandler.handshakeFuture()** | TLS handler | That all subsequent application requests will succeed |
| **writeFuture** | Outbound pipeline/transport | That the peer has processed the request |
| **responseFuture** built by the application | Decoder + correlation logic | Does not itself guarantee the server task had an exactly-once effect |
| **businessFuture** built by the application | Business logic | Not equivalent to local write completion |

For example, a money transfer command has **writeFuture success** but the response is lost. The client does not know whether the server executed the command or not. Retries must have a **transaction/request ID**, timeout control, idempotency, and a result reconciliation policy; do not treat writeFuture as proof that the transaction completed.

### UDP and TLS

**NioDatagramChannel.writeAndFlush(DatagramPacket)** can return a successful Future when the local transport accepts the send operation. UDP can still lose, duplicate, or reorder datagrams. If confirmation is needed, the application protocol must provide message IDs and ACKs.

**TCP connect success** does not prove the TLS handshake succeeded. When using **SslHandler**, observe **handshakeFuture()** separately and handle certificates, timeouts, and TLS errors according to policy before trusting that the secure channel is ready.

## 8. Complete TCP Example: From connectFuture to Response

The Java example uses the **Netty 4.1.x** API. The project needs suitable Netty dependencies (a small practice exercise can use **io.netty:netty-all** at a single consistent version). Server and client run in separate processes, communicating only over **127.0.0.1:9000**.

The protocol consists of **UTF-8 messages terminated by a newline**. The client sends **PING**, and the server replies **PONG**. Because TCP is a byte stream, each side has a **LineBasedFrameDecoder** so a single read is not mistaken for a single message.

### 8.1. Server: bindFuture on Parent, writeFuture on Child

**LineFutureServer.java**

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class LineFutureServer {
    static final class ReplyHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String req) {
            String reply = "PING".equals(req) ? "PONG\n" : "ERR\n";

            ChannelFuture writeFuture = ctx.writeAndFlush(reply);
            writeFuture.addListener((ChannelFutureListener) done -> {
                if (done.isSuccess()) {
                    System.out.println("Local write completed on " +
                        done.channel().id().asShortText());
                } else {
                    System.err.println("Local write failed: " + done.cause());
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
                            .addLast("frame",
                                new LineBasedFrameDecoder(1024))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("reply", new ReplyHandler());
                    }
                });

            ChannelFuture bound = server.bind(
                new InetSocketAddress("127.0.0.1", 9000));
            bound.sync(); // Main thread waits for the bind result.

            Channel parent = bound.channel();
            System.out.println("Listening on 127.0.0.1:9000");
            parent.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

**Two Futures in the same server do not have the same meaning:** **bound** tracks binding the **parent NioServerSocketChannel**; **writeFuture** in ReplyHandler tracks the response on an **accepted child SocketChannel**. They must not be lumped together as "server succeeded" while ignoring operation scope.

The handler replies asynchronously via **ctx.writeAndFlush(...)**, traveling backward along the pipeline through **StringEncoder** to convert the String into a ByteBuf. It does not call **sync()** or sleep on the EventLoop.

### 8.2. Client: Chaining Steps with Listeners

**LineFutureClient.java**

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class LineFutureClient {
    static final class ResponseHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String response) {
            System.out.println("Application response: " + response);
            ctx.close();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Inbound error: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup(1);
        try {
            Bootstrap client = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(1024))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("response", new ResponseHandler());
                    }
                });

            ChannelFuture connecting =
                client.connect("127.0.0.1", 9000);

            connecting.addListener((ChannelFutureListener) connected -> {
                if (!connected.isSuccess()) {
                    System.err.println("Connect failed: " + connected.cause());
                    connected.channel().close();
                    return;
                }

                System.out.println("TCP connected");
                ChannelFuture written =
                    connected.channel().writeAndFlush("PING\n");

                written.addListener((ChannelFutureListener) done -> {
                    if (done.isSuccess()) {
                        System.out.println("Local request write completed");
                        // Not an application response/ACK.
                    } else {
                        System.err.println("Write failed: " + done.cause());
                        done.channel().close();
                    }
                });
            });

            // Only the main thread waits for the Channel to close.
            connecting.channel().closeFuture().sync();
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
~~~

When all steps complete, the client may print:

~~~text
TCP connected
Local request write completed
Application response: PONG
~~~

This is **typical log output**, with no absolute guarantee on the ordering of closely timed callbacks. Only **Application response: PONG** indicates that the client has received and decoded a response; request IDs and authentication are needed if the protocol has multiple concurrent requests or cannot trust every response.

**Demo limitations:** there is no application response timeout yet. If the server keeps the socket open without replying, the main thread can wait for a long time. Production needs read/idle timeouts, TLS, authentication, request IDs, message limits, and resource closing policies.

## 9. ChannelPromise: Who Is Allowed to Set the Result?

In the Netty API, **ChannelPromise** is both a **ChannelFuture** for observing and a **Promise<Void>** allowing the operation to be completed. An outbound handler can receive a promise in its **write(...)** method:

~~~java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) throws Exception {
    // ...
}
~~~

If the handler **forwards the operation**, it must pass the exact same promise along:

~~~java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg, ChannelPromise promise) {
    ctx.write(msg, promise);
    // The next layer/transport will complete the promise.
}
~~~

**Serious mistake:**

~~~java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg, ChannelPromise promise) {
    ctx.write(msg, promise);
    promise.trySuccess(); // WRONG: can report a false success.
}
~~~

**trySuccess()** does not prove any I/O has completed. If you mark success early and the transport later reports an error, the real error may be masked from the caller. **setSuccess/setFailure** can throw an exception if the promise is already completed; **trySuccess/tryFailure** return false if it cannot be completed. Regardless of which API is used, there must be **one owner responsible for completion at the right time**.

### When a Handler Rejects Outbound Data

If an outbound handler decides not to allow writing an oversized message, it must:

1. Not forward the message down to the transport.
2. **Release** the reference-counted message that it owns.
3. Call **promise.tryFailure(cause)** (or an appropriate error completion method) so the caller is notified.

**Never swallow the message and forget the promise**: the caller may wait on the Future forever. And once **ctx.write(msg, promise) has already been forwarded**, do not release the message a second time just because the Future is not done yet.

| Type | Purpose |
| --- | --- |
| **ChannelFuture** | Caller observes the result of a Channel-bound operation |
| **ChannelPromise** | The component owning the operation has the authority to complete the result |
| **Promise<Response>** or **CompletableFuture<Response>** created by the application | Tracks the business response, completing on matching correlation ID or timeout |

## 10. Testing ChannelFuture and Promise with EmbeddedChannel

**EmbeddedChannel** runs the pipeline in memory and lets you verify the success/failure of outbound operations without opening a TCP socket. This kind of test checks **Future/promise/ownership logic**; it does not prove data was sent through the kernel or received by a peer.

### 10.1. Outbound Handler Limiting ByteBuf

**RejectLargeWrite.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;

final class RejectLargeWrite extends ChannelOutboundHandlerAdapter {
    private final int maxBytes;

    RejectLargeWrite(int maxBytes) {
        this.maxBytes = maxBytes;
    }

    @Override
    public void write(ChannelHandlerContext ctx, Object msg,
                      ChannelPromise promise) {
        if (!(msg instanceof ByteBuf)) {
            ReferenceCountUtil.release(msg);
            promise.tryFailure(new IllegalArgumentException(
                "Expected ByteBuf"));
            return;
        }

        ByteBuf buf = (ByteBuf) msg;
        int actualBytes = buf.readableBytes();
        if (actualBytes > maxBytes) {
            ReferenceCountUtil.release(buf);
            promise.tryFailure(new IllegalArgumentException(
                "Too many bytes: " + actualBytes));
            return;
        }
        ctx.write(msg, promise);
    }
}
~~~

**Note on ownership:** In the rejection branch, the handler does not forward the message; instead it releases the reference it owns and completes the promise with failure. In the valid branch, ownership is transferred along with the promise; the handler does not release it anymore. This is a per-**write-call** limit, not yet a limit on an application frame that may be split across multiple ByteBufs.

### 10.2. JUnit 5 Unit Test

**ChannelFutureSemanticsTest.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

class ChannelFutureSemanticsTest {
    @Test
    void successfulWriteCompletesFutureAndTransfersOwnership() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new RejectLargeWrite(16));
        ByteBuf input = Unpooled.copiedBuffer(
            "PING", StandardCharsets.UTF_8);
        ByteBuf output = null;
        AtomicInteger notified = new AtomicInteger();

        try {
            ChannelFuture future = channel.writeAndFlush(input);
            future.addListener(done -> notified.incrementAndGet());
            channel.runPendingTasks();

            assertTrue(future.isDone());
            assertTrue(future.isSuccess());
            assertNull(future.cause());
            assertEquals(1, notified.get());

            output = channel.readOutbound();
            assertNotNull(output);
            assertEquals("PING",
                output.toString(StandardCharsets.UTF_8));
        } finally {
            if (output != null) {
                output.release(); // Test owns the buffer read from outbound.
            }
            channel.finishAndReleaseAll();
        }
        assertEquals(0, input.refCnt());
    }

    @Test
    void rejectedWriteFailsFutureAndReleasesByteBuf() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new RejectLargeWrite(3));
        ByteBuf input = Unpooled.copiedBuffer(
            "PING", StandardCharsets.UTF_8);
        try {
            ChannelFuture future = channel.writeAndFlush(input);
            channel.runPendingTasks();

            assertTrue(future.isDone());
            assertFalse(future.isSuccess());
            assertTrue(future.cause() instanceof IllegalArgumentException);
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
        assertEquals(0, input.refCnt());
    }
}
~~~

The first test proves **Future success** and that the test took ownership of the outbound buffer; the second test proves **Future failure** when the handler itself rejects the message. They **do not confirm the peer actually received PING**, nor do they measure TLS handshakes or transport throughput.

Another test to understand the pending state can use **channel.newPromise()**:

~~~java
// In a test context with EmbeddedChannel channel:
io.netty.channel.ChannelPromise promise = channel.newPromise();
assertFalse(promise.isDone());
assertFalse(promise.isSuccess());

assertTrue(promise.trySuccess());
assertTrue(promise.isDone());
assertTrue(promise.isSuccess());
assertFalse(promise.tryFailure(
    new IllegalStateException("already completed")));
~~~

The snippet above **explicitly completes a test promise** and is not verifying real I/O; do not use that approach to force a false success on the promise of a write already handed over to the transport.

## 11. Timeout, Cancel, and Retry Are Not a Single Outcome

There are several different deadline scopes:

| Deadline | Which Operation Does It Bound? | Typical Implementation |
| --- | --- | --- |
| **Connect timeout** | TCP connection not yet completed | **ChannelOption.CONNECT_TIMEOUT_MILLIS** |
| **Write timeout** | A write operation not yet completed | **WriteTimeoutHandler** in pipeline |
| **Read/idle timeout** | Connection has no read/write activity for a period | **ReadTimeoutHandler/IdleStateHandler** |
| **Application response timeout** | No response matching the request ID | EventLoop timer + pending request map |
| **TLS handshake timeout** | TLS handshake timed out | Configure/observe **SslHandler** separately |

An expired **Future.await(timeout)** only says the caller waited past the timeout; the operation may still be pending and complete afterward.

**future.cancel(...)** is a cancellation request; not every ChannelFuture/operation permits cancellation. Even when an operation is cancelled locally, there is no guarantee the peer has not received part or all of the data. If retrying, business protection policies are required.

### Lost Response Scenario

A client sends a request with ID 42. WriteFuture succeeds, but no response arrives before the deadline. There are at least four possibilities:

1. The request reached the server, the server processed it successfully, but the response was lost.
2. The request reached the server, but business logic rejected it.
3. The server is still processing it and has not responded yet.
4. The connection failed after some data had already crossed the transport.

WriteFuture **does not contain enough information** to distinguish these cases. The protocol needs **request IDs, timeouts, backoff, retry limits, and idempotency** when operations have side effects. Do not automatically re-execute a money transfer simply because the Future of a later step was not confirmed.

## 12. ByteBuf Ownership and Backpressure in an Asynchronous Operation

### 12.1. A Future Does Not Bound the Send Queue

If a producer creates 100,000 responses/s while a client consumes only 1,000 responses/s, pending writes, ByteBufs, promises, listeners, and the outbound queue can grow very rapidly. **Non-blocking** does not mean **zero memory cost**.

Principles:

- Monitor **Channel.isWritable()**, **WriteBufferWaterMark**, and **channelWritabilityChanged(...)**.
- Limit the **number of pending messages and bytes** per Channel/user.
- Throttle the producer, reject, or close the connection under overload according to policy.
- Do not busy-wait or call **sync/await** on the EventLoop to wait for writability.
- Monitor write errors, pending byte count, outstanding listener count, and p95/p99 latency.

**isWritable() is not a peer ACK** and does not guarantee the next write will succeed; it is a signal for the application to throttle its producer.

### 12.2. Reference Counting Must Still Be Correct Even with Futures

| Situation | Ownership Rule |
| --- | --- |
| Passing a ByteBuf to **channel.writeAndFlush(buf)** | Transfers ownership to the outbound pipeline; do not release right after the call |
| **SimpleChannelInboundHandler<ByteBuf>** wants to echo | Needs **retain()** if the inbound handler will auto-release data after the callback |
| Outbound handler **forwards** msg/promise | Do not release msg or call setSuccess early |
| Outbound handler **drops/rejects** ByteBuf | Release ownership and complete the promise with failure |
| **EmbeddedChannel.readOutbound()** returns a ByteBuf | The test becomes the owner and must release it |
| Offloading a ByteBuf to an executor after an inbound callback | Properly retain/copy, release when done, and control ordering |

A ChannelFuture does not automatically increment the reference count for an extra ByteBuf reference retained by the application. Always determine **who owns the buffer before and after each call**.

### 12.3. Listeners Must Not Block the EventLoop Either

A slow listener can increase latency for other Channels sharing the same EventLoop. Do not use a Future callback to perform synchronous database calls, read large files, or sleep. If offloading business logic to an executor, bound its queue and define how to handle rejected tasks or an already closed Channel.

## 13. Common Errors and How to Diagnose Them

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| **isSuccess=false, cause=null** | Future is still pending | Check isDone, use a listener |
| **BlockingOperationException** occurs | Calling sync/await on the EventLoop | Switch to a listener, offload blocking work |
| Write succeeds but no response arrives | Confusing local write with application ACK | Use request IDs and response timeouts |
| Connect succeeds but TLS fails | TLS handshake is separate from TCP connect | Track handshakeFuture |
| WriteFuture stays pending too long | Missing flush, handler swallowed promise, queue/transport stalled | Inspect the outbound path and queues |
| False Future success | Handler called setSuccess after forwarding | Only one owner completes at the right time |
| Direct memory leak | Handler swallowed ByteBuf without releasing | Check ownership and refCnt |
| Double release | Forwarded and also released again | Only release when you truly still hold ownership |
| Slow client causes memory growth | Unbounded outstanding writes | Backpressure and byte/queue limits |
| Cancelled yet server still processed request | Local cancellation does not retract data already sent to peer | Design cancel/ACK at the application layer |
| EmbeddedChannel PASSES but production times out | Test does not run a real kernel socket | Add integration/load tests |

Logging checklist: **Channel ID**, operation type (**bind/connect/write/close**), start/end timestamps, Future status, cause, byte/message count, timeout policy, and **request ID** if there is a business response. Avoid logging sensitive payloads or excessive synchronous logging on the EventLoop.

## 14. Practice Exercises

### Exercise A — Identifying Pending/Success/Failure

A newly created Future has **isDone=false**. Explain the value of **isSuccess**, why failure cannot be concluded, and write a listener distinguishing success/cancel/failure. If a listener is added after the Future is already done, what happens?

### Exercise B — Three Stages of a TLS Connection

Draw a diagram of **TCP connectFuture → TLS handshakeFuture → writeFuture → responseFuture**. Explain the scenario where TCP connect succeeds but TLS handshake fails, and the scenario where write succeeds but the response times out.

### Exercise C — Fixing a Handler That Blocks the EventLoop

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String request)
        throws Exception {
    ctx.writeAndFlush("OK\n").sync();
    callBlockingDatabase();
}
~~~

Fix this using listeners and a bounded business executor, and explain how to limit task count, preserve response ordering when required, and handle an already closed Channel.

### Exercise D — Promise and Ownership

Write an outbound handler that rejects ByteBufs larger than **64 KiB**. The valid branch must forward **ctx.write(msg, promise)**; the error branch releases the ByteBuf and calls **promise.tryFailure(...)**. Use EmbeddedChannel to verify both the Future and refCnt.

### Exercise E — Waiting for Business ACK

Design a **requestId + command** protocol. After writeFuture succeeds, the client waits on a separate **responseFuture**; attach a timer via the EventLoop and complete responseFuture when a response with a matching ID arrives. Explain why timeout and response arriving close together must not complete twice, and why retries need idempotency.

### Exercise F — Slow-Reading Client

A server produces 50,000 responses per second, while one client reads only a few hundred. Design a pending byte limit using **WriteBufferWaterMark**, **isWritable()**, **channelWritabilityChanged(...)**, a bounded queue, and a rejection policy. Explain why adding more EventLoops or attaching more listeners does not by itself solve buffer accumulation.

### Self-Assessment Questions

1. What kind of operation's outcome does ChannelFuture represent?
2. Why can't **isSuccess=false** be taken as proof that the operation failed?
3. In which states can **isDone** be true?
4. How does **addListener** differ from **await/sync** regarding thread blocking?
5. How does **sync** on the main thread differ from dangerous **sync** on the EventLoop?
6. Why does **flush()** not represent a single Future for the entire batch?
7. How does **closeFuture()** differ from **close()** in responsibility?
8. Is TCP writeFuture success an application ACK from the peer?
9. Does TCP connectFuture success mean the TLS handshake has succeeded?
10. Why shouldn't a handler call **trySuccess** after **ctx.write(msg,promise)**?
11. How must an outbound handler that drops a ByteBuf due to an error handle msg and promise?
12. Which Future success/failure cases can EmbeddedChannel test, and what still requires real sockets?
13. Why does cancelling a Future not guarantee the server has not processed a request?
14. How do Futures and backpressure relate when a client reads slowly?

**Completion criteria:** Learners know how to distinguish Futures for **bind/connect/write/close**, understand the scope of local completion and its limits, handle outcomes via listeners without blocking the EventLoop, transfer **ChannelPromise/ByteBuf** with proper ownership, and independently test both write outcomes using EmbeddedChannel.

## 15. Reference Documentation

- **Netty 4.1 — ChannelFuture:** https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html — status and completion of Channel operations.
- **Netty 4.1 — ChannelPromise:** https://netty.io/4.1/api/io/netty/channel/ChannelPromise.html — completion authority in the outbound pipeline.
- **Netty 4.1 — ChannelFutureListener:** https://netty.io/4.1/api/io/netty/channel/ChannelFutureListener.html — callbacks and built-in listeners.
- **Netty 4.1 — Channel:** https://netty.io/4.1/api/io/netty/channel/Channel.html — write, flush, close, and closeFuture.
- **Netty 4.1 — ChannelOutboundHandler:** https://netty.io/4.1/api/io/netty/channel/ChannelOutboundHandler.html — forwarding writes with promises.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — testing handlers in memory.
- **Netty 4.1 — SslHandler:** https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html — handshakeFuture.
- **Netty 4.1 — WriteBufferWaterMark:** https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html — write throttling signals.

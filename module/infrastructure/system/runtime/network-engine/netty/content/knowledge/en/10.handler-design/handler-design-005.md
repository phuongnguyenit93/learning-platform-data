# handlerAdded, handlerRemoved, and Resource Lifecycle

> **Chapter:** Handler Design  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Focus:** Acquiring, transferring, and releasing ChannelHandler resources in Netty when adding/removing handlers, closing connections, or modifying pipelines.

A Netty handler does not just receive **channelRead** or call **writeAndFlush**. It is also **attached to a position in a ChannelPipeline**, may own memory, timers, session state, or subscriptions to external components, and may later be **removed from the pipeline** even while the Channel remains active. The two callbacks **handlerAdded(...)** and **handlerRemoved(...)** are the lifecycle hooks for this.

A common mistake is cleaning up resources only in **channelInactive(...)**, or only in **handlerRemoved(...)**, assuming they always occur together. In reality, a handler can be replaced while the connection stays active; a connection can become inactive before pipeline teardown finishes; initialization can fail partway through **handlerAdded**. Without clear resource ownership rules, timers may fire after handler removal, ByteBufs may be used after release, memory may leak, or callbacks may touch closed sessions.

This lesson belongs to **RUNTIME_NETWORK_ENGINE_NETTY**, supporting asynchronous network client/server development with EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP. Its principles apply directly to **ByteBuf and reference counting**, **backpressure**, **TLS**, **EmbeddedChannel** testing, and the rule against **blocking the EventLoop**.

**Learning objectives:**

1. Distinguish the **context/handler** lifecycle from the **Channel and TCP/UDP session** lifecycle.
2. Understand the timing and purpose of **handlerAdded**, **handlerRemoved**, **channelActive**, and **channelInactive**.
3. Bind each resource to the right owner and write **idempotent cleanup**.
4. Handle dynamic handler additions, handler removal before Channel close, and partial initialization failures.
5. Implement a Java Netty example whose buffers/timers are properly cleaned up, and test it with **EmbeddedChannel**.

## 1. Four Similar-Sounding Callbacks with Distinct Meanings

| Callback | Bound to what? | When is it typically called? | Appropriate work |
| --- | --- | --- | --- |
| **handlerAdded(ctx)** | Handler/context | Handler is added to the pipeline and ready to process events per Netty rules | Create per-context state, register handler-owned resources, set up bookkeeping |
| **handlerRemoved(ctx)** | Handler/context | Handler is removed from the pipeline, including via replacement or teardown | Cancel timers, remove listeners, release remaining handler-owned resources |
| **channelActive(ctx)** | Channel state | Channel transitions to active and the event propagates to inbound handlers | Start session logic, heartbeats/deadlines, application handshakes |
| **channelInactive(ctx)** | Channel state | Channel transitions to inactive and the event propagates to inbound handlers | Cancel pending requests, close session, stop connection-dependent work |

**Key takeaway:** **handlerAdded does not mean the TCP connection is established**, and **handlerRemoved does not mean the connection has closed**.

Consider a server pipeline:

~~~text
HEAD -> SslHandler -> FrameDecoder -> AuthHandler -> BusinessHandler -> TAIL
~~~

After authentication, the application may run:

~~~java
// Illustrating pipeline modification after the login phase:
ctx.pipeline().remove("auth");
~~~

If AuthHandler is removed while the Channel remains active, **AuthHandler.handlerRemoved(...)** is the proper place to reclaim auth-phase state and timers. Do not wait for **AuthHandler.channelInactive(...)**: once removed from the pipeline, the handler may no longer receive future inactive events.

Conversely, when a Channel disconnects, **channelInactive** enables immediate cancellation of session work. Removing remaining handlers from the pipeline may happen later during Channel teardown. Cleanup logic must not rely on these two callbacks firing simultaneously or in one fixed absolute order across all scenarios.

## 2. Event Ordering in a Pipeline

### 2.1. Typical TCP Server Initialization

A server normally installs handlers inside **ChannelInitializer.initChannel(...)** when a new Channel arrives:

~~~mermaid
flowchart TD
    A["Create child Channel"] --> B["ChannelInitializer assembles pipeline"]
    B --> C["handlerAdded for each handler"]
    C --> D["Channel registers / becomes active"]
    D --> E["channelActive flows through pipeline"]
    E --> F["channelRead, write, user events ..."]
    F --> G["Connection becomes inactive"]
    G --> H["channelInactive and per-session cleanup"]
    H --> I["Teardown / remove remaining handlers"]
    I --> J["handlerRemoved when removed"]
~~~

This is a **conceptual diagram**, not a guarantee that every handlerAdded fires before every registration callback on all Channel creation paths. Netty can **defer handlerAdded until the Channel is registered** if a handler is added before the pipeline reaches registered state. Rely on event semantics rather than a single rigid ordering across all transports and bootstrap paths.

**Channel status differs from handler status**: a handler can be added before registration, while already active, or replaced mid-session. Lifecycle callbacks are dispatched by Netty on the associated executor; when adding or removing from an external thread, never assume state-handling callbacks have already finished on the caller thread.

### 2.2. Adding a Handler to an Already-Active Channel

~~~text
Already-active Channel
    |
pipeline.addLast("metrics", new MetricsHandler())
    |
handlerAdded(metrics)
    |
Subsequent events flow through metrics
    |
pipeline.remove("metrics")
    |
handlerRemoved(metrics), Channel stays active
~~~

**Netty does not automatically replay channelActive to a handler newly added to an active Channel** just because the handler was just installed. If a handler must start a timer immediately upon installation on an active connection, it can check **ctx.channel().isActive() inside handlerAdded** and invoke a shared **startIfNeeded(...)** method also called from channelActive. That method must guard against running twice.

### 2.3. Removing or Replacing a Handler

Common APIs:

~~~java
ChannelPipeline pipeline = ctx.pipeline();

// Add a handler after a named handler.
pipeline.addAfter("frame", "trace", new TraceHandler());

// Replace with a new instance.
pipeline.replace("trace", "traceV2", new TraceHandler());

// Remove a specific handler.
pipeline.remove("traceV2");
~~~

**TraceHandler** is an illustrative application-defined class. Replacement typically delivers **handlerRemoved** to the old handler and **handlerAdded** to the new handler under pipeline coordination. Resources held by the old handler **do not automatically transfer to the new handler**. To reuse state, implement a controlled handoff so the old handler never releases a resource before the new owner acquires ownership.

## 3. Resource Ownership Matters More Than Callback Names

Before writing a single cleanup line, classify resources by **scope and owner**:

| Resource | Typical owner | When acquired? | When released? |
| --- | --- | --- | --- |
| ByteBuf used solely by one handler | Handler instance/context | handlerAdded or when message is produced | handlerRemoved, connection loss, or immediately after processing, depending on lifetime |
| Timer registered for a handler | Handler/context | handlerAdded or channelActive | handlerRemoved **and/or** channelInactive; idempotent cancel |
| Pending request map for a connection | Session/Channel | On session start or request arrival | channelInactive, timeout, close, or lifecycle manager |
| Authentication state inside handler | Login-phase handler | handlerAdded/auth begin | handlerRemoved, auth success/failure, or session end |
| TCP/UDP socket / Channel | Bootstrap/session manager | bind/connect/accept | close() by the component owning the Channel |
| Shared EventLoopGroup and executors | Server/application lifecycle | At server startup | Shutdown by lifecycle owner, **never** arbitrarily in handlerRemoved |
| Shared SslContext | TLS manager | Server startup | After dependent sessions stop, per provider contract |
| Per-Channel SslHandler | Pipeline/session | Installed in pipeline | Handler/Channel teardown per Netty and provider |
| External service listener | Handler or lifecycle manager | When subscribing | Unsubscribe in matching lifecycle, avoiding callbacks to stale state |
| ByteBuf handed off outbound | Outbound write path after handoff | On write | Per outbound contract; never released again by sender handler |

**Owned / borrowed / shared** are three concepts that must remain separate. A handler may release only resources it **owns**. With a server-wide shared executor, a removed handler must never **shutdown()** that executor. When receiving a `ByteBuf` from upstream and forwarding it via **ctx.fireChannelRead(msg)**, the handler must not release the exact reference it just handed off.

### Callback Matrix

| Action | handlerAdded | channelActive | channelInactive | handlerRemoved |
| --- | --- | --- | --- | --- |
| Create per-context state needed as soon as handler is installed | Usually appropriate | May be too late | No | No |
| Send greeting once socket is ready | Not by default | Usually appropriate | No | No |
| Start timeout counted from session activation | Not by default | Usually appropriate | No | No |
| Cancel session timeout when connection closes | No | No | Yes | Fallback if handler is removed earlier |
| Release cached ByteBuf held by handler | No | No | Possible if session no longer needs it | Mandatory when handler leaves pipeline while still holding it |
| Shutdown shared EventLoopGroup | No | No | No | No |

**There is no single "close everything" callback that fits every resource.** The right rule is identifying the event that ends **that specific resource's** lifetime, then ensuring all termination paths can invoke the same safe cleanup routine.

## 4. Idempotent Cleanup and Partial Initialization Failures

**Idempotent cleanup** means calling cleanup a second time does not double-release an already-released buffer, cancel a nonexistent timer harmfully, or fail because state was already cleared. Example:

~~~java
private ByteBuf ownedBuffer;
private ScheduledFuture<?> timeoutTask;

private void cleanup() {
    if (timeoutTask != null) {
        timeoutTask.cancel(false);
        timeoutTask = null;
    }
    if (ownedBuffer != null) {
        ByteBuf toRelease = ownedBuffer;
        ownedBuffer = null;
        toRelease.release(); // Only releases the reference the handler still owns.
    }
}

@Override
public void channelInactive(ChannelHandlerContext ctx) {
    cleanup();
    ctx.fireChannelInactive();
}

@Override
public void handlerRemoved(ChannelHandlerContext ctx) {
    cleanup(); // If already called from channelInactive, does not release twice.
}
~~~

This snippet is **part of an illustrative handler class**, requiring the corresponding Netty types and **java.util.concurrent.ScheduledFuture** imports. It assumes all accesses to these fields are **serialized on the handler's owning executor**. If other threads access these fields, merely nulling them does not prevent races; dispatch to **ctx.executor()** or synchronize explicitly.

### Failures Inside handlerAdded

**handlerAdded** can also fail while allocating buffers, registering listeners, or reading metadata. Do not assume **handlerRemoved will always run in time to clean up everything** if an operation acquires a resource and then throws midway.

Safe acquisition pattern:

~~~java
@Override
public void handlerAdded(ChannelHandlerContext ctx) {
    ByteBuf candidate = ctx.alloc().buffer(32);
    try {
        candidate.writeBytes("WELCOME\n".getBytes(StandardCharsets.UTF_8));
        ownedBuffer = candidate; // Transfer ownership only after successful setup.
    } catch (RuntimeException | Error failure) {
        candidate.release(); // Clean up the resource acquired before failing.
        throw failure;
    }
}
~~~

If a handler owns **multiple resources**, it must also clean up any resources already acquired before a later step failed. Use try/finally, state-driven cleanup, or a list of cleanup actions run in reverse acquisition order. Never leave a "half-initialized" state continuing to serve requests.

### Avoiding Double Release When Both Callbacks Run Cleanup

~~~text
channelInactive --> cleanup() --> release ownedBuffer; ownedBuffer = null
         |
         v
handlerRemoved --> cleanup() --> ownedBuffer == null --> no second release
~~~

Conversely, if a handler is removed **before the Channel goes inactive**, **handlerRemoved** runs cleanup immediately without waiting for connection close.

**Constraints on callback cleanup:** Avoid long blocking operations such as **future.sync()**, **Thread.sleep()**, synchronous DB calls, or waiting for executor shutdown inside handlerRemoved/channelInactive. These callbacks often run on the Channel's EventLoop. If shutting down an external non-Netty service takes time, delegate to a separate lifecycle manager/executor while releasing owned memory promptly and cleanly.

## 5. Java Netty Example: A Handler Owning a ByteBuf and Session Deadline

The example below uses **Netty 4.1.x** and TCP with a UTF-8 line protocol. When a connection becomes active, **SessionLifecycleHandler** sends a **WELCOME** greeting and sets a 60-second session lifetime deadline timer. **EchoHandler** echoes lines sent by the client.

Key characteristics: **SessionLifecycleHandler is instantiated per Channel**, owning one **template ByteBuf** and one **ScheduledFuture**. Cleanup is called from **both channelInactive and handlerRemoved**, safely repeatable without double-releasing the buffer. To support dynamic addition onto an already-active Channel, **startIfNeeded** is called from both handlerAdded and channelActive.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class HandlerLifecycleServer {
    static final class SessionLifecycleHandler
            extends ChannelInboundHandlerAdapter {

        private ByteBuf welcomeTemplate;
        private ScheduledFuture<?> lifetimeTimer;
        private boolean started;

        @Override
        public void handlerAdded(ChannelHandlerContext ctx) {
            // Each handler instance owns its own ByteBuf.
            // If building data or starting session fails,
            // clean up every acquired resource immediately.
            ByteBuf candidate = ctx.alloc().buffer(32);
            boolean adopted = false;
            try {
                candidate.writeBytes(
                    "WELCOME\n".getBytes(StandardCharsets.UTF_8));
                welcomeTemplate = candidate;
                adopted = true;

                // Handles adding this handler to an already-active Channel.
                if (ctx.channel().isActive()) {
                    startIfNeeded(ctx);
                }
            } catch (RuntimeException | Error failure) {
                // Do not rely on handlerRemoved running when
                // handlerAdded itself throws an exception.
                if (adopted) {
                    cleanup();
                } else {
                    candidate.release();
                }
                throw failure;
            }
        }

        private void startIfNeeded(ChannelHandlerContext ctx) {
            if (started) return;

            // This is a lifetime deadline, NOT an idle timeout.
            lifetimeTimer = ctx.executor().schedule(
                () -> {
                    if (ctx.channel().isActive()) {
                        ctx.close();
                    }
                },
                60, TimeUnit.SECONDS);
            started = true;

            // retainedDuplicate() retains a reference for outbound;
            // the template remains owned by the handler.
            ctx.writeAndFlush(welcomeTemplate.retainedDuplicate())
               .addListener((ChannelFutureListener) future -> {
                   if (!future.isSuccess()) {
                       System.err.println(
                           "Failed to send greeting: " + future.cause());
                       future.channel().close();
                   }
               });
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            startIfNeeded(ctx);
            ctx.fireChannelActive(); // For downstream inbound handlers.
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            cleanup();
            ctx.fireChannelInactive();
        }

        @Override
        public void handlerRemoved(ChannelHandlerContext ctx) {
            cleanup(); // Also handles removal on an active Channel.
        }

        private void cleanup() {
            if (lifetimeTimer != null) {
                lifetimeTimer.cancel(false);
                lifetimeTimer = null;
            }

            if (welcomeTemplate != null) {
                ByteBuf owned = welcomeTemplate;
                welcomeTemplate = null;
                owned.release();
            }
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Session error: " + cause);
            ctx.close(); // Triggers cleanup on the connection close path.
        }

        // Package-private accessors only to illustrate lifecycle testing:
        ByteBuf ownedTemplateForTest() {
            return welcomeTemplate;
        }

        ScheduledFuture<?> deadlineForTest() {
            return lifetimeTimer;
        }
    }

    static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String line) {
            ctx.writeAndFlush("echo: " + line + "\n")
               .addListener((ChannelFutureListener) future -> {
                   if (!future.isSuccess()) {
                       System.err.println(
                           "Failed to write reply: " + future.cause());
                       future.channel().close();
                   }
               });
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Echo error: " + cause);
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
                            .addLast("session",
                                new SessionLifecycleHandler())
                            .addLast("frame",
                                new LineBasedFrameDecoder(4096))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("echo", new EchoHandler());
                    }
                });

            // Only main waits on bind/close; EventLoop is never blocked by sync().
            Channel listening = bootstrap.bind("127.0.0.1", 8080)
                                         .sync().channel();
            System.out.println("Listening on 127.0.0.1:8080");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

This sample program can use the corresponding Netty modules or the **io.netty:netty-all** dependency from a maintained 4.1.x release. If **netcat** is available, after starting the server, open another terminal and run **nc 127.0.0.1 8080**. The client receives a **WELCOME** line, then sends **xin chao** and receives **echo: xin chao**.

### Why Does This Code Avoid Double Release?

**welcomeTemplate** is the original ByteBuf owned by the handler. When sending the greeting, the code creates a **retainedDuplicate()**. At duplicate creation time, the shared buffer's reference count increments. The outbound reference is owned by the write path; the original template stays owned by the handler.

~~~text
handlerAdded:
  welcomeTemplate                refCnt = 1  (owned by handler)

startIfNeeded:
  outbound = retainedDuplicate() refCnt = 2  (same backing memory)

write completes:
  outbound is managed / released by transport per contract
                                 refCnt typically returns to 1

channelInactive or handlerRemoved:
  release welcomeTemplate        refCnt drops to 0 if no other owners remain

second cleanup call:
  welcomeTemplate == null        no further release
~~~

These numbers illustrate a single send with no external owners; **actual outbound release timing depends on the transport and execution path**. Never write code assuming a successful write Future means the peer received the data. If the handler is removed while outbound still holds the duplicate, releasing the handler's reference remains safe because outbound holds an independent reference.

**Why isn't StringEncoder used for the greeting?** The greeting write originates from **SessionLifecycleHandler**'s context, which sits **before StringEncoder** in the pipeline. Outbound from `ctx` travels toward Head and skips encoders placed downstream. This is **intentional** because the greeting is already encoded as a **UTF-8 ByteBuf**. Meanwhile, writes from **EchoHandler** travel backward toward Head **through StringEncoder**, allowing EchoHandler to write a `String`.

**Deadline clock:** The timer here is a **60-second limit from session start**. It does not reset on incoming data; do not confuse it with an idle timeout. To close when a Channel has no read/write activity over an interval, consider **IdleStateHandler** or a controlled resetting timer.

### Cleanup Responsibility Still Applies Without channelInactive

If another component calls:

~~~java
channel.pipeline().remove("session");
~~~

while the TCP Channel stays active, **handlerRemoved** executes, cancels the timer, and releases the template. The remaining EchoHandler continues processing messages because the Channel is still open. If the Channel later goes inactive, the already-removed session handler will no longer receive the callback; cleanup was not missed because it already ran in handlerRemoved.

Conversely, when a connection closes, **channelInactive** performs cleanup early. When the pipeline tears down handlers afterward, **handlerRemoved** calls cleanup again without double-releasing.

**Example limitations:** Template memory is tiny with no recovery state, the timer is a hard deadline, and the server does not drain active sessions on shutdown. Under high connection counts, bound total connections, buffer memory, and pending tasks. This pattern does not cover all JNI/TLS failures or hard process kills (when a process crashes abruptly, no Java cleanup callback executes).

## 6. Cleanup Rules for Buffers Being Forwarded or Consumed

In Netty, objects like **ByteBuf** and certain wrappers (e.g., **DatagramPacket**) are reference-counted. Handler lifetime and message lifetime are **two distinct scopes**:

- Buffer stored in a handler field and held until removal → clean up with the handler.
- Buffer received in **channelRead(...)** and forwarded downstream → downstream takes ownership per contract; handler does not release again.
- Buffer received and consumed within one callback → release immediately after processing, without waiting for handlerRemoved.
- Buffer retained for async processing → the async branch must release on completion, cancellation, or error; handlerRemoved must coordinate canceling work still holding buffers.
- Buffer handed off to an outbound write → never release again from the sending handler unless an API explicitly states the caller keeps ownership.

### Inbound ByteBuf Handling Patterns

~~~java
// Case 1: observe only and forward to downstream handler.
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Record lightweight metric, do not keep msg past callback.
    ctx.fireChannelRead(msg);
}
~~~

~~~java
// Case 2: adapter consumes a ByteBuf itself.
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        ByteBuf bytes = (ByteBuf) msg;
        consumeSynchronously(bytes);
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
~~~

~~~java
// Case 3: SimpleChannelInboundHandler<ByteBuf> auto-release.
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    byte[] copy = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), copy);
    // Worker receives an independent copy, does not hold auto-released msg.
    submitBoundedWork(copy);
}
~~~

The names **consumeSynchronously** and **submitBoundedWork** in these short snippets represent illustrative business functions; real systems must implement overload rejection and error policies. Never execute **both forwarding and releasing on the same reference**.

### Retaining for Asynchronous Work

If you must pass the underlying ByteBuf to another executor:

~~~java
// Assumes autoRelease is enabled and workerExecutor is bounded.
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf retained = msg.retainedDuplicate();
    try {
        workerExecutor.execute(() -> {
            try {
                processReadOnly(retained);
            } finally {
                retained.release();
            }
        });
    } catch (RejectedExecutionException full) {
        retained.release(); // Task never took ownership.
        // Return error or close session per backpressure policy.
    }
}
~~~

This pattern is safe only when **processReadOnly never touches memory concurrently modified by another thread**, and the worker releases exactly once. **retainedDuplicate does not create independent backing memory**; if independent memory is needed, use **copy()** (and release the copy under its own ownership). Inside handlerRemoved, do not blindly release buffers already handed to workers unless your cancellation design explicitly arbitrates ownership to prevent the worker from releasing a second time.

## 7. Testing Lifecycle with EmbeddedChannel and JUnit 5

**EmbeddedChannel** lets you assemble a pipeline, read outbound output, trigger closes or handler removals, and inspect reference counts without opening real sockets. This is especially valuable because **handlerRemoved** bugs often surface only during mid-session pipeline changes, whereas basic echo tests may never exercise that cleanup path.

The test below uses **SessionLifecycleHandler** and **EchoHandler** directly from the section 5 server example; place the test in the same package as **HandlerLifecycleServer** to access the nested classes and test accessors.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ScheduledFuture;

import static org.junit.jupiter.api.Assertions.*;

class HandlerLifecycleTest {

    @Test
    void removingHandlerReleasesResourcesWithoutClosingChannel() {
        HandlerLifecycleServer.SessionLifecycleHandler session =
            new HandlerLifecycleServer.SessionLifecycleHandler();

        EmbeddedChannel channel = new EmbeddedChannel(
            session,
            new LineBasedFrameDecoder(128),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new HandlerLifecycleServer.EchoHandler()
        );

        try {
            // Once EmbeddedChannel is active, handler sends WELCOME once.
            ByteBuf template = session.ownedTemplateForTest();
            ScheduledFuture<?> timer = session.deadlineForTest();
            assertNotNull(template);
            assertNotNull(timer);

            ByteBuf greeting = channel.readOutbound();
            assertNotNull(greeting);
            try {
                assertEquals("WELCOME\n",
                    greeting.toString(StandardCharsets.UTF_8));
            } finally {
                greeting.release();
            }

            // Without the outbound duplicate, the handler holds 1 reference.
            assertEquals(1, template.refCnt());

            // Remove while Channel stays active: handlerRemoved must clean up.
            channel.pipeline().remove(session);
            channel.runPendingTasks();

            assertTrue(timer.isCancelled());
            assertEquals(0, template.refCnt());
            assertTrue(channel.isActive());

            // Remaining handlers continue processing requests normally.
            assertFalse(channel.writeInbound(
                Unpooled.copiedBuffer("xin chao\n",
                    StandardCharsets.UTF_8)));

            ByteBuf response = channel.readOutbound();
            assertNotNull(response);
            try {
                assertEquals("echo: xin chao\n",
                    response.toString(StandardCharsets.UTF_8));
            } finally {
                response.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void channelCloseCancelsTimerAndReleasesOwnedBuffer() {
        HandlerLifecycleServer.SessionLifecycleHandler session =
            new HandlerLifecycleServer.SessionLifecycleHandler();
        EmbeddedChannel channel = new EmbeddedChannel(session);

        try {
            ByteBuf template = session.ownedTemplateForTest();
            ScheduledFuture<?> timer = session.deadlineForTest();
            assertNotNull(template);
            assertNotNull(timer);

            // Clean up outbound message held by EmbeddedChannel.
            ByteBuf greeting = channel.readOutbound();
            assertNotNull(greeting);
            greeting.release();

            channel.close();
            channel.runPendingTasks();

            // Both channelInactive and teardown may run cleanup;
            // result is still released exactly once.
            assertTrue(timer.isCancelled());
            assertEquals(0, template.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

### What These Tests Prove

1. **handlerAdded** allocated the template before the handler used it.
2. **channelActive** scheduled the deadline and sent a **retainedDuplicate** outbound.
3. After the test released the outbound message, **the original template** still retained its own reference.
4. **pipeline.remove(session)** canceled the timer and released the template even though the Channel stayed active.
5. The remaining business handler continued functioning after the session handler was removed.
6. **channel.close()** also triggered cleanup without double-releasing.

**EmbeddedChannel does not simulate all EventLoop characteristics, native transports, or real-socket race conditions.** It verifies lifecycle logic and ownership; add real TCP/UDP integration tests for abrupt disconnects, TLS handshake failures, multi-threading, and mid-I/O shutdowns.

### Testing Dynamic Handler Addition

Another worthwhile test:

~~~java
// Illustrative snippet: Channel is already active before adding the handler.
EmbeddedChannel channel = new EmbeddedChannel();
try {
    HandlerLifecycleServer.SessionLifecycleHandler session =
        new HandlerLifecycleServer.SessionLifecycleHandler();

    channel.pipeline().addLast("lateSession", session);
    channel.runPendingTasks();

    // Because handlerAdded sees Channel is active, startIfNeeded runs here.
    assertNotNull(session.deadlineForTest());

    ByteBuf greeting = channel.readOutbound();
    assertNotNull(greeting);
    greeting.release();
} finally {
    channel.finishAndReleaseAll();
}
~~~

If code only sets the timer in **channelActive** without checking **isActive()** inside **handlerAdded**, this dynamic addition case will never start a timer, because the Channel does not replay the active event to newly added handlers.

## 8. Handler Lifecycle and Mid-Stream Pipeline Changes

In real-world systems, a pipeline can change during protocol upgrades, authentication completion, or decoder swaps. Example:

~~~text
Initially:
  SslHandler -> FrameDecoder -> AuthHandler -> BusinessHandler

After authentication:
  SslHandler -> FrameDecoder -> BusinessHandler
~~~

AuthHandler is removed while the business session stays alive. Resources scoped strictly to authentication—login timeouts, challenge buffers, or login listeners—must terminate in **handlerRemoved**, without waiting for Channel close.

### Do Not Re-Emit Events from a Removed Context

A subtle bug arises when a handler stores a **ChannelHandlerContext** and registers a callback with an external system. Later the handler is removed, yet the late callback fires and tries to call:

~~~java
// Illustrating behavior to avoid once the handler has been removed.
ctx.writeAndFlush("response\n");
~~~

The old context is no longer a valid anchor that the application should rely on to route messages as before; writing through it may skip newly installed handlers or violate the business contract. Instead, in **handlerRemoved**, cancel subscriptions, mark the session closed, and reject/discard late results. If a result still needs to be sent over the Channel after a pipeline change, a **lifecycle manager** must pick a valid send point after verifying connection state and current protocol.

### Handing Off State During replace

If state must transfer from an old handler to a new handler:

1. Pause accepting additional work touching that state.
2. Determine which resources need **copying**, which can **transfer ownership**, and which belong in a shared manager.
3. Ensure the new handler successfully acquires state before the old handler releases it.
4. Update data-dispatch/pending-callback routing to the new handler.
5. Remove the old handler and clean up **only resources it still owns**.

Especially with ByteBuf, if both old and new handlers need the same backing memory across a handoff window, use **retain/release** matching the owner count; never copy a raw pointer into the new handler and let the old handler release it while the new handler reads freed memory.

## 9. Executors, Timers, and Blocking Operations in Lifecycle Callbacks

In a pipeline without custom executors, **handlerAdded**, **handlerRemoved**, and inbound handler callbacks are dispatched by Netty on the context's executor, usually the Channel EventLoop. One EventLoop can serve many Channels; stalling this thread waiting on database/HTTP calls or futures slows down other connections.

| Task to perform | Appropriate execution place |
| --- | --- |
| Allocate a small structure, initialize handler fields | handlerAdded / context executor |
| Schedule a lightweight timer on the context's executor | ctx.executor().schedule(...) |
| Cancel timers, release owned ByteBufs | cleanup in handlerRemoved/channelInactive |
| Blocking DB query to load session | Bounded worker executor; return result to the right executor |
| Wait on a Future during shutdown | Lifecycle coordinator or main, never inside an EventLoop callback |
| Shutdown shared EventLoopGroup and executors | Server/application lifecycle manager, not an individual handler |

### Use ctx.executor() or channel.eventLoop()?

**ctx.executor()** represents the executor of **the current context**. If a handler was added via **pipeline.addLast(DefaultEventExecutorGroup, name, handler)**, it may run on its dedicated executor rather than the Channel's I/O EventLoop. When resources are handler-owned private state, route all mutations and cleanup back to **that same handler executor**.

~~~java
// From a callback outside Netty requesting handler-private cleanup:
if (ctx.executor().inEventLoop()) {
    cleanup();
} else {
    ctx.executor().execute(this::cleanup);
}
~~~

This snippet sits inside a handler method that defines **cleanup()**. When the executor is shutting down, **execute** can throw **RejectedExecutionException**; design teardown so resources are not leaked if a cleanup task is rejected. Never use this snippet to let an external thread invoke cleanup directly without state synchronization.

### A Timer Is a Resource, Not Just a Callback

When using **schedule** or **scheduleAtFixedRate**, if you do not keep and cancel the ScheduledFuture, the task can:

- Continue running after the handler has been removed.
- Hold references to ctx, handler, request, or ByteBuf longer than expected.
- Send data into a closed Channel, generating continuous error logs.
- Increase the number of tasks in the executor, causing memory pressure and latency.

Therefore, store the timer reference in a field belonging to the owner, and cancel it on **both** the session-close path and the remove path. If you want an *idle timeout*, use **IdleStateHandler** or update the deadline when receiving data according to a specific contract, instead of calling **scheduleAtFixedRate** and forgetting to cancel it.

**Note on the clock:** A scheduled task is executed by the EventLoop when due and when its turn arrives; a blocked EventLoop can cause the timer to run late. Do not treat the fact that a timer has not run yet as proof that the session is still healthy.

## 10. Relationship with TLS, Backpressure, and Transports

### TLS: Separating Per-Session Resources and Shared Resources

With Netty using TLS:

~~~text
HEAD -> SslHandler -> FrameDecoder -> Decoder -> BusinessHandler -> TAIL
~~~

**SslHandler** typically has per-Channel handshake state; it should not be shared arbitrarily across connections. **SslContext** can be shared at the server level, depending on the provider and how it is built. If a session handler is removed or the handshake fails, you must clean up **that session's state**, without shutting down the EventLoopGroup or releasing an SslContext still used by other Channels.

Some SSL providers/native contexts have a reference-counted lifecycle; when you own that type of resource, you must release it via the provider's API in **the appropriate lifecycle manager**, after the sessions using it have stopped. Do not place a release call for a shared SslContext inside **every Channel's handlerRemoved**.

**channelActive does not prove the TLS handshake succeeded.** When a handshake is required before serving the application, observe **SslHandler.handshakeFuture()**, timeouts, and certificate errors. Timers/auth handlers of the handshake phase must be cleaned up on failure or when the handler is removed.

### Backpressure: Timers/Buffers Can Grow Unboundedly If Not Capped

A handler can have correct reference counting and still exhaust memory if each request is stored in a pending map or has its own timer without capping the number of in-flight requests. Monitor **Channel.isWritable()**, **channelWritabilityChanged**, and **WriteBufferWaterMark** to throttle outbound emission.

If you set **AUTO_READ=false**, you need a mechanism to re-enable it or call **read()** appropriately. If closing the Channel, cancel all pending timers and release any buffers still owned by the handler. **handlerRemoved** must also handle the case where the pipeline changes while a request has not yet finished.

### TCP, UDP, epoll/kqueue

With TCP, each connection is typically a separate Channel and a separate pipeline; handlerAdded/handlerRemoved therefore map easily to each session's lifecycle. With UDP, a single **DatagramChannel** can receive from many peers on the same Channel. A handler attached to a UDP Channel **does not mean a separate session per peer**: if per-peer state is needed, manage an additional map keyed by address/ID along with per-peer timeout/cleanup rules.

Whether the Channel runs on NIO, epoll, or kqueue, the semantics of **handlerAdded/handlerRemoved** and application resource ownership remain the same. Native transports do not solve double release bugs or handler blocking.

## 11. Testing Matrix and Failure Symptoms

| Scenario | What to Verify |
| --- | --- |
| Handler is added before Channel is active | handlerAdded creates state; channelActive starts session logic once |
| Handler is added after Channel is active | handlerAdded detects active and calls startIfNeeded, without waiting for the active event to fire again |
| Handler removed while Channel is still active | handlerRemoved cleans up timers/ByteBuf; Channel can still process other handlers |
| Channel closes normally | channelInactive cleans up state; subsequent handlerRemoved does not double release |
| Error in handlerAdded after allocation | Candidate resources are released immediately on the exception path |
| Session canceled while tasks are pending | Timer is canceled; workers still holding data must release according to the proper owner |
| Greeting write still pending when handler is removed | Original template is released; outbound retained duplicate still keeps its reference |
| Handler has a dedicated executor | Internal fields are not accessed concurrently violating ownership |
| Handler wrongly shares state between two Channels | Test detects data mix-up or race; fixed using a per-Channel handler |
| TLS handshake fails | Clean up session resources without destroying shared context/server |
| UDP receives multiple peers | Per-peer cleanup is not confused with handlerRemoved of a single UDP Channel |
| EventLoopGroup is shutting down | Rejected new tasks are handled; do not leave resources waiting for cleanup forever |

### Common Mistakes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Timer still runs after removing handler | Only canceled in channelInactive | Cancel in handlerRemoved |
| Buffer is released twice | Both channelInactive and handlerRemoved release without a guard | Use idempotent cleanup, assign null after taking release ownership |
| ByteBuf leak after each handler swap | Buffer still held by handler is not released | Track owner, clean up in handlerRemoved and initialization failures |
| No greeting seen when adding handler late | Only started in channelActive | Check channel.isActive in handlerAdded and call startIfNeeded |
| Other servers interrupted when one Channel closes | handlerRemoved shuts down shared group | Move shutdown up to server/application manager |
| Entire EventLoop slows down when closing one session | handlerRemoved performs blocking work | Offload blocking work, keep cleanup callback short |
| Old callback still sends data after replace | Subscription or external task not canceled | Cancel callbacks, manage generation/session token |
| Memory grows even though every ByteBuf is released | Pending map/timer/task queue grows unboundedly | Bound in-flight work, timeouts, backpressure |
| IllegalReferenceCountException error | Handler uses buffer after auto-release or omits retain when forwarding | Check ownership and reference count |
| One handler instance with state fields used on multiple Channels | Improperly sharing stateful handler | Create a new handler per Channel or design a thread-safe @Sharable |

## 12. Practice Exercises and Self-Assessment Questions

1. Distinguish the meaning of **handlerAdded**, **handlerRemoved**, **channelActive**, and **channelInactive** using an example where a Channel stays active while AuthHandler is removed.
2. Why is **handlerAdded** not always the right place to start a handshake or send application messages? When does **handlerAdded** need to check **channel.isActive()**?
3. Why might **channelInactive** fail to clean up a timer belonging to a handler that was removed earlier? Draw a timeline.
4. A handler keeps a ByteBuf in a field and uses **retainedDuplicate()** to write outbound. Who owns the original reference, and who owns the outbound reference? When does each release?
5. When **handlerAdded** allocates buffer A and then registering listener B throws an exception, what must you clean up and where?
6. In the section 5 server example, change 60 seconds to 5 seconds and verify Channel closure via timer; then dynamically add and remove the handler before the deadline expires.
7. Write an EmbeddedChannel test verifying **handlerRemoved** invokes cleanup while the Channel remains active; assert refCnt and ScheduledFuture.isCancelled.
8. Replace a per-Channel stateful handler with a single instance shared by two Channels; identify the race and explain why **@Sharable** must not be attached arbitrarily.
9. A handler has a dedicated **DefaultEventExecutorGroup**: which executor must external threads dispatch cleanup to? What strategy is needed if that executor is already shutting down?
10. If a handler holds a message bus subscription, what bugs can late listener callbacks cause after removal? Propose how to unsubscribe and invalidate stale results.
11. For a UDP server handling many peer addresses on one DatagramChannel, why is **handlerRemoved** unsuitable for ending individual peer sessions?
12. Build a resource matrix for a Channel containing **SslHandler**, FrameDecoder, AuthHandler, and BusinessHandler: what belongs to the session, what belongs to a handler, and what is shared at the server level?

**Remember:** **handlerAdded** and **handlerRemoved** describe the lifecycle of **the handler/context**, while **channelActive** and **channelInactive** describe **the Channel's** state. A handler can leave the pipeline before the Channel closes; a Channel can become inactive before all cleanup finishes. Therefore bind every resource to its proper owner, keep cleanup **idempotent**, preserve ByteBuf ownership, cancel timers/tasks on all exit paths, never block the EventLoop, and test both **dynamic removal** and **connection close**.

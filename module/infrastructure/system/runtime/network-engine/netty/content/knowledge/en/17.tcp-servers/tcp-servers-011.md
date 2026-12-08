# Stopping New Connections and Draining Active Connections

When deploying a new TCP server version or receiving a process stop signal, calling `System.exit()` or `EventLoopGroup.shutdownGracefully()` immediately can drop responses mid-write, abort running tasks, and hit clients with unexpected errors. **Graceful shutdown** is a deliberate process: **stop accepting new connections, reject new work on existing connections, let already-accepted work finish within a time limit, then close remaining Channels and release resources**.

Netty does not inherently know what "a completed request" means for a custom protocol. `Channel.close()` knows how to close a transport channel; `ServerChannel.close()` knows how to stop listening; `EventLoopGroup.shutdownGracefully()` knows how to terminate event executors. Determining which requests were accepted, whether a response has been queued into the outbound pipeline, or whether a backend task is still running is **the application's responsibility**.

This lesson belongs to the **TCP server** chapter of module `RUNTIME_NETWORK_ENGINE_NETTY`. The module focuses on building asynchronous network clients/servers with Netty, understanding `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports; managing `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding blocking the event loop. The content centers on **stopping new admissions and draining active connections** using a deadline-bounded, observable process with explicit cleanup paths.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish the **listener/server Channel** from accepted **child Channels**.
2. Explain why closing the listener does not immediately close client connections.
3. Design shutdown across states `RUNNING → QUIESCING → DRAINING → FORCING → STOPPED`.
4. Define **in-flight requests** and the acceptance boundary for new work in a specific protocol.
5. Track active Channels with `ChannelGroup` and handle races when clients connect right during shutdown.
6. Let accepted requests complete, send responses in order, and then close the Channel.
7. Understand the differences among `writeAndFlush`, `ChannelFuture`, `closeFuture`, and application-level ACKs.
8. Enforce a **grace period**, deadlines, and forced closure for lingering connections.
9. Never block the `EventLoop` while awaiting futures, backend tasks, or shutting down executor groups.
10. Reclaim `ByteBuf`s, queues, timers, and async work on cancellation/timeouts.
11. Write `EmbeddedChannel` tests for draining with no requests, draining with in-flight tasks, and rejecting new requests.
12. Coordinate Netty shutdown with SIGTERM, readiness, and deployment environment stop budgets.

**Prerequisites:** `ServerBootstrap`, `EventLoopGroup`, `ChannelPipeline`, `ChannelFuture`, `ByteBuf`/reference counting, TCP streams, and event-loop confinement. Examples illustrate Netty 4.x and Java 11+; tests use JUnit 5.

## 2. Two Channel Types and Two Different Close Operations

A typical Netty TCP server consists of:

- **Server Channel (listener/parent)** created by `ServerBootstrap.bind(...)`: manages the socket listening on an address/port.
- **Child Channel** created for each accepted client: has its own pipeline, its own TCP connection, and is assigned to a worker `EventLoop`.

~~~mermaid
flowchart TD
    ClientA["Client A"] --> Listener["Server Channel<br/>bind / listen / accept"]
    ClientB["Client B"] --> Listener
    Listener --> A["Child Channel A<br/>processing WORK"]
    Listener --> B["Child Channel B<br/>idle"]
    A --> WorkerA["Worker EventLoop"]
    B --> WorkerB["Worker EventLoop"]
~~~

Distinguish these operations carefully:

| Operation | Effect | Does not guarantee |
| --- | --- | --- |
| `serverChannel.close()` | Closes listener, stops accepting new TCP connections on that listening socket | Does not wait for accepted requests to finish |
| `childChannel.close()` | Closes one active TCP connection | Does not know which requests still need processing |
| `ChannelGroup.close()` | Requests closing Channels belonging to the group | Does not automatically drain backend/in-flight tasks |
| `EventLoopGroup.shutdownGracefully()` | Begins terminating executors/event loops | Does not manage business-level draining |
| `serverChannel.closeFuture()` | Tracks when the **listener** closes | Does not mean **all children** have closed |
| `childChannel.closeFuture()` | Tracks when one child closes | Does not prove the client processed the final response |

**Core principle:** To stop accepting while letting current clients finish, first **close the listener**—do not call `ChannelGroup.close()` on all child connections immediately.

### 2.1. Why Close the Listener First?

Keeping the listener open while waiting for old clients allows new connections to keep arriving. The system would never reach "zero work." Closing the listener isolates the TCP-layer source of new work; afterward you must still handle **new work arriving on existing connections**.

### 2.2. Accept Races Can Still Occur After Closing the Listener

A socket can be accepted right before the listener actually closes, while registering the child Channel onto a worker EventLoop is still scheduled. Therefore:

- Set a **global shutdown flag** before closing the listener.
- Check the flag when a child Channel becomes active.
- Any child accepted right during shutdown must be rejected/closed per policy.
- Do not assume "listener close future completed" means every previously enqueued child-registration task has vanished.

## 3. Shutdown Is a State Machine, Not a Single Command

A practical model:

~~~mermaid
stateDiagram-v2
    [*] --> RUNNING
    RUNNING --> QUIESCING: stop requested
    QUIESCING --> DRAINING: listener closed
    DRAINING --> STOPPED: all child channels closed
    DRAINING --> FORCING: grace deadline exceeded
    FORCING --> STOPPED: force close / executor shutdown
~~~

| State | Listener | Child connections | New requests | Accepted requests |
| --- | --- | --- | --- | --- |
| `RUNNING` | Open | Normal | Accepted | Processed |
| `QUIESCING` | Closing | Alive | Rejected per flag | Continued |
| `DRAINING` | Closed | Awaiting termination | No more accepted | Completed within deadline |
| `FORCING` | Closed | Force-closing remainder | Not accepted | Cancel/fail/cleanup |
| `STOPPED` | Closed | Closed | Not accepted | No owned resources left |

**Important boundary:** A request is considered *in-flight* once the server has taken responsibility for processing it per protocol—for example, once the frame is parsed, validated, and placed onto the processing path. Bytes sitting on the socket or an incomplete frame are **not automatically an accepted request**.

### 3.1. Minimal Policy to Publish

For example, with a line protocol:

- `WORK\r\n` received **before** the shutdown flag: completed or failed in a controlled manner.
- `WORK\r\n` received **after** the shutdown flag: not accepted; may send `SERVER_DRAINING\r\n` or close per policy.
- Server sends `BYE\r\n` before closing the connection after finishing accepted requests.
- Once the deadline expires, the server reserves the right to close connections even with work remaining.
- Clients must support safe reconnect and retry when connections close.

This is an **illustrative application protocol**, not a built-in Netty message.

## 4. Two Layers of Stopping New Work

To ensure shutdown is genuinely bounded, stop both sources of new work.

### 4.1. Transport Layer: Stop Accepting New Sockets

~~~java
ChannelFuture listenerClosed = serverChannel.close();

listenerClosed.addListener(future -> {
    if (future.isSuccess()) {
        // Listener closed per transport contract.
    } else {
        // Record cause metric/log and trigger fallback handling.
    }
});
~~~

`close()` returns a `ChannelFuture`, avoiding blocking on the EventLoop. From a **shutdown thread outside the EventLoop**, you can call `serverChannel.close().sync()` if synchronous sequencing is needed.

### 4.2. Application Layer: Reject New Requests on Old Children

An open TCP connection can send thousands more requests. Closing the listener does not stop this. Handlers must check the `draining`/`stopping` state **before accepting responsibility for processing a new message**.

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, String command) {

    if (serverStopping.get() && !draining) {
        beginDrain(ctx);
    }

    if (draining) {
        // Do not create new business tasks.
        // Already sent or will send SERVER_DRAINING to peer.
        return;
    }

    acceptAndProcess(command);
}
~~~

`acceptAndProcess` is a hypothetical business method. This policy **does not guarantee every request sent by a peer prior to shutdown gets processed**. Define the server's acceptance boundary explicitly; requests not yet accepted by the server may require client retries.

## 5. Tracking Active Child Channels with ChannelGroup

Netty's `ChannelGroup` collects Channels for tracking and group operations. `DefaultChannelGroup` can hold active child Channels:

~~~java
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

final ChannelGroup activeClients =
    new DefaultChannelGroup(
        "tcp-active-clients",
        GlobalEventExecutor.INSTANCE);
~~~

Register inside each child's `ChannelInitializer`:

~~~java
@Override
protected void initChannel(SocketChannel ch) {
    activeClients.add(ch);

    ch.pipeline()
        .addLast("frame", new LineBasedFrameDecoder(1024))
        .addLast("decode", new StringDecoder(StandardCharsets.UTF_8))
        .addLast("encode", new StringEncoder(StandardCharsets.UTF_8))
        .addLast("business", new SessionHandler(...));
}
~~~

`ChannelGroup` automatically removes closed Channels per its internal mechanism. Keep in mind:

- `ChannelGroup.size()` measures Channels in the group at a point in time, not **in-flight request** counts.
- `ChannelGroup.close()` **closes** members, so use it in the forcing step, not to begin draining.
- `ChannelGroup.newCloseFuture()` tracks closure of Channels in the group snapshot at the moment the future is created; it does not turn into a promise for future children added afterward.
- Combine flags in child initialization/`channelActive` to handle accepted-connection races while the listener is closing.
- With **multiple listeners/ports**, close all listeners before considering acceptance stopped.

### 5.1. Why Not Count Active Channels with a Plain int?

Child Channels can belong to multiple EventLoops. A plain `int active` incremented/decremented across threads races. Use `AtomicInteger`, thread-safe metrics, or `ChannelGroup.size()` as appropriate. Regardless of how you count them, connection counts remain **distinct** from accepted request counts.

## 6. Draining Connections: Finish Old Work, Reject New Work

A child may be processing multiple asynchronous requests. Track the **count of accepted but unfinished work**:

~~~text
connection state:
  draining = false
  inFlight = 0
  closeQueued = false

On accepted WORK:
  inFlight++

On finished WORK:
  enqueue response
  inFlight--
  if draining && inFlight == 0:
      enqueue BYE
      close after BYE write completes

On beginDrain:
  draining = true
  enqueue SERVER_DRAINING
  if inFlight == 0:
      enqueue BYE
      close after write
~~~

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as TCP server
    participant W as Async work
    C->>S: WORK
    S->>W: Start WORK, inFlight=1
    Note over S: Shutdown begins
    S->>S: Close listener / set draining
    S->>C: SERVER_DRAINING
    W-->>S: WORK_DONE
    S->>C: WORK_DONE
    S->>S: inFlight=0
    S->>C: BYE
    S->>S: close Child Channel
~~~

### 6.1. In-Flight vs. Write Completion

Decrementing `inFlight` right after **enqueueing the response** rather than waiting for the write future can still be safe for **send ordering** if:

1. All writes on the same Channel enter the pipeline in exact order.
2. `BYE` is enqueued **after** responses for all accepted requests.
3. The Channel closes only when the **BYE write future** completes.

However, that only guarantees Netty's outbound pipeline sequencing, **not that the client processed all responses**. If end-to-end confirmation is needed, use protocol-level ACKs and matching timeouts.

### 6.2. Do Not Close Immediately While Tasks Are In-Flight

Incorrect:

~~~java
serverChannel.close();
for (Channel client : activeClients) {
    client.close(); // Closes even while responses have not been sent.
}
~~~

This is **forced shutdown**, not graceful draining. The proper approach has a finite waiting phase and forces closure only after the deadline.

## 7. Example TCP Server Supporting Graceful Shutdown

The example below implements a minimal line protocol:

- On client connect: server sends `WELCOME\r\n`.
- `PING\r\n`: server replies `PONG\r\n` immediately.
- `WORK\r\n`: spawns simulated async work, replying `WORK_DONE\r\n` upon completion.
- `QUIT\r\n`: stops accepting new commands on that Channel, waits for old work, sends `BYE\r\n`, and closes.
- On server shutdown: listener closes, each child receives `SERVER_DRAINING\r\n`; new requests are ignored while accepted requests complete within the grace period.
- When the grace period expires: any still-open child is forcibly closed.

**Assumptions:** This is a demo app running on `127.0.0.1:9000`, not a complete production load balancer/protocol deployment. Delay in `WORK` is a scheduled task **that does not block the EventLoop**, not a real database query.

### 7.1. Full Java Code

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class DrainableTcpServer {
    private final AtomicBoolean stopping = new AtomicBoolean();

    private final EventLoopGroup bossGroup =
        new NioEventLoopGroup(1);
    private final EventLoopGroup workerGroup =
        new NioEventLoopGroup();

    private final ChannelGroup clients =
        new DefaultChannelGroup(
            "active-tcp-clients", GlobalEventExecutor.INSTANCE);

    private Channel serverChannel;

    public void start() throws InterruptedException {
        ServerBootstrap bootstrap = new ServerBootstrap()
            .group(bossGroup, workerGroup)
            .channel(NioServerSocketChannel.class)
            .option(ChannelOption.SO_BACKLOG, 128)
            .childOption(ChannelOption.TCP_NODELAY, true)
            .childHandler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    clients.add(ch);

                    ch.pipeline()
                        .addLast("line",
                            new LineBasedFrameDecoder(
                                1024, true, true))
                        .addLast("textDecoder",
                            new StringDecoder(
                                StandardCharsets.UTF_8))
                        .addLast("textEncoder",
                            new StringEncoder(
                                StandardCharsets.UTF_8))
                        .addLast("session",
                            new SessionHandler(stopping, ctx -> {
                                // Demo: async completion after 750ms.
                                // No blocking sleep on the EventLoop.
                                CompletableFuture<String> future =
                                    new CompletableFuture<>();

                                ctx.executor().schedule(
                                    () -> future.complete("WORK_DONE"),
                                    750,
                                    TimeUnit.MILLISECONDS);
                                return future;
                            }));
                }
            });

        serverChannel = bootstrap
            .bind("127.0.0.1", 9000)
            .sync() // Wait only on startup thread, NEVER on EventLoop.
            .channel();

        System.out.println(
            "Server listening at 127.0.0.1:9000");
    }

    /**
     * Call only from a shutdown thread OUTSIDE the EventLoop.
     * Grace period is the time allowed for child channels to drain.
     */
    public void stopGracefully(Duration grace)
            throws InterruptedException {

        // Prevent two shutdown calls from starting concurrently.
        if (!stopping.compareAndSet(false, true)) {
            return;
        }

        try {
            // Step 1: block new connection intake.
            if (serverChannel != null) {
                serverChannel.close().sync();
            }

            // Step 2: start draining existing child channels.
            for (Channel ch : clients) {
                ch.eventLoop().execute(() -> {
                    ChannelHandlerContext ctx =
                        ch.pipeline().context(SessionHandler.class);

                    if (ctx == null) {
                        ch.close();
                        return;
                    }

                    SessionHandler session =
                        (SessionHandler) ctx.handler();
                    session.beginDrain(ctx);
                });
            }

            // Step 3: wait for children to self-close within grace period.
            long millis = Math.max(0L, grace.toMillis());

            boolean drained =
                clients.newCloseFuture().await(millis);

            // Step 4: force-close any remaining children if deadline hit.
            if (!drained) {
                System.err.println(
                    "Drain deadline reached; forcing close");
                clients.close().await();
            }
        } finally {
            // Ensure acceptance is stopped and children close on error.
            clients.close();

            // Step 5: terminate EventLoopGroups after Channel cleanup.
            bossGroup.shutdownGracefully(
                0, 5, TimeUnit.SECONDS).sync();
            workerGroup.shutdownGracefully(
                0, 5, TimeUnit.SECONDS).sync();
        }
    }

    @FunctionalInterface
    interface WorkHandler {
        CompletionStage<String> start(ChannelHandlerContext ctx);
    }

    static final class SessionHandler
            extends SimpleChannelInboundHandler<String> {

        private final AtomicBoolean serverStopping;
        private final WorkHandler workHandler;

        // Access these fields only from the Channel's EventLoop.
        private boolean draining;
        private boolean closeQueued;
        private int inFlight;

        SessionHandler(
                AtomicBoolean serverStopping,
                WorkHandler workHandler) {
            this.serverStopping = serverStopping;
            this.workHandler = workHandler;
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            if (serverStopping.get()) {
                // Accepted right at shutdown: do not start a new session.
                ctx.close();
                return;
            }

            ctx.writeAndFlush("WELCOME\r\n")
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String command) {

            // Global flag is set before listener closes.
            if (serverStopping.get() && !draining) {
                beginDrain(ctx);
            }

            if (draining) {
                // Do not accept further business requests.
                return;
            }

            String normalized = command.trim();

            switch (normalized) {
                case "PING":
                    ctx.writeAndFlush("PONG\r\n")
                        .addListener(
                            ChannelFutureListener.CLOSE_ON_FAILURE);
                    break;

                case "WORK":
                    startWork(ctx);
                    break;

                case "QUIT":
                    draining = true;
                    closeWhenDrained(ctx);
                    break;

                default:
                    ctx.writeAndFlush("ERR unknown command\r\n")
                        .addListener(
                            ChannelFutureListener.CLOSE_ON_FAILURE);
            }
        }

        void beginDrain(ChannelHandlerContext ctx) {
            // Called on the Channel's EventLoop.
            if (draining || !ctx.channel().isActive()) {
                return;
            }

            draining = true;

            ctx.writeAndFlush("SERVER_DRAINING\r\n")
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

            closeWhenDrained(ctx);
        }

        private void startWork(ChannelHandlerContext ctx) {
            inFlight++;

            final CompletionStage<String> stage;
            try {
                stage = workHandler.start(ctx);
                if (stage == null) {
                    throw new IllegalStateException("Null work stage");
                }
            } catch (RuntimeException error) {
                inFlight--;
                ctx.writeAndFlush("ERR work\r\n")
                    .addListener(
                        ChannelFutureListener.CLOSE_ON_FAILURE);
                closeWhenDrained(ctx);
                return;
            }

            stage.whenComplete((reply, error) -> {
                Runnable finishOnEventLoop = () -> {
                    try {
                        if (ctx.channel().isActive()) {
                            String response =
                                error == null ? reply : "ERR work";

                            ctx.writeAndFlush(response + "\r\n")
                                .addListener(
                                    ChannelFutureListener
                                        .CLOSE_ON_FAILURE);
                        }
                    } finally {
                        inFlight--;
                        closeWhenDrained(ctx);
                    }
                };

                if (ctx.executor().inEventLoop()) {
                    finishOnEventLoop.run();
                } else {
                    ctx.executor().execute(finishOnEventLoop);
                }
            });
        }

        private void closeWhenDrained(ChannelHandlerContext ctx) {
            if (!draining || closeQueued || inFlight != 0) {
                return;
            }

            closeQueued = true;

            // Earlier responses were already enqueued before BYE;
            // close when the BYE write future finishes.
            ctx.writeAndFlush("BYE\r\n")
                .addListener(ChannelFutureListener.CLOSE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // In production: bounded metrics + logs,
            // never log payloads/secrets.
            ctx.close();
        }
    }

    public static void main(String[] args) throws Exception {
        DrainableTcpServer server = new DrainableTcpServer();

        try {
            server.start();

            System.out.println(
                "Press Enter on MAIN thread to drain and stop...");
            System.in.read(); // Demo: blocks MAIN, never EventLoop.
        } finally {
            server.stopGracefully(Duration.ofSeconds(10));
        }
    }
}
~~~

### 7.2. Key Points in the Example

- `stopping.compareAndSet(false,true)` is the global boundary: from this point on the server refuses new work.
- `serverChannel.close().sync()` runs only on the **thread calling stop** (demo main); **never from an EventLoop**.
- `clients.add(ch)` tracks accepted children.
- `channelActive` checks the shutdown flag to close children arriving right inside the race window.
- Each child gets **its own `SessionHandler` instance**, so `draining` and `inFlight` are never shared across Channels.
- `WORK` simulates async tasks via the scheduler; never use `Thread.sleep`.
- `CompletionStage` may complete on another thread; the callback updating `inFlight` is dispatched back to the EventLoop.
- `beginDrain` notifies and stops accepting new commands.
- `closeWhenDrained` enqueues `BYE` only when no accepted work remains.
- `ChannelFutureListener.CLOSE` closes the Channel after the `BYE` write completes per Netty.
- `ChannelGroup.newCloseFuture()` lets the shutdown thread await closure of children in the group.
- Once the deadline expires, `clients.close()` forcibly closes Channels that have not drained.
- Finally, shut down boss/worker EventLoopGroups.

### 7.3. Responsibilities Omitted from the Demo

The demo does not represent a full production service:

- No real database calls/HTTP backends; `WORK` uses a scheduler to keep the example non-blocking.
- No bounded executor or cap on total in-flight `WORK`, so quotas must be added when scaling into a loaded server.
- No auth/TLS, structured logging, or request IDs.
- No mechanism to cancel a real running backend task. On forced close, separate cancellation and cleanup are needed if tasks hold resources.
- No application ACK confirming the client processed the final response.
- No orchestrator readiness/termination signals.
- `ChannelGroup.newCloseFuture()` tracks a snapshot of Channels at creation time; production must tightly handle accepted-connection races and any other listeners.

The example aims to illustrate **shutdown ordering and ownership**, and should not be copied verbatim into production without addressing those gaps.

## 8. Testing with a TCP Client

Run the server in a terminal and open a TCP client (e.g., a small socket program or equivalent tool):

~~~text
Client connects:
  server -> WELCOME

Client sends:
  PING

Server replies:
  PONG

Client sends:
  WORK

Main console triggers shutdown while WORK is still running:
  server -> SERVER_DRAINING

WORK completes:
  server -> WORK_DONE
  server -> BYE
  server closes connection
~~~

This is the desired sequence. If no `WORK` is in flight when shutdown starts, the server can send `SERVER_DRAINING` and `BYE` immediately.

### 8.1. What Happens if the Client Keeps Sending Requests?

After the shutdown flag is set, `channelRead0` triggers `beginDrain` and creates no new business work. In the demo, commands sent after the state transition are ignored (the client has received or will receive `SERVER_DRAINING`). A real protocol may return `REJECTED\r\n` for each new request, but must bound replies to avoid log/network amplification and preserve **response ordering**.

### 8.2. What Happens if the Client Stops Reading Responses?

The connection may hold outbound bytes. If the `BYE` write does not finish before the deadline, the shutdown thread will force-close. Hence the deadline is a **maximum cap on graceful drain wait time**, not a promise that every client will receive every response.

## 9. ChannelFuture, closeFuture, and Completion Conditions

### 9.1. Common Future Types

| Future | When it completes | Does not mean |
| --- | --- | --- |
| `serverChannel.close()` future | Listener closed | All children closed |
| `serverChannel.closeFuture()` | Listener lifecycle ended | No backend tasks remain |
| `child.writeAndFlush(msg)` future | Write finished per transport/pipeline | Client parsed message |
| `child.closeFuture()` | TCP Channel closed | Business transaction committed |
| `clients.newCloseFuture()` | Channels in group snapshot closed | No off-Netty tasks/queues remain |
| `EventLoopGroup.terminationFuture()` | EventLoopGroup terminated | External systems hold no resources |

### 9.2. Where Can sync or await Be Called?

Waiting is allowed on startup/shutdown threads **outside EventLoops**:

~~~java
serverChannel.close().sync();
boolean drained = clients.newCloseFuture().await(10_000);
~~~

Never call those blocking methods inside:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // WRONG: blocks the EventLoop serving multiple Channels.
    ctx.channel().closeFuture().sync();
}
~~~

Replace with listeners or asynchronous callbacks:

~~~java
ctx.channel().closeFuture().addListener(future -> {
    // Record connection closed; callback must stay lightweight.
});
~~~

**Blocking the EventLoop during shutdown is just as dangerous as blocking it during request handling.** It can stall the very futures your code is waiting on to complete.

## 10. Deadlines, Forced Close, and Task Cancellation

Graceful shutdown must have a deadline; otherwise, a hung client or backend can keep the process alive forever.

~~~text
t0       t1                      t_deadline
|--------|---------------------------|
stop     listener closed
requested|
         |---- drain accepted work ----|
                                      |
                                      +---- force close remaining
                                      +---- cancel/cleanup outstanding
                                      +---- stop executors
~~~

### 10.1. Choosing a Grace Period

The grace period should be based on:

- p99 execution latency of accepted requests.
- Backend responsiveness and max timeouts.
- Total in-flight request count and quotas.
- Client response consumption rates.
- Overall timeouts of the orchestrator, load balancer, and shutdown hooks.
- Time needed for closing groups, flushing, releasing resources, and process exit.

For instance, if the orchestrator force-kills after 30 seconds, do not allocate all 30 seconds solely for request draining: reserve **budget** for force closing and resource cleanup. Do not treat `shutdownGracefully(timeout)` as a hard real-time deadline; actual shutdown can run longer due to blocking code or runtime issues.

### 10.2. Tasks Enqueued but Not Yet Started

If the backend uses a bounded executor instead of the demo scheduler:

- Reject new tasks after the shutdown flag.
- Already-running tasks may finish within the grace period.
- Queued tasks can be completed, rejected, or canceled per policy.
- If a task retained a `ByteBuf` and is canceled **before running**, `finally` inside the Runnable will not execute. Cleanup must run from the cancellation/queue-drain path.
- Cancellation may not halt ongoing I/O or already-started side effects. For DB writes, enforce explicit idempotency keys, transaction boundaries, and retry policies.

**Force-closing a socket does not automatically cancel DB queries, HTTP calls, or tasks running on a separate executor.** Coordinate lifecycles across those components.

## 11. Idempotency and Handling Multiple Shutdown Triggers

In production, shutdown can be triggered by SIGTERM, an admin API, a health controller, or a system error. Two sources can invoke stop simultaneously.

~~~java
private final AtomicBoolean stopping = new AtomicBoolean();

public void requestStop() {
    if (!stopping.compareAndSet(false, true)) {
        return; // Shutdown already started.
    }
    // Begin quiesce/drain.
}
~~~

An atomic flag ensures only one thread initiates the process. However, **idempotent does not mean the second caller waited for shutdown to finish**. If the API must report completion to multiple callers, store a `CompletableFuture<Void> stopFuture` so all callers can observe it. Do not simply return `void` and imply "fully stopped" while shutdown is still running.

### 11.1. Do Not Deadlock in Listeners

If a listener close callback runs on the boss EventLoop and calls `workers.terminationFuture().sync()`, you risk blocking the boss loop. If a worker callback needs the boss loop, the whole system can stall. Coordinate shutdown from a thread outside the EventLoop or chain asynchronous futures.

## 12. Backpressure During Draining

While draining, the server may receive many responses from prior work. Outbound `ByteBuf`s must still wait in queues until the socket can transmit them.

| Tool | Role |
| --- | --- |
| `Channel.isWritable()` | Signal indicating whether further writes fit under outbound watermarks |
| `channelWritabilityChanged` | Event to slow/resume producers |
| `WriteBufferWaterMark` | Pending outbound byte thresholds |
| Bounded request queue | Bounds memory and task count prior to accepting work |
| In-flight counter | Distinguishes remaining accepted work from idle clients |
| Drain deadline | Prevents shutdown hanging on slow-reading clients |

Do not spin in `while (!channel.isWritable())` on the EventLoop. Use events/promises to react when writability changes. During draining, prioritize accepted responses and block producers from creating new requests.

### 12.1. Is Pausing Reads Enough?

`AUTO_READ=false` pauses reading further inbound bytes, yet does not stop frames already in cumulation or already-parsed commands from executing. The shutdown flag must be checked at the **business acceptance** layer. If more reads are required to unblock protocol state, provide a `read()` path or timeout; never toggle `AUTO_READ` without a resume plan.

## 13. TLS and Multiplexed Protocols

### 13.1. TCP/TLS

With TLS, `SslHandler` sits near HEAD; application data passes through TLS before reaching the socket. During graceful shutdown:

- Stop accepting new TCP connections on the listener.
- Stop accepting new application requests on existing Channels.
- Wait for old requests to finish, enqueue responses, and send protocol close notices.
- Close Channels/let TLS send `close_notify` per `SslHandler` capabilities and configuration.
- Bound wait times; never wait indefinitely for a peer's TLS `close_notify`.
- Never equate a plaintext response's `ChannelFuture` with the client receiving and processing it.

If a Channel was just accepted yet its TLS handshake has not finished when shutdown begins, close it early per policy instead of letting a new session enter the application phase.

### 13.2. HTTP/2 and Multiplexed Protocols

Do not send `SERVER_DRAINING\r\n` on HTTP/2 or non-line-based protocols. HTTP/2 uses **GOAWAY** to announce no new streams while letting open streams finish under defined conditions. Protocols multiplexing many streams onto one TCP connection must count and drain **streams/requests**, not merely child TCP Channels.

WebSocket has its own close handshake; custom binary protocols should define `SERVER_DRAINING`/`GOAWAY` frames, sequence numbers, and retry policies. TCP FIN/RST lacks the application-level semantics to substitute for these messages.

## 14. Coordinating with Orchestrators and Load Balancers

External shutdown is more than a Java method call. In Kubernetes or similar environments, there is usually a **termination grace period** before the process is killed. Load balancers may still forward connections or requests during endpoint propagation delays.

A common operational sequence:

~~~mermaid
flowchart TD
    Term["SIGTERM / deploy / admin stop"] --> Flag["Set stopping flag"]
    Flag --> Ready["Readiness = false"]
    Ready --> Listener["Close listener / stop accepting"]
    Listener --> Drain["Drain child channels / old requests"]
    Drain --> Deadline{"All complete before deadline?"}
    Deadline -->|"Yes"| Shutdown["Close groups / resources"]
    Deadline -->|"No"| Force["Force close remaining"]
    Force --> Shutdown
    Shutdown --> Done["Process exit"]
~~~

### 14.1. Readiness and Liveness Are Different

- **Readiness**: whether new requests/connections should be routed to this instance. When quiescing begins, readiness should flip to false.
- **Liveness**: whether the process is healthy enough to stay alive. Never flip liveness to false merely because the server is draining; that triggers premature kills and breaks graceful shutdown.
- **Listener close**: a transport-specific mechanism, independent of whether load balancers have stopped routing yet.

Instant propagation of `readiness=false` to every proxy is **not guaranteed**; you always need a server-side shutdown flag to block new work.

### 14.2. Do Not Sleep on the EventLoop to "Wait for Load Balancers"

If you need a propagation window at the orchestration layer, handle it in a shutdown coordinator or main/shutdown thread; never call `Thread.sleep` inside `channelActive`, `channelRead`, or EventLoop callbacks. Better yet, close the accept source, reject new work per policy, and enforce explicit deadlines.

## 15. Observing the Shutdown Process

A server can record:

| Metric/log | Role |
| --- | --- |
| `shutdown_state` | RUNNING, QUIESCING, DRAINING, FORCING, STOPPED |
| `listener_open` | Whether acceptance has stopped |
| `active_child_channels` | How many connections remain alive |
| `in_flight_requests` | How many accepted requests remain unfinished |
| `pending_outbound_bytes` | Slow clients retaining data |
| `drain_duration_ms` | Actual drain elapsed time |
| `forced_close_count` | Channels force-closed after deadline |
| `request_rejected_during_drain` | Requests arriving post-quiesce |
| `backend_cancelled_count` | Tasks canceled or timed out |
| `ref_count_leak_warnings` | Signals of broken ownership cleanup |

In logs, avoid payloads, tokens, personal data, and unbounded stack traces. Log state transitions and aggregate counts rather than logging a line per byte or per connection under heavy load.

### 15.1. Defining Success Criteria

For example:

- Post-quiesce: no new requests are *accepted*.
- Post-listener close: socket stops accepting new clients.
- Before deadline: accepted requests receive responses or clear error statuses per policy.
- After deadline: all remaining open Channels are force-closed.
- After group shutdown: zero uncleaned application-owned tasks/timers/ByteBufs remain.
- Process exits within the orchestrator's budget.

**One exception-free run does not prove shutdown is graceful.** Measure forced closes, final in-flight counts, and response completions.

## 16. Testing Graceful Drain with EmbeddedChannel

`EmbeddedChannel` lets you test a child Channel's logic without real sockets. For in-flight requests, use a test-controlled `CompletableFuture` instead of `Thread.sleep`, making completion timing deterministic.

### 16.1. Test Creating Channel and Reading Outbound Strings as ByteBufs

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class DrainableTcpServerTest {

    private static String readLine(EmbeddedChannel ch) {
        ByteBuf msg = ch.readOutbound();
        assertNotNull(msg);
        try {
            return msg.toString(StandardCharsets.UTF_8);
        } finally {
            msg.release();
        }
    }

    @Test
    void drainWithoutWorkSendsNoticeAndByeThenCloses() {
        AtomicBoolean stopping = new AtomicBoolean();
        DrainableTcpServer.SessionHandler handler =
            new DrainableTcpServer.SessionHandler(
                stopping,
                ctx -> CompletableFuture.completedFuture("WORK_DONE"));

        EmbeddedChannel ch = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            handler);

        try {
            assertEquals("WELCOME\r\n", readLine(ch));

            ChannelHandlerContext ctx =
                ch.pipeline().context(handler);

            handler.beginDrain(ctx);
            ch.runPendingTasks();

            assertEquals("SERVER_DRAINING\r\n", readLine(ch));
            assertEquals("BYE\r\n", readLine(ch));
            assertFalse(ch.isActive());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

This test verifies:

1. Channel initializes and emits the greeting.
2. With no in-flight work, `beginDrain` sends the notice and then `BYE`.
3. Completing the `BYE` write future closes the Channel.
4. The test releases every outbound ByteBuf pulled via `readOutbound`.

### 16.2. Test Keeping Connection Alive While Work Remains

~~~java
@Test
void drainWaitsForAcceptedWorkBeforeBye() {
    AtomicBoolean stopping = new AtomicBoolean();
    CompletableFuture<String> backend = new CompletableFuture<>();

    DrainableTcpServer.SessionHandler handler =
        new DrainableTcpServer.SessionHandler(
            stopping, ctx -> backend);

    EmbeddedChannel ch = new EmbeddedChannel(
        new StringEncoder(StandardCharsets.UTF_8),
        handler);

    try {
        assertEquals("WELCOME\r\n", readLine(ch));

        // WORK accepted before stopping=true.
        assertFalse(ch.writeInbound("WORK"));

        ChannelHandlerContext ctx = ch.pipeline().context(handler);
        handler.beginDrain(ctx);
        ch.runPendingTasks();

        assertEquals("SERVER_DRAINING\r\n", readLine(ch));
        assertTrue(ch.isActive());   // WORK still in-flight.
        assertNull(ch.readOutbound());

        // Test controls when backend completes.
        backend.complete("WORK_DONE");
        ch.runPendingTasks();

        assertEquals("WORK_DONE\r\n", readLine(ch));
        assertEquals("BYE\r\n", readLine(ch));
        assertFalse(ch.isActive());
        assertNull(ch.readOutbound());
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

This test proves at the **application pipeline level** that shutdown does not immediately close connections with accepted requests. It does not measure TCP ACK timing from clients.

### 16.3. Test Rejecting New Requests After Shutdown Flag

~~~java
@Test
void requestArrivingAfterStopDoesNotStartBackendWork() {
    AtomicBoolean stopping = new AtomicBoolean();
    java.util.concurrent.atomic.AtomicInteger started =
        new java.util.concurrent.atomic.AtomicInteger();

    DrainableTcpServer.SessionHandler handler =
        new DrainableTcpServer.SessionHandler(
            stopping, ctx -> {
                started.incrementAndGet();
                return CompletableFuture.completedFuture("WORK_DONE");
            });

    EmbeddedChannel ch = new EmbeddedChannel(
        new StringEncoder(StandardCharsets.UTF_8),
        handler);

    try {
        assertEquals("WELCOME\r\n", readLine(ch));

        stopping.set(true);
        assertFalse(ch.writeInbound("WORK"));
        ch.runPendingTasks();

        assertEquals(0, started.get());
        assertEquals("SERVER_DRAINING\r\n", readLine(ch));
        assertEquals("BYE\r\n", readLine(ch));
        assertFalse(ch.isActive());
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

In these examples, `writeInbound("WORK")` returns `false` because the handler consumed the String and emitted no inbound message to the test queue. That **does not mean Netty rejected the request at the socket layer**.

### 16.4. Test PING and QUIT

~~~java
@Test
void quitClosesOnlyAfterPendingResponsePath() {
    AtomicBoolean stopping = new AtomicBoolean();

    DrainableTcpServer.SessionHandler handler =
        new DrainableTcpServer.SessionHandler(
            stopping,
            ctx -> CompletableFuture.completedFuture("WORK_DONE"));

    EmbeddedChannel ch = new EmbeddedChannel(
        new StringEncoder(StandardCharsets.UTF_8),
        handler);

    try {
        assertEquals("WELCOME\r\n", readLine(ch));
        assertFalse(ch.writeInbound("PING"));
        assertEquals("PONG\r\n", readLine(ch));

        assertFalse(ch.writeInbound("QUIT"));
        ch.runPendingTasks();

        assertEquals("BYE\r\n", readLine(ch));
        assertFalse(ch.isActive());
    } finally {
        ch.finishAndReleaseAll();
    }
}
~~~

### 16.5. What Must Be Tested with Real Sockets

`EmbeddedChannel` does not create a real listener. To verify **stopping acceptance** and **draining existing connections**, add integration tests over TCP sockets:

| Scenario | Expected outcome |
| --- | --- |
| Connected client, no requests | Receives `SERVER_DRAINING`, `BYE`, then EOF |
| Client with in-flight WORK | Receives notice; WORK response before BYE; closes after |
| Client attempts new connection after listener close | Connect fails or rejected per race/policy |
| Client sends WORK after quiesce | Not accepted as new work |
| Client stops reading responses | Force-closed when deadline expires |
| Slow backend | Deadline expires, Channel closes, task canceled/cleaned up per policy |
| Client disconnects mid-drain | State/timers/ByteBufs cleaned up |
| Multiple connections across multiple worker EventLoops | No deadlock, no lost state on other Channels |
| Incomplete TLS handshake | No new session accepted post-quiesce |
| Shutdown called twice | Does not start a second conflicting sequence |

Do not rely on fixed `Thread.sleep` durations to assert event ordering. Use barriers, futures, and bounded timeouts in tests.

## 17. Common Pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| Server stops accepting yet old clients disconnect immediately | Calling `clients.close()` right when listener closes | Drain children first, force after deadline |
| Listener closed yet old clients keep sending new requests | Closed only listener, missing global acceptance flag | Block new requests in business handler |
| Shutdown hangs forever | No deadline or hung backend/slow client | Grace period + forced close |
| No child Channels remain yet backend tasks still run | Counting sockets only, not in-flight/tasks | Track and cancel task ownership |
| Deadlock on stop | Calling `sync/await` inside EventLoop | Use listeners or an off-loop shutdown thread |
| BYE arrives before WORK_DONE | Wrong response sequencing or closing too early | Enqueue responses before BYE, close future after BYE |
| Client assumes WORK_DONE was committed | Confusing write success with application ACK/DB commit | Design idempotency/ACKs |
| New connections slip through during shutdown | Race between listener close and child registration | Set flag first; guard in child lifecycle |
| Forced close leaks ByteBufs | Tasks retain ByteBufs without cleanup | Release on cancel/reject/shutdown |
| ChannelGroup future completes yet other logic remains | Future tracks only the Channel group snapshot | Track queues/tasks and late registrations |
| Groups shut down before flushing | EventLoop termination invoked too early | Drain/force children before stopping groups |
| Kubernetes kills pod before drain finishes | Grace period exceeds termination budget | Leave headroom for cleanup and exit |
| Readiness is false yet requests keep arriving | Slow load balancer updates/keep-alive | Server-side rejection of new work |
| Disabled AUTO_READ never resumes | Missing read/resume policy | Design backpressure and timeouts |
| Excessive logs when thousands of clients close | Synchronous logging on EventLoop | Aggregate metrics and rate-limit logs |

## 18. Practical Exercises

**Exercise A — Distinguishing listener and child.** For a server with 500 child connections, describe what happens when calling only `serverChannel.close()`. Why is `serverChannel.closeFuture()` insufficient to conclude shutdown finished?

**Exercise B — In-flight requests.** A client sent three frames, but the server has accepted only two requests. Shutdown starts before the third frame is processed. Identify which requests must drain and why the client needs retries/idempotency.

**Exercise C — State machine.** Draw transitions across RUNNING, QUIESCING, DRAINING, FORCING, and STOPPED. Define metrics and exact transition conditions.

**Exercise D — ChannelGroup.** Write a server adding every accepted child to a ChannelGroup. Close the listener, call `beginDrain` on each child, and force `group.close` only after a deadline. Handle children accepted inside the race window.

**Exercise E — CompletableFuture.** A `WORK` task is unfinished when draining starts. Write a test proving `WORK_DONE` is enqueued before `BYE` and the Channel does not close prematurely.

**Exercise F — Slow consumer.** A client stops reading responses for 10 seconds. Design deadlines, write watermarks, pending byte caps, and forced-close policies.

**Exercise G — Backend cancellation.** A request holds a `retainedSlice` in an executor queue and gets canceled before the task runs. Design single-release cleanup across reject, cancel, and shutdown.

**Exercise H — SIGTERM.** Orchestrator gives 30 seconds to stop. Allocate budgets across readiness propagation, draining, forced close, and executor shutdown. Why should you not set `grace=30s` and only start cleanup afterward?

**Exercise I — Protocols.** Replace the line protocol with HTTP/2 or WebSocket. Design appropriate quiesce notices (GOAWAY/close handshake), identify the in-flight unit, and state when to close the TCP connection.

**Exercise J — Testing.** Write tests invoking stop twice, accepting connections right around listener close, confirming zero tasks/ByteBufs remain after forced close, and graceful exit across multiple Channels on multiple EventLoops.

## 19. Graceful TCP Shutdown Review Checklist

- [ ] Server has explicit RUNNING/QUIESCING/DRAINING/FORCING/STOPPED states.
- [ ] Global stopping flag set **before** closing the listener.
- [ ] All listeners/ports closed to stop accepting.
- [ ] Accepted-child race guarded in `channelActive`/init.
- [ ] Child Channels tracked and removed from registry on close.
- [ ] Business handler rejects new requests when draining.
- [ ] Accepted/in-flight request boundary defined per protocol.
- [ ] Each child has isolated drain state, no mis-shared mutable fields.
- [ ] In-flight work responses enqueued before BYE/close.
- [ ] No blocking `sync/await/sleep` inside EventLoops.
- [ ] Grace deadline and forced-close policy exist.
- [ ] Never confuse `serverChannel.closeFuture` with completion of all children.
- [ ] Never confuse write future success with client ACK or DB commit.
- [ ] Backend tasks/queues/timers have cleanup on cancel/shutdown.
- [ ] Retained `ByteBuf`/`CompositeByteBuf` have owners and proper releases.
- [ ] Backpressure and write watermarks are observed during draining.
- [ ] TLS/protocol-specific GOAWAY/close semantics accounted for.
- [ ] Readiness flips false without triggering premature liveness kills.
- [ ] Total shutdown duration fits within orchestrator budget.
- [ ] Metrics track active clients, in-flight requests, drain time, and forced closes.
- [ ] EmbeddedChannel tests cover drain, in-flight, rejection, QUIT, and outbound ownership.
- [ ] Integration tests verify listener close, socket EOF, slow readers, and SIGTERM.

## 20. References

- [Netty ServerBootstrap API](https://netty.io/4.1/api/io/netty/bootstrap/ServerBootstrap.html) — bind listener, childHandler, boss/worker groups.
- [Netty Channel API](https://netty.io/4.1/api/io/netty/channel/Channel.html) — `close`, `closeFuture`, `isActive`, `isWritable`.
- [Netty ChannelFuture API](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html) — asynchronous I/O results.
- [Netty ChannelFutureListener API](https://netty.io/4.1/api/io/netty/channel/ChannelFutureListener.html) — `CLOSE` and `CLOSE_ON_FAILURE`.
- [Netty ChannelGroup API](https://netty.io/4.1/api/io/netty/channel/group/ChannelGroup.html) — Channel groups, `close`, and `newCloseFuture`.
- [Netty DefaultChannelGroup API](https://netty.io/4.1/api/io/netty/channel/group/DefaultChannelGroup.html) — tracking active connections.
- [Netty EventLoopGroup API](https://netty.io/4.1/api/io/netty/channel/EventLoopGroup.html) — worker/boss executor lifecycles.
- [Netty EventExecutorGroup API](https://netty.io/4.1/api/io/netty/util/concurrent/EventExecutorGroup.html) — `shutdownGracefully`, `terminationFuture`.
- [Netty ByteToMessageDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html) — framing and incomplete data.
- [Netty EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — testing lifecycle and outbound.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — ByteBuf ownership on cancel/close.
- [Netty SslHandler API](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html) — TLS close/handshake semantics.

**Conclusion:** Proper TCP server shutdown separates **stopping intake** from **terminating active connections**. Set a stopping flag, close the listener, stop accepting new business requests on existing children, let in-flight work finish and send responses in order, and close Channels only after the closing message or when the deadline expires. Afterward, force-close any remainder and stop EventLoopGroups while cleaning up tasks, timers, ByteBufs, and application resources. `ChannelGroup` and `ChannelFuture` aid lifecycle management, yet do not replace defining application-layer request acceptance/ACKs. Examples use Netty 4.x; subject-matter Content QA and integration tests belong to the next step in the workflow.

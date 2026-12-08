# Virtual Threads in Business Tasks and Limits Relative to the EventLoop

## 1. Problem and goal

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, we build asynchronous network clients/servers with `EventLoop`, `Channel`, and `ChannelPipeline`; handling TCP/UDP, codecs, `ByteBuf`, reference counting, backpressure, TLS, and testing with `EmbeddedChannel`. A foundational characteristic of Netty is that **one EventLoop can serve many connections**, so blocking tasks on the EventLoop can slow down numerous connections simultaneously.

Java 21 introduced **virtual threads** to the Java platform as an official feature (JEP 444). Virtual threads enable writing business code in a straightforward synchronous style while reducing the cost of dedicating a platform thread to many tasks **waiting on I/O**. This is especially useful when systems still rely on JDBC, synchronous HTTP SDKs, or blocking libraries.

However, virtual threads **do not automatically turn EventLoop callbacks non-blocking**, nor do they replace load-limiting policies. For Netty, the pragmatic model is:

- The EventLoop receives, decodes, and performs fast request validation.
- Potentially waiting business tasks are offloaded to virtual threads.
- Results return to the right `Channel`/stream via callbacks or tasks executed in the proper context.
- The application bounds accepted tasks, pending results, response sizes, and write pressure.
- When a Channel closes, requests expire, or the system shuts down, late results are handled per policy.

After this lesson, you should be able to distinguish virtual threads from platform threads, understand EventLoop limits, implement offloading properly in Netty, and test the system under load rather than judging solely by how many threads can be created.

## 2. EventLoop, platform threads, and virtual threads

### 2.1. Why should the EventLoop not wait on blocking calls?

A `NioEventLoop` typically runs on one platform thread and loops over I/O work, Channel events, scheduled tasks, and callbacks. One EventLoop can manage many Channels.

```text
                  NioEventLoop (platform thread)
                    │
         ┌──────────┼──────────┐
         ▼          ▼          ▼
      Channel A  Channel B  Channel C
      TCP read   TCP write  TLS handshake
         │
         └── channelRead0() waits 400 ms on JDBC
                   │
                   └── All Channels on same EventLoop are affected
```

If `channelRead0()` calls `Thread.sleep(...)`, `Future.get()`, synchronous JDBC, or blocking network I/O, the thread running the EventLoop is held. During that interval, the EventLoop cannot handle other events promptly. Consequences include higher latency, delayed flushes, TLS timeouts, missed heartbeats, or `ByteBuf` accumulation.

The bug is not synchronous syntax itself, but **waiting on the exact thread responsible for advancing I/O across many connections**.

### 2.2. What is a virtual thread?

A virtual thread is a JVM-managed `java.lang.Thread` with lower overhead than a platform thread in many scenarios. When a virtual thread executes a **JVM-supported blocking operation**, the JVM can typically park the virtual thread and yield its underlying platform thread (carrier) to other work. Once I/O is ready, the virtual thread is scheduled to resume.

```text
Platform thread / carrier pool
      │             │
      ├── VT-1: query DB → park (waiting)
      ├── VT-2: call API → park (waiting)
      ├── VT-3: short work → running
      └── VT-4: wait again → park
```

Virtual threads still have call stacks, exceptions, `ThreadLocal`, and programming semantics close to traditional threads. They suit **task-per-request** workloads, especially those with substantial waiting time.

Yet virtual threads do not make CPUs run faster. A 500 ms CPU compression task still consumes the same CPU capacity; spawning 100,000 CPU-bound virtual threads creates zero extra CPU cores.

### 2.3. Comparison table in a Netty application

| Property | Netty EventLoop | Platform worker thread | Virtual worker thread |
|---|---|---|---|
| Primary role | Manages many async I/O connections | Runs tasks in a bounded pool | Runs one blocking-style task on a lightweight thread |
| Synchronous I/O wait | Avoid | Possible, but ties up an OS thread | Efficient if operation supports parking/unmounting |
| Long CPU-bound work | Avoid | Suitable with proper pool sizing | Adds no CPU capacity; still requires limits |
| Count | Typically proportional to CPU/I/O scale | Bounded per policy | Can be numerous, yet must not admit unbounded work |
| Per-Channel state | Ideal place to serialize | Needs coordination/synchronization | Must return results to state-owning context |
| Backpressure | Via writability, read control, protocol | Application-configured | Application-configured; VTs do not create backpressure |

**Key takeaway:** Netty already uses non-blocking I/O via its event-driven model. Virtual threads deliver value in **business logic that depends on blocking APIs**, not in replacing Netty's own socket I/O engine.

## 3. Which execution context should run which work?

A request-processing pipeline can contain these stages:

| Work | Context to consider | Why |
|---|---|---|
| Reading socket bytes, TLS unwrap, frame decoding | Netty EventLoop | Core I/O pipeline work |
| Short syntax validation, size caps, request ID checks | EventLoop | Low CPU, needs fast access to connection state |
| Blocking JDBC, sync HTTP calls, waiting on SDKs | Virtual thread or suitable worker | Can wait long without pinning a dedicated OS thread if supported by library/JVM |
| Image encoding, heavy cryptography, long CPU work | Bounded CPU pool | Virtual threads do not increase CPU core count |
| Building small replies, checking Channel liveness | Channel EventLoop | Easy to preserve state and ordering |
| Writing/flushing responses into pipeline | Netty outbound on right Channel | Ensures traversal through encoders/TLS in proper order |
| Observing write outcomes | `ChannelFuture` listener | Asynchronous write; never block waiting |
| Timeout cleanup and Channel lifecycle | EventLoop/request-management layer | Prevents races and sending responses after cancellation |

Execution principle: **potentially blocking work leaves the EventLoop; Channel state control returns to the EventLoop**.

### 3.1. Recommended processing diagram

```mermaid
sequenceDiagram
    participant Client
    participant EL as Netty EventLoop
    participant VT as Virtual Thread
    participant DB as Blocking database
    Client->>EL: Request bytes
    Note over EL: Decoder, validate, bounded admission
    EL->>VT: executor.execute(task)
    Note over EL: Continue I/O for Channels
    VT->>DB: JDBC query
    Note over VT: Park on I/O wait (if supported)
    DB-->>VT: Business result
    Note over VT: Release business permit
    VT->>EL: channel.eventLoop().execute(callback)
    Note over EL: Check Channel/state/backpressure
    EL-->>Client: writeAndFlush(response) via pipeline
    Note over EL: Observe ChannelFuture
```

The arrow from virtual thread back to EventLoop is a **callback scheduling** operation, not a synchronous wait. Results can arrive after the client closes the connection, so the callback must check state at write time.

## 4. Creating and using virtual threads in Java 21+

Virtual threads are a Java API, not a Netty-specific feature. Two common ways:

### 4.1. Starting a virtual thread for a small task

```java
Thread task = Thread.startVirtualThread(() -> {
    String result = blockingService.load("item-42");
    System.out.println(result);
});
```

`Thread.startVirtualThread(...)` creates and starts a virtual thread. This snippet only demonstrates the API; in Netty, calling `System.out.println` on the hot path, leaving task count unbounded, or omitting exception handling is not production architecture.

### 4.2. Using an ExecutorService with one virtual thread per task

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService businessTasks =
        Executors.newVirtualThreadPerTaskExecutor();

businessTasks.execute(() -> {
    // Can run carefully chosen blocking JDBC/SDK calls.
    processBusinessRequest();
});
```

This executor creates a new virtual thread for each admitted task. Unlike `Executors.newFixedThreadPool(n)`, there is **no worker-count cap parameter** on `newVirtualThreadPerTaskExecutor()`. Thus, if 100,000 requests arrive simultaneously and you blindly call `execute(...)`, the app spawns 100,000 tasks and can overwhelm databases, connection pools, memory, or downstream services.

**Never use virtual thread count as a load-limiting mechanism.** Bound task admission with semaphores, bounded queues, credits, rate limiters, max in-flight limits, or rejection policies.

### 4.3. Executor lifecycle

Create the executor at the application/service lifecycle and share it across Channels. On shutdown:

1. Stop accepting new requests.
2. Enforce a deadline to drain/cancel remaining tasks.
3. Close Channels cleanly per protocol.
4. Shut down executors and downstream resources.

On Java 21+, `ExecutorService.close()` can **wait for running tasks to finish**. Never call `close()` or `awaitTermination()` directly on the EventLoop. Shutdown/waiting must be orchestrated by the application lifecycle thread.

## 5. Why not replace Netty's EventLoop with virtual threads?

Netty's `EventLoop` coordinates socket readiness, event dispatch, handler pipelines, and schedulers within a cohesive model. A virtual thread is a **task execution unit** in Java's API; the two solve different problems.

Avoid these flawed lines of reasoning:

- "Virtual threads are lightweight, so calling `Thread.sleep(...)` in `channelRead0()` is fine." Callbacks still run on **the current EventLoop**, not magically on a virtual thread.
- "Just swap the entire `EventLoopGroup` to `Thread.ofVirtual()`." That does not turn a pipeline into task-per-request and can violate transport lifecycle/thread assumptions. Do not swap Netty's EventLoop implementations arbitrarily.
- "With virtual threads, `ChannelFuture` is unnecessary." Netty writes remain asynchronous; write futures and peer receipt/ACK remain separate concerns.
- "Spawning a virtual thread for every inbound `ByteBuf` is always optimal." Consider framing, message sizes, quotas, ordering, flow control, and task scheduling costs.

You can configure a Netty handler to dispatch via a separate `EventExecutorGroup`, though `ctx.executor()` may then **not be the Channel I/O EventLoop**. A virtual thread executor for business tasks and `DefaultEventExecutorGroup` for handler callbacks are distinct patterns; understand execution contexts before combining them.

## 6. Designing a bounded TCP request/response flow

Let us build an example:

- Server receives single-line text requests, e.g., `LOOKUP item-42\n`.
- Decoder limits each request to at most 4 KiB.
- A `BlockingBusinessService` may run synchronous JDBC/HTTP.
- Each Channel processes at most **one pending request** in this example.
- Service-wide, at most 64 concurrent business tasks are allowed.
- Results return to the EventLoop and are written via `StringEncoder`.
- If busy, return `BUSY\n`; if the Channel already closed, discard the result.
- Only when the write future succeeds does the Channel accept the next request.

**This is a single-flight policy for a simple TCP protocol.** HTTP/2, WebSocket, and pipelined protocols need dedicated quota mechanisms tailored to control frames/streams and request IDs.

### 6.1. Initializing server-level resources

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;

// Initialized once at server startup.
ExecutorService virtualTasks =
        Executors.newVirtualThreadPerTaskExecutor();

Semaphore businessSlots = new Semaphore(64, true);

// Shared service; must be thread-safe or have an explicit concurrency contract.
BlockingBusinessService service = new DatabaseLookupService();

// On shutdown: stop accepting requests then shut down executor with deadline.
// Never await or close executor directly inside Netty EventLoop.
```

`Semaphore(64, true)` caps **running/admitted business tasks**. Use `tryAcquire()` before submitting from the EventLoop so you **never block the EventLoop**. The fairness flag only governs waiter ordering when threads block; `tryAcquire()` builds no waiting queue under this policy.

The limit of 64 is illustrative. If the JDBC connection pool holds only 16 connections, admitting 64 tasks leaves 48 tasks waiting on the connection pool. Size concurrency to actual downstream capacity, not to the JVM's ability to spawn virtual threads.

### 6.2. Business interface

```java
interface BlockingBusinessService {
    // Never run this blocking method on the EventLoop.
    String lookup(String key) throws Exception;
}
```

In this example, `DatabaseLookupService` is an application-provided implementation; real queries need timeouts and error handling at the driver/client layer.

### 6.3. Pipeline configuration

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Semaphore;

final class BusinessInitializer extends ChannelInitializer<SocketChannel> {
    private final ExecutorService tasks;
    private final Semaphore slots;
    private final BlockingBusinessService service;

    BusinessInitializer(ExecutorService tasks,
                        Semaphore slots,
                        BlockingBusinessService service) {
        this.tasks = tasks;
        this.slots = slots;
        this.service = service;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();

        // If using TLS, place SslHandler before plaintext decoders.
        p.addLast("frame", new LineBasedFrameDecoder(4096));
        p.addLast("decode", new StringDecoder(StandardCharsets.UTF_8));
        p.addLast("encode", new StringEncoder(StandardCharsets.UTF_8));
        // Each Channel gets a stateful handler instance.
        p.addLast("business", new VirtualThreadBusinessHandler(
                tasks, slots, service));
    }
}
```

`LineBasedFrameDecoder` provides line framing; `StringDecoder` turns `ByteBuf` into immutable `String` before handing off to business logic. `StringEncoder` handles outbound encoding. This example focuses on the execution flow, omitting `ServerBootstrap`, binding, TLS certificates, or DI frameworks.

### 6.4. Handler offloading and returning results to the right Channel

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

final class VirtualThreadBusinessHandler
        extends SimpleChannelInboundHandler<String> {

    private static final int MAX_RESPONSE_UTF8_BYTES = 1024;

    private final ExecutorService virtualTasks;
    private final Semaphore businessSlots;
    private final BlockingBusinessService service;

    // Per-Channel state, accessed only on the EventLoop.
    private boolean requestInFlight;

    VirtualThreadBusinessHandler(
            ExecutorService virtualTasks,
            Semaphore businessSlots,
            BlockingBusinessService service) {
        this.virtualTasks = virtualTasks;
        this.businessSlots = businessSlots;
        this.service = service;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        Channel ch = ctx.channel();

        if (requestInFlight) {
            // Example protocol does not accept request pipelining.
            ch.close();
            return;
        }
        if (!ch.isActive()) {
            return;
        }

        // Never block EventLoop with acquire().
        if (!businessSlots.tryAcquire()) {
            ctx.writeAndFlush("BUSY\n");
            return;
        }

        requestInFlight = true;
        ch.config().setAutoRead(false); // Policy specific to single-flight TCP.

        final String immutableRequest = request.strip();
        try {
            virtualTasks.execute(() -> {
                final String response;

                try {
                    String value = service.lookup(immutableRequest);
                    if (value == null) {
                        response = "ERROR\n";
                    } else {
                        String safe = value.replace('\r', ' ')
                                           .replace('\n', ' ');
                        response = safe.getBytes(StandardCharsets.UTF_8).length
                                <= MAX_RESPONSE_UTF8_BYTES
                                ? "OK " + safe + "\n"
                                : "ERROR_TOO_LARGE\n";
                    }
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    response = "ERROR_INTERRUPTED\n";
                } catch (Exception failure) {
                    // Never leak stack traces or database details to clients.
                    response = "ERROR\n";
                } finally {
                    // Permit bounds concurrency of business tasks.
                    businessSlots.release();
                }

                try {
                    // Return to EventLoop before touching Channel state.
                    ch.eventLoop().execute(() -> {
                        if (!ch.isActive()) {
                            // Late result; avoid writing to closed Channel.
                            return;
                        }
                        if (!ch.isWritable()) {
                            // Example chooses to drop clients with outbound congestion.
                            ch.close();
                            return;
                        }

                        ctx.writeAndFlush(response).addListener(future -> {
                            if (!future.isSuccess()) {
                                ch.close();
                                return;
                            }
                            requestInFlight = false;
                            if (ch.isActive()) {
                                ch.config().setAutoRead(true);
                            }
                        });
                    });
                } catch (RejectedExecutionException eventLoopStopped) {
                    // EventLoop shutting down; response is String so
                    // no separate ByteBuf needs releasing.
                }
            });
        } catch (RejectedExecutionException executorStopped) {
            // Task not accepted: return permit.
            businessSlots.release();
            ctx.writeAndFlush("BUSY\n").addListener(future -> {
                requestInFlight = false;
                if (!future.isSuccess()) {
                    ch.close();
                } else if (ch.isActive()) {
                    ch.config().setAutoRead(true);
                }
            });
        }
    }
}
```

### 6.5. Each decision in the example

**A. Admission decided on EventLoop.** Submit happens only if `businessSlots.tryAcquire()` succeeds. Thousands of virtual threads are never created just to wait on `Semaphore.acquire()`; the system rejects early when downstream is full.

**B. DTO before worker.** `String` is immutable and has no reference counting like `ByteBuf`. Workers may safely hold `immutableRequest` after the inbound callback returns.

**C. Worker handles blocking.** `service.lookup(...)` runs on a virtual thread. If the JDBC driver or SDK supports parkable waiting, the JVM can park/unmount the virtual thread. This does not make DB queries faster, so timeouts and connection pool limits remain necessary.

**D. Permit is always returned.** The `finally` block releases the business quota even if the service throws an exception. If the executor rejects the task before running, the outer `catch` block releases the permit.

**E. Results return to EventLoop.** `requestInFlight` state and re-enabling reads occur on the EventLoop after the write future reports completion. Workers never mutate handler state directly.

**F. Lifecycle and writability checks.** While the worker runs, the client may disconnect. This pattern discards results if the Channel is inactive; when outbound is unwritable, it closes per illustrative policy. Production code can use bounded result queues and `channelWritabilityChanged(...)` instead of closing.

**G. Inbound read control.** `setAutoRead(false)` throttles further socket reads in this single-flight TCP protocol. It **does not retract** already-decoded requests or buffered inbound data; the `requestInFlight` branch handles multiple messages arriving in the same read burst.

**H. Right pipeline write path.** From `BusinessHandler` placed after `StringEncoder`, `ctx.writeAndFlush(String)` traverses backward through the encoder. With TLS, `SslHandler` must sit ahead of plaintext decoders/encoders so outbound data is encrypted.

### 6.6. Important limitations of the example

This code illustrates only the end-to-end path. Before production, add:

- Business task timeouts; if the client disconnects, still bound query duration and cancel when APIs allow.
- Quotas for processed-but-unwritten results, total single-flight Channels, and pending outbound bytes.
- Retry policies, idempotency, error codes, and request ID tracing.
- Write timeouts, overload responses, slow-reading clients, and graceful shutdown.
- Caution when using `setAutoRead(false)`; for TLS/WebSocket/HTTP/2, pausing reads can stall control frames, so do not copy the single-flight pattern verbatim.
- Thread safety of the service and all shared state. Virtual threads do not make shared mutable objects thread-safe automatically.

## 7. Backpressure: virtual threads do not eliminate bottlenecks

A system can spawn tens of thousands of virtual threads waiting on I/O without needing tens of thousands of platform threads. Yet downstream remains bounded: database connections, disk speed, API requests/second, and memory.

If every request is admitted without bound, waiting task counts can still explode.

### 7.1. Distinguishing three types of limits

| Pressure source | Example | Mechanism to use |
|---|---|---|
| **Admission** | 100,000 requests waiting on DB | `tryAcquire()`, bounded queues, rate limits, max in-flight |
| **Business resource** | JDBC pool has only 16 connections | Connection pool limits, timeouts, circuit breakers |
| **Outbound response** | Slow-reading TCP client | `Channel.isWritable()`, `WriteBufferWaterMark`, bounded response buffers, timeouts |

You can place a `Semaphore` per downstream while keeping per-Channel quotas and server-wide quotas. Never treat `Thread.activeCount()` or virtual thread count as the sole metric of system pressure.

### 7.2. Common bug: merely moving the queue

**Flawed model:**

```java
// Spawn unbounded virtual threads, then wait for quota inside each task.
virtualTasks.execute(() -> {
    semaphore.acquire(); // Thousands of VTs can pile up waiting here.
    try {
        callDatabase();
    } finally {
        semaphore.release();
    }
});
```

Aside from the unhandled `InterruptedException` to compile, the deeper issue is **checking quota after submitting**, leaving created tasks unbounded.

**Better suited for a Netty handler:**

```java
if (!semaphore.tryAcquire()) {
    rejectOrPauseProducer();
    return;
}
try {
    virtualTasks.execute(() -> {
        try {
            callDatabase();
        } finally {
            semaphore.release();
        }
    });
} catch (RejectedExecutionException e) {
    semaphore.release();
    rejectOrPauseProducer();
}
```

`rejectOrPauseProducer()` is a hypothetical business helper. The key is **never calling `acquire()` on the EventLoop**. Production code still needs unsent response bounds, timeouts, and thread-interruption handling.

### 7.3. Queued results after workers also need limits

Bounding only running tasks does not stop all backpressure issues. If the EventLoop stalls while virtual threads keep finishing, completion callbacks can pile up in the EventLoop's task queue or application queues.

Therefore:

1. Keep responses small or validate sizes before allocating `ByteBuf`s.
2. Limit in-flight requests per Channel, per user, and service-wide.
3. If responses must wait to write, use queues bounded by both **item count and byte size**.
4. When `Channel.isWritable() == false`, pause or slow inputs; never busy-wait or endlessly reschedule responses.
5. Monitor event-loop lag, callback queues, outbound pending bytes, virtual task counts, and latency.

Virtual threads make **waiting on a thread** cheaper, not the memory of buffered data or the peer's actual receiving capacity.

## 8. ByteBuf and ownership across thread boundaries

### 8.1. Dangerous bug when keeping inbound ByteBuf

`SimpleChannelInboundHandler<ByteBuf>` typically auto-releases inbound buffers when `channelRead0(...)` exits. Passing just the reference to a virtual thread lets the callback access freed memory:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
    virtualTasks.execute(() -> {
        // WRONG: input may already be auto-released.
        consume(input);
    });
}
```

This is a reference-counting bug, completely unrelated to how lightweight virtual threads are.

### 8.2. Recommended approach: build independent business data

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
    if (input.readableBytes() > 4096) {
        ctx.close();
        return;
    }

    byte[] copy = new byte[input.readableBytes()];
    input.getBytes(input.readerIndex(), copy);

    // Build an immutable DTO from copy on EventLoop if parsing is short;
    // or pass copy to worker if parsing is CPU-heavy, with quotas.
    submitBoundedBusinessWork(ctx.channel(), copy);
}
```

The copy belongs to the application, unaffected by inbound `ByteBuf` auto-release. Bound size before allocating to prevent huge payloads.

### 8.3. When retaining the buffer is needed

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
    ByteBuf retained = input.retainedDuplicate();
    if (!businessSlots.tryAcquire()) {
        retained.release();
        return;
    }

    try {
        virtualTasks.execute(() -> {
            try {
                readOnlyProcess(retained);
            } finally {
                retained.release();
                businessSlots.release();
            }
        });
    } catch (RejectedExecutionException e) {
        retained.release();
        businessSlots.release();
    }
}
```

`retainedDuplicate()` keeps a properly reference-counted view, though underlying memory may still be shared. Never read and mutate the same memory concurrently without ownership rules. If async tasks can run long, holding direct buffers for a long time carries cost; copying small DTOs is often more predictable.

**General rule:** a caller may only `release()` a buffer it still owns. Passing a buffer to `ctx.write(...)` transfers ownership to the pipeline. If a result cannot be sent because the Channel closed, the application must release buffers allocated earlier that never entered the pipeline. Allocating response buffers only after confirming `isActive()` on the EventLoop simplifies cleanup paths.

## 9. Late results, timeouts, and cancellation

A virtual thread is not tied to the `Channel` lifecycle unless the application designs that relationship.

```mermaid
sequenceDiagram
    participant Client
    participant EL as Channel EventLoop
    participant VT as Virtual Thread
    participant DB as Database
    Client->>EL: LOOKUP item-42
    EL->>VT: submit
    VT->>DB: Blocking query
    Client-xEL: Disconnect
    Note over EL: channelInactive
    DB-->>VT: Late result arrives
    VT->>EL: Schedule callback
    Note over EL: channel.isActive() == false
    Note over EL: Drop result + cleanup/metric
```

Cases to handle:

- **Client disconnect:** the result has no destination, though submitted work may still be running.
- **Request deadline:** results finishing past the deadline must not be sent as successful responses.
- **Cancellation:** `Future.cancel(true)` can interrupt a virtual thread, yet JDBC/SDKs may not abort immediately. Set timeouts inside downstream libraries.
- **Server shutdown:** stop admission, manage running tasks, avoid blocking-closing executors on the EventLoop.
- **Business side effects:** booking a ticket or charging a payment may have committed before the client disconnected; retries need idempotency keys rather than treating Channel state as proof the transaction never occurred.

### 9.1. Safe deadlines with Channel-scoped state

A request can carry `requestId`, `deadlineNanos`, and `completed`/`cancelled` flags. Flags affecting Channel state should be updated consistently on the EventLoop.

```java
// Pseudocode: runs on Channel EventLoop.
if (!channel.isActive()
        || requestState.cancelled
        || System.nanoTime() > requestState.deadlineNanos) {
    discardLateResult();
    return;
}

writeResponse(result);
```

If deadlines are managed by scheduled tasks, place timers on the EventLoop or synchronize state properly. Never rely solely on `isActive()`: the Channel may remain active while the request has already timed out or been cancelled.

### 9.2. Never wait synchronously on Futures on the EventLoop

```java
// WRONG in channelRead0() / EventLoop callback:
Future<String> future = virtualTasks.submit(() -> service.lookup("item"));
String result = future.get();    // Blocks EventLoop!
ctx.writeAndFlush(result);
```

Running the task on a virtual thread **does not solve blocking** if the EventLoop still calls `get()` to wait. The right way is using completion callbacks, having the virtual thread post results back to the EventLoop, or an asynchronous request state machine.

## 10. CompletableFuture and choosing completion executors

Not every service needs virtual threads. If downstream offers a truly non-blocking API, use it directly.

```java
CompletionStage<String> stage = asyncService.lookup(request);

stage.whenComplete((value, error) -> {
    // Callback may run directly on whichever thread completes the future.
    Channel ch = ctx.channel();
    try {
        ch.eventLoop().execute(() -> {
            if (!ch.isActive()) {
                return;
            }
            String response = error == null
                    ? "OK " + value + "\n"
                    : "ERROR\n";
            ctx.writeAndFlush(response);
        });
    } catch (RejectedExecutionException shuttingDown) {
        // EventLoop no longer accepting tasks; clean up if needed.
    }
});
```

*`asyncService`, `request`, and `ctx` here are hypothetical application components.* The snippet illustrates only callback placement; production requires quotas, response bounds, write error handling, and timeouts.

For blocking business APIs, you can use virtual threads in `CompletableFuture.supplyAsync(..., virtualTasks)`. However, this **only moves the blocking operation to a virtual thread**; calling `join()` afterward on the EventLoop is still a bug.

Key points to remember:

- `whenComplete(...)` does not promise which thread runs the callback.
- `whenCompleteAsync(..., executor)` uses the specified executor; never assume it is the Channel EventLoop unless that exact executor was passed.
- `ctx.executor()` can differ from `channel.eventLoop()` if the handler has an `EventExecutorGroup`.
- When Channel state needs consistency, return callbacks to `channel.eventLoop()` or the single context defined by your architecture.
- When response order matters, never rely solely on future completion order.

## 11. Response ordering and concurrency models

Suppose a Channel receives three consecutive requests:

| Request | Business task duration | Completion order |
|---|---:|---|
| A | 300 ms | Last |
| B | 20 ms | First |
| C | 70 ms | Second |

Three virtual threads can execute in parallel and return results in order **B, C, A**. Scheduling callbacks to the same EventLoop serializes Channel state updates, yet does not restore request order A, B, C.

Three common options:

1. **Single-flight:** at most one active task per Channel as in Section 6; simple and preserves order.
2. **Correlation ID:** each response carries a request ID so the client correlates replies, permitting out-of-order completion.
3. **Ordered emission:** assign sequences on receipt; buffer early results in a bounded map/queue and emit once all prior sequences are ready.

With ordered emission, a stalled request A can pin numerous B/C responses in memory; enforce deadlines and policies when a sequence fails to finish.

In HTTP/2, requests belong to separate **streams**; ordering and flow control are primarily managed per stream/connection. Never force a single global ordering queue across all streams unless the protocol requires it.

## 12. Resource limits and pinning scenarios

### 12.1. Virtual threads can pin or fail to yield their carrier when waiting

Virtual threads perform best when blocking operations allow the JVM to park and unmount from the carrier. However, cases exist where unmounting cannot occur as expected, such as certain native/foreign-function calls or runtime- and library-dependent code paths.

**Differences across JDK versions:**

- On **JDK 21–23**, a virtual thread can pin to its carrier when blocking inside certain `synchronized` blocks, so evaluate with JFR/diagnostics and check libraries involved.
- **JDK 24** introduced *Synchronize Virtual Threads without Pinning* (JEP 491), eliminating monitor-related pinning causes. This **does not remove all pinning causes or all forms of contention**.
- Regardless of JDK version, holding locks for a long time, blocking native I/O, heavy CPU callbacks, or high contention can still bottleneck the system. Never assert that every blocking function yields its carrier.

Older-JDK patterns requiring special care:

```java
synchronized (sharedLock) {
    // Never run long blocking I/O while holding a shared lock.
    remoteSdk.callBlocking();
}
```

Even when the JDK improves unmounting, that code still holds the lock for the entire wait, forcing other tasks to queue on the lock. Narrow lock scope, move I/O out of critical sections, and inspect actual library behavior.

### 12.2. Do not pool virtual threads the old way

Virtual threads are cheap for I/O waits, so the standard model is **one virtual thread per task**; pooling a small set of virtual threads for "reuse" generally brings none of the benefits of pooling platform threads.

However, this does not mean **concurrency needs no bounds**. Use semaphores or resource-aligned quotas to permit only appropriate business concurrency. For instance, 16 JDBC connections, 32 concurrent queries, and 1,000 total in-flight requests are distinct design parameters to measure and specify explicitly.

### 12.3. ThreadLocal and tracing

Virtual threads still support `ThreadLocal`, yet millions/thousands of virtual threads holding large objects in `ThreadLocal` create memory pressure. MDC, security, and tracing contexts **do not automatically** propagate cleanly between EventLoop and virtual threads across every library.

Pass an immutable, explicit context:

```java
record RequestContext(
        String requestId,
        String principalId,
        long deadlineNanos
) {}
```

When using logging MDC inside a virtual task, restore/clear context in `finally`. Never copy tokens, private keys, or sensitive data into logs, and never rely on a stale EventLoop `ThreadLocal` as proof of request identity.

`record` is modern Java syntax compatible with Java 21+ used in this lesson. If a module runs on an older JDK, use an equivalent immutable class—and standard Java 21 virtual thread APIs would not be directly available either.

## 13. Virtual threads and Netty protocols

### 13.1. TCP

TCP is a byte stream. Even when business tasks run in virtual threads, the application must still use decoders/framing (`LineBasedFrameDecoder`, `LengthFieldBasedFrameDecoder`, etc.) to define request boundaries. Never equate the number of `writeAndFlush()` calls with received TCP packets or messages.

### 13.2. TLS

`SslHandler` performs TLS handshakes/encryption/decryption in the pipeline. Virtual threads do not replace `SslHandler`, nor do they verify certificates automatically. Before sending responses, ensure outbound passes properly through TLS.

Never push a TLS handshake into a virtual task and block `handshakeFuture().sync()` on the EventLoop. Use Netty's events/futures asynchronously.

### 13.3. WebSocket

Application data is wrapped in `TextWebSocketFrame`/`BinaryWebSocketFrame`; responses generated by workers must be sent as proper frame objects. Preserve WebSocket Ping/Pong/Close and control frames per specification. Turning off `AUTO_READ` because of a slow business task can delay receiving control frames; typically you want message-level in-flight quotas while letting the pipeline continue processing control frames.

### 13.4. HTTP/1.1 and HTTP/2

For HTTP/1.1, handle keep-alive, request pipelining, and response ordering. For HTTP/2, one Channel holds many streams; virtual tasks can attach per stream, yet must return results to **the exact stream context**. HTTP/2 flow control can stall a single stream even while the parent Channel remains writable.

### 13.5. UDP

UDP uses datagrams and lacks a TCP connection lifecycle like `SocketChannel`. When offloading a `DatagramPacket`, copy or retain data with clear ownership and save the `sender()` address to reply to the source. Virtual threads provide neither delivery guarantees nor ordering for UDP.

## 14. Performance observability: what to measure?

Replacing platform workers with virtual threads can improve thread efficiency and throughput in I/O-wait-heavy workloads, yet if the database is the bottleneck, spawning more tasks will not increase throughput.

Metrics to monitor:

| Metric | What it reveals |
|---|---|
| `event_loop_lag_ms` | Whether EventLoops are blocked/busy |
| `business_tasks_in_flight` | Admitted business tasks not yet completed |
| `business_rejected_total` | Admissions rejected due to overload |
| `business_wait_ms` / `business_exec_ms` | Time waiting on quotas/connection pools vs. executing business logic |
| `database_pool_active` / `database_pool_pending` | Whether downstream actually has spare capacity |
| `virtual_thread_count` (via proper tools/JFR) | Active virtual tasks; never use as sole quota |
| `jdk.VirtualThreadPinned` / JFR events when supported | Pinning signals to investigate per JDK version |
| `channel_unwritable_ms` | Slow client reads or outbound queue congestion |
| `late_results_dropped` | Responses arriving after Channel close/timeout |
| `write_failures_total` | Response write failures through pipeline |
| `direct_memory_used` / GC | Memory pressure from buffers/responses/tasks |

When benchmarking, compare under **identical workloads and downstream limits**:

- Bounded platform worker pool.
- Virtual-thread-per-task + bounded admission.
- Truly non-blocking async database/HTTP client (if available).

Measure throughput, p50/p95/p99 latency, CPU, memory, tail latency under slow downstream, error/rejection rates, and recovery behavior. Never measure only "how many threads can be created."

## 15. Testing with EmbeddedChannel

`EmbeddedChannel` is great for testing **the asynchronous path from completion back to the outbound pipeline**, though `EmbeddedChannel` does not simulate virtual-thread carrier/parking costs or real sockets. Test handler logic with controllable futures, then run integration/load tests with a virtual executor and simulated blocking downstream.

### 15.1. Minimal handler to test EventLoop completion

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;
import java.util.function.Function;

final class CompletionBridgeHandler
        extends SimpleChannelInboundHandler<String> {
    private final Function<String, CompletionStage<String>> service;

    CompletionBridgeHandler(
            Function<String, CompletionStage<String>> service) {
        this.service = service;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        Channel ch = ctx.channel();

        service.apply(request).whenComplete((value, error) -> {
            try {
                ch.eventLoop().execute(() -> {
                    if (!ch.isActive()) {
                        return;
                    }
                    String reply = error == null
                            ? value + "\n" : "ERROR\n";
                    ctx.writeAndFlush(reply);
                });
            } catch (RejectedExecutionException shuttingDown) {
                // EventLoop no longer accepting callbacks.
            }
        });
    }
}
```

This helper is **solely for testing the callback flow**, omitting admission control, response caps, ordering, and timeouts shown in Section 6's handler.

### 15.2. Verifying nothing is sent before business completion

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;

import static org.junit.jupiter.api.Assertions.*;

class CompletionBridgeHandlerTest {
    @Test
    void writesAfterCompletion() {
        CompletableFuture<String> pending = new CompletableFuture<>();

        EmbeddedChannel channel = new EmbeddedChannel(
                new StringEncoder(StandardCharsets.UTF_8),
                new CompletionBridgeHandler(req -> pending));

        try {
            channel.writeInbound("ping");
            assertNull(channel.readOutbound());

            pending.complete("pong");
            channel.runPendingTasks();

            ByteBuf output = channel.readOutbound();
            assertNotNull(output);
            try {
                assertEquals("pong\n",
                        output.toString(StandardCharsets.UTF_8));
            } finally {
                output.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

The test confirms the response appears only after completion and traverses `StringEncoder` into an outbound `ByteBuf`. `readOutbound()` transfers ownership to the test; the received object must be released. With real worker pools, add bounded test synchronization with timeouts; never rely on arbitrary `Thread.sleep` hoping a task has finished.

### 15.3. Operational test matrix

| Scenario | Expected outcome |
|---|---|
| Short business task | Response returns to right Channel; EventLoop never waits synchronously |
| Blocking 500 ms service | Other Channels on the same EventLoop keep making I/O progress |
| All 64 permits occupied | New tasks rejected/throttled per policy; no unbounded virtual threads created |
| Executor shuts down during submit | Permit returned, Channel state handled |
| Client disconnects before completion | No write to closed Channel, no leaked response buffer |
| Request times out while business finishes later | Late result discarded, no duplicate response emitted |
| Worker throws exception | Normalized error sent, internal exception not exposed |
| Inbound `ByteBuf` auto-release | Copy or proper `retain`/`release` on every path |
| Multiple requests complete out of order | Ordering or correlation ID matches policy |
| Slow-reading client | `isWritable` and bounded queues provide real backpressure |
| JDBC pool smaller than concurrency limit | Pending connections measured; quotas and timeouts tuned |
| Different JDK versions | Pinning/monitor behavior and latency observed via JFR where supported |
| TLS / WebSocket / HTTP/2 | Responses pass through proper encoders/streams and TLS |
| Graceful shutdown | Never block EventLoop closing executor; zero missed cleanup |

### 15.4. What must load testing prove?

A meaningful benchmark must prove that **Netty's EventLoop remains responsive** while thousands of business tasks wait on I/O, that admitted work is bounded, and that deadlines, error rates, tail latency, and memory remain within budget.

If p99 rises, break it down into: admission wait, JDBC connection pool wait, query latency, EventLoop callback delay, outbound writability, and write duration. Seeing few carrier threads busy is not enough to conclude the architecture is healthy.

## 16. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling synchronous JDBC right inside `channelRead0` | Blocks EventLoop and other Channels | Offload to VT or async API |
| Spawning virtual thread then calling `future.get()` on EventLoop | EventLoop still blocks | Completion callback scheduled back to EventLoop |
| Spawning unbounded VTs then calling `Semaphore.acquire()` | Huge VT/task backlog, memory pressure | `tryAcquire()` before submit, reject when quota full |
| Assuming VTs replace `WriteBufferWaterMark` | Slow clients still bloat outbound pending | Manage writability, bounded queues, timeouts |
| Sharing one global `Channel` variable across requests | Responses go to wrong client | Keep request's Channel/stream context |
| Swapping I/O `EventLoopGroup` for VTs arbitrarily | Breaks event-driven model and thread semantics | Keep Netty I/O EventLoop; use VTs for business work |
| Using `ByteBuf` after auto-release | `IllegalReferenceCountException` | Copy DTO or `retain`/`release` |
| Sending responses in completion order when receive order is required | Mismatched responses | Single-flight, IDs, or ordered emission |
| Skipping timeout/lifecycle checks when worker finishes | Sends late or duplicate results | Request state, deadlines, cancellation |
| Writing raw `ByteBuf` on WebSocket/HTTP/2 | Framing/protocol corruption | Write proper frame/stream objects |
| Sharing mutable service without synchronization | Races and data corruption | Design service thread-safe/isolated |
| Storing large `ThreadLocal`s across massive VT counts | High memory, wrong context | Pass immutable request context, clean up |
| Ignoring pinning/native blocking during benchmarks | Carrier stalls / low throughput on certain runtimes | Monitor JFR and per-JDK behavior |
| Closing `ExecutorService` on EventLoop | Can pin I/O thread waiting for tasks to finish | Coordinate shutdown in application lifecycle |

## 17. Design exercise

**Scenario:** a Netty server serves 30,000 IoT devices connected over TCP/TLS. Each device sends lookup or status-update commands, some calling synchronous JDBC (typically 20 ms, occasionally 1 second). The service has a pool of 24 database connections and must ensure TLS heartbeats for other devices are never delayed. Some clients stream rapidly while others disconnect mid-request.

Complete the following:

1. Draw the flow from `SslHandler`, framing/decoder, handler, admission quota, and virtual-thread executor to the database, and the response path back to the EventLoop.
2. Choose the concurrent business task cap considering the 24-connection pool. Specify behavior when quota is exhausted: `BUSY`, bounded delay, or close.
3. Identify which work runs on the EventLoop versus virtual threads, and why.
4. Design request IDs, immutable DTOs, and deadlines; specify who owns every `ByteBuf`.
5. Define policies when clients disconnect, workers finish past deadline, or executors shut down; prevent sending a second response.
6. If multiple requests per Channel are needed, choose correlation IDs or ordered emission and explain memory bounds.
7. Design an HTTP/2 or WebSocket adaptation, accounting for control frames and flow control.
8. Write an `EmbeddedChannel` test proving callbacks write only after completion and responses traverse encoders.
9. Propose a benchmark comparing platform workers, virtual threads, and async clients; measure JFR/pinning, event-loop lag, DB pool wait, p99, and rejections.

**Pass criteria:** zero blocking waits on EventLoop, zero unbounded tasks/queues, replies reach the right Channel/stream, no `ByteBuf` used after release, request timeouts and disconnects handled, and resources shut down per lifecycle.

## 18. Conclusion and takeaways

- **Virtual threads** fit business tasks with heavy blocking I/O waits on Java 21+; they do not boost CPU power or database capacity.
- **Netty EventLoop** retains its role for I/O and per-Channel state; never synchronously await virtual thread tasks inside EventLoop callbacks.
- **Bounded admission before submitting** determines whether the system controls overload. `newVirtualThreadPerTaskExecutor()` imposes no task count limit itself.
- **Return results to the right context** via `channel.eventLoop().execute(...)` when per-Channel state must be serialized; always verify lifecycle/deadlines before writing.
- **`ByteBuf` ownership** must be explicit across callback and thread boundaries, especially under `SimpleChannelInboundHandler` auto-release.
- **Backpressure** must be controlled on input, downstream, and outbound Channel; virtual threads do not eliminate `WriteBufferWaterMark` or application queues.
- **JDK/runtime and libraries govern parking/pinning behavior**; measure on your target version with JFR and realistic workloads.
- `ChannelFuture` completion reflects only Netty's write outcome, not proof that the peer processed the business action.

### References

- [JEP 444 — Virtual Threads (Java 21)](https://openjdk.org/jeps/444)
- [JEP 491 — Synchronize Virtual Threads without Pinning (Java 24)](https://openjdk.org/jeps/491)
- [Oracle Java 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [Java SE 21 — Executors.newVirtualThreadPerTaskExecutor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html#newVirtualThreadPerTaskExecutor())
- [Netty 4.1 — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html)
- [Netty 4.1 — ChannelHandlerContext](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html)
- [Netty 4.1 — EventLoop](https://netty.io/4.1/api/io/netty/channel/EventLoop.html)
- [Netty 4.1 — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html)
- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)

# Context-Switch Costs, System Calls, and Optimization Potential

> **Chapter:** Transport  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients/servers with Netty using EventLoop, Channel, pipelines, codecs, and TCP/UDP transports; managing ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel testing, and avoiding EventLoop blocking.

A Netty server can accept tens of thousands of connections yet still crawl when sending tiny replies, flushing incessantly, running blocking business logic on the EventLoop, or bouncing work back and forth across too many threads. To optimize properly, you must distinguish two costs often lumped together that **are not the same**: **system calls (syscalls)** and **execution context switches**.

This lesson moves from operating system mechanisms to Netty's transport layer, clarifying what actually causes overhead, how to observe it, and optimization techniques verifiable with data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **user-mode to kernel-mode transition** during a syscall from a **thread/task context switch** performed by the OS scheduler.
2. Explain why blocking sockets, Java NIO `Selector`, and Netty `EventLoop` exhibit different thread usage characteristics.
3. Identify syscalls commonly appearing on the TCP I/O path: `accept`, `read/recv`, `write/send`, `epoll_wait`, or equivalent poll mechanisms.
4. Understand why a single `ctx.writeAndFlush()` call **does not strictly correspond to one syscall or one TCP packet**.
5. Apply conditional optimizations: reducing blocking, batching writes/flushes, throttling producers, managing buffers, and evaluating native transports and file transfers.
6. Write a Netty server demonstrating **write batching followed by flush per read batch**, along with `EmbeddedChannel` tests.
7. Design measurements to evaluate throughput, p95/p99 latency, CPU, context switch counts, syscalls, memory, and backlog without drawing conclusions from a single metric.

## 2. Path of a Network Request

Suppose a TCP client sends `PING\n` and the server replies `PONG\n`. At a high level:

```mermaid
flowchart TD
    A["Client sends TCP bytes"] --> B["Server kernel receive buffer"]
    B --> C["Kernel signals I/O ready"]
    C --> D["Netty EventLoop handles readiness"]
    D --> E["Transport reads bytes into ByteBuf"]
    E --> F["Pipeline: frame decoder → business handler"]
    F --> G["Pipeline: encoder → outbound buffer"]
    G --> H["Transport attempts write to kernel"]
    H --> I["Kernel send buffer → network → client"]
```

These arrows represent **logical stages**; several run on the same thread, may repeat multiple times, and have queues in between. You cannot look at the diagram and conclude each arrow is one syscall or one context switch.

Two critical boundaries:

- **User space ↔ kernel space:** the JVM/Netty asks the kernel to read/write sockets or wait for I/O through platform APIs and syscalls.
- **Thread A ↔ thread B:** the CPU scheduler pauses one thread and resumes another, due to waiting, quantum expiration, priority, or contention.

One request may trigger multiple syscalls **without switching CPU context to another thread**. Conversely, a thread may be context-switched between two computations **without making any network syscall**.

## 3. How Does a Mode Switch Differ from a Context Switch?

### 3.1. System calls and execution mode transitions

A **system call** is how a process requests kernel functionality, such as socket operations. On modern systems, invoking a syscall typically involves transitioning from **user mode** to **kernel mode**, executing kernel work, and returning to user mode. This incurs kernel entry/exit overhead, argument validation, socket state updates, buffer operations, synchronization, and other mechanisms.

**Transitioning user mode → kernel mode does not necessarily mean switching threads.** The thread calling `send` can keep running on the same CPU once the syscall returns. Only when it blocks, wakes up, or gets preempted might a scheduler context switch occur.

Example:

```text
Netty Thread A in user mode
    │ calls write(...) → kernel mode
    ├─ kernel accepts n bytes into send buffer
    └─ syscall returns → user mode, still Thread A
```

In a non-blocking socket write path, if the kernel cannot temporarily accept more bytes, the write may return "would block" without waiting long. Netty holds the remaining unwritten bytes and retries when writable readiness permits.

### 3.2. Thread context switch

A scheduling **context switch** occurs when the CPU switches to running another thread/task. The operating system must save/restore required state; cache/TLB effects, CPU affinity, lock contention, and scheduler overhead can also contribute to cost.

Common causes include:

- Thread blocking on socket reads, locks, condition waits, or I/O.
- Time slice expiring or a higher-priority thread being scheduled.
- Many threads competing for CPU or waking up too frequently.
- Application offloading work to another pool and waiting for results or coordinating across queues.

**Not every context switch is caused by a syscall**, and fewer context switches do not guarantee better performance: a program can "reduce" context switches by busy-spinning and wasting CPU.

### 3.3. Comparison table

| Aspect | Syscall / user–kernel transition | Thread context switch |
| --- | --- | --- |
| What happens? | Thread asks kernel to perform an operation | CPU pauses one thread and runs another |
| Does thread change? | Not necessarily | Yes |
| Examples | `recv`, `send`, `epoll_wait` | Thread blocking, preemption, CPU contention |
| Primary costs | Kernel entry/exit, validation and I/O ops, copies, bookkeeping | Scheduler, saving/restoring state, cache locality loss, contention |
| Can they happen together? | Yes; blocking syscalls often cause thread sleep/rescheduling | Can happen independently of socket calls |
| How to reduce in Netty | Batch I/O operations sensibly; use suitable buffers/transports | Avoid blocking EventLoop, bound pools, avoid unnecessary thread handoffs |
| How to measure | Track syscalls and I/O time | Track voluntary/involuntary context switches, runnable/blocked time |

> There is no fixed constant such as "a context switch always takes X microseconds." Latency depends on CPU, kernel, load, caches, mitigation features, NUMA topology, and switch type. A benchmark on a different machine cannot substitute for measuring in your application's environment.

## 4. Three Ways to Organize Threads Serving Connections

### 4.1. Blocking I/O: simple to understand, costly at high connection counts

A simple blocking server can dedicate one thread per socket and wait on `InputStream.read(...)`:

```java
while (true) {
    int n = input.read(buffer); // May block until data or EOF arrives.
    if (n == -1) {
        break;
    }
    handleBytes(buffer, n);
}
```

The advantage is sequential, easy-to-write control flow. At large connection counts, many blocked threads strain stack memory, scheduling, kernel structures, and wakeups. However, **blocking I/O is not inherently inferior in all scenarios**: with few connections, heavy CPU/DB work, or virtual threads on appropriate Java versions, the trade-offs differ. Measure under realistic workloads.

### 4.2. Java NIO Selector: one thread monitors many sockets

`Selector` monitors many non-blocking channels. Reactor-style loop:

```java
while (running) {
    selector.select();               // Wait for readiness.
    for (SelectionKey key : selector.selectedKeys()) {
        if (key.isReadable()) {
            // Non-blocking SocketChannel.read(...).
        }
        if (key.isWritable()) {
            // Continue writing pending data.
        }
    }
    selector.selectedKeys().clear();  // Illustrative skeleton; real code removes each key.
}
```

This is **pseudocode**, omitting registration, error handling, accept, key validity checks, and buffering. One thread can wait on many sockets instead of keeping a dedicated blocking thread per socket.

On Linux, mechanisms like `epoll` wait for ready events; macOS/BSD have `kqueue`. Libraries like Netty organize polling, I/O, and pipelines to spare developers manual boilerplate.

### 4.3. Netty EventLoop: multiplexing many Channels

`Netty EventLoopGroup` manages EventLoops. In Netty 4.x on NIO/epoll/kqueue, typically:

- The server channel listens for connections; child `SocketChannel`s are registered with worker EventLoops.
- One worker EventLoop can manage many Channels.
- The EventLoop handles readiness and Channel tasks; when needed, it invokes non-blocking reads/writes on the transport.
- Handler callbacks must not block long, because other Channels on the same EventLoop slow down too.
- `ChannelFuture` signals completion of an asynchronous Netty operation; the existence of a future does not turn a readiness-based transport into Proactor.

```text
Worker EventLoop #1 (one thread)
    Channel A: read socket → decode → handle → queue response
    Channel B: handle write readiness
    Channel C: run scheduled task
    Channel A: attempt writing pending bytes
    ...

Worker EventLoop #2
    Channel D, E, F, ...
```

An EventLoop **does not eliminate syscalls**. It enables thread sharing and I/O coordination, typically reducing thread-per-connection demand and blocking waits across many threads. Actual effectiveness depends on transport, data flow, business logic, and message size.

## 5. System Calls Related to the TCP Path

The list below describes common calls, especially on Linux. Netty applications do not invoke all syscall names directly from Java; the JDK/native transport uses platform-appropriate APIs and execution paths.

| Operation | Meaning | Example in Netty |
| --- | --- | --- |
| `socket`, `bind`, `listen` | Create and prepare server socket | Starting `ServerBootstrap` |
| `accept` / `accept4` | Accept new connection | Accept event on server channel |
| `epoll_ctl` / `kevent` / NIO registration | Monitor/update event interests | Registering Channel; toggling write interest |
| `epoll_wait` / `kevent` / select | Wait for/collect readiness | EventLoop polling |
| `read`, `recv`, `recvmsg` | Read bytes from socket into buffer | Transport reads data before firing `channelRead` |
| `write`, `send`, `writev`, `sendmsg` | Transfer bytes to socket/kernel | Transport executes write/flush |
| `sendfile` (when supported) | Transfer file data to socket via kernel path | `FileRegion` / `DefaultFileRegion` where applicable |
| `close`, `shutdown` | Close connection/resources | `channel.close()`, EventLoop group shutdown |

How each Netty API maps to syscalls can differ across NIO, epoll, kqueue, platforms, and versions. You cannot take the count of `ctx.write(...)` calls and treat it as the count of `send` syscalls.

### 5.1. Partial write does not mean an error

A non-blocking TCP socket may accept only **part** of a buffer due to kernel send buffer or I/O limits. If 16 KiB must be written and the transport pushes only 4 KiB, Netty retains the remaining 12 KiB pending to continue at an appropriate time.

Application rules:

- Do not call `writeAndFlush` again for **the same message** just because the transport hasn't finished sending it; Netty manages pending writes once it holds ownership.
- Monitor `ChannelFuture` to track Netty operation completion/failure.
- Do not conclude a succeeded future means the receiver read or processed it. Business confirmation requires a protocol-level ACK/response.

### 5.2. "Bytes available to read" differs from "message arrived"

`channelRead` can receive bytes in any TCP fragmentation or coalescing pattern. Never assume each `recv` or `channelRead` is one request. `LineBasedFrameDecoder`, `LengthFieldBasedFrameDecoder`, or stateful codecs must turn the byte stream into complete messages before business handlers run.

### 5.3. Do not keep `OP_WRITE` enabled unconditionally

Sockets are usually writable whenever the send buffer has room. Leaving write-readiness enabled when no pending data exists can cause readiness-based event loops to wake continuously and spin hot. Netty's transport manages write interest internally within the Channel's write machinery; normal application code just uses Netty APIs without touching `SelectionKey` directly.

## 6. What Actually Costs Time on the Send/Receive Path?

The cost of a network request is not just syscalls or the scheduler:

```text
Total time observed by client
≈ network time + kernel queue + Netty queue
  + CPU/EventLoop wait + decode/encode + business logic
  + dependent service wait + response time
```

This is a **component-wise breakdown**, not a sum of strictly independent quantities: phases can overlap, and waits can nest.

| Cost source | Mechanism | Signals to look for |
| --- | --- | --- |
| High syscall rate | Many tiny messages, flushing too frequently | Higher kernel CPU; many send/write ops |
| Heavy thread scheduling | Blocking I/O, poor offloading, contention | Rising context switches; fluctuating tail latency |
| Data copies | Between heap/direct buffers, encoders, TLS, or kernel | CPU/memory bandwidth, rising allocations |
| Allocation and GC | Creating too many buffers/objects, holding messages long | GC pauses, heap pressure, direct memory growth |
| Lock and queue contention | Producers/consumers across pools, excessive synchronization | CPU contention, high queue time |
| Outbound overload | Slow-reading peer, fast producer | `isWritable()` false, pending bytes growing |
| Heavy decoders | Large parses, compression/decompression, complex formats | EventLoop latency, handler CPU |
| Network/peer | RTT, packet loss, small TCP window, slow receiver | Retransmits, Send-Q/Recv-Q, low throughput |

Optimization should target **measured bottlenecks**. For instance, saving a few syscalls helps little if 90% of time is spent waiting on a database.

## 7. Optimization One: Keep the EventLoop Unblocked

This is usually more impactful than micro-optimizations. Handlers must not call `Thread.sleep()`, synchronous database queries, blocking file I/O, or `future.sync()` on the EventLoop itself.

If an EventLoop serves 2,000 Channels, even a single handler blocking for 100 ms can stall many Channels for 100 ms or more depending on queues/load. Adding EventLoop threads to mask blocking increases threads and contention without fixing the root cause.

Order of solutions:

1. Prefer asynchronous I/O clients for databases/HTTP/services when appropriate.
2. Use a dedicated **bounded** executor for blocking work, with caps on both tasks and queue depth.
3. For Channel-tied state, route results back via `ctx.executor().execute(...)` when EventLoop confinement must be preserved.
4. Handle `ByteBuf` safely: copy to independent data or use controlled `retain()/release()` when crossing threads.
5. Measure executor/queue wait times and enforce timeouts; never create unbounded queues.

Conceptual example (variables and services provided by the app):

```java
CompletableFuture
    .supplyAsync(() -> blockingService.process(request), businessExecutor)
    .whenComplete((response, failure) ->
        ctx.executor().execute(() -> {
            if (!ctx.channel().isActive()) {
                return;
            }

            if (failure != null) {
                ctx.close();
            } else {
                ctx.writeAndFlush(response);
            }
        })
    );
```

This snippet only illustrates **coordination flow**. You must bound queues, preserve ordering if required by the protocol, and handle executor rejection. Offloading also has costs: queues, wakeups, synchronization, and potentially more context switches. Offload only when it produces a net benefit.

## 8. Optimization Two: Batching `write` and `flush` Sensibly

### 8.1. Why flushing every single message can be expensive

`ctx.write(msg)` passes a message through the outbound pipeline and stages it; `ctx.flush()` asks the transport to push pending data out. `ctx.writeAndFlush(msg)` combines both.

Calling `writeAndFlush` for every tiny message can generate heavy outbound activity and repeated write attempts under high load. However:

- One `writeAndFlush` **does not guarantee** one syscall.
- Multiple `writeAndFlush` calls do not guarantee producing that exact number of TCP packets.
- Netty, the kernel, the TCP stack, writability, and encoders all affect how data coalesces.
- Over-batching increases **wait time before transmission** and memory demand.

A balanced approach batches messages and flushes at clear boundaries, such as `channelReadComplete` or byte/time thresholds.

### 8.2. Comparison timeline

```text
Approach A: flush every response
  read msg1 → writeAndFlush(response1)
  read msg2 → writeAndFlush(response2)
  read msg3 → writeAndFlush(response3)

Approach B: batch responses per read burst
  read msg1 → write(response1)
  read msg2 → write(response2)
  read msg3 → write(response3)
  channelReadComplete → flush()
```

Approach B can reduce flush invocations and let the transport leverage batched writes, yet is not always superior: for ultra-latency-sensitive request/response traffic, waiting until the end of a burst can raise latency. Measure p95/p99 alongside throughput, not merely flush counts.

### 8.3. Netty can coalesce multiple ByteBufs on write

Depending on transport and buffer type, Netty can use **gathering writes** (e.g., `writev`/vectored I/O) to pass multiple memory regions in one kernel call. This optimizes **the byte-write path**, not message semantics. Expect results only after measuring with your specific workload and transport.

### 8.4. TCP server example: batching writes per read burst

The example below uses Netty 4.x, Java, and a UTF-8 line protocol ending with `\n`. The server replies `ACK: <line>\n`. `ReplyHandler` calls `write` per line and `flush` in `channelReadComplete`.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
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

import java.nio.charset.StandardCharsets;

public final class BatchedFlushServer {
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
                            .addLast("frame", new LineBasedFrameDecoder(8192))
                            .addLast("decoder",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encoder",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("reply", new ReplyHandler());
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Listening on port 9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    public static final class ReplyHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            // Send response through StringEncoder without requesting immediate flush.
            ctx.write("ACK: " + line + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void channelReadComplete(ChannelHandlerContext ctx) {
            // Single flush for responses queued during this read burst.
            ctx.flush();
            ctx.fireChannelReadComplete();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Example error handling: close Channel and cancel pending writes if appropriate.
            cause.printStackTrace();
            ctx.close();
        }
    }
}
```

**Explaining key choices:**

- `LineBasedFrameDecoder` buffers partial lines and splits messages on newlines; it also caps frames at 8192 bytes.
- `StringDecoder` turns payloads into `String`; `StringEncoder` turns responses into UTF-8 bytes.
- `StringEncoder` must precede `ReplyHandler` because `ctx.write(...)` begins searching for outbound handlers **backward from the current context**.
- `channelReadComplete` marks the end of **the current inbound read batch**, not "the client finished sending forever" and not a network ACK. `CLOSE_ON_FAILURE` closes the Channel if a write fails after flushing.
- `bind().sync()` and `closeFuture().sync()` run on `main`; this code does not call `sync()` inside EventLoop callbacks.
- If the app processes requests in async tasks and results arrive **after `channelReadComplete`**, you cannot wait for the next read event to flush: when async results complete, trigger an explicit flush or a clear flush scheduler.
- If sending unsolicited push/stream data without inbound reads, you must also flush via timers, batch sizes, or suitable logic. Never leave messages waiting indefinitely.

In the demo server, logging at `main` suffices; avoid synchronous per-message logging inside EventLoop callbacks during performance tests.

### 8.5. Testing codec path and batched flush

Use `EmbeddedChannel` to verify handler/pipeline logic without opening TCP sockets:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class BatchedFlushServerTest {
    @Test
    void repliesForTwoLinesInOneReadBatch() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(8192),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new BatchedFlushServer.ReplyHandler()
        );

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "ping\nhello\n", StandardCharsets.UTF_8));

            ByteBuf first = ch.readOutbound();
            ByteBuf second = ch.readOutbound();

            try {
                assertNotNull(first);
                assertNotNull(second);
                assertEquals("ACK: ping\n",
                    first.toString(StandardCharsets.UTF_8));
                assertEquals("ACK: hello\n",
                    second.toString(StandardCharsets.UTF_8));
            } finally {
                if (first != null) {
                    first.release();
                }
                if (second != null) {
                    second.release();
                }
            }

            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

`EmbeddedChannel` verifies that the decoder splits two lines and the handler emits two replies properly after the read batch. It **does not verify** how many syscalls a real transport made, whether `writev` was used, or how many TCP packets the client received. Those require testing with a real TCP server/client and OS tools.

## 9. Optimization Three: ByteBuf Allocation and Copying

Netty's `ByteBuf` is a binary buffer with key characteristics: read/write indices, optional direct memory, pooling, and **reference counting**.

### 9.1. Heap buffers and direct buffers

- **Heap ByteBuf** stores data inside the Java heap, close to JVM objects and managed by GC.
- **Direct ByteBuf** uses off-heap memory; on certain I/O paths it can avoid copying between Java heap and native-I/O-friendly memory regions.
- **Pooled ByteBuf** reuses memory chunks, reducing allocations/frees under heavy load, at the cost of strict lifecycle management and potentially keeping memory pre-reserved.

Direct/pooling **is not automatically faster** for every message. Costs exist in access, conversion, tiny payloads, memory fragmentation, GC, or native memory pressure; effectiveness also depends on transport and codecs.

### 9.2. Ownership and reference counts

Some Netty decoders/handlers release buffers by contract once a message is consumed. When writing custom handlers:

| Situation | Handling |
| --- | --- |
| Receive `ByteBuf`, finish processing, do not forward | Release exactly once when owned and done |
| Forward via `ctx.fireChannelRead(msg)` | Transfers ownership to downstream handler; do not release early |
| Using default `SimpleChannelInboundHandler<ByteBuf>` | Message is auto-released after `channelRead0`; do not release again |
| Pass buffer to worker outside EventLoop | Copy into independent data or `retain()` then release correspondingly |
| Using `slice()/duplicate()` | Typically shares backing memory/reference count; does not automatically grant independent ownership |
| Create outbound ByteBuf and hand it off to Netty write | Netty assumes lifecycle ownership; do not release that same buffer again |

A leaked buffer can inflate direct memory; a prematurely released buffer causes use-after-free errors. Optimizing allocation while breaking reference counting causes far worse damage than any gains achieved.

### 9.3. "Zero-copy" has limits

**Zero-copy** refers to techniques that reduce specific data copies, not a claim that the entire path has zero copies. File transfer via `sendfile` can avoid reading a file into JVM buffers and manually copying it back to a socket when OS and transport support it.

In Netty, `FileRegion`/`DefaultFileRegion` serves suitable file-transfer paths. However:

- With **application-layer TLS** (e.g., `SslHandler`), data must be encrypted into TLS records; plaintext `sendfile` paths usually no longer apply intact.
- When chunks must be transformed/encoded individually, streaming via `ByteBuf` and `ChunkedWriteHandler` can be more appropriate.
- File descriptor/channel lifetimes must be managed until asynchronous writes complete; **do not close the file immediately after calling write**.
- For tiny payloads, setup overhead and platform limits can make gains negligible.

Choose techniques by data shape: **large, plaintext, unmodified files** differ completely from **small JSON messages with TLS and validation**.

## 10. Optimization Four: Backpressure and Queues

An application can generate responses faster than the kernel/peer consumes them. Netty and application queues then grow even though the EventLoop is unblocked. This is a **backpressure** problem that cannot be solved merely by reducing syscalls.

In Netty:

- `ChannelOption.WRITE_BUFFER_WATER_MARK` sets high/low thresholds for pending outbound bytes.
- `Channel.isWritable()` provides a writability signal tied to watermarks and other writability factors.
- `channelWritabilityChanged` signals when writable state flips.
- A write `ChannelFuture` reports operation outcome; it does not mean a peer ACK.

Conceptual producer-throttling example:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        producer.resumeBoundedBatch();
    } else {
        producer.pause();
    }
    ctx.fireChannelWritabilityChanged();
}
```

`producer` is a component the application must define. Check `isWritable()` when starting the producer, bound your own queues too, avoid generating unbounded work inside one callback, and ensure cancellation when the client disconnects.

### Do not confuse `SO_SNDBUF` with Netty watermarks

`SO_SNDBUF` requests the **kernel TCP send buffer size**. `WRITE_BUFFER_WATER_MARK` sets thresholds for **pending outbound bytes in Netty**. They belong to two different layers. If a peer reads slowly, increasing `SO_SNDBUF` may simply allow more bytes to queue before backpressure triggers, increasing footprint and queue latency.

`AUTO_READ=false` can make Netty pause reading from the transport per policy, yet bytes can still enter the kernel receive buffer until TCP flow control slows the sender; the app must know when to re-enable reads to avoid deadlock.

## 11. Optimization Five: Choosing Transport and TCP Options

### 11.1. NIO, epoll, kqueue

Netty offers multiple transports depending on OS and dependencies:

| Transport | Typical platform | Core mechanism | Selection notes |
| --- | --- | --- | --- |
| `NioEventLoopGroup` + `NioSocketChannel` | Cross-platform Java | Java NIO selector / readiness | Starting choice, easy to deploy |
| `EpollEventLoopGroup` + `EpollSocketChannel` | Linux with matching native library | Linux epoll native transport | Can help some workloads, must benchmark |
| `KQueueEventLoopGroup` + `KQueueSocketChannel` | Supported macOS/BSD | Kqueue native transport | Requires matching library, platform |

You cannot swap an `EventLoopGroup` of one transport with an incompatible `Channel` type. `Epoll.isAvailable()` / `KQueue.isAvailable()` are the ways to check availability when native dependencies are present.

**Native transports do not guarantee being faster than NIO.** Connection counts, event rates, application architecture, GC, kernel, and configuration are crucial variables. Comparisons must hold workload, hardware, and test parameters constant.

### 11.2. TCP_NODELAY, Nagle, and coalescing

`ChannelOption.TCP_NODELAY` relates to TCP's Nagle algorithm. Enabling `TCP_NODELAY` (meaning disabling Nagle) can lower latency for small writes in some scenarios, while potentially increasing TCP segment counts and network overhead.

Points to distinguish:

- **Batching `write`/`flush` in Netty** is an application/transport decision.
- **Nagle/`TCP_NODELAY`** is a TCP kernel mechanism.
- **Application message boundaries** are defined by codecs.

Do not expect `TCP_NODELAY` to fix codec framing, nor assume enabling it is always faster. Measure latency, throughput, and packet/CPU overhead together.

### 11.3. UDP has different characteristics

With UDP, data is sent/received as **datagrams**, with no TCP byte stream, TCP receive window, or default retransmission. Sending a datagram differs from splitting TCP messages; still, syscalls, socket buffers, platform I/O batching, and packet-processing costs exist.

- Bound payloads to avoid unnecessary IP fragmentation.
- Never assume each datagram is reliable, ordered, or deduplicated.
- If pacing, retries, acknowledgments, or rate limits are needed, the app/protocol must implement them.
- Whether specific datagram batching techniques are supported depends on OS and transport; do not assume Netty NIO APIs automatically use every native optimization available.

## 12. TLS, Codecs, and Business Logic Change the Picture

### TLS

When using `SslHandler`, data is encrypted/decrypted as TLS records before/after application protocol codecs. This adds CPU, buffering, handshakes, and potential copy/serialization steps; plaintext bytes do not equal TLS ciphertext bytes.

Optimizations like `sendfile` or buffer coalescing must account for TLS. On TLS paths, plaintext "zero-copy file → socket" generally does not apply directly. TLS can also coalesce/split records differently from application chunks.

### Codecs

Fewer callbacks and syscalls still will not make an app fast if parsers/decoders hog CPU. For example:

- Large JSON payloads, complex regexes, or compression/decompression on the EventLoop inflate per-Channel processing time.
- Broken framing can retain buffers too long or allocate unbounded memory.
- One `channelRead` may hold multiple messages that a decoder must split; never spawn a task/thread per byte chunk.

Use decoders with bounded frame sizes, emit typed messages, and run business logic in a controlled manner.

### Business logic

If every message needs a slow database query, shaving off a few `send` syscalls will rarely lower tail latency noticeably. With async downstreams, backpressure is still needed so in-flight requests do not grow unbounded. With blocking downstreams, bounded dedicated executors must be sized against database capacity.

## 13. Measuring Before and After Optimization

A meaningful experiment must state **workload and environment conditions**, not merely claim "30% faster."

### 13.1. Metrics to observe

| Metric | Meaning | Example observation tools |
| --- | --- | --- |
| Throughput | Requests or bytes per second | Client load generator, server metrics |
| p50/p95/p99 latency | Median and tail distribution | Client-side histogram, separating server/RTT |
| User/system CPU | CPU time in app and kernel | OS tools, profilers |
| Syscall rate | Number of I/O or total syscalls | Controlled tracing; Linux `strace -c` in test runs |
| Voluntary/involuntary context switches | Scheduling switches due to waiting or preemption | Linux `pidstat -w`, `perf stat`, or OS metrics |
| EventLoop task/processing time | Is a handler holding the EventLoop too long? | Instrumentation/JFR and app metrics |
| Allocations, GC, direct memory | Memory/`ByteBuf` pressure | Java Flight Recorder, Netty allocator metrics |
| Pending writes/writability | Is there an outbound bottleneck? | `isWritable()`, pending bytes, write futures |
| Socket queues, retransmits, RTT | Kernel/peer/network pressure | Linux `ss -tinm`, TCP metrics |

### 13.2. Some Linux tools

The commands below are **reference examples for collecting data on authorized test machines**, not meant to be run blindly in production:

```bash
# Inspect TCP sockets and memory/transmission info:
ss -tinm

# Watch context switches of a process (example PID 12345):
pidstat -w -p 12345 1

# Measure context-switch counter over an interval for a process:
perf stat -e context-switches -p 12345 -- sleep 15

# Use only in test environments, as tracing can distort load:
strace -c -p 12345
```

Notes:

- `perf`, `strace`, and certain kernel counters may require elevated permissions.
- `strace` often has **substantial overhead**, especially on high-syscall-rate systems; never report latencies collected during tracing as production latencies.
- `strace -c -p ...` runs until stopped appropriately and counts syscalls observed during attachment; results depend on traced threads and tool version.
- `perf stat` measures events/counters within permission and coverage limits; one counter alone does not prove root cause.
- Tools and displayed fields differ across Linux, macOS, and Windows. On the JVM, JFR/JMC are invaluable for pinpointing CPU, allocations, blocking, locks, and app timings instead of guessing from syscalls alone.

### 13.3. Controlled benchmarking process

1. **Define the goal:** e.g., raise throughput at p99 under 20 ms, or reduce system CPU while maintaining throughput.
2. **Create a representative workload:** client count, long/short-lived connections, payload sizes, rate, RTT, TLS on/off, read/write ratio, and business work.
3. **Measure baseline:** let the JVM settle, warm up code/JIT, and collect metrics across multiple runs. Keep server/client config, CPU cores, network path, and kernel consistent.
4. **Change only one group of variables:** e.g., per-message `writeAndFlush` → `write` + end-of-burst `flush`.
5. **Measure both gains and side effects:** syscalls/CPU, throughput, p50/p95/p99, direct memory, queues, retransmissions, and errors.
6. **Repeat and compare distributions:** avoid conclusions from one run or an unsaturated benchmark.
7. **Verify correctness:** protocol, ordering, memory ownership, backpressure, timeouts, resilience, and TLS if used.

### 13.4. Example calculation of flush invocation rate

Suppose an app produces **120,000 responses/s** with tiny payloads:

- Calling `writeAndFlush` per response: **120,000 flush requests/s** at the application API level.
- Batching 10 responses per burst: can drop to roughly **12,000 flush requests/s** if workload and batching actually align that way.

This is a **model of flush call frequency**, **not the count of `send` syscalls or TCP packets**. In reality, responses per burst vary, I/O turns do not necessarily match 10 messages, and transport/kernel may merge or split operations. Only benchmarking reveals actual gains.

Trade-off: fewer flushes can reduce overhead yet increase burst wait latency. A latency-sensitive transactional system may choose smaller batches than a high-throughput streaming system.

## 14. Quick Decision Table

| Symptom | Hypothesis to test | Action after measuring |
| --- | --- | --- |
| High context switches, high scheduler CPU | Too many pool threads, blocking, or repeated executor hops | Reduce blocking, bound pools, eliminate needless handoffs |
| High system CPU and many writes/sends | Flushing too many tiny messages | Batch writes/flushes with bounds, compare latency |
| All EventLoops slow down together | Blocking or long CPU work in handlers | Bounded async/offload, split heavy work |
| Direct memory climbs steadily | `ByteBuf` leaks or backed-up queues | Audit ownership and backpressure |
| `isWritable()` frequently false | Slow peer, full kernel send buffer, or transport congestion | Pause producers, bound pending bytes, inspect peer |
| Many context switches yet good throughput | May be normal scheduling behavior under load | Evaluate latency/CPU further before changing |
| NIO slow on a specific workload | Selector/transport overhead, config, or other logic | Compare NIO against epoll/kqueue on matching platform |
| Sending large files burns CPU/copies | Passing files through user-space buffers | Try `FileRegion`/`sendfile` when free of TLS/transforms |
| Enabled `TCP_NODELAY` with no improvement | Bottleneck is not Nagle/packetization | Inspect handlers, network, RTT, queues, and codecs |

## 15. Common Pitfalls

1. **"Every syscall is a context switch."** False: kernel entry/exit differs from thread scheduling; a syscall can return to the same thread without switching threads.
2. **"Fewer context switches is always better."** False: busy-spinning lowers switches while burning CPU; evaluate performance using latency/throughput and CPU usage.
3. **"Netty skips syscalls because it is asynchronous."** False: transports must still talk to the kernel and sockets; Netty organizes multiplexing and buffering.
4. **"`writeAndFlush` is one TCP packet."** False: TCP is a byte stream; the kernel may split/merge bytes and finish writing across multiple moments.
5. **"Adding more EventLoops always fixes latency."** False: if handlers block, downstream is slow, or lock contention exists, extra threads can make things worse.
6. **"Batch as many messages as possible."** False: batching must balance throughput, latency, memory, and SLAs.
7. **"Raising `SO_SNDBUF`/watermarks automatically solves slow consumers."** False: the app must throttle producers and bound all relevant queues.
8. **"Direct/pooled ByteBuf is always faster than heap buffers."** False: benefits depend on workload and carry reference-counting responsibility.
9. **"Native epoll/kqueue is guaranteed faster than NIO."** False: requires the right platform, dependencies, and benchmarks.
10. **"Zero-copy file transfer works unchanged after `SslHandler`."** False: TLS encryption alters the data path.
11. **"EmbeddedChannel PASS means syscall count dropped."** False: it tests pipeline logic in memory, not kernel transport.
12. **"A succeeded write future means the client processed the message."** False: application-protocol ACKs are needed when business confirmation is required.

## 16. Practice Exercises

### Exercise A — Classify the events

Given the scenarios:

1. Thread A calls `send`, the kernel accepts bytes and returns to the same Thread A.
2. Thread B waits on a blocking database call and the CPU switches to Thread C.
3. A Netty thread wakes up when a socket is readable and calls non-blocking `recv`.
4. A handler executes `Thread.sleep(50)` on the EventLoop.
5. A handler dispatches work to an executor and the callback runs back on the EventLoop.

For each case, identify what is a **syscall/mode transition**, where a **thread context switch** may occur, and whether it is guaranteed to happen. Explain why offloading to an executor also has cost.

### Exercise B — Compare flush policies

Use `BatchedFlushServer` and a variant calling `writeAndFlush` per line. With a bounded load-testing client, measure across at least two workload styles:

- Many consecutive small messages on long-lived connections.
- Sparse request/response requiring low latency.

Compare throughput, p99 latency, CPU, errors, and pending data. Do not infer syscall counts solely from `flush()` call counts.

### Exercise C — Detect EventLoop blocking

In a test environment, temporarily add a heavy CPU task or blocking sleep into one Channel's handler. Observe latency of **other Channels on the same EventLoop**. Then move heavy work to a bounded executor and measure:

- EventLoop latency before/after.
- Thread count, context switches, and executor queue depth.
- End-to-end tail latency, especially when requests exceed processing capacity.

Remove blocking from callbacks in the production version.

### Exercise D — Codec tests vs. real I/O

Write an `EmbeddedChannel` test sending `"pi"` then `"ng\n"` as one `"ping"` command and verify the reply. Explain why this test **cannot** prove the effect of `TCP_NODELAY`, `sendfile`, or `epoll_wait` counts. Propose an integration test with real TCP sockets to observe those variables.

### Self-Assessment Questions

1. How do a user–kernel mode switch and a thread context switch differ?
2. Why can `NioEventLoopGroup` serve many connections with a finite number of threads?
3. Which Netty step does `writeAndFlush` affect, and why is there no 1-to-1 relationship with TCP packets?
4. When can batching writes/flushes **increase** latency?
5. Why should `OP_WRITE` not remain monitored when no pending bytes exist?
6. At what layers do `SO_SNDBUF` and `WRITE_BUFFER_WATER_MARK` differ?
7. How is zero-copy file transfer affected if `SslHandler` is enabled?
8. What metrics must be collected alongside context-switch counts to evaluate a system?
9. How can you distinguish bottlenecks at the EventLoop, kernel send buffer, and slow-reading clients?
10. What can `EmbeddedChannel` test, and what integration tests are still required?

## 17. Key Takeaways

**Syscalls** are thread interactions with the kernel; **thread context switches** are the CPU scheduling execution to another thread. They are related yet distinct. Netty relies on `EventLoop` and non-blocking transports to manage many `Channel`s with a finite set of threads, while still performing I/O with the kernel. Effective optimization usually starts with keeping the EventLoop unblocked, batching `write/flush` in a controlled way, protecting `ByteBuf`s, bounding queues via backpressure, and measuring real workloads. Native transports, direct buffers, gathering writes, and `sendfile` are valuable tools **when conditions fit and data proves the benefit**.

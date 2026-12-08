# Leak Detector and Controlling Diagnostic Overhead

## 1. Why Does Netty Need Its Own Leak Detection Mechanism?

In the **Observability** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module, tracking EventLoop lag, connection counts, throughput, and backlogs reflects only part of an asynchronous client/server's health. Netty also relies on **reference-counted `ByteBuf`s** to manage memory efficiently, especially with direct buffers and pooled allocators. When application code forgets to release a reference, the buffer may never return to the allocator as expected, causing memory to creep upward while requests continue succeeding normally.

Typical scenarios include:

- A handler reads a `ByteBuf` and neither calls `release()` nor forwards ownership to the next handler.
- A worker receives a retained `ByteBuf`, then hits an exception or cancellation before calling `release()`.
- An outbound handler allocates a response `ByteBuf` and aborts because the Channel closed, without handling ownership.
- A pipeline branches on errors or timeouts; the success branch releases properly, while error branches skip it.
- In a test, code pulls a `ByteBuf` via `EmbeddedChannel.readOutbound()` and forgets to release it after assertions.

Netty's **ResourceLeakDetector** helps uncover signs of tracked allocations that were never properly released. However, detailed diagnostics carry real cost: capturing stack traces, recording access hints, emitting logs, and tracking more allocations increase CPU, memory, and latency. The operational challenge is **finding bugs without turning diagnostics into a new source of overload**.

By the end of this lesson, you will be able to explain each leak detection level, enable it safely, read leak logs to trace `ByteBuf` ownership, write leak-free handlers, verify behavior with `EmbeddedChannel`, and measure diagnostic overhead in Netty systems.

## 2. Reviewing the ByteBuf Lifecycle and Ownership Rules

Every `ByteBuf` carries a **`refCnt()`**. A newly allocated buffer normally starts with `refCnt == 1`. `retain()` increments the count and `release()` decrements it; when the final reference is released, Netty can reclaim the memory. Reading or writing after `refCnt` reaches 0 can throw `IllegalReferenceCountException`.

~~~text
Allocator allocates ByteBuf (refCnt = 1)
        |
        +--> Handler A finishes using it and is final owner
        |        -> release() -> refCnt = 0
        |
        +--> Handler A forwards via ctx.fireChannelRead(msg)
        |        -> ownership transfers downstream
        |        -> Handler A does NOT release again
        |
        +--> Handler A must keep it for an async task
                 -> retain() or copy data into independently owned memory
                 -> define who calls release() across every branch
~~~

| Situation | Who Owns Final Release? | Common Mistake |
| --- | --- | --- |
| Handler reads and consumes inbound `ByteBuf` | Receiving handler must release | Forgetting release on `catch` or early `return` |
| Handler forwards message via `ctx.fireChannelRead(msg)` | Downstream handler per pipeline contract | Upstream handler also releases, causing double release |
| `SimpleChannelInboundHandler` with default `autoRelease` | Base handler releases inbound after `channelRead0` | Holding inbound `ByteBuf` for a later callback |
| Handler allocates `ByteBuf` and calls `ctx.writeAndFlush(buf)` | Ownership transfers to outbound pipeline | Writing and also manually calling `release()` |
| Handler allocates `ByteBuf` but aborts before writing | Code currently holding buffer must release | Dropping buffer on exception branch |
| Code calls `retain()` to hold an extra reference | Holder of extra reference must match with `release()` | Retaining on each retry without balanced releases |
| Reading inbound/outbound from `EmbeddedChannel` | Test receives ownership and must release | Calling only `finishAndReleaseAll()` while forgetting pulled buffers |

**There is no rule saying "always release in every handler."** The real rule is that every reference has one owner and one release path. A handler forwarding a message down the pipeline obeys the ownership handoff contract; it releases only references it kept and did not transfer.

`ByteBuf.slice()` and `duplicate()` create views sharing the same backing memory without incrementing the reference count. To preserve a view after the original buffer is released, use `retainedSlice()`/`retainedDuplicate()` or `retain()` consistently, then release properly. `copy()` allocates independent backing memory at the cost of copying bytes. With `ByteBufHolder`, check the reference-count lifecycle of both holder and content; releasing both separately can be wrong.

## 3. What Does ResourceLeakDetector Detect?

Netty's `ResourceLeakDetector` tracks a subset or all resources of supported tracked types (most notably `ByteBuf`). When a tracked resource becomes eligible for garbage collection by reachability yet Netty never observed the matching release, the detector can emit a **LEAK** warning showing where it was allocated and—depending on level—recent access records.

Three critical consequences:

1. **Warnings arrive late.** Leak detection depends on the resource becoming unreachable and JVM reference processing. Missing a `release()` does not emit a log line at that exact moment.
2. **Absence of warnings does not prove zero leaks.** Under sampling, a buggy allocation may skip sampling; buffers still reachable inside queues or maps have not reached GC eligibility yet.
3. **The detector is not a total memory profiler.** Pooled allocators retain arenas/chunks for reuse; high direct memory can stem from live buffers, pool caches, backlogs, retained objects, or non-Netty native allocations.

To pinpoint root causes, combine detector logs with **ownership audits, allocator metrics, pending task counts, EventLoop lag, and tests exercising error paths**.

### 3.1. Leak Detection Levels

| Level | Core Behavior | Relative Cost | When to Use |
| --- | --- | --- | --- |
| **DISABLED** | Disables leak checks | Lowest | Only after weighing the loss of diagnostic signals |
| **SIMPLE** | Samples allocations and logs basic leak warnings | Low | Common default in Netty 4.x; suited for baseline monitoring |
| **ADVANCED** | Samples allocations and records access traces to locate paths | Higher than SIMPLE | Time- and scope-bounded investigation while measuring overhead |
| **PARANOID** | Tracks every eligible allocation with access traces | Highest, potentially severe | Unit tests and reproducing bugs in controlled environments |

Sampling rates, max access records, and property names may vary across Netty releases. In Netty 4.1, SIMPLE samples at allocation intervals rather than tracking every `ByteBuf`. **ADVANCED still samples**, and **PARANOID can severely degrade throughput and latency**. Never treat these levels as a "higher is better" dial for production.

### 3.2. Enabling the Detector at Startup

Example for a Java application using Netty 4.x:

~~~bash
# Low-overhead baseline observation
java -Dio.netty.leakDetection.level=simple -jar app.jar

# Investigation with access history on sampled allocations
java -Dio.netty.leakDetection.level=advanced -jar app.jar

# Reproduction in tests or an isolated instance
java -Dio.netty.leakDetection.level=paranoid -jar app.jar
~~~

Configure this **before initializing Netty or allocating any `ByteBuf`** for consistent behavior. Detector level is a process/library-wide setting, not something automatically toggled per Channel or request. A programmatic API exists as well:

~~~java
import io.netty.util.ResourceLeakDetector;

// Example: call only at bootstrap of an isolated test JVM.
ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.PARANOID);
~~~

Mutating global configuration while other tests or requests are running skews results. In production, prefer launching an isolated canary/instance at ADVANCED rather than switching levels live under peak load; keep a rollback plan ready if CPU, latency, or log volume spikes.

## 4. Reading and Understanding LEAK Logs

A sample message looks similar to:

~~~text
ERROR io.netty.util.ResourceLeakDetector -
LEAK: ByteBuf.release() was not called before it's garbage-collected.
Recent access records:
  #1: ... handler.channelRead0(...)
Created at:
  ... allocator.buffer(...)
~~~

Exact wording and record length vary by version, level, logger setup, and code path. Seeing duplicate messages does not mean each line maps one-to-one to a leaked `ByteBuf`: the detector samples, caps access entries, and partially deduplicates warnings.

Read the log systematically:

1. **Created at:** locate where the `ByteBuf` was allocated. That is the birth site, **not necessarily the bug site**; ownership may have passed through several handlers.
2. **Recent access records:** trace where the buffer was touched, retained, or used; reconstruct the execution path and identify the final owner.
3. **Abnormal execution paths:** check exceptions, timeouts, client disconnects, queue rejections, handler removals, and shutdowns.
4. **Missing release point:** compare forward/write branches against consume/drop branches to find which reference went unreleased.
5. **Verify:** write a deterministic test checking `refCnt` and responses, then watch allocator metrics and leak logs across sustained runs.

At ADVANCED/PARANOID, leave breadcrumbs using **`touch(Object hint)`** at ownership boundaries:

~~~java
// Inside a handler currently owning msg.
msg.touch("after-protocol-decode");

// Right before handing off to the next handler:
msg.touch("handoff-to-business-handler");
ctx.fireChannelRead(msg);
// Ownership transferred; do not release(msg) here.
~~~

Hints should be short, stable stage labels such as handler names or action types. Never put tokens, passwords, payloads, emails, or personal data in hints: they can be printed into detector logs. **`touch()` only adds diagnostic breadcrumbs; it never replaces `retain()`/`release()`.**

## 5. Pinpointing Which Branch Owns the ByteBuf

### 5.1. Inbound Consumer Using SimpleChannelInboundHandler

In this TCP protocol example, a decoder splits each frame into a 4-byte `ByteBuf`. The handler processes quickly on the EventLoop and writes back a **new** `ByteBuf`. `SimpleChannelInboundHandler` auto-releases the inbound buffer when `channelRead0` returns (per default `autoRelease`).

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class IncrementHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf inbound) {
        inbound.touch("increment-inbound");
        if (inbound.readableBytes() != 4) {
            ctx.close();
            return; // Base class releases inbound.
        }

        int value = inbound.readInt();
        ByteBuf outbound = ctx.alloc().buffer(4);
        outbound.writeInt(value + 1);
        ctx.writeAndFlush(outbound)
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        // Outbound is handed off to Netty on writeAndFlush;
        // do not release(outbound) again here.
    }
}
~~~

This illustrates separate ownership of two distinct buffers. If an error occurs **before handing off** `outbound`, code still holding that `ByteBuf` must release it; once handed off, never release it again. In real pipelines, outbound handlers may intercept writes and bear responsibility for forwarding or releasing per contract.

### 5.2. Manual Handler: Consume or Forward

With `ChannelInboundHandlerAdapter`, Netty does not auto-release messages for you. When a handler **consumes**, wrap in `finally`:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

public final class ConsumeHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        try {
            handleQuickly(msg); // Short synchronous handling; does not retain msg.
        } finally {
            ReferenceCountUtil.release(msg);
        }
    }
}
~~~

When the handler **inspects and either forwards or drops**, pick strictly one branch:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (shouldForward(msg)) {
        ctx.fireChannelRead(msg); // Transfer ownership downstream.
        return;
    }
    ReferenceCountUtil.release(msg); // Release only when dropping.
}
~~~

The second example assumes `shouldForward` does not throw; production validation branches that can throw must guard ownership with `try/finally`. Never call `release(msg)` after `ctx.fireChannelRead(msg)`, because downstream handlers may already have released or still be using the message.

## 6. Asynchronous Tasks: Never Hold a ByteBuf Past Handler Lifetime

Offloading blocking I/O or heavy CPU work off the EventLoop protects network responsiveness, yet introduces ownership handoff risks. Wrong pattern:

~~~java
// WRONG pattern inside SimpleChannelInboundHandler<ByteBuf>.
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    executor.execute(() -> process(msg));
    // channelRead0 returns -> inbound is auto-released.
    // Worker may read invalid/freed memory.
}
~~~

A safer and simpler model: **enforce size bounds, copy into an owned DTO/`byte[]` right on the EventLoop**, then submit heavy work to a bounded-queue pool.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class SafeOffloadHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    private static final int MAX_BYTES = 64 * 1024;
    private final Executor businessPool;

    public SafeOffloadHandler(Executor businessPool) {
        this.businessPool = businessPool;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf inbound) {
        int n = inbound.readableBytes();
        if (n > MAX_BYTES) {
            ctx.close();
            return;
        }

        // Independent of the handler's auto-released ByteBuf.
        byte[] payload = new byte[n];
        inbound.getBytes(inbound.readerIndex(), payload);
        try {
            businessPool.execute(() -> {
                try {
                    int answer = computeOutsideEventLoop(payload);
                    ctx.channel().eventLoop().execute(() -> {
                        if (!ctx.channel().isActive()) return;
                        ByteBuf response = ctx.alloc().buffer(4);
                        response.writeInt(answer);
                        ctx.writeAndFlush(response);
                    });
                } catch (RuntimeException ex) {
                    // Log error by request ID per system policy.
                    // Never leak sensitive exception details to clients.
                }
            });
        } catch (RejectedExecutionException busy) {
            // Bounded pool is full; apply overload handling.
            ctx.close();
        }
    }

    private int computeOutsideEventLoop(byte[] bytes) {
        return bytes.length; // Replace with real heavy business logic.
    }
}
~~~

This is an **example of ownership and thread handoffs**, omitting full handling for timeouts, correlation IDs, response ordering, cancellations, and callbacks during EventLoop shutdown. In real systems, add deadlines/request generations, write error handling, and at-most-once response guarantees. If `eventLoop.execute()` rejects on shutdown, ensure task resources are not retained indefinitely.

If copying must be avoided and a `ByteBuf` is passed directly to workers, call `retain()` **before** the handler auto-releases, release the retained reference in the worker's `finally`, and immediately release on the rejected-submission branch. You must also drain and release tasks still sitting in the queue if `shutdownNow()` interrupts them before execution. That approach is markedly more complex and leak-prone than passing copied immutable data.

## 7. Leak Detector Does Not Replace Memory Metrics

When **direct memory rises**, separate reference-count leaks from normal retention before jumping to conclusions:

| Symptom | Indicator | Investigation Direction |
| --- | --- | --- |
| Missing `release()` | LEAK warnings or positive `refCnt` past ownership end | Audit handler branches, error paths, and `refCnt` |
| Buffers legitimately retained | Outbound queues, pending requests, or channel backlogs climb | Measure queues/in-flight, backpressure, and memory limits |
| Pool retaining memory for reuse | Throughput dropped yet allocator did not immediately free chunks to OS | Inspect allocator arenas/caches and steady-state baselines |
| Heap objects growing during parsing | Heap/GC climbs while `ByteBuf` detector stays silent | Profile objects and parsers; bound input sizes |
| Native memory from other components | Process RSS rises while Netty allocator metrics cannot explain it | Check JVM NMT, TLS, JNI, and third-party libraries |

For pooled allocators, collect reference metrics:

~~~java
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

PooledByteBufAllocatorMetric metric =
        PooledByteBufAllocator.DEFAULT.metric();
long directBytes = metric.usedDirectMemory();
long heapBytes = metric.usedHeapMemory();

// Export to metrics backend via application gauges/collectors.
// Values reflect only this allocator, not all native memory.
~~~

**Observe the allocator actually in use.** If the server configures distinct allocators per Channel group, reading only `PooledByteBufAllocator.DEFAULT` is insufficient. `usedDirectMemory()` reports the allocator's internal accounting, not whether individual bytes are leaked or tied to active requests.

### 7.1. Metric Groups to Observe Together

| Group | Suggested Metrics | What They Reveal |
| --- | --- | --- |
| Memory | `usedDirectMemory`, `usedHeapMemory`, process RSS, JVM heap/GC | Memory trends and allocator footprint |
| Connections | `activeChannels`, abnormal close counts | Whether memory growth tracks Channel count |
| Execution | EventLoop lag, active workers, queue depth | Whether leaks coincide with execution bottlenecks |
| Outbound | pending write bytes, `channel.isWritable()`, slow client count | Whether buffers are legitimately queued by backpressure |
| Diagnostics | LEAK log counts, log rate, allocation rate, trace capture cost | Overhead of leak detection itself |
| Business | p95/p99 request latency, timeouts, 5xx errors, drops/retries | Whether diagnostics degrade service quality |

Never use raw `requestId`, `userId`, or stack traces as **metric labels** due to extreme cardinality. Rate-limit detailed logs with strict privacy policies, and aggregate metrics by detector level, buffer kind, service/instance, or bounded error categories.

## 8. Controlling Diagnostic Overhead

Enabling ADVANCED/PARANOID impacts allocation hot paths, stack trace capture, touch history, and logging. Overhead varies by workload: a service allocating millions of tiny `ByteBuf`s per second suffers far more than one allocating fewer large buffers. Therefore, no single fixed overhead percentage applies to every service.

### 8.1. Controlled Escalation Procedure

1. **Baseline:** keep SIMPLE in appropriate runtime environments; record allocation rates, p95/p99 latency, EventLoop lag, CPU, heap/direct memory, log volume, and GC.
2. **Isolate:** identify suspect endpoints/handlers from existing logs, fault injection, `refCnt` checks, or memory trends. Reproduce in tests/staging first.
3. **Scoped ADVANCED:** run a single isolated canary/instance for a bounded window; avoid rolling it out fleet-wide under peak load. Compare identical workloads against baseline.
4. **Use `touch()` sparingly:** add breadcrumbs only at allocation, ownership handoff, queueing, and release points; omit any sensitive data from hints.
5. **PARANOID when needed:** reserve for dedicated test/staging JVMs to catch elusive bugs; never enable across production by default.
6. **Fix and verify:** write regression tests for failing paths, verify `refCnt` and memory trends; once stable, revert to normal diagnostic settings.

**Rollback plan:** before raising levels, define thresholds for CPU, EventLoop lag, latency, GC, and log volume. If budgets are breached, revert the canary immediately or throttle diagnostic traffic. Time limits and instance caps are part of the resource budget.

### 8.2. Prefer Low-Cost Signals First

In many incidents, cheaper diagnostics answer the question before full trace capture is needed:

- Inspect existing SIMPLE leak warnings to spot allocation call sites.
- Audit `retain`/`release` logic via code review, unit tests, and `EmbeddedChannel`.
- Watch allocator gauges and queue/backpressure metrics instead of logging every allocation.
- Reproduce in tests with PARANOID on small datasets and moderate load.
- Add `touch()` only around suspect boundaries rather than after every `ByteBuf` read.

Raising the detector level **never fixes a leak by itself**. Fixing requires enforcing exact ownership on every branch—especially task rejections, cancellations, Channel closes, and pipeline exceptions.

## 9. Testing refCnt Deterministically with EmbeddedChannel

Reliable tests verify **ownership invariants deterministically**, rather than waiting on GC or assuming "no LEAK log" means buffers were freed properly.

JUnit 5 example testing `IncrementHandler` from Section 5:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class IncrementHandlerTest {
    @Test
    void inboundIsReleasedAndOutboundIsOwnedByTest() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new IncrementHandler());
        ByteBuf inbound = Unpooled.buffer(4).writeInt(41);

        try {
            channel.writeInbound(inbound);
            assertEquals(0, inbound.refCnt());

            ByteBuf outbound = channel.readOutbound();
            assertNotNull(outbound);
            try {
                assertEquals(42, outbound.readInt());
            } finally {
                outbound.release();
            }
        } finally {
            // Drain any messages still queued inside EmbeddedChannel.
            channel.finishAndReleaseAll();
        }
    }
}
~~~

In this test, `SimpleChannelInboundHandler` auto-releases the input, bringing `inbound.refCnt()` to 0 once `writeInbound` returns. After `readOutbound()`, the test owns the outbound `ByteBuf` and must release it in `finally`. `finishAndReleaseAll()` releases only messages still inside `EmbeddedChannel`'s queues—**it cannot release `ByteBuf`s already pulled out by the test**.

### 9.1. Essential Test Cases

| Scenario | Invariant to Assert |
| --- | --- |
| Handler consumes input successfully | Input is released once; no double release |
| Handler forwards to next handler | First handler does not release after forward; terminal handler releases |
| Exception after decoding | Owned inputs/outputs are released along error paths |
| Client disconnects mid-callback | Worker does not touch auto-released buffers or write to closed Channels |
| Executor rejects or shuts down | Retained references and queued tasks are released |
| Outbound write fails | Pipeline-owned buffers are released or handled per contract |
| Retained slice/duplicate | Every extra reference has a matching release |
| Multiple requests on one EventLoop | No cross-request ownership bugs; queues stay bounded |

PARANOID test runs provide helpful **extra coverage**, yet remain secondary. Never call `System.gc()` or `Thread.sleep()` waiting for leak warnings: GC timing is nondeterministic. When calling `ResourceLeakDetector.setLevel(PARANOID)` in tests, run in an isolated JVM or set at bootstrap prior to allocations and restore cleanly; never let parallel tests mutate global settings concurrently.

## 10. Easily Misread Warnings

| Signal | Accurate Interpretation |
| --- | --- |
| **`usedDirectMemory` rises with no LEAK logs** | Could be pooling, request backlogs, reachable references, or unsampled leaks; investigate further |
| **LEAK logged yet heap stays flat** | Reference-count leaks often affect direct/native memory without bloating Java heap |
| **Enabling PARANOID drops throughput** | Diagnostic overhead rose; measure under comparable load and narrow scope |
| **LEAK points to `allocator.buffer()`** | That is the allocation site; the ownership bug may live in a downstream handler |
| **Buffer `refCnt > 0` before callback finishes** | Can be completely valid; assert release only after ownership ends |
| **`IllegalReferenceCountException`** | Usually use-after-release or double release, unlike missing release; audit ownership transfers |
| **LEAK warning appears long after request ended** | Triggered by reachability/GC, so warnings lag behind; correlate by call site and lifecycle rather than timestamp alone |
| **Disabling detector reduces logs and CPU** | Silencing warnings never fixes leaks; resource loss continues |

## 11. Step-by-Step Investigation Walkthrough

Suppose a Netty gateway handles TLS and WebSockets. After several hours of high traffic, direct memory climbs, GC works harder, a group of clients disconnects after sending large messages, and occasional LEAK warnings appear from pipeline decoders/handlers.

A sound investigation workflow:

1. **Scope the metrics:** plot `usedDirectMemory` alongside `activeChannels`, inbound message rate, outbound pending bytes, and executor queue length. Determine whether memory tracks open connections, backlogs, or disconnect rates.
2. **Trace payload paths:** from decoder to handler, worker offload, and response write. Map every ownership handoff, `retain()`, `release()`, and exception exit.
3. **Reproduce disconnects:** use `EmbeddedChannel` to simulate inbound `ByteBuf`s plus error/disconnect callbacks; assert `refCnt` on every directly owned buffer.
4. **Enable ADVANCED on a canary:** if still unclear, gather recent access records; add PII-free touch hints before and after handoffs.
5. **Fix the broken branch:** e.g., a worker retained a buffer before submission yet forgot to release when `AbortPolicy` rejected the task. Add release in the rejection catch block and task `finally`—ensuring no double release once accepted.
6. **Verify:** stress-test success, timeout, cancellation, and rejection branches repeatedly; monitor memory trends under equivalent load and leak logs over a sustained window.
7. **Dial back diagnostics:** turn off ADVANCED/PARANOID on the canary once resolved and restore normal CPU/log budgets.

Some memory growth reflects normal allocator caching; compare **steady state after warm-up and after load drains**, rather than judging by brief spikes. In multi-node services, compare instances with matching config and traffic profiles so topology differences do not mislead you.

## 12. Hands-On Exercise and Evaluation Criteria

**Context:** a Netty TCP server receives variable-length frames. A handler authenticates and parses headers on the EventLoop, offloading payload processing to an executor. Some requests build response `ByteBuf`s; clients may disconnect right after sending a frame. During peak load, the executor saturates and rejects tasks.

Implementation requirements:

1. Diagram or tabulate who owns the inbound `ByteBuf` across every handler and every failure branch.
2. Use bounded input copying or explicit `retain`/`release` ownership when offloading.
3. Enforce bounded pools/queues, distinguish accepted vs. rejected tasks, and never use `CallerRunsPolicy` to run blocking work on the EventLoop.
4. Write `EmbeddedChannel` tests covering success, parse failure, rejection, timeout, disconnect, outbound errors, and shutdown.
5. Reproduce issues under PARANOID in an isolated test JVM; on an ADVANCED canary, record CPU, p99 latency, EventLoop lag, log volume, and `usedDirectMemory`.
6. Fix leaks, compare baseline vs. post-fix metrics, and dial back high diagnostic levels once verified.

**Passing criteria:** no handler-owned buffer is leaked; zero double releases; no use of auto-released inbound buffers; no blocking business work on the EventLoop; clear error responses or cleanup paths; diagnostics stay within resource budgets.

## 13. Pre-Production Checklist

- Are owners and handoff points defined for every `ByteBuf`/`ByteBufHolder`?
- Are buffers released properly across success, exception, timeout, cancellation, queue rejection, and shutdown branches?
- Are double releases avoided when `SimpleChannelInboundHandler` auto-releases or messages are forwarded/written?
- Do async tasks copy data independently or enforce strict `retain`/`release` contracts?
- Is leak detection set appropriately per environment, never defaulting to PARANOID fleet-wide in production?
- Do you have baselines for CPU, p95/p99, EventLoop lag, allocator memory, GC, and log rates before escalating detector levels?
- Are LEAK logs and touch hints interpreted accounting for sampling/GC and free of credentials or PII?
- Are the active pooled allocator, queues, outbound backlogs, and Channel counts monitored to distinguish valid caching from leaks?
- Do `EmbeddedChannel` tests release buffers pulled via `readInbound`/`readOutbound`?
- Once investigations finish, are diagnostic levels restored and verified via both tests and metrics?

**`ResourceLeakDetector` points to suspect resource trails, while strict ownership rules determine the right fix.** Effective Netty diagnostics combine detector warnings, tested `refCnt` invariants, allocator metrics, and workload context; scoping escalation narrowly and measuring overhead lets you catch leaks while keeping EventLoops responsive.

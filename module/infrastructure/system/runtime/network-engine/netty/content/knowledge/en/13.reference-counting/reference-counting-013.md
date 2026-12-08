# Leak Detector, touch, and Tracing Reference Leaks

In Netty, `ByteBuf` typically uses **reference counting** to manage memory regions. Every time a component acquires an additional reference, its lifetime must be matched by a corresponding `release()` call. If an error branch, timeout, async task, or custom handler loses ownership without freeing it, memory may fail to be reused on time. When failures only appear under high load or after hours of running, finding the exact leaking branch is far harder than noticing rising memory.

Netty provides **ResourceLeakDetector** to help spot forgotten reference-counted resources and the **`touch()`** method to record milestones into the access history of tracked resources. These two tools aid investigation, yet **do not replace proper ownership design**. In particular, calling `touch()` does not keep a buffer alive longer, does not call `release()` for you, and does not guarantee every leak appears immediately in logs.

This lesson belongs to the **Reference Management** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module, where learners build asynchronous network clients/servers with `EventLoop`, `Channel`, pipelines, TCP/UDP codecs, `ByteBuf`, TLS, backpressure, and `EmbeddedChannel` tests. The focus is a methodology for **detecting, reading traces, isolating, and fixing reference leaks**, while avoiding blocking the event loop during diagnostics.

## 1. Learning objectives

After this lesson, you can:

1. Explain the meaning of `refCnt()`, `retain()`, `release()`, and the **ownership transfer** model between handlers.
2. Distinguish **memory leaks**, **double-release**, and **use-after-release**; understand why not every bug produces the same warning.
3. Know how to configure `ResourceLeakDetector.Level` levels: `DISABLED`, `SIMPLE`, `ADVANCED`, and `PARANOID`.
4. Understand **sampling**, performance impact, and why leak reports may appear late or not at all.
5. Use `ByteBuf.touch()`, `ByteBuf.touch(hint)`, and `ReferenceCountUtil.touch(msg, hint)` to mark meaningful ownership boundaries.
6. Read leak warnings with an eye toward **finding the forgotten ownership handoff**, rather than assuming the last stack frame is the leaking line.
7. Fix real bugs in `ChannelInboundHandlerAdapter`, `SimpleChannelInboundHandler`, `ChannelDuplexHandler`, async tasks, `retainedSlice`, and queues.
8. Write `EmbeddedChannel` tests verifying `refCnt` and ownership deterministically, independent of GC timing.
9. Deploy diagnostics with controlled overhead and logged data.

**Prerequisites:** `ByteBuf`, `ChannelPipeline`, `ChannelHandlerContext`, `EventLoop`, inbound/outbound operations, and Netty 4.x handler types. Java snippets use Netty 4.x and JUnit 5.

## 2. What problem does reference counting solve?

For `ByteBuf`, memory lifetime can be managed by a reference counter:

~~~text
Allocate ByteBuf
      |
      v
  refCnt = 1   (initial owner)
      |
      +---- retain() ----> refCnt = 2   (additional owner)
      |                         |
      |                    release()
      |                         v
      |                     refCnt = 1
      |
      +---- release() -----------------> refCnt = 0
                                        memory can be reclaimed/reused
~~~

- `refCnt()`: remaining reference count per the reference-counted object's contract.
- `retain()`: increments the counter to create additional ownership that can outlive a callback.
- `release()`: decrements the counter; at 0, the buffer may no longer be validly accessed and memory can be reclaimed/reused by the allocator.
- `touch()`: diagnostic trace marker; **does not increment or decrement `refCnt`**.

For a standard newly allocated `ByteBuf`, initial `refCnt` is 1. Never use that number to deduce that "each Java variable is one reference count": creating a second variable pointing to the same object **does not** automatically call `retain()`.

~~~java
ByteBuf a = Unpooled.buffer(16);
ByteBuf b = a;       // Only adds a Java variable, DOES NOT increment refCnt.

assert a.refCnt() == 1;
assert b.refCnt() == 1;

a.release();         // refCnt drops to 0.
// Do not access b as a valid ByteBuf.
~~~

### 2.1. Distinguishing three error states

| State | What happened | Common symptoms |
| --- | --- | --- |
| **Leak / missing release** | Ownership was forgotten; `refCnt` stayed positive when the resource should have ended its lifecycle | Memory grows; `ResourceLeakDetector` may warn when object is GC'd and checked by detector |
| **Double-release** | A reference was `release()`d more times than actually owned | `IllegalReferenceCountException` or similar error |
| **Use-after-release** | Code keeps reading/writing buffer after `refCnt` reached 0 | `IllegalReferenceCountException`, invalidated data |
| **Holding reference too long** | Buffer still has a valid owner, yet queue/task never finishes | Memory retained; leak detector may not report because object remains reachable |

**Important:** The leak detector assists with one class of bugs involving tracked resources. It is not a tool for finding every form of memory retention. If a task keeps a `ByteBuf` sitting in a queue forever, the object stays reachable and **may not trigger a leak report**, even though RAM/direct memory climbs uncontrollably.

## 3. Ownership matters more than method names

Before turning on the detector, you must know **who is responsible for releasing** at every processing step.

~~~mermaid
flowchart LR
    Transport["Netty transport<br/>inbound ByteBuf"] --> A["Audit handler"]
    A -->|"fireChannelRead(msg)<br/>handoff"| Decoder["Frame decoder"]
    Decoder -->|"frame / POJO"| Business["Business handler"]
    Business -->|"writeAndFlush(reply)<br/>handoff"| Outbound["Outbound pipeline"]
    Outbound --> Socket["Socket / transport"]
~~~

Core rules:

| Scenario | Responsible party |
| --- | --- |
| Handler only observes then `ctx.fireChannelRead(msg)` | **Next handler** takes ownership; prior handler does not release again |
| Handler receives `ByteBuf` and consumes without forwarding | That handler itself must release on success/error paths |
| `SimpleChannelInboundHandler<ByteBuf>` handles message | Auto-releases input by default after `channelRead0` |
| `SimpleChannelInboundHandler<ByteBuf>` echoes same input | Must create outbound ownership, typically via `msg.retain()` |
| `ChannelDuplexHandler.write` passes through only | Calls `ctx.write(msg, promise)`, does not release the handed-over ownership |
| Duplex handler rejects a write | Releases the message it holds and completes/fails promise |
| Async task holds buffer past callback | Task must hold its own ownership (`retain`, retained view, or copy) and cleanup path |
| `retainedSlice`/`retainedDuplicate` | Has an additional reference needing release once per new ownership |
| Plain `slice`/`duplicate` | View shares memory without acquiring extra ownership to keep memory alive |
| Test retrieves `ByteBuf` from `EmbeddedChannel.readOutbound()` | **Test** is the owner and must release that buffer |

**You cannot fix leaks merely by adding `release()` to every `finally`.** Once a message is forwarded to the next handler or passed into the outbound pipeline, the owner has changed. Releasing again at the old site can turn a leak into a double-release or use-after-release.

### 3.1. Example of intentional ownership

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.charset.StandardCharsets;

public final class RefCntWalkthrough {
    public static void main(String[] args) {
        ByteBuf source = Unpooled.copiedBuffer(
            "HELLO", StandardCharsets.US_ASCII);

        ByteBuf view = source.retainedSlice(1, 3); // "ELL"
        try {
            System.out.println(source.refCnt()); // 2
            source.touch("source handed to retained view");

            source.release(); // Source's owner releases one reference.
            System.out.println(view.refCnt());   // 1
            System.out.println(
                view.toString(StandardCharsets.US_ASCII)); // ELL
        } finally {
            view.release(); // Retained view's owner releases its share.
        }
    }
}
~~~

`source` and `view` share storage and reference counting via Netty's derived-buffer mechanism. `touch` here merely records a trace marker when leak tracking is active; it does not alter the illustrated `refCnt` values.

## 4. What does Netty ResourceLeakDetector do?

Netty's `ResourceLeakDetector` tracks a set of reference-counted resources (notably `ByteBuf`s from allocators supporting leak detection). When a tracked resource is abandoned—**not released down to 0** before the collector reclaims the associated object—the detector can emit a warning.

Conceptual path:

~~~mermaid
flowchart TD
    Alloc["Allocator creates resource"] --> Level{"Leak detection level?"}
    Level -->|"DISABLED"| NoTrack["Not tracked"]
    Level -->|"SIMPLE / ADVANCED"| Sample["Tracked via sampling"]
    Level -->|"PARANOID"| All["Tracks all eligible resources"]
    Sample --> Life["Resource is used"]
    All --> Life
    Life --> Released{"Ownership released enough?"}
    Released -->|"Yes"| Close["No leak report for properly closed resource"]
    Released -->|"No, object GC'd<br/>and detector processes"| Leak["May emit leak warning"]
    Released -->|"Still reachable"| Pending["Cannot conclude yet from leak detector"]
~~~

**Mandatory limitations to remember:**

- The detector relies on tracking, sampling, and garbage collection. It **does not guarantee** warnings appear right at the line of code that lost ownership.
- When only a fraction of allocations are sampled, an isolated leak can be missed at `SIMPLE`/`ADVANCED` levels.
- If a resource is still held by a queue, map, closure, or task, it may never be garbage-collected; the detector has no reason to report when you expect.
- A warning surfacing at a later allocation does not mean that new allocation caused the leak.
- Not all implementations/resources or operations produce equally detailed traces, especially at low tracking levels.

This is a **supplementary** diagnostic tool, not a replacement for `retain/release`.

## 5. Four leak detection levels

Netty 4.x provides the `ResourceLeakDetector.Level` enum with four common levels:

| Level | Mechanism | Strength | Cost / constraint |
| --- | --- | --- | --- |
| `DISABLED` | Disables tracking | Eliminates detector overhead | May miss leaks |
| `SIMPLE` | Sampled tracking, minimal detail | Suitable to enable with lower overhead | Hard to trace ownership branch from stack records |
| `ADVANCED` | Sampling with richer access history | Captures stack traces, `touch(hint)`, and trace records | Higher CPU/memory cost than SIMPLE |
| `PARANOID` | Tracks all eligible allocations with full details | Useful for reproducing rare leaks in test/staging | Heavy overhead, usually unsuitable permanently in production |

**Do not hardcode sampling rates** into operational logic without checking the exact Netty version used. Sampling rates, retained record counts, and warning formats vary by Netty version, configuration, and implementation.

### 5.1. Configuring via JVM property

Set before the application initializes allocators/Netty resources:

~~~text
-Dio.netty.leakDetection.level=advanced
~~~

Example usage in a service JVM:

~~~text
java -Dio.netty.leakDetection.level=advanced -jar app.jar
~~~

Common values are `disabled`, `simple`, `advanced`, and `paranoid`. Confirm supported configuration options in your **project's actual Netty version**.

### 5.2. Configuring via API (when controlling startup)

~~~java
import io.netty.util.ResourceLeakDetector;

public final class LeakDetectionSetup {
    public static void configureBeforeNettyAllocations() {
        ResourceLeakDetector.setLevel(
            ResourceLeakDetector.Level.ADVANCED);

        System.out.println(
            "Leak detector level: " + ResourceLeakDetector.getLevel());
    }
}
~~~

`setLevel` is a **process/JVM-wide global setting**, not a per-Channel or per-test mode. Therefore:

- Prefer setting it during startup, **before tracked ByteBufs are allocated**.
- Do not toggle levels continuously between requests or concurrent tests.
- In production, choose a level with acceptable cost; raise to `ADVANCED`/`PARANOID` controllably for investigation and revert per procedure.
- Changing the level after allocation is not retroactive: older resources may lack corresponding trackers.

**Operational recommendation:** Start at a low level capable of detection, raise to `ADVANCED` in staging or a subset of load to gather traces, and reserve `PARANOID` for bounded reproductions with overhead monitoring.

## 6. Reading leak warnings to locate the broken branch

A warning may contain a message along these lines:

~~~text
LEAK: ByteBuf.release() was not called before it's garbage-collected.
Recent access records:
  #...: touch(hint = "after-frame-decode")
  #...: ...
Created at:
  ...
~~~

This is merely an **illustrative log format**, not an executed output, and Netty may lay it out differently depending on version/level/logger. Lower tracking levels omit `Recent access records`.

### 6.1. Reading each log field

| Log component | Question to ask |
| --- | --- |
| Resource type, e.g. `ByteBuf` | Is this an inbound, outbound, frame view, or container buffer? |
| `Created at` / allocation stack | Who created the resource or added an owner? |
| `Recent access records` | Which pipeline/task points did the buffer pass through? |
| `touch(hint)` | What was the latest ownership milestone recorded by the app? |
| `release()/retain()` records if present | Is there an owner count imbalance or an unreleased error branch? |
| Channel/request correlation metadata | Which connections, requests, or protocol generations are involved? |

**Important:** The "most recent access" stack trace **is not necessarily the leak site**. The leak source may be **a branch that never executed** `release()`: swallowed exceptions, timeouts missing cleanup, cancelled tasks, or an abandoned queue.

### 6.2. Analyzing a trace chain

~~~text
allocation / frame created
    |
touch("stage=receive")
    |
touch("stage=validated")
    |
touch("stage=queued")
    |
  [Missing "stage=dequeued" or "stage=released" trace]
~~~

This is a **clue**: the buffer may have been held in a queue and lost its owner, or the queue-processing task never ran/released. Yet the log alone does not prove the queue is the culprit. Cross-check enqueue/dequeue counters, timeout/cancel branches, pre-enqueue retains, and `finally` releases on task completion.

## 7. What does touch() do and not do?

Netty `ByteBuf` is a `ReferenceCounted` object supporting:

~~~java
ByteBuf touched1 = buf.touch();
ByteBuf touched2 = buf.touch("stage=after-validation");
~~~

These two calls **do not**:

- increment or decrement `refCnt`;
- create a new owner;
- free memory;
- guarantee the resource is being tracked;
- guarantee warnings appear immediately.

They merely give the leak-tracking mechanism **an opportunity to record an access milestone**, most helpful when detailed tracking is enabled.

### 7.1. ReferenceCountUtil.touch supports generic messages

If a handler may receive `ByteBuf`, `DatagramPacket`, or another `ReferenceCounted` object, use `ReferenceCountUtil.touch(msg, hint)`:

~~~java
import io.netty.util.ReferenceCountUtil;

ReferenceCountUtil.touch(msg, "stage=business-input");
~~~

`ReferenceCountUtil.touch` checks the resource type appropriately and avoids forcing you to cast every message to `ByteBuf`. This helps when pipelines also pass `String` or ordinary non-reference-counted POJOs.

**Never put sensitive data into hints.** Do not log tokens, passwords, payloads, user emails, or raw authorization headers. The leak detector may retain hints/stack records and print them to logs. Stick to short markers like `stage=decoded`, `handler=auth`, non-sensitive IDs, or log-safe correlation IDs.

### 7.2. Placing touch at ownership boundaries

| Boundary | Suggested hint | What to measure/check alongside |
| --- | --- | --- |
| Just allocated `ByteBuf` | `stage=allocated` | Source allocator, initial `refCnt` |
| Received from upstream | `stage=inbound-received` | Message type, Channel ID |
| After validation, before forward | `stage=inbound-forward` | Does downstream consume/release? |
| Before `retain` and enqueue | `stage=queue-enqueue` | Number of references created, queue size |
| When task starts | `stage=queue-dequeue` | Does task run and have a `finally` path? |
| Before outbound write | `stage=outbound-submit` | Are promise and ownership forwarded? |
| Before release on cleanup branch | `stage=cleanup-release` | Is there one release for the matching owner? |

**Choose a few meaningful milestones**, rather than calling `touch` inside every byte-level loop. Sampling and stack-record overhead must be weighed, especially under high load.

## 8. Instrumenting a pipeline with a tracing handler

The handler below stamps reference-counted messages as they cross inbound/outbound boundaries. It **does not keep the buffer**, read payloads, or alter `readerIndex`.

~~~java
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;

final class OwnershipTouchHandler extends ChannelDuplexHandler {

    private static String hint(
            ChannelHandlerContext ctx, String stage) {
        return "stage=" + stage
            + ", channel=" + ctx.channel().id().asShortText();
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        ReferenceCountUtil.touch(
            msg, hint(ctx, "inbound-forward"));

        // Transfer ownership toward TAIL handler.
        ctx.fireChannelRead(msg);
    }

    @Override
    public void write(
            ChannelHandlerContext ctx,
            Object msg,
            ChannelPromise promise) {
        ReferenceCountUtil.touch(
            msg, hint(ctx, "outbound-forward"));

        // Hand off message and PRESERVE ChannelPromise.
        ctx.write(msg, promise);
    }

    @Override
    public void flush(ChannelHandlerContext ctx) {
        ctx.flush();
    }
}
~~~

When used with a TCP line protocol:

~~~java
ch.pipeline()
    .addLast("touchWire", new OwnershipTouchHandler())
    .addLast("frame", new LineBasedFrameDecoder(1024))
    .addLast("decode", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("encode", new StringEncoder(StandardCharsets.UTF_8))
    .addLast("business", new BusinessHandler());
~~~

`BusinessHandler` is an application-implemented class. `OwnershipTouchHandler` sits near `HEAD`:

- Inbound, it usually sees `ByteBuf` before decoders.
- Outbound from business, it usually sees `ByteBuf` after `StringEncoder`, because outbound flows backward from business toward `HEAD`.
- If `SslHandler` is present, placing it before or after TLS decides whether `touch` applies to ciphertext or plaintext buffers and changes the observed resource chain.

**Distinction required:** The encoder creates a **new** outbound `ByteBuf`, not necessarily the original inbound buffer. A hint on an inbound buffer will not magically ride through a Java `String` and show up on the outbound `ByteBuf`. Each reference-counted resource has its own lifecycle; to link a request across resources, use an application-level correlation ID **alongside** touch hints.

### 8.1. Why not synchronously log every buffer?

Logging every message/stack on a worker EventLoop can spike latency across **many Channels sharing that worker**. During investigation, prefer sampled traces, minimal IDs, per-error/per-handler metrics, and a bounded collection window. **Do not turn leak hunting into the cause of EventLoop starvation.**

## 9. Common leak patterns and fixes

### 9.1. Handler receives ByteBuf and forgets to release

**Wrong:**

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (isInvalid(msg)) {
        // Wrong: msg consumed, neither forwarded nor released.
        ctx.close();
        return;
    }
    ctx.fireChannelRead(msg);
}
~~~

**Correct when actively discarding a message:**

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (isInvalid(msg)) {
        ReferenceCountUtil.touch(msg, "stage=invalid-discard");
        ReferenceCountUtil.release(msg);
        ctx.close();
        return;
    }
    ctx.fireChannelRead(msg);
}
~~~

`isInvalid` is an application-defined function and should avoid unintended changes to `ByteBuf` indices. If `isInvalid` itself can throw, design cleanup for that case. A practical approach is separating validation and error handling so **every branch stopping propagation releases the held message**, without releasing after ownership has transferred.

### 9.2. Forward then redundantly release

**Wrong:**

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    ReferenceCountUtil.release(msg); // WRONG: ownership already handed off.
}
~~~

When a downstream handler consumes or a Netty decoder releases the buffer, the second call can cause double-release or use-after-release. This **is not the bug class the leak detector is designed to catch directly**; you normally must read `IllegalReferenceCountException` and audit ownership.

### 9.3. SimpleChannelInboundHandler and echoing ByteBuf

`SimpleChannelInboundHandler<ByteBuf>` auto-releases messages after `channelRead0` by default. When echoing the inbound buffer itself, you must create a reference for outbound.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class SafeByteBufEcho
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        msg.touch("stage=echo-before-retain");

        // Create ownership for outbound pipeline.
        ctx.writeAndFlush(msg.retain());
    }
}
~~~

After the callback ends, `SimpleChannelInboundHandler`'s input owner auto-releases; the retained reference belongs to outbound ownership. Without `retain()`, the buffer could be freed before transport completes.

**Note:** `SimpleChannelInboundHandler` can be configured with non-default `autoRelease`. Check the actual handler's constructor/contract; never assume every `ChannelInboundHandlerAdapter` auto-releases (it does not).

### 9.4. Duplex handler abandoning an outbound write

**Wrong:**

~~~java
@Override
public void write(
        ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
    if (reject(msg)) {
        return; // Wrong: message held, promise hung.
    }
    ctx.write(msg, promise);
}
~~~

**Correct:**

~~~java
@Override
public void write(
        ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
    if (reject(msg)) {
        ReferenceCountUtil.touch(msg, "stage=outbound-rejected");
        ReferenceCountUtil.release(msg);
        promise.tryFailure(new IllegalArgumentException(
            "Outbound message rejected"));
        return;
    }
    ctx.write(msg, promise);
}
~~~

`reject` is an application policy. If you block an outbound message yourself, you cannot just `return`: you must **free the data you own and fail the promise**. A successful write `ChannelFuture` is also **not a peer business ACK**; do not keep buffers indefinitely waiting for one.

### 9.5. Forgotten retainedSlice/retainedDuplicate

~~~java
ByteBuf parent = Unpooled.copiedBuffer(
    "ABCDEFG", StandardCharsets.US_ASCII);

ByteBuf child = parent.retainedSlice(2, 3); // CDE
try {
    // Process child; it already holds its own extra reference.
    child.touch("stage=child-owned");
    System.out.println(child.toString(StandardCharsets.US_ASCII));
} finally {
    child.release(); // Release ownership of retained child.
    parent.release(); // Release initial ownership of parent.
}
~~~

`slice`/`duplicate` normally do not increment `refCnt`; `retainedSlice`/`retainedDuplicate` create an additional reference. If you lose track of the retained view's owner, the parent can remain alive and fail to return to the pool on time.

**Do not treat the release order in the example as a universal rule:** If `parent` transferred ownership to another handler, that handler must release it; the current branch only releases **references it truly owns**.

## 10. Asynchronous tasks: where leaks hide longest

A handler may submit a message to an executor for blocking processing. This path is risky because the Netty callback ends before the task runs, tasks may be cancelled, queues may reject, or Channels may close.

### 10.1. Easy-to-control pattern: copy a bounded payload

For small frames with explicit size caps, **copying to `byte[]`** is usually easier to manage than a retained `ByteBuf`:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.Executor;

final class SnapshotThenOffload
        extends SimpleChannelInboundHandler<ByteBuf> {

    private static final int MAX_REQUEST_BYTES = 64 * 1024;
    private final Executor workPool;

    SnapshotThenOffload(Executor workPool) {
        this.workPool = workPool;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        int size = msg.readableBytes();
        if (size > MAX_REQUEST_BYTES) {
            ctx.close();
            return; // SimpleChannelInboundHandler auto-releases input.
        }

        byte[] snapshot = new byte[size];
        msg.getBytes(msg.readerIndex(), snapshot); // Does not advance index.

        workPool.execute(() -> {
            // performWork is application logic, may block,
            // MUST NOT run on EventLoop.
            String result = performWork(snapshot);

            ctx.executor().execute(() -> {
                if (ctx.channel().isActive()) {
                    // Pipeline needs StringEncoder toward HEAD.
                    ctx.writeAndFlush(result);
                }
            });
        });
    }
}
~~~

`performWork` is an application-implemented method. The code above is an ownership skeleton, **not yet a complete production pattern**: it must catch `RejectedExecutionException`, handle exceptions/cancellation/timeouts, bound queues and in-flight tasks, manage response ordering, and handle Channel closure. Still, **`byte[]` snapshot is independent of inbound `ByteBuf`'s `refCnt`**, so the callback can safely auto-release input.

### 10.2. When zero-copy is required: retained views must have cleanup

A pattern when offloading a reference-counted buffer:

~~~java
ByteBuf retained = msg.retainedDuplicate();
retained.touch("stage=offload-submit");

try {
    executor.execute(() -> {
        try {
            retained.touch("stage=offload-start");
            processRetainedBuffer(retained); // Application function.
        } finally {
            retained.touch("stage=offload-release");
            retained.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    // Task was not accepted; we still hold ownership.
    retained.release();
    throw rejected;
}
~~~

This snippet assumes `msg` is auto-released by the handler or the inbound owner releases its reference on time; `retainedDuplicate` creates separate ownership for the task. **One special case remains:** a task is accepted into the queue yet **cancelled before running**, such as an executor shutdown returning unexecuted `Runnable`s. In that case `finally` inside the task **never runs** and the reference can leak. Production needs a task wrapper with cancellation cleanup, queue draining on shutdown, deadlines, and mechanisms ensuring release happens exactly once.

Never keep a `ByteBuf` in an async closure and use it after `SimpleChannelInboundHandler`'s callback auto-releases, unless properly copied or retained.

### 10.3. Diagram of paths requiring cleanup

~~~mermaid
flowchart TD
    In["Receive ByteBuf"] --> Retain["Create ownership for task"]
    Retain --> Submit{"Submit to executor"}
    Submit -->|"Rejected"| R1["Release immediately"]
    Submit -->|"Accepted"| Queue["In bounded queue"]
    Queue --> Run{"Task runs?"}
    Run -->|"Yes"| Work["try processing"]
    Work --> Finally["finally: release"]
    Run -->|"No: cancel/shutdown"| Cleanup["Cancellation/queue cleanup: release"]
    R1 --> End["refCnt balanced"]
    Finally --> End
    Cleanup --> End
~~~

**Audit checkpoint:** Count how many owners were created, how many tasks were accepted/rejected/cancelled/completed, and how many release paths exist. Never try to "fix leaks" with `System.gc()` or sleeping to wait for the leak detector: that obscures ownership bugs and can slow the service down further.

## 11. Leaks in decoders, message-to-message codecs, and composite buffers

### 11.1. ByteToMessageDecoder and cumulation

`ByteToMessageDecoder` manages the buffer accumulating partial TCP frames. Decoder authors must obey the contract of `decode(ctx, in, out)`:

- If headers/payload are incomplete: **return**, do not stash raw `in` in another field, and do not block the EventLoop.
- If creating a reference-counted output from the input region, ensure **output ownership**. For instance, `readRetainedSlice(n)` fits when output outlives the callback.
- Do not arbitrarily call `release(in)`; `ByteToMessageDecoder` manages cumulation over its own lifecycle.
- When the Channel closes or the decoder is removed, understand how partial data and cleanup callbacks are handled; never blindly assume it always discards or emits all partial frames.

~~~java
// Inside ByteToMessageDecoder.decode(...) after verifying
// n bytes are available for one frame:
ByteBuf frame = in.readRetainedSlice(n);
frame.touch("stage=decoder-output");
out.add(frame); // Transfer frame ownership downstream.
~~~

If replaced with `readSlice(n)` while downstream keeps the view after cumulation is freed, use-after-release can occur. Using `copy(n)` increases memory/CPU cost yet yields independent storage. **Do not use this code without validating and capping `n`**, as clients can send huge length prefixes.

### 11.2. MessageToMessageDecoder / Encoder

`MessageToMessageDecoder` and `MessageToMessageEncoder` have contracts managing input messages, including auto-releasing on their respective paths. If a decoder/encoder forwards **the same reference-counted object** instead of a new object, explicitly call `retain()` so the output keeps valid ownership after input release.

Illustrative example passing the exact `ByteBuf` through a `MessageToMessageDecoder<ByteBuf>`:

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
    out.add(msg.retain());
}
~~~

Call `retain()` because the codec class can release the input after the callback. When creating a new non-reference-counted POJO, you do not need to retain the input buffer itself if you only copy needed fields into the POJO.

### 11.3. CompositeByteBuf and child components

`CompositeByteBuf` can combine multiple `ByteBuf`s into one logical data region. When adding components, read the exact API contract carefully: some operations **transfer component ownership** to the composite. If after handing off you still release components as if you owned them, double-release can occur. If the composite is forgotten, components still held by it are never returned on time either.

When debugging composite leaks, check **where the composite is created**, **where component ownership transfers**, and **where the composite is released**, rather than searching only for release calls on child buffers.

## 12. Leak detector and EmbeddedChannel: testing the right thing

`EmbeddedChannel` is great for testing pipelines, yet **never assert that the leak detector prints a log after one `writeInbound` and a GC call**. Leak tracking uses sampling and GC timing is non-deterministic. Instead, unit tests should directly assert **`refCnt`, inbound/outbound ownership, and cleanup**.

### 12.1. JUnit 5: verifying retain, release, and touch

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ReferenceOwnershipTest {

    @Test
    void touchDoesNotChangeReferenceCount() {
        ByteBuf buffer = Unpooled.buffer(8);
        try {
            assertEquals(1, buffer.refCnt());

            buffer.touch("stage=created");
            ReferenceCountUtil.touch(buffer, "stage=validated");

            assertEquals(1, buffer.refCnt());
        } finally {
            buffer.release();
        }
        assertEquals(0, buffer.refCnt());
    }

    @Test
    void inboundAutoReleaseConsumesOneOwnership() {
        final int[] bytesSeen = {0};
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    bytesSeen[0] += msg.readableBytes();
                }
            });

        ByteBuf input = Unpooled.wrappedBuffer(new byte[]{1, 2, 3});
        try {
            assertFalse(ch.writeInbound(input));
            assertEquals(3, bytesSeen[0]);
            assertEquals(0, input.refCnt());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void retainedEchoTransfersOwnershipToOutbound() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    ctx.writeAndFlush(msg.retain());
                }
            });

        ByteBuf input = Unpooled.wrappedBuffer(new byte[]{7, 8});
        try {
            assertFalse(ch.writeInbound(input));
            ByteBuf response = ch.readOutbound();
            assertNotNull(response);
            try {
                assertEquals(2, response.readableBytes());
                assertEquals(1, response.refCnt());
            } finally {
                response.release(); // Test receives outbound ownership.
            }
            assertEquals(0, input.refCnt());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void retainedSliceHasAnOwnerAfterParentRelease() {
        ByteBuf parent = Unpooled.wrappedBuffer(
            new byte[]{10, 20, 30, 40});
        ByteBuf view = parent.retainedSlice(1, 2);

        try {
            assertEquals(2, parent.refCnt());
            parent.release();
            assertEquals(1, view.refCnt());
            assertEquals(20, view.readUnsignedByte());
            assertEquals(30, view.readUnsignedByte());
        } finally {
            view.release();
        }
        assertEquals(0, parent.refCnt());
    }
}
~~~

**Interpretation:**

- `touch()` leaves `refCnt` unchanged.
- `SimpleChannelInboundHandler<ByteBuf>` frees input after `channelRead0` by default; the test sees `refCnt==0` if not retained/forwarded.
- Echoing via `msg.retain()` creates ownership for outbound. After the handler auto-releases input, the test retrieves the ByteBuf via `readOutbound()` and must release it.
- `retainedSlice` shares memory yet retained an extra reference, so the view stays valid after the parent's owner releases once.
- `finishAndReleaseAll()` frees messages remaining in queues; it does not replace releasing buffers already read out of queues.

### 12.2. Testing outbound rejection without hanging promises

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class RejectedWriteOwnershipTest {
    @Test
    void rejectingWriteFailsPromiseAndReleasesMessage() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new ChannelDuplexHandler() {
                @Override
                public void write(
                        ChannelHandlerContext ctx,
                        Object msg, ChannelPromise promise) {
                    ReferenceCountUtil.release(msg);
                    promise.tryFailure(
                        new IllegalArgumentException("Rejected by policy"));
                }
            });

        ByteBuf buffer = Unpooled.buffer(4).writeInt(42);
        try {
            ChannelFuture result = ch.writeAndFlush(buffer);
            assertTrue(result.isDone());
            assertFalse(result.isSuccess());
            assertEquals(0, buffer.refCnt());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

This test proves **the cleanup path on rejection**, without intentionally creating a leak and waiting for logs. When a handler rejects a write itself, it must fail the promise and release the message it holds; when forwarding a write, only call `ctx.write(msg,promise)` and **do not release again**.

### 12.3. What EmbeddedChannel does not prove

| Testable deterministically | Needs another method |
| --- | --- |
| `refCnt` before/after retain/release | Whether a leak report prints immediately on GC |
| Whether handler forwards or consumes message | Actual sampling rate in a production system |
| Whether outbound ByteBuf is released by test | Total direct memory over hours of load |
| Whether exception/reject/cancel has cleanup path | Races among network I/O, multiple executors, and real sockets |
| Whether frame decoder keeps/transfers ownership properly | Real TLS handshakes, throughput, EventLoop latency on real transports |

If you need to verify the leak detector actually logs traces, build an **isolated integration test** with `ADVANCED` or `PARANOID` level and a configured logger capturing warnings. Never rely on a CI unit test using `System.gc()` and fixed sleeps to declare "zero leaks."

## 13. Workflow for hunting leaks in a Netty application

When noticing rising memory or leak warnings, follow an ordered workflow:

### Step 1 — Identify the symptom

Distinguish **direct memory rising because allocator pools retain regions for reuse**, **queues validly holding objects too long**, and **forgotten reference-counted resources**. A single rising RAM metric **does not prove a leak by itself**. Gather metrics on pooled/direct allocations, queue sizes, Channel counts, in-flight requests, and leak warnings.

### Step 2 — Record environment and level

Record the Netty version, JVM options, `ResourceLeakDetector.getLevel()`, transport, TLS, traffic scale, and incident window. If warnings only appear under `SIMPLE`, consider reproducing in staging with `ADVANCED` or `PARANOID` in a bounded scope.

### Step 3 — Read hints and traces

Check key ownership milestones: **allocation**, **forward**, **enqueue**, **dequeue**, **outbound submit**, and **cleanup**. Never expose sensitive request contents in hints/logs; short approved correlation IDs can be used.

### Step 4 — Build a branch-by-branch ownership table

| Branch | Created owner | How does owner terminate? |
| --- | --- | --- |
| Valid request | Inbound ownership | Forwarded to decoder/business or released on consume |
| Validation error | Inbound ownership | Released then error reported/closed |
| Handler throws exception | Current ownership | Cleaned up in exception branch |
| Enqueue async task | `retain`/retained view or copy | Released when task finishes |
| Executor rejects | Unhanded owner | Released immediately |
| Task cancelled before running | Owner sitting in queue | Cancellation handler releases |
| Timeout | Request/task owner | Cancelled/cleaned up and released |
| Channel closes | Related tasks/queues | Cleaned up by ownership, not merely closing Channel |
| Outbound write rejected | Outbound ownership | Released and promise failed |
| Test reads outbound | Test ownership | `release()` after assertion |

### Step 5 — Build a minimal reproduction

Put a minimal pipeline into `EmbeddedChannel` and exercise branches:

- Valid frame.
- Malformed frame, exception mid-decode.
- Client disconnects with incomplete frame.
- Executor rejection/task cancellation.
- Channel already closed when async reply returns.
- Outbound write rejected.
- `retainedSlice` created then one owner fails to release.

First assert `refCnt` deterministically. Only afterward enable high-level leak detection to gather extra diagnostics if needed.

### Step 6 — Fix the root cause, not the symptom

If a queue lacks a cancellation path, add cleanup for pending tasks. If a handler blocks a write without releasing/failing the promise, fix both. If `SimpleChannelInboundHandler` auto-released while business code kept using the `ByteBuf`, use `copy` or `retain` with proper ownership. Avoid scattering random `release` calls across handlers.

### Step 7 — Run regressions and re-observe

Verify success, error, timeout, and shutdown paths. Observe direct memory and active Channel counts under appropriate workloads; confirm metrics stabilize per pool behavior rather than expecting "memory always returns to 0." Absence of further leak warnings is not absolute proof of zero leaks, especially under sampling levels.

## 14. Observing production without slowing the system down

A practical strategy balances traceability against overhead:

| Environment | Typical suitable setup |
| --- | --- |
| Local development | `ADVANCED`; `PARANOID` when bounded reproduction is needed |
| CI unit tests | Primarily deterministic `refCnt` and cleanup assertions; optional separate leak-detector suite |
| Staging/soak tests | `ADVANCED`/`PARANOID` under controlled load, keeping sufficient logs/metrics |
| Normal production | Low level with acceptable overhead for the system, per Netty version |
| Production incident | Raise level within a bounded scope/window weighing CPU/memory/logging |

Things to avoid:

- Enabling `PARANOID` across all high-load instances without measuring overhead.
- Putting payloads/tokens/PII or references to large objects inside hints, increasing retention from the hint itself.
- Synchronous logging inside `channelRead` or `decode` for every message/byte.
- Toggling `ResourceLeakDetector.setLevel` repeatedly across different threads.
- Calling `System.gc()`/`Thread.sleep()` in production to "force" warnings.
- Assuming one release inside `channelInactive` covers all existing async tasks: tasks may hold separate retained references.

When raising the detector level for an incident, establish an **end timestamp for collection**, log retention policies, and re-verify the system after restoring normal operational settings.

## 15. TLS, UDP, and codecs can complicate ownership paths

### 15.1. TLS

`SslHandler` can receive ciphertext `ByteBuf`s and emit different plaintext `ByteBuf`s, while producing outbound ciphertext during encryption. Thus traces before/after TLS can involve **multiple resources** and different `ByteBuf` types.

~~~text
Inbound:
transport ciphertext ByteBuf
    -> SslHandler
    -> plaintext ByteBuf
    -> frame decoder
    -> request object

Outbound:
reply object
    -> message encoder
    -> plaintext ByteBuf
    -> SslHandler
    -> ciphertext ByteBuf
    -> transport
~~~

Do not deduce "the inbound ByteBuf is gone in the business handler so it must have leaked": codecs and TLS validly consume inputs and emit new outputs. Track ownership **per resource**, not solely by request ID.

### 15.2. UDP DatagramPacket

In UDP, inbound is usually `DatagramPacket`, a reference-counted holder wrapping a `ByteBuf` payload and sender/recipient metadata. `ReferenceCountUtil.touch(packet,hint)` is helpful for marking ownership of the **entire message holder**. When using `SimpleChannelInboundHandler<DatagramPacket>`, the packet auto-releases by default after the callback; re-sending or keeping `content()` past the callback requires proper retain/copy design.

Never check only `msg instanceof ByteBuf` in a generic handler and forget `DatagramPacket` ownership. UDP preserves datagram boundaries, yet leaks can still happen in custom queues/tasks/encoders.

## 16. Hands-on exercises and self-check questions

**Exercise A — Ownership diagram.** A `ByteBuf` with `refCnt=1` enters handler A; A calls `ctx.fireChannelRead(msg)`, and handler B consumes and releases it. Build an owner table at every step. If A releases right after forwarding, what bugs can occur?

**Exercise B — Does touch retain?** Create `Unpooled.buffer(8)`, call `touch()`, `touch("stage=validated")`, and `ReferenceCountUtil.touch(...)`. Assert `refCnt` stays 1. Then call `release()` and assert 0.

**Exercise C — Reading a leak report.** A warning has final hint `stage=queue-enqueue` with no `stage=queue-dequeue`. List at least three plausible hypotheses, metrics to verify, and a test that can falsify each hypothesis.

**Exercise D — Outbound reject.** Write a `ChannelDuplexHandler.write` that only accepts short-payload `ByteBuf`s. For rejected messages, release and fail `ChannelPromise`. Use `EmbeddedChannel` to verify the future fails, `refCnt=0`, and outbound queue is empty.

**Exercise E — Retained view.** Create a parent `ByteBuf`, take a `retainedSlice`, release parent, and continue reading the view. Then release the view. Why can plain `slice` normally not replace `retainedSlice` when the view outlives the parent?

**Exercise F — Cancelled task.** A handler `retain`s before submitting to an executor; the executor accepts the task yet shuts down before the task runs. Design a task wrapper/cancellation hook guaranteeing release happens once across completion, rejection, cancellation, and shutdown.

**Exercise G — Decoder.** Inside `ByteToMessageDecoder`, you want to emit a zero-copy frame `ByteBuf` downstream. Compare `readSlice(n)` and `readRetainedSlice(n)`; pinpoint the owner after `out.add(frame)` and required tests.

**Exercise H — Staging incident.** A leak occurs in roughly 0.1% of requests. Create a plan to raise leak detection on select staging instances, choose info-sec-safe hints, measure overhead, and define investigation exit criteria.

Self-check questions:

1. Why might the leak detector stay silent even while a queue retains many `ByteBuf`s?
2. How does `ADVANCED` differ from `SIMPLE` in collected info and overhead?
3. Should `PARANOID` always be enabled in production?
4. Does `touch()` increment `refCnt` or release the buffer?
5. Why isn't the last stack trace in a leak report necessarily the leaking line?
6. How does `SimpleChannelInboundHandler<ByteBuf>` auto-release affect echoing?
7. When an outbound handler rejects a write, what must be done besides releasing the message?
8. What should `EmbeddedChannel` unit tests assert to avoid depending on GC?
9. If a task was enqueued yet cancelled before running, does `finally` in the `Runnable` execute?
10. Why can TLS and codecs allocate multiple `ByteBuf`s for a single request?

## 17. Reference-management code review checklist

- [ ] Every `retain`/retained view has a clear owner and releases exactly once.
- [ ] Handlers that only observe and forward **do not release the same handed-over ownership**.
- [ ] Handlers consuming `ByteBuf`/`DatagramPacket` clean up on success/error/timeout.
- [ ] `SimpleChannelInboundHandler` and `MessageToMessageDecoder/Encoder` follow their auto-release contracts.
- [ ] `ByteToMessageDecoder` does not manually release its cumulation buffer.
- [ ] Output derived `ByteBuf`s survive their required lifetime; use `readRetainedSlice` when needed.
- [ ] Duplex handlers rejecting outbound writes release the message and fail the promise.
- [ ] Async executors use bounded queues and clean up on reject/cancel/shutdown.
- [ ] Channel closure has paths to cancel/clean up in-flight requests per their own ownership.
- [ ] `touch(hint)` is placed at useful boundaries without sensitive data.
- [ ] Leak detection level is configured at startup with overhead monitoring.
- [ ] Anti-leak unit tests do not rely on GC/sleeps.
- [ ] `EmbeddedChannel` tests cover before/after `refCnt`, inbound auto-release, outbound echo, and `retainedSlice`.
- [ ] Tests cover exceptions, partial frames, client disconnects, task timeouts, and shutdown.
- [ ] Memory legitimately held by pools is not confused with a proven leak.
- [ ] EventLoop is not blocked by logging/sleeping/waiting during diagnostics.

## 18. References

- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — reference counting, retain, release, ownership, and leak detection.
- [Netty ByteBuf API](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html) — `refCnt`, `retain`, `release`, `touch`, `retainedSlice`.
- [Netty ReferenceCounted API](https://netty.io/4.1/api/io/netty/util/ReferenceCounted.html) — resource lifecycle contract.
- [Netty ReferenceCountUtil API](https://netty.io/4.1/api/io/netty/util/ReferenceCountUtil.html) — `touch(Object,hint)` and `release(Object)`.
- [Netty ResourceLeakDetector API](https://netty.io/4.1/api/io/netty/util/ResourceLeakDetector.html) — detector, levels, and configuration API.
- [Netty ResourceLeakDetector.Level API](https://netty.io/4.1/api/io/netty/util/ResourceLeakDetector.Level.html) — `DISABLED`, `SIMPLE`, `ADVANCED`, `PARANOID`.
- [Netty SimpleChannelInboundHandler API](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html) — auto-release semantics.
- [Netty ByteToMessageDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html) — cumulation and output ownership.
- [Netty ChannelDuplexHandler API](https://netty.io/4.1/api/io/netty/channel/ChannelDuplexHandler.html) — outbound write/promise/flush.
- [Netty EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — testing handlers and ownership.

**Conclusion:** To resolve reference leaks in Netty, first determine **who owns each `ByteBuf` and when ownership transfers or ends**. `ResourceLeakDetector` helps spot unreleased resources; `touch(hint)` marks trace points at pipeline/queue/task boundaries; `EmbeddedChannel` verifies cleanup branches deterministically. Combining these three tools with bounded queue policies, timeouts, cancellation handling, and overhead-bounded production observability is far more reliable than relying solely on a single leak stack trace. The examples follow Netty 4.x APIs and do not replace dedicated Content QA or real integration testing.

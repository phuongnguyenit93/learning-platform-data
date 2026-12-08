# Verifying Event Ordering When Modifying Handlers

In Netty, a `ChannelPipeline` consists of `ChannelHandler`s linked in sequence. Adding, removing, replacing, or moving a handler changes more than a display list: it can **alter the path of inbound and outbound events**, affecting lifecycle callbacks (`handlerAdded`, `handlerRemoved`), codecs, `ByteBuf` ownership, latency, and pending writes. Reasoning merely from handler names in source code makes it easy to bypass an encoder, validate at the wrong stage, or feed an old request through a new protocol mid-stream.

This lesson belongs to the **Handler Design** chapter of module `RUNTIME_NETWORK_ENGINE_NETTY`. The module's goal is building asynchronous Netty clients/servers, understanding `EventLoop`, `Channel`, pipelines, codecs, and TCP/UDP transports; managing `ByteBuf`/reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding blocking the event loop. This lesson focuses on **empirically verifying event order after pipeline mutations**, rather than guessing from code structure.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **handler position order** from **event execution order**, and understand event propagation starting from `HEAD`, `TAIL`, or a specific `ChannelHandlerContext`.
2. Predict inbound (`channelRead`, `channelReadComplete`) and outbound (`write`, `flush`) ordering when calling `addFirst`, `addLast`, `addBefore`, `addAfter`, `remove`, and `replace`.
3. Observe `handlerAdded`/`handlerRemoved` without confusing them with `channelActive`/`channelInactive`.
4. Use `EmbeddedChannel` with an ordered **event trace** to prove how each pipeline mutation changes traversal.
5. Handle tricky edge cases: swapping a handler while callbacks run, tasks already queued on another executor, decoders holding partial frames, or unsettled writes/promises.
6. Preserve `ByteBuf` ownership, load limits, TLS placement, and encoder ordering when hot-swapping handlers.
7. Design protocol-version upgrades with explicit cutover points, rollback options, and regression tests.

**Prerequisites:** familiarity with `ChannelPipeline`, `ChannelHandlerContext`, `ChannelInboundHandlerAdapter`, `ChannelDuplexHandler`, TCP byte streams, `ChannelInitializer`, and `EventLoop`. Examples use the Netty 4.x API, Java, and JUnit 5.

## 2. Three Kinds of Order Never to Conflate

| Kind of order | Example | What to verify |
| --- | --- | --- |
| **Pipeline position** | `HEAD → auth → decoder → business → TAIL` | Current list via `pipeline.names()` or `pipeline.context(name)` |
| **Propagation order** | Inbound passes `auth` before `business`; outbound runs backward toward `HEAD` | Which handlers actually receive `channelRead`, `write`, `flush`? |
| **Temporal order** | `handlerAdded`, `channelRead`, `handlerRemoved` at different points in time | Are callbacks running, tasks queued, or async results finishing late? |

A well-verified mutation answers all three questions. Checking only that `pipeline.names()` contains the new handler name **does not prove** events actually traverse that handler as intended.

### 2.1. Two Event Directions

~~~mermaid
flowchart LR
    S["Socket / transport"] --> H["HEAD"] --> A["A"] --> B["B"] --> C["C"] --> T["TAIL"]
~~~

Assuming A, B, and C are all `ChannelDuplexHandler`s that forward everything:

~~~text
Inbound channelRead / channelReadComplete:
    HEAD -> A -> B -> C -> TAIL

Outbound channel.writeAndFlush(message):
    TAIL -> C -> B -> A -> HEAD

Outbound ctx.writeAndFlush(message) called AT B:
    B-context -> A -> HEAD
    (skips C and does not re-enter B's own write())
~~~

Netty automatically **skips handlers that do not implement the matching event direction**: `ChannelInboundHandlerAdapter` never receives outbound `write`; `ChannelOutboundHandlerAdapter` never receives inbound `channelRead`. A `ChannelDuplexHandler` can observe both if it overrides the corresponding callbacks.

### 2.2. Presence in the Pipeline Does Not Mean Presence on Every Path

Consider the pipeline:

~~~text
HEAD -> tls -> frame -> decoder -> auth -> encoder -> business -> audit -> TAIL
~~~

When `business` calls `ctx.writeAndFlush(reply)`, outbound begins **at `business`'s context** and travels toward HEAD. Handler `audit` toward TAIL will **never see that outbound write**. If external code calls `channel.writeAndFlush(reply)`, outbound starts from TAIL and traverses `audit`. Therefore, any handler-reordering change must verify **every event-emitting callsite**, not just one path.

## 3. Pipeline Mutation Operations and Expected Effects

Netty provides mutation APIs by name, class, or instance; for clarity, the examples below use **unique names**.

| API | Before mutation | After mutation | Expected inbound |
| --- | --- | --- | --- |
| `addFirst("X", handler)` | A, B, C | X, A, B, C | X → A → B → C |
| `addLast("X", handler)` | A, B, C | A, B, C, X | A → B → C → X |
| `addBefore("B", "X", handler)` | A, B, C | A, X, B, C | A → X → B → C |
| `addAfter("B", "X", handler)` | A, B, C | A, B, X, C | A → B → X → C |
| `remove("B")` | A, B, C | A, C | A → C |
| `replace("B", "X", handler)` | A, B, C | A, X, C | A → X → C |

If all handlers are duplex, **outbound from TAIL** runs in the reverse order. However, if a handler **consumes** an event without forwarding, handlers behind it along that direction never receive it. If a decoder buffers bytes awaiting a complete frame, downstream sees no `channelRead` even though the decoder sits in the right place.

### 3.1. Adding a Handler to Protect the Protocol

Initial pipeline:

~~~text
HEAD -> frameDecoder -> commandDecoder -> business -> TAIL
~~~

You want only authorized messages reaching business:

~~~java
pipeline.addBefore("business", "authorize",
    new AuthorizationHandler());
~~~

Structurally, the new order is:

~~~text
HEAD -> frameDecoder -> commandDecoder -> authorize -> business -> TAIL
~~~

Structural order alone is not enough: tests must prove unauthorized requests **never reach business**, authorized requests proceed, and `AuthorizationHandler` never accidentally releases `ByteBuf`/objects still needed by business.

### 3.2. Replacing a Handler for a New Protocol Version

~~~java
pipeline.replace("commandDecoder", "commandDecoderV2",
    new CommandDecoderV2());
~~~

This is not a harmless rename. `CommandDecoderV2` must understand **the bytes/messages arriving after the switch**. If the old decoder is holding a partial frame, swapping mid-frame corrupts the protocol. You need a safe cutover point: after a version-upgrade handshake, after a complete control frame, or after pausing reads and draining all V1 data.

## 4. Lifecycle: Adding/Removing Handlers vs. Active/Inactive Channels

Key callbacks:

| Callback | Reported event | What it does not mean |
| --- | --- | --- |
| `handlerAdded(ctx)` | Handler attached to pipeline/context and add callback ran | A TCP client just connected or a request arrived |
| `handlerRemoved(ctx)` | Handler removed/replaced from pipeline and remove callback ran | Channel just closed or all of handler's async work finished |
| `channelRegistered(ctx)` | Channel registered with `EventLoop` | Business protocol is ready |
| `channelActive(ctx)` | Channel active at transport level | TLS handshake / application handshake completed |
| `channelRead(ctx, msg)` | Message dispatched to handler's position | It represents one full TCP request |
| `channelInactive(ctx)` | Channel no longer active | Handler's external non-Netty resources are automatically cleaned up |

If a handler is added **after the Channel is already active**, it normally **does not receive a replay** of past `channelRegistered`/`channelActive` events. Logic needing current state must inspect `ctx.channel().isActive()` or receive state explicitly during setup rather than waiting for an old event to fire again.

When `handlerAdded`/`handlerRemoved` execute depends on Channel registration state and the context's executor. For handlers on separate executors, scheduling a callback does not mean it finished on the thread calling `addLast`/`remove`. Always **record traces and check the right executor** when strict temporal ordering matters.

### 4.1. Diagram of Replacing a Handler on an Open Connection

~~~mermaid
sequenceDiagram
    participant Admin as Control / management
    participant Loop as Channel EventLoop
    participant P as ChannelPipeline
    participant Old as Handler V1
    participant New as Handler V2
    Admin->>Loop: execute(changeTask)
    Loop->>P: replace("protocol", "protocol-v2", V2)
    P-->>Old: handlerRemoved(ctx) per lifecycle
    P-->>New: handlerAdded(ctx) per lifecycle
    Note over P: Simplified diagram: exact order<br/>depends on callbacks/executors
    Loop->>P: Next incoming data hits pipeline
    P->>New: channelRead(msg) if event reaches new position
~~~

This diagram shows **causal relationships**, not an exact ordering contract between lifecycle callbacks when custom executors are involved. Pipeline mutations must be verified under your project's Netty version, transport, and execution conditions, rather than relying on diagrams to assume V1 finished all work.

## 5. Verification Tool: Ordered Event Traces

A simple and effective technique is writing a handler that records **handler name, callback, and event direction** into a list. Run the exact same stimulus before and after mutating the pipeline, and assert the recorded trace matches expectations.

### 5.1. Inbound and Outbound Recorder Handler

~~~java
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;
import java.util.List;

final class EventRecorder extends ChannelDuplexHandler {
    private final String id;
    private final List<String> trace;

    EventRecorder(String id, List<String> trace) {
        this.id = id;
        this.trace = trace;
    }

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        trace.add("added:" + id);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        trace.add("removed:" + id);
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        trace.add("in:" + id);
        ctx.fireChannelRead(msg); // Transfer ownership, do not release.
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        trace.add("complete:" + id);
        ctx.fireChannelReadComplete();
    }

    @Override
    public void write(ChannelHandlerContext ctx,
                      Object msg,
                      ChannelPromise promise) {
        trace.add("out:" + id);
        ctx.write(msg, promise); // Preserve exact promise.
    }

    @Override
    public void flush(ChannelHandlerContext ctx) {
        trace.add("flush:" + id);
        ctx.flush();
    }
}
~~~

This is a recorder for **deterministic testing**, not a production logging handler. `ArrayList` is not thread-safe; it fits single-threaded `EmbeddedEventLoop` tests without external executors or concurrent writers. In multi-executor environments, use traces with correlation IDs/timestamps, proper concurrent structures, or a linearized collector; **never deduce callback ordering solely from unsynchronized log lines**.

### 5.2. Why Record readComplete, write, and flush Too?

Suppose A, B, and C each use a recorder and forward everything:

~~~text
Expected after one inbound + outbound pass:
in:A
in:B
in:C
complete:A
complete:B
complete:C
out:C
out:B
out:A
flush:C
flush:B
flush:A
~~~

`channelReadComplete` is a separate event signaling the end of a read batch, not request end. `write` and `flush` are also separate; tracking only `channelRead` will miss a handler that **swallows flush**, leaving clients without replies.

## 6. Complete Unit Test with EmbeddedChannel and JUnit 5

`EmbeddedChannel` injects inbound/outbound events directly without real sockets. The test below is self-contained with the recorder and three scenarios: initial pipeline, mid-pipeline insertion, and removal/replacement. Handler names are explicit for clean assertions.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PipelineMutationOrderTest {

    static final class Recorder extends ChannelDuplexHandler {
        final String name;
        final List<String> events;

        Recorder(String name, List<String> events) {
            this.name = name;
            this.events = events;
        }

        @Override
        public void handlerAdded(ChannelHandlerContext ctx) {
            events.add("added:" + name);
        }

        @Override
        public void handlerRemoved(ChannelHandlerContext ctx) {
            events.add("removed:" + name);
        }

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            events.add("in:" + name);
            ctx.fireChannelRead(msg);
        }

        @Override
        public void channelReadComplete(ChannelHandlerContext ctx) {
            events.add("complete:" + name);
            ctx.fireChannelReadComplete();
        }

        @Override
        public void write(ChannelHandlerContext ctx,
                          Object msg,
                          ChannelPromise promise) {
            events.add("out:" + name);
            ctx.write(msg, promise);
        }

        @Override
        public void flush(ChannelHandlerContext ctx) {
            events.add("flush:" + name);
            ctx.flush();
        }
    }

    private static EmbeddedChannel channel(List<String> events) {
        EmbeddedChannel ch = new EmbeddedChannel();
        ch.pipeline()
            .addLast("A", new Recorder("A", events))
            .addLast("B", new Recorder("B", events))
            .addLast("C", new Recorder("C", events));
        return ch;
    }

    // Run one inbound then outbound pass, capturing event trace.
    private static List<String> round(
            EmbeddedChannel ch, List<String> events) {
        events.clear(); // Discard prior handlerAdded events before pass.

        assertTrue(ch.writeInbound(
            Unpooled.copiedBuffer("i", StandardCharsets.UTF_8)));
        ByteBuf inbound = ch.readInbound();
        assertNotNull(inbound);
        try {
            assertEquals("i", inbound.toString(StandardCharsets.UTF_8));
        } finally {
            inbound.release(); // Test owns message from inbound queue.
        }

        assertTrue(ch.writeOutbound(
            Unpooled.copiedBuffer("o", StandardCharsets.UTF_8)));
        ByteBuf outbound = ch.readOutbound();
        assertNotNull(outbound);
        try {
            assertEquals("o", outbound.toString(StandardCharsets.UTF_8));
        } finally {
            outbound.release();
        }

        return new ArrayList<>(events);
    }

    private static List<String> order(String... names) {
        List<String> expected = new ArrayList<>();
        for (String name : names) {
            expected.add("in:" + name);
        }
        for (String name : names) {
            expected.add("complete:" + name);
        }
        for (int i = names.length - 1; i >= 0; i--) {
            expected.add("out:" + names[i]);
        }
        for (int i = names.length - 1; i >= 0; i--) {
            expected.add("flush:" + names[i]);
        }
        return expected;
    }

    @Test
    void originalPipelineHasForwardInboundAndReverseOutbound() {
        List<String> events = new ArrayList<>();
        EmbeddedChannel ch = channel(events);
        try {
            assertEquals(order("A", "B", "C"), round(ch, events));
            assertNotNull(ch.pipeline().context("A"));
            assertNotNull(ch.pipeline().context("B"));
            assertNotNull(ch.pipeline().context("C"));
            // Do not rely on EmbeddedChannel's internal handler names;
            // asserting on callback trace is what matters.
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void addBeforeChangesBothDirections() {
        List<String> events = new ArrayList<>();
        EmbeddedChannel ch = channel(events);
        try {
            events.clear();
            ch.pipeline().addBefore("B", "X", new Recorder("X", events));
            assertTrue(ch.pipeline().get("X") instanceof Recorder);
            assertEquals(order("A", "X", "B", "C"),
                round(ch, events));
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void removeAndReplaceChangeOnlySubsequentTraversal() {
        List<String> events = new ArrayList<>();
        EmbeddedChannel ch = channel(events);
        try {
            // Initial order.
            assertEquals(order("A", "B", "C"), round(ch, events));

            events.clear();
            ch.pipeline().remove("B");
            assertTrue(events.contains("removed:B"));
            assertNull(ch.pipeline().get("B"));
            assertEquals(order("A", "C"), round(ch, events));

            events.clear();
            ch.pipeline().replace("C", "D", new Recorder("D", events));
            assertTrue(events.contains("removed:C"));
            assertTrue(events.contains("added:D"));
            assertNull(ch.pipeline().get("C"));
            assertNotNull(ch.pipeline().get("D"));
            assertEquals(order("A", "D"), round(ch, events));
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

**Understanding the tests:**

- `writeInbound(...)` pushes a `ByteBuf` along the inbound path, and recorders forward it to TAIL. Because no business handler consumes it, `EmbeddedChannel` keeps the message in its inbound queue; `writeInbound` returns `true`, and the test reads and `release()`s it.
- `writeOutbound(...)` starts from TAIL and emits `write`/`flush` toward HEAD. With no encoder altering data, the final outbound `ByteBuf` still contains `"o"`.
- `round(...)` clears handler-addition logs to compare only **this test pass's** events.
- After `addBefore("B", "X", ...)`, inbound runs A → X → B → C; outbound runs C → B → X → A.
- After `remove("B")`, subsequent passes skip B. After `replace("C","D",...)`, subsequent passes traverse D; removing/replacing never "rewinds time" to alter callbacks that already completed.
- `handlerAdded` and `handlerRemoved` appear synchronously in the test because this `EmbeddedChannel` pipeline uses no custom handler executors. With custom executors, do not assume they complete immediately on the mutating thread.
- `finishAndReleaseAll()` cleans up remaining queued messages. Both `ByteBuf`s pulled out in `round` are released by the test.

**Note on asserting names:** `pipeline.names()` may contain `EmbeddedChannel`'s internal handlers or vary slightly across versions. To test only application handlers, check explicitly assigned names or inspect `context("A")`/`context("B")`; the lesson's focus is **the callback trace**, not a rigid absolute-position name list.

### 6.1. Which Test Catches Dropped Events?

If you edit `Recorder.channelRead(...)` to **omit** `ctx.fireChannelRead(msg)`, downstream recorders never see `in:...`; `round` also finds no message in the inbound queue, failing the assertion. For reference-counted messages, intentionally blocking an event requires releasing according to ownership.

If you edit `Recorder.write(...)` to **omit** `ctx.write(msg, promise)`, the outbound buffer disappears and the promise hangs. When intentionally rejecting outbound writes, fail the promise and release the message properly.

If you omit `ctx.flush()` in `flush(...)`, writes may not appear in the outbound queue when the test expects them. That is why traces must record both events.

## 7. Self-Verification with Before/After Event Diagrams

~~~mermaid
flowchart TB
    Before["Before: A → B → C"] --> M["addBefore(B, X)"]
    M --> After["After: A → X → B → C"]
    After --> In["Next inbound:<br/>A → X → B → C"]
    After --> Out["Next outbound from TAIL:<br/>C → B → X → A"]
    In --> Assert["Compare trace against expected order"]
    Out --> Assert
~~~

A reliable verification workflow:

1. **Record baseline state.** Capture handler list, handler types, attached executors, and write/read callsites.
2. **Choose clear stimuli.** For pure propagation tests, use one inbound `ByteBuf` and one outbound `ByteBuf`. For protocol tests, use both valid and malformed frames.
3. **Predict the sequence.** Write down the expected `in:X`, `out:X`, `flush:X` sequence before running.
4. **Capture the real trace.** Collect at callbacks rather than just inspecting pipeline lists.
5. **Diff and explain discrepancies.** Did a handler swallow an event, did a decoder accumulate bytes, did `ctx.write` start from another position, or was an exception unforwarded?
6. **Verify ownership and outcomes.** Are inbound/outbound `ByteBuf`s valid? Did promises/futures settle? Are queues leaking?
7. **Re-verify after mutation.** Trigger fresh events after mutating; never cite pre-mutation callbacks as evidence for the new order.

## 8. Mutating Handlers While Events Are In Flight: The Hardest Boundary

While event A is traversing the pipeline, a handler can be swapped right after a callback starts. Never assume a structural mutation turns an in-flight event into a brand-new event routed through every new handler.

### 8.1. Risks to Recognize

- An already-started callback on the old handler **is not automatically canceled** just because the handler was removed.
- A request may have been decoded under protocol V1 while the outbound handler just swapped to V2; replies could be encoded in the wrong version unless coordinated.
- Tasks queued before mutation but executed afterward may observe a different pipeline/state than when enqueued.
- If a handler uses a separate `EventExecutorGroup`, its execution does not necessarily finish in lockstep with pipeline updates on the Channel EventLoop.
- `handlerRemoved` does not automatically cancel HTTP/JDBC/CPU tasks already dispatched by the old handler to other executors.

### 8.2. Mutating on the Channel EventLoop

To reduce races, run pipeline mutations on the Channel's coordinating executor instead of letting arbitrary management threads modify structure concurrently with state:

~~~java
Channel ch = ...;  // Channel to update, belonging to a Netty server.
ch.eventLoop().execute(() -> {
    if (!ch.isActive()) {
        return;
    }

    ChannelPipeline pipeline = ch.pipeline();
    if (pipeline.context("protocol-v1") != null) {
        pipeline.replace("protocol-v1", "protocol-v2",
            new ProtocolV2Handler());
    }
});
~~~

`ProtocolV2Handler` is application-supplied. This **pattern puts the mutation onto the EventLoop**, yet does not by itself guarantee safety if partial frames exist, handlers use custom executors, or async V1 tasks are still in flight. Those cases require **quiesce/drain** mechanisms and a verifiable protocol cutover boundary rather than merely calling `replace(...)`.

### 8.3. When Can We Say the Upgrade Is "Complete"?

"`replace(...)` returned" and "all subsequent requests run under V2" are two very different guarantees. For the latter, define:

- **Cutover point:** after a specific control frame, when in-flight V1 requests reach 0, or after an upgrade ACK.
- **Reads/writes:** controllably pause accepting new requests without stalling bytes of the current frame.
- **State migration:** copy/transfer session info, auth state, counters, or stream state from the old handler.
- **Failure path:** if V2 initialization fails, retain V1 or close the connection per policy—never leave a half-assembled pipeline.
- **Verification:** test requests before and after the cutover; verify messages, wire formats, ownership, futures, and ensure no V1 callbacks run past the cutover (if required by contract).

## 9. Decoder Holding a Partial Frame: Never Swap Mid-Frame

With TCP, one message can span multiple reads. `ByteToMessageDecoder` and related decoders accumulate partial bytes. Swapping handlers **after receiving a length prefix yet before the full payload arrives** raises two questions: who owns the remaining bytes, and what wire format does the new decoder expect?

~~~text
TCP protocol V1:
  [4 byte length][payload]

Already read:
  [00 00 00 06][ABC...]   (missing remaining payload bytes)

Uncoordinated mutation:
  replace(V1 decoder, V2 decoder)

Risk:
  Remaining V1 bytes may be emitted/handled per old lifecycle;
  V2 may misinterpret incoming bytes under the new format.
~~~

Never assume Netty **always discards** unhandled bytes when removing a decoder; some decoders fire accumulated bytes downstream upon removal. Inspect the exact decoder class contract, define **protocol boundaries**, and write unit/integration tests for the transition.

**Safer policy:** swap decoders only after receiving **a complete control frame** confirming the version upgrade; never trigger `replace` mid-decode. If bytes in one buffer must be parsed under two formats, build an explicit **stateful negotiation decoder** designed for that handoff instead of ad-hoc hot-swapping.

### 9.1. Testing at Complete Frame Boundaries

With a pipeline using `LineBasedFrameDecoder`, test:

~~~text
1) Send "HELLO\n", prove V1 handler processed it.
2) Wait until zero V1 messages/tasks are pending.
3) Replace V1 protocol handler with V2 (keeping framing intact).
4) Send new "HELLO\n", prove V2 handler processes it.
5) Send invalid frame, verify V2 error policy and outbound output.
~~~

Meanwhile, a test sending `"HEL"`, swapping the decoder, and sending `"LO\n"` must be treated as a **high-risk edge case** without assuming arbitrary behavior; your migration design must explicitly decide whether to preserve, reject, or close the connection.

## 10. Outbound Ordering and Write Origin After Mutation

Mutating handlers can impact outbound paths in surprising ways, especially when protocol/business handlers call `ctx.writeAndFlush(...)` instead of `channel.writeAndFlush(...)`.

Suppose:

~~~text
HEAD -> wireMetrics -> encoder -> business -> outboundAudit -> TAIL
~~~

If `business` calls:

~~~java
ctx.writeAndFlush(reply);
~~~

The event travels from **`business`'s context** toward HEAD. `outboundAudit` sits behind `business` toward TAIL, so it is **never invoked**. Move audit via:

~~~java
pipeline.remove("outboundAudit");
pipeline.addBefore("business", "outboundAudit",
    new OutboundAuditHandler());
~~~

For writes **issued after the mutation completes under proper coordination**, outbound from `business` passes through audit before reaching `encoder` and `wireMetrics`. However, avoid abusing `remove` + `add` on a **stateful handler instance** without accounting for `handlerRemoved`, `handlerAdded`, and pending state. To keep a position while swapping implementations, use `replace` where appropriate and verify state handoff.

### 10.1. Do Not Lose ChannelPromise

A `ChannelDuplexHandler` observing outbound traffic must forward both message and promise:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx,
        Object msg,
        ChannelPromise promise) {
    recordOutbound(msg); // Lightweight metric; never advance readerIndex.
    ctx.write(msg, promise);
}

@Override
public void flush(ChannelHandlerContext ctx) {
    ctx.flush();
}
~~~

If you need to **block** a protocol-disallowed message, fail the promise and release the data if the handler still owns it:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx,
        Object msg,
        ChannelPromise promise) {
    if (deny(msg)) {
        ReferenceCountUtil.release(msg);
        promise.tryFailure(
            new IllegalArgumentException("Outbound rejected"));
        return;
    }
    ctx.write(msg, promise);
}
~~~

`recordOutbound` and `deny` are application-implemented functions; import `ChannelPromise`/`ReferenceCountUtil` accordingly. Never return from `write` leaving the message and promise dangling. A successful write Future is also **not** a business ACK from the client.

## 11. ByteBuf Ownership When Adding, Removing, or Replacing Handlers

A mutation can change which handler owns a message. Swapping an observing handler with a **consuming** handler that does not forward is especially hazardous.

| Situation | Ownership rule |
| --- | --- |
| `ChannelInboundHandlerAdapter` audits and calls `fireChannelRead(msg)` | Transfers ownership to next handler; never release the same reference |
| Handler receives and consumes `ByteBuf` without forwarding | Call `release()` on every branch once finished |
| `SimpleChannelInboundHandler<ByteBuf>` | Auto-releases accepted inbound messages by default; echoing usually needs `retain()` for outbound |
| `ChannelDuplexHandler.write` forwards | `ctx.write(msg,promise)`; downstream takes ownership, do not release |
| Duplex handler rejects write | Release its owned message and fail the promise |
| Replacing decoder mid-frame | Check decoder cumulation/lifecycle contract; never touch its internal buffer directly |
| Async task holds buffer after handler is removed | Bounded copy or `retain`/`release`; cleanup responsibility **never transfers automatically** to the new handler |

### 11.1. Wrong Example: Both Forwarding and Releasing

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    ReferenceCountUtil.release(msg); // WRONG: double-ownership/double-release.
}
~~~

The receiver may hit `IllegalReferenceCountException` or read freed memory. If the new handler only needs `readableBytes()`, inspect the size **without advancing the reader index** and forward immediately.

### 11.2. What If the Old Handler Dispatched Async Tasks?

When the old handler submitted async tasks retaining data, `handlerRemoved` does not guarantee those tasks stopped. Use **cancellation tokens**, generation/version IDs, deadlines, and explicit resource cleanup. If a V1 task completes after the pipeline switched to V2, the system must define whether that result is valid, whether it encodes as V1 or V2, or whether to discard/close; that rule belongs to the protocol contract.

Store a **protocol generation** per Channel, stamp request IDs/versions on arrival, and re-verify in completion callbacks. When the protocol mandates response order, **reorder or serialize** replies rather than relying on executor completion order.

## 12. EventLoop, Executors, and "Events Happen in Order"

Netty normally binds a Channel to one EventLoop; most I/O callbacks for that Channel run sequentially on that EventLoop when no custom executor is attached. This makes propagation predictable in single-threaded tests, yet **does not guarantee** all handlers execute on the same thread when using a custom `EventExecutorGroup`.

~~~mermaid
flowchart LR
    E["Channel EventLoop"] --> A["Handler A"]
    E --> Q["Queue to separate executor"]
    Q --> B["Handler B: offloaded"]
    B --> C["Callback completes on executor"]
    E --> D["Handler C and other tasks"]
~~~

Extra details to verify when custom executors are present:

- `handlerAdded`/`handlerRemoved` may be scheduled on the context's executor; never infer lifecycle completion from the return timing of the API call.
- Handlers on the same Channel can span executor boundaries; event propagation gets queued rather than running as synchronous Java calls across handlers.
- `CompletableFuture` or downstream services can finish **out of arrival order**.
- Mutable state must be updated on the state-owning executor or under explicit synchronization.
- If a blocking callback stalls the EventLoop, **all Channels on that EventLoop** slow down; never run blocking operations in `handlerAdded` or `handlerRemoved` during mutation.
- An event recorder backed by `ArrayList` is unsafe for measuring concurrency; use thread-safe collectors and correlation IDs to deduce causal order across executors.

### 12.1. Recording Executor Context for Debugging

~~~java
@Override
public void handlerAdded(ChannelHandlerContext ctx) {
    boolean onChannelLoop =
        ctx.channel().eventLoop().inEventLoop();
    boolean onMyExecutor =
        ctx.executor().inEventLoop();

    recordLifecycle("added", onChannelLoop, onMyExecutor);
}
~~~

`recordLifecycle` is application metrics/logging. If the handler has a dedicated executor, `onChannelLoop` is not necessarily true; `onMyExecutor` reveals the callback's execution context. Never rely solely on `Thread.currentThread().getName()` as proof of ownership, because thread names depend on configuration.

## 13. TLS, UDP, and Backpressure During Hot-Swaps

### 13.1. TLS Handlers Are Not Ordinary Codecs to Move Around Arbitrarily

In TCP/TLS, inbound normally looks like:

~~~text
socket ciphertext -> SslHandler -> frameDecoder -> messageDecoder
                   -> auth/protocol -> business
~~~

Outbound from business flows backward through encoders and `SslHandler` to the socket. Moving `SslHandler` behind application frame decoders feeds ciphertext to the decoder and fails. Replacing the TLS handler mid-handshake or while TLS records are in flight corrupts security state and drops data. TLS/certificate updates should align with connection lifecycle policies rather than treating `replace("tls", ...)` as safe by default.

`channelActive` does not prove TLS handshake success; `SslHandler.handshakeFuture()` or TLS events reflect handshake status per API. If swapping protocol handlers after handshake, cut over only at a verified post-handshake boundary rather than assuming all buffered bytes are already application frames.

### 13.2. UDP: Inbound Events Carry DatagramPacket

With `NioDatagramChannel`, handlers receive `DatagramPacket` containing a `ByteBuf` payload plus sender/recipient addresses, not raw TCP `ByteBuf`s. Mutation tests must send **the matching message type** and verify `sender()` is preserved when forwarding. UDP preserves datagram boundaries without guaranteeing delivery or order; never infer "one datagram = completed business transaction."

When swapping UDP decoders, ensure the new protocol distinguishes packet versions and handles mismatched versions per policy; never blindly attach TCP stream frame decoders to `DatagramPacket`.

### 13.3. Backpressure When Pausing Reads for Pipeline Changes

`Channel.isWritable()`, `channelWritabilityChanged()`, `WriteBufferWaterMark`, and in-flight counts help decide whether to accept more work. However:

- `AUTO_READ=false` only stops automatic transport read requests; it **does not purge** bytes already buffered by the kernel or pipeline.
- With manual `ctx.read()`, ensure a clear resume path as queues drain so connections never stall forever.
- Pausing reads also does not finish already-dispatched async tasks; drain or cancel by protocol generation.
- Never call `Thread.sleep()`, `Future.get()`, or `sync()` on an EventLoop just to "wait for the handler swap to finish."
- Cap queues, frame lengths, and transition windows, especially against clients sending half a frame to pin old sessions.

## 14. Common Pitfalls When Modifying Handlers

| Symptom | Common misconception | How to verify/fix |
| --- | --- | --- |
| New handler sees fewer events than expected | Upstream handler consumed messages or codec lacks a complete frame | Trace both sides; check `fireChannelRead` and framing |
| Added encoder yet outbound bypasses it | Encoder sits behind the `ctx.write` callsite | Trace outbound from callsite, fix handler position |
| `handlerAdded` ran but no `channelActive` | Handler added after Channel was already active | Inspect current state instead of waiting for history replay |
| V1 callbacks still appear in logs after removal | Callback was running, in flight, or already queued before swap | Tag request/generation IDs; drain per policy |
| Swapping decoder breaks next request | Old decoder held partial frame or V2 expects different wire format | Swap only at verified frame/protocol boundaries |
| Write future hangs after mutation | Outbound handler swallowed `write` or forgot promise | Assert future settlement and ownership in tests |
| Client receives no reply | `flush` blocked or encoder bypassed | Trace `write`/`flush` and inspect outbound bytes |
| `IllegalReferenceCountException` | Old/new handler double-released on forward or kept freed buffer | Audit retain/release per ownership |
| Handler state mixed across connections | Unsafe sharing of mutable instance | Per-Channel instances or properly designed `@Sharable` |
| Race appears only in production | Tests ran on one executor while production uses custom executors | Run concurrent multi-executor integration tests |
| CPU/latency spikes during dynamic reconfig | Blocking mutation callbacks or heavy sync logging | Keep lifecycle callbacks brief; measure event loop lag |
| TLS fails right after pipeline change | Wrong TLS/codec order or swapped mid-handshake/in-flight records | Never hot-swap TLS blindly; track handshake state |
| UDP packet arrives at new protocol missing sender | Adapter transformed `ByteBuf` and dropped packet metadata | Test `DatagramPacket.sender()` and ownership |

## 15. Pre-Deployment Verification Checklist for Mutations

### 15.1. Deterministic Unit Tests

- [ ] Assert `pipeline.context(name)` before/after `addBefore`, `addAfter`, `remove`, `replace`.
- [ ] Assert `channelRead`/`channelReadComplete` traces in inbound order.
- [ ] Assert `write`/`flush` traces in outbound order from **the exact write origin**.
- [ ] Assert `handlerAdded`/`handlerRemoved` for handlers relying on lifecycle hooks.
- [ ] Test a handler **consuming** an event to verify downstream handlers are not invoked.
- [ ] Test rejected writes: promise fails and `ByteBuf` never leaks.
- [ ] Test `ByteBuf` forwarding and releasing with zero double-releases.
- [ ] Test frame splitting/coalescing when decoders precede business handlers.
- [ ] Test protocol swaps after complete frames and half-frame handling when migration is required.
- [ ] For TLS/UDP, test exact ordering and matching message types.

### 15.2. Integration Tests and Operations

- [ ] Real TCP tests with multiple Channels verifying state isolation and non-blocking EventLoops.
- [ ] Tests with multiple concurrent async callbacks per Channel completing out of order.
- [ ] Rollback tests when V2 fails to initialize or incoming requests are incompatible.
- [ ] Tests for slow consumers, outbound queue limits, and manual-read resumption.
- [ ] Tests for shutdown/reconnect when a Channel closes while a mutation task is queued.
- [ ] Metrics tagged with Channel ID (logs/traces), protocol generation, event type, and swap latency.
- [ ] Bounded logging so observability itself never stalls the EventLoop.

`EmbeddedChannel` proves **propagation logic** and event relationships under test-driven stimuli; it **does not prove** real network scheduler timings, real TLS handshake correctness, kernel TCP byte chunking, or CPU contention across multiple EventLoops. Those require integration and soak tests.

## 16. Exercises with Guided Solutions

### Exercise A — Predict the Arrows

Pipeline: `A → B → C`; all three are pass-through `ChannelDuplexHandler`s. Insert `X` immediately after `A`, then send one inbound message and one outbound write from TAIL. Write out the order.

**Hint:** After `addAfter("A","X",...)`: inbound A → X → B → C; outbound C → B → X → A. `channelReadComplete` also flows inbound, while `flush` flows outbound.

### Exercise B — A Consuming Handler

Override `channelRead` on B to handle messages **without forwarding**. Inbound traverses A, B, C. Does C receive `channelRead`? Who owns `ByteBuf`? What changes if B only audits and forwards?

**Hint:** C never receives events consumed by B; B must release the message when consuming. When B forwards, C receives the event and ownership transfers onward.

### Exercise C — Swapping Handlers Between Requests

A line-protocol server handles `"UPGRADE\n"` in V1. After sending the UPGRADE success reply, you want to replace `ProtocolV1Handler` with `ProtocolV2Handler`. Describe the cutover point, in-flight requests, response format, and how to prove V2 receives the exact first post-upgrade request.

**Hint:** Never call `replace` while the decoder holds a partial frame; coordinate protocol state and drain V1 requests before cutting over at a complete boundary.

### Exercise D — ctx.write from Mid-Pipeline

Pipeline: `A → B → C`. Handler B calls `ctx.writeAndFlush(msg)`, while external code calls `channel.writeAndFlush(msg)`. List which outbound handlers receive each message. Why is checking `pipeline.names()` insufficient to verify auditing?

**Hint:** From B's context, outbound goes toward A, skipping C and B's own outbound lookup; from Channel/Tail, outbound traverses C → B → A.

### Exercise E — Automated Verification

Extend `PipelineMutationOrderTest` to add handler `Y` via `addFirst` and handler `Z` via `addAfter("C",...)`. Assert the full `in`, `complete`, `out`, `flush` sequence. Then remove `Y`, replace `Z` with `Z2`, and re-run. Never assert only the handler name list.

### Exercise F — Races and Async Work

Handler V1 submits a backend query; before the result returns, the pipeline switches to V2. The V1 task finishes 300 ms later. Propose a generation ID, reply-sending conditions, data ownership rules, and cancellation policy. If V2 uses a different wire format, how must old replies be encoded?

**Hint:** There is no universal default: you must specify the protocol upgrade and in-flight semantics explicitly; calling `replace` alone is insufficient.

### Exercise G — TLS and Backpressure

If swapping an auth handler after TLS handshake completes, what conditions must you verify? If a slow client's outbound queue is full, should you keep accepting unbounded new requests during the swap?

**Hint:** Verify handshake completion, frame boundaries, in-flight requests, `Channel.isWritable()`, queue caps, and pause/resume policies.

## 17. Self-Assessment Checklist

You have mastered this lesson when you can answer:

1. Why might two adjacent handlers in a pipeline not receive the same number of `channelRead` calls?
2. Which direction does `channelReadComplete` travel, and is it TCP EOF?
3. How does the callsite of `ctx.writeAndFlush` affect outbound handlers placed after it?
4. Does `handlerAdded` replay `channelActive` for a newly added handler when the Channel is already active?
5. What happens if you remove a handler while its async task still holds a `ByteBuf`?
6. Why is a test asserting only `pipeline.names()` insufficient?
7. What propagation order does `EmbeddedChannel` prove, and what classes of races require real executors/sockets?
8. When swapping decoders mid-frame, where must you verify cumulation ownership?
9. Why must `ChannelPromise` be forwarded or settled when an outbound event is blocked?
10. What conditions must hold to call a protocol upgrade **business-safe**, rather than merely "the new pipeline is installed"?

**Conclusion:** Modifying handlers safely does not stop at `addBefore`/`replace` returning successfully. You must verify **callback ordering**, **message paths and types**, **lifecycles**, **ownership**, **in-flight work**, and **protocol cutover points** with explicit traces and concrete assertions.

## 18. References

- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html) — Channel, pipeline, EventLoop, inbound/outbound handlers.
- [`ChannelPipeline` API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html) — `addBefore`, `addAfter`, `remove`, `replace`, `names`, and event order.
- [`ChannelHandlerContext` API](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html) — context-relative propagation and handler-bound executors.
- [`ChannelHandler` API](https://netty.io/4.1/api/io/netty/channel/ChannelHandler.html) — `handlerAdded`, `handlerRemoved`, and lifecycle contracts.
- [`ChannelInboundHandlerAdapter` API](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandlerAdapter.html) — forwarding inbound events.
- [`ChannelDuplexHandler` API](https://netty.io/4.1/api/io/netty/channel/ChannelDuplexHandler.html) — inbound/outbound hooks.
- [`ChannelPromise` API](https://netty.io/4.1/api/io/netty/channel/ChannelPromise.html) — completion contract for outbound operations.
- [`ByteToMessageDecoder` API](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html) — decoder cumulation and lifecycle.
- [`EmbeddedChannel` API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — simulating pipelines and verifying events.
- [Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — managing `ByteBuf` and ownership.

*Scope note:* Content and examples are based on the Netty 4.x API family. Tests reflect pass-through pipeline expectations on `EmbeddedChannel`; run them against your project's actual dependencies. Specialized Content QA and advanced integration/security testing remain for subsequent workflow steps.

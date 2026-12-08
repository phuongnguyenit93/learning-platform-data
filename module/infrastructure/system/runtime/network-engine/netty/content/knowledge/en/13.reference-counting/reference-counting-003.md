# Identifying the Data Owner at Each Pipeline Stage

## 1. Who must release a ByteBuf when a message passes through five handlers?

Suppose a client sends a TCP frame. Netty reads bytes from the socket and injects a **ByteBuf** into the connection's **ChannelPipeline**. A frame decoder extracts the payload, a handler observes metrics, a handler validates the message, and a business handler sends a response.

At each step there are questions to answer:

- Is the current handler merely **borrowing the data to observe it**, or has it **accepted ownership responsibility**?
- When calling **ctx.fireChannelRead(msg)**, has it transferred processing responsibility to the next handler?
- When **swallowing a message** without forwarding it, who must release it?
- When sending a **ByteBuf** back via **ctx.writeAndFlush(...)**, who frees the memory if the write succeeds or fails?
- If a task processes data **after the inbound callback returns**, how must the reference be kept?

In Netty, the answer cannot simply be "whichever handler created it releases it" or "the last handler always releases." **Ownership must be tracked across every handoff point.** A ByteBuf may have been transferred to another handler, retained via `retain`, replaced by a new object, or released by a codec before the business handler ever sees the message.

This is the lesson **"Identifying the Data Owner at Each Pipeline Stage"**, part of the **Reference Management** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module. The module scope covers building asynchronous network clients/servers with **EventLoop, Channel, ChannelPipeline, codecs, TCP/UDP**; managing **ByteBuf, reference counting, backpressure, TLS**, testing with **EmbeddedChannel**, and avoiding operations that block the EventLoop.

### Learning objectives

After this lesson, you can:

1. Explain how **ownership transfer** differs from **retaining to keep an extra reference**.
2. Determine which handler must release when a message is **forwarded, consumed, dropped, transformed, queued, or written**.
3. Distinguish the contracts of **ChannelInboundHandlerAdapter**, **SimpleChannelInboundHandler**, **ByteToMessageDecoder**, **MessageToMessageDecoder**, and outbound handlers.
4. Write code that passes a ByteBuf across pipeline stages without causing **leaks**, **double releases**, or **IllegalReferenceCountException**.
5. Properly use **retainedSlice / retainedDuplicate / readRetainedSlice**, and distinguish data-bearing objects from **ByteBufHolder**.
6. Test ownership with **EmbeddedChannel** and establish a diagnostic workflow applicable when production direct memory grows.

## 2. Two concepts that must be separated: reference count and ownership

**Reference count (refCnt)** is the mechanism tracking the lifecycle of Netty objects using **ReferenceCounted**, typically ByteBuf and ByteBufHolder. For a ByteBuf allocated in the usual way:

~~~text
Allocator creates ByteBuf:   refCnt ≈ 1
retain():                    refCnt increments by 1
release():                   refCnt decrements by 1
When refCnt reaches 0:       underlying resource is eligible to be freed
~~~

**Ownership** is a responsibility convention in code: *who is allowed to use the object right now, who must forward it, and who is responsible for releasing it when no longer needed*. Reference count is the runtime mechanism supporting that convention; **the `refCnt` number alone does not tell you the name of the handler owning the data**.

### Operation concepts

| Concept | Practical meaning | Example |
| --- | --- | --- |
| **Borrow / observe** | Only reads data within the currently permitted scope, does not take long-term ownership | Recording metrics from `readableBytes` then forwarding |
| **Transfer** | Hands current processing/release responsibility to the receiver | `ctx.fireChannelRead(msg)`, `ctx.write(msg, promise)` |
| **Retain** | Creates/holds an additional valid reference for ongoing work | `msg.retain()` before an auto-release callback finishes |
| **Release** | Returns a reference the current party is responsible for managing | `ReferenceCountUtil.release(msg)` when dropping |
| **Copy** | Creates an independent data region with its own ownership | `ByteBuf.copy()` or creating `byte[]` |
| **Consume** | Finishes message processing at the handler | `SimpleChannelInboundHandler` auto-release |

A proper mental picture:

~~~text
                Handler A
                  |
           owns ByteBuf
                  |
       +----------+-----------+
       |                      |
    Forward              Finish locally
       |                      |
       v                      v
 fireChannelRead(msg)       release(msg)
       |
       v
  Handler B takes responsibility
~~~

**Do not release after transferring ownership**, unless you still own **a separate reference** that you previously retained and now need to return that separate reference.

### Reference balance formula

For a reference-counted object currently having one valid ownership:

\[
\text{final refCnt} =
\text{initial refCnt}
+ \text{number of valid retains}
- \text{number of released references}.
\]

At the end of a message's lifecycle with no remaining users, all references must be returned. This is a conceptual model; **derived ByteBufs** may share a reference count with their parent or use a separate parent-retention mechanism, so do not assume **every Java object has an independent counter**.

**refCnt = 0** means you must not continue accessing the object as if it were alive. The common error when violating this is **IllegalReferenceCountException**. With some operations, double release or use-after-free can also surface as corrupted data or bugs that only appear under load.

## 3. Starting point: transport pushes ByteBuf into the inbound pipeline

For a TCP server using **ServerBootstrap.childHandler(...)**, each accepted SocketChannel has its own pipeline. During a read cycle, Netty's transport may allocate or obtain a ByteBuf from an allocator, fill it with read data, and fire the event:

~~~java
ctx.fireChannelRead(inboundByteBuf);
~~~

From that point onward, the inbound pipeline must have a clear ownership path. The transport does not wait for the business handler to send the object back before cleaning up the memory. A handler either:

- **Forwards** the message to the next inbound context; or
- **Consumes** the message locally and releases it per contract; or
- **Transforms** it into one or more new objects while handling input ownership; or
- **Intentionally retains** it past the callback using a dedicated reference.

### Tracking ownership of a request

~~~mermaid
flowchart TD
    T["Transport creates inbound ByteBuf"] --> M["MetricsHandler observes only"]
    M -->|fireChannelRead: transfer ownership| D["FrameDecoder receives ByteBuf"]
    D -->|consume/cumulate input| F["New or derived frame ByteBuf"]
    F --> V["Validator receives frame"]
    V -->|Valid: forward| B["BusinessHandler receives frame"]
    V -->|Invalid: drop + release| X["Message released"]
    B -->|Consume / send to outbound| W["writeAndFlush or release"]
    W --> O["Outbound pipeline / transport"]
    O --> R["Release per outbound contract"]
~~~

The diagram emphasizes **responsibility**, without promising that every codec always allocates new memory. A decoder may produce a **derived ByteBuf sharing memory** or an independent object; that choice determines whether retaining is needed and who releases.

## 4. Case 1 — ChannelInboundHandlerAdapter observes and then forwards

A handler measuring raw received bytes before the frame decoder:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class InboundByteMeter extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            int size = ((ByteBuf) msg).readableBytes();
            // Send value to a non-blocking counter/metric.
            System.out.println("Inbound bytes: " + size);
        }

        // Transfer the same message and handling rights to the next inbound handler.
        ctx.fireChannelRead(msg);
        // Do not release(msg) after the line above.
    }
}
~~~

**ChannelInboundHandlerAdapter** does not automatically release inbound objects for you when overriding **channelRead(...)**. If the handler only observes, it must usually call **ctx.fireChannelRead(msg)** to continue the pipeline.

### Double release bug when both forwarding and releasing

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    // WRONG: ownership has already been handed to the next handler.
    ReferenceCountUtil.release(msg);
}
~~~

Depending on whether downstream handlers run synchronously or via another executor, the message may already have been released once, causing the trailing release to fail; or the next handler may access already-freed memory.

### When can you release after forwarding?

Only when the handler **retained an extra separate ownership** and is releasing **that exact ownership**, rather than releasing on behalf of the receiver. This requires explicit design and is usually unnecessary for a synchronous observer like `InboundByteMeter`.

**Quick rule:** *If you forward an existing reference, do not release that reference yourself*.

## 5. Case 2 — Handler actively drops or stops propagation

A validator may reject a message based on a size limit. It **does not call `fireChannelRead`**, because it does not want other handlers to see the message. It thereby becomes the final party responsible for releasing the message it owns.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

final class FrameSizeGuard extends ChannelInboundHandlerAdapter {
    private final int maxBytes;

    FrameSizeGuard(int maxBytes) {
        this.maxBytes = maxBytes;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (!(msg instanceof ByteBuf)) {
            // Reject wrong message type while owning it.
            ReferenceCountUtil.release(msg);
            ctx.fireExceptionCaught(
                new IllegalArgumentException("Expected ByteBuf"));
            return;
        }

        ByteBuf frame = (ByteBuf) msg;
        if (frame.readableBytes() > maxBytes) {
            int actual = frame.readableBytes(); // Read before release.
            ReferenceCountUtil.release(frame);
            ctx.fireExceptionCaught(new IllegalArgumentException(
                "Frame too large: " + actual));
            return;
        }

        // Valid: responsibility transfers to the next inbound handler.
        ctx.fireChannelRead(msg);
    }
}
~~~

**ReferenceCountUtil.release(msg)** is a convenient way to free a reference-counted object, including a `ByteBuf` or `ByteBufHolder`. If `msg` is not `ReferenceCounted`, this method typically does nothing.

### Why extract information before releasing?

If you call **frame.readableBytes()** after releasing `frame` to `refCnt=0`, the code may access an object that is no longer valid. Some implementations might still return a value, but you must not rely on that behavior. Capture any metadata needed for logging or error reporting **before releasing**; never dump payloads after release.

### Dropping does not always mean closing the Channel

The decision to drop a frame, return an error message, close the connection, or continue must be based on the protocol. When TCP framing is broken, continuing to read can cause the decoder to lose synchronization. With an independently decoded message that is merely invalid at the business level, you can return an error response without closing the connection. **Ownership** and **error policy** are two separate concerns; both must be handled.

## 6. Case 3 — SimpleChannelInboundHandler auto-releases after callback

**SimpleChannelInboundHandler<I>** defaults to **autoRelease=true**. If a message matches the type accepted by the handler, Netty calls **channelRead0(ctx, msg)** and then **releases the message after the callback completes**, even if the callback throws an exception via the corresponding handling path.

Example of a handler that only reads a ByteBuf and responds with a new String:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.nio.charset.StandardCharsets;

final class AckHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        String text = msg.toString(StandardCharsets.UTF_8);
        // New String holds no reference to ByteBuf.
        ctx.writeAndFlush("ACK:" + text + "\n")
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

        // Do not release(msg): SimpleChannelInboundHandler will do it.
    }
}
~~~

At the end of **channelRead0**, **inbound ownership is returned by the base class**. The handler should only keep **an independently copied String/byte[]** or a properly retained reference if it wants to continue using it after the callback.

### Trap: forwarding a message from SimpleChannelInboundHandler without retain

~~~java
final class BrokenForward
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        ctx.fireChannelRead(msg); // WRONG if autoRelease=true.
    }
}
~~~

The handler forwarded the same reference to the next step, yet **SimpleChannelInboundHandler** will **auto-release `msg` when `channelRead0` returns**. When downstream needs the message later, the reference may already have been freed.

A correct way when you must use `SimpleChannelInboundHandler` to forward:

~~~java
final class RetainingForward
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // Retain for downstream since base class will release inbound reference.
        ctx.fireChannelRead(msg.retain());
    }
}
~~~

**Reference count timeline** in the normal case:

~~~text
Inbound ByteBuf entering handler:  refCnt=1
msg.retain():                      refCnt=2
Downstream receives reference      (has right to consume/release)
SimpleChannelInboundHandler
 auto-releases inbound reference   refCnt decrements by 1
Downstream releases last           refCnt reaches 0
~~~

Note: **ctx.fireChannelRead(...)** may invoke downstream immediately on the same call stack; downstream may release the message **before** the method returns. Final `refCnt` increments/decrements must still balance, and you should not assume log ordering guarantees all calls occur sequentially on one thread or at one fixed instant.

### Should you disable autoRelease?

**SimpleChannelInboundHandler** has a constructor allowing you to change `autoRelease` in Netty 4.1. Use it only when you genuinely want to manage the lifecycle manually across every branch; otherwise, keeping the default `autoRelease=true` reduces errors. Disabling `autoRelease` and forgetting to release causes leaks, while keeping `autoRelease=true` and manually releasing can cause double releases.

## 7. Case 4 — Decoder transforms input into new output

In a pipeline, a decoder can:

1. **Hold/cumulate** bytes not yet forming a complete frame.
2. **Consume input** and emit one or more new messages.
3. **Share memory** of the input with the output via slices or derived buffers.
4. **Create new objects** such as Strings or non-reference-counted POJOs.

Never apply a blanket rule like "a decoder always returns the same ByteBuf" or "a decoder always copies."

### 7.1. ByteToMessageDecoder: who owns cumulation?

**ByteToMessageDecoder** is a stateful handler that accumulates bytes across multiple TCP reads. When the input is insufficient to form a frame, it holds those bytes via its internal mechanism. The business handler **has not received frame ownership yet** because no frame has been emitted.

A custom decoder can use **getInt(readerIndex())** to peek at the length, and once enough bytes arrive, consume the header and emit output:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import java.util.List;

final class LengthPayloadDecoder extends ByteToMessageDecoder {
    private static final int MAX_PAYLOAD = 1024;

    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf in, List<Object> out) {
        if (in.readableBytes() < Integer.BYTES) {
            return;
        }

        int length = in.getInt(in.readerIndex());
        if (length < 0 || length > MAX_PAYLOAD) {
            throw new CorruptedFrameException(
                "Invalid payload length: " + length);
        }
        if (in.readableBytes() < Integer.BYTES + length) {
            return; // Do not advance readerIndex when data is incomplete.
        }

        in.skipBytes(Integer.BYTES);
        // Output is a derived buffer with validly retained ownership.
        out.add(in.readRetainedSlice(length));
    }
}
~~~

**Why `readRetainedSlice`?** The output shares memory with the received data, yet holds a valid retained reference so it survives after the decoder cleans up the cumulation buffer. Plain **readSlice(length)** does not add ownership; if the decoder subsequently releases cumulation, the output view may no longer be valid.

### 7.2. MessageToMessageDecoder manages input itself

**MessageToMessageDecoder<I>** normally calls **decode(...)** and then automatically releases the input message. Therefore, if the output still shares the same `ByteBuf` with the input, you must retain a reference:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToMessageDecoder;
import java.util.List;

final class PassRetainedView extends MessageToMessageDecoder<ByteBuf> {
    @Override
    protected void decode(ChannelHandlerContext ctx, ByteBuf msg,
                          List<Object> out) {
        // Input will be released by the decoder framework after decode.
        out.add(msg.retainedDuplicate());
    }
}
~~~

Mistake:

~~~java
@Override
protected void decode(ChannelHandlerContext ctx, ByteBuf msg,
                      List<Object> out) {
    out.add(msg); // WRONG: auto-releasing input after decode corrupts output.
}
~~~

If the decoder constructs an entirely new **String** from the ByteBuf, the framework can release the input after decoding without affecting the String. Responsibility falls on the decoder whenever it **returns a view or object that still references the source memory**.

### 7.3. One input can produce multiple outputs

**LengthFieldBasedFrameDecoder** or a custom decoder can receive a ByteBuf containing multiple frames and emit multiple outputs. Each reference-counted output must have valid ownership **specific to that message**. Never allow two downstream handlers to assume they both own **the exact same single reference** if each will release it independently.

For text protocols, **StringDecoder** is an example that transforms a ByteBuf frame into a String, and Strings do not need Netty release. Downstream of `StringDecoder`, reference-counting responsibility for the **old ByteBuf input** has already been handled by the decoder per its contract.

## 8. Case 5 — Handler wants to keep ByteBuf past the callback

This is where ownership is most frequently lost. A handler receives a ByteBuf, schedules an **asynchronous** task, and returns. If upstream/framework auto-releases the inbound buffer when the callback finishes, the later task may access a buffer whose `refCnt` is already 0.

### 8.1. Wrong: capturing ByteBuf without retaining

~~~java
final class BrokenAsyncHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    private final java.util.concurrent.Executor worker;

    BrokenAsyncHandler(java.util.concurrent.Executor worker) {
        this.worker = worker;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        worker.execute(() -> {
            // WRONG: msg may already be auto-released before task runs.
            useBytes(msg);
        });
    }

    private void useBytes(ByteBuf bytes) {
        System.out.println(bytes.readableBytes());
    }
}
~~~

### 8.2. Safer for small payloads: copy into independent data

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    byte[] snapshot = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), snapshot);

    try {
        businessPool.execute(() -> {
            String result = doBusiness(snapshot); // Does not retain original ByteBuf.
            ctx.executor().execute(() -> {
                if (ctx.channel().isActive()) {
                    ctx.writeAndFlush(result + "\n");
                }
            });
        });
    } catch (java.util.concurrent.RejectedExecutionException rejected) {
        ctx.close();
    }
}
~~~

This is an illustrative snippet: **businessPool** is an executor with bounded threads and queue, and **doBusiness(byte[])** is an application business function. Copying incurs memory/CPU cost, yet ownership is easy to reason about: when the callback ends, the base class releases the source ByteBuf; **byte[] snapshot** is independent data managed by the task.

**Do not copy unbounded large payloads** under overload. Validate frame size, limit outstanding work, and manage timeouts.

### 8.3. Retain when keeping ByteBuf instead of copying

When avoiding copies of large data and needing to keep the ByteBuf, you can create a retained view:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf retained = msg.retainedDuplicate();
    try {
        businessPool.execute(() -> {
            try {
                // Only access retained while the reference is still valid.
                String result = processBytes(retained);
                ctx.executor().execute(() -> {
                    if (ctx.channel().isActive()) {
                        ctx.writeAndFlush(result + "\n");
                    }
                });
            } finally {
                retained.release(); // Task returns its own reference.
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException rejected) {
        retained.release(); // Task did not accept work; caller returns reference.
        ctx.close();
    }
}
~~~

**Required invariant:** If submission succeeds, the **task** is responsible for releasing the reference it received in **finally**. If submission is rejected **before the task accepts ownership**, the handler must release the reference it just retained. Neither branch may leave both releasing the same reference or neither releasing it.

This snippet assumes **businessPool.execute** has standard executor semantics: once a task is accepted, the executor is responsible for running it; when the executor shuts down or cancels queued tasks, the application must have a policy to complete and free resources for unrun tasks. If controlled shutdown is required, design a task wrapper and clean up when draining the queue.

**Note:** Do not call **ByteBuf.release** after a task has transferred that very ByteBuf to the outbound pipeline, because ownership has transferred onward again. The example above converts the data into an **independent String** and then releases the ByteBuf inside the task.

### Async does not mean thread-safe

Derived buffers can share physical memory. **Retaining only keeps memory alive; it does not automatically create an immutable snapshot or thread synchronization**. If sender and receiver concurrently mutate a ByteBuf region across different threads, data races still occur. When stable data is required, choose copy or enforce strict no-concurrent-write rules and exclusive access rights.

## 9. Case 6 — Sending an inbound ByteBuf to outbound

A TCP echo server wants to return the exact received payload. There are two common patterns, depending on the inbound handler type.

### 9.1. SimpleChannelInboundHandler with auto-release

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class EchoAutoRelease
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // Create outbound ownership since base class will auto-release inbound.
        ctx.writeAndFlush(msg.retainedDuplicate())
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}
~~~

**retainedDuplicate()** creates a view with independent indices per the API and a valid retained reference for sending. Inbound auto-releases the original reference after the callback; the outbound pipeline manages the reference passed via write. Every write success/failure branch must conclude ownership via the pipeline/transport mechanism.

### 9.2. ChannelInboundHandlerAdapter transferring ownership directly

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelFutureListener;

final class EchoTransfer extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // No auto-release in base class; hand message to outbound.
        ctx.writeAndFlush(msg)
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

        // Do not release(msg) after writeAndFlush.
    }
}
~~~

Here the handler receives and **transfers ownership of the exact same object to outbound**, needing no `retain` just to forward. This pattern only fits outbound message types that the pipeline/transport knows how to handle, such as a valid TCP ByteBuf. If outbound is a String, a **StringEncoder** is needed on the corresponding outbound path.

### 9.3. Should a Future listener release ByteBuf?

Usually **no**. When calling **ctx.writeAndFlush(buf)**, ownership has been handed to the outbound pipeline; the pipeline is responsible on write completion or failure per the message contract. Wrong example:

~~~java
ByteBuf outbound = msg.retainedDuplicate();
ctx.writeAndFlush(outbound).addListener(done -> {
    outbound.release(); // WRONG: outbound already received this ownership.
});
~~~

Listeners are for observing **ChannelFuture**, updating metrics, or handling errors. Only release in a listener if you genuinely hold **a separate reference retained for another purpose**, and have a clear balancing plan for that reference.

## 10. Case 7 — Outbound handler receiving (msg, promise)

On the outbound path, a **ChannelOutboundHandlerAdapter** receives the call:

~~~java
void write(ChannelHandlerContext ctx, Object msg,
           ChannelPromise promise) throws Exception;
~~~

**Promise** reports the outcome of a write operation attached to the Channel. Ownership and completion must be handled **together yet without conflating them**.

| Handling branch | Message ownership | Promise |
| --- | --- | --- |
| **Forward: `ctx.write(msg,promise)`** | Transfers to the next outbound handler | Pass promise unchanged; downstream completes it |
| **Reject before forwarding** | Handler releases message if reference-counted | Handler calls `tryFailure(cause)` |
| **Encode into new object** | Codec releases input per contract; output forwarded | Completion tied to output/transport |
| **Perform custom operation** | Ensure resources are cleaned up | Complete only after the actual operation finishes |

Example guard rejecting a ByteBuf exceeding a limit:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;

final class OutboundSizeGuard extends ChannelOutboundHandlerAdapter {
    private final int maxBytes;

    OutboundSizeGuard(int maxBytes) {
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
        ByteBuf bytes = (ByteBuf) msg;
        int length = bytes.readableBytes(); // Read before release.
        if (length > maxBytes) {
            ReferenceCountUtil.release(msg);
            promise.tryFailure(new IllegalArgumentException(
                "Outbound frame too large: " + length));
            return;
        }
        // Valid: hand off original message and promise to earlier part of pipeline.
        ctx.write(msg, promise);
    }
}
~~~

**Do not write the following:**

~~~java
ctx.write(msg, promise);
promise.setSuccess(); // WRONG: transport may not have finished writing.
ReferenceCountUtil.release(msg); // WRONG: ownership already transferred.
~~~

After forwarding, the handler no longer has the right to mark success or release the transferred reference. Calling **trySuccess/setSuccess** prematurely creates a false success state and can mask subsequent write errors.

### MessageToMessageEncoder auto-releases input

**MessageToMessageEncoder<I>** normally auto-releases the input after encoding, similar to `MessageToMessageDecoder`. If an encoder wants to re-emit **the exact input ByteBuf** or a view sharing the same memory, it must retain a valid ownership:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToMessageEncoder;
import java.util.List;

final class HeaderEncoder extends MessageToMessageEncoder<ByteBuf> {
    @Override
    protected void encode(ChannelHandlerContext ctx, ByteBuf msg,
                          List<Object> out) {
        ByteBuf header = ctx.alloc().buffer(Integer.BYTES);
        header.writeInt(msg.readableBytes());
        out.add(header);                  // New output: ownership to pipeline.
        out.add(msg.retainedDuplicate()); // Output view with retain.
        // Framework auto-releases input msg after encode.
    }
}
~~~

The illustrative encoder can produce **two ByteBuf outputs** for a single write request: a header and a payload. Do not assume a single `ByteBuf` always corresponds to one logical frame. In production, control size, allocation failures, and cleanup paths when the encoder throws an exception mid-way through creating multiple outputs; prefer Netty-provided codec handlers where suitable.

## 11. ByteBufHolder: release the container or release the content?

Some Netty messages are **not directly a ByteBuf**, but a **ByteBufHolder** containing a ByteBuf. Examples:

- UDP's **DatagramPacket**.
- Certain **HTTP** messages such as `HttpContent`, `FullHttpRequest` per the specific API.
- Application wrappers implementing `ByteBufHolder`.

**ByteBufHolder** implements `ReferenceCounted` and normally **delegates its lifecycle to its ByteBuf content**. When an inbound handler owns the packet, it must normally **release the packet (holder)** or let `SimpleChannelInboundHandler` auto-release it, **without also releasing `packet.content()` separately**.

Example UDP handler replying with the same payload to the sender's address:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.DatagramPacket;

final class DatagramEcho
        extends SimpleChannelInboundHandler<DatagramPacket> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, DatagramPacket packet) {
        ByteBuf payloadForReply = packet.content().retainedDuplicate();
        DatagramPacket response =
            new DatagramPacket(payloadForReply, packet.sender());
        ctx.writeAndFlush(response)
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        // SimpleChannelInboundHandler auto-releases inbound packet.
        // Outbound pipeline manages response ownership.
    }
}
~~~

Here the response data **shares memory** with the inbound packet's content, yet holds a valid retained reference. The handler does not manually release `response` immediately after `writeAndFlush`. If `response` is no longer needed afterward, the transport cleans it up per outbound pipeline semantics.

**A successful UDP `writeFuture` does not prove the datagram reached the peer.** Delivery and protocol-level ACKs are separate from `DatagramPacket` ownership.

### Rule to avoid double release with holders

~~~java
ReferenceCountUtil.release(packet);
// Do not also call packet.content().release() for the same ownership.
~~~

If the application intentionally **retains the content separately** and keeps it after the packet is released, it must release **that separately retained reference** when done. Do not treat the holder and its content as two completely unrelated resources.

## 12. Derived buffers: shared memory does not mean simple shared ownership

Netty provides APIs to create views over the same data:

| API | Advances source buffer index? | Allocates new payload memory? | Ownership to watch |
| --- | --- | --- | --- |
| **slice(index,length)** | No | No | Does not auto-retain |
| **readSlice(length)** | Yes, `readerIndex` advances | No | Does not auto-retain |
| **duplicate()** | No | No | Does not auto-retain |
| **retainedSlice(index,length)** | No | No | Keeps valid reference for view |
| **readRetainedSlice(length)** | Yes, `readerIndex` advances | No | Keeps valid reference for view |
| **retainedDuplicate()** | No | No | Keeps valid reference for view |
| **copy(...)** | Usually no for index/length overload | Yes, copies data | New ByteBuf needs independent release |

**Do not use unretained `slice` or `duplicate`** to store in a queue that will be processed after the parent might be released. Conversely, do not retain a view used strictly synchronously inside a callback when the parent is guaranteed to remain alive and ownership is not transferred out.

### Ownership example via retainedSlice

~~~java
ByteBuf parent = Unpooled.copiedBuffer(
    "HEADERPAYLOAD", StandardCharsets.UTF_8);
ByteBuf payload = null;
try {
    payload = parent.retainedSlice(6, 7);
    // Here payload has a valid retained reference.
    System.out.println(payload.toString(StandardCharsets.UTF_8));
} finally {
    parent.release();
    if (payload != null) {
        payload.release();
    }
}
~~~

**HEADER** is 6 bytes and **PAYLOAD** is 7 bytes. Both parent and derived view are released once per their respective ownerships in the example. Different implementations may organize reference counters across parent/view differently, so **do not use individual object `refCnt`s to measure user count by inferring internal class structure**; follow the retain/release contract instead.

### clear, readerIndex, and release are not the same

- **readerIndex(...)**, **writerIndex(...)**, **clear()**, and **discardReadBytes()** modify **logical read/write state**, not reference ownership.
- **release()** decrements the **reference count**; once the resource is freed, the object is no longer valid.
- **retainedSlice()** does not copy the payload; if threads/handlers mutate the same memory region, data can still be altered.

Do not use **clear()** as a way to free a buffer, and do not use **release()** to mean "finished reading one frame while still needing the ByteBuf."

## 13. Sample pipeline: marking ownership at every stage

Consider a server receiving 4-byte length-field TCP frames, processing the payload as a String, and returning **ACK**:

~~~text
TCP socket
  |
  v
[1] Transport pushes ByteBuf into pipeline
  |   current owner: inbound pipeline
  v
[2] InboundByteMeter
  |   borrows only to measure -> fireChannelRead
  |   ownership transfers onward, no release
  v
[3] LengthPayloadDecoder
  |   holds/cumulates raw bytes
  |   when complete -> readRetainedSlice creates retained frame
  |   decoder manages original buffer
  v
[4] StringDecoder
  |   converts ByteBuf frame -> String
  |   decoder manages releasing source frame
  v
[5] BusinessHandler<String>
  |   consumes String (no Netty refCnt)
  |   creates new String response
  v
[6] StringEncoder (outbound)
  |   String -> new ByteBuf
  |   output message transfers to transport
  v
[7] Transport handles write/flush
      completes ChannelPromise and cleans up outbound ByteBuf
~~~

### A mandatory review table for complex code

| Stage | Input | Who manages input afterward? | Output | Who manages output? |
| --- | --- | --- | --- | --- |
| Transport → observer | Raw ByteBuf | Observer only forwards; next step is responsible | Same ByteBuf | Next inbound |
| Observer → frame decoder | Raw ByteBuf | Decoder/cumulation | 0..N ByteBuf frames | Downstream receiving each frame |
| Frame → String decoder | Frame ByteBuf | Decoder frees per contract | String | Business handler |
| Business → encoder | String | No Netty refCnt needed | Response ByteBuf | Outbound pipeline |
| Encoder → transport | ByteBuf | Transport/channel handles after write | Bytes on socket | Kernel/network; unrelated to JVM refCnt |

In code reviews, add columns for **"autoRelease?"**, **"retained?"**, **"async boundary?"**, **"where does failure path release?"**, and **"how does ownership end?"**. For a multi-codec pipeline, this is a simple tool for spotting leaks before running code.

### Trap when replacing a message

A validator allocates **a new ByteBuf** to replace the input and forwards it. If the old input is not forwarded and no handler/framework auto-release cleans it up, the validator **must release the old input**; at the same time, the new output must have its ownership handed off properly:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (!(msg instanceof ByteBuf)) {
        ReferenceCountUtil.release(msg);
        return;
    }
    ByteBuf input = (ByteBuf) msg;
    ByteBuf normalized = null;
    try {
        normalized = ctx.alloc().buffer(input.readableBytes());
        normalized.writeBytes(
            input, input.readerIndex(), input.readableBytes());
        ByteBuf forwarded = normalized;
        normalized = null; // Mark ownership transferred BEFORE calling downstream.
        ctx.fireChannelRead(forwarded);
    } finally {
        ReferenceCountUtil.release(input); // Old input was not forwarded.
        if (normalized != null) {
            normalized.release(); // If failed before transfer.
        }
    }
}
~~~

The example assumes this handler **truly owns `input`**, and the call **ctx.fireChannelRead(forwarded)** transfers ownership to downstream. Setting **normalized = null before calling downstream** is crucial: downstream may free the output and throw an exception during the call; in that case `finally` must not release the already-transferred output again. In production, handle errors properly without swallowing exceptions and avoid unbounded large allocations/copies.

## 14. Testing ownership with EmbeddedChannel

**EmbeddedChannel** executes a pipeline in memory, allowing you to inspect input/output data and **refCnt** across handling branches. It does not open real TCP sockets, yet is well suited for catching **double releases, leaks, and buffer handoff bugs** at the handler level.

### 14.1. Testing forward and consume

**OwnershipForwardTest.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import static org.junit.jupiter.api.Assertions.*;

class OwnershipForwardTest {
    @Test
    void forwardedByteBufIsReleasedByFinalConsumer() {
        AtomicInteger count = new AtomicInteger();
        EmbeddedChannel channel = new EmbeddedChannel(
            new ChannelInboundHandlerAdapter() {
                @Override
                public void channelRead(
                        ChannelHandlerContext ctx, Object msg) {
                    ctx.fireChannelRead(msg); // Transfer ownership.
                }
            },
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    assertEquals("PING",
                        msg.toString(StandardCharsets.UTF_8));
                    count.incrementAndGet();
                    // Base class will auto-release input.
                }
            }
        );
        ByteBuf input = Unpooled.copiedBuffer(
            "PING", StandardCharsets.UTF_8);
        try {
            channel.writeInbound(input);
            assertEquals(1, count.get());
            assertEquals(0, input.refCnt());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**What the test proves:** The first handler only forwards. The last handler consumes and auto-releases. If the first handler also released after forwarding, the test would throw a reference count error or cause incorrect behavior.

### 14.2. Testing drop and release

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OwnershipDropTest {
    @Test
    void droppedMessageHasNoDownstreamOwner() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new ChannelInboundHandlerAdapter() {
                @Override
                public void channelRead(
                        ChannelHandlerContext ctx, Object msg) {
                    ReferenceCountUtil.release(msg);
                    // No fireChannelRead: message was dropped.
                }
            }
        );
        ByteBuf input = Unpooled.buffer(1, 1).writeByte(42);
        try {
            channel.writeInbound(input);
            assertEquals(0, input.refCnt());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Similar tests should be written for **validator rejections** and **outbound failures**. Every non-forwarding branch must prove **no forgotten reference remains**.

### 14.3. Testing echo with inbound auto-release

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.*;

class OwnershipEchoTest {
    @Test
    void retainedEchoSurvivesInboundAutoRelease() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new EchoAutoRelease());
        ByteBuf inbound = Unpooled.copiedBuffer(
            "ECHO", StandardCharsets.UTF_8);
        ByteBuf outbound = null;
        try {
            channel.writeInbound(inbound);
            outbound = channel.readOutbound();
            assertNotNull(outbound);
            assertEquals("ECHO",
                outbound.toString(StandardCharsets.UTF_8));
            assertNull(channel.readOutbound());
        } finally {
            if (outbound != null) {
                outbound.release(); // Test owns the object readOutbound returned.
            }
            channel.finishAndReleaseAll();
        }
        assertEquals(0, inbound.refCnt());
    }
}
~~~

In this test, **EchoAutoRelease** must create a `retainedDuplicate` because the inbound base class auto-releases the message. The test obtains the outbound ByteBuf from **readOutbound()**, so the test itself must release it.

### 14.4. Testing outbound rejection and Promise completion

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OwnershipOutboundTest {
    @Test
    void rejectedWriteReleasesBufferAndFailsFuture() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new OutboundSizeGuard(2));
        ByteBuf outbound = Unpooled.buffer(3, 3);
        outbound.writeBytes(new byte[] {1, 2, 3});
        try {
            ChannelFuture future = channel.writeAndFlush(outbound);
            channel.runPendingTasks();
            assertTrue(future.isDone());
            assertFalse(future.isSuccess());
            assertTrue(future.cause()
                instanceof IllegalArgumentException);
            assertEquals(0, outbound.refCnt());
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void successfulForwardLeavesReleaseToFinalOwner() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new OutboundSizeGuard(4));
        ByteBuf input = Unpooled.buffer(2, 2);
        input.writeBytes(new byte[] {9, 8});
        ByteBuf output = null;
        try {
            ChannelFuture future = channel.writeAndFlush(input);
            channel.runPendingTasks();
            assertTrue(future.isSuccess());
            output = channel.readOutbound();
            assertNotNull(output);
            assertEquals(2, output.readableBytes());
        } finally {
            if (output != null) {
                output.release();
            }
            channel.finishAndReleaseAll();
        }
        assertEquals(0, input.refCnt());
    }
}
~~~

**Note when reading results:** `EmbeddedChannel` futures may complete immediately in memory. The test verifies the handler's ownership and completion contract, **not that a peer received bytes over TCP/UDP**. An integration test must use real sockets when verifying transport, TLS, close, or backpressure.

## 15. Leak detection: aids discovery, does not replace ownership review

Netty provides **ResourceLeakDetector** to help spot **ByteBufs that were not properly released**. When an appropriate monitoring level is enabled in a test environment, Netty can log warnings like **LEAK: ByteBuf.release() was not called before it's garbage-collected**.

Key points to understand:

- The leak detector **may use sampling**, so not every leak appears immediately.
- An object still referenced in a queue will not become eligible for GC, yet can still be a **system-level retention/memory leak**.
- The stack trace in a warning is a clue to locate the allocation/access path; it does not automatically prove which handler ultimately owned the message.
- Detailed tracking levels have **overhead**; do not enable them unconditionally in high-load production.

Example JVM option commonly used when running tests:

~~~text
-Dio.netty.leakDetection.level=paranoid
~~~

**paranoid** is suitable for finding leaks in controlled tests; it is not recommended as a default for high-load systems. Run tests across multiple branches (success, reject, timeout, exception, close), combined with **direct memory, allocator, pending queue, and Channel count** metrics.

### A systematic leak investigation workflow

1. Identify the **message type** being retained: raw ByteBuf, derived frame, DatagramPacket, HttpContent, or outbound buffer.
2. Trace the **actual handler path** for that message; remember **ctx.writeAndFlush** travels from the current context backward toward `HeadContext`.
3. Record **every `retain` site** and **every `release` site**; are there exceptions, timeouts, rejected tasks, or mid-flight Channel closures?
4. Check whether a decoder creates a **slice** and emits it downstream after the input is auto-released.
5. Use `EmbeddedChannel` to isolate handlers and assert **refCnt=0 once the lifecycle ends**.
6. Once unit tests pass, run integration tests with real sockets, slow clients, many connections, TLS, and shutdown scenarios.

**Do not "patch a leak" by scattering more `release` calls randomly.** A misplaced release can turn a memory leak into a more dangerous use-after-release or double release.

## 16. How do backpressure, EventLoop, and lifecycle affect ownership?

### When a peer reads slowly

A TCP Channel can generate responses faster than the peer reads them. In that case, the outbound pending queue holds many `ByteBuf`s, `ChannelPromise`s, and listeners. From a reference-counting perspective, messages **have not been freed because they are still owned by the pipeline/queue**. This can be valid briefly, yet becomes a resource problem if the queue grows unboundedly.

Therefore, you need to:

- Limit **pending message count and total bytes** at the application layer.
- Monitor **Channel.isWritable()**, **WriteBufferWaterMark**, and **channelWritabilityChanged(...)**.
- Throttle producers, reject, or close overloaded Channels per policy.
- Set timeouts/deadlines, handle write failures, and clean up application-managed tasks/queues.

**Calling release on a ByteBuf still owned by the outbound queue** is not a backpressure solution: you will invalidate memory belonging to an incomplete operation.

### When a handler offloads work

If a handler needs to keep a ByteBuf until a task in a business executor finishes, it must properly **retain/copy** before the inbound callback returns. If the task is rejected, times out, or is cancelled, cleanup must run. Adding more EventLoops does not solve an unbounded work queue.

### When a Channel closes

Closing a Channel can fail pending writes and trigger cleanup per the transport contract. However, the application may still hold **ByteBufs in Maps, Lists, queues, or business futures**. Netty cannot free separate references that the application retained and forgot to release.

Shutdown design needs to consider:

1. Stopping acceptance of new requests / stopping reads per policy.
2. Draining or rejecting queued work with a deadline.
3. Completing necessary business promises/futures.
4. Releasing **all application-owned ByteBufs** remaining in queues/caches.
5. Closing Channels and shutting down `EventLoopGroup`/business executors in the proper order.

### When TLS is present

**SslHandler** sits in the child pipeline to decrypt ciphertext and encrypt plaintext. It manages its internal ByteBufs per its contract. Business handlers normally see plaintext data **after SslHandler**, yet ownership still follows the rules: don't release on forward, release or let base class auto-release on consume, retain/copy on offload.

**TCP `connectFuture` success** does not mean **TLS handshake success**. A `ChannelFuture` only reflects its respective operation and has nothing to do with deciding which handler releases a `ByteBuf`.

## 17. Stage-by-stage Pipeline ownership review checklist

Before merging code, for **each handler receiving a ByteBuf/ByteBufHolder**, answer:

| Question | If the answer is "yes" | What to verify |
| --- | --- | --- |
| Does the handler only observe? | Yes | Does it call `fireChannelRead` and **not release**? |
| Does the handler consume/drop? | Yes | Does it **release** current ownership (or auto-release) on every branch? |
| Does the handler create new output? | Yes | Is the old input cleaned up, and does the new output have a clear owner? |
| Is the output a slice/duplicate? | Yes | Is a retained view needed to survive after input release? |
| Is the handler a `SimpleChannelInboundHandler`? | Yes | Is `autoRelease=true` factored into the refCnt balance? |
| Is the handler a `MessageToMessageDecoder/Encoder`? | Yes | Is input auto-release accounted for when emitting memory-sharing output? |
| Is there an async boundary? | Yes | Is retain/copy done before callback return and released on task completion/rejection? |
| Is there an outbound write? | Yes | Are ownership and promise transferred without premature release/`setSuccess`? |
| Is there a `ByteBufHolder`? | Yes | Is the holder released once, avoiding extra content release? |
| Are there error/timeout/shutdown branches? | Yes | Do queues/tasks/caches still retain any unreturned references? |

**An easy rule to remember:** *At each step, either transfer responsibility onward, keep a reference that will be freed later, or terminate ownership right there. Never leave responsibility unassigned.*

## 18. Hands-on exercises

### Exercise A — Trace ownership through the pipeline

Given the pipeline:

~~~text
Head -> RawLogger -> LengthFieldBasedFrameDecoder
  -> AuthValidator -> BusinessHandler -> Tail
~~~

`RawLogger` calls `fireChannelRead`, the decoder returns a frame `ByteBuf`, `AuthValidator` has valid/reject branches, and `BusinessHandler` is a `SimpleChannelInboundHandler<ByteBuf>`. Build a **before-owner / after-owner** table at each step. Where must the reject branch release? Does `BusinessHandler` need to manually release inbound?

### Exercise B — Fix forward-and-release bug

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    ReferenceCountUtil.release(msg);
}
~~~

Identify which ownership rule is violated. Fix the code and write an `EmbeddedChannel` test with a downstream `SimpleChannelInboundHandler`, verifying the `ByteBuf` reaches `refCnt=0` exactly once after consumption.

### Exercise C — SimpleChannelInboundHandler forwarding data

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.fireChannelRead(msg);
}
~~~

Why is this snippet dangerous when `autoRelease=true`? Fix it with retained ownership, then write a test so downstream can read the message and release it validly.

### Exercise D — Asynchronous processing queue

A handler receives a `ByteBuf` and submits it to a bounded executor. Write three cleanup paths:

1. Task is accepted and succeeds.
2. Executor rejects the task because the queue is full.
3. Channel closes and queued tasks are cancelled before running.

Each branch must have one party returning the retained reference. Explain when copying to `byte[]` is safer than `retainedDuplicate`.

### Exercise E — UDP DatagramPacket

Write a `SimpleChannelInboundHandler<DatagramPacket>` that echoes the payload back to the sender. State why you must retain the content when creating the outbound packet, why the inbound packet auto-releases, and why **you must not release both `packet` and `packet.content()`** for the same reference.

### Exercise F — Encoder emitting multiple outputs

A `MessageToMessageEncoder<ByteBuf>` wants to prepend a 4-byte header and send the payload without copying. Produce two outputs: the new header and `payload.retainedDuplicate()`. Explain why raw **`out.add(msg)`** is forbidden when the framework auto-releases input, and why one logical frame can produce two outbound `ByteBuf`s.

### Exercise G — Leak under backpressure

A TCP server has 10,000 Channels, and some clients stop reading; outbound buffers and pending writes grow. Distinguish among:

- `ByteBuf`s validly owned by the Netty queue.
- `ByteBuf`s retained by the application and forgotten in a business queue.
- `ByteBuf`s already released while a callback still holds a stale reference.

Design metrics and queue limits to curb memory instead of directly releasing memory of incomplete writes.

### Self-check questions

1. Does reference count by itself tell which handler currently owns a ByteBuf?
2. After **ctx.fireChannelRead(msg)**, should the current handler release the same reference?
3. What must a handler do if it drops a ByteBuf without forwarding?
4. What is the default `autoRelease` setting of `SimpleChannelInboundHandler`?
5. Why does a `SimpleChannelInboundHandler` forwarding a ByteBuf need `retain` when `autoRelease=true`?
6. When `MessageToMessageDecoder` returns the exact input ByteBuf, what risk arises?
7. How does `readRetainedSlice` differ from `readSlice` in ownership?
8. When offloading to a worker pool, when should you retain and when should you release?
9. When the pool rejects a task after the handler retained the ByteBuf, who releases the reference?
10. Should an inbound ByteBuf transferred to outbound via `writeAndFlush` be released in a listener?
11. What must an outbound handler rejecting a message do with the ByteBuf and `ChannelPromise`?
12. Why shouldn't `DatagramPacket.content()` also be released after releasing the holder for the same ownership?
13. Must an `EmbeddedChannel` test release a ByteBuf returned by `readOutbound()`?
14. Are `clear()`/`readerIndex()` operations that release reference counts?
15. Why does a slow-reading client cause memory retention even when the program has no reference-counting bugs?

**Completion criteria:** You can trace **who owns a message at every point in the pipeline**, recognize ownership transfer/retain/release boundaries, implement handlers that forward, drop, transform, offload, and write outbound properly, and verify with `EmbeddedChannel` to avoid both **leaks** and **double releases**.

## 19. References

- **Netty 4.1 — ReferenceCounted:** https://netty.io/4.1/api/io/netty/util/ReferenceCounted.html — retain/release contract and refCnt.
- **Netty 4.1 — ByteBuf:** https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html — slice, retainedSlice, retainedDuplicate, and buffer ownership.
- **Netty 4.1 — ByteBufHolder:** https://netty.io/4.1/api/io/netty/buffer/ByteBufHolder.html — holder containing ByteBuf and reference counting.
- **Netty 4.1 — ReferenceCountUtil:** https://netty.io/4.1/api/io/netty/util/ReferenceCountUtil.html — release/retain for generic messages.
- **Netty 4.1 — SimpleChannelInboundHandler:** https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html — autoRelease after channelRead0.
- **Netty 4.1 — ByteToMessageDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html — cumulation and readRetainedSlice.
- **Netty 4.1 — MessageToMessageDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/MessageToMessageDecoder.html — transformation and input auto-release.
- **Netty 4.1 — MessageToMessageEncoder:** https://netty.io/4.1/api/io/netty/handler/codec/MessageToMessageEncoder.html — encoding with output ownership.
- **Netty 4.1 — ChannelOutboundHandlerAdapter:** https://netty.io/4.1/api/io/netty/channel/ChannelOutboundHandlerAdapter.html — forwarding writes and ChannelPromise.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — testing message lifecycles without sockets.
- **Netty Reference counted objects guide:** https://netty.io/wiki/reference-counted-objects.html — owner, forward, release, and derived buffer rules.

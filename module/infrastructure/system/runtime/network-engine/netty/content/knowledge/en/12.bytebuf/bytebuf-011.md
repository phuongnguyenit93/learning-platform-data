# CompositeByteBuf and Assembling Data from Multiple Memory Regions

## 1. The Problem: A Message Spread Across Multiple Memory Regions

In a Netty application, a single message's data does not necessarily reside in one contiguous memory block. A TCP response may combine a **4-byte header**, **metadata**, and a **payload** already held in separate `ByteBuf` instances. Allocating a large buffer and calling `writeBytes()` for each piece forces the application to copy contents again, increasing CPU usage and memory bandwidth.

`CompositeByteBuf` solves this problem by **presenting multiple memory regions as a single logical `ByteBuf`**. Existing components do not necessarily get copied when assembled; reading through `CompositeByteBuf` can transparently cross boundaries between underlying buffers.

~~~text
Three physical memory regions (component ByteBufs)

  Region 1 / heap        Region 2 / direct      Region 3 / heap
  +---------------+      +----------------+      +-------------+
  | HEADER: 4 B   |      | BODY: 1000 B   |      | CRC: 4 B    |
  +---------------+      +----------------+      +-------------+
          |                       |                     |
          +-----------------------+---------------------+
                                  |
                                  v
                         CompositeByteBuf
                 +----------------------------------+
  Logical index: | 0 ... 3 | 4 ... 1003 | 1004...1007 |
                 +----------------------------------+
                       One ByteBuf from caller's view
                       (not necessarily contiguous)
~~~

In module **RUNTIME_NETWORK_ENGINE_NETTY**, this technique is useful when building asynchronous TCP/UDP servers and clients with `EventLoop`, `ChannelPipeline`, codecs, and `ByteBuf`. It also exposes a crucial truth: **logical assembly does not eliminate reference-counting duties**. Who owns each component before and after joining determines whether the program is safe or suffers leaks, double releases, or use-after-release bugs.

**Lesson objectives:**

- Understand how `CompositeByteBuf` maps multiple components onto logical indices.
- Use `addComponent(s)` and distinguish non-copying assembly from `writeBytes()`.
- Manage ownership of components and derived buffers.
- Know when to call `consolidate()`, `discardReadComponents()`, or choose another approach.
- Build length-prefixed TCP frames and test with `EmbeddedChannel`.
- Understand the boundary between "zero-copy at `ByteBuf` assembly" and actual network transmission.

## 2. ByteBuf Fundamentals: Indices, Capacity, and Readable Bytes

Before assembling, remember each `ByteBuf` has its own concepts:

~~~text
0            readerIndex       writerIndex          capacity
|-----------------|-----------------|------------------|
  read / skipped     readable bytes     writable space

readableBytes() = writerIndex - readerIndex
~~~

- `capacity()` is the byte space the buffer represents or can hold; **not** synonymous with valid bytes to send.
- `readerIndex()` and `writerIndex()` define the window of readable bytes.
- `readableBytes()` is the count of unread data bytes.
- `getByte(index)`/`getInt(index)` do not change `readerIndex`; `readByte()`/`readInt()` do.
- `ByteBuf` can be allocated on heap or direct memory, pooled or unpooled, depending on the allocator and creation method.

A `CompositeByteBuf` also maintains a **logical** `readerIndex`, `writerIndex`, and `capacity`, allowing decoders and handlers to use standard read APIs without manually computing per-component offsets.

### Which Portion of Each Component Is Assembled?

When calling APIs to add components, watch the **readable data region** of each input `ByteBuf`. If a component already has `readerIndex > 0`, never assume every byte starting from offset 0 of the original buffer belongs to the payload to send.

Example:

~~~java
ByteBuf source = Unpooled.copiedBuffer("XXDATA", StandardCharsets.US_ASCII);
source.skipBytes(2);

// The readable portion right now is "DATA", not "XXDATA".
System.out.println(source.readableBytes());  // 4
~~~

In APIs with complex offset handling, prefer `retainedSlice(readerIndex, readableBytes)` or explicitly copying the needed region rather than relying on hidden index assumptions.

## 3. What CompositeByteBuf Is and What It Is Not

`CompositeByteBuf` is a `ByteBuf` subtype in Netty holding an internal **component list**. Callers read and write via logical indices; Netty resolves the component holding each byte.

| Concept | `CompositeByteBuf` | Ordinary contiguous `ByteBuf` |
| --- | --- | --- |
| Memory model | Multiple distinct components | Typically one contiguous backing block |
| Cross-boundary reads | Yes, via `ByteBuf` API | No component boundaries |
| Joining existing header + body | Usually requires no payload copy | Usually requires `writeBytes()` / copy |
| NIO segment count | May span multiple `ByteBuffer`s | Usually fewer, implementation-dependent |
| `array()` | Must not assume a contiguous array | Only use if `hasArray() == true` |
| Reference management | Composite owns components transferred to it | Single buffer manages its own lifecycle |
| Random-access overhead | May incur component-lookup cost | Typically simpler |
| Metadata allocations | Carries component-list structure | No component list |

Do not conflate three distinct concepts:

1. **Non-copying logical assembly:** adding components into a composite normally does not copy payload bytes.
2. **Scatter/gather I/O:** a transport may take multiple `ByteBuffer`s to perform a single send/receive system call where supported.
3. **End-to-end network zero-copy:** no guarantee that the entire path from application through TLS encryption, JVM, kernel, and NIC does zero copies. `CompositeByteBuf` **makes no such promise**.

With TLS or codecs requiring contiguous blocks, consolidation, copying, or encryption steps may still occur. Actual gains must be measured rather than assumed from the phrase "zero-copy".

## 4. Creating CompositeByteBuf and Adding Components

A composite can be created via an allocator or the `Unpooled` utility:

~~~java
ByteBufAllocator allocator = channel.alloc();

CompositeByteBuf composite = allocator.compositeBuffer();
// Or specify a target component limit:
CompositeByteBuf bounded = allocator.compositeBuffer(16);

// Without depending on a Channel in simple examples:
CompositeByteBuf unpooled = Unpooled.compositeBuffer();
~~~

These illustrate creation; every newly created buffer whose ownership has not been handed off must be `release()`d when finished.

### Joining Two ByteBufs Without Copying Payload

~~~java
ByteBuf left =
    Unpooled.copiedBuffer("Hello ", StandardCharsets.UTF_8);
ByteBuf right =
    Unpooled.copiedBuffer("Netty", StandardCharsets.UTF_8);

CompositeByteBuf combined = Unpooled.compositeBuffer(2);

// true: advances composite's writerIndex by the added bytes.
combined.addComponents(true, left, right);

// Once addComponents succeeds, combined owns the components.
// DO NOT release left/right again via the original variables.
try {
    System.out.println(combined.readableBytes()); // 11
    System.out.println(combined.toString(StandardCharsets.UTF_8));
    // "Hello Netty"

    System.out.println(combined.numComponents()); // Usually 2
    System.out.println((char) combined.getByte(6)); // 'N'
} finally {
    combined.release(); // Frees composite and its owned components.
}
~~~

Note that `Unpooled.copiedBuffer(...)` **already copied from `String` into buffers when creating components**. What is avoided here is **copying a second time when concatenating the components**.

### Role of the `increaseWriterIndex` Flag

An easy mistake is calling an overload that does not advance `writerIndex`:

~~~java
CompositeByteBuf c = Unpooled.compositeBuffer(2);
c.addComponent(false, first);
// c.capacity() may increase, yet c.readableBytes() remains 0.
~~~

If you intend to read or transmit all newly joined data immediately, pass `addComponent(true, ...)` or `addComponents(true, ...)`. Attaching logical storage and **marking bytes as written** are two separate actions. Never advance `writerIndex` arbitrarily if bytes in that span are not valid.

Commonly used related APIs:

| API | Purpose |
| --- | --- |
| `addComponent(true, buf)` | Adds one component and includes its bytes in `writerIndex` |
| `addComponents(true, a, b, ...)` | Adds multiple components in order |
| `numComponents()` | Number of currently managed components |
| `maxNumComponents()` | Configured component count limit |
| `component(index)` | Accesses a specific component; handle ownership and indices carefully |
| `consolidate()` | Merges/copies components into fewer regions |
| `discardReadComponents()` | Drops completely read components to reclaim retained memory |
| `nioBufferCount()` / `nioBuffers()` | Inspects NIO segments backing the readable region |

**Never call `component(index).release()` simply after inspecting a component.** The composite owns its reference; releasing manually without transferring ownership corrupts the composite's state.

## 5. Ownership Model: Transfer to Composite, Not Cloning

When adding a `ByteBuf` to a composite via component APIs, treat it as **transferring component ownership to the composite**. Do not assume adding creates an independent copy or automatically increments `refCnt` so both sides keep ownership.

~~~text
Before add:
  Caller owns header [refCnt=1]
  Caller owns body   [refCnt=1]

After addComponents(true, header, body) succeeds:
  Composite owns header
  Composite owns body
  Caller no longer has authority to release these two components independently

After composite.release() when composite refCnt hits 0:
  Composite releases the components it owns
~~~

The Java variables `header` and `body` still exist after adding, yet **a Java variable reference is not proof of ownership**. Never access or mutate them after the composite has been handed off through the pipeline, especially since Netty may release it on another thread.

### Double-Release Error

~~~java
ByteBuf header = Unpooled.buffer(4).writeInt(3);
ByteBuf body = Unpooled.copiedBuffer("abc", StandardCharsets.US_ASCII);

CompositeByteBuf frame = Unpooled.compositeBuffer(2);
frame.addComponents(true, header, body);

// WRONG: composite already owns header and body.
header.release();
body.release();

// frame still looks like a ByteBuf, yet its components may be freed.
frame.release();
~~~

This bug can raise `IllegalReferenceCountException` or corrupt data when reading/writing through the composite.

### When You Must Keep a Component for Independent Use

If you still need a component's data **after transferring ownership to the composite**, create a separate reference per contract:

~~~java
ByteBuf payload = Unpooled.copiedBuffer(
    "shared-by-design", StandardCharsets.UTF_8);

// Create a retained view for the composite to own separately.
ByteBuf viewForComposite =
    payload.retainedSlice(payload.readerIndex(), payload.readableBytes());

CompositeByteBuf composite = Unpooled.compositeBuffer(1);
composite.addComponent(true, viewForComposite);

try {
    // Caller still owns original payload.
    // Composite owns the retained viewForComposite.
    System.out.println(composite.readableBytes());
} finally {
    composite.release(); // Releases composite's reference/view.
    payload.release();   // Caller releases its own reference.
}
~~~

`retainedSlice()` usually does not copy data; both views can share underlying memory and reference counting. **Never write concurrently** to the same content from multiple threads, or mutate contents after declaring a message immutable.

When complete independence of both lifetime and contents is required, use `copy()` instead of a retained view and accept the copy cost.

## 6. Wire Protocol Example: Joining Length Header and Payload

Suppose a TCP protocol specifies:

~~~text
Frame:
+-----------------------+--------------------------+
| 4-byte payload length | UTF-8 payload            |
| big-endian, non-neg   | exact declared byte count|
+-----------------------+--------------------------+

Example payload "PING":
00 00 00 04 | 50 49 4E 47
~~~

Here length is a **non-negative 32-bit signed integer** using `ByteBuf`'s default big-endian byte order; negative or over-limit payloads are forbidden. Sender and decoder must agree on byte order.

### Building a Frame with CompositeByteBuf

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.CompositeByteBuf;
import io.netty.buffer.Unpooled;

import java.nio.charset.StandardCharsets;

public final class CompositeFrameDemo {
    public static void main(String[] args) {
        ByteBuf payload =
            Unpooled.copiedBuffer("PING", StandardCharsets.UTF_8);

        if (payload.readableBytes() > 1024) {
            payload.release();
            throw new IllegalArgumentException("Payload too large");
        }

        ByteBuf header = Unpooled.buffer(4);
        header.writeInt(payload.readableBytes());

        CompositeByteBuf frame = Unpooled.compositeBuffer(2);
        frame.addComponents(true, header, payload);

        // From here frame owns both header and payload.
        try {
            if (frame.readableBytes() != 8) {
                throw new AssertionError("Wrong frame length");
            }
            if (frame.getInt(frame.readerIndex()) != 4) {
                throw new AssertionError("Wrong payload length");
            }
            if (!"PING".equals(
                    frame.toString(4, 4, StandardCharsets.UTF_8))) {
                throw new AssertionError("Wrong payload");
            }

            System.out.println("PASS: composite length-prefixed frame");
        } finally {
            frame.release(); // Do not release header/payload again.
        }
    }
}
~~~

This is a Java program runnable with Netty 4.x libraries. The `addComponents(true, ...)` call is the **ownership transfer point**; the example assumes allocation and addition succeed. In production code, if allocation or addition throws mid-way, handle exceptions so **every reference is released exactly once**, separating transferred components from un-transferred ones.

### Why Can an int Be Read Across Component Boundaries?

In the example above, the four-byte header sits entirely in the first component. Even so, `CompositeByteBuf`'s `getInt()` and `readInt()` APIs can read bytes spanning across component boundaries. Callers do not need to split components manually during logical access.

That does not mean every operation costs the same as contiguous memory: reading a primitive spanning multiple components usually requires extra internal lookups.

## 7. read, slice, duplicate, and copy Operations

On a composite, most familiar `ByteBuf` APIs work normally:

~~~java
int first = composite.getUnsignedByte(0);  // Does not change readerIndex.
int length = composite.readInt();           // Consumes 4 bytes.
int rest = composite.readableBytes();        // Remaining readable bytes.
ByteBuf copied = composite.copy();          // Creates an independent copy.
~~~

**Ownership note:** `copied` is a new buffer owned by the caller and must be `release()`d when done. Different views have distinct reference-counting semantics; distinguish `slice()` from `retainedSlice()`:

| API | Meaning | When to choose |
| --- | --- | --- |
| `slice(index, length)` | View sharing content, usually without incrementing `refCnt` | Only when source buffer is guaranteed to stay alive |
| `retainedSlice(index, length)` | View sharing content with an appropriate extra reference | Passing view to handler/worker needing independent lifetime |
| `duplicate()` | Full-range view with separate indices, not retained by default | Short-term use within owner's lifetime |
| `retainedDuplicate()` | View with a retained reference | Passing view to another party with explicit ownership |
| `copy()` | Creates an independent byte copy | When data must be mutated or kept decoupled from original storage |

Example passing a composite's payload to a worker:

~~~java
ByteBuf payloadForWorker = composite.retainedSlice(
    composite.readerIndex(), composite.readableBytes());

workerExecutor.execute(() -> {
    try {
        consumePayload(payloadForWorker);
    } finally {
        payloadForWorker.release();
    }
});
~~~

This is an **illustrative skeleton**: `workerExecutor` and `consumePayload()` are application-provided. If the executor rejects the task, the caller must release `payloadForWorker`. Never read/write concurrently on shared memory unsafely. If the payload includes unwanted trailing/leading bytes, slice the exact offset/length; avoid keeping an entire huge composite alive when you only need a small slice that can be copied.

## 8. Composite vs. writeBytes and Contiguous Copying

Two ways of joining header and payload produce identical logical bytes yet differ in cost.

**Approach A — Copy into a new `ByteBuf`:**

~~~java
ByteBuf frame = alloc.buffer(4 + payload.readableBytes());
frame.writeInt(payload.readableBytes());
frame.writeBytes(payload, payload.readerIndex(), payload.readableBytes());

// New frame holds all bytes contiguously, yet payload was copied.
~~~

The caller still owns original `payload` and newly allocated `frame`, and must manage releasing each reference per policy.

**Approach B — Composite:**

~~~java
ByteBuf header = alloc.buffer(4);
header.writeInt(payload.readableBytes());

CompositeByteBuf frame = alloc.compositeBuffer(2);
frame.addComponents(true, header, payload);

// Logical assembly without copying payload contents.
// Frame owns both header and payload after successful add.
~~~

| Characteristic | Copy into one `ByteBuf` | `CompositeByteBuf` |
| --- | --- | --- |
| Payload bytes copied during assembly | Equals payload length | Normally 0 at add step |
| New data buffer allocation | Yes, sized for full frame | Not required, though component metadata is allocated |
| Sequential/primitive access | Easy to optimize due to contiguity | May cross multiple components |
| Component-count pressure | None | Needs limits / occasional consolidation |
| APIs expecting contiguous byte array | More convenient | May require copy or `consolidate` |
| Scatter/gather transmission | Needs no multi-segment splitting | Can leverage multiple NIO `ByteBuffer`s |
| Ownership | New buffer independent; source intact | Components transfer ownership into composite |

**Neither option wins universally.** For tiny payloads across very many components, metadata management, lookups, and NIO array overhead can exceed the savings from skipping copies. For a small header plus an already-allocated large payload, composite is often worth considering.

## 9. Component Count, consolidate, and discardReadComponents

A composite with a handful of components is simple. Yet appending a new component for every tiny incoming packet causes component count to grow rapidly:

~~~text
Composite
    [chunk1][chunk2][chunk3]...[chunk10000]

=> many component objects / metadata entries
=> higher cost for offset lookup, NIO view creation, and refCnt management
=> retaining old buffers even after readerIndex passed them
~~~

### maxNumComponents

When calling `allocator.compositeBuffer(maxNumComponents)`, you specify a desired component cap. Netty may **consolidate** components when the threshold is exceeded per implementation policy, which copies data. Therefore, setting `maxNumComponents` does not mean "never copies".

~~~java
CompositeByteBuf composite = alloc.compositeBuffer(16);
~~~

Choose limits based on frame sizes and workload traits rather than setting a gigantic number to avoid every consolidation.

### consolidate()

`consolidate()` merges component contents into fewer regions (typically one component), incurring allocation/copy cost and mutating the component list. It is useful when downstream requires contiguous memory or too many components degrade performance.

~~~java
if (composite.numComponents() > 16) {
    composite.consolidate();
}
~~~

After consolidating, never continue using raw references to old components as if the composite still held them untouched. If another party needs old data, it must hold its own valid reference prior to structural changes.

### discardReadComponents()

Once `readerIndex` has completely passed several leading components, `discardReadComponents()` can drop **fully read** components and adjust logical indices, helping avoid retaining unneeded memory.

~~~text
Before:
  [A: fully read] [B: fully read] [C: 6 bytes left] [D: 10 bytes left]
                  ^
             readerIndex passed A and B

After discardReadComponents():
  [C: 6 bytes left] [D: 10 bytes left]
  components A/B are no longer retained by composite
~~~

This differs from `clear()`. `clear()` primarily resets read/write indices; it is not a command to release all components or wipe stored bytes.

**Never call `discardReadComponents()` unconditionally on every read**: restructuring components incurs overhead and can invalidate offsets or views managed elsewhere. Apply it only under a clear policy when no callers depend on old offsets and ownership is settled.

## 10. NIO ByteBuffer, Gathering Writes, and Zero-Copy Limits

A composite can expose multiple NIO segments via:

~~~java
int segments = composite.nioBufferCount();
ByteBuffer[] views = composite.nioBuffers(
    composite.readerIndex(), composite.readableBytes());
~~~

Each `ByteBuffer` in the array represents an NIO-accessible data segment. Some transports can leverage **gathering writes** to send multiple segments in fewer system calls. However:

- `nioBufferCount()` does not necessarily match logical component count exactly if underlying representations differ.
- `nioBuffers()` returns views; it does not turn the composite into a single byte array.
- `nioBuffer()` or an API requiring **one** NIO buffer may trigger a copy when data spans multiple components.
- `composite.hasArray()` generally cannot be relied on for a single contiguous byte array. Only call `array()` if `hasArray()` permits and you handle buffer offsets.
- TLS encryption, codecs, kernel networking, scatter/gather limits, and transport behavior can still introduce copies.

Netty handles `CompositeByteBuf` like an ordinary outbound `ByteBuf`, yet **does not promise every transport path is zero-copy**. To draw performance conclusions, measure p50/p95/p99 latency, throughput, CPU, allocation rate, and direct memory on the actual transport (NIO, epoll, or kqueue depending on environment).

## 11. Connecting to TCP Framing and ByteToMessageDecoder

TCP transmits a **byte stream** without preserving application `write()` boundaries. `CompositeByteBuf` only joins memory regions; it **does not decide** which bytes belong to which request.

~~~text
Client writes: frame A | frame B
TCP reads:     [half A] [end A + start B] [end B]
                        |
                        v
              ByteToMessageDecoder
              by length prefix / delimiter
                        |
                        v
              Separate Frame A, Frame B
~~~

For the length-prefixed frame in Section 6, you can configure:

~~~java
pipeline.addLast("frame",
    new LengthFieldBasedFrameDecoder(
        1024, // maxFrameLength including header
        0,    // lengthFieldOffset
        4,    // lengthFieldLength
        0,    // lengthAdjustment
        4     // initialBytesToStrip: strip header
    ));
~~~

If payload length is 4, the decoder waits for 4 length bytes + 4 payload bytes and then emits a frame containing `"PING"`. Bounding `maxFrameLength` protects against oversized frames; handle framing errors per protocol.

### MERGE_CUMULATOR and COMPOSITE_CUMULATOR

Netty 4.x's `ByteToMessageDecoder` offers two notable byte-accumulation strategies:

- `MERGE_CUMULATOR`: merges incoming bytes with pending bytes by writing/copying as needed.
- `COMPOSITE_CUMULATOR`: can retain multiple memory regions as components instead of copying all bytes on every accumulation step.

Neither strategy **turns TCP into a message-oriented protocol**: the decoder must still determine when enough bytes have arrived to emit a frame. Composite cumulation can reduce copying while increasing memory segments and management overhead; benchmark with real payloads, fragment sizes, connection rates, allocators, and frame bounds.

In a custom decoder (where the Netty API permits), you can configure:

~~~java
decoder.setCumulator(ByteToMessageDecoder.COMPOSITE_CUMULATOR);
~~~

This illustrates configuration where `decoder` is a compatible `ByteToMessageDecoder`. **Never manually build a `CompositeByteBuf` inside every `channelRead` to stitch TCP requests** when a dedicated decoder already handles it; let codecs manage cumulation and ownership cleanly.

## 12. Outbound Encoders: Preserving Ownership When Building Composites

Suppose a business handler already produced a `ByteBuf payload` and wants to send a length-prefixed frame. In a `MessageToMessageEncoder<ByteBuf>`, note that **the input is automatically released by the encoder/framework per its auto-release contract** after encoding.

Common mistake:

~~~java
// Inside MessageToMessageEncoder<ByteBuf>.encode(...):
CompositeByteBuf frame = ctx.alloc().compositeBuffer(2);
frame.addComponents(true, header, msg);
out.add(frame);

// Dangerous: input msg will be released by the encoder layer after callback;
// composite also expects to own that exact reference.
~~~

If the composite must survive past the callback, create a separate retained reference for the data segment:

~~~java
// Illustrative skeleton inside MessageToMessageEncoder<ByteBuf>.encode(...):
// msg remains encoder-managed input with auto-release.
ByteBuf payloadPart = msg.retainedSlice(
    msg.readerIndex(), msg.readableBytes());

ByteBuf header = ctx.alloc().buffer(4);
header.writeInt(payloadPart.readableBytes());

CompositeByteBuf frame = ctx.alloc().compositeBuffer(2);
frame.addComponents(true, header, payloadPart);
out.add(frame);

// Encoder layer releases input msg per contract;
// composite now owns the retained payloadPart.
~~~

This is an **ownership-explanation skeleton**, not a complete implementation covering every exception branch. Production code must clean up created objects if an error happens **before ownership transfers successfully**, and never double-release transferred components. Also enforce frame-length limits and honor `ChannelPromise`/futures at the call site.

### CompositeByteBuf Is Not Needed in Every Encoder

If payloads are very small, allocating one contiguous `ByteBuf` and calling `writeInt`/`writeBytes` can be simpler, carry less metadata, and integrate more cleanly downstream. When payloads are already large direct regions or combine multiple body parts, composite can cut byte copying significantly. Decide based on benchmarks, not line count.

## 13. Sending CompositeByteBuf Over a Channel and Observing Futures

Once a composite holding a valid frame is built, send it like any ordinary `ByteBuf`:

~~~java
CompositeByteBuf response = buildCompositeResponse(payload);

ChannelFuture writeFuture = channel.writeAndFlush(response);
writeFuture.addListener((ChannelFutureListener) future -> {
    if (!future.isSuccess()) {
        // Lightweight log/metric; consider closing channel per protocol.
        handleWriteFailure(future.cause());
    }
});
~~~

`buildCompositeResponse(...)` and `handleWriteFailure(...)` are application helpers. Once `writeAndFlush(response)` is invoked, **ownership of `response` normally transfers to the outbound pipeline**. Never call `response.release()` right afterward, because Netty/handlers may still be writing and releasing it on I/O completion.

Distinguish clearly:

- **Write future succeeds:** Netty completed the write operation per its local contract.
- **Client received the full frame:** still depends on the network and TCP.
- **Client processed the request:** only proven by an application-level ACK or reply.

With a multi-component `ByteBuf`, a failed write does not mean the application should re-release components whose ownership was already transferred; Netty handles outbound messages along the pipeline. The key is establishing clear **handoff points** before and after writing.

### Keep the Netty EventLoop Lightweight

Composites may reduce copying, yet they do not excuse handlers from running blocking JDBC, `Thread.sleep()`, `Future.join()`, or heavy CPU crypto on the I/O `EventLoop`. Offload heavy work to bounded executors or truly asynchronous APIs, while managing reference counts across thread boundaries.

## 14. How Do TLS, UDP, and Backpressure Interact?

### TLS Can Alter the Data Path

In a Netty TLS pipeline:

~~~text
Outbound:
BusinessHandler -> FrameEncoder -> SslHandler -> TCP transport

Inbound:
TCP transport -> SslHandler -> FrameDecoder -> BusinessHandler
~~~

A `CompositeByteBuf` holding plaintext must still be encrypted into TLS records; `SslHandler` or the SSL engine may require its own processing and allocations. Never claim composite assembly gives "zero-copy TLS". Also never feed ciphertext into a plaintext frame decoder before `SslHandler`.

### UDP Preserves Datagram Boundaries

In UDP `DatagramPacket`, the payload can be a `ByteBuf`, including a composite if supported by the transport/encoder. Keep total datagram sizes bounded and account for MTU/IP fragmentation. Joining multiple components into one packet **does not turn datagrams into a reliable TCP stream**, nor guarantee delivery to the peer.

### Backpressure Is Load Management, Not Just Copy Reduction

Even if composites avoid copies during assembly, slow-reading peers cause many `CompositeByteBuf` instances to accumulate in the outbound queue, keeping **all their components** alive. Monitor:

- `Channel.isWritable()` and `channelWritabilityChanged()` for outbound write-buffer watermarks.
- Pending message counts and total queued bytes.
- Average/peak component counts, direct memory usage, and retained buffer counts.
- In-flight requests, worker queues, timeouts, and EventLoop lag.
- Frame limits, connection limits, and per-client quotas.

`setAutoRead(false)` can pause reading under overload, though it does not discard already-decoded requests or retained buffers. Ensure a policy to resume reading once capacity frees up; never leave connections read-disabled permanently.

## 15. Testing with EmbeddedChannel: Reading a Two-Region Composite Frame

`EmbeddedChannel` verifies that a composite-assembled frame decodes properly without opening real TCP sockets. The example below uses `LengthFieldBasedFrameDecoder` and a UTF-8 payload.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.CompositeByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

import java.nio.charset.StandardCharsets;

public final class CompositeFrameCheck {

    public static void main(String[] args) {
        byte[] text = "Netty composite".getBytes(StandardCharsets.UTF_8);

        ByteBuf header = Unpooled.buffer(4);
        header.writeInt(text.length);
        ByteBuf payload = Unpooled.wrappedBuffer(text);

        CompositeByteBuf frame = Unpooled.compositeBuffer(2);
        frame.addComponents(true, header, payload);

        if (frame.numComponents() != 2) {
            frame.release();
            throw new AssertionError("Expected two components");
        }
        if (frame.readableBytes() != 4 + text.length) {
            frame.release();
            throw new AssertionError("Wrong frame size");
        }

        EmbeddedChannel decoder = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                1024, 0, 4, 0, 4
            )
        );

        try {
            // Transfer ownership of frame to inbound pipeline.
            decoder.writeInbound(frame);

            ByteBuf decoded = decoder.readInbound();
            if (decoded == null) {
                throw new AssertionError("Decoder emitted no frame");
            }

            try {
                String actual =
                    decoded.toString(StandardCharsets.UTF_8);
                if (!"Netty composite".equals(actual)) {
                    throw new AssertionError(actual);
                }
            } finally {
                decoded.release(); // Test owns the read output.
            }

            if (decoder.readInbound() != null) {
                throw new AssertionError("Unexpected second frame");
            }
            System.out.println("PASS: composite frame decoded");
        } finally {
            decoder.finishAndReleaseAll();
        }
    }
}
~~~

**Ownership in the test:** after `addComponents(true, ...)`, never release `header` or `payload` separately; the composite owns them. After `decoder.writeInbound(frame)`, the inbound pipeline owns `frame`. `decoded` retrieved from `readInbound()` is newly transferred to the test, so the test must release it. `finishAndReleaseAll()` frees remaining messages held by `EmbeddedChannel`.

This test proves the **logical bytes** of a composite frame are understood by the codec. It does not prove zero internal copying in the decoder, real syscall counts, TLS handshakes, or performance under load.

### Additional Tests for Fragmented Input

To verify the decoder does not rely on TCP delivering one frame per read:

1. Feed the first 2 bytes of the length header to `EmbeddedChannel.writeInbound(...)`; no frame should be emitted yet.
2. Feed the remaining 2 header bytes and part of the payload; still incomplete if the declared length is larger.
3. Feed the rest; only then should the decoder emit the message.
4. Feed two frames coalesced into one inbound call; two outputs must emerge in order.
5. Feed a declared length exceeding the 1024 limit; protocol exception/close must trigger without unbounded allocation.

That tests **TCP framing**, separate from assembling components into an outbound composite.

## 16. Benchmarking Performance and Choosing a Strategy

Suppose two approaches build a 4-byte header + body frame:

- **A — contiguous:** allocate a new frame, `writeInt()`, then `writeBytes(payload)`.
- **B — composite:** allocate a separate header and `addComponents(true, header, payload)`.

Benchmark under representative load:

| Factor to measure | Why it matters |
| --- | --- |
| Payload size (64 B, 1 KiB, 64 KiB, 1 MiB...) | Skipping large copies pays off much more |
| Components per frame | Too many components increase lookup and NIO view overhead |
| Heap/direct/pooled allocator | Allocation and release impact throughput and GC |
| NIO/epoll/kqueue | Transports vary in read/write strategies and gather limits |
| With/without TLS | Encryption may require intermediate buffers/copies |
| p50/p95/p99 latency | Low averages can hide poor tail latency |
| CPU and allocation rate | Check whether saving memory copies traded into metadata/GC cost |
| Direct memory and leak metrics | Composites pin multiple components until writes finish |
| Slow-reading clients, high connection count | Backpressure and retention surface under load |

Never benchmark just an `addComponents()` loop and declare the whole server faster. Decoding, SSL, real sockets, syscall costs, and write-queue pressure can dominate end-to-end performance.

**Decision guidelines:**

- Small header + existing large payload: test composite first.
- Many tiny fragments where downstream needs contiguous data: test copy/consolidate and measure total cost.
- Joining 2–4 components: composite is usually easy to reason about with modest metadata cost.
- Long-lived accumulator holding thousands of pieces: enforce `maxNumComponents`, `discardReadComponents`, and size caps.
- Needing only a few bytes from a large buffer: consider `copy()` of the small excerpt to avoid pinning the entire large allocation via a retained view.

## 17. Common Mistakes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| `addComponents(false, ...)` then sending immediately | `writerIndex` does not reflect data so frame appears empty | Pass `true` when added bytes must be readable |
| Releasing components manually after a successful add | Double release or invalidated components | Let composite own and release at lifecycle end |
| Releasing composite while keeping an unretained view | Use-after-release | Create retained view/copy if independent survival is needed |
| Treating each component as one TCP request | Broken framing, lost bytes | Use a protocol frame decoder |
| Using `capacity()` instead of `readableBytes()` as length | Sends garbage/unwritten bytes or wrong length | Compute length from the readable window |
| Calling `array()` unconditionally | Composite does not guarantee a single contiguous array | Check `hasArray()` or copy/`nioBuffers` |
| Treating composite as zero-copy across the whole network | Misleading expectations under TLS/codecs/kernel | Claim zero-copy only at logical assembly; measure runtime |
| Adding unbounded components in an accumulator | Metadata/memory overhead and tail latency | Bound components and total bytes; consolidate when needed |
| Discarding read components while code holds old offsets | Wrong indices/data | Plan indices and ownership before discarding |
| Auto-releasing encoder adds raw input directly to composite | `refCnt` hits 0 before outbound uses it | Use retained slice or copy for composite reference |
| Writing composite then immediately releasing in caller | `ByteBuf` freed while Netty is still writing | Hand off ownership to outbound pipeline |
| Assuming write future success means peer processed request | Wrong completion semantics | Use application-level ACKs when needed |
| Holding composites in workers without deadlines | Leak/retention when peer disconnects | Quotas, cancellation, and complete release |
| Using `setAutoRead(false)` as the only overload defense | Already-decoded requests remain in memory | Bound in-flight work and queues separately |
| Running only unit tests without real TCP sockets | Blind to real performance/TLS/backpressure | Add integration and load tests |

## 18. Applied Exercise

**Scenario:** A Netty gateway must send messages containing a 4-byte length header, a payload already in a 128 KiB direct `ByteBuf`, and a 4-byte CRC trailer. There are 10,000 connections, and some clients read very slowly.

1. **Where does composite help?** It can join header, payload, and trailer into one logical `ByteBuf` without copying the 128 KiB payload just to frame it.
2. **What is the length in the header?** Follow the exact protocol contract: if length counts only payload, use `payload.readableBytes()`; if it includes the trailer, define and adjust the decoder accordingly.
3. **Who releases `payload` after adding to the composite?** The composite owns the component once handoff succeeds. The caller never releases `payload` again through the old reference.
4. **What if a worker still needs to read `payload` after sending?** Create a dedicated reference (retained slice/duplicate) or a copy and release properly; never access a handed-off reference.
5. **If the client reads slowly, does the composite release components early?** No. Components stay pinned until outbound write/cleanup completes; apply backpressure and pending-byte limits.
6. **What if a frame has 5,000 tiny components?** Consider consolidation and component caps; metadata and access overhead can become significant.
7. **If `nioBufferCount() > 1`, does that guarantee no copying in TLS?** No. The TLS engine can still process, copy, and encrypt in its own buffers.
8. **If TCP input arrives in three fragments (header/payload), should business handlers manually use `CompositeByteBuf` to stitch them?** Usually no; use `ByteToMessageDecoder`/frame decoders to handle cumulation and framing.
9. **If `MessageToMessageEncoder<ByteBuf>` auto-releases input after the callback, can you add the raw input to a composite?** Unsafe unless you retain or copy a valid reference for output.
10. **What should `EmbeddedChannel` verify?** Logical bytes, length-prefix framing, fragments, release paths, and oversized-frame errors; add socket/load tests to evaluate real I/O.

### CompositeByteBuf Checklist

- [ ] Know which readable range each component holds; never confuse capacity with payload length.
- [ ] Understand `addComponent(s)` transfers ownership; never release components twice.
- [ ] Use `increaseWriterIndex=true` when joined parts must be read/sent immediately.
- [ ] Never access or mutate original components after transferring ownership to the pipeline.
- [ ] Distinguish `slice/duplicate` from `retainedSlice/retainedDuplicate/copy`.
- [ ] Bound total bytes, frame size, and component count.
- [ ] Call `consolidate/discardReadComponents` only with justification and awareness of copy/index effects.
- [ ] Do not rely on `array()`; use `ByteBuf` APIs or checked NIO views.
- [ ] For TCP, still enforce frame decoding; for UDP, still respect datagram limits.
- [ ] For TLS, never assume end-to-end zero-copy.
- [ ] On write, transfer ownership and monitor `ChannelFuture`; never release early.
- [ ] Test with `EmbeddedChannel` and add integration/load tests for production evaluation.

**Key takeaway:** `CompositeByteBuf` provides **a single logical byte window over multiple memory regions**, letting you join headers, payloads, and trailers without copying contents at assembly time. This benefit is only safe when **reader/writer indices, component ownership, and reference counting** are properly managed. Bound component counts, understand when `consolidate` triggers copies, maintain proper TCP framing, and measure actual runtime performance rather than assuming composites automatically give end-to-end zero-copy over the network.

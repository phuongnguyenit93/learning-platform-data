# ByteBuf and the Data Model Flowing Through the Pipeline

## 1. Where Does ByteBuf Sit in Netty's Architecture?

In the **Netty Architecture** chapter, `ByteBuf` is the foundational data type for storing and manipulating bytes whenever a `Channel` reads from or writes to a transport. `ChannelPipeline` is the chain of `ChannelHandler` instances cooperating to transform and process data. Understanding both together clarifies **what form the data is in**, **who owns the memory**, **which handler receives the message**, and **which direction the message travels**.

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, you will build asynchronous TCP/UDP clients/servers using `EventLoop`, codecs, backpressure, TLS, and `EmbeddedChannel` testing. Managing `ByteBuf` and reference counting properly is essential for these components to remain stable under many concurrent connections.

A visualization of a TCP server receiving a request and replying:

```mermaid
flowchart LR
    A["Socket receives TCP bytes"] --> B["Raw ByteBuf"]
    B --> C["Framing decoder"]
    C --> D["Single-frame ByteBuf"]
    D --> E["Protocol decoder"]
    E --> F["Request object"]
    F --> G["Business handler"]
    G --> H["Response object"]
    H --> I["Protocol encoder"]
    I --> J["Payload ByteBuf"]
    J --> K["Framing encoder"]
    K --> L["ByteBuf with header"]
    L --> M["Socket sends TCP bytes"]
```

This is a **conceptual data flow**. Netty may use multiple `ByteBuf` instances, shared memory regions, and internal steps rather than allocating a brand-new buffer at every box. Crucially:

- **Inbound:** bytes from the transport are framed, decoded, and passed to business logic.
- **Outbound:** application data is encoded, framed, and written down to the transport.
- **Ownership:** each message or buffer can have ownership transferred, retained, released, or copied; you cannot tell who must release solely by looking at the Java type.
- **Asynchronous I/O:** `writeAndFlush()` returns a `ChannelFuture`; sending a write does not mean the client has received or processed it.

## 2. How Does ByteBuf Differ from byte[] and ByteBuffer?

### 2.1. Concepts

`ByteBuf` is Netty's buffer abstraction, supporting heap/direct memory, allocator-managed allocation, separate read/write indices, byte operations, and reference-count management in many implementations. In practice, a `Channel` can receive byte chunks of arbitrary sizes; codecs need to store them until a complete protocol message arrives.

| Feature | `byte[]` | Java NIO `ByteBuffer` | Netty `ByteBuf` |
| --- | --- | --- | --- |
| Memory | Heap byte array. | Heap or direct. | Heap or direct, pooled/unpooled depending on allocator. |
| Read/write positions | Managed manually by app. | Single `position`, `limit`, `capacity`. | Independent `readerIndex` and `writerIndex`. |
| Capacity expansion | Allocate another array. | Fixed capacity once created. | Expandable up to `maxCapacity`, depending on implementation. |
| Slicing/duplicating | Manual offset tracking/copying. | `slice()`/`duplicate()` share memory. | `slice()`/`duplicate()`, retained variants, `copy()`. |
| Pooling | Custom implementation. | No built-in pooling in `ByteBuffer` API. | `PooledByteBufAllocator`, allocator via `ChannelHandlerContext`. |
| Lifecycle | Typically GC-managed. | GC/cleaner depending on kind. | Reference counting is a core ownership mechanism. |

Choosing `ByteBuf` does not make every operation zero-copy. `copy()`, UTF-8 encoding, decompression, TLS, and many handlers may still copy or allocate new bytes. Distinguish the **buffer interface** from **actual processing cost**.

### 2.2. Index Model

A `ByteBuf` uses three primary boundaries:

```text
       0          readerIndex       writerIndex        capacity
       |---------------|----------------|-----------------|
       | already read  | readable       | writable        |
       | (discardable) | (readable)     | (writable)      |
       +----------------------------------------------------+
```

Common invariants:

\[
0 \le readerIndex \le writerIndex \le capacity \le maxCapacity
\]

Formulas:

\[
readableBytes = writerIndex - readerIndex
\]

\[
writableBytes = capacity - writerIndex
\]

Example creating a buffer and reading two bytes:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.charset.StandardCharsets;

ByteBuf buf = Unpooled.buffer(16);
try {
    buf.writeBytes("Netty".getBytes(StandardCharsets.UTF_8));

    // readerIndex = 0, writerIndex = 5, readableBytes = 5
    byte n = buf.readByte();
    byte e = buf.readByte();

    // readerIndex = 2, writerIndex = 5, readableBytes = 3
    byte originalFirst = buf.getByte(0); // get* does not advance index.
    buf.setByte(0, (byte) 'n');         // set* does not advance writerIndex.

    System.out.println((char) n + " " + (char) e);
    System.out.println((char) originalFirst); // 'N'
} finally {
    buf.release();
}
```

When operating on it:

- `writeByte/writeBytes` writes at `writerIndex` and advances the write index.
- `readByte/readBytes` reads from `readerIndex` and advances the read index.
- `getByte/getBytes` and `setByte/setBytes` use absolute offsets and **do not change** reader/writer indices.
- `clear()` only resets `readerIndex=0`, `writerIndex=0`; **it does not zero bytes or release memory**.
- `discardReadBytes()` can compact unread bytes toward the front; be cautious if holding related slices/derived views.
- Additional writes can expand the buffer up to `maxCapacity`; this does not replace message-size checks.

**Common bug:** after calling `getBytes(0, ...)`, a developer assumes `readerIndex` moved to the end; the next codec then reads the same bytes again. Explicitly pick index-advancing (`read*`) versus non-advancing (`get*`) methods.

### 2.3. Reading Integers and Byte Order

`ByteBuf` provides `readInt()`, `writeInt()`, `readShort()`, `getUnsignedByte()`, etc. Default multi-byte integer methods use **big-endian**; when a protocol specifies little-endian, use methods such as `readIntLE()` and `writeIntLE()`.

```java
ByteBuf frame = Unpooled.buffer();
try {
    frame.writeInt(0x01020304);    // 01 02 03 04
    frame.writeIntLE(0x01020304);  // 04 03 02 01
    assert frame.readInt() == 0x01020304;
    assert frame.readIntLE() == 0x01020304;
} finally {
    frame.release();
}
```

Both sides of a protocol must agree on **byte order, field types, string encoding, framing, version, and size limits**. Wrong byte order on a length header can cause the decoder to read a huge length and reject the frame.

## 3. Heap, Direct, Pooled, and Unpooled ByteBuf

### 3.1. Memory Categories

| Category | Characteristics | Trade-off |
| --- | --- | --- |
| **Heap ByteBuf** | Data typically lives on the JVM heap; may have a backing array. | Convenient when Java logic needs array access; may incur extra copies during I/O. |
| **Direct ByteBuf** | Off-heap memory region suitable for native/platform I/O operations. | Consumes direct memory, requires lifecycle management; `hasArray()` is typically false. |
| **Pooled ByteBuf** | Allocator reuses memory chunks via a pooling strategy. | Reduces repeated allocation overhead; requires monitoring pool usage, memory pressure, and leaks. |
| **Unpooled ByteBuf** | Allocated without allocator reuse pooling. | Handy for tests and simple cases, though costly under high allocation rates. |

**Heap/direct** describes memory placement; **pooled/unpooled** describes allocation/reuse strategy. These are two orthogonal axes.

Inside a Netty handler, prefer obtaining the allocator from the context:

```java
ByteBuf buf = ctx.alloc().buffer(256);
ByteBuf heap = ctx.alloc().heapBuffer(256);
ByteBuf direct = ctx.alloc().directBuffer(256);

try {
    buf.writeInt(42);
    heap.writeByte(1);
    direct.writeByte(2);
} finally {
    buf.release();
    heap.release();
    direct.release();
}
```

This snippet illustrates local allocation and release; `ctx` is `ChannelHandlerContext`. In a server, `ctx.alloc()` honors the channel's configured `ByteBufAllocator` (normally much better than creating a new allocator per request). Do not assume `buffer()` **always** returns direct or always returns pooled; the exact choice depends on the allocator and configuration.

For **direct** or **composite** buffers, calling `array()` may be invalid. Only call `array()` when `hasArray() == true` and account for `arrayOffset()`. APIs like `getBytes()`, `readBytes()`, `nioBuffer(s)()`, or direct `ByteBuf` access are usually safer than assuming a Java backing array exists.

### 3.2. Why Pooling Helps Without Solving Everything

In a chat server with many connections, tens of thousands of frames per second may be produced. Pooling cuts down fresh OS/heap allocations, yet effectiveness still depends on message sizes and usage patterns. An application that holds `ByteBuf` too long, retains without releasing, or pushes replies onto unbounded queues can still exhaust memory even with pooling.

Monitor **heap**, **direct memory**, process RSS, connection counts, pending outbound bytes, GC pauses, and leak detector logs. Never infer memory cost solely from `readableBytes()`: a buffer's capacity can exceed its readable payload, and pools retain freed slabs for reuse.

## 4. Inbound, Outbound, and Changing Message Types Across the Pipeline

### 4.1. A Pipeline Is a Bidirectional Chain of Handlers

Each `Channel` has its own `ChannelPipeline`. Inbound handlers typically handle events like `channelRead` and `channelActive`; outbound handlers process `write`, `flush`, `connect`, etc.

With a pipeline assembled left-to-right:

```text
HEAD
  │
  ├── FrameDecoder          [inbound]
  ├── PayloadDecoder        [inbound]
  ├── FrameEncoder          [outbound]
  ├── PayloadEncoder        [outbound]
  └── BusinessHandler       [inbound]
TAIL
```

**Inbound flow:** starts near `HEAD` and propagates forward through inbound handlers toward `TAIL`.

**Outbound flow:** travels from the write invocation site **backward toward HEAD**, visiting outbound handlers preceding that point. With `ctx.writeAndFlush(...)` called from `BusinessHandler` in this example, the write goes through `PayloadEncoder` **first**, then `FrameEncoder`. That is why reading outbound encoder order starting from `HEAD` often causes confusion.

```mermaid
flowchart LR
    S["Socket: bytes"] --> H["HEAD"]
    H --> FD["FrameDecoder"]
    FD --> PD["PayloadDecoder"]
    PD --> BH["BusinessHandler"]
    BH --> PE["PayloadEncoder"]
    PE --> FE["FrameEncoder"]
    FE --> H2["HEAD: socket write"]
```

The diagram depicts the sequence of **receiving data and then replying**; outbound writes do not travel from `BusinessHandler` toward `TAIL`. Actual traversal depends on the call:

- `ctx.writeAndFlush(message)`: begins searching for outbound handlers **preceding the current context**.
- `channel.writeAndFlush(message)`: starts from the pipeline tail and walks backward toward `HEAD`.
- `ctx.fireChannelRead(message)`: passes the message to the **next inbound handler**.
- If a handler processes a message without calling `fireChannelRead`, the message stops there (which may be intentional or a bug).

Misplacing an encoder often triggers "unsupported message type" errors or sends raw POJOs toward the transport. Always trace the **Java type at every step** before wiring a pipeline.

### 4.2. One TCP Read Does Not Equal One Java Message

TCP delivers an ordered byte stream without preserving sender write boundaries. Two client `writeAndFlush()` calls may be read by the server as one chunk; one large send may be split across multiple `channelRead` calls.

Protocol example: `[4-byte length][UTF-8 payload]`.

```text
TCP socket might deliver chunks:
    read #1: 00 00
    read #2: 00 05 68 65
    read #3: 6c 6c 6f
Actual byte stream:
    00 00 00 05 | 68 65 6c 6c 6f
       length 5 | "hello"
After framing:
    ByteBuf: 68 65 6c 6c 6f
After decoding:
    String: "hello"
```

The business handler should receive `String "hello"` **only after framing accumulates enough bytes**. Reading `readInt()` directly from each chunk without stateful accumulation breaks whenever headers or payloads are fragmented.

## 5. Codecs That Convert ByteBuf to Domain Types

### 5.1. Common Decoders and Encoders

| Handler / Base Class | Input → Output Conversion | Ownership Notes |
| --- | --- | --- |
| `ByteToMessageDecoder` | `ByteBuf` chunks → one or more messages. | Decoder manages byte cumulation; implementations must handle partial frames and not arbitrarily retain/release. |
| `LengthFieldBasedFrameDecoder` | Byte stream with length header → framed `ByteBuf`. | Set `maxFrameLength` to reject oversized frames. |
| `LineBasedFrameDecoder` | Byte stream → newline-delimited frames. | Cap maximum line length. |
| `MessageToMessageDecoder<I>` | One message of type I → one or more other messages. | Netty implementations normally release input after `decode`; when passing through reference-counted objects, retain appropriately. |
| `MessageToByteEncoder<I>` | Message of type I → bytes written into an output `ByteBuf`. | Netty manages output and releases reference-counted input per encoder pipeline rules. |
| `MessageToMessageEncoder<I>` | One message of type I → outbound message(s). | Clarify ownership of input and emitted outputs. |
| `StringDecoder` / `StringEncoder` | `ByteBuf` ↔ strings. | Use consistent charset; TCP requires framing beforehand. |
| `LengthFieldPrepender` | Payload `ByteBuf` → length header + payload. | Must run **after payload encoder** on the outbound path. |

Standard codecs in `io.netty.handler.codec` usually auto-release inputs after successful conversion, yet **not every custom handler auto-releases**. For custom codecs, read the base class contract carefully and handle exceptions and ownership.

### 5.2. Standard Pipeline Setup for Length-Prefixed Strings

Suppose every message has a **4-byte big-endian header storing the UTF-8 byte count of the payload**. Payload limit is **64 KiB = 65,536 bytes**. Total max frame size is `65,540 bytes` including header.

```java
import io.netty.channel.ChannelPipeline;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

ChannelPipeline p = ch.pipeline();

p.addLast("frameDecoder",
    new LengthFieldBasedFrameDecoder(
        65_540, // maxFrameLength (4-byte header + max 65,536 payload)
        0,      // lengthFieldOffset
        4,      // lengthFieldLength
        0,      // lengthAdjustment
        4       // initialBytesToStrip: strip length header
    )
);
p.addLast("payloadDecoder", new StringDecoder(StandardCharsets.UTF_8));

// Outbound runs from business handler toward HEAD: StringEncoder then Prepender.
p.addLast("frameEncoder", new LengthFieldPrepender(4));
p.addLast("payloadEncoder", new StringEncoder(StandardCharsets.UTF_8));
p.addLast("business", new BusinessHandler());
```

In this snippet, `ch` is a `SocketChannel`; `BusinessHandler` is application-implemented and can accept `String`. We intentionally order:

1. Inbound: `LengthFieldBasedFrameDecoder` receives raw bytes, waits for a complete frame, strips the 4-byte header, and emits a payload-only `ByteBuf`.
2. Inbound: `StringDecoder` turns the payload into a `String`.
3. Business: `BusinessHandler` receives `String` and produces a `String` reply.
4. Outbound: `StringEncoder` converts `String` to a UTF-8 `ByteBuf`.
5. Outbound: `LengthFieldPrepender` prepends the length header.
6. Transport: Netty writes the bytes over the TCP connection.

`LengthFieldPrepender` **does not convert POJOs/strings into payload bytes**. Reversing the two encoders in `addLast` makes the prepender see a `String` instead of a `ByteBuf` and fail. Also remember payloads can contain multi-byte Unicode: the header must store the **UTF-8 byte count**, not the Java character length.

## 6. Netty Server Example: Data Flowing End-to-End Through the Pipeline

This example demonstrates a TCP server receiving length-prefixed Strings and replying `ACK:<message>`. Place the code in a `LengthPrefixedEchoServer` class within a Java project with Netty 4.1.x dependencies.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class LengthPrefixedEchoServer {
    private static final int MAX_PAYLOAD = 65_536;

    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
                )
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LengthFieldBasedFrameDecoder(
                                MAX_PAYLOAD + 4, 0, 4, 0, 4
                            )
                        );
                        ch.pipeline().addLast(
                            new StringDecoder(StandardCharsets.UTF_8)
                        );
                        ch.pipeline().addLast(
                            new LengthFieldPrepender(4)
                        );
                        ch.pipeline().addLast(
                            new StringEncoder(StandardCharsets.UTF_8)
                        );
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String request) {
                                    // Short handler; no blocking I/O.
                                    ctx.writeAndFlush("ACK:" + request)
                                        .addListener(future -> {
                                            if (!future.isSuccess()) {
                                                ctx.close();
                                            }
                                        });
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            Channel listening = server.bind(9090).sync().channel();
            System.out.println("Listening on TCP port 9090");
            listening.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

**Demo limitations:** the server lacks TLS, authentication, connection limits, idle timeouts, in-flight request limits, and producer throttling when `isWritable() == false`. Watermarks only expose outbound state signals; they **do not automatically stop the application from generating replies**. Do not send messages larger than the decoder's limit; with the `ACK:` prefix on replies, production must also cap **outbound** sizes independently.

`sync()` appears only on the **main thread** during bind/close wait and shutdown. Never use `sync()` inside `channelRead0()` as it can block the `EventLoop`. The write future listener demonstrates asynchronous failure handling, not proof that the client received or processed the request.

### 6.1. Data-Flow Table for Request "hi"

| Checkpoint | Message Type | Content |
| --- | --- | --- |
| Socket → pipeline | `ByteBuf` | `00 00 00 02 68 69` (4-byte length + "hi"). |
| After frame decoder | `ByteBuf` | `68 69`. |
| After `StringDecoder` | `String` | `"hi"`. |
| `BusinessHandler` reply | `String` | `"ACK:hi"`. |
| After `StringEncoder` | `ByteBuf` | `41 43 4b 3a 68 69` (6 UTF-8 bytes). |
| After `LengthFieldPrepender` | Outbound byte stream | `00 00 00 06 41 43 4b 3a 68 69`. |

This is the **logical data model** per handler contracts; Netty may use multiple underlying buffers to write headers and payloads.

## 7. Reference Counting: Who Owns a ByteBuf?

### 7.1. Core Rules

Many `ByteBuf` implementations implement `ReferenceCounted` with `refCnt()`. A newly allocated buffer typically starts with `refCnt == 1`. Calling `retain()` increments the reference count; calling `release()` decrements it. Upon reaching 0, the memory can be reused/freed and **must no longer be accessed**.

```text
allocate()            refCnt = 1
retain()              refCnt = 2
release()             refCnt = 1
release()             refCnt = 0 → invalid for further access
```

Reference counting is not "one Java variable equals one reference." Copying a variable `ByteBuf b = a` **does not call `retain()`**. Libraries and application code need a clear **ownership rule**: who owns the buffer right now, who transfers ownership, and who releases it.

### 7.2. Contracts of Common Handlers

| Situation | Who Manages the Input Buffer? | Typical Correct Action |
| --- | --- | --- |
| `ChannelInboundHandlerAdapter.channelRead(ctx, msg)` only forwards | Downstream handler/pipeline takes ownership per message propagation rules. | `ctx.fireChannelRead(msg)`, do not release the same message afterward. |
| `ChannelInboundHandlerAdapter` processes and **consumes** the buffer | Current handler. | `ReferenceCountUtil.release(msg)` in `finally` when not forwarding. |
| `SimpleChannelInboundHandler<ByteBuf>` default | Base handler auto-releases handled message after `channelRead0()`. | Do not call `release()` a second time on the default input. |
| `SimpleChannelInboundHandler<ByteBuf>` needs to forward input | Base handler will release after callback. | `ctx.fireChannelRead(msg.retain())` so the downstream consumer gets a live reference. |
| `ByteToMessageDecoder` | Decoder manages cumulation and input byte lifecycle. | Do not manually release chunks received by the decoder outside its contract. |
| Decoder from `ByteBuf` to `String` | Codec handles releasing reference-counted input per contract. | Handler receives `String`, no need to release the `ByteBuf` already handled by the codec. |
| Application allocates buffer then calls `ctx.writeAndFlush(buf)` | Outbound message ownership transfers to the Netty pipeline once the write is accepted. | Do not call `release()` on that same reference right after writing; attach a future listener to watch for errors. |
| Async task retains buffer past callback | Consumer must keep a live reference. | Copy or retain before callback returns; release once task finishes. |

**Point to distinguish:** "write is accepted" in the outbound row refers to **handing off the message to the write call** in Netty's flow, not that the `ChannelFuture` completed successfully over the network. For synchronous exceptions thrown before ownership transfers, handle according to the specific API contract; never blindly release a buffer already handed off to an owner.

### 7.3. Common Mistakes

**Memory leak** from not releasing a consumed input:

```java
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ByteBuf buf = (ByteBuf) msg;
    System.out.println(buf.readableBytes());
    // Wrong: neither forwarded nor released -> leak.
}
```

How to handle when a handler intentionally terminates an inbound message here:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        if (msg instanceof ByteBuf) {
            ByteBuf buf = (ByteBuf) msg;
            System.out.println("bytes=" + buf.readableBytes());
        }
    } finally {
        io.netty.util.ReferenceCountUtil.release(msg);
    }
}
```

Conversely, if forwarding with `ctx.fireChannelRead(msg)`, the handler must not also release that same reference immediately afterward.

**Use-after-release** from keeping input in `SimpleChannelInboundHandler`:

```java
// Wrong: placing inbound ByteBuf into an async queue without retain/copy.
// Parent class auto-releases after channelRead0() returns.
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    asyncQueue.add(msg); // Risk of accessing buffer after refCnt hits 0.
}
```

Fix with explicit ownership, including when an executor rejects the task.

### 7.4. Example Offloading to an Executor Using an Independent Copy

The example below assumes a handler extending `SimpleChannelInboundHandler<ByteBuf>` given a bounded-queue `Executor`:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
    ByteBuf snapshot = input.copy(); // Own refCnt, no shared memory.
    try {
        executor.execute(() -> {
            try {
                int payloadSize = snapshot.readableBytes();
                // writeAndFlush from another thread is dispatched by Netty
                // to the right EventLoop; check if channel is still active.
                if (ctx.channel().isActive()) {
                    ctx.writeAndFlush("bytes=" + payloadSize);
                }
            } finally {
                snapshot.release(); // Consumer releases when done.
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException rejected) {
        snapshot.release(); // Executor did not accept task.
        ctx.close();        // Illustrative overload policy.
    }
}
```

The code assumes `executor` is declared and the outbound pipeline has a `String` encoder; copying payloads costs extra CPU/memory. If using `retain()` or `retainedDuplicate()` to avoid copies, account for shared backing memory, thread safety, whether consumers mutate the same bytes, and reference counts. Even when offloading work to an executor, **never use unbounded queues** and never block the EventLoop.

## 8. Slice, Duplicate, Copy, and CompositeByteBuf

### 8.1. Shared Views Versus Independent Copies

```java
ByteBuf original = Unpooled.copiedBuffer(
    "abcdefgh", StandardCharsets.UTF_8
);
try {
    ByteBuf slice = original.slice(2, 3); // "cde"; shares memory.
    ByteBuf duplicate = original.duplicate(); // View of same data.
    ByteBuf copy = original.copy(2, 3); // "cde"; independent data.

    try {
        original.setByte(2, (byte) 'X');
        // slice reads 'X' at index 0, copy remains "cde".
    } finally {
        copy.release();
    }
    // Do not release unretained slice/duplicate separately.
} finally {
    original.release();
}
```

`slice()` and `duplicate()` **do not copy** the byte region. They maintain independent indices while sharing backing storage and lifetime. Unretained derived buffers normally **do not increment the ref count**; never retain them past the original owner's release. When handing a view to a consumer with an independent lifetime, use `retainedSlice()` or `retainedDuplicate()` and ensure the consumer releases it properly. Calling `release()` on both the original and an unretained slice causes double-release.

`copy()` creates a data copy with independent ownership; it is safer when async tasks may live long, at the cost of allocation and copying. Choose based on lifetime and actual data volume.

### 8.2. CompositeByteBuf and Zero-Copy Buffer Aggregation

A frame may consist of a header and payload. Using `CompositeByteBuf`, they can be represented as one logical buffer from multiple components:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.CompositeByteBuf;

ByteBuf header = ctx.alloc().buffer(4).writeInt(5);
ByteBuf payload = ctx.alloc().buffer(5)
    .writeBytes("hello".getBytes(StandardCharsets.UTF_8));

// addComponents(true, ...) transfers component ownership to composite.
// Do not release header/payload separately once successfully added.
CompositeByteBuf composite = ctx.alloc().compositeBuffer(2);
composite.addComponents(true, header, payload);
ctx.writeAndFlush(composite); // Pipeline takes ownership of composite.
```

This snippet focuses on the happy path and **omits full exception handling** if allocation, component addition, or synchronous write enqueueing fails. In production, ensure all still-owned references are released on error branches too. Composites can avoid copying payloads into one large array, though traversing across many components or interacting with transports can carry overhead; "composite" does not guarantee zero-copy in every configuration.

## 9. How Data Flows Through TLS, HTTP, WebSocket, and UDP

### 9.1. TLS Wraps Transport Byte Streams

In a TCP pipeline with TLS, `SslHandler` is usually placed at the front of the pipeline, before application framing/codecs on the inbound path:

```text
Inbound:
socket → encrypted ByteBuf → SslHandler → plaintext ByteBuf
       → frame decoder → payload decoder → business

Outbound:
business → payload encoder → frame encoder → plaintext ByteBuf
         → SslHandler → encrypted ByteBuf → socket
```

TLS is an encryption/authentication layer; it **does not replace** application protocol message framing. TLS records and business messages **do not share a 1:1 boundary**. TLS configurations must verify certificates/hostnames on clients and configure certificates/private keys on servers, enforce handshake timeouts, and never use trust-all in production.

### 9.2. HTTP and WebSocket

For HTTP/1.1, `HttpServerCodec`/`HttpClientCodec` converts bytes into objects such as `HttpRequest`, `HttpContent`, and `HttpResponse`. Using `HttpObjectAggregator` produces full messages for convenience, yet buffers bodies in memory: enforce a size limit to prevent excessive memory consumption. For large bodies, handle chunked/streaming messages and release content per contract.

WebSocket starts with an HTTP upgrade and then exchanges `WebSocketFrame` instances such as `TextWebSocketFrame` or `BinaryWebSocketFrame`. A binary frame has `content()` as a `ByteBuf`; `SimpleChannelInboundHandler<BinaryWebSocketFrame>` auto-releases the input frame by default, including the content owned by that frame. When replying with data outliving the callback, construct a new frame from a copy or retain with explicit ownership.

### 9.3. UDP DatagramPacket

In UDP, endpoints typically receive `DatagramPacket` containing `content(): ByteBuf` and `sender()`. There is no TCP accept spawning one `Channel` per peer, and datagrams carry UDP-provided message boundaries (though application protocols may still add headers/codecs).

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, DatagramPacket packet) {
    ByteBuf payload = packet.content();
    ByteBuf response = ctx.alloc().buffer(payload.readableBytes());
    response.writeBytes(
        payload, payload.readerIndex(), payload.readableBytes()
    );
    ctx.writeAndFlush(new DatagramPacket(response, packet.sender()));
}
```

This snippet sits inside `SimpleChannelInboundHandler<DatagramPacket>`; import `DatagramPacket`, `ByteBuf`, and `ChannelHandlerContext`. The input `DatagramPacket` is auto-released after the callback, while the output uses an independent buffer handed to the outbound pipeline. UDP **does not** guarantee delivery, ordering, or non-duplication. When holding messages past callbacks, manage references or copy just like TCP.

## 10. Writing Data, write/flush, and Backpressure

### 10.1. `write()` Differs from `flush()`

Netty provides `write(message)` to enqueue a message into the outbound path per contract, and `flush()` to push pending data down through appropriate write layers. `writeAndFlush(message)` combines both. Multiple `write()` calls followed by one `flush()` can reduce flush overhead when batching makes sense, though it may raise latency by holding data until flushed.

**Future status:** `ChannelFuture` from `writeAndFlush()` tells you Netty's write operation succeeded or failed. It **does not confirm** the remote server/client parsed, validated, or committed business state. If the protocol needs acknowledgments, design request IDs, responses/ACKs, and separate timeouts.

### 10.2. When the Peer Reads Slowly

A client may send requests rapidly while reading replies very slowly. Outbound pending bytes grow; even with multiple Netty EventLoops, memory can still run out if the server keeps generating replies.

```mermaid
flowchart LR
    A["Business producer"] --> B["Encoder / ByteBuf"]
    B --> C["Outbound buffer"]
    C --> D["Socket / slow-reading peer"]
    C -. "High watermark" .-> E["channelWritabilityChanged"]
    E --> F["Throttle response creation / bounded queue"]
    F --> A
```

Use `Channel.isWritable()` and `channelWritabilityChanged()` alongside `WriteBufferWaterMark` to emit throttling signals:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
```

When pending outbound bytes exceed the high watermark, the channel normally turns non-writable; once below the low watermark, it can become writable again. These are **signals**, not hard caps on total heap, direct memory, or application queues.

Common measures include capping in-flight requests, bounded queues, slowing or rejecting under overload, applying timeouts, and tracking pending writes. Pausing inbound reads via `AUTO_READ=false` works in some protocols, yet requires clear resume conditions to avoid deadlocks and must account for other pause causes. For UDP, lacking TCP flow control means application-level rate limiting/drop/retry policies are necessary.

### 10.3. Protecting the EventLoop

Every callback dispatched on an `EventLoop` should be short and predictable. Never use `Thread.sleep()`, synchronous JDBC/HTTP clients, or `ChannelFuture.sync()` inside handlers; they can stall multiple channels sharing that loop.

A handler can offload blocking work to a bounded executor or use genuinely asynchronous APIs. However, when passing `ByteBuf` to off-loop tasks, manage its lifetime explicitly; offloading **does not solve ownership automatically** and can cause replies to finish out of request order.

## 11. Testing the Full Data Path with EmbeddedChannel

`EmbeddedChannel` runs handlers/codecs in memory, letting you test the data model and reference counting without opening TCP ports. The test below verifies:

1. A TCP frame is split into two inbound chunks.
2. The decoder waits for all four header bytes and the full payload.
3. The handler receives `String "hello"`.
4. Outbound produces `"ACK:hello"` with a **9-byte** length header.
5. The test releases the outbound `ByteBuf` objects it takes ownership of.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

public class PipelineDataFlowTest {
    @Test
    void decoderAndEncoderRoundTrip() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(65_540, 0, 4, 0, 4),
            new StringDecoder(StandardCharsets.UTF_8),
            new LengthFieldPrepender(4),
            new StringEncoder(StandardCharsets.UTF_8),
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String request) {
                    ctx.writeAndFlush("ACK:" + request);
                }
            }
        );

        // Input split right in the middle of the 4-byte header:
        ByteBuf first = Unpooled.buffer().writeShort(0);
        ByteBuf second = Unpooled.buffer()
            .writeShort(5)
            .writeBytes("hello".getBytes(StandardCharsets.UTF_8));

        // EmbeddedChannel/decoder takes ownership of inbound buffers.
        channel.writeInbound(first);
        assertNull(channel.readOutbound()); // Incomplete frame.

        channel.writeInbound(second);
        // LengthFieldPrepender may emit 2 outbound ByteBufs:
        // one length header and one payload buffer.
        ByteBuf lengthHeader = channel.readOutbound();
        ByteBuf payload = channel.readOutbound();
        try {
            assertEquals(9, lengthHeader.readInt());
            assertEquals(
                "ACK:hello", payload.toString(StandardCharsets.UTF_8)
            );
        } finally {
            lengthHeader.release();
            payload.release();
            channel.finishAndReleaseAll();
        }
    }
}
```

This test requires JUnit 5 and compatible Netty 4.1.x dependencies. Additional cases to test: oversized frames, malformed headers, empty payloads, multi-byte Unicode messages, back-to-back coalesced frames, decoder exceptions, outbound failures, mid-stream channel closure, and verifying buffers are released on both handle and forward paths.

**Limitation:** `EmbeddedChannel` checks codec/handler behavior, not real TCP congestion, retransmissions, actual TLS handshakes, NIC latency, OS scheduling, or multi-connection load. For performance evaluation, add integration/benchmark tests over real sockets.

## 12. Pipeline Debugging Workflow and Finding ByteBuf Bugs

When facing "server fails to read request," "unsupported message type," leaks, or data corruption, check in this order:

1. **Verify frame format:** how many header bytes, which byte order, is body measured in bytes or characters, what is the max frame size?
2. **Trace types per layer:** socket bytes → framed `ByteBuf` → protocol object → response object → outbound `ByteBuf`.
3. **Check handler direction:** inbound runs HEAD → TAIL; outbound walks from write site back toward HEAD. Is an encoder handling the right type positioned before the write site?
4. **Check propagation:** did handlers call `fireChannelRead` when forwarding was needed? Did any handler consume a message without handling/releasing it?
5. **Check ownership:** does input auto-release? Are `retain()`/`release()` balanced? Do any slices outlive their original owner?
6. **Check async paths:** do off-EventLoop tasks hold already-released buffers? Are queues bounded? Can responses reorder?
7. **Check backpressure:** `isWritable()`, pending outbound bytes, in-flight requests, production speed vs. peer.
8. **Check TLS and protocol type:** with `SslHandler`, raw inbound application bytes appear only **after** TLS decryption; for HTTP/WebSocket, process through matching codecs.

Netty provides `ResourceLeakDetector` to help catch reference-counted object leaks. More detailed diagnostics can be enabled while debugging (e.g., `-Dio.netty.leakDetection.level=advanced` depending on version), though deep tracking carries overhead and does not prove every ownership bug has been caught. Combine buffer-lifecycle tests with memory monitoring and load testing.

| Symptom | Common Cause | Remedy |
| --- | --- | --- |
| `IndexOutOfBoundsException` while parsing | Reading more bytes than `readableBytes()`; incomplete frame. | Use a framing decoder and bounds checks. |
| `IllegalReferenceCountException` | Use after release or double release. | Audit ownership, `autoRelease`, slices, and `retain`. |
| Leak detector warning | Consumed buffer not released or reference held too long. | Identify final owning handler; release on both success and failure paths. |
| `UnsupportedMessageTypeException` / outbound type error | Missing encoder, wrong outbound order, or write from context skipping encoder. | Trace outbound path and object type at each handler. |
| Corrupted bytes across tasks | Shared view mutating backing memory or use-after-release. | Copy data or establish strict write ownership and lifetimes. |
| RSS/direct memory surges when peer reads slowly | Unbounded pending outbound buffers or app queues. | Backpressure, bounded queues, and timeouts. |
| p99 rises despite low CPU | Blocked EventLoop, downstream I/O waits, queues, timers. | Measure event loop lag, profile callbacks, offload blocking work. |

## 13. Practice Exercises and Self-Check Questions

### 13.1. Practice Exercises

**Part A — ByteBuf indices:** create `Unpooled.buffer(32)`, call `writeInt(7)` and `writeBytes("ABC")`; record `readerIndex`, `writerIndex`, and `readableBytes` before and after `readInt()`. Use `getByte(4)` to prove absolute access does not move `readerIndex`. Finally release the buffer.

**Part B — Binary protocol:** replace the `String` payload with a message containing `version: 1 byte`, `requestId: 8 bytes`, `type: 1 byte`, and a UTF-8 body. Use length-prefixed framing with a max limit; write a decoder/encoder converting `ByteBuf ↔ Request`, handling unsupported versions, partial/complete payloads, and Unicode data. Test with `EmbeddedChannel` for fragmented frames, coalesced frames, and oversized frames.

**Part C — Ownership:** write two handlers processing `ByteBuf`: one using `ChannelInboundHandlerAdapter`, one using `SimpleChannelInboundHandler<ByteBuf>`. Exercise consuming, forwarding, async task handoff, and exceptions on each; pinpoint exactly where `retain`/`release`/`copy` belong. Enable leak detection during debugging, and never leave buffer leaks in real systems.

**Part D — Backpressure:** have a client send rapid requests while the server intentionally generates large replies and the client reads slowly (in a test environment). Measure pending outbound bytes and `channelWritabilityChanged()`. Add bounded queues and producer throttling; compare heap/direct memory, p95/p99, successful throughput, and error rates.

### 13.2. Self-Check Questions

1. Why does `ByteBuf` have separate `readerIndex` and `writerIndex`? Does `clear()` wipe data or release memory?
2. Why must you never assume each TCP read produces exactly one request?
3. When calling `ctx.writeAndFlush()` inside the business handler, which encoder runs first if the pipeline added `LengthFieldPrepender` followed by `StringEncoder`?
4. Inside `SimpleChannelInboundHandler<ByteBuf>`, if forwarding a `ByteBuf` via `fireChannelRead()`, why must you pay attention to `retain()`?
5. How do `slice()` and `copy()` differ in memory, indices, and lifetime?
6. Why should you not call `array()` unconditionally on any `ByteBuf`?
7. Should a 4-byte protocol length field describe **byte** count or Java character count? What happens with accented Vietnamese text?
8. Does `writeAndFlush()` succeeding prove the peer processed the business logic?
9. Does backpressure based on `WriteBufferWaterMark` automatically protect all application queues and direct memory?
10. Which tests fit `EmbeddedChannel` and which require real TCP sockets/TLS?

**Remember:** when data flows through a Netty Pipeline, the key questions are not just "which handler runs next?" but also **what type is the message right now, which direction is it traveling, is the frame complete, and who currently owns that memory**. Keeping these four factors clear cuts down framing bugs, double-releases, memory leaks, and overload failures when deploying Netty clients/servers at real scale.

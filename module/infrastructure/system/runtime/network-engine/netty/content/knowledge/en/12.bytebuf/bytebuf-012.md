# Working with NIO Buffers and Non-Netty APIs

In the **ByteBuf** chapter of module **RUNTIME_NETWORK_ENGINE_NETTY**, `ByteBuf` is the primary data structure for manipulating bytes in `ChannelPipeline`, codecs, and TCP/UDP transports. However, many JDK APIs and third-party libraries accept **`java.nio.ByteBuffer`**, `byte[]`, `InputStream`, or their own memory regions, and do not understand `io.netty.buffer.ByteBuf` directly. When interoperating, a developer must solve three independent problems:

1. **Data mapping:** extract the exact bytes intended without reading unwritten regions or mutating indices unintentionally.
2. **Memory lifetime:** know when data is shared, copied, retained, and released.
3. **Execution model:** determine whether the external API can **block**, retain buffers asynchronously, or run on another thread; strictly avoid blocking the `EventLoop`.

Most importantly: **a `ByteBuffer` obtained from `ByteBuf.nioBuffer()` is not an independent copy with its own lifecycle**. It can be a view over Netty-managed memory; once the `ByteBuf` is `release()`d, continuing to use the view can read recycled data or fail unpredictably. Conversely, for composite buffers, the API may have to allocate a copy to merge segments into a contiguous region, changing both cost and sharing semantics.

This article uses standard **Netty 4.1.x** and Java NIO APIs. Examples use Java 8+ where possible; if an external library retains a `ByteBuffer` after a method returns, you must follow that library's specific async and ownership contracts.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `ByteBuf.readerIndex()/writerIndex()` from `ByteBuffer.position()/limit()`.
2. Use `nioBuffer()`, `nioBuffer(index, length)`, `nioBuffers()`, and `nioBufferCount()` accurately for single and composite buffers.
3. Distinguish **views/sharing** from **copying**, including when wrapping a `ByteBuffer` into a `ByteBuf` via `Unpooled.wrappedBuffer(...)`.
4. Pass data safely to JDK APIs such as `MessageDigest.update(ByteBuffer)`, `FileChannel.write(ByteBuffer)`, or multi-buffer NIO APIs.
5. Handle partial reads/writes and avoid confusing NIO buffer `position` advances with Netty buffer indices.
6. Organize bounded off-EventLoop execution when interacting with potentially blocking APIs or CPU-heavy tasks.
7. Maintain proper lifetimes when an asynchronous API retains a buffer after returning.
8. Test and diagnose `IllegalReferenceCountException`, memory leaks, data corruption, and conversion overhead.

## 2. Two Memory Models: ByteBuf and ByteBuffer

### 2.1. Netty's `ByteBuf`

`ByteBuf` tracks these key indices:

- `readerIndex`: next read position.
- `writerIndex`: boundary of bytes already written into the buffer.
- `capacity`: capacity of the storage region.
- `readableBytes() = writerIndex - readerIndex`.
- `writableBytes() = capacity - writerIndex`.

A Netty buffer can use **heap memory**, **direct memory**, or multiple components like `CompositeByteBuf`. Buffers may come from a **pooling** allocator reusing memory blocks with **reference counting**. Netty's indices are maintained by the `ByteBuf` itself.

```text
ByteBuf:
0           readerIndex             writerIndex          capacity
|----------------|========================|---------------------|
    read bytes         readable bytes         writable region
```

### 2.2. Java NIO's `ByteBuffer`

`ByteBuffer` uses different properties:

- `position`: next read/write index of the **current NIO view**.
- `limit`: exclusive bound that relative operations may reach.
- `capacity`: fixed capacity of the NIO buffer.
- `remaining() = limit - position`.
- `flip()`: typically called after **writing into a `ByteBuffer`** to prepare it for **reading**.
- `clear()`: resets `position`/`limit` to **overwrite/reuse** without erasing memory contents.
- `slice()` and `duplicate()`: create NIO views with independent `position`/`limit` states while potentially **sharing backing memory**.

```text
ByteBuffer (reading):
0         position          limit                capacity
|-------------|================|----------------------|
    consumed      remaining        beyond current limit
```

**There is no automatic synchronization between the two index sets.** If you obtain `ByteBuffer nio = byteBuf.nioBuffer()` and an API advances `nio.position()`, `byteBuf.readerIndex()` **does not advance with it**. Conversely, calling `byteBuf.skipBytes(n)` does not update the `position` of previously obtained `ByteBuffer` views.

### 2.3. Quick Comparison Table

| Aspect | Netty `ByteBuf` | JDK `ByteBuffer` |
| --- | --- | --- |
| Read position | `readerIndex` | `position` in read mode |
| Data range | `[readerIndex, writerIndex)` | `[position, limit)` |
| Appending data | `writeBytes(...)` updates `writerIndex` | `put(...)` updates `position` |
| Memory management | May be pooled, reference-counted | `ByteBuffer` itself exposes no `release()` |
| Heap/direct | Yes | Yes |
| Multi-component buffers | `CompositeByteBuf` | One `ByteBuffer` describes one contiguous region; APIs may take buffer arrays |
| Java NIO API interop | `nioBuffer()/nioBuffers()` | Direct input type of many JDK NIO APIs |
| Data ownership on view conversion | Must preserve Netty buffer lifetime | View **does not increment** Netty reference count |

Therefore, choosing a buffer type is not just choosing a class name. It determines **who may mutate data**, **which indices advance**, and **who must reclaim the memory**.

## 3. Converting from ByteBuf to ByteBuffer

Key `ByteBuf` APIs:

| Method | Result | Use case |
| --- | --- | --- |
| `nioBuffer()` | One `ByteBuffer` representing the readable region | External API accepts a single buffer |
| `nioBuffer(index, length)` | `ByteBuffer` for an explicit range without consuming Netty indices | Hashing/checksum or passing a specific field |
| `nioBuffers()` | `ByteBuffer[]` array for the readable region | Gathering writes, especially with `CompositeByteBuf` |
| `nioBuffers(index, length)` | Array of NIO views for a specific range | Writing a slice of a composite buffer |
| `nioBufferCount()` | Number of NIO buffers involved in representing the data | Deciding between single-buffer and multi-buffer APIs |
| `internalNioBuffer(index, length)` | Accesses an internal NIO buffer when supported by implementation | Only for code thoroughly understanding performance and ownership |
| `getBytes(index, byte[])` | Copies bytes without consuming `readerIndex` | Small snapshots, array-only APIs |
| `copy(index, length)` | Creates an independent `ByteBuf` with copied data | Detaching lifetime from the source |

**For most integration code, start with `nioBuffer(...)` or `nioBuffers(...)`; avoid `internalNioBuffer(...)`.** Some buffers do not support internal access, and that method carries reuse/view constraints that make retaining or mutating the internal buffer's position especially hazardous.

### 3.1. Extracting Only the Readable Region

```java
ByteBuf data = ...;

int start = data.readerIndex();
int length = data.readableBytes();

ByteBuffer nio = data.nioBuffer(start, length);
// nio.remaining() represents the bytes to pass;
// data.readerIndex() does not change just from creating the view.
```

This is an excerpt; `data` must remain valid (`refCnt > 0`) for the entire time the view is used. `index`/`length` are offsets **relative to the source `ByteBuf`**, not arbitrary offsets into a backing array.

When you need to inspect without **consuming** Netty data, use `getBytes` or a view as above. When you genuinely want to consume, advance `readerIndex` **deliberately** after the API finishes and you have verified how many bytes were processed.

### 3.2. Is the View Really Zero-Copy?

Never claim every `nioBuffer()` call is zero-copy.

- For a `ByteBuf` backed by a contiguous heap or direct region, many implementations return an NIO view **sharing content** without copying bytes.
- For a multi-component `CompositeByteBuf`, producing **a single `ByteBuffer`** may require **merging/copying** into a temporary region.
- For other buffer or read-only wrappers, sharing behavior and mutability may vary.

Therefore, to reduce copies on `CompositeByteBuf`, prefer `nioBuffers()` when the external API supports **scatter/gather**. Regardless of whether conversion happens to copy or share, **never treat that accident as a lifetime contract**: if data must survive independently, copy explicitly.

### 3.3. Note That ByteBuffer Can Be Read-Only

Never assume `nio.hasArray()` is true or `nio.put(...)` is valid. An NIO view may be a **direct buffer**, a **read-only buffer**, or not expose a Java array. `ByteBuffer.array()` can throw `UnsupportedOperationException` or `ReadOnlyBufferException` depending on buffer type.

If an API only accepts `byte[]`, perform a controlled copy:

```java
byte[] snapshot = new byte[buf.readableBytes()];
buf.getBytes(buf.readerIndex(), snapshot);

// snapshot is an independent array to pass to array-only APIs.
// Does not alter buf's readerIndex.
```

For large payloads, bound snapshot sizes; never allocate arrays sized by an untrusted client-declared length before checking quotas.

## 4. Standalone Example: ByteBuffer Position Does Not Advance ByteBuf readerIndex

The following example uses Netty 4.x and standard Java; it demonstrates both conversion directions, how JDK `MessageDigest` consumes an NIO view, and copying from NIO back into Netty.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;

public final class ByteBufNioInteropDemo {
    public static void main(String[] args) throws Exception {
        ByteBuf netty = Unpooled.buffer(64);
        try {
            netty.writeBytes("hello".getBytes(StandardCharsets.UTF_8));

            int initialReader = netty.readerIndex();
            int initialWriter = netty.writerIndex();

            // Select only written region; does not alter Netty indices.
            ByteBuffer nioView = netty.nioBuffer(
                netty.readerIndex(), netty.readableBytes());

            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            digest.update(nioView.duplicate());
            byte[] hash = digest.digest();

            System.out.println("SHA-256: " + Arrays.toString(hash));
            System.out.println("Netty indices unchanged: "
                + (netty.readerIndex() == initialReader)
                + ", " + (netty.writerIndex() == initialWriter));

            // Source is ByteBuffer: transfer bytes into ByteBuf.
            ByteBuffer source = ByteBuffer.wrap(
                " world".getBytes(StandardCharsets.UTF_8));
            netty.writeBytes(source);
            System.out.println("NIO source remaining: "
                + source.remaining()); // 0: source.position advanced.

            // Consume Netty data into a destination ByteBuffer.
            ByteBuffer target = ByteBuffer.allocate(netty.readableBytes());
            netty.readBytes(target);   // Netty's readerIndex advances.
            target.flip();             // NIO switches to read mode.

            System.out.println("Message: "
                + StandardCharsets.UTF_8.decode(target));
            System.out.println("Netty readable after read: "
                + netty.readableBytes()); // 0.
        } finally {
            netty.release();
        }
    }
}
```

**Observations to make:**

1. `digest.update(nioView.duplicate())` advances the **duplicate**'s `position`, leaving `nioView.position()` and `netty.readerIndex()` unchanged.
2. `netty.writeBytes(source)` reads bytes from `[source.position(), source.limit())`; afterward `source.position()` advances and `netty.writerIndex()` increases.
3. `netty.readBytes(target)` transfers data from the readable region into the destination `ByteBuffer`; `netty.readerIndex()` advances by bytes read while `target.position()` advances by bytes written.
4. `target.flip()` applies to the destination `ByteBuffer` because we just **wrote** into it. Never blindly call `flip()` on a view already in readable state.
5. `release()` belongs to **`ByteBuf`**; JDK `ByteBuffer` has no equivalent release method and does not manage Netty reference counts.

If using a shared-memory view, never access the view **after `finally` releases the source**. In this example, all view operations finish before `release()`.

## 5. Converting from ByteBuffer to ByteBuf

When an external API returns an NIO `ByteBuffer`, there are at least three options:

| Option | Meaning | Ownership and cost |
| --- | --- | --- |
| `Unpooled.wrappedBuffer(nio)` | Wraps the **remaining** region of `ByteBuffer` for Netty to read | May share data without copying; caller must keep backing memory valid |
| `Unpooled.copiedBuffer(nio)` | Copies readable bytes into a new `ByteBuf` | Data is independent; incurs copy and new `ByteBuf` still needs `release()` |
| `allocator.buffer(n).writeBytes(nio)` | Allocates Netty buffer then copies from NIO source | Uses pooled allocator if configured; handle exceptions and release properly |

### 5.1. Wrapping Is Not Cloning

```java
ByteBuffer external = ByteBuffer.wrap(
    "NETTY".getBytes(StandardCharsets.UTF_8));

ByteBuf wrapped = Unpooled.wrappedBuffer(external);
try {
    System.out.println(wrapped.toString(StandardCharsets.UTF_8));
} finally {
    wrapped.release();
}
```

When wrapped data is shared, the caller must ensure `external`'s backing storage is not overwritten or reused while Netty still uses it. `wrappedBuffer` creates no thread isolation and must never be used to "patch over" an unclear external lifetime.

If a `ByteBuffer` is itself a view of **another `ByteBuf`**, be extra careful: wrapping that view in a new `ByteBuf` does not create a **reference-count link** managing the original `ByteBuf`'s lifetime. Never invent synthetic ownership by wrapping back and forth; when independent ownership is needed, copy or use Netty's retain/duplicate APIs directly.

### 5.2. Copy When an Independent Snapshot Is Needed

```java
ByteBuffer source = ByteBuffer.wrap(
    "stable data".getBytes(StandardCharsets.UTF_8));

ByteBuf detached = Unpooled.copiedBuffer(source);
try {
    // detached owns independent data copied from source.
    // Can pass detached into Netty pipeline per ownership contract.
} finally {
    detached.release(); // Only when ownership was not transferred.
}
```

If you call `channel.writeAndFlush(detached)` and Netty takes over the message, **never unconditionally release** that same reference again in `finally`. Distinguish code that temporarily *uses* a buffer from code that *transfers ownership to the pipeline*.

### 5.3. ByteOrder and Binary Formats

`ByteBuffer.order(ByteOrder.LITTLE_ENDIAN)` affects multi-byte integer interpretation on an NIO view. `ByteBuf` also provides big-endian/little-endian APIs (e.g., `readInt()` vs. `readIntLE()`). When integrating binary protocols, never rely on default byte orders of either library without an explicit contract.

A TCP message must define byte order, encoding, length prefixes, and partial-frame handling. **Converting buffers does not create request boundaries.** Once a Netty decoder turns the TCP byte stream into complete messages, pass the validated payload rather than feeding raw socket buffers straight to external APIs.

## 6. CompositeByteBuf and Scatter/Gather APIs

`CompositeByteBuf` is a multi-component logical buffer. It lets you assemble data from multiple `ByteBuf` instances without necessarily copying everything into one block at creation time. However, an API demanding **one** contiguous `ByteBuffer` may force Netty to **copy on conversion**.

```mermaid
flowchart LR
    CB["CompositeByteBuf"] --> A["Component A: bytes 0..2"]
    CB --> B["Component B: bytes 3..5"]
    CB --> C["Component C: bytes 6..8"]
    A --> NV1["ByteBuffer 1"]
    B --> NV2["ByteBuffer 2"]
    C --> NV3["ByteBuffer 3"]
    NV1 --> IO["API accepting ByteBuffer[]"]
    NV2 --> IO
    NV3 --> IO
```

When `nioBufferCount()` exceeds 1, `nioBuffers()` is usually the natural way to pass data to APIs supporting **gathering writes**, such as `GatheringByteChannel.write(ByteBuffer[])` or `FileChannel.write(ByteBuffer[])`.

### 6.1. Example Inspecting Multiple NIO Views

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.CompositeByteBuf;
import io.netty.buffer.Unpooled;

import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

public final class CompositeNioDemo {
    public static void main(String[] args) {
        ByteBuf first = Unpooled.copiedBuffer(
            "abc", StandardCharsets.UTF_8);
        ByteBuf second = Unpooled.copiedBuffer(
            "def", StandardCharsets.UTF_8);

        CompositeByteBuf composite = Unpooled.compositeBuffer();
        // Once addComponents succeeds, composite owns the components.
        composite.addComponents(true, first, second);

        try {
            System.out.println("Components: " + composite.numComponents());
            System.out.println("NIO buffers: " + composite.nioBufferCount());

            ByteBuffer[] parts = composite.nioBuffers(
                composite.readerIndex(), composite.readableBytes());

            for (ByteBuffer part : parts) {
                ByteBuffer copyOfPosition = part.duplicate();
                System.out.print(StandardCharsets.UTF_8
                    .decode(copyOfPosition).toString());
            }
            System.out.println();
        } finally {
            // Releasing composite frees the components it owns.
            composite.release();
        }
    }
}
```

**Ownership:** `addComponents(true, first, second)` transfers both components into the composite on success; never call `first.release()` or `second.release()` again on the success path. In production code where exceptions might occur during assembly, ensure each un-transferred buffer is properly released.

**Performance warning:** `composite.nioBuffer(index, length)` can allocate a **new copy** to merge components if a single-buffer view is requested. Never guess that "`nioBuffer` is always zero-copy". Prefer `nioBuffers` for array-capable APIs; if a consumer demands a contiguous buffer, copy deliberately and measure the cost.

## 7. Interfacing with FileChannel and Potentially Blocking JDK APIs

`FileChannel` accepts `ByteBuffer` and has overloads taking `ByteBuffer[]`. Many developers see "NIO" and assume every `FileChannel` call is **non-blocking**. That is false: file read/write calls on `FileChannel` can **block the calling thread** waiting on OS/storage.

**Never call `FileChannel.write(...)` on a Netty EventLoop** merely because its parameter is a `ByteBuffer`. When non-trivial file I/O is needed, offload to a **bounded executor** or suitable I/O architecture and protect data crossing thread boundaries.

### 7.1. Partial Writes: Always Check `hasRemaining()`

Example writing a `ByteBuffer` to a `FileChannel`:

```java
// Runs inside a file I/O worker thread,
// NOT inside channelRead() on a Netty EventLoop.
while (nio.hasRemaining()) {
    int written = fileChannel.write(nio);
    if (written <= 0) {
        throw new IOException("No progress while writing file");
    }
}
```

A single `write(nio)` call **does not guarantee writing all `nio.remaining()` bytes**. It may transfer only a portion, advancing `nio.position()` accordingly. Looping on `hasRemaining` prevents silent data truncation. The example fails fast on zero progress to avoid infinite busy-spins; production code needs retry/timeout policies tailored to storage/API semantics.

Similarly, when passing `ByteBuffer[]` to a gathering channel, track **total bytes actually written** and **which buffers still have remaining bytes**. Never assume a single `write(buffers)` call wrote the entire message.

### 7.2. Never Advance readerIndex by the Intended Write Size

When passing NIO views from a `ByteBuf`, `FileChannel.write(view)` advances `view.position()` without updating `ByteBuf.readerIndex()`. To mark bytes consumed after a successful operation, advance by the **exact bytes actually written**:

```java
int before = nio.position();
int written = fileChannel.write(nio);

// If this is a caller-owned ByteBuf to consume,
// only after ensuring proper thread and bounds:
source.skipBytes(written);

// Never call source.skipBytes(nio.limit()) blindly.
```

This snippet applies to a single contiguous region where `source` sits at the matching `readerIndex` for `nio`, with no other thread mutating indices concurrently. Across multiple NIO views or partial writes, track a controlled `consumed` counter and update Netty indices safely after aggregating progress. **Never** mutate a `ByteBuf` owned by another handler or already handed to the pipeline.

### 7.3. File I/O Offload Example with Explicit Ownership

A handler receiving **a completely framed `ByteBuf` payload** can snapshot the data and submit a file-write task to a dedicated pool. The snippet below clearly **avoids using the inbound `ByteBuf` after the callback** and **avoids writing files on the EventLoop**:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class FileOffloadHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private final Executor boundedFileExecutor;
    private final Path uniqueTarget;

    // uniqueTarget must be validated and isolated for this payload.
    public FileOffloadHandler(
            Executor boundedFileExecutor, Path uniqueTarget) {
        this.boundedFileExecutor = boundedFileExecutor;
        this.uniqueTarget = uniqueTarget;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf input) {
        // Independent snapshot prevents use-after-release from auto-release.
        ByteBuf owned = input.copy();

        try {
            boundedFileExecutor.execute(() -> {
                try {
                    // Runs on file pool thread; does not block EventLoop.
                    try (FileChannel out = FileChannel.open(
                            uniqueTarget,
                            StandardOpenOption.CREATE_NEW,
                            StandardOpenOption.WRITE)) {
                        ByteBuffer[] segments = owned.nioBuffers(
                            owned.readerIndex(), owned.readableBytes());
                        for (ByteBuffer segment : segments) {
                            while (segment.hasRemaining()) {
                                int n = out.write(segment);
                                if (n <= 0) {
                                    throw new IOException(
                                        "File write made no progress");
                                }
                            }
                        }
                    }

                    // Return result to the handler's executor.
                    ctx.executor().execute(() -> {
                        if (ctx.channel().isActive()) {
                            ctx.writeAndFlush("SAVED\n");
                        }
                    });
                } catch (IOException e) {
                    ctx.executor().execute(
                        () -> ctx.fireExceptionCaught(e));
                } finally {
                    owned.release(); // Cleanup on file I/O success or error.
                }
            });
        } catch (RejectedExecutionException rejected) {
            owned.release(); // Task not accepted: caller still owns buffer.
            ctx.fireExceptionCaught(rejected);
        }
    }
}
```

**Conditions of this pattern:** `uniqueTarget` must not be shared concurrently across payloads and must be validated against path traversal; `boundedFileExecutor` is an application-managed **bounded** executor. The pipeline needs an outbound `String` encoder to write `"SAVED\n"` as shown; otherwise build a `ByteBuf` response. This example omits payload quotas, executor shutdown rejection handling, file operation deadlines, or rollback of partially written files.

If `ctx.executor().execute(...)` is rejected while the Channel/EventLoopGroup is shutting down, the completion callback will not run; production code must handle that case and log off the EventLoop if needed. The `owned` buffer here is still released in the file task's `finally`. For tasks that may be cancelled **before starting**, add external cleanup: `finally` inside a `Runnable` never runs if the `Runnable` never starts.

### 7.4. Protecting Application State Against Slow File I/O

When offloading, completion may arrive **after** the Channel closed, a timeout fired, or the request ID was cancelled. Check request state—not just `channel.isActive()`—before sending results. A file written to disk **does not vanish automatically** if the client disconnects; specify whether side effects are kept, compensated, or rolled back.

If one Channel receives multiple payloads, file I/O tasks on a multi-worker pool may finish **out of arrival order**. Maintain sequence/request IDs and a unified state update point. If multiple tasks write to the same file, design locking, explicit offsets, or serialized appending; `ByteBuffer[]` does not solve concurrency.

## 8. AsynchronousFileChannel and APIs Retaining ByteBuffer After Returning

`AsynchronousFileChannel.write(ByteBuffer src, long position, A attachment, CompletionHandler<Integer, ? super A> handler)` is an asynchronous JDK API: the method can **return before processing the `ByteBuffer` finishes**. Meanwhile, the API may **retain the reference and read buffer contents later**.

If you pass a view from `ByteBuf.nioBuffer()` to such an API:

```java
ByteBuffer nioView = inbound.nioBuffer(
    inbound.readerIndex(), inbound.readableBytes());

// DANGEROUS if inbound is auto-released right after channelRead0,
// while the async operation still holds nioView.
asyncFileChannel.write(nioView, 0L, null, completionHandler);
```

You cannot let `inbound` be released when `channelRead0` exits and expect the async writer to always read valid original bytes. `ByteBuffer` does not increment `ByteBuf.refCnt()`, and pooled memory may be recycled by Netty.

### 8.1. Safe Approach: Independent Snapshot Kept Until Completion

Example copying into a **byte array** and wrapping it in an NIO buffer:

```java
byte[] snapshot = new byte[inbound.readableBytes()];
inbound.getBytes(inbound.readerIndex(), snapshot);
ByteBuffer ownedNio = ByteBuffer.wrap(snapshot);

// ownedNio and snapshot do not depend on inbound ByteBuf's lifetime.
// Keep them untouched (no mutate/clear/put) until async write completes.
asyncFileChannel.write(ownedNio, offset, null,
    new CompletionHandler<Integer, Void>() {
        @Override
        public void completed(Integer count, Void ignored) {
            // One write may complete only partially.
            // If ownedNio.hasRemaining(), schedule the next write
            // at offset + count, or report error per policy.
            // Report request done only after all bytes are written.
        }

        @Override
        public void failed(Throwable cause, Void ignored) {
            // Record failure, clean up request/channel state.
        }
    });
```

This is a **conceptual illustration**, not a full file-writing routine; you must keep `AsynchronousFileChannel` open and manage partial writes, offsets, and completion. `snapshot` is GC-managed, yet must not be mutated before the API finishes. Callbacks may fire on another thread; marshal state updates back to the Netty Channel's executor.

### 8.2. Avoiding Copies Requires Strict Reference Retention

You can `retain()` or create a `retainedDuplicate()` of the `ByteBuf`, obtain NIO views from the retained buffer, and `release()` **only after final completion**, provided:

- The external API allows direct/heap `ByteBuffer` views as intended.
- Memory is not mutated concurrently by another producer/consumer.
- No error, timeout, or cancellation path forgets to call `release()`.
- A cancelled task whose completion callback still fires later follows a clear ownership rule.
- Memory is never released early merely because the caller "no longer wants the result" if I/O may **still be reading the buffer**.

**Cancelling a `Future` does not prove underlying async I/O stopped touching memory.** Before releasing a retained buffer, rely on the external API's actual completion/cancellation guarantees, never guesswork.

## 9. Interoperating with SocketChannel, SSLEngine, and External Libraries

### 9.1. Java NIO SocketChannel

Java's `SocketChannel.write(ByteBuffer)` or `GatheringByteChannel.write(ByteBuffer[])` advances the NIO buffers' `position` by the **number of bytes actually written**. On a non-blocking socket, a write call may write **fewer bytes than requested**, including **0 bytes**. You must wait for write readiness; **never** spin in an infinite loop on the EventLoop when `write` returns 0.

In a Netty application, **never** reach underneath a Netty-managed `Channel` to invoke JDK `SocketChannel` writes directly and compete with Netty's flush/selector loop. Always send via `ctx.write()/writeAndFlush()` through `ChannelPipeline`; only touch a Java `SocketChannel` directly when you **truly own** that socket and selector in an isolated component.

### 9.2. SSLEngine and TLS

`javax.net.ssl.SSLEngine` takes NIO buffers for `wrap/unwrap`, yet carries **handshake state, delegated tasks, overflow/underflow handling, and `close_notify` rules**. Never manually call `SSLEngine.unwrap` on `ByteBuf.nioBuffer()` bypassing an `SslHandler` already in the pipeline.

When using Netty, place `SslHandler` in the right position in the child pipeline so Netty orchestrates TLS. Only integrate `SSLEngine` directly if building a standalone transport adapter while handling full non-blocking TLS state, buffer sizing, delegated tasks, and security checks.

**A valid `ByteBuffer` is not proof of a valid TLS message.** Transport framing and application protocols must be decoded in their proper layers.

### 9.3. MessageDigest, Compression, and Native Libraries

For non-blocking synchronous APIs with small inputs such as `MessageDigest.update(ByteBuffer)`, you can pass an NIO view directly **while the `ByteBuf` stays alive**. For large payloads and CPU-intensive hashing/compression, measure costs before keeping them on the EventLoop; offloading may be needed.

If native/FFI libraries retain direct memory addresses across callbacks, lifetime risks escalate: **a Netty pooled block may be recycled right after `release()`**. Avoid passing raw memory addresses or views to pointer-retaining libraries without strict memory-ownership and completion contracts.

## 10. How Direct, Heap, Pooled, and Byte Order Affect Interop

| Property | Meaning for non-Netty APIs | Risks |
| --- | --- | --- |
| Heap `ByteBuf` | Data may sit on Java heap, sometimes exposing backing array | Not every heap wrapper exposes `array()`; do not assume offset 0 |
| Direct `ByteBuf` | Cuts some copies on I/O paths; supported by NIO/native APIs | `hasArray()` usually false; release/reuse makes lingering views unsafe |
| Pooled `ByteBuf` | Allocator reuses memory to cut allocations | View held past release may see data from another allocation |
| `CompositeByteBuf` | Logically joins byte blocks without copying at creation | Single-buffer conversion may copy; prefer `nioBuffers()` |
| Read-only buffer | Suits read-only consumption | APIs attempting to write into the view fail |
| Different byte orders | Affects multi-byte integer/float interpretation | Misinterpreting binary protocols |
| Slice/duplicate | Views with separate indices over same backing memory | No independent reference added; data may be shared |
| Copy | Creates snapshot detached from source | Costs CPU/memory; bound byte sizes |

### 10.1. When an API Demands a Backing Array

Never do this blindly:

```java
// Unsafe across arbitrary ByteBufs:
byte[] bytes = buffer.array();
```

If a buffer has a backing array, `arrayOffset()` and `readerIndex()` also shift the effective offset. For direct buffers or wrappers without arrays, copy explicitly:

```java
byte[] bytes = new byte[buffer.readableBytes()];
buffer.getBytes(buffer.readerIndex(), bytes);
```

The same holds for NIO `ByteBuffer`: check `hasArray()` before calling `array()`, and compute offset via `arrayOffset() + position()` if an array segment is required. In public API integration code, copying is often safer and easier to verify than premature zero-copy optimization.

### 10.2. ByteOrder Does Not Auto-Translate When Wrapping Views

A protocol sending `0x01 0x02 0x03 0x04` as an integer must agree on little-endian vs. big-endian. Netty offers `getIntLE()`/`readIntLE()` and big-endian methods; NIO offers `ByteBuffer.order(ByteOrder.LITTLE_ENDIAN)`. **Wrapping never alters wire byte order.** Ensure both sides follow the same contract, and do not confuse `ByteBuffer.order()` with values already decoded by another codec.

## 11. Thread Safety and Lifetimes Across Executor Boundaries

A `ByteBuf` is normally processed sequentially on its `Channel`'s EventLoop, yet that **does not** make the object thread-safe when handed to a business pool. Before sending a shared-memory view to another thread, answer:

- Is any thread continuing to write into the underlying memory?
- Does the inbound handler auto-release the buffer after the callback?
- Who holds the extra reference if needed? Who releases it and when?
- Can a task be rejected, cancelled before running, or finish after `channelInactive`?
- Are queued job counts and total retained bytes bounded?
- Must results return to the EventLoop before mutating session state or writing outbound?

Options:

| Approach | Pros | Cons / requirements |
| --- | --- | --- |
| Small read/transform right on EventLoop | No executor hop; simple lifetime | Only for short, non-blocking work |
| `byte[]` snapshot or immutable DTO | Independent of source `ByteBuf` `refCnt` | Copy and memory overhead; requires quotas |
| `ByteBuf.copy()` then offload | Independent snapshot while keeping Netty APIs | Must release copy on every path |
| `retainedDuplicate()` then offload | May avoid copying | Shared memory; requires thread safety and release on completion/cancel/reject |
| Streaming/chunking | Lowers peak memory; suits large files/uploads | Needs backpressure, framing, state, and thorough error handling |

**Never treat `CompletableFuture`, `Promise`, or `ScheduledFuture.cancel(false)` as a memory ownership policy.** Futures report completion status; if underlying I/O is still reading a buffer, keep the buffer alive until the consumer truly finishes per API contract.

## 12. Backpressure When Passing Data to External APIs

A TCP client can send faster than a disk writes or a compression library runs. If a handler continuously calls `ByteBuf.copy()` and pushes into an unbounded executor queue, **not blocking the EventLoop** is insufficient: direct/heap memory and queues can still grow unboundedly.

Use:

1. **Frame/payload limits:** `LengthFieldBasedFrameDecoder`, `LineBasedFrameDecoder`, or custom bounded decoders.
2. **Bounded executors and bounded queues:** reject early when out of capacity.
3. **Per-Channel/tenant in-flight limits:** task counts, total snapshot bytes, pending requests.
4. **Inbound throttling:** controlled pausing of `autoRead` when quotas fill, resuming when downstream frees up.
5. **Outbound throttling:** `channel.isWritable()`, `channelWritabilityChanged()`, and write-buffer watermarks when replying to slow peers.
6. **Deadlines/cancellation with cleanup:** request cancellation and I/O completion are separate states; never release buffers still used by external APIs.
7. **Metrics:** queued bytes, task queue age, offload duration, EventLoop lag, direct memory, leak detection, and p95/p99 latency.

```mermaid
flowchart TB
    NET["TCP inbound ByteBuf"] --> CODEC["Frame decoder + size limit"]
    CODEC --> GATE{"Quota/in-flight has room?"}
    GATE -->|No| PAUSE["Pause autoRead / controlled reject"]
    GATE -->|Yes| SNAP["Snapshot or retain with proper ownership"]
    SNAP --> POOL["Bounded external API executor"]
    POOL --> RES["Result / error / cancel"]
    RES --> LOOP["Return to EventLoop to update session"]
    LOOP --> OUT{"Outbound writable?"}
    OUT -->|Yes| WRITE["writeAndFlush response"]
    OUT -->|No| WAIT["Throttle producer, bound queue"]
    PAUSE --> GATE
    WAIT --> OUT
```

The diagram is conceptual, not a busy-polling loop. In real code, resuming inbound/outbound is driven by capacity signals, completion callbacks, and `channelWritabilityChanged`; **never run `while (!isWritable()) Thread.sleep(...)` on the EventLoop**.

## 13. Common Mistakes During Conversion

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `nioBuffer()` and thinking NIO `position` updates `readerIndex` | Re-reading or skipping data | Track actual bytes processed and advance Netty index deliberately |
| Calling `nioBuffer()` on a composite expecting zero-copy | Hidden copy, extra allocations/latency | Use `nioBuffers()` when API supports scatter/gather |
| Releasing `ByteBuf` before async NIO callback runs | View reads reclaimed memory | Independent snapshot or retain until actual completion |
| `retain()` without `release()` when task is cancelled before starting | Direct memory leak | Explicit ownership state/cleanup for cancel/reject |
| Calling `ByteBuffer.array()` on a direct buffer | Exception | Check `hasArray()` or copy |
| Forgetting `arrayOffset()` and `position()` | Reading wrong data | Compute true offset and bounds |
| Calling `flip()` at the wrong moment | `remaining() == 0` or reading stale bytes | Distinguish newly written `ByteBuffer` from a readable view |
| Calling `FileChannel.write` inside `channelRead` | Blocks EventLoop, spikes tail latency | Use a bounded file executor |
| Assuming one NIO `write` writes the entire buffer | Truncated file/message | Loop on `hasRemaining` and handle partial writes |
| Copying unbounded payload from client-declared frame size | `OutOfMemoryError` | Validate max length before allocating |
| Writing to a shared view from another thread | Race/corruption | Snapshot or thread confinement |
| Wrapping a `ByteBuffer` from another `ByteBuf` assuming wrapper manages source lifetime | Use-after-release | Copy or obey source's retain contract |
| Calling `setAutoRead(false)` and forgetting to re-enable | Hung connection | Track quotas and ensure a resume path |
| Touching JDK `SocketChannel` directly under a Netty Channel | Races with EventLoop/selector | Send through Netty pipeline |
| Calling outbound `writeAndFlush` then manually releasing the same `ByteBuf` | Double-release / use-after-release | Respect ownership transfer to pipeline |

## 14. Testing with EmbeddedChannel and Non-Netty Interop Tests

`EmbeddedChannel` is useful for verifying codecs and handler ownership without real sockets. However, async NIO lifetime bugs across threads can only be caught properly with **integration/concurrency tests** and real external APIs.

### 14.1. Testing Indices and Position

Using `ByteBufNioInteropDemo`, assert that:

- `nioBuffer(...)` reads the exact `[readerIndex, writerIndex)` range.
- `MessageDigest.update(nio.duplicate())` leaves `ByteBuf.readerIndex` unchanged.
- `writeBytes(ByteBuffer)` increases Netty `writerIndex` and advances JDK `ByteBuffer.position` by exact byte count.
- `readBytes(ByteBuffer)` advances `readerIndex` and destination `ByteBuffer` requires `flip()` to read.
- `ByteBuf.copy()` yields independent data, whereas views/duplicates can share content.

### 14.2. Testing Composites

Build a two-component `CompositeByteBuf` and verify:

- Logical combined data equals `abcdef`.
- `nioBuffers()` can represent parts across multiple `ByteBuffer`s.
- Relative reads on each `ByteBuffer` do not mutate Netty indices.
- Releasing the composite does not require releasing components whose ownership already transferred.

**Never hardcode assertions requiring every Netty version to produce exactly two NIO buffers** across all wrapper/composition configurations; test byte sequences, ownership, and expected behavior.

### 14.3. EmbeddedChannel Test Pattern for Offloading to External APIs

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;

import java.nio.charset.StandardCharsets;

// Conceptual example: SnapshotHandler is an application-defined handler
// that copies data in channelRead0 and passes it to a service.
EmbeddedChannel channel = new EmbeddedChannel(
    new SnapshotHandler()
);

try {
    ByteBuf input = Unpooled.copiedBuffer(
        "payload", StandardCharsets.UTF_8);

    channel.writeInbound(input);
    channel.runPendingTasks();

    // Assert service received exact independent byte[]; did not keep
    // inbound ByteBuf after SimpleChannelInboundHandler auto-released.
} finally {
    channel.finishAndReleaseAll();
}
```

This is a **conceptual skeleton**, not a standalone runnable test since `SnapshotHandler` and the service test double must be defined. If the handler does not forward inbound, `writeInbound(...)` may leave no inbound/outbound message to read on the channel; assert outcomes through a fake service or observable state.

### 14.4. Testing Cancellation and FileChannel

Design tests with an executor whose task start and completion timing you can control; verify these paths:

| Scenario | Required evidence |
| --- | --- |
| File write task succeeds | File has exact bytes; buffer released; Channel receives reply when active |
| Executor rejects before accepting task | Snapshot/retained buffer released immediately |
| Channel closes while file task runs | Reply is not sent to dead Channel; request state cleaned up |
| Task cancelled before starting | Copy/retained buffer cleaned up even though `Runnable` never ran |
| Partial file write fails | Error propagates to right context; never reports success |
| Delayed `AsyncFileChannel` callback | Snapshot/retained buffer remains valid until real completion |
| Peer sends oversized frame | No over-limit snapshot, no OOM |

Use `ByteBuf.refCnt()` to diagnose lifecycles in tests and turn on leak detection at an appropriate level when needed. Never rely on whether GC happened to run as proof of correct reference counting. Real socket/transport tests must run separately to verify TCP framing, backpressure, and OS conditions.

## 15. Practice Exercises

**Exercise 1 — Index Sets.** Create a `ByteBuf` holding `"hello world"`, call `skipBytes(6)`, and then call `nioBuffer()`. Identify the first byte the NIO API reads, `remaining()`, and both Netty indices before and after the NIO API advances `position`.

**Exercise 2 — Hashing with MessageDigest.** Write a function computing SHA-256 over the readable region of a `ByteBuf` without advancing `readerIndex`. Compare using an NIO view directly vs. copying to `byte[]`; analyze cost and lifetime constraints.

**Exercise 3 — Composite.** Join three `ByteBuf`s into a `CompositeByteBuf`; call `nioBuffers()` and feed each segment to a consumer. Compare against `nioBuffer()` in buffer count, copies, and memory cost.

**Exercise 4 — Wrapping/Copying.** Create a `ByteBuffer` and derive two `ByteBuf`s: one wrapped, one copied. Mutate the source's backing array (in a controlled test), observe the difference, and explain why a shared view is inappropriate when source ownership is unclear.

**Exercise 5 — Direct Memory.** Allocate a direct `ByteBuf` via an allocator; test `hasArray()`, `array()`, and converting to an NIO view. Write an API adapter working on both heap and direct buffers without relying on a backing array.

**Exercise 6 — FileChannel.** Write fully decoded payloads to a file in a bounded worker pool, handling partial writes and releasing the `ByteBuf` on success/failure. Measure EventLoop lag and compare against an intentionally blocking file write on the EventLoop **only in a test environment**.

**Exercise 7 — Async Lifetime.** Pass a `ByteBuffer` to a mock API that retains it and reads only after the callback returns. Release the original `ByteBuf` before the mock API reads to reproduce the hazard, then fix it with a snapshot or retained reference with proper cleanup.

**Exercise 8 — Cancellation.** Cancel a task **before it starts**, after retaining an extra `ByteBuf` reference. Why does `finally` in the `Runnable` not execute? Design an owner guaranteeing exactly-once release.

**Exercise 9 — Binary Protocol.** Compare `ByteBuf.readIntLE()` and `ByteBuffer.order(LITTLE_ENDIAN).getInt()` to verify integer decoding. Add tests for big-endian and invalid frame lengths.

**Exercise 10 — Backpressure.** Have a client send payloads faster than file writing can keep up. Add total snapshot/in-flight byte quotas, `autoRead` pause/resume rules, and a rejection policy. Measure heap/direct memory, pending task counts, and wait times.

### Self-Check Questions

1. How do `ByteBuf`'s `readerIndex`/`writerIndex` differ from `ByteBuffer`'s `position`/`limit`?
2. Does `ByteBuf.nioBuffer()` always return a zero-copy view?
3. When should you prefer `nioBuffers()` over `nioBuffer()`?
4. Does calling `MessageDigest.update(ByteBuffer)` automatically consume `ByteBuf.readerIndex()`?
5. Why can you not call `ByteBuffer.array()` on arbitrary direct buffers?
6. Does `Unpooled.wrappedBuffer(ByteBuffer)` guarantee independent ownership from the source buffer?
7. If an inbound handler auto-releases `ByteBuf`, is it safe to pass an NIO view to an async writer used after the callback?
8. Can `FileChannel.write(ByteBuffer)` block despite being in the NIO package?
9. Why does a single `FileChannel.write` call not mean all bytes were written?
10. Who must `release()` a retained `ByteBuf` when a queued task is cancelled before starting?
11. Why must you never manually call JDK `SocketChannel.write` on a Netty-managed connection?
12. What does `isWritable()` solve—and not solve—when upstream produces data faster than a file writer?
13. Why check request status/Channel lifecycle when off-EventLoop completion arrives late?
14. Can a `ByteBuffer` view of a pooled `ByteBuf` stay safe after `ByteBuf.release()`?

**Conclusion:** `ByteBuf` and `ByteBuffer` can exchange data through Netty's NIO APIs, yet **converting types does not transfer ownership responsibilities**. Distinguish views from copies, align `readerIndex/writerIndex` with `position/limit`, use `nioBuffers()` for composites, handle partial I/O, and never let pooled memory be accessed after release. Crucially, external APIs may **block** or **retain data asynchronously**; offload properly, apply quotas/backpressure, and tie cleanup to the consumer's **true completion**.

## References

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — ByteBuf](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html)
- [Netty 4.1 API — CompositeByteBuf](https://netty.io/4.1/api/io/netty/buffer/CompositeByteBuf.html)
- [Netty 4.1 API — Unpooled](https://netty.io/4.1/api/io/netty/buffer/Unpooled.html)
- [Netty 4.1 API — ByteBufAllocator](https://netty.io/4.1/api/io/netty/buffer/ByteBufAllocator.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
- [Java SE 21 — ByteBuffer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/ByteBuffer.html)
- [Java SE 21 — FileChannel](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/FileChannel.html)
- [Java SE 21 — AsynchronousFileChannel](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousFileChannel.html)
- [Java SE 21 — MessageDigest](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html)

# Impact of TLS on File Transfer, Buffering, and Performance

> **Chapter:** TLS and Transport Security  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients and servers with Netty; mastering `EventLoop`, `Channel`, pipeline handlers, codecs, TCP/UDP transport, `ByteBuf`, reference counting, backpressure, TLS, and `EmbeddedChannel` testing.  
> **Objective:** Understand how TLS alters data paths, zero-copy, buffering, and CPU; implement Netty file streaming through `SslHandler` properly, bound resources, benchmark performance, and test.  
> **Scope:** TLS over TCP, Java 11+, Netty 4.1.x. Chunk and buffer sizes shown are test examples, not universal optimal thresholds for every environment.

## 1. The Problem: Sending Large Files Over TLS

Suppose a server must return a 1 GiB file. Over plaintext TCP, the OS can leverage `sendfile` or `FileChannel.transferTo` to avoid copying from kernel to user space. However, when enabling TLS in the standard way, data must be **encrypted into TLS records before being written to the socket**.

~~~text
Plaintext TCP (when supported by transport):
  File / page cache → OS sendfile → TCP socket → network

Standard TLS with SslHandler:
  File / page cache
       ↓
  File reader → bounded plaintext ByteBuf
       ↓
  SslHandler / SSLEngine encrypts into TLS records
       ↓
  Encrypted buffers → TCP socket → network

Receiving side:
  Encrypted TCP bytes → SslHandler decrypts
       ↓
  Plaintext ByteBuf → application decoder → file sink
~~~

Concerns go beyond "adding encryption" and include:

- In **how many bytes per chunk** is the file read?
- Which buffers sit in the application, `ChunkedWriteHandler`, TLS engine, Netty transport, and kernel?
- Does zero-copy `FileRegion` still work with `SslHandler`?
- If the client reads slowly, does the file reader keep generating chunks?
- Does write Future completion mean the client saved the file?
- How do handshakes, encrypt/decrypt, copies, and allocations affect throughput and latency?
- On cancellation or timeout, who releases `FileChannel` and `ByteBuf`?

**TLS protects data in transit**; it does not speed up file I/O, guarantee recipient persistence, or replace application-level framing.

### 1.1. TCP Active Differs from TLS Ready

~~~text
TCP connect → channelActive
       ↓
TLS handshake and certificate verification
       ↓
SslHandshakeCompletionEvent.SUCCESS
       ↓
Application exchanges plaintext via SslHandler
       ↓
close_notify and transport closure per lifecycle
~~~

`channelActive` does not prove certificates were authenticated. If an application sends a file only after TLS authentication, start only after the handshake succeeds or gate reliably on TLS readiness.

### 1.2. TLS Does Not Alter Application File Size Semantics

For a 1,048,576-byte file, HTTP `Content-Length` remains `1048576` **plaintext body bytes**. TLS records add wire overhead, so total TCP bytes are larger. Never use ciphertext byte counts as `Content-Length` or file checksums.

## 2. Three Distinct Boundaries: File Chunks, TLS Records, and TCP Segments

| Unit | Creator | Meaning |
|---|---|---|
| File chunk | File reader / application | Portion of the file read in one step |
| TLS record | `SslHandler` + `SSLEngine`/provider | Frames, encrypts, and authenticates data |
| TCP segment / read chunk | TCP/kernel/NIC/transport | Carries byte stream without preserving app message boundaries |
| HTTP content | HTTP encoder / streaming API (if HTTP) | Follows HTTP body framing |
| Whole file | Business protocol and file sink | Complete artifact to receive and verify |

~~~text
Application reads:   [16 KiB A][16 KiB B]
TLS encrypts:        [record 1][record 2][record 3] ...
TCP socket reads:    [chunk X][chunk Y][chunk Z] ...
Receiver application reconstructs exactly one file by protocol.
~~~

There is no guarantee one file chunk becomes one TLS record or one socket `channelRead`. TLS decrypts to a **plaintext byte stream**, not "one message per file."

### 2.1. Record Sizes and Overhead

TLS 1.2/1.3 define a core plaintext record fragment limit of **16,384 bytes ($2^{14}$)**, yet that **does not force** applications to read files in 16 KiB chunks. TLS providers can split a large application write across multiple records.

Beyond header bytes, a TLS record adds version/cipher-dependent overhead: authentication tags, nonce/IV representation, inner content types, and padding. Never assume a rigid "payload + 5 bytes" formula across all cipher suites.

One 64 KiB write can yield several TLS records; one 4 KiB file chunk is not guaranteed to produce a single record across every provider or flush policy. Benchmark against your actual implementation.

### 2.2. HTTP Framing Sits Inside TLS

~~~text
Plaintext HTTP/1.1 response headers + body
       ↓
TLS encrypt
       ↓
TCP ciphertext
       ↓
TLS decrypt
       ↓
HTTP client parses Content-Length / chunked / response semantics
~~~

TLS does not fix a wrong `Content-Length` or incomplete application framing. If the file size mutates mid-transfer after the server sent a fixed `Content-Length`, the body becomes invalidly short or long. For mutable files, use immutable snapshots, versioning, or controlled file handles.

## 3. Zero-Copy `sendfile`, `DefaultFileRegion`, and the TLS Path

### 3.1. Without TLS: `FileRegion` Helps

Netty's `DefaultFileRegion` represents a slice of a `FileChannel`. Over **plaintext** TCP, when kernel and transport support it, writes can leverage `sendfile`/`transferTo` and cut copying.

~~~java
// Plaintext raw TCP illustration; DO NOT pass through SslHandler.
FileChannel file = FileChannel.open(path, StandardOpenOption.READ);
long bytes = file.size();

ctx.writeAndFlush(new DefaultFileRegion(file, 0, bytes));
// Close FileChannel on completion/error/cancel;
// application protocol must define how receiver detects EOF.
~~~

"Zero-copy" does not mean zero CPU, zero I/O, or zero copying at every layer. Gains depend on OS, filesystem, kernel page cache, NIC, and transport type.

### 3.2. With TLS Enabled: Never Assume `FileRegion` Encrypts Automatically

`DefaultFileRegion` is not a plaintext `ByteBuf` ready for `SSLEngine` encryption. In a standard `SslHandler` pipeline, never write `FileRegion` as a default TLS file transfer; the handler may reject that outbound type or fail to achieve the intended path.

~~~text
WRONG assumption that TLS uses sendfile automatically:
  DefaultFileRegion → SslHandler → socket

RIGHT for standard Netty TLS:
  ChunkedNioFile / ChunkedFile → ByteBuf/HttpContent chunks
       → SslHandler encrypts → TCP socket
~~~

Exceptions like **kernel TLS (kTLS)**, hardware offload, or specialized native providers should be used only after verifying exact OS, TLS stack, Netty transport, and API support. Never infer from "OpenSSL is installed" that `DefaultFileRegion` gives zero-copy TLS.

### 3.3. Choosing a File-Transfer Strategy

| Condition | Recommended Approach | Mandatory Checks |
|---|---|---|
| Plaintext TCP, large files | `DefaultFileRegion` when supported by transport | Completion, file close, framing |
| Standard TLS | `ChunkedNioFile` or `ChunkedFile` + `ChunkedWriteHandler` | Chunk size, CPU, buffers, backpressure |
| Small file already in memory | Bounded `ByteBuf` | Never allocate unboundedly from untrusted input |
| Large file, many slow clients | Streaming bounded chunks | Max connections, concurrent downloads, timeouts |
| kTLS / advanced native | Verified supported stack only | Provider/OS/transport versions |
| File in remote storage | Async/bounded reader with backpressure | Network-to-network buffering |

### 3.4. `FileRegion` Does Not Define HTTP Framing

Even with zero-copy, raw TCP stays a byte stream. `FileRegion` neither emits HTTP headers, `Content-Length`, nor application checksums. Framing semantics remain the job of HTTP or the application protocol.

## 4. Plaintext Buffers, Ciphertext, Direct Memory, and Reference Counting

Logical diagram:

~~~mermaid
flowchart TD
    A["File channel / file cache"] --> B["Plaintext ByteBuf chunk"]
    B --> C["Application / ChunkedWriteHandler / pending writes"]
    C --> D["SslHandler + TLS provider"]
    D --> E["Encrypted ByteBuf / transport output"]
    E --> F["Kernel socket buffers and TCP"]
    F --> G["Peer SslHandler decrypts"]
    G --> H["HTTP codec / file sink"]
~~~

Each stage may allocate, copy, or retain depending on Netty version and TLS provider. This diagram is an analytical model, not an exact map of every engine's private buffers.

### 4.1. Heap vs. Direct Buffers

- **Heap `ByteBuf`:** bytes on Java heap; convenient for some app logic, yet may need copying for native I/O or crypto.
- **Direct `ByteBuf`:** off-heap; often beneficial for network/TLS providers, yet consumes direct/native memory.
- **Pooled `ByteBufAllocator`:** reduces allocations/GC by reusing memory, requiring careful pool and ownership tracking.
- **TLS provider buffers:** handshake, encrypt/decrypt, and record staging add overhead beyond application `ByteBuf`s.

There is no universal rule that "direct is always faster than heap" or "all TLS ciphertext is zero-copy." Compare using real workloads.

### 4.2. Total RSS Can Be High Even When Heap Is Low

A TLS server incurs memory across direct buffers, native TLS state, kernel socket buffers, page cache, file handles, and application queues. Inspecting only `Runtime.freeMemory()` misses most of the picture.

Monitor:

- JVM heap, non-heap, and GC pauses;
- Netty pooled/direct allocator usage;
- Container RSS, native memory, and `MaxDirectMemorySize` where applicable;
- Per-Channel outbound pending bytes;
- Active TLS connections and handshakes;
- Open file descriptors and file I/O latency;
- OS socket buffer pressure and TCP retransmits.

### 4.3. Clear Ownership Across Plaintext and Ciphertext

When `ChunkedInput` creates a `ByteBuf` and hands it off through `ChunkedWriteHandler` and `SslHandler`, never manually `release()` it again after `write`. The outbound pipeline and chunked writer manage ownership per contract; custom producers must still clean up if handoff fails or tasks are rejected.

~~~java
ByteBuf plain = ctx.alloc().buffer(4096);
try {
    fillBoundedChunk(plain);
    ctx.writeAndFlush(plain);
    plain = null; // Ownership transferred.
} finally {
    if (plain != null) {
        plain.release(); // Only if not handed off.
    }
}
~~~

This is illustrative, assuming `fillBoundedChunk` is defined by the application. Never reuse a single `ByteBuf` across multiple writes without understanding `retain()/duplicate()`, and never retain contents past handler auto-release without copying or retaining.

### 4.4. `ByteBuf` Leaks When Downloads Cancel

Downloads abort when clients close sockets, write timeouts fire, or quotas trip. Buffers sitting in custom queues and un-handed-off leases **must be released**. With `ChunkedInput`, ensure `close()`/cleanup executes on completion, writer failure, and cancellation paths.

Never test only the successful download path; OOMs normally happen on error and reconnect paths rather than the happy path.

## 5. Chunk Sizing and Flush Strategy

Consider transferring a **64 MiB** file:

| Chunk Size | Approx. Chunks | Trade-off |
|---|---|---|
| 1 KiB | 65,536 | Heavy per-chunk overhead, headers/metadata, and excessive flushes if written eagerly |
| 4 KiB | 16,384 | Small per-chunk footprint yet many operations |
| 16 KiB | 4,096 | Reasonable starting benchmark point for TLS |
| 32 KiB | 2,048 | Fewer reads, may span multiple TLS records |
| 64 KiB | 1,024 | Lower per-chunk overhead, higher peak buffer per chunk |
| 1 MiB | 64 | Risks memory bursts, latency spikes, pending-write pressure |

This table **does not** equate to TLS record or TCP segment counts. Application chunk size and TLS record size are independent variables.

### 5.1. Why Are Tiny Chunks CPU-Expensive?

~~~java
// Intentionally WRONG example: flushing byte by byte.
for (byte b : payload) {
    ctx.writeAndFlush(
        Unpooled.wrappedBuffer(new byte[] {b}));
}
~~~

Every operation incurs callback, queue, and scheduling overhead and can degrade TLS wrapping and flush/syscall efficiency. TLS implementations may coalesce small writes somewhat, yet you should never rely on that when designing large transfers.

### 5.2. Why Are Huge Chunks Problematic Too?

An 8 MiB `ByteBuf` creates memory pressure when many Channels wait to encrypt/write; with copies across plaintext/ciphertext or queues, memory climbs rapidly. Reading 8 MiB synchronously on the EventLoop also stalls that thread, raising tail latency for other connections.

### 5.3. 16 KiB Chunks Are Not a Rule

TLS records have their own plaintext fragment bound; writing 16 KiB does not guarantee one exact record or peak speed. Benchmark 4, 16, 32, and 64 KiB with your real file sizes, storage, NIC, ciphers, TLS provider, and concurrency.

### 5.4. How Often to Flush?

Batching multiple `write(...)` calls before a `flush()` can reduce overhead, yet buffering too much unflushed data increases latency and memory. With `ChunkedWriteHandler`, let it pace chunks down the pipeline instead of writing a tight loop calling `writeAndFlush` across the whole file inside a business handler.

A sound target is **bounded pending bytes**, not minimizing flushes at all costs.

## 6. Backpressure When Clients Read Slowly

A server can read 500 MiB/s from page cache while a client drains at 100 KiB/s. If the application keeps allocating and enqueuing `ByteBuf`s, TLS encryption will not throttle the upstream producer by itself.

~~~text
File reader: 500 MiB/s
        ↓
Unbounded queue: memory grows
        ↓
TLS encoder + outbound buffers
        ↓
Network/client: 100 KiB/s

Better:
  bounded producer → ChunkedWriteHandler / writability
  → pause file reading or bound in-flight chunks on slow consumers
~~~

### 6.1. What Does Netty Writability Mean?

`Channel.isWritable()` reflects local outbound pending bytes against watermarks. It is a **local buffer pressure signal**, not a guarantee the client received or persisted the file. `WriteBufferWaterMark` does not block writes automatically; if a producer ignores it, queues still grow unboundedly.

~~~java
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024));
~~~

In production, pair watermarks with caps on concurrent download requests, per-connection and global memory, deadlines, queues, and drop/close policies under overload.

### 6.2. `ChunkedWriteHandler` Helps Yet Is Not Admission Control

`ChunkedWriteHandler` pulls from `ChunkedInput` as pipeline capacity permits, preventing business handlers from reading and queueing the entire file upfront. It supports outbound chunked backpressure.

It **does not automatically bound** open file count, open Channels, heap/direct RAM, or external queues. A stalled download can hold a `FileChannel` open for a long time; deadlines and cancellation cleanup remain essential.

### 6.3. Never Poll `isWritable` with `Thread.sleep`

~~~java
// WRONG inside an EventLoop callback:
while (!ctx.channel().isWritable()) {
    Thread.sleep(10);
}
~~~

This blocking loop stalls every Channel sharing that EventLoop. Instead, pause the producer, listen to `channelWritabilityChanged`, use `ChunkedWriteHandler`, or coordinate asynchronously; never spin or block the I/O thread.

### 6.4. Allocate Only After Checking Quotas

A file download requires at minimum:

- Max active connections;
- Max concurrent file downloads;
- Max file size per request;
- Per-Channel pending response bytes;
- Per-user/tenant/global bandwidth quotas where needed;
- Disk I/O concurrency limits;
- Max request header/body size;
- Download deadlines and idle/write timeouts;
- Cancellation closing the file and cleaning state.

**Do not confuse `Content-Length` with memory reservation.** A server can stream a 1 GiB file in 16 KiB chunks without ever holding 1 GiB on the heap.

## 7. File I/O Can Block: Offload Off the EventLoop

The name `ChunkedNioFile` does not make `FileChannel` reads non-blocking. Reading from local or network-mounted filesystems can block the calling thread; meanwhile TLS encryption/`SSLEngine` consumes CPU.

### 7.1. Four Implementation Options

| Approach | Advantage | Risk / Caveat |
|---|---|---|
| Read via `Files.readAllBytes` | Minimal code | Allocates nearly full file size, unsuitable for large files |
| `ChunkedNioFile` + `ChunkedWriteHandler` on EventLoop | Simple setup | Disk reads can block EventLoop |
| Run file reader/chunked handler on `DefaultEventExecutorGroup` | Offloads file operations from socket EventLoop | Pool/queues must be bounded, cross-executor callbacks |
| `AsynchronousFileChannel` with explicit backpressure | True async read control | Complex ordering, lifecycle, and cancellation |

### 7.2. Assigning a Dedicated Executor Group for Potentially Blocking Handlers

~~~java
EventExecutorGroup fileWorkers =
    new DefaultEventExecutorGroup(4);

// Inside each ChannelInitializer:
pipeline.addLast(fileWorkers, "chunked",
    new ChunkedWriteHandler());
pipeline.addLast(fileWorkers, "download",
    new TlsFileDownloadHandler(file));
~~~

Because outbound flows from `download` toward the transport, adding `ChunkedWriteHandler` **before** the business handler lets it intercept `HttpChunkedInput` ahead of the HTTP encoder and `SslHandler`.

Note: `DefaultEventExecutorGroup` has finite worker threads, yet that **does not** automatically bound its task queue or memory. Enforce admission control before/at the handler. If file I/O stalls heavily, benchmark scheduling fairness across file workers.

### 7.3. TLS + HTTP File-Streaming Pipeline

~~~text
NioSocketChannel
   │
   ├─ SslHandler                       (I/O event loop)
   ├─ HttpServerCodec                  (I/O event loop)
   ├─ HttpObjectAggregator             (I/O event loop)
   ├─ ChunkedWriteHandler              (file executor group)
   └─ TlsFileDownloadHandler           (file executor group)

Inbound:
  TLS decrypt → HTTP request decoder → FullHttpRequest → handler

Outbound:
  handler writes HttpResponse then HttpChunkedInput
  → ChunkedWriteHandler reads file in bounded chunks
  → HttpServerCodec serializes HTTP contents
  → SslHandler encrypts bytes
  → TCP
~~~

In this example, the served file is fixed; user URIs must never map directly to arbitrary filesystem paths. File authorization, path canonicalization, and symlink checks remain mandatory in multi-file servers.

## 8. Distinguishing Chunked Producers from HTTP Chunked Transfer Encoding

`HttpChunkedInput` wraps a `ChunkedInput<ByteBuf>`, such as `ChunkedNioFile`, to emit HTTP content objects. **Using a chunked producer in Netty does not imply HTTP `Transfer-Encoding: chunked`.**

When file size is known and immutable, send:

~~~http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1048576
Content-Disposition: attachment; filename="sample.bin"

[1048576 bytes HTTP body]
~~~

The HTTP body is produced in code chunks, yet the client uses `Content-Length` to know the exact length. With HTTP/1.1 `Transfer-Encoding: chunked`, the wire format includes hex chunk-size lines and a terminating chunk; never combine conflicting `Content-Length` and `Transfer-Encoding: chunked` headers on the same message.

### 8.1. Range Requests Are a Separate Problem

HTTP Range/`206 Partial Content` requires `Content-Range`, exact offsets, conditional headers, authorization, and size/version consistency. The demo below serves only complete files with `200 OK`. `Range` headers can be ignored to serve the full representation (per HTTP semantics), without claiming resume support.

### 8.2. `Content-Length` Excludes TLS Overhead

`Content-Length` counts HTTP representation bytes **before TLS**. Never include TLS authentication tags, record headers, or padding in `Content-Length`.

### 8.3. File Consistency During Long Downloads

If a file is modified or truncated mid-read, bytes sent can diverge from the declared header. For correctness, serve immutable published artifacts/snapshots, prevent post-publish mutation, or enforce versioning/ETags. Verify actual transmitted bytes against expected size on completion.

### 8.4. TLS Integrity Differs from Whole-File Checksums

TLS record authentication catches wire ciphertext tampering, not whether the file at rest matches a published version or persisted intact. When end-to-end file integrity matters, add SHA-256 checksums or signed manifests alongside application and storage lifecycle checks.

## 9. Misconceptions Causing Security or Performance Bugs

| Misconception | Reality | Correct Practice |
|---|---|---|
| TLS still uses zero-copy `DefaultFileRegion` by default | TLS engines need plaintext chunks to encrypt | Chunked streaming; use specialized kTLS only when verified |
| All `ByteBuf`s live on JVM heap | Netty/TLS use direct/native memory | Track pooled allocators, RSS, and direct limits |
| One file chunk = one TLS record | TLS providers split/coalesce independently | Never rely on record boundaries |
| One TLS record = one HTTP content | TLS provides encrypted stream framing | Use HTTP codecs and content framing separately |
| `writeAndFlush` succeeds = client saved file | Future reflects local pipeline/I/O state | Client verifies length, checksum, and commit |
| `Channel.isWritable()` = client reads fast | Local buffered write watermark signal only | Bounded producers/queues and timeouts |
| `ChunkedNioFile` never blocks | `FileChannel.read` can block | Offload file I/O or use async file readers |
| HTTP `Content-Length` counts ciphertext | Measures HTTP body bytes | Compute from file representation size |
| `ChunkedWriteHandler` bounds everything | Helps outbound chunk pacing only | Admission, quotas, and global budgets |
| 1 MiB chunks are always faster | Can cause memory bursts and latency | Benchmark multiple chunk sizes |
| Disabling cert checks makes TLS benchmarks fair | Alters security behavior and handshake trust | Use valid CA and hostname verification |
| Turning off TLS in prod to save CPU | Loses confidentiality and authentication | Profile, tune ciphers/providers/hardware first |

## 10. Example: HTTPS File Server with `ChunkedNioFile`

Java 11+, Netty 4.1.x example. The server serves only **one preconfigured file** at `GET /download`, returning HTTP/1.1 `200 OK` and `Content-Length`; it never derives paths from user URIs. One connection serves one download and closes to keep lifecycle clear. File reads are offloaded off the EventLoop.

~~~text
GET /download over TLS
  SslHandler decrypts → HttpServerCodec → HttpObjectAggregator
       → TlsFileDownloadHandler (opens fixed file, checks size)
       → HttpResponse(Content-Length: file size)
       → HttpChunkedInput(ChunkedNioFile)
       → ChunkedWriteHandler → HttpServerCodec
       → SslHandler encrypts → TCP socket
~~~

### 10.1. Bounded Business Handler with Cleanup

~~~java
// TlsFileDownloadHandler.java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.DefaultFullHttpResponse;
import io.netty.handler.codec.http.DefaultHttpResponse;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpChunkedInput;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpHeaderValues;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpResponse;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpUtil;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.stream.ChunkedNioFile;

import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class TlsFileDownloadHandler
        extends SimpleChannelInboundHandler<FullHttpRequest> {

    private static final int CHUNK_BYTES = 16 * 1024;
    private static final long MAX_FILE_BYTES = 512L * 1024 * 1024;

    private final Path publishedFile;
    private boolean started;

    public TlsFileDownloadHandler(Path publishedFile) {
        this.publishedFile = publishedFile;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, FullHttpRequest req) {

        // Never interleave multiple file responses on the same HTTP/1.1
        // connection; demo always returns Connection: close.
        if (started) {
            return;
        }
        started = true;

        if (!req.decoderResult().isSuccess()) {
            reject(ctx, HttpResponseStatus.BAD_REQUEST);
            return;
        }
        if (req.method() != HttpMethod.GET) {
            reject(ctx, HttpResponseStatus.METHOD_NOT_ALLOWED);
            return;
        }
        if (!"/download".equals(req.uri())) {
            reject(ctx, HttpResponseStatus.NOT_FOUND);
            return;
        }
        if (!Files.isRegularFile(publishedFile)) {
            reject(ctx, HttpResponseStatus.NOT_FOUND);
            return;
        }

        FileChannel file = null;
        HttpChunkedInput chunks = null;

        try {
            // File metadata/open/read can BLOCK: register handler
            // and ChunkedWriteHandler on a file executor group.
            file = FileChannel.open(
                publishedFile, StandardOpenOption.READ);
            long length = file.size();

            if (length < 0 || length > MAX_FILE_BYTES) {
                file.close();
                file = null;
                reject(ctx, HttpResponseStatus.REQUEST_ENTITY_TOO_LARGE);
                return;
            }

            // Prepare input before queuing 200 response headers.
            chunks = new HttpChunkedInput(
                new ChunkedNioFile(file, 0, length, CHUNK_BYTES));

            HttpResponse response = new DefaultHttpResponse(
                HttpVersion.HTTP_1_1, HttpResponseStatus.OK);
            response.headers().set(
                HttpHeaderNames.CONTENT_TYPE,
                "application/octet-stream");
            response.headers().set(
                HttpHeaderNames.CONTENT_DISPOSITION,
                "attachment; filename=\"sample.bin\"");
            HttpUtil.setContentLength(response, length);
            HttpUtil.setKeepAlive(response, false);

            ctx.write(response)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

            // ChunkedWriteHandler takes ownership of ChunkedInput.
            ChannelFuture transfer = ctx.writeAndFlush(chunks);
            chunks = null;
            file = null;

            transfer.addListener(future -> {
                if (!future.isSuccess()) {
                    // Production: bounded metric/log, avoid leaking paths.
                    System.err.println(
                        "File transfer error: " + future.cause());
                }
                // Future = local Netty transfer, NOT remote
                // durable storage acknowledgment.
                ctx.close();
            });
        } catch (Exception failure) {
            try {
                if (chunks != null) {
                    chunks.close();
                } else if (file != null) {
                    file.close();
                }
            } catch (Exception cleanupError) {
                failure.addSuppressed(cleanupError);
            }

            // If response headers were already queued, never inject
            // HTTP 500 mid-body: close the connection.
            ctx.close();
        }
    }

    private static void reject(
            ChannelHandlerContext ctx, HttpResponseStatus status) {
        FullHttpResponse res = new DefaultFullHttpResponse(
            HttpVersion.HTTP_1_1, status);
        HttpUtil.setContentLength(res, 0);
        res.headers().set(
            HttpHeaderNames.CONNECTION, HttpHeaderValues.CLOSE);
        ctx.writeAndFlush(res)
           .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        ctx.close();
    }
}
~~~

### 10.2. Why Not Return HTTP 500 When a Read Fails Mid-Body?

Once the client received `200 OK` with `Content-Length: 1000000`, if reading fails at byte 300000, the server cannot splice a new HTTP `500` inside the open body. That corrupts framing. Fail/close the transport so the client detects an incomplete response, log/record metrics, and let the application retry if appropriate.

### 10.3. Why Avoid `Files.readAllBytes`?

`Files.readAllBytes` allocates nearly the entire file size and blocks on disk I/O; with 512 MiB files and 100 concurrent clients, memory blows far past budgets. `ChunkedNioFile` emits bounded chunks; `ChunkedWriteHandler` reads ahead only as outbound capacity permits.

### 10.4. Ownership of `ChunkedInput` and `FileChannel`

Before `writeAndFlush`, the caller closes `FileChannel`/`HttpChunkedInput` if setup fails. Once handed off, `ChunkedWriteHandler` drives chunks and closes input on completion or abort per contract. Never call `chunks.close()` immediately after handoff, and never `release()` buffers already written.

If writing a custom chunked producer, handle close paths, canceled futures, timeouts, `handlerRemoved`, and `EventLoop` shutdown. Test error paths thoroughly, not just the happy path.

### 10.5. Files Can Change Mid-Transfer

Reading `file.size()` does not create an immutable snapshot. If the file is truncated or overwritten while streaming, the declared `Content-Length` breaks or bytes mix revisions. Production servers should publish immutable files, versioned snapshots, or change/ETag guards.

## 11. `ServerBootstrap`: TLS Encryption After HTTP and Chunked Writer

~~~java
// TlsFileServerMain.java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;
import io.netty.handler.stream.ChunkedWriteHandler;
import io.netty.util.concurrent.DefaultEventExecutorGroup;
import io.netty.util.concurrent.EventExecutorGroup;
import java.io.File;
import java.nio.file.Path;

public final class TlsFileServerMain {
    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            System.err.println("Usage: TlsFileServerMain "
                + "<server-cert.pem> <server-key.pem> <file>");
            return;
        }

        final Path fixedFile = Path.of(args[2]);
        final SslContext sslContext = SslContextBuilder
            .forServer(new File(args[0]), new File(args[1]))
            .sslProvider(SslProvider.JDK)
            .protocols("TLSv1.3", "TLSv1.2")
            .build();

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        EventExecutorGroup fileWorkers =
            new DefaultEventExecutorGroup(4);
        Channel listener = null;

        try {
            ServerBootstrap b = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        // A fresh SslHandler per TCP Channel.
                        SslHandler ssl =
                            sslContext.newHandler(ch.alloc());
                        ssl.setHandshakeTimeoutMillis(10_000);

                        ch.pipeline()
                            .addLast("tls", ssl)
                            .addLast("http",
                                new HttpServerCodec(4096, 8192, 8192))
                            .addLast("aggregate",
                                new HttpObjectAggregator(8192))
                            // Offload file metadata/reads; never spawn
                            // a dedicated I/O thread per client.
                            .addLast(fileWorkers, "chunked",
                                new ChunkedWriteHandler())
                            .addLast(fileWorkers, "download",
                                new TlsFileDownloadHandler(fixedFile));
                    }
                });

            listener = b.bind("127.0.0.1", 9443)
                .sync().channel();
            System.out.println("GET https://localhost:9443/download");
            listener.closeFuture().sync();
        } finally {
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
            fileWorkers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### 11.1. Actual Outbound Ordering

~~~text
TlsFileDownloadHandler (file worker)
  → HttpChunkedInput / ChunkedWriteHandler (file worker)
  → HttpServerCodec (EventLoop) → HTTP bytes
  → SslHandler (EventLoop) → TLS ciphertext
  → NioSocketChannel / TCP
~~~

`ChunkedWriteHandler` must sit **ahead of** the handler writing `HttpChunkedInput` on the outbound path (here, added to the pipeline before the business handler), and `SslHandler` must sit at the head for TLS connections.

### 11.2. Offloading Is Not Magic

`DefaultEventExecutorGroup` keeps file reads/handlers from blocking socket EventLoops, yet does not convert `FileChannel.read` into async storage I/O. Bounded admission, queue-depth monitoring, and open file-handle limits are still needed; TLS encryption still burns CPU on the I/O/TLS path.

### 11.3. Extra Security Limits Needed for Production

The demo binds loopback and serves a fixed path. Real servers still require authentication/authorization, path-traversal/symlink protection for dynamic paths, request deadlines, per-user quotas, max concurrent downloads, immutable file snapshots, up-to-date TLS policies, and safe shutdown.

### 11.4. Stage-Specific Timeouts

`SslHandler.setHandshakeTimeoutMillis` bounds only the TLS handshake, not file transfer duration. Add total download deadlines, outbound no-progress timeouts, idle policies, and cleanup on client cancellation or socket closure.

## 12. TLS Client Streaming `HttpContent` Without Buffering Full Files in RAM

The client downloads from `https://localhost:9443/download`, authenticates the certificate using the lab CA, matches `DNS:localhost`, and sends `GET` **only after TLS handshake success**. The response streams chunk by chunk as `HttpContent` into a pre-opened `FileChannel`; the client verifies exact byte count against `Content-Length`.

**Never use `HttpObjectAggregator` on a client downloading large files**, as it buffers the entire body into `FullHttpResponse` before delivering it to the application.

### 12.1. `TlsFileSinkHandler.java`

~~~java
// TlsFileSinkHandler.java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.DefaultFullHttpRequest;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.HttpContent;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpHeaderValues;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpObject;
import io.netty.handler.codec.http.HttpResponse;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpUtil;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.codec.http.LastHttpContent;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.ClosedChannelException;
import java.nio.channels.FileChannel;
import java.util.concurrent.CompletableFuture;

public final class TlsFileSinkHandler
        extends SimpleChannelInboundHandler<HttpObject> {

    private static final long MAX_FILE_BYTES =
        512L * 1024 * 1024;

    private final FileChannel destination;
    private final CompletableFuture<Long> completed;

    private boolean headersSeen;
    private long expectedBytes = -1;
    private long receivedBytes;

    public TlsFileSinkHandler(
            FileChannel destination,
            CompletableFuture<Long> completed) {
        this.destination = destination;
        this.completed = completed;
    }

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event)
            throws Exception {

        if (event instanceof SslHandshakeCompletionEvent) {
            SslHandshakeCompletionEvent handshake =
                (SslHandshakeCompletionEvent) event;

            if (!handshake.isSuccess()) {
                fail(ctx, handshake.cause());
                return;
            }

            // Send HTTP request only after server certificate
            // and hostname were verified by SSLEngine.
            FullHttpRequest get = new DefaultFullHttpRequest(
                HttpVersion.HTTP_1_1,
                HttpMethod.GET,
                "/download");

            get.headers().set(
                HttpHeaderNames.HOST, "localhost");
            get.headers().set(
                HttpHeaderNames.CONNECTION,
                HttpHeaderValues.CLOSE);

            ctx.writeAndFlush(get)
               .addListener((ChannelFutureListener) write -> {
                   if (!write.isSuccess()) {
                       fail(ctx, write.cause());
                   }
               });
        }

        super.userEventTriggered(ctx, event);
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, HttpObject message) {

        try {
            // A FullHttpResponse implements both HttpResponse
            // and LastHttpContent: handle both branches when needed.
            if (message instanceof HttpResponse) {
                HttpResponse response = (HttpResponse) message;

                if (headersSeen
                        || !response.decoderResult().isSuccess()
                        || response.status() != HttpResponseStatus.OK) {
                    fail(ctx, new IOException(
                        "Unexpected HTTP response"));
                    return;
                }

                long n = HttpUtil.getContentLength(response, -1);
                if (n < 0 || n > MAX_FILE_BYTES) {
                    fail(ctx, new IOException(
                        "Invalid/missing Content-Length"));
                    return;
                }

                headersSeen = true;
                expectedBytes = n;
            }

            if (message instanceof HttpContent) {
                if (!headersSeen || completed.isDone()) {
                    fail(ctx, new IOException(
                        "Content without valid headers"));
                    return;
                }

                ByteBuf content =
                    ((HttpContent) message).content();

                int bytes = content.readableBytes();
                if (bytes > expectedBytes - receivedBytes) {
                    fail(ctx, new IOException(
                        "Received more bytes than declared"));
                    return;
                }

                // Copy only one content chunk; never retain
                // the full file or ByteBuf past callback.
                ByteBuffer[] views = content.nioBuffers(
                    content.readerIndex(), bytes);

                for (ByteBuffer view : views) {
                    while (view.hasRemaining()) {
                        int written = destination.write(view);
                        if (written <= 0) {
                            throw new IOException(
                                "File sink made no progress");
                        }
                    }
                }
                receivedBytes += bytes;

                if (message instanceof LastHttpContent) {
                    if (receivedBytes != expectedBytes) {
                        fail(ctx, new IOException(
                            "Body shorter than Content-Length"));
                        return;
                    }

                    // Can be slow: handler runs on file worker
                    // executor, NOT the EventLoop.
                    destination.force(true);
                    completed.complete(receivedBytes);
                    ctx.close();
                }
            }
        } catch (Exception failure) {
            fail(ctx, failure);
        }
    }

    private void fail(
            ChannelHandlerContext ctx, Throwable failure) {
        if (failure == null) {
            failure = new IOException("Unknown TLS/IO failure");
        }
        completed.completeExceptionally(failure);
        ctx.close();
    }

    @Override
    public void channelInactive(
            ChannelHandlerContext ctx) throws Exception {
        if (!completed.isDone()) {
            completed.completeExceptionally(
                new ClosedChannelException());
        }
        super.channelInactive(ctx);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        fail(ctx, cause);
    }
}
~~~

### 12.2. Why Use `ByteBuf.nioBuffers`?

A `ByteBuf` can span multiple memory regions (composite `ByteBuf`), so `nioBuffers(readerIndex, length)` exposes the `ByteBuffer` views to write; `FileChannel.write` can perform partial writes, so loop until `view.hasRemaining() == false`.

These are **views**, not long-lived data buffers. The inbound `HttpContent` is auto-released by `SimpleChannelInboundHandler` after the callback returns; never stash these views or the `ByteBuf` into an external queue without proper ownership.

### 12.3. Client Can Block If Disk Is Very Slow

The handler is offloaded to a file executor group so `FileChannel.write`/`force` does not block the I/O EventLoop. However, the demo **lacks complete demand-driven inbound throttling**: if network outpaces disk, queued tasks and decoded chunks waiting on the executor can grow.

In production, cap total queued bytes, toggle `AUTO_READ` or consumer demand, resume on write/flush completion, and handle timeouts and cancellations. Simply offloading to a worker pool **does not** guarantee bounded memory.

### 12.4. Why Not Mark Completion in `channelInactive`?

If the socket closes after receiving 90% of `Content-Length`, that is a failed download, not a complete file. The handler completes the Future successfully only upon seeing `LastHttpContent` **and** matching expected length. If `channelInactive` arrives first, the Future fails.

### 12.5. `Content-Length` Does Not Replace Whole-File Checksums

A file with the exact byte count can still contain corrupted or mismatched content. When artifact integrity matters, compare cryptographic hashes or signatures against a trusted manifest or use a revision-verified protocol.

## 13. Client Bootstrap: Trusting the Lab CA and Verifying Hostnames

~~~java
// TlsFileClientMain.java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.http.HttpClientCodec;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;
import io.netty.util.concurrent.DefaultEventExecutorGroup;
import io.netty.util.concurrent.EventExecutorGroup;

import javax.net.ssl.SSLParameters;
import java.io.File;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class TlsFileClientMain {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            System.err.println("Usage: TlsFileClientMain "
                + "<trusted-ca.pem> <downloaded-file>");
            return;
        }

        // Trust specified CA, NEVER an accept-all trust manager.
        final SslContext sslContext = SslContextBuilder
            .forClient()
            .sslProvider(SslProvider.JDK)
            .trustManager(new File(args[0]))
            .protocols("TLSv1.3", "TLSv1.2")
            .build();

        EventLoopGroup group = new NioEventLoopGroup(1);
        EventExecutorGroup fileWorkers =
            new DefaultEventExecutorGroup(2);
        CompletableFuture<Long> completed =
            new CompletableFuture<>();
        Channel channel = null;

        FileChannel destination = FileChannel.open(
            Path.of(args[1]),
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE);

        try {
            Bootstrap b = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5000)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        // TCP connects to 127.0.0.1, TLS identity
                        // verified is SAN DNS:localhost.
                        SslHandler ssl = sslContext.newHandler(
                            ch.alloc(), "localhost", 9443);

                        SSLParameters params =
                            ssl.engine().getSSLParameters();
                        params.setEndpointIdentificationAlgorithm(
                            "HTTPS");
                        ssl.engine().setSSLParameters(params);

                        ssl.setHandshakeTimeoutMillis(10_000);

                        ch.pipeline()
                            .addLast("tls", ssl)
                            .addLast("http", new HttpClientCodec())
                            // No HttpObjectAggregator for large files.
                            .addLast(fileWorkers, "sink",
                                new TlsFileSinkHandler(
                                    destination, completed));
                    }
                });

            channel = b.connect("127.0.0.1", 9443)
                .sync().channel();

            // Main may wait; EventLoop callbacks never call sync/get.
            long bytes = completed.get(45, TimeUnit.SECONDS);
            System.out.println("Downloaded bytes: " + bytes);
        } finally {
            if (channel != null) {
                channel.close().syncUninterruptibly();
            }
            group.shutdownGracefully().syncUninterruptibly();
            fileWorkers.shutdownGracefully().syncUninterruptibly();
            destination.close();
        }
    }
}
~~~

### 13.1. Why Must DNS SAN `localhost` Be Used?

The lab server certificate needs `DNS:localhost` when the client verifies `localhost`. TCP can connect to loopback IP `127.0.0.1` while expected identity remains `localhost`. In production, verify the **real service hostname**, never replacing it with `localhost` or disabling verification when certificates fail.

### 13.2. Why Is `SSLParameters` Endpoint Identification Enabled?

`SslContextBuilder.forClient()` configures trust validation, yet never assume every `SSLEngine` creation path enables full hostname verification automatically. With the JDK provider here, setting `HTTPS` endpoint identification validates peer certificate identity.

`SNI` and hostname verification are distinct: sending SNI for certificate selection does not mean the client verified the certificate matches the hostname.

### 13.3. Never Use `InsecureTrustManagerFactory` for Benchmarks

Disabling certificate verification invalidates benchmarks relative to production security policy. Use a lab CA and proper SANs; match TLS versions, cipher suites, and providers on both ends.

### 13.4. Timeouts in the Demo

- 5 seconds: TCP connect deadline;
- 10 seconds: TLS handshake deadline;
- 45 seconds: overall demo download wait timeout;
- Production still needs write-progress timeouts, inbound disk-demand budgets, retries, and global quotas.

Do not mistake `main`'s `CompletableFuture.get` for a complete application-level deadline. On expiration, close the Channel, clean up `FileChannel`/queues, and handle partial files (delete or atomically rename after checksum verification).

## 14. Testing Handlers with `EmbeddedChannel`

`EmbeddedChannel` tests HTTP framing and file-streaming logic without real sockets. However, it **does not prove** certificate/hostname verification, TLS record encryption, cipher negotiation, or network bandwidth. Separate tests into:

- HTTP file server business pipeline **without `SslHandler`** to test chunked output and ownership;
- Client file sink receiving `HttpObject` directly to test byte accounting;
- Synthetic `SslHandshakeCompletionEvent` only to verify readiness gating;
- Dedicated integration tests with **real TLS engines, real CAs, and real sockets**.

### 14.1. Testing HTTP File Server Completeness

~~~java
// TlsFileDownloadHandlerTest.java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.stream.ChunkedWriteHandler;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

final class TlsFileDownloadHandlerTest {
    private static String readHttpResponseBytes(
            EmbeddedChannel server) {
        ByteBuf all = Unpooled.buffer();
        try {
            Object next;
            while ((next = server.readOutbound()) != null) {
                assertTrue(next instanceof ByteBuf,
                    "Expected serialized HTTP ByteBuf");
                ByteBuf chunk = (ByteBuf) next;
                try {
                    all.writeBytes(
                        chunk, chunk.readerIndex(),
                        chunk.readableBytes());
                } finally {
                    chunk.release();
                }
            }
            return all.toString(StandardCharsets.ISO_8859_1);
        } finally {
            all.release();
        }
    }

    private static void sendGet(
            EmbeddedChannel server, String path) {
        String request = "GET " + path + " HTTP/1.1\r\n"
            + "Host: localhost\r\n"
            + "\r\n";

        server.writeInbound(Unpooled.copiedBuffer(
            request, StandardCharsets.US_ASCII));
        server.runPendingTasks();
    }

    @Test
    void sendsFileInHttpResponseWithExactLength()
            throws Exception {
        Path file = Files.createTempFile("netty-tls-file", ".bin");
        Files.write(file,
            "ABCDEF".getBytes(StandardCharsets.US_ASCII));

        EmbeddedChannel server = new EmbeddedChannel(
            new HttpServerCodec(),
            new HttpObjectAggregator(8192),
            new ChunkedWriteHandler(),
            new TlsFileDownloadHandler(file));

        try {
            sendGet(server, "/download");

            String response = readHttpResponseBytes(server);
            assertTrue(response.startsWith("HTTP/1.1 200 OK\r\n"));
            assertTrue(response.toLowerCase()
                .contains("content-length: 6"));
            assertTrue(response.endsWith("\r\n\r\nABCDEF"));
        } finally {
            server.finishAndReleaseAll();
            Files.deleteIfExists(file);
        }
    }

    @Test
    void unknownPathReturns404BeforeStreaming()
            throws Exception {
        Path file = Files.createTempFile("netty-tls-file", ".bin");
        EmbeddedChannel server = new EmbeddedChannel(
            new HttpServerCodec(),
            new HttpObjectAggregator(8192),
            new ChunkedWriteHandler(),
            new TlsFileDownloadHandler(file));

        try {
            sendGet(server, "/does-not-exist");
            String response = readHttpResponseBytes(server);
            assertTrue(response.startsWith(
                "HTTP/1.1 404 Not Found\r\n"));
            assertTrue(response.toLowerCase()
                .contains("content-length: 0"));
        } finally {
            server.finishAndReleaseAll();
            Files.deleteIfExists(file);
        }
    }

    @Test
    void emptyFileCanProduceZeroLengthBody()
            throws Exception {
        Path file = Files.createTempFile("netty-tls-file", ".bin");
        EmbeddedChannel server = new EmbeddedChannel(
            new HttpServerCodec(),
            new HttpObjectAggregator(8192),
            new ChunkedWriteHandler(),
            new TlsFileDownloadHandler(file));

        try {
            sendGet(server, "/download");
            String response = readHttpResponseBytes(server);
            assertTrue(response.startsWith("HTTP/1.1 200 OK\r\n"));
            assertTrue(response.toLowerCase()
                .contains("content-length: 0"));
            assertTrue(response.endsWith("\r\n\r\n"));
        } finally {
            server.finishAndReleaseAll();
            Files.deleteIfExists(file);
        }
    }
}
~~~

### 14.2. Why Omit `SslHandler` from the Unit Test Above?

This tests **the application producer**: HTTP headers and body bytes before encryption. Placing an `SslHandler` with a real `SSLEngine` into `EmbeddedChannel` requires orchestrating the TLS handshake, certificates/trust, crypto wrap/unwrap, and encrypted byte transfers between two endpoints. Firing a fake `SslHandshakeCompletionEvent.SUCCESS` alone will **not** yield genuinely encrypted bytes.

### 14.3. Testing `FileSink` Across `HttpContent`s

~~~java
// TlsFileSinkHandlerTest.java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.DefaultFullHttpRequest;
import io.netty.handler.codec.http.DefaultHttpContent;
import io.netty.handler.codec.http.DefaultHttpResponse;
import io.netty.handler.codec.http.DefaultLastHttpContent;
import io.netty.handler.codec.http.HttpResponse;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpUtil;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;
import org.junit.jupiter.api.Test;

import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

import static org.junit.jupiter.api.Assertions.*;

final class TlsFileSinkHandlerTest {
    private static void fakeSuccessfulHandshake(
            EmbeddedChannel channel) {
        // Tests readiness logic ONLY, not a real TLS engine.
        channel.pipeline().fireUserEventTriggered(
            SslHandshakeCompletionEvent.SUCCESS);

        DefaultFullHttpRequest get = channel.readOutbound();
        assertNotNull(get);
        try {
            assertEquals("/download", get.uri());
        } finally {
            get.release();
        }
    }

    @Test
    void clientWritesTwoContentsAndVerifiesLength()
            throws Exception {
        Path path = Files.createTempFile("netty-received", ".bin");
        CompletableFuture<Long> result = new CompletableFuture<>();

        try (FileChannel sink = FileChannel.open(
                path, StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            EmbeddedChannel channel = new EmbeddedChannel(
                new TlsFileSinkHandler(sink, result));
            try {
                assertNull(channel.readOutbound());
                fakeSuccessfulHandshake(channel);

                HttpResponse headers = new DefaultHttpResponse(
                    HttpVersion.HTTP_1_1, HttpResponseStatus.OK);
                HttpUtil.setContentLength(headers, 6);

                channel.writeInbound(headers);
                channel.writeInbound(new DefaultHttpContent(
                    Unpooled.copiedBuffer(
                        "ABC", StandardCharsets.UTF_8)));

                assertFalse(result.isDone());

                channel.writeInbound(new DefaultLastHttpContent(
                    Unpooled.copiedBuffer(
                        "DEF", StandardCharsets.UTF_8)));

                assertEquals(6L, result.join());
            } finally {
                channel.finishAndReleaseAll();
            }
        }

        try {
            assertArrayEquals(
                "ABCDEF".getBytes(StandardCharsets.UTF_8),
                Files.readAllBytes(path));
        } finally {
            Files.deleteIfExists(path);
        }
    }

    @Test
    void truncatedBodyFailsInsteadOfReportingSuccess()
            throws Exception {
        Path path = Files.createTempFile("netty-received", ".bin");
        CompletableFuture<Long> result = new CompletableFuture<>();

        try (FileChannel sink = FileChannel.open(
                path, StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            EmbeddedChannel channel = new EmbeddedChannel(
                new TlsFileSinkHandler(sink, result));
            try {
                fakeSuccessfulHandshake(channel);

                HttpResponse headers = new DefaultHttpResponse(
                    HttpVersion.HTTP_1_1, HttpResponseStatus.OK);
                HttpUtil.setContentLength(headers, 7);

                channel.writeInbound(headers);
                channel.writeInbound(new DefaultLastHttpContent(
                    Unpooled.copiedBuffer(
                        "ABCDEF", StandardCharsets.UTF_8)));

                assertTrue(result.isCompletedExceptionally());
                assertThrows(CompletionException.class,
                    result::join);
            } finally {
                channel.finishAndReleaseAll();
            }
        } finally {
            Files.deleteIfExists(path);
        }
    }

    @Test
    void hugeContentLengthIsRejectedBeforeDownload()
            throws Exception {
        Path path = Files.createTempFile("netty-received", ".bin");
        CompletableFuture<Long> result = new CompletableFuture<>();

        try (FileChannel sink = FileChannel.open(
                path, StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            EmbeddedChannel channel = new EmbeddedChannel(
                new TlsFileSinkHandler(sink, result));
            try {
                fakeSuccessfulHandshake(channel);

                HttpResponse headers = new DefaultHttpResponse(
                    HttpVersion.HTTP_1_1, HttpResponseStatus.OK);
                HttpUtil.setContentLength(headers,
                    512L * 1024 * 1024 + 1);

                channel.writeInbound(headers);
                assertTrue(result.isCompletedExceptionally());
            } finally {
                channel.finishAndReleaseAll();
            }
        } finally {
            Files.deleteIfExists(path);
        }
    }
}
~~~

These tests prove the client checks `Content-Length` and refuses to complete on truncated bodies. They **do not simulate real TLS sockets**, measure network backpressure, or prove `fsync` durability across every OS/filesystem.

### 14.4. Intentional Handshake Failure Test

An additional test can fire:

~~~java
channel.pipeline().fireUserEventTriggered(
    new SslHandshakeCompletionEvent(
        new javax.net.ssl.SSLHandshakeException(
            "untrusted certificate")));
~~~

Then assert the Future fails and **zero outbound HTTP `GET` is emitted**. This verifies the business readiness gate; real certificate chain/SAN verification must be tested with real TLS engines and certificates.

### 14.5. Observing `ByteBuf` Ownership in Tests

Each inbound `DefaultHttpContent` passed by the test into the handler is auto-released. Each outbound `ByteBuf` read from `EmbeddedChannel.readOutbound()` belongs to the test and must be released. Call `finishAndReleaseAll()` to clean remaining messages, and enable Netty's leak detector in dev/CI to catch error-path leaks.

## 15. How TLS Impacts Performance Across Dimensions

TLS adds work compared to plaintext TCP:

1. Handshake: key exchange, certificate verification, and cryptographic setup;
2. Data path: encrypt/decrypt, authentication tags, and record assembly;
3. Buffering: plaintext/ciphertext buffers, queueing, and memory copies;
4. Scheduling: extra callbacks and processing inside `SslHandler`;
5. Connection lifecycle: TLS shutdown, alerts, and timeout paths;
6. Concurrent connections: multiple TLS engines consuming CPU and native memory.

Never claim **"TLS is always X% slower."** Overhead depends on message/file sizes, TLS 1.2/1.3, cipher suites, providers, CPU instructions, NIC/network bandwidth, OS, page cache, concurrency, and connection reuse.

### 15.1. Small Files: Handshakes Can Dominate Latency

If requests download a few hundred bytes over a new TCP/TLS connection per request, handshake RTT and certificate processing can dominate end-to-end latency.

For many small requests, reusing TLS connections (HTTP/1.1 keep-alive, HTTP/2 multiplexing where protocol fits) and session resumption often matter far more than tuning 4 KiB vs. 16 KiB chunks.

The demo server intentionally closes after each download to clarify lifecycle; it is **not** the recommended performance pattern for many small files.

### 15.2. Large Files: Crypto CPU, I/O, and Network Can Dominate

For large files, handshake cost amortizes across many bytes; throughput may be bottlenecked by:

- Disk/page-cache read bandwidth;
- TLS encryption CPU / crypto hardware acceleration;
- Network link, RTT, congestion, and packet loss;
- Client decryption CPU;
- Client disk write bandwidth;
- Application backpressure and concurrent chunk count.

If the link is 100 Mbps while CPU encrypts at several Gbps, swapping TLS providers may yield no visible throughput gain. Conversely, on 10/25/100 Gbps NICs, ciphers and CPU affinity can become the bottleneck.

### 15.3. TLS 1.2 vs. TLS 1.3

TLS 1.3 changes the handshake/key schedule, cipher suites, and record layout compared to TLS 1.2. Actual speed still depends on certificate chains, resumption, providers, and hardware.

Never downgrade TLS versions or enable weak ciphers to "optimize throughput." Use only versions and suites permitted by security policy and supported by both endpoints, and measure under that configuration.

### 15.4. AES-GCM, ChaCha20-Poly1305, and Hardware

AES-GCM benefits from AES-NI or equivalent hardware instructions; ChaCha20-Poly1305 can perform better on CPUs lacking AES acceleration. No single cipher is fastest on every machine.

Start with strong security defaults, then measure CPU cycles/byte and throughput on real target hardware. Cipher-list changes require checking compatibility, TLS versions, and security review.

### 15.5. JDK `SSLEngine` vs. Native/OpenSSL Provider

Netty offers providers such as JDK and native providers depending on dependencies and runtime. Each has distinct profiles for handshakes, memory allocation, and cipher acceleration.

To compare fairly:

- Keep TLS version, cipher, certificate, and trust policy identical;
- Keep file, chunk size, concurrency, and byte count identical;
- Match process warm-up, GC flags, and page-cache state;
- Never disable hostname verification on one side to go faster;
- Confirm the native provider is actually active, not merely on the classpath;
- Monitor CPU, native memory, handshake errors, and thread scheduling.

**Never assert a native provider is automatically faster than JDK.**

## 16. Designing Fair Benchmarks to Measure TLS Impact

A trustworthy benchmark isolates variables and sets baselines:

| Experiment | Purpose |
|---|---|
| A. Plaintext TCP + file streaming | Unencrypted baseline without zero-copy |
| B. Plaintext TCP + `FileRegion` (if supported) | Estimates `sendfile`/zero-copy benefit |
| C. TLS/JDK + `ChunkedNioFile` | Standard encrypted path from this lesson |
| D. Alternate supported TLS provider | Compares TLS implementations |
| E. TLS + keep-alive multi-downloads | Isolates handshake/connection-churn cost |
| F. TLS + multiple clients / slow consumers | Checks peak memory, fairness, and backpressure |

**Comparing C against B alone unfairly attributes all differences to crypto**, because B also changes the zero-copy data path. Compare A↔C to isolate TLS overhead on an equivalent streaming path, and B↔A to isolate `FileRegion` gains without TLS.

### 16.1. Suggested Workload Matrix

| Axis | Test Levels |
|---|---|
| File size | 4 KiB, 64 KiB, 1 MiB, 64 MiB, 512 MiB |
| Chunk size | 4 KiB, 16 KiB, 32 KiB, 64 KiB |
| Concurrency | 1, 10, 100, 500 (resource-permitting) |
| Network | Loopback, LAN, WAN with simulated RTT/loss |
| Storage | Hot page cache, cold reads, remote storage |
| TLS | TLS 1.2, TLS 1.3; policy-allowed cipher suites |
| Client behavior | Fast reader, rate-limited reader, abrupt disconnect |
| Connection reuse | One file/connection, many files/connection |
| Executor setup | File worker count and queue/admission budgets |

You do not need every Cartesian combination without dedicated lab capacity; pick a minimal matrix targeting the suspected bottleneck while holding other variables steady.

### 16.2. Metrics to Record

- **Throughput goodput:** **completed HTTP body bytes**/sec, not just encrypted TCP bytes;
- **p50/p95/p99 latency:** separate download completion time from handshake latency;
- **CPU:** server/client %, user/system time, TLS thread utilization;
- **Allocations/GC:** bytes allocated/operation, GC pauses, heap;
- **Direct/native memory:** Netty allocators, RSS, native TLS buffers;
- **File I/O:** read latency, page-cache hits, disk throughput;
- **Network:** retransmits, RTT, congestion, socket send buffer;
- **Backpressure:** `isWritable()==false` duration, pending bytes, executor queue depth;
- **Failures:** TLS handshake failures, timeouts, resets, incomplete bodies, leak warnings;
- **Resource lifetime:** file descriptors/`ChunkedInput` remaining open after disconnects.

Average throughput alone means little if p99 latency and direct memory grow unboundedly.

### 16.3. Simple Formulas for Interpreting Metrics

~~~text
HTTP goodput (MiB/s)
  = total completed HTTP body bytes
    / elapsed seconds
    / (1024 * 1024)

Mean completed download time
  = sum end-to-end completed durations / completed downloads

Handshake failure ratio
  = failed TLS handshakes / attempted handshakes

Approximate application buffer budget
  >= concurrent downloads × max outstanding plaintext bytes
     + pending ciphertext/TLS/HTTP/queue overhead
~~~

Note that concurrent downloads can hold more buffers than `CHUNK_BYTES` due to queues, writes, SSL internals, or read-ahead. Never treat that formula as a hard quota; measure real memory.

### 16.4. Common Benchmark Biases

- Testing over loopback and extrapolating directly to WAN;
- Measuring page-cache reads and calling it disk throughput;
- Measuring only server `writeAndFlush` futures without waiting for client reception;
- Skipping byte-count or hash verification on received files;
- Failing to warm up JVM/JIT or TLS providers;
- Comparing mismatched certificates, trust stores, or ciphers;
- Omitting handshake time—or measuring only handshake time;
- Mixing failed/timed-out runs into successful samples;
- Inflating throughput with unbounded queues until OOM occurs shortly after;
- Running noisy neighbors consuming CPU/disk on the same host;
- Testing compressible/cached payloads and generalizing to all workloads.

### 16.5. Reliable Optimization Sequence

1. Verify **correctness and security**: certs, hostname, byte length, hash, zero leaks;
2. Measure baseline and locate the bottleneck (CPU/disk/network/queue);
3. Verify streaming instead of `readAllBytes`;
4. Pick chunk size via controlled benchmarks;
5. Reduce tiny flushes and cap outstanding writes;
6. Offload disk I/O if it blocks the EventLoop;
7. Apply pooling and sensible quotas;
8. Only then evaluate controlled provider/cipher/hardware tuning;
9. Re-measure under concurrency, slow consumers, and fault injection;
10. Archive results tagged with Netty/JDK/OS versions and configs to avoid invalid comparisons.

## 17. Real HTTPS Testing Over Loopback

Tests in section 14 **do not verify the TLS handshake**. To verify encryption and identity, run the real Java server and client with lab cert/key pairs and a CA matching the SAN. Never disable TLS certificate validation.

### 17.1. Creating Lab CA and Server Certificate

OpenSSL commands below are strictly for **development machines**, generating short-lived test credentials. Never commit private keys to repositories or use them in production.

~~~bash
# Isolated lab CA for testing only.
openssl req -x509 -newkey rsa:2048 -sha256 -days 2 -nodes \
  -keyout lab-ca-key.pem -out lab-ca.pem \
  -subj "/CN=Netty File Lab CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"

# Server key + CSR.
openssl req -new -newkey rsa:2048 -nodes \
  -keyout server-key.pem -out server.csr \
  -subj "/CN=localhost"

# Server leaf certificate extensions.
printf '%s\n' \
  'basicConstraints=CA:FALSE' \
  'subjectAltName=DNS:localhost' \
  'extendedKeyUsage=serverAuth' \
  'keyUsage=digitalSignature,keyEncipherment' \
  > server.ext

openssl x509 -req -in server.csr \
  -CA lab-ca.pem -CAkey lab-ca-key.pem -CAcreateserial \
  -out server-cert.pem -days 2 -sha256 -extfile server.ext
~~~

The certificate contains `DNS:localhost`, so the client verifies `localhost`. `server-key.pem` is secret and readable only by the server; `lab-ca-key.pem` is the CA private key and must stay strictly protected. Adapt paths, permissions, and tool flags for other containers/OSes.

### 17.2. Running Server and Client

After compiling the Java example classes with matching Netty/JUnit dependencies:

~~~text
Server main arguments:
  server-cert.pem server-key.pem /path/to/sample.bin

Client main arguments:
  lab-ca.pem /path/to/downloaded.bin
~~~

The server binds `127.0.0.1:9443`. The client connects to the same IP yet verifies `localhost` via SAN and trusts `lab-ca.pem`.

### 17.3. Verifying Certificate and File Body with `curl`

~~~bash
curl --fail --show-error --verbose \
  --cacert lab-ca.pem \
  --resolve localhost:9443:127.0.0.1 \
  -o downloaded.bin \
  https://localhost:9443/download
~~~

`--resolve` routes TCP to IPv4 loopback while URL/hostname verification remains `localhost`. Never add `--insecure` to mask certificate errors. Real HTTPS must trust the proper chain and hostname.

### 17.4. Checking Hash and Byte Count

~~~bash
sha256sum sample.bin downloaded.bin
wc -c sample.bin downloaded.bin
~~~

On Windows PowerShell, use `Get-FileHash` and `(Get-Item ...).Length` equivalently. Matching length is necessary yet insufficient; hashes verify identical file contents in the lab.

### 17.5. Negative Test: Hostname Mismatch

If the certificate contains **only** SAN `DNS:localhost`, requesting `https://127.0.0.1:9443/download` with strict IP verification must fail because `IP:127.0.0.1` SAN is absent (unless issued differently). This is a valuable security test, not a bug to work around with accept-all trust.

### 17.6. Fault Injection

Use test connections (never production) to test:

- Disconnecting the client mid-download;
- Rate-limiting the client, e.g., to tens of KiB/s;
- Testing 0-byte files, multi-MiB files, and unreadable-permission files;
- Testing untrusted CA, expired certificate, wrong hostname;
- Testing handshake timeouts and clients connecting without completing TLS;
- Opening many concurrent connections to measure open FDs and direct memory;
- Mutating a file mid-transfer to verify application policy;
- Confirming active downloads/file handles clean up on connection close.

No single test proves TLS security or backpressure completely; combine unit, integration, load tests, and operational metrics.

## 18. Lifecycle: Completion, Failure, Cancellation, and TLS Shutdown

File transfer has **three distinct completion concepts**:

| Completion | Event | What Can Be Concluded? |
|---|---|---|
| Producer finished reading input | `ChunkedInput.isEndOfInput` / producer state | No more data chunks remain from source |
| Netty outbound Future succeeds | `ChannelFuture` finishes successfully | Local pipeline/transport write succeeded per contract |
| Client received, verified, and persisted | Client `LastHttpContent` + length/hash/fsync/app ACK | File arrived per conditions verified by application |

Outbound write Future success alone never lets the server claim the client verified hashes or persisted durably.

### 18.1. Lifecycle State Diagram

~~~mermaid
stateDiagram-v2
    [*] --> CONNECTING
    CONNECTING --> TLS_HANDSHAKE: TCP active
    TLS_HANDSHAKE --> REQUEST: TLS verified
    TLS_HANDSHAKE --> FAILED: timeout, bad cert, alert
    REQUEST --> PREPARING: authenticated GET
    PREPARING --> STREAMING: file open, size checked
    PREPARING --> FAILED: file missing or error
    STREAMING --> COMPLETE: last chunk write completed
    STREAMING --> FAILED: disconnect / timeout / IO error
    COMPLETE --> CLOSING: response complete
    FAILED --> CLOSING: cancel and cleanup
    CLOSING --> CLOSED: TLS/transport close
    CLOSED --> [*]
~~~

### 18.2. When a Client Closes Mid-File

- Netty may report write failure and `channelInactive`;
- `ChunkedWriteHandler` must clean up retained `ChunkedInput`;
- Custom readers/tasks must stop and close files immediately on cancellation;
- Pending `ByteBuf` references must release per ownership;
- Metrics record the reason and bytes processed;
- Never retry infinitely on the server simply because a client disconnected.

### 18.3. `close_notify` and Close Ordering

TLS defines the `close_notify` shutdown alert with its own provider/lifecycle behavior; never confuse HTTP `Connection: close` with TLS close notification. Netty's `SslHandler` coordinates TLS shutdown on Channel close per contract and configured close timeouts, yet applications must ensure outbound data flushes before initiating normal close.

On protocol failures, attacks, resets, or hard deadlines, connections may abort without completing the close handshake. Never treat every EOF lacking `close_notify` as proof of attack; classify failures by policy and real observations.

### 18.4. Closing One Download Must Not Shut Down the Server

`ctx.close()` inside a file handler closes **the child TCP/TLS Channel**, not the listening Channel. Never call `boss.shutdownGracefully()` from a handler simply because one client stopped downloading.

During full server shutdown, stop accepting, drain active downloads up to a deadline, close remaining children, and shut down `EventLoopGroup`s, file executors, and TLS contexts according to lifecycle.

## 19. Security and Resource Controls Beyond TLS

TLS encrypts the wire yet does not authorize clients to fetch arbitrary files.

### 19.1. File Authentication and Authorization

If an endpoint accepts file paths or names from requests:

- Normalize/canonicalize paths and confine them to an approved root;
- Block `../` path traversal, symlink escapes, and time-of-check/time-of-use races;
- Verify user/tenant permission for **the specific file**;
- Check file type/size/ownership and `Content-Disposition`;
- Never leak internal filesystem paths in HTTP error responses;
- Audit with data minimization.

This lesson uses a **fixed published file** to avoid turning a TLS lesson into an insecure arbitrary-file server.

### 19.2. Never Disable TLS Trust/Identity to Benchmark Faster

Never use accept-all validators or `InsecureTrustManagerFactory` to bypass CA/SAN failures. Protect private keys, restrict file permissions, rotate certs on schedule, and enforce certificate chains.

TLS handshake success authenticates the transport endpoint per policy, not business permissions. Enforce API authorization separately after TLS.

### 19.3. Rate Limits and Concurrent File Downloads

Each download holds a file handle, TLS state, outbound buffers, worker tasks, and network bandwidth. Servers can overload even when every file is under 512 MiB.

Useful quotas:

- Per-principal concurrent downloads;
- Per-IP connection/handshake rate (accounting for shared NATs);
- Global open file handles / worker tasks;
- Max bytes/sec per user/tenant where needed;
- Max total outstanding plaintext/ciphertext bytes;
- Request, response, handshake, and idle deadlines;
- Max input request size and file size.

### 19.4. Compression and Sensitive Data

Never blindly stack extra compression onto already-compressed payloads, and avoid reflecting secrets alongside attacker-controlled plaintext in compression contexts where ciphertext size leaks information. For compressible public files, weigh CPU/network trade-offs against security policy.

TLS encryption does not compress files; JPEG/ZIP/MP4 assets rarely benefit from extra gzip anyway.

## 20. Common Troubleshooting Table

| Symptom | Likely Cause | Investigation Step |
|---|---|---|
| `DefaultFileRegion` works in plaintext yet fails under TLS | Outbound type incompatible with `SslHandler` | Switch to `ChunkedInput`/`ByteBuf` chunks |
| CPU spikes after enabling TLS | Handshake/crypto/record overhead | Profile TLS provider/ciphers, reuse, record/chunk sizing |
| Low throughput despite low CPU | Disk/network/flow control/backpressure | Check disk wait, TCP retransmits, queues/writability |
| Direct memory grows after canceled downloads | Unreleased chunks/`ByteBuf` | Check RefCnt, `ChunkedInput` cleanup, leak detector |
| Open file descriptors climb steadily | `FileChannel` left unclosed on failures | Audit close paths on canceled transfers |
| EventLoop stutters during downloads | Synchronous `FileChannel` read on EventLoop | Offload reader/`ChunkedWriteHandler` |
| 16 KiB chunks still emit many TLS records | Record packing/provider/flush behavior | Profile records; drop 1 chunk = 1 record assumption |
| Client saves wrong file size | Wrong HTTP `Content-Length` or premature close | Compare decoded bytes/length, reject incomplete |
| SSL handshake succeeds yet download fails | App framing/disk/quota/cancellation | Separate TLS errors from HTTP/file errors |
| Client hits certificate hostname mismatch | SAN misses expected host | Fix certificate/hostname; never disable verification |
| Transfer Future succeeds yet hash mismatches | File mutated or wrong source version | Use immutable snapshots and hash checks |
| `isWritable()==false` persists long | Slow consumer or full outbound queue | Bound writes and add progress timeouts |
| Concurrent downloads spike RAM | Too many active chunks/sessions | Global/per-Channel admission and memory budgets |
| HTTP `200` followed by `500` mid-stream | Broken error handling after partial body | Close/fail transfer instead of stacking responses |
| Connection drops immediately after file | Demo server sends `Connection: close` | Keep separate from TLS; add keep-alive later |
| Client never sends HTTP `GET` | Sent before TLS ready or handshake failed | Observe `SslHandshakeCompletionEvent` |
| Native provider numbers fluctuate wildly | Different cipher/JDK/native/CPU/GC conditions | Standardize benchmark matrix |

### 20.1. Ordered Diagnostic Steps

1. **Verify exact file:** fixed URI, size, and SHA-256 before/after.
2. **TLS:** certificate chain, hostname, negotiated version/cipher, handshake time.
3. **HTTP:** status 200, `Content-Length` bytes, clean end-of-response.
4. **Netty pipeline:** `ChunkedWriteHandler` positioned properly, no `FileRegion` sent through `SslHandler`.
5. **Threading:** are file reads blocking the EventLoop?
6. **Memory:** plaintext/ciphertext buffers, pending outbound, direct/native memory.
7. **Backpressure:** writability, queues, slow consumers, and timeouts.
8. **System:** disk I/O, page cache, NIC utilization, RTT/loss/retransmits.
9. **Lifecycle:** `FileChannel`/`ChunkedInput`/`ByteBuf` closed/released on success, cancel, and error?
10. **Benchmarks:** were comparison conditions held constant, and do metrics reflect client-completed files?

## 21. Practice Exercises

### Exercise 1 — Trace the Data Path

Compare `DefaultFileRegion` on plaintext TCP against `ChunkedNioFile` → `SslHandler` → TCP. Why does TLS encryption defeat standard zero-copy?

### Exercise 2 — Application vs. TLS Boundaries

A file reader writes 32 KiB per read. The TLS provider can emit multiple records and TCP can split bytes arbitrarily. What must the client use to detect full file completion, and why not `channelRead` counts?

### Exercise 3 — Chunk Sizing

Compute chunk counts for a 64 MiB file at 4 KiB, 16 KiB, and 64 KiB. Predict memory/CPU/latency effects and design a benchmark to test the hypothesis instead of guessing.

### Exercise 4 — Backpressure

Server reads disk at 500 MiB/s; client drains at 100 KiB/s. Sketch a producer state machine (`ACTIVE`/`PAUSED`/`CANCELED`) using `isWritable`, bounded buffers, and deadlines. Why do watermarks not block writes automatically?

### Exercise 5 — File I/O on the EventLoop

Read a file from a network-mounted filesystem with `ChunkedNioFile`. Compare EventLoop latency when the chunked handler runs on the EventLoop versus a bounded file executor. Why does offloading not make all file APIs asynchronous?

### Exercise 6 — HTTP Body vs. TLS Overhead

A file is 10,000 bytes long; TLS records add overhead. What should HTTP `Content-Length` be? If set erroneously to ciphertext length, how does the client parse body termination?

### Exercise 7 — RefCnt and Cleanup

Write a custom `ChunkedInput` and simulate client disconnects mid-transfer. Write a test asserting `close()` runs, `FileChannel` closes, and `ByteBuf`s release exactly once.

### Exercise 8 — Streaming Download Client

Implement `TlsFileSinkHandler` without `HttpObjectAggregator`, streaming `HttpContent` chunks to `FileChannel`. Verify `LastHttpContent` and byte count matching `Content-Length` before completing the Future.

### Exercise 9 — TLS Hostname Verification

Create a cert with SAN `DNS:localhost`; connect the client to `127.0.0.1` while verifying `localhost`. Change expected host to a name absent from SAN and prove the handshake fails.

### Exercise 10 — Fair Benchmarking

Design an A/B/C test: plaintext `ChunkedNioFile`, plaintext `FileRegion`, and TLS `ChunkedNioFile` with identical file, host, and concurrency. Explain why comparing plaintext `FileRegion` directly to TLS chunked fails to isolate crypto cost.

### Exercise 11 — Slow-Consumer Clients

Throttle download speed and issue concurrent requests. Record pending outbound bytes, direct memory, open file handles, and EventLoop lag. Define pass criteria ensuring resources stabilize after disconnects.

### Exercise 12 — Partial Files

Simulate a server drop after sending 60% of the body; the client must fail the Future even though a non-empty file sits on disk. Propose writing to a temp path, checking hash/length, and atomically renaming upon completion.

### Exercise 13 — TLS Sessions and Small Files

Compare downloading 100 × 4 KiB files across 100 fresh TLS connections versus one persistent connection under a fitting application protocol. Separate handshake overhead, throughput, and server memory footprint.

### Exercise 14 — Production Design Review

Design a TLS file service with authentication, path sandboxing, immutable file versions, max connections/downloads, range requests, slow-client timeouts, CA/SAN checks, and observability. Highlight every gap the lesson demo omits.

## 22. Pre-Deployment Checklist

- [ ] Distinguish file chunks, TLS records, TCP read chunks, and HTTP body framing.
- [ ] Never assume each application write maps to one TLS record.
- [ ] Never pass `DefaultFileRegion` through `SslHandler` as default zero-copy TLS.
- [ ] Use kTLS/native offload only when verified supported end-to-end.
- [ ] Use `ChunkedNioFile`/`ChunkedFile` with `ChunkedWriteHandler` and benchmarked chunk sizes.
- [ ] Never load whole large files into a `byte[]` or `FullHttpResponse`.
- [ ] Place `SslHandler` before plaintext HTTP/application codecs in the pipeline.
- [ ] Treat TLS identity as verified only after proper handshake and hostname checks.
- [ ] Use proper client CA/trust policies; never disable certificate validation.
- [ ] Set `Content-Length` to plaintext HTTP body bytes without TLS overhead.
- [ ] Never combine conflicting `Content-Length` and `Transfer-Encoding` headers.
- [ ] Validate file size/quotas before streaming; enforce path security and authorization.
- [ ] Serve immutable published files or versioned snapshots.
- [ ] Offload blocking file reads/writes off network EventLoops.
- [ ] Enforce genuine inbound and outbound backpressure beyond just an executor group.
- [ ] Cap per-Channel pending bytes, max downloads, and global memory/FD limits.
- [ ] Ensure producers stop enqueueing unboundedly when a Channel becomes non-writable.
- [ ] Enforce TLS handshake deadlines, total download deadlines, and slow-client timeouts.
- [ ] Never append HTTP `500` mid-stream after sending `200` headers.
- [ ] Keep `ByteBuf` ownership, `ChunkedInput.close()`, and `FileChannel.close()` clean on all error paths.
- [ ] Never treat local write Future success as remote persistence ACK.
- [ ] Client verifies `Content-Length`, `LastHttpContent`, and checksum/signature when needed.
- [ ] Never treat `channelInactive` as proof a file completed.
- [ ] Benchmark with identical ciphers, TLS providers, and trust policies without skipping verification.
- [ ] Measure goodput, handshake time, p95/p99, CPU, direct memory, GC, disk, network, and queues.
- [ ] Compare plaintext streaming, plaintext `FileRegion`, and TLS streaming to isolate variables.
- [ ] Test empty, missing, oversized, truncated, canceled, and partial-download paths.
- [ ] Run real TLS socket integration tests with SAN/CA rather than relying solely on synthetic `EmbeddedChannel` events.
- [ ] Run concurrent load and slow-consumer tests verifying resource cleanup post-disconnect.
- [ ] Protect private keys and logs; keep payloads and credentials out of metric labels.

**Conclusion:** TLS changes file transfer mechanics in Netty: ciphertext must be produced by `SslHandler`, so plaintext TCP's `DefaultFileRegion`/`sendfile` zero-copy path **is not the default TLS path**. Streaming files over TLS normally requires bounded chunked reads flowing through `ChunkedWriteHandler` and encrypting into TLS records, introducing CPU, allocations, direct/native buffers, and strict backpressure needs. A sound system not only delivers complete bytes, but also validates certificates and hostnames, preserves exact HTTP `Content-Length`, cleans up `ByteBuf`/`FileChannel` on every error path, keeps blocking I/O off the EventLoop, and measures goodput, tail latency, CPU, and memory under real load before optimizing.

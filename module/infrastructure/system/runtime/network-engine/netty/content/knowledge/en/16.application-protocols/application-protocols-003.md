# Bounding Sizes Before Allocating Memory from Input Data

> **Chapter: Application Protocols**  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients and servers with Netty, understanding `EventLoop`, `ChannelPipeline`, handlers, codecs, and TCP/UDP transports; practicing `ByteBuf` management, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding EventLoop blocking.  
> This lesson guides designing bounded parsers/decoders: **never trust peer-supplied lengths, counts, or sizes; validate before allocating, copying, decompressing, or enqueueing data**. The focus is on preventing oversized allocations, integer overflow, prolonged memory retention, and overload when multiple connections send untrusted data.

## 1. Why is input size a security boundary?

Many network protocols transmit payload size inside a header:

~~~text
[4-byte length][payload]
~~~

For example, a client sends a header declaring a 32-byte payload:

~~~text
00 00 00 20  [32-byte payload...]
~~~

The server reads the length field and prepares memory to hold the payload. If the server trusts any value sent by the client, a peer can send a header claiming gigabytes of data without sending the payload:

~~~text
00 00 00 00 7F FF FF FF
└──── length = 2,147,483,647 bytes ────┘
~~~

If the code immediately executes:

~~~java
int length = in.readInt();
byte[] payload = new byte[length];
~~~

it can throw `OutOfMemoryError`, create severe GC pressure, or prevent the process from serving other connections. With direct buffers, the result can be native memory pressure and `OutOfMemoryError: Direct buffer memory`.

**Foundational rule:**

> Peer-supplied data is untrusted data. Type, range, total calculations, and memory budgets must be verified **before** allocating based on that data.

Size limits are not just a performance optimization. They are an essential part of protocol design and DoS defense.

## 2. Size-related fields that must be controlled

Length prefixes are not the only fields that can trigger large allocations. Any field that drives memory, loops, object counts, or processing time needs limits.

| Input field | Example | Risk |
|---|---|---|
| Payload length | `payloadLength=500000000` | Very large array/ByteBuf allocation |
| Total frame length | Header + payload + extension | Arithmetic overflow when adding or wrong max calculation |
| Item count | `recordCount=100000000` | Creating millions of objects or long loops |
| Item length | Each record has its own length | Sum of items exceeds budget |
| String length | UTF-8 byte count | Confusing character count with byte count |
| Compressed length | Size of compressed data | Oversized compressed receive buffer |
| Uncompressed length | Declared post-decompression size | Decompression bomb |
| Chunk count | Number of fragments in a message | Allocating many buffers/entries |
| Metadata length | Extended headers, attributes | Unbounded auxiliary allocations |
| Nested length | Length of fields inside payload | Exceeding total budget even if each field is small |

Even a frame capped at 1 MiB can exhaust server resources if it declares hundreds of thousands of elements or contains compressed data that expands to gigabytes. You must validate **every level** of the structure.

## 3. Safe processing order: parse, validate, then allocate

For length-prefixed framing, the safe sequence is:

1. Check that enough header bytes have arrived.
2. Read the length into a numeric type that accurately represents its range (e.g., `long` for unsigned 32-bit).
3. Validate against negative/zero values per protocol, the maximum limit, and business limits.
4. Compute total size using overflow-safe arithmetic.
5. Consume the frame only once sufficient payload bytes have arrived.
6. Only after validation should you allocate, copy, decompress, or create objects from counts.
7. Ensure buffers and leases are released if parsing fails or tasks are rejected or canceled.
8. Enforce limits on pending bytes per Channel and server-wide.

~~~mermaid
flowchart TD
    A["Receive bytes from peer"] --> B{"Enough header bytes?"}
    B -->|No| C["Keep cumulation, wait for more"]
    B -->|Yes| D["Read length into appropriate type"]
    D --> E{"Length valid and <= max?"}
    E -->|No| F["Reject frame / close Channel"]
    E -->|Yes| G["Compute total size safely"]
    G --> H{"Enough memory budget?"}
    H -->|No| I["Backpressure or reject"]
    H -->|Yes| J{"Full payload received?"}
    J -->|No| K["Wait for more; do not allocate by length"]
    J -->|Yes| L["Consume frame / controlled allocation"]
    L --> M["Hand off and release per ownership"]
~~~

**Never invert this order** to allocate first and compare lengths afterward. Checking after allocation is already too late to stop DoS.

## 4. Reading length with the right type: unsigned, signed, and byte order

Suppose the protocol defines the length field as **unsigned 32-bit big-endian**, covering 0 through 4,294,967,295.

### 4.1. Avoid readInt when an unsigned range is needed

~~~java
int length = in.readInt();
~~~

`readInt()` returns a signed `int`. Unsigned values from 2,147,483,648 upward appear negative. If the code only checks `length > MAX`, negative values slip past the check.

Use:

~~~java
long length = in.readUnsignedInt();
~~~

`readUnsignedInt()` returns a `long`, preserving the unsigned 32-bit range. Validate application limits next; cast to `int` only after proving the value falls within the non-negative `int` range.

~~~java
long declared = in.readUnsignedInt();

if (declared < 1 || declared > MAX_PAYLOAD_BYTES) {
    throw new CorruptedFrameException("Invalid payload length");
}

int safeLength = (int) declared; // Safe after validation.
~~~

### 4.2. Byte order is part of the protocol

Big-endian length 5:

~~~text
00 00 00 05
~~~

Little-endian length 5:

~~~text
05 00 00 00
~~~

Netty defaults to big-endian for standard integer methods such as `readInt()`/`readUnsignedInt()`. If the protocol uses little-endian, read with the matching little-endian API and configure the framing decoder with the same byte order. Never change charsets to work around byte-order bugs.

### 4.3. Length is byte count, not character count

If the payload is UTF-8, the byte count can exceed `String.length()`. Headers must count the exact unit defined by the protocol. For binary protocols, length is typically payload byte count; state this explicitly in the specification.

## 5. Integer overflow: checks that look right but fail

An arithmetic expression can overflow before being compared:

~~~java
int total = HEADER_BYTES + payloadLength;
if (total > MAX_FRAME_BYTES) {
    reject();
}
~~~

If `payloadLength` is very large, `int` addition can overflow to a negative or small positive number, bypassing the check.

### 5.1. Compute using long first

~~~java
long totalLength = (long) HEADER_BYTES + payloadLength;

if (totalLength > MAX_FRAME_BYTES) {
    reject();
}
~~~

For unsigned 32-bit values, adding the header in `long` is safe. More generally, use `Math.addExact` so overflowing additions are caught:

~~~java
long total;
try {
    total = Math.addExact(headerLength, payloadLength);
} catch (ArithmeticException overflow) {
    throw new CorruptedFrameException("Frame length overflow", overflow);
}
~~~

### 5.2. Multiplying count by item size must also be safe

Wrong:

~~~java
int allocation = recordCount * RECORD_BYTES;
byte[] records = new byte[allocation];
~~~

Safer:

~~~java
long allocation;
try {
    allocation = Math.multiplyExact(
        (long) recordCount,
        (long) RECORD_BYTES
    );
} catch (ArithmeticException overflow) {
    throw new CorruptedFrameException("Record size overflow", overflow);
}

if (recordCount < 0
        || recordCount > MAX_RECORDS
        || allocation > MAX_RECORD_BYTES) {
    throw new CorruptedFrameException("Too many records");
}

int safeAllocation = Math.toIntExact(allocation);
~~~

Check both `count` and total bytes **before** creating an array, list capacity, or ByteBuf. Using `long` only prevents overflow during arithmetic; it does not impose a sensible resource cap by itself.

### 5.3. Auditing all input-dependent calculations

Calculations to review:

- `headerBytes + payloadLength`;
- `itemCount * itemSize`;
- `offset + fieldLength`;
- `compressedLength + trailerLength`;
- `currentQueuedBytes + newFrameBytes`;
- `fragmentCount * perFragmentOverhead`.

For cumulative quotas, avoid checks like `used + requested <= limit` if addition could overflow. Instead write:

~~~java
if (requested < 0 || requested > limit - used) {
    reject();
}
~~~

This condition assumes `0 <= used <= limit` is maintained; the quota counter invariant must be preserved.

## 6. Custom ByteToMessageDecoder example: validate before taking a frame

Example protocol:

~~~text
[4-byte unsigned length, big-endian][payload]

- Length counts payload bytes, excluding the header.
- Allowed range: 1..1 MiB.
- Length = 0 is invalid.
- Never allocate a buffer based on the declared length.
~~~

The decoder reads the header only when available, checks length before casting, waits for the full payload, and emits a retained slice:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.TooLongFrameException;

import java.util.List;

public final class BoundedPayloadDecoder extends ByteToMessageDecoder {
    private static final int HEADER_BYTES = 4;

    private final long maxPayloadBytes;

    public BoundedPayloadDecoder(long maxPayloadBytes) {
        if (maxPayloadBytes < 1
                || maxPayloadBytes > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid maxPayloadBytes");
        }
        this.maxPayloadBytes = maxPayloadBytes;
    }

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        // Header incomplete: do not read and do not allocate by length.
        if (in.readableBytes() < HEADER_BYTES) {
            return;
        }

        in.markReaderIndex();
        long payloadLength = in.readUnsignedInt();

        // Check before casting, allocating, copying, or decompressing.
        if (payloadLength == 0) {
            throw new CorruptedFrameException(
                "Empty payload is not allowed"
            );
        }

        if (payloadLength > maxPayloadBytes) {
            throw new TooLongFrameException(
                "Payload length " + payloadLength
                    + " exceeds limit " + maxPayloadBytes
            );
        }

        long totalFrameLength = HEADER_BYTES + payloadLength;
        if (totalFrameLength > HEADER_BYTES + maxPayloadBytes) {
            throw new CorruptedFrameException("Frame size overflow");
        }

        // Header is valid, but payload is incomplete: rewind to header start.
        if (in.readableBytes() < payloadLength) {
            in.resetReaderIndex();
            return;
        }

        // Do not allocate byte[]/ByteBuf from untrusted length.
        // Emit a view only after length is valid and payload is complete.
        ByteBuf frame = in.readRetainedSlice((int) payloadLength);
        out.add(frame); // Downstream takes ownership; do not release here.
    }
}
~~~

### 6.1. Why not allocate a separate payload buffer yet?

`readRetainedSlice(length)` creates a view sharing the backing memory and increments the reference count. It does not allocate a new payload array based on the declared length. The decoder passes the frame downstream only after validation succeeds.

If an independent memory region is required, you can use `in.readBytes(safeLength)` **after** verifying limits and data availability. That API allocates and copies into a new buffer with its own ownership and release responsibility.

### 6.2. Notes on retained slices and memory pinning

Retained slices avoid copies but keep the underlying memory alive. If a small frame sits in a queue for a long time, it can pin a larger allocation or cumulation buffer than necessary. Therefore:

- Use retained slices when consumers process quickly and ownership is clear.
- Consider copying when payloads live long, queues are slow, or lifetimes should be decoupled from cumulation.
- Whether copying or retaining, always bound queues and release promptly.

### 6.3. Do not manually release ByteToMessageDecoder input

`ByteToMessageDecoder` manages its own cumulation buffer. Custom decoders must not call `in.release()` inside `decode`. Outputs added to `out` transfer ownership to downstream handlers, which consume and release them per contract.

## 7. Using bounded LengthFieldBasedFrameDecoder

For a `[4-byte payload length][payload]` protocol, the built-in codec is configured as:

~~~java
private static final int HEADER_BYTES = 4;
private static final int MAX_PAYLOAD_BYTES = 1024 * 1024;

int maxFrameLength = Math.addExact(
    HEADER_BYTES, MAX_PAYLOAD_BYTES
);

pipeline.addLast(
    "frameIn",
    new LengthFieldBasedFrameDecoder(
        maxFrameLength,
        0, // lengthFieldOffset
        4, // lengthFieldLength
        0, // lengthAdjustment
        4  // initialBytesToStrip
    )
);
~~~

`maxFrameLength` bounds the **entire frame** as computed by the codec, including header and payload. If the max payload is 1 MiB, the max frame is 1 MiB + 4 bytes.

### 7.1. Parameter meanings

| Parameter | Meaning | Example |
|---|---|---:|
| `maxFrameLength` | Maximum total frame size | 1 MiB + 4 |
| `lengthFieldOffset` | Offset of length field from frame start | 0 |
| `lengthFieldLength` | Number of bytes in length field | 4 |
| `lengthAdjustment` | Adjustment per protocol definition | 0 |
| `initialBytesToStrip` | Bytes stripped from output frame | 4 |

If the length field includes the header or sits after magic/version, different settings are needed. Verify against your specific protocol examples rather than copying parameters blindly.

### 7.2. What does the built-in decoder protect, and what does it not?

It detects oversized frames and handles standard cumulation/framing. However, it does not automatically cap:

- Total number of active connections;
- Total frames queued for business processing;
- Decompressed data volume;
- Number of nested records inside a payload;
- How long a peer can hold an incomplete frame open;
- Total outbound bytes waiting for slow clients to read.

Frame limits are a necessary layer of defense, not a server-wide memory budget.

## 8. Never allocate before payload validation

Hand-written decoders often make this mistake:

~~~java
long declared = in.readUnsignedInt();

// WRONG: allocation happens before validation.
ByteBuf payload = ctx.alloc().buffer((int) declared);

if (declared > MAX_PAYLOAD_BYTES) {
    throw new TooLongFrameException();
}
~~~

Reorder it:

~~~java
long declared = in.readUnsignedInt();

if (declared < MIN_PAYLOAD_BYTES
        || declared > MAX_PAYLOAD_BYTES) {
    throw new CorruptedFrameException("Invalid payload size");
}

if (in.readableBytes() < declared) {
    // No need to allocate a new payload buffer while waiting.
    return;
}

int safeLength = (int) declared;
ByteBuf payload = ctx.alloc().buffer(safeLength, safeLength);
try {
    payload.writeBytes(in, safeLength);
    out.add(payload);
    payload = null; // Ownership transferred to out.
} finally {
    if (payload != null) {
        payload.release(); // Release only if not handed off.
    }
}
~~~

This snippet illustrates the copy path. When `out.add(payload)` succeeds, the decoder transfers ownership to the pipeline and does not release the output. Setting `payload = null` makes it clear the local variable no longer holds ownership; in production code, encapsulate this cleanly to avoid mistakes.

**Better in many decoders:** use `readRetainedSlice` to avoid copying when consumers do not hold frames long-term. Even then, length and payload availability checks must still come first.

### 8.1. Do not cast before checking

Wrong:

~~~java
int length = (int) in.readUnsignedInt();
if (length > MAX_PAYLOAD_BYTES) {
    reject();
}
~~~

Casting an unsigned `long` to `int` before checking can turn huge values negative. Right:

~~~java
long declared = in.readUnsignedInt();
if (declared > MAX_PAYLOAD_BYTES) {
    reject();
}
int length = (int) declared;
~~~

## 9. Three-tier memory budgeting

A per-frame limit alone is insufficient to control memory. Design at least three tiers:

| Tier | Example limit | Goal |
|---|---|---|
| **Per frame** | Max 1 MiB payload | No single frame demands excessive memory |
| **Per Channel** | Max 4 MiB pending inbound/outbound, max 100 active requests | One client cannot monopolize resources |
| **Global server** | Max total bytes in flight based on machine capacity, max connections | Many clients cannot sum beyond the budget |

These numbers are illustrative. Choose limits based on your memory budget, traffic profile, latency targets, and valid protocol sizes.

### 9.1. Total memory is more than just payloads

~~~text
Total network-related resources
  = cumulation buffers
  + pending decoded frames
  + application request/response queues
  + TLS buffers and codec state
  + pending outbound writes
  + per-connection objects/metadata
  + allocator pools and overhead
~~~

You cannot sum these components with a simple exact formula when allocators pool and share arenas, but this breakdown keeps you from looking only at payload length.

### 9.2. Cumulative quotas require atomic operations

If multiple EventLoops receive frames concurrently, a plain `long usedBytes` field must not be updated without synchronization. Use atomic primitives, semaphores, or thread-confined quota owners. Reservation idea:

~~~java
final class ByteBudget {
    private final long limit;
    private final java.util.concurrent.atomic.AtomicLong used =
        new java.util.concurrent.atomic.AtomicLong();

    ByteBudget(long limit) {
        if (limit <= 0) {
            throw new IllegalArgumentException("limit must be positive");
        }
        this.limit = limit;
    }

    boolean tryReserve(long bytes) {
        if (bytes < 0 || bytes > limit) {
            return false;
        }

        for (;;) {
            long current = used.get();

            // Subtraction form prevents current + bytes overflow.
            if (bytes > limit - current) {
                return false;
            }

            if (used.compareAndSet(current, current + bytes)) {
                return true;
            }
        }
    }

    void release(long bytes) {
        if (bytes <= 0) {
            throw new IllegalArgumentException("bytes must be positive");
        }

        for (;;) {
            long current = used.get();
            if (bytes > current) {
                throw new IllegalStateException("Release exceeds reserved bytes");
            }
            if (used.compareAndSet(current, current - bytes)) {
                return;
            }
        }
    }

    long usedBytes() {
        return used.get();
    }
}
~~~

This is an illustrative aggregate counter. CAS prevents the counter from dropping below zero, but if one reservation is released twice while other reservations remain active, a shared counter cannot tell which reservation was double-released. Therefore, in real code, create a **dedicated lease per reservation** with an atomic flag allowing close/release only once. Attach the lease to the request/frame and release it when the data actually leaves the queue/consumer.

### 9.3. Reservation and ByteBuf lifetimes must stay synchronized

If a retained frame moves from a decoder to a worker, the budget must remain reserved until the worker releases the frame. If the decoder reserves quota and then rejects before emitting a frame, it must return the quota. If a task is canceled before running, the canceled task's owner must return the quota.

A clean pattern wraps the `ByteBuf` and its quota lease inside a lifecycle-managed object with a synchronized, idempotent close/release operation. Do not pass buffers and counters through independent queues without a single owner.

## 10. Nested lengths, counts, and multi-layer structures

A valid outer frame may contain multiple inner fields:

~~~text
[frameLength]
    [recordCount]
       [recordLength][record]
       [recordLength][record]
       ...
~~~

Every inner field must be validated before creating arrays, lists, or objects.

### 10.1. Counts must not directly drive allocation

Wrong:

~~~java
int count = in.readInt();
List<Record> records = new ArrayList<>(count);
~~~

A peer could declare a huge count, causing `ArrayList` to allocate a huge backing array or run an enormous loop.

Safer:

~~~java
long count = in.readUnsignedInt();

if (count > MAX_RECORDS) {
    throw new CorruptedFrameException("Too many records");
}

// Cast only after checking.
int safeCount = (int) count;
List<Record> records = new ArrayList<>(safeCount);
~~~

You still need to verify enough bytes remain for each record, total byte bounds, and total processing time. One million empty records can impose major CPU and object overhead even when the raw payload is modest.

### 10.2. Nested lengths and frame totals

Suppose there are 100 records, each capped at 64 KiB. Do not infer the max total from just one field if the protocol allows records to accumulate. Check:

- Each record length ≤ record limit;
- Cumulative record length ≤ frame limit;
- Count ≤ record count limit;
- Header/metadata plus payload does not exceed max frame size;
- Additions and multiplications cannot overflow.

### 10.3. Offsets and slices must stay within readable bounds

When parsing a field at an offset:

~~~java
if (offset < 0 || fieldLength < 0
        || (long) offset + fieldLength > in.readableBytes()) {
    throw new CorruptedFrameException("Field outside frame");
}
~~~

Use `long` addition to prevent `offset + fieldLength` from overflowing. Ensure the offset is properly relative to `readerIndex` and matches whether you are using absolute or relative ByteBuf APIs.

## 11. Compression bombs: bound both compressed and decompressed sizes

A small compressed payload can expand into enormous output. Bounding only the compressed wire bytes is not enough.

For example:

~~~text
Compressed payload:      50 KiB
Declared uncompressed:  500 MiB
~~~

If the decoder allocates a 500 MiB buffer before checking, the server suffers DoS.

You must limit:

- Compressed frame bytes;
- Uncompressed output bytes;
- Maximum compression ratio if required by the protocol;
- Number of blocks/chunks;
- Decompression CPU time;
- Total pending decompressed data;
- Nested structures inside the decompressed output.

### 11.1. Validate declared uncompressed length

~~~java
long uncompressedLength = in.readUnsignedInt();

if (uncompressedLength > MAX_UNCOMPRESSED_BYTES) {
    throw new TooLongFrameException("Uncompressed payload too large");
}

int safeLength = (int) uncompressedLength;
// Only allocate a bounded destination here.
~~~

Do not trust a declared length field just because it arrived inside a framed message. It is still peer-controlled data.

### 11.2. Enforce limits during decompression, not only beforehand

Some formats do not provide reliable declared output sizes, or actual output can exceed the declared value. The decompressor must be configured or wrapped with an **output cap**: stop immediately as soon as the allowed byte limit is exceeded. Never wait for decompression to finish before checking `output.length`.

## 12. Slowloris: valid frames sent extremely slowly

A max frame limit stops oversized frames, but it does not stop a peer from declaring a valid 1 MiB frame and sending one byte every few dozen seconds. The decoder retains the cumulation buffer and connection for a prolonged time.

Countermeasures:

- Idle/read timeouts to close inactive connections;
- Absolute deadlines for completing a frame after the first byte/header;
- Cap on the number of connections with in-progress partial frames;
- Cap on pending bytes and in-flight requests;
- Rate limiting per IP/account/tenant per policy;
- Cleaning up cumulation and Channel state on inactive;
- Not pre-allocating full payload buffers unnecessarily.

`ReadTimeoutHandler` detects periods with no reads, yet a peer trickling one byte continuously can evade idle timeouts. If you must cap **frame completion time**, track a per-frame deadline rather than only time between reads.

Never use `Thread.sleep` inside a decoder to wait for a frame. That blocks the EventLoop and degrades every Channel sharing that EventLoop.

## 13. UDP and datagram limits

UDP preserves datagram boundaries at the transport layer, but the payload remains untrusted data. You must check:

- Datagram size and protocol limits;
- Internal headers, counts, and lengths inside the datagram;
- Total bytes and record counts;
- Application-designed fragmentation if used;
- Sender/peer identity and authentication;
- Never allocating buffers from a declared length when the datagram does not actually contain enough bytes.

Do not use TCP cumulation mechanisms to merge datagrams from different peers. If one datagram holds multiple records, parse **strictly within that datagram's bounds** and verify each record stays within readable bytes.

## 14. Netty server example: bounding inbound before creating a String

The following server uses Netty 4.1.x, Java 11+, and the protocol `[4-byte payload length][UTF-8 bytes]` with a 64 KiB max payload. The framing decoder enforces the limit before `StringDecoder` constructs a `String`. The business handler receives only framed Strings.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;

import java.nio.charset.StandardCharsets;

public final class BoundedTextServer {
    private static final int PORT = 9000;
    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;
    private static final int HEADER_BYTES = 4;

    private static final class TextHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {

            // Brief demo handler; do not perform blocking I/O here.
            if ("ping".equals(request)) {
                ctx.writeAndFlush("pong");
            } else {
                ctx.writeAndFlush("accepted");
            }
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: classify TooLongFrameException,
            // protocol violations, and other errors; do not log payloads.
            ctx.close(); // Close the faulty child Channel.
        }
    }

    public static void main(String[] args) throws InterruptedException {
        int maxFrameLength =
            Math.addExact(MAX_PAYLOAD_BYTES, HEADER_BYTES);

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("boundedFrame",
                                new LengthFieldBasedFrameDecoder(
                                    maxFrameLength,
                                    0, 4, 0, 4))
                            .addLast("utf8",
                                new StringDecoder(StandardCharsets.UTF_8))
                            // Encoder from section 15, same package as server.
                            .addLast("boundedOut",
                                new BoundedUtf8FrameEncoder(MAX_PAYLOAD_BYTES))
                            .addLast("business", new TextHandler());
                    }
                });

            Channel listener =
                bootstrap.bind("127.0.0.1", PORT).sync().channel();

            System.out.println("Listening at " + listener.localAddress());
            listener.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### 14.1. Where is the limit enforced?

- `LengthFieldBasedFrameDecoder` receives bytes from the transport.
- Once enough header bytes arrive, it reads the length and checks `maxFrameLength`.
- If the frame exceeds the limit, the decoder throws `TooLongFrameException` per the codec contract without waiting to accumulate the oversized payload.
- Only valid frames reach `StringDecoder`.
- `StringDecoder` builds a `String` from the framed payload.

### 14.2. Why can't StringDecoder be the first line of defense?

If `StringDecoder` ran before framing, it could construct a `String` from a huge chunk or a chunk holding multiple frames. The application would have already allocated `String` objects before identifying individual frames and enforcing protocol bounds. Framing must happen before converting payloads into business objects.

### 14.3. Outbound must also be bounded

An inbound max frame limit does not protect the server from business logic generating oversized responses. Validate response size by **byte length** before encoding/allocating; cap pending outbound bytes and monitor `Channel.isWritable()`. Never let a slow-reading client force the server to buffer unbounded responses.

## 15. Custom outbound encoder: validate before writing

Example encoder accepting `CharSequence`, measuring UTF-8 byte length, rejecting if oversized, and only then writing header and payload into the output buffer:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufUtil;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToByteEncoder;
import io.netty.handler.codec.TooLongFrameException;

public final class BoundedUtf8FrameEncoder
        extends MessageToByteEncoder<CharSequence> {

    private static final int HEADER_BYTES = 4;
    private final int maxPayloadBytes;

    public BoundedUtf8FrameEncoder(int maxPayloadBytes) {
        if (maxPayloadBytes <= 0
                || maxPayloadBytes > Integer.MAX_VALUE - HEADER_BYTES) {
            throw new IllegalArgumentException("Invalid maxPayloadBytes");
        }
        this.maxPayloadBytes = maxPayloadBytes;
    }

    @Override
    protected void encode(
            ChannelHandlerContext ctx,
            CharSequence message,
            ByteBuf out) {

        // Compute UTF-8 byte count, never use message.length().
        int payloadBytes = ByteBufUtil.utf8Bytes(message);

        if (payloadBytes > maxPayloadBytes) {
            throw new TooLongFrameException(
                "Outbound payload exceeds " + maxPayloadBytes
            );
        }

        // Only reserve/write after validation.
        int requiredBytes = Math.addExact(HEADER_BYTES, payloadBytes);
        out.ensureWritable(requiredBytes);
        out.writeInt(payloadBytes);
        ByteBufUtil.writeUtf8(out, message);
    }
}
~~~

This encoder combines text encoding and length-prefixing, avoiding a temporary encode pass just to measure byte length before encoding again. `MessageToByteEncoder` manages the output buffer and input message per the codec contract. Do not retain `out` or access it after `encode` finishes.

### 15.1. Placing the encoder in the right position

In the pipeline, add the encoder **before the business handler** so outbound messages from business logic flow backward through it:

~~~java
pipeline.addLast("boundedOut", new BoundedUtf8FrameEncoder(MAX_PAYLOAD));
pipeline.addLast("business", new TextHandler());
~~~

When `ctx.writeAndFlush(response)` is called from the business handler, the outbound event travels toward head through `boundedOut`. Calling `channel.writeAndFlush` starts at tail, still passing through the handler if it is on the pipeline.

### 15.2. When the encoder rejects a message

`TooLongFrameException` propagates via Netty's outbound Future and exception path. Business code should observe the failed Future and apply an appropriate policy, such as rejecting the request, closing the Channel, or returning a small protocol error. Never retry the same oversized message endlessly.

## 16. Testing limits with EmbeddedChannel

`EmbeddedChannel` allows testing decoders and encoders without opening sockets. Examples use JUnit 5 and Netty 4.1.x.

### 16.1. Test A — Oversized header rejected even without payload

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DecoderException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class OversizedHeaderTest {
    @Test
    void rejectsDeclaredLengthBeforePayloadArrives() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new BoundedPayloadDecoder(1024));

        try {
            // Length = 1025; send header only, no payload.
            assertThrows(DecoderException.class, () ->
                channel.writeInbound(
                    Unpooled.wrappedBuffer(
                        new byte[] {0, 0, 4, 1}
                    )
                )
            );
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

`CorruptedFrameException` and `TooLongFrameException` belong to Netty's decoder exception hierarchy and are typically wrapped/surfaced as `DecoderException` through `EmbeddedChannel`. This test verifies the decoder rejects **immediately on header read**, without needing the 1,025 payload bytes.

### 16.2. Test B — Payload exactly at the limit is accepted

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class MaximumAllowedPayloadTest {
    @Test
    void acceptsPayloadExactlyAtConfiguredLimit() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new BoundedPayloadDecoder(3));

        try {
            ByteBuf wire = Unpooled.buffer();
            wire.writeInt(3);
            wire.writeBytes(new byte[] {10, 20, 30});

            assertTrue(channel.writeInbound(wire));

            ByteBuf frame = channel.readInbound();
            try {
                assertNotNull(frame);
                assertEquals(3, frame.readableBytes());
                assertEquals(10, frame.readUnsignedByte());
                assertEquals(20, frame.readUnsignedByte());
                assertEquals(30, frame.readUnsignedByte());
            } finally {
                if (frame != null) {
                    frame.release();
                }
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test verifies the limit is inclusive: `length == maxPayloadBytes` is valid. The output frame is a retained slice and the test takes ownership via `readInbound()`, so it must release it.

### 16.3. Test C — Header split across multiple reads

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class FragmentedHeaderTest {
    @Test
    void waitsUntilAllLengthBytesArrive() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new BoundedPayloadDecoder(16));

        try {
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 0})
            ));
            assertNull(channel.readInbound());

            assertTrue(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 2, 65, 66})
            ));

            ByteBuf frame = channel.readInbound();
            try {
                assertNotNull(frame);
                assertEquals(2, frame.readableBytes());
                assertEquals(65, frame.readUnsignedByte());
                assertEquals(66, frame.readUnsignedByte());
            } finally {
                if (frame != null) {
                    frame.release();
                }
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

The first two bytes remain in cumulation. Only on the next write with the remaining two header bytes and two payload bytes does the decoder emit the frame.

### 16.4. Test D — Valid header but incomplete payload

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class IncompletePayloadTest {
    @Test
    void doesNotEmitOrLoseHeaderWhenPayloadIsPartial() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new BoundedPayloadDecoder(16));

        try {
            // Length=4 but only 2 payload bytes so far.
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(
                    new byte[] {0, 0, 0, 4, 11, 22}
                )
            ));
            assertNull(channel.readInbound());

            // Remaining two bytes complete the frame.
            assertTrue(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {33, 44})
            ));

            ByteBuf frame = channel.readInbound();
            try {
                assertNotNull(frame);
                assertEquals(4, frame.readableBytes());
                assertEquals(11, frame.readUnsignedByte());
                assertEquals(22, frame.readUnsignedByte());
                assertEquals(33, frame.readUnsignedByte());
                assertEquals(44, frame.readUnsignedByte());
            } finally {
                if (frame != null) {
                    frame.release();
                }
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test catches the bug of reading the header and returning without resetting `readerIndex`.

### 16.5. Test E — Zero length rejected per policy

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DecoderException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class EmptyPayloadPolicyTest {
    @Test
    void rejectsZeroLengthWhenProtocolDisallowsIt() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new BoundedPayloadDecoder(16));

        try {
            assertThrows(DecoderException.class, () ->
                channel.writeInbound(
                    Unpooled.wrappedBuffer(new byte[] {0, 0, 0, 0})
                )
            );
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

If a protocol allows empty frames, adjust the decoder policy and test it explicitly. Do not treat length 0 as a universal error across all protocols.

### 16.6. Test F — Built-in decoder rejects oversized frame

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DecoderException;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class BuiltInMaxFrameTest {
    @Test
    void lengthFieldDecoderEnforcesTotalFrameLimit() {
        // Max frame = 4-byte header + 3-byte payload = 7.
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(7, 0, 4, 0, 4)
        );

        try {
            // Declared payload 4 bytes => total frame 8 > 7.
            assertThrows(DecoderException.class, () ->
                channel.writeInbound(
                    Unpooled.wrappedBuffer(new byte[] {0, 0, 0, 4})
                )
            );
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test highlights that `maxFrameLength` includes the header in this layout. Even without sending the payload, the decoder detects the total frame exceeding the max right after reading the length field.

## 17. Common mistakes and fixes

| Mistake | Why it is dangerous | Fix |
|---|---|---|
| `new byte[(int) length]` immediately after parsing | Unvalidated length | Validate min/max and cast afterward |
| `readInt()` for unsigned length | Large values become negative | `readUnsignedInt()` into `long` |
| `HEADER + length` in `int` | Integer overflow | Compute in `long` / `Math.addExact` |
| Unchecked `count * itemSize` | Overflow or massive list allocation | `Math.multiplyExact` and max count |
| Using `String.length()` as byte length | Multi-byte UTF-8 characters | Compute byte count per charset |
| Treating max frame as max server memory | Multiple Channels/queues accumulate | Per-frame, per-channel, and global budgets |
| Capping only compressed bytes | Decompression bomb | Cap output size and ratio |
| Relying only on `ReadTimeoutHandler` | Peer trickle-feeds bytes | Frame completion deadline |
| Using `capacity` instead of `readableBytes` | Reads unreceived bytes | Check readable bytes |
| Allocating before payload arrives | Holds memory for slow peers | Bounded cumulation, allocate after validation |
| Holding retained slices in slow queues | Pins backing memory | Bounded queue or copy |
| Unbounded outbound | Server produces oversized responses | Validate before encode and use watermarks |
| Releasing quota the wrong number of times | Negative counter or corrupted budget | Owner-bound lease, single cleanup |
| Blocking EventLoop waiting for payload | Impacts multiple Channels | Return, timeouts, and event-driven flow |

## 18. Practice exercises

### Exercise 1 — unsigned length

A 4-byte header is `FF FF FF FF`. How does the value read by `readInt()` differ from `readUnsignedInt()`? Why must you check max before casting to `int`?

### Exercise 2 — overflow

With `headerLength=16` and a client-sent `payloadLength`, write an overflow-free total frame check. Extend it to `recordCount * recordSize` and `offset + fieldLength`.

### Exercise 3 — custom decoder

Write a `ByteToMessageDecoder` accepting an unsigned 32-bit length, max payload 64 KiB, rejecting length 0. The decoder must wait for complete header/payload, reset indices properly, emit a retained slice, and never allocate from an unvalidated length.

### Exercise 4 — built-in decoder

Configure `LengthFieldBasedFrameDecoder` for the layout `[2-byte magic][1-byte version][4-byte payload length][payload]`. Verify `offset=3`, `lengthFieldLength=4`, `adjustment=0`, `strip=7`, and `maxFrameLength=7+maxPayload`. Test an oversized frame.

### Exercise 5 — memory budget

A server has 500 Channels, each capped at 4 MiB pending inbound. Calculate the theoretical maximum and analyze why budget must still be reserved for TLS, outbound writes, object overhead, and allocator pools. Propose a global cap lower than the sum of per-channel maxima.

### Exercise 6 — nested records

A frame declares 200,000 records, each with its own length. Propose max record count, max record length, total record bytes, count validation, and timeout to prevent CPU/memory DoS.

### Exercise 7 — compression bomb

A 100 KiB compressed payload declares a 1 GiB uncompressed size. Write the validation steps for compressed length, uncompressed length, compression ratio, and output cap during decompression.

### Exercise 8 — slowloris

A peer declares a valid 1 MiB frame but sends one byte per second. Why are max frame size and idle timeout alone insufficient? Design a frame completion deadline and a limit on in-progress frames.

### Exercise 9 — ownership and budget lease

A decoder reserves 64 KiB of quota and passes a retained slice to a worker. Describe who holds the lease and who releases it on parse error, queue rejection, pre-execution task cancellation, and task completion. Ensure neither buffer nor quota is double-released.

### Exercise 10 — test suite

Write JUnit/`EmbeddedChannel` tests for below-min length, exact min, exact max, above max, maximum unsigned length, fragmented header, missing payload, built-in `maxFrameLength`, and oversized outbound encoder. Add real-socket integration tests for slow-reader and slowloris scenarios.

## 19. Pre-deployment checklist

- [ ] Identify every input field that can influence allocation, counts, loops, or queues.
- [ ] Read lengths with the protocol's exact signedness and byte order.
- [ ] Validate min/max **before casting, allocating, copying, or decompressing**.
- [ ] Compute total lengths using `long` or exact math; prevent integer overflow.
- [ ] Bound both frame size and nested counts/item sizes.
- [ ] Configure `LengthFieldBasedFrameDecoder` with `maxFrameLength` matching the header/payload definition.
- [ ] In custom decoders, inspect header, mark/reset on missing payload, and emit only complete frames.
- [ ] Never manually release `ByteToMessageDecoder`'s input cumulation.
- [ ] Understand that retained slices share memory and can pin allocations long-term.
- [ ] Enforce per-frame, per-Channel, and global memory/queue budgets.
- [ ] Enforce output caps on decompression, not only compressed input caps.
- [ ] Enforce timeouts/deadlines on incomplete frames to mitigate slowloris.
- [ ] Bound outbound responses before encoding/allocating.
- [ ] Handle rejections, cancellations, and shutdowns by releasing quota and buffers via the proper owner.
- [ ] Never block the EventLoop waiting for payload or budget.
- [ ] Test boundaries, unsigned values, overflows, fragmented headers/payloads, and oversized frames with `EmbeddedChannel`.
- [ ] Add real TCP/TLS and multi-connection load integration tests before production.

**Conclusion:** A length field is peer-controlled data, not a memory allocation instruction. Read it with the right signedness, validate min/max and totals before casting or allocating, wait for complete payloads, enforce budgets per frame, per Channel, and globally, and cap both decompressed output and partial-frame lifetimes. Combining bounded decoders, clear `ByteBuf` ownership, backpressure, and boundary tests enables Netty to handle protocols safely under large or deliberately abusive input.

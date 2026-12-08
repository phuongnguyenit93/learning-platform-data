# Length, Element Count, and Data Nesting Depth Limits

## 1. Why Do Protocols Need Structural Limits?

A Netty server often receives data from clients that cannot be fully trusted: mobile apps, other services, IoT devices, gateways, or custom-written clients. Although TCP delivers data reliably and in order, **TCP does not define message boundaries**; and even when a protocol has boundaries, a single message can still be crafted to exhaust parser memory, CPU, or stack.

The following three messages can each be dangerous in different ways:

- **Excessive length:** a frame declaring a 2 GiB payload or a JSON string hundreds of MB long causes the server to accumulate many `ByteBuf` instances, allocate memory, and copy data.
- **Too many elements:** a message of only a few dozen KB containing tens of thousands of small fields, array items, or map entries; the parser allocates many objects, validates schemas, and invokes the corresponding business logic.
- **Excessive nesting:** thousands of nested objects/arrays/containers; a recursive parser or mapper risks stack overflow, and validating inner fields becomes expensive.

This lesson belongs to the **Protocol Protection** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module. In asynchronous client/server systems built with `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP, **protection must be placed at each data layer** to avoid passing malicious payloads to workers or downstream systems. This design must also be compatible with `ByteBuf` management, reference counting, backpressure, TLS, and testing via `EmbeddedChannel`.

**Learning objectives:** after this lesson, you can define size and data-structure budgets, place limits at the right positions in the Netty pipeline, write validators for field counts and nesting depth, avoid arithmetic and allocation bugs, control resources during decompression/JSON decoding, and test data at security thresholds.

## 2. Distinguishing Bytes, Frames, Messages, Fields, and Depth

```mermaid
flowchart TD
    A[TCP / TLS / UDP Socket] --> B[Frame / datagram length limit]
    B --> C[Total bytes limit after decoding and decompression]
    C --> D[Parser with element, depth, and per-value length limits]
    D --> E[Schema and business logic validation]
    E --> F[Admission control + bounded worker]
    B --> X[Reject malformed or oversized frame]
    C --> X
    D --> X
    E --> Y[Reject invalid content]
```

| Concept | Unit | Example | Vulnerability If Unbounded |
| --- | --- | --- | --- |
| Bytes on the wire | Encoded bytes, including prefix/header as defined | A connection receives 50 MB of data | Exhausted receive buffer, growing accumulated memory |
| Frame length | Bytes of one complete frame per protocol | 4-byte length + up to 4,092-byte payload | Waiting for a huge payload or allocating by fake length |
| Logical message length | Total bytes assembled from multiple frames/chunks | A WebSocket message of 20 continuation frames | Each frame is small, yet the total message is very large |
| Value length | Bytes, Unicode characters, or elements per schema | A `username` field of 8,000 bytes | Extremely long strings/numbers cause heavy allocation and processing |
| Element count | Number of object entries, array items, TLV fields; may also count tree total | 10,000 keys even if each value is 1 byte | Too many objects, map lookups, validation/DB calls |
| Nesting depth | Number of open objects/arrays/containers | `{"a":{"b":{"c":1}}}` | Deep recursion, stack overflow, CPU-heavy parsing |
| Time and task count | Milliseconds, number of in-flight requests | Client sends payload slowly byte by byte | Input under byte limit still holds connections/tasks too long |

Limits **do not replace one another**. Capping a frame at 4 KiB does not prove the parser can safely handle any 4 KiB of data: 4 KiB can contain thousands of very short elements or an extremely deep JSON structure. Conversely, limiting field count does not stop a single field from having a 100 MB value. A depth limit of 8 does not prevent an object from having 100,000 fields right at depth 1.

### 2.1. Units and Scope Must Be Defined Precisely

Do not write vaguely "max length = 4096" in the protocol contract. Define:

1. Whether the limit is measured in **encoded bytes**, plaintext bytes after TLS, bytes after decompression, or character count?
2. Whether the length prefix, header, and delimiter are **included in the limit** or not?
3. Whether elements are counted **directly inside each container**, across the whole tree, or both?
4. Does depth start at 0 or 1 for the root? Does an empty container count as one level?
5. Are multiple frames merged into one message, or multiple messages into one batch?
6. When a limit is exceeded, does the server return an error and keep the connection, discard excess data, or close the channel?

In UTF-8, one character can take multiple bytes; the number of code points and the number of UTF-16 `char`s in Java do not always match either. Therefore, you must **limit bytes before allocation** and limit characters/code points at the schema layer if business logic requires it. For text, define how invalid UTF-8 bytes are handled; silently replacing invalid bytes with a fallback character can cause two systems to interpret the data differently.

## 3. Designing the Resource Budget Before Choosing a Codec

Example binary TCP protocol: the first 4 bytes are the payload byte count (unsigned 32-bit, big-endian); inside the payload is a sequence of TLVs: 1 byte `type`, 2 bytes `length` (unsigned 16-bit, big-endian), followed by exactly `length` bytes of `value`. `type = 0x10` is a container holding child TLVs; `0x01` and `0x02` are leaf values.

The table below lists **illustrative thresholds**, not safe defaults for every application:

| Limit | Example | Purpose |
| --- | ---: | --- |
| `MAX_FRAME_BYTES` | 4,096 bytes, **including** 4-byte prefix | Block oversized frames before parsing |
| `MAX_FIELD_VALUE_BYTES` | 2,048 bytes | Prevent a single field from consuming most of the memory |
| `MAX_FIELDS_PER_CONTAINER` | 16 | Block overly wide objects/containers |
| `MAX_TOTAL_ELEMENTS` | 64 | Block too many nodes when multiple containers combine |
| `MAX_NESTING_DEPTH` | 8 containers inside root | Prevent deep recursion |
| `MAX_INFLIGHT_PER_CHANNEL` | Depends on system capacity, e.g., 8 | Prevent many valid messages from accumulating into overload |
| `FRAME_COMPLETION_DEADLINE` | Measured by connection type/SLO | Prevent clients from sending slowly enough to hold buffers forever |

The numbers must be tuned from real business requirements and load testing. For example, with 10,000 channels and a potential 4 KiB budget per channel excluding overhead, frame data alone can occupy around 39 MiB; multiple pending frames, heap objects, socket buffers, and metadata will increase the cost further.

A good design rule is **limiting before performing work that amplifies resources**: check the prefix before assembling the whole frame; check the total message before merging fragments; check decompressed limits during decompression itself; and check structure before creating large business objects.

### 3.1. TLV Message Example

```text
Frame (network byte order, big-endian):
+---------------------+------------------------------------+
| payload_length: u32 | payload: [TLV][TLV]...             |
+---------------------+------------------------------------+

TLV:
+----------+-------------+------------------------------+
| type: u8 | length: u16 | value: length bytes          |
+----------+-------------+------------------------------+

0x01: string/byte payload processed further by schema
0x02: binary data, requiring further schema limits
0x10: container whose value holds child TLVs, may be nested
```

A frame declaring a payload length of 4,093 bytes will **exceed** `MAX_FRAME_BYTES = 4096` because of the 4-byte prefix, so it must be rejected. A container with 17 child TLVs violates the per-container limit even if total nodes have not reached 64. A chain of containers nested to depth 9 must also be rejected even if the entire message is only a few dozen bytes.

## 4. First Layer: Frame Limits Directly in the Netty Pipeline

`LengthFieldBasedFrameDecoder` helps assemble data fragmented by TCP and split multiple frames coalesced in the same read. For the wire format above, the appropriate configuration is:

```java
new LengthFieldBasedFrameDecoder(
    4096, // maxFrameLength: entire frame, including prefix
    0,    // lengthFieldOffset: length is at start of frame
    4,    // lengthFieldLength: 4 bytes
    0,    // lengthAdjustment: length describes payload alone
    4,    // initialBytesToStrip: strip 4-byte prefix
    true  // failFast: report threshold exceeded as soon as detected
);
```

**Key point:** `maxFrameLength` here applies to the **total frame length**; `lengthFieldLength = 4` does not mean 4 GiB payloads are allowed. With this configuration, maximum payload is 4,092 bytes. When the parser detects a frame exceeding the threshold, `TooLongFrameException` is thrown. `failFast = true` reports the overflow as soon as an oversized declared length is detected, without waiting to receive the full frame; the application must still decide how to handle the connection and remaining data. <https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html>

**Do not allocate `new byte[length]` directly from a client-declared length field.** In custom parsers, validate using sufficiently wide arithmetic (`long` if reading unsigned 32-bit) before deciding to allocate or read payload. Avoid patterns like `offset + length > limit` if addition can overflow; usually verify `length <= remaining` after ensuring both values are non-negative.

Other cases:

- Line-delimited protocols: `LineBasedFrameDecoder(maxLength)` or `DelimiterBasedFrameDecoder` with appropriate limits, rather than buffering bytes until a newline without an upper bound.
- HTTP/1.1: `HttpServerCodec` must have appropriate initial line/header limits; `HttpObjectAggregator(maxContentLength)` limits the **aggregated body**, and does not replace header limits or JSON object counts.
- WebSocket: limit **per-frame** payload in the decoder/protocol handler; if fragmented messages are allowed, enforce total limits via `WebSocketFrameAggregator(maxContentLength)` or a streaming parser with quotas.
- UDP: each datagram already has a boundary, yet you must still check byte counts, schema, and element counts; do not trust the sender just because the datagram is small.

If TLS is added, place `SslHandler` before the plaintext codec as usual. Application-layer frame limiters must measure **TLS-decrypted plaintext**; TLS ciphertext sizes have different characteristics from business messages. Header/codec limits must coordinate with `SslHandler` and a separate handshake policy.

## 5. Second and Third Layers: Field Count and Nesting Depth Limits

A parser with only `MAX_FRAME_BYTES` can still be tricked into triggering massive processing branches with very short data. We need counters:

- `fieldsInCurrentContainer`: number of direct fields inside each container.
- `totalElements`: number of fields/containers encountered across the whole message.
- `depth`: depth of the container being entered; root = 0, entering a container increments by 1.
- `fieldValueLength`: value length of each TLV, whether or not that field contains child data.

If any limit is exceeded, **stop parsing immediately** instead of finishing object construction and then checking collection sizes. Early rejection limits object allocations, lookup costs, and passing invalid data downstream.

### 5.1. Java/Netty 4.x Example: Frame Decoder + TLV Validator

This is a small, synchronous, self-contained example illustrating *one* TCP pipeline. It validates data before business processing, then returns a minimal TLV response. In a real application, heavy business logic is offloaded to a bounded executor after passing size/structure checks.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.TooLongFrameException;

public final class BoundedTlvProtocol {
    private static final int MAX_FRAME_BYTES = 4096; // includes 4-byte prefix
    private static final int MAX_FIELD_VALUE_BYTES = 2048;
    private static final int MAX_FIELDS_PER_CONTAINER = 16;
    private static final int MAX_TOTAL_ELEMENTS = 64;
    private static final int MAX_NESTING_DEPTH = 8;

    private BoundedTlvProtocol() {}

    // Call install() when initializing the pipeline of each SocketChannel.
    public static void install(ChannelPipeline pipeline) {
        pipeline.addLast("frameDecoder",
            new LengthFieldBasedFrameDecoder(
                MAX_FRAME_BYTES, 0, 4, 0, 4, true));

        // Outbound: prepend 4-byte length for reply payload.
        pipeline.addLast("frameEncoder", new LengthFieldPrepender(4));

        // Create a separate handler instance per channel; do not share mutable state.
        pipeline.addLast("validateTlv", new TlvHandler());
    }

    private static final class Counts {
        int totalElements;
    }

    private static final class TlvHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, ByteBuf payload) {
            Counts counts = new Counts();

            // Payload already has length prefix stripped; within current ByteBuf bounds.
            validateScope(payload, payload.writerIndex(), 0, counts);

            if (counts.totalElements == 0) {
                throw new CorruptedFrameException("Empty TLV message");
            }

            // ACK is also a TLV: type=0x01, length=1, value=0x00.
            // LengthFieldPrepender will add the outer 4-byte prefix.
            ByteBuf ack = ctx.alloc().buffer(4)
                .writeByte(0x01).writeShort(1).writeByte(0);
            ctx.writeAndFlush(ack)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Production: record metric by error category; avoid logging raw payload.
            // Do not attempt to arbitrarily resynchronize protocol framing here.
            ctx.close();
        }
    }

    // readerIndex advances toward scopeEnd; only call synchronously within channelRead0.
    private static void validateScope(ByteBuf in, int scopeEnd,
                                      int depth, Counts counts) {
        int fieldsInThisContainer = 0;

        while (in.readerIndex() < scopeEnd) {
            // Each TLV has at least a 3-byte header: type (1) + length (2).
            if (scopeEnd - in.readerIndex() < 3) {
                throw new CorruptedFrameException("Truncated TLV header");
            }

            int type = in.readUnsignedByte();
            int valueLength = in.readUnsignedShort(); // big-endian

            fieldsInThisContainer++;
            counts.totalElements++;

            if (fieldsInThisContainer > MAX_FIELDS_PER_CONTAINER ||
                counts.totalElements > MAX_TOTAL_ELEMENTS) {
                throw new TooLongFrameException("Too many TLV fields");
            }

            if (valueLength > MAX_FIELD_VALUE_BYTES) {
                throw new TooLongFrameException("TLV value too long");
            }

            // Check against remaining bytes to avoid out-of-bounds/overflow.
            int remainingInScope = scopeEnd - in.readerIndex();
            if (valueLength > remainingInScope) {
                throw new CorruptedFrameException("TLV exceeds parent");
            }

            int valueEnd = in.readerIndex() + valueLength;

            if (type == 0x10) {
                if (depth >= MAX_NESTING_DEPTH) {
                    throw new TooLongFrameException("TLV nesting too deep");
                }
                validateScope(in, valueEnd, depth + 1, counts);
            } else if (type == 0x01 || type == 0x02) {
                // Leaf: skip bytes for now; schema layer validates encoding/content.
                in.readerIndex(valueEnd);
            } else {
                throw new CorruptedFrameException("Unknown TLV type");
            }

            if (in.readerIndex() != valueEnd) {
                throw new CorruptedFrameException("Inconsistent TLV length");
            }
        }

        if (in.readerIndex() != scopeEnd) {
            throw new CorruptedFrameException("Invalid TLV boundary");
        }
    }
}
```

Inputs meeting these limits have a total traversal time proportional to the bytes/fields visited, while recursion depth is capped at 8. `validateScope` uses the buffer's own `readerIndex` and **must not be called asynchronously** after `channelRead0` returns. `SimpleChannelInboundHandler<ByteBuf>` automatically releases the inbound `ByteBuf` by default after the handler finishes, including on paths that throw an exception during processing.

Several boundaries of the example should be distinguished:

- `type=0x01` has not yet been checked for UTF-8, content, or semantics. If it is a text field, the next schema layer must enforce strict UTF-8, character limits, field names, Unicode rules, and post-normalization length if applicable.
- `type=0x02` is only raw bytes; business size and format (such as checksum, version, signature) must be verified before use.
- `type=0x10` may be empty in the example; if the schema requires at least one child, add that rule.
- The parser currently **rejects unknown TLV types**. An extensible protocol may allow skipping unknown fields, but must still count them toward size and element quotas; never let unknown fields bypass limits via a separate path.
- Single-message limits do not protect the whole system if one client sends many valid messages in a row. Add per-channel/tenant limits and global `inFlight` caps.
- Do not pass the `ByteBuf` to an executor without transferring ownership via `retain()`/copy and calling `release()` on all completion/cancellation paths; Netty relies on reference counting, not immediate GC cleanup.

### 5.2. Consistency Checks Before Using Length

An attacker can send:

- A negative prefix when misinterpreted as signed rather than unsigned; `0xFFFF_FFFF` cannot be used as an array size.
- A `length` value exceeding remaining bytes in the parent container, even while still fitting inside the overall frame.
- A truncated TLV field with only 1–2 header bytes; never read past the boundary.
- A length that includes the header's own bytes while the parser treats it as value length alone; different implementations may read out of alignment.
- Duplicate field names, out-of-order fields, wrong nested object types, or unauthenticated data already used for authorization.

Always have a **single source of truth** for how protocol `length` is calculated. Enforce non-negative length, parent boundary alignment, no overflow, and no trailing bytes before decoding values. If framing cannot reliably resynchronize, close the connection rather than trying to "read forward" into the middle of a malformed payload.

## 6. JSON, XML, Protobuf, and Practical Formats

Business data rarely uses simple TLVs. Apply the same limiting principles to the parser library for each format.

| Data Format | What to Limit? | Commonly Missed Points |
| --- | --- | --- |
| JSON | Total bytes, string/number length, property count, array item count, total tokens, object/array depth | Small JSON can still contain very many short keys; duplicate field names may be handled differently across parsers |
| XML | Total bytes, element/attribute count, depth, text length; block DTD/entity expansion and external entities | Entity expansion/XXE can exhaust resources or access unintended resources |
| Protobuf | Message size, `repeated`/map element count, nested messages, parser recursion limit | Valid schema but huge arrays; unknown fields still need a budget |
| CBOR/MessagePack | Bytes, array/map item count, depth, text/binary byte count | Wire-format container lengths may be huge or indefinite |
| Multipart/form-data | Total body, per-part size, part count, part headers, temp file size | Many tiny parts exhaust file descriptors/metadata |
| WebSocket | Per-frame size, total message after fragments, message/second quota, payload parser | Ping/pong or continuation frames do not replace total data limits |

### 6.1. Jackson Streaming JSON Configuration Example

If the application uses `jackson-core 2.x` with `StreamReadConstraints`, structural limits can be set directly on `JsonFactory` before mapping JSON to POJOs. Example for versions supporting these builder APIs:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;

StreamReadConstraints constraints = StreamReadConstraints.builder()
    .maxNestingDepth(16)  // open objects/arrays
    .maxStringLength(8192)
    .maxNumberLength(64)
    .build();

JsonFactory factory = JsonFactory.builder()
    .streamReadConstraints(constraints)
    .build();
```

**Important:** library limits do not mean business quotas are sufficient. Enforce inbound byte limits in Netty before passing the buffer to Jackson; while streaming tokens, count total tokens and properties/array items per container to enforce `MAX_TOTAL_ELEMENTS` and `MAX_FIELDS_PER_CONTAINER`. For other Jackson versions, check the exact API and defaults in use; features like total token count and document length may depend on version. Avoid unintentionally overriding global configurations that affect other subsystems' parsers.

Example of syntactically valid JSON:

```json
{
  "operation": "sync",
  "records": [
    {"id": 1, "values": [1, 2]},
    {"id": 2, "values": [3, 4]}
  ]
}
```

If the schema allows at most 2 records per batch, a 3-record array must be rejected **before** writing data. If `values` is only allowed length 2, an array with 10 items must also be rejected even if the total JSON is under the byte threshold. If the total node limit is 64, multiple nested objects must also be counted against the same budget rather than resetting the global counter upon entering a child.

### 6.2. Decompression Changes the Trusted Size

A 20 KiB GZIP payload can expand to tens of MB or more, depending on content. Limiting **only the compressed size on the wire** does not protect memory after decompression.

Safe handling:

1. Cap compressed bytes received from the network.
2. Count **decompressed output bytes as they are produced**; stop immediately upon exceeding `MAX_DECOMPRESSED_BYTES`.
3. You may monitor compression/decompression ratios and CPU budgets, but must keep an **absolute limit** for decompressed data.
4. After decompression, continue enforcing element count, depth, and value length limits; do not trust decompressed output just because inflation succeeded.
5. Limit concurrent decompression streams to protect both heap/direct memory and CPU.

If HTTP uses `Content-Encoding` or WebSocket uses compression extensions, define decoder ordering and where post-decompression bytes are checked. Do not decompress everything into an unbounded array and only then check `array.length`.

## 7. Pipeline Ordering and Per-Layer Cost

A Netty pipeline has handlers matching the protocol, for example:

```text
Inbound (TCP/TLS):
Socket
  -> SslHandler (if TLS, with separate handshake timeout)
  -> LengthFieldBasedFrameDecoder(maxFrameLength)
  -> BoundedStructureValidator(maxFields, maxDepth, maxValueLen)
  -> Authentication / schema / authorization
  -> Admission control / bounded worker / business logic

Outbound:
Business response
  -> LengthFieldPrepender
  -> SslHandler (if TLS)
  -> Socket
```

In practice, `SslHandler` is both inbound and outbound; the diagram above illustrates logical flow direction rather than a complete `pipeline.addLast` list for every protocol. For outbound, Netty flows from the handler calling `ctx.writeAndFlush` backward toward the head of the pipeline. Verify the actual order of `LengthFieldPrepender`, business encoders, and `SslHandler` so data is not mis-encoded or leaked as plaintext.

Use **cheap checks first, expensive checks later**: byte length → count/depth → schema → signature verification/authorization or costly business work. Note that **identity authentication** is a prerequisite for per-tenant quotas and access rules; session verification can be separated from business data parsing to reject invalid clients early. In all cases, parser resources must be bounded before trusting the payload.

When content fits structural limits yet takes long to process, use a worker executor with a bounded queue, request deadlines, downstream timeouts, and backpressure for slow writers. A parser scanning many tokens can also block the `EventLoop`: keep only framing/small-field checks on the `EventLoop`, and move heavy parsing to a bounded executor while managing `ByteBuf` lifetimes explicitly.

## 8. Handling Limit Violations

Thresholds and responses must be part of the protocol contract. Distinguish malformed frame/syntax errors from quota violations and business schema errors.

| Case | Suggested Response | Connection Behavior |
| --- | --- | --- |
| Prefix declares oversized frame or inconsistent length | Frame limit error; close channel if unable to resynchronize | Usually close to avoid parsing untrusted remainder |
| Too many fields, too deep, field too long | `INVALID_MESSAGE` or `LIMIT_EXCEEDED` per protocol | May close channel if client repeatedly violates or parsing is unsafe |
| HTTP body exceeds threshold | Usually `413 Content Too Large` | Per HTTP codec/aggregator handling and connection policy |
| HTTP header too large | Usually `431 Request Header Fields Too Large` or context-appropriate response | Depends on parseability, keep-alive state, and thresholds |
| Malformed JSON/XML | `400 Bad Request` or equivalent code | Do not pass to business logic; close if framing is unrecoverable |
| Request/client quota exceeded despite valid payload | `429` or `503` depending on overload source | Controlled rejection; mitigate retry storms |
| Invalid UDP datagram | Drop datagram or short bounded error code | No connection to close; avoid response amplification |

**Do not echo the client's full payload in logs or error responses.** Keep metrics by `reason`/`protocol`/`class` with bounded cardinality; sample logs and rate-limit error counts per client. Large error responses or stack traces containing secrets both leak information and consume extra resources.

When rejecting a message in the pipeline:

- Close/cancel at the right scope: one message, one stream, or the whole channel, depending on whether the protocol can resynchronize.
- Release `ByteBuf` with clear ownership; `SimpleChannelInboundHandler` auto-releases input, but if a buffer is passed to a worker, `retain()`/`release()` exactly once.
- Decrement `inFlight` and return permits on reject, cancel, timeout, or channel close; avoid resource leaks when exceptions occur mid-flight.
- Do not flood error responses when `Channel.isWritable() == false`; shed load or close the channel per policy.
- Do not perform long parsing/cleanup or `Thread.sleep` directly on the `EventLoop`; timers/reads/writes of other connections must continue being served.

## 9. Coordinating with Backpressure, Deadlines, and Multi-Client Protection

Blocking one oversized frame does not stop a sender of 100,000 completely valid small frames. Conversely, capping element counts per message does not stop 1,000 connections from all sending the maximum allowed elements simultaneously.

Layered budgets can be used:

- **Per-message:** total bytes, element count, and nesting depth.
- **Per-connection:** in-flight messages, accumulated unparsed bytes, outbound buffer, and receive rate.
- **Per-client/tenant:** rate limit, total running requests, and CPU/DB budget once authenticated.
- **Global:** memory/direct memory, executor queue, connection count, and downstream concurrency.

Use `ReadTimeoutHandler`, `IdleStateHandler`, or protocol frame-assembly deadlines to block slow senders; use `WriteTimeoutHandler` and write buffer watermarks to handle slow receivers. **Read timeout measures the duration without read activity seen by the handler**, so a client sending a few bytes steadily can evade idle thresholds; stopping slowloris requires an explicit maximum time to complete a frame/request or a minimum throughput rate.

Setting `AUTO_READ=false` is only an input throttling mechanism and must have a re-enable path. It does not reclaim already accumulated buffers, does not shrink already parsed JSON, and does not replace an admission control gate. With HTTP/2, multiple streams sharing a connection need stream/request-level quotas so one stream does not exhaust the budget of all other streams.

## 10. Testing: Boundary Inputs and Intentionally Malformed Inputs

Use `EmbeddedChannel` to test decoders/validators without real sockets. Test fragmented data and multiple frames in a single read, since `ByteToMessageDecoder` must assemble boundaries accurately. Do not send just one valid input and assume limiting is verified.

| Scenario | Test Data | Expected Result |
| --- | --- | --- |
| Frame at limit | Total length **exactly** 4,096 bytes | Passes frame layer if structure is valid |
| 1 byte over | Total length 4,097 bytes | `TooLongFrameException`, closes channel per policy |
| Huge declared length | Prefix `0xFF FF FF FF` | Rejected early; no array allocation from prefix |
| TCP split | 4-byte prefix and body split across multiple `writeInbound` calls | Processed only when frame is complete; never reads out of bounds |
| Sticky packets | Two valid frames concatenated in one buffer | Two messages split independently, each with its own quota |
| Truncated TLV header | 1–2 bytes left at end of scope | Rejected as malformed structure, no `IndexOutOfBoundsException` |
| Value exceeds parent container | `length` larger than remaining bytes in parent | Rejected; does not read into sibling/next frame |
| Too many children | Container holds 17 TLVs | Rejected at the 17th element |
| Too many total nodes | Several containers each with few children, total > 64 | Rejected even though each container is <= 16 |
| Max depth | 8 nested containers | Accepted if other quotas are satisfied |
| Depth over threshold | 9 nested containers | Rejected immediately when opening extra container |
| Small bytes, large structure | Many 0-byte fields, many empty objects | Blocked by element count quota |
| Excessive decompression | Small compressed payload, output exceeds limit | Stopped during decompression; does not retain full output |
| Invalid UTF-8 | Text value containing invalid UTF-8 byte sequence | Rejected by strict schema/decoder |
| Channel closes during parse/worker | Cancel request while buffer is retained | No double-release/no direct memory leak |
| Multiple concurrent clients | Each frame valid, yet global `inFlight` hits ceiling | Rejected early; latency of valid requests is protected |

### 10.1. Test Data Generation Tips

A small valid TLV frame (4-byte payload) can be represented in hex:

```text
00 00 00 04  01 00 01 41
| prefix  |  | TLV: type=1, len=1, value='A'

# Second fake field declares 5 bytes but is short:
00 00 00 04  01 00 05 41
             ^  ^^^^^  ^
             type len   only 1 byte -> INVALID
```

Fuzzing should systematically mutate length fields, types, depth, child counts, field order, and TCP fragmentation. Track `ByteBuf.refCnt()`, processed frame count, exceptions, pending bytes, and the ability of other channels to keep accepting valid requests. Use benchmarks to verify parser cost even at the allowed boundary, because valid inputs right at the threshold must still fit within the CPU budget.

### 10.2. Operational Metrics

At a minimum, collect `frame_rejected_total{reason=too_large|malformed}`, `structure_rejected_total{reason=depth|elements|field_length|unknown_type}`, message size p95/p99, `parse_duration`, direct/heap memory, `inflight_requests`, `decoder_exception_total`, and rate-limited client ratio. Do not put full payloads, high-cardinality IP addresses, or request IDs in metric labels.

A rise in `too_large` may indicate a client using the wrong protocol version; a spike from one source may indicate abuse; an increase in `parse_duration` while byte sizes remain small may indicate many tiny elements or an inefficient parser. Metrics should help distinguish those three cases.

## 11. Applied Exercise

A Netty gateway receives TCP with a 4-byte length prefix and a JSON payload that may contain a list of commands. The gateway must handle up to 2,000 concurrent requests. Incoming data may be TCP-fragmented; some clients compress payloads and many devices send commands in batches.

Expected technical requirements: decompressed message max 256 KiB; `commands` list max 100 items; each `command` max 20 properties; object/array depth max 12; strings max 4,096 characters per documented rules. Design the pipeline and describe the check order, error-return points, buffer release strategy, and slow-sender handling.

Questions to answer:

1. If the prefix declares 3 GiB while only 8 bytes have arrived from the network, what should the gateway decide and where?
2. If a 10 KiB compressed payload decompresses to 10 MiB, at which step should it be blocked?
3. If a 200 KiB JSON contains 50,000 empty items, is a byte cap enough protection?
4. If a JSON has depth 13 yet is only 200 bytes, should the mapper build the entire POJO before rejecting?
5. If all 2,000 requests are valid but each client sends continuously, what budgets are needed beyond per-message?
6. A `ByteBuf` is `retain()`ed to parse on an executor and the request times out before the worker runs; who is responsible for `release()` and returning the permit?

A suitable approach checks bytes at framing, limits decompressed output bytes **during decompression**, enforces element/depth quotas inside a streaming parser, and only then maps to objects. Requests exceeding limits must be rejected before entering workers, while valid requests remain subject to admission control, deadlines, and multi-level quotas. Every error branch must have a clear close/continue protocol policy and release buffers with proper ownership.

## API Reference Documentation

- [Netty 4.1 — LengthFieldBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html): length field model, `maxFrameLength`, and `failFast`.
- [Netty 4.1 — HttpObjectAggregator](https://netty.io/4.1/api/io/netty/handler/codec/http/HttpObjectAggregator.html): limit on aggregated HTTP content bytes.
- [Netty 4.1 — WebSocketFrameAggregator](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketFrameAggregator.html): limit on total WebSocket content when assembling fragments.
- [Jackson-core 2.17 — StreamReadConstraints](https://javadoc.io/static/com.fasterxml.jackson.core/jackson-core/2.17.3/com/fasterxml/jackson/core/StreamReadConstraints.html): depth, string, and number limits when reading JSON with a streaming parser.

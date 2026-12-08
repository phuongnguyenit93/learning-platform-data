# Unsafe Serialization and Untrusted Data

## 1. Why Must Data on a Netty Connection Be Treated as Untrusted?

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, we build asynchronous clients/servers with Netty, handling EventLoop, ChannelPipeline, codecs, ByteBuf, TCP/UDP, and TLS. Whenever a server receives a packet or a frame from a peer, that data may be valid input sent by a compliant client, or it may be altered, truncated, wrong-version, oversized, duplicated, or crafted intentionally to make the system misbehave.

For example: an application receives a product lookup request. A legitimate client sends a 4-character ID `A123`. Another client sends a length field claiming a 2 GiB payload; another sends malformed UTF-8; a third sends JSON containing an object type field to force the server to instantiate an unexpected class. If the server trusts the payload completely, failures can occur **before any business code even runs**.

**Serialization** converts data/objects into a representation that can be transmitted or stored, such as bytes, JSON, or Protocol Buffers. **Deserialization** reads that representation back into program values or objects. The deserialization step is especially sensitive because the parser must interpret externally controlled bytes.

The goal of this lesson in the **Protocol Protection** chapter is to design clear trust boundaries: receive bounded bytes, determine valid frames, decode into allowed data structures, validate semantics, authenticate/authorize, and only then invoke business logic. At the same time, the entire process must protect the EventLoop from blocking tasks or unbounded CPU/memory costs.

## 2. What a Peer Can Control

An untrusted peer can actively choose:

- Connection count, frequency, and send cadence; over TCP, a peer can send tiny chunks to stretch frame assembly time.
- Values of the **length field**, protocol version, message type code, ID, offset, element count, and nested data.
- String contents, Unicode characters, JSON keys, metadata, optional fields, and undefined fields.
- Self-declared identity information inside the payload; this information **does not automatically become an authenticated identity**.
- When to close the connection or abandon a message mid-flight.

Even when the transport uses TLS, payloads can still come from an authenticated client that is buggy or malicious. TLS protects transport security and endpoint authentication when properly configured; it does not perform schema validation, content limits, authorization, or guarantee a valid business command.

The right mindset is: **do not trust bytes, do not trust class/type names declared inside bytes, do not trust length, and do not trust parse results before checking business rules**.

## 3. Risk Categories of Unsafe Deserialization

| Risk Category | Mechanism | Possible Consequence |
| --- | --- | --- |
| Arbitrary object instantiation | Peer provides type metadata and library chooses class/constructor automatically | Executes dangerous paths in object graph; worst case can lead to unintended code execution |
| Gadget chain | Existing classes have special behavior during deserialization | Abuses built-in behavior to create unintended side effects |
| Memory exhaustion | Huge length, array, collection, or string; unbounded buffer growth | OOM, direct memory pressure, prolonged GC |
| CPU exhaustion | Deeply nested structures, expensive regex/object creation, repeated parsing | EventLoop stalled, increased latency across many Channels |
| Parser ambiguity | Duplicate field names, multiple encodings for one value, integer overflow, hard-to-canonicalize Unicode | Two components interpret the same payload differently, bypassing checks or misprocessing |
| Logic injection | Syntactically valid values used as file names, SQL, commands, paths, or class names | Broken authorization, unauthorized access, or business-layer injection |
| Version mismatch | Client/server interpret format differently, differing field defaults | Accepting invalid requests or losing compatibility |
| Information leakage | Logging raw payloads or returning detailed stack traces/parser errors | Leaking tokens, personal data, internal structure |

General-purpose object-graph serialization is usually harder to control than a **simple message schema**. Still, switching from Java serialization to JSON/Protobuf does not automatically eliminate all risks: data still needs limits and semantic validation.

## 4. Why Not Decode Arbitrary Java Objects from the Network?

Pattern to avoid at network boundaries:

~~~java
// UNSAFE PATTERN: never use for untrusted input.
ObjectInputStream in = new ObjectInputStream(socket.getInputStream());
Object obj = in.readObject();
// obj can trigger complex behavior during deserialization,
// even before the program checks the expected type.
~~~

`ObjectInputStream.readObject()` can instantiate an object graph based on stream metadata; some classes support deserialization hooks/callbacks or side effects during object construction. Checking `obj instanceof ExpectedType` **after** calling `readObject()` is too late to prevent behavior triggered during deserialization.

In Netty, codecs based on Java serialization such as `ObjectDecoder`/`ObjectEncoder` are not an appropriate choice for accepting arbitrary data from Internet clients. Limiting object stream size is one control layer, yet does not eliminate the risk of instantiating unwanted object graphs/classes.

For Java applications that must process existing serialized data, `ObjectInputFilter` (Java's filtering mechanism) can restrict classes, graph depth, reference counts, and byte/array lengths by policy. This is a **mitigation for legacy systems**; it should not be treated as a license to expose an endpoint accepting arbitrary serialized Java objects. Prefer migrating to explicit message schemas with concrete data types.

Similar traps to audit:

- JSON polymorphism configured to allow input to specify Java class names, such as overly broad default typing or type declarations using class names from input.
- YAML parsers supporting custom tags/constructors that can instantiate classes from untrusted content.
- Other object serialization libraries such as Hessian/Kryo when used with unrestricted class resolution.
- XML parsers if external entity processing or unnecessary dangerous features are enabled; these are parser configuration risks requiring separate control.

Design principle: **clients only send message types defined by the protocol, never requests saying "instantiate class X"**. Select types via an enum code from a server-controlled allowlist.

## 5. Safe Processing Boundaries in Netty

A TCP receive pipeline can flow through these steps:

~~~mermaid
flowchart TD
    A[Socket / TLS bytes] --> B[Connection and receive rate limits]
    B --> C[Frame decoder: length limit]
    C --> D[Schema decoder: version, type, field]
    D --> E[Syntax and semantic validation]
    E --> F[Session authentication and action authorization]
    F --> G[Business handler]
    G --> H[Response encoder]
    C --> X[Reject / close / metric]
    D --> X
    E --> X
    F --> Y[Reject per protocol]
~~~

The exact order depends on the protocol: a separate auth handshake may occur before business messages; TLS termination occurs before application payload handling. However, **low-cost limits** must be applied early enough so abnormal payloads do not force the system to allocate/parse large data.

There are three independent check layers:

1. **Transport/framing:** how many bytes form one frame, is the frame complete, does it exceed limits, what are connection/read timeouts?
2. **Schema/protocol:** which version, which message type, how long is each field, what encoding, are required fields and protocol state valid?
3. **Business/security:** is the sender authenticated, authorized for the action, which tenant owns the ID, does data fit context?

A frame that parses successfully has only cleared part of the barrier. For example, `{"accountId":"B"}` may be valid JSON, yet user A is not necessarily allowed to access account B.

## 6. Blocking Oversized Frames During TCP Assembly

**TCP is a byte stream and does not preserve message boundaries.** One `channelRead()` call may contain half a frame or multiple frames. Never assume one TCP read corresponds to one complete JSON/object.

Example simple binary protocol:

~~~text
0               3  4       5  6 ...
+----------------+----------+---------------------+
| bodyLength: u32| ver: u8  | type: u8 | payload |
+----------------+----------+---------------------+
  4 bytes            1 byte    1 byte    N bytes

bodyLength = 2 + N
totalFrameBytes = 4 + bodyLength
Byte order: network byte order (big-endian).
~~~

A client-controlled 4-byte length field must **not** let the server allocate the declared byte count if that value exceeds the threshold. Set a frame budget upfront, for example:

- `MAX_PAYLOAD_BYTES = 1024`: payload limit for the example framing.
- `MAX_FRAME_BYTES = 4 + 2 + 1024 = 1030`: includes length field and two body header bytes.
- Individual message types have even **stricter** semantic limits, e.g., lookup keys no longer than 64 bytes.

Netty provides `LengthFieldBasedFrameDecoder` to assemble frames by length field and reject frames exceeding the threshold:

~~~java
private static final int MAX_FRAME_BYTES = 4 + 2 + 1024;

pipeline.addLast("frame", new LengthFieldBasedFrameDecoder(
    MAX_FRAME_BYTES, // maxFrameLength: 1030 bytes
    0,               // lengthFieldOffset
    4,               // lengthFieldLength
    0,               // lengthAdjustment
    4                // initialBytesToStrip: strip length field
));
pipeline.addLast("protocol", new StrictBinaryHandler());
~~~

In this configuration, the length field is the **number of body bytes** starting right after the length field itself. The decoder strips the first 4 bytes so the next handler sees `[version][type][payload]`. Offset/adjustment settings must match the actual format accurately. If protocol length includes headers or has a trailer, change the formula and test with boundary frames.

`LengthFieldBasedFrameDecoder` can throw `TooLongFrameException` when receiving an oversized frame. The application must have an error path and close the Channel or apply a clear policy. Do not keep waiting for gigabytes just to find out the payload is invalid. Also, on networks with clients sending bytes very slowly, add a **frame completion deadline**, connection limits, and rate limits; max length alone does not completely stop slowloris.

## 7. Netty Example: Fixed-Type Decoding, Strict UTF-8, and Allowlist

This is a self-contained example at the **protocol layer**; it intentionally avoids Java object deserialization, client-supplied class names, and reflection. Message types are predefined:

- `PING (type=1)`: empty payload, server replies `PONG (type=3)`.
- `LOOKUP (type=2)`: payload is a UTF-8 product key, max 64 bytes, accepting only ASCII characters in `A-Z a-z 0-9 _ -`. The server replies `ACCEPTED (type=4)` to illustrate a response. In a real system, the business handler executes the lookup with authorization checks.
- Any other type, other version, invalid UTF-8, or invalid trailing bytes are rejected.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

final class StrictBinaryHandler extends SimpleChannelInboundHandler<ByteBuf> {
    private static final int VERSION = 1;
    private static final int TYPE_PING = 1;
    private static final int TYPE_LOOKUP = 2;
    private static final int TYPE_PONG = 3;
    private static final int TYPE_ACCEPTED = 4;
    private static final int MAX_KEY_BYTES = 64;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf body) {
        if (body.readableBytes() < 2) {
            ctx.close();
            return;
        }

        int version = body.readUnsignedByte();
        int type = body.readUnsignedByte();
        if (version != VERSION) {
            ctx.close();
            return;
        }

        int remaining = body.readableBytes();

        if (type == TYPE_PING) {
            // PING has no payload; extra bytes are a schema error.
            if (remaining != 0) {
                ctx.close();
                return;
            }
            writeReply(ctx, TYPE_PONG, new byte[0]);
            return;
        }

        if (type == TYPE_LOOKUP) {
            if (remaining < 1 || remaining > MAX_KEY_BYTES) {
                ctx.close();
                return;
            }

            byte[] rawKey = new byte[remaining];
            body.readBytes(rawKey);

            final String key;
            try {
                // By default many APIs replace bad bytes with U+FFFD;
                // for protocol identifiers, malformed data must be rejected.
                CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT);
                key = decoder.decode(ByteBuffer.wrap(rawKey)).toString();
            } catch (CharacterCodingException malformed) {
                ctx.close();
                return;
            }

            if (!validProductKey(key)) {
                ctx.close();
                return;
            }

            // This only confirms the message has a valid schema.
            // A real business handler must also perform authn/authz and
            // use an async service or dedicated pool if lookup is blocking.
            writeReply(ctx, TYPE_ACCEPTED,
                "ACCEPTED".getBytes(StandardCharsets.UTF_8));
            return;
        }

        // Do not trust any unexpected type, including server-only types.
        ctx.close();
    }

    private static boolean validProductKey(String key) {
        if (key.isEmpty() || key.length() > MAX_KEY_BYTES) {
            return false;
        }
        for (int i = 0; i < key.length(); i++) {
            char c = key.charAt(i);
            boolean allowed = (c >= 'A' && c <= 'Z')
                || (c >= 'a' && c <= 'z')
                || (c >= '0' && c <= '9')
                || c == '_' || c == '-';
            if (!allowed) {
                return false;
            }
        }
        return true;
    }

    private static void writeReply(
            ChannelHandlerContext ctx, int type, byte[] payload) {
        // Replies follow the same framing:
        // 4 bytes bodyLength + 1 version + 1 type + payload.
        ByteBuf out = ctx.alloc().buffer(4 + 2 + payload.length);
        out.writeInt(2 + payload.length);
        out.writeByte(VERSION);
        out.writeByte(type);
        out.writeBytes(payload);
        ctx.writeAndFlush(out);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // At the protocol boundary, avoid returning parser internals to clients.
        // Record filtered metrics/logs per system policy.
        ctx.close();
    }
}
~~~

Pay attention to how the pipeline is wired:

~~~java
// Example for TCP over TLS if SslHandler is placed ahead of this.
// Each Channel gets its own decoder/handler instances.
pipeline.addLast("frame", new LengthFieldBasedFrameDecoder(
    4 + 2 + 1024, 0, 4, 0, 4
));
pipeline.addLast("strict", new StrictBinaryHandler());
// Do not attach outbound LengthFieldPrepender in this example,
// because writeReply() already writes the bodyLength field itself.
~~~

In a real system, Netty imports for `LengthFieldBasedFrameDecoder`, bootstrap, and `SslHandler` are added where the pipeline is configured. Attaching an outbound `LengthFieldPrepender` alongside `writeReply()` above would **write the length twice** and corrupt the wire format. Choose **only one** component responsible for adding the length field.

Key takeaways from the example:

1. Frames are bounded **before** entering the business handler; the handler validates schema against fixed version and type.
2. Reads use `readableBytes()` and `readUnsignedByte()`, avoiding reading past remaining bytes. Never allocate from an unbounded length field.
3. Identifiers are decoded with UTF-8 configured to reject invalid bytes, then checked for character set and length; never use received identifiers to select classes or execute commands.
4. `SimpleChannelInboundHandler<ByteBuf>` auto-releases inbound ByteBufs after `channelRead0()`. The example finishes entirely inside the callback so it retains no buffer after the method returns.
5. There are no DB/HTTP/blocking calls on the EventLoop. The `ACCEPTED` reply only illustrates message validity; **it does not prove a lookup or business operation succeeded**.

This is a teaching example, not a full production server: an application still needs TLS/authentication if applicable, frame read deadlines, per-Channel/IP/principal quotas, outbound queue controls, safe audit logs, shutdown handling, and an exact error-response policy. Closing the Channel on invalid input is one choice for the example protocol; other protocols may return a bounded error and then close or allow recovery per contract.

## 8. Structural Checks Are Not Enough: Validate Semantics and State

Data that "can be deserialized" is not necessarily valid. Define the contract for **every** field:

| Check | Example |
| --- | --- |
| Type and version | Accept only version 1, types in allowlist |
| Byte size | Frame max 1030 bytes; key max 64 bytes |
| Numeric range | `quantity` from 1 to 100; check before addition/multiplication to prevent overflow |
| Strings | Define strict UTF-8, max N bytes/chars, and valid character set |
| Collections | Limit element count, depth, per-element size, and total size |
| Required fields | Reject if `requestId` is missing; do not guess |
| Duplicate/unknown fields | Explicit policy: reject, controlled ignore, or negotiation |
| Protocol state | Do not accept business commands before authentication/handshake |
| Authentication | Take identity from verified mechanism, not self-declared client name |
| Authorization | Check permissions per resource/tenant right before operation |
| Replay protection if needed | Request ID, sequence/nonce, deadline, idempotency key |

For example, JSON containing two `"role"` fields with the same name might be read by parser A using the first value while parser B uses the last value. If the gateway and backend interpret them differently, a **parser differential** occurs. In protocols requiring high consistency, configure duplicate-key rejection when supported by the parser, or canonicalize and validate on one consistent representation.

For integers, avoid writing `int total = count * unitSize` and checking afterward because the multiplication may already have overflowed. Validate ranges beforehand or use `Math.multiplyExact`/a sufficiently wide numeric type by design. For binary length fields, parsers must explicitly handle signedness, endianness, and units (bytes vs. element count).

If the protocol supports compression, limit **both pre- and post-decompression sizes**. A tiny compressed payload can expand into massive data; limiting compressed frames alone cannot prevent decompression bombs.

## 9. Are JSON, Protobuf, and Other Formats Completely Safe?

No serialization format automatically makes input trustworthy.

### JSON

JSON is readable and useful for APIs, yet requires:

- Deserializing into **predefined DTOs/schemas**, controlling unknown fields and required fields.
- Avoiding arbitrary class selection based on a JSON type field; if polymorphism is needed, map an enum discriminator to a predefined type allowlist.
- Limiting bytes, depth, string length, field count, element count, and collection sizes before/during parsing per library capabilities.
- Defining duplicate field handling, large numbers, null/defaults, and Unicode consistently across gateway/backend.
- Never using raw JSON directly as templates, SQL, shell commands, file paths, or dynamic class names without contextual checks.

### Protocol Buffers / Schema-First Binary

Schemas fix field numbers, types, and decoding rules, reducing the need for arbitrary class instantiation. However, you still need limits on **serialized size**, recursion depth, repeated field counts, unknown fields, nested messages, and business rules. Unknown fields may be preserved in some processing paths; consider compatibility costs and policies. Never use protobuf as an authorization mechanism.

### YAML, XML, CBOR/MessagePack, and Custom Binary

These formats can still suffer from dangerous parser configurations, overly broad object construction, deep nesting, alias/reference expansion, abnormal lengths, or parser bugs. Enable only needed features and enforce schemas/allowlists with resource limits. Custom binary can be compact and fast, yet requires thorough testing because hand-written parsers easily get length, endianness, signedness, and TCP fragmentation wrong.

**Format selection criteria:** clear schema contract, enforceable resource limits, well-maintained parser, controlled version compatibility, easy measurability/testing, and no requirement for peers to specify arbitrary class names.

## 10. Resource Control: Keep Parsers from Monopolizing the EventLoop

In Netty, one EventLoop usually manages many Channels. One client sending crafted data that keeps a parser busy for 200 ms CPU time slows down all other Channels on that EventLoop. A frame split into tiny chunks can also tie up memory holding assembly state.

Coordinated limit layers are needed:

1. **Per-frame:** max wire bytes, depth, and field count; close/reject malformed frames.
2. **Per-Channel:** in-flight requests, total retained bytes, frame completion time, and message rate.
3. **Per-principal / tenant / IP:** quotas/limiters to keep one party from starving the whole system.
4. **Process-wide:** total connections, heap/direct memory, worker queues, TLS handshakes, pending tasks.
5. **Outbound:** watch `channel.isWritable()` and `WriteBufferWaterMark`; avoid unbounded writes to slow-reading clients.
6. **Downstream:** timeouts, concurrent request limits, circuit breakers when backends are unhealthy.

Do not move every parser to a worker pool and consider the issue solved. If the worker queue is unbounded, the bottleneck merely shifts from the EventLoop to RAM. Simple, bounded, fast parsers can stay on the EventLoop; large/CPU-intensive payloads need bounded worker pools or streaming designs. **Never** call `Future.get()`, `join()`, `Thread.sleep()`, or blocking I/O inside `channelRead()`.

### Separating Parsing from Business Execution

Protocol decoding/validation should do bounded work and produce an immutable DTO. Then:

~~~text
EventLoop: frame -> bounded decode -> validate -> immutable DTO
                                        |
                                        v
                        [submit to worker if business logic is blocking]
                                        |
                                        v
                         callback back to Channel.eventLoop()
                                        |
                                        v
                         authz/state check -> encode/write
~~~

If business logic needs synchronous JDBC, offload to a pool with a bounded queue; post callbacks back to the EventLoop to update Channel state and send replies. Switching threads does not replace in-flight limits and does not guarantee response ordering. For protocols requiring ordering, use request IDs, bounded resequencing, or sequential per-Channel processing.

## 11. ByteBuf and Reference Counting at Trust Boundaries

`ByteBuf` can use reference counting to reduce copies and control direct memory. This brings performance benefits but also lifecycle obligations:

- `SimpleChannelInboundHandler<ByteBuf>` auto-releases the message after `channelRead0()` finishes. Never save a reference into a background task and keep using it without proper copying/retaining.
- To pass bytes to a worker, a simple approach for small frames is **copying into a size-bounded byte[]/immutable DTO**. That is what the example does.
- If `ByteBuf` ownership must be transferred, define a single `retain()` point and a single `release()` point, including on timeouts, executor rejection, Channel close, or task cancellation.
- `retain()` only increments the reference count; it does not make a ByteBuf thread-safe. Avoid having two threads concurrently mutate `readerIndex`/`writerIndex` or the same memory region.
- After `ctx.writeAndFlush(out)`, the outbound ByteBuf is handed over to the Netty pipeline; do not continue modifying or releasing it arbitrarily.
- In tests, use `ReferenceCountUtil.release(...)`/`finishAndReleaseAll()` when messages remain to be freed; watch for `IllegalReferenceCountException` and rising direct memory.

A valid length field also does not guarantee every copy/allocation is safe. Adding header and payload sizes or multiplying count by elementSize must check for overflow and enforce total caps before allocation.

## 12. Authentication, Authorization, and Replay Protection: Distinct Layers from Parsing

A syntactically safe protocol decoder is **not enough** to permit executing arbitrary commands. For instance, `LOOKUP customer/123` may be a completely valid message, yet the peer might only be allowed to view resources of another tenant.

Separate responsibilities:

- **TLS/mTLS:** protects transport and, when properly configured, authenticates machines/peers.
- **Authentication/session:** maps requests to a verified principal, manages expiry and handshake state.
- **Authorization:** checks actions on specific resources using trustworthy data and active policies.
- **Replay protection/idempotency:** if operations have side effects, use request IDs, nonces, sequences, or idempotency keys per protocol; TLS alone does not replace business rules when a request is resent after reconnect.
- **Validation:** applies limits and schema rules before passing data to business logic, even on internal connections.

If an endpoint uses payload signatures, define the **canonical representation** being signed. Avoid having the gateway verify under one parse rule while the backend executes under another, especially with duplicate fields or inconsistent ordering/encoding.

## 13. Protocol Error Management and Safe Observability

Protocol errors should be handled under a **bounded policy**, avoiding turning the error path into a new bottleneck. Connections can be closed on oversized frames or severe structural errors; for unauthorized commands, a protocol-defined error response can be returned and audited.

Avoid:

- Returning stack traces, internal class names, SQL statements, or full payloads to clients.
- Logging raw tokens, personal data, or huge payloads from peers.
- Sending disproportionately large error responses for invalid data (response amplification).
- Retrying parsing forever on the same malformed frame or continuing to synchronize on a misaligned stream.
- Swallowing all exceptions and assuming the request succeeded.

Useful metrics:

| Metric | Purpose |
| --- | --- |
| `invalid_frame_total` by reason | Detect bad lengths, unknown versions, unsupported types |
| `oversized_frame_total` | Identify attacks or non-compliant clients |
| `deserialize_error_total` | Track malformed UTF-8, schema parse errors |
| `validation_reject_total` | Distinguish semantic errors from framing errors |
| `authn_fail_total` / `authz_deny_total` | Detect unauthorized access without leaking sensitive data |
| `parse_duration` p50/p95/p99 | Detect parsers causing CPU load on the EventLoop |
| `inbound_buffer_bytes` / direct memory | Observe memory pressure before/during parsing |
| `channel_close_reason`, EventLoop lag | Correlate bad data with latency and resilience |
| `worker_queue_depth` and reject count | Detect overload when offloading heavy work |

Metric labels must have bounded cardinality; do not put raw user input, request IDs, or full payloads into Prometheus/metric backend labels.

## 14. Testing with EmbeddedChannel and Bounded Fuzzing

`EmbeddedChannel` helps test codecs and handlers without opening real sockets. For the example above, test at minimum:

1. **Valid frame:** `PING` with bodyLength=2, version=1, type=1; verify outbound PONG has correct length field and type.
2. **TCP fragmentation:** feed 1–2 header bytes, then the rest; decoder emits only one complete message, never parses prematurely.
3. **Multiple frames:** send two consecutive frames in one inbound chunk; decoder splits accurately into two messages.
4. **Length limits:** test frames near and above 1030 bytes; oversized frames are rejected/closed per policy.
5. **Missing fields or bad version:** body of 0/1 bytes, unsupported version, unknown type are all rejected.
6. **Malformed UTF-8:** invalid byte sequences, Unicode characters outside the allowlist, empty/over-64-byte keys.
7. **No unintended execution:** payloads containing Java class names, shell strings, or strange JSON are treated solely as data and rejected by schema.
8. **Incomplete frame timeout:** client sends length then stops; application read deadline closes Channel.
9. **Load pressure:** many clients send bad frames, near-limit payloads, tiny chunks; monitor EventLoop lag, direct memory, and closed channels.
10. **Leak check:** verify inbound ByteBufs are released and outbound buffers are consumed/released when tests finish.

Simple test example for the PING frame using `EmbeddedChannel` (Netty/JUnit imports assumed in test file):

~~~java
EmbeddedChannel channel = new EmbeddedChannel(
    new LengthFieldBasedFrameDecoder(1030, 0, 4, 0, 4),
    new StrictBinaryHandler()
);

ByteBuf ping = Unpooled.buffer();
ping.writeInt(2);  // bodyLength: version + type
ping.writeByte(1); // version
ping.writeByte(1); // PING

channel.writeInbound(ping);

ByteBuf pong = channel.readOutbound();
assertNotNull(pong);
try {
    assertEquals(2, pong.readInt());      // bodyLength
    assertEquals(1, pong.readUnsignedByte()); // version
    assertEquals(3, pong.readUnsignedByte()); // PONG
    assertFalse(pong.isReadable());
} finally {
    pong.release();
    channel.finishAndReleaseAll();
}
~~~

This snippet only illustrates the happy decode/response flow; error cases, byte fragments, oversize frames, and operational conditions must be added. At the current STEP 4 stage, test snippets are guidelines and examples, **not yet compiled or run against a repository**.

Fuzzing should generate inputs with bad lengths, incomplete fields, nested data, overflowing numbers, invalid encodings, and interleaved valid/invalid frames; bound test duration/iterations and verify the server does not crash, consume excessive CPU, or leak ByteBufs. Combine with property-based tests for invariants: "decoder emits no message when bytes are missing", "valid message yields exactly one result", "never allocates beyond policy".

## 15. Common Implementation Mistakes and Remedies

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `ObjectInputStream` or `ObjectDecoder` for untrusted peers | Unintended class/object graph instantiation | Replace with DTO/schema-first; legacy systems hardened with strict filters |
| Deserializing JSON into `Object` with typing allowing arbitrary classes | Accepts dangerous type metadata | Map allowlisted type enum to explicit DTOs |
| Using `ByteBuf.readInt()` directly as allocation size | Huge allocation, overflow, OOM | Cap at frame decoder first; check ranges |
| Assuming one `channelRead` is one message | Broken parsing on TCP split/coalesce | Use frame decoder matching wire format |
| Limiting only compressed payload size | Decompression bomb | Cap both decompressed bytes and CPU |
| UTF-8 decoder replaces errors yet still accepts identifier | Creates ambiguous data | Strict UTF-8 and explicit character rules |
| Allowing business execution immediately after parsing | Bypasses authentication/authorization | Check permissions by session and resource |
| CPU-heavy parser on the EventLoop | One peer adds latency to many Channels | Bound work, offload with bounded queue when needed |
| Passing ByteBuf to worker without retain/copy | Use-after-release or data race | Explicit ownership and lifecycle contracts |
| Adding two length encoders at once | Corrupted outbound frame, peer cannot parse | Single place responsible for wire framing |
| Logging raw malformed payload | Secret leakage, exploding log volume | Log sanitized metadata, limit length and rate |
| Swallowing parse errors and continuing on desynchronized frames | Protocol state drift | Define error handling, reject and/or close Channel |

## 16. Scenario Exercise

An IoT gateway uses Netty to receive TCP/TLS frames from 50,000 devices. Each frame contains `deviceId`, `timestamp`, `messageType`, and a list of readings. Legacy firmware sends JSON; newer firmware sends protobuf. The gateway must persist data to storage while rejecting unauthorized devices.

Design the defense boundaries by answering:

1. At which step do you identify the wire format and protocol version to avoid confusing JSON with protobuf? Do they share a port, and if so, what handshake/discriminator is used?
2. How do you limit frame bytes, number of readings, message depth, frame assembly time, and per-Channel in-flight requests?
3. How do you handle a self-declared `deviceId` that differs from the verified TLS/session identity? Where do you check write permissions for a given tenant?
4. When payloads are valid yet the storage backend is slow, how do you avoid blocking the EventLoop and prevent unbounded worker queue growth?
5. If firmware sends huge lengths, JSON with duplicate keys, protobuf with too many repeated fields, or invalid UTF-8, what policy governs the gateway's response?
6. How do you test codecs with `EmbeddedChannel`, run load tests, fuzzing, and monitor direct memory?

**Hints:** choose a clearly defined protocol discriminator/handshake; place framing limits before deserialization; use schema-first parsers and strict validation; map devices to verified principals and check write permissions; offload blocking I/O to bounded pools; apply flow control/backpressure and observe rejection/parse-time/ByteBuf-lifecycle metrics.

## 17. Key Principles to Remember

Data transmitted over a network always crosses a **trust boundary**, even when arriving over TLS, from an internal service, or from a previously credentialed device. In Netty, bound data at the framing layer, deserialize into **predefined types**, validate encoding and schema, and verify session state and business permissions before executing.

Avoid arbitrary deserialization of Java object graphs and any mechanism allowing peers to dictate which class to instantiate. Protect CPU, heap, and direct memory alike: bound size, depth, time, message count, and queues; manage `ByteBuf` reference counting properly; never block the EventLoop. A good parser must both **decode valid messages accurately** and **reject malformed messages in a controlled way** without destabilizing other connections.

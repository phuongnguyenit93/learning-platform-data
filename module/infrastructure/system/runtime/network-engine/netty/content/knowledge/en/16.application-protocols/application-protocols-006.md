# Payload Encoding and Serialization Choices

## 1. From application objects to network bytes

A Netty service receives payment commands from clients. In Java, a command can be modeled as an object:

```java
public record PaymentCommand(
    long requestId,
    String accountId,
    long amountMinor,
    String currency
) {}
```

However, TCP and UDP do not transmit Java objects. They transmit bytes. Before sending, the application must turn the object into a sequence of bytes following an agreed set of rules; the receiver must apply those exact rules to reconstruct the data and validate its meaning.

- **Encoding:** representing data as bytes, such as UTF-8 or Base64.
- **Serialization:** converting data structures/objects into a storable or transmittable representation, such as JSON, Protocol Buffers, CBOR, MessagePack, or Avro.

These two concepts overlap, but they are not synonymous. JSON is a text serialization format; UTF-8 is a character-to-byte encoding. UTF-8 JSON still requires framing so the receiver knows where one message ends.

The lesson **"Payload Encoding and Serialization Choices"** belongs to the **Application Protocols** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module. This module builds asynchronous network clients and servers with Netty, helping learners understand EventLoop, Channel, pipeline handlers, codecs, TCP/UDP, ByteBuf management, reference counting, backpressure, TLS, and EmbeddedChannel testing.

**Principle:** the wire format is a contract between two endpoints. Choose a format based on compatibility, schema requirements, size, performance, debuggability, security, and deployment lifecycle.

## 2. Separating transport, framing, serialization, and business logic

```mermaid
flowchart TB
    A["Transport<br/>TCP byte stream or UDP datagram"]
    B["Framing<br/>Determine message boundaries"]
    C["Serialization / Encoding<br/>JSON, Protobuf, CBOR, binary..."]
    D["Validation<br/>Version, length, schema, permissions"]
    E["Business logic<br/>Command, response, domain"]
    A --> B --> C --> D --> E
```

Example of a JSON message over TCP:

```text
TCP stream:
  [4-byte payload length][{"type":"PING","requestId":7}]

Framing:
  split payload by length prefix

Serialization:
  parse payload bytes into Command

Validation:
  check type, requestId, required fields, and limits

Business:
  process PING and build response
```

Do not let business handlers read length prefixes, decode UTF-8, parse JSON, and execute domain logic inside one method. Layer separation lets you swap serializers without rewriting business logic, test codecs independently of sockets, enforce frame caps, and manage ByteBuf ownership cleanly at codec boundaries.

### 2.1. Serialization does not create TCP boundaries

If a sender calls `writeAndFlush` twice, the receiver must never assume two `channelRead` events will arrive. TCP can coalesce or fragment bytes. Even if every payload is valid JSON, the receiver still needs framing such as a length prefix, delimiter, or explicit stream rules.

### 2.2. UDP preserves datagram boundaries, not schemas

A UDP read returns one datagram. That does not give the payload an automatic schema or make it valid. The application must still specify which bytes represent version, request ID, payload, and checksum if required, while handling lost, duplicate, and out-of-order datagrams.

## 3. Choosing a format based on requirements

| Format | Representation | Strengths | Costs / limits |
| --- | --- | --- | --- |
| UTF-8 Text | Text with grammar | Human-readable, easy to debug | Requires escaping, field, and version conventions |
| JSON | Text object/array/number/string | Broad ecosystem, polyglot | Larger payloads than binary; number/type semantics need care |
| Protocol Buffers | Schema-driven binary | Compact, code generation, schema evolution | Managing `.proto` files, field numbers, generated code |
| CBOR | Binary data model close to JSON | Compact, native byte strings and rich types | Requires profiles/schemas and debugging tools |
| MessagePack | Binary object serialization | Compact, JSON-like data model | Does not provide a full business contract on its own |
| Avro | Binary or JSON with schemas | Writer/reader schemas, suited to event pipelines | Requires schema management and compatibility rules |
| Custom binary/TLV | Application-defined layout | Exact control over size and fields | Spec, testing, and long-term compatibility effort |

No single format wins on every criterion. JSON is easy to debug but does not enforce type safety by itself. Protobuf offers schemas but does not solve authentication, framing, or authorization. Custom binary can be tiny, yet offset or versioning mistakes hurt long-term compatibility.

### 3.1. Decision matrix

| Requirement | Direction to evaluate |
| --- | --- |
| Need debugging with plain-text tools | JSON or text with an explicit grammar |
| Multiple languages, stable schema needed | Protobuf or Avro |
| Compact binary, flexible data model | CBOR or MessagePack |
| Constrained devices, stable protocol | Consider tightly specified custom binary |
| Need schema evolution and unknown fields | Evaluate Protobuf/Avro |
| Need payload signatures | Define a canonical representation |
| Multiple messages over TCP | Choose framing independent of the serializer |

Evaluate on real workloads: messages/second, size distribution, p95/p99 latency, parse CPU, allocation rate, bandwidth, and ease of rolling out new versions.

## 4. Character encoding: UTF-8 and common pitfalls

Java Strings have their own internal representation; wire protocols must specify byte encoding. UTF-8 is typically the right choice for polyglot protocols.

```java
import java.nio.charset.StandardCharsets;

String value = "Netty - tiếng Việt";
byte[] encoded = value.getBytes(StandardCharsets.UTF_8);
String decoded = new String(encoded, StandardCharsets.UTF_8);

if (!value.equals(decoded)) {
    throw new IllegalStateException("Round trip failed");
}
```

Always specify the charset explicitly. Avoid APIs that fall back to the host machine's default charset.

### 4.1. Byte length differs from String.length()

```java
String text = "Aé中";
int javaLength = text.length();
int utf8Length = text.getBytes(StandardCharsets.UTF_8).length;

System.out.println(javaLength); // 3 UTF-16 code units in this example
System.out.println(utf8Length); // 6 bytes
```

Payload limits, length prefixes, and network quotas must measure encoded byte counts, not Java character counts.

### 4.2. Invalid UTF-8

If the protocol requires rejecting malformed UTF-8, use a charset decoder configured to report errors:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

String decodeStrictUtf8(byte[] bytes)
        throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(bytes))
        .toString();
}
```

Client and server must agree on whether to reject or replace invalid sequences. For identifiers, tokens, signatures, or commands, silently replacing bad bytes can cause both sides to interpret different strings.

### 4.3. Unicode normalization

Two visually identical strings can have different code points—for example, precomposed characters versus a base character plus combining mark. If the protocol uses strings as identifier keys, specify normalization such as NFC at the business layer and apply it consistently. Never normalize arbitrary payloads blindly if original bytes must be preserved.

## 5. JSON: observable, but needs a clear contract

JSON fits APIs and systems prioritizing easy debugging:

```json
{
  "version": 1,
  "type": "payment.create",
  "requestId": 7812,
  "amountMinor": 125000,
  "currency": "VND"
}
```

The contract must define required/optional fields, how `null` differs from missing fields, integer vs. decimal numbers, unknown enum handling, whether unknown fields are ignored, charset, max payload, and nesting depth.

### 5.1. Avoid floating-point arithmetic errors for money

Do not use floating point for money when exact precision is required. Instead of transmitting:

```json
{"amount": 1250.75}
```

transmit an integer in minor units:

```json
{"amountMinor": 125075, "currency": "VND"}
```

Or use a decimal string with an explicit grammar and scale. Define rounding rules and decimal places according to business requirements.

### 5.2. JSON does not guarantee schema compatibility

After parsing, validation is still required: valid request ID, supported message type, amount in range, accepted currency, required fields present, and caller authorized to run the command.

### 5.3. Be careful with polymorphic deserialization

Never enable automatic class instantiation from client-supplied type names. In Jackson, avoid enabling broad default typing on untrusted payloads; prefer concrete DTOs, allowlisted subtypes, and strict validation. Network payloads remain untrusted input even over TLS.

## 6. Protocol Buffers: schemas and field numbers

Protocol Buffers uses `.proto` schemas:

```protobuf
syntax = "proto3";

package payments.v1;

message PaymentCommand {
  uint64 request_id = 1;
  string account_id = 2;
  int64 amount_minor = 3;
  string currency = 4;
}
```

Field numbers are part of the wire format. Field names can change under certain rules, but **never reuse a deleted field number**. When retiring a field, reserve both its number and name:

```protobuf
syntax = "proto3";

message PaymentCommand {
  reserved 5, 6;
  reserved "legacy_note";

  uint64 request_id = 1;
  string account_id = 2;
  int64 amount_minor = 3;
  string currency = 4;
  string idempotency_key = 7;
}
```

### 6.1. Key compatibility rules

- Adding a new field with a new number is normally compatible if older readers skip unknown fields per contract.
- Never change a published field number or the wire type of an active field.
- Never silently change a field's units or meaning.
- When removing fields, reserve both number and name.
- Be cautious with `required` in proto2 since it complicates schema evolution.
- Keep existing enum numeric values unchanged; handle new values unknown to older clients.
- Changes to `oneof`, `map`, and `repeated` semantics require checking older reader behavior.

Not every `.proto` edit is compatible just because the code compiles. Use schema-compatibility tools and test writer/reader combinations across versions.

### 6.2. Unknown fields and intermediaries

A parsed and re-serialized Protobuf message can preserve unknown fields in many runtimes/APIs. However, converting through JSON or custom DTOs can drop unknown fields. If a service acts as a proxy or stores and replays messages, test behavior along the actual conversion path.

## 7. CBOR, MessagePack, and Avro

### 7.1. CBOR

CBOR is a binary format supporting integers, byte strings, text, arrays, maps, and more. It helps when a smaller footprint than JSON or direct binary encoding is needed. Still, you must standardize map keys, required fields, integer ranges, timestamps, unknown fields, deterministic encoding if signing is needed, and parser limits.

### 7.2. MessagePack

MessagePack has a JSON-like data model in binary form. It can reduce size and speed up parsing in some workloads. Even so, a map with an `amount` key does not state its unit or whether the field is mandatory. Define a contract/schema and limit depth, item count, and string/binary lengths.

### 7.3. Avro

Avro uses writer and reader schemas to support reading data across schema versions. It suits data pipelines or event streams with centralized schema management. When using Avro over Netty, the application still needs outer framing or an appropriate container format; schema evolution does not replace TCP message boundaries.

### 7.4. Choosing by need

| Requirement | Worth evaluating |
| --- | --- |
| Direct text debugging | JSON |
| Code-generated schema, compact wire format | Protobuf |
| Flexible binary data model | CBOR |
| Compact JSON-like object format | MessagePack |
| Writer/reader schemas for event pipelines | Avro |
| Small protocol, fixed layout | Custom binary/TLV |

Evaluate libraries for version maturity, polyglot support, parser bounds, licensing, debugging tools, and operational support.

## 8. Custom binary and TLV

When a protocol needs tight control over byte layout, you can define a frame:

```text
+---------+---------+-----------+-------------------+
| Version | Type    | Length    | Payload           |
| 1 byte  | 1 byte  | 4 bytes   | Length bytes      |
+---------+---------+-----------+-------------------+
Length: signed/unsigned convention must be explicit.
Byte order: big-endian in this example.
```

A TLV (Type-Length-Value) variant packs multiple fields:

```text
+------+--------+-------------------+
| Type | Length | Value             |
+------+--------+-------------------+
| 1 B  | 2 B    | N bytes           |
+------+--------+-------------------+
| 1 B  | 2 B    | M bytes           |
+------+--------+-------------------+
```

Example writing header and payload:

```java
ByteBuf out = ctx.alloc().buffer(6 + payload.length);
try {
    out.writeByte(protocolVersion);
    out.writeByte(messageType);
    out.writeInt(payload.length);
    out.writeBytes(payload);

    ctx.writeAndFlush(out);
    out = null; // Ownership transferred to outbound pipeline.
} finally {
    if (out != null) {
        out.release();
    }
}
```

This illustrates the ownership pattern. Production code must validate payload, check length against overflow, bound max payload before allocation, and handle errors per the API contract.

### 8.1. Byte order and integer range

Netty ByteBuf defaults to big-endian for methods like `writeInt`/`readInt`. If a protocol chooses little-endian, use the matching APIs and document it in the spec. If length is unsigned 32-bit while Java uses signed `int`, values above `Integer.MAX_VALUE` turn negative. Applications should cap frames much lower and check ranges before casting/allocating.

### 8.2. Unknown TLV fields

Readers need clear rules: skip unknown types if optional and length is valid; reject if critical and unsupported; verify length does not exceed remaining bytes; bound TLV count, total bytes, and nesting depth. Never reuse retired type IDs while old data remains in circulation.

## 9. Framing is independent of serialization

Protobuf or JSON payloads have variable sizes. TCP must know where each message ends. A common solution is a length prefix:

```text
+----------------------+-----------------------------+
| 4-byte payload length| serialized payload bytes    |
+----------------------+-----------------------------+
```

In Netty:

- Inbound: `LengthFieldBasedFrameDecoder` splits frames.
- Payload decoder: parses JSON/Protobuf/CBOR into objects.
- Outbound: payload encoder builds ByteBufs.
- `LengthFieldPrepender` prepends the length prefix.

Example pipeline:

```java
ch.pipeline().addLast(
    sslHandler,
    new LengthFieldBasedFrameDecoder(
        MAX_FRAME_LENGTH, 0, 4, 0, 4),
    new LengthFieldPrepender(4),
    new JsonCommandDecoder(objectMapper, MAX_PAYLOAD_BYTES),
    new JsonCommandEncoder(objectMapper, MAX_PAYLOAD_BYTES),
    new CommandHandler()
);
```

Trace order in both directions:

- Inbound from HEAD to TAIL: TLS decrypt → frame decoder → payload decoder → business.
- Outbound from business backward toward HEAD: payload encoder → length prepender → TLS encrypt → socket.

Consequently, outbound encoders/prependers are placed in reverse relative to inbound decoders. With compression, pair compressor/decompressor in the right directional order and define whether the length prefix counts compressed or uncompressed bytes.

### 9.1. Delimiter framing requires escaping rules

JSON permits whitespace and newlines between tokens. You cannot arbitrarily use LF as a delimiter if senders can pretty-print JSON across lines. Either require one compact JSON document per line or use length-prefixing so framing stays independent of payload characters.

### 9.2. Length prefixes do not stop oversized payloads by themselves

Before allocating or parsing, verify length is non-negative, does not exceed `MAX_FRAME_LENGTH`, does not overflow when adding headers/offsets, and fits channel/server memory budgets.

## 10. Netty JSON codec example

This example uses Jackson `ObjectMapper` and a concrete DTO. Jackson must be included in the build; never enable polymorphic default typing for untrusted payloads.

```java
public record Command(
    int version,
    String type,
    long requestId,
    String payload
) {}
```

Decoder receiving a frame ByteBuf already split by the framing layer:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.DecoderException;
import io.netty.handler.codec.MessageToMessageDecoder;
import java.util.List;

public final class JsonCommandDecoder
        extends MessageToMessageDecoder<ByteBuf> {
    private final ObjectMapper mapper;
    private final int maxPayloadBytes;

    public JsonCommandDecoder(ObjectMapper mapper, int maxPayloadBytes) {
        this.mapper = mapper;
        this.maxPayloadBytes = maxPayloadBytes;
    }

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf frame, List<Object> out) {
        int length = frame.readableBytes();
        if (length == 0 || length > maxPayloadBytes) {
            throw new DecoderException("Invalid JSON payload size");
        }

        byte[] bytes = new byte[length];
        frame.getBytes(frame.readerIndex(), bytes);

        try {
            out.add(mapper.readValue(bytes, Command.class));
        } catch (Exception error) {
            throw new DecoderException("Malformed command JSON", error);
        }
        // Input ByteBuf is auto-released by MessageToMessageDecoder.
    }
}
```

Encoder creating the output buffer:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.MessageToMessageEncoder;
import java.util.List;

public final class JsonCommandEncoder
        extends MessageToMessageEncoder<Command> {
    private final ObjectMapper mapper;
    private final int maxPayloadBytes;

    public JsonCommandEncoder(ObjectMapper mapper, int maxPayloadBytes) {
        this.mapper = mapper;
        this.maxPayloadBytes = maxPayloadBytes;
    }

    @Override
    protected void encode(
            ChannelHandlerContext ctx, Command command, List<Object> out) {
        final byte[] bytes;
        try {
            bytes = mapper.writeValueAsBytes(command);
        } catch (Exception error) {
            throw new EncoderException("Cannot encode command JSON", error);
        }

        if (bytes.length == 0 || bytes.length > maxPayloadBytes) {
            throw new EncoderException("JSON payload exceeds limit");
        }

        ByteBuf encoded = ctx.alloc().buffer(bytes.length, maxPayloadBytes);
        try {
            encoded.writeBytes(bytes);
            out.add(encoded); // Output ownership transfers to outbound pipeline.
        } catch (RuntimeException | Error error) {
            encoded.release();
            throw error;
        }
    }
}
```

Key takeaways:

- Finish configuring `ObjectMapper` before sharing it across channels.
- The decoder copies bytes into `byte[]` and parses; this is an intentional copy with clear ownership.
- `MessageToMessageDecoder` auto-releases accepted inputs; do not call `frame.release()` inside `decode`.
- The encoder allocates output, writes bytes, and calls `out.add(encoded)`.
- If an error occurs before `out.add`, the encoder releases the unhanded-off buffer.
- The outer framing layer adds the length prefix.
- Post-parse validation of version, type, requestId, and payload is still required.

## 11. Protobuf codec example

Suppose `.proto` generates `PaymentCommand`. The decoder can parse a byte array:

```java
import com.google.protobuf.InvalidProtocolBufferException;
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.DecoderException;
import io.netty.handler.codec.MessageToMessageDecoder;
import java.util.List;

public final class ProtobufPaymentDecoder
        extends MessageToMessageDecoder<ByteBuf> {
    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf frame, List<Object> out) {
        byte[] bytes = new byte[frame.readableBytes()];
        frame.getBytes(frame.readerIndex(), bytes);

        try {
            out.add(PaymentCommand.parseFrom(bytes));
        } catch (InvalidProtocolBufferException error) {
            throw new DecoderException("Invalid protobuf payload", error);
        }
    }
}
```

Encoder:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufOutputStream;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.MessageToMessageEncoder;
import java.util.List;

public final class ProtobufPaymentEncoder
        extends MessageToMessageEncoder<PaymentResponse> {
    @Override
    protected void encode(
            ChannelHandlerContext ctx,
            PaymentResponse message,
            List<Object> out) {
        int size = message.getSerializedSize();
        ByteBuf encoded = ctx.alloc().buffer(size, size);
        try {
            message.writeTo(new ByteBufOutputStream(encoded));
            out.add(encoded);
        } catch (Exception error) {
            encoded.release();
            throw new EncoderException("Cannot encode protobuf", error);
        }
    }
}
```

Real applications can serialize to `byte[]` and write to a buffer or use an appropriate output adapter. Bound size before allocation and release un-transferred outputs if encoding fails.

### 11.1. Length-delimited Protobuf differs from TCP framing

Some Protobuf APIs provide length-delimited message helpers, yet TCP remains a byte stream. Agree on who writes and reads the length prefix; never prepend a prefix in both `LengthFieldPrepender` and the serializer when the protocol specifies only one prefix.

## 12. Schema evolution and versioning

Long-lived protocols must serve old clients and new servers concurrently. You cannot force every device to upgrade simultaneously.

### 12.1. Envelope version

```json
{
  "protocolVersion": 2,
  "messageType": "device.telemetry",
  "requestId": 9001,
  "payload": {
    "temperatureMilliC": 24150
  }
}
```

`protocolVersion` versions the wire contract; it differs from application version and individual message schema versions. Do not bump the version solely for adding an optional field when the format has compatibility rules and the contract permits it.

### 12.2. Backward and forward compatibility

- **Backward compatibility:** a new reader reads messages produced by an old writer.
- **Forward compatibility:** an old reader safely handles messages with new fields from a new writer.
- **Breaking change:** a change where one side can no longer understand the wire semantics.

Define a compatibility matrix across client/server version pairs. Test against real released fixtures rather than only two classes compiled from the newest schema.

### 12.3. Optional fields, defaults, and unknown fields

When a new field is absent from an old message, the reader must know what the default means. Never let a Java default accidentally carry business meaning: `0` may be a valid value rather than "unset."

In JSON, distinguish missing fields, `null`, and defaults. In Protobuf, understand field presence semantics per syntax/API version. In TLV, define unknown optional versus critical fields.

### 12.4. Never change a field's meaning in place

If an `amount` field once meant dollars and a newer version treats it as cents, parsing succeeds while business calculations silently corrupt data. Add a new field or a new protocol version; never alter units or semantics silently.

## 13. Deterministic encoding, canonicalization, and signatures

Two payloads representing the same logical data can have different byte representations:

```json
{"a":1,"b":2}
```

and

```json
{"b":2,"a":1}
```

Signing raw JSON bytes directly produces different signatures even for logically equivalent objects. Whitespace, Unicode normalization, number formatting, and map key order all affect wire bytes.

If hashing or signing is required:

1. Specify an exact canonicalization scheme using vetted standards/libraries.
2. Define field/map ordering, number formatting, string escaping, and Unicode rules.
3. Specify byte encoding.
4. Sign the exact agreed canonical bytes.
5. Put version/algorithm/key identifier inside an authenticated envelope.
6. Verify the signature before executing business logic.

Never write a quick "sort keys and stringify" function and treat it as canonical JSON without following a formal standard. For Protobuf as well, do not assume serialization is deterministic across all implementations/versions; enable deterministic serialization mode where supported and required by contract.

TLS protects the connection and authenticates configured peers, but does not replace payload signatures when data needs independent verification after storage or forwarding across multiple systems.

## 14. Compression: saves bandwidth but adds resource risk

Compression shrinks network payloads, especially JSON with repeated keys. However, it costs CPU and introduces decompression bomb risks: small compressed payloads can expand enormously.

Rules:

- Cap post-decompression output size.
- Cap expansion ratio and decompression time if supported by the parser.
- Never allocate using an untrusted uncompressed length before validating.
- Specify whether the length prefix counts compressed or uncompressed bytes.
- Compress only payloads large enough to benefit; tiny messages incur extra overhead.
- Avoid heavy CPU work on the EventLoop; offload with quotas if needed.
- Verify compressor/decompressor order in the pipeline.

With framing and compression, inbound order is typically TLS decrypt → frame decoder → decompressor → payload decoder. Outbound reverses: payload encoder → compressor → frame prepender → TLS. Verify exact order against your chosen APIs.

## 15. Security when deserializing untrusted data

Serialization sits on the untrusted network boundary. Even syntactically valid payloads can be dangerous if the parser allows arbitrary class instantiation, huge allocations, or deeply nested structures.

### 15.1. Avoid Java native serialization for Internet protocols

Never use `ObjectInputStream` to deserialize arbitrary objects from untrusted clients. Java native serialization carries gadget-chain risks and complex object initialization behaviors. If legacy systems force its use, apply strict allowlists, deserialization filters, depth/reference/array caps, and a migration plan. Never choose it as a default for new protocols.

### 15.2. Bound before and after parsing

- Max frame bytes before the serializer reads.
- Max string/byte field length.
- Max array/map/list item count.
- Max nesting depth and field count.
- Max decompressed bytes.
- Parse timeouts and CPU budgets.
- Concurrent request caps per channel and server-wide.

### 15.3. Post-deserialization validation

Parsers only verify syntax. The application must validate message type, version, request ID, required fields, value ranges, command authorization, and sensitive fields. Never execute a command solely because parsing succeeded.

### 15.4. TLS and payload encryption

TLS protects data in transit and can authenticate peers. If data needs protection beyond TLS termination—such as at rest or through untrusted brokers—consider application-layer payload encryption with proper key management, nonces, authentication tags, and rotation. Never invent custom cryptography or reuse nonces in AEAD.

## 16. ByteBuf ownership in serialization codecs

Inbound decoder:

```java
@Override
protected void decode(
        ChannelHandlerContext ctx, ByteBuf frame, List<Object> out) {
    byte[] bytes = new byte[frame.readableBytes()];
    frame.getBytes(frame.readerIndex(), bytes);
    out.add(parse(bytes));

    // MessageToMessageDecoder auto-releases accepted input.
}
```

Outbound encoder:

```java
@Override
protected void encode(
        ChannelHandlerContext ctx, Command command, List<Object> out) {
    byte[] bytes = serialize(command);
    ByteBuf encoded = ctx.alloc().buffer(bytes.length, MAX_PAYLOAD_BYTES);
    try {
        encoded.writeBytes(bytes);
        out.add(encoded); // Ownership transfers to outbound pipeline.
    } catch (RuntimeException | Error failure) {
        encoded.release();
        throw failure;
    }
}
```

Rules:

- Never manually release input in `MessageToMessageDecoder`/`Encoder` when the base class auto-releases accepted input.
- Never add the input itself to `out` without retaining or copying.
- Newly allocated outputs not yet added to `out` must be released if encoding fails.
- Once output ownership transfers to the outbound pipeline, never double-release it.
- With `SimpleChannelInboundHandler<ByteBuf>`, account for auto-release before keeping a buffer past the callback.
- Never push ByteBufs into unbounded worker queues; enforce quotas, cancellation, and cleanup.

### 16.1. Avoid unnecessary copies without sacrificing ownership clarity

Parsing JSON via `byte[]` makes one easy-to-reason-about copy with clear ownership. Some serializers support `InputStream`, `ByteBuffer`, or ByteBuf adapters to avoid copies. Optimize only after profiling; zero-copy paths with tangled ownership often cost more debugging time than the CPU saved.

## 17. Error handling: classify errors by layer

| Error | Example | Typically appropriate response |
| --- | --- | --- |
| Transport | Connection reset, timeout | Close channel or retry per policy |
| Framing | Negative length, oversized frame | Reject frame; typically close connection |
| Encoding | Invalid UTF-8 | Reject per contract |
| Serialization | Malformed JSON, Protobuf parse error | Return protocol error if safe, or close |
| Schema/version | Unsupported version, missing required field | Report compatibility error |
| Validation | Out-of-range amount, invalid type | Reject request |
| Authorization | Principal unauthorized | Reject and audit appropriately |
| Business | Account not found, conflict | Return business response with error code |

Never swallow all errors in `catch Exception` and return `null`. That hides root causes and can turn parse failures into empty commands. Never return stack traces or internal details to clients. Logs should include correlation IDs and diagnostic context without leaking tokens, passwords, or sensitive payloads.

## 18. Testing with EmbeddedChannel

`EmbeddedChannel` is ideal for verifying framing, codecs, and ownership without real sockets. Examples use Jackson, Netty, and JUnit 5.

### 18.1. JSON payload round trip

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class JsonCodecTest {
    @Test
    void encodesAndDecodesCommand() {
        ObjectMapper mapper = new ObjectMapper();
        Command original = new Command(1, "PING", 77L, "hello");

        EmbeddedChannel encoder = new EmbeddedChannel(
            new JsonCommandEncoder(mapper, 4096));
        EmbeddedChannel decoder = new EmbeddedChannel(
            new JsonCommandDecoder(mapper, 4096));

        try {
            assertTrue(encoder.writeOutbound(original));
            ByteBuf encoded = encoder.readOutbound();
            assertNotNull(encoded);

            // writeInbound transfers ownership to decoder.
            assertTrue(decoder.writeInbound(encoded));

            Command decoded = decoder.readInbound();
            assertEquals(original, decoded);
            assertNull(decoder.readInbound());
        } finally {
            encoder.finishAndReleaseAll();
            decoder.finishAndReleaseAll();
        }
    }
}
```

This test feeds payload frames directly without a length prefix. Once `writeInbound` accepts the buffer, the pipeline/decoder owns it; the caller must not release it again.

### 18.2. Reject oversized payloads

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DecoderException;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class JsonPayloadLimitTest {
    @Test
    void rejectsPayloadLargerThanConfiguredMaximum() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new JsonCommandDecoder(new ObjectMapper(), 8));

        try {
            assertThrows(DecoderException.class, () ->
                channel.writeInbound(Unpooled.copiedBuffer(
                    "{\"type\":\"PING\"}", StandardCharsets.UTF_8)));
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

This test invokes the decoder directly on a payload frame with no length prefix. In a full pipeline, the framing decoder must reject frames exceeding `MAX_FRAME_LENGTH` before the JSON decoder runs.

### 18.3. Protobuf schema contract test

```java
@Test
void protobufRoundTripPreservesFields() throws Exception {
    PaymentCommand original = PaymentCommand.newBuilder()
        .setRequestId(42)
        .setAccountId("acct-1")
        .setAmountMinor(2500)
        .setCurrency("VND")
        .build();

    byte[] bytes = original.toByteArray();
    PaymentCommand decoded = PaymentCommand.parseFrom(bytes);

    assertEquals(original, decoded);
}
```

Supplement this with compatibility tests between fixtures emitted by older schema versions and newer readers, rather than relying only on round trips with the same generated code version.

### 18.4. Serialization test matrix

| Case | Expected outcome |
| --- | --- |
| Valid payload | Parses into expected object |
| Invalid UTF-8 | Rejected or handled per policy |
| Malformed JSON | Decoder exception with clear cause |
| Protobuf unknown field | Preserve/discard behavior verified |
| Missing business field | Rejected by validation |
| Unknown enum/type | Fallback or reject policy applied |
| Payload at exact max size | Accepted |
| Payload above max size | Rejected before deep parsing |
| Deeply nested payload | Blocked by depth cap |
| Compression bomb | Blocked by expanded-size/ratio budget |
| Old/new versions | Compatibility matrix verified |
| Duplicate request ID | Handled per idempotency/replay policy |
| Input ByteBuf | Released per ownership |
| Encoder output | Consumer receives valid buffer and releases |
| TLS enabled | Plaintext parsed after TLS handler |
| Partial TCP frame | Waits for full frame before deserialization |

`EmbeddedChannel` does not replace real-socket integration tests, TLS handshake/certificate tests, or memory/CPU load tests.

## 19. Benchmarking and data-driven selection

Never pick Protobuf simply because you heard "it's faster than JSON," or JSON merely for readability. Benchmark representative workloads.

Measure at least: average/p95/max payload sizes, encode/decode throughput, parse CPU, allocated bytes/message, GC pressure, direct/heap memory, p50/p95/p99 latency, wire bytes, unknown-field behavior, and compression/TLS costs.

Benchmarks require warm-up, multiple iterations, representative data, and full-pipeline coverage rather than microbenchmarking one method while ignoring framing, copies, validation, and transport.

### 19.1. Benchmark plan

| Scenario | Purpose |
| --- | --- |
| Compact JSON | Readable baseline |
| Large JSON payloads | Measure parsing and allocation |
| Protobuf on same data | Compare size and CPU |
| CBOR or MessagePack | Compare binary object formats |
| Custom TLV | Evaluate specialized layouts |
| With/without compression | CPU vs. bandwidth trade-off |
| With/without TLS | Encryption and copy overhead |
| Different allocators | Memory footprint and latency |
| High concurrent channels | Contention and event loop lag |

Never extrapolate production capacity from a single payload benchmark; account for concurrency, payload size distributions, connection lifecycles, and backpressure.

## 20. Common design mistakes

**Mistake 1 — Confusing UTF-8 with JSON.** UTF-8 is a character encoding; JSON is a serialization format.

**Mistake 2 — Thinking a serializer frames TCP automatically.** TCP requires delimiters, length prefixes, or an independent framing contract.

**Mistake 3 — Using `String.length()` as byte length.** Always measure length after encoding.

**Mistake 4 — Using Java native serialization for Internet input.** Never deserialize arbitrary objects; pick formats with bounded parsers.

**Mistake 5 — Leaving payloads unbounded before parsing.** Huge frames cause allocation and CPU exhaustion.

**Mistake 6 — Leaving nesting or collection sizes unbounded.** Small payloads can still expand into costly structures.

**Mistake 7 — Using floating point for money.** Use integer minor units or an explicit decimal contract.

**Mistake 8 — Reusing Protobuf field numbers.** Old data gets misinterpreted; reserve deleted numbers.

**Mistake 9 — Assuming JSON field order is fixed.** Payload signing requires formal canonicalization.

**Mistake 10 — Treating TLS as validation.** TLS secures the channel; payloads still need schema validation and authorization.

**Mistake 11 — Compressing without bounding expanded size.** Creates decompression bomb risks.

**Mistake 12 — Ignoring unknown fields/enums.** Breaks compatibility between new clients and old servers.

**Mistake 13 — Encoding to a ByteBuf and releasing after `out.add`.** The outbound pipeline already owns it; double-release causes errors.

**Mistake 14 — Passing a ByteBuf to a worker without retaining/copying.** Inbound handlers may auto-release before the worker reads it.

**Mistake 15 — Running heavy parsers on the EventLoop.** Large/nested payloads stall all channels on that loop; measure and offload with bounds if needed.

**Mistake 16 — Sharing mutable non-thread-safe serializers carelessly.** Verify library thread-safety contracts; finish configuration before sharing or use per-thread instances.

## 21. Wire protocol design checklist

Before publishing a protocol, document:

1. Transport (TCP or UDP) and whether TLS is used?
2. Framing (length-prefix, delimiter, fixed length, or datagram)?
3. Does the length field cover headers or payload only? Which byte order?
4. Which serialization format and charset?
5. Where are schemas, message types, and versions defined?
6. How are required, optional, default, and unknown fields handled?
7. What are integer ranges, decimals, timestamps, enums, and Unicode semantics?
8. What are max frame bytes, max field bytes, max depth, and max collection sizes?
9. Is compression used, and what are decompressed byte/ratio limits?
10. Are signatures/HMACs used, and what is the canonical representation?
11. How do authentication, authorization, replay protection, and idempotency work?
12. What are the error codes and close policies?
13. How are schema evolution and the compatibility matrix tested?
14. Where are ByteBuf ownership and async handoffs managed?
15. Which layers enforce backpressure, pending request quotas, and timeouts?
16. Are cross-language test vectors and legacy version fixtures available?

## 22. Self-check questions and exercises

1. How do encoding and serialization differ? Where do UTF-8 and JSON sit?
2. Why does valid JSON still require framing over TCP?
3. Why must `String.length()` never be used as a UTF-8 length prefix?
4. When is JSON preferable to Protobuf, and vice versa?
5. What role do Protobuf field numbers play, and why reserve deleted fields?
6. Do CBOR and MessagePack define business schemas automatically?
7. What problem do Avro's writer and reader schemas solve?
8. How does TLV enable protocol evolution, and how should unknown critical fields be handled?
9. Why are raw JSON bytes unsuitable for signing without canonicalization?
10. What does TLS protect, and which validations does it not replace?
11. How can a decompression bomb occur even with small compressed frames?
12. Why avoid Java native serialization for arbitrary client objects?
13. In a TLS + length-prefix + JSON pipeline, what are the inbound and outbound orders?
14. How does `MessageToMessageDecoder` manage input ByteBufs?
15. If an encoder allocates a ByteBuf and fails before `out.add`, who must release it?
16. When should you copy a ByteBuf into a byte array for parsing versus optimizing with adapters?
17. How do you test backward/forward compatibility across schema versions?
18. Which metrics should you measure when comparing JSON, Protobuf, CBOR, and custom binary?

**Practice exercise:** define an envelope containing `version`, `messageType`, `requestId`, and `payload`. Implement two codecs for the same command: UTF-8 JSON and Protobuf. Place `LengthFieldBasedFrameDecoder`/`LengthFieldPrepender` outside the payload codecs, write `EmbeddedChannel` tests for round trips, oversized frames, malformed payloads, unknown fields, and ByteBuf ownership. Generate fixtures emitted by an older schema to test newer readers, benchmark small/large payloads with TLS and compression, and measure CPU, allocations, wire bytes, and p99 latency before choosing a production format.

## 23. Key takeaways

**Serialization is the wire-format contract between two endpoints; encoding converts that representation into bytes, and framing defines message boundaries over the transport.** UTF-8, JSON, Protobuf, CBOR, MessagePack, Avro, and custom binary each trade off size, schema rigor, compatibility, debuggability, and processing cost. Clearly specify versions, field semantics, byte order, arithmetic, Unicode rules, unknown fields, payload bounds, and canonicalization if signatures are used. In Netty, order framing and serializers properly in the pipeline, manage ByteBuf ownership at codecs, avoid unbounded deserialization of untrusted input, account for compression/TLS, and control backpressure. Pick formats using compatibility tests and end-to-end benchmarks rather than intuition or isolated microbenchmarks.

# Serializing Data Across Process Boundaries

In a **dataflow** program, one node produces data and other nodes consume it along graph edges. If nodes run inside the same OS process, they can pass an in-memory object or exchange items through an internal queue. However, when two nodes run in **different OS processes**, or on separate machines, the receiver cannot directly use object references from the sender.

To move data across this boundary, the system typically needs:

1. **Serialization:** converting a structured value into a transferable or storable representation, usually a sequence of bytes.
2. **Transport/storage:** delivering bytes over a socket, message broker, file, or RPC protocol.
3. **Deserialization:** reading that representation under an agreed contract to reconstruct meaningful data on the receiving side.

This topic belongs to the **Data and Contracts** chapter of the `DATAFLOW_PROGRAMMING` module. A dataflow system may involve pipelines, stream joins, scheduling, backpressure, and distributed execution; for decoupled parts to coordinate accurately, every edge crossing a process boundary needs an explicit **data transfer contract**.

## 1. Which Boundaries Actually Require Serialization?

Consider a pipeline that receives payments, validates them, and updates statistics:

```mermaid
flowchart LR
    A["A. Receive PaymentEvent<br/>Process 1"] --> S["Serialize"]
    S --> T["Byte channel<br/>Network / Broker"]
    T --> D["Deserialize"]
    D --> B["B. Validate & aggregate<br/>Process 2"]
```

In Java memory, a value might be:

```java
record PaymentEvent(
    String eventId,
    String accountId,
    long amountMinor,
    String currency,
    long occurredAtEpochMillis
) {}
```

A `PaymentEvent` object in process A resides in A's address space. A Java reference pointing into A's memory **has no direct meaning** inside process B. We must turn the value into a representation decodable independently of the sender's memory addresses and object lifecycles.

This also clarifies two easily confused concepts:

- In dataflow models such as **Kahn Process Networks**, a *process* is a **logical** unit of computation, which may be implemented as threads within the same OS process.
- An **OS process boundary** separates programs with isolated address spaces; communication typically requires IPC, RPC, a broker, files, or explicitly coordinated shared memory.

Not every graph edge requires serialization. For instance, `CompletableFuture.thenApply(...)` within the same JVM normally passes objects directly between steps. `Flow.Publisher<T>` and `Flow.Subscriber<T>` in the same JVM can also exchange `T` objects directly. **Serialization appears when a communication boundary requires representation conversion**, such as moving from an in-process pipeline onto RPC or a message broker.

## 2. Distinguishing Values, Representations, and Messages

A business record and its byte form are not the same thing:

```text
Logical value:
PaymentEvent(eventId="EV-42", amountMinor=125000, currency="VND")

Illustrative JSON representation:
{"eventId":"EV-42","amountMinor":125000,"currency":"VND"}

Illustrative binary representation:
[version][eventId-length][eventId-bytes][amount-int64][currency-bytes]...
```

Records with identical semantics can be encoded in many formats. The receiver recovers the right value only if it knows the **format, version, data types, units, and decoding rules**.

| Contract layer | Question to answer | Example |
|---|---|---|
| **Business semantics** | What do the fields mean? | `amountMinor` is in the minor currency unit of `currency` |
| **Schema** | Which fields exist, with what types and requiredness? | `eventId: string`, `amountMinor: int64` |
| **Serialization format** | By what rules are values converted to bytes? | UTF-8 JSON, Protobuf, Avro |
| **Framing** | How are consecutive messages delimited? | 4-byte length prefix, or one broker record per message |
| **Transport** | Where do bytes travel and can they be fragmented? | TCP stream, RPC, message broker |
| **Delivery** | How are duplicates, loss, errors, and ordering handled? | Retry + idempotency by `eventId` |
| **Resource limits** | What are max payload/queue/in-flight sizes? | Frames at most 1 MiB |

**Schemas** describe data shape; **semantics** prevent business bugs. Both sides might read `amount: 125000` yet produce wrong outcomes if one side treats it as VND and the other assumes a converted currency unit.

## 3. Byte Sequences Must Preserve Enough Information to Reconstruct Values

When designing encoders/decoders, establish the following rules clearly.

### 3.1. Numeric Types, Widths, and Byte Order

Integers may be encoded as 32-bit, 64-bit, or variable-length integers. For custom binary encodings, **endianness** must match: for example, Java's `DataOutputStream.writeInt` and `writeLong` use **big-endian** byte order.

If a producer writes a 64-bit `long` while a consumer reads a 32-bit `int`, remaining bytes shift into subsequent fields. For financial events, using `double` for money introduces floating-point precision errors; agree on integer minor units or decimals with fixed scale.

### 3.2. Strings and Unicode

For strings, standardize on **UTF-8** or another agreed encoding. A string's encoded **byte** length can differ from its Unicode character count. For example, a Vietnamese character can occupy multiple UTF-8 bytes.

Therefore, if a `name` field includes a length prefix, specify that it counts **bytes**, not characters. For critical data, decoders should reject invalid UTF-8 rather than silently substituting replacement characters that corrupt keys or identifiers.

### 3.3. Null, Missing Fields, and Default Values

These three cases can carry distinct semantics:

```json
{}
```

```json
{"discount": null}
```

```json
{"discount": 0}
```

An absent field might mean an old producer did not support it; `null` might mean "unknown"; `0` is a concrete valid value. Schemas must define requiredness, optionality, and default computation rules. Never silently coerce every missing value to `0` if doing so changes business behavior.

### 3.4. Timestamps, Units, and Timezones

A timestamp like `1765000000000` does not state whether its unit is **seconds** or **milliseconds**. A string `"2026-12-06 08:15"` omits timezone unless paired with an offset or explicit contract.

Common choices store `occurredAtEpochMillis` as a 64-bit integer from the UTC Unix epoch, or use ISO 8601 strings with explicit timezone offsets. When decoding, never confuse **event time** (when the event actually occurred) with **processing time** (when a process received/handled it).

### 3.5. Lists, Maps, and Composite Types

For arrays, maps, or nested records, specify element counts, element types, key representation, and nesting depth limits. Cyclic object graphs or a single object shared across multiple fields cannot be assumed to "reconstruct identically" just by serializing to JSON. Most codecs transmit **logical values**, not **memory addresses, monitor locks, or in-memory object identity**.

## 4. Framing: Delimiting Individual Messages

A byte channel like TCP provides a **byte stream**, preserving no boundaries between application `send` calls. A single `read` may return half a message, one complete message, or bytes spanning multiple consecutive messages.

```mermaid
sequenceDiagram
    participant P as Producer
    participant N as TCP byte stream
    participant C as Consumer
    P->>N: Write frame A (200 bytes)
    P->>N: Write frame B (120 bytes)
    N->>C: First 50 bytes
    N->>C: Remaining 270 bytes
    Note over C: Reassemble A and B using framing rules
```

An explicit framing rule is therefore required:

- **Length-prefix:** prepend the payload byte length, followed by exactly that many bytes.
- **Delimiter:** use a separator byte/sequence, while escaping or disallowing it inside payloads.
- **Self-delimiting format:** structured codec capable of reading one complete message, if supported by the implementation protocol.
- **Transport-provided message boundaries:** many brokers and RPC frameworks already preserve message frames at the application layer.

Example of framing with a 4-byte length prefix:

```text
[00 00 00 0B] [11-byte payload] [00 00 00 05] [5-byte payload]
       11 bytes                            5 bytes
```

Before allocating memory from a length prefix, the consumer must validate **bounds and maximum allowed size**. Trusting an arbitrary length sent by an untrusted source lets parsers allocate excessive memory or suffer denial-of-service.

A **message broker record** can serve as a logical frame; applications then agree on the record's codec and schema without adding their own length prefix if the broker already preserves message boundaries.

## 5. Choosing a Serialization Format

| Format / representation | Strengths | Trade-offs | Suitable when |
|---|---|---|---|
| **UTF-8 JSON** | Easy to inspect, broad support, debuggable with standard tools | Verbose payloads; numeric/time types and null need tight contracts | APIs, polyglot integration, human readability needed |
| **Protocol Buffers** | Clear schema definitions, compact binary encoding, multi-language codegen | Requires managing `.proto`, field numbers, versions, compatibility rules | Schema-contracted RPC and message streaming |
| **Apache Avro** | Schema-driven data; supports writer/reader schema resolution | Requires schema governance and evolution discipline | Data pipelines, event logs, batch exchange |
| **CBOR / MessagePack** | Binary encoding for general data structures, typically smaller than JSON | Harder to inspect directly; still needs semantic schemas | Compact payloads, constrained devices, binary channels |
| **Custom binary format** | Full control over layout and encoding overhead | Easy to get offsets, endianness, backward compatibility, and security wrong | Constrained protocols with verified special requirements |

No single format is "optimal" for every system. Evaluate **compatibility, measured performance, ecosystem, security, debugging tools, schema registry support**, and upgrade workflows—not just average byte size.

For example, JSON is readable, yet unless `amountMinor` is constrained to safe integer bounds, a JavaScript consumer might lose precision on large `int64` values. With Protobuf, reusing a field number for a new meaning corrupts decoding of old data, requiring disciplined schema maintenance.

## 6. Schema Evolution When Producers and Consumers Deploy Separately

Distributed systems often have windows where new producers and old consumers coexist, or old broker messages remain stored after consumers upgrade.

Check two questions separately:

- **Backward compatibility:** can new consumers read data written by old producers?
- **Forward compatibility:** can old consumers read data written by new producers?

Terminology varies slightly across schema tools; in tests, explicitly state the **producer → consumer direction** to avoid ambiguity.

Example version 1 event:

```json
{
  "eventId": "EV-42",
  "accountId": "AC-7",
  "amountMinor": 125000,
  "currency": "VND"
}
```

Version 2 adds `sourceChannel`:

```json
{
  "eventId": "EV-42",
  "accountId": "AC-7",
  "amountMinor": 125000,
  "currency": "VND",
  "sourceChannel": "mobile"
}
```

If `sourceChannel` is optional with a sensible default and older consumers ignore unknown fields, compatibility is far easier than **changing `amountMinor` from integer to string** or altering an existing field's meaning. Actual compatibility still depends on **codec, schema resolution, and business logic**, and cannot be judged by looking at JSON alone.

| Change | Risk | Mitigation |
|---|---|---|
| Add optional field with clear default | Old reader may reject unknown fields | Test both old and new readers under the exact codec |
| Remove required field | Old consumer may reject messages | Transition/deprecation phase and new schema version |
| Rename field | Name-based or field-number readers may lose data | Use aliases/migration where format supports |
| Change numeric type or currency unit | Decode failure or **decodes with wrong meaning** | New version, new field, explicit conversion |
| Reuse Protobuf field number | Legacy data misread | Keep used numbers intact; mark removed ones `reserved` |
| Change null/default rules | Alters business outcomes | Test with missing-field and null-field messages |

A reliable upgrade workflow typically assigns version/schema IDs, checks compatibility before release, runs **contract tests** across writer/reader pairs, deploys readers supporting the new schema first (when appropriate), and switches writers afterward. For long-lived stored data, verify future readers can still decode historical records.

## 7. Where Can Errors Occur?

```mermaid
flowchart LR
    A["Object A"] -->|Validate| V["Schema / Contract"]
    V -->|Serialize| S["Byte payload"]
    S -->|Transport| T["Channel"]
    T -->|Frame + Decode| D["Object B"]
    D -->|Business logic| O["Result"]
```

Classify errors to choose appropriate handling:

| Detection point | Example failure | Typically suitable handling |
|---|---|---|
| **Validate before serialize** | Blank `eventId`, negative amount | Reject at source, report clear error |
| **Serialize** | Value outside supported range | Fix record/schema or encode under controlled rules |
| **Transport / framing** | Connection dropped, truncated frame, oversized payload | Timeouts, contractual retries, resource bounds |
| **Deserialize** | Unsupported version, invalid UTF-8, missing required field | Dead-letter/quarantine or observable rejection |
| **Business logic** | Payment already processed, suspended account | Apply business rules, idempotency |
| **Ack/commit** | Processing finished but response lost | Redelivery possible; sink must tolerate duplicates |

In particular, **succeeding at serialize/deserialize does not mean business processing succeeded**. A schema-valid message can still represent an invalid transaction. Furthermore, broker **acknowledgment** may confirm only message persistence or delivery, not that a downstream database transaction committed.

## 8. Java 17 Example: Encode/Decode with Version, UTF-8, and Length-Prefix

The following example illustrates a **custom binary protocol** to clarify framing principles. Production applications should prefer proven codecs and protocols wherever suitable.

Message layout:

```text
FRAME:
[4-byte payloadLength][PAYLOAD]

PAYLOAD v1:
[4-byte MAGIC = 0x44464C57]["version": 1 byte]
[4-byte eventIdLength][eventId UTF-8]
[4-byte accountIdLength][accountId UTF-8]
[8-byte amountMinor]
[4-byte currencyLength][currency UTF-8]
[8-byte occurredAtEpochMillis]
```

All numeric fields use **big-endian** via `DataOutputStream/DataInputStream`; string lengths count **UTF-8 bytes**. The example bounds frames to 4096 bytes and text fields to 128 bytes. `decodeFrame` receives a complete frame; assembling bytes across multiple socket reads belongs to the transport layer.

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Objects;

public class DataflowWireDemo {
    private static final int MAGIC = 0x44464C57; // "DFLW"
    private static final int VERSION = 1;
    private static final int MAX_FRAME_BYTES = 4096;
    private static final int MAX_TEXT_BYTES = 128;

    record PaymentEvent(
            String eventId,
            String accountId,
            long amountMinor,
            String currency,
            Instant occurredAt) {}

    static void validate(PaymentEvent event) {
        Objects.requireNonNull(event, "event");
        if (event.eventId() == null || event.eventId().isBlank()
                || event.accountId() == null || event.accountId().isBlank()
                || event.currency() == null || event.currency().isBlank()
                || event.occurredAt() == null || event.amountMinor() <= 0) {
            throw new IllegalArgumentException("Invalid PaymentEvent");
        }
    }

    static void writeText(DataOutputStream out, String value)
            throws IOException {
        byte[] utf8 = value.getBytes(StandardCharsets.UTF_8);
        if (utf8.length > MAX_TEXT_BYTES) {
            throw new IOException("Text field exceeds limit");
        }
        out.writeInt(utf8.length);
        out.write(utf8);
    }

    static String readText(DataInputStream in) throws IOException {
        int length = in.readInt();
        if (length < 0 || length > MAX_TEXT_BYTES || length > in.available()) {
            throw new IOException("Invalid text length");
        }
        byte[] bytes = new byte[length];
        in.readFully(bytes);
        try {
            return StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes))
                    .toString();
        } catch (CharacterCodingException ex) {
            throw new IOException("Invalid UTF-8", ex);
        }
    }

    static byte[] encode(PaymentEvent event) throws IOException {
        validate(event);

        ByteArrayOutputStream payloadBytes = new ByteArrayOutputStream();
        try (DataOutputStream payload = new DataOutputStream(payloadBytes)) {
            payload.writeInt(MAGIC);
            payload.writeByte(VERSION);
            writeText(payload, event.eventId());
            writeText(payload, event.accountId());
            payload.writeLong(event.amountMinor());
            writeText(payload, event.currency());
            payload.writeLong(event.occurredAt().toEpochMilli());
        }

        byte[] content = payloadBytes.toByteArray();
        if (content.length == 0 || content.length > MAX_FRAME_BYTES) {
            throw new IOException("Payload exceeds limit");
        }

        ByteArrayOutputStream frameBytes = new ByteArrayOutputStream();
        try (DataOutputStream frame = new DataOutputStream(frameBytes)) {
            frame.writeInt(content.length); // 4-byte length prefix.
            frame.write(content);
        }
        return frameBytes.toByteArray();
    }

    static PaymentEvent decodeFrame(byte[] frameBytes) throws IOException {
        Objects.requireNonNull(frameBytes, "frameBytes");

        if (frameBytes.length < Integer.BYTES) {
            throw new IOException("Missing length-prefix");
        }

        try (DataInputStream frame = new DataInputStream(
                new ByteArrayInputStream(frameBytes))) {
            int length = frame.readInt();

            // Example receives a complete frame, so check exact byte count.
            if (length <= 0 || length > MAX_FRAME_BYTES
                    || length != frameBytes.length - Integer.BYTES) {
                throw new IOException("Invalid frame length");
            }

            byte[] content = new byte[length];
            frame.readFully(content);

            try (DataInputStream payload = new DataInputStream(
                    new ByteArrayInputStream(content))) {
                if (payload.readInt() != MAGIC) {
                    throw new IOException("Invalid magic header");
                }
                if (payload.readUnsignedByte() != VERSION) {
                    throw new IOException("Unsupported version");
                }

                String eventId = readText(payload);
                String accountId = readText(payload);
                long amount = payload.readLong();
                String currency = readText(payload);
                long epochMillis = payload.readLong();

                if (payload.available() != 0) {
                    throw new IOException("Payload has trailing bytes");
                }

                PaymentEvent event = new PaymentEvent(eventId, accountId,
                        amount, currency, Instant.ofEpochMilli(epochMillis));
                validate(event);
                return event;
            }
        }
    }

    public static void main(String[] args) throws IOException {
        PaymentEvent original = new PaymentEvent(
                "EV-42", "AC-7", 125000, "VND",
                Instant.parse("2026-12-06T08:15:00Z"));

        byte[] frame = encode(original);
        PaymentEvent restored = decodeFrame(frame);

        System.out.println("Frame size: " + frame.length + " bytes");
        System.out.println("Restored accurately: " + original.equals(restored));
        System.out.println(restored);
    }
}
```

Save as `DataflowWireDemo.java`, then run `javac DataflowWireDemo.java` and `java DataflowWireDemo` (Java 17+). The program prints `Restored accurately: true` along with the record contents.

**Demonstrated characteristics:**

- **Version and magic header:** decoder detects wrong-protocol messages or unsupported versions.
- **Length-prefix:** identifies each message's payload boundaries on a byte stream.
- **Strict UTF-8:** decoding fails if bytes do not form valid UTF-8 strings.
- **Bounded lengths:** rejects oversized frames and strings before allocating matching arrays.
- **Explicit time unit:** timestamps encoded as milliseconds since the UTC Unix epoch.
- **Validation:** after decoding, records must still pass business contract checks.

**Example limitations:** `decodeFrame` expects an already-collected *complete frame*. It is not full socket-reading code and omits authentication, encryption, checksums, partitioning, retries, legacy data handling, and multi-version compatibility. `DataInputStream.available()` is safe here only because it wraps a `ByteArrayInputStream` with the full payload; never use `available()` to check whether a complete frame has arrived from a real socket.

## 9. Schema and Contract Testing Across Two Processes

A codec test suite should not merely verify that `decode(encode(x))` returns `x`. That is necessary yet insufficient: if **encoder and decoder share the same misunderstanding**, same-language round-trip tests still pass.

Include these test groups:

1. **Golden payloads:** a reference byte sequence generated by a known encoder and decoded by an independent reader.
2. **Cross-language:** Java producer and Go/Python/JavaScript consumer yield identical values and units.
3. **Compatibility:** producer v1 → consumer v2 and producer v2 → consumer v1 when required by contract.
4. **Boundary values:** empty strings, multi-byte UTF-8, large `long`s, null/optional, maximum sizes.
5. **Malformed payloads:** negative lengths, truncated frames, unknown versions, invalid UTF-8, missing fields, trailing bytes.
6. **Semantics:** timezones, currencies, precision, defaults, identity keys, and ordering.

Example of a critical semantic test: producer sends `125000` with `currency="VND"`; reader must preserve the currency unit. If migrating to `amountDecimal`, define exact conversion rules and historical data handling.

## 10. Retries, Ordering, and Idempotency Sit Outside Serialization

Suppose worker A sends `PaymentEvent EV-42` to worker B. B persists it successfully, but the response is lost, so A resends the same frame.

```mermaid
sequenceDiagram
    participant A as Producer A
    participant B as Consumer B
    participant DB as Database
    A->>B: EV-42 (frame 1)
    B->>DB: Commit EV-42
    DB-->>B: Success
    Note over A,B: Response lost
    A->>B: Retry EV-42 (frame 2)
    B->>DB: Check idempotency key EV-42
    DB-->>B: Already processed; skip duplicate write
    B-->>A: Ack
```

Two frames carrying identical bytes do not make the backend deduplicate automatically. You need **idempotency/deduplication** based on a stable key like `eventId` paired with transactions or uniqueness constraints.

Likewise, **serialization does not guarantee ordering** when messages traverse multiple partitions, retries, or consumers. If per-`accountId` ordering is required, define partition keys, processing order, and handling for late or redelivered messages.

Distinguish four milestones:

```text
Encoded ≠ sent ≠ received/stored by broker ≠ processed and business-committed
```

`CompletableFuture` can represent an RPC call's outcome; completion carries only the meaning defined by the client/RPC. It does not automatically provide cross-process, database-backed exactly-once guarantees.

## 11. How Does Serialization Affect Performance and Backpressure?

When a dataflow edge crosses a network, each element costs CPU to encode/decode, bytes on the wire, and memory for buffers. Common costs include:

- **CPU:** object ↔ bytes conversion, schema checks, compression/decompression.
- **Allocation:** byte arrays, strings, records, and data copies.
- **Network:** actual transmitted bytes, round trips, batching, and headers.
- **Queues/buffers:** when consumers lag, messages wait in the source process, broker, or target process.
- **GC/latency:** objects and byte arrays live longer as queues grow.

For example, suppose a source emits 2,000 events/second, averaging 512 bytes per payload excluding framing and headers:

```text
Payload rate = 2,000 × 512 = 1,024,000 bytes/second
             ≈ 1.02 MB/second (decimal).
```

If a queue holds 10,000 events, payloads alone take about `10,000 × 512 = 5,120,000 bytes` (~4.88 MiB), excluding object overhead, indexes, and transport buffers. Batching reduces per-send overhead, yet increases **batching latency** and the **reprocessing blast radius** when a batch fails.

### When Is Backpressure Needed?

Suppose a producer emits 2,000 events/second while a consumer decodes and processes only 1,500 events/second. Without throttling or dropping data, backlog grows at roughly **500 events/second**. Even with a compact codec, this rate mismatch still causes modeled queue growth without bound.

In Reactive Streams, `Subscriber.request(n)` regulates the number of **`T` elements** the publisher may emit. If `T` is a `byte[]` representing one frame, `request(10)` means at most 10 frames, **not 10 bytes**. If one frame holds an entire batch, bound bytes/records per batch separately; frame-count demand alone does not bound byte volume.

Measure **payload bytes/sec, P95/P99 sizes, serialize/deserialize durations, queue depth, in-flight bytes, retries, and decode failures**. Choose codecs from realistic load and latency targets, not a single sample record's byte count.

## 12. Security and Sensitive Data at Process Boundaries

Payloads arriving from networks or brokers may be malformed or untrusted. Parsers form an **attack surface**, so enforce:

- **Size, count, and depth limits:** reject oversized strings, deeply nested structures, excessive element counts, or payloads that decompress disproportionately.
- **Type and semantic validation:** check schemas, enums, ranges, timestamps, and identifiers; never pass unvalidated data into commands or file paths.
- **Access control and authentication:** verify producers/consumers are authorized to send or receive that data kind.
- **Protection in transit and at rest:** TLS or encryption and access controls suited to the infrastructure.
- **No arbitrary object deserialization:** avoid deserializing untrusted object graphs with Java native serialization or mechanisms allowing unrestricted class loading/execution.
- **Do not log full sensitive payloads:** log schema ID, size, error codes, trace ID, and permitted metadata; mask or omit PII/secrets.

A byte stream with valid framing can still carry a malicious payload in size, type, or semantics. Conversely, TLS encrypting the transport channel **does not replace** source authentication, authorization, or data validation.

## 13. Applying These Principles to a Distributed Pipeline

Consider a payment pipeline running over a broker:

```mermaid
flowchart LR
    P["Producer<br/>PaymentEvent"] --> V["Validate schema"]
    V --> E["Encode + metadata"]
    E --> Q["Broker topic / partition"]
    Q --> D["Decode + version"]
    D --> C["Consumer business logic"]
    C --> DB["Database / Sink"]
```

A `Producer → Consumer` edge contract should document at least:

| Component | Sample decision |
|---|---|
| **Transfer unit** | One `PaymentEvent` per broker record |
| **Schema** | `PaymentEvent.v1`, required fields, defaults |
| **Codec** | Protobuf with published schema ID |
| **Identity** | `eventId` stable across retries |
| **Money unit** | `amountMinor` as `int64` + `currency` |
| **Timestamp** | UTC Unix epoch milliseconds |
| **Partition key** | `accountId` when per-account ordering is needed |
| **Size limit** | At most 1 MiB per message |
| **Delivery** | At-least-once; consumer writes idempotently |
| **Error handling** | Retry transient errors; quarantine unrecoverable decode errors |
| **Compatibility** | Check writer/reader compatibility when upgrading schemas |
| **Backpressure** | Bound in-flight work and queues; monitor lag |
| **Observability** | Trace/correlation ID, latency, size, decode errors |

The table entries are **design templates**, not default broker settings. When attaching metadata like `traceId`, `schemaId`, `contentType`, `encoding`, or `eventId`, decide which belong in **headers** versus **payload**. Both sides must read them consistently; avoid mixing trace IDs with business identity keys.

In stream-joining pipelines, preserve `orderId`, `accountId`, or join keys across encode/decode. If data is partitioned, event-time joins, watermarks, and late-event policies must still be defined at the processing layer rather than left to the codec.

## 14. Self-Check Exercise

A system has two Java processes running on separate machines. A sends `OrderEvent` over a TCP connection; B reads and writes to a database. A uses the format:

```text
[4-byte length][1-byte version][UTF-8 orderId][8-byte amount]
```

During testing, B sometimes reads half a message and sometimes reads two messages in one `read`. After a version bump, some messages are rejected; on timeouts, duplicate orders occasionally appear.

**Questions:**

1. Why cannot a single TCP `read` be assumed to equal one message?
2. Which rule is missing above so B knows where `orderId` ends?
3. What must B check before allocating a byte array from the length prefix?
4. If A adds a new field, can we assume the old version of B can read it?
5. Why do a standard serializer and reliable TCP still fail to prevent duplicate writes on retry?
6. If converting `OrderEvent` to JSON, which monetary and timestamp details must be agreed upon?
7. With `Flow.Publisher<byte[]>`, `request(5)` grants permission to receive at most how many **elements**?

**Suggested Answers:**

1. TCP provides a byte stream; data may be split or coalesced across reads. B must reassemble frames using the length prefix.
2. You need an `orderId` length prefix, an escaped delimiter, or a self-delimiting schema; knowing UTF-8 and total frame length alone is not enough to separate variable-length fields reliably.
3. Verify length is positive, below the configured maximum limit, does not overflow, and satisfies protocol invariants.
4. No. Compatibility must be tested against the codec, schema, and old reader; unknown-field handling depends on format and configuration.
5. B may commit and lose the response, causing A to resend; `eventId`/idempotency and proper commit/ack contracts are needed.
6. Specify numeric types (avoiding precision loss), minor units, currency codes, null/default interpretation, and timestamp formats with explicit timezone/units.
7. At most **5 `byte[]` elements**, not 5 bytes. Individual element sizes must be bounded separately.

### Key Takeaways

**Serialization** converts structured data into a representation transferable across process boundaries; **framing** defines message boundaries; **schemas and semantic contracts** let both sides reconstruct identical values. Running a distributed dataflow pipeline accurately also requires explicit version compatibility, payload bounds, error and retry policies, ordering, idempotency, backpressure, and security. Getting bytes across the network is only part of the problem: what matters more is that **the receiver understands and processes the exact same data accurately**.

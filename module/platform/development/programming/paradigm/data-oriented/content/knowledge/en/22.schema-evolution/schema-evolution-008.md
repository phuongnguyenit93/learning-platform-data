# Unknown Variants and Preserving Unrecognized Data

A learning platform uses events to update progress, issue certificates, and send notifications. A new service version begins emitting `CertificateRevoked`, yet an older consumer still running only knows `ProgressAdded` and `TitleChanged`. What should the older consumer do upon encountering **an unknown variant**?

If it coerces the new variant into `ProgressAdded`, it can corrupt state. If it drops the event, it can lose data needed for forwarding or reconciliation. If it keeps raw bytes and automatically executes them upon upgrade, it can trigger unintended side effects. This is a core **schema evolution** problem: distinguishing **unrecognized data** from **invalid data**, and deciding whether to retain, forward, quarantine, or reject under an explicit contract.

In **Data Oriented Programming (DOP)**, we represent data with explicit variants, versioned contracts, and clear mutation boundaries. In distributed systems, we cannot assume every producer, consumer, queue, database, and archive upgrades at the same instant. Consequently, systems often need to **read under control, preserve what is not yet understood, and avoid losing meaning later**.

This lesson belongs to the **Schema Evolution** chapter of the **DATA_ORIENTED_PROGRAMMING** module. We will model known and unknown variants, analyze payload preservation in JSON and binary wire formats, write a **Java 17** demonstration of byte-preserving round-trips, and examine security, memory ownership, batching, ECS, and compatibility test plans.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **unknown variant**, **unknown field**, **unknown enum value**, **unsupported schema version**, and **malformed input**.
2. Choose clear policies for unrecognized data: reject, quarantine, store intact, or forward opaquely.
3. Design algebraic data types with an explicit `Unknown` branch rather than assigning a default variant.
4. Distinguish **preserving logical meaning**, **preserving unknown fields**, and **preserving exact wire bytes**.
5. Design envelopes with a **type discriminator**, framing version, payload length, and resource bounds.
6. Know when a parser can **skip a variant** using a length field, and when it must reject.
7. Implement a Java 17 **sealed interface** with known records and an opaque class performing defensive copies.
8. Execute a decode–store–encode cycle without losing bytes of an unknown variant within the same wire protocol.
9. Never reinterpret a **known type with malformed payload** as `Unknown` to bypass validation.
10. Evaluate retention, signatures, replay, authorization, observability, performance, and migration before enabling forward compatibility.

## 2. "Unknown" Means Different Things

Consider a message from a new producer:

```json
{
  "eventId": 7301,
  "kind": "CertificateRevoked",
  "payload": {
    "certificateId": 556,
    "reason": "EXPIRED"
  }
}
```

An old consumer may not understand `CertificateRevoked`, yet still understands the **envelope**: `eventId`, `kind`, `payload`. That is an **unknown variant**.

Conversely, if `kind` is still `ProgressAdded` with an added field:

```json
{
  "eventId": 7302,
  "kind": "ProgressAdded",
  "payload": {
    "delta": 3,
    "originDevice": "mobile"
  }
}
```

then `originDevice` is an **unknown field inside a known variant**.

If a consumer knows `SetVisibility` and field `mode`, yet `mode` carries a new value `FOLLOWERS_ONLY`, that is an **unknown enum value**.

If bytes fail JSON parsing or a binary frame has an invalid length, that is **malformed input**—not a valid variant awaiting a newer release.

### 2.1. Comparison Table

| Situation | What does the old consumer understand? | Appropriate behavior |
| --- | --- | --- |
| Unknown variant | Envelope and type code, not payload | Retain opaquely / forward / quarantine depending on role |
| Unknown field | Variant, not one extra field | Preserve extension field or reject if risky |
| Unknown enum | Field, not the new domain value | Explicit `UnknownValue` or fail-closed |
| Unsupported frame version | Unsure how to read outer structure | Reject / quarantine bounded raw bytes |
| Known variant, bad payload | Knows schema, data violates it | **Reject**; never masquerade as Unknown |
| Truncated/corrupt frame | Insufficient bytes to determine boundaries | **Reject**; never guess remainder |
| Unknown business ID | Decodes cleanly, entity missing | Business validation/reconciliation, not unknown variant |

**Principle:** treat a payload as "opaque yet retainable" only when the **outer envelope is sufficiently validated to know exact boundaries and identity**.

## 3. Why Do Systems Encounter Future Variants?

Multi-service upgrades occur staggered over time:

```text
T0: Producer v1       -> Consumer v1
T1: Producer v2       -> Consumer v1
T2: Producer v2       -> Consumer v2
T3: Replay v1 message -> Consumer v2
```

During T1, Consumer v1 can receive variants known only to Producer v2. When replaying logs at T3, newer consumers must still understand or convert legacy data.

Sources of mismatch:

- Staged rollouts and single-service rollbacks.
- Queues holding messages across releases.
- Files/snapshots written years earlier.
- Unupgraded mobile clients.
- One tenant enabling a feature before others.
- Batch consumers processing data from multiple producers.
- Plugins or partners with independent release schedules.
- Restoring old backups.
- Multiple services reading one event stream without needing to understand every event type.

### 3.1. Forward vs. Backward Compatibility

**Backward compatibility** (depending on role definitions): a new reader reads data written by an old writer.

**Forward compatibility:** an old reader handles data from a new writer safely.

Never attach labels like "backward" or "forward" without stating **which writer version, which reader version, and whether the expected action is reading for interpretation, storage, or forwarding**.

Example:

```text
Reader v1 + Writer v2:
  parse v1-compatible envelope       -> possible
  understand new kind                -> no
  preserve and forward new kind      -> possible if protocol supports
  execute new kind                   -> no
```

**Safe forwarding does not imply safe processing.**

## 4. Mental Model: Open Sum Type at the Boundary

A closed set of variants in code can be expressed as a sum type:

```text
EventBody =
    ProgressAdded(delta)
  | TitleChanged(title)
```

In Java 17, expressed with `sealed interface` and `record`:

```java
sealed interface EventBody
        permits ProgressAdded, TitleChanged {
}

record ProgressAdded(int delta) implements EventBody {}

record TitleChanged(String title) implements EventBody {}
```

Sealed types let the compiler and reader see known alternatives. Yet an **evolving protocol** can introduce new kinds for which the running binary has no class.

To handle unrecognized variants, the data model at the **trust boundary** can deliberately reserve a branch:

```text
EventBody =
    ProgressAdded(delta)
  | TitleChanged(title)
  | UnknownVariant(typeCode, rawPayload)
```

`UnknownVariant` is a **valid data value at the transport level**, yet must not be treated as a **valid executable business command**.

### 4.1. Two Distinct Type Layers

An important design separation:

```text
DecodedEnvelope
  = KnownEvent | UnknownVariant
        |
        v
ValidatedExecutableCommand
  = only recognized variants,
    authorized, satisfying business constraints
```

Never force every `DecodedEnvelope` into `ExecutableCommand`.

A consumer dedicated to **progress aggregation** may reject or quarantine `UnknownVariant`. A consumer acting as an **event relay** may need to keep the payload intact and forward it without understanding it.

Consumer role dictates policy, not data types alone.

## 5. Three Levels of "Preserving Data"

The word "preserve" causes confusion because it has at least three levels.

### 5.1. Preserving Understood Meaning

Suppose JSON:

```json
{"kind":"ProgressAdded","payload":{"delta":3}}
```

After parsing and re-encoding, a consumer might alter whitespace or field order:

```json
{
  "payload": {"delta": 3},
  "kind": "ProgressAdded"
}
```

Same logical meaning for compliant parsers, **different bytes**.

### 5.2. Preserving Unknown Fields in an Intermediate Model

A consumer understands `delta` while retaining extras:

```json
{
  "kind": "ProgressAdded",
  "payload": {
    "delta": 3,
    "originDevice": "tablet"
  }
}
```

When re-serialized, `originDevice` survives, yet field order, whitespace, and numeric formatting may change. That is **field-level preservation**, not guaranteed bytewise preservation.

### 5.3. Preserving Raw Bytes

A consumer stores a payload blob:

```text
typeCode = 700
rawPayload = [0x00, 0xFF, 0x80, ...]
```

It never parses the payload, and when re-emitting in the same format, emits **those exact saved bytes**.

This level is useful for relays/archives or reprocessing after upgrades. Yet it requires managing:

- Outer frames and metadata.
- Whether original bytes came from an authenticated source.
- Size limits and retention.
- Buffer ownership/lifetimes.
- Whether signatures/hashes bind over the whole frame or only the payload.
- Whether re-encoding headers keeps the entire frame bitwise identical.

**Preserving raw payload does not automatically preserve the entire wire frame** if headers are normalized or protocols have padding, field ordering, checksums, or added metadata.

## 6. Never Masquerade as a Default Variant

An anti-pattern:

```java
switch (kind) {
    case "ProgressAdded" -> addProgress(payload);
    case "TitleChanged" -> changeTitle(payload);
    default -> addProgress(payload); // Severe bug.
}
```

An unknown value could be an action with the **opposite effect**, such as revoking a certificate or locking an account. Falling back to an existing variant creates unauthorized side effects.

Similarly:

```java
enum Visibility {
    PUBLIC,
    PRIVATE
}
```

If a new producer sends `OWNER_ONLY`, an older reader **must not default** to `PUBLIC` just to keep parsing.

### 6.1. Explicit Policy

Clean handling classifies outcomes:

```text
Known, valid, authorized
    -> eligible to execute

Unknown, valid envelope
    -> store opaque / forward / quarantine / reject

Known, invalid payload
    -> reject

Unknown, invalid envelope
    -> reject

Unauthorized
    -> reject regardless of known/unknown
```

**Unknown is a named state**, never a hidden `null` or default enum.

## 7. When Is Preserving Unknown Reasonable?

Different components have different needs:

| Component | Preserve unknown? | Execute unknown? | Reason |
| --- | --- | --- | --- |
| Event relay | Often considered | No | Avoid losing bytes while forwarding |
| Event archive | Possible, bounded | No | Enables replay/migration |
| Schema gateway | Per compatibility contract | No, unless understood | Preserves wire data/extensions |
| Analytics dashboard | May skip with telemetry | No | Aggregates known types only |
| Command executor | Usually reject/quarantine | **No** | Unknown side effects |
| Authorization service | Usually fail-closed | **No** | Unknowns may affect permissions |
| Audit log | Consider bounded storage | No | Traceability and forensics |
| ECS/network sync | Only if defined by protocol | Never write to unknown component | Prevents state corruption |

**There is no "always preserve" rule.** Legal constraints, privacy rules, or DoS defenses may require rejecting or stripping unknowns right at the boundary.

### 7.1. Preserving Unknown Does Not Mean "Ignore"

Three very different behaviors exist:

- **Ignore and drop:** do not store, do not forward.
- **Preserve without interpreting:** retain data and metadata intact.
- **Interpret via fallback:** usually dangerous without a contract.

API docs must state explicitly which one applies.

## 8. Skipping Unknown Requires Framed Boundaries in Wire Formats

In binary protocols, parsers must know a new variant's payload length to skip over it without understanding its internals.

Example type-length format:

```text
| kind:uint16 | payloadLength:uint32 | payload:bytes |
```

When `kind=700` is unrecognized, a reader can still:

1. Read `kind`.
2. Read `payloadLength`.
3. Verify `payloadLength <= MAX_PAYLOAD`.
4. Verify enough bytes remain.
5. Copy payload into an opaque value or retain a view per ownership contract.
6. Avoid parsing inner fields.
7. Proceed to the next frame.

If a format is simply a sequence of fields **without tags/lengths or clear delimiters**, old consumers cannot find where a new variant ends. "Skipping unknown" is then **impossible**.

### 8.1. Envelope and Payload Are Two Separate Contracts

Design:

```text
Envelope version = 1
  eventId
  typeCode
  payloadLength
  payloadBytes
```

A new producer can emit `typeCode=700` while the **envelope format remains v1**. Old readers parse the envelope and retain the unknown body.

However, if the producer alters header layout, endianness, or field sizes in **envelope version 2**, v1-only readers cannot reliably locate payload boundaries. **Reject unsupported envelope versions** or quarantine the **entire raw frame** under bounded outer transport rules—never try parsing with the v1 layout.

## 9. Safety Rules Before Storing Opaque Data

An unknown payload is still **untrusted bytes**. Enforce bounds immediately:

- `maxFrameBytes`.
- `maxUnknownPayloadBytes`.
- `maxUnknownRecordsPerBatch`.
- `maxUnknownBytesInQueue`.
- `maxOpaqueStorageBytesPerTenant`.
- `maxRetentionAge`.
- `maxParseTime` and read deadlines.
- Policies verifying which sources/tenants may use new event types.

Never do:

```java
int length = input.getInt();
byte[] opaque = new byte[length];
```

without first validating `length` and remaining available bytes.

### 9.1. Unknown Is Not a License for Unbounded Payloads

If every known event is capped at 64 bytes while unknown variants allow 2 GiB, attackers can exploit the forward-compatibility path to bypass normal limits.

Unknown limits must be **finite and deliberate**. Large payloads belong in dedicated streaming/blob stores with quotas rather than header-driven array allocations.

### 9.2. Separate Structural Validation From Semantic Validation

For an unknown variant, old readers **cannot validate internal fields**. Yet they must still verify:

- Framing/magic/version.
- Length bounds.
- Envelope identifiers.
- Source authentication where applicable.
- Quotas and lifetimes.
- That type code does not fall into illegal reserved ranges.

Never claim an opaque payload is "fully business-validated."

## 10. Representing Known and Unknown in Java 17

Java 17 provides `sealed interface`, `record`, `instanceof` pattern matching, and stable `ByteBuffer`.

One model:

```java
sealed interface Body
        permits CountAdded, TitleChanged, OpaqueVariant {
}

record CountAdded(int delta) implements Body {}

record TitleChanged(String title) implements Body {}

final class OpaqueVariant implements Body {
    private final int typeCode;
    private final byte[] payload;

    // Constructor must validate and clone payload.
}
```

**Why not use `record Unknown(byte[] payload)`?** A record with a `byte[]` component is not **deeply immutable**. Callers can mutate the array after construction or through the generated accessor.

An opaque value meant to stay stable across retries, forwarding, or hashing needs **defensive copying** or an equivalent immutable representation/ownership protocol.

### 10.1. Invariants of `OpaqueVariant`

We enforce:

```text
3 <= typeCode <= 65535
0 <= payload.length <= MAX_PAYLOAD_BYTES
payload is exclusively owned by OpaqueVariant
callers cannot mutate the internal backing array
```

Type codes in this example reserve:

```text
type 0: reserved
type 1: CountAdded
type 2: TitleChanged
type 3..65535: future/unknown
```

A future release may assign meaning to `700`. Old readers **do not know** what it means, yet know how to wrap and forward it.

### 10.2. Avoid Masking a Corrupted Known Type

If `typeCode=1` means `int32 delta > 0` yet the frame carries only 3 payload bytes, the decoder must reject it.

**Never** say "decoding `CountAdded` failed, so wrap it in `OpaqueVariant`." That turns invalid data of a **known type** into an accepted unknown, masking tampered payloads or producer bugs.

## 11. Complete Java 17 Example: Binary Envelope With Opaque Variants

We define an illustrative protocol **DVP1** (*Data Variant Protocol v1*):

```text
Header, BIG_ENDIAN, 19 bytes total:
  magic           int32    4 bytes  "DVP1"
  envelopeVersion uint8    1 byte   must equal 1
  eventId         int64    8 bytes  > 0
  typeCode        uint16   2 bytes  1..65535
  payloadLength   int32    4 bytes  0..256

Payload:
  typeCode = 1:
      delta       int32, must be > 0

  typeCode = 2:
      title       UTF-8, 1..64 bytes, strict decode

  typeCode = 3..65535:
      opaque bytes, uninterpreted

MAX_PAYLOAD_BYTES = 256
MAX_FRAME_BYTES = 19 + 256
```

This protocol carries **exactly one event per frame**, without compression, checksums, or signatures. Header v1 has fixed size and each payload is capped at 256 bytes. These constants are example choices, not universal DOP parameters.

### 11.1. Sample Program

Save as **`UnknownVariantDemo.java`**, compile with JDK 17 or newer:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Objects;

public final class UnknownVariantDemo {
    private UnknownVariantDemo() {}

    private static final int MAGIC = 0x44565031; // DVP1
    private static final int ENVELOPE_VERSION = 1;
    private static final int TYPE_COUNT_ADDED = 1;
    private static final int TYPE_TITLE_CHANGED = 2;

    private static final int HEADER_BYTES =
            Integer.BYTES + Byte.BYTES + Long.BYTES
                    + Short.BYTES + Integer.BYTES; // 19

    private static final int MAX_PAYLOAD_BYTES = 256;
    private static final int MAX_TITLE_BYTES = 64;
    private static final int MAX_FRAME_BYTES =
            HEADER_BYTES + MAX_PAYLOAD_BYTES;

    private static final ByteOrder ORDER =
            ByteOrder.BIG_ENDIAN;

    public sealed interface Body
            permits CountAdded, TitleChanged, OpaqueVariant {
    }

    public record CountAdded(int delta) implements Body {
        public CountAdded {
            if (delta <= 0) {
                throw new IllegalArgumentException(
                        "delta must be positive"
                );
            }
        }
    }

    public record TitleChanged(String title) implements Body {
        public TitleChanged {
            if (title == null || title.isBlank()) {
                throw new IllegalArgumentException(
                        "title must not be blank"
                );
            }
            if (title.codePoints()
                    .anyMatch(Character::isISOControl)) {
                throw new IllegalArgumentException(
                        "title contains control characters"
                );
            }

            int byteCount = encodeUtf8(title).length;
            if (byteCount < 1
                    || byteCount > MAX_TITLE_BYTES) {
                throw new IllegalArgumentException(
                        "title too long in UTF-8 bytes"
                );
            }
        }
    }

    public static final class OpaqueVariant implements Body {
        private final int typeCode;
        private final byte[] payload;

        public OpaqueVariant(
                int typeCode, byte[] payload
        ) {
            if (typeCode <= TYPE_TITLE_CHANGED
                    || typeCode > 0xFFFF) {
                throw new IllegalArgumentException(
                        "Invalid unknown typeCode"
                );
            }
            Objects.requireNonNull(payload, "payload");

            if (payload.length > MAX_PAYLOAD_BYTES) {
                throw new IllegalArgumentException(
                        "Opaque payload too large"
                );
            }

            this.typeCode = typeCode;
            this.payload = payload.clone();
        }

        public int typeCode() {
            return typeCode;
        }

        public int byteCount() {
            return payload.length;
        }

        // Prevent callers from gaining write access to internal array.
        public byte[] payloadBytes() {
            return payload.clone();
        }

        @Override
        public String toString() {
            // Never dump arbitrary raw bytes into logs.
            return "OpaqueVariant[typeCode=" + typeCode
                    + ", bytes=" + payload.length + "]";
        }
    }

    public record Event(
            long eventId, Body body
    ) {
        public Event {
            if (eventId <= 0) {
                throw new IllegalArgumentException(
                        "eventId must be positive"
                );
            }
            Objects.requireNonNull(body, "body");
        }
    }

    private record EncodedBody(
            int typeCode, byte[] payload
    ) {}

    public enum Handling {
        PROCESS_KNOWN,
        STORE_OR_FORWARD_ONLY
    }

    public static Handling classify(Event event) {
        Objects.requireNonNull(event, "event");

        return event.body() instanceof OpaqueVariant
                ? Handling.STORE_OR_FORWARD_ONLY
                : Handling.PROCESS_KNOWN;
    }

    private static byte[] encodeUtf8(String value) {
        try {
            ByteBuffer encoded = StandardCharsets.UTF_8
                    .newEncoder()
                    .onMalformedInput(
                            CodingErrorAction.REPORT
                    )
                    .onUnmappableCharacter(
                            CodingErrorAction.REPORT
                    )
                    .encode(CharBuffer.wrap(value));

            byte[] data = new byte[encoded.remaining()];
            encoded.get(data);
            return data;
        } catch (CharacterCodingException e) {
            throw new IllegalArgumentException(
                    "Invalid Unicode string", e
            );
        }
    }

    private static String decodeUtf8(byte[] bytes) {
        try {
            return StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(
                            CodingErrorAction.REPORT
                    )
                    .onUnmappableCharacter(
                            CodingErrorAction.REPORT
                    )
                    .decode(ByteBuffer.wrap(bytes))
                    .toString();
        } catch (CharacterCodingException e) {
            throw new IllegalArgumentException(
                    "Invalid UTF-8 payload", e
            );
        }
    }

    private static EncodedBody encodeBody(Body body) {
        if (body instanceof CountAdded added) {
            byte[] bytes = ByteBuffer
                    .allocate(Integer.BYTES)
                    .order(ORDER)
                    .putInt(added.delta())
                    .array();

            return new EncodedBody(
                    TYPE_COUNT_ADDED, bytes
            );
        }

        if (body instanceof TitleChanged renamed) {
            return new EncodedBody(
                    TYPE_TITLE_CHANGED,
                    encodeUtf8(renamed.title())
            );
        }

        if (body instanceof OpaqueVariant unknown) {
            return new EncodedBody(
                    unknown.typeCode(),
                    unknown.payloadBytes()
            );
        }

        throw new IllegalArgumentException(
                "Unsupported Body"
        );
    }

    public static byte[] encode(Event event) {
        Objects.requireNonNull(event, "event");

        EncodedBody part = encodeBody(event.body());
        byte[] payload = part.payload();

        if (payload.length > MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException(
                    "Payload exceeds limit"
            );
        }

        int length = Math.addExact(
                HEADER_BYTES, payload.length
        );

        ByteBuffer output = ByteBuffer
                .allocate(length)
                .order(ORDER);

        output.putInt(MAGIC);
        output.put((byte) ENVELOPE_VERSION);
        output.putLong(event.eventId());
        output.putShort((short) part.typeCode());
        output.putInt(payload.length);
        output.put(payload);

        return output.array();
    }

    public static Event decode(byte[] frame) {
        Objects.requireNonNull(frame, "frame");

        if (frame.length < HEADER_BYTES
                || frame.length > MAX_FRAME_BYTES) {
            throw new IllegalArgumentException(
                    "Invalid frame size"
            );
        }

        ByteBuffer input = ByteBuffer
                .wrap(frame)
                .order(ORDER);

        int magic = input.getInt();
        int version = Byte.toUnsignedInt(input.get());
        long eventId = input.getLong();
        int typeCode =
                Short.toUnsignedInt(input.getShort());
        int payloadLength = input.getInt();

        if (magic != MAGIC
                || version != ENVELOPE_VERSION) {
            throw new IllegalArgumentException(
                    "Unsupported envelope"
            );
        }

        if (eventId <= 0 || typeCode == 0
                || payloadLength < 0
                || payloadLength > MAX_PAYLOAD_BYTES
                || input.remaining() != payloadLength) {
            throw new IllegalArgumentException(
                    "Invalid header or payload length"
            );
        }

        byte[] bodyBytes = new byte[payloadLength];
        input.get(bodyBytes);

        Body body;

        if (typeCode == TYPE_COUNT_ADDED) {
            if (bodyBytes.length != Integer.BYTES) {
                throw new IllegalArgumentException(
                        "CountAdded must have 4 bytes"
                );
            }

            int delta = ByteBuffer
                    .wrap(bodyBytes)
                    .order(ORDER)
                    .getInt();

            body = new CountAdded(delta);
        } else if (typeCode == TYPE_TITLE_CHANGED) {
            if (bodyBytes.length < 1
                    || bodyBytes.length > MAX_TITLE_BYTES) {
                throw new IllegalArgumentException(
                        "Invalid TitleChanged length"
                );
            }

            body = new TitleChanged(
                    decodeUtf8(bodyBytes)
            );
        } else {
            // Unknown: retain bytes, do not guess meaning.
            body = new OpaqueVariant(
                    typeCode, bodyBytes
            );
        }

        return new Event(eventId, body);
    }

    private static void expectRejected(Runnable action) {
        boolean rejected = false;

        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }

        if (!rejected) {
            throw new AssertionError(
                    "Invalid data must be rejected"
            );
        }
    }

    public static void main(String[] args) {
        Event known = new Event(
                101L, new CountAdded(5)
        );

        Event knownAfter = decode(encode(known));
        if (!known.equals(knownAfter)) {
            throw new AssertionError(
                    "Known variant round-trip failed"
            );
        }

        Event renamed = new Event(
                102L, new TitleChanged("Học dữ liệu")
        );
        if (!renamed.equals(decode(encode(renamed)))) {
            throw new AssertionError(
                    "TitleChanged round-trip failed"
            );
        }

        // Future variant payload is completely opaque.
        // C3 28 is invalid UTF-8; opaque must not
        // force parsing it as text.
        byte[] futureBytes = {
                0x00, 0x20, (byte) 0xC3,
                0x28, 0x00, (byte) 0xFF
        };

        OpaqueVariant future =
                new OpaqueVariant(700, futureBytes);

        // Mutating source array must not affect
        // data inside OpaqueVariant.
        futureBytes[0] = 99;

        byte[] wire = encode(new Event(202L, future));
        Event received = decode(wire);

        if (!(received.body()
                instanceof OpaqueVariant unknown)) {
            throw new AssertionError(
                    "New type must be preserved as Unknown"
            );
        }

        if (unknown.typeCode() != 700
                || unknown.byteCount() != 6
                || unknown.payloadBytes()[0] != 0) {
            throw new AssertionError(
                    "Opaque payload not preserved accurately"
            );
        }

        // Accessor returns defensive copy.
        byte[] leakedCopy = unknown.payloadBytes();
        leakedCopy[0] = 42;

        if (unknown.payloadBytes()[0] != 0) {
            throw new AssertionError(
                    "Caller mutated internal backing array"
            );
        }

        if (classify(received)
                != Handling.STORE_OR_FORWARD_ONLY) {
            throw new AssertionError(
                    "Must not execute unknown variant"
            );
        }

        // With same DVP1 envelope format and no mutable
        // metadata, round-trip preserves the whole frame.
        byte[] forwarded = encode(received);

        if (!Arrays.equals(wire, forwarded)) {
            throw new AssertionError(
                    "Unknown payload lost on forward"
            );
        }

        // Header length starts at offset 15.
        byte[] invalidLength = wire.clone();
        ByteBuffer.wrap(invalidLength)
                .order(ORDER)
                .putInt(15, MAX_PAYLOAD_BYTES + 1);

        expectRejected(() -> decode(invalidLength));

        // Change type 700 to type 1 while payload has
        // 6 bytes instead of 4: must reject,
        // NOT fall back to Unknown.
        byte[] invalidKnown = wire.clone();
        ByteBuffer.wrap(invalidKnown)
                .order(ORDER)
                .putShort(13, (short) TYPE_COUNT_ADDED);

        expectRejected(() -> decode(invalidKnown));

        // Envelope version 2 must not be guessed.
        byte[] invalidVersion = wire.clone();
        invalidVersion[4] = 2;
        expectRejected(() -> decode(invalidVersion));

        // Truncated frame.
        byte[] truncated =
                Arrays.copyOf(wire, wire.length - 1);
        expectRejected(() -> decode(truncated));

        // Type code 0 is reserved.
        byte[] reserved = wire.clone();
        ByteBuffer.wrap(reserved)
                .order(ORDER)
                .putShort(13, (short) 0);

        expectRejected(() -> decode(reserved));

        // Known text must use strict UTF-8.
        byte[] invalidText =
                encode(new Event(
                        303L, new TitleChanged("OK")
                ));

        invalidText[HEADER_BYTES] = (byte) 0xC3;
        invalidText[HEADER_BYTES + 1] = (byte) 0x28;
        expectRejected(() -> decode(invalidText));

        System.out.println(
                "Known round-trips: passed"
        );
        System.out.println(
                "Unknown type: " + unknown.typeCode()
        );
        System.out.println(
                "Opaque bytes: " + unknown.byteCount()
        );
        System.out.println(
                "Byte-exact same-protocol forward: passed"
        );
        System.out.println(
                "Invalid frames rejected: passed"
        );
    }
}
```

### 11.2. How to Run

```bash
javac UnknownVariantDemo.java
java UnknownVariantDemo
```

Expected output:

```text
Known round-trips: passed
Unknown type: 700
Opaque bytes: 6
Byte-exact same-protocol forward: passed
Invalid frames rejected: passed
```

Never call `System.out.println(rawPayload)` to print untrusted external data arbitrarily. The example prints only the bounded type code and byte count.

### 11.3. What the Program **Logically Proves**

- Two known types decode into validated value objects.
- `typeCode=700` is retained opaquely rather than coerced into a legacy type.
- Opaque bytes may contain **non-UTF-8** sequences because old parsers do not know the inner format.
- `encode(decode(wire))` preserves frames for unknowns within **the specific DVP1 format**.
- Payloads stay contractually immutable via cloning on input and output.
- Invalid headers, corrupted known types, unsupported versions, and malformed text are rejected.
- `STORE_OR_FORWARD_ONLY` classification prevents callers from executing unknown variants as business actions.

### 11.4. Stated Limitations

This example is **not a production event store**:

- `Event` lacks a tenant ID or source authentication.
- No signatures/MACs/checksums exist.
- Retention and storage quotas are not implemented.
- No durable persistence, transactions, or retries exist.
- No semantic migration of new types is included.
- No batching or async I/O is present.
- No replay/idempotency across restarts exists.
- No per-type **payload versioning** beyond `typeCode`/`envelopeVersion` is handled.

This demonstrates **opaque payload preservation at a data boundary**, without promising automatic compatibility across all future protocols.

## 12. Why Can This Example Round-Trip Byte-Exact?

For the DVP1 format:

```text
Fixed MAGIC
Fixed VERSION
eventId preserved
typeCode preserved
payloadLength derived from exact same byte array
payload bytes preserved
```

With **identical field ordering, endianness, and no padding/canonicalization**, re-encoding emits the exact same bytes.

However, another protocol might have:

- A fresh header timestamp generated on every encode.
- Writer-dependent padding.
- Recomputed checksums or signatures.
- Unfixed field order.
- Compression varying by compression level.
- Tracing metadata appended by relays.
- Non-canonical integer encodings with multiple byte representations per value.

In those cases, **keeping raw payload** does not guarantee a **byte-identical raw envelope**. If byte-exact full messages are required (e.g., verifying signatures over raw bytes), retain the **exact original full frame**, or use protocol-recognized canonicalization/re-signing.

### 12.1. Semantic Preservation vs. Bytewise Preservation

| Goal | What to store? | What may change? |
| --- | --- | --- |
| Understand known events accurately | Parsed values | Field ordering/formatting on re-encode |
| Keep extension fields | Values + extension map | Whitespace, numbers, field ordering |
| Keep unknown variant payload | Type code + raw payload | Headers/metadata outside payload |
| Keep full raw message | Entire original bytes | Nothing, if byte-identical is needed |
| Reprocess after upgrade | Raw payload + provenance + schema version | Needs migration and authorization before commit |

Forward-compatibility claims must state **the exact preservation level**.

## 13. Never Convert Malformed Known Variants Into Unknown

Example:

```text
typeCode = 1  (CountAdded)
payload = 3 bytes
```

The type code is **known**, yet the payload lacks one byte for an `int32`. If a parser does:

```text
try parse CountAdded
catch:
    return Unknown(type=1, rawBytes)
```

it admits a contract-violating variant deep into the system disguised as unknown.

Risks:

- Bypassing validation for a sensitive variant.
- Masking producer/version bugs.
- Relaying malformed payloads that downstream services interpret differently.
- Creating parser differentials across systems.
- Later code accidentally reprocessing corrupted data as valid events.

**Rule:** branch on `typeCode` first; validate known types against their schema; only codes **unrecognized by the registry** enter `Unknown`.

### 13.1. Duplicate or Redefined Type Codes

If a new version redefines `typeCode=1` from `CountAdded(delta)` to `RevokeAccess(reason)`, older readers will misinterpret it dangerously.

Never reuse a type code for incompatible semantics within the same protocol/version compatibility domain. Maintain a **registry and allocation rules**, even if only as internal documentation.

## 14. Unknown Enum Differs From Unknown Variant

An enum inside a known variant:

```json
{
  "kind": "SetVisibility",
  "payload": {
    "mode": "FOLLOWERS_ONLY"
  }
}
```

An old consumer knows `SetVisibility` yet does not know `FOLLOWERS_ONLY`.

It can be represented as:

```text
Visibility =
    PUBLIC
  | PRIVATE
  | UnknownVisibility(rawCode)
```

However, policy depends on the field:

- **Non-authoritative display field:** can keep unknown to render "New mode" and forward.
- **Access-control field:** if the mode is not understood, **never default to PUBLIC**; fail-closed, quarantine, or refuse execution.
- **Audit-only field:** can store raw values in bounded metadata.

### 14.1. Why Do Default Enums Lose Information?

If a parser maps every unknown enum to `OTHER`, and the encoder writes back `OTHER`, the original value `FOLLOWERS_ONLY` is lost.

If round-tripping is needed, the representation must store:

```text
UnknownVisibility(rawValue = "FOLLOWERS_ONLY")
```

rather than merely `OTHER`.

### 14.2. Never Treat Arbitrary Strings as Trusted Values

A raw enum token can be huge or contain unsafe characters. Even without understanding its meaning, parsers must bound byte length, character sets, and sources, and avoid interpolating raw tokens into SQL, file paths, or filenames without escaping/validation.

## 15. Unknown Fields Inside a Known Variant

Suppose a consumer knows:

```json
{
  "kind": "CountAdded",
  "payload": {
    "delta": 3,
    "source": "mobile"
  }
}
```

`source` was added after the consumer shipped.

Policies include:

**Drop unknown fields:**

```text
decode -> CountAdded(delta=3)
encode -> {"delta":3}
```

Simple, yet loses information.

**Preserve extension fields:**

```text
CountAdded(
  delta=3,
  unknownFields={"source":"mobile"}
)
```

Allows partial relay upgrades without data loss.

**Reject unknown fields:**

Suited to strict contracts or sensitive data, at the cost of reduced forward compatibility.

### 15.1. Extension Maps Must Be Bounded

A `Map<String,Object>` holding unknown fields still needs:

- Max entries.
- Max nested depth.
- Max total bytes.
- Duplicate key policy.
- Key normalization policy.
- Permitted value types.
- No core-field collisions via aliases or casing.
- Precedence rules when a sender supplies both old and new fields.

Never let an extension map exhaust memory in the name of compatibility.

### 15.2. Field-Level Preservation Is Not Byte-Exact

If a JSON parser reads:

```json
{"amount": 1e3}
```

into a number and re-serializes it as:

```json
{"amount": 1000}
```

the value matches in that numeric domain while bytes differ. Field order, whitespace, Unicode escapes, and duplicate keys can also shift.

If **signatures over raw JSON** are needed, define shared canonicalization or retain original raw bytes—never expect object trees to reproduce byte-identical output.

## 16. JSON Envelopes and Unknown Discriminators

A common JSON design:

```json
{
  "schemaVersion": 1,
  "eventId": 202,
  "kind": "CertificateRevoked",
  "payload": {
    "certificateId": 556,
    "reason": "EXPIRED"
  }
}
```

An old reader can:

1. Parse the envelope with byte/depth/field limits.
2. Validate `schemaVersion=1` if that envelope version is supported.
3. Validate `eventId`.
4. Read `kind` as a bounded string.
5. Check `kind` against the recognized-type registry.
6. If unknown, store `kind` + `payload` as raw bytes or a bounded JSON tree.
7. Never execute unknown.
8. Forward or archive per policy.

### 16.1. Suggested Data Shape

```text
DecodedEnvelope {
    eventId: long
    schemaVersion: int
    body:
      KnownCountAdded(delta)
      | KnownTitleChanged(title)
      | UnknownJsonVariant(kind, rawPayload)
}
```

If preserving **raw bytes of `payload`**, a streaming JSON parser must expose appropriate byte slices/offsets or an outer layer must capture raw input; not all JSON libraries expose exact source byte spans after parsing.

Retaining the entire raw JSON request can be simpler when raw message signatures must survive, though it costs storage and requires proper quotas/encryption.

### 16.2. Do Not Inspect Only the Discriminator and Skip Validation

A message with `kind="CertificateRevoked"` yet `eventId=-1`, `schemaVersion=999`, a 1 GiB payload, or duplicate JSON keys must **fail at the envelope boundary** before opaque storage.

Unknown variants are not an exemption from framing or security checks.

## 17. Protobuf and Binary Unknown Fields

Many binary formats use **field tags** or **type-length-value (TLV)**, allowing parsers to determine an unknown field's length and skip or preserve its bytes.

Conceptual layout:

```text
fieldTag | wireType | value bytes
```

If a consumer does not recognize `fieldTag` yet understands `wireType`, it can:

- Skip the field by exact wire length.
- Preserve unknown fields via library mechanisms.
- Re-serialize that data per format/library policy.

### 17.1. Do Not Confuse Unknown Fields With Unknown Union Cases

In Protobuf, unknown-field preservation and representing an unrecognized `oneof` case depend on runtime/API details. Never assume an unset `oneof` means **no new field was sent on the wire**.

An old consumer may retain unknown bytes while **not knowing whether they belong to a new `oneof` case** or an ordinary unknown field. Dispatchers must know the contract rather than inferring from `oneofCase == NOT_SET` that the sender omitted a variant.

### 17.2. Not Every Parse/Transform Preserves Unknowns

Unknown fields can be lost when:

- Converting messages into DTOs lacking extension fields.
- Serializing through JSON adapters that drop unknown fields.
- Calling APIs that strip unknown fields.
- Mapping across schema versions that omit fields.
- Converting binary to maps and building fresh messages.
- Using runtimes/libraries with differing defaults.

**Test round-trips through the entire pipeline**, not merely `parseFrom` followed by `toByteArray` at one spot.

### 17.3. Value of a Schema Registry

Managed schema IDs and type codes help:

- Reduce the risk of reusing old codes with new meanings.
- Track which consumers understand which variants.
- Verify backward/forward compatibility.
- Attach exact versions during replay.
- Coordinate producer/consumer rollouts.

A registry does not replace malformed-input handling or authorization; it provides **contract metadata**.

## 18. Avro / JSON Schema and Evolving Unions

A schema with a union:

```text
Event = ProgressAdded | TitleChanged
```

When a writer adds `CertificateRevoked`, old readers may lack that branch.

Resolution capability depends on:

- How the format encodes union branches.
- Whether the reader schema defines a fallback/default per contract.
- Whether bytes of the new branch can be identified and skipped.
- Whether the library supports unknown-value preservation.
- Whether mapping through an intermediate representation drops tags.

Never claim **every union in every format automatically supports unknown variants**. Check docs for the **exact format/library versions** in use and test with real new-writer/old-reader pairs.

An envelope with an opaque payload **separated from the business union** can ease compatibility, at the cost of extra metadata, validation, and governance.

## 19. Unsupported Envelope Versions Are a Special Case

Data:

```text
version = 2
header bytes changed
```

If a reader knows only v1, it does not know where `payloadLength` sits or what it means. Jumping by v1 offsets can read garbage and attempt massive allocations.

Therefore:

- If magic/version sit at fixed offsets under an **outer framing contract**, detect unsupported versions and reject/route.
- If total message boundaries are unknown, never try parsing the remainder as v1.
- If archiving raw frames, bound bytes at a trusted outer transport layer (e.g., transport quotas) before saving.
- Never rewrite `version=2` to `version=1` and try parsing without an explicit migration.

**Compatibility among new variants inside one envelope is completely different from compatibility across two wire framing versions.**

## 20. Preserving Opaque Payloads Across Multi-Step Pipelines

A message might travel through:

```text
Producer v3
    |
    v
Gateway v1
    |
    v
Queue
    |
    v
Archive
    |
    v
Replay consumer v4
```

To preserve unknowns:

1. Gateway identifies frame boundaries, enforces quotas and source checks.
2. Gateway stores `eventId`, `typeCode`, `envelopeVersion`, and raw payload under clear ownership.
3. Queue does not deserialize and rebuild via DTOs containing only known fields.
4. Archive retains metadata needed to interpret payloads later.
5. Replay consumer knows the new type code and corresponding schema version.
6. Before executing, the consumer checks permissions, idempotency, expiration, and replay policies.

### 20.1. Critical Metadata

An opaque record may need:

```text
tenantId
sourceSystem
eventId
typeCode / discriminator
envelopeVersion
payloadSchemaId (if any)
rawPayloadBytes
receivedAt
sourceAuthenticationMetadata
contentHash (if needed for integrity/dedup)
retentionClass
processingState
```

Not every app needs all of these. Yet storing raw bytes **without schema IDs or source metadata** can leave them undecodable years later.

### 20.2. Separating Identity From Raw Payload

`eventId` identifies the **logical action**; payload hash identifies **byte content**. These are distinct concepts.

If the same `eventId` arrives with different payload bytes, it might be:

- A producer bug.
- ID reuse.
- Different canonicalization.
- Actual tampering/data corruption.
- A schema migration altering bytes while remaining logically equivalent per contract.

Define an explicit conflict policy instead of treating every duplicate ID as harmless.

## 21. Reprocessing After Service Upgrades

Suppose Gateway v1 stored:

```text
typeCode=700
rawPayload=[...]
processingState=UNKNOWN_STORED
```

Later, Service v4 understands type 700.

Two distinct goals may exist:

**Interpret solely for display/auditing:**

```text
opaque -> parse v4 -> display / analytical view
```

**Execute previously skipped business side effects:**

```text
opaque -> parse v4 -> authorization/replay policy
      -> idempotency -> transaction -> commit
```

The second goal **must not run automatically** just because new code recognizes the type.

### 21.1. Why Is Automatic Replay Dangerous?

An old unknown event may:

- Have expired.
- Originate from a tenant whose permissions were revoked.
- Already have been handled by another service.
- Produce effects inappropriate for current state.
- Depend on preceding/succeeding sequence events.
- Require an unavailable migration version.
- Carry an instruction meant for audit retention rather than execution.

Enforce a policy:

```text
replayAllowed
sourceAuthorized
businessTimeWindowValid
notAlreadyApplied
sequenceDependenciesSatisfied
schemaMigrationValidated
```

Verify all checks before committing, with proper transactions and deduplication.

### 21.2. Unknowns and Event Sourcing

If an event log contains an unknown event type that affects aggregate state, **skipping it during state rebuild** can yield the wrong snapshot—even if the parser never crashes.

Thus, an event-sourced aggregate typically needs to:

- Halt rebuilding when encountering a state-affecting event code does not understand.
- Or explicitly classify event types irrelevant to that aggregate.
- Or provide official upcasters/migrators translating events into understood forms.

**"Safe to skip at the byte level" is not "safe to skip at the business level."**

## 22. Security: Unknowns Need Default-Deny on Execution Paths

Any unknown field or variant can contain actions or sensitive data that old consumers do not recognize.

Watch out for:

- A new permission enum defaulting to `PUBLIC`.
- Unknown fields stripped before signature verification and re-added later.
- An old gateway passing new-variant messages to an executor lacking checks.
- A new type code reused from an old code with different semantics.
- An unknown variant containing URLs/paths executed by another processor.
- Unbounded opaque blobs causing DoS.
- Raw payloads containing PII retained longer than normal data policies allow.

### 22.1. Preserving Data Does Not Authorize Action

A sound architecture:

```text
Untrusted wire bytes
        |
        v
Framing + source validation + quotas
        |
        v
DecodedEnvelope
   |                 |
   v                 v
Known               Unknown
   |                 |
   v                 v
Authorization       Store/quarantine/forward
   |
   v
Business validation
   |
   v
Commit
```

**Never connect the Unknown branch to Commit** without a controlled reinterpretation step after upgrading.

### 22.2. Retention and Privacy

A system "preserving unknown so no data is lost" can accidentally retain:

- Tokens.
- Personally identifiable information.
- New confidential fields unknown to old consumers.
- Payloads violating retention limits.
- Data belonging to tenants requesting deletion.

Retention, encryption at rest, access control, redaction, and deletion must apply to **opaque payloads**, not only known fields.

**Unknown is not a zone exempt from data governance.**

## 23. Signatures, Hashes, and Canonicalization

If a message is signed over **raw bytes**, parsing and re-serializing can invalidate the signature even while preserving all logical values.

For example, JSON:

```json
{"a":1,"b":2}
```

and:

```json
{"b":2,"a":1}
```

yield equivalent object maps per contract, yet hash differently on raw bytes.

### 23.1. Three Strategies

**Keep full raw frame:** suited when forwarding signed bytes untouched.

**Canonical representation:** producer and consumer share a strict canonicalization standard before signing; works only when precisely defined by the protocol.

**Re-sign at gateway:** gateway authenticates incoming messages, transforms per policy, and signs outgoing messages under its own identity; requires clear audit chains and permissions.

Never mix these strategies carelessly. If a gateway alters an unknown payload while leaving the original signature attached, recipients may misread authentication status.

### 23.2. Hashing for Dedup vs. Integrity

- Payload hashes aid checking byte contents.
- Hashes alone do not prove sender authorization.
- CRCs do not replace MACs/signatures.
- Two semantically equivalent payloads with different encodings have different hashes.
- For confidential data, hashes do not replace protecting original content.

Specify the exact purpose and byte span of any hash.

## 24. Unknown Payloads and Memory Ownership

In the Java program, `OpaqueVariant` clones `byte[]` in its constructor and accessor.

Why:

```text
Parser reads bytes into buffer A
        |
        v
OpaqueVariant clones -> bytes B
        |
        v
Parser reuses A
        |
        v
OpaqueVariant still holds bytes B
```

Holding only a `ByteBuffer.slice()` over pooled backing memory allows unknown bytes to be overwritten after validation.

### 24.1. Copying Can Be a Precondition for Correctness

Preserving raw bytes typically follows one of two models:

**Owned immutable copy:** `OpaqueVariant` owns a private array and never exposes mutable references.

**Ownership transfer / scoped borrow:** callers never mutate/recycle buffers while an opaque view lives; all readers follow a synchronized lifecycle protocol.

For small payloads (e.g., ≤256 bytes), simple cloning is easier to verify than complex borrow/pool tracking.

### 24.2. Tiny Slices Pinning Huge Backing Allocations

A 128-byte slice of a 64 MiB direct buffer can keep **the entire parent allocation** alive. If an archive retains unknowns long-term, copying 128 bytes into an independent array can lower peak memory compared to "zero-copy."

**Never optimize away copies at the cost of ownership bugs or unbounded memory retention.**

## 25. Unknowns in Batches and Partial Success

A batch contains:

```text
E1: CountAdded      -> known
E2: typeCode=700    -> unknown
E3: TitleChanged    -> known
E4: typeCode=701    -> unknown
```

Strategies:

**Strict all-or-nothing:** if the executor does not understand E2/E4, reject the entire batch before committing.

**Relay mode:** forward all frames intact without attempting execution.

**Per-item partial acceptance:** execute E1/E3 and store/quarantine E2/E4, returning per-`eventId` outcomes.

### 25.1. Never Report Merely "Batch Succeeded"

Responses must distinguish:

```text
E1 -> APPLIED
E2 -> PRESERVED_UNKNOWN
E3 -> APPLIED
E4 -> QUARANTINED_UNKNOWN
```

`PRESERVED_UNKNOWN` **does not mean APPLIED**. If clients assume it produced business side effects, state drifts.

### 25.2. Retries and IDs

If an acknowledgment drops after committing E1/E3, batch retries must use **stable event IDs**. Backends must deduplicate receipts atomically with business effects.

For unknowns, define whether retry semantics mean:

- Raw payload persisted; return corresponding acknowledgment.
- Not yet accepted for execution; retry once consumer upgrades.
- Permanent rejection.

**Never classify an unknown variant as a transient error to retry infinitely** when the consumer cannot understand that type.

## 26. Unknowns with SoA, ECS, and Data Layouts

After parsing, a DOP pipeline can store known records in **Structure of Arrays (SoA)**:

```text
eventIds[]       long
typeCodes[]      int
deltas[]         int   (meaningful only for CountAdded)
```

Yet unknown variants lack a schema for known columns.

A split model:

```text
Known processing store:
  eventIds[]
  deltas[]

Opaque store:
  eventIds[]
  typeCodes[]
  offsets[]
  lengths[]
  rawPayloadBuffer
```

When packing opaque payloads in one shared buffer, uphold these invariants:

```text
0 <= offsets[i]
0 <= lengths[i]
offsets[i] + lengths[i] <= rawPayloadBuffer.limit
```

and `eventIds[i]`, `typeCodes[i]`, `offsets[i]`, `lengths[i]` all belong to **one event**. Check for integer overflow before computing `offset + length`.

### 26.1. Do Not Discard Unknowns Just Because Hot Loops Skip Them

A hot loop processing `CountAdded` can **filter known records** for locality/SIMD. Yet unknowns must route to a dedicated **forward/archive/error** stream per contract; filtering out of a hot loop does not mean deleting from the system.

### 26.2. ECS and Unknown Components

An ECS/network replication protocol might receive:

```text
entityId=101
componentType=FuturePhysicsComponent
payload=[...]
```

An older engine does not know the new component's layout or semantics:

- Never write those bytes into `Position` or `Velocity` layouts.
- Never treat network slot/chunk offsets as durable identifiers.
- May store opaque component data if protocol, lifetime, and permissions permit.
- Must retain entity ID and component type ID.
- Materialize only when an engine version actually possesses that schema.
- When an entity is deleted, policy for cleaning up opaque components must be clear.

**Layout optimization never permits guessing the structure of unknown data.**

## 27. Migrations and Upcasting Must Have Contracts

When a schema changes, a conversion function may be needed:

```text
OldEvent -> CanonicalEvent
```

For example:

```text
v1: CountAdded(int delta)
v2: CountAdded(long delta, sourceSystem)
```

An upcaster can widen `delta` from `int` to `long` and set `sourceSystem="legacy"` if backed by an authoritative rule.

For an unknown variant:

```text
kind=700, bytes=[...]
```

an old consumer **cannot build a valid upcaster** without the schema. Keeping raw data is then the sound goal rather than guessing.

### 27.1. Once the New Schema Arrives

A processing sequence:

1. Identify original schema/typeCode/version.
2. Decode raw payload using the new decoder.
3. Validate inner schema and values.
4. Upcast if an official migration exists.
5. Check authorization, versions, time/sequence, and idempotency.
6. Commit effects only when replay policy allows.
7. Keep audit records of sources and reprocessing results.

Never automatically "upgrade data" by parsing and overwriting raw originals without rollback/audit capability if migration is buggy.

### 27.2. Compatibility Rules When Adding Variants

If an old service must **execute the entire event stream**, adding a new state-mutating event type is usually a **semantic breaking change**, even if wire framing stays parseable.

If the old consumer is solely a relay, the exact same change can be **transport forward-compatible**.

Compatibility must be evaluated per **each consumer's role and responsibilities**, not parser success alone.

## 28. Observing and Measuring Unknown Variants

Retaining unknowns without measuring their arrival rates can silently create an unprocessed "data swamp."

Recommended metrics:

- Count of unknown events by `typeCode`, source, and tenant (mind cardinality).
- Total stored opaque bytes.
- Age of oldest retained unknown data.
- Records awaiting schema/migration.
- Rate of malformed known vs. well-formed unknown.
- Unknowns rejected by quotas.
- Unknowns forwarded, quarantined, or expired.
- Unknowns successfully reprocessed vs. failed.
- Queue depth and in-flight bytes.
- P95/P99 latency of decode/forward paths.

### 28.1. Never Put Arbitrary Type Names Into Metric Labels

If `kind` is a client-controlled string:

```text
kind="random-unique-123456"
```

every request can spawn a new time series—a **high-cardinality metrics** risk.

Instead:

- Count total unknowns.
- Cap top-N validated type codes.
- Log source/type in structured logs with quotas and redaction.
- Never use raw payloads or arbitrary tokens as metric labels.

### 28.2. Logging Must Be Bounded

Never dump raw unknown bytes to console or centralized logs, as contents may include PII, secrets, or huge payloads.

Safer fields to log:

```text
eventId (if policy allows)
typeCode
envelopeVersion
payloadByteCount
validated source/correlationId
status=QUARANTINED
```

If forensic payloads are needed, store them in a permissioned, time-bounded, audited store rather than general logs.

## 29. Testing Compatibility and Round-Trips

A strong test suite goes well beyond `decode(encode(known)) == known`.

### 29.1. Version Matrix

| Writer | Reader | Data | Expectation |
| --- | --- | --- | --- |
| v1 | v1 | Known type | Decodes cleanly |
| v2 | v1 | Known type with same semantics | Decodes per v1 contract |
| v2 | v1 | New type, v1 envelope | Opaque preservation or explicit rejection policy |
| v1 | v2 | Old type | Decodes/upcasts cleanly |
| v2 | v1 | Unsupported v2 envelope | Reject/quarantine raw at outer boundary |
| v1 | v1 | Malformed known type | Reject; **never fall back to unknown** |
| v2 | v1 | Huge unknown | Reject before allocation |
| v2 | v1 | Unknown with non-UTF-8 bytes | Retain opaque if payload allows arbitrary bytes |

### 29.2. Property-Based Tests

For every unknown `typeCode` in the valid range and bounded payload bytes:

```text
encode(decode(encode(Event(id, Unknown(type, raw)))))
  == encode(Event(id, Unknown(type, raw)))
```

for the defined DVP1 protocol.

Preconditions:

- Positive event ID.
- Valid type code not reserved for known types.
- Payload length ≤256.
- Envelope version=1.
- No metadata changing across encodes.

This is a **narrow-scope bytewise round-trip property**, not a universal claim across all protocols.

### 29.3. Mutation Testing and Malformed Inputs

Starting from valid frames, test:

- Truncating frames at every byte offset.
- Corrupting magic bytes.
- Changing envelope version to 2.
- Changing an unknown `typeCode` to a known one while keeping bad payload bytes.
- Setting `typeCode=0`.
- Setting `payloadLength` negative, huge, or mismatched with actual bytes.
- Injecting invalid UTF-8 into known text variants.
- Using unknown payloads with `0x00`, `0xFF`, and invalid UTF-8.
- Setting `eventId` to 0.
- Mutating the source array after constructing `OpaqueVariant` to verify defensive copy.
- Mutating arrays returned by accessors to verify internal bytes stay untouched.
- Running decode–encode repeatedly to catch dropped data.
- Passing opaques through queue/archive adapters to detect loss.

### 29.4. Business-Impact Tests

Assert:

```text
unknown variant -> zero business mutations invoked
unknown variant -> explicit policy outcome produced
unknown variant -> never increments progress counters
malformed known -> rejected, not quarantined as valid unknown
replay unknown after upgrade -> passes authorization/idempotency
```

This is especially critical when upgrading code with new registry types: avoid letting old stored data **mutate system behavior uncontrollably**.

## 30. Benchmarks and Design Trade-Offs

A system preserving raw unknowns might use:

- Separate cloned `byte[]` per event.
- One shared buffer holding multiple payloads with offsets/lengths.
- Direct/off-heap buffers with batch ownership.
- Blob/object storage paired with metadata.
- JSON trees with extension fields.
- Copies of full raw frames.

Each choice carries trade-offs:

| Option | Pros | Trade-offs |
| --- | --- | --- |
| Small cloned `byte[]` | Simple, clear ownership | Allocation and copying |
| Shared byte buffer + offsets | Fewer object headers, locality | Lifetimes, compaction, TOCTOU |
| Direct buffer view | Can reduce copies on fitting I/O | Native memory and ownership |
| Full raw frame | Preserves signatures/raw replay | Higher storage, harder indexing |
| Parsed JSON tree | Easy field access | Loses bitwise raw bytes |
| Drop unknown | Simple, low memory | Loses data, no forwarding |
| Durable quarantine | Easy forensics and replay | Retention, permissions, ops |

### 30.1. What to Measure?

- Encode/decode bytes/s.
- Allocated bytes/event.
- CPU time for strict parsing and envelope validation.
- Clone vs. borrow overhead.
- Peak heap/native memory.
- Backlogged opaque event counts.
- P95/P99 latency when queues carry unknowns.
- Forward/replay throughput.
- JSON tree → binary → JSON conversion cost.
- Storage footprint over retention windows.
- Correctness across retries and partial failures.

**Never pick zero-copy views solely for microbenchmark speed** if they pin large parent buffers or allow producers to mutate payloads after validation.

## 31. Common Mistakes

**1 — Turning unknown into a known default.** Can trigger wrong business effects.

**2 — Equating unknown variants with malformed inputs.** One has a valid envelope; the other violates framing contracts.

**3 — Falling back to Unknown when a known payload fails parsing.** Masks corrupted inputs or producer bugs.

**4 — Keeping raw payload while dropping the type code.** Leaves no way to pick the right decoder later.

**5 — Keeping type code while dropping required schema/envelope version.** Risks misinterpretation later.

**6 — Assuming every wire format can skip unknown branches.** Requires tags/lengths or equivalent framing.

**7 — Assuming keeping an extension map is byte-exact.** Whitespace, numbers, field order, and normalization can shift.

**8 — Assuming Protobuf/Avro/JSON adapters keep unknowns across all conversions.** Test actual runtimes and pipelines.

**9 — Assuming an unset `oneof` means the sender sent no variant.** The reader may simply not recognize a new field tag.

**10 — Assuming ability to parse envelope v1 implies envelope v2.** Headers can change.

**11 — Auto-executing stored unknowns after upgrade.** Triggers unauthorized replay side effects.

**12 — Dropping unknowns when rebuilding event-sourced aggregates.** Corrupts reconstructed state.

**13 — Defaulting unknown security enums to `PUBLIC`.** Violates fail-closed principles.

**14 — No byte/queue/retention quotas for opaques.** Creates resource-exhaustion vulnerabilities.

**15 — Retaining unknown payloads past PII/secrets policies.** Violates data governance.

**16 — Dumping raw payloads into logs.** Leaks sensitive data and amplifies log volume.

**17 — Using raw `kind` strings as metric labels.** Causes unbounded high cardinality.

**18 — Returning `ALREADY_APPLIED` after merely storing an unknown.** Stored differs from executed.

**19 — Treating a raw payload hash as proof of sender authority.** Integrity and authentication differ.

**20 — Re-serializing JSON and expecting raw-byte signatures to stay valid.** Requires canonicalization or full raw frames.

**21 — Using `record Unknown(byte[])` without cloning.** Mutable arrays can be altered post-parse.

**22 — Holding tiny slices into huge parent buffers.** Inflates retained memory.

**23 — Pushing unknown types directly into known ECS component stores.** Incompatible layouts and semantics.

**24 — Reusing old type codes for new meanings.** Silently breaks old readers without errors.

**25 — Testing only known variants.** Misses data loss on future forwarding paths.

**26 — Testing round-trips only at the parser, skipping queue/archive/migration adapters.** Extension bytes drop in adapters.

**27 — Thinking all consumers share the same unknown policy.** Relays differ from command executors and auth services.

**28 — Treating preservation as a security boundary.** Retaining bytes does not replace source, auth, or quota checks.

## 32. Practice Exercises

### 32.1. Exercise 1 — Classifying Unfamiliar Inputs

Consider these inputs:

```text
A. typeCode=700, valid DVP1 frame, 12-byte payload
B. typeCode=1, payload only 3 bytes
C. typeCode=2, payload contains invalid UTF-8
D. typeCode=0, empty payload
E. envelopeVersion=2, unknown header format
F. typeCode=701, payloadLength=2 GiB
```

Classify each as valid unknown, malformed known, unsupported frame, reserved code, or resource violation. State store/forward/execute policies for each.

**Hint:** only A may be kept opaquely under DVP1 v1 and illustrative quotas. Never turn B/C into Unknown.

### 32.2. Exercise 2 — Known vs. Unknown in Java

Extend `UnknownVariantDemo` with a new type:

```text
typeCode=3
CountReset(newValue: int32)
```

1. Add `CountReset` to the sealed interface/registry.
2. Validate `newValue >= 0`.
3. Update decoder/encoder.
4. Test valid type-3 payloads.
5. Test truncated type-3 payloads reject.
6. Test `typeCode=700` still remains opaque.
7. Explain why old systems that stored type 3 opaquely need controlled migration/reprocessing.

### 32.3. Exercise 3 — Round-Tripping Unknowns

Generate 1,000 `OpaqueVariant` instances with type codes 100..1,099 and payload lengths 0..256 bytes.

1. Encode, decode, and re-encode.
2. Compare whole frames byte-for-byte.
3. Include payloads with `0x00`, `0xFF`, and invalid UTF-8.
4. Mutate source byte arrays after construction.
5. Mutate arrays returned by accessors.
6. Verify `OpaqueVariant` remains unchanged.

**Hint:** use a deterministic random seed for reproducible tests.

### 32.4. Exercise 4 — JSON Unknown Variant

A v1 reader knows `CountAdded` and `TitleChanged` yet receives:

```json
{
  "schemaVersion": 1,
  "eventId": 777,
  "kind": "CertificateRevoked",
  "payload": {
    "certificateId": 10,
    "reason": "EXPIRED"
  }
}
```

1. Which envelope fields can Reader v1 validate?
2. May it invoke certificate revocation logic?
3. If it keeps only a parsed JSON tree, is it guaranteed to emit identical bytes?
4. If forwarding signed raw JSON, which bytes must be saved?
5. How should payload/nesting and retention limits be configured?

### 32.5. Exercise 5 — Unknown Authorization Enum

An API receives:

```json
{"visibility": "FOLLOWERS_ONLY"}
```

The consumer knows only `PUBLIC` and `PRIVATE`.

1. Why is defaulting to `PUBLIC` dangerous?
2. Should `UNKNOWN(rawValue)` be used for display?
3. How should actual access control behave?
4. When the consumer upgrades to understand `FOLLOWERS_ONLY`, should old records auto-grant access?
5. Which tests prove the system fails closed?

### 32.6. Exercise 6 — Unknown Fields and Loss on Conversion

A producer sends:

```json
{
  "kind": "CountAdded",
  "payload": {
    "delta": 3,
    "source": "mobile",
    "traceVersion": 2
  }
}
```

An older reader uses only `delta` yet acts as a relay.

1. Design a bounded extension map.
2. When is the extension map re-serialized?
3. Why are whitespace/field order not preserved?
4. If the relay converts JSON → binary → JSON, what must be checked?
5. If `traceVersion` carries security semantics, should it be ignored silently?

### 32.7. Exercise 7 — Event-Sourced Aggregate

A log has:

```text
E1: CountAdded(+3)
E2: Unknown type 700
E3: CountAdded(+2)
```

If E2 could affect how totals are calculated:

1. Can the aggregate be rebuilt from E1/E3 alone?
2. If E2 is unrelated to the aggregate, what contract allows skipping it?
3. If E2 is stored opaquely, which metadata is needed?
4. Once new code understands E2, may it automatically commit side effects?
5. Outline a versioned/idempotent replay workflow.

### 32.8. Exercise 8 — Opaque Payload Quotas

A gateway receives 10,000 unknown events/sec, each 200-byte payload, 7-day retention.

1. Compute total payload bytes per day.
2. Estimate 7-day storage without compaction/recompression/deletion.
3. Which overheads are missing from that estimate?
4. Choose per-tenant and global quotas.
5. When quotas fill, choose forward, reject, backpressure, or dead-letter per policy.

**Hint:** `10,000 * 200 = 2,000,000 bytes/s`; one day has 86,400 seconds.

### 32.9. Exercise 9 — Ownership and Direct Buffers

A parser holds a 128-byte `slice()` into a 64 MiB direct parent buffer, then the producer returns the parent to a pool.

1. Can the payload change?
2. Does `asReadOnlyBuffer()` stop the producer from mutating backing memory?
3. What are the benefits of copying 128 bytes?
4. When can ownership transfer replace copying?
5. How do you test TOCTOU and retained memory?

### 32.10. Exercise 10 — Compatibility Matrix

Design three versions:

```text
v1: CountAdded, TitleChanged
v2: adds CertificateIssued
v3: adds CertificateRevoked
```

Assume the envelope stays DVP1.

1. For each writer/reader pair, record known/unknown outcomes.
2. Which consumers may forward, and which must reject?
3. How do you test zero opaque payload loss through Gateway v1?
4. If v3 changes headers, what happens to Reader v1?
5. What registry/rollout policies ensure safe deployment?

### 32.11. Exercise 11 — Signed Payloads

An unknown event is signed over raw JSON bytes.

1. Why can parsing and re-serializing break the signature?
2. When must the full raw frame be retained?
3. Should a gateway re-sign after adding metadata?
4. Distinguish raw payload hashes from source authentication.
5. If storing raw bytes, what retention/PII policies apply?

### 32.12. Exercise 12 — API and Observability Design

Design an API gateway receiving unknown variants:

```text
Input: batch of events
Output: item outcomes
```

Specify:

- Status enum with `APPLIED`, `PRESERVED_UNKNOWN`, `REJECTED`, `UNKNOWN_COMMIT` if needed.
- Frame, count, byte, depth, queue, and retention limits.
- Metrics immune to high cardinality.
- Replay/quarantine workflows.
- Access permissions for opaque archives.
- Tests ensuring malformed known variants never become unknown.

## 33. Self-Check Questions

1. How does an unknown variant differ from an unknown field?
2. How can an unknown enum become dangerous in an authorization field?
3. Why must malformed known payloads never fall back to Unknown?
4. Why must the type discriminator be retained alongside the payload?
5. Is an envelope version the same as a payload type code?
6. When can an older reader skip an unknown binary payload?
7. What happens without explicit lengths or framing?
8. Is `UnknownVariant(typeCode, bytes)` an executable command?
9. Why is defensive copying of `byte[]` necessary?
10. Is a Java `record` holding a `byte[]` automatically deeply immutable?
11. Does keeping a JSON tree guarantee raw bytes are preserved?
12. How does field-level preservation differ from bitwise preservation?
13. Why can raw-message signatures break after re-serialization?
14. Can schema version 2 be treated as version 1 for trial decoding?
15. Why should type codes never be reused for new semantics?
16. How does an event relay's role differ from a command executor's?
17. How can unknowns affect event-sourced state rebuilds?
18. Why does handling unknowns at transport differ from business layers?
19. Does replaying stored opaques after an upgrade require idempotency and authorization?
20. When unknown retention extends long-term, what PII and quota risks arise?
21. How must unknown enums preserve raw values for round-trips?
22. Why might a Protobuf parser not know whether an unknown field is a new `oneof` case?
23. When can an upcaster be used for a legacy variant?
24. Why can't you build a proper migration for a payload lacking a schema?
25. Should a stored unknown in a batch be reported as `APPLIED`?
26. How do you avoid losing unknowns in queue/archive adapters?
27. Why can a small slice pin a huge parent buffer?
28. Which metric labels cause high cardinality?
29. Which mutations should an unknown round-trip test exercise?
30. Does forward compatibility mean the same thing as semantic compatibility?
31. Why does Data Oriented Programming encourage an explicit `Unknown` branch?
32. What conditions allow SoA/ECS layout optimizations while keeping opaque payloads correct?

## 34. Summary

**Unknown variants and preserving unrecognized data** is a practical challenge of **schema evolution** in multi-version systems. Old readers may not know a new action yet still understand the envelope, type code, and payload length. With proper framing and limits, they can **preserve raw bytes in an explicit `Unknown` branch** for forwarding, archiving, or decoding once a new schema arrives.

Preserving unknowns requires more than a `default` branch: **distinguish malformed inputs from future variants**, retain discriminators and metadata, bound byte counts/retention, manage buffer ownership, specify **logical/field/byte** preservation levels, and keep unknowns off business execution paths. For fields governing permissions or state machines, **fail closed** or quarantine rather than picking a default that triggers invalid effects.

Following **Data Oriented Programming**, model **Known | Unknown** as contracted data, separate parsing/relaying from authorization/commits, keep mutation ownership clear, and optimize layout, locality, SoA/ECS, batching, or SIMD for understood data. **Good compatibility is not "reading everything blindly," but knowing precisely what is understood, what must be kept intact, what must be rejected, and when processing is permitted.**

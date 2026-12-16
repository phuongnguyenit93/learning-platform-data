# Invalid Data, Size Limits, and Boundary Validation

An API receives learning-progress packets from a mobile application. A packet may contain dozens of valid events, yet it can also be truncated mid-stream, carry malformed UTF-8 strings, declare billions of records in its header, or reference a nonexistent ID. If the program **immediately trusts decoded values** and allocates arrays from sender-supplied numbers, a tiny packet can trigger abnormal memory usage or push the receiving system into an invalid state.

In **serialization**, the goal goes beyond turning objects into bytes and bytes back into objects. More importantly, data crosses a **trust boundary**: bytes arriving from networks, files, queues, caches, plugins, or other application versions must be treated as **untrusted**, even when seemingly produced inside the same organization.

A resilient pipeline typically proceeds in order:

```text
Untrusted bytes
        |
        v
Limit size, time, and item count
        |
        v
Validate framing and binary structure
        |
        v
Strict character / data-type decoding
        |
        v
Validate schema and local invariants
        |
        v
Validate semantics, IDs, permissions, version
        |
        v
Normalized, immutable data
        |
        v
Business processing / batch / commit
```

This lesson belongs to the **Serialization** chapter, **DATA_ORIENTED_PROGRAMMING** module. Following **Data Oriented Programming (DOP)**, we express explicit data contracts, separate raw input from validated data, bound mutation ownership, and only then consider memory layout, locality, SoA/ECS, batching, or SIMD. Performance optimizations matter only if invalid inputs **cannot break system invariants**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why all data crossing I/O boundaries must be validated, not just direct end-user input.
2. Distinguish **byte/frame checks**, **schema**, **single-record invariants**, and **cross-record business constraints**.
3. Enforce pre-allocation limits: frame bytes, record counts, string lengths, nesting depth, field counts, and resource consumption.
4. Identify bugs caused by signedness, integer overflow, inconsistent offsets/lengths, truncated frames, and trailing bytes.
5. Understand why strict UTF-8 decoding is needed instead of silently replacing bad bytes with substitution characters.
6. Design policies for missing fields, extra fields, duplicate keys, unknown enums, old/new versions, and special numeric values.
7. Write **Java 17** code implementing a binary frame format that validates headers before allocating and decodes into immutable records.
8. Prevent denial-of-service variants via compression ratios, nesting depth, total item counts, and processing time.
9. Separate validation from commit to avoid applying half a batch before discovering an unacceptable error.
10. Build malformed-input test suites, fuzz/property-based tests, metrics, and failure-path benchmarks.

## 2. Common Trust Boundaries

A system may receive data from many sources:

| Data Source | Why Validation Is Still Required |
| --- | --- |
| HTTP request | Clients may be outdated, buggy, or malicious |
| Message queue | Cross-version producers, retries/duplicates, schema drift |
| Database | Legacy rows, incomplete migrations, missing constraints |
| Cache or snapshot | Corrupted entries, incompatible schemas |
| File/CSV/JSON import | Truncated, wrong encoding, oversized, or spoofed values |
| Internal service calls | Bugs, races, contract mismatches, in-transit corruption |
| Native/JNI/FFM boundary | Wrong length, alignment, endianness, lifetime |
| Third-party plugin or module | Lower trust level than core application |

**Internal does not mean valid.** A producer sharing the same codebase can still emit invalid packets due to different config, uncommitted state, version skew, or a new field not yet supported by the consumer.

### 2.1. Parsed Data Is Not Automatically Valid

A JSON parser may successfully return a map:

```json
{
  "eventId": 101,
  "completedUnits": -500,
  "courseId": 0
}
```

That JSON is syntactically valid, yet violates the contract: `eventId` and `courseId` must be positive, and `completedUnits` must be non-negative.

**Successful parsing proves only acceptable syntax/encoding—not valid business meaning.**

### 2.2. Valid Data Is Not Automatically Authorized

```json
{
  "eventId": 101,
  "courseId": 202,
  "completedUnits": 3
}
```

Every field may match expected types and ranges, yet the sender **lacks permission to update course 202**. Authorization and permission checks against authoritative state must still run before commit.

Validation and authorization complement each other and never replace one another.

## 3. Four Validation Layers to Keep Distinct

### 3.1. Layer 1: Resources and Framing

Before trusting contents:

- Do total read bytes exceed limits?
- Does the header contain enough bytes?
- Do magic number and version match?
- Is `payloadLength` valid?
- Are all payload bytes present per declared length?
- Are disallowed trailing bytes present?
- Does any single item exceed its own limit?

This stops **oversized inputs and structural corruption** as early as possible.

### 3.2. Layer 2: Syntax, Types, and Encoding

Examples:

- Do integers fit target type bounds?
- Are boolean/enum values valid?
- Are strings valid UTF-8?
- Are required fields actually present?
- Are JSON/XML/CBOR/binary fields properly typed?
- Is any record missing bytes or overlapping offsets?

### 3.3. Layer 3: Local Invariants

An event might require:

```text
eventId > 0
courseId > 0
0 <= completedUnits <= assignedUnits
label valid UTF-8
labelBytes <= 64
timestamp within supported range
```

Invariants needing no external state queries should be enforced **right when constructing value objects**.

### 3.4. Layer 4: Cross-Record and Business Constraints

Examples:

- No duplicate event IDs within a batch.
- Total completed units do not exceed course maximum.
- `eventId` has not yet been committed, or identical IDs carry equivalent payloads.
- User has permission on `courseId`.
- Source version is not older than replaceable state.
- Events for the same entity follow valid sequence order.

Some checks require **current database state** and must run at commit boundaries, not inside the decoder alone.

## 4. Size Limits Must Apply Before Allocation

Consider a simple frame:

```text
Header:
  payloadLength = 2_000_000_000

Actual payload:
  only 20 bytes
```

If code immediately executes:

```java
int n = input.getInt();
byte[] payload = new byte[n];
```

a 4-byte header can request gigabytes of RAM. Memory can exhaust before the program discovers the payload is actually truncated.

The right sequence:

```text
Read small, fixed-size header
        |
        v
Check n >= 0
        |
        v
Check n <= MAX_PAYLOAD_BYTES
        |
        v
Validate frame/protocol/version
        |
        v
Only then allocate at most n bytes
```

### 4.1. Enforce Multiple Independent Limits

| Limit | Illustrative Example | Risk If Missing |
| --- | ---: | --- |
| `maxFrameBytes` | 8 KiB/frame | Payload demands huge RAM |
| `maxItemsPerFrame` | 128 items | Millions of tiny records burn CPU/objects |
| `maxStringBytes` | 64 bytes | One huge string creates pressure |
| `maxDepth` | 32 levels | Deeply nested structures |
| `maxFieldsPerObject` | 100 fields | Parsing object with endless keys |
| `maxTotalElements` | 10,000 elements | Many small collections sum huge |
| `maxInflatedBytes` | 1 MiB | Compressed payload expands massively |
| `maxQueuedBytes` | Per budget | Many valid frames fill RAM |
| `maxParseTime` | Per SLA | Complex input hogs CPU too long |

**Numbers are illustrative only.** Tune them to real record sizes, SLAs, APIs, memory budgets, and downstream capacity.

### 4.2. Record Count Limits Do Not Replace Byte Limits

A batch of 100 10-byte records differs wildly from 100 10-MiB records. Thus:

```text
accepted =
    frameBytes <= maxFrameBytes
    AND itemCount <= maxItems
    AND every itemBytes <= maxItemBytes
    AND aggregateDecodedSize <= maxDecodedBytes
```

A single limit rarely prevents all resource exhaustion.

### 4.3. Units and Where Limits Apply

Distinguish:

- Wire bytes, including headers.
- Post-decompression bytes.
- Unicode characters vs. UTF-8 bytes.
- Long-lived heap bytes.
- Queued/in-flight bytes.
- Logical record counts post-parse.

For instance, `maxStringBytes=64` does not mean at most 64 characters. Many Unicode characters take multiple bytes in UTF-8.

## 5. Signedness, Overflow, and Offset Arithmetic

Suppose records have a 24-byte stride:

```text
offset = headerBytes + index * 24
```

Using `int`, multiplication can overflow for large `index`. A huge positive value can wrap negative or turn unexpectedly small.

**Validate preconditions or use overflow-detecting arithmetic.**

```java
static int checkedOffset(
        int index,
        int count,
        int headerBytes,
        int strideBytes
) {
    if (index < 0 || index >= count
            || headerBytes < 0 || strideBytes <= 0) {
        throw new IllegalArgumentException("Invalid index/layout");
    }

    return Math.addExact(
            headerBytes,
            Math.multiplyExact(index, strideBytes)
    );
}
```

Then verify:

```text
offset <= buffer.limit
fieldBytes <= buffer.limit - offset
```

Comparing `fieldBytes <= limit - offset` is generally safer than adding `offset + fieldBytes` without overflow checks.

### 5.1. Unsigned Numbers in Java

A wire format may declare:

```text
length: uint16
```

Reading:

```java
short value = input.getShort();
```

can yield a negative `short` for large unsigned values. Convert properly:

```java
int length = Short.toUnsignedInt(input.getShort());
```

Similarly, Java `byte` is signed; use `Byte.toUnsignedInt(...)`.

Yet **proper unsigned conversion does not make the length trustworthy**. You must still verify `length <= maxStringBytes` and remaining bytes.

### 5.2. Summing Multiple Sizes

A frame containing N variable-length records:

\[
L = H + \sum_{i=1}^N (F + s_i)
\]

Where:

- \(H\): header bytes.
- \(F\): fixed fields per record.
- \(s_i\): string/payload length of record \(i\).

Summing in a narrow integer type can overflow `L` into a small number that slips past checks. Use `Math.addExact`/`Math.multiplyExact`, or track **remaining budget** before each addition:

```text
if nextBytes > maxBytes - usedBytes:
    reject
else:
    usedBytes += nextBytes
```

Invariant: `usedBytes` must remain in `[0,maxBytes]` and `nextBytes` must be non-negative.

## 6. Never Allocate from Header Fields Before Validating the Header

A disciplined frame-processing sequence:

1. Read **exact fixed header size**.
2. Check magic number to identify protocol.
3. Check supported version.
4. Check flags/reserved bits.
5. Check count, length, byte/item limits.
6. Check consistency between `count` and minimum possible payload length.
7. Allocate payload **only after validating sizes**.
8. Read exact payload bytes, rejecting truncated reads.
9. Parse each record with individual bounds checks.
10. Ensure consumers never see half-parsed data when all-or-nothing is required.

### 6.1. Headers Can Also Be Truncated

```text
Protocol requires 14-byte header
Network delivers 6 bytes then closes connection
```

Never zero-fill missing bytes or assume `version=1`. That is a **truncated frame** and must fail cleanly.

### 6.2. A Stream Can Carry Multiple Frames

When reading TCP or concatenated-frame files:

```text
frame A | frame B | frame C
```

The end of frame A must be determined precisely. Once `readFrame` consumes frame A, remaining bytes belong to frame B, **not trailing garbage**.

Conversely, if an API specifies **exactly one frame** per request, the parser must verify zero trailing bytes remain outside the frame.

**Trailing-byte policy depends on the framing contract.**

## 7. Text Strings: Valid UTF-8 Is Not Enough

A UTF-8 byte sequence can encounter:

- Invalid byte sequences.
- Encodings cut mid-character.
- Invalid surrogates in Java Unicode strings.
- Control characters like NUL or newlines.
- Empty or whitespace-only strings.
- Strings exceeding byte limits.
- Differing Unicode encodings that render identically.
- Confusable characters in display identifiers.

### 7.1. Why Silent Replacement Must Be Rejected

Decoding APIs may substitute invalid byte sequences with **U+FFFD**. For free-form display text, replacement may be an intentional choice. Yet for identifiers, key names, tokens, or business metadata requiring exact preservation, silent replacement can cause:

- Two distinct inputs to collapse into the same value.
- Logical hashes/IDs to mismatch.
- Signatures or checksums over logical content to diverge.
- Bad data to sink deep into storage before detection.

When contracts require exact UTF-8, configure decoders with:

```java
StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);
```

`REPORT` throws an error instead of silently altering input.

### 7.2. Byte Length Differs from Character Count

For example, `"Học"` has three Unicode code points, yet more than three UTF-8 bytes. When a wire format caps fields at **64 bytes**, measure bytes **after UTF-8 encoding**, not merely `String.length()`.

`String.length()` counts **UTF-16 code units**, neither Unicode code points nor UTF-8 bytes.

### 7.3. Normalization Is a Separate Policy

Unicode offers multiple representations for visually identical text, such as precomposed vs. decomposed accented characters.

The application must choose:

- Accept and preserve original bytes/text verbatim?
- Normalize to a form like NFC at the boundary?
- Canonicalize before comparing IDs, deduplicating, or signing payloads?
- Disallow special characters in identifiers?

**Never auto-normalize everything**: for digitally signed payloads, opaque tokens, or byte-exact text, normalization can break protocol semantics.

### 7.4. Control Characters and Binary Data

For **text** fields, disallowing NUL/C0 control characters makes sense. For **binary payload** fields, text rules do not apply; a zero byte is completely valid.

Every field needs its own data type and policy.

## 8. A Typed Record Is Not Automatically a Valid Record

Java record:

```java
record ProgressEvent(
        long eventId,
        long courseId,
        int completedUnits
) {}
```

enforces only types. Values like:

```java
new ProgressEvent(-1L, 0L, -7)
```

still instantiate cleanly if the constructor performs no checks. To block invalid states from existing, add a **compact constructor**:

```java
record ProgressEvent(
        long eventId,
        long courseId,
        int completedUnits
) {
    ProgressEvent {
        if (eventId <= 0 || courseId <= 0
                || completedUnits < 0) {
            throw new IllegalArgumentException(
                    "Invalid progress data"
            );
        }
    }
}
```

When the decoder builds `ProgressEvent`, the constructor enforces local invariants. Yet constraints like “this `courseId` belongs to this learner” require querying authoritative state/authorization.

### 8.1. Parse First, Commit Later

**Risky design:**

```text
read item 1 -> write DB
read item 2 -> write DB
read item 3 -> invalid data -> reject frame
```

If the API promises **all-or-nothing**, this fails because items 1 and 2 already committed.

**Cleaner design:**

```text
Read and validate full bounded frame
        |
        v
Immutable List<ValidatedEvent>
        |
        v
Cross-record / authorization checks
        |
        v
Transactional commit per contract
```

For massive streams that cannot fit entirely in RAM, use **staging, checkpointed chunks, transactions, or published partial-success policies**, rather than falsely claiming atomicity over the whole stream.

## 9. Duplicate Fields and Duplicate IDs

Two distinct kinds of duplication exist:

**Duplicate fields within an object:**

```json
{
  "role": "student",
  "role": "admin"
}
```

Some JSON parsers allow duplicate keys keeping the first or last value; others reject them. If the validation layer reads `"student"` while execution reads `"admin"`, a **parser differential** vulnerability arises.

For fields governing permissions, money, identifiers, or versions, adopt a policy **rejecting duplicate keys** when formats/libraries support it, and keep behavior consistent across layers.

**Duplicate entity/event IDs within a batch:**

```text
E101: completed +1
E101: completed +1
```

This is not a syntax error. Business rules are required:

- Reject duplicates in the same batch?
- Collapse into one event if contents match?
- Return `ALREADY_APPLIED` per receipt?
- Return conflict if same ID carries a different payload?

Never silently apply duplicates as independent events when idempotency is required.

## 10. Versioning and Unknown Fields

Protocols evolve:

```text
v1: id, amount
v2: id, amount, label
v3: id, amount, label, sourceTimestamp
```

Consumer v1 receives a v3 frame. Behavior must be defined:

- Reject unsupported versions.
- Accept and ignore newer fields when format rules allow.
- Migrate older versions forward.
- Preserve unknown fields when forwarding, if required.
- Apply explicit defaults for missing older fields.

**Never assume every unknown field is safe to ignore.** A new field can alter security semantics or how older fields are computed.

### 10.1. Required/Optional/Default

Three distinct situations:

```text
Field absent
Field present with null
Field present with 0 / ""
```

An absent field need not equal `0`. For learner capacity, default `0` may mean **no seats left**, whereas missing may mean **not yet specified**.

Define per-field policies rather than letting Java defaults or serializer defaults dictate business rules.

### 10.2. Reserved Flags

If a header carries a `flags` byte, undefined bits need a policy:

- Must be 0 in v1.
- Or forward-compatible only under capability negotiation with defined semantics.

Blindly accepting and ignoring nonzero flags can mislead clients into thinking a feature (compression, signatures, permissions) is active while the server interprets bytes differently.

## 11. Java 17: Designing a Bounded Binary Frame

We define a simple `DOP1` protocol to study validation:

```text
Header (14 bytes, BIG_ENDIAN):
  magic         int32    4 bytes     0x444F5031 = "DOP1"
  version       uint8    1 byte      must equal 1
  flags         uint8    1 byte      must equal 0
  itemCount     int32    4 bytes     1..128
  payloadBytes  int32    4 bytes     0..(8192-14)

Each Event:
  eventId       int64    8 bytes     > 0
  amount        int32    4 bytes     0..1_000_000
  labelBytes    uint16   2 bytes     1..64
  label         UTF-8    labelBytes  strict decode

Max full frame: 8192 bytes
Max items/frame: 128
IDs within a frame must be unique
No trailing bytes allowed inside a frame
```

These numbers are **for this example**, not a universal DOP standard. The packet lacks checksums or signatures; integrity/authentication must be provided by a security protocol or dedicated mechanism when required. Byte validation never replaces source authentication.

### 11.1. Why Set a Minimum Bound?

Each record requires:

```text
8 bytes eventId
4 bytes amount
2 bytes labelLength
at least 1 byte label
----------------------
at least 15 bytes
```

Thus if the header declares 100 records with `payloadBytes=10`, we can **reject immediately** before allocating or parsing any records.

Conversely, `100 * 15` is only a **lower bound**, not proof that the payload holds actual labels. The parser must still check each record individually.

### 11.2. Single Frame vs. Multi-Frame Stream

- `decode(byte[])` accepts **exactly one frame**: array length must match the header.
- `readFrame(InputStream)` reads **one frame** from a stream after validating the header; subsequent bytes may belong to the next frame.
- Streaming does not read the entire socket at once or enforce connection-wide frame quotas on its own.

Separating these contracts avoids confusing *trailing garbage* with valid bytes of the next frame.

## 12. Complete Java 17 Program: Validating Before Allocation

Save as **`SerializationBoundaryDemo.java`**, compile, and run on Java 17+. The program **requires no libraries outside the JDK**.

It demonstrates:

1. Immutable `Event` enforcing local invariants.
2. UTF-8 encoder in `REPORT` mode so bad characters are never substituted.
3. Encoder checking total bytes and duplicate IDs **before allocating the frame**.
4. Decoder checking header, frame length, count, limits, UTF-8, IDs, and amounts.
5. `readFrame(InputStream)` checking the header before allocating payload storage.
6. Tests for round-trips, malformed lengths, invalid UTF-8, duplicate IDs, truncated frames, and frame limits.
7. Zero business side effects committed when parsing fails.

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class SerializationBoundaryDemo {
    private SerializationBoundaryDemo() {}

    private static final int MAGIC = 0x444F5031; // DOP1
    private static final byte VERSION = 1;

    private static final int HEADER_BYTES =
            Integer.BYTES + Byte.BYTES + Byte.BYTES
                    + Integer.BYTES + Integer.BYTES; // 14

    private static final int FIXED_RECORD_BYTES =
            Long.BYTES + Integer.BYTES + Short.BYTES; // 14

    private static final int MIN_RECORD_BYTES =
            FIXED_RECORD_BYTES + 1;

    private static final int MAX_FRAME_BYTES = 8192;
    private static final int MAX_ITEMS = 128;
    private static final int MAX_LABEL_BYTES = 64;
    private static final int MAX_AMOUNT = 1_000_000;

    private static final ByteOrder ORDER =
            ByteOrder.BIG_ENDIAN;

    public record Event(
            long eventId,
            String label,
            int amount
    ) {
        public Event {
            if (eventId <= 0
                    || amount < 0
                    || amount > MAX_AMOUNT) {
                throw new IllegalArgumentException(
                        "Invalid ID or amount"
                );
            }

            if (label == null || label.isBlank()) {
                throw new IllegalArgumentException(
                        "Label must not be blank"
                );
            }

            if (label.codePoints()
                    .anyMatch(Character::isISOControl)) {
                throw new IllegalArgumentException(
                        "Label contains control character"
                );
            }

            int byteCount = encodeUtf8(label).length;
            if (byteCount < 1
                    || byteCount > MAX_LABEL_BYTES) {
                throw new IllegalArgumentException(
                        "Label exceeds UTF-8 limit"
                );
            }
        }
    }

    private record Header(int count, int payloadBytes) {}

    // Do not replace malformed Unicode/UTF-16.
    private static byte[] encodeUtf8(String value) {
        try {
            ByteBuffer buffer = StandardCharsets.UTF_8
                    .newEncoder()
                    .onMalformedInput(
                            CodingErrorAction.REPORT
                    )
                    .onUnmappableCharacter(
                            CodingErrorAction.REPORT
                    )
                    .encode(CharBuffer.wrap(value));

            byte[] bytes = new byte[buffer.remaining()];
            buffer.get(bytes);
            return bytes;
        } catch (CharacterCodingException ex) {
            throw new IllegalArgumentException(
                    "Invalid Unicode string", ex
            );
        }
    }

    // Invalid UTF-8 byte sequences must be rejected.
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
        } catch (CharacterCodingException ex) {
            throw new IllegalArgumentException(
                    "Invalid UTF-8 data", ex
            );
        }
    }

    // Read only 14 header bytes and verify all limits
    // before accepting payload length.
    private static Header parseHeader(
            ByteBuffer input
    ) {
        input.order(ORDER);

        if (input.remaining() < HEADER_BYTES) {
            throw new IllegalArgumentException(
                    "Truncated header"
            );
        }

        int magic = input.getInt();
        int version = Byte.toUnsignedInt(input.get());
        int flags = Byte.toUnsignedInt(input.get());
        int count = input.getInt();
        int payloadBytes = input.getInt();

        if (magic != MAGIC || version != VERSION
                || flags != 0) {
            throw new IllegalArgumentException(
                    "Unsupported magic/version/flags"
            );
        }

        if (count < 1 || count > MAX_ITEMS) {
            throw new IllegalArgumentException(
                    "Record count out of bounds"
            );
        }

        int minPayload = Math.multiplyExact(
                count, MIN_RECORD_BYTES
        );

        if (payloadBytes < minPayload
                || payloadBytes >
                        MAX_FRAME_BYTES - HEADER_BYTES) {
            throw new IllegalArgumentException(
                    "Invalid payload length"
            );
        }

        return new Header(count, payloadBytes);
    }

    public static byte[] encode(List<Event> events) {
        Objects.requireNonNull(events, "events");

        List<Event> snapshot = List.copyOf(events);

        if (snapshot.isEmpty()
                || snapshot.size() > MAX_ITEMS) {
            throw new IllegalArgumentException(
                    "Invalid record count"
            );
        }

        List<byte[]> labels =
                new ArrayList<>(snapshot.size());

        Set<Long> ids = new HashSet<>();
        int payloadBytes = 0;

        // Validate all inputs and sum bytes before allocating.
        for (Event event : snapshot) {
            if (!ids.add(event.eventId())) {
                throw new IllegalArgumentException(
                        "Duplicate event ID in frame"
                );
            }

            byte[] label = encodeUtf8(event.label());
            if (label.length < 1
                    || label.length > MAX_LABEL_BYTES) {
                throw new IllegalArgumentException(
                        "Invalid label length"
                );
            }

            int recordBytes = Math.addExact(
                    FIXED_RECORD_BYTES, label.length
            );

            payloadBytes = Math.addExact(
                    payloadBytes, recordBytes
            );

            if (payloadBytes >
                    MAX_FRAME_BYTES - HEADER_BYTES) {
                throw new IllegalArgumentException(
                        "Frame exceeds limit"
                );
            }

            labels.add(label);
        }

        int totalBytes = Math.addExact(
                HEADER_BYTES, payloadBytes
        );

        ByteBuffer out = ByteBuffer
                .allocate(totalBytes)
                .order(ORDER);

        out.putInt(MAGIC);
        out.put(VERSION);
        out.put((byte) 0); // Reserved flags.
        out.putInt(snapshot.size());
        out.putInt(payloadBytes);

        for (int i = 0; i < snapshot.size(); i++) {
            Event event = snapshot.get(i);
            byte[] label = labels.get(i);

            out.putLong(event.eventId());
            out.putInt(event.amount());
            out.putShort((short) label.length);
            out.put(label);
        }

        return out.array();
    }

    public static List<Event> decode(byte[] frame) {
        Objects.requireNonNull(frame, "frame");

        if (frame.length < HEADER_BYTES
                || frame.length > MAX_FRAME_BYTES) {
            throw new IllegalArgumentException(
                    "Invalid frame size"
            );
        }

        ByteBuffer in = ByteBuffer.wrap(frame)
                .order(ORDER);

        Header header = parseHeader(in);

        if (in.remaining() != header.payloadBytes()) {
            throw new IllegalArgumentException(
                    "Actual bytes do not match header"
            );
        }

        List<Event> events =
                new ArrayList<>(header.count());

        Set<Long> ids = new HashSet<>();

        for (int i = 0; i < header.count(); i++) {
            if (in.remaining() < FIXED_RECORD_BYTES) {
                throw new IllegalArgumentException(
                        "Truncated record"
                );
            }

            long id = in.getLong();
            int amount = in.getInt();
            int labelLength =
                    Short.toUnsignedInt(in.getShort());

            if (labelLength < 1
                    || labelLength > MAX_LABEL_BYTES
                    || labelLength > in.remaining()) {
                throw new IllegalArgumentException(
                        "Invalid label length"
                );
            }

            byte[] encodedLabel =
                    new byte[labelLength];

            in.get(encodedLabel);
            String label = decodeUtf8(encodedLabel);

            Event event = new Event(id, label, amount);

            if (!ids.add(event.eventId())) {
                throw new IllegalArgumentException(
                        "Duplicate event ID in frame"
                );
            }

            events.add(event);
        }

        if (in.hasRemaining()) {
            throw new IllegalArgumentException(
                    "Frame has trailing bytes"
            );
        }

        return List.copyOf(events);
    }

    // Read exactly ONE frame from stream. Subsequent frames
    // may follow; do not read eagerly to EOF.
    public static List<Event> readFrame(
            InputStream source
    ) throws IOException {
        Objects.requireNonNull(source, "source");

        byte[] headerBytes =
                source.readNBytes(HEADER_BYTES);

        if (headerBytes.length != HEADER_BYTES) {
            throw new IOException(
                    "Stream ended mid-header"
            );
        }

        Header header = parseHeader(
                ByteBuffer.wrap(headerBytes)
                        .order(ORDER)
        );

        // Header already passed MAX_FRAME_BYTES/MAX_ITEMS.
        byte[] payload =
                source.readNBytes(header.payloadBytes());

        if (payload.length != header.payloadBytes()) {
            throw new IOException(
                    "Stream ended mid-payload"
            );
        }

        byte[] frame = new byte[
                HEADER_BYTES + header.payloadBytes()
        ];

        System.arraycopy(
                headerBytes, 0,
                frame, 0,
                HEADER_BYTES
        );

        System.arraycopy(
                payload, 0,
                frame, HEADER_BYTES,
                payload.length
        );

        return decode(frame);
    }

    private static void expectRejected(
            Runnable action
    ) {
        boolean rejected = false;

        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }

        if (!rejected) {
            throw new AssertionError(
                    "Malformed input must be rejected"
            );
        }
    }

    public static void main(String[] args)
            throws IOException {
        List<Event> original = List.of(
                new Event(101, "Hoàn thành", 3),
                new Event(202, "Bắt đầu", 5)
        );

        byte[] frame = encode(original);

        if (!decode(frame).equals(original)) {
            throw new AssertionError(
                    "Round-trip altered data"
            );
        }

        List<Event> streaming = readFrame(
                new ByteArrayInputStream(frame)
        );

        if (!streaming.equals(original)) {
            throw new AssertionError(
                    "Stream decode mismatch"
            );
        }

        // Payload length in header sits at offset 10.
        byte[] absurdLength = frame.clone();
        ByteBuffer.wrap(absurdLength)
                .order(ORDER)
                .putInt(10, MAX_FRAME_BYTES);

        expectRejected(() -> decode(absurdLength));

        // Byte sequence C3 28 is invalid UTF-8.
        byte[] invalidUtf8 = frame.clone();
        int firstLabelAt =
                HEADER_BYTES + FIXED_RECORD_BYTES;

        invalidUtf8[firstLabelAt] = (byte) 0xC3;
        invalidUtf8[firstLabelAt + 1] = (byte) 0x28;

        expectRejected(() -> decode(invalidUtf8));

        // Change second record's event ID to 101.
        byte[] duplicateId = frame.clone();

        int firstLabelBytes =
                encodeUtf8(original.get(0).label()).length;

        int secondRecordAt =
                HEADER_BYTES
                + FIXED_RECORD_BYTES
                + firstLabelBytes;

        ByteBuffer.wrap(duplicateId)
                .order(ORDER)
                .putLong(secondRecordAt, 101L);

        expectRejected(() -> decode(duplicateId));

        // Truncated frame, oversized frame, or duplicate ID.
        byte[] truncated = Arrays.copyOf(
                frame, frame.length - 1
        );

        expectRejected(() -> decode(truncated));

        expectRejected(() -> decode(
                new byte[MAX_FRAME_BYTES + 1]
        ));

        expectRejected(() -> encode(
                List.of(original.get(0), original.get(0))
        ));

        System.out.println(
                "Round-trip: " + original.size() + " events"
        );

        System.out.println(
                "Frame bytes: " + frame.length
        );

        System.out.println(
                "Malformed inputs: rejected"
        );
    }
}
```

### 12.1. Running and Output

```bash
javac SerializationBoundaryDemo.java
java SerializationBoundaryDemo
```

Output looks like:

```text
Round-trip: 2 events
Frame bytes: <actual frame length>
Malformed inputs: rejected
```

Frame length depends on the UTF-8 byte lengths of the two labels. The program self-checks round-trip, bounds, duplicate IDs, and corrupted frames before printing the final line.

### 12.2. Why Is `readFrame` Safer Than Reading the Whole Stream Then Parsing?

The code avoids:

```java
byte[] all = input.readAllBytes();
```

on an unbounded connection. Instead:

1. Reads only **14 bytes** of header.
2. Checks version/count/payload length.
3. Allocates only bounded payload storage.
4. Reads the exact payload of the current frame.
5. Hands the frame to the fully validating decoder.

**Limitation of this example:** `InputStream.readNBytes` can **block waiting for bytes**; it provides no timeout or connection cancellation. At the network layer, configure read deadlines/timeouts, connection quotas, and handling for slow clients.

### 12.3. Why Does `decode` Re-Check Frame Length?

A caller may invoke `decode(byte[])` directly without going through `readFrame`. Every parser must defend **its own public boundary**, never assuming callers already validated inputs.

`decode` rejects frames shorter than the header or above max length before creating lists. It then verifies `payloadBytes` matches actual remaining bytes in the array.

### 12.4. Why Use `Math.addExact` During Encoding?

If many items produce a total byte size exceeding `int`, ordinary arithmetic wraps silently. `Math.addExact` fails loudly instead of allocating the wrong size.

Here `MAX_ITEMS` and `MAX_LABEL_BYTES` are already small enough to avoid overflow; using `addExact` clarifies **design intent** and prevents bugs if limits grow later.

### 12.5. Why Validate `labelLength` Before Allocation?

The wire format uses `uint16`, which can declare up to 65,535 bytes. Yet the contract permits **at most 64 bytes**:

```java
if (labelLength < 1
        || labelLength > MAX_LABEL_BYTES
        || labelLength > in.remaining()) {
    throw new IllegalArgumentException(...);
}
```

Only after this check does the code execute `new byte[labelLength]`.

**Every untrusted length must be bounded before using it as an allocation size or pointer jump.**

### 12.6. Why Parse Everything Before Returning `List<Event>`?

`Event` instances are built locally inside the method; if the final record fails, it throws and **never returns a partial list**. No business side effects occur inside the decoder.

This prevents callers from accidentally committing half a frame when contracts demand all-or-nothing. Still, **business transactions** downstream must protect constraints that depend on current state.

### 12.7. Limitations of This Program

This is a teaching codec, not a full production protocol:

- No source authentication or signatures.
- No checksum; simple checksums also do not replace cryptographic MACs/signatures.
- No compression or encryption.
- No authorization check on `eventId`.
- No durable transaction/idempotency tracking.
- No schema migration for other versions.
- No global rate limits or per-connection frame quotas.
- No timeout in the `InputStream` layer.
- No Unicode normalization policy.
- Encoder assumes callers do not mutate the input list with a data race during encoding.

**The core lesson is validation order and resource limits**, not reproducing every protection layer of a production system.

## 13. Why Can `readAllBytes()` Be Dangerous?

Convenient code like:

```java
byte[] data = input.readAllBytes();
```

can be reasonable when **the source is already reliably bounded**, such as a small size-checked config file. Yet on sockets, file uploads, or unbounded third-party streams, it can pull **the entire payload** into RAM before the parser checks anything.

Similarly:

```java
Files.readAllBytes(path);
```

requires care when `path` can point to a huge user-controlled file.

### 13.1. Bounded Reading Technique

A general approach:

```text
remainingBudget = MAX_BYTES

loop:
    read at most min(chunkSize, remainingBudget + 1)
    if bytes exceed budget:
        reject and stop reading
```

In practice, be careful not to over-consume bytes from the next frame when a stream carries multiple frames. When reliable framing follows header validation, reading the **exact declared length** is cleaner.

### 13.2. Size Metadata Is Not Proof

HTTP `Content-Length`, `stat` file sizes, or `payloadBytes` in headers enable early checks, yet you must still verify **actual bytes read** and handle EOF/truncation.

With HTTP chunked transfer encoding, bodies may lack a fixed `Content-Length`; the application still must enforce a **total read byte limit** at the appropriate layer.

### 13.3. Slow Clients and Deadlines

Even if every frame is capped at 8 KiB, a client can trickle 1 byte per minute to pin connections open. Byte caps do not stop **time-based resource exhaustion**.

You need:

- Read deadlines / idle timeouts.
- Maximum concurrent connections.
- Rate limits or per-source quotas.
- Bounded queues.
- Cancellation and cleanup on disconnect.

**Space limits and time limits are two independent lines of defense.**

## 14. Compression Bombs and Decompressed Size

A 100 KiB compressed payload can expand to tens or hundreds of MiB depending on content and algorithm. Checking only:

```text
compressedBytes <= 1 MiB
```

does not cap **decompressed** size.

A complete policy requires:

```text
compressedBytes <= MAX_COMPRESSED
inflatedBytes <= MAX_INFLATED
records <= MAX_ITEMS
nestedDepth <= MAX_DEPTH
parseTime <= MAX_DURATION
```

### 14.1. Limiting During Decompression

Avoid:

```text
read compressed
decompress completely into byte[]
only then check length
```

By the time you check, the huge allocation has already occurred.

Decompress **in chunks**, counting output bytes and aborting immediately if `MAX_INFLATED_BYTES` is exceeded. If a format declares an uncompressed length, check it upfront yet **never trust it blindly**; still count actual bytes during decompression.

### 14.2. Compression Ratio Alone Is Insufficient

You can enforce a ratio guard like `inflated/compressed <= R`, yet:

- Very tiny payloads can legitimately have high compression ratios.
- Very large payloads can still exceed RAM even at low ratios.
- Some formats allow nested compression or content references.

**An absolute `max inflated bytes` cap is the primary hard limit**; ratio is only a supplementary signal.

### 14.3. Archives and Nested Containers

Zip/tar/import archives can contain:

- Thousands of tiny files with huge aggregate size.
- Multiple layers of nested archives.
- Paths with `../` or absolute paths.
- Symlinks or special entries.
- Duplicate/conflicting names under case normalization.

When extracting to a filesystem, beyond byte and file-count caps, verify **target paths resolve inside the permitted directory**. Valid byte parsing does not make file writes safe automatically.

## 15. Nested Structures and Depth Limits

JSON, XML, YAML, or object graphs can nest deeply:

```json
{"a": {"a": {"a": {"a": {"value": 1}}}}}
```

Without limits, recursive parsers can exhaust stack space, CPU, or allocate huge numbers of objects.

Enforce at least:

- `maxDepth`: object/list nesting depth.
- `maxTotalNodes`: total node count.
- `maxArrayLength`: per-array length.
- `maxMapEntries`: key/value pair count.
- `maxStringBytes`: string cap.
- `maxTotalDecodedBytes`: cumulative decode budget if needed.

### 15.1. Depth and Total Node Count Differ

A tree 1,000 levels deep with one child per level threatens the call stack. A tree only 5 levels deep with 1,000 children per node explodes in total nodes.

Enforce **both a depth cap and a total-work cap**.

### 15.2. Parsers Have Library-Specific Settings

Many JSON/XML/YAML libraries offer options capping nesting, max strings, max number lengths, or max tokens. Option names and defaults can change across **library versions**.

Saying “we use a popular parser” never guarantees document safety. Explicitly configure limits and test them in the deployed environment.

### 15.3. XML/YAML Have Format-Specific Hazards

XML allows entity expansion, external entities, and DTD/XXE in permissive parser configs. YAML supports aliases/references that expand compact inputs into massive structures or complex graphs depending on the library.

Disable unneeded features, cap expansions, and block external resource fetches unless contracts specifically require them.

## 16. JSON: Syntactically Valid Yet Semantically Dangerous

Several cases require explicit policy decisions.

### 16.1. Oversized Numbers

```json
{"eventId": 999999999999999999999999999999}
```

This integer exceeds `long`. One parser may use arbitrary precision, another may error or coerce to floating-point losing digits.

If `eventId` must be a `long`, **reject out-of-range values** rather than silently rounding.

### 16.2. Decimal vs. Binary Floating-Point

```json
{"price": 0.1}
```

If this represents money with decimal rules, parsing straight into `double` introduces binary representation error. You may need `BigDecimal` parsed from decimal strings with explicit rounding rules.

If this is simulation/telemetry data for SIMD, `double` can fit, provided NaN/Infinity policies, extreme bounds, and tolerances are defined.

### 16.3. Extra Fields and Mass Assignment

```json
{
  "displayName": "Learner",
  "isAdmin": true
}
```

If an API allows editing only `displayName`, letting a serializer auto-bind the whole payload onto a database entity risks altering unauthorized fields.

Use **explicit request DTOs/contracts** containing only accepted fields, enforce per-action permissions, and never bind untrusted inputs straight onto full mutable domain/DB entities.

### 16.4. Duplicate Keys

```json
{"amount": 1, "amount": 1000000}
```

If one layer reads the first value while another reads the last, checks and execution disagree. Configure an explicit parser policy: reject duplicate keys whenever contracts disallow them.

### 16.5. `null`, Missing, and Empty

```json
{}
{"label": null}
{"label": ""}
```

These three inputs can have distinct meanings. The API must choose **required**, **nullable**, **default**, and **tri-state** semantics per field rather than relying on default constructors.

## 17. Do Not Mix Parsed Raw Structures with Domain State

A `Map<String,Object>` from a JSON parser might contain:

```text
"courseId" -> Double / BigInteger / String / Integer
"amount"   -> null / String / Number
```

If the rest of the system keeps reading untyped maps, casting dynamically, and re-checking types, missed validation becomes likely.

A DOP pipeline normalizes into explicit types:

```text
Raw JSON tokens / byte frame
           |
           v
Parsing + schema validation
           |
           v
Immutable ValidatedEvent
           |
           v
Pure transformation
           |
           v
Authorized commit command
```

Benefits:

- Local invariants live in one constructor/factory.
- Processors avoid guessing `null`/types on hot paths.
- Tests cleanly separate malformed input from business logic.
- SoA/batches use a compact representation post-validation.
- Mutation ownership concentrates at commit boundaries.

### 17.1. Never Let “Validated” Be Just a Variable Name

An immutable record can still be instantiated with invalid values unless constructors/factories enforce invariants.

Furthermore, an object validated yesterday may no longer be **authorized** today if permissions or business state changed. Distinguish **valid by shape** from **authorized/consistent at commit time**.

## 18. Batches: One Bad Item Must Not Make the Contract Ambiguous

Given a batch:

```text
E101 valid
E102 valid
E103 negative amount
E104 valid
```

Possible designs:

**All-or-nothing:** if any item is invalid, reject the entire batch before causing side effects.

**Partial acceptance:** return per-ID outcomes, committing valid items per contract and clearly flagging rejected ones.

**Staging:** write raw bytes/parsed events to a staging area and validate or reconcile before publishing.

No single choice suits every business case. Yet responses must make clear:

- Which items committed?
- Which items did not commit?
- Which items can be retried?
- Which items need payload fixes?
- If a response drops after commit, how does deduplication work?

### 18.1. Retrying Cannot Fix Invalid Payloads

An event with `amount=-5` violating the schema will not become valid after 10 identical retries. Distinguish:

- **Permanent validation failure:** fix data or dead-letter.
- **Transient infrastructure failure:** safe to retry with backoff.
- **Unknown commit status:** requires idempotency/reconciliation.

When retrying a possibly-committed event after a timeout, send the exact same event ID; the backend needs atomic receipt/deduplication tied to the business mutation.

### 18.2. Bounded Batch Size

Even if each frame is capped at 8 KiB, an API accepting one million frames in one request/job still consumes huge resources.

Cap totals:

```text
maxFramesPerRequest
maxTotalItems
maxTotalBytes
maxInflatedBytes
maxQueuedBytes
maxInFlightBytes
maxExecutionTime
```

Batch structures are safe only when both total resources and semantics are controlled.

## 19. Streaming Parsers and the “No Unbounded Allocation” Principle

A good streaming parser reads token by token or record by record instead of holding the full input. Yet streaming **does not guarantee bounded memory**:

- Builders may still accumulate unbounded items into a list.
- A single string token may grow without limit.
- Parsers may expand entities/aliases.
- Slow consumers cause queues to swell.
- Aggregators may retain state for unbounded IDs.
- A schema may permit maps with millions of keys.

### 19.1. Total Pipeline Resources

Rough model:

\[
M_{\mathrm{live}}
=
M_{\mathrm{input}}
+M_{\mathrm{parser}}
+M_{\mathrm{pending}}
+M_{\mathrm{inflight}}
+M_{\mathrm{output}}
\]

With \(I\) batches in flight, live bytes grow with batch count and intermediate copies. Moving buffers off-heap also **does not eliminate** copy, encode/decode, or native-memory costs.

### 19.2. Backpressure

If parsing runs at 20,000 events/s while downstream commits 10,000 events/s, queues grow unless bounded.

Controls:

- Queues bounded by both item count and byte count.
- Pause reading streams/producers when queues fill.
- Rate-limit or reject per contract.
- Durable staging if buffering is required and permitted.
- Bound in-flight batches and timeouts.

**Never silently drop critical business events when queues fill** if contracts forbid data loss.

## 20. Serialization with SoA and ECS: Validate Before Writing Columns

In batch-processing systems, data may reside in **Structure of Arrays (SoA)**:

```text
eventIds[]   long
courseIds[]  long
amounts[]    int
statuses[]   byte
```

A hot loop can scan `amounts[]` contiguously, helping locality and potentially SIMD in certain kernels. Yet the parser must uphold:

```text
eventIds[i], courseIds[i], amounts[i], statuses[i]
```

all describe **the same event**.

### 20.1. Mid-Record Mutation Bugs

Risky design:

```text
parse event 1 -> append eventIds[0]
parse event 1 -> append amounts[0]

parse event 2 -> append eventIds[1]
parse event 2 -> invalid amount -> throw
```

Now columns have mismatched lengths. If the store is shared and already published `size=2`, consumers read misaligned data.

Safer approach:

1. Fully validate a record before appending.
2. Maintain a single owner for mutating columns.
3. Advance `size` only after writing **every column** of a row.
4. When batches must be atomic, write into a private workspace and publish once the full batch succeeds.
5. When sorting/compacting, apply one shared permutation across all columns and update `idToIndex`.

**SIMD does not replace input validation.** You can vectorize some numeric checks, yet error handling and invariants must remain explicit.

### 20.2. ECS and Entity IDs

In **Entity–Component–System (ECS)**, a network packet may request updating `Position`/`Velocity`. Check:

- Does the entity ID exist, and is the sender allowed to modify it?
- Are required components present?
- Are numeric fields finite and in-bounds?
- Are `layoutVersion`/generations still valid?
- Should unknown components be skipped or rejected?
- Is command ordering per entity preserved?

An ECS chunk's dense slot **is not a durable network identifier**. Sending slot `5` from a client and letting the server directly index slot `5` in its own store can mutate the wrong entity.

## 21. Reading Bytes Without Clear Ownership Breaks Correctness

A parser receiving `ByteBuffer`:

```java
ByteBuffer view = sharedBuffer.slice();
```

avoids copying payload bytes, yet the view shares backing memory. If the producer reuses the buffer while the parser validates, data can change between checks:

```text
validate amount = 3
producer overwrites backing bytes
commit amount = 3000
```

This is a **time-of-check/time-of-use (TOCTOU)** and data-ownership bug.

Solutions:

- Transfer exclusive buffer ownership to the parser until finished.
- Prohibit producer mutations after publication.
- Copy an independent snapshot at the trust boundary.
- Use appropriate synchronization/epoch protocols.
- Parse into immutable validated values before downstream reads.

**Never treat a read-only view as proof that backing bytes are immutable.** A read-only handle prevents writes only through that handle.

### 21.1. Copying Can Be a Security or Consistency Requirement

When input arrives in a mutable byte array managed elsewhere, a small copy ensures the exact same bytes are used for:

- Signature verification.
- Parsing data.
- Hashing/deduplication.
- Committing.

Skipping the copy may run faster, yet if bytes shift mid-pipeline, results cannot be trusted.

### 21.2. Never Confuse Parser Output with the Source of Truth

After decoding into an immutable `Event`, the data is only a **proposed** update; the business source of truth still validates permissions, versions, state transitions, and transactions.

Decoders should not directly write databases if you want crisp separation between parsing and committing.

## 22. Source Authentication, Integrity, and Validation Differ

A **schema-valid** packet does not prove it came from an authorized sender.

Three goals:

**Structural validation:** do bytes conform to format, limits, types, and invariants?

**Integrity/authentication:** were bytes unaltered, and did they originate from an authenticated party under the chosen protocol?

**Authorization:** is that party permitted to request this action on these specific IDs?

Example:

```text
Valid packet:
  eventId=101, learnerId=7, amount=100

Sender:
  learner 8
```

Structural validation does not stop learner 8 from editing learner 7's progress. Authorization checks using authenticated identity and authoritative records are mandatory.

### 22.1. CRC Is Not a Signature

CRCs/checksums catch many accidental transmission errors, yet **do not stop active attackers from modifying payloads and recomputing the CRC**.

Tamper-resistant integrity/authentication requires cryptographic mechanisms and key management; TLS protects transport, while application-level authentication/authorization remains necessary.

### 22.2. Signed Byte Scope and Canonicalization

If JSON is signed in one formatting, yet a consumer parses it into objects and re-serializes in a different field order, bytes change even when logical values match.

Explicitly specify:

- Are **raw wire bytes** signed, or a canonical representation?
- Are duplicate keys forbidden before verification?
- Does Unicode normalization apply?
- How are decimal numbers formatted?
- Is the body transformed or compressed at any layer?

A system signing payloads where parsing layers disagree creates vulnerabilities even though each layer looks “valid” in isolation.

## 23. Errors Must Be Structured Without Leaking Sensitive Data

An API can classify errors:

| Error Type | Example | Action |
| --- | --- | --- |
| `FRAME_TOO_LARGE` | Bytes exceed hard limit | Reject early, increment metric |
| `TRUNCATED_FRAME` | Missing header/payload | Reject, never commit |
| `UNSUPPORTED_VERSION` | Unsupported version | Negotiate/migrate |
| `MALFORMED_UTF8` | Invalid byte sequence | Reject |
| `INVALID_FIELD` | Negative amount | Reject or per-item status |
| `DUPLICATE_ID` | Duplicate ID in batch | Conflict per policy |
| `UNAUTHORIZED` | Lacks permission | Reject safely hiding sensitive existence |
| `BUSINESS_CONFLICT` | Incompatible state/version | Reconcile |
| `OVERLOADED` | Queue/quota full | Backpressure, bounded retry |

Our Java example uses simple `IllegalArgumentException`s. Production systems should return contract-defined error types while **omitting raw payloads** so logs, metrics, and error responses never expose sensitive data.

### 23.1. Errors Must Also Be Bounded

If a request triggers one million validation errors, returning one million error details becomes another DoS vector.

Cap error output:

```text
maxErrorDetails = 20
remainingErrorsCount = ... if safely computable
```

For sensitive inputs, never log raw tokens/passwords/PII. Prefer error codes, safe field names/offsets, and correlation IDs.

### 23.2. Do Not Leak Authorization Differences via Errors

An error message can accidentally reveal whether a `courseId` exists. Depending on the threat model, normalize error responses so unauthorized requesters cannot probe hidden entities.

## 24. Preventing Multi-Version and Schema-Evolution Bugs

A system with:

```text
Producer v3
Consumer v2
Stored snapshot v1
```

can suffer business corruption if versions disagree on defaults or unknown enums, even when parsing succeeds.

Requirements:

- Versioned schema documentation.
- Clear compatibility rules for required/optional fields.
- Backward/forward compatibility tests.
- Resource-bounded migrations preserving IDs.
- Version fields or capability negotiation.
- Unknown enum policy: reject, preserve, or map deterministically.
- Tests mixing payloads from multiple versions simultaneously.

### 24.1. Unknown Enums Are Dangerous with Arbitrary Defaults

Suppose a server receives:

```text
accessMode = "OWNER_ONLY_NEW"
```

An old consumer does not recognize the value. Defaulting to `"PUBLIC"` could accidentally expose private data.

For security-sensitive fields, enforce **fail-closed** contracts instead of permissive fallbacks.

### 24.2. Migrate Before or After Validation?

A clean pipeline:

```text
parse v1 strictly
    -> validate v1 structural constraints
    -> migrate v1 -> canonical v3
    -> validate canonical business constraints
```

Never run migrations over unbounded bytes or unverified structures. Likewise, valid v1 records might fail new v3 invariants; apply explicit migration rules rather than silently altering values.

## 25. Systematic Testing of Malformed Inputs

Never test only valid-data round-trips:

```text
decode(encode(event)) == event
```

Round-trips are essential, yet the encoder generates only **a tiny subset** of valid bytes. Decoders face malformed inputs an encoder would never emit.

### 25.1. Minimum Frame Test Matrix

| Test | Expectation |
| --- | --- |
| Empty frame | Reject |
| Header short by 1 byte | Reject |
| Wrong magic | Reject |
| Unsupported version | Reject |
| Non-zero reserved flag | Reject |
| Negative/0/over-max item count | Reject |
| Negative/over-max payload length | Reject |
| `count * minRecordBytes > payload` | Reject |
| Header length < actual bytes | Reject under single-frame contract |
| Header length > actual bytes | Reject |
| Record truncated before ID or length | Reject |
| Label length 0 | Reject |
| Label length > 64 bytes | Reject |
| Label length > remaining bytes | Reject |
| Malformed/overlong/truncated UTF-8 | Reject |
| Event ID 0 or negative | Reject |
| Amount negative or over max | Reject |
| Duplicate ID | Reject |
| Field with forbidden control chars | Reject |
| Valid multi-record frame | Succeed |
| Two back-to-back frames in stream | Decode each accurately |

### 25.2. Boundary-Value Testing

For `MAX_LABEL_BYTES=64`, test:

```text
0, 1, 63, 64, 65 bytes
```

For `MAX_ITEMS=128`, test:

```text
0, 1, 127, 128, 129 items
```

Never test only arbitrary middle values. Off-by-one bugs live at boundaries.

### 25.3. Property-Based Testing

Generate diverse valid records and assert:

```text
decode(encode(records)) == records
```

For malformed inputs:

```text
decode(bytes) -> ValidatedEvents
            OR controlled rejection
```

and verify the decoder never:

- Allocates beyond specified limits.
- Accepts frames with duplicate IDs when prohibited.
- Returns partial lists when atomic parsing is promised.
- Hangs indefinitely given finite input.
- Mutates business state when decoding fails.

Property tests should track generators, seeds, and minimized failing cases so bugs stay reproducible.

## 26. Fuzzing and Differential Testing

**Fuzzing** mutates byte sequences to uncover crashes, logic bugs, untested parser paths, and resource exhaustion.

For `DOP1`, a fuzzer can:

1. Start from valid seed frames.
2. Flip one or more bits in the header.
3. Replace count/length with 0, max, min, or huge values.
4. Truncate packets at every byte offset.
5. Duplicate records or alter IDs.
6. Inject malformed UTF-8 or control characters.
7. Change total payload size while keeping the old header.
8. Concatenate multiple frames or append trailing bytes.

### 26.1. Success Criteria

On invalid data:

- Parser returns controlled errors.
- Zero business side effects occur.
- Zero allocations from unchecked lengths.
- Zero out-of-bounds reads.
- Zero infinite loops.
- Zero sensitive payload leaks via exceptions/logs.

On valid data:

- Decoder preserves values.
- Invariants hold.
- Outputs have clear ownership.

### 26.2. Differential Parsing

When multiple services or libraries parse the same format, compare how each handles:

- Duplicate JSON keys.
- Huge numbers.
- Unicode normalization.
- Unknown enums/fields.
- Null vs. missing.
- NaN or special numeric literals if permitted.

**Two parsers accepting the same input with different interpretations** can be more dangerous than outright rejection.

## 27. Controlling Resources and Latency on Invalid Inputs

A parser fast on valid packets may crawl on inputs crafted to trigger worst-case paths:

- Deep nesting.
- Regex validation with catastrophic backtracking.
- Hash collisions in maps/indexes.
- Huge strings.
- Compression expansion.
- Huge numeric tokens.
- Tight loops generating exceptions and stack traces.
- Floods of tiny packets burning per-call overhead.

### 27.1. Avoid Complex Regexes on Hot Boundaries When Unnecessary

If an ID allows only `[A-Z0-9_-]{1,32}`, a linear character loop is far more predictable than a complex regex with hard-to-analyze backtracking.

Regexes are not inherently wrong, yet verify worst-case complexity and cap input length before matching.

### 27.2. Time Budgets and Cancellation

A service with a 100 ms SLA cannot spend 500 ms parsing untrusted input before business logic even starts.

Enforce:

```text
read timeout
parse deadline
max payload bytes
max nesting
max records
max CPU budget if supported by runtime
```

In Java, application deadlines do not instantaneously preempt CPU-bound functions; build explicit check/cancellation points or isolate workloads.

### 27.3. Per-Sender Quotas

A client can flood the system with **many valid frames**. Per-frame validation does not replace:

- Per-client/per-tenant rate limits.
- Total in-flight quotas.
- Authentication/authorization.
- Bounded queues and backpressure.
- Downstream circuit breakers or overload shedding.

**Syntactic validity never guarantees cheap processing or unlimited sending rights.**

## 28. Benchmarks: Measure Both Failure Paths and Success Paths

A codec can decode valid packets rapidly while leaking time into allocations and exception stack traces on invalid inputs.

Benchmark at least:

| Workload | What to Measure |
| --- | --- |
| Small valid frame | Throughput, fixed parse overhead |
| Near-max-size frame | Bytes/s, allocations, latency |
| Many small records | Object counts/GC |
| Multi-byte Unicode strings | UTF-8 validation cost |
| Early invalid header | Pre-allocation rejection cost |
| Invalid UTF-8 at end of frame | Worst-case parse work |
| Huge count/length | Verify controlled early rejection |
| Compressed bomb (if compressed) | Bounded inflated memory/time |
| Saturated queue | Backpressure and tail latency |
| Multiple workers | CPU contention, per-tenant fairness |

### 28.1. Metrics

- Validated bytes/s and records/s.
- p50/p95/p99 parse latency.
- Malformed input rate by error category.
- Heap allocations/GC and native memory if using direct buffers.
- Peak memory and in-flight bytes.
- Early pre-allocation rejection counts.
- Queue depth / queued bytes.
- Timeouts and aborted requests.
- Error-response bytes / logging overhead.
- Validly committed records, not merely requests/s.

A pipeline is not healthy if high throughput on happy paths hides OOM crashes on bad headers or lost updates.

### 28.2. JMH and End-to-End

**JMH** excels at microbenchmarking Java parse/encode with JIT warm-up, multiple forks, and blackhole consumption. Yet it misses network I/O, timeouts, databases, compression, and queues.

Complement it with **end-to-end load tests** using realistic data streams, payload sizes, and error rates.

Never run `System.nanoTime()` once and declare parser A faster than parser B across all CPUs and JDKs.

## 29. Common Mistakes

**1 — Trusting header lengths before allocating.** A few-byte packet can demand gigabytes of RAM.

**2 — Limiting only item counts.** A single giant item can still blow budgets.

**3 — Limiting only compressed size.** Inflated payloads can expand massively.

**4 — Calling `readAllBytes()` on unbounded streams.** Exhausts memory before validation begins.

**5 — Not checking `count * stride` for overflow.** Offsets/lengths can wrap.

**6 — Confusing signed `short` with `uint16`.** Misreads large lengths as negative.

**7 — Treating `String.length()` as UTF-8 byte count.** Unicode has variable byte widths.

**8 — Decoding invalid UTF-8 with default replacement on preserved keys.** Distinct inputs collapse silently.

**9 — Treating valid JSON as valid business data.** Schemas and permissions still apply.

**10 — Accepting duplicate JSON keys across disagreeing parsers.** Causes authorization bypasses.

**11 — Auto-binding requests straight to multi-field DB entities.** Risks overwriting protected fields.

**12 — Defaulting unknown security enums to permissive values.** Use fail-closed policies.

**13 — Treating `null`, missing, and empty identically.** Loses contract distinctions.

**14 — Validating per record without batch-wide validation.** Duplicate IDs and total caps still slip through.

**15 — Committing item-by-item before validating the whole atomic batch.** Creates partial mutations.

**16 — Validating only on the client.** State and permissions change before server commit.

**17 — Assuming read-only buffers are immutable.** Other writers can mutate backing bytes.

**18 — Assuming off-heap or SIMD eliminates input validation.** Memory layout and trust validation are orthogonal.

**19 — Not bounding total frames or queues.** Many valid frames still exhaust resources.

**20 — Testing only valid round-trips.** Decoders remain vulnerable to malformed bytes.

**21 — Omitting nesting depth or total-node limits.** Deep/wide structures exhaust stacks and heap.

**22 — Returning full error details and raw payloads.** Leaks data and overloads error pipelines.

**23 — Using CRC instead of authentication.** Attackers recompute checksums trivially.

**24 — Auto-normalizing signed payloads without a canonicalization contract.** Breaks signature checks.

**25 — Using exceptions for normal control flow on untrusted traffic unmeasured.** Creates stack-trace and GC churn.

**26 — Skipping ownership checks on shared parser buffers.** TOCTOU swaps validated bytes before commit.

**27 — Forgetting migration and unknown fields.** Producers and consumers on different versions diverge.

**28 — Applying one static limit config to all endpoints regardless of workload.** Too loose on sensitive endpoints, too tight on valid imports.

## 30. Practice Exercises

### 30.1. Exercise 1 — Layering Validation

A frame has:

```text
Header: count=2, payloadBytes=120
Record 1: id=101, amount=3, label="Hoàn thành"
Record 2: id=-5, amount=-1, label="Bắt đầu"
Requester: learner=7
Target course belongs to learner=8
```

Identify:

1. Which checks belong to framing?
2. Which checks belong to record invariants?
3. Which checks belong to authorization?
4. If the frame decodes before checking authorization, may record 1 commit early?
5. Which checks must repeat at the transaction boundary?

### 30.2. Exercise 2 — Limit Arithmetic

Format parameters:

```text
header = 14 bytes
fixed per record = 14 bytes
label = 1..64 bytes
max frame = 8192 bytes
max items = 128
```

Calculate:

1. Minimum payload for 128 records.
2. Maximum payload if every label is 64 bytes.
3. Does every 128-record batch fit in 8192 bytes?
4. If a header declares `count=128, payloadBytes=100`, at which step is it rejected?
5. Which additions/multiplications require overflow checks?

**Hint:** minimum payload `128 * 15 = 1920` bytes, theoretical maximum `128 * 78 = 9984` bytes, so the byte cap still matters.

### 30.3. Exercise 3 — Running Java 17

Starting from `SerializationBoundaryDemo`:

1. Compile/run and verify the round-trip.
2. Change version to 2, verify rejection.
3. Change reserved flag to 1, verify rejection.
4. Change count to -1 or 129, verify rejection.
5. Change record 1 amount to -1, verify rejection.
6. Append trailing bytes keeping old header, verify rejection.
7. Concatenate two frames in `ByteArrayInputStream`, call `readFrame` twice.
8. Observe what happens when misreading `long` as `LITTLE_ENDIAN`.

### 30.4. Exercise 4 — Strict UTF-8

Construct inputs containing:

- Valid `"Học"`.
- A multi-byte UTF-8 Unicode character.
- A NUL control character.
- An empty string.
- An unpaired surrogate in a Java `String`.
- A truncated UTF-8 byte sequence.

Decide whether each should encode/decode or reject per contract. Compare default `StandardCharsets.UTF_8` encoder/decoder with `REPORT` mode.

### 30.5. Exercise 5 — JSON Duplicate Keys

Given:

```json
{
  "role": "student",
  "role": "admin",
  "amount": 10
}
```

Answer:

1. If parser A keeps the first value and parser B keeps the last, what is the risk?
2. At which layer should duplicate-key policies sit?
3. If `role` is server-owned, should requests even be allowed to supply it?
4. How do you test compatibility when two services use different JSON libraries?

### 30.6. Exercise 6 — Compression Bombs

A compressed file is 512 KiB yet expands to 2 GiB.

1. Why is checking compressed size insufficient?
2. How should `maxInflatedBytes` and output caps be set?
3. Exactly when must decompression abort?
4. If an archive holds thousands of tiny entries, what extra limits are needed?
5. When extracting to a filesystem, how do you prevent path traversal?

### 30.7. Exercise 7 — Bounded Streaming

Design an endpoint receiving multiple frames over one connection:

```text
maxFrameBytes = 8 KiB
maxFramesPerConnection = 1000
maxQueuedBytes = 1 MiB
maxReadIdle = per SLA
```

Describe:

1. Why not use `readAllBytes`?
2. How to read headers before payloads.
3. How to preserve bytes belonging to the next frame.
4. How to pause producers when queues fill.
5. How to handle clients trickling one byte per minute.
6. How to clean up when connections drop mid-frame.

### 30.8. Exercise 8 — SoA and Atomic Parsing

A decoder appends directly into:

```text
ids[]
amounts[]
labels[]
```

Record #101 has malformed UTF-8 in `label` after ID and amount were already appended.

1. What state can the store end up in?
2. When may `size` be published?
3. How do you keep the whole batch atomic?
4. If partial success is allowed, what must the response report?
5. When compacting/sorting, which columns must share one permutation?

### 30.9. Exercise 9 — Buffer Ownership

A parser uses `ByteBuffer.slice()` on a buffer managed by a network thread. The network thread recycles the buffer while the parser checks `amount`.

1. Describe the TOCTOU bug.
2. Does `asReadOnlyBuffer()` stop the bug?
3. Choose between transferring ownership or copying a snapshot.
4. If payloads are large, how do you bound memory when copying?
5. If parsing fails, who is responsible for releasing/recycling the buffer?

### 30.10. Exercise 10 — Schema Evolution

Producer v3 sends:

```text
id, amount, label, accessMode
```

Consumer v2 understands only:

```text
id, amount, label
```

Decide:

1. May `accessMode` be skipped if it carries security semantics?
2. If the new version is incompatible, what error should be returned?
3. For optional fields not altering semantics, can forward compatibility hold?
4. How should missing, null, and defaults be specified?
5. Write tests for old-producer/new-consumer and vice versa.

### 30.11. Exercise 11 — Minimal Fuzzing

Write a test harness generating 10,000 byte mutations of a valid frame:

- Truncate frame at random offsets.
- Flip bits in count/length.
- Corrupt label bytes into invalid UTF-8.
- Introduce duplicate IDs.
- Append trailing bytes.
- Alter magic/version.

Log seeds and failing inputs; ensure the decoder either returns **valid invariant-preserving values** or rejects cleanly, never committing partial state.

### 30.12. Exercise 12 — Designing Metrics

A system receives 5,000 frames/s; 2% fail schema validation, 0.1% exceed size limits, and occasional timeouts occur.

Propose:

- Error counters by category.
- Histograms for frame lengths and parse latencies.
- Heap/native allocation and queue/in-flight byte metrics.
- Alerts on rejection-rate spikes.
- Logging practices avoiding raw payloads and PII.
- When to return rate-limit errors vs. validation errors.

## 31. Self-Check Questions

1. Why must every byte-receiving boundary treat inputs as untrusted?
2. How does successful parsing differ from schema validation?
3. Is a properly typed Java record automatically business-valid?
4. Which checks must precede `new byte[payloadLength]`?
5. Why do item-count caps not replace byte caps?
6. How do wire bytes differ from decoded bytes?
7. Why distinguish byte counts, code points, and `String.length()`?
8. Why decode UTF-8 with `CodingErrorAction.REPORT` in strict protocols?
9. Is Unicode normalization always safe on signed payloads?
10. Why must `Short.toUnsignedInt` still pair with byte caps?
11. What bugs do `Math.addExact` and `Math.multiplyExact` prevent?
12. How must truncated headers be handled?
13. How do consecutive frames in a stream differ from trailing bytes in a single-frame API?
14. Why is `readAllBytes()` unsafe on unbounded inputs?
15. Do byte caps stop slow-sending clients?
16. How do compression bombs bypass compressed-size checks?
17. Why cap both depth and total node counts?
18. How can duplicate JSON keys cause parser differentials?
19. Are missing, null, and empty always equivalent?
20. When must unknown enums be rejected?
21. Why does structural validation not replace authorization?
22. Does client-side validation replace server commit-time validation?
23. How must an all-or-nothing batch API handle one bad item?
24. Should a decoder perform business side effects?
25. Why does a read-only view not guarantee immutable backing bytes?
26. When is a small copy required for consistency?
27. Does SoA eliminate input validation?
28. Should ECS slot indexes be transmitted over the network as stable IDs?
29. Do CRCs protect against intentional tampering like MACs/signatures?
30. Which malformed frame tests are mandatory?
31. Why are valid round-trip tests insufficient for decoders?
32. Which invariants and resource limits must fuzzing verify?
33. When queues fill, how must streaming parsers apply backpressure?
34. Why measure both rejection latency and success throughput?
35. Can a protocol be parser-safe yet vulnerable to rate exhaustion?

## 32. Summary

**Invalid data, size limits, and boundary validation** sit at the heart of reliable serialization pipelines. Every byte from networks, files, queues, caches, or native boundaries must be bounded and interpreted under an explicit contract before entering business logic.

The critical order: **resource limits → framing/header validation → bounded allocation → strict decoding → schema/invariants → cross-record and permission checks → contract-aligned commit**. Never trust sender-supplied lengths/counts, ignore integer overflow, silently substitute invalid UTF-8, or call unbounded `readAllBytes`. Compression, nested structures, queues, and slow clients each require independent budgets for bytes, items, depth, time, and in-flight memory.

In **Data Oriented Programming**, place validated data into explicit-contract structures—immutable where appropriate—with clear mutation ownership and ID-to-index mappings. After validation, **SoA, ECS, batching, and SIMD** improve locality and throughput; they **never replace trust-boundary correctness**. Test malformed inputs, fuzz, verify versions, and benchmark failure paths too. **A good serializer is not merely fast on valid inputs—it fails safely, within bounds, and audibly on invalid ones.**

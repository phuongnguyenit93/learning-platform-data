# Mapping Records to JSON and Binary Data

## 1. From In-Memory Records to Exchange Data

In **Data Oriented Programming (DOP)**, a record is not merely an object sitting on the heap: it is a set of values with an **explicit contract**. When sending a record over HTTP, saving it to a file, writing an event, or transferring it between processes, we must decide how to turn it into a sequence of bytes. That step is **serialization**; reading the bytes and reconstructing typed data is **deserialization**.

Two common formats are **JSON**, human-readable and widespread in APIs, and **binary data**, which can encode lengths/types compactly and reduce overhead in certain workloads.

~~~text
         Untrusted source data
                    |
             parse / decode
                    |
        check schema and bounds
                    |
                    v
          Valid domain record
       (ID, counters, sourceVersion)
                    |
              pure compute
                    |
           Projection/result
              /         \
             v           v
         JSON wire   Binary wire
             \           /
              v         v
       File / HTTP / queue / IPC
~~~

**Key point:** a typed `record` in Java or an `interface` in TypeScript does not automatically create a data transmission protocol. You still must define field names, valid values, schema version, encoding, lengths, byte order, the meaning of `null`, numeric ranges, and how malformed data is handled.

After this lesson, you will be able to:

1. Distinguish logical data, runtime representation, and **wire format**.
2. Map records to JSON under a versioned schema, then decode with concrete validation.
3. Build a binary frame with a header, length prefix, byte order, and size limits.
4. Distinguish missing fields, `null`, default values, and invalid values.
5. Identify issues involving Unicode, large integers, floating-point numbers, arrays, IDs, and duplicate keys.
6. Design compatible schema changes that do not corrupt stored data.
7. Measure payload size, allocations, copies, throughput, and latency without trading away correctness.

Our running example is a learner's course progress record. We prioritize representing **contract-backed data** and **decoupling encode/decode from business logic**, before considering memory layout, batching, and SIMD if the workload proves they are warranted.

## 2. Three Representation Layers to Keep Separate

A single logical piece of data can be represented differently while retaining the same meaning.

| Layer | Example | Responsibility |
|---|---|---|
| **Domain record** | `Progress(courseId, learnerId, completedLessons, totalLessons, sourceVersion)` | Invariants, identity, business operations |
| **In-memory layout** | Java record, TypeScript object, SoA arrays, ECS components | How the runtime manages references, caches, ownership, and mutation |
| **Wire format** | UTF-8 JSON, a binary frame, Protobuf schema | Exchange/durable storage bytes, schema, compatibility |

Do not equate:

- `record Progress(...)` in Java with a fixed binary struct on disk. A record on the JVM still has a runtime-dependent object representation.
- `JSON.stringify(obj)` with an **immutable, validated copy**. It merely produces JSON text under JavaScript rules, which can drop or alter certain values.
- `ByteBuffer` with a finished protocol. `ByteBuffer` is a tool for reading/writing bytes; the protocol itself must be defined by you.
- A shorter binary frame with faster processing. Framing, compression, allocation, parsing, and the runtime environment determine actual cost.

### 2.1. Transmit Only Contract Fields

An internal object may contain caches, tokens, loggers, references to other entities, display names, or temporary state. A protocol should not grab every accessible field and serialize it indiscriminately.

~~~text
Internal model:
  courseId, learnerId, counters, version
  cachedScore, dbSession, accessToken, objectReference

Wire progress v1:
  schemaVersion, courseId, learnerId,
  completedLessons, totalLessons, sourceVersion
~~~

**Explicitly mapping from domain to DTO/wire record** prevents accidental data leaks and reduces coupling to internal object structure.

## 3. Contract for the Learner Progress Example

Define the logical record:

~~~text
Progress
  courseId          : non-empty ID
  learnerId         : non-empty ID
  completedLessons  : integer 0..1_000_000
  totalLessons      : integer 0..1_000_000
  sourceVersion     : non-negative integer

Invariant:
  completedLessons <= totalLessons
  business key = (courseId, learnerId)
~~~

Lesson conventions:

- Each ID is valid UTF-8, **1–128 bytes** long, not merely 128 characters. Strings must not be whitespace-only.
- Do not silently change case or apply Unicode normalization to IDs. Such operations can merge two distinct identifiers unless defined by the domain.
- `sourceVersion` in the Java domain is `long >= 0`. When exchanged as a **JSON number with JavaScript**, this v1 example restricts it to JS's safe integer range. If the full `long` range is needed, use a **decimal numeric string** or another schema convention.
- Completion ratio is **derived data** and need not appear in the source payload: `completionBps = 10000 × completedLessons / totalLessons` under a rounding rule, with `totalLessons=0` yielding 0.
- Do not use completed lesson counts as identity. Two rows for two different courses can share the same `learnerId`.

Example record:

~~~json
{
  "schemaVersion": 1,
  "courseId": "course-42",
  "learnerId": "learner-7",
  "completedLessons": 6,
  "totalLessons": 8,
  "sourceVersion": 4
}
~~~

`schemaVersion` belongs only to the **JSON wire**, and does not have to be stored alongside domain data. It describes **how to read the payload**, unlike `sourceVersion` which indicates the revision of the learner's progress.

### 3.1. Why Not Serialize Every Derived Value?

If the payload carries `completedLessons`, `totalLessons`, and `completionBps`, data can contradict itself:

~~~json
{
  "completedLessons": 6,
  "totalLessons": 8,
  "completionBps": 10000
}
~~~

Choose one of two policies:

- **Omit** `completionBps`; the consumer recomputes it from source fields using the published formula.
- **Transmit a projection** containing `completionBps`, but validate its relationship to source fields or declare that the projection is producer-owned with its own algorithm version.

In this lesson, wire progress v1 transmits raw counts; computing the ratio is a separate step to avoid two sources of truth.

## 4. JSON: Named-Field Representation with Dynamic Values

JSON has six value types: object, array, string, number, boolean, and `null`. It does not directly carry Java `long`, `Date`, `Set`, object references, raw bytes, or TypeScript discriminated unions.

| Domain | Typical JSON Choice | What Must Be Specified |
|---|---|---|
| ID/key | String | UTF-8 encoding, length, normalization rules |
| Small count/version | Number | Integer, value range, JS safe integer bound |
| Large version | Decimal string | Parse via BigInt/long, avoid imprecise JSON numbers |
| Boolean | `true`/`false` | Do not coerce `0/1` unless schema permits |
| Nullable field | `null` or missing field | Do the two states share meaning or differ? |
| Timestamp | ISO 8601 string with timezone | UTC, offset, precision, and parse rules |
| Bytes | Base64 string, number array, or other | Overhead, alphabet, max size |
| Set | JSON array | Uniqueness, ordering, when treated as a set |
| Sealed/tagged union | Object + `type` discriminator | Allowed variants, version, and variant payloads |

### 4.1. A JSON Number Is Not a Java `long`

JSON defines **number** syntax without requiring all consumers to preserve every 64-bit integer accurately. JavaScript `Number` uses IEEE 754 binary64, guaranteeing exact representation only for integers within:

\[
-(2^{53}-1)\le n\le 2^{53}-1.
\]

Example:

~~~typescript
const safe = Number.MAX_SAFE_INTEGER; // 9007199254740991
Number.isSafeInteger(safe);           // true
Number.isSafeInteger(safe + 2);       // false
~~~

Do not pass an arbitrary `long` as a JSON number assuming JavaScript will read it intact. A schema can choose:

~~~json
{
  "sourceVersion": "9007199254740993"
}
~~~

and specify that the field is a **decimal string**, which the JS consumer parses with `BigInt(...)` after validation. That constitutes **a different schema version** from the numeric v1 wire in our example; never silently switch number → string without updating the API contract.

### 4.2. Special Rules of `JSON.stringify`

~~~typescript
JSON.stringify({ a: undefined, b: null });
// {"b":null} — undefined properties are omitted from objects.

JSON.stringify({ x: NaN, y: Infinity });
// {"x":null,"y":null} — non-finite values become null.

JSON.stringify({ amount: 10n });
// TypeError on BigInt unless custom conversion is provided.
~~~

Additionally, `Date` serializes to a string via `toJSON()` when applicable; `Map`/`Set` do not automatically produce JSON arrays/objects carrying full business data as expected. These behaviors make “serializing domain objects directly” prone to semantic loss.

**Recommendation:** construct a wire DTO containing only specified fields, validate, and then stringify the DTO; do not rely on incidental behavior of internal objects.

## 5. Parsing JSON Is Receiving Untrusted Data

`JSON.parse(text)` checks JSON syntax; **it does not check the business schema**.

~~~typescript
const raw: unknown = JSON.parse(
  '{"courseId":"C","completedLessons":999}'
);
~~~

That JSON is completely valid syntactically, yet lacks `learnerId`, `totalLessons`, and `sourceVersion`. It must not be treated as a valid `Progress` record.

A safe decoder should proceed in order:

1. Limit **byte count**, time, and depth before/during parsing as supported by the library.
2. Parse into an **`unknown`** value; never force-cast to a domain type and trust it immediately.
3. Check for a plain object, required fields, data types, and version.
4. Check numeric bounds, UTF-8 byte lengths, IDs, and cross-field relationships.
5. Map **only allowed fields** into a new object/record.
6. Only then pass data to computation, storage, or downstream systems.

### 5.1. Missing Fields Differ from `null` and `0`

~~~json
{}
~~~

~~~json
{"completedLessons":null}
~~~

~~~json
{"completedLessons":0}
~~~

These three cases are distinct:

- **Missing:** the producer did not send the field.
- **`null`:** the producer explicitly sent a null/empty marker.
- **`0`:** a meaningful integer value.

If v1 requires `completedLessons`, the first two cases are errors; never implicitly convert `null` to `0`. If business logic allows nullability, the schema must state it explicitly.

In particular, for partial-update APIs (PATCH), **“leave unchanged,” “clear value,” and “set to 0”** are typically three distinct actions.

### 5.2. Duplicate JSON Keys

JSON text can contain the same member name multiple times:

~~~json
{
  "completedLessons": 2,
  "completedLessons": 100
}
~~~

Do not rely on duplicate keys to convey data. Many parsers, including JavaScript's `JSON.parse`, keep one value when encountering duplicate keys (in practice the last value usually wins); other systems may reject them or behave differently.

If a protocol requires **rejecting duplicate keys**, use a parser or validation layer operating on the **JSON text/token stream** that supports it. Once `JSON.parse` returns an object, you generally cannot tell whether duplicate keys originally existed.

### 5.3. Do Not Trust Sensitive Property Names

When handling untrusted objects, avoid:

~~~typescript
// Never merge arbitrary network data into privileged objects:
// Object.assign(internalConfig, parsedFromNetwork);
~~~

Special property names like `__proto__` or `constructor` can pose risks in unsafe merge/assignment patterns. This lesson **extracts only allowlisted fields** and constructs a fresh result object; never spread unvalidated properties into internal structures.

## 6. TypeScript: JSON v1 Contract and Strict-Validation Decoder

To illustrate, construct a domain object after validating the payload. Bound IDs by **UTF-8 byte length**, not solely `string.length`.

~~~typescript
type Progress = Readonly<{
  courseId: string;
  learnerId: string;
  completedLessons: number;
  totalLessons: number;
  sourceVersion: number;
}>;

type ProgressWireV1 = Readonly<Progress & {
  schemaVersion: 1;
}>;

const MAX_JSON_BYTES = 4096;
const MAX_ID_BYTES = 128;
const MAX_LESSONS = 1_000_000;
const encoder = new TextEncoder();

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function isWellFormedUtf16(s: string): boolean {
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    if (c >= 0xd800 && c <= 0xdbff) {
      if (i + 1 === s.length) return false;
      const next = s.charCodeAt(++i);
      if (next < 0xdc00 || next > 0xdfff) return false;
    } else if (c >= 0xdc00 && c <= 0xdfff) {
      return false;
    }
  }
  return true;
}

function requireId(value: unknown, field: string): string {
  if (typeof value !== "string" ||
      value.trim().length === 0 ||
      !isWellFormedUtf16(value)) {
    throw new Error("INVALID_ID: " + field);
  }
  const bytes = encoder.encode(value);
  if (bytes.length < 1 || bytes.length > MAX_ID_BYTES) {
    throw new Error("INVALID_ID_BYTES: " + field);
  }
  return value;
}

function requireInt(
  value: unknown, field: string, upper: number
): number {
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) ||
      value < 0 || value > upper) {
    throw new Error("INVALID_NUMBER: " + field);
  }
  return value;
}

function requireExactKeys(
  object: Record<string, unknown>,
  expected: readonly string[]
): void {
  const actual = Object.keys(object).sort();
  const want = [...expected].sort();
  if (actual.length !== want.length ||
      actual.some((key, i) => key !== want[i])) {
    throw new Error("UNEXPECTED_OR_MISSING_FIELD");
  }
}

function parseProgressJson(text: string): Progress {
  if (encoder.encode(text).byteLength > MAX_JSON_BYTES) {
    throw new Error("JSON_TOO_LARGE");
  }

  const raw: unknown = JSON.parse(text);
  if (!isObject(raw)) throw new Error("EXPECTED_OBJECT");
  requireExactKeys(raw, [
    "schemaVersion", "courseId", "learnerId",
    "completedLessons", "totalLessons", "sourceVersion"
  ]);
  if (raw.schemaVersion !== 1) {
    throw new Error("UNSUPPORTED_SCHEMA_VERSION");
  }

  const courseId = requireId(raw.courseId, "courseId");
  const learnerId = requireId(raw.learnerId, "learnerId");
  const completedLessons = requireInt(
    raw.completedLessons, "completedLessons", MAX_LESSONS
  );
  const totalLessons = requireInt(
    raw.totalLessons, "totalLessons", MAX_LESSONS
  );
  const sourceVersion = requireInt(
    raw.sourceVersion, "sourceVersion", Number.MAX_SAFE_INTEGER
  );
  if (completedLessons > totalLessons) {
    throw new Error("COMPLETED_EXCEEDS_TOTAL");
  }

  return {
    courseId, learnerId,
    completedLessons, totalLessons, sourceVersion
  };
}

function toJson(progress: Progress): string {
  // progress must be a validated domain record.
  const wire: ProgressWireV1 = {
    schemaVersion: 1,
    courseId: progress.courseId,
    learnerId: progress.learnerId,
    completedLessons: progress.completedLessons,
    totalLessons: progress.totalLessons,
    sourceVersion: progress.sourceVersion
  };
  return JSON.stringify(wire);
}

const p = parseProgressJson(JSON.stringify({
  schemaVersion: 1, courseId: "course-42", learnerId: "learner-7",
  completedLessons: 6, totalLessons: 8, sourceVersion: 4
}));
const encoded = toJson(p);
const replay = parseProgressJson(encoded);
if (JSON.stringify(p) !== JSON.stringify(replay)) {
  throw new Error("ROUND_TRIP_MISMATCH");
}
~~~

### 6.1. Properties and Limits of This Example

- The decoder returns a **new object with exact five domain fields**, never copying unknown input fields.
- `sourceVersion` is checked as a **JS safe integer** so precision is never silently lost.
- `TextEncoder` measures UTF-8 size; `isWellFormedUtf16` rejects lone surrogates before the encoder replaces them with replacement characters.
- Validation uses a **strict unknown-fields** policy for v1. This is intentional; if forward compatibility by ignoring unknown fields is desired, update the policy and tests accordingly.
- `requireExactKeys` checks parsed object key names; it **does not detect duplicate JSON keys in raw text**.
- `toJson` assumes its argument is already valid. At untrusted public boundaries, re-validate or restrict `Progress` creation to validated constructors/factories.
- The round-trip check at the end works here because both objects were built with the same property order. Stronger correctness tests should compare **each field's value** rather than relying on `JSON.stringify` of arbitrary objects for equality.

### 6.2. Rejecting Oversized Payloads Must Happen at the Right Place

The code checks the size of **text already in RAM**. For HTTP/files, the transport layer must bound the byte stream **before loading/parsing the entire payload** to defend against huge payloads. Likewise, JSON nesting depth and total array element counts generally need to be enforced in an appropriate parser/transport layer.

## 7. Mapping to JSON Does Not Make Data Immutable

In a pure function, the same data and rules produce the same **wire value**. Yet if the source object is mutated while the serializer reads it, the output can mix states:

~~~text
Worker A:
  reads completedLessons from new snapshot

Worker B:
  modifies totalLessons on shared object

Worker A:
  reads totalLessons from old / different-point-in-time snapshot
~~~

Calling `JSON.stringify` faster will not fix this. You need a **stable snapshot**, clear ownership, or synchronization at mapping time.

### 7.1. Copies and Views

- Copying a new DTO protects **top-level property** boundaries, but nested mutable data may still share aliases.
- `Object.freeze` is shallow by default, not deep immutability.
- In Java, a `record` containing a `List` or `byte[]` can still hold nested mutable data.
- When using `ByteBuffer` views or typed-array views, consider who has permission to write to the backing storage.

DOP's goal is **clear ownership and state at boundaries**, not mechanically copying at every step.

## 8. From JSON Text to UTF-8 Bytes

A JSON string is not directly a stable byte sequence across all transports. When sending over a network or writing to a file, specify the **character encoding**, usually UTF-8.

~~~text
Domain Progress
    |
    v
JSON object fields
    |
    v
JSON text (Unicode)
    |
    v
UTF-8 encoding
    |
    v
Byte sequence
~~~

For example, the character `"Đ"` is UTF-8 encoded into multiple bytes, not one byte. `string.length` in JavaScript counts UTF-16 code units, and Java's `String.length()` also counts UTF-16 code units; neither **directly gives the UTF-8 byte count**.

### 8.1. Message Boundaries Must Also Be Defined

A TCP connection transfers a **byte stream**, not automatic boundaries for individual send calls. If two JSON objects are sent back-to-back:

~~~text
{"id":"A"}{"id":"B"}
~~~

the consumer cannot run `JSON.parse` on the whole string to see two independent records without a framing protocol.

Options include:

- One JSON document per HTTP request/response, with framing handled by HTTP.
- **NDJSON**: each line is one JSON value, requiring newline and escaping rules.
- **Length-prefixed JSON**: writing the UTF-8 byte count before the payload.
- A JSON array containing the entire batch, bounded in size.

Do not confuse newlines inside strings (properly escaped in JSON) with newlines separating records. Streams need clear protocols for mid-stream errors, line/length limits, and retry mechanisms.

### 8.2. Canonical JSON, Checksums, and Signatures

Two JSON strings can represent **the same value** with different bytes:

~~~json
{"courseId":"C","learnerId":"L"}
~~~

~~~json
{
  "learnerId": "L",
  "courseId": "C"
}
~~~

JSON objects have unordered field names; whitespace may also differ. Therefore, do not hash/sign arbitrary JSON and assume every language will emit **the exact same byte sequence**.

If signing payloads or comparing byte-stable checksums across systems, agree on a **canonicalization method** covering key sorting, number formatting, escaping, and Unicode handling; or sign a tightly specified, versioned binary format. Also define **whether signing occurs before or after compression** and whether metadata like `schemaVersion` is included in the signed data.

## 9. Why Use Binary Data?

A binary protocol can avoid repeating field names on every record, use fixed bit widths for numeric fields, and enable parsing without going through JSON text syntax.

| Criterion | JSON | Schema-Backed Binary |
|---|---|---|
| Human readability | Convenient | Requires decoder/tooling |
| Field names | Present in every object | Can reside in schema instead of payload |
| Exact integers | Depends on consumer/rules | Can pick explicit int32/int64 |
| String encoding | JSON text, typically UTF-8 on wire | Must declare charset/length |
| Byte order | Not applicable to text numbers | Must declare endianness |
| Extensibility | Easy to add fields with policy | Depends on tagged fields/schema/version |
| Ignoring unknown fields | Per parser/decoder policy | Per protocol |
| Manual debugging | Easier | Needs schema, hex dump, or tooling |
| Speed/size | Depends on data and parser | Potentially better, must benchmark |

**Binary does not automatically mean safe or fast by default.** A binary decoder with wrong lengths, overflows, or endianness can read past buffer bounds; an unversioned protocol can become harder to upgrade than JSON.

## 10. Define Binary Protocol v1 Before Writing ByteBuffer Code

We design **one frame containing one `Progress` record**; no compression and no checksum yet. Choose **big-endian (network byte order)** so implementations across different architectures agree.

~~~text
Offset    Size           Field                      Encoding
0         4 bytes        Magic "DOPS"               ASCII bytes
4         1 byte         Binary protocol version    unsigned, must = 1
5         1 byte         Flags                      unsigned, must = 0
6         4 bytes        Payload length             uint32 big-endian
10        ...            Payload                    detailed below

Payload (in exact order):
  2 bytes      courseIdLength       uint16, big-endian
  N bytes      courseIdBytes        UTF-8, 1 <= N <= 128
  2 bytes      learnerIdLength      uint16, big-endian
  M bytes      learnerIdBytes       UTF-8, 1 <= M <= 128
  4 bytes      completedLessons     int32 big-endian, >= 0
  4 bytes      totalLessons         int32 big-endian, >= 0
  8 bytes      sourceVersion        int64 big-endian, >= 0
~~~

Contract:

- Payload length is the **number of bytes after the header**, excluding the 10-byte header.
- Each ID is 1 to 128 valid UTF-8 bytes, non-empty/non-blank. In Java, encoding and decoding must reject malformed UTF-16/UTF-8 instead of silently substituting characters.
- Both lesson counts lie within `0..1_000_000` and `completedLessons <= totalLessons`.
- Version in the **header** = 1 identifies the protocol layout; `sourceVersion` in the **payload** identifies the progress revision.
- Flags in v1 must equal 0; reject any other value rather than interpreting bytes under an unknown feature.
- The parser rejects **truncated payloads, trailing bytes, bad magic, unknown versions, or inconsistent lengths**.

Payload size:

\[
L = 2+N+2+M+4+4+8 = 20+N+M.
\]

Frame size:

\[
F = 10 + L = 30+N+M.
\]

With `courseId="C"` (1 byte UTF-8) and `learnerId="L"` (1 byte), `L=22` and the frame is **32 bytes** long. That is a specification length, **not a benchmark**.

### 10.1. Why Are Lengths and Bounds Still Needed?

If a decoder trusts a network-supplied length directly and allocates a massive array, an attacker can cause **memory exhaustion**. Computing lengths via unchecked integer addition can lead to overflow or out-of-bounds reads.

This lesson's protocol caps each ID at 128 bytes, so `L <= 276`. The decoder should reject payloads longer than **276 bytes** and avoid allocating based on untrusted lengths before validation.

### 10.2. A Binary Frame Is Not a Memory Dump of a Java Record

Never do anything like:

~~~text
serialize = copy raw bytes of an object from the JVM heap
~~~

References, object headers, alignment, and `String` heap internals do not form a portable protocol. You must **explicitly write each field** in the agreed order and encoding.

## 11. Java 17: Complete Binary Encoder and Decoder

We implement the v1 protocol exactly as defined, with no serialization libraries outside the JDK. This example emphasizes **checking before reading**, **byte bounds**, and **value round-trip**, rather than chasing peak throughput.

### 11.1. Source Code `ProgressBinaryDemo.java`

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Objects;

public final class ProgressBinaryDemo {
    private static final int MAGIC = 0x444F5053; // ASCII "DOPS"
    private static final int HEADER_BYTES = 10;
    private static final int MAX_ID_BYTES = 128;
    private static final int MAX_PAYLOAD = 20 + 2 * MAX_ID_BYTES;
    private static final int MAX_LESSONS = 1_000_000;

    public record Progress(
        String courseId,
        String learnerId,
        int completedLessons,
        int totalLessons,
        long sourceVersion
    ) {
        public Progress {
            validateId(courseId);
            validateId(learnerId);
            if (completedLessons < 0 ||
                totalLessons < 0 ||
                completedLessons > totalLessons ||
                totalLessons > MAX_LESSONS ||
                sourceVersion < 0) {
                throw new IllegalArgumentException("Invalid progress");
            }
        }
    }

    // Strict byte encoder: do not silently replace malformed surrogates.
    private static byte[] utf8Bytes(String value)
            throws CharacterCodingException {
        ByteBuffer encoded = StandardCharsets.UTF_8.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .encode(CharBuffer.wrap(value));

        byte[] result = new byte[encoded.remaining()];
        encoded.get(result);
        if (result.length < 1 || result.length > MAX_ID_BYTES) {
            throw new IllegalArgumentException("Invalid ID byte length");
        }
        return result;
    }

    private static void validateId(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invalid ID");
        }
        try {
            utf8Bytes(id);
        } catch (CharacterCodingException e) {
            throw new IllegalArgumentException("Malformed ID text", e);
        }
    }

    private static void requireRemaining(ByteBuffer src, int bytes) {
        if (bytes < 0 || src.remaining() < bytes) {
            throw new IllegalArgumentException("Truncated frame");
        }
    }

    public static byte[] encode(Progress value)
            throws CharacterCodingException {
        Objects.requireNonNull(value, "value");
        byte[] course = utf8Bytes(value.courseId());
        byte[] learner = utf8Bytes(value.learnerId());
        int payload = 20 + course.length + learner.length;

        ByteBuffer dst = ByteBuffer
            .allocate(HEADER_BYTES + payload)
            .order(ByteOrder.BIG_ENDIAN);

        dst.putInt(MAGIC);
        dst.put((byte) 1);  // protocol version
        dst.put((byte) 0);  // reserved flags
        dst.putInt(payload);

        dst.putShort((short) course.length);
        dst.put(course);
        dst.putShort((short) learner.length);
        dst.put(learner);
        dst.putInt(value.completedLessons());
        dst.putInt(value.totalLessons());
        dst.putLong(value.sourceVersion());

        return dst.array();
    }

    private static String readId(ByteBuffer src)
            throws CharacterCodingException {
        requireRemaining(src, 2);
        int size = Short.toUnsignedInt(src.getShort());
        if (size < 1 || size > MAX_ID_BYTES) {
            throw new IllegalArgumentException("Invalid ID length");
        }
        requireRemaining(src, size);
        byte[] bytes = new byte[size];
        src.get(bytes);

        String id = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
        if (id.isBlank()) {
            throw new IllegalArgumentException("Blank ID");
        }
        return id;
    }

    public static Progress decode(byte[] frame)
            throws CharacterCodingException {
        Objects.requireNonNull(frame, "frame");
        if (frame.length < HEADER_BYTES) {
            throw new IllegalArgumentException("Short header");
        }

        ByteBuffer src = ByteBuffer.wrap(frame)
            .order(ByteOrder.BIG_ENDIAN);
        if (src.getInt() != MAGIC) {
            throw new IllegalArgumentException("Invalid magic");
        }
        int version = Byte.toUnsignedInt(src.get());
        int flags = Byte.toUnsignedInt(src.get());
        if (version != 1 || flags != 0) {
            throw new IllegalArgumentException("Unsupported protocol");
        }

        // For this protocol, max length is 276, so signed int suffices.
        int payload = src.getInt();
        if (payload < 22 || payload > MAX_PAYLOAD ||
            src.remaining() != payload) {
            throw new IllegalArgumentException("Invalid frame length");
        }

        String courseId = readId(src);
        String learnerId = readId(src);
        requireRemaining(src, 4 + 4 + 8);
        int completed = src.getInt();
        int total = src.getInt();
        long sourceVersion = src.getLong();
        if (src.hasRemaining()) {
            throw new IllegalArgumentException("Trailing bytes");
        }

        return new Progress(
            courseId, learnerId, completed, total, sourceVersion
        );
    }

    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args)
            throws CharacterCodingException {
        Progress input = new Progress(
            "course-42", "learner-7", 6, 8, 4L
        );
        byte[] frame = encode(input);
        Progress decoded = decode(frame);
        check(input.equals(decoded), "Round-trip mismatch");

        // Frame truncated by one byte must be rejected.
        byte[] truncated = Arrays.copyOf(frame, frame.length - 1);
        try {
            decode(truncated);
            throw new AssertionError("Truncated frame accepted");
        } catch (IllegalArgumentException expected) {
            // Expected per contract.
        }

        // Unknown protocol version must be rejected.
        byte[] unknownVersion = frame.clone();
        unknownVersion[4] = (byte) 2;
        try {
            decode(unknownVersion);
            throw new AssertionError("Unknown version accepted");
        } catch (IllegalArgumentException expected) {
            // Expected per contract.
        }

        // Invalid UTF-8 in courseId must be rejected.
        byte[] malformedUtf8 = frame.clone();
        malformedUtf8[12] = (byte) 0xFF;
        try {
            decode(malformedUtf8);
            throw new AssertionError("Malformed UTF-8 accepted");
        } catch (CharacterCodingException expected) {
            // Strict decoder caught error.
        }

        System.out.println("PASS; frameBytes=" + frame.length);
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac --release 17 ProgressBinaryDemo.java
java ProgressBinaryDemo
~~~

Expected output for the two example IDs:

~~~text
PASS; frameBytes=48
~~~

*Length check:* `"course-42"` is 9 ASCII bytes, `"learner-7"` is 9 bytes. Frame length is `30 + 9 + 9 = 48` bytes.

### 11.2. Why Validate Both Before and After Decoding?

- `validateId` ensures values created inside Java satisfy basic domain contracts.
- `utf8Bytes` uses a strict encoder and checks byte limits for **wire input**.
- `decode` validates header, version, flags, and payload length **before reading fields**.
- `readId` validates length before allocating a small byte array and decoding strict UTF-8.
- `new Progress(...)` re-validates `completed <= total` and non-negative version after decoding.
- `src.hasRemaining()` ensures the parser **consumed every byte cleanly** under v1.

This is a full-frame in-RAM decoder, **not a full streaming parser**, with no checksum, digital signature, or encryption. It demonstrates a small protocol whose contract is independent of Java object layout.

### 11.3. Version and Language Limits

Java's `sourceVersion` uses `long`, so binary can represent values above `Number.MAX_SAFE_INTEGER`. However, JSON v1 in the TypeScript example only supports `sourceVersion` **safe for JS numbers**. When passing the same record across both formats, confirm it lies within the **common domain**, or define JSON v2 transmitting `sourceVersion` as a decimal string.

A sound codec does not silently round or truncate values just to emit output. If a record cannot be represented in a given wire schema, return a clear coded error.

## 12. Reading Binary Bytes in Hex and Verifying Endianness

With `courseId="C"`, `learnerId="L"`, `completedLessons=6`, `totalLessons=8`, `sourceVersion=4`, a frame under the protocol above can be broken down by group:

~~~text
44 4F 50 53              Magic "DOPS"
01                       Version 1
00                       Flags
00 00 00 16              Payload length = 22 bytes

00 01 43                 courseId length = 1, bytes = "C"
00 01 4C                 learnerId length = 1, bytes = "L"
00 00 00 06              completedLessons = 6
00 00 00 08              totalLessons = 8
00 00 00 00 00 00 00 04  sourceVersion = 4
~~~

Total = 32 bytes. If the encoder switched to little-endian while the decoder still read big-endian, the two sides could misread lengths or numeric values completely.

### 12.1. Signed and Unsigned

Java's `byte` and `short` are **signed** integer types, whereas the protocol uses `uint8`/`uint16`:

~~~java
int u8 = Byte.toUnsignedInt(src.get());
int u16 = Short.toUnsignedInt(src.getShort());
~~~

We intentionally read the `uint32` payload length with `getInt()` and then **reject anything outside the small range 22..276**. Thus we do not need full 32-bit unsigned handling up to `2^32-1` in this protocol. For more general protocols, convert and check `uint32` using a sufficiently wide type before allocating.

### 12.2. Fixed-Width Numbers Still Need Value Ranges

Storing `completedLessons` as `int32` does not mean every `int32` bit pattern is valid. Negative values, values exceeding the lesson cap, or `completed > total` must be rejected when building the domain record.

Similarly, `sourceVersion` is stored as signed `int64` but only accepts `>= 0`. Field size is **storage width**, not an automatic expression of every business invariant.

### 12.3. Floating-Point and Byte Order

If another protocol transmits `float32`/`float64`, specify IEEE 754 width, endianness, NaN/infinity, signed zero, and rounding rules. Do not assume JSON numbers and binary `float32` share the same value domain or bit-exact results.

For completion ratios, using **two integer counts** or well-defined basis points is easier to verify than transmitting a float and having each side round differently.

## 13. Reading Multiple Frames from a Stream Requires an Additional Framing Layer

`decode(byte[])` requires receiving **exactly one complete frame**. On a TCP/file stream, a single read can return:

- Only part of a header.
- A header plus part of a payload.
- Multiple back-to-back frames.

Never assume `read()` always returns a full record in one call.

A valid stream:

~~~text
byte stream:
  [header1][payload1][header2][payload2][header3][payload3]
      |        |        |        |        |        |
      +--- frame 1 -----+        |        |        |
                        +--- frame 2 -----+        |
                                           frame 3 ...
~~~

### 13.1. Read the Header First, Check Length Before Allocating

Java 17 sketch for one frame:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;

// Place inside an appropriate helper/class.
// Returns null only when EOF occurs cleanly at the start of a frame.
static byte[] readOneFrame(InputStream in) throws IOException {
    final int headerBytes = 10;
    final int maxPayload = 276;
    byte[] header = in.readNBytes(headerBytes);
    if (header.length == 0) return null;
    if (header.length != headerBytes) {
        throw new EOFException("Truncated header");
    }

    ByteBuffer h = ByteBuffer.wrap(header)
        .order(ByteOrder.BIG_ENDIAN);
    int magic = h.getInt();
    int version = Byte.toUnsignedInt(h.get());
    int flags = Byte.toUnsignedInt(h.get());
    int length = h.getInt();

    if (magic != 0x444F5053 || version != 1 || flags != 0 ||
        length < 22 || length > maxPayload) {
        throw new IOException("Invalid frame header/length");
    }

    byte[] payload = in.readNBytes(length);
    if (payload.length != length) {
        throw new EOFException("Truncated payload");
    }

    byte[] frame = Arrays.copyOf(header, headerBytes + length);
    System.arraycopy(payload, 0, frame, headerBytes, length);
    return frame;
}
~~~

Here, `readNBytes(n)` attempts to read `n` bytes or hit EOF per the Java 17 contract; it does not assume a single `InputStream.read` suffices. The caller then passes the frame to `ProgressBinaryDemo.decode(frame)`.

This **single-frame reader layer** is separate from the **payload validation layer**; it also copies bytes into a complete frame array to reuse the decoder. When profiling shows significant copy cost, a decoder can accept a frame-bounded `ByteBuffer` with controlled ownership instead of prematurely removing copies in ways that risk out-of-bounds reads.

### 13.2. On Corrupted Frames

Do not simply advance the cursor by one byte and scan for a new magic sequence unless the protocol explicitly defines **resynchronization**. Arbitrary payload bytes can accidentally match the magic bytes.

System options depending on needs:

- Reject the connection/file segment and report the error position.
- Record malformed frame metadata into a bounded quarantine for investigation.
- Use container-format or queue record framing as boundaries.
- Define explicit recovery mechanics in a different protocol version.

For untrusted streams, enforce timeouts, max frame counts, total bytes, and payload depth/length—not only single-frame limits.

## 14. Java Records and JSON Libraries: Mapping Does Not Replace Validation

Java SE lacks a single built-in `JSON.parse` equivalent to JavaScript. On the JVM, JSON libraries like Jackson, Gson, or JSON-B are common, though record support, constructor configuration, unknown fields, and sealed polymorphism depend on library and version.

A wire record **separate from the domain record** can be declared as:

~~~java
public record ProgressJsonV1(
    int schemaVersion,
    String courseId,
    String learnerId,
    int completedLessons,
    int totalLessons,
    long sourceVersion
) {
    public ProgressJsonV1 {
        if (schemaVersion != 1) {
            throw new IllegalArgumentException("Unsupported schema");
        }
        // Detailed domain validation can be invoked here,
        // or from a mapper/factory with an explicit contract.
    }
}
~~~

An explicit mapping step:

~~~java
static ProgressBinaryDemo.Progress toDomain(ProgressJsonV1 wire) {
    if (wire == null || wire.schemaVersion() != 1) {
        throw new IllegalArgumentException("Invalid JSON DTO");
    }
    return new ProgressBinaryDemo.Progress(
        wire.courseId(), wire.learnerId(),
        wire.completedLessons(), wire.totalLessons(),
        wire.sourceVersion()
    );
}
~~~

This snippet illustrates **record-to-record mapping** and reuses the domain record's validation. Parsing JSON text into `ProgressJsonV1` requires a suitable parser/library configured to reject out-of-schema data.

### 14.1. Never Confuse “Deserialized into a Record” with “Safe”

Before/after the mapper constructs a record, you still need:

- JSON size and nesting depth limits.
- Duplicate property policy configuration if required by protocol.
- Rejection or explicit rules for unknown fields.
- Handling of missing fields/null; some mappers default primitive fields to `0` unless configured strictly.
- Controls on polymorphic typing: never let untrusted data specify arbitrary Java classes.
- Access control, tenant checks, and domain range checks.
- Consistent versioning and schema boundaries with cross-language consumers.

The application contract remains the source of truth; never rely on library defaults that can vary across library versions.

## 15. Transmitting Lists, Maps, Sets, and Data Relationships

A real-world record may contain multiple completed lessons, metadata, or a list of components:

~~~json
{
  "schemaVersion": 1,
  "learnerId": "L7",
  "completedLessonIds": [1, 2, 4]
}
~~~

JSON arrays are **ordered**, whereas an ID set carries **uniqueness and order-independent** semantics. If the domain uses `Set<Integer>`, decide:

- Sort ascending on serialization for deterministic output?
- On deserialization, reject duplicate IDs or deduplicate?
- What valid range must IDs satisfy?
- Does `[]` differ from `null` or an absent field?

Example:

~~~json
{"completedLessonIds":[1,4,2,2]}
~~~

If the domain requires a **set**, that JSON contains duplicate data. The decoder can reject it instead of silently deduplicating, especially if the payload also carries `completedCount` which would contradict it.

### 15.1. Map Keys in JSON

JSON property names are strings, while `Map<Integer,Score>` has numeric keys. When emitted as a JSON object:

~~~json
{"10":5000,"20":7500}
~~~

consumers must parse string keys into numbers and check bounds, semantic duplicates, or alternate formats (`"01"` vs `"1"`). Alternatively, use an array of pairs:

~~~json
[
  {"lessonId":10,"scoreBps":5000},
  {"lessonId":20,"scoreBps":7500}
]
~~~

Pair arrays may use more bytes, but make key types and validation clearer, especially across multiple languages.

### 15.2. Graphs and Object Identity

JSON does not natively represent **shared references** or object cycles:

~~~text
Node A -> Node B
Node B -> Node A
~~~

Do not directly serialize cyclic object trees expecting `JSON.stringify` to preserve identity. Typically use **IDs/references**:

~~~json
{
  "nodes": [
    {"id":"A","nextId":"B"},
    {"id":"B","nextId":"A"}
  ]
}
~~~

The decoder must verify unique IDs, target existence, and cycle policies rather than constructing unbounded object graphs from external input.

### 15.3. Binary for Arrays and Offsets

A binary schema for arrays usually needs **element counts** or **byte lengths**; variable-length strings need length prefixes/offsets. In columnar layouts, one can store:

~~~text
completed[]:  [2, 6, 8, 0]
total[]:      [8, 8, 8, 8]
validity[]:   [1, 1, 1, 0]
learnerIds:   UTF-8 data + offsets
~~~

This is an **SoA/columnar** layout, useful for repeated operations at scale. However, the serializer must define row count, block-wide version, monotonic offsets, validity bitmaps, alignment, and access bounds. It is not a simple single-record frame merely because it is written in bytes.

## 16. Evolving Schemas Without Invalidating Older Data

When production has multiple clients and persisted data, a field change can break old consumers. Common change types:

| Change | Strict JSON v1 Decoder | Fixed Binary v1 | Handling Strategy |
|---|---|---|---|
| Add optional field | Rejected as unknown field | Longer payload → rejected | New version or controlled unknown-field ignore policy |
| Rename field | Old field missing → error | Names not in payload | Migration/mapper/new version |
| Change count int to decimal string | Wrong type | Requires schema/width change | New version, adapter |
| Add status variant | Unknown tag → error | Unknown opcode/flag → error | Version/feature negotiation |
| Change rounding/ID rule | Parses but misinterprets meaning | Decodes but misinterprets meaning | Business-rule versioning |
| Remove required field | Missing → error | Missing bytes → error | Published default or migration |

### 16.1. An Upgrade Plan from v1 to v2

Suppose we add an ISO 8601 UTC `recordedAt`:

~~~json
{
  "schemaVersion": 2,
  "courseId": "course-42",
  "learnerId": "learner-7",
  "completedLessons": 6,
  "totalLessons": 8,
  "sourceVersion": "9007199254740993",
  "recordedAt": "2026-12-13T00:00:00Z"
}
~~~

At the same time, `sourceVersion` in JSON v2 switches to a **decimal string** to support the full non-negative `long` range. This requires a versioned mapper:

~~~text
read JSON:
  if schemaVersion == 1:
      validate v1 (sourceVersion is safe JSON number)
      convert -> Progress domain
  else if schemaVersion == 2:
      validate v2 (sourceVersion is decimal string)
      parse long/BigInt with range checks
      convert -> Progress domain + metadata
  else:
      reject / route per policy
~~~

For binary, changing the wire layout similarly requires **binary protocol version = 2**, or choosing a tag-based format upfront with rules for skipping unknown fields. Never append bytes to v1 expecting the v1 decoder to ignore them: our example decoder intentionally rejects trailing bytes.

### 16.2. Forward and Backward Compatibility

- **Backward compatibility:** newer readers can read data produced by older writers.
- **Forward compatibility:** older readers can process data from newer writers within policy bounds.

Not every system needs old readers to understand all new fields. For safety- or semantics-critical changes, **rejecting unrecognized versions** is usually better than silent misinterpretation.

Some schema-based protocols (such as Protobuf or Avro in appropriate configurations) have specialized evolution rules. To leverage them, follow that format's exact rules rather than projecting strict JSON or custom binary v1 rules onto everything.

## 17. Reading Binary v1 from TypeScript Using DataView

The Java example in Section 11 writes fields in **big-endian**. TypeScript/JavaScript provides `DataView` to read numbers in a specified byte order, unlike host-dependent memory interpretations via certain typed arrays.

A TypeScript decoder for the same frame:

~~~typescript
type BinaryProgress = Readonly<{
  courseId: string;
  learnerId: string;
  completedLessons: number;
  totalLessons: number;
  sourceVersion: bigint;
}>;

function decodeProgressBinary(frame: Uint8Array): BinaryProgress {
  const HEADER = 10;
  const MAX_PAYLOAD = 276;
  if (frame.byteLength < HEADER) {
    throw new Error("SHORT_HEADER");
  }

  // Respect byteOffset of a Uint8Array view/slice.
  const view = new DataView(
    frame.buffer, frame.byteOffset, frame.byteLength
  );
  if (view.getUint32(0, false) !== 0x444f5053) {
    throw new Error("INVALID_MAGIC");
  }
  if (view.getUint8(4) !== 1 || view.getUint8(5) !== 0) {
    throw new Error("UNSUPPORTED_PROTOCOL");
  }
  const payload = view.getUint32(6, false);
  if (payload < 22 || payload > MAX_PAYLOAD ||
      frame.byteLength !== HEADER + payload) {
    throw new Error("INVALID_LENGTH");
  }

  let offset = HEADER;
  const utf8Decoder = new TextDecoder("utf-8", {
    fatal: true,
    ignoreBOM: true
  });

  function readId(): string {
    if (offset + 2 > frame.byteLength) {
      throw new Error("TRUNCATED_ID_LENGTH");
    }
    const n = view.getUint16(offset, false);
    offset += 2;
    if (n < 1 || n > 128 || offset + n > frame.byteLength) {
      throw new Error("INVALID_ID_LENGTH");
    }
    const encoded = frame.subarray(offset, offset + n);
    offset += n;
    const id = utf8Decoder.decode(encoded);
    if (id.trim().length === 0) {
      throw new Error("BLANK_ID");
    }
    return id;
  }

  const courseId = readId();
  const learnerId = readId();
  if (offset + 16 !== frame.byteLength) {
    throw new Error("INVALID_NUMERIC_FIELDS_LENGTH");
  }
  const completedLessons = view.getInt32(offset, false);
  offset += 4;
  const totalLessons = view.getInt32(offset, false);
  offset += 4;
  const sourceVersion = view.getBigInt64(offset, false);
  offset += 8;

  if (completedLessons < 0 || totalLessons < 0 ||
      totalLessons > 1_000_000 ||
      completedLessons > totalLessons ||
      sourceVersion < 0n) {
    throw new Error("INVALID_DOMAIN_VALUES");
  }
  return {
    courseId, learnerId,
    completedLessons, totalLessons, sourceVersion
  };
}
~~~

Points to watch:

- Passing `false` to `getUint32/getUint16/getInt32/getBigInt64` specifies **big-endian**. Passing `true` switches to little-endian and breaks the contract.
- `new DataView(frame.buffer, frame.byteOffset, frame.byteLength)` keeps the exact slice of a `Uint8Array` view without accidentally reading from the beginning of a larger backing buffer.
- `new TextDecoder("utf-8", { fatal: true })` rejects invalid UTF-8 instead of inserting replacement characters.
- `ignoreBOM: true` preserves a leading byte-order mark as U+FEFF rather than stripping it from the ID value, matching the Java decoder's byte-preserving behavior. If the domain forbids U+FEFF in IDs, explicitly validate and reject it on both sides.
- `getBigInt64` preserves exact bits and the signed int64 range without casting to `Number`. This requires a JS/TypeScript environment supporting BigInt/DataView BigInt methods.
- `frame.subarray(...)` is a **view**, avoiding copying payload bytes while extracting the slice; `TextDecoder.decode` still allocates a new JavaScript string.
- Java `String.isBlank()` and JavaScript `String.trim()` do not necessarily match the exact same set of whitespace characters across all Unicode/runtime versions. When a system requires **byte-for-byte cross-language compatibility**, specify exact ID/normalization rules per standard or restrict the alphabet; do not let two validators diverge silently.

### 17.1. Converting Binary `sourceVersion` to JSON

With `sourceVersion: bigint`, never call `JSON.stringify` directly on the object. Two contract-driven branches exist:

~~~typescript
function versionAsJsonV1(value: bigint): number {
  if (value < 0n || value > BigInt(Number.MAX_SAFE_INTEGER)) {
    throw new Error("NOT_REPRESENTABLE_IN_JSON_V1");
  }
  return Number(value);
}

function versionAsJsonV2(value: bigint): string {
  if (value < 0n || value > 9223372036854775807n) {
    throw new Error("OUTSIDE_SIGNED_INT64");
  }
  return value.toString(10);
}
~~~

Choosing number vs. decimal string depends on **`schemaVersion`**; never switch types mid-pipeline. This cleanly illustrates the distinction between logical data and the concrete type of a specific wire format.

## 18. JSON, Schema-Backed Binary Formats, and Columnar Data

You do not always need to invent a custom binary protocol in production. Several format families are worth weighing:

| Format/Technology Family | Common Strengths | Trade-offs / Things to Verify |
|---|---|---|
| **JSON** | Easy to debug, ubiquitous in HTTP APIs, rich tooling | Text parsing, size, number/schema policies |
| **CBOR** | Richer type representation than JSON in binary | Tag conventions, canonicalization, tooling/compatibility |
| **MessagePack** | Compact binary for JSON-like structures | External versioning/schema or custom conventions |
| **Protocol Buffers** | Explicit schema, field numbers, multi-language | Managing schema files, default/unknown-field semantics |
| **Avro** | Schema resolution suited for many pipelines/events | Reader/writer schemas and evolution rules |
| **FlatBuffers** | Offset-based binary access in certain workloads | Schema constraints, verification, alignment/lifetime |
| **Arrow IPC** | Columnar format, analytical/batch data | Not optimal for every single-record request; ownership/buffer lifetime |
| **Custom fixed layout** | Maximum byte control for specific cases | Own responsibility for versioning, security, tooling, cross-language tests |

Technology names **do not substitute for benchmark results**. A binary format can be smaller than JSON yet still spend CPU creating buffers, decoding strings, or copying into domain objects. A columnar format can excel at scanning many rows while adding excessive complexity for single-record APIs.

### 18.1. Row-Oriented vs. Column-Oriented

Given data:

~~~text
Row 0: learnerId=L0, completed=2, total=8
Row 1: learnerId=L1, completed=6, total=8
Row 2: learnerId=L2, completed=8, total=8
~~~

**Row-oriented** keeps fields of one record adjacent, convenient when a service retrieves entire records. **Column-oriented** keeps `completed[]` and `total[]` contiguous, favoring scanning, SIMD encoding, and batch computation when only a few columns are needed.

Never conclude columnar is always smaller or faster. Which layout fits depends on queries, batch sizes, touched fields, compression, indexes, and conversion costs.

### 18.2. Internal Layout Can Differ from Wire Format

A sound design:

~~~text
Domain:        Progress record (contract)
       |
       +--> API: JSON ProgressV1/V2
       |
       +--> Queue: Protobuf / Avro event
       |
       '--> Analytics: columnar Arrow / primitive arrays
~~~

There is no reason to force the domain model to mirror the binary wire shape in RAM. Decoupling representations allows swapping parsers or storage without losing business rules.

## 19. Reducing Allocations and Copies in Serializers While Preserving Ownership

From a memory management standpoint, an encode/decode path may produce:

~~~text
Domain record
   -> wire DTO
   -> JSON string
   -> UTF-8 byte[]
   -> network buffer (possibly copied further)
~~~

A binary path might be:

~~~text
Domain record
   -> compute length
   -> ByteBuffer
   -> byte[]
   -> transport
~~~

The number of conceptual steps does not equal actual heap allocations. The JIT, libraries, direct buffers, vectorization, and the network stack all influence actual behavior.

### 19.1. Pre-Sizing Buffers

With custom binary v1, exact size `30+N+M` is known upfront. One exact output buffer can be allocated before writing. This avoids buffer growth/copying while constructing the payload, though the example still creates two UTF-8 byte arrays for the IDs.

For JSON, byte size does not reliably equal `String.length()` because escaping and UTF-8 can alter length. Never rely on a naive capacity calculation to hand-roll JSON and introduce escaping bugs.

### 19.2. Reusing Scratch Space and Buffer Pools

Buffer pooling makes sense when:

- Payloads are large and allocations are significant in a profiler.
- Buffers have a clear single owner throughout their processing lifecycle.
- No views or consumers retain backing storage when the buffer is returned.
- Total retained bytes are capped, avoiding holding unusually large buffers indefinitely.

Passing the same mutable `ByteBuffer` to multiple workers writing data without guaranteeing **non-overlapping** write regions easily causes data races or frame corruption.

With `slice()` and `asReadOnlyBuffer()`, a read-only view does not make the backing data immutable. If a producer reuses a buffer while a consumer still decodes a view, the consumer can read bytes from another point in time.

### 19.3. Zero-Copy Is a Conditional Goal

“Zero-copy” usually means avoiding one or more copies **at a specific boundary**, not guaranteeing zero copies end-to-end from domain object to socket:

- Receiving a `ByteBuffer` view can avoid copying the payload prior to parsing.
- Decoding UTF-8 into a `String` typically still allocates string storage.
- Turning an object graph into wire binary usually requires writing or mapping fields.
- TLS, kernel networking, drivers, and libraries may introduce additional copies or buffers.

**Never sacrifice ownership safety to eliminate a copy that profiling has not shown to matter.**

### 19.4. Batch Encoding

When sending 10,000 records, looping over 10,000 individual network calls incurs more overhead than grouping records into bounded batches:

~~~text
Batch header:
  schema version
  item count
  total bytes

Record 0: [length][record bytes]
Record 1: [length][record bytes]
...
~~~

This is **a different design** from the single-frame protocol in Section 10; you must publish explicit counts, byte limits, endianness, checksums, per-record error handling, and batch retry rules. Do not arbitrarily concatenate frames and treat them as a batch if downstream has no convention for it.

## 20. Security and Reliability at Serialization Boundaries

Every decoder accepting data from untrusted networks/files must be treated as a **security boundary**:

| Risk | Example | Defense |
|---|---|---|
| **Oversized payload** | Gigabyte-scale length prefix | Enforce byte limits before allocating; cap whole request |
| **Truncated/extra bytes** | Cut mid-ID, unexpected trailer | Check exact remaining bytes, never read past end |
| **Integer overflow** | Length addition wraps negative | Check in wide-enough types before allocation |
| **Malformed Unicode** | Invalid UTF-8, lone surrogates | Strict encoder/decoder if required by contract |
| **Unicode ambiguity** | Two visual equivalents | Consistent ID and normalization policy |
| **Unknown version/flag** | Parser applies wrong layout | Reject or dispatch decoder by version |
| **Duplicate/unknown keys** | JSON has two `sourceVersion` fields | Strict parser policy, field allowlist |
| **Deep nesting / enormous arrays** | Deeply nested JSON tree | Depth/array-count limits, timeouts |
| **Decompression bomb** | Tiny compressed payload expands huge | Decompressed size, ratio, and time limits |
| **Unsafe polymorphism** | Input names class to instantiate | Variant allowlists, never deserialize arbitrary classes |
| **Data leak** | Wire carries `accessToken`/internal fields | Explicit DTO mapping, review fields/logs |
| **Tampering/replay** | Altered frame bytes or replayed packet | TLS/signature/MAC for authenticity, version/idempotency |

### 20.1. Checksums Are Not Digital Signatures

CRC32 or checksums can detect **some accidental corruption** in storage/transit, but cannot stop an active adversary from altering a payload and recomputing the checksum. When origin authentication and tamper resistance are needed, use appropriate security protocols such as authenticated TLS, digital signatures, or MACs per system design.

Protocol `DOPS v1` in this lesson **has no checksum or authentication**, only structural checks. Do not treat it as proof that a payload was not intentionally modified.

### 20.2. Serialization Is Not Authorization

A schema-valid payload with `learnerId="L7"` does not mean the caller is allowed to read or update L7's progress. Enforce authentication and authorization per tenant and verified identity at the application layer.

Avoid logging raw payloads containing personal data, access tokens, or sensitive fields. Log diagnostic metadata such as `requestId`, `schemaVersion`, byte count, error codes, checkpoints, and policy-redacted identifiers.

## 21. Testing Round-Trips, Compatibility, and Malformed Data

A correct codec requires verifying more than “encode and decode didn't throw.”

### 21.1. Value-Level Round-Trips

For every valid `Progress`:

\[
\operatorname{decode}(\operatorname{encode}(p)) = p.
\]

Equality here means **equality of domain field values**, not necessarily identical object/reference equality.

Test:

- Valid ASCII and Unicode IDs.
- IDs at the exact 128-byte limit and exceeding 128 bytes.
- `completed=0,total=0`, `completed=total`, `total=1_000_000`.
- `sourceVersion=0` and large int64 values.
- Derived calculations producing identical results from decoded records.
- Golden bytes emitted by Java decoded accurately by the TypeScript decoder.

If two encoders in different languages emit different bytes that decode to the same value, check **whether the protocol requires canonical encoding**. In v1, field lengths and order are fixed, yet Unicode normalization is not enforced, so visually identical strings can still produce different bytes.

### 21.2. Negative Test Matrix

| Invalid Payload | Expected Outcome |
|---|---|
| Short header 0–9 bytes | Reject |
| Magic other than `DOPS` | Reject |
| Version = 2 when decoder only knows v1 | Reject |
| Non-zero flags | Reject |
| Payload length too small/large | Reject before allocation |
| Payload length mismatching remaining bytes | Reject |
| ID length 0 or over 128 | Reject |
| Invalid UTF-8 | Reject via strict decoder |
| Negative count values | Reject |
| `completed > total` | Reject |
| `sourceVersion < 0` | Reject |
| Trailing bytes at end of frame | Reject |
| JSON missing required field | Reject |
| JSON `null` instead of number | Reject |
| JSON number outside safe integer range | Reject |
| JSON unknown field under strict v1 policy | Reject |
| JSON duplicate keys if prohibited | Must use duplicate-detecting parser |

### 21.3. Fuzz Testing and Property-Based Testing

A binary decoder should be tested against **arbitrary and mutated inputs**:

1. Generate diverse valid `Progress` instances at boundary values.
2. Encode, decode, and verify equivalence.
3. Mutate individual bytes, truncate frames, alter length/version/flags.
4. Run the decoder under resource bounds to confirm controlled error reporting without out-of-bounds reads or huge allocations.
5. Run multiple seeds and save failing cases as regression fixtures.

You cannot require every single-byte mutation to be rejected: **without a checksum**, some mutations can yield another valid record. What matters is that the parser never crashes unexpectedly, never violates invariants, and never accepts out-of-contract data.

### 21.4. Cross-Language Golden Fixtures

To verify Java and TypeScript interoperability:

~~~text
fixture-1:
  Progress("C", "L", 6, 8, 4)
  expected binary = 32 bytes (per Section 12 hex)

fixture-2:
  ID with Unicode characters (multi-byte UTF-8)
  encode Java -> decode TypeScript
  encode TypeScript -> decode Java (once TS encoder exists)

fixture-3:
  sourceVersion = 9007199254740993
  binary: must preserve long/BigInt
  JSON v1: must reject or use v2 decimal string schema
~~~

When releasing a new codec, rerun golden fixtures and negative test suites. Both sides passing their own internal encode/decode **does not prove cross-implementation compatibility** if both share an endianness bug or misinterpret a field.

## 22. Benchmarking Serialization Properly

A fair benchmark must use **identical logical records and equivalent validation checks**.

| Metric | Why It Matters |
|---|---|
| Payload bytes/record | Network and storage cost |
| Encode throughput (records/s) | Data production capacity |
| Decode throughput (records/s) | Data ingestion capacity |
| Encode/decode p50/p95 latency | Latency-sensitive request behavior |
| Allocated bytes/op | GC and memory pressure |
| Peak heap/RSS | Memory, buffer, and queue limits |
| CPU profile | Parsing, UTF-8, copies, compression, validation |
| End-to-end throughput | Real impact on APIs/jobs |

### 22.1. Same Workload, Not Just Same Lines of Code

Test at least:

- 1 small record (API request/response).
- 1,000 records in a bounded batch.
- 100,000 records with varying ID lengths.
- Unicode IDs, malformed elements, and optional field ratios if allowed by schema.
- Compressible vs. incompressible data when using compression.

**Never benchmark binary encoding without validation against JSON encoding with validation.** Either both receive validated domain records, or both measure full parse/validate/encode under the same contract.

### 22.2. Separate Microbenchmarks from End-to-End

~~~text
Input -> Validate -> Map -> Encode -> Network/Queue -> Decode -> Validate -> Compute
         |             |       |                      |
         +---------- measure each stage --------------+
         +-------------- measure end-to-end -----------------------+
~~~

If network latency accounts for 90% of total time, doubling binary encode speed may yield only modest overall gains. Conversely, when storing billions of records, bytes/record and parsing CPU can dominate costs.

### 22.3. Measuring on JVM and JavaScript

On the JVM, consider JMH for encode/decode kernels, JFR/GC logs, and allocation profilers. In JavaScript, warm up properly, use monotonic clocks, consume results to avoid dead-code elimination, and record the runtime (Node/browser, version, flags).

Never assign a fixed speedup multiplier to JSON, Protobuf, or custom binary without measuring under:

- Identical CPU/GC/runtime.
- Identical dataset, fields, ID lengths, Unicode ratios, and batch sizes.
- Identical schema validation, compression, and framing.
- Identical decoded output types.

A format that is “fastest” in a 1 KB parse microbenchmark is not necessarily best for APIs with I/O and transactions.

## 23. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Serializing raw heap objects as a protocol | Coupled to runtime/references/layout | Specify schema, order, and encoding explicitly |
| Trusting `JSON.parse` as domain validation | Checks syntax only | Validate fields, types, and invariants |
| Casting `JSON.parse(...) as Progress` | Type assertions do no runtime checks | Parse as `unknown` and construct new data |
| Confusing `null` with missing and `0` | Loses update semantics | Define all three states explicitly |
| Using JSON numbers for arbitrary Java `long` | Loses precision in JavaScript | Safe integer bounds or decimal strings |
| Passing BigInt straight to `JSON.stringify` | Can throw errors | Convert per explicit schema |
| Using `String.length` as UTF-8 byte length | Multi-byte Unicode differs | Measure UTF-8 bytes |
| Silently replacing malformed characters on encode/decode | Alters identifiers | Use strict error policies when needed |
| Reading `ByteBuffer` without specifying endianness | Sides can disagree | Explicitly contract big/little-endian |
| Confusing signed Java `short` with wire uint16 | Negative/wrong lengths | Use `Short.toUnsignedInt` |
| Trusting length prefix to allocate huge arrays | Memory exhaustion | Enforce bounds before allocation |
| Calling one `InputStream.read` for a whole frame | Can short-read | Read fully / framing state |
| Ignoring trailing bytes after decode | Accepts non-conforming payloads | Verify exact consumed length |
| Adding binary fields while keeping old version | Old consumers misread | Versioning/migration or tagged schemas |
| Allowing arbitrary polymorphic class names | Untrusted data controls types | Allowlists/discriminators |
| Treating JSON arrays as already-valid Sets | May contain duplicates | Check uniqueness/semantics |
| Stringifying cyclic object graphs | No standard reference encoding | Explicit ID/reference tables |
| Treating read-only `ByteBuffer` as immutable | Backing bytes mutable via aliases | Clear ownership/snapshots |
| Treating checksums as message authentication | Checksums do not stop deliberate tampering | Appropriate TLS/MAC/signatures |
| Comparing only byte sizes | Ignores CPU, GC, and decode cost | Measure end-to-end workloads |
| Optimizing copies while breaking backing-buffer lifetime | Use-after-reuse/corruption | Copy or transfer ownership |
| Bumping `sourceVersion` as protocol version | Confuses data version with schema version | Separate fields/layers |

## 24. Process for Designing Data-to-Wire Mappings

**Step 1 — Write the domain record.** Identity, numeric ranges, nullability, invariants, string lengths, and cross-field relationships.

**Step 2 — Separate wire from domain.** Which fields must be sent? Which serve only caches, logging, security, or internal compute?

**Step 3 — Pick format by workload.** JSON for interoperability/tooling; schema binary for byte/throughput needs; columnar for column scans. Do not decide before knowing size, frequency, and lifetime.

**Step 4 — Define a versioned schema.** Field names or offsets, types/widths, byte order, encoding, defaults/nulls, ID validation, limits, and discriminators.

**Step 5 — Write an explicit encoder.** Accept validated domain objects; emit only allowlisted fields; compute exact lengths before writing.

**Step 6 — Write a defensive decoder.** Check sizes, versions, malformed text, missing/extra/duplicate fields, and invariants; construct a new valid domain record.

**Step 7 — Protect ownership.** Snapshot when needed, prevent serializers from reading objects under concurrent writes, and never retain views past backing-buffer lifetimes.

**Step 8 — Plan schema evolution.** Which versions do old/new readers handle? When to reject? How do migrations and golden fixtures work?

**Step 9 — Test cross-language.** Round-trips, golden bytes, negative cases, malformed input, large numbers, Unicode, endianness, and fuzzing.

**Step 10 — Measure and optimize.** Bytes/record, throughput, latency, allocation/GC, copies, batch size, I/O, and correctness after every change.

## 25. Practice Exercises

### Exercise A — Designing JSON Schema v1

From `Progress` in Section 3, write three payloads: one valid, one missing `learnerId`, and one with `completedLessons > totalLessons`. Explain which payload is valid JSON syntax yet invalid for the domain.

**Passing criteria:** never confuse successful parsing with successful validation; `schemaVersion` and `sourceVersion` have distinct meanings.

### Exercise B — Safe Integers and Decimal Strings

Given `sourceVersion=9007199254740993`. Pass it through both a JavaScript JSON number and a JSON decimal string. Write number/BigInt range validators for v1 and v2.

**Passing criteria:** no silent precision loss, and clear understanding of why `BigInt` is not directly handled by standard `JSON.stringify`.

### Exercise C — Hand-Encoding a Hex Frame

Following protocol v1, encode `Progress("C","L",6,8,4)` into hex bytes. Calculate payload length and frame length. Explain why `00 00 00 16` equals length 22 in big-endian.

**Passing criteria:** 32-byte frame; fields in exact order, without confusing `uint16` lengths with string bytes.

### Exercise D — Hardening the Binary Decoder

Corrupt one magic byte, set `version=2`, set ID length=500, truncate the last byte, and append an extra byte after the frame. Verify both Java and TypeScript decoders reject every case cleanly. Add an invalid UTF-8 test.

**Passing criteria:** no out-of-bounds reads, no allocations from untrusted lengths, clear error reporting.

### Exercise E — Unicode Strings and Byte Length

Set `courseId` to a string containing multi-byte characters. Measure `String.length()` in Java or `string.length` in JS and compare against UTF-8 byte count. Propose an ID rule for cross-language compatibility.

**Passing criteria:** distinguish code units, code points, and bytes; do not assume identical Unicode whitespace/normalization behavior across runtimes.

### Exercise F — Versioning When Adding Fields

Design JSON v2 adding `recordedAt` and switching `sourceVersion` to a decimal string. Describe how a v2 reader reads v1, how a v1 reader rejects v2, and golden fixtures for both versions.

**Passing criteria:** backward/forward compatibility stated concretely; never change wire types while keeping the same version.

### Exercise G — Sets and ID-Based Relationships

Represent progress with `completedLessonIds={1,2,4}` as a JSON array. Construct payloads with duplicate IDs, out-of-range IDs, and a cyclic graph using `id/nextId` pairs. Design a validator.

**Passing criteria:** enforce uniqueness, range, and domain referential integrity without directly serializing cyclic object references.

### Exercise H — Benchmarking JSON vs. Binary

Generate the same 100,000 `Progress` records with short/long IDs, add Unicode, and test different batch sizes. Measure bytes/record, encode/decode throughput, allocated bytes, peak heap, and end-to-end time. Include identical version checks and validation in both options under the same contract.

**Passing criteria:** empirical results table without claiming binary is always faster; record runtime, version, CPU, seed, and round-trip checks.

## 26. Self-Assessment Checklist

- [ ] Distinguish domain record, in-memory layout, and wire format.
- [ ] Know how serialization/deserialization differ from validation and authorization.
- [ ] Know JSON has a single number type that does not guarantee exact Java `long` in JavaScript.
- [ ] Know how to handle BigInt or decimal strings under a versioned schema.
- [ ] Distinguish missing fields, `null`, and `0`.
- [ ] Know that Java streams/objects or TS types do not automatically create a JSON contract.
- [ ] Map only allowlisted fields rather than merging untrusted objects arbitrarily.
- [ ] Understand that rejecting duplicate JSON keys requires parser-level support.
- [ ] Specify encoding explicitly and measure UTF-8 bytes, including Unicode.
- [ ] Know timestamps, bytes, sets, maps, and tagged unions need explicit JSON conventions.
- [ ] Know binary frames require magic/version/length/endianness and numeric bounds.
- [ ] Do not confuse signed Java `short` with wire `uint16`.
- [ ] Decoders enforce length bounds before reading/allocating.
- [ ] Decoders reject malformed UTF-8, truncated/trailing bytes, and unknown versions/flags.
- [ ] Know TCP/file streams can split frames; framing is required.
- [ ] Recognize that copying raw object bytes from the heap is not portable serialization.
- [ ] Design schema evolution and golden fixtures for multi-version readers/writers.
- [ ] Distinguish row-oriented, column-oriented, and schema formats.
- [ ] Control lifetime/ownership of `ByteBuffer`, slices, and mutable backing storage.
- [ ] Never treat checksums as authentication/anti-tampering proof.
- [ ] Have round-trip, negative-input, large-number, Unicode, and cross-language tests.
- [ ] Benchmark encode, decode, validation, allocation/GC, and end-to-end together.

## Conclusion

**Mapping records to JSON and binary data** is a problem of designing **data contracts across boundaries**, not merely calling `JSON.stringify` or writing fields into a `ByteBuffer`. JSON makes field names explicit and suits APIs well; binary can tightly govern numeric widths and byte layout. Both require versioned schemas, range validation, resource limits, and rules for handling malformed data.

In the spirit of data-oriented programming, keep **domain records, computations, encode/decode layers, and storage** clearly separated in responsibility. Choose wire formats based on compatibility, size, latency, and workload needs; protect ownership when optimizing copies or batching; verify round-trips and malformed inputs before benchmarking. A good codec does not just emit fewer bytes—it preserves **the exact meaning of data** across systems and versions.

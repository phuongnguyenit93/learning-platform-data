# Explicit Schemas vs. Self-Describing Formats

## Lesson Objectives

When a program turns in-memory data into bytes to store in a file, send over a network, or exchange across processes, the first question is often **“JSON or a binary format?”**. Yet an equally important question is: **“how does the receiver know what structure and meaning those bytes carry?”**

A JSON document contains field names and value types such as strings, numbers, objects, and arrays. A reader can recognize a great deal of structure without a separate declaration file. That is one aspect of a **self-describing format**. Conversely, a minimal binary message may contain only numbers and bytes in an agreed sequence; to decode it accurately, the receiver must possess an **explicit schema** describing order, types, sizes, and meaning.

A common point of confusion is that **these two ideas are not strict opposites**. JSON can be paired with JSON Schema; a binary file can carry its own schema; a protocol like Protocol Buffers uses an explicit schema while its byte format does not store full field names. We must distinguish **wire representation**, **data contract**, and **where the schema is distributed**.

In the **Data Oriented Programming** module, serialization choices also affect how **processing is separated from the data model**, DTO immutability, AoS/SoA conversion costs, locality, batching, and batch processing capability. Never let in-RAM object layout accidentally become a long-term storage contract.

After this lesson, you will be able to:

1. Distinguish **syntax/encoding**, **schema**, **semantic contract**, and **validation**.
2. Compare self-describing formats against explicitly declared schemas in size, human readability, version evolution, and implementation cost.
3. Identify when JSON, CBOR/MessagePack, Protocol Buffers, Avro, Arrow IPC, or Parquet need or contain a schema.
4. Design a clearly versioned schema for a measurement batch and implement **two encoders/decoders for the same data type** in TypeScript.
5. Check byte length, resource limits, endianness, nullability, IDs, and compatibility before trusting external data.
6. Route JSON or binary through the same **domain contract**, rather than letting business algorithms depend on the codec.
7. Measure format effectiveness across the complete pipeline and protect correctness when projecting into numeric columns for batching/SIMD.

> **Example scope:** Modern TypeScript with `TextEncoder`, `TextDecoder`, `DataView`, and `Uint8Array`. The custom binary encoder is for educational purposes only; it does not replace a standardized, audited, library-supported protocol in production systems.

## 1. Four Layers to Separate: Domain Data, Schema, Format, and Bytes

Suppose we have a temperature measurement from a sensor:

~~~json
{
  "sensorId": 101,
  "sequence": 7,
  "valueC": 25.5,
  "quality": "valid"
}
~~~

Four conceptual layers can be distinguished:

| Layer | Question | Example |
| --- | --- | --- |
| **Domain data** | What does this measurement mean? | Sensor 101, sample #7, 25.5 °C, valid |
| **Schema** (*structural contract*) | Which fields exist, what types, are they required? | `sensorId: uint32`, `sequence: uint32`, `valueC: float64`, `quality: enum` |
| **Semantic contract** | Which values are accepted, and what relationships must hold? | Positive ID, positive sequence, finite number, unit °C |
| **Encoding / wire format** | How does data become bytes? | UTF-8 JSON, little-endian binary, Protocol Buffers… |

**A schema does not necessarily express all semantics.** Declaring `valueC` as a floating-point number does not state that it measures Celsius, rejects `NaN`, or fits physical device bounds. Invariants can be expressed partly by the schema and partly by validation or business rules.

**Nor does a format guarantee the schema.** JSON can contain `{"sensorId":"abc"}` even if the system only accepts integer IDs. A JSON parser still sees a syntactically valid object; **the application** must decide whether it is valid under the contract.

~~~mermaid
flowchart LR
    A["Domain data / invariants"] --> B["Schema-conforming DTO"]
    B --> C["Encoder: JSON or binary"]
    C --> D["Bytes"]
    D --> E["Format decoder"]
    E --> F["Validate / migrate schema"]
    F --> G["Trusted domain data"]
~~~

An important DOP insight is that these two directions **do not have to share the same physical representation in RAM**. A system can ingest record-based JSON, validate it into pure DTOs, and then project it into a `Float64Array` column for batch processing.

## 2. How “Self-Describing” Is Self-Describing?

A JSON message carries structure and many primitive types directly in the data:

~~~json
{
  "schemaVersion": 1,
  "samples": [
    { "sensorId": 101, "sequence": 1, "valueC": 25.5, "quality": "valid" },
    { "sensorId": 102, "sequence": 1, "valueC": -4.25, "quality": "rejected" }
  ]
}
~~~

You do not need a `.proto` file to see `samples`, `quality`, or JSON numbers. Yet the receiver **still cannot tell on its own**:

- Must `sensorId` be an unsigned 32-bit integer, or can it be any number?
- Is `valueC` in °C or °F? Is it an actual reading or an encoded code?
- Does `quality` accept values other than `"valid"` and `"rejected"`?
- Are two rows with the same `(sensorId, sequence)` allowed?
- What is the maximum number of elements in `samples`?
- If `quality` is missing, what is the default? Does `null` differ from absent?
- Which version does this structure belong to, and what happens when a new version arrives?

Therefore, **syntactically self-describing does not mean business self-validating**. A format with primitive types and field names aids debugging and exploration, yet schemas and application contracts remain necessary whenever data is stored long-term or crosses multiple services.

### Two Independent Axes

Separate two questions:

1. **What does the payload itself reveal?** Field names, value types, lengths, container schemas, metadata…
2. **What does the application constrain the data with?** JSON Schema, `.proto`, Avro schema, SQL tables, schema registries, or manual validation…

A JSON payload can be validated against an **explicit JSON Schema**. An Avro container can **embed its schema** inside the file. Thus, do not divide the world into “schemaless JSON” and “schema-backed binary”; every format has different **self-description capabilities** and **contract distribution mechanisms**.

## 3. Several Common Formats

| Format | Data on the Wire | Where Is the Schema? | Notes |
| --- | --- | --- | --- |
| **JSON** | Text, key names, and basic types | May use JSON Schema, code, API docs, or no formal schema | Easy to read/debug; numbers and semantic contracts must be controlled |
| **CBOR / MessagePack** | Binary with primitive type tags, supporting arrays/maps | External schema can be added; type tags alone do not describe full business rules | Reduces text overhead in some workloads; maps may use string or non-string keys |
| **Protocol Buffers** | Binary by numeric field tag and wire type | Usually from `.proto` or out-of-band descriptor | Wire omits field names; schema needed to interpret types/meaning |
| **Avro** | Binary ordered by writer schema | Out-of-band, via registry, or embedded in object container file | Reader/writer schema resolution is central to evolution |
| **Arrow IPC** | Columnar binary, carrying schema info in IPC stream/file | IPC schema helps readers interpret buffers | Suited for columnar data exchange; not every raw Arrow buffer is self-describing |
| **Parquet** | Columnar file with metadata/schema | Typically in file metadata | Optimized for columnar storage/analytics; metadata does not replace all business invariants |
| **Custom binary** | Bytes by agreed offsets and types | Published by application or embedded version | Can be compact, but carries high compatibility, decoder safety, and maintenance risk |

Do not deduce that a format labeled “binary” is always faster than JSON. A runtime's `JSON.parse` can be heavily optimized, while a hand-written binary codec in JavaScript must read field by field. Likewise, compression, networking, object allocations, and access patterns can dominate cost far more than the format alone.

### Wire Format and Container Format Are Not Identical

A **message** over the network may assume a pre-selected schema via HTTP `Content-Type` and endpoint version. A **long-lived stored file** generally benefits from embedding or referencing its schema alongside version, measurement units, and required metadata. A **raw binary block** may give no indication at all of what data sits inside.

For example, the same Avro schema can be packaged in different ways; whether the schema appears **directly in every message** or only **once in a file header** is a container/protocol-layer decision.

## 4. Comparing Trade-Offs Without Absolutism

| Criterion | More Self-Describing Payload | Explicit Schema, Minimal Payload |
| --- | --- | --- |
| Manual inspection | Easy to read field names/basic types with suitable tools | Needs schema/descriptor to interpret |
| Record size | May repeat field names/metadata | Can use shorter field tags or positional offsets |
| Parse cost | May spend time parsing field names/types | Can decode via schema table/offsets |
| Missing schema risk | Basic structure remains visible | May decode incorrectly without version/schema |
| Domain checks | Still mandatory | Still mandatory |
| Evolution | Can add fields easily if readers tolerate them | Must follow tag/layout/schema change rules |
| Debugging | Usually convenient with text like JSON | Needs schema-generated tools or decoders |
| Columnar/batch layout | Not tied to a single layout | Can pick suited layouts, though not automatically |
| Operational cost | May need fewer schema tools initially | May need registries, codegen, compatibility testing |
| Safety | Risk of huge/deep payloads or wrong types | Risk of bad offsets/lengths, bad versions, unsafe parsers |

What we want to optimize is **total system cost**: byte size, encode/decode latency, CPU, allocations, network transfer, schema management overhead, testability, and upgrade safety.

## 5. Establish the Data Contract Before Choosing a Codec

We use a batch of temperature observations. Each sample has:

- `sensorId`: sensor ID, integer from `1` to `2³²−1`.
- `sequence`: sample sequence number for the sensor, integer from `1` to `2³²−1`.
- `valueC`: finite floating-point number, in **degrees Celsius**.
- `quality`: one of `"valid"` or `"rejected"`.
- `(sensorId, sequence)` pairs **must not duplicate** within the same batch.
- Sample count per batch must not exceed `100,000`.
- `schemaVersion`: data contract version, currently `1`.

Here, `"rejected"` is measurement quality information, **not an instruction to omit `valueC`**. The example contract requires every `valueC` to remain finite; to represent “no measurement,” use a different schema or a separate presence field.

~~~ts
type Quality = "valid" | "rejected";

type Sample = Readonly<{
  sensorId: number;
  sequence: number;
  valueC: number;
  quality: Quality;
}>;

type SampleBatch = Readonly<{
  schemaVersion: 1;
  samples: readonly Sample[];
}>;

const MAX_SAMPLES = 100_000;
const UINT32_MAX = 0xffff_ffff;
~~~

**Note:** `number` in TypeScript/JavaScript does not carry `uint32` or `float64 finite` guarantees at runtime. TypeScript types are also erased at runtime. Hence **runtime validation** is needed at the data ingress boundary.

Example record:

~~~json
{
  "schemaVersion": 1,
  "samples": [
    { "sensorId": 101, "sequence": 1, "valueC": 25.5, "quality": "valid" },
    { "sensorId": 102, "sequence": 1, "valueC": -4.25, "quality": "rejected" }
  ]
}
~~~

## 6. Runtime Parser: Turning Untrusted Data into Checked Records

Do not write `const batch = JSON.parse(text) as SampleBatch` and trust the data because TypeScript reports the right type. `as` runs no validation. Use `unknown` and validate every field.

~~~ts
function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null &&
    typeof value === "object" &&
    !Array.isArray(value);
}

function readUint32Positive(
  value: unknown,
  field: string
): number {
  if (
    typeof value !== "number" ||
    !Number.isSafeInteger(value) ||
    value < 1 ||
    value > UINT32_MAX
  ) {
    throw new Error(field + " must be a positive uint32 integer");
  }
  return value;
}

function parseSampleBatch(input: unknown): SampleBatch {
  if (!isRecord(input) || input.schemaVersion !== 1) {
    throw new Error("Unsupported schema version");
  }

  if (!Array.isArray(input.samples) ||
      input.samples.length > MAX_SAMPLES) {
    throw new Error("samples must be an array within bounds");
  }

  const seen = new Set<string>();
  const samples: Sample[] = [];

  for (const raw of input.samples) {
    if (!isRecord(raw)) {
      throw new Error("Each sample must be an object");
    }

    const sensorId = readUint32Positive(raw.sensorId, "sensorId");
    const sequence = readUint32Positive(raw.sequence, "sequence");
    const key = String(sensorId) + ":" + String(sequence);

    if (seen.has(key)) {
      throw new Error("Duplicate (sensorId, sequence): " + key);
    }
    seen.add(key);

    if (
      typeof raw.valueC !== "number" ||
      !Number.isFinite(raw.valueC)
    ) {
      throw new Error("valueC must be a finite number");
    }

    if (raw.quality !== "valid" && raw.quality !== "rejected") {
      throw new Error("Unsupported quality");
    }

    samples.push(Object.freeze({
      sensorId,
      sequence,
      valueC: raw.valueC,
      quality: raw.quality,
    }));
  }

  return Object.freeze({
    schemaVersion: 1,
    samples: Object.freeze(samples),
  });
}
~~~

Properties of this function:

- Copies **recognized fields**, never passing raw network objects straight into the domain.
- Rejects `null`, strings masquerading as numbers, `NaN`/`Infinity`, and out-of-range IDs.
- Detects duplicate `(sensorId,sequence)` keys within the **same batch**.
- Accepts an empty batch as long as `schemaVersion = 1`.
- Intentionally **does not process unknown fields**. That is this lesson's policy: new fields may be ignored at the boundary **only if the contract allows it**. Never merge unknown fields into state, privileges, or system objects.

`Object.freeze` protects created objects/arrays at runtime in this example, yet **is not a general deep-immutability solution** for objects holding `Map`, `Date`, or `TypedArray` internals. Values here are only numbers and strings, so no alias exists to a buffer mutable via another view.

### Limits of the Validator

Shape-based schema checking is only part of the guarantee. For production use, you also must define:

- Does the sensor belong to this sender or tenant (**authorization**)?
- Must `sequence` increase per sensor, or merely be unique within the batch?
- Must temperature values fall within physical/device contract ranges?
- May batches arrive out of order?
- On retry, is the same `(sensorId, sequence)` in another batch a duplicate message?

These questions are not solved automatically by JSON, binary, or TypeScript. They belong to **domain semantics and storage boundaries**.

## 7. Option 1: Encode/Decode with UTF-8 JSON

JSON expresses field names and structure inside the payload. We still use the **same validator** so the format never dictates data meaning.

~~~ts
const MAX_JSON_BYTES = 4 * 1024 * 1024;

function encodeJson(batch: SampleBatch): Uint8Array {
  const safe = parseSampleBatch(batch);
  const bytes = new TextEncoder().encode(JSON.stringify(safe));

  if (bytes.byteLength > MAX_JSON_BYTES) {
    throw new Error("JSON exceeds byte limit");
  }
  return bytes;
}

function decodeJson(bytes: Uint8Array): SampleBatch {
  if (bytes.byteLength > MAX_JSON_BYTES) {
    throw new Error("JSON exceeds byte limit");
  }

  // fatal=true: reject invalid UTF-8 bytes.
  const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  const untrusted: unknown = JSON.parse(text);
  return parseSampleBatch(untrusted);
}

const untrustedExample: unknown = {
  schemaVersion: 1,
  samples: [
    { sensorId: 101, sequence: 1, valueC: 25.5, quality: "valid" },
    { sensorId: 102, sequence: 1, valueC: -4.25, quality: "rejected" },
  ],
};

const goodBatch = parseSampleBatch(untrustedExample);
const jsonBytes = encodeJson(goodBatch);
const fromJson = decodeJson(jsonBytes);

console.log(fromJson.samples.length);        // 2
console.log(fromJson.samples[0]?.valueC);     // 25.5
console.log(new TextDecoder().decode(jsonBytes));
// JSON string containing field names and corresponding values.
~~~

**Considerations when using JSON:**

- `JSON.stringify` does not validate contracts on its own. In JavaScript, `NaN` and `Infinity` serialize to `null` as JSON numbers; our parser rejects them **before** serialization.
- `undefined`, absent fields, and `null` have distinct semantics; JSON encoding does not preserve every JavaScript object distinction.
- `BigInt` is not directly supported by `JSON.stringify` by default; if 64-bit integers exceeding `number`'s safe range are needed, define conversion to strings, objects, or a supporting codec.
- `-0` may be normalized to `0` on JSON stringify; if the bit pattern or sign of zero matters, a dedicated contract is needed.
- `Date`, `Map`, `Set`, and class instances do not automatically become JSON data with full original semantics.
- UTF-8 bytes and JavaScript character counts **are not the same quantity**. Measure wire size via `bytes.byteLength`.

**Safety note:** `JSON.parse` accepts some syntactic forms an application may not want, and parsing a deeply nested/huge document can consume heavy CPU/memory. Receivers must bound payloads at ingress and avoid arbitrarily merging untrusted object keys into configuration objects or prototypes. A byte cap alone does not prevent every resource-heavy payload; depth limits, element-count limits, and timeouts may also be needed at the serving layer.

## 8. Option 2: Fixed Binary Schema with Versioned Header

Now we use the **exact same `SampleBatch` type** without repeating field names. To decode, both sides must know the **explicit binary schema**.

### Wire Contract Version 1

| Offset | Size | Type | Meaning |
| --- | ---: | --- | --- |
| `0…3` | 4 bytes | ASCII | Magic `SMP1` |
| `4` | 1 byte | `uint8` | Schema version, must equal 1 |
| `5…8` | 4 bytes | `uint32 little-endian` | Sample count `N` |
| `9…` | `17×N` bytes | Records | `N` contiguous records |

Each **17-byte** record in exact order:

| Relative Offset | Size | Type | Meaning |
| --- | ---: | --- | --- |
| `+0` | 4 | `uint32 LE` | `sensorId` |
| `+4` | 4 | `uint32 LE` | `sequence` |
| `+8` | 8 | `float64 LE` | `valueC` |
| `+16` | 1 | `uint8` | `quality`: 0=valid, 1=rejected |

**LE (little-endian)** means the least significant byte of a multi-byte number is written first. `uint8` has no endianness concern. `DataView` methods read/write numbers with explicit endianness, avoiding dependence on platform default endianness or native `TypedArray` views.

Length formula:

\[
\text{bytes} = 9 + 17N,\qquad 0\le N\le100{,}000.
\]

For the two samples in Section 7, the total is:

\[
9 + 17\times2 = 43\ \text{bytes}.
\]

This is the **uncompressed** v1 schema payload, excluding HTTP/TCP/TLS framing or other production metadata. JSON size varies with field-name and data lengths; a 43-byte figure alone does not prove binary is faster when measuring end-to-end encode/decode.

### Encoding with DataView

~~~ts
const HEADER_BYTES = 9;
const RECORD_BYTES = 17;
const MAX_BINARY_BYTES = HEADER_BYTES + MAX_SAMPLES * RECORD_BYTES;

const MAGIC = [0x53, 0x4d, 0x50, 0x31] as const; // "SMP1"

function encodeBinary(input: SampleBatch): Uint8Array {
  const batch = parseSampleBatch(input);
  const count = batch.samples.length;
  const bytes = new Uint8Array(HEADER_BYTES + count * RECORD_BYTES);
  const view = new DataView(
    bytes.buffer,
    bytes.byteOffset,
    bytes.byteLength
  );

  bytes.set(MAGIC, 0);
  view.setUint8(4, 1);
  view.setUint32(5, count, true); // true = little-endian

  let offset = HEADER_BYTES;

  for (const sample of batch.samples) {
    view.setUint32(offset, sample.sensorId, true);
    view.setUint32(offset + 4, sample.sequence, true);
    view.setFloat64(offset + 8, sample.valueC, true);
    view.setUint8(offset + 16, sample.quality === "valid" ? 0 : 1);

    offset += RECORD_BYTES;
  }

  return bytes;
}
~~~

`MAX_SAMPLES` is enforced **before allocating the buffer** via `parseSampleBatch`. Without bounding `count`, a packet with a forged header could trick a decoder into huge allocations or miscalculating offsets.

### Decoding and Checking Every Boundary

~~~ts
function decodeBinary(bytes: Uint8Array): SampleBatch {
  if (
    bytes.byteLength < HEADER_BYTES ||
    bytes.byteLength > MAX_BINARY_BYTES
  ) {
    throw new Error("Invalid message length");
  }

  const view = new DataView(
    bytes.buffer,
    bytes.byteOffset, // Crucial if bytes is a subarray of a larger buffer.
    bytes.byteLength
  );

  for (let i = 0; i < MAGIC.length; i++) {
    if (view.getUint8(i) !== MAGIC[i]) {
      throw new Error("Invalid magic header");
    }
  }

  const version = view.getUint8(4);
  if (version !== 1) {
    throw new Error("Unsupported binary version");
  }

  const count = view.getUint32(5, true);
  if (
    count > MAX_SAMPLES ||
    bytes.byteLength !== HEADER_BYTES + count * RECORD_BYTES
  ) {
    throw new Error("Count and byte length mismatch");
  }

  const samples: Sample[] = [];
  let offset = HEADER_BYTES;

  for (let i = 0; i < count; i++) {
    const flag = view.getUint8(offset + 16);
    if (flag !== 0 && flag !== 1) {
      throw new Error("Invalid quality code");
    }

    const quality: Quality = flag === 0 ? "valid" : "rejected";
    samples.push({
      sensorId: view.getUint32(offset, true),
      sequence: view.getUint32(offset + 4, true),
      valueC: view.getFloat64(offset + 8, true),
      quality,
    });
    offset += RECORD_BYTES;
  }

  // Reuse the same domain contract: positive/unique IDs, finite numbers…
  return parseSampleBatch({ schemaVersion: 1, samples });
}

const encoded = encodeBinary(goodBatch);
const decoded = decodeBinary(encoded);

console.log(encoded.byteLength);       // 43
console.log(decoded.samples.length);   // 2
console.log(decoded.samples[1]?.quality); // "rejected"
~~~

**Four safety decisions worth remembering:**

1. Check minimum and maximum byte length before reading the header.
2. Check magic/version and `count`, then require **exact byte length**, never silently ignoring trailing bytes or short reads.
3. `DataView` uses `bytes.byteOffset` and `bytes.byteLength`, working cleanly even when `Uint8Array` is a view into a larger buffer.
4. Decoded data **still passes through the domain validator**. Successfully reading a `float64` off the wire does not prove it is finite or business-valid.

Here, the byte sequence has a simple layout yet **contains no field names**. Without schema documentation, a receiver cannot tell whether the first four bytes of a record are an ID or a count and cannot deduce the unit of `valueC`. Magic/version help **identify the codec version**, not replace the schema.

## 9. Round-Trips and Testing Both Codecs Under the Same Contract

A correct encoder and decoder must preserve **data semantics**: from a validated record, encoding and then decoding must recover the required fields within published numeric bounds.

~~~ts
function assertSameBatch(a: SampleBatch, b: SampleBatch): void {
  if (
    a.schemaVersion !== b.schemaVersion ||
    a.samples.length !== b.samples.length
  ) {
    throw new Error("Version or sample count mismatch");
  }

  for (let i = 0; i < a.samples.length; i++) {
    const x = a.samples[i]!;
    const y = b.samples[i]!;

    if (
      x.sensorId !== y.sensorId ||
      x.sequence !== y.sequence ||
      x.valueC !== y.valueC ||
      x.quality !== y.quality
    ) {
      throw new Error("Record mismatch at index " + i);
    }
  }
}

const original = parseSampleBatch(untrustedExample);

assertSameBatch(original, decodeJson(encodeJson(original)));
assertSameBatch(original, decodeBinary(encodeBinary(original)));
console.log("Round-trip succeeded");
~~~

In our sample data, `valueC` is a normal finite number, so `!==` suffices to compare values. If the contract must distinguish `-0` from `0`, `NaN` values, or floating-point bit patterns, design a different equality check and accept that standard JSON does not preserve every bit state of `number`.

### Testing Invalid Inputs

~~~ts
function mustReject(action: () => unknown): void {
  let failed = false;

  try {
    action();
  } catch {
    failed = true;
  }

  if (!failed) throw new Error("Expected input to be rejected");
}

mustReject(() => parseSampleBatch({
  schemaVersion: 1,
  samples: [{ sensorId: "101", sequence: 1,
    valueC: 25.5, quality: "valid" }],
}));

mustReject(() => parseSampleBatch({
  schemaVersion: 1,
  samples: [{ sensorId: 101, sequence: 1,
    valueC: Infinity, quality: "valid" }],
}));

const truncated = encoded.subarray(0, encoded.byteLength - 1);
mustReject(() => decodeBinary(truncated));

const brokenVersion = encoded.slice();
brokenVersion[4] = 2;
mustReject(() => decodeBinary(brokenVersion));

const brokenFlag = encoded.slice();
brokenFlag[HEADER_BYTES + 16] = 99;
mustReject(() => decodeBinary(brokenFlag));
~~~

`subarray()` in the test creates a shared view into `encoded` read only synchronously; `slice()` makes a copy so we can mutate one byte without altering the original sample. In real concurrent flows, never allow a writer to mutate a buffer while a decoder reads it without proper ownership/synchronization.

**Do not test only happy-path data.** Binary decoders especially require tests for zero length, short headers, oversized `count`, wrong byte order, extra trailing bytes, non-finite floats, invalid enums, duplicate IDs, and unsupported protocol versions.

## 10. Schema Evolution: Data Changes Must Follow Compatibility Rules

A schema does not stay frozen forever. After deployment, you may want to add:

- `deviceModel` or `location` per sample.
- `capturedAtMs` and timezone/time source.
- New quality codes like `"calibrating"`.
- A display unit different from `valueC`.
- Numbers with different precision or range.

Every change must consider **old readers** and **old writers**.

### Three Compatibility Levels

| Concept | Meaning in a Deployment |
| --- | --- |
| **Backward compatibility** | **New** readers can read data produced by **old** writers |
| **Forward compatibility** | **Old** readers can read data produced by **new** writers |
| **Full compatibility** | Both directions above are supported under the contract |

These are defined by **how readers interpret data**, not merely whether a parser “doesn't crash.” Parsing without crashing while misreading units, status, or timestamps is still **semantically incompatible**.

### Example: Adding an Optional Field

Schema v1:

~~~json
{ "sensorId": 101, "sequence": 1, "valueC": 25.5, "quality": "valid" }
~~~

Schema v2 wants to add `deviceModel`:

~~~json
{
  "sensorId": 101,
  "sequence": 1,
  "valueC": 25.5,
  "quality": "valid",
  "deviceModel": "T-200"
}
~~~

An old reader **may** continue consuming v2 if its contract allows **ignoring unknown fields** and the version/wrapper does not force rejection of v2. In this lesson's parser example, `schemaVersion` must equal `1`, so **a v2 payload with `schemaVersion = 2` will be rejected** even if all other fields match v1. That is an **intentional safety decision**, not an inherent limitation of JSON.

A new reader can accept v1 if `deviceModel` is optional or has a **clearly defined** default value. Never invent arbitrary defaults that falsify historical data.

### Binary Schemas Need Upgrade Rules

With fixed layout `SMP1`, adding one byte to each v1 record without changing the header or version causes old decoders to miscalculate offsets or reject lengths. One approach is:

- Define `version = 2` and an explicit v2 layout table.
- Write a decoder recognizing v1/v2 and **normalizing** both into the same new domain type.
- Maintain saved old files/messages (*golden fixtures*) for all supported versions.
- Roll out v2 writers only after necessary readers have been upgraded.

**Field-tagged** protocols like Protocol Buffers follow different evolution rules: adding a new field at a new tag can be skipped by old readers; never arbitrarily **reuse a field number** for an incompatible meaning. Handling of unknown fields, defaults, presence, repeated fields, and enums also depends on schema/runtime version, so verify exact behavior with your toolchain.

### Reader Schema and Writer Schema

In systems like Avro, there can be a **writer schema** describing how data was encoded and a **reader schema** describing how the receiver wants to read it. A *schema resolution* mechanism handles specified compatible changes; it does not automatically convert **semantic** changes like °C to °F without business rules.

**Principle:** version fields, schema registries, and generated code identify shape. They do not replace **migrating/validating data meaning**.

## 11. Where to Put the Schema: Embedded, Referenced, or Pre-Distributed?

Three common patterns exist:

### 11.1. Embedding Schema or Descriptive Metadata in Data

Suited for long-lived files, exchanges without a shared environment, or analytical tools reading many independent datasets. However, schemas and metadata increase container size; in many formats that cost is paid **once per file** rather than per record.

For example, Arrow IPC or Parquet embeds schema information in the file/stream structure, helping a compatible reader understand column layout. Still, you need separate **domain rules** to validate IDs, units, and data quality.

### 11.2. Referencing Schema by ID/Fingerprint

A compact message can carry a `schemaId`; the receiver queries a registry to fetch or cache known schemas. The benefit is avoiding repeating schema information in every message; in exchange, you must manage:

- Availability, caching, and access control of the schema registry.
- Policy when a schema ID is unrecognized.
- Whether schema updates preserve immutability per ID.
- Versioning, compatibility checks, and rollbacks.
- Offline operation or reading multi-year archives.

**Never treat `schemaId` as proof of trustworthy data.** The payload can still be corrupted, forged, or violate semantic constraints.

### 11.3. Out-of-Band Contract Distribution

An HTTP endpoint can rely on API version, `Content-Type`, and published schema documentation. This approach is simple when both sides share clear deployment processes. Risk increases if files outlive original docs, or if an outdated client sends the wrong version.

A project can combine all three: schemas managed centrally, an ID accompanying messages, and a snapshot of schema plus metadata embedded in archive files.

## 12. Record-Oriented or Columnar Serialization?

Choosing a schema/format affects not only wire byte counts; it also impacts **data structures after decoding**.

### Record-Oriented Representation (Logical AoS)

~~~ts
const records: readonly Sample[] = goodBatch.samples;

function sumValidRecords(samples: readonly Sample[]): number {
  let result = 0;

  for (const sample of samples) {
    if (sample.quality === "valid") result += sample.valueC;
  }

  return result;
}

console.log(sumValidRecords(records)); // 25.5
~~~

This representation is convenient for querying a sample by ID, logging, debugging, or returning DTOs. Yet an aggregation over millions of samples may only need `valueC` and `quality`, without touching `sensorId`/`sequence` inside the loop.

### Projecting into Columns (SoA) for Batch Processing

~~~ts
type SampleColumns = Readonly<{
  valuesC: Float64Array;
  valid: Uint8Array;
}>;

function toColumns(batch: SampleBatch): SampleColumns {
  const n = batch.samples.length;
  const valuesC = new Float64Array(n);
  const valid = new Uint8Array(n);

  for (let i = 0; i < n; i++) {
    const item = batch.samples[i]!;
    valuesC[i] = item.valueC;
    valid[i] = item.quality === "valid" ? 1 : 0;
  }

  return { valuesC, valid };
}

function sumValidColumns(columns: SampleColumns): number {
  const { valuesC, valid } = columns;

  if (valuesC.length !== valid.length) {
    throw new Error("Columns do not have the same element count");
  }

  let result = 0;
  for (let i = 0; i < valuesC.length; i++) {
    if (valid[i] === 1) result += valuesC[i]!;
  }
  return result;
}

const columns = toColumns(goodBatch);
console.log(sumValidColumns(columns)); // 25.5
~~~

`Float64Array` and `Uint8Array` store numeric elements contiguously in **separate arrays**, convenient for certain columnar scans. However, `toColumns` requires **a conversion pass and allocation**; if you only sum once, scanning records directly may win. Never claim SoA is always faster without measuring decode + projection + query together.

**Common bug:** sorting `valuesC` while forgetting to sort `valid` identically breaks row alignment across columns. Every column in the same projection must share **ordering, logical length, and source version**.

### How Do ECS and SIMD Relate?

In **ECS**, a system may only need `Position` and `Velocity` columns; there is no need to serialize every field or behavior of an object. When exchanging data between systems, choose schemas serving the **access pattern to transmit** instead of dumping the whole internal object graph.

**Batch processing** encodes many records in one pass, reducing I/O call overhead. **SIMD** can benefit homogeneous contiguous numeric data, yet using `TypedArray` or a binary format **does not guarantee** the runtime emits SIMD instructions. Locality and memory bandwidth are properties of the **post-decode processing path**, not merely network payload size.

## 13. Zero-Copy, Buffer Reuse, and Ownership

A codec receiving a `Uint8Array` may receive a **view** over a larger byte region. Distinguish:

- **Copy:** two independent byte regions; mutating one does not alter the other.
- **View/alias:** multiple references reading/writing the same buffer.
- **Transfer ownership:** an environment supports transferring buffer ownership to a worker; the sender must stop using the old buffer.
- **Shared memory:** workers see the same memory region; requires environment-appropriate synchronization/ownership.

In Section 8's binary decoder, `DataView` reads directly over the passed-in byte slice; that **avoids copying bytes during reading**, yet the resulting `Sample` instances are **new objects**, not a fully zero-copy pipeline. Decoding into new `TypedArray` columns still incurs buffer allocation and element writes.

With differing endianness, interleaved fields like the 17-byte record, and domain validation requirements, merely **reinterpreting** an entire buffer as a `Float64Array` will not produce a valid `valueC` column. Record offsets may not even match typed-array alignment rules. `DataView` suits unaligned binary fields; optimal columnar forms require designing or converting to an appropriate layout.

### Do Not Release/Reuse Buffers Prematurely

~~~text
Producer receives bytes in buffer A.
Decoder begins reading buffer A.
Producer returns A to pool.
Next message overwrites A.
Decoder continues reading → data can mix versions.
~~~

A sound design can:

1. Grant the decoder **buffer ownership** until completion, only then returning it to the pool.
2. Copy the needed region into another buffer and return the input slice early.
3. Truly transfer ownership to the worker/decoder with an explicit return protocol.

TypeScript-level `Readonly<Uint8Array>` cannot stop other aliases from mutating bytes. When publishing snapshots or using multiple workers, define who may write and when readers may read.

## 14. Framing for Continuous Streams

A `read()` call on TCP/streams can return **a partial message**, **multiple messages**, or data split into chunks differing from logical message sizes. Never assume “one read = one JSON object or one binary batch.”

Framing approaches:

| Approach | Idea | Things to Watch |
| --- | --- | --- |
| **Length prefix** | Write payload byte count before payload | Validate length before allocating, endianness, bounds |
| **Delimiter/NDJSON** | One JSON value per line | Encoder must escape newlines inside strings; cap line length |
| **Container format** | Header + schema/metadata + blocks | Reader must understand blocks, sizes, and corruption checks |
| **Built-in protocol framing** | HTTP body, message broker frame, RPC framing | Do not confuse message boundary with transport read chunk |
| **Record count + fixed size** | Header determines exact total bytes | Must buffer full header to compute length; version fixes record size |

Our `SMP1` schema has fixed record size and `count` in the header, so a stream parser can wait for **the 9-byte header**, read `count` (checking max bounds), and then wait for `9 + 17N` bytes to hand to `decodeBinary`. When multiple messages appear back-to-back in a stream, the parser splits frames by computed length.

An independent 4-byte **length prefix** can also precede payloads to support variable-length messages later, provided endianness, max bytes, whether the prefix includes itself, and mid-stream disconnects are defined uniformly.

**Never allocate from an arbitrary network-supplied length without checking bounds.** Too few bytes or a forged count can cause denial of service. Decoders must cap memory, time, total pending messages, and in-flight connections; that is part of the operational contract.

## 15. How Do Explicit Schemas Help Testing and Governance?

The benefits of an explicit schema go beyond compact payloads:

- **Code generation:** generate types and codecs across multiple languages.
- **Contract tests:** producers and consumers verify message shape together.
- **Compatibility checks:** catch changes that risk breaking older readers/writers.
- **Migrating historical data:** clearly identify which version stored data belongs to.
- **Data catalog/lineage:** know which fields are IDs, units, and data sources.
- **Privacy governance:** identify sensitive fields, controlling logging and exports.
- **Replayability:** re-read saved data using its stored schema/version instead of guessing old structures.

However, schemas introduce costs: updating documentation, versioning, registries, build pipelines, and multi-version testing. An unmaintained JSON Schema can be worse than a simple contract tested rigorously.

### Contracts Beyond the Schema

A message containing user data may be **schema-valid** yet forbidden to process due to missing permissions. Likewise, a checksum can confirm bytes did not flip accidentally without proving the sender is trusted. To protect against forgery, enforce proper **authentication, authorization, and integrity/authenticity** such as TLS and message authentication per system design.

Never treat hashes, magic bytes, versions, or schema registries as security replacements for identity and permission checks.

## 16. Choosing Formats by Workload, Not Reputation

An illustrative decision matrix:

| Need | Worth Trying | Questions to Verify |
| --- | --- | --- |
| Public API, debugging, cross-platform integration | JSON + schema/validation | Payload size, latency, type errors, compatibility needs |
| High-volume internal RPC | Protobuf or schema-backed codec with generated types | Schema distribution, encode/decode CPU, bytes, versioning |
| Long-lived event streams with frequent schema changes | Format with suitable schema registry/container | Reader/writer compatibility, replay, batching, idempotency |
| Columnar batch exchange between analytics jobs | Arrow IPC or suitable columnar format | Layout conversion cost, memory ownership, schema |
| Analytical storage reading few columns | Parquet or columnar format with compression/metadata | Predicate pushdown, file sizes, schema evolution |
| Embedded devices with tight byte/runtime limits | Standardized binary protocol or versioned fixed layout | Endianness, bounds, schema tooling, device upgrades |
| Ops tools needing human payload inspection | JSON or accompanying text debug mode | Avoid leaking sensitive fields; do not treat debug format as contract |

For instance, a telemetry system might accept JSON at the **ingestion boundary**, convert to verified domain records, encode via a binary schema when passing batches across internal services, and finally store columnar files for analytics. **There is no requirement that every hop use the same format**, provided conversions preserve semantics and have version contracts.

### Compression and Overhead

Text JSON repeats field names, making raw payloads larger; yet **compression** can shrink repeated strings substantially. Some binary codecs also carry their own overhead or support block/column compression. Therefore, when comparing network transfer, measure **post-compression size, compression/decompression CPU, latency, and load**—never draw conclusions from raw byte counts on a toy example.

### Smaller Binary Does Not Automatically Decode Faster

`DataView` reads field by field in a JavaScript loop, whereas `JSON.parse` may be deeply optimized inside the engine. If a binary decoder allocates an object per record, it still incurs allocations. If an application only needs to sum `valueC`, a binary decoder can scan and aggregate directly without creating objects—but that is an **algorithm and output-contract change**, not merely a format swap. Compare pipelines performing the **same work** or explicitly disclose differences.

## 17. Designing Fair Benchmarks

A valid benchmark should isolate these stages:

~~~mermaid
flowchart LR
    A["Domain source"] --> B["Validate / normalize"]
    B --> C["Encode"]
    C --> D["Bytes / compression / network"]
    D --> E["Decode"]
    E --> F["Validate / migrate"]
    F --> G["AoS/SoA projection"]
    G --> H["Query / batch compute"]
~~~

**Metrics to measure:**

| Metric | Meaning |
| --- | --- |
| **Raw bytes / compressed bytes** | Actual storage/network cost |
| **Encode latency and allocations** | Cost to turn domain into bytes |
| **Decode latency and allocations** | Cost to restore validated domain |
| **Validation/migration** | Cost to enforce schema and version |
| **Projection to SoA** | Cost to switch layout before numeric work |
| **Query latency/throughput** | Actual post-decode workload |
| **Peak RAM / GC** | Live buffers, temporary objects, reclamation |
| **End-to-end p50/p95/p99** | Experience across load distribution |
| **Error handling/reject rate** | Invalid payloads, bad versions, limit breaches |
| **Compatibility test pass** | Can old/new readers still read accurately per contract? |

### Recommended Experiment Matrix

1. **Batch sizes:** 1, 100, 10,000, and 100,000 samples.
2. **Record width:** four fields only vs. adding lots of unused cold metadata.
3. **Content:** short/long numbers, high/low field repetition, quality distributions.
4. **Reuse ratio:** decode-then-compute-once vs. many queries over the same projection.
5. **Formats:** JSON, illustrative custom binary, and schema-backed library codec if used.
6. **Compression:** on/off with identical algorithm and level settings.
7. **Versions:** v1 only, mixed versions, migration ratios.
8. **Invalid data:** truncated payloads, forged counts, bad enums, deep JSON, malformed bytes.
9. **Load:** worker concurrency, queue depths, wait times.
10. **Environment:** runtime, version, CPU, GC, network, warmup, iteration counts.

Do not benchmark JSON parsing into objects against binary directly reading `float64` to sum a total and declare “binary decoder is faster” if both sides do not produce the same output. Compare both pipelines with the **same domain output**, and run a clearly labeled second experiment for **binary direct aggregation** as an algorithmic optimization.

## 18. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| **“JSON needs no schema”** | Wrong-typed data still parses | Runtime validation and versioned contracts |
| **“Binary is automatically self-schema'd”** | Bytes are meaningless without layout/descriptor | Publish and version schemas explicitly |
| **Omitting measurement units** | °C misread as °F | Unit names/metadata and migrations |
| **Confusing JSON numbers with exact int64** | Precision loss beyond safe integers | Decimal strings, appropriate BigInt/binary |
| **Silently converting missing to 0** | Corrupts missing-data semantics | Explicit presence/nullable/default rules |
| **Unbounded counts or payloads** | Excessive allocation, DoS | Quotas before parsing/allocating |
| **Inconsistent default endianness** | Wrong numbers across platforms | Explicit LE/BE in codec |
| **Skipping version checks** | Mis-parsed offsets/old schemas | Versioned headers, per-version decoders |
| **Reusing field tags for new meanings** | Historical data misinterpreted | Evolution rules, reserved tags |
| **Ignoring trailing/truncated bytes** | Accepts corrupted messages | Framing checks, exact lengths |
| **Skipping validation after decode** | Valid types with nonsense IDs/quality | Normalize through the same domain parser |
| **Decoding while producer overwrites buffer** | Data mixes two versions | Clear ownership/copy/transfer |
| **Never testing old data** | Upgrades break archives and clients | Golden fixtures + compatibility matrix |
| **Measuring only wire size** | Ignores CPU, GC, projection | Measure end-to-end and workload |
| **Rolling custom binary without capacity** | Hard-to-audit decoders, tricky version bugs | Prefer standardized codecs when appropriate |

## 19. Applied Exercises

**Exercise 1 – Four conceptual layers.** Given `{"sensorId":101,"valueC":25.5}`, distinguish domain data, schema, semantic invariants, and encoding. What does JSON tell you, and what strictly requires an application contract?

**Exercise 2 – Two dimensions of “self-describing.”** A binary file embeds an Avro schema in its header, while a JSON API ships with an out-of-band JSON Schema. Explain why you cannot call the first “schemaless” or the second “schema-free.”

**Exercise 3 – Wire size calculation.** Under `SMP1` with a 9-byte header and 17-byte records, calculate payload size for 0, 2, and 100,000 samples. *Reference answers:* **9**, **43**, and **1,700,009 bytes** respectively, excluding compression/network framing.

**Exercise 4 – Proper round-trip.** Run `encodeJson/decodeJson` and `encodeBinary/decodeBinary` on the two samples from Section 7. Confirm both return identical `sensorId`, `sequence`, `valueC`, and `quality`. Why need the two byte sequences not match?

**Exercise 5 – Invalid fields.** Construct payloads with `sensorId = -1`, `sequence = 1.5`, `quality = "unknown"`, `valueC = Infinity`, or duplicate `(sensorId,sequence)` pairs. Identify which step rejects each case and why syntax parsing is not enough.

**Exercise 6 – Endianness.** Change one `getUint32` call in the decoder from little-endian to big-endian. When `sensorId` is 101, will the decoded value still be 101? Explain at the byte level why schemas must state endianness.

**Exercise 7 – Evolution v1/v2.** Add an optional `deviceModel`, and later change units from °C to °F. Evaluate both changes for backward/forward compatibility. Design how a new reader converts v1 data into the canonical domain without guessing units.

**Exercise 8 – Untrusted headers.** Construct a binary message claiming `count = 100,000` with only a 9-byte payload; then test trailing bytes and `quality = 99`. List the checks preventing the decoder from reading out of bounds or accepting bad data.

**Exercise 9 – Streaming/framing.** A TCP read returns the first 5 bytes of the header, then 20 bytes, out of a 43-byte message. Design parser states waiting for full headers, validating `count`, accumulating up to exact frame length, and invoking the decoder. When must the connection be aborted for limit violations?

**Exercise 10 – AoS/SoA.** With 100,000 samples, compare decoding into `Sample[]` objects and summing valid `valueC` against converting into `Float64Array`/`Uint8Array` first. Measure projection cost and 1 vs. 100 query passes. Why does a binary format not eliminate layout conversion costs?

**Exercise 11 – Registry and operations.** Propose how to publish schema IDs/versions and test compatibility across three reader services where one lags behind on upgrades. How must the system behave upon receiving an unknown schema ID?

**Exercise 12 – Data security.** A JSON message carries an unknown field containing private data, while a binary message header declares a huge length. Specify ingress policies, byte quotas, authorization checks, safe logging, and avoiding dangling aliases to pooled buffers.

## Key Takeaways

**Self-describing formats and explicit schemas are two aspects that can work together.** A JSON payload reveals field names and syntactic types without enforcing business constraints; a compact binary payload requires a schema for interpretation, yet that schema may ride inside the container, live in a registry, or be agreed in advance.

A sustainable design flow is: **define domain contract → choose schema/version → choose encoding/framing → validate data at the boundary → convert to a workload-appropriate representation**. Keep codecs decoupled from business logic; guard byte lengths, endianness, IDs, arithmetic, versions, and buffer ownership. Only after correctness and old/new reader compatibility are verified should you optimize JSON, binary, AoS/SoA, batching, or SIMD based on **full-pipeline** measurements—never choosing a format on speed reputation alone.

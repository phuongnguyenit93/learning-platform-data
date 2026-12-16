# Verifying Equivalence After an Encode-Decode Round-Trip

In the **Serialization** chapter of **Data-Oriented Programming (DOP)**, we need to transform data sitting in memory into a representation suitable for transmission or storage, and then restore it. This process is commonly called **encoding/serialization** and **decoding/deserialization**.

Yet running both functions without errors **does not prove** the decoded data remains correct. An integer may have been rounded; an optional field may have vanished; a timestamp may have lost its time zone; a set's ordering may have changed; a value type may have turned into a string; a fresh object may hold identical contents while losing reference identity. If the problem requires only the same **meaning**, many of those differences are acceptable. If the application demands bit-for-bit or byte-for-byte exactness, they are bugs.

Therefore, the central question is:

**After a `decode(encode(value))` round-trip, what must be proven preserved, using which comparison, and under what assumptions?**

For example, a service ingests batches of sensor readings. Business logic must preserve exact IDs, timestamps, measurements, and quality flags; the ordering of the **readings list** must stay stable, whereas **label** ordering may not matter. When encoding to JSON and decoding back, naively checking whether two objects share memory addresses or identical JSON strings fails to express that contract.

**Lesson objectives:** distinguish byte-level, structural, and semantic equivalence; state round-trip invariants; build a TypeScript codec with schema/versioning and validation; verify floats, Unicode, timestamps, optional fields, collections, and binary formats; apply golden vectors, property-based/differential/fuzz tests; evaluate version changes, security, copy costs, and end-to-end performance. These principles support DOP—explicit data contracts, processing decoupled from storage models—while remaining directly relevant to DOD, SoA, ECS, batching, and SIMD data.

## 1. A Round-Trip Is a Test of the Data Contract

Suppose:

- `D` is the domain of meaningful data values in the application;
- `W` is the domain of wire, file, or binary memory representations;
- `E: D → W` is encoding;
- `P: W → D` is decoding (defined only for valid inputs);
- `N: D → D` is contract-defined **normalization**;
- `≈` is the **equivalence relation accepted by the application**.

The core test:

\[
P(E(x)) \approx N(x), \qquad x\in D_{\mathrm{valid}}.
\]

If the format and types allow **exact** restoration with no normalization step, set `N(x)=x` and compare strictly. If the format is designed to store only a **projection** or normalize labels/floats, demanding `P(E(x))` match the raw original object in every aspect misses the point.

```text
Source value x (in domain)
      |
      v
  Validate + Normalize N(x)
      |
      v
    Encode E
      |
      v
  Wire / bytes / JSON
      |
      v
    Decode P
      |
      v
  Restored value x'
      |
      v
 Compare x' against N(x) per contract
```

The goal of testing is not merely getting `true`, but stating **which fields must match, which are normalized, what information may be dropped, and what must never change**.

## 2. Four Equivalence Levels to Distinguish

| Level | Question | Example |
|---|---|---|
| **Byte equality** | Do two representations have identical bytes in identical order? | `01 02` differs from `02 01` even if interpreted identically under opposite endianness |
| **Structural equality** | Same fields, types, elements, and preserved ordering? | Two distinct JavaScript objects holding identical properties |
| **Semantic equality** | Do two values lead to identical business behavior/meaning? | Label sets `["a","b"]` and `["b","a"]` may be equivalent |
| **Identity / reference-graph equality** | Do nodes keep the same aliasing, cycles, or identities as before? | Do two fields pointing to one object before encode still share it after decode? |

With plain JSON, `JSON.parse(JSON.stringify(x)) === x` is almost always **false** for objects, since parsing allocates a fresh object. That is not a bug if the contract demands only value equivalence.

```ts
const original = { id: "A", quantity: 2 };
const restored = JSON.parse(JSON.stringify(original));

console.log(original === restored); // false: different references.
console.log(original.id === restored.id); // true.
console.log(original.quantity === restored.quantity); // true.
```

Conversely, a program relying on **aliasing** cannot accept restoring two independent objects even with matching contents. **Never treat deep equality as a universal default answer for every data format.**

## 3. Two Different Round-Trip Laws

Two directions should be tested, answering distinct questions.

### 3.1. Value → Representation → Value

\[
\operatorname{decode}(\operatorname{encode}(x))\approx N(x).
\]

This is a **value round-trip**: information needed by the application survives serialization intact.

### 3.2. Representation → Value → Representation

\[
\operatorname{encode}(\operatorname{decode}(w)) = C(w)
\]

Here `C` is **representation canonicalization** when a format offers multiple encodings for the same value. For JSON:

```json
{"a":1,"b":2}
```

and:

```json
{ "b": 2, "a": 1 }
```

are value-equivalent yet **byte-different** due to whitespace and key order. Do not demand `encode(decode(w)) === w` for arbitrary valid JSON.

When an encoder produces a **stable canonical representation** and the decoder parses it faithfully, a stronger invariant holds:

\[
E(P(E(x))) = E(x).
\]

That is, **re-encoding a representation emitted by the encoder produces identical bytes**. This helps cache keys, content hashes, snapshots, and determinism tests. However, **custom canonical JSON is stable only within its own contract and implementation**, not automatically equivalent to a formal standardized canonical JSON spec.

## 4. Information Commonly Lost Across Encode/Decode

Before designing a codec, know what the format can represent.

| Source Data | Typical Behavior with `JSON.stringify/parse` | Contract Decision Required |
|---|---|---|
| `undefined` in object | Property may be omitted | Distinguish absent from null or not? |
| `undefined` in array | Element may become `null` | Permit holes or missing elements? |
| `NaN`, `Infinity` | When stringified to JSON, values become `null` | Reject or encode with an explicit tag? |
| `-0` | Usually serialized as `0` | Must the sign of zero be preserved? |
| `BigInt` | `JSON.stringify` throws by default | Use decimal string/tag with validation? |
| `Date` | `Date.toJSON` typically emits an ISO string | Restore `Date`, store epoch, or keep string? |
| `Map`, `Set` | Contents not preserved directly as expected | Define array form and ordering/uniqueness |
| `Uint8Array` | Not a standard JSON binary blob | Use Base64, number array, or binary format |
| `class instance` | Prototype/methods are not preserved | Use DTOs and factories/validators |
| Cyclic objects | Standard JSON throws | Use ID/graph codec or reject |
| Two fields pointing to one object | Aliasing is lost after parse | Preserve identity or only values? |
| Integers beyond JS safe range | Can lose precision | Bound `safe integer` or store as string |
| Unicode strings | UTF-8 bytes and normalization forms can differ | Choose explicit encoding and normalization |

**Key rule:** if a format does not support a case, you can **reject the input**. You do not have to support every programming-language construct. A small codec with a tight valid domain is usually far more accurate and verifiable than one attempting to preserve everything without a clear contract.

## 5. Defining the Valid Domain and Normalization Function

Our running example is a **batch of sensor measurements**:

```ts
type Quality = "ok" | "warn";

type Reading = Readonly<{
  sensorId: string;
  value: number;
  quality: Quality;
}>;

type MeasurementBatch = Readonly<{
  batchId: string;
  capturedAtMs: number;
  readings: ReadonlyArray<Reading>;
  labels: ReadonlyArray<string>;
  note?: string;
}>;
```

Domain contract:

1. `batchId` and every `sensorId` are non-empty ID strings, length-bounded, without auto-trimming whitespace; `sensorId`s within one batch must be unique.
2. `capturedAtMs` is a non-negative safe integer in **milliseconds since Unix epoch UTC**. Never store arbitrary-timezone date-time strings.
3. `readings` is an **ordered list**: element order is part of the data.
4. `value` is a finite JavaScript number. `NaN`/`±Infinity` are rejected. `-0` normalizes to `+0` because this problem **does not distinguish signed zero**.
5. `quality` accepts only `"ok"` or `"warn"`.
6. `labels` carries **set semantics**: deduplicate and sort for canonical representation. Input label order carries no business meaning.
7. `note` may be **absent**. When present, it must be a valid non-empty string; `null`, present `undefined`, and empty string are not treated as the same value.
8. Element counts, field lengths, and wire byte sizes have explicit bounds.

Two batches such as:

```ts
const batchA: MeasurementBatch = {
  batchId: "b-01",
  capturedAtMs: 1_760_000_000_123,
  readings: [
    { sensorId: "s-1", value: -0, quality: "ok" },
    { sensorId: "s-2", value: 12.5, quality: "warn" }
  ],
  labels: ["beta", "alpha", "alpha"]
};

const batchB: MeasurementBatch = {
  batchId: "b-01",
  capturedAtMs: 1_760_000_000_123,
  readings: [
    { sensorId: "s-1", value: 0, quality: "ok" },
    { sensorId: "s-2", value: 12.5, quality: "warn" }
  ],
  labels: ["alpha", "beta"]
};
```

are **semantically equivalent** under this contract, even though the unnormalized objects are neither byte-identical nor structurally identical. If another application uses `-0` to encode direction or depends on label order, this contract **does not fit**; it must define a different equivalence relation.

## 6. TypeScript Types Do Not Replace Runtime Validation

TypeScript type aliases help the compiler catch mistakes during type-checking, yet inputs from JSON, files, networks, or `unknown` **do not turn into valid data automatically**. `JSON.parse` never verifies that `capturedAtMs` is a safe integer or `quality` is an allowed variant.

The data pipeline should separate:

```mermaid
flowchart LR
    U["Unknown input / bytes"] --> F["Byte limit + syntax parse"]
    F --> V["Runtime schema validation"]
    V --> N["Normalize to domain DTO"]
    N --> P["Pure processing"]
    P --> E["Encode per wire schema/version"]
    E --> W["Byte stream / file"]
```

On encode, the application can also validate once at the domain boundary or normalize newly generated values; never rely on TypeScript type declarations as proof of valid runtime inputs. This contract is especially critical when data arrives from services written in other languages.

## 7. Implementing a Bounds-Checked TypeScript Normalizer

Code snippets from this section through Section 10 form **one cohesive TypeScript codec example**, ready to sit in a single TypeScript module running on environments supporting `TextEncoder/TextDecoder`. They require no third-party libraries. Their purpose is illustrating invariants, not replacing battle-tested schema/serializer libraries.

### 7.1. Constants and Structural Helpers

```ts
const MAX_WIRE_BYTES = 1_048_576; // 1 MiB
const MAX_READINGS = 10_000;
const MAX_LABELS = 128;
const MAX_ID_LENGTH = 64;
const MAX_NOTE_LENGTH = 2_048;

type PlainRecord = Record<string, unknown>;

function asRecord(value: unknown, path: string): PlainRecord {
  if (typeof value !== "object" || value === null ||
      Array.isArray(value)) {
    throw new Error(path + ": expected object");
  }
  const proto = Object.getPrototypeOf(value);
  if (proto !== Object.prototype && proto !== null) {
    throw new Error(path + ": expected plain object");
  }
  return value as PlainRecord;
}

function own(record: PlainRecord, key: string): boolean {
  return Object.prototype.hasOwnProperty.call(record, key);
}

function checkKeys(
  record: PlainRecord,
  required: ReadonlyArray<string>,
  optional: ReadonlyArray<string>,
  path: string
): void {
  const allowed = new Set([...required, ...optional]);
  for (const key of required) {
    if (!own(record, key)) {
      throw new Error(path + ": missing " + key);
    }
  }
  for (const key of Object.keys(record)) {
    if (!allowed.has(key)) {
      throw new Error(path + ": unexpected " + key);
    }
  }
}

function idString(value: unknown, path: string): string {
  if (typeof value !== "string" ||
      value.length === 0 ||
      value.length > MAX_ID_LENGTH ||
      value.trim() !== value) {
    throw new Error(path + ": invalid identifier");
  }
  return value;
}

function timestampMs(value: unknown): number {
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) ||
      value < 0) {
    throw new Error("capturedAtMs: invalid epoch milliseconds");
  }
  // -0 is also a safe integer, yet JSON writes it as 0.
  return Object.is(value, -0) ? 0 : value;
}
```

Here, `idString` does not alter Unicode or trim whitespace. For system IDs, silent normalization can alter identity; if desired, make it an explicit business rule. `value.length` here checks **JavaScript UTF-16 code units**, while the final wire check caps **UTF-8 bytes**.

### 7.2. Normalizing Each Reading and the Whole Batch

```ts
function normalizeReading(input: unknown, index: number): Reading {
  const path = "readings[" + index + "]";
  const record = asRecord(input, path);
  checkKeys(
    record,
    ["sensorId", "value", "quality"],
    [],
    path
  );

  const sensorId = idString(record.sensorId, path + ".sensorId");
  const value = record.value;
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new Error(path + ".value: non-finite number");
  }
  if (record.quality !== "ok" && record.quality !== "warn") {
    throw new Error(path + ".quality: unsupported value");
  }

  return {
    sensorId,
    value: Object.is(value, -0) ? 0 : value,
    quality: record.quality
  };
}

function normalizeBatch(input: unknown): MeasurementBatch {
  const record = asRecord(input, "batch");
  checkKeys(
    record,
    ["batchId", "capturedAtMs", "readings", "labels"],
    ["note"],
    "batch"
  );

  const batchId = idString(record.batchId, "batchId");
  const capturedAtMs = timestampMs(record.capturedAtMs);

  if (!Array.isArray(record.readings) ||
      record.readings.length > MAX_READINGS) {
    throw new Error("readings: invalid array length");
  }
  const readings: Reading[] = record.readings.map(
    (value: unknown, index: number) => normalizeReading(value, index)
  );
  const sensorIds = new Set<string>();
  for (const item of readings) {
    if (sensorIds.has(item.sensorId)) {
      throw new Error("readings: duplicate sensorId");
    }
    sensorIds.add(item.sensorId);
  }

  if (!Array.isArray(record.labels) ||
      record.labels.length > MAX_LABELS) {
    throw new Error("labels: invalid array length");
  }
  const labels = [...new Set(
    record.labels.map((item: unknown, i: number) =>
      idString(item, "labels[" + i + "]")
    )
  )].sort(); // Canonical rule: default UTF-16 code-unit order.

  const hasNote = own(record, "note");
  if (hasNote && (
      typeof record.note !== "string" ||
      record.note.length === 0 ||
      record.note.length > MAX_NOTE_LENGTH)) {
    throw new Error("note: invalid optional field");
  }

  return {
    batchId,
    capturedAtMs,
    readings,
    labels,
    ...(hasNote ? { note: record.note as string } : {})
  };
}
```

**Why is this normalization rather than validation alone?** It turns `-0` into `0`, turns `labels` into a sorted deduplicated set, and constructs a result object with fields in a deterministic order. It **does not** alter `readings` order because that is part of the contract.

**Intentional limitations:** this example handles plain in-memory objects and JSON objects at boundaries, not class instances, `Map`, `Set`, or cyclic graphs. For untrusted inputs that could carry side-effecting getters/Proxies, parse from bytes/JSON before validating or establish equivalent boundaries. `Object.keys` also cannot detect duplicate keys **in raw JSON text**, because the parser resolves them before constructing the object.

## 8. Encoding and Decoding a Versioned Wire Format

Wire schema V1 stores the domain fields plus `schemaVersion: 1`. Field order is explicitly fixed by the encoder; the decoder verifies version and size limits **before building business objects**.

```ts
function encodeBatch(input: MeasurementBatch): Uint8Array {
  const value = normalizeBatch(input);
  const wire = {
    schemaVersion: 1,
    batchId: value.batchId,
    capturedAtMs: value.capturedAtMs,
    readings: value.readings,
    labels: value.labels,
    ...(value.note === undefined ? {} : { note: value.note })
  };

  const bytes = new TextEncoder().encode(JSON.stringify(wire));
  if (bytes.byteLength > MAX_WIRE_BYTES) {
    throw new Error("Encoded batch exceeds wire size limit");
  }
  return bytes;
}

function decodeBatch(bytes: Uint8Array): MeasurementBatch {
  if (!(bytes instanceof Uint8Array) ||
      bytes.byteLength > MAX_WIRE_BYTES) {
    throw new Error("Invalid wire buffer or size");
  }

  // fatal: true catches invalid UTF-8 bytes.
  const text = new TextDecoder("utf-8", { fatal: true })
    .decode(bytes);
  const parsed: unknown = JSON.parse(text);
  const wire = asRecord(parsed, "wire");
  checkKeys(
    wire,
    ["schemaVersion", "batchId", "capturedAtMs", "readings", "labels"],
    ["note"],
    "wire"
  );
  if (wire.schemaVersion !== 1) {
    throw new Error("Unsupported schemaVersion");
  }

  // Do not leak schemaVersion into domain DTO.
  return normalizeBatch({
    batchId: wire.batchId,
    capturedAtMs: wire.capturedAtMs,
    readings: wire.readings,
    labels: wire.labels,
    ...(own(wire, "note") ? { note: wire.note } : {})
  });
}
```

Key properties:

- The wire payload carries an **explicit version**, avoiding decoding a newer schema as V1.
- The decoder rejects **invalid UTF-8, invalid JSON syntax, extra fields, missing fields, wrong types, non-finite numbers, unsafe integer timestamps, and invalid labels/readings**.
- The encoder builds a fresh object with selected fields, never placing DOM references, callbacks, or arbitrary business objects onto the wire.
- Both encoder and decoder apply the **same normalization**, while the decoder additionally enforces version and byte bounds.
- Output `MeasurementBatch` omits `schemaVersion`; wire details remain inside the adapter instead of leaking into business logic.

**This example's unknown-field policy is rejection.** A protocol requiring forward compatibility can choose to ignore or preserve unknown fields; doing so requires updating the decoder, defining a matching equivalence relation, and testing round-trips on extensions. No single policy fits every product.

## 9. Verifying Round-Trips Against Exact Normalization

Use a comparison **matching the normalized domain DTO**, not `===` on objects.

```ts
import assert from "node:assert/strict";

const original: MeasurementBatch = {
  batchId: "batch-007",
  capturedAtMs: 1_760_000_000_123,
  readings: [
    { sensorId: "thermo-A", value: -0, quality: "ok" },
    { sensorId: "thermo-B", value: 24.75, quality: "warn" }
  ],
  labels: ["production", "calibrated", "production"],
  note: "shift-2"
};

const bytes = encodeBatch(original);
const restored = decodeBatch(bytes);
const expected = normalizeBatch(original);

assert.deepStrictEqual(restored, expected);
assert.equal(Object.is(restored.readings[0].value, -0), false);
assert.deepStrictEqual(restored.labels, ["calibrated", "production"]);
assert.equal(restored.batchId, original.batchId);
assert.equal(restored.capturedAtMs, original.capturedAtMs);

// Encoder is deterministic over its own normalized data.
const bytesAgain = encodeBatch(restored);
assert.deepStrictEqual(bytesAgain, bytes);

// Same in-memory reference is not required.
assert.notStrictEqual(restored, original);
assert.notStrictEqual(restored.readings, original.readings);
```

**Invariants verified:**

1. `decode(encode(x))` equals `normalizeBatch(x)` structurally and by value.
2. `-0` was intentionally normalized; do not call this “unexpected data loss.”
3. Labels are sorted and deduplicated; reading order is preserved.
4. `encode(decode(encode(x)))` emits identical bytes to `encode(x)` within the **scope of this canonical encoder**.
5. Content restoration does not require reusing object references.

### Do Not Use `JSON.stringify` as a General Deep Equality Check

Comparing `JSON.stringify(a) === JSON.stringify(b)` is not a reliable general strategy: key order can vary, `undefined` disappears, `NaN` turns into `null`, and cyclic objects throw. **Only** on tightly normalized domain DTOs with fixed key order and constrained value domains can canonical serialization serve as a secondary check.

## 10. Verifying the Decoder Rejects Invalid Inputs

Happy-path tests are insufficient. For external inputs, prove that **decoding never turns an out-of-contract payload into a seemingly valid business object**.

This test snippet reuses `assert` imported in Section 9.

```ts
function wireBytes(input: unknown): Uint8Array {
  return new TextEncoder().encode(JSON.stringify(input));
}

const minimalWire = {
  schemaVersion: 1,
  batchId: "batch-A",
  capturedAtMs: 1_760_000_000_123,
  readings: [{ sensorId: "s-1", value: 5, quality: "ok" }],
  labels: ["stable"]
};

const invalidWires: unknown[] = [
  { ...minimalWire, schemaVersion: 2 },
  { ...minimalWire, capturedAtMs: 2 ** 53 },
  { ...minimalWire, readings: [{ sensorId: "s-1",
      value: null, quality: "ok" }] },
  { ...minimalWire, readings: [{ sensorId: "s-1",
      value: 5, quality: "invalid" }] },
  { ...minimalWire, labels: [null] },
  { ...minimalWire, unknownField: true },
  { ...minimalWire, note: null },
  { ...minimalWire, readings: [
      { sensorId: "s-1", value: 1, quality: "ok" },
      { sensorId: "s-1", value: 2, quality: "warn" }
    ] }
];

for (const candidate of invalidWires) {
  assert.throws(() => decodeBatch(wireBytes(candidate)));
}

// Syntactically invalid text.
assert.throws(() => decodeBatch(
  new TextEncoder().encode("{unfinished")
));

// Invalid UTF-8 byte sequence.
assert.throws(() => decodeBatch(
  Uint8Array.from([0xC3, 0x28])
));
```

In the `value: null` test case, the deeper hazard is that **a buggy JSON encoder might have turned a non-finite number into `null`**. The decoder cannot tell whether the original value was `NaN` or `Infinity`, yet it can **reject `null` because it violates the contract**.

Beyond exceptions, production systems should emit **structured error types** (e.g., `INVALID_UTF8`, `UNSUPPORTED_VERSION`, `INVALID_FIELD`, `TOO_LARGE`), sanitized logging removing sensitive fields, and policy-driven error responses rather than dumping raw untrusted payloads into logs.

## 11. Arithmetic: When Are Values “Equal” Yet Inaccurate?

Numbers are a subtle source of round-trip bugs.

### 11.1. Safe Integers

JavaScript `number` uses IEEE-754 binary64. Its **safe integer range** is bounded:

\[
|\mathrm{integer}|\le 2^{53}-1.
\]

If one service uses 64-bit `long` and a TypeScript service reads directly into `number`, large IDs or timestamps lose precision.

```ts
const nearLimit = Number.MAX_SAFE_INTEGER; // 9007199254740991
console.log(Number.isSafeInteger(nearLimit)); // true
console.log(Number.isSafeInteger(nearLimit + 1)); // false

// Two distinct integers on the wire can parse to
// the exact same number beyond the exact-representation range.
```

**Strategy:** cap timestamps/IDs within safe integers, use decimal strings for large integers with canonical validation, or use formats/types supporting exact 64-bit values like `bigint` via dedicated adapters. Never run round-trips through the same buggy decoder and treat `deepEqual` passing as cross-language compatibility proof.

### 11.2. NaN, Infinity, and Negative Zero

```ts
console.log(JSON.stringify({ x: NaN })); // {"x":null}
console.log(JSON.stringify({ x: Infinity })); // {"x":null}
console.log(JSON.stringify({ x: -0 })); // {"x":0}
console.log(Object.is(-0, 0)); // false
console.log(-0 === 0); // true
```

If `-0` carries domain meaning (e.g., sign of a numeric result), our example normalization must **change**, and JSON codecs need a different storage rule. If `NaN` means “missing value,” use **an explicit tagged representation** or a dedicated status field rather than letting JSON silently coerce `NaN` to `null`.

### 11.3. `float32` Precision and Decimals

A binary serializer may use `float32`, rounding binary64 `number` values:

```ts
const before = 0.1;
const afterFloat32 = Math.fround(before);
console.log(before === afterFloat32); // false
```

When a wire format intentionally uses `float32`, the right invariant is:

\[
\operatorname{decode}(\operatorname{encode}_{f32}(x))
=\operatorname{f32}(x)
\]

rather than equality with the original binary64 value. For financial data needing exact decimals, prefer **integers in minor units** or explicitly specified decimal types instead of arbitrarily hiding money discrepancies behind an epsilon check.

**Arithmetic tolerances** must reflect business meaning. `Math.abs(a-b) <= epsilon` is safe only when both numbers are finite, and a fixed absolute epsilon rarely suits both tiny and huge magnitudes. Combine relative/absolute tolerances where appropriate, or compare bits/ULPs per numerical standard.

## 12. Time and Time Zones: Same Instant, Different Representation

Two timestamp strings can refer to the same instant:

```text
2026-12-13T01:00:00Z
2026-12-13T08:00:00+07:00
```

If the domain cares only about the **absolute instant**, both share the same epoch milliseconds. Yet if you must preserve the **original offset, time zone name, or local wall-clock time**, storing epoch milliseconds alone **drops contract-critical information**.

In `MeasurementBatch`, `capturedAtMs` is an integer UTC millisecond count, keeping round-trips independent of the host machine's time zone. Adapters format display times for the UI separately.

### Caveats When Using `Date`

```ts
const originalDate = new Date("2026-12-13T01:00:00.000Z");
const text = JSON.stringify({ at: originalDate });
const parsed: unknown = JSON.parse(text);

console.log(text);
// {"at":"2026-12-13T01:00:00.000Z"}
// parsed.at is a runtime string, not automatically a Date again.
```

If a protocol preserves `Date`, the decoder must validate the ISO string against the chosen standard and **actively convert it**. Never attach a blanket “reviver” that guesses date-like strings across the entire object, lest it accidentally transform ordinary text fields.

Some systems track nanosecond timestamps or timestamps beyond `number`'s safe range; specify precision and types upfront before encoding.

## 13. Unicode and String Canonicalization

Two visually identical strings can have different Unicode representations, such as “é”:

```ts
const composed = "\u00E9"; // Single code point.
const decomposed = "e\u0301"; // e + combining acute.

console.log(composed === decomposed); // false.
console.log(composed.normalize("NFC") ===
            decomposed.normalize("NFC")); // true.
```

**Decide at the field level:**

- Should business IDs be Unicode-normalized or left exact?
- Must user-entered text preserve every exact code point?
- Do strings used in hashes/signatures need a canonical rule?
- Are length limits in code units, code points, or UTF-8 bytes?
- Are control characters, unpaired surrogates, or unusually long strings permitted?

Never apply “trim + lowercase + normalize” blindly to every string by default. Doing so can corrupt passwords, case-sensitive identifiers, or valid text content.

In our example codec, valid IDs stay verbatim while labels sort deterministically. `TextEncoder` emits UTF-8, and `TextDecoder` with `fatal: true` rejects invalid UTF-8 bytes. Preserving verbatim Unicode **does not automatically normalize NFC**; if the domain requires NFC, put it inside `normalize` and test equivalence accordingly.

## 14. Optional Fields, Null, Defaults, and Collection Ordering

These three states are not equivalent by default:

```json
{"id":"a"}
```

```json
{"id":"a","note":null}
```

```json
{"id":"a","note":""}
```

In many protocols, absent means “not supplied,” `null` means “clear value,” and `""` means “supplied empty string.” If a decoder collapses all three into `undefined` without a policy, round-trips lose meaning.

**Specify explicitly:**

1. Which fields are required on the wire?
2. Which fields may be absent?
3. What default applies to an absent field, and does re-encoding materialize that default explicitly?
4. Does `null` differ from absent?
5. Which lists preserve order, and which represent sets or maps?
6. Are duplicate keys/elements accepted and normalized, or rejected?

For `readings`, swapping two elements breaks **equivalence**. For `labels`, order and multiplicity carry no meaning under our contract, so normalizing into a sorted deduplicated list works.

### Never Confuse Object Key Order with Domain List Order

JSON objects typically act as field maps; two objects with different key orderings can carry identical meaning. However, `readings` is an ordered array; reordering array items alters the data. Sorting every array “just to make deep-equality tests easier” **hides real ordering bugs**.

## 15. Binary Formats: Byte Order, Offsets, and Precision

With binary formats, round-trips also involve **endianness, width, alignment, and offsets**. A TypeScript example using `DataView`: an unsigned 16-bit sensor ID and a float32 value, both big-endian.

```text
Binary record = 6 bytes

Offset 0..1 : sensorCode uint16, big-endian
Offset 2..5 : value float32, big-endian

sensorCode=0x0102, value=1.0
Golden bytes: 01 02 3F 80 00 00
```

```ts
function encodeBinaryReading(
  sensorCode: number,
  value: number
): Uint8Array {
  if (!Number.isInteger(sensorCode) ||
      sensorCode < 0 || sensorCode > 0xffff ||
      !Number.isFinite(value) ||
      !Number.isFinite(Math.fround(value))) {
    throw new Error("Invalid binary reading");
  }
  const bytes = new Uint8Array(6);
  const view = new DataView(bytes.buffer);
  view.setUint16(0, sensorCode, false); // false = big-endian.
  view.setFloat32(2, value, false);
  return bytes;
}

function decodeBinaryReading(bytes: Uint8Array): {
  sensorCode: number;
  value: number;
} {
  if (!(bytes instanceof Uint8Array) || bytes.byteLength !== 6) {
    throw new Error("Expected exactly 6 bytes");
  }
  const view = new DataView(
    bytes.buffer, bytes.byteOffset, bytes.byteLength
  );
  const sensorCode = view.getUint16(0, false);
  const value = view.getFloat32(2, false);
  if (!Number.isFinite(value)) {
    throw new Error("Invalid floating-point wire value");
  }
  return { sensorCode, value };
}

const golden = encodeBinaryReading(0x0102, 1.0);
console.log(Array.from(golden));
// [1, 2, 63, 128, 0, 0]

const back = decodeBinaryReading(golden);
console.log(back); // { sensorCode: 258, value: 1 }
```

For `float32`, the exact condition is `decoded.value === Math.fround(value)`, not necessarily equality with the original binary64 `value`. `DataView` takes `littleEndian=false` so the protocol stays CPU-independent. The decoder passes `byteOffset` and `byteLength` to avoid misreading when `bytes` is a `subarray` of a larger buffer.

**Mandatory tests:** positive/negative values, `-0` if sign matters, boundary float32 values, NaN/Infinity per policy, boundary IDs 0/65535, wrong lengths, and **golden bytes computed independently from the spec**.

## 16. Normalization Does Not Authorize Arbitrary Data Loss

A round-trip can still be valid when dropping details **explicitly excluded by the contract**. For instance, a service emits measurements rounded to three decimal places, or emits a public view omitting secret fields.

Name the projection:

\[
\pi(x)=\text{portion of data permitted on the wire}.
\]

Then the right invariant is:

\[
\operatorname{decode}(\operatorname{encode}(x))
\approx N(\pi(x)).
\]

Never pretend a round-trip preserves every source field when the encoder intentionally omits some.

### Public Projection Example

```ts
type InternalAccount = Readonly<{
  id: string;
  displayName: string;
  internalRiskScore: number;
  secretToken: string;
}>;

type PublicAccount = Readonly<{
  id: string;
  displayName: string;
}>;

function toPublic(source: InternalAccount): PublicAccount {
  return {
    id: source.id,
    displayName: source.displayName
  };
}
```

When serializing `PublicAccount`, tests should prove `id/displayName` survive intact and **`internalRiskScore/secretToken` are never emitted**. Comparing against the full `InternalAccount` contradicts the contract.

**Security tie-in:** never use “round-trip equivalence” as an excuse to serialize sensitive fields accidentally. Output schemas should be **allowlists**. A default serializer scanning all properties on a business object risks leaking data whenever internal models add new fields.

## 17. Version Compatibility: Migration and Intentional Differences

As schemas evolve, each version can carry a different set of fields:

```text
V1: { id, amountMinorUnits }
V2: { id, amountMinorUnits, currency }
V3: { id, amountMinorUnits, currency, category }
```

Questions to decide:

- Can the V2 decoder read V1?
- When V1 lacks `currency`, what default does migration assign, and is it business-valid?
- Does the V1 decoder reject V2 or ignore new fields?
- If V2 → V1 drops `currency`, can that count as round-trip equivalence?
- Are unknown fields preserved for forwarding, or dropped after decode/re-encode?

Illustrative migration:

```ts
type WireV1 = Readonly<{
  version: 1;
  id: string;
  amountMinorUnits: number;
}>;
type WireV2 = Readonly<{
  version: 2;
  id: string;
  amountMinorUnits: number;
  currency: "VND" | "USD";
}>;

function upgradeV1(
  old: WireV1,
  defaultCurrency: "VND" | "USD"
): WireV2 {
  return {
    version: 2,
    id: old.id,
    amountMinorUnits: old.amountMinorUnits,
    currency: defaultCurrency
  };
}
```

**Warning:** default currency here **must not be guessed**. If V1 stored multiple currencies, you cannot infer the right currency from an amount alone. In that case, migration needs external context, an unknown state, or rejection. The snippet above is valid only when V1's contract genuinely justifies that default.

### Compatibility Matrix

| Encoder | Decoder | Expectation |
|---|---|---|
| V1 | V1 | Exact V1 round-trip |
| V2 | V2 | Exact V2 round-trip |
| V1 | V2 | Succeeds **if** a valid migration exists |
| V2 | V1 | Rejects or projects down to V1 per policy |
| V2 with extension | Older V2 decoder | Drops/preserves extension per spec, never guesses |

Never write tests like “encode V1 → decode V2 → encode V2 → compare bytes with V1.” Different schema versions can legitimately have different encodings. Compare **migrated values** and verify only contract-permitted additions or removals.

## 18. Object Graphs, Identity, and Cycles

Not all data is a pure DTO tree. Consider a graph:

```ts
const shared = { id: "node-1" };
const graph = { left: shared, right: shared };

console.log(graph.left === graph.right); // true.
const restoredGraph = JSON.parse(JSON.stringify(graph));
console.log(restoredGraph.left === restoredGraph.right); // false.
```

By value, both branches match; by **identity**, they split apart. If algorithms rely on both edges referencing the exact same node, that is a round-trip bug.

A true graph codec can encode:

```json
{
  "nodes": [
    {"id": "node-1", "value": 100}
  ],
  "edges": [
    {"from": "root-left", "to": "node-1"},
    {"from": "root-right", "to": "node-1"}
  ]
}
```

The decoder instantiates each node once and wires edges by ID. Tests should check not only node values, but also **whether identical IDs resolve to the same instance/vertex** when required by contract.

In ECS, **generation-tagged entity handles** are usually valid only within one specific world/runtime. Serializing raw index/generation pairs and loading them into another world can point to the wrong entity. Use persistent IDs and boundary mapping tables; round-tripping identical index numbers **does not guarantee logical identity was preserved**.

## 19. Golden Vectors and Cross-Language Testing

Round-tripping through the **same encoder and decoder** hides symmetric bugs. For example, both sides may use the wrong endianness, skip the same field, or share the wrong scale (milliseconds vs. microseconds). Values return unchanged while external systems misread them.

A **golden vector** is a pair:

```text
Meaningful domain input defined independently
       ↕
Exact wire bytes calculated from the spec
```

For `encodeBinaryReading(0x0102,1.0)` in Section 15, the golden bytes are `01 02 3F 80 00 00`. Good tests verify **encode → bytes** and **bytes → decode** independently, rather than piping encoder output straight into the same module's decoder.

### Sources for Oracles

1. **Formal byte specification:** bit widths, endianness, headers, padding, checksums.
2. **Independent implementations:** one decoder in Java, one in TypeScript or another language.
3. **Versioned test fixtures:** checked-in valid/invalid payloads paired with expected golden bytes.
4. **Cross-version compatibility suites:** encoders/decoders across different releases.
5. **Business domain oracles:** invariants on counts, IDs, sums, or cross-field relations.

For versioned source data, tag golden fixtures with **schema version** and migration rules. When changing canonicalization, document clearly whether the wire contract changed or an internal bug was fixed.

## 20. Property-Based Testing: Testing Laws, Not Just a Few Examples

Hand-written tests easily overlook **empty arrays, Unicode IDs, boundary values, absent notes, label permutations, negative zero, and huge batches**.

Property-based testing generates diverse valid inputs and verifies the same laws:

\[
P(E(x)) = N(x)
\]

and for canonical encoders:

\[
E(P(E(x))) = E(x).
\]

### 20.1. Deterministic Seeded Generator Without External Libraries

This TypeScript snippet tests hundreds of **reproducible** random batches. The simple PRNG is for tests only, never security.

```ts
import assert from "node:assert/strict";

let seed = 0x12345678;
function nextUint32(): number {
  seed ^= seed << 13;
  seed ^= seed >>> 17;
  seed ^= seed << 5;
  return seed >>> 0;
}

for (let trial = 0; trial < 500; trial++) {
  const n = nextUint32() % 30;
  const readings: Reading[] = [];
  for (let i = 0; i < n; i++) {
    const selector = nextUint32() % 8;
    const value = selector === 0
      ? -0
      : (nextUint32() % 100_000) / 1000;
    readings.push({
      sensorId: "s-" + i,
      value,
      quality: nextUint32() % 2 === 0 ? "ok" : "warn"
    });
  }

  const input: MeasurementBatch = {
    batchId: "batch-" + trial,
    capturedAtMs: nextUint32() * 1000,
    readings,
    labels: trial % 2 === 0
      ? ["beta", "alpha", "alpha"]
      : [],
    ...(trial % 3 === 0 ? { note: "note" + trial } : {})
  };

  const wire = encodeBatch(input);
  const decoded = decodeBatch(wire);

  assert.deepStrictEqual(decoded, normalizeBatch(input));
  assert.deepStrictEqual(encodeBatch(decoded), wire);
}
```

**Limitations:** 500 generated cases here do not cover the full domain; values lean positive, skipping Unicode and oversized numbers. Real property-based testing libraries cover boundary generation better, **shrink** failing inputs to minimal counterexamples, and print CI seeds. Regardless of library, keep the oracle accurate—never generate invalid inputs and expect round-trip success by accident.

### 20.2. Metamorphic Testing

When exact outputs are hard to specify for every input, test transformations **guaranteed by the contract to preserve or alter meaning**:

- Permuting `labels` → normalized decoded value stays identical.
- Adding a duplicate label → canonical value stays identical.
- Replacing `-0` with `+0` in readings → canonical output stays identical.
- Permuting `readings` → output **must change**, because the list is ordered.
- Changing `schemaVersion` to an unsupported number → decoder must reject.
- Truncating wire JSON before closing brace → decoder must reject instead of returning a partial batch.

**Metamorphic tests do not replace golden vectors.** They verify specified input–output relations, catching logic flaws fixed examples miss.

## 21. Fuzzing, Malformed Inputs, and Resource Limits

Valid-data round-trips test only **half** of a decoder's job. Parsers accepting external data must tolerate garbage or malicious input under policy.

A strategy:

1. Generate random bytes within a fixed size budget.
2. Invoke the decoder inside a test harness with timeouts and resource budgets.
3. Result must be **either** a fully validated object **or** a handled error; never half-valid state.
4. On successful decode, re-encode and verify canonical laws.
5. Verify the parser never allocates unboundedly or breaches limits from a forged length/field.

### Cases Worth Fuzzing Deliberately

| Input Class | Bug It Exposes |
|---|---|
| Invalid or truncated UTF-8 | Decoder inserts replacement chars while app thinks data is valid |
| Deeply nested JSON, huge arrays | CPU/RAM exhaustion or stack overflow |
| Wrong-typed fields, extra fields | Loose parsing letting bad data into domain |
| Duplicate JSON keys | Different parsers picking conflicting values |
| `1e999` in JSON | `JSON.parse` yields `Infinity` and must fail validation |
| Negative/huge binary length | Overflow, over-allocation, out-of-bounds reads |
| Truncated payload | Partial data accepted as a complete record |
| Unsupported enum | Silent mapping to dangerous default |
| Unsupported version code | Decoding under wrong byte layout |
| Unusual strings | Normalization, encoding, or byte-limit bugs |

In our TypeScript example, `MAX_WIRE_BYTES` curbs oversized inputs and the validator inspects a shallow known schema. It is **not a complete anti-DoS defense**: under concurrent requests, also cap concurrency, execution time, aggregate bytes, ingress rate, and retained memory. Binary headers with length prefixes must validate bounds **before allocating payloads**.

**Duplicate JSON keys:** standard `JSON.parse` returns an object after resolving duplicate keys; our validator never sees raw text to catch them. If protocols forbid duplicate keys for signatures or security, use a token-level parser/validator enforcing that policy.

## 22. Ownership: Restored Data Is Not Automatically an Immutable Snapshot

Serialization normally creates a **value copy**, yet never assume every decoding method produces independent data.

| Representation | Caveat |
|---|---|
| `JSON.parse` | Creates fresh objects/arrays, still mutable unless writes are controlled |
| `Uint8Array.subarray` | View sharing backing buffer, **no copy** |
| `DataView` | Can share the input's backing `ArrayBuffer` |
| `ByteBuffer.slice()` in Java | View with independent cursor yet shared bytes |
| Zero-copy binary decoder returning views | Producer must not reuse memory while consumer holds views |
| Buffer pools | Old view can point to bytes overwritten by a new request |

Example:

```ts
const backing = Uint8Array.from([10, 20, 30, 40]);
const view = backing.subarray(1, 3);
backing[1] = 99;
console.log(view[0]); // 99: not a snapshot.

const independent = backing.slice(1, 3);
backing[1] = 77;
console.log(independent[0]); // 99: independent copy.
```

If a binary decoder returns a `DataView` directly over a socket/pool frame, round-trip tests should test **consumers holding views while producers write the next batch** to catch lifetime bugs. When copying, measure copy cost; when zero-copy, enforce **clear leases/ownership, versioning, and release points**.

In ECS, serializing components by physical index yields **unstable** snapshots whenever archetypes/chunks compact. To preserve entity–component associations across round-trips, use domain/persistent IDs and schemas rather than treating dense indexes as durable identity.

## 23. Benchmarking Performance Without Sacrificing Correctness

Serialization cost is not merely `JSON.stringify` duration; measure the **full task path**:

\[
T_{\mathrm{total}}=
T_{\mathrm{validate}}+
T_{\mathrm{normalize}}+
T_{\mathrm{encode}}+
T_{\mathrm{transfer/store}}+
T_{\mathrm{decode}}+
T_{\mathrm{restore}}.
\]

Never compare an unvalidated encode path against a fully size-checked codec and call the first “better.” Both paths must preserve equivalent correctness and responsibilities, or explicitly state omissions.

| Axis | Variants to Test |
|---|---|
| Batch size | 0, 10, 1,000, 10,000 readings |
| Content | Few/many labels, absent/present notes, Unicode IDs |
| Formats | JSON, binary, suitable schema-driven formats |
| Normalization | Label dedup/sort, floats, timestamps |
| Memory | Payload copy, zero-copy view, buffer pools |
| Errors | Truncated/invalid input, oversized payloads |
| Concurrency | Single worker, concurrent batches, backpressure |
| Performance | Throughput, p50/p95/p99, allocations, GC, peak memory |
| Correctness | Golden vectors, semantic equivalence, schema/version |

### A Small Node.js Benchmark Scaffold

This is only a measurement harness **over valid inputs**, containing no pre-measured numbers:

```ts
import { performance } from "node:perf_hooks";
import assert from "node:assert/strict";

function median(values: number[]): number {
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2
    ? sorted[middle]
    : (sorted[middle - 1] + sorted[middle]) / 2;
}

function timeRoundTrips(
  batch: MeasurementBatch,
  repetitions = 100
) {
  if (!Number.isSafeInteger(repetitions) || repetitions <= 0) {
    throw new Error("repetitions must be a positive integer");
  }
  const expected = normalizeBatch(batch);
  const durations: number[] = [];
  let totalEncodedBytes = 0;

  // Warm-up, excluded from primary timings.
  for (let i = 0; i < 20; i++) {
    decodeBatch(encodeBatch(batch));
  }

  for (let i = 0; i < repetitions; i++) {
    const begin = performance.now();
    const wire = encodeBatch(batch);
    const restored = decodeBatch(wire);
    durations.push(performance.now() - begin);
    totalEncodedBytes += wire.byteLength;
    assert.deepStrictEqual(restored, expected);
  }
  return {
    medianMs: median(durations),
    totalEncodedBytes
  };
}
```

This scaffold times encode + decode + verification in the same loop (assertions sit outside the timed interval yet still affect GC/JIT across iterations). Reliable conclusions require independent runs accounting for warm-up, GC, CPU throttling, and dedicated benchmark harnesses. When comparing formats/implementations, **alternate run order, verify outputs with an independent oracle, and report memory cost too**.

**DOD rule:** never replace readable domain objects with optimized SoA/binary buffers just to save a few cold-path serializations. When serialization genuinely sits on a hot path, keep codecs/adapters at boundaries, optimize layouts and batching where measurements warrant, and keep running the full equivalence test suite.

## 24. Common Mistakes

**“`JSON.parse(JSON.stringify(x)) === x` must hold.”** False for objects due to distinct references; require contract-based equivalence instead.

**“Passing round-trip proves the wire format is standard.”** Insufficient. Encoder and decoder can share the exact same bug; use golden bytes and independent implementations.

**“Two JSON documents with different whitespace are non-equivalent.”** False when contracts judge values rather than bytes.

**“Two arrays with the same elements are always equivalent.”** False when array order carries business meaning.

**“We can sort every field to make deep-equality testing easier.”** No. Doing so masks real ordering bugs.

**“JSON preserves NaN/Infinity and Date.”** Not by default. Validate or define explicit wire representations.

**“TypeScript types guarantee valid JSON inputs.”** No. Parse as `unknown` and validate at runtime.

**“Every integer `number` is exact.”** False outside safe integers; cross-language `int64` needs special care.

**“Negative zero equals positive zero everywhere.”** No. `===` and `Object.is` differ; the contract must choose.

**“Defaults always make schema evolution safe.”** No. Wrongly guessed defaults alter currency, units, or status meanings.

**“Unknown fields can be ignored without mentioning them in the contract.”** No. Re-encoding can drop extensions; forward-compatibility policies must be explicit.

**“Encode/decode restores the same entity ID in ECS.”** Not automatically. Runtime handles/offsets have their own lifetimes; use persistent IDs and mapping tables.

**“Zero-copy means decoded data is immutable.”** No. Views sharing backing memory can mutate; manage ownership and lifetimes.

**“Happy-path tests work, so skip invalid-input tests.”** No. Decoders must withstand malformed/truncated data, wrong versions, byte caps, and hostile inputs.

**“A generous epsilon makes all floats equivalent.”** That hides data loss; tolerances must come from business requirements.

**“Fastest serialization means skipping validation.”** Two approaches with different safety contracts cannot be compared as fair benchmarks.

## 25. Applied Exercises and Scenarios

### Scenario A — Unordered Labels

One service sends `labels = ["priority","verified"]`, while another restores `["verified","priority"]`. Deep-equality tests fail. Is the decoder broken?

> **Hint:** If labels are a set per contract, both are equivalent; normalize order and deduplicate at boundaries. If labels are a priority-ordered list, swapping elements is a bug.

### Scenario B — NaN Turns into Null

A system receives a `NaN` reading, stringifies to JSON, and parses it back as `null`. Round-trip checks fail. How to fix?

> **Hint:** Pick a policy: reject `NaN` upfront like the sample codec, or represent missing readings via an explicit status/tag. Never implicitly treat `null` as `NaN` across arbitrary fields.

### Scenario C — Java Service Sends 64-Bit Integers

A large `long` ID goes out over JSON and is received as TypeScript `number`. Nearby IDs collide. How do you preserve clean round-trips?

> **Hint:** Use decimal strings with parsers/validators and `bigint` when needed, or a binary schema supporting int64; test golden vectors at boundaries rather than self-testing with a single library.

### Scenario D — Incompatible Byte Order

Internal encoder and decoder both use little-endian, whereas the protocol mandates big-endian. All internal round-trips pass. Which tests are missing?

> **Hint:** Compare against independently computed golden bytes—for example `0x0102` must appear as `01 02` on big-endian wire—and decode bytes produced by an independent implementation.

### Scenario E — Schema Change V1 → V2

V2 adds `currency`, yet V1 data lacks currency info. The team plans to default everything historical to `"USD"` so tests pass. Is that sound?

> **Hint:** Assign a default only if justified by the V1 contract. If unknowable, enrich from external context, mark unknown, or reject migration; passing tests never justifies fabricating data.

### Scenario F — Mutated Record Order

A serializer sorts `readings` by `sensorId` for prettier JSON, yet downstream depends on capture order. Set-comparison tests still pass. How should tests be fixed?

> **Hint:** `readings` is an ordered list and must be compared in exact sequence. Never normalize away ordering when the contract requires preserving order.

### Scenario G — Zero-Copy View Overwritten

A binary decoder returns a `Uint8Array.subarray` into a network buffer. The producer reuses the buffer immediately while the consumer processes asynchronously. Restored values shift unexpectedly. Why?

> **Hint:** `subarray` shares the backing buffer. Copy a snapshot or transfer ownership/lease to the consumer until done; test view lifetimes, not only immediate post-decode values.

### Scenario H — ECS Save/Load

A save file writes `entityIndex=12, generation=3`. After loading into a fresh world, slot 12 generation 3 belongs to a different entity. Round-tripping both integers succeeded. What went wrong?

> **Hint:** Both numbers survived structurally, yet **logical identity was lost**. Serialize persistent IDs and restore mappings to fresh runtime handles; test entity–component relations after loading.

### Scenario I — Content Signatures and Unicode

Two visually identical strings use NFC on one side and decomposed Unicode on the other. Byte hashes/signatures differ. How do you resolve it?

> **Hint:** Define Unicode canonicalization, UTF-8 encoding, and field order **before signing**; never alter secrets or IDs if the schema forbids it. When formal standards are needed, adopt an established canonical serialization standard.

### Scenario J — Malicious Parser Inputs

A frame carries a gigantic length causing the service to allocate gigabytes before receiving the packet. Valid-input round-trips always pass. Which tests are missing?

> **Hint:** Fuzz/malformed tests, pre-allocation length limits, memory and concurrency budgets, partial-frame handling, timeouts, and safe rejection policies.

## 26. DOP Round-Trip Verification Checklist

1. **Define the valid domain** of data, explicitly excluding values unsupported by the format.
2. **Pick the equivalence level:** byte, structural, semantic, or graph identity.
3. **Write the invariant:** `decode(encode(x)) ≈ normalize(x)` or permitted projection.
4. **Separate bidirectional tests:** value → wire → value and wire → value → canonical wire.
5. **Define explicit schema/versioning:** required fields, optionals, defaults, enums, extensions.
6. **Specify ordering rules:** lists, sets, maps, and field ordering in canonical form.
7. **Specify numeric rules:** safe integers, float32/64, NaN/Infinity, `-0`, decimals, tolerances.
8. **Specify time rules:** time zones, epoch units, precision, calendar-date fields.
9. **Specify string rules:** UTF-8, Unicode normalization, char/byte limits, ID case sensitivity.
10. **Validate at boundaries:** parse `unknown`, validate at runtime, enforce resource limits.
11. **Prevent silent data loss:** any dropped field must be a documented projection or justified migration.
12. **Preserve the right identity type:** value DTOs differ from graph references, ECS handles, and persistent IDs.
13. **Create independent golden vectors:** verify endianness, layout, bytes, and format versions.
14. **Run broad round-trip suites:** varied sizes, boundary values, and normalized inputs.
15. **Run metamorphic tests:** semantics-preserving transforms and semantics-changing transforms.
16. **Run negative/fuzz tests:** malformed, truncated, oversized, wrong versions, duplicate fields.
17. **Run compatibility matrices:** supported encoder/decoder version combinations.
18. **Test lifetimes:** buffer views, snapshots, pool reuse, async handling.
19. **Test security:** never emit secret fields, never accept invalid inputs.
20. **Record and classify errors:** handle cleanly without swallowing exceptions into fake defaults.
21. **Benchmark under identical contracts:** include normalize, validate, copy, encode, decode, I/O.
22. **Choose the simplest solution that fits:** skip complex binary/canonicalization when a clear DTO and JSON suffice.

## Conclusion

**Verifying equivalence after an encode-decode round-trip** is far more than calling `decode(encode(x))` and comparing two variables. It demands an **explicit contract specifying what information must survive**, an appropriate equivalence relation, and independent testing strategies. Byte equality, structural equality, semantic equality, and identity do not substitute for one another; choosing the wrong check leads to false failures or—far worse—missed data loss.

In DOP, keep codecs separate from business models, validate `unknown` at boundaries, normalize intentionally, and express invariants as testable laws. In DOD, when data lives in SoA, ECS chunks, or binary batches, preserve types, ordering, precision, offsets, lifetimes, and identity across saves and loads; locality or zero-copy gains mean nothing if data is no longer accurate. **A trustworthy round-trip does not merely restore values that “look similar”: it proves critical invariants survive, permitted losses are explicit, and out-of-contract inputs fail safely.**

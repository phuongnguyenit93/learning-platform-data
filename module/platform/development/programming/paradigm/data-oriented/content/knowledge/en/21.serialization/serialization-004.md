# Representing Numbers, Text, Time, and Missing Values

In **DATA_ORIENTED_PROGRAMMING**, data is treated as an explicit contract between processing steps. Even when an object is well designed in memory, it can still lose meaning across JSON, CSV files, message queues, databases, or APIs. A large integer can be rounded; a timestamp can be mistaken for local time; two visually identical strings can hold different Unicode sequences; a field **not sent** can be confused with one explicitly sent as `null`.

**Serialization** transforms data from an in-program representation into a standardized transmission/storage format. **Deserialization** reads that representation, validates the contract, and restores meaningful values. The goal is not merely getting `JSON.stringify` and `JSON.parse` to run, but **preserving business-meaningful distinctions** across every boundary.

This lesson belongs to the **Serialization** chapter in the **DATA_ORIENTED_PROGRAMMING** module. We will construct a data contract for a sensor reading record, examine pitfalls around numbers, text, time, and missing-data states, and write a schema-validating TypeScript encoder/decoder. The final sections connect those contracts to columnar storage, batch processing, ECS, and SIMD: layout optimization is meaningful only once underlying values are interpreted accurately.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **logical values**, **in-program data types**, and **wire format representations**.
- Choose encodings for large integers, decimals, currency, and floating-point numbers without silent precision loss.
- Explain UTF-8, Unicode, normalization, and differences between **bytes**, **UTF-16 code units**, **Unicode code points**, and **user-perceived characters**.
- Distinguish **instants**, **calendar dates**, **local times**, **UTC offsets**, and **IANA time zones**, and recognize DST-related ambiguities.
- Distinguish **absent fields**, `null`, empty values, valid `0`/`false` values, and invalid data.
- Design versioned schemas, validate untrusted input, build symmetric encode/decode logic, and define schema-change compatibility policies.
- Write a TypeScript/Node.js example handling a sensor reading with string-encoded 64-bit integers, canonical UTC instants, and an optional note field.
- Connect serialization to creating batches, primitive columns, memory control, ownership, and data-processing performance.

## 2. Three Representation Layers Not to Conflate

Example device measurement:

```text
Logical value
  Measurement ID; value quantized to 1/1000 unit;
  observation instant; display label; possibly absent note.
             │
             ▼
TypeScript representation
  readingId: string
  measurementMilli: bigint
  observedAtEpochMs: number
  deviceLabel: string
  note?: string | null
             │ encode/validate
             ▼
Wire JSON version 1
  "readingId": "RD-001"
  "measurementMilli": "123456"
  "observedAt": "2025-06-15T10:20:30.123Z"
  "deviceLabel": "Cảm biến A"
  "note": null
```

In this example, `123456` is an **integer count of thousandths of a unit**, corresponding to `123.456` units under the defined rule. It is **not** a float meant to be sent as `123.456`. `observedAtEpochMs` is milliseconds since the Unix epoch, while `observedAt` on the wire is an exact formatted UTC string.

| Layer | Question | Responsibility |
| --- | --- | --- |
| **Logical value** | What price, duration, ID, timestamp, or text is this? | Measurement unit, valid domain, valid operations, `null` meaning |
| **In-program representation** | Use `bigint`, `number`, `Date`, object, or numeric array? | Computation, ownership, mutability, performance |
| **Wire/storage schema** | Which bytes/strings/fields ensure others understand accurately? | Format, ordering/keys, versioning, validation, compatibility |

**The three layers do not need identical shapes.** A system may ingest human-readable JSON, convert `measurementMilli` to 64-bit integers for batch processing, and emit a small summary JSON. Conversions must be **explicit and testable**, never relying on implicit runtime coercion.

## 3. What Does JSON Support and Not Support?

JSON has basic value types: **object, array, string, number, boolean, null**. It has no dedicated types for `BigInt`, `Date`, `undefined`, `NaN`, `Infinity`, `Map`, or byte buffers. Special in-program values are represented on the wire only after choosing explicit conventions.

| JavaScript Value | Typical `JSON.stringify` Output | Caveats to Watch |
| --- | --- | --- |
| `123` | `123` | JSON number does not self-declare “this is int64” |
| `9007199254740993n` | Throws `TypeError` without custom conversion rules | Needs string conversion or integer codec |
| `NaN`, `Infinity` in object | `null` | **Loses distinction** between non-finite data and null |
| `undefined` in object property | Property omitted | Not equivalent to sending `null` |
| `undefined` in array | `null` at that slot | Can alter element meaning |
| `new Date(...)` | ISO string via `toJSON` for valid Dates | Loses “timestamp type” meaning without schema |
| `Uint8Array` | Object of indexed keys under default JSON behavior | Not a portable binary byte format |
| `-0` | `0` | Negative sign on zero is not preserved |

Example:

```ts
console.log(JSON.stringify({ value: Number.NaN }));
// {"value":null}

console.log(JSON.stringify({ note: undefined }));
// {}

console.log(JSON.stringify({ note: null }));
// {"note":null}

console.log(JSON.stringify([undefined]));
// [null]

console.log(JSON.stringify({ value: -0 }));
// {"value":0}
```

Never conclude that two values yielding identical serialized output had identical meaning beforehand. For example, `NaN` turning into `null` can turn a **failed measurement** into **missing data**. Scientific pipelines should use a schema distinguishing faulty readings from genuine observations.

## 4. Integers and Precision Limits

In JavaScript, `number` uses 64-bit binary floating-point (IEEE 754 binary64). It can accurately represent all integers within **`[-(2^53 - 1), 2^53 - 1]`**, but cannot preserve every integer beyond that range.

```ts
console.log(Number.MAX_SAFE_INTEGER);
// 9007199254740991

console.log(
  JSON.parse('{"id":9007199254740993}').id
);
// 9007199254740992 in standard JavaScript: precision already lost.
```

If `id` is an identifier, rounding can cause **unintended ID collisions**. If it is integer money in minor units or a large counter, rounding introduces business errors.

### Representation Strategies

| Case | Wire Format to Consider | Rationale |
| --- | --- | --- |
| Small counts inside safe integer range | JSON number | Compact, convenient, check `Number.isSafeInteger` |
| 64-bit integers potentially exceeding 2^53 | Decimal string with strict grammar | No digit loss through JavaScript |
| Unsigned 64-bit integers | Decimal string bounded `0..2^64-1` | Distinguishes unsigned vs. signed domain |
| Exact decimals (prices, accounting rates) | Scaled integer or decimal string | Avoids binary float error when exactness required |
| Scientific measurements tolerating float error | JSON number + range/error contract | Compact; reject `NaN`/`Infinity` if unsupported |
| IDs with leading zeros, e.g., `"000123"` | JSON string | Preserves every identifier character |

For a signed 64-bit integer, a schema can specify string encoding:

```json
{"measurementMilli":"-9223372036854775808"}
```

Valid range: **`[-9223372036854775808, 9223372036854775807]`**. A parser must validate **characters, sign, leading zeros, and range** before converting to the target numeric type. Where `BigInt` is supported, use `BigInt(text)` **after validation**. Avoid sending large JSON numbers hoping the receiving parser will guess the original integer.

## 5. Decimals, Scale, and Rounding Rules

Arithmetic pitfalls do not happen only with large integers. Many decimal fractions lack finite binary representations:

```ts
console.log(0.1 + 0.2);
// 0.30000000000000004
```

This is a property of binary floating-point, not a bug in `JSON.stringify`. If business rules require exact **cents** or **milli-units**, choose:

- **Scaled integer:** `amountMinor = 12345` with `scale = 2` means `123.45` units. Scale can live in the schema rather than repeating in every record.
- **Decimal string:** `"123.45"` with explicit grammar, fractional digit count, and rounding rules.
- **Decimal/BigDecimal** in the receiving language for exact decimal math when needed.

In this lesson's sensor example, `measurementMilli: "123456"` means `123.456` units with a **fixed scale of 3**. Converting to a float for display is a UI step, never the source for sums requiring exact precision.

### Formatting Scaled Integers for Display

```ts
function formatMilli(value: bigint): string {
  const negative = value < 0n;
  const absolute = negative ? -value : value;
  const whole = absolute / 1000n;
  const fraction = (absolute % 1000n)
    .toString().padStart(3, "0");
  return (negative ? "-" : "") +
    whole.toString() + "." + fraction;
}

console.log(formatMilli(123456n));  // "123.456"
console.log(formatMilli(-5n));      // "-0.005"
```

When rounding is required, the contract must specify **at which step rounding occurs**, decimal places, tie-breaking direction (half-up, half-even, etc.), and whether rounding happens per line or after summing. Never pick `Math.round` on floats for exact accounting rules without proving bounds and error limits.

## 6. IDs and Identifiers Are Not Inherently Numbers

Some things look numeric yet are actually **identifier strings**:

```json
{
  "accountCode": "000045",
  "postalCode": "00701",
  "externalId": "9223372036854775807"
}
```

Converting `"000045"` to number `45` strips leading zeros. Converting a 64-bit ID to a JavaScript `number` can round it. Identifier strings also should not be added, compared numerically, or arbitrarily trimmed of spaces.

An ID contract must specify **allowed character set**, case sensitivity, length, leading-zero preservation, uniqueness, and comparison rules. For codes with non-ASCII characters, specify whether Unicode normalization occurs before comparison. Never arbitrarily `trim`, `lowercase`, or strip accents at the API boundary if doing so alters identity.

## 7. Text: UTF-8, Unicode, and Ways of Measuring Length

A Unicode string spans multiple representation layers:

| Concept | Meaning | Inspection Example |
| --- | --- | --- |
| **Byte** | Storage/transmission unit | One UTF-8 character can occupy 1–4 bytes |
| **UTF-16 code unit** | Unit counted by JavaScript `string.length` | An emoji outside BMP typically takes 2 code units |
| **Unicode code point** | Valid Unicode scalar value (excluding lone surrogates) | `Array.from(str)` iterates represented code points |
| **Grapheme cluster** | User-perceived “character” | Can span multiple code points, e.g., base + combining marks or ZWJ emoji |

Example:

```ts
const emoji = "😀";
console.log(emoji.length);             // 2 UTF-16 code units
console.log(Array.from(emoji).length); // 1 code point
console.log(new TextEncoder().encode(emoji).length); // 4 UTF-8 bytes
```

Do not use `string.length` to enforce “at most 100 user-visible characters” when complex Unicode is allowed. If business rules require grapheme limits for display, use a Unicode-compliant segmenter such as `Intl.Segmenter` where supported, mindful of Unicode table versions.

If limits exist to prevent oversized payloads, enforce **encoded UTF-8 byte count** or record size bounds, not merely code point count. A 100-code-point string can consume far more bytes than 100 ASCII characters.

## 8. Unicode Normalization and Visually Identical Strings

The same accented character can sometimes be represented as:

- A **precomposed** code point.
- A base code point plus a **combining mark**.

Two strings can look identical yet differ by byte or code-unit comparison:

```ts
const composed = "é";
const decomposed = "e\u0301";

console.log(composed === decomposed);             // false
console.log(composed.normalize("NFC") ===
            decomposed.normalize("NFC"));         // true
```

**NFC** is a Unicode normalization form often chosen when systems must unify canonically equivalent forms. However, not all strings should be normalized:

- For **display names**, an explicit NFC policy aids searching and matching.
- For **IDs, signing keys, hashes, tokens, or byte-exact documents**, normalizing automatically can alter identity or invalidate signatures. Follow the original contract.
- For multi-source input, decide whether to normalize on **ingress**, preserve originals, or reject non-canonical forms.

### Malformed UTF-16 Strings

JavaScript strings can hold a **lone surrogate** even though it is not a valid Unicode scalar value. Some encoding paths escape or replace it with a replacement character, breaking expected round-trips. For strict wire contracts, **reject non-well-formed strings** instead of silently patching data.

Additionally, display strings can contain control characters, newlines, invisible spaces, or confusable characters across scripts. JSON escaping validly encodes `"`, `\`, and control characters inside strings, yet **does not make strings safe** inside HTML, SQL, shells, or logs. Those contexts require their own escaping or parameterization rules.

## 9. Time: Instants, Offsets, Local Dates, and Time Zones

A field named `time` or `date` is too vague for a contract. At minimum distinguish:

| Value Kind | Wire Example | Meaning |
| --- | --- | --- |
| **Instant** | `2025-06-15T10:20:30.123Z` | A point on the UTC timeline |
| **Instant with offset** | `2025-06-15T17:20:30.123+07:00` | Same instant at offset +07:00 |
| **Local date** | `2025-06-15` | Calendar date, with no time-of-day or UTC offset |
| **Local time** | `08:30:00` | Wall-clock time of day, not yet an instant |
| **Local date-time** | `2025-06-15T08:30:00` | Wall-clock date and time, without time zone |
| **IANA time zone** | `Asia/Ho_Chi_Minh`, `Europe/Paris` | Region- and history-dependent offset rules |
| **Unix epoch** | `1749982830123` milliseconds | Count since epoch; unit must be stated |

Example:

```text
2025-06-15T10:20:30.123Z
2025-06-15T17:20:30.123+07:00
```

Both strings express **the same instant**. However, **an offset `+07:00` is not an IANA time zone name**. An IANA time zone can change offset rules over history and legal decrees; never infer a real time zone from an offset alone.

### Unix Time: Milliseconds Differ from Seconds

```ts
const epochMs = Date.parse("2025-06-15T10:20:30.123Z");
console.log(new Date(epochMs).toISOString());
// "2025-06-15T10:20:30.123Z"
```

In JavaScript, `Date` uses **milliseconds** since the Unix epoch; many other APIs use **seconds** or **nanoseconds**. Sending `timestamp: 1749982830` without stating units can cause a receiver to interpret it as milliseconds and land in a completely different year.

Use explicit names/formats such as `observedAtEpochMs`, `epochSeconds`, or ISO `observedAt` with a schema, rather than `time: 123456`.

## 10. DST, Ambiguous Local Times, and Invalid Time Data

In time zones observing **daylight saving time (DST)**, clock transitions can produce:

- **Nonexistent times (gaps):** clocks jump forward, e.g., from 01:59 straight to 03:00.
- **Repeated times (overlaps):** clocks fall back, so one local hour occurs twice with different offsets.

Thus `localDateTime + timeZone` does not always resolve to a **unique instant** without a policy for repeated or nonexistent times. Scheduling platforms must explicitly specify which offset to pick, whether to reject, or how to shift gap times.

| Use Case | Suitable Representation | Note |
| --- | --- | --- |
| Logging an event that occurred | UTC instant, ISO with `Z`, or unit-explicit epoch | Easy timeline ordering |
| User's birth date | Local date `YYYY-MM-DD` | Do not turn into UTC midnight without rules |
| 9 AM appointment in a city | Local date-time + IANA time zone | Must handle DST and regional rule changes |
| Daily recurring 8 AM schedule | Local time + time zone + schedule policy | Not equivalent to adding 24 hours to every instant |
| Elapsed duration | Unit-explicit duration | “1 calendar day” does not always equal “24 hours” across DST |

**Strings that look valid are not always valid dates**: February 30, month 13, `24:99`, invalid seconds, or missing time zones must be caught per schema. A parser may normalize certain inputs rather than reject; when canonical form is required, **parse and round-trip** back to canonical string form and compare strings.

This lesson's example adopts a simple contract: **UTC instant accurate to milliseconds**, formatted `YYYY-MM-DDTHH:mm:ss.sssZ`. An offset like `+07:00` may be a valid instant in another schema, yet is **non-canonical** under this contract.

## 11. Missing Data, `null`, and Empty Values

A data-reading API must distinguish at least four states:

| State | Example JSON for `note` | Possible Meaning |
| --- | --- | --- |
| **Missing** | `{}` | Sender omitted this field |
| **`null`** | `{"note":null}` | Sender explicitly stated no note or requested clearing via PATCH |
| **Present value** | `{"note":""}` | A note exists as an empty string, distinct from null if schema defines |
| **Wrong-typed value** | `{"note":42}` | **Invalid data**, must report an error |

Likewise, **`0`**, **`false`**, and **`""`** do not automatically mean missing:

```ts
const event = { count: 0, enabled: false, label: "" };

// WRONG for detecting missing:
if (!event.count) {
  // count = 0 enters this branch too.
}

// RIGHT for checking own property presence:
console.log(Object.hasOwn(event, "count"));   // true
console.log(Object.hasOwn(event, "enabled")); // true
```

### Why `undefined` Is Not a JSON Value

In TypeScript, `note?: string | null` allows the field to be absent. Yet a runtime object can still have an **own property** `note` set to `undefined`. `JSON.stringify` **drops** `undefined` object properties, collapsing two runtime states into one wire state.

A strict codec should either **accept that collapse per published contract**, or **reject `note: undefined` when the property exists** to prevent silent conversion. The full example below chooses to **reject**.

## 12. PATCH Differs from PUT and Newly Created Events

The meaning of missing and `null` also depends on **operation semantics**:

```json
{}
```

In **PATCH**, this may mean “leave all fields unchanged.”

```json
{"note":null}
```

In PATCH, this may mean “clear the current note.”

```json
{"note":""}
```

In PATCH, this may mean “set note to the empty string.”

Yet on a **newly created immutable event**, `null` may simply mean “there is no note” rather than a delete instruction. For **PUT**, many APIs treat the payload as full resource replacement, giving missing a different meaning than in PATCH. **There is no universal meaning for null**; the schema must define it per context.

An explicit type model for edit operations:

```ts
type NoteChange =
  | Readonly<{ kind: "unchanged" }>
  | Readonly<{ kind: "clear" }>
  | Readonly<{ kind: "set"; value: string }>;

function parseNotePatch(body: Record<string, unknown>): NoteChange {
  if (!Object.hasOwn(body, "note")) {
    return { kind: "unchanged" };
  }
  if (body.note === null) {
    return { kind: "clear" };
  }
  if (typeof body.note === "string") {
    return { kind: "set", value: body.note };
  }
  throw new TypeError("note in PATCH must be string or null");
}
```

A **tagged union** turns the three states into testable data instead of letting `if (note)` checks guess implicitly. If the API permits empty notes, `{kind:"set",value:""}` preserves the exact intent of setting an empty string.

## 13. Wire Contract for a Sensor Reading Record

We use a **version 1** sensor reading event:

```json
{
  "schemaVersion": 1,
  "readingId": "RD-001",
  "measurementMilli": "123456",
  "observedAt": "2025-06-15T10:20:30.123Z",
  "deviceLabel": "Cảm biến A",
  "note": null
}
```

| Field | Required? | Wire Type and Bounds | Meaning |
| --- | --- | --- | --- |
| `schemaVersion` | Yes | JSON number, **exact `1`** | Selects decoding rules |
| `readingId` | Yes | String, 1–32 chars `A-Z0-9-` | Identity, **not normalized** |
| `measurementMilli` | Yes | Canonical decimal signed 64-bit integer string | Value in **1/1000 units** |
| `observedAt` | Yes | UTC ISO format `YYYY-MM-DDTHH:mm:ss.sssZ` | Millisecond-exact instant |
| `deviceLabel` | Yes | Valid Unicode string, NFC, non-blank, max 80 code points & 256 UTF-8 bytes | Display label |
| `note` | No | Absent, `null`, or NFC string max 200 code points & 800 bytes | Note that may not have been provided |

**Additional rules:** text strings reject C0 control characters and DEL; an empty note `""` still counts as a provided value. Unknown fields are disallowed in this illustrative version. Input is limited to **2,048 UTF-8 bytes** per JSON event once a logical record has been framed.

This is an **example contract**, not a universal industry standard. Production systems must also specify ID namespaces, exact sensor measurement units, access control, retention, duplicate-ID handling, and cross-service versioning.

## 14. TypeScript/Node.js: Schema-Validating Codec

The following example targets **Node.js 20+ with TypeScript** and runs in a configured TypeScript project. Encoding and decoding are pure-boundary functions: the codec does not read files, call databases, or emit messages. Orchestration code handles I/O, size limits, and error policies.

### 14.1. In-Memory Types and Baseline Rules

```ts
type Reading = Readonly<{
  readingId: string;
  measurementMilli: bigint;
  observedAtEpochMs: number;
  deviceLabel: string;
  note?: string | null;
}>;

const MIN_I64 = -(1n << 63n);
const MAX_I64 = (1n << 63n) - 1n;
const MAX_JSON_BYTES = 2048;
const READING_ID = /^[A-Z0-9-]{1,32}$/;
const CANONICAL_INT = /^(0|-?[1-9][0-9]*)$/;
const UTC_MS =
  /^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z$/;

const FIELDS = new Set([
  "schemaVersion", "readingId", "measurementMilli",
  "observedAt", "deviceLabel", "note",
]);

function hasOwn(o: object, key: string): boolean {
  return Object.prototype.hasOwnProperty.call(o, key);
}

function checkId(input: unknown): string {
  if (typeof input !== "string" || !READING_ID.test(input)) {
    throw new TypeError("readingId must be A-Z0-9- of length 1..32");
  }
  return input;
}

function checkMilli(value: unknown): bigint {
  if (typeof value !== "bigint" ||
      value < MIN_I64 || value > MAX_I64) {
    throw new RangeError("measurementMilli outside signed int64");
  }
  return value;
}

function parseMilli(text: unknown): bigint {
  if (typeof text !== "string" ||
      text.length > 20 || !CANONICAL_INT.test(text)) {
    throw new TypeError("measurementMilli is non-canonical");
  }
  return checkMilli(BigInt(text));
}
```

Here `0` is the sole representation of zero. `-0`, `+1`, `01`, `1.0`, whitespace, or thousands separators are rejected; otherwise the same logical value would have multiple wire strings. Canonical form aids comparison, testing, and format-consistent systems.

### 14.2. Text and Timestamp Validation

```ts
function normalizeText(
  input: unknown,
  field: "deviceLabel" | "note"
): string {
  if (typeof input !== "string") {
    throw new TypeError(field + " must be a string");
  }

  // for...of iterates code points; lone surrogates still appear
  // in 0xD800..0xDFFF and must be rejected.
  for (const part of input) {
    const code = part.codePointAt(0);
    if (code === undefined ||
        (code >= 0xD800 && code <= 0xDFFF)) {
      throw new TypeError(field + " contains lone surrogate");
    }
  }

  const text = input.normalize("NFC");
  const maxPoints = field === "deviceLabel" ? 80 : 200;
  const maxBytes = field === "deviceLabel" ? 256 : 800;

  if (Array.from(text).length > maxPoints ||
      Buffer.byteLength(text, "utf8") > maxBytes) {
    throw new RangeError(field + " exceeds limit");
  }
  if (field === "deviceLabel" && text.trim().length === 0) {
    throw new TypeError("deviceLabel must not be blank");
  }

  for (const part of text) {
    const code = part.codePointAt(0)!;
    if (code < 0x20 || code === 0x7F) {
      throw new TypeError(field + " contains control character");
    }
  }
  return text;
}

function encodeInstant(epochMs: unknown): string {
  if (typeof epochMs !== "number" ||
      !Number.isSafeInteger(epochMs)) {
    throw new RangeError("Invalid observedAtEpochMs");
  }
  const date = new Date(epochMs);
  if (!Number.isFinite(date.getTime())) {
    throw new RangeError("observedAtEpochMs outside Date range");
  }
  const value = date.toISOString();
  if (!UTC_MS.test(value)) {
    throw new RangeError("Year outside schema v1 YYYY range");
  }
  return value;
}

function parseInstant(text: unknown): number {
  if (typeof text !== "string" || !UTC_MS.test(text)) {
    throw new TypeError("observedAt must be UTC with 3 ms digits");
  }
  const epochMs = Date.parse(text);
  if (!Number.isSafeInteger(epochMs) ||
      new Date(epochMs).toISOString() !== text) {
    throw new RangeError("observedAt is not a valid UTC timestamp");
  }
  return epochMs;
}
```

`encodeInstant` accepts only instants representable by `Date` whose ISO string has a four-digit year per contract. `parseInstant` compares the canonical string of the parsed result against the input, rejecting invalid calendar dates normalized by the runtime as well as valid instants that are not in the **chosen canonical form**.

In `normalizeText`, the **encoder** intentionally converts labels to NFC; the **decoder** below rejects non-canonical wire text since both sides agreed on that contract. Never apply that NFC rule to `readingId`: IDs are validated against a dedicated ASCII alphabet.

### 14.3. Encoding to JSON

```ts
function encodeReading(input: Reading): string {
  const wire: {
    schemaVersion: 1;
    readingId: string;
    measurementMilli: string;
    observedAt: string;
    deviceLabel: string;
    note?: string | null;
  } = {
    schemaVersion: 1,
    readingId: checkId(input.readingId),
    measurementMilli: checkMilli(input.measurementMilli).toString(),
    observedAt: encodeInstant(input.observedAtEpochMs),
    deviceLabel: normalizeText(input.deviceLabel, "deviceLabel"),
  };

  if (hasOwn(input, "note")) {
    if (input.note === null) {
      wire.note = null;
    } else if (typeof input.note === "string") {
      wire.note = normalizeText(input.note, "note");
    } else {
      // Do not turn note: undefined into silent field omission.
      throw new TypeError("Present note must be string or null");
    }
  }

  const json = JSON.stringify(wire);
  if (Buffer.byteLength(json, "utf8") > MAX_JSON_BYTES) {
    throw new RangeError("JSON record exceeds wire limit");
  }
  return json;
}
```

The function constructs a fresh wire object containing only schema fields, never emitting `bigint` or `Date` objects directly into JSON. Notably, it **reads no global state**, never mutates input data, and never writes to disk. If a caller passes a runtime object diverging from the declared TypeScript type, these checks reject dangerous values instead of trusting type annotations.

### 14.4. Decoding from Untrusted JSON

```ts
function decodeReading(json: string): Reading {
  if (typeof json !== "string" ||
      Buffer.byteLength(json, "utf8") > MAX_JSON_BYTES) {
    throw new RangeError("Input JSON too large or not a string");
  }

  let decoded: unknown;
  try {
    decoded = JSON.parse(json) as unknown;
  } catch {
    throw new SyntaxError("Record is not valid JSON");
  }

  if (decoded === null ||
      typeof decoded !== "object" ||
      Array.isArray(decoded)) {
    throw new TypeError("JSON root must be an object");
  }
  const obj = decoded as Record<string, unknown>;

  for (const key of Object.keys(obj)) {
    if (!FIELDS.has(key)) {
      throw new TypeError("Field not in schema v1: " + key);
    }
  }
  for (const name of [
    "schemaVersion", "readingId", "measurementMilli",
    "observedAt", "deviceLabel",
  ]) {
    if (!hasOwn(obj, name)) {
      throw new TypeError("Missing required field: " + name);
    }
  }
  if (obj.schemaVersion !== 1) {
    throw new RangeError("Unsupported schemaVersion");
  }

  const readingId = checkId(obj.readingId);
  const measurementMilli = parseMilli(obj.measurementMilli);
  const observedAtEpochMs = parseInstant(obj.observedAt);
  const deviceLabel = normalizeText(obj.deviceLabel, "deviceLabel");
  if (deviceLabel !== obj.deviceLabel) {
    throw new TypeError("deviceLabel must be in NFC");
  }

  const base = {
    readingId, measurementMilli, observedAtEpochMs, deviceLabel,
  };

  if (!hasOwn(obj, "note")) {
    return Object.freeze(base);
  }
  if (obj.note === null) {
    return Object.freeze({ ...base, note: null });
  }
  const note = normalizeText(obj.note, "note");
  if (note !== obj.note) {
    throw new TypeError("note must be in NFC");
  }
  return Object.freeze({ ...base, note });
}
```

This parser handles **a single size-bounded JSON object**. It rejects unknown fields, missing required fields, wrong types, out-of-range int64 values, non-canonical text, invalid timestamps, and `null` where disallowed. The result holds only `string`, `bigint`, `number`, and `null`, with no nested mutable references. `Object.freeze` prevents direct runtime mutation of the returned object.

**Important limitation:** standard `JSON.parse` does not report **duplicate object keys in JSON text**; in many runtimes, the last key's value is retained. If a protocol requires forbidding duplicate keys for digital signatures, auditing, or strict byte-level canonicalization, use a parser supporting duplicate-key detection or a token-level check **before** taking the parsed object. This codec validates **already-parsed fields** and does not solve byte-level duplicate-key detection on its own.

### 14.5. Usage and Round-Trip Checks

```ts
function assert(condition: boolean, label: string): void {
  if (!condition) throw new Error(label);
}

const input: Reading = {
  readingId: "RD-001",
  measurementMilli: 123456n,
  observedAtEpochMs: Date.parse("2025-06-15T10:20:30.123Z"),
  deviceLabel: "Cảm biến A",
  note: null,
};

const json = encodeReading(input);
const decoded = decodeReading(json);

assert(decoded.readingId === "RD-001", "Wrong ID");
assert(decoded.measurementMilli === 123456n, "Wrong integer");
assert(decoded.observedAtEpochMs === input.observedAtEpochMs,
       "Wrong instant");
assert(decoded.deviceLabel === "Cảm biến A", "Wrong text");
assert(decoded.note === null, "Wrong note state");
assert(encodeReading(decoded) === json, "Wire round-trip unstable");

const withoutNote = decodeReading(
  '{"schemaVersion":1,"readingId":"RD-002",' +
  '"measurementMilli":"-5",' +
  '"observedAt":"2025-06-15T10:20:30.123Z",' +
  '"deviceLabel":"Máy B"}'
);
assert(!hasOwn(withoutNote, "note"),
       "Missing field must not silently become null");

let rejected = false;
try {
  decodeReading(
    '{"schemaVersion":1,"readingId":"RD-003",' +
    '"measurementMilli":9007199254740993,' +
    '"observedAt":"2025-06-15T10:20:30.123Z",' +
    '"deviceLabel":"Máy C"}'
  );
} catch {
  rejected = true;
}
assert(rejected, "Must reject large number sent with wrong type");
```

Testing `encode(decode(wire))` and `decode(encode(value))` answers **two different questions**. Value round-trip checks semantic preservation across export and re-import; wire round-trip checks whether the codec emits the same canonical form as accepted messages. Not all semantically equivalent JSON strings must match byte-for-byte (for instance, object key order and whitespace), unless the protocol adds canonical JSON rules.

## 15. Decoupling the Codec from I/O and Batch Data

A codec should focus on **a single record**; orchestration controls input and output streams:

```mermaid
flowchart LR
    A["Byte stream / API"] --> B["Bound size<br/>split records"]
    B --> C["JSON parse + schema validation"]
    C --> D["Strongly-typed Reading"]
    D --> E["Task projection / batch"]
    E --> F["Integer compute<br/>or transform"]
    F --> G["Summary / output codec"]
    G --> H["Sink and commit"]
```

This matters greatly with NDJSON. A byte chunk from `createReadStream` **does not necessarily hold a full JSON line**, and a multi-byte UTF-8 character can straddle a chunk boundary. Split/reassemble records using a proper streaming parser, bound the max bytes per record, and only then pass **one complete JSON record** to `decodeReading`.

If the format is **CSV**, never assume every newline marks a record: quoted fields can contain newlines. If it is a **large JSON array**, calling `JSON.parse` once loads the entire dataset, unsuitable for bounded-memory tasks. Stream format and framing are part of the contract.

### A Bounded Aggregate State

If a task only sums measurements, accumulate with `bigint` as each record passes through:

```ts
type Aggregate = Readonly<{ count: bigint; totalMilli: bigint }>;

function accumulate(
  current: Aggregate,
  reading: Reading
): Aggregate {
  return {
    count: current.count + 1n,
    totalMilli: current.totalMilli + reading.measurementMilli,
  };
}
```

This function retains no old `Reading` objects or JSON payloads; state consists solely of two big integers. If the total must be returned on the wire, revisit domain rules: **the sum of multiple int64 values can overflow int64**, so you cannot blindly reuse `measurementMilli`'s codec for the total without checking or widening the schema.

## 16. Columnar Representation and Interfacing with ECS/SIMD

After decoding a batch, an application can transpose `Reading[]` objects into homogeneous columns when computations scan large volumes:

```text
readingId[]          String/ID — identity data
measurementMilli[]   signed int64
observedAtEpochMs[]  int64 or safe integer per chosen range
deviceLabel[]        String — cold data for summation
noteState[]          0=missing, 1=null, 2=value
noteValues[]         String only when state=value (or indexed nullable column)
```

In TypeScript, `BigInt64Array` stores signed 64-bit elements. **Write only values already validated within the int64 range**; typed arrays apply JavaScript wrapping semantics on assignment, so never rely on assignment to catch overflow. For timestamps, `Float64Array` can hold millisecond timestamps accurately within `number`'s safe integer range; if the wire uses nanoseconds or a wider time range, choose another representation.

Columns must maintain invariants:

```text
Every column entry at row i belongs to the same readingId i.
All columns are built from the same schemaVersion and snapshot.
noteState[i] = 0  => note is absent
noteState[i] = 1  => note is present and null
noteState[i] = 2  => note is present with a specific string
```

Using **a single sentinel value** like `0` to indicate a missing measurement is wrong whenever `0` is a valid measurement. For columnar data, use a **validity bitmap/state column** or a discriminated result type; with three note states as above, a single null/not-null bitmap cannot preserve both missing and null.

In **ECS**, systems can process select components as contiguous arrays. A system touching only measurements never loads device labels or notes. That is the locality benefit of SoA. However, when an entity changes archetype or a sparse set performs swap-remove, **physical indexes can change**: all columns in a table must move together consistently, never joining rows across two differently ordered stores.

**SIMD** can speed up uniform numeric math on columns, yet cannot handle Unicode text, complex timestamp parsing, or missing/null distinctions on its own. Before applying SIMD, verify numeric types and state masks are already validated; a fast vector sum that loses int64 precision or ignores a validity mask is still a **wrong answer**.

## 17. Binary Formats, Endianness, and Framing

JSON is convenient for reading/debugging, but not the only option. For high-volume numeric data, a binary format can cut size and parse cost when designed well. Yet **bytes do not carry semantics automatically**: both sides must agree on byte order (*endianness*), field widths, signed/unsigned, scale, layout, field presence, and version.

Example writing a little-endian signed int64 in JavaScript:

```ts
const buffer = new ArrayBuffer(8);
const view = new DataView(buffer);
view.setBigInt64(0, -5n, true); // true = little-endian
const value = view.getBigInt64(0, true);
console.log(value === -5n); // true
```

This covers reading/writing **a single field**. A real binary message also needs headers, versions, lengths, string encodings, checksums if applicable, and truncation checks. Never take a `BigInt64Array` over a buffer and assume wire byte order is portable, because typed arrays interpret bytes in host endianness; for fixed wire formats, use explicit operations like `DataView` with a declared endianness.

### Framing and Defensive Boundaries

A TCP stream or byte file does not guarantee each read yields exactly one message. Framing strategies include **length prefixes**, **delimiters**, or formats with headers/offset tables. When using length prefixes, you must:

1. Read the full header per contract.
2. Validate length before allocating payload storage.
3. Read the exact payload byte count, even across multiple chunks.
4. Validate structure/version once the full message arrives.
5. Reject truncated bytes, length overflows, or over-budget messages.

Compression shrinks transmitted bytes, yet a tiny compressed payload can expand enormously. Safety limits must apply to **decompressed data** and pending record counts, not just compressed file sizes.

## 18. Schema Changes and Version Compatibility

A long-lived API will evolve. For example, version 2 adds `qualityCode` or widens timestamp precision to microseconds. The key is ensuring old consumers never **silently misinterpret data**.

| Change | Potential Impact | How to Handle |
| --- | --- | --- |
| Add optional field | Old strict consumers may reject unknown fields | Bump version or publish ignore-unknown-fields policy |
| Change `measurementMilli` from string to number | Can lose int64 precision | Never silently change types within the same version |
| Change unit from milli to micro | Values jump 1000× under the same field name | Use a new field/version with explicit migration |
| Change UTC milliseconds to nanoseconds | No longer fits JS `Date` and may exceed safe integers | Separate types, units, and parsers; use suitable bigint/string |
| Change missing `note` to default `null` | Loses distinction between “unprovided” and “none” | Only if the old contract treats both identically |
| Start normalizing or lowercasing IDs | May change identity/join keys | Requires migration and post-normalization collision checks |
| Add enum value | Old consumer does not recognize new variant | Fallback/rejection policy and upgrade path |

This lesson's codec **rejects `schemaVersion !== 1`** and unknown fields. That is a *strict* choice, failing loudly instead of guessing. An extensibility-oriented protocol may allow old consumers to **ignore unknown fields**, provided doing so never drops a critical rule. No single policy fits every message type.

During migrations:

- Keep **separate decoders per version** so v1 and v2 numeric/time rules never mix.
- After decoding, map into an **internal canonical domain model** if needed.
- When encoding, explicitly pick a version the consumer supports.
- Maintain golden test vectors per version, including boundary values and optional fields.
- Document **upgrade/downgrade rules**; never expect implicit casting to handle every case.

## 19. Testing Correctness and Safety

| Test Case | Expected Behavior Under Example Schema |
| --- | --- |
| `measurementMilli: "0"` | Valid, preserves 0 |
| `measurementMilli: "-0"`, `"01"`, `"1.0"` | Rejected as non-canonical |
| `measurementMilli` outside signed int64 | Rejected before computation |
| `measurementMilli` as large JSON number | Rejected as **wrong wire type** |
| `observedAt` with `Z`, exact 3 ms digits, valid date | Accepted, preserves exact instant |
| `observedAt = "2025-02-30T10:00:00.000Z"` | Rejected as nonexistent date |
| `observedAt` with offset instead of `Z` | Rejected under canonical v1 schema despite matching instant |
| `readingId` with leading zeros in ID body | Preserved verbatim as string |
| `deviceLabel` using non-NFC Unicode sequence | Rejected on decode or normalized on encode per rule |
| `deviceLabel` with lone surrogate/control char | Rejected |
| `note` property absent | `note` omitted on resulting object |
| `note: null` | Explicit null state preserved |
| `note: ""` | Empty string preserved, not confused with missing |
| `note: undefined` on encode | Rejected, never silently omitted |
| New `schemaVersion` or unknown field | Rejected under strict policy |
| JSON > 2048 bytes or incomplete record | Rejected before creating domain data |
| JSON with duplicate keys | Requires another parser/token check if strictly forbidden |
| Multiple events loaded into columns | All columns stay aligned by ID and note state per index |

Key invariants for property-based checks:

```text
decode(encode(value)) = canonicalize(value)
encode(decode(canonicalWire)) = canonicalWire
present(note) must never silently become absent(note)
measurementMilli always remains within int64 bounds
observedAtEpochMs and UTC observedAt denote the exact same instant
column[i] across every column belongs to the same event ID
```

`canonicalize(value)` here can **NFC-normalize** labels/notes per the encoding rule. Never use `===` on two distinct object references; compare meaningful fields. For digital signatures on JSON, byte-level testing additionally requires a **complete canonicalization rule** (key order, escaping, numbers, Unicode) beyond the field checks shown here.

### Fuzz Testing and Resource Limits

Inputs may include:

- JSON truncated mid-string or mid-UTF-8 byte sequence.
- Huge strings, strings with many combining marks, lone surrogates, control characters.
- Tens-of-thousands-of-digits integers, massive exponents, precision-losing numbers.
- Timestamps missing offsets, ambiguous DST hours, nonexistent dates.
- Deeply nested objects, tens of thousands of keys, or duplicate keys.

For untrusted data, bound total bytes, depth, element counts, field counts, and parse time at appropriate layers. Never log entire failing payloads containing sensitive data; log error codes, positions, schema versions, and validated IDs. In batch or message-broker systems, add quarantine/retry policies so a single poison message cannot cause an infinite loop.

## 20. Common Mistakes

1. **Sending int64 as a JSON number and receiving it as JavaScript `number`:** can round values and corrupt IDs/totals.
2. **Using `Float32Array` for money or values requiring decimal exactness:** loses precision just to enable SIMD.
3. **Omitting units/scale:** `timestamp=123456` or `value=42` leaves seconds vs. milliseconds vs. thousandths unspecified.
4. **Treating all-digit IDs as numbers:** strips leading zeros and risks losing digits on large values.
5. **Passing `NaN`/`Infinity` to `JSON.stringify` without validation:** turns them into `null`.
6. **Using `if (!field)` to detect missing fields:** confuses `0`, `false`, and `""` with missing.
7. **Treating `undefined` in objects like `null`:** JSON omits `undefined` properties.
8. **Converting every missing field to `null`:** loses PATCH or unprovided-data semantics.
9. **Assuming JavaScript `string.length` counts user-visible characters:** it counts UTF-16 code units.
10. **Auto-normalizing every string, including IDs and signed payloads:** can change identity or break signatures.
11. **Skipping UTF-8, control-char, and byte-limit checks:** causes display glitches or resource risks on untrusted input.
12. **Sending local time without a time zone for an instant:** leaves the point in time ambiguous.
13. **Inferring a time zone from a UTC offset:** offsets lack regional history and DST rules.
14. **Swapping epoch seconds and milliseconds without unit labels:** shifts timestamps by 1000×.
15. **Trusting `Date.parse` to reject every invalid date:** canonical rules and round-trip checks are needed.
16. **Assuming type annotations protect JSON numbers/strings:** TypeScript runs no validation after `JSON.parse`.
17. **Skipping version bumps when changing scale or numeric types:** old consumers silently misread values.
18. **Converting AoS to SoA using sentinel `0` for missing:** loses a legitimate numeric value.
19. **Assuming one stream read equals one message:** I/O chunk boundaries differ from record boundaries.
20. **Using `BigInt64Array` as a fixed-byte wire format:** explicit endianness and framing are required.

## 21. Applied Exercises

A monitoring platform collects **40 million sensor readings per day** across multiple regions. Each reading has `readingId`, `deviceId`, a measurement exact to **1/1000 unit**, `observedAt`, a Unicode display label, a quality status, and a possibly unprovided note. Part of the data flows through JSON APIs; part is transposed into primitive columns for batch computation and SIMD.

Complete the following:

1. Design a wire schema table specifying **type, required/optional, range, unit, canonical form, and error policy** for each field.
2. Explain why `readingId = "0000123"` must stay a string even when all characters are digits. Distinguish numeric quantities used in math from identifier keys.
3. Pick a representation for measurements spanning signed 64-bit integers beyond JavaScript safe integers. Write two boundary wire values and one invalid value.
4. Describe how to represent `observedAt` when needing an **instant**, a **calendar date**, and a recurring “8:00 AM daily in local time zone” schedule. Explain why a single generic `string time` fails.
5. Give two Unicode strings with identical visual appearance but differing code point sequences. Set an NFC rule for `deviceLabel` and a separate policy for `deviceId`.
6. Design `note` with three states: **missing**, **null**, and **present string**. For a PATCH API, decide which state means keep unchanged, clear, or set.
7. Write a `decode` function accepting `unknown` or byte-bounded JSON text, rejecting wrong types, invalid dates, out-of-range numbers, and unsupported new fields. Run round-trip and negative tests.
8. Propose `measurementMilli[]`, `observedAtEpochMs[]`, `deviceId[]`, `quality[]`, and a validity mask for `note`. State invariants on **identical row counts, identical ID order, and identical snapshots**.
9. If converting `measurementMilli` to `Float64Array` or `Float32Array` for a SIMD loop, identify conditions under which calculations **stop being equivalent** to the original 64-bit integers.
10. Build a pipeline `byte stream → framing → UTF-8 → schema validation → batch columns → aggregation → output codec`. Set budgets for record size, batch size, in-flight batches, and aggregate keys.
11. Propose schema v2 when upgrading timestamp precision from milliseconds to microseconds. Design migration and compatibility policies for v1 consumers.
12. Build a test list covering multi-byte characters split across chunks, ambiguous DST timestamps, `NaN`/`Infinity`, non-canonical decimals, missing/null, duplicate keys, and length limits.

**Self-check hint:** a correct data transformation does not merely preserve “similar-looking numbers.” It must preserve **numeric domain**, **scale**, **identity**, **Unicode**, **time kind**, **missing-data state**, **schema version**, and **buffer ownership**. When any of these is dropped, successful parsing alone is not correct deserialization.

**Key takeaway:** numbers, text, time, and missing values each have multiple representations that can look alike yet **are not semantically equivalent**. Establish a versioned wire contract: transmit large integers safely, make scale and units explicit, handle Unicode per clear policy, distinguish instants from local date/times, separate missing from `null`, and validate all external data. Only once data is verified should you move to batching, SoA, ECS, and SIMD to optimize memory and performance without losing record meaning.

# Reading Multiple Versions and Writing a Canonical Representation

## 1. The Problem of Schemas Changing Over Time

In **Data Oriented Programming (DOP)**, data requires explicit contracts, transformations must be decoupled from storage representations, and state mutations must be controlled. As software evolves, data storage contracts change too: a field is renamed, an integer's range widens, a new attribute appears, or the same fact moves into a more accurate structure.

Imagine a learning platform that has stored learner progress for years. Legacy records might use `done_count`; later ones use `completedLessons`; the latest add an update revision and confirmation timestamp. Older records remain in databases, export files, queued messages, and backups.

If the program accepts only the latest schema, it cannot read history. If every business branch must understand all three legacy shapes, logic fragments into dozens of version conditionals. A manageable architecture looks like this:

~~~text
                     STORED DATA
                ┌────────┬────────┐
                │   v1   │   v2   │   v3
                └───┬────┴───┬────┴───┬─────
                    │        │        │
                 Reader v1 Reader v2 Reader v3
                    │        │        │
                    └────────┴────────┘
                             │
                    Validate + normalize
                             │
                             v
                   CANONICAL DATA MODEL
                   (one internal contract)
                             │
                   pure business processing
                             │
                             v
                     Canonical writer v3
                             │
                             v
                    NEWLY WRITTEN DATA
~~~

**Guiding principle:** *read many versions, write one canonical representation* — accept supported legacy formats under strict validation, normalize them into **one canonical in-memory type**, and emit new data solely in **one published write format**.

This principle does not mean rewriting every historical record on read, nor discarding information the canonical type cannot express. This lesson separates **read-time normalization**, **writing new data**, and **migrating stored records**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish `schemaVersion`, `sourceRevision`, and business algorithm versions.
2. Design version-specific readers feeding a single canonical domain model.
3. Write decoders validating types, value domains, and cross-field invariants before normalizing.
4. Never equate **missing historical information** with defaults carrying different meanings.
5. Write the latest format deterministically without accidental data loss.
6. Choose among direct compatible reads, upcaster chains, lazy rewrites, and backfills.
7. Execute expand–migrate–contract rollouts without breaking compatibility.
8. Protect concurrency, idempotency, provenance, and recoverability.
9. Build golden fixtures, property tests, negative test cases, and benchmarks.

## 2. Three Versions of the Same Progress Record

For a consistent example, we define three JSON schemas for one record type. These are **illustrative lesson schemas**, not built-in Java/TypeScript formats.

### 2.1. V1: Legacy Field Names, No Edit Revision

~~~json
{
  "schemaVersion": 1,
  "course_id": "course-42",
  "learner_id": "learner-7",
  "done_count": 6,
  "total_count": 8
}
~~~

V1 tells us six of eight lessons are completed. **It lacks** a revision for concurrent update checks and a timestamp for the last change.

### 2.2. V2: Renamed Fields and Added Revision

~~~json
{
  "schemaVersion": 2,
  "courseId": "course-42",
  "learnerId": "learner-7",
  "completedLessons": 6,
  "totalLessons": 8,
  "sourceRevision": 4
}
~~~

V2 adopts camelCase names and adds `sourceRevision` as a JSON number. To interoperate with JavaScript, the V2 contract allows only **safe integers** (`Number.isSafeInteger`).

### 2.3. V3: 64-Bit Exact Revision and Potentially Unknown Metadata

~~~json
{
  "schemaVersion": 3,
  "courseId": "course-42",
  "learnerId": "learner-7",
  "completedLessons": 6,
  "totalLessons": 8,
  "sourceRevision": "4",
  "updatedAt": "2026-12-13T00:00:00.000Z"
}
~~~

V3 switches `sourceRevision` to a **decimal string** to preserve 64-bit integers through JSON when JavaScript is a consumer. `updatedAt` is an ISO 8601 UTC timestamp with exact three-digit milliseconds, or `null` when history genuinely lacks this fact.

For a V1 record converted into the canonical model:

~~~json
{
  "courseId": "course-42",
  "learnerId": "learner-7",
  "completedLessons": 6,
  "totalLessons": 8,
  "sourceRevision": null,
  "updatedAt": null
}
~~~

**Never assign** `revision = 0` or `updatedAt = now()`: old records stated neither. Here, `null` in the canonical type means **unknown**, not "revision 0" or "happened right now."

### 2.4. Shared Invariants Across All Three Versions

- `courseId` and `learnerId` must be non-empty identifier strings per system convention.
- `0 <= completedLessons <= totalLessons <= 1_000_000`.
- Revision, when known, is a non-negative integer up to signed 64-bit max.
- `updatedAt`, when known, is a normalized, validated UTC timestamp.
- The business key is `(courseId, learnerId)`, not field names or lesson counts.

Readers do more than rename fields; they uphold **identical data semantics** across differing wire representations.

## 3. Three Kinds of "Versions" Never to Mix

| Version | Question it answers | Example |
|---|---|---|
| **Schema version** | Which structure/encoding does this data follow? | V1 uses `done_count`, V3 uses `completedLessons` |
| **Entity/source revision** | Which update iteration of the entity is this? | `sourceRevision="4"` |
| **Business rule version** | Under which rules is the calculation defined? | Score rounding formula changed from rule v1 to v2 |
| **Event sequence** | At which position in a stream did this event land? | Partition offset 82019 |

A V1 record may be the latest state of an entity from the legacy system; a V3 record may hold an older restored business state. **A newer schema does not imply newer data**, and an event offset is not `sourceRevision`.

If progress calculation formulas change, bumping `schemaVersion` alone cannot reproduce previously published numbers. For audits or replays, pass **ruleVersion** as business metadata if needed.

## 4. What a Canonical Model Is—and Is Not

A **canonical model** is a normalized representation used by most business code. For our example:

~~~text
CanonicalProgress
  courseId          : string
  learnerId         : string
  completedLessons  : integer 0..1_000_000
  totalLessons      : integer 0..1_000_000
  sourceRevision    : decimal int64 string | null
  updatedAt         : normalized UTC timestamp | null
~~~

It lets downstream steps work with **one** type:

~~~text
read(v1|v2|v3) -> CanonicalProgress
                               |
                         validate business
                               |
                        pure compute / update
                               |
                        writeCanonical(v3)
~~~

### 4.1. Internal Canonical vs. Canonical Wire Are Not Necessarily One Object

Internal canonical **omits** `schemaVersion` because that is a wire-format detail. The writer attaches `schemaVersion: 3` on output. Separating the two brings benefits:

- Business logic never needs to know whether data came from V1 or V3.
- Serializers can change encoding without touching business rules.
- Multiple **wire destinations** (JSON/API, database, binary/events) can share one domain contract.
- Legacy field names like `done_count` never leak into new computations.

### 4.2. Canonical Must Not Lose Needed Information

Not every legacy schema maps 1–1. For instance, V1 stores only the **count** of completed lessons; if a new schema demands a **set of lesson IDs**, you cannot derive IDs from a count alone.

When information is missing, valid choices are:

1. Represent the field as **unknown/nullable** in canonical.
2. Enrich from a secondary source **with evidence**, recording provenance and conditions.
3. Block migration and quarantine records if the new contract strictly requires the data.
4. Maintain an adapter capable of reading and handling historical summaries for specialized cases.

Never invent random lesson IDs or use `now()` as a timestamp just to "satisfy the schema." Shape-valid yet **semantically false** data is far riskier than an explicit parse error.

### 4.3. Preserve Provenance When Auditing Is Required

The canonical value used for compute need not carry all source metadata. An outer wrapper can hold:

~~~typescript
type Decoded<T> = Readonly<{
  value: T;
  sourceSchemaVersion: 1 | 2 | 3;
  sourceId: string;
  sourceOffset: string | null;
}>;
~~~

`sourceSchemaVersion` is metadata for investigation/migration, not a progress business rule. Keeping it at the boundary preserves history traceability without polluting the shared canonical type.

## 5. Architecture: Read Broadly, Write Narrowly

A system can maintain multiple versioned readers alongside **one canonical writer**:

~~~text
     JSON V1        JSON V2         JSON V3
       |               |               |
       v               v               v
     Adapter1        Adapter2        Adapter3
       |               |               |
       +---------------+---------------+
                       |
                       v
              CanonicalProgress
                       |
             Business transformations
                       |
                       v
              CanonicalProgress
                       |
                   Writer V3
                       |
                   New bytes
~~~

This is a **bounded tolerant-read, strict-write** model: "read broadly" means supporting **approved versions**, not accepting arbitrary fields, types, or broken data.

### 5.1. Why Not Three Writers?

If a system keeps emitting V1, V2, and V3 depending on record history, newly produced data stays fragmented. Every consumer must handle more version combinations, complicating QA and stalling migrations.

One latest writer creates a **point of convergence**:

\[
\operatorname{write}(\operatorname{read}(x_v))
\longrightarrow
\text{valid V3 wire}
\]

for every record `x_v` in supported reader versions convertible under the contract.

**Important:** this does not mean V3 bytes equal V1/V2 bytes, nor that stored records are immediately overwritten upon reading.

### 5.2. Supported Data Variants

Publish the support matrix explicitly, for example:

| Input | Reader | Output when writing | Policy |
|---|---|---|---|
| V1 | `readV1` | V3 | Unknown revision/timestamp → null |
| V2 | `readV2` | V3 | Numeric revision → exact decimal string |
| V3 | `readV3` | V3 | Validate and normalize |
| Undefined V0 | None | Do not write | Reject/quarantine |
| Future V4 | None | Do not write | Do not guess structure |

Do not assume JSON missing `schemaVersion` is V1 unless the V1 contract explicitly allows that. Guessing versions from field sets is ambiguous and accepts malformed payloads.

## 6. Normalization Must Preserve Meaning, Not Just Rename Fields

A sound mapping distinguishes:

**Pure rename.** V1 `done_count` and V2 `completedLessons` share unit and meaning—direct mapping works.

**Lossless type change.** V2 `sourceRevision: 4` (safe integer) converts to V3 `sourceRevision: "4"` (decimal string) with identical value.

**Unit change.** If V1 stores milliseconds and V3 stores seconds, divide per explicit rules specifying rounding and remainders. This is no longer a rename.

**Domain range change.** If V3 caps at 1 million lessons while V1 stored 2 million, you cannot silently drop or clamp to 1 million without a business decision.

**New information absent from history.** Unrecorded timestamps or revisions must stay "unknown" instead of being fabricated.

**Splitting/merging fields.** If an old string holds `"course/learner"`, you cannot simply `split("/")` when valid IDs also contain `/`; escaping rules or a different source are needed.

### 6.1. Review Mapping Tables Like API Contracts

| Canonical field | V1 | V2 | V3 | Rule |
|---|---|---|---|---|
| `courseId` | `course_id` | `courseId` | `courseId` | Keep ID intact |
| `learnerId` | `learner_id` | `learnerId` | `learnerId` | Keep ID intact |
| `completedLessons` | `done_count` | `completedLessons` | `completedLessons` | Same numeric domain |
| `totalLessons` | `total_count` | `totalLessons` | `totalLessons` | Verify count relationship |
| `sourceRevision` | Absent | Safe integer | Decimal string / null | Absent → null |
| `updatedAt` | Absent | Absent | Timestamp / null | Absent → null |

Review this table against **real historical data and domain experts**. Two identically named fields can still mean different things across eras.

## 7. Untrusted Inputs Must Be Classified First

JSON strings from networks, files, or queues are external data. Even if TypeScript declares:

~~~typescript
type V1 = { schemaVersion: 1; done_count: number };
~~~

`JSON.parse` creates no runtime guarantee for `V1`. Start from `unknown` and verify:

1. Byte size of payload before loading/parsing where possible.
2. Value is a plain object, not an array, null, or primitive.
3. `schemaVersion` belongs to supported versions.
4. Field list, types, and value ranges match that **specific version**.
5. IDs, numbers, timestamps, and cross-field invariants.
6. Convert to canonical without retaining aliases to untrusted raw objects.

**Lesson rule:** each version's reader rejects **extra or missing fields**. Strictness is this example's choice, not mandatory for every protocol. If a real system wants forward compatibility by ignoring unknown fields, specify and test it explicitly rather than relying on parser defaults silently.

When rejecting **duplicate JSON keys**, use a token/text-level parser beforehand. After standard `JSON.parse`, duplicate key evidence in the text is lost.

## 8. Complete TypeScript Example: Three Readers, One Canonical Model, One Writer

This code uses no external libraries. Each version has its own field contract, every reader returns the **exact same type** `CanonicalProgress`, and the writer emits only **V3**.

### 8.1. Type-Level Contract Definitions

~~~typescript
type WireV1 = Readonly<{
  schemaVersion: 1;
  course_id: string;
  learner_id: string;
  done_count: number;
  total_count: number;
}>;

type WireV2 = Readonly<{
  schemaVersion: 2;
  courseId: string;
  learnerId: string;
  completedLessons: number;
  totalLessons: number;
  sourceRevision: number;
}>;

type WireV3 = Readonly<{
  schemaVersion: 3;
  courseId: string;
  learnerId: string;
  completedLessons: number;
  totalLessons: number;
  sourceRevision: string | null;
  updatedAt: string | null;
}>;

type CanonicalProgress = Readonly<{
  courseId: string;
  learnerId: string;
  completedLessons: number;
  totalLessons: number;
  sourceRevision: string | null;
  updatedAt: string | null;
}>;

type DecodedProgress = Readonly<{
  data: CanonicalProgress;
  sourceSchemaVersion: 1 | 2 | 3;
}>;
~~~

The purpose of `sourceRevision: string | null` is **preserving all bits** when revisions exceed JavaScript's safe integer range. Never use `number | bigint | string` arbitrarily in canonical, or downstream code will branch on representation types again.

### 8.2. Shared Validation and Versioned Readers

~~~typescript
const utf8 = new TextEncoder();
const MAX_JSON_BYTES = 4096;
const MAX_ID_BYTES = 128;
const MAX_LESSONS = 1_000_000;
const MAX_REVISION = 9223372036854775807n; // signed int64 max

function requireObject(x: unknown): Record<string, unknown> {
  if (x === null || typeof x !== "object" || Array.isArray(x)) {
    throw new Error("EXPECTED_OBJECT");
  }
  return x as Record<string, unknown>;
}

function requireKeys(
  obj: Record<string, unknown>,
  keys: readonly string[]
): void {
  const actual = Object.keys(obj).sort();
  const expected = [...keys].sort();
  if (actual.length !== expected.length ||
      actual.some((key, i) => key !== expected[i])) {
    throw new Error("UNKNOWN_OR_MISSING_FIELD");
  }
}

function validUtf16(s: string): boolean {
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    if (c >= 0xd800 && c <= 0xdbff) {
      if (i + 1 >= s.length) return false;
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
      !validUtf16(value) ||
      utf8.encode(value).length > MAX_ID_BYTES) {
    throw new Error("INVALID_ID:" + field);
  }
  // Do not trim, lowercase, or alter Unicode normalization of IDs.
  return value;
}

function requireCount(value: unknown, field: string): number {
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) ||
      value < 0 || value > MAX_LESSONS) {
    throw new Error("INVALID_COUNT:" + field);
  }
  return value;
}

function requireV2Revision(value: unknown): string {
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) || value < 0) {
    throw new Error("INVALID_V2_REVISION");
  }
  return String(value);
}

function requireRevision(value: unknown): string | null {
  if (value === null) return null;
  if (typeof value !== "string" ||
      !/^(0|[1-9][0-9]*)$/.test(value) ||
      BigInt(value) > MAX_REVISION) {
    throw new Error("INVALID_REVISION");
  }
  return value;
}

function requireUtcTime(value: unknown): string | null {
  if (value === null) return null;
  if (typeof value !== "string" ||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(value)) {
    throw new Error("INVALID_TIMESTAMP");
  }
  const parsed = new Date(value);
  if (!Number.isFinite(parsed.getTime()) ||
      parsed.toISOString() !== value) {
    throw new Error("INVALID_TIMESTAMP");
  }
  return value;
}

function makeCanonical(value: CanonicalProgress): CanonicalProgress {
  const courseId = requireId(value.courseId, "courseId");
  const learnerId = requireId(value.learnerId, "learnerId");
  const completedLessons = requireCount(
    value.completedLessons, "completedLessons"
  );
  const totalLessons = requireCount(
    value.totalLessons, "totalLessons"
  );
  if (completedLessons > totalLessons) {
    throw new Error("COMPLETED_EXCEEDS_TOTAL");
  }
  const sourceRevision = requireRevision(value.sourceRevision);
  const updatedAt = requireUtcTime(value.updatedAt);
  // All components are immutable primitives or null.
  return Object.freeze({
    courseId, learnerId, completedLessons, totalLessons,
    sourceRevision, updatedAt
  });
}

function readV1(raw: Record<string, unknown>): CanonicalProgress {
  requireKeys(raw, [
    "schemaVersion", "course_id", "learner_id",
    "done_count", "total_count"
  ]);
  return makeCanonical({
    courseId: requireId(raw.course_id, "course_id"),
    learnerId: requireId(raw.learner_id, "learner_id"),
    completedLessons: requireCount(raw.done_count, "done_count"),
    totalLessons: requireCount(raw.total_count, "total_count"),
    sourceRevision: null,
    updatedAt: null
  });
}

function readV2(raw: Record<string, unknown>): CanonicalProgress {
  requireKeys(raw, [
    "schemaVersion", "courseId", "learnerId",
    "completedLessons", "totalLessons", "sourceRevision"
  ]);
  return makeCanonical({
    courseId: requireId(raw.courseId, "courseId"),
    learnerId: requireId(raw.learnerId, "learnerId"),
    completedLessons: requireCount(
      raw.completedLessons, "completedLessons"
    ),
    totalLessons: requireCount(raw.totalLessons, "totalLessons"),
    sourceRevision: requireV2Revision(raw.sourceRevision),
    updatedAt: null
  });
}

function readV3(raw: Record<string, unknown>): CanonicalProgress {
  requireKeys(raw, [
    "schemaVersion", "courseId", "learnerId",
    "completedLessons", "totalLessons",
    "sourceRevision", "updatedAt"
  ]);
  return makeCanonical({
    courseId: requireId(raw.courseId, "courseId"),
    learnerId: requireId(raw.learnerId, "learnerId"),
    completedLessons: requireCount(
      raw.completedLessons, "completedLessons"
    ),
    totalLessons: requireCount(raw.totalLessons, "totalLessons"),
    sourceRevision: requireRevision(raw.sourceRevision),
    updatedAt: requireUtcTime(raw.updatedAt)
  });
}

function readAnyJson(text: string): DecodedProgress {
  if (utf8.encode(text).length > MAX_JSON_BYTES) {
    throw new Error("JSON_TOO_LARGE");
  }
  const raw: unknown = JSON.parse(text);
  const obj = requireObject(raw);
  // Only numeric literals 1, 2, 3 are accepted.
  switch (obj.schemaVersion) {
    case 1:
      return { data: readV1(obj), sourceSchemaVersion: 1 };
    case 2:
      return { data: readV2(obj), sourceSchemaVersion: 2 };
    case 3:
      return { data: readV3(obj), sourceSchemaVersion: 3 };
    default:
      throw new Error("UNSUPPORTED_SCHEMA_VERSION");
  }
}
~~~

**Properties to remember:**

- Each `readVn` knows only one legacy contract and returns canonical; **business logic never receives a `V1|V2|V3` union**.
- `makeCanonical` re-verifies shared invariants, ensuring any path constructing canonical goes through the same boundary.
- V1 `sourceRevision` stays `null`; V2 converts to decimal string when provably exact; V3 preserves all bits.
- `updatedAt` exists only when the source supplied a valid timestamp.
- `Object.freeze` provides shallow runtime protection. Because all fields here are primitives/null, there are no nested mutable objects; adding arrays/maps later requires guarding aliases.
- The code checks size **after the string enters RAM**. Servers must also bound HTTP body/stream size **before reading fully** for untrusted sources.
- `JSON.parse` cannot detect duplicate JSON keys. When protocols forbid duplicate keys in text, use a specialized parser.

### 8.3. Single V3 Writer

~~~typescript
function writeV3(canonical: CanonicalProgress): string {
  const value = makeCanonical(canonical);
  const wire: WireV3 = {
    schemaVersion: 3,
    courseId: value.courseId,
    learnerId: value.learnerId,
    completedLessons: value.completedLessons,
    totalLessons: value.totalLessons,
    sourceRevision: value.sourceRevision,
    updatedAt: value.updatedAt
  };
  return JSON.stringify(wire);
}

function canonicalEqual(
  a: CanonicalProgress, b: CanonicalProgress
): boolean {
  return a.courseId === b.courseId &&
    a.learnerId === b.learnerId &&
    a.completedLessons === b.completedLessons &&
    a.totalLessons === b.totalLessons &&
    a.sourceRevision === b.sourceRevision &&
    a.updatedAt === b.updatedAt;
}
~~~

The writer **does not** take a `WireV1|WireV2|WireV3` union to write back "in the original format." It takes invariant-checked canonical data and outputs strictly V3. `JSON.stringify` field ordering is not a substitute for canonical byte formats in digital signatures; here we require **value equality**.

### 8.4. Testing Three Versions, Malformed Data, and Normalization

Sections 8.1–8.4 combine into **one TypeScript file**, e.g., `schemaEvolutionDemo.ts`:

~~~typescript
const v1Json = JSON.stringify({
  schemaVersion: 1,
  course_id: "course-42",
  learner_id: "learner-7",
  done_count: 6,
  total_count: 8
});

const v2Json = JSON.stringify({
  schemaVersion: 2,
  courseId: "course-42",
  learnerId: "learner-7",
  completedLessons: 6,
  totalLessons: 8,
  sourceRevision: 4
});

const v3Json = JSON.stringify({
  schemaVersion: 3,
  courseId: "course-42",
  learnerId: "learner-7",
  completedLessons: 6,
  totalLessons: 8,
  sourceRevision: "9007199254740993",
  updatedAt: "2026-12-13T00:00:00.000Z"
});

function assert(condition: boolean, message: string): void {
  if (!condition) throw new Error("ASSERTION: " + message);
}

function expectReject(json: string, reason: string): void {
  let rejected = false;
  try {
    readAnyJson(json);
  } catch {
    rejected = true;
  }
  assert(rejected, reason);
}

for (const json of [v1Json, v2Json, v3Json]) {
  const original = readAnyJson(json);
  const outputJson = writeV3(original.data);
  const normalized = readAnyJson(outputJson);

  assert(
    normalized.sourceSchemaVersion === 3,
    "writer must emit only V3"
  );
  assert(
    canonicalEqual(original.data, normalized.data),
    "semantic round trip mismatch"
  );
}

const fromV1 = readAnyJson(v1Json).data;
assert(fromV1.sourceRevision === null, "invented revision");
assert(fromV1.updatedAt === null, "invented timestamp");

const fromV3 = readAnyJson(v3Json).data;
assert(
  fromV3.sourceRevision === "9007199254740993",
  "lost int64 precision"
);

expectReject(JSON.stringify({
  schemaVersion: 1, course_id: "C", learner_id: "L",
  done_count: 9, total_count: 8
}), "invalid counts accepted");

expectReject(JSON.stringify({
  schemaVersion: 2, courseId: "C", learnerId: "L",
  completedLessons: 1, totalLessons: 8,
  sourceRevision: Number.MAX_SAFE_INTEGER + 2
}), "unsafe revision accepted");

expectReject(JSON.stringify({
  schemaVersion: 3, courseId: "C", learnerId: "L",
  completedLessons: 1, totalLessons: 8,
  sourceRevision: "0001", updatedAt: null
}), "noncanonical revision accepted");

expectReject(JSON.stringify({
  schemaVersion: 3, courseId: "C", learnerId: "L",
  completedLessons: 1, totalLessons: 8,
  sourceRevision: "1",
  updatedAt: "2025-02-30T00:00:00.000Z"
}), "nonexistent date accepted");

console.log("PASS: read V1/V2/V3, write V3, reject invalid");
~~~

With TypeScript and a modern runtime supporting `TextEncoder` and `BigInt`, compile and run with an appropriate configuration, e.g.:

~~~bash
tsc --target ES2022 --lib ES2022,DOM \
  --module commonjs schemaEvolutionDemo.ts
node schemaEvolutionDemo.js
~~~

Expected output:

~~~text
PASS: read V1/V2/V3, write V3, reject invalid
~~~

`WireV1` and `WireV2` serve as contract documentation; decoders accept `Record<string, unknown>` to **validate runtime data** before building canonical values. Never write `JSON.parse(text) as WireV3` and skip validation.

## 9. Three Independent Safety Layers: Parsing, Schema, and Business

Successful decoding does not imply data is authorized for application:

| Layer | Checks | Example |
|---|---|---|
| **Transport/parse** | Byte limits, JSON syntax, framing, UTF-8 | Body within bounds |
| **Schema decoder** | Version, field names, types, ranges, timestamps | V2 revision is a safe integer |
| **Domain construction** | Cross-field invariants, IDs, null/unknown | `completed <= total` |
| **Application** | Authorization, ownership, tenant, workflow | Learner enrolled in that course |
| **Persistence** | Revision/CAS, uniqueness, transactions | Never overwrite newer state with old data |

Do not let codecs query databases, read system clocks, make network calls, or enforce authorization unless explicitly injected. Ideal readers convert **raw data → canonical or structured error**; outer service layers decide the next action.

### 9.1. Defaults Must Be Evidence-Based Decisions

Suppose V1 lacked `updatedAt`. Choose `null` in canonical because it is **unknown**. Conversely, if V1 explicitly specified "missing `isArchived` equals false," the adapter may assign `false` under that **historical contract**.

Rule:

- **Evidence-backed default** from old schema → safe to map.
- **Convenient default** just to pass validation → avoid.
- **Cannot express unknown** in canonical when old data lacks it → revise canonical or partition data rather than fabricating.

### 9.2. Never Normalize IDs Arbitrarily

`course-42` and `COURSE-42` can be two distinct IDs in a case-sensitive system. Having an adapter lowercase, trim, alter Unicode normalization, or split/join IDs can merge previously distinct records onto the same key.

Changing ID rules requires a separate **identity migration** checking collisions, referential integrity, and rollback—not a field rename.

## 10. Reading Multiple Versions via Direct Adapters or Upcaster Chains?

There are two primary structures:

**Direct-to-canonical readers:**

~~~text
V1 ----> Canonical
V2 ----> Canonical
V3 ----> Canonical
~~~

**Upcaster chain:**

~~~text
V1 -> V2 -> V3 -> Canonical
V2 ------> V3 -> Canonical
V3 ------------> Canonical
~~~

| Criterion | Direct adapters | Upcaster chain |
|---|---|---|
| Per-version logic | One function `version → canonical` | Each step knows only adjacent version |
| Cost to change canonical | May update multiple adapters | May update only final step/intermediate type |
| Debugging legacy errors | Short conversion path | Must trace every step in chain |
| Intermediate allocations | Typically fewer | Potentially more if each step materializes |
| Semantic shift rules | Explicit per adapter | Can scatter across intermediate versions |
| When to use | Few versions, stable canonical | Many sequential edits, reusable migration steps |

### 10.1. Upcaster Chains Are Not Automatically Safe

Suppose V1 lacks a revision, while V1 → V2 demands a non-nullable numeric `sourceRevision`. Forcing upcasters through V2 might force **fabricating `revision = 0`**, corrupting semantics. Here, **reading V1 directly into canonical V3 with nullable revision** is more honest.

If an upcaster chain is required, intermediate formats must **preserve unknown** and record provenance; never create "fake valid" V2 objects just to link steps.

### 10.2. Never Try Decoders in a Fallback Loop

~~~text
Wrong:
  try decode V3
  on error -> try V2
  on error -> try V1
~~~

A V3 payload with a type bug might accidentally "succeed" under a looser V1 decoder, hiding data corruption. **Read the version discriminator first**, dispatch the matching decoder, and reject unsupported versions explicitly.

### 10.3. Explicit Versions Are Part of the Contract

If legacy data originally **lacks a version field**, use a reliable identifier such as container file headers, migration manifests, data source identity, or proven cutover watermarks. Never guess versions from overlapping field names or "missing field X means V1" if ambiguity exists.

## 11. Does "Read Many, Write Canonical" Mean Rewriting on Every Read?

No. These are three distinct actions:

**Read normalization:** Read a V1 payload, convert to canonical, and return it for processing. The stored record **does not necessarily change**.

**New write:** When business logic creates or updates data, the write layer emits **V3** per current contract.

**Storage migration:** A separate job decides whether to rewrite old records to V3 with version checks, transactions, backups, and monitoring.

~~~text
HTTP GET:
  store V1 -> readV1 -> Canonical -> response
  store V1 remains untouched

HTTP PATCH:
  store V1 -> readV1 -> Canonical -> apply(action)
           -> validate -> writeV3 -> CAS/transaction -> store V3

Backfill:
  scan V1/V2 -> read -> Canonical -> writeV3
             -> conditional update -> store V3
~~~

Having **GET silently mutate data** creates unpredictable behavior: reads gain side effects, trigger write contention, skew audit timestamps, consume write I/O, and break cache/monitoring assumptions. If opting for **migrate-on-read**, make it an explicit, bounded, idempotent operation with error handling—not a hidden side effect inside decoders.

### 11.1. Canonical Read Paths Cannot Always Rewrite Storage

A legacy record holding only `done_count` lacks completed lesson IDs. If the new canonical requires lesson IDs, reads may be allowed to serve a **legacy summary view** for reports while **forbidding** overwriting the old record with fake "new" data. Migration is valid only when conversion rules preserve required information.

### 11.2. Be Careful With Operational Timestamps

Domain `updatedAt` usually answers "when did the entity change?" If a backfill changes only JSON layout without changing business state, **do not replace** `updatedAt` with migration time.

To track when a payload migrated, use a separate **migration timestamp** in operational/audit metadata. Never conflate "schema migrated" with "learner progress changed."

## 12. Canonical Writes Must Check Concurrency

Suppose `(course-42, learner-7)` holds a V1 payload. A migration worker runs while a new API request marks another lesson complete.

~~~text
T0  Migrator reads V1: completed=6, storageRevision=12
T1  API reads V1:      completed=6, storageRevision=12
T2  API finishes:      completed=7, writes V3, revision=13
T3  Migrator writes V3 based on completed=6  <-- lost update!
~~~

This is a **lost update**, even though both sides wrote valid V3. Check **row revision** at write time.

### 12.1. Distinguish Storage Revision From Payload Revision

In our example, V1 lacks `sourceRevision`. Yet the database can maintain a dedicated `row_revision` column on every row for CAS:

~~~text
Storage envelope:
  key = (courseId, learnerId)
  storageSchemaVersion = 1 | 2 | 3
  rowRevision = 12
  payload = JSON V1/V2/V3

Domain payload:
  sourceRevision = null | decimal int64 string
~~~

`rowRevision` is persistence-managed optimistic concurrency; `sourceRevision` is a business/source field carried in the payload. **Never conflate them** just because both contain the word "revision." If a system chooses to unify their semantics, that must be an explicitly documented and tested contract.

### 12.2. Illustrative SQL Conditional Update

~~~sql
-- PostgreSQL-style example. :namedParameter syntax is a placeholder
-- for application prepared statements, not run directly in psql.
UPDATE progress_store
SET
    payload_json = CAST(:canonicalV3Json AS jsonb),
    storage_schema_version = 3,
    row_revision = row_revision + 1
WHERE course_id = :courseId
  AND learner_id = :learnerId
  AND row_revision = :expectedRowRevision
  AND storage_schema_version = :expectedSchemaVersion
RETURNING row_revision;
~~~

In real code, use your driver's **parameter binding**. If named parameter syntax with casts is unsupported by the driver, adapt placeholder syntax or `CAST(... AS jsonb)` accordingly. Never concatenate raw JSON into SQL strings.

Interpretation:

- 1 row updated → at atomic update time, revision/version matched expectations.
- 0 rows updated → data changed, was deleted, or version mismatched; **do not** count migration as successful.
- On conflict, re-read the current row: if already valid V3, **skip**; if still legacy, retry within budget.
- If writing emits events/checkpoints, wrap consistent changes in a transaction.

**CAS does not replace business logic.** For an "add one completed lesson" request, on conflict recompute the action against the fresh state instead of resubmitting the stale payload with the new revision.

### 12.3. Legacy Storage Without a Revision Column?

If a legacy table lacks `row_revision`, you cannot assume revision 0 and rewrite concurrently alongside active writers. Options include:

- Adding metadata columns first in a safe migration step.
- Using appropriate transactions/locking during conversion.
- Comparing against prior payload/checksum in `UPDATE` predicates when reliable.
- Briefly pausing writers or using single-owner migration for CAS-incapable stores.

The right strategy depends on database isolation and concurrent write patterns. **Never create an illusion of safety using an application-side-only revision variable.**

## 13. Crash-Resumable Batched Backfills

With millions of V1/V2 historical records, a job migrating everything to V3 must not load all payloads into RAM.

~~~text
Backfill job
  |
  +-> pick defined snapshot/scan window
  |
  +-> fetch batch of N rows by keyset cursor
  |
  +-> per row: dispatch reader -> canonical -> writer V3
  |
  +-> conditional update on rowRevision/version
  |
  +-> commit checkpoint + metrics
  |
  '--> next batch until done
~~~

### 13.1. Keyset Cursors and Source Consistency

For example, scan by `(course_id, learner_id)` or a monotonically increasing ID. Offset pagination on live tables with inserts/deletes can miss or duplicate rows. Keyset pagination reduces that issue yet **does not create a consistent snapshot on its own**.

Decide upfront:

- Scan a point-in-time DB snapshot, or scan a live table with CAS?
- Will newly created records during migration be written as V3 by new writers, or require re-scanning?
- If an old row updates to V3 before the migrator reaches it, how is it skipped?
- How are deletions, tombstones, or key changes handled?

A common pattern is enabling **V3 writers first**, then backfilling legacy rows; upon completion, verify **remaining legacy row counts** rather than trusting that reaching the end of the cursor means done.

### 13.2. Idempotent Per-Row Pseudocode

~~~typescript
type StoredRow = Readonly<{
  key: string;
  storageSchemaVersion: number;
  rowRevision: bigint;
  payloadJson: string;
}>;

interface ProgressStore {
  listLegacyAfter(cursor: string | null, limit: number):
    Promise<readonly StoredRow[]>;

  // Atomic compare-and-swap: returns true only if write succeeded.
  replaceIfUnchanged(input: {
    key: string;
    expectedSchemaVersion: number;
    expectedRowRevision: bigint;
    newPayloadJson: string;
    newSchemaVersion: 3;
  }): Promise<boolean>;
}

async function migrateOne(
  store: ProgressStore, row: StoredRow
): Promise<"MIGRATED" | "SKIPPED" | "CONFLICT"> {
  if (row.storageSchemaVersion === 3) return "SKIPPED";

  const decoded = readAnyJson(row.payloadJson);
  if (decoded.sourceSchemaVersion !== row.storageSchemaVersion) {
    throw new Error("ENVELOPE_PAYLOAD_VERSION_MISMATCH");
  }

  // Encode only to V3; never fabricate revision/timestamp.
  const outputJson = writeV3(decoded.data);
  const changed = await store.replaceIfUnchanged({
    key: row.key,
    expectedSchemaVersion: row.storageSchemaVersion,
    expectedRowRevision: row.rowRevision,
    newPayloadJson: outputJson,
    newSchemaVersion: 3
  });
  return changed ? "MIGRATED" : "CONFLICT";
}
~~~

This is **storage-interface pseudocode**, not a runnable DB library. Callers must verify `row.key` matches payload keys before updating, use prepared statements, manage transactions, enforce retry budgets, and bound resources.

**Idempotency note:** a successful first run turns the row into V3; a rerun sees V3 and skips. Crashing after DB commit but before acknowledgment duplicates no business effects on rerun. Avoid emitting "progress changed" business events solely due to **format** changes; if emitting migration events, use distinct event types with outbox/dedup.

### 13.3. Advancing a Checkpoint Does Not Mean Every Row Succeeded

If a 1,000-row batch yields 998 successes, 1 conflict, and 1 invalid row:

~~~text
batch 1000:
  migrated = 998
  conflict = 1
  quarantined = 1
  scanned = 1000
~~~

You can checkpoint "scanned up to key X" **only if** conflict/quarantine states are durably recorded, or a follow-up scan ensures unfinished rows are never dropped. Advancing a cursor while discarding failing rows lets a system claim completion while old data remains.

Options:

1. Do not advance the checkpoint past incomplete batches.
2. Write durable retry/quarantine entries for problematic rows alongside the checkpoint in an appropriate transaction.
3. Let the cursor advance, backed by a **reconciliation pass** checking remaining legacy counts and resolving leftovers.

**No single policy fits every database**; what is mandatory is proving zero lost rows and safe crash recovery.

## 14. Choosing Eager Migration, Lazy Migration, or Read-Time Conversion

| Strategy | Approach | Pros | Trade-offs / risks |
|---|---|---|---|
| **Read adapter only** | Keep legacy raw, normalize on read | Zero bulk write load | Old readers must live longer |
| **Eager backfill** | Job scans and rewrites in batches | Faster convergence | DB I/O, locks, backups, ops overhead |
| **Migrate on access** | Rewrite controlledly when a row is read | Converts only hot rows | Read path gains side effects and races |
| **Migrate on business write** | Write new format when entity mutates | Minimal pure-migration work | Cold rows remain on old versions |
| **New store / dual read** | Write V3 to new store, fallback read old | Clean rollback/reconciliation | Syncing two stores, cutover, ownership |

### 14.1. How to Choose?

- Small dataset needing quick retirement of old adapters: eager migration in a maintenance window can work.
- Massive cold datasets rarely read: read adapters or selective migration can be far cheaper.
- Systems required to keep historical audit/events intact: typically **do not rewrite immutable events**; upcast on read.
- Concurrent multi-version writers: deploy reader support first, control writer cutover, then migrate.
- Lossy conversions: retain legacy/raw data or enrich with evidence rather than writing V3 with fabricated values.

### 14.2. How Far Can Rollback Reach?

When backfill overwrites old records, rolling back code to a release **unable to read V3** can break the system. Rollback plans must include V3-capable readers, original backups, or proven reverse migrations—not just a container rollback command.

If V3 carries data unrepresentable in V2 (such as revisions past safe integers), **downcasting V3 → V2 loses data**. Never promise simple data rollback by flipping `schemaVersion` backward.

## 15. Safe Rollout via Expand → Migrate → Contract

A phased roadmap:

1. **Expand readers:** ship consumers able to read V1, V2, and V3. Do not enable V3 writers before required consumers are updated.
2. **Verify compatibility:** run golden fixtures and watch decode/unknown-version error rates. Test restoring old backups.
3. **Enable V3 writers:** all new records and valid updates emit canonical V3. Block write paths from creating new V1/V2.
4. **Backfill in bounded batches:** use CAS, checkpoints, quarantine, and throughput caps to protect production traffic.
5. **Reconcile:** scan/count remaining V1/V2 records, verify checksums/field semantics, and confirm zero lost rows.
6. **Contract:** drop old readers only after accounting for retention, backups, event replays, batch exports, disaster recovery, and all dependent consumers.

The linchpin is **deployment order**. During rolling deployments, multiple app versions run concurrently. If writers emit V3 while consumers still know only V2, new data breaks consumers even when V3 code is bug-free.

### 15.1. Producer/Consumer Version Matrix

| Producer / Consumer | Reads V1/V2 only | Reads V1/V2/V3 |
|---|---|---|
| Writes V1/V2 only | Compatible within old scope | Compatible |
| Writes V3 only | **Incompatible** | Compatible |

This is why new decoders ship **before** switching writers, or a boundary translation layer shields unupgraded consumers.

### 15.2. Dual-Write Does Not Guarantee Consistency Automatically

During storage migrations, you may want to write both old and new tables. Simply doing:

~~~text
write old DB -> success
write new DB -> timeout
~~~

leaves both out of sync. Use transactions when sharing one atomic commit boundary, or outbox/event-driven replication, dedup, and reconciliation across separate stores.

Never treat having **two records** as high availability; two unsynchronized sources of truth create harder-to-detect bugs.

## 16. Cases Requiring Retention of Original Data

Not every change works safely with `decode(old) → canonical → encode(new)`. Some cases require keeping **raw payloads** or out-of-band metadata.

### 16.1. Digital Signatures and Exact Bytes

Two JSON texts can represent the same object while differing in field order or whitespace:

~~~json
{"courseId":"C","learnerId":"L"}
~~~

~~~json
{ "learnerId": "L", "courseId": "C" }
~~~

Decoding and re-encoding alters bytes, invalidating original checksums/signatures. For signed documents/events, keep **raw bytes** for verification and derive normalized objects separately for computation; never assume `JSON.stringify` produces language-independent canonical bytes.

### 16.2. Unknown Fields Meaningful to Other Systems

If Service A's canonical model intentionally omits Service B's fields, A reading and rewriting **deletes B's fields**. That is safe only if the contract gives A full payload ownership and allows dropping unknown fields.

If **round-trip preservation** is required:

- Keep an extension-fields bag with clear namespace, validation, and lifetime rules.
- Or keep raw payloads and let the owning service perform rewrites.
- Or reject migration until preserved fields are known.

Never blindly spread `...rawObject` on untrusted data to preserve fields: it enables schema injection and data leaks. Preservation requires **allowlists and ownership**.

### 16.3. Immutable Event Logs

Event sourcing treats recorded events as immutable historical facts:

~~~text
Event v1 stored permanently
  -> upcast v1 on consumption
  -> canonical aggregate state
  -> emit NEW event v3 for future changes
~~~

Do not rewrite all old events to V3 if doing so breaks audits, signatures, replay semantics, or stream offsets. Event schemas can evolve independently of snapshot/aggregate schemas under separate version policies.

### 16.4. Evolving Temporal and Unit Data

An old record stores `deadline` in local time without a timezone. Converting to UTC ISO cannot be done accurately without knowing the timezone and DST rules at that date. Never slap `Z` on arbitrarily and declare historical instants accurate.

Similarly, converting currency units (major → minor) or floats → decimals requires evaluating rounding and unrepresentable values. Such migrations require **domain-preservation proofs**, not just type and name swaps.

## 17. Quarantine, Structured Errors, and Resumability

When a few records out of millions fail to decode, separate **data errors** from **infrastructure errors**:

| Error class | Example | Typical action |
|---|---|---|
| `INVALID_JSON` | Malformed syntax | Quarantine/human review |
| `UNSUPPORTED_SCHEMA_VERSION` | V0 or V4 lacking a decoder | Route to owner, do not guess |
| `INVALID_DOMAIN_VALUE` | `completed > total` | Inspect source, do not clamp |
| `UNRESOLVABLE_HISTORY` | Needs lesson IDs while V1 has count only | Wait for enrichment/business decision |
| `CONFLICT` | CAS missed due to row edit | Re-read, skip, or bounded retry |
| `TRANSIENT_STORAGE_ERROR` | Timeout/connection reset | Retry with backoff and budget |
| `AUTHORIZATION_ERROR` | Job lacks tenant permission | Stop/investigate, do not retry forever |
| `OUT_OF_RESOURCES` | Memory, disk, queue saturated | Lower concurrency, bound batches |

### 17.1. Do Not Use One Error Shape for Everything

~~~typescript
type MigrationOutcome =
  | { kind: "migrated"; key: string }
  | { kind: "alreadyCurrent"; key: string }
  | { kind: "conflict"; key: string }
  | { kind: "quarantined"; key: string; reasonCode: string };
~~~

Using a **tagged union** models valid outcomes cleanly instead of combining `success: boolean` with nullable fields. This fits DOP well: each branch carries only its relevant data.

### 17.2. Minimal Quarantine Record

An error record needs enough context to investigate without leaking secrets:

~~~text
jobId
sourceType / sourceId
sourceOffset or rowKey
expectedSchemaVersion
observedSchemaVersion (if readable)
reasonCode
payloadHash
firstSeenAt / lastSeenAt
attemptCount
resolutionStatus
~~~

`payloadHash` aids correlation without replacing protected raw storage needed for investigation. Raw payloads can contain PII or secrets, so keep them in an access-controlled store with retention limits rather than raw logs or metric labels.

### 17.3. Retries Are Not for Structural Errors

JSON missing `courseId` will not magically become valid after 1,000 retries. Separate:

- **Permanent:** schema/invariant failures → quarantine per policy.
- **Transient:** DB timeouts, 429s, network blips → retry with backoff, jitter, and budget.
- **Concurrency conflicts:** re-read and re-evaluate versions; never blindly replay stale payloads.

If a job must halt on any error, fail fast or pause per partition. If partial success is allowed, define **completion**: "99.9% done" differs from "100% of data is on V3."

## 18. Monitoring Progress and Proving Migration Completion

Metrics to track:

| Metric | Meaning |
|---|---|
| `read_count{schemaVersion}` | Actual input version distribution |
| `write_count{schemaVersion}` | Detect old writers still emitting V1/V2 |
| `legacy_rows_remaining` | Rows still on V1/V2 |
| `migrated_rows` | Rows converted successfully |
| `skipped_current_rows` | Rows already on V3 |
| `conflict_rows` | Contention between migrator and live writers |
| `quarantine_rows{reasonCode}` | Errors requiring investigation |
| `decode_latency_ms` | Adapter overhead |
| `backfill_rows_per_second` | Migration throughput |
| `read_error_rate` | Rate of undecodable records |
| `batch_memory_bytes` | Worker/queue memory per batch |

Never put `learnerId` or personal keys into metric labels, which creates unbounded cardinality and privacy exposure. Keep labels bounded to `schemaVersion`, `reasonCode`, and shard.

### 18.1. "Cursor Reached the End" Is Not Enough

To declare migration complete:

1. Zero remaining write paths emitting V1/V2.
2. Scan/reconciliation confirms `legacy_rows_remaining=0` (or documented, approved exceptions).
3. Quarantined/conflicted rows resolved or formally accepted raw per business policy.
4. Restoring old backups and replaying retained historical events tested.
5. Downstream consumers tested reading V3.
6. Rollback criteria or post-release recovery plans ready.

Dropping the V1 decoder from code merely because "the main table has no V1 rows" is premature if backup restores, exports, or event replays can reintroduce V1.

### 18.2. Define Clear Success Totals

Reports should distinguish:

~~~text
Scanned:       10,000,000
Migrated:       9,600,000
Already V3:      390,000
Conflict:            5,000
Quarantine:          5,000
Unresolved:         10,000
~~~

These numbers **merely illustrate a self-consistent summary**: 9,600,000 + 390,000 + 5,000 + 5,000 = 10,000,000 scanned, leaving 10,000 unresolved. Never report "scanned" as a substitute for "successfully migrated."

## 19. Performance: Direct Normalization, Caching, and Backfill Costs

Supporting multiple versions carries costs:

- Parsing and version detection.
- Per-version schema validation.
- Field renaming/type conversion and canonical construction.
- Database/storage reads and writes during migration.
- Allocations for intermediate DTOs, JSON strings/buffers, and copies.

### 19.1. Back-of-the-Envelope Cost Model

For `N` total rows, fraction `p_v` on version `v`, and average decode/normalize cost `t_v` per row:

\[
T_{\mathrm{decode}}
\approx N\sum_v p_v t_v.
\]

This idealized model omits queues, GC, caches, I/O, and row-size variance, yet prompts the right questions: which version dominates volume and which decoder is slowest?

For backfills, wall-clock time is usually bounded by **I/O and transaction throughput**, not decoder CPU. If each row carries a 2 KB payload and must be read and rewritten, traffic, WAL, and replication can surge; throttle to protect production workloads.

### 19.2. Avoid Unnecessary Materialized Upcaster Chains

Converting V1 to canonical via a chain might allocate:

~~~text
Raw V1 object
  -> temp V2
  -> temp V3
  -> canonical
~~~

A direct adapter can do:

~~~text
Raw V1 object -> canonical
~~~

The direct path reduces source-level intermediate objects and handles missing data cleanly, though real performance depends on JIT/runtime, parsers, payload shapes, and reuse frequency. Never sacrifice contract quality just to shave unmeasured temporary objects.

### 19.3. Columnar Layouts for Large Batches

Once versions normalize, analytics jobs can pack numeric fields into contiguous arrays:

~~~text
CanonicalProgress[]
       |
       v
completedLessons: int32[]
totalLessons:     int32[]
validity:         bitmap
~~~

Kernels computing ratios or aggregates can leverage locality, batching, and SIMD better than scattered objects. However, building SoA **incurs conversion overhead**, and vectorization depends on compilers/runtimes. When records are read once and serialized back to JSON, SoA packing may not pay off.

A DOP design typically keeps **logical canonical schemas** at service boundaries while choosing **physical layouts** per hot workload—never forcing one object layout everywhere.

### 19.4. Benchmark Two Separate Targets

**Measure decoders in isolation:** over identical V1/V2/V3 raw payloads, measure bytes/op, throughput, allocations, latency, and error rates.

**Measure end-to-end:** load → decode → normalize → compute → encode V3 → CAS/write → checkpoint, measuring throughput, replication lag, DB contention, peak memory, and wall time.

Never claim "50% faster migration" from a 50% faster decoder when DB writes and logs dominate total runtime.

## 20. Essential Tests for Read-Many / Write-Canonical

### 20.1. Per-Version Golden Fixtures

Store independently verifiable payloads:

| Fixture | Input | Expected canonical |
|---|---|---|
| `v1-basic` | `done_count=6,total_count=8` | completed=6, total=8, revision=null, updatedAt=null |
| `v2-revision` | revision number=4 | revision string="4" |
| `v3-large-revision` | revision="9007199254740993" | Preserves exact string |
| `v3-time` | valid UTC timestamp | Instant unchanged |
| `v1-zero` | 0/0 | Valid counts, no NaN |

Compare **field values** rather than object references or arbitrary stringified JSON, since equivalent objects may serialize with different key orders.

### 20.2. Property: Read Then Canonical Write

For any valid payload `x_v`:

\[
\operatorname{readV3}
(\operatorname{writeV3}(\operatorname{readV}(x_v)))
=
\operatorname{readV}(x_v).
\]

This represents a round-trip at the **canonical data level**, without requiring new bytes to match legacy bytes.

Additional property:

\[
\operatorname{writeV3}(
\operatorname{readV3}(\operatorname{writeV3}(c)))
\]

remains valid V3 wire for any valid canonical `c`. If serializers fix field order, tests can also check byte equality within one implementation, without assuming all languages produce identical JSON bytes.

### 20.3. Negative Cases

| Invalid data | Expected result |
|---|---|
| Missing `schemaVersion` | Reject |
| `schemaVersion=4` | UNSUPPORTED |
| V1 missing `done_count` | INVALID |
| V2 containing both `done_count` and `completedLessons` | Reject per strict policy |
| V2 revision not a safe integer | Reject |
| V3 revision as number instead of decimal string | Reject |
| V3 revision = `"0001"` | Reject non-canonical form |
| V3 revision exceeding signed 64-bit max | Reject |
| V3 `updatedAt` nonexistent calendar date | Reject |
| Negative completed or `completed > total` | Reject |
| Blank ID, malformed Unicode, or exceeding byte limit | Reject |
| Arbitrary field holding deep/oversized object | Reject via schema/size limits |
| Duplicate JSON keys (if forbidden by policy) | Rejected by token-level parser |
| Envelope metadata mismatched with payload version | Quarantine, do not rewrite |
| Payload key differs from DB row key | Reject, protect identity |

### 20.4. Concurrency and Fault-Injection Tests

Critical scenarios:

1. **Two workers migrating one row:** only one CAS succeeds; the other retries/skips without overwriting.
2. **Business write interleaving with backfill:** stale migrator never overwrites newer state.
3. **Commit succeeds but ACK drops:** retry neither duplicates side effects nor double-emits business events.
4. **Mid-batch crash:** checkpoints and per-row states enable resuming without skipped rows.
5. **Malformed row present:** quarantine preserves original data; job status reflects failures.
6. **Rolling deployment:** old readers never receive V3 payloads before upgrading.
7. **Restoring V1 backups:** running readers still support V1 or a restore/upcast pipeline handles it.
8. **Runaway backfill:** throttling/backpressure and metrics protect DB health.

### 20.5. Fuzzing Decoders

Generate type-mismatched JSON payloads, missing fields, huge numbers, broken Unicode, deeply nested objects, and extra keys. Fuzzers can assert:

~~~text
valid input   -> valid canonical or explicit error
invalid input -> never yields invariant-violating canonical
any input     -> never causes unbounded memory allocations
~~~

For network/file parsers, enforce byte and depth limits at the ingestion layer, not solely after `JSON.parse`.

## 21. Case Study: Upgrading Progress Data Under Live Traffic

A live system currently has:

- **80% V1 rows** in snake_case without payload revisions.
- **20% V2 rows** in camelCase with numeric JSON revisions.
- Two legacy API instances still capable of writing V2.
- A nightly reporting job scanning the entire table.
- An event service consuming payloads from a queue.
- New requirement: all **new writes** must use V3 with string revisions and UTC timestamps or explicit unknown.

You cannot simply deploy a V3 encoder and run a table-wide UPDATE. Execute in stages:

### Stage 1 — Lock Down Contracts and Prepare Fixtures

1. Verify V1 `done_count` truly shares semantics with V2 `completedLessons`.
2. Confirm whether V2 `sourceRevision` always stayed within safe integers.
3. Recognize `updatedAt` never existed in V1/V2; use `null`, never current time.
4. Agree on behavior for records lacking `schemaVersion` (in this example: reject).
5. Capture golden fixtures for V1/V2/V3, Unicode, huge `sourceRevision`, and invalid dates.
6. Ensure database row keys match normalized `(courseId, learnerId)` inside payloads.

### Stage 2 — Deploy Read Adapters While Writers Stay V2

Deploy readers handling V1/V2/V3 to APIs, reporting jobs, and queue consumers. Initially **do not change writers**. Canary, monitor decode latency and version errors.

If any consumer still supports only V2, upgrade it first or place a boundary adapter in front of it. Test HTTP GET against historical rows to verify zero DB mutations occur.

### Stage 3 — Switch Writers to V3

Once required consumers understand V3:

1. Disable all V2 write paths via controlled feature flags/cutover.
2. Route updates through `readAnyJson`, `apply`, then `writeV3`.
3. Enforce DB CAS using `row_revision` independently of `schemaVersion`.
4. Monitor `write_count{schemaVersion=2}`; if still rising, hunt down remaining legacy writers.
5. Leave historical events untouched; emit new events under policies matching their schema.

### Stage 4 — Backfill Remaining Legacy Rows

Scan V1/V2 in bounded batches. Each row flows through validate → canonical → `writeV3` → CAS. On conflict, re-read; skip if already V3. When payloads cannot map, quarantine with controlled reason codes.

Set throughput budgets so request latency and replication lag stay healthy. Maintain checkpoints, metrics, and retry lists.

### Stage 5 — Reconcile and Declare Complete

Look beyond "job finished" logs. Reconcile row counts by `schemaVersion`, open quarantine items, lingering old writers, downstream reports, and backup restores. Remove V1/V2 adapters only once retention and all consumers are confirmed clear.

**Target outcome:** business code uses only `CanonicalProgress`; all new writes are V3; historical data is migrated or retained under auditable rules; zero updates lost to races between migrators and live APIs.

## 22. Common Misconceptions and Design Bugs

| Misconception / bug | Consequence | Right approach |
|---|---|---|
| "Read broadly" means parsing any object | Malformed data slips through | Dispatch supported versions only, validate per schema |
| Missing V1 revision → assign 0 | Fabricates facts, collides with real revisions | Explicit nullable/unknown |
| Migration timestamp replaces business update time | Corrupts audits and derived data | Separate migration metadata |
| Renaming fields without checking semantics | Mis-maps units or meanings | Mapping table reviewed by domain owner |
| Source revision = schema version | Confuses data lifecycle with encoding | Separate fields and version kinds |
| Mandatory V1 → V2 even when V2 lacks nullable | Forces fake values | Direct-to-canonical or unknown-capable intermediate |
| Try decoders newest-to-oldest until one passes | Corrupted payloads get misclassified | Dispatch by explicit version discriminator |
| Drop unknown fields without a contract | Erases another service's extensions | Clear ownership and preservation policy |
| Always rewrite on GET | Hidden side effects, contention, I/O | Separate read normalization from migration |
| Increment row revision then write stale payload | Lost updates | CAS + re-read/recompute on conflict |
| Assume commit failed on timeout | Duplicate writes or events | Idempotency + durable state check |
| Offset pagination on mutating tables | Skips or duplicates rows | Keyset + snapshot/reconciliation |
| Checkpoint after skipping bad rows | False "done," silent data loss | Durable quarantine/retry + reconciliation |
| Delete old decoders once main table has no V1 | Backup restores and old replays fail | Account for retention and replay |
| Switch `long` to JSON number | Precision loss in JavaScript | Versioned decimal strings |
| Equate nullable with missing | Shifts semantics | Define each state explicitly |
| Build SQL by concatenating raw JSON | SQL injection, escaping bugs | Prepared statements |
| Force one canonical for every consumer blindly | Drops audit/specialized fields | Domain canonical + controlled wire/extension layers |
| Skip checking remaining legacy counts | Job ends with unfinished rows | Reconcile by `schemaVersion` |
| Benchmark decoder CPU alone | Misses WAL, locks, GC, and replicas | Benchmark end-to-end and I/O |
| Roll back solely by redeploying old build | Old build cannot read newly written data | Compatibility/backup/restore plan |

## 23. "Read-Many, Write-Canonical" Design Workflow

**Step 1 — Inventory versions.** List all schemas across DBs, files, backups, queues, and APIs; identify contract owners.

**Step 2 — Define the canonical semantic model.** Specify types business code needs, invariants, IDs, and "unknown" states.

**Step 3 — Write a per-field mapping table.** Mark pure renames, unit shifts, widening/narrowing, missing/null, derived fields, and unrecoverable data.

**Step 4 — Write versioned readers.** Each accepts untrusted inputs, validates version/fields/types/ranges, and returns fresh canonical values or structured errors.

**Step 5 — Write one canonical writer.** Takes validated canonical data and emits strictly the current schema version; keep source unions out of business logic.

**Step 6 — Preserve ownership boundaries.** Never mutate storage inside parsers; separate `sourceRevision` from `rowRevision`; preserve raw/provenance when needed.

**Step 7 — Design safe persistence.** CAS, transactions, idempotency, checkpoints, quarantine, retries, and event/backup policies.

**Step 8 — Run correctness tests.** Golden fixtures, semantic round-trips, negative cases, V3-only writers, concurrency, and cross-version compatibility.

**Step 9 — Roll out in order.** Readers first, writers second, bounded backfill, reconcile, and contract old readers last.

**Step 10 — Measure and monitor.** Track legacy row counts, errors, conflicts, latency, memory, and throughput; maintain rollback/restore runbooks.

## 24. Practice Exercises

### Exercise A — Designing a Mapping Table

A platform previously stored:

~~~json
{
  "schemaVersion": 1,
  "course_id": "C",
  "learner_id": "L",
  "done_count": 2,
  "total_count": 5
}
~~~

The new version requires `courseId`, `learnerId`, `completedLessons`, `totalLessons`, `sourceRevision`, and `updatedAt`. Write a per-field mapping table distinguishing what is known from what cannot be inferred.

**Passing criteria:** revision/timestamp from V1 become unknown/null without fabricating `0` or current time; counts checked for range and invariants.

### Exercise B — Versioned Decoder

Extend `readAnyJson` in Section 8 with V4 adding `completionPolicy: "strict" | "partial"`. Update schemas and tests; all V1–V3 inputs must still parse under their contracts. Add cases for V4 with an invalid policy type and V3 containing a V4 field.

**Passing criteria:** V4 decoder accepts only allowed variants; V3 with extra fields rejected under strict policy; no try-catch fallback to older versions.

### Exercise C — Large Integers and Nulls

Test V2 with `sourceRevision` above `Number.MAX_SAFE_INTEGER`, and V3 with `sourceRevision="9007199254740993"`. Then read V1 and write V3.

**Passing criteria:** invalid V2 rejected; V3 preserves exact string; V1 writes V3 with `revision=null` instead of inventing a revision.

### Exercise D — Upcaster Chain or Direct Adapter?

Schema V1 lacked `currency`; V2 added required `currency` (`"USD"` or `"VND"`); V3 allows unknown currency. Upcasting V1→V2→V3 forces fabricating currency.

**Task:** Propose a conversion path preserving historical truth, write expected canonical outputs, and explain when external enrichment is valid.

**Passing criteria:** never assign `"VND"` without evidence; direct-to-canonical or unknown-capable intermediate.

### Exercise E — Race Between API and Backfill

Given the sequence:

~~~text
Migrator reads rowRevision=41 (count=3, V1)
API reads rowRevision=41
API updates count=4, writes rowRevision=42, V3
Migrator attempts to write V3 count=3 with expectedRevision=41
~~~

Design the CAS `UPDATE`, handling for 0 affected rows, and final row state.

**Passing criteria:** `count=4` is never overwritten; migrator skips/re-reads rather than forcing `count=3`.

### Exercise F — Backfill With Crash and Quarantine

A 100-row batch has 95 valid, 3 conflicts, and 2 malformed payloads. After the 95 commit, the job crashes before saving the checkpoint.

Design resumption, checkpointing/retry tracking, quarantine, reconciliation, and idempotency. Describe the impact of losing an ACK after commit.

**Passing criteria:** neither malformed payload is lost, no duplicate side effects occur, and reaching cursor end is not treated as absolute success.

### Exercise G — Multi-Service Rollout Matrix

You have API A, reporting job B, queue consumer C, and restore job D. A writes V2; B/C read only V1/V2; D can restore V1 backups. Propose the upgrade order for readers, switching to V3 writers, backfilling, and retiring V1 decoders.

**Passing criteria:** no stage sends V3 to a consumer lacking V3 support; backups and replays are covered.

### Exercise H — Adapter Benchmark

Generate one million payloads: 60% V1, 30% V2, 10% V3. Measure two approaches: direct-to-canonical adapters versus materializing upcaster chains. Record throughput, allocated bytes, peak memory, and decode errors; then benchmark a job with CAS/writes against a test database.

**Passing criteria:** identical contracts and inputs; equivalent canonical outputs; no unmeasured speedup claims; explain microbenchmark vs. end-to-end differences.

### Exercise I — Uninferable New Field

A new schema replaces `completedLessons` (count) with `completedLessonIds` (set of IDs). For V1 containing only `done_count=3`, design a representation preserving missingness and an API policy when exact lesson IDs are requested.

**Passing criteria:** never fabricate IDs; distinguish summary views from complete domain facts; offer enrichment or explicit rejection.

## 25. Self-Assessment Checklist

- [ ] Distinguish `schemaVersion`, entity revision, event sequence, and business rule version.
- [ ] Explain **read many versions, write one canonical representation**.
- [ ] Keep business logic decoupled from the full `V1/V2/V3` union.
- [ ] Maintain a field mapping table with semantics, domains, and missingness.
- [ ] Never backfill ungrounded defaults into historical records.
- [ ] Distinguish missing, null, and zero per contract.
- [ ] Use explicit version discriminators instead of guessing decoders.
- [ ] Validate per version before constructing canonical values.
- [ ] Never treat TypeScript type assertions as runtime validation.
- [ ] Protect JavaScript large integers using decimal strings/`BigInt`.
- [ ] Never mutate IDs via arbitrary trimming, lowercasing, or normalization.
- [ ] Recognize when upcaster chains lose information.
- [ ] Writers emit only the current schema rather than regenerating legacy versions.
- [ ] Distinguish read normalization, business writes, and backfills.
- [ ] Never silently rewrite the DB on every GET.
- [ ] Distinguish persistence `rowRevision` from payload `sourceRevision`.
- [ ] Use CAS/transactions to prevent lost updates during parallel migration.
- [ ] Support idempotency and safe retries after ambiguous timeouts/commits.
- [ ] Use bounded batches, checkpoints, quarantine, and reconciliation.
- [ ] Understand code rollback differs from data-format rollback.
- [ ] Deploy new readers before new writers emit V3.
- [ ] Account for backups, exports, and event replays before retiring legacy readers.
- [ ] Retain raw/provenance when signatures, audits, or unowned fields apply.
- [ ] Maintain golden fixtures, round-trips, negative cases, and concurrency tests.
- [ ] Track metrics for legacy counts, conflicts, quarantine, latency, and peak memory.
- [ ] Measure isolated decoders and end-to-end jobs before optimizing layouts/allocations.

## Conclusion

**Reading multiple versions and writing a canonical representation** is a schema-convergence strategy: V1/V2/V3 data enters through dedicated validated readers, converts into **one canonical contract** shared by processing, and all new data exits through **one current-schema writer**. Above all, preserve **meaning**, not just field names or type-valid objects.

In DOP, this establishes clean data boundaries and decouples business logic from encoding/storage details. Still, migrating legacy data demands handling unknown facts, ownership, concurrent updates, transactions, checkpoints, multi-service compatibility, audits, and recovery. Write contracted readers and writers first, prove conversions never corrupt data, and only then execute staged backfills and workload-driven optimizations.

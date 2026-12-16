# Testing Constraints, Missing Data, and Wrong Types

## 1. Why Is Data Testing Part of DOP Design?

**Data Oriented Programming (DOP)** places data and data-processing contracts at the center. Instead of letting each object hide a piece of state and hoping method calls keep them consistent, we explicitly describe **what valid data looks like**, how data enters the system, and which transformations are permitted.

In an application, many bugs come not from wrong calculation formulas, but from inputs that **violate the contract**:

- Missing `learnerId`, yet the program still creates a record.
- `completedLessons="5"` (string) instead of integer 5.
- `totalLessons=0` while the completed-lessons list contains ID 1.
- The same lesson ID appears twice even though business rules require a unique set.
- The client sends `null`, yet the service silently replaces it with a default value.
- One worker mutates an array that another worker believes is an already-validated snapshot.
- The schema changed, yet tests only use new data, leaving millions of legacy records unreadable.

Testing these cases is how we verify **whether the data contract is actually enforced**, rather than merely checking whether the code throws an exception.

### Learning Objectives

After this lesson, you can:

1. Distinguish **structural constraints**, **type constraints**, **value domains**, and **cross-field constraints**.
2. Design tests for **missing fields**, `null`, `undefined`, empty values, `0`, and unknown fields.
3. Write decoders starting from `unknown`, without relying on TypeScript compile-time type assertions.
4. Test a dataset for unique ID sets, safe integers, and snapshots not mutated through aliases.
5. Apply test case tables, boundary values, partitioning, property-based testing, and metamorphic testing.
6. Test results, error codes, and **no side effects** when data is invalid.
7. Separate validation at boundaries, business transitions, persistence, and concurrency.
8. Organize a regression suite and measure validation cost without trading off correctness.

The main examples are written in **TypeScript** (running on a modern JavaScript runtime). Later sections include a **Java 17 record** example and database constraint comparison. This is a lesson on **testing**, not a slogan of "the more runtime checks the better": choose the right boundaries, the right contracts, and the right evidence.

## 2. Data Model Used Throughout the Lesson

Suppose a system stores a learner's progress in a course. A record received from API v1 has the shape:

~~~json
{
  "schemaVersion": 1,
  "courseId": "course-42",
  "learnerId": "learner-7",
  "totalLessons": 8,
  "completedLessonIds": [1, 3, 5],
  "status": "active",
  "sourceVersion": 4,
  "displayLabel": "Learning progress"
}
~~~

On wire v1, `displayLabel` is an **optional** field. The remaining fields are **required**. The canonical domain data after decoding:

~~~text
Progress
  courseId           : string, valid ID
  learnerId          : string, valid ID
  totalLessons       : integer 0..10_000
  completedLessonIds : sorted unique integer IDs, each ID 1..totalLessons
  status             : "active" | "archived"
  sourceVersion      : safe nonnegative integer
  displayLabel       : string | null

Derived:
  completedCount     = completedLessonIds.length
  completionBps      = totalLessons=0 ? 0 :
                       round(10000 * completedCount/totalLessons)
~~~

### 2.1. Published Validation Rules

| Field | Shape and Type Constraints | Value Domain Constraints |
|---|---|---|
| `schemaVersion` | JSON number, value 1 | Accepts only v1 |
| `courseId` | Required string | 1–128 **UTF-8 bytes**, not all whitespace, valid UTF-16 |
| `learnerId` | Required string | Same rules as `courseId` |
| `totalLessons` | JSON number, safe integer | 0–10,000 |
| `completedLessonIds` | Required array | Each element is an integer, 1..totalLessons, no duplicates |
| `status` | Required string | Only `"active"` or `"archived"` |
| `sourceVersion` | JSON number, safe integer | Non-negative |
| `displayLabel` | May be missing; if present, string or `null` | If string: non-blank, at most 80 UTF-8 bytes |

Additional rules:

- Fields outside the list above are rejected in the **v1 strict schema example**. This is an intentional choice; another protocol might ignore unknown fields for forward compatibility, but that must be tested.
- Each lesson ID is meaningful within **that exact course**. The lesson uses ID domain `1..totalLessons` for illustration; a real product can use arbitrary identifier IDs and check against the provided set of course lesson IDs.
- The input list may not be sorted. Canonical form stores a **sorted ascending copy** to ensure stable ordering when comparing results.
- Do not automatically lower-case or trim IDs; only **validate** and preserve the value. Changing identity requires a separate contract.
- Missing `displayLabel` or `displayLabel: null` in a **v1 create request** has the same meaning of "no label yet"; however, in **PATCH**, missing and `null` will have different meanings. We will test this separately.

### 2.2. Why Store an ID Set Instead of Just a Count?

If there were only `completedCount`, retrying a "complete lesson 3" command could increment the count again. Storing a unique ID set makes adding an already-completed lesson semantically idempotent:

~~~text
completed = [1, 3]
markComplete(3) -> [1, 3]  (unchanged)
markComplete(4) -> [1, 3, 4]
~~~

This yields stronger **property tests** than a few arithmetic examples: unique elements, count never exceeding total, and retries producing the same result.

## 3. Constraints Have Multiple Layers, and Tests Must Target the Right Layer

| Check Layer | Example | What Should Tests Verify? |
|---|---|---|
| **Syntax/transport** | Malformed JSON, oversized body | Parser rejects safely, enforces limits before parsing |
| **Schema/structure** | Missing `learnerId`, unknown field | Decoder does not return a domain value |
| **Runtime type** | `"8"` instead of number 8 | No disallowed implicit type coercion |
| **Value domain** | `totalLessons=-1`, version past safe integer | Catch boundary values |
| **Cross-field constraint** | Completed ID greater than total | Do not construct nonsensical state |
| **Ownership/snapshot** | Caller mutates original array after validation | Published data does not change |
| **Business transition** | Completing a lesson not belonging to the course | Action rejected / state unchanged |
| **Application/security** | Learner belongs to another tenant | Update disallowed even if schema is valid |
| **Persistence/concurrency** | Two requests with the same revision | CAS/transaction prevents lost updates |

Well-typed data **does not automatically grant permission** to be persisted, and a record valid today may be invalid in the context of another course. For example, lesson ID 3 is a valid number, yet does not necessarily belong to every course.

In DOP, it is usually good practice to place invariant checks **decidable solely from the passed data** in constructors/factories/decoders or pure functions, while placing checks requiring DB, identity, clock, and transactions at the application/persistence boundary. Thus unit tests do not need network/DB.

## 4. Designing a Test Matrix: Not Just the Happy Path

For each field, construct **equivalence classes**:

1. A few typical valid values.
2. Valid values at the **lower and upper boundaries**.
3. **Missing** field.
4. `null` value.
5. **Wrong types** (string, number, boolean, object, array).
6. **Out-of-range** or malformed values.
7. Values breaking **cross-field constraints**.

Example for `totalLessons`:

| Case | Input | Expected |
|---|---|---|
| Valid min | `0`, completed IDs = `[]` | PASS |
| Typical valid | `8` | PASS |
| Valid max | `10_000` | PASS |
| Below min | `-1` | REJECT |
| Above max | `10_001` | REJECT |
| Fractional | `2.5` | REJECT |
| String | `"8"` | REJECT |
| Null | `null` | REJECT |
| Boolean | `true` | REJECT |
| Missing field | No `totalLessons` | REJECT |
| Cross-field | `totalLessons=0`, completed IDs = `[1]` | REJECT |

These cases produce tests with **boundary evidence**. Testing 500 random numbers in the middle without testing `-1` or `10_001` can miss critical bugs.

### 4.1. Error Codes or Just Expecting Any Exception?

If a test only asserts "must throw any exception", it might PASS due to a `TypeError` from dereferencing `undefined`, rather than the validator actually catching the error.

You should use **stable error codes**:

~~~text
INVALID_JSON
JSON_TOO_LARGE
EXPECTED_OBJECT
UNSUPPORTED_SCHEMA_VERSION
UNKNOWN_OR_MISSING_FIELD
INVALID_ID
INVALID_COUNT
INVALID_LESSON_IDS
DUPLICATE_LESSON_ID
ID_OUT_OF_RANGE
INVALID_STATUS
INVALID_SOURCE_VERSION
INVALID_LABEL
~~~

Detailed error messages may change across versions; tests can assert `error.code` and public field/location properties. Do not include verbatim sensitive data in error messages returned to clients.

## 5. Missing, `null`, `undefined`, Empty, and `0` Are Different Cases

In JavaScript/TypeScript:

~~~typescript
const a = {};                            // missing "displayLabel"
const b = { displayLabel: undefined };   // own-property present, value undefined
const c = { displayLabel: null };        // null value
const d = { displayLabel: "" };          // empty string
const e = { displayLabel: "Label" };     // valid string
~~~

These values do not automatically carry the same semantics. On the JSON wire:

~~~typescript
JSON.stringify({ a: undefined, b: null });
// {"b":null}: undefined properties are omitted from the JSON object.
~~~

`JSON.parse` on a normal JSON object does not produce fields with value `undefined`. However, a **public validation function** can also be called directly with a JavaScript object, where an own-property with value `undefined` certainly exists.

### 5.1. A Concrete Policy for Create v1

In this lesson:

- Missing `displayLabel` → canonical `displayLabel=null`.
- `displayLabel=null` → canonical `displayLabel=null`.
- `displayLabel=""` or whitespace-only → **REJECT**.
- `displayLabel="Label"` → preserve content.
- Field `displayLabel` present with value `undefined` → **REJECT** if the decoder is called directly with an object; it is not a valid JSON value.
- Missing any **required** field → **REJECT**, never default to 0 or empty string.

This is the policy for **create commands**. Do not apply it verbatim to update requests.

### 5.2. PATCH: Missing Does Not Mean Delete

Given current state with `displayLabel="Progress"`:

~~~json
{"expectedVersion": 4}
~~~

Omitting `displayLabel` means **keep the label unchanged**.

~~~json
{"expectedVersion": 4, "displayLabel": null}
~~~

`null` means **clear the label**.

~~~json
{"expectedVersion": 4, "displayLabel": "Term 2"}
~~~

A valid string means **replace the label**.

Therefore, in PATCH do not use:

~~~typescript
// WRONG: lumps missing, null, "", false, 0 into the same branch.
const next = raw.displayLabel || current.displayLabel;
~~~

And also do not use `??` if `null` means **clear**:

~~~typescript
// WRONG under PATCH contract: null is treated as no change.
const next = raw.displayLabel ?? current.displayLabel;
~~~

You must check **own-property presence**:

~~~typescript
const present = Object.prototype.hasOwnProperty.call(
  raw, "displayLabel"
);
~~~

Only after knowing the field is present should you distinguish `null` from a valid string. This is a very common bug in partial-update APIs.

## 6. Wrong-Type Data: TypeScript Interfaces Do Not Replace Runtime Validation

A type assertion statement:

~~~typescript
type CountRequest = { totalLessons: number };
const raw = JSON.parse('{"totalLessons":"8"}') as CountRequest;
~~~

**Does not convert** the string `"8"` into the number 8. `as CountRequest` only tells the type checker to trust the author; at runtime JSON still holds a string. For instance, `raw.totalLessons + 1` can yield `"81"` instead of 9.

Similarly, implicit conversions:

~~~typescript
Number("");       // 0
Number(null);     // 0
Number(true);     // 1
Number("8");      // 8
~~~

are not necessarily permitted by the API contract. If the schema requires a **JSON number**, string/null/boolean values must be rejected, not auto-converted.

### 6.1. Integer Checks Are More Than `typeof x === "number"`

~~~typescript
typeof NaN;       // "number"
typeof Infinity;  // "number"
typeof 3.14;      // "number"
~~~

For counters:

- Check `typeof value === "number"`.
- Check `Number.isSafeInteger(value)`.
- Check explicit min/max bounds.
- Choose a policy for `-0`. This example **rejects -0** on direct object input so there is one canonical representation for 0.

In JSON, `NaN` and `Infinity` are not valid number literals, yet a JavaScript object can contain them. `JSON.stringify` turns them into `null` in many structures, so do not assume JSON serialize-then-parse will "sanitize" invalid numbers.

### 6.2. Number and Boolean Are Not Interchangeable

~~~json
{"totalLessons":true}
~~~

Must **REJECT**, even though JavaScript can convert `true` to 1. If the domain uses flags, declare a separate `boolean`; do not treat `"true"`, `1`, and `true` as the same unless the wire schema specifies it.

### 6.3. Long Strings: Measure Bytes or Character Length?

`"Đ"`, emojis, and many Unicode characters have a UTF-8 byte count different from Java's `String.length()` or JavaScript's `string.length` (which counts UTF-16 code units). If payload limits are specified in **bytes**, tests must include strings with multi-byte characters.

In particular, JavaScript strings can contain **lone surrogates** (invalid UTF-16). `TextEncoder` may substitute replacement characters when encoding; if IDs must not be silently altered, check well-formedness before encoding.

## 7. Cross-Field Constraints and Set Uniqueness

Individually valid fields do not guarantee the entire record is valid:

~~~json
{
  "totalLessons": 3,
  "completedLessonIds": [1, 2, 4]
}
~~~

Every element is a positive integer, yet ID 4 lies **outside a three-lesson course**.

~~~json
{
  "totalLessons": 3,
  "completedLessonIds": [1, 2, 2]
}
~~~

Every ID is in range, yet lesson 2 appears twice. The collection `[1,2,2]` violates uniqueness.

### 7.1. Testing Set Constraints

| Input | Result | Reason |
|---|---|---|
| `total=0, ids=[]` | PASS | Empty course |
| `total=3, ids=[3,1,2]` | PASS, canonical sort `[1,2,3]` | Input order is not part of set semantics |
| `total=3, ids=[1,2,2]` | REJECT | Duplicate |
| `total=3, ids=[0]` | REJECT | ID out of range |
| `total=3, ids=[4]` | REJECT | ID out of range |
| `total=3, ids=[1.2]` | REJECT | Non-integer |
| `total=3, ids=["1"]` | REJECT | Wrong type |
| `total=3, ids=[null]` | REJECT | Wrong type |
| `total=3, ids=[]` | PASS | No lessons completed yet |
| `total=3, ids=[1,2,3,4]` | REJECT | Element count exceeds total |

The rules "every ID is unique" and "ID belongs to course" are business constraints. Never silently call `new Set(ids)` to drop duplicates if the contract requires **detecting and reporting** a buggy producer.

### 7.2. Checking the Canonical Snapshot

After validation, the caller must not be able to mutate the internal list:

~~~text
caller mutable ids = [1,3]
   -> validate + copy + sort + freeze
   -> canonical ids = [1,3]
caller push(5)
   -> canonical ids remain [1,3]
~~~

A test that only checks output at creation time will miss **mutable alias** bugs. Tests must mutate the input after decoding (if the decoder accepts objects directly) and verify the snapshot remains unchanged. You do not need to clone everything recursively forever: copy the exact mutable collections that need isolation, while integer elements are immutable primitives.

## 8. Partitioning Tests by Value Combinations, Not Full Cartesian Products

Suppose there are 8 fields, each with 10 data classes: testing every combination would be `10^8` cases — generally infeasible and unnecessary.

A practical plan:

1. **At least one minimal test per constraint**: change exactly one field on a standard valid record.
2. **Boundary value analysis**: min−1, min, min+1, max−1, max, max+1.
3. **Pairwise** or critical combinations: e.g., `total=0` with `ids=[]` and `ids=[1]`.
4. **Cross-field invariants**: relationships across fields that cannot be caught by single-field tests.
5. **Property tests**: invariants holding across many generated inputs.
6. **Fuzzing malformed inputs**: targeting parsers/decoders and hard-to-predict corner cases.
7. **Regression tests** from real bugs: every production incident gets a reproducible fixture.

Do not use property tests as an excuse to skip small readable examples. **A clearly named boundary test** often explains the contract better than thousands of random values where a failure gives no obvious clue.

## 9. TypeScript Example: Decoder Validating Data Before Creating Domain Records

We build a decoder callable in two ways:

- `decodeProgressObject(value: unknown)`: used with a freshly parsed object or a JavaScript object passed by a caller.
- `decodeProgressJson(text: string)`: accepts JSON text, checks size and syntax, then calls the object decoder above.

Intended flow:

~~~text
untrusted JSON / unknown object
        |
        v
    schema checks
        |
        v
  type and range checks
        |
        v
cross-field + uniqueness checks
        |
        v
copy / sort / freeze
        |
        v
    Progress canonical
~~~

### 9.1. Domain Types and Errors with Stable Codes

The TypeScript snippets in sections 9–12 can be combined **in order** into a single file `progressValidationDemo.ts`; they share the same function/type names:

~~~typescript
type ProgressStatus = "active" | "archived";

type Progress = Readonly<{
  courseId: string;
  learnerId: string;
  totalLessons: number;
  completedLessonIds: readonly number[];
  status: ProgressStatus;
  sourceVersion: number;
  displayLabel: string | null;
}>;

class DataContractError extends Error {
  constructor(
    public readonly code: string,
    public readonly field?: string
  ) {
    super(field === undefined ? code : code + ":" + field);
    this.name = "DataContractError";
  }
}

const MAX_JSON_BYTES = 16 * 1024;
const MAX_ID_BYTES = 128;
const MAX_LABEL_BYTES = 80;
const MAX_LESSONS = 10_000;
const encoder = new TextEncoder();

const REQUIRED_FIELDS = [
  "schemaVersion", "courseId", "learnerId",
  "totalLessons", "completedLessonIds",
  "status", "sourceVersion"
] as const;

const ALLOWED_FIELDS = [
  ...REQUIRED_FIELDS, "displayLabel"
] as const;
~~~

Type `Progress` declares the ID list as `readonly number[]` so external TypeScript code cannot call `push` through a type-checked variable. Yet `readonly` **provides no runtime protection**. We will copy and `Object.freeze` both the array and the canonical object.

### 9.2. Helpers That Do Not Coerce Types

~~~typescript
function isPlainRecord(
  value: unknown
): value is Record<string, unknown> {
  if (typeof value !== "object" ||
      value === null ||
      Array.isArray(value)) {
    return false;
  }
  const proto = Object.getPrototypeOf(value);
  return proto === Object.prototype || proto === null;
}

function hasOwn(object: object, key: string): boolean {
  return Object.prototype.hasOwnProperty.call(object, key);
}

function isWellFormedUtf16(value: string): boolean {
  for (let i = 0; i < value.length; i++) {
    const unit = value.charCodeAt(i);
    if (unit >= 0xd800 && unit <= 0xdbff) {
      if (i + 1 >= value.length) return false;
      const next = value.charCodeAt(++i);
      if (next < 0xdc00 || next > 0xdfff) return false;
    } else if (unit >= 0xdc00 && unit <= 0xdfff) {
      return false;
    }
  }
  return true;
}

function requireText(
  value: unknown, field: string, maxBytes: number
): string {
  if (typeof value !== "string" ||
      value.trim().length === 0 ||
      !isWellFormedUtf16(value) ||
      encoder.encode(value).byteLength > maxBytes) {
    throw new DataContractError(
      field === "displayLabel" ? "INVALID_LABEL" : "INVALID_ID",
      field
    );
  }
  // Validation differs from normalization: do not trim/lowercase ID.
  return value;
}

function requireInteger(
  value: unknown, field: string, max: number
): number {
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) ||
      Object.is(value, -0) ||
      value < 0 || value > max) {
    throw new DataContractError(
      field === "sourceVersion"
        ? "INVALID_SOURCE_VERSION"
        : "INVALID_COUNT",
      field
    );
  }
  return value;
}

function requireStatus(value: unknown): ProgressStatus {
  if (value !== "active" && value !== "archived") {
    throw new DataContractError("INVALID_STATUS", "status");
  }
  return value;
}

function requireLabel(value: unknown): string | null {
  if (value === null) return null;
  return requireText(value, "displayLabel", MAX_LABEL_BYTES);
}

function requireExactFields(
  raw: Record<string, unknown>
): void {
  for (const key of REQUIRED_FIELDS) {
    if (!hasOwn(raw, key)) {
      throw new DataContractError(
        "UNKNOWN_OR_MISSING_FIELD", key
      );
    }
  }
  for (const key of Object.keys(raw)) {
    if (!(ALLOWED_FIELDS as readonly string[]).includes(key)) {
      throw new DataContractError(
        "UNKNOWN_OR_MISSING_FIELD", key
      );
    }
  }
}
~~~

Explaining a few design choices relevant to testing:

- `isPlainRecord` rejects `null`, arrays, class instances, or `Date` as input. If the app needs to support framework objects, define an explicit converter instead of arbitrarily loosening the validator.
- `hasOwn` distinguishes a field **present on the payload itself** from fields inherited via prototypes.
- `requireInteger` checks **safe integer**, min/max, and explicitly rejects `-0` to avoid two representations for 0 on direct object calls.
- `requireText` checks **UTF-8 byte length** and invalid surrogates. `trim()` is used solely to detect blank strings; the returned value is **not trimmed**, avoiding altering identity.
- `requireExactFields` allows the optional field `displayLabel`, while rejecting unknown fields. Do not loop to copy every field blindly into the canonical object.

### 9.3. Checking the ID Set and Building an Immutable Snapshot

~~~typescript
function requireCompletedIds(
  value: unknown, totalLessons: number
): readonly number[] {
  if (!Array.isArray(value) ||
      value.length > totalLessons) {
    throw new DataContractError(
      "INVALID_LESSON_IDS", "completedLessonIds"
    );
  }

  const seen = new Set<number>();
  const copy: number[] = [];
  for (const rawId of value) {
    if (typeof rawId !== "number" ||
        !Number.isSafeInteger(rawId) ||
        Object.is(rawId, -0) ||
        rawId < 1 || rawId > totalLessons) {
      throw new DataContractError(
        "ID_OUT_OF_RANGE", "completedLessonIds"
      );
    }
    if (seen.has(rawId)) {
      throw new DataContractError(
        "DUPLICATE_LESSON_ID", "completedLessonIds"
      );
    }
    seen.add(rawId);
    copy.push(rawId);
  }

  copy.sort((a, b) => a - b);
  return Object.freeze(copy);
}

function decodeProgressObject(value: unknown): Progress {
  if (!isPlainRecord(value)) {
    throw new DataContractError("EXPECTED_OBJECT");
  }
  const raw = value;

  if (raw.schemaVersion !== 1) {
    throw new DataContractError(
      "UNSUPPORTED_SCHEMA_VERSION", "schemaVersion"
    );
  }
  requireExactFields(raw);

  const courseId = requireText(
    raw.courseId, "courseId", MAX_ID_BYTES
  );
  const learnerId = requireText(
    raw.learnerId, "learnerId", MAX_ID_BYTES
  );
  const totalLessons = requireInteger(
    raw.totalLessons, "totalLessons", MAX_LESSONS
  );
  const completedLessonIds = requireCompletedIds(
    raw.completedLessonIds, totalLessons
  );
  const status = requireStatus(raw.status);
  const sourceVersion = requireInteger(
    raw.sourceVersion,
    "sourceVersion",
    Number.MAX_SAFE_INTEGER
  );

  // Optional field: missing differs from own property = undefined.
  const displayLabel = hasOwn(raw, "displayLabel")
    ? requireLabel(raw.displayLabel)
    : null;

  return Object.freeze({
    courseId, learnerId, totalLessons,
    completedLessonIds, status, sourceVersion,
    displayLabel
  });
}

function decodeProgressJson(text: string): Progress {
  if (encoder.encode(text).byteLength > MAX_JSON_BYTES) {
    throw new DataContractError("JSON_TOO_LARGE");
  }
  let parsed: unknown;
  try {
    parsed = JSON.parse(text) as unknown;
  } catch {
    throw new DataContractError("INVALID_JSON");
  }
  return decodeProgressObject(parsed);
}
~~~

Points to remember:

1. Both ID fields must be valid before creating `Progress`.
2. Check `totalLessons` before verifying completed lesson IDs, because the ID domain depends on the total lesson count.
3. If the array is too long or contains an out-of-range ID, the decoder **rejects** rather than truncating, clamping, or dropping elements.
4. Sort a **copy** of the array, never mutating the input array. Freeze the canonical object after building it completely.
5. `decodeProgressJson` checks the size of the **string already in RAM**. The server still needs HTTP/file body size limits **before loading into RAM**.
6. Standard `JSON.parse` cannot report duplicate JSON object keys overwritten during parsing. If the protocol forbids duplicate keys, use a parser that checks at the token level.
7. Two records with the same ID set in different JSON orders produce the same sorted canonical list, allowing tests to compare by semantics rather than input order.

### 9.4. Limitations of This Decoder

This is an example for the **specific v1 schema**, not a general validator for arbitrary objects. It does not check conditions requiring a DB such as tenant access permissions or whether a lesson actually exists. Nor does it enforce a nested JSON depth limit prior to parsing; since the payload mainly consists of scalars and a short array, byte limits and schema checks help but **do not replace** resource limits at the parser/transport layer.

If JavaScript records created with side-effecting getters, proxies, or custom prototypes must be accepted, the decoder needs a separate policy; the current example targets plain JSON-like data objects without hidden computation on field reads.

## 10. A Test Harness Runnable Without a Test Framework

For easy comparison by learners, we write a few small helpers. In a real project, these can be replaced with Vitest/Jest/`node:test`, while keeping the test semantics intact.

~~~typescript
function expectValid(
  input: unknown, check?: (p: Progress) => void
): void {
  const p = decodeProgressObject(input);
  if (check) check(p);
}

function expectInvalid(
  input: unknown, expectedCode: string
): void {
  try {
    decodeProgressObject(input);
    throw new Error("EXPECTED_REJECTION");
  } catch (error) {
    if (!(error instanceof DataContractError) ||
        error.code !== expectedCode) {
      throw error;
    }
  }
}

function check(condition: boolean, message: string): void {
  if (!condition) throw new Error("ASSERT_FAILED:" + message);
}

const validInput = {
  schemaVersion: 1,
  courseId: "course-42",
  learnerId: "learner-7",
  totalLessons: 8,
  completedLessonIds: [1, 3, 5],
  status: "active",
  sourceVersion: 4,
  displayLabel: "Learning progress"
};

expectValid(validInput, p => {
  check(p.completedLessonIds.join(",") === "1,3,5", "IDs");
  check(p.displayLabel === "Learning progress", "label");
});

const invalidCases: Array<{
  name: string;
  input: unknown;
  code: string;
}> = [
  {
    name: "missing required learnerId",
    input: (() => {
      const { learnerId: unused, ...rest } = validInput;
      return rest;
    })(),
    code: "UNKNOWN_OR_MISSING_FIELD"
  },
  {
    name: "null total",
    input: { ...validInput, totalLessons: null },
    code: "INVALID_COUNT"
  },
  {
    name: "numeric string",
    input: { ...validInput, totalLessons: "8" },
    code: "INVALID_COUNT"
  },
  {
    name: "boolean is not a count",
    input: { ...validInput, totalLessons: true },
    code: "INVALID_COUNT"
  },
  {
    name: "fractional total",
    input: { ...validInput, totalLessons: 2.5 },
    code: "INVALID_COUNT"
  },
  {
    name: "over maximum",
    input: { ...validInput, totalLessons: 10_001 },
    code: "INVALID_COUNT"
  },
  {
    name: "duplicate completed ID",
    input: { ...validInput, completedLessonIds: [1, 1, 3] },
    code: "DUPLICATE_LESSON_ID"
  },
  {
    name: "out-of-range ID",
    input: { ...validInput, completedLessonIds: [1, 9] },
    code: "ID_OUT_OF_RANGE"
  },
  {
    name: "ID item has wrong type",
    input: { ...validInput, completedLessonIds: ["1"] },
    code: "ID_OUT_OF_RANGE"
  },
  {
    name: "unknown field",
    input: { ...validInput, role: "admin" },
    code: "UNKNOWN_OR_MISSING_FIELD"
  },
  {
    name: "optional field is undefined",
    input: { ...validInput, displayLabel: undefined },
    code: "INVALID_LABEL"
  },
  {
    name: "blank learnerId",
    input: { ...validInput, learnerId: "  " },
    code: "INVALID_ID"
  },
  {
    name: "invalid source version",
    input: {
      ...validInput,
      sourceVersion: Number.MAX_SAFE_INTEGER + 2
    },
    code: "INVALID_SOURCE_VERSION"
  },
  {
    name: "unknown status",
    input: { ...validInput, status: "paused" },
    code: "INVALID_STATUS"
  }
];

for (const c of invalidCases) {
  expectInvalid(c.input, c.code);
}

expectValid({
  ...validInput,
  totalLessons: 0,
  completedLessonIds: [],
  displayLabel: null
});

expectValid({
  ...validInput,
  totalLessons: MAX_LESSONS,
  completedLessonIds: [10_000, 1, 3]
}, p => {
  check(p.completedLessonIds.join(",") === "1,3,10000",
        "canonical sorting");
});

const before = validInput.completedLessonIds.slice();
const snapshot = decodeProgressObject(validInput);
validInput.completedLessonIds.push(7);
check(snapshot.completedLessonIds.join(",") === "1,3,5",
      "caller mutation leaked into snapshot");
validInput.completedLessonIds.splice(
  0, validInput.completedLessonIds.length, ...before
);

check(Object.isFrozen(snapshot), "record not frozen");
check(Object.isFrozen(snapshot.completedLessonIds),
      "IDs array not frozen");

console.log("PASS: validation, missing, wrong types, aliases");
~~~

### 10.1. Running the Example

Place sections 9.1–9.3 and 10 into the same file in order, and compile with TypeScript including the DOM library for `TextEncoder`:

~~~bash
tsc --target ES2022 --lib ES2022,DOM \
  --module commonjs progressValidationDemo.ts
node progressValidationDemo.js
~~~

Expected output:

~~~text
PASS: validation, missing, wrong types, aliases
~~~

These tests are **runnable illustrations**, not execution results claimed by the article. In production, configure an appropriate test runner/CI and add the cases below.

### 10.2. A Good Test Suite Must Also Check Valid Boundary Inputs

Do not write only REJECT tests. Test:

- `totalLessons=0` with an empty list.
- `totalLessons=10_000` and last ID = 10,000.
- `sourceVersion=0` and `Number.MAX_SAFE_INTEGER`.
- `displayLabel` **missing** or `null` (both valid in create v1).
- Out-of-order yet valid ID array → canonical sorting works correctly.
- Valid Unicode ID with byte length right at the threshold, not auto-normalized.

This prevents an **overly strict** validator from rejecting valid data while tests only confirm bad data is rejected.

## 11. Testing PATCH: Partial Updates While Preserving Missing/Null Semantics

A PATCH that only updates the label must distinguish three states:

~~~typescript
type LabelChange =
  | Readonly<{ kind: "keep" }>
  | Readonly<{ kind: "set"; value: string | null }>;

type LabelPatch = Readonly<{
  expectedVersion: number;
  change: LabelChange;
}>;

function decodeLabelPatch(value: unknown): LabelPatch {
  if (!isPlainRecord(value)) {
    throw new DataContractError("EXPECTED_OBJECT");
  }
  for (const key of Object.keys(value)) {
    if (key !== "expectedVersion" && key !== "displayLabel") {
      throw new DataContractError(
        "UNKNOWN_OR_MISSING_FIELD", key
      );
    }
  }
  if (!hasOwn(value, "expectedVersion")) {
    throw new DataContractError(
      "UNKNOWN_OR_MISSING_FIELD", "expectedVersion"
    );
  }
  const expectedVersion = requireInteger(
    value.expectedVersion, "sourceVersion",
    Number.MAX_SAFE_INTEGER
  );
  if (!hasOwn(value, "displayLabel")) {
    return { expectedVersion, change: { kind: "keep" } };
  }
  return {
    expectedVersion,
    change: {
      kind: "set", value: requireLabel(value.displayLabel)
    }
  };
}

function applyLabelPatch(
  current: Progress, patch: LabelPatch
): Progress {
  if (current.sourceVersion !== patch.expectedVersion) {
    throw new DataContractError("VERSION_CONFLICT");
  }
  if (patch.change.kind === "keep" ||
      current.displayLabel === patch.change.value) {
    return current;
  }
  // Do not increment sourceVersion here: revision is updated atomically
  // by the DB writer on commit. This remains a pure transition.
  return Object.freeze({
    ...current, displayLabel: patch.change.value
  });
}

const current = decodeProgressObject(validInput);
const kept = applyLabelPatch(
  current, decodeLabelPatch({ expectedVersion: 4 })
);
check(kept.displayLabel === current.displayLabel, "missing must keep");

const cleared = applyLabelPatch(
  current, decodeLabelPatch({
    expectedVersion: 4, displayLabel: null
  })
);
check(cleared.displayLabel === null, "null must clear");
check(current.displayLabel !== null, "old snapshot changed");

const changed = applyLabelPatch(
  current, decodeLabelPatch({
    expectedVersion: 4, displayLabel: "Term 2"
  })
);
check(changed.displayLabel === "Term 2", "set failed");

try {
  applyLabelPatch(
    current, decodeLabelPatch({
      expectedVersion: 3, displayLabel: null
    })
  );
  throw new Error("EXPECTED_CONFLICT");
} catch (e) {
  if (!(e instanceof DataContractError) ||
      e.code !== "VERSION_CONFLICT") throw e;
}
~~~

**Significance:** the same field has different presence rules between **create** and **PATCH**. Tests must derive from the operation contract, rather than using one "default null" helper for all requests.

### 11.1. Is an Empty PATCH Allowed?

For example, `decodeLabelPatch({ expectedVersion: 4 })` produces a **no-op** patch. This is a specific choice: the system allows a no-change command. Another API might require at least one field to modify and return `EMPTY_PATCH`. Both policies are valid if **published and tested**; do not let incidental language behavior decide.

### 11.2. Pure Transitions Do Not Replace Transactions

`applyLabelPatch` checks the snapshot version **in memory**. Two workers can still both read version 4 and both compute a new state. Only when the writer performs an atomic compare-and-set on version in the DB does the system prevent **lost updates**. Unit tests for transitions and concurrency tests for the repository belong to two different layers.

## 12. Testing State Transitions with Typed Actions

Some actions are better represented by a tagged union than by an object with many optional fields:

~~~typescript
type ProgressAction =
  | Readonly<{ kind: "markComplete"; lessonId: number }>
  | Readonly<{ kind: "clearCompleted" }>;

function applyAction(
  current: Progress, action: ProgressAction
): Progress {
  if (current.status === "archived") {
    throw new DataContractError("INVALID_TRANSITION");
  }
  if (action.kind === "clearCompleted") {
    if (current.completedLessonIds.length === 0) return current;
    return Object.freeze({
      ...current,
      completedLessonIds: Object.freeze([] as number[])
    });
  }

  const lessonId = action.lessonId;
  if (!Number.isSafeInteger(lessonId) ||
      lessonId < 1 || lessonId > current.totalLessons) {
    throw new DataContractError(
      "ID_OUT_OF_RANGE", "lessonId"
    );
  }
  if (current.completedLessonIds.includes(lessonId)) {
    return current;
  }
  const nextIds = [...current.completedLessonIds, lessonId];
  nextIds.sort((a, b) => a - b);
  return Object.freeze({
    ...current,
    completedLessonIds: Object.freeze(nextIds)
  });
}

const start = decodeProgressObject(validInput);
const once = applyAction(start, {
  kind: "markComplete", lessonId: 7
});
const twice = applyAction(once, {
  kind: "markComplete", lessonId: 7
});
check(twice === once, "same action must be idempotent");
check(start.completedLessonIds.join(",") === "1,3,5",
      "old snapshot mutated");
check(once.completedLessonIds.join(",") === "1,3,5,7",
      "markComplete result");

const clearedOnce = applyAction(once, { kind: "clearCompleted" });
check(clearedOnce.completedLessonIds.length === 0,
      "clearCompleted result");
~~~

Here the mutation of `nextIds` is **local** before publishing the immutable result; it does not mutate `current`. Since the input is treated as an already-validated domain value, we only check invariants affected by the action. For data from the network, `ProgressAction` must be **decoded from unknown** before calling `applyAction`; a TypeScript type alias is not a runtime validation boundary.

Properties worth testing:

- For valid actions, the output preserves all `Progress` invariants.
- `markComplete(id)` on a state that already contains `id` does not change the value (idempotent).
- Adding a new ID increases the count by exactly 1.
- After clearing, the list is empty, while course/learner/version/status remain intact.
- An invalid action or archived state must **not mutate the old state**.
- If two actions do not commute (e.g., clear and mark), never reorder them automatically just to batch faster.

## 13. Property-Based Testing: Checking Invariants Across Generated Data

**Example-based tests** verify concrete cases. **Property-based tests** state a law that must hold for *all* data within a described domain, then test many inputs generated from that domain.

Examples for `Progress`:

1. The number of completed IDs never exceeds `totalLessons`.
2. Every ID is an integer in `1..totalLessons`.
3. Each ID appears exactly once.
4. The canonical list is strictly increasing.
5. Encode → decode preserves the **canonical value**, provided the encoding format is lossless.
6. Adding an existing ID does not change the result.
7. Given the same ID set in different input orders, canonical outputs have identical content.

### 13.1. Generating Valid Data, Then Checking Properties

The example below uses a seeded deterministic generator to avoid external library dependencies. The goal is to illustrate the logic; in a large project, using a property-testing library capable of **shrinking** failing inputs is more useful.

~~~typescript
function seededRandom(seedValue: number): () => number {
  let seed = seedValue >>> 0;
  return () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed;
  };
}

function canonicalValueEqual(a: Progress, b: Progress): boolean {
  return a.courseId === b.courseId &&
    a.learnerId === b.learnerId &&
    a.totalLessons === b.totalLessons &&
    a.status === b.status &&
    a.sourceVersion === b.sourceVersion &&
    a.displayLabel === b.displayLabel &&
    a.completedLessonIds.length === b.completedLessonIds.length &&
    a.completedLessonIds.every(
      (id, i) => id === b.completedLessonIds[i]
    );
}

const nextRandom = seededRandom(20261213);
for (let iteration = 0; iteration < 1000; iteration++) {
  const total = nextRandom() % 101;
  const count = nextRandom() % (total + 1);
  const pool = Array.from(
    { length: total }, (_, i) => i + 1
  );

  // Fisher-Yates to get unique IDs in an arbitrary order.
  for (let i = pool.length - 1; i > 0; i--) {
    const j = nextRandom() % (i + 1);
    [pool[i], pool[j]] = [pool[j], pool[i]];
  }

  const raw = {
    schemaVersion: 1,
    courseId: "course-X",
    learnerId: "learner-" + iteration,
    totalLessons: total,
    completedLessonIds: pool.slice(0, count),
    status: "active",
    sourceVersion: iteration
  };
  const canonical = decodeProgressObject(raw);
  check(canonical.completedLessonIds.length === count,
        "count changed");
  check(canonical.completedLessonIds.every(
    (id, i, ids) =>
      id >= 1 && id <= total &&
      (i === 0 || ids[i - 1] < id)
  ), "range, uniqueness or sorting violated");

  // Re-encoding v1 and decoding must preserve canonical value.
  const roundTrip = decodeProgressJson(JSON.stringify({
    schemaVersion: 1,
    courseId: canonical.courseId,
    learnerId: canonical.learnerId,
    totalLessons: canonical.totalLessons,
    completedLessonIds: [...canonical.completedLessonIds],
    status: canonical.status,
    sourceVersion: canonical.sourceVersion,
    displayLabel: canonical.displayLabel
  }));
  check(canonicalValueEqual(canonical, roundTrip),
        "semantic round trip");
}
~~~

This snippet creates 1,000 valid records with small domains and unique IDs. Because it always generates **valid data**, it **does not replace** the invalid case table in section 10. A valid-only generator run for a long time still will not catch "accepts string instead of number" if it never generates strings.

### 13.2. Intentionally Generating Invalid Data

A useful technique: generate a valid record, then **mutate exactly one condition**:

~~~text
valid progress
  -> remove learnerId          => MISSING_FIELD
  -> totalLessons = "8"        => WRONG_TYPE
  -> completed IDs add 0       => ID_OUT_OF_RANGE
  -> duplicate existing ID     => DUPLICATE_LESSON_ID
  -> sourceVersion = NaN       => INVALID_SOURCE_VERSION
  -> add unknown field         => UNKNOWN_FIELD
~~~

When a test fails, a good property-testing framework can **shrink** the input: reducing a long array, long string, or large number to a minimal case that still triggers the error. That makes triage far easier than logging a random 500 KB payload.

Save the **seed, generator version, schema version, and minimal payload** for each failure so it can be replayed. Never send payloads containing real user data into public telemetry systems.

### 13.3. Properties Should Not Repeat the Implementation Itself

If a test computes `completionBps` using the **exact same helper** as production, both code and test can be wrong together. Use an **independent oracle**:

- A boundary value table precomputed by the business designer.
- A simpler but equivalent calculation for checking small domains.
- Golden fixtures from a verified system version.
- A clear reference implementation, even if slower.

A property test is strongest when it checks a **true domain fact**, rather than copying how current code is written.

## 14. Metamorphic Testing: Changing Inputs by a Known Rule

There are computations where writing the expected output for every large input is hard, yet we know the relationship between **two** inputs and their outputs. That is **metamorphic testing**.

For `Progress`, useful relations include:

### 14.1. Changing Array Order Does Not Change the Set

If `completedLessonIds` has the same elements in different orders, two canonical results must be equivalent:

~~~text
decode([3, 1, 5]) -> [1, 3, 5]
decode([5, 3, 1]) -> [1, 3, 5]
~~~

Because the schema defines this as a set, this property holds. If the real schema stated that the array meant **completion order**, sorting would be a **bug**, and this test would no longer hold.

### 14.2. Repeating an Action Does Not Change State

For `markComplete(id)`:

\[
\mathrm{apply}(\mathrm{apply}(s, a), a)
=
\mathrm{apply}(s, a)
\]

when `a` is the action to complete the **same ID** and the state/course still permits the action. This is business idempotency; not every action has this property.

### 14.3. Independent Keys Can Be Processed Separately

If two `(courseId,learnerId)` groups are completely independent, processing each group and merging must equal processing all together with the same per-group order. This helps when migrating from sequential to batch/concurrent processing.

**Do not apply this** if actions have cross-key constraints, global quotas, or cross-group event ordering. Metamorphic properties must be verified against the domain, not from a desire to optimize with SIMD/batching.

### 14.4. Invalid Data Should Remain Invalid After Unrelated Changes

For example, a record with invalid `totalLessons="8"` cannot become valid just by changing `displayLabel` to another string. Tests can generate many label variants and expect the same `INVALID_COUNT` code, if validation order and error-reporting order are part of the contract.

If the system only guarantees "any invalid data is rejected" **without** fixing error precedence, avoid brittle tests that require one specific error first when two independent errors exist.

## 15. Fuzzing Raw Inputs, Resource Limits, and Parsers

Fuzzing feeds mutated byte/text strings or objects to uncover cases handwritten tests missed:

~~~text
input text:
  ""
  "{"
  "null"
  "[]"
  "{\"totalLessons\":1}"
  deeply nested strings
  very long arrays
  JSON with domain-invalid Unicode escapes
  JSON with duplicate keys
  numbers with many digits
~~~

### 15.1. Distinguish Parse Errors from Schema Errors

| Data | Detection Layer | Expected |
|---|---|---|
| `"{"` | JSON syntax | `INVALID_JSON` |
| `"null"` | Root type | `EXPECTED_OBJECT` |
| `"[]"` | Root type | `EXPECTED_OBJECT` |
| `{"schemaVersion": 2, ...}` | Version | `UNSUPPORTED_SCHEMA_VERSION` |
| `{"totalLessons": "8", ...}` | Type validation | `INVALID_COUNT` |
| Array with too many elements | Schema/size | Reject without unbounded allocation |
| 100 MB HTTP body | Transport/body limit | Reject **before** parsing |

`JSON.parse` does not support `NaN` or `Infinity` as valid literals. To test them, pass JavaScript objects directly to `decodeProgressObject` or test the corresponding invalid JSON strings.

### 15.2. Duplicate JSON Keys Require a Suitable Parser

~~~json
{
  "totalLessons": 8,
  "totalLessons": 0
}
~~~

After `JSON.parse`, the information that `totalLessons` appeared twice is already lost. If the protocol requires **rejecting duplicate keys**, you must check at the **token/text level** with a supporting parser, or inspect the raw stream. Do not write a test `Object.keys(JSON.parse(text))` and claim it detects duplicate keys.

### 15.3. Resource Safety Is a Property

A decoder must not:

- Trust an unbounded length prefix and allocate a huge array.
- Recurse infinitely over deeply nested JSON or cyclic object graphs.
- Hold a view into a backing buffer already returned to a pool.
- Read past slice/array bounds on truncated payloads.
- Return a domain object violating invariants from parsed data.

In practice, bound **body bytes, nesting depth, array length, decode time, and concurrency** at the appropriate layers. Test in an isolated environment with quotas, never using real inputs containing sensitive information. When native code, binary parsers, or unsafe libraries are involved, fuzzing is especially critical for finding out-of-bounds reads and crashes.

## 16. Error Tests Must Prove No Side Effects Occurred

In a learning system, a decoder rejecting an invalid record is **not enough** if the repository has already persisted part of the data before the error is detected.

~~~text
UNSAFE:
  for each row:
    validate row
    write row immediately
  row 999 invalid -> 998 rows already written

IF CONTRACT IS ALL-OR-NOTHING:
  parse/validate entire batch
  compute/stage results
  commit atomically via transaction/manifest
~~~

### 16.1. Testing Repository Call Counts

Example:

~~~typescript
interface ProgressRepository {
  save(progress: Progress): Promise<void>;
}

async function createProgress(
  payload: unknown, repo: ProgressRepository
): Promise<void> {
  const valid = decodeProgressObject(payload);
  await repo.save(valid);
}

async function testNoWriteOnInvalid(): Promise<void> {
  const saved: Progress[] = [];
  const fakeRepo: ProgressRepository = {
    async save(progress) { saved.push(progress); }
  };

  try {
    await createProgress(
      { ...validInput, totalLessons: "8" },
      fakeRepo
    );
    throw new Error("EXPECTED_REJECTION");
  } catch (error) {
    if (!(error instanceof DataContractError) ||
        error.code !== "INVALID_COUNT") {
      throw error;
    }
  }
  check(saved.length === 0, "write occurred on invalid data");
}
~~~

An integration test must also verify that the real database writes nothing when validation fails, since a fake repository cannot catch transaction bugs.

### 16.2. Atomic vs. Partial Success Tests Differ

An API may follow either policy:

- **Atomic batch:** one bad row → entire batch rejected, zero rows written.
- **Per-row result:** valid rows written, invalid rows get individual error codes, result reports both success and failure counts.

Never switch between these two policies while optimizing with loop fusion/streaming without updating the contract. Tests must explicitly state expectations for **committed row count, error ordering, checkpoints, and retryability**.

### 16.3. Do Not Emit Events Before Commit

If a service emits `ProgressUpdated` before the database transaction succeeds, consumers can observe an event for state that was **never persisted**. When consistency is needed, consider a transactional outbox or equivalent mechanism.

Tests:

- DB transaction fails → no event treated as committed is emitted.
- Commit succeeds but ACK is lost → retry does not duplicate the event or business effect.
- Partially failing batch → outbox/checkpoint state follows the published policy.

## 17. Concurrency Testing: Valid State Can Still Be Overwritten

Two requests can both carry **valid** data, yet concurrent updates still cause lost updates:

~~~text
DB state: sourceVersion=4, completed=[1]

Worker A reads v4, computes completed=[1,2]
Worker B reads v4, computes completed=[1,3]

If B overwrites after A without checking version:
  completed=[1,3]  -> lesson 2 is lost.
~~~

### 17.1. Atomic Compare-and-Update

A conceptual SQL example with driver placeholders:

~~~sql
UPDATE progress
SET
    completed_ids = :newCompletedIds,
    source_version = source_version + 1
WHERE course_id = :courseId
  AND learner_id = :learnerId
  AND source_version = :expectedVersion;
~~~

If affected rows = 0, the data may have changed or been deleted. The worker must **re-read and re-evaluate the action on the new state**, not simply resubmit the old payload with a higher `expectedVersion`.

This is conceptual SQL; array/JSON binding syntax and transaction isolation levels depend on the database.

### 17.2. A Controlled Interleaving Test

~~~text
Given: row version 4, ids=[1]
1. A reads v4.
2. B reads v4.
3. A computes add(2), CAS(expected=4) -> success, version 5.
4. B computes add(3), CAS(expected=4) -> conflict.
5. B re-reads v5, computes add(3) -> ids=[1,2,3].
6. B CAS(expected=5) -> success, version 6.
Then: all IDs are preserved, no duplicates, version increments validly.
~~~

What needs testing is **conflict behavior**, not merely spawning 10,000 workers and hoping a race condition occurs by chance. For complex systems, use barriers, fake clocks, deterministic schedulers, transaction fault injection, or suitable concurrency testing tools to produce meaningful interleavings.

### 17.3. Snapshot Validity Differs from Publication

A `Progress` object with a frozen, immutable ID list is convenient for readers, yet **does not replace** publish/synchronize mechanisms across threads, workers, or processes. If mutable buffers, false sharing, index versions, or shared memory are involved, separately test write ownership, publication boundaries, and lifetimes.

A parallel batch can only process keys independently when actions across keys **have no global constraints**. Testing locality/partitioning must verify each key gets the right owner and merged results are semantically equivalent to sequential execution.

## 18. Java 17: Records with Invariant-Protecting Constructors

In Java, the compiler eliminates many **static type errors**: if a method expects `int` and we pass `String`, ordinary Java code will not compile. Still, data from JSON, databases, reflection, or dynamic APIs requires runtime validation **before or during domain object construction**.

Records have final fields, yet **do not automatically check value domains** and **do not provide deep immutability**:

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public record StudentProgress(
    String courseId,
    String learnerId,
    int totalLessons,
    List<Integer> completedLessonIds
) {
    public StudentProgress {
        Objects.requireNonNull(courseId, "courseId");
        Objects.requireNonNull(learnerId, "learnerId");
        if (courseId.isBlank() || learnerId.isBlank()) {
            throw new IllegalArgumentException("Blank ID");
        }
        if (totalLessons < 0 || totalLessons > 10_000) {
            throw new IllegalArgumentException("Invalid total");
        }

        // Copy to break mutable aliases from the caller.
        completedLessonIds = List.copyOf(
            Objects.requireNonNull(
                completedLessonIds, "completedLessonIds"
            )
        );
        if (completedLessonIds.size() > totalLessons) {
            throw new IllegalArgumentException("Too many IDs");
        }

        Set<Integer> seen = new HashSet<>();
        for (int id : completedLessonIds) {
            if (id < 1 || id > totalLessons) {
                throw new IllegalArgumentException("ID out of range");
            }
            if (!seen.add(id)) {
                throw new IllegalArgumentException("Duplicate ID");
            }
        }

        ArrayList<Integer> sorted =
            new ArrayList<>(completedLessonIds);
        sorted.sort(Integer::compare);
        completedLessonIds = List.copyOf(sorted);
    }

    public int completedCount() {
        return completedLessonIds.size();
    }
}
~~~

In the compact constructor, we can reassign the **component parameter** `completedLessonIds` after copying/sorting. The corresponding record fields are assigned implicitly by Java when the constructor finishes. Thereafter the accessor returns a list unmodifiable through its API, and `Integer` elements are immutable.

### 18.1. Testing the Constructor with JUnit 5

The following is a **test example using the JUnit Jupiter dependency**, not runnable with `javac` alone without adding the library:

~~~java
import org.junit.jupiter.api.Test;
import java.util.ArrayList;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

class StudentProgressTest {
    @Test
    void acceptsBoundsAndSorts() {
        StudentProgress empty =
            new StudentProgress("C", "L", 0, List.of());
        assertEquals(0, empty.completedCount());

        StudentProgress progress =
            new StudentProgress("C", "L", 3, List.of(3, 1));
        assertEquals(List.of(1, 3),
                     progress.completedLessonIds());
    }

    @Test
    void rejectsInvalidRelationships() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new StudentProgress("C", "L", 2,
                                      List.of(1, 3))
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new StudentProgress("C", "L", 3,
                                      List.of(1, 1))
        );
    }

    @Test
    void protectsAgainstAlias() {
        ArrayList<Integer> source =
            new ArrayList<>(List.of(1, 2));
        StudentProgress p =
            new StudentProgress("C", "L", 3, source);

        source.add(3);
        assertEquals(List.of(1, 2),
                     p.completedLessonIds());
        assertThrows(
            UnsupportedOperationException.class,
            () -> p.completedLessonIds().add(3)
        );
    }
}
~~~

### 18.2. Java Type Safety Does Not Replace JSON Validation

JSON containing `"totalLessons": "8"` cannot pass a `String` directly into `StudentProgress(..., int totalLessons, ...)` in type-checked Java code. However, JSON libraries may auto-coerce types, fall back to primitive defaults, or throw depending on **configuration/version**.

When the protocol requires a JSON number, tests must verify:

- The parser/mapper rejects string `"8"` if coercion is disallowed.
- Missing required fields do not silently become `0` or valid `null`.
- A `null` collection is not silently turned into an empty set without evidence.
- A JSON array with duplicate elements is not converted to a Set, hiding the error.
- The domain constructor still rejects out-of-range values after parsing.

Separate **wire DTOs** from **domain records** when needed to enforce a clear strict policy; do not rely on JSON library defaults as an untested part of the contract.

## 19. Database Constraints and Integration Tests

Application validation must not be treated as "proof the database cannot contain bad data". Multiple programs writing to the same table, import scripts, legacy migrations, or admin tools can bypass service validation.

An illustrative relational schema:

~~~sql
CREATE TABLE progress_summary (
    course_id       TEXT NOT NULL,
    learner_id      TEXT NOT NULL,
    total_lessons   INTEGER NOT NULL
        CHECK (total_lessons BETWEEN 0 AND 10000),
    completed_count INTEGER NOT NULL
        CHECK (completed_count >= 0),
    source_version  BIGINT NOT NULL
        CHECK (source_version >= 0),
    PRIMARY KEY (course_id, learner_id),
    CHECK (completed_count <= total_lessons),
    CHECK (length(trim(course_id)) > 0),
    CHECK (length(trim(learner_id)) > 0)
);
~~~

This SQL example targets a DBMS supporting `CHECK`, `trim`, and `length` syntax accordingly. **Uniqueness constraints** for lesson IDs in a child relation require further design:

~~~sql
CREATE TABLE progress_completed_lesson (
    course_id  TEXT NOT NULL,
    learner_id TEXT NOT NULL,
    lesson_id  INTEGER NOT NULL CHECK (lesson_id >= 1),
    PRIMARY KEY (course_id, learner_id, lesson_id),
    FOREIGN KEY (course_id, learner_id)
        REFERENCES progress_summary(course_id, learner_id)
);
~~~

The child table's primary key prevents duplicate IDs for the same learner/course. Yet `lesson_id <= total_lessons` spans **another table** and is not enforced by a simple single-table CHECK on the child table. The system still needs transaction logic, triggers/additional constraints, or another storage design.

### 19.1. Do Not Store Two Sources of Truth Without Synchronization Rules

If you store `completed_count` in the summary table **and** the list of completed lessons in the child table, the two sources can diverge. You can:

- Compute the count from the child table in queries without storing a duplicate.
- Store the count intentionally for optimization, but update it **in the same transaction** as the ID set.
- Use materialized views/triggers or reconciliation appropriate to the DB.

An integration test must modify the lesson set and verify the count stays accurate, even when one statement in a transaction fails.

### 19.2. Test Against a Real Database or Equivalent Configuration

Unit tests with a fake repository do not prove:

- Whether the database actually rejects CHECK/UNIQUE/FK violations.
- Whether a transaction rolls back completely when one statement fails.
- Whether version-based CAS is atomic under concurrency.
- Whether DB collation or string types merge distinct IDs.
- Whether import/bulk-load paths obey constraints.

Use a test database with the same **engine and constraint/isolation behavior** when verifying these properties. Never use a completely different in-memory DB and assume production behaves identically.

## 20. Testing Multiple Schema Versions and New Fields

After deployment, old data may still exist. A v1 test suite is insufficient once writers have moved to v2.

~~~text
V1:
  schemaVersion=1
  completedLessonIds: number[]

V2:
  schemaVersion=2
  completedLessonIds: number[]
  completionPolicy: "strict" | "partial"
~~~

A migration might define:

~~~text
readV1  -> canonical with policy per historical contract
readV2  -> canonical with validated policy
writeV2 -> emit V2 only
~~~

However, **only assign a default policy for V1 if the historical schema defined a default behavior**, or if an approved migration decision has been published. Do not invent a policy just to make tests pass.

### 20.1. Contract Tests at Version Boundaries

| Input | Reader | Expected |
|---|---|---|
| Valid V1 | Reader V1 | Produces valid canonical |
| Valid V2 | Reader V2 | Produces valid canonical |
| V1 with new V2 field | Strict Reader V1 | Rejects unknown field |
| V2 missing required field | Reader V2 | Rejects |
| Unsupported schema version | Dispatcher | Explicitly rejects/routes |
| Re-exported canonical | Writer V2 | Emits V2 only |
| Incompletely mappable data | Migration | Quarantine/unknown with accurate meaning |

Remember to distinguish **ability to read old data** from **permission to emit new data**. Usually consumers must be upgraded to read the new version **before** writers begin emitting it.

### 20.2. Independent Golden Fixtures

Store reviewed versioned data samples:

- One valid sample for each schema version.
- Samples with full numeric/Unicode/optional-field boundaries.
- Invalid data samples per each version's policy.
- "Historical unknown" samples lacking data to infer new fields.
- Semantic round-trip samples: read V1 → canonical → write V2 → read V2 yields the same meaning.

If a canonical byte format is needed for signature/checksum verification, also define field ordering, number formatting, escaping, and Unicode rules. Two semantically identical JSON objects can differ in bytes.

## 21. Typed Validation Results Instead of Only Throwing Exceptions

Throwing exceptions suits small examples, whereas in a batch pipeline you may want to capture **per-row error codes** without aborting the entire job.

~~~typescript
type ValidationResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{
      ok: false;
      code: string;
      field: string | null;
    }>;

function tryDecodeProgress(input: unknown):
    ValidationResult<Progress> {
  try {
    return { ok: true, value: decodeProgressObject(input) };
  } catch (error) {
    if (error instanceof DataContractError) {
      return {
        ok: false,
        code: error.code,
        field: error.field ?? null
      };
    }
    // Do not turn programming/resource errors into harmless data errors.
    throw error;
  }
}
~~~

Benefits:

- The compiler enforces checking `ok` before accessing `value` in properly type-checked TypeScript code.
- Batches can aggregate `accepted` and `rejected` without merging them into a nullable list.
- Stable error codes reveal distributions of malformed data by schema/field.
- Individual rows can be quarantined or returned as structured errors without logging full payloads.

Avoid putting sensitive data into `field` or `code`; here only field/schema names and server-defined codes are used.

### 21.1. Validation Does Not Have to Check Everything in One Function

A typed `ValidationResult<Progress>` only guarantees that the decoder checked the invariants in **its contract**. It does not prove the learner has access to the course, that the database version hasn't changed, or that the data is ready for every SIMD computation.

Name types and functions accurately so consumers do not infer guarantees the code does not enforce.

## 22. Measuring Data Validation Cost Without Removing Validation

With one million records, validation can consume CPU, allocate objects, or build hash sets to detect duplicate IDs. Yet removing checks on hot paths is dangerous if data has not truly been validated.

A reasonable pipeline:

~~~text
Raw untrusted input
        |
  parse + validate once
        |
  Canonical snapshot/columns
        |
  many compute passes
        |
  write or publish result
~~~

If a batch is processed 1,000 times, consider **validating once when entering a clearly owned data region** and then running kernels over the validated data. When copying, mutating, or receiving new data, evaluate whether invariants still hold.

### 22.1. Fair Comparison

| Approach | What to Measure | Mandatory Guarantee |
|---|---|---|
| Decode per object | Parse, checks, copy/sort/freeze | Every record valid |
| Validate then convert to SoA | Checks + conversion cost | Columns aligned by row and version |
| Fused batch decode+compute | Single-pass checks and kernel | Do not publish partial results under an all-or-nothing contract |
| Cache validated data | Cache hit, lifetime, invalidation | No writer mutates trusted data |

Metrics to record:

- Validation throughput (rows/s), per-batch latency, and p95/p99.
- Allocated bytes/op, peak heap, garbage collection.
- Error rates by code, **not just total exception counts**.
- Array sizes, ID lengths, and data distributions.
- Normalization/sorting and copying costs.
- End-to-end speed including DB/network/serialization, not just the decoder alone.

### 22.2. Do Not Benchmark Only Valid Data

Testing performance on 100% valid data ignores the cost of reject/quarantine paths. Measuring only invalid data also misrepresents production workloads. Record valid/invalid input ratios, status distributions, list lengths, and schema versions.

**Do not guess** that a `for` loop is always faster than a library function or that a Set is always faster than sorting. Benchmark on real runtimes, machines, and datasets, and avoid deleting boundary validation just for microbenchmark wins.

### 22.3. Data Locality and Batch Output Testing

When converting from `List<Progress>` to SoA:

~~~text
courseIds[]    learnerIds[]
totalLessons[] completedCounts[]
validity[]     sourceVersions[]
~~~

Tests must prove that columns have the **same row count**, proper row ordering, accurate validity bitmaps, no mixing of columns from old and new versions, and aggregate outputs equivalent to a reference implementation.

SoA can improve locality and SIMD opportunities, but **does not replace** boundary type/range constraints. Some invalid values can be coerced when converted to `Int32Array`—for example, fractions or large numbers truncated/overflowed on conversion; validate **before** converting if you want to catch discrepancies.

## 23. Building a Layered Test Suite so CI Catches Bugs Early

A structured test suite separates **small decoder bugs** from **transaction integration bugs** and **cross-version deployment bugs**.

| Layer | Goal | Example Tests |
|---|---|---|
| Helper unit tests | Type/value domains | Safe integer, UTF-8, nullable label |
| Decoder contract tests | Raw input → canonical | Missing/null/wrong type, unknown fields, arrays |
| Domain transition tests | Purity and invariants | `markComplete` idempotent, archived reject |
| Property/metamorphic | Laws across many inputs | Sort, uniqueness, round-trip |
| DB integration tests | Constraints and transactions | UNIQUE, CAS, rollback |
| API contract tests | HTTP JSON, status/error codes | 400/409 per policy, no writes |
| Cross-version tests | Versioned reader/writer | V1/V2 golden fixtures |
| Fault injection | Crashes/timeouts/races | Lost ACK after commit, valid retry |
| Performance/regression | Real processing cost | bytes/op, GC, batch throughput |

Not every group must run on every file save: fast unit/decoder tests can run continuously; integration, extended fuzzing, and benchmarks can run on schedule or on relevant pull requests. However, **any contract-related change** should at least run the relevant boundary tests and golden fixtures.

### 23.1. Testing Parser and Input Errors with a Dedicated Table

In TypeScript:

~~~typescript
function expectInvalidJson(
  text: string, expectedCode: string
): void {
  try {
    decodeProgressJson(text);
    throw new Error("EXPECTED_REJECTION");
  } catch (error) {
    if (!(error instanceof DataContractError) ||
        error.code !== expectedCode) {
      throw error;
    }
  }
}

expectInvalidJson("{", "INVALID_JSON");
expectInvalidJson("null", "EXPECTED_OBJECT");
expectInvalidJson("[]", "EXPECTED_OBJECT");

expectInvalidJson(JSON.stringify({
  ...validInput, schemaVersion: 2
}), "UNSUPPORTED_SCHEMA_VERSION");

// Byte limit of JSON text, not total field count.
expectInvalidJson(" ".repeat(MAX_JSON_BYTES + 1),
                  "JSON_TOO_LARGE");
~~~

This test snippet needs the same helpers/constants from section 9. A JSON payload larger than 16 KiB is rejected **before `JSON.parse`** inside `decodeProgressJson`, though the string was already allocated in the test. On HTTP, add transport-level body limit tests.

### 23.2. Error Tests Have Two Goals

An invalid case must check:

1. **No domain result** violating invariants is produced.
2. **The right error type** is returned per the API contract.

Whether errors return 400 Bad Request or 422 Unprocessable Content depends on API policy; do not assume one fixed status code is universal. For version conflicts, many APIs use 409 Conflict. Test these status codes against the actual contract rather than guessing from JavaScript error names.

### 23.3. Code Coverage Is Not Contract Completeness

A test suite can hit 100% line coverage on `requireInteger` with just one valid input and one invalid input. It can still miss:

- `-0`, fractions, safe integer boundaries.
- `null`, booleans, and numeric strings.
- `NaN`/`Infinity` passed via direct objects.
- Max+1 and Min−1.

Use constraint tables and test evidence as criteria, not coverage percentages alone.

### 23.4. Regression Tests After Every Real Bug

When a production bug is discovered, store a **minimal secret-free fixture** to reproduce it:

~~~text
Issue: PATCH with displayLabel=null did not clear the label.
Root cause: code used ?? to fall back to the default value.
Regression:
  PATCH missing field -> keep label.
  PATCH null -> clear label.
  PATCH string -> replace label.
  PATCH "" -> reject.
~~~

A good regression test captures the **contract**, rather than merely snapshotting current output and cementing an old mistake.

## 24. Common Mistakes When Testing Data

| Mistake | Consequence | Fix |
|---|---|---|
| Testing only the happy path | Misses missing/malformed fields | Build an invalid/boundary matrix |
| Casting `JSON.parse` to an interface and trusting the type | Wrong types slip into runtime | Decode from `unknown` |
| Treating `typeof x === "number"` as integer | `NaN` and fractions accepted | `Number.isSafeInteger` and range checks |
| Coercing `"8"`, `true` into numbers | Accepts out-of-schema input | Validate type first; forbid uncontracted coercion |
| Using `if (!value)` to check missing | Lumps `0`, `false`, `""`, `null`, `undefined` | Check presence and value separately |
| Using `??` for PATCH clear-on-null | Fails to clear field | Check own-property presence first |
| Defaulting missing required fields to 0 | Hides producer bugs | Reject missing/null |
| Testing fields only independently | Misses `completed/total` relationship | Test cross-field invariants |
| Silently using Set to drop duplicates | Hides malformed data | Test duplicates and enforce reject policy |
| Comparing input/output without mutating input after decode | Misses mutable aliases | Mutation/ownership tests |
| Assuming TypeScript `readonly` enforces runtime immutability | JS callers can still mutate data | Copy/freeze or enforce clear ownership |
| Assuming Java records are deeply immutable | Inner lists/arrays still mutate | Defensive copies and alias tests |
| Checking only that any exception is thrown | Unintended `TypeError` still passes | Assert contract error codes |
| Putting multiple errors in one input and asserting the first code | Brittle, hard-to-diagnose tests | Mutate one condition per test |
| Generating only valid data in property tests | Never tests rejection paths | Mutation generators for invalid data |
| Calling the same helper in tests as an oracle | Code and test can share bugs | Independent golden fixtures/reference |
| Checking duplicate JSON keys after `JSON.parse` | Duplicate key info is already lost | Token-level parser if contract requires |
| Treating fake-DB unit tests as proof of transactions | Misses DB isolation/constraints | Integration/concurrency tests |
| Testing only the default input order | Misses sorting/set semantics bugs | Metamorphic permutation tests |
| Changing schema without running old fixtures | Breaks historical data/consumers | Cross-version regression |
| Removing validation to win benchmarks | Bad data enters kernels | Validate at boundaries, measure under same contract |
| Trusting a validated buffer while writers still mutate it | Invariants broken after publish | Ownership/snapshot and mutation tests |
| Logging raw malformed payloads | Leaks PII/secrets | Log error codes, request ID, sanitized metadata |
| Assuming scan completion means job completion | Quarantine/conflicts may remain | Reconciliation and completion criteria |

## 25. Workflow for Designing Tests from a Data Contract

**Step 1 — Lock down the operation.** Is this create, replace, PATCH, event replay, or batch import? The same field can mean different things per operation.

**Step 2 — Write the logical schema.** Which fields are required, nullable, optional? Must numbers be integers, strings bounded by bytes or characters, arrays ordered or sets?

**Step 3 — Define invariants.** Not just per-field rules, but relationships like `completed <= total`, uniqueness, reference IDs, versions, and ownership.

**Step 4 — Write the boundary/wrong-type table.** Include at least one test for missing, null, wrong type, min/max, and cross-field rules. Pick an exact policy for unknown fields.

**Step 5 — Build a decoder from `unknown`.** Check parse/structure/type/range before constructing domain objects; never use type casts to bypass errors.

**Step 6 — Construct canonical snapshots.** Verify copy/freeze, no leaked mutable arrays/maps; transitions must not mutate published inputs.

**Step 7 — Test transformations.** Use concrete examples, property/metamorphic tests, golden fixtures, and an independent oracle when needed.

**Step 8 — Test side effects.** On invalid data, are repositories and event sinks ever called? If a batch fails, do transactions obey all-or-nothing or per-row policies?

**Step 9 — Test concurrency/versioning.** Two writers on the same key: how are CAS conflicts, retries, post-commit crashes, and checkpoints handled?

**Step 10 — Run contract/regression tests and measure.** CI runs relevant suites, profiles validation at scale, records performance evidence, and never drops checks just for cleaner benchmarks.

## 26. Practice Exercises

### Exercise A — Missing/Null/Wrong-Type Matrix

From the v1 JSON in section 2, write tests for `learnerId`, `totalLessons`, and `displayLabel`: missing, null, undefined (when calling the decoder with a JS object), empty string, 0, boolean, and a valid value.

**Passing criteria:** properly distinguishes required/optional; no implicit coercion; explains why JSON wire cannot carry `undefined`.

### Exercise B — Integer Boundaries

Test `totalLessons` with `-1, 0, 1, 9_999, 10_000, 10_001, 2.5`. Test `sourceVersion` with `0`, `Number.MAX_SAFE_INTEGER`, `Number.MAX_SAFE_INTEGER+2`, `NaN`, and `Infinity` via direct objects.

**Passing criteria:** only valid integers in range are accepted; explains why safe integers are required.

### Exercise C — ID Sets and Ordering

Supply the same ID set in three different orders. Verify canonical outputs match in content. Create cases for duplicates, ID=0, ID>total, string IDs, and lists longer than total.

**Passing criteria:** verifies uniqueness, range, and sorting; does not silently drop duplicates when the contract requires rejection.

### Exercise D — Snapshots and Aliasing

Create an input object with a mutable ID array, decode it, then `push` a valid ID onto the original array. Attempt to mutate the canonical output's list. Repeat with a Java record and `ArrayList<Integer>`.

**Passing criteria:** snapshot remains unchanged; in Java, `List.copyOf` protects structure but does not deeply copy mutable elements.

### Exercise E — Three-State PATCH

Starting from state with `displayLabel="In progress"`, test PATCH with missing field, `displayLabel:null`, valid string, blank string, and `undefined` (via JS object). Compare before/after and version conflicts.

**Passing criteria:** missing keeps, null clears, string replaces; invalid requests do not mutate state and do not reach the writer.

### Exercise F — Property-Based Testing and Shrinking

Write a generator for total lessons in `0..100` and a unique ID list, then verify properties for range, sorting, and idempotency of `markComplete`. Next, generate invalid inputs by injecting duplicates or replacing count with a string. If using a property-testing framework, save the seed and shrunk value on failure.

**Passing criteria:** properties are stated independently of implementation; invalid generator genuinely hits the reject path.

### Exercise G — Atomic Batch

A batch has 1,000 rows, and row 999 has `totalLessons="8"`. Design two APIs: (a) all-or-nothing and (b) per-row result. Write tests verifying committed row counts, error lists, and checkpoints.

**Passing criteria:** does not accidentally persist 998 rows in the all-or-nothing API; per-row API reports clear success/failure results.

### Exercise H — Concurrency and CAS

Two workers both read version 4; one completes lesson 2, the other completes lesson 3. Write an interleaving test that triggers a real conflict and tests retry logic after conflict.

**Passing criteria:** no lost updates; final state includes both lessons 2 and 3, no duplicates, right revision; does not rely solely on running many random threads.

### Exercise I — JSON/Java Boundary Testing

Create the same JSON contract decoded by TypeScript and Java. Test `"totalLessons":"8"`, missing total, Unicode ID over byte limit, duplicate lesson IDs, and unknown status values.

**Passing criteria:** both sides agree on valid/invalid data per policy; Java parser does not auto-accept numeric strings if the schema forbids coercion.

### Exercise J — Optimizing Batch Processing While Preserving Correctness Tests

Propose a pipeline that validates once, converts numeric fields to `Int32Array`/primitive columns, executes multiple compute passes, and returns a final projection. Write tests comparing against a row-based reference implementation.

**Passing criteria:** catches truncated/overflowed numbers before entering typed arrays, columns always align in length/order, outputs match, includes allocation/throughput measurements on realistic datasets.

## 27. Self-Assessment Checklist

- [ ] Understands DOP requires testing data contracts at boundaries, not just happy paths.
- [ ] Distinguishes schema/structure, type, range, cross-field, and application constraints.
- [ ] Has tests for required, optional, and nullable fields.
- [ ] Knows missing, `undefined`, `null`, `""`, `false`, and `0` can carry different meanings.
- [ ] Does not misuse truthiness/`??` against PATCH semantics.
- [ ] Does not trust TypeScript `as Type` as runtime validation.
- [ ] Prevents numeric strings, booleans, and null from coercing into numbers when forbidden by schema.
- [ ] Checks `Number.isSafeInteger`, min/max, and non-finite values.
- [ ] Checks UTF-8 byte length if the contract specifies byte limits.
- [ ] Has tests for duplicate, out-of-range, wrong-type IDs, and empty arrays.
- [ ] Has cross-field tests like `completed <= total` or ID belonging to course.
- [ ] Knows when canonical sorting is allowed and when array order carries meaning.
- [ ] Decoder builds new objects without leaking mutable aliases.
- [ ] Understands `readonly` and Java `final` do not create deep immutability.
- [ ] Tests that invalid data yields the exact error code, not just any exception.
- [ ] Uses boundary analysis and equivalence classes instead of brute-forcing all combinations.
- [ ] Has golden fixtures, property, metamorphic, and regression tests.
- [ ] Knows how to generate invalid inputs, save seeds, and shrink failures appropriately.
- [ ] Knows `JSON.parse` limitations regarding duplicate keys and resource safety.
- [ ] Verifies no repository write/event occurs before validation completes.
- [ ] Clearly separates atomic batches from per-row success.
- [ ] Has integration tests for database constraints, transactions, and CAS.
- [ ] Does not mistake an immutable snapshot for an automatic solution to lost updates.
- [ ] Tests old/new schemas and behavior for missing/incompatible fields.
- [ ] Logs error codes/metadata safely without leaking sensitive payloads.
- [ ] If optimizing with SoA/batch/SIMD, keeps output-equivalence tests.
- [ ] Measures validation/GC/latency costs only after ensuring correctness.

## Conclusion

**Testing constraints, missing data, and wrong types** turns DOP contracts into executable evidence. A good decoder does not merely accept well-typed data; it rejects missing fields, out-of-range values, invalid relationships, and unrepresentable domain states. A good test suite checks not only valid outputs, but also **error codes, immutability, ownership, and zero side effects on invalid input**.

When designing around data, write the schema clearly first, use boundary and invalid cases to pin down semantics, build canonical snapshots only after validation, and use property/metamorphic tests to cover laws beyond individual examples. Finally, verify transactions/concurrency and schema evolution, and only then evaluate validation cost, memory layout, and batch processing on real workloads.

# Checking Types, Value Domains, and Cross-Field Constraints

## 1. Goal: Structured Data Is Not Necessarily Valid

In **Data Oriented Programming (DOP)**, data serves as explicit inputs and outputs of processing functions. Separating data from behavior makes code easier to test and reduces hidden mutable state, but those benefits only hold when the system has **data contracts**: what shape the data has, what values are accepted, how fields relate to one another, and how errors are handled.

For example, the following record has valid JSON syntax:

~~~json
{
  "sessionId": "session-42",
  "capacity": 20,
  "registeredSeats": 25,
  "opensAtIso": "2026-12-20T08:00:00.000Z",
  "closesAtIso": "2026-12-19T08:00:00.000Z"
}
~~~

However, registered seats exceed capacity and the registration closing time occurs before the opening time. If we only check whether the JSON parses or whether every field has the right type, the record still slips through despite being invalid in the business domain.

This lesson focuses on three validation layers:

1. **Types and shape:** is a value a string, number, boolean, array, or object? Which fields are required, and which may be omitted?
2. **Value domains:** is a number within the allowed range, does a string match the expected format, is a timestamp valid, and does an enum belong to the defined set?
3. **Cross-field constraints:** what relationships must hold when viewing multiple fields together, such as `registeredSeats <= capacity` or `closesAtIso > opensAtIso`?

After this lesson, you will be able to define a data contract, validate untrusted data at system boundaries, represent errors clearly, write tests for boundary conditions, and distinguish rules that require additional guarantees via transactions or storage mechanisms.

## 2. Three Validation Layers: From Shape to Meaning

| Layer | Question | Valid example | Rejected example |
|---|---|---|---|
| **Type / structure** | Does the field exist and have the right type? | `capacity` is a number; `mode` is a string | `capacity: "20"` when the contract requires a number |
| **Value domain** | Does an individual value meet bounds, length, format, and allowed set rules? | `capacity = 20`, limit 1–500 | `capacity = -2` or `capacity = 1.5` |
| **Cross-field** | Are values consistent when evaluated together? | `registeredSeats = 8` when `capacity = 20` | `registeredSeats = 25` when `capacity = 20` |

Another validation step covers **rules depending on external context or state**. For example: does a `courseId` actually exist; does the user have permission to create this session; is there already a duplicate registration in the database? These questions usually involve I/O or concurrently updated state. Do not confuse them with checking the shape of a standalone record.

### Four easily confused statements

- "`price` is a `number`" is a **type** requirement; it does not ensure the price is an integer, non-negative, or has suitable precision.
- "`price` must be from 0 to 10 million dong" is a **value domain** requirement; unit and rounding rules must be stated clearly.
- "`discountVnd` is not greater than `subtotalVnd`" is a **cross-field** requirement; it cannot be checked accurately by inspecting each field in isolation.
- "An order can only be confirmed while stock remains" may require **atomic reading and updating of persisted state**; prior input validation cannot replace concurrency constraints.

## 3. Static Types Do Not Replace Runtime Validation

In TypeScript, a type can be written as:

~~~typescript
type SessionDraft = {
  sessionId: string;
  capacity: number;
  registeredSeats: number;
};
~~~

This type helps the compiler catch many mistakes in type-checked code. But it does not automatically validate JSON arriving from HTTP, queues, files, legacy databases, or external systems:

~~~typescript
const raw: unknown = JSON.parse(requestBody);

// Type casting does not make external data valid.
const unsafe = raw as SessionDraft;

// This call could receive "20", NaN, negative numbers, or missing fields.
// TypeScript does not stop invalid values from appearing at runtime.
console.log(unsafe.capacity);
~~~

**Principle:** after decoding data from an untrusted source, keep its type as `unknown` until a **runtime check** succeeds. Once the check passes, the function can return a validated structure for downstream processing.

Validation points are typically needed at:

- HTTP requests, forms, CLIs, CSV/JSON/YAML files, and queue messages.
- Data from third parties or editable by users.
- Deployment configuration, environment variables, and data persisted under older schema versions.
- Outputs of parsers or deserializers; successful decoding only proves valid transport syntax/format.
- Internal APIs used across different languages, versions, or trust levels.

In internal code where contracts and data construction paths are controlled, it is not necessary to re-validate everything at every step. Placing validation at **trust boundaries** prevents scattering identical rules across every function.

## 4. Design the Contract Before Writing the Validator

Suppose a platform creates a **learning session** with a capacity and a registration window. Sessions have two modes: `online` requires a meeting code; `onsite` requires a classroom ID.

### 4.1. Statement in business language

A valid learning session must ensure:

1. `sessionId` is a non-empty identifier following system conventions.
2. `mode` can only be `online` or `onsite`.
3. `capacity` is a safe integer in the range **1–500** seats.
4. `registeredSeats` is a safe integer in the range **0–capacity**.
5. `opensAtIso` and `closesAtIso` are UTC timestamps in a uniform format; closing time must be **after** opening time.
6. For `online`, `meetingCode` is required and `roomId` must not be present.
7. For `onsite`, `roomId` is required and `meetingCode` must not be present.

The **1–500** limits, identifier rules, and UTC format here are **illustrative conventions**. A real product must derive thresholds and units from business requirements rather than copying them mechanically.

### 4.2. Separating shared fields and variants

~~~typescript
type SessionBase = Readonly<{
  sessionId: string;
  capacity: number;
  registeredSeats: number;
  opensAtIso: string;
  closesAtIso: string;
}>;

type Session =
  | (SessionBase & Readonly<{
      mode: "online";
      meetingCode: string;
    }>)
  | (SessionBase & Readonly<{
      mode: "onsite";
      roomId: string;
    }>);
~~~

A **discriminated union / tagged union** uses the `mode` field to separate two variants with different shapes. This reduces nonsensical combinations such as "an online session that only has `roomId`." Even so, static types still require a runtime input validator to achieve real guarantees.

### 4.3. Explicitly distinguishing missing, `null`, and empty values

| Value | Possible meaning | How to decide |
|---|---|---|
| Missing field | Field was not sent, or does not apply to this variant | Declare required/optional; account for contract version |
| `null` | Sender intentionally states "no value" | Accept only when the contract permits `null` |
| `""` | String was sent but is empty | Validity depends on the value domain |
| `0` | Number zero | May be valid for `registeredSeats`, invalid for `capacity` |
| `false` | Negative boolean value | Must be distinguished from a missing field |

Do not write generic checks like `if (!value)` when `0` or `false` can be valid values. Check the exact type and condition of each field.

## 5. TypeScript Example: Pure Validator Returning Structured Errors

Instead of throwing on the first error or returning `true/false`, we define a result that holds either **valid data** or a **list of issues**. This works well for APIs, forms, and testing.

~~~typescript
type ValidationIssue = Readonly<{
  path: string;
  code: string;
  message: string;
}>;

type ValidationResult<T> =
  | Readonly<{ ok: true; data: T }>
  | Readonly<{ ok: false; issues: readonly ValidationIssue[] }>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

// Illustrative ID convention: 3–32 ASCII chars, starting with alphanumeric.
function isIdentifier(value: unknown): value is string {
  return typeof value === "string" &&
    /^[a-zA-Z0-9][a-zA-Z0-9_-]{2,31}$/.test(value);
}

function isSafeInteger(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value);
}

// Accepts canonical UTC strings, e.g. "2026-12-20T08:00:00.000Z".
function parseCanonicalUtc(value: unknown): number | null {
  if (typeof value !== "string") return null;
  const millis = Date.parse(value);
  if (!Number.isFinite(millis)) return null;
  return new Date(millis).toISOString() === value ? millis : null;
}
~~~

`parseCanonicalUtc` requires a string matching the exact representation of `Date.toISOString()`: including milliseconds and the `Z` suffix. This eliminates timezone ambiguity. If the business needs to accept offsets like `+07:00`, define an explicitly tested parsing/conversion step; do not arbitrarily accept every string that `Date.parse()` understands.

Next, write the validator using those helpers:

~~~typescript
function validateSession(input: unknown): ValidationResult<Session> {
  if (!isRecord(input)) {
    return {
      ok: false,
      issues: [{
        path: "$",
        code: "INVALID_OBJECT",
        message: "Input must be an object",
      }],
    };
  }

  const issues: ValidationIssue[] = [];
  const add = (path: string, code: string, message: string) => {
    issues.push({ path, code, message });
  };

  if (!isIdentifier(input.sessionId)) {
    add("sessionId", "INVALID_ID", "Invalid ID");
  }
  if (input.mode !== "online" && input.mode !== "onsite") {
    add("mode", "INVALID_ENUM", "Only online or onsite allowed");
  }

  const capacityValid =
    isSafeInteger(input.capacity) &&
    input.capacity >= 1 &&
    input.capacity <= 500;
  if (!capacityValid) {
    add("capacity", "OUT_OF_RANGE", "Capacity must be from 1 to 500");
  }

  const registeredValid =
    isSafeInteger(input.registeredSeats) &&
    input.registeredSeats >= 0;
  if (!registeredValid) {
    add(
      "registeredSeats",
      "INVALID_COUNT",
      "Registered seats must be a non-negative integer"
    );
  }

  // Only compare the two fields once each field is individually valid.
  if (
    capacityValid &&
    registeredValid &&
    (input.registeredSeats as number) > (input.capacity as number)
  ) {
    add(
      "registeredSeats",
      "EXCEEDS_CAPACITY",
      "Registered seats exceed capacity"
    );
  }

  const opensAtMs = parseCanonicalUtc(input.opensAtIso);
  const closesAtMs = parseCanonicalUtc(input.closesAtIso);
  if (opensAtMs === null) {
    add("opensAtIso", "INVALID_DATE", "Canonical UTC timestamp required");
  }
  if (closesAtMs === null) {
    add("closesAtIso", "INVALID_DATE", "Canonical UTC timestamp required");
  }
  if (
    opensAtMs !== null &&
    closesAtMs !== null &&
    closesAtMs <= opensAtMs
  ) {
    add(
      "closesAtIso",
      "INVALID_WINDOW",
      "Registration close must be after open"
    );
  }

  const hasField = (key: string): boolean =>
    Object.prototype.hasOwnProperty.call(input, key);

  if (input.mode === "online") {
    if (!isIdentifier(input.meetingCode)) {
      add("meetingCode", "REQUIRED_FOR_ONLINE", "Missing meeting code");
    }
    if (hasField("roomId")) {
      add("roomId", "FORBIDDEN_FOR_ONLINE", "roomId is not accepted");
    }
  }
  if (input.mode === "onsite") {
    if (!isIdentifier(input.roomId)) {
      add("roomId", "REQUIRED_FOR_ONSITE", "Missing room ID");
    }
    if (hasField("meetingCode")) {
      add("meetingCode", "FORBIDDEN_FOR_ONSITE", "meetingCode is not accepted");
    }
  }

  const allowed = new Set([
    "sessionId", "mode", "capacity", "registeredSeats",
    "opensAtIso", "closesAtIso", "meetingCode", "roomId",
  ]);
  for (const key of Object.keys(input)) {
    if (!allowed.has(key)) {
      add(key, "UNKNOWN_FIELD", "Field is not part of the contract");
    }
  }

  if (issues.length > 0) return { ok: false, issues };

  // The casts below occur AFTER all runtime checks.
  const base: SessionBase = {
    sessionId: input.sessionId as string,
    capacity: input.capacity as number,
    registeredSeats: input.registeredSeats as number,
    opensAtIso: input.opensAtIso as string,
    closesAtIso: input.closesAtIso as string,
  };

  if (input.mode === "online") {
    return {
      ok: true,
      data: {
        ...base,
        mode: "online",
        meetingCode: input.meetingCode as string,
      },
    };
  }

  return {
    ok: true,
    data: {
      ...base,
      mode: "onsite",
      roomId: input.roomId as string,
    },
  };
}
~~~

Using the validator:

~~~typescript
const incoming: unknown = {
  sessionId: "session-42",
  mode: "online",
  capacity: 30,
  registeredSeats: 8,
  opensAtIso: "2026-12-20T08:00:00.000Z",
  closesAtIso: "2026-12-22T08:00:00.000Z",
  meetingCode: "meet-42",
};

const result = validateSession(incoming);
if (!result.ok) {
  console.log(result.issues);
} else {
  // result.data is a Session validated at the boundary.
  console.log(result.data.capacity - result.data.registeredSeats);
}
~~~

### Why is the validator structured this way?

- **Accepts `unknown`:** does not assume external data is already trustworthy.
- **Checks shape first:** avoids accessing properties on `null` or arrays as if they were objects.
- **Checks individual fields before cross-field comparisons:** avoids falsely reporting "exceeds capacity" when `capacity` is actually a string or missing.
- **Uses a result with an `ok` branch:** after success, core processing functions work with `Session` without repeating all checks.
- **Errors carry codes and paths:** APIs can return `code`, UIs can attach messages to corresponding fields, and tests can assert stable outcomes.
- **Returned data is constructed fresh from allowed fields:** avoids passing raw uncontrolled objects into the business core.

This illustrative example is designed for JSON inputs and similar data forms. For arbitrary JavaScript objects with getters, unusual prototypes, or concurrently mutable data, appropriate copying/decoding boundaries are needed; checking as above does not mean every dynamic object type is safely handled. Limits on payload length and JSON depth should also be placed at the ingestion layer before the validator runs.

## 6. Systematic Value-Domain Checking

### 6.1. Numbers: bounds, units, and precision

To validate a numeric value, do not stop at `typeof value === "number"`. JavaScript has `NaN` and `Infinity`, which also have type `number`. You must specify:

- Are integers or floating-point numbers allowed? Is `Number.isSafeInteger` required?
- Are there lower/upper bounds? Are boundary values inclusive?
- Is the unit grams, seconds, minutes, percentages, or currency?
- Under what conditions are negative numbers or zero allowed?
- Are there rounding rules, precision requirements, or overflow risks?

For example, money should be represented as **integers of the smallest business unit** or an exact decimal type, avoiding arbitrary binary floating-point addition and subtraction. `totalCents: 1050` is easier to control than `totalDollars: 10.5` when all calculations use cents. For numbers exceeding JavaScript's safe integer range, use appropriate representations such as decimal strings or `BigInt` at defined boundaries.

### 6.2. Strings: non-emptiness, formatting, and normalization

A string may have requirements on length, characters, encoding, uniqueness, or canonical form. For example:

- `sessionId` by convention allows 3–32 ASCII characters; do not blindly apply that regex to human names or Vietnamese text.
- Email addresses should not be validated with a simple homegrown regex and treated as verified ownership; syntax checking and address verification are two separate tasks.
- A string like `"  Room A  "` may need whitespace trimmed, but whether to trim first or reject must be a **contract rule**.
- If comparing codes case-insensitively, agree on normalization and collision handling.

Do not strip characters, coerce types, or alter input data without publishing the rule, because normalization can collapse two distinct values into one or change business meaning.

### 6.3. Dates and times: validating values and semantics

Date/time fields need at least the following answers:

- Is it an **absolute instant** or a **calendar date** in a local timezone?
- Does the input use an offset, UTC `Z`, or a timezone name?
- Is `start < end` ordering or a maximum duration required?
- For recurring schedules, how are daylight saving transitions and non-existent local times handled?

Never compare ambiguous date-time strings lexicographically, especially when multiple formats or offsets exist. Parse into a canonical time representation first, then compare time values. For "birth date" or "holiday," a **calendar date** type is usually needed rather than arbitrarily forcing it into a UTC instant.

### 6.4. Enums, arrays, and nested data

For enums, specify valid values and the policy when a new version introduces values. For arrays, check element count, element types, duplicate elements, ordering, and total size limits. For nested objects, errors should carry specific paths such as `items[2].quantity` so callers know where to fix them.

For example, an order with 100 lines where every line has valid types may still be invalid if two lines share the same `sku` and the contract allows only one line per SKU. **Uniqueness within a collection** is a multi-element invariant and must be checked separately.

## 7. Cross-Field Constraints: Looking at Relationships, Not Just Individual Values

Cross-field conditions typically fall into these groups:

| Group | Example | How to check |
|---|---|---|
| **Comparison** | `registeredSeats <= capacity` | After both values have valid types and domains |
| **Temporal ordering** | `closesAtIso > opensAtIso` | Parse canonical timestamps, then compare |
| **Conditional dependency** | `mode = online` requires `meetingCode` | Discriminated union and conditional branches |
| **Mutual exclusion** | `meetingCode` and `roomId` must not both appear | Check field presence |
| **Totals and components** | `total = subtotal - discount + fee` | Compute using currency and rounding rules |
| **List consistency** | No two lines share the same `sku` | Use a `Set` or keyed lookup structure |
| **State transitions** | Cannot transition directly from `cancelled` to `paid` | Check current state and action |
| **Cross-entity** | `courseId` must exist and belong to the right tenant | Contextual lookup or storage constraint |

### Some conditions cannot be decided from a single standalone record

Suppose a user requests to reserve a seat when `registeredSeats = 29` and `capacity = 30`. The validator confirms the read record is valid. But if two requests increment `registeredSeats` simultaneously, both may "see" one seat left and both succeed. The business contract **never exceed capacity** must also be enforced with an atomic write mechanism, for example:

~~~sql
UPDATE sessions
SET registered_seats = registered_seats + 1
WHERE session_id = :session_id
  AND registered_seats < capacity;
~~~

The application must check the updated row count and combine creating the registration record with updating the seat count in the **same transaction** if both changes must succeed or fail together. If duplicate registrations must be prevented, a unique constraint or equivalent mechanism suitable for concurrency is needed.

A pure validator function and a storage-layer transaction hold **two different responsibilities**: the pure function confirms the validity of observed data; the transaction protects invariants when multiple operations compete to update state.

## 8. How Do JSON Schema and Business Code Work Together?

For systems exchanging JSON, **JSON Schema** helps describe structure, types, numeric ranges, and many conditional rules in a form shareable across parties. Abbreviated example using JSON Schema Draft 2020-12:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": [
    "sessionId", "mode", "capacity", "registeredSeats",
    "opensAtIso", "closesAtIso"
  ],
  "properties": {
    "sessionId": {
      "type": "string",
      "pattern": "^[a-zA-Z0-9][a-zA-Z0-9_-]{2,31}$"
    },
    "mode": { "enum": ["online", "onsite"] },
    "capacity": { "type": "integer", "minimum": 1, "maximum": 500 },
    "registeredSeats": { "type": "integer", "minimum": 0 },
    "opensAtIso": { "type": "string", "format": "date-time" },
    "closesAtIso": { "type": "string", "format": "date-time" },
    "meetingCode": { "type": "string", "minLength": 3 },
    "roomId": { "type": "string", "minLength": 3 }
  },
  "allOf": [
    {
      "if": {
        "properties": { "mode": { "const": "online" } },
        "required": ["mode"]
      },
      "then": {
        "required": ["meetingCode"],
        "not": { "required": ["roomId"] }
      }
    },
    {
      "if": {
        "properties": { "mode": { "const": "onsite" } },
        "required": ["mode"]
      },
      "then": {
        "required": ["roomId"],
        "not": { "required": ["meetingCode"] }
      }
    }
  ],
  "additionalProperties": false
}
~~~

This schema is intentionally abbreviated and **does not replace** a business validator:

- `format: "date-time"` does not guarantee the tool has `format` checking enabled; in Draft 2020-12, `format-assertion` configuration/vocabulary support is needed if you want it enforced as an assertion.
- The schema accepts more RFC 3339 timestamp variants than `parseCanonicalUtc`; if only `.sssZ` is desired, an extra rule must be added.
- `minLength: 3` for `meetingCode` and `roomId` is less strict than `isIdentifier` in the TypeScript example. A production contract must align both places, such as putting the same `pattern` expression into the schema.
- Standard JSON Schema has no general way to state `registeredSeats <= capacity` by referencing another field's value; that rule belongs in the business validator or a mechanism capable of expressing it.
- A schema cannot prove that an ID exists, that the caller has access rights, or that data is free from concurrent write races.

When an organization uses JSON Schema, OpenAPI, or a runtime validation library, it should identify a **single canonical contract source** and how types are generated/shared, avoiding multiple similar descriptions that drift apart. Compilers, schemas, and business validators complement each other; no single mechanism solves everything.

## 9. Data Processing Pipeline at System Boundaries

A practical pipeline can be organized as follows:

~~~text
External source (HTTP, queue, file, legacy database)
                  |
                  v
         Size / syntax limits
                  |
                  v
        Parse into unknown type
                  |
                  v
       Check structure and types
                  |
                  v
      Check domains and normalize
                  |
                  v
     Check cross-field constraints
                  |
                  v
       Validated domain data
                  |
                  v
     Business logic / access control
                  |
                  v
    Updates / I/O with proper guarantees
~~~

This is a conceptual ordering; in implementation, normalization and validation sometimes iterate in a controlled manner. Distinguish two kinds of operations:

- **Parse/normalize:** convert date strings to canonical form, convert units, or trim whitespace *if the contract allows it*. This can modify data.
- **Validate:** verify structure and invariants of data in the form that logic will actually consume.

For instance, if you want to allow quantity `"20"` in a form, define a safe string-to-number conversion step. Do not let one API accept strings while another rejects them for no reason. If normalization occurs, validate the **post-normalization result**, not just the raw initial input.

### Returning errors as part of the contract

An error response can look like:

~~~json
{
  "error": "VALIDATION_FAILED",
  "issues": [
    {
      "path": "registeredSeats",
      "code": "EXCEEDS_CAPACITY",
      "message": "Registered seats exceed capacity"
    },
    {
      "path": "closesAtIso",
      "code": "INVALID_WINDOW",
      "message": "Registration close must be after open"
    }
  ]
}
~~~

Applications should keep error codes stable so clients can handle them programmatically, while messages can be localized. Never include sensitive data, stack traces, or infrastructure details in public responses. If capping the number of returned errors, define selection rules to prevent oversized payloads.

In batch processing, you can collect per-row errors with `rowIndex` and `path`; for operations requiring all items to be valid before writing, validate the entire batch or establish a clear rollback policy. This leverages **separating data from processing**: the validator accepts data, returns errors or valid records, and can be reused across APIs or ingestion pipelines.

## 10. Testing Validators and Invariants

A validator can contain many branches. Build test suites from the **contract specification**, not merely by mirroring conditions already written in code. For the session example:

| Group | Test input | Expected outcome |
|---|---|---|
| Structure | `null`, array, string | `INVALID_OBJECT` |
| Type | `capacity: "20"` | Rejected; no implicit string-to-number conversion |
| Invalid numbers | `capacity: NaN`, `Infinity`, `1.5` | Rejected |
| Lower bound | `capacity: 0` and `capacity: 1` | Rejects 0, accepts 1 |
| Upper bound | `capacity: 500` and `capacity: 501` | Accepts 500, rejects 501 |
| Relationship | `registeredSeats: 21` when `capacity: 20` | `EXCEEDS_CAPACITY` |
| Time | `closesAtIso` equal to or before `opensAtIso` | `INVALID_WINDOW` |
| Online variant | Missing `meetingCode` or extra `roomId` | Corresponding error |
| Onsite variant | Missing `roomId` or extra `meetingCode` | Corresponding error |
| Unknown field | Extra `isAdmin: true` | `UNKNOWN_FIELD` |
| Valid data | Complete and consistent online/onsite session | `ok: true` and correct data |

Unit test cases can be written as:

~~~typescript
// Example using Node.js test runner, same module scope.
import assert from "node:assert/strict";
import { test } from "node:test";

const validSession = {
  sessionId: "session-42",
  mode: "online",
  capacity: 20,
  registeredSeats: 8,
  opensAtIso: "2026-12-20T08:00:00.000Z",
  closesAtIso: "2026-12-21T08:00:00.000Z",
  meetingCode: "meet-42",
};

test("registered seats cannot exceed capacity", () => {
  const result = validateSession({
    ...validSession,
    registeredSeats: 21,
  });
  assert.equal(result.ok, false);
  if (!result.ok) {
    assert.ok(
      result.issues.some(issue => issue.code === "EXCEEDS_CAPACITY")
    );
  }
});

test("valid online session", () => {
  const result = validateSession(validSession);
  assert.equal(result.ok, true);
});
~~~

The snippet assumes `validateSession` is declared in the same module or imported; when integrating into a repository, adjust import paths and TypeScript configuration accordingly. This is an **illustrative learning example**, not output from a project test run.

### Property-based testing

Beyond example cases, you can verify general properties:

- For every successful result, `capacity` is an integer from 1 to 500.
- For every successful result, `0 <= registeredSeats <= capacity`.
- For every successful result, `closesAtIso` is after `opensAtIso`.
- For every valid `online` session, `roomId` is absent from the returned data.
- The validator does not mutate its input; the same unmodified JSON input produces the same output.

Properties help uncover unanticipated edge cases. Still, testing does not prove every input is valid: invariants, runtime limits, and concurrent write flows still require review.

## 11. Common Design Mistakes

| Mistake | Why it is dangerous | How to fix it |
|---|---|---|
| Checking only types | `capacity` has type `number` yet is negative or exceeds limits | Check domains and units |
| Using `as SomeType` instead of a validator | External data is typed without runtime checking | Accept `unknown`, validate, then use |
| Using `if (!value)` for all fields | Mistakenly rejects `0` or `false` | Check missing, `null`, and empty values separately |
| Comparing cross-field before validating types | May trigger implicit coercion, producing wrong results and misleading errors | Validate individual fields first, cross-field rules second |
| Silently coercing strings to numbers or auto-fixing data | Input meaning changes, making results hard to reproduce | Publish normalization steps and validate their output |
| Using timestamps with implicit timezones | Same data yields different results across environments | Define format, timezone, and conversion rules |
| Checking `courseId` existence via one read and assuming it stays valid | Concurrent deletes/writes still break consistency | Use storage constraints, transactions, or appropriate mechanisms |
| Rewriting the same rules in every layer | API, batch, and database validators easily drift apart | Use a shared contract specification and assign enforcement points |
| Returning errors as a single generic string | Clients struggle to bind errors to fields and write tests | Return structured error codes, paths, and messages |
| Re-validating the same data in every small function | Code duplication and unnecessary overhead | Validate at trust boundaries; keep validated domain types |
| Treating the DB schema as the complete contract | DB does not know all business relationships, permissions, or external interactions | Combine schemas, domain validators, and storage constraints |

## 12. Cost, Performance, and Evolvability

Validation also has CPU and memory costs. On large datasets, checking each element can be substantial work. The right optimization depends on requirements:

- **Validate once at the boundary:** once a validated data structure is created, let internal functions trust the contract instead of re-parsing everything in every loop.
- **Set limits before deep parsing:** cap request size, item count, and nesting depth appropriately to keep oversized data from exhausting resources.
- **Batch when appropriate:** aggregate per-row errors during ingestion; balance detailed feedback against the cost of allocating millions of error objects.
- **Measure before optimizing:** benchmark representative real payloads, separating decoding, validation, I/O, and write times.
- **Separate memory layout from validation rules:** domain types can be converted into contiguous arrays, SoA, ECS, or SIMD paths in performance-critical steps; value-domain contracts must still be enforced where data enters.

When changing a contract, define a **version compatibility** policy:

1. Is the new field required or optional? How should legacy data missing the field be handled?
2. Does tightening a value domain invalidate already-stored data?
3. Might older clients send old enums or previously valid fields?
4. Do we need to migrate old data, run two versions in parallel, or support reading legacy versions?
5. Who owns the contract, and how are rejection rates monitored after deployment?

**Do not treat validation as just a quick `if` block.** It is part of the interface between components and must be evolved deliberately.

## 13. Practical Workflow for a New Data Type

**Step 1 — Write down semantics.** What does the data represent, who creates it, who may edit it, and what units are used?

**Step 2 — List fields.** For each field, note type, required/optional, nullable or not, default value, and meaning when omitted.

**Step 3 — Define domains.** Numeric bounds, string lengths, enums, date-time formats, array element counts, and precision.

**Step 4 — Identify cross-field invariants.** Comparisons, conditional dependencies, uniqueness, total–component relationships, and state transitions.

**Step 5 — Classify context-dependent rules.** Mark checks requiring the database, access permissions, current time, external state, or atomic operations.

**Step 6 — Design error outputs.** Decide how to return `path`, `code`, messages, fail-fast vs. error accumulation based on client needs.

**Step 7 — Write validators and tests.** Cover boundaries, wrong types, invalid values, cross-field rules, and valid scenarios.

**Step 8 — Connect the layers.** Control decoding, runtime validation, business rules, and transactions at their responsible points; do not let unvalidated data flow straight into the processing core.

## 14. Practice Exercises

### Exercise A — Contract for an order

Design `OrderInput` containing order lines, `subtotalCents`, `discountCents`, and `totalCents`. Specify types and domains for each field, how totals are calculated, and the condition `discountCents <= subtotalCents`. If sale prices are determined by the system rather than the buyer, point out which field **should not be trusted from the client**.

**Passing criteria:** do not use binary floating-point numbers for money when exact results are required; validate totals, quantities, and units.

### Exercise B — Two payment variants

Design a payment contract where `kind = "bank_transfer"` requires `bankReference` or `kind = "card"` requires `paymentToken`. Variant-specific fields must not appear together. Write a tagged union and at least six invalid/valid test payloads.

**Passing criteria:** explain why checking each field only as "is a string" is insufficient; do not log sensitive card data in error logs.

### Exercise C — Time interval

Write a validator accepting `startsAtIso`, `endsAtIso`, and `maxDurationMinutes`. Require end time to be after start time, not exceeding the allowed limit, and both having explicit timezones. Test equal timestamps, invalid formats, exceeding limits, and differing offsets.

**Passing criteria:** compare true instants after parsing and know which rules belong to format vs. value domains.

### Exercise D — Validation is not enough under contention

Suppose two learners simultaneously register for the last seat in a class. State what a pure validator can check, what must be delegated to a transaction or atomic update, and what test proves the system never overbooks beyond capacity.

**Passing criteria:** distinguish input record validity from system-wide invariants under concurrent operations.

## 15. Self-Assessment Checklist

- [ ] Fields have clear names, types, units, meanings, and required/optional statuses.
- [ ] Separate rules exist for missing fields, `null`, empty strings, `0`, and `false`.
- [ ] Numeric limits, precision, enums, string formats, and time formats are defined.
- [ ] Cross-field invariants are written as testable conditions.
- [ ] Untrusted data is validated at runtime, not merely cast statically.
- [ ] Cross-field checks only run once participating values are sufficiently validated.
- [ ] Normalization has clear rules and post-normalization results are re-validated.
- [ ] The validator returns results or errors with codes/paths for the caller to handle.
- [ ] Existence, permission, and concurrent update constraints are assigned to appropriate layers.
- [ ] Contracts across code, interchange schemas, and storage do not contradict each other.
- [ ] Tests cover boundary values, wrong types, conditional variants, and valid data.
- [ ] When changing schemas/value domains, legacy data and client compatibility are considered.

## Conclusion

A reliable data contract must pass **three layers of validation**: **valid types and shape → valid value domains → valid cross-field relationships**. For untrusted data, validate at the boundary, return explicit results and errors, and let the business core process data with clear contracts. Conditions depending on permissions, external entities, or concurrent updates still require dedicated enforcement mechanisms.

Clarifying contracts early reduces hidden state, decouples data from processing, and curbs bugs when moving data across APIs, memory, services, and storage systems. When later optimizing memory layout, locality, batching, or SIMD, business invariants remain the standard that must be preserved.

# Flexible Schemas and the Risk of Pushing Compile-Time Errors to Runtime

In **Data Oriented Programming (DOP)**, data is typically represented explicitly as records, lists, key–value maps, and simple structures; data-processing functions are separated from storage or orchestration. This makes it easy to share one model across many operations and reduces reliance on class hierarchies. However, **flexibility of data representation does not automatically guarantee contract correctness**. If you drop field and type constraints without replacing them with matching checks, many bugs that could have been caught at compile time will only surface when the program runs on real data.

This lesson belongs to the **Data Contracts** chapter and focuses on choosing a schema flexible enough to evolve while remaining semantically clear, verifiable, and safe at system boundaries. The goal is to understand *where errors will be caught, by which mechanism*, and *who is responsible when data changes*.

> **Principle:** There is no rule saying "the more flexible the schema, the better" or "the stricter the schema, the safer." Good DOP software allows controlled data evolution while turning critical invariants into contracts enforced by static types, runtime validation, business checks, and storage constraints where appropriate.

## 1. "Flexible Schema" Can Mean Different Things

A **schema** describes data fields, types, requiredness, nested structures, and optionally value domains. A **flexible schema** is a design permitting some variation in accepted data, such as optional fields, extensible field maps, multiple event variants, or coexisting versions.

In practice, at least four common forms of flexibility appear:

| Mechanism | Example | Benefit | Risk without conventions |
|---|---|---|---|
| **Optional fields** | `score?: number` | Compatible with sources lacking scores | Cannot distinguish "not yet available," "not applicable," and "forgot to send." |
| **Open field maps** | `metadata: Record<string, unknown>` | Lets producers attach extra attributes | Types/meanings unknown upfront; easy to mistype keys. |
| **Multiple variants** | Events `lesson.completed` and `lesson.started` | Represents multiple business cases | Handlers can miss a new variant. |
| **Multiple schema versions** | `schemaVersion: 1` or `2` | Incremental rollout and migration | The same field name can carry different meanings. |

Distinguish an **open schema** from **no schema**. An object permitting extra fields can still require core fields, restrict key names, and constrain value types. A document database can also enforce schemas and validation rules. Conversely, a statically typed record can still receive bad data over HTTP if unchecked at runtime.

Flexibility may live in the **logical model**, the **interchange format**, **storage**, or solely in the **migration path between versions**. Explicitly state which layers are open and which must remain closed.

## 2. Which Errors Are Caught at Compile Time vs. Runtime?

In a statically typed language like TypeScript, the compiler can catch accessing a non-existent field or passing the wrong type **when data is modeled with sufficiently precise types**. For example:

```ts
type LessonCompleted = Readonly<{
  eventType: "lesson.completed";
  learnerId: string;
  lessonId: string;
}>;

function handleCompleted(event: LessonCompleted): string {
  return event.lessonId;
}

// If you write `event.lesssonId` (extra s),
// TypeScript reports: Property 'lesssonId' does not exist.
```

If replaced with dynamic structures and `any`, the type checker can no longer catch that bug:

```ts
function handleLoosely(event: any): unknown {
  return event.lesssonId; // Compiles, but can return undefined.
}

const raw = { learnerId: "L-01", lessonId: "LESSON-01" };
console.log(handleLoosely(raw)); // undefined
```

The error **shifted its detection point**: instead of an immediate message while writing code, the system may only observe `undefined` at runtime. Worse, the program might not even stop; `undefined` can flow into reports, caches, or databases, causing failures to surface much later and far from their origin.

That **does not mean every flexible schema loses static checking**. We can use `unknown` instead of `any` to force code to check before use:

```ts
function handleUnknown(event: unknown): string {
  // Cannot access event.lessonId directly:
  // TypeScript requires narrowing the type first.
  if (
    typeof event === "object" && event !== null &&
    "lessonId" in event && typeof event.lessonId === "string"
  ) {
    return event.lessonId;
  }
  throw new Error("Data is missing a valid lessonId");
}
```

In the last example, the compiler ensures **a type check exists** before using the field; business rules such as non-empty `lessonId` still need additional validation. Static checks and runtime checks complement each other—neither replaces the other.

### Error detection journey diagram

```mermaid
flowchart TD
    S[Source code and type declarations] --> C{Static checking}
    C -->|Violates declared types| CE[Compile-time error]
    C -->|Valid| R[Run application]
    X[Data from API / queue / file] --> V[Runtime decoding and validation]
    R --> V
    V -->|Violates contract| RE[Boundary data error]
    V -->|Meets contract| D[Trusted domain data within checked scope]
    D --> B[Business context checks]
    B -->|Violates rule| BE[Reject operation]
    B -->|Allowed| P[Transform / persist / output result]
```

No single layer catches all errors. The compiler cannot prove from a `number` declaration that a score lies in `0..100`, or from `string` that a learner has permission to take that lesson. On the other hand, relying solely on runtime checks allows simple field-name typos in source code to be caught much later than necessary.

## 3. Case Study: Lesson Completion Event

A learning platform receives an event when a learner finishes a lesson. Initially, an event might contain:

```json
{
  "eventType": "lesson.completed",
  "schemaVersion": 1,
  "data": {
    "learnerId": "L-01",
    "lessonId": "LESSON-01",
    "completedAtEpochMs": 1796101200000
  },
  "extensions": {
    "client": "mobile",
    "offline": false
  }
}
```

In this example, `completedAtEpochMs` is a timestamp in **milliseconds since the Unix epoch (UTC)**. It is an integer, yet **having type `number` is not enough**: we must also specify that it is non-negative, within JavaScript's safe integer range, and, if business rules require, not too far in the future.

`eventType`, `schemaVersion`, and `data` form the **contract core**; `extensions` allows attaching auxiliary information such as client name or an offline flag. If `extensions` accepts arbitrary values, senders might accidentally transmit huge structures, sensitive data, or value types the receiver does not know how to handle.

We can publish the core contract with static types while permitting a bounded extension area:

```ts
type ExtensionValue = string | number | boolean | null;

type LessonCompletedV1 = Readonly<{
  eventType: "lesson.completed";
  schemaVersion: 1;
  data: Readonly<{
    learnerId: string;
    lessonId: string;
    completedAtEpochMs: number;
  }>;
  extensions?: Readonly<Record<string, ExtensionValue>>;
}>;

function keyForProgress(event: LessonCompletedV1): string {
  return `${event.data.learnerId}:${event.data.lessonId}`;
}
```

This type enables field autocomplete, catches typos inside `data`, and expresses that extensions may be omitted. However, **network payloads cannot be validated by types alone**. In particular, JavaScript can encounter `NaN`, `Infinity`, or unsafe integers; those must be handled before treating the data as trusted.

**Useful design rule:** data that every business operation needs to read must live in the **explicitly named and typed core**. Use extensions only for genuinely optional metadata; never hide mandatory fields like `lessonId` inside `extensions["id"]` just to avoid updating the schema.

## 4. The Cost of Unconstrained Extension

The following errors commonly happen when key–value maps are used instead of domain contracts:

| Risk | Example | Possible consequence |
|---|---|---|
| Misspelled key | `lesssonId` instead of `lessonId` | Data is ignored; progress metrics miss records. |
| Missing field | New release omits `completedAtEpochMs` | Misordered events or inaccurate default timestamps. |
| Wrong type | `"score": "90"` instead of number `90` | Wrong aggregations; string comparison instead of numeric comparison. |
| Out-of-domain value | `"score": 120` | Reports still run yet violate the defined grading scale. |
| Multiple encodings for one meaning | `"mobile"`, `"Mobile"`, `"app"` | Metrics split into artificial buckets. |
| Meaning changed under same key | `duration` changed from seconds to milliseconds | Metrics shift by 1,000x without necessarily raising syntax errors. |
| Version mismatch | Sender uses `score`, receiver only knows `percent` | New field is dropped or misinterpreted. |
| Unbounded extensions | Huge list stuffed into `extensions` | Higher I/O, memory, storage cost, and service degradation risk. |

Bugs like these do not always throw exceptions immediately. **Running on bad data without failing** can be more dangerous than a clear crash, because reports can stay silently wrong for a long time.

Flexibility also carries organizational cost: teams must agree on who owns field names, value vocabularies, compatibility windows, and how unrecognized extensions are handled. Otherwise, the schema is "open" on paper while turning into inconsistent, implicit assumptions scattered across codebases.

## 5. Validating `unknown` at the Boundary to Uphold Contracts

The following TypeScript example validates version 1 events at the **ingestion boundary**. Input uses `unknown`, forcing the function to check before returning `LessonCompletedV1` to business functions.

```ts
type ValidationResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; errors: readonly string[] }>;

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null && !Array.isArray(value);
}

function isNonBlankString(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

function isSafeEpochMs(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) && value >= 0;
}

function onlyKeys(
  object: Record<string, unknown>,
  allowed: readonly string[]
): boolean {
  return Object.keys(object).every(key => allowed.includes(key));
}

function isExtensionValue(value: unknown): value is ExtensionValue {
  return value === null || typeof value === "string" ||
    typeof value === "boolean" ||
    (typeof value === "number" && Number.isFinite(value));
}

function parseLessonCompletedV1(
  raw: unknown
): ValidationResult<LessonCompletedV1> {
  if (!isObject(raw) ||
      !onlyKeys(raw, ["eventType", "schemaVersion", "data", "extensions"]) ||
      raw.eventType !== "lesson.completed" ||
      raw.schemaVersion !== 1 || !isObject(raw.data)) {
    return { ok: false, errors: ["Invalid event structure or version"] };
  }

  const data = raw.data;
  if (!onlyKeys(data, ["learnerId", "lessonId", "completedAtEpochMs"]) ||
      !isNonBlankString(data.learnerId) ||
      !isNonBlankString(data.lessonId) ||
      !isSafeEpochMs(data.completedAtEpochMs)) {
    return { ok: false, errors: ["Invalid lesson completion data"] };
  }

  const extensions: Record<string, ExtensionValue> = {};
  if (raw.extensions !== undefined) {
    if (!isObject(raw.extensions)) {
      return { ok: false, errors: ["extensions must be an object"] };
    }
    const entries = Object.entries(raw.extensions);
    if (entries.length > 20) {
      return { ok: false, errors: ["Too many extension fields"] };
    }
    for (const [key, value] of entries) {
      if (!/^[a-z][a-zA-Z0-9_]{0,31}$/.test(key) ||
          !isExtensionValue(value) ||
          (typeof value === "string" && value.length > 256)) {
        return { ok: false, errors: [`Invalid extension: ${key}`] };
      }
      extensions[key] = value;
    }
  }

  return {
    ok: true,
    value: {
      eventType: "lesson.completed",
      schemaVersion: 1,
      data: {
        learnerId: data.learnerId,
        lessonId: data.lessonId,
        completedAtEpochMs: data.completedAtEpochMs
      },
      extensions
    }
  };
}
```

This validator separates a **closed core** from **bounded extensions**. Data is reconstructed into a new object containing only checked fields. A validation library or JSON Schema can reduce boilerplate; the core requirement remains that **untrusted inputs must not automatically become domain models**.

Examples of valid and invalid inputs:

```ts
const valid: unknown = {
  eventType: "lesson.completed",
  schemaVersion: 1,
  data: {
    learnerId: "L-01",
    lessonId: "LESSON-01",
    completedAtEpochMs: 1796101200000
  },
  extensions: { client: "mobile", offline: false }
};

const wrong: unknown = {
  eventType: "lesson.completed",
  schemaVersion: 1,
  data: {
    learnerId: "L-01",
    lessonID: "LESSON-01", // Wrong key name
    completedAtEpochMs: 1796101200000
  }
};

console.log(parseLessonCompletedV1(valid).ok); // true
console.log(parseLessonCompletedV1(wrong).ok); // false
```

This function illustrates **structural and local value validation**. It does not check whether the learner exists, whether the lesson belongs to the course, whether the event is a replay, whether the timestamp matches domain state, or whether the sender is authorized to emit the event. Those require contextual data and storage constraints.

Important limits to remember: capping at 20 fields only bounds key count and does not replace **total message size limits** at the HTTP/queue layer; numeric values in `extensions` are checked for finiteness without domain semantics; sensitive fields must still be prohibited by data policy. If messages carry signatures, verifying signatures and provenance belongs at the appropriate boundary.

## 6. JSON Schema: Keeping the Core Tight While Allowing Extensions

You do not have to hand-write every validator. JSON Schema can describe a controlled flexible contract. The snippet below illustrates **part of** the version 1 event schema in draft 2020-12:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["eventType", "schemaVersion", "data"],
  "additionalProperties": false,
  "properties": {
    "eventType": { "const": "lesson.completed" },
    "schemaVersion": { "const": 1 },
    "data": {
      "type": "object",
      "required": ["learnerId", "lessonId", "completedAtEpochMs"],
      "additionalProperties": false,
      "properties": {
        "learnerId": { "type": "string", "minLength": 1 },
        "lessonId": { "type": "string", "minLength": 1 },
        "completedAtEpochMs": { "type": "integer", "minimum": 0 }
      }
    },
    "extensions": {
      "type": "object",
      "maxProperties": 20,
      "propertyNames": { "pattern": "^[a-z][a-zA-Z0-9_]{0,31}$" },
      "additionalProperties": {
        "type": ["string", "number", "boolean", "null"]
      }
    }
  }
}
```

`additionalProperties: false` at the event and `data` levels rejects unknown fields in the core. Conversely, `extensions` permits new key names matching `propertyNames`, within `maxProperties`, with valid value types. That is a **bounded flexible schema**, not an arbitrary object.

**Note the differences between the two examples:** The JSON Schema above does not express JavaScript's safe integer range, numeric finiteness across processing environments, the 256-character cap on extension string values, or the "non-whitespace-only" rule. Extra rules in validation code should be reflected in the formal contract or unified in one place so two validators do not yield conflicting decisions. JSON Schema is declarative; enforcing it on real data requires running a validator supporting that schema version.

Using `additionalProperties: false` is also a **compatibility decision**: older receivers will reject new core fields if senders add them unilaterally. When evolving schemas, establish versioning rules and compatible rollout ordering.

## 7. Versioning and Variants: Staying Flexible Yet Explicit

Suppose in version 2, completion events **require** `scorePercent` (from `0` to `100`), whereas version 1 lacked this field. Never assume old events had a score of `0`—`0` is a business value, distinct from **unknown**.

We can express both versions with a **discriminated union**:

```ts
type LessonCompletedV2 = Readonly<{
  eventType: "lesson.completed";
  schemaVersion: 2;
  data: Readonly<{
    learnerId: string;
    lessonId: string;
    completedAtEpochMs: number;
    scorePercent: number;
  }>;
  extensions?: Readonly<Record<string, ExtensionValue>>;
}>;

type CompletedEvent = LessonCompletedV1 | LessonCompletedV2;

function getScorePercent(event: CompletedEvent): number | null {
  if (event.schemaVersion === 1) {
    return null; // V1 lacks score: unknown, not 0.
  }
  return event.data.scorePercent;
}
```

Because `schemaVersion` has a literal type, the compiler knows the version 2 branch has `scorePercent`. **However, before constructing `LessonCompletedV2` from JSON, the runtime validator must still verify `scorePercent` is a finite number in `0..100`** per the contract. The `number` type alone is insufficient.

A sound version-handling flow:

1. Safely read `eventType` and `schemaVersion` from the untrusted message.
2. Select the validator corresponding to the published version.
3. Reject or route to a dedicated handler if the version is unsupported; never blindly read a newer version as an older one.
4. Translate legacy data into a unified internal representation (*upcast*) when a semantically sound conversion exists; if missing data cannot be inferred, explicitly represent it as unknown.
5. Only then call business functions, and persist/emit results under the chosen output version.

When no semantically sound conversion exists, keeping multiple explicitly contracted handling branches is safer than inventing misleading default values. For historical event logs, preserving and accurately reading original versions is also essential for consistent replay.

## 8. System Design: Open Where Needed, Closed Where It Matters

A DOP data architecture can partition boundaries as follows:

```text
External source / JSON / queue (untrusted)
    ↓ decode + check version + check schema
Validated event (tight core, bounded extensions)
    ↓ rule-based normalization or upcast
Stable domain data model
    ↓ pure functions: progress, metrics, new state
Explicitly contracted results
    ↓ adapters: write DB, expose API, emit events
External world
```

**Separating processing from data models** does not mean letting every function accept `Record<string, unknown>`. That would force each function to check keys, cast types, and pick defaults, leading to inconsistent definitions of validity. A better solution is to keep flexibility at ingestion/versioning/metadata boundaries, then map into a **sufficiently strict model** for core business logic.

For example, a function counting completions only needs a list of validated records:

```ts
type CompletionRecord = Readonly<{
  learnerId: string;
  lessonId: string;
  completedAtEpochMs: number;
}>;

function countCompletions(
  records: readonly CompletionRecord[],
  lessonId: string
): number {
  return records.filter(record => record.lessonId === lessonId).length;
}
```

Here, `countCompletions` counts **completion records**, not necessarily **distinct learners**. If one learner can emit the same event multiple times, deduplication by event ID or business key is needed before using the result as a completed-learner count. Collection-wide constraints like uniqueness are not guaranteed by the `CompletionRecord` type alone.

### Choosing the right level of flexibility

| Design choice | Suitable when | What to control |
|---|---|---|
| **Closed schema** | Internal contract is stable, high precision needed | Field changes require version bumps/coordinated rollouts. |
| **Tight core + bounded extensions** | Events and APIs need metadata extensibility while core logic stays stable | Cap sizes/types/key names; never replace required fields with metadata. |
| **Type and version unions** | Multiple variants/schema generations with distinct meanings exist | Exhaustive branch handling, upcast rules, and unknown-version policies. |
| **Fully dynamic data** | Data exploration or tools browsing unknown schemas | Every consumer must narrow types; limit business assumptions and track errors. |

You do not need to close every field if an application genuinely must accept unforeseen data. Yet for fields governing money, permissions, state, or learning progress, **contract clarity is usually worth far more than saving a few lines of type declarations**.

## 9. Connection to Immutability, Batch Processing, and Performance

One benefit of explicit data models is that compute functions can take normalized inputs and return new outputs, avoiding unintended shared-state mutations. Immutable data reduces the places you have to reason about during testing; however, TypeScript's `readonly` is a type check, not runtime memory freezing.

When moving data from flexible records into **batch** processing, schemas also protect computations. For instance, an analytics job might extract `completedAtEpochMs` from events into a `Float64Array` for contiguous scanning. If an event sends timestamps in **seconds** instead of **milliseconds**, the numeric type still matches while results become wildly wrong. Contract-governed unit normalization is a correctness prerequisite before optimization.

Techniques like **Structure of Arrays (SoA)**, **memory locality**, **SIMD**, or **Entity Component System (ECS)** can cut access overhead or boost throughput on suitable workloads. They do not replace schemas: an SoA system must still guarantee aligned column lengths and matching entity indices; an ECS system must still agree on component meanings. Choose physical layouts based on concrete measurements, because converting from dynamic data to columns carries overhead and not every operation benefits.

Do not re-validate the entire schema **on every element inside every hot loop** if data has already been validated and packaged at a trusted boundary. Instead, validate at ingress, preserve invariants during transformations, and re-check when data crosses a new trust boundary. If a pipeline mutates data in place, manage memory ownership so already-validated contracts are not broken.

## 10. Operational and Testing Practices to Surface Errors Early

Flexible schemas require clear engineering discipline:

1. **Publish contracts:** field names, units, types, value domains, required/optional flags, versions, and unknown-field rules must be thoroughly documented.
2. **Use static types where structure is known:** avoid spreading `any` through the app; use `unknown` for untrusted inputs and `union` types for concrete variants.
3. **Validate at boundaries:** check structure, values, sizes, and versions; pass only qualifying data into domain models. Check permissions and system-state conditions where full context is available.
4. **Enforce extension policies:** specify who may add keys, naming rules, size limits, banned sensitive data, and legacy version support windows.
5. **Make errors explicit:** return errors with codes and field paths (e.g., `data.lessonId`), log version/producer info per security policy; avoid turning errors into unagreed default values.
6. **Test contracts:** include valid data, missing fields, wrong types, misspelled keys, out-of-range numbers, unknown keys, unsupported versions, oversized payloads, `null` fields, unit changes, and cross-field rules.
7. **Monitor invalid data:** track rejection rates by error code and version to catch schema drift between services after deployments.

Some tests can be expressed directly in a table:

| Input | Expected result | Reason |
|---|---|---|
| Valid V1, no `extensions` | Accepted | Metadata is optional. |
| V1 with `data.lessonID` instead of `lessonId` | Rejected | Wrong core field name; missing `lessonId`. |
| V1 with timestamp `-1` | Rejected | Outside defined timestamp domain. |
| V1 with `extensions.client = "mobile"` | Accepted | Extension field complies with rules. |
| V1 with `extensions.score = { "raw": 90 }` | Rejected | Object-typed extension value is disallowed. |
| Unsupported `schemaVersion = 3` | Rejected or quarantined with logging | Do not guess structure of newer versions. |
| Valid data but learner lacks permission | Operation rejected | Schema validity does not imply business authorization. |

### Scenario exercise

The analytics team wants to add `deviceType` to every lesson completion event; the product team wants to start storing `scorePercent` to decide certificate issuance. Design both changes and answer:

1. Which field belongs in `extensions` and which must become explicitly contracted core data? Why?
2. If older releases omit `scorePercent`, should it default to `0`? How should "unknown" be represented?
3. In TypeScript, why does `any` surface misspelled field names later than `unknown` or concrete types?
4. If V2 events are sent to a partially upgraded service, what versioning policy and rollout order prevent corrupted metrics?
5. When processing millions of events with SoA/SIMD, which step ensures all timestamps share the same unit and columns remain aligned per record?

**Takeaway:** Flexible schemas are valuable when systems must evolve and exchange data across parties. Danger arises when flexibility turns into **absence of contracts**, letting wrong fields, wrong types, or wrong meanings slip past compilation and silently manifest at runtime. Effective DOP keeps data explicit, validates at boundaries, models variants and versions clearly, and only then feeds controlled data into simple transformations or performance-optimized pipelines.

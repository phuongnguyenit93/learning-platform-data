# Versioning Data Independently of Source Code Versions

In **DATA_ORIENTED_PROGRAMMING**, data has its own contract: a record must be interpreted according to the exact **types, units, value domains, field semantics, and point in time** under which it was created. Source code can change weekly, whereas an archive file, event in a log, or backup can persist for years. Relying solely on the current application version number to decode all data risks reading old records under new rules and returning **syntactically valid yet semantically wrong results**.

**Versioning data independently of source code versions** means identifying and controlling changes to the **data contract**, rather than assuming every software change alters data, or that every record was written by the same release. A new program can read multiple old schemas simultaneously; conversely, two program versions can write the same agreed schema during a rolling deployment.

This lesson belongs to the **Schema Evolution** chapter of the **DATA_ORIENTED_PROGRAMMING** module. We will distinguish kinds of versions, analyze compatibility between readers and writers, design controlled data transitions, implement a TypeScript example reading two learning-event versions, and connect this to snapshots, batch processing, columnar data, ECS, and SIMD. The overarching focus is **contract correctness first, memory and performance optimization second**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **code/release version**, **data schema version**, **dataset revision**, **computation rule version**, and **event log offset**.
- Explain why data needs a schema identifier or lookup binding **even after source code has changed**.
- Analyze read/write compatibility between producers and consumers, especially during rolling deployments and when reading long-lived stored data.
- Recognize compatible vs. contract-breaking changes: adding fields, changing types, changing units, changing the meaning of `null`, changing IDs, and changing rounding policies.
- Design a `wire version → validation → upcast → canonical domain representation` pipeline without losing data or fabricating historical values.
- Implement a TypeScript decoder branching on v1/v2 schemas, preserving exact arithmetic, and rejecting **lossy downgrades**.
- Propose an `expand → migrate → contract` strategy and control dual-read, dual-write, idempotency, rollback, checkpoints, and audits.
- Organize conversions into batches/columnar projections for ECS/SIMD while preserving schema versions, snapshots, and field semantics.

## 2. The Problem: A Code Release Does Not Transform Old Data

Suppose version 1 of an online learning platform stores study events with these fields:

```json
{
  "schemaVersion": 1,
  "eventId": "EV-1001",
  "studentId": "ST-01",
  "courseId": "CO-01",
  "durationSeconds": 3,
  "occurredAt": "2025-06-15T10:20:30.000Z"
}
```

Later, finer reporting requirements demand millisecond precision and distinguishing client type when available:

```json
{
  "schemaVersion": 2,
  "eventId": "EV-1002",
  "studentId": "ST-01",
  "courseId": "CO-01",
  "durationMs": "1500",
  "clientType": "mobile",
  "occurredAt": "2025-06-15T10:20:33.000Z"
}
```

This change is not merely renaming `durationSeconds` to `durationMs`: **the unit changed from seconds to milliseconds**, the wire type changed from JSON number to canonical integer string, and input precision increased. If new code takes `3` from a v1 record and interprets it as `3 ms`, statistics are off by **1,000×** without `JSON.parse` raising any error.

A system that knows only the currently running source-code version also cannot tell whether stored data was written under v1 or v2. When upgrading, old data **does not mutate automatically on disk**, in message logs, or in backups.

**Principle:** a record's format and meaning must be determined by the **contract attached to the record or its containing data source**. Never use deployment date or running binary version as an implicit decoder for all historical data.

## 3. Types of Versions Commonly Conflated

| Version type | Question answered | Example | When does it change? |
| --- | --- | --- | --- |
| **Code release/build** | Which code is running? | `2026.12.3`, commit hash | Algorithm, logging, UI, or dependency edits |
| **Data schema version** | What structure and semantics do these bytes/fields have? | `learning.session@2` | Type, unit, requiredness, or data semantics change |
| **Dataset revision / snapshot** | Which point-in-time data state is being read? | `catalogRevision=521` | Records added/edited/deleted while schema may stay constant |
| **Event sequence / offset** | How far have we read in the event stream? | `partition=3, offset=9001` | New messages appended to log |
| **Rule/model version** | Which calculation rules apply? | `pricingRules=7` | Taxes, discounts, formulas, or models change |
| **API version** | Which interface contract does the consumer call? | `/api/v2` | Public interface changes |

For example, release `app 5.7` can **read schemas 1 and 2**, yet still **write schema 1** because old consumers have not upgraded. Once consumers are compatible, that same app release or another can be configured to write schema 2. Meanwhile, a dataset can absorb millions of new records without changing schema numbers.

There is no mandatory equality `appVersion = schemaVersion = revision`. Using one number for everything causes UI tweaks to unnecessarily "bump data versions," or unit changes to go unmarked because "the app version wasn't bumped."

## 4. Which Data Unit Should Carry the Version?

You do not always need to repeat `schemaVersion` in every row; where to place the version depends on the likelihood of **mixing schemas** and storage boundaries.

| Unit | Possible version location | Condition for use |
| --- | --- | --- |
| Independent message/event | Per-message envelope | A topic/log may contain both v1 and v2 |
| Single-schema file | File header/metadata | Contents strictly match declared schema, verified on read |
| Parquet/Arrow dataset | File/batch/dataset schema metadata | Managing field changes and multiple files across versions |
| Database table | DB migration/schema metadata | Distinguish DB schema from payload version if a column holds mixed JSON |
| Snapshot/cache | Snapshot and schema metadata | Cache keys must distinguish data source/version when outputs depend on them |
| Multi-type events in one log | `schemaId` + `schemaVersion` or schema fingerprint | Avoid confusing v2 of type A with v2 of type B |

An envelope might look like:

```json
{
  "schemaId": "learning.session",
  "schemaVersion": 2,
  "messageId": "MSG-102",
  "payload": {
    "eventId": "EV-1002",
    "studentId": "ST-01",
    "courseId": "CO-01",
    "durationMs": "1500",
    "clientType": "mobile",
    "occurredAt": "2025-06-15T10:20:33.000Z"
  }
}
```

In the TypeScript example below, to focus on data conversion, `schemaVersion` sits directly on the event object. In systems with multiple event types, include `schemaId` or an unambiguous payload-type identifier. **A version without a namespace** is usually insufficient for a decoder shared across multiple message types.

## 5. Reader/Writer Compatibility Is a Two-Way Relationship

When two versions coexist, answer **who reads whose data**, rather than saying generically "backward compatible."

| Scenario | Verification question | Example |
| --- | --- | --- |
| **New reader reads old writer** | Does new code understand v1 data accurately? | Reader v2 converts `durationSeconds` to `durationMs` accurately |
| **Old reader reads new writer** | Does old code understand v2 data? | Reader v1 knowing only seconds won't know `durationMs` |
| **One reader reads multiple versions** | Does validation branch by schema? | Reader accepts v1/v2 and builds canonical model |
| **New producer still writes old version** | Does it preserve contracts for unupgraded consumers? | New code runs new logic while emitting v1 events |
| **Accessing historical records** | Does current reader decode years-old data accurately? | Replays v1 and v2 without guessing from `appVersion` |

The terms **backward** and **forward compatibility** are sometimes phrased from differing perspectives in technical docs; when designing protocols, always write **`reader X` reads `writer Y`** in an explicit matrix to prevent misunderstandings.

Example published matrix:

| Reader | Writer v1 | Writer v2 |
| --- | --- | --- |
| Reader v1 (understands v1 only) | PASS | FAIL |
| Reader v2 (has v1/v2 decoders) | PASS | PASS |

If old consumers cannot read v2, **do not switch writers to v2 before those consumers upgrade or retire**. Producers and consumers running the same source-code release is not mandatory; adhering to read/write contracts is what matters.

## 6. Classifying Schema Changes by Risk Level

| Change | When can it be compatible? | Breaking risk |
| --- | --- | --- |
| Add optional field | Old readers are allowed to ignore unknown fields | Strict readers reject; business semantics can still shift |
| Add required field | Old writers already supply valid values or new readers have clear missing rules | Old data lacks the field and cannot invent values |
| Rename field | Explicit alias/migration exists | Old readers cannot find the old field |
| Change `int` to `long` | Same meaning, shared domain limits, codec support | New values exceed old bounds |
| Change `number` to decimal string | Readers updated accordingly | Old libraries expect JSON numbers |
| Change unit seconds to milliseconds | Exact conversion and explicit version exist | Same number misinterpreted off by 1,000× |
| Change missing/`null` | Both states explicitly defined as equivalent | PATCH/audits lose distinction between "unsent" and "cleared" |
| Change enum | Old readers have an explicit unknown branch | New enum value misroutes logic or throws |
| Reorder fields in JSON object | Software relies solely on keys, not serialized bytes | Byte signatures or canonical JSON contracts may break |
| Remove field | All active readers have stopped using it | Old consumers depending on field fail |
| Change field semantics while keeping name/type | Almost always needs a new contract or explicit migration | **Semantic errors do not fail parsing** |

Even "adding an optional field" is not automatically safe. If a v1 reader uses a **strict schema** rejecting unknown fields, v2 adding a field breaks compatibility; if the new field governs authorization or computation results, old readers **ignoring** it can be even more dangerous. Evaluate **syntax, semantics, and security**, not merely whether the parser completes.

## 7. One Event, Two Schemas, One Internal Canonical Representation

We model learning activity events:

**Schema v1:**

```json
{
  "schemaVersion": 1,
  "eventId": "EV-1001",
  "studentId": "ST-01",
  "courseId": "CO-01",
  "durationSeconds": 3,
  "occurredAt": "2025-06-15T10:20:30.000Z"
}
```

**Schema v2:**

```json
{
  "schemaVersion": 2,
  "eventId": "EV-1002",
  "studentId": "ST-01",
  "courseId": "CO-01",
  "durationMs": "1500",
  "clientType": "mobile",
  "occurredAt": "2025-06-15T10:20:33.000Z"
}
```

Rules:

1. `eventId`, `studentId`, `courseId` are **IDs**, not numbers. They match `[A-Z][A-Z0-9-]{0,31}`.
2. `occurredAt` is a **canonical UTC instant** `YYYY-MM-DDTHH:mm:ss.sssZ`; never substitute read/replay time for event time.
3. v1: `durationSeconds` is a safe integer from **0 to 86,400**.
4. v2: `durationMs` is a **canonical decimal integer string**, from **0 to 86,400,000**. Milliseconds need not be divisible by 1,000.
5. v2 has `clientType` as `"unknown"`, `"web"`, or `"mobile"`. v1 **did not collect this field**; when upcasting v1 to the canonical representation, use `"unknown"` meaning **"not known,"** never guess `"web"`.
6. Both schemas **reject extra fields** in this example. Other protocols may permit unknown fields, provided that policy is published and tested.

Canonical in-memory representation:

```ts
type ClientType = "unknown" | "web" | "mobile";

type SessionEvent = Readonly<{
  eventId: string;
  studentId: string;
  courseId: string;
  durationMs: bigint;
  occurredAtEpochMs: number;
  clientType: ClientType;
  sourceSchemaVersion: 1 | 2;
}>;
```

`sourceSchemaVersion` preserves **provenance**, while `durationMs` is the **canonical unit for computation**. When the new application ingests a v1 event, it does not permanently rewrite the original record; it produces a uniformly typed domain value for algorithms. This is **upcasting on read**, not on-disk data migration.

## 8. TypeScript/Node.js: Decoding and Upcasting Under Contract

This example targets **Node.js 20+ and TypeScript**. Functions process a complete JSON event without opening files or accessing databases. Outer layers must frame records and bound bytes before calling the codec; the example still checks limits so oversized JSON objects are rejected.

### 8.1. Core Validators

```ts
type ClientType = "unknown" | "web" | "mobile";

type SessionEvent = Readonly<{
  eventId: string;
  studentId: string;
  courseId: string;
  durationMs: bigint;
  occurredAtEpochMs: number;
  clientType: ClientType;
  sourceSchemaVersion: 1 | 2;
}>;

const MAX_EVENT_JSON_BYTES = 2048;
const MAX_DURATION_SECONDS = 86_400;
const MAX_DURATION_MS = 86_400_000n;
const ID_PATTERN = /^[A-Z][A-Z0-9-]{0,31}$/;
const MS_DECIMAL = /^(0|[1-9][0-9]*)$/;
const UTC_MS =
  /^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z$/;

function hasOwn(object: object, key: string): boolean {
  return Object.prototype.hasOwnProperty.call(object, key);
}

function requireId(value: unknown, name: string): string {
  if (typeof value !== "string" || !ID_PATTERN.test(value)) {
    throw new TypeError(name + " must be a valid ASCII ID");
  }
  return value;
}

function requireUTCInstant(value: unknown): number {
  if (typeof value !== "string" || !UTC_MS.test(value)) {
    throw new TypeError("occurredAt must be UTC ISO with 3 ms digits");
  }
  const epochMs = Date.parse(value);
  if (!Number.isSafeInteger(epochMs) ||
      new Date(epochMs).toISOString() !== value) {
    throw new RangeError("occurredAt is not a valid instant");
  }
  return epochMs;
}

function asRecord(value: unknown): Record<string, unknown> {
  if (value === null ||
      typeof value !== "object" ||
      Array.isArray(value)) {
    throw new TypeError("Event must be a JSON object");
  }
  return value as Record<string, unknown>;
}

function requireExactFields(
  object: Record<string, unknown>,
  fields: readonly string[]
): void {
  const allowed = new Set(fields);
  for (const key of Object.keys(object)) {
    if (!allowed.has(key)) {
      throw new TypeError("Field not in schema: " + key);
    }
  }
  for (const key of fields) {
    if (!hasOwn(object, key)) {
      throw new TypeError("Missing field: " + key);
    }
  }
}

function requireClientType(value: unknown): ClientType {
  if (value === "unknown" || value === "web" || value === "mobile") {
    return value;
  }
  throw new TypeError("Invalid clientType");
}
```

The check in `requireUTCInstant` does more than regex matching: it parses and **round-trips** back to canonical UTC form. Nonexistent calendar dates, out-of-range seconds, or silently normalized strings are rejected. Both v1 and v2 in this example fix precision at **milliseconds**; future microsecond precision needs a new codec/version rather than silently squeezing into `Date`.

`requireExactFields` intentionally enforces the **exact field set** for each schema. Systems wishing to permit unknown optional fields can adapt it, but should never use a single shared field set where missing v1/v2 fields automatically get defaults.

### 8.2. Schema Branching and Canonical Value Construction

```ts
function decodeSessionEvent(json: string): SessionEvent {
  if (typeof json !== "string" ||
      Buffer.byteLength(json, "utf8") > MAX_EVENT_JSON_BYTES) {
    throw new RangeError("JSON event too large or wrong type");
  }

  let raw: unknown;
  try {
    raw = JSON.parse(json) as unknown;
  } catch {
    throw new SyntaxError("Invalid JSON event");
  }
  const data = asRecord(raw);
  const version = data.schemaVersion;
  if (version !== 1 && version !== 2) {
    throw new RangeError("Unsupported schemaVersion");
  }

  const commonFields = [
    "schemaVersion", "eventId", "studentId",
    "courseId", "occurredAt",
  ] as const;

  requireExactFields(
    data,
    version === 1
      ? [...commonFields, "durationSeconds"]
      : [...commonFields, "durationMs", "clientType"]
  );

  const eventId = requireId(data.eventId, "eventId");
  const studentId = requireId(data.studentId, "studentId");
  const courseId = requireId(data.courseId, "courseId");
  const occurredAtEpochMs = requireUTCInstant(data.occurredAt);

  if (version === 1) {
    const seconds = data.durationSeconds;
    if (typeof seconds !== "number" ||
        !Number.isSafeInteger(seconds) ||
        seconds < 0 ||
        seconds > MAX_DURATION_SECONDS) {
      throw new RangeError("Invalid v1 durationSeconds");
    }
    return Object.freeze({
      eventId, studentId, courseId, occurredAtEpochMs,
      durationMs: BigInt(seconds) * 1000n,
      clientType: "unknown" as const,
      sourceSchemaVersion: 1 as const,
    });
  }

  const millis = data.durationMs;
  if (typeof millis !== "string" ||
      millis.length > 8 ||
      !MS_DECIMAL.test(millis)) {
    throw new TypeError("v2 durationMs must be a canonical integer string");
  }
  const durationMs = BigInt(millis);
  if (durationMs > MAX_DURATION_MS) {
    throw new RangeError("v2 durationMs out of range");
  }
  return Object.freeze({
    eventId, studentId, courseId, occurredAtEpochMs,
    durationMs,
    clientType: requireClientType(data.clientType),
    sourceSchemaVersion: 2 as const,
  });
}
```

**Explanation of conversions:**

- For v1, `BigInt(seconds) * 1000n` is an **exact** unit conversion, avoiding unchecked large multiplication in `number`.
- V1 lacks `clientType`: `"unknown"` records the **truth "never captured,"** not an invented value. If a business rule requires knowing `web/mobile`, old records cannot satisfy it and must be rejected or flagged as insufficient data.
- For v2, string `"1500"` converts to `1500n`, preserving millisecond precision.
- `sourceSchemaVersion` is **provenance** of the decoded record. It is not the source-code version, not the algorithm version, and does not determine event chronological ordering.

If a message lacks `schemaVersion`, the codec **does not guess from field names**. An unversioned legacy format can still be supported via metadata on a **known data source**, provided it is an evidence-backed migration rule (e.g., files from an archive documented as v1), not guessing on arbitrary inputs.

## 9. Writing v2 and Rejecting Lossy Downgrades

Once in the internal model, new producers can emit schema v2 events. The encoder must **re-validate the contract at runtime** before emitting; TypeScript annotations do not validate objects originating from external sources.

```ts
function checkedDomain(event: SessionEvent): void {
  requireId(event.eventId, "eventId");
  requireId(event.studentId, "studentId");
  requireId(event.courseId, "courseId");
  if (typeof event.durationMs !== "bigint" ||
      event.durationMs < 0n ||
      event.durationMs > MAX_DURATION_MS) {
    throw new RangeError("durationMs out of range");
  }
  requireClientType(event.clientType);
  if (typeof event.occurredAtEpochMs !== "number" ||
      !Number.isSafeInteger(event.occurredAtEpochMs)) {
    throw new RangeError("occurredAtEpochMs must be a safe integer");
  }
  const date = new Date(event.occurredAtEpochMs);
  if (!Number.isFinite(date.getTime())) {
    throw new RangeError("occurredAtEpochMs outside Date range");
  }
  requireUTCInstant(date.toISOString());
}

function encodeSessionV2(event: SessionEvent): string {
  checkedDomain(event);
  const wire = {
    schemaVersion: 2,
    eventId: event.eventId,
    studentId: event.studentId,
    courseId: event.courseId,
    durationMs: event.durationMs.toString(),
    clientType: event.clientType,
    occurredAt: new Date(event.occurredAtEpochMs).toISOString(),
  };
  return JSON.stringify(wire);
}

function encodeSessionV1Lossless(event: SessionEvent): string {
  checkedDomain(event);
  if (event.durationMs % 1000n !== 0n) {
    throw new Error("Cannot write seconds while preserving millisecond precision");
  }
  if (event.clientType !== "unknown") {
    throw new Error("Schema v1 cannot preserve known clientType");
  }
  const seconds = event.durationMs / 1000n;
  if (seconds > BigInt(MAX_DURATION_SECONDS)) {
    throw new RangeError("durationSeconds outside v1 range");
  }
  return JSON.stringify({
    schemaVersion: 1,
    eventId: event.eventId,
    studentId: event.studentId,
    courseId: event.courseId,
    durationSeconds: Number(seconds),
    occurredAt: new Date(event.occurredAtEpochMs).toISOString(),
  });
}
```

`encodeSessionV1Lossless` permits only **downgrades that genuinely preserve the defined business values**. With `durationMs = 1500n`, exact integer seconds in v1 cannot represent it. With `clientType = "mobile"`, v1 has no field for it; silently dropping it is **data loss**. A real product might define a **lossy** conversion mode for integration needs, but it must be explicitly named and published with approved rounding or field-dropping policies—never call it lossless.

**Note on timestamps:** within this example's scope, `checkedDomain` verifies number type, safe integer range, and `Date` range before normalizing to canonical UTC ISO with 3 fractional digits. Every data element is validated **before encoding**, rather than letting `new Date(...)` silently truncate fractional milliseconds or relying solely on `toISOString()` throwing.

## 10. Testing: Two Versions, One Calculation

A contract test suite can verify **readability** and **semantic preservation**:

```ts
function assert(ok: boolean, reason: string): void {
  if (!ok) throw new Error(reason);
}

const v1 =
  '{"schemaVersion":1,"eventId":"EV-1001",' +
  '"studentId":"ST-01","courseId":"CO-01",' +
  '"durationSeconds":3,' +
  '"occurredAt":"2025-06-15T10:20:30.000Z"}';

const v2 =
  '{"schemaVersion":2,"eventId":"EV-1002",' +
  '"studentId":"ST-01","courseId":"CO-01",' +
  '"durationMs":"1500","clientType":"mobile",' +
  '"occurredAt":"2025-06-15T10:20:33.000Z"}';

const oldEvent = decodeSessionEvent(v1);
const newEvent = decodeSessionEvent(v2);

assert(oldEvent.durationMs === 3000n, "Wrong v1 unit");
assert(oldEvent.clientType === "unknown", "Must not guess client");
assert(oldEvent.sourceSchemaVersion === 1, "Lost v1 provenance");
assert(newEvent.durationMs === 1500n, "Wrong v2 precision");
assert(newEvent.sourceSchemaVersion === 2, "Lost v2 provenance");

const totalMs = oldEvent.durationMs + newEvent.durationMs;
assert(totalMs === 4500n, "Sum across versions must share the same unit");

const oldAsV2 = decodeSessionEvent(encodeSessionV2(oldEvent));
assert(oldAsV2.durationMs === 3000n, "v1 → v2 upcast wrong");
assert(oldAsV2.clientType === "unknown", "Upcast fabricated client");

const roundtripV1 =
  decodeSessionEvent(encodeSessionV1Lossless(oldEvent));
assert(roundtripV1.durationMs === oldEvent.durationMs,
       "V1 round-trip must be exact");

let rejectedDowngrade = false;
try {
  encodeSessionV1Lossless(newEvent);
} catch {
  rejectedDowngrade = true;
}
assert(rejectedDowngrade, "Must block lossy downgrade");
```

When converting `oldEvent` to wire v2, `sourceSchemaVersion` in the **re-decoded domain value** will be `2`—because the new message follows schema v2. If you need to keep **the original v1 provenance** across rewrites, store provenance in separate metadata like `originalSchemaVersion`/migration audit rather than expecting a field absent from v2 to survive magically. `eventId` stays unchanged for idempotency checks; never mint a new ID just because format changed.

## 11. Not Every Old Schema Upcasts Exactly

The v1 → v2 rule above converting seconds to milliseconds is **lossless**: each integer second maps to a unique millisecond value. The reverse does not hold for all v2 records.

Harder cases:

| Change | Convertible? | Correct action |
| --- | --- | --- |
| `durationSeconds=3` → `durationMs="3000"` | Yes, exact | Multiply by 1,000 with range check |
| `durationMs="1500"` → integer seconds | Not exact | Reject or apply a published rounding policy |
| v1 missing client type → v2 required | Yes if v2 has semantically accurate `unknown` | Record `unknown`; never fill `web` |
| v1 missing transaction `currency` | Cannot guess if multi-currency store | Lookup authoritative source or mark `unresolved` |
| v1 uses timestamp without offset | Cannot determine instant unambiguously | Need timezone/source metadata and DST rules |
| v1 stores date only, v2 requires timestamp | Cannot infer exact instant | Do not fabricate `00:00 UTC` as true event time |
| ID reused across lifecycles while v2 needs generation | Cannot infer generation automatically | Add historical mapping/metadata or reject |

When unrecoverable information is missing, a reliable system **represents uncertainty in data**: `unknown`, `unresolved`, `optional`, or a structured error state. "Letting it pass" with a fabricated default misleads downstream systems into treating guessed data as observed fact.

## 12. Two Conversion Styles: Upcast on Read vs. Physical Migration

**Upcasting on read:** leave old bytes/records untouched, select the v1/v2 codec, and transform into the internal model. Suited to append-only event logs, large historical datasets, and systems frequently re-reading legacy records.

**Physical migration:** read and validate old data, construct the new representation, and **rewrite** files, tables, indexes, or snapshots via a checkpointed, rollback-capable process. This simplifies the long-term read path, at the cost of I/O, temporary storage, and mid-run failure risks.

| Factor | Upcast on read | Physical migration |
| --- | --- | --- |
| Original stored data | Preserved intact | Rewritten or re-emitted |
| Per-read cost | Decoder dispatch/conversion overhead | Lower once migration finishes |
| One-time cost | Minimal unless re-read heavily | Scales with dataset size |
| Access to original | Easy if originals are retained | Requires backup/audit policy |
| Rollback | Switch reader version if still supported | Requires originals, snapshots, or safe reverse migration |
| Semantic loss risk | Wrong codec or invalid defaults | Plus partial writes, duplicates, bad cutover |
| Best suited for | Event sourcing, historical logs, multi-version readers | Long-term store standardization, retiring legacy debt |

You do not always need to migrate all data the moment new code ships. If 99% of historical data is never accessed again, rewriting petabytes just so "every file shares one version" can be needlessly expensive. Conversely, if hot queries repeatedly re-decode millions of legacy records, a **measured** migration can pay off.

## 13. Rolling Rollout: Expand → Migrate → Contract

In multi-service or multi-pod systems, producers and consumers never switch versions at the exact same millisecond. A safe sequence is:

```mermaid
flowchart TD
    A["Current: Writer v1, Reader v1"] --> B["Expand: release readers supporting v1 and v2"]
    B --> C["Verify all consumers, jobs, and historical readers"]
    C --> D["Switch writer: begin emitting v2 when safe"]
    D --> E["Migrate stored data if needed"]
    E --> F["Contract: remove v1 when retention policy permits"]
```

**Expand phase:** update readers **before** switching writers. New readers must accurately read v1 and v2; verify batch jobs, dashboards, audit tools, infrequent consumers, and rollback candidate versions.

**Switch-writer phase:** only after all relevant consumers prove v2-capable do producers start emitting v2. Writers can run new code while **continuing to emit v1** during the wait; this is not a versioning bug.

**Migrate phase:** if needed, convert old records/files to the new schema via validated, resumable pipelines. For append-only logs, keep v1 events immutable and let readers upcast during replay.

**Contract phase:** delete v1 support **only when** no sources, backups, partner contracts, or rollback scenarios still require reading v1. Seeing zero v1 events yesterday is not sufficient proof that historical decoders can be deleted.

### Dual-Write Is Not Mandatory

Writing **both v1 and v2** into one stream can cause consumers to count the same event **twice** without deduplication IDs and rules. If dual-publishing is unavoidable, separate topics/endpoints or group messages by `eventId` with idempotency and precedence rules. In many systems, **dual-read + switching writers after readers are ready** is simpler and safer.

## 14. Batch Migrations Must Be Resumable and Idempotent

For large datasets, `read all → convert all → overwrite` can exceed RAM and leave partial state on crash. A proper pipeline:

```text
Fixed-version source
   → read bounded batches
   → validate source schema
   → convert per chosen rules
   → validate target schema
   → write to staging target
   → reconcile counts, keys, checksums, logical totals
   → controlled commit/cutover
```

Key properties:

1. **Fixed source:** pin `sourceRevision`, snapshot, or watermark; never migrate a moving source without a CDC/sync strategy.
2. **Identified checkpoints:** `migrationId`, `sourceVersion`, `partitionId`, `lastCommittedKey/offset`. An offset is meaningful only relative to a specific source and ordering.
3. **Idempotency:** reprocessing the same record/batch creates no extra business events or double-counted metrics; write by stable versioned keys.
4. **Reconciliation:** total records, error counts, ID coverage, time boundaries, and meaningful sums checked under unit-conversion rules.
5. **Unpublished outputs:** partially converted records must not mislead readers into assuming the whole dataset is already v2.
6. **Rollback:** retain originals/backups and procedures to revert writers/readers/schemas; never claim a migration is reversible if information was lost.
7. **Resource bounds:** cap `maxRecordBytes`, `maxBatchRows`, `maxInFlightBatches`, aggregate key counts, temp files, and I/O budgets.

With databases, `expand → backfill → switch reads → stop old writes → contract` is generally safer than altering columns in one abrupt step. Atomicity, locking, transaction isolation, and rollback details depend on the DBMS; migration code must honor the platform's exact guarantees.

## 15. When New Data Arrives During Migration

Suppose the `events` store contains v1 while producers have started writing v2. Migration may need to handle two streams:

- **Backfill:** converting pre-existing v1 historical data.
- **Catch-up:** ingesting new records or updates arriving after the initial snapshot.

Establish a **consistency boundary** (snapshot revision, log sequence, watermark) so records arriving between the final backfill scan and switching readers are never dropped. For append-only events, reading from the exact post-snapshot offset and deduplicating by `eventId`/partition per contract enables safer cutover.

For mutable records, account for **ordering and record versions**: a slow backfill must never overwrite fresher updates made by CDC or new writers. Use optimistic concurrency, version checks, or conditional upserts; never rely on "last write wins" without explicit rules.

## 16. Rolling Back Software Does Not Roll Back Data Formats

A dangerous scenario:

```text
Monday: new app reads v1/v2 and starts writing v2.
Tuesday: bug found; app rolled back to v1-only reader.
Result: rolled-back app cannot read newly written v2 events.
```

For a **rollback-safe rollout**:

- Keep v1/v2-compatible reader capability in the rollback candidate release.
- Delay switching writers to v2 until rollback paths are ready.
- Provide an independent adapter/consumer reading v2 and outputting a v1-compatible form **only when conversion is valid**.
- Retain raw logs/snapshots to reconstruct state if physical migration fails.

Never declare a rollout rollback-safe simply because you can redeploy an older container image. Once v2 data with new semantics is written, **old code may not understand it**, and downgrading can sometimes lose data irrecoverably.

## 17. Schema Versions Affect Snapshots, Caches, and Derived Results

In data-oriented design, a single dataset can be normalized into projections for multiple tasks:

```text
Raw event v1/v2
    │ decode + upcast
    ▼
SessionEvent (ms, clientType, eventId)
    │ task projections
    ├── Total duration per course
    ├── Statistics by clientType
    └── Anomaly detection
```

A cache of these outputs depends on more than schema alone:

| Metadata | Why needed? |
| --- | --- |
| Source `schemaVersion` | Decode correct types/units and know which upcasts applied |
| `sourceRevision` / snapshot | Identify **which point-in-time data** was used |
| `projectionVersion` | Contract of the derived transformation/output |
| `ruleVersion` if applicable | Business rules applied during computation |
| `cacheFormatVersion` if cached as bytes | Read cache using matching format, avoid feeding old bytes to new codec |

For instance, two `SessionEvent` batches both with `schemaVersion = 2` from different days do not share the same **dataset revision**. Conversely, the same historical dataset read by a new codec may yield a different projection because a calculation rule changed. A cache key using only `schemaVersion` can serve **stale results** even after data or formulas changed.

If data is shared across workers, publish snapshots with explicit **ownership and lifetimes**: upcasting to create new objects does not freeze underlying buffers; immutable snapshots must be protected from accidental mutation.

## 18. Data-Oriented Pipeline: Separate Schema Conversion From Hot Loops

A cache- and SIMD-optimized system should not repeatedly check `if (schemaVersion === 1)` and convert units inside every hot addition. Better to **decode and normalize at the boundary**, then process one uniform representation:

```mermaid
flowchart LR
    A["Event v1 / v2<br/>log, file, API"] --> B["Validate schema + upcast"]
    B --> C["Canonical record<br/>durationMs: bigint"]
    C --> D["Build batch / numeric columns"]
    D --> E["Batch computation loop"]
    E --> F["Output with version metadata"]
```

In this example, `durationMs: bigint` ensures exact duration totals. If values always fit signed 64-bit integers and are validated, a batch can use `BigInt64Array` when appropriate:

```ts
function toDurationColumn(
  events: readonly SessionEvent[]
): BigInt64Array {
  const column = new BigInt64Array(events.length);
  for (let i = 0; i < events.length; i++) {
    const duration = events[i].durationMs;
    if (duration < 0n || duration > MAX_DURATION_MS) {
      throw new RangeError("duration out of range when building column");
    }
    column[i] = duration;
  }
  return column;
}
```

`BigInt64Array` stores 64-bit signed integers per typed-array truncation semantics; writing out-of-range values loses information silently, so **validate beforehand** as shown. Furthermore, **summing millions of int64 values** can still overflow int64: use `bigint` for the accumulator when the contract demands exactness instead of forcing the entire reduction into overflow-prone 64-bit integers.

**SIMD:** even though uniform numeric columns suit batch processing, do not assume `BigInt64Array` will be JIT-vectorized. If considering `Float64Array`, prove safe integer ranges and acceptable precision loss. **Never trade historical data correctness for hypothetical throughput.**

**ECS:** if sessions/events are represented as columnar components or archetype tables, columns must align by row and snapshot. Schema changes must not break the `eventId → row` mapping or leave stale row indices after swap-remove/structural migrations.

## 19. Registries, Schema IDs, and Cross-Language Contracts

Across multiple services and languages, letting each team interpret versions ad hoc leads to drift. A **schema registry** or central contract store can manage:

- **`schemaId`** identifiers for each data type.
- Published schema revisions and permitted compatibility relationships.
- Rules for new fields, deprecated fields, enums, and unknown data.
- Shared test vectors or contract tests between producers and consumers.
- Codec/schema fingerprints when using binary formats.

In **Protocol Buffers**, for example, field numbers (*field numbers*) are central to wire compatibility; you cannot reuse a deleted field's number for a different meaning. In **Avro**, writer and reader schemas resolve via format-defined rules. With custom JSON, you must **define equivalent rules yourself**; `schemaVersion` alone cannot auto-generate safe migrations.

A useful contract test suite runs **both old-producer payloads** through new readers and new-producer payloads through still-active old readers. Even when using code generation or schema libraries, still verify **semantics** of unit changes, defaults, and time rules—a schema compiler does not understand business rules.

## 20. Testing Schema Evolution and Replay Correctness

| Scenario | Expectation |
| --- | --- |
| Current reader receives valid v1 | Accurately converts seconds to ms, `clientType="unknown"` |
| Reader receives valid v2 | Preserves ms not divisible by 1,000 and client type |
| JSON missing `schemaVersion` | Reject, or accept only from sources with verified schema metadata |
| Version `0`, `3`, string `"2"` | Reject per example contract |
| Extra or missing fields | Reject since each version defines exact fields |
| V1 negative, fractional, or > 86,400 `durationSeconds` | Reject |
| V2 `durationMs` with `+`, leading zero, JSON number, or out of range | Reject |
| Nonexistent UTC instant or bad format | Reject; never substitute processing time |
| V1 converted to V2 then re-read | Preserves ID, timestamp, duration, and unknown client |
| V2 with `1500 ms` requested to write V1 | Reject imprecise downgrade |
| V2 with known client type requested to write V1 | Reject due to data loss |
| Replaying same `eventId` across two reads | Consumer does not double-count if contract requires exactly-once effect |
| New decoder reads old files and snapshots | Uses the exact schema/version of each source |
| Migration interrupted at 60% | Resumable/rollbackable, no partial target published |
| Old and new statistics post-conversion | Reconciled in **same ms unit**; meaningful sums match |

Beyond codec unit tests, maintain **golden files** with real v1/v2 message bytes, end-to-end `reader X × writer Y` matrix tests, backfill tests on representative datasets, and rollback-candidate tests. For long-lived schemas, property-based tests can generate boundary durations/IDs/timestamps and assert `decode(encode(value))` preserves contractually retained fields.

### Beware Duplicate JSON Keys

`JSON.parse` provides no built-in detection of duplicate JSON object keys at the token level. A string containing `"schemaVersion"` twice may parse using the last value, hiding the original ambiguity from the decoder. If byte signing, auditing, or strict canonicalization is required, use a **parser/token validator that detects duplicate keys** at a prior layer. Checking `Object.keys` after `JSON.parse` does not catch it.

## 21. Common Design Mistakes

1. **Using `appVersion` to infer every record's schema:** old data does not change when new code deploys.
2. **Versioning the whole system globally without data-type IDs:** version 2 of `learning.session` is not version 2 of `user.profile`.
3. **Changing units while keeping the same field name and type:** parser succeeds while calculations are off by a scale factor.
4. **Adding a required field without rules for old data:** forces upcasters to fabricate values.
5. **Using plausible-looking defaults to replace unknown facts:** erases the fact that v1 never collected that attribute.
6. **Testing only syntactic compatibility:** misses ranges, units, enums, or access permissions.
7. **Switching writers before upgrading consumers:** old consumers fail on new messages.
8. **Dual-writing without idempotency:** the same event can be counted twice.
9. **Auto-downgrading without checking data loss:** v2 milliseconds may not convert cleanly to integer seconds.
10. **Rolling back to an old image after writing a new schema:** old code cannot parse newly created records.
11. **Migrating in-place over originals without checkpoints/reconciliation:** hard to recover from mid-run failures.
12. **Reading changing data during backfill without a revision/watermark:** skips records or overwrites fresh updates.
13. **Dropping old decoders right after cutover:** backups, replays, or periodic jobs may still need v1.
14. **Thinking caching by schema version suffices:** data, formulas, and snapshots have separate revisions.
15. **Putting schema-branching logic inside every hot loop:** mixes I/O/contracts with math and hurts locality.
16. **Writing int64 into typed arrays without validation:** risks silent truncation per typed-array coercion rules.
17. **Treating physical row/component order as a stable ID:** migration/compaction/swap-remove changes indices.
18. **Relying on a schema registry to enforce business logic:** registries do not know currencies, DST, null semantics, or rounding rules.
19. **Testing only new data:** historical-read paths are the easiest to overlook.
20. **Confusing `sourceSchemaVersion` with permanent provenance across re-encodes:** store audit metadata if original source format must survive rewrites.

## 22. Practice Exercises

A learning analytics system holds **2 billion historical events**:

- **Schema v1:** integer `durationSeconds`, no device info, UTC timestamps.
- **Schema v2:** integer-string `durationMs`, includes `clientType`.
- **Planned Schema v3:** adds `qualityCode` and microsecond-precision timestamps.

Three services run: **Producer**, **Dashboard**, and **Archive Reader**. Some consumers run only monthly. The system also produces snapshots of total duration per `courseId` and uses columnar numeric arrays for batching.

Complete the following:

1. Create a table separating **app build**, **schema ID/version**, **dataset revision**, **event offset**, **aggregation rule version**, and **cache format version**. Give an example change for each that does not alter the others.
2. Draw the v1/v2/v3 reader/writer matrix for Producer, Dashboard, and Archive Reader. Specify exactly who can read whose data at each rollout stage.
3. Define the v3 contract: should `qualityCode` be required or optional? When missing in v1/v2, use `unknown`, `null`, or error? Explain your reasoning and semantics.
4. Choose a representation for microsecond timestamps: 64-bit integer, ISO string with six fractional digits, or another form; point out limitations of JavaScript `Date` (millisecond precision).
5. Design `decodeV1`, `decodeV2`, `decodeV3`, and conversion into one internal model. Distinguish **missing data where `unknown` works** from **unrecoverable data**.
6. Describe a **v3 → v1 downgrade** case that cannot preserve data accurately; explain why it must be rejected or given a named lossy conversion policy.
7. Build an `expand → migrate → contract` rollout plan: reader upgrade order, writer switch, handling monthly consumers, backup policies, and rollback options.
8. For 2 billion events, design a **batched backfill pipeline with backpressure**; specify `sourceRevision`, checkpoints, output versioning, idempotency keys, and reconciliation checks.
9. If producers keep writing during backfill, choose a snapshot + catch-up mechanism so no events are dropped. Design a test where backfill and CDC update the same ID.
10. Design dashboard cache keys so results never collide across schema, dataset revision, or formula changes.
11. Design columnar layouts for `eventId`, `durationMs`, `occurredAt`, `clientType`, `qualityState`, and validity masks; specify numeric bounds, row/ID alignment, ownership, and handling v1/v2/v3 data.
12. Design a test suite covering golden events, `reader × writer` tests, replay tests, rollback tests, and a benchmark comparing direct v1 reads against migrated reads—measuring CPU, allocations, peak memory, I/O, and sum correctness.

**Self-check:** a sound design answers **"which schema does this record follow?"** without inspecting running source code, and answers **"which revision is this dataset at?"** without confusing it with schema. The problem is solved only when both old and new data are read in the right units, old consumers are never unexpectedly broken, and rollbacks never misinterpret already-written data.

**Takeaway:** data has a lifecycle independent of source code. **Version data contracts** at storage/wire boundaries, verify `reader X` reading `writer Y`, and upcast historical schemas into a canonical representation **without fabricating facts**. Deploy readers before writers, use checkpointed/reconciled migrations when needed, and separate schema versions from dataset revisions and rule versions. Once the contract is right, organize data with batching, SoA, ECS, or SIMD to optimize performance while preserving historical meaning.
